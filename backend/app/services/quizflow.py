"""Create a quiz for ONE student, on demand. Glue between the database and ``quizgen``.

Handlers call ``create_quiz`` and own the commit.
"""
import random
from datetime import timedelta

from app.extensions import db
from app.models import Assessment, KnowledgeState, Lesson, Module, Question, QuizAttempt, now
from app.services import adaptive, quizgen, quizkit

REUSE_MINUTES = 10  # a double click or page refresh reuses the quiz that was just made instead of making another


class QuizBlocked(Exception):
    """The student is not allowed to start this quiz yet (for example, lessons left in the module)."""


def lesson_inputs(lessons):
    return [{"id": l.id, "title": l.title, "content_md": l.content_md or "", "concept_tags": list(l.concept_tags or []),
             "flashcards": list(l.flashcards or []), "cheat_sheet": l.cheat_sheet or ""} for l in lessons]


def mastery_map(user_id, course_id):
    return {k.concept_tag: k.mastery_probability for k in KnowledgeState.query.filter_by(user_id=user_id, course_id=course_id)}


def previous_keys(user_id, course_id, module_id, kinds, limit=3):
    """Identity keys of the questions in this student's last few quizzes, so the next one is fresh."""
    q = Assessment.query.filter(Assessment.owner_user_id == user_id, Assessment.course_id == course_id, Assessment.kind.in_(kinds))
    if module_id:
        q = q.filter(Assessment.module_id == module_id)
    keys = []
    for a in q.order_by(Assessment.id.desc()).limit(limit):
        keys += [quizkit.qkey(x) for x in a.questions]
    return keys


def missed_concepts(attempt):
    snap = attempt.snapshot_json or {}
    return list(dict.fromkeys(i["concept_tag"] for i in snap.get("items", []) if i.get("concept_tag") and not i.get("is_correct")))


def _core(course_id, module_id=None, tags=None):
    q = Lesson.query.join(Module).filter(Module.course_id == course_id, Lesson.owner_user_id.is_(None), Lesson.kind == "core")
    if module_id:
        q = q.filter(Lesson.module_id == module_id)
    lessons = q.order_by(Module.order_index, Lesson.order_index).all()
    if tags:
        wanted = set(tags)
        picked = [l for l in lessons if wanted & set(l.concept_tags or [])]
        lessons = picked or lessons
    return lessons


def create_quiz(user, course, *, module=None, kind="module", focus=(), concept_tags=None, retry=False, use_llm=True, difficulty=None):
    """Generate and store a new quiz owned by ``user``. Returns the Assessment (flushed, not committed)."""
    if kind == "module":
        if module is None or module.course_id != course.id:
            raise QuizBlocked("Module not found")
        status = adaptive.module_status(user.id, module)
        if status["total"] == 0:
            raise QuizBlocked("This module has no lessons yet.")
        if not status["unlocked"]:
            n = status["remaining"]
            raise QuizBlocked(f"Complete all lessons in this module first ({n} left).")
        if not retry:   # reuse a quiz that was generated moments ago and not attempted yet
            for a in Assessment.query.filter_by(owner_user_id=user.id, course_id=course.id, module_id=module.id, kind="module") \
                    .order_by(Assessment.id.desc()).limit(1):
                fresh = a.created_at and now() - a.created_at < timedelta(minutes=REUSE_MINUTES)
                if fresh and a.questions and not QuizAttempt.query.filter_by(assessment_id=a.id).first():
                    return a
    lessons = _core(course.id, module.id if module else None, concept_tags)
    if kind == "diagnostic" and len(lessons) > 12:
        lessons = random.sample(lessons, 12)
    if not lessons:
        raise QuizBlocked("This course has no lessons to build a quiz from yet.")
    per_type = {"module": quizgen.per_type_for(len(lessons)), "diagnostic": 3, "practice": 3}[kind]
    exclude = previous_keys(user.id, course.id, module.id if module else None, ("module",) if kind == "module" else (kind,))
    try:
        questions = quizgen.generate_quiz(lesson_inputs(lessons), mastery_map(user.id, course.id), per_type=per_type, focus=focus,
                                          exclude_prompts=exclude, use_llm=use_llm, difficulty=difficulty)
    except quizgen.QuizGenerationError as exc:
        raise QuizBlocked(str(exc)) from exc
    if kind == "module":
        n = Assessment.query.filter_by(owner_user_id=user.id, course_id=course.id, module_id=module.id, kind="module").count()
        title = f"{module.title} — Quiz" + (f" (retry {n})" if n else "")
    elif kind == "diagnostic":
        title = "Diagnostic Pre-Test"
    else:
        names = ", ".join(adaptive.pretty(t) for t in (concept_tags or [])[:2]) or "Mixed review"
        title = f"Practice: {names}"
    a = Assessment(course_id=course.id, module_id=module.id if module else None, title=title, kind=kind, owner_user_id=user.id)
    db.session.add(a)
    db.session.flush()
    for q in questions:
        db.session.add(Question(assessment_id=a.id, concept_tag=q["concept_tag"], difficulty=q["difficulty"], prompt=q["prompt"],
                                options=q["options"], correct_index=q["correct_index"], explanation=q.get("explanation", ""),
                                hint=q.get("hint", ""), qtype=q["qtype"], data=q["data"] or None))
    db.session.flush()
    return a
