"""Investor-desk analytics for the NSE watchlist.

Pure functions only: no network, no file I/O, no plotting. agent.py collects the data,
this module turns it into indicators, short-horizon estimates, news sentiment and a
rule-based signal, and the PDF renders the result.

Everything here is an estimate built from past prices and headlines. Nothing in this
module is investment advice, and the PDF says so wherever its output is shown.
"""
from __future__ import annotations

import math
import re
from datetime import date, datetime
from statistics import NormalDist, mean, pstdev

# Fixed-date Kenyan public holidays (NSE closed). Moveable feasts (Easter, Eid) are not
# listed; a flat close on those days only adds one zero-return day.
KE_FIXED_HOLIDAYS = {(1, 1), (5, 1), (6, 1), (10, 10), (10, 20), (12, 12), (12, 25), (12, 26)}

HORIZON = 5            # trading days ahead for the estimate
BAND_Z = 1.2816        # 80% central band under a normal approximation
MIN_POINTS = 15        # fewer trading days than this -> no indicators/estimate


# ------------------------------------------------------------------ cleaning
def is_trading_day(d) -> bool:
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    elif isinstance(d, datetime):
        d = d.date()
    return d.weekday() < 5 and (d.month, d.day) not in KE_FIXED_HOLIDAYS


def last_trading_day(d):
    """The trading day a stored row belongs to (itself, or the trading day before it)."""
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    elif isinstance(d, datetime):
        d = d.date()
    while not is_trading_day(d):
        d = date.fromordinal(d.toordinal() - 1)
    return d


def trading_series(series):
    """[(date_str, price)] -> one close per trading day, oldest first.

    The collector stores one row per run date, so a Saturday or Christmas row carries the
    latest known close (Friday's, or Christmas Eve's). Such rows are folded into the trading
    day before them, the later value winning, instead of becoming fake zero-return days.
    """
    by_day = {}
    for d, p in sorted(series or [], key=lambda x: str(x[0])):
        try:
            p = float(p)
        except (TypeError, ValueError):
            continue
        if p > 0:
            by_day[last_trading_day(str(d)[:10]).isoformat()] = p
    return sorted(by_day.items())


def log_returns(prices):
    return [math.log(b / a) for a, b in zip(prices, prices[1:]) if a > 0 and b > 0]


# ------------------------------------------------------------------ indicators
def sma(prices, n):
    return mean(prices[-n:]) if len(prices) >= n else None


def sma_series(prices, n):
    return [mean(prices[i - n + 1:i + 1]) if i >= n - 1 else None for i in range(len(prices))]


def rsi(prices, n=14):
    """Wilder's RSI on closes. None when history is too short."""
    if len(prices) < n + 1:
        return None
    gains, losses = [], []
    for a, b in zip(prices, prices[1:]):
        ch = b - a
        gains.append(max(ch, 0.0))
        losses.append(max(-ch, 0.0))
    ag, al = mean(gains[:n]), mean(losses[:n])
    for g, l in zip(gains[n:], losses[n:]):
        ag = (ag * (n - 1) + g) / n
        al = (al * (n - 1) + l) / n
    if al == 0:
        return 100.0 if ag > 0 else 50.0
    return 100 - 100 / (1 + ag / al)


def max_drawdown(prices):
    peak, mdd = prices[0], 0.0
    for p in prices:
        peak = max(peak, p)
        mdd = min(mdd, p / peak - 1)
    return mdd * 100


def slope_pct_per_day(prices, n=20):
    """Least-squares slope of the last n closes, as % of the mean price per day."""
    ys = prices[-n:]
    if len(ys) < 5:
        return None
    xs = list(range(len(ys)))
    mx, my = mean(xs), mean(ys)
    den = sum((x - mx) ** 2 for x in xs)
    if not den or not my:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den / my * 100


def pct_change(prices, n):
    if len(prices) <= n or not prices[-n - 1]:
        return None
    return (prices[-1] / prices[-n - 1] - 1) * 100


def use_session_change(ind, session_pct):
    """Show the exchange's own last-session change as the 1-day move.

    Stored history is keyed by run date and also holds rows from holidays and weekend
    runs, so the change between its last two points can span the wrong sessions
    (e.g. COOP read -1.97% from stored closes while the exchange reported +0.81%).
    The briefing and the Markets table use the exchange figure; the desk now does too.
    The history-based figure is kept as chg_1d_hist.
    """
    if session_pct is None:
        return ind
    ind["chg_1d_hist"] = ind.get("chg_1d")
    ind["chg_1d"] = session_pct
    return ind


