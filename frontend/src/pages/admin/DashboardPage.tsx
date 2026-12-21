import { Activity, CheckCircle2, Clock, Database, Gauge, Server, Timer, Users, Wrench, XCircle, Zap } from "lucide-react";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../../api/client";
import { ChartCard, ChartTooltip, KpiTile, Legend } from "../../components/charts";
import { Badge, BandChip, Card, CardHeader, ErrorBanner, PageHeader, Segmented, Skeleton, cx } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { fmtDay, fmtInt, fmtMs, fmtPct, fmtRelative, initials } from "../../lib/format";
import { AXIS, BAND_STYLE, GRID, SERIES, bandOf } from "../../lib/viz";
import { AlertsFeed } from "../RiskMapPage";

export const RANGES = [{ value: 7, label: "7d" }, { value: 30, label: "30d" }, { value: 90, label: "90d" }];

export function DashboardPage() {
  const [days, setDays] = useState(30);
  const { data: d, error, loading, reload } = useAsync(() => api.dashboard(days), [days], { pollMs: 60_000 });
  const health = useAsync(() => api.health(), [], { pollMs: 30_000 });
  const k = d?.kpis;
  const daily = d?.daily ?? [];
  const tick = days > 30 ? 14 : days > 7 ? 5 : 1;

  return (
    <div>
      <PageHeader title="Operations Dashboard" subtitle="Agent usage, reliability and the state of the hub network."
        eyebrow={<Badge tone="primary"><Activity className="size-3" />Live · refreshes every minute</Badge>}
        actions={<Segmented value={days} onChange={setDays} options={RANGES} />} />
      {error && <div className="mb-4"><ErrorBanner message={error} onRetry={() => void reload()} /></div>}

      <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiTile index={0} loading={loading && !d} label="Agent queries" icon={<Zap className="size-4" />}
          value={fmtInt(k?.queries.value)} delta={k?.queries.delta} hint={`vs previous ${days} days`} trend={daily.map((x) => x.queries)} />
        <KpiTile index={1} loading={loading && !d} label="Active users" icon={<Users className="size-4" />}
          value={fmtInt(k?.active_users.value)} delta={k?.active_users.delta} hint={`${fmtInt(k?.sessions.value)} conversations`} trend={daily.map((x) => x.users)} />
        <KpiTile index={2} loading={loading && !d} label="Success rate" icon={<CheckCircle2 className="size-4" />}
          value={fmtPct(k?.success_rate.value)} delta={k?.success_rate.delta} hint="answered without LLM outage"
          trend={daily.map((x) => (x.queries ? 1 - x.errors / x.queries : 1))} />
        <KpiTile index={3} loading={loading && !d} label="p95 response time" icon={<Timer className="size-4" />} goodWhen="down"
          value={fmtMs(k?.p95_ms.value)} delta={k?.p95_ms.delta} hint={`p50 ${fmtMs(k?.p50_ms.value)}`} trend={daily.map((x) => x.p95_ms ?? 0)} />
      </div>

      <div className="grid xl:grid-cols-2 gap-6 mt-6">
        <ChartCard title="Queries per day" subtitle="Answered vs. failed agent runs" loading={loading && !d}
          legend={<Legend items={[{ label: "Answered", color: SERIES[0] }, { label: "Failed", color: SERIES[1] }]} />}
          table={{ columns: ["Day", "Answered", "Failed"], rows: daily.map((x) => [fmtDay(x.date), x.queries - x.errors, x.errors]) }}>
          <ResponsiveContainer>
            <BarChart data={daily.map((x) => ({ ...x, ok: x.queries - x.errors }))} margin={{ top: 4, right: 8, bottom: 0, left: -20 }} barCategoryGap="22%">
              <CartesianGrid {...GRID} />
              <XAxis dataKey="date" {...AXIS} tickFormatter={fmtDay} interval={tick - 1} />
              <YAxis {...AXIS} axisLine={false} allowDecimals={false} />
              <Tooltip cursor={{ fill: "var(--surface-2)" }} content={<ChartTooltip labelFormat={fmtDay} total={(p) => fmtInt(p.reduce((s, x) => s + Number(x.value ?? 0), 0))} />} />
              <Bar dataKey="ok" name="Answered" stackId="q" fill={SERIES[0]} maxBarSize={24} stroke="var(--surface)" strokeWidth={1} />
              <Bar dataKey="errors" name="Failed" stackId="q" fill={SERIES[1]} maxBarSize={24} radius={[4, 4, 0, 0]} stroke="var(--surface)" strokeWidth={1} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Response time" subtitle="End-to-end agent latency per day" loading={loading && !d}
          legend={<Legend items={[{ label: "p50", color: SERIES[0], kind: "line" }, { label: "p95", color: SERIES[3], kind: "line" }]} />}
          table={{ columns: ["Day", "p50", "p95"], rows: daily.map((x) => [fmtDay(x.date), fmtMs(x.p50_ms), fmtMs(x.p95_ms)]) }}>
          <ResponsiveContainer>
            <LineChart data={daily} margin={{ top: 4, right: 12, bottom: 0, left: -8 }}>
              <CartesianGrid {...GRID} />
              <XAxis dataKey="date" {...AXIS} tickFormatter={fmtDay} interval={tick - 1} />
              <YAxis {...AXIS} axisLine={false} tickFormatter={(v: number) => `${Math.round(v / 1000)}s`} />
              <Tooltip cursor={{ stroke: "var(--axis)" }} content={<ChartTooltip labelFormat={fmtDay} valueFormat={(v) => fmtMs(v)} />} />
              <Line dataKey="p50_ms" name="p50" stroke={SERIES[0]} strokeWidth={2} dot={false} connectNulls activeDot={{ r: 4, stroke: "var(--surface)", strokeWidth: 2 }} />
              <Line dataKey="p95_ms" name="p95" stroke={SERIES[3]} strokeWidth={2} dot={false} connectNulls activeDot={{ r: 4, stroke: "var(--surface)", strokeWidth: 2 }} />
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      <div className="grid xl:grid-cols-3 gap-6 mt-6">
        <ChartCard title="Tool usage" subtitle="Calls per agent tool" icon={<Wrench className="size-4" />} loading={loading && !d} height={240}
          table={{ columns: ["Tool", "Calls", "Errors", "p50"], rows: (d?.top_tools ?? []).map((t) => [t.name, t.calls, t.errors, fmtMs(t.p50_ms)]) }}>
          <ResponsiveContainer>
            <BarChart data={d?.top_tools ?? []} layout="vertical" margin={{ top: 0, right: 36, bottom: 0, left: 8 }}>
              <XAxis type="number" hide />
              <YAxis type="category" dataKey="name" {...AXIS} axisLine={false} width={118} />
              <Tooltip cursor={{ fill: "var(--surface-2)" }} content={<ChartTooltip />} />
              <Bar dataKey="calls" name="Calls" fill={SERIES[0]} barSize={14} radius={[0, 4, 4, 0]}
                label={{ position: "right", fill: "var(--chart-ink)", fontSize: 11 }} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="When analysts ask" subtitle="Queries by hour of day (UTC)" icon={<Clock className="size-4" />} loading={loading && !d} height={240}
          table={{ columns: ["Hour (UTC)", "Queries"], rows: (d?.by_hour ?? []).map((h) => [`${String(h.hour).padStart(2, "0")}:00`, h.queries]) }}>
          <ResponsiveContainer>
            <BarChart data={d?.by_hour ?? []} margin={{ top: 4, right: 4, bottom: 0, left: -24 }} barCategoryGap="12%">
              <CartesianGrid {...GRID} />
              <XAxis dataKey="hour" {...AXIS} interval={3} tickFormatter={(h: number) => `${h}h`} />
              <YAxis {...AXIS} axisLine={false} allowDecimals={false} />
              <Tooltip cursor={{ fill: "var(--surface-2)" }} content={<ChartTooltip labelFormat={(h) => `${h.padStart(2, "0")}:00 UTC`} />} />
              <Bar dataKey="queries" name="Queries" fill={SERIES[0]} radius={[4, 4, 0, 0]} maxBarSize={14} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <Card>
          <CardHeader title="Top users" subtitle={`Queries in the last ${days} days`} icon={<Users className="size-4" />} />
          <div className="px-5 pb-4 space-y-3">
            {loading && !d && [0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-8" />)}
            {(d?.by_user ?? []).slice(0, 6).map((u) => {
              const max = d!.by_user[0]?.queries || 1;
              return (
                <div key={u.username} className="flex items-center gap-3">
                  <span className="size-7 rounded-full bg-surface-3 grid place-items-center text-[10px] font-semibold text-muted">{initials(u.username)}</span>
                  <div className="flex-1 min-w-0">
                    <div className="flex justify-between text-xs"><span className="text-fg font-medium">{u.username.startsWith("(") ? u.username : `@${u.username}`}</span><span className="tnum text-muted">{fmtInt(u.queries)}</span></div>
                    <div className="mt-1 h-1.5 rounded-full bg-surface-3"><div className="h-full rounded-full" style={{ width: `${(u.queries / max) * 100}%`, background: SERIES[0] }} /></div>
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      </div>

      <div className="grid xl:grid-cols-3 gap-6 mt-6">
        <Card>
          <CardHeader title="Network risk now" subtitle={d ? `${d.hubs_scored} of ${d.hubs_total} hubs scored` : undefined} icon={<Gauge className="size-4" />} />
          <div className="px-5 pb-5">
            {d && <RiskBandBar bands={d.risk_bands} />}
            <ul className="mt-4 space-y-2">
              {(d?.top_risk_hubs ?? []).map((h) => (
                <li key={h.hub} className="flex items-center justify-between text-sm">
                  <span className="text-fg">{h.hub}<span className="text-muted">, {h.state}</span></span>
                  <span className="flex items-center gap-2"><span className="tnum text-xs font-semibold text-fg">{h.score.toFixed(1)}</span><BandChip band={h.band} /></span>
                </li>
              ))}
            </ul>
          </div>
        </Card>
        <Card>
          <CardHeader title="Recent alerts" subtitle="Score changes delivered to subscribers" icon={<Activity className="size-4" />} />
          <div className="px-5 pb-3">
            <AlertsFeed compact loading={loading && !d} alerts={(d?.alerts ?? []).map((a) => ({ ...a, hub_id: 0, hub_slug: null, delivery_info: null }))} />
          </div>
        </Card>
        <Card>
          <CardHeader title="System health" icon={<Server className="size-4" />} />
          <div className="px-5 pb-5 space-y-3">
            <HealthRow icon={<Database className="size-4" />} label="Database" ok={health.data?.db === "ok"} value={health.data?.db ?? "…"} />
            <HealthRow icon={<Zap className="size-4" />} label="LLM chain" ok={!!health.data && health.data.llm !== "unavailable"} value={health.data?.llm ?? "…"} />
            <HealthRow icon={<Clock className="size-4" />} label="Daily scheduler" ok={!!health.data?.scheduler} value={health.data?.scheduler ? "running" : "off"} />
            <HealthRow icon={<Activity className="size-4" />} label="Last score refresh" ok={d?.last_job?.status === "ok"}
              value={d?.last_job ? `${fmtRelative(d.last_job.started_at)} · ${fmtMs(d.last_job.duration_ms)}` : "never"} />
            {(d?.errors.length ?? 0) > 0 && (
              <div className="pt-3 border-t border-border">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-subtle mb-2">Top errors</div>
                {d!.errors.slice(0, 4).map((e) => (
                  <div key={e.name} className="flex justify-between text-xs py-0.5"><span className="text-muted font-mono">{e.name}</span><span className="tnum text-fg">{e.count}</span></div>
                ))}
              </div>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}

function HealthRow({ icon, label, value, ok }: { icon: React.ReactNode; label: string; value: string; ok: boolean }) {
  return (
    <div className="flex items-start gap-3">
      <span className={cx("size-8 shrink-0 rounded-lg grid place-items-center", ok ? "bg-good-soft text-good-ink" : "bg-critical-soft text-critical-ink")}>{icon}</span>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-1.5 text-xs text-muted">{label}{ok ? <CheckCircle2 className="size-3 text-good-ink" /> : <XCircle className="size-3 text-critical-ink" />}</div>
        <div className="text-sm text-fg break-words">{value}</div>
      </div>
    </div>
  );
}

/** Tall segmented bar: one whole (all hubs) split by band, each part labeled with its count. */
function RiskBandBar({ bands }: { bands: { band: string; hubs: number }[] }) {
  const total = bands.reduce((s, b) => s + b.hubs, 0) || 1;
  return (
    <div>
      <div className="flex h-7 gap-0.5" role="img" aria-label={bands.map((b) => `${b.band}: ${b.hubs} hubs`).join(", ")}>
        {bands.filter((b) => b.hubs > 0).map((b) => {
          const s = BAND_STYLE[bandOf(b.band) ?? "low"];
          return (
            <div key={b.band} className="h-full rounded-[4px] flex items-center px-2 text-[11px] font-semibold transition-[width] duration-700"
              style={{ width: `${(b.hubs / total) * 100}%`, background: s.fill, color: b.band.toLowerCase() === "moderate" ? "#0b0b0b" : "#fff" }}
              title={`${s.label}: ${b.hubs} hubs`}>{b.hubs}</div>
          );
        })}
      </div>
      <div className="mt-2.5"><Legend items={bands.map((b) => { const s = BAND_STYLE[bandOf(b.band) ?? "low"]; return { label: s.label, color: s.fill }; })} /></div>
    </div>
  );
}
