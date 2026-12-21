import { motion } from "framer-motion";
import { ArrowDownRight, ArrowUpRight, Inbox, Loader2, Minus } from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { fmtDelta } from "../../lib/format";
import { BAND_STYLE, bandOf } from "../../lib/viz";

export const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(" ");

// ---------------- Card ----------------
export function Card({ className, children, ...rest }: { className?: string; children: ReactNode } & React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cx("card", className)} {...rest}>{children}</div>;
}

export function CardHeader({ title, subtitle, icon, actions }: { title: ReactNode; subtitle?: ReactNode; icon?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-3 px-5 pt-4 pb-3">
      <div className="flex items-start gap-2.5 min-w-0">
        {icon && <div className="mt-0.5 text-muted">{icon}</div>}
        <div className="min-w-0">
          <h3 className="text-sm font-semibold text-fg leading-5">{title}</h3>
          {subtitle && <p className="text-xs text-muted mt-0.5">{subtitle}</p>}
        </div>
      </div>
      {actions && <div className="flex items-center gap-2 shrink-0">{actions}</div>}
    </div>
  );
}

// ---------------- Button ----------------
type Variant = "primary" | "secondary" | "ghost" | "danger";
const VARIANT: Record<Variant, string> = {
  primary: "bg-primary text-primary-fg hover:bg-primary-hover shadow-sm",
  secondary: "bg-surface text-fg border border-border hover:bg-surface-2",
  ghost: "text-muted hover:text-fg hover:bg-surface-2",
  danger: "bg-critical text-white hover:opacity-90",
};

export function Button({ variant = "secondary", size = "md", loading, icon, className, children, ...rest }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: "sm" | "md" | "lg"; loading?: boolean; icon?: ReactNode }) {
  const sz = size === "sm" ? "h-8 px-3 text-xs gap-1.5" : size === "lg" ? "h-11 px-5 text-sm gap-2" : "h-9 px-3.5 text-sm gap-2";
  return (
    <button {...rest} disabled={rest.disabled || loading}
      className={cx("inline-flex items-center justify-center rounded-lg font-medium transition-colors cursor-pointer",
        "disabled:opacity-50 disabled:cursor-not-allowed", sz, VARIANT[variant], className)}>
      {loading ? <Loader2 className="size-4 animate-spin" /> : icon}
      {children}
    </button>
  );
}

// ---------------- Badge / chips ----------------
export function Badge({ children, tone = "neutral", className }: { children: ReactNode; tone?: "neutral" | "primary" | "good" | "warning" | "serious" | "critical"; className?: string }) {
  const tones = {
    neutral: "bg-surface-2 text-muted border-border",
    primary: "bg-primary-soft text-primary border-transparent",
    good: "bg-good-soft text-good-ink border-transparent",
    warning: "bg-warning-soft text-warning-ink border-transparent",
    serious: "bg-serious-soft text-serious-ink border-transparent",
    critical: "bg-critical-soft text-critical-ink border-transparent",
  };
  return <span className={cx("inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium whitespace-nowrap", tones[tone], className)}>{children}</span>;
}

/** Risk band chip: status color dot + text label (never color alone). */
export function BandChip({ band, className }: { band: string; className?: string }) {
  const b = bandOf(band);
  if (!b) return <Badge className={className}>{band}</Badge>;
  const s = BAND_STYLE[b];
  return (
    <span className={cx("inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11px] font-semibold", className)}
      style={{ background: s.soft, color: s.ink }}>
      <span className="size-1.5 rounded-full" style={{ background: s.fill }} />
      {s.label}
    </span>
  );
}

/** Score bar: 0-100 track with the band color fill. */
export function ScoreBar({ score, band, className }: { score: number; band?: string; className?: string }) {
  const b = bandOf(band) ?? (score >= 75 ? "severe" : score >= 50 ? "high" : score >= 25 ? "moderate" : "low");
  return (
    <div className={cx("flex items-center gap-2", className)}>
      <div className="h-1.5 flex-1 rounded-full bg-surface-3 overflow-hidden min-w-12">
        <motion.div className="h-full rounded-full" style={{ background: BAND_STYLE[b].fill }}
          initial={{ width: 0 }} animate={{ width: `${Math.max(2, Math.min(100, score))}%` }} transition={{ duration: 0.6, ease: "easeOut" }} />
      </div>
      <span className="tnum text-xs font-semibold text-fg w-9 text-right">{score.toFixed(1)}</span>
    </div>
  );
}

