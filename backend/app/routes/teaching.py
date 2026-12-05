"""What teachers and students see of the academic structure. Strictly limited to their own records."""
from flask import Blueprint, g

from app.extensions import db
from app.models import ClassSubject, StudentPlacement, Subject, TeacherAssignment, User
from app.security import CSTUDENT, TEACHER, api_user, err, ok

bp = Blueprint("teaching", __name__, url_prefix="/api/teaching")


def _students_of(a):
    qs = StudentPlacement.query.filter_by(class_id=a.class_id)
    if a.section_id:
        qs = qs.filter_by(section_id=a.section_id)
    return qs.all()


@bp.get("/overview")
@api_user(TEACHER)
def teacher_overview():
    items, students = [], set()
    for a in TeacherAssignment.query.filter_by(teacher_id=g.user.id).all():
        ps = _students_of(a)
        students.update(p.student_id for p in ps)
        items.append({"id": a.id, "subject_id": a.subject_id, "subject": a.subject.name, "subject_code": a.subject.code,
                      "class_id": a.class_id, "class": a.school_class.name, "section": a.section.name if a.section else None,
                      "student_count": len(ps)})
    return ok({"assignments": items, "totals": {"assignments": len(items), "classes": len({i["class_id"] for i in items}),
                                                "subjects": len({i["subject_id"] for i in items}), "students": len(students)}})


@bp.get("/assignments/<int:aid>/students")
@api_user(TEACHER)
def assignment_students(aid):
    a = db.session.get(TeacherAssignment, aid)
    if not a or a.teacher_id != g.user.id:        # a teacher can only open their own assignments
        return err("Assignment not found", 404)
    return ok({"students": [{"id": p.student.id, "name": p.student.full_name, "email": p.student.email,
                             "section": p.section.name if p.section else None} for p in _students_of(a)]})


@bp.get("/my-subjects")
@api_user(CSTUDENT)
def student_subjects():
    p = StudentPlacement.query.filter_by(student_id=g.user.id).order_by(StudentPlacement.id.desc()).first()
    if not p:
        return ok({"placement": None, "subjects": []})
    subs = db.session.query(Subject).join(ClassSubject, ClassSubject.subject_id == Subject.id).filter(ClassSubject.class_id == p.class_id).order_by(Subject.name)
    out = []
    for s in subs:
        teachers = [a.teacher.full_name for a in TeacherAssignment.query.filter_by(class_id=p.class_id, subject_id=s.id)
                    if a.section_id in (None, p.section_id)]
        out.append({"id": s.id, "code": s.code, "name": s.name, "semester": s.semester, "teachers": teachers})
    return ok({"placement": {"class": p.school_class.name, "section": p.section.name if p.section else None, "year": p.school_class.year.name},
               "subjects": out})
