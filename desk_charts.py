"""Matplotlib figures for the Investor Desk pages. Each function returns a Figure (or None)
and never touches the network or disk; agent.fig_to_image turns it into a PDF image."""
from __future__ import annotations

import math
from datetime import date, timedelta

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Wedge, FancyBboxPatch, Circle

INK = "#0F1B33"
MUTED = "#64748B"
GRID = "#E3E8EF"
UP = "#12A150"
DOWN = "#E04848"
FLAT = "#94A3B8"
BLUE = "#2F6FED"
TEAL = "#0EA5A0"
AMBER = "#E8930C"
VIOLET = "#7C4DFF"
SIGNAL_COLORS = {"Positive": UP, "Neutral": "#64748B", "Negative": DOWN}


def _title(ax, text):
    ax.set_title(text, loc="left", fontfamily="DejaVu Serif", fontweight="bold", color=INK,
                 fontsize=10, pad=6)


def _next_trading_days(last, n):
    d = date.fromisoformat(last)
    out = []
    while len(out) < n:
        d += timedelta(days=1)
        if d.weekday() < 5:
            out.append(d)
    return out


def overview(mood, counters):
    """Left: market mood gauge. Right: signal score per counter (diverging bars)."""
    scored = [c for c in counters if c.get("signal")]
    if not mood and not scored:
        return None
    fig = plt.figure(figsize=(8.4, 2.7))
    gs = fig.add_gridspec(1, 2, width_ratios=[1, 1.9], wspace=0.18)

    ax = fig.add_subplot(gs[0])
    ax.set_aspect("equal")
    ax.axis("off")
    bands = [(0, 40, DOWN), (40, 60, AMBER), (60, 100, UP)]
    for lo, hi, col in bands:
        ax.add_patch(Wedge((0, 0), 1.0, 180 - hi * 1.8, 180 - lo * 1.8, width=0.28, color=col, alpha=0.22))
    if mood:
        v = mood["index"]
        ax.add_patch(Wedge((0, 0), 1.0, 180 - v * 1.8, 180, width=0.28,
                           color=UP if v >= 60 else DOWN if v <= 40 else AMBER, alpha=0.95))
        ang = math.radians(180 - v * 1.8)
        ax.plot([0, 0.68 * math.cos(ang)], [0, 0.68 * math.sin(ang)], color=INK, lw=2.2,
                solid_capstyle="round")
        ax.add_patch(Circle((0, 0), 0.06, color=INK))
        ax.text(0, -0.24, f"{v}", ha="center", va="center", fontsize=18, fontweight="bold",
                color=INK, fontfamily="DejaVu Serif")
        ax.text(0, -0.46, mood["label"].upper(), ha="center", fontsize=8, color=MUTED, fontweight="bold")
        ax.text(0, -0.64, f"{mood['adv']} up · {mood['dec']} down · {mood['flat']} flat", ha="center",
                fontsize=7, color=MUTED)
    else:
        ax.text(0, -0.3, "mood n/a", ha="center", color=MUTED, fontsize=9)
    ax.text(-1.0, -0.1, "0", fontsize=6.5, color=MUTED, ha="center")
    ax.text(1.0, -0.1, "100", fontsize=6.5, color=MUTED, ha="center")
    ax.set_xlim(-1.15, 1.15)
    ax.set_ylim(-0.75, 1.08)
    ax.set_title("NSE market mood", loc="left", fontfamily="DejaVu Serif", fontweight="bold",
                 color=INK, fontsize=10)

    ax = fig.add_subplot(gs[1])
    if scored:
        scored = sorted(scored, key=lambda c: c["signal"]["score"])
        ys = range(len(scored))
        vals = [c["signal"]["score"] for c in scored]
        cols = [SIGNAL_COLORS[c["signal"]["label"]] for c in scored]
        ax.axvspan(-25, 25, color="#F1F5F9", zorder=0)
        ax.barh(ys, vals, color=cols, height=0.58, zorder=2)
        ax.set_yticks(list(ys))
        ax.set_yticklabels([c["sym"] for c in scored], fontsize=8, fontweight="bold", color=INK)
        for y, v in zip(ys, vals):
            ax.annotate(f"{v:+d}", (v, y), xytext=(4 if v >= 0 else -4, 0), textcoords="offset points",
                        ha="left" if v >= 0 else "right", va="center", fontsize=7.5, color=INK,
                        fontweight="bold")
        ax.axvline(0, color=MUTED, lw=0.8)
        ax.set_xlim(-100, 100)
        ax.set_xticks([-100, -50, -25, 0, 25, 50, 100])
        ax.grid(axis="y", visible=False)
        ax.text(-62, len(scored) - 0.35, "negative", fontsize=6.5, color=DOWN, ha="center")
        ax.text(0, len(scored) - 0.35, "neutral", fontsize=6.5, color=MUTED, ha="center")
        ax.text(62, len(scored) - 0.35, "positive", fontsize=6.5, color=UP, ha="center")
        ax.set_ylim(-0.6, len(scored) - 0.1)
    else:
        ax.axis("off")
        ax.text(0.5, 0.5, "Not enough price history for signals yet", ha="center", color=MUTED,
                transform=ax.transAxes)
    _title(ax, "Signal score by counter (-100 to +100)")
    return fig


