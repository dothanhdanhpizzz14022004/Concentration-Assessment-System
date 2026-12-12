
from pathlib import Path
from collections import Counter

# Tìm thư mục bundle theo cấu trúc hiện tại
candidates = [
    Path("Data/Dataset/bundle"),
    Path("Dataset/bundle"),
]

BUNDLE = next((p for p in candidates if p.is_dir()), None)

if BUNDLE is None:
    raise FileNotFoundError("Không tìm thấy thư mục bundle!")

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
EXPECTED_CLASSES = {0, 1, 2, 3, 4}

print("BUNDLE:", BUNDLE.resolve())

for dataset_name in ["new", "old"]:
    root = BUNDLE / dataset_name
    images_root = root / "images"
    labels_root = root / "labels"

    print("\n" + "=" * 60)
    print("DATASET:", dataset_name)

    if not images_root.is_dir() or not labels_root.is_dir():
        print("LOI: Thieu thu muc images hoac labels")
        continue

    total_images = 0
    total_labels = 0
    total_instances = Counter()
    all_ok = True

    splits = sorted(
        p.name for p in images_root.iterdir() if p.is_dir()
    )

    for split in splits:
        img_dir = images_root / split
        lab_dir = labels_root / split

        images = {
            p.stem for p in img_dir.rglob("*")
            if p.is_file() and p.suffix.lower() in IMAGE_EXTS
        }

        labels = {
            p.stem: p for p in lab_dir.rglob("*.txt")
        } if lab_dir.exists() else {}

        missing = images - set(labels)
        extra = set(labels) - images

        total_images += len(images)
        total_labels += len(labels)

        print(f"\n{split}:")
        print("  Images:", len(images))
        print("  Labels:", len(labels))
        print("  Thieu file nhan:", len(missing))
        print("  Nhan khong co anh:", len(extra))

        if missing or extra:
            all_ok = False

        for stem, label_path in labels.items():
            if stem not in images:
                continue

            try:
                for line in label_path.read_text(
                    encoding="utf-8"
                ).splitlines():
                    parts = line.split()
                    if len(parts) != 5:
                        print("  LOI dong nhan:", label_path.name, line)
                        all_ok = False
                        continue

                    cls = int(float(parts[0]))
                    if cls not in EXPECTED_CLASSES:
                        print("  LOI class ID:", cls, label_path.name)
                        all_ok = False
                    else:
                        total_instances[cls] += 1

            except Exception as e:
                print("  LOI doc file:", label_path.name, e)
                all_ok = False

    print("\nTONG ANH:", total_images)
    print("TONG FILE NHAN:", total_labels)
    print("SO INSTANCE THEO CLASS ID:")

    class_names = {
        0: "focus",
        1: "head_down",
        2: "phone",
        3: "look_away",
        4: "standing",
    }

    for cls_id, name in class_names.items():
        print(f"  {cls_id} - {name}: {total_instances[cls_id]}")

    yaml_path = root / "data.yaml"
    print("\ndata.yaml ton tai:", yaml_path.exists())

    if yaml_path.exists():
        print("--- Noi dung data.yaml ---")
        print(yaml_path.read_text(encoding="utf-8"))

    print("\nKIEM TRA:", "DAT" if all_ok else "CAN KIEM TRA LAI")
