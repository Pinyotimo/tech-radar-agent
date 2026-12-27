import { useMemo, useState } from "react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useJson } from "../lib/data";
import { useLive, type PerfKey } from "../lib/live";
import { compact, fmtDay, isNum, num, pct } from "../lib/format";
import { useThemeCtx } from "../lib/ThemeContext";
import { Change, TipBox } from "../components/ui";
import { Skeleton } from "@/components/ui/skeleton";

/** data/history/<SYM>.json, written by site_build.write_history(): daily OHLCV, about 5 years. */
interface History { sym: string; source: string; as_of: string; rows: [string, number | null, number | null, number | null, number, number | null][] }

const RANGES = ["1D", "1W", "1M", "3M", "6M", "YTD", "1Y", "2Y", "5Y", "All"] as const;
type Range = (typeof RANGES)[number];

function startFor(r: Range, last: string): string | null {
  if (r === "All") return null;
  const d = new Date(`${last}T12:00:00Z`);
  if (r === "YTD") return `${last.slice(0, 4)}-01-01`;
  const back: Record<string, [number, number]> = { "1W": [0, 7], "1M": [1, 0], "3M": [3, 0], "6M": [6, 0], "1Y": [12, 0], "2Y": [24, 0], "5Y": [60, 0] };
  const [months, days] = back[r];
  d.setUTCMonth(d.getUTCMonth() - months);
  d.setUTCDate(d.getUTCDate() - days);
  return d.toISOString().slice(0, 10);
}

const fmtTick = (r: Range) => (d: string) =>
  ["1W", "1M", "3M", "6M", "YTD", "1Y"].includes(r) ? fmtDay(d) : `${fmtDay(d, { month: "short" })} '${d.slice(2, 4)}`;

/**
 * Price chart with range filters for one NSE counter. Daily closes come from the stored history; the newest
 * edition adds today's live price, and the % change for most ranges comes live from TradingView.
 * NSE has no free minute or hourly data, so 1D shows today's open, high, low and last instead of a line.
 */
