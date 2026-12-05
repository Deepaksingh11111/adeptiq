import json
from datetime import datetime

from flask import Blueprint, Response as FlaskResponse, current_app, g, request

from app.extensions import db
from app.models import (Assessment, BatchMember, Course, Enrollment, KnowledgeState, Lesson, LessonProgress, Module,
                        QuizAttempt, TimelineEvent, User, now)
from app.security import (ADMINS, CADMIN, CSTUDENT, STAFF, SUPER, TEACHER, api_user, can_edit_course, can_view_course,
                          err, ok)
from app.routes.admin import get_settings
from app.services import generator
from app.services.adaptive import notify, pretty, recalc_progress, seed_timeline
from app.services.packs import add_lesson, create_course_from_pack, export_pack, new_share_code, syllabus_of
from app.services.syllabus import extract_pdf_text

bp = Blueprint("courses", __name__, url_prefix="/api")


# ------------------------------------------------------------- helpers
def mastery_avg(user_id, course_id):
    ks = KnowledgeState.query.filter_by(user_id=user_id, course_id=course_id).all()
    return round(sum(k.mastery_probability for k in ks) / len(ks), 3) if ks else None


def course_card(en):
    c = en.course
    d = c.to_dict(light=True)
    d.update(progress_pct=en.progress_pct or 0, mastery=mastery_avg(en.user_id, c.id), status=en.status,
             last_accessed_at=en.last_accessed_at.isoformat() if en.last_accessed_at else None,
             is_owner=c.creator_id == en.user_id, shared_with_me=bool(c.forked_from_id) or (c.creator_id != en.user_id and c.course_type == "self_paced"))
    return d


def visible_lesson(user, l):
    return l.owner_user_id in (None, user.id)


def refresh_syllabus(course):
    db.session.flush()
    db.session.refresh(course)
    course.syllabus_json = syllabus_of({"modules": [
        {"title": m.title, "summary": m.summary, "estimated_hours": m.estimated_hours,
         "lessons": [{"title": l.title} for l in m.lessons if l.kind == "core" and l.owner_user_id is None]} for m in course.modules]})


def join(user, course):
    if not Enrollment.query.filter_by(user_id=user.id, course_id=course.id).first():
        db.session.add(Enrollment(user_id=user.id, course_id=course.id))
        db.session.flush()
    seed_timeline(user, course)


def delete_course(course):
    cid = course.id
    Course.query.filter_by(forked_from_id=cid).update({"forked_from_id": None})
    lids = [l.id for l in Lesson.query.join(Module).filter(Module.course_id == cid)]
    if lids:
        LessonProgress.query.filter(LessonProgress.lesson_id.in_(lids)).delete(synchronize_session=False)
    for a in Assessment.query.filter_by(course_id=cid).all():
        QuizAttempt.query.filter_by(assessment_id=a.id).delete(synchronize_session=False)
        db.session.delete(a)
    for M in (Enrollment, KnowledgeState, TimelineEvent):
        M.query.filter_by(course_id=cid).delete(synchronize_session=False)
    db.session.delete(course)


def _body():
    return request.get_json(silent=True) or {}


# ------------------------------------------------------------- listing
@bp.get("/courses")
@api_user()
def list_courses():
    f, q, sort = request.args.get("filter", "all"), request.args.get("q", "").strip().lower(), request.args.get("sort", "accessed")
    ens = Enrollment.query.filter_by(user_id=g.user.id).join(Course).all()
    cards = [course_card(e) for e in ens]
    if f == "archived":
        cards = [c for c in cards if c["status"] == "archived"]
    else:
        cards = [c for c in cards if c["status"] != "archived"]
    rules = {"in_progress": lambda c: 0 < c["progress_pct"] < 100 or (c["progress_pct"] == 0 and c["mastery"] is not None),
             "completed": lambda c: c["progress_pct"] >= 100, "self_paced": lambda c: c["course_type"] == "self_paced",
             "classroom": lambda c: c["course_type"] == "classroom", "shared": lambda c: c["shared_with_me"]}
    if f in rules:
        cards = [c for c in cards if rules[f](c)]
    if q:
        cards = [c for c in cards if q in c["title"].lower() or q in (c["description"] or "").lower()]
    if sort == "mastery":
        cards.sort(key=lambda c: c["mastery"] if c["mastery"] is not None else -1, reverse=True)
    else:
        cards.sort(key=lambda c: c["last_accessed_at"] or "", reverse=True)
    return ok({"courses": cards})


