import os
import re
import io
import csv
import json
import time
import smtplib
from datetime import datetime, timedelta, timezone
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from collections import Counter, defaultdict
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

import requests
import feedparser
import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.ticker
import matplotlib.pyplot as plt
from openai import OpenAI
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image,
                                CondPageBreak, KeepTogether, HRFlowable, Flowable)

import desk_charts
import market_intel
import report_html
import site_build

try:
    import yfinance as yf
except ImportError:
    yf = None

# ------------------------------------------------------------------ CONFIG
TZ = ZoneInfo("Africa/Nairobi")
NOW = datetime.now(TZ)
TODAY = NOW.strftime("%Y-%m-%d")
TODAY_PRETTY = NOW.strftime("%A, %d %B %Y")

RECIPIENT_EMAIL = "steveotieno2012005@gmail.com"
SENDER_EMAIL = "steveotieno2012005@gmail.com"
GITHUB_USER = "Pinyotimo"
GH_PAT = os.environ.get("GH_PAT")  # PAT (read:user, repo) -> includes private activity

LOCATION = {"name": "Nairobi", "lat": -1.2921, "lon": 36.8219}

# NSE tickers. Dangote Petroleum Refinery is NOT listed on any exchange, so it cannot be priced.
# Quickmart (QMRT) listed on 12 Nov 2026; Eveready East Africa is "EVRD"; EGAD is Eaagads.
NSE_WATCHLIST = {
    "Co-op Bank": "COOP",
    "Stanbic Holdings": "SBIC",
    "EABL": "EABL",
    "BK Group": "BKG",
    "Eaagads": "EGAD",
    "Quickmart": "QMRT",
}
# Names used to match news headlines to watchlist counters (lower-case, whole words).
NSE_ALIASES = {
    "COOP": ["co-op bank", "co-operative bank", "cooperative bank", "coop bank", "co-op"],
    "SBIC": ["stanbic"],
    "EABL": ["eabl", "east african breweries", "kenya breweries", "kbl"],
    "BKG": ["bk group", "bank of kigali"],
    "EGAD": ["eaagads"],
    "QMRT": ["quickmart", "quick mart"],
}
# Optional holdings for profit/loss, e.g. {"COOP": {"shares": 500, "cost": 14.2}}. The repo is
# public, so this is read only from the PORTFOLIO_JSON secret and never written to data/.
try:
    PORTFOLIO = json.loads(os.environ.get("PORTFOLIO_JSON") or "{}")
    if not isinstance(PORTFOLIO, dict):
        PORTFOLIO = {}
except ValueError:
    print("  ! PORTFOLIO_JSON is not valid JSON; profit/loss section skipped")
    PORTFOLIO = {}
NSE_TECH_CACHE = Path("data") / "nse_technicals.json"
HISTORY_START = "2026-11-10"  # ignore stored prices before this (older scraper was inaccurate)

GLOBAL_TECH = {"NVIDIA": "NVDA", "Microsoft": "MSFT", "Apple": "AAPL",
               "Alphabet": "GOOGL", "Amazon": "AMZN", "Meta": "META"}

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)
HISTORY_CSV = DATA_DIR / "nse_history.csv"
COMMUNITY_CACHE = DATA_DIR / "community_cache.json"
ALERT_STATE = DATA_DIR / "alert_state.json"
NEWS_CACHE = DATA_DIR / "news_cache.json"
NEWS_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; TechRadarAgent/2.0; personal use)"}
NEWS_MAX_AGE = timedelta(days=7)          # drop older news/social posts
NEWS_CACHE_MAX_AGE = timedelta(hours=48)  # only reuse a last-good fetch for 48h
# Public, login-free routes verified 2026-11-30. TKWS's own /feed/ is 410 Gone and its
# newsletter's advertised RSS host (rss.hiivinternal.com) does not resolve publicly, so
# the publisher's public Telegram preview is used. WSA Intelligence is a waitlist-only BI
# platform with no public feed/channel; wallstreet.africa/feed.xml is the parent company's
# press-release feed, not WSA Intelligence posts, so it is deliberately not substituted.
MARKETS_SOCIAL_SOURCES = {
    "The Kenyan Wall Street": {"kind": "telegram", "url": "https://t.me/s/kenyanwallstreet"},
}
OUT_DIR = Path("output")
OUT_DIR.mkdir(exist_ok=True)

RUN_MODE = os.environ.get("RUN_MODE", "digest").lower()
ALERT_MOVE_THRESHOLD = float(os.environ.get("ALERT_MOVE_THRESHOLD", "3"))
ALERT_KEYWORDS = tuple(
    keyword.strip().lower()
    for keyword in os.environ.get("ALERT_KEYWORDS", "AI,cybersecurity,Kenya startup").split(",")
    if keyword.strip()
)
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

NEWS_FEEDS = {
    "Cybersecurity": [
        "https://feeds.feedburner.com/TheHackersNews",
        "https://www.bleepingcomputer.com/feed/",
    ],
    "DevOps & Cloud": [
        "https://www.cncf.io/feed/",
        "https://devops.com/feed/",
    ],
    "Fintech": [
        "https://techcabal.com/category/fintech/feed/",
        "https://www.finextra.com/rss/headlines.aspx",
    ],
    "Tech Giants": [
        "https://techcrunch.com/feed/",
        "https://www.theverge.com/rss/index.xml",
    ],
    "Kenya Tech & Events": [
        "https://news.google.com/rss/search?q=Nairobi+tech+event+OR+hackathon+OR+summit+Kenya&hl=en-KE&gl=KE&ceid=KE:en",
        "https://techweez.com/feed/",
    ],
    "NSE & Kenya Markets": [
        "https://news.google.com/rss/search?q=Nairobi+Securities+Exchange&hl=en-KE&gl=KE&ceid=KE:en",
        "https://news.google.com/rss/search?q=NSE+Kenya+stocks+OR+shares&hl=en-KE&gl=KE&ceid=KE:en",
        "https://nairobileo.co.ke/feed/business",
        "https://www.capitalfm.co.ke/business/feed/",
    ],
}
# dev.to tags for the community section (Reddit refuses GitHub's servers without API keys).
COMMUNITY_TAGS = {"Rust": "rust", "C#": "csharp", "Java": "java",
                  "Node.js": "node", "Kenya Tech": "kenya"}

# Luma's public "discover" feed for Nairobi (id taken from https://lu.ma/nairobi).
LUMA_PLACE_ID = "discplace-YSx1DPerjjIyq7M"

# Funds tracked in the MMF & special-fund section. Serrari Group republishes every
# fund manager's own daily/weekly figure, so one page covers the whole CMA universe;
# each record below says which of its two tables to read and how to match the row.
MMF_WATCH = [
    {"key": "oak", "name": "Oak Multi Asset (KES)", "manager": "Faida Investment Bank",
     "kind": "Special fund", "table": "special", "match": "Oak Multi Asset"},
    {"key": "mansa_x", "name": "Mansa-X (KES)", "manager": "Standard Investment Bank",
     "kind": "Special fund", "table": "special", "match": "Mansa-X (KES)"},
    {"key": "arvocap", "name": "Arvocap Money Market Fund", "manager": "Arvocap Asset Managers",
     "kind": "MMF", "table": "mmf", "match": "Arvocap"},
    {"key": "cytonn", "name": "Cytonn Money Market Fund", "manager": "Cytonn Asset Managers",
     "kind": "MMF", "table": "mmf", "match": "Cytonn"},
    {"key": "etica", "name": "Etica Money Market Fund", "manager": "Etica Capital",
     "kind": "MMF", "table": "mmf", "match": "Etica"},
]
MMF_HISTORY = DATA_DIR / "mmf_history.json"
NSE_WEEKLY_CACHE = DATA_DIR / "nse_weekly.json"
SERRARI_MMF_URL = "https://serrarigroup.com/ke/mmf"
SERRARI_SPECIAL_URL = "https://serrarigroup.com/ke/special-funds"
SERRARI_DIVCAL_URL = "https://serrarigroup.com/guides/wealth-builder/nse-dividend-calendar-2026"
BUSINESSRADAR_DIVCAL_URL = "https://businessradar.co.ke/nse-dividend-calendar-kenya/"

# ------------------------------------------------------------------ LLM
GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
# Groq shut down llama-3.1-8b-instant on 16 Aug 2026 (console.groq.com/docs/deprecations); its
# recommended replacement is openai/gpt-oss-20b. The list is tried in order and the first model
# that answers is kept for the rest of the run, so one retired model no longer silences the AI.
GROQ_MODELS = [m for m in dict.fromkeys([os.environ.get("GROQ_MODEL", "").strip(),
                                         "openai/gpt-oss-20b", "openai/gpt-oss-120b"]) if m]
if GROQ_API_KEY:
    client = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=GROQ_API_KEY, timeout=30)
    MODEL_NAME = GROQ_MODELS[0]
    LLM_NAME = f"Groq ({MODEL_NAME})"
else:
    client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama", timeout=90, max_retries=0)
    MODEL_NAME, LLM_NAME = "llama3.2", "Ollama Llama 3.2 (local)"


def _llm_ready():
    """Avoid a timeout per call when no local model is running."""
    if GROQ_API_KEY:
        return True
    try:
        return requests.get("http://localhost:11434/api/tags", timeout=2).status_code == 200
    except requests.RequestException:
        return False


LLM_READY = _llm_ready()
_LLM_STATE = {"models": list(GROQ_MODELS) if GROQ_API_KEY else [MODEL_NAME], "fails": 0}


def _gone(err):
    msg = str(err).lower()
    return "does not exist" in msg or "decommissioned" in msg or "model_not_found" in msg or "404" in msg


def _rate_limit(err):
    """('day' | 'minute' | None, seconds to wait) for a Groq 429 error."""
    msg = str(err)
    if "429" not in msg and "rate limit" not in msg.lower():
        return None, 0
    m = re.search(r"try again in (?:(\d+)m)?([\d.]+)s", msg)
    wait = (int(m.group(1) or 0) * 60 + float(m.group(2))) if m else 0
    return ("day" if "per day" in msg.lower() or "(RPD)" in msg else "minute"), wait


def llm(system: str, user: str, max_tokens: int = 350) -> str:
    global MODEL_NAME, LLM_NAME, LLM_READY
    if not LLM_READY:
        return ""
    while _LLM_STATE["models"]:
        model = _LLM_STATE["models"][0]
        kwargs = {}
        if model.startswith("openai/gpt-oss"):
            # gpt-oss reasons before answering; keep that short and leave room for the answer.
            kwargs["extra_body"] = {"reasoning_effort": "low"}
            max_tok = max_tokens + 1200
        else:
            max_tok = max_tokens
        try:
            r = client.chat.completions.create(
                model=model, max_tokens=max_tok, temperature=0.3,
                messages=[{"role": "system", "content": system},
                          {"role": "user", "content": user}], **kwargs)
            MODEL_NAME = model
            LLM_NAME = f"Groq ({model})" if GROQ_API_KEY else LLM_NAME
            return (r.choices[0].message.content or "").strip()
        except Exception as e:
            if kwargs and "reasoning" in str(e).lower():
                kwargs = {}
                try:
                    r = client.chat.completions.create(
                        model=model, max_tokens=max_tok, temperature=0.3,
                        messages=[{"role": "system", "content": system},
                                  {"role": "user", "content": user}])
                    MODEL_NAME, LLM_NAME = model, f"Groq ({model})"
                    return (r.choices[0].message.content or "").strip()
                except Exception as e2:
                    e = e2
            kind, wait = _rate_limit(e)
            if kind == "minute" and wait <= 30 and _LLM_STATE.get("waited", 0) + wait + 2 <= 120:
                # Per-minute token or request limit (Groq free tier: 8,000 tokens a minute, so the
                # batched calls can trip it): wait it out, up to 2 minutes in all per run.
                _LLM_STATE["waited"] = _LLM_STATE.get("waited", 0) + wait + 2
                print(f"  ! LLM per-minute limit, waiting {wait + 2:.0f}s")
                time.sleep(wait + 2)
                continue
            if kind == "day":
                # Daily request limit used up: further calls this run would only fail too.
                print(f"  ! LLM daily request limit reached; reports show data only: {e}")
                LLM_READY = False
                return ""
            if GROQ_API_KEY and _gone(e):
                print(f"  ! LLM model {model} unavailable, trying the next one: {e}")
                _LLM_STATE["models"].pop(0)
                continue
            print(f"  ! LLM failed: {e}")
            _LLM_STATE["fails"] += 1
            if _LLM_STATE["fails"] >= 3:      # service down: stop paying a timeout per call
                LLM_READY = False
            return ""
    print("  ! no Groq model answered; reports show data only")
    LLM_READY = False
    return ""


def safe(fn, default, label=""):
    try:
        return fn()
    except Exception as e:
        print(f"  ! {label or fn.__name__} failed: {e}")
        return default


# ------------------------------------------------------------------ FONTS
# DejaVu TTFs ship inside matplotlib, so nothing to download (works on GitHub Actions).
FONT_DIR = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
try:
    for _n in ("DejaVuSans", "DejaVuSans-Bold", "DejaVuSans-Oblique", "DejaVuSans-BoldOblique",
               "DejaVuSerif", "DejaVuSerif-Bold", "DejaVuSansMono", "DejaVuSansMono-Bold"):
        pdfmetrics.registerFont(TTFont(_n, str(FONT_DIR / f"{_n}.ttf")))
    pdfmetrics.registerFontFamily("DejaVuSans", normal="DejaVuSans", bold="DejaVuSans-Bold",
                                  italic="DejaVuSans-Oblique", boldItalic="DejaVuSans-BoldOblique")
    SANS, SANS_B, SERIF_B, MONO, MONO_B = ("DejaVuSans", "DejaVuSans-Bold", "DejaVuSerif-Bold",
                                           "DejaVuSansMono", "DejaVuSansMono-Bold")
except Exception as _e:
    print(f"  ! font registration failed, using built-ins: {_e}")
    SANS, SANS_B, SERIF_B, MONO, MONO_B = "Helvetica", "Helvetica-Bold", "Times-Bold", "Courier", "Courier-Bold"


# ------------------------------------------------------------------ THEME / CHART HELPERS
# Same design tokens as the HTML dashboard (report_html.py).
NAVY, MIDNIGHT, BLUE, GREEN, RED, GREY, LIGHT = ("#0F1B33", "#1E2A5A", "#2F6FED", "#12A150", "#E04848",
                                                 "#64748B", "#F1F5F9")
PURPLE, TEAL, AMBER = "#7C4DFF", "#0EA5A0", "#E8930C"
PALETTE = ["#2F6FED", "#0EA5A0", "#7C4DFF", "#E8930C", "#DB2777"]

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8, "axes.titlesize": 10.5, "axes.labelsize": 8,
    "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "legend.fontsize": 7.5,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": "#CBD5E1", "axes.labelcolor": GREY, "xtick.color": GREY,
    "ytick.color": GREY, "axes.grid": True, "grid.color": "#E3E8EF", "grid.linewidth": 0.5,
    "grid.alpha": 0.8, "axes.spines.left": False, "xtick.major.size": 0, "ytick.major.size": 0,
    "axes.titlepad": 6, "figure.dpi": 100,
})


def ttl(ax, text, **kw):
    ax.set_title(text, loc="left", fontfamily="DejaVu Serif", fontweight="bold", color=NAVY, **kw)


def fig_to_image(fig, width_mm=175) -> Image:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    buf.seek(0)
    iw, ih = ImageReader(buf).getSize()  # real pixel size (bbox_inches="tight" changes it)
    buf.seek(0)
    return Image(buf, width=width_mm * mm, height=width_mm * mm * (ih / iw))


def latin(s: str) -> str:
    """Name kept for compatibility. DejaVu is Unicode, so only strip emoji/zero-width chars."""
    return "".join(c for c in (s or "") if ord(c) < 0x10000 and not 0xFE00 <= ord(c) <= 0xFE0F
                   and not 0x200B <= ord(c) <= 0x200F)


def P(text, style):  # safe paragraph
    return Paragraph(escape(latin(text)), style)


def link_markup(title, url):
    return f'<a href="{escape(url)}" color="{BLUE}">{escape(latin(title))}</a>'


def sparkline_grid(cards, title, cols=3):
    """Card grid: label, big value, colored change texts, mini trend line.
    card = {label, value, subs:[(text, up|None), ...], ys:[...], up: bool|None}"""
    if not cards:
        return None
    rows = (len(cards) + cols - 1) // cols
    head = 0.55
    fig, axes = plt.subplots(rows, cols, figsize=(8, 1.75 * rows + head), squeeze=False,
                             gridspec_kw={"wspace": 0.06, "hspace": 0.12})
    fig.subplots_adjust(left=0.005, right=0.995, bottom=0.01, top=1 - head / (1.75 * rows + head))
    fig.suptitle(title, x=0.01, y=0.995, ha="left", fontsize=11, fontweight="bold",
                 color=NAVY, fontfamily="DejaVu Serif")

    def tone(up):
        return GREEN if up is True else RED if up is False else GREY

    for ax, c in zip(axes.ravel(), cards):
        col = tone(c["up"])
        ax.set_facecolor(LIGHT)
        ax.grid(False)
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_visible(False)
        ys = c["ys"]
        if len(ys) >= 2:
            lo, hi = min(ys), max(ys)
            span = (hi - lo) or max(abs(hi), 1) * 0.05
            ax.set_ylim(lo - span * 0.2, hi + span * 2.2)
            xs = list(range(len(ys)))
            ax.set_xlim(0, len(ys) - 1)
            ax.fill_between(xs, ys, lo - span * 0.2, color=col, alpha=0.15)
            ax.plot(xs, ys, color=col, lw=1.8)
            ax.scatter([xs[-1]], [ys[-1]], color=col, s=14, zorder=3)
        else:
            ax.text(0.06, 0.12, "trend builds daily", transform=ax.transAxes,
                    fontsize=7, color=GREY, style="italic")
        ax.text(0.06, 0.93, c["label"], transform=ax.transAxes, fontsize=8, color=GREY,
                fontweight="bold", va="top")
        ax.text(0.06, 0.80, c["value"], transform=ax.transAxes, fontsize=13, color=NAVY,
                fontweight="bold", fontfamily="DejaVu Serif", va="top")
        for i, (txt, up) in enumerate(c["subs"]):
            ax.text(0.06 + i * 0.44, 0.57, txt, transform=ax.transAxes, fontsize=7.5,
                    color=tone(up), fontweight="bold", va="top")
    for ax in axes.ravel()[len(cards):]:
        ax.axis("off")
    return fig_to_image(fig)


# ------------------------------------------------------------------ 1. WEATHER
WMO = {0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast", 45: "Fog", 48: "Fog",
       51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle", 61: "Light rain", 63: "Rain",
       65: "Heavy rain", 80: "Showers", 81: "Showers", 82: "Violent showers",
       95: "Thunderstorm", 96: "Thunderstorm + hail", 99: "Thunderstorm + hail"}


def get_weather():
    r = requests.get("https://api.open-meteo.com/v1/forecast", timeout=15, params={
        "latitude": LOCATION["lat"], "longitude": LOCATION["lon"], "timezone": "Africa/Nairobi",
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,weather_code",
        "forecast_days": 1})
    r.raise_for_status()
    return r.json()


