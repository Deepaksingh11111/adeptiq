"""College Admin: academic years, classes, sections, subjects, teacher and student assignment.

College admins are locked to their own institution. A super admin must pass ?tenant_id=
(or "tenant_id" in the JSON body) to act on behalf of one institution.
"""
from datetime import date
from functools import wraps

from flask import Blueprint, g, request
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (AcademicYear, Batch, BatchMember, ClassSubject, Course, Notification, SchoolClass, Section,
                        StudentPlacement, Subject, TeacherAssignment, Tenant, User)
from app.security import ADMINS, CADMIN, CSTUDENT, SUPER, TEACHER, api_user, err, ok

bp = Blueprint("college", __name__, url_prefix="/api/college")


def _body():
    return request.get_json(silent=True) or {}


def scoped(fn):
    """Admin-only route that is pinned to exactly one institution (g.tid)."""
    @wraps(fn)
    def inner(*a, **kw):
        if g.user.role == CADMIN:
            tid = g.user.tenant_id
        else:
            tid = request.args.get("tenant_id", type=int) or _body().get("tenant_id")
        try:
            tid = int(tid) if tid else None
        except (TypeError, ValueError):
            tid = None
        if not tid or not db.session.get(Tenant, tid):
            return err("Select an institution (tenant_id) first", 400)
        g.tid = tid
        return fn(*a, **kw)
    return api_user(*ADMINS)(inner)


def _own(model, oid):
    """Fetch a tenant-owned row; None if missing or it belongs to another institution."""
    row = db.session.get(model, oid) if oid else None
    return row if row is not None and row.tenant_id == g.tid else None


def _class_of(cid):
    return _own(SchoolClass, cid)


def _clean(v, n):
    return str(v or "").strip()[:n]


def _commit():
    try:
        db.session.commit()
        return None
    except IntegrityError:
        db.session.rollback()
        return err("That entry already exists", 409)


def _parse_date(v):
    if not v:
        return None
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        raise ValueError("Dates must look like 2025-07-01")


def _year_dict(y):
    return {"id": y.id, "name": y.name, "start_date": y.start_date.isoformat() if y.start_date else None,
            "end_date": y.end_date.isoformat() if y.end_date else None, "is_current": y.is_current}


def _batch_for(cls):
    """Keep the existing Batch feature (used to enrol whole groups in a course) in step with classes."""
    b = Batch.query.filter_by(tenant_id=cls.tenant_id, name=cls.name).first()
    if not b:
        b = Batch(tenant_id=cls.tenant_id, name=cls.name)
        db.session.add(b)
        db.session.flush()
    return b


# ------------------------------------------------------------------ overview
@bp.get("/overview")
@scoped
def overview():
    tid = g.tid
    students = User.query.filter_by(tenant_id=tid, role=CSTUDENT)
    placed = db.session.query(StudentPlacement.student_id).join(SchoolClass, SchoolClass.id == StudentPlacement.class_id) \
        .filter(SchoolClass.tenant_id == tid).distinct().count()
    classes = []
    for c in SchoolClass.query.filter_by(tenant_id=tid).order_by(SchoolClass.name):
        classes.append({"id": c.id, "name": c.name, "year": c.year.name,
                        "students": StudentPlacement.query.filter_by(class_id=c.id).count(),
                        "subjects": ClassSubject.query.filter_by(class_id=c.id).count(),
                        "teachers": db.session.query(TeacherAssignment.teacher_id).filter_by(class_id=c.id).distinct().count()})
    return ok({"counts": {"classes": len(classes), "subjects": Subject.query.filter_by(tenant_id=tid).count(),
                          "teachers": User.query.filter_by(tenant_id=tid, role=TEACHER).count(),
                          "students": students.count(), "unplaced_students": max(students.count() - placed, 0),
                          "assignments": TeacherAssignment.query.join(Subject).filter(Subject.tenant_id == tid).count(),
                          "courses": Course.query.filter_by(tenant_id=tid).count()},
               "classes": classes})


