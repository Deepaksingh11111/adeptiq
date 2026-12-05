"""Adaptive loop: serve tiered questions, grade, update knowledge states, inject
remedial / fast-track content, maintain timeline + progress.

Personalised content (remedial lessons, advanced challenges) is stored with
``owner_user_id`` so one learner's adaptation never alters the shared course.
Handlers call these functions and own the commit.
"""
from datetime import timedelta

from app.extensions import db
from app.models import (Assessment, Course, Enrollment, KnowledgeState, Lesson, LessonProgress, Module, Notification, Question,
                        QuizAttempt, Response, TimelineEvent, now)
from app.services import generator, kt
from app.services.packs import add_lesson, _add_questions

TIER_ORDER = ("easy", "medium", "hard")


def pretty(tag):
    return tag.replace("_", " ").title()


def get_state(user_id, course_id, tag):
    ks = KnowledgeState.query.filter_by(user_id=user_id, course_id=course_id, concept_tag=tag).first()
    if not ks:
        ks = KnowledgeState(user_id=user_id, course_id=course_id, concept_tag=tag,
                            mastery_probability=kt.P_INIT, attempts_count=0, correct_count=0)
        db.session.add(ks)
        db.session.flush()
    return ks


def visible_assessment(user, a):
    return a.owner_user_id in (None, user.id)


def serve_questions(user, assessment):
    """Diagnostic: every question. Others: one question per concept at the tier matching mastery."""
    qs = list(assessment.questions)
    if assessment.kind == "diagnostic":
        return qs
    by_tag = {}
    for q in qs:
        by_tag.setdefault(q.concept_tag, []).append(q)
    out = []
    for tag, items in by_tag.items():
        p = get_state(user.id, assessment.course_id, tag).mastery_probability
        want = TIER_ORDER.index(kt.tier_for(p))
        items.sort(key=lambda q: (abs(TIER_ORDER.index(q.difficulty) - want), q.id))
        out.append(items[0])
    return out


def recalc_progress(user_id, course_id):
    core = [l.id for l in Lesson.query.join(Module).filter(Module.course_id == course_id, Lesson.owner_user_id.is_(None),
                                                            Lesson.kind == "core").all()]
    en = Enrollment.query.filter_by(user_id=user_id, course_id=course_id).first()
    if not en:
        return 0.0
    done = LessonProgress.query.filter(LessonProgress.user_id == user_id, LessonProgress.lesson_id.in_(core)).count() if core else 0
    en.progress_pct = round(done / len(core) * 100, 1) if core else 0.0
    return en.progress_pct


def seed_timeline(user, course):
    """Initial adaptive timeline when someone joins a course (diagnostic first, then module quizzes)."""
    if TimelineEvent.query.filter_by(user_id=user.id, course_id=course.id).first():
        return
    t0 = now()
    d = Assessment.query.filter_by(course_id=course.id, kind="diagnostic").first()
    if d:
        db.session.add(TimelineEvent(user_id=user.id, course_id=course.id, title=f"Diagnostic pre-test: {course.title}",
                                     event_type="quiz", due_date=t0 + timedelta(hours=6), ref_kind="assessment", ref_id=d.id))
    for i, m in enumerate(course.modules):
        a = Assessment.query.filter_by(course_id=course.id, module_id=m.id, kind="module").first()
        db.session.add(TimelineEvent(user_id=user.id, course_id=course.id, title=f"Study: {m.title}", event_type="revision",
                                     due_date=t0 + timedelta(days=2 * i + 1), ref_kind="lesson",
                                     ref_id=m.lessons[0].id if m.lessons else None))
        if a:
            db.session.add(TimelineEvent(user_id=user.id, course_id=course.id, title=f"Quiz: {m.title}", event_type="quiz",
                                         due_date=t0 + timedelta(days=2 * i + 2), ref_kind="assessment", ref_id=a.id))


def notify(user_id, text):
    db.session.add(Notification(user_id=user_id, text=text[:300]))


