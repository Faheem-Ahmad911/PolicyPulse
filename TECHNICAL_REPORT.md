# PolicyPulse Member B Technical Report

## Scope and setup

The local `main` branch was pulled before work began. The stack was built with
CPU-only PyTorch and run in mock-LLM mode; no Groq key was available or used.
The deployment uses NGINX in front of one to four FastAPI gateway replicas,
with Qdrant, Prometheus, Grafana, Loki, and Promtail.

## Load test

Locust ran all 15 combinations for 30 seconds each, with 1, 10, 25, 50, and
100 concurrent users against 1, 2, and 4 replicas. Requests explicitly enabled
mock generation, so these results measure the local HTTP/mock path, not Groq or
retrieval latency. The machine was shared with other active containers; treat
these short runs as directional rather than production capacity figures.

| API replicas | Users | Requests/s | p95 latency (ms) | Failures |
|---:|---:|---:|---:|---:|
| 1 | 1 | 3.5 | 170 | 0 |
| 1 | 10 | 35.3 | 160 | 0 |
| 1 | 25 | 82.2 | 200 | 0 |
| 1 | 50 | 124.0 | 400 | 0 |
| 1 | 100 | 180.0 | 540 | 0 |
| 2 | 1 | 3.7 | 170 | 0 |
| 2 | 10 | 34.8 | 170 | 0 |
| 2 | 25 | 84.1 | 190 | 0 |
| 2 | 50 | 131.8 | 340 | 0 |
| 2 | 100 | 166.3 | 540 | 0 |
| 4 | 1 | 3.6 | 160 | 0 |
| 4 | 10 | 35.3 | 160 | 0 |
| 4 | 25 | 86.1 | 160 | 0 |
| 4 | 50 | 164.6 | 170 | 0 |
| 4 | 100 | 262.1 | 270 | 0 |

At 100 users, one-second Docker samples recorded peak aggregate gateway CPU
usage of 86.2%, 68.2%, and 114.4% for 1, 2, and 4 replicas respectively;
peak aggregate gateway memory was approximately 384 MiB, 767 MiB, and
1,538 MiB. CPU is the sum of Docker's per-container percentages, and the
sampling is approximate.

Locust CSVs, HTML reports, and Docker resource samples are in
`load_testing/results/`.

## Reliability and monitoring checks

- An 80-request check reached all four NGINX upstreams evenly (20 requests per
  gateway).
- After stopping one gateway, all 40 follow-up requests succeeded through the
  remaining three replicas.
- Qdrant was restarted; `/ready` recovered and all 48 indexed points remained.
- A second ingestion indexed 0 new chunks and skipped 48 duplicates.
- The no-context generator returned the configured abstention response.
- All three Prometheus rules passed `promtool check rules` and were visible in
  Prometheus. The provisioned PolicyPulse RAGOps dashboard was visible in
  Grafana.

Five PDFs were present. Ingestion produced 48 chunks from 42 readable pages;
three PDFs yielded no readable pages, so their contents are not represented in
the current Qdrant collection.

## Ragas evaluation status

The `evaluation/` suite (`evaluation_50_queries.json`, `evaluate_ragas.py`, `run_experiments.py`) is included on `main` with automatic retry/backoff for Groq `429` rate limits and a `180s` NGINX `proxy_read_timeout`. Real Groq rate-limit behavior was observed (`429 Too Many Requests` under rapid 50-query bursts), confirming the need for backoff pacing during full 3-config ablation runs.
