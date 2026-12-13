import csv
import asyncio
import urllib.error
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from Backend import replay
from Backend.app.api.routers.sessions import broadcast
from Backend.app.core.config import Settings
from Backend.app.main import create_app


def make_settings(tmp_path):
    csv_path = tmp_path / "students.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["person_id", "name"])
        writer.writerow(["S01", "Synthetic Student"])
    return Settings(
        root_dir=tmp_path,
        database_path=tmp_path / "focus.db",
        face_crop_dir=tmp_path / "face_db" / "crops",
        video_dir=tmp_path / "inference_out",
        gallery_path=tmp_path / "face_db" / "gallery.npz",
        students_csv=csv_path,
    )


def write_observation_files(tmp_path):
    observations = tmp_path / "sample_observations.csv"
    with observations.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "frame_idx",
                "time_s",
                "raw_class",
                "confidence",
                "x1",
                "y1",
                "x2",
                "y2",
            ],
        )
        writer.writeheader()
        for frame_idx in range(2):
            writer.writerow(
                {
                    "frame_idx": frame_idx,
                    "time_s": frame_idx,
                    "raw_class": "focus",
                    "confidence": 0.9,
                    "x1": 10,
                    "y1": 10,
                    "x2": 30,
                    "y2": 50,
                }
            )

    identity = tmp_path / "sample_identity.csv"
    with identity.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=["ghe", "nguoi", "diem", "ket_luan"],
        )
        writer.writeheader()
        writer.writerow(
            {"ghe": "G1", "nguoi": "S01", "diem": 0.9, "ket_luan": "nhan dien"}
        )
    return observations


def test_synthetic_replay_updates_database_snapshot_and_websocket(migrated_root):
    observations = write_observation_files(migrated_root)
    packets = list(replay.build_packets(observations))
    assert len(packets) == 2
    assert packets[0]["observations"] == [
        {
            "seat": "G1",
            "person_id": "S01",
            "id_conf": 0.9,
            "behavior": "focus",
            "conf": 0.9,
            "seconds": 1.0,
        }
    ]

    app = create_app(make_settings(migrated_root))
    with TestClient(app) as client:
        session_id = client.post("/api/sessions", json={"name": "Synthetic"}).json()[
            "session_id"
        ]
        with client.websocket_connect("/ws") as websocket:
            websocket.receive_json()
            for packet in packets:
                response = client.post(
                    f"/api/sessions/{session_id}/packets",
                    json=packet,
                )
                assert response.status_code == 200
                latest = websocket.receive_json()
                assert latest["session"]["duration"] == packet["t"] + packet["length"]

        summary = client.get(f"/api/sessions/{session_id}").json()
        assert summary["students"][0]["person_id"] == "S01"
        assert summary["students"][0]["focus_s"] == 2


def test_send_packet_confirms_ambiguous_success_without_resending(monkeypatch):
    calls = []

    def post(url, packet):
        calls.append((url, packet))
        raise urllib.error.URLError("connection closed after request")

    monkeypatch.setattr(replay, "post", post)
    monkeypatch.setattr(replay, "read_session", lambda *_: (1.0, "running"))
    monkeypatch.setattr(replay.time, "sleep", lambda *_: None)

    replay.send_packet(
        "http://backend",
        7,
        {"t": 0, "length": 1, "observations": []},
    )

    assert len(calls) == 1


def test_send_packet_retries_when_backend_did_not_commit(monkeypatch):
    calls = []
    durations = iter((0.0,))

    def post(url, packet):
        calls.append(packet)
        if len(calls) == 1:
            raise urllib.error.URLError("backend unavailable")

    monkeypatch.setattr(replay, "post", post)
    monkeypatch.setattr(
        replay,
        "read_session",
        lambda *_: (next(durations), "running"),
    )
    monkeypatch.setattr(replay.time, "sleep", lambda *_: None)

    replay.send_packet(
        "http://backend",
        7,
        {"t": 0, "length": 1, "observations": []},
    )

    assert len(calls) == 2


def test_checkpoint_rejects_changed_input_files(tmp_path):
    observations = write_observation_files(tmp_path)
    checkpoint_path = tmp_path / "replay.json"
    fingerprint = replay.input_hash(observations)
    replay.write_checkpoint(checkpoint_path, observations, 7, "running", fingerprint)

    assert replay.read_checkpoint(checkpoint_path, observations, fingerprint)["session_id"] == 7

    identity = tmp_path / "sample_identity.csv"
    identity.write_text("ghe,nguoi,diem,ket_luan\nG1,S02,0.9,nhan dien\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid replay checkpoint"):
        replay.read_checkpoint(checkpoint_path, observations, replay.input_hash(observations))


def test_broadcast_discards_an_older_full_snapshot():
    class FakeSocket:
        def __init__(self):
            self.messages = []

        async def send_json(self, data):
            self.messages.append(data)

    async def run():
        socket = FakeSocket()
        app = SimpleNamespace(
            state=SimpleNamespace(
                broadcast_lock=asyncio.Lock(),
                broadcast_version=(2, 1.0, 0),
                clients={socket},
            )
        )
        await broadcast(
            app,
            {"session": {"id": 1, "duration": 8, "status": "running"}},
        )
        return socket

    socket = asyncio.run(run())
    assert socket.messages == []
