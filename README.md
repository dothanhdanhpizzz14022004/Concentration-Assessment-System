# Learner Concentration Assessment System

A computer-vision-based system that analyzes learner behavior from classroom video, recognizes enrolled faces, records attendance, and presents session analytics on a real-time dashboard.

## Features

- Detects five behavior classes: `focus`, `head_down`, `phone`, `look_away`, and `standing`.
- Detects and tracks learners using YOLO and ByteTrack.
- Associates observations with classroom seat positions.
- Performs face enrollment and recognition using InsightFace / ArcFace embeddings.
- Supports image-based entrance attendance.
- Stores time-stamped behavior observations and session data in SQLite.
- Calculates concentration rate, distraction count, and total distraction duration.
- Visualizes tracking video, face thumbnails, behavior distribution, and time-series charts.
- Streams dashboard updates through WebSocket.

## Tech Stack

- Python 3.10+
- Ultralytics YOLO, ByteTrack, OpenCV, InsightFace
- FastAPI, Uvicorn, Pydantic, SQLAlchemy, Alembic
- SQLite
- React, TypeScript, Vite
- FFmpeg for H.264 video encoding

## Project Structure

```text
Master/
├── Backend/
│   ├── server.py              # Compatible API entry point
│   ├── manage_database.py     # Database backup, restore, and upgrades
│   ├── alembic/               # SQLite migration history
│   ├── app/
│   │   ├── api/routers/       # REST API, dashboard, and WebSocket routes
│   │   ├── core/              # Configuration, database, backup, and logging
│   │   ├── models.py          # ORM models and data constraints
│   │   ├── schemas/           # Request and response schemas
│   │   └── services/          # Face ID, session, and evaluation logic
│   ├── tests/                 # Backend regression and integration tests
│   └── replay.py              # Replays processed observations to the backend
├── Frontend/
│   ├── dashboard.html         # Legacy dashboard fallback
│   ├── src/
│   │   ├── components/        # KPI, charts, tables, and dialogs
│   │   ├── hooks/             # WebSocket snapshots and attendance
│   │   ├── pages/             # Dashboard page
│   │   ├── services/          # REST API and WebSocket clients
│   │   └── types/             # API data types
│   ├── package.json
│   └── vite.config.ts
├── Script/
│   ├── run_video_tracking.py  # Behavior detection, tracking, and video output
│   ├── seat_tracks.py         # Associates detections with seats
│   └── face_id.py             # Face enrollment and recognition
├── Models/                    # Fine-tuned behavior model
├── Data/scan/                 # Source videos for face enrollment
├── face_db/                   # Face gallery and generated crops
├── inference_out/             # Generated videos and CSV results
├── students.csv               # Student IDs and names
└── focus.db                   # Runtime SQLite database
```

The tree above describes the expected layout. Runtime data may be stored outside the repository by configuring the environment variables described below.

## Installation

Open PowerShell in the repository directory:

```powershell
cd D:\DOANCHUYENNGANH\Master
```

Create and activate a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Install backend and AI dependencies:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

To run backend tests, install the development dependencies:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest Backend\tests -q
```

The frontend requires Node.js `^20.19.0` or `>=22.12.0` and npm. Install dependencies from the lockfile and run its tests/build:

```powershell
cd Frontend
npm ci
npm test
npm run build
cd ..
```

`npm run build` runs the TypeScript check before writing the production bundle to `Frontend\dist`.

Install FFmpeg and add its `bin` directory to `PATH` if it is not already available. Verify it with:

```powershell
ffmpeg -version
```

## Database Setup and Safety

Before the first backend start, create a verified backup and upgrade the configured database schema:

```powershell
python -m Backend.manage_database upgrade
```

The command creates and verifies a SQLite backup before upgrading an existing database. The backend refuses to start if the database has not been upgraded to the current Alembic revision.

Create a backup manually:

```powershell
python -m Backend.manage_database backup
```

Restore a backup to a new path; restore does not overwrite an existing database:

```powershell
python -m Backend.manage_database restore --backup "D:\path\to\focus_backup.sqlite3" --destination "D:\path\to\focus-restored.db"
```

Set `CONCENTRATION_DATABASE` to the restored file before starting the backend. The default data location is under the repository root. You can override paths with `CONCENTRATION_ROOT`, `CONCENTRATION_DATABASE`, `CONCENTRATION_FACE_CROPS`, `CONCENTRATION_VIDEO_DIR`, `CONCENTRATION_GALLERY`, and `CONCENTRATION_STUDENTS_CSV`.

For integration tests or database upgrades, use a copy of the database and test data. Do not run migrations against the only copy of real runtime data.

## Run the Dashboard

### Production build served by the backend

Build the React frontend before starting the backend:

```powershell
cd Frontend
npm ci
npm run build
cd ..
```

Start the backend:

```powershell
python Backend\server.py
```

Open `http://127.0.0.1:8000` in a browser. The backend serves the React build at `/` and its assets under `/assets/`. If the React build is not present, it serves the legacy `Frontend\dashboard.html` fallback.

### Vite development server

Keep the backend running in Terminal 1. In Terminal 2, run:

```powershell
cd Frontend
npm run dev
```

Open the URL printed by Vite (by default, `http://localhost:5173`). In development, Vite proxies `/api` and `/ws` to the backend. Set `VITE_API_PROXY_TARGET` to use a different backend origin. Set `VITE_API_BASE_URL` only when the frontend must call an API on a separate origin. Do not put credentials in `VITE_*` variables; their values are included in the frontend bundle.

