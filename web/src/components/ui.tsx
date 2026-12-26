import type { ReactNode } from "react";
import { ArrowUpRight, Database, Inbox } from "lucide-react";
import { isNum, pct, signalTone, tone } from "../lib/format";

export function Card({ children, className = "", title, icon, right }: { children: ReactNode; className?: string; title?: ReactNode; icon?: ReactNode; right?: ReactNode }) {
  return (
    <div className={`card p-4 sm:p-5 min-w-0 ${className}`}>
      {title && (
        <div className="mb-3 flex items-center justify-between gap-3">
          <h3 className="flex items-center gap-2 text-[15px] font-bold text-ink">
            {icon && <span className="text-accent [&>svg]:size-4">{icon}</span>}
            {title}
          </h3>
          {right}
        </div>
      )}
      {children}
    </div>
  );
}

export function SectionTitle({ title, sub, icon }: { title: string; sub?: string; icon?: ReactNode }) {
  return (
    <div className="mb-4 flex items-start gap-3 border-b border-line pb-3">
      {icon && <div className="grid size-10 flex-none place-items-center rounded-xl bg-surface-2 text-accent [&>svg]:size-5">{icon}</div>}
      <div className="min-w-0">
        <h2 className="text-xl font-extrabold tracking-tight text-ink sm:text-2xl">{title}</h2>
        {sub && <p className="mt-0.5 text-sm text-muted">{sub}</p>}
      </div>
    </div>
  );
}

export const Chip = ({ children, kind = "", title }: { children: ReactNode; kind?: string; title?: string }) => (
  <span className={`chip ${kind}`} title={title}>{children}</span>
);

export const Change = ({ v, digits = 2 }: { v?: number | null; digits?: number }) => (
  <span className={`chip tabular font-mono ${tone(v) === "flat" ? "" : tone(v)}`}>{pct(v, digits)}</span>
);

export const SignalChip = ({ score, label }: { score?: number | null; label?: string }) =>
  isNum(score) ? <span className={`chip ${signalTone(score)}`}>{label} {score > 0 ? "+" : ""}{score}</span> : <span className="chip">n/a</span>;

export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="flex items-center gap-2.5 rounded-2xl border border-dashed border-line bg-surface p-4 text-sm text-muted">
      <Inbox className="size-4 flex-none" />
      <span>{children}</span>
    </div>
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
    <a href={href} target="_blank" rel="noopener noreferrer" className={`hover:underline ${className}`}>
      {children}
    </a>
  ) : (
    <span className={className}>{children}</span>
  );

export const ReadMore = ({ href }: { href?: string }) =>
  href ? (
    <a href={href} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-[13px] font-semibold text-accent hover:underline">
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
