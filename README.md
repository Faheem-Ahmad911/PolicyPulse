# PolicyPulse

## API gateway (Day 2 scaffold)

Start the Qdrant dependency and API gateway with `docker compose up --build -d`.
The gateway exposes:

- `GET /health` for process liveness
- `GET /ready` for readiness including Qdrant connectivity
- `POST /api/v1/query` for the shared query contract (mock response by default)
- `GET /metrics` for Prometheus metrics
- `GET /docs` for interactive API documentation

Example query body:

```json
{"query":"What risks are covered under the motor insurance policy?","use_mock_llm":true}
```

The mock response confirms the HTTP contract only. Retrieval and grounded LLM
generation are not connected yet; those are the Day 3 integration tasks.
