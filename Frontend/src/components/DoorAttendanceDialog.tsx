import { useEffect, useState, type FormEvent } from "react";

import { markAttendance } from "../services/api";
import type { AttendanceResult } from "../types/dashboard";
import Modal from "./Modal";

interface DoorAttendanceDialogProps {
  open: boolean;
  sessionId: number | null;
  onClose: () => void;
  onAttendanceSaved: () => void;
}

type Submission =
  | { state: "idle" }
  | { state: "loading" }
  | { state: "success"; result: AttendanceResult }
  | { state: "error"; message: string };

function attendanceMessage(result: AttendanceResult): string {
  if (!result.matched) return result.message || "Không xác định được sinh viên.";
  const attendanceState = result.already_present
    ? "đã điểm danh trước đó"
    : "đã điểm danh";
  return `${result.name} (${result.person_id}) — ${attendanceState} · độ tin cậy ${(
    result.confidence * 100
  ).toFixed(1)}%`;
}

export default function DoorAttendanceDialog({
  open,
  sessionId,
  onClose,
  onAttendanceSaved,
}: DoorAttendanceDialogProps) {
  const [submission, setSubmission] = useState<Submission>({ state: "idle" });

  useEffect(() => {
    if (open) setSubmission({ state: "idle" });
  }, [open]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (sessionId === null) {
      setSubmission({ state: "error", message: "Chưa có buổi học để điểm danh." });
      return;
    }

    setSubmission({ state: "loading" });
    try {
      const result = await markAttendance(new FormData(event.currentTarget));
      setSubmission({ state: "success", result });
      if (result.matched) onAttendanceSaved();
    } catch (error) {
      setSubmission({
        state: "error",
        message: error instanceof Error ? error.message : "Điểm danh thất bại.",
      });
    }
  }

  return (
    <Modal open={open} title="Điểm danh qua cửa" onClose={onClose}>
      <form className="form-grid" onSubmit={handleSubmit}>
        <input type="hidden" name="session_id" value={sessionId ?? ""} readOnly />
        <label>
          Ảnh chụp khuôn mặt tại cửa
          <input name="image" type="file" accept="image/*" required />
        </label>
        <div className="form-actions">
          <button className="button button-secondary" type="button" onClick={onClose}>
            Hủy
          </button>
          <button
            className="button"
            type="submit"
            disabled={sessionId === null || submission.state === "loading"}
          >
            {submission.state === "loading" ? "Đang xác nhận…" : "Xác nhận điểm danh"}
          </button>
        </div>
      </form>
      {submission.state === "success" && (
        <p className="result" role="status">{attendanceMessage(submission.result)}</p>
      )}
      {submission.state === "error" && (
        <p className="result result-error" role="alert">{submission.message}</p>
      )}
    </Modal>
  );
}
