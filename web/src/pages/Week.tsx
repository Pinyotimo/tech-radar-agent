import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { CalendarDays, CalendarRange, ChevronLeft, ChevronRight, Gauge, Landmark, Newspaper } from "lucide-react";
import Layout, { Loading } from "../components/Layout";
import { Card, Change, Empty, Out, SectionTitle } from "../components/ui";
import { HistoryLine } from "../charts/Small";
import { useArchive, useEdition } from "../lib/data";
import { fmtDay, isNum, num } from "../lib/format";
import type { ArchiveEntry } from "../lib/types";
import { Button } from "@/components/ui/button";

/** Monday (YYYY-MM-DD) of the week that holds a date. */
export function weekStart(iso: string) {
  const d = new Date(`${iso}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7));
  return d.toISOString().slice(0, 10);
}
const addDays = (iso: string, n: number) => {
  const d = new Date(`${iso}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
};

/** One page per week, built in the browser from the stored editions: no extra data or AI calls. */
export default function Week() {
  const { data, loading } = useArchive();
  const eds = data?.editions ?? [];
  const latest = eds[eds.length - 1];
  const start = useParams().start ?? (latest ? weekStart(latest.date) : undefined);
  const end = start ? addDays(start, 6) : undefined;
  const week: ArchiveEntry[] = useMemo(() => (start && end ? eds.filter((e) => e.date >= start && e.date <= end) : []), [eds, start, end]);
  const last = week[week.length - 1];
  const lastEd = useEdition(last?.date ?? null);
  const weeks = useMemo(() => Array.from(new Set(eds.map((e) => weekStart(e.date)))), [eds]);
  const i = start ? weeks.indexOf(start) : -1;
  useEffect(() => { document.title = `Week of ${start ? fmtDay(start, { day: "numeric", month: "short", year: "numeric" }) : ""} · TechWatch Daily`; }, [start]);

  // Older archive entries carry no price, so fall back to the daily history close on or before the week's first edition.
  const [hist0, setHist0] = useState<Record<string, number>>({});
  useEffect(() => {
    if (!week.length || !last) return;
    const first = week[0];
    const need = last.counters.filter((c) => !isNum(first.counters.find((x) => x.sym === c.sym)?.price)).map((c) => c.sym);
    if (!need.length) return;
    let live = true;
    Promise.all(need.map((sym) => fetch(`data/history/${sym}.json`).then((r) => (r.ok ? r.json() : null)).catch(() => null)))
      .then((hs) => {
        if (!live) return;
        const out: Record<string, number> = {};
        hs.forEach((h: { rows?: (string | number)[][] } | null, k) => {
          const rows = (h?.rows ?? []).filter((row) => String(row[0]) < first.date);
          const close = rows.length ? Number(rows[rows.length - 1][4]) : NaN;
          if (Number.isFinite(close)) out[need[k]] = close;
        });
        setHist0(out);
      });
    return () => { live = false; };
  }, [week, last]);

  const movers = useMemo(() => {
    if (!week.length) return [];
    const first = week[0];
    return (last?.counters ?? []).map((c) => {
      const p0 = first.counters.find((x) => x.sym === c.sym)?.price ?? hist0[c.sym];
      const s0 = first.counters.find((x) => x.sym === c.sym)?.score;
      return { sym: c.sym, name: c.name, price: c.price, chg: isNum(p0) && p0 ? (c.price / p0 - 1) * 100 : undefined, score: c.score, dScore: isNum(s0) && isNum(c.score) ? c.score - s0 : undefined };
    }).sort((a, b) => (b.chg ?? -1e9) - (a.chg ?? -1e9));
  }, [week, last, hist0]);

  const stories = useMemo(() => {
    const seen = new Set<string>();
    const out: { title: string; url?: string; source?: string; date: string }[] = [];
    for (const e of [...week].reverse()) {
      for (const h of e.headlines.slice(0, 3)) {
        const k = h.title.toLowerCase();
        if (!seen.has(k)) { seen.add(k); out.push({ ...h, date: e.date }); }
      }
    }
    return out.slice(0, 12);
  }, [week]);

  const events = (lastEd.data?.events ?? []).filter((e) => (e.is_tech || e.is_hack) && (e.days ?? 99) <= 7);

  if (loading) return <Layout><Loading what="week" /></Layout>;
  if (!start || !week.length)
    return <Layout><Empty>No editions for that week. <Link to="/week" className="font-semibold text-accent">Latest week</Link></Empty></Layout>;
  return (
    <Layout>
      <div className="mb-2 flex flex-wrap items-center justify-between gap-3">
        <SectionTitle title={`Week of ${fmtDay(start, { day: "numeric", month: "short" })} to ${fmtDay(end!, { day: "numeric", month: "short", year: "numeric" })}`}
          sub={`${week.length} edition${week.length === 1 ? "" : "s"} this week. Prices are each edition's closes; estimates, not advice.`} icon={<CalendarRange />} />
        <div className="flex gap-2">
          {i > 0 && <Button asChild variant="outline" size="sm"><Link to={`/week/${weeks[i - 1]}`}><ChevronLeft />Earlier</Link></Button>}
          {i >= 0 && i < weeks.length - 1 && <Button asChild variant="outline" size="sm"><Link to={`/week/${weeks[i + 1]}`}>Later<ChevronRight /></Link></Button>}
        </div>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Watchlist over the week" icon={<Landmark />}>
          {movers.length ? (
            <ul className="divide-y divide-[var(--border)] text-sm">
              {movers.map((m) => (
                <li key={m.sym} className="flex items-center justify-between gap-2 py-2">
                  <Link to={`/stock/${m.sym}`} className="min-w-0"><span className="tick">{m.sym}</span> <span className="text-muted">{m.name}</span></Link>
                  <span className="flex items-center gap-3 font-mono text-[13px]">
                    <span>KES {num(m.price)}</span><Change v={m.chg} />
                    <span className="hidden text-muted sm:inline" title="Signal score change over the week">{isNum(m.dScore) ? `score ${m.dScore > 0 ? "+" : ""}${m.dScore}` : ""}</span>
                  </span>
                </li>
              ))}
            </ul>
          ) : <Empty>No watchlist prices this week.</Empty>}
          <p className="mt-2 text-xs text-muted">Change from the close before {fmtDay(week[0].date)} to the {fmtDay(last.date)} edition.</p>
        </Card>
        <Card title="Market mood by day" icon={<Gauge />}>
          <HistoryLine points={week.map((e) => ({ d: e.date, v: e.mood?.index }))} label="Mood" domain={[0, 100]} height={200} />
        </Card>
      </div>
      <Card title="Top stories of the week" icon={<Newspaper />} className="mt-4">
        {stories.length ? (
          <ul className="divide-y divide-[var(--border)]">
            {stories.map((s, k) => (
              <li key={k} className="py-2 text-[13.5px]">
                <Out href={s.url} className="font-medium text-ink">{s.title}</Out>
                <span className="text-xs text-muted"> · {s.source ? `${s.source} · ` : ""}<Link to={`/day/${s.date}?tab=news`} className="hover:text-accent">{fmtDay(s.date, { weekday: "short", day: "numeric" })}</Link></span>
              </li>
            ))}
          </ul>
        ) : <Empty>No stories stored for this week.</Empty>}
      </Card>
      <Card title="Tech events in the next 7 days" icon={<CalendarDays />} className="mt-4">
        {events.length ? (
          <ul className="divide-y divide-[var(--border)] text-sm">
            {events.map((e, k) => (
              <li key={k} className="flex flex-wrap items-baseline justify-between gap-2 py-2">
                <Out href={e.url} className="font-medium text-ink">{e.name}</Out>
                <span className="text-xs text-muted">{e.start ? new Date(e.start).toLocaleString("en-GB", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Africa/Nairobi" }) : ""}{e.online ? " · online" : ""}</span>
              </li>
            ))}
          </ul>
        ) : <Empty>No tech events listed for the next 7 days in the {last.date} edition.</Empty>}
      </Card>
      <div className="mt-4 flex flex-wrap gap-2 text-sm">
        {week.map((e) => <Button key={e.date} asChild variant="outline" size="sm"><Link to={`/day/${e.date}`}>{fmtDay(e.date, { weekday: "short", day: "numeric", month: "short" })}</Link></Button>)}
      </div>
    </Layout>
  );
}
