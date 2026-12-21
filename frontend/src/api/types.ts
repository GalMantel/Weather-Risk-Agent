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

export interface Session { id: string; title: string; created_at: string }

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
