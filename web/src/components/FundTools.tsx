import { useState } from "react";
import { Calculator, Table2 } from "lucide-react";
import ScrollTable from "./ScrollTable";
import { Card } from "./ui";
import type { Edition, Fund } from "../lib/types";
import { isNum, num } from "../lib/format";

const label = (f: Fund) => (f.watch_name || f.name || f.company || f.key || "Fund").replace(/ CMA$/, "");
const percent = (v?: number) => (isNum(v) ? `${v.toFixed(2)}%` : "n/a");
const text = (v?: number | string) => (v === undefined || v === "" ? "n/a" : String(v));

/** Every collected fund once: the watched ones first carry the most detail. */
function allFunds(mmf: NonNullable<Edition["mmf"]>) {
  const seen = new Set<string>();
  const key = (f: Fund) => label(f).toLowerCase().replace(/\(.*?\)|money market fund|[^a-z]/g, "");
  return [...(mmf.watch || []), ...(mmf.mmfs || []), ...(mmf.special || [])].filter((f) => {
    if (!isNum(f.yield) || seen.has(key(f))) return false;
    seen.add(key(f));
    return true;
  });
}

function Earnings({ funds, inflation }: { funds: Fund[]; inflation?: number }) {
  const [amount, setAmount] = useState("100000");
  const usable = funds.filter((f) => isNum(f.net));
  // Start on a money market fund: special funds have high minimums and lock-ins.
  const [pick, setPick] = useState(() => Math.max(0, usable.findIndex((f) => f.kind === "MMF")));
  const fund = usable[pick] ?? usable[0];
  if (!fund) return null;
  const value = Number(amount);
  const ok = Number.isFinite(value) && value > 0;
  const year = ok ? (value * fund.net!) / 100 : 0;
  return (
    <Card title="What a deposit would earn" icon={<Calculator />}>
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <label className="flex items-center gap-1 rounded-lg border border-line bg-surface px-2 py-1.5">
          KES <input inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value.replace(/[^0-9.]/g, ""))} aria-label="Amount to deposit in shillings" className="w-28 bg-transparent font-mono outline-none" />
        </label>
        <span>in</span>
        <select value={pick} onChange={(e) => setPick(Number(e.target.value))} aria-label="Fund" className="min-w-0 max-w-full rounded-lg border border-line bg-surface px-2 py-1.5">
          {usable.map((f, i) => <option key={label(f)} value={i}>{label(f)} · {percent(f.net)} net</option>)}
        </select>
      </div>
      <dl className="mt-3 grid gap-2 sm:grid-cols-3" role="status">
        {([["A month", ok ? `KES ${num(year / 12)}` : "n/a"], ["A year", ok ? `KES ${num(year)}` : "n/a"],
          ["After inflation", isNum(inflation) ? `${(fund.net! - inflation).toFixed(2)}% a year` : "n/a"]] as const).map(([k, v]) => (
          <div key={k} className="rounded-xl bg-surface-2 px-3 py-2.5">
            <dt className="text-xs font-semibold uppercase tracking-wide text-muted">{k}</dt>
            <dd className="tabular font-mono text-lg font-bold">{v}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-2 text-xs text-muted">Simple estimate at today's net yield, without compounding. Yields change daily, and a fund with a lock-in or minimum may not accept this amount.{isNum(inflation) ? ` Inflation used: ${inflation}%.` : ""} Not investment advice.</p>
    </Card>
  );
}

const KINDS = [["all", "All"], ["MMF", "Money market"], ["Special fund", "Special funds"]] as const;

export default function FundTools({ mmf }: { mmf: NonNullable<Edition["mmf"]> }) {
  const [kind, setKind] = useState<(typeof KINDS)[number][0]>("all");
  const funds = allFunds(mmf).sort((a, b) => b.yield! - a.yield!);
  if (!funds.length) return null;
  const rows = funds.filter((f) => kind === "all" || f.kind === kind);
  return (
    <div className="space-y-4">
      <Earnings funds={funds} inflation={mmf.macro?.inflation} />
      <Card title={`Compare funds · ${rows.length}`} icon={<Table2 />}>
        <div role="group" aria-label="Fund type" className="mb-3 flex flex-wrap gap-1.5">
          {KINDS.map(([k, t]) => (
            <button key={k} type="button" aria-pressed={kind === k} onClick={() => setKind(k)}
              className={`min-h-9 rounded-lg border px-3 text-sm font-semibold ${kind === k ? "border-[var(--accent)] bg-surface text-accent" : "border-line text-muted hover:bg-surface-2"}`}>{t}</button>
          ))}
        </div>
        <ScrollTable card={false}>
          <table className="data">
            <thead><tr><th>Fund</th><th className="num">Yield</th><th className="num">Net</th><th className="num">Fee</th><th>Minimum</th><th>Size</th><th>Lock-in</th><th>Risk</th></tr></thead>
            <tbody>
              {rows.map((f) => (
                <tr key={label(f)}>
                  <td>{label(f)}<span className="block text-xs text-muted">{f.kind}{f.manager ? ` · ${f.manager}` : ""}</span></td>
                  <td className="num font-mono">{percent(f.yield)}</td>
                  <td className="num font-mono">{percent(f.net)}</td>
                  <td className="num font-mono">{isNum(f.fee) ? `${f.fee}%` : text(f.fee)}</td>
                  <td className="whitespace-nowrap">{text(f.min)}</td>
                  <td className="whitespace-nowrap">{text(f.aum)}</td>
                  <td className="whitespace-nowrap">{text(f.lock)}</td>
                  <td>{text(f.risk)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </ScrollTable>
        <p className="mt-2 text-xs text-muted">Only the funds the source publishes to this site, not every licensed fund in Kenya.</p>
      </Card>
    </div>
  );
}
