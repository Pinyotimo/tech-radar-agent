// Shape of data/days/YYYY-MM-DD.json, written by site_build.edition_data() in the Python agent.
// Every field may be missing on a day when its source failed, so components treat them as optional.

export type Series = [string, number][];

export interface NewsItem {
  title: string;
  url?: string;
  source?: string;
  desk: string;
  published?: string;
  summary?: string;
  why?: string;
  impact?: string;
  flags?: string[];
  score?: number;
  is_ai?: boolean;
  is_dev?: boolean;
  sentiment?: number;
  tickers?: string[];
}

export interface EventItem {
  name: string;
  url?: string;
  organizer?: string;
  start?: string;
  end?: string;
  online?: boolean;
  is_hack?: boolean;
  is_meetup?: boolean;
  is_tech?: boolean;
  days?: number;
  register_now?: boolean;
  is_free?: boolean;
  price_text?: string;
  area?: string;
  city?: string;
  cover?: string;
  sold_out?: boolean;
  availability?: string;
  near_capacity?: boolean;
  spots?: number;
  guests?: number;
  source?: string;
}

export interface Indicators {
  points?: number;
  price?: number;
  chg_1d?: number;
  chg_5d?: number;
  chg_20d?: number;
  sma20?: number;
  sma50?: number;
  rsi14?: number;
  vol_ann?: number;
  max_dd?: number;
  range_pos?: number;
  hi_52w?: number;
  lo_52w?: number;
  perf_3m?: number;
  perf_1y?: number;
  pe?: number;
  div_yield?: number;
  zero_days?: number;
}

export interface Backtest {
  tests: number;
  mape: number;
  mape_naive: number;
  skill?: number;
  hit_rate?: number;
  coverage?: number;
  direction_tests?: number;
}

export interface Forecast {
  last: number;
  median: number;
  low: number;
  high: number;
  exp_pct: number;
  low_pct: number;
  high_pct: number;
  p_up?: number;
  path: number[];
  lo_path: number[];
  hi_path: number[];
  horizon: number;
  backtest?: Backtest;
}

export interface Signal {
  score: number;
  label: string;
  lean?: string;
  components: Record<string, number>;
  why: Record<string, string>;
  watch: string[];
}

export interface Counter {
  sym: string;
  name: string;
  price?: number;
  fresh?: boolean;
  series: Series;
  ind: Indicators;
  fc?: Forecast | null;
  signal?: Signal | null;
  news: NewsItem[];
  corp: { days?: number; dps?: string | number; closure?: string; type?: string }[];
  note?: string;
}

export interface Mood {
  index: number;
  label: string;
  adv: number;
  dec: number;
  flat: number;
  news_tone?: number;
  news_count?: number;
}

export interface Quote {
  sym: string;
  name?: string;
  price?: number;
  pct?: number;
  pct30?: number;
  volume?: number;
  fresh?: boolean;
  series?: Series;
  ohlc?: [string, number, number, number, number, number | null][];
}

export interface Fund {
  key?: string;
  name?: string;
  watch_name?: string;
  manager?: string;
  kind?: string;
  yield?: number;
  net?: number;
  fee?: number | string;
  min?: number | string;
  aum?: number | string;
  rank?: number;
  company?: string;
  lock?: string;
  risk?: string;
  change30?: number | null;
}

export interface Edition {
  version: number;
  meta: { date: string; weekday: string; generated: string; model?: string; location?: string; nse_source?: string };
  weather?: { temp?: number; cond?: string; hi?: number; lo?: number; rain?: number } | null;
  brief: string[];
  market_take: string[];
  news_take: Record<string, string[]>;
  news: NewsItem[];
  events: EventItem[];
  ops: { kind: string; title: string; why: string; url?: string; source?: string }[];
  nse: Quote[];
  nse_market: Quote[];
  weekly: { movers?: { sym: string; name?: string; price: number; week: number; month?: number }[]; as_of?: string; count?: number; stale?: boolean };
  glob: Quote[];
  corporate_actions: { upcoming: Record<string, any>[]; recent: Record<string, any>[] };
  mmf: { as_of?: string; market_avg?: number; watch?: Fund[]; mmfs?: Fund[]; special?: Fund[]; macro?: { cbr?: number; inflation?: number; usdkes?: number }; history?: Record<string, { date: string; yield?: number; net?: number }[]>; source_url?: string };
  reddit: Record<string, { title: string; url: string; comments?: number; score?: number }[]>;
  desk: {
    counters: Counter[];
    mood?: Mood | null;
    market_news: NewsItem[];
    corr: { syms?: string[]; matrix?: (number | null)[][] };
    tech_source?: string;
    tech_as_of?: string;
    tech_stale?: boolean;
  };
  status: { name: string; ok: boolean | null; detail?: string }[];
}

export interface ArchiveEntry {
  date: string;
  weekday: string;
  generated: string;
  brief: string[];
  headlines: { title: string; url?: string; source?: string; desk?: string }[];
  stories: number;
  events_week: number;
  mood: { index: number; label: string } | null;
  counters: { sym: string; name: string; price: number; chg_1d?: number; score?: number; label?: string; exp_pct?: number; low_pct?: number; high_pct?: number; p_up?: number }[];
  model?: string;
}

export interface Archive {
  updated: string;
  editions: ArchiveEntry[];
}
