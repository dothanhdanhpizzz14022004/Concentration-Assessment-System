from contextlib import asynccontextmanager
import asyncio
import logging
from collections.abc import AsyncGenerator

from fastapi import FastAPI

from .api.routers import attendance, dashboard, sessions, students, websocket
from .core.config import Settings
from .core.database import (
    create_database_engine,
    create_session_factory,
    require_current_schema,
)
from .core.logging import configure_logging
from .services.students import FaceService, load_students


logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or Settings.from_environment()
    configure_logging()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        engine = create_database_engine(app_settings.database_path)
        session_factory = create_session_factory(engine)
        app.state.settings = app_settings
        app.state.engine = engine
        app.state.session_factory = session_factory
        app.state.clients = set()
        app.state.broadcast_lock = asyncio.Lock()
        app.state.broadcast_version = None
        app.state.face_service = FaceService()
        try:
            require_current_schema(engine)
            with session_factory() as session:
                load_students(session, app_settings.students_csv)
            logger.info("Backend database initialized at %s", app_settings.database_path)
            yield
        finally:
            engine.dispose()

    app = FastAPI(lifespan=lifespan)
    app.include_router(students.router)
    app.include_router(attendance.router)
    app.include_router(sessions.router)
    app.include_router(websocket.router)
    app.include_router(dashboard.router)
    dashboard.mount_frontend_assets(app, app_settings)
    return app


app = create_app()
