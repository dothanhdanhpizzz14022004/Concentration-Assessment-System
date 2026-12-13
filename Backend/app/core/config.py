import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    root_dir: Path
    database_path: Path
    face_crop_dir: Path
    video_dir: Path
    gallery_path: Path
    students_csv: Path

    @classmethod
    def from_environment(cls) -> "Settings":
        root_dir = Path(
            os.environ.get(
                "CONCENTRATION_ROOT",
                Path(__file__).resolve().parents[3],
            )
        ).resolve()
        return cls(
            root_dir=root_dir,
            database_path=Path(os.environ.get("CONCENTRATION_DATABASE", root_dir / "focus.db")),
            face_crop_dir=Path(os.environ.get("CONCENTRATION_FACE_CROPS", root_dir / "face_db" / "crops")),
            video_dir=Path(os.environ.get("CONCENTRATION_VIDEO_DIR", root_dir / "inference_out")),
            gallery_path=Path(os.environ.get("CONCENTRATION_GALLERY", root_dir / "face_db" / "gallery.npz")),
            students_csv=Path(os.environ.get("CONCENTRATION_STUDENTS_CSV", root_dir / "students.csv")),
        )
