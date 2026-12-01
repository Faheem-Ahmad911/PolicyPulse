# PolicyPulse

## API gateway and RAG query (Days 2–3)

For local Python development, create and activate the repository environment,
then install the combined dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Start the stack with `docker compose up --build -d`. Configure `GROQ_API_KEY` in
your `.env` to use grounded generation. Set `USE_MOCK_LLM=true` for HTTP/load
testing without a provider call. Ingestion must have populated Qdrant first.

The gateway exposes:

- `GET /health` for process liveness
- `GET /ready` for readiness including Qdrant connectivity
- `POST /api/v1/query` for Qdrant retrieval and Groq grounded generation
- `GET /metrics` for Prometheus metrics
- `GET /docs` for interactive API documentation

Example query body:

```json
{"query":"What risks are covered under the motor insurance policy?","use_mock_llm":true}
```

Prometheus is available on port 9090, Grafana on port 3000, and Loki on port
3100. Grafana provisions both Prometheus and Loki data sources automatically.
