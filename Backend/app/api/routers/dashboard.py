from fastapi import APIRouter, Depends, FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from ..dependencies import get_settings
from ...core.config import Settings


router = APIRouter()


@router.get("/")
def page(settings: Settings = Depends(get_settings)):
    frontend_dir = settings.root_dir / "Frontend"
    built_entry = frontend_dir / "dist" / "index.html"
    legacy_entry = frontend_dir / "dashboard.html"
    return FileResponse(built_entry if built_entry.is_file() else legacy_entry)


def mount_frontend_assets(app: FastAPI, settings: Settings) -> None:
    assets_dir = settings.root_dir / "Frontend" / "dist" / "assets"
    if assets_dir.is_dir():
        app.mount(
            "/assets",
            StaticFiles(directory=assets_dir),
            name="frontend-assets",
        )
