import { AnimatePresence, motion } from "framer-motion";
import {
  Ban, CheckCircle2, ChevronRight, CircleDashed, Clock, Coins, FlaskConical, ListChecks, Loader2, Play, Target, Timer, X, XCircle,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ApiError, api } from "../../api/client";
import type { EvalResult, EvalRun, EvalStatus } from "../../api/types";
import { ChartCard, ChartTooltip, KpiTile } from "../../components/charts";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorBanner, PageHeader, Progress, Segmented, Skeleton, cx } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { fmtDateTime, fmtMs, fmtPct, fmtRelative, fmtUsd, titleCase } from "../../lib/format";
import { AXIS, GRID, SERIES, prettyModel } from "../../lib/viz";

const TARGET = 0.9;

export function EvalsPage() {
  const [running, setRunning] = useState(false);
  const runs = useAsync(() => api.evalRuns(), [], { pollMs: running ? 2000 : 15_000 });
  const cases = useAsync(() => api.evalCases(), []);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [dialog, setDialog] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);

  const list = runs.data?.runs ?? [];
  const active = list.find((r) => r.status === "running");
  useEffect(() => { setRunning(!!runs.data?.running || !!active); }, [runs.data?.running, active]);
  const finished = list.filter((r) => r.status === "completed");
  const latest = finished[0];
  const prev = finished[1];
  const selected = selectedId ?? active?.id ?? list[0]?.id ?? null;
  const trend = useMemo(() => [...finished].reverse().map((r) => ({ t: r.started_at, score: r.score ?? 0, passed: r.passed, total: r.total })), [finished]);

  const start = async (ids?: string[]) => {
    setStartError(null);
    try {
      const run = await api.startEval(ids);
      setDialog(false);
      setSelectedId(run.id);
      setRunning(true);
      void runs.reload(true);
    } catch (e) {
      setStartError(e instanceof ApiError ? e.message : String(e));
    }
  };

  return (
    <div>
      <PageHeader title="Evaluations" subtitle="Golden questions run end-to-end through the live agent and graded by deterministic checks."
        eyebrow={<Badge tone="primary"><FlaskConical className="size-3" />Quality gate</Badge>}
        actions={<Button variant="primary" className="brand-gradient text-white" icon={<Play className="size-4" />}
          disabled={running} onClick={() => setDialog(true)}>{running ? "Eval running…" : "Run eval"}</Button>} />
      {runs.error && <div className="mb-4"><ErrorBanner message={runs.error} onRetry={() => void runs.reload()} /></div>}

      <AnimatePresence>{active && <LiveRun run={active} onOpen={() => setSelectedId(active.id)} />}</AnimatePresence>

      <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiTile index={0} loading={runs.loading && !runs.data} label="Latest score" icon={<Target className="size-4" />}
          value={fmtPct(latest?.score, 0)} delta={latest?.score != null && prev?.score ? (latest.score - prev.score) / prev.score : null}
          hint={latest ? `${fmtRelative(latest.started_at)} · target ${fmtPct(TARGET, 0)}` : "no completed runs"} trend={trend.map((t) => t.score)} />
        <KpiTile index={1} loading={runs.loading && !runs.data} label="Cases passing" icon={<ListChecks className="size-4" />}
          value={latest ? <span>{latest.passed}<span className="text-base text-muted"> / {latest.total}</span></span> : "–"}
          delta={latest && prev && prev.passed ? (latest.passed - prev.passed) / prev.passed : null} hint="all checks green" />
        <KpiTile index={2} loading={runs.loading && !runs.data} label="Avg case latency" icon={<Timer className="size-4" />} goodWhen="down"
          value={fmtMs(latest?.avg_latency_ms)} delta={latest?.avg_latency_ms && prev?.avg_latency_ms ? (latest.avg_latency_ms - prev.avg_latency_ms) / prev.avg_latency_ms : null} />
        <KpiTile index={3} loading={runs.loading && !runs.data} label="Cost per run" icon={<Coins className="size-4" />} goodWhen="down"
          value={fmtUsd(latest?.cost_usd, true)} hint={latest ? `${prettyModel(latest.model || "unknown")}` : undefined} />
      </div>

      <div className="grid xl:grid-cols-[1.3fr_1fr] gap-6 mt-6">
        <ChartCard title="Score over time" subtitle="Mean check pass-rate per completed run" loading={runs.loading && !runs.data} height={250}
          table={{ columns: ["Run", "Score", "Passed"], rows: [...trend].reverse().map((t) => [fmtDateTime(t.t), fmtPct(t.score, 0), `${t.passed}/${t.total}`]) }}>
          {trend.length < 2 ? <EmptyState title="Run the eval a few times to see a trend" /> : (
            <ResponsiveContainer>
              <LineChart data={trend} margin={{ top: 10, right: 16, bottom: 0, left: -12 }}>
                <CartesianGrid {...GRID} />
                <XAxis dataKey="t" {...AXIS} tickFormatter={(t: string) => new Date(t).toLocaleDateString("en-US", { month: "short", day: "numeric" })} minTickGap={24} />
                <YAxis {...AXIS} axisLine={false} domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]} tickFormatter={(v: number) => `${v * 100}%`} />
                <ReferenceLine y={TARGET} stroke="var(--chart-ink)" strokeWidth={1.5} strokeDasharray="6 4"
                  label={{ value: `Target ${TARGET * 100}%`, position: "insideBottomLeft", fill: "var(--chart-ink)", fontSize: 10 }} />
                <Tooltip cursor={{ stroke: "var(--axis)" }} content={<ChartTooltip labelFormat={fmtDateTime} valueFormat={(v) => fmtPct(v, 0)} />} />
                <Line dataKey="score" name="Score" type="monotone" stroke={SERIES[0]} strokeWidth={2}
                  dot={{ r: 4, fill: SERIES[0], stroke: "var(--surface)", strokeWidth: 2 }} activeDot={{ r: 5, stroke: "var(--surface)", strokeWidth: 2 }} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </ChartCard>

        <Card className="flex flex-col">
          <CardHeader title="Run history" subtitle={`${list.length} runs`} icon={<Clock className="size-4" />} />
          <div className="flex-1 overflow-y-auto max-h-[290px] px-2 pb-2">
            {runs.loading && !runs.data && [0, 1, 2].map((i) => <Skeleton key={i} className="h-12 m-2" />)}
            {runs.data && !list.length && <EmptyState icon={<FlaskConical className="size-5" />} title="No eval runs yet">Click “Run eval” to grade the agent against the golden set.</EmptyState>}
            {list.map((r) => (
              <button key={r.id} onClick={() => setSelectedId(r.id)}
                className={cx("w-full text-left flex items-center gap-3 rounded-xl px-3 py-2.5 transition-colors cursor-pointer", selected === r.id ? "bg-primary-soft" : "hover:bg-surface-2")}>
                <StatusIcon status={r.status} />
                <div className="min-w-0 flex-1">
                  <div className="text-sm text-fg">{fmtDateTime(r.started_at)}</div>
                  <div className="text-[11px] text-muted truncate">{r.triggered_by.replace(/ \(demo-seed\)/, "")} · {prettyModel(r.model || "unknown")}</div>
                </div>
                <div className="text-right">
                  <div className="text-sm font-semibold tnum text-fg">{r.status === "running" ? `${r.completed}/${r.total}` : fmtPct(r.score, 0)}</div>
                  <div className="text-[11px] text-muted tnum">{r.passed}/{r.total} pass</div>
                </div>
              </button>
            ))}
          </div>
        </Card>
      </div>

      {selected && <RunDetail id={selected} live={selected === active?.id} />}

      <AnimatePresence>
        {dialog && <RunDialog cases={cases.data?.cases ?? []} perCase={cases.data?.estimated_cost_per_case ?? null}
          error={startError} onClose={() => { setDialog(false); setStartError(null); }} onStart={(ids) => void start(ids)} />}
      </AnimatePresence>
    </div>
  );
}

