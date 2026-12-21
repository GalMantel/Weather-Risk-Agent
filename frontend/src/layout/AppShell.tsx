import { AnimatePresence, motion } from "framer-motion";
import {
  Activity, ChevronsLeft, ChevronsRight, CircleDollarSign, FlaskConical, LayoutDashboard, LogOut, Map as MapIcon, Menu,
  MessageSquareText, Moon, ShieldCheck, Sun, X,
} from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { Badge, cx } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { initials } from "../lib/format";
import { useTheme } from "../theme/ThemeProvider";

interface NavItem { to: string; label: string; icon: ReactNode; end?: boolean }

const WORKSPACE: NavItem[] = [
  { to: "/", label: "Risk Assistant", icon: <MessageSquareText className="size-[18px]" />, end: true },
  { to: "/map", label: "Risk Map", icon: <MapIcon className="size-[18px]" /> },
];
const ADMIN: NavItem[] = [
  { to: "/admin/dashboard", label: "Dashboard", icon: <LayoutDashboard className="size-[18px]" /> },
  { to: "/admin/finops", label: "FinOps", icon: <CircleDollarSign className="size-[18px]" /> },
  { to: "/admin/evals", label: "Evals", icon: <FlaskConical className="size-[18px]" /> },
];
const TITLES: Record<string, string> = {
  "/": "Risk Assistant", "/map": "Risk Map", "/admin/dashboard": "Operations Dashboard",
  "/admin/finops": "FinOps", "/admin/evals": "Evaluations",
};

export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <div className="relative size-8 rounded-[10px] brand-gradient grid place-items-center shadow-lg shadow-indigo-500/25 shrink-0">
        <svg viewBox="0 0 24 24" className="size-[18px]" fill="none">
          <path d="M6.5 16.5h10a3.5 3.5 0 0 0 .3-7 5.2 5.2 0 0 0-10 1.4 2.9 2.9 0 0 0-.3 5.6Z" fill="#fff" />
          <path d="m12.5 13-1.7 3.3h2.2l-1.3 3.2" stroke="#fde047" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </div>
      {!compact && (
        <div className="leading-tight">
          <div className="text-[15px] font-semibold tracking-tight text-fg">Weather Risk</div>
          <div className="text-[11px] text-muted">Intelligence Agent</div>
        </div>
      )}
    </div>
  );
}

function NavSection({ title, items, collapsed, onNavigate }: { title?: string; items: NavItem[]; collapsed: boolean; onNavigate?: () => void }) {
  return (
    <div className="space-y-0.5">
      {title && !collapsed && <div className="px-3 pt-4 pb-1.5 text-[10px] font-semibold uppercase tracking-[0.08em] text-subtle">{title}</div>}
      {title && collapsed && <div className="my-3 mx-3 border-t border-border" />}
      {items.map((it) => (
        <NavLink key={it.to} to={it.to} end={it.end} onClick={onNavigate} title={collapsed ? it.label : undefined}
          className={({ isActive }) => cx(
            "group relative flex items-center gap-3 rounded-lg px-3 h-9 text-sm font-medium transition-colors",
            collapsed && "justify-center px-0",
            isActive ? "text-fg bg-surface-2" : "text-muted hover:text-fg hover:bg-surface-2/60")}>
          {({ isActive }) => (<>
            {isActive && <motion.span layoutId="nav-active" className="absolute left-0 top-1.5 bottom-1.5 w-[3px] rounded-r-full brand-gradient" />}
            <span className={cx(isActive ? "text-primary" : "text-subtle group-hover:text-muted")}>{it.icon}</span>
            {!collapsed && <span className="truncate">{it.label}</span>}
          </>)}
        </NavLink>
      ))}
    </div>
  );
}

