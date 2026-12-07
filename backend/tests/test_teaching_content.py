"""Teacher study materials + manual/AI class quizzes, and what students can see (real in-memory DB)."""
import io

import pytest

from app import create_app
from app.extensions import db
from app.models import StudentPlacement, Tenant, User
from app.services import generator

PW = "Passw0rd!"


@pytest.fixture()
def env():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://", "GROQ_API_KEY": None})
    with app.app_context():
        db.drop_all()
        db.create_all()
        a = Tenant(name="College A", code="A")
        db.session.add(a)
        db.session.flush()
        for name, role in [("admin", "college_admin"), ("t1", "teacher"), ("t2", "teacher"),
                           ("s1", "classroom_student"), ("s2", "classroom_student"), ("s3", "classroom_student")]:
            u = User(email=f"{name}@x.io", full_name=name.upper(), role=role, tenant_id=a.id)
            u.set_password(PW)
            db.session.add(u)
        db.session.commit()
        yield app.test_client(), {u.email.split("@")[0]: u.id for u in User.query}


def hdr(c, who):
    r = c.post("/api/auth/login", json={"email": f"{who}@x.io", "password": PW})
    return {"Authorization": "Bearer " + r.get_json()["token"]}


@pytest.fixture()
def school(env):
    """Class with sections A/B and two subjects; t1 teaches CN to section A only, t2 teaches OS to everyone.
    s1 and s2 are in section A, s3 is in section B."""
    c, ids = env
    h = hdr(c, "admin")
    c.post("/api/college/years", headers=h, json={"name": "2025-26"})
    cl = c.post("/api/college/classes", headers=h, json={"name": "BCA 5", "sections": ["A", "B"]}).get_json()["class"]
    cn = c.post("/api/college/subjects", headers=h, json={"name": "Networks", "code": "CN"}).get_json()["subject"]
    os_ = c.post("/api/college/subjects", headers=h, json={"name": "OS", "code": "OS"}).get_json()["subject"]
    c.post(f"/api/college/classes/{cl['id']}/subjects", headers=h, json={"subject_ids": [cn["id"], os_["id"]]})
    sec = {s["name"]: s["id"] for s in cl["sections"]}
    a1 = c.post("/api/college/teacher-assignments", headers=h, json={"teacher_id": ids["t1"], "subject_id": cn["id"], "class_id": cl["id"], "section_id": sec["A"]}).get_json()["assignment"]
    a2 = c.post("/api/college/teacher-assignments", headers=h, json={"teacher_id": ids["t2"], "subject_id": os_["id"], "class_id": cl["id"]}).get_json()["assignment"]
    for who, s in (("s1", "A"), ("s2", "A"), ("s3", "B")):
        c.post(f"/api/college/classes/{cl['id']}/students", headers=h, json={"student_ids": [ids[who]], "section_id": sec[s]})
    return c, ids, a1, a2, cn, os_


def mk_quiz(c, h, aid, n=2):
    q = c.post(f"/api/teaching/assignments/{aid}/quizzes", headers=h, json={"title": "Quiz 1"}).get_json()["quiz"]
    for i in range(n):
        r = c.post(f"/api/teaching/quizzes/{q['id']}/questions", headers=h,
                   json={"prompt": f"Question number {i}?", "options": ["a", "b", "c", "d"], "correct_index": i % 4, "explanation": "because"})
        assert r.status_code == 201
    return q["id"]


def test_note_link_file_materials_and_student_visibility(school):
    c, ids, a1, a2, cn, os_ = school
    t1, s1, s3 = hdr(c, "t1"), hdr(c, "s1"), hdr(c, "s3")
    assert c.post(f"/api/teaching/assignments/{a1['id']}/materials", headers=t1, json={"title": "Notes", "kind": "note", "body_text": "# TCP basics"}).status_code == 201
    assert c.post(f"/api/teaching/assignments/{a1['id']}/materials", headers=t1, json={"title": "Bad", "kind": "link", "url": "javascript:alert(1)"}).status_code == 400
    assert c.post(f"/api/teaching/assignments/{a1['id']}/materials", headers=t1, json={"title": "Site", "kind": "link", "url": "https://example.com"}).status_code == 201
    up = c.post(f"/api/teaching/assignments/{a1['id']}/materials", headers=t1, content_type="multipart/form-data",
                data={"title": "Slides", "file": (io.BytesIO(b"%PDF-1.4 hello"), "slides.pdf")})
    assert up.status_code == 201 and up.get_json()["material"]["kind"] == "file"
    bad = c.post(f"/api/teaching/assignments/{a1['id']}/materials", headers=t1, content_type="multipart/form-data",
                 data={"title": "Evil", "file": (io.BytesIO(b"MZ"), "run.exe")})
    assert bad.status_code == 400
    mid = up.get_json()["material"]["id"]
    # section A student sees all three; section B student sees none (material is for section A only)
    assert len(c.get(f"/api/teaching/my-subjects/{cn['id']}/content", headers=s1).get_json()["materials"]) == 3
    assert c.get(f"/api/teaching/my-subjects/{cn['id']}/content", headers=s3).get_json()["materials"] == []
    assert c.get(f"/api/teaching/materials/{mid}/download", headers=s1).data.startswith(b"%PDF")
    assert c.get(f"/api/teaching/materials/{mid}/download", headers=s3).status_code == 404
    # notification went to section A students only
    assert any("New study material" in n["text"] for n in c.get("/api/notifications", headers=s1).get_json()["items"])
    assert not any("New study material" in n["text"] for n in c.get("/api/notifications", headers=s3).get_json()["items"])


