import csv

from fastapi.testclient import TestClient

from Backend.app.core.config import Settings
from Backend.app.main import create_app


def make_settings(tmp_path):
    csv_path = tmp_path / "students.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["person_id", "name"])
        writer.writerow(["S01", "Test Student"])
    return Settings(
        root_dir=tmp_path,
        database_path=tmp_path / "focus.db",
        face_crop_dir=tmp_path / "face_db" / "crops",
        video_dir=tmp_path / "inference_out",
        gallery_path=tmp_path / "face_db" / "gallery.npz",
        students_csv=csv_path,
    )


def test_existing_session_packet_and_dashboard_contract(migrated_root):
    tmp_path = migrated_root
    (tmp_path / "Frontend").mkdir()
    (tmp_path / "Frontend" / "dashboard.html").write_text("dashboard", encoding="utf-8")
    app = create_app(make_settings(tmp_path))

    with TestClient(app) as client:
        assert client.get("/").text == "dashboard"
        assert client.get("/api/students").json() == {
            "students": [
                {
                    "person_id": "S01",
                    "name": "Test Student",
                    "face_url": "/api/students/S01/face",
                }
            ]
        }

        created = client.post("/api/sessions", json={"name": "Test"})
        assert created.status_code == 200
        session_id = created.json()["session_id"]

        accepted = client.post(
            f"/api/sessions/{session_id}/packets",
            json={
                "t": 0,
                "length": 1,
                "observations": [
                    {
                        "seat": "G1",
                        "person_id": "S01",
                        "id_conf": 0.9,
                        "behavior": "head_down",
                        "conf": 0.9,
                        "seconds": 1,
                    }
                ],
            },
        )
        assert accepted.status_code == 200
        assert accepted.json() == {"accepted": 1, "rejected": 0}
        summary = client.get(f"/api/sessions/{session_id}").json()
        assert summary["students"][0]["focus_pct"] == 100
        assert summary["students"][0]["head_down_s"] == 0

        rejected = client.post(
            f"/api/sessions/{session_id}/packets",
            json={
                "t": 1,
                "length": 1,
                "observations": [
                    {
                        "seat": "G1",
                        "person_id": "S01",
                        "behavior": "focus",
                        "conf": 0.9,
                        "seconds": 1,
                    },
                    {
                        "seat": "G2",
                        "person_id": "S01",
                        "behavior": "not-a-behavior",
                        "conf": 0.9,
                        "seconds": 1,
                    },
                ],
            },
        )
        assert rejected.status_code == 422
        assert client.get(f"/api/sessions/{session_id}").json()["session"]["duration"] == 1


def test_websocket_starts_with_latest_snapshot(migrated_root):
    tmp_path = migrated_root
    app = create_app(make_settings(tmp_path))
    with TestClient(app) as client:
        session_id = client.post("/api/sessions", json={"name": "Test"}).json()["session_id"]
        with client.websocket_connect("/ws") as websocket:
            snapshot = websocket.receive_json()
        assert snapshot["session"]["id"] == session_id


def test_websocket_receives_packet_snapshot_updates(migrated_root):
    app = create_app(make_settings(migrated_root))
    with TestClient(app) as client:
        session_id = client.post("/api/sessions", json={"name": "Test"}).json()["session_id"]
        with client.websocket_connect("/ws") as websocket:
            with client.websocket_connect("/ws") as second_websocket:
                initial = websocket.receive_json()
                second_initial = second_websocket.receive_json()
                assert initial["session"]["duration"] == 0
                assert second_initial["session"]["id"] == session_id

                response = client.post(
                    f"/api/sessions/{session_id}/packets",
                    json={
                        "t": 0,
                        "length": 1,
                        "observations": [
                            {
                                "seat": "G1",
                                "person_id": "S01",
                                "behavior": "focus",
                                "conf": 0.9,
                                "seconds": 1,
                            }
                        ],
                    },
                )
                assert response.status_code == 200
                updated = websocket.receive_json()
                second_updated = second_websocket.receive_json()
                assert updated["session"]["duration"] == 1
                assert second_updated["students"][0]["focus_s"] == 1

                next_session_id = client.post(
                    "/api/sessions",
                    json={"name": "Next"},
                ).json()["session_id"]
                switched = websocket.receive_json()
                second_switched = second_websocket.receive_json()
                assert switched["session"]["id"] == next_session_id
                assert second_switched["session"]["status"] == "running"


