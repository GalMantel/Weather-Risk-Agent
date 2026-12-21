import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, BrainCircuit, ChevronDown, Clock, Coins, Cpu, Database, FileSearch, Hash, Wrench } from "lucide-react";
import { useState } from "react";
import type { Evidence, TraceStep } from "../api/types";
import { fmtCompact, fmtMs, fmtUsd } from "../lib/format";
import { estimateCost } from "../lib/pricing";
import { prettyModel } from "../lib/viz";
import { cx } from "./ui";

interface Props {
  steps?: TraceStep[];
  evidence?: Evidence[];
  provider?: string | null;
  traceId?: string | null;
  onOpen?: () => void;
}

const json = (v: unknown) => (typeof v === "string" ? v : JSON.stringify(v, null, 2));

const ICON = { llm: BrainCircuit, tool: Wrench, data: Database, error: AlertTriangle } as const;

export function ReasoningPanel({ steps, evidence, provider, traceId, onOpen }: Props) {
  const [open, setOpen] = useState(false);
  const all = steps ?? [];
  const totalLatency = all.reduce((n, s) => n + (s.latency_ms ?? 0), 0);
  const tokens = all.reduce((n, s) => n + (s.tokens_in ?? 0) + (s.tokens_out ?? 0), 0);
  const cost = all.reduce((n, s) => n + (s.type === "llm" ? estimateCost(s.provider, s.tokens_in, s.tokens_out) ?? 0 : 0), 0);
  const model = provider?.split(":")[1] ?? provider;

  return (
    <div className="reasoning mt-3 pt-3 border-t border-border">
      <button onClick={() => { if (!open) onOpen?.(); setOpen(!open); }}
        className="group flex w-full flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted hover:text-fg cursor-pointer">
        <span className="inline-flex items-center gap-1.5 font-medium text-fg/80 group-hover:text-fg">
          <FileSearch className="size-3.5 text-primary" />
          {open ? "Hide reasoning" : "Show reasoning"}
          <ChevronDown className={cx("size-3.5 transition-transform", open && "rotate-180")} />
        </span>
        {steps && <Chip icon={<Hash className="size-3" />}>{all.length} steps</Chip>}
        {steps && <Chip icon={<Clock className="size-3" />}>{fmtMs(totalLatency)}</Chip>}
        {steps && tokens > 0 && <Chip icon={<Cpu className="size-3" />}>{fmtCompact(tokens)} tokens</Chip>}
        {steps && cost > 0 && <Chip icon={<Coins className="size-3" />}>≈ {fmtUsd(cost, true)}</Chip>}
        {model && <Chip icon={<BrainCircuit className="size-3" />}>{prettyModel(model)}</Chip>}
      </button>

      <AnimatePresence initial={false}>
        {open && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }}
            className="reasoning-body overflow-hidden">
            <div className="pt-3">
              {!steps && <p className="text-xs text-muted">Loading steps…</p>}
              <ol className="relative ml-2 border-l border-border space-y-2.5">
                {all.map((s) => {
                  const Icon = ICON[s.type as keyof typeof ICON] ?? Wrench;
                  const err = s.type === "error" || !!s.error;
                  return (
                    <li key={s.seq} className="relative pl-5">
                      <span className={cx("absolute -left-[9px] top-1.5 size-[17px] rounded-full grid place-items-center ring-4 ring-surface",
                        err ? "bg-critical-soft text-critical-ink" : s.type === "llm" ? "bg-primary-soft text-primary" : "bg-surface-3 text-muted")}>
                        <Icon className="size-2.5" />
                      </span>
                      <details className={cx("step group/step rounded-lg", err && "error")}>
                        <summary className="flex flex-wrap items-center gap-x-2 gap-y-0.5 cursor-pointer list-none py-0.5 text-xs [&::-webkit-details-marker]:hidden">
                          <span className="text-subtle tnum">{s.seq}.</span>
                          <span className="text-muted">{s.type}</span>
                          <strong className={cx("font-semibold", err ? "text-critical-ink" : "text-fg")}>{s.name}</strong>
                          {s.provider && <span className="text-subtle">· {prettyModel(s.provider.split(":")[1] ?? s.provider)}</span>}
                          {s.latency_ms != null && <span className="text-subtle tnum">· {fmtMs(s.latency_ms)}</span>}
                          {s.tokens_in != null && <span className="text-subtle tnum">· {fmtCompact(s.tokens_in)}→{fmtCompact(s.tokens_out ?? 0)} tok</span>}
                          {s.error && <span className="text-critical-ink truncate max-w-full">— {s.error}</span>}
                        </summary>
                        <div className="mt-1.5 grid gap-2 sm:grid-cols-2">
                          <IO label="Input" value={s.input} />
                          <IO label="Output" value={s.output} />
                        </div>
                      </details>
                    </li>
                  );
                })}
              </ol>
              {evidence && evidence.length > 0 && (
                <div className="sources mt-4">
                  <div className="text-[11px] font-semibold uppercase tracking-wide text-subtle mb-1.5">Sources</div>
                  <div className="grid gap-1.5 sm:grid-cols-2">
                    {evidence.map((e, i) => (
                      <div key={i} className="rounded-lg bg-surface-2 px-2.5 py-1.5 text-[11px]">
                        <span className="font-medium text-fg">{e.source}</span>
                        <span className="text-muted"> · {e.metric} = </span>
                        <span className="text-fg tnum">{e.value}</span>
                        {e.period && <span className="text-subtle"> ({e.period})</span>}
                      </div>
                    ))}
                  </div>
                </div>
              )}
              {traceId && <div className="mt-3 text-[10px] text-subtle font-mono">trace {traceId}</div>}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function Chip({ icon, children }: { icon: React.ReactNode; children: React.ReactNode }) {
  return <span className="inline-flex items-center gap-1 rounded-md bg-surface-2 px-1.5 py-0.5 text-[11px] text-muted tnum">{icon}{children}</span>;
}

function IO({ label, value }: { label: string; value: unknown }) {
  if (value == null) return null;
  return (
    <div className="io min-w-0">
      <div className="text-[10px] uppercase tracking-wide text-subtle mb-0.5">{label}</div>
      <pre className="text-[11px] leading-snug bg-surface-2 rounded-md p-2 overflow-auto max-h-48 text-muted">{json(value)}</pre>
    </div>
  );
}
