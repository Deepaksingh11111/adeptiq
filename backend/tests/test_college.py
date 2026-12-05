"""College Admin academic structure + teacher/student views (real in-memory DB, no mocks)."""
import pytest

from app import create_app
from app.extensions import db
from app.models import Batch, BatchMember, Tenant, User

PW = "Passw0rd!"


@pytest.fixture()
def env():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://", "GROQ_API_KEY": None})
    with app.app_context():
        db.drop_all()
        db.create_all()
        a, b = Tenant(name="College A", code="A"), Tenant(name="College B", code="B")
        db.session.add_all([a, b])
        db.session.flush()
        spec = [("super", "super_admin", None), ("admin_a", "college_admin", a.id), ("admin_b", "college_admin", b.id),
                ("t1", "teacher", a.id), ("t2", "teacher", a.id), ("tb", "teacher", b.id),
                ("s1", "classroom_student", a.id), ("s2", "classroom_student", a.id), ("s3", "classroom_student", a.id),
                ("sb", "classroom_student", b.id), ("free", "self_student", None)]
        for name, role, tid in spec:
            u = User(email=f"{name}@x.io", full_name=name.upper(), role=role, tenant_id=tid)
            u.set_password(PW)
            db.session.add(u)
        db.session.commit()
        ids = {u.email.split("@")[0]: u.id for u in User.query}
        yield app.test_client(), ids, a.id, b.id


def hdr(c, who):
    r = c.post("/api/auth/login", json={"email": f"{who}@x.io", "password": PW})
    return {"Authorization": "Bearer " + r.get_json()["token"]}


def build(c, h):
    """year + class (sections A,B) + two subjects linked to the class."""
    y = c.post("/api/college/years", headers=h, json={"name": "2025-26", "start_date": "2025-07-01"}).get_json()["year"]
    cl = c.post("/api/college/classes", headers=h, json={"name": "BCA Sem 5", "sections": ["A", "B"]}).get_json()["class"]
    s1 = c.post("/api/college/subjects", headers=h, json={"name": "Computer Networks", "code": "bca501", "semester": 5}).get_json()["subject"]
    s2 = c.post("/api/college/subjects", headers=h, json={"name": "Operating Systems", "code": "BCA502"}).get_json()["subject"]
    c.post(f"/api/college/classes/{cl['id']}/subjects", headers=h, json={"subject_ids": [s1["id"], s2["id"]]})
    return y, cl, s1, s2


def test_structure_creation_and_duplicates(env):
    c, ids, ta, tb = env
    h = hdr(c, "admin_a")
    y, cl, s1, s2 = build(c, h)
    assert y["is_current"] is True and cl["year"] == "2025-26" and [s["name"] for s in cl["sections"]] == ["A", "B"]
    assert s1["code"] == "BCA501"                                           # codes are normalised
    assert c.post("/api/college/years", headers=h, json={"name": "2025-26"}).status_code == 409
    assert c.post("/api/college/classes", headers=h, json={"name": "BCA Sem 5"}).status_code == 409
    assert c.post("/api/college/subjects", headers=h, json={"name": "Dup", "code": "BCA501"}).status_code == 409
    assert c.post("/api/college/subjects", headers=h, json={"name": "No code"}).status_code == 400
    assert c.post("/api/college/years", headers=h, json={"name": "x", "start_date": "31/12/2025"}).status_code == 400


def test_class_needs_a_year(env):
    c, *_ = env
    r = c.post("/api/college/classes", headers=hdr(c, "admin_a"), json={"name": "BCA"})
    assert r.status_code == 400 and "academic year" in r.get_json()["message"]


def test_teacher_assignment_rules(env):
    c, ids, ta, tb = env
    h = hdr(c, "admin_a")
    y, cl, s1, s2 = build(c, h)
    extra = c.post("/api/college/subjects", headers=h, json={"name": "Maths", "code": "M1"}).get_json()["subject"]
    ok_body = {"teacher_id": ids["t1"], "subject_id": s1["id"], "class_id": cl["id"]}
    assert c.post("/api/college/teacher-assignments", headers=h, json=ok_body).status_code == 201
    assert c.post("/api/college/teacher-assignments", headers=h, json=ok_body).status_code == 409            # duplicate
    r = c.post("/api/college/teacher-assignments", headers=h, json={**ok_body, "subject_id": extra["id"]})
    assert r.status_code == 400 and "not part of" in r.get_json()["message"]                               # subject not in class
    assert c.post("/api/college/teacher-assignments", headers=h, json={**ok_body, "teacher_id": ids["tb"]}).status_code == 400   # other college's teacher
    assert c.post("/api/college/teacher-assignments", headers=h, json={**ok_body, "teacher_id": ids["s1"]}).status_code == 400   # not a teacher
    sec = cl["sections"][0]["id"]
    assert c.post("/api/college/teacher-assignments", headers=h, json={**ok_body, "teacher_id": ids["t2"], "section_id": sec}).status_code == 201
    assert c.post("/api/college/teacher-assignments", headers=h, json={**ok_body, "teacher_id": ids["t2"], "section_id": sec}).status_code == 409
    # same teacher, several subjects/classes is allowed
    assert c.post("/api/college/teacher-assignments", headers=h, json={**ok_body, "subject_id": s2["id"]}).status_code == 201
    assert len(c.get("/api/college/teacher-assignments", headers=h).get_json()["assignments"]) == 3


