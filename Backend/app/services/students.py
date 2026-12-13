import csv
import re
import threading
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from fastapi import HTTPException, UploadFile
from insightface.app import FaceAnalysis
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Student


class FaceService:
    def __init__(self) -> None:
        self._app: FaceAnalysis | None = None
        self._lock = threading.Lock()

    def _detect(self, image: np.ndarray) -> list[Any]:
        with self._lock:
            if self._app is None:
                self._app = FaceAnalysis(
                    name="buffalo_l",
                    allowed_modules=["detection", "recognition"],
                    providers=["CPUExecutionProvider"],
                )
                self._app.prepare(ctx_id=-1, det_size=(640, 640))
            return self._app.get(image)

    def decode_upload(self, upload: UploadFile) -> np.ndarray:
        data = upload.file.read()
        image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise HTTPException(422, f"Khong doc duoc anh: {upload.filename}")
        return image

    def largest_face(self, image: np.ndarray) -> tuple[Any | None, np.ndarray]:
        faces = self._detect(image)
        if faces:
            return max(
                faces,
                key=lambda item: (item.bbox[2] - item.bbox[0]) * (item.bbox[3] - item.bbox[1]),
            ), image

        padding = max(100, min(image.shape[:2]) // 4)
        padded = np.full(
            (image.shape[0] + 2 * padding, image.shape[1] + 2 * padding, 3),
            255,
            dtype=np.uint8,
        )
        padded[padding:padding + image.shape[0], padding:padding + image.shape[1]] = image
        faces = self._detect(padded)
        if not faces:
            return None, image
        face = max(
            faces,
            key=lambda item: (item.bbox[2] - item.bbox[0]) * (item.bbox[3] - item.bbox[1]),
        )
        return face, padded


def face_crop(image: np.ndarray, face: Any) -> np.ndarray | None:
    x1, y1, x2, y2 = (max(0, int(value)) for value in face.bbox)
    x2, y2 = min(image.shape[1], x2), min(image.shape[0], y2)
    crop = image[y1:y2, x1:x2]
    return crop if crop.size else None


def load_gallery(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    with np.load(path, allow_pickle=True) as gallery:
        return {
            "names": gallery["names"].tolist(),
            "sources": gallery["sources"].tolist(),
            "vectors": gallery["vectors"].astype("float32"),
        }


def save_gallery(path: Path, names: list[str], sources: list[str], vectors: list[list[float]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(
        path,
        names=np.asarray(names),
        sources=np.asarray(sources),
        vectors=np.asarray(vectors, dtype="float32"),
    )


def load_students(connection: Session, path: Path) -> None:
    if not path.exists():
        existing_students = connection.scalars(
            select(Student).order_by(Student.person_id)
        ).all()
        with open(path, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)
            writer.writerow(["person_id", "name"])
            if existing_students:
                writer.writerows(
                    (student.person_id, student.name)
                    for student in existing_students
                )
            else:
                writer.writerows([f"S{i:02d}", f"Sinh vien {i}"] for i in range(1, 8))
    with open(path, newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            if connection.get(Student, row["person_id"]) is None:
                connection.add(Student(person_id=row["person_id"], name=row["name"]))
    connection.commit()


def save_student_csv(path: Path, person_id: str, name: str) -> None:
    rows = []
    if path.exists():
        with open(path, newline="", encoding="utf-8-sig") as source:
            rows = [
                row for row in csv.DictReader(source)
                if row["person_id"] != person_id
            ]
    rows.append({"person_id": person_id, "name": name})
    with open(path, "w", newline="", encoding="utf-8-sig") as target:
        writer = csv.DictWriter(target, fieldnames=["person_id", "name"])
        writer.writeheader()
        writer.writerows(rows)


def validate_person_id(person_id: str) -> str:
    person_id = person_id.strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", person_id):
        raise HTTPException(422, "Ma sinh vien chi duoc dung chu, so, _ va -")
    return person_id