def test_teachers_cannot_touch_each_others_content(school):
    c, ids, a1, a2, cn, os_ = school
    t1, t2 = hdr(c, "t1"), hdr(c, "t2")
    assert c.get(f"/api/teaching/assignments/{a1['id']}/materials", headers=t2).status_code == 404
    assert c.post(f"/api/teaching/assignments/{a1['id']}/quizzes", headers=t2, json={"title": "x"}).status_code == 404
    qid = mk_quiz(c, t1, a1["id"])
    assert c.get(f"/api/teaching/quizzes/{qid}", headers=t2).status_code == 404
    assert c.delete(f"/api/teaching/quizzes/{qid}", headers=t2).status_code == 404
    assert c.get(f"/api/teaching/assignments/{a1['id']}/quizzes", headers=hdr(c, "s1")).status_code == 403   # students can't use teacher routes


def test_quiz_manual_validation_publish_and_grading(school):
    c, ids, a1, a2, cn, os_ = school
    t1, s1, s3 = hdr(c, "t1"), hdr(c, "s1"), hdr(c, "s3")
    qid = mk_quiz(c, t1, a1["id"], n=2)                      # correct answers: index 0 and 1
    bad = lambda body: c.post(f"/api/teaching/quizzes/{qid}/questions", headers=t1, json=body).status_code
    assert bad({"prompt": "Dupes here?", "options": ["a", "A"], "correct_index": 0}) == 400
    assert bad({"prompt": "No correct?", "options": ["a", "b"], "correct_index": 5}) == 400
    assert bad({"prompt": "x", "options": ["a", "b"], "correct_index": 0}) == 400
    # a draft is invisible to students and cannot be taken
    assert c.get(f"/api/teaching/my-subjects/{cn['id']}/content", headers=s1).get_json()["quizzes"] == []
    assert c.get(f"/api/teaching/class-quizzes/{qid}/start", headers=s1).status_code == 404
    assert c.post(f"/api/teaching/quizzes/{qid}/publish", headers=t1, json={}).status_code == 200
    # section B student cannot see it; section A student can, and never receives the answers
    assert c.get(f"/api/teaching/class-quizzes/{qid}/start", headers=s3).status_code == 404
    start = c.get(f"/api/teaching/class-quizzes/{qid}/start", headers=s1).get_json()
    assert "correct_index" not in str(start)
    qs = start["questions"]
    # answer the first correctly, leave the second unanswered -> 1/2
    r = c.post(f"/api/teaching/class-quizzes/{qid}/submit", headers=s1, json={"answers": [{"question_id": qs[0]["id"], "chosen_index": 0}]}).get_json()
    assert r["correct"] == 1 and r["total"] == 2 and r["score_pct"] == 50.0 and r["answered"] == 1
    assert [d["is_correct"] for d in r["details"]] == [True, False]
    # identical double-submit is not a second attempt
    c.post(f"/api/teaching/class-quizzes/{qid}/submit", headers=s1, json={"answers": [{"question_id": qs[0]["id"], "chosen_index": 0}]})
    res = c.get(f"/api/teaching/quizzes/{qid}/results", headers=t1).get_json()
    row = next(x for x in res["results"] if x["name"] == "S1")
    assert row["attempts"] == 1 and row["best_score"] == 50.0
    assert {x["name"] for x in res["results"]} == {"S1", "S2"}      # section A only; S2 hasn't attempted
    # rejects answers for a foreign question id and duplicate answers
    assert c.post(f"/api/teaching/class-quizzes/{qid}/submit", headers=s1, json={"answers": [{"question_id": 999999, "chosen_index": 0}]}).status_code == 400
    assert c.post(f"/api/teaching/class-quizzes/{qid}/submit", headers=s1, json={"answers": [{"question_id": qs[0]["id"], "chosen_index": 0}, {"question_id": qs[0]["id"], "chosen_index": 1}]}).status_code == 400
    # publishing an empty quiz is refused
    empty = c.post(f"/api/teaching/assignments/{a1['id']}/quizzes", headers=t1, json={"title": "Empty"}).get_json()["quiz"]["id"]
    assert c.post(f"/api/teaching/quizzes/{empty}/publish", headers=t1, json={}).status_code == 400


