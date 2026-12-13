import { useEffect, useState } from "react";

import { connectDashboardSocket } from "../services/websocket";
import type { ConnectionState, DashboardSnapshot } from "../types/dashboard";

interface DashboardState {
  snapshot: DashboardSnapshot | null;
  connection: ConnectionState;
  connectionError: string | null;
}

export function useDashboardSnapshot(): DashboardState {
  const [state, setState] = useState<DashboardState>({
    snapshot: null,
    connection: "connecting",
    connectionError: null,
  });

  useEffect(
    () =>
      connectDashboardSocket({
        onSnapshot: (snapshot) =>
          setState((current) => ({ ...current, snapshot, connectionError: null })),
        onStatus: (connection, connectionError) =>
          setState((current) => ({
            ...current,
            connection,
            connectionError: connectionError ?? null,
          })),
      }),
    [],
  );

  return state;
}
