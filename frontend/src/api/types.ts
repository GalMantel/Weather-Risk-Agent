// Mirrors backend/app/api/schemas.py and backend/app/agent/schemas.py.
export type Confidence = "low" | "medium" | "high";

export interface RankedHub { hub: string; hazard: string; score: number; band: string }
export interface Evidence { source: string; metric: string; value: string; period: string }

export interface AgentResponse {
  intent: string;
  answer: string;
  ranking: RankedHub[];
  evidence: Evidence[];
  confidence: Confidence;
  assumptions: string[];
  limitations: string[];
  follow_ups: string[];
}

export interface TraceStep {
  seq: number;
  type: string;
  name: string;
  provider: string | null;
  input: unknown;
  output: unknown;
  latency_ms: number | null;
  tokens_in: number | null;
  tokens_out: number | null;
  error: string | null;
  created_at: string;
}

export interface ChatResponse {
  session_id: string;
  trace_id: string;
  response: AgentResponse;
  steps: TraceStep[];
  provider_used: string | null;
}

export interface Trace {
  trace_id: string;
  session_id: string | null;
  started_at: string;
  duration_ms: number | null;
  status: string;
  steps: TraceStep[];
}

export interface Session { id: string; title: string; created_at: string; username?: string | null }

export interface Message {
  id: number;
  session_id: string;
  role: string;
  content: string;
  structured_json: AgentResponse | null;
  trace_id: string | null;
  created_at: string;
}

export interface Score {
  kind: string;
  hazard: string;
  score: number;
  band: string;
  components: Record<string, unknown>;
  data_coverage: Record<string, unknown>;
  computed_at: string;
}

export interface Hub {
  id: number; slug: string; name: string; city: string; state: string;
  lat: number; lon: number; region: string; coastal: boolean;
  exposure: Score | null; current: Score | null;
}

export interface Alert {
  id: number; hub_id: number; hub_slug: string | null; hub_name: string | null;
  hazard: string; old_score: number | null; new_score: number; delta: number;
  created_at: string; delivered: boolean; delivery_info: string | null;
}

// ---------- Auth ----------
export type Role = "user" | "admin";
export interface User { username: string; role: Role; display_name: string }
export interface LoginResponse { token: string; user: User }

export interface Health { status: "ok" | "degraded"; db: "ok" | "error"; llm: string; scheduler: boolean }

// ---------- Admin analytics ----------
export interface Kpi<T = number | null> { value: T; previous: T; delta: number | null }

export interface UsageDashboard {
  days: number;
  kpis: { queries: Kpi<number>; sessions: Kpi<number>; active_users: Kpi<number>;
    success_rate: Kpi; p50_ms: Kpi; p95_ms: Kpi };
  daily: { date: string; queries: number; errors: number; users: number; p50_ms: number | null; p95_ms: number | null }[];
  top_tools: { name: string; calls: number; errors: number; p50_ms: number | null }[];
  errors: { name: string; count: number }[];
  by_user: { username: string; queries: number }[];
  by_hour: { hour: number; queries: number }[];
  last_job: { trace_id: string; started_at: string; status: string; duration_ms: number | null } | null;
  risk_bands: { band: string; hubs: number }[];
  hubs_scored: number;
  hubs_total: number;
  top_risk_hubs: { hub: string; state: string; score: number; band: string }[];
  alerts: { id: number; hub_name: string | null; hazard: string; old_score: number | null; new_score: number;
    delta: number; created_at: string; delivered: boolean }[];
}

export interface FinOps {
  days: number;
  kpis: { spend: Kpi<number>; projected_30d: number; cost_per_query: Kpi; queries: Kpi<number>;
    tokens_in: Kpi<number>; tokens_out: Kpi<number> };
  models: string[];
  daily: { date: string; costs: Record<string, number>; total: number; tokens_in: number; tokens_out: number; queries: number }[];
  by_model: { model: string; provider: string; cost: number; calls: number; tokens_in: number; tokens_out: number;
    share: number; avg_latency_ms: number | null; is_primary: boolean }[];
  by_stage: { stage: string; cost: number; calls: number; tokens_in: number; tokens_out: number }[];
  reliability: { primary_model: string | null; fallback_rate: number; fallback_queries: number;
    failed_attempts: number; failed_latency_ms: number; failed_by_model: { model: string; count: number }[] };
  top_sessions: { session_id: string; title: string; username: string | null; cost: number; queries: number }[];
  pricing: { model: string; input_per_mtok: number; output_per_mtok: number; in_use: boolean }[];
  unpriced_models: string[];
  cache: { source: string; entries: number; fresh: number }[];
}

// ---------- Evals ----------
export type EvalStatus = "running" | "completed" | "failed" | "cancelled";
export interface EvalRun {
  id: string; started_at: string; finished_at: string | null; status: EvalStatus; triggered_by: string;
  model: string; total: number; completed: number; passed: number; score: number | null; cost_usd: number;
  avg_latency_ms: number | null; error: string | null;
}
export interface EvalCheck { name: string; passed: boolean; detail: string }
export interface EvalResult {
  id: number; case_id: string; category: string; question: string; passed: boolean; score: number;
  checks: EvalCheck[]; intent: string | null; tools: string[]; answer: string; latency_ms: number | null;
  cost_usd: number; trace_id: string | null; error: string | null;
}
export interface EvalRunDetail extends EvalRun { results: EvalResult[] }
export interface EvalCase { id: string; category: string; question: string; setup: string[]; checks: string[] }
