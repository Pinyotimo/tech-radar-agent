import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowDownUp, Bell, BellRing, Search } from "lucide-react";
import Layout, { Loading } from "../components/Layout";
import { Change, Empty, Provenance, SectionTitle } from "../components/ui";
import { useArchive, useEdition } from "../lib/data";
import { LiveBadge, useLiveAll } from "../lib/live";
import { useAlerts } from "../lib/alerts";
import { useWatchlist } from "../lib/watchlist";
import AlertForm, { WatchStar } from "../components/AlertForm";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { compact, isNum, num } from "../lib/format";
import { Landmark } from "lucide-react";

type Row = { sym: string; name?: string; price?: number; pct?: number; m1?: number; volume?: number; noLive?: boolean };
/** Old tickers that TradingView lists under a new one, so the same company isn't shown twice. */
export const RENAMED: Record<string, string> = { HFCK: "HFCB" };
const SORTS = [["chg", "Biggest movers"], ["name", "A to Z"], ["vol", "Most traded"]] as const;
const FILTERS = [["all", "All"], ["mine", "Watchlist"], ["up", "Gainers"], ["down", "Losers"]] as const;

/** Every NSE counter: live from TradingView when it answers, else the newest edition's table. */
export default function Stocks() {
  const { data: archive, loading } = useArchive();
  const latest = archive?.editions[archive.editions.length - 1];
  const ed = useEdition(latest?.date ?? null);
  const live = useLiveAll();
  const { list: alerts } = useAlerts();
  const { syms: mine, custom, reset } = useWatchlist();
  const [q, setQ] = useState("");
  const [sort, setSort] = useState<(typeof SORTS)[number][0]>("chg");
  const [filter, setFilter] = useState<(typeof FILTERS)[number][0]>("all");
  useEffect(() => { document.title = "NSE counters · TechWatch Daily"; }, []);

  const watch = useMemo(() => new Set(mine), [mine]);
  const rows: Row[] = useMemo(() => {
    // Every counter in the newest edition's NSE table, with TradingView's live quote on top where it has one.
    // TradingView leaves out some counters (suspended, preference shares, no recent trades), so those keep the edition's close.
    const out = new Map<string, Row>();
    for (const x of ed.data?.nse_market ?? []) {
      if (live.quotes.has(RENAMED[x.sym] ?? "")) continue;
      out.set(x.sym, { sym: x.sym, name: x.name, price: x.price, pct: x.pct, volume: x.volume, noLive: live.quotes.size > 0 });
    }
    for (const x of live.quotes.values()) out.set(x.sym, { sym: x.sym, name: x.name, price: x.price, pct: x.pct, m1: x.perf["1M"], volume: x.volume });
    return Array.from(out.values());
  }, [live.quotes, ed.data]);

  const shown = useMemo(() => {
    const t = q.trim().toLowerCase();
    const keep: Record<string, (r: Row) => boolean> = {
      all: () => true,
      mine: (r) => watch.has(r.sym),
      up: (r) => !r.noLive && (r.pct ?? 0) > 0,
      down: (r) => !r.noLive && (r.pct ?? 0) < 0,
    };
    const f = rows.filter((r) => keep[filter](r) && (!t || r.sym.toLowerCase().includes(t) || (r.name ?? "").toLowerCase().includes(t)));
    const by: Record<string, (a: Row, b: Row) => number> = {
      chg: (a, b) => Math.abs(b.pct ?? 0) - Math.abs(a.pct ?? 0),
      name: (a, b) => (a.name ?? a.sym).localeCompare(b.name ?? b.sym),
      vol: (a, b) => (b.volume ?? 0) - (a.volume ?? 0),
    };
    // Gainers and losers are ranked purely by the move; the full list starts with the watchlist.
    const first = (r: Row) => (filter === "up" || filter === "down" ? 0 : Number(watch.has(r.sym)));
    return [...f].sort((a, b) => first(b) - first(a) || (sort === "name" ? 0 : Number(!!a.noLive) - Number(!!b.noLive)) || by[sort](a, b));
  }, [rows, q, sort, filter, watch]);

  if (loading) return <Layout><Loading what="counters" /></Layout>;
  return (
    <Layout>
      <SectionTitle title="NSE counters" sub="Every counter on the Nairobi Securities Exchange. Open one for its live price, 5-year chart and price alerts." icon={<Landmark />} />
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <LiveBadge editionDate={live.latestDate} />
        <span className="text-xs text-muted">{rows.length} counters{rows.some((r) => r.noLive) ? ` · ${rows.filter((r) => !r.noLive).length} with live prices` : ""} · your watchlist first</span>
      </div>
      <div className="mb-4 flex flex-col gap-2 sm:flex-row">
        <label className="card flex flex-1 items-center gap-2 px-3 py-2">
          <Search className="size-4 text-muted" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search a ticker or company, e.g. SCOM or Safaricom" aria-label="Search NSE counters" className="w-full bg-transparent text-base outline-none sm:text-sm" />
        </label>
        <label className="card flex items-center gap-2 px-3 py-2 text-sm">
          <ArrowDownUp className="size-4 text-muted" />
          <select value={sort} onChange={(e) => setSort(e.target.value as typeof sort)} aria-label="Sort counters" className="bg-transparent outline-none">
            {SORTS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
          </select>
        </label>
      </div>

      <div role="group" aria-label="Show" className="mb-3 flex flex-wrap gap-1.5">
        {FILTERS.map(([k, label]) => (
          <button key={k} type="button" aria-pressed={filter === k} onClick={() => setFilter(k)}
            className={`min-h-9 rounded-lg border px-3 text-sm font-semibold ${filter === k ? "border-[var(--accent)] bg-surface text-accent" : "border-line text-muted hover:bg-surface-2"}`}>{label}</button>
        ))}
      </div>
      <div className="mb-4 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted">
        <span>Star a counter to put it on your watchlist; the bell sets an alert.</span>
        <Link to="/alerts" className="inline-flex items-center gap-1 font-semibold text-accent"><BellRing className="size-3.5" />Your alerts · {alerts.filter((a) => !a.fired).length} waiting</Link>
        {custom && <button type="button" onClick={reset} className="font-semibold text-accent">Reset watchlist to default</button>}
      </div>

      {shown.length ? (
        <div className="grid gap-1 sm:grid-cols-2 sm:gap-2 lg:grid-cols-3">
          {shown.map((r) => (
            <div key={r.sym} className="card flex min-w-0 items-center gap-1 py-0.5 pl-1 pr-1 sm:py-1.5 sm:pl-1.5">
            <Link to={`/stock/${r.sym}`} className="flex min-w-0 flex-1 items-center justify-between gap-3 rounded-lg px-1.5 py-1 hover:bg-surface-2 sm:py-1.5">
              <span className="min-w-0">
                <span className="flex items-center gap-1.5"><span className="tick">{r.sym}</span></span>
                <span className="block truncate text-xs text-muted">{r.name}</span>
              </span>
              <span className="flex-none text-right">
                <b className="block font-mono text-sm">{isNum(r.price) ? `KES ${num(r.price)}` : "n/a"}</b>
                <span className="flex items-center justify-end gap-1.5 text-xs text-muted">{r.noLive ? <span title="TradingView has no live price for this counter">{latest ? `close ${Number(latest.date.slice(8))} ${new Date(`${latest.date}T12:00:00Z`).toLocaleString("en-GB", { month: "short" })}` : "edition close"}</span> : <>{isNum(r.volume) && <span className="hidden sm:inline">{compact(r.volume)}</span>}<Change v={r.pct} /></>}</span>
              </span>
            </Link>
            <span className="flex flex-none sm:flex-col">
              <WatchStar sym={r.sym} />
              {!r.noLive && (
                <Popover>
                  <PopoverTrigger aria-label={`Set an alert for ${r.sym}`} className={`rounded-lg p-1.5 hover:bg-surface-2 ${alerts.some((a) => a.sym === r.sym && !a.fired) ? "text-accent" : "text-muted"}`}><Bell className="size-4" /></PopoverTrigger>
                  <PopoverContent className="p-3"><AlertForm sym={r.sym} price={r.price} /></PopoverContent>
                </Popover>
              )}
            </span>
            </div>
          ))}
        </div>
      ) : <Empty>{q ? <>No counter matches “{q}”.</> : filter === "mine" ? "Your watchlist is empty. Star a counter to add it." : "No counter to show here right now."}</Empty>}
      <Provenance>{live.quotes.size ? "Live prices: tradingview.com, 15 min delayed, read by your browser; counters it doesn't list show the newest edition's close" : "Prices from the newest edition"} · not investment advice</Provenance>
    </Layout>
  );
}
