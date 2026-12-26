import { CircleCheck, CircleX, Info, PlugZap } from "lucide-react";
import type { Edition } from "../lib/types";
import { Card, Chip, SectionTitle } from "../components/ui";

export default function Sources({ ed }: { ed: Edition }) {
  return (
    <div className="space-y-4">
      <SectionTitle title="Sources & method" sub="Where each number comes from, which sources answered this run, and how to read the site." icon={<Info />} />
      <Card title="Data sources this run">
        <ul className="grid gap-x-6 sm:grid-cols-2">
          {ed.status.map((s) => (
            <li key={s.name} className="flex gap-2 border-t border-line py-2 text-[13.5px] first:border-0 sm:[&:nth-child(2)]:border-0">
              {s.ok ? <CircleCheck className="size-4 flex-none text-up" /> : s.ok === false ? <CircleX className="size-4 flex-none text-down" /> : <PlugZap className="size-4 flex-none text-muted" />}
              <div><b>{s.name}</b><div className="text-xs text-muted">{s.detail}</div></div>
            </li>
          ))}
        </ul>
      </Card>
      <Card title="How to read this site">
        <ul className="space-y-2.5 text-sm text-ink-2">
          <li><Chip kind="up">Market data</Chip> Prices, closes and yields from the named sources, end-of-day or delayed; stale rows are marked.</li>
          <li><Chip kind="ai">AI analysis</Chip> Model-written summaries and interpretation, not facts. If the model was unavailable, data is shown without commentary.</li>
          <li><Chip kind="amber">Estimates</Chip> Signals and 5-day ranges are simple rules applied to past closes and headlines. They are not investment advice and their track record is shown next to them.</li>
          <li><Chip>Community</Chip> Reddit posts are opinions, not verified facts.</li>
        </ul>
        <p className="mt-3 text-xs text-muted">Generated {new Date(ed.meta.generated).toLocaleString("en-GB", { timeZone: "Africa/Nairobi" })} EAT · AI by {ed.meta.model || "n/a"} · personal holdings and private activity are never published here.</p>
      </Card>
    </div>
  );
}
