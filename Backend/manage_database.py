import argparse
from pathlib import Path

from alembic import command
from alembic.config import Config

from Backend.app.core.backup import (
    BackupReport,
    backup_database,
    restore_database,
    timestamped_backup_path,
)
from Backend.app.core.config import Settings
from Backend.app.core.database import create_database_engine, require_current_schema


BACKEND_DIR = Path(__file__).resolve().parent


def _backup_current_database(settings: Settings) -> BackupReport | None:
    if not settings.database_path.is_file():
        return None
    destination = timestamped_backup_path(
        settings.root_dir / "backups",
        settings.database_path.stem,
    )
    return backup_database(settings.database_path, destination)


def _print_report(report: BackupReport) -> None:
    print(f"Verified SQLite file: {report.path}")
    print(f"Integrity check: {report.integrity_check}")
    print(f"Table row counts: {report.table_counts}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage SQLite backup and Alembic migrations.")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("backup", help="Create and verify a timestamped online backup.")
    commands.add_parser("upgrade", help="Back up the current DB, then upgrade to Alembic head.")
    downgrade = commands.add_parser("downgrade", help="Back up the current DB, then downgrade.")
    downgrade.add_argument("revision", help="Alembic revision, for example -1.")
    restore = commands.add_parser("restore", help="Restore a backup to a new, non-existing path.")
    restore.add_argument("--backup", required=True, type=Path)
    restore.add_argument("--destination", required=True, type=Path)
    args = parser.parse_args()
    settings = Settings.from_environment()

    if args.action == "restore":
        _print_report(restore_database(args.backup, args.destination))
        return

    if args.action == "backup":
        destination = timestamped_backup_path(
            settings.root_dir / "backups",
            settings.database_path.stem,
        )
        _print_report(backup_database(settings.database_path, destination))
        return

    report = _backup_current_database(settings)
    if report is not None:
        _print_report(report)
    else:
        print("Database file does not exist yet; no pre-migration backup was needed.")

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    if args.action == "upgrade":
        command.upgrade(config, "head")
        engine = create_database_engine(settings.database_path)
        try:
            require_current_schema(engine)
        finally:
            engine.dispose()
    else:
        command.downgrade(config, args.revision)
    print("Database migration completed.")


if __name__ == "__main__":
    main()
