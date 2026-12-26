"""The news analysis makes 2 AI calls for all sections, and reads the reply back onto the stories."""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agent  # noqa: E402


def news():
    return {
        "Tech Giants": [{"title": "A1", "summary": "a"}, {"title": "A2", "summary": "b"}],
        "Fintech": [{"title": "B1", "summary": "c"}],
        "Cybersecurity": [{"title": "C1", "summary": "d"}, {"title": "C2", "summary": "e"}],
        "Empty": [],
    }


class BatchingTest(unittest.TestCase):
    def test_two_calls_and_mapping(self):
        calls = []

        def fake(system, user, max_tokens=350):
            calls.append(user)
            secs = [ln for ln in user.splitlines() if ln.startswith("## S")]
            return json.dumps({
                "sections": [{"s": i, "takeaways": [f"take {i}a", "take b", "take c", "extra"]} for i in range(len(secs))],
                "items": [{"s": 0, "i": 0, "why": "because", "impact": "High", "sentiment": 0.5},
                          {"s": 0, "i": 9, "why": "out of range"}],
            })

        n = news()
        with mock.patch.object(agent, "llm", side_effect=fake):
            take = agent.analyze_news(n)
        self.assertEqual(len(calls), 2)
        self.assertEqual(take["Tech Giants"], "- take 0a\n- take b\n- take c")
        self.assertEqual(take["Empty"], "")
        self.assertEqual(n["Tech Giants"][0]["why"], "because")
        self.assertEqual(n["Tech Giants"][0]["impact"], "high")
        self.assertEqual(n["Tech Giants"][0]["llm_sentiment"], 0.5)
        firsts = [c.splitlines()[0] for c in calls]
        self.assertTrue(any("Tech Giants" in f for f in firsts))

    def test_ai_unavailable_makes_no_fallback_calls(self):
        with mock.patch.object(agent, "llm", return_value="") as m:
            take = agent.analyze_news(news())
        self.assertEqual(m.call_count, 2)
        self.assertTrue(all(v == "" for v in take.values()))

    def test_unreadable_reply_falls_back_per_section(self):
        replies = iter(["not json"] + ["- x\n- y\n- z", "[]"] * 10 + ["{}"] * 10)
        with mock.patch.object(agent, "llm", side_effect=lambda *a, **k: next(replies)):
            take = agent.analyze_news(news(), batches=1)
        self.assertEqual(take["Tech Giants"], "- x\n- y\n- z")

    def test_rate_limit_parsing(self):
        day = Exception("Error code: 429 - Rate limit reached ... on requests per day (RPD): Limit 100. Please try again in 14m24s.")
        minute = Exception("Error code: 429 - Rate limit reached ... on tokens per minute (TPM). Please try again in 7.5s.")
        self.assertEqual(agent._rate_limit(day), ("day", 864.0))
        self.assertEqual(agent._rate_limit(minute), ("minute", 7.5))
        self.assertEqual(agent._rate_limit(Exception("boom")), (None, 0))


if __name__ == "__main__":
    unittest.main()
