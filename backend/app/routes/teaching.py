"""What teachers and students see of the academic structure. Strictly limited to their own records."""
import io
import os
import secrets

from flask import Blueprint, g, request, send_file
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import (ClassQuiz, ClassQuizAttempt, ClassQuizQuestion, ClassSubject, Course, Notification, PublicQuizAttempt, SchoolClass,
                        StudentPlacement, StudyMaterial, Subject, TeacherAssignment, User, now)
from app.routes.quizzes import _legacy_snapshot, send_report
from app.routes.admin import get_settings
from app.security import CSTUDENT, TEACHER, api_user, err, ok
from app.services import classquiz, generator, quizkit, kt
from app.services.adaptive import get_state
from app.services.syllabus import extract_pdf_text

bp = Blueprint("teaching", __name__, url_prefix="/api/teaching")


def _students_of(a):
    qs = StudentPlacement.query.filter_by(class_id=a.class_id)
    if a.section_id:
        qs = qs.filter_by(section_id=a.section_id)
    return qs.all()


@bp.get("/overview")
@api_user(TEACHER)
def teacher_overview():
    items, students = [], set()
    for a in TeacherAssignment.query.filter_by(teacher_id=g.user.id).all():
        ps = _students_of(a)
        students.update(p.student_id for p in ps)
        items.append({"id": a.id, "subject_id": a.subject_id, "subject": a.subject.name, "subject_code": a.subject.code,
                      "class_id": a.class_id, "class": a.school_class.name, "section": a.section.name if a.section else None,
                      "student_count": len(ps)})
    return ok({"assignments": items, "totals": {"assignments": len(items), "classes": len({i["class_id"] for i in items}),
                                                "subjects": len({i["subject_id"] for i in items}), "students": len(students)}})


@bp.get("/assignments/<int:aid>/students")
@api_user(TEACHER)
def assignment_students(aid):
    a = db.session.get(TeacherAssignment, aid)
    if not a or a.teacher_id != g.user.id:        # a teacher can only open their own assignments
        return err("Assignment not found", 404)
    return ok({"students": [{"id": p.student.id, "name": p.student.full_name, "email": p.student.email,
                             "section": p.section.name if p.section else None} for p in _students_of(a)]})


@bp.get("/my-subjects")
@api_user(CSTUDENT)
def student_subjects():
    p = StudentPlacement.query.filter_by(student_id=g.user.id).order_by(StudentPlacement.id.desc()).first()
    if not p:
        return ok({"placement": None, "subjects": []})
    subs = db.session.query(Subject).join(ClassSubject, ClassSubject.subject_id == Subject.id).filter(ClassSubject.class_id == p.class_id).order_by(Subject.name)
    out = []
    for s in subs:
        teachers = [a.teacher.full_name for a in TeacherAssignment.query.filter_by(class_id=p.class_id, subject_id=s.id)
                    if a.section_id in (None, p.section_id)]
        out.append({"id": s.id, "code": s.code, "name": s.name, "semester": s.semester, "teachers": teachers})
    return ok({"placement": {"class": p.school_class.name, "section": p.section.name if p.section else None, "year": p.school_class.year.name},
               "subjects": out})


