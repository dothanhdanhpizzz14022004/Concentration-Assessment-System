"""Dung Dataset\\door (data1 + lop hoc cu) va nen Dataset\\door_bundle.zip cho Kaggle.

Chay tu thu muc Master:  python Script\\build_door.py
"""
import csv
import shutil
import sys
import zipfile
from collections import Counter
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parent.parent
SPLIT_CSV = ROOT / "Frames" / "data1_split" / "split.csv"
EXPORT = ROOT / "Label" / "Export_door"
OLD = ROOT / "Dataset" / "new"
MODEL = ROOT / "models" / "new_11s.pt"
OUT = ROOT / "Dataset" / "door"
PREVIEW = ROOT / "Dataset" / "door_preview"
BUNDLE = ROOT / "Dataset" / "door_bundle.zip"

NAMES = ["focus", "head_down", "phone", "look_away", "standing"]
COLORS = [(0, 200, 0), (0, 140, 255), (0, 0, 255), (255, 80, 0), (200, 0, 160)]  # BGR
FOLDERS = {"train": ["train_01", "train_02"], "val": ["val"], "test": ["test"]}


def read_label(path):
    boxes = []
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        parts = line.split()
        cls = int(parts[0])
        values = [float(v) for v in parts[1:]]
        if len(values) != 4 or not 0 <= cls < len(NAMES) or not all(0 <= v <= 1 for v in values):
            sys.exit(f"LOI: dong nhan sai trong {path}: {line}")
        boxes.append((cls, values))
    return boxes


def door_items():
    with open(SPLIT_CSV, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for split, folders in FOLDERS.items():
        labels = {}
        for folder in folders:
            data = EXPORT / folder / "obj_train_data"
            for txt in data.rglob("*.txt"):
                if txt.stem in labels:
                    sys.exit(f"LOI: {txt.stem} co nhan o hai noi")
                labels[txt.stem] = txt
        images = [SPLIT_CSV.parent / split / r["file"] for r in rows if r["split"] == split]
        stems = {p.stem for p in images}
        if stems != set(labels):
            sys.exit(f"LOI ({split}): thieu nhan {sorted(stems - set(labels))[:5]}, "
                     f"thua nhan {sorted(set(labels) - stems)[:5]}")
        for image in images:
            yield ("test_door" if split == "test" else split), image, labels[image.stem]


def old_items():
    for image in sorted(OLD.rglob("*.jpg")):
        parts = list(image.relative_to(OLD).parts[:-1])
        split = next((s for s in ("train", "val", "test") if s in parts), None)
        if split is None:
            continue
        folder = ["labels" if p == "images" else p for p in parts]
        label = OLD.joinpath(*folder, image.stem + ".txt")
        if not label.is_file():
            label = image.with_suffix(".txt")
        if not label.is_file():
            sys.exit(f"LOI: khong thay nhan cua {image}")
        yield ("test_old" if split == "test" else split), image, label


def draw(image, boxes, target):
    picture = cv2.imread(str(image))
    if picture is None:
        sys.exit(f"LOI: khong doc duoc anh {image}")
    h, w = picture.shape[:2]
    for cls, (xc, yc, bw, bh) in boxes:
        p1 = (int((xc - bw / 2) * w), int((yc - bh / 2) * h))
        p2 = (int((xc + bw / 2) * w), int((yc + bh / 2) * h))
        cv2.rectangle(picture, p1, p2, COLORS[cls], 2)
        cv2.putText(picture, NAMES[cls], (p1[0] + 3, p1[1] + 22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, COLORS[cls], 2)
    cv2.imwrite(str(target), picture)


def main():
    for needed in (SPLIT_CSV, EXPORT, OLD, MODEL):
        if not needed.exists():
            sys.exit(f"LOI: khong tim thay {needed}")
    for target in (OUT, PREVIEW, BUNDLE):
        if target.exists():
            sys.exit(f"LOI: {target} da ton tai. Doi ten hoac xoa roi chay lai.")

    door, old = list(door_items()), list(old_items())
    if not old:
        sys.exit(f"LOI: khong thay anh trong {OLD}")
    PREVIEW.mkdir(parents=True)

    images, boxes_count, seen = Counter(), {}, set()
    for source, items in (("data1", door), ("cu", old)):
        for n, (split, image, label) in enumerate(items):
            if (split, image.name) in seen:
                sys.exit(f"LOI: trung ten anh {image.name} trong {split}")
            seen.add((split, image.name))
            boxes = read_label(label)
            for kind, path, name in (("images", image, image.name),
                                     ("labels", label, image.stem + ".txt")):
                (OUT / kind / split).mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, OUT / kind / split / name)
            images[(split, source)] += 1
            boxes_count.setdefault((split, source), Counter()).update(c for c, _ in boxes)
            if source == "data1" and n % 15 == 0:
                draw(image, boxes, PREVIEW / f"{split}_{image.name}")

    print(f"{'tap':10s} {'nguon':6s} {'anh':>4s}  " + " ".join(f"{n:>9s}" for n in NAMES))
    for key in sorted(images):
        print(f"{key[0]:10s} {key[1]:6s} {images[key]:4d}  "
              + " ".join(f"{boxes_count[key][i]:9d}" for i in range(len(NAMES))))

    with zipfile.ZipFile(BUNDLE, "w", zipfile.ZIP_STORED) as z:
        for path in sorted(OUT.rglob("*")):
            if path.is_file():
                z.write(path, path.relative_to(OUT).as_posix())
        z.write(MODEL, "new_11s.pt")
    print(f"Bundle: {BUNDLE} ({BUNDLE.stat().st_size / 1e6:.0f} MB)")
    print(f"Anh xem truoc: {PREVIEW}")


if __name__ == "__main__":
    main()