def _lesson_for_tag(course_id, tag):
    for l in Lesson.query.join(Module).filter(Module.course_id == course_id, Lesson.owner_user_id.is_(None)).order_by(Module.order_index, Lesson.order_index):
        if tag in (l.concept_tags or []):
            return l
    return None


def inject_remedial(user, course, tag, wrong_prompts):
    """Add a personal remedial micro-lesson + practice quiz + timeline items. Returns the lesson or None."""
    mine = Lesson.query.join(Module).filter(Module.course_id == course.id, Lesson.owner_user_id == user.id,
                                            Lesson.kind == "remedial").all()
    same = [l for l in mine if tag in (l.concept_tags or [])]
    for l in same:  # one open remedial per concept at a time
        if not LessonProgress.query.filter_by(user_id=user.id, lesson_id=l.id).first():
            return None
    base = _lesson_for_tag(course.id, tag)
    module = base.module if base else (course.modules[0] if course.modules else None)
    if not module:
        return None
    les_d, qs = generator.generate_remedial(course.title, tag, len(same), wrong_prompts)
    order = (db.session.query(db.func.max(Lesson.order_index)).filter_by(module_id=module.id).scalar() or 0) + 1
    lesson = add_lesson(module, les_d, order, owner_user_id=user.id)
    a = Assessment(course_id=course.id, module_id=module.id, title=f"Practice: {pretty(tag)}", kind="remedial", owner_user_id=user.id)
    db.session.add(a)
    db.session.flush()
    _add_questions(a.id, qs)
    t0 = now()
    db.session.add(TimelineEvent(user_id=user.id, course_id=course.id, title=f"Remedial micro-lesson: {pretty(tag)}",
                                 event_type="remedial", due_date=t0, ref_kind="lesson", ref_id=lesson.id))
    db.session.add(TimelineEvent(user_id=user.id, course_id=course.id, title=f"Targeted practice: {pretty(tag)}",
                                 event_type="remedial", due_date=t0 + timedelta(days=1), ref_kind="assessment", ref_id=a.id))
    notify(user.id, f"We added a simpler lesson and practice on {pretty(tag)} to your timeline.")
    return lesson


def unlock_fast_track(user, course, en):
    if en.fast_track:
        return None
    en.fast_track = True
    tags = [k.concept_tag for k in KnowledgeState.query.filter_by(user_id=user.id, course_id=course.id)
            .order_by(KnowledgeState.mastery_probability.desc()).limit(6)]
    les_d, qs = generator.generate_advanced(course.title, tags)
    module = course.modules[-1]
    order = (db.session.query(db.func.max(Lesson.order_index)).filter_by(module_id=module.id).scalar() or 0) + 1
    lesson = add_lesson(module, les_d, order, owner_user_id=user.id)
    a = Assessment(course_id=course.id, module_id=module.id, title="Fast-Track Challenge Quiz", kind="advanced", owner_user_id=user.id)
    db.session.add(a)
    db.session.flush()
    _add_questions(a.id, qs)
    t0 = now()
    db.session.add(TimelineEvent(user_id=user.id, course_id=course.id, title="Fast-track challenge unlocked", event_type="advanced",
                                 due_date=t0, ref_kind="lesson", ref_id=lesson.id))
    db.session.add(TimelineEvent(user_id=user.id, course_id=course.id, title="Fast-track challenge quiz", event_type="advanced",
                                 due_date=t0 + timedelta(days=1), ref_kind="assessment", ref_id=a.id))
    notify(user.id, f"Great diagnostic! Advanced challenges are unlocked in {course.title}. You can skip the basics.")
    return lesson


def _upsert_revision(user, course, tag, due):
    title = f"Revise: {pretty(tag)}"
    ev = TimelineEvent.query.filter_by(user_id=user.id, course_id=course.id, title=title, status="pending").first()
    base = _lesson_for_tag(course.id, tag)
    if ev:
        ev.due_date = due
    else:
        db.session.add(TimelineEvent(user_id=user.id, course_id=course.id, title=title, event_type="revision", due_date=due,
                                     ref_kind="lesson" if base else None, ref_id=base.id if base else None))


