"""
Tiền gắn nhãn khung lớp học mới bằng model cũ (5 lớp), chọn ra các khung đáng gắn nhãn nhất
(ưu tiên khung có hành vi hiếm, phần còn lại rải đều theo thời gian), rồi chia lô nhỏ để nạp CVAT.

Ví dụ:
  python prelabel_new.py --select 300
  python prelabel_new.py --select 300 --batch 100 --conf 0.3
"""
import os
import csv
import glob
import shutil
import zipfile
import argparse
from ultralytics import YOLO

BASE = r"D:\DOANCHUYENNGANH\Master"
OLD_MODEL = r"D:\DOANCHUYENNGANH\Main\models\best_v8s.pt"
FRAMES = os.path.join(BASE, "Frames", "Raw")      # thư mục chứa các khung đã trích (frame_0001.jpg, ...)
OUT = os.path.join(BASE, "Label", "batches")

CLASS_NAMES = ["focus", "head_down", "phone", "look_away", "standing"]
WEIGHTS = [0.0, 1.0, 1.5, 1.5, 1.0]     # trọng số ưu tiên theo lớp (focus không tính)


def pick(n_files, counts, n, min_gap, prio_share):
    """Chọn n khung: một phần ưu tiên khung có hành vi hiếm (cách nhau >= min_gap khung), phần còn lại rải đều."""
    if n <= 0 or n >= n_files:
        return list(range(n_files)), []
    scores = [sum(w * k for w, k in zip(WEIGHTS, c)) for c in counts]
    order = sorted(range(n_files), key=lambda i: -scores[i])
    prio = []
    limit = int(n * prio_share)
    for i in order:
        if len(prio) >= limit or scores[i] <= 0:
            break
        if all(abs(i - j) >= min_gap for j in prio):
            prio.append(i)
    chosen = set(prio)
    rest = [i for i in range(n_files) if i not in chosen]
    need = n - len(chosen)
    if need > 0 and rest:
        stepf = len(rest) / need
        for k in range(need):
            chosen.add(rest[min(int(k * stepf), len(rest) - 1)])
    return sorted(chosen), prio


