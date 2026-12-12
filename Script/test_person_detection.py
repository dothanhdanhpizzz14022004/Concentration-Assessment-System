
import os
import csv
import cv2
from ultralytics import YOLO

# =====================================================
# CONFIG
# =====================================================

BASE = r"D:\DOANCHUYENNGANH\Master"

VIDEO_DIR = os.path.join(BASE, "Data")
OUTPUT_DIR = os.path.join(BASE, "Output", "person_detection_test")

# YOLO11s pretrained COCO
# Class 0 = person
MODEL_PATH = "yolo11s.pt"

VIDEOS = {
    "faceid": {
        "path": os.path.join(VIDEO_DIR, "faceid.mp4"),
        "times": [2, 7, 12, 20, 30, 40, 48, 53]
    },

    "classroom": {
        "path": os.path.join(VIDEO_DIR, "class2-001.mp4"),
        "times": [58, 116, 174, 232, 290, 406,
                  522, 696, 870, 1044, 1219, 1330]
    }
}

IMG_SIZE = 1280
CONF = 0.25
DEVICE = "cpu"

os.makedirs(OUTPUT_DIR, exist_ok=True)

# =====================================================
# LOAD MODEL
# =====================================================

print("Loading person detection model...")

model = YOLO(MODEL_PATH)

print("Model loaded:", MODEL_PATH)

# =====================================================
# PROCESS VIDEO
# =====================================================

csv_path = os.path.join(
    OUTPUT_DIR, "person_detections.csv"
)

with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:

    writer = csv.writer(f)

    writer.writerow([
        "video",
        "timestamp",
        "person_index",
        "confidence",
        "x1", "y1", "x2", "y2",
        "crop_width",
        "crop_height"
    ])

    for video_name, config in VIDEOS.items():

        video_path = config["path"]

        if not os.path.isfile(video_path):
            print("Missing video:", video_path)
            continue

        print("\n" + "=" * 60)
        print("VIDEO:", video_name)
        print("=" * 60)

        cap = cv2.VideoCapture(video_path)

        if not cap.isOpened():
            print("Cannot open:", video_path)
            continue

        video_output = os.path.join(
            OUTPUT_DIR, video_name
        )

        crop_dir = os.path.join(
            video_output, "crops"
        )

        os.makedirs(crop_dir, exist_ok=True)

        for sec in config["times"]:

            cap.set(
                cv2.CAP_PROP_POS_MSEC,
                sec * 1000
            )

            ret, frame = cap.read()

            if not ret:
                print("Cannot read:", sec)
                continue

            results = model.predict(
                source=frame,
                imgsz=IMG_SIZE,
                conf=CONF,
                classes=[0],
                device=DEVICE,
                verbose=False
            )

            result = results[0]

            annotated = frame.copy()

            count = 0

            if result.boxes is not None:

                for box in result.boxes:

                    x1, y1, x2, y2 = map(
                        int, box.xyxy[0].tolist()
                    )

                    confidence = float(box.conf[0])

                    h, w = frame.shape[:2]

                    x1 = max(0, x1)
                    y1 = max(0, y1)
                    x2 = min(w, x2)
                    y2 = min(h, y2)

                    crop = frame[y1:y2, x1:x2]

                    if crop.size == 0:
                        continue

                    count += 1

                    crop_h, crop_w = crop.shape[:2]

                    # Draw bounding box
                    cv2.rectangle(
                        annotated,
                        (x1, y1),
                        (x2, y2),
                        (0, 255, 0),
                        2
                    )

                    cv2.putText(
                        annotated,
                        str(count),
                        (x1, max(20, y1 - 5)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 255, 0),
                        2
                    )

                    crop_name = (
                        f"{video_name}_{sec:04d}s_"
                        f"person_{count:02d}.jpg"
                    )

                    cv2.imwrite(
                        os.path.join(crop_dir, crop_name),
                        crop
                    )

                    writer.writerow([
                        video_name,
                        sec,
                        count,
                        round(confidence, 4),
                        x1, y1, x2, y2,
                        crop_w, crop_h
                    ])

            # Save annotated frame
            frame_name = (
                f"{video_name}_{sec:04d}s.jpg"
            )

            cv2.imwrite(
                os.path.join(video_output, frame_name),
                annotated
            )

            print(
                f"{sec:4d}s | "
                f"Persons detected: {count}"
            )

        cap.release()

print("\n" + "=" * 60)
print("TEST COMPLETED")
print("Output:", OUTPUT_DIR)
print("CSV:", csv_path)
print("=" * 60)
