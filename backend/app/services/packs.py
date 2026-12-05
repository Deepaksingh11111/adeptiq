"""Persist course packs, export them, and generate unique share codes."""
import secrets

from app.extensions import db
from app.models import Assessment, Course, Enrollment, Lesson, Module, Question, now
from app.services.generator import FORMAT

_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I confusion


def new_share_code():
    for _ in range(20):
        code = "ADQ-" + "".join(secrets.choice(_ALPHABET) for _ in range(4))
        if not Course.query.filter_by(share_code=code).first():
            return code
    raise RuntimeError("could not allocate a share code")


def _add_questions(assessment_id, questions):
    for q in questions:
        db.session.add(Question(assessment_id=assessment_id, concept_tag=q["concept_tag"], difficulty=q["difficulty"],
                                prompt=q["prompt"], options=q["options"], correct_index=q["correct_index"],
                                explanation=q.get("explanation", ""), hint=q.get("hint", "")))


def add_lesson(module, l, order, owner_user_id=None):
    lesson = Lesson(module_id=module.id, title=l["title"], content_md=l["content_md"], kind=l.get("kind", "core"),
                    difficulty_level=l["difficulty_level"], concept_tags=l["concept_tags"], order_index=order,
                    estimated_minutes=l["estimated_minutes"], flashcards=l["flashcards"], cheat_sheet=l["cheat_sheet"],
                    owner_user_id=owner_user_id)
    db.session.add(lesson)
    db.session.flush()
    return lesson


def create_course_from_pack(pack, creator, course_type, *, title=None, forked_from=None, tenant_id=None, code=None):
    """Create Course + modules/lessons/assessments (+ derived diagnostic) from a normalized pack."""
    c = pack["course"]
    course = Course(title=title or c["title"], description=c["description"], course_type=course_type,
                    creator_id=creator.id, tenant_id=tenant_id if course_type == "classroom" else None,
                    banner_style=c["banner_style"], code=code, share_code=new_share_code(),
                    forked_from_id=forked_from)
    db.session.add(course)
    db.session.flush()
    all_q = []
    for mi, m in enumerate(pack["modules"]):
        mod = Module(course_id=course.id, title=m["title"], summary=m["summary"], order_index=mi,
                     estimated_hours=m["estimated_hours"], difficulty_level=m["difficulty_level"])
        db.session.add(mod)
        db.session.flush()
        for li, l in enumerate(m["lessons"]):
            add_lesson(mod, l, li)
        if m["quiz"]:
            a = Assessment(course_id=course.id, module_id=mod.id, title=f"{m['title']} — Quiz", kind="module")
            db.session.add(a)
            db.session.flush()
            _add_questions(a.id, m["quiz"])
            all_q.extend(m["quiz"])
    diag = pack.get("diagnostic") or _derive_diagnostic(all_q)
    if diag:
        a = Assessment(course_id=course.id, title="Diagnostic Pre-Test", kind="diagnostic")
        db.session.add(a)
        db.session.flush()
        _add_questions(a.id, diag)
    course.syllabus_json = syllabus_of(pack)
    db.session.add(Enrollment(user_id=creator.id, course_id=course.id))
    db.session.flush()
    return course


def _derive_diagnostic(questions, limit=10):
    """One medium (else nearest) question per concept, spread across the course."""
    by_tag = {}
    for q in questions:
        by_tag.setdefault(q["concept_tag"], []).append(q)
    picked = []
    for qs in by_tag.values():
        qs.sort(key=lambda q: abs(("easy", "medium", "hard").index(q["difficulty"]) - 1))
        picked.append(qs[0])
    if len(picked) > limit:
        step = len(picked) / limit
        picked = [picked[int(i * step)] for i in range(limit)]
    return picked


def syllabus_of(pack):
    return {"units": [{"title": m["title"], "summary": m["summary"], "estimated_hours": m["estimated_hours"],
                       "topics": [l["title"] for l in m["lessons"]]} for m in pack["modules"]],
            "total_hours": round(sum(m["estimated_hours"] for m in pack["modules"]), 1)}


def export_pack(course):
    """Portable .adeptiq.json (includes answers, so only owners/staff may export)."""
    mods = []
    for m in course.modules:
        a = Assessment.query.filter_by(course_id=course.id, module_id=m.id, kind="module").first()
        mods.append({
            "title": m.title, "summary": m.summary, "estimated_hours": m.estimated_hours, "difficulty_level": m.difficulty_level,
            "lessons": [{"title": l.title, "content_md": l.content_md, "concept_tags": l.concept_tags or [],
                         "difficulty_level": l.difficulty_level, "estimated_minutes": l.estimated_minutes,
                         "flashcards": l.flashcards or [], "cheat_sheet": l.cheat_sheet, "kind": l.kind}
                        for l in m.lessons if l.kind == "core"],
            "quiz": [_qdict(q) for q in (a.questions if a else [])],
        })
    d = Assessment.query.filter_by(course_id=course.id, kind="diagnostic").first()
    return {"format": FORMAT, "version": 1,
            "course": {"title": course.title, "description": course.description, "banner_style": course.banner_style},
            "modules": mods, "diagnostic": [_qdict(q) for q in (d.questions if d else [])]}


def _qdict(q):
    return {"concept_tag": q.concept_tag, "difficulty": q.difficulty, "prompt": q.prompt, "options": q.options,
            "correct_index": q.correct_index, "explanation": q.explanation, "hint": q.hint}
