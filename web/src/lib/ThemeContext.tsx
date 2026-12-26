import { createContext, useContext, type ReactNode } from "react";
import { useChartColors, useTheme } from "./theme";

type Ctx = { dark: boolean; toggle: () => void; colors: ReturnType<typeof useChartColors> };
const ThemeCtx = createContext<Ctx | null>(null);

export function ThemeProvider({ children }: { children: ReactNode }) {
  const { dark, toggle } = useTheme();
  const colors = useChartColors(dark);
  return <ThemeCtx.Provider value={{ dark, toggle, colors }}>{children}</ThemeCtx.Provider>;
}

export function useThemeCtx() {
  const c = useContext(ThemeCtx);
  if (!c) throw new Error("ThemeProvider missing");
  return c;
}
