import { useState } from "react";
import type { Evidence, TraceStep } from "../api/types";

interface Props {
  steps?: TraceStep[];
  evidence?: Evidence[];
  provider?: string | null;
  traceId?: string | null;
  onOpen?: () => void;
}

const json = (v: unknown) => (typeof v === "string" ? v : JSON.stringify(v, null, 2));

export function ReasoningPanel({ steps, evidence, provider, traceId, onOpen }: Props) {
  const [open, setOpen] = useState(false);
  const totalLatency = (steps ?? []).reduce((n, s) => n + (s.latency_ms ?? 0), 0);
  const tokens = (steps ?? []).reduce((n, s) => n + (s.tokens_in ?? 0) + (s.tokens_out ?? 0), 0);
  return (
    <div className="reasoning">
      <button className="link" onClick={() => { if (!open) onOpen?.(); setOpen(!open); }}>
        {open ? "Hide reasoning" : "Show reasoning"}
      </button>
      {open && (
        <div className="reasoning-body">
          <div className="meta">
            {provider && <span>Provider: {provider}</span>}
            {steps && <span>Latency: {totalLatency} ms</span>}
            {steps && <span>Tokens: {tokens}</span>}
            {traceId && <span>Trace: <code>{traceId}</code></span>}
          </div>
          {!steps && <p>Loading steps…</p>}
          {steps?.map((s) => (
            <details key={s.seq} className={s.error ? "step error" : "step"}>
              <summary>
                {s.seq}. {s.type}: <strong>{s.name}</strong>
                {s.latency_ms != null && ` (${s.latency_ms} ms)`}
                {s.error && ` - ${s.error}`}
              </summary>
              <div className="io"><em>Input</em><pre>{json(s.input)}</pre></div>
              <div className="io"><em>Output</em><pre>{json(s.output)}</pre></div>
            </details>
          ))}
          {evidence && evidence.length > 0 && (
            <div className="sources">
              <strong>Sources</strong>
              <ul>{evidence.map((e, i) => (
                <li key={i}>{e.source}: {e.metric} = {e.value}{e.period && ` (${e.period})`}</li>
              ))}</ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
