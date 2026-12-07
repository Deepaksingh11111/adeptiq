"""Teacher study materials and class quizzes (new tables only).

Additive and idempotent: each table is created only if it does not already exist (the app also runs
create_all() on start-up), and nothing existing is altered or deleted.

Revision ID: 0003
Revises: 0002
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def _has(insp, name):
    return name in insp.get_table_names()


def upgrade():
    insp = sa.inspect(op.get_bind())

    if not _has(insp, "study_materials"):
        op.create_table(
            "study_materials",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("teacher_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("subject_id", sa.Integer(), sa.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False),
            sa.Column("class_id", sa.Integer(), sa.ForeignKey("school_classes.id", ondelete="CASCADE"), nullable=False),
            sa.Column("section_id", sa.Integer(), sa.ForeignKey("sections.id", ondelete="SET NULL")),
            sa.Column("title", sa.String(200), nullable=False),
            sa.Column("description", sa.Text()),
            sa.Column("kind", sa.String(8), nullable=False, server_default="note"),
            sa.Column("body_text", sa.Text()),
            sa.Column("url", sa.String(500)),
            sa.Column("file_name", sa.String(255)),
            sa.Column("file_mime", sa.String(120)),
            sa.Column("file_size", sa.Integer()),
            sa.Column("file_data", sa.LargeBinary()),
            sa.Column("created_at", sa.DateTime()),
        )
        for col in ("teacher_id", "subject_id", "class_id"):
            op.create_index(f"ix_study_materials_{col}", "study_materials", [col])

    if not _has(insp, "class_quizzes"):
        op.create_table(
            "class_quizzes",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("teacher_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("subject_id", sa.Integer(), sa.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False),
            sa.Column("class_id", sa.Integer(), sa.ForeignKey("school_classes.id", ondelete="CASCADE"), nullable=False),
            sa.Column("section_id", sa.Integer(), sa.ForeignKey("sections.id", ondelete="SET NULL")),
            sa.Column("title", sa.String(200), nullable=False),
            sa.Column("description", sa.Text()),
            sa.Column("time_limit_min", sa.Integer()),
            sa.Column("is_published", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime()),
        )
        for col in ("teacher_id", "subject_id", "class_id"):
            op.create_index(f"ix_class_quizzes_{col}", "class_quizzes", [col])

    if not _has(insp, "class_quiz_questions"):
        op.create_table(
            "class_quiz_questions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("quiz_id", sa.Integer(), sa.ForeignKey("class_quizzes.id", ondelete="CASCADE"), nullable=False),
            sa.Column("order_index", sa.Integer()),
            sa.Column("prompt", sa.Text(), nullable=False),
            sa.Column("options", sa.JSON(), nullable=False),
            sa.Column("correct_index", sa.Integer(), nullable=False),
            sa.Column("explanation", sa.Text()),
            sa.Column("source", sa.String(8), nullable=False, server_default="manual"),
        )
        op.create_index("ix_class_quiz_questions_quiz_id", "class_quiz_questions", ["quiz_id"])

    if not _has(insp, "class_quiz_attempts"):
        op.create_table(
            "class_quiz_attempts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("quiz_id", sa.Integer(), sa.ForeignKey("class_quizzes.id", ondelete="CASCADE"), nullable=False),
            sa.Column("student_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("score_pct", sa.Float()),
            sa.Column("correct_count", sa.Integer()),
            sa.Column("total", sa.Integer()),
            sa.Column("answers", sa.JSON()),
            sa.Column("time_s", sa.Float()),
            sa.Column("submitted_at", sa.DateTime()),
        )
        for col in ("quiz_id", "student_id"):
            op.create_index(f"ix_class_quiz_attempts_{col}", "class_quiz_attempts", [col])


def downgrade():
    # Intentionally non-destructive: dropping tables would lose teachers' content. Restore from backup instead.
    pass
