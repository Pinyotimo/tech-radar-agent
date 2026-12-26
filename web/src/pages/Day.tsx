import { useEffect, useLayoutEffect, useRef, type ComponentType } from "react";
import { useOverflow } from "@/hooks/useOverflow";
import { cn } from "@/lib/utils";
import { AnimatePresence, motion } from "motion/react";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { EASE } from "../components/motion";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { ArrowLeft, ArrowRight, ChevronLeft, ChevronRight, CloudSun } from "lucide-react";
import { useArchive, useEdition } from "../lib/data";
import { SECTIONS, sectionUrl } from "../lib/sections";
import type { Edition } from "../lib/types";
import { fmtDay, fmtLong } from "../lib/format";
import Layout, { Loading } from "../components/Layout";
import { Card } from "../components/ui";
import Overview from "../sections/Overview";
import Desk from "../sections/Desk";
import News from "../sections/News";
import Events from "../sections/Events";
import Markets from "../sections/Markets";
import Money from "../sections/Money";
import Community from "../sections/Community";
import Sources from "../sections/Sources";

const VIEWS: Record<string, ComponentType<{ ed: Edition }>> = { overview: Overview, desk: Desk, news: News, events: Events, markets: Markets, money: Money, community: Community, sources: Sources };
const TABS = SECTIONS.map((s) => ({ ...s, C: VIEWS[s.id] }));

export default function Day() {
  const { date = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const tab = TABS.find((t) => t.id === params.get("tab")) ?? TABS[0];
  const ed = useEdition(/^\d{4}-\d{2}-\d{2}$/.test(date) ? date : null);
  const arch = useArchive();
  const dates = (arch.data?.editions ?? []).map((e) => e.date);
  const i = dates.indexOf(date);
  const prev = i > 0 ? dates[i - 1] : undefined;
  const next = i >= 0 && i < dates.length - 1 ? dates[i + 1] : undefined;
  const bar = useOverflow<HTMLDivElement>();
  const anchor = useRef<HTMLDivElement>(null);
  const tabsBox = useRef<HTMLDivElement>(null);
  useEffect(() => {
    document.title = `TechWatch Daily · ${fmtDay(date, { day: "numeric", month: "short", year: "numeric" })}`;
    window.scrollTo({ top: 0 });
  }, [date]);
  // On a tab change: keep the tab bar where it is if the reader had scrolled past it,
  // so the new section starts right under the sticky bars instead of jumping to the top.
  useLayoutEffect(() => {
    const a = anchor.current;
    if (!a) return;
    const headerH = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--header-h")) || 61;
    const top = a.getBoundingClientRect().top + window.scrollY - headerH;
    if (window.scrollY > top) window.scrollTo({ top });
  }, [tab.id]);
  // Bring the active tab into view inside the sideways-scrolling bar on phones.
  useEffect(() => {
    // Scroll only the bar sideways; scrollIntoView would also move the page under the sticky header.
    const box = bar.ref.current;
    const el = box?.querySelector<HTMLElement>('[data-state="active"]');
    if (box && el) box.scrollTo({ left: el.offsetLeft - (box.clientWidth - el.offsetWidth) / 2, behavior: "smooth" });
  }, [tab.id, bar.ref]);
  useEffect(() => {
    const el = tabsBox.current;
    if (!el) return;
    const set = () => document.documentElement.style.setProperty("--tabs-h", `${el.offsetHeight}px`);
    set();
    const ro = new ResizeObserver(set);
    ro.observe(el);
    return () => {
      ro.disconnect();
      document.documentElement.style.setProperty("--tabs-h", "0px");
    };
  }, []);

  const go = (id: string) => setParams(id === "overview" ? {} : { tab: id });
  const w = ed.data?.weather;
  return (
    <Layout updated={ed.data ? new Date(ed.data.meta.generated).toLocaleString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "Africa/Nairobi" }) + " EAT" : undefined}>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <motion.h1 initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.4, ease: EASE }} className="text-2xl font-extrabold tracking-tight sm:text-3xl">{fmtLong(date)}</motion.h1>
          {w && <p className="mt-0.5 flex items-center gap-1.5 text-sm text-muted"><CloudSun className="size-4" />Nairobi {Math.round(w.temp ?? 0)}°C {w.cond} · H{Math.round(w.hi ?? 0)}° L{Math.round(w.lo ?? 0)}° · {w.rain}% rain</p>}
        </div>
        <div className="flex items-center gap-1.5">
          {prev ? <Button asChild variant="outline" size="sm"><Link to={`/day/${prev}${tab.id !== "overview" ? `?tab=${tab.id}` : ""}`}><ChevronLeft />{fmtDay(prev)}</Link></Button> : null}
          {next ? <Button asChild variant="outline" size="sm"><Link to={`/day/${next}${tab.id !== "overview" ? `?tab=${tab.id}` : ""}`}>{fmtDay(next)}<ChevronRight /></Link></Button> : null}
        </div>
      </div>
      <Tabs value={tab.id} onValueChange={go} activationMode="manual">
        <div ref={anchor} />
        <div ref={tabsBox} className="sticky z-20 -mx-4 mb-5 hidden border-b border-line bg-app/90 backdrop-blur-md sm:-mx-6 md:block" style={{ top: "var(--header-h, 61px)" }}>
          <div ref={bar.ref} className={cn("no-scrollbar relative overflow-x-auto px-4 py-2 sm:px-6", bar.left && "fade-l", bar.right && "fade-r")}>
          <TabsList aria-label="Sections" className="w-max">
            {TABS.map(({ id, label, I }) => (
              <TabsTrigger key={id} value={id}>
                {tab.id === id && (
                  <motion.span layoutId="tab-pill" className="absolute inset-0 rounded-lg bg-surface shadow ring-1 ring-[var(--border)]"
                    transition={{ type: "spring", stiffness: 420, damping: 34 }} />
                )}
                <I className={`relative size-4 transition-colors ${tab.id === id ? "text-accent" : ""}`} />
                <span className="relative">{label}</span>
              </TabsTrigger>
            ))}
          </TabsList>
          </div>
        </div>
        {ed.loading && <Loading />}
        {ed.error && (
          <Card>
            <h2 className="text-lg font-bold">There is no edition for this date.</h2>
            <p className="mt-1 text-sm text-muted">It may be a day the run did not publish. <Link to="/" className="font-semibold text-accent">Back to all editions</Link></p>
          </Card>
        )}
        {ed.data && (
          <TabsContent value={tab.id} forceMount>
            <AnimatePresence mode="wait" initial={false}>
              <motion.div key={`${date}-${tab.id}`} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6, transition: { duration: 0.12 } }}
                transition={{ duration: 0.25, ease: EASE }}>
                <tab.C ed={ed.data} />
                <SectionPager date={date} current={tab.id} />
              </motion.div>
            </AnimatePresence>
          </TabsContent>
        )}
      </Tabs>
    </Layout>
  );
}

