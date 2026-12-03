# PolicyPulse

## Run locally

Copy `.env.example` to `.env`, set `GROQ_API_KEY` to a valid Groq key for real
answers, and start the stack:

```bash
docker compose up --build -d
```

The API is served through NGINX at `http://localhost:8000`. Scale the API
replicas without changing the published port:

```bash
docker compose up -d --scale api-gateway=2
docker compose up -d --scale api-gateway=4
```

For infrastructure tests without provider calls, set `USE_MOCK_LLM=true` in
`.env`. A request can also opt into mock generation using
`"use_mock_llm": true`.

To index the bundled policy PDFs, install the Python dependencies and run the
ingestion script after Qdrant is healthy:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python services/ingestion/ingest.py
```

## API and monitoring

- `GET /health` reports API process liveness.
- `GET /ready` reports readiness including Qdrant connectivity.
- `POST /api/v1/query` retrieves policy evidence and generates a grounded answer.
- `GET /docs` serves the API documentation.
- `GET /metrics` exposes Prometheus metrics (through NGINX).

Prometheus is available on port 9090, Grafana on port 3000, and Loki on port
3100. Grafana provisions the Prometheus and Loki data sources and the
PolicyPulse RAGOps dashboard. Prometheus evaluates the rules in
`monitoring/prometheus/alert_rules.yml`.

## Load testing

Install the optional load-test dependencies and run the Locust matrix:

```bash
pip install -r load_testing/requirements.txt
python load_testing/test_scalability.py
```

The runner benchmarks 1, 2, and 4 API replicas at 1, 10, 25, 50, and 100
concurrent users. Queries use mock generation to isolate infrastructure
throughput from Groq rate limits. CSV output is written to
`load_testing/results/`, including Locust HTML reports and sampled Docker
CPU/memory usage. The run duration and ramp rate can be configured with
`LOCUST_RUN_TIME` and `LOCUST_SPAWN_RATE`.

See [TECHNICAL_REPORT.md](TECHNICAL_REPORT.md) for recorded test results and
their limitations.
