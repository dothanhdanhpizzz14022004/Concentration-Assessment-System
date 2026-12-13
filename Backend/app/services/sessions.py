from pathlib import Path
from typing import Any

from fastapi import HTTPException
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from ..core.config import Settings
from ..models import (
    Attendance,
    BehaviorSegment,
    Evaluation,
    LearningSession,
    Student,
    Track,
)
from .evaluation import COUNTED, ENOUGH, MIN_RUN


def get_session(connection: Session, session_id: int) -> LearningSession:
    row = connection.get(LearningSession, session_id)
    if row is None:
        raise HTTPException(404, "Khong co session nay")
    return row


def get_session_video(
    session: LearningSession | dict[str, Any],
    settings: Settings,
) -> Path | None:
    video_name = session["video_name"] if isinstance(session, dict) else session.video_name
    session_name = session["name"] if isinstance(session, dict) else session.name
    if not video_name:
        video_name = f"{Path(session_name).name}_tracking.mp4"
    video = (settings.video_dir / video_name).resolve()
    if settings.video_dir.resolve() not in video.parents or not video.is_file():
        return None
    return video


def _session_data(session: LearningSession) -> dict[str, Any]:
    return {
        column.name: getattr(session, column.key)
        for column in LearningSession.__table__.columns
    }


def snapshot(connection: Session, session_id: int, settings: Settings) -> dict[str, Any]:
    session_record = get_session(connection, session_id)
    session = _session_data(session_record)
    rows = []
    statement = (
        select(Evaluation, Track, Student.name)
        .join(
            Track,
            and_(
                Track.session_id == Evaluation.session_id,
                Track.key == Evaluation.key,
            ),
        )
        .outerjoin(Student, Student.person_id == Track.person_id)
        .where(Evaluation.session_id == session_id)
        .order_by(Track.seat)
    )
    for evaluation, track, student_name in connection.execute(statement):
        row = {
            column.name: getattr(evaluation, column.key)
            for column in Evaluation.__table__.columns
        }
        row.update(
            seat=track.seat,
            person_id=track.person_id,
            id_conf=track.id_conf,
            name=student_name,
        )
        row["enough"] = bool(row["seen_s"] >= ENOUGH * session["duration"])
        row["face_url"] = f"/api/students/{row['person_id']}/face" if row["person_id"] else None
        row["detail_url"] = f"/api/sessions/{session_id}/students/{track.key}"
        rows.append(row)

    good = [row["focus_pct"] for row in rows if row["enough"]]
    sums = {
        behavior: sum(row[f"{behavior}_s"] for row in rows)
        for behavior in COUNTED
    }
    session["video_url"] = (
        f"/api/sessions/{session_id}/video"
        if get_session_video(session_record, settings)
        else None
    )
    session["attendance_count"] = connection.scalar(
        select(func.count())
        .select_from(Attendance)
        .where(Attendance.session_id == session_id)
    )
    return {
        "session": session,
        "students": rows,
        "recognized": sum(1 for row in rows if row["person_id"]),
        "avg_focus": sum(good) / len(good) if good else None,
        "behavior_seconds": sums,
    }


def snapshot_version(data: dict[str, Any]) -> tuple[int, float, int]:
    session = data["session"]
    return (
        int(session["id"]),
        float(session["duration"]),
        int(session["status"] == "ended"),
    )


def student_summary(
    connection: Session,
    session_id: int,
    key: str,
) -> dict[str, Any]:
    session = _session_data(get_session(connection, session_id))
    track = connection.get(Track, (session_id, key))
    if track is None:
        raise HTTPException(404, "Khong co sinh vien nay trong buoi hoc")
    student = connection.get(Student, track.person_id) if track.person_id else None
    student_data = {
        "session_id": track.session_id,
        "key": track.key,
        "seat": track.seat,
        "person_id": track.person_id,
        "id_conf": track.id_conf,
        "name": student.name if student else None,
    }

    counts = dict.fromkeys(COUNTED, 0)
    durations = dict.fromkeys(COUNTED, 0.0)
    segments = []
    for row in connection.scalars(
        select(BehaviorSegment)
        .where(
            BehaviorSegment.session_id == session_id,
            BehaviorSegment.key == key,
        )
        .order_by(BehaviorSegment.start)
    ):
        behavior = row.behavior
        if row.end - row.start < MIN_RUN.get(behavior, 0) - 1e-6:
            behavior = "focus"
        counts[behavior] += 1
        durations[behavior] += row.seconds
        segments.append({
            "behavior": behavior,
            "start": row.start,
            "end": row.end,
            "seconds": row.seconds,
        })

    seen = sum(durations.values())
    focus_pct = 100 * durations["focus"] / seen if seen else None
    distractions = ("head_down", "phone", "look_away")
    return {
        "session": session,
        "student": student_data,
        "face_url": (
            f"/api/students/{track.person_id}/face"
            if track.person_id
            else None
        ),
        "seen_seconds": seen,
        "behavior_counts": counts,
        "behavior_seconds": durations,
        "distraction_count": sum(counts[behavior] for behavior in distractions),
        "distraction_seconds": sum(durations[behavior] for behavior in distractions),
        "focus_pct": focus_pct,
        "enough_data": seen >= ENOUGH * session["duration"],
        "formula": "Ti le tap trung = tong thoi gian focus / tong thoi gian duoc quan sat x 100%",
        "segments": segments,
    }
