// Three finance themes. Each family has a light and a dark version; the CSS variables for every
// version live in index.css under [data-theme="<family>-<light|dark>"].

export type Mode = "light" | "dark" | "system";
export type Family = { id: string; name: string; note: string; light: [string, string, string]; dark: [string, string, string] };

export const FAMILIES: Family[] = [
  { id: "classic", name: "Classic", note: "Clean navy and blue, the default", light: ["#f7f9fc", "#142238", "#2563eb"], dark: ["#0b1120", "#101827", "#60a5fa"] },
  { id: "gold", name: "Gold reserve", note: "Charcoal and gold, private-bank feel", light: ["#fbf8f1", "#1a1712", "#a67c00"], dark: ["#0f1115", "#181b22", "#d4af37"] },
  { id: "bull", name: "Emerald", note: "Money green, calm and bright", light: ["#f2fbf6", "#064e3b", "#059669"], dark: ["#04140d", "#0a2117", "#34d399"] },
];

export const MODES: { id: Mode; label: string }[] = [
  { id: "light", label: "Light" },
  { id: "dark", label: "Dark" },
  { id: "system", label: "System" },
];

/** Themes removed in the three-theme cleanup, mapped to their closest kept theme. */
export const RETIRED: Record<string, string> = { terminal: "gold", ledger: "bull", bluechip: "classic" };

export const familyById = (id: string | null) => FAMILIES.find((f) => f.id === id) ?? FAMILIES[0];

export function savedChoice(): { family: string; mode: Mode } {
  let family = "classic";
  let mode: Mode = "system";
  try {
    const f = localStorage.getItem("tw-family");
    const m = localStorage.getItem("tw-mode");
    const old = localStorage.getItem("tw-theme"); // earlier versions stored "light" / "dark"
    const g = f && (RETIRED[f] ?? f);
    if (g && FAMILIES.some((x) => x.id === g)) family = g;
    if (m === "light" || m === "dark" || m === "system") mode = m;
    else if (old === "light" || old === "dark") mode = old;
  } catch {
    /* storage unavailable */
  }
  return { family, mode };
}

export type ChartColors = {
  up: string; down: string; flat: string; grid: string; axis: string; ink: string;
  blue: string; amber: string; band: string; surface: string; series: string[];
};

/** Chart colours read from the active theme's CSS variables, so Recharts follows the theme. */
export function readChartColors(): ChartColors {
  const cs = getComputedStyle(document.documentElement);
  const v = (n: string, d: string) => cs.getPropertyValue(n).trim() || d;
  const accent = v("--accent", "#2563eb");
  return {
    up: v("--up", "#16a36a"), down: v("--down", "#e05252"), flat: v("--flat", "#94a3b8"),
    grid: v("--border", "#dce4ef"), axis: v("--muted", "#64748b"), ink: v("--ink", "#0f172a"),
    blue: accent, amber: v("--avg", "#f59e0b"), band: `color-mix(in srgb, ${accent} 20%, transparent)`, surface: v("--surface", "#ffffff"),
    series: [1, 2, 3, 4, 5].map((n) => v(`--series-${n}`, accent)),
  };
}
