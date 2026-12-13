import { apiUrl } from "./api";
import { BEHAVIORS, type DashboardSnapshot } from "../types/dashboard";

export type SocketStatus = "connecting" | "connected" | "reconnecting" | "error";

export interface SnapshotSocketCallbacks {
  onSnapshot: (snapshot: DashboardSnapshot) => void;
  onStatus: (status: SocketStatus, message?: string) => void;
}

interface SocketLike {
  onopen: (() => void) | null;
  onmessage: ((event: MessageEvent<string>) => void) | null;
  onerror: (() => void) | null;
  onclose: (() => void) | null;
  close: () => void;
}

interface SocketOptions {
  createSocket?: (url: string) => SocketLike;
  random?: () => number;
  schedule?: (callback: () => void, delay: number) => ReturnType<typeof setTimeout>;
  cancel?: (timer: ReturnType<typeof setTimeout>) => void;
}

function isDashboardSnapshot(value: unknown): value is DashboardSnapshot {
  if (typeof value !== "object" || value === null) return false;
  const snapshot = value as Partial<DashboardSnapshot>;
  const session = snapshot.session;
  const behaviorSeconds = snapshot.behavior_seconds;
  return (
    typeof session?.id === "number" &&
    typeof session.name === "string" &&
    (session.status === "running" || session.status === "ended") &&
    typeof session.duration === "number" &&
    Array.isArray(snapshot.students) &&
    typeof snapshot.recognized === "number" &&
    (snapshot.avg_focus === null || typeof snapshot.avg_focus === "number") &&
    typeof behaviorSeconds === "object" &&
    behaviorSeconds !== null &&
    BEHAVIORS.every((behavior) => typeof behaviorSeconds[behavior] === "number") &&
    snapshot.students.every(
      (student) =>
        typeof student === "object" &&
        student !== null &&
        typeof student.key === "string" &&
        typeof student.seat === "string" &&
        typeof student.seen_s === "number" &&
        typeof student.enough === "boolean" &&
        typeof student.detail_url === "string",
    )
  );
}

function websocketUrl(): string {
  const url = new URL(apiUrl("/ws"), window.location.href);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  return url.toString();
}

export function connectDashboardSocket(
  callbacks: SnapshotSocketCallbacks,
  options: SocketOptions = {},
): () => void {
  const createSocket =
    options.createSocket ?? ((url: string) => new WebSocket(url) as unknown as SocketLike);
  const schedule = options.schedule ?? ((callback, delay) => setTimeout(callback, delay));
  const cancel = options.cancel ?? clearTimeout;
  const random = options.random ?? Math.random;
  let socket: SocketLike | undefined;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let stopped = false;
  let attempts = 0;
  let openedAt: number | null = null;
  const url = websocketUrl();

  const open = () => {
    if (stopped) return;
    callbacks.onStatus(attempts === 0 ? "connecting" : "reconnecting");
    openedAt = null;
    try {
      socket = createSocket(url);
    } catch (error) {
      callbacks.onStatus(
        "error",
        error instanceof Error ? error.message : "Không thể mở kết nối WebSocket.",
      );
      scheduleReconnect();
      return;
    }

    socket.onopen = () => {
      openedAt = Date.now();
      callbacks.onStatus("connected");
    };
    socket.onmessage = (event) => {
      try {
        const payload: unknown = JSON.parse(event.data);
        if (!isDashboardSnapshot(payload)) {
          throw new Error("Dữ liệu WebSocket không đúng định dạng.");
        }
        callbacks.onSnapshot(payload);
      } catch (error) {
        callbacks.onStatus(
          "error",
          error instanceof Error ? error.message : "Không đọc được dữ liệu WebSocket.",
        );
      }
    };
    socket.onerror = () => callbacks.onStatus("error", "Kết nối WebSocket gặp lỗi.");
    socket.onclose = () => {
      if (openedAt !== null && Date.now() - openedAt >= 10_000) attempts = 0;
      openedAt = null;
      scheduleReconnect();
    };
  };

  function scheduleReconnect() {
    if (stopped || timer !== undefined) return;
    attempts += 1;
    const backoff = Math.min(1_000 * 2 ** Math.min(attempts - 1, 5), 30_000);
    const jitter = 0.8 + random() * 0.4;
    callbacks.onStatus("reconnecting");
    timer = schedule(() => {
      timer = undefined;
      open();
    }, Math.round(backoff * jitter));
  }

  open();
  return () => {
    stopped = true;
    if (timer !== undefined) cancel(timer);
    socket?.close();
  };
}
