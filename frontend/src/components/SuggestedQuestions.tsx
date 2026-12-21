import { CloudSnow, GitCompareArrows, HelpCircle, Sparkles, Trophy } from "lucide-react";
import { motion } from "framer-motion";

export const EXAMPLE_QUESTIONS = [
  "Which 3 hubs have the highest overall weather exposure?",
  "Compare Miami and Houston for hurricane and flood risk.",
  "Which Midwest hub has the most winter risk?",
  "Why does Chicago score high for winter risk?",
];

const META = [
  { icon: Trophy, label: "Rank", tint: "text-amber-500" },
  { icon: GitCompareArrows, label: "Compare", tint: "text-sky-500" },
  { icon: CloudSnow, label: "Regional", tint: "text-indigo-500" },
  { icon: HelpCircle, label: "Explain", tint: "text-emerald-500" },
];

interface Props { followUps?: string[]; onPick: (q: string) => void; disabled?: boolean }

/** Follow-up chips shown above the composer once a conversation is going. */
export function SuggestedQuestions({ followUps = [], onPick, disabled }: Props) {
  const all = followUps.length ? followUps : EXAMPLE_QUESTIONS;
  return (
    <div className="suggestions flex gap-2 overflow-x-auto pb-1 -mx-1 px-1">
      <span className="shrink-0 inline-flex items-center gap-1 text-[11px] text-subtle"><Sparkles className="size-3" />{followUps.length ? "Follow up" : "Try"}</span>
      {all.map((q) => (
        <button key={q} disabled={disabled} onClick={() => onPick(q)}
          className="shrink-0 rounded-full border border-border bg-surface px-3 py-1 text-xs text-muted hover:text-fg hover:border-primary/40 transition-colors cursor-pointer disabled:opacity-50">
          {q}
        </button>
      ))}
    </div>
  );
}

/** Big example cards for the empty state. */
export function ExampleCards({ onPick, disabled }: { onPick: (q: string) => void; disabled?: boolean }) {
  return (
    <div className="grid sm:grid-cols-2 gap-3">
      {EXAMPLE_QUESTIONS.map((q, i) => {
        const M = META[i];
        return (
          <motion.button key={q} disabled={disabled} onClick={() => onPick(q)}
            initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.15 + i * 0.06 }}
            className="group text-left rounded-2xl border border-border bg-surface p-4 hover:border-primary/40 hover:shadow-card hover:-translate-y-0.5 transition-all cursor-pointer disabled:opacity-50">
            <div className="flex items-center gap-2 text-[11px] font-medium text-muted">
              <M.icon className={`size-4 ${M.tint}`} />{M.label}
            </div>
            <div className="mt-2 text-sm text-fg leading-snug">{q}</div>
          </motion.button>
        );
      })}
    </div>
  );
}
