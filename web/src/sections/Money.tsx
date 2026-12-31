import ScrollTable from "../components/ScrollTable";
import FundTools from "../components/FundTools";
import Dividends from "../components/Dividends";
import { CalendarRange, PiggyBank } from "lucide-react";
import type { Edition, Fund } from "../lib/types";
import { isNum } from "../lib/format";
import { Card, Empty, Provenance, SectionTitle } from "../components/ui";
import { MultiLine, YieldBars } from "../charts/Small";

const fundName = (f: Fund) => f.watch_name || f.name || f.key || "Fund";

export default function Money({ ed }: { ed: Edition }) {
  const m = ed.mmf || {};
  const watch = (m.watch || []).filter((w) => isNum(w.yield));
  const hist = Object.entries(m.history || {}).map(([k, pts]) => ({
    name: (m.watch || []).find((w) => w.key === k)?.watch_name || k,
    points: pts.filter((p) => isNum(p.yield)).map((p) => ({ d: p.date, v: p.yield as number })),
  })).filter((s) => s.points.length);
  const ca = ed.corporate_actions;
  return (
    <div className="space-y-6">
      <SectionTitle title="Money markets & dividends" sub="Published yields for the funds you watch, and NSE dividends." icon={<PiggyBank />} />
      {watch.length ? (
        <>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {watch.map((w) => (
              <div key={fundName(w)} className="card p-4">
                <div className="flex items-start justify-between gap-2"><b className="font-display leading-tight">{fundName(w)}</b><span className="text-xs text-muted">{w.kind}</span></div>
                <div className="mt-1 font-mono text-2xl font-extrabold">{w.yield!.toFixed(2)}%</div>
                <div className="mt-1 flex flex-wrap gap-x-3 text-xs text-muted">
                  {isNum(w.net) && <span>Net <b className="font-mono text-ink-2">{w.net.toFixed(2)}%</b></span>}
                  {isNum(m.market_avg) && <span className={w.yield! >= m.market_avg ? "text-up" : "text-down"}>{(w.yield! - m.market_avg) >= 0 ? "+" : ""}{(w.yield! - m.market_avg).toFixed(2)} vs avg</span>}
                  {w.fee !== undefined && <span>Fee {String(w.fee)}</span>}
                  {w.min !== undefined && <span>Min {String(w.min)}</span>}
                  {w.aum && <span>Size {String(w.aum)}</span>}
                  {w.lock && <span>Lock-in {w.lock}</span>}
                  {w.risk && <span>Risk {w.risk}</span>}
                  {isNum(w.change30) && <span>30 days <b className={`font-mono ${w.change30 > 0 ? "text-up" : w.change30 < 0 ? "text-down" : "text-ink-2"}`}>{w.change30 > 0 ? "+" : ""}{w.change30.toFixed(2)}</b></span>}
                </div>
                <div className="mt-1 text-xs text-muted">
                  {w.manager}
                </div>
              </div>
            ))}
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <Card title="Yield comparison" icon={<PiggyBank />}>
              <YieldBars rows={watch.map((w) => ({ label: fundName(w), value: w.yield! }))} avg={isNum(m.market_avg) ? m.market_avg : undefined} />
            </Card>
            <Card title="Yield history, daily readings" icon={<PiggyBank />}>
              <MultiLine series={hist} />
            </Card>
          </div>
          <Provenance>Each manager's own published figure as republished by Serrari · as at {m.as_of || "n/a"} · missing yields are never estimated</Provenance>
        </>
      ) : <Empty>MMF yields were unavailable for this edition.</Empty>}
      <FundTools mmf={m} />
      <Card title="Dividend & book closure calendar" icon={<CalendarRange />}>
        {ca.upcoming.length ? (
          <ScrollTable card={false}>
            <table className="data">
              <thead><tr><th>Company</th><th>Type</th><th className="num">DPS</th><th>Book closure</th><th>Payment</th></tr></thead>
              <tbody>
                {ca.upcoming.map((r, i) => (
                  <tr key={i}>
                    <td><span className="tick">{r.ticker || "—"}</span> <span className="text-muted">{r.company}</span></td>
                    <td>{r.type}</td><td className="num font-mono">{r.dps ?? "—"}</td>
                    <td className="whitespace-nowrap">{r.closure}{isNum(r.days) ? <span className="text-muted"> · in {r.days}d</span> : null}</td>
                    <td className="whitespace-nowrap">{r.payment_text || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </ScrollTable>
        ) : <Empty>No upcoming book closures were found in the collected calendars.</Empty>}
        {ca.recent.length > 0 && (
          <p className="mt-3 text-xs text-muted">Recently closed: {ca.recent.map((r) => `${r.ticker || r.company} (${r.closure})`).join(" · ")}</p>
        )}
        <p className="mt-2 text-xs text-muted">Official corporate actions only. Dates are never inferred.</p>
      </Card>
      <Dividends />
    </div>
  );
}
