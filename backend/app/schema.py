"""Add the columns introduced by the on-demand quiz release to an EXISTING database.

``db.create_all()`` creates missing tables but never adds columns to tables that already exist, so a database created
by an older version would fail on the new fields. This runs at start-up, only adds what is missing, never drops or
rewrites anything, and never stops the app from booting (problems are logged). The same changes exist as Alembic
migration 0004 for deployments that run ``alembic upgrade head``.
"""
from sqlalchemy import inspect, text

# (table, column, SQL type, default clause per dialect family)
NEW_COLUMNS = [
    ("question_bank", "qtype", "VARCHAR(8) NOT NULL DEFAULT 'mcq'"),
    ("question_bank", "data", "JSON"),
    ("responses", "answer_json", "JSON"),
    ("quiz_attempts", "snapshot_json", "JSON"),
    ("enrollments", "last_lesson_id", "INTEGER"),
    ("class_quizzes", "is_public", "BOOLEAN NOT NULL DEFAULT {false}"),
    ("class_quizzes", "public_token", "VARCHAR(40)"),
    ("class_quiz_questions", "qtype", "VARCHAR(8) NOT NULL DEFAULT 'mcq'"),
    ("class_quiz_questions", "data", "JSON"),
    ("class_quiz_questions", "topic", "VARCHAR(120)"),
    ("class_quiz_attempts", "snapshot_json", "JSON"),
]


def ensure_schema(db, logger):
    engine = db.engine
    false = "FALSE" if engine.dialect.name == "postgresql" else "0"
    try:
        insp = inspect(engine)
        tables = set(insp.get_table_names())
        for table, column, ddl in NEW_COLUMNS:
            if table not in tables or column in {c["name"] for c in insp.get_columns(table)}:
                continue
            try:
                with engine.begin() as conn:
                    conn.execute(text(f'ALTER TABLE {table} ADD COLUMN {column} {ddl.format(false=false)}'))
                logger.info("Added column %s.%s", table, column)
            except Exception as exc:  # noqa: BLE001 - e.g. another worker added it a moment ago
                logger.warning("Could not add %s.%s: %s", table, column, exc)
        if "class_quizzes" in tables:
            try:
                with engine.begin() as conn:
                    conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_class_quizzes_public_token ON class_quizzes (public_token)"))
            except Exception as exc:  # noqa: BLE001
                logger.warning("Could not create public_token index: %s", exc)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Schema check skipped: %s", exc)
