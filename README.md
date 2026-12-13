# Learner Concentration Assessment System

A computer-vision-based system that analyzes learner behavior from classroom camera footage, recognizes enrolled faces, records attendance, and presents session analytics on a real-time dashboard.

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
- Ultralytics YOLO, ByteTrack
- OpenCV
- InsightFace
- FastAPI, Uvicorn, Pydantic
- SQLite
- HTML, CSS, JavaScript
- FFmpeg (H.264 video encoding)

## Project Structure

```text
Master/
├── Backend/
│   ├── server.py              # API, database, WebSocket, Face ID, attendance
│   └── replay.py              # Replays processed observations to the backend
├── Frontend/
│   └── dashboard.html         # Web dashboard
├── Script/
│   ├── run_video_tracking.py  # Behavior detection and tracking
│   ├── seat_tracks.py         # Seat-position association
│   └── face_id.py             # Face enrollment and recognition
├── Models/                    # Fine-tuned behavior model
├── Data/scan/                 # Face enrollment videos
├── face_db/                   # Face embeddings and face crops
├── inference_out/             # Generated videos and CSV results
├── students.csv               # Student IDs and names
└── focus.db                   # Runtime SQLite database
```

The folder names above describe the expected layout. Adjust paths if your local checkout uses different directory names.

## Installation

Open PowerShell in the project directory:

```powershell
cd D:\DOANCHUYENNGANH\Master
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install fastapi uvicorn python-multipart opencv-python numpy insightface ultralytics torch pydantic
```

Install FFmpeg and ensure its `bin` directory is added to your system `PATH`. Verify the installation:

```powershell
ffmpeg -version
```

## Run the Dashboard

Start the backend:

```powershell
python Backend\server.py
```

Then open `http://127.0.0.1:8000` in your browser. The backend creates `focus.db` and the required tables if they do not already exist.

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
| `--max-seconds` | Maximum processing duration; `0` processes the full video |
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

**Using the dashboard:**

1. Open the dashboard and select **Face Enrollment**.
2. Enter the student's ID and full name.
3. Upload at least two clear face images taken from different angles or under different lighting.
4. Submit the enrollment form.

**Using enrollment videos:**

Place each student's video in `Data\scan\` and run:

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

With the backend running, open another terminal:

```powershell
python Backend\replay.py --obs inference_out\ClassData_observations.csv --speed 10
```

| Argument | Description |
|---|---|
| `--speed 0` | Send data as fast as possible |
| `--speed 10` | Replay at 10 times the original speed |
| `--name` | Class session name |
| `--url` | Backend URL |

The replay script automatically looks for the matching `ClassData_tracking.mp4` file.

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

Do not commit real face data or student videos without proper authorization and consent.

## Limitations

- Face recognition may be less accurate when faces are distant, turned, occluded, or poorly lit.
- A `track_id` may change when a learner is occluded. Seat association and Face ID help reduce this issue.
- The current dashboard is primarily designed for a single camera and classroom.
- Concentration metrics reflect visible camera observations and do not fully represent a learner's psychological state.
- The detection model should be evaluated on real-world footage from each classroom.

## Troubleshooting

**Tracking video is not displayed**
- Check that `inference_out/<video_name>_tracking.mp4` exists.
- Confirm that the video uses H.264 encoding.
- Press `Ctrl + F5` to clear the browser cache.

**Face recognition fails**
- Use clear, well-lit images.
- Avoid very small images or faces with the eyes, nose, or mouth obscured.
- Provide at least two images from different angles.

**Backend does not start**

```powershell
python -m pip install fastapi uvicorn python-multipart opencv-python numpy insightface
netstat -ano | findstr :8000
```
