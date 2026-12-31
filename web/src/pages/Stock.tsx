import { useEffect } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Bell, BellRing, Gauge } from "lucide-react";
import Layout from "../components/Layout";
import { Card, Change, Empty, Kpi, Provenance } from "../components/ui";
import AlertForm, { AlertRow, NotifyPrompt, WatchStar } from "../components/AlertForm";
import PriceRange from "../charts/PriceRange";
import { useArchive, useEdition } from "../lib/data";
import { LiveBadge, PERF_KEYS, useLiveAll } from "../lib/live";
import { useAlerts } from "../lib/alerts";
import { compact, isNum, num, pct } from "../lib/format";

function AlertCard({ sym, price }: { sym: string; price?: number }) {
  const mine = useAlerts().list.filter((a) => a.sym === sym);
  return (
    <Card title="Price alert" icon={<Bell />}>
      <AlertForm sym={sym} price={price} />
      <NotifyPrompt className="mt-3" />
      {mine.length > 0 && <ul className="mt-3 divide-y divide-[var(--border)] text-sm">{mine.map((a) => <AlertRow key={a.id} a={a} />)}</ul>}
      <p className="mt-3 text-xs text-muted">Kept in this browser only. Checked every minute while the market is open and a TechWatch tab is open, on 15-minute-delayed prices, so it can be late. <Link to="/alerts" className="font-semibold text-accent">All your alerts</Link></p>
    </Card>
  );
}

export default function Stock() {
  const sym = (useParams().sym ?? "").toUpperCase();
  const live = useLiveAll();
  const { data: archive } = useArchive();
  const latest = archive?.editions[archive.editions.length - 1];
  const q = live.quotes.get(sym);
  const watch = latest?.counters.find((c) => c.sym === sym);
  const ed = useEdition(latest?.date ?? null);
  const mkt = ed.data?.nse_market?.find((x) => x.sym === sym);
  useEffect(() => { document.title = `${sym}${q?.name ? ` · ${q.name}` : ""} · TechWatch Daily`; }, [sym, q?.name]);

  const unknown = live.status !== "loading" && !ed.loading && !q && !watch && !mkt;
  return (
    <Layout>
      <Link to="/stocks" className="mb-3 inline-flex items-center gap-1.5 text-sm font-semibold text-muted hover:text-accent"><ArrowLeft className="size-4" />All NSE counters</Link>
      {unknown ? <Empty>{sym} is not listed on the NSE feed. <Link to="/stocks" className="font-semibold text-accent">Pick another counter</Link></Empty> : (
        <div className="space-y-4">
          <Card>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <div className="flex items-center gap-2"><span className="tick text-sm">{sym}</span><WatchStar sym={sym} label /></div>
                <h1 className="mt-1 font-display text-2xl font-extrabold tracking-tight">{q?.name || mkt?.name || watch?.name || sym}</h1>
                {q || !mkt ? <LiveBadge editionDate={live.latestDate} className="mt-1" />
                  : <p className="mt-1 text-xs text-muted">TradingView has no live price for {sym}, which usually means it is suspended, delisted or rarely trades. Showing the close in the {latest?.date} edition; the chart shows when it last traded.</p>}
              </div>
              <div className="text-right">
                <b className="block font-mono text-2xl">{isNum(q?.price ?? mkt?.price ?? watch?.price) ? `KES ${num(q?.price ?? mkt?.price ?? watch?.price)}` : "n/a"}</b>
                <Change v={q?.pct ?? mkt?.pct ?? watch?.chg_1d} />
              </div>
            </div>
            <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
              <Kpi label="Open" value={num(q?.open)} />
              <Kpi label="Day high" value={num(q?.high)} />
              <Kpi label="Day low" value={num(q?.low)} />
              <Kpi label="Volume" value={isNum(q?.volume ?? mkt?.volume) ? compact((q?.volume ?? mkt?.volume)!) : "n/a"} />
            </div>
            {q && (
              <div className="no-scrollbar -mx-1 mt-3 flex gap-1.5 overflow-x-auto px-1">
                {PERF_KEYS.map((k) => (
                  <span key={k} className="flex flex-none flex-col items-center rounded-lg bg-surface-2 px-2.5 py-1 font-mono text-[12px]">
                    <span className="text-muted">{k}</span>
                    <span className={(q.perf[k] ?? 0) > 0 ? "text-up" : (q.perf[k] ?? 0) < 0 ? "text-down" : ""}>{pct(q.perf[k], 1)}</span>
                  </span>
                ))}
              </div>
            )}
          </Card>
          <Card title="Price history">
            <PriceRange key={sym} sym={sym} date={live.latestDate} />
          </Card>
          <div className="grid gap-4 md:grid-cols-2">
            {q || live.quotes.size === 0 ? <AlertCard sym={sym} price={q?.price ?? mkt?.price} /> : (
              <Card title="Price alert" icon={<BellRing />}>
                <p className="text-sm text-muted">Alerts run on TradingView's live prices, and it has none for {sym}, so an alert here could never go off.</p>
              </Card>
            )}
            {watch && latest ? (
              <Card title="Signal and 5-day estimate" icon={<Gauge />}>
                <p className="text-sm text-ink-2">{watch.label ? `${watch.label} (${watch.score})` : "No signal"} · 5-day range {pct(watch.low_pct, 1)} to {pct(watch.high_pct, 1)} in the {latest.date} edition.</p>
                <Link to={`/day/${latest.date}?tab=desk&sym=${sym}`} className="mt-2 inline-block text-sm font-semibold text-accent">Full analysis on the Investor Desk</Link>
                <p className="mt-2 text-xs text-muted">Rule-based estimates, not advice.</p>
              </Card>
            ) : (
              <Card title="Signals" icon={<Gauge />}>
                <p className="text-sm text-muted">Signals and 5-day estimates are worked out for the site's default watchlist only.</p>
              </Card>
            )}
          </div>
          <Provenance>Live price, day range and period changes: tradingview.com, 15 min delayed · daily closes: stockanalysis.com · not investment advice</Provenance>
        </div>
      )}
    </Layout>
  );
}
