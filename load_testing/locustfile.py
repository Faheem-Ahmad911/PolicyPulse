"""Locust workload for mock-backed PolicyPulse infrastructure benchmarks."""

from locust import HttpUser, between, task


class PolicyPulseUser(HttpUser):
    wait_time = between(0.05, 0.2)

    @task
    def query_with_mock_generation(self) -> None:
        with self.client.post(
            "/api/v1/query",
            json={
                "query": "What does this insurance policy cover?",
                "top_k": 5,
                "use_mock_llm": True,
            },
            name="/api/v1/query",
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"Query returned HTTP {response.status_code}")
                return

            try:
                body = response.json()
            except ValueError:
                response.failure("Query returned invalid JSON")
                return

            if not body.get("answer", "").startswith("Mock response:"):
                response.failure("Query did not use mock generation")