def main():
    global OUT, WEIGHTS, FRAMES
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=OLD_MODEL)
    ap.add_argument("--frames", default=FRAMES, help="thu muc chua anh .jpg can tien gan nhan")
    ap.add_argument("--select", type=int, default=300, help="số khung chọn để gắn nhãn (0 = lấy hết)")
    ap.add_argument("--min-gap", type=int, default=3, help="khoảng cách tối thiểu (số khung) giữa hai khung ưu tiên")
    ap.add_argument("--prio-share", type=float, default=0.6, help="tỉ lệ số khung dành cho khung ưu tiên")
    ap.add_argument("--conf", type=float, default=0.30, help="ngưỡng tin cậy của model khi gợi ý nhãn")
    ap.add_argument("--imgsz", type=int, default=1280)
    ap.add_argument("--batch", type=int, default=150, help="số ảnh mỗi lô CVAT (giữ nhỏ để không vượt dung lượng)")
    ap.add_argument("--min-height", type=int, default=40, help="bỏ box thấp hơn mức này (px)")
    ap.add_argument("--to-focus", default="look_away,head_down",
                    help="các lớp model cũ đoán không đáng tin ở phòng mới: ghi thành focus (cách nhau bằng dấu phẩy, để trống = giữ nguyên)")
    ap.add_argument("--exclude-labeled", action="store_true", help="bỏ các khung đã có nhãn trong Label\\Export")
    ap.add_argument("--prio-weights", default="0,1,1.5,1.5,1", help="trọng số ưu tiên 5 lớp theo thứ tự focus,head_down,phone,look_away,standing")
    ap.add_argument("--out-dir", default="batches", help="tên thư mục đầu ra trong Label (đổi để không xoá lô cũ)")
    args = ap.parse_args()
    OUT = os.path.join(BASE, "Label", args.out_dir)
    WEIGHTS = [float(x) for x in args.prio_weights.split(",")]
    FRAMES = os.path.abspath(args.frames)
    print("Doc anh tu:", FRAMES)

    files = sorted(glob.glob(os.path.join(FRAMES, "*.jpg")))
    if args.exclude_labeled:
        done = {os.path.splitext(os.path.basename(q))[0] for q in glob.glob(
            os.path.join(BASE, "Label", "Export", "**", "obj_train_data", "*.txt"), recursive=True)}
        n0 = len(files)
        files = [f for f in files if os.path.splitext(os.path.basename(f))[0] not in done]
        print(f"Bỏ {n0 - len(files)} khung đã gắn nhãn, còn {len(files)} khung chưa gắn")
    if not files:
        raise SystemExit("Không có ảnh trong " + FRAMES + ". Chạy extract_frames.py trước.")
    print("Số khung trong kho:", len(files))

    model = YOLO(args.model)
    to_focus = {CLASS_NAMES.index(x.strip()) for x in args.to_focus.split(",") if x.strip() in CLASS_NAMES}
    print("Các lớp được ghi thành focus:", [CLASS_NAMES[i] for i in sorted(to_focus)])
    lines_of, counts = {}, []
    for n, path in enumerate(files, 1):
        r = model.predict(source=path, conf=args.conf, imgsz=args.imgsz, device="cpu", verbose=False)[0]
        c = [0] * len(CLASS_NAMES)
        lines = []
        for cls, (xc, yc, w, h) in zip(r.boxes.cls.tolist(), r.boxes.xywhn.tolist()):
            if h * r.orig_shape[0] < args.min_height:
                continue
            k = 0 if int(cls) in to_focus else int(cls)
            c[k] += 1
            lines.append(f"{k} {xc:.6f} {yc:.6f} {w:.6f} {h:.6f}")
        lines_of[path] = lines
        counts.append(c)
        if n % 50 == 0 or n == len(files):
            print(f"  dự đoán {n}/{len(files)}")

    chosen, prio = pick(len(files), counts, args.select, args.min_gap, args.prio_share)
    sel_files = [files[i] for i in chosen]
    prio_set = set(prio)
    print(f"Chọn {len(chosen)}/{len(files)} khung: {len(prio)} ưu tiên (có hành vi hiếm), "
          f"{len(chosen) - len(prio)} rải đều theo thời gian")

    if os.path.exists(OUT):
        shutil.rmtree(OUT)          # xoá lô cũ để không lẫn ảnh của lần chạy trước
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "selected_frames.csv"), "w", newline="", encoding="utf-8-sig") as f:
        wr = csv.writer(f)
        wr.writerow(["file", "priority"])
        for i in chosen:
            wr.writerow([os.path.basename(files[i]), int(i in prio_set)])

    totals = [0] * len(CLASS_NAMES)
    for b in range(0, len(sel_files), args.batch):
        bn = b // args.batch + 1
        bdir = os.path.join(OUT, f"batch_{bn:02d}")
        img_dir = os.path.join(bdir, "images")
        ann_root = os.path.join(bdir, "cvat_yolo")
        ann_dir = os.path.join(ann_root, "obj_train_data")
        for d in (img_dir, ann_dir):
            os.makedirs(d, exist_ok=True)

        train_lines = []
        for path in sel_files[b:b + args.batch]:
            name = os.path.basename(path)
            stem = os.path.splitext(name)[0]
            shutil.copy(path, os.path.join(img_dir, name))
            lines = lines_of[path]
            for ln in lines:
                totals[int(ln.split()[0])] += 1
            with open(os.path.join(ann_dir, stem + ".txt"), "w") as f:
                f.write("\n".join(lines))
            train_lines.append(f"data/obj_train_data/{name}")

        with open(os.path.join(ann_root, "obj.names"), "w") as f:
            f.write("\n".join(CLASS_NAMES))
        with open(os.path.join(ann_root, "obj.data"), "w") as f:
            f.write(f"classes = {len(CLASS_NAMES)}\ntrain = data/train.txt\nnames = data/obj.names\nbackup = backup/\n")
        with open(os.path.join(ann_root, "train.txt"), "w") as f:
            f.write("\n".join(train_lines))

        zip_path = os.path.join(bdir, f"batch_{bn:02d}_annotations.zip")
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
            for fn in ("obj.names", "obj.data", "train.txt"):
                z.write(os.path.join(ann_root, fn), fn)
            for fn in os.listdir(ann_dir):
                z.write(os.path.join(ann_dir, fn), "obj_train_data/" + fn)
        print(f"  xong lô {bn}: {len(train_lines)} ảnh")

    print("--------------------------------")
    print("Số box gợi ý theo lớp (trong các khung đã chọn):")
    for i, n in enumerate(CLASS_NAMES):
        print(f"  {n:10s} {totals[i]}")
    print("Các lô nằm trong:", OUT)


if __name__ == "__main__":
    main()