def indicators(series, tech=None):
    """Indicators for one counter from [(date, close)]. `tech` = optional TradingView fields."""
    s = trading_series(series)
    prices = [p for _, p in s]
    tech = tech or {}
    out = {"points": len(prices), "first_date": s[0][0] if s else None,
           "last_date": s[-1][0] if s else None, "price": prices[-1] if prices else None}
    if len(prices) < 2:
        return out
    rets = log_returns(prices)
    vol_d = pstdev(rets[-30:]) if len(rets) >= 5 else None
    out.update({
        "chg_1d": pct_change(prices, 1),
        "chg_5d": pct_change(prices, 5),
        "chg_20d": pct_change(prices, 20),
        "sma10": sma(prices, 10),
        "sma20": sma(prices, 20),
        "sma50": sma(prices, 50) or tech.get("sma50"),
        "sma200": tech.get("sma200"),
        "rsi14": rsi(prices) if len(prices) >= 15 else tech.get("rsi"),
        "vol_daily": vol_d,
        "vol_ann": vol_d * math.sqrt(252) * 100 if vol_d is not None else None,
        "max_dd": max_drawdown(prices),
        "slope20": slope_pct_per_day(prices, 20),
        "hi_window": max(prices), "lo_window": min(prices),
        "hi_52w": tech.get("high_52w"), "lo_52w": tech.get("low_52w"),
        "perf_3m": tech.get("perf_3m"), "perf_6m": tech.get("perf_6m"), "perf_1y": tech.get("perf_1y"),
        "pe": tech.get("pe"), "div_yield": tech.get("div_yield"), "tv_rating": tech.get("rating"),
        "zero_days": sum(1 for r in rets[-20:] if r == 0),
    })
    if out["sma20"]:
        out["vs_sma20"] = (prices[-1] / out["sma20"] - 1) * 100
    hi, lo = out["hi_52w"] or out["hi_window"], out["lo_52w"] or out["lo_window"]
    if hi and lo and hi > lo:
        out["range_pos"] = (prices[-1] - lo) / (hi - lo) * 100   # 0 = at low, 100 = at high
    return out


# ------------------------------------------------------------------ estimate + backtest
def _methods(prices):
    """Point estimates for the close HORIZON trading days ahead, one per method."""
    last = prices[-1]
    rets = log_returns(prices[-21:])
    drift = mean(rets) * 0.5 if rets else 0.0          # half the recent drift: trends fade
    m20 = sma(prices, 20) or mean(prices)
    return {
        "naive": last,
        "drift": last * math.exp(drift * HORIZON),
        "reversion": last + 0.3 * (m20 - last),
    }


def _ensemble(est):
    return mean([est["naive"], est["drift"], est["reversion"]])


def _sigma(prices):
    rets = log_returns(prices[-31:])
    return pstdev(rets) if len(rets) >= 5 else None


def backtest(prices, start=MIN_POINTS):
    """Walk-forward test: at each past day, estimate HORIZON days ahead using only data up to
    that day, then compare with what actually happened."""
    rows = []
    for t in range(start, len(prices) - HORIZON + 1):
        hist, actual = prices[:t], prices[t + HORIZON - 1]
        est = _methods(hist)
        ens = _ensemble(est)
        sig = _sigma(hist)
        lo = hi = None
        if sig is not None:
            w = BAND_Z * sig * math.sqrt(HORIZON)
            lo, hi = ens * math.exp(-w), ens * math.exp(w)
        rows.append({"last": hist[-1], "actual": actual, "ens": ens, "naive": est["naive"],
                     "drift": est["drift"], "reversion": est["reversion"], "lo": lo, "hi": hi})
    if not rows:
        return None

    def mape(key):
        return mean(abs(r[key] / r["actual"] - 1) * 100 for r in rows)

    moved = [r for r in rows if r["actual"] != r["last"] and r["ens"] != r["last"]]
    hit = (sum(1 for r in moved if (r["ens"] > r["last"]) == (r["actual"] > r["last"])) / len(moved) * 100
           if len(moved) >= 5 else None)
    banded = [r for r in rows if r["lo"] is not None]
    cover = (sum(1 for r in banded if r["lo"] <= r["actual"] <= r["hi"]) / len(banded) * 100
             if banded else None)
    m = {k: mape(k) for k in ("ens", "naive", "drift", "reversion")}
    skill = (1 - m["ens"] / m["naive"]) * 100 if m["naive"] else None
    return {"tests": len(rows), "mape": m["ens"], "mape_naive": m["naive"], "mape_drift": m["drift"],
            "mape_reversion": m["reversion"], "skill": skill, "hit_rate": hit, "coverage": cover,
            "direction_tests": len(moved)}


