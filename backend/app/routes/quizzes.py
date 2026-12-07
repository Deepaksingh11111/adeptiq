"""On-demand quizzes for course modules, retry, saved quiz history, downloadable reports and the teacher's view of submissions."""
from flask import Blueprint, Response as FlaskResponse, g, request

from app.extensions import db
from app.models import (Assessment, ClassQuiz, ClassQuizAttempt, Course, Enrollment, Module, Question, QuizAttempt, Subject, User)
from app.routes.admin import get_settings
from app.security import STAFF, SUPER, CADMIN, api_user, can_view_course, err, ok
from app.services import adaptive, quizflow, quizkit, reports

bp = Blueprint("quizzes", __name__, url_prefix="/api")


def _body():
    return request.get_json(silent=True) or {}


def _use_llm():
    return bool(get_settings().get("ai_generation_enabled", True))


def _enrolled_course(cid):
    c = db.session.get(Course, cid)
    if not c or not Enrollment.query.filter_by(user_id=g.user.id, course_id=cid).first():
        return None
    return c


def _made(a):
    qs = list(a.questions)
    return ok({"assessment_id": a.id, "question_count": len(qs), "types": quizkit.type_counts([quizkit.qdict(q) for q in qs])}, 201)


def _generate(course, **kw):
    try:
        a = quizflow.create_quiz(g.user, course, use_llm=_use_llm(), **kw)
    except quizflow.QuizBlocked as exc:
        db.session.rollback()
        return err(str(exc), 409, code="QUIZ_UNAVAILABLE")
    db.session.commit()
    return _made(a)


# ------------------------------------------------------------------ generate on demand
@bp.post("/modules/<int:mid>/quiz")
@api_user()
def module_quiz(mid):
    """Attempt Quiz: built now, for this student, only once every lesson in the module is complete."""
    m = db.session.get(Module, mid)
    c = _enrolled_course(m.course_id) if m else None
    if not c:
        return err("Module not found", 404)
    return _generate(c, module=m, kind="module")


@bp.post("/courses/<int:cid>/diagnostic")
@api_user()
def diagnostic_quiz(cid):
    c = _enrolled_course(cid)
    if not c:
        return err("Course not found", 404)
    return _generate(c, kind="diagnostic")


@bp.post("/courses/<int:cid>/practice")
@api_user()
def practice_quiz(cid):
    """Targeted practice on chosen concepts (weak-topic alerts, the revision feed, remedial lessons)."""
    c, d = _enrolled_course(cid), _body()
    tags = [str(t)[:120] for t in (d.get("concept_tags") or [])][:5]
    if not c or not tags:
        return err("Choose a concept to practise" if c else "Course not found", 400 if c else 404)
    return _generate(c, kind="practice", concept_tags=tags, focus=tags, difficulty="hard" if d.get("level") == "hard" else None)


@bp.post("/attempts/<int:aid>/retry")
@api_user()
def retry(aid):
    """A fresh set of questions aimed at the concepts this attempt got wrong, in the same interactive format."""
    at = db.session.get(QuizAttempt, aid)
    a = db.session.get(Assessment, at.assessment_id) if at else None
    c = _enrolled_course(a.course_id) if a else None
    if not at or at.user_id != g.user.id or not c or a.owner_user_id != g.user.id:
        return err("Attempt not found", 404)
    focus = quizflow.missed_concepts(at)
    if not focus:                                   # perfect score: practise the weakest concepts instead
        mastery = quizflow.mastery_map(g.user.id, c.id)
        tags = list(dict.fromkeys(q.concept_tag for q in a.questions))
        focus = sorted(tags, key=lambda t: mastery.get(t, 0.3))[:2]
    if a.kind == "module":
        return _generate(c, module=db.session.get(Module, a.module_id), kind="module", focus=focus, retry=True)
    if a.kind == "diagnostic":
        return _generate(c, kind="diagnostic", focus=focus, retry=True)
    return _generate(c, kind="practice", concept_tags=focus, focus=focus, retry=True)


# ------------------------------------------------------------------ attempts: snapshots, access, history
def _legacy_snapshot(kind, at):
    """Attempts saved before snapshots existed: rebuild the review from the stored questions and answers."""
    if kind == "course":
        a = db.session.get(Assessment, at.assessment_id)
        given = {r.question_id: r.answer_json if r.answer_json is not None else r.chosen_index for r in at.responses}
        qs = list(a.questions) if a else []
        title, extra = (a.title if a else "Quiz"), {"course_id": a.course_id if a else None}
        who = db.session.get(User, at.user_id)
    else:
        qz = db.session.get(ClassQuiz, at.quiz_id)
        given = {int(k): v for k, v in (at.answers or {}).items()}
        qs = list(qz.questions) if qz else []
        title, extra = (qz.title if qz else "Quiz"), {}
        who = db.session.get(User, at.student_id)
    items, correct = quizkit.score_items(qs, given)
    meta = {"title": title, "student_name": who.full_name if who else "", "score_pct": at.score_pct, "correct": correct,
            "total": len(items), "answered": sum(1 for i in items if i["answered"]), **extra}
    return quizkit.build_snapshot(meta, items)


def _can_see_class_attempt(user, at):
    qz = db.session.get(ClassQuiz, at.quiz_id)
    if not qz:
        return False
    if user.id == at.student_id or user.id == qz.teacher_id or user.role == SUPER:
        return True
    owner = db.session.get(User, qz.teacher_id)
    return user.role == CADMIN and owner is not None and owner.tenant_id == user.tenant_id


