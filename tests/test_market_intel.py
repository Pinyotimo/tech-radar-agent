"""Unit tests for the investor-desk analytics. Synthetic prices only; no network.
Run with:  python -m unittest discover -s tests -v
"""
import math
import unittest
from datetime import date, timedelta

import market_intel as mi


def make_series(n=60, start=100.0, step=0.002, wiggle=0.01, first=date(2026, 9, 1)):
    """n trading days of a gently trending, wiggling price with a weekend row repeated."""
    out, d, p, i = [], first, start, 0
    while i < n:
        if d.weekday() < 5:
            p *= math.exp(step + wiggle * math.sin(i * 1.7))
            out.append((d.isoformat(), round(p, 2)))
            i += 1
        elif d.weekday() == 5 and out:
            out.append((d.isoformat(), out[-1][1] + 0.5))   # a Saturday run with a later value
        d += timedelta(days=1)
    return out


class CleaningTests(unittest.TestCase):
    def test_weekend_rows_fold_into_previous_trading_day(self):
        s = [("2026-12-24", 37.40), ("2026-12-25", 37.25), ("2026-12-26", 37.25), ("2026-12-28", 37.5)]
        self.assertEqual(mi.trading_series(s), [("2026-12-24", 37.25), ("2026-12-28", 37.5)])

    def test_bad_prices_dropped(self):
        self.assertEqual(mi.trading_series([("2026-12-01", 0), ("2026-12-02", "x"), ("2026-12-03", 5)]),
                         [("2026-12-03", 5.0)])


class IndicatorTests(unittest.TestCase):
    def test_rsi_bounds_and_extremes(self):
        up = [float(i) for i in range(1, 40)]
        self.assertEqual(mi.rsi(up), 100.0)
        down = list(reversed(up))
        self.assertLess(mi.rsi(down), 1)
        self.assertIsNone(mi.rsi([1, 2, 3]))

    def test_indicators_fields(self):
        ind = mi.indicators(make_series(), {"high_52w": 200, "low_52w": 50, "pe": 4.2})
        for k in ("rsi14", "sma20", "vol_ann", "max_dd", "chg_20d", "vs_sma20", "range_pos"):
            self.assertIsNotNone(ind[k], k)
        self.assertEqual(ind["pe"], 4.2)
        self.assertTrue(0 <= ind["range_pos"] <= 100)
        self.assertLessEqual(ind["max_dd"], 0)


class ForecastTests(unittest.TestCase):
    def test_short_history_gives_none(self):
        self.assertIsNone(mi.forecast(make_series(10)))

    def test_band_contains_median_and_backtest_runs(self):
        fc = mi.forecast(make_series(60))
        self.assertLess(fc["low"], fc["median"])
        self.assertLess(fc["median"], fc["high"])
        self.assertEqual(len(fc["path"]), mi.HORIZON)
        self.assertTrue(0 <= fc["p_up"] <= 100)
        bt = fc["backtest"]
        self.assertGreater(bt["tests"], 30)
        self.assertGreaterEqual(bt["mape"], 0)
        self.assertTrue(0 <= bt["coverage"] <= 100)


class NewsTests(unittest.TestCase):
    def test_lexicon(self):
        self.assertGreater(mi.lexicon_sentiment("Co-op Bank profit rises on strong lending"), 0)
        self.assertLess(mi.lexicon_sentiment("EABL issues profit warning as sales fall"), 0)
        self.assertEqual(mi.lexicon_sentiment("Board meets on Tuesday"), 0)
        self.assertLess(mi.lexicon_sentiment("Bank did not grow deposits"), 1)

    def test_matching_uses_word_boundaries(self):
        aliases = {"EABL": ["eabl"], "COOP": ["co-op bank"]}
        self.assertEqual(mi.match_counters("Co-op Bank and EABL results", aliases), ["EABL", "COOP"])
        self.assertEqual(mi.match_counters("Treasury bill rates", aliases), [])

    def test_ai_score_wins(self):
        items = mi.tag_news([{"title": "EABL profit rises", "llm_sentiment": -0.5}], {"EABL": ["eabl"]})
        self.assertEqual(items[0]["sentiment"], -0.5)
        self.assertEqual(items[0]["tickers"], ["EABL"])


class SignalTests(unittest.TestCase):
    def test_signal_range_and_label(self):
        s = make_series(60)
        ind, fc = mi.indicators(s), mi.forecast(s)
        sig = mi.signal(ind, fc, [{"sentiment": 0.8}])
        self.assertTrue(-100 <= sig["score"] <= 100)
        self.assertIn(sig["label"], ("Positive", "Neutral", "Negative"))
        self.assertEqual(set(sig["components"]), set(mi.SIGNAL_WEIGHTS))
        self.assertTrue(sig["watch"])

    def test_falling_counter_scores_lower(self):
        up, down = make_series(60, step=0.004), make_series(60, step=-0.004)
        su = mi.signal(mi.indicators(up), mi.forecast(up), [])
        sd = mi.signal(mi.indicators(down), mi.forecast(down), [])
        self.assertGreater(su["score"], sd["score"])

    def test_no_signal_without_history(self):
        self.assertIsNone(mi.signal(mi.indicators(make_series(5)), None, []))


class PortfolioTests(unittest.TestCase):
    def test_profit_and_weights(self):
        pf = mi.portfolio({"COOP": {"shares": 100, "cost": 10}, "EABL": {"shares": 10, "cost": 300},
                           "XYZ": {"shares": 5, "cost": 1}}, {"COOP": 12.0, "EABL": 270.0})
        self.assertEqual(len(pf["rows"]), 2)
        self.assertAlmostEqual(pf["value"], 1200 + 2700)
        self.assertAlmostEqual(pf["pl"], 200 - 300)
        self.assertAlmostEqual(sum(r["weight"] for r in pf["rows"]), 100)


class CorrelationTests(unittest.TestCase):
    def test_identical_series_correlate_fully(self):
        s = make_series(40)
        syms, m = mi.correlation_matrix({"A": s, "B": s})
        self.assertEqual(syms, ["A", "B"])
        self.assertAlmostEqual(m[0][1], 1.0, places=6)


if __name__ == "__main__":
    unittest.main()


class SessionChangeTest(unittest.TestCase):
    def test_exchange_change_wins_and_history_is_kept(self):
        ind = {"chg_1d": -1.97}
        mi.use_session_change(ind, 0.81)
        self.assertEqual(ind["chg_1d"], 0.81)
        self.assertEqual(ind["chg_1d_hist"], -1.97)

    def test_missing_exchange_change_keeps_history(self):
        ind = {"chg_1d": -1.97}
        mi.use_session_change(ind, None)
        self.assertEqual(ind["chg_1d"], -1.97)
        self.assertNotIn("chg_1d_hist", ind)
