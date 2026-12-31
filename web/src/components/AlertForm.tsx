import { useState } from "react";
import { Bell, BellRing, Star, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { alertMet, describeAlert, notifySupported, useAlerts, type AlertKind, type PriceAlert } from "../lib/alerts";
import { useLiveAll } from "../lib/live";
import { isNum, num } from "../lib/format";
import { useWatchlist } from "../lib/watchlist";
import { cn } from "@/lib/utils";

/** Add or remove a counter from the visitor's own watchlist. */
export function WatchStar({ sym, label, className }: { sym: string; label?: boolean; className?: string }) {
  const { has, toggle } = useWatchlist();
  const on = has(sym);
  return (
    <button type="button" onClick={() => toggle(sym)} aria-pressed={on} aria-label={`${sym} in your watchlist`}
      className={cn("inline-flex items-center gap-1.5 rounded-lg p-1.5 text-xs font-semibold hover:bg-surface-2", on ? "text-accent" : "text-muted", className)}>
      <Star className={cn("size-4", on && "fill-current")} />{label && (on ? "In your watchlist" : "Add to watchlist")}
    </button>
  );
}

export function NotifyPrompt({ className }: { className?: string }) {
  const [perm, setPerm] = useState(notifySupported() ? Notification.permission : "denied");
  if (!notifySupported() || perm === "granted") return null;
  return (
    <p className={cn("text-xs text-muted", className)}>
      {perm === "denied" ? "Notifications are blocked for this site in your browser settings, so alerts show only on the page." : (
        <>Alerts show on the page. <button type="button" className="font-semibold text-accent" onClick={() => Notification.requestPermission().then(setPerm)}>Allow notifications</button> to get a notice even in another tab.</>
      )}
    </p>
  );
}

/** One alert with its state, and buttons to set it again or delete it. */
export function AlertRow({ a, children }: { a: PriceAlert; children?: React.ReactNode }) {
  const { remove, rearm } = useAlerts();
  return (
    <li className="flex items-center justify-between gap-2 py-2">
      <span className="flex min-w-0 flex-wrap items-center gap-x-2">
        {a.fired ? <BellRing className="size-4 text-up" /> : <Bell className="size-4 text-muted" />}
        {children}
        <span>{describeAlert(a)}</span>
        {a.fired && <span className="text-xs text-up">hit at {a.fired}</span>}
      </span>
      <span className="flex flex-none gap-1">
        {a.fired && <button type="button" onClick={() => rearm(a.id)} className="rounded-md px-2 py-1 text-xs font-semibold text-accent hover:bg-surface-2">Set again</button>}
        <button type="button" onClick={() => remove(a.id)} aria-label={`Delete ${a.sym} alert`} className="rounded-md p-1.5 text-muted hover:bg-surface-2"><Trash2 className="size-4" /></button>
      </span>
    </li>
  );
}

export default function AlertForm({ sym, price }: { sym: string; price?: number }) {
  const { add } = useAlerts();
  const q = useLiveAll().quotes.get(sym);
  const [dir, setDir] = useState<AlertKind>("above");
  const [val, setVal] = useState("");
  const move = dir === "move";
  const level = Math.round(Number(val) * 100) / 100;
  const ok = Number.isFinite(level) && level > 0;
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!ok) return;
    add({ sym, dir, price: level });
    setVal("");
  };
  return (
    <form onSubmit={submit} className="text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <span>Tell me when {sym}</span>
        <select value={dir} onChange={(e) => { setDir(e.target.value as AlertKind); setVal(""); }} aria-label="Alert type" className="rounded-lg border border-line bg-surface px-2 py-1.5">
          <option value="above">goes above</option>
          <option value="below">goes below</option>
          <option value="move">moves in a day by</option>
        </select>
        <label className="flex items-center gap-1 rounded-lg border border-line bg-surface px-2 py-1.5">
          {!move && "KES"}
          <input inputMode="decimal" value={val} onChange={(e) => setVal(e.target.value.replace(/[^0-9.]/g, ""))}
            placeholder={move ? "3" : isNum(price) ? num(price) : "price"} aria-label={move ? "Daily move in percent" : "Alert price"} className="w-20 bg-transparent font-mono outline-none" />
          {move && "%"}
        </label>
        <Button type="submit" size="sm" disabled={!ok}>Add alert</Button>
      </div>
      {ok && alertMet({ dir, price: level }, q) && (
        <p className="mt-2 text-xs font-semibold text-[var(--accent)]" role="status">
          {sym} already meets this ({move ? "today's move is past that" : `it is at KES ${num(q!.price)}`}), so the alert will go off as soon as you add it.
        </p>
      )}
    </form>
  );
}
