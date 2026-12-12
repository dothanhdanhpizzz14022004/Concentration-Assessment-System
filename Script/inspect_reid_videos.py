
import os
import cv2
import math

# =====================================================
# CONFIG
# =====================================================

BASE = r"D:\DOANCHUYENNGANH\Master"

DATA_DIR = os.path.join(BASE, "Data")
OUTPUT_DIR = os.path.join(
    BASE, "Output", "reid_inspection"
)

VIDEO_FILES = {
    "faceid": [
        "faceid.mp4"
    ],
    "classroom": [
        "class2_001.mp4",
        "class2-001.mp4"
    ]
}

SAMPLE_COUNT = 24
THUMB_WIDTH = 320
THUMB_HEIGHT = 180
COLUMNS = 4

os.makedirs(OUTPUT_DIR, exist_ok=True)


# =====================================================
# FIND VIDEO
# =====================================================

def find_video(candidates):

    for filename in candidates:

        path = os.path.join(DATA_DIR, filename)

        if os.path.isfile(path):
            return path

    return None


# =====================================================
# INSPECT VIDEO
# =====================================================

def inspect_video(name, path):

    print("\n" + "=" * 65)
    print("VIDEO:", name)
    print("=" * 65)

    cap = cv2.VideoCapture(path)

    if not cap.isOpened():
        print("ERROR: Cannot open video")
        return

    fps = cap.get(cv2.CAP_PROP_FPS)

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    total_frames = int(
        cap.get(cv2.CAP_PROP_FRAME_COUNT)
    )

    duration = (
        total_frames / fps
        if fps > 0 else 0
    )

    print("Path       :", path)
    print("Resolution :", f"{width} x {height}")
    print("FPS        :", round(fps, 3))
    print("Frames     :", total_frames)
    print("Duration   :", round(duration, 2), "seconds")
    print("Duration   :", round(duration / 60, 2), "minutes")

    if total_frames <= 0 or fps <= 0:
        print("ERROR: Invalid video metadata")
        cap.release()
        return

    # Sample evenly throughout video
    sample_indices = [
        round(i * (total_frames - 1) / (SAMPLE_COUNT - 1))
        for i in range(SAMPLE_COUNT)
    ]

    thumbnails = []

    for index in sample_indices:

        cap.set(cv2.CAP_PROP_POS_FRAMES, index)

        ret, frame = cap.read()

        if not ret:
            print("Cannot read frame:", index)
            continue

        timestamp = index / fps

        # Resize while preserving aspect ratio
        thumb = cv2.resize(
            frame,
            (THUMB_WIDTH, THUMB_HEIGHT)
        )

        # Timestamp label
        label = f"Frame {index} | {timestamp:.2f}s"

        cv2.rectangle(
            thumb,
            (0, 0),
            (THUMB_WIDTH, 25),
            (0, 0, 0),
            -1
        )

        cv2.putText(
            thumb,
            label,
            (7, 18),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            1,
            cv2.LINE_AA
        )

        thumbnails.append(thumb)

    cap.release()

    # Build contact sheet
    rows = math.ceil(
        len(thumbnails) / COLUMNS
    )

    sheet = (
        255 * 
        __import__("numpy").ones(
            (
                rows * THUMB_HEIGHT,
                COLUMNS * THUMB_WIDTH,
                3
            ),
            dtype="uint8"
        )
    )

    for i, thumb in enumerate(thumbnails):

        row = i // COLUMNS
        col = i % COLUMNS

        y = row * THUMB_HEIGHT
        x = col * THUMB_WIDTH

        sheet[
            y:y + THUMB_HEIGHT,
            x:x + THUMB_WIDTH
        ] = thumb

    output_path = os.path.join(
        OUTPUT_DIR,
        name + "_contact_sheet.jpg"
    )

    cv2.imwrite(output_path, sheet)

    print("Contact sheet:", output_path)
    print("Successfully sampled:", len(thumbnails))

    print("\nFrame reading test:")

    cap = cv2.VideoCapture(path)

    for sec in [
        0,
        duration * 0.25,
        duration * 0.50,
        duration * 0.75,
        max(0, duration - 1)
    ]:

        cap.set(
            cv2.CAP_PROP_POS_MSEC,
            sec * 1000
        )

        ret, frame = cap.read()

        print(
            f"{sec:.2f}s:",
            "OK" if ret else "FAILED"
        )

    cap.release()


# =====================================================
# MAIN
# =====================================================

print("=" * 65)
print("CROSS-CAMERA REID VIDEO INSPECTION")
print("=" * 65)

print("Project:", BASE)
print("Output :", OUTPUT_DIR)

for name, candidates in VIDEO_FILES.items():

    path = find_video(candidates)

    if path is None:

        print("\nERROR: Cannot find video:", name)
        print("Checked:", candidates)
        continue

    inspect_video(name, path)

print("\n" + "=" * 65)
print("INSPECTION COMPLETED")
print("Output folder:", OUTPUT_DIR)
print("=" * 65)
