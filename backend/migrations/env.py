"""Alembic environment. Uses the Flask app's own database URL so there is one source of truth."""
from alembic import context

from app import create_app
from app.extensions import db

app = create_app()
config = context.config
target_metadata = db.metadata


def run_migrations_online():
    with app.app_context():
        with db.engine.connect() as conn:
            context.configure(connection=conn, target_metadata=target_metadata,
                              render_as_batch=conn.dialect.name == "sqlite")
            with context.begin_transaction():
                context.run_migrations()


run_migrations_online()
