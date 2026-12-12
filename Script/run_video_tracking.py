"""
Chạy model hành vi + tracking trên video lớp học.
- Box viền mỏng, màu theo hành vi.
- head_down chỉ được xác nhận khi cùng một người (cùng track_id) giữ tư thế liên tục đủ N giây (mặc định 2 giây).
  Trong lúc chưa đủ thời gian, người đó hiển thị như focus kèm bộ đếm [hd x.xs].
- Xuất: video có vẽ box, CSV từng phát hiện (observations), CSV các sự kiện head_down đã xác nhận.

Ví dụ:
  python run_video_tracking.py --video "D:\\DOANCHUYENNGANH\\Master\\Data\\class2-001.mp4" --max-seconds 120
  python run_video_tracking.py --video ... --fps 5 --conf 0.3 --hd-seconds 2 --hd-gap 0.6
"""
import os
import csv
import time
import shutil
import tempfile
import argparse
import subprocess
import cv2
import torch
from ultralytics import YOLO

BASE = r"D:\DOANCHUYENNGANH\Master"
DEFAULT_WEIGHTS = os.path.join(BASE, "models", "new_11s.pt")
OUT_DIR = os.path.join(BASE, "inference_out")

CLASS_NAMES = ["focus", "head_down", "phone", "look_away", "standing"]
COLORS = {                    # BGR
    0: (80, 200, 80),         # focus: xanh lá
    1: (0, 140, 255),         # head_down: cam
    2: (60, 60, 230),         # phone: đỏ
    3: (230, 160, 50),        # look_away: xanh dương
    4: (200, 80, 200),        # standing: tím
}
HD = 1


class Track:
    """Trạng thái đếm thời gian head_down của một track."""
    __slots__ = ("start", "last", "confirmed")

    def __init__(self):
        self.start, self.last, self.confirmed = None, None, False


def close_event(tid, st, dt, events):
    if st.confirmed and st.start is not None:
        events.append((tid, st.start, st.last + dt))
    st.start, st.last, st.confirmed = None, None, False


