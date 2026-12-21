import type { Session } from "../api/types";

interface Props { sessions: Session[]; activeId: string | null; onSelect: (id: string) => void; onNew: () => void }

export function SessionSidebar({ sessions, activeId, onSelect, onNew }: Props) {
  return (
    <aside className="sidebar">
      <button className="new" onClick={onNew}>+ New chat</button>
      <ul>
        {sessions.map((s) => (
          <li key={s.id}>
            <button className={s.id === activeId ? "active" : ""} onClick={() => onSelect(s.id)}>
              {s.title || "Untitled"}
            </button>
          </li>
        ))}
      </ul>
    </aside>
  );
}
