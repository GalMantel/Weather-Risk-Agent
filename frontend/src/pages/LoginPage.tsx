import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowRight, CloudLightning, Eye, EyeOff, Lock, ShieldCheck, Snowflake, Sparkles, ThermometerSun, User as UserIcon, Waves,
} from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { Button, cx } from "../components/ui";
import { Logo } from "../layout/AppShell";
import { useTheme } from "../theme/ThemeProvider";

const DEMO = [
  { role: "Analyst", username: "analyst", password: "analyst123", icon: <UserIcon className="size-4" />,
    blurb: "Chat & risk map" },
  { role: "Admin", username: "admin", password: "admin123", icon: <ShieldCheck className="size-4" />,
    blurb: "+ Dashboard, FinOps, Evals" },
];

export function LoginPage() {
  const { user, login } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  const from = (loc.state as { from?: string } | null)?.from ?? "/";
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to={from} replace />;

  const submit = async (e?: FormEvent, creds?: { username: string; password: string }) => {
    e?.preventDefault();
    const u = creds?.username ?? username.trim();
    const p = creds?.password ?? password;
    if (!u || !p) { setError("Enter your username and password."); return; }
    setBusy(true);
    setError(null);
    try {
      await login(u, p);
      nav(from, { replace: true });
    } catch (err) {
      setError(err instanceof ApiError && err.status === 401 ? "Incorrect username or password."
        : err instanceof Error ? err.message : "Sign-in failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-full grid lg:grid-cols-[1.1fr_1fr] bg-bg">
      <StormPanel />
      <div className="relative flex items-center justify-center p-6 sm:p-10">
        <div className="absolute top-5 right-5"><ThemeSwitch /></div>
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4 }}
          className="w-full max-w-[400px]">
          <div className="lg:hidden mb-8"><Logo /></div>
          <h1 className="text-[28px] font-semibold tracking-tight text-fg">Welcome back</h1>
          <p className="text-sm text-muted mt-1.5">Sign in to monitor weather exposure across your hub network.</p>

          <form onSubmit={(e) => void submit(e)} className="mt-8 space-y-4" noValidate>
            <Field label="Username" icon={<UserIcon className="size-4" />}>
              <input autoFocus autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)}
                placeholder="analyst" className="peer w-full bg-transparent outline-none text-sm text-fg placeholder:text-subtle" aria-label="Username" />
            </Field>
            <Field label="Password" icon={<Lock className="size-4" />}
              trailing={<button type="button" onClick={() => setShow(!show)} aria-label={show ? "Hide password" : "Show password"}
                className="text-subtle hover:text-fg cursor-pointer">{show ? <EyeOff className="size-4" /> : <Eye className="size-4" />}</button>}>
              <input type={show ? "text" : "password"} autoComplete="current-password" value={password}
                onChange={(e) => setPassword(e.target.value)} placeholder="••••••••"
                className="w-full bg-transparent outline-none text-sm text-fg placeholder:text-subtle" aria-label="Password" />
            </Field>

            <AnimatePresence>
              {error && (
                <motion.div role="alert" initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} exit={{ opacity: 0, height: 0 }}
                  className="rounded-lg bg-critical-soft text-critical-ink text-sm px-3 py-2">{error}</motion.div>
              )}
            </AnimatePresence>

            <Button type="submit" variant="primary" size="lg" loading={busy} className="w-full brand-gradient hover:opacity-95 text-white">
              {!busy && <>Sign in <ArrowRight className="size-4" /></>}
            </Button>
          </form>

          <div className="mt-8">
            <div className="flex items-center gap-3 text-[11px] uppercase tracking-wider text-subtle">
              <span className="h-px flex-1 bg-border" />Demo accounts<span className="h-px flex-1 bg-border" />
            </div>
            <div className="mt-4 grid grid-cols-2 gap-3">
              {DEMO.map((d) => (
                <button key={d.role} type="button" disabled={busy}
                  onClick={() => { setUsername(d.username); setPassword(d.password); void submit(undefined, d); }}
                  className="group text-left rounded-xl border border-border bg-surface p-3 hover:border-primary/50 hover:shadow-card transition-all cursor-pointer disabled:opacity-60">
                  <div className="flex items-center gap-2 text-sm font-medium text-fg">
                    <span className={cx("size-7 rounded-lg grid place-items-center", d.role === "Admin" ? "brand-gradient text-white" : "bg-surface-2 text-muted")}>{d.icon}</span>
                    {d.role}
                    <ArrowRight className="size-3.5 ml-auto text-subtle opacity-0 -translate-x-1 group-hover:opacity-100 group-hover:translate-x-0 transition-all" />
                  </div>
                  <div className="text-[11px] text-muted mt-1.5">{d.blurb}</div>
                  <div className="text-[11px] text-subtle mt-0.5 font-mono">{d.username} / {d.password}</div>
                </button>
              ))}
            </div>
          </div>
          <p className="mt-10 text-[11px] text-subtle text-center">Proof of concept · demo credentials only · data: FEMA NRI, Open-Meteo, NWS</p>
        </motion.div>
      </div>
    </div>
  );
}

