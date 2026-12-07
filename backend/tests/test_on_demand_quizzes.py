"""On-demand module quizzes: locked until the module is finished, mixed formats, retry, saved history, reports, teacher sync."""
import pytest

from app import create_app
from app.extensions import db
from app.models import Assessment, Course, Enrollment, Lesson, Module, Question, Tenant, User

PW = "Passw0rd!"


@pytest.fixture()
def client():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://", "GROQ_API_KEY": None})
    with app.app_context():
        db.drop_all()
        db.create_all()
        t = Tenant(name="T", code="T")
        db.session.add(t)
        db.session.flush()
        for email, role in [("te@x.io", "teacher"), ("st@x.io", "classroom_student"), ("st2@x.io", "classroom_student")]:
            u = User(email=email, full_name=email.split("@")[0].upper(), role=role, tenant_id=t.id)
            u.set_password(PW)
            db.session.add(u)
        db.session.commit()
        yield app.test_client()


def login(c, email):
    return {"Authorization": "Bearer " + c.post("/api/auth/login", json={"email": email, "password": PW}).get_json()["token"]}


def correct_answers(client, aid):
    """What a perfect student would send (read from the database, since the API never reveals it)."""
    out = []
    with client.application.app_context():
        for q in Question.query.filter_by(assessment_id=aid):
            val = q.correct_index if q.qtype == "mcq" else q.data["answers"][0] if q.qtype == "fill" else list(q.data["answer"])
            out.append({"question_id": q.id, "answer": val, "time_s": 4})
    return out


def finish_module(client, h, module):
    r = None
    for l in module["lessons"]:
        r = client.post(f"/api/lessons/{l['id']}/complete", headers=h).get_json()
    return r


def classroom_course(client):
    ht = login(client, "te@x.io")
    cid = client.post("/api/courses/generate", headers=ht, json={"topic": "Algorithms", "course_type": "classroom"}).get_json()["course"]["id"]
    with client.application.app_context():
        st = User.query.filter_by(email="st@x.io").first()
        db.session.add(Enrollment(user_id=st.id, course_id=cid))
        db.session.commit()
    return ht, cid


def test_nothing_is_pregenerated_and_quiz_is_locked_until_module_complete(client):
    ht, cid = classroom_course(client)
    with client.application.app_context():
        assert Assessment.query.count() == 0                      # creating a course makes no quizzes at all
    hs = login(client, "st@x.io")
    mod = client.get(f"/api/courses/{cid}", headers=hs).get_json()["modules"][0]
    assert mod["quiz"]["unlocked"] is False and mod["quiz"]["remaining"] == len(mod["lessons"])
    locked = client.post(f"/api/modules/{mod['id']}/quiz", headers=hs)
    assert locked.status_code == 409 and "Complete all lessons" in locked.get_json()["message"]
    # finishing all but the last lesson is still not enough
    for l in mod["lessons"][:-1]:
        client.post(f"/api/lessons/{l['id']}/complete", headers=hs)
    assert client.post(f"/api/modules/{mod['id']}/quiz", headers=hs).status_code == 409
    last = client.post(f"/api/lessons/{mod['lessons'][-1]['id']}/complete", headers=hs).get_json()
    assert last["quiz_unlocked"] is True
    with client.application.app_context():
        assert Assessment.query.count() == 0                      # still nothing until the button is pressed
    made = client.post(f"/api/modules/{mod['id']}/quiz", headers=hs)
    assert made.status_code == 201
    types = made.get_json()["types"]
    assert types["mcq"] >= 2 and types["fill"] >= 2 and types["match"] >= 1      # a balanced mix of the three formats
    # another student's quiz is not reachable
    hs2 = login(client, "st2@x.io")
    assert client.get(f"/api/assessments/{made.get_json()['assessment_id']}/start", headers=hs2).status_code == 404


