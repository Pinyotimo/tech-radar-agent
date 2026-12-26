import { CalendarDays, Gauge, Info, Landmark, MessagesSquare, Newspaper, PiggyBank, Sparkles } from "lucide-react";

/** The sections of a daily edition, shared by the tab bar, the phone menu, the home page and the footer. */
export const SECTIONS = [
  { id: "overview", label: "Overview", blurb: "The briefing and the day at a glance", I: Sparkles },
  { id: "desk", label: "Investor Desk", blurb: "NSE signals, 5-day ranges and charts", I: Gauge },
  { id: "news", label: "News", blurb: "Tech and market stories, ranked", I: Newspaper },
  { id: "events", label: "Events", blurb: "Nairobi tech meetups and deadlines", I: CalendarDays },
  { id: "markets", label: "Markets", blurb: "NSE prices, big tech and currencies", I: Landmark },
  { id: "money", label: "MMFs & dividends", blurb: "Money market yields and payouts", I: PiggyBank },
  { id: "community", label: "Community", blurb: "What developers are talking about", I: MessagesSquare },
  { id: "sources", label: "Sources", blurb: "Where the data comes from and how", I: Info },
] as const;

export type SectionId = (typeof SECTIONS)[number]["id"];

/** Link to a section of an edition. */
export const sectionUrl = (date: string, id: string) => `/day/${date}${id === "overview" ? "" : `?tab=${id}`}`;