# ------------------------------------------------------------- creation
def _creation_type(user, requested):
    if user.role in (TEACHER, CADMIN) and requested != "self_paced":
        return "classroom"
    if user.role == SUPER and requested == "classroom":
        return "classroom"
    return "self_paced"


@bp.post("/courses/generate")
@api_user()
def generate():
    if request.content_type and request.content_type.startswith("multipart/"):
        d, f = request.form, request.files.get("file")
    else:
        d, f = _body(), None
    topic, text = str(d.get("topic", "")).strip(), str(d.get("syllabus_text", ""))
    if f:
        raw = f.read()
        try:
            text = extract_pdf_text(raw) if f.filename.lower().endswith(".pdf") else raw.decode("utf-8", "replace")
        except Exception:
            return err("Could not read that file. Use PDF, TXT or JSON.")
    if not topic and not text.strip():
        return err("Enter a topic/goal or provide a syllabus")
    level = d.get("level") if d.get("level") in ("Beginner", "Intermediate", "Advanced") else "Beginner"
    ctype = _creation_type(g.user, d.get("course_type"))
    if ctype == "classroom" and not g.user.tenant_id:
        return err("Classroom courses need an institution")
    try:
        pack, source = generator.generate_pack(topic, text[:30000], level, use_ai=get_settings()["ai_generation_enabled"] and str(d.get("use_ai", "true")).lower() != "false")
        course = create_course_from_pack(pack, g.user, ctype, tenant_id=g.user.tenant_id)
    except ValueError as e:
        return err(f"Generated content was invalid: {e}", 502)
    seed_timeline(g.user, course)
    db.session.commit()
    return ok({"course": course.to_dict(), "source": source}, 201)


@bp.post("/courses/import")
@api_user()
def import_pack():
    d = _body()
    try:
        pack = generator.normalize_pack(d.get("pack", d))
    except (ValueError, TypeError) as e:
        return err(f"Invalid course pack: {e}")
    course = create_course_from_pack(pack, g.user, _creation_type(g.user, d.get("course_type")), tenant_id=g.user.tenant_id)
    seed_timeline(g.user, course)
    db.session.commit()
    return ok({"course": course.to_dict()}, 201)


