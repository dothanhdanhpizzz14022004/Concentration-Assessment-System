import { useEffect, useState, type FormEvent } from "react";

import { registerStudent } from "../services/api";
import type { RegistrationResponse } from "../types/dashboard";
import Modal from "./Modal";

interface FaceRegistrationDialogProps {
  open: boolean;
  onClose: () => void;
}

type Submission =
  | { state: "idle" }
  | { state: "loading" }
  | { state: "success"; result: RegistrationResponse }
  | { state: "error"; message: string };

export default function FaceRegistrationDialog({
  open,
  onClose,
}: FaceRegistrationDialogProps) {
  const [submission, setSubmission] = useState<Submission>({ state: "idle" });
  const [formKey, setFormKey] = useState(0);

  useEffect(() => {
    if (open) setSubmission({ state: "idle" });
  }, [open]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const imageInput = form.elements.namedItem("images");
    const formData = new FormData(form);
    if (!(imageInput instanceof HTMLInputElement) || (imageInput.files?.length ?? 0) < 2) {
      setSubmission({ state: "error", message: "Cần chọn ít nhất 2 ảnh." });
      return;
    }

    setSubmission({ state: "loading" });
    try {
      const result = await registerStudent(formData);
      setSubmission({ state: "success", result });
      form.reset();
      setFormKey((current) => current + 1);
    } catch (error) {
      setSubmission({
        state: "error",
        message: error instanceof Error ? error.message : "Đăng ký thất bại.",
      });
    }
  }

  return (
    <Modal open={open} title="Đăng ký khuôn mặt" onClose={onClose}>
      <form className="form-grid" key={formKey} onSubmit={handleSubmit}>
        <label>
          Mã sinh viên
          <input name="person_id" required pattern="[A-Za-z0-9_-]+" placeholder="S08" />
        </label>
        <label>
          Họ và tên
          <input name="name" required placeholder="Sinh viên 8" />
        </label>
        <label>
          Ảnh khuôn mặt (chọn ít nhất 2 ảnh)
          <input name="images" type="file" accept="image/*" multiple required />
        </label>
        <p className="hint">
          Nên chọn ảnh rõ mặt, khác góc và ánh sáng để tăng độ chính xác.
        </p>
        <div className="form-actions">
          <button className="button button-secondary" type="button" onClick={onClose}>
            Hủy
          </button>
          <button className="button" type="submit" disabled={submission.state === "loading"}>
            {submission.state === "loading" ? "Đang đăng ký…" : "Đăng ký"}
          </button>
        </div>
      </form>
      {submission.state === "success" && (
        <p className="result result-success" role="status">
          Đã đăng ký {submission.result.name} ({submission.result.person_id}) từ{" "}
          {submission.result.images_used} ảnh.
        </p>
      )}
      {submission.state === "error" && (
        <p className="result result-error" role="alert">{submission.message}</p>
      )}
    </Modal>
  );
}
