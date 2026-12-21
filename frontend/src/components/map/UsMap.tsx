import { geoAlbersUsa, geoPath } from "d3-geo";
import { AnimatePresence, motion } from "framer-motion";
import { useMemo, useState } from "react";
import { feature, mesh } from "topojson-client";
import type { GeometryCollection, Topology } from "topojson-specification";
import statesTopo from "us-atlas/states-albers-10m.json";
import type { Hub } from "../../api/types";
import { BAND_STYLE, bandFromScore, bandOf } from "../../lib/viz";

// us-atlas "albers" files are pre-projected with geoAlbersUsa().scale(1300).translate([487.5, 305]).
const W = 975, H = 610;
const projection = geoAlbersUsa().scale(1300).translate([487.5, 305]);
const path = geoPath();

const topo = statesTopo as unknown as Topology<{ states: GeometryCollection; nation: GeometryCollection }>;
const STATES = feature(topo, topo.objects.states).features;
const BORDERS = path(mesh(topo, topo.objects.states, (a, b) => a !== b)) ?? "";
const NATION = path(feature(topo, topo.objects.nation)) ?? "";

export function UsMap({ hubs, metric, selectedId, onSelect }: {
  hubs: Hub[]; metric: "current" | "exposure"; selectedId: number | null; onSelect: (h: Hub) => void;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const points = useMemo(() => hubs.map((h) => {
    const p = projection([h.lon, h.lat]);
    const sc = h[metric]?.score ?? null;
    return p ? { hub: h, x: p[0], y: p[1], score: sc, band: sc == null ? null : bandOf(h[metric]?.band) ?? bandFromScore(sc) } : null;
  }).filter(Boolean) as { hub: Hub; x: number; y: number; score: number | null; band: ReturnType<typeof bandOf> }[], [hubs, metric]);
  const hovered = points.find((p) => p.hub.id === hover);

  return (
    <div className="relative">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-auto" role="img" aria-label={`Map of hubs by ${metric} risk`}>
        <defs>
          <filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="6" /></filter>
          <linearGradient id="land" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="var(--surface-2)" />
            <stop offset="100%" stopColor="var(--surface-3)" />
          </linearGradient>
        </defs>
        <path d={NATION} fill="url(#land)" />
        {STATES.map((f, i) => <path key={i} d={path(f) ?? ""} fill="transparent" className="hover:fill-[var(--surface-3)] transition-colors" />)}
        <path d={BORDERS} fill="none" stroke="var(--border-strong)" strokeWidth={0.6} strokeLinejoin="round" />
        <path d={NATION} fill="none" stroke="var(--border-strong)" strokeWidth={1} />

        {points.map((p) => {
          const style = p.band ? BAND_STYLE[p.band] : null;
          const r = p.score == null ? 6 : 7 + (p.score / 100) * 9;
          const color = style?.fill ?? "var(--text-subtle)";
          const sel = p.hub.id === selectedId;
          return (
            <g key={p.hub.id} transform={`translate(${p.x},${p.y})`} className="cursor-pointer"
              onMouseEnter={() => setHover(p.hub.id)} onMouseLeave={() => setHover(null)} onClick={() => onSelect(p.hub)}
              tabIndex={0} role="button" aria-label={`${p.hub.name}: ${p.score?.toFixed(1) ?? "no score"} ${style?.label ?? ""}`}
              onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") onSelect(p.hub); }}>
              <circle r={r * 1.8} fill={color} opacity={0.35} filter="url(#glow)" />
              {(p.band === "severe" || p.band === "high") && (
                <circle r={r} fill="none" stroke={color} strokeWidth={2} className="animate-pulse-ring" />
              )}
              {/* hit target larger than the mark */}
              <circle r={Math.max(r + 8, 16)} fill="transparent" />
              <motion.circle r={r} fill={color} stroke="var(--surface)" strokeWidth={2.5}
                initial={{ scale: 0 }} animate={{ scale: sel || hover === p.hub.id ? 1.25 : 1 }} transition={{ type: "spring", stiffness: 300, damping: 18 }} />
              {sel && <circle r={r + 6} fill="none" stroke="var(--text)" strokeWidth={1.5} strokeDasharray="3 3" />}
              <text y={-r - 8} textAnchor="middle" className="pointer-events-none select-none"
                style={{ fontSize: 12, fontWeight: 600, fill: "var(--text)", paintOrder: "stroke", stroke: "var(--surface)", strokeWidth: 3 }}>
                {p.hub.city}
              </text>
            </g>
          );
        })}
      </svg>

      <AnimatePresence>
        {hovered && (
          <motion.div initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
            className="pointer-events-none absolute z-10 rounded-xl border border-border bg-surface/95 backdrop-blur px-3 py-2 shadow-pop text-xs"
            style={{ left: `${(hovered.x / W) * 100}%`, top: `${(hovered.y / H) * 100}%`, transform: "translate(-50%, calc(-100% - 28px))" }}>
            <div className="font-semibold text-fg">{hovered.hub.name}, {hovered.hub.state}</div>
            <div className="mt-1 flex items-center gap-3 text-muted">
              <span>Current <b className="text-fg tnum">{hovered.hub.current?.score.toFixed(1) ?? "–"}</b></span>
              <span>Exposure <b className="text-fg tnum">{hovered.hub.exposure?.score.toFixed(1) ?? "–"}</b></span>
            </div>
            {hovered.band && <div className="mt-1 text-[11px] font-semibold" style={{ color: BAND_STYLE[hovered.band].ink }}>{BAND_STYLE[hovered.band].label} {metric} risk</div>}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