# ------------------------------------------------------------- detail
@bp.get("/courses/<int:cid>")
@api_user()
def detail(cid):
    c = db.session.get(Course, cid)
    if not c or not can_view_course(g.user, c):
        return err("Course not found", 404)
    u = g.user
    en = Enrollment.query.filter_by(user_id=u.id, course_id=cid).first()
    done = {lp.lesson_id for lp in LessonProgress.query.filter_by(user_id=u.id)}
    assess = Assessment.query.filter(Assessment.course_id == cid, Assessment.owner_user_id.in_([u.id])
                                     | Assessment.owner_user_id.is_(None)).all()
    best = {}
    for at in QuizAttempt.query.filter_by(user_id=u.id).filter(QuizAttempt.assessment_id.in_([a.id for a in assess] or [0])):
        best[at.assessment_id] = max(best.get(at.assessment_id, 0), at.score_pct)

    def a_dict(a):
        return {"id": a.id, "title": a.title, "kind": a.kind, "question_count": len(a.questions), "best_score": best.get(a.id),
                "personal": a.owner_user_id is not None}
    modules = []
    for m in c.modules:
        modules.append({"id": m.id, "title": m.title, "summary": m.summary, "estimated_hours": m.estimated_hours,
                        "difficulty_level": m.difficulty_level,
                        "lessons": [{"id": l.id, "title": l.title, "kind": l.kind, "difficulty_level": l.difficulty_level,
                                     "estimated_minutes": l.estimated_minutes, "concept_tags": l.concept_tags, "completed": l.id in done}
                                    for l in m.lessons if visible_lesson(u, l)],
                        "assessments": [a_dict(a) for a in assess if a.module_id == m.id]})
    ks = KnowledgeState.query.filter_by(user_id=u.id, course_id=cid).order_by(KnowledgeState.mastery_probability).all()
    if en:
        en.last_accessed_at = now()
        db.session.commit()
    return ok({"course": c.to_dict(), "modules": modules, "can_edit": can_edit_course(u, c),
               "diagnostics": [a_dict(a) for a in assess if a.kind == "diagnostic"],
               "enrollment": {"progress_pct": en.progress_pct, "fast_track": en.fast_track, "diagnostic_done": en.diagnostic_done,
                              "status": en.status} if en else None,
               "knowledge": [{"concept_tag": k.concept_tag, "name": pretty(k.concept_tag), "mastery": round(k.mastery_probability, 3),
                              "attempts": k.attempts_count, "next_review_due": k.next_review_due.isoformat() if k.next_review_due else None}
                             for k in ks]})


@bp.get("/lessons/<int:lid>")
@api_user()
def lesson(lid):
    l = db.session.get(Lesson, lid)
    c = db.session.get(Course, l.module.course_id) if l else None
    if not l or not visible_lesson(g.user, l) or not can_view_course(g.user, c):
        return err("Lesson not found", 404)
    done = LessonProgress.query.filter_by(user_id=g.user.id, lesson_id=lid).first() is not None
    return ok({"lesson": {"id": l.id, "title": l.title, "content_md": l.content_md, "kind": l.kind, "concept_tags": l.concept_tags,
                          "flashcards": l.flashcards, "cheat_sheet": l.cheat_sheet, "estimated_minutes": l.estimated_minutes,
                          "course_id": c.id, "module_id": l.module_id, "completed": done}})


@bp.post("/lessons/<int:lid>/complete")
@api_user()
def complete_lesson(lid):
    l = db.session.get(Lesson, lid)
    c = db.session.get(Course, l.module.course_id) if l else None
    if not l or not visible_lesson(g.user, l) or not Enrollment.query.filter_by(user_id=g.user.id, course_id=c.id).first():
        return err("Lesson not found", 404)
    if not LessonProgress.query.filter_by(user_id=g.user.id, lesson_id=lid).first():
        db.session.add(LessonProgress(user_id=g.user.id, lesson_id=lid))
        db.session.flush()
    for ev in TimelineEvent.query.filter_by(user_id=g.user.id, ref_kind="lesson", ref_id=lid, status="pending"):
        ev.status = "done"
    pct = recalc_progress(g.user.id, c.id)
    db.session.commit()
    return ok({"progress_pct": pct})


@bp.post("/courses/<int:cid>/skip-basics")
@api_user()
def skip_basics(cid):
    en = Enrollment.query.filter_by(user_id=g.user.id, course_id=cid).first()
    if not en or not en.fast_track:
        return err("Skipping basics is available after a strong diagnostic result", 403)
    for l in Lesson.query.join(Module).filter(Module.course_id == cid, Module.difficulty_level == "easy",
                                              Lesson.kind == "core", Lesson.owner_user_id.is_(None)):
        if not LessonProgress.query.filter_by(user_id=g.user.id, lesson_id=l.id).first():
            db.session.add(LessonProgress(user_id=g.user.id, lesson_id=l.id))
    db.session.flush()
    pct = recalc_progress(g.user.id, cid)
    db.session.commit()
    return ok({"progress_pct": pct})