def counter_chart(c):
    """Price with 10/20-day averages, a 20-day 2-sigma band, the 5-day estimate fan, and RSI."""
    s = c.get("series") or []
    if len(s) < 5:
        return None
    dates = [date.fromisoformat(d) for d, _ in s]
    px = [p for _, p in s]
    n = len(px)

    def roll(k):
        return [sum(px[i - k + 1:i + 1]) / k if i >= k - 1 else None for i in range(n)]

    m10, m20 = roll(10), roll(20)
    sd20 = []
    for i in range(n):
        if i >= 19:
            w = px[i - 19:i + 1]
            mu = sum(w) / 20
            sd20.append(math.sqrt(sum((x - mu) ** 2 for x in w) / 20))
        else:
            sd20.append(None)

    fig = plt.figure(figsize=(8.4, 2.1))
    gs = fig.add_gridspec(2, 1, height_ratios=[3.4, 1], hspace=0.08)
    ax = fig.add_subplot(gs[0])
    idx = [i for i in range(n) if m20[i] is not None]
    if idx:
        ax.fill_between([dates[i] for i in idx], [m20[i] - 2 * sd20[i] for i in idx],
                        [m20[i] + 2 * sd20[i] for i in idx], color=BLUE, alpha=0.05, lw=0,
                        label="20-day ±2σ band")
    ax.plot(dates, px, color=INK, lw=1.7, label="Close", zorder=3)
    ax.plot(dates, m10, color=TEAL, lw=1.0, ls="-", alpha=0.9, label="10-day avg")
    ax.plot(dates, m20, color=AMBER, lw=1.1, ls="-", alpha=0.95, label="20-day avg")
    ax.scatter([dates[-1]], [px[-1]], color=INK, s=16, zorder=4)

    fc = c.get("fc")
    if fc:
        fd = _next_trading_days(s[-1][0], len(fc["path"]))
        xs = [dates[-1]] + fd
        ax.fill_between(xs, [px[-1]] + fc["lo_path"], [px[-1]] + fc["hi_path"], color=VIOLET, alpha=0.16,
                        lw=0, label="5-day 80% range")
        ax.plot(xs, [px[-1]] + fc["path"], color=VIOLET, lw=1.4, ls="--", label="5-day estimate")
        ax.axvline(dates[-1], color=MUTED, lw=0.6, ls=":")
        ax.annotate(f"{fc['high']:,.2f}", (fd[-1], fc["high"]), xytext=(3, 0), textcoords="offset points",
                    fontsize=6.5, color=VIOLET, va="center")
        ax.annotate(f"{fc['low']:,.2f}", (fd[-1], fc["low"]), xytext=(3, 0), textcoords="offset points",
                    fontsize=6.5, color=VIOLET, va="center")
    ax.annotate(f"KES {px[-1]:,.2f}", (dates[-1], px[-1]), xytext=(-6, 8), textcoords="offset points",
                fontsize=7.5, color=INK, fontweight="bold", ha="right")
    ax.tick_params(labelbottom=False)
    ax.legend(loc="upper left", ncol=6, frameon=False, fontsize=6.3, handlelength=1.4,
              bbox_to_anchor=(0, 1.13), columnspacing=1.0)
    ax.margins(x=0.01)

    ax2 = fig.add_subplot(gs[1], sharex=ax)
    rsi_vals = _rsi_series(px)
    ax2.axhspan(70, 100, color=DOWN, alpha=0.08, lw=0)
    ax2.axhspan(0, 30, color=UP, alpha=0.08, lw=0)
    ax2.plot(dates, rsi_vals, color=BLUE, lw=1.1)
    ax2.axhline(70, color=DOWN, lw=0.5, ls="--")
    ax2.axhline(30, color=UP, lw=0.5, ls="--")
    ax2.set_ylim(0, 100)
    ax2.set_yticks([30, 70])
    ax2.set_ylabel("RSI", fontsize=7)
    import matplotlib.dates as mdates
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax2.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=8))
    return fig


