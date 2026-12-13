import logging
import re
from typing import Any

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..dependencies import get_db, get_face_service, get_settings
from ...core.config import Settings
from ...models import Student
from ...services.students import (
    FaceService,
    face_crop,
    load_gallery,
    save_gallery,
    save_student_csv,
    validate_person_id,
)


logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/api/students")
def list_students(connection: Session = Depends(get_db)):
    rows = connection.scalars(select(Student).order_by(Student.person_id))
    return {
        "students": [
            {
                "person_id": row.person_id,
                "name": row.name,
                "face_url": f"/api/students/{row.person_id}/face",
            }
            for row in rows
        ]
    }


@router.post("/api/students")
def register_student(
    person_id: str = Form(...),
    name: str = Form(...),
    images: list[UploadFile] = File(...),
    connection: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    face_service: FaceService = Depends(get_face_service),
):
    person_id = validate_person_id(person_id)
    name = name.strip()
    if not name:
        raise HTTPException(422, "Ten sinh vien khong duoc de trong")
    if len(images) < 2:
        raise HTTPException(422, "Can it nhat 2 anh khuon mat de dang ky")

    embeddings = []
    crops = []
    for upload in images:
        image = face_service.decode_upload(upload)
        face, detected_image = face_service.largest_face(image)
        if face is None:
            raise HTTPException(422, f"Khong tim thay khuon mat trong {upload.filename}")
        crop = face_crop(detected_image, face)
        if crop is None:
            raise HTTPException(422, f"Anh khuon mat khong hop le: {upload.filename}")
        embeddings.append(face.normed_embedding)
        crops.append(crop)

    vector = np.mean(embeddings, axis=0)
    vector /= np.linalg.norm(vector) or 1.0
    gallery = load_gallery(settings.gallery_path)
    if gallery is None:
        names, sources, vectors = [], [], []
    else:
        names = gallery["names"]
        sources = gallery["sources"]
        vectors = gallery["vectors"].tolist()
    if person_id in names:
        index = names.index(person_id)
        names[index], sources[index], vectors[index] = (
            person_id,
            "dashboard-registration",
            vector.tolist(),
        )
    else:
        names.append(person_id)
        sources.append("dashboard-registration")
        vectors.append(vector.tolist())
    save_gallery(settings.gallery_path, names, sources, vectors)

    settings.face_crop_dir.mkdir(parents=True, exist_ok=True)
    best_crop = max(crops, key=lambda crop: crop.shape[0] * crop.shape[1])
    cv2.imwrite(str(settings.face_crop_dir / f"{person_id}.jpg"), best_crop)
    student = connection.get(Student, person_id)
    if student is None:
        student = Student(person_id=person_id, name=name)
        connection.add(student)
    else:
        student.name = name
    connection.commit()
    save_student_csv(settings.students_csv, person_id, name)
    logger.info("Registered face profile")
    return {
        "ok": True,
        "person_id": person_id,
        "name": name,
        "face_url": f"/api/students/{person_id}/face",
        "images_used": len(images),
    }


@router.get("/api/students/{person_id}/face")
def read_face(person_id: str, settings: Settings = Depends(get_settings)):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", person_id):
        raise HTTPException(404, "Khong tim thay anh khuon mat")
    face = (settings.face_crop_dir / f"{person_id}.jpg").resolve()
    if settings.face_crop_dir.resolve() not in face.parents or not face.is_file():
        raise HTTPException(404, "Khong tim thay anh khuon mat")
    return FileResponse(face)
