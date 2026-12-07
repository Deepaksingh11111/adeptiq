"""Personalisation: the student's hub, revision feed and depth-adaptive notes, plus the teacher/admin analytics views."""
from datetime import timedelta

from flask import Blueprint, g
from sqlalchemy import and_, or_

from app.extensions import db
from app.models import (AdaptiveNote, Assessment, ClassQuiz, ClassQuizAttempt, Course, Enrollment, KnowledgeState, Lesson, LessonProgress,
                        Module, PublicQuizAttempt, QuizAttempt, StudentPlacement, TeacherAssignment, User, now)
from app.routes.admin import get_settings
from app.security import CADMIN, LEARNERS, STAFF, TEACHER, api_user, can_view_course, err, ok
from app.services import adaptive, generator, kt, notes

bp = Blueprint("insights", __name__, url_prefix="/api")

WEAK_P = 0.6          # below this a concept is "weak"
AT_RISK_P = 0.5


def _core(m):
    return [l for l in m.lessons if l.owner_user_id is None and l.kind == "core"]


def _lesson_mastery(uid, course_id, tags):
    rows = KnowledgeState.query.filter(KnowledgeState.user_id == uid, KnowledgeState.course_id == course_id,
                                       KnowledgeState.concept_tag.in_(list(tags) or ["-"]), KnowledgeState.attempts_count > 0).all()
    return sum(r.mastery_probability for r in rows) / len(rows) if rows else None


# =============================================================================================== student hub
def _activity_dates(uid):
    dates = set()
    for (ts,) in db.session.query(LessonProgress.completed_at).filter(LessonProgress.user_id == uid):
        if ts:
            dates.add(ts.date())
    for (ts,) in db.session.query(QuizAttempt.submitted_at).filter(QuizAttempt.user_id == uid):
        if ts:
            dates.add(ts.date())
    for (ts,) in db.session.query(ClassQuizAttempt.submitted_at).filter(ClassQuizAttempt.student_id == uid):
        if ts:
            dates.add(ts.date())
    return dates


def streak_info(dates, today):
    cur, day = 0, today if today in dates else today - timedelta(days=1)
    while day in dates:
        cur += 1
        day -= timedelta(days=1)
    longest = run = 0
    prev = None
    for d in sorted(dates):
        run = run + 1 if prev and d - prev == timedelta(days=1) else 1
        longest, prev = max(longest, run), d
    return {"current": cur, "longest": longest, "today_done": today in dates,
            "week": [{"date": (today - timedelta(days=i)).isoformat(), "active": (today - timedelta(days=i)) in dates} for i in range(6, -1, -1)]}


