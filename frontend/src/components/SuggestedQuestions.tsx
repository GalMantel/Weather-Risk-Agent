export const EXAMPLE_QUESTIONS = [
  "Which 3 hubs have the highest overall weather exposure?",
  "Compare Miami and Houston for hurricane and flood risk.",
  "Which Midwest hub has the most winter risk?",
  "Why does Chicago score high for winter risk?",
];

interface Props { followUps?: string[]; onPick: (q: string) => void; disabled?: boolean }

export function SuggestedQuestions({ followUps = [], onPick, disabled }: Props) {
  const all = [...EXAMPLE_QUESTIONS, ...followUps];
  return (
    <div className="suggestions">
      {all.map((q) => <button key={q} disabled={disabled} onClick={() => onPick(q)}>{q}</button>)}
    </div>
  );
}
