"""TechWatch website: one page per day plus a home page with the archive.

agent.py calls write_edition() at the end of every digest run. It writes the public edition of
the dashboard (report_html.render_dashboard(public=True): no GitHub activity, no holdings, no
alert keywords) and a small meta.json into output/edition/.

The workflow then runs:
    python site_build.py output/edition <site-dir>
which copies the edition to <site-dir>/days/YYYY-MM-DD/ (a later run on the same day replaces
it) and rebuilds the home page, latest/, archive.json and 404.html from every stored edition.
<site-dir> is a checkout of the gh-pages branch, which GitHub Pages serves.
"""
import json
import math
import shutil
import sys
from datetime import datetime
from pathlib import Path

import report_html
from report_html import e, fmt_pct, icon, tone, trunc

SITE_TITLE = "TechWatch Daily"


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


def write_edition(ctx, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(report_html.render_dashboard(ctx, public=True), encoding="utf-8")
    (out / "meta.json").write_text(json.dumps(edition_meta(ctx), indent=1, allow_nan=False), encoding="utf-8")
    return out


# ------------------------------------------------------------------ site (called by the workflow)
def load_editions(site):
    eds = []
    for m in sorted((site / "days").glob("*/meta.json")):
        try:
            eds.append(json.loads(m.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return sorted(eds, key=lambda x: x["date"])


def line_chart(points, label, lo=None, hi=None, fmt="{:.0f}", W=640, H=170):
    """points: [(date, value)] -> small interactive line chart (uses the dashboard's chart CSS)."""
    pts = [(d, v) for d, v in points if v is not None]
    if len(pts) < 2:
        return '<p class="note">The chart fills in as daily editions build up.</p>'
    vals = [v for _, v in pts]
    lo = min(vals) if lo is None else lo
    hi = max(vals) if hi is None else hi
    if hi == lo:
        hi, lo = hi + 1, lo - 1
    L, R, T, B = 6, 44, 10, 22
    step = (W - L - R) / (len(pts) - 1)

    def Y(v):
        return T + (hi - v) / (hi - lo) * (H - T - B)

    xy = [(L + i * step, Y(v)) for i, (_, v) in enumerate(pts)]
    d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    tn = "up" if vals[-1] >= vals[0] else "down"
    out = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="{e(label)}">']
    for k in range(3):
        v = lo + (hi - lo) * k / 2
        out.append(f'<line class="grid" x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>'
                   f'<text class="axis" x="{W - R + 6}" y="{Y(v) + 4:.1f}">{fmt.format(v)}</text>')
    out.append(f'<g class="lineview {tn}"><path class="area" d="{d} L{xy[-1][0]:.1f},{H - B} L{xy[0][0]:.1f},{H - B} Z"/>'
               f'<path class="line" d="{d}"/></g>')
    every = max(1, len(pts) // 6)
    for i in range(0, len(pts), every):
        out.append(f'<text class="axis" x="{xy[i][0]:.1f}" y="{H - 5}" text-anchor="middle">'
                   f'{datetime.fromisoformat(pts[i][0]).strftime("%d %b")}</text>')
    out.append(f'<line class="xhair" x1="0" x2="0" y1="{T}" y2="{H - B}"/>')
    for i, ((dd, v), (x, y)) in enumerate(zip(pts, xy)):
        tip = f"<b>{datetime.fromisoformat(dd).strftime('%a %d %b %Y')}</b><br>{e(label)}: {fmt.format(v)}"
        out.append(f'<circle class="pt {tn}" cx="{x:.1f}" cy="{y:.1f}" r="3"/>'
                   f'<rect class="hit" x="{x - step / 2:.1f}" y="{T}" width="{step:.1f}" height="{H - T - B}" '
                   f'data-x="{x:.1f}" data-tip="{e(tip)}"/>')
    out.append("</svg>")
    return "".join(out)


def _pill(score, label):
    if score is None:
        return '<span class="pill">n/a</span>'
    cls = "up" if score >= 25 else "down" if score <= -25 else "flat"
    return f'<span class="pill {cls}">{e(label)} {score:+d}</span>'


def render_home(eds, now):
    latest = eds[-1]
    day_url = f'days/{latest["date"]}/'
    brief = "".join(f"<li>{e(l)}</li>" for l in latest.get("brief") or []) or \
        "<li>The AI briefing was unavailable for this edition. Open it for the data.</li>"
    mood = latest.get("mood")
    tiles = [("Market mood", f'{mood["index"]}/100' if mood else "n/a", mood["label"] if mood else "no reading", "gauge"),
             ("Stories", str(latest.get("stories", 0)), "collected and ranked", "newspaper"),
             ("Events this week", str(latest.get("events_week", 0)), "Nairobi tech events", "calendar-days"),
             ("Editions", str(len(eds)), f'since {datetime.fromisoformat(eds[0]["date"]).strftime("%d %b %Y")}', "archive")]
    tl = "".join(f'<div class="tile"><div class="tile-l">{icon(ic)}{e(l)}</div><div class="tile-v">{e(v)}</div>'
                 f'<div class="tile-s">{e(s)}</div></div>' for l, v, s, ic in tiles)
    chips = ""
    for c in latest.get("counters") or []:
        rng = (f'<span class="wl-r mono">5d {c["low_pct"]:+.1f}% to {c["high_pct"]:+.1f}%</span>'
               if c.get("low_pct") is not None else '<span class="wl-r muted">no estimate</span>')
        chips += (f'<a class="wl" href="{day_url}#desk-{e(c["sym"].lower())}"><div class="wl-h"><span class="tick">{e(c["sym"])}</span>'
                  f'<span class="chg {tone(c.get("chg_1d"))}">{fmt_pct(c.get("chg_1d"))}</span></div>'
                  f'<b class="mono">KES {c["price"]:,.2f}</b>{_pill(c.get("score"), c.get("label") or "")}{rng}</a>')
    heads = "".join(f'<li><a href="{e(h.get("url") or day_url)}" target="_blank" rel="noopener">{e(trunc(h["title"], 120))}</a>'
                    f'<span class="muted"> · {e(h.get("source") or "")}</span></li>' for h in latest.get("headlines") or [])

    mood_chart = line_chart([(x["date"], (x.get("mood") or {}).get("index")) for x in eds], "Market mood", 0, 100)
    syms = []
    for x in eds:
        for c in x.get("counters") or []:
            if c["sym"] not in syms:
                syms.append(c["sym"])
    small = ""
    for s in syms:
        pts = [(x["date"], next((c.get("score") for c in x.get("counters") or [] if c["sym"] == s), None)) for x in eds]
        small += (f'<div class="sm"><div class="chart-t"><span class="tick">{e(s)}</span> signal score</div>'
                  f'{line_chart(pts, s + " signal score", -100, 100, "{:+.0f}", W=420, H=130)}</div>')

    months = {}
    for x in reversed(eds):
        months.setdefault(datetime.fromisoformat(x["date"]).strftime("%B %Y"), []).append(x)
    arch = ""
    for mth, items in months.items():
        cards = ""
        for x in items:
            d = datetime.fromisoformat(x["date"])
            top = (x.get("headlines") or [{}])[0].get("title") or "No headlines collected"
            more = "".join(f"<li>{e(trunc(h['title'], 80))}</li>" for h in (x.get("headlines") or [])[1:3])
            m = x.get("mood")
            text = " ".join([x["date"], x.get("weekday", "")] + [h["title"] for h in x.get("headlines") or []]
                            + [c["sym"] for c in x.get("counters") or []]).lower()
            cards += (f'<a class="ed" href="days/{x["date"]}/" data-text="{e(text)}">'
                      f'<div class="ed-d"><b>{d.day}</b><span>{d.strftime("%a")}</span></div>'
                      f'<div class="ed-b"><h3>{e(trunc(top, 96))}</h3><ul>{more}</ul>'
                      f'<div class="ed-m"><span>{x.get("stories", 0)} stories</span>'
                      f'{_mood_pill(m)}</div></div></a>')
        arch += f'<section class="month"><h2>{e(mth)}</h2><div class="eds">{cards}</div></section>'

    gen = now.strftime("%d %b %Y %H:%M EAT")
    body = f"""
<div class="home">
  <section class="hero home-hero">
    <div class="hero-l">
      <div class="hero-k">{icon("radar")}Latest edition · {e(latest["weekday"])} {e(datetime.fromisoformat(latest["date"]).strftime("%d %B %Y"))}</div>
      <ol class="brief">{brief}</ol>
      <div class="hero-foot"><a class="btn-open" href="{day_url}">Open the full digest {icon("arrow-right")}</a>
      <span>{report_html.badge("ai")} Briefing written by {e(latest.get("model") or "the AI model")} from the day's data.</span></div>
    </div>
    <div class="tiles">{tl}</div>
  </section>

  <h2 class="h-sec">{icon("chart-line")}NSE watchlist today</h2>
  <div class="wls">{chips or '<p class="note">No watchlist prices in this edition.</p>'}</div>
  <p class="note">Signals and 5-day ranges are rule-based estimates, not advice. Each card opens the counter's full analysis.</p>

  <div class="two home-two">
    <div class="card"><h3>{icon("newspaper")}Top stories</h3><ul class="heads">{heads or "<li class=muted>No headlines collected.</li>"}</ul></div>
    <div class="card"><h3>{icon("gauge")}Market mood by edition</h3>{mood_chart}
      <p class="note">0 to 100 from NSE breadth (60%) and market-headline tone (40%).</p></div>
  </div>

  <div class="card"><h3>{icon("activity")}Signal score history</h3><div class="sms">{small or '<p class="note">No signals yet.</p>'}</div>
    <p class="note">Score from -100 to +100 per edition: trend, momentum, RSI, news tone and the 5-day estimate. A history of
    estimates, not a record of good calls.</p></div>

  <div class="arch-h"><h2 class="h-sec">{icon("archive")}Archive</h2>
    <label class="search">{icon("search")}<input id="q" type="search" placeholder="Search headlines, dates or counters" aria-label="Search editions"></label></div>
  {arch}
  <p class="note" id="noresults" hidden>No edition matches that search.</p>
</div>"""
    return page(f"{SITE_TITLE} · {datetime.fromisoformat(latest['date']).strftime('%d %b %Y')}", body, gen, HOME_JS)


def _mood_pill(m):
    if not m:
        return ""
    cls = "up" if m["index"] >= 60 else "down" if m["index"] <= 40 else "flat"
    return f'<span class="pill {cls}">mood {m["index"]} · {e(m["label"])}</span>'


def page(title, body, gen, js="", base=""):
    return f"""<!doctype html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="color-scheme" content="light dark"><meta name="theme-color" content="#142238"><meta name="robots" content="noindex">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Manrope:wght@700;800&family=JetBrains+Mono:wght@500;600&display=swap" rel="stylesheet">
<script>(function(){{var t=localStorage.getItem('tw-theme')||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');document.documentElement.dataset.theme=t;}})();</script>
<style>{report_html.CSS}{_desk_css()}{HOME_CSS}</style>
</head>
<body>
<header class="top">
  <a class="brand" href="{base or './'}" style="text-decoration:none"><span class="logo">{icon("radar")}</span><div><b>{SITE_TITLE}</b><span>Tech, Nairobi and NSE briefing</span></div></a>
  <div class="top-mid"><span class="live"><i></i>Updated {e(gen)}</span></div>
  <button class="theme" id="theme" aria-label="Toggle light or dark theme">{icon("moon", "i-dark")}{icon("sun", "i-light")}</button>
</header>
<main class="home-main">{body}
<footer class="foot">{SITE_TITLE} · built automatically from the daily TechWatch run · prices are end-of-day or delayed ·
estimates and signals are rule-based and are not investment advice.</footer></main>
<div id="tip" role="tooltip" hidden></div>
<script src="https://unpkg.com/lucide@latest"></script>
<script>{report_html.JS}</script>{js}
</body></html>"""


def _desk_css():
    import report_desk
    return report_desk.CSS


def build_site(site):
    site = Path(site)
    eds = load_editions(site)
    if not eds:
        raise SystemExit("no editions found under " + str(site / "days"))
    now = datetime.fromisoformat(eds[-1]["generated"])
    (site / "index.html").write_text(render_home(eds, now), encoding="utf-8")
    latest = site / "latest"
    latest.mkdir(exist_ok=True)
    tgt = f'../days/{eds[-1]["date"]}/'
    (latest / "index.html").write_text(
        f'<!doctype html><meta charset="utf-8"><meta name="robots" content="noindex">'
        f'<meta http-equiv="refresh" content="0; url={tgt}"><title>Latest edition</title>'
        f'<a href="{tgt}">Open the latest edition</a>', encoding="utf-8")
    (site / "archive.json").write_text(json.dumps({
        "updated": eds[-1]["generated"],
        "editions": [{"date": x["date"], "weekday": x.get("weekday"),
                      "title": ((x.get("headlines") or [{}])[0]).get("title"),
                      "mood": (x.get("mood") or {}).get("index")} for x in eds]}, indent=1), encoding="utf-8")
    (site / "404.html").write_text(page("Not found · " + SITE_TITLE,
                                        '<div class="card" style="margin-top:30px"><h3>That page is not here.</h3>'
                                        '<p class="note">It may be an edition that was never built.</p>'
                                        '<p><a class="btn-open" href="/tech-radar-agent/">Back to all editions</a></p></div>',
                                        now.strftime("%d %b %Y %H:%M EAT"), base="/tech-radar-agent/"),
                                   encoding="utf-8")
    (site / ".nojekyll").write_text("", encoding="utf-8")
    return eds


def publish(edition_dir, site):
    edition_dir, site = Path(edition_dir), Path(site)
    meta = json.loads((edition_dir / "meta.json").read_text(encoding="utf-8"))
    day = site / "days" / meta["date"]
    day.mkdir(parents=True, exist_ok=True)
    for name in ("index.html", "meta.json"):
        shutil.copyfile(edition_dir / name, day / name)
    eds = build_site(site)
    print(f"Site: published {meta['date']} · {len(eds)} edition(s) in {site}")


HOME_CSS = r"""
.home-main{max-width:1240px;margin:0 auto;padding:24px 22px 60px}
.home-hero{margin-bottom:26px}.home-hero .tile .ic{color:#93C5FD}
.btn-open{display:inline-flex;align-items:center;gap:8px;background:#fff;color:#0F172A;font-weight:700;text-decoration:none;padding:9px 16px;border-radius:10px}
.btn-open:hover{background:#DBEAFE}
.h-sec{display:flex;align-items:center;gap:10px;font-size:20px;margin:30px 0 14px;letter-spacing:-.01em}
.h-sec .ic{width:20px;height:20px;color:var(--blue)}
.wls{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:12px}
.wl{display:flex;flex-direction:column;gap:6px;background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:14px;
text-decoration:none;box-shadow:var(--shadow);transition:box-shadow .15s,transform .15s}
.wl:hover{box-shadow:var(--shadow-h);transform:translateY(-2px)}.wl b{font-size:18px}.wl .pill{align-self:flex-start}
.wl-h{display:flex;justify-content:space-between;align-items:center}.wl-r{font-size:12px;color:var(--muted)}
.home-two{margin:22px 0}
.heads{list-style:none;margin:0;padding:0}.heads li{padding:9px 0;border-top:1px solid var(--border);font-size:14px}
.heads li:first-child{border-top:0}.heads a{font-weight:600;text-decoration:none}.heads a:hover{text-decoration:underline}
.chart .pt.up{fill:var(--up)}.chart .pt.down{fill:var(--down)}
.sms{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px}
.arch-h{display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;margin-top:34px}
.search{display:flex;align-items:center;gap:8px;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:7px 12px;min-width:280px}
.search input{border:0;outline:0;background:transparent;color:var(--ink);font:14px var(--font);width:100%}
.month h2{font-size:14px;text-transform:uppercase;letter-spacing:.1em;color:var(--muted);margin:22px 0 10px}
.eds{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:12px}
.ed{display:flex;gap:14px;background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:14px;text-decoration:none;
box-shadow:var(--shadow);transition:box-shadow .15s,transform .15s}.ed:hover{box-shadow:var(--shadow-h);transform:translateY(-2px)}
.ed-d{flex:none;width:54px;height:58px;border-radius:12px;display:grid;place-items:center;align-content:center;
background:linear-gradient(135deg,var(--navy),var(--midnight));color:#fff}
.ed-d b{font:800 22px var(--font-display);line-height:1}.ed-d span{font-size:11px;color:#93C5FD;text-transform:uppercase;letter-spacing:.08em}
.ed-b{min-width:0}.ed-b h3{margin:0 0 4px;font-size:15px;line-height:1.35}
.ed-b ul{margin:0 0 8px;padding-left:16px;font-size:12.5px;color:var(--muted)}
.ed-m{display:flex;gap:8px;align-items:center;font-size:12px;color:var(--muted)}
@media (max-width:900px){.home-hero{grid-template-columns:minmax(0,1fr)}.eds{grid-template-columns:minmax(0,1fr)}.search{min-width:0;width:100%}}
"""

HOME_JS = r"""<script>
(function(){
  var q=document.getElementById('q');if(!q)return;
  q.addEventListener('input',function(){
    var t=q.value.trim().toLowerCase(),shown=0;
    document.querySelectorAll('.ed').forEach(function(a){var ok=!t||a.dataset.text.indexOf(t)>=0;a.hidden=!ok;if(ok)shown++;});
    document.querySelectorAll('.month').forEach(function(m){m.hidden=!m.querySelector('.ed:not([hidden])');});
    document.getElementById('noresults').hidden=shown>0;
  });
})();
</script>"""


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python site_build.py <edition-dir> <site-dir>")
    publish(sys.argv[1], sys.argv[2])
