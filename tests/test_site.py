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

# Keep site_build off the network in tests (price history has its own test below).
site_build.write_history = (lambda real: (lambda site, syms=None, fetch=None: real(site, [] if syms is None else syms, fetch)))(site_build.write_history)
site_build.economy = type("NoEconomy", (), {"write_economy": staticmethod(lambda site: False)})  # no network in these tests
site_build.dividends = type("NoDividends", (), {"write_dividends": staticmethod(lambda site: False)})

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
            (app / "index.html").write_text("<!doctype html><html><head></head><div id=root></div>")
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
            # Older editions are slimmed in the archive; the newest stays whole.
            self.assertEqual(arch["editions"][0]["brief"], [])
            self.assertNotIn("url", arch["editions"][0]["headlines"][0])
            self.assertEqual(set(arch["editions"][0]["counters"][0]), {"sym", "score"})
            self.assertEqual(arch["editions"][-1]["brief"], ["Safaricom results lift the NSE"])
            # Static pages for search and sharing, sitemap, and a 404 that search engines skip.
            page = (site / "day/2026-12-17/index.html").read_text()
            self.assertIn('rel="canonical" href="https://pinyotimo.github.io/tech-radar-agent/day/2026-12-17/"', page)
            self.assertIn("Safaricom results lift the NSE", page)
            self.assertIn("../../#/day/2026-12-17", page)
            for leak in LEAKS:
                self.assertNotIn(leak, page)
            sm = (site / "sitemap.xml").read_text()
            self.assertIn("day/2026-12-16/", sm)
            self.assertIn('name="robots" content="noindex"', (site / "404.html").read_text())
            self.assertNotIn("noindex", (site / "index.html").read_text())

    def test_keeps_ai_text_when_a_later_run_has_none(self):
        ctx = private_ctx()
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            site_build.publish(site_build.write_edition(ctx, d / "ed1"), d / "site")
            ctx["brief"] = ""                      # same day, AI unavailable on the second run
            site_build.publish(site_build.write_edition(ctx, d / "ed2"), d / "site")
            day = json.loads((d / "site/data/days/2026-12-16.json").read_text())
            self.assertEqual(day["brief"], ["Safaricom results lift the NSE"])
            self.assertIn("ai_from", day["meta"])
            arch = json.loads((d / "site/data/archive.json").read_text())
            self.assertEqual(arch["editions"][-1]["brief"], ["Safaricom results lift the NSE"])

    def test_app_only_refresh(self):
        ctx = private_ctx()
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            app = d / "dist"
            (app / "assets").mkdir(parents=True)
            (app / "index.html").write_text("<!doctype html><html><head></head><div id=root></div>")
            site_build.publish(site_build.write_edition(ctx, d / "ed1"), d / "site", app)
            (app / "assets" / "new.js").write_text("// v2")
            site_build.refresh_app(d / "site", app)
            self.assertTrue((d / "site/assets/new.js").exists())
            self.assertTrue((d / "site/data/days/2026-12-16.json").exists())


if __name__ == "__main__":
    unittest.main()