@bp.get("/dashboard/personalized")
@api_user()
def personalized():
    u = g.user
    done = {lp.lesson_id for lp in LessonProgress.query.filter_by(user_id=u.id)}
    attempted_modules = {mid for (mid,) in db.session.query(Assessment.module_id).join(QuizAttempt, QuizAttempt.assessment_id == Assessment.id)
                         .filter(QuizAttempt.user_id == u.id, Assessment.kind == "module", Assessment.owner_user_id == u.id)}
    ens = (Enrollment.query.filter_by(user_id=u.id, status="active").order_by(Enrollment.last_accessed_at.desc()).limit(12).all())
    resume, nxt, courses = [], [], []
    for en in ens:
        c = en.course
        first_open, modules_done = None, 0
        for m in c.modules:
            core = _core(m)
            n_done = sum(1 for l in core if l.id in done)
            if core and n_done == len(core):
                modules_done += 1
                if not first_open and m.id not in attempted_modules:
                    first_open = {"course_id": c.id, "course_title": c.title, "module_id": m.id, "module_title": m.title, "state": "quiz_ready",
                                  "lessons_done": n_done, "lessons_total": len(core), "lesson_id": None, "lesson_title": None}
            elif core and not first_open:
                nl = next(l for l in core if l.id not in done)
                first_open = {"course_id": c.id, "course_title": c.title, "module_id": m.id, "module_title": m.title,
                              "state": "continue" if n_done else "start", "lessons_done": n_done, "lessons_total": len(core),
                              "lesson_id": nl.id, "lesson_title": nl.title}
        ks = KnowledgeState.query.filter_by(user_id=u.id, course_id=c.id).all()
        courses.append({"id": c.id, "title": c.title, "banner_style": c.banner_style, "progress_pct": en.progress_pct or 0,
                        "mastery": round(sum(k.mastery_probability for k in ks) / len(ks), 3) if ks else None,
                        "modules_total": len(c.modules), "modules_done": modules_done})
        if first_open:
            nxt.append(first_open)
        last = db.session.get(Lesson, en.last_lesson_id) if en.last_lesson_id else None
        if last and last.id not in done and last.owner_user_id in (None, u.id):
            resume.append({"course_id": c.id, "course_title": c.title, "lesson_id": last.id, "lesson_title": last.title,
                           "progress_pct": en.progress_pct or 0})
        elif first_open and first_open["lesson_id"]:
            resume.append({"course_id": c.id, "course_title": c.title, "lesson_id": first_open["lesson_id"],
                           "lesson_title": first_open["lesson_title"], "progress_pct": en.progress_pct or 0})
    titles = {c["id"]: c["title"] for c in courses}
    weak = [{"course_id": k.course_id, "course_title": titles.get(k.course_id), "concept_tag": k.concept_tag, "name": adaptive.pretty(k.concept_tag),
             "mastery": round(k.mastery_probability, 3)}
            for k in KnowledgeState.query.filter(KnowledgeState.user_id == u.id, KnowledgeState.attempts_count > 0,
                                                 KnowledgeState.mastery_probability < AT_RISK_P)
            .order_by(KnowledgeState.mastery_probability).limit(4)]
    scores = [a.score_pct for a in QuizAttempt.query.filter_by(user_id=u.id)] + [a.score_pct for a in ClassQuizAttempt.query.filter_by(student_id=u.id)]
    return ok({"streak": streak_info(_activity_dates(u.id), now().date()), "resume": resume[:3], "next_modules": nxt[:4], "weak_alerts": weak,
               "courses": courses[:6],
               "stats": {"quizzes_taken": len(scores), "average_score": round(sum(scores) / len(scores), 1) if scores else None,
                         "lessons_completed": len(done)}})


# =============================================================================================== revision feed
@bp.get("/dashboard/revision-feed")
@api_user()
def revision_feed():
    """Targeted practice, flashcards and refreshers for every concept the student is weak on or due to revisit."""
    u = g.user
    t = now()
    due = KnowledgeState.query.filter(KnowledgeState.user_id == u.id, KnowledgeState.attempts_count > 0).all()
    picked = [k for k in due if k.mastery_probability < WEAK_P or (k.next_review_due and k.next_review_due <= t and k.mastery_probability < kt.MASTERED_P)]
    picked.sort(key=lambda k: k.mastery_probability)
    picked = picked[:20]
    cids = {k.course_id for k in picked}
    titles = {c.id: c.title for c in Course.query.filter(Course.id.in_(cids or {0}))}
    by_tag = {}
    if cids:
        for l in Lesson.query.join(Module).filter(Module.course_id.in_(cids), Lesson.owner_user_id.is_(None), Lesson.kind == "core"):
            for tag in l.concept_tags or []:
                by_tag.setdefault((l.module.course_id, tag), []).append(l)
    items = []
    for k in picked:
        ls = by_tag.get((k.course_id, k.concept_tag), [])
        cards = [c for l in ls for c in (l.flashcards or []) if isinstance(c, dict)][:3]
        facts = [x for l in ls for x in notes.revision_summary({"title": l.title, "content_md": l.content_md, "concept_tags": l.concept_tags,
                                                                        "flashcards": l.flashcards, "cheat_sheet": ""}).splitlines()[2:4]]
        overdue = bool(k.next_review_due and k.next_review_due <= t)
        items.append({"course_id": k.course_id, "course_title": titles.get(k.course_id), "concept_tag": k.concept_tag,
                      "name": adaptive.pretty(k.concept_tag), "mastery": round(k.mastery_probability, 3), "overdue": overdue,
                      "reason": f"You are at {round(k.mastery_probability * 100)}% on this" + (" and it is due for revision" if overdue else ""),
                      "lesson": {"id": ls[0].id, "title": ls[0].title} if ls else None, "flashcards": cards,
                      "refresher": [f.lstrip("- ").strip() for f in facts if f.strip()][:2]})
    return ok({"items": items})


