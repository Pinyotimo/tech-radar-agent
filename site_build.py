"""TechWatch website data: one JSON file per day plus an archive index, for the React site in web/.

agent.py calls write_edition() at the end of every digest run. It writes output/edition/data.json
(everything a day page shows) and meta.json (a summary for the home page and archive), both built
from report_html.public_ctx(): no GitHub activity, no holdings, no alert keywords.

The workflow then runs:
    python site_build.py output/edition <site-dir> [web/dist]
which stores the day as <site-dir>/data/days/YYYY-MM-DD.json (a later run on the same day replaces
it), rebuilds <site-dir>/data/archive.json from every stored day, and copies the built React app
into <site-dir>. <site-dir> is a checkout of the gh-pages branch, which GitHub Pages serves.
"""
import html
import json
import math
import os
import shutil
import sys
import time
from datetime import date, datetime
from pathlib import Path

import re

import requests

import dividends
import economy
import report_html

# Public address of the site, for canonical links, social cards and the sitemap.
SITE_URL = os.environ.get("SITE_URL", "https://pinyotimo.github.io/tech-radar-agent/").rstrip("/") + "/"

# ------------------------------------------------------------------ edition (called by agent.py)
def _clean(v):
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    return v


def edition_meta(ctx):
    pub = report_html.public_ctx(ctx)
    P = report_html.prepare(pub)
    now = pub["now"]
    desk = pub.get("desk") or {}
    counters = []
    for c in desk.get("counters") or []:
        if c.get("price") is None:
            continue
        ind, sig, fc = c.get("ind") or {}, c.get("signal") or {}, c.get("fc") or {}
        counters.append({"sym": c["sym"], "name": c["name"], "price": c["price"], "chg_1d": ind.get("chg_1d"),
                         "score": sig.get("score"), "label": sig.get("label"),
                         "exp_pct": fc.get("exp_pct"), "low_pct": fc.get("low_pct"), "high_pct": fc.get("high_pct"),
                         "p_up": fc.get("p_up")})
    mood = desk.get("mood")
    return _clean({
        "date": now.strftime("%Y-%m-%d"),
        "weekday": now.strftime("%A"),
        "generated": now.isoformat(timespec="minutes"),
        "brief": report_html.lines(pub.get("brief")),
        "headlines": [{"title": i["title"], "url": i.get("url"), "source": i.get("source") or i["desk"],
                       "desk": i["desk"]} for i in P["items"][:5]],
        "stories": len(P["items"]),
        "events_week": sum(1 for ev in P["events"] if ev["days"] <= 7 and (ev.get("is_tech") or ev.get("is_hack"))),
        "mood": {"index": mood["index"], "label": mood["label"]} if mood else None,
        "counters": counters,
        "model": pub.get("llm_name"),
    })


def _jsonable(v):
    """Recursively turn ctx values into JSON: datetimes to ISO strings, tuples/sets to lists, NaN to null."""
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if isinstance(v, float):
        return None if (math.isnan(v) or math.isinf(v)) else round(v, 6)
    if isinstance(v, dict):
        return {str(k): _jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, set)):
        return [_jsonable(x) for x in v]
    if v is None or isinstance(v, (str, int, bool)):
        return v
    return str(v)


def _pick(d, keys):
    return {k: d.get(k) for k in keys if d.get(k) is not None}


NEWS_KEYS = ("title", "url", "source", "desk", "published", "summary", "why", "impact", "flags", "score",
             "is_ai", "is_dev", "sentiment", "tickers")
EVENT_KEYS = ("name", "url", "organizer", "start", "end", "online", "is_hack", "is_meetup", "is_tech", "days",
              "register_now", "is_free", "price_text", "area", "city", "cover", "sold_out", "availability",
              "approval", "near_capacity", "spots", "guests", "source")


