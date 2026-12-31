import { Link } from "react-router-dom";
import { Activity, ArrowDown, ArrowRight, ArrowUp, CalendarDays, Cpu, Flame, Landmark, Lightbulb, Newspaper, Sparkles } from "lucide-react";
import type { Edition } from "../lib/types";
import { isNum, pct, tone } from "../lib/format";
import { Card, Chip, Empty, Out } from "../components/ui";
import NewsCard from "../components/NewsCard";
import KeyDates from "../components/KeyDates";
import { DeskTable } from "./Desk";
import { useLive, withLive } from "../lib/live";

export default function Overview({ ed }: { ed: Edition }) {
  const live = useLive(ed.meta.date);
  const nse = ed.nse.map((r) => withLive(r, live.get(r.sym))).filter((r) => isNum(r.pct));
  const best = nse.length ? nse.reduce((a, b) => ((b.pct ?? 0) > (a.pct ?? 0) ? b : a)) : undefined;
  const worst = nse.length ? nse.reduce((a, b) => ((b.pct ?? 0) < (a.pct ?? 0) ? b : a)) : undefined;
  const market = live.applies ? Array.from(live.quotes.values()) : ed.nse_market;
  const mk = market.filter((r) => isNum(r.pct));
  const adv = mk.filter((r) => (r.pct ?? 0) > 0).length;
  const dec = mk.filter((r) => (r.pct ?? 0) < 0).length;
  const gavg = ed.glob.length ? ed.glob.reduce((s, r) => s + (r.pct ?? 0), 0) / ed.glob.length : undefined;
  const high = ed.news.filter((n) => n.flags?.includes("high")).length;
  // Tech events and hackathons only, the same count the home page and weekly recap show.
  const week = ed.events.filter((e) => (e.is_tech || e.is_hack) && (e.days ?? 99) <= 7);
  const tiles = [
    { l: "Best NSE watchlist", v: best ? best.sym : "n/a", s: best ? pct(best.pct) : "no close", t: tone(best?.pct), I: Landmark },
    { l: "Weakest NSE watchlist", v: worst ? worst.sym : "n/a", s: worst ? pct(worst.pct) : "no close", t: tone(worst?.pct), I: Landmark },
    { l: "NSE breadth", v: mk.length ? <span className="inline-flex items-center gap-2"><span className="inline-flex items-center gap-0.5">{adv}<ArrowUp className="size-4 text-green-400" /></span><span className="inline-flex items-center gap-0.5">{dec}<ArrowDown className="size-4 text-red-400" /></span></span> : "n/a", s: `${market.length} counters priced${live.applies ? " · live" : ""}`, t: adv > dec ? "up" : dec > adv ? "down" : "flat", I: Activity },
    { l: "Big tech avg (1D)", v: pct(gavg), s: `${ed.glob.length} stocks`, t: tone(gavg), I: Cpu },
    { l: "High-priority stories", v: String(high), s: `of ${ed.news.length} collected`, t: "flat", I: Flame },
    { l: "Events this week", v: String(week.length), s: `${week.filter((e) => e.register_now).length} to register now`, t: "flat", I: CalendarDays },
  ];
  return (
    <div className="space-y-6">
      <section className="hero-bg relative overflow-hidden rounded-3xl p-5 text-slate-200 shadow-xl sm:p-7">
        <div className="grid gap-6 lg:grid-cols-[1.3fr_1fr]">
          <div className="min-w-0">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.14em] text-blue-300">
              <Sparkles className="size-4" />Executive briefing · {ed.meta.weekday}
            </div>
            {ed.brief.length ? (
              <ol className="mt-4 list-decimal space-y-2.5 pl-5 text-[15.5px] leading-relaxed text-slate-100 marker:font-bold marker:text-blue-300 sm:text-base">
                {ed.brief.map((b, i) => <li key={i} className="pl-1">{b}</li>)}
              </ol>
            ) : (
              <p className="mt-4 text-slate-300">The AI briefing model was unavailable for this edition. The data below is complete.</p>
            )}
            <p className="mt-4 flex flex-wrap items-center gap-2 text-xs text-slate-400">
              <Chip kind="ai"><Sparkles className="size-3" />AI analysis</Chip>
              Written by {ed.meta.model || "the AI model"} from the data in this edition.{live.applies ? " Prices shown on this page are newer and may differ." : ""}
            </p>
          </div>
          <div className="grid grid-cols-2 content-start gap-2.5">
            {tiles.map(({ l, v, s, t, I }) => (
              <div key={l} className="min-w-0 rounded-xl border border-white/10 bg-white/5 p-3 backdrop-blur">
                <div className="flex items-center gap-1.5 text-xs uppercase leading-tight tracking-wide text-slate-400"><I className="size-3.5 flex-none" />{l}</div>
                <div className="tabular mt-1 truncate font-mono text-xl font-bold text-white">{v}</div>
                <div className={`text-xs ${t === "up" ? "text-green-400" : t === "down" ? "text-red-400" : "text-slate-300"}`}>{s}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      <KeyDates ed={ed} from={ed.meta.date} />

      <div>
        <div className="mb-3 flex items-center justify-between">
          <h3 className="flex items-center gap-2 text-lg font-bold"><Landmark className="size-5 text-accent" />NSE watchlist signals</h3>
          <Link to="?tab=desk" className="inline-flex items-center gap-1 text-sm font-semibold text-accent hover:underline">Open Investor Desk <ArrowRight className="size-4" /></Link>
        </div>
        {ed.desk.counters.length ? <DeskTable counters={ed.desk.counters} compact date={ed.meta.date} /> : <Empty>No watchlist prices in this edition.</Empty>}
        <p className="mt-2 text-xs text-muted">Signals and 5-day ranges are rule-based estimates, not advice.</p>
      </div>

      <div>
        <div className="mb-3 flex items-center justify-between">
          <h3 className="flex items-center gap-2 text-lg font-bold"><Newspaper className="size-5 text-accent" />Top stories</h3>
          <Link to="?tab=news" className="inline-flex items-center gap-1 text-sm font-semibold text-accent hover:underline">All {ed.news.length} stories <ArrowRight className="size-4" /></Link>
        </div>
        {ed.news.length ? (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {ed.news.slice(0, 5).map((n, i) => <NewsCard key={n.url ?? n.title} it={n} featured={i === 0} />)}
          </div>
        ) : <Empty>No stories were collected for this edition.</Empty>}
      </div>

      {ed.ops.length > 0 && (
        <Card title="Opportunities worth watching" icon={<Lightbulb />}>
          <ul className="grid gap-3 md:grid-cols-2">
            {ed.ops.map((o, i) => (
              <li key={i} className="rounded-xl bg-surface-2 p-3">
                <div className="text-xs font-bold uppercase tracking-wider text-accent">{o.kind}</div>
                <Out href={o.url} className="font-semibold text-ink">{o.title}</Out>
                <p className="mt-0.5 text-[13px] text-muted">{o.why}</p>
              </li>
            ))}
          </ul>
          <p className="mt-3 text-xs text-muted">Leads built by rules from this edition's data, not recommendations.</p>
        </Card>
      )}
    </div>
  );
}
