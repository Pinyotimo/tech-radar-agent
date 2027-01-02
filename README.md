**Project Name:** TechWatch

**Project Description:**

TechWatch is a personal agent that aggregates tech news, updates, and trends from GitHub, Reddit, and other connected apps to
provide users with a personalized feed of relevant information.

**Goals:**

1. **Stay informed:** TechWatch aims to keep users up-to-date on the latest tech news, trends, and updates from the world of
GitHub, open-source, and the tech industry.
2. **Personalization:** TechWatch uses natural language processing and machine learning algorithms to analyze user behavior and
preferences, providing a tailored feed of content that interests the user.
3. **Efficient information filtering:** TechWatch allows users to customize their feed by specifying topics, projects, and
keywords, ensuring that they only see the information that matters to them.

**Features:**

1. **GitHub Integration:** TechWatch aggregates new pull requests, issues, and discussions from GitHub, providing users with a
comprehensive feed of open-source updates.
2. **Reddit Integration:** TechWatch fetches new posts from Reddit, allowing users to stay informed about trending topics and
discussions.
3. **Customizable Feed:** Users can specify topics, projects, and keywords to filter their feed and receive only the
information that interests them.
4. **Notification System:** TechWatch provides customizable notifications for new updates, allowing users to stay informed even
when they're not actively checking the feed.
5. **Visualization and Dashboards:** TechWatch includes visualization and dashboard capabilities, allowing users to quickly
scan through their feed and identify key trends and insights.
6. **Machine Learning and Predictions:** TechWatch uses machine learning algorithms to analyze user behavior and preferences,
making predictions about upcoming tech trends and opportunities.

**Automation:**

- GitHub Actions generates the regular digest three times daily in Africa/Nairobi time.
- A separate alert run executes every 30 minutes and deduplicates GitHub activity, releases, security notifications,
  3%+ watchlist moves, and keyword-matching news or dev.to posts in `data/alert_state.json`.
- The digest also collects Kenyan money-market and special-fund yields (Oak, Mansa-X, Arvocap, Cytonn, Etica plus the
  full MMF table), the NSE book-closure / dividend calendar, and the week's best and worst NSE counters.
- Configure `GROQ_API_KEY`, `MANSA_API_KEY`, `GMAIL_APP_PASSWORD`, `GH_PAT`, `TELEGRAM_BOT_TOKEN`, and
  `TELEGRAM_CHAT_ID` as repository secrets for unattended delivery (`PORTFOLIO_JSON` is optional).
