import type { AttendanceRecord } from "../types/dashboard";

interface AttendancePanelProps {
  records: AttendanceRecord[];
  loading: boolean;
  error: string | null;
}

export default function AttendancePanel({
  records,
  loading,
  error,
}: AttendancePanelProps) {
  return (
    <section className="panel attendance-panel">
      <h2>Điểm danh qua cửa</h2>
      {loading ? (
        <p className="hint" role="status">Đang tải dữ liệu điểm danh…</p>
      ) : error ? (
        <p className="bad" role="alert">{error}</p>
      ) : records.length > 0 ? (
        <ul className="attendance-list">
          {records.map((record) => (
            <li className="attendance-item" key={record.person_id}>
              {record.name || record.person_id} · {record.checked_at.slice(11, 16)}
            </li>
          ))}
        </ul>
      ) : (
        <p className="empty-state">Chưa có sinh viên điểm danh.</p>
      )}
    </section>
  );
}