def test_duplicate_observations_for_same_track_are_rejected(migrated_root):
    app = create_app(make_settings(migrated_root))
    with TestClient(app) as client:
        session_id = client.post("/api/sessions", json={"name": "Test"}).json()["session_id"]
        response = client.post(
            f"/api/sessions/{session_id}/packets",
            json={
                "t": 0,
                "length": 1,
                "observations": [
                    {
                        "seat": "G1",
                        "person_id": None,
                        "behavior": "focus",
                        "conf": 0.9,
                        "seconds": 1,
                    },
                    {
                        "seat": "G1",
                        "person_id": None,
                        "behavior": "phone",
                        "conf": 0.9,
                        "seconds": 1,
                    },
                ],
            },
        )

        assert response.status_code == 422
        snapshot = client.get(f"/api/sessions/{session_id}").json()
        assert snapshot["session"]["duration"] == 0
        assert snapshot["students"] == []


def test_invalid_session_name_and_identity_confidence_are_rejected(migrated_root):
    app = create_app(make_settings(migrated_root))
    with TestClient(app) as client:
        assert client.post("/api/sessions", json={"name": "  "}).status_code == 422
        session_id = client.post("/api/sessions", json={"name": "Test"}).json()["session_id"]
        response = client.post(
            f"/api/sessions/{session_id}/packets",
            json={
                "t": 0,
                "length": 1,
                "observations": [
                    {
                        "seat": "G1",
                        "person_id": "S01",
                        "id_conf": 1.1,
                        "behavior": "focus",
                        "conf": 0.9,
                        "seconds": 1,
                    }
                ],
            },
        )
        assert response.status_code == 422


def test_legacy_api_routes_remain_registered(migrated_root):
    tmp_path = migrated_root
    app = create_app(make_settings(tmp_path))
    rest_routes = {
        (method, route.path)
        for route in app.routes
        for method in getattr(route, "methods", set())
    }
    expected_routes = {
        ("GET", "/"),
        ("GET", "/api/students"),
        ("POST", "/api/students"),
        ("POST", "/api/attendance/door"),
        ("GET", "/api/sessions/{sid}/attendance"),
        ("POST", "/api/sessions"),
        ("POST", "/api/sessions/{sid}/packets"),
        ("POST", "/api/sessions/{sid}/end"),
        ("GET", "/api/sessions/{sid}"),
        ("GET", "/api/sessions/{sid}/students/{key}"),
        ("GET", "/api/sessions/{sid}/video"),
        ("GET", "/api/students/{person_id}/face"),
    }
    assert expected_routes <= rest_routes
    assert any(route.path == "/ws" for route in app.routes)


def test_built_frontend_is_served_with_legacy_dashboard_fallback(migrated_root):
    frontend = migrated_root / "Frontend"
    frontend.mkdir()
    (frontend / "dashboard.html").write_text("legacy dashboard", encoding="utf-8")
    assets = frontend / "dist" / "assets"
    assets.mkdir(parents=True)
    (frontend / "dist" / "index.html").write_text(
        '<script src="/assets/app.js"></script>',
        encoding="utf-8",
    )
    (assets / "app.js").write_text("built frontend", encoding="utf-8")

    app = create_app(make_settings(migrated_root))
    with TestClient(app) as client:
        assert client.get("/").text == '<script src="/assets/app.js"></script>'
        assert client.get("/assets/app.js").text == "built frontend"

    (frontend / "dist" / "index.html").unlink()
    (assets / "app.js").unlink()
    assets.rmdir()
    (frontend / "dist").rmdir()
    app = create_app(make_settings(migrated_root))
    with TestClient(app) as client:
        assert client.get("/").text == "legacy dashboard"
