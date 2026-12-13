import sqlite3
import sys
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from Backend.app.core.backup import backup_database, restore_database
from Backend.app.core.database import create_database_engine, create_session_factory
from Backend.manage_database import main as manage_database


BACKEND_DIR = Path(__file__).resolve().parents[1]


def alembic_config() -> Config:
    return Config(str(BACKEND_DIR / "alembic.ini"))


def create_legacy_database(path: Path, phase1_columns: bool = False) -> None:
    connection = sqlite3.connect(path)
    session_video_column = ", video_name TEXT" if phase1_columns else ""
    attendance_table = (
        "CREATE TABLE attendance(session_id INT, person_id TEXT, checked_at TEXT, "
        "confidence REAL, source TEXT, PRIMARY KEY(session_id, person_id));"
        "INSERT INTO attendance VALUES(1, 'T01', '2026-01-01T10:00:00+00:00', 0.9, 'door');"
        if phase1_columns
        else ""
    )
    connection.executescript(
        f"""
        CREATE TABLE students(person_id TEXT PRIMARY KEY, name TEXT);
        CREATE TABLE sessions(
            id INTEGER PRIMARY KEY, name TEXT, status TEXT, duration REAL DEFAULT 0,
            created TEXT DEFAULT CURRENT_TIMESTAMP{session_video_column}
        );
        CREATE TABLE tracks(
            session_id INT, key TEXT, seat TEXT, person_id TEXT, id_conf REAL,
            PRIMARY KEY(session_id, key)
        );
        CREATE TABLE behavior_segments(
            id INTEGER PRIMARY KEY, session_id INT, key TEXT, behavior TEXT,
            start REAL, end REAL, seconds REAL
        );
        CREATE INDEX seg_key ON behavior_segments(session_id, key, id);
        CREATE TABLE evaluations(
            session_id INT, key TEXT, seen_s REAL, focus_s REAL, head_down_s REAL,
            phone_s REAL, look_away_s REAL, focus_pct REAL, enough INT,
            PRIMARY KEY(session_id, key)
        );
        INSERT INTO students VALUES('T01', 'Test Student');
        INSERT INTO sessions(id, name, status, duration) VALUES(1, 'Test', 'ended', 2);
        INSERT INTO tracks VALUES(1, 'T01', 'G1', 'T01', 0.9);
        INSERT INTO behavior_segments VALUES(1, 1, 'T01', 'focus', 0, 2, 2);
        INSERT INTO evaluations VALUES(1, 'T01', 2, 2, 0, 0, 0, 100, 1);
        {attendance_table}
        """
    )
    connection.commit()
    connection.close()


def table_counts(path: Path) -> dict[str, int]:
    connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        names = [
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        return {
            name: connection.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
            for name in names
            if name != "alembic_version"
        }
    finally:
        connection.close()


def test_alembic_upgrade_and_downgrade_preserve_legacy_rows(tmp_path, monkeypatch):
    database_path = tmp_path / "focus.db"
    create_legacy_database(database_path)
    before = table_counts(database_path)
    backup = backup_database(database_path, tmp_path / "before-upgrade.sqlite3")
    assert backup.table_counts == before

    monkeypatch.setenv("CONCENTRATION_ROOT", str(tmp_path))
    monkeypatch.delenv("CONCENTRATION_DATABASE", raising=False)
    command.upgrade(alembic_config(), "head")
    command.check(alembic_config())

    engine = create_database_engine(database_path)
    try:
        assert inspect(engine).has_table("attendance")
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT version_num FROM alembic_version")) == (
                "0002_integrity_constraints"
            )
            assert connection.exec_driver_sql("PRAGMA integrity_check").scalar_one() == "ok"
            assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
        factory = create_session_factory(engine)
        with factory() as session:
            with pytest.raises(IntegrityError):
                session.execute(
                    text(
                        "INSERT INTO tracks(session_id, key, seat, person_id, id_conf) "
                        "VALUES(999, 'missing', 'G1', 'T01', 0.5)"
                    )
                )
            session.rollback()
        assert {
            table: count
            for table, count in table_counts(database_path).items()
            if table in before
        } == before
        assert table_counts(database_path)["attendance"] == 0
    finally:
        engine.dispose()

    command.downgrade(alembic_config(), "-1")
    assert table_counts(database_path) == before
    command.upgrade(alembic_config(), "head")
    assert {
        table: count
        for table, count in table_counts(database_path).items()
        if table in before
    } == before


