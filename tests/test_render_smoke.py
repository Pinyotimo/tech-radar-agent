"""Smoke tests: empty-state rendering for the HTML dashboard and PDF.

These use a deliberately empty context so they assert honest 'unavailable' behaviour
without inventing market data, headlines or yields. Run with:
    .venv/Scripts/python.exe -m unittest discover -s tests -v
"""
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import agent
import report_html

try:
    import pymupdf
except Exception:  # pragma: no cover - optional inspection dependency
    pymupdf = None


def empty_ctx():
    return {
        "now": datetime(2026, 12, 16, 8, 0, tzinfo=timezone(timedelta(hours=3))),
        "llm_name": "test",
        "location": {"name": "Nairobi"},
        "weather": None,
        "wmo": {},
        "nse": [],
        "glob": [],
        "gh": None,
        "github_user": "Pinyotimo",
        "news": {},
        "news_take": {},
        "reddit": {},
        "reddit_subs": {},
        "brief": "",
        "market_take": "",
        "events": [],
        "keywords": ["ai", "cybersecurity"],
        "move_threshold": 3,
        "mmf": {},
        "corporate_actions": {},
        "weekly": {},
        "nse_source": "",
        "nse_market": [],
        "feed_sources": [],
        "status": [],
        "desk": {},
    }


def desk_ctx():
    """Empty context plus a synthetic watchlist so the Investor Desk pages render."""
    from test_market_intel import make_series
    import market_intel
    ctx = empty_ctx()
    nse = []
    for i, (name, sym) in enumerate([("Alpha", "AAA"), ("Beta", "BBB")]):
        series = make_series(60, start=50 + i * 20, step=0.003 * (1 - 2 * i))
        nse.append({"name": name, "sym": sym, "price": series[-1][1], "pct": 0.5, "volume": None,
                    "pct30": 1.0, "fresh": True, "series": series[-30:], "full_series": series})
    news = {"NSE & Kenya Markets": [{"title": "Alpha profit rises", "url": "https://example.com/a",
                                     "source": "Example", "published": "2026-12-15T09:00:00+03:00",
                                     "summary": ""}]}
    agent.NSE_ALIASES = {"AAA": ["alpha"], "BBB": ["beta"]}
    ctx.update(nse=nse, news=news, nse_market=[{"sym": "AAA", "pct": 0.5}, {"sym": "BBB", "pct": -0.2}])
    ctx["desk"] = agent.build_investor_desk(nse, news, ctx["nse_market"], {}, {"data": {}})
    return ctx


class RenderSmokeTests(unittest.TestCase):
    def test_html_empty_state(self):
        ctx = empty_ctx()
        prep = report_html.prepare(ctx)
        html = report_html.render_dashboard(ctx)
        self.assertIn("<!doctype html>", html.lower())
        self.assertIn('id="brief"', html)
        self.assertIn("unavailable", html.lower())
        if ">None<" in html or "None%" in html:
            self.fail("Python None leaked into output")
        if "nan%" in html.lower():
            self.fail("'nan%' in output")
        # every internal anchor must resolve
        import re
        ids = set(re.findall(r'id="([^"]+)"', html))
        for href in set(re.findall(r'href="#([^"]+)"', html)):
            if href:
                self.assertIn(href, ids, f"dead anchor #{href}")

    def test_pdf_empty_state(self):
        ctx = empty_ctx()
        prep = report_html.prepare(ctx)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "smoke.pdf"
            agent.build_pdf(path, None, [], [], None, {}, {}, "", {}, ctx, prep)
            self.assertTrue(path.exists())
            if pymupdf is None:
                self.assertGreater(path.stat().st_size, 1000)
                return
            doc = pymupdf.open(path)
            self.assertGreater(len(doc), 0)
            for i, page in enumerate(doc, 1):
                text = page.get_text().strip()
                self.assertGreater(len(text), 100, f"page {i} looks blank")
            doc.close()


    def test_pdf_investor_desk(self):
        ctx = desk_ctx()
        self.assertTrue(all(c["signal"] for c in ctx["desk"]["counters"]))
        self.assertEqual(ctx["desk"]["counters"][0]["news"][0]["tickers"], ["AAA"])
        prep = report_html.prepare(ctx)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "desk.pdf"
            agent.build_pdf(path, None, ctx["nse"], [], None, ctx["news"], {}, "", {}, ctx, prep)
            if pymupdf is None:
                self.assertGreater(path.stat().st_size, 5000)
                return
            doc = pymupdf.open(path)
            text = "".join(page.get_text() for page in doc)
            doc.close()
            for needle in ("Investor Desk", "Watchlist at a glance", "not investment advice", "AAA", "5-day"):
                self.assertIn(needle, text)
            self.assertNotIn("None", text.replace("Nonetheless", ""))


if __name__ == "__main__":
    unittest.main()