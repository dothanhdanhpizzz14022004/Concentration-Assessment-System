import { useCallback, useEffect, useState } from "react";

import { getAttendance } from "../services/api";
import type { AttendanceRecord } from "../types/dashboard";

interface AttendanceState {
  records: AttendanceRecord[];
  loading: boolean;
  error: string | null;
}

export function useAttendance(sessionId: number | null) {
  const [state, setState] = useState<AttendanceState>({
    records: [],
    loading: false,
    error: null,
  });
  const [reloadId, setReloadId] = useState(0);
  const reload = useCallback(() => setReloadId((current) => current + 1), []);

  useEffect(() => {
    if (sessionId === null) {
      setState({ records: [], loading: false, error: null });
      return;
    }

    const controller = new AbortController();
    setState((current) => ({ ...current, loading: true, error: null }));
    getAttendance(sessionId, controller.signal)
      .then(({ attendance }) =>
        setState({ records: attendance, loading: false, error: null }),
      )
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setState((current) => ({
          ...current,
          loading: false,
          error: error instanceof Error ? error.message : "Không tải được dữ liệu điểm danh.",
        }));
      });

    return () => controller.abort();
  }, [sessionId, reloadId]);

  return { ...state, reload };
}
