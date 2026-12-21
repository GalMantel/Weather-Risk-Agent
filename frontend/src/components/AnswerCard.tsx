import type { AgentResponse } from "../api/types";

export function AnswerCard({ response }: { response: AgentResponse }) {
  return (
    <div className="answer-card">
      <div className="answer-head">
        <span className={`badge conf-${response.confidence}`}>Confidence: {response.confidence}</span>
        <span className="badge intent">{response.intent}</span>
      </div>
      <p className="answer-text">{response.answer}</p>
      {response.ranking.length > 0 && (
        <table className="ranking">
          <thead><tr><th>#</th><th>Hub</th><th>Hazard</th><th>Score</th><th>Band</th></tr></thead>
          <tbody>
            {response.ranking.map((r, i) => (
              <tr key={`${r.hub}-${r.hazard}`}>
                <td>{i + 1}</td><td>{r.hub}</td><td>{r.hazard}</td>
                <td>{r.score.toFixed(1)}</td><td><span className={`badge band-${r.band}`}>{r.band}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <section className="limits">
        <h4>Assumptions &amp; limitations</h4>
        {response.assumptions.length === 0 && response.limitations.length === 0 && <p>None stated.</p>}
        {response.assumptions.length > 0 && (
          <><strong>Assumptions</strong><ul>{response.assumptions.map((a, i) => <li key={i}>{a}</li>)}</ul></>
        )}
        {response.limitations.length > 0 && (
          <><strong>Limitations</strong><ul>{response.limitations.map((a, i) => <li key={i}>{a}</li>)}</ul></>
        )}
      </section>
    </div>
  );
}
