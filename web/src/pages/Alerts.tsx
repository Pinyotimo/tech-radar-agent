import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Bell, BellRing, History, Plus } from "lucide-react";
import Layout from "../components/Layout";
import { Card, Empty, SectionTitle } from "../components/ui";
import AlertForm, { AlertRow, NotifyPrompt } from "../components/AlertForm";
import { useAlertLog, useAlerts, type PriceAlert } from "../lib/alerts";
import { LiveBadge, useLiveAll } from "../lib/live";

const when = (at: number) => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Africa/Nairobi" });

function Rows({ alerts }: { alerts: PriceAlert[] }) {
  return (
    <ul className="divide-y divide-[var(--border)] text-sm">
      {alerts.map((a) => <AlertRow key={a.id} a={a}><Link to={`/stock/${a.sym}`} className="tick">{a.sym}</Link></AlertRow>)}
    </ul>
  );
}

export default function Alerts() {
  const { list } = useAlerts();
  const { log, unseen, markSeen, clear } = useAlertLog();
  const live = useLiveAll();
  const syms = useMemo(() => Array.from(live.quotes.keys()).sort(), [live.quotes]);
  const [sym, setSym] = useState("");
  useEffect(() => { document.title = "Price alerts · TechWatch Daily"; }, []);
  // Being on this page counts as having seen what went off.
  useEffect(() => { markSeen(); }, [unseen, markSeen]);

  const waiting = list.filter((a) => !a.fired);
  const fired = list.filter((a) => a.fired);
  return (
    <Layout>
      <SectionTitle title="Price alerts" sub="Your own alerts on NSE counters, kept in this browser." icon={<BellRing />} />
      <LiveBadge editionDate={live.latestDate} className="mb-3" />
      <NotifyPrompt className="mb-3" />
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <div className="space-y-4">
          <Card title="Add an alert" icon={<Plus />}>
            {syms.length ? (
              <>
                <select value={sym} onChange={(e) => setSym(e.target.value)} aria-label="Counter" className="mb-3 w-full rounded-lg border border-line bg-surface px-2 py-2 text-sm">
                  <option value="">Choose a counter…</option>
                  {syms.map((s) => <option key={s} value={s}>{s} · {live.quotes.get(s)?.name ?? s}</option>)}
                </select>
                {sym && <AlertForm key={sym} sym={sym} price={live.quotes.get(sym)?.price} />}
              </>
            ) : <p className="text-sm text-muted">Alerts can be added once live prices load.</p>}
          </Card>
          <Card title={`Waiting · ${waiting.length}`} icon={<Bell />}>
            {waiting.length ? <Rows alerts={waiting} /> : <Empty>No alerts waiting.</Empty>}
          </Card>
          {fired.length > 0 && (
            <Card title={`Gone off · ${fired.length}`} icon={<BellRing />}>
              <Rows alerts={fired} />
            </Card>
          )}
        </div>
        <Card title="History" icon={<History />}>
          {log.length ? (
            <>
              <ul className="divide-y divide-[var(--border)] text-sm">
                {log.map((e) => (
                  <li key={e.id} className="py-2">
                    <Link to={`/stock/${e.sym}`} className="hover:underline">{e.text}</Link>
                    <span className="block text-xs text-muted">{when(e.at)} EAT</span>
                  </li>
                ))}
              </ul>
              <button type="button" onClick={clear} className="mt-2 rounded-md px-2 py-1 text-xs font-semibold text-accent hover:bg-surface-2">Clear history</button>
            </>
          ) : <Empty>Nothing has gone off yet.</Empty>}
        </Card>
      </div>
      <p className="mt-3 text-xs text-muted">Alerts are checked only while a TechWatch tab is open, on 15-minute-delayed prices, so they can be late. Phones often pause tabs in the background. Daily moves count only on a day the counter trades.</p>
    </Layout>
  );
}
