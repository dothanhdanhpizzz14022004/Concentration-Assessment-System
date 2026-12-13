import type { SnapshotStudent } from "../types/dashboard";

interface InsufficientDataProps {
  students: SnapshotStudent[];
}

export default function InsufficientData({ students }: InsufficientDataProps) {
  const lacking = students.filter((student) => !student.enough);
  return (
    <section className="panel">
      <h2>Chưa đủ dữ liệu</h2>
      {lacking.length > 0 ? (
        <ul className="inline-list">
          {lacking.map((student) => (
            <li key={student.key}>{student.name || student.seat}</li>
          ))}
        </ul>
      ) : (
        <p className="empty-state">Không có</p>
      )}
    </section>
  );
}