def edition_data(ctx):
    """Everything the React site shows for one day, from the public copy of ctx only.

    Whitelisted field by field, so GitHub activity, holdings (PORTFOLIO_JSON) and alert keywords
    cannot reach the published JSON even if ctx grows new keys later."""
    pub = report_html.public_ctx(ctx)
    P = report_html.prepare(pub)
    now = pub["now"]
    w = pub.get("weather")
    weather = None
    if w:
        c, dl = w["current"], w["daily"]
        weather = {"temp": c.get("temperature_2m"), "cond": (pub.get("wmo") or {}).get(c.get("weather_code"), ""),
                   "hi": dl["temperature_2m_max"][0], "lo": dl["temperature_2m_min"][0],
                   "rain": dl["precipitation_probability_max"][0]}
    desk = pub.get("desk") or {}
    counters = []
    for c in desk.get("counters") or []:
        counters.append({
            "sym": c["sym"], "name": c["name"], "price": c.get("price"), "fresh": c.get("fresh", True),
            "series": c.get("series") or [], "ind": c.get("ind") or {}, "fc": c.get("fc"), "signal": c.get("signal"),
            "news": [_pick(it, NEWS_KEYS) for it in c.get("news") or []], "corp": c.get("corp") or [],
            "note": (desk.get("notes") or {}).get(c["sym"]),
        })
    mmf = pub.get("mmf") or {}
    corp = pub.get("corporate_actions") or {}
    data = {
        "version": 1,
        "meta": {"date": now.strftime("%Y-%m-%d"), "weekday": now.strftime("%A"),
                 "generated": now.isoformat(timespec="minutes"), "model": pub.get("llm_name"),
                 "location": (pub.get("location") or {}).get("name") if isinstance(pub.get("location"), dict)
                 else pub.get("location"), "nse_source": pub.get("nse_source")},
        "weather": weather,
        "brief": report_html.lines(pub.get("brief")),
        "market_take": report_html.lines(pub.get("market_take")),
        "news_take": {k: report_html.lines(v) for k, v in (pub.get("news_take") or {}).items()},
        "news": [_pick(it, NEWS_KEYS) for it in P["items"]],
        "events": [_pick(ev, EVENT_KEYS) for ev in P["events"]],
        "ops": P["ops"],
        "nse": [_pick(r, ("sym", "name", "price", "pct", "volume", "fresh", "series")) for r in pub.get("nse") or []],
        "nse_market": [_pick(r, ("sym", "name", "price", "pct", "volume")) for r in pub.get("nse_market") or []],
        "weekly": pub.get("weekly") or {},
        "glob": [_pick(r, ("sym", "name", "price", "pct", "pct30", "ohlc")) for r in pub.get("glob") or []],
        "corporate_actions": {"upcoming": corp.get("upcoming") or [], "recent": corp.get("recent") or []},
        "mmf": _pick(mmf, ("as_of", "market_avg", "watch", "mmfs", "special", "history", "macro", "source_url")),
        "reddit": pub.get("reddit") or {},
        "desk": {"counters": counters, "mood": desk.get("mood"),
                 "market_news": [_pick(it, NEWS_KEYS) for it in desk.get("market_news") or []],
                 "corr": desk.get("corr") or {}, "tech_source": desk.get("tech_source"),
                 "tech_as_of": desk.get("tech_as_of"), "tech_stale": desk.get("tech_stale")},
        "status": [_pick(st, ("name", "ok", "detail")) | {"ok": st.get("ok")} for st in pub.get("status") or []],
    }
    return _jsonable(data)


def write_edition(ctx, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "meta.json").write_text(json.dumps(edition_meta(ctx), indent=1, allow_nan=False), encoding="utf-8")
    (out / "data.json").write_text(json.dumps(edition_data(ctx), separators=(",", ":"), allow_nan=False),
                                   encoding="utf-8")
    return out


