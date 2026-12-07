"""Adaptive loop: grade quizzes, update knowledge states, inject
remedial / fast-track content, maintain timeline + progress.

Personalised content (remedial lessons, advanced challenges) is stored with
``owner_user_id`` so one learner's adaptation never alters the shared course.
Handlers call these functions and own the commit.
"""
from datetime import timedelta

from app.extensions import db
from app.models import (Course, Enrollment, KnowledgeState, Lesson, LessonProgress, Module, Notification, QuizAttempt, Response,
                        TeacherAssignment, TimelineEvent, now)
from app.services import generator, kt, quizkit
from app.services.packs import add_lesson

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
    """Questions of a generated quiz, in the stored (already interleaved and balanced) order."""
    return list(assessment.questions)


def core_lessons(module):
    """The shared (not per-learner) core lessons a student must finish before the module quiz opens."""
    return [l for l in module.lessons if l.owner_user_id is None and l.kind == "core"]


def module_status(user_id, module):
    lessons = core_lessons(module)
    ids = [l.id for l in lessons]
    done = LessonProgress.query.filter(LessonProgress.user_id == user_id, LessonProgress.lesson_id.in_(ids)).count() if ids else 0
    return {"total": len(ids), "done": done, "remaining": max(0, len(ids) - done), "unlocked": bool(ids) and done >= len(ids)}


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
    """Initial timeline when someone joins a course. Quizzes are NOT created here: each timeline item points at a module
    or the course, and the quiz itself is generated only when the student presses Attempt Quiz."""
    if TimelineEvent.query.filter_by(user_id=user.id, course_id=course.id).first():
        return
    t0 = now()
    if any(core_lessons(m) for m in course.modules):
        db.session.add(TimelineEvent(user_id=user.id, course_id=course.id, title=f"Diagnostic pre-test: {course.title}",
                                     event_type="quiz", due_date=t0 + timedelta(hours=6), ref_kind="diagnostic", ref_id=course.id))
    for i, m in enumerate(course.modules):
        db.session.add(TimelineEvent(user_id=user.id, course_id=course.id, title=f"Study: {m.title}", event_type="revision",
                                     due_date=t0 + timedelta(days=2 * i + 1), ref_kind="lesson",
                                     ref_id=m.lessons[0].id if m.lessons else None))
        if core_lessons(m):
            db.session.add(TimelineEvent(user_id=user.id, course_id=course.id, title=f"Quiz: {m.title}", event_type="quiz",
                                         due_date=t0 + timedelta(days=2 * i + 2), ref_kind="module", ref_id=m.id))


def notify(user_id, text):
    db.session.add(Notification(user_id=user_id, text=text[:300]))


def _lesson_for_tag(course_id, tag):
    for l in Lesson.query.join(Module).filter(Module.course_id == course_id, Lesson.owner_user_id.is_(None)).order_by(Module.order_index, Lesson.order_index):
        if tag in (l.concept_tags or []):
            return l
    return None


def inject_remedial(user, course, tag, wrong_prompts):
    """Add a personal remedial micro-lesson + timeline item. Practice questions are generated later, on request."""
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
    les_d, _ = generator.generate_remedial(course.title, tag, len(same), wrong_prompts)
    order = (db.session.query(db.func.max(Lesson.order_index)).filter_by(module_id=module.id).scalar() or 0) + 1
    lesson = add_lesson(module, les_d, order, owner_user_id=user.id)
    db.session.add(TimelineEvent(user_id=user.id, course_id=course.id, title=f"Remedial micro-lesson: {pretty(tag)}",
                                 event_type="remedial", due_date=now(), ref_kind="lesson", ref_id=lesson.id))
    notify(user.id, f"We added a simpler lesson on {pretty(tag)} to your timeline.")
    return lesson


def unlock_fast_track(user, course, en):
    if en.fast_track:
        return None
    en.fast_track = True
    tags = [k.concept_tag for k in KnowledgeState.query.filter_by(user_id=user.id, course_id=course.id)
            .order_by(KnowledgeState.mastery_probability.desc()).limit(6)]
    les_d, _ = generator.generate_advanced(course.title, tags)
    module = course.modules[-1]
    order = (db.session.query(db.func.max(Lesson.order_index)).filter_by(module_id=module.id).scalar() or 0) + 1
    lesson = add_lesson(module, les_d, order, owner_user_id=user.id)
    db.session.add(TimelineEvent(user_id=user.id, course_id=course.id, title="Fast-track challenge unlocked", event_type="advanced",
                                 due_date=now(), ref_kind="lesson", ref_id=lesson.id))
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


