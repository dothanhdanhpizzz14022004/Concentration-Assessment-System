import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import Dashboard from "../pages/Dashboard";
import type { DashboardSnapshot, StudentDetail } from "../types/dashboard";

class MockWebSocket {
  static instances: MockWebSocket[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent<string>) => void) | null = null;
  onerror: (() => void) | null = null;
  onclose: (() => void) | null = null;
  readonly url: string;

  constructor(url: string) {
    this.url = url;
    MockWebSocket.instances.push(this);
  }

  close() {}

  sendSnapshot(snapshot: DashboardSnapshot) {
    this.onmessage?.({ data: JSON.stringify(snapshot) } as MessageEvent<string>);
  }
}

const dashboardSnapshot: DashboardSnapshot = {
  session: {
    id: 12,
    name: "Buổi kiểm thử",
    status: "running",
    duration: 100,
    created: "2026-01-01T10:00:00",
    video_name: null,
    video_url: null,
    attendance_count: 0,
  },
  students: [
    {
      session_id: 12,
      key: "S01",
      seat: "G1",
      person_id: "S01",
      id_conf: 0.9,
      name: "Nguyễn An",
      seen_s: 70,
      focus_s: 60,
      head_down_s: 10,
      phone_s: 0,
      look_away_s: 0,
      focus_pct: 85.7,
      enough: true,
      face_url: null,
      detail_url: "/api/sessions/12/students/S01",
    },
  ],
  recognized: 1,
  avg_focus: 85.7,
  behavior_seconds: { focus: 60, head_down: 10, phone: 0, look_away: 0 },
};

const detail: StudentDetail = {
  session: dashboardSnapshot.session,
  student: dashboardSnapshot.students[0],
  face_url: null,
  seen_seconds: 70,
  behavior_counts: { focus: 2, head_down: 1, phone: 0, look_away: 0 },
  behavior_seconds: { focus: 60, head_down: 10, phone: 0, look_away: 0 },
  distraction_count: 1,
  distraction_seconds: 10,
  focus_pct: 85.7,
  enough_data: true,
  formula: "Tỉ lệ tập trung",
  segments: [{ behavior: "focus", start: 0, end: 60, seconds: 60 }],
};

function response(payload: unknown, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

async function publishSnapshot() {
  const socket = MockWebSocket.instances.at(-1);
  if (!socket) throw new Error("Dashboard WebSocket was not created");
  act(() => {
    socket.onopen?.();
    socket.sendSnapshot(dashboardSnapshot);
  });
  return socket;
}

describe("Dashboard integration", () => {
  beforeEach(() => {
    MockWebSocket.instances = [];
    vi.stubGlobal("WebSocket", MockWebSocket);
    vi.stubGlobal("FormData", window.FormData);
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/attendance")) return response({ attendance: [] });
        if (url.endsWith("/students/S01")) return response(detail);
        if (url === "/api/students") {
          return response({
            ok: true,
            person_id: "S02",
            name: "Nguyễn Bình",
            face_url: "/api/students/S02/face",
            images_used: 2,
          });
        }
        if (url === "/api/attendance/door") {
          return response({
            matched: true,
            already_present: false,
            person_id: "S01",
            name: "Nguyễn An",
            confidence: 0.91,
          });
        }
        return response({ detail: "Not found" }, 404);
      }),
    );
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("renders a live snapshot, attendance, and student detail", async () => {
    render(<Dashboard />);
    const socket = await publishSnapshot();

    expect(await screen.findByText("Buổi 12: Buổi kiểm thử · đang chạy")).toBeInTheDocument();
    expect(screen.getAllByText("85.7%")).toHaveLength(2);
    expect(screen.getByText("Nguyễn An")).toBeInTheDocument();
    expect(await screen.findByText("Chưa có sinh viên điểm danh.")).toBeInTheDocument();

    act(() => {
      socket.sendSnapshot({
        ...dashboardSnapshot,
        session: { ...dashboardSnapshot.session, duration: 110 },
        avg_focus: 87,
      });
    });
    expect(screen.getByText("1:50")).toBeInTheDocument();
    expect(screen.getByText("87.0%")).toBeInTheDocument();

    fireEvent.click(screen.getByText("Nguyễn An"));
    expect(await screen.findByText("Diễn biến hành vi theo thời gian")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Biểu đồ hành vi theo thời gian" })).toBeInTheDocument();
  });

  it("submits multiple registration images to the existing endpoint", async () => {
    const user = userEvent.setup();
    render(<Dashboard />);
    fireEvent.click(screen.getByRole("button", { name: "Đăng ký khuôn mặt" }));
    const images = screen.getByLabelText("Ảnh khuôn mặt (chọn ít nhất 2 ảnh)");
    const first = new File(["face1"], "face1.png", { type: "image/png" });
    const second = new File(["face2"], "face2.png", { type: "image/png" });
    await user.upload(images, [first, second]);
    expect(images).toHaveProperty("files.length", 2);
    fireEvent.change(screen.getByLabelText("Mã sinh viên"), { target: { value: "S02" } });
    fireEvent.change(screen.getByLabelText("Họ và tên"), {
      target: { value: "Nguyễn Bình" },
    });
    fireEvent.submit(images.closest("form")!);

    expect(await screen.findByText(/Đã đăng ký Nguyễn Bình/)).toBeInTheDocument();
    const fetchMock = vi.mocked(fetch);
    const registrationRequest = fetchMock.mock.calls.find(
      ([input]) => String(input) === "/api/students",
    );
    expect(registrationRequest?.[1]?.method).toBe("POST");
    expect(registrationRequest?.[1]?.body).toBeInstanceOf(FormData);
  });

  it("submits door attendance for the active session and refreshes its list", async () => {
    render(<Dashboard />);
    await publishSnapshot();
    const initialAttendanceCalls = vi
      .mocked(fetch)
      .mock.calls.filter(([input]) => String(input).endsWith("/attendance")).length;

    fireEvent.click(screen.getByRole("button", { name: "Điểm danh qua cửa" }));
    fireEvent.change(screen.getByLabelText("Ảnh chụp khuôn mặt tại cửa"), {
      target: { files: [new File(["face"], "door.png", { type: "image/png" })] },
    });
    fireEvent.submit(screen.getByLabelText("Ảnh chụp khuôn mặt tại cửa").closest("form")!);

    expect(await screen.findByText(/Nguyễn An \(S01\).*đã điểm danh/)).toBeInTheDocument();
    const attendanceRequest = vi
      .mocked(fetch)
      .mock.calls.find(([input]) => String(input) === "/api/attendance/door");
    expect((attendanceRequest?.[1]?.body as FormData).get("session_id")).toBe("12");
    await waitFor(() => {
      const currentCalls = vi
        .mocked(fetch)
        .mock.calls.filter(([input]) => String(input).endsWith("/attendance")).length;
      expect(currentCalls).toBeGreaterThan(initialAttendanceCalls);
    });
  });

  it("shows attendance API errors rather than an empty success state", async () => {
    vi.mocked(fetch).mockResolvedValue(response({ detail: "Attendance is unavailable" }, 503));
    render(<Dashboard />);
    await publishSnapshot();

    expect(await screen.findByRole("alert")).toHaveTextContent("Attendance is unavailable");
  });
});