// ---------------- Delta ----------------
export function Delta({ value, goodWhen = "up" }: { value: number | null | undefined; goodWhen?: "up" | "down" | "neutral" }) {
  if (value == null || !isFinite(value)) return <span className="text-xs text-subtle">no prior data</span>;
  const flat = Math.abs(value) < 0.005;
  const up = value > 0;
  const good = goodWhen === "neutral" ? null : (goodWhen === "up") === up;
  const Icon = flat ? Minus : up ? ArrowUpRight : ArrowDownRight;
  const color = flat || good === null ? "text-muted" : good ? "text-good-ink" : "text-critical-ink";
  return (
    <span className={cx("inline-flex items-center gap-0.5 text-xs font-medium", color)}>
      <Icon className="size-3.5" />{fmtDelta(value)}
    </span>
  );
}

// ---------------- Segmented control ----------------
export function Segmented<T extends string | number>({ value, options, onChange, size = "md" }:
  { value: T; options: { value: T; label: ReactNode }[]; onChange: (v: T) => void; size?: "sm" | "md" }) {
  return (
    <div className="inline-flex items-center rounded-lg bg-surface-2 p-0.5 border border-border" role="tablist">
      {options.map((o) => (
        <button key={String(o.value)} role="tab" aria-selected={o.value === value} onClick={() => onChange(o.value)}
          className={cx("relative rounded-md font-medium transition-colors cursor-pointer",
            size === "sm" ? "px-2 py-0.5 text-[11px]" : "px-3 py-1 text-xs",
            o.value === value ? "text-fg" : "text-muted hover:text-fg")}>
          {o.value === value && (
            <motion.span layoutId={`seg-${options.map((x) => x.value).join("-")}`}
              className="absolute inset-0 rounded-md bg-surface shadow-sm border border-border" transition={{ type: "spring", duration: 0.35 }} />
          )}
          <span className="relative">{o.label}</span>
        </button>
      ))}
    </div>
  );
}

// ---------------- Skeleton / empty / error ----------------
export function Skeleton({ className }: { className?: string }) {
  return <div className={cx("skeleton rounded-lg", className)} />;
}

export function EmptyState({ icon, title, children, className }: { icon?: ReactNode; title: string; children?: ReactNode; className?: string }) {
  return (
    <div className={cx("flex flex-col items-center justify-center text-center py-10 px-6", className)}>
      <div className="size-10 rounded-xl bg-surface-2 grid place-items-center text-subtle mb-3">{icon ?? <Inbox className="size-5" />}</div>
      <p className="text-sm font-medium text-fg">{title}</p>
      {children && <div className="text-xs text-muted mt-1 max-w-sm">{children}</div>}
    </div>
  );
}

export function ErrorBanner({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex items-center justify-between gap-3 rounded-xl border border-critical/30 bg-critical-soft px-4 py-3 text-sm text-critical-ink">
      <span>{message}</span>
      {onRetry && <Button size="sm" variant="secondary" onClick={onRetry}>Retry</Button>}
    </div>
  );
}

export function PageHeader({ title, subtitle, actions, eyebrow }: { title: string; subtitle?: ReactNode; actions?: ReactNode; eyebrow?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4 mb-6">
      <div>
        {eyebrow && <div className="mb-1.5">{eyebrow}</div>}
        <h1 className="text-2xl font-semibold tracking-tight text-fg">{title}</h1>
        {subtitle && <p className="text-sm text-muted mt-1">{subtitle}</p>}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Progress({ value, className, tone = "primary" }: { value: number; className?: string; tone?: "primary" | "good" }) {
  return (
    <div className={cx("h-1.5 rounded-full bg-surface-3 overflow-hidden", className)}>
      <motion.div className={cx("h-full rounded-full", tone === "good" ? "bg-good" : "brand-gradient")}
        animate={{ width: `${Math.max(0, Math.min(100, value * 100))}%` }} transition={{ duration: 0.5 }} />
    </div>
  );
}