def submit_attempt(user, assessment, answers):
    """Grade server-side, update BKT, apply adaptation rules. Returns the result dict (caller commits)."""
    qmap = {q.id: q for q in assessment.questions}
    attempt = QuizAttempt(user_id=user.id, assessment_id=assessment.id)
    db.session.add(attempt)
    db.session.flush()
    per_concept, details, seen = {}, [], set()
    total_t, hints = 0.0, 0
    for a in answers[:200]:
        if not isinstance(a, dict):
            continue
        q = qmap.get(a.get("question_id"))
        ci = a.get("chosen_index")
        if q is None or q.id in seen or not isinstance(ci, int) or isinstance(ci, bool):
            continue
        seen.add(q.id)
        correct = ci == q.correct_index
        try:
            t = min(max(float(a.get("time_s") or 0), 0.0), 3600.0)
        except (TypeError, ValueError):
            t = 0.0
        hint = bool(a.get("used_hint"))
        total_t += t
        hints += int(hint)
        db.session.add(Response(attempt_id=attempt.id, question_id=q.id, chosen_index=ci, is_correct=correct, time_s=t, used_hint=hint))
        ks = get_state(user.id, assessment.course_id, q.concept_tag)
        ks.mastery_probability = kt.update_mastery(ks.mastery_probability, correct, time_s=t or None, used_hint=hint, difficulty=q.difficulty)
        ks.attempts_count += 1
        ks.correct_count += int(correct)
        ks.next_review_due = now() + kt.review_interval(ks.mastery_probability)
        per_concept.setdefault(q.concept_tag, []).append((correct, q.prompt))
        details.append({"question_id": q.id, "correct": correct, "correct_index": q.correct_index,
                        "explanation": q.explanation, "concept_tag": q.concept_tag})
    if not seen:
        raise ValueError("No valid answers submitted")
    n_correct = sum(1 for d in details if d["correct"])
    score = n_correct / len(details)
    attempt.score_pct = round(score * 100, 1)
    attempt.total_time_s = total_t
    attempt.hints_used = hints
    course = db.session.get(Course, assessment.course_id)
    en = Enrollment.query.filter_by(user_id=user.id, course_id=course.id).first()
    for ev in TimelineEvent.query.filter_by(user_id=user.id, ref_kind="assessment", ref_id=assessment.id, status="pending"):
        ev.status = "done"

    actions = []
    weak = [(t, [p for c, p in v if not c]) for t, v in per_concept.items() if sum(c for c, _ in v) / len(v) < kt.REMEDIATE_SCORE]
    if assessment.kind == "diagnostic":
        if en:
            en.diagnostic_done = True
        if score >= kt.FAST_TRACK_SCORE:
            if en and unlock_fast_track(user, course, en):
                actions.append({"type": "fast_track", "message": "Advanced challenges unlocked. You can skip the basics."})
        elif score < kt.REMEDIATE_SCORE:
            for tag, wrong in weak[:3]:
                if inject_remedial(user, course, tag, wrong):
                    actions.append({"type": "remedial", "concept": tag, "message": f"Remedial lesson added for {pretty(tag)}."})
    else:
        for tag, wrong in weak[:2]:
            if inject_remedial(user, course, tag, wrong):
                actions.append({"type": "remedial", "concept": tag, "message": f"Remedial lesson added for {pretty(tag)}."})
    for tag in per_concept:
        ks = get_state(user.id, course.id, tag)
        if ks.mastery_probability < kt.MASTERED_P:
            _upsert_revision(user, course, tag, ks.next_review_due)
    if en:
        en.last_accessed_at = now()
    return {"attempt_id": attempt.id, "score_pct": attempt.score_pct, "correct": n_correct, "total": len(details),
            "details": details, "actions": actions,
            "mastery": {t: round(get_state(user.id, course.id, t).mastery_probability, 3) for t in per_concept}}
