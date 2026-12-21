import { useState } from "react";
import { VoiceButton } from "./VoiceButton";

export function ChatInput({ onSend, disabled }: { onSend: (t: string) => void; disabled?: boolean }) {
  const [text, setText] = useState("");
  const submit = () => {
    const t = text.trim();
    if (!t || disabled) return;
    onSend(t);
    setText("");
  };
  return (
    <form className="chat-input" onSubmit={(e) => { e.preventDefault(); submit(); }}>
      <input value={text} maxLength={4000} placeholder="Ask about hub weather risk…"
        onChange={(e) => setText(e.target.value)} aria-label="Message" />
      <VoiceButton onText={(t) => setText((prev) => (prev ? `${prev} ${t}` : t))} />
      <button type="submit" disabled={disabled || !text.trim()}>Send</button>
    </form>
  );
}
