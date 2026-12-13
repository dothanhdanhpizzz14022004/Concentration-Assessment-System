import asyncio
import logging
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.websockets import WebSocketDisconnect

from ..dependencies import get_db, get_settings
from ...core.config import Settings
from ...models import LearningSession, Student, Track
from ...schemas.session import NewSession, Packet
from ...services.evaluation import COUNTED, MIN_CONF, add_segment, evaluate
from ...services.sessions import (
    get_session,
    get_session_video,
    snapshot,
    snapshot_version,
    student_summary,
)


logger = logging.getLogger(__name__)
router = APIRouter()


async def broadcast(app, data):
    async with app.state.broadcast_lock:
        version = snapshot_version(data)
        if app.state.broadcast_version is not None and version < app.state.broadcast_version:
            return
        app.state.broadcast_version = version
        for websocket in list(app.state.clients):
            try:
                await asyncio.wait_for(websocket.send_json(data), 2)
            except (asyncio.TimeoutError, WebSocketDisconnect, OSError, RuntimeError) as error:
                logger.debug("Removing disconnected websocket: %s", error)
                app.state.clients.discard(websocket)


@router.post("/api/sessions")
def create_session(
    body: NewSession,
    background_tasks: BackgroundTasks,
    request: Request,
    connection: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    video_name = Path(body.video_name).name if body.video_name else None
    with connection.begin():
        connection.query(LearningSession).filter(
            LearningSession.status == "running"
        ).update({"status": "ended"})
        session = LearningSession(
            name=body.name,
            status="running",
            video_name=video_name,
        )
        connection.add(session)
        connection.flush()
        session_id = session.id
    data = snapshot(connection, session_id, settings)
    background_tasks.add_task(broadcast, request.app, data)
    return {"session_id": session_id}


@router.post("/api/sessions/{sid}/packets")
def receive(
    sid: int,
    packet: Packet,
    background_tasks: BackgroundTasks,
    request: Request,
    connection: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    rejected = 0
    changed = set()
    with connection.begin():
        session = get_session(connection, sid)
        if session.status != "running":
            raise HTTPException(409, "Session da ket thuc")
        if packet.t + 1e-6 < session.duration:
            raise HTTPException(409, "Goi cu hoac gui lap")

        known = set(connection.scalars(select(Student.person_id)))
        observation_keys = set()
        for observation in packet.observations:
            if observation.person_id is not None and observation.person_id not in known:
                raise HTTPException(422, f"person_id khong ton tai: {observation.person_id}")
            if observation.behavior not in COUNTED + ("standing",):
                raise HTTPException(422, f"Hanh vi khong hop le: {observation.behavior}")
            if observation.conf < MIN_CONF or observation.behavior == "standing":
                continue
            key = observation.person_id or f"unknown:{observation.seat}"
            if key in observation_keys:
                raise HTTPException(422, f"Quan sat trung lap cho key: {key}")
            observation_keys.add(key)

        duration = packet.t + packet.length
        for observation in packet.observations:
            if observation.conf < MIN_CONF or observation.behavior == "standing":
                rejected += 1
                continue
            key = observation.person_id or f"unknown:{observation.seat}"
            track = connection.get(Track, (sid, key))
            if track is None:
                track = Track(
                    session_id=sid,
                    key=key,
                    seat=observation.seat,
                    person_id=observation.person_id,
                    id_conf=observation.id_conf,
                )
                connection.add(track)
            else:
                track.seat = observation.seat
                track.person_id = observation.person_id
                track.id_conf = observation.id_conf
            add_segment(
                connection,
                sid,
                key,
                observation.behavior,
                packet.t,
                min(observation.seconds, packet.length),
            )
            changed.add(key)

        session.duration = duration
        for key in changed:
            evaluate(connection, sid, key, duration)

    data = snapshot(connection, sid, settings)
    background_tasks.add_task(broadcast, request.app, data)
    return {
        "accepted": len(packet.observations) - rejected,
        "rejected": rejected,
    }


@router.post("/api/sessions/{sid}/end")
def end_session(
    sid: int,
    background_tasks: BackgroundTasks,
    request: Request,
    connection: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    with connection.begin():
        session = get_session(connection, sid)
        session.status = "ended"
    data = snapshot(connection, sid, settings)
    background_tasks.add_task(broadcast, request.app, data)
    return {"ok": True}


@router.get("/api/sessions/{sid}")
def read_session(
    sid: int,
    connection: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return snapshot(connection, sid, settings)


@router.get("/api/sessions/{sid}/students/{key}")
def read_student(
    sid: int,
    key: str,
    connection: Session = Depends(get_db),
):
    return student_summary(connection, sid, key)


@router.get("/api/sessions/{sid}/video")
def read_video(
    sid: int,
    connection: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    session = get_session(connection, sid)
    video = get_session_video(session, settings)
    if video is None:
        raise HTTPException(404, "Khong tim thay video")
    return FileResponse(video, media_type="video/mp4")