# ------------------------------------------------------------------ 2. STOCKS
class _RowParser(HTMLParser):
    """Collects <tr> rows as lists of cell texts. Tolerates missing closing tags."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self._row, self._cell = [], None, None
        self._skip = []  # open tags whose text is a UI duplicate (mobile copy, info button)

    def _end_cell(self):
        if self._cell is not None and self._row is not None:
            self._row.append("".join(self._cell).strip())
        self._cell = None

    def _end_row(self):
        self._end_cell()
        if self._row:
            self.rows.append(self._row)
        self._row = None

    def handle_starttag(self, tag, attrs):
        if self._skip:
            if tag == self._skip[-1]:
                self._skip.append(tag)
            return
        cls = dict(attrs).get("class") or ""
        if tag == "button" or (tag == "span" and re.search(r"(?:^|\s)sm:hidden(?:\s|$)", cls)):
            self._skip.append(tag)
            return
        if tag == "tr":
            self._end_row()
            self._row = []
        elif tag in ("td", "th"):
            self._end_cell()
            if self._row is None:
                self._row = []
            self._cell = []

    def handle_endtag(self, tag):
        if self._skip:
            if tag == self._skip[-1]:
                self._skip.pop()
            return
        if tag in ("td", "th"):
            self._end_cell()
        elif tag in ("tr", "table", "tbody", "thead"):
            self._end_row()

    def handle_data(self, data):
        if self._cell is not None and not self._skip:
            self._cell.append(data)


def parse_rows(html):
    p = _RowParser()
    p.feed(html)
    p.close()
    p._end_row()
    return p.rows


def _num(s):
    try:
        return float(str(s).replace(",", "").replace("+", "").replace("%", "").strip())
    except Exception:
        return None


def _http_get(url, retries=3, timeout=20):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml", "Accept-Language": "en-US,en;q=0.9"}
    last_error = None
    for attempt in range(retries):
        try:
            r = requests.get(url, timeout=timeout, headers=headers)
            r.raise_for_status()
            return r.text
        except requests.RequestException as e:
            last_error = e
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"request failed after {retries} attempts: {url}") from last_error


def _afx_up():
    """Cheap reachability probe so a dead chart host fails fast instead of timing out per ticker."""
    try:
        r = requests.get("https://afx.kwayisi.org/nseke", timeout=6, headers={
            "User-Agent": "Mozilla/5.0 (compatible; TechRadarAgent/2.0)"})
        return r.status_code == 200
    except requests.RequestException:
        return False


def _debug_dump(name, html, rows):
    (OUT_DIR / f"debug_{name}.html").write_text(html[:200000], encoding="utf-8")
    print(f"  ! {name}: {len(rows)} table rows parsed, sample: {rows[:2]}")


TICKER_RE = re.compile(r"[A-Z0-9\-]{2,8}")


def _nse_stockanalysis():
    """Columns: No. | Symbol | Company | Market Cap | Price | % Change | Revenue"""
    html = _http_get("https://stockanalysis.com/list/nairobi-stock-exchange/")
    rows = parse_rows(html)
    out = {}
    for c in rows:
        if len(c) >= 6 and TICKER_RE.fullmatch(c[1]):
            price = _num(c[4])
            if price:
                out[c[1]] = (price, _num(c[5]), c[2], None)       # (price, pct, name, volume)
    if len(out) < 10:
        _debug_dump("stockanalysis", html, rows)
    return out


def _nse_afx():
    """Columns: Ticker | Name | Volume | Price | Change (absolute)"""
    html = _http_get("https://afx.kwayisi.org/nseke", retries=1, timeout=10)
    rows = parse_rows(html)
    out = {}
    for c in rows:
        if len(c) >= 4 and TICKER_RE.fullmatch(c[0]):
            price = _num(c[3])
            chg = _num(c[4]) if len(c) > 4 else None
            if price:
                pct = chg / (price - chg) * 100 if (chg is not None and price - chg > 0) else None
                out[c[0]] = (price, pct, c[1], _num(c[2]))       # (price, pct, name, volume)
    if len(out) < 10:
        _debug_dump("afx", html, rows)
    return out


_TV_PERF = {}   # sym -> {"week", "month", "as_of", "name", "price"} filled by _nse_tradingview


def _nse_tradingview():
    """TradingView public scanner (reachable from GitHub runners, unlike afx).
    Gives last close, 1d %, volume, plus 1-week / 1-month performance for every NSE counter."""
    r = requests.post("https://scanner.tradingview.com/kenya/scan", timeout=15, json={
        "filter": [], "range": [0, 200],
        "columns": ["name", "description", "close", "change", "volume", "Perf.W", "Perf.1M", "time"]},
        headers={"User-Agent": "Mozilla/5.0 (compatible; TechRadarAgent/2.0)"})
    r.raise_for_status()
    out, perf = {}, {}
    for row in r.json().get("data", []):
        name, desc, close, chg, vol, pw, pm, ts = row["d"]
        sym = row["s"].split(":")[-1]
        if not close or close <= 0 or not TICKER_RE.fullmatch(sym):
            continue
        out[sym] = (float(close), chg, desc, vol)
        as_of = datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d") if ts else None
        perf[sym] = {"week": pw, "month": pm, "as_of": as_of, "name": desc, "price": float(close)}
    _TV_PERF.clear()
    _TV_PERF.update(perf)
    return out


def _nse_mansa():
    """Mansa Markets API (free tier: 100 req/day, so one call per run; needs MANSA_API_KEY)."""
    key = os.environ.get("MANSA_API_KEY")
    if not key:
        raise RuntimeError("MANSA_API_KEY not set")
    r = requests.get("https://mansaapi.com/api/v1/markets/exchanges/NSE/stocks", timeout=20,
                     params={"limit": 500},
                     headers={"X-API-Key": key, "User-Agent": "Mozilla/5.0 (compatible; TechRadarAgent/2.0)"})
    r.raise_for_status()
    out = {}
    for s in r.json().get("data", []):
        sym, price = s.get("ticker"), s.get("price")
        if sym and price and price > 0 and TICKER_RE.fullmatch(sym):
            out[sym] = (float(price), s.get("change_pct"), s.get("name") or "", s.get("volume"))
    return out


NSE_SOURCE_NAMES = {"_nse_mansa": "Mansa Markets (mansaapi.com)", "_nse_tradingview": "tradingview.com",
                    "_nse_stockanalysis": "stockanalysis.com", "_nse_afx": "afx.kwayisi.org"}


def get_nse_table():
    """{ticker: (last_close, pct_change|None, company_name, volume|None)} from the first source that works."""
    for fn in (_nse_mansa, _nse_tradingview, _nse_stockanalysis, _nse_afx):
        if fn is _nse_mansa and not os.environ.get("MANSA_API_KEY"):
            continue
        try:
            out = fn()
            watch_hits = sum(1 for sym in NSE_WATCHLIST.values() if out.get(sym, (None,))[0] is not None)
            if len(out) >= 10 and watch_hits:
                print(f"  NSE source {fn.__name__}: {len(out)} tickers, {watch_hits} watchlist matches")
                get_nse_table.source = NSE_SOURCE_NAMES[fn.__name__]
                if fn is _nse_mansa and watch_hits < len(NSE_WATCHLIST):
                    try:    # Mansa may lack new listings (e.g. QMRT); fill gaps from TradingView
                        for sym, row in _nse_tradingview().items():
                            if sym not in out and sym in NSE_WATCHLIST.values():
                                out[sym] = row
                    except Exception as e:
                        print(f"  ! tradingview gap-fill: {e}")
                return out
            print(f"  ! {fn.__name__}: unusable table ({len(out)} tickers, {watch_hits} watchlist matches)")
        except Exception as e:
            print(f"  ! {fn.__name__}: {e}")
    raise RuntimeError("all NSE sources failed")


def load_history(since=HISTORY_START):
    hist = defaultdict(dict)  # sym -> {date: price}
    if HISTORY_CSV.exists():
        with open(HISTORY_CSV, newline="") as f:
            for row in csv.DictReader(f):
                if since is None or row["date"] >= since:
                    hist[row["symbol"]][row["date"]] = float(row["price"])
    return hist


def save_history(hist):
    with open(HISTORY_CSV, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["date", "symbol", "price"])
        for sym, series in hist.items():
            for d, p in sorted(series.items()):
                wr.writerow([d, sym, p])


NSE_TREND_DAYS = 30
CHART_POINT_RE = re.compile(r'd\("(\d{4}-\d{2}-\d{2})"\),\s*([0-9.]+)\]')


def _nse_daily_closes(sym, days=NSE_TREND_DAYS):
    """Past daily closes {date: price} for one NSE ticker from afx.kwayisi.org's chart feed."""
    js = _http_get(f"https://afx.kwayisi.org/chart/nse/{sym.lower()}", retries=1, timeout=10)
    since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    return {d: float(p) for d, p in CHART_POINT_RE.findall(js) if d >= since and float(p) > 0}


def backfill_history(hist, days=NSE_TREND_DAYS, min_points=10, table=None):
    """Fill missing past closes so sparklines show a real trend instead of a single point."""
    if not _afx_up():
        print("  ... afx unreachable; keeping stored NSE history")
        return
    since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    for sym in NSE_WATCHLIST.values():
        if table is not None and table.get(sym, (None,))[0] is None:
            continue  # not listed / not in the current table (e.g. a pending IPO)
        if sum(1 for d in hist[sym] if d >= since) >= min_points:
            continue
        try:
            closes = _nse_daily_closes(sym, days)
        except Exception as e:
            print(f"  ! NSE backfill {sym}: {e}")
            continue
        for d, p in closes.items():
            hist[sym].setdefault(d, p)   # never overwrite prices we already stored
        if closes:
            print(f"  NSE backfill {sym}: {len(closes)} daily closes")


def collect_nse(table=None):
    # Preserve all collected dates so the watchlist trend can grow across runs.
    # The source parser already rejects malformed/currently unusable data.
    hist = load_history(since=None)
    if table is None:
        table = safe(get_nse_table, {}, "nse table")
    backfill_history(hist, table=table)
    if not table:
        # Keep showing the last known counters during a temporary runner/source outage.
        # The rows are marked stale below; legacy prices are only used when no current
        # table was collected, so the normal HISTORY_START accuracy guard remains intact.
        print("  ! NSE sources unavailable; using stored prices as stale fallback")
    rows = []
    for name, sym in NSE_WATCHLIST.items():
        price, pct_src, _, volume = table.get(sym, (None, None, None, None))
        if price is not None:
            hist[sym][TODAY] = price
        since = (datetime.now() - timedelta(days=NSE_TREND_DAYS)).strftime("%Y-%m-%d")
        series = [(d, p) for d, p in sorted(hist[sym].items()) if d >= since]
        cur = series[-1][1] if series else None
        pct30 = ((cur / series[0][1] - 1) * 100) if len(series) >= 2 and series[0][1] else None
        if pct_src is not None:
            pct = pct_src                              # last-session change from the source
        else:
            prev = series[-2][1] if len(series) >= 2 else None
            pct = ((cur - prev) / prev * 100) if (cur and prev) else None
        rows.append({"name": name, "sym": sym, "price": cur, "pct": pct, "volume": volume,
                     "pct30": pct30, "fresh": price is not None, "series": series,
                     "full_series": sorted(hist[sym].items())})
    if table or hist:
        save_history(hist)
    else:
        print("  ! No NSE data or history available; preserving existing history file")
    return rows


def nse_chart(rows):
    cards = []
    for r in rows:
        if r["price"] is None:
            subs = [("not found on NSE", None)]
        else:
            subs = [("1d " + fmt_pct(r["pct"]) + ("" if r["fresh"] else " (stale)"),
                     None if r["pct"] is None else r["pct"] >= 0)]
            if r.get("pct30") is not None:
                subs.append((f"30d {fmt_pct(r['pct30'])}", r["pct30"] >= 0))
        cards.append({"label": f"{r['sym']} | {r['name'][:18]}",
                      "value": "n/a" if r["price"] is None else f"KES {r['price']:.2f}",
                      "subs": subs, "ys": [p for _, p in r["series"]],
                      "up": (r["pct30"] >= 0) if r.get("pct30") is not None
                            else None if r["pct"] is None else r["pct"] >= 0})
    return sparkline_grid(cards, "NSE watchlist - last close and 30-day trend")


def global_tech():
    if yf is None:
        return []
    out = []
    for name, sym in GLOBAL_TECH.items():
        try:
            df = yf.Ticker(sym).history(period="1mo").dropna(subset=["Close"])
            h = df["Close"]
            if len(h) >= 2:
                ohlc = [(d.strftime("%Y-%m-%d"), float(o), float(hi), float(lo), float(c), float(v))
                        for d, o, hi, lo, c, v in zip(df.index, df["Open"], df["High"], df["Low"],
                                                      df["Close"], df["Volume"])]
                out.append({"name": name, "sym": sym, "series": h, "ohlc": ohlc,
                            "price": float(h.iloc[-1]),
                            "pct": float((h.iloc[-1] / h.iloc[-2] - 1) * 100),
                            "pct30": float((h.iloc[-1] / h.iloc[0] - 1) * 100)})
        except Exception:
            continue
    return out


def global_chart(rows):
    cards = [{"label": f"{r['sym']} | {r['name']}", "value": f"${r['price']:.2f}",
              "subs": [(f"1d {fmt_pct(r['pct'])}", r["pct"] >= 0), (f"30d {fmt_pct(r['pct30'])}", r["pct30"] >= 0)],
              "ys": r["series"].tolist(), "up": r["pct30"] >= 0} for r in rows]
    return sparkline_grid(cards, "Big tech - 30-day trend")


# ------------------------------------------------------------------ 2b. INVESTOR DESK
# TradingView's public scanner (already the fallback price source) also returns longer-horizon
# fields that a few weeks of stored closes cannot give: 52-week range, 50/200-day averages and
# 3/6/12-month performance. One request covers the whole watchlist.
TV_TECH_COLUMNS = ["close", "RSI", "SMA50", "SMA200", "price_52_week_high", "price_52_week_low",
                   "Perf.3M", "Perf.6M", "Perf.Y", "Recommend.All", "price_earnings_ttm",
                   "dividend_yield_recent"]
TV_TECH_CORE = ["close", "RSI", "SMA50", "SMA200", "Perf.3M", "Perf.Y"]
TV_TECH_KEYS = {"RSI": "rsi", "SMA50": "sma50", "SMA200": "sma200", "price_52_week_high": "high_52w",
                "price_52_week_low": "low_52w", "Perf.3M": "perf_3m", "Perf.6M": "perf_6m",
                "Perf.Y": "perf_1y", "Recommend.All": "rating", "price_earnings_ttm": "pe",
                "dividend_yield_recent": "div_yield", "close": "close"}


def _tv_technicals(columns):
    # Same request shape as _nse_tradingview (whole Kenya market), filtered here, so no
    # exchange prefix has to be guessed.
    r = requests.post("https://scanner.tradingview.com/kenya/scan", timeout=15, json={
        "filter": [], "range": [0, 200], "columns": columns},
        headers={"User-Agent": "Mozilla/5.0 (compatible; TechRadarAgent/2.0)"})
    r.raise_for_status()
    out, wanted = {}, set(NSE_WATCHLIST.values())
    for row in r.json().get("data", []):
        sym = row["s"].split(":")[-1]
        if sym not in wanted:
            continue
        rec = {}
        for col, val in zip(columns, row["d"]):
            if isinstance(val, (int, float)):
                rec[TV_TECH_KEYS[col]] = float(val)
        if rec:
            out[sym] = rec
    return out


def collect_nse_technicals():
    """{sym: {rsi, sma50, sma200, high_52w, low_52w, perf_3m, ...}} with a 5-day last-good cache."""
    cache = {}
    if NSE_TECH_CACHE.exists():
        try:
            cache = json.loads(NSE_TECH_CACHE.read_text(encoding="utf-8"))
        except ValueError:
            cache = {}
    data = None
    for cols in (TV_TECH_COLUMNS, TV_TECH_CORE):
        try:
            data = _tv_technicals(cols)
            if data:
                break
        except Exception as e:
            print(f"  ! tradingview technicals ({len(cols)} columns): {e}")
    if data:
        NSE_TECH_CACHE.write_text(json.dumps({"date": TODAY, "data": data}, indent=1), encoding="utf-8")
        return {"data": data, "as_of": TODAY, "stale": False, "source": "tradingview.com scanner"}
    if cache.get("data") and cache.get("date", "") >= (NOW - timedelta(days=5)).strftime("%Y-%m-%d"):
        print("  ... using cached NSE technicals")
        return {"data": cache["data"], "as_of": cache["date"], "stale": True,
                "source": "tradingview.com scanner (cached)"}
    return {"data": {}, "as_of": None, "stale": False, "source": None}


def build_investor_desk(nse, news, nse_market, corp, tech):
    """Indicators, 5-day estimates, matched news and a rule-based signal per watchlist counter."""
    market_items = [it for it in news.get("NSE & Kenya Markets", [])]
    all_items = [it for items in news.values() for it in items]
    market_intel.tag_news(all_items, NSE_ALIASES)
    tdata = (tech or {}).get("data") or {}
    upcoming = (corp or {}).get("upcoming") or []
    counters = []
    for r in nse:
        sym = r["sym"]
        series = r.get("full_series") or r.get("series") or []
        ind = market_intel.indicators(series, tdata.get(sym))
        market_intel.use_session_change(ind, r.get("pct"))   # same 1D figure as the briefing and Markets table
        fc = market_intel.forecast(series)
        matched = [it for it in all_items if sym in (it.get("tickers") or [])]
        matched.sort(key=lambda it: it.get("published") or "", reverse=True)
        sig = market_intel.signal(ind, fc, matched)
        corp_ev = [ev for ev in upcoming if (ev.get("ticker") or "").upper() == sym]
        counters.append({"sym": sym, "name": r["name"], "price": r.get("price"), "fresh": r.get("fresh"),
                         "series": market_intel.trading_series(series), "ind": ind, "fc": fc,
                         "signal": sig, "news": matched[:4], "corp": corp_ev[:1]})
    prices = {c["sym"]: c["price"] for c in counters if c["price"] is not None}
    syms, corr = market_intel.correlation_matrix({c["sym"]: c["series"] for c in counters})
    return {
        "counters": counters,
        "mood": market_intel.market_mood(market_items, nse_market),
        "market_news": sorted(market_items, key=lambda it: it.get("published") or "", reverse=True),
        "corr": {"syms": syms, "matrix": corr},
        "portfolio": market_intel.portfolio(PORTFOLIO, prices) if PORTFOLIO else None,
        "tech_source": (tech or {}).get("source"), "tech_as_of": (tech or {}).get("as_of"),
        "tech_stale": (tech or {}).get("stale"),
    }


def desk_notes(desk):
    """Optional AI note per counter, built only from the computed facts. Empty when no LLM."""
    facts = []
    for c in desk["counters"]:
        sig, ind, fc = c["signal"], c["ind"], c["fc"]
        if not sig:
            continue
        line = (f"{c['sym']} ({c['name']}): close KES {c['price']:.2f}; 20d {fmt_pct(ind.get('chg_20d'))}; "
                f"RSI {ind.get('rsi14') or 0:.0f}; vs 20d avg {fmt_pct(ind.get('vs_sma20'))}; "
                f"signal {sig['label']} ({sig['score']:+d}); 5d estimate {fmt_pct(fc and fc['exp_pct'])} "
                f"range {fmt_pct(fc and fc['low_pct'])} to {fmt_pct(fc and fc['high_pct'])}")
        if c["news"]:
            line += "; headlines: " + " | ".join(it["title"] for it in c["news"][:3])
        if c["corp"]:
            ev = c["corp"][0]
            line += f"; book closure in {ev.get('days')} days, DPS {ev.get('dps')}"
        facts.append(line)
    if not facts:
        return {}
    out = llm("You help a Nairobi investor review NSE holdings. For each counter write 2 short sentences: "
              "what the numbers and headlines say, and the main risk to watch. Use only the facts given, "
              "never invent figures or news, and never tell the reader to buy or sell. Reply with ONLY a "
              'JSON array like [{"sym":"COOP","note":"..."}].', "\n".join(facts), 900)
    return {row.get("sym"): row.get("note", "").strip() for row in _json_array(out)
            if isinstance(row, dict) and row.get("sym") and isinstance(row.get("note"), str)}


# ------------------------------------------------------------------ 3. GITHUB
def gh(path, params=None):
    h = {"Accept": "application/vnd.github+json", "User-Agent": "TechRadarAgent"}
    if GH_PAT:
        h["Authorization"] = f"Bearer {GH_PAT}"
    if GH_PAT:
        h["Authorization"] = "Bearer " + GH_PAT
    r = requests.get(f"https://api.github.com{path}", headers=h, params=params, timeout=15)
    r.raise_for_status()
    return r.json()


def push_details(repo, before, head):
    """Events no longer carry commits, so ask the API: (commit_count, latest_message)."""
    try:
        if before and set(before) != {"0"}:
            c = gh(f"/repos/{repo}/compare/{before}...{head}")
            msgs = [x["commit"]["message"].split("\n")[0] for x in c.get("commits", [])]
            return (c.get("total_commits") or len(msgs) or 1), (msgs[-1] if msgs else "")
        c = gh(f"/repos/{repo}/commits/{head}")
        return 1, c["commit"]["message"].split("\n")[0]
    except Exception:
        return 1, ""


def collect_github():
    user = gh(f"/users/{GITHUB_USER}")
    repos = gh(f"/users/{GITHUB_USER}/repos", {"per_page": 100, "sort": "pushed"})
    since = NOW - timedelta(days=14)
    per_day, pushes, repo_commits, lookups = Counter(), [], Counter(), 0
    # The Events API lags by hours and omits collaborator/PR-merge work, so read commits directly
    # from every repo recently pushed to (own + collaborator) instead.
    if GH_PAT:
        try:
            cand = gh("/user/repos", {"per_page": 30, "sort": "pushed",
                                      "affiliation": "owner,collaborator,organization_member"})
            groups = {}
            for rp in cand:
                if rp.get("pushed_at", "") < since.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"):
                    continue
                for c in gh(f"/repos/{rp['full_name']}/commits", {
                        "author": GITHUB_USER, "per_page": 100,
                        "since": since.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}):
                    ts = datetime.fromisoformat(c["commit"]["committer"]["date"].replace("Z", "+00:00")).astimezone(TZ)
                    g = groups.setdefault((rp["full_name"], ts.date()), {"n": 0, "ts": ts, "msg": ""})
                    g["n"] += 1
                    if ts >= g["ts"]:
                        g["ts"], g["msg"] = ts, c["commit"]["message"].split("\n")[0]
            if groups:
                for (name, day), g in sorted(groups.items(), key=lambda kv: kv[1]["ts"], reverse=True):
                    per_day[day] += g["n"]
                    repo_commits[name] += g["n"]
                    pushes.append((g["ts"].strftime("%d %b %H:%M"), name, g["n"], g["msg"]))
                langs = Counter(r["language"] for r in repos if r.get("language") and not r.get("fork"))
                return {"user": user, "repos": repos, "per_day": per_day, "pushes": pushes[:10],
                        "repo_commits": repo_commits, "langs": langs,
                        "stars": sum(r["stargazers_count"] for r in repos),
                        "total14": sum(per_day.values())}
        except Exception as e:
            print(f"  ! github commit scan failed ({e}); falling back to events feed")
            per_day, pushes, repo_commits = Counter(), [], Counter()
    events = gh(f"/users/{GITHUB_USER}/events", {"per_page": 100})
    for e in events:
        if e["type"] != "PushEvent":
            continue
        ts = datetime.fromisoformat(e["created_at"].replace("Z", "+00:00")).astimezone(TZ)
        if ts < since:
            continue
        p = e["payload"]
        if lookups < 25:
            n, msg = push_details(e["repo"]["name"], p.get("before"), p.get("head"))
            lookups += 1
        else:
            n, msg = p.get("size") or 1, ""
        per_day[ts.date()] += n
        repo_commits[e["repo"]["name"]] += n
        pushes.append((ts.strftime("%d %b %H:%M"), e["repo"]["name"], n, msg))
    langs = Counter(r["language"] for r in repos if r.get("language") and not r.get("fork"))
    return {"user": user, "repos": repos, "per_day": per_day, "pushes": pushes[:10],
            "repo_commits": repo_commits, "langs": langs,
            "stars": sum(r["stargazers_count"] for r in repos),
            "total14": sum(per_day.values())}


def github_charts(g):
    days = [(NOW - timedelta(days=i)).date() for i in range(13, -1, -1)]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(8.4, 3.2), gridspec_kw={"width_ratios": [2.2, 1]})
    vals = [g["per_day"].get(d, 0) for d in days]
    peak = max(vals) if vals else 0
    xs = list(range(len(days)))
    a1.bar(xs, vals, width=0.7, color=[GREEN if (v == peak and v > 0) else "#A7F3D0" for v in vals])
    for x, v in zip(xs, vals):
        if v:
            a1.text(x, v + peak * 0.03, str(v), ha="center", fontsize=7, color=NAVY, fontweight="bold")
    a1.set_xticks(xs[::2])
    a1.set_xticklabels([days[i].strftime("%d %b") for i in xs[::2]], rotation=0, fontsize=7)
    a1.grid(False, axis="x")
    a1.spines["left"].set_visible(False)
    a1.set_yticks([])
    ttl(a1, "Commits pushed - last 14 days", fontsize=10)
    top = g["langs"].most_common(6)
    if top:
        wedges, _ = a2.pie([c for _, c in top], colors=PALETTE,
                           wedgeprops={"width": 0.38, "edgecolor": "white"})
        a2.text(0, 0, f"{sum(g['langs'].values())}\ntagged repos", ha="center", va="center",
                fontsize=8, fontweight="bold", color=NAVY, fontfamily="DejaVu Serif")
        a2.legend(wedges, [f"{l} ({c})" for l, c in top], loc="upper center",
                  bbox_to_anchor=(0.5, -0.04), fontsize=6.8, frameon=False, ncol=2)
        ttl(a2, "Repo languages", fontsize=10)
    a2.grid(False)
    fig.tight_layout()
    return fig_to_image(fig)


