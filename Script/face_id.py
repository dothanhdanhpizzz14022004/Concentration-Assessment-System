"""Gan danh tinh cho tung ghe bang khuon mat (InsightFace buffalo_l, chay tren may).

Chay tu thu muc Master, sau seat_tracks.py:
  python Script\\face_id.py --obs inference_out\\ClassData_observations.csv --video Data\\ClassData.mp4
Chi luu vector dac trung (face_db\\gallery.npz), khong luu anh khuon mat.
"""
import argparse
import csv
from pathlib import Path
from statistics import median

import cv2
import numpy as np
from insightface.app import FaceAnalysis

from seat_tracks import center, dist, find_seats, load

ROOT = Path(__file__).resolve().parent.parent


def make_app(det_size):
    app = FaceAnalysis(name="buffalo_l", allowed_modules=["detection", "recognition"],
                       providers=["CPUExecutionProvider"])
    app.prepare(ctx_id=-1, det_size=(det_size, det_size))
    return app


def build_gallery(folder):
    videos = sorted(folder.glob("*.mp4"))
    if not videos:
        raise SystemExit(f"Khong co video .mp4 trong {folder}")
    app = make_app(640)
    names, sources, vectors = [], [], []
    crop_dir = ROOT / "face_db" / "crops"
    crop_dir.mkdir(parents=True, exist_ok=True)
    for n, video in enumerate(videos, 1):
        cap = cv2.VideoCapture(str(video))
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        step, i, found = max(1, round(fps / 5)), 0, []
        while cap.grab():
            if i % step == 0:
                ok, frame = cap.retrieve()
                if ok:
                    scale = min(1.0, 1280 / max(frame.shape[:2]))
                    frame = cv2.resize(frame, None, fx=scale, fy=scale)
                    faces = app.get(frame)
                    if faces:             # mat lon nhat: bo nguoi o phia sau
                        f = max(faces, key=lambda face: (face.bbox[2] - face.bbox[0]) * (face.bbox[3] - face.bbox[1]))
                        x1, y1, x2, y2 = (max(0, int(v)) for v in f.bbox)
                        x2, y2 = min(frame.shape[1], x2), min(frame.shape[0], y2)
                        crop = frame[y1:y2, x1:x2]
                        if crop.size:
                            found.append((f.normed_embedding, (x2 - x1) * (y2 - y1), crop.copy()))
            i += 1
        cap.release()
        if not found:
            raise SystemExit(f"Khong thay mat nao trong {video.name}")
        v = np.mean([item[0] for item in found], axis=0)
        names.append(f"S{n:02d}")
        sources.append(video.stem)
        vectors.append(v / np.linalg.norm(v))
        crop = max(found, key=lambda item: item[1])[2]
        cv2.imwrite(str(crop_dir / f"S{n:02d}.jpg"), crop)
        print(f"  S{n:02d} = {video.stem}: {len(found)} mat")
    return names, sources, np.array(vectors)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--obs")
    ap.add_argument("--video")
    ap.add_argument("--crops-only", action="store_true", help="chi tao anh crop khuon mat tu cac video dang ky")
    ap.add_argument("--every", type=float, default=5.0, help="lay mot khung moi N giay")
    ap.add_argument("--threshold", type=float, default=0.40)
    ap.add_argument("--margin", type=float, default=0.05)
    args = ap.parse_args()

    print("Dang ky khuon mat:")
    names, sources, gallery = build_gallery(ROOT / "Data" / "scan")
    (ROOT / "face_db").mkdir(exist_ok=True)
    np.savez(ROOT / "face_db" / "gallery.npz", names=names, sources=sources, vectors=gallery)
    if args.crops_only:
        print("Da tao anh crop khuon mat.")
        return
    if not args.obs or not args.video:
        raise SystemExit("--obs va --video bat buoc khi khong dung --crops-only")
    cross = gallery @ gallery.T - 2 * np.eye(len(names))
    print(f"Do giong lon nhat giua hai nguoi khac nhau trong thu vien: {cross.max():.2f}\n")

    frames = load(args.obs)
    radius = 0.5 * median(r["box"][2] - r["box"][0] for rows in frames.values() for r in rows)
    seats = find_seats(frames, radius, 0.2)
    wanted, last = [], -1e9
    for idx in sorted(frames):
        if frames[idx] and frames[idx][0]["t"] - last >= args.every:
            wanted.append(idx)
            last = frames[idx][0]["t"]

    app = make_app(1920)
    scores = [[] for _ in seats]          # moi phan tu: vector do giong voi 7 nguoi
    widths = [[] for _ in seats]
    cap = cv2.VideoCapture(args.video)
    idx, done, todo = 0, 0, set(wanted)
    while todo and cap.grab():
        if idx in todo:
            todo.remove(idx)
            ok, frame = cap.retrieve()
            if ok:
                boxes = {}
                for r in frames[idx]:
                    if r["cls"] == "standing":
                        continue
                    d, j = min((dist(center(r["box"]), s), j) for j, s in enumerate(seats))
                    if d < radius and (j not in boxes or d < boxes[j][0]):
                        boxes[j] = (d, r["box"])
                faces = app.get(frame)
                pairs = []
                for i, f in enumerate(faces):
                    fx, fy = center(f.bbox)
                    for j, (_, b) in boxes.items():
                        bw, bh = b[2] - b[0], b[3] - b[1]
                        if b[0] <= fx <= b[2] and b[1] <= fy <= b[1] + 0.5 * bh:
                            off = abs(fx - (b[0] + b[2]) / 2) / bw + abs(fy - (b[1] + 0.2 * bh)) / bh
                            pairs.append((off, i, j))
                used_f, used_s = set(), set()
                for _, i, j in sorted(pairs):
                    if i not in used_f and j not in used_s:
                        used_f.add(i)
                        used_s.add(j)
                        scores[j].append(gallery @ faces[i].normed_embedding)
                        widths[j].append(float(faces[i].bbox[2] - faces[i].bbox[0]))
            done += 1
            if done % 20 == 0:
                print(f"  da xu ly {done}/{len(wanted)} khung")
        idx += 1
    cap.release()

    table = np.array([np.median(s, axis=0) if s else np.full(len(names), -1.0) for s in scores])
    assigned, taken = {}, set()
    for value, j, k in sorted(((table[j, k], j, k) for j in range(len(seats))
                               for k in range(len(names))), reverse=True):
        if j not in assigned and k not in taken and scores[j]:
            assigned[j] = k
            taken.add(k)

    header = ["ghe", "so_mat", "rong_px", "nguoi", "video_quet", "diem", "diem_thu_hai", "ket_luan"]
    rows = []
    for j in range(len(seats)):
        if j not in assigned:
            rows.append([f"G{j + 1}", 0, "", "", "", "", "", "unknown"])
            continue
        k = assigned[j]
        best = float(table[j, k])
        second = float(np.delete(table[j], k).max())
        sure = best >= args.threshold and best - second >= args.margin and len(scores[j]) >= 5
        rows.append([f"G{j + 1}", len(scores[j]), round(median(widths[j])), names[k], sources[k],
                     f"{best:.2f}", f"{second:.2f}", "nhan dien" if sure else "unknown"])
    print("\n" + " ".join(f"{h:>12s}" for h in header))
    for row in rows:
        print(" ".join(f"{str(v):>12s}" for v in row))
    out = Path(args.obs).with_name(Path(args.obs).stem.replace("_observations", "") + "_identity.csv")
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print("Da ghi", out)


if __name__ == "__main__":
    main()