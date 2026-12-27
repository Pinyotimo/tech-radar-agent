import json
import os
import unittest
from unittest import mock

import requests

import agent


class FakeResp:
    def __init__(self, code=200, payload=None, content=b""):
        self.status_code, self._payload, self.content = code, payload, content

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}", response=self)

    def json(self):
        return self._payload


class RedditTest(unittest.TestCase):
    def setUp(self):
        self.tmp = agent.DATA_DIR / "reddit_cache_test.json"
        self.patch_cache = mock.patch.object(agent, "REDDIT_CACHE", self.tmp)
        self.patch_cache.start()
        self.patch_sleep = mock.patch.object(agent.time, "sleep")
        self.patch_sleep.start()

    def tearDown(self):
        self.patch_cache.stop()
        self.patch_sleep.stop()
        self.tmp.unlink(missing_ok=True)

    def test_oauth_used_when_keys_set(self):
        listing = {"data": {"children": [
            {"data": {"title": "Pinned", "stickied": True, "permalink": "/r/x/1"}},
            {"data": {"title": "Real post", "permalink": "/r/rust/comments/2/real/", "score": 40, "num_comments": 7}}]}}
        with mock.patch.dict(os.environ, {"REDDIT_CLIENT_ID": "id", "REDDIT_CLIENT_SECRET": "s"}), \
             mock.patch.object(agent.requests, "post", return_value=FakeResp(payload={"access_token": "t"})), \
             mock.patch.object(agent.requests, "get", return_value=FakeResp(payload=listing)) as get:
            out = agent.collect_reddit()
        self.assertEqual(out["Rust"], [{"title": "Real post", "url": "https://www.reddit.com/r/rust/comments/2/real/",
                                        "score": 40, "comments": 7}])
        self.assertTrue(get.call_args.args[0].startswith("https://oauth.reddit.com/r/"))

    def test_blocked_anonymous_stops_and_drops_old_cache(self):
        self.tmp.write_text(json.dumps({
            "Rust": {"date": agent.TODAY, "posts": [{"title": "fresh", "url": "u"}]},
            "Java": {"date": "2020-01-01", "posts": [{"title": "ancient", "url": "u"}]},
            "C#": [{"title": "old format", "url": "u"}]}))
        env = {k: v for k, v in os.environ.items() if not k.startswith("REDDIT_")}
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch.object(agent.requests, "get", return_value=FakeResp(code=429)) as get:
            out = agent.collect_reddit()
        self.assertEqual(get.call_count, 1)                      # stops after the first refusal
        self.assertEqual(out["Rust"][0]["title"], "fresh")       # recent cache kept
        self.assertEqual(out["Java"], [])                        # stale cache not shown
        self.assertEqual(out["C#"], [])                          # undated old format not shown
        self.assertEqual(set(json.loads(self.tmp.read_text())), {"Rust"})


if __name__ == "__main__":
    unittest.main()