# ------------------------------------------------------------------ 4. NEWS + COMMUNITY (dev.to)
def _plain(html_text, limit=300):
    """Feed summaries are HTML; keep the publisher's own text, trimmed at a word boundary."""
    txt = unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html_text or ""))).strip()
    txt = re.sub(r"\s*(The post .*? appeared first on .*|Continue reading.*|Read more.*)$", "", txt)
    if len(txt) > limit:
        txt = txt[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return txt


def _feed_item(e, feed):
    pub = None
    stamp = e.get("published_parsed") or e.get("updated_parsed")
    if stamp:
        pub = datetime(*stamp[:6], tzinfo=ZoneInfo("UTC")).astimezone(TZ).isoformat()
    title = e.title.strip()
    source = (e.get("source") or {}).get("title") or feed.feed.get("title") or ""
    if source and title.endswith(f" - {source}"):            # Google News appends " - Publisher"
        title = title[: -len(source) - 3]
    summary = _plain(e.get("summary"))
    if summary.lower().startswith(title.lower()[:40]):      # aggregators repeat the headline
        summary = ""
    return {"title": title, "url": e.get("link", ""), "source": source.strip(), "published": pub,
            "summary": summary}


def _parse_published(value):
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def _recent_items(items):
    """Only posts published within the last 7 days; undated posts are too risky to keep."""
    cutoff = NOW - NEWS_MAX_AGE
    return [i for i in items if (dt := _parse_published(i.get("published"))) and dt >= cutoff]


def _social_headline(text, limit=160):
    """First sentence of a post, trimmed at a word boundary; the rest becomes the summary."""
    text = _plain(text, limit=4000).replace("*", "")  # Telegram posts carry raw Markdown emphasis
    m = re.match(r"^.{3,%d}?[.!?](?=\s|$)" % (limit - 1), text)
    if m:
        title, rest = m.group(0).rstrip(), text[m.end():].strip()
    else:
        title = text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:")
        rest = text[len(title):].lstrip(" .;:,")
        if rest:
            title += "…"
    return title, _plain(rest, limit=320)


def _telegram_items(url, source, limit):
    """Parse t.me/s/<channel> HTML preview (public, no login) into news-shaped items."""
    r = requests.get(url, headers=NEWS_HEADERS, timeout=15)
    r.raise_for_status()
    blocks = re.findall(
        r'<div class="tgme_widget_message_wrap js-widget_message_wrap".*?'
        r'(?=<div class="tgme_widget_message_wrap js-widget_message_wrap"|$)', r.text, re.S)
    items = []
    for block in blocks:
        when = re.search(r'<time datetime="([^"]+)"', block)
        text = re.search(r'<div class="tgme_widget_message_text js-message_text"[^>]*>(.*?)</div>',
                         block, re.S)
        if not (when and text):
            continue
        title, summary = _social_headline(text.group(1))
        if not title:
            continue
        link = re.search(r'<a class="tgme_widget_message_date" href="([^"]+)"', block)
        stamp = _parse_published(when.group(1))
        items.append({"title": title, "url": link.group(1) if link else "",
                      "source": source, "published": stamp.astimezone(TZ).isoformat() if stamp else None,
                      "summary": summary})
    items.sort(key=lambda i: i["published"] or "", reverse=True)  # preview is oldest-first
    return items[:limit]


def _rss_source_items(url, source, limit):
    r = requests.get(url, headers=NEWS_HEADERS, timeout=12)
    r.raise_for_status()
    feed = feedparser.parse(r.content)
    items = []
    for e in feed.entries[:limit]:
        if e.get("title"):
            item = _feed_item(e, feed)
            item["source"] = source
            items.append(item)
    return items


def _load_news_cache():
    try:
        return json.loads(NEWS_CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _cached_news(name, cache):
    rec = cache.get(name) or {}
    fetched = _parse_published(rec.get("fetched_at"))
    if not fetched or NOW - fetched > NEWS_CACHE_MAX_AGE:
        return []
    out = []
    for item in _recent_items(rec.get("items") or []):
        item = dict(item)
        item["source"] = f"{item.get('source') or name} (cached)"
        out.append(item)
    return out


def _collect_markets_social(per_section):
    """Fresh fetch per source with a 48h last-good cache; one failure cannot break the run."""
    cache = _load_news_cache()
    items, seen = [], set()
    for name, spec in MARKETS_SOCIAL_SOURCES.items():
        fresh = []
        try:
            fetch = _telegram_items if spec["kind"] == "telegram" else _rss_source_items
            fresh = _recent_items(fetch(spec["url"], name, max(per_section, 8)))
        except Exception as e:
            print(f"  ! {name}: {e}")
        if fresh:
            cache[name] = {"fetched_at": NOW.isoformat(), "items": fresh}
        else:
            fresh = _cached_news(name, cache)
            if fresh:
                print(f"  ... {name}: using cached items")
        for item in fresh:
            key = (item.get("url") or "", item["title"].strip().lower())
            if key in seen:
                continue
            seen.add(key)
            items.append(item)
    cache = {name: rec for name, rec in cache.items() if name in MARKETS_SOCIAL_SOURCES}
    try:
        NEWS_CACHE.write_text(json.dumps(cache, indent=2), encoding="utf-8")
    except OSError as e:
        print(f"  ! news cache: {e}")
    items.sort(key=lambda i: i["published"] or "", reverse=True)
    return items[:per_section]


def collect_news(per_section=6):
    out = {}
    for section, urls in NEWS_FEEDS.items():
        items, seen = [], set()
        for u in urls:
            try:
                feed = feedparser.parse(requests.get(u, headers=NEWS_HEADERS,
                                                     timeout=10).content)
                for e in feed.entries[:5]:
                    key = (e.get("link") or "", e.title.strip().lower())
                    if e.get("title") and key not in seen:
                        seen.add(key)
                        items.append(_feed_item(e, feed))
            except Exception:
                continue
        items = _recent_items(items)
        items.sort(key=lambda i: i["published"] or "", reverse=True)   # newest first
        out[section] = items[:per_section]
    try:
        out["Markets & social"] = _collect_markets_social(per_section)
    except Exception as e:
        print(f"  ! markets & social: {e}")
        out["Markets & social"] = []
    return out


def _luma_event(x):
    ev, tk = x.get("event") or {}, x.get("ticket_info") or {}
    geo = ev.get("geo_address_info") or {}
    price = tk.get("price") or {}
    price_text = None
    if price.get("cents") is not None:
        price_text = f"{price.get('currency', '').upper()} {price['cents'] / 100:,.0f}".strip()
    hosts = [h.get("name") for h in x.get("hosts") or [] if h.get("name")]
    return {"name": ev.get("name", "").strip(), "url": f"https://lu.ma/{ev.get('url', '')}",
            "start": ev.get("start_at"), "end": ev.get("end_at"), "location_type": ev.get("location_type"),
            "city": geo.get("city"), "area": geo.get("sublocality") or geo.get("address"),
            "organizer": (x.get("calendar") or {}).get("name") or ", ".join(hosts[:2]),
            "cover": ev.get("cover_url"), "is_free": tk.get("is_free"), "price_text": price_text,
            "guests": x.get("guest_count"), "availability": x.get("registration_availability"),
            "near_capacity": tk.get("is_near_capacity"), "sold_out": tk.get("is_sold_out"),
            "spots": tk.get("spots_remaining"), "approval": tk.get("require_approval"), "source": "Luma"}


def _luma_events():
    """Upcoming Nairobi events from Luma's public discover feed (falls back to the city page's
    embedded data). Times are converted to Nairobi time. Nothing is inferred beyond what Luma lists."""
    headers = {"User-Agent": "Mozilla/5.0 (compatible; TechRadarAgent/1.0; personal use)"}
    entries = []
    try:
        r = requests.get("https://api.lu.ma/discover/get-paginated-events", headers=headers, timeout=15,
                         params={"discover_place_api_id": LUMA_PLACE_ID, "pagination_limit": 50})
        r.raise_for_status()
        entries = r.json().get("entries", [])
    except (requests.RequestException, ValueError) as e:
        print(f"  ! luma api: {e}")
    if not entries:
        html = _http_get("https://lu.ma/nairobi")
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
        if m:
            entries = (json.loads(m.group(1)).get("props", {}).get("pageProps", {})
                       .get("initialData", {}).get("data", {}).get("events", []))
    out = []
    for x in entries:
        ev = _luma_event(x)
        for k in ("start", "end"):
            if ev[k]:
                ev[k] = datetime.fromisoformat(ev[k].replace("Z", "+00:00")).astimezone(TZ).isoformat()
        if ev["name"] and ev["start"]:
            out.append(ev)
    return out


# Meetup's public "find" pages embed the event list (Apollo state); no key needed. Nairobi, Technology
# category plus two keyword searches that catch tech groups filed elsewhere.
MEETUP_SEARCHES = ("categoryId=546", "keywords=developers", "keywords=AI")
MEETUP_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36",
             "Accept-Language": "en"}
GDG_COUNTRY = "KE"


def _iso_tz(v):
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).astimezone(TZ).isoformat()
    except (TypeError, ValueError):
        return None


def _meetup_events():
    out, seen = [], set()
    for q in MEETUP_SEARCHES:
        try:
            r = requests.get(f"https://www.meetup.com/find/?{q}&location=ke--Nairobi&source=EVENTS",
                             headers=MEETUP_UA, timeout=20)
            r.raise_for_status()
            m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', r.text, re.S)
            ap = json.loads(m.group(1))["props"]["pageProps"]["__APOLLO_STATE__"] if m else {}
        except Exception as e:
            print(f"  ! meetup {q}: {e}")
            continue
        ref = lambda o: ap.get((o or {}).get("__ref", ""), {}) if isinstance(o, dict) else {}
        for k, e in ap.items():
            if not k.startswith("Event:") or e.get("id") in seen:
                continue
            url, title, start = e.get("eventUrl") or "", (e.get("title") or "").strip(), _iso_tz(e.get("dateTime"))
            if not (title and start and url.startswith("https://www.meetup.com/")):
                continue
            # Meetup's searches also return social and lifestyle groups; keep only tech ones.
            if not report_html.TECH_RE.search(f"{title} {ref(e.get('group')).get('name') or ''}"):
                continue
            seen.add(e.get("id"))
            photo = ref(e.get("displayPhoto") or e.get("featuredEventPhoto"))
            venue = ref(e.get("venue")) if isinstance(e.get("venue"), dict) else {}
            fee = e.get("feeSettings")
            out.append({"name": title, "url": url, "start": start, "end": _iso_tz(e.get("endTime")),
                        "location_type": "online" if e.get("eventType") == "ONLINE" else "offline",
                        "city": venue.get("city"), "area": venue.get("name"),
                        "organizer": ref(e.get("group")).get("name"),
                        "cover": photo.get("highResUrl") or photo.get("standardUrl"),
                        "is_free": fee is None, "price_text": (f"{fee.get('currency', '')} {fee.get('amount', '')}".strip()
                                                             if isinstance(fee, dict) else None),
                        "guests": (e.get("rsvps") or {}).get("totalCount"), "availability": None,
                        "source": "Meetup"})
        time.sleep(1)
    return out


def _gdg_events():
    """Google Developer Groups (gdg.community.dev): the public list of live events, Kenyan chapters only."""
    r = requests.get("https://gdg.community.dev/api/event/", params={"status": "Live"}, headers=MEETUP_UA, timeout=30)
    r.raise_for_status()
    out = []
    for x in r.json().get("results", []):
        ch = x.get("chapter") or {}
        url, title, start = x.get("url") or "", (x.get("title") or "").strip(), _iso_tz(x.get("start_date"))
        if ch.get("country") != GDG_COUNTRY or not (title and start and url.startswith("https://gdg.community.dev/")):
            continue
        online = bool(re.search(r"\b(virtual|online|webinar)\b", title, re.I))
        out.append({"name": title, "url": url, "start": start, "end": _iso_tz(x.get("end_date")),
                    "location_type": "online" if online else "offline", "city": ch.get("city"), "area": None,
                    "organizer": ch.get("title"), "cover": None, "is_free": None, "price_text": None,
                    "source": "GDG"})
    return out


def _event_key(ev):
    return (re.sub(r"[^a-z0-9]+", "", ev["name"].lower())[:40], (ev.get("start") or "")[:10])


def collect_events():
    """Upcoming Nairobi tech events from Luma, Meetup and Google Developer Groups, merged and de-duplicated
    (same title and day). Each source fails on its own; counts per source go in collect_events.counts."""
    merged, keys = [], set()
    collect_events.counts = {}
    for name, fn in (("Luma", _luma_events), ("Meetup", _meetup_events), ("GDG", _gdg_events)):
        try:
            evs = fn()
        except Exception as e:
            print(f"  ! {name} events: {e}")
            evs = []
        collect_events.counts[name] = len(evs)
        for ev in evs:
            k = _event_key(ev)
            if k not in keys:
                keys.add(k)
                merged.append(ev)
    print("  events: " + ", ".join(f"{k} {v}" for k, v in collect_events.counts.items()))
    return merged


collect_events.counts = {}


def _sub_of(url):
    m = re.search(r"/r/([^/]+)/", url or "")
    return m.group(1).lower() if m else ""


COMMUNITY_CACHE_DAYS = 3   # never show cached posts older than this as today's discussion
DEVTO_UA = {"User-Agent": "tech-radar-agent/2.1 (personal daily digest)", "Accept": "application/vnd.forem.api-v1+json"}


def _devto_posts(tag):
    """Most-reacted dev.to articles for a tag: the last day first, the last week for quiet tags."""
    for days in (1, 7):
        r = requests.get("https://dev.to/api/articles", params={"tag": tag, "top": days, "per_page": 5},
                         headers=DEVTO_UA, timeout=15)
        r.raise_for_status()
        posts = [{"title": a["title"], "url": a["url"], "score": a.get("positive_reactions_count"),
                  "comments": a.get("comments_count"), "author": (a.get("user") or {}).get("name"),
                  "published": a.get("published_at")}
                 for a in r.json() if a.get("title") and str(a.get("url", "")).startswith("https://dev.to/")]
        if posts:
            return posts[:5], days
    return [], None


def collect_community():
    """Top dev.to posts per tag, with a last-good cache no older than COMMUNITY_CACHE_DAYS."""
    cache = {}
    if COMMUNITY_CACHE.exists():
        try:
            cache = json.loads(COMMUNITY_CACHE.read_text(encoding="utf-8"))
        except Exception:
            cache = {}
    oldest = (NOW - timedelta(days=COMMUNITY_CACHE_DAYS)).strftime("%Y-%m-%d")
    out = {}
    collect_community.cached, collect_community.week = {}, []
    for label, tag in COMMUNITY_TAGS.items():
        posts = []
        try:
            posts, days = _devto_posts(tag)
            if days == 7:
                collect_community.week.append(label)
        except Exception as e:
            print(f"  ! dev.to #{tag}: {e}")
        if posts:
            cache[label] = {"date": TODAY, "posts": posts}
        else:
            hit = cache.get(label)
            if isinstance(hit, dict) and hit.get("date", "") >= oldest and hit.get("posts"):
                print(f"  ... #{tag}: using posts cached on {hit['date']}")
                posts = hit["posts"]
                collect_community.cached[label] = hit["date"]
        out[label] = posts
        time.sleep(1)
    cache = {k: v for k, v in cache.items() if isinstance(v, dict) and v.get("date", "") >= oldest}
    COMMUNITY_CACHE.write_text(json.dumps(cache), encoding="utf-8")
    return out


collect_community.cached, collect_community.week = {}, []


def reddit_chart(reddit):
    if not any(p["score"] is not None for v in reddit.values() for p in v):
        return None
    labels = [k for k, v in reddit.items() if v]
    scores = [sum(p["score"] or 0 for p in reddit[k]) for k in labels]
    comments = [sum(p["comments"] or 0 for p in reddit[k]) for k in labels]
    fig, ax = plt.subplots(figsize=(8, 2.8))
    x = range(len(labels))
    ax.bar([i - 0.2 for i in x], scores, 0.4, color=BLUE, label="Reactions (top 5)")
    ax.bar([i + 0.2 for i in x], comments, 0.4, color="#F59E0B", label="Comments (top 5)")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels)
    ttl(ax, "dev.to buzz by topic - today")
    ax.legend(frameon=False, fontsize=8)
    return fig_to_image(fig)


# ------------------------------------------------------------------ 5. MMFs, CORPORATE ACTIONS, WEEKLY MOVERS
def _pct_in(s):
    """First percentage found in a scraped cell ("10.95 %", "KES 1,260,520,052")."""
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*%", s or "")
    return float(m.group(1)) if m else None


def _serrari_table(url, min_cols=5):
    """Rows of a Serrari comparison table as cleaned cell lists (header removed)."""
    html = _http_get(url)
    out = []
    for r in parse_rows(html):
        cells = [re.sub(r"\s+", " ", c).strip() for c in r]
        if len(cells) < min_cols:
            continue
        if cells[0].lstrip("#↑↓↕ ").lower() in ("", "rank", "no.", "no"):
            continue
        out.append(cells)
    return out, html


def _load_mmf_history():
    if MMF_HISTORY.exists():
        try:
            return json.loads(MMF_HISTORY.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
    return {}


def _save_mmf_history(hist):
    MMF_HISTORY.write_text(json.dumps(hist, indent=2), encoding="utf-8")


def collect_mmfs():
    """Watched funds + the full MMF/special-fund universe, with daily history.

    Serrari republishes each manager's own published figure; the record keeps the
    manager's as-at date and never estimates a missing yield.
    """
    mmf_rows, mmf_html = _serrari_table(SERRARI_MMF_URL)
    special_rows, _ = _serrari_table(SERRARI_SPECIAL_URL)

    avg = None
    m = re.search(r"Average Index:\s*([\d.]+)%\s*across\s*(\d+)\s*funds", mmf_html)
    if m:
        avg = float(m.group(1))
    as_of = None
    plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", mmf_html))
    m = re.search(r"Data as of (\d{1,2} \w+ \d{4})", plain)
    if m:
        as_of = m.group(1)
    macro = {}
    for label, key in ((r"CBR\s*([\d.]+)\s*%", "cbr"), (r"Inflation \(YoY\)\s*([\d.]+)\s*%", "inflation"),
                       (r"USD/KES\s*([\d.]+)", "usdkes")):
        m = re.search(label, plain)
        if m:
            macro[key] = float(m.group(1))

    mmfs = {}
    for r in mmf_rows:
        company = r[1] if len(r) > 1 else ""
        if not company:
            continue
        mmfs[company.lower()] = {
            "name": r[5] if len(r) > 5 else company, "company": company,
            "yield": _pct_in(r[2]) if len(r) > 2 else None,
            "net": _pct_in(r[7]) if len(r) > 7 else None,
            "fee": _pct_in(r[6]) if len(r) > 6 else None,
            "aum": r[8] if len(r) > 8 else None, "min": r[4] if len(r) > 4 else None,
            "kind": "MMF",
        }
    special = {}
    for r in special_rows:
        fname = re.sub(r"(?<=\S)(?:Hot|Rising|New)$", "", r[1]).strip() if len(r) > 1 else ""
        if not fname:
            continue
        special[fname.lower()] = {
            "name": fname, "manager": r[2] if len(r) > 2 else "",
            "yield": _pct_in(r[4]) if len(r) > 4 else None,
            "net": _pct_in(r[5]) if len(r) > 5 else None,
            "aum": r[6] if len(r) > 6 else None, "min": r[7] if len(r) > 7 else None,
            "lock": r[8] if len(r) > 8 else None, "fee": _pct_in(r[9]) if len(r) > 9 else None,
            "risk": r[11] if len(r) > 11 else None, "kind": "Special fund",
        }

    hist = _load_mmf_history()
    cutoff = (NOW - timedelta(days=30)).date()
    watch = []
    for spec in MMF_WATCH:
        src = mmfs if spec["table"] == "mmf" else special
        key = spec["match"].lower()
        rec = next((v for k, v in src.items() if key in k or k in key), None)
        rec = dict(rec) if rec else {}
        rec.update(key=spec["key"], watch_name=spec["name"], manager=spec["manager"],
                   kind=spec["kind"], as_of=as_of, source="Serrari Group")
        if rec.get("yield") is not None:
            series = hist.setdefault(spec["key"], [])
            if not series or series[-1].get("date") != TODAY:
                series.append({"date": TODAY, "yield": rec["yield"], "net": rec.get("net")})
            else:
                series[-1].update({"yield": rec["yield"], "net": rec.get("net")})
            hist[spec["key"]] = series[-120:]
            older = [p for p in series if datetime.fromisoformat(p["date"]).date() <= cutoff]
            base = older[-1] if older else (series[0] if len(series) > 1 else None)
            rec["change30"] = (rec["yield"] - base["yield"]) if base else None
        else:
            rec["change30"] = None
        watch.append(rec)
    _save_mmf_history(hist)

    priced = sorted((v for v in mmfs.values() if v.get("yield") is not None),
                    key=lambda x: -x["yield"])
    for i, v in enumerate(priced, 1):
        v["rank"] = i
    return {"watch": watch, "mmfs": priced, "special": list(special.values()),
            "market_avg": avg, "as_of": as_of, "source": "Serrari Group",
            "source_url": SERRARI_MMF_URL, "history": hist, "macro": macro}


def _parse_date(s):
    """Tolerant parser for scraped announcement dates ('2 Dec 2025', '27-Nov-26')."""
    s = (s or "").strip()
    s = re.sub(r"^(On/about|on/about|On\s)\s*", "", s)
    s = s.replace("†", "").replace("*", "").strip()
    m = re.search(r"(\d{1,2})\s+([A-Za-z]{3,9})\s+(\d{4})", s)
    if m:
        for fmt in ("%d %Y %B", "%d %Y %b"):
            try:
                return datetime.strptime(f"{m.group(1)} {m.group(3)} {m.group(2)}", fmt).date()
            except ValueError:
                continue
    m = re.search(r"(\d{1,2})-([A-Za-z]{3})-(\d{2,4})", s)
    if m:
        yr = m.group(3) if len(m.group(3)) == 4 else "20" + m.group(3)
        try:
            return datetime.strptime(f"{m.group(1)} {yr} {m.group(2)}", "%d %Y %b").date()
        except ValueError:
            return None
    return None


def _divcal_record(company, ticker, dtype, dps, closure, payment, status, source):
    d = _parse_date(closure)
    if not d:
        return None
    m = re.search(r"\(([A-Z]{2,6})\)", company or "")
    return {"company": re.sub(r"\s*\([A-Z]{2,6}\)\s*", "", company or "").strip(),
            "ticker": (ticker or m.group(1) if m else ""), "type": dtype, "dps": dps,
            "closure": d, "closure_text": closure, "payment": _parse_date(payment),
            "payment_text": payment, "status": status, "source": source}


def collect_corporate_actions():
    """Upcoming and recent NSE book closures / dividends from public calendars.

    Serrari carries the full announced history; Business Radar's calendar is more
    promptly updated for new closures, so both are read and merged.
    """
    records = []
    try:
        rows, _ = _serrari_table(SERRARI_DIVCAL_URL, min_cols=7)
        for r in rows:
            if len(r) < 8 or r[0].lower() == "company":
                continue
            rec = _divcal_record(r[0], r[1], r[2], r[3], r[6], r[7], r[8] if len(r) > 8 else "",
                                 "Serrari NSE dividend calendar")
            if rec:
                records.append(rec)
    except Exception as e:
        print(f"  ! serrari dividend calendar: {e}")

    try:
        rows, _ = _serrari_table(BUSINESSRADAR_DIVCAL_URL, min_cols=6)
        for r in rows:
            if len(r) < 6 or r[0].lower() == "company":
                continue
            rec = _divcal_record(r[0], "", r[1], r[2], r[4], r[5], r[6] if len(r) > 6 else "",
                                 "Business Radar NSE dividend calendar")
            if rec:
                records.append(rec)
    except Exception as e:
        print(f"  ! businessradar dividend calendar: {e}")

    # Merge: same company + closure date is the same event; keep the first (Serrari
    # history first, Business Radar's newer rows fill gaps).
    merged, seen = [], set()
    for ev in records:
        key = (re.sub(r"[^a-z]", "", ev["company"].lower()), ev["closure"])
        if key in seen:
            continue
        seen.add(key)
        merged.append(ev)
    records = merged

    today = NOW.date()
    for ev in records:
        ev["days"] = (ev["closure"] - today).days
    upcoming = sorted((e for e in records if e["closure"] >= today), key=lambda x: x["closure"])
    recent = sorted((e for e in records if today - timedelta(days=45) <= e["closure"] < today),
                    key=lambda x: x["closure"], reverse=True)
    srcs = sorted({e["source"] for e in records})
    return {"upcoming": upcoming[:12], "recent": recent[:8], "all": records,
            "source": "; ".join(srcs) if srcs else "no source"}


def _afx_closes_fast(sym, days=45):
    """Single-attempt chart fetch: weekly movers polls ~70 counters, so retries are too costly."""
    since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    try:
        r = requests.get(f"https://afx.kwayisi.org/chart/nse/{sym.lower()}", timeout=8, headers={
            "User-Agent": "Mozilla/5.0 (compatible; TechRadarAgent/2.0; personal use)"})
        r.raise_for_status()
    except (requests.RequestException, ValueError):
        return {}
    return {d: float(p) for d, p in CHART_POINT_RE.findall(r.text) if d >= since and float(p) > 0}


def collect_weekly_movers(nse_table):
    """Best/worst NSE counters over the last 5 and 21 trading days (afx chart feed)."""
    today = TODAY
    prev = None
    if NSE_WEEKLY_CACHE.exists():
        try:
            prev = json.loads(NSE_WEEKLY_CACHE.read_text(encoding="utf-8"))
            if prev.get("date") == today:
                return prev
        except (OSError, ValueError):
            prev = None
    tickers = [k for k, v in (nse_table or {}).items() if v and v[0] is not None]
    if not _TV_PERF:    # Mansa won the price table; TradingView still supplies 1w/1m performance
        try:
            _nse_tradingview()
        except Exception as e:
            print(f"  ! tradingview weekly perf: {e}")
    tv = [dict(sym=s, **p) for s, p in _TV_PERF.items() if p.get("week") is not None]
    if len(tv) >= 10:
        out = [{"sym": p["sym"], "name": p["name"], "price": p["price"], "as_of": p["as_of"],
                "week": p["week"], "month": p.get("month")} for p in tv]
        out.sort(key=lambda x: -x["week"])
        cache = {"date": today, "as_of": max((x["as_of"] for x in out if x["as_of"]), default=None),
                 "movers": out, "count": len(out), "stale": False, "source": "tradingview.com"}
        NSE_WEEKLY_CACHE.write_text(json.dumps(cache, indent=2), encoding="utf-8")
        return cache
    if not _afx_up():
        if prev:
            print(f"  ... afx unreachable; using {prev.get('date')} weekly cache")
            prev = dict(prev)
            prev["stale"] = True
            return prev
        return {"date": today, "as_of": None, "movers": [], "count": 0, "stale": True}
    series = {}
    for i, sym in enumerate(tickers):
        closes = _afx_closes_fast(sym, days=45)
        pts = sorted(closes.items())
        if len(pts) >= 6:
            series[sym] = pts
        time.sleep(0.5)    # be polite: ~70 counters, and afx rate-limits bursts
    if len(series) < 10 and prev:
        print(f"  ... weekly movers: only {len(series)} counters read; using {prev.get('date')} cache")
        prev = dict(prev)
        prev["stale"] = True
        return prev
    out = []
    for sym, pts in series.items():
        last_d, last_p = pts[-1]
        w_base = pts[-6][1]
        m_base = pts[-22][1] if len(pts) >= 22 else pts[0][1]
        name = (nse_table.get(sym) or (None, None, "", None))[2]
        out.append({"sym": sym, "name": name, "price": last_p, "as_of": last_d,
                    "week": (last_p / w_base - 1) * 100 if w_base else None,
                    "month": (last_p / m_base - 1) * 100 if m_base else None})
    out.sort(key=lambda x: -(x["week"] if x["week"] is not None else -999))
    cache = {"date": today, "as_of": max((x["as_of"] for x in out), default=None),
             "movers": out, "count": len(out), "stale": False}
    NSE_WEEKLY_CACHE.write_text(json.dumps(cache, indent=2), encoding="utf-8")
    return cache


def mmf_chart(data):
    """Gross vs after-tax yield for the watched funds, with the market average."""
    watch = [w for w in data.get("watch") or [] if w.get("yield") is not None]
    if not watch:
        return None
    labels = [w["watch_name"].replace(" Money Market Fund", " MMF").replace(" Multi Asset", "")
              for w in watch]
    vals = [w["yield"] for w in watch]
    nets = [w["net"] if w.get("net") is not None else w["yield"] * 0.85 for w in watch]
    fig, ax = plt.subplots(figsize=(8, 3.2))
    x = list(range(len(watch)))
    ax.bar([i - 0.2 for i in x], vals, 0.4, color=BLUE, label="Published yield")
    ax.bar([i + 0.2 for i in x], nets, 0.4, color=TEAL, label="After 15% WHT")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=0, ha="center", fontsize=7.5)
    ax.set_ylabel("% p.a.")
    for i, v in enumerate(vals):
        ax.text(i - 0.2, v + 0.08, f"{v:.2f}", ha="center", va="bottom", fontsize=7, color=NAVY)
        ax.text(i + 0.2, nets[i] + 0.08, f"{nets[i]:.2f}", ha="center", va="bottom", fontsize=7, color=TEAL)
    avg = data.get("market_avg")
    if avg:
        ax.axhline(avg, color=AMBER, lw=1.4, ls="--")
        ax.text(0.995, avg, f"market avg {avg:.2f}%", color="#B45309", fontsize=7, ha="right", va="bottom",
                transform=ax.get_yaxis_transform(),
                bbox=dict(facecolor="white", edgecolor="none", alpha=0.9, pad=1.0))
    ttl(ax, "Watched funds - published yield vs after-tax")
    ax.margins(y=0.18)
    fig.tight_layout()
    return fig_to_image(fig)