# ------------------------------------------------------------------ academic years
@bp.get("/years")
@scoped
def years():
    return ok({"years": [_year_dict(y) for y in AcademicYear.query.filter_by(tenant_id=g.tid).order_by(AcademicYear.name.desc())]})


@bp.post("/years")
@scoped
def create_year():
    d = _body()
    name = _clean(d.get("name"), 30)
    if not name:
        return err("Academic year name is required (for example 2025-26)")
    try:
        y = AcademicYear(tenant_id=g.tid, name=name, start_date=_parse_date(d.get("start_date")), end_date=_parse_date(d.get("end_date")))
    except ValueError as e:
        return err(str(e))
    if d.get("is_current") or not AcademicYear.query.filter_by(tenant_id=g.tid).first():
        AcademicYear.query.filter_by(tenant_id=g.tid).update({"is_current": False})
        y.is_current = True
    db.session.add(y)
    if (e := _commit()):
        return e
    return ok({"year": _year_dict(y)}, 201)


@bp.patch("/years/<int:yid>")
@scoped
def edit_year(yid):
    y, d = _own(AcademicYear, yid), _body()
    if not y:
        return err("Academic year not found", 404)
    if "name" in d and _clean(d["name"], 30):
        y.name = _clean(d["name"], 30)
    try:
        if "start_date" in d:
            y.start_date = _parse_date(d["start_date"])
        if "end_date" in d:
            y.end_date = _parse_date(d["end_date"])
    except ValueError as e:
        return err(str(e))
    if d.get("is_current"):
        AcademicYear.query.filter_by(tenant_id=g.tid).update({"is_current": False})
        y.is_current = True
    if (e := _commit()):
        return e
    return ok({"year": _year_dict(y)})


@bp.delete("/years/<int:yid>")
@scoped
def delete_year(yid):
    y = _own(AcademicYear, yid)
    if not y:
        return err("Academic year not found", 404)
    n = SchoolClass.query.filter_by(academic_year_id=yid).count()
    if n:
        return err(f"This year still has {n} class(es). Delete or move them first.", 409)
    db.session.delete(y)
    db.session.commit()
    return ok()


# ------------------------------------------------------------------ classes & sections
def _class_dict(c, detail=False):
    d = {"id": c.id, "name": c.name, "academic_year_id": c.academic_year_id, "year": c.year.name,
         "sections": [{"id": s.id, "name": s.name} for s in c.sections],
         "student_count": StudentPlacement.query.filter_by(class_id=c.id).count()}
    if detail:
        subs = db.session.query(Subject).join(ClassSubject, ClassSubject.subject_id == Subject.id).filter(ClassSubject.class_id == c.id).order_by(Subject.name)
        d["subjects"] = [{"id": s.id, "code": s.code, "name": s.name, "semester": s.semester} for s in subs]
        d["assignments"] = [_assign_dict(a) for a in TeacherAssignment.query.filter_by(class_id=c.id)]
    return d


@bp.get("/classes")
@scoped
def classes():
    qs = SchoolClass.query.filter_by(tenant_id=g.tid)
    if request.args.get("year_id", type=int):
        qs = qs.filter_by(academic_year_id=request.args.get("year_id", type=int))
    return ok({"classes": [_class_dict(c) for c in qs.order_by(SchoolClass.name)]})


@bp.post("/classes")
@scoped
def create_class():
    d = _body()
    name = _clean(d.get("name"), 120)
    if not name:
        return err("Class name is required")
    year = _own(AcademicYear, d.get("academic_year_id")) if d.get("academic_year_id") else AcademicYear.query.filter_by(tenant_id=g.tid, is_current=True).first()
    if not year:
        return err("Create an academic year first (or pass academic_year_id)")
    c = SchoolClass(tenant_id=g.tid, academic_year_id=year.id, name=name)
    db.session.add(c)
    for s in {_clean(x, 30) for x in (d.get("sections") or []) if _clean(x, 30)}:
        c.sections.append(Section(name=s))
    if (e := _commit()):
        return e
    return ok({"class": _class_dict(c, True)}, 201)


