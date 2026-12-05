from flask import Blueprint, g, request
from flask_jwt_extended import create_access_token

from app.extensions import db
from app.models import User, now
from app.security import api_user, check_password_policy, err, ok

bp = Blueprint("auth", __name__, url_prefix="/api/auth")
MAX_AVATAR = 400_000


def _avatar_ok(v):
    return v in (None, "") or (isinstance(v, str) and len(v) <= MAX_AVATAR and v.startswith(("data:image/png", "data:image/jpeg", "data:image/webp", "https://")))


def apply_profile(user, d):
    """Shared by /me PATCH and first-login-setup. Returns an error string or None."""
    if "full_name" in d:
        n = str(d["full_name"]).strip()
        if not 1 <= len(n) <= 120:
            return "Name must be 1-120 characters"
        user.full_name = n
    if "avatar_url" in d:
        if not _avatar_ok(d["avatar_url"]):
            return "Avatar must be a PNG/JPEG/WebP data URL under 400 KB or an https URL"
        user.avatar_url = d["avatar_url"] or None
    if "theme_preference" in d:
        if d["theme_preference"] not in ("light", "dark", "system"):
            return "Theme must be 'light', 'dark' or 'system'"
        user.theme_preference = d["theme_preference"]
    for f, lim in (("timezone", 60), ("program", 120), ("bio", 2000)):
        if f in d:
            setattr(user, f, str(d[f] or "")[:lim] or None)
    return None


@bp.post("/register")
def register():
    """Free self-registration: independent learners only (no college code needed)."""
    from app.routes.admin import get_settings
    if not get_settings()["self_signup_enabled"]:
        return err("Self-registration is currently disabled", 403)
    d = request.get_json(silent=True) or {}
    email, name, pw = str(d.get("email", "")).strip().lower(), str(d.get("full_name", "")).strip(), str(d.get("password", ""))
    if "@" not in email or not name:
        return err("Valid email and full name are required")
    if (m := check_password_policy(pw)):
        return err(m)
    if User.query.filter_by(email=email).first():
        return err("Email already registered", 409)
    u = User(email=email, full_name=name[:120], role="self_student")
    u.set_password(pw)
    db.session.add(u)
    db.session.commit()
    return ok({"token": create_access_token(identity=str(u.id)), "user": u.to_dict()}, 201)


@bp.post("/login")
def login():
    d = request.get_json(silent=True) or {}
    u = User.query.filter_by(email=str(d.get("email", "")).strip().lower()).first()
    if not u or not u.check_password(str(d.get("password", ""))):
        return err("Invalid email or password", 401)
    if not u.is_active:
        return err("Account is inactive", 403)
    t = now()
    u.first_login_at = u.first_login_at or t
    u.last_login_at = t
    u.login_count = (u.login_count or 0) + 1
    db.session.commit()
    return ok({"token": create_access_token(identity=str(u.id)), "user": u.to_dict(),
               "must_change_password": u.must_change_password})


@bp.get("/me")
@api_user(allow_pending=True)
def me():
    return ok({"user": g.user.to_dict()})


@bp.patch("/me")
@api_user()
def update_me():
    if (m := apply_profile(g.user, request.get_json(silent=True) or {})):
        return err(m)
    db.session.commit()
    return ok({"user": g.user.to_dict()})


@bp.post("/first-login-setup")
@api_user(allow_pending=True)
def first_login_setup():
    u, d = g.user, request.get_json(silent=True) or {}
    if not u.must_change_password:
        return err("No password change is pending", 409)
    pw = str(d.get("new_password", ""))
    if (m := check_password_policy(pw)):
        return err(m)
    if u.check_password(pw):
        return err("Choose a password different from the temporary one")
    if (m := apply_profile(u, {k: d[k] for k in ("full_name", "avatar_url", "theme_preference") if k in d})):
        return err(m)
    u.set_password(pw)
    u.must_change_password = False
    db.session.commit()
    return ok({"user": u.to_dict()})


@bp.post("/change-password")
@api_user()
def change_password():
    u, d = g.user, request.get_json(silent=True) or {}
    if not u.check_password(str(d.get("current_password", ""))):
        return err("Current password is incorrect", 403)
    pw = str(d.get("new_password", ""))
    if (m := check_password_policy(pw)):
        return err(m)
    if pw == d.get("current_password"):
        return err("New password must differ from the current one")
    u.set_password(pw)
    db.session.commit()
    return ok({"message": "Password updated"})


@bp.post("/logout")
@api_user(allow_pending=True)
def logout():
    return ok({"message": "Logged out"})  # JWTs are stateless; the client discards the token
