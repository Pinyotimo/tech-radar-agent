"""Temporary probe: event sources and NSE price-history sources, from GitHub's runner."""
import json, os, re
import requests

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36",
      "Accept-Language": "en"}
ORIGIN = "https://pinyotimo.github.io"

def show(name, r, pat=None, n=250):
    t = r.text
    hits = len(re.findall(pat, t)) if pat else ""
    print("P", name, r.status_code, len(t), "ACAO=", r.headers.get("access-control-allow-origin"), "hits=", hits,
          "|", re.sub(r"\s+", " ", t[:n]))

def get(name, url, pat=None, **kw):
    try:
        h = dict(UA, Origin=ORIGIN); h.update(kw.pop("headers", {}))
        show(name, requests.get(url, headers=h, timeout=20, **kw), pat)
    except Exception as e:
        print("P", name, "ERR", str(e)[:200])

# ---- events
get("meetup-find", "https://www.meetup.com/find/?location=ke--Nairobi&source=EVENTS&categoryId=546", r'"__typename":"Event"')
get("meetup-find2", "https://www.meetup.com/find/?keywords=tech&location=ke--Nairobi&source=EVENTS", r'"__typename":"Event"')
try:
    r = requests.get("https://www.meetup.com/find/?location=ke--Nairobi&source=EVENTS&categoryId=546", headers=UA, timeout=20)
    groups = sorted(set(re.findall(r'"urlname":"([^"]+)"', r.text)))[:40]
    titles = re.findall(r'"title":"([^"]{5,90})"', r.text)[:15]
    print("P meetup-groups", groups); print("P meetup-titles", titles)
    if groups:
        get("meetup-ical", f"https://www.meetup.com/{groups[0]}/events/ical/", r"BEGIN:VEVENT")
        get("meetup-rss", f"https://www.meetup.com/{groups[0]}/events/rss/", r"<item>")
except Exception as e:
    print("P meetup-groups ERR", e)
get("meetup-gql", "https://www.meetup.com/gql2", None)
get("eventbrite", "https://www.eventbrite.com/d/kenya--nairobi/science-and-tech--events/", r'"@type":"Event"')
get("eventbrite-ke", "https://www.eventbrite.com/d/kenya--nairobi/tech/", r'"@type":"Event"')
get("eventbrite-sj", "https://www.eventbrite.com/d/kenya--nairobi/science-and-tech--events/", r'window.__SERVER_DATA__')
get("bevy-search", "https://gdg.community.dev/api/search/?result_types=upcoming_event&country_code=KE", r'"title"')
get("bevy-events", "https://gdg.community.dev/api/event/?chapter_country=KE&status=Live", r'"title"')
get("allevents", "https://allevents.in/nairobi/technology", r'"@type":\s*"Event"')
get("devpost", "https://devpost.com/api/hackathons?search=kenya&status[]=upcoming&status[]=open", r'"title"')
get("luma-tech", "https://api.lu.ma/discover/get-paginated-events?discover_place_api_id=discplace-YSx1DPerjjIyq7M&pagination_limit=5", r'"api_id"')
get("commudle", "https://www.commudle.com/api/v2/events?city=nairobi", None)

# ---- price history
key = os.environ.get("MANSA_API_KEY", "")
mh = {"X-API-Key": key}
for path in ("markets/exchanges/NSE/stocks/SCOM/history", "markets/stocks/SCOM/history", "markets/exchanges/NSE/stocks/SCOM",
             "markets/exchanges/NSE/stocks/SCOM/prices", "markets/exchanges/NSE/stocks/SCOM/ohlc", "markets/exchanges/NSE/stocks/SCOM/intraday"):
    get("mansa " + path, "https://mansaapi.com/api/v1/" + path, None, headers=mh)
get("mansa-docs", "https://mansaapi.com/docs", r"history|historical|intraday|ohlc")
try:
    r = requests.get("https://mansaapi.com/docs", headers=UA, timeout=20)
    print("P mansa-doc-paths", sorted(set(re.findall(r"/api/v1/[A-Za-z0-9_/{}:.-]+", r.text)))[:60])
except Exception as e:
    print("P mansa-doc ERR", e)
get("stockanalysis-hist", "https://stockanalysis.com/quote/nase/SCOM/history/", r'"c":|close')
get("stockanalysis-api", "https://stockanalysis.com/api/symbol/a/nase-scom/history?range=5Y&period=daily", None)
get("afx-chart", "https://afx.kwayisi.org/chart/nse/scom", None)
get("yahoo-search", "https://query1.finance.yahoo.com/v1/finance/search?q=Safaricom", r'"symbol"')
cols = ["close", "Perf.1D", "Perf.W", "Perf.1M", "Perf.3M", "Perf.6M", "Perf.YTD", "Perf.Y", "Perf.5Y", "Perf.All",
        "close|1", "close|60", "High.All", "Low.All"]
try:
    r = requests.post("https://scanner.tradingview.com/kenya/scan", headers={"Origin": ORIGIN, "Content-Type": "text/plain"},
                      data=json.dumps({"symbols": {"tickers": ["NSEKE:SCOM"]}, "columns": cols}), timeout=20)
    show("tv-perf", r, None, 600)
except Exception as e:
    print("P tv-perf ERR", e)
get("tv-history-udf", "https://scanner.tradingview.com/symbol?symbol=NSEKE:SCOM&fields=Perf.All,Perf.5Y,close", None)