def test_migration_handles_database_bootstrapped_by_phase1(tmp_path, monkeypatch):
    database_path = tmp_path / "focus.db"
    create_legacy_database(database_path, phase1_columns=True)
    before = table_counts(database_path)
    monkeypatch.setenv("CONCENTRATION_ROOT", str(tmp_path))
    monkeypatch.delenv("CONCENTRATION_DATABASE", raising=False)

    command.upgrade(alembic_config(), "head")

    assert table_counts(database_path) == before
    connection = sqlite3.connect(database_path)
    try:
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        assert connection.execute("SELECT COUNT(*) FROM attendance").fetchone()[0] == 1
    finally:
        connection.close()


def test_migration_accepts_percent_encoded_windows_database_url(tmp_path, monkeypatch):
    database_path = tmp_path / "data%20copy" / "focus.db"
    database_path.parent.mkdir()
    monkeypatch.setenv("CONCENTRATION_ROOT", str(tmp_path))
    monkeypatch.setenv("CONCENTRATION_DATABASE", str(database_path))

    command.upgrade(alembic_config(), "head")

    connection = sqlite3.connect(database_path)
    try:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == (
            "0002_integrity_constraints"
        )
    finally:
        connection.close()


def test_downgrade_refuses_to_drop_attendance_rows(tmp_path, monkeypatch):
    database_path = tmp_path / "focus.db"
    create_legacy_database(database_path)
    monkeypatch.setenv("CONCENTRATION_ROOT", str(tmp_path))
    monkeypatch.delenv("CONCENTRATION_DATABASE", raising=False)
    command.upgrade(alembic_config(), "head")
    engine = create_database_engine(database_path)
    factory = create_session_factory(engine)
    with factory.begin() as session:
        session.execute(
            text(
                "INSERT INTO attendance(session_id, person_id, checked_at, confidence, source) "
                "VALUES(1, 'T01', '2026-01-01T10:00:00+00:00', 0.9, 'door')"
            )
        )
    engine.dispose()

    with pytest.raises(RuntimeError, match="Refusing to drop attendance rows"):
        command.downgrade(alembic_config(), "-1")


def test_downgrade_refuses_to_drop_video_names(tmp_path, monkeypatch):
    database_path = tmp_path / "focus.db"
    create_legacy_database(database_path)
    monkeypatch.setenv("CONCENTRATION_ROOT", str(tmp_path))
    monkeypatch.delenv("CONCENTRATION_DATABASE", raising=False)
    command.upgrade(alembic_config(), "head")
    engine = create_database_engine(database_path)
    factory = create_session_factory(engine)
    with factory.begin() as session:
        session.execute(
            text("UPDATE sessions SET video_name='tracked.mp4' WHERE id=1")
        )
    engine.dispose()

    with pytest.raises(RuntimeError, match="Refusing to drop populated sessions.video_name"):
        command.downgrade(alembic_config(), "-1")


def test_backup_restore_verifies_and_never_overwrites(tmp_path):
    source = tmp_path / "focus.db"
    create_legacy_database(source)
    backup_path = tmp_path / "focus_backup.sqlite3"

    backup = backup_database(source, backup_path)
    assert backup.integrity_check == "ok"
    assert backup.table_counts == table_counts(source)
    with pytest.raises(FileExistsError):
        backup_database(source, backup_path)

    restored_path = tmp_path / "restored.sqlite3"
    restored = restore_database(backup_path, restored_path)
    assert restored.integrity_check == "ok"
    assert restored.table_counts == backup.table_counts
    with pytest.raises(FileExistsError):
        restore_database(backup_path, restored_path)


def test_database_manager_backs_up_before_migration(tmp_path, monkeypatch):
    database_path = tmp_path / "focus.db"
    create_legacy_database(database_path)
    monkeypatch.setenv("CONCENTRATION_ROOT", str(tmp_path))
    monkeypatch.delenv("CONCENTRATION_DATABASE", raising=False)
    monkeypatch.setattr(sys, "argv", ["manage_database", "upgrade"])

    manage_database()

    backups = list((tmp_path / "backups").glob("focus_*.sqlite3"))
    assert len(backups) == 1
    backup = backup_database(backups[0], tmp_path / "backup-verification.sqlite3")
    assert backup.table_counts == {
        "behavior_segments": 1,
        "evaluations": 1,
        "sessions": 1,
        "students": 1,
        "tracks": 1,
    }
