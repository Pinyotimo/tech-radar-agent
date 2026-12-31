import ScrollTable from "../components/ScrollTable";
import { useState } from "react";
import { Activity, BarChart3, CalendarClock, CandlestickChart, Landmark, Sparkles } from "lucide-react";
import type { Edition } from "../lib/types";
import { compact, isNum, num, pct } from "../lib/format";
import { Card, Change, Chip, Empty, Provenance, SectionTitle } from "../components/ui";
import { Diverging, PriceVolume, Spark } from "../charts/Small";
import { SplitBar } from "../charts/Bits";
import { LiveBadge, useLive, withLive } from "../lib/live";
import PriceRange from "../charts/PriceRange";

function WatchChart({ ed }: { ed: Edition }) {
  const priced = ed.nse.filter((r) => isNum(r.price));
  const [sym, setSym] = useState(priced[0]?.sym);
  if (!priced.length || !sym) return null;
  const cur = priced.find((r) => r.sym === sym) ?? priced[0];
  return (
    <Card title="Watchlist price history" icon={<CandlestickChart />}>
      <div className="no-scrollbar -mx-1 mb-3 flex gap-1.5 overflow-x-auto px-1">
        {priced.map((r) => (
          <button key={r.sym} type="button" onClick={() => setSym(r.sym)} className={`flex-none rounded-lg px-3 py-1.5 font-mono text-[13px] font-bold ${r.sym === cur.sym ? "bg-surface-2 text-ink ring-1 ring-[var(--accent)]" : "text-muted hover:bg-surface-2"}`}>{r.sym}</button>
        ))}
      </div>
      <PriceRange key={cur.sym} sym={cur.sym} date={ed.meta.date} fallback={cur.series || []} />
    </Card>
  );
}