def step(tid, st, t, is_hd, hd_seconds, gap, dt, events):
    """Cập nhật trạng thái theo khung hiện tại; trả về thời lượng head_down liên tục (giây)."""
    if is_hd:
        if st.start is None or (t - st.last) > gap:
            close_event(tid, st, dt, events)
            st.start = t
        st.last = t
        dur = t - st.start + dt
        if dur >= hd_seconds:
            st.confirmed = True
        return dur
    if st.start is not None and (t - st.last) > gap:
        close_event(tid, st, dt, events)
    return 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--weights", default=DEFAULT_WEIGHTS)
    ap.add_argument("--conf", type=float, default=0.30)
    ap.add_argument("--imgsz", type=int, default=1280)
    ap.add_argument("--fps", type=float, default=5.0, help="số khung xử lý mỗi giây video")
    ap.add_argument("--max-seconds", type=float, default=0, help="chỉ xử lý N giây đầu (0 = cả video)")
    ap.add_argument("--hd-seconds", type=float, default=2.0, help="head_down phải liên tục đủ bấy nhiêu giây mới xác nhận")
    ap.add_argument("--hd-gap", type=float, default=0.6, help="cho phép gián đoạn tối đa bấy nhiêu giây trong một đoạn head_down")
    ap.add_argument("--tracker", default="bytetrack.yaml")
    ap.add_argument("--thickness", type=int, default=1, help="độ dày viền box (1 = mỏng)")
    ap.add_argument("--no-video", action="store_true", help="chỉ xuất CSV, không ghi video")
    args = ap.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)
    cap = cv2.VideoCapture(args.video)
    if not cap.isOpened():
        raise SystemExit("Không mở được video. Kiểm tra đường dẫn và tên file.")
    vfps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    W = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    H = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    stride = max(1, round(vfps / args.fps))
    dt = stride / vfps                       # khoảng thời gian giữa hai khung được xử lý (giây)
    out_fps = vfps / stride
    gap = max(args.hd_gap, 1.5 * dt)         # khoảng gián đoạn phải lớn hơn một chu kỳ xử lý
    max_frames = int(args.max_seconds * vfps) if args.max_seconds > 0 else None
    device = 0 if torch.cuda.is_available() else "cpu"
    print(f"Video {W}x{H}, {vfps:.1f} fps, {total} khung | xử lý mỗi {stride} khung ({dt:.2f}s) | thiết bị {device}")
    print(f"Quy tắc head_down: liên tục {args.hd_seconds}s (cho phép gián đoạn {gap:.2f}s)")

    model = YOLO(args.weights)
    stem = os.path.splitext(os.path.basename(args.video))[0]
    out_video = os.path.join(OUT_DIR, stem + "_tracking.mp4")
    out_obs = os.path.join(OUT_DIR, stem + "_observations.csv")
    out_ev = os.path.join(OUT_DIR, stem + "_head_down_events.csv")
    tmp_video = os.path.join(tempfile.gettempdir(), "tracking_annotated_tmp.mp4")

    vw = None if args.no_video else cv2.VideoWriter(tmp_video, cv2.VideoWriter_fourcc(*"mp4v"), out_fps, (W, H))
    f_obs = open(out_obs, "w", newline="", encoding="utf-8-sig")
    wr = csv.writer(f_obs)
    wr.writerow(["frame_idx", "time_s", "track_id", "raw_class", "final_class", "confidence", "x1", "y1", "x2", "y2"])

    states, events, track_ids = {}, [], set()
    totals = [0] * len(CLASS_NAMES)
    idx, processed, t_infer = 0, 0, 0.0

    while True:
        if max_frames is not None and idx >= max_frames:
            break
        if not cap.grab():
            break
        if idx % stride == 0:
            ok, frame = cap.retrieve()
            if ok:
                t = idx / vfps
                t0 = time.time()
                r = model.track(source=frame, persist=True, tracker=args.tracker, conf=args.conf,
                                iou=0.6, agnostic_nms=True, imgsz=args.imgsz, device=device, verbose=False)[0]
                t_infer += time.time() - t0

                n = len(r.boxes)
                ids = r.boxes.id.int().tolist() if r.boxes.id is not None else [-1] * n
                frame_counts = [0] * len(CLASS_NAMES)
                for tid, cls, conf, xyxy in zip(ids, r.boxes.cls.tolist(), r.boxes.conf.tolist(), r.boxes.xyxy.tolist()):
                    c = int(cls)
                    dur, confirmed = 0.0, False
                    if tid >= 0:
                        track_ids.add(tid)
                        st = states.setdefault(tid, Track())
                        dur = step(tid, st, t, c == HD, args.hd_seconds, gap, dt, events)
                        confirmed = st.confirmed
                    if confirmed:
                        final = HD
                    elif c == HD:
                        final = 0                       # chưa đủ thời gian: coi như focus
                    else:
                        final = c
                    pending = (not confirmed) and c == HD
                    totals[final] += 1
                    frame_counts[final] += 1
                    x1, y1, x2, y2 = xyxy
                    wr.writerow([idx, round(t, 2), tid, CLASS_NAMES[c], CLASS_NAMES[final], round(conf, 3),
                                 round(x1), round(y1), round(x2), round(y2)])
                    if vw is not None:
                        col = COLORS[final]
                        cv2.rectangle(frame, (int(x1), int(y1)), (int(x2), int(y2)), col, args.thickness)
                        label = f"#{tid} {CLASS_NAMES[final]}" + (f" [hd {dur:.1f}s]" if pending else "")
                        cv2.putText(frame, label, (int(x1), max(int(y1) - 3, 10)),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, col, 1, cv2.LINE_AA)

                if vw is not None:
                    x = 20
                    for i, nm in enumerate(CLASS_NAMES):
                        txt = f"{nm}:{frame_counts[i]}"
                        cv2.putText(frame, txt, (x, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 3, cv2.LINE_AA)
                        cv2.putText(frame, txt, (x, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.7, COLORS[i], 1, cv2.LINE_AA)
                        x += 20 + 12 * len(txt)
                    vw.write(frame)
                processed += 1
                if processed % 50 == 0:
                    print(f"  đã xử lý {processed} khung (giây thứ {t:.0f})")
        idx += 1

    cap.release()
    f_obs.close()
    for tid, st in states.items():                 # đóng các sự kiện còn mở
        close_event(tid, st, dt, events)
    if vw is not None:
        vw.release()
        shutil.move(tmp_video, out_video)
        browser_video = os.path.join(tempfile.gettempdir(), "tracking_browser_tmp.mp4")
        subprocess.run([
            "ffmpeg", "-y", "-i", out_video,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-an", browser_video,
        ], check=True)
        os.replace(browser_video, out_video)

    with open(out_ev, "w", newline="", encoding="utf-8-sig") as f:
        w2 = csv.writer(f)
        w2.writerow(["track_id", "start_s", "end_s", "duration_s"])
        for tid, a, b in sorted(events, key=lambda e: e[1]):
            w2.writerow([tid, round(a, 2), round(b, 2), round(b - a, 2)])

    print("--------------------------------")
    print(f"Đã xử lý {processed} khung, trung bình {1000 * t_infer / max(processed, 1):.0f} ms mỗi khung")
    print(f"Số track_id khác nhau: {len(track_ids)}  (nếu lớn hơn nhiều số người thật: ID bị đổi nhiều)")
    print("Số box theo hành vi (sau quy tắc thời gian):")
    for i, nm in enumerate(CLASS_NAMES):
        print(f"  {nm:10s} {totals[i]}")
    print(f"Sự kiện head_down đã xác nhận: {len(events)}, tổng {sum(b - a for _, a, b in events):.1f} giây")
    if vw is not None:
        print("Video   :", out_video)
    print("Quan sát:", out_obs)
    print("Sự kiện :", out_ev)


if __name__ == "__main__":
    main()