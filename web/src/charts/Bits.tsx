import { isNum } from "../lib/format";

/** Up / flat / down split as one bar with counts under it. */
export function SplitBar({ up, flat, down, labels = ["advancing", "unchanged", "declining"] }: { up: number; flat: number; down: number; labels?: [string, string, string] }) {
  const tot = up + flat + down || 1;
  return (
    <div>
      <div className="my-2 flex h-4 gap-0.5 overflow-hidden rounded-md">
        <i className="block min-w-[2px] bg-[var(--up)]" style={{ flex: up }} title={`${up} ${labels[0]}`} />
        <i className="block min-w-[2px] bg-[var(--flat)] opacity-50" style={{ flex: flat }} title={`${flat} ${labels[1]}`} />
        <i className="block min-w-[2px] bg-[var(--down)]" style={{ flex: down }} title={`${down} ${labels[2]}`} />
      </div>
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-muted">
        <span><b className="font-mono text-up">{up}</b> {labels[0]} ({Math.round((up / tot) * 100)}%)</span>
        <span><b className="font-mono text-ink">{flat}</b> {labels[1]}</span>
        <span><b className="font-mono text-down">{down}</b> {labels[2]}</span>
      </div>
    </div>
  );
}

/** 5-day estimate range on a scale shared across a table. */
export function RangeBar({ lo, hi, mid, span }: { lo?: number; hi?: number; mid?: number; span: number }) {
  if (!isNum(lo) || !isNum(hi) || !isNum(mid)) return <span className="text-xs text-muted">not enough history</span>;
  const x = (v: number) => (v / span + 1) * 50;
  return (
    <div className="min-w-[130px]" title={`80% range ${lo.toFixed(1)}% to ${hi.toFixed(1)}%`}>
      <div className="relative h-2.5 rounded-full bg-surface-2">
        <i className="absolute inset-y-0 rounded-full bg-[color-mix(in_srgb,var(--accent)_30%,transparent)]" style={{ left: `${x(lo)}%`, width: `${x(hi) - x(lo)}%` }} />
        <b className="absolute -top-[3px] h-4 w-[3px] -translate-x-1/2 rounded bg-[var(--accent)]" style={{ left: `${x(mid)}%` }} />
        <s className="absolute -inset-y-0.5 left-1/2 w-px bg-[var(--muted)] opacity-60" />
      </div>
      <div className="mt-1 flex justify-between font-mono text-[11px] text-muted">
        <span>{lo.toFixed(1)}%</span>
        <span className={mid > 0 ? "text-up" : mid < 0 ? "text-down" : ""}>{mid > 0 ? "+" : ""}{mid.toFixed(1)}%</span>
        <span>{hi > 0 ? "+" : ""}{hi.toFixed(1)}%</span>
      </div>
    </div>
  );
}

/** Half-circle 0..100 gauge. */
export function Gauge({ value, label }: { value: number; label: string }) {
  const a = Math.PI * (1 - value / 100);
  const cx = 110, cy = 104, r = 84;
  return (
    <div className="text-center">
      <svg viewBox="0 0 220 118" className="mx-auto w-[220px] max-w-full" role="img" aria-label={`Market mood ${value} of 100`}>
        <defs>
          <linearGradient id="gmood" x1="0" x2="1">
            <stop offset="0" stopColor="var(--down)" />
            <stop offset=".5" stopColor="var(--amber)" />
            <stop offset="1" stopColor="var(--up)" />
          </linearGradient>
        </defs>
        <path d="M26,104 A84,84 0 0 1 194,104" fill="none" stroke="url(#gmood)" strokeWidth="14" strokeLinecap="round" opacity=".85" />
        <line x1={cx} y1={cy} x2={cx + r * Math.cos(a)} y2={cy - r * Math.sin(a)} stroke="var(--ink)" strokeWidth="3" strokeLinecap="round" />
        <circle cx={cx} cy={cy} r="6" fill="var(--ink)" />
      </svg>
      <div><b className="font-mono text-3xl font-extrabold">{value}</b><span className="ml-1 text-sm text-muted">/100 · {label}</span></div>
    </div>
  );
}

export function ToneChip({ s }: { s?: number }) {
  const lab = !isNum(s) ? "n/a" : s >= 0.15 ? "positive" : s <= -0.15 ? "negative" : "neutral";
  const cls = lab === "positive" ? "up" : lab === "negative" ? "down" : "";
  return <span className={`chip ${cls} min-w-[72px] justify-center`}>{lab}</span>;
}
