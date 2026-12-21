import type { Alert, ChatResponse, Hub, Message, Score, Session, Trace } from "./types";

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string, public traceId?: string | null) {
    super(message);
  }
}

export async function request<T>(path: string, init?: RequestInit, fetchFn: typeof fetch = fetch): Promise<T> {
  let res: Response;
  try {
    res = await fetchFn(path, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    });
  } catch {
    throw new ApiError(0, "network_error", "Could not reach the server.");
  }
  if (!res.ok) {
    let body: { error?: { code?: string; message?: string; trace_id?: string | null } } = {};
    try { body = await res.json(); } catch { /* non-JSON error body */ }
    const e = body.error;
    throw new ApiError(res.status, e?.code ?? "http_error", e?.message ?? res.statusText,
      e?.trace_id ?? res.headers.get("X-Trace-Id"));
  }
  return (await res.json()) as T;
}

export const api = {
  chat: (message: string, sessionId?: string | null) =>
    request<ChatResponse>("/api/chat", {
      method: "POST",
      body: JSON.stringify({ message, session_id: sessionId ?? null }),
    }),
  sessions: () => request<Session[]>("/api/sessions"),
  messages: (id: string) => request<Message[]>(`/api/sessions/${id}/messages`),
  trace: (id: string) => request<Trace>(`/api/traces/${id}`),
  hubs: () => request<Hub[]>("/api/hubs"),
  hubScores: (id: number, kind: "exposure" | "current" = "current", days = 30) =>
    request<Score[]>(`/api/hubs/${id}/scores?kind=${kind}&days=${days}`),
  alerts: () => request<Alert[]>("/api/alerts"),
};
