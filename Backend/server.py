"""Backend danh gia tap trung: FastAPI + SQLite + WebSocket.

Chay tu thu muc Master:  python Script\\server.py      roi mo http://127.0.0.1:8000
"""
import asyncio
import csv
import sqlite3
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DB = ROOT / "focus.db"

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
    duration REAL DEFAULT 0, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS tracks(session_id INT, key TEXT, seat TEXT, person_id TEXT,
    id_conf REAL, PRIMARY KEY(session_id, key));
CREATE TABLE IF NOT EXISTS behavior_segments(id INTEGER PRIMARY KEY, session_id INT, key TEXT,
    behavior TEXT, start REAL, end REAL, seconds REAL);
CREATE INDEX IF NOT EXISTS seg_key ON behavior_segments(session_id, key, id);
CREATE TABLE IF NOT EXISTS evaluations(session_id INT, key TEXT, seen_s REAL, focus_s REAL,
    head_down_s REAL, phone_s REAL, look_away_s REAL, focus_pct REAL, enough INT,
    PRIMARY KEY(session_id, key));
""")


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


class NewSession(BaseModel):
    name: str = "Buoi hoc"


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
    good = [r["focus_pct"] for r in rows if r["enough"]]
    sums = {b: sum(r[b + "_s"] for r in rows) for b in COUNTED}
    return {"session": session, "students": rows,
            "recognized": sum(1 for r in rows if r["person_id"]),
            "avg_focus": sum(good) / len(good) if good else None,
            "behavior_seconds": sums}


async def broadcast(data):
    for ws in list(clients):
        try:
            await asyncio.wait_for(ws.send_json(data), 2)
        except Exception:
            clients.discard(ws)


@app.post("/api/sessions")
async def create_session(body: NewSession):
    db.execute("UPDATE sessions SET status='ended' WHERE status='running'")
    sid = db.execute("INSERT INTO sessions(name,status) VALUES(?,'running')", (body.name,)).lastrowid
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


