import { Link } from "react-router-dom";
import { motion, useMotionValueEvent, useScroll } from "motion/react";
import { useState } from "react";
import { Archive, ArrowUp, Bell, CalendarRange, Globe, CandlestickChart, Clock, ExternalLink, FolderGit2, Home, Radar, Rss, ShieldAlert } from "lucide-react";
import { InstallButton } from "@/lib/pwa";
import { useArchive } from "@/lib/data";
import { SECTIONS, sectionUrl } from "@/lib/sections";
import { Button } from "@/components/ui/button";

const REPO = "https://github.com/Pinyotimo/tech-radar-agent";

/** Site footer: every page one tap away, the schedule, the disclaimer and a back-to-top button. */
export default function SiteFooter() {
  const arch = useArchive();
  const latest = arch.data?.editions[arch.data.editions.length - 1]?.date;
  const year = new Date().getFullYear();
  const head = "mb-3 text-xs font-bold uppercase tracking-[0.12em] text-muted";
  const link = "inline-flex min-h-9 items-center gap-2 text-sm text-ink-2 transition-colors hover:text-accent";
  return (
    <footer className="mt-12 border-t border-line bg-surface/60">
      <div className="mx-auto grid max-w-[1320px] gap-8 px-4 py-10 sm:grid-cols-2 sm:px-6 lg:grid-cols-[1.4fr_1fr_1fr_1fr]">
        <div className="min-w-0">
          <Link to="/" className="inline-flex items-center gap-2.5">
            <span className="grid size-9 place-items-center rounded-xl logo-grad"><Radar className="size-5 text-white" /></span>
            <b className="font-display text-[15px]">TechWatch Daily</b>
          </Link>
          <p className="mt-3 max-w-sm text-sm leading-relaxed text-muted">A daily briefing on technology, the Nairobi tech scene and the Nairobi Securities Exchange, built automatically from public data.</p>
          <p className="mt-3 flex max-w-sm gap-2 text-xs leading-relaxed text-muted">
            <ShieldAlert className="mt-0.5 size-3.5 flex-none" />
            Prices are end-of-day or delayed. Signals and ranges are rule-based estimates, not investment advice.
          </p>
        </div>

        {latest && (
          <nav aria-label="Latest edition">
            <div className={head}>Latest edition</div>
            <ul className="grid grid-cols-2 gap-x-4 sm:grid-cols-1">
              {SECTIONS.map(({ id, label, I }) => (
                <li key={id}><Link to={sectionUrl(latest, id)} className={link}><I className="size-4 text-muted" />{label}</Link></li>
              ))}
            </ul>
          </nav>
        )}

        <nav aria-label="Site">
          <div className={head}>Explore</div>
          <ul>
            <li><Link to="/" className={link}><Home className="size-4 text-muted" />Home</Link></li>
            <li><Link to="/" state={{ archive: true }} className={link}><Archive className="size-4 text-muted" />All editions</Link></li>
            <li><Link to="/stocks" className={link}><CandlestickChart className="size-4 text-muted" />NSE counters</Link></li>
            <li><Link to="/economy" className={link}><Globe className="size-4 text-muted" />Inflation and currencies</Link></li>
            <li><Link to="/alerts" className={link}><Bell className="size-4 text-muted" />Price alerts</Link></li>
            <li><Link to="/week" className={link}><CalendarRange className="size-4 text-muted" />This week's recap</Link></li>
            <li><a href="feed.xml" className={link}><Rss className="size-4 text-muted" />RSS feed</a></li>
            <li><InstallButton className={link} /></li>
            {latest && <li><Link to={sectionUrl(latest, "desk")} className={link}><Radar className="size-4 text-muted" />Today's NSE signals</Link></li>}
            {latest && <li><Link to={sectionUrl(latest, "sources")} className={link}><ShieldAlert className="size-4 text-muted" />Method and sources</Link></li>}
          </ul>
        </nav>

        <div>
          <div className={head}>About</div>
          <ul>
            <li><a href={REPO} target="_blank" rel="noopener noreferrer" className={link}><FolderGit2 className="size-4 text-muted" />Source code<ExternalLink className="size-3 text-muted" /></a></li>
            <li className="flex gap-2 py-2 text-sm text-ink-2"><Clock className="mt-0.5 size-4 flex-none text-muted" /><span>New editions at 06:07, 10:23 and 21:17 Nairobi time</span></li>
          </ul>
        </div>
      </div>
      <div className="border-t border-line">
        <div className="mx-auto flex max-w-[1320px] flex-wrap items-center justify-between gap-3 px-4 py-4 text-xs text-muted sm:px-6">
          <span>© {year} TechWatch Daily. Not investment advice.</span>
          <BackToTop />
        </div>
      </div>
    </footer>
  );
}

function BackToTop() {
  const { scrollY } = useScroll();
  const [show, setShow] = useState(false);
  useMotionValueEvent(scrollY, "change", (y) => setShow(y > 600));
  return (
    <motion.div animate={{ opacity: show ? 1 : 0.5 }}>
      <Button variant="outline" size="sm" onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}><ArrowUp />Back to top</Button>
    </motion.div>
  );
}
