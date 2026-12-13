import { useEffect, useState } from "react";

import { getStudentDetail } from "../services/api";
import type { StudentDetail } from "../types/dashboard";
import { BEHAVIORS } from "../types/dashboard";
import { BEHAVIOR_LABELS } from "../utils/behavior";
import { formatDuration, formatPercent } from "../utils/format";
import BehaviorTimeline from "./BehaviorTimeline";
import Modal from "./Modal";

interface StudentDetailDialogProps {
  detailUrl: string | null;
  onClose: () => void;
}

function Face({ src, name }: { src: string | null; name: string }) {
  const [failed, setFailed] = useState(false);
  if (!src || failed) return null;
  return <img className="profile-face" src={src} alt={name} onError={() => setFailed(true)} />;
}

export default function StudentDetailDialog({
  detailUrl,
  onClose,
}: StudentDetailDialogProps) {
  const [detail, setDetail] = useState<StudentDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const name = detail?.student.name || detail?.student.person_id || "Sinh viên";

  useEffect(() => {
    if (!detailUrl) {
      setDetail(null);
      setError(null);
      setLoading(false);
      return;
    }

    const controller = new AbortController();
    setDetail(null);
    setError(null);
    setLoading(true);
    getStudentDetail(detailUrl, controller.signal)
      .then(setDetail)
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return;
        setError(cause instanceof Error ? cause.message : "Không tải được dữ liệu.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [detailUrl]);

  return (
    <Modal open={detailUrl !== null} title={`Chi tiết ${name}`} onClose={onClose}>
      {loading ? (
        <p className="hint" role="status">Đang tải dữ liệu…</p>
      ) : error ? (
        <p className="bad" role="alert">{error}</p>
      ) : detail ? (
        <>
          <div className="profile">
            <Face src={detail.face_url} name={name} />
            <div>
              <h3>{name}</h3>
              <p className="hint">
                Ghế {detail.student.seat} · {detail.student.person_id || "Chưa nhận diện"}
              </p>
            </div>
          </div>
          <div className="metric-grid">
            <article className="metric">
              Mức tập trung
              <strong className={detail.enough_data ? "good" : "warn"}>
                {formatPercent(detail.focus_pct)}
              </strong>
            </article>
            <article className="metric">
              Mất tập trung
              <strong className="bad">{detail.distraction_count} lần</strong>
            </article>
            <article className="metric">
              Tổng mất tập trung
              <strong>{formatDuration(detail.distraction_seconds)}</strong>
            </article>
          </div>
          <h3>Tổng kết theo hành vi</h3>
          <dl className="detail-list">
            {BEHAVIORS.map((behavior) => (
              <div className="detail-item" key={behavior}>
                <dt>{BEHAVIOR_LABELS[behavior]}</dt>
                <dd>
                  {detail.behavior_counts[behavior]} lần ·{" "}
                  {formatDuration(detail.behavior_seconds[behavior])}
                </dd>
              </div>
            ))}
          </dl>
          <h3>Diễn biến hành vi theo thời gian</h3>
          <BehaviorTimeline segments={detail.segments} duration={detail.session.duration} />
          <div className="formula">
            {detail.formula}
            <br />
            <strong>
              {formatDuration(detail.behavior_seconds.focus)} /{" "}
              {formatDuration(detail.seen_seconds)} × 100 = {formatPercent(detail.focus_pct)}
            </strong>
          </div>
          <p className={detail.enough_data ? "good" : "warn"} role="status">
            {detail.enough_data
              ? "Đủ dữ liệu để đánh giá cuối buổi."
              : "Chưa đủ dữ liệu: cần quan sát ít nhất 50% thời lượng buổi."}
          </p>
        </>
      ) : null}
    </Modal>
  );
}
