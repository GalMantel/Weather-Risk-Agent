import { useCallback, useEffect, useReducer } from "react";
import { api, ApiError } from "../api/client";
import type { AgentResponse, TraceStep } from "../api/types";

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  response?: AgentResponse;
  steps?: TraceStep[];
  traceId?: string | null;
  provider?: string | null;
  error?: { message: string; traceId?: string | null };
}

export interface ChatState {
  sessionId: string | null;
  messages: ChatMessage[];
  loading: boolean;
}

export type ChatAction =
  | { type: "send"; text: string; id: string }
  | { type: "success"; id: string; sessionId: string; message: ChatMessage }
  | { type: "failure"; id: string; error: { message: string; traceId?: string | null } }
  | { type: "load"; sessionId: string | null; messages: ChatMessage[] }
  | { type: "steps"; traceId: string; steps: TraceStep[] };

export const initialState: ChatState = { sessionId: null, messages: [], loading: false };

export function chatReducer(state: ChatState, a: ChatAction): ChatState {
  switch (a.type) {
    case "send":
      return { ...state, loading: true,
        messages: [...state.messages, { id: a.id, role: "user", text: a.text }] };
    case "success":
      return { sessionId: a.sessionId, loading: false, messages: [...state.messages, a.message] };
    case "failure":
      return { ...state, loading: false,
        messages: [...state.messages, { id: `${a.id}-err`, role: "assistant", text: "", error: a.error }] };
    case "load":
      return { sessionId: a.sessionId, messages: a.messages, loading: false };
    case "steps":
      return { ...state, messages: state.messages.map((m) =>
        m.traceId === a.traceId ? { ...m, steps: a.steps } : m) };
  }
}

const KEY = "weather-risk-session";
let counter = 0;
const nextId = () => `m${Date.now()}-${counter++}`;

export function useChat() {
  const [state, dispatch] = useReducer(chatReducer, initialState);

  const openSession = useCallback(async (sessionId: string | null) => {
    if (!sessionId) {
      localStorage.removeItem(KEY);
      dispatch({ type: "load", sessionId: null, messages: [] });
      return;
    }
    localStorage.setItem(KEY, sessionId);
    try {
      const rows = await api.messages(sessionId);
      dispatch({ type: "load", sessionId, messages: rows.map((r) => ({
        id: `db${r.id}`,
        role: r.role === "user" ? "user" : "assistant",
        text: r.content,
        response: r.structured_json ?? undefined,
        traceId: r.trace_id,
      })) });
    } catch {
      localStorage.removeItem(KEY);
      dispatch({ type: "load", sessionId: null, messages: [] });
    }
  }, []);

  useEffect(() => {
    const saved = localStorage.getItem(KEY);
    if (saved) void openSession(saved);
  }, [openSession]);

  const loadSteps = useCallback(async (traceId: string) => {
    try {
      const t = await api.trace(traceId);
      dispatch({ type: "steps", traceId, steps: t.steps });
    } catch { /* reasoning stays unavailable */ }
  }, []);

  const send = useCallback(async (text: string) => {
    const id = nextId();
    dispatch({ type: "send", text, id });
    try {
      const r = await api.chat(text, state.sessionId);
      localStorage.setItem(KEY, r.session_id);
      dispatch({ type: "success", id, sessionId: r.session_id, message: {
        id: `${id}-a`, role: "assistant", text: r.response.answer, response: r.response,
        steps: r.steps, traceId: r.trace_id, provider: r.provider_used } });
    } catch (e) {
      const err = e instanceof ApiError ? e : new ApiError(0, "unknown", String(e));
      dispatch({ type: "failure", id, error: { message: err.message, traceId: err.traceId } });
    }
  }, [state.sessionId]);

  return { ...state, send, openSession, loadSteps };
}
