import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Radio } from "lucide-react";
import { useArchive } from "./data";
import { AlertWatcher, activeAlerts } from "./alerts";
import type { Quote } from "./types";

/**
 * Live NSE prices read by the visitor's browser, so the site stays current between agent runs.
 * Source: TradingView's public scanner, which allows this site's origin (CORS) and needs no key.
 * Prices are 15 minutes delayed. A plain-text body keeps the request "simple" (no preflight).
 * On any failure the pages keep the edition's stored closes.
 */
const SCANNER = "https://scanner.tradingview.com/kenya/scan";
const COLUMNS = ["description", "close", "change", "volume", "time", "update_mode", "open", "high", "low",
  "Perf.W", "Perf.1M", "Perf.3M", "Perf.6M", "Perf.YTD", "Perf.Y", "Perf.5Y", "Perf.All"] as const;
export const PERF_KEYS = ["1W", "1M", "3M", "6M", "YTD", "1Y", "5Y", "All"] as const;
export type PerfKey = (typeof PERF_KEYS)[number];
const OPEN_POLL_MS = 60_000;          // while the exchange trades
const CLOSED_POLL_MS = 30 * 60_000;   // outside trading hours, in case of a late correction
const TICKER = /^[A-Z0-9]{2,10}$/;

export interface LiveQuote {
  sym: string; name?: string; price: number; pct?: number; volume?: number; tradeDay?: string;
  open?: number; high?: number; low?: number;
  perf: Partial<Record<PerfKey, number>>;   // % change over each range, from TradingView
}
const fin = (v: unknown) => (typeof v === "number" && Number.isFinite(v) ? v : undefined);
export type LiveStatus = "loading" | "live" | "closed" | "error";

interface LiveState {
  quotes: Map<string, LiveQuote>;
  status: LiveStatus;
  updated?: Date;        // when this browser last got prices
  tradeDay?: string;     // YYYY-MM-DD of the latest session in the data
  delayMin?: number;
  latestDate?: string;   // newest edition date: live figures apply to it only
  refresh: () => void;
}

const Ctx = createContext<LiveState>({ quotes: new Map(), status: "loading", refresh: () => {} });

/** Nairobi wall-clock parts (EAT, UTC+3, no daylight saving). */
function eat(now = new Date()) {
  const t = new Date(now.getTime() + 3 * 3600_000);
  return { day: t.getUTCDay(), mins: t.getUTCHours() * 60 + t.getUTCMinutes(), date: t.toISOString().slice(0, 10) };
}

/** NSE trades 09:30 to 15:00 EAT on weekdays (pre-open from 09:00); allow the 15-minute delay to land. */
export function marketOpen(now = new Date()) {
  const { day, mins } = eat(now);
  return day >= 1 && day <= 5 && mins >= 9 * 60 && mins <= 15 * 60 + 20;
}

export async function fetchLive(signal?: AbortSignal) {
  const r = await fetch(SCANNER, {
    method: "POST",
    signal,
    cache: "no-store",
    credentials: "omit",
    headers: { "Content-Type": "text/plain;charset=UTF-8" },
    body: JSON.stringify({ filter: [], range: [0, 200], columns: COLUMNS }),
  });
  if (!r.ok) throw new Error(`${r.status}`);
  const json = (await r.json()) as { data?: { s: string; d: unknown[] }[] };
  const quotes = new Map<string, LiveQuote>();
  let tradeTs = 0;
  let delay: number | undefined;
  for (const row of json.data ?? []) {
    const sym = row.s.split(":").pop() ?? "";
    const [name, close, change, volume, time, mode, open, high, low, ...perfVals] = row.d as [string, number, number, number, number, string, number, number, number, ...number[]];
    if (!TICKER.test(sym) || typeof close !== "number" || !(close > 0)) continue;
    const tradeDay = typeof time === "number" ? new Date((time + 3 * 3600) * 1000).toISOString().slice(0, 10) : undefined;
    if (typeof time === "number") tradeTs = Math.max(tradeTs, time);
    const m = /delayed_streaming_(\d+)/.exec(mode ?? "");
    if (m) delay = Math.round(Number(m[1]) / 60);
    const perf: LiveQuote["perf"] = {};
    PERF_KEYS.forEach((k, i) => { const v = fin(perfVals[i]); if (v !== undefined) perf[k] = v; });
    quotes.set(sym, { sym, name: typeof name === "string" ? name : undefined, price: close,
      pct: fin(change), volume: fin(volume), tradeDay, open: fin(open), high: fin(high), low: fin(low), perf });
  }
  if (quotes.size < 10) throw new Error("too few prices");
  return { quotes, tradeDay: tradeTs ? new Date((tradeTs + 3 * 3600) * 1000).toISOString().slice(0, 10) : undefined, delay };
}

