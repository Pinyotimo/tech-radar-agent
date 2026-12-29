import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import agent
import site_build


class Resp:
    def __init__(self, payload=None, text="", code=200):
        self._p, self.text, self.status_code = payload, text, code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)

    def json(self):
        return self._p


def meetup_html(events):
    ap = {"Group:1": {"name": "Nairobi JS"}, "Group:2": {"name": "Nairobi Sahaja Yoga"}, "PhotoInfo:9": {"highResUrl": "https://secure.meetupstatic.com/p/9.jpeg"}}
    for e in events:
        ap[f"Event:{e['id']}"] = e
    nd = {"props": {"pageProps": {"__APOLLO_STATE__": ap}}}
    return f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(nd)}</script></html>'


EV = {"__typename": "Event", "id": "1", "title": "React Nairobi Meetup", "dateTime": "2027-01-10T14:00:00+03:00",
      "eventUrl": "https://www.meetup.com/nairobi-js/events/1/", "eventType": "PHYSICAL", "feeSettings": None,
      "group": {"__ref": "Group:1"}, "displayPhoto": {"__ref": "PhotoInfo:9"}, "rsvps": {"totalCount": 12}}


class EventsTest(unittest.TestCase):
    def test_meetup_parse_and_dedupe(self):
        bad = dict(EV, id="2", eventUrl="https://evil.example/x")
        with mock.patch.object(agent.requests, "get", return_value=Resp(text=meetup_html([EV, bad]))), \
             mock.patch.object(agent.time, "sleep"):
            evs = agent._meetup_events()
        self.assertEqual(len(evs), 1)                      # same event across 3 searches counted once; bad link dropped
        ev = evs[0]
        self.assertEqual((ev["name"], ev["source"], ev["organizer"], ev["is_free"], ev["guests"]),
                         ("React Nairobi Meetup", "Meetup", "Nairobi JS", True, 12))
        self.assertTrue(ev["start"].startswith("2027-01-10T14:00"))

    def test_gdg_kenya_only(self):
        payload = {"results": [
            {"title": "DevFest Nairobi", "start_date": "2027-02-01T09:00:00+03:00", "url": "https://gdg.community.dev/e/1/",
             "chapter": {"country": "KE", "city": "Nairobi", "title": "GDG Nairobi"}},
            {"title": "DevFest Lagos", "start_date": "2027-02-01T09:00:00+01:00", "url": "https://gdg.community.dev/e/2/",
             "chapter": {"country": "NG", "city": "Lagos", "title": "GDG Lagos"}}]}
        with mock.patch.object(agent.requests, "get", return_value=Resp(payload)):
            evs = agent._gdg_events()
        self.assertEqual([e["name"] for e in evs], ["DevFest Nairobi"])

    def test_merge_survives_a_failing_source(self):
        a = {"name": "React Nairobi Meetup", "start": "2027-01-10T14:00:00+03:00", "source": "Luma"}
        b = dict(a, source="Meetup")
        with mock.patch.object(agent, "_luma_events", return_value=[a]), \
             mock.patch.object(agent, "_meetup_events", return_value=[b]), \
             mock.patch.object(agent, "_gdg_events", side_effect=RuntimeError("down")):
            evs = agent.collect_events()
        self.assertEqual(len(evs), 1)
        self.assertEqual(agent.collect_events.counts, {"Luma": 1, "Meetup": 1, "GDG": 0})


class HistoryTest(unittest.TestCase):
    def test_write_history_sorts_and_keeps_old_on_failure(self):
        rows = [{"t": "2026-12-24", "o": 1, "h": 2, "l": 1, "c": 1.5, "v": 10},
                {"t": "2026-12-23", "o": 1, "h": 2, "l": 1, "c": 1.4, "v": 9}] * 3
        with tempfile.TemporaryDirectory() as d:
            n = site_build.write_history(d, ["SCOM"], fetch=lambda s: Resp({"data": rows}))
            self.assertEqual(n, 1)
            doc = json.loads((Path(d) / "data/history/SCOM.json").read_text())
            self.assertEqual(doc["rows"][0][0], "2026-12-23")
            self.assertEqual(doc["as_of"], "2026-12-24")
            self.assertEqual(json.loads((Path(d) / "data/history/index.json").read_text())["syms"], ["SCOM"])
            n = site_build.write_history(d, ["SCOM"], fetch=lambda s: Resp(code=503))
            self.assertEqual(n, 0)
            self.assertTrue((Path(d) / "data/history/SCOM.json").exists())


if __name__ == "__main__":
    unittest.main()


class KeepAiStatusTest(unittest.TestCase):
    def test_status_follows_kept_text(self):
        old = {"brief": ["a"], "meta": {"generated": "2026-12-27T12:05+03:00"},
               "status": [{"name": "AI analysis", "ok": True, "detail": "Groq (m)"}]}
        new = {"brief": [], "meta": {}, "status": [{"name": "AI analysis", "ok": False, "detail": "unavailable"}]}
        self.assertTrue(site_build._keep_ai(old, new))
        self.assertEqual(new["status"][0], {"name": "AI analysis", "ok": True, "detail": "Groq (m) (from the earlier run today)"})

    def test_non_tech_meetup_dropped(self):
        social = dict(EV, id="3", title="Free Guided Meditation", group={"__ref": "Group:2"})
        with mock.patch.object(agent.requests, "get", return_value=Resp(text=meetup_html([social]))), \
             mock.patch.object(agent.time, "sleep"):
            self.assertEqual(agent._meetup_events(), [])


class WatchSymsTest(unittest.TestCase):
    def test_watchlist_first_then_market(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "data/days"; p.mkdir(parents=True)
            (p / "2026-12-29.json").write_text(json.dumps({"desk": {"counters": [{"sym": "COOP"}]},
                "nse_market": [{"sym": "SCOM"}, {"sym": "COOP"}, {"sym": "bad sym"}]}))
            self.assertEqual(site_build._watch_syms(d), ["COOP", "SCOM"])


class FeedTest(unittest.TestCase):
    def test_feed_is_valid_rss(self):
        import xml.etree.ElementTree as ET
        eds = [{"date": "2026-12-28", "weekday": "Mon", "generated": "2026-12-28T20:56+03:00", "brief": ["A <b>", "B"],
                "headlines": [{"title": "Story & more", "url": "https://example.com/a", "source": "X"}]},
               {"date": "2026-12-29", "weekday": "Tue", "generated": "2026-12-29T04:52+03:00", "brief": [], "headlines": []}]
        with tempfile.TemporaryDirectory() as d:
            site_build.write_feed(d, eds)
            root = ET.parse(Path(d) / "feed.xml").getroot()
            items = root.findall("./channel/item")
            self.assertEqual([i.findtext("link")[-11:-1] for i in items], ["2026-12-29", "2026-12-28"])
            self.assertIn("Story &amp; more", items[1].findtext("description"))
            self.assertTrue(items[0].findtext("pubDate").startswith("Tue, 29 Dec 2026 04:52"))
