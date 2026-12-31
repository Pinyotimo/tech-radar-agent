import { Suspense, lazy, useEffect, useMemo, useState } from "react";
import { LiveBadge, useLive } from "../lib/live";
import { useWatchlist } from "../lib/watchlist";
import { saveForOffline } from "../lib/pwa";
import { Link, useLocation } from "react-router-dom";
import { Activity, CalendarRange, CandlestickChart, Archive as ArchiveIcon, ArrowDown, ArrowRight, ArrowUpRight, CalendarDays, Compass, Gauge, Globe, Landmark, Newspaper, Search, Sparkles } from "lucide-react";
import { SECTIONS, sectionUrl } from "../lib/sections";
import { useArchive, useEdition } from "../lib/data";
import KeyDates from "../components/KeyDates";
import { fmtDay, fmtLong, isNum, pct, safeUrl } from "../lib/format";
import Layout, { Loading } from "../components/Layout";
import { Card, Change, Chip, Empty, SignalChip } from "../components/ui";
import { Skeleton } from "@/components/ui/skeleton";

// Recharts loads only when a chart has enough editions to draw, so the home page stays light.
const HistoryLineChart = lazy(() => import("../charts/Small").then((m) => ({ default: m.HistoryLine })));
type HLProps = { points: { d: string; v: number | null | undefined }[]; label: string; domain?: [number, number]; height?: number; signed?: boolean };
function HistoryLine(p: HLProps) {
  const n = p.points.filter((x) => typeof x.v === "number").length;
  if (n < 2) return <p className="py-6 text-center text-sm text-muted">The chart fills in as daily editions build up ({n} so far).</p>;
  return <Suspense fallback={<Skeleton style={{ height: p.height ?? 170 }} className="w-full" />}><HistoryLineChart {...p} /></Suspense>;
}
import { motion } from "motion/react";
import { Button } from "@/components/ui/button";
import { CountUp, EASE, Reveal, Stagger, StaggerItem } from "../components/motion";
import { HeroOrbs, RadarHero, TickerTape } from "../components/graphics";