## Process a Classroom Video

Run detection and tracking:

```powershell
python Script\run_video_tracking.py --video "D:\DOANCHUYENNGANH\Master\Data\ClassData.mp4" --fps 5 --conf 0.3
```

Common arguments:

| Argument | Description |
|---|---|
| `--fps` | Number of frames processed per second |
| `--conf` | Detection confidence threshold |
| `--imgsz` | Model input image size |
| `--max-seconds` | Maximum duration to process; `0` processes the full video |
| `--hd-seconds` | Minimum duration for confirming a head-down event |
| `--hd-gap` | Allowed gap within a head-down event |
| `--no-video` | Export CSV files without generating a video |

Results are written to `inference_out/`:

- `*_tracking.mp4` — annotated tracking video encoded in H.264.
- `*_observations.csv` — frame-level behavior observations.
- `*_head_down_events.csv` — confirmed head-down events.

## Seat Association

```powershell
python Script\seat_tracks.py --obs inference_out\ClassData_observations.csv --video Data\ClassData.mp4
```

Outputs include `*_seats_summary.csv`, `*_seats_segments.csv`, and `*_seats.jpg`.

## Face Enrollment and Recognition

### Using the dashboard

1. Open the dashboard and select **Face Enrollment**.
2. Enter the student's ID and full name.
3. Upload at least two clear face images taken from different angles or under different lighting.
4. Submit the enrollment form.

### Using enrollment videos

Place each learner's video in `Data\scan\` and run:

```powershell
python Script\face_id.py --crops-only
```

This generates `face_db/gallery.npz` and face crops in `face_db/crops/`.

To assign identities to classroom observations:

```powershell
python Script\face_id.py --obs inference_out\ClassData_observations.csv --video Data\ClassData.mp4
```

The identity results are saved to `inference_out/ClassData_identity.csv`.

## Replay Results on the Dashboard

With the backend running, open another terminal and run:

```powershell
python Backend\replay.py --obs inference_out\ClassData_observations.csv --speed 10
```

| Argument | Description |
|---|---|
| `--speed 0` | Send data as fast as possible |
| `--speed 10` | Replay at 10 times the original speed |
| `--name` | Class session name |
| `--url` | Backend URL |
| `--checkpoint` | Checkpoint path; by default it is stored next to the observations CSV |
| `--resume` | Resume an interrupted replay from its checkpoint |

The checkpoint is updated after each packet. If the backend is temporarily unavailable, replay stops and preserves the checkpoint. Restart it with the same CSV and `--resume` to continue. Keep the observations and identity CSV files unchanged when resuming. The replay script looks for the matching `ClassData_tracking.mp4` and displays it on the dashboard.

## Entrance Attendance

1. Open the dashboard and select **Entrance Attendance**.
2. Upload the learner's face image.
3. The system compares its embedding with enrolled identities and records the first attendance event for the current session.

An attendance match is accepted only if the similarity score is at least `0.40` and the distance from the second-best match is at least `0.05`.

## Concentration Assessment

The concentration rate is calculated as:

```text
Concentration Rate = (Focus Duration / Total Observed Duration) × 100%
```

A learner is considered to have sufficient observation data when the observed duration is at least 50% of the total session duration.

A `head_down` event is confirmed only if it lasts for at least 2 seconds. Shorter events are treated as `focus` to reduce noise.

## Main API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Dashboard |
| `GET` | `/api/students` | List students |
| `POST` | `/api/students` | Enroll a face |
| `POST` | `/api/attendance/door` | Record entrance attendance |
| `GET` | `/api/sessions/{sid}/attendance` | Get session attendance |
| `POST` | `/api/sessions` | Create a session |
| `POST` | `/api/sessions/{sid}/packets` | Submit behavior observations |
| `GET` | `/api/sessions/{sid}` | Get session summary |
| `GET` | `/api/sessions/{sid}/students/{key}` | Get student details |
| `GET` | `/api/sessions/{sid}/video` | Retrieve tracking video |
| `WebSocket` | `/ws` | Receive real-time dashboard updates |

## Files to Exclude from Git

The following files are generated at runtime or may contain personal data:

```text
focus.db
face_db/crops/
inference_out/
Output/
runs/
Frames/
*.mp4
*.jpg
*.png
*.pt
*.zip
__pycache__/
```

Do not commit real face data or learner videos without proper authorization and consent.

## Limitations

- Face recognition may be less accurate when faces are distant, turned, occluded, or poorly lit.
- A `track_id` may change when a learner is occluded. Seat association and Face ID help reduce this issue.
- The dashboard is primarily designed for a single camera and classroom.
- Concentration metrics reflect visible camera observations and do not fully represent a learner's psychological state.
- The detection model should be evaluated on real-world footage from each classroom.

## Troubleshooting

### Tracking video is not displayed

- Check that `inference_out/<video_name>_tracking.mp4` exists.
- Confirm that the video uses H.264 encoding.
- Press `Ctrl + F5` to clear the browser cache.

### Face recognition fails

- Use clear, well-lit images.
- Avoid very small images or faces with the eyes, nose, or mouth obscured.
- Provide at least two images from different angles.

### Backend does not start

Confirm that the database has been migrated with `python -m Backend.manage_database upgrade`, then check whether port 8000 is already in use:

```powershell
netstat -ano | findstr :8000
```