# ------------------------------------------------------------- edit mode
def _editable_course(cid):
    c = db.session.get(Course, cid)
    return c if c and can_edit_course(g.user, c) else None


@bp.patch("/courses/<int:cid>")
@api_user()
def edit_course(cid):
    c, d = _editable_course(cid), _body()
    if not c:
        return err("Course not found", 404)
    if "title" in d and str(d["title"]).strip():
        c.title = str(d["title"]).strip()[:200]
    if "description" in d:
        c.description = str(d["description"])[:3000]
    if d.get("banner_style") in generator.BANNERS:
        c.banner_style = d["banner_style"]
    db.session.commit()
    return ok({"course": c.to_dict()})


@bp.delete("/courses/<int:cid>")
@api_user()
def remove_course(cid):
    c = _editable_course(cid)
    if not c:
        return err("Course not found", 404)
    delete_course(c)
    db.session.commit()
    return ok()


@bp.post("/courses/<int:cid>/modules")
@api_user()
def add_module(cid):
    c, d = _editable_course(cid), _body()
    if not c or not str(d.get("title", "")).strip():
        return err("Course not found or title missing", 404 if not c else 400)
    m = Module(course_id=cid, title=str(d["title"]).strip()[:200], order_index=len(c.modules), summary=str(d.get("summary", ""))[:1500])
    db.session.add(m)
    refresh_syllabus(c)
    db.session.commit()
    return ok({"module_id": m.id}, 201)


def _module(mid):
    m = db.session.get(Module, mid)
    return m if m and _editable_course(m.course_id) else None


@bp.patch("/modules/<int:mid>")
@api_user()
def edit_module(mid):
    m, d = _module(mid), _body()
    if not m:
        return err("Module not found", 404)
    if str(d.get("title", "")).strip():
        m.title = str(d["title"]).strip()[:200]
    if "summary" in d:
        m.summary = str(d["summary"])[:1500]
    refresh_syllabus(m.course)
    db.session.commit()
    return ok()


@bp.delete("/modules/<int:mid>")
@api_user()
def remove_module(mid):
    m = _module(mid)
    if not m:
        return err("Module not found", 404)
    course = m.course
    for l in list(m.lessons):
        LessonProgress.query.filter_by(lesson_id=l.id).delete()
    for a in Assessment.query.filter_by(module_id=mid).all():
        QuizAttempt.query.filter_by(assessment_id=a.id).delete()
        db.session.delete(a)
    db.session.delete(m)
    refresh_syllabus(course)
    db.session.commit()
    return ok()


@bp.post("/modules/<int:mid>/lessons")
@api_user()
def new_lesson(mid):
    m, d = _module(mid), _body()
    if not m or not str(d.get("title", "")).strip():
        return err("Module not found or title missing", 404 if not m else 400)
    tag = generator.slug(d.get("concept_tag") or d["title"])
    l = add_lesson(m, {"title": str(d["title"]).strip()[:200], "content_md": str(d.get("content_md", ""))[:20000],
                       "difficulty_level": "easy", "concept_tags": [tag], "estimated_minutes": 20, "flashcards": [], "cheat_sheet": ""},
                   len(m.lessons))
    refresh_syllabus(m.course)
    db.session.commit()
    return ok({"lesson_id": l.id}, 201)


def _lesson_edit(lid):
    l = db.session.get(Lesson, lid)
    return l if l and l.owner_user_id is None and _editable_course(l.module.course_id) else None


@bp.patch("/lessons/<int:lid>")
@api_user()
def edit_lesson(lid):
    l, d = _lesson_edit(lid), _body()
    if not l:
        return err("Lesson not found", 404)
    if str(d.get("title", "")).strip():
        l.title = str(d["title"]).strip()[:200]
    if "content_md" in d:
        l.content_md = str(d["content_md"])[:20000]
    if "cheat_sheet" in d:
        l.cheat_sheet = str(d["cheat_sheet"])[:4000]
    refresh_syllabus(l.module.course)
    db.session.commit()
    return ok()


