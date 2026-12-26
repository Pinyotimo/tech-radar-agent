import { useMemo, useState } from "react";
import { Newspaper, Search, Sparkles } from "lucide-react";
import type { Edition } from "../lib/types";
import { DESKS, deskColor } from "../lib/format";
import { Card, Chip, Empty, SectionTitle } from "../components/ui";
import NewsCard from "../components/NewsCard";

export default function News({ ed }: { ed: Edition }) {
  const desks = useMemo(() => {
    const present = Array.from(new Set(ed.news.map((n) => n.desk)));
    return [...DESKS.filter((d) => present.includes(d)), ...present.filter((d) => !DESKS.includes(d))];
  }, [ed.news]);
  const [desk, setDesk] = useState("All");
  const [q, setQ] = useState("");
  const [only, setOnly] = useState<"" | "ai" | "dev" | "high">("");
  const items = ed.news.filter((n) =>
    (desk === "All" || n.desk === desk) &&
    (!only || (only === "ai" ? n.is_ai : only === "dev" ? n.is_dev : n.flags?.includes("high"))) &&
    (!q || `${n.title} ${n.summary ?? ""} ${n.source ?? ""}`.toLowerCase().includes(q.toLowerCase())),
  );
  const takes = desk === "All" ? [] : ed.news_take[desk] || [];
  const btn = (on: boolean) => `flex-none rounded-full border px-3 py-1.5 text-[13px] font-semibold transition ${on ? "border-[var(--ink)] bg-[var(--ink)] text-[var(--surface)]" : "border-line bg-surface text-ink-2 hover:border-[var(--accent)]"}`;
  return (
    <div className="space-y-4">
      <SectionTitle title="Technology & market news" sub={`${ed.news.length} stories ranked by impact, recency and relevance to Nairobi.`} icon={<Newspaper />} />
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="no-scrollbar -mx-1 flex gap-2 overflow-x-auto px-1 pb-1">
          {["All", ...desks].map((d) => (
            <button key={d} onClick={() => setDesk(d)} className={btn(desk === d)}>
              {d !== "All" && <i className="mr-1.5 inline-block size-2 rounded-full" style={{ background: deskColor(d) }} />}
              {d} <span className="opacity-60">{d === "All" ? ed.news.length : ed.news.filter((n) => n.desk === d).length}</span>
            </button>
          ))}
        </div>
        <label className="flex min-w-0 items-center gap-2 rounded-xl border border-line bg-surface px-3 py-2 lg:w-72">
          <Search className="size-4 text-muted" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search stories" className="w-full bg-transparent text-base outline-none sm:text-sm" aria-label="Search stories" />
        </label>
      </div>
      <div className="flex flex-wrap gap-2">
        {([["", "Everything"], ["high", "High priority"], ["ai", "AI"], ["dev", "Developer"]] as const).map(([k, l]) => (
          <button key={k} onClick={() => setOnly(k)} className={btn(only === k)}>{l}</button>
        ))}
      </div>
      {takes.length > 0 && (
        <Card title={`${desk}: takeaways`} icon={<Sparkles />} right={<Chip kind="ai">AI analysis</Chip>}>
          <ul className="list-disc space-y-1 pl-5 text-sm text-ink-2">{takes.map((t, i) => <li key={i}>{t}</li>)}</ul>
        </Card>
      )}
      {items.length ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{items.map((n) => <NewsCard key={n.url ?? n.title} it={n} />)}</div>
      ) : <Empty>No stories match this filter.</Empty>}
    </div>
  );
}
