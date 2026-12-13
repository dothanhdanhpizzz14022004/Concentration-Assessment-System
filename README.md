# Hệ thống đánh giá mức độ tập trung của người học

Hệ thống sử dụng camera/video để phát hiện hành vi của người học, nhận diện khuôn mặt, lưu hồ sơ theo từng buổi và hiển thị kết quả trên dashboard thời gian thực.

## Tính năng

- Phát hiện 5 hành vi: `focus`, `head_down`, `phone`, `look_away`, `standing`.
- Theo dõi người bằng YOLO + ByteTrack và gán quan sát theo vị trí ghế.
- Nhận diện khuôn mặt bằng InsightFace/ArcFace embedding.
- Đăng ký khuôn mặt từ nhiều ảnh.
- Điểm danh qua cửa bằng ảnh khuôn mặt.
- Lưu hành vi theo thời gian vào SQLite.
- Tính tỉ lệ tập trung, số lần và tổng thời gian mất tập trung.
- Hiển thị video tracking, ảnh khuôn mặt, phân bố hành vi và biểu đồ đường theo thời gian.
- Cập nhật dashboard qua WebSocket.

## Công nghệ

- Python 3.10 trở lên
- YOLO/Ultralytics
- OpenCV
- InsightFace
- FastAPI, Uvicorn, Pydantic
- SQLite
- React, TypeScript, Vite
- HTML/CSS
- FFmpeg để chuyển video sang H.264

## Cấu trúc thư mục

```text
Master/
├── Backend/
│   ├── server.py          # Entry point tương thích
│   ├── manage_database.py # Backup, restore và nâng cấp schema
│   ├── alembic/           # Lịch sử migration SQLite
│   ├── app/
│   │   ├── api/routers/   # REST API, dashboard và WebSocket
│   │   ├── core/          # Cấu hình, SQLAlchemy, backup và logging
│   │   ├── models.py      # ORM models và ràng buộc dữ liệu
│   │   ├── schemas/       # Request models
│   │   └── services/      # Face ID, session và evaluation
│   ├── tests/             # Backend regression tests
│   └── replay.py          # Gửi kết quả video vào backend
├── Frontend/
│   ├── dashboard.html     # Dashboard HTML cũ, giữ làm fallback
│   ├── src/
│   │   ├── components/    # KPI, biểu đồ, bảng và các dialog
│   │   ├── hooks/         # Snapshot WebSocket và attendance
│   │   ├── pages/         # Dashboard
│   │   ├── services/      # REST API và WebSocket
│   │   └── types/         # Kiểu dữ liệu API
│   ├── package.json
│   └── vite.config.ts
├── Script/
│   ├── run_video_tracking.py  # Detection + tracking + video output
│   ├── seat_tracks.py         # Gán detection theo ghế
│   └── face_id.py             # Enrollment và nhận diện khuôn mặt
├── Models/
│   └── new_11s.pt         # Model hành vi đã fine-tune
├── Data/
│   └── scan/              # Video đăng ký khuôn mặt ban đầu
├── face_db/
│   ├── gallery.npz        # Embedding khuôn mặt
│   └── crops/             # Ảnh crop hiển thị trên dashboard
├── inference_out/         # Video/CSV sinh ra khi xử lý
├── students.csv           # Danh sách mã sinh viên và họ tên
└── focus.db               # Dữ liệu runtime
```

## Cài đặt

Mở terminal tại thư mục repo:

```powershell
cd D:\DOANCHUYENNGANH\Master
```

