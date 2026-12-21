import { motion } from "framer-motion";
import { BarChart3, Table2 } from "lucide-react";
import { useId, useState, type ReactNode } from "react";
import { Area, AreaChart, ResponsiveContainer } from "recharts";
import { Card, CardHeader, Delta, Segmented, Skeleton, cx } from "../ui";

// ---------------- KPI tile ----------------
export function KpiTile({ label, value, delta, goodWhen = "up", hint, trend, icon, loading, index = 0 }: {
  label: string; value: ReactNode; delta?: number | null; goodWhen?: "up" | "down" | "neutral";
  hint?: ReactNode; trend?: number[]; icon?: ReactNode; loading?: boolean; index?: number;
}) {
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: index * 0.05 }}>
      <Card className="p-4 h-full flex flex-col">
        <div className="flex items-center justify-between">
          <span className="text-xs font-medium text-muted">{label}</span>
          {icon && <span className="text-subtle">{icon}</span>}
        </div>
        {loading ? <Skeleton className="h-8 w-28 mt-2" /> : (
          <div className="mt-1.5 text-[26px] leading-8 font-semibold tracking-tight text-fg">{value}</div>
        )}
        <div className="mt-auto pt-2 flex items-end justify-between gap-2">
          <div className="flex flex-col gap-0.5">
            {delta !== undefined && !loading && <Delta value={delta} goodWhen={goodWhen} />}
            {hint && <span className="text-[11px] text-subtle">{hint}</span>}
          </div>
          {trend && trend.length > 1 && !loading && <Sparkline data={trend} />}
        </div>
      </Card>
    </motion.div>
  );
}

