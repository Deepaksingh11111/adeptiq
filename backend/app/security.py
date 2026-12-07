"""Auth decorators, RBAC helpers, tenant scoping, password policy."""
import re
from functools import wraps

from flask import g, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models import Course, Enrollment, Tenant, User

SUPER, CADMIN, TEACHER, CSTUDENT, SSTUDENT = "super_admin", "college_admin", "teacher", "classroom_student", "self_student"
ADMINS = (SUPER, CADMIN)
STAFF = (SUPER, CADMIN, TEACHER)
LEARNERS = (CSTUDENT, SSTUDENT)


def err(msg, status=400, **extra):
    return jsonify({"success": False, "message": msg, **extra}), status


def ok(payload=None, status=200, **extra):
    body = {"success": True}
    if payload:
        body.update(payload)
    body.update(extra)
    return jsonify(body), status


def api_user(*roles, allow_pending=False):
    """Require a valid JWT, an active account/tenant, optional role, and (unless
    allow_pending) a completed first-login password change. Re-reads the user from
    the DB on every request so deactivation takes effect immediately."""
    def deco(fn):
        @wraps(fn)
        @jwt_required()
        def wrapper(*a, **kw):
            user = db.session.get(User, int(get_jwt_identity()))
            if not user or not user.is_active:
                return err("Account not found or inactive", 401)
            if user.tenant_id and user.role != SUPER:
                t = db.session.get(Tenant, user.tenant_id)
                if not t or not t.is_active:
                    return err("Your institution is suspended", 403)
            if user.must_change_password and not allow_pending:
                return err("Password change required", 403, code="PASSWORD_CHANGE_REQUIRED")
            if roles and user.role not in roles:
                return err("Access denied", 403)
            g.user = user
            return fn(*a, **kw)
        return wrapper
    return deco


def check_password_policy(pw):
    if len(pw or "") < 8:
        return "Password must be at least 8 characters"
    if not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        return "Password must contain letters and numbers"
    return None


def same_tenant(user, tenant_id):
    return user.role == SUPER or user.tenant_id == tenant_id


def can_view_course(user, course):
    """Enrolled, creator, staff of the same tenant, or super admin."""
    if user.role == SUPER or course.creator_id == user.id:
        return True
    if db.session.query(Enrollment.id).filter_by(user_id=user.id, course_id=course.id).first():
        return True
    return user.role in (CADMIN, TEACHER) and course.tenant_id is not None and course.tenant_id == user.tenant_id


def can_edit_course(user, course):
    if user.role == SUPER or course.creator_id == user.id:
        return True
    return user.role == CADMIN and course.tenant_id is not None and course.tenant_id == user.tenant_id


def get_course_or_404(cid):
    return db.session.get(Course, cid)
