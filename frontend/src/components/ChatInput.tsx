import { ArrowUp } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { VoiceButton } from "./VoiceButton";
import { cx } from "./ui";

export function ChatInput({ onSend, disabled }: { onSend: (t: string) => void; disabled?: boolean }) {
  const [text, setText] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "0px";
    el.style.height = `${Math.min(el.scrollHeight, 180)}px`;
  }, [text]);
  const submit = () => {
    const t = text.trim();
    if (!t || disabled) return;
    onSend(t);
    setText("");
  };
  return (
    <form className="chat-input relative rounded-2xl border border-border bg-surface shadow-card focus-within:border-primary/60 focus-within:ring-4 focus-within:ring-[var(--ring)] transition-shadow"
      onSubmit={(e) => { e.preventDefault(); submit(); }}>
      <textarea ref={ref} rows={1} value={text} maxLength={4000} placeholder="Ask about hub weather risk…"
        onChange={(e) => setText(e.target.value)} aria-label="Message"
        onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); submit(); } }}
        className="block w-full resize-none bg-transparent px-4 pt-3.5 pb-12 text-[15px] text-fg placeholder:text-subtle outline-none" />
      <div className="absolute bottom-2.5 left-3 right-2.5 flex items-center justify-between">
        <span className="text-[11px] text-subtle hidden sm:block"><kbd className="font-sans">Enter</kbd> to send · <kbd className="font-sans">Shift+Enter</kbd> new line</span>
        <div className="flex items-center gap-1.5 ml-auto">
          <VoiceButton onText={(t) => setText((prev) => (prev ? `${prev} ${t}` : t))} />
          <button type="submit" disabled={disabled || !text.trim()} aria-label="Send"
            className={cx("size-8 rounded-xl grid place-items-center transition-all cursor-pointer",
              text.trim() && !disabled ? "brand-gradient text-white shadow-md shadow-indigo-500/25 hover:scale-105" : "bg-surface-3 text-subtle cursor-not-allowed")}>
            <ArrowUp className="size-4" />
          </button>
        </div>
      </div>
    </form>
  );
}
