import type { DashboardSnapshot } from "../types/dashboard";
import { formatDuration, formatPercent } from "../utils/format";

interface DashboardOverviewProps {
  snapshot: DashboardSnapshot;
}

export default function DashboardOverview({ snapshot }: DashboardOverviewProps) {
  return (
    <div className="overview-cards" aria-label="Thống kê buổi học">
      <article className="card">
        <span>Sinh viên nhận diện được</span>
        <strong>{snapshot.recognized}</strong>
      </article>
      <article className="card">
        <span>Thời lượng buổi</span>
        <strong>{formatDuration(snapshot.session.duration)}</strong>
      </article>
      <article className="card">
        <span>Tỉ lệ tập trung trung bình</span>
        <strong>{formatPercent(snapshot.avg_focus)}</strong>
      </article>
    </div>
  );
}
