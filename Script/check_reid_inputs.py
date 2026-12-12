
from pathlib import Path
import pandas as pd

BASE = Path(r"D:\DOANCHUYENNGANH\Master")

CAMERAS = {
    "CAMERA 1 - FACEID": BASE / "Output" / "tracking" / "faceid",
    "CAMERA 2 - CLASSROOM": BASE / "Output" / "tracking" / "classroom"
}

for name, folder in CAMERAS.items():

    print("\n" + "=" * 60)
    print(name)
    print("=" * 60)

    video = folder / "tracked.mp4"
    csv_file = folder / "tracks.csv"

    print("Video:", video.exists())
    print("CSV:", csv_file.exists())

    if not video.exists() or not csv_file.exists():
        print("ERROR: Missing tracking output!")
        continue

    df = pd.read_csv(csv_file)

    required = [
        "frame", "timestamp", "track_id",
        "confidence", "x1", "y1", "x2", "y2"
    ]

    missing = [c for c in required if c not in df.columns]

    if missing:
        print("Missing columns:", missing)
        continue

    print("Total detections:", len(df))
    print("Unique IDs:", df["track_id"].nunique())
    print("Total frames:", df["frame"].nunique())

    print("\nTrack statistics:")
    stats = df.groupby("track_id").agg(
        detections=("frame", "count"),
        first_frame=("frame", "min"),
        last_frame=("frame", "max"),
        avg_conf=("confidence", "mean")
    )

    print(stats.to_string())

print("\nCHECK COMPLETED")