function Sidebar({ collapsed, setCollapsed, onNavigate, mobile }: { collapsed: boolean; setCollapsed?: (v: boolean) => void; onNavigate?: () => void; mobile?: boolean }) {
  const { isAdmin } = useAuth();
  return (
    <div className="h-full flex flex-col">
      <div className={cx("h-16 flex items-center", collapsed ? "justify-center" : "px-4 justify-between")}>
        <Logo compact={collapsed} />
      </div>
      <nav className="flex-1 overflow-y-auto px-2.5">
        <NavSection title="Workspace" items={WORKSPACE} collapsed={collapsed} onNavigate={onNavigate} />
        {isAdmin && <NavSection title="Admin" items={ADMIN} collapsed={collapsed} onNavigate={onNavigate} />}
      </nav>
      {!mobile && setCollapsed && (
        <div className="p-2.5 border-t border-border">
          <button onClick={() => setCollapsed(!collapsed)} aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className={cx("w-full flex items-center gap-2 rounded-lg h-8 text-xs text-muted hover:text-fg hover:bg-surface-2 cursor-pointer", collapsed ? "justify-center" : "px-3")}>
            {collapsed ? <ChevronsRight className="size-4" /> : <><ChevronsLeft className="size-4" />Collapse</>}
          </button>
        </div>
      )}
    </div>
  );
}

function HealthDot() {
  const { data, error } = useAsync(() => api.health(), [], { pollMs: 30_000 });
  const ok = data?.status === "ok";
  const label = error ? "API unreachable" : !data ? "Checking…" : ok ? "All systems normal" : "Degraded";
  const color = error ? "var(--critical)" : !data ? "var(--text-subtle)" : ok ? "var(--good)" : "var(--warning)";
  return (
    <div className="group relative hidden sm:flex items-center gap-2 rounded-full border border-border bg-surface px-3 h-8 text-xs text-muted">
      <span className="relative flex size-2">
        {ok && <span className="absolute inset-0 rounded-full animate-ping opacity-60" style={{ background: color }} />}
        <span className="relative size-2 rounded-full" style={{ background: color }} />
      </span>
      {label}
      {data && (
        <div className="pointer-events-none absolute right-0 top-10 z-50 w-64 rounded-xl border border-border bg-surface p-3 shadow-pop opacity-0 group-hover:opacity-100 transition-opacity">
          <div className="text-[11px] space-y-1.5">
            <Row k="Database" v={data.db} ok={data.db === "ok"} />
            <Row k="LLM chain" v={data.llm} ok={data.llm !== "unavailable"} />
            <Row k="Scheduler" v={data.scheduler ? "running" : "off"} ok={data.scheduler} />
          </div>
        </div>
      )}
    </div>
  );
}

function Row({ k, v, ok }: { k: string; v: string; ok: boolean }) {
  return (
    <div className="flex items-start justify-between gap-3">
      <span className="text-muted">{k}</span>
      <span className={cx("text-right font-medium break-all", ok ? "text-fg" : "text-critical-ink")}>{v}</span>
    </div>
  );
}

function ThemeToggle() {
  const { theme, toggle } = useTheme();
  return (
    <button onClick={toggle} aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
      className="relative size-8 rounded-full border border-border bg-surface grid place-items-center text-muted hover:text-fg cursor-pointer overflow-hidden">
      <AnimatePresence mode="wait" initial={false}>
        <motion.span key={theme} initial={{ y: -14, opacity: 0, rotate: -60 }} animate={{ y: 0, opacity: 1, rotate: 0 }}
          exit={{ y: 14, opacity: 0, rotate: 60 }} transition={{ duration: 0.2 }}>
          {theme === "dark" ? <Moon className="size-4" /> : <Sun className="size-4" />}
        </motion.span>
      </AnimatePresence>
    </button>
  );
}

