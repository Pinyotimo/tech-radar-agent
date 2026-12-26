// Finance themes. Each family has a light and a dark version; the CSS variables for every
// version live in index.css under [data-theme="<family>-<light|dark>"].

export type Mode = "light" | "dark" | "system";
export type Family = { id: string; name: string; note: string; light: [string, string, string]; dark: [string, string, string] };

export const FAMILIES: Family[] = [
  { id: "classic", name: "Classic", note: "Navy and blue dashboard", light: ["#f7f9fc", "#142238", "#2563eb"], dark: ["#0b1120", "#101827", "#60a5fa"] },
  { id: "terminal", name: "Trading terminal", note: "Amber type, bright ticks", light: ["#fffaf0", "#1a1407", "#b45309"], dark: ["#050505", "#111111", "#ffb000"] },
  { id: "ledger", name: "Ledger", note: "Accountant's paper and green ink", light: ["#f6f1e4", "#1f3a2b", "#1f6f43"], dark: ["#10150f", "#171f16", "#7cc489"] },
  { id: "gold", name: "Gold reserve", note: "Private-bank charcoal and gold", light: ["#fbf8f1", "#1a1712", "#a67c00"], dark: ["#0f1115", "#181b22", "#d4af37"] },
  { id: "bull", name: "Bull market", note: "Emerald, money green", light: ["#f2fbf6", "#064e3b", "#059669"], dark: ["#04140d", "#0a2117", "#34d399"] },
  { id: "bluechip", name: "Blue chip", note: "Corporate blue", light: ["#f3f6fb", "#0b2a5b", "#1d4ed8"], dark: ["#08142b", "#0d1d3a", "#60a5fa"] },
];

export const MODES: { id: Mode; label: string }[] = [
  { id: "light", label: "Light" },
  { id: "dark", label: "Dark" },
  { id: "system", label: "System" },
];

export const familyById = (id: string | null) => FAMILIES.find((f) => f.id === id) ?? FAMILIES[0];

export function savedChoice(): { family: string; mode: Mode } {
  let family = "classic";
  let mode: Mode = "system";
  try {
    const f = localStorage.getItem("tw-family");
    const m = localStorage.getItem("tw-mode");
    const old = localStorage.getItem("tw-theme"); // earlier versions stored "light" / "dark"
    if (f && FAMILIES.some((x) => x.id === f)) family = f;
    if (m === "light" || m === "dark" || m === "system") mode = m;
    else if (old === "light" || old === "dark") mode = old;
  } catch {
    /* storage unavailable */
  }
  return { family, mode };
}

export type ChartColors = {
  up: string; down: string; flat: string; grid: string; axis: string; ink: string;
  blue: string; amber: string; band: string; surface: string;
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
  };
}
