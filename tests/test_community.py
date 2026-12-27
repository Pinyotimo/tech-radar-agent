import json
import unittest
from unittest import mock

import requests

import agent


class FakeResp:
    def __init__(self, code=200, payload=None):
        self.status_code, self._payload = code, payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}", response=self)

    def json(self):
        return self._payload


ARTICLE = {"title": "Ownership, explained", "url": "https://dev.to/a/ownership-1", "positive_reactions_count": 42,
           "comments_count": 5, "user": {"name": "A"}, "published_at": "2026-12-27T08:00:00Z"}


class CommunityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = agent.DATA_DIR / "community_cache_test.json"
        self.patches = [mock.patch.object(agent, "COMMUNITY_CACHE", self.tmp), mock.patch.object(agent.time, "sleep")]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.unlink(missing_ok=True)

    def test_day_then_week_and_shape(self):
        def fake_get(url, params, **kw):
            if params["tag"] == "kenya" and params["top"] == 1:
                return FakeResp(payload=[])
            return FakeResp(payload=[ARTICLE, {"title": "bad link", "url": "https://evil.example/x"}])
        with mock.patch.object(agent.requests, "get", side_effect=fake_get):
            out = agent.collect_community()
        self.assertEqual(out["Rust"], [{"title": "Ownership, explained", "url": "https://dev.to/a/ownership-1",
                                        "score": 42, "comments": 5, "author": "A",
                                        "published": "2026-12-27T08:00:00Z"}])
        self.assertEqual(len(out["Kenya Tech"]), 1)
        self.assertEqual(agent.collect_community.week, ["Kenya Tech"])

    def test_failure_uses_recent_cache_only(self):
        self.tmp.write_text(json.dumps({
            "Rust": {"date": agent.TODAY, "posts": [{"title": "fresh", "url": "https://dev.to/x"}]},
            "Java": {"date": "2020-01-01", "posts": [{"title": "ancient", "url": "https://dev.to/y"}]}}))
        with mock.patch.object(agent.requests, "get", return_value=FakeResp(code=503)):
            out = agent.collect_community()
        self.assertEqual(out["Rust"][0]["title"], "fresh")
        self.assertEqual(out["Java"], [])
        self.assertEqual(agent.collect_community.cached, {"Rust": agent.TODAY})
        self.assertEqual(set(json.loads(self.tmp.read_text())), {"Rust"})


if __name__ == "__main__":
    unittest.main()
