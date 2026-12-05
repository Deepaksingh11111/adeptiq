"""Official-course link, workflow status, course versions, chapter/subtopic fields.

Additive and idempotent: every step checks the live schema first, so it is safe on
(a) the existing Render database and (b) a fresh database where create_all() already
built the new columns. No data is deleted or rewritten; existing courses become
status='published' so students keep seeing them.

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def _cols(insp, table):
    return {c["name"] for c in insp.get_columns(table)}


def upgrade():
    bind = op.get_bind()
    insp = sa.inspect(bind)

    course_cols = _cols(insp, "courses")
    with op.batch_alter_table("courses") as b:
        for name, target in (("subject_id", "subjects.id"), ("class_id", "school_classes.id"),
                             ("academic_year_id", "academic_years.id")):
            if name not in course_cols:
                b.add_column(sa.Column(name, sa.Integer(), sa.ForeignKey(target), nullable=True))
        if "status" not in course_cols:
            b.add_column(sa.Column("status", sa.String(12), nullable=False, server_default="published"))
        if "current_version" not in course_cols:
            b.add_column(sa.Column("current_version", sa.Integer(), nullable=False, server_default="1"))
        if "content_source" not in course_cols:
            b.add_column(sa.Column("content_source", sa.String(16), nullable=False, server_default="manual"))

    insp = sa.inspect(bind)
    existing_idx = {i["name"] for i in insp.get_indexes("courses")}
    for col in ("subject_id", "class_id", "academic_year_id"):
        name = f"ix_courses_{col}"
        if name not in existing_idx:
            op.create_index(name, "courses", [col])

    lesson_cols = _cols(insp, "lessons")
    with op.batch_alter_table("lessons") as b:
        if "chapter" not in lesson_cols:
            b.add_column(sa.Column("chapter", sa.String(200), nullable=True))
        if "parent_id" not in lesson_cols:
            b.add_column(sa.Column("parent_id", sa.Integer(), sa.ForeignKey("lessons.id", ondelete="CASCADE"), nullable=True))
    insp = sa.inspect(bind)
    if "ix_lessons_parent_id" not in {i["name"] for i in insp.get_indexes("lessons")}:
        op.create_index("ix_lessons_parent_id", "lessons", ["parent_id"])

    if "course_versions" not in insp.get_table_names():
        op.create_table(
            "course_versions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False),
            sa.Column("version_no", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(12), nullable=False, server_default="draft"),
            sa.Column("note", sa.String(300)),
            sa.Column("snapshot_json", sa.JSON(), nullable=False),
            sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id")),
            sa.Column("created_at", sa.DateTime()),
            sa.UniqueConstraint("course_id", "version_no", name="uq_course_version"),
        )
        op.create_index("ix_course_versions_course_id", "course_versions", ["course_id"])


def downgrade():
    # Intentionally non-destructive: dropping columns would lose data. Restore from backup instead.
    pass