function StatusIcon({ status }: { status: EvalStatus }) {
  if (status === "running") return <Loader2 className="size-4 text-primary animate-spin shrink-0" />;
  if (status === "completed") return <CheckCircle2 className="size-4 text-good-ink shrink-0" />;
  if (status === "cancelled") return <Ban className="size-4 text-muted shrink-0" />;
  return <XCircle className="size-4 text-critical-ink shrink-0" />;
}

function LiveRun({ run, onOpen }: { run: EvalRun; onOpen: () => void }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const id = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(id); }, []);
  const elapsed = now - new Date(run.started_at).getTime();
  return (
    <motion.div initial={{ opacity: 0, y: -8, height: 0 }} animate={{ opacity: 1, y: 0, height: "auto" }} exit={{ opacity: 0, height: 0 }} className="mb-6">
      <Card className="relative overflow-hidden p-5 border-primary/40">
        <div className="absolute inset-x-0 top-0 h-0.5 brand-gradient" />
        <div className="flex flex-wrap items-center gap-4 justify-between">
          <div className="flex items-center gap-3">
            <span className="relative flex size-10 rounded-xl bg-primary-soft items-center justify-center">
              <Loader2 className="size-5 text-primary animate-spin" />
            </span>
            <div>
              <div className="text-sm font-semibold text-fg">Eval run in progress</div>
              <div className="text-xs text-muted">Case {Math.min(run.completed + 1, run.total)} of {run.total} · {fmtMs(elapsed)} elapsed · {fmtUsd(run.cost_usd, true)} spent</div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Badge tone="good"><CheckCircle2 className="size-3" />{run.passed} passed</Badge>
            <Badge tone="critical"><XCircle className="size-3" />{run.completed - run.passed} failed</Badge>
            <Button size="sm" onClick={onOpen}>View</Button>
            <Button size="sm" variant="ghost" icon={<Ban className="size-3.5" />} onClick={() => void api.cancelEval(run.id)}>Cancel</Button>
          </div>
        </div>
        <Progress className="mt-4 h-2" value={run.total ? run.completed / run.total : 0} />
      </Card>
    </motion.div>
  );
}

