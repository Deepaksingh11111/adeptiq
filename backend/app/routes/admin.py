import csv
import io
import re
import secrets

from flask import Blueprint, g, request

from app.extensions import db
from app.models import Batch, BatchMember, Course, Enrollment, KnowledgeState, Setting, Tenant, User
from app.security import ADMINS, CADMIN, CSTUDENT, SUPER, TEACHER, api_user, err, ok

bp = Blueprint("admin", __name__, url_prefix="/api/admin")
PROVISIONABLE = {SUPER: (CADMIN, TEACHER, CSTUDENT), CADMIN: (TEACHER, CSTUDENT)}


def _body():
    return request.get_json(silent=True) or {}


def temp_password():
    return "Adq-" + secrets.token_urlsafe(8) + "7"  # always has letters + a digit


def _scope(qs):
    """College admins only ever see their own tenant."""
    return qs if g.user.role == SUPER else qs.filter(User.tenant_id == g.user.tenant_id)


def _provision(email, name, role, tenant_id):
    """Returns (user, temp_password) or (None, reason)."""
    email = (email or "").strip().lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email) or not (name or "").strip():
        return None, "invalid email or name"
    if role not in PROVISIONABLE[g.user.role]:
        return None, f"role '{role}' not allowed"
    if User.query.filter_by(email=email).first():
        return None, "email already exists"
    pw = temp_password()
    u = User(email=email, full_name=name.strip()[:120], role=role, tenant_id=tenant_id, must_change_password=True)
    u.set_password(pw)
    db.session.add(u)
    return u, pw


def _tenant_for_new_user(d):
    if g.user.role == CADMIN:
        return g.user.tenant_id
    return d.get("tenant_id")


# ------------------------------------------------------------- users
@bp.get("/users")
@api_user(*ADMINS)
def users():
    qs = _scope(User.query)
    if request.args.get("role"):
        qs = qs.filter(User.role == request.args["role"])
    q = request.args.get("q", "").strip().lower()
    if q:
        qs = qs.filter(db.or_(User.email.ilike(f"%{q}%"), User.full_name.ilike(f"%{q}%")))
    return ok({"users": [u.to_dict() for u in qs.order_by(User.created_at.desc()).limit(500)]})


@bp.post("/users")
@api_user(*ADMINS)
def create_user():
    d = _body()
    tid = _tenant_for_new_user(d)
    if not tid or not db.session.get(Tenant, tid):
        return err("A valid institution (tenant) is required")
    u, pw = _provision(d.get("email"), d.get("full_name"), d.get("role"), tid)
    if not u:
        return err(pw)
    db.session.commit()
    return ok({"user": u.to_dict(), "temporary_password": pw}, 201)


@bp.post("/users/bulk")
@api_user(*ADMINS)
def bulk_users():
    """CSV columns: email,full_name,role[,batch]. JSON {"csv": "..."} or multipart file. Returns one-time temp passwords."""
    d = request.form if request.files else _body()
    if request.files.get("file"):
        text = request.files["file"].read().decode("utf-8-sig", "replace")
    else:
        text = str(d.get("csv", ""))
    tid = _tenant_for_new_user(d)
    if not tid or not db.session.get(Tenant, tid):
        return err("A valid institution (tenant) is required")
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows or len(rows) > 1000:
        return err("CSV must contain 1-1000 rows with headers: email,full_name,role")
    created, failed, batches = [], [], {}
    for i, r in enumerate(rows, start=2):
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
        u, pw = _provision(r.get("email"), r.get("full_name"), (r.get("role") or CSTUDENT).lower(), tid)
        if not u:
            failed.append({"row": i, "email": r.get("email"), "reason": pw})
            continue
        db.session.flush()
        if r.get("batch"):
            b = batches.get(r["batch"]) or Batch.query.filter_by(tenant_id=tid, name=r["batch"]).first()
            if not b:
                b = Batch(tenant_id=tid, name=r["batch"][:120])
                db.session.add(b)
                db.session.flush()
            batches[r["batch"]] = b
            db.session.add(BatchMember(batch_id=b.id, user_id=u.id))
        created.append({"email": u.email, "full_name": u.full_name, "role": u.role, "temporary_password": pw})
    db.session.commit()
    return ok({"created": created, "failed": failed}, 201)


def _managed(uid):
    u = db.session.get(User, uid)
    if not u or u.id == g.user.id or (g.user.role == CADMIN and (u.tenant_id != g.user.tenant_id or u.role in ADMINS)):
        return None
    return u


@bp.patch("/users/<int:uid>")
@api_user(*ADMINS)
def update_user(uid):
    u, d = _managed(uid), _body()
    if not u:
        return err("User not found", 404)
    if "is_active" in d:
        u.is_active = bool(d["is_active"])
    db.session.commit()
    return ok({"user": u.to_dict()})


@bp.post("/users/<int:uid>/reset-password")
@api_user(*ADMINS)
def reset_pw(uid):
    u = _managed(uid)
    if not u:
        return err("User not found", 404)
    pw = temp_password()
    u.set_password(pw)
    u.must_change_password = True
    db.session.commit()
    return ok({"temporary_password": pw})


