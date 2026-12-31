import { Suspense, lazy, useEffect, useState } from "react";
import { ArrowLeftRight, Globe, Percent, TrendingUp } from "lucide-react";
import Layout, { Loading } from "../components/Layout";
import { Card, Change, Empty, Provenance, SectionTitle } from "../components/ui";
import { Skeleton } from "@/components/ui/skeleton";
import { useJson } from "../lib/data";
import { fmtDay, num, pct, safeUrl } from "../lib/format";

const HistoryLine = lazy(() => import("../charts/Small").then((m) => ({ default: m.HistoryLine })));

/** `series` holds shillings per one unit of the currency, at month ends and on the latest day. */
type Currency = { code: string; name: string; group: "major" | "africa"; series: [string, number][] };
type Inflation = { code: string; name: string; group: "major" | "africa"; history: [number, number][]; estimate?: { year: number; value: number } };
type Monthly = { month: string; value: number; source: string; url?: string | null; history: [string, number][] };
type Economy = { updated: string; kenya?: Monthly; fx?: { as_of: string; source: string; currencies: Currency[] }; inflation?: { source: string; rows: Inflation[] } };

const GROUPS = [["africa", "Africa"], ["major", "Major currencies"]] as const;
/** Enough digits for both 172.35 shillings to a pound and 0.0352 to a Ugandan shilling. */
const rate = (v: number) => (v >= 1 ? num(v) : v.toLocaleString("en-KE", { maximumSignificantDigits: 4 }));

/** How much the shilling gained (+) or lost (-) against a currency since `back` points ago. */
function shillingChange(series: [string, number][], back: number) {
  const then = series[series.length - 1 - back]?.[1];
  const now = series[series.length - 1]?.[1];
  return then && now ? (then / now - 1) * 100 : undefined;
}

function Toggle<T extends string>({ label, options, value, onChange }: { label: string; options: readonly (readonly [T, string])[]; value: T; onChange: (v: T) => void }) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-1.5">
      {options.map(([k, text]) => (
        <button key={k} type="button" aria-pressed={value === k} onClick={() => onChange(k)}
          className={`min-h-9 rounded-lg border px-3 text-sm font-semibold ${value === k ? "border-[var(--accent)] bg-surface text-accent" : "border-line text-muted hover:bg-surface-2"}`}>{text}</button>
      ))}
    </div>
  );
}

