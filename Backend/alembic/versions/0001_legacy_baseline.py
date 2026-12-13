"""Record the SQLite schema that predates Alembic.

Revision ID: 0001_legacy_baseline
Revises:
"""
from alembic import op


revision = "0001_legacy_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE TABLE IF NOT EXISTS students("
        "person_id TEXT PRIMARY KEY, name TEXT)"
    )
    op.execute(
        "CREATE TABLE IF NOT EXISTS sessions("
        "id INTEGER PRIMARY KEY, name TEXT, status TEXT, "
        "duration REAL DEFAULT 0, created TEXT DEFAULT CURRENT_TIMESTAMP)"
    )
    op.execute(
        "CREATE TABLE IF NOT EXISTS tracks("
        "session_id INT, key TEXT, seat TEXT, person_id TEXT, id_conf REAL, "
        "PRIMARY KEY(session_id, key))"
    )
    op.execute(
        "CREATE TABLE IF NOT EXISTS behavior_segments("
        "id INTEGER PRIMARY KEY, session_id INT, key TEXT, behavior TEXT, "
        "start REAL, end REAL, seconds REAL)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS seg_key "
        "ON behavior_segments(session_id, key, id)"
    )
    op.execute(
        "CREATE TABLE IF NOT EXISTS evaluations("
        "session_id INT, key TEXT, seen_s REAL, focus_s REAL, head_down_s REAL, "
        "phone_s REAL, look_away_s REAL, focus_pct REAL, enough INT, "
        "PRIMARY KEY(session_id, key))"
    )


def downgrade() -> None:
    connection = op.get_bind()
    tables = (
        "evaluations",
        "behavior_segments",
        "tracks",
        "sessions",
        "students",
    )
    populated = [
        table for table in tables
        if connection.exec_driver_sql(f'SELECT COUNT(*) FROM "{table}"').scalar_one()
    ]
    if populated:
        raise RuntimeError(
            "Refusing to downgrade the baseline while application rows exist: "
            + ", ".join(populated)
        )
    op.execute("DROP INDEX IF EXISTS seg_key")
    op.execute("DROP TABLE IF EXISTS evaluations")
    op.execute("DROP TABLE IF EXISTS behavior_segments")
    op.execute("DROP TABLE IF EXISTS tracks")
    op.execute("DROP TABLE IF EXISTS sessions")
    op.execute("DROP TABLE IF EXISTS students")
