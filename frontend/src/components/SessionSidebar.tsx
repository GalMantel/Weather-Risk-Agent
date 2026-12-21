import { MessageSquare, Plus, Search } from "lucide-react";
import { useMemo, useState } from "react";
import type { Session } from "../api/types";
import { Button, cx } from "./ui";

interface Props { sessions: Session[]; activeId: string | null; onSelect: (id: string) => void; onNew: () => void; showOwner?: boolean }

function group(created: string): string {
  const d = new Date(created);
  const today = new Date(); today.setHours(0, 0, 0, 0);
  const diff = (today.getTime() - new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()) / 86_400_000;
  return diff <= 0 ? "Today" : diff === 1 ? "Yesterday" : diff < 7 ? "Previous 7 days" : "Older";
}

export function SessionSidebar({ sessions, activeId, onSelect, onNew, showOwner }: Props) {
  const [q, setQ] = useState("");
  const groups = useMemo(() => {
    const out: [string, Session[]][] = [];
    for (const s of sessions.filter((s) => s.title.toLowerCase().includes(q.toLowerCase()))) {
      const g = group(s.created_at);
      const last = out[out.length - 1];
      if (last && last[0] === g) last[1].push(s); else out.push([g, [s]]);
    }
    return out;
  }, [sessions, q]);

  return (
    <aside className="sidebar hidden md:flex w-72 shrink-0 flex-col border-r border-border bg-surface/50">
      <div className="p-3 space-y-2">
        <Button variant="primary" className="new w-full" icon={<Plus className="size-4" />} onClick={onNew}>New analysis</Button>
        <div className="flex items-center gap-2 rounded-lg border border-border bg-surface px-2.5 h-8">
          <Search className="size-3.5 text-subtle" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search conversations"
            className="w-full bg-transparent text-xs outline-none text-fg placeholder:text-subtle" aria-label="Search conversations" />
        </div>
      </div>
      <div className="flex-1 overflow-y-auto px-2 pb-3">
        {groups.length === 0 && <p className="px-3 py-6 text-xs text-subtle text-center">{q ? "No matches" : "No conversations yet"}</p>}
        {groups.map(([g, items]) => (
          <div key={g}>
            <div className="px-2 pt-3 pb-1 text-[10px] font-semibold uppercase tracking-[0.08em] text-subtle">{g}</div>
            <ul>
              {items.map((s) => (
                <li key={s.id}>
                  <button onClick={() => onSelect(s.id)}
                    className={cx("w-full flex items-start gap-2 text-left rounded-lg px-2.5 py-2 text-[13px] transition-colors cursor-pointer",
                      s.id === activeId ? "active bg-primary-soft text-fg" : "text-muted hover:bg-surface-2 hover:text-fg")}>
                    <MessageSquare className={cx("size-3.5 mt-0.5 shrink-0", s.id === activeId ? "text-primary" : "text-subtle")} />
                    <span className="min-w-0">
                      <span className="block truncate">{s.title.replace(/\u200b/g, "") || "Untitled"}</span>
                      {showOwner && s.username && <span className="block text-[10px] text-subtle">@{s.username}</span>}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </aside>
  );
}