def _notify_teachers(user, course, assessment, score, module):
    """Every submitted course quiz is visible to the people who run the course; also drop them a notification."""
    if course.course_type != "classroom":
        return
    ids = {course.creator_id}
    if course.subject_id and course.class_id:
        for a in TeacherAssignment.query.filter_by(subject_id=course.subject_id, class_id=course.class_id):
            ids.add(a.teacher_id)
    ids.discard(user.id)
    where = f"{module.title}" if module else "the diagnostic"
    for tid in ids:
        notify(tid, f"{user.full_name} scored {round(score)}% on {where} ({course.title}).")


def submit_attempt(user, assessment, answers):
    """Grade server-side (all three question formats), update BKT for answered questions, apply adaptation rules and freeze
    a full review snapshot. Unanswered questions count as wrong but give no mastery evidence. Caller commits."""
    questions = list(assessment.questions)
    qmap = {q.id: q for q in questions}
    given, meta = {}, {}
    for a in answers[:200]:
        if not isinstance(a, dict):
            continue
        q = qmap.get(a.get("question_id"))
        if q is None or q.id in given:
            continue
        given[q.id] = a.get("answer", a.get("chosen_index"))
        meta[q.id] = a
    items, n_correct = quizkit.score_items(questions, given)
    answered = [i for i in items if i["answered"]]
    if not answered:
        raise ValueError("No valid answers submitted")
    attempt = QuizAttempt(user_id=user.id, assessment_id=assessment.id)
    db.session.add(attempt)
    db.session.flush()
    per_concept, total_t, hints = {}, 0.0, 0
    by_id = {i["question_id"]: i for i in items}
    for q in questions:
        it = by_id[q.id]
        if not it["answered"]:
            continue
        m = meta.get(q.id, {})
        try:
            t = min(max(float(m.get("time_s") or 0), 0.0), 3600.0)
        except (TypeError, ValueError):
            t = 0.0
        hint = bool(m.get("used_hint"))
        total_t += t
        hints += int(hint)
        db.session.add(Response(attempt_id=attempt.id, question_id=q.id, chosen_index=it.get("chosen_index"), is_correct=it["is_correct"],
                                time_s=t, used_hint=hint, answer_json=quizkit.normalize_answer(quizkit.qdict(q), given[q.id])))
        ks = get_state(user.id, assessment.course_id, q.concept_tag)
        ks.mastery_probability = kt.update_mastery(ks.mastery_probability, it["is_correct"], time_s=t or None, used_hint=hint, difficulty=q.difficulty)
        ks.attempts_count += 1
        ks.correct_count += int(it["is_correct"])
        ks.next_review_due = now() + kt.review_interval(ks.mastery_probability)
        per_concept.setdefault(q.concept_tag, []).append((it["is_correct"], q.prompt))
    score = n_correct / len(items)
    attempt.score_pct = round(score * 100, 1)
    attempt.total_time_s = total_t
    attempt.hints_used = hints
    course = db.session.get(Course, assessment.course_id)
    module = db.session.get(Module, assessment.module_id) if assessment.module_id else None
    en = Enrollment.query.filter_by(user_id=user.id, course_id=course.id).first()
    for ev in TimelineEvent.query.filter_by(user_id=user.id, status="pending"):
        if ((ev.ref_kind == "assessment" and ev.ref_id == assessment.id) or (assessment.kind == "module" and ev.ref_kind == "module" and ev.ref_id == assessment.module_id)
                or (assessment.kind == "diagnostic" and ev.ref_kind == "diagnostic" and ev.ref_id == course.id)):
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
    snap = quizkit.build_snapshot({"title": assessment.title, "kind": assessment.kind, "course_id": course.id, "course_title": course.title,
                                   "module_id": assessment.module_id, "module_title": module.title if module else None,
                                   "student_id": user.id, "student_name": user.full_name, "student_email": user.email,
                                   "score_pct": attempt.score_pct, "correct": n_correct, "total": len(items), "answered": len(answered),
                                   "time_s": total_t, "submitted_at": now().isoformat()}, items)
    attempt.snapshot_json = snap
    _notify_teachers(user, course, assessment, attempt.score_pct, module)
    return {"attempt_id": attempt.id, "assessment_id": assessment.id, "kind": assessment.kind, "title": assessment.title,
            "score_pct": attempt.score_pct, "correct": n_correct, "total": len(items), "answered": len(answered),
            "details": items, "weak_topics": snap["weak_topics"], "actions": actions,
            "mastery": {t: round(get_state(user.id, course.id, t).mastery_probability, 3) for t in per_concept},
            "course_id": course.id, "module_id": assessment.module_id}