function UserMenu() {
  const { user, logout, isAdmin } = useAuth();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const close = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);
  if (!user) return null;
  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setOpen(!open)} aria-haspopup="menu" aria-expanded={open}
        className="flex items-center gap-2 rounded-full border border-border bg-surface pl-1 pr-3 h-8 hover:bg-surface-2 cursor-pointer">
        <span className={cx("size-6 rounded-full grid place-items-center text-[10px] font-semibold text-white", isAdmin ? "brand-gradient" : "bg-slate-500")}>
          {initials(user.display_name)}
        </span>
        <span className="text-xs font-medium text-fg hidden sm:inline">{user.display_name}</span>
      </button>
      <AnimatePresence>
        {open && (
          <motion.div role="menu" initial={{ opacity: 0, y: -6, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -6, scale: 0.98 }} transition={{ duration: 0.15 }}
            className="absolute right-0 top-10 z-50 w-60 rounded-xl border border-border bg-surface shadow-pop p-1.5">
            <div className="px-3 py-2.5">
              <div className="text-sm font-semibold text-fg">{user.display_name}</div>
              <div className="text-xs text-muted">@{user.username}</div>
              <div className="mt-2">
                {isAdmin ? <Badge tone="primary"><ShieldCheck className="size-3" />Administrator</Badge>
                  : <Badge><Activity className="size-3" />Risk analyst</Badge>}
              </div>
            </div>
            <div className="h-px bg-border my-1" />
            <button role="menuitem" onClick={logout}
              className="w-full flex items-center gap-2 rounded-lg px-3 h-9 text-sm text-muted hover:text-fg hover:bg-surface-2 cursor-pointer">
              <LogOut className="size-4" />Sign out
            </button>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export function AppShell() {
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem("wra-nav") === "collapsed");
  const [mobileOpen, setMobileOpen] = useState(false);
  const loc = useLocation();
  const title = TITLES[loc.pathname] ?? "Weather Risk";
  const setC = (v: boolean) => { setCollapsed(v); localStorage.setItem("wra-nav", v ? "collapsed" : "open"); };
  const fullBleed = loc.pathname === "/";

  return (
    <div className="h-full flex bg-bg">
      <aside className={cx("hidden lg:block shrink-0 border-r border-border bg-surface transition-[width] duration-200", collapsed ? "w-[68px]" : "w-60")}>
        <Sidebar collapsed={collapsed} setCollapsed={setC} />
      </aside>

      <AnimatePresence>
        {mobileOpen && (
          <>
            <motion.div className="fixed inset-0 z-40 bg-black/40 lg:hidden" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={() => setMobileOpen(false)} />
            <motion.aside className="fixed inset-y-0 left-0 z-50 w-64 bg-surface border-r border-border lg:hidden"
              initial={{ x: -280 }} animate={{ x: 0 }} exit={{ x: -280 }} transition={{ type: "spring", damping: 30, stiffness: 300 }}>
              <button className="absolute right-3 top-5 text-muted" onClick={() => setMobileOpen(false)} aria-label="Close menu"><X className="size-5" /></button>
              <Sidebar collapsed={false} mobile onNavigate={() => setMobileOpen(false)} />
            </motion.aside>
          </>
        )}
      </AnimatePresence>

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="h-16 shrink-0 flex items-center justify-between gap-3 px-4 sm:px-6 border-b border-border glass sticky top-0 z-30">
          <div className="flex items-center gap-3 min-w-0">
            <button className="lg:hidden text-muted" onClick={() => setMobileOpen(true)} aria-label="Open menu"><Menu className="size-5" /></button>
            <h2 className="text-sm font-semibold text-fg truncate">{title}</h2>
            {loc.pathname.startsWith("/admin") && <Badge tone="primary" className="hidden sm:inline-flex"><ShieldCheck className="size-3" />Admin</Badge>}
          </div>
          <div className="flex items-center gap-2">
            <HealthDot />
            <ThemeToggle />
            <UserMenu />
          </div>
        </header>
        <main className={cx("flex-1 min-h-0", fullBleed ? "overflow-hidden" : "overflow-y-auto")}>
          <AnimatePresence mode="wait">
            <motion.div key={loc.pathname} className={cx(fullBleed ? "h-full" : "p-4 sm:p-6 lg:p-8 max-w-[1400px] mx-auto")}
              initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.18 }}>
              <Outlet />
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
  );
}
