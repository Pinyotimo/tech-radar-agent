import { useCallback, useEffect, useRef, useState } from "react";
import { BellRing, X } from "lucide-react";
import { Link } from "react-router-dom";
import type { LiveQuote } from "./live";
import { num } from "./format";

/**
 * Price alerts kept in this browser only (localStorage). They are checked each time the site reads live
 * prices, which happens only while a TechWatch tab is open. Nothing is sent anywhere.
 */
export interface PriceAlert { id: string; sym: string; dir: "above" | "below"; price: number; created: string; fired?: string; firedAt?: number }

const KEY = "tw-alerts";
const EVT = "tw-alerts-change";

export function readAlerts(): PriceAlert[] {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) || "[]");
    return Array.isArray(v) ? v.filter((a) => a && typeof a.sym === "string" && typeof a.price === "number") : [];
  } catch {
    return [];
  }
}

function writeAlerts(list: PriceAlert[]) {
  localStorage.setItem(KEY, JSON.stringify(list));
  window.dispatchEvent(new Event(EVT));
}

export const activeAlerts = () => readAlerts().filter((a) => !a.fired);

export function useAlerts() {
  const [list, setList] = useState<PriceAlert[]>(() => readAlerts());
  useEffect(() => {
    const sync = () => setList(readAlerts());
    window.addEventListener(EVT, sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener(EVT, sync);
      window.removeEventListener("storage", sync);
    };
  }, []);
  const add = useCallback((a: Omit<PriceAlert, "id" | "created">) => {
    writeAlerts([...readAlerts(), { ...a, id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`, created: new Date().toISOString() }]);
  }, []);
  const remove = useCallback((id: string) => writeAlerts(readAlerts().filter((a) => a.id !== id)), []);
  const rearm = useCallback((id: string) => writeAlerts(readAlerts().map((a) => (a.id === id ? { ...a, fired: undefined, firedAt: undefined } : a))), []);
  return { list, add, remove, rearm };
}

export const notifySupported = () => typeof window !== "undefined" && "Notification" in window;

/** Fire alerts whose level the newest live prices have crossed: a browser notice (if allowed) and a toast. */
export function AlertWatcher({ quotes }: { quotes: Map<string, LiveQuote> }) {
  const [toasts, setToasts] = useState<PriceAlert[]>([]);
  const seen = useRef(new Set<string>());
  useEffect(() => {
    if (!quotes.size) return;
    const list = readAlerts();
    let changed = false;
    const fired: PriceAlert[] = [];
    for (const a of list) {
      if (a.fired) continue;
      const q = quotes.get(a.sym);
      if (!q) continue;
      const hit = a.dir === "above" ? q.price >= a.price : q.price <= a.price;
      if (!hit) continue;
      a.fired = `${num(q.price)}`;
      a.firedAt = Date.now();
      changed = true;
      fired.push(a);
    }
    if (!changed) return;
    writeAlerts(list);
    for (const a of fired) {
      if (seen.current.has(a.id)) continue;
      seen.current.add(a.id);
      const body = `${a.sym} is at KES ${a.fired}, ${a.dir} your KES ${num(a.price)} level (15 min delayed).`;
      if (notifySupported() && Notification.permission === "granted") {
        try {
          new Notification(`TechWatch alert: ${a.sym}`, { body, tag: a.id, icon: "icon-192.png" });
        } catch {
          /* some mobile browsers only allow notices from a service worker */
          navigator.serviceWorker?.ready.then((r) => r.showNotification(`TechWatch alert: ${a.sym}`, { body, tag: a.id, icon: "icon-192.png" })).catch(() => {});
        }
      }
    }
    setToasts((t) => [...t, ...fired]);
  }, [quotes]);

  if (!toasts.length) return null;
  return (
    <div className="fixed inset-x-3 bottom-3 z-50 flex flex-col items-end gap-2 sm:inset-x-auto sm:right-4" role="status" aria-live="assertive">
      {toasts.map((a) => (
        <div key={a.id} className="card flex w-full max-w-sm items-start gap-3 p-3.5 shadow-xl ring-1 ring-[var(--accent)]">
          <BellRing className="mt-0.5 size-5 flex-none text-accent" />
          <div className="min-w-0 flex-1 text-sm">
            <b>{a.sym}</b> is at KES {a.fired}, {a.dir} your KES {num(a.price)} level.
            <div className="text-xs text-muted">15 min delayed · <Link to={`/stock/${a.sym}`} className="font-semibold text-accent">Open {a.sym}</Link></div>
          </div>
          <button type="button" aria-label="Dismiss" onClick={() => setToasts((t) => t.filter((x) => x.id !== a.id))} className="rounded-md p-1 text-muted hover:bg-surface-2"><X className="size-4" /></button>
        </div>
      ))}
    </div>
  );
}
