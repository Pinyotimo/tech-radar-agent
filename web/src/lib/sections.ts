import { CalendarDays, Gauge, Info, Landmark, MessagesSquare, Newspaper, PiggyBank, Sparkles } from "lucide-react";

/** The sections of a daily edition, shared by the tab bar and the phone menu. */
export const SECTIONS = [
  { id: "overview", label: "Overview", I: Sparkles },
  { id: "desk", label: "Investor Desk", I: Gauge },
  { id: "news", label: "News", I: Newspaper },
  { id: "events", label: "Events", I: CalendarDays },
  { id: "markets", label: "Markets", I: Landmark },
  { id: "money", label: "MMFs & dividends", I: PiggyBank },
  { id: "community", label: "Community", I: MessagesSquare },
  { id: "sources", label: "Sources", I: Info },
] as const;

export type SectionId = (typeof SECTIONS)[number]["id"];
