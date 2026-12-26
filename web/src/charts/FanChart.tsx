import { Area, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Counter } from "../lib/types";
import { fmtDay, num, pct } from "../lib/format";
import { useThemeCtx } from "../lib/ThemeContext";
import { TipBox } from "../components/ui";

type Row = { d: string; close?: number; sma20?: number; band?: [number, number]; mid?: number; est?: boolean };

function nextTradingDays(last: string, n: number) {
  const out: string[] = [];
  const d = new Date(`${last}T12:00:00`);
  while (out.length < n) {
    d.setDate(d.getDate() + 1);
    if (d.getDay() !== 0 && d.getDay() !== 6) out.push(d.toISOString().slice(0, 10));
  }
  return out;
}

/** Closes, 20-day average and the 5-trading-day estimate with its 80% range. */
export default function FanChart({ c, days = 60, height = 280 }: { c: Counter; days?: number; height?: number }) {
  const { colors } = useThemeCtx();
  const full = c.series || [];
  if (full.length < 2) return null;
  const closes = full.map(([, p]) => p);
  const sma = closes.map((_, i) => (i >= 19 ? closes.slice(i - 19, i + 1).reduce((a, b) => a + b, 0) / 20 : undefined));
  const start = Math.max(0, full.length - days);
  const rows: Row[] = full.slice(start).map(([d, p], i) => ({ d, close: p, sma20: sma[start + i] }));
  const fc = c.fc;
  if (fc) {
    const last = rows[rows.length - 1];
    last.band = [last.close!, last.close!];
    last.mid = last.close;
    nextTradingDays(last.d, fc.horizon).forEach((d, k) =>
      rows.push({ d, band: [fc.lo_path[k], fc.hi_path[k]], mid: fc.path[k], est: true }),
    );
  }
  const up = closes[closes.length - 1] >= closes[start];
  const line = up ? colors.up : colors.down;
  const lastDate = full[full.length - 1][0];
  const gid = `g-${c.sym}`;
  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={rows} margin={{ top: 8, right: 4, bottom: 0, left: 0 }}>
          <defs>
            <linearGradient id={gid} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={line} stopOpacity={0.25} />
              <stop offset="100%" stopColor={line} stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke={colors.grid} vertical={false} />
          <XAxis dataKey="d" tickFormatter={(d) => fmtDay(d)} tick={{ fill: colors.axis, fontSize: 11 }} tickLine={false} axisLine={false} minTickGap={28} />
          <YAxis orientation="right" domain={["auto", "auto"]} tick={{ fill: colors.axis, fontSize: 11 }} tickLine={false} axisLine={false} width={52} tickFormatter={(v) => num(v)} />
          <ReferenceLine x={lastDate} stroke={colors.axis} strokeDasharray="3 3" label={{ value: "estimate →", position: "insideTopRight", fill: colors.axis, fontSize: 11 }} />
          <Area dataKey="band" stroke={colors.blue} strokeOpacity={0.5} fill={colors.band} isAnimationActive={false} connectNulls />
          <Area dataKey="close" stroke={line} strokeWidth={2} fill={`url(#${gid})`} isAnimationActive={false} dot={false} />
          <Line dataKey="sma20" stroke={colors.amber} strokeWidth={1.6} strokeDasharray="5 4" dot={false} isAnimationActive={false} />
          <Line dataKey="mid" stroke={colors.blue} strokeWidth={2} strokeDasharray="4 3" dot={false} isAnimationActive={false} connectNulls />
          <Tooltip
            cursor={{ stroke: colors.axis, strokeDasharray: "3 3" }}
            content={({ active, payload }) => {
              const r = active && (payload?.[0]?.payload as Row | undefined);
              if (!r) return null;
              return (
                <TipBox>
                  <b>{c.sym}</b> · {fmtDay(r.d, { weekday: "short", day: "numeric", month: "short" })}
                  {r.est ? (
                    <>
                      <br />Estimate middle KES {num(r.mid)}
                      <br />80% range {num(r.band?.[0])} – {num(r.band?.[1])}
                      <br /><i>Estimate, not a promise</i>
                    </>
                  ) : (
                    <>
                      <br />Close <b>KES {num(r.close)}</b>
                      {r.sma20 !== undefined && <><br />20-day avg {num(r.sma20)}</>}
                      {r.close !== undefined && fc && r.d === lastDate && <><br />5-day middle {pct(fc.exp_pct, 1)}</>}
                    </>
                  )}
                </TipBox>
              );
            }}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

export function FanKey({ withFan = true }: { withFan?: boolean }) {
  return (
    <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
      <span className="inline-flex items-center gap-1.5"><i className="inline-block h-[3px] w-4 rounded bg-[var(--up)]" />Close</span>
      <span className="inline-flex items-center gap-1.5"><i className="inline-block h-[3px] w-4 rounded bg-[var(--amber)]" />20-day average</span>
      {withFan && <span className="inline-flex items-center gap-1.5"><i className="inline-block h-2.5 w-4 rounded border border-[var(--accent)] bg-[color-mix(in_srgb,var(--accent)_22%,transparent)]" />5-day estimate, 80% range</span>}
    </div>
  );
}