def test_student_placement_move_and_batch_sync(env):
    c, ids, ta, tb = env
    h = hdr(c, "admin_a")
    y, cl, s1, s2 = build(c, h)
    cl2 = c.post("/api/college/classes", headers=h, json={"name": "BCA Sem 3"}).get_json()["class"]
    body = {"emails": ["s1@x.io", "s2@x.io", "nobody@x.io", "sb@x.io", "free@x.io"], "section_id": cl["sections"][0]["id"]}
    r = c.post(f"/api/college/classes/{cl['id']}/students", headers=h, json=body).get_json()
    assert r["added"] == 2 and len(r["skipped"]) == 3                       # unknown, other college, self-learner all refused
    again = c.post(f"/api/college/classes/{cl['id']}/students", headers=h, json=body).get_json()
    assert again["added"] == 0 and any("already in this class" in s["reason"] for s in again["skipped"])
    r = c.post(f"/api/college/classes/{cl2['id']}/students", headers=h, json={"student_ids": [ids["s1"]]}).get_json()
    assert r["added"] == 0 and "already in BCA Sem 5" in r["skipped"][0]["reason"]                # no silent double placement
    r = c.post(f"/api/college/classes/{cl2['id']}/students", headers=h, json={"student_ids": [ids["s1"]], "move": True}).get_json()
    assert r["moved"] == 1
    with c.application.app_context():                                      # existing Batch feature stays in sync
        b2 = Batch.query.filter_by(name="BCA Sem 3").first()
        b1 = Batch.query.filter_by(name="BCA Sem 5").first()
        assert BatchMember.query.filter_by(batch_id=b2.id, user_id=ids["s1"]).count() == 1
        assert BatchMember.query.filter_by(batch_id=b1.id, user_id=ids["s1"]).count() == 0
    detail = c.get(f"/api/college/classes/{cl['id']}", headers=h).get_json()["class"]
    assert [s["email"] for s in detail["students"]] == ["s2@x.io"]


def test_tenant_isolation(env):
    c, ids, ta, tb = env
    ha, hb = hdr(c, "admin_a"), hdr(c, "admin_b")
    y, cl, s1, s2 = build(c, ha)
    assert c.get("/api/college/classes", headers=hb).get_json()["classes"] == []
    assert c.get(f"/api/college/classes/{cl['id']}", headers=hb).status_code == 404
    assert c.patch(f"/api/college/subjects/{s1['id']}", headers=hb, json={"name": "hacked"}).status_code == 404
    assert c.delete(f"/api/college/classes/{cl['id']}", headers=hb).status_code == 404
    assert c.post(f"/api/college/classes/{cl['id']}/students", headers=hb, json={"student_ids": [ids["sb"]]}).status_code == 404
    # B can create the very same names without clashing with A
    assert c.post("/api/college/years", headers=hb, json={"name": "2025-26"}).status_code == 201
    assert c.post("/api/college/subjects", headers=hb, json={"name": "Computer Networks", "code": "BCA501"}).status_code == 201
    # roles outside the admin group are refused
    for who in ("t1", "s1", "free"):
        assert c.get("/api/college/classes", headers=hdr(c, who)).status_code == 403


def test_super_admin_must_choose_institution(env):
    c, ids, ta, tb = env
    h = hdr(c, "super")
    assert c.get("/api/college/classes", headers=h).status_code == 400
    assert c.post(f"/api/college/years?tenant_id={ta}", headers=h, json={"name": "2025-26"}).status_code == 201
    assert c.get(f"/api/college/years?tenant_id={tb}", headers=h).get_json()["years"] == []


