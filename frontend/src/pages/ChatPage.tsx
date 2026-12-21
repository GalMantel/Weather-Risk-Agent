import { useChat } from "../hooks/useChat";
import { useSessions } from "../hooks/useSessions";
import { ChatInput } from "../components/ChatInput";
import { MessageList } from "../components/MessageList";
import { SessionSidebar } from "../components/SessionSidebar";
import { SuggestedQuestions } from "../components/SuggestedQuestions";

export function ChatPage() {
  const chat = useChat();
  const { sessions } = useSessions(chat.sessionId);
  const last = [...chat.messages].reverse().find((m) => m.response);
  return (
    <div className="chat-layout">
      <SessionSidebar sessions={sessions} activeId={chat.sessionId}
        onSelect={(id) => void chat.openSession(id)} onNew={() => void chat.openSession(null)} />
      <main className="chat-main">
        <MessageList messages={chat.messages} loading={chat.loading} onLoadSteps={(t) => void chat.loadSteps(t)} />
        <SuggestedQuestions followUps={last?.response?.follow_ups} onPick={(q) => void chat.send(q)}
          disabled={chat.loading} />
        <ChatInput onSend={(t) => void chat.send(t)} disabled={chat.loading} />
      </main>
    </div>
  );
}
