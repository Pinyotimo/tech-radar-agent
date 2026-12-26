import { MessagesSquare } from "lucide-react";
import type { Edition } from "../lib/types";
import { Card, Empty, Out, SectionTitle } from "../components/ui";

export default function Community({ ed }: { ed: Edition }) {
  const subs = Object.entries(ed.reddit || {}).filter(([, p]) => p.length);
  return (
    <div className="space-y-4">
      <SectionTitle title="Reddit & community" sub="What developers are discussing. Opinions, not verified facts or advice." icon={<MessagesSquare />} />
      {subs.length ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {subs.map(([label, posts]) => (
            <Card key={label} title={label} icon={<MessagesSquare />}>
              <ul className="divide-y divide-[var(--border)]">
                {posts.slice(0, 8).map((p, i) => (
                  <li key={i} className="py-2 text-[13.5px]">
                    <Out href={p.url} className="font-medium text-ink">{p.title}</Out>
                    {p.comments ? <span className="text-xs text-muted"> · {p.comments} comments</span> : null}
                  </li>
                ))}
              </ul>
            </Card>
          ))}
        </div>
      ) : <Empty>Reddit did not return posts for this edition.</Empty>}
    </div>
  );
}
