import { Clock, Flame, Sparkles, Zap, Banknote } from "lucide-react";
import type { NewsItem } from "../lib/types";
import { ago, deskColor } from "../lib/format";
import { Chip, ReadMore } from "./ui";
import { ToneChip } from "../charts/Bits";

const FLAG: Record<string, [string, string, typeof Zap]> = {
  breaking: ["down", "Breaking", Zap],
  high: ["amber", "High priority", Flame],
  funding: ["amber", "Funding / M&A", Banknote],
};

export default function NewsCard({ it, featured = false }: { it: NewsItem; featured?: boolean }) {
  const color = deskColor(it.desk);
  return (
    <article
      className={`card flex min-w-0 flex-col gap-2 p-4 transition hover:-translate-y-0.5 ${featured ? "sm:col-span-2 sm:p-6" : ""}`}
      style={{ borderTop: `3px solid ${color}` }}
    >
      <div className="flex flex-wrap gap-1.5">
        <span className="chip" style={{ background: `color-mix(in srgb, ${color} 14%, transparent)`, color: "var(--ink-2)" }}>{it.desk}</span>
        {(it.flags || []).map((f) => {
          const [k, label, Icon] = FLAG[f] ?? ["", f, Zap];
          return <Chip key={f} kind={k}><Icon className="size-3" />{label}</Chip>;
        })}
        {it.desk === "NSE & Kenya Markets" && it.sentiment !== undefined && <ToneChip s={it.sentiment} />}
      </div>
      <h3 className={`font-bold leading-snug text-ink ${featured ? "text-xl sm:text-2xl" : "text-base"}`}>
        <a href={it.url} target="_blank" rel="noopener noreferrer" className="hover:text-accent">{it.title}</a>
      </h3>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
        <b className="text-ink-2">{it.source || it.desk}</b>
        <span className="inline-flex items-center gap-1"><Clock className="size-3" />{ago(it.published)}</span>
        {it.impact && <span>Impact: {it.impact}</span>}
      </div>
      {it.summary && <p className={`text-sm text-ink-2 ${featured ? "line-clamp-6" : "line-clamp-3"}`}>{it.summary}</p>}
      {it.why && (
        <div className="rounded-xl bg-surface-2 p-3 text-[13.5px] text-ink-2">
          <Chip kind="ai"><Sparkles className="size-3" />AI note</Chip>
          <p className="mt-1.5"><b>Why it matters:</b> {it.why}</p>
        </div>
      )}
      <div className="mt-auto pt-1"><ReadMore href={it.url} /></div>
    </article>
  );
}
