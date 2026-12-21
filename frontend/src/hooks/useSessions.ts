import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import type { Session } from "../api/types";

export function useSessions(refreshKey: unknown) {
  const [sessions, setSessions] = useState<Session[]>([]);
  const refresh = useCallback(() => {
    api.sessions().then(setSessions).catch(() => setSessions([]));
  }, []);
  useEffect(refresh, [refresh, refreshKey]);
  return { sessions, refresh };
}
