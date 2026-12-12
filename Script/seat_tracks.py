"""Gan quan sat theo VI TRI GHE (camera co dinh, nguoi ngoi yen), thay cho track_id bi dut.

Chay tu thu muc Master, sau run_video_tracking.py:
  python Script\\seat_tracks.py --obs inference_out\\ClassData_observations.csv --video Data\\ClassData.mp4
Khong chay lai model. Nguoi dang di lai hoac dung khong duoc gan ghe.
"""
import argparse
import csv
from collections import Counter
from pathlib import Path
from statistics import median

NAMES = ["focus", "head_down", "phone", "look_away", "standing"]


def iou(a, b):
    w = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = w * h
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0


def center(box):
    return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2


def dist(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def load(path):
    frames = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            frames.setdefault(int(r["frame_idx"]), []).append({
                "t": float(r["time_s"]), "cls": r["raw_class"], "conf": float(r["confidence"]),
                "box": [float(r[k]) for k in ("x1", "y1", "x2", "y2")]})
    for idx, rows in frames.items():          # gop hai box trung nhau cua cung mot nguoi
        kept = []
        for r in sorted(rows, key=lambda r: -r["conf"]):
            if all(iou(r["box"], k["box"]) <= 0.7 for k in kept):
                kept.append(r)
        frames[idx] = kept
    return frames


def find_seats(frames, radius, min_share):
    clusters = []                             # [x, y, so lan]
    for idx in sorted(frames):
        for r in frames[idx]:
            if r["cls"] == "standing":
                continue
            p = center(r["box"])
            for c in clusters:
                if dist(p, c) < radius:
                    c[2] += 1
                    c[0] += (p[0] - c[0]) / c[2]
                    c[1] += (p[1] - c[1]) / c[2]
                    break
            else:
                clusters.append([p[0], p[1], 1])
    return sorted([c for c in clusters if c[2] >= min_share * len(frames)], key=lambda c: c[0])


def head_down_rule(obs, dt, need, gap):
    """head_down chi giu lai neu lien tuc >= need giay; neu khong tinh la focus."""
    runs = []
    for i, (t, cls) in enumerate(obs):
        if cls != "head_down":
            continue
        if runs and t - obs[runs[-1][-1]][0] <= gap:
            runs[-1].append(i)
        else:
            runs.append([i])
    out = list(obs)
    for run in runs:
        if obs[run[-1]][0] - obs[run[0]][0] + dt < need:
            for i in run:
                out[i] = (obs[i][0], "focus")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--obs", required=True)
    ap.add_argument("--video", help="de ve anh so do ghe")
    ap.add_argument("--min-share", type=float, default=0.2, help="ghe phai co nguoi it nhat ti le khung nay")
    args = ap.parse_args()

    frames = load(args.obs)
    times = sorted(rows[0]["t"] for rows in frames.values() if rows)
    dt = median(b - a for a, b in zip(times, times[1:]))
    duration = times[-1] - times[0] + dt
    widths = [r["box"][2] - r["box"][0] for rows in frames.values() for r in rows]
    radius = 0.5 * median(widths)
    seats = find_seats(frames, radius, args.min_share)
    print(f"Thoi luong {duration:.0f} giay, buoc {dt:.2f} giay, tim thay {len(seats)} ghe")

    per_seat = [[] for _ in seats]
    total = used = 0
    for idx in sorted(frames):
        rows = frames[idx]
        total += len(rows)
        pairs = sorted((dist(center(r["box"]), s), i, j) for i, r in enumerate(rows)
                       if r["cls"] != "standing" for j, s in enumerate(seats))
        taken_rows, taken_seats = set(), set()
        for d, i, j in pairs:
            if d < radius and i not in taken_rows and j not in taken_seats:
                taken_rows.add(i)
                taken_seats.add(j)
                per_seat[j].append((rows[i]["t"], rows[i]["cls"]))
                used += 1
    print(f"Gan duoc ghe: {used}/{total} box ({100 * used / total:.0f}%)\n")

    base = Path(args.obs).with_name(Path(args.obs).stem.replace("_observations", ""))
    summary, segments = [], []
    for j, obs in enumerate(per_seat):
        seat = f"G{j + 1}"
        obs = head_down_rule(obs, dt, 2.0, max(0.6, 1.5 * dt))
        seconds = Counter()
        for t, cls in obs:
            seconds[cls] += dt
            if segments and segments[-1][0] == seat and segments[-1][3] == cls and t - segments[-1][2] <= 0.6:
                segments[-1][2] = t + dt
            else:
                segments.append([seat, t, t + dt, cls])
        seen = sum(seconds.values())
        summary.append([seat, round(seen)] + [round(seconds[n]) for n in NAMES[:4]]
                       + [round(100 * seconds["focus"] / seen, 1) if seen else ""])

    header = ["ghe", "giay_thay"] + NAMES[:4] + ["focus_%"]
    print(" ".join(f"{h:>10s}" for h in header))
    for row in summary:
        print(" ".join(f"{str(v):>10s}" for v in row))
    for suffix, head, data in (("_seats_summary.csv", header, summary),
                               ("_seats_segments.csv", ["ghe", "start_s", "end_s", "behavior"],
                                [[s, round(a, 2), round(b, 2), c] for s, a, b, c in segments])):
        with open(f"{base}{suffix}", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(head)
            w.writerows(data)
        print("Da ghi", f"{base}{suffix}")

    if args.video:
        import cv2
        cap = cv2.VideoCapture(args.video)
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) // 2)
        ok, frame = cap.read()
        if not ok:
            raise SystemExit("Khong doc duoc video de ve so do ghe")
        for j, s in enumerate(seats):
            p = (int(s[0]), int(s[1]))
            cv2.circle(frame, p, 30, (0, 255, 255), -1)
            cv2.putText(frame, f"G{j + 1}", (p[0] - 22, p[1] + 9), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 2)
        cv2.imwrite(f"{base}_seats.jpg", frame)
        print("So do ghe:", f"{base}_seats.jpg")


if __name__ == "__main__":
    main()