# ------------------------------------------------------------- batches
@bp.get("/batches")
@api_user(*ADMINS, TEACHER)
def batches():
    qs = Batch.query if g.user.role == SUPER else Batch.query.filter_by(tenant_id=g.user.tenant_id)
    out = []
    for b in qs.order_by(Batch.name):
        out.append({"id": b.id, "name": b.name, "tenant_id": b.tenant_id, "members": BatchMember.query.filter_by(batch_id=b.id).count()})
    return ok({"batches": out})


@bp.post("/batches")
@api_user(*ADMINS)
def create_batch():
    d = _body()
    tid, name = _tenant_for_new_user(d), str(d.get("name", "")).strip()[:120]
    if not tid or not name:
        return err("Institution and name required")
    if Batch.query.filter_by(tenant_id=tid, name=name).first():
        return err("Batch already exists", 409)
    b = Batch(tenant_id=tid, name=name)
    db.session.add(b)
    db.session.commit()
    return ok({"id": b.id}, 201)


@bp.post("/batches/<int:bid>/members")
@api_user(*ADMINS)
def add_members(bid):
    b = db.session.get(Batch, bid)
    if not b or (g.user.role == CADMIN and b.tenant_id != g.user.tenant_id):
        return err("Batch not found", 404)
    n = 0
    for u in User.query.filter(User.id.in_(_body().get("user_ids") or [0]), User.tenant_id == b.tenant_id):
        if not BatchMember.query.filter_by(batch_id=bid, user_id=u.id).first():
            db.session.add(BatchMember(batch_id=bid, user_id=u.id))
            n += 1
    db.session.commit()
    return ok({"added": n})


# ------------------------------------------------------------- tenants (super admin)
@bp.get("/tenants")
@api_user(SUPER)
def tenants():
    return ok({"tenants": [{**t.to_dict(), "users": User.query.filter_by(tenant_id=t.id).count()} for t in Tenant.query.order_by(Tenant.name)]})


@bp.post("/tenants")
@api_user(SUPER)
def create_tenant():
    d = _body()
    name, code = str(d.get("name", "")).strip()[:200], re.sub(r"[^A-Z0-9_-]", "", str(d.get("code", "")).upper())[:40]
    if not name or not code:
        return err("Name and code are required")
    if Tenant.query.filter_by(code=code).first():
        return err("Code already in use", 409)
    t = Tenant(name=name, code=code)
    db.session.add(t)
    db.session.flush()
    admin = None
    if d.get("admin_email"):
        u, pw = _provision(d["admin_email"], d.get("admin_name") or "College Admin", CADMIN, t.id)
        if not u:
            db.session.rollback()
            return err(f"Admin account: {pw}")
        admin = {"email": u.email, "temporary_password": pw}
    db.session.commit()
    return ok({"tenant": t.to_dict(), "admin": admin}, 201)


@bp.patch("/tenants/<int:tid>")
@api_user(SUPER)
def update_tenant(tid):
    t = db.session.get(Tenant, tid)
    if not t:
        return err("Tenant not found", 404)
    if "is_active" in _body():
        t.is_active = bool(_body()["is_active"])
    db.session.commit()
    return ok({"tenant": t.to_dict()})


# ------------------------------------------------------------- analytics & settings
@bp.get("/analytics")
@api_user(*ADMINS)
def analytics():
    uq, cq = _scope(User.query), Course.query
    if g.user.role == CADMIN:
        cq = cq.filter(Course.tenant_id == g.user.tenant_id)
    roles = {}
    for u in uq:
        roles[u.role] = roles.get(u.role, 0) + 1
    ids = [u.id for u in uq.with_entities(User.id)]
    ks = KnowledgeState.query.filter(KnowledgeState.user_id.in_(ids or [0])).all()
    return ok({"users_by_role": roles, "courses": cq.count(), "self_paced": cq.filter_by(course_type="self_paced").count(),
               "enrollments": Enrollment.query.filter(Enrollment.user_id.in_(ids or [0])).count(),
               "avg_mastery": round(sum(k.mastery_probability for k in ks) / len(ks), 3) if ks else None,
               "tenants": Tenant.query.count() if g.user.role == SUPER else 1})


DEFAULT_SETTINGS = {"self_signup_enabled": True, "ai_generation_enabled": True}


def get_settings():
    out = dict(DEFAULT_SETTINGS)
    for s in Setting.query.all():
        out[s.key] = s.value
    return out


@bp.get("/settings")
@api_user(SUPER)
def settings():
    return ok({"settings": get_settings(), "llm_configured": bool(__import__("flask").current_app.config.get("GROQ_API_KEY"))})


@bp.put("/settings")
@api_user(SUPER)
def put_settings():
    for k, v in _body().items():
        if k in DEFAULT_SETTINGS and isinstance(v, bool):
            row = db.session.get(Setting, k) or Setting(key=k)
            row.value = v
            db.session.add(row)
    db.session.commit()
    return ok({"settings": get_settings()})