function RunDetail({ id, live }: { id: string; live: boolean }) {
  const { data: r, loading } = useAsync(() => api.evalRun(id), [id, live], { pollMs: live ? 2000 : undefined });
  const [filter, setFilter] = useState<"all" | "failed" | "passed">("all");
  const byCat = useMemo(() => {
    const m = new Map<string, { passed: number; total: number }>();
    for (const x of r?.results ?? []) {
      const e = m.get(x.category) ?? { passed: 0, total: 0 };
      e.total++; e.passed += x.passed ? 1 : 0; m.set(x.category, e);
    }
    return [...m.entries()];
  }, [r]);
  const shown = (r?.results ?? []).filter((x) => filter === "all" || (filter === "failed" ? !x.passed : x.passed));

  return (
    <Card className="mt-6">
      <CardHeader title={r ? `Run · ${fmtDateTime(r.started_at)}` : "Run"} icon={<ListChecks className="size-4" />}
        subtitle={r ? `${titleCase(r.status)} · ${r.passed}/${r.total} cases passed · score ${fmtPct(r.score, 0)} · ${fmtUsd(r.cost_usd, true)}${r.error ? ` · ${r.error}` : ""}` : undefined}
        actions={<Segmented size="sm" value={filter} onChange={setFilter} options={[
          { value: "all", label: "All" }, { value: "failed", label: "Failed" }, { value: "passed", label: "Passed" }]} />} />
      {loading && !r ? <div className="px-5 pb-5"><Skeleton className="h-40" /></div> : r && (
        <div className="px-5 pb-5">
          {byCat.length > 0 && (
            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2 mb-5">
              {byCat.map(([cat, v]) => (
                <div key={cat} className="rounded-xl bg-surface-2 px-3 py-2">
                  <div className="text-[11px] text-muted">{titleCase(cat || "other")}</div>
                  <div className="flex items-baseline justify-between mt-0.5">
                    <span className="text-sm font-semibold text-fg tnum">{v.passed}/{v.total}</span>
                    {v.passed === v.total ? <CheckCircle2 className="size-3.5 text-good-ink" /> : <XCircle className="size-3.5 text-critical-ink" />}
                  </div>
                </div>
              ))}
            </div>
          )}
          <div className="rounded-xl border border-border divide-y divide-border overflow-hidden">
            {shown.map((x) => <CaseRow key={x.id} r={x} />)}
            {live && Array.from({ length: Math.max(0, r.total - r.results.length) }).map((_, i) => (
              <div key={`p${i}`} className="flex items-center gap-3 px-4 py-3 text-sm text-subtle">
                {i === 0 ? <Loader2 className="size-4 animate-spin text-primary" /> : <CircleDashed className="size-4" />}
                {i === 0 ? "Running…" : "Queued"}
              </div>
            ))}
            {!shown.length && !live && <EmptyState title={filter === "failed" ? "No failures in this run" : "No results"} />}
          </div>
        </div>
      )}
    </Card>
  );
}

