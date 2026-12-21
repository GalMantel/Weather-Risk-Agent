import { useEffect, useRef } from "react";
import type { ChatMessage } from "../hooks/useChat";
import { AgentAvatar, MessageBubble } from "./MessageBubble";

interface Props { messages: ChatMessage[]; loading: boolean; onLoadSteps: (traceId: string) => void }

const STAGES = ["Planning which tools to call…", "Fetching hazard data…", "Scoring hubs…", "Writing the answer…"];

export function MessageList({ messages, loading, onLoadSteps }: Props) {
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView?.({ behavior: "smooth" }); }, [messages, loading]);
  return (
    <div className="messages space-y-6">
      {messages.map((m) => <MessageBubble key={m.id} message={m} onLoadSteps={onLoadSteps} />)}
      {loading && <Thinking />}
      <div ref={end} />
    </div>
  );
}

function Thinking() {
  const ref = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    let i = 0;
    const id = window.setInterval(() => { i = Math.min(i + 1, STAGES.length - 1); if (ref.current) ref.current.textContent = STAGES[i]; }, 2600);
    return () => window.clearInterval(id);
  }, []);
  return (
    <div className="flex gap-3" aria-label="Agent is typing">
      <AgentAvatar />
      <div className="typing rounded-2xl rounded-tl-md border border-border bg-surface px-4 py-3 shadow-card flex items-center gap-3">
        <span className="flex gap-1">
          {[0, 1, 2].map((i) => <span key={i} className="typing-dot size-1.5 rounded-full bg-primary" style={{ animationDelay: `${i * 0.15}s` }} />)}
        </span>
        <span ref={ref} className="text-xs text-muted">{STAGES[0]}</span>
      </div>
    </div>
  );
}
