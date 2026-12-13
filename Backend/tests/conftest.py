from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config


BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
def migrated_root(tmp_path, monkeypatch):
    for name in (
        "CONCENTRATION_DATABASE",
        "CONCENTRATION_STUDENTS_CSV",
        "CONCENTRATION_OUTPUT_DIR",
        "CONCENTRATION_GALLERY",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CONCENTRATION_ROOT", str(tmp_path))
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
    return tmp_path