function Global({ ed }: { ed: Edition }) {
  const gl = ed.glob;
  const [sym, setSym] = useState(gl[0]?.sym);
  if (!gl.length) return <Empty>Global market data was unavailable for this edition.</Empty>;
  const cur = gl.find((g) => g.sym === sym) ?? gl[0];
  return (
    <div className="space-y-4">
      <Card>
        <div className="no-scrollbar -mx-1 mb-3 flex gap-1.5 overflow-x-auto px-1">
          {gl.map((g) => (
            <button key={g.sym} onClick={() => setSym(g.sym)} className={`flex flex-none flex-col items-start rounded-lg px-3 py-1.5 font-mono text-[13px] ${g.sym === cur.sym ? "bg-surface-2 ring-1 ring-[var(--accent)]" : "text-muted hover:bg-surface-2"}`}>
              <b className="text-ink">{g.sym}</b>
              <span className={(g.pct ?? 0) > 0 ? "text-up" : (g.pct ?? 0) < 0 ? "text-down" : ""}>{pct(g.pct)}</span>
            </button>
          ))}
        </div>
        <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
          <div><span className="tick">{cur.sym}</span> <span className="text-muted">{cur.name}</span></div>
          <div className="font-mono text-xl font-bold">${num(cur.price)} <Change v={cur.pct} /></div>
        </div>
        <PriceVolume ohlc={cur.ohlc || []} sym={cur.sym} />
      </Card>
      <ScrollTable>
        <table className="data">
          <thead><tr><th>Stock</th><th className="num">Last</th><th className="num">1D</th><th className="num">30D</th><th className="num">Volume</th><th>Trend</th></tr></thead>
          <tbody>
            {[...gl].sort((a, b) => (b.pct ?? 0) - (a.pct ?? 0)).map((g) => (
              <tr key={g.sym}>
                <td className="whitespace-nowrap"><span className="tick">{g.sym}</span> <span className="hidden text-muted sm:inline">{g.name}</span></td>
                <td className="num font-mono">${num(g.price)}</td>
                <td className="num"><Change v={g.pct} /></td>
                <td className="num"><Change v={g.pct30} /></td>
                <td className="num font-mono">{compact(g.ohlc?.[g.ohlc.length - 1]?.[5] ?? undefined)}</td>
                <td><Spark values={(g.ohlc || []).map((o) => o[4])} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </ScrollTable>
      <Card title="Daily market analysis" icon={<Sparkles />} right={<Chip kind="ai">AI analysis</Chip>}>
        {ed.market_take.length ? <ul className="list-disc space-y-1.5 pl-5 text-sm text-ink-2">{ed.market_take.map((t, i) => <li key={i}>{t}</li>)}</ul> : <p className="text-sm text-muted">AI commentary unavailable for this edition.</p>}
        <p className="mt-2 text-xs text-muted">Interpretation only. Where headlines do not explain a move, the cause is unknown. Not investment advice.</p>
      </Card>
      <Provenance>Yahoo Finance via yfinance · daily bars, US market, delayed</Provenance>
    </div>
  );
}

export default function Markets({ ed }: { ed: Edition }) {
  const live = useLive(ed.meta.date);
  const nse = ed.nse.map((r) => withLive(r, live.get(r.sym)));
  const market = live.applies ? Array.from(live.quotes.values()).map((q) => ({ sym: q.sym, name: q.name, price: q.price, pct: q.pct })) : ed.nse_market;
  const mk = market.filter((r) => isNum(r.pct));
  const adv = mk.filter((r) => r.pct! > 0).length;
  const dec = mk.filter((r) => r.pct! < 0).length;
  const gain = mk.filter((r) => r.pct! > 0).sort((a, b) => b.pct! - a.pct!).slice(0, 5);
  const lose = mk.filter((r) => r.pct! < 0).sort((a, b) => a.pct! - b.pct!).slice(0, 5).reverse();
  const wk = ed.weekly;
  return (
    <div className="space-y-6">
      <SectionTitle title="Markets" sub="Your NSE watchlist, breadth and movers across the exchange, plus global tech stocks." icon={<Landmark />} />
      <LiveBadge editionDate={ed.meta.date} className="-mt-2" />
      {nse.length ? (
        <ScrollTable>
          <table className="data">
            <thead><tr><th>Watchlist</th><th className="num">{live.applies ? "Last price" : "Last close"}</th><th className="num">Change</th><th className="num">Volume</th><th>History</th></tr></thead>
            <tbody>
              {nse.map((r) => (
                <tr key={r.sym}>
                  <td className="whitespace-nowrap"><span className="tick">{r.sym}</span> <span className="hidden text-muted sm:inline">{r.name}</span></td>
                  {isNum(r.price) ? (
                    <>
                      <td className="num font-mono">KES {num(r.price)} {r.fresh === false && <Chip kind="amber">stale</Chip>}</td>
                      <td className="num"><Change v={r.pct} /></td>
                      <td className="num font-mono">{compact(r.volume)}</td>
                      <td><Spark values={(r.series || []).map((s) => s[1])} /></td>
                    </>
                  ) : <td colSpan={4} className="text-muted">Not found on the NSE listing</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </ScrollTable>
      ) : <Empty>The NSE watchlist is empty for this edition.</Empty>}
      <WatchChart ed={ed} />
      {mk.length > 0 && (
        <div className="grid items-start gap-4 md:grid-cols-2">
          <Card title={`Market breadth · ${market.length} counters`} icon={<Activity />}>
            <SplitBar up={adv} flat={market.length - adv - dec} down={dec} labels={["advancing", "unchanged or no trade", "declining"]} />
          </Card>
          <Card title="Top gainers & losers, whole NSE" icon={<BarChart3 />}>
            {gain.length + lose.length ? <Diverging rows={[...gain, ...lose].map((r) => ({ label: r.sym, value: r.pct!, note: `${r.name ?? ""} · KES ${num(r.price)}` }))} /> : <Empty>No price changes reported for the last session.</Empty>}
          </Card>
        </div>
      )}
      {wk.movers && wk.movers.length > 0 && (
        <Card title="Best and worst of the week" icon={<CalendarClock />} right={<span className="text-xs text-muted">as of {wk.as_of}{wk.stale ? " (cached)" : ""}</span>}>
          <ScrollTable card={false}>
            <table className="data">
              <thead><tr><th>Counter</th><th className="num">Last</th><th className="num">1 week</th><th className="num">1 month</th></tr></thead>
              <tbody>
                {[...wk.movers.slice(0, 5), ...wk.movers.slice(-5).reverse()].map((m, i) => (
                  <tr key={`${m.sym}-${i}`}>
                    <td className="whitespace-nowrap"><span className="tick">{m.sym}</span> <span className="hidden text-muted sm:inline">{m.name}</span></td>
                    <td className="num font-mono">KES {num(m.price)}</td>
                    <td className="num"><Change v={m.week} /></td>
                    <td className="num"><Change v={m.month} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </ScrollTable>
        </Card>
      )}
      <Provenance>{live.applies ? "Prices, change and breadth: tradingview.com, 15 min delayed, read by your browser" : `${ed.meta.nse_source || "NSE end-of-day table"} · end-of-day closes`} · history and weekly movers from the edition · watchlist history stored since 10 Nov 2026</Provenance>
      <div>
        <h3 className="mb-3 flex items-center gap-2 text-lg font-bold"><CandlestickChart className="size-5 text-accent" />Global tech stocks</h3>
        <Global ed={ed} />
      </div>
    </div>
  );
}
