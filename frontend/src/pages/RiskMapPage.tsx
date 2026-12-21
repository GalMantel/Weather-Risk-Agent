import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, ArrowDownRight, ArrowUpRight, Bell, Clock, MapPin, Radar, Waves, X } from "lucide-react";
import { useMemo, useState } from "react";
import { Area, AreaChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../api/client";
import type { Alert, Hub } from "../api/types";
import { ChartTooltip, DataTable, KpiTile, Legend } from "../components/charts";
import { UsMap } from "../components/map/UsMap";
import { Badge, BandChip, Card, CardHeader, EmptyState, ErrorBanner, PageHeader, ScoreBar, Segmented, Skeleton, cx } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { fmtDay, fmtRelative, titleCase } from "../lib/format";
import { AXIS, BANDS, BAND_STYLE, GRID, HAZARD_LABEL, bandFromScore, bandOf } from "../lib/viz";

type Metric = "current" | "exposure";
type SortKey = "score" | "name";

export function RiskMapPage() {
  const hubs = useAsync(() => api.hubs(), []);
  const alerts = useAsync(() => api.alerts().catch(() => [] as Alert[]), []);
  const [metric, setMetric] = useState<Metric>("current");
  const [sort, setSort] = useState<SortKey>("score");
  const [selected, setSelected] = useState<Hub | null>(null);

  const list = useMemo(() => {
    const h = [...(hubs.data ?? [])];
    return sort === "name" ? h.sort((a, b) => a.name.localeCompare(b.name))
      : h.sort((a, b) => (b[metric]?.score ?? -1) - (a[metric]?.score ?? -1));
  }, [hubs.data, metric, sort]);

  const top = list[0];
  const counts = useMemo(() => {
    const c = { low: 0, moderate: 0, high: 0, severe: 0 };
    for (const h of hubs.data ?? []) {
      const s = h[metric];
      if (s) c[bandOf(s.band) ?? bandFromScore(s.score)]++;
    }
    return c;
  }, [hubs.data, metric]);
  const lastUpdate = useMemo(() => (hubs.data ?? []).map((h) => h.current?.computed_at).filter(Boolean).sort().pop(), [hubs.data]);
  const recentAlerts = (alerts.data ?? []).filter((a) => Date.now() - new Date(a.created_at).getTime() < 7 * 86_400_000);

  return (
    <div className="hubs-page">
      <PageHeader title="Risk Map" subtitle="Live weather risk and long-term exposure across your 12 logistics hubs."
        actions={<Segmented value={metric} onChange={setMetric} options={[
          { value: "current", label: "Current 7-day risk" }, { value: "exposure", label: "Long-term exposure" }]} />} />

      {hubs.error && <div className="mb-4"><ErrorBanner message={hubs.error} onRetry={() => void hubs.reload()} /></div>}

      <div className="grid grid-cols-2 xl:grid-cols-4 gap-4 mb-6">
        <KpiTile index={0} label="Highest risk hub" loading={hubs.loading} icon={<Radar className="size-4" />}
          value={top?.[metric] ? <span className="flex items-baseline gap-2">{top.city}<span className="text-base text-muted tnum">{top[metric]!.score.toFixed(1)}</span></span> : "–"}
          hint={top?.[metric] ? <BandChip band={top[metric]!.band} /> : undefined} />
        <KpiTile index={1} label="Hubs at High or Severe" loading={hubs.loading} icon={<AlertTriangle className="size-4" />}
          value={<span>{counts.high + counts.severe}<span className="text-base text-muted"> / {hubs.data?.length ?? 12}</span></span>}
          hint={`${counts.severe} severe · ${counts.high} high`} />
        <KpiTile index={2} label="Score-change alerts (7d)" loading={alerts.loading} icon={<Bell className="size-4" />}
          value={recentAlerts.length} hint={recentAlerts[0] ? `latest ${fmtRelative(recentAlerts[0].created_at)}` : "no recent alerts"} />
        <KpiTile index={3} label="Last data refresh" loading={hubs.loading} icon={<Clock className="size-4" />}
          value={lastUpdate ? fmtRelative(lastUpdate) : "never"} hint="Open-Meteo forecast + NWS alerts" />
      </div>

      <div className="grid xl:grid-cols-[1fr_380px] gap-6">
        <Card className="overflow-hidden">
          <CardHeader title="Hub network" subtitle={metric === "current" ? "Composite current risk, next 7 days" : "Composite long-term exposure (FEMA NRI + climate history)"}
            icon={<MapPin className="size-4" />}
            actions={<Legend items={BANDS.map((b) => ({ label: BAND_STYLE[b].label, color: BAND_STYLE[b].fill }))} />} />
          <div className="px-4 pb-4">
            {hubs.loading && !hubs.data ? <Skeleton className="aspect-[975/610] w-full" />
              : <UsMap hubs={hubs.data ?? []} metric={metric} selectedId={selected?.id ?? null} onSelect={setSelected} />}
          </div>
        </Card>

        <Card className="flex flex-col max-h-[640px]">
          <CardHeader title="Hubs" subtitle={`${list.length} monitored`} actions={
            <Segmented size="sm" value={sort} onChange={setSort} options={[{ value: "score", label: "By risk" }, { value: "name", label: "A–Z" }]} />} />
          <div className="flex-1 overflow-y-auto px-2 pb-2">
            {hubs.loading && !hubs.data && Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-14 m-2" />)}
            <ul>
              {list.map((h, i) => (
                <motion.li key={h.id} layout transition={{ duration: 0.25 }}>
                  <button onClick={() => setSelected(h)}
                    className={cx("w-full text-left rounded-xl px-3 py-2.5 transition-colors cursor-pointer",
                      selected?.id === h.id ? "selected bg-primary-soft" : "hover:bg-surface-2")}>
                    <div className="flex items-center justify-between gap-2">
                      <div className="min-w-0 flex items-center gap-2.5">
                        <span className="text-[11px] text-subtle tnum w-4">{sort === "score" ? i + 1 : ""}</span>
                        <div className="min-w-0">
                          <div className="text-sm font-medium text-fg truncate">{h.name}, {h.state}</div>
                          <div className="text-[11px] text-muted">{h.region}{h.coastal && " · coastal"}</div>
                        </div>
                      </div>
                      {h[metric] ? <BandChip band={h[metric]!.band} /> : <Badge>no data</Badge>}
                    </div>
                    {h[metric] && <ScoreBar className="mt-2 pl-6" score={h[metric]!.score} band={h[metric]!.band} />}
                  </button>
                </motion.li>
              ))}
            </ul>
          </div>
        </Card>
      </div>

      <Card className="mt-6">
        <CardHeader title="Recent alerts" subtitle="Current-risk changes above the alert threshold" icon={<Bell className="size-4" />} />
        <div className="px-5 pb-4"><AlertsFeed alerts={alerts.data ?? []} loading={alerts.loading} /></div>
      </Card>

      <HubDrawer hub={selected} alerts={(alerts.data ?? []).filter((a) => a.hub_id === selected?.id)} onClose={() => setSelected(null)} />
    </div>
  );
}

export function AlertsFeed({ alerts, loading, compact }: { alerts: Alert[]; loading?: boolean; compact?: boolean }) {
  if (loading && !alerts.length) return <div className="space-y-2">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-12" />)}</div>;
  if (!alerts.length) return <EmptyState icon={<Bell className="size-5" />} title="No alerts">Alerts fire when a hub's current risk moves by more than the configured threshold.</EmptyState>;
  return (
    <ul className={cx("alerts divide-y divide-border", compact && "text-sm")}>
      {alerts.slice(0, compact ? 6 : 12).map((a) => {
        const up = a.delta >= 0;
        return (
          <li key={a.id} className="flex items-center gap-3 py-2.5">
            <span className={cx("size-8 shrink-0 rounded-lg grid place-items-center", up ? "bg-critical-soft text-critical-ink" : "bg-good-soft text-good-ink")}>
              {up ? <ArrowUpRight className="size-4" /> : <ArrowDownRight className="size-4" />}
            </span>
            <div className="min-w-0 flex-1">
              <div className="text-sm text-fg truncate"><strong className="font-medium">{a.hub_name ?? `Hub ${a.hub_id}`}</strong>
                <span className="text-muted"> · {HAZARD_LABEL[a.hazard] ?? titleCase(a.hazard)}</span></div>
              <div className="text-[11px] text-muted tnum">{a.old_score?.toFixed(1) ?? "n/a"} → {a.new_score.toFixed(1)}</div>
            </div>
            <span className={cx("text-xs font-semibold tnum", up ? "up text-critical-ink" : "down text-good-ink")}>{up ? "+" : ""}{a.delta.toFixed(1)}</span>
            <time className="text-[11px] text-subtle w-16 text-right">{fmtRelative(a.created_at)}</time>
          </li>
        );
      })}
    </ul>
  );
}

function HubDrawer({ hub, alerts, onClose }: { hub: Hub | null; alerts: Alert[]; onClose: () => void }) {
  const history = useAsync(() => (hub ? api.hubScores(hub.id, "current", 30) : Promise.resolve([])), [hub?.id]);
  const [view, setView] = useState<"chart" | "table">("chart");
  const rows = (history.data ?? []).map((s) => ({ t: s.computed_at, score: Math.round(s.score * 10) / 10, band: s.band }));
  // One point per day (latest of the day) keeps the line readable.
  const daily = Object.values(rows.reduce<Record<string, typeof rows[number]>>((acc, r) => { acc[r.t.slice(0, 10)] = r; return acc; }, {}));

  return (
    <AnimatePresence>
      {hub && (
        <>
          <motion.div className="fixed inset-0 z-40 bg-black/20 backdrop-blur-[2px]" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={onClose} />
          <motion.aside role="dialog" aria-label={`${hub.name} details`}
            className="fixed inset-y-0 right-0 z-50 w-full max-w-md bg-surface border-l border-border shadow-pop overflow-y-auto"
            initial={{ x: "100%" }} animate={{ x: 0 }} exit={{ x: "100%" }} transition={{ type: "spring", damping: 32, stiffness: 320 }}>
            <div className="p-6">
              <div className="flex items-start justify-between">
                <div>
                  <div className="text-xs text-muted flex items-center gap-1.5"><MapPin className="size-3.5" />{hub.region} region{hub.coastal && <><Waves className="size-3.5 ml-1" />coastal</>}</div>
                  <h2 className="text-xl font-semibold text-fg mt-1">{hub.name}</h2>
                  <div className="text-sm text-muted">{hub.city}, {hub.state} · {hub.lat.toFixed(2)}, {hub.lon.toFixed(2)}</div>
                </div>
                <button onClick={onClose} aria-label="Close" className="p-1.5 rounded-lg text-muted hover:text-fg hover:bg-surface-2 cursor-pointer"><X className="size-5" /></button>
              </div>

              <div className="grid grid-cols-2 gap-3 mt-6">
                {(["current", "exposure"] as const).map((k) => (
                  <div key={k} className="rounded-xl border border-border p-3">
                    <div className="text-[11px] text-muted">{k === "current" ? "Current 7-day risk" : "Long-term exposure"}</div>
                    <div className="text-2xl font-semibold text-fg mt-1 tnum">{hub[k]?.score.toFixed(1) ?? "–"}</div>
                    {hub[k] && <div className="mt-1.5"><BandChip band={hub[k]!.band} /></div>}
                    {hub[k] && <div className="text-[10px] text-subtle mt-1.5">{fmtRelative(hub[k]!.computed_at)}</div>}
                  </div>
                ))}
              </div>

              <div className="mt-6 flex items-center justify-between">
                <h3 className="text-sm font-semibold text-fg">Current risk, last 30 days</h3>
                <Segmented size="sm" value={view} onChange={setView} options={[{ value: "chart", label: "Chart" }, { value: "table", label: "Table" }]} />
              </div>
              <div className="mt-3 h-52">
                {history.loading ? <Skeleton className="h-full" /> : daily.length < 2 ? (
                  <EmptyState title="Not enough history yet">Scores are recomputed daily.</EmptyState>
                ) : view === "table" ? (
                  <DataTable maxHeight={208} spec={{ columns: ["Day", "Score", "Band"], rows: [...daily].reverse().map((r) => [fmtDay(r.t.slice(0, 10)), r.score.toFixed(1), r.band]) }} />
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={daily} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
                      <defs>
                        <linearGradient id="hubArea" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="0%" stopColor="var(--series-1)" stopOpacity={0.18} />
                          <stop offset="100%" stopColor="var(--series-1)" stopOpacity={0.02} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid {...GRID} />
                      <XAxis dataKey="t" {...AXIS} tickFormatter={(t: string) => fmtDay(t.slice(0, 10))} minTickGap={28} />
                      <YAxis {...AXIS} axisLine={false} domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} />
                      <ReferenceLine y={75} stroke="var(--chart-ink)" strokeWidth={1.5} strokeDasharray="6 4"
                        label={{ value: "Severe 75", position: "insideTopRight", fill: "var(--chart-ink)", fontSize: 10 }} />
                      <Tooltip cursor={{ stroke: "var(--axis)" }} content={<ChartTooltip labelFormat={(t) => fmtDay(t.slice(0, 10))} valueFormat={(v) => v.toFixed(1)} />} />
                      <Area dataKey="score" name="Current risk" type="monotone" stroke="var(--series-1)" strokeWidth={2} fill="url(#hubArea)"
                        activeDot={{ r: 4, stroke: "var(--surface)", strokeWidth: 2 }} dot={false} />
                    </AreaChart>
                  </ResponsiveContainer>
                )}
              </div>

              <h3 className="text-sm font-semibold text-fg mt-6 mb-2">Alerts for this hub</h3>
              <AlertsFeed alerts={alerts} compact />
            </div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}
