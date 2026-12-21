import type {
  Alert, ChatResponse, EvalCase, EvalRun, EvalRunDetail, FinOps, Health, Hub, LoginResponse, Message, Score,
  Session, Trace, UsageDashboard, User,
} from "./types";

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string, public traceId?: string | null) {
    super(message);
  }
}

// ---- Auth token (kept here so every request can attach it) ----
const TOKEN_KEY = "wra-token";
let unauthorizedHandler: (() => void) | null = null;

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

/** Called when an authenticated request comes back 401 (expired/invalid token). */
export function onUnauthorized(fn: (() => void) | null) { unauthorizedHandler = fn; }

export async function request<T>(path: string, init?: RequestInit, fetchFn: typeof fetch = fetch): Promise<T> {
  const token = tokenStore.get();
  let res: Response;
  try {
    res = await fetchFn(path, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(init?.headers ?? {}),
      },
    });
  } catch {
    throw new ApiError(0, "network_error", "Could not reach the server.");
  }
  if (!res.ok) {
    let body: { error?: { code?: string; message?: string; trace_id?: string | null } } = {};
    try { body = await res.json(); } catch { /* non-JSON error body */ }
    const e = body.error;
    const err = new ApiError(res.status, e?.code ?? "http_error", e?.message ?? res.statusText,
      e?.trace_id ?? res.headers.get("X-Trace-Id"));
    if (res.status === 401 && token && err.code === "unauthorized") {
      tokenStore.clear();
      unauthorizedHandler?.();
    }
    throw err;
  }
  return (await res.json()) as T;
}

const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export const api = {
  login: (username: string, password: string) => post<LoginResponse>("/api/auth/login", { username, password }),
  me: () => request<User>("/api/auth/me"),
  health: () => request<Health>("/health"),
  chat: (message: string, sessionId?: string | null) =>
    post<ChatResponse>("/api/chat", { message, session_id: sessionId ?? null }),
  sessions: () => request<Session[]>("/api/sessions"),
  messages: (id: string) => request<Message[]>(`/api/sessions/${id}/messages`),
  trace: (id: string) => request<Trace>(`/api/traces/${id}`),
  hubs: () => request<Hub[]>("/api/hubs"),
  hubScores: (id: number, kind: "exposure" | "current" = "current", days = 30) =>
    request<Score[]>(`/api/hubs/${id}/scores?kind=${kind}&days=${days}`),
  alerts: () => request<Alert[]>("/api/alerts"),
  // admin
  dashboard: (days: number) => request<UsageDashboard>(`/api/admin/dashboard?days=${days}`),
  finops: (days: number) => request<FinOps>(`/api/admin/finops?days=${days}`),
  evalCases: () => request<{ cases: EvalCase[]; estimated_cost_per_case: number | null }>("/api/admin/evals/cases"),
  evalRuns: () => request<{ running: boolean; runs: EvalRun[] }>("/api/admin/evals"),
  evalRun: (id: string) => request<EvalRunDetail>(`/api/admin/evals/${id}`),
  startEval: (caseIds?: string[]) => post<EvalRun>("/api/admin/evals", { case_ids: caseIds ?? null }),
  cancelEval: (id: string) => post<{ id: string; status: string }>(`/api/admin/evals/${id}/cancel`),
};
