import { useState } from "react";
import { Link, useLocation, useMatch } from "react-router-dom";
import { motion } from "motion/react";
import { Archive, Bell, Globe, CalendarRange, CandlestickChart, ChevronRight, Home, Menu, Palette, Radar } from "lucide-react";
import { InstallButton } from "@/lib/pwa";
import { Sheet, SheetContent, SheetDescription, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Button } from "@/components/ui/button";
import { SECTIONS, sectionUrl } from "@/lib/sections";
import { useArchive } from "@/lib/data";
import { fmtLong } from "@/lib/format";
import { cn } from "@/lib/utils";
import { ThemeOptions } from "./ThemePicker";

/** Hamburger menu for phones and small tablets: pages, the edition's sections and the theme. */
export default function MobileMenu({ updated }: { updated?: string }) {
  const [open, setOpen] = useState(false);
  const day = useMatch("/day/:date");
  const loc = useLocation();
  const arch = useArchive();
  const latest = arch.data?.editions[arch.data.editions.length - 1]?.date;
  const date = day?.params.date ?? latest;
  const tab = new URLSearchParams(loc.search).get("tab") ?? "overview";
  const close = () => setOpen(false);
  const item = "flex min-h-12 w-full items-center gap-3 rounded-xl px-3 text-[15px] font-semibold outline-none hover:bg-surface-2 focus-visible:ring-2 focus-visible:ring-[var(--accent)]";

  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger asChild>
        <Button variant="glass" size="icon" aria-label="Open menu" className="md:hidden">
          <Menu className="size-5" />
        </Button>
      </SheetTrigger>
      <SheetContent side="right" aria-describedby="menu-desc">
        <div className="flex items-center gap-2.5 border-b border-line px-4 py-3.5 pr-14">
          <span className="grid size-9 place-items-center rounded-xl logo-grad"><Radar className="size-5 text-white" /></span>
          <div className="min-w-0">
            <SheetTitle className="font-display text-[15px] font-bold">TechWatch Daily</SheetTitle>
            <SheetDescription id="menu-desc" className="truncate text-xs text-muted">{updated ? `Updated ${updated}` : "Tech, Nairobi & NSE briefing"}</SheetDescription>
          </div>
        </div>

        <nav className="flex-1 overflow-y-auto overflow-x-hidden px-2 py-3" aria-label="Site">
          <Link to="/" onClick={close} className={cn(item, !day && loc.pathname === "/" && "bg-surface-2 text-accent")}><Home className="size-5" />Home</Link>
          <Link to="/stocks" onClick={close} className={cn(item, loc.pathname.startsWith("/stock") && "bg-surface-2 text-accent")}><CandlestickChart className="size-5" />NSE counters</Link>
          <Link to="/economy" onClick={close} className={cn(item, loc.pathname === "/economy" && "bg-surface-2 text-accent")}><Globe className="size-5" />Inflation and currencies</Link>
          <Link to="/alerts" onClick={close} className={cn(item, loc.pathname === "/alerts" && "bg-surface-2 text-accent")}><Bell className="size-5" />Price alerts</Link>
          <Link to="/week" onClick={close} className={cn(item, loc.pathname.startsWith("/week") && "bg-surface-2 text-accent")}><CalendarRange className="size-5" />This week</Link>
          <Link to="/" state={{ archive: true }} onClick={close} className={item}><Archive className="size-5" />Archive</Link>
          <InstallButton className={cn(item, "text-accent")} />

          {date && (
            <>
              <div className="mt-4 px-3 pb-1.5 text-xs font-bold uppercase tracking-[0.12em] text-muted">
                {day ? "This edition" : "Latest edition"} · {fmtLong(date)}
              </div>
              <ul>
                {SECTIONS.map(({ id, label, I }, i) => {
                  const on = !!day && tab === id;
                  return (
                    <motion.li key={id} initial={{ opacity: 0, x: 12 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.03 * i }}>
                      <Link to={sectionUrl(date, id)} onClick={close} aria-current={on ? "page" : undefined}
                        className={cn(item, on && "bg-surface-2 text-accent")}>
                        <I className={cn("size-5", on ? "text-accent" : "text-muted")} />
                        <span className="flex-1">{label}</span>
                        <ChevronRight className="size-4 text-muted" />
                      </Link>
                    </motion.li>
                  );
                })}
              </ul>
            </>
          )}

          <div className="mt-4 flex items-center gap-2 px-3 pb-2 text-xs font-bold uppercase tracking-[0.12em] text-muted"><Palette className="size-3.5" />Theme</div>
          <div className="px-1"><ThemeOptions scope="-menu" /></div>
        </nav>
      </SheetContent>
    </Sheet>
  );
}