# =============================================================================================== adaptive lesson notes
@bp.get("/lessons/<int:lid>/adaptive")
@api_user()
def adaptive_lesson(lid):
    l = db.session.get(Lesson, lid)
    c = db.session.get(Course, l.module.course_id) if l else None
    if not l or l.owner_user_id not in (None, g.user.id) or not can_view_course(g.user, c):
        return err("Lesson not found", 404)
    tags = list(l.concept_tags or [])
    mastery = _lesson_mastery(g.user.id, c.id, tags)
    level = notes.level_for(mastery)
    others = [x.title for x in l.module.lessons if x.id != l.id and x.owner_user_id is None and x.kind == "core"][:3]
    lesson = {"id": l.id, "title": l.title, "content_md": l.content_md or "", "concept_tags": tags,
              "flashcards": l.flashcards or [], "cheat_sheet": l.cheat_sheet or ""}
    support = ""
    if level != "standard":
        row = AdaptiveNote.query.filter_by(user_id=g.user.id, lesson_id=l.id, level=level).first()
        if row and now() - row.created_at < timedelta(days=7):
            support = row.content_md
        else:
            support = _llm_support(level, lesson, c.title) if get_settings().get("ai_generation_enabled", True) else ""
            support = support or notes.support_for(level, lesson, others)
            if row:
                row.content_md, row.created_at = support, now()
            else:
                db.session.add(AdaptiveNote(user_id=g.user.id, lesson_id=l.id, level=level, content_md=support))
            db.session.commit()
    weak = [adaptive.pretty(k.concept_tag) for k in KnowledgeState.query.filter(
        KnowledgeState.user_id == g.user.id, KnowledgeState.course_id == c.id, KnowledgeState.concept_tag.in_(tags or ["-"]),
        KnowledgeState.mastery_probability < WEAK_P, KnowledgeState.attempts_count > 0)]
    return ok({"level": level, "label": notes.LABEL[level], "mastery": round(mastery, 3) if mastery is not None else None,
               "support_md": support, "summary_md": notes.revision_summary(lesson) if mastery is not None else "",
               "weak_concepts": weak, "concept_tags": tags, "course_id": c.id})


def _llm_support(level, lesson, course_title):
    """Richer wording from the language model when one is configured; any failure falls back to the built-in builder."""
    try:
        if not generator.ai_enabled():
            return ""
        how = ("Re-explain this lesson step by step in very plain words for a learner who is struggling: short numbered steps, one "
               "small worked example and a 3-question self-check with answers." if level == "foundation" else
               "Write 4 challenging extension questions (why, edge cases, connections to other ideas, application) for a learner who has "
               "mastered this lesson. Do not give the answers.")
        raw = generator._llm_json(generator.SYSTEM, f"Course: <topic>{generator.clean(course_title)}</topic>. Lesson: <topic>{generator.clean(lesson['title'])}</topic>. "
                                  f"Lesson notes: <concept>{lesson['content_md'][:3500]}</concept>. {how} "
                                  'Return JSON {"content_md":"...Markdown starting with a ### heading..."}.', temperature=0.5)
        text = str(raw.get("content_md", "")).strip()
        return text[:6000] if len(text) > 80 else ""
    except Exception:  # noqa: BLE001
        return ""


