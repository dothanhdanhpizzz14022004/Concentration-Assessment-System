from collections.abc import Generator

from sqlalchemy.orm import Session
from starlette.requests import HTTPConnection

from ..core.config import Settings
from ..services.students import FaceService


def get_db(request: HTTPConnection) -> Generator[Session, None, None]:
    session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


def get_settings(request: HTTPConnection) -> Settings:
    return request.app.state.settings


def get_face_service(request: HTTPConnection) -> FaceService:
    return request.app.state.face_service