def mmf_history_chart(data):
    hist = data.get("history") or _load_mmf_history()
    series = []
    for w in data.get("watch") or []:
        pts = hist.get(w["key"]) or []
        if len(pts) >= 2:
            series.append((w["watch_name"], [(datetime.fromisoformat(p["date"]), p["yield"])
                                             for p in pts[-60:]]))
    if not series:
        return None
    fig, ax = plt.subplots(figsize=(8, 3))
    ends = []
    for idx, (name, pts) in enumerate(series):
        color = PALETTE[idx % len(PALETTE)]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], marker="o", ms=2.6, lw=1.5, color=color)
        short = (name.replace(" Money Market Fund", " MMF").replace(" Multi Asset", "")
                 .replace(" (KES)", " KES"))
        ends.append([pts[-1][1], short, color, pts[-1][0]])
    # Stack end labels so funds with near-identical yields do not print over each other.
    ys = [p[1] for _, pts in series for p in pts]
    gap = max((max(ys) - min(ys)) * 0.075, 0.35)
    ends.sort(key=lambda r: r[0])
    placed = None
    for r in ends:
        y = r[0] + gap * 0.3
        if placed is not None and y < placed + gap:
            y = placed + gap
        placed = y
        ax.text(r[3], y, r[1], color=r[2], fontsize=7, ha="right", va="bottom",
                bbox=dict(facecolor="white", edgecolor="none", alpha=0.85, pad=0.4))
    ax.set_ylabel("% p.a.")
    ax.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=3, maxticks=6))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ttl(ax, "Yield history - stored daily readings")
    ax.margins(y=0.22, x=0.02)
    fig.tight_layout()
    return fig_to_image(fig)


def weekly_movers_chart(cache):
    movers = [m for m in (cache.get("movers") or []) if m.get("week") is not None]
    if not movers:
        return None
    rows = movers[:5] + movers[-5:][::-1]
    fig, ax = plt.subplots(figsize=(8, 3.4))
    labels = [f"{m['sym']}  {(m.get('name') or '')[:20]}" for m in rows]
    vals = [m["week"] for m in rows]
    ax.barh(list(range(len(rows))), vals, color=[GREEN if v >= 0 else RED for v in vals], alpha=0.85)
    ax.set_yticks(list(range(len(rows))))
    ax.set_yticklabels(labels, fontsize=8)
    ax.invert_yaxis()
    ax.axvline(0, color=GREY, lw=0.8)
    for i, v in enumerate(vals):
        ax.text(v + (0.15 if v >= 0 else -0.15), i, f"{v:+.2f}%", va="center",
                ha="left" if v >= 0 else "right", fontsize=7.5, color=NAVY, fontweight="bold")
    ttl(ax, "Best and worst NSE counters - last 5 trading days")
    fig.tight_layout()
    return fig_to_image(fig)


# ------------------------------------------------------------------ 6. ALERTS
def _load_alert_state():
    if not ALERT_STATE.exists():
        return {"last_run": None, "seen": []}
    try:
        state = json.loads(ALERT_STATE.read_text(encoding="utf-8"))
        return {"last_run": state.get("last_run"), "seen": list(state.get("seen", []))[-500:]}
    except (OSError, ValueError) as e:
        print(f"  ! alert state could not be read: {e}")
        return {"last_run": None, "seen": []}


def _save_alert_state(state):
    ALERT_STATE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def _add_alert(alerts, state, alert):
    if alert["id"] not in state["seen"]:
        alerts.append(alert)


def collect_alerts(state):
    alerts = []
    since = (datetime.fromisoformat(state["last_run"]) if state["last_run"]
             else NOW - timedelta(hours=1))

    if GH_PAT:
        notifications = safe(
            lambda: gh("/notifications", {"all": "false", "per_page": 50}),
            [], "github notifications")
        for item in notifications:
            updated = datetime.fromisoformat(item["updated_at"].replace("Z", "+00:00")).astimezone(TZ)
            if updated <= since or item.get("reason") not in {
                "mention", "assign", "review_requested", "security_alert"
            }:
                continue
            subject = item.get("subject", {})
            repo = item.get("repository", {}).get("full_name", "")
            _add_alert(alerts, state, {
                "id": f"notification:{item['id']}",
                "title": f"GitHub {item['reason'].replace('_', ' ')}: {subject.get('title', 'notification')}",
                "url": f"https://github.com/{repo}",
            })

    for event in safe(lambda: gh(f"/users/{GITHUB_USER}/events", {"per_page": 100}), [], "github activity"):
        created = datetime.fromisoformat(event["created_at"].replace("Z", "+00:00")).astimezone(TZ)
        if created <= since:
            continue
        event_type = event.get("type")
        repo = event.get("repo", {}).get("name", "")
        payload = event.get("payload", {})
        if event_type == "ReleaseEvent":
            release = payload.get("release", {})
            _add_alert(alerts, state, {
                "id": f"release:{release.get('id', event['id'])}",
                "title": f"New release in {repo}: {release.get('name') or release.get('tag_name', 'release')}",
                "url": release.get("html_url", f"https://github.com/{repo}/releases"),
            })
        elif event_type in {"IssuesEvent", "IssueCommentEvent", "PullRequestEvent"}:
            issue = payload.get("issue") or payload.get("pull_request") or {}
            _add_alert(alerts, state, {
                "id": f"github:{event['id']}",
                "title": f"GitHub activity in {repo}: {issue.get('title', event_type)}",
                "url": issue.get("html_url", f"https://github.com/{repo}"),
            })
        elif event_type == "PushEvent" and repo.lower().startswith(f"{GITHUB_USER.lower()}/"):
            _add_alert(alerts, state, {
                "id": f"push:{event['id']}",
                "title": f"New push to {repo} ({payload.get('size', 1)} commit(s))",
                "url": f"https://github.com/{repo}/commits/{payload.get('head', '')}",
            })

    for row in safe(collect_nse, [], "nse alerts"):
        if row["pct"] is not None and abs(row["pct"]) >= ALERT_MOVE_THRESHOLD:
            _add_alert(alerts, state, {
                "id": f"nse:{TODAY}:{row['sym']}:{row['pct']:.2f}",
                "title": f"NSE move: {row['sym']} {fmt_pct(row['pct'])}",
                "url": "https://www.nse.co.ke/",
            })
    for row in safe(global_tech, [], "global market alerts"):
        if abs(row["pct"]) >= ALERT_MOVE_THRESHOLD:
            _add_alert(alerts, state, {
                "id": f"global:{TODAY}:{row['sym']}:{row['pct']:.2f}",
                "title": f"Global tech move: {row['sym']} {fmt_pct(row['pct'])}",
                "url": f"https://finance.yahoo.com/quote/{row['sym']}",
            })

    news = safe(lambda: collect_news(per_section=10), {}, "keyword news")
    for section_name, items in news.items():
        for item in items:
            if any(k in item["title"].lower() for k in ALERT_KEYWORDS):
                _add_alert(alerts, state, {
                    "id": f"news:{item['url']}",
                    "title": f"{section_name}: {item['title']}",
                    "url": item["url"],
                })
    reddit = safe(collect_community, {}, "dev.to alerts")
    for section_name, items in reddit.items():
        for item in items:
            if any(k in item["title"].lower() for k in ALERT_KEYWORDS):
                _add_alert(alerts, state, {
                    "id": f"devto:{item['url']}",
                    "title": f"dev.to {section_name}: {item['title']}",
                    "url": item["url"],
                })
    return alerts


def send_alert_email(body):
    pw = os.environ.get("GMAIL_APP_PASSWORD")
    if not pw:
        print("GMAIL_APP_PASSWORD not set - email alert skipped.")
        return
    msg = MIMEMultipart()
    msg["Subject"] = f"TechWatch alert - {TODAY_PRETTY}"
    msg["From"], msg["To"] = SENDER_EMAIL, RECIPIENT_EMAIL
    msg.attach(MIMEText(body.replace("\n", "<br>"), "html"))
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as srv:
            srv.login(SENDER_EMAIL, pw)
            srv.sendmail(SENDER_EMAIL, RECIPIENT_EMAIL, msg.as_string())
        print("Alert email sent.")
    except (OSError, smtplib.SMTPException) as e:
        print(f"Alert email failed: {e}")


def send_telegram(body):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram credentials not set - Telegram alert skipped.")
        return
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": TELEGRAM_CHAT_ID, "text": body[:4000], "disable_web_page_preview": True},
            timeout=15,
        )
        r.raise_for_status()
        print("Telegram alert sent.")
    except requests.RequestException as e:
        print(f"Telegram alert failed: {e}")


def run_alerts():
    state = _load_alert_state()
    alerts = collect_alerts(state)
    if alerts:
        body = "\n".join(
            [f"TechWatch alerts - {TODAY_PRETTY}", ""] +
            [f"- {a['title']}\n  {a['url']}" for a in alerts[:20]]
        )
        send_alert_email(body)
        send_telegram(body)
        state["seen"] = (state["seen"] + [a["id"] for a in alerts])[-500:]
    else:
        print("No new alerts.")
    state["last_run"] = NOW.isoformat()
    _save_alert_state(state)


def takeaways(section, items):
    if not items:
        return ""
    heads = "\n".join(f"- {i['title']}" for i in items)
    return llm("You are a concise tech analyst. Reply with exactly 3 short bullet lines "
               "(start each with '- ', max 20 words each) on what matters most. No preamble.",
               f"Section: {section}\nHeadlines:\n{heads}", 200)


def _json_array(text):
    m = re.search(r"\[.*\]", text or "", re.S)
    if not m:
        return []
    try:
        data = json.loads(m.group(0))
        return data if isinstance(data, list) else []
    except ValueError:
        return []


def annotate_news(section_name, items):
    """Adds 'why' (one sentence) and 'impact' (high/medium/low) to each item, in place.
    Shown in the reports under an 'AI analysis' label, never as fact."""
    if not items:
        return
    listing = "\n".join(f"{i}. {it['title']} | {it.get('summary', '')[:220]}" for i, it in enumerate(items))
    out = llm("You are a sharp technology and markets analyst briefing a Nairobi software engineer who "
              "also invests. For each numbered item, explain in ONE sentence (max 28 words) why it matters, "
              "rate its impact as high, medium or low, and give a sentiment number from -1 (clearly bad "
              "news for the companies or market named) to 1 (clearly good news), 0 when neutral. Use only "
              "the information given; do not add facts, figures or names that are not in the item. Reply "
              'with ONLY a JSON array like [{"i":0,"why":"...","impact":"medium","sentiment":0.4}].',
              f"Section: {section_name}\n{listing}", 1100)
    for row in _json_array(out):
        try:
            it = items[int(row["i"])]
        except (KeyError, ValueError, IndexError, TypeError):
            continue
        _apply_item(it, row)


def _json_object(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return {}
    try:
        data = json.loads(m.group(0))
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def _news_batches(news, n=2):
    """Split the news sections into n groups of about the same number of stories, keeping their order."""
    secs = [(k, v) for k, v in news.items() if v]
    total = sum(len(v) for _, v in secs)
    out, cur, size = [], [], 0
    for k, v in secs:
        cur.append((k, v))
        size += len(v)
        if len(out) < n - 1 and size >= total * (len(out) + 1) / n:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def _apply_item(it, row):
    if isinstance(row.get("why"), str) and row["why"].strip():
        it["why"] = row["why"].strip()
    if str(row.get("impact", "")).lower() in ("high", "medium", "low"):
        it["impact"] = row["impact"].lower()
    try:
        sent = float(row.get("sentiment"))
        if -1 <= sent <= 1:
            it["llm_sentiment"] = sent
    except (TypeError, ValueError):
        pass


def analyze_news(news, batches=2):
    """Section takeaways plus a 'why', impact and sentiment for every story, in `batches` AI calls
    instead of two calls per section (Groq's free plan allows about 100 requests a day).
    Returns {section: "- line\n- line\n- line"}; the items are annotated in place. A batch whose
    reply can't be read falls back to the per-section calls."""
    take = {k: "" for k in news}
    for group in _news_batches(news, batches):
        listing = []
        for s_i, (sec, items) in enumerate(group):
            listing.append(f"## S{s_i}: {sec}")
            listing += [f"{i}. {it['title']} | {it.get('summary', '')[:200]}" for i, it in enumerate(items)]
        n_items = sum(len(v) for _, v in group)
        out = llm("You are a sharp technology and markets analyst briefing a Nairobi software engineer who also "
                  "invests. The stories are grouped in sections S0, S1 and so on. For each section write exactly "
                  "3 takeaways (max 20 words each) on what matters most. For each numbered story explain in ONE "
                  "sentence (max 28 words) why it matters, rate its impact as high, medium or low, and give a "
                  "sentiment number from -1 (clearly bad news for the companies or market named) to 1 (clearly "
                  "good news), 0 when neutral. Use only the information given; do not add facts, figures or names "
                  "that are not in the story. Reply with ONLY a JSON object like "
                  '{"sections":[{"s":0,"takeaways":["...","...","..."]}],'
                  '"items":[{"s":0,"i":0,"why":"...","impact":"medium","sentiment":0.4}]}.',
                  "\n".join(listing), 120 + 90 * len(group) + 60 * n_items)
        if not out:
            continue                      # AI unavailable: nothing to fall back to
        data = _json_object(out)
        rows, secs = data.get("items"), data.get("sections")
        if not isinstance(rows, list) or not isinstance(secs, list):
            for sec, items in group:      # unreadable reply: the older per-section calls
                take[sec] = takeaways(sec, items)
                annotate_news(sec, items)
            continue
        for row in secs:
            try:
                sec = group[int(row["s"])][0]
                lines = [str(x).strip().lstrip("-• ").strip() for x in row.get("takeaways") or [] if str(x).strip()]
            except (KeyError, ValueError, IndexError, TypeError):
                continue
            take[sec] = "\n".join(f"- {x}" for x in lines[:3])
        for row in rows:
            try:
                it = group[int(row["s"])][1][int(row["i"])]
            except (KeyError, ValueError, IndexError, TypeError):
                continue
            _apply_item(it, row)
    return take


def market_commentary(nse, glob, news):
    facts = [f"{r['sym']} ({r['name']}): ${r['price']:.2f}, 1d {fmt_pct(r['pct'])}, 30d {fmt_pct(r['pct30'])}"
             for r in glob]
    facts += [f"NSE {r['sym']} ({r['name']}): KES {r['price']:.2f}, {fmt_pct(r['pct'])}"
              for r in nse if r["price"] is not None]
    if not facts:
        return ""
    heads = [i["title"] for k in ("Tech Giants", "Fintech") for i in news.get(k, [])]
    return llm("You are a markets analyst. Write exactly 4 bullet lines ('- ', max 30 words each): best and "
               "worst performer, what may have influenced moves (ONLY if a headline supports it, otherwise say "
               "the cause is not visible in today's news), overall sentiment, and one risk or opportunity to "
               "investigate. Never invent numbers or events. No preamble.",
               "Market data:\n" + "\n".join(facts) + "\n\nToday's headlines:\n" + "\n".join(heads[:12]), 320)


# ------------------------------------------------------------------ 5. PDF BUILD (REDESIGN)
ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Title"], fontName=SERIF_B, fontSize=25,
                    textColor=colors.white, alignment=0, leading=29, spaceAfter=2)
SUB = ParagraphStyle("SUB", parent=ss["Normal"], fontName=SANS, fontSize=9.5, leading=13,
                     textColor=colors.HexColor("#CBD5E1"))
H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontName=SERIF_B, fontSize=15,
                    textColor=colors.HexColor(NAVY), spaceBefore=10, spaceAfter=5, leading=18,
                    keepWithNext=1)
H3 = ParagraphStyle("H3", parent=ss["Heading3"], fontName=SANS_B, fontSize=10,
                    textColor=colors.HexColor(NAVY), spaceBefore=9, spaceAfter=3, leading=13,
                    keepWithNext=1)
BODY = ParagraphStyle("BODY", parent=ss["Normal"], fontName=SANS, fontSize=9, leading=13,
                      textColor=colors.HexColor("#334155"), spaceAfter=3)
SMALL = ParagraphStyle("SMALL", parent=BODY, fontSize=8, leading=11, textColor=colors.HexColor(GREY))
CAPTION = ParagraphStyle("CAPTION", parent=SMALL, fontSize=7.5, leading=10,
                         textColor=colors.HexColor(GREY))
BUL = ParagraphStyle("BUL", parent=BODY, fontSize=9, leftIndent=11, bulletIndent=0, spaceAfter=3)
H4 = ParagraphStyle("H4", parent=BODY, fontName=SANS_B, fontSize=8, leading=10, spaceBefore=4,
                    spaceAfter=2, textColor=colors.HexColor("#0F1B33"), keepWithNext=1)

# ------------------------------------------------------------------ PDF DESIGN TOKENS
# The brief's palette (report_html uses the same values on its light surfaces).
B_NAVY, B_BLUE, B_TEAL = "#0F1B33", "#2F6FED", "#0EA5A0"
B_GREEN, B_RED, B_AMBER = "#12A150", "#E04848", "#D9820A"
B_PURPLE, B_BG, B_MUTED, B_LINE = "#7C4DFF", "#F6F8FB", "#64748B", "#E3E8EF"
B_SOFT_BLUE, B_SOFT_PURPLE, B_SOFT_AMBER, B_SOFT_GREEN = "#EEF4FF", "#F4F0FF", "#FFF7EB", "#EDFBF3"
B_INDIGO, B_GOLD = "#3B3FB6", "#E2B33C"

TBL = ParagraphStyle("TBL", parent=BODY, fontSize=8, leading=10.2, spaceAfter=0)
TBL_C = ParagraphStyle("TBL_C", parent=TBL, alignment=1)
TBL_R = ParagraphStyle("TBL_R", parent=TBL, alignment=2)
TBL_B = ParagraphStyle("TBL_B", parent=TBL, fontName=SANS_B)
TBL_B_C = ParagraphStyle("TBL_B_C", parent=TBL_B, alignment=1)
CARD_T = ParagraphStyle("CARD_T", parent=BODY, fontName=SANS_B, fontSize=9, leading=11,
                       textColor=colors.HexColor(B_NAVY), spaceAfter=1)
CARD_K = ParagraphStyle("CARD_K", parent=SMALL, fontSize=7, leading=9,
                       textColor=colors.HexColor(B_MUTED))
CARD_V = ParagraphStyle("CARD_V", parent=BODY, fontName=SERIF_B, fontSize=14, leading=16,
                       textColor=colors.HexColor(B_NAVY), spaceAfter=1)
CARD_S = ParagraphStyle("CARD_S", parent=SMALL, fontSize=7.5, leading=9.5)


def _anchor(key):
    """Zero-height marker that records the page a section starts on (two-pass contents)."""
    return _PageAnchor(key)