Tạo môi trường ảo:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Cài thư viện:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Để chạy backend tests:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest Backend\tests -q
```

Frontend cần Node.js `^20.19.0` hoặc `>=22.12.0` và npm. Cài dependencies từ lockfile:

```powershell
cd Frontend
npm ci
npm test
npm run build
cd ..
```

`npm run build` cũng chạy TypeScript type-check trước khi tạo `Frontend\dist`.

Kiểm tra FFmpeg:

```powershell
ffmpeg -version
```

Nếu chưa có FFmpeg, cài đặt FFmpeg và thêm thư mục `bin` vào biến môi trường `PATH`.

## Chạy dashboard

### Chạy production build qua backend

Tạo frontend build trước khi khởi động backend:

```powershell
cd Frontend
npm ci
npm run build
cd ..
```

Terminal backend:

```powershell
python Backend\server.py
```

Backend phục vụ build React tại `/` và các asset trong `/assets/`. Nếu chưa có build,
backend vẫn phục vụ `Frontend\dashboard.html` cũ. Sau khi xác nhận build React hoạt động,
có thể giữ file fallback để rollback dễ dàng.

Mở trình duyệt tại:

```text
http://127.0.0.1:8000
```

### Chạy Vite dev server

Giữ backend đang chạy ở Terminal 1, rồi chạy ở Terminal 2:

```powershell
cd Frontend
npm run dev
```

Mở URL được Vite hiển thị (mặc định `http://localhost:5173`). Trong dev, Vite proxy chuyển
`/api` và `/ws` đến backend. Có thể đặt `VITE_API_PROXY_TARGET` thành origin backend khác;
`VITE_API_BASE_URL` chỉ cần đặt khi frontend gọi backend ở origin riêng. Không đặt credentials
trong biến `VITE_*` vì các giá trị này được đóng gói vào frontend.

Trước lần chạy đầu tiên, tạo schema và nâng cấp cơ sở dữ liệu bằng lệnh:

```powershell
python -m Backend.manage_database upgrade
```

Lệnh này tự tạo bản sao lưu SQLite đã kiểm tra trước khi nâng cấp cơ sở dữ liệu hiện có.
Backend từ chối khởi động nếu revision chưa được nâng cấp. Để tạo bản sao lưu thủ công:

```powershell
python -m Backend.manage_database backup
```

Khôi phục luôn ghi ra một đường dẫn mới, không ghi đè cơ sở dữ liệu hiện có:

```powershell
python -m Backend.manage_database restore --backup "D:\path\to\focus_backup.sqlite3" --destination "D:\path\to\focus-restored.db"
```

Sau đó đặt `CONCENTRATION_DATABASE` trỏ tới file đã khôi phục trước khi chạy backend.
Đường dẫn dữ liệu mặc định nằm trong thư mục repository; có thể ghi đè bằng biến môi trường
`CONCENTRATION_ROOT`, `CONCENTRATION_DATABASE`, `CONCENTRATION_FACE_CROPS`,
`CONCENTRATION_VIDEO_DIR`, `CONCENTRATION_GALLERY` và `CONCENTRATION_STUDENTS_CSV`.

## Xử lý video

Chạy tracking trên video:

```powershell
python Script\run_video_tracking.py --video "D:\DOANCHUYENNGANH\Master\Data\ClassData.mp4" --fps 5 --conf 0.3
```

Các tham số thường dùng:

```text
--fps          Số khung xử lý mỗi giây
--conf         Ngưỡng confidence
--imgsz        Kích thước ảnh đầu vào model
--max-seconds  Chỉ xử lý N giây đầu; 0 là toàn bộ video
--hd-seconds   Thời gian tối thiểu để xác nhận cúi đầu
--hd-gap       Khoảng gián đoạn cho phép trong một đoạn cúi đầu
--no-video     Chỉ xuất CSV, không tạo video
```

Kết quả được lưu trong `inference_out/`:

- `*_tracking.mp4`: video đã vẽ box và H.264.
- `*_observations.csv`: quan sát từng khung.
- `*_head_down_events.csv`: các đoạn cúi đầu đã xác nhận.

## Gán vị trí ghế

```powershell
python Script\seat_tracks.py --obs inference_out\ClassData_observations.csv --video Data\ClassData.mp4
```

Kết quả:

- `*_seats_summary.csv`
- `*_seats_segments.csv`
- `*_seats.jpg`

## Đăng ký khuôn mặt

### Cách 1: Qua dashboard

1. Mở dashboard.
2. Chọn **Đăng ký khuôn mặt**.
3. Nhập mã sinh viên và họ tên.
4. Chọn ít nhất 2 ảnh rõ mặt, khác góc hoặc ánh sáng.
5. Nhấn **Đăng ký**.

### Cách 2: Từ video đăng ký