/** Sparkline: de-emphasis line, the latest point in the accent. Decorative (value is in the tile). */
export function Sparkline({ data, width = 96, height = 30 }: { data: number[]; width?: number; height?: number }) {
  const id = useId().replace(/:/g, "");
  const rows = data.map((v, i) => ({ i, v }));
  return (
    <div style={{ width, height }} aria-hidden>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={rows} margin={{ top: 3, right: 3, bottom: 1, left: 0 }}>
          <defs>
            <linearGradient id={`sp${id}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--primary)" stopOpacity={0.22} />
              <stop offset="100%" stopColor="var(--primary)" stopOpacity={0} />
            </linearGradient>
          </defs>
          <Area dataKey="v" type="monotone" stroke="var(--primary)" strokeWidth={1.5} fill={`url(#sp${id})`}
            isAnimationActive={false} dot={false}
            activeDot={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

// ---------------- Chart card with Chart / Table toggle ----------------
export interface TableSpec { columns: string[]; rows: (string | number)[][] }

export function ChartCard({ title, subtitle, icon, actions, table, legend, children, className, height = 260, loading }: {
  title: ReactNode; subtitle?: ReactNode; icon?: ReactNode; actions?: ReactNode; table?: TableSpec; legend?: ReactNode;
  children: ReactNode; className?: string; height?: number; loading?: boolean;
}) {
  const [view, setView] = useState<"chart" | "table">("chart");
  return (
    <Card className={cx("flex flex-col", className)}>
      <CardHeader title={title} subtitle={subtitle} icon={icon} actions={<>
        {actions}
        {table && (
          <Segmented size="sm" value={view} onChange={setView} options={[
            { value: "chart", label: <span className="inline-flex items-center gap-1"><BarChart3 className="size-3" />Chart</span> },
            { value: "table", label: <span className="inline-flex items-center gap-1"><Table2 className="size-3" />Table</span> },
          ]} />
        )}
      </>} />
      {legend && view === "chart" && <div className="px-5 -mt-1 mb-2">{legend}</div>}
      <div className="px-3 pb-4 flex-1">
        {loading ? <div style={{ height }} className="px-2"><Skeleton className="h-full" /></div> : view === "chart" ? (
          <div style={{ height }}>{children}</div>
        ) : table && <DataTable spec={table} maxHeight={height} />}
      </div>
    </Card>
  );
}

export function DataTable({ spec, maxHeight }: { spec: TableSpec; maxHeight?: number }) {
  return (
    <div className="overflow-auto px-2" style={{ maxHeight }}>
      <table className="w-full text-xs">
        <thead className="sticky top-0 bg-surface">
          <tr>{spec.columns.map((c, i) => (
            <th key={c} className={cx("py-2 px-2 font-medium text-muted border-b border-border", i ? "text-right" : "text-left")}>{c}</th>
          ))}</tr>
        </thead>
        <tbody>
          {spec.rows.map((r, ri) => (
            <tr key={ri} className="hover:bg-surface-2">
              {r.map((v, i) => (
                <td key={i} className={cx("py-1.5 px-2 border-b border-border text-fg", i ? "text-right tnum" : "text-left")}>{v}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ---------------- Legend ----------------
export function Legend({ items }: { items: { label: string; color: string; kind?: "line" | "box" | "dash" }[] }) {
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
      {items.map((it) => (
        <span key={it.label} className="inline-flex items-center gap-1.5 text-[11px] text-muted">
          {it.kind === "line" ? <span className="h-0.5 w-3.5 rounded" style={{ background: it.color }} />
            : it.kind === "dash" ? <span className="w-3.5 border-t-[1.5px] border-dashed" style={{ borderColor: it.color }} />
            : <span className="size-2.5 rounded-[3px]" style={{ background: it.color }} />}
          {it.label}
        </span>
      ))}
    </div>
  );
}

// ---------------- Tooltip ----------------
type TipPayload = { name?: string | number; value?: number | string; color?: string; dataKey?: string | number; payload?: Record<string, unknown> };

export function ChartTooltip({ active, payload, label, labelFormat, valueFormat, total }: {
  active?: boolean; payload?: TipPayload[]; label?: string | number;
  labelFormat?: (l: string) => string; valueFormat?: (v: number, key: string) => string; total?: (p: TipPayload[]) => string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-xl border border-border bg-surface/95 backdrop-blur px-3 py-2 shadow-pop text-xs min-w-40">
      {label !== undefined && <div className="font-medium text-fg mb-1.5">{labelFormat ? labelFormat(String(label)) : label}</div>}
      <div className="space-y-1">
        {payload.filter((p) => p.value !== undefined && p.value !== null).map((p) => (
          <div key={String(p.dataKey)} className="flex items-center justify-between gap-4">
            <span className="inline-flex items-center gap-1.5 text-muted">
              <span className="size-2 rounded-full" style={{ background: p.color }} />{p.name}
            </span>
            <span className="tnum font-medium text-fg">
              {valueFormat ? valueFormat(Number(p.value), String(p.dataKey)) : p.value}
            </span>
          </div>
        ))}
      </div>
      {total && <div className="mt-1.5 pt-1.5 border-t border-border flex justify-between text-muted"><span>Total</span><span className="tnum font-medium text-fg">{total(payload)}</span></div>}
    </div>
  );
}

// ---------------- Segmented share bar (one whole, split into parts) ----------------
export function ShareBar({ parts, format }: { parts: { label: string; value: number; color: string }[]; format: (v: number) => string }) {
  const total = parts.reduce((s, p) => s + p.value, 0) || 1;
  return (
    <div>
      <div className="flex h-7 w-full gap-0.5" role="img"
        aria-label={parts.map((p) => `${p.label}: ${format(p.value)} (${Math.round((p.value / total) * 100)}%)`).join(", ")}>
        {parts.filter((p) => p.value > 0).map((p) => {
          const pct = (p.value / total) * 100;
          return (
            <div key={p.label} title={`${p.label}: ${format(p.value)} · ${pct.toFixed(1)}%`}
              className="h-full rounded-[4px] flex items-center px-2 text-[11px] font-semibold text-white overflow-hidden transition-[width] duration-700"
              style={{ width: `${pct}%`, background: p.color }}>
              {pct >= 12 && <span>{pct.toFixed(0)}%</span>}
            </div>
          );
        })}
      </div>
      <div className="mt-3"><Legend items={parts.map((p) => ({ label: `${p.label} · ${format(p.value)}`, color: p.color }))} /></div>
    </div>
  );
}
