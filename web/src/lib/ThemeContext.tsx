import { createContext, useContext, type ReactNode } from "react";
import { useTheme } from "./theme";

type Ctx = ReturnType<typeof useTheme>;
const ThemeCtx = createContext<Ctx | null>(null);

export function ThemeProvider({ children }: { children: ReactNode }) {
  const t = useTheme();
  return <ThemeCtx.Provider value={t}>{children}</ThemeCtx.Provider>;
}

export function useThemeCtx() {
  const c = useContext(ThemeCtx);
  if (!c) throw new Error("ThemeProvider missing");
  return c;
}
