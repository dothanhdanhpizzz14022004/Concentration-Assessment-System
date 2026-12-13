import { describe, expect, it, vi } from "vitest";

import { connectDashboardSocket } from "../services/websocket";
import type { DashboardSnapshot } from "../types/dashboard";

class FakeSocket {
  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent<string>) => void) | null = null;
  onerror: (() => void) | null = null;
  onclose: (() => void) | null = null;
  close = vi.fn();

  send(data: string) {
    this.onmessage?.({ data } as MessageEvent<string>);
  }
}

const snapshot = {
  session: {
    id: 1,
    name: "test",
    status: "running",
    duration: 5,
    created: "2026-01-01",
    video_name: null,
    video_url: null,
    attendance_count: 0,
  },
  students: [],
  recognized: 0,
  avg_focus: null,
  behavior_seconds: { focus: 0, head_down: 0, phone: 0, look_away: 0 },
} satisfies DashboardSnapshot;

describe("dashboard WebSocket service", () => {
  it("parses snapshots and reconnects with increasing delay after closure", () => {
    vi.useFakeTimers();
    const sockets: FakeSocket[] = [];
    const callbacks = { onSnapshot: vi.fn(), onStatus: vi.fn() };
    const stop = connectDashboardSocket(callbacks, {
      createSocket: () => {
        const socket = new FakeSocket();
        sockets.push(socket);
        return socket;
      },
      random: () => 0.5,
    });

    sockets[0].onopen?.();
    sockets[0].send(JSON.stringify(snapshot));
    expect(callbacks.onSnapshot).toHaveBeenCalledWith(snapshot);

    sockets[0].onclose?.();
    vi.advanceTimersByTime(999);
    expect(sockets).toHaveLength(1);
    vi.advanceTimersByTime(1);
    expect(sockets).toHaveLength(2);
    sockets[1].onopen?.();
    sockets[1].onclose?.();
    vi.advanceTimersByTime(1_999);
    expect(sockets).toHaveLength(2);
    vi.advanceTimersByTime(1);
    expect(sockets).toHaveLength(3);

    stop();
    expect(sockets[2].close).toHaveBeenCalledOnce();
    vi.useRealTimers();
  });

  it("reports malformed snapshots instead of silently accepting them", () => {
    const socket = new FakeSocket();
    const callbacks = { onSnapshot: vi.fn(), onStatus: vi.fn() };
    const stop = connectDashboardSocket(callbacks, {
      createSocket: () => socket,
      random: () => 0,
    });

    socket.send(JSON.stringify({ session: {}, students: [] }));

    expect(callbacks.onSnapshot).not.toHaveBeenCalled();
    expect(callbacks.onStatus).toHaveBeenLastCalledWith(
      "error",
      "Dữ liệu WebSocket không đúng định dạng.",
    );
    stop();
  });
});
