import { useEffect, useRef } from "react";
import type { ChatMessage } from "../hooks/useChat";
import { MessageBubble } from "./MessageBubble";

interface Props { messages: ChatMessage[]; loading: boolean; onLoadSteps: (traceId: string) => void }

export function MessageList({ messages, loading, onLoadSteps }: Props) {
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView?.({ behavior: "smooth" }); }, [messages, loading]);
  return (
    <div className="messages">
      {messages.map((m) => <MessageBubble key={m.id} message={m} onLoadSteps={onLoadSteps} />)}
      {loading && <div className="bubble assistant typing" aria-label="Agent is typing"><span /><span /><span /></div>}
      <div ref={end} />
    </div>
  );
}