def forecast(series):
    """5-trading-day estimate with an 80% range and a walk-forward accuracy check."""
    s = trading_series(series)
    prices = [p for _, p in s]
    if len(prices) < MIN_POINTS:
        return None
    est = _methods(prices)
    ens = _ensemble(est)
    sig = _sigma(prices)
    if sig is None:
        return None
    last = prices[-1]
    path, lo_path, hi_path = [], [], []
    for k in range(1, HORIZON + 1):
        mid = last + (ens - last) * k / HORIZON
        w = BAND_Z * sig * math.sqrt(k)
        path.append(mid)
        lo_path.append(mid * math.exp(-w))
        hi_path.append(mid * math.exp(w))
    exp_ret = math.log(ens / last)
    p_up = 1 - NormalDist(exp_ret, sig * math.sqrt(HORIZON)).cdf(0) if sig > 0 else None
    bt = backtest(prices)
    return {"last": last, "median": ens, "low": lo_path[-1], "high": hi_path[-1],
            "exp_pct": (ens / last - 1) * 100, "low_pct": (lo_path[-1] / last - 1) * 100,
            "high_pct": (hi_path[-1] / last - 1) * 100, "p_up": p_up * 100 if p_up is not None else None,
            "path": path, "lo_path": lo_path, "hi_path": hi_path, "methods": est,
            "sigma_daily": sig, "backtest": bt, "horizon": HORIZON}


# ------------------------------------------------------------------ news sentiment
POS_WORDS = {
    "profit", "profits", "growth", "grows", "grew", "rise", "rises", "rose", "rising", "gain", "gains",
    "surge", "surges", "soar", "soars", "jump", "jumps", "record", "dividend", "dividends", "bonus",
    "beat", "beats", "upgrade", "upgraded", "expansion", "expands", "strong", "stronger", "rally",
    "rallies", "higher", "recovery", "recovers", "rebound", "rebounds", "buyback", "approval",
    "approved", "wins", "win", "boost", "boosts", "outperform", "outperforms", "upbeat", "optimism",
    "inflows", "milestone", "listing", "lists", "acquire", "acquires", "partnership", "launches",
}
NEG_WORDS = {
    "loss", "losses", "fall", "falls", "fell", "drop", "drops", "dropped", "decline", "declines",
    "slump", "slumps", "plunge", "plunges", "tumble", "tumbles", "warning", "downgrade", "downgraded",
    "fine", "fined", "penalty", "probe", "lawsuit", "sued", "default", "defaults", "suspend",
    "suspended", "suspension", "cut", "cuts", "lower", "weak", "weaker", "debt", "fraud", "strike",
    "delist", "delisting", "impairment", "slowdown", "outflows", "sell-off", "selloff", "crisis",
    "layoffs", "shutdown", "halts", "halted", "receivership", "insolvency", "dip", "dips", "slides",
}
# Multi-word phrases whose meaning differs from their words ("profit warning" is bad news).
PHRASES = {"profit warning": "warning warning", "loss-making": "loss", "record low": "slump slump",
           "record high": "record record", "rate cut": "boost", "rate cuts": "boost",
           "tax hike": "cut", "job cuts": "layoffs", "share split": "bonus"}
NEGATORS = {"not", "no", "never", "without", "despite"}
WORD_RE = re.compile(r"[a-z][a-z\-']+")


def lexicon_sentiment(text):
    """Score in [-1, 1] from a small finance word list; 0 when no sentiment words appear."""
    low = (text or "").lower()
    for phrase, repl in PHRASES.items():
        low = low.replace(phrase, repl)
    words = WORD_RE.findall(low)
    pos = neg = 0
    for i, w in enumerate(words):
        flip = i > 0 and words[i - 1] in NEGATORS
        if w in POS_WORDS:
            neg, pos = (neg + 1, pos) if flip else (neg, pos + 1)
        elif w in NEG_WORDS:
            pos, neg = (pos + 1, neg) if flip else (pos, neg + 1)
    if pos + neg == 0:
        return 0.0
    return (pos - neg) / (pos + neg + 1)


