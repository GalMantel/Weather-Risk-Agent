import { motion } from "framer-motion";
import { AlertOctagon, Check, Copy, Volume2 } from "lucide-react";
import { useState } from "react";
import { useAuth } from "../auth/AuthContext";
import type { ChatMessage } from "../hooks/useChat";
import { initials } from "../lib/format";
import { AnswerCard } from "./AnswerCard";
import { ReasoningPanel } from "./ReasoningPanel";
import { speak } from "./VoiceButton";

interface Props { message: ChatMessage; onLoadSteps: (traceId: string) => void }

export function AgentAvatar() {
  return (
    <div className="size-8 shrink-0 rounded-[10px] brand-gradient grid place-items-center shadow-md shadow-indigo-500/20">
      <svg viewBox="0 0 24 24" className="size-[18px]" fill="none">
        <path d="M6.5 16.5h10a3.5 3.5 0 0 0 .3-7 5.2 5.2 0 0 0-10 1.4 2.9 2.9 0 0 0-.3 5.6Z" fill="#fff" />
        <path d="m12.5 13-1.7 3.3h2.2l-1.3 3.2" stroke="#fde047" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </div>
  );
}

export function MessageBubble({ message: m, onLoadSteps }: Props) {
  const { user } = useAuth();
  if (m.role === "user") {
    return (
      <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="flex justify-end gap-3">
        <div className="bubble user max-w-[80%] rounded-2xl rounded-tr-md bg-primary text-primary-fg px-4 py-2.5 text-[15px] leading-relaxed shadow-sm whitespace-pre-wrap">
          {m.text}
        </div>
        <div className="size-8 shrink-0 rounded-full bg-surface-3 grid place-items-center text-[11px] font-semibold text-muted">
          {initials(user?.display_name ?? "You")}
        </div>
      </motion.div>
    );
  }
  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="flex gap-3">
      <AgentAvatar />
      <div className="min-w-0 flex-1">
        {m.error ? (
          <div className="bubble assistant error rounded-2xl rounded-tl-md border border-critical/30 bg-critical-soft px-4 py-3 text-sm text-critical-ink" role="alert">
            <div className="flex items-start gap-2"><AlertOctagon className="size-4 mt-0.5 shrink-0" /><span>{m.error.message}</span></div>
            {m.error.traceId && <div className="trace mt-1.5 text-[11px] opacity-80">Trace id: <code className="font-mono">{m.error.traceId}</code></div>}
          </div>
        ) : (
          <div className="bubble assistant group rounded-2xl rounded-tl-md border border-border bg-surface px-4 py-3.5 shadow-card">
            {m.response ? <AnswerCard response={m.response} /> : <p className="text-[15px] text-fg whitespace-pre-wrap">{m.text}</p>}
            {m.traceId && (
              <ReasoningPanel steps={m.steps} evidence={m.response?.evidence} provider={m.provider}
                traceId={m.traceId} onOpen={() => { if (!m.steps) onLoadSteps(m.traceId!); }} />
            )}
            <Actions text={m.response?.answer ?? m.text} />
          </div>
        )}
      </div>
    </motion.div>
  );
}

function Actions({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="mt-2 -mb-1 flex gap-1 opacity-0 group-hover:opacity-100 focus-within:opacity-100 transition-opacity">
      <button aria-label="Copy answer" title="Copy" className="p-1.5 rounded-md text-subtle hover:text-fg hover:bg-surface-2 cursor-pointer"
        onClick={() => { void navigator.clipboard?.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 1200); }}>
        {copied ? <Check className="size-3.5 text-good-ink" /> : <Copy className="size-3.5" />}
      </button>
      {"speechSynthesis" in window && (
        <button aria-label="Read aloud" title="Read aloud" className="p-1.5 rounded-md text-subtle hover:text-fg hover:bg-surface-2 cursor-pointer" onClick={() => speak(text)}>
          <Volume2 className="size-3.5" />
        </button>
      )}
    </div>
  );
}
