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
- HTML/CSS/JavaScript
- FFmpeg để chuyển video sang H.264

## Cấu trúc thư mục

```text
Master/
├── Backend/
│   ├── server.py          # API, SQLite, WebSocket, Face ID, điểm danh
│   └── replay.py          # Gửi kết quả video vào backend
├── Frontend/
│   └── dashboard.html     # Giao diện dashboard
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
python -m pip install fastapi uvicorn python-multipart opencv-python numpy insightface ultralytics torch pydantic
```

Kiểm tra FFmpeg:

```powershell
ffmpeg -version
```

Nếu chưa có FFmpeg, cài đặt FFmpeg và thêm thư mục `bin` vào biến môi trường `PATH`.

## Chạy dashboard

Terminal 1:

```powershell
python Backend\server.py
```

Mở trình duyệt:

```text
http://127.0.0.1:8000
```

Backend tạo `focus.db` và các bảng dữ liệu nếu chưa tồn tại.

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
```

`replay.py` tự tìm video `ClassData_tracking.mp4` tương ứng và hiển thị trên dashboard.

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
