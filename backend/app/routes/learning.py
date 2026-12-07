from datetime import datetime, timedelta

from flask import Blueprint, g, request
from sqlalchemy import or_

from app.extensions import db
from app.models import (Assessment, Course, Enrollment, KnowledgeState, Message, Notification, QuizAttempt, TimelineEvent,
                        User, now)
from app.security import SUPER, api_user, can_view_course, err, ok
from app.services import adaptive, kt

bp = Blueprint("learning", __name__, url_prefix="/api")


def _body():
    return request.get_json(silent=True) or {}


def _assessment(aid):
    a = db.session.get(Assessment, aid)
    if not a or a.owner_user_id != g.user.id:   # quizzes are generated per student; nobody else's is reachable
        return None
    c = db.session.get(Course, a.course_id)
    return a if c and can_view_course(g.user, c) and Enrollment.query.filter_by(user_id=g.user.id, course_id=c.id).first() else None


# ------------------------------------------------------------- quizzes
@bp.get("/assessments/<int:aid>/start")
@api_user()
def start(aid):
    a = _assessment(aid)
    if not a:
        return err("Assessment not found", 404)
    qs = adaptive.serve_questions(g.user, a)
    if not qs:
        return err("This quiz has no questions", 404)
    done = QuizAttempt.query.filter_by(assessment_id=a.id, user_id=g.user.id).first() is not None
    return ok({"assessment": {"id": a.id, "title": a.title, "kind": a.kind, "course_id": a.course_id, "module_id": a.module_id,
                              "already_submitted": done},
               "questions": [q.public() for q in qs]})  # correct answers never leave the server


@bp.post("/assessments/<int:aid>/submit")
@api_user()
def submit(aid):
    a = _assessment(aid)
    if not a:
        return err("Assessment not found", 404)
    try:
        result = adaptive.submit_attempt(g.user, a, _body().get("answers") or [])
    except ValueError as e:
        db.session.rollback()
        return err(str(e))
    db.session.commit()
    return ok(result)


# ------------------------------------------------------------- timeline & dashboard
def _ev(e):
    action = {"quiz": "Open Quiz", "remedial": "Resume Module", "revision": "Resume Module", "advanced": "Attempt Quiz Now",
              "assignment": "Add Submission", "personal": None}.get(e.event_type)
    if e.ref_kind == "lesson" and e.event_type in ("advanced", "remedial"):
        action = "Start Lesson"
    return {"id": e.id, "title": e.title, "event_type": e.event_type, "due_date": e.due_date.isoformat(), "status": e.status,
            "course_id": e.course_id, "course_title": e.course.title if e.course else None, "ref_kind": e.ref_kind, "ref_id": e.ref_id,
            "action": action if e.status == "pending" else None, "overdue": e.status == "pending" and e.due_date < now(), "note": e.note}


@bp.get("/dashboard/timeline")
@api_user()
def timeline():
    rng, q, sort = request.args.get("range", "7d"), request.args.get("q", "").strip().lower(), request.args.get("sort", "date")
    qs = TimelineEvent.query.filter_by(user_id=g.user.id)
    t = now()
    if rng == "overdue":
        qs = qs.filter(TimelineEvent.status == "pending", TimelineEvent.due_date < t)
    elif rng in ("7d", "30d"):
        qs = qs.filter(TimelineEvent.status == "pending", TimelineEvent.due_date <= t + timedelta(days=7 if rng == "7d" else 30))
    if request.args.get("course_id", type=int):
        qs = qs.filter_by(course_id=request.args.get("course_id", type=int))
    items = [_ev(e) for e in qs.order_by(TimelineEvent.due_date).limit(300)]
    if q:
        items = [i for i in items if q in i["title"].lower() or q in (i["course_title"] or "").lower()]
    if sort == "course":
        items.sort(key=lambda i: ((i["course_title"] or "~"), i["due_date"]))
    return ok({"events": items})


