// Mirrors backend/app/analytics/pricing.py (USD per 1M tokens in/out) for per-answer cost chips.
// The admin FinOps page uses the backend's table, which is the source of truth.
const PRICES: Record<string, [number, number]> = {
  "claude-opus-5-5": [4, 20], "claude-sonnet-5-5": [2, 10], "claude-sonnet-5": [2, 10],
  "claude-haiku-5-5": [0.1, 0.5], "gpt-4o": [2.5, 10], "gpt-4o-mini": [0.15, 0.6],
};

export function estimateCost(provider: string | null | undefined, tin: number | null, tout: number | null): number | null {
  if (!provider) return null;
  const model = provider.includes(":") ? provider.split(":")[1] : provider;
  const p = PRICES[model.toLowerCase()];
  if (!p) return null;
  return ((tin ?? 0) * p[0] + (tout ?? 0) * p[1]) / 1_000_000;
}
