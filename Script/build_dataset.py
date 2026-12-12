"""
Dựng dataset lớp học mới từ nhãn đã sửa trong CVAT (Master\\Label\\Export).

- Chia train/val/test theo KHỐI THỜI GIAN của class2-001.mp4 (khung hình cách nhau 2 giây),
  bỏ các khung sát ranh giới khối (khoảng đệm tính bằng giây).
- Tự chọn khối val/test sao cho các lớp hiếm đều có đủ mặt (có thể chỉ định tay).
- Tạo Dataset\\new và Dataset\\bundle (new + dữ liệu hội nghị cũ) để nén tải lên Kaggle.

Ví dụ:
  python build_dataset.py
  python build_dataset.py --test-blocks 2,7 --val-blocks 4
"""
import os
import re
import glob
import shutil
import argparse
import itertools

BASE = r"D:\DOANCHUYENNGANH\Master"
EXPORT = os.path.join(BASE, "Label", "Export")
IMAGES = os.path.join(BASE, "Frames", "Raw")
OUT = os.path.join(BASE, "Dataset", "new")
BUNDLE = os.path.join(BASE, "Dataset", "bundle")
OLD = r"D:\DOANCHUYENNGANH\Main\Dataset\v2"       # dữ liệu hội nghị cũ (đã chia train/val/test)

