import { AnimatePresence, motion } from "motion/react";
import { EASE } from "../components/motion";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CalendarRange, Gauge as GaugeIcon, Grid3x3, Newspaper, Sparkles, Target, TriangleAlert } from "lucide-react";
import type { Counter, Edition, NewsItem } from "../lib/types";
import { isNum, kes, num, pct } from "../lib/format";
import { Card, Change, Chip, Empty, Kpi, Out, Provenance, SectionTitle, SignalChip } from "../components/ui";
import FanChart, { FanKey } from "../charts/FanChart";
import SignalBars, { ScoreMeter } from "../charts/SignalBars";
import { Gauge, RangeBar, SplitBar, ToneChip } from "../charts/Bits";
import ScrollTable from "../components/ScrollTable";
import { LiveBadge, useLive, type LiveQuote } from "../lib/live";
import PriceRange from "../charts/PriceRange";

/** Live price and 1D change over the stored counter (the newest edition only). */
function liveCounter(c: Counter, q?: LiveQuote): Counter {
  return q ? { ...c, price: q.price, fresh: true, ind: { ...c.ind, chg_1d: q.pct ?? c.ind.chg_1d } } : c;
}

export function DeskTable({ counters: stored, compact = false, date }: { counters: Counter[]; compact?: boolean; date?: string }) {
  const live = useLive(date);
  const counters = stored.map((c) => liveCounter(c, live.get(c.sym)));
  const span = Math.max(1, ...counters.filter((c) => c.fc).map((c) => Math.max(Math.abs(c.fc!.low_pct), Math.abs(c.fc!.high_pct)))) * 1.05;
  return (
    <>
    <div className="grid gap-2.5 sm:grid-cols-2 md:hidden">
      {counters.map((c) => (
        <Link key={c.sym} to={`?tab=desk&sym=${c.sym}`} className="card flex min-w-0 flex-col gap-2 p-3.5">
          <div className="flex items-center justify-between gap-2">
            <span className="flex min-w-0 items-center gap-2"><span className="tick">{c.sym}</span><span className="truncate text-sm text-muted">{c.name}</span></span>
            {isNum(c.price) && <Change v={c.ind.chg_1d} />}
          </div>
          {isNum(c.price) ? (
            <>
              <div className="flex items-baseline justify-between gap-2">
                <b className="tabular font-mono text-lg">KES {num(c.price)}</b>
                <SignalChip score={c.signal?.score} label={c.signal?.label} />
              </div>
              <div>
                <div className="mb-1 flex justify-between text-[11px] text-muted"><span>5-day estimate · 80% range</span><span>Odds up {isNum(c.fc?.p_up) ? `${c.fc!.p_up!.toFixed(0)}%` : "n/a"}</span></div>
                <RangeBar lo={c.fc?.low_pct} hi={c.fc?.high_pct} mid={c.fc?.exp_pct} span={span} />
              </div>
              {!compact && <div className="flex gap-3 font-mono text-[11.5px] text-muted"><span>20D {pct(c.ind.chg_20d)}</span><span>RSI {isNum(c.ind.rsi14) ? c.ind.rsi14.toFixed(0) : "n/a"}</span></div>}
            </>
          ) : <span className="text-sm text-muted">No price this run</span>}
        </Link>
      ))}
    </div>
    <ScrollTable className="hidden md:block">
      <table className="data">
        <thead>
          <tr>
            <th>Counter</th><th className="num">Last (KES)</th><th className="num">1D</th>
            {!compact && <><th className="num">20D</th><th className="num">RSI</th></>}
            <th>Signal</th><th>5-day estimate · 80% range</th><th className="num">Odds up</th>
          </tr>
        </thead>
        <tbody>
          {counters.map((c) => (
            <tr key={c.sym} className="hover:bg-surface-2/60">
              <td className="whitespace-nowrap">
                <Link to={`?tab=desk&sym=${c.sym}`} className="tick hover:bg-[var(--accent)] hover:text-white">{c.sym}</Link>{" "}
                <span className="hidden text-muted sm:inline">{c.name}</span>
              </td>
              {isNum(c.price) ? (
                <>
                  <td className="num font-mono">{num(c.price)}{c.fresh === false && <Chip kind="amber" title="Source did not return a price this run; last stored close">stale</Chip>}</td>
                  <td className="num"><Change v={c.ind.chg_1d} /></td>
                  {!compact && <><td className="num"><Change v={c.ind.chg_20d} /></td><td className="num font-mono">{isNum(c.ind.rsi14) ? c.ind.rsi14.toFixed(0) : "n/a"}</td></>}
                  <td><SignalChip score={c.signal?.score} label={c.signal?.label} /></td>
                  <td><RangeBar lo={c.fc?.low_pct} hi={c.fc?.high_pct} mid={c.fc?.exp_pct} span={span} /></td>
                  <td className="num font-mono">{isNum(c.fc?.p_up) ? `${c.fc!.p_up!.toFixed(0)}%` : "n/a"}</td>
                </>
              ) : (
                <td colSpan={compact ? 5 : 7} className="text-muted">No price this run</td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </ScrollTable>
    </>
  );
}

function Accuracy({ c }: { c: Counter }) {
  const bt = c.fc?.backtest;
  if (!bt) return <p className="mt-3 text-xs text-muted">The accuracy check needs more stored history.</p>;
  const better = bt.mape < bt.mape_naive;
  return (
    <p className="mt-3 flex gap-2 rounded-xl bg-surface-2 p-3 text-[13px] text-ink-2">
      <Target className="mt-0.5 size-4 flex-none text-accent" />
      <span>
        <b>Track record ({bt.tests} past tests):</b> typical miss {bt.mape.toFixed(1)}% vs {bt.mape_naive.toFixed(1)}% for "no change", so{" "}
        {better ? "slightly better than assuming no change" : "no better than assuming the price stays the same"}
        {isNum(bt.hit_rate) && <> · direction right {bt.hit_rate.toFixed(0)}% of {bt.direction_tests} moves</>}
        {isNum(bt.coverage) && <> · actual close inside the range {bt.coverage.toFixed(0)}% of the time</>}.
      </span>
    </p>
  );
}

function Headlines({ items, empty }: { items: NewsItem[]; empty: string }) {
  if (!items.length) return <Empty>{empty}</Empty>;
  return (
    <ul className="divide-y divide-[var(--border)]">
      {items.map((it, i) => (
        <li key={i} className="flex items-start gap-3 py-2.5 text-[13.5px]">
          <ToneChip s={it.sentiment} />
          <div className="min-w-0">
            <Out href={it.url} className="font-semibold text-ink">{it.title}</Out>
            <span className="text-muted"> · {it.source}</span>
            {(it.tickers || []).map((t) => <span key={t} className="tick ml-1 text-[11px]">{t}</span>)}
          </div>
        </li>
      ))}
    </ul>
  );
}

function CounterPanel({ c: stored, live, date }: { c: Counter; live?: LiveQuote; date?: string }) {
  const c = liveCounter(stored, live);
  const i = c.ind;
  const kpis: [string, string][] = [
    [live ? "Price now · 15 min delay" : "Last close", kes(c.price)],
    ["20-day avg", num(i.sma20)],
    ["RSI (14)", isNum(i.rsi14) ? i.rsi14.toFixed(0) : "n/a"],
    ["Volatility / yr", isNum(i.vol_ann) ? `${i.vol_ann.toFixed(0)}%` : "n/a"],
    ["52-week position", isNum(i.range_pos) ? `${i.range_pos.toFixed(0)}%` : "n/a"],
    ["P/E · Div yield", [isNum(i.pe) ? i.pe.toFixed(1) : "", isNum(i.div_yield) ? `${i.div_yield.toFixed(1)}%` : ""].filter(Boolean).join(" · ") || "n/a"],
  ];
  return (
    <Card>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-lg">
          <span className="tick text-sm">{c.sym}</span><b className="font-display">{c.name}</b>
          {c.fresh === false && <Chip kind="amber">stale price</Chip>}
        </div>
        <div className="flex items-center gap-2"><Change v={i.chg_1d} /><SignalChip score={c.signal?.score} label={c.signal?.label} /></div>
      </div>
      {live && isNum(stored.price) && <p className="-mt-1 mb-3 text-xs text-muted">Indicators, signal and the 5-day range use the edition's close of KES {num(stored.price)}.</p>}
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
        {kpis.map(([l, v]) => <Kpi key={l} label={l} value={v} />)}
      </div>
      <div className="mb-2 mt-5 text-[12.5px] font-semibold text-muted">Price history</div>
      <PriceRange key={c.sym} sym={c.sym} date={date} fallback={stored.series} />
      <div className="mt-6 grid gap-6 lg:grid-cols-[1.5fr_1fr]">
        <div className="min-w-0">
          <div className="mb-1 text-[12.5px] font-semibold text-muted">Last 60 trading days and the next 5 (estimate)</div>
          <FanChart c={c} />
          <FanKey withFan={!!c.fc} />
          <Accuracy c={c} />
        </div>
        <div className="min-w-0">
          <div className="mb-2 text-[12.5px] font-semibold text-muted">Signal score and what drives it</div>
          {c.signal ? (
            <>
              <ScoreMeter score={c.signal.score} label={c.signal.label} />
              <SignalBars sig={c.signal} />
              {c.signal.watch.length > 0 && (
                <>
                  <div className="mb-1 mt-3 text-[12.5px] font-semibold text-muted">Price levels to watch</div>
                  <ul className="list-disc space-y-1 pl-5 text-[13.5px] text-ink-2">{c.signal.watch.map((w, k) => <li key={k}>{w}</li>)}</ul>
                </>
              )}
            </>
          ) : <Empty>Signals need at least 15 trading days of stored closes.</Empty>}
        </div>
      </div>
      {c.note && (
        <div className="mt-4 flex items-start gap-2.5 rounded-xl bg-[color-mix(in_srgb,#8b5cf6_9%,var(--surface))] p-3">
          <Chip kind="ai"><Sparkles className="size-3" />AI note</Chip>
          <p className="text-sm text-ink-2">{c.note}</p>
        </div>
      )}
      <div className="mb-1 mt-5 text-[12.5px] font-semibold text-muted">Headlines matched to {c.sym}</div>
      <Headlines items={c.news} empty="No headlines mentioned this counter in the collected feeds." />
      {c.corp[0] && (
        <p className="mt-3 flex items-center gap-1.5 text-[13px] text-muted">
          <CalendarRange className="size-4" />Book closure in {c.corp[0].days} days{c.corp[0].dps ? `, dividend per share ${c.corp[0].dps}` : ""}.
        </p>
      )}
    </Card>
  );
}

function Corr({ syms = [], matrix = [] }: { syms?: string[]; matrix?: (number | null)[][] }) {
  if (syms.length < 2) return null;
  return (
    <Card title="How the counters move together" icon={<Grid3x3 />}>
      <ScrollTable card={false} stack={false}>
        <table className="w-full font-mono text-[10.5px] sm:text-xs">
          <thead><tr><th /> {syms.map((s) => <th key={s} className="px-0.5 py-1.5 text-muted sm:px-2">{s}</th>)}</tr></thead>
          <tbody>
            {syms.map((s, r) => (
              <tr key={s}>
                <th className="px-0.5 py-1.5 text-left text-muted sm:px-2">{s}</th>
                {syms.map((t, k) => {
                  const v = matrix[r]?.[k];
                  return (
                    <td key={t} title={isNum(v) ? `${s} vs ${t}: ${v.toFixed(2)}` : ""} className="rounded-md px-0.5 py-2 text-center sm:min-w-[54px] sm:px-2"
                      style={isNum(v) ? { background: `color-mix(in srgb, ${v >= 0 ? "var(--up)" : "var(--down)"} ${Math.abs(v) * 55}%, transparent)` } : {}}>
                      {isNum(v) ? `${v > 0 ? "+" : ""}${v.toFixed(2)}` : "–"}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </ScrollTable>
      <p className="mt-2 text-xs text-muted">Correlation of daily changes: +1 means they tend to move together, 0 means no link. Counters that move together add less diversification.</p>
    </Card>
  );
}

export default function Desk({ ed }: { ed: Edition }) {
  const d = ed.desk;
  const [params] = useSearchParams();
  const priced = d.counters.filter((c) => isNum(c.price));
  const [pick, setPick] = useState<string | null>(null);
  const sel = priced.find((c) => c.sym === (pick ?? params.get("sym"))) ?? priced[0];
  const live = useLive(ed.meta.date);
  const mn = d.market_news;
  const pos = mn.filter((n) => isNum(n.sentiment) && n.sentiment >= 0.15).length;
  const neg = mn.filter((n) => isNum(n.sentiment) && n.sentiment <= -0.15).length;
  const neu = mn.filter((n) => isNum(n.sentiment)).length - pos - neg;
  return (
    <div className="space-y-6">
      <SectionTitle title="Investor Desk · NSE watchlist" sub="Signals, 5-day estimate ranges, news tone and a track record for each counter you follow." icon={<GaugeIcon />} />
      <div className="flex gap-3 rounded-2xl border border-amber-400/40 bg-amber-400/10 p-4 text-sm text-ink-2">
        <TriangleAlert className="mt-0.5 size-5 flex-none text-amber-600 dark:text-amber-300" />
        <p><b>Estimates, not advice.</b> Signals and 5-day ranges come from past closes and this week's headlines using simple, published rules. They know nothing about orders, results dates or news not yet printed, and the track record shows how little they beat "no change". Use them to decide what to look into, and check the company's own announcements before you buy or sell.</p>
      </div>
      {!d.counters.length ? <Empty>No watchlist prices were available, so there is nothing to analyse in this edition.</Empty> : (
        <>
          <div className="grid gap-4 md:grid-cols-2">
            <Card title="Market mood" icon={<GaugeIcon />}>
              {d.mood ? (
                <>
                  <Gauge value={d.mood.index} label={d.mood.label} />
                  <p className="mt-2 text-[13px] text-muted">
                    {d.mood.adv} counters rose, {d.mood.dec} fell and {d.mood.flat} were flat in the last session
                    {isNum(d.mood.news_tone) ? `; ${d.mood.news_count} market headlines read ${d.mood.news_tone >= 0.15 ? "positive" : d.mood.news_tone <= -0.15 ? "negative" : "neutral"}` : "; no market headlines to read"}. Breadth counts 60%, headline tone 40%.
                  </p>
                </>
              ) : <Empty>No breadth or market headlines this run, so there is no mood reading.</Empty>}
            </Card>
            <Card title="Market news study" icon={<Newspaper />}>
              {mn.length ? (
                <>
                  <SplitBar up={pos} flat={neu} down={neg} labels={["positive", "neutral", "negative"]} />
                  <div className="mt-2 max-h-[300px] overflow-y-auto pr-1"><Headlines items={mn.slice(0, 12)} empty="" /></div>
                </>
              ) : <Empty>No Kenyan market headlines were collected this run.</Empty>}
            </Card>
          </div>
          <div>
            <h3 className="mb-2 text-base font-bold">Watchlist at a glance</h3>
            <LiveBadge editionDate={ed.meta.date} className="mb-2" />
            <DeskTable counters={d.counters} date={ed.meta.date} />
            <p className="mt-2 text-xs text-muted">5-day estimate: the average of three simple methods (no change, half the recent trend, a pull back toward the 20-day average). The 80% range comes from each counter's own recent swings. "Odds up" is the share of that range above the last close.</p>
          </div>
          {sel && (
            <div>
              <div className="no-scrollbar -mx-1 mb-3 flex gap-2 overflow-x-auto px-1 pb-1" role="tablist" aria-label="Counter">
                {priced.map((c) => (
                  <button key={c.sym} role="tab" aria-selected={c.sym === sel.sym} onClick={() => setPick(c.sym)}
                    className={`relative flex flex-none items-center gap-2 rounded-xl border px-3 py-2 text-sm font-semibold transition ${c.sym === sel.sym ? "border-[var(--accent)] text-ink" : "border-line bg-surface-2 text-muted hover:text-ink"}`}>
                    {c.sym === sel.sym && <motion.span layoutId="counter-pill" className="absolute inset-0 rounded-[11px] bg-surface shadow" transition={{ type: "spring", stiffness: 420, damping: 34 }} />}
                    <span className="relative font-mono">{c.sym}</span>
                    <span className={`relative font-mono text-xs ${(c.ind.chg_1d ?? 0) > 0 ? "text-up" : (c.ind.chg_1d ?? 0) < 0 ? "text-down" : ""}`}>{pct(c.ind.chg_1d)}</span>
                  </button>
                ))}
              </div>
              <AnimatePresence mode="wait" initial={false}>
                <motion.div key={sel.sym} initial={{ opacity: 0, x: 16 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -16 }} transition={{ duration: 0.25, ease: EASE }}>
                  <CounterPanel c={sel} live={live.get(sel.sym)} date={ed.meta.date} />
                </motion.div>
              </AnimatePresence>
            </div>
          )}
          <Corr syms={d.corr.syms} matrix={d.corr.matrix} />
          <Provenance>
            Closes from data/nse_history.csv · indicators, estimates and signals from market_intel.py
            {d.tech_source && <> · P/E, dividend yield and 52-week range from {d.tech_source}{d.tech_stale && !d.tech_source.includes("cached") ? " (cached)" : ""}</>}
            {" "}· headline tone by the AI model when available, otherwise a finance word list
          </Provenance>
        </>
      )}
    </div>
  );
}