class _PageAnchor(Flowable):
    def __init__(self, key):
        super().__init__()
        self.key = key
        self.width = 1
        self.height = 1
        self.page = None

    def draw(self):
        self.page = self.canv.getPageNumber()


class _TechDoc(SimpleDocTemplate):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.section_pages = {}

    def afterFlowable(self, flowable):
        if isinstance(flowable, _PageAnchor) and flowable.page:
            self.section_pages[flowable.key] = flowable.page


def _p(text, style=BODY):
    return Paragraph(escape(latin(text)), style)


def _link(title, url, color=B_BLUE, bold=False):
    if not url:
        return escape(latin(title))
    t = escape(latin(title))
    if bold:
        return f'<font name="{SANS_B}" color="{color}"><a href="{escape(url)}">{t}</a></font>'
    return f'<a href="{escape(url)}" color="{color}">{t}</a>'


def _cell(text, style=TBL, bold=False, color=None, align=None):
    if align is not None:
        style = ParagraphStyle("tmp", parent=style, alignment=align)
    if color:
        style = ParagraphStyle("tmp2", parent=style, textColor=colors.HexColor(color))
    if bold:
        style = ParagraphStyle("tmp3", parent=style, fontName=SANS_B)
    return Paragraph(escape(latin(text)), style)


def _link_cell(title, url, style=TBL_B, color=B_BLUE):
    return Paragraph(_link(title, url, color=color, bold=True), style)


def _vol(v):
    if v is None or v == "":
        return "n/a"
    try:
        n = float(v)
    except (TypeError, ValueError):
        return str(v)
    if n >= 1e9:
        return f"{n / 1e9:.2f}B"
    if n >= 1e6:
        return f"{n / 1e6:.2f}M"
    if n >= 1e3:
        return f"{n / 1e3:.1f}K"
    return f"{n:,.0f}"


def _signed(p, digits=2):
    return "n/a" if p is None else f"{p:+.{digits}f}%"


def _tone(p):
    return B_GREEN if p is not None and p > 0 else B_RED if p is not None and p < 0 else B_MUTED


def _spark_image(series, width_mm=44, color=B_BLUE):
    """Tiny inline sparkline; returns a caption when there is not enough history."""
    pts = [float(v) for v in (series or []) if v is not None]
    if len(pts) < 2:
        return Paragraph("n/a", CAPTION)
    fig, ax = plt.subplots(figsize=(2.9, 0.55))
    ax.plot(range(len(pts)), pts, color=color, lw=1.4)
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.grid(False)
    fig.tight_layout(pad=0.05)
    return fig_to_image(fig, width_mm=width_mm)


def _table(header, rows, widths_mm, *, font=8, header_bg=B_NAVY, mono_cols=(), align=None,
           repeat=1, row_pad=4):
    t = Table([header] + rows, colWidths=[w * mm for w in widths_mm], repeatRows=repeat)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_bg)),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), SANS_B),
        ("FONTNAME", (0, 1), (-1, -1), SANS),
        ("FONTSIZE", (0, 0), (-1, -1), font),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(B_BG)]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor(B_LINE)),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), row_pad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), row_pad),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    for c in mono_cols:
        style.append(("FONTNAME", (c, 1), (c, -1), MONO))
    if align:
        for c, a in enumerate(align):
            style.append(("ALIGN", (c, 1), (c, -1), a))
    t.setStyle(TableStyle(style))
    return t


def _chart_block(img, caption=None, keep=True):
    block = [Spacer(1, 4), img]
    if caption:
        block.append(P(caption, CAPTION))
    return KeepTogether(block) if keep else block


def _news_key(it):
    url = (it.get("url") or "").strip()
    if url:
        return ("u", url.split("#")[0].rstrip("/").lower())
    return ("t", re.sub(r"\s+", " ", it.get("title") or "").lower(), (it.get("published") or "")[:10])


def _dedupe_news(items):
    seen, out, dup = set(), [], 0
    for it in items:
        k = _news_key(it)
        if k in seen:
            dup += 1
            continue
        seen.add(k)
        out.append(it)
    return out, dup


def _dedupe_ops(ops):
    seen, out, dup = set(), [], 0
    for o in ops:
        k = (re.sub(r"\s+", " ", o.get("title") or "").lower(), (o.get("url") or ""))
        if k in seen:
            dup += 1
            continue
        seen.add(k)
        out.append(o)
    return out, dup


def _news_item(it, show_summary=True):
    col = report_html.DESK_HEX.get(it["desk"], B_BLUE)
    flags = list(news_tags(it))
    if "breaking" in it.get("flags", []):
        flags.append(pill("Breaking", B_RED))
    if "high" in it.get("flags", []):
        flags.append(pill("High priority", "#B45309"))
    if "funding" in it.get("flags", []):
        flags.append(pill("Funding / M&A", "#B45309"))
    if it.get("desk") == "NSE & Kenya Markets" and it.get("sentiment") is not None:
        flags.append(_tone_word(it["sentiment"]))
    if it.get("tickers"):
        flags.append(pill(" ".join(it["tickers"]), B_INDIGO))
    head = f'<font name="{SANS_B}" size="7" color="{col}">{escape(it["desk"].upper())}</font>   ' + " ".join(flags)
    out = [Paragraph(head, SMALL)]
    out.append(Paragraph(f'<font name="{SANS_B}" size="10">{link_markup(it["title"], it.get("url", ""))}</font>', BODY))
    dt = it.get("dt") or report_html.parse_dt(it.get("published"))
    meta = f'{escape(latin(it.get("source") or ""))} · {escape(report_html.ago(dt, NOW))}'
    if dt is not None:
        meta += f' · {dt.strftime("%d %b %Y %H:%M")} EAT'
    out.append(Paragraph(meta, CAPTION))
    if show_summary and it.get("summary"):
        out.append(Paragraph(escape(latin(trunc(it["summary"], 340))), SMALL))
    if it.get("why"):
        out.append(Paragraph(f'<font color="{B_PURPLE}"><b>Why it matters (AI):</b></font> '
                            f'{escape(latin(it["why"]))}', BODY))
    out.append(Spacer(1, 5))
    return KeepTogether(out)


def _news_groups(items):
    groups = {k: [] for k in ("Kenya tech", "Markets", "Global tech", "Social/analysis")}
    for it in items:
        groups[news_theme(it)].append(it)
    return groups


def _reg_status(ev):
    av = str(ev.get("availability") or "").lower()
    if ev.get("sold_out"):
        return "Sold out", B_RED
    if ev.get("register_now"):
        return "Register soon", B_RED
    if "wait" in av:
        return "Waitlist", B_AMBER
    if "open" in av:
        return "Open", B_GREEN
    if ev.get("spots") is not None:
        return f"{ev['spots']} left", B_GREEN
    return trunc(ev.get("availability") or "-", 18), B_MUTED


def _event_price(ev):
    if ev.get("is_free"):
        return "Free"
    return ev.get("price_text") or "Paid"


def _event_venue(ev):
    return "Online" if ev.get("online") else (ev.get("area") or ev.get("city") or "-")


def _events_section(prep):
    evs = sorted(prep.get("events") or [], key=lambda x: x["dt"])
    s = [_anchor("events")]
    s += section("5  Nairobi Technology Events", 60, "events")
    s.append(P(f"{len(evs)} upcoming event{'s' if len(evs) != 1 else ''} from Luma, Meetup and Google Developer Groups. "
              "Registration, price and venue are exactly what the event page listed at collection time.",
              CAPTION))
    if not evs:
        s.append(callout([P("No upcoming Nairobi events were returned by the connected feed.", H3),
                         P("This is an empty source result, not a zero-event calendar. Instagram, WhatsApp, "
                           "LinkedIn and Microsoft Events are not connected, so events from those platforms "
                           "would not appear here.", BODY)], B_AMBER, B_SOFT_AMBER))
        return s
    rows = []
    for ev in evs[:20]:
        status, color = _reg_status(ev)
        rows.append([
            Paragraph(f'<b>{ev["dt"]:%a %d %b %Y}</b><br/>{ev["dt"]:%H:%M} EAT<br/>'
                      f'<font color="{B_MUTED}">{report_html.until(ev["dt"], NOW)}</font>', SMALL),
            Paragraph(_link(ev["name"], ev.get("url", ""), bold=True) +
                      f'<br/><font color="{B_MUTED}">{escape(latin(ev.get("organizer") or ev.get("source") or "Luma"))}</font>', TBL),
            Paragraph(escape(latin(_event_venue(ev))), SMALL),
            Paragraph(escape(latin(_event_price(ev))), SMALL),
            Paragraph(f'<font color="{color}"><b>{status}</b></font>', SMALL),
        ])
    s.append(_table(["When (EAT)", "Event / organizer", "Venue", "Price", "Registration"], rows,
                   [28, 64, 34, 22, 32]))
    s.append(P("Sources: Luma, Meetup and Google Developer Groups public listings for Nairobi. Instagram, WhatsApp, LinkedIn and Microsoft "
              "Events are not connected yet, so no events from those platforms are listed. Verify the "
              "event page before travelling; registration status can change after collection.",
              CAPTION))
    return s


def _cover(ctx, prep, brief, page_map):
    desk = ctx.get("desk") or {}
    mood = desk.get("mood")
    sigs = [c["signal"]["label"] for c in desk.get("counters") or [] if c.get("signal")]
    chips = [("NSE market mood", f"{mood['index']} · {mood['label']}" if mood else "n/a",
              f"{mood['adv']} up · {mood['dec']} down last session" if mood else "no breadth data",
              B_GOLD if not mood else ("#34D399" if mood["index"] >= 60 else "#F87171" if mood["index"] <= 40
                                       else B_GOLD))]
    chips.append(("Watchlist signals", f"{sigs.count('Positive')} · {sigs.count('Neutral')} · {sigs.count('Negative')}"
                  if sigs else "n/a", "positive · neutral · negative" if sigs else "history still building",
                  "#7DD3FC"))
    mmf = ctx.get("mmf") or {}
    best = max([w for w in mmf.get("watch") or [] if w.get("yield") is not None], key=lambda w: w["yield"],
               default=None)
    chips.append(("Best watched fund", f"{best['yield']:.2f}%" if best else "n/a",
                  trunc(best["watch_name"], 40) if best else "MMF feed unavailable", "#A78BFA"))
    s = [_Hero("Markets & Tech Radar",
               f"{TODAY_PRETTY}  ·  {LOCATION['name']}  ·  as of {NOW.strftime('%H:%M')} EAT", chips),
         Spacer(1, 5)]
    if brief:
        status = Table([[Paragraph(pill("AI BRIEF", B_GREEN), SMALL),
                         Paragraph(f"Generated by {escape(LLM_NAME)} from this run's data. Facts above are "
                                   f"observations; the brief is interpretation, not new data.", SMALL)]],
                        colWidths=[30 * mm, 150 * mm])
        status.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(B_SOFT_GREEN)),
                                   ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#BBF7D0")),
                                   ("LINEBEFORE", (0, 0), (0, -1), 3, colors.HexColor(B_GREEN)),
                                   ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                   ("LEFTPADDING", (0, 0), (-1, -1), 8),
                                   ("TOPPADDING", (0, 0), (-1, -1), 5),
                                   ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    else:
        status = Table([[Paragraph(pill("DATA ONLY", B_AMBER), SMALL),
                         Paragraph("<b>AI analysis unavailable - data only.</b> No AI-generated text is shown; "
                                   "every figure below is collected data from the connected sources.", SMALL)]],
                        colWidths=[30 * mm, 150 * mm])
        status.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(B_SOFT_AMBER)),
                                   ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#FDE68A")),
                                   ("LINEBEFORE", (0, 0), (0, -1), 3, colors.HexColor(B_AMBER)),
                                   ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                   ("LEFTPADDING", (0, 0), (-1, -1), 8),
                                   ("TOPPADDING", (0, 0), (-1, -1), 5),
                                   ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    s.append(status)
    s.append(Spacer(1, 5))

    # Executive briefing: real AI brief when the service produced one, otherwise the honest state.
    s.append(_anchor("exec"))
    s += section("1  Executive Briefing", 40, "exec")
    if brief:
        s.append(callout([P("EXECUTIVE BRIEFING  ·  AI INTERPRETATION", H3)]
                        + [bullet(l) for l in brief.splitlines() if l.strip()]
                        + [P(f"AI summary of the data in this report ({LLM_NAME}). Not investment advice.",
                             SMALL)], B_PURPLE, B_SOFT_PURPLE))
    else:
        snap = []
        mk = [r for r in (ctx.get("nse_market") or []) if r.get("pct") is not None]
        if mk:
            best = max(mk, key=lambda r: r["pct"])
            worst = min(mk, key=lambda r: r["pct"])
            snap.append(f"NSE: {best['sym']} {fmt_pct(best['pct'])} best, {worst['sym']} {fmt_pct(worst['pct'])} worst.")
        mmf = ctx.get("mmf") or {}
        if mmf.get("market_avg") is not None:
            snap.append(f"MMF: market average {mmf['market_avg']:.2f}% p.a. across "
                        f"{len(mmf.get('mmfs') or [])} shilling funds.")
        items = (prep or {}).get("items") or []
        if items:
            snap.append("Top story: " + trunc(items[0]["title"], 150) + ".")
        s.append(callout([P("EXECUTIVE BRIEFING  ·  DATA ONLY", H3),
                         P("AI analysis unavailable - data only. The analysis service did not return a brief, "
                           "so this page uses the data below instead of generated prose.", BODY)]
                        + [bullet(x) for x in snap] if snap else
                        [P("EXECUTIVE BRIEFING  ·  DATA ONLY", H3),
                         P("AI analysis unavailable - data only. No analysis service output was available.", BODY)],
                        B_AMBER, B_SOFT_AMBER))

    # Data-derived top 3 (no generated prose).
    takeaways = []
    scored = [c for c in desk.get("counters") or [] if c.get("signal")]
    if scored:
        hi = max(scored, key=lambda c: c["signal"]["score"])
        lo = min(scored, key=lambda c: c["signal"]["score"])
        line = f"Watchlist: strongest signal {hi['sym']} ({hi['signal']['label'].lower()}, {hi['signal']['score']:+d})"
        if lo is not hi:
            line += f"; weakest {lo['sym']} ({lo['signal']['label'].lower()}, {lo['signal']['score']:+d})"
        takeaways.append(line + ". Details in the Investor Desk.")
    mk = [r for r in (ctx.get("nse_market") or []) if r.get("pct") is not None]
    if mk:
        m = max(mk, key=lambda r: abs(r["pct"]))
        takeaways.append(f"NSE: {m['sym']} {fmt_pct(m['pct'])} is the largest 1-day move in the {len(mk)}-counter market.")
    glob = ctx.get("glob") or []
    if glob:
        g = max(glob, key=lambda r: abs(r.get("pct30") or r.get("pct") or 0))
        takeaways.append(f"Global: {g['sym']} {fmt_pct(g.get('pct30'))} over 30 days "
                        f"({fmt_pct(g.get('pct'))} today).")
    mmf = ctx.get("mmf") or {}
    watched = [w for w in mmf.get("watch") or [] if w.get("yield") is not None]
    if watched:
        w = max(watched, key=lambda x: x["yield"])
        takeaways.append(f"MMF: {w['watch_name']} publishes {w['yield']:.2f}% "
                        f"(after tax {w.get('net'):.2f}%)." if w.get("net") is not None else
                        f"MMF: {w['watch_name']} publishes {w['yield']:.2f}%.")
    elif mmf.get("market_avg") is not None:
        takeaways.append(f"MMF: market average {mmf['market_avg']:.2f}% p.a.")
    else:
        takeaways.append("MMF yields: unavailable from the connected feed.")
    cover = takeaway_box(takeaways[:3])
    if cover:
        s += [cover, Spacer(1, 6)]

    # Weather, then KPI tiles.
    weather = ctx.get("weather")
    if weather:
        c, d = weather["current"], weather["daily"]
        s += [P(f"{LOCATION['name']} weather - today", H3),
              kpi_row([("Now", f"{c['temperature_2m']:.0f}° C"),
                       ("High / Low", f"{d['temperature_2m_max'][0]:.0f}° / {d['temperature_2m_min'][0]:.0f}° C"),
                       ("Conditions", WMO.get(c["weather_code"], "-")),
                       ("Rain chance", f"{d['precipitation_probability_max'][0]}%"),
                       ("Wind", f"{c['wind_speed_10m']:.0f} km/h")]), Spacer(1, 5)]
    mk = [r for r in (ctx.get("nse_market") or []) if r.get("pct") is not None]
    adv = sum(1 for r in mk if r["pct"] > 0)
    dec = sum(1 for r in mk if r["pct"] < 0)
    tiles = [("NSE ADV / DEC", f"{adv} / {dec}", f"{len(mk) - adv - dec} unchanged", None)]
    if glob := ctx.get("glob") or []:
        up = [r for r in glob if (r.get("pct") or 0) > 0]
        down = [r for r in glob if (r.get("pct") or 0) < 0]
        tiles.append(("GLOBAL 1D UP / DOWN", f"{len(up)} / {len(down)}",
                      f"{len(glob)} quotes", None))
    mmf = ctx.get("mmf") or {}
    if mmf.get("market_avg") is not None:
        tiles.append(("MMF MARKET AVG", f"{mmf['market_avg']:.2f}%",
                      f"{len(mmf.get('watch') or [])} watched funds", None))
    else:
        tiles.append(("MMF MARKET AVG", "n/a", "no published average", None))
    items, dup = _dedupe_news((prep or {}).get("items") or [])
    tiles.append(("NEWS STORIES", f"{len(items)}", f"{dup} duplicate(s) removed", None))
    if (prep or {}).get("events"):
        tiles.append(("UPCOMING EVENTS", f"{len(prep['events'])}", "Luma, Meetup, GDG", None))
    else:
        tiles.append(("UPCOMING EVENTS", "0", "no feed data", None))
    strip = kpi_tiles(tiles)
    if strip:
        s += [strip, Spacer(1, 6)]

    # Compact contents: section, data summary, page (filled by the second pass).
    s.append(P("Contents", H3))
    rows = []
    labels = [
        ("1", "Executive Briefing", "AI brief or data-only state, top 3 takeaways, weather, KPIs", "exec"),
        ("2", "Investor Desk", f"{len((ctx.get('desk') or {}).get('counters') or [])} counters: signals, "
                               "5-day ranges, news tone", "desk"),
        ("3", "Kenyan Stock Market", f"{len(ctx.get('nse') or [])} watchlist, breadth, movers, actions", "nse"),
        ("4", "Technology & Business News", f"{len(items)} deduplicated stories, 4 themes", "news"),
        ("5", "Nairobi Technology Events", f"{len((prep or {}).get('events') or [])} upcoming events", "events"),
        ("6", "Global Technology Stocks", f"{len(ctx.get('glob') or [])} quotes, 30-day performance", "global"),
        ("7", "MMFs & Special Funds", f"{len((ctx.get('mmf') or {}).get('watch') or [])} watched, full universe", "mmf"),
        ("8", "Developer Intelligence & Community", "GitHub activity + dev.to community posts", "dev"),
        ("9", "Opportunities & Watchlist", f"{len((prep or {}).get('ops') or [])} rule-built leads", "ops"),
        ("A", "Appendix", "Data-source status and generation metadata", "appendix"),
    ]
    def pg(k):
        return page_map.get(k, "—")
    half = (len(labels) + 1) // 2
    for i in range(half):
        left = labels[i]
        right = labels[i + half] if i + half < len(labels) else None

        def cell(lbl):
            if not lbl:
                return ""
            return (f'<font name="{SANS_B}" color="{B_BLUE}">{lbl[0]}</font>  '
                    f'<b>{escape(lbl[1])}</b><br/><font color="{B_MUTED}">{escape(lbl[2])}</font>'
                    f'<br/><font color="{B_TEAL}" size="7">p. {pg(lbl[3])}</font>')
        rows.append([Paragraph(cell(left), SMALL), Paragraph(cell(right), SMALL)])
    t = Table(rows, colWidths=[90 * mm, 90 * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                          ("LEFTPADDING", (0, 0), (-1, -1), 2),
                          ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                          ("TOPPADDING", (0, 0), (-1, -1), 2),
                          ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    s.append(t)
    s.append(Paragraph("How to read this report: <b>blue</b> is observed data and source links; "
              "<font color='%s'><b>purple</b></font> is AI interpretation; <font color='%s'><b>teal</b></font> "
              "is community opinion; grey is unavailable. Values are never inferred when a source is missing."
              % (B_PURPLE, B_TEAL), CAPTION))
    return s


# ------------------------------------------------------------------ COMPATIBILITY HELPERS
# The original PDF helpers are kept so existing call sites and the rest of the module keep working.
P = _p


def section(title, need_mm=70, key=None):
    """Numbered section header; CondPageBreak moves the whole heading block if space is short.

    The page anchor is placed *after* the page break so the recorded page is the
    page the heading actually lands on (not the page it was pushed from).
    """
    out = [CondPageBreak(need_mm * mm)]
    if key:
        out.append(_PageAnchor(key))
    num, _, rest = title.partition("  ")
    if not rest:
        num, rest = "", title
    badge = Paragraph(f'<font name="{SANS_B}" size="11" color="white">{escape(num)}</font>',
                      ParagraphStyle("badge", parent=BODY, alignment=1, leading=13))
    head = Table([[badge, Paragraph(escape(rest), H2)]],
                 colWidths=[(10 if len(num) <= 2 else 24) * mm, (170 if len(num) <= 2 else 156) * mm])
    head.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), colors.HexColor(B_NAVY)),
                              ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                              ("LEFTPADDING", (1, 0), (1, 0), 8), ("LEFTPADDING", (0, 0), (0, 0), 2),
                              ("RIGHTPADDING", (0, 0), (0, 0), 2),
                              ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                              ("LINEBELOW", (1, 0), (1, 0), 1.2, colors.HexColor(B_BLUE))]))
    out.append(KeepTogether([Spacer(1, 4), head, Spacer(1, 7)]))
    return out


