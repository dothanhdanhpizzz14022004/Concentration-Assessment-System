import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import func, select
from starlette.concurrency import run_in_threadpool

from ...models import LearningSession
from ...services.sessions import snapshot, snapshot_version


logger = logging.getLogger(__name__)
router = APIRouter()


@router.websocket("/ws")
async def websocket(
    websocket: WebSocket,
):
    await websocket.accept()

    def latest_snapshot():
        with websocket.app.state.session_factory() as connection:
            session_id = connection.scalar(select(func.max(LearningSession.id)))
            if session_id is None:
                return None
            return snapshot(connection, session_id, websocket.app.state.settings)

    try:
        async with websocket.app.state.broadcast_lock:
            websocket.app.state.clients.add(websocket)
            data = await run_in_threadpool(latest_snapshot)
            if data is not None:
                version = snapshot_version(data)
                current_version = websocket.app.state.broadcast_version
                if current_version is not None and version < current_version:
                    data = await run_in_threadpool(latest_snapshot)
                    version = snapshot_version(data) if data is not None else None
                if data is not None and version is not None:
                    if (
                        websocket.app.state.broadcast_version is None
                        or version >= websocket.app.state.broadcast_version
                    ):
                        websocket.app.state.broadcast_version = version
                        await websocket.send_json(data)
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        logger.debug("Websocket disconnected")
    finally:
        websocket.app.state.clients.discard(websocket)