def test_safe_deletes(env):
    c, ids, ta, tb = env
    h = hdr(c, "admin_a")
    y, cl, s1, s2 = build(c, h)
    c.post(f"/api/college/classes/{cl['id']}/students", headers=h, json={"student_ids": [ids["s1"]], "section_id": cl["sections"][0]["id"]})
    a = c.post("/api/college/teacher-assignments", headers=h, json={"teacher_id": ids["t1"], "subject_id": s1["id"], "class_id": cl["id"]}).get_json()["assignment"]
    assert c.delete(f"/api/college/years/{y['id']}", headers=h).status_code == 409
    assert c.delete(f"/api/college/classes/{cl['id']}", headers=h).status_code == 409
    assert c.delete(f"/api/college/subjects/{s1['id']}", headers=h).status_code == 409
    assert c.delete(f"/api/college/classes/{cl['id']}/subjects/{s1['id']}", headers=h).status_code == 409
    assert c.delete(f"/api/college/classes/{cl['id']}/sections/{cl['sections'][0]['id']}", headers=h).status_code == 409
    # unwind in order, then everything can be removed
    assert c.delete(f"/api/college/teacher-assignments/{a['id']}", headers=h).status_code == 200
    assert c.delete(f"/api/college/classes/{cl['id']}/students/{ids['s1']}", headers=h).status_code == 200
    assert c.delete(f"/api/college/classes/{cl['id']}/subjects/{s1['id']}", headers=h).status_code == 200
    assert c.delete(f"/api/college/subjects/{s1['id']}", headers=h).status_code == 200
    assert c.delete(f"/api/college/classes/{cl['id']}", headers=h).status_code == 200
    assert c.delete(f"/api/college/years/{y['id']}", headers=h).status_code == 200


def test_teacher_and_student_views_are_scoped(env):
    c, ids, ta, tb = env
    h = hdr(c, "admin_a")
    y, cl, s1, s2 = build(c, h)
    secA, secB = cl["sections"][0]["id"], cl["sections"][1]["id"]
    c.post(f"/api/college/classes/{cl['id']}/students", headers=h, json={"student_ids": [ids["s1"], ids["s2"]], "section_id": secA})
    c.post(f"/api/college/classes/{cl['id']}/students", headers=h, json={"student_ids": [ids["s3"]], "section_id": secB})
    a1 = c.post("/api/college/teacher-assignments", headers=h, json={"teacher_id": ids["t1"], "subject_id": s1["id"], "class_id": cl["id"]}).get_json()["assignment"]
    a2 = c.post("/api/college/teacher-assignments", headers=h, json={"teacher_id": ids["t2"], "subject_id": s2["id"], "class_id": cl["id"], "section_id": secA}).get_json()["assignment"]

    t1, t2 = hdr(c, "t1"), hdr(c, "t2")
    ov = c.get("/api/teaching/overview", headers=t1).get_json()
    assert ov["totals"] == {"assignments": 1, "classes": 1, "subjects": 1, "students": 3}      # whole class
    assert c.get("/api/teaching/overview", headers=t2).get_json()["totals"]["students"] == 2   # section A only
    assert len(c.get(f"/api/teaching/assignments/{a1['id']}/students", headers=t1).get_json()["students"]) == 3
    assert c.get(f"/api/teaching/assignments/{a1['id']}/students", headers=t2).status_code == 404   # not theirs
    assert c.get(f"/api/teaching/assignments/{a2['id']}/students", headers=t2).get_json()["students"][0]["section"] == "A"

    mine = c.get("/api/teaching/my-subjects", headers=hdr(c, "s1")).get_json()
    assert mine["placement"]["class"] == "BCA Sem 5" and mine["placement"]["section"] == "A"
    by_code = {s["code"]: s["teachers"] for s in mine["subjects"]}
    assert by_code == {"BCA501": ["T1"], "BCA502": ["T2"]}
    other = {s["code"]: s["teachers"] for s in c.get("/api/teaching/my-subjects", headers=hdr(c, "s3")).get_json()["subjects"]}
    assert other == {"BCA501": ["T1"], "BCA502": []}                                           # T2 only teaches section A
    assert c.get("/api/teaching/my-subjects", headers=t1).status_code == 403
    assert c.get("/api/teaching/overview", headers=hdr(c, "s1")).status_code == 403
    assert c.get("/api/teaching/my-subjects", headers=hdr(c, "sb")).get_json() == {"success": True, "placement": None, "subjects": []}


def test_overview_numbers_come_from_the_database(env):
    c, ids, ta, tb = env
    h = hdr(c, "admin_a")
    y, cl, s1, s2 = build(c, h)
    c.post(f"/api/college/classes/{cl['id']}/students", headers=h, json={"student_ids": [ids["s1"]]})
    n = c.get("/api/college/overview", headers=h).get_json()["counts"]
    assert (n["classes"], n["subjects"], n["teachers"], n["students"], n["unplaced_students"]) == (1, 2, 2, 3, 2)
