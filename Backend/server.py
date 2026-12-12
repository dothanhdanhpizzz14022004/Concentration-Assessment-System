"""Backend danh gia tap trung: FastAPI + SQLite + WebSocket.

Chay tu thu muc Master:  python Script\\server.py      roi mo http://127.0.0.1:8000
"""
import asyncio
import csv
import re
import sqlite3
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from insightface.app import FaceAnalysis
from pydantic import BaseModel, Field

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DB = ROOT / "focus.db"
FACE_CROP_DIR = ROOT / "face_db" / "crops"
VIDEO_DIR = ROOT / "inference_out"
GALLERY_PATH = ROOT / "face_db" / "gallery.npz"

COUNTED = ["focus", "head_down", "phone", "look_away"]   # standing khong vao mau so
MIN_RUN = {"head_down": 2.0, "look_away": 5.0}           # ngan hon thi tinh la focus
MIN_CONF = 0.30
ENOUGH = 0.5            # thay duoc it nhat 50% thoi luong buoi
JOIN_GAP = 0.5          # giay: hai quan sat cung hanh vi cach nhau it hon thi noi lien

db = sqlite3.connect(DB, check_same_thread=False)
db.row_factory = sqlite3.Row
db.executescript("""
CREATE TABLE IF NOT EXISTS students(person_id TEXT PRIMARY KEY, name TEXT);
CREATE TABLE IF NOT EXISTS sessions(id INTEGER PRIMARY KEY, name TEXT, status TEXT,
    duration REAL DEFAULT 0, created TEXT DEFAULT CURRENT_TIMESTAMP, video_name TEXT);
CREATE TABLE IF NOT EXISTS tracks(session_id INT, key TEXT, seat TEXT, person_id TEXT,
    id_conf REAL, PRIMARY KEY(session_id, key));
CREATE TABLE IF NOT EXISTS behavior_segments(id INTEGER PRIMARY KEY, session_id INT, key TEXT,
    behavior TEXT, start REAL, end REAL, seconds REAL);
CREATE INDEX IF NOT EXISTS seg_key ON behavior_segments(session_id, key, id);
CREATE TABLE IF NOT EXISTS evaluations(session_id INT, key TEXT, seen_s REAL, focus_s REAL,
    head_down_s REAL, phone_s REAL, look_away_s REAL, focus_pct REAL, enough INT,
    PRIMARY KEY(session_id, key));
CREATE TABLE IF NOT EXISTS attendance(session_id INT, person_id TEXT,
    checked_at TEXT, confidence REAL, source TEXT,
    PRIMARY KEY(session_id, person_id));
""")
if "video_name" not in {row["name"] for row in db.execute("PRAGMA table_info(sessions)")}:
    db.execute("ALTER TABLE sessions ADD COLUMN video_name TEXT")
db.commit()


