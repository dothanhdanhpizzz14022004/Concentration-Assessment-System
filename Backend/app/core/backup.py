import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote


@dataclass(frozen=True)
class BackupReport:
    path: Path
    table_counts: dict[str, int]
    integrity_check: str


def timestamped_backup_path(directory: Path, database_name: str) -> Path:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    return directory / f"{database_name}_{timestamp}.sqlite3"


def _read_only_connection(path: Path) -> sqlite3.Connection:
    absolute_path = path.resolve()
    uri = f"file:{quote(absolute_path.as_posix(), safe='/:')}?mode=ro"
    return sqlite3.connect(uri, uri=True)


def _table_counts(connection: sqlite3.Connection) -> dict[str, int]:
    tables = connection.execute(
        "SELECT name FROM sqlite_master "
        "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    )
    return {
        row[0]: connection.execute(
            f"SELECT COUNT(*) FROM {_quote_identifier(row[0])}"
        ).fetchone()[0]
        for row in tables
    }


def _quote_identifier(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _verified_report(path: Path) -> BackupReport:
    connection = _read_only_connection(path)
    try:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise sqlite3.DatabaseError(
                f"Database integrity check failed for {path}: {integrity}"
            )
        return BackupReport(path, _table_counts(connection), integrity)
    finally:
        connection.close()


def _copy_database(source: Path, destination: Path) -> BackupReport:
    source = source.resolve()
    destination = destination.resolve()
    if source == destination:
        raise ValueError("Source and destination database paths must be different")
    if not source.is_file():
        raise FileNotFoundError(source)
    destination.parent.mkdir(parents=True, exist_ok=True)

    created = False
    succeeded = False
    try:
        descriptor = os.open(
            destination,
            os.O_CREAT | os.O_EXCL | os.O_WRONLY,
            0o600,
        )
        os.close(descriptor)
        created = True
        source_connection = _read_only_connection(source)
        try:
            destination_connection = sqlite3.connect(destination)
            try:
                source_connection.backup(destination_connection)
            finally:
                destination_connection.close()
        finally:
            source_connection.close()
        report = _verified_report(destination)
        succeeded = True
        return report
    finally:
        if created and not succeeded:
            destination.unlink()


def backup_database(source: Path, destination: Path) -> BackupReport:
    return _copy_database(source, destination)


def restore_database(backup: Path, destination: Path) -> BackupReport:
    backup_report = _verified_report(backup)
    restored_report = _copy_database(backup, destination)
    if restored_report.table_counts != backup_report.table_counts:
        destination.unlink()
        raise sqlite3.DatabaseError("Restored database table counts do not match backup")
    return restored_report
