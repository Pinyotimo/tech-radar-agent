import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowDownUp, BellRing, Search, Star, Trash2 } from "lucide-react";
import Layout, { Loading } from "../components/Layout";
import { Card, Change, Empty, Provenance, SectionTitle } from "../components/ui";
import { useArchive, useEdition } from "../lib/data";
import { LiveBadge, useLiveAll } from "../lib/live";
import { useAlerts } from "../lib/alerts";
import { compact, isNum, num } from "../lib/format";
import { Landmark } from "lucide-react";

type Row = { sym: string; name?: string; price?: number; pct?: number; m1?: number; volume?: number; noLive?: boolean };
/** Old tickers that TradingView lists under a new one, so the same company isn't shown twice. */
export const RENAMED: Record<string, string> = { HFCK: "HFCB" };
const SORTS = [["chg", "Biggest movers"], ["up", "Top gainers"], ["down", "Top losers"], ["name", "A to Z"], ["vol", "Most traded"]] as const;

/** Every NSE counter: live from TradingView when it answers, else the newest edition's table. */
export default function Stocks() {
  const { data: archive, loading } = useArchive();
  const latest = archive?.editions[archive.editions.length - 1];
  const ed = useEdition(latest?.date ?? null);
  const live = useLiveAll();
  const { list: alerts, remove } = useAlerts();
  const [q, setQ] = useState("");
  const [sort, setSort] = useState<(typeof SORTS)[number][0]>("chg");
  useEffect(() => { document.title = "NSE counters · TechWatch Daily"; }, []);

  const watch = useMemo(() => new Set((latest?.counters ?? []).map((c) => c.sym)), [latest]);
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
    const f = rows.filter((r) => !t || r.sym.toLowerCase().includes(t) || (r.name ?? "").toLowerCase().includes(t));
    const by: Record<string, (a: Row, b: Row) => number> = {
      chg: (a, b) => Math.abs(b.pct ?? 0) - Math.abs(a.pct ?? 0),
      up: (a, b) => (b.pct ?? -1e9) - (a.pct ?? -1e9),
      down: (a, b) => (a.pct ?? 1e9) - (b.pct ?? 1e9),
      name: (a, b) => (a.name ?? a.sym).localeCompare(b.name ?? b.sym),
      vol: (a, b) => (b.volume ?? 0) - (a.volume ?? 0),
    };
    return [...f].sort((a, b) => Number(watch.has(b.sym)) - Number(watch.has(a.sym)) || (sort === "name" ? 0 : Number(!!a.noLive) - Number(!!b.noLive)) || by[sort](a, b));
  }, [rows, q, sort, watch]);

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

      {alerts.length > 0 && (
        <Card title={`Your price alerts · ${alerts.filter((a) => !a.fired).length} waiting`} icon={<BellRing />} className="mb-4">
          <ul className="divide-y divide-[var(--border)] text-sm">
            {alerts.map((a) => (
              <li key={a.id} className="flex items-center justify-between gap-2 py-2">
                <Link to={`/stock/${a.sym}`} className="min-w-0"><span className="tick">{a.sym}</span> {a.dir} KES {num(a.price)}
                  {a.fired && <span className="ml-2 text-xs text-up">hit at KES {a.fired}</span>}</Link>
                <button type="button" onClick={() => remove(a.id)} aria-label={`Delete ${a.sym} alert`} className="rounded-md p-1.5 text-muted hover:bg-surface-2"><Trash2 className="size-4" /></button>
              </li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-muted">Alerts live in this browser only and are checked while a TechWatch tab is open.</p>
        </Card>
      )}

      {shown.length ? (
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {shown.map((r) => (
            <Link key={r.sym} to={`/stock/${r.sym}`} className="card flex min-w-0 items-center justify-between gap-3 p-3 transition hover:-translate-y-0.5">
              <span className="min-w-0">
                <span className="flex items-center gap-1.5"><span className="tick">{r.sym}</span>{watch.has(r.sym) && <Star className="size-3.5 fill-current text-accent" aria-label="In your watchlist" />}</span>
                <span className="block truncate text-xs text-muted">{r.name}</span>
              </span>
              <span className="flex-none text-right">
                <b className="block font-mono text-sm">{isNum(r.price) ? `KES ${num(r.price)}` : "n/a"}</b>
                <span className="flex items-center justify-end gap-1.5 text-[11px] text-muted">{r.noLive ? <span title="TradingView has no live price for this counter">{latest ? `close in ${latest.date.slice(8)} ${new Date(`${latest.date}T12:00:00Z`).toLocaleString("en-GB", { month: "short" })} edition` : "edition close"}</span> : <>{isNum(r.volume) && <span>{compact(r.volume)}</span>}<Change v={r.pct} /></>}</span>
              </span>
            </Link>
          ))}
        </div>
      ) : <Empty>No counter matches “{q}”.</Empty>}
      <Provenance>{live.quotes.size ? "Live prices: tradingview.com, 15 min delayed, read by your browser; counters it doesn't list show the newest edition's close" : "Prices from the newest edition"} · not investment advice</Provenance>
    </Layout>
  );
}
