import { Bar, BarChart, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Signal } from "../lib/types";
import { useThemeCtx } from "../lib/ThemeContext";
import { TipBox } from "../components/ui";

const WEIGHTS: [string, string, number][] = [
  ["trend", "Trend", 0.3],
  ["momentum", "Momentum", 0.2],
  ["rsi", "RSI", 0.15],
  ["news", "News tone", 0.2],
  ["estimate", "5-day estimate", 0.15],
];

/** How many points each part adds to the -100..+100 signal score. */
export default function SignalBars({ sig }: { sig: Signal }) {
  const { colors } = useThemeCtx();
  const rows = WEIGHTS.map(([k, label, w]) => ({ k, label, w, v: Math.round((sig.components[k] ?? 0) * w * 100), why: sig.why[k] }));
  const max = Math.max(30, ...rows.map((r) => Math.abs(r.v)));
  return (
    <div className="h-[190px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 30, bottom: 4, left: 4 }}>
          <XAxis type="number" domain={[-max, max]} hide />
          <YAxis type="category" dataKey="label" width={104} tick={{ fill: colors.ink, fontSize: 12 }} tickLine={false} axisLine={false} />
          <ReferenceLine x={0} stroke={colors.axis} />
          <Tooltip
            cursor={{ fill: "transparent" }}
            content={({ active, payload }) => {
              const r = active && (payload?.[0]?.payload as (typeof rows)[number]);
              return r ? (
                <TipBox>
                  <b>{r.label}</b> (weight {r.w * 100}%)<br />
                  {r.why}<br />Adds {r.v > 0 ? "+" : ""}{r.v} points
                </TipBox>
              ) : null;
            }}
          />
          <Bar dataKey="v" barSize={16} radius={[0, 4, 4, 0]} isAnimationActive={false} label={{ position: "right", fill: colors.axis, fontSize: 12, formatter: (v: unknown) => `${Number(v) > 0 ? "+" : ""}${v}` }}>
            {rows.map((r) => (
              <Cell key={r.k} fill={r.v > 0 ? colors.up : r.v < 0 ? colors.down : colors.flat} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function ScoreMeter({ score, label }: { score: number; label: string }) {
  const pos = (score + 100) / 2;
  const cls = score >= 25 ? "up" : score <= -25 ? "down" : "";
  return (
    <div className="mb-2" title={`Signal score ${score} on a scale from -100 to +100`}>
      <div className="relative h-2.5 rounded-full" style={{ background: "linear-gradient(90deg,var(--down),var(--surface-2) 50%,var(--up))" }}>
        <span className="absolute -top-1 h-[18px] w-1 -translate-x-1/2 rounded bg-[var(--ink)]" style={{ left: `${pos}%` }} />
      </div>
      <div className="mt-1.5 flex items-center justify-between font-mono text-xs text-muted">
        <span>-100</span>
        <span className={`chip ${cls}`}>{label} {score > 0 ? "+" : ""}{score}</span>
        <span>+100</span>
      </div>
    </div>
  );
}