def load_students():
    """Danh sach nguoi da dang ky: students.csv (person_id,name). Chua co thi tao S01..S07."""
    path = ROOT / "students.csv"
    if not path.exists():
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["person_id", "name"])
            w.writerows([f"S{i:02d}", f"Sinh vien {i}"] for i in range(1, 8))
    with open(path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            db.execute("INSERT OR REPLACE INTO students VALUES(?,?)", (r["person_id"], r["name"]))
    db.commit()


load_students()
app = FastAPI()
clients = set()
face_app = None


def get_face_app():
    global face_app
    if face_app is None:
        face_app = FaceAnalysis(
            name="buffalo_l",
            allowed_modules=["detection", "recognition"],
            providers=["CPUExecutionProvider"],
        )
        face_app.prepare(ctx_id=-1, det_size=(640, 640))
    return face_app


def load_gallery():
    if not GALLERY_PATH.is_file():
        return None
    with np.load(GALLERY_PATH, allow_pickle=True) as gallery:
        return {
            "names": gallery["names"].tolist(),
            "sources": gallery["sources"].tolist(),
            "vectors": gallery["vectors"].astype("float32"),
        }


def save_gallery(names, sources, vectors):
    GALLERY_PATH.parent.mkdir(parents=True, exist_ok=True)
    np.savez(
        GALLERY_PATH,
        names=np.asarray(names),
        sources=np.asarray(sources),
        vectors=np.asarray(vectors, dtype="float32"),
    )


def decode_upload(upload):
    data = upload.file.read()
    image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(422, f"Khong doc duoc anh: {upload.filename}")
    return image


def largest_face(image):
    faces = get_face_app().get(image)
    if faces:
        face = max(
            faces,
            key=lambda item: (item.bbox[2] - item.bbox[0]) * (item.bbox[3] - item.bbox[1]),
        )
        return face, image

    padding = max(100, min(image.shape[:2]) // 4)
    padded = np.full(
        (image.shape[0] + 2 * padding, image.shape[1] + 2 * padding, 3),
        255,
        dtype=np.uint8,
    )
    padded[padding:padding + image.shape[0], padding:padding + image.shape[1]] = image
    faces = get_face_app().get(padded)
    if not faces:
        return None, image
    face = max(
        faces,
        key=lambda item: (item.bbox[2] - item.bbox[0]) * (item.bbox[3] - item.bbox[1]),
    )
    return face, padded


def face_crop(image, face):
    x1, y1, x2, y2 = (max(0, int(value)) for value in face.bbox)
    x2, y2 = min(image.shape[1], x2), min(image.shape[0], y2)
    crop = image[y1:y2, x1:x2]
    return crop if crop.size else None


def save_student_csv(person_id, name):
    path = ROOT / "students.csv"
    rows = []
    if path.exists():
        with open(path, newline="", encoding="utf-8-sig") as source:
            rows = [row for row in csv.DictReader(source) if row["person_id"] != person_id]
    rows.append({"person_id": person_id, "name": name})
    with open(path, "w", newline="", encoding="utf-8-sig") as target:
        writer = csv.DictWriter(target, fieldnames=["person_id", "name"])
        writer.writeheader()
        writer.writerows(rows)


class NewSession(BaseModel):
    name: str = "Buoi hoc"
    video_name: str | None = None


class Observation(BaseModel):
    seat: str
    person_id: str | None = None
    id_conf: float | None = None
    behavior: str
    conf: float = Field(ge=0, le=1)
    seconds: float = Field(gt=0, le=5)


class Packet(BaseModel):
    t: float = Field(ge=0)          # giay ke tu dau buoi, dau doan quan sat
    length: float = Field(gt=0, le=5)
    observations: list[Observation]


def get_session(sid):
    row = db.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
    if row is None:
        raise HTTPException(404, "Khong co session nay")
    return row


def get_session_video(session):
    video_name = session["video_name"]
    if not video_name:
        video_name = f"{Path(session['name']).name}_tracking.mp4"
    video = (VIDEO_DIR / video_name).resolve()
    if VIDEO_DIR.resolve() not in video.parents or not video.is_file():
        return None
    return video


def add_segment(sid, key, behavior, t, seconds):
    last = db.execute("SELECT * FROM behavior_segments WHERE session_id=? AND key=? "
                      "ORDER BY id DESC LIMIT 1", (sid, key)).fetchone()
    if last and last["behavior"] == behavior and t - last["end"] <= JOIN_GAP:
        db.execute("UPDATE behavior_segments SET end=?, seconds=seconds+? WHERE id=?",
                   (t + seconds, seconds, last["id"]))
    else:
        db.execute("INSERT INTO behavior_segments(session_id,key,behavior,start,end,seconds) "
                   "VALUES(?,?,?,?,?,?)", (sid, key, behavior, t, t + seconds, seconds))


def evaluate(sid, key, duration):
    total = dict.fromkeys(COUNTED, 0.0)
    for s in db.execute("SELECT * FROM behavior_segments WHERE session_id=? AND key=?", (sid, key)):
        behavior = s["behavior"]
        if s["end"] - s["start"] < MIN_RUN.get(behavior, 0) - 1e-6:
            behavior = "focus"
        total[behavior] += s["seconds"]
    seen = sum(total.values())
    pct = 100 * total["focus"] / seen if seen else None
    enough = int(duration > 0 and seen >= ENOUGH * duration)
    db.execute("INSERT OR REPLACE INTO evaluations VALUES(?,?,?,?,?,?,?,?,?)",
               (sid, key, seen, *(total[b] for b in COUNTED), pct, enough))


def snapshot(sid):
    session = dict(get_session(sid))
    rows = [dict(r) for r in db.execute(
        "SELECT e.*, t.seat, t.person_id, t.id_conf, s.name FROM evaluations e "
        "JOIN tracks t ON t.session_id=e.session_id AND t.key=e.key "
        "LEFT JOIN students s ON s.person_id=t.person_id WHERE e.session_id=? ORDER BY t.seat", (sid,))]
    for r in rows:      # "du du lieu" tinh theo thoi luong buoi hien tai
        r["enough"] = bool(r["seen_s"] >= ENOUGH * session["duration"])
        r["face_url"] = f"/api/students/{r['person_id']}/face" if r["person_id"] else None
        r["detail_url"] = f"/api/sessions/{sid}/students/{r['key']}"
    good = [r["focus_pct"] for r in rows if r["enough"]]
    sums = {b: sum(r[b + "_s"] for r in rows) for b in COUNTED}
    session["video_url"] = f"/api/sessions/{sid}/video" if get_session_video(session) else None
    session["attendance_count"] = db.execute(
        "SELECT COUNT(*) FROM attendance WHERE session_id=?", (sid,)
    ).fetchone()[0]
    return {"session": session, "students": rows,
            "recognized": sum(1 for r in rows if r["person_id"]),
            "avg_focus": sum(good) / len(good) if good else None,
            "behavior_seconds": sums}


def student_summary(sid, key):
    session = dict(get_session(sid))
    track = db.execute(
        "SELECT * FROM tracks WHERE session_id=? AND key=?", (sid, key)
    ).fetchone()
    if track is None:
        raise HTTPException(404, "Khong co sinh vien nay trong buoi hoc")
    student = dict(track)
    student["name"] = db.execute(
        "SELECT name FROM students WHERE person_id=?", (track["person_id"],)
    ).fetchone()
    student["name"] = student["name"][0] if student["name"] else None

    counts = dict.fromkeys(COUNTED, 0)
    durations = dict.fromkeys(COUNTED, 0.0)
    segments = []
    for row in db.execute(
        "SELECT behavior, start, end, seconds FROM behavior_segments "
        "WHERE session_id=? AND key=? ORDER BY start", (sid, key)
    ):
        behavior = row["behavior"]
        if row["end"] - row["start"] < MIN_RUN.get(behavior, 0) - 1e-6:
            behavior = "focus"
        counts[behavior] += 1
        durations[behavior] += row["seconds"]
        segments.append({
            "behavior": behavior,
            "start": row["start"],
            "end": row["end"],
            "seconds": row["seconds"],
        })

    seen = sum(durations.values())
    focus_pct = 100 * durations["focus"] / seen if seen else None
    distraction_behaviors = ["head_down", "phone", "look_away"]
    distraction_count = sum(counts[b] for b in distraction_behaviors)
    distraction_seconds = sum(durations[b] for b in distraction_behaviors)
    return {
        "session": session,
        "student": student,
        "face_url": f"/api/students/{track['person_id']}/face" if track["person_id"] else None,
        "seen_seconds": seen,
        "behavior_counts": counts,
        "behavior_seconds": durations,
        "distraction_count": distraction_count,
        "distraction_seconds": distraction_seconds,
        "focus_pct": focus_pct,
        "enough_data": seen >= ENOUGH * session["duration"],
        "formula": "Ti le tap trung = tong thoi gian focus / tong thoi gian duoc quan sat x 100%",
        "segments": segments,
    }


async def broadcast(data):
    for ws in list(clients):
        try:
            await asyncio.wait_for(ws.send_json(data), 2)
        except Exception:
            clients.discard(ws)


@app.get("/api/students")
async def list_students():
    rows = db.execute("SELECT person_id, name FROM students ORDER BY person_id").fetchall()
    return {
        "students": [
            {
                "person_id": row["person_id"],
                "name": row["name"],
                "face_url": f"/api/students/{row['person_id']}/face",
            }
            for row in rows
        ]
    }


@app.post("/api/students")
async def register_student(
    person_id: str = Form(...),
    name: str = Form(...),
    images: list[UploadFile] = File(...),
):
    person_id = person_id.strip()
    name = name.strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", person_id):
        raise HTTPException(422, "Ma sinh vien chi duoc dung chu, so, _ va -")
    if not name:
        raise HTTPException(422, "Ten sinh vien khong duoc de trong")
    if len(images) < 2:
        raise HTTPException(422, "Can it nhat 2 anh khuon mat de dang ky")

    embeddings, crops = [], []
    for upload in images:
        image = decode_upload(upload)
        face, detected_image = largest_face(image)
        if face is None:
            raise HTTPException(422, f"Khong tim thay khuon mat trong {upload.filename}")
        crop = face_crop(detected_image, face)
        if crop is None:
            raise HTTPException(422, f"Anh khuon mat khong hop le: {upload.filename}")
        embeddings.append(face.normed_embedding)
        crops.append(crop)

    vector = np.mean(embeddings, axis=0)
    vector /= np.linalg.norm(vector) or 1.0
    gallery = load_gallery()
    if gallery is None:
        names, sources, vectors = [], [], []
    else:
        names, sources, vectors = gallery["names"], gallery["sources"], gallery["vectors"].tolist()
    if person_id in names:
        index = names.index(person_id)
        names[index], sources[index], vectors[index] = person_id, "dashboard-registration", vector.tolist()
    else:
        names.append(person_id)
        sources.append("dashboard-registration")
        vectors.append(vector.tolist())
    save_gallery(names, sources, vectors)

    FACE_CROP_DIR.mkdir(parents=True, exist_ok=True)
    best_crop = max(crops, key=lambda crop: crop.shape[0] * crop.shape[1])
    cv2.imwrite(str(FACE_CROP_DIR / f"{person_id}.jpg"), best_crop)
    db.execute("INSERT OR REPLACE INTO students(person_id,name) VALUES(?,?)", (person_id, name))
    db.commit()
    save_student_csv(person_id, name)
    return {
        "ok": True,
        "person_id": person_id,
        "name": name,
        "face_url": f"/api/students/{person_id}/face",
        "images_used": len(images),
    }


@app.post("/api/attendance/door")
async def attendance_door(
    session_id: int = Form(...),
    image: UploadFile = File(...),
):
    get_session(session_id)
    gallery = load_gallery()
    if gallery is None:
        raise HTTPException(409, "Chua co sinh vien dang ky khuon mat")
    frame = decode_upload(image)
    face, _ = largest_face(frame)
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

    inserted = db.execute(
        "INSERT OR IGNORE INTO attendance(session_id,person_id,checked_at,confidence,source) "
        "VALUES(?,?,?,?,?)",
        (session_id, person_id, datetime.now().isoformat(timespec="seconds"), best_score, "door"),
    ).rowcount
    db.commit()
    row = db.execute(
        "SELECT name FROM students WHERE person_id=?", (person_id,)
    ).fetchone()
    return {
        "matched": True,
        "already_present": inserted == 0,
        "person_id": person_id,
        "name": row["name"] if row else person_id,
        "confidence": best_score,
        "face_url": f"/api/students/{person_id}/face",
    }


@app.get("/api/sessions/{sid}/attendance")
async def session_attendance(sid: int):
    get_session(sid)
    rows = db.execute(
        "SELECT a.person_id, s.name, a.checked_at, a.confidence "
        "FROM attendance a LEFT JOIN students s ON s.person_id=a.person_id "
        "WHERE a.session_id=? ORDER BY a.checked_at",
        (sid,),
    ).fetchall()
    return {"attendance": [dict(row) for row in rows]}


@app.post("/api/sessions")
async def create_session(body: NewSession):
    db.execute("UPDATE sessions SET status='ended' WHERE status='running'")
    video_name = Path(body.video_name).name if body.video_name else None
    sid = db.execute(
        "INSERT INTO sessions(name,status,video_name) VALUES(?,'running',?)",
        (body.name, video_name),
    ).lastrowid
    db.commit()
    await broadcast(snapshot(sid))
    return {"session_id": sid}


@app.post("/api/sessions/{sid}/packets")
async def receive(sid: int, packet: Packet):
    session = get_session(sid)                                    # 1. session dang chay
    if session["status"] != "running":
        raise HTTPException(409, "Session da ket thuc")
    if packet.t + 1e-6 < session["duration"]:
        raise HTTPException(409, "Goi cu hoac gui lap")
    known = {r[0] for r in db.execute("SELECT person_id FROM students")}
    duration = packet.t + packet.length
    changed, rejected = set(), 0
    for o in packet.observations:
        if o.person_id is not None and o.person_id not in known:  # 2. person ID ton tai
            raise HTTPException(422, f"person_id khong ton tai: {o.person_id}")
        if o.behavior not in COUNTED + ["standing"]:              # 3. du lieu hop le
            raise HTTPException(422, f"Hanh vi khong hop le: {o.behavior}")
        if o.conf < MIN_CONF or o.behavior == "standing":
            rejected += 1
            continue
        key = o.person_id or f"unknown:{o.seat}"
        db.execute("INSERT OR REPLACE INTO tracks VALUES(?,?,?,?,?)",     # 4. track
                   (sid, key, o.seat, o.person_id, o.id_conf))
        add_segment(sid, key, o.behavior, packet.t, min(o.seconds, packet.length))  # 5, 6
        changed.add(key)
    db.execute("UPDATE sessions SET duration=? WHERE id=?", (duration, sid))
    for key in changed:                                           # 7, 8
        evaluate(sid, key, duration)
    db.commit()
    await broadcast(snapshot(sid))                                # 9. WebSocket
    return {"accepted": len(packet.observations) - rejected, "rejected": rejected}


@app.post("/api/sessions/{sid}/end")
async def end_session(sid: int):
    get_session(sid)
    db.execute("UPDATE sessions SET status='ended' WHERE id=?", (sid,))
    db.commit()
    await broadcast(snapshot(sid))
    return {"ok": True}


@app.get("/api/sessions/{sid}")
async def read_session(sid: int):
    return snapshot(sid)


@app.get("/api/sessions/{sid}/students/{key}")
async def read_student(sid: int, key: str):
    return student_summary(sid, key)


@app.get("/api/sessions/{sid}/video")
async def read_video(sid: int):
    session = get_session(sid)
    video = get_session_video(session)
    if video is None:
        raise HTTPException(404, "Khong tim thay video")
    return FileResponse(video, media_type="video/mp4")


@app.get("/api/students/{person_id}/face")
async def read_face(person_id: str):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", person_id):
        raise HTTPException(404, "Khong tim thay anh khuon mat")
    face = (FACE_CROP_DIR / f"{person_id}.jpg").resolve()
    if FACE_CROP_DIR.resolve() not in face.parents or not face.is_file():
        raise HTTPException(404, "Khong tim thay anh khuon mat")
    return FileResponse(face)


@app.websocket("/ws")
async def websocket(ws: WebSocket):
    await ws.accept()
    row = db.execute("SELECT MAX(id) FROM sessions").fetchone()
    if row[0]:
        await ws.send_json(snapshot(row[0]))
    clients.add(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        clients.discard(ws)


@app.get("/")
async def page():
    return FileResponse(ROOT / "frontend" / "dashboard.html")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")


