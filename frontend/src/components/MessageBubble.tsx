import type { ChatMessage } from "../hooks/useChat";
import { AnswerCard } from "./AnswerCard";
import { ReasoningPanel } from "./ReasoningPanel";

interface Props { message: ChatMessage; onLoadSteps: (traceId: string) => void }

export function MessageBubble({ message: m, onLoadSteps }: Props) {
  if (m.role === "user") return <div className="bubble user">{m.text}</div>;
  if (m.error) {
    return (
      <div className="bubble assistant error" role="alert">
        {m.error.message}
        {m.error.traceId && <div className="trace">Trace id: <code>{m.error.traceId}</code></div>}
      </div>
    );
  }
  return (
    <div className="bubble assistant">
      {m.response ? <AnswerCard response={m.response} /> : <p>{m.text}</p>}
      {m.traceId && (
        <ReasoningPanel steps={m.steps} evidence={m.response?.evidence} provider={m.provider}
          traceId={m.traceId} onOpen={() => { if (!m.steps) onLoadSteps(m.traceId!); }} />
      )}
    </div>
  );
}