Đặt video của từng sinh viên trong `Data\scan\`, sau đó chạy:

```powershell
python Script\face_id.py --crops-only
```

Lệnh này tạo `face_db/gallery.npz` và ảnh crop trong `face_db/crops/`.

Để gán danh tính cho video lớp:

```powershell
python Script\face_id.py --obs inference_out\ClassData_observations.csv --video Data\ClassData.mp4
```

Kết quả là `inference_out/ClassData_identity.csv`.

## Replay dữ liệu lên dashboard

Terminal 2, khi backend đang chạy:

```powershell
python Backend\replay.py --obs inference_out\ClassData_observations.csv --speed 10
```

Tham số:

```text
--speed 0    Gửi dữ liệu nhanh nhất
--speed 10   Replay nhanh gấp 10 lần
--name       Tên buổi học
--url        URL backend
--checkpoint Đường dẫn checkpoint (mặc định nằm cạnh CSV quan sát)
--resume     Tiếp tục phiên bị gián đoạn từ checkpoint
```

Checkpoint được cập nhật sau mỗi packet. Nếu backend tạm thời không khả dụng, lệnh sẽ
dừng và giữ checkpoint; khởi chạy lại với cùng CSV bằng `--resume` để tiếp tục an toàn.
CSV quan sát và identity phải giữ nguyên. `replay.py` tự tìm video
`ClassData_tracking.mp4` tương ứng và hiển thị trên dashboard.

## Điểm danh qua cửa

1. Mở dashboard.
2. Chọn **Điểm danh qua cửa**.
3. Tải ảnh khuôn mặt người học.
4. Hệ thống đối chiếu embedding và ghi lần điểm danh đầu tiên cho buổi hiện tại.

Điểm danh chỉ được xác nhận khi:

- Độ tương đồng tối thiểu là `0.40`.
- Khoảng cách với người thứ hai tối thiểu là `0.05`.

## Công thức đánh giá

Tỉ lệ tập trung của một sinh viên:

```text
Tỉ lệ tập trung =
thời gian focus / tổng thời gian được quan sát × 100%
```

Một sinh viên được coi là đủ dữ liệu khi thời gian quan sát đạt ít nhất 50% thời lượng buổi.

Hành vi `head_down` chỉ được xác nhận khi kéo dài ít nhất 2 giây. Hành vi ngắn hơn được xem là `focus` để giảm nhiễu.

## API chính

| Method | Endpoint | Chức năng |
|---|---|---|
| `GET` | `/` | Dashboard |
| `GET` | `/api/students` | Danh sách sinh viên |
| `POST` | `/api/students` | Đăng ký khuôn mặt |
| `POST` | `/api/attendance/door` | Điểm danh qua cửa |
| `GET` | `/api/sessions/{sid}/attendance` | Danh sách điểm danh |
| `POST` | `/api/sessions` | Tạo buổi học |
| `POST` | `/api/sessions/{sid}/packets` | Gửi quan sát hành vi |
| `GET` | `/api/sessions/{sid}` | Lấy tổng hợp buổi học |
| `GET` | `/api/sessions/{sid}/students/{key}` | Chi tiết sinh viên |
| `GET` | `/api/sessions/{sid}/video` | Lấy video tracking |
| `WebSocket` | `/ws` | Cập nhật dashboard realtime |

## Dữ liệu không nên commit

Các file sau được sinh ra trong quá trình chạy hoặc chứa dữ liệu cá nhân:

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

Không commit dữ liệu khuôn mặt thật hoặc video sinh viên nếu chưa được cấp phép.

## Giới hạn

- Face ID giảm độ chính xác khi khuôn mặt xa camera, nghiêng, che khuất hoặc ánh sáng yếu.
- `track_id` có thể đổi khi người bị che khuất; hệ thống sử dụng vị trí ghế và Face ID để giảm ảnh hưởng.
- Dashboard hiện phù hợp cho một camera/phòng trong phạm vi học kỳ 1.
- Chỉ số tập trung dựa trên camera và hành vi quan sát được, không đại diện đầy đủ cho mức tập trung tâm lý.
- Model cần được đánh giá lại trên dữ liệu thực tế của từng phòng.

## Khắc phục sự cố

### Video không hiển thị

- Kiểm tra file `inference_out/<ten_video>_tracking.mp4`.
- Đảm bảo video dùng codec H.264.
- Nhấn `Ctrl + F5` để xóa cache trình duyệt.

### Không nhận diện được khuôn mặt

- Chọn ảnh rõ mặt, đủ sáng.
- Không dùng ảnh quá nhỏ hoặc bị che mắt/mũi/mồm.
- Chọn ít nhất 2 ảnh với góc chụp khác nhau.

### Backend không khởi động

```powershell
python -m pip install fastapi uvicorn python-multipart opencv-python numpy insightface
```

Kiểm tra port 8000:

```powershell
netstat -ano | findstr :8000
```