@bp.delete("/lessons/<int:lid>")
@api_user()
def remove_lesson(lid):
    l = _lesson_edit(lid)
    if not l:
        return err("Lesson not found", 404)
    course = l.module.course
    LessonProgress.query.filter_by(lesson_id=lid).delete()
    db.session.delete(l)
    refresh_syllabus(course)
    db.session.commit()
    return ok()


# ------------------------------------------------------------- AI regeneration
@bp.post("/lessons/<int:lid>/regenerate")
@api_user()
def regenerate_lesson(lid):
    """Regenerate one lesson asset. AI failures always fall back to a local generator."""
    l, d = _lesson_edit(lid), _body()
    if not l:
        return err("Lesson not found or you do not have edit permission", 404)
    asset = str(d.get("asset", "notes")).lower()
    if asset not in ("notes", "flashcards", "cheat_sheet", "all"):
        return err("Choose notes, flashcards, cheat_sheet or all")
    course = l.module.course
    topic = l.title
    context = f"Course: {course.title}. Module: {l.module.title}. Topic: {topic}. Existing notes: {l.content_md[:5000]}"
    source = "fallback"
    try:
        if not generator.ai_enabled():
            raise generator.LLMError("AI provider is not configured")
        if asset in ("notes", "all"):
            raw = generator._llm_json(generator.SYSTEM, context + "\nCreate accurate, student-friendly detailed notes in Markdown with definition, key points, examples, common mistakes and a short recap. Return JSON: {\"content_md\":\"...\"}", temperature=0.5)
            l.content_md = str(raw.get("content_md", "")).strip()[:20000]
            if len(l.content_md) < 80: raise ValueError("AI notes were too short")
        if asset in ("flashcards", "all"):
            raw = generator._llm_json(generator.SYSTEM, context + "\nCreate 8 useful question/answer flashcards for revision. Return JSON: {\"flashcards\":[{\"front\":\"...\",\"back\":\"...\"}]}", temperature=0.5)
            cards = raw.get("flashcards", [])
            if len(cards) < 2: raise ValueError("AI flashcards were incomplete")
            l.flashcards = [{"front": str(x["front"])[:300], "back": str(x["back"])[:600]} for x in cards[:20] if x.get("front") and x.get("back")]
        if asset in ("cheat_sheet", "all"):
            raw = generator._llm_json(generator.SYSTEM, context + "\nCreate a compact exam revision cheat sheet with key definitions, formulas/steps where relevant and common mistakes. Return JSON: {\"cheat_sheet\":\"...Markdown...\"}", temperature=0.4)
            l.cheat_sheet = str(raw.get("cheat_sheet", "")).strip()[:4000]
            if len(l.cheat_sheet) < 30: raise ValueError("AI cheat sheet was too short")
        source = "ai"
    except Exception as exc:
        current_app.logger.warning("Asset regeneration fallback for lesson %s (%s): %s", lid, asset, exc)
        # Deterministic fallback uses the actual lesson topic and current content.
        sentences = [x.strip(" -*#\t") for x in (l.content_md or "").splitlines() if len(x.strip()) > 25]
        base = sentences[:8] or [f"{topic} is an important topic in {course.title}.", f"Study {topic} step by step and practise examples."]
        if asset in ("notes", "all"):
            l.content_md = (f"# {topic}\n\n## Overview\n{base[0]}\n\n## Key points\n" + "\n".join(f"- {x}" for x in base[1:6]) + f"\n\n## Practice\n1. Explain {topic} in your own words.\n2. Give one example.\n3. Identify one common mistake.\n\n## Quick recap\nReview the key points and test yourself.")
        if asset in ("flashcards", "all"):
            l.flashcards = [{"front": f"What is {topic}?", "back": base[0][:600]},
                            {"front": f"What are the key points of {topic}?", "back": "\n".join(base[1:5])[:600]},
                            {"front": f"How can you practise {topic}?", "back": f"Explain {topic}, work through an example, and check your result."}]
        if asset in ("cheat_sheet", "all"):
            l.cheat_sheet = f"# {topic} — Quick Revision\n\n" + "\n".join(f"- {x}" for x in base[:6]) + "\n\n**Remember:** Explain the idea, practise an example, and review mistakes."
    db.session.commit()
    return ok({"asset": asset, "source": source, "lesson": {"id": l.id, "content_md": l.content_md,
        "flashcards": l.flashcards, "cheat_sheet": l.cheat_sheet}})