class _Hero(Flowable):
    """Cover header drawn on the canvas: gradient band, radar rings and three headline chips."""

    def __init__(self, title, subtitle, chips, width=180 * mm, height=64 * mm):
        super().__init__()
        self.title, self.subtitle, self.chips = title, subtitle, chips
        self.width, self.height = width, height

    def wrap(self, aw, ah):
        return self.width, self.height

    def draw(self):
        c, w, h = self.canv, self.width, self.height
        c.saveState()
        p = c.beginPath()
        p.roundRect(0, 0, w, h, 4 * mm)
        c.clipPath(p, stroke=0, fill=0)
        c.linearGradient(0, h, w, 0, (colors.HexColor("#0B1430"), colors.HexColor("#1B2A6B"),
                                      colors.HexColor("#2F3FB0")), extend=True)
        # radar motif
        cx, cy = w - 32 * mm, h - 30 * mm
        c.setStrokeColor(colors.white)
        for i, r in enumerate((10, 19, 28, 37, 46)):
            c.setStrokeAlpha(0.20 - i * 0.03)
            c.setLineWidth(0.8)
            c.circle(cx, cy, r * mm, stroke=1, fill=0)
        c.setStrokeAlpha(0.12)
        c.line(cx - 48 * mm, cy, cx + 48 * mm, cy)
        c.line(cx, cy - 48 * mm, cx, cy + 48 * mm)
        c.setFillColor(colors.HexColor("#7DD3FC"))
        c.setFillAlpha(0.18)
        c.wedge(cx - 46 * mm, cy - 46 * mm, cx + 46 * mm, cy + 46 * mm, 20, 38, stroke=0, fill=1)
        c.setFillAlpha(1)
        for dx, dy, col in ((14, 9, B_GOLD), (-18, 16, "#34D399"), (27, 1, "#F87171"), (-31, -3, "#7DD3FC")):
            c.setFillColor(colors.HexColor(col))
            c.circle(cx + dx * mm, cy + dy * mm, 1.3 * mm, stroke=0, fill=1)
        # text
        c.setFillColor(colors.HexColor(B_GOLD))
        c.setFont(SANS_B, 7.5)
        c.drawString(10 * mm, h - 11 * mm, "TECHWATCH  ·  DAILY INTELLIGENCE")
        c.setFillColor(colors.white)
        c.setFont(SERIF_B, 24)
        c.drawString(10 * mm, h - 22 * mm, self.title)
        c.setFont(SANS, 9)
        c.setFillColor(colors.HexColor("#C7D2FE"))
        c.drawString(10 * mm, h - 29 * mm, self.subtitle)
        # chips
        n = max(len(self.chips), 1)
        gap, x = 3 * mm, 10 * mm
        cw = (w - 20 * mm - gap * (n - 1)) / n
        for label, value, sub, col in self.chips:
            c.setFillColor(colors.white)
            c.setFillAlpha(0.09)
            c.roundRect(x, 6 * mm, cw, 19 * mm, 2.5 * mm, stroke=0, fill=1)
            c.setFillAlpha(1)
            c.setFillColor(colors.HexColor(col))
            c.rect(x, 6 * mm, 1.2 * mm, 19 * mm, stroke=0, fill=1)
            c.setFillColor(colors.HexColor("#A5B4FC"))
            c.setFont(SANS_B, 6.5)
            c.drawString(x + 4 * mm, 20.5 * mm, label.upper())
            c.setFillColor(colors.white)
            c.setFont(SERIF_B, 13)
            c.drawString(x + 4 * mm, 13.5 * mm, value)
            c.setFillColor(colors.HexColor("#C7D2FE"))
            c.setFont(SANS, 6.8)
            c.drawString(x + 4 * mm, 8.6 * mm, sub[:46])
            x += cw + gap
        c.restoreState()


def banner(title, subtitle):
    t = Table([[Paragraph(escape(title), H1)], [Paragraph(escape(subtitle), SUB)]], colWidths=[180 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(NAVY)),
                          ("LEFTPADDING", (0, 0), (-1, -1), 14), ("TOPPADDING", (0, 0), (0, 0), 16),
                          ("BOTTOMPADDING", (0, -1), (-1, -1), 14),
                          ("LINEBELOW", (0, -1), (-1, -1), 4, colors.HexColor(B_BLUE))]))
    return t


def _kpi_value(value, base):
    """Value markup sized to fit a KPI cell; long text (e.g. 'Light drizzle') drops to smaller sans."""
    text = str(value)
    if len(text) <= 9:
        return f'<font name="{SERIF_B}" size="{base}" color="{NAVY}">{escape(text)}</font>'
    size = 11 if len(text) <= 14 else 9
    return f'<font name="{SANS_B}" size="{size}" color="{NAVY}">{escape(text)}</font>'


def kpi_row(items):
    cells = [[Paragraph(f'{_kpi_value(v, 15)}<br/>'
                        f'<font name="{SANS}" size="7" color="{GREY}">{escape(k.upper())}</font>', BODY)
              for k, v in items]]
    t = Table(cells, colWidths=[180 * mm / len(items)] * len(items))
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(LIGHT)),
                           ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                           ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.white),
                           ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    return t


def kpi_tiles(tiles):
    """Compact KPI strip: (label, value, delta text, tone). Tone None = neutral."""
    if not tiles:
        return None
    n = len(tiles)
    cells = []
    for label, value, delta, tone in tiles:
        col = B_GREEN if tone is True else B_RED if tone is False else B_MUTED
        cells.append(Paragraph(
            f'{_kpi_value(value, 14)}<br/>'
            f'<font name="{SANS}" size="7" color="{B_MUTED}">{escape(str(label).upper())}</font><br/>'
            f'<font name="{SANS}" size="7" color="{col}">{escape(str(delta))}</font>', BODY))
    t = Table([cells], colWidths=[180 * mm / n] * n)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(B_BG)),
                           ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor(B_LINE)),
                           ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.white),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 7),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    return t


def takeaway_box(lines):
    """Cover box: three facts drawn from this run's data, never generated prose."""
    if not lines:
        return None
    body = [Paragraph('<font name="%s" size="8" color="%s">TOP 3 TAKEAWAYS</font>' % (SANS_B, NAVY), BODY)]
    for i, line in enumerate(lines, 1):
        body.append(Paragraph(f'<font name="{SANS_B}" size="8" color="{B_BLUE}">{i:02d}</font>  '
                              f'{escape(latin(line))}', BODY))
    return callout(body, B_BLUE, "#F8FAFC")


def callout(flowables, accent=B_BLUE, bg="#F5F3FF"):
    """Tinted box with a coloured left rule (AI-labelled, not-connected and data-only content)."""
    t = Table([[flowables]], colWidths=[180 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(bg)),
                          ("LINEBEFORE", (0, 0), (0, -1), 3, colors.HexColor(accent)),
                          ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                          ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    return t


def bullet(text):
    return Paragraph(escape(latin(text.lstrip("-*• ").strip())), BUL, bulletText="•")


def pill(text, hex_color):
    return f'<font name="{SANS_B}" size="7" color="{hex_color}">{escape(text.upper())}</font>'


def fmt_pct(p):
    return "n/a" if p is None else f"{p:+.2f}%"


def trunc(s, n):
    s = latin(s or "")
    return s if len(s) <= n else s[:n - 1] + "..."


def news_theme(it):
    src = str(it.get("source") or "").split(" (cached)")[0]
    if src in MARKETS_SOCIAL_SOURCES or str(it.get("url") or "").startswith("https://t.me/"):
        return "Social/analysis"
    desk = it.get("desk") or ""
    if desk == "Kenya Tech & Events":
        return "Kenya tech"
    if desk == "NSE & Kenya Markets":
        return "Markets"
    return "Global tech"


def news_tags(it):
    tags = []
    if news_theme(it) == "Social/analysis":
        tags.append(pill("Social", B_TEAL))
    if "(cached)" in str(it.get("source") or ""):
        tags.append(pill("Cached", B_AMBER))
    elif (it.get("age_h") or 0) > 48:
        tags.append(pill("Stale", GREY))
    return tags


def _previous_nse_breadth(symbols):
    """Advancers/decliners on the last two dates stored in data/nse_history.csv."""
    try:
        by_date = defaultdict(dict)
        with HISTORY_CSV.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                by_date[row["date"]][row["symbol"]] = float(row["price"])
    except (OSError, ValueError):
        return None
    dates = sorted(by_date)[-2:]
    if len(dates) < 2:
        return None
    prev, cur = dates
    adv = dec = 0
    for sym in symbols:
        if sym in by_date[prev] and sym in by_date[cur]:
            if by_date[cur][sym] > by_date[prev][sym]:
                adv += 1
            elif by_date[cur][sym] < by_date[prev][sym]:
                dec += 1
    return adv, dec, prev


def header_footer(canvas, doc):
    canvas.saveState()
    w, h = A4
    if doc.page > 1:
        canvas.setFillColor(colors.HexColor(B_NAVY))
        canvas.rect(0, h - 9 * mm, w, 9 * mm, stroke=0, fill=1)
        canvas.setFillColor(colors.HexColor(B_GOLD))
        canvas.circle(15 * mm + 1.4 * mm, h - 4.5 * mm, 1.4 * mm, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont(SANS_B, 7.5)
        canvas.drawString(19 * mm, h - 5.6 * mm, "TECHWATCH")
        canvas.setFont(SANS, 7.5)
        canvas.setFillColor(colors.HexColor("#A5B4FC"))
        canvas.drawString(19 * mm + pdfmetrics.stringWidth("TECHWATCH", SANS_B, 7.5) + 2.5 * mm, h - 5.6 * mm,
                          "Markets & Tech Radar")
        canvas.drawRightString(195 * mm, h - 5.6 * mm, TODAY_PRETTY)
    canvas.setStrokeColor(colors.HexColor(B_LINE))
    canvas.setLineWidth(0.5)
    canvas.line(15 * mm, 11.5 * mm, 195 * mm, 11.5 * mm)
    canvas.setFont(SANS, 6.8)
    canvas.setFillColor(colors.HexColor(GREY))
    canvas.drawString(15 * mm, 7.5 * mm, f"Generated {NOW.strftime('%d %b %Y %H:%M')} EAT · AI: {LLM_NAME} · "
                                          "estimates and signals are not investment advice")
    canvas.setFillColor(colors.HexColor(B_NAVY))
    canvas.roundRect(186 * mm, 5.8 * mm, 9 * mm, 4.4 * mm, 1.2 * mm, stroke=0, fill=1)
    canvas.setFillColor(colors.white)
    canvas.setFont(SANS_B, 7)
    canvas.drawCentredString(190.5 * mm, 7.2 * mm, str(doc.page))
    canvas.restoreState()

def _nse_section(ctx):
    nse = ctx.get("nse") or []
    mk = [r for r in (ctx.get("nse_market") or []) if r.get("pct") is not None]
    s = [_anchor("nse")]
    s += section("3  Kenyan Stock Market", 150, "nse")
    adv = sum(1 for r in mk if r["pct"] > 0)
    dec = sum(1 for r in mk if r["pct"] < 0)
    flat = len(mk) - adv - dec
    tiles = [("NSE ADV / DEC", f"{adv} / {dec}", f"{flat} unchanged · {len(mk)} quotes", None)]
    if mk:
        up = sorted([r for r in mk if r["pct"] > 0], key=lambda r: -r["pct"])
        down = sorted([r for r in mk if r["pct"] < 0], key=lambda r: r["pct"])
        tiles.append(("BEST / WORST", f"{up[0]['sym']} / {down[0]['sym']}" if up and down else "n/a",
                      f"{fmt_pct(up[0]['pct']) if up else '-'} / {fmt_pct(down[0]['pct']) if down else '-'}", None))
    wk = ctx.get("weekly") or {}
    if wk.get("movers"):
        best, worst = wk["movers"][0], wk["movers"][-1]
        tiles.append(("5-DAY RANGE", f"{fmt_pct(best['week'])} / {fmt_pct(worst['week'])}",
                      f"as at {wk.get('as_of') or 'n/a'}", None))
    priced = sum(1 for r in nse if r.get("price") is not None)
    tiles.append(("WATCHLIST PRICED", f"{priced} / {len(nse)}", "NSE watchlist counters", None))
    s.append(kpi_tiles(tiles))
    s.append(Spacer(1, 5))

    s.append(P("NSE watchlist - last close, session change, 30-day trend and volume", H3))
    rows = []
    for r in nse:
        price = r.get("price")
        pct = r.get("pct")
        pct30 = r.get("pct30")
        series = [p for _, p in (r.get("series") or [])]
        rows.append([
            Paragraph(f'<b>{escape(latin(r["sym"]))}</b><br/><font color="{B_MUTED}" size="7">{escape(latin(r.get("name") or ""))}</font>', SMALL),
            Paragraph(f"KES {price:,.2f}" if price is not None else "n/a", TBL_R),
            Paragraph(f'<font color="{_tone(pct)}"><b>{_signed(pct)}</b></font>' if pct is not None else "n/a", TBL_C),
            Paragraph(f'<font color="{_tone(pct30)}"><b>{_signed(pct30)}</b></font>' if pct30 is not None else "n/a", TBL_C),
            Paragraph(_vol(r.get("volume")), TBL_C),
            _spark_image(series, 34, B_BLUE if (pct30 is None or pct30 >= 0) else B_RED),
        ])
    s.append(_table(["Company", "Last", "1D", "30D", "Volume", "Trend (30D)"], rows,
                   [42, 24, 22, 22, 30, 40], align=("LEFT", "RIGHT", "CENTER", "CENTER", "CENTER", "LEFT")))
    missing = [r["sym"] for r in nse if r.get("price") is None]
    note = (f"NSE prices are end-of-day closes (not live), source: {ctx.get('nse_source') or 'NSE table'}. "
            f"{priced} of {len(nse)} watchlist counters priced.")
    if missing:
        note += f" No NSE listing found for: {', '.join(missing)}."
    note += " Dangote Petroleum Refinery is unlisted, so it has no quote."
    s.append(P(note, CAPTION))

    s.append(P("Full charts, indicators and 5-day ranges for each counter are in the Investor Desk (section 2).",
               CAPTION))

    s.append(P("Market breadth and last-session movers", H3))
    prev = _previous_nse_breadth([r["sym"] for r in mk])
    breadth = (f"{adv} advancing, {dec} declining, {flat} unchanged or not traded across {len(mk)} quotes"
              + (f"; previous session {prev[0]}A / {prev[1]}D on {prev[2]}" if prev else ""))
    s.append(P(breadth, SMALL))
    up = sorted([r for r in mk if r["pct"] > 0], key=lambda r: -r["pct"])
    down = sorted([r for r in mk if r["pct"] < 0], key=lambda r: r["pct"])
    rows = []
    for i in range(max(len(up[:10]), len(down[:10]))):
        a = up[i] if i < len(up[:10]) else None
        b = down[i] if i < len(down[:10]) else None
        rows.append([_cell_html(a["sym"], TBL_B) if a else "",
                     _cell_html(f'<font color="{B_GREEN}"><b>{fmt_pct(a["pct"])}</b></font>', TBL_C) if a else "",
                     _cell_html(b["sym"], TBL_B) if b else "",
                     _cell_html(f'<font color="{B_RED}"><b>{fmt_pct(b["pct"])}</b></font>', TBL_C) if b else ""])
    if rows:
        s.append(_table(["Top gainer", "Change", "Top loser", "Change"], rows, [45, 45, 45, 45],
                       align=("LEFT", "CENTER", "LEFT", "CENTER")))
    mc = _nse_movers_chart(mk)
    if mc:
        s.append(_chart_block(mc, "NSE top gainers / losers - last session (largest 1-day moves)"))

    if wk.get("movers"):
        s.append(P("Weekly best / worst - last 5 and 21 trading days", H3))
        mv = [m for m in wk["movers"] if m.get("week") is not None]
        rows = []
        for m in mv[:5] + mv[-5:][::-1]:
            rows.append([Paragraph(f'<b>{escape(latin(m["sym"]))}</b>', TBL_B),
                         Paragraph(trunc(m.get("name") or "-", 58), SMALL),
                         Paragraph(f"{m.get('price'):,.2f}" if m.get("price") is not None else "n/a", TBL_R),
                         Paragraph(f'<font color="{_tone(m.get("week"))}"><b>{fmt_pct(m.get("week"))}</b></font>', TBL_C),
                         Paragraph(f'<font color="{_tone(m.get("month"))}">{fmt_pct(m.get("month"))}</font>', TBL_C)])
        s.append(_table(["Symbol", "Company", "Price", "5-day", "21-day"], rows, [24, 66, 32, 30, 28],
                       align=("LEFT", "LEFT", "RIGHT", "CENTER", "CENTER")))
        wc = weekly_movers_chart(wk)
        if wc:
            s.append(_chart_block(wc, "Best and worst NSE counters - last 5 trading days"))
        s.append(P(f"Source: {wk.get('source') or 'tradingview.com'} · as of {wk.get('as_of') or 'n/a'} · "
                  f"{wk.get('count', 0)} counters" + (" · stale cache" if wk.get("stale") else "") + ". "
                  "Five-day and 21-day moves are calculated from the feed's stored closes.",
                  CAPTION))

    ca = ctx.get("corporate_actions") or {}
    s.append(P("Book closures, dividends and corporate actions", H3))
    if ca.get("upcoming"):
        rows = []
        for ev in ca["upcoming"][:12]:
            rows.append([
                Paragraph(ev.get("ticker") or "-", SMALL),
                Paragraph(trunc(ev.get("company") or "-", 40), SMALL),
                Paragraph(ev.get("dps") or "-", SMALL),
                Paragraph(ev["closure"].strftime("%a %d %b %Y"), SMALL),
                Paragraph(f'{ev.get("days", 0)}d', SMALL),
                Paragraph(trunc(ev.get("payment_text") or "-", 26), SMALL),
                Paragraph(trunc(ev.get("status") or "-", 34), SMALL),
            ])
        s.append(_table(["Code", "Company", "DPS", "Book closure", "In", "Payment", "Status"], rows,
                       [12, 42, 16, 28, 12, 28, 42]))
    else:
        s.append(callout([P("NO UPCOMING BOOK CLOSURES OR DIVIDENDS", H3),
                         P("The dividend calendars returned no upcoming events for this run. This is an empty "
                           "source result, not a statement that no dividend will be declared.", BODY)],
                        B_AMBER, B_SOFT_AMBER))
    if ca.get("recent"):
        s.append(P("Recently closed: " + "; ".join(
            f"{e.get('ticker') or e.get('company')} ({e['closure']:%d %b %Y})"
            for e in ca["recent"][:6]), SMALL))
    s.append(P("Source: " + (ca.get("source") or "no source") + ". Dates are issuer/CDSC announcements, not "
              "exchange guarantees. NSE equities settle T+3, so the last cum-date (not the closure date) is "
              "the real qualification deadline. Confirm the latest notice before trading.", CAPTION))
    return s


def _nse_movers_chart(mk):
    rows = [r for r in mk if r.get("pct")]          # skip unchanged / untraded counters
    if not rows:
        return None
    rows = sorted(rows, key=lambda r: -r["pct"])
    up = [r for r in rows if r["pct"] > 0][:5]
    down = [r for r in rows if r["pct"] < 0][-5:]
    sel = up + down
    labels = [f"{r['sym']}  {(r.get('name') or '')[:24]}" for r in sel]
    vals = [r["pct"] for r in sel]
    fig, ax = plt.subplots(figsize=(8.4, 0.38 * len(sel) + 0.9))
    ax.barh(range(len(sel)), vals, color=[B_GREEN if v >= 0 else B_RED for v in vals], height=0.6)
    ax.set_yticks(range(len(sel)))
    ax.set_yticklabels(labels, fontsize=7.5)
    ax.invert_yaxis()
    ax.axvline(0, color=GREY, lw=0.9)
    ax.grid(axis="y", visible=False)
    lim = max(abs(v) for v in vals) * 1.25
    ax.set_xlim(-lim if down else -lim * 0.1, lim if up else lim * 0.1)
    for i, v in enumerate(vals):
        ax.annotate(f"{v:+.2f}%", (v, i), xytext=(4 if v >= 0 else -4, 0), textcoords="offset points",
                    va="center", ha="left" if v >= 0 else "right", fontsize=7, color=NAVY, fontweight="bold")
    ttl(ax, "NSE top gainers / losers - last session")
    fig.tight_layout()
    return fig_to_image(fig)


def _global_perf_chart(rows):
    rows = [r for r in rows if r.get("series") is not None]
    if len(rows) < 2:
        return None
    fig, ax = plt.subplots(figsize=(8.4, 3.6))
    for i, r in enumerate(rows[:6]):
        vals = [float(x) for x in r["series"].tolist()][-30:]
        if len(vals) < 2 or not vals[0]:
            continue
        idx = [100 * v / vals[0] for v in vals]
        ax.plot(range(len(idx)), idx, lw=1.7, color=PALETTE[i % len(PALETTE)],
                label=f"{r['sym']} ({r.get('pct30', 0):+.1f}%)")
    ax.axhline(100, color=GREY, lw=0.9, ls="--")
    ax.set_ylabel("Index (first point = 100)")
    ax.set_xlabel("Trading days (last 30)")
    ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    ttl(ax, "Global tech - 30-day normalised performance")
    ax.legend(frameon=False, fontsize=7, ncol=2)
    fig.tight_layout()
    return fig_to_image(fig)


def _global_section(ctx):
    glob = ctx.get("glob") or []
    s = [_anchor("global")]
    s += section("6  Global Technology Stocks", 80, "global")
    if not glob:
        s.append(callout([P("NO GLOBAL QUOTES COLLECTED", H3),
                         P("Yahoo Finance returned no quotes for this run. This is an empty source result, "
                           "not a zero-performance week.", BODY)], B_AMBER, B_SOFT_AMBER))
        return s
    stamps = [_last_ts(r) for r in glob]
    stamps = [d for d in stamps if d is not None]
    last = max(stamps) if stamps else None
    up = [r for r in glob if (r.get("pct") or 0) > 0]
    down = [r for r in glob if (r.get("pct") or 0) < 0]
    tiles = [("QUOTES", f"{len(glob)} / {len(GLOBAL_TECH)}", "Yahoo Finance", None),
             ("1D UP / DOWN", f"{len(up)} / {len(down)}", "last session", None)]
    if glob:
        gbest = max(glob, key=lambda r: r.get("pct30") or 0)
        gworst = min(glob, key=lambda r: r.get("pct30") or 0)
        tiles.append(("30D BEST / WORST", f"{gbest['sym']} / {gworst['sym']}",
                      f"{fmt_pct(gbest.get('pct30'))} / {fmt_pct(gworst.get('pct30'))}", None))
    tiles.append(("AS OF", str(last.date()) if last is not None else "n/a", "last available close", None))
    s.append(kpi_tiles(tiles))
    s.append(Spacer(1, 5))

    s.append(P("Global technology watchlist - price, 1-day / 30-day move, volume, range and sparkline", H3))
    rows = []
    for r in glob:
        ohlc = r.get("ohlc") or []
        vol = ohlc[-1][5] if ohlc else None
        lo, hi = (ohlc[-1][3], ohlc[-1][2]) if ohlc else (None, None)
        rng = f"{lo:,.2f} / {hi:,.2f}" if lo is not None else "n/a"
        series = list(r.get("series")) if r.get("series") is not None else []
        rows.append([
            Paragraph(f'<b>{escape(latin(r["sym"]))}</b><br/><font color="{B_MUTED}" size="7">{escape(latin(r.get("name") or ""))}</font>', SMALL),
            Paragraph(f"${r.get('price'):,.2f}" if r.get("price") is not None else "n/a", TBL_R),
            Paragraph(f'<font color="{_tone(r.get("pct"))}"><b>{_signed(r.get("pct"))}</b></font>', TBL_C),
            Paragraph(f'<font color="{_tone(r.get("pct30"))}"><b>{_signed(r.get("pct30"))}</b></font>', TBL_C),
            Paragraph(_vol(vol), TBL_C),
            Paragraph(rng, TBL_C),
            _spark_image(series, 26, B_BLUE if (r.get("pct30") or 0) >= 0 else B_RED),
        ])
    s.append(_table(["Company", "Price", "1D", "30D", "Volume", "Range (low / high)", "Trend"], rows,
                   [34, 20, 18, 20, 24, 32, 30],
                   align=("LEFT", "RIGHT", "CENTER", "CENTER", "CENTER", "CENTER", "LEFT")))
    s.append(P("Prices are end-of-day/delayed Yahoo Finance closes, not live quotes. Volume and the "
              "low/high range are from the latest available session. 30D is the first-to-last close "
              "over the returned one-month history.", CAPTION))

    ch = _global_perf_chart(glob)
    if ch:
        s.append(_chart_block(ch, "Global tech - 30-day normalised performance (first point = 100)"))

    s.append(callout([P("VERIFIED FACTS · OBSERVED MARKET DATA", H3),
                     P(f"Source: Yahoo Finance via yfinance · as of {last.date() if last is not None else 'n/a'}. "
                       f"{len(glob)} of {len(GLOBAL_TECH)} requested symbols returned quotes. Prices, changes, "
                       "volumes and ranges are copied from the quote/history response; no values are estimated.",
                       SMALL)], B_BLUE, B_SOFT_BLUE))

    ai = ctx.get("market_take") or ""
    s.append(Spacer(1, 4))
    if ai:
        s.append(callout([P("AI ANALYSIS · INTERPRETATION, NOT INVESTMENT ADVICE", H3)]
                        + [bullet(l) for l in ai.splitlines() if l.strip()]
                        + [P(f"AI interpretation generated by {LLM_NAME} from the quoted market data and "
                            "headlines. It is not a forecast and not investment advice.", SMALL)],
                        B_PURPLE, B_SOFT_PURPLE))
    else:
        s.append(callout([P("AI ANALYSIS · DATA ONLY", H3),
                         P("AI analysis unavailable - data only. No AI interpretation was generated for this run; "
                           "the table and chart above are the observed data.", BODY)],
                        B_AMBER, B_SOFT_AMBER))
    return s


def _fund_card(w):
    y = w.get("yield")
    net = w.get("net")
    ch = w.get("change30")
    inner = [
        Paragraph(escape(latin(w.get("kind") or "MMF")).upper(), CARD_K),
        Paragraph(escape(latin(w.get("watch_name") or w.get("name") or "Fund")), CARD_T),
        Paragraph(f"{y:.2f}%" if y is not None else "n/a", CARD_V),
        Paragraph(f"After tax {net:.2f}% · 30d {ch:+.2f} pp" if net is not None and ch is not None
                  else (f"After tax {net:.2f}%" if net is not None else
                        (f"30d {ch:+.2f} pp" if ch is not None else "Published yield only")), CARD_S),
        Paragraph(f"AUM {escape(latin(w.get('aum') or 'n/a'))} · Min {escape(latin(w.get('min') or 'n/a'))}",
                  CAPTION),
    ]
    t = Table([[inner]], colWidths=[57 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor(B_LINE)),
        ("LINEBEFORE", (0, 0), (0, -1), 3, colors.HexColor(B_BLUE)),
        ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


def _fund_cards(watch):
    if not watch:
        return None
    cards = [_fund_card(w) for w in watch[:6]]
    while len(cards) % 3:
        cards.append(Paragraph("", TBL))
    rows = [cards[i:i + 3] for i in range(0, len(cards), 3)]
    t = Table(rows, colWidths=[60 * mm] * 3)
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                          ("LEFTPADDING", (0, 0), (-1, -1), 2),
                          ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                          ("TOPPADDING", (0, 0), (-1, -1), 2),
                          ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    return t


def _mmf_full_rows(mmf):
    items = []
    for r in mmf.get("mmfs") or []:
        items.append({"name": r.get("name") or r.get("company") or "", "manager": r.get("company") or "",
                      "kind": r.get("kind") or "MMF", "yield": r.get("yield"), "net": r.get("net"),
                      "fee": r.get("fee"), "aum": r.get("aum"), "min": r.get("min"),
                      "lock": None, "risk": None})
    for r in mmf.get("special") or []:
        items.append({"name": r.get("name") or "", "manager": r.get("manager") or r.get("company") or "",
                      "kind": r.get("kind") or "Special fund", "yield": r.get("yield"), "net": r.get("net"),
                      "fee": r.get("fee"), "aum": r.get("aum"), "min": r.get("min"),
                      "lock": r.get("lock"), "risk": r.get("risk")})
    seen, uniq = set(), []
    for r in items:
        k = re.sub(r"\s+", " ", (r["name"] or "").lower())
        if not k or k in seen:
            continue
        seen.add(k)
        uniq.append(r)
    uniq.sort(key=lambda r: (r["yield"] is None, -(r["yield"] or 0), r["name"]))
    rows = []
    for i, r in enumerate(uniq, 1):
        rows.append([
            Paragraph(str(i), TBL_C),
            Paragraph(trunc(r["name"], 44), SMALL),
            Paragraph(trunc(r["manager"], 34), SMALL),
            Paragraph(escape(latin(r["kind"])), SMALL),
            Paragraph(f"{r['yield']:.2f}%" if r["yield"] is not None else "n/a", TBL_C),
            Paragraph(f"{r['net']:.2f}%" if r["net"] is not None else "n/a", TBL_C),
            Paragraph(f"{r['fee']:.2f}%" if r["fee"] is not None else "n/a", TBL_C),
            Paragraph(escape(latin(r["aum"] or "n/a")), SMALL),
            Paragraph(escape(latin(r["min"] or "n/a")), SMALL),
            Paragraph(escape(latin("; ".join(x for x in (r["lock"], r["risk"]) if x) or "n/a")), SMALL),
        ])
    return rows


def _mmf_section(ctx):
    mmf = ctx.get("mmf") or {}
    watch = mmf.get("watch") or []
    mmfs = mmf.get("mmfs") or []
    special = mmf.get("special") or []
    s = [_anchor("mmf")]
    s += section("7  MMFs & Special Funds", 80, "mmf")
    if not watch and not mmfs and not special:
        s.append(callout([P("NO MMF DATA COLLECTED", H3),
                         P("The Serrari MMF and special-fund feeds returned no rows for this run. This is an "
                           "empty source result, not a zero-yield market.", BODY)], B_AMBER, B_SOFT_AMBER))
        return s
    avg = mmf.get("market_avg")
    s.append(kpi_tiles([
        ("MARKET AVG", f"{avg:.2f}%" if avg is not None else "n/a",
         f"{len(watch)} watched · {len(mmfs)} priced MMFs", None),
        ("WATCHED FUNDS", str(len(watch)), "MMF + special funds", None),
        ("AS OF", mmf.get("as_of") or "n/a", mmf.get("source") or "Serrari Group", None),
    ]))
    s.append(Spacer(1, 5))
    if watch:
        s.append(P("Watched funds - published yield vs after-tax", H3))
        cards = _fund_cards(watch)
        if cards:
            s.append(cards)

    s.append(P("Full shilling MMF / special-fund table", H3))
    rows = _mmf_full_rows(mmf)
    if rows:
        s.append(_table(["#", "Fund", "Manager", "Type", "Yield", "After tax", "Fee", "AUM", "Min", "Lock/risk"],
                       rows, [8, 24, 22, 16, 18, 20, 12, 22, 20, 16], repeat=1))
    else:
        s.append(P("No fund rows were returned.", SMALL))
    s.append(P(f"Source: {mmf.get('source') or 'Serrari Group'} · figures as at {mmf.get('as_of') or 'n/a'} · "
              f"{len(mmfs)} shilling MMFs and {len(special)} special-fund rows. Yields are managers' published "
              "figures, net of fees and before 15% withholding tax unless labelled after tax. Missing values "
              "are shown as n/a, never estimated.", CAPTION))

    ch = mmf_chart(mmf)
    if ch:
        s.append(_chart_block(ch, "Watched funds - published yield vs after 15% withholding tax"))
    hc = mmf_history_chart(mmf)
    if hc:
        s.append(_chart_block(hc, "Yield history - stored daily readings (last 60 points per fund)"))

    macro = mmf.get("macro") or {}
    bits = []
    if macro.get("cbr") is not None:
        bits.append(f"CBK rate {macro['cbr']:.2f}%")
    if macro.get("inflation") is not None:
        bits.append(f"inflation {macro['inflation']:.1f}%")
    if macro.get("usdkes") is not None:
        bits.append(f"USD/KES {macro['usdkes']:.2f}")
    s.append(P("Macro inputs: " + (" · ".join(bits) if bits else "not returned by the source.") +
              " These are context inputs, not forecasts.", CAPTION))

    s.append(callout([P("PAST YIELDS ARE NOT GUARANTEED FUTURE RETURNS", H3),
                     P("MMF and special-fund yields move with rates, fees and fund flows. A published or "
                       "after-tax yield today is not a promise of the same return tomorrow. Read the fund's "
                       "latest notice and terms before investing.", BODY)],
                    B_RED, "#FEF2F2"))
    return s


def _dev_section(ctx):
    gh = ctx.get("gh")
    reddit = ctx.get("reddit") or {}
    s = [_anchor("dev")]
    s += section("8  Developer Intelligence & Community", 80, "dev")
    s.append(P("GitHub API activity (verified data) and dev.to community posts (opinion, not fact).",
              CAPTION))
    s.append(P(f"GitHub · {GITHUB_USER}", H3))
    if gh:
        u = gh.get("user") or {}
        s.append(kpi_tiles([
            ("COMMITS 14D", gh.get("total14"), "last 14 days", None),
            ("PUBLIC REPOS", u.get("public_repos"), "github.com", None),
            ("STARS", gh.get("stars"), "across repositories", None),
            ("FOLLOWERS", u.get("followers"), "github.com", None),
        ]))
        ch = github_charts(gh)
        if ch:
            s.append(_chart_block(ch, "Commits pushed per day and repository languages"))
        def _push_ts(p):
            try:
                return datetime.strptime(f"{NOW.year} {p[0]}", "%Y %d %b %H:%M")
            except ValueError:
                return datetime.min

        pushes = sorted(gh.get("pushes") or [], key=_push_ts, reverse=True)[:8]
        if pushes:
            s.append(P("Recent pushes", H3))
            rows = [[p[0], trunc(p[1].split("/")[-1], 26), str(p[2]), trunc(p[3] or "-", 80)] for p in pushes]
            s.append(_table(["When", "Repo", "#", "Latest message"], rows, [32, 46, 10, 92],
                           mono_cols=(0,)))
        rc = gh.get("repo_commits") or {}
        if rc:
            s.append(P("Commits by repository", H3))
            rows = [[k, str(v)] for k, v in sorted(rc.items(), key=lambda kv: -kv[1])[:12]]
            s.append(_table(["Repository", "Commits 14d"], rows, [140, 40]))
    else:
        detail = next((x.get("detail") for x in (ctx.get("status") or [])
                      if x.get("name") == "GitHub"), "GitHub API unavailable")
        s.append(callout([P("GITHUB API UNAVAILABLE · NO DATA REPORTED", H3),
                         P(f"GitHub API unavailable this run: {escape(detail)}. No commits, repositories, "
                           "languages or pushes are shown; zero is not asserted.", BODY)],
                        B_AMBER, B_SOFT_AMBER))

    s.append(P("dev.to · community opinion (not fact)", H3))
    posts_by = {k: v for k, v in reddit.items() if v}
    if posts_by:
        rows = []
        for sub, posts in posts_by.items():
            top = "<br/>".join(_link(p.get("title", ""), p.get("url", "")) for p in posts[:3])
            rows.append([Paragraph(escape(latin(sub)), TBL_B), Paragraph(str(len(posts)), TBL_C),
                         Paragraph(top, SMALL)])
        s.append(_table(["Topic", "Posts (top 5)", "Top posts"], rows, [36, 28, 116]))
        s.append(P("Source: dev.to API, most-reacted posts per tag in the last day (last week for quiet tags). "
                  "These are community opinions, not verified facts.", CAPTION))
    else:
        s.append(callout([P("NO DEV.TO POSTS · EMPTY SOURCE", H3),
                         P("dev.to returned no posts for this run. This is an empty source result, not a claim "
                           "that no discussion exists.", BODY)], B_AMBER, B_SOFT_AMBER))
    return s


def _ops_section(prep):
    ops, dup = _dedupe_ops(prep.get("ops") or [])
    s = [_anchor("ops")]
    s += section("9  Opportunities & Watchlist", 60, "ops")
    s.append(P(f"{len(ops)} rule-built lead{'s' if len(ops) != 1 else ''}"
              f"{f' · {dup} duplicate' + ('s' if dup != 1 else '') + ' removed' if dup else ''}. "
              "Each lead points to the data or source that triggered it.", CAPTION))
    if not ops:
        s.append(callout([P("NO RULE-BUILT LEADS", H3),
                         P("No NSE/global mover, high-impact story or upcoming tech event met the report's "
                           "rules for this run.", BODY)], B_AMBER, B_SOFT_AMBER))
        return s
    rows = []
    for i, o in enumerate(ops[:24], 1):
        raw = o.get("why") or ""
        if raw.lower().startswith("ai note:"):
            why = Paragraph(f'<font color="{B_PURPLE}"><b>AI:</b></font> ' + escape(latin(raw[8:].strip())), SMALL)
        else:
            why = Paragraph(escape(latin(raw)), SMALL)
        rows.append([
            Paragraph(str(i), TBL_C),
            Paragraph(escape(latin(o.get("kind") or "-")), SMALL),
            _link_cell(o.get("title") or "-", o.get("url") or "", TBL),
            why,
            Paragraph(escape(latin(o.get("source") or "-")), SMALL),
        ])
    s.append(_table(["#", "Kind", "Lead", "Why (rule-built)", "Source"], rows, [10, 24, 46, 74, 26]))
    s.append(P("Leads are generated by deterministic rules from this report's data, not recommendations. "
              "Check the source before acting.", CAPTION))

    s.append(P("How leads are built", H3))
    for b in [
        "NSE or global mover beyond your alert threshold (3% by default) or a 30-day move beyond 12%.",
        "News flagged high impact, funding/M&A, or matching your alert keywords; the why is AI only when generated.",
        "Upcoming tech/hackathon events from Luma, Meetup and GDG, nearest first.",
        "Duplicates by normalised URL/title are removed before the list is shown.",
    ]:
        s.append(bullet(b))
    return s


def _appendix_section(ctx, prep):
    s = [_anchor("appendix")]
    s += section("Appendix  Data-source status & generation metadata", 220, "appendix")
    s.append(P("Every status check from this run, including sources that are not connected or returned no data.",
              CAPTION))
    rows = []
    for st in ctx.get("status") or []:
        ok = st.get("ok")
        label, color = ("Live", B_GREEN) if ok else ("Failed", B_RED) if ok is False else ("Not connected", B_MUTED)
        rows.append([Paragraph(escape(latin(st.get("name") or "-")), TBL_B),
                     Paragraph(f'<font color="{color}"><b>{label}</b></font>', SMALL),
                     Paragraph(trunc(st.get("detail") or "-", 170), SMALL)])
    s.append(_table(["Check", "Status", "Detail"], rows, [52, 32, 96]))
    items, dup = _dedupe_news(prep.get("items") or [])
    mmf = ctx.get("mmf") or {}
    s.append(P("Generation metadata", H3))
    meta = [
        ["Generated", f"{NOW.strftime('%Y-%m-%d %H:%M:%S')} EAT"],
        ["Report", f"TechWatch Daily Intelligence - {TODAY_PRETTY}"],
        ["AI service", f"{LLM_NAME}" + (" (brief available)" if ctx.get("brief") else " (unavailable - data only)")],
        ["News", f"{len(prep.get('items') or [])} collected · {len(items)} after dedup ({dup} duplicate(s) removed)"],
        ["Events / leads", f"{len(prep.get('events') or [])} events · {len(prep.get('ops') or [])} raw leads"],
        ["Market counters", f"{len(ctx.get('nse_market') or [])} NSE · {len(ctx.get('glob') or [])} global"],
        ["MMF universe", f"{len(mmf.get('mmfs') or [])} MMFs · {len(mmf.get('special') or [])} special-fund rows"],
        ["GitHub / dev.to", ("GitHub data available" if ctx.get("gh") else "GitHub unavailable")
                           + f" · {sum(len(v) for v in (ctx.get('reddit') or {}).values())} dev.to posts"],
        ["Data files", "nse_history.csv · nse_weekly.json · mmf_history.json · news_cache.json · community_cache.json"],
        ["PDF builder", "agent.py build_pdf() - ReportLab A4 portrait, clickable links, page numbers"],
    ]
    s.append(_table(["Field", "Value"], meta, [45, 135]))
    s.append(P("Reproducibility: re-run agent.py to refresh the data; this PDF reflects the data collected in "
              "that run. Cached feeds are labelled at item level and expire after 48 hours. Values are never "
              "injected to fill a page.", CAPTION))
    return s


# ------------------------------------------------------------------ INVESTOR DESK (PDF)
SIG_HEX = {"Positive": B_GREEN, "Neutral": B_MUTED, "Negative": B_RED}
SIG_SOFT = {"Positive": B_SOFT_GREEN, "Neutral": "#F1F5F9", "Negative": "#FEF2F2"}


def _chip(text, fg, bg):
    """Rounded-looking label: a one-cell table with a tinted background."""
    t = Table([[Paragraph(f'<font name="{SANS_B}" size="7" color="{fg}">{escape(text.upper())}</font>', TBL_C)]])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(bg)),
                           ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor(fg)),
                           ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                           ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]))
    return t


