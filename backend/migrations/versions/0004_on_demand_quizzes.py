"""On-demand mixed-format quizzes, saved history, public quiz links, adaptive notes.

Additive and idempotent: columns/tables are added only if missing; nothing is dropped or rewritten.

Revision ID: 0004
Revises: 0003
"""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def _cols(insp, table):
    return {c["name"] for c in insp.get_columns(table)} if table in insp.get_table_names() else None


def _add(insp, table, column):
    have = _cols(insp, table)
    if have is not None and column.name not in have:
        op.add_column(table, column)


def upgrade():
    insp = sa.inspect(op.get_bind())
    _add(insp, "question_bank", sa.Column("qtype", sa.String(8), nullable=False, server_default="mcq"))
    _add(insp, "question_bank", sa.Column("data", sa.JSON()))
    _add(insp, "responses", sa.Column("answer_json", sa.JSON()))
    _add(insp, "quiz_attempts", sa.Column("snapshot_json", sa.JSON()))
    _add(insp, "enrollments", sa.Column("last_lesson_id", sa.Integer()))
    _add(insp, "class_quizzes", sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.false()))
    _add(insp, "class_quizzes", sa.Column("public_token", sa.String(40)))
    _add(insp, "class_quiz_questions", sa.Column("qtype", sa.String(8), nullable=False, server_default="mcq"))
    _add(insp, "class_quiz_questions", sa.Column("data", sa.JSON()))
    _add(insp, "class_quiz_questions", sa.Column("topic", sa.String(120)))
    _add(insp, "class_quiz_attempts", sa.Column("snapshot_json", sa.JSON()))
    insp = sa.inspect(op.get_bind())
    if "class_quizzes" in insp.get_table_names() and "ix_class_quizzes_public_token" not in {i["name"] for i in insp.get_indexes("class_quizzes")}:
        op.create_index("ix_class_quizzes_public_token", "class_quizzes", ["public_token"], unique=True)

    if "public_quiz_attempts" not in insp.get_table_names():
        op.create_table(
            "public_quiz_attempts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("quiz_id", sa.Integer(), sa.ForeignKey("class_quizzes.id", ondelete="CASCADE"), nullable=False),
            sa.Column("participant_name", sa.String(120), nullable=False),
            sa.Column("details", sa.JSON()),
            sa.Column("result_token", sa.String(40), nullable=False),
            sa.Column("score_pct", sa.Float()), sa.Column("correct_count", sa.Integer()), sa.Column("total", sa.Integer()),
            sa.Column("time_s", sa.Float()), sa.Column("snapshot_json", sa.JSON()), sa.Column("submitted_at", sa.DateTime()),
        )
        op.create_index("ix_public_quiz_attempts_quiz_id", "public_quiz_attempts", ["quiz_id"])
        op.create_index("ix_public_quiz_attempts_result_token", "public_quiz_attempts", ["result_token"], unique=True)

    if "adaptive_notes" not in insp.get_table_names():
        op.create_table(
            "adaptive_notes",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("lesson_id", sa.Integer(), sa.ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False),
            sa.Column("level", sa.String(12), nullable=False),
            sa.Column("content_md", sa.Text()), sa.Column("created_at", sa.DateTime()),
            sa.UniqueConstraint("user_id", "lesson_id", "level", name="uq_adaptive_note"),
        )
        op.create_index("ix_adaptive_notes_user_id", "adaptive_notes", ["user_id"])
        op.create_index("ix_adaptive_notes_lesson_id", "adaptive_notes", ["lesson_id"])


def downgrade():
    pass  # deliberately a no-op; restore from backup instead