def match_counters(text, aliases):
    """Tickers whose aliases appear in the text (word-boundary match, case-insensitive)."""
    t = f" {(text or '').lower()} "
    hits = []
    for sym, names in aliases.items():
        for n in names:
            if re.search(rf"(?<![a-z0-9]){re.escape(n.lower())}(?![a-z0-9])", t):
                hits.append(sym)
                break
    return hits


def tag_news(items, aliases):
    """Adds 'sentiment' (-1..1), 'sentiment_src' and 'tickers' to each news item, in place.
    An LLM score already present on the item (from agent.annotate_news) wins over the lexicon."""
    for it in items:
        text = f"{it.get('title', '')}. {it.get('summary', '')}"
        it["tickers"] = match_counters(text, aliases)
        if isinstance(it.get("llm_sentiment"), (int, float)):
            it["sentiment"] = max(-1.0, min(1.0, float(it["llm_sentiment"])))
            it["sentiment_src"] = "ai"
        else:
            it["sentiment"] = lexicon_sentiment(text)
            it["sentiment_src"] = "lexicon"
    return items


def sentiment_label(x):
    if x is None:
        return "n/a"
    return "positive" if x >= 0.15 else "negative" if x <= -0.15 else "neutral"


def market_mood(market_items, nse_market):
    """0..100 mood index from NSE breadth (60%) and market-news tone (40%)."""
    mk = [r for r in nse_market or [] if r.get("pct") is not None]
    adv = sum(1 for r in mk if r["pct"] > 0)
    dec = sum(1 for r in mk if r["pct"] < 0)
    breadth = (adv - dec) / (adv + dec) if adv + dec else None
    tones = [it["sentiment"] for it in market_items or [] if it.get("sentiment") is not None]
    tone = mean(tones) if tones else None
    parts = [(breadth, 0.6), (tone, 0.4)]
    usable = [(v, w) for v, w in parts if v is not None]
    if not usable:
        return None
    score = sum(v * w for v, w in usable) / sum(w for _, w in usable)   # -1..1
    idx = round((score + 1) * 50)
    label = ("Upbeat" if idx >= 60 else "Cautious" if idx <= 40 else "Mixed")
    return {"index": idx, "label": label, "adv": adv, "dec": dec, "flat": len(mk) - adv - dec,
            "breadth": breadth, "news_tone": tone, "news_count": len(tones)}


# ------------------------------------------------------------------ signal
SIGNAL_WEIGHTS = {"trend": 0.30, "momentum": 0.20, "rsi": 0.15, "news": 0.20, "estimate": 0.15}


def _clip(x, lo=-1.0, hi=1.0):
    return max(lo, min(hi, x))


