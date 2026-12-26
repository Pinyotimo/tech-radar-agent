import type { ReactNode } from "react";
import { ArrowUpRight, Database, Inbox } from "lucide-react";
import { motion } from "motion/react";
import { isNum, pct, safeUrl, signalTone, tone } from "../lib/format";
import { cn } from "@/lib/utils";
import { Card as UICard, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tip } from "@/components/ui/tooltip";
import { Reveal } from "./motion";
import { SectionArt } from "./graphics";
import { TrendIcon } from "./TrendIcon";
export { TrendIcon };

export function Card({ children, className = "", title, icon, right, reveal = true }: { children: ReactNode; className?: string; title?: ReactNode; icon?: ReactNode; right?: ReactNode; reveal?: boolean }) {
  const body = (
    <UICard className={cn("p-4 sm:p-5", !reveal && className)}>
      {title && (
        <div className="mb-3 flex items-center justify-between gap-3">
          <CardTitle>
            {icon && <span className="text-accent [&>svg]:size-4">{icon}</span>}
            {title}
          </CardTitle>
          {right}
        </div>
      )}
      {children}
    </UICard>
  );
  return reveal ? <Reveal className={cn("min-w-0 [&>.card]:h-full", className)}>{body}</Reveal> : body;
}

export function SectionTitle({ title, sub, icon }: { title: string; sub?: string; icon?: ReactNode }) {
  return (
    <div className="relative mb-4 flex items-start gap-3 overflow-hidden border-b border-line pb-3">
      {icon && (
        <motion.div initial={{ scale: 0.6, rotate: -12, opacity: 0 }} animate={{ scale: 1, rotate: 0, opacity: 1 }} transition={{ type: "spring", stiffness: 260, damping: 16 }}
          className="logo-grad grid size-10 flex-none place-items-center rounded-xl text-white shadow-lg [&>svg]:size-5">{icon}</motion.div>
      )}
      <div className="relative z-10 min-w-0">
        <h2 className="text-xl font-extrabold tracking-tight text-ink sm:text-2xl">{title}</h2>
        {sub && <p className="mt-0.5 text-sm text-muted">{sub}</p>}
      </div>
      <SectionArt className="opacity-60 sm:opacity-100" />
    </div>
  );
}

const KIND = { up: "up", down: "down", amber: "warn", ai: "ai", blue: "info" } as const;
export const Chip = ({ children, kind = "", title }: { children: ReactNode; kind?: string; title?: string }) => {
  const b = <Badge variant={KIND[kind as keyof typeof KIND] ?? "default"} className={kind && !(kind in KIND) ? kind : undefined}>{children}</Badge>;
  return title ? <Tip label={title}><span tabIndex={0} className="inline-flex rounded-full outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)]">{b}</span></Tip> : b;
};

export const Change = ({ v, digits = 2 }: { v?: number | null; digits?: number }) => (
  <span className={`chip tabular inline-flex items-center gap-1 whitespace-nowrap font-mono ${tone(v) === "flat" ? "" : tone(v)}`}>{isNum(v) && <TrendIcon v={v} />}{pct(v, digits)}</span>
);

export const SignalChip = ({ score, label }: { score?: number | null; label?: string }) =>
  isNum(score) ? <span className={`chip ${signalTone(score)}`}>{label} {score > 0 ? "+" : ""}{score}</span> : <span className="chip">n/a</span>;

export function Empty({ children }: { children: ReactNode }) {
  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex items-center gap-2.5 rounded-2xl border border-dashed border-line bg-surface p-4 text-sm text-muted">
      <Inbox className="size-4 flex-none" />
      <span>{children}</span>
    </motion.div>
  );
}

export const Provenance = ({ children }: { children: ReactNode }) => (
  <p className="mt-3 flex items-start gap-1.5 text-xs text-muted">
    <Database className="mt-0.5 size-3 flex-none" />
    <span>{children}</span>
  </p>
);

export const Out = ({ href, children, className = "" }: { href?: string; children: ReactNode; className?: string }) =>
  href ? (
    <a href={safeUrl(href)} target="_blank" rel="noopener noreferrer" className={`hover:underline ${className}`}>
      {children}
    </a>
  ) : (
    <span className={className}>{children}</span>
  );

export const ReadMore = ({ href }: { href?: string }) =>
  href ? (
    <a href={safeUrl(href)} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-[13px] font-semibold text-accent hover:underline">
      Read original <ArrowUpRight className="size-3.5" />
    </a>
  ) : null;

export function Kpi({ label, value, note, className = "" }: { label: string; value: ReactNode; note?: ReactNode; className?: string }) {
  return (
    <div className={`min-w-0 rounded-xl bg-surface-2 px-3 py-2.5 ${className}`}>
      <div className="truncate text-[11px] font-semibold uppercase tracking-wide text-muted">{label}</div>
      <div className="tabular mt-0.5 truncate font-mono text-lg font-bold text-ink">{value}</div>
      {note && <div className="truncate text-xs text-muted">{note}</div>}
    </div>
  );
}

export function TipBox({ children }: { children: ReactNode }) {
  return <div className="tw-tip">{children}</div>;
}

export function Notice({ children }: { children: ReactNode }) {
  return (
    <div className="mb-4 rounded-xl border border-amber-400/40 bg-amber-400/10 px-4 py-3 text-sm text-ink-2">{children}</div>
  );
}
