import { useState } from "react";
import { CalendarClock, History, Star } from "lucide-react";
import ScrollTable from "./ScrollTable";
import { Card, Empty } from "./ui";
import { useJson } from "../lib/data";
import { useWatchlist } from "../lib/watchlist";
import { fmtDay, safeUrl } from "../lib/format";

interface Payout { ticker: string; company: string; type: string; dps: number; closure?: string | null; payment?: string | null; proposed?: boolean; around?: string; last_paid?: string }
interface Payer { company: string; basis: "paid" | "financial"; years: Record<string, number>; url: string }
interface DividendData { checked?: string; source_url: string; companies: Record<string, Payer>; upcoming: Payout[]; expected: Payout[]; paid: Payout[] }

const kes = (v: number) => v.toLocaleString("en-KE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const kind = (t: string) => t.replace(/\s*FY\d{4}/, "");
const month = (ym: string) => new Date(`${ym}-15T00:00:00`).toLocaleDateString("en-GB", { month: "short", year: "numeric" });
const YEARS_SHOWN = 5;
const ROWS = 8;

function Toggle({ on, set, labels }: { on: boolean; set: (v: boolean) => void; labels: [string, string] }) {
  return (
    <div role="group" className="mb-3 flex flex-wrap gap-1.5">
      {labels.map((t, i) => (
        <button key={t} type="button" aria-pressed={on === !!i} onClick={() => set(!!i)}
          className={`min-h-9 rounded-lg border px-3 text-sm font-semibold ${on === !!i ? "border-[var(--accent)] bg-surface text-accent" : "border-line text-muted hover:bg-surface-2"}`}>{t}</button>
      ))}
    </div>
  );
}

function Company({ ticker, name, mine }: { ticker: string; name: string; mine: boolean }) {
  return (
    <>
      <span className="tick">{ticker}</span>
      {mine && <Star className="ml-1 inline size-3 fill-current text-accent" aria-label="On your watchlist" />}
      <span className="block text-xs text-muted">{name}</span>
    </>
  );
}

function Next({ data, mine }: { data: DividendData; mine: (t: string) => boolean }) {
  const [onlyMine, setOnlyMine] = useState(false);
  const [all, setAll] = useState(false);
  const rows = [
    ...data.upcoming.map((r) => ({ ...r, estimate: false, sort: r.payment || "9999" })),
    ...data.expected.map((r) => ({ ...r, estimate: true, sort: `${r.around}-15` })),
  ].filter((r) => !onlyMine || mine(r.ticker)).sort((a, b) => a.sort.localeCompare(b.sort));
  return (
    <Card title="Next dividend payouts" icon={<CalendarClock />}>
      <Toggle on={onlyMine} set={setOnlyMine} labels={["All companies", "My watchlist"]} />
      {rows.length ? (
        <ScrollTable card={false}>
          <table className="data">
            <thead><tr><th>Company</th><th>Type</th><th className="num">KES a share</th><th>Payment</th><th>Status</th></tr></thead>
            <tbody>
              {rows.slice(0, all ? rows.length : ROWS).map((r) => (
                <tr key={`${r.ticker}-${r.type}-${r.sort}`}>
                  <td><Company ticker={r.ticker} name={r.company} mine={mine(r.ticker)} /></td>
                  <td>{kind(r.type)}</td>
                  <td className="num font-mono">{kes(r.dps)}</td>
                  <td className="whitespace-nowrap">{r.estimate ? `about ${month(r.around!)}` : r.payment ? fmtDay(r.payment) : "date not set"}</td>
                  <td className="whitespace-nowrap">
                    <b className={r.estimate ? "text-muted" : "text-up"}>{r.estimate ? "Estimate" : r.proposed ? "Proposed" : "Declared"}</b>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </ScrollTable>
      ) : <Empty>No payouts are declared or expected for your watchlist.</Empty>}
      {rows.length > ROWS && <button type="button" onClick={() => setAll(!all)} className="mt-2 min-h-9 text-sm font-semibold text-accent">{all ? "Show fewer" : `Show all ${rows.length}`}</button>}
      <p className="mt-2 text-xs text-muted">Declared and proposed payouts were announced by the company. An estimate is not announced: it assumes the company repeats what it paid a year earlier, and it may pay more, less or nothing.</p>
    </Card>
  );
}

function ByYear({ data, mine }: { data: DividendData; mine: (t: string) => boolean }) {
  const [onlyMine, setOnlyMine] = useState(false);
  const [all, setAll] = useState(false);
  const latest = Math.max(...Object.values(data.companies).flatMap((c) => Object.keys(c.years).map(Number)));
  const years = Array.from({ length: YEARS_SHOWN }, (_, i) => String(latest - YEARS_SHOWN + 1 + i));
  const rows = Object.entries(data.companies)
    // A company whose figures are all older than the columns would be a row of dashes.
    .filter(([t, c]) => (!onlyMine || mine(t)) && years.some((y) => c.years[y] !== undefined))
    .sort(([a, x], [b, y]) => Number(mine(b)) - Number(mine(a)) || x.company.localeCompare(y.company));
  return (
    <Card title="Dividends per share by year" icon={<History />}>
      <Toggle on={onlyMine} set={setOnlyMine} labels={["All companies", "My watchlist"]} />
      {rows.length ? (
        <ScrollTable card={false}>
          <table className="data">
            <thead><tr><th>Company</th>{years.map((y) => <th key={y} className="num">{y}</th>)}<th>Year means</th></tr></thead>
            <tbody>
              {rows.slice(0, all ? rows.length : ROWS).map(([t, c]) => (
                <tr key={t}>
                  <td><Company ticker={t} name={c.company} mine={mine(t)} /></td>
                  {years.map((y) => <td key={y} className="num font-mono">{c.years[y] === undefined ? "—" : kes(c.years[y])}</td>)}
                  <td className="whitespace-nowrap"><a href={safeUrl(c.url)} target="_blank" rel="noreferrer" className="text-accent">{c.basis === "paid" ? "year paid" : "financial year"}</a></td>
                </tr>
              ))}
            </tbody>
          </table>
        </ScrollTable>
      ) : <Empty>No dividend history is available for your watchlist.</Empty>}
      {rows.length > ROWS && <button type="button" onClick={() => setAll(!all)} className="mt-2 min-h-9 text-sm font-semibold text-accent">{all ? "Show fewer" : `Show all ${rows.length}`}</button>}
      <p className="mt-2 text-xs text-muted">Total KES per share. A dash means the source has no figure, not that nothing was paid. The newest year may hold only an interim payment so far.</p>
    </Card>
  );
}

export default function Dividends() {
  const { data } = useJson<DividendData>("data/dividends.json");
  const { has } = useWatchlist();
  if (!data?.companies) return null;
  return (
    <div className="space-y-4">
      <Next data={data} mine={has} />
      {Object.keys(data.companies).length > 0 && <ByYear data={data} mine={has} />}
      <p className="text-xs text-muted">Source: <a href={safeUrl(data.source_url)} target="_blank" rel="noreferrer" className="text-accent">Business Radar</a>{data.checked ? `, read ${fmtDay(data.checked)}` : ""}. Check the company's own notice before relying on a figure. Not investment advice.</p>
    </div>
  );
}