@bp.get("/classes/<int:cid>")
@scoped
def class_detail(cid):
    c = _class_of(cid)
    if not c:
        return err("Class not found", 404)
    out = _class_dict(c, True)
    ps = StudentPlacement.query.filter_by(class_id=cid).all()
    out["students"] = [{"id": p.student.id, "name": p.student.full_name, "email": p.student.email,
                        "section_id": p.section_id, "section": p.section.name if p.section else None} for p in ps]
    return ok({"class": out})


@bp.patch("/classes/<int:cid>")
@scoped
def edit_class(cid):
    c, d = _class_of(cid), _body()
    if not c:
        return err("Class not found", 404)
    if _clean(d.get("name"), 120):
        c.name = _clean(d["name"], 120)
    if (e := _commit()):
        return e
    return ok({"class": _class_dict(c)})


@bp.delete("/classes/<int:cid>")
@scoped
def delete_class(cid):
    c = _class_of(cid)
    if not c:
        return err("Class not found", 404)
    students = StudentPlacement.query.filter_by(class_id=cid).count()
    teachers = TeacherAssignment.query.filter_by(class_id=cid).count()
    if students or teachers:
        return err(f"This class still has {students} student(s) and {teachers} teacher assignment(s). Remove them first.", 409)
    ClassSubject.query.filter_by(class_id=cid).delete()
    db.session.delete(c)
    db.session.commit()
    return ok()


@bp.post("/classes/<int:cid>/sections")
@scoped
def add_section(cid):
    c = _class_of(cid)
    name = _clean(_body().get("name"), 30)
    if not c or not name:
        return err("Class not found" if not c else "Section name is required", 404 if not c else 400)
    s = Section(class_id=cid, name=name)
    db.session.add(s)
    if (e := _commit()):
        return e
    return ok({"section": {"id": s.id, "name": s.name}}, 201)


@bp.delete("/classes/<int:cid>/sections/<int:sid>")
@scoped
def delete_section(cid, sid):
    c = _class_of(cid)
    s = db.session.get(Section, sid)
    if not c or not s or s.class_id != cid:
        return err("Section not found", 404)
    n = StudentPlacement.query.filter_by(section_id=sid).count() + TeacherAssignment.query.filter_by(section_id=sid).count()
    if n:
        return err(f"This section is still used by {n} student/teacher assignment(s).", 409)
    db.session.delete(s)
    db.session.commit()
    return ok()


# ------------------------------------------------------------------ subjects
def _subject_dict(s):
    return {"id": s.id, "code": s.code, "name": s.name, "description": s.description, "semester": s.semester,
            "classes": db.session.query(SchoolClass.id, SchoolClass.name).join(ClassSubject, ClassSubject.class_id == SchoolClass.id)
            .filter(ClassSubject.subject_id == s.id).count()}


@bp.get("/subjects")
@scoped
def subjects():
    q = request.args.get("q", "").strip().lower()
    items = Subject.query.filter_by(tenant_id=g.tid).order_by(Subject.name).all()
    return ok({"subjects": [_subject_dict(s) for s in items if not q or q in s.name.lower() or q in s.code.lower()]})


def _subject_fields(d, s):
    if "name" in d:
        if not _clean(d["name"], 200):
            return "Subject name is required"
        s.name = _clean(d["name"], 200)
    if "code" in d:
        if not _clean(d["code"], 30):
            return "Subject code is required"
        s.code = _clean(d["code"], 30).upper()
    if "description" in d:
        s.description = _clean(d["description"], 3000)
    if "semester" in d:
        try:
            s.semester = int(d["semester"]) if d["semester"] not in (None, "") else None
        except (TypeError, ValueError):
            return "Semester must be a number"
    return None


@bp.post("/subjects")
@scoped
def create_subject():
    d = _body()
    if not _clean(d.get("name"), 200) or not _clean(d.get("code"), 30):
        return err("Subject name and code are required")
    s = Subject(tenant_id=g.tid, name="", code="")
    if (m := _subject_fields(d, s)):
        return err(m)
    db.session.add(s)
    if (e := _commit()):
        return err("A subject with that code already exists", 409) if e[1] == 409 else e
    return ok({"subject": _subject_dict(s)}, 201)