def _fake_ai(monkeypatch, payload=None, fail=False):
    monkeypatch.setattr(generator, "ai_enabled", lambda: True)

    def fake(system, user, temperature=0.4):
        if fail:
            raise generator.LLMError("boom")
        return payload
    monkeypatch.setattr(generator, "_llm_json", fake)


GOOD = {"questions": [
    {"prompt": "What does TCP guarantee?", "options": ["Ordered delivery", "Nothing", "Colour", "Speed"], "correct_index": 0, "explanation": "Reliable, ordered."},
    {"prompt": "What does TCP guarantee?", "options": ["x1", "x2", "x3", "x4"], "correct_index": 1},          # duplicate prompt -> dropped
    {"prompt": "Broken question?", "options": ["only one"], "correct_index": 0},                              # invalid -> dropped
    {"prompt": "Which layer is IP on?", "options": ["Network", "Physical", "Session", "App"], "correct_index": 0, "explanation": "Layer 3."},
]}


def test_ai_quiz_creation_adds_only_valid_questions(school, monkeypatch):
    c, ids, a1, a2, cn, os_ = school
    t1 = hdr(c, "t1")
    _fake_ai(monkeypatch, GOOD)
    r = c.post(f"/api/teaching/assignments/{a1['id']}/quizzes", headers=t1,
               json={"title": "AI quiz", "mode": "ai", "ai": {"topic": "TCP", "count": 5, "difficulty": "easy"}})
    assert r.status_code == 201
    qs = r.get_json()["quiz"]["questions"]
    assert [q["source"] for q in qs] == ["ai", "ai"] and len(qs) == 2
    # append more to the same quiz: the duplicate prompt is skipped
    more = c.post(f"/api/teaching/quizzes/{r.get_json()['quiz']['id']}/ai-generate", headers=t1, json={"topic": "TCP", "count": 5}).get_json()
    assert more["added"] == 0


def test_ai_failure_saves_nothing_and_no_fallback(school, monkeypatch):
    c, ids, a1, a2, cn, os_ = school
    t1 = hdr(c, "t1")
    _fake_ai(monkeypatch, fail=True)
    r = c.post(f"/api/teaching/assignments/{a1['id']}/quizzes", headers=t1, json={"title": "AI quiz", "mode": "ai", "ai": {"topic": "TCP"}})
    assert r.status_code == 503
    assert c.get(f"/api/teaching/assignments/{a1['id']}/quizzes", headers=t1).get_json()["quizzes"] == []   # no half-made quiz
    # without a topic or material there is nothing to ground the questions on
    _fake_ai(monkeypatch, GOOD)
    assert c.post(f"/api/teaching/assignments/{a1['id']}/quizzes", headers=t1, json={"title": "t", "mode": "ai", "ai": {}}).status_code == 400


def test_ai_questions_can_be_based_on_a_study_material(school, monkeypatch):
    c, ids, a1, a2, cn, os_ = school
    t1, seen = hdr(c, "t1"), {}
    mid = c.post(f"/api/teaching/assignments/{a1['id']}/materials", headers=t1, json={"title": "Routing", "kind": "note", "body_text": "OSPF is a link-state protocol."}).get_json()["material"]["id"]
    monkeypatch.setattr(generator, "ai_enabled", lambda: True)
    monkeypatch.setattr(generator, "_llm_json", lambda system, user, temperature=0.4: seen.update(user=user) or GOOD)
    r = c.post(f"/api/teaching/assignments/{a1['id']}/quizzes", headers=t1, json={"title": "From notes", "mode": "ai", "ai": {"material_id": mid, "count": 3}})
    assert r.status_code == 201 and "OSPF is a link-state protocol" in seen["user"]
    # a material from another teacher's assignment cannot be used
    other = c.post(f"/api/teaching/assignments/{a2['id']}/materials", headers=hdr(c, "t2"), json={"title": "x", "kind": "note", "body_text": "secret notes"}).get_json()["material"]["id"]
    assert c.post(f"/api/teaching/assignments/{a1['id']}/quizzes", headers=t1, json={"title": "y", "mode": "ai", "ai": {"material_id": other}}).status_code == 400


