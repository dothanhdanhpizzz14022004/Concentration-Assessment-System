from datetime import datetime, timezone

import numpy as np
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..dependencies import get_db, get_face_service, get_settings
from ...core.config import Settings
from ...models import Attendance, Student
from ...services.sessions import get_session
from ...services.students import FaceService, load_gallery


router = APIRouter()


@router.post("/api/attendance/door")
def attendance_door(
    session_id: int = Form(...),
    image: UploadFile = File(...),
    connection: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    face_service: FaceService = Depends(get_face_service),
):
    get_session(connection, session_id)
    gallery = load_gallery(settings.gallery_path)
    if gallery is None:
        raise HTTPException(409, "Chua co sinh vien dang ky khuon mat")
    frame = face_service.decode_upload(image)
    face, _ = face_service.largest_face(frame)
    if face is None:
        raise HTTPException(422, "Khong tim thay khuon mat tai cua")

    similarities = np.asarray(gallery["vectors"]) @ face.normed_embedding
    order = np.argsort(similarities)[::-1]
    best_index = int(order[0])
    best_score = float(similarities[best_index])
    second_score = float(similarities[order[1]]) if len(order) > 1 else -1.0
    person_id = gallery["names"][best_index]
    if best_score < 0.40 or best_score - second_score < 0.05:
        return {
            "matched": False,
            "message": "Khong xac dinh duoc sinh vien",
            "confidence": best_score,
        }

    existing = connection.get(Attendance, (session_id, person_id))
    already_present = existing is not None
    if existing is None:
        connection.add(
            Attendance(
                session_id=session_id,
                person_id=person_id,
                checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                confidence=best_score,
                source="door",
            )
        )
        try:
            connection.commit()
        except IntegrityError:
            connection.rollback()
            existing = connection.get(Attendance, (session_id, person_id))
            if existing is None:
                raise
            already_present = True

    student = connection.get(Student, person_id)
    return {
        "matched": True,
        "already_present": already_present,
        "person_id": person_id,
        "name": student.name if student else person_id,
        "confidence": best_score,
        "face_url": f"/api/students/{person_id}/face",
    }


@router.get("/api/sessions/{sid}/attendance")
def session_attendance(sid: int, connection: Session = Depends(get_db)):
    get_session(connection, sid)
    rows = connection.execute(
        select(Attendance.person_id, Student.name, Attendance.checked_at, Attendance.confidence)
        .outerjoin(Student, Student.person_id == Attendance.person_id)
        .where(Attendance.session_id == sid)
        .order_by(Attendance.checked_at)
    ).all()
    return {
        "attendance": [
            {
                "person_id": row.person_id,
                "name": row.name,
                "checked_at": row.checked_at,
                "confidence": row.confidence,
            }
            for row in rows
        ]
    }