function Field({ label, icon, trailing, children }: { label: string; icon: ReactNode; trailing?: ReactNode; children: ReactNode }) {
  return (
    <label className="block">
      <span className="text-xs font-medium text-muted">{label}</span>
      <div className="mt-1.5 flex items-center gap-2.5 rounded-xl border border-border bg-surface px-3.5 h-11 transition-shadow focus-within:border-primary focus-within:ring-4 focus-within:ring-[var(--ring)]">
        <span className="text-subtle">{icon}</span>
        {children}
        {trailing}
      </div>
    </label>
  );
}

function ThemeSwitch() {
  const { theme, toggle } = useTheme();
  return (
    <button onClick={toggle} className="text-xs text-muted hover:text-fg rounded-full border border-border bg-surface px-3 h-8 cursor-pointer">
      {theme === "dark" ? "Light mode" : "Dark mode"}
    </button>
  );
}

// ---------------- Left marketing panel ----------------
function StormPanel() {
  return (
    <div className="relative hidden lg:flex flex-col justify-between overflow-hidden bg-[#070a12] text-white p-10 xl:p-14">
      {/* animated atmosphere */}
      <div className="absolute inset-0 bg-grid opacity-[0.35]" style={{ ["--text" as string]: "#ffffff" }} />
      <div className="absolute -top-40 -left-32 size-[560px] rounded-full bg-indigo-600/40 blur-[120px] animate-float-slow" />
      <div className="absolute top-1/3 -right-40 size-[520px] rounded-full bg-cyan-500/30 blur-[120px] animate-float-slow" style={{ animationDelay: "-5s" }} />
      <div className="absolute -bottom-48 left-1/4 size-[480px] rounded-full bg-fuchsia-600/25 blur-[120px] animate-float-slow" style={{ animationDelay: "-9s" }} />
      <Rain />

      <div className="relative"><LogoLight /></div>

      <div className="relative max-w-xl">
        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 }}
          className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs text-white/80 backdrop-blur">
          <Sparkles className="size-3.5 text-amber-300" /> AI agent · deterministic scoring · full traceability
        </motion.div>
        <motion.h2 initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.2 }}
          className="mt-5 text-4xl xl:text-5xl font-semibold tracking-tight leading-[1.08]">
          See the storm <span className="text-gradient">before it hits</span> your supply chain.
        </motion.h2>
        <motion.p initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.3 }}
          className="mt-4 text-base text-white/65 max-w-md">
          Ask in plain English which hubs are most exposed to winter, hurricane, flood, heat and severe-storm disruption, and get answers backed by FEMA, NWS and Open-Meteo data.
        </motion.p>

        <div className="mt-10 relative h-56">
          <FloatCard className="left-0 top-0" delay={0.4}>
            <div className="flex items-center gap-2 text-[11px] text-white/60"><Waves className="size-3.5 text-cyan-300" />Hurricane exposure</div>
            <div className="mt-1.5 flex items-end gap-3">
              <span className="text-2xl font-semibold">81.4</span>
              <span className="mb-1 rounded-full bg-red-500/20 text-red-300 text-[10px] font-semibold px-2 py-0.5">Severe</span>
            </div>
            <div className="text-[11px] text-white/50 mt-0.5">Miami Hub, FL</div>
          </FloatCard>
          <FloatCard className="left-60 top-2" delay={0.55}>
            <div className="flex items-center gap-2 text-[11px] text-white/60"><Snowflake className="size-3.5 text-sky-300" />7-day winter risk</div>
            <div className="mt-2 flex items-end gap-1 h-8">
              {[30, 42, 38, 61, 74, 66, 48].map((h, i) => (
                <motion.span key={i} className="w-3 rounded-t-[3px] bg-gradient-to-t from-sky-500 to-indigo-400"
                  initial={{ height: 0 }} animate={{ height: `${h}%` }} transition={{ delay: 0.8 + i * 0.06 }} />
              ))}
            </div>
            <div className="text-[11px] text-white/50 mt-1">Minneapolis Hub, MN</div>
          </FloatCard>
          <FloatCard className="left-16 top-[136px]" delay={0.7}>
            <div className="flex items-center gap-2 text-[11px] text-white/60"><Sparkles className="size-3.5 text-fuchsia-300" />Agent answer · 4 tools · 6.2 s</div>
            <div className="text-xs text-white/85 mt-1 max-w-[250px]">"Houston leads flood exposure, driven by riverine flood and 50 mm+ rain days."</div>
          </FloatCard>
        </div>
      </div>

      <div className="relative grid grid-cols-3 gap-6 max-w-lg">
        <Stat icon={<CloudLightning className="size-4" />} value="12" label="hubs monitored" />
        <Stat icon={<ThermometerSun className="size-4" />} value="5" label="hazard models" />
        <Stat icon={<ShieldCheck className="size-4" />} value="3-tier" label="LLM fallback" />
      </div>
    </div>
  );
}

