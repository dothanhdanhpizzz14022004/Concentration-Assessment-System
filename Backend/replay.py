"""Phat lai ket qua nhan dien vao backend, moi giay video la mot goi.

Chay tu thu muc Master (server.py dang chay o cua so khac):
  python Script\\replay.py --obs inference_out\\ClassData_observations.csv --speed 10
"""
import argparse
import csv
import json
import time
import urllib.request
from collections import Counter
from pathlib import Path
from statistics import median

import sys; sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "Script"))
from seat_tracks import center, dist, find_seats, load


def post(url, body):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.load(r)


def build_packets(obs_path):
    frames = load(obs_path)
    times = sorted(rows[0]["t"] for rows in frames.values() if rows)
    dt = median(b - a for a, b in zip(times, times[1:]))
    radius = 0.5 * median(r["box"][2] - r["box"][0] for rows in frames.values() for r in rows)
    seats = find_seats(frames, radius, 0.2)

    identity = {}
    path = Path(obs_path).with_name(Path(obs_path).stem.replace("_observations", "") + "_identity.csv")
    with open(path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["ket_luan"] == "nhan dien":
                identity[r["ghe"]] = (r["nguoi"], float(r["diem"]))

    seconds = {}                                  # giay -> ghe -> [(hanh vi, conf)]
    for idx in sorted(frames):
        pairs = sorted((dist(center(r["box"]), s), i, j) for i, r in enumerate(frames[idx])
                       if r["cls"] != "standing" for j, s in enumerate(seats))
        used_rows, used_seats = set(), set()
        for d, i, j in pairs:
            if d < radius and i not in used_rows and j not in used_seats:
                used_rows.add(i)
                used_seats.add(j)
                r = frames[idx][i]
                seconds.setdefault(int(r["t"]), {}).setdefault(j, []).append((r["cls"], r["conf"]))

    for t in range(int(times[-1]) + 1):
        observations = []
        for j, items in sorted(seconds.get(t, {}).items()):
            behavior = Counter(c for c, _ in items).most_common(1)[0][0]
            person, score = identity.get(f"G{j + 1}", (None, None))
            observations.append({
                "seat": f"G{j + 1}", "person_id": person, "id_conf": score, "behavior": behavior,
                "conf": round(sum(c for k, c in items if k == behavior) / sum(k == behavior for k, _ in items), 3),
                "seconds": round(min(1.0, len(items) * dt), 2)})
        yield {"t": t, "length": 1.0, "observations": observations}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--obs", required=True)
    ap.add_argument("--speed", type=float, default=10, help="nhanh gap may lan thoi gian that (0 = nhanh nhat)")
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--name", default="ClassData")
    args = ap.parse_args()

    source = Path(args.obs)
    video_name = source.with_name(source.stem.replace("_observations", "") + "_tracking.mp4").name
    sid = post(f"{args.url}/api/sessions", {"name": args.name, "video_name": video_name})["session_id"]
    print("Session", sid)
    for n, packet in enumerate(build_packets(args.obs), 1):
        post(f"{args.url}/api/sessions/{sid}/packets", packet)
        if n % 60 == 0:
            print(f"  da gui {n} giay")
        if args.speed > 0:
            time.sleep(1 / args.speed)
    post(f"{args.url}/api/sessions/{sid}/end", {})
    print("Xong.")


if __name__ == "__main__":
    main()