def _tone_word(x):
    lab = market_intel.sentiment_label(x)
    col = B_GREEN if lab == "positive" else B_RED if lab == "negative" else B_MUTED
    return f'<font name="{SANS_B}" size="6.5" color="{col}">{lab.upper()}</font>'


def _kes(v, digits=2):
    return "n/a" if v is None else f"KES {v:,.{digits}f}"


def _num_or(v, fmt="{:.0f}", na="n/a"):
    return na if v is None else fmt.format(v)


def _desk_summary_table(counters):
    rows = []
    for c in counters:
        sig, fc = c.get("signal"), c.get("fc")
        lab = sig["label"] if sig else None
        reason = ""
        if sig:
            top = max(sig["components"], key=lambda k: abs(sig["components"][k] * market_intel.SIGNAL_WEIGHTS[k]))
            reason = sig["why"][top]
        rows.append([
            Paragraph(f'<b>{escape(c["sym"])}</b><br/><font size="6.5" color="{B_MUTED}">'
                      f'{escape(trunc(c["name"], 22))}</font>', TBL),
            Paragraph(_kes(c.get("price")), TBL_R),
            Paragraph(f'<font color="{_tone(fc and round(fc["exp_pct"], 1))}"><b>{_signed(fc and fc["exp_pct"], 1)}</b></font>'
                      f'<br/><font size="6.5" color="{B_MUTED}">{_kes(fc and fc["median"])}</font>' if fc else "n/a", TBL_C),
            Paragraph(f'{fc["low"]:,.2f} – {fc["high"]:,.2f}' if fc else "n/a", TBL_C),
            Paragraph(_num_or(fc and fc.get("p_up"), "{:.0f}%"), TBL_C),
            Paragraph(f'<font name="{SANS_B}" color="{SIG_HEX[lab]}">{lab} {sig["score"]:+d}</font><br/>'
                      f'<font size="6.5" color="{B_MUTED}">{sig["lean"]}</font>' if sig else
                      f'<font color="{B_MUTED}">not enough history</font>', TBL_C),
            Paragraph(escape(trunc(reason, 70)), SMALL),
        ])
    t = _table(["Counter", "Last", "5-day est.", "80% range", "Odds up", "Signal", "Main driver"],
               rows, [26, 21, 20, 27, 16, 26, 44],
               align=("LEFT", "RIGHT", "CENTER", "CENTER", "CENTER", "CENTER", "LEFT"))
    for i, c in enumerate(counters, 1):
        if c.get("signal"):
            t.setStyle(TableStyle([("LINEBEFORE", (0, i), (0, i), 3,
                                    colors.HexColor(SIG_HEX[c["signal"]["label"]]))]))
    return t


def _counter_block(c, note=None):
    sig, ind, fc = c.get("signal"), c.get("ind") or {}, c.get("fc")
    lab = sig["label"] if sig else "Neutral"
    head = Table([[
        Paragraph(f'<font name="{SERIF_B}" size="13" color="{B_NAVY}">{escape(c["sym"])}</font>  '
                  f'<font size="8.5" color="{B_MUTED}">{escape(c["name"])}</font>', BODY),
        Paragraph(f'<font name="{SERIF_B}" size="12" color="{B_NAVY}">{_kes(c.get("price"))}</font>  '
                  f'<font name="{SANS_B}" size="8" color="{_tone(ind.get("chg_1d"))}">{_signed(ind.get("chg_1d"))}</font>'
                  + ("" if c.get("fresh") else f' <font size="6.5" color="{B_AMBER}">STALE</font>'), TBL_R),
        _chip(f"{lab} {sig['score']:+d}" if sig else "no signal", SIG_HEX[lab], SIG_SOFT[lab]),
    ]], colWidths=[92 * mm, 60 * mm, 28 * mm])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                              ("LINEBELOW", (0, 0), (-1, -1), 0.8, colors.HexColor(SIG_HEX[lab])),
                              ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                              ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    out = [head]
    fig = desk_charts.counter_chart(c)
    if fig:
        out.append(fig_to_image(fig, 180))
    else:
        out.append(P("Not enough stored closes to chart yet; the chart starts after five trading days.", CAPTION))

    def kv(k, v):
        return [Paragraph(f'<font color="{B_MUTED}">{k}</font>', TBL), Paragraph(f"<b>{v}</b>", TBL_R)]

    rng = ind.get("range_pos")
    stats = [
        kv("RSI (14 days)", _num_or(ind.get("rsi14"))),
        kv("vs 20-day average", _signed(ind.get("vs_sma20"), 1)),
        kv("5 / 20-day change", f'{_signed(ind.get("chg_5d"), 1)} / {_signed(ind.get("chg_20d"), 1)}'),
        kv("Volatility (yr)", _num_or(ind.get("vol_ann"), "{:.0f}%")),
        kv("Worst drop", _num_or(ind.get("max_dd"), "{:.1f}%")),
        kv("52-week" if ind.get("hi_52w") else "Position in range", (_num_or(rng, "{:.0f}%") + " up from low")
           if rng is not None else "n/a"),
        kv("3m / 1y", f'{_signed(ind.get("perf_3m"), 1)} / {_signed(ind.get("perf_1y"), 1)}'),
        kv("P/E · div. yield", f'{_num_or(ind.get("pe"), "{:.1f}")} · {_num_or(ind.get("div_yield"), "{:.1f}%")}'),
    ]
    st = Table(stats, colWidths=[30 * mm, 34 * mm])
    st.setStyle(TableStyle([("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, colors.HexColor(B_BG)]),
                            ("TOPPADDING", (0, 0), (-1, -1), 1.1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.1),
                            ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]))
    left = [P("Key numbers", H4), st]
    cb = desk_charts.components_bar(sig, market_intel.SIGNAL_WEIGHTS) if sig else None
    if cb:
        left += [Spacer(1, 2), fig_to_image(cb, 62)]

    right = []
    if fc:
        bt = fc.get("backtest") or {}
        right.append(P("5-day estimate", H4))
        right.append(Paragraph(
            f'Middle estimate <b>{_kes(fc["median"])}</b> ({_signed(fc["exp_pct"], 1)}); 8 in 10 similar past '
            f'weeks would land between <b>{fc["low"]:,.2f}</b> and <b>{fc["high"]:,.2f}</b>. '
            f'Chance of a higher close: <b>{_num_or(fc.get("p_up"), "{:.0f}%")}</b>.', SMALL))
        if bt.get("tests", 0) >= 10:
            verdict = ("slightly better than" if (bt.get("skill") or 0) > 2 else
                       "worse than" if (bt.get("skill") or 0) < -2 else "about the same as")
            right.append(Paragraph(
                f'<font color="{B_MUTED}">Tested on {bt["tests"]} past weeks: typical miss {bt["mape"]:.1f}%, '
                f'{verdict} assuming no change ({bt["mape_naive"]:.1f}%); the range held '
                f'{_num_or(bt.get("coverage"), "{:.0f}%")} of the time.</font>', CAPTION))
        else:
            right.append(Paragraph(f'<font color="{B_MUTED}">Too little history to test this estimate yet.</font>',
                                   CAPTION))
    if sig and sig["watch"]:
        right.append(P("What would change the picture", H4))
        right += [Paragraph(escape(w), BUL, bulletText="•") for w in sig["watch"][:3]]
    if c.get("corp"):
        ev = c["corp"][0]
        right.append(Paragraph(f'<font color="{B_AMBER}"><b>Dividend:</b></font> book closure '
                               f'{ev["closure"]:%d %b %Y} (in {ev.get("days")} days), DPS {escape(str(ev.get("dps") or "-"))}. '
                               'Buy before the last cum-date (T+3) to qualify.', SMALL))
    right.append(P("In the news", H4))
    if c.get("news"):
        for it in c["news"][:3]:
            right.append(Paragraph(f'{_tone_word(it.get("sentiment"))}  '
                                   f'{link_markup(trunc(it["title"], 110), it.get("url", ""))} '
                                   f'<font color="{B_MUTED}" size="6.5">· {escape(latin(it.get("source") or ""))}</font>',
                                   SMALL))
    else:
        right.append(Paragraph(f'<font color="{B_MUTED}">No headline named this counter in the last 7 days.</font>',
                               SMALL))
    if note:
        right.append(Paragraph(f'<font color="{B_PURPLE}"><b>AI read:</b></font> {escape(latin(note))}', SMALL))
    grid = Table([[left, right]], colWidths=[68 * mm, 112 * mm])
    grid.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (0, 0), 8)]))
    out += [grid, Spacer(1, 6), HRFlowable(width="100%", thickness=0.4, color=colors.HexColor(B_LINE),
                                         spaceAfter=6)]
    return KeepTogether(out)