# ---------------------------------------------------------------- mixed formats, public sharing, teacher sync
def add_q(c, h, qid, body):
    return c.post(f"/api/teaching/quizzes/{qid}/questions", headers=h, json=body)


def test_teacher_can_author_all_three_formats_and_students_never_see_answers(school):
    c, ids, a1, a2, cn, os_ = school
    t1, s1 = hdr(c, "t1"), hdr(c, "s1")
    qid = c.post(f"/api/teaching/assignments/{a1['id']}/quizzes", headers=t1, json={"title": "Mixed"}).get_json()["quiz"]["id"]
    assert add_q(c, t1, qid, {"prompt": "TCP is connection-____", "qtype": "fill", "answers": ["oriented"]}).status_code == 400   # needs a real blank
    assert add_q(c, t1, qid, {"prompt": "TCP is a _____ protocol.", "qtype": "fill", "answers": ["reliable", "connection-oriented"], "topic": "TCP"}).status_code == 201
    assert add_q(c, t1, qid, {"prompt": "Match the protocol to its job", "qtype": "match", "topic": "Layers",
                              "pairs": [{"left": "HTTP", "right": "Web pages"}, {"left": "DNS", "right": "Name lookup"}, {"left": "SMTP", "right": "Email"}]}).status_code == 201
    assert add_q(c, t1, qid, {"prompt": "Match with duplicate sides", "qtype": "match", "pairs": [{"left": "a", "right": "1"}, {"left": "b", "right": "1"}]}).status_code == 400
    assert add_q(c, t1, qid, {"prompt": "Which layer routes packets?", "options": ["Network", "Link", "App", "Session"], "correct_index": 0, "topic": "Layers"}).status_code == 201
    c.post(f"/api/teaching/quizzes/{qid}/publish", headers=t1, json={})
    start = c.get(f"/api/teaching/class-quizzes/{qid}/start", headers=s1).get_json()
    assert {q["qtype"] for q in start["questions"]} == {"mcq", "fill", "match"}
    assert "correct_index" not in str(start) and "reliable" not in str(start) and "'answer'" not in str(start)
    # the teacher view round-trips the pairs and accepted answers
    tq = c.get(f"/api/teaching/quizzes/{qid}", headers=t1).get_json()["quiz"]["questions"]
    assert {q["qtype"] for q in tq} == {"mcq", "fill", "match"}
    match = next(q for q in tq if q["qtype"] == "match")
    assert {(p["left"], p["right"]) for p in match["pairs"]} == {("HTTP", "Web pages"), ("DNS", "Name lookup"), ("SMTP", "Email")}
    # grading: right fill (typed with different case), match all right, mcq wrong
    sq = {q["qtype"]: q for q in start["questions"]}
    right = {p["left"]: p["right"] for p in match["pairs"]}
    pick = [sq["match"]["right"].index(right[l]) for l in sq["match"]["left"]]
    ans = [{"question_id": sq["fill"]["id"], "answer": "  RELIABLE "}, {"question_id": sq["match"]["id"], "answer": pick},
           {"question_id": sq["mcq"]["id"], "answer": 3}]
    r = c.post(f"/api/teaching/class-quizzes/{qid}/submit", headers=s1, json={"answers": ans}).get_json()
    assert r["correct"] == 2 and r["total"] == 3 and r["attempt_id"]
    assert [w["label"] for w in r["weak_topics"]] == ["Layers"] or r["weak_topics"][0]["pct"] < 60
    # downloadable report for the student, and the teacher sees the same submission with the chosen answers
    assert c.get(f"/api/attempts/class/{r['attempt_id']}/report", headers=s1).data.startswith(b"%PDF")
    assert c.get(f"/api/attempts/class/{r['attempt_id']}", headers=hdr(c, "s2")).status_code == 404
    det = c.get(f"/api/teaching/quiz-attempts/student/{r['attempt_id']}", headers=t1).get_json()["snapshot"]
    assert len(det["items"]) == 3 and any(i.get("chosen_index") == 3 for i in det["items"])
    assert c.get(f"/api/teaching/quiz-attempts/student/{r['attempt_id']}", headers=hdr(c, "t2")).status_code == 404
    res = c.get(f"/api/teaching/quizzes/{qid}/results", headers=t1).get_json()
    assert res["weak_topics"] and res["questions"][0]["pct_correct"] <= res["questions"][-1]["pct_correct"]
    assert next(x for x in res["results"] if x["name"] == "S1")["last_attempt_id"] == r["attempt_id"]
    # history shows it
    assert c.get("/api/attempts", headers=s1).get_json()["attempts"][0]["kind"] == "class"
    # the teacher got a notification
    assert any("S1" in n["text"] for n in c.get("/api/notifications", headers=t1).get_json()["items"])