def signal(ind, fc, news_items):
    """Rule-based score in [-100, 100] with each component shown, plus price levels to watch."""
    if not ind or ind.get("points", 0) < MIN_POINTS or ind.get("price") is None:
        return None
    price = ind["price"]
    comp, why = {}, {}

    t = 0.0
    if ind.get("sma20"):
        t += 0.6 if price > ind["sma20"] else -0.6 if price < ind["sma20"] else 0
    if ind.get("sma50") and ind.get("sma20"):
        t += 0.4 if ind["sma20"] > ind["sma50"] else -0.4
    comp["trend"] = _clip(t)
    why["trend"] = ("above" if price > (ind.get("sma20") or price) else "below") + " its 20-day average"

    r20 = ind.get("chg_20d")
    comp["momentum"] = math.tanh((r20 or 0) / 6.0)
    why["momentum"] = f"{r20:+.1f}% over 20 trading days" if r20 is not None else "not enough history"

    r = ind.get("rsi14")
    if r is None:
        comp["rsi"], why["rsi"] = 0.0, "RSI unavailable"
    elif r >= 70:
        comp["rsi"], why["rsi"] = -0.7, f"RSI {r:.0f}: stretched after a run-up"
    elif r <= 30:
        comp["rsi"], why["rsi"] = 0.7, f"RSI {r:.0f}: heavily sold, rebounds are common"
    else:
        comp["rsi"], why["rsi"] = (r - 50) / 50 * 0.4, f"RSI {r:.0f}: normal range"

    tones = [it["sentiment"] for it in news_items or [] if it.get("sentiment") is not None]
    if tones:
        avg = mean(tones)
        comp["news"] = _clip(avg * 1.5)
        why["news"] = f"{len(tones)} matched headline(s), tone {sentiment_label(avg)}"
    else:
        comp["news"] = 0.0
        why["news"] = "no matched headlines this week"

    if fc and fc.get("sigma_daily"):
        band = BAND_Z * fc["sigma_daily"] * math.sqrt(HORIZON) * 100
        comp["estimate"] = _clip(fc["exp_pct"] / band * 2) if band else 0.0
        why["estimate"] = f"5-day estimate {fc['exp_pct']:+.1f}% (range {fc['low_pct']:+.1f}% to {fc['high_pct']:+.1f}%)"
    else:
        comp["estimate"], why["estimate"] = 0.0, "no estimate"

    score = round(sum(comp[k] * w for k, w in SIGNAL_WEIGHTS.items()) * 100)
    if score >= 25:
        label, lean = "Positive", "leans add"
    elif score <= -25:
        label, lean = "Negative", "leans trim"
    else:
        label, lean = "Neutral", "hold / watch"

    watch = []
    if ind.get("sma20"):
        side = "below" if price >= ind["sma20"] else "above"
        watch.append(f"A close {side} KES {ind['sma20']:,.2f} (20-day average) would flip the trend reading.")
    if fc:
        watch.append(f"Outside KES {fc['low']:,.2f} to {fc['high']:,.2f} in 5 days would be an unusual move "
                     f"for this counter.")
    if r is not None and 60 <= r < 70:
        watch.append("RSI is close to 70; gains from here would mark it as stretched.")
    if r is not None and 30 < r <= 40:
        watch.append("RSI is close to 30; further falls would mark it as heavily sold.")
    if (ind.get("zero_days") or 0) >= 8:
        watch.append(f"Thin trading: the price did not change on {ind['zero_days']} of the last 20 days, "
                     "so signals are less reliable.")
    return {"score": score, "label": label, "lean": lean, "components": comp, "why": why, "watch": watch}


# ------------------------------------------------------------------ portfolio
def portfolio(holdings, prices):
    """holdings {SYM: {"shares": n, "cost": avg_cost_per_share}} -> positions with P/L."""
    rows = []
    for sym, h in (holdings or {}).items():
        try:
            shares = float(h.get("shares") or 0)
            cost = float(h.get("cost") or 0)
        except (TypeError, ValueError, AttributeError):
            continue
        price = prices.get(sym)
        if shares <= 0 or price is None:
            continue
        value, basis = shares * price, shares * cost
        rows.append({"sym": sym, "shares": shares, "cost": cost, "price": price, "value": value,
                     "basis": basis, "pl": value - basis, "pl_pct": (value / basis - 1) * 100 if basis else None})
    total = sum(r["value"] for r in rows)
    for r in rows:
        r["weight"] = r["value"] / total * 100 if total else None
    basis = sum(r["basis"] for r in rows)
    return {"rows": sorted(rows, key=lambda r: -r["value"]), "value": total, "basis": basis,
            "pl": total - basis, "pl_pct": (total / basis - 1) * 100 if basis else None}


# ------------------------------------------------------------------ correlation
def correlation_matrix(series_by_sym):
    """Pearson correlation of daily returns on shared trading dates. Returns (syms, matrix)."""
    clean = {s: dict(trading_series(v)) for s, v in series_by_sym.items()}
    clean = {s: v for s, v in clean.items() if len(v) >= MIN_POINTS}
    syms = sorted(clean)
    if len(syms) < 2:
        return syms, None
    dates = sorted(set.intersection(*(set(v) for v in clean.values())))
    if len(dates) < MIN_POINTS:
        return syms, None
    rets = {s: log_returns([clean[s][d] for d in dates]) for s in syms}

    def corr(a, b):
        ma, mb = mean(a), mean(b)
        sa = math.sqrt(sum((x - ma) ** 2 for x in a))
        sb = math.sqrt(sum((y - mb) ** 2 for y in b))
        if not sa or not sb:
            return None
        return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb)

    return syms, [[corr(rets[a], rets[b]) for b in syms] for a in syms]
