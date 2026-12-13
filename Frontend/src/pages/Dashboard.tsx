import { useMemo, useState } from "react";

import AttendancePanel from "../components/AttendancePanel";
import BehaviorDistribution from "../components/BehaviorDistribution";
import DashboardOverview from "../components/DashboardOverview";
import DoorAttendanceDialog from "../components/DoorAttendanceDialog";
import FaceRegistrationDialog from "../components/FaceRegistrationDialog";
import InsufficientData from "../components/InsufficientData";
import StudentDetailDialog from "../components/StudentDetailDialog";
import StudentTable from "../components/StudentTable";
import VideoPlayer from "../components/VideoPlayer";
import { useAttendance } from "../hooks/useAttendance";
import { useDashboardSnapshot } from "../hooks/useDashboardSnapshot";
import type { ConnectionState } from "../types/dashboard";

const connectionLabels: Record<ConnectionState, string> = {
  connecting: "Đang kết nối…",
  connected: "Đã kết nối",
  reconnecting: "Mất kết nối, đang thử lại…",
  error: "Kết nối gặp lỗi",
};

function sessionStatus(status: string) {
  return status === "running" ? "đang chạy" : "đã kết thúc";
}

export default function Dashboard() {
  const { snapshot, connection, connectionError } = useDashboardSnapshot();
  const sessionId = snapshot?.session.id ?? null;
  const attendance = useAttendance(sessionId);
  const [registerOpen, setRegisterOpen] = useState(false);
  const [attendanceOpen, setAttendanceOpen] = useState(false);
  const [detailUrl, setDetailUrl] = useState<string | null>(null);
  const statusText = useMemo(
    () =>
      snapshot
        ? `Buổi ${snapshot.session.id}: ${snapshot.session.name} · ${sessionStatus(snapshot.session.status)}`
        : connectionLabels[connection],
    [connection, snapshot],
  );

  return (
    <main className="dashboard">
      <header className="page-header">
        <div>
          <p className="eyebrow">Bảng điều khiển</p>
          <h1>Đánh giá mức độ tập trung</h1>
          <p
            className={`connection-status connection-${connection}`}
            role={connection === "error" ? "alert" : "status"}
            title={connectionError || undefined}
          >
            <span className="connection-indicator" aria-hidden="true" />
            {statusText}
            {connectionError ? ` · ${connectionError}` : ""}
          </p>
        </div>
        <div className="toolbar">
          <button className="button button-secondary" onClick={() => setRegisterOpen(true)}>
            Đăng ký khuôn mặt
          </button>
          <button
            className="button"
            onClick={() => setAttendanceOpen(true)}
            disabled={sessionId === null}
            title={sessionId === null ? "Chờ dữ liệu buổi học" : undefined}
          >
            Điểm danh qua cửa
          </button>
        </div>
      </header>

      {snapshot ? (
        <>
          <div className="dashboard-grid">
            <section className="panel video-panel">
              <h2>Video đang xử lý</h2>
              <div className="video-wrap">
                <VideoPlayer videoUrl={snapshot.session.video_url} />
              </div>
            </section>
            <div className="overview-column">
              <DashboardOverview snapshot={snapshot} />
              <BehaviorDistribution durations={snapshot.behavior_seconds} />
            </div>
          </div>
          <StudentTable
            students={snapshot.students}
            sessionDuration={snapshot.session.duration}
            onSelectStudent={setDetailUrl}
          />
          <InsufficientData students={snapshot.students} />
          <AttendancePanel
            records={attendance.records}
            loading={attendance.loading}
            error={attendance.error}
          />
        </>
      ) : (
        <section className="panel waiting-panel" aria-live="polite">
          <h2>{connection === "error" ? "Không thể kết nối máy chủ" : "Đang chờ dữ liệu buổi học"}</h2>
          <p className="hint">
            {connectionError ||
              "Dashboard sẽ hiển thị video, thống kê và danh sách sinh viên khi nhận snapshot từ máy chủ."}
          </p>
        </section>
      )}

      <FaceRegistrationDialog
        open={registerOpen}
        onClose={() => setRegisterOpen(false)}
      />
      <DoorAttendanceDialog
        open={attendanceOpen}
        sessionId={sessionId}
        onClose={() => setAttendanceOpen(false)}
        onAttendanceSaved={attendance.reload}
      />
      <StudentDetailDialog
        detailUrl={detailUrl}
        onClose={() => setDetailUrl(null)}
      />
    </main>
  );
}