@bp.get("/dashboard/calendar")
@api_user()
def calendar():
    try:
        y, m = map(int, request.args.get("month", now().strftime("%Y-%m")).split("-"))
        start = datetime(y, m, 1)
        end = datetime(y + (m == 12), m % 12 + 1, 1)
    except ValueError:
        return err("month must be YYYY-MM")
    qs = TimelineEvent.query.filter(TimelineEvent.user_id == g.user.id, TimelineEvent.due_date >= start, TimelineEvent.due_date < end)
    if request.args.get("course_id", type=int):
        qs = qs.filter_by(course_id=request.args.get("course_id", type=int))
    return ok({"events": [_ev(e) for e in qs.order_by(TimelineEvent.due_date)]})


@bp.post("/timeline")
@api_user()
def create_event():
    d = _body()
    title = str(d.get("title", "")).strip()[:180]
    try:
        due = datetime.fromisoformat(str(d.get("due_date", "")).replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return err("due_date must be an ISO date/time")
    cid = d.get("course_id")
    if cid and not Enrollment.query.filter_by(user_id=g.user.id, course_id=cid).first():
        return err("Course not found", 404)
    if not title:
        return err("Title required")
    e = TimelineEvent(user_id=g.user.id, course_id=cid or None, title=title, event_type="personal", due_date=due)
    db.session.add(e)
    db.session.commit()
    return ok({"event": _ev(e)}, 201)


def _own_event(eid):
    e = db.session.get(TimelineEvent, eid)
    return e if e and e.user_id == g.user.id else None


@bp.post("/timeline/<int:eid>/complete")
@api_user()
def complete_event(eid):
    e = _own_event(eid)
    if not e:
        return err("Event not found", 404)
    e.status = "done"
    if "note" in _body():
        e.note = str(_body()["note"])[:5000]
    db.session.commit()
    return ok({"event": _ev(e)})


@bp.delete("/timeline/<int:eid>")
@api_user()
def delete_event(eid):
    e = _own_event(eid)
    if not e or e.event_type != "personal":
        return err("Only personal events can be deleted", 404 if not e else 403)
    db.session.delete(e)
    db.session.commit()
    return ok()


@bp.get("/dashboard/mastery")
@api_user()
def mastery():
    ks = KnowledgeState.query.filter_by(user_id=g.user.id).all()
    titles = {c.id: c.title for c in Course.query.filter(Course.id.in_({k.course_id for k in ks} or {0}))}
    concepts = [{"course_id": k.course_id, "course_title": titles.get(k.course_id), "concept_tag": k.concept_tag, "name": adaptive.pretty(k.concept_tag),
                 "mastery": round(k.mastery_probability, 3), "attempts": k.attempts_count,
                 "due": k.next_review_due.isoformat() if k.next_review_due else None} for k in ks]
    concepts.sort(key=lambda c: c["mastery"])
    recs = []
    for c in concepts[:3]:
        if c["mastery"] < 0.6:
            recs.append({"text": f"Strengthen {c['name']} ({round(c['mastery'] * 100)}%)", "course_id": c["course_id"], "kind": "remedial"})
    for c in sorted(concepts, key=lambda c: c["due"] or "z"):
        if c["due"] and c["due"] <= now().isoformat() and c["mastery"] < kt.MASTERED_P and len(recs) < 5:
            recs.append({"text": f"Revision due: {c['name']}", "course_id": c["course_id"], "kind": "revision"})
    for en in Enrollment.query.filter_by(user_id=g.user.id, status="active"):
        if not en.diagnostic_done and len(recs) < 6:
            recs.append({"text": f"Take the diagnostic for {en.course.title} to personalise it", "course_id": en.course_id, "kind": "diagnostic"})
    overall = round(sum(c["mastery"] for c in concepts) / len(concepts), 3) if concepts else None
    return ok({"overall": overall, "concepts": concepts, "recommendations": recs[:6]})


@bp.get("/dashboard/activity")
@api_user()
def activity():
    u = g.user
    attempts = QuizAttempt.query.filter_by(user_id=u.id).order_by(QuizAttempt.submitted_at.desc()).limit(30).all()
    return ok({"first_access": u.first_login_at.isoformat() if u.first_login_at else None,
               "last_access": u.last_login_at.isoformat() if u.last_login_at else None, "login_count": u.login_count,
               "attempts": [{"id": a.id, "assessment": a.assessment_id, "score_pct": a.score_pct, "time_s": a.total_time_s,
                             "hints": a.hints_used, "at": a.submitted_at.isoformat()} for a in attempts]})


# ------------------------------------------------------------- notifications
@bp.get("/notifications")
@api_user()
def notifications():
    rows = Notification.query.filter_by(user_id=g.user.id).order_by(Notification.created_at.desc()).limit(30).all()
    unread = Notification.query.filter_by(user_id=g.user.id, is_read=False).count()
    dm = Message.query.filter_by(recipient_id=g.user.id, is_read=False).count()
    return ok({"unread": unread, "unread_messages": dm,
               "items": [{"id": n.id, "text": n.text, "is_read": n.is_read, "created_at": n.created_at.isoformat()} for n in rows]})


@bp.post("/notifications/read-all")
@api_user()
def read_all():
    Notification.query.filter_by(user_id=g.user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    return ok()


# ------------------------------------------------------------- direct messages (same institution)
def _can_dm(me, other):
    if not other or not other.is_active or other.id == me.id:
        return False
    return me.role == SUPER or other.role == SUPER or (me.tenant_id is not None and me.tenant_id == other.tenant_id)


@bp.get("/messages/contacts")
@api_user()
def contacts():
    if g.user.role == SUPER:
        qs = User.query.filter(User.id != g.user.id)
    elif g.user.tenant_id:
        qs = User.query.filter(User.tenant_id == g.user.tenant_id, User.id != g.user.id)
    else:
        qs = User.query.filter(User.role == SUPER)
    return ok({"contacts": [{"id": u.id, "name": u.full_name, "role": u.role} for u in qs.order_by(User.full_name).limit(200)]})


@bp.get("/messages")
@api_user()
def threads():
    me = g.user.id
    rows = Message.query.filter(or_(Message.sender_id == me, Message.recipient_id == me)).order_by(Message.created_at.desc()).limit(500).all()
    seen = {}
    for m in rows:
        other = m.recipient_id if m.sender_id == me else m.sender_id
        t = seen.setdefault(other, {"user_id": other, "last": m.body[:80], "at": m.created_at.isoformat(), "unread": 0})
        if m.recipient_id == me and not m.is_read:
            t["unread"] += 1
    names = {u.id: u.full_name for u in User.query.filter(User.id.in_(seen.keys() or [0]))}
    return ok({"threads": [{**t, "name": names.get(t["user_id"], "Unknown")} for t in seen.values()]})


@bp.get("/messages/<int:uid>")
@api_user()
def conversation(uid):
    me = g.user.id
    rows = Message.query.filter(or_((Message.sender_id == me) & (Message.recipient_id == uid),
                                    (Message.sender_id == uid) & (Message.recipient_id == me))).order_by(Message.created_at).limit(300).all()
    Message.query.filter_by(sender_id=uid, recipient_id=me, is_read=False).update({"is_read": True})
    db.session.commit()
    return ok({"messages": [{"id": m.id, "mine": m.sender_id == me, "body": m.body, "at": m.created_at.isoformat()} for m in rows]})


@bp.post("/messages")
@api_user()
def send_message():
    d = _body()
    other, text = db.session.get(User, d.get("recipient_id") or 0), str(d.get("body", "")).strip()
    if not _can_dm(g.user, other):
        return err("You can't message that user", 403)
    if not text or len(text) > 4000:
        return err("Message must be 1-4000 characters")
    db.session.add(Message(sender_id=g.user.id, recipient_id=other.id, body=text))
    adaptive.notify(other.id, f"New message from {g.user.full_name}")
    db.session.commit()
    return ok(status=201)
