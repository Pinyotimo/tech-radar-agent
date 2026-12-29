import { useState } from "react";
import { Building, CalendarDays, Clock, MapPin, Ticket } from "lucide-react";
import type { Edition, EventItem } from "../lib/types";
import { Chip, Empty, SectionTitle } from "../components/ui";
import { safeUrl } from "../lib/format";

const FILTERS: [string, string, (e: EventItem) => boolean][] = [
  ["all", "All", () => true],
  ["tech", "Tech", (e) => !!e.is_tech || !!e.is_hack],
  ["inperson", "In person", (e) => !e.online],
  ["online", "Online", (e) => !!e.online],
  ["hack", "Hackathons", (e) => !!e.is_hack],
  ["free", "Free", (e) => e.is_free === true],
  ["soon", "Register soon", (e) => !!e.register_now],
];

// Cover images only from the listing services' own CDNs (also allowed by the CSP img-src).
const COVER_HOSTS = ["images.lumacdn.com", "secure.meetupstatic.com"];
const coverUrl = (u?: string) => {
  try {
    const x = new URL(u ?? "");
    return x.protocol === "https:" && COVER_HOSTS.includes(x.hostname) ? x.href : undefined;
  } catch {
    return undefined;
  }
};

const until = (d?: number) => (d === undefined ? "" : d === 0 ? "Today" : d === 1 ? "Tomorrow" : d > 1 ? `In ${d} days` : "Started");

function EventCard({ ev }: { ev: EventItem }) {
  const start = ev.start ? new Date(ev.start) : null;
  const when = start ? start.toLocaleString("en-GB", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Africa/Nairobi" }) : "Date not listed";
  const cover = coverUrl(ev.cover);
  const where = ev.online ? "Online" : [ev.area, ev.city].filter(Boolean).join(", ") || "Venue on the listing";
  return (
    <article className="card flex min-w-0 flex-col overflow-hidden transition hover:-translate-y-0.5">
      <div className="relative h-36 bg-surface-2 bg-cover bg-center" style={cover ? { backgroundImage: `url("${cover}")` } : { background: "linear-gradient(135deg,#1b2b4a,#db2777)" }}>
        {!cover && <CalendarDays className="absolute left-1/2 top-1/2 size-10 -translate-1/2 text-white/70" />}
        {start && (
          <div className="absolute -bottom-5 left-4 rounded-xl bg-surface px-3 py-1.5 text-center leading-none shadow-lg">
            <b className="block font-mono text-xl">{start.toLocaleDateString("en-GB", { day: "2-digit", timeZone: "Africa/Nairobi" })}</b>
            <span className="text-[11px] font-bold uppercase tracking-wider text-pink-600">{start.toLocaleDateString("en-GB", { month: "short", timeZone: "Africa/Nairobi" })}</span>
          </div>
        )}
      </div>
      <div className="flex flex-1 flex-col gap-2 p-4 pt-8">
        <div className="flex flex-wrap gap-1.5">
          <Chip kind="blue">{ev.online ? "Online" : "In person"}</Chip>
          {ev.is_hack && <Chip kind="amber">Hackathon</Chip>}
          {ev.register_now && <Chip kind="down">Register soon</Chip>}
          {ev.is_free === true && <Chip kind="up">Free</Chip>}
          {ev.is_free === false && <Chip>{ev.price_text || "Paid"}</Chip>}
        </div>
        <h3 className="text-base font-bold leading-snug"><a href={safeUrl(ev.url)} target="_blank" rel="noopener noreferrer" className="hover:text-accent">{ev.name}</a></h3>
        <ul className="space-y-1 text-[13.5px] text-ink-2">
          <li className="flex gap-2"><Building className="mt-0.5 size-3.5 flex-none text-muted" />{ev.organizer || "Organizer not listed"}</li>
          <li className="flex gap-2"><Clock className="mt-0.5 size-3.5 flex-none text-muted" />{when} <em className="not-italic text-muted">({until(ev.days)})</em></li>
          <li className="flex gap-2"><MapPin className="mt-0.5 size-3.5 flex-none text-muted" />{where}</li>
        </ul>
        {(ev.guests || ev.spots !== undefined || ev.near_capacity) && (
          <p className="text-xs text-muted">{[ev.guests && `${ev.guests} registered`, ev.spots !== undefined && `${ev.spots} spots left`, ev.near_capacity && "near capacity"].filter(Boolean).join(" · ")}</p>
        )}
        <a href={safeUrl(ev.url)} target="_blank" rel="noopener noreferrer" className="mt-auto inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-[var(--ink)] px-4 text-sm font-semibold text-[var(--surface)] hover:bg-[var(--accent)] hover:text-white">
          <Ticket className="size-4" />Register on {ev.source || "Luma"}
        </a>
      </div>
    </article>
  );
}

export default function Events({ ed }: { ed: Edition }) {
  // Open on tech events: the city feeds also list social and lifestyle meetups.
  const [f, setF] = useState(() => (ed.events.some((e) => e.is_tech || e.is_hack) ? "tech" : "all"));
  const test = FILTERS.find((x) => x[0] === f)![2];
  const list = ed.events.filter(test);
  return (
    <div className="space-y-4">
      <SectionTitle title="Nairobi technology events" sub="Upcoming meetups, workshops and hackathons from Luma, Meetup and Google Developer Groups." icon={<CalendarDays />} />
      <div className="no-scrollbar -mx-1 flex gap-2 overflow-x-auto px-1 pb-1">
        {FILTERS.map(([k, l, t]) => (
          <button key={k} onClick={() => setF(k)} className={`flex-none rounded-full border px-3 py-1.5 text-[13px] font-semibold ${f === k ? "border-[var(--ink)] bg-[var(--ink)] text-[var(--surface)]" : "border-line bg-surface text-ink-2"}`}>
            {l} <span className="opacity-60">{ed.events.filter(t).length}</span>
          </button>
        ))}
      </div>
      {list.length ? <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">{list.map((e, i) => <EventCard key={e.url ?? i} ev={e} />)}</div> : <Empty>No upcoming events in this edition{f !== "all" ? " for this filter" : ""}.</Empty>}
    </div>
  );
}
