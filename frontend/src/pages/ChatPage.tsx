import { motion } from "framer-motion";
import { ShieldAlert } from "lucide-react";
import { useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { ChatInput } from "../components/ChatInput";
import { AgentAvatar } from "../components/MessageBubble";
import { MessageList } from "../components/MessageList";
import { SessionSidebar } from "../components/SessionSidebar";
import { ExampleCards, SuggestedQuestions } from "../components/SuggestedQuestions";
import { useChat } from "../hooks/useChat";
import { useSessions } from "../hooks/useSessions";

export function ChatPage() {
  const chat = useChat();
  const { user, isAdmin } = useAuth();
  const { sessions } = useSessions(chat.sessionId);
  const denied = (useLocation().state as { denied?: string } | null)?.denied;
  const last = [...chat.messages].reverse().find((m) => m.response);
  const empty = chat.messages.length === 0;
  const first = user?.display_name.split(" ")[0];

  return (
    <div className="chat-layout h-full flex">
      <SessionSidebar sessions={sessions} activeId={chat.sessionId} showOwner={isAdmin}
        onSelect={(id) => void chat.openSession(id)} onNew={() => void chat.openSession(null)} />
      <main className="chat-main flex-1 min-w-0 flex flex-col">
        <div className="flex-1 overflow-y-auto">
          <div className="max-w-3xl mx-auto px-4 sm:px-6 py-8">
            {denied && (
              <div className="mb-6 flex items-center gap-2 rounded-xl border border-warning/40 bg-warning-soft px-4 py-2.5 text-sm text-warning-ink">
                <ShieldAlert className="size-4" />{denied} is available to administrators only.
              </div>
            )}
            {empty ? (
              <div className="pt-6 sm:pt-14">
                <motion.div initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} className="flex justify-center">
                  <div className="relative">
                    <div className="absolute inset-0 blur-2xl brand-gradient opacity-40 rounded-full" />
                    <div className="relative scale-150"><AgentAvatar /></div>
                  </div>
                </motion.div>
                <motion.h1 initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.05 }}
                  className="mt-8 text-center text-3xl font-semibold tracking-tight text-fg">
                  {first ? `Hi ${first}, ` : ""}what would you like to know?
                </motion.h1>
                <motion.p initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 }}
                  className="mt-2 text-center text-sm text-muted max-w-lg mx-auto">
                  Ask about weather exposure across 12 US hubs: winter, hurricane, flood, heat and severe storms. Every number comes from scored data, with sources and reasoning attached.
                </motion.p>
                <div className="mt-10"><ExampleCards onPick={(q) => void chat.send(q)} disabled={chat.loading} /></div>
              </div>
            ) : (
              <MessageList messages={chat.messages} loading={chat.loading} onLoadSteps={(t) => void chat.loadSteps(t)} />
            )}
          </div>
        </div>
        <div className="shrink-0 border-t border-border bg-bg/80 backdrop-blur">
          <div className="max-w-3xl mx-auto px-4 sm:px-6 py-3 space-y-2.5">
            {!empty && <SuggestedQuestions followUps={last?.response?.follow_ups} onPick={(q) => void chat.send(q)} disabled={chat.loading} />}
            <ChatInput onSend={(t) => void chat.send(t)} disabled={chat.loading} />
            <p className="text-center text-[10px] text-subtle">Scores are fixed-threshold indices, not probabilities. Verify critical decisions.</p>
          </div>
        </div>
      </main>
    </div>
  );
}
