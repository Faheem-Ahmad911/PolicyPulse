"""Smoke tests for the running PolicyPulse API; set POLICYPULSE_BASE_URL to run."""

import json
import os
import unittest
from urllib.request import Request, urlopen


BASE_URL = os.getenv("POLICYPULSE_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


class QueryApiSmokeTests(unittest.TestCase):
    def test_ready_includes_qdrant(self) -> None:
        with urlopen(f"{BASE_URL}/ready", timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.load(response)["qdrant"], "available")

    def test_query_supports_mock_generation(self) -> None:
        request = Request(
            f"{BASE_URL}/api/v1/query",
            data=json.dumps(
                {
                    "query": "What does the policy cover?",
                    "use_mock_llm": True,
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=10) as response:
            body = json.load(response)
            self.assertEqual(response.status, 200)
            self.assertTrue(body["answer"].startswith("Mock response:"))
            self.assertEqual(
                set(body["stage_latencies"]),
                {"embedding_ms", "retrieval_ms", "llm_ms", "total_ms"},
            )
            self.assertIn("X-Upstream-Addr", response.headers)


if __name__ == "__main__":
    unittest.main()