def _desk_section(ctx):
    desk = ctx.get("desk") or {}
    counters = desk.get("counters") or []
    s = [_anchor("desk")]
    s += section("2  Investor Desk · NSE watchlist", 120, "desk")
    s.append(callout([Paragraph(
        f'<font name="{SANS_B}" color="{B_AMBER}">ESTIMATES, NOT ADVICE.</font> Signals and 5-day ranges below '
        'are computed from past closes and this week\'s headlines with simple, published rules. They do not '
        'know about orders, results dates or news that has not been printed yet. Use them to decide what to '
        'look into, and check the company\'s own announcements before you buy or sell.', SMALL)],
        B_AMBER, B_SOFT_AMBER))
    if not counters:
        s.append(P("No watchlist prices were available, so there is nothing to analyse in this run.", BODY))
        return s
    s.append(Spacer(1, 4))
    fig = desk_charts.overview(desk.get("mood"), counters)
    if fig:
        s.append(_chart_block(fig_to_image(fig, 180)))
    mood = desk.get("mood")
    if mood:
        tone = mood.get("news_tone")
        s.append(P(f"Mood {mood['index']}/100 ({mood['label'].lower()}): {mood['adv']} counters rose and "
                   f"{mood['dec']} fell in the last session"
                   + (f"; {mood['news_count']} market headlines read {market_intel.sentiment_label(tone)} on balance."
                      if tone is not None else "; no market headlines to read this run."), CAPTION))
    s.append(P("Watchlist at a glance", H3))
    s.append(_desk_summary_table(counters))
    s.append(P("5-day estimate: the average of three simple methods (no change, half the recent trend, a pull "
               "back toward the 20-day average). The 80% range comes from each counter's own recent day-to-day "
               "swings. 'Odds up' is the share of that range above today's close.", CAPTION))

    pf = desk.get("portfolio")
    if pf and pf.get("rows"):
        s.append(P("Your holdings", H3))
        img = desk_charts.portfolio_chart(pf)
        if img:
            s.append(_chart_block(fig_to_image(img, 180)))
        rows = [[Paragraph(f"<b>{r['sym']}</b>", TBL), Paragraph(f"{r['shares']:,.0f}", TBL_R),
                 Paragraph(f"{r['cost']:,.2f}", TBL_R), Paragraph(f"{r['price']:,.2f}", TBL_R),
                 Paragraph(f"{r['value']:,.0f}", TBL_R),
                 Paragraph(f'<font color="{_tone(r["pl"])}"><b>{r["pl"]:+,.0f} ({r["pl_pct"]:+.1f}%)</b></font>', TBL_R),
                 Paragraph(f"{r['weight']:.0f}%", TBL_R)] for r in pf["rows"]]
        rows.append([Paragraph("<b>Total</b>", TBL), "", "", "", Paragraph(f"<b>{pf['value']:,.0f}</b>", TBL_R),
                     Paragraph(f'<font color="{_tone(pf["pl"])}"><b>{pf["pl"]:+,.0f} ({pf["pl_pct"]:+.1f}%)</b></font>', TBL_R),
                     Paragraph("100%", TBL_R)])
        s.append(_table(["Counter", "Shares", "Avg cost", "Last", "Value (KES)", "Profit / loss", "Weight"], rows,
                        [26, 22, 24, 24, 30, 36, 18]))
        s.append(P("Holdings come from the PORTFOLIO_JSON secret. Values use the last close; fees and dividends "
                   "received are not included.", CAPTION))
    else:
        s.append(P("Profit and loss on your own shares appears here once a PORTFOLIO_JSON repository secret is set "
                   '(for example {"COOP": {"shares": 500, "cost": 14.2}}). It stays out of the public repo.',
                   CAPTION))

    mnews = desk.get("market_news") or []
    s.append(CondPageBreak(60 * mm))
    s.append(P("Market news study", H3))
    if mnews:
        fig = desk_charts.news_tone(mnews)
        if fig:
            s.append(fig_to_image(fig, 180))
        rows = []
        for it in mnews[:10]:
            dt = report_html.parse_dt(it.get("published"))
            tick = ", ".join(it.get("tickers") or []) or "market"
            rows.append([Paragraph(_tone_word(it.get("sentiment")), TBL_C),
                         Paragraph(link_markup(trunc(it["title"], 120), it.get("url", "")), SMALL),
                         Paragraph(escape(tick), TBL_C),
                         Paragraph(dt.strftime("%d %b") if dt else "-", TBL_C)])
        s.append(_table(["Tone", "Headline", "About", "Date"], rows, [20, 118, 24, 18],
                        align=("CENTER", "LEFT", "CENTER", "CENTER")))
        src = "AI reading" if any(it.get("sentiment_src") == "ai" for it in mnews) else "a finance word list"
        s.append(P(f"Tone is scored by {src} on the headline and summary; 'About' lists watchlist counters the "
                   "story names. A positive tone on a counter adds to its signal, a negative one subtracts.",
                   CAPTION))
    else:
        s.append(P("No Kenyan market headlines were collected this run, so news tone does not move any signal.",
                   CAPTION))

    s.append(CondPageBreak(140 * mm))
    s.append(P("Counter by counter", H3))
    notes = desk.get("notes") or {}
    for c in counters:
        s.append(_counter_block(c, notes.get(c["sym"])))

    fig = desk_charts.risk_and_correlation(counters, desk.get("corr"))
    if fig:
        s.append(CondPageBreak(95 * mm))
        s.append(P("Risk and diversification", H3))
        s.append(_chart_block(fig_to_image(fig, 180),
                              "Left: counters to the right swing more; above zero gained over 20 trading days. "
                              "Right: 1.0 means two counters' daily moves go up and down together; near 0 means "
                              "they move independently, which spreads risk."))

    tested = [c for c in counters if c.get("fc") and (c["fc"].get("backtest") or {}).get("tests", 0) >= 10]
    if tested:
        s.append(CondPageBreak(60 * mm))
        s.append(P("How good are the estimates?", H3))
        rows = []
        for c in tested:
            bt = c["fc"]["backtest"]
            sk = bt.get("skill")
            rows.append([Paragraph(f"<b>{c['sym']}</b>", TBL), Paragraph(str(bt["tests"]), TBL_C),
                         Paragraph(f"{bt['mape']:.1f}%", TBL_C), Paragraph(f"{bt['mape_naive']:.1f}%", TBL_C),
                         Paragraph(f'<font color="{_tone(sk)}"><b>{_signed(sk, 1)}</b></font>', TBL_C),
                         Paragraph(_num_or(bt.get("hit_rate"), "{:.0f}%"), TBL_C),
                         Paragraph(_num_or(bt.get("coverage"), "{:.0f}%"), TBL_C)])
        s.append(_table(["Counter", "Tests", "Typical miss", "No-change miss", "Improvement",
                         "Direction right", "In 80% range"], rows, [22, 16, 26, 30, 28, 29, 29],
                        align=("LEFT",) + ("CENTER",) * 6))
        avg_skill = sum(c["fc"]["backtest"].get("skill") or 0 for c in tested) / len(tested)
        s.append(P("Walk-forward test: at every past day the estimate was rebuilt from earlier closes only and "
                   "compared with the close five trading days later. "
                   + ("On average it barely beats assuming no change, so read the range, not the middle number."
                      if avg_skill < 5 else "On average it beats assuming no change, but only modestly.")
                   + " Direction right near 50% means the up/down call is a coin toss; a range that holds close "
                   "to 80% means the risk sizing is fair.", CAPTION))

    s.append(P("Method and sources", H4))
    tech_src = desk.get("tech_source")
    s.append(P(f"Prices: {ctx.get('nse_source') or 'stored history'} end-of-day closes, stored daily in "
               f"data/nse_history.csv (rows from weekends and fixed public holidays count toward the trading day before). "
               + (f"52-week range, 50/200-day averages, P/E and longer performance: {tech_src}, as of "
                  f"{desk.get('tech_as_of')}. " if tech_src else
                  "Longer-horizon fields (52-week range, P/E) were unavailable this run. ")
               + "Signal = trend 30% + momentum 20% + RSI 15% + news tone 20% + estimate 15%; ±25 or more is "
               "shown as positive or negative. Thinly traded counters move in jumps, so treat their signals "
               "with extra care. Not investment advice.", CAPTION))
    return s


def _story(ctx, prep, page_map):
    s = _cover(ctx, prep, ctx.get("brief") or "", page_map)
    s.extend(_desk_section(ctx))
    s.extend(_nse_section(ctx))
    s.extend(_news_section(ctx, prep))
    s.extend(_events_section(prep))
    s.extend(_global_section(ctx))
    s.extend(_mmf_section(ctx))
    s.extend(_dev_section(ctx))
    s.extend(_ops_section(prep))
    s.extend(_appendix_section(ctx, prep))
    return s


def _compose(dest, ctx, prep, page_map):
    doc = _TechDoc(dest, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                   topMargin=15 * mm, bottomMargin=16 * mm,
                   title="TechWatch Daily Intelligence", author="TechWatch")
    doc.build(_story(ctx, prep, page_map), onFirstPage=header_footer, onLaterPages=header_footer)
    return doc.section_pages


def build_pdf(path, weather, nse, glob, gh_data, news, reddit, brief, news_take, ctx=None, prep=None):
    """Build the A4 TechWatch PDF. Signature and callers are unchanged.

    Two passes: the first records the page each section starts on; the second writes the
    final file with a real contents page number. Nothing else differs between passes.
    """
    ctx = ctx or {}
    prep = prep or {"items": [], "events": [], "ops": []}
    # Fill gaps when a caller supplies the positional data without ctx/prep.
    if not ctx.get("nse"):
        ctx["nse"] = nse or []
    if not ctx.get("glob"):
        ctx["glob"] = glob or []
    if "gh" not in ctx:
        ctx["gh"] = gh_data
    if not ctx.get("news"):
        ctx["news"] = news or {}
    if not ctx.get("reddit"):
        ctx["reddit"] = reddit or {}
    if not ctx.get("brief"):
        ctx["brief"] = brief or ""
    if not ctx.get("weather"):
        ctx["weather"] = weather
    if not ctx.get("nse_market"):
        ctx["nse_market"] = [{"sym": r.get("sym"), "price": r.get("price"), "pct": r.get("pct"),
                             "name": r.get("name"), "volume": r.get("volume")}
                            for r in (nse or [])]
    keys = ["exec", "desk", "nse", "news", "events", "global", "mmf", "dev", "ops", "appendix"]
    # Build to a stable fixed point: the contents page numbers can shift pagination, so
    # re-probe until the recorded section pages equal the map used for the next build.
    page_map = {k: "—" for k in keys}
    for _ in range(6):
        probe = io.BytesIO()
        pages = _compose(probe, ctx, prep, page_map)
        new_map = {k: str(pages.get(k, "—")) for k in keys}
        if new_map == page_map:
            break
        page_map = new_map
    final_pages = _compose(str(path), ctx, prep, page_map)
    final_map = {k: str(final_pages.get(k, "—")) for k in keys}
    if final_map != page_map:
        _compose(str(path), ctx, prep, final_map)

def _cell_html(html, style=TBL, align=None):
    if align is not None:
        style = ParagraphStyle("tmpal", parent=style, alignment=align)
    return Paragraph(html, style)


def _last_ts(r):
    s = r.get("series")
    if s is None:
        return None
    try:
        if len(s) == 0:
            return None
        return s.index[-1]
    except Exception:
        try:
            return list(s)[-1]
        except Exception:
            return None


def _news_section(ctx, prep):
    items, dup = _dedupe_news(prep.get("items") or [])
    groups = _news_groups(items)
    s = [_anchor("news")]
    s += section("4  Technology & Business News", 60, "news")
    s.append(P(f"{len(items)} deduplicated stories from the connected RSS and social feeds"
              f"{f' · {dup} duplicate' + ('s' if dup != 1 else '') + ' removed' if dup else ''}. "
              "Each item keeps its publisher, publication time and source link; AI 'why' lines appear only "
              "where the analysis service generated one.", CAPTION))
    if not items:
        s.append(callout([P("NO NEWS ITEMS COLLECTED", H3),
                         P("All connected feeds failed or returned no recent items for this run. This is an "
                           "empty source result, not a claim that no news exists.", BODY)],
                        B_AMBER, B_SOFT_AMBER))
        return s
    if not any(i.get("why") for i in items):
        s.append(callout([P("AI ANALYSIS · DATA ONLY", H3),
                         P("AI analysis unavailable - data only. No 'why it matters' lines were generated this "
                           "run; the summaries below are publisher descriptions, not AI analysis.", BODY)],
                        B_AMBER, B_SOFT_AMBER))
    for theme in ("Kenya tech", "Markets", "Global tech", "Social/analysis"):
        its = groups.get(theme) or []
        if not its:
            continue
        s.append(P(f"{theme}  ·  {len(its)}", H3))
        for it in its:
            s.append(_news_item(it))
    return s


# ------------------------------------------------------------------ 6. EMAIL
def send_email(attachments, html_body):
    pw = os.environ.get("GMAIL_APP_PASSWORD")
    if not pw:
        print("GMAIL_APP_PASSWORD not set - reports saved only.")
        return
    msg = MIMEMultipart()
    msg["Subject"] = f"TechWatch Daily Intelligence - {TODAY_PRETTY}"
    msg["From"], msg["To"] = SENDER_EMAIL, RECIPIENT_EMAIL
    msg.attach(MIMEText(html_body, "html", "utf-8"))
    for path, subtype in attachments:
        with open(path, "rb") as f:
            data = f.read()
        part = (MIMEText(data.decode("utf-8"), "html", "utf-8") if subtype == "html"
                else MIMEApplication(data, _subtype=subtype))
        part.add_header("Content-Disposition", "attachment", filename=Path(path).name)
        msg.attach(part)
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as srv:
            srv.login(SENDER_EMAIL, pw)
            srv.sendmail(SENDER_EMAIL, RECIPIENT_EMAIL, msg.as_string())
        print("Email sent with " + ", ".join(f"{Path(p).name} ({Path(p).stat().st_size // 1024} KB)"
                                            for p, _ in attachments) + ".")
    except Exception as e:
        print(f"Email failed: {e}")


# ------------------------------------------------------------------ 7. ORCHESTRATOR
def _status(name, value, ok_detail, fail_detail):
    return {"name": name, "ok": bool(value), "detail": ok_detail if value else fail_detail}


def run_agent():
    print(f"Agent started - {LLM_NAME}")
    weather = safe(get_weather, None, "weather")
    nse_table = safe(get_nse_table, {}, "nse table")
    nse = safe(lambda: collect_nse(nse_table), [], "nse")
    glob = safe(global_tech, [], "global tech")
    gh_data = safe(collect_github, None, "github")
    news = safe(collect_news, {}, "news")
    reddit = safe(collect_community, {}, "dev.to")
    events = safe(collect_events, [], "luma events")
    mmf = safe(collect_mmfs, {}, "mmf")
    corp = safe(collect_corporate_actions, {}, "corporate actions")
    weekly = safe(lambda: collect_weekly_movers(nse_table), {}, "weekly movers")
    tech = safe(collect_nse_technicals, {"data": {}}, "nse technicals")
    nse_market = [{"sym": k, "price": v[0], "pct": v[1], "name": v[2], "volume": v[3]}
                  for k, v in nse_table.items()]

    news_take = analyze_news(news)        # 2 AI calls for all sections (was 2 per section)
    market_take = market_commentary(nse, glob, news)
    desk = safe(lambda: build_investor_desk(nse, news, nse_market, corp, tech), {}, "investor desk")
    if desk:
        desk["notes"] = safe(lambda: desk_notes(desk), {}, "desk notes")

    movers = ", ".join(f"{r['sym']} {fmt_pct(r['pct'])}" for r in nse if r["pct"] is not None)
    context = (f"Weather: {weather['current']['temperature_2m']:.0f}C "
               f"{WMO.get(weather['current']['weather_code'], '')}\n" if weather else "")
    context += f"NSE movers: {movers or 'no data'}\n"
    if glob:
        context += "US big tech 1d: " + ", ".join(f"{r['sym']} {fmt_pct(r['pct'])}" for r in glob) + "\n"
    if events:
        context += "Nairobi events (Luma, Meetup, GDG): " + "; ".join(
            f"{e['name']} on {e['start'][:10]}" for e in events[:5]) + "\n"
    if gh_data:
        context += f"GitHub: {gh_data['total14']} commits in 14 days\n"
    if mmf.get("watch"):
        context += "MMF / special-fund yields: " + "; ".join(
            f"{w['watch_name']} {w['yield']:.2f}%" for w in mmf["watch"]
            if w.get("yield") is not None) + "\n"
    if desk.get("counters"):
        context += "NSE watchlist signals (rule-based estimates, not advice): " + "; ".join(
            f"{c['sym']} {c['signal']['label']} {c['signal']['score']:+d}, 5d range "
            f"{c['fc']['low']:.2f}-{c['fc']['high']:.2f}" for c in desk["counters"]
            if c.get("signal") and c.get("fc")) + "\n"
    context += "\n".join(f"{k}: " + "; ".join(i["title"] for i in v[:3]) for k, v in news.items())
    brief = llm("Write a morning executive brief for a Nairobi software engineer who also invests: exactly 5 "
                "bullet lines ('- '), max 26 words each, most important first. Cover the biggest tech story, "
                "markets, and any event worth attending. Use only the facts provided; never invent numbers. "
                "For markets, shares and funds, report what happened or what the yield is. This is not "
                "investment advice: never tell the reader to buy, sell, invest or diversify. "
                "No preamble.", context, 320)

    nse_source = getattr(get_nse_table, "source", None)
    if not nse_source and any(row["price"] is not None for row in nse):
        nse_source = "stored history (stale)"
    ctx = {
        "now": NOW, "llm_name": LLM_NAME, "location": LOCATION["name"], "weather": weather, "wmo": WMO,
        "nse": nse, "glob": glob, "gh": gh_data, "github_user": GITHUB_USER, "news": news,
        "news_take": news_take, "reddit": reddit, "reddit_subs": COMMUNITY_TAGS, "brief": brief,
        "market_take": market_take, "events": events, "keywords": ALERT_KEYWORDS,
        "move_threshold": ALERT_MOVE_THRESHOLD, "mmf": mmf, "corporate_actions": corp,
        "weekly": weekly, "nse_source": nse_source,
        "nse_market": nse_market, "desk": desk,
        "feed_sources": sorted({i["source"] for v in news.values() for i in v if i.get("source")}),
        "status": [
            _status("NSE prices", any(row["price"] is not None for row in nse),
                    f"{nse_source}: {sum(row['price'] is not None for row in nse)} watchlist counters",
                    "all NSE sources failed and no stored history"),
            _status("US big tech", glob, f"Yahoo Finance: {len(glob)} stocks", "yfinance unavailable"),
            _status("Tech news (RSS)", news and any(news.values()),
                    f"{sum(len(v) for v in news.values())} stories from {len(news)} desks", "all feeds failed"),
            _status("Nairobi events", events,
                    f"{len(events)} upcoming events (" + ", ".join(f"{k} {v}" for k, v in collect_events.counts.items()) + ")",
                    "Luma, Meetup and GDG unavailable"),
            _status("dev.to", reddit and any(reddit.values()),
                    f"{sum(len(v) for v in reddit.values())} posts"
                    + (f", cached for {', '.join(collect_community.cached)}" if collect_community.cached else ""),
                    "dev.to returned no posts"),
            _status("GitHub", gh_data, "activity, repos and commits", "GitHub API unavailable"),
            _status("Weather", weather, "Open-Meteo", "Open-Meteo unavailable"),
            _status("AI analysis", brief, LLM_NAME, f"{LLM_NAME} unavailable - reports show data only"),
            _status("MMF & special-fund yields",
                    bool(mmf.get("watch")) and any(w.get("yield") is not None for w in mmf["watch"]),
                    f"{sum(1 for w in mmf.get('watch') or [] if w.get('yield') is not None)} of {len(mmf.get('watch') or [])} "
                    f"watched funds · as at {mmf.get('as_of') or 'n/a'}",
                    "Serrari MMF feed unavailable"),
            _status("NSE book closures", bool(corp.get("upcoming") or corp.get("recent")),
                    (f"{len(corp.get('upcoming') or [])} upcoming" if corp.get("upcoming") else "none upcoming")
                    + f" · {len(corp.get('recent') or [])} recently closed",
                    "dividend calendars unavailable"),
            _status("Weekly NSE movers", bool(weekly.get("movers")),
                    f"{weekly.get('count', 0)} counters · as of {weekly.get('as_of') or 'n/a'}",
                    "afx chart feed unavailable"),
            _status("NSE technicals (52w, P/E)", bool((tech or {}).get("data")),
                    f"{(tech or {}).get('source')}: {len((tech or {}).get('data') or {})} counters · "
                    f"as of {(tech or {}).get('as_of')}", "TradingView scanner unavailable"),
            _status("Investor desk", bool(desk.get("counters")) and any(c.get("signal") for c in desk["counters"]),
                    f"{sum(1 for c in desk.get('counters') or [] if c.get('signal'))} counters with signals and "
                    "5-day ranges", "not enough stored history for signals"),
            {"name": "Instagram / WhatsApp / LinkedIn events", "ok": None, "detail": "not connected"},
        ],
    }
    prep = report_html.prepare(ctx)

    html_path = OUT_DIR / f"techwatch-{TODAY}.html"
    html_path.write_text(report_html.render_dashboard(ctx), encoding="utf-8")
    (OUT_DIR / "index.html").write_text(html_path.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"Dashboard built: {html_path}")
    # Website edition (public-safe: no GitHub activity, holdings or alert keywords). Publishing it
    # is the workflow's job and only happens when the SITE_PUBLISH repository variable is "true".
    if safe(lambda: site_build.write_edition(ctx, OUT_DIR / "edition"), None, "website edition"):
        print(f"Website edition built: {OUT_DIR / 'edition'}")

    pdf_path = OUT_DIR / f"tech-radar-{TODAY}.pdf"
    build_pdf(pdf_path, weather, nse, glob, gh_data, news, reddit, brief, news_take, ctx, prep)
    print(f"PDF built: {pdf_path}")

    send_email([(html_path, "html"), (pdf_path, "pdf")], report_html.render_email(ctx))


if __name__ == "__main__":
    run_alerts() if RUN_MODE == "alerts" else run_agent()