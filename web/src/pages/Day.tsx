import { useEffect } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { EASE } from "../components/motion";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { CalendarDays, ChevronLeft, ChevronRight, CloudSun, Gauge, Info, Landmark, MessagesSquare, Newspaper, PiggyBank, Sparkles } from "lucide-react";
import { useArchive, useEdition } from "../lib/data";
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

const TABS = [
  { id: "overview", label: "Overview", I: Sparkles, C: Overview },
  { id: "desk", label: "Investor Desk", I: Gauge, C: Desk },
  { id: "news", label: "News", I: Newspaper, C: News },
  { id: "events", label: "Events", I: CalendarDays, C: Events },
  { id: "markets", label: "Markets", I: Landmark, C: Markets },
  { id: "money", label: "MMFs & dividends", I: PiggyBank, C: Money },
  { id: "community", label: "Community", I: MessagesSquare, C: Community },
  { id: "sources", label: "Sources", I: Info, C: Sources },
];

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
  useEffect(() => {
    document.title = `TechWatch Daily · ${fmtDay(date, { day: "numeric", month: "short", year: "numeric" })}`;
    window.scrollTo({ top: 0 });
  }, [date, tab.id]);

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
        <div className="no-scrollbar sticky top-[57px] z-20 -mx-4 mb-5 overflow-x-auto border-b border-line bg-app/90 px-4 py-2 backdrop-blur-md sm:-mx-6 sm:px-6">
          <TabsList aria-label="Sections">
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
              <motion.div key={`${date}-${tab.id}`} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }}
                transition={{ duration: 0.28, ease: EASE }}>
                <tab.C ed={ed.data} />
              </motion.div>
            </AnimatePresence>
          </TabsContent>
        )}
      </Tabs>
    </Layout>
  );
}
