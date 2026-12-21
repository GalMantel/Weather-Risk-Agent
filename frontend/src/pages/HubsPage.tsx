import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { Alert, Hub, Score } from "../api/types";
import { AlertsList } from "../components/AlertsList";
import { ScoreHistoryChart } from "../components/ScoreHistoryChart";

export function HubsPage() {
  const [hubs, setHubs] = useState<Hub[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [selected, setSelected] = useState<Hub | null>(null);
  const [history, setHistory] = useState<Score[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.hubs().then(setHubs).catch((e) => setError(e.message));
    api.alerts().then(setAlerts).catch(() => setAlerts([]));
  }, []);
  useEffect(() => {
    if (!selected) return;
    api.hubScores(selected.id).then(setHistory).catch(() => setHistory([]));
  }, [selected]);

  return (
    <div className="hubs-page">
      {error && <p role="alert" className="error">{error}</p>}
      <table className="ranking">
        <thead><tr><th>Hub</th><th>Region</th><th>Exposure</th><th>Current risk</th></tr></thead>
        <tbody>
          {hubs.map((h) => (
            <tr key={h.id} onClick={() => setSelected(h)} className={selected?.id === h.id ? "selected" : ""}>
              <td>{h.name}, {h.state}</td><td>{h.region}</td>
              <td>{h.exposure ? `${h.exposure.score.toFixed(1)} (${h.exposure.band})` : "-"}</td>
              <td>{h.current ? `${h.current.score.toFixed(1)} (${h.current.band})` : "-"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {selected && (<section><h3>{selected.name}: current risk, last 30 days</h3><ScoreHistoryChart scores={history} /></section>)}
      <section><h3>Recent alerts</h3><AlertsList alerts={alerts} /></section>
    </div>
  );
}
