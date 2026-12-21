import type { Alert } from "../api/types";

export function AlertsList({ alerts }: { alerts: Alert[] }) {
  if (alerts.length === 0) return <p className="muted">No alerts.</p>;
  return (
    <ul className="alerts">
      {alerts.map((a) => (
        <li key={a.id}>
          <strong>{a.hub_name ?? `Hub ${a.hub_id}`}</strong> · {a.hazard}:{" "}
          {a.old_score?.toFixed(1) ?? "n/a"} → {a.new_score.toFixed(1)}{" "}
          <span className={a.delta >= 0 ? "up" : "down"}>({a.delta >= 0 ? "+" : ""}{a.delta.toFixed(1)})</span>
          <time> {new Date(a.created_at).toLocaleString()}</time>
        </li>
      ))}
    </ul>
  );
}