def _rsi_series(px, n=14):
    out = [None] * len(px)
    if len(px) < n + 1:
        return out
    gains = [max(b - a, 0) for a, b in zip(px, px[1:])]
    losses = [max(a - b, 0) for a, b in zip(px, px[1:])]
    ag, al = sum(gains[:n]) / n, sum(losses[:n]) / n
    for i in range(n, len(gains) + 1):
        if i > n:
            ag = (ag * (n - 1) + gains[i - 1]) / n
            al = (al * (n - 1) + losses[i - 1]) / n
        out[i] = 100 - 100 / (1 + ag / al) if al else (100 if ag else 50)
    return out


def components_bar(sig, weights):
    """Tiny horizontal bars showing each signal component's weighted contribution."""
    if not sig:
        return None
    keys = list(weights)
    vals = [sig["components"][k] * weights[k] * 100 for k in keys]
    fig, ax = plt.subplots(figsize=(3.3, 1.05))
    ys = range(len(keys))
    ax.barh(ys, vals, color=[UP if v > 0 else DOWN if v < 0 else FLAT for v in vals], height=0.55)
    ax.set_yticks(list(ys))
    ax.set_yticklabels([{"rsi": "RSI"}.get(k, k.capitalize()) for k in keys], fontsize=6.8, color=INK)
    ax.invert_yaxis()
    lim = max(30, max(abs(v) for v in vals) * 1.15)
    ax.set_xlim(-lim, lim)
    ax.axvline(0, color=MUTED, lw=0.6)
    ax.tick_params(axis="x", labelsize=6)
    ax.grid(axis="y", visible=False)
    for y, v in zip(ys, vals):
        ax.annotate(f"{v:+.0f}", (v, y), xytext=(3 if v >= 0 else -3, 0), textcoords="offset points",
                    ha="left" if v >= 0 else "right", va="center", fontsize=6, color=INK)
    ax.set_title("What drives the score (points)", loc="left", fontsize=7.5, color=INK, fontweight="bold")
    fig.tight_layout(pad=0.3)
    return fig


def risk_and_correlation(counters, corr):
    """Left: risk (annualised volatility) vs 20-day return. Right: return correlation heatmap."""
    pts = [c for c in counters if c["ind"].get("vol_ann") is not None and c["ind"].get("chg_20d") is not None]
    has_corr = corr and corr.get("matrix")
    if not pts and not has_corr:
        return None
    fig = plt.figure(figsize=(8.4, 3.0))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.25, 1], wspace=0.32)
    ax = fig.add_subplot(gs[0])
    if pts:
        for c in pts:
            lab = c["signal"]["label"] if c.get("signal") else "Neutral"
            x, y = c["ind"]["vol_ann"], c["ind"]["chg_20d"]
            ax.scatter(x, y, s=80, color=SIGNAL_COLORS[lab], alpha=0.85, edgecolor="white", lw=1, zorder=3)
            ax.annotate(c["sym"], (x, y), xytext=(5, 4), textcoords="offset points", fontsize=7.5,
                        color=INK, fontweight="bold")
        ax.axhline(0, color=MUTED, lw=0.7)
        ax.set_xlabel("Risk: annualised volatility (%)")
        ax.set_ylabel("20-day return (%)")
        ax.margins(0.18)
    _title(ax, "Risk vs recent return")
    ax = fig.add_subplot(gs[1])
    if has_corr:
        syms, m = corr["syms"], corr["matrix"]
        grid = [[(v if v is not None else 0) for v in row] for row in m]
        im = ax.imshow(grid, cmap="RdBu_r", vmin=-1, vmax=1)
        ax.set_xticks(range(len(syms)))
        ax.set_yticks(range(len(syms)))
        ax.set_xticklabels(syms, fontsize=6.8, rotation=45, ha="right")
        ax.set_yticklabels(syms, fontsize=6.8)
        ax.grid(False)
        for i in range(len(syms)):
            for j in range(len(syms)):
                v = m[i][j]
                if v is not None:
                    ax.text(j, i, f"{v:.1f}", ha="center", va="center", fontsize=6,
                            color="white" if abs(v) > 0.6 else INK)
        cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        cb.ax.tick_params(labelsize=6)
        cb.outline.set_visible(False)
    else:
        ax.axis("off")
        ax.text(0.5, 0.5, "Not enough shared history", ha="center", color=MUTED, transform=ax.transAxes)
    _title(ax, "Do they move together?")
    return fig


