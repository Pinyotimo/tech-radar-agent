import { useCallback, useEffect, useRef, useState } from "react";
import { BellRing, X } from "lucide-react";
import { Link } from "react-router-dom";
import type { LiveQuote } from "./live";
import { num } from "./format";
import { onStoreChange, readJson, useStored, writeJson } from "./store";

/**
 * Price alerts kept in this browser only (localStorage). They are checked each time the site reads live
 * prices, which happens only while a TechWatch tab is open. Nothing is sent anywhere.
 */
export type AlertKind = "above" | "below" | "move";
/** `price` is a KES level for "above" and "below", and a percentage for "move" (either direction). */
export interface PriceAlert { id: string; sym: string; dir: AlertKind; price: number; created: string; fired?: string; firedAt?: number }
/** One line of the history: kept even after its alert is deleted or set again. */
export interface AlertEvent { id: string; sym: string; text: string; at: number }

const KEY = "tw-alerts";
const LOG = "tw-alert-log";
const SEEN = "tw-alerts-seen";
const LOG_MAX = 50;

const list = <T,>(key: string, ok: (v: T) => boolean): T[] => {
  const v = readJson(key);
  return Array.isArray(v) ? (v as T[]).filter((x) => !!x && ok(x)) : [];
};
export const readAlerts = () => list<PriceAlert>(KEY, (a) => typeof a.sym === "string" && typeof a.price === "number");
const readLog = () => list<AlertEvent>(LOG, (e) => typeof e.sym === "string" && typeof e.text === "string" && typeof e.at === "number");
const readUnseen = () => {
  const seen = Number(readJson(SEEN)) || 0;
  return readLog().filter((e) => e.at > seen).length;
};

export const activeAlerts = () => readAlerts().filter((a) => !a.fired);

export const describeAlert = (a: Pick<PriceAlert, "dir" | "price">) =>
  a.dir === "move" ? `moves ${a.price}% or more in a day` : `${a.dir} KES ${num(a.price)}`;

/** Today's date in Nairobi (UTC+3). */
const nairobiToday = () => new Date(Date.now() + 3 * 3600_000).toISOString().slice(0, 10);

/** Whether a quote satisfies an alert. A percentage move counts only for today's trading. */
export function alertMet(a: Pick<PriceAlert, "dir" | "price">, q?: LiveQuote) {
  if (!q) return false;
  if (a.dir === "move") return q.pct !== undefined && q.tradeDay === nairobiToday() && Math.abs(q.pct) >= a.price;
  return a.dir === "above" ? q.price >= a.price : q.price <= a.price;
}

export function useAlerts() {
  const alerts = useStored(readAlerts);
  const add = useCallback((a: Pick<PriceAlert, "sym" | "dir" | "price">) => {
    writeJson(KEY, [...readAlerts(), { ...a, id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`, created: new Date().toISOString() }]);
  }, []);
  const remove = useCallback((id: string) => writeJson(KEY, readAlerts().filter((a) => a.id !== id)), []);
  const rearm = useCallback((id: string) => writeJson(KEY, readAlerts().map((a) => (a.id === id ? { ...a, fired: undefined, firedAt: undefined } : a))), []);
  return { list: alerts, add, remove, rearm };
}

export function useAlertLog() {
  const log = useStored(readLog);
  const unseen = useStored(readUnseen);
  const markSeen = useCallback(() => {
    if (readUnseen()) writeJson(SEEN, Date.now());
  }, []);
  const clear = useCallback(() => writeJson(LOG, []), []);
  return { log, unseen, markSeen, clear };
}

export const notifySupported = () => typeof window !== "undefined" && "Notification" in window;

function notify(e: AlertEvent) {
  if (!notifySupported() || Notification.permission !== "granted") return;
  const title = `TechWatch alert: ${e.sym}`;
  const opts = { body: `${e.text} (15 min delayed)`, tag: e.id, icon: "icon-192.png" };
  try {
    new Notification(title, opts);
  } catch {
    /* some mobile browsers only allow notices from a service worker */
    navigator.serviceWorker?.ready.then((r) => r.showNotification(title, opts)).catch(() => {});
  }
}

/** Fire alerts the newest live prices satisfy: a history line, a browser notice (if allowed) and a toast. */
export function AlertWatcher({ quotes }: { quotes: Map<string, LiveQuote> }) {
  const [toasts, setToasts] = useState<AlertEvent[]>([]);
  const latest = useRef(quotes);

  const check = useCallback(() => {
    const alerts = readAlerts();
    const fired: AlertEvent[] = [];
    for (const a of alerts) {
      const q = latest.current.get(a.sym);
      if (a.fired || !q || !alertMet(a, q)) continue;
      a.fired = a.dir === "move" ? `${q.pct! > 0 ? "+" : ""}${q.pct!.toFixed(2)}%` : `KES ${num(q.price)}`;
      a.firedAt = Date.now();
      const text = a.dir === "move"
        ? `${a.sym} moved ${a.fired} today, past your ${a.price}% level. Now KES ${num(q.price)}.`
        : `${a.sym} is at ${a.fired}, ${a.dir} your KES ${num(a.price)} level.`;
      fired.push({ id: `${a.id}-${a.firedAt}`, sym: a.sym, text, at: a.firedAt });
    }
    if (!fired.length) return;
    writeJson(KEY, alerts); // before the history, so a second check finds nothing left to fire
    writeJson(LOG, [...fired, ...readLog()].slice(0, LOG_MAX));
    fired.forEach(notify);
    setToasts((t) => [...t, ...fired]);
  }, []);

  useEffect(() => {
    latest.current = quotes;
    check();
  }, [quotes, check]);
  // A newly added alert is checked straight away, not at the next price refresh.
  useEffect(() => onStoreChange(check), [check]);

  if (!toasts.length) return null;
  return (
    <div className="fixed inset-x-3 bottom-3 z-50 flex max-h-[60dvh] flex-col items-end gap-2 overflow-y-auto sm:inset-x-auto sm:right-4" role="status" aria-live="assertive">
      {toasts.map((e) => (
        <div key={e.id} className="card flex w-full max-w-sm flex-none items-start gap-3 p-3.5 shadow-xl ring-1 ring-[var(--accent)]">
          <BellRing className="mt-0.5 size-5 flex-none text-accent" />
          <div className="min-w-0 flex-1 text-sm">
            {e.text}
            <div className="text-xs text-muted">15 min delayed · <Link to="/alerts" className="font-semibold text-accent">All alerts</Link> · <Link to={`/stock/${e.sym}`} className="font-semibold text-accent">Open {e.sym}</Link></div>
          </div>
          <button type="button" aria-label="Dismiss" onClick={() => setToasts((t) => t.filter((x) => x.id !== e.id))} className="rounded-md p-1 text-muted hover:bg-surface-2"><X className="size-4" /></button>
        </div>
      ))}
    </div>
  );
}
