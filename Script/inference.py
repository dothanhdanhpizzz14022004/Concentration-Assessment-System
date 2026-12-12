
import os
import cv2
import math
from ultralytics import YOLO

# =====================================================
# 1. CONFIGURATION
# =====================================================

BASE = r"D:\DOANCHUYENNGANH\Master"

MODEL_PATH = os.path.join(BASE, "Models", "new_11s.pt")
VIDEO_PATH = os.path.join(BASE, "Data", "test.mp4")

OUTPUT_DIR = os.path.join(BASE, "Output")
OUTPUT_PATH = os.path.join(OUTPUT_DIR, "test_result.mp4")

IMG_SIZE = 1280
CONF_THRESHOLD = 0.25

# Bounding box thickness
BOX_THICKNESS = 2

# Class IDs
CLASS_NAMES = {
    0: "focus",
    1: "head_down",
    2: "phone",
    3: "look_away",
    4: "standing"
}

# OpenCV colors: BGR
COLORS = {
    0: (0, 255, 0),       # focus - Green
    1: (0, 165, 255),     # head_down - Orange
    2: (0, 0, 255),       # phone - Red
    3: (255, 0, 0),       # look_away - Blue
    4: (255, 0, 255)      # standing - Purple
}

# =====================================================
# 2. CHECK FILES
# =====================================================

if not os.path.isfile(MODEL_PATH):
    raise FileNotFoundError(f"Khong tim thay model: {MODEL_PATH}")

if not os.path.isfile(VIDEO_PATH):
    raise FileNotFoundError(f"Khong tim thay video: {VIDEO_PATH}")

os.makedirs(OUTPUT_DIR, exist_ok=True)

if os.path.abspath(VIDEO_PATH) == os.path.abspath(OUTPUT_PATH):
    raise ValueError("Video dau vao va dau ra khong duoc trung nhau.")

# =====================================================
# 3. LOAD MODEL
# =====================================================

print("Loading YOLO11s...")

model = YOLO(MODEL_PATH)

print("Model classes:", model.names)

for class_id, expected_name in CLASS_NAMES.items():
    actual_name = model.names[class_id]

    if actual_name != expected_name:
        raise ValueError(
            f"Sai class mapping tai ID {class_id}: "
            f"expected={expected_name}, actual={actual_name}"
        )

print("Model loaded successfully!")

# =====================================================
# 4. OPEN VIDEO
# =====================================================

cap = cv2.VideoCapture(VIDEO_PATH)

if not cap.isOpened():
    raise RuntimeError("Khong the mo video dau vao.")

fps = cap.get(cv2.CAP_PROP_FPS)
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

if fps <= 0:
    cap.release()
    raise RuntimeError("Khong doc duoc FPS cua video.")

duration = total_frames / fps if total_frames > 0 else 0

print("\n========== VIDEO INFORMATION ==========")
print(f"Resolution : {width} x {height}")
print(f"FPS        : {fps:.2f}")
print(f"Frames     : {total_frames}")
print(f"Duration   : {duration:.2f} seconds")
print("=======================================\n")

# =====================================================
# 5. VIDEO WRITER
# =====================================================

fourcc = cv2.VideoWriter_fourcc(*"mp4v")

writer = cv2.VideoWriter(
    OUTPUT_PATH,
    fourcc,
    fps,
    (width, height)
)

if not writer.isOpened():
    cap.release()
    raise RuntimeError("Khong tao duoc video output.")

# =====================================================
# 6. HEAD_DOWN TIMER (NO TRACKING)
# =====================================================

head_down_start_frame = None

# =====================================================
# 7. PROCESS VIDEO
# =====================================================

frame_index = 0

print("Starting inference...\n")

try:
    while True:

        ret, frame = cap.read()

        if not ret:
            break

        frame_index += 1

        # Run YOLO
        results = model.predict(
            source=frame,
            imgsz=IMG_SIZE,
            conf=CONF_THRESHOLD,
            device="cpu",
            verbose=False
        )

        result = results[0]

        head_down_detected = False
        detections = []

        # Collect detections
        if result.boxes is not None:

            for box in result.boxes:

                class_id = int(box.cls[0].item())

                if class_id not in CLASS_NAMES:
                    continue

                x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                x1, y1, x2, y2 = map(
                    int, (x1, y1, x2, y2)
                )

                # Keep coordinates inside image
                x1 = max(0, min(x1, width - 1))
                y1 = max(0, min(y1, height - 1))
                x2 = max(0, min(x2, width - 1))
                y2 = max(0, min(y2, height - 1))

                detections.append(
                    (class_id, x1, y1, x2, y2)
                )

                if class_id == 1:
                    head_down_detected = True

        # =============================================
        # HEAD_DOWN GLOBAL TIMER
        # =============================================

        if head_down_detected:

            if head_down_start_frame is None:
                head_down_start_frame = frame_index

            elapsed = (
                frame_index - head_down_start_frame
            ) / fps

            # Display 1 during the first second,
            # then 2. Confirmation occurs at 2 seconds.
            counter = min(2, int(elapsed) + 1)

            head_down_confirmed = elapsed >= 2.0

        else:
            head_down_start_frame = None
            counter = None
            head_down_confirmed = False

        # =============================================
        # DRAW BOUNDING BOXES
        # =============================================

        for class_id, x1, y1, x2, y2 in detections:

            color = COLORS[class_id]

            # Thin bounding box only
            cv2.rectangle(
                frame,
                (x1, y1),
                (x2, y2),
                color,
                BOX_THICKNESS
            )

            # Only HEAD_DOWN displays a counter
            if class_id == 1:

                counter_text = str(counter)

                text_size = cv2.getTextSize(
                    counter_text,
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    2
                )[0]

                text_x = x1
                text_y = max(25, y1 - 8)

                cv2.putText(
                    frame,
                    counter_text,
                    (text_x, text_y),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    COLORS[1],
                    2,
                    cv2.LINE_AA
                )

        # =============================================
        # SAVE FRAME
        # =============================================

        writer.write(frame)

        if frame_index % 100 == 0:
            print(
                f"Processed: {frame_index}/{total_frames} "
                f"({frame_index / total_frames * 100:.1f}%)"
                if total_frames > 0
                else f"Processed: {frame_index} frames"
            )

finally:
    cap.release()
    writer.release()

print("\n======================================")
print("INFERENCE COMPLETED")
print("Processed frames:", frame_index)
print("Output:", OUTPUT_PATH)
print("======================================")
