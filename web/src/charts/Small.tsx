import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ComposedChart, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useThemeCtx } from "../lib/ThemeContext";
import { compact, fmtDay, num, pct } from "../lib/format";
import { TipBox } from "../components/ui";

/** Tiny trend line for tables. */
export function Spark({ values, width = 110, height = 32 }: { values: number[]; width?: number; height?: number }) {
  const { colors } = useThemeCtx();
  if (values.length < 2) return <span className="text-xs italic text-muted">builds daily</span>;
  const c = values[values.length - 1] >= values[0] ? colors.up : colors.down;
  return (
    <div style={{ width, height }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={values.map((v, i) => ({ i, v }))} margin={{ top: 2, right: 2, bottom: 2, left: 2 }}>
          <YAxis domain={["dataMin", "dataMax"]} hide />
          <Area dataKey="v" stroke={c} strokeWidth={1.8} fill={c} fillOpacity={0.12} dot={false} isAnimationActive={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

/** One value per edition (mood, a signal score) over time. */
export function HistoryLine({ points, label, domain, height = 170, signed = false, riseIsBad = false, axisWidth = 36 }: { points: { d: string; v: number | null | undefined }[]; label: string; domain?: [number, number]; height?: number; signed?: boolean; riseIsBad?: boolean; axisWidth?: number }) {
  const { colors } = useThemeCtx();
  const data = points.filter((p) => typeof p.v === "number");
  if (data.length < 2) return <p className="py-6 text-center text-sm text-muted">The chart fills in as daily editions build up ({data.length} so far).</p>;
  const rose = (data[data.length - 1].v as number) >= (data[0].v as number);
  const c = rose !== riseIsBad ? colors.up : colors.down;
  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: 0 }}>
          <CartesianGrid stroke={colors.grid} vertical={false} />
          <XAxis dataKey="d" tickFormatter={(d) => fmtDay(d)} tick={{ fill: colors.axis, fontSize: 12 }} tickLine={false} axisLine={false} minTickGap={24} />
          <YAxis orientation="right" domain={domain ?? ["auto", "auto"]} tick={{ fill: colors.axis, fontSize: 12 }} tickLine={false} axisLine={false} width={axisWidth} />
          {signed && <ReferenceLine y={0} stroke={colors.axis} />}
          <Tooltip content={({ active, payload }) => {
            const r = active && payload?.[0]?.payload;
            return r ? <TipBox><b>{fmtDay(r.d, { weekday: "short", day: "numeric", month: "short" })}</b><br />{label}: {signed && r.v > 0 ? "+" : ""}{r.v}</TipBox> : null;
          }} />
          <Line dataKey="v" stroke={c} strokeWidth={2} dot={{ r: 3, fill: c }} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Horizontal bars from a zero line: [label, value, tooltip extra]. */
export function Diverging({ rows, height, unit = "%" }: { rows: { label: string; value: number; note?: string }[]; height?: number; unit?: string }) {
  const { colors } = useThemeCtx();
  const max = Math.max(1, ...rows.map((r) => Math.abs(r.value)));
  return (
    <div style={{ height: height ?? rows.length * 30 + 10 }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 52, bottom: 4, left: 4 }}>
          <XAxis type="number" domain={[-max, max]} hide />
          <YAxis type="category" dataKey="label" width={64} tick={{ fill: colors.ink, fontSize: 12, fontFamily: "JetBrains Mono" }} tickLine={false} axisLine={false} />
          <ReferenceLine x={0} stroke={colors.axis} />
          <Tooltip cursor={{ fill: "transparent" }} content={({ active, payload }) => {
            const r = active && payload?.[0]?.payload;
            return r ? <TipBox><b>{r.label}</b>{r.note && <> {r.note}</>}<br />{pct(r.value)}</TipBox> : null;
          }} />
          <Bar dataKey="value" radius={4} isAnimationActive={false} label={{ position: "right", fill: colors.axis, fontSize: 12, formatter: (v: unknown) => `${Number(v) > 0 ? "+" : ""}${Number(v).toFixed(2)}${unit}` }}>
            {rows.map((r) => <Cell key={r.label} fill={r.value > 0 ? colors.up : r.value < 0 ? colors.down : colors.flat} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Daily closes with volume underneath (global stocks). */
export function PriceVolume({ ohlc, sym, ccy = "$" }: { ohlc: [string, number, number, number, number, number | null][]; sym: string; ccy?: string }) {
  const { colors } = useThemeCtx();
  if (!ohlc || ohlc.length < 2) return null;
  const data = ohlc.map(([d, o, h, l, c, v]) => ({ d, o, h, l, c, v: v ?? 0 }));
  const up = data[data.length - 1].c >= data[0].c;
  const line = up ? colors.up : colors.down;
  return (
    <div className="h-[260px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: 0 }}>
          <CartesianGrid stroke={colors.grid} vertical={false} />
          <XAxis dataKey="d" tickFormatter={(d) => fmtDay(d)} tick={{ fill: colors.axis, fontSize: 12 }} tickLine={false} axisLine={false} minTickGap={28} />
          <YAxis yAxisId="p" orientation="right" domain={["auto", "auto"]} tick={{ fill: colors.axis, fontSize: 12 }} tickLine={false} axisLine={false} width={52} />
          <YAxis yAxisId="v" hide domain={[0, (max: number) => max * 4]} />
          <Bar yAxisId="v" dataKey="v" fill={colors.axis} fillOpacity={0.25} isAnimationActive={false} />
          <Area yAxisId="p" dataKey="c" stroke={line} strokeWidth={2} fill={line} fillOpacity={0.1} dot={false} isAnimationActive={false} />
          <Tooltip cursor={{ stroke: colors.axis, strokeDasharray: "3 3" }} content={({ active, payload }) => {
            const r = active && payload?.[0]?.payload;
            return r ? (
              <TipBox>
                <b>{sym}</b> · {fmtDay(r.d, { weekday: "short", day: "numeric", month: "short" })}
                <br />O {num(r.o)} H {num(r.h)}<br />L {num(r.l)} C <b>{ccy}{num(r.c)}</b><br />Vol {compact(r.v)}
              </TipBox>
            ) : null;
          }} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Fund yields with the market average marked. */
export function YieldBars({ rows, avg }: { rows: { label: string; value: number }[]; avg?: number }) {
  const { colors } = useThemeCtx();
  return (
    <div style={{ height: rows.length * 32 + 20 }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 52, bottom: 4, left: 4 }}>
          <XAxis type="number" domain={[0, "dataMax"]} hide />
          <YAxis type="category" dataKey="label" width={110} tick={{ fill: colors.ink, fontSize: 12 }} tickLine={false} axisLine={false} />
          {avg !== undefined && <ReferenceLine x={avg} stroke={colors.amber} strokeDasharray="5 4" label={{ value: `avg ${avg.toFixed(2)}%`, position: "top", fill: colors.axis, fontSize: 12 }} />}
          <Tooltip cursor={{ fill: "transparent" }} content={({ active, payload }) => {
            const r = active && payload?.[0]?.payload;
            return r ? <TipBox><b>{r.label}</b><br />Yield {r.value.toFixed(2)}%</TipBox> : null;
          }} />
          <Bar dataKey="value" radius={4} fill={colors.blue} isAnimationActive={false} label={{ position: "right", fill: colors.axis, fontSize: 12, formatter: (v: unknown) => `${Number(v).toFixed(2)}%` }} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

const PALETTE = ["#2563EB", "#0D9488", "#7C3AED", "#D97706", "#DB2777", "#0891B2", "#65A30D"];

/** Several series by date, e.g. fund yields. */
export function MultiLine({ series, height = 230, unit = "%" }: { series: { name: string; points: { d: string; v: number }[] }[]; height?: number; unit?: string }) {
  const { colors } = useThemeCtx();
  const dates = Array.from(new Set(series.flatMap((s) => s.points.map((p) => p.d)))).sort();
  if (dates.length < 2) return <p className="py-6 text-center text-sm text-muted">History builds daily.</p>;
  const data = dates.map((d) => {
    const row: Record<string, number | string> = { d };
    series.forEach((s) => {
      const p = s.points.find((x) => x.d === d);
      if (p) row[s.name] = p.v;
    });
    return row;
  });
  return (
    <>
      <div style={{ height }} className="w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: 0 }}>
            <CartesianGrid stroke={colors.grid} vertical={false} />
            <XAxis dataKey="d" tickFormatter={(d) => fmtDay(d)} tick={{ fill: colors.axis, fontSize: 12 }} tickLine={false} axisLine={false} minTickGap={28} />
            <YAxis orientation="right" domain={["auto", "auto"]} tick={{ fill: colors.axis, fontSize: 12 }} tickLine={false} axisLine={false} width={44} tickFormatter={(v) => `${v}${unit}`} />
            <Tooltip content={({ active, payload, label }) =>
              active && payload?.length ? (
                <TipBox>
                  <b>{fmtDay(String(label), { day: "numeric", month: "short", year: "numeric" })}</b>
                  {payload.map((p) => <div key={String(p.dataKey)} style={{ color: p.color }}>{String(p.dataKey)}: {Number(p.value).toFixed(2)}{unit}</div>)}
                </TipBox>
              ) : null
            } />
            {series.map((s, i) => <Line key={s.name} dataKey={s.name} stroke={PALETTE[i % PALETTE.length]} strokeWidth={2} dot={false} connectNulls isAnimationActive={false} />)}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
        {series.map((s, i) => <span key={s.name} className="inline-flex items-center gap-1.5"><i className="inline-block h-[3px] w-4 rounded" style={{ background: PALETTE[i % PALETTE.length] }} />{s.name}</span>)}
      </div>
    </>
  );
}

