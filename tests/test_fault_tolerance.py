"""Repeat mock queries through NGINX to smoke-test upstream availability."""

import json
import os
import unittest
from urllib.request import Request, urlopen


BASE_URL = os.getenv("POLICYPULSE_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


class GatewayAvailabilityTests(unittest.TestCase):
    def test_nginx_keeps_serving_mock_queries(self) -> None:
        upstreams = set()
        for _ in range(10):
            request = Request(
                f"{BASE_URL}/api/v1/query",
                data=json.dumps(
                    {
                        "query": "Can this request be served?",
                        "use_mock_llm": True,
                    }
                ).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(request, timeout=10) as response:
                self.assertEqual(response.status, 200)
                self.assertTrue(json.load(response)["answer"].startswith("Mock response:"))
                upstreams.add(response.headers["X-Upstream-Addr"])
        self.assertTrue(upstreams, "NGINX did not report an upstream address")


if __name__ == "__main__":
    unittest.main()
