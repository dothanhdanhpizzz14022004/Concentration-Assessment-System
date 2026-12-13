from pathlib import Path

from sqlalchemy import URL, create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


CURRENT_SCHEMA_REVISION = "0002_integrity_constraints"


def create_database_engine(path: Path) -> Engine:
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        URL.create("sqlite", database=str(path)),
        connect_args={"timeout": 5.0, "check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def set_sqlite_pragmas(connection, _record) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


def require_current_schema(engine: Engine) -> None:
    if not inspect(engine).has_table("alembic_version"):
        raise RuntimeError(
            "Database schema is not managed by Alembic; create a backup and run "
            "'python Backend\\manage_database.py upgrade' before starting the API."
        )
    with engine.connect() as connection:
        revision = connection.scalar(text("SELECT version_num FROM alembic_version"))
    if revision != CURRENT_SCHEMA_REVISION:
        raise RuntimeError(
            f"Database schema revision is {revision!r}; expected "
            f"{CURRENT_SCHEMA_REVISION!r}. Back up and run the database upgrade command."
        )