def news_tone(items):
    """Bar of positive / neutral / negative market headlines."""
    vals = [it.get("sentiment") for it in items if it.get("sentiment") is not None]
    if not vals:
        return None
    pos = sum(1 for v in vals if v >= 0.15)
    neg = sum(1 for v in vals if v <= -0.15)
    neu = len(vals) - pos - neg
    fig, ax = plt.subplots(figsize=(8.4, 0.75))
    left = 0
    for n, col, lab in ((pos, UP, "positive"), (neu, FLAT, "neutral"), (neg, DOWN, "negative")):
        if n:
            ax.barh(0, n, left=left, color=col, height=0.6)
            ax.text(left + n / 2, 0, f"{n} {lab}", ha="center", va="center", color="white", fontsize=7.5,
                    fontweight="bold")
            left += n
    ax.set_xlim(0, max(left, 1))
    ax.axis("off")
    ax.set_title("Tone of this week's Kenyan market headlines", loc="left", fontsize=8.5, color=INK,
                 fontweight="bold", fontfamily="DejaVu Serif")
    fig.tight_layout(pad=0.2)
    return fig


def portfolio_chart(pf):
    rows = (pf or {}).get("rows") or []
    if not rows:
        return None
    fig = plt.figure(figsize=(8.4, 2.6))
    gs = fig.add_gridspec(1, 2, width_ratios=[1, 1.5], wspace=0.3)
    ax = fig.add_subplot(gs[0])
    palette = [BLUE, TEAL, VIOLET, AMBER, "#DB2777", "#0891B2", "#65A30D", "#9333EA"]
    ax.pie([r["value"] for r in rows], labels=[r["sym"] for r in rows], colors=palette[:len(rows)],
           wedgeprops={"width": 0.38, "edgecolor": "white"}, textprops={"fontsize": 7, "color": INK},
           startangle=90, counterclock=False)
    ax.text(0, 0, f"KES\n{pf['value']:,.0f}", ha="center", va="center", fontsize=8, fontweight="bold",
            color=INK)
    _title(ax, "Allocation")
    ax = fig.add_subplot(gs[1])
    ys = range(len(rows))
    vals = [r["pl"] for r in rows]
    ax.barh(ys, vals, color=[UP if v >= 0 else DOWN for v in vals], height=0.55)
    ax.set_yticks(list(ys))
    ax.set_yticklabels([r["sym"] for r in rows], fontsize=7.5)
    ax.invert_yaxis()
    ax.axvline(0, color=MUTED, lw=0.7)
    for y, r in zip(ys, rows):
        ax.annotate(f"KES {r['pl']:+,.0f} ({r['pl_pct']:+.1f}%)", (r["pl"], y),
                    xytext=(4 if r["pl"] >= 0 else -4, 0), textcoords="offset points",
                    ha="left" if r["pl"] >= 0 else "right", va="center", fontsize=6.8, color=INK)
    ax.margins(x=0.35)
    ax.grid(axis="y", visible=False)
    _title(ax, "Unrealised profit / loss")
    return fig
