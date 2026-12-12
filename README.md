# Concentration Assessment System

An AI-powered classroom monitoring system designed to analyze student behavior and assess concentration levels using computer vision techniques.

## 1. Project Overview

The **Concentration Assessment System** aims to support classroom monitoring by detecting and analyzing student behaviors through camera streams.

The system uses computer vision and deep learning models to identify behaviors that may indicate whether a student is focused or distracted. The collected information can then be processed to generate concentration statistics and visualized through a monitoring dashboard.

The project is designed with a multi-room architecture, allowing the system to monitor multiple classrooms independently.

## 2. Main Features

- **Student Behavior Detection:** Detects student behaviors from video streams.
- **Face Identification:** Supports identifying students through facial recognition.
- **Behavior Tracking:** Tracks detected students across video frames.
- **Concentration Assessment:** Analyzes behavioral data to estimate student concentration.
- **Multi-room Monitoring:** Supports monitoring multiple classrooms.
- **Dashboard Visualization:** Displays monitoring information and concentration statistics.

## 3. Supported Behavior Classes

| Class ID | Behavior | Description |
|---|---|---|
| 0 | Focus | Student appears to be paying attention. |
| 1 | Head Down | Student is looking down or putting their head down. |
| 2 | Phone Usage | Student is using a mobile phone. |
| 3 | Look Away | Student is looking away from the learning area. |
| 4 | Standing | Student is standing instead of sitting. |

## 4. System Architecture

The proposed system follows this processing pipeline:

```text
Classroom Camera
       |
       v
Video Stream Input
       |
       v
Student Behavior Detection
          (YOLO)
       |
       v
Face Identification
       |
       v
Student Tracking
       |
       v
Backend / API
       |
       v
Database
       |
       v
Concentration Assessment
       |
       v
Monitoring Dashboard
```

Each classroom can be associated with a camera and a room identifier. The backend processes incoming behavioral events and stores relevant information for further analysis.

## 5. Technology Stack

The following technologies are considered for the project:

| Component | Technology |
|---|---|
| Programming Language | Python |
| Object Detection | YOLO |
| Computer Vision | OpenCV |
| Face Recognition | InsightFace |
| Object Tracking | ByteTrack / BoT-SORT |
| Backend | FastAPI |
| Database | PostgreSQL / SQLite |
| Dashboard | Streamlit / React |
| Video Input | RTSP / OpenCV / FFmpeg |

*Note: This table describes the intended technology stack. The actual implementation may vary depending on the development stage.*

## 6. Installation

### 6.1. Prerequisites

Before running the project, make sure the following software is installed:

- Python 3.10 or later (use the version supported by the project's dependencies).
- Git.
- pip.
- A code editor such as Visual Studio Code.
- NVIDIA GPU and CUDA (optional, recommended for accelerated model inference).

### 6.2. Clone the Repository

```bash
git clone https://github.com/dothanhdanhpizzz14022004/Concentration-Assessment-System.git
```

Navigate to the project directory:

```bash
cd Concentration-Assessment-System
```

### 6.3. Create a Virtual Environment

```bash
python -m venv venv
```

Activate the virtual environment.

**Windows PowerShell:**

```powershell
.\venv\Scripts\Activate.ps1
```

**Windows CMD:**

```cmd
venv\Scripts\activate.bat
```

### 6.4. Install Dependencies

If the repository contains a `requirements.txt` file, install the required packages:

```bash
pip install -r requirements.txt
```

Otherwise, install the dependencies according to the project's implementation.

## 7. Usage

The general workflow for using the system is described below.

### Step 1: Prepare the Input

Prepare a video source for analysis. The system is intended to support:

- A local video file.
- A camera connected to the computer.
- An RTSP camera stream.

For an RTSP camera, configure the stream URL in the project's configuration file or environment variables.

### Step 2: Prepare the AI Models

Make sure the required model weights are available in the expected model directory.

For example:

```text
Models/
├── behavior_detection.pt
└── face_recognition/
```

The actual model filenames and directory structure should match the implementation.

### Step 3: Configure the System

Configure the necessary settings, such as:

- Camera source or RTSP URL.
- Room ID and camera ID.
- Model weight paths.
- Database connection.
- Backend and dashboard settings.

Do not upload passwords, API keys, or other sensitive credentials to GitHub. Use environment variables or a local `.env` file instead.

### Step 4: Run the Application

Start the system using the entry point provided by the repository.

For example, if the project uses a Python entry script:

```bash
python main.py
```

If the project separates its components, start the corresponding services individually:

1. Start the behavior detection and tracking module.
2. Start the backend API.
3. Start the dashboard.

Example for a FastAPI backend:

```bash
uvicorn main:app --reload
```

Example for a Streamlit dashboard:

```bash
streamlit run dashboard.py
```

*The commands above are examples. Use the actual entry-point filenames and commands provided by the project.*

### Step 5: Monitor Student Behaviors

Once the application is running:

1. Connect the camera or provide a video source.
2. Select or configure the classroom.
3. Start video processing.
4. Observe the detected student behaviors.
5. Review the collected data and concentration statistics on the dashboard.

## 8. Project Development Plan

The project is organized into two development stages.

### Semester 1: Core System Development

- Research and define system requirements.
- Collect and prepare the student behavior dataset.
- Annotate and organize training data.
- Train and evaluate the YOLO-based behavior detection model.
- Integrate face identification and student tracking.
- Develop the backend and database.
- Implement the initial monitoring dashboard.
- Integrate the main system components.

### Semester 2: System Improvement and Edge Computing Study

- Improve behavior detection accuracy.
- Evaluate system performance under different conditions.
- Optimize video processing and inference performance.
- Study the feasibility of deploying the system on edge devices.
- Evaluate processing speed, latency, and resource consumption.
- Complete system testing and documentation.

## 9. Project Scope

The project focuses on developing a computer vision-based student behavior monitoring and concentration assessment system.

The main scope includes:

- Video-based student behavior detection.
- Student identification and tracking.
- Behavioral data storage and analysis.
- Classroom-level monitoring.
- Concentration assessment and visualization.
- Preliminary research on edge computing deployment.

The edge computing stage focuses on feasibility evaluation and performance analysis rather than assuming a fully deployed hardware system.

## 10. Project Information

| Item | Description |
|---|---|
| Project Name | Concentration Assessment System |
| Project Type | Computer Vision / Artificial Intelligence |
| Team Size | 1 |
| Development Approach | Individual Project |
| Main Domain | AI-powered Classroom Monitoring |

## 11. Author

**Developed by:** `dothanhdanhpizzz14022004`

GitHub: [https://github.com/dothanhdanhpizzz14022004](https://github.com/dothanhdanhpizzz14022004)

## 12. License

This project is developed for academic and research purposes.