export function LiveProvider({ children }: { children: ReactNode }) {
  const { data } = useArchive();
  const latestDate = data?.editions[data.editions.length - 1]?.date;
  const [state, setState] = useState<Omit<LiveState, "latestDate" | "refresh">>({ quotes: new Map(), status: "loading" });
  const [tick, setTick] = useState(0);
  const timer = useRef<number | undefined>(undefined);

  const refresh = useCallback(() => setTick((t) => t + 1), []);

  useEffect(() => {
    const ctrl = new AbortController();
    let cancelled = false;
    const run = async () => {
      // A hidden tab keeps checking only when it has price alerts waiting.
      if (document.visibilityState === "hidden" && !activeAlerts().length) return;
      try {
        const res = await fetchLive(ctrl.signal);
        if (cancelled) return;
        const open = marketOpen() && res.tradeDay === eat().date;
        setState({ quotes: res.quotes, status: open ? "live" : "closed", updated: new Date(), tradeDay: res.tradeDay, delayMin: res.delay });
      } catch {
        if (!cancelled) setState((s) => ({ ...s, status: s.quotes.size ? s.status : "error" }));
      }
    };
    run();
    const schedule = () => {
      window.clearTimeout(timer.current);
      timer.current = window.setTimeout(() => { run().finally(schedule); }, marketOpen() ? OPEN_POLL_MS : CLOSED_POLL_MS);
    };
    schedule();
    const onVisible = () => { if (document.visibilityState === "visible") run(); };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      cancelled = true;
      ctrl.abort();
      window.clearTimeout(timer.current);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [tick]);

  const value = useMemo(() => ({ ...state, latestDate, refresh }), [state, latestDate, refresh]);
  return (
    <Ctx.Provider value={value}>
      {children}
      <AlertWatcher quotes={state.quotes} />
    </Ctx.Provider>
  );
}

/**
 * Live prices for an edition. Only the newest edition gets them (an older day page keeps that
 * day's figures), and only once a fetch has worked.
 */
export function useLive(editionDate?: string) {
  const s = useContext(Ctx);
  const applies = !!editionDate && editionDate === s.latestDate && s.quotes.size > 0;
  const get = useCallback((sym: string) => (applies ? s.quotes.get(sym) : undefined), [applies, s.quotes]);
  return { ...s, applies, get };
}

/** Every live quote, whichever page asks (the stock pages are not tied to an edition). */
export function useLiveAll() {
  return useContext(Ctx);
}

/** Overlay live price, change and volume onto a stored quote, keeping its history. */
export function withLive<T extends Quote>(q: T, live?: LiveQuote): T {
  if (!live) return q;
  return { ...q, price: live.price, pct: live.pct ?? q.pct, volume: live.volume ?? q.volume, fresh: true };
}

const hm = (d: Date) => d.toLocaleTimeString("en-KE", { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Africa/Nairobi" });
const dayName = (iso: string) => new Date(`${iso}T12:00:00Z`).toLocaleDateString("en-KE", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });

/** Small status line: live with delay and time, market closed with last session, or fallback. */
export function LiveBadge({ editionDate, className = "" }: { editionDate?: string; className?: string }) {
  const s = useLive(editionDate);
  if (!editionDate || editionDate !== s.latestDate) return null;
  let text: string;
  let dot = "bg-[var(--flat)]";
  if (s.status === "loading") text = "Checking live NSE prices…";
  else if (s.status === "error" || !s.updated) text = "Live prices unavailable, showing the edition's closes";
  else if (s.status === "live") {
    dot = "bg-[var(--up)] animate-pulse";
    text = `Live · ${s.delayMin ?? 15} min delayed · updated ${hm(s.updated)} EAT`;
  } else text = `Market closed · last session ${s.tradeDay ? dayName(s.tradeDay) : "n/a"} · checked ${hm(s.updated)} EAT`;
  return (
    <span className={`inline-flex items-center gap-1.5 text-xs text-muted ${className}`} role="status" aria-live="polite">
      <Radio className="size-3.5" aria-hidden />
      <span className={`size-1.5 rounded-full ${dot}`} aria-hidden />
      {text}
    </span>
  );
}