SEC_PER_FRAME = 2.0                                # khoảng cách giữa hai khung đã trích
CLASS_NAMES = ["focus", "head_down", "phone", "look_away", "standing"]
RARE = [1, 2, 3, 4]
TARGET_VAL, TARGET_TEST = 25, 50                   # số instance tối thiểu mong muốn cho mỗi lớp hiếm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blocks", type=int, default=10, help="số khối thời gian")
    ap.add_argument("--n-test-blocks", type=int, default=2)
    ap.add_argument("--n-val-blocks", type=int, default=1)
    ap.add_argument("--test-blocks", default="", help="chỉ định tay khối test, ví dụ 2,7")
    ap.add_argument("--val-blocks", default="", help="chỉ định tay khối val, ví dụ 4")
    ap.add_argument("--gap-s", type=float, default=20.0, help="khoảng đệm (giây) quanh ranh giới giữa hai tập")
    ap.add_argument("--no-bundle", action="store_true", help="không tạo gói Kaggle")
    args = ap.parse_args()

    # ---- 1. Đọc nhãn ----
    label_files = glob.glob(os.path.join(EXPORT, "**", "obj_train_data", "*.txt"), recursive=True)
    if not label_files:
        raise SystemExit("Không tìm thấy nhãn nào trong " + EXPORT +
                         ". Mỗi lô phải được giải nén thành thư mục có obj_train_data bên trong.")
    items, seen = [], set()
    for lf in label_files:
        stem = os.path.splitext(os.path.basename(lf))[0]
        if stem in seen:
            raise SystemExit(f"TRÙNG khung {stem} ở hai nơi trong Export. Xoá bản thừa rồi chạy lại.")
        seen.add(stem)
        counts = [0] * len(CLASS_NAMES)
        for line in open(lf):
            p = line.split()
            if len(p) == 5:
                counts[int(p[0])] += 1
        m = re.search(r"(\d+)", stem)
        n = int(m.group(1)) if m else 0
        items.append({"stem": stem, "label": lf, "n": n, "t": (n - 1) * SEC_PER_FRAME, "counts": counts})
    items.sort(key=lambda d: d["n"])
    N, K = len(items), args.blocks
    print(f"Số khung có nhãn: {N} (từ giây {items[0]['t']:.0f} đến giây {items[-1]['t']:.0f})")

    # ---- 2. Chia khối theo thời gian (đều số khung) ----
    chunk_of = [i * K // N for i in range(N)]
    block_counts = [[0] * len(CLASS_NAMES) for _ in range(K)]
    for it, c in zip(items, chunk_of):
        for k in range(len(CLASS_NAMES)):
            block_counts[c][k] += it["counts"][k]

    def evaluate(test, val):
        train = [b for b in range(K) if b not in test and b not in val]
        worst, train_min = 1.0, None
        for k in RARE:
            v = sum(block_counts[b][k] for b in val)
            t = sum(block_counts[b][k] for b in test)
            tr = sum(block_counts[b][k] for b in train)
            worst = min(worst, v / TARGET_VAL, t / TARGET_TEST)
            train_min = tr if train_min is None else min(train_min, tr)
        return (round(worst, 3), train_min)

    if args.test_blocks and args.val_blocks:
        test = {int(x) for x in args.test_blocks.split(",")}
        val = {int(x) for x in args.val_blocks.split(",")}
        print("Khối do bạn chỉ định:", "test", sorted(test), "| val", sorted(val), "| điểm", evaluate(test, val))
    else:
        best = None
        for t_set in itertools.combinations(range(K), args.n_test_blocks):
            rest = [b for b in range(K) if b not in t_set]
            for v_set in itertools.combinations(rest, args.n_val_blocks):
                sc = evaluate(set(t_set), set(v_set))
                if best is None or sc > best[0]:
                    best = (sc, set(t_set), set(v_set))
        score, test, val = best
        print("Tự chọn khối:", "test", sorted(test), "| val", sorted(val),
              f"| điểm cân bằng lớp hiếm {score[0]} (1.0 = đủ mục tiêu), train còn ít nhất {score[1]} instance/lớp hiếm")

    split_of = {b: ("test" if b in test else "val" if b in val else "train") for b in range(K)}

    # ---- 3. Khoảng đệm theo giây quanh ranh giới giữa hai tập khác nhau ----
    bounds = []
    for c in range(K - 1):
        a = [it["t"] for it, cc in zip(items, chunk_of) if cc == c]
        b = [it["t"] for it, cc in zip(items, chunk_of) if cc == c + 1]
        if a and b and split_of[c] != split_of[c + 1]:
            bounds.append((a[-1] + b[0]) / 2)

    # ---- 4. Sao chép ảnh và nhãn ----
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    for sp in ("train", "val", "test"):
        os.makedirs(os.path.join(OUT, "images", sp))
        os.makedirs(os.path.join(OUT, "labels", sp))

    n_img = {"train": 0, "val": 0, "test": 0}
    n_inst = {sp: [0] * len(CLASS_NAMES) for sp in n_img}
    dropped, missing = 0, 0
    for it, c in zip(items, chunk_of):
        sp = split_of[c]
        if any(abs(it["t"] - tb) < args.gap_s for tb in bounds):
            dropped += 1
            continue
        img = None
        for ext in (".jpg", ".jpeg", ".png"):
            cand = os.path.join(IMAGES, it["stem"] + ext)
            if os.path.exists(cand):
                img = cand
                break
        if img is None:
            print("Thiếu ảnh cho nhãn:", it["stem"])
            missing += 1
            continue
        shutil.copy(img, os.path.join(OUT, "images", sp, os.path.basename(img)))
        shutil.copy(it["label"], os.path.join(OUT, "labels", sp, it["stem"] + ".txt"))
        n_img[sp] += 1
        for k in range(len(CLASS_NAMES)):
            n_inst[sp][k] += it["counts"][k]

    names_yaml = ", ".join(f"{i}: {n}" for i, n in enumerate(CLASS_NAMES))
    with open(os.path.join(OUT, "data.yaml"), "w", encoding="utf-8") as f:
        f.write(f"path: {OUT}\ntrain: images/train\nval: images/val\ntest: images/test\nnames: {{{names_yaml}}}\n")

    # ---- 5. Báo cáo ----
    print("--------------------------------")
    print(f"Ảnh: train {n_img['train']} | val {n_img['val']} | test {n_img['test']} | "
          f"bỏ khoảng đệm {dropped} | thiếu ảnh {missing}")
    print(f"\n{'Lớp':12s} {'train':>8s} {'val':>8s} {'test':>8s}")
    for k, nm in enumerate(CLASS_NAMES):
        warn = ""
        if k in RARE and (n_inst["val"][k] < TARGET_VAL or n_inst["test"][k] < TARGET_TEST):
            warn = "  <-- val/test còn ít"
        print(f"{nm:12s} {n_inst['train'][k]:8d} {n_inst['val'][k]:8d} {n_inst['test'][k]:8d}{warn}")

    # ---- 6. Gói tải lên Kaggle: new + old ----
    if not args.no_bundle:
        if os.path.exists(BUNDLE):
            shutil.rmtree(BUNDLE)
        shutil.copytree(OUT, os.path.join(BUNDLE, "new"))
        if os.path.isdir(OLD):
            for sub in ("images", "labels"):
                for sp in ("train", "val", "test"):
                    src = os.path.join(OLD, sub, sp)
                    if os.path.isdir(src):
                        shutil.copytree(src, os.path.join(BUNDLE, "old", sub, sp))
            print("\nĐã tạo gói gồm new và old:", BUNDLE)
        else:
            print("\nKhông thấy dữ liệu cũ ở", OLD, "-> gói chỉ có new.")
        print("Nén CÁC THƯ MỤC BÊN TRONG gói (new, old) thành zip rồi tải lên Kaggle.")


if __name__ == "__main__":
    main()