function Rates({ fx }: { fx: NonNullable<Economy["fx"]> }) {
  const [group, setGroup] = useState<Currency["group"]>("africa");
  const [code, setCode] = useState("USD");
  const [amount, setAmount] = useState("1000");
  const rows = fx.currencies.filter((c) => c.group === group);
  const picked = fx.currencies.find((c) => c.code === code) ?? fx.currencies[0];
  const now = picked.series[picked.series.length - 1][1];
  const value = Number(amount);
  return (
    <div className="space-y-4">
      <div className="grid gap-4 lg:grid-cols-[1fr_1.6fr]">
        <Card title="Convert shillings" icon={<ArrowLeftRight />}>
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <label className="flex items-center gap-1 rounded-lg border border-line bg-surface px-2 py-1.5">
              KES <input inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value.replace(/[^0-9.]/g, ""))} aria-label="Amount in shillings" className="w-28 bg-transparent font-mono outline-none" />
            </label>
            <span>in</span>
            <select value={picked.code} onChange={(e) => setCode(e.target.value)} aria-label="Currency" className="min-w-0 max-w-full rounded-lg border border-line bg-surface px-2 py-1.5">
              {fx.currencies.map((c) => <option key={c.code} value={c.code}>{c.code} · {c.name}</option>)}
            </select>
          </div>
          <p className="tabular mt-3 font-mono text-2xl font-bold" role="status">{Number.isFinite(value) && value > 0 ? `${picked.code} ${rate(value / now)}` : "n/a"}</p>
          <p className="mt-1 text-xs text-muted">1 {picked.code} = KES {rate(now)} · mid-market rate, so banks and bureaus will differ.</p>
        </Card>
        <Card title={`KES for 1 ${picked.code}`} icon={<TrendingUp />}>
          <Suspense fallback={<Skeleton style={{ height: 180 }} className="w-full" />}>
            <HistoryLine key={picked.code} points={picked.series.map(([d, v]) => ({ d, v }))} label={`KES per ${picked.code}`} height={180} riseIsBad axisWidth={64} />
          </Suspense>
          <p className="mt-1 text-xs text-muted">Month ends for the past year. A rising line means the shilling is weakening.</p>
        </Card>
      </div>

      <Card title="Shilling against other currencies" icon={<Globe />}>
        <Toggle label="Currencies" options={GROUPS} value={group} onChange={setGroup} />
        <ul className="mt-3 divide-y divide-[var(--border)]">
          <li className="hidden grid-cols-[minmax(0,1.6fr)_1fr_1fr_90px_90px] gap-3 pb-2 text-xs font-bold uppercase tracking-wide text-muted sm:grid" aria-hidden>
            <span>Currency</span><span className="text-right">KES for 1</span><span className="text-right">For 1 KES</span><span className="text-right">1 month</span><span className="text-right">1 year</span>
          </li>
          {rows.map((c) => {
            const v = c.series[c.series.length - 1][1];
            const year = c.series.length >= 13 ? shillingChange(c.series, c.series.length - 1) : undefined;
            return (
              <li key={c.code}>
                <button type="button" onClick={() => { setCode(c.code); window.scrollTo({ top: 0, behavior: "smooth" }); }} aria-label={`Show ${c.name}`}
                  className="grid w-full grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1 py-2.5 text-left text-sm hover:bg-surface-2 sm:grid-cols-[minmax(0,1.6fr)_1fr_1fr_90px_90px]">
                  <span className="min-w-0"><span className="tick">{c.code}</span> <span className="text-muted">{c.name}</span></span>
                  <b className="tabular text-right font-mono">{rate(v)}</b>
                  <span className="tabular hidden text-right font-mono text-muted sm:block">{rate(1 / v)}</span>
                  <span className="col-span-2 flex justify-end gap-2 sm:col-span-1"><span className="text-xs text-muted sm:hidden">1m</span><Change v={shillingChange(c.series, 1)} /><span className="text-xs text-muted sm:hidden">1y</span><span className="sm:hidden"><Change v={year} /></span></span>
                  <span className="hidden justify-end sm:flex"><Change v={year} /></span>
                </button>
              </li>
            );
          })}
        </ul>
        <p className="mt-2 text-xs text-muted">Changes show the shilling: green means it gained against that currency, red that it lost.</p>
      </Card>
    </div>
  );
}

const monthName = (ym: string, month: "short" | "long" = "long", year?: "numeric") => fmtDay(`${ym}-15`, { month, year });

/** The latest month's year-on-year rate, with the months before it. */
function KenyaNow({ data }: { data: Monthly }) {
  const top = Math.max(...data.history.map(([, v]) => v), 1);
  return (
    <Card title="Kenya inflation now" icon={<Percent />}>
      <p className="tabular font-mono text-4xl font-bold">{data.value.toFixed(1)}%</p>
      <p className="mt-1 text-sm text-muted">
        Prices in {monthName(data.month, "long", "numeric")} compared with a year earlier ·{" "}
        {data.url ? <a href={safeUrl(data.url)} target="_blank" rel="noopener noreferrer" className="font-semibold text-accent">{data.source} report</a> : data.source}
      </p>
      <ol className="no-scrollbar mt-4 flex items-end gap-1 overflow-x-auto" aria-label="Monthly inflation">
        {data.history.map(([m, v], i) => (
          // Phones show the latest seven months; wider screens the full year.
          <li key={m} className={`min-w-9 flex-1 flex-col items-center gap-1 ${i < data.history.length - 7 ? "hidden sm:flex" : "flex"}`}>
            <span className="tabular font-mono text-xs">{v.toFixed(1)}</span>
            <span className={`w-full max-w-10 rounded-t ${m === data.month ? "bg-[var(--accent)]" : "bg-[var(--accent)] opacity-40"}`} style={{ height: `${Math.max(4, (v / top) * 72)}px` }} aria-hidden />
            <span className="text-xs text-muted">{monthName(m, "short")}</span>
          </li>
        ))}
      </ol>
    </Card>
  );
}

