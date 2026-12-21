import type { Score } from "../api/types";

// Lightweight inline-SVG line chart (no charting dependency).
export function ScoreHistoryChart({ scores }: { scores: Score[] }) {
  if (scores.length < 2) return <p className="muted">Not enough history yet.</p>;
  const w = 400, h = 120, pad = 6;
  const pts = scores.map((s, i) => {
    const x = pad + (i / (scores.length - 1)) * (w - 2 * pad);
    const y = h - pad - (Math.min(100, Math.max(0, s.score)) / 100) * (h - 2 * pad);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="chart" role="img" aria-label="Score history">
      <polyline points={pts.join(" ")} fill="none" stroke="#2563eb" strokeWidth="2" />
    </svg>
  );
}
