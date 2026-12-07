from flask import Flask, jsonify
from flask_cors import CORS
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.config import Config
from app.extensions import db, jwt


@event.listens_for(Engine, "connect")
def _sqlite_fk(dbapi_conn, _):
    """SQLite ignores foreign keys unless asked; Postgres always enforces them."""
    if dbapi_conn.__class__.__module__.startswith("sqlite3"):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if config:
        app.config.update(config)
    CORS(app, origins=[app.config["FRONTEND_ORIGIN"], "http://127.0.0.1:5173"])
    db.init_app(app)
    jwt.init_app(app)

    from app import models  # noqa: F401
    from app.routes import admin, auth, college, courses, insights, learning, public, quizzes, teaching
    for m in (auth, courses, learning, admin, college, teaching, quizzes, public, insights):
        app.register_blueprint(m.bp)

    @jwt.unauthorized_loader
    @jwt.invalid_token_loader
    def _unauth(reason):
        return jsonify(success=False, message="Authentication required"), 401

    @jwt.expired_token_loader
    def _expired(h, p):
        return jsonify(success=False, message="Session expired, please sign in again"), 401

    @app.errorhandler(404)
    def _404(e):
        return jsonify(success=False, message="Not found"), 404

    @app.errorhandler(413)
    def _413(e):
        return jsonify(success=False, message="Upload too large"), 413

    @app.errorhandler(500)
    def _500(e):
        db.session.rollback()
        return jsonify(success=False, message="Server error"), 500

    @app.get("/api/health")
    def health():
        return jsonify(status="ok")

    with app.app_context():
        db.create_all()
        from app.schema import ensure_schema
        ensure_schema(db, app.logger)
        _bootstrap_admin(app)
    return app


def _bootstrap_admin(app):
    """Create the first Super Admin from ADMIN_EMAIL / ADMIN_PASSWORD (for hosts without a shell).

    Does nothing if the variables are unset or the user already exists. Remove the variables after first deploy."""
    import os
    from app.models import User
    from app.security import check_password_policy
    email = (os.getenv("ADMIN_EMAIL") or "").strip().lower()
    pw = os.getenv("ADMIN_PASSWORD") or ""
    if not email or not pw:
        return
    if (msg := check_password_policy(pw)):
        app.logger.error("ADMIN_PASSWORD rejected: %s", msg)
        return
    if User.query.filter_by(email=email).first():
        return
    u = User(email=email, full_name=os.getenv("ADMIN_NAME") or "Super Admin", role="super_admin")
    u.set_password(pw)
    db.session.add(u)
    db.session.commit()
    app.logger.info("Created Super Admin %s", email)