- The community section lists the most-reacted dev.to posts per topic (Rust, C#, Java, Node.js, Kenya), no key
  needed. It replaced Reddit, which refuses requests from GitHub's servers. Cached posts are kept up to 3 days.
- Events come from Luma, Meetup's public Nairobi listings and Google Developer Groups (Kenyan chapters), merged
  and de-duplicated. Eventbrite is not included: it shows a human check to GitHub's servers.
- Each publish also writes about 5 years of daily prices per watchlist counter (stockanalysis.com) to
  `data/history/` on the site, for the chart ranges 1W to 5Y and All. There is no free minute or hourly NSE
  data, so 1D shows today's open, high, low and last.
- The Stocks page (`#/stocks`) lists every NSE counter live; each counter page (`#/stock/SCOM`) has the day's
  range, period changes and a 5-year chart. Visitors star counters to make their own watchlist and set price or
  daily-move alerts; the bell in the header opens `#/alerts`, with waiting alerts and history. Both are stored in
  the browser only (localStorage). Alerts are checked while a TechWatch tab is open; a browser notification is
  shown if the visitor allows it.
- `#/economy` shows the shilling against African and major currencies (12 months, with a converter) and yearly
  inflation by country, plus Kenya's latest monthly rate and national average petrol, diesel, kerosene, cooking gas and electricity prices
  from the KNBS report. `economy.py` writes `data/economy.json` on each publish (no keys needed).
  The fuel price breakdown is `data/fuel_pricing.json`: after EPRA's review on the 14th of each month, copy Annex II and
  the landed costs from its notice into that file. The page says when the period has ended.
- `#/week` shows a weekly recap (top stories, watchlist change, mood by day, next week's tech events), built in
  the browser from the stored editions. `feed.xml` is an RSS feed of the newest 30 editions.
- The site installs as an app (manifest + `web/public/sw.js`): pages and data are network-first with a saved copy
  for offline use, built assets cache-first; live prices always go to the network.
- The website reads live NSE prices in the visitor's browser from TradingView's public scanner (15 minutes
  delayed): every minute while the exchange trades, every 30 minutes otherwise. Only the newest edition
  gets them, and the stored closes stay if the request fails. Estimates still come from the edition.
- Groq uses `openai/gpt-oss-20b` by default (Groq shut down `llama-3.1-8b-instant` on 16 Aug 2026) and falls
  back to `openai/gpt-oss-120b`. Set a `GROQ_MODEL` repository variable to try another model first.
- Change alert keywords and the market threshold with `ALERT_KEYWORDS` and `ALERT_MOVE_THRESHOLD`.
- If NSE sources are temporarily unavailable, the report keeps the last stored NSE prices and labels them stale
  instead of replacing the watchlist with `N/A`.

**Investor Desk (PDF section 2):**

- For each NSE watchlist counter: price chart with 10/20-day averages, a 20-day ±2σ band, RSI, and a
  5-trading-day estimate drawn as a fan with its 80% range.
- Indicators: RSI(14), distance from the 20-day average, 5/20-day change, yearly volatility, worst drop,
  52-week range position, 3-month/1-year performance, P/E and dividend yield (TradingView scanner fields,
  cached in `data/nse_technicals.json`).
- News study: Kenyan market headlines are matched to counters (`NSE_ALIASES` in `agent.py`) and scored for tone
  (Groq when available, otherwise a finance word list in `market_intel.py`).
- Signal: trend 30% + momentum 20% + RSI 15% + news tone 20% + estimate 15%, shown as a score from -100 to
  +100 with each part visible and the price levels that would change it.
- Accuracy: every estimate is walk-forward tested against the stored history and compared with simply
  assuming no change, so the PDF shows how much (or how little) to trust it.
- Optional profit/loss: add a `PORTFOLIO_JSON` repository secret such as
  `{"COOP": {"shares": 500, "cost": 14.2}}`. The repo is public, so holdings are never written to `data/`.
- Estimates and signals are rule-based and are not investment advice.
- Preview: run the workflow manually with **dry_run** ticked to get the PDF as a 3-day artifact without
  emailing it or committing data (holdings and private GitHub activity are left out of previews).
- Tests: `python -m unittest discover -s tests -v`.

**Website (daily editions):**

- A React site in `web/` (Vite, TypeScript, Tailwind, Recharts) that works on phones, tablets and desktops,
  with light and dark themes. Home page: latest briefing, NSE watchlist cards, mood and signal-score history,
  and a searchable archive. Each day (`#/day/YYYY-MM-DD`) has tabs for Overview, Investor Desk (price, 20-day
  average and 5-day estimate range per counter, signal breakdown, matched headlines, track record), News,
  Events, Markets, MMFs & dividends, Community and Sources.
- Every digest run writes `output/edition/data.json` and `meta.json` (`site_build.py`). They are built from a
  public copy of the run's data that leaves out GitHub activity, holdings (`PORTFOLIO_JSON`) and alert keywords;
  the emailed copy keeps them.
- With the `SITE_PUBLISH` repository variable set to `true`, the workflow builds `web/`, stores the day as
  `data/days/YYYY-MM-DD.json` on the `gh-pages` branch (a later run the same day replaces it), rebuilds
  `data/archive.json` and pushes. GitHub Pages serves the branch at `https://pinyotimo.github.io/tech-radar-agent/`.
  To turn it on: Settings → Pages → Deploy from a branch → `gh-pages` / root, and add the variable.
- Local development: `cd web && npm install && npm run dev`, with a `public/data/` folder holding an
  `archive.json` and `days/` (copy them from the `gh-pages` branch or a dry-run artifact).
- Pages carry `noindex`, so search engines are asked not to list them; anyone with the link can still open them.
- Preview without publishing: a **dry_run** workflow run includes `site-preview/` in its artifact
  (serve it with `npx serve site-preview`, since browsers block data loading from `file://`).

**Key Benefits:**

1. **Stay informed:** TechWatch provides users with a comprehensive feed of tech news, updates, and trends, ensuring they stay
informed about the latest developments in the tech industry.
2. **Personalized experience:** TechWatch's machine learning and natural language processing capabilities provide a tailored
feed of content, ensuring users only see the information that matters to them.
3. **Efficient information filtering:** TechWatch's customizable feed and notification system allow users to quickly scan
through their feed and identify key trends and insights.

**Technical Requirements:**

1. **Composio Platform:** TechWatch will be built on the Composio platform, utilizing its natural language processing, machine
learning, and visualization capabilities.
2. **GitHub API:** TechWatch will integrate with the GitHub API to fetch new pull requests, issues, and discussions.
3. **Reddit API:** TechWatch will integrate with the Reddit API to fetch new posts from Reddit.
4. **Database Management:** TechWatch will use a database management system to store user preferences, feed history, and
machine learning models.

**Next Steps:**

1. **Set up Composio:** Set up the Composio platform and integrate with the GitHub and Reddit APIs.
2. **Develop Machine Learning Models:** Develop machine learning models to analyze user behavior and preferences.
3. **Design User Interface:** Design a user-friendly interface for users to customize their feed and notification settings.
4. **Test and Refine:** Test and refine the TechWatch platform, ensuring it meets user needs and expectations.