/** Previous and next section at the foot of each section, so phones can move on without the menu. */
function SectionPager({ date, current }: { date: string; current: string }) {
  const i = SECTIONS.findIndex((s) => s.id === current);
  const prev = i > 0 ? SECTIONS[i - 1] : undefined;
  const next = i < SECTIONS.length - 1 ? SECTIONS[i + 1] : undefined;
  const box = "card group flex min-w-0 flex-1 items-center gap-3 p-3.5 transition-colors hover:border-[var(--accent)]";
  return (
    <nav aria-label="More sections" className="mt-8 border-t border-line pt-5">
      <div className="mb-2.5 text-[11px] font-bold uppercase tracking-[0.12em] text-muted">Section {i + 1} of {SECTIONS.length}</div>
      <div className="flex flex-col gap-3 sm:flex-row">
        {prev ? (
          <Link to={sectionUrl(date, prev.id)} className={box}>
            <ArrowLeft className="size-4 flex-none text-muted transition-transform group-hover:-translate-x-0.5" />
            <span className="min-w-0"><span className="block text-xs text-muted">Previous</span><b className="flex items-center gap-1.5 truncate"><prev.I className="size-4 text-accent" />{prev.label}</b></span>
          </Link>
        ) : <div className="hidden flex-1 sm:block" />}
        {next ? (
          <Link to={sectionUrl(date, next.id)} className={cn(box, "justify-end text-right")}>
            <span className="min-w-0"><span className="block text-xs text-muted">Next</span><b className="flex items-center justify-end gap-1.5 truncate"><next.I className="size-4 text-accent" />{next.label}</b></span>
            <ArrowRight className="size-4 flex-none text-muted transition-transform group-hover:translate-x-0.5" />
          </Link>
        ) : <div className="hidden flex-1 sm:block" />}
      </div>
    </nav>
  );
}
