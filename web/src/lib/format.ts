export const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

export const pct = (v?: number | null, digits = 2) => (isNum(v) ? `${v > 0 ? "+" : ""}${v.toFixed(digits)}%` : "n/a");
export const num = (v?: number | null, digits = 2) =>
  isNum(v) ? v.toLocaleString("en-KE", { minimumFractionDigits: digits, maximumFractionDigits: digits }) : "n/a";
export const kes = (v?: number | null) => (isNum(v) ? `KES ${num(v)}` : "n/a");
export const compact = (v?: number | null) =>
  isNum(v) ? Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 }).format(v) : "n/a";

export const tone = (v?: number | null) => (!isNum(v) || v === 0 ? "flat" : v > 0 ? "up" : "down");
export const toneText = (v?: number | null) =>
  tone(v) === "up" ? "text-up" : tone(v) === "down" ? "text-down" : "text-muted";

export const signalTone = (score?: number | null) => (!isNum(score) ? "flat" : score >= 25 ? "up" : score <= -25 ? "down" : "flat");

export const sentiment = (s?: number | null) =>
  !isNum(s) ? "n/a" : s >= 0.15 ? "positive" : s <= -0.15 ? "negative" : "neutral";

// Dates: "2026-12-26" is a calendar day in Nairobi, so parse at noon to avoid UTC shifts.
export const day = (iso: string) => new Date(iso.length <= 10 ? `${iso}T12:00:00` : iso);
export const fmtDay = (iso: string, opts: Intl.DateTimeFormatOptions = { day: "numeric", month: "short" }) =>
  day(iso).toLocaleDateString("en-GB", opts);
export const fmtLong = (iso: string) =>
  day(iso).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric" });

export function ago(iso?: string, now = new Date()) {
  if (!iso) return "time unknown";
  const t = new Date(iso);
  if (Number.isNaN(t.getTime())) return "time unknown";
  const s = (now.getTime() - t.getTime()) / 1000;
  if (s < 0) return fmtDay(iso);
  if (s < 3600) return `${Math.max(1, Math.round(s / 60))}m ago`;
  if (s < 86400) return `${Math.round(s / 3600)}h ago`;
  if (s < 7 * 86400) return `${Math.round(s / 86400)}d ago`;
  return fmtDay(iso, { day: "numeric", month: "short", year: "numeric" });
}

export const DESKS = ["Tech Giants", "DevOps & Cloud", "Cybersecurity", "Fintech", "Kenya Tech & Events", "NSE & Kenya Markets", "Markets & social"];
export const DESK_COLOR: Record<string, string> = {
  "Tech Giants": "#2563EB",
  "DevOps & Cloud": "#0D9488",
  Cybersecurity: "#7C3AED",
  Fintech: "#D97706",
  "Kenya Tech & Events": "#DB2777",
  "NSE & Kenya Markets": "#0F766E",
  "Markets & social": "#0891B2",
};
export const deskColor = (d: string) => DESK_COLOR[d] ?? "#64748B";

/** Only http(s) links from feeds reach an href, so a feed can't slip in a javascript: or data: URL. */
export function safeUrl(u?: string | null): string | undefined {
  if (!u) return undefined;
  try {
    const p = new URL(u);
    return p.protocol === "https:" || p.protocol === "http:" ? p.href : undefined;
  } catch {
    return undefined;
  }
}
