import { useEffect, useRef, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { motion, useScroll, useSpring } from "motion/react";
import { Archive, Bell, CandlestickChart, Globe, Radar } from "lucide-react";
import ThemePicker from "./ThemePicker";
import { useAlertLog } from "@/lib/alerts";
import MobileMenu from "./MobileMenu";
import SiteFooter from "./SiteFooter";
import { OfflineBar } from "@/lib/pwa";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tip } from "@/components/ui/tooltip";

function AlertBell() {
  const { unseen } = useAlertLog();
  return (
    <Tip label="Price alerts">
      <Button asChild variant="ghost" size="icon" className="relative text-slate-200 hover:bg-white/10 hover:text-white">
        <Link to="/alerts" aria-label={unseen ? `Price alerts, ${unseen} new` : "Price alerts"}>
          <Bell />
          {unseen > 0 && <span aria-hidden className="absolute right-0.5 top-0.5 grid min-w-4 place-items-center rounded-full bg-red-600 px-1 text-xs font-bold leading-4 text-white">{unseen > 9 ? "9+" : unseen}</span>}
        </Link>
      </Button>
    </Tip>
  );
}

export default function Layout({ children, updated }: { children: ReactNode; updated?: string }) {
  const { scrollYProgress } = useScroll();
  const progress = useSpring(scrollYProgress, { stiffness: 140, damping: 26, mass: 0.3 });
  // Publish the header's real height so sticky bars below it (section tabs) sit flush at every width.
  const head = useRef<HTMLElement>(null);
  useEffect(() => {
    const el = head.current;
    if (!el) return;
    const set = () => document.documentElement.style.setProperty("--header-h", `${el.offsetHeight}px`);
    set();
    const ro = new ResizeObserver(set);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return (
    <div className="min-h-dvh">
      <header ref={head} className="site-header sticky top-0 z-30">
        <div className="mx-auto flex max-w-[1320px] items-center gap-3 px-4 py-2.5 sm:px-6">
          <Link to="/" className="group flex min-w-0 items-center gap-2.5">
            <span className="relative grid size-9 flex-none place-items-center rounded-xl logo-grad">
              <motion.span className="absolute inset-0 rounded-xl ring-2 ring-white/40" animate={{ scale: [1, 1.35], opacity: [0.6, 0] }}
                transition={{ duration: 2.4, repeat: Infinity, ease: "easeOut" }} />
              <motion.span animate={{ rotate: 360 }} transition={{ duration: 8, repeat: Infinity, ease: "linear" }} className="inline-flex">
                <Radar className="size-5 text-white" />
              </motion.span>
            </span>
            <span className="min-w-0">
              <b className="block truncate font-display text-[15px] text-white">TechWatch Daily</b>
              <span className="hidden text-xs uppercase tracking-[0.14em] text-slate-400 sm:block">Tech, Nairobi & NSE briefing</span>
            </span>
          </Link>
          <div className="ml-auto flex items-center gap-2">
            {updated && (
              <span className="hidden items-center gap-2 text-xs text-slate-300 md:inline-flex">
                <span className="relative flex size-2">
                  <span className="absolute inline-flex size-full animate-ping rounded-full bg-green-400 opacity-60" />
                  <span className="relative inline-flex size-2 rounded-full bg-green-500" />
                </span>
                Updated {updated}
              </span>
            )}
            <Tip label="Every NSE counter, live">
              <Button asChild variant="ghost" className="hidden text-slate-200 hover:bg-white/10 hover:text-white md:inline-flex">
                <Link to="/stocks"><CandlestickChart /><span>Stocks</span></Link>
              </Button>
            </Tip>
            <Tip label="Inflation and currencies">
              <Button asChild variant="ghost" className="hidden text-slate-200 hover:bg-white/10 hover:text-white md:inline-flex">
                <Link to="/economy"><Globe /><span>Economy</span></Link>
              </Button>
            </Tip>
            <Tip label="All past editions">
              <Button asChild variant="ghost" className="hidden text-slate-200 hover:bg-white/10 hover:text-white md:inline-flex">
                <Link to="/" state={{ archive: true }}><Archive /><span className="hidden sm:inline">Archive</span></Link>
              </Button>
            </Tip>
            <AlertBell />
            <div className="hidden md:block"><ThemePicker /></div>
            <MobileMenu updated={updated} />
          </div>
        </div>
        <motion.div className="scroll-progress absolute inset-x-0 bottom-0 h-0.5" style={{ scaleX: progress }} />
        <OfflineBar />
      </header>
      <main className="mx-auto max-w-[1320px] px-4 pb-6 pt-5 sm:px-6">{children}</main>
      <SiteFooter />
    </div>
  );
}

export function Loading({ what = "edition" }: { what?: string }) {
  return (
    <div className="space-y-4" aria-busy="true">
      <Skeleton className="h-56 rounded-3xl" />
      <div className="grid gap-4 sm:grid-cols-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-32" />)}</div>
      <p className="text-center text-sm text-muted">Loading the {what}…</p>
    </div>
  );
}
