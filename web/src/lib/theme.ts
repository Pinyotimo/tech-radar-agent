import { useEffect, useState } from "react";
import { familyById, readChartColors, savedChoice, type ChartColors, type Mode } from "./themes";

const prefersDark = () => typeof matchMedia === "function" && matchMedia("(prefers-color-scheme: dark)").matches;

export function useTheme() {
  const [{ family, mode }, setChoice] = useState(savedChoice);
  const [sysDark, setSysDark] = useState(prefersDark);
  const [colors, setColors] = useState<ChartColors>(() => readChartColors());

  useEffect(() => {
    if (typeof matchMedia !== "function") return;
    const mq = matchMedia("(prefers-color-scheme: dark)");
    const on = () => setSysDark(mq.matches);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);

  const dark = mode === "dark" || (mode === "system" && sysDark);
  const fam = familyById(family);

  useEffect(() => {
    const root = document.documentElement;
    root.dataset.theme = `${fam.id}-${dark ? "dark" : "light"}`;
    root.classList.toggle("dark", dark);
    setColors(readChartColors());
    document.querySelector('meta[name="theme-color"]')?.setAttribute("content", getComputedStyle(root).getPropertyValue("--header-bg").trim() || "#142238");
    try {
      localStorage.setItem("tw-family", fam.id);
      localStorage.setItem("tw-mode", mode);
    } catch {
      /* storage unavailable */
    }
  }, [fam.id, dark, mode]);

  return {
    family: fam, mode, dark, colors,
    setFamily: (f: string) => setChoice((c) => ({ ...c, family: f })),
    setMode: (m: Mode) => setChoice((c) => ({ ...c, mode: m })),
  };
}
