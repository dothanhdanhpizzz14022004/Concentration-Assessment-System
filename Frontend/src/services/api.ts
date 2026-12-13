import type {
  AttendanceResponse,
  AttendanceResult,
  RegistrationResponse,
  StudentDetail,
} from "../types/dashboard";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "");

export function apiUrl(path: string): string {
  if (/^https?:\/\//i.test(path)) return path;
  return `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(apiUrl(path), init);
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const detail =
      typeof payload === "object" &&
      payload !== null &&
      "detail" in payload &&
      typeof payload.detail === "string"
        ? payload.detail
        : `Yêu cầu thất bại (${response.status})`;
    throw new Error(detail);
  }
  if (typeof payload !== "object" || payload === null || Array.isArray(payload)) {
    throw new Error("Máy chủ trả về phản hồi JSON không hợp lệ.");
  }
  return payload as T;
}

export function getAttendance(sessionId: number, signal?: AbortSignal) {
  return requestJson<AttendanceResponse>(`/api/sessions/${sessionId}/attendance`, { signal });
}

export function getStudentDetail(detailUrl: string, signal?: AbortSignal) {
  return requestJson<StudentDetail>(detailUrl, { signal });
}

export function registerStudent(formData: FormData) {
  return requestJson<RegistrationResponse>("/api/students", {
    method: "POST",
    body: formData,
  });
}

export function markAttendance(formData: FormData) {
  return requestJson<AttendanceResult>("/api/attendance/door", {
    method: "POST",
    body: formData,
  });
}
