import { useEffect, useState } from "react";

export function useTheme() {
  const [dark, setDark] = useState(() => document.documentElement.classList.contains("dark"));
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    try {
      localStorage.setItem("tw-theme", dark ? "dark" : "light");
    } catch {
      /* storage unavailable */
    }
  }, [dark]);
  return { dark, toggle: () => setDark((d) => !d) };
}

// Chart colours read from CSS variables so Recharts follows the light/dark theme.
export function useChartColors(dark: boolean) {
  return dark
    ? { up: "#22C55E", down: "#F87171", flat: "#64748B", grid: "#1F2A40", axis: "#94A3B8", ink: "#E5E9F0", blue: "#60A5FA", amber: "#FBBF24", band: "rgba(96,165,250,0.22)", surface: "#101827" }
    : { up: "#16A36A", down: "#E05252", flat: "#94A3B8", grid: "#DCE4EF", axis: "#64748B", ink: "#0F172A", blue: "#2563EB", amber: "#F59E0B", band: "rgba(37,99,235,0.16)", surface: "#FFFFFF" };
}