function InflationTable({ data }: { data: NonNullable<Economy["inflation"]> }) {
  const [group, setGroup] = useState<Inflation["group"]>("africa");
  const kenya = data.rows.find((r) => r.code === "KEN");
  const last = (r: Inflation) => r.history[r.history.length - 1];
  const sortKey = (r: Inflation) => r.estimate?.value ?? last(r)?.[1] ?? 0;
  const rows = data.rows.filter((r) => r.group === group || r.code === "KEN").sort((a, b) => sortKey(b) - sortKey(a));
  const top = Math.max(...rows.map(sortKey), 1);
  return (
    <Card title="Inflation by country (yearly averages)" icon={<Percent />}>
      {kenya && (
        <p className="mb-3 text-sm">
          Kenya: {kenya.estimate && <><b className="font-mono">{kenya.estimate.value.toFixed(1)}%</b> expected for {kenya.estimate.year} (IMF estimate)</>}
          {kenya.estimate && last(kenya) && ", "}{last(kenya) && <><b className="font-mono">{last(kenya)![1].toFixed(1)}%</b> measured in {last(kenya)![0]}</>}.
        </p>
      )}
      <Toggle label="Countries" options={[["africa", "Africa"], ["major", "Major economies"]] as const} value={group} onChange={setGroup} />
      <ul className="mt-3 divide-y divide-[var(--border)] text-sm">
        {rows.map((r) => (
          <li key={r.code} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1 py-2.5 sm:grid-cols-[180px_1fr_150px_150px]">
            <span className={`truncate ${r.code === "KEN" ? "font-bold text-accent" : "font-semibold"}`}>{r.name}</span>
            <span className="order-last col-span-2 h-2 rounded-full bg-surface-2 sm:order-none sm:col-span-1" aria-hidden>
              <span className="block h-2 rounded-full bg-[var(--accent)]" style={{ width: `${Math.max(0, Math.min(100, (sortKey(r) / top) * 100))}%` }} />
            </span>
            <span className="tabular text-right font-mono">{r.estimate ? <>{r.estimate.value.toFixed(1)}% <span className="text-xs text-muted">est. {r.estimate.year}</span></> : "n/a"}</span>
            <span className="tabular hidden text-right font-mono text-muted sm:block">{last(r) ? `${pct(last(r)![1], 1).replace("+", "")} in ${last(r)![0]}` : "n/a"}</span>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-xs text-muted">These are averages over a whole year, so they differ from the latest monthly rate. Estimates are IMF forecasts and can be revised.</p>
    </Card>
  );
}

export default function EconomyPage() {
  const { data, loading } = useJson<Economy>("data/economy.json");
  useEffect(() => { document.title = "Inflation and currencies · TechWatch Daily"; }, []);
  if (loading) return <Layout><Loading what="figures" /></Layout>;
  return (
    <Layout>
      <SectionTitle title="Inflation and currencies" sub="The Kenyan shilling against African and major currencies, and how fast prices are rising." icon={<Globe />} />
      {data?.fx || data?.inflation || data?.kenya ? (
        <div className="space-y-4">
          {data.kenya && <KenyaNow data={data.kenya} />}
          {data.fx && <Rates fx={data.fx} />}
          {data.inflation && <InflationTable data={data.inflation} />}
          <Provenance>
            {data.fx && <>Exchange rates: {data.fx.source}, {fmtDay(data.fx.as_of, { day: "numeric", month: "short", year: "numeric" })} · </>}
            {data.inflation && <>inflation: {data.inflation.source} · </>}not investment advice
          </Provenance>
        </div>
      ) : <Empty>These figures arrive with the next published edition.</Empty>}
    </Layout>
  );
}
