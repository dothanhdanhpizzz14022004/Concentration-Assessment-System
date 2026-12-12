
import cv2
import csv
import time
import torch
from pathlib import Path
from ultralytics import YOLO

# =====================================================
# CONFIGURATION
# =====================================================

BASE_DIR = Path(r"D:\DOANCHUYENNGANH\Master")

VIDEO_PATH = BASE_DIR / "Data" / "faceid.mp4"
MODEL_PATH = BASE_DIR / "Models" / "tracking" / "yolo11s.pt"

TRACKER_PATH = (
    BASE_DIR / "Models" / "tracking" / "botsort_custom.yaml"
)

OUTPUT_DIR = BASE_DIR / "Output" / "tracking" / "faceid"

OUTPUT_VIDEO = OUTPUT_DIR / "tracked.mp4"
OUTPUT_CSV = OUTPUT_DIR / "tracks.csv"

# Detection configuration
CONF_THRESHOLD = 0.35
IOU_THRESHOLD = 0.5
IMG_SIZE = 960

# Only person class in COCO
PERSON_CLASS = 0

# =====================================================
# INITIALIZATION
# =====================================================

def main():

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Check files
    if not VIDEO_PATH.exists():
        raise FileNotFoundError(
            f"Cannot find video: {VIDEO_PATH}"
        )

    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Cannot find model: {MODEL_PATH}"
        )

    if not TRACKER_PATH.exists():
        raise FileNotFoundError(
            f"Cannot find tracker config: {TRACKER_PATH}"
        )

    print("=" * 60)
    print("YOLO11s + BoT-SORT CUSTOM TRACKING")
    print("=" * 60)

    print("Loading model...")

    model = YOLO(str(MODEL_PATH))

    device = 0 if torch.cuda.is_available() else "cpu"

    print(f"Device: {device}")
    print(f"Model: {MODEL_PATH}")
    print(f"Tracker: {TRACKER_PATH}")
    print(f"Video: {VIDEO_PATH}")

    # =================================================
    # OPEN VIDEO
    # =================================================

    cap = cv2.VideoCapture(str(VIDEO_PATH))

    if not cap.isOpened():
        raise RuntimeError("Cannot open input video")

    fps = cap.get(cv2.CAP_PROP_FPS)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    if fps <= 0 or total_frames <= 0:
        cap.release()
        raise RuntimeError("Invalid video information")

    duration = total_frames / fps

    print("\nVIDEO INFORMATION")
    print(f"Resolution: {width} x {height}")
    print(f"FPS: {fps:.3f}")
    print(f"Frames: {total_frames}")
    print(f"Duration: {duration:.2f}s")

    # =================================================
    # VIDEO WRITER
    # =================================================

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")

    writer = cv2.VideoWriter(
        str(OUTPUT_VIDEO),
        fourcc,
        fps,
        (width, height)
    )

    if not writer.isOpened():
        cap.release()
        raise RuntimeError("Cannot create output video")

    # =================================================
    # CSV
    # =================================================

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
        "x1",
        "y1",
        "x2",
        "y2",
        "center_x",
        "center_y",
        "width",
        "height"
    ])

    # =================================================
    # TRACKING
    # =================================================

    frame_count = 0

    unique_track_ids = set()
    total_detections = 0

    start_time = time.time()

    print("\nStarting tracking...\n")

    try:

        while True:

            ret, frame = cap.read()

            if not ret:
                break

            frame_count += 1

            timestamp = frame_count / fps

            # YOLO11s + BoT-SORT Custom
            results = model.track(
                source=frame,
                persist=True,
                tracker=str(TRACKER_PATH),
                conf=CONF_THRESHOLD,
                iou=IOU_THRESHOLD,
                imgsz=IMG_SIZE,
                classes=[PERSON_CLASS],
                device=device,
                verbose=False
            )

            result = results[0]

            annotated_frame = frame.copy()

            # =================================================
            # DRAW TRACKING RESULTS
            # =================================================

            if (
                result.boxes is not None
                and result.boxes.id is not None
            ):

                boxes = result.boxes.xyxy.cpu().numpy()

                ids = (
                    result.boxes.id
                    .int()
                    .cpu()
                    .tolist()
                )

                confs = (
                    result.boxes.conf
                    .cpu()
                    .tolist()
                )

                for box, track_id, conf in zip(
                    boxes, ids, confs
                ):

                    x1, y1, x2, y2 = map(int, box)

                    unique_track_ids.add(track_id)
                    total_detections += 1

                    # Bounding box
                    cv2.rectangle(
                        annotated_frame,
                        (x1, y1),
                        (x2, y2),
                        (0, 255, 0),
                        2
                    )

                    # ID label
                    label = f"ID: {track_id} | {conf:.2f}"

                    cv2.putText(
                        annotated_frame,
                        label,
                        (x1, max(y1 - 10, 20)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.65,
                        (0, 255, 0),
                        2
                    )

                    # Bounding box information
                    box_width = x2 - x1
                    box_height = y2 - y1

                    center_x = (x1 + x2) / 2
                    center_y = (y1 + y2) / 2

                    # Save CSV
                    csv_writer.writerow([
                        frame_count,
                        round(timestamp, 3),
                        track_id,
                        PERSON_CLASS,
                        "person",
                        round(conf, 4),
                        x1,
                        y1,
                        x2,
                        y2,
                        round(center_x, 2),
                        round(center_y, 2),
                        box_width,
                        box_height
                    ])

            # =================================================
            # DISPLAY INFORMATION
            # =================================================

            cv2.putText(
                annotated_frame,
                f"Frame: {frame_count}/{total_frames}",
                (20, 35),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 255, 255),
                2
            )

            cv2.putText(
                annotated_frame,
                f"Unique IDs: {len(unique_track_ids)}",
                (20, 70),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 255, 255),
                2
            )

            writer.write(annotated_frame)

            # =================================================
            # PROGRESS
            # =================================================

            if frame_count % 100 == 0:

                elapsed = time.time() - start_time

                progress = (
                    frame_count / total_frames
                ) * 100

                print(
                    f"Progress: {progress:.1f}% | "
                    f"Frame: {frame_count}/{total_frames} | "
                    f"Unique IDs: {len(unique_track_ids)} | "
                    f"Time: {elapsed:.1f}s"
                )

    finally:

        cap.release()
        writer.release()
        csv_file.close()

    # =====================================================
    # SUMMARY
    # =====================================================

    elapsed = time.time() - start_time

    print("\n" + "=" * 60)
    print("TRACKING COMPLETED")
    print("=" * 60)

    print(f"Processed frames: {frame_count}")
    print(f"Unique track IDs: {len(unique_track_ids)}")
    print(f"Total detections: {total_detections}")
    print(f"Processing time: {elapsed:.2f}s")

    print("\nOUTPUT FILES")
    print(f"Video: {OUTPUT_VIDEO}")
    print(f"CSV:   {OUTPUT_CSV}")

    print("=" * 60)


if __name__ == "__main__":
    main()