def _load(kind, aid):
    """(attempt, snapshot) the current user may see, else (None, None)."""
    if kind == "course":
        at = db.session.get(QuizAttempt, aid)
        a = db.session.get(Assessment, at.assessment_id) if at else None
        c = db.session.get(Course, a.course_id) if a else None
        if not at or not c or not (at.user_id == g.user.id or (g.user.role in STAFF and c.course_type == "classroom" and can_view_course(g.user, c))):
            return None, None
        return at, at.snapshot_json or _legacy_snapshot(kind, at)
    if kind == "class":
        at = db.session.get(ClassQuizAttempt, aid)
        if not at or not _can_see_class_attempt(g.user, at):
            return None, None
        return at, at.snapshot_json or _legacy_snapshot(kind, at)
    return None, None


def report_ctx(snap, submitted_at, time_s=None):
    m = snap.get("meta") or {}
    return {"title": m.get("title") or "Quiz", "subtitle": " - ".join(x for x in (m.get("course_title") or m.get("subject"), m.get("module_title")) if x),
            "participant": m.get("student_name"), "email": m.get("student_email"), "submitted_at": submitted_at.isoformat() if submitted_at else "",
            "score_pct": m.get("score_pct") or 0, "correct": m.get("correct", 0), "total": m.get("total", 0), "answered": m.get("answered", 0),
            "time_s": time_s if time_s is not None else m.get("time_s", 0), "weak_topics": snap.get("weak_topics") or [], "items": snap.get("items") or []}


def send_report(snap, submitted_at, time_s):
    fmt = "html" if request.args.get("format") == "html" else "pdf"
    body, mime, name = reports.render(report_ctx(snap, submitted_at, time_s), fmt)
    return FlaskResponse(body, mimetype=mime, headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})


@bp.get("/attempts/<kind>/<int:aid>")
@api_user()
def attempt_detail(kind, aid):
    at, snap = _load(kind, aid)
    if not at:
        return err("Attempt not found", 404)
    return ok({"attempt": {"id": at.id, "kind": kind, "score_pct": at.score_pct, "submitted_at": at.submitted_at.isoformat()},
               "snapshot": snap})


@bp.get("/attempts/<kind>/<int:aid>/report")
@api_user()
def attempt_report(kind, aid):
    at, snap = _load(kind, aid)
    if not at:
        return err("Attempt not found", 404)
    return send_report(snap, at.submitted_at, getattr(at, "total_time_s", None) if kind == "course" else at.time_s)


@bp.get("/attempts")
@api_user()
def history():
    """The student's permanent Quiz History (course quizzes and teacher quizzes together, newest first)."""
    u, want_course = g.user, request.args.get("course_id", type=int)
    out = []
    rows = (db.session.query(QuizAttempt, Assessment, Course).join(Assessment, Assessment.id == QuizAttempt.assessment_id)
            .join(Course, Course.id == Assessment.course_id).filter(QuizAttempt.user_id == u.id))
    if want_course:
        rows = rows.filter(Course.id == want_course)
    for at, a, c in rows.order_by(QuizAttempt.id.desc()).limit(300):
        snap = at.snapshot_json or {}
        m = snap.get("meta") or {}
        out.append({"kind": "course", "id": at.id, "title": a.title, "context": c.title, "quiz_kind": a.kind, "score_pct": at.score_pct,
                    "correct": m.get("correct"), "total": m.get("total"), "weak_topics": [w["label"] for w in snap.get("weak_topics", [])],
                    "submitted_at": at.submitted_at.isoformat()})
    if not want_course:
        rows = (db.session.query(ClassQuizAttempt, ClassQuiz, Subject).join(ClassQuiz, ClassQuiz.id == ClassQuizAttempt.quiz_id)
                .join(Subject, Subject.id == ClassQuiz.subject_id).filter(ClassQuizAttempt.student_id == u.id))
        for at, qz, sub in rows.order_by(ClassQuizAttempt.id.desc()).limit(300):
            snap = at.snapshot_json or {}
            out.append({"kind": "class", "id": at.id, "title": qz.title, "context": sub.name, "quiz_kind": "class", "score_pct": at.score_pct,
                        "correct": at.correct_count, "total": at.total, "weak_topics": [w["label"] for w in snap.get("weak_topics", [])],
                        "submitted_at": at.submitted_at.isoformat()})
    out.sort(key=lambda x: x["submitted_at"], reverse=True)
    scores = [x["score_pct"] for x in out]
    return ok({"attempts": out, "summary": {"count": len(out), "average": round(sum(scores) / len(scores), 1) if scores else None,
                                            "best": max(scores) if scores else None}})


# ------------------------------------------------------------------ teacher side: every submission is visible
@bp.get("/courses/<int:cid>/quiz-submissions")
@api_user(*STAFF)
def course_submissions(cid):
    c = db.session.get(Course, cid)
    if not c or not can_view_course(g.user, c):
        return err("Course not found", 404)
    rows = (db.session.query(QuizAttempt, Assessment).join(Assessment, Assessment.id == QuizAttempt.assessment_id)
            .filter(Assessment.course_id == cid).order_by(QuizAttempt.id.desc()).limit(300).all())
    names = {u.id: u for u in User.query.filter(User.id.in_({at.user_id for at, _ in rows} or {0}))}
    out = []
    for at, a in rows:
        if at.user_id == c.creator_id:
            continue
        snap = at.snapshot_json or {}
        m = snap.get("meta") or {}
        u = names.get(at.user_id)
        out.append({"attempt_id": at.id, "student_id": at.user_id, "student": u.full_name if u else "?", "email": u.email if u else "",
                    "title": a.title, "module": m.get("module_title"), "quiz_kind": a.kind, "score_pct": at.score_pct,
                    "correct": m.get("correct"), "total": m.get("total"),
                    "weak_topics": [w["label"] for w in snap.get("weak_topics", [])], "submitted_at": at.submitted_at.isoformat()})
    return ok({"submissions": out})