# =============================================================================================== teacher / admin analytics
def scope_courses(u):
    q = Course.query.filter(Course.course_type == "classroom")
    if u.role == CADMIN:
        q = q.filter(Course.tenant_id == u.tenant_id)
    elif u.role == TEACHER:
        conds = [Course.creator_id == u.id] + [and_(Course.subject_id == a.subject_id, Course.class_id == a.class_id)
                                               for a in TeacherAssignment.query.filter_by(teacher_id=u.id)]
        q = q.filter(or_(*conds))
    return q.order_by(Course.id.desc()).limit(60).all()


def scope_quizzes(u):
    q = ClassQuiz.query
    if u.role == TEACHER:
        q = q.filter(ClassQuiz.teacher_id == u.id)
    elif u.role == CADMIN:
        q = q.join(User, User.id == ClassQuiz.teacher_id).filter(User.tenant_id == u.tenant_id)
    return q.order_by(ClassQuiz.id.desc()).limit(60).all()


def _quiz_students(q):
    ps = StudentPlacement.query.filter_by(class_id=q.class_id)
    if q.section_id:
        ps = ps.filter_by(section_id=q.section_id)
    return {p.student_id for p in ps}


def _avg(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 3) if xs else None


@bp.get("/insights/teacher")
@api_user(*STAFF)
def teacher_insights():
    u, t = g.user, now()
    courses = scope_courses(u)
    cids = [c.id for c in courses]
    ctitle = {c.id: c.title for c in courses}
    ens = [e for e in Enrollment.query.filter(Enrollment.course_id.in_(cids or [0])).all()]
    users = {x.id: x for x in User.query.filter(User.id.in_({e.user_id for e in ens} or {0}))}
    creator = {c.id: c.creator_id for c in courses}
    ens = [e for e in ens if users.get(e.user_id) and users[e.user_id].role in LEARNERS and e.user_id != creator.get(e.course_id)]
    ks_rows = KnowledgeState.query.filter(KnowledgeState.course_id.in_(cids or [0]), KnowledgeState.user_id.in_({e.user_id for e in ens} or {0}),
                                          KnowledgeState.attempts_count > 0).all()
    attempts = (db.session.query(QuizAttempt, Assessment).join(Assessment, Assessment.id == QuizAttempt.assessment_id)
                .filter(Assessment.course_id.in_(cids or [0])).order_by(QuizAttempt.id.desc()).limit(1500).all())
    attempts = [(a, asm) for a, asm in attempts if a.user_id in users and users[a.user_id].role in LEARNERS]
    quizzes = scope_quizzes(u)
    qids = [q.id for q in quizzes]
    cattempts = ClassQuizAttempt.query.filter(ClassQuizAttempt.quiz_id.in_(qids or [0])).order_by(ClassQuizAttempt.id.desc()).limit(1500).all()
    pattempts = PublicQuizAttempt.query.filter(PublicQuizAttempt.quiz_id.in_(qids or [0])).all()
    qtitle = {q.id: q.title for q in quizzes}
    snames = {x.id: x.full_name for x in User.query.filter(User.id.in_({a.student_id for a in cattempts} or {0}))}

    # ---- class-wide weak topics
    topic = {}
    for k in ks_rows:
        topic.setdefault((k.course_id, k.concept_tag), []).append(k.mastery_probability)
    weak_topics = sorted(({"course_id": cid, "course_title": ctitle.get(cid), "concept_tag": tag, "name": adaptive.pretty(tag),
                           "avg_mastery": round(sum(v) / len(v), 3), "students_struggling": sum(1 for x in v if x < WEAK_P), "students_tracked": len(v)}
                          for (cid, tag), v in topic.items()
                          if sum(v) / len(v) < WEAK_P or sum(1 for x in v if x < WEAK_P) / len(v) >= 0.4), key=lambda x: x["avg_mastery"])[:12]

    # ---- per student profile + at-risk alerts
    per = {}
    for e in ens:
        per.setdefault(e.user_id, {"enr": []})["enr"].append(e)
    by_user_attempts = {}
    for a, asm in attempts:
        by_user_attempts.setdefault(a.user_id, []).append(a)
    cby_user = {}
    for a in cattempts:
        cby_user.setdefault(a.student_id, []).append(a)
    ks_by_user = {}
    for k in ks_rows:
        ks_by_user.setdefault(k.user_id, []).append(k)
    students, at_risk = [], []
    for uid, d in per.items():
        usr = users[uid]
        ks = ks_by_user.get(uid, [])
        m = _avg([k.mastery_probability for k in ks])
        ats = by_user_attempts.get(uid, [])
        last_ts = max([e.last_accessed_at for e in d["enr"] if e.last_accessed_at] + [a.submitted_at for a in ats] + [a.submitted_at for a in cby_user.get(uid, [])], default=None)
        idle = (t - last_ts).days if last_ts else None
        progress = _avg([e.progress_pct for e in d["enr"]]) or 0
        recent = [a.score_pct for a in ats[:3]] + [a.score_pct for a in cby_user.get(uid, [])[:2]]
        reasons = []
        if m is not None and m < AT_RISK_P and sum(k.attempts_count for k in ks) >= 3:
            reasons.append(f"Average mastery is {round(m * 100)}%")
        if len(recent) >= 2 and sum(recent) / len(recent) < 50:
            reasons.append(f"Recent quiz scores average {round(sum(recent) / len(recent))}%")
        if idle is not None and idle >= 7 and progress < 100:
            reasons.append(f"No activity for {idle} days")
        row = {"id": uid, "name": usr.full_name, "email": usr.email, "progress_pct": round(progress, 1), "mastery": m, "attempts": len(ats) + len(cby_user.get(uid, [])),
               "idle_days": idle, "weak_concepts": [adaptive.pretty(k.concept_tag) for k in sorted(ks, key=lambda k: k.mastery_probability) if k.mastery_probability < WEAK_P][:3],
               "courses": [ctitle.get(e.course_id) for e in d["enr"]]}
        students.append(row)
        if reasons:
            at_risk.append({**row, "reasons": reasons})
    students.sort(key=lambda r: (r["mastery"] is None, r["mastery"] or 0))
    at_risk.sort(key=lambda r: (-len(r["reasons"]), r["mastery"] if r["mastery"] is not None else 1))

    # ---- quiz engagement
    mod_title = {m.id: m.title for m in Module.query.filter(Module.course_id.in_(cids or [0]))}
    enrolled_n = {}
    for e in ens:
        enrolled_n[e.course_id] = enrolled_n.get(e.course_id, 0) + 1
    eng_course = {}
    for a, asm in attempts:
        key = (asm.course_id, asm.module_id if asm.kind == "module" else None)
        r = eng_course.setdefault(key, {"scores": [], "users": set()})
        r["scores"].append(a.score_pct)
        r["users"].add(a.user_id)
    course_eng = sorted(({"course_id": cid, "course_title": ctitle.get(cid), "quiz": mod_title.get(mid, "Diagnostic / practice") if mid else "Diagnostic / practice",
                          "attempts": len(r["scores"]), "average_score": round(sum(r["scores"]) / len(r["scores"]), 1),
                          "students": len(r["users"]), "participation_pct": round(100 * len(r["users"]) / enrolled_n[cid]) if enrolled_n.get(cid) else None}
                         for (cid, mid), r in eng_course.items()), key=lambda x: -x["attempts"])[:20]
    class_eng = []
    for q in quizzes:
        mine = [a for a in cattempts if a.quiz_id == q.id]
        pub = [a for a in pattempts if a.quiz_id == q.id]
        best = {}
        for a in mine:
            best[a.student_id] = max(best.get(a.student_id, 0), a.score_pct)
        roster = _quiz_students(q)
        class_eng.append({"quiz_id": q.id, "title": q.title, "published": q.is_published, "public": bool(q.is_public), "attempts": len(mine) + len(pub),
                          "average_best_score": round(sum(best.values()) / len(best), 1) if best else None,
                          "participation_pct": round(100 * len(best) / len(roster)) if roster else None, "public_attempts": len(pub)})
    days = [(t.date() - timedelta(days=i)) for i in range(13, -1, -1)]
    counts = {d: 0 for d in days}
    for ts in [a.submitted_at for a, _ in attempts] + [a.submitted_at for a in cattempts] + [a.submitted_at for a in pattempts]:
        if ts and ts.date() in counts:
            counts[ts.date()] += 1
    feed = [{"kind": "course", "id": a.id, "student": users[a.user_id].full_name, "title": asm.title, "context": ctitle.get(asm.course_id),
             "score_pct": a.score_pct, "weak_topics": [w["label"] for w in (a.snapshot_json or {}).get("weak_topics", [])][:3], "at": a.submitted_at.isoformat()}
            for a, asm in attempts[:15]]
    feed += [{"kind": "class", "id": a.id, "student": snames.get(a.student_id, "?"), "title": qtitle.get(a.quiz_id), "context": "Class quiz",
              "score_pct": a.score_pct, "weak_topics": [w["label"] for w in (a.snapshot_json or {}).get("weak_topics", [])][:3], "at": a.submitted_at.isoformat()}
             for a in cattempts[:15]]
    feed.sort(key=lambda x: x["at"], reverse=True)
    recent7 = sum(v for d, v in counts.items() if d > t.date() - timedelta(days=7))
    return ok({"totals": {"students": len(students), "average_mastery": _avg([s["mastery"] for s in students]), "at_risk": len(at_risk),
                          "submissions_7d": recent7, "courses": len(courses), "class_quizzes": len(quizzes)},
               "weak_topics": weak_topics, "at_risk": at_risk[:20], "students": students[:200], "course_quizzes": course_eng,
               "class_quizzes": class_eng, "activity": [{"date": d.isoformat(), "count": c} for d, c in counts.items()], "recent": feed[:15]})