# ------------------------------------------------------------------ site (called by the workflow)
def _slim(e):
    """Archive entry for an older edition: only what the archive list, search and history charts use."""
    return {"date": e["date"], "weekday": e.get("weekday"), "generated": e.get("generated"),
            "headlines": [{"title": h.get("title")} for h in e.get("headlines") or []],
            "stories": e.get("stories"), "events_week": e.get("events_week"), "mood": e.get("mood"),
            "counters": [{"sym": c.get("sym"), "score": c.get("score")} for c in e.get("counters") or []],
            "brief": []}


def build_archive(site):
    """archive.json: the newest edition in full, older ones slimmed (see _slim) so the file the home
    page loads grows by well under 1 KB per edition."""
    site = Path(site)
    eds = []
    for m in sorted((site / "data" / "meta").glob("*.json")):
        try:
            eds.append(json.loads(m.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    eds.sort(key=lambda x: x["date"])
    if not eds:
        raise SystemExit("no editions found under " + str(site / "data" / "meta"))
    out = [_slim(e) for e in eds[:-1]] + [eds[-1]]
    (site / "data" / "archive.json").write_text(
        json.dumps({"updated": eds[-1]["generated"], "editions": out}, separators=(",", ":")), encoding="utf-8")
    return eds


# ------------------------------------------------------------------ AI text kept across same-day runs
def _keep_ai(old, new):
    """A later run on the same day may get no AI text (for example when the Groq daily limit is used up).
    Keep the earlier run's AI text in that case instead of wiping it from the site. Returns True if any
    text was carried over."""
    kept = False
    if not new.get("brief") and old.get("brief"):
        new["brief"], kept = old["brief"], True
    if not new.get("market_take") and old.get("market_take"):
        new["market_take"], kept = old["market_take"], True
    for k, v in (old.get("news_take") or {}).items():
        if v and not (new.get("news_take") or {}).get(k):
            new.setdefault("news_take", {})[k], kept = v, True
    why = {n.get("url"): n.get("why") for n in old.get("news") or [] if n.get("url") and n.get("why")}
    for n in new.get("news") or []:
        if not n.get("why") and n.get("url") in why:
            n["why"], kept = why[n["url"]], True
    notes = {c.get("sym"): c.get("note") for c in (old.get("desk") or {}).get("counters") or [] if c.get("note")}
    for c in (new.get("desk") or {}).get("counters") or []:
        if not c.get("note") and c.get("sym") in notes:
            c["note"], kept = notes[c["sym"]], True
    if kept and isinstance(new.get("meta"), dict):
        new["meta"]["ai_from"] = (old.get("meta") or {}).get("generated")
    if kept:
        # The status list should say the AI text is there (from the earlier run), not that AI failed.
        old_ai = next((s for s in old.get("status") or [] if s.get("name") == "AI analysis" and s.get("ok")), None)
        for s in new.get("status") or []:
            if s.get("name") == "AI analysis" and not s.get("ok") and old_ai:
                s.update(ok=True, detail=f"{old_ai.get('detail') or 'AI'} (from the earlier run today)")
    return kept


# ------------------------------------------------------------------ static pages for search and sharing
def _esc(v):
    return html.escape(str(v or ""), quote=True)


def edition_page(meta):
    """A small static page per edition at day/<date>/: real text for search engines and a proper title,
    description and image when the link is shared. It links into the interactive edition."""
    d = meta["date"]
    url = f"{SITE_URL}day/{d}/"
    app = f"../../#/day/{d}"
    dt = datetime.strptime(d, "%Y-%m-%d")
    nice = f"{dt:%A} {dt.day} {dt:%B %Y}"
    brief = [b for b in meta.get("brief") or [] if b]
    heads = meta.get("headlines") or []
    desc = (brief[0] if brief else "; ".join(h.get("title", "") for h in heads[:2])) or \
        "Tech news, NSE watchlist signals, money market yields and Nairobi tech events."
    desc = desc[:200]
    title = f"TechWatch Daily · {nice}"
    items = "".join(f"<li>{_esc(b)}</li>" for b in brief)
    links = "".join(
        f'<li><a href="{_esc(h["url"])}" rel="noopener" target="_blank">{_esc(h.get("title"))}</a>'
        f' <span>· {_esc(h.get("source"))}</span></li>'
        for h in heads if str(h.get("url") or "").startswith(("https://", "http://")))
    ld = json.dumps({"@context": "https://schema.org", "@type": "NewsArticle", "headline": title,
                     "datePublished": meta.get("generated"), "dateModified": meta.get("generated"),
                     "description": desc, "url": url, "image": [SITE_URL + "og-image.png"],
                     "publisher": {"@type": "Organization", "name": "TechWatch Daily"}}).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src 'self'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{_esc(title)}</title>
<meta name="description" content="{_esc(desc)}">
<link rel="canonical" href="{url}">
<link rel="icon" href="../../favicon.svg" type="image/svg+xml">
<link rel="alternate" type="application/rss+xml" title="TechWatch Daily" href="../../feed.xml">
<meta property="og:type" content="article"><meta property="og:site_name" content="TechWatch Daily">
<meta property="og:title" content="{_esc(title)}"><meta property="og:description" content="{_esc(desc)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{SITE_URL}og-image.png">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{_esc(title)}">
<meta name="twitter:description" content="{_esc(desc)}"><meta name="twitter:image" content="{SITE_URL}og-image.png">
<script type="application/ld+json">{ld}</script>
<style>body{{font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;max-width:720px;margin:0 auto;padding:28px 18px;color:#0f172a;background:#f7f9fc}}
@media (prefers-color-scheme:dark){{body{{color:#e2e8f0;background:#0b1120}}a{{color:#93c5fd}}span{{color:#94a3b8}}}}
.btn{{display:inline-block;margin:10px 0 22px;padding:12px 18px;border-radius:12px;background:#2563eb;color:#fff;text-decoration:none;font-weight:600}}
h1{{font-size:26px;line-height:1.25;margin:6px 0 4px}}small{{color:#64748b}}li{{margin:6px 0}}span{{color:#64748b;font-size:14px}}</style>
</head><body>
<small>TechWatch Daily · Tech, Nairobi &amp; NSE briefing</small>
<h1>{_esc(nice)}</h1>
<a class="btn" href="{app}">Open the full edition</a>
{f"<h2>Briefing</h2><ol>{items}</ol>" if items else ""}
{f"<h2>Top stories</h2><ul>{links}</ul>" if links else ""}
<p><small>{_esc(meta.get("stories"))} stories ranked · NSE signals and 5-day ranges are rule-based estimates, not investment advice. <a href="../../">All editions</a></small></p>
</body></html>
"""


def write_static(site, eds):
    """Per-edition pages, sitemap.xml and a 404 page that search engines skip."""
    site = Path(site)
    for e in eds:
        page = site / "day" / e["date"] / "index.html"
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(edition_page(e), encoding="utf-8")
    urls = [(SITE_URL, eds[-1].get("generated"))] + [(f"{SITE_URL}day/{e['date']}/", e.get("generated")) for e in eds]
    body = "".join(f"<url><loc>{_esc(u)}</loc>" + (f"<lastmod>{_esc(m)}</lastmod>" if m else "") + "</url>"
                   for u, m in urls)
    (site / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>\n', encoding="utf-8")
    write_feed(site, eds)
    idx = site / "index.html"
    if idx.exists():
        nf = idx.read_text(encoding="utf-8").replace("<head>", '<head>\n    <meta name="robots" content="noindex" />', 1)
        (site / "404.html").write_text(nf, encoding="utf-8")


def _rfc822(iso):
    try:
        return datetime.fromisoformat(iso).strftime("%a, %d %b %Y %H:%M:%S %z")
    except (TypeError, ValueError):
        return None


def write_feed(site, eds, limit=30):
    """RSS 2.0 feed of the newest editions (feed.xml): the AI briefing and top headlines of each,
    linking to that day's page. Public data only, like the rest of the site."""
    items = []
    for e in reversed(eds[-limit:]):
        link = f"{SITE_URL}day/{e['date']}/"
        heads = e.get("headlines") or []
        title = f"TechWatch Daily · {e.get('weekday', '')} {e['date']}" + (f": {heads[0].get('title')}" if heads else "")
        parts = []
        if e.get("brief"):
            parts.append("<ul>" + "".join(f"<li>{html.escape(str(b))}</li>" for b in e["brief"]) + "</ul>")
        if heads:
            parts.append("<p>Top stories:</p><ul>" + "".join(
                f'<li><a href="{html.escape(h.get("url") or link, quote=True)}">{html.escape(h.get("title") or "")}</a>'
                + (f" · {html.escape(h.get('source') or '')}" if h.get("source") else "") + "</li>" for h in heads[:5]) + "</ul>")
        parts.append(f'<p><a href="{link}">Open the full edition</a></p>')
        pub = _rfc822(e.get("generated"))
        items.append("<item>"
                     f"<title>{_esc(title)}</title><link>{_esc(link)}</link>"
                     f'<guid isPermaLink="true">{_esc(link)}</guid>'
                     + (f"<pubDate>{pub}</pubDate>" if pub else "")
                     + f"<description>{_esc(''.join(parts))}</description></item>")
    last = _rfc822(eds[-1].get("generated")) if eds else None
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
           f"<title>TechWatch Daily</title><link>{_esc(SITE_URL)}</link>"
           "<description>Daily briefing on technology, the Nairobi tech scene and the Nairobi Securities Exchange.</description>"
           "<language>en</language>"
           f'<atom:link href="{_esc(SITE_URL)}feed.xml" rel="self" type="application/rss+xml"/>'
           + (f"<lastBuildDate>{last}</lastBuildDate>" if last else "")
           + "".join(items) + "</channel></rss>\n")
    (Path(site) / "feed.xml").write_text(xml, encoding="utf-8")


def install_app(app_dir, site):
    """Copy the built React app (web/dist) into the site root, replacing the previous build."""
    app_dir, site = Path(app_dir), Path(site)
    if not (app_dir / "index.html").exists():
        raise SystemExit(f"{app_dir} has no index.html; run `npm run build` in web/ first")
    shutil.rmtree(site / "assets", ignore_errors=True)
    for item in app_dir.iterdir():
        dst = site / item.name
        if item.is_dir():
            shutil.copytree(item, dst, dirs_exist_ok=True)
        else:
            shutil.copyfile(item, dst)
    shutil.copyfile(app_dir / "index.html", site / "404.html")   # write_static marks it noindex
    (site / ".nojekyll").write_text("", encoding="utf-8")


def publish(edition_dir, site, app_dir=None):
    edition_dir, site = Path(edition_dir), Path(site)
    meta = json.loads((edition_dir / "meta.json").read_text(encoding="utf-8"))
    data = json.loads((edition_dir / "data.json").read_text(encoding="utf-8"))
    day_f = site / "data" / "days" / f"{meta['date']}.json"
    meta_f = site / "data" / "meta" / f"{meta['date']}.json"
    if day_f.exists():
        try:
            old = json.loads(day_f.read_text(encoding="utf-8"))
            if _keep_ai(old, data):
                old_meta = json.loads(meta_f.read_text(encoding="utf-8")) if meta_f.exists() else {}
                if not meta.get("brief") and old_meta.get("brief"):
                    meta["brief"] = old_meta["brief"]
                print(f"Site: kept the earlier run's AI text for {meta['date']} (this run had none)")
        except (OSError, ValueError):
            pass
    for f in (day_f, meta_f):
        f.parent.mkdir(parents=True, exist_ok=True)
    day_f.write_text(json.dumps(data, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    meta_f.write_text(json.dumps(meta, indent=1, allow_nan=False), encoding="utf-8")
    eds = build_archive(site)
    if app_dir:
        install_app(app_dir, site)
    write_history(site)
    economy.write_economy(site)
    dividends.write_dividends(site)
    write_static(site, eds)
    print(f"Site: published {meta['date']} · {len(eds)} edition(s) in {site}")


HISTORY_URL = "https://stockanalysis.com/api/symbol/a/nase-{sym}/history"
HISTORY_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"}


def _watch_syms(site):
    """Watchlist tickers first, then every other NSE counter in the newest stored edition."""
    days = sorted((Path(site) / "data" / "days").glob("*.json"))
    if not days:
        return []
    ed = json.loads(days[-1].read_text(encoding="utf-8"))
    syms = [c.get("sym") for c in (ed.get("desk") or {}).get("counters", [])] or [q.get("sym") for q in ed.get("nse", [])]
    syms += [q.get("sym") for q in ed.get("nse_market") or []]
    out = []
    for s in syms:
        if isinstance(s, str) and re.fullmatch(r"[A-Z0-9]{2,10}", s) and s not in out:
            out.append(s)
    return out


def write_history(site, syms=None, fetch=None):
    """Daily OHLCV for each watchlist counter, about 5 years (the longest free history found), for the
    site's range filters: data/history/<SYM>.json. A failed fetch keeps the file from the last run."""
    out_dir = Path(site) / "data" / "history"
    out_dir.mkdir(parents=True, exist_ok=True)
    fetch_default = fetch is None
    syms = list(syms if syms is not None else _watch_syms(site))
    fetch = fetch or (lambda sym: requests.get(HISTORY_URL.format(sym=sym.lower()), headers=HISTORY_UA, timeout=25,
                                               params={"range": "10Y", "period": "daily"}))
    done = 0
    for sym in syms:
        try:
            r = fetch(sym)
            r.raise_for_status()
            rows = []
            for d in r.json().get("data") or []:
                t, c = d.get("t"), d.get("c")
                if isinstance(t, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", t) and isinstance(c, (int, float)) and c > 0:
                    rows.append([t, d.get("o"), d.get("h"), d.get("l"), c, d.get("v")])
            rows.sort(key=lambda x: x[0])
            if len(rows) < 5:
                raise ValueError(f"only {len(rows)} rows")
            doc = {"sym": sym, "source": "stockanalysis.com", "period": "daily", "as_of": rows[-1][0],
                   "cols": ["date", "open", "high", "low", "close", "volume"], "rows": rows}
            (out_dir / f"{sym}.json").write_text(json.dumps(doc, separators=(",", ":"), allow_nan=False), encoding="utf-8")
            done += 1
        except Exception as e:
            print(f"  ! price history {sym}: {e}")
        if fetch_default and len(syms) > 10:
            time.sleep(0.3)        # gentle on the source when fetching every counter
    have = sorted(f.stem for f in out_dir.glob("*.json") if f.stem != "index")
    (out_dir / "index.json").write_text(json.dumps({"updated": datetime.now().isoformat(timespec="minutes"), "syms": have}),
                                        encoding="utf-8")
    print(f"Site: price history for {done} counter(s)")
    return done


def refresh_app(site, app_dir):
    """Install a new build of the React app without a new edition (no data fetch, no AI calls)."""
    site = Path(site)
    install_app(app_dir, site)
    eds = build_archive(site)
    write_history(site)
    economy.write_economy(site)
    dividends.write_dividends(site)
    write_static(site, eds)
    print(f"Site: app refreshed · {len(eds)} edition(s) in {site}")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--app-only":
        refresh_app(sys.argv[2], sys.argv[3])
    elif len(sys.argv) in (3, 4):
        publish(*sys.argv[1:])
    else:
        raise SystemExit("usage: python site_build.py <edition-dir> <site-dir> [web/dist]\n"
                         "       python site_build.py --app-only <site-dir> web/dist")
