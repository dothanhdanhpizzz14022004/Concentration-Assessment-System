"""Replay video observations through the existing session API.

Run from the repository root while the backend is available:
  python Backend\\replay.py --obs inference_out\\ClassData_observations.csv --speed 10
Resume an interrupted replay with the same input and --resume.
"""
import argparse
import csv
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "Script"))
from seat_tracks import center, dist, find_seats, load


def post(url, body):
    request = urllib.request.Request(
        url,
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)


def get(url):
    with urllib.request.urlopen(url, timeout=10) as response:
        return json.load(response)


def build_packets(obs_path):
    frames = load(obs_path)
    times = sorted(rows[0]["t"] for rows in frames.values() if rows)
    if len(times) < 2:
        raise ValueError("Observation CSV must contain at least two sampled frames.")

    dt = median(b - a for a, b in zip(times, times[1:]))
    radius = 0.5 * median(
        row["box"][2] - row["box"][0]
        for rows in frames.values()
        for row in rows
    )
    seats = find_seats(frames, radius, 0.2)

    identity = {}
    path = Path(obs_path).with_name(
        Path(obs_path).stem.replace("_observations", "") + "_identity.csv"
    )
    with open(path, newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            if row["ket_luan"] == "nhan dien":
                identity[row["ghe"]] = (row["nguoi"], float(row["diem"]))

    seconds = {}
    for frame_index in sorted(frames):
        pairs = sorted(
            (dist(center(row["box"]), seat), row_index, seat_index)
            for row_index, row in enumerate(frames[frame_index])
            if row["cls"] != "standing"
            for seat_index, seat in enumerate(seats)
        )
        used_rows, used_seats = set(), set()
        for distance, row_index, seat_index in pairs:
            if distance < radius and row_index not in used_rows and seat_index not in used_seats:
                used_rows.add(row_index)
                used_seats.add(seat_index)
                row = frames[frame_index][row_index]
                seconds.setdefault(int(row["t"]), {}).setdefault(seat_index, []).append(
                    (row["cls"], row["conf"])
                )

    for second in range(int(times[-1]) + 1):
        observations = []
        for seat_index, items in sorted(seconds.get(second, {}).items()):
            behavior = Counter(kind for kind, _ in items).most_common(1)[0][0]
            person, score = identity.get(f"G{seat_index + 1}", (None, None))
            confidence_values = [confidence for kind, confidence in items if kind == behavior]
            observations.append(
                {
                    "seat": f"G{seat_index + 1}",
                    "person_id": person,
                    "id_conf": score,
                    "behavior": behavior,
                    "conf": round(sum(confidence_values) / len(confidence_values), 3),
                    "seconds": round(min(1.0, len(items) * dt), 2),
                }
            )
        yield {"t": second, "length": 1.0, "observations": observations}


def read_session(url, session_id):
    result = get(f"{url}/api/sessions/{session_id}")
    session = result.get("session")
    if not isinstance(session, dict):
        raise ValueError("Backend returned an invalid session snapshot.")
    duration = session.get("duration")
    status = session.get("status")
    if (
        isinstance(duration, bool)
        or not isinstance(duration, (int, float))
        or status not in ("running", "ended")
    ):
        raise ValueError("Backend returned invalid session state.")
    return float(duration), status


def send_packet(url, session_id, packet, attempts=3):
    packet_url = f"{url}/api/sessions/{session_id}/packets"
    packet_end = packet["t"] + packet["length"]
    last_error = None

    for attempt in range(attempts):
        try:
            post(packet_url, packet)
            return
        except urllib.error.HTTPError as error:
            if error.code not in (408, 409, 425, 429) and error.code < 500:
                raise
            last_error = error
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            last_error = error

        try:
            duration, status = read_session(url, session_id)
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            last_error = error
        else:
            if status != "running":
                raise RuntimeError("Session ended before this packet was confirmed.")
            if duration >= packet_end - 1e-6:
                return
            if abs(duration - packet["t"]) > 1e-6:
                raise RuntimeError(
                    f"Cannot safely resume packet at t={packet['t']}; "
                    f"backend duration is {duration}."
                ) from last_error
            if isinstance(last_error, urllib.error.HTTPError) and last_error.code == 409:
                raise RuntimeError(
                    f"Backend rejected packet at t={packet['t']} with HTTP 409."
                ) from last_error

        if attempt + 1 < attempts:
            time.sleep(min(0.5 * 2**attempt, 4))

    raise RuntimeError(
        f"Could not confirm packet at t={packet['t']}; "
        "the replay checkpoint was preserved. Retry later with --resume."
    ) from last_error


def write_checkpoint(path, source, session_id, status, fingerprint):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(path.name + ".tmp")
    temporary_path.write_text(
        json.dumps(
            {
                "source": str(source.resolve()),
                "session_id": session_id,
                "status": status,
                "input_hash": fingerprint,
            }
        ),
        encoding="utf-8",
    )
    temporary_path.replace(path)


def input_hash(source):
    identity_path = Path(source).with_name(
        Path(source).stem.replace("_observations", "") + "_identity.csv"
    )
    digest = hashlib.sha256()
    for path in (Path(source), identity_path):
        digest.update(path.name.encode("utf-8"))
        with path.open("rb") as file:
            for block in iter(lambda: file.read(1024 * 1024), b""):
                digest.update(block)
    return digest.hexdigest()


def read_checkpoint(path, source, fingerprint):
    checkpoint = json.loads(path.read_text(encoding="utf-8"))
    if (
        not isinstance(checkpoint, dict)
        or checkpoint.get("source") != str(source.resolve())
        or type(checkpoint.get("session_id")) is not int
        or checkpoint.get("status") not in ("running", "ended")
        or checkpoint.get("input_hash") != fingerprint
    ):
        raise ValueError(f"Invalid replay checkpoint: {path}")
    return checkpoint


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--obs", required=True)
    parser.add_argument(
        "--speed",
        type=float,
        default=10,
        help="replay speed multiplier (0 = maximum speed)",
    )
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--name", default="ClassData")
    parser.add_argument("--checkpoint")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    source = Path(args.obs)
    fingerprint = input_hash(source)
    checkpoint_path = (
        Path(args.checkpoint)
        if args.checkpoint
        else source.with_name(source.stem + "_replay.json")
    )
    if args.resume:
        if not checkpoint_path.is_file():
            raise SystemExit(f"Replay checkpoint not found: {checkpoint_path}")
        checkpoint = read_checkpoint(checkpoint_path, source, fingerprint)
        session_id = checkpoint["session_id"]
        duration, status = read_session(args.url, session_id)
        if checkpoint["status"] == "ended" and status != "ended":
            raise RuntimeError("Checkpoint says ended but backend session is running.")
    else:
        if checkpoint_path.exists():
            raise SystemExit(
                f"Checkpoint already exists: {checkpoint_path}. "
                "Use --resume or choose another --checkpoint."
            )
        video_name = source.with_name(
            source.stem.replace("_observations", "") + "_tracking.mp4"
        ).name
        created = post(
            f"{args.url}/api/sessions",
            {"name": args.name, "video_name": video_name},
        )
        session_id = created.get("session_id")
        if type(session_id) is not int:
            raise ValueError("Backend did not return a valid session_id.")
        duration, status = 0.0, "running"
        write_checkpoint(checkpoint_path, source, session_id, "running", fingerprint)

    if status == "ended":
        for packet in build_packets(source):
            if packet["t"] + packet["length"] > duration + 1e-6:
                raise RuntimeError("Session ended before all replay packets were stored.")
        write_checkpoint(checkpoint_path, source, session_id, "ended", fingerprint)
        print(f"Session {session_id} already contains the complete replay.")
        return

    print("Session", session_id)
    for number, packet in enumerate(build_packets(source), 1):
        packet_end = packet["t"] + packet["length"]
        if packet_end <= duration + 1e-6:
            continue
        if abs(packet["t"] - duration) > 1e-6:
            raise RuntimeError(
                f"Cannot resume at t={packet['t']}; backend duration is {duration}."
            )

        send_packet(args.url, session_id, packet)
        duration = packet_end
        write_checkpoint(checkpoint_path, source, session_id, "running", fingerprint)
        if number % 60 == 0:
            print(f"  sent {number} seconds")
        if args.speed > 0:
            time.sleep(1 / args.speed)

    post(f"{args.url}/api/sessions/{session_id}/end", {})
    write_checkpoint(checkpoint_path, source, session_id, "ended", fingerprint)
    print("Replay complete.")


if __name__ == "__main__":
    main()