@bp.get("/insights/students/<int:uid>")
@api_user(*STAFF)
def student_profile(uid):
    """One student's mastery profile, limited to the courses and quizzes this staff member is responsible for."""
    stu = db.session.get(User, uid)
    courses = scope_courses(g.user)
    cids = [c.id for c in courses]
    ens = Enrollment.query.filter(Enrollment.user_id == uid, Enrollment.course_id.in_(cids or [0])).all()
    if not stu or stu.role not in LEARNERS or not ens:
        return err("Student not found", 404)
    out = []
    for e in ens:
        c = next(c for c in courses if c.id == e.course_id)
        ks = KnowledgeState.query.filter_by(user_id=uid, course_id=c.id).order_by(KnowledgeState.mastery_probability).all()
        ats = (db.session.query(QuizAttempt, Assessment).join(Assessment, Assessment.id == QuizAttempt.assessment_id)
               .filter(QuizAttempt.user_id == uid, Assessment.course_id == c.id).order_by(QuizAttempt.id.desc()).limit(10).all())
        out.append({"course_id": c.id, "course_title": c.title, "progress_pct": e.progress_pct or 0,
                    "concepts": [{"name": adaptive.pretty(k.concept_tag), "mastery": round(k.mastery_probability, 3), "attempts": k.attempts_count} for k in ks],
                    "attempts": [{"id": a.id, "title": asm.title, "score_pct": a.score_pct, "at": a.submitted_at.isoformat(),
                                  "weak_topics": [w["label"] for w in (a.snapshot_json or {}).get("weak_topics", [])]} for a, asm in ats]})
    qids = [q.id for q in scope_quizzes(g.user)]
    cq = ClassQuizAttempt.query.filter(ClassQuizAttempt.student_id == uid, ClassQuizAttempt.quiz_id.in_(qids or [0])).order_by(ClassQuizAttempt.id.desc()).limit(10).all()
    titles = {q.id: q.title for q in ClassQuiz.query.filter(ClassQuiz.id.in_({a.quiz_id for a in cq} or {0}))}
    return ok({"student": {"id": stu.id, "name": stu.full_name, "email": stu.email}, "courses": out,
               "class_quizzes": [{"id": a.id, "title": titles.get(a.quiz_id), "score_pct": a.score_pct, "at": a.submitted_at.isoformat()} for a in cq]})
