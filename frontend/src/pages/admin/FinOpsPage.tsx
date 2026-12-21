import { AlertTriangle, Coins, Cpu, Database, GitBranch, Layers, Receipt, ShieldCheck, Tags, TrendingUp } from "lucide-react";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../../api/client";
import { ChartCard, ChartTooltip, KpiTile, Legend, ShareBar } from "../../components/charts";
import { Badge, Card, CardHeader, EmptyState, ErrorBanner, PageHeader, Progress, Segmented, Skeleton, cx } from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { fmtCompact, fmtDay, fmtInt, fmtMs, fmtPct, fmtUsd, titleCase } from "../../lib/format";
import { AXIS, GRID, modelColor, prettyModel } from "../../lib/viz";
import { RANGES } from "./DashboardPage";

export function FinOpsPage() {
  const [days, setDays] = useState(30);
  const { data: f, error, loading, reload } = useAsync(() => api.finops(days), [days]);
  const k = f?.kpis;
  const models = f?.models ?? [];
  const priced = models.filter((m) => !(f?.unpriced_models ?? []).includes(m));
  const stack = (f?.daily ?? []).map((d) => ({ date: d.date, ...d.costs, total: d.total }));
  const tick = days > 30 ? 14 : days > 7 ? 5 : 1;
  const tokensTotal = (k?.tokens_in.value ?? 0) + (k?.tokens_out.value ?? 0);
  const tokensPrev = (k?.tokens_in.previous ?? 0) + (k?.tokens_out.previous ?? 0);

  return (
    <div>
      <PageHeader title="FinOps" subtitle="Estimated LLM spend from recorded token usage × list prices per model."
        eyebrow={<Badge tone="primary"><Coins className="size-3" />Cost intelligence</Badge>}
        actions={<Segmented value={days} onChange={setDays} options={RANGES} />} />
      {error && <div className="mb-4"><ErrorBanner message={error} onRetry={() => void reload()} /></div>}

      <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
        <KpiTile index={0} loading={loading && !f} label={`LLM spend · ${days}d`} icon={<Receipt className="size-4" />} goodWhen="down"
          value={fmtUsd(k?.spend.value)} delta={k?.spend.delta} hint={`vs ${fmtUsd(k?.spend.previous)} previous`} trend={(f?.daily ?? []).map((d) => d.total)} />
        <KpiTile index={1} loading={loading && !f} label="Projected 30-day run-rate" icon={<TrendingUp className="size-4" />}
          value={fmtUsd(k?.projected_30d)} hint={`≈ ${fmtUsd((k?.projected_30d ?? 0) * 12.17)} / year at current pace`} />
        <KpiTile index={2} loading={loading && !f} label="Cost per answered query" icon={<Coins className="size-4" />} goodWhen="down"
          value={fmtUsd(k?.cost_per_query.value, true)} delta={k?.cost_per_query.delta} hint={`${fmtInt(k?.queries.value)} queries`}
          trend={(f?.daily ?? []).map((d) => (d.queries ? d.total / d.queries : 0))} />
        <KpiTile index={3} loading={loading && !f} label="Tokens processed" icon={<Cpu className="size-4" />} goodWhen="neutral"
          value={fmtCompact(tokensTotal)} delta={tokensPrev ? (tokensTotal - tokensPrev) / tokensPrev : null}
          hint={`${fmtCompact(k?.tokens_in.value)} in · ${fmtCompact(k?.tokens_out.value)} out`} trend={(f?.daily ?? []).map((d) => d.tokens_in + d.tokens_out)} />
      </div>

      <div className="grid xl:grid-cols-[1.6fr_1fr] gap-6 mt-6">
        <ChartCard title="Daily spend by model" subtitle="Stacked estimated cost (USD)" loading={loading && !f} height={280}
          legend={<Legend items={priced.map((m) => ({ label: prettyModel(m), color: modelColor(m, models) }))} />}
          table={{ columns: ["Day", ...priced.map(prettyModel), "Total"], rows: (f?.daily ?? []).map((d) => [fmtDay(d.date), ...priced.map((m) => fmtUsd(d.costs[m] ?? 0, true)), fmtUsd(d.total, true)]) }}>
          <ResponsiveContainer>
            <BarChart data={stack} margin={{ top: 4, right: 8, bottom: 0, left: -12 }} barCategoryGap="22%">
              <CartesianGrid {...GRID} />
              <XAxis dataKey="date" {...AXIS} tickFormatter={fmtDay} interval={tick - 1} />
              <YAxis {...AXIS} axisLine={false} tickFormatter={(v: number) => `$${v.toFixed(v < 1 ? 2 : 0)}`} />
              <Tooltip cursor={{ fill: "var(--surface-2)" }}
                content={<ChartTooltip labelFormat={fmtDay} valueFormat={(v) => fmtUsd(v, true)} total={(p) => fmtUsd(p.reduce((s, x) => s + Number(x.value ?? 0), 0), true)} />} />
              {priced.map((m, i) => (
                <Bar key={m} dataKey={m} name={prettyModel(m)} stackId="c" fill={modelColor(m, models)} maxBarSize={24}
                  stroke="var(--surface)" strokeWidth={1} radius={i === priced.length - 1 ? [4, 4, 0, 0] : undefined} />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <Card>
          <CardHeader title="Spend share by model" subtitle={`Primary: ${f?.reliability.primary_model ? prettyModel(f.reliability.primary_model) : "–"}`} icon={<Layers className="size-4" />} />
          <div className="px-5 pb-5">
            {loading && !f ? <Skeleton className="h-28" /> : !f?.by_model.length ? <EmptyState title="No LLM usage in this period" /> : (<>
              <ShareBar format={(v) => fmtUsd(v)} parts={f.by_model.filter((m) => m.cost > 0).map((m) => ({ label: prettyModel(m.model), value: m.cost, color: modelColor(m.model, models) }))} />
              <table className="w-full text-xs mt-5">
                <thead><tr className="text-muted">
                  <th className="text-left font-medium pb-2">Model</th><th className="text-right font-medium pb-2">Calls</th>
                  <th className="text-right font-medium pb-2">Avg latency</th><th className="text-right font-medium pb-2">Cost</th></tr></thead>
                <tbody>
                  {f.by_model.map((m) => (
                    <tr key={m.model} className="border-t border-border">
                      <td className="py-2">
                        <span className="inline-flex items-center gap-2 text-fg font-medium">
                          <span className="size-2.5 rounded-[3px]" style={{ background: modelColor(m.model, models) }} />{prettyModel(m.model)}
                          {m.is_primary && <Badge tone="primary">primary</Badge>}
                        </span>
                        <div className="text-[10px] text-subtle ml-4.5">{m.provider} · {fmtCompact(m.tokens_in + m.tokens_out)} tokens</div>
                      </td>
                      <td className="py-2 text-right tnum text-muted">{fmtInt(m.calls)}</td>
                      <td className="py-2 text-right tnum text-muted">{fmtMs(m.avg_latency_ms)}</td>
                      <td className="py-2 text-right tnum font-semibold text-fg">{fmtUsd(m.cost)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>)}
          </div>
        </Card>
      </div>

      <div className="grid xl:grid-cols-3 gap-6 mt-6">
        <Card>
          <CardHeader title="Fallback & reliability" subtitle="How often the chain left the primary model" icon={<GitBranch className="size-4" />} />
          <div className="px-5 pb-5">
            {loading && !f ? <Skeleton className="h-32" /> : f && (<>
              <div className="flex items-end justify-between">
                <div>
                  <div className="text-3xl font-semibold text-fg tnum">{fmtPct(f.reliability.fallback_rate)}</div>
                  <div className="text-xs text-muted">{fmtInt(f.reliability.fallback_queries)} of {fmtInt(k?.queries.value)} queries used a fallback model</div>
                </div>
                <Badge tone={f.reliability.fallback_rate < 0.1 ? "good" : f.reliability.fallback_rate < 0.25 ? "warning" : "critical"}>
                  {f.reliability.fallback_rate < 0.1 ? <ShieldCheck className="size-3" /> : <AlertTriangle className="size-3" />}
                  {f.reliability.fallback_rate < 0.1 ? "Healthy" : f.reliability.fallback_rate < 0.25 ? "Watch" : "High"}
                </Badge>
              </div>
              <Progress className="mt-3" value={f.reliability.fallback_rate} />
              <div className="grid grid-cols-2 gap-3 mt-5">
                <MiniStat label="Failed LLM attempts" value={fmtInt(f.reliability.failed_attempts)} />
                <MiniStat label="Time lost to retries" value={fmtMs(f.reliability.failed_latency_ms)} />
              </div>
              {f.reliability.failed_by_model.length > 0 && (
                <div className="mt-4 space-y-1.5">
                  {f.reliability.failed_by_model.slice(0, 4).map((m) => (
                    <div key={m.model} className="flex items-center justify-between text-xs">
                      <span className="text-muted">{prettyModel(m.model)}</span><span className="tnum text-fg">{fmtInt(m.count)} failures</span>
                    </div>
                  ))}
                </div>
              )}
            </>)}
          </div>
        </Card>

        <Card>
          <CardHeader title="Spend by agent stage" subtitle="Planning call vs. answer-writing call" icon={<Layers className="size-4" />} />
          <div className="px-5 pb-5 space-y-4">
            {loading && !f && <Skeleton className="h-24" />}
            {(f?.by_stage ?? []).map((s) => {
              const share = k?.spend.value ? s.cost / k.spend.value : 0;
              return (
                <div key={s.stage}>
                  <div className="flex items-center justify-between text-sm">
                    <span className="font-medium text-fg">{titleCase(s.stage)}</span>
                    <span className="tnum text-fg font-semibold">{fmtUsd(s.cost)}<span className="text-muted font-normal text-xs"> · {fmtPct(share, 0)}</span></span>
                  </div>
                  <div className="mt-1.5 h-2 rounded-full bg-surface-3"><div className="h-full rounded-full" style={{ width: `${share * 100}%`, background: "var(--series-1)" }} /></div>
                  <div className="mt-1 text-[11px] text-muted tnum">
                    {fmtInt(s.calls)} calls · avg {fmtCompact(s.calls ? s.tokens_in / s.calls : 0)} in / {fmtCompact(s.calls ? s.tokens_out / s.calls : 0)} out tokens
                  </div>
                </div>
              );
            })}
            {f && (
              <div className="rounded-xl bg-primary-soft text-xs text-fg p-3 leading-relaxed">
                <b>Optimization hint:</b> answer calls carry most input tokens (tool results). Trimming tool payloads or caching the static system prompt cuts spend without changing the model.
              </div>
            )}
          </div>
        </Card>

        <Card>
          <CardHeader title="Most expensive conversations" subtitle={`Top 5 in the last ${days} days`} icon={<Receipt className="size-4" />} />
          <div className="px-5 pb-4">
            {loading && !f && <Skeleton className="h-32" />}
            {f && !f.top_sessions.length && <EmptyState title="No conversations yet" />}
            <ol className="space-y-1">
              {(f?.top_sessions ?? []).map((s, i) => (
                <li key={s.session_id} className="flex items-center gap-3 py-1.5">
                  <span className="size-6 rounded-md bg-surface-2 grid place-items-center text-[11px] tnum text-muted">{i + 1}</span>
                  <div className="min-w-0 flex-1">
                    <div className="text-sm text-fg truncate">{s.title.replace(/\u200b/g, "")}</div>
                    <div className="text-[11px] text-muted">{s.username ? `@${s.username} · ` : ""}{s.queries} {s.queries === 1 ? "query" : "queries"}</div>
                  </div>
                  <span className="tnum text-sm font-semibold text-fg">{fmtUsd(s.cost, true)}</span>
                </li>
              ))}
            </ol>
          </div>
        </Card>
      </div>

      <div className="grid xl:grid-cols-2 gap-6 mt-6">
        <Card>
          <CardHeader title="Price table" subtitle="USD per 1M tokens · override with MODEL_PRICING_JSON" icon={<Tags className="size-4" />} />
          <div className="px-5 pb-4">
            {(f?.unpriced_models.length ?? 0) > 0 && (
              <div className="mb-3 flex items-start gap-2 rounded-lg bg-warning-soft text-warning-ink text-xs px-3 py-2">
                <AlertTriangle className="size-3.5 mt-0.5 shrink-0" />
                <span>No price for: <b>{f!.unpriced_models.join(", ")}</b>. Their usage is counted at $0 (legacy rows recorded without a model name).</span>
              </div>
            )}
            <table className="w-full text-xs">
              <thead><tr className="text-muted"><th className="text-left font-medium pb-2">Model</th><th className="text-right font-medium pb-2">Input</th><th className="text-right font-medium pb-2">Output</th><th className="pb-2" /></tr></thead>
              <tbody>
                {(f?.pricing ?? []).map((p) => (
                  <tr key={p.model} className={cx("border-t border-border", !p.in_use && "opacity-60")}>
                    <td className="py-1.5 text-fg">{prettyModel(p.model)}</td>
                    <td className="py-1.5 text-right tnum text-muted">${p.input_per_mtok.toFixed(2)}</td>
                    <td className="py-1.5 text-right tnum text-muted">${p.output_per_mtok.toFixed(2)}</td>
                    <td className="py-1.5 text-right">{p.in_use && <Badge tone="good">in use</Badge>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
        <Card>
          <CardHeader title="External data cache" subtitle="Cached API responses avoid repeat calls to Open-Meteo / NWS" icon={<Database className="size-4" />} />
          <div className="px-5 pb-5 space-y-3">
            {loading && !f && <Skeleton className="h-24" />}
            {f && !f.cache.length && <EmptyState title="Cache is empty" />}
            {(f?.cache ?? []).map((c) => (
              <div key={c.source}>
                <div className="flex justify-between text-sm"><span className="text-fg font-medium">{c.source}</span>
                  <span className="text-xs text-muted tnum">{c.fresh}/{c.entries} fresh</span></div>
                <Progress className="mt-1.5" tone="good" value={c.entries ? c.fresh / c.entries : 0} />
              </div>
            ))}
            {f && f.cache.length > 0 && <p className="text-[11px] text-subtle">Stale entries are still served as a fallback when an upstream API fails, and flagged in the answer's data coverage.</p>}
          </div>
        </Card>
      </div>
    </div>
  );
}

function MiniStat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-surface-2 p-3">
      <div className="text-[11px] text-muted">{label}</div>
      <div className="text-lg font-semibold text-fg tnum mt-0.5">{value}</div>
    </div>
  );
}
