
import cv2
import csv
import torch
import time
from pathlib import Path
from ultralytics import YOLO

# ============================================================
# YOLO11s + BoT-SORT TRACKING - CLASSROOM VIDEO
# ============================================================

BASE_DIR = Path(r"D:\DOANCHUYENNGANH\Master")

MODEL_PATH = BASE_DIR / "Models" / "tracking" / "yolo11s.pt"
TRACKER_PATH = BASE_DIR / "Models" / "tracking" / "botsort_custom.yaml"

VIDEO_PATH = BASE_DIR / "Data" / "class2-001.mp4"

OUTPUT_DIR = BASE_DIR / "Output" / "tracking" / "classroom"
OUTPUT_VIDEO = OUTPUT_DIR / "tracked.mp4"
OUTPUT_CSV = OUTPUT_DIR / "tracks.csv"

# Detection settings - giữ giống video 1
CONF_THRESHOLD = 0.35
IOU_THRESHOLD = 0.5
IMG_SIZE = 960
CLASSES = [0]  # person

# ============================================================
# INITIALIZATION
# ============================================================

print("=" * 60)
print("YOLO11s + BoT-SORT - CLASSROOM TRACKING")
print("=" * 60)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

if not MODEL_PATH.exists():
    raise FileNotFoundError(f"Model not found: {MODEL_PATH}")

if not TRACKER_PATH.exists():
    raise FileNotFoundError(f"Tracker not found: {TRACKER_PATH}")

if not VIDEO_PATH.exists():
    raise FileNotFoundError(f"Video not found: {VIDEO_PATH}")

device = 0 if torch.cuda.is_available() else "cpu"

print(f"Device: {device}")
print(f"Model: {MODEL_PATH}")
print(f"Tracker: {TRACKER_PATH}")
print(f"Video: {VIDEO_PATH}")

# ============================================================
# LOAD MODEL
# ============================================================

model = YOLO(str(MODEL_PATH))

# ============================================================
# OPEN VIDEO
# ============================================================

cap = cv2.VideoCapture(str(VIDEO_PATH))

if not cap.isOpened():
    raise RuntimeError("Cannot open input video!")

fps = cap.get(cv2.CAP_PROP_FPS)
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

print("\nVIDEO INFORMATION")
print(f"Resolution: {width}x{height}")
print(f"FPS: {fps:.3f}")
print(f"Total frames: {total_frames}")
print(f"Duration: {total_frames / fps:.2f} seconds")

# ============================================================
# VIDEO WRITER
# ============================================================

fourcc = cv2.VideoWriter_fourcc(*"mp4v")

writer = cv2.VideoWriter(
    str(OUTPUT_VIDEO),
    fourcc,
    fps,
    (width, height)
)

if not writer.isOpened():
    cap.release()
    raise RuntimeError("Cannot create output video!")

# ============================================================
# CSV
# ============================================================

csv_file = open(
    OUTPUT_CSV,
    "w",
    newline="",
    encoding="utf-8-sig"
)

csv_writer = csv.writer(csv_file)

csv_writer.writerow([
    "frame",
    "timestamp",
    "track_id",
    "class_id",
    "class_name",
    "confidence",
    "x1", "y1", "x2", "y2",
    "center_x", "center_y",
    "width", "height"
])

# ============================================================
# TRACKING LOOP
# ============================================================

frame_idx = 0
total_detections = 0
unique_ids = set()

start_time = time.time()

try:
    while True:

        ret, frame = cap.read()

        if not ret:
            break

        frame_idx += 1

        results = model.track(
            frame,
            persist=True,
            tracker=str(TRACKER_PATH),
            conf=CONF_THRESHOLD,
            iou=IOU_THRESHOLD,
            imgsz=IMG_SIZE,
            classes=CLASSES,
            device=device,
            verbose=False
        )

        result = results[0]

        # Draw tracking boxes
        if result.boxes is not None and result.boxes.id is not None:

            boxes = result.boxes.xyxy.cpu().numpy()
            ids = result.boxes.id.cpu().numpy().astype(int)
            confs = result.boxes.conf.cpu().numpy()
            classes = result.boxes.cls.cpu().numpy().astype(int)

            for box, track_id, confidence, class_id in zip(
                boxes, ids, confs, classes
            ):

                x1, y1, x2, y2 = map(int, box)

                center_x = (x1 + x2) / 2
                center_y = (y1 + y2) / 2

                box_width = x2 - x1
                box_height = y2 - y1

                unique_ids.add(track_id)
                total_detections += 1

                # Tracking ID
                color = (
    int((track_id * 37) % 255),
    int((track_id * 67) % 255),
    int((track_id * 97) % 255)
)

                cv2.rectangle(
                    frame,
                    (x1, y1),
                    (x2, y2),
                    color,
                    2
                )

                cv2.putText(
                    frame,
                    f"ID: {track_id}",
                    (x1, max(y1 - 8, 20)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    color,
                    2
                )

                # Save CSV
                timestamp = frame_idx / fps

                csv_writer.writerow([
                    frame_idx,
                    round(timestamp, 3),
                    track_id,
                    class_id,
                    "person",
                    round(float(confidence), 4),
                    x1, y1, x2, y2,
                    round(center_x, 2),
                    round(center_y, 2),
                    box_width,
                    box_height
                ])

        writer.write(frame)

        # Progress
        if frame_idx % 100 == 0:

            elapsed = time.time() - start_time
            progress = frame_idx / total_frames * 100

            print(
                f"\rProgress: {progress:.2f}% | "
                f"Frame: {frame_idx}/{total_frames} | "
                f"Unique IDs: {len(unique_ids)} | "
                f"Elapsed: {elapsed / 60:.1f} min",
                end=""
            )

except KeyboardInterrupt:
    print("\nTracking interrupted by user.")

finally:

    cap.release()
    writer.release()
    csv_file.close()

    elapsed = time.time() - start_time

    print("\n\n" + "=" * 60)
    print("TRACKING FINISHED")
    print("=" * 60)

    print(f"Processed frames: {frame_idx}")
    print(f"Total detections: {total_detections}")
    print(f"Unique IDs: {len(unique_ids)}")
    print(f"Processing time: {elapsed / 60:.2f} minutes")

    print("\nOUTPUT FILES")
    print(f"Video: {OUTPUT_VIDEO}")
    print(f"CSV: {OUTPUT_CSV}")

    print("=" * 60)