function CaseRow({ r }: { r: EvalResult }) {
  const [open, setOpen] = useState(false);
  return (
    <div>
      <button onClick={() => setOpen(!open)} className="w-full flex items-center gap-3 px-4 py-3 text-left hover:bg-surface-2 cursor-pointer">
        <ChevronRight className={cx("size-4 text-subtle transition-transform", open && "rotate-90")} />
        {r.passed ? <CheckCircle2 className="size-4 text-good-ink shrink-0" /> : <XCircle className="size-4 text-critical-ink shrink-0" />}
        <div className="min-w-0 flex-1">
          <div className="text-sm text-fg truncate">{r.question}</div>
          <div className="text-[11px] text-muted">{r.case_id} · {titleCase(r.category || "other")}</div>
        </div>
        <div className="hidden sm:flex items-center gap-1">
          {r.checks.map((c) => <span key={c.name} title={`${c.name}: ${c.detail}`} className={cx("size-2 rounded-full", c.passed ? "bg-good" : "bg-critical")} />)}
        </div>
        <span className="w-12 text-right text-sm font-semibold tnum text-fg">{fmtPct(r.score, 0)}</span>
        <span className="w-16 text-right text-xs tnum text-muted hidden md:block">{fmtMs(r.latency_ms)}</span>
        <span className="w-16 text-right text-xs tnum text-muted hidden md:block">{fmtUsd(r.cost_usd, true)}</span>
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
            <div className="px-4 pb-4 pl-15 grid lg:grid-cols-2 gap-4">
              <div>
                <div className="text-[11px] font-semibold uppercase tracking-wide text-subtle mb-2">Checks</div>
                <ul className="space-y-1.5">
                  {r.checks.map((c) => (
                    <li key={c.name} className="flex items-start gap-2 text-xs">
                      {c.passed ? <CheckCircle2 className="size-3.5 text-good-ink mt-0.5 shrink-0" /> : <XCircle className="size-3.5 text-critical-ink mt-0.5 shrink-0" />}
                      <span><b className="font-mono text-fg">{c.name}</b> <span className="text-muted">— {c.detail}</span></span>
                    </li>
                  ))}
                </ul>
                {r.error && <div className="mt-3 rounded-lg bg-critical-soft text-critical-ink text-xs px-3 py-2">{r.error}</div>}
              </div>
              <div>
                <div className="text-[11px] font-semibold uppercase tracking-wide text-subtle mb-2">Agent output</div>
                <div className="flex flex-wrap gap-1.5 mb-2">
                  {r.intent && <Badge>intent: {r.intent}</Badge>}
                  {r.tools.map((t) => <Badge key={t} tone="primary">{t}</Badge>)}
                </div>
                <p className="text-xs text-muted leading-relaxed whitespace-pre-wrap">{r.answer || "–"}</p>
                {r.trace_id && <div className="mt-2 text-[10px] font-mono text-subtle">trace {r.trace_id}</div>}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function RunDialog({ cases, perCase, error, onClose, onStart }: {
  cases: { id: string; category: string; question: string; setup: string[]; checks: string[] }[];
  perCase: number | null; error: string | null; onClose: () => void; onStart: (ids?: string[]) => void;
}) {
  const [picked, setPicked] = useState<Set<string>>(() => new Set(cases.map((c) => c.id)));
  const [busy, setBusy] = useState(false);
  useEffect(() => { setPicked(new Set(cases.map((c) => c.id))); }, [cases]);
  useEffect(() => { if (error) setBusy(false); }, [error]);
  const n = picked.size;
  const all = n === cases.length;
  return (
    <>
      <motion.div className="fixed inset-0 z-40 bg-black/40 backdrop-blur-sm" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={onClose} />
      <motion.div role="dialog" aria-modal aria-label="Run eval"
        className="fixed z-50 left-1/2 top-1/2 w-[min(640px,calc(100vw-2rem))] max-h-[85vh] flex flex-col rounded-2xl border border-border bg-surface shadow-pop"
        initial={{ opacity: 0, scale: 0.96, x: "-50%", y: "-46%" }} animate={{ opacity: 1, scale: 1, x: "-50%", y: "-50%" }} exit={{ opacity: 0, scale: 0.96, x: "-50%", y: "-46%" }}>
        <div className="flex items-start justify-between p-5 border-b border-border">
          <div>
            <h2 className="text-lg font-semibold text-fg">Run evaluation</h2>
            <p className="text-sm text-muted mt-0.5">Each case runs through the live agent with real LLM calls.</p>
          </div>
          <button onClick={onClose} aria-label="Close" className="p-1.5 rounded-lg text-muted hover:text-fg hover:bg-surface-2 cursor-pointer"><X className="size-5" /></button>
        </div>
        <div className="px-5 pt-4 flex items-center justify-between">
          <span className="text-xs font-medium text-muted">{n} of {cases.length} cases selected</span>
          <button className="text-xs text-primary hover:underline cursor-pointer"
            onClick={() => setPicked(all ? new Set() : new Set(cases.map((c) => c.id)))}>{all ? "Clear all" : "Select all"}</button>
        </div>
        <div className="flex-1 overflow-y-auto px-3 py-2">
          {cases.map((c) => (
            <label key={c.id} className="flex items-start gap-3 rounded-xl px-2 py-2 hover:bg-surface-2 cursor-pointer">
              <input type="checkbox" className="mt-1 accent-[var(--primary)]" checked={picked.has(c.id)}
                onChange={(e) => { const s = new Set(picked); if (e.target.checked) s.add(c.id); else s.delete(c.id); setPicked(s); }} />
              <div className="min-w-0">
                <div className="text-sm text-fg">{c.question}</div>
                <div className="text-[11px] text-muted mt-0.5">
                  <Badge className="mr-1.5">{titleCase(c.category)}</Badge>
                  {c.checks.length} checks{c.setup.length > 0 && ` · ${c.setup.length} setup turn`}
                </div>
              </div>
            </label>
          ))}
        </div>
        <div className="p-5 border-t border-border">
          {error && <div className="mb-3 rounded-lg bg-critical-soft text-critical-ink text-sm px-3 py-2" role="alert">{error}</div>}
          <div className="flex items-center justify-between gap-4">
            <div className="text-xs text-muted">
              Estimated cost <b className="text-fg tnum">{perCase != null ? `≈ ${fmtUsd(perCase * n, true)}` : "unknown"}</b>
              <span className="block text-[11px] text-subtle">~{Math.max(1, Math.round((n * 9) / 60))} min · results stream in live</span>
            </div>
            <div className="flex gap-2">
              <Button onClick={onClose}>Cancel</Button>
              <Button variant="primary" className="brand-gradient text-white" disabled={!n} loading={busy} icon={<Play className="size-4" />}
                onClick={() => { setBusy(true); onStart(all ? undefined : [...picked]); }}>Start {n} cases</Button>
            </div>
          </div>
        </div>
      </motion.div>
    </>
  );
}