# =====================================================================================================
# Teacher content: study materials + quizzes for one subject of one class.
# A teacher can only touch content that (a) they created and (b) belongs to an assignment they still hold.
# Students only see content for their own class/section and a subject that is part of their class.
# =====================================================================================================
MAX_FILE = 8 * 1024 * 1024
MAX_QUESTIONS = 50
FILE_TYPES = {  # extension -> mime. The mime is chosen here, never taken from the client.
    "pdf": "application/pdf", "txt": "text/plain", "md": "text/markdown", "png": "image/png", "jpg": "image/jpeg",
    "jpeg": "image/jpeg", "doc": "application/msword",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "ppt": "application/vnd.ms-powerpoint",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "xls": "application/vnd.ms-excel", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


def _body():
    return request.get_json(silent=True) or {}


def _txt(v, n):
    return str(v or "").strip()[:n]


def _my_assignment(aid):
    a = db.session.get(TeacherAssignment, aid)
    return a if a and a.teacher_id == g.user.id else None


def _scope_filter(model, a):
    """Rows this teacher created for exactly this assignment's subject/class/section."""
    return model.query.filter_by(teacher_id=g.user.id, subject_id=a.subject_id, class_id=a.class_id, section_id=a.section_id)


def _holds_assignment(row):
    """Teacher must still be assigned to the row's subject + class (covers a whole-class or matching-section assignment)."""
    return TeacherAssignment.query.filter(
        TeacherAssignment.teacher_id == g.user.id, TeacherAssignment.subject_id == row.subject_id,
        TeacherAssignment.class_id == row.class_id,
        (TeacherAssignment.section_id.is_(None)) | (TeacherAssignment.section_id == row.section_id)).first() is not None


def _own_material(mid):
    m = db.session.get(StudyMaterial, mid)
    return m if m and m.teacher_id == g.user.id and _holds_assignment(m) else None


def _own_quiz(qid):
    q = db.session.get(ClassQuiz, qid)
    return q if q and q.teacher_id == g.user.id and _holds_assignment(q) else None


def _students_in(row):
    qs = StudentPlacement.query.filter_by(class_id=row.class_id)
    if row.section_id:
        qs = qs.filter_by(section_id=row.section_id)
    return qs.all()


def _notify_students(row, text):
    for p in _students_in(row):
        db.session.add(Notification(user_id=p.student_id, text=text[:300]))


def _material_dict(m, full=True):
    d = {"id": m.id, "title": m.title, "description": m.description or "", "kind": m.kind, "url": m.url,
         "file_name": m.file_name, "file_size": m.file_size, "subject_id": m.subject_id, "class_id": m.class_id,
         "section_id": m.section_id, "teacher": m.teacher.full_name if m.teacher else None,
         "created_at": m.created_at.isoformat() if m.created_at else None}
    if full:
        d["body_text"] = m.body_text or ""
    return d


def _quiz_dict(q, questions=False, teacher=False):
    d = {"id": q.id, "title": q.title, "description": q.description or "", "time_limit_min": q.time_limit_min,
         "is_published": q.is_published, "question_count": len(q.questions), "subject_id": q.subject_id,
         "class_id": q.class_id, "section_id": q.section_id,
         "created_at": q.created_at.isoformat() if q.created_at else None}
    if teacher:     # the public link is only ever shown to the teacher who owns the quiz
        d.update(is_public=bool(q.is_public), public_token=q.public_token,
                 public_path=f"/q/{q.public_token}" if q.public_token else None)
    if questions:
        d["questions"] = [x.teacher_dict() for x in q.questions]
    return d


def _check_question(d, base=None):
    """Validate a manual question payload (merged over ``base`` when editing). Returns (clean_dict, error).
    The clean dict holds exactly the ClassQuizQuestion columns."""
    base = base or {}
    pick = lambda k: d[k] if k in d else base.get(k)                    # noqa: E731
    qtype = base.get("qtype") or d.get("qtype") or "mcq"
    if qtype not in quizkit.QTYPES:
        return None, "Choose multiple choice, fill in the blank or match the following"
    prompt = _txt(pick("prompt"), 1000)
    if len(prompt) < 5:
        return None, "Write the question (at least 5 characters)"
    out = {"qtype": qtype, "prompt": prompt, "options": [], "correct_index": 0, "data": None,
           "explanation": _txt(pick("explanation"), 1500), "topic": _txt(pick("topic"), 120) or None}
    if qtype == "mcq":
        opts = pick("options")
        if not isinstance(opts, list) or not (2 <= len(opts) <= 6):
            return None, "Give between 2 and 6 answer options"
        opts = [_txt(o, 300) for o in opts]
        if any(not o for o in opts):
            return None, "Answer options cannot be empty"
        if len({o.lower() for o in opts}) != len(opts):
            return None, "Answer options must all be different"
        ci = pick("correct_index")
        if not isinstance(ci, int) or isinstance(ci, bool) or not (0 <= ci < len(opts)):
            return None, "Mark which option is correct"
        out.update(options=opts, correct_index=ci)
    elif qtype == "fill":
        built = quizkit.clean_item({"prompt": prompt, "answers": pick("answers") if isinstance(pick("answers"), list) else []}, "fill")
        if not built:
            return None, "Write the sentence with exactly one blank (_____), and give at least one accepted answer that is not already in the sentence"
        out.update(prompt=built["prompt"], data=built["data"])
    else:
        built = quizkit.clean_item({"prompt": prompt, "pairs": pick("pairs")}, "match", min_pairs=2)
        if not built:
            return None, "Give 2 to 6 pairs; every item on each side must be filled in and different"
        out.update(data=built["data"])
    return out, None


def _material_text(m):
    """Plain text of a material, used to ground AI questions. Empty if it cannot be read."""
    if m.kind == "note":
        return m.body_text or ""
    if m.kind == "file" and m.file_data:
        ext = (m.file_name or "").rsplit(".", 1)[-1].lower()
        try:
            if ext == "pdf":
                return extract_pdf_text(bytes(m.file_data))
            if ext in ("txt", "md"):
                return bytes(m.file_data).decode("utf-8", "replace")
        except Exception:  # unreadable PDF etc. -> just no grounding text
            return ""
    return ""


def _ai_questions(a_or_row, d):
    """Run AI generation from request fields; returns (questions, error_response)."""
    if not get_settings().get("ai_generation_enabled", True):
        return None, err("Automatic question generation is switched off by your administrator", 403)
    topic = _txt(d.get("topic"), 300)
    material = ""
    if d.get("material_id"):
        m = _own_material(int(d["material_id"])) if str(d["material_id"]).isdigit() else None
        if not m or (m.subject_id, m.class_id) != (a_or_row.subject_id, a_or_row.class_id):
            return None, err("Choose one of your own study materials for this class", 400)
        material = _material_text(m)
        if not topic:
            topic = m.title
    if not topic and not material:
        return None, err("Enter a topic or choose a study material to base the questions on", 400)
    try:
        count = int(d.get("count") or 5)
    except (TypeError, ValueError):
        return None, err("Number of questions must be a number", 400)
    if not 1 <= count <= 20:
        return None, err("Choose between 1 and 20 questions", 400)
    diff = d.get("difficulty") if d.get("difficulty") in ("easy", "medium", "hard") else "medium"
    try:
        qs = classquiz.generate_questions(a_or_row.subject.name, a_or_row.school_class.name, topic, count, diff, material)
    except generator.LLMError as exc:
        # nothing is saved on failure, so the teacher just presses Retry
        return None, err("Could not generate questions right now. Please try again." if generator.ai_enabled()
                         else "Automatic question generation is not available right now. Add the questions manually.", 503)
    return qs, None


# ------------------------------------------------------------------ teacher: materials
@bp.get("/assignments/<int:aid>/materials")
@api_user(TEACHER)
def list_materials(aid):
    a = _my_assignment(aid)
    if not a:
        return err("Assignment not found", 404)
    items = _scope_filter(StudyMaterial, a).order_by(StudyMaterial.id.desc()).all()
    return ok({"materials": [_material_dict(m) for m in items]})


@bp.post("/assignments/<int:aid>/materials")
@api_user(TEACHER)
def add_material(aid):
    """JSON for a note or link; multipart/form-data (field "file") for an uploaded document."""
    a = _my_assignment(aid)
    if not a:
        return err("Assignment not found", 404)
    multipart = bool(request.content_type and request.content_type.startswith("multipart/"))
    d = request.form if multipart else _body()
    f = request.files.get("file") if multipart else None
    title = _txt(d.get("title"), 200)
    if not title:
        return err("Give the material a title")
    kind = "file" if f else str(d.get("kind") or "note")
    m = StudyMaterial(teacher_id=g.user.id, subject_id=a.subject_id, class_id=a.class_id, section_id=a.section_id,
                      title=title, description=_txt(d.get("description"), 2000), kind=kind)
    if kind == "note":
        m.body_text = _txt(d.get("body_text"), 20000)
        if len(m.body_text) < 5:
            return err("Write the notes (at least a few words)")
    elif kind == "link":
        m.url = _txt(d.get("url"), 500)
        if not m.url.lower().startswith(("http://", "https://")):
            return err("Links must start with http:// or https://")
    elif kind == "file":
        if not f:
            return err("Choose a file to upload")
        raw = f.read(MAX_FILE + 1)
        ext = os.path.splitext(f.filename or "")[1].lower().lstrip(".")
        if ext not in FILE_TYPES:
            return err("Allowed files: " + ", ".join(sorted(FILE_TYPES)))
        if not raw:
            return err("That file is empty")
        if len(raw) > MAX_FILE:
            return err("Files can be at most 8 MB", 413)
        m.file_name = (secure_filename(f.filename) or f"material.{ext}")[:255]
        m.file_mime, m.file_size, m.file_data = FILE_TYPES[ext], len(raw), raw
    else:
        return err("Choose note, link or file")
    db.session.add(m)
    _notify_students(m, f"New study material in {a.subject.name}: {title}")
    db.session.commit()
    return ok({"material": _material_dict(m)}, 201)


@bp.patch("/materials/<int:mid>")
@api_user(TEACHER)
def edit_material(mid):
    m, d = _own_material(mid), _body()
    if not m:
        return err("Material not found", 404)
    if "title" in d:
        if not _txt(d["title"], 200):
            return err("Title cannot be empty")
        m.title = _txt(d["title"], 200)
    if "description" in d:
        m.description = _txt(d["description"], 2000)
    if "body_text" in d and m.kind == "note":
        if len(_txt(d["body_text"], 20000)) < 5:
            return err("Notes cannot be empty")
        m.body_text = _txt(d["body_text"], 20000)
    if "url" in d and m.kind == "link":
        u = _txt(d["url"], 500)
        if not u.lower().startswith(("http://", "https://")):
            return err("Links must start with http:// or https://")
        m.url = u
    db.session.commit()
    return ok({"material": _material_dict(m)})


@bp.delete("/materials/<int:mid>")
@api_user(TEACHER)
def delete_material(mid):
    m = _own_material(mid)
    if not m:
        return err("Material not found", 404)
    db.session.delete(m)
    db.session.commit()
    return ok()


def _can_read_material(user, m):
    if user.role == TEACHER:
        return m.teacher_id == user.id
    if user.role == CSTUDENT:
        p = _placement(user)
        return bool(p) and _in_scope(m, p)
    return False


@bp.get("/materials/<int:mid>/download")
@api_user(TEACHER, CSTUDENT)
def download_material(mid):
    m = db.session.get(StudyMaterial, mid)
    if not m or m.kind != "file" or not m.file_data or not _can_read_material(g.user, m):
        return err("File not found", 404)
    resp = send_file(io.BytesIO(bytes(m.file_data)), mimetype=m.file_mime or "application/octet-stream",
                     as_attachment=True, download_name=m.file_name or "material")
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


# ------------------------------------------------------------------ teacher: quizzes
@bp.get("/assignments/<int:aid>/quizzes")
@api_user(TEACHER)
def list_quizzes(aid):
    a = _my_assignment(aid)
    if not a:
        return err("Assignment not found", 404)
    items = _scope_filter(ClassQuiz, a).order_by(ClassQuiz.id.desc()).all()
    out = []
    for q in items:
        d = _quiz_dict(q, teacher=True)
        d["attempts"] = (ClassQuizAttempt.query.filter_by(quiz_id=q.id).count()
                         + PublicQuizAttempt.query.filter_by(quiz_id=q.id).count())
        out.append(d)
    return ok({"quizzes": out})


@bp.post("/assignments/<int:aid>/quizzes")
@api_user(TEACHER)
def create_quiz(aid):
    """Create a draft quiz. mode=manual makes an empty quiz; mode=ai also generates questions (all-or-nothing)."""
    a, d = _my_assignment(aid), _body()
    if not a:
        return err("Assignment not found", 404)
    title = _txt(d.get("title"), 200)
    if not title:
        return err("Give the quiz a title")
    limit = d.get("time_limit_min")
    try:
        limit = int(limit) if limit not in (None, "") else None
    except (TypeError, ValueError):
        return err("Time limit must be a number of minutes")
    if limit is not None and not 1 <= limit <= 300:
        return err("Time limit must be between 1 and 300 minutes")
    generated = []
    if d.get("mode") == "ai":
        generated, bad = _ai_questions(a, d.get("ai") or {})
        if bad:
            return bad
    elif d.get("mode") not in (None, "manual"):
        return err("mode must be manual or ai")
    q = ClassQuiz(teacher_id=g.user.id, subject_id=a.subject_id, class_id=a.class_id, section_id=a.section_id,
                  title=title, description=_txt(d.get("description"), 2000), time_limit_min=limit)
    for i, x in enumerate(generated):
        q.questions.append(ClassQuizQuestion(order_index=i, source="ai", **x))
    db.session.add(q)
    db.session.commit()
    return ok({"quiz": _quiz_dict(q, True, True)}, 201)


@bp.get("/quizzes/<int:qid>")
@api_user(TEACHER)
def quiz_detail(qid):
    q = _own_quiz(qid)
    if not q:
        return err("Quiz not found", 404)
    sub = db.session.get(Subject, q.subject_id)
    out = _quiz_dict(q, True, True)
    out["subject"] = sub.name if sub else None
    mine = TeacherAssignment.query.filter_by(teacher_id=g.user.id, subject_id=q.subject_id, class_id=q.class_id,
                                             section_id=q.section_id).first()
    out["assignment_id"] = mine.id if mine else None
    mats = StudyMaterial.query.filter_by(teacher_id=g.user.id, subject_id=q.subject_id, class_id=q.class_id,
                                         section_id=q.section_id).order_by(StudyMaterial.title).all()
    out["materials"] = [{"id": m.id, "title": m.title, "kind": m.kind} for m in mats]
    return ok({"quiz": out})


@bp.patch("/quizzes/<int:qid>")
@api_user(TEACHER)
def edit_quiz(qid):
    q, d = _own_quiz(qid), _body()
    if not q:
        return err("Quiz not found", 404)
    if "title" in d:
        if not _txt(d["title"], 200):
            return err("Title cannot be empty")
        q.title = _txt(d["title"], 200)
    if "description" in d:
        q.description = _txt(d["description"], 2000)
    if "time_limit_min" in d:
        v = d["time_limit_min"]
        try:
            v = int(v) if v not in (None, "") else None
        except (TypeError, ValueError):
            return err("Time limit must be a number of minutes")
        if v is not None and not 1 <= v <= 300:
            return err("Time limit must be between 1 and 300 minutes")
        q.time_limit_min = v
    db.session.commit()
    return ok({"quiz": _quiz_dict(q, True, True)})


@bp.delete("/quizzes/<int:qid>")
@api_user(TEACHER)
def delete_quiz(qid):
    q = _own_quiz(qid)
    if not q:
        return err("Quiz not found", 404)
    db.session.delete(q)
    db.session.commit()
    return ok()


@bp.post("/quizzes/<int:qid>/publish")
@api_user(TEACHER)
def publish_quiz(qid):
    q, d = _own_quiz(qid), _body()
    if not q:
        return err("Quiz not found", 404)
    want = bool(d.get("published", True))
    if want and not q.questions:
        return err("Add at least one question before publishing")
    first_time = want and not q.is_published and not ClassQuizAttempt.query.filter_by(quiz_id=q.id).first()
    q.is_published = want
    if first_time:
        _notify_students(q, f"New quiz in {db.session.get(Subject, q.subject_id).name}: {q.title}")
    db.session.commit()
    return ok({"quiz": _quiz_dict(q, teacher=True)})


@bp.post("/quizzes/<int:qid>/questions")
@api_user(TEACHER)
def add_question(qid):
    q = _own_quiz(qid)
    if not q:
        return err("Quiz not found", 404)
    if len(q.questions) >= MAX_QUESTIONS:
        return err(f"A quiz can have at most {MAX_QUESTIONS} questions")
    clean_q, bad = _check_question(_body())
    if bad:
        return err(bad)
    row = ClassQuizQuestion(quiz_id=q.id, order_index=len(q.questions), source="manual", **clean_q)
    db.session.add(row)
    db.session.commit()
    return ok({"question": row.teacher_dict()}, 201)


def _own_question(qid):
    row = db.session.get(ClassQuizQuestion, qid)
    return row if row and _own_quiz(row.quiz_id) else None


@bp.patch("/quiz-questions/<int:qid>")
@api_user(TEACHER)
def edit_question(qid):
    row = _own_question(qid)
    if not row:
        return err("Question not found", 404)
    clean_q, bad = _check_question(_body(), row.teacher_dict())
    if bad:
        return err(bad)
    for k, v in clean_q.items():
        setattr(row, k, v)
    db.session.commit()
    return ok({"question": row.teacher_dict()})


@bp.delete("/quiz-questions/<int:qid>")
@api_user(TEACHER)
def delete_question(qid):
    row = _own_question(qid)
    if not row:
        return err("Question not found", 404)
    quiz = row.quiz
    db.session.delete(row)
    db.session.flush()
    if quiz.is_published and not ClassQuizQuestion.query.filter_by(quiz_id=quiz.id).count():
        quiz.is_published = False          # an empty quiz must not stay visible to students
        quiz.is_public = False             # ...nor reachable through a public link
    db.session.commit()
    return ok()


@bp.post("/quizzes/<int:qid>/ai-generate")
@api_user(TEACHER)
def ai_generate(qid):
    """Append AI-written questions to an existing quiz. Nothing is saved if generation fails."""
    q = _own_quiz(qid)
    if not q:
        return err("Quiz not found", 404)
    room = MAX_QUESTIONS - len(q.questions)
    if room <= 0:
        return err(f"A quiz can have at most {MAX_QUESTIONS} questions")
    d = _body()
    try:
        d["count"] = min(int(d.get("count") or 5), room)
    except (TypeError, ValueError):
        return err("Number of questions must be a number")
    probe = type("Scope", (), {})()
    probe.subject, probe.school_class = db.session.get(Subject, q.subject_id), db.session.get(SchoolClass, q.class_id)
    probe.subject_id, probe.class_id = q.subject_id, q.class_id
    qs, bad = _ai_questions(probe, d)
    if bad:
        return bad
    base = len(q.questions)
    existing = {quizkit.qkey(x) for x in q.questions}
    added = 0
    for x in qs:
        if quizkit.qkey(x) in existing:
            continue
        existing.add(quizkit.qkey(x))
        db.session.add(ClassQuizQuestion(quiz_id=q.id, order_index=base + added, source="ai", **x))
        added += 1
    db.session.commit()
    db.session.refresh(q)
    return ok({"added": added, "quiz": _quiz_dict(q, True, True)})


@bp.get("/quizzes/<int:qid>/results")
@api_user(TEACHER)
def quiz_results(qid):
    """Everything submitted for this quiz, by enrolled students and by anyone using the public link."""
    q = _own_quiz(qid)
    if not q:
        return err("Quiz not found", 404)
    by_student, snaps = {}, []
    for at in ClassQuizAttempt.query.filter_by(quiz_id=q.id).order_by(ClassQuizAttempt.id):
        by_student.setdefault(at.student_id, []).append(at)
        snaps.append(at.snapshot_json or _legacy_snapshot("class", at))
    rows = []
    for p in _students_in(q):
        ats = by_student.get(p.student_id, [])
        rows.append({"student_id": p.student_id, "name": p.student.full_name, "email": p.student.email,
                     "attempts": len(ats), "best_score": max((x.score_pct for x in ats), default=None),
                     "last_score": ats[-1].score_pct if ats else None,
                     "last_at": ats[-1].submitted_at.isoformat() if ats else None,
                     "last_attempt_id": ats[-1].id if ats else None,
                     "weak_topics": [w["label"] for w in ((ats[-1].snapshot_json or {}).get("weak_topics") or [])] if ats else []})
    rows.sort(key=lambda r: (r["attempts"] == 0, r["name"].lower()))
    done = [r for r in rows if r["attempts"]]
    avg = round(sum(r["best_score"] for r in done) / len(done), 1) if done else None
    public = []
    for at in PublicQuizAttempt.query.filter_by(quiz_id=q.id).order_by(PublicQuizAttempt.id.desc()).limit(500):
        snaps.append(at.snapshot_json or {})
        public.append({"id": at.id, "name": at.participant_name, "details": at.details or {}, "score_pct": at.score_pct,
                       "correct": at.correct_count, "total": at.total, "submitted_at": at.submitted_at.isoformat(),
                       "weak_topics": [w["label"] for w in ((at.snapshot_json or {}).get("weak_topics") or [])]})
    per_q, topics = {}, {}
    for sn in snaps:
        for it in sn.get("items") or []:
            a = per_q.setdefault(it["question_id"], {"prompt": it["prompt"], "topic": it.get("concept_tag"), "right": 0, "n": 0})
            a["n"] += 1
            a["right"] += 1 if it.get("is_correct") else 0
            if it.get("concept_tag"):
                t = topics.setdefault(it["concept_tag"], [0, 0])
                t[0] += 1 if it.get("is_correct") else 0
                t[1] += 1
    questions = sorted(({"question_id": k, "prompt": v["prompt"], "topic": v["topic"], "attempts": v["n"],
                         "pct_correct": round(100.0 * v["right"] / v["n"])} for k, v in per_q.items()), key=lambda x: x["pct_correct"])
    weak = sorted(({"topic": t, "pct": round(100.0 * c / n), "answers": n} for t, (c, n) in topics.items() if n and 100.0 * c / n < quizkit.WEAK_BELOW),
                  key=lambda x: x["pct"])
    return ok({"results": rows, "public": public, "questions": questions, "weak_topics": weak,
               "summary": {"students": len(rows), "attempted": len(done), "average_best_score": avg, "public_attempts": len(public)}})


def _teacher_attempt(kind, aid):
    """(attempt, snapshot) when it belongs to a quiz this teacher owns."""
    model = {"student": ClassQuizAttempt, "public": PublicQuizAttempt}.get(kind)
    at = db.session.get(model, aid) if model else None
    if not at or not _own_quiz(at.quiz_id):
        return None, None
    if kind == "public":
        return at, at.snapshot_json or {}
    return at, at.snapshot_json or _legacy_snapshot("class", at)


@bp.get("/quiz-attempts/<kind>/<int:aid>")
@api_user(TEACHER)
def teacher_attempt(kind, aid):
    at, snap = _teacher_attempt(kind, aid)
    if not at:
        return err("Attempt not found", 404)
    return ok({"attempt": {"id": at.id, "kind": kind, "score_pct": at.score_pct, "submitted_at": at.submitted_at.isoformat()}, "snapshot": snap})


@bp.get("/quiz-attempts/<kind>/<int:aid>/report")
@api_user(TEACHER)
def teacher_attempt_report(kind, aid):
    at, snap = _teacher_attempt(kind, aid)
    if not at:
        return err("Attempt not found", 404)
    meta = dict(snap.get("meta") or {})
    if kind == "public":
        meta["student_name"] = at.participant_name
        snap = {**snap, "meta": meta}
    return send_report(snap, at.submitted_at, at.time_s)


@bp.post("/quizzes/<int:qid>/public")
@api_user(TEACHER)
def set_public(qid):
    """Publish Publicly: anyone with the link can enter their name and take the quiz, no enrolment needed."""
    q, d = _own_quiz(qid), _body()
    if not q:
        return err("Quiz not found", 404)
    want = bool(d.get("enabled", True))
    if want and not q.questions:
        return err("Add at least one question before sharing publicly")
    if want and (not q.public_token or d.get("rotate")):
        for _ in range(10):
            token = secrets.token_urlsafe(9)
            if not ClassQuiz.query.filter_by(public_token=token).first():
                q.public_token = token
                break
    q.is_public = want
    db.session.commit()
    return ok({"quiz": _quiz_dict(q, teacher=True)})


# ------------------------------------------------------------------ student side
def _placement(user):
    return StudentPlacement.query.filter_by(student_id=user.id).order_by(StudentPlacement.id.desc()).first()


def _in_scope(row, p):
    """Row is for the student's class, for their section (or the whole class), and the subject is in their class."""
    return (row.class_id == p.class_id and row.section_id in (None, p.section_id)
            and ClassSubject.query.filter_by(class_id=p.class_id, subject_id=row.subject_id).first() is not None)


@bp.get("/my-subjects/<int:sid>/content")
@api_user(CSTUDENT)
def student_subject_content(sid):
    p = _placement(g.user)
    sub = db.session.get(Subject, sid)
    if not p or not sub or not ClassSubject.query.filter_by(class_id=p.class_id, subject_id=sid).first():
        return err("Subject not found", 404)
    mats = [m for m in StudyMaterial.query.filter_by(subject_id=sid, class_id=p.class_id).order_by(StudyMaterial.id.desc())
            if _in_scope(m, p)]
    quizzes = []
    for q in ClassQuiz.query.filter_by(subject_id=sid, class_id=p.class_id, is_published=True).order_by(ClassQuiz.id.desc()):
        if not _in_scope(q, p) or not q.questions:
            continue
        ats = ClassQuizAttempt.query.filter_by(quiz_id=q.id, student_id=g.user.id).order_by(ClassQuizAttempt.id).all()
        d = _quiz_dict(q)
        d.update(attempts=len(ats), best_score=max((x.score_pct for x in ats), default=None),
                 last_score=ats[-1].score_pct if ats else None)
        quizzes.append(d)
    teachers = sorted({a.teacher.full_name for a in TeacherAssignment.query.filter_by(class_id=p.class_id, subject_id=sid)
                       if a.section_id in (None, p.section_id)})
    return ok({"subject": {"id": sub.id, "code": sub.code, "name": sub.name, "teachers": teachers},
               "materials": [_material_dict(m) for m in mats], "quizzes": quizzes})


def _student_quiz(qid):
    q, p = db.session.get(ClassQuiz, qid), _placement(g.user)
    return q if q and p and q.is_published and q.questions and _in_scope(q, p) else None


@bp.get("/class-quizzes/<int:qid>/start")
@api_user(CSTUDENT)
def quiz_start(qid):
    q = _student_quiz(qid)
    if not q:
        return err("Quiz not found", 404)
    return ok({"quiz": {"id": q.id, "title": q.title, "description": q.description or "", "time_limit_min": q.time_limit_min,
                        "subject": db.session.get(Subject, q.subject_id).name, "subject_id": q.subject_id},
               "questions": [x.public() for x in q.questions]})  # correct answers never leave the server


def parse_answers(d, questions):
    """({question_id: raw answer}, error). Shared by the student and the public submit."""
    given = {}
    for a in d.get("answers") or []:
        if not isinstance(a, dict) or not isinstance(a.get("question_id"), int):
            return None, "Invalid answers"
        if a["question_id"] in given:
            return None, "Each question can only be answered once"
        given[a["question_id"]] = a.get("answer", a.get("chosen_index"))
    if not set(given) <= {x.id for x in questions}:
        return None, "Answers include a question that is not part of this quiz"
    return given, None


def grade_quiz(q, given):
    """Grade every question (unanswered counts as wrong). Returns (items, correct, stored_answers, snapshot meta pieces)."""
    items, correct = quizkit.score_items(q.questions, given)
    stored = {str(x.id): quizkit.normalize_answer(quizkit.qdict(x), given.get(x.id)) for x in q.questions}
    return items, correct, stored


def _time(d):
    try:
        return max(0.0, min(float(d.get("time_s") or 0), 86400.0))
    except (TypeError, ValueError):
        return 0.0


def _result(at, items, snap):
    return {"attempt_id": at.id, "score_pct": at.score_pct, "correct": at.correct_count, "total": at.total,
            "answered": sum(1 for i in items if i["answered"]), "details": items, "weak_topics": snap["weak_topics"]}


@bp.post("/class-quizzes/<int:qid>/submit")
@api_user(CSTUDENT)
def quiz_submit(qid):
    q, d = _student_quiz(qid), _body()
    if not q:
        return err("Quiz not found", 404)
    given, bad = parse_answers(d, q.questions)
    if bad:
        return err(bad)
    items, correct, stored = grade_quiz(q, given)
    total, t = len(q.questions), _time(d)
    score = round(100.0 * correct / total, 1)
    sub = db.session.get(Subject, q.subject_id)
    snap = quizkit.build_snapshot({"title": q.title, "subject": sub.name if sub else None, "student_id": g.user.id,
                                   "student_name": g.user.full_name, "student_email": g.user.email, "score_pct": score,
                                   "correct": correct, "total": total, "answered": sum(1 for i in items if i["answered"]),
                                   "time_s": t, "submitted_at": now().isoformat()}, items)
    # Double-click / refresh protection: an identical submission within 10 seconds is the same attempt, not a new one.
    last = ClassQuizAttempt.query.filter_by(quiz_id=q.id, student_id=g.user.id).order_by(ClassQuizAttempt.id.desc()).first()
    if last and last.answers == stored and (now() - last.submitted_at).total_seconds() < 10:
        at = last
    else:
        at = ClassQuizAttempt(quiz_id=q.id, student_id=g.user.id, correct_count=correct, total=total, score_pct=score,
                              answers=stored, time_s=t, snapshot_json=snap)
        db.session.add(at)
        # Feed teacher-created classroom quizzes into the same BKT mastery engine used by
        # self-paced course quizzes. A matching classroom course is required because
        # KnowledgeState is scoped by (student, course, concept).
        linked_course = Course.query.filter_by(subject_id=q.subject_id, class_id=q.class_id).order_by(Course.id.desc()).first()
        mastery_updates = []
        if linked_course:
            per_topic = {}
            for item in items:
                tag = (item.get("concept_tag") or "").strip()
                if not tag:
                    continue
                bucket = per_topic.setdefault(tag, {"correct": 0, "total": 0})
                bucket["total"] += 1
                bucket["correct"] += int(bool(item.get("is_correct")))
            for tag, stats in per_topic.items():
                state = get_state(g.user.id, linked_course.id, tag)
                before = float(state.mastery_probability or kt.P_INIT)
                # Apply one evidence update per question, retaining the actual answer sequence.
                topic_items = [x for x in items if (x.get("concept_tag") or "").strip() == tag]
                for item in topic_items:
                    state.mastery_probability = kt.update_mastery(
                        state.mastery_probability, bool(item.get("is_correct")),
                        time_s=(t / max(1, total)), difficulty="medium")
                    state.attempts_count = (state.attempts_count or 0) + 1
                    state.correct_count = (state.correct_count or 0) + int(bool(item.get("is_correct")))
                state.next_review_due = now() + kt.review_interval(state.mastery_probability)
                mastery_updates.append({"topic": tag, "before": round(before, 3),
                                        "mastery": round(state.mastery_probability, 3),
                                        "accuracy": round(100 * stats["correct"] / stats["total"]),
                                        "next_review_due": state.next_review_due.isoformat()})
            if mastery_updates:
                db.session.add(Notification(user_id=g.user.id, text="Your learning mastery was updated from " + q.title + ". Check your personalized recommendations."))
        # automatic teacher sync: the full submission is stored above; the teacher is also told
        db.session.add(Notification(user_id=q.teacher_id, text=f"{g.user.full_name} scored {round(score)}% on {q.title}."[:300]))
        db.session.commit()
        snap["adaptive_mastery_updates"] = mastery_updates
        at.snapshot_json = snap
        db.session.commit()
    result = _result(at, items, snap)
    result["adaptive_mastery_updates"] = (at.snapshot_json or {}).get("adaptive_mastery_updates", [])
    return ok(result)
