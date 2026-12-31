import { Link } from "react-router-dom";
import { CalendarClock } from "lucide-react";
import type { Edition } from "../lib/types";
import { fmtDay, safeUrl } from "../lib/format";

type KeyDate = { date: string; kind: "Tech event" | "Books close" | "Dividend payment"; title: string; detail?: string; url?: string; to?: string };

/** The next dividend and tech event dates on or after `from` (YYYY-MM-DD), soonest first. */
function keyDates(ed: Edition, from: string, max = 6): KeyDate[] {
  const money: KeyDate[] = [];
  for (const a of [...ed.corporate_actions.upcoming, ...ed.corporate_actions.recent]) {
    const base = { title: String(a.ticker || a.company), detail: a.dps ? String(a.dps) : undefined, to: a.ticker ? `/stock/${a.ticker}` : undefined };
    if (typeof a.closure === "string" && a.closure >= from) money.push({ ...base, date: a.closure, kind: "Books close" });
    if (typeof a.payment === "string" && a.payment >= from) money.push({ ...base, date: a.payment, kind: "Dividend payment" });
  }
  const events: KeyDate[] = ed.events
    .filter((e) => (e.is_tech || e.is_hack) && (e.start ?? "").slice(0, 10) >= from)
    .map((e) => ({ date: e.start!.slice(0, 10), kind: "Tech event", title: e.name, detail: e.organizer, url: e.url }));
  const soonest = (a: KeyDate, b: KeyDate) => a.date.localeCompare(b.date);
  // Keep room for money dates: many events could otherwise push every dividend off the strip.
  const keep = money.sort(soonest).slice(0, max / 2);
  return [...keep, ...events.sort(soonest).slice(0, max - keep.length)].sort(soonest);
}

export default function KeyDates({ ed, from, className = "" }: { ed: Edition; from: string; className?: string }) {
  const dates = keyDates(ed, from);
  if (!dates.length) return null;
  const box = "card flex h-full w-full min-w-0 items-center gap-3 p-3 transition-colors hover:border-[var(--accent)]";
  return (
    <section aria-label="Key dates" className={className}>
      <h2 className="mb-3 flex items-center gap-2 text-lg font-bold"><CalendarClock className="size-5 text-accent" />Key dates</h2>
      <ul className="no-scrollbar -mx-1 flex snap-x gap-3 overflow-x-auto px-1 pb-1 lg:grid lg:grid-cols-3 lg:overflow-visible">
        {dates.map((d, i) => {
          const body = (
            <>
              <span className="grid size-12 flex-none place-content-center rounded-xl bg-surface-2 text-center">
                <b className="font-display text-lg leading-none">{fmtDay(d.date, { day: "numeric" })}</b>
                <span className="text-xs uppercase text-accent">{fmtDay(d.date, { month: "short" })}</span>
              </span>
              <span className="min-w-0">
                <span className="block text-xs font-semibold uppercase tracking-wide text-muted">{d.kind}</span>
                <b className="line-clamp-2 text-sm leading-snug">{d.title}</b>
                {d.detail && <span className="block truncate text-xs text-muted">{d.detail}</span>}
              </span>
            </>
          );
          const url = d.url ? safeUrl(d.url) : undefined;
          return (
            <li key={`${d.date}-${d.kind}-${i}`} className="flex w-[240px] flex-none snap-start lg:w-auto">
              {d.to ? <Link to={d.to} className={box}>{body}</Link>
                : url ? <a href={url} target="_blank" rel="noopener noreferrer" className={box}>{body}</a>
                : <div className={box}>{body}</div>}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