def test_public_quiz_sharing_needs_no_account(school):
    c, ids, a1, a2, cn, os_ = school
    t1, s1 = hdr(c, "t1"), hdr(c, "s1")
    qid = mk_quiz(c, t1, a1["id"], n=2)
    empty = c.post(f"/api/teaching/assignments/{a1['id']}/quizzes", headers=t1, json={"title": "Empty"}).get_json()["quiz"]["id"]
    assert c.post(f"/api/teaching/quizzes/{empty}/public", headers=t1, json={"enabled": True}).status_code == 400
    assert c.post(f"/api/teaching/quizzes/{qid}/public", headers=hdr(c, "t2"), json={"enabled": True}).status_code == 404   # not their quiz
    # not public yet -> link does not exist
    assert c.get("/api/public/quizzes/nope").status_code == 404
    pub = c.post(f"/api/teaching/quizzes/{qid}/public", headers=t1, json={"enabled": True}).get_json()["quiz"]
    token = pub["public_token"]
    assert pub["is_public"] and pub["public_path"] == f"/q/{token}"
    # students never receive the token
    assert token not in str(c.get(f"/api/teaching/my-subjects/{cn['id']}/content", headers=s1).get_json())
    # anonymous visitor (no Authorization header at all)
    anon = c
    info = anon.get(f"/api/public/quizzes/{token}").get_json()["quiz"]
    assert info["question_count"] == 2 and "questions" not in info
    assert anon.post(f"/api/public/quizzes/{token}/start", json={"name": ""}).status_code == 400          # name required
    start = anon.post(f"/api/public/quizzes/{token}/start", json={"name": "Guest One"}).get_json()
    assert len(start["questions"]) == 2 and "correct_index" not in str(start)
    qs = start["questions"]
    sub = anon.post(f"/api/public/quizzes/{token}/submit", json={"name": "Guest One", "details": {"email": "g@x.io", "roll_no": "7"},
                                                                  "answers": [{"question_id": qs[0]["id"], "answer": 0}, {"question_id": qs[1]["id"], "answer": 0}]})
    assert sub.status_code == 201
    body = sub.get_json()
    assert body["correct"] == 1 and body["total"] == 2 and body["result_token"] and len(body["details"]) == 2
    assert anon.post(f"/api/public/quizzes/{token}/submit", json={"name": "X", "answers": []}).status_code == 400
    assert anon.post(f"/api/public/quizzes/{token}/submit", json={"name": "Guest", "answers": [{"question_id": 999999, "answer": 0}]}).status_code == 400
    rep = anon.get(f"/api/public/results/{body['result_token']}/report")
    assert rep.status_code == 200 and rep.data.startswith(b"%PDF")
    assert anon.get("/api/public/results/not-a-real-token/report").status_code == 404
    # the teacher sees the public attempt, with details and answers
    res = c.get(f"/api/teaching/quizzes/{qid}/results", headers=t1).get_json()
    assert res["summary"]["public_attempts"] == 1 and res["public"][0]["name"] == "Guest One" and res["public"][0]["details"]["roll_no"] == "7"
    d = c.get(f"/api/teaching/quiz-attempts/public/{res['public'][0]['id']}", headers=t1).get_json()["snapshot"]
    assert len(d["items"]) == 2
    assert c.get(f"/api/teaching/quiz-attempts/public/{res['public'][0]['id']}/report", headers=t1).data.startswith(b"%PDF")
    # rotating the link kills the old one; switching off closes it
    new = c.post(f"/api/teaching/quizzes/{qid}/public", headers=t1, json={"enabled": True, "rotate": True}).get_json()["quiz"]["public_token"]
    assert new != token and anon.get(f"/api/public/quizzes/{token}").status_code == 404
    assert anon.get(f"/api/public/quizzes/{new}").status_code == 200
    c.post(f"/api/teaching/quizzes/{qid}/public", headers=t1, json={"enabled": False})
    assert anon.get(f"/api/public/quizzes/{new}").status_code == 404
    # a public attempt does not need (and a stray Authorization header does not break) enrolment
    c.post(f"/api/teaching/quizzes/{qid}/public", headers=t1, json={"enabled": True})
