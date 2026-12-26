"""Website data: the published JSON leaves private data out, and the site folder builds from editions."""
import collections
import json
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

import report_html
import site_build
from test_render_smoke import desk_ctx

LEAKS = ("secret-repo", "my-private-keyword", "987654", "commits to GitHub", "portfolio", "Your GitHub")


def private_ctx():
    ctx = desk_ctx()
    ctx["nse_market"] = [{"sym": "AAA", "name": "Alpha", "pct": 0.5, "price": 10.0},
                         {"sym": "BBB", "name": "Beta", "pct": -0.2, "price": 20.0}]
    ctx["brief"] = "- Safaricom results lift the NSE\n- You pushed 42 commits to GitHub this fortnight"
    ctx["gh"] = {"user": {"public_repos": 3, "followers": 1}, "total14": 42, "stars": 0, "langs": collections.Counter(),
                 "pushes": [("today", "Pinyotimo/secret-repo", 3, "private work")], "per_day": {}}
    ctx["status"] = [{"name": "GitHub", "ok": True, "detail": "secret-repo activity"},
                     {"name": "NSE prices", "ok": True, "detail": "ok"}]
    ctx["keywords"] = ["my-private-keyword"]
    ctx["desk"]["portfolio"] = {"rows": [{"sym": "AAA", "shares": 987654, "cost": 1, "price": 2, "value": 1554,
                                          "pl": 987654, "pl_pct": 100, "weight": 100}], "value": 1554, "pl": 987654, "pl_pct": 100}
    return ctx


class SiteTests(unittest.TestCase):
    def test_emailed_dashboard_keeps_private_parts_and_desk(self):
        html = report_html.render_dashboard(private_ctx())
        self.assertIn('id="desk"', html)
        self.assertIn("Your GitHub", html)

    def test_edition_data_is_public_safe(self):
        data = site_build.edition_data(private_ctx())
        text = json.dumps(data)
        for leak in LEAKS:
            self.assertNotIn(leak, text)
        self.assertEqual(data["brief"], ["Safaricom results lift the NSE"])
        self.assertEqual([c["sym"] for c in data["desk"]["counters"]], ["AAA", "BBB"])
        self.assertTrue(data["desk"]["counters"][0]["fc"]["path"])
        self.assertNotIn("NaN", text)

    def test_site_build(self):
        ctx = private_ctx()
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            app = d / "dist"
            (app / "assets").mkdir(parents=True)
            (app / "index.html").write_text("<!doctype html><div id=root></div>")
            (app / "assets" / "app.js").write_text("// app")
            site_build.publish(site_build.write_edition(ctx, d / "ed1"), d / "site", app)
            ctx["now"] = ctx["now"] + timedelta(days=1)
            site_build.publish(site_build.write_edition(ctx, d / "ed2"), d / "site", app)
            site = d / "site"
            arch = json.loads((site / "data/archive.json").read_text())
            self.assertEqual([x["date"] for x in arch["editions"]], ["2026-12-16", "2026-12-17"])
            for f in ("index.html", "404.html", ".nojekyll", "assets/app.js",
                      "data/days/2026-12-16.json", "data/days/2026-12-17.json", "data/meta/2026-12-17.json"):
                self.assertTrue((site / f).exists(), f)
            for f in site.rglob("*.json"):
                for leak in LEAKS:
                    self.assertNotIn(leak, f.read_text(), f"{leak} in {f}")


if __name__ == "__main__":
    unittest.main()
