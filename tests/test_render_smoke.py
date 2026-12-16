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
    }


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


if __name__ == "__main__":
    unittest.main()