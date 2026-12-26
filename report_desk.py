"""Investor Desk for the HTML dashboard and the website.

Renders the `desk` dict that agent.build_investor_desk() computes (market_intel.py) as
interactive SVG charts, tables and cards. Same rules as report_html: no fetching, no invented
values, estimates always labelled as estimates. Holdings / profit-loss are never rendered here,
so the public website cannot leak them.
"""
from datetime import date, timedelta

import market_intel
from report_html import badge, e, empty, fmt_pct, icon, provenance, section, tone, trunc

COMP_LABEL = {"trend": "Trend", "momentum": "Momentum", "rsi": "RSI", "news": "News tone", "estimate": "5-day estimate"}


def _future_days(last, n):
    d, out = date.fromisoformat(str(last)[:10]), []
    while len(out) < n:
        d += timedelta(days=1)
        if market_intel.is_trading_day(d):
            out.append(d)
    return out


def _sma_path(prices, n=20):
    return [sum(prices[i - n + 1:i + 1]) / n if i >= n - 1 else None for i in range(len(prices))]


def price_fan(c, days=60):
    """Close line + 20-day average + 5-day estimate fan (80% range), with tooltips per day."""
    series = (c.get("series") or [])
    if len(series) < 2:
        return empty("Not enough stored closes to draw a chart yet.")
    full = [p for _, p in series]
    sma = _sma_path(full)[-days:]
    series = series[-days:]
    prices = [p for _, p in series]
    fc = c.get("fc")
    fut = _future_days(series[-1][0], fc["horizon"]) if fc else []
    W, H, L, R, T, B = 760, 270, 6, 70, 14, 26
    n = len(series) + len(fut)
    vals = prices + [v for v in sma if v] + ((fc["lo_path"] + fc["hi_path"]) if fc else [])
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.08 or hi * 0.01
    lo, hi = lo - pad, hi + pad
    step = (W - L - R) / max(1, n - 1)

    def X(i):
        return L + i * step

    def Y(v):
        return T + (hi - v) / (hi - lo) * (H - T - B)

    sym = c["sym"]
    out = [f'<svg class="chart fan" viewBox="0 0 {W} {H}" role="img" '
           f'aria-label="{e(sym)} closes, 20-day average and 5-day estimate range">']
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        out.append(f'<line class="grid" x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>'
                   f'<text class="axis" x="{W - R + 8}" y="{Y(v) + 4:.1f}">{v:,.2f}</text>')
    pts = [(X(i), Y(p)) for i, p in enumerate(prices)]
    d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    tn = "up" if prices[-1] >= prices[0] else "down"
    out.append(f'<g class="lineview {tn}"><path class="area" d="{d} L{pts[-1][0]:.1f},{H - B} L{pts[0][0]:.1f},{H - B} Z"/>'
               f'<path class="line" d="{d}"/></g>')
    sp = [(X(i), Y(v)) for i, v in enumerate(sma) if v]
    if len(sp) > 1:
        out.append('<path class="avgline" fill="none" d="M' + " L".join(f"{x:.1f},{y:.1f}" for x, y in sp) + '"/>')
    i0 = len(prices) - 1
    if fc:
        top = [(X(i0), Y(prices[-1]))] + [(X(i0 + k + 1), Y(v)) for k, v in enumerate(fc["hi_path"])]
        bot = [(X(i0 + k + 1), Y(v)) for k, v in enumerate(fc["lo_path"])][::-1] + [(X(i0), Y(prices[-1]))]
        out.append('<polygon class="fanband" points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in top + bot) + '"/>')
        med = [(X(i0), Y(prices[-1]))] + [(X(i0 + k + 1), Y(v)) for k, v in enumerate(fc["path"])]
        out.append('<path class="fanmid" d="M' + " L".join(f"{x:.1f},{y:.1f}" for x, y in med) + '"/>')
        out.append(f'<line class="today" x1="{X(i0):.1f}" x2="{X(i0):.1f}" y1="{T}" y2="{H - B}"/>'
                   f'<text class="axis" x="{X(i0) + 4:.1f}" y="{T + 10}">estimate →</text>')
    out.append(f'<circle class="lastdot {tn}" cx="{pts[-1][0]:.1f}" cy="{pts[-1][1]:.1f}" r="3.5"/>')
    every = max(1, n // 6)
    labels = [s[0] for s in series] + [f.isoformat() for f in fut]
    for i in range(0, n, every):
        out.append(f'<text class="axis" x="{X(i):.1f}" y="{H - 6}" text-anchor="middle">'
                   f'{date.fromisoformat(labels[i][:10]).strftime("%d %b")}</text>')
    out.append(f'<line class="xhair" x1="0" x2="0" y1="{T}" y2="{H - B}"/>')
    for i, (dd, p) in enumerate(series):
        chg = (p / prices[i - 1] - 1) * 100 if i else None
        avg = f"<br>20-day avg {sma[i]:,.2f}" if sma[i] else ""
        tip = (f"<b>{e(sym)}</b> · {date.fromisoformat(dd[:10]).strftime('%a %d %b %Y')}<br>"
               f"Close <b>KES {p:,.2f}</b> · {fmt_pct(chg)}{avg}")
        out.append(f'<rect class="hit" x="{X(i) - step / 2:.1f}" y="{T}" width="{step:.1f}" height="{H - T - B}" '
                   f'data-x="{X(i):.1f}" data-tip="{e(tip)}"/>')
    if fc:
        for k, f in enumerate(fut):
            i = i0 + k + 1
            tip = (f"<b>{e(sym)}</b> · estimate for {f.strftime('%a %d %b')}<br>"
                   f"Middle KES {fc['path'][k]:,.2f}<br>80% range {fc['lo_path'][k]:,.2f} – {fc['hi_path'][k]:,.2f}"
                   f"<br><i>Estimate, not a forecast you can rely on</i>")
            out.append(f'<rect class="hit" x="{X(i) - step / 2:.1f}" y="{T}" width="{step:.1f}" height="{H - T - B}" '
                       f'data-x="{X(i):.1f}" data-tip="{e(tip)}"/>')
    out.append("</svg>")
    legend = ('<div class="fan-key"><span><i class="k-line"></i>Close</span><span><i class="k-avg"></i>20-day average</span>'
              + ('<span><i class="k-fan"></i>5-day estimate, 80% range</span>' if fc else "") + '</div>')
    return "".join(out) + legend


def score_meter(score, label):
    pos = (score + 100) / 2
    cls = "up" if score >= 25 else "down" if score <= -25 else "flat"
    return (f'<div class="meter" title="Signal score {score:+d} on a scale from -100 to +100">'
            f'<div class="meter-bar"><span style="left:{pos:.0f}%"></span></div>'
            f'<div class="meter-l"><span>-100</span><b class="pill {cls}">{e(label)} {score:+d}</b><span>+100</span></div></div>')


def signal_bars(sig):
    W, rh, L, R = 560, 30, 120, 60
    rows = list(market_intel.SIGNAL_WEIGHTS.items())
    H = len(rows) * rh + 4
    mid = L + (W - L - R) / 2
    half = (W - L - R) / 2 - 4
    mx = max(w for _, w in rows) * 100
    out = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="Signal score by part">',
           f'<line class="zero" x1="{mid}" x2="{mid}" y1="0" y2="{H}"/>']
    for i, (k, w) in enumerate(rows):
        v = sig["components"].get(k, 0) * w * 100
        yy = 2 + i * rh
        bw = max(1.5, abs(v) / mx * half)
        x = mid if v >= 0 else mid - bw
        cls = "up" if v > 0.5 else "down" if v < -0.5 else "flat"
        tip = f"<b>{e(COMP_LABEL[k])}</b> (weight {w * 100:.0f}%)<br>{e(sig['why'].get(k, ''))}<br>Adds {v:+.0f} points"
        out.append(f'<g data-tip="{e(tip)}"><rect class="hit" x="0" y="{yy}" width="{W}" height="{rh}"/>'
                   f'<text class="lbl" x="{L - 10}" y="{yy + rh / 2 + 4}" text-anchor="end">{e(COMP_LABEL[k])}</text>'
                   f'<rect class="bar {cls}" x="{x:.1f}" y="{yy + 7}" width="{bw:.1f}" height="{rh - 14}" rx="4"/>'
                   f'<text class="val" x="{W - 4}" y="{yy + rh / 2 + 4}" text-anchor="end">{v:+.0f}</text></g>')
    out.append("</svg>")
    return "".join(out)


def tone_pill(s):
    lab = market_intel.sentiment_label(s)
    cls = {"positive": "up", "negative": "down"}.get(lab, "flat")
    return f'<span class="pill {cls}">{e(lab)}</span>'


def mood_gauge(mood):
    if not mood:
        return empty("No breadth or market headlines this run, so there is no mood reading.")
    idx = mood["index"]
    import math
    a = math.pi * (1 - idx / 100)
    cx, cy, r = 110, 104, 84
    x, y = cx + r * math.cos(a), cy - r * math.sin(a)
    tone_txt = (f"{mood['news_count']} market headlines read {market_intel.sentiment_label(mood['news_tone'])}"
                if mood.get("news_tone") is not None else "no market headlines to read")
    return (f'<div class="gauge"><svg viewBox="0 0 220 120" role="img" aria-label="Market mood {idx} of 100">'
            f'<defs><linearGradient id="gmood" x1="0" x2="1"><stop offset="0" stop-color="var(--down)"/>'
            f'<stop offset=".5" stop-color="var(--amber)"/><stop offset="1" stop-color="var(--up)"/></linearGradient></defs>'
            f'<path d="M26,104 A84,84 0 0 1 194,104" fill="none" stroke="url(#gmood)" stroke-width="14" stroke-linecap="round" opacity=".85"/>'
            f'<line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" class="needle"/><circle cx="{cx}" cy="{cy}" r="6" class="needle-hub"/>'
            f'</svg><div class="gauge-v"><b class="mono">{idx}</b><span>/100 · {e(mood["label"])}</span></div>'
            f'<p class="note">{mood["adv"]} counters rose, {mood["dec"]} fell and {mood["flat"]} were flat in the last '
            f'session; {e(tone_txt)}. Breadth counts 60%, headline tone 40%.</p></div>')


def corr_grid(corr):
    syms, m = corr.get("syms") or [], corr.get("matrix") or []
    if len(syms) < 2:
        return ""
    head = "".join(f'<th>{e(s)}</th>' for s in syms)
    rows = ""
    for i, s in enumerate(syms):
        cells = ""
        for j in range(len(syms)):
            v = m[i][j] if i < len(m) and j < len(m[i]) else None
            if v is None:
                cells += '<td class="cc">–</td>'
                continue
            col = "var(--up)" if v >= 0 else "var(--down)"
            cells += (f'<td class="cc" style="background:color-mix(in srgb,{col} {abs(v) * 55:.0f}%,transparent)" '
                      f'title="{e(s)} vs {e(syms[j])}: {v:+.2f}">{v:+.2f}</td>')
        rows += f'<tr><th>{e(s)}</th>{cells}</tr>'
    return (f'<div class="card"><h3>{icon("grid-3x3")}How the counters move together</h3>'
            f'<div class="corr"><table><thead><tr><th></th>{head}</tr></thead><tbody>{rows}</tbody></table></div>'
            f'<p class="note">Correlation of daily changes: +1 means they tend to move together, 0 means no link. '
            f'Holding counters that move together adds less diversification.</p></div>')


def _range_cell(fc, span):
    """One shared scale (span = widest move in the table) so ranges compare across counters."""
    if not fc:
        return '<td class="muted">not enough history</td>'
    lo, hi, mid = fc["low_pct"], fc["high_pct"], fc["exp_pct"]
    left, right, m = (lo / span + 1) * 50, (hi / span + 1) * 50, (mid / span + 1) * 50
    return (f'<td><div class="rng" title="80% range {lo:+.1f}% to {hi:+.1f}%"><i style="left:{left:.0f}%;'
            f'width:{right - left:.0f}%"></i><b style="left:{m:.0f}%"></b><s></s></div>'
            f'<div class="rng-l mono"><span>{lo:+.1f}%</span><span class="{tone(mid)}-t">{mid:+.1f}%</span><span>{hi:+.1f}%</span></div></td>')


def summary_table(counters):
    span = max([max(abs(c["fc"]["low_pct"]), abs(c["fc"]["high_pct"])) for c in counters if c.get("fc")] + [1]) * 1.05
    rows = ""
    for c in counters:
        ind, sig, fc = c.get("ind") or {}, c.get("signal"), c.get("fc")
        if c.get("price") is None:
            rows += (f'<tr><td><span class="tick">{e(c["sym"])}</span></td>'
                     f'<td colspan="6" class="muted">No price this run</td></tr>')
            continue
        st = "" if c.get("fresh", True) else badge("stale")
        r = ind.get("rsi14")
        odds = f'{fc["p_up"]:.0f}%' if fc and fc.get("p_up") is not None else "n/a"
        sg = (f'<span class="pill {"up" if sig["score"] >= 25 else "down" if sig["score"] <= -25 else "flat"}">'
              f'{e(sig["label"])} {sig["score"]:+d}</span>' if sig else '<span class="muted">n/a</span>')
        rows += (f'<tr><td><a class="tick" href="#desk-{e(c["sym"].lower())}">{e(c["sym"])}</a> '
                 f'<span class="muted">{e(trunc(c["name"], 22))}</span></td>'
                 f'<td class="num mono">{c["price"]:,.2f} {st}</td>'
                 f'<td class="num"><span class="chg {tone(ind.get("chg_1d"))}">{fmt_pct(ind.get("chg_1d"))}</span></td>'
                 f'<td class="num"><span class="chg {tone(ind.get("chg_20d"))}">{fmt_pct(ind.get("chg_20d"))}</span></td>'
                 f'<td class="num mono">{f"{r:.0f}" if r is not None else "n/a"}</td>'
                 f'<td>{sg}</td>{_range_cell(fc, span)}'
                 f'<td class="num mono">{odds}</td></tr>')
    return (f'<div class="tbl-wrap"><table class="desk-t"><thead><tr><th>Counter</th><th class="num">Last (KES)</th>'
            f'<th class="num">1D</th><th class="num">20D</th><th class="num">RSI</th><th>Signal</th>'
            f'<th>5-day estimate · 80% range</th><th class="num">Odds up</th></tr></thead><tbody>{rows}</tbody></table></div>')


def _accuracy(fc):
    bt = (fc or {}).get("backtest")
    if not bt:
        return '<p class="note">Accuracy check needs more stored history.</p>'
    better = bt["mape"] < bt["mape_naive"]
    hit = f" · direction right {bt['hit_rate']:.0f}% of {bt['direction_tests']} moves" if bt.get("hit_rate") is not None else ""
    cov = f" · actual close inside the range {bt['coverage']:.0f}% of the time" if bt.get("coverage") is not None else ""
    verdict = ("slightly better than assuming no change" if better
               else "no better than assuming the price stays the same")
    return (f'<p class="acc">{icon("target")}<span><b>Track record ({bt["tests"]} past tests):</b> typical miss '
            f'{bt["mape"]:.1f}% vs {bt["mape_naive"]:.1f}% for "no change", so {verdict}{hit}{cov}.</span></p>')


def counter_card(c, notes, now):
    ind, sig, fc = c.get("ind") or {}, c.get("signal"), c.get("fc")
    sym = c["sym"]
    kp = [("Last close", f'KES {c["price"]:,.2f}' if c.get("price") is not None else "n/a"),
          ("20-day avg", f'{ind["sma20"]:,.2f}' if ind.get("sma20") else "n/a"),
          ("RSI (14)", f'{ind["rsi14"]:.0f}' if ind.get("rsi14") is not None else "n/a"),
          ("Volatility / yr", f'{ind["vol_ann"]:.0f}%' if ind.get("vol_ann") is not None else "n/a"),
          ("52-week position", f'{ind["range_pos"]:.0f}%' if ind.get("range_pos") is not None else "n/a"),
          ("P/E · Div yield", " · ".join(x for x in (f'{ind["pe"]:.1f}' if ind.get("pe") else "",
                                                       f'{ind["div_yield"]:.1f}%' if ind.get("div_yield") else "") if x) or "n/a")]
    kpis = "".join(f'<div class="kpi"><span>{e(k)}</span><b>{e(v)}</b></div>' for k, v in kp)
    sig_html = (f'{score_meter(sig["score"], sig["label"])}{signal_bars(sig)}' if sig
                else empty("Signals need at least 15 trading days of stored closes."))
    watch = "".join(f"<li>{e(w)}</li>" for w in (sig or {}).get("watch") or [])
    note = (notes or {}).get(sym)
    note_html = (f'<div class="desk-note">{badge("ai")}<p>{e(note)}</p></div>' if note else "")
    news = ""
    for it in c.get("news") or []:
        news += (f'<li>{tone_pill(it.get("sentiment"))}<a href="{e(it.get("url") or "#")}" target="_blank" rel="noopener">'
                 f'{e(trunc(it["title"], 110))}</a><span class="muted"> · {e(it.get("source") or "")}</span></li>')
    corp = ""
    if c.get("corp"):
        ev = c["corp"][0]
        dps = f', dividend per share {e(ev["dps"])}' if ev.get("dps") else ""
        corp = f'<p class="note">{icon("calendar-range")}Book closure in {e(ev.get("days"))} days{dps}.</p>'
    return (f'<article class="card desk-card" id="desk-{e(sym.lower())}">'
            f'<div class="desk-card-h"><div><span class="tick">{e(sym)}</span> <b>{e(c["name"])}</b></div>'
            f'{"" if c.get("fresh", True) else badge("stale")}</div>'
            f'<div class="kpis six">{kpis}</div>'
            f'<div class="dk-grid"><div><div class="chart-t">Last 60 trading days and the next 5 (estimate)</div>{price_fan(c)}'
            f'{_accuracy(fc)}</div>'
            f'<div><div class="chart-t">Signal score and what drives it</div>{sig_html}'
            f'{f"<div class=chart-t>Price levels to watch</div><ul class=watch>{watch}</ul>" if watch else ""}</div></div>'
            f'{note_html}'
            f'<div class="chart-t">Headlines matched to {e(sym)}</div>'
            f'{f"<ul class=desk-news>{news}</ul>" if news else empty("No headlines mentioned this counter in the collected feeds.")}'
            f'{corp}</article>')


def market_study(items, now):
    if not items:
        return empty("No Kenyan market headlines were collected this run.")
    scored = [it for it in items if it.get("sentiment") is not None]
    pos = sum(1 for it in scored if it["sentiment"] >= 0.15)
    neg = sum(1 for it in scored if it["sentiment"] <= -0.15)
    neu = len(scored) - pos - neg
    bar = (f'<div class="breadth"><i class="up" style="flex:{pos}" title="{pos} positive"></i>'
           f'<i class="flat" style="flex:{neu}" title="{neu} neutral"></i><i class="down" style="flex:{neg}" title="{neg} negative"></i></div>'
           f'<div class="breadth-l"><span><b class="up-t">{pos}</b> positive</span><span><b>{neu}</b> neutral</span>'
           f'<span><b class="down-t">{neg}</b> negative</span></div>') if scored else ""
    lis = ""
    for it in items[:10]:
        tk = "".join(f'<span class="tick sm">{e(t)}</span>' for t in it.get("tickers") or [])
        lis += (f'<li>{tone_pill(it.get("sentiment"))}<div><a href="{e(it.get("url") or "#")}" target="_blank" rel="noopener">'
                f'{e(trunc(it["title"], 130))}</a><span class="muted"> · {e(it.get("source") or "")}</span> {tk}</div></li>')
    return f'{bar}<ul class="desk-news study">{lis}</ul>'


def s_desk(ctx, P):
    desk = ctx.get("desk") or {}
    counters = desk.get("counters") or []
    now = ctx["now"]
    warn = (f'<div class="callout">{icon("triangle-alert")}<p><b>Estimates, not advice.</b> Signals and 5-day ranges '
            'come from past closes and this week\'s headlines using simple, published rules. They know nothing about '
            'orders, results dates or news not yet printed, and the track record below shows how little they beat '
            '"no change". Use them to decide what to look into, and check the company\'s own announcements before '
            'you buy or sell.</p></div>')
    if not counters:
        return section(2, "desk", "chart-line", "Investor Desk · NSE watchlist", "",
                       warn + empty("No watchlist prices were available, so there is nothing to analyse in this run."),
                       "var(--emerald)")
    mood = desk.get("mood")
    top = (f'<div class="two"><div class="card"><h3>{icon("gauge")}Market mood</h3>{mood_gauge(mood)}</div>'
           f'<div class="card"><h3>{icon("newspaper")}Market news study</h3>{market_study(desk.get("market_news") or [], now)}</div></div>')
    cards = "".join(counter_card(c, desk.get("notes"), now) for c in counters if c.get("price") is not None)
    src = desk.get("tech_source")
    body = (warn + top + f'<h3 class="sub-h">{icon("table")}Watchlist at a glance</h3>' + summary_table(counters)
            + '<p class="note">5-day estimate: the average of three simple methods (no change, half the recent trend, '
              'a pull back toward the 20-day average). The 80% range comes from each counter\'s own recent swings. '
              '"Odds up" is the share of that range above the last close.</p>'
            + f'<h3 class="sub-h">{icon("chart-candlestick")}Counter by counter</h3>' + cards
            + corr_grid(desk.get("corr") or {})
            + provenance("Closes from data/nse_history.csv · indicators, estimates and signals from market_intel.py"
                         + (f" · P/E, dividend yield and 52-week range from {e(src)}"
                            f"{' (cached)' if desk.get('tech_stale') else ''}" if src else "")
                         + " · headline tone by the AI model when available, otherwise a finance word list"))
    return section(2, "desk", "chart-line", "Investor Desk · NSE watchlist",
                   "Signals, 5-day estimate ranges, news tone and a track record for each counter you follow.",
                   body, "var(--emerald)")


CSS = r"""
.callout{display:flex;gap:10px;align-items:flex-start;padding:14px 16px;border-radius:12px;margin-bottom:18px;
background:color-mix(in srgb,var(--amber) 12%,var(--surface));border:1px solid color-mix(in srgb,var(--amber) 40%,transparent)}
.callout .ic{color:#B45309;margin-top:3px}.callout p{margin:0;font-size:14px;color:var(--ink-2)}
.pill{display:inline-block;font:700 11.5px var(--font);padding:3px 9px;border-radius:999px;white-space:nowrap;background:var(--surface-2);color:var(--muted)}
.pill.up{background:color-mix(in srgb,var(--up) 15%,transparent);color:var(--up-ink)}
.pill.down{background:color-mix(in srgb,var(--down) 15%,transparent);color:var(--down-ink)}
.gauge{text-align:center}.gauge svg{width:220px;max-width:100%}.gauge-v b{font-size:34px;font-weight:800}.gauge-v span{color:var(--muted);font-size:13px;margin-left:4px}
.gauge .needle{stroke:var(--ink);stroke-width:3;stroke-linecap:round}.gauge .needle-hub{fill:var(--ink)}.gauge .note{text-align:left}
.desk-t td{vertical-align:middle}
.rng{position:relative;height:10px;min-width:140px;border-radius:99px;background:var(--surface-2)}
.rng i{position:absolute;top:0;bottom:0;border-radius:99px;background:color-mix(in srgb,var(--blue) 30%,transparent)}
.rng b{position:absolute;top:-3px;width:3px;height:16px;margin-left:-1px;border-radius:2px;background:var(--blue)}
.rng s{position:absolute;left:50%;top:-2px;bottom:-2px;width:1px;background:var(--muted);opacity:.6}
.rng-l{display:flex;justify-content:space-between;font-size:11px;color:var(--muted);margin-top:3px}
.desk-card{margin-top:16px}.desk-card-h{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;font-size:16px}
.kpis.six{grid-template-columns:repeat(6,1fr)}
.dk-grid{display:grid;grid-template-columns:1.45fr 1fr;gap:22px;margin:16px 0 8px}
.chart .fanband{fill:color-mix(in srgb,var(--blue) 18%,transparent);stroke:color-mix(in srgb,var(--blue) 45%,transparent);stroke-width:1}
.chart .fanmid{fill:none;stroke:var(--blue);stroke-width:2;stroke-dasharray:4 3}
.chart .today{stroke:var(--muted);stroke-dasharray:2 3}.chart .lastdot.up{fill:var(--up)}.chart .lastdot.down{fill:var(--down)}
.fan-key{display:flex;flex-wrap:wrap;gap:14px;font-size:12px;color:var(--muted);margin-top:4px}
.fan-key span{display:inline-flex;align-items:center;gap:6px}.fan-key i{display:inline-block;width:18px;height:3px;border-radius:2px}
.fan-key .k-line{background:var(--up)}.fan-key .k-avg{background:var(--amber)}.fan-key .k-fan{height:10px;background:color-mix(in srgb,var(--blue) 25%,transparent);border:1px solid var(--blue)}
.meter{margin:4px 0 10px}.meter-bar{position:relative;height:10px;border-radius:99px;background:linear-gradient(90deg,var(--down),var(--surface-2) 50%,var(--up))}
.meter-bar span{position:absolute;top:-4px;width:4px;height:18px;margin-left:-2px;border-radius:2px;background:var(--ink)}
.meter-l{display:flex;justify-content:space-between;align-items:center;font:11px var(--mono);color:var(--muted);margin-top:6px}
.watch{margin:4px 0 0;padding-left:18px;font-size:13.5px;color:var(--ink-2)}.watch li{margin-bottom:4px}
.acc{display:flex;gap:8px;align-items:flex-start;font-size:13px;color:var(--ink-2);background:var(--surface-2);border-radius:10px;padding:10px 12px;margin:10px 0 0}
.acc .ic{margin-top:2px;color:var(--blue)}
.desk-note{display:flex;gap:10px;align-items:flex-start;background:color-mix(in srgb,var(--purple) 8%,var(--surface));border-radius:10px;padding:10px 12px;margin:6px 0 12px}
.desk-note p{margin:0;font-size:14px}
.desk-news{list-style:none;margin:6px 0 0;padding:0}.desk-news li{display:flex;gap:10px;align-items:flex-start;padding:7px 0;border-top:1px solid var(--border);font-size:13.5px}
.desk-news li:first-child{border-top:0}.desk-news a{text-decoration:none;font-weight:600}.desk-news a:hover{text-decoration:underline}
.desk-news .pill{flex:none;min-width:70px;text-align:center}.tick.sm{font-size:11px;padding:1px 5px;margin-left:4px}
a.tick{text-decoration:none}a.tick:hover{background:var(--blue);color:#fff}
.corr{overflow-x:auto}.corr table{width:auto;font:12px var(--mono)}.corr th{padding:6px 8px;color:var(--muted)}
.corr td.cc{padding:8px 10px;text-align:center;border-radius:6px;min-width:56px}
@media (max-width:900px){.dk-grid{grid-template-columns:minmax(0,1fr)}.kpis.six{grid-template-columns:repeat(3,1fr)}}
@media (max-width:560px){.kpis.six{grid-template-columns:1fr 1fr}}
"""
