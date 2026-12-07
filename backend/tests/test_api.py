"""Run with:  pytest -q   (uses an in-memory SQLite DB)."""
import pytest

from app import create_app
from app.extensions import db
from app.models import Tenant, User
from app.services import kt


@pytest.fixture()
def client():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://", "GROQ_API_KEY": None})
    with app.app_context():
        db.drop_all()
        db.create_all()
        t = Tenant(name="T", code="T")
        db.session.add(t)
        db.session.flush()
        for email, role, tid, must in [("sa@x.io", "super_admin", None, False), ("ca@x.io", "college_admin", t.id, True),
                                       ("te@x.io", "teacher", t.id, False), ("st@x.io", "classroom_student", t.id, False)]:
            u = User(email=email, full_name=email, role=role, tenant_id=tid, must_change_password=must)
            u.set_password("Passw0rd!")
            db.session.add(u)
        db.session.commit()
        yield app.test_client()


def login(c, email, pw="Passw0rd!"):
    r = c.post("/api/auth/login", json={"email": email, "password": pw})
    return {"Authorization": f"Bearer {r.get_json()['token']}"}, r.get_json()


def test_bkt_moves_in_right_direction():
    assert kt.update_mastery(0.3, True) > 0.3 > kt.update_mastery(0.3, False)
    assert kt.update_mastery(0.3, True, used_hint=True) < kt.update_mastery(0.3, True)


def test_forced_password_change_blocks_everything_until_done(client):
    h, body = login(client, "ca@x.io")
    assert body["must_change_password"] is True
    r = client.get("/api/courses", headers=h)
    assert r.status_code == 403 and r.get_json()["code"] == "PASSWORD_CHANGE_REQUIRED"
    assert client.post("/api/auth/first-login-setup", headers=h, json={"new_password": "short"}).status_code == 400
    assert client.post("/api/auth/first-login-setup", headers=h, json={"new_password": "Passw0rd!"}).status_code == 400  # same as temp
    assert client.post("/api/auth/first-login-setup", headers=h, json={"new_password": "NewPass123", "theme_preference": "dark"}).status_code == 200
    assert client.get("/api/courses", headers=h).status_code == 200


def test_change_password_requires_current(client):
    h, _ = login(client, "st@x.io")
    assert client.post("/api/auth/change-password", headers=h, json={"current_password": "bad", "new_password": "NewPass123"}).status_code == 403
    assert client.post("/api/auth/change-password", headers=h, json={"current_password": "Passw0rd!", "new_password": "NewPass123"}).status_code == 200
    assert login(client, "st@x.io", "NewPass123")[1]["success"]


def test_self_signup_is_self_student_only(client):
    r = client.post("/api/auth/register", json={"email": "n@x.io", "full_name": "N", "password": "Passw0rd1", "role": "super_admin"})
    assert r.status_code == 201 and r.get_json()["user"]["role"] == "self_student"


def test_college_admin_cannot_create_super_admin_or_cross_tenant(client):
    h, _ = login(client, "ca@x.io")
    client.post("/api/auth/first-login-setup", headers=h, json={"new_password": "NewPass123"})
    r = client.post("/api/admin/users", headers=h, json={"email": "z@x.io", "full_name": "Z", "role": "super_admin"})
    assert r.status_code == 400
    r = client.post("/api/admin/users", headers=h, json={"email": "t2@x.io", "full_name": "T2", "role": "teacher"})
    assert r.status_code == 201 and r.get_json()["user"]["must_change_password"] is True


def test_bulk_csv(client):
    h, _ = login(client, "sa@x.io")
    csv = "email,full_name,role,batch\na@y.io,A,classroom_student,B1\nbad,B,teacher,\n"
    r = client.post("/api/admin/users/bulk", headers=h, json={"csv": csv, "tenant_id": 1})
    j = r.get_json()
    assert len(j["created"]) == 1 and len(j["failed"]) == 1


def test_full_adaptive_loop_and_sharing(client):
    h, _ = login(client, "st@x.io")
    r = client.post("/api/courses/generate", headers=h, json={"topic": "Statistics Basics"})
    assert r.status_code == 201 and r.get_json()["source"] == "mock"
    cid = r.get_json()["course"]["id"]
    d = client.get(f"/api/courses/{cid}", headers=h).get_json()
    assert d["course"]["course_type"] == "self_paced"          # students only create self-paced courses
    assert "diagnostics" not in d and d["diagnostic"]["available"]    # nothing is pre-generated at creation
    made = client.post(f"/api/courses/{cid}/diagnostic", headers=h)        # the diagnostic is built when the student asks
    assert made.status_code == 201
    diag = made.get_json()["assessment_id"]
    qs = client.get(f"/api/assessments/{diag}/start", headers=h).get_json()["questions"]
    assert all("correct_index" not in q and "answer" not in q and "answers" not in q for q in qs)   # answers never leave the server
    wrong = []
    for q in qs:
        val = {"mcq": 0, "fill": "zzz", "match": [0] * len(q.get("left", []))}[q["qtype"]]
        wrong.append({"question_id": q["id"], "answer": val, "time_s": 5})
    res = client.post(f"/api/assessments/{diag}/submit", headers=h, json={"answers": wrong}).get_json()
    assert res["success"] and res["score_pct"] <= 100 and res["attempt_id"] and res["details"]
    tl = client.get("/api/dashboard/timeline?range=all", headers=h).get_json()["events"]
    assert any(e["event_type"] == "revision" for e in tl)
    # sharing: create code, another learner clones it
    code = client.post(f"/api/courses/{cid}/share", headers=h, json={"is_public": True}).get_json()["share_code"]
    client.post("/api/auth/register", json={"email": "o@x.io", "full_name": "O", "password": "Passw0rd1"})
    h2, _ = login(client, "o@x.io", "Passw0rd1")
    assert client.get(f"/api/shared/lookup/{code}", headers=h2).status_code == 200
    cl = client.post("/api/shared/clone", headers=h2, json={"code": code})
    assert cl.status_code == 201 and cl.get_json()["course"]["forked_from_id"] == cid


def test_classroom_courses_not_publishable_or_cloneable_by_students(client):
    ht, _ = login(client, "te@x.io")
    cid = client.post("/api/courses/generate", headers=ht, json={"topic": "Algo", "course_type": "classroom"}).get_json()["course"]
    assert cid["course_type"] == "classroom"
    assert client.post(f"/api/courses/{cid['id']}/share", headers=ht, json={"is_public": True}).status_code == 403
    hs, _ = login(client, "st@x.io")
    assert client.get(f"/api/courses/{cid['id']}", headers=hs).status_code == 404   # not enrolled
    assert client.get(f"/api/shared/lookup/{cid['share_code']}", headers=hs).status_code == 404