@bp.patch("/subjects/<int:sid>")
@scoped
def edit_subject(sid):
    s = _own(Subject, sid)
    if not s:
        return err("Subject not found", 404)
    if (m := _subject_fields(_body(), s)):
        return err(m)
    if (e := _commit()):
        return err("A subject with that code already exists", 409) if e[1] == 409 else e
    return ok({"subject": _subject_dict(s)})


@bp.delete("/subjects/<int:sid>")
@scoped
def delete_subject(sid):
    s = _own(Subject, sid)
    if not s:
        return err("Subject not found", 404)
    n = ClassSubject.query.filter_by(subject_id=sid).count() + TeacherAssignment.query.filter_by(subject_id=sid).count()
    if n:
        return err("This subject is still assigned to classes or teachers. Remove those first.", 409)
    db.session.delete(s)
    db.session.commit()
    return ok()


@bp.post("/classes/<int:cid>/subjects")
@scoped
def add_class_subjects(cid):
    c = _class_of(cid)
    if not c:
        return err("Class not found", 404)
    added = 0
    for sid in _body().get("subject_ids") or []:
        s = _own(Subject, sid)
        if s and not ClassSubject.query.filter_by(class_id=cid, subject_id=sid).first():
            db.session.add(ClassSubject(class_id=cid, subject_id=sid))
            added += 1
    db.session.commit()
    return ok({"added": added})


@bp.delete("/classes/<int:cid>/subjects/<int:sid>")
@scoped
def remove_class_subject(cid, sid):
    if not _class_of(cid):
        return err("Class not found", 404)
    if TeacherAssignment.query.filter_by(class_id=cid, subject_id=sid).first():
        return err("A teacher is assigned to this subject in this class. Remove that assignment first.", 409)
    ClassSubject.query.filter_by(class_id=cid, subject_id=sid).delete()
    db.session.commit()
    return ok()


# ------------------------------------------------------------------ teacher assignments
def _assign_dict(a):
    return {"id": a.id, "teacher_id": a.teacher_id, "teacher": a.teacher.full_name, "teacher_email": a.teacher.email,
            "subject_id": a.subject_id, "subject": a.subject.name, "subject_code": a.subject.code,
            "class_id": a.class_id, "class": a.school_class.name, "section_id": a.section_id,
            "section": a.section.name if a.section else None}


@bp.get("/teacher-assignments")
@scoped
def list_assignments():
    qs = TeacherAssignment.query.join(Subject, Subject.id == TeacherAssignment.subject_id).filter(Subject.tenant_id == g.tid)
    for k in ("class_id", "teacher_id", "subject_id"):
        if request.args.get(k, type=int):
            qs = qs.filter(getattr(TeacherAssignment, k) == request.args.get(k, type=int))
    return ok({"assignments": [_assign_dict(a) for a in qs.order_by(TeacherAssignment.id.desc()).limit(500)]})


@bp.post("/teacher-assignments")
@scoped
def assign_teacher():
    d = _body()
    t = db.session.get(User, d.get("teacher_id") or 0)
    s, c = _own(Subject, d.get("subject_id")), _class_of(d.get("class_id"))
    if not t or t.tenant_id != g.tid or t.role != TEACHER or not t.is_active:
        return err("Choose an active teacher from this institution", 400)
    if not s or not c:
        return err("Choose a valid subject and class", 400)
    if not ClassSubject.query.filter_by(class_id=c.id, subject_id=s.id).first():
        return err(f"{s.name} is not part of {c.name}. Add the subject to the class first.", 400)
    sec = None
    if d.get("section_id"):
        sec = db.session.get(Section, d["section_id"])
        if not sec or sec.class_id != c.id:
            return err("That section does not belong to the class", 400)
    if TeacherAssignment.query.filter_by(teacher_id=t.id, subject_id=s.id, class_id=c.id, section_id=sec.id if sec else None).first():
        return err("This teacher is already assigned to that subject and class", 409)
    a = TeacherAssignment(teacher_id=t.id, subject_id=s.id, class_id=c.id, section_id=sec.id if sec else None)
    db.session.add(a)
    db.session.add(Notification(user_id=t.id, text=f"You were assigned to teach {s.name} for {c.name}."))
    if (e := _commit()):
        return e
    return ok({"assignment": _assign_dict(a)}, 201)


