"""Chia khung data1 thanh train/val/test theo khoi thoi gian, co khoang dem.

Chay tu thu muc Master:  python Script\\split_frames.py
"""
import csv
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Frames" / "data1"
OUT = ROOT / "Frames" / "data1_split"

# So khung (tinh ca hai dau). Khong sua sau khi da xem ket qua model tren val/test.
TEST = [(17, 26), (95, 114), (205, 214)]
VAL = [(60, 74), (145, 159), (185, 192)]
GAP = 3  # so khung bo o moi ben khoi val/test (3 khung = 9 giay)


def inside(n, blocks, pad=0):
    return any(a - pad <= n <= b + pad for a, b in blocks)


def split_of(n):
    if inside(n, TEST):
        return "test"
    if inside(n, VAL):
        return "val"
    if inside(n, TEST + VAL, GAP):
        return "dem"
    return "train"


def main():
    index = SRC / "frames_index.csv"
    if not index.is_file():
        sys.exit(f"LOI: khong tim thay {index}")
    if OUT.exists():
        sys.exit(f"LOI: {OUT} da ton tai. Doi ten hoac xoa roi chay lai.")

    with open(index, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    missing = [r["file"] for r in rows if not (SRC / r["file"]).is_file()]
    if missing:
        sys.exit(f"LOI: thieu {len(missing)} anh, vi du {missing[0]}")

    for name in ("train", "val", "test"):
        (OUT / name).mkdir(parents=True)

    count = {"train": 0, "val": 0, "test": 0, "dem": 0}
    for r in rows:
        number = int(Path(r["file"]).stem.split("_")[-1])
        r["split"] = split_of(number)
        count[r["split"]] += 1
        if r["split"] != "dem":
            shutil.copy2(SRC / r["file"], OUT / r["split"] / r["file"])

    with open(OUT / "split.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"Tong {len(rows)} khung:", count)
    print(f"Ket qua trong {OUT}")


if __name__ == "__main__":
    main()