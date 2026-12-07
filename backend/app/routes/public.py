"""Public quizzes: a teacher's quiz opened through a shareable link. No account, no enrolment.

These endpoints have no login. They only ever expose a quiz whose teacher switched "Publish Publicly" on, never the
correct answers before submission, and nothing about the class, students or other attempts.
"""
import secrets
import time
from collections import defaultdict, deque

from flask import Blueprint, request

from app.extensions import db
from app.models import ClassQuiz, PublicQuizAttempt, Subject, User, now
from app.routes.quizzes import send_report
from app.routes.teaching import _time, grade_quiz, parse_answers
from app.security import err, ok
from app.services import quizkit

bp = Blueprint("public", __name__, url_prefix="/api/public")

_HITS = defaultdict(deque)     # (bucket, client) -> timestamps; per process, enough to blunt casual abuse


def _limited(bucket, limit, per_seconds=3600):
    fwd = (request.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
    key = (bucket, fwd or request.remote_addr or "?")
    q, t = _HITS[key], time.time()
    while q and t - q[0] > per_seconds:
        q.popleft()
    if len(q) >= limit:
        return True
    q.append(t)
    return False


def _quiz(token):
    q = ClassQuiz.query.filter_by(public_token=str(token)[:40]).first()
    return q if q and q.is_public and q.questions else None


def _body():
    return request.get_json(silent=True) or {}


def _who(d):
    name = " ".join(str(d.get("name") or "").split())[:80]
    info = d.get("details") if isinstance(d.get("details"), dict) else {}
    clean = {k: " ".join(str(info.get(k) or "").split())[:120] for k in ("email", "roll_no", "organisation") if info.get(k)}
    return name, clean


@bp.get("/quizzes/<token>")
def info(token):
    q = _quiz(token)
    if not q:
        return err("This quiz link is not active.", 404)
    sub, teacher = db.session.get(Subject, q.subject_id), db.session.get(User, q.teacher_id)
    return ok({"quiz": {"title": q.title, "description": q.description or "", "time_limit_min": q.time_limit_min,
                        "question_count": len(q.questions), "subject": sub.name if sub else None,
                        "teacher": teacher.full_name if teacher else None}})


@bp.post("/quizzes/<token>/start")
def start(token):
    q = _quiz(token)
    if not q:
        return err("This quiz link is not active.", 404)
    if _limited("start", 60):
        return err("Too many attempts from this connection. Please try again later.", 429)
    name, _ = _who(_body())
    if len(name) < 2:
        return err("Please enter your name to begin")
    return ok({"quiz": {"title": q.title, "description": q.description or "", "time_limit_min": q.time_limit_min},
               "questions": [x.public() for x in q.questions]})


@bp.post("/quizzes/<token>/submit")
def submit(token):
    q, d = _quiz(token), _body()
    if not q:
        return err("This quiz link is not active.", 404)
    if _limited("submit", 20):
        return err("Too many submissions from this connection. Please try again later.", 429)
    name, details = _who(d)
    if len(name) < 2:
        return err("Please enter your name")
    given, bad = parse_answers(d, q.questions)
    if bad:
        return err(bad)
    items, correct, _ = grade_quiz(q, given)
    total, t = len(q.questions), _time(d)
    score = round(100.0 * correct / total, 1)
    sub = db.session.get(Subject, q.subject_id)
    snap = quizkit.build_snapshot({"title": q.title, "subject": sub.name if sub else None, "student_name": name,
                                   "student_email": details.get("email"), "score_pct": score, "correct": correct, "total": total,
                                   "answered": sum(1 for i in items if i["answered"]), "time_s": t,
                                   "submitted_at": now().isoformat()}, items)
    at = PublicQuizAttempt(quiz_id=q.id, participant_name=name, details=details, result_token=secrets.token_urlsafe(16),
                           score_pct=score, correct_count=correct, total=total, time_s=t, snapshot_json=snap)
    db.session.add(at)
    db.session.commit()
    return ok({"score_pct": score, "correct": correct, "total": total, "answered": snap["meta"]["answered"], "details": items,
               "weak_topics": snap["weak_topics"], "result_token": at.result_token}, 201)


@bp.get("/results/<token>/report")
def report(token):
    """The participant's own result report; the unguessable result token is the only credential."""
    at = PublicQuizAttempt.query.filter_by(result_token=str(token)[:40]).first()
    if not at:
        return err("Result not found", 404)
    return send_report(at.snapshot_json or {}, at.submitted_at, at.time_s)