function LogoLight() {
  return (
    <div className="flex items-center gap-2.5">
      <div className="size-9 rounded-[11px] brand-gradient grid place-items-center shadow-lg shadow-indigo-500/40">
        <svg viewBox="0 0 24 24" className="size-5" fill="none">
          <path d="M6.5 16.5h10a3.5 3.5 0 0 0 .3-7 5.2 5.2 0 0 0-10 1.4 2.9 2.9 0 0 0-.3 5.6Z" fill="#fff" />
          <path d="m12.5 13-1.7 3.3h2.2l-1.3 3.2" stroke="#fde047" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </div>
      <div className="leading-tight">
        <div className="font-semibold tracking-tight">Weather Risk</div>
        <div className="text-[11px] text-white/55">Intelligence Agent</div>
      </div>
    </div>
  );
}

function FloatCard({ className, delay, children }: { className: string; delay: number; children: ReactNode }) {
  return (
    <motion.div initial={{ opacity: 0, y: 16, scale: 0.96 }} animate={{ opacity: 1, y: [0, -6, 0], scale: 1 }}
      transition={{ opacity: { delay }, scale: { delay }, y: { delay, duration: 6, repeat: Infinity, ease: "easeInOut" } }}
      className={cx("absolute rounded-2xl border border-white/12 bg-white/[0.06] backdrop-blur-xl p-3.5 shadow-2xl shadow-black/40", className)}>
      {children}
    </motion.div>
  );
}

function Stat({ icon, value, label }: { icon: ReactNode; value: string; label: string }) {
  return (
    <div>
      <div className="flex items-center gap-2 text-white/50">{icon}</div>
      <div className="mt-2 text-2xl font-semibold">{value}</div>
      <div className="text-xs text-white/55">{label}</div>
    </div>
  );
}

function Rain() {
  const drops = Array.from({ length: 28 }, (_, i) => ({
    left: (i * 37) % 100, delay: (i * 0.37) % 3, dur: 1.6 + ((i * 13) % 10) / 10, h: 40 + ((i * 17) % 60),
  }));
  return (
    <div className="absolute inset-0 overflow-hidden opacity-30 pointer-events-none" aria-hidden>
      {drops.map((d, i) => (
        <motion.span key={i} className="absolute top-0 w-px bg-gradient-to-b from-transparent via-cyan-200/70 to-transparent"
          style={{ left: `${d.left}%`, height: d.h }}
          initial={{ y: -120, opacity: 0 }} animate={{ y: "110vh", opacity: [0, 1, 1, 0] }}
          transition={{ duration: d.dur, delay: d.delay, repeat: Infinity, ease: "linear" }} />
      ))}
    </div>
  );
}