def test_full_flow_result_history_report_retry_and_teacher_sync(client):
    ht, cid = classroom_course(client)
    hs = login(client, "st@x.io")
    mod = client.get(f"/api/courses/{cid}", headers=hs).get_json()["modules"][0]
    finish_module(client, hs, mod)
    aid = client.post(f"/api/modules/{mod['id']}/quiz", headers=hs).get_json()["assessment_id"]
    # a double click reuses the quiz that was just built instead of making a second one
    assert client.post(f"/api/modules/{mod['id']}/quiz", headers=hs).get_json()["assessment_id"] == aid
    qs = client.get(f"/api/assessments/{aid}/start", headers=hs).get_json()["questions"]
    assert {q["qtype"] for q in qs} == {"mcq", "fill", "match"}
    letters = []
    with client.application.app_context():
        for q in Question.query.filter_by(assessment_id=aid, qtype="mcq").order_by(Question.id):
            letters.append(q.correct_index)
    assert all(a != b for a, b in zip(letters, letters[1:]))     # no A,A,A,A pattern
    # answer everything right except leave fill blanks wrong
    answers = correct_answers(client, aid)
    fill_ids = {q["id"] for q in qs if q["qtype"] == "fill"}
    answers = [{**a, "answer": "definitely wrong"} if a["question_id"] in fill_ids else a for a in answers]
    res = client.post(f"/api/assessments/{aid}/submit", headers=hs, json={"answers": answers}).get_json()
    assert res["success"] and res["correct"] == res["total"] - len(fill_ids) and res["attempt_id"]
    assert all("correct_answer" in d and "explanation" in d for d in res["details"])
    # ---- saved history
    hist = client.get("/api/attempts", headers=hs).get_json()
    assert hist["summary"]["count"] == 1 and hist["attempts"][0]["kind"] == "course"
    det = client.get(f"/api/attempts/course/{res['attempt_id']}", headers=hs).get_json()["snapshot"]
    assert len(det["items"]) == res["total"]
    # ---- downloadable report (PDF, and HTML on request)
    pdf = client.get(f"/api/attempts/course/{res['attempt_id']}/report", headers=hs)
    assert pdf.status_code == 200 and pdf.data.startswith(b"%PDF") and "attachment" in pdf.headers["Content-Disposition"]
    html = client.get(f"/api/attempts/course/{res['attempt_id']}/report?format=html", headers=hs)
    assert b"Question 1" in html.data
    # ---- another student cannot read it, the teacher can
    assert client.get(f"/api/attempts/course/{res['attempt_id']}", headers=login(client, "st2@x.io")).status_code == 404
    sub = client.get(f"/api/courses/{cid}/quiz-submissions", headers=ht).get_json()["submissions"]
    assert len(sub) == 1 and sub[0]["student"] == "ST" and sub[0]["weak_topics"] is not None
    assert client.get(f"/api/attempts/course/{res['attempt_id']}", headers=ht).status_code == 200
    assert client.get(f"/api/courses/{cid}/quiz-submissions", headers=hs).status_code == 403
    # ---- retry: a fresh quiz, same interactive format, one call
    rt = client.post(f"/api/attempts/{res['attempt_id']}/retry", headers=hs)
    assert rt.status_code == 201 and rt.get_json()["assessment_id"] != aid
    again = client.get(f"/api/assessments/{rt.get_json()['assessment_id']}/start", headers=hs).get_json()["questions"]
    assert {q["qtype"] for q in again} == {"mcq", "fill", "match"}
    assert client.post(f"/api/attempts/{res['attempt_id']}/retry", headers=login(client, "st2@x.io")).status_code == 404
    # reset-progress keeps the history
    client.post(f"/api/courses/{cid}/reset-progress", headers=hs)
    assert client.get("/api/attempts", headers=hs).get_json()["summary"]["count"] == 1


def test_personalisation_endpoints(client):
    ht, cid = classroom_course(client)
    hs = login(client, "st@x.io")
    mod = client.get(f"/api/courses/{cid}", headers=hs).get_json()["modules"][0]
    hub = client.get("/api/dashboard/personalized", headers=hs).get_json()
    assert hub["next_modules"][0]["state"] == "start" and hub["streak"]["current"] == 0
    first = mod["lessons"][0]["id"]
    client.get(f"/api/lessons/{first}", headers=hs)                              # opening a lesson remembers where to resume
    assert client.get("/api/dashboard/personalized", headers=hs).get_json()["resume"][0]["lesson_id"] == first
    ad = client.get(f"/api/lessons/{first}/adaptive", headers=hs).get_json()
    assert ad["level"] == "standard"
    finish_module(client, hs, mod)
    assert client.get("/api/dashboard/personalized", headers=hs).get_json()["next_modules"][0]["state"] == "quiz_ready"
    assert client.get("/api/dashboard/personalized", headers=hs).get_json()["streak"]["current"] == 1
    aid = client.post(f"/api/modules/{mod['id']}/quiz", headers=hs).get_json()["assessment_id"]
    wrong = [{"question_id": q["id"], "answer": {"mcq": 0, "fill": "zzz", "match": [0] * len(q.get("left", []))}[q["qtype"]]}
             for q in client.get(f"/api/assessments/{aid}/start", headers=hs).get_json()["questions"]]
    client.post(f"/api/assessments/{aid}/submit", headers=hs, json={"answers": wrong})
    feed = client.get("/api/dashboard/revision-feed", headers=hs).get_json()["items"]
    assert feed and feed[0]["mastery"] < 0.6
    # weak mastery -> step-by-step support on the lesson page
    assert client.get(f"/api/lessons/{first}/adaptive", headers=hs).get_json()["level"] in ("foundation", "standard")
    # practice on a weak concept is generated on request
    p = client.post(f"/api/courses/{cid}/practice", headers=hs, json={"concept_tags": [feed[0]["concept_tag"]]})
    assert p.status_code == 201
    # ---- teacher views
    ins = client.get("/api/insights/teacher", headers=ht).get_json()
    assert ins["totals"]["students"] == 1 and ins["weak_topics"] and ins["recent"]
    assert ins["course_quizzes"][0]["attempts"] == 1
    sid = ins["students"][0]["id"]
    assert client.get(f"/api/insights/students/{sid}", headers=ht).status_code == 200
    assert client.get("/api/insights/teacher", headers=hs).status_code == 403


def test_old_scaffold_notice_is_never_shown(client):
    hs = login(client, "st@x.io")
    cid = client.post("/api/courses/generate", headers=hs, json={"topic": "Statistics"}).get_json()["course"]["id"]
    with client.application.app_context():
        l = Lesson.query.join(Module).filter(Module.course_id == cid).first()
        l.content_md += "\n> Offline generator: this scaffold was produced without an AI model.\n"
        db.session.commit()
        lid = l.id
    body = client.get(f"/api/lessons/{lid}", headers=hs).get_json()["lesson"]["content_md"]
    assert "Offline generator" not in body and "AI model" not in body
