// Chart color roles. Values are CSS variables (theme-aware; see styles.css), so SVG marks
// switch with the theme without re-rendering logic.

/** Categorical slots in fixed order (validated palette). Never cycled past 4: fold to "Other". */
export const SERIES = ["var(--series-1)", "var(--series-2)", "var(--series-3)", "var(--series-4)"];

/** Color follows the entity, never its rank: each known model owns a slot. */
const MODEL_SLOT: Record<string, number> = {
  "claude-sonnet-5-5": 0, "claude-haiku-5-5": 1, "gpt-4o": 2,
};

export function modelColor(model: string, all: string[]): string {
  if (model in MODEL_SLOT) return SERIES[MODEL_SLOT[model]];
  const taken = new Set(all.filter((m) => m in MODEL_SLOT).map((m) => MODEL_SLOT[m]));
  const free = [0, 1, 2, 3].filter((i) => !taken.has(i));
  const idx = all.filter((m) => !(m in MODEL_SLOT)).indexOf(model);
  return SERIES[free[Math.min(Math.max(idx, 0), free.length - 1)] ?? 3];
}

export const prettyModel = (m: string) =>
  m.replace(/^claude-/, "Claude ").replace(/-(\d+)(?:-(\d+))?$/, (_, a, b) => (b ? ` ${a}.${b}` : ` ${a}`)).replace(/^gpt-/, "GPT-")
    .replace(/\b(sonnet|haiku|opus)\b/i, (s) => s[0].toUpperCase() + s.slice(1));

// ---- Risk bands: status palette (good/warning/serious/critical), always with a label ----
export type Band = "low" | "moderate" | "high" | "severe";
export const BANDS: Band[] = ["low", "moderate", "high", "severe"];

export function bandOf(b: string | null | undefined): Band | null {
  const k = (b ?? "").toLowerCase();
  return (BANDS as string[]).includes(k) ? (k as Band) : null;
}

export function bandFromScore(score: number): Band {
  return score >= 75 ? "severe" : score >= 50 ? "high" : score >= 25 ? "moderate" : "low";
}

export const BAND_STYLE: Record<Band, { fill: string; soft: string; ink: string; label: string }> = {
  low: { fill: "var(--good)", soft: "var(--good-soft)", ink: "var(--good-ink)", label: "Low" },
  moderate: { fill: "var(--warning)", soft: "var(--warning-soft)", ink: "var(--warning-ink)", label: "Moderate" },
  high: { fill: "var(--serious)", soft: "var(--serious-soft)", ink: "var(--serious-ink)", label: "High" },
  severe: { fill: "var(--critical)", soft: "var(--critical-soft)", ink: "var(--critical-ink)", label: "Severe" },
};

export const HAZARD_LABEL: Record<string, string> = {
  composite: "Composite", winter: "Winter", hurricane: "Hurricane", flood: "Flood", heat: "Heat",
  severe_storm: "Severe storm",
};

// Shared axis/grid props (recessive hairlines; dataviz mark specs).
export const AXIS = { stroke: "var(--axis)", tickLine: false, tick: { fill: "var(--chart-ink)", fontSize: 11 } } as const;
export const GRID = { stroke: "var(--grid)", strokeDasharray: undefined, vertical: false } as const;
