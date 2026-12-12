
import os
from ultralytics import YOLO

BASE = r"D:\DOANCHUYENNGANH\Master"

MODEL = os.path.join(BASE, "Models", "new_11s.pt")
DATA = os.path.join(BASE, "Dataset", "new", "data.yaml")
RUNS = os.path.join(BASE, "runs")
NAME = "test_11s"

out = os.path.join(RUNS, NAME)

# Kiểm tra trước khi chạy
if not os.path.isfile(MODEL):
    raise SystemExit(f"Khong tim thay model: {MODEL}")

if not os.path.isfile(DATA):
    raise SystemExit(f"Khong tim thay data.yaml: {DATA}")

if os.path.exists(out):
    raise SystemExit(
        f"Da co ket qua test tai {out}.\n"
        "Khong chay lai de tranh su dung test nhieu lan."
    )

# Load model đã chốt
model = YOLO(MODEL)

# Đánh giá tập TEST
m = model.val(
    data=DATA,
    split="test",
    imgsz=1280,
    device="cpu",
    project=RUNS,
    name=NAME,
    plots=True
)

# Ma trận nhầm lẫn
# Hàng = dự đoán, cột = nhãn thật
# Chỉ số 5 = background

cm = m.confusion_matrix.matrix

groups = {
    "focus": [0],
    "mat_tap_trung": [1, 2, 3],
    "standing": [4]
}

print("\nTHẬT (hàng) -> DỰ ĐOÁN (cột)")

names = list(groups)

print(
    f"{'Nhan that':25s}"
    + "".join(f"{n[:14]:>16s}" for n in names)
    + f"{'bo_sot':>10s}"
    + f"{'so_mau':>8s}"
)

for g, idx in groups.items():

    # Cột của nhãn thật thuộc nhóm đang xét
    col = cm[:, idx].sum(axis=1)

    tot = col.sum()

    if tot == 0:
        continue

    row = "".join(
        f"{col[j].sum() / tot:16.2f}"
        for j in groups.values()
    )

    print(
        f"{g:25s}"
        f"{row}"
        f"{col[5] / tot:10.2f}"
        f"{int(tot):8d}"
    )

print("\nHOAN THANH TEST")
print("Ket qua duoc luu tai:", out)
