import type { KeyboardEvent } from "react";

import type { SnapshotStudent } from "../types/dashboard";
import { BEHAVIORS } from "../types/dashboard";
import { formatDuration, formatPercent } from "../utils/format";
import BehaviorBar from "./BehaviorBar";

interface StudentTableProps {
  students: SnapshotStudent[];
  sessionDuration: number;
  onSelectStudent: (detailUrl: string) => void;
}

function StudentAvatar({ student }: { student: SnapshotStudent }) {
  const [first, second] = (student.name || student.person_id || "?").slice(0, 2);

  return (
    <span className="avatar-wrap">
      {student.face_url ? (
        <>
          <img
            className="avatar"
            src={student.face_url}
            alt={student.name || student.person_id || "Ảnh khuôn mặt"}
            onError={(event) => {
              event.currentTarget.hidden = true;
              event.currentTarget.nextElementSibling?.removeAttribute("hidden");
            }}
          />
          <span className="avatar avatar-fallback" hidden aria-hidden="true">
            {first}
            {second}
          </span>
        </>
      ) : (
        <span className="avatar avatar-fallback" aria-hidden="true">
          {first}
          {second}
        </span>
      )}
    </span>
  );
}

function durationsFor(student: SnapshotStudent) {
  return Object.fromEntries(
    BEHAVIORS.map((behavior) => [behavior, student[`${behavior}_s`]]),
  ) as Record<(typeof BEHAVIORS)[number], number>;
}

export default function StudentTable({
  students,
  sessionDuration,
  onSelectStudent,
}: StudentTableProps) {
  const handleKeyDown = (event: KeyboardEvent<HTMLTableRowElement>, detailUrl: string) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      onSelectStudent(detailUrl);
    }
  };

  return (
    <section className="panel table-panel">
      <h2>Sinh viên</h2>
      <p className="hint">
        Nhấn vào một sinh viên để xem số lần mất tập trung và tổng thời gian theo từng hành vi.
      </p>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Sinh viên</th>
              <th scope="col">Ghế</th>
              <th scope="col">Tập trung</th>
              <th scope="col">Phân bố</th>
              <th scope="col">Quan sát</th>
            </tr>
          </thead>
          <tbody>
            {students.map((student) => {
              const focusReady = student.enough && student.focus_pct != null;
              const name = student.name || `Chưa rõ (${student.seat})`;
              const observedPercent = sessionDuration
                ? Math.round((100 * student.seen_s) / sessionDuration)
                : 0;
              return (
                <tr
                  key={student.key}
                  tabIndex={0}
                  onClick={() => onSelectStudent(student.detail_url)}
                  onKeyDown={(event) => handleKeyDown(event, student.detail_url)}
                >
                  <td>
                    <div className="student-cell">
                      <StudentAvatar student={student} />
                      <span>
                        <strong>{name}</strong>
                        <span className="hint student-id">
                          {student.person_id || "Chưa nhận diện"}
                        </span>
                      </span>
                    </div>
                  </td>
                  <td>{student.seat}</td>
                  <td className={focusReady ? "good" : "warn"}>
                    {focusReady ? formatPercent(student.focus_pct) : "chưa đủ"}
                  </td>
                  <td>
                    <BehaviorBar durations={durationsFor(student)} />
                  </td>
                  <td>
                    {formatDuration(student.seen_s)} ({observedPercent}%)
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {students.length === 0 && (
          <p className="empty-state">Chưa có dữ liệu sinh viên trong buổi này.</p>
        )}
      </div>
    </section>
  );
}
