import { AlertTriangle, CheckCircle2, ChevronRight, CircleHelp, Gauge, Info } from "lucide-react";
import type { AgentResponse, Confidence } from "../api/types";
import { titleCase } from "../lib/format";
import { HAZARD_LABEL } from "../lib/viz";
import { Badge, BandChip, ScoreBar, cx } from "./ui";

const CONF: Record<Confidence, { tone: "good" | "warning" | "critical"; icon: typeof CheckCircle2 }> = {
  high: { tone: "good", icon: CheckCircle2 }, medium: { tone: "warning", icon: Gauge }, low: { tone: "critical", icon: AlertTriangle },
};

export const hubLabel = (h: string) => titleCase(h.replace(/ hub$/i, ""));

export function AnswerCard({ response }: { response: AgentResponse }) {
  const c = CONF[response.confidence] ?? CONF.medium;
  const nLimits = response.assumptions.length + response.limitations.length;
  return (
    <div className="answer-card space-y-3">
      <div className="flex flex-wrap items-center gap-1.5">
        <Badge tone={c.tone}><c.icon className="size-3" />Confidence: {response.confidence}</Badge>
        {response.intent && <Badge>{titleCase(response.intent)}</Badge>}
      </div>
      <p className="text-[15px] leading-relaxed text-fg whitespace-pre-wrap">{response.answer}</p>

      {response.ranking.length > 0 && (
        <div className="rounded-xl border border-border overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-surface-2 text-[11px] uppercase tracking-wide text-muted">
                <th className="text-left font-medium py-2 pl-3 w-8">#</th>
                <th className="text-left font-medium py-2">Hub</th>
                <th className="text-left font-medium py-2 hidden sm:table-cell">Hazard</th>
                <th className="text-left font-medium py-2 w-[38%]">Score</th>
                <th className="text-left font-medium py-2 pr-3">Band</th>
              </tr>
            </thead>
            <tbody>
              {response.ranking.map((r, i) => (
                <tr key={`${r.hub}-${r.hazard}`} className="border-t border-border">
                  <td className="py-2 pl-3 text-subtle tnum">{i + 1}</td>
                  <td className="py-2 font-medium text-fg">{hubLabel(r.hub)}</td>
                  <td className="py-2 text-muted hidden sm:table-cell">{HAZARD_LABEL[r.hazard] ?? titleCase(r.hazard)}</td>
                  <td className="py-2 pr-4">
                    <ScoreBar score={r.score} band={r.band} />
                  </td>
                  <td className="py-2 pr-3"><BandChip band={r.band} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <details className="limits group rounded-xl border border-border bg-surface-2/60">
        <summary className="flex items-center gap-2 cursor-pointer list-none px-3 py-2 text-xs font-medium text-muted hover:text-fg [&::-webkit-details-marker]:hidden">
          <ChevronRight className="size-3.5 transition-transform group-open:rotate-90" />
          <Info className="size-3.5" />
          <h4 className="m-0 font-medium">Assumptions &amp; limitations</h4>
          <span className="ml-auto text-subtle">{nLimits || "none"}</span>
        </summary>
        <div className="px-3 pb-3 pt-1 text-xs text-muted space-y-2">
          {nLimits === 0 && <p>None stated.</p>}
          <LimitList title="Assumptions" items={response.assumptions} icon={<CircleHelp className="size-3" />} />
          <LimitList title="Limitations" items={response.limitations} icon={<AlertTriangle className="size-3" />} />
        </div>
      </details>
    </div>
  );
}

function LimitList({ title, items, icon }: { title: string; items: string[]; icon: React.ReactNode }) {
  if (!items.length) return null;
  return (
    <div>
      <strong className="text-[11px] uppercase tracking-wide text-subtle flex items-center gap-1">{icon}{title}</strong>
      <ul className="mt-1 space-y-1">
        {items.map((a, i) => <li key={i} className={cx("pl-3 relative before:absolute before:left-0 before:top-[7px] before:size-1 before:rounded-full before:bg-border-strong")}>{a}</li>)}
      </ul>
    </div>
  );
}