export default function PriceRange({ sym, date, fallback = [] }: { sym: string; date?: string; fallback?: [string, number][] }) {
  const { colors } = useThemeCtx();
  const [range, setRange] = useState<Range>("6M");
  const { data, loading } = useJson<History>(`data/history/${sym}.json`);
  const live = useLive(date);
  const q = live.get(sym);

  const all = useMemo(() => {
    const rows: { d: string; c: number; v?: number | null }[] = data?.rows?.length
      ? data.rows.map((r) => ({ d: r[0], c: r[4], v: r[5] }))
      : fallback.map(([d, c]) => ({ d, c }));
    if (q && q.tradeDay) {
      const tail = rows[rows.length - 1];
      if (!tail || q.tradeDay > tail.d) rows.push({ d: q.tradeDay, c: q.price, v: q.volume });
      else if (q.tradeDay === tail.d) rows[rows.length - 1] = { ...tail, c: q.price, v: q.volume ?? tail.v };
    }
    return rows;
  }, [data, fallback, q]);

  const last = all[all.length - 1];
  const start = last ? startFor(range, last.d) : null;
  const rows = range === "1D" ? [] : all.filter((r) => !start || r.d >= start);
  const first = rows[0];
  const computed = first && last && first.c ? (last.c / first.c - 1) * 100 : undefined;
  const perfKey = (range === "2Y" || range === "1D" ? undefined : range) as PerfKey | undefined;
  const livePerf = perfKey ? q?.perf[perfKey] : undefined;
  const change = range === "1D" ? q?.pct : livePerf ?? computed;
  const hi = rows.length ? Math.max(...rows.map((r) => r.c)) : undefined;
  const lo = rows.length ? Math.min(...rows.map((r) => r.c)) : undefined;
  const line = (change ?? 0) >= 0 ? colors.up : colors.down;
  const gid = `pr-${sym}`;

  // Today's session: live when available, else the last stored bar.
  const lastBar = data?.rows?.[data.rows.length - 1];
  const day = q
    ? { o: q.open, h: q.high, l: q.low, c: q.price, d: q.tradeDay, src: "live, 15 min delayed" }
    : lastBar ? { o: lastBar[1] ?? undefined, h: lastBar[2] ?? undefined, l: lastBar[3] ?? undefined, c: lastBar[4], d: lastBar[0], src: "last stored session" } : undefined;

  return (
    <div className="min-w-0">
      <div className="no-scrollbar -mx-1 mb-3 flex gap-1 overflow-x-auto px-1" role="tablist" aria-label={`${sym} chart range`}>
        {RANGES.map((r) => (
          <button key={r} type="button" role="tab" aria-selected={r === range} onClick={() => setRange(r)}
            className={`flex-none rounded-lg px-2.5 py-1 font-mono text-[12.5px] font-semibold ${r === range ? "bg-surface-2 text-ink ring-1 ring-[var(--accent)]" : "text-muted hover:bg-surface-2"}`}>
            {r}
          </button>
        ))}
      </div>
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 text-sm">
        <span className="flex items-center gap-2"><b className="font-mono text-lg">KES {num(q?.price ?? last?.c)}</b><Change v={change} /></span>
        <span className="text-xs text-muted">
          {range === "1D" ? (day?.d ? `Session of ${fmtDay(day.d, { weekday: "short", day: "numeric", month: "short" })}` : "")
            : range === "All" && livePerf !== undefined ? `Chart from ${first ? fmtDay(first.d, { month: "short", year: "numeric" }) : "n/a"} · change since listing`
            : first ? `${fmtDay(first.d, { day: "numeric", month: "short", year: "numeric" })} to ${fmtDay(last!.d, { day: "numeric", month: "short", year: "numeric" })}` : ""}
          {range !== "1D" && isNum(hi) && ` · high ${num(hi)} · low ${num(lo)}`}
        </span>
      </div>
      {range === "1D" ? (
        day ? (
          <div className="rounded-xl bg-surface-2 p-4">
            <div className="grid grid-cols-4 gap-2 text-center font-mono text-sm">
              {([["Open", day.o], ["High", day.h], ["Low", day.l], ["Last", day.c]] as const).map(([l, v]) => (
                <div key={l}><div className="text-[11px] uppercase tracking-wide text-muted">{l}</div><b>{num(v)}</b></div>
              ))}
            </div>
            {isNum(day.h) && isNum(day.l) && day.h > day.l && isNum(day.c) && (
              <div className="relative mt-4 h-2 rounded-full bg-[var(--border)]" aria-label="Where the last price sits in today's range">
                <span className="absolute top-1/2 size-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-[var(--surface)]"
                  style={{ left: `${((day.c - day.l) / (day.h - day.l)) * 100}%`, background: line }} />
              </div>
            )}
            <p className="mt-3 text-xs text-muted">Today's range ({day.src}). Minute and hour charts need a paid intraday feed, which the NSE does not offer for free.</p>
          </div>
        ) : <p className="text-sm text-muted">No session data yet.</p>
      ) : loading && !fallback.length ? (
        <Skeleton className="h-[240px] w-full" />
      ) : rows.length < 2 ? (
        <p className="text-sm text-muted">Not enough history for this range.</p>
      ) : (
        <div className="h-[240px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={rows} margin={{ top: 6, right: 4, bottom: 0, left: 0 }}>
              <defs>
                <linearGradient id={gid} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={line} stopOpacity={0.25} />
                  <stop offset="100%" stopColor={line} stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke={colors.grid} vertical={false} />
              <XAxis dataKey="d" tickFormatter={fmtTick(range)} tick={{ fill: colors.axis, fontSize: 11 }} tickLine={false} axisLine={false} minTickGap={32} />
              <YAxis orientation="right" domain={["auto", "auto"]} tick={{ fill: colors.axis, fontSize: 11 }} tickLine={false} axisLine={false} width={52} tickFormatter={(v) => num(v)} />
              <Area dataKey="c" stroke={line} strokeWidth={2} fill={`url(#${gid})`} isAnimationActive={false} dot={false} />
              <Tooltip cursor={{ stroke: colors.axis, strokeDasharray: "3 3" }} content={({ active, payload }) => {
                const r = active && (payload?.[0]?.payload as { d: string; c: number; v?: number | null } | undefined);
                if (!r) return null;
                return <TipBox><b>{sym}</b> · {fmtDay(r.d, { weekday: "short", day: "numeric", month: "short", year: "numeric" })}<br />Close <b>KES {num(r.c)}</b>{isNum(r.v) && <><br />Volume {compact(r.v)}</>}</TipBox>;
              }} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
      <p className="mt-1 text-[11px] text-muted">
        Daily closes from {data?.source ?? "the edition's stored history"}{data ? ` (from ${fmtDay(data.rows[0]?.[0] ?? data.as_of, { month: "short", year: "numeric" })})` : ""}
        {q ? " · today's price and range changes live from TradingView" : ""} · {livePerf !== undefined ? "change from TradingView" : range === "1D" ? "change vs previous close" : "change computed from the closes shown"} · {pct(change)}
      </p>
    </div>
  );
}
