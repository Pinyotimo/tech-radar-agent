"""Website build: public edition leaves private data out, archive pages build from editions."""
import json
import re
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

import report_html
import site_build
from test_render_smoke import desk_ctx


def private_ctx():
    ctx = desk_ctx()
    ctx["nse_market"] = [{"sym": "AAA", "name": "Alpha", "pct": 0.5, "price": 10.0},
                         {"sym": "BBB", "name": "Beta", "pct": -0.2, "price": 20.0}]
    ctx["brief"] = "- Safaricom results lift the NSE\n- You pushed 42 commits to GitHub this fortnight"
    ctx["gh"] = {"user": {"public_repos": 3, "followers": 1}, "total14": 42, "stars": 0, "langs": __import__("collections").Counter(),
                 "pushes": [("today", "Pinyotimo/secret-repo", 3, "private work")], "per_day": {}}
    ctx["status"] = [{"name": "GitHub", "ok": True, "detail": "activity"}, {"name": "NSE prices", "ok": True, "detail": "ok"}]
    ctx["keywords"] = ["my-private-keyword"]
    ctx["desk"]["portfolio"] = {"rows": [{"sym": "AAA", "shares": 777, "cost": 1, "price": 2, "value": 1554,
                                          "pl": 777, "pl_pct": 100, "weight": 100}], "value": 1554, "pl": 777, "pl_pct": 100}
    return ctx


class SiteTests(unittest.TestCase):
    def test_private_dashboard_has_desk(self):
        html = report_html.render_dashboard(private_ctx())
        self.assertIn('id="desk"', html)
        self.assertIn("Your GitHub", html)          # the emailed copy keeps GitHub

    def test_public_edition_drops_private_data(self):
        html = report_html.render_dashboard(private_ctx(), public=True)
        html = re.sub(r"<style.*?</style>", "", html, flags=re.S)
        for leak in ("secret-repo", "Your GitHub", "my-private-keyword", "777", "commits to GitHub", "Alert rules"):
            self.assertNotIn(leak, html)
        self.assertIn("Safaricom results", html)
        self.assertIn('class="sitebar"', html)
        self.assertIn('id="desk-aaa"', html)
        self.assertIn("not advice", html)

    def test_site_build(self):
        ctx = private_ctx()
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            site_build.publish(site_build.write_edition(ctx, d / "ed1"), d / "site")
            ctx["now"] = ctx["now"] + timedelta(days=1)
            site_build.publish(site_build.write_edition(ctx, d / "ed2"), d / "site")
            site = d / "site"
            arch = json.loads((site / "archive.json").read_text())
            self.assertEqual([x["date"] for x in arch["editions"]], ["2026-12-16", "2026-12-17"])
            for f in ("index.html", "404.html", ".nojekyll", "latest/index.html",
                      "days/2026-12-16/index.html", "days/2026-12-17/meta.json"):
                self.assertTrue((site / f).exists(), f)
            home = (site / "index.html").read_text()
            self.assertIn("days/2026-12-17/", home)
            self.assertIn("days/2026-12-16/", home)
            meta = (site / "days/2026-12-17/meta.json").read_text()
            for leak in ("777", "GitHub", "portfolio"):
                self.assertNotIn(leak, meta)
            self.assertIn("2026-12-17", (site / "latest/index.html").read_text())


if __name__ == "__main__":
    unittest.main()