export default function Home() {
  const { data, error, loading } = useArchive();
  const [q, setQ] = useState("");
  const loc = useLocation();
  const wantArchive = (loc.state as { archive?: boolean } | null)?.archive;
  useEffect(() => {
    document.title = "TechWatch Daily · Tech, Nairobi & NSE briefing";
  }, []);
  useEffect(() => {
    if (wantArchive && data) document.getElementById("archive")?.scrollIntoView({ behavior: "smooth" });
  }, [wantArchive, data, loc.key]);
  const eds = data?.editions ?? [];
  const newest = eds[eds.length - 1]?.date;
  useEffect(() => saveForOffline(newest), [newest]);
  const live = useLive(eds[eds.length - 1]?.date);
  const stored = eds[eds.length - 1];
  // Newest edition with live prices and 1D change laid over it (estimates stay as published).
  const latest = useMemo(() => stored && live.applies
    ? { ...stored, counters: stored.counters.map((c) => { const q = live.get(c.sym); return q ? { ...c, price: q.price, chg_1d: q.pct ?? c.chg_1d } : c; }) }
    : stored, [stored, live.applies, live.get]);
  const watch = useWatchlist();
  const edition = useEdition(newest ?? null);
  const today = new Date(Date.now() + 3 * 3600_000).toISOString().slice(0, 10); // Nairobi
  // The visitor's own list: signals exist only for the edition's counters, the rest show the live price.
  const mine = watch.syms.map((sym) => {
    const c = latest?.counters.find((x) => x.sym === sym);
    const q = live.quotes.get(sym);
    return { sym, price: c?.price ?? q?.price, chg: c ? c.chg_1d : q?.pct, c };
  });
  const months = useMemo(() => {
    const out = new Map<string, typeof eds>();
    const t = q.trim().toLowerCase();
    [...eds].reverse().forEach((e) => {
      const hay = [e.date, e.weekday, ...e.headlines.map((h) => h.title), ...e.counters.map((c) => c.sym)].join(" ").toLowerCase();
      if (t && !hay.includes(t)) return;
      const k = fmtDay(e.date, { month: "long", year: "numeric" });
      out.set(k, [...(out.get(k) ?? []), e]);
    });
    return out;
  }, [eds, q]);
  const syms = useMemo(() => Array.from(new Set(eds.flatMap((e) => e.counters.map((c) => c.sym)))), [eds]);

  if (loading) return <Layout><Loading what="archive" /></Layout>;
  if (error || !latest)
    return (
      <Layout>
        <Card className="mt-6">
          <h2 className="text-xl font-bold">The first daily edition is on its way.</h2>
          <p className="mt-2 text-sm text-muted">Editions are added by the scheduled TechWatch runs (06:07, 10:23 and 21:17 Nairobi time).</p>
        </Card>
      </Layout>
    );

  const dayUrl = `/day/${latest.date}`;
  const up = latest.counters.filter((c) => (c.chg_1d ?? 0) > 0).length;
  const stat = (id: string): string | undefined =>
    ({
      desk: latest.counters.length ? `${latest.counters.length} counters, ${up} up today` : undefined,
      news: latest.stories ? `${latest.stories} stories ranked` : undefined,
      events: latest.events_week ? `${latest.events_week} event${latest.events_week === 1 ? "" : "s"} this week` : undefined,
    })[id];
  const tiles = [
    { l: "Market mood", n: latest.mood?.index, suf: "/100", s: latest.mood?.label ?? "no reading", I: Gauge },
    { l: "Stories", n: latest.stories, suf: "", s: "collected and ranked", I: Newspaper },
    { l: "Events this week", n: latest.events_week, suf: "", s: "Nairobi tech events", I: CalendarDays },
    { l: "Editions", n: eds.length, suf: "", s: `since ${fmtDay(eds[0].date, { day: "numeric", month: "short", year: "numeric" })}`, I: ArchiveIcon },
  ];
  return (
    <Layout updated={new Date(latest.generated).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Africa/Nairobi" }) + " EAT"}>
      <motion.section initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, ease: EASE }}
        className="hero-bg relative overflow-hidden rounded-3xl p-5 text-slate-200 shadow-xl sm:p-7">
        <HeroOrbs />
        <div className="relative grid gap-6 lg:grid-cols-[1.3fr_1fr]">
          <div className="min-w-0">
            <div className="float-right -mr-1 -mt-1 ml-3 w-[38%] max-w-[150px] sm:hidden" aria-hidden>
              <RadarHero labels={false} blips={latest.counters.map((c) => ({ sym: c.sym, score: c.score, chg: c.chg_1d }))} />
            </div>
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.14em] text-blue-300"><Sparkles className="size-4" />Latest edition · {fmtLong(latest.date)}</div>
            {latest.brief.length ? (
              <Stagger as="ol" className="mt-4 list-decimal space-y-2.5 pl-5 text-[15.5px] leading-relaxed text-slate-100 marker:font-bold marker:text-blue-300 sm:text-base">
                {latest.brief.map((b, i) => <StaggerItem as="li" key={i} className="pl-1">{b}</StaggerItem>)}
              </Stagger>
            ) : <p className="mt-4 text-slate-300">The AI briefing was unavailable for this edition. Open it for the data.</p>}
            <div className="clear-both mt-5 flex flex-wrap items-center gap-3">
              <Button asChild variant="hero" size="lg" className="group">
                <Link to={dayUrl}>Open today's digest <ArrowRight className="transition-transform group-hover:translate-x-1" /></Link>
              </Button>
              <span className="flex items-center gap-2 text-xs text-slate-400"><Chip kind="ai">AI analysis</Chip>by {latest.model || "the AI model"} · written {new Date(latest.generated).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "Africa/Nairobi" })} EAT{live.applies ? ". Prices shown on this page are newer and may differ" : ""}</span>
            </div>
          </div>
          <div className="min-w-0 md:grid md:grid-cols-[minmax(0,220px)_1fr] md:items-center md:gap-5 lg:block">
            <div className="mx-auto mb-3 hidden w-full max-w-[260px] sm:block md:mb-0 lg:mb-3">
              <RadarHero blips={latest.counters.map((c) => ({ sym: c.sym, score: c.score, chg: c.chg_1d }))} />
            </div>
            <Stagger className="grid grid-cols-2 content-start gap-2.5">
              {tiles.map(({ l, n, suf, s, I }) => (
                <StaggerItem key={l} lift className="rounded-xl border border-white/10 bg-white/5 p-3 backdrop-blur-sm">
                  <div className="flex items-center gap-1.5 text-xs uppercase leading-tight tracking-wide text-slate-400"><I className="size-3.5 flex-none text-blue-300" />{l}</div>
                  <div className="mt-1 truncate font-mono text-xl font-bold text-white">{isNum(n) ? <CountUp value={n} suffix={suf} /> : "n/a"}</div>
                  <div className="text-xs text-slate-300">{s}</div>
                </StaggerItem>
              ))}
            </Stagger>
          </div>
        </div>
      </motion.section>

      <Reveal className="mt-5">
        <TickerTape items={latest.counters.map((c) => ({ sym: c.sym, price: c.price, chg: c.chg_1d }))} href={(sym) => `${dayUrl}?tab=desk&sym=${sym}`} />
      </Reveal>

      <div className="mb-3 mt-6 flex flex-wrap items-end justify-between gap-x-3 gap-y-1">
        <h2 className="flex items-center gap-2 text-xl font-bold"><Landmark className="size-5 text-accent" />Your watchlist today</h2>
        <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <LiveBadge editionDate={latest.date} />
          <Link to="/stocks" className="text-xs font-semibold text-accent">All NSE counters →</Link>
        </span>
      </div>
      {mine.length ? (
        <Stagger className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {mine.map(({ sym, price, chg, c }) => (
            <StaggerItem key={sym} lift>
            <Link to={c ? `${dayUrl}?tab=desk&sym=${sym}` : `/stock/${sym}`} className="card flex h-full min-w-0 flex-col gap-1.5 p-3.5">
              <div className="flex items-center justify-between gap-1"><span className="tick">{sym}</span><Change v={chg} /></div>
              <b className="tabular font-mono text-lg">{isNum(price) ? <CountUp value={price} decimals={2} prefix="KES " /> : "n/a"}</b>
              {c && <div><SignalChip score={c.score} label={c.label} /></div>}
              <span className="font-mono text-xs text-muted">{c && isNum(c.low_pct) ? `5d ${pct(c.low_pct, 1)} to ${pct(c.high_pct, 1)}` : "no estimate"}</span>
            </Link>
            </StaggerItem>
          ))}
        </Stagger>
      ) : <Empty>Your watchlist is empty. <Link to="/stocks" className="font-semibold text-accent">Star some counters</Link></Empty>}
      <p className="mt-2 text-xs text-muted">Choose your counters with the star on the <Link to="/stocks" className="font-semibold text-accent">NSE counters page</Link>. Signals and 5-day ranges are rule-based estimates, not advice, and cover the site's default list only.</p>

      {edition.data && <KeyDates ed={edition.data} from={today} className="mt-8" />}

      <section aria-labelledby="explore" className="mt-8">
        <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
          <h2 id="explore" className="flex items-center gap-2 text-xl font-bold"><Compass className="size-5 text-accent" />Explore today's edition</h2>
          <span className="text-xs text-muted">{fmtLong(latest.date)}</span>
        </div>
        <Stagger className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {SECTIONS.filter((s) => s.id !== "overview").map(({ id, label, blurb, I }) => (
            <StaggerItem key={id} lift>
              <Link to={sectionUrl(latest.date, id)} className="card group flex h-full min-w-0 flex-col gap-2 p-3.5 sm:p-4">
                <span className="flex items-center justify-between">
                  <span className="grid size-9 place-items-center rounded-xl bg-surface-2 text-accent transition-colors group-hover:bg-[var(--accent)] group-hover:text-white"><I className="size-[18px]" /></span>
                  <ArrowUpRight className="size-4 text-muted transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-accent" />
                </span>
                <b className="text-[15px] leading-tight">{label}</b>
                <span className="line-clamp-2 text-xs leading-snug text-muted">{stat(id) ?? blurb}</span>
              </Link>
            </StaggerItem>
          ))}
          <StaggerItem lift>
            <button type="button" onClick={() => document.getElementById("archive")?.scrollIntoView({ behavior: "smooth" })}
              className="card group flex h-full w-full min-w-0 flex-col gap-2 p-3.5 text-left sm:p-4">
              <span className="flex items-center justify-between">
                <span className="grid size-9 place-items-center rounded-xl bg-surface-2 text-accent transition-colors group-hover:bg-[var(--accent)] group-hover:text-white"><ArchiveIcon className="size-[18px]" /></span>
                <ArrowDown className="size-4 text-muted transition-transform group-hover:translate-y-0.5 group-hover:text-accent" />
              </span>
              <b className="text-[15px] leading-tight">Archive</b>
              <span className="line-clamp-2 text-xs leading-snug text-muted">{eds.length} edition{eds.length === 1 ? "" : "s"}, searchable</span>
            </button>
          </StaggerItem>
        </Stagger>
        <div className="mt-3 grid gap-3 sm:grid-cols-3">
          <Link to="/week" className="card group flex items-center gap-3 p-3.5">
            <span className="grid size-9 flex-none place-items-center rounded-xl bg-surface-2 text-accent group-hover:bg-[var(--accent)] group-hover:text-white"><CalendarRange className="size-[18px]" /></span>
            <span className="min-w-0"><b className="block text-[15px]">This week's recap</b><span className="text-xs text-muted">Top stories, watchlist moves and next week's tech events</span></span>
            <ArrowUpRight className="ml-auto size-4 flex-none text-muted group-hover:text-accent" />
          </Link>
          <Link to="/economy" className="card group flex items-center gap-3 p-3.5">
            <span className="grid size-9 flex-none place-items-center rounded-xl bg-surface-2 text-accent group-hover:bg-[var(--accent)] group-hover:text-white"><Globe className="size-[18px]" /></span>
            <span className="min-w-0"><b className="block text-[15px]">Inflation and currencies</b><span className="text-xs text-muted">The shilling against African and major currencies</span></span>
            <ArrowUpRight className="ml-auto size-4 flex-none text-muted group-hover:text-accent" />
          </Link>
          <Link to="/stocks" className="card group flex items-center gap-3 p-3.5">
            <span className="grid size-9 flex-none place-items-center rounded-xl bg-surface-2 text-accent group-hover:bg-[var(--accent)] group-hover:text-white"><CandlestickChart className="size-[18px]" /></span>
            <span className="min-w-0"><b className="block text-[15px]">All NSE counters</b><span className="text-xs text-muted">Live prices, 5-year charts and price alerts</span></span>
            <ArrowUpRight className="ml-auto size-4 flex-none text-muted group-hover:text-accent" />
          </Link>
        </div>
      </section>

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Card title="Top stories" icon={<Newspaper />}>
          {latest.headlines.length ? (
            <ul className="divide-y divide-[var(--border)]">
              {latest.headlines.map((h, i) => (
                <li key={i} className="py-2.5 text-sm"><a href={safeUrl(h.url)} target="_blank" rel="noopener noreferrer" className="font-semibold hover:underline">{h.title}</a><span className="text-muted"> · {h.source}</span></li>
              ))}
            </ul>
          ) : <Empty>No headlines collected.</Empty>}
        </Card>
        <Card title="Market mood by edition" icon={<Gauge />}>
          <HistoryLine points={eds.map((e) => ({ d: e.date, v: e.mood?.index }))} label="Market mood" domain={[0, 100]} />
          <p className="mt-1 text-xs text-muted">0 to 100 from NSE breadth (60%) and market-headline tone (40%).</p>
        </Card>
      </div>

      {syms.length > 0 && (
        <Card title="Signal score history" icon={<Activity />} className="mt-4">
          <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
            {syms.map((s) => (
              <div key={s}>
                <div className="mb-1 text-[12.5px] font-semibold text-muted"><span className="tick">{s}</span> signal score</div>
                <HistoryLine points={eds.map((e) => ({ d: e.date, v: e.counters.find((c) => c.sym === s)?.score }))} label={`${s} score`} domain={[-100, 100]} height={130} signed />
              </div>
            ))}
          </div>
          <p className="mt-2 text-xs text-muted">Score from -100 to +100 per edition: trend, momentum, RSI, news tone and the 5-day estimate. A history of estimates, not a record of good calls.</p>
        </Card>
      )}

      <div id="archive" className="mt-10 flex flex-wrap items-center justify-between gap-3">
        <h2 className="flex items-center gap-2 text-xl font-bold"><ArchiveIcon className="size-5 text-accent" />Archive</h2>
        <label className="flex w-full items-center gap-2 rounded-xl border border-line bg-surface px-3 py-2 sm:w-80">
          <Search className="size-4 text-muted" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search headlines, dates or counters" className="w-full bg-transparent text-base outline-none sm:text-sm" aria-label="Search editions" />
        </label>
      </div>
      {months.size === 0 && <p className="mt-4 text-sm text-muted">No edition matches that search.</p>}
      {Array.from(months.entries()).map(([m, list]) => (
        <section key={m}>
          <h3 className="mb-2.5 mt-6 text-xs font-bold uppercase tracking-[0.1em] text-muted">{m}</h3>
          <Stagger className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {list.map((e) => (
              <StaggerItem key={e.date} lift>
              <Link to={`/day/${e.date}`} className="card flex h-full min-w-0 gap-3.5 p-3.5">
                <div className="hero-bg grid h-14 w-14 flex-none place-content-center rounded-xl text-center text-white">
                  <b className="font-display text-xl leading-none">{fmtDay(e.date, { day: "numeric" })}</b>
                  <span className="text-xs uppercase tracking-wider text-blue-300">{fmtDay(e.date, { weekday: "short" })}</span>
                </div>
                <div className="min-w-0">
                  <h4 className="line-clamp-2 text-[15px] font-bold leading-snug">{e.headlines[0]?.title ?? "No headlines collected"}</h4>
                  <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-muted">
                    <span>{e.stories} stories</span>
                    {e.mood && <Chip kind={e.mood.index >= 60 ? "up" : e.mood.index <= 40 ? "down" : ""}>mood {e.mood.index} · {e.mood.label}</Chip>}
                  </div>
                </div>
              </Link>
              </StaggerItem>
            ))}
          </Stagger>
        </section>
      ))}
    </Layout>
  );
}
