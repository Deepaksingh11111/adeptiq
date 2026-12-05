"""Baseline: the schema that db.create_all() already built (25 tables). Intentionally empty.

Existing databases (Render PostgreSQL) already match this revision, so nothing is altered.

Revision ID: 0001
Revises:
"""
revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
