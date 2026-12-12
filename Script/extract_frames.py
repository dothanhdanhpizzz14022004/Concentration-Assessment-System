"""Trich khung deu theo thoi gian tu Data\\<video> vao Frames\\<ten video>\\.

Vi du:
  python Script\\extract_frames.py --videos data1.mp4 --every 3 --dry-run
  python Script\\extract_frames.py --videos data1.mp4 --every 3
"""
import argparse
import csv
import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parent.parent  # thu muc Master


def process(name, every, dry_run):
    video = ROOT / "Data" / name
    if not video.is_file():
        sys.exit(f"LOI: khong tim thay {video}")

    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if not cap.isOpened() or fps <= 0:
        sys.exit(f"LOI: khong mo duoc video {video}")

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    duration = total / fps
    step = max(1, round(every * fps))
    print(f"{name}: {width}x{height}, {fps:.2f} fps, {duration:.1f} giay "
          f"({duration / 60:.1f} phut), du kien ~{len(range(0, total, step))} khung")
    if dry_run:
        cap.release()
        return

    out_dir = ROOT / "Frames" / video.stem
    if out_dir.exists() and any(out_dir.glob("*.jpg")):
        sys.exit(f"LOI: {out_dir} da co anh. Doi ten hoac xoa thu muc do roi chay lai.")
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    index = 0
    while cap.grab():
        if index % step == 0:
            ok, frame = cap.retrieve()
            if ok:
                t = index / fps
                file_name = f"{video.stem}_{len(rows) + 1:04d}.jpg"
                if not cv2.imwrite(str(out_dir / file_name), frame,
                                   [cv2.IMWRITE_JPEG_QUALITY, 95]):
                    sys.exit(f"LOI: khong ghi duoc {out_dir / file_name}")
                rows.append([file_name, name, index, f"{t:.2f}"])
        index += 1
    cap.release()

    with open(out_dir / "frames_index.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["file", "video", "frame_no", "time_sec"])
        writer.writerows(rows)
    print(f"Da luu {len(rows)} khung vao {out_dir}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--videos", nargs="+", required=True, help="ten file trong Data")
    parser.add_argument("--every", type=float, default=3.0, help="so giay giua hai khung")
    parser.add_argument("--dry-run", action="store_true", help="chi in thong tin, khong ghi")
    args = parser.parse_args()
    if args.every <= 0:
        sys.exit("LOI: --every phai lon hon 0")
    for name in args.videos:
        process(name, args.every, args.dry_run)


if __name__ == "__main__":
    main()