@bp.post("/modules/<int:mid>/regenerate-quiz")
@api_user()
def regenerate_module_quiz(mid):
    m = _module(mid)
    if not m:
        return err("Module not found or you do not have edit permission", 404)
    if not m.lessons:
        return err("Add at least one lesson before generating a quiz")
    from app.models import Question
    context = "\n".join(f"{x.title}: {x.content_md[:1800]}" for x in m.lessons)
    questions, source = [], "fallback"
    try:
        raw = generator._llm_json(generator.SYSTEM, f"Create 5 distinct multiple-choice quiz questions based only on these lesson notes. Each must have 4 options, correct_index 0-3, explanation, hint, concept_tag and difficulty easy/medium/hard. Return JSON {{\"questions\":[{{\"concept_tag\":\"...\",\"difficulty\":\"easy\",\"prompt\":\"...\",\"options\":[\"...\",\"...\",\"...\",\"...\"],\"correct_index\":0,\"explanation\":\"...\",\"hint\":\"...\"}}]}}.\n{context}")
        questions = [generator._question(q, m.lessons[0].concept_tags[0] if m.lessons[0].concept_tags else m.lessons[0].title) for q in raw.get("questions", [])[:20]]
        if len(questions) < 2: raise ValueError("Not enough valid questions")
        source = "ai"
    except Exception as exc:
        current_app.logger.warning("Quiz regeneration fallback for module %s: %s", mid, exc)
        for lesson in m.lessons:
            tag = (lesson.concept_tags or [generator.slug(lesson.title)])[0]
            key = lesson.title
            questions.append({"concept_tag": tag, "difficulty": "easy", "prompt": f"Which topic is covered by the lesson ‘{key}’?", "options": [key, "An unrelated topic", "A different module", "None of these"], "correct_index": 0, "explanation": f"The lesson title is {key}.", "hint": "Review the lesson title and its overview."})
        if len(questions) == 1:
            questions.append({"concept_tag": questions[0]["concept_tag"], "difficulty": "medium", "prompt": f"What is the best way to revise {m.lessons[0].title}?", "options": ["Explain it and practise an example", "Skip the topic", "Memorise only the title", "Avoid checking answers"], "correct_index": 0, "explanation": "Active explanation and practice help check understanding.", "hint": "Think about active learning."})
    # Create a fresh assessment version so previous attempts and their questions remain intact.
    version = Assessment.query.filter_by(course_id=m.course_id, module_id=m.id, kind="module", owner_user_id=None).count() + 1
    a = Assessment(course_id=m.course_id, module_id=m.id,
                   title=f"{m.title} — Quiz" if version == 1 else f"{m.title} — Quiz (v{version})", kind="module")
    db.session.add(a); db.session.flush()
    for q in questions:
        db.session.add(Question(assessment_id=a.id, concept_tag=q["concept_tag"], difficulty=q["difficulty"], prompt=q["prompt"], options=q["options"], correct_index=q["correct_index"], explanation=q.get("explanation", ""), hint=q.get("hint", "")))
    db.session.commit()
    return ok({"assessment_id": a.id, "question_count": len(questions), "source": source})


# ------------------------------------------------------------- my-courses menu
@bp.post("/courses/<int:cid>/reset-progress")
@api_user()
def reset_progress(cid):
    en = Enrollment.query.filter_by(user_id=g.user.id, course_id=cid).first()
    if not en:
        return err("Course not found", 404)
    lids = [l.id for l in Lesson.query.join(Module).filter(Module.course_id == cid)]
    if lids:
        LessonProgress.query.filter(LessonProgress.user_id == g.user.id, LessonProgress.lesson_id.in_(lids)).delete(synchronize_session=False)
    KnowledgeState.query.filter_by(user_id=g.user.id, course_id=cid).delete()
    TimelineEvent.query.filter_by(user_id=g.user.id, course_id=cid).delete()
    # drop this learner's personalised content
    for a in Assessment.query.filter_by(course_id=cid, owner_user_id=g.user.id).all():
        QuizAttempt.query.filter_by(assessment_id=a.id).delete()
        db.session.delete(a)
    for l in Lesson.query.join(Module).filter(Module.course_id == cid, Lesson.owner_user_id == g.user.id):
        db.session.delete(l)
    en.progress_pct, en.fast_track, en.diagnostic_done = 0.0, False, False
    db.session.flush()
    seed_timeline(g.user, db.session.get(Course, cid))
    db.session.commit()
    return ok()


@bp.post("/courses/<int:cid>/archive")
@api_user()
def archive(cid):
    en = Enrollment.query.filter_by(user_id=g.user.id, course_id=cid).first()
    if not en:
        return err("Course not found", 404)
    en.status = "active" if en.status == "archived" else "archived"
    db.session.commit()
    return ok({"status": en.status})


# ------------------------------------------------------------- classroom (staff)
@bp.post("/courses/<int:cid>/enroll")
@api_user(*STAFF)
def enroll(cid):
    c, d = db.session.get(Course, cid), _body()
    if not c or c.course_type != "classroom" or not can_edit_course(g.user, c) and g.user.role != TEACHER:
        return err("Classroom course not found", 404)
    if g.user.role == TEACHER and c.tenant_id != g.user.tenant_id:
        return err("Course not found", 404)
    users = []
    if d.get("batch_id"):
        ids = [m.user_id for m in BatchMember.query.filter_by(batch_id=d["batch_id"])]
        users += User.query.filter(User.id.in_(ids or [0]), User.tenant_id == c.tenant_id).all()
    emails = [str(e).strip().lower() for e in (d.get("emails") or [])]
    if emails:
        users += User.query.filter(User.email.in_(emails), User.tenant_id == c.tenant_id).all()
    n = 0
    for u in {u.id: u for u in users if u.role == CSTUDENT}.values():
        if not Enrollment.query.filter_by(user_id=u.id, course_id=cid).first():
            n += 1
        join(u, c)
        notify(u.id, f"You were enrolled in {c.title}.")
    db.session.commit()
    return ok({"enrolled": n})


@bp.get("/courses/<int:cid>/analytics")
@api_user(*STAFF)
def analytics(cid):
    c = db.session.get(Course, cid)
    if not c or not can_view_course(g.user, c):
        return err("Course not found", 404)
    rows = []
    for en in Enrollment.query.filter_by(course_id=cid).all():
        u = db.session.get(User, en.user_id)
        if u.id == c.creator_id:
            continue
        ks = KnowledgeState.query.filter_by(user_id=u.id, course_id=cid).all()
        rows.append({"user_id": u.id, "name": u.full_name, "email": u.email, "progress_pct": en.progress_pct,
                     "mastery": mastery_avg(u.id, cid),
                     "weak_concepts": [pretty(k.concept_tag) for k in ks if k.mastery_probability < 0.6]})
    return ok({"students": rows})


