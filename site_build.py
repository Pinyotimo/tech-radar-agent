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
import json
import math
import shutil
import sys
from datetime import date, datetime
from pathlib import Path

import report_html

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
        "events_week": sum(1 for ev in P["events"] if ev["days"] <= 7),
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
        "mmf": _pick(mmf, ("as_of", "market_avg", "watch", "mmfs", "history", "macro", "source_url")),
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
def build_archive(site):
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
    (site / "data" / "archive.json").write_text(
        json.dumps({"updated": eds[-1]["generated"], "editions": eds}, separators=(",", ":")), encoding="utf-8")
    return eds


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
    shutil.copyfile(app_dir / "index.html", site / "404.html")
    (site / ".nojekyll").write_text("", encoding="utf-8")


def publish(edition_dir, site, app_dir=None):
    edition_dir, site = Path(edition_dir), Path(site)
    meta = json.loads((edition_dir / "meta.json").read_text(encoding="utf-8"))
    for sub, name in (("days", "data.json"), ("meta", "meta.json")):
        (site / "data" / sub).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(edition_dir / name, site / "data" / sub / f"{meta['date']}.json")
    eds = build_archive(site)
    if app_dir:
        install_app(app_dir, site)
    print(f"Site: published {meta['date']} · {len(eds)} edition(s) in {site}")


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        raise SystemExit("usage: python site_build.py <edition-dir> <site-dir> [web/dist]")
    publish(*sys.argv[1:])
