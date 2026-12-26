import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { Archive, Moon, Radar, Sun } from "lucide-react";
import { useThemeCtx } from "../lib/ThemeContext";

export default function Layout({ children, updated }: { children: ReactNode; updated?: string }) {
  const { dark, toggle } = useThemeCtx();
  return (
    <div className="min-h-dvh">
      <header className="sticky top-0 z-30 border-b border-slate-800 bg-navy text-slate-200">
        <div className="mx-auto flex max-w-[1320px] items-center gap-3 px-4 py-2.5 sm:px-6">
          <Link to="/" className="flex min-w-0 items-center gap-2.5">
            <span className="grid size-9 flex-none place-items-center rounded-xl bg-gradient-to-br from-blue-600 to-violet-500"><Radar className="size-5 text-white" /></span>
            <span className="min-w-0">
              <b className="block truncate font-display text-[15px] text-white">TechWatch Daily</b>
              <span className="hidden text-[10.5px] uppercase tracking-[0.14em] text-slate-400 sm:block">Tech, Nairobi & NSE briefing</span>
            </span>
          </Link>
          <div className="ml-auto flex items-center gap-2">
            {updated && <span className="hidden items-center gap-2 text-xs text-slate-300 md:inline-flex"><i className="size-2 rounded-full bg-green-500 shadow-[0_0_0_3px_rgba(34,197,94,.25)]" />Updated {updated}</span>}
            <Link to="/#archive" className="inline-flex min-h-10 items-center gap-1.5 rounded-lg px-3 text-sm font-semibold text-slate-200 hover:bg-white/10"><Archive className="size-4" /><span className="hidden sm:inline">Archive</span></Link>
            <button onClick={toggle} aria-label={dark ? "Switch to light theme" : "Switch to dark theme"} className="grid size-10 place-items-center rounded-lg border border-slate-700 bg-slate-800 hover:bg-slate-700">
              {dark ? <Sun className="size-4" /> : <Moon className="size-4" />}
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-[1320px] px-4 pb-16 pt-5 sm:px-6">{children}</main>
      <footer className="mx-auto max-w-[1320px] px-4 pb-10 text-center text-xs text-muted sm:px-6">
        TechWatch Daily · built automatically from the daily TechWatch run · prices are end-of-day or delayed · estimates and signals are rule-based and are not investment advice.
      </footer>
    </div>
  );
}

export function Loading({ what = "edition" }: { what?: string }) {
  return (
    <div className="space-y-4" aria-busy="true">
      <div className="h-56 animate-pulse rounded-3xl bg-surface-2" />
      <div className="grid gap-4 sm:grid-cols-3">{[0, 1, 2].map((i) => <div key={i} className="h-32 animate-pulse rounded-2xl bg-surface-2" />)}</div>
      <p className="text-center text-sm text-muted">Loading the {what}…</p>
    </div>
  );
}