@bp.post("/courses/<int:cid>/assignments")
@api_user(*STAFF)
def assign(cid):
    c, d = db.session.get(Course, cid), _body()
    if not c or not can_edit_course(g.user, c) and g.user.id != c.creator_id:
        return err("Course not found", 404)
    try:
        due = datetime.fromisoformat(str(d.get("due_date", "")).replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return err("due_date must be an ISO date/time")
    title = str(d.get("title", "")).strip()[:180]
    if not title:
        return err("Title required")
    n = 0
    for en in Enrollment.query.filter_by(course_id=cid):
        if en.user_id != c.creator_id:
            db.session.add(TimelineEvent(user_id=en.user_id, course_id=cid, title=f"Assignment: {title}", event_type="assignment", due_date=due))
            notify(en.user_id, f"New assignment in {c.title}: {title}")
            n += 1
    db.session.commit()
    return ok({"assigned_to": n}, 201)


# ------------------------------------------------------------- sharing
def _shareable_by(user, c):
    return c.course_type == "self_paced" or user.role in STAFF


def _accessible_shared(user, c):
    """A course previewable/clonable via code or library."""
    if c.course_type == "classroom":
        return user.role in STAFF and (user.role == SUPER or user.tenant_id == c.tenant_id)
    return True


@bp.post("/courses/<int:cid>/share")
@api_user()
def share(cid):
    c, d = db.session.get(Course, cid), _body()
    if not c or not can_view_course(g.user, c) or c.creator_id != g.user.id and not can_edit_course(g.user, c):
        return err("Course not found", 404)
    if not _shareable_by(g.user, c) or c.course_type == "classroom" and d.get("is_public"):
        return err("Classroom courses can be shared by staff with an invite code only, not published", 403)
    if d.get("rotate") or not c.share_code:
        c.share_code = new_share_code()
    if "is_public" in d:
        c.is_public = bool(d["is_public"])
    db.session.commit()
    return ok({"share_code": c.share_code, "is_public": c.is_public, "link_path": f"/shared-library?code={c.share_code}"})


@bp.get("/courses/<int:cid>/export")
@api_user()
def export(cid):
    c = db.session.get(Course, cid)
    if not c or not can_view_course(g.user, c) or not can_edit_course(g.user, c) and c.course_type == "classroom":
        return err("Course not found", 404)
    body = json.dumps(export_pack(c), indent=2)
    name = generator.slug(c.title) + ".adeptiq.json"
    return FlaskResponse(body, mimetype="application/json", headers={"Content-Disposition": f'attachment; filename="{name}"'})


def _preview(c):
    return {**c.to_dict(), "stats": {"modules": len(c.modules), "lessons": sum(len([l for l in m.lessons if l.owner_user_id is None]) for m in c.modules)}}


@bp.get("/shared/library")
@api_user()
def library():
    q = request.args.get("q", "").strip().lower()
    items = Course.query.filter_by(is_public=True, course_type="self_paced").order_by(Course.created_at.desc()).limit(100).all()
    mine = {e.course_id for e in Enrollment.query.filter_by(user_id=g.user.id)}
    return ok({"courses": [{**_preview(c), "already_have": c.id in mine} for c in items if not q or q in c.title.lower() or q in (c.description or "").lower()]})


@bp.get("/shared/lookup/<code>")
@api_user()
def lookup(code):
    c = Course.query.filter_by(share_code=code.strip().upper()).first()
    if not c or not _accessible_shared(g.user, c):
        return err("No course pack found for that code", 404)
    return ok({"course": _preview(c)})


@bp.post("/shared/clone")
@api_user()
def clone():
    d = _body()
    c = Course.query.filter_by(share_code=str(d.get("code", "")).strip().upper()).first() if d.get("code") else db.session.get(Course, d.get("course_id") or 0)
    if not c or not _accessible_shared(g.user, c) or not (d.get("code") or c.is_public):
        return err("Course pack not found", 404)
    pack = generator.normalize_pack(export_pack(c))
    mine = create_course_from_pack(pack, g.user, "self_paced", forked_from=c.id)
    seed_timeline(g.user, mine)
    db.session.commit()
    return ok({"course": mine.to_dict()}, 201)
