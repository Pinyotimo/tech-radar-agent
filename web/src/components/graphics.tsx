import { useId, useMemo } from "react";
import { TrendIcon } from "./TrendIcon";
import { motion } from "motion/react";
import { Link } from "react-router-dom";
import { cn } from "@/lib/utils";
import { isNum, num, pct, tone } from "@/lib/format";

type Blip = { sym: string; score?: number | null; chg?: number | null };

/**
 * Animated radar: a sweeping beam over rings, with one blip per NSE counter.
 * A blip's distance from the centre follows its signal score (strong signals sit
 * further out) and its colour follows the day's move. Purely decorative data art.
 */
export function RadarHero({ blips = [], className, labels = true }: { blips?: Blip[]; className?: string; labels?: boolean }) {
  const uid = useId().replace(/:/g, "");
  const core = `rg-core-${uid}`, beam = `rg-beam-${uid}`;
  const pts = useMemo(
    () =>
      blips.slice(0, 8).map((b, i, a) => {
        const ang = (i / Math.max(a.length, 1)) * Math.PI * 2 - Math.PI / 2 + 0.35;
        const r = 34 + Math.min(Math.abs(b.score ?? 0), 100) * 0.5;
        return { ...b, x: 100 + Math.cos(ang) * r, y: 100 + Math.sin(ang) * r, t: tone(b.chg) };
      }),
    [blips],
  );
  return (
    <svg viewBox="0 0 200 200" className={cn("radar-art", className)} role="img" aria-label="Radar of today's NSE watchlist signals">
      <defs>
        <radialGradient id={core} cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="var(--accent)" stopOpacity=".35" />
          <stop offset="100%" stopColor="var(--accent)" stopOpacity="0" />
        </radialGradient>
        <linearGradient id={beam} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%" stopColor="var(--accent)" stopOpacity="0" />
          <stop offset="100%" stopColor="var(--accent)" stopOpacity=".55" />
        </linearGradient>
      </defs>
      <circle cx="100" cy="100" r="96" fill={`url(#${core})`} />
      {[24, 48, 72, 96].map((r) => (
        <circle key={r} cx="100" cy="100" r={r} fill="none" stroke="currentColor" strokeOpacity=".16" strokeDasharray={r === 96 ? "0" : "2 4"} />
      ))}
      <line x1="4" y1="100" x2="196" y2="100" stroke="currentColor" strokeOpacity=".12" />
      <line x1="100" y1="4" x2="100" y2="196" stroke="currentColor" strokeOpacity=".12" />
      <g className="radar-beam">
        <path d="M100 100 L196 100 A96 96 0 0 0 167.9 32.1 Z" fill={`url(#${beam})`} opacity=".7" />
        <line x1="100" y1="100" x2="196" y2="100" stroke="var(--accent)" strokeWidth="1.2" />
      </g>
      {pts.map((p, i) => (
        <g key={p.sym}>
          <motion.circle cx={p.x} cy={p.y} fill={`var(--${p.t === "flat" ? "flat" : p.t})`} initial={{ r: 3, opacity: 0.5 }}
            animate={{ r: [3, 11, 3], opacity: [0.5, 0, 0.5] }} transition={{ duration: 2.6, repeat: Infinity, delay: i * 0.33 }} />
          <motion.circle cx={p.x} cy={p.y} fill={`var(--${p.t === "flat" ? "flat" : p.t})`} initial={{ r: 0 }} animate={{ r: 3.2 }}
            transition={{ delay: 0.3 + i * 0.08, type: "spring", stiffness: 260, damping: 14 }} />
          {labels && <text x={p.x} y={p.y - 7} textAnchor="middle" className="radar-label">{p.sym}</text>}
        </g>
      ))}
      <circle cx="100" cy="100" r="3" fill="var(--accent)" />
    </svg>
  );
}

/** Endless ticker tape of the watchlist; links to each counter's analysis. Pauses on hover. */
export function TickerTape({ items, href }: { items: { sym: string; price?: number | null; chg?: number | null }[]; href: (sym: string) => string }) {
  if (!items.length) return null;
  const row = [...items, ...items, ...items];
  return (
    <div className="ticker group relative overflow-hidden rounded-2xl border border-line bg-surface" aria-label="NSE watchlist ticker">
      <div className="ticker-track flex w-max gap-6 py-2.5 group-hover:[animation-play-state:paused]">
        {row.map((c, i) => (
          <Link key={i} to={href(c.sym)} tabIndex={i < items.length ? 0 : -1} aria-hidden={i >= items.length || undefined}
            className="flex items-center gap-2 whitespace-nowrap px-1 text-sm hover:text-accent">
            <b className="tick">{c.sym}</b>
            <span className="tabular font-mono">{isNum(c.price) ? num(c.price) : "n/a"}</span>
            <span className={cn("tabular inline-flex items-center gap-1 font-mono text-xs font-bold", tone(c.chg) === "up" ? "text-up" : tone(c.chg) === "down" ? "text-down" : "text-muted")}>
              <TrendIcon v={c.chg} className="size-3.5" />{pct(c.chg)}
            </span>
          </Link>
        ))}
      </div>
      <div className="pointer-events-none absolute inset-y-0 left-0 w-12 bg-gradient-to-r from-[var(--surface)] to-transparent" />
      <div className="pointer-events-none absolute inset-y-0 right-0 w-12 bg-gradient-to-l from-[var(--surface)] to-transparent" />
    </div>
  );
}

/** Soft animated background shapes for the hero. */
export function HeroOrbs() {
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0 overflow-hidden rounded-[inherit]">
      <motion.div className="absolute -left-16 -top-24 size-72 rounded-full blur-3xl" style={{ background: "var(--glow-1)" }}
        animate={{ x: [0, 40, 0], y: [0, 20, 0] }} transition={{ duration: 14, repeat: Infinity, ease: "easeInOut" }} />
      <motion.div className="absolute -bottom-28 right-0 size-80 rounded-full blur-3xl" style={{ background: "var(--glow-2)" }}
        animate={{ x: [0, -50, 0], y: [0, -24, 0] }} transition={{ duration: 18, repeat: Infinity, ease: "easeInOut" }} />
      <div className="hero-grid absolute inset-0" />
    </div>
  );
}

/** Small market-line motif drawn behind each section heading. */
export function SectionArt({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 160 40" className={cn("section-art", className)} aria-hidden>
      <motion.path d="M0 30 L18 26 L32 31 L50 18 L66 22 L84 10 L100 16 L118 6 L136 12 L160 4" fill="none" stroke="var(--accent)" strokeWidth="2"
        strokeLinecap="round" strokeLinejoin="round" initial={{ pathLength: 0, opacity: 0 }} whileInView={{ pathLength: 1, opacity: 0.55 }}
        viewport={{ once: true }} transition={{ duration: 1.2, ease: "easeOut" }} />
      {[8, 26, 44, 62, 80, 98, 116, 134, 152].map((x, i) => (
        <motion.rect key={x} x={x} width="5" rx="1" fill="var(--accent)" opacity=".14" initial={{ height: 0, y: 40 }}
          whileInView={{ height: 8 + ((i * 7) % 20), y: 40 - (8 + ((i * 7) % 20)) }} viewport={{ once: true }} transition={{ delay: 0.05 * i, duration: 0.5 }} />
      ))}
    </svg>
  );
}