@bp.delete("/teacher-assignments/<int:aid>")
@scoped
def unassign_teacher(aid):
    a = db.session.get(TeacherAssignment, aid)
    if not a or a.subject.tenant_id != g.tid:
        return err("Assignment not found", 404)
    db.session.delete(a)
    db.session.commit()
    return ok()


# ------------------------------------------------------------------ student placement
@bp.post("/classes/<int:cid>/students")
@scoped
def place_students(cid):
    """Add students (by id or email) to a class/section. A student is in one class per academic year."""
    c, d = _class_of(cid), _body()
    if not c:
        return err("Class not found", 404)
    sec = None
    if d.get("section_id"):
        sec = db.session.get(Section, d["section_id"])
        if not sec or sec.class_id != cid:
            return err("That section does not belong to the class", 400)
    emails = [str(e).strip().lower() for e in d.get("emails") or []]
    users = list(User.query.filter(User.id.in_(d.get("student_ids") or [0]), User.tenant_id == g.tid)) + \
        (list(User.query.filter(User.email.in_(emails), User.tenant_id == g.tid)) if emails else [])
    found = {u.id: u for u in users if u.role == CSTUDENT and u.is_active}
    added, moved, skipped = 0, 0, []
    batch = _batch_for(c)
    for u in found.values():
        p = StudentPlacement.query.filter_by(student_id=u.id, academic_year_id=c.academic_year_id).first()
        if p and p.class_id == cid and p.section_id == (sec.id if sec else None):
            skipped.append({"email": u.email, "reason": "already in this class"})
            continue
        if p and p.class_id != cid and not d.get("move"):
            skipped.append({"email": u.email, "reason": f"already in {p.school_class.name} (send move=true to transfer)"})
            continue
        if p:
            BatchMember.query.filter_by(user_id=u.id, batch_id=_batch_for(p.school_class).id).delete()
            p.class_id, p.section_id = cid, sec.id if sec else None
            moved += 1
        else:
            db.session.add(StudentPlacement(student_id=u.id, academic_year_id=c.academic_year_id, class_id=cid, section_id=sec.id if sec else None))
            added += 1
        if not BatchMember.query.filter_by(batch_id=batch.id, user_id=u.id).first():
            db.session.add(BatchMember(batch_id=batch.id, user_id=u.id))
    for e in emails:
        if e not in {u.email for u in found.values()}:
            skipped.append({"email": e, "reason": "no active classroom student with this email in your institution"})
    if (e := _commit()):
        return e
    return ok({"added": added, "moved": moved, "skipped": skipped})


@bp.delete("/classes/<int:cid>/students/<int:uid>")
@scoped
def remove_student(cid, uid):
    c = _class_of(cid)
    p = StudentPlacement.query.filter_by(class_id=cid, student_id=uid).first() if c else None
    if not p:
        return err("Student is not in this class", 404)
    BatchMember.query.filter_by(user_id=uid, batch_id=_batch_for(c).id).delete()
    db.session.delete(p)
    db.session.commit()
    return ok()


@bp.get("/people")
@scoped
def people():
    """Teachers and students of the institution for pick-lists (students include their current class)."""
    role = request.args.get("role", TEACHER)
    if role not in (TEACHER, CSTUDENT):
        return err("role must be teacher or classroom_student")
    users = User.query.filter_by(tenant_id=g.tid, role=role, is_active=True).order_by(User.full_name).limit(1000).all()
    placed = {p.student_id: p.school_class.name for p in StudentPlacement.query.filter(StudentPlacement.student_id.in_([u.id for u in users] or [0]))}
    return ok({"people": [{"id": u.id, "name": u.full_name, "email": u.email, "class": placed.get(u.id)} for u in users]})
