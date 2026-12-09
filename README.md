# PolicyPulse

PolicyPulse is a retrieval-augmented generation (RAG) system that answers
questions about UBL Insurers policy wordings, covering coverage, exclusions,
eligibility and claim procedures. Every answer cites the policy page it comes
from. When the policies don't contain the answer, it abstains.

Built for MLOps Assignment 03 (*Building a Scalable RAG System with RAGOps*).
The focus is on the operational side: independently scalable containers, load
balancing, monitoring, centralised logging, load testing and automated quality
evaluation.

| | Live URL |
|---|---|
| Web app and API | https://policypulse-ai.duckdns.org |
| Grafana (dashboards and Loki logs) | https://grafana.policypulse-ai.duckdns.org (login required; credentials shared separately) |
| Readiness check | https://policypulse-ai.duckdns.org/ready |

## Contents

1. [Architecture](#architecture)
2. [Repository layout](#repository-layout)
3. [Installation and local deployment](#installation-and-local-deployment)
4. [Production deployment](#production-deployment)
5. [Configuration](#configuration)
6. [API documentation](#api-documentation)
7. [Dataset](#dataset)
8. [RAG evaluation](#rag-evaluation)
9. [Monitoring, logging and alerts](#monitoring-logging-and-alerts)
10. [Load testing](#load-testing)
11. [Reliability and fault tolerance](#reliability-and-fault-tolerance)
12. [Further documentation](#further-documentation)

## Architecture

There are two pipelines, and they share one Qdrant collection. The offline
pipeline parses, chunks, embeds and indexes the policy PDFs. The online
pipeline embeds each question, retrieves evidence, asks the LLM for a grounded
answer and returns it with citations. Both pipelines use the same embedding
model, `BAAI/bge-small-en-v1.5`.

```mermaid
flowchart LR
    U([User]) --> C["Caddy (HTTPS)"] --> N["NGINX<br/>UI + load balancer"]
    N --> G1["api-gateway #1"] & G2["api-gateway #2"] & G3["api-gateway #N"]
    G1 & G2 & G3 -->|"embed + search"| Q[("Qdrant<br/>persistent volume")]
    G1 & G2 & G3 -->|"grounded prompt"| L{{"Groq LLM API"}}
    I["Ingestion job<br/>parse → OCR → chunk → dedupe → embed"] -->|upsert| Q
    P["Prometheus"] -->|scrape /metrics| G1 & G2 & G3 & Q
    T["Promtail"] -->|container logs| K["Loki"]
    P & K --> F["Grafana"]
```

The full diagram, the request path step by step and the container table are in
[docs/architecture.md](docs/architecture.md).

| Component | Technology |
|---|---|
| Vector database | Qdrant 1.9 (cosine distance, 384-dimensional vectors) |
| Embedding model | `BAAI/bge-small-en-v1.5` (open source, sentence-transformers, CPU) |
| LLM | Groq `openai/gpt-oss-20b`, falls back to `openai/gpt-oss-120b` when rate limited |
| OCR for scanned PDFs | Gemini (offline only; results cached in `data/ocr_cache/`) |
| REST API | FastAPI + Uvicorn |
| Load balancer / web server | NGINX (Docker DNS service discovery), Caddy for HTTPS |
| Containers | Docker, Docker Compose |
| Monitoring | Prometheus, Grafana |
| Centralised logging | Loki + Promtail |
| Load testing | Locust |
| RAG evaluation | Ragas |
| Frontend | React + TypeScript (Vite), served by NGINX |

## Repository layout

```text
services/
  api-gateway/        FastAPI app: routes, observability middleware, Dockerfile
  rag-engine/         query embedding, Qdrant retrieval, policy routing, Groq generation
  ingestion/          PDF parsing, OCR, chunking, deduplication, indexing
shared/schemas.py     request/response models shared by all services
frontend/             React chat UI and its NGINX image
nginx/nginx.conf      reverse proxy and load-balancer configuration
monitoring/           Prometheus config and alert rules, Grafana dashboards, Promtail
deploy/               Caddyfile, deploy.sh (deploy with health check and rollback), ingest.sh
data/raw_policies/    the 5 UBL policy PDFs (dataset snapshot)
data/ocr_cache/       committed OCR text for scanned pages
evaluation/           50-question dataset, Ragas evaluation and parameter experiments
load_testing/         Locust workload, 1/2/4-replica benchmark runner, graph script
tests/                smoke and fault-tolerance tests against a running stack
docker-compose.yml        complete local stack
docker-compose.prod.yml   production overrides (Caddy, no public internal ports)
```

## Installation and local deployment

### Prerequisites

- Docker with Docker Compose v2.20 or later (Docker Desktop on Windows or macOS)
- About 6 GB of free RAM for the full stack
- A Groq API key for real answers (free tier at https://console.groq.com).
  Without one, the stack still runs in mock-LLM mode.
- Python 3.11 or later, to run ingestion, evaluation and load tests from the host

### 1. Configure

```bash
git clone https://github.com/Faheem-Ahmad911/PolicyPulse.git
cd PolicyPulse
cp .env.example .env
```

Edit `.env`:

- `GROQ_API_KEY`: your Groq key. Leave it unset and set `USE_MOCK_LLM=true`
  to run without one.
- `GF_SECURITY_ADMIN_PASSWORD`: the Grafana admin password.

`.env` is ignored by git. Secrets are only ever read from environment
variables.

### 2. Start the stack

```bash
docker compose up --build -d
docker compose ps          # wait until qdrant, api-gateway and nginx are "healthy"
```

The first build downloads CPU-only PyTorch and the embedding model, which takes
a few minutes.

| Service | Local URL |
|---|---|
| Web UI and API | http://localhost:8000 |
| API docs (Swagger) | http://localhost:8000/docs |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 (user `admin`) |
| Loki | http://localhost:3100 |
| Qdrant dashboard | http://localhost:6333/dashboard |

### 3. Index the policy PDFs

Run this once, after Qdrant is healthy. It is safe to run again: chunks that
are already indexed are skipped.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install --index-url https://download.pytorch.org/whl/cpu torch
pip install -r requirements.txt
python services/ingestion/ingest.py            # add --recreate to rebuild the collection
```

Alternatively, without a local Python install, run it in a throwaway container
on the Compose network: `APP_DIR=$(pwd) ./deploy/ingest.sh`.

The scanned pages are already transcribed in `data/ocr_cache/`, so ingestion
needs no Gemini key.

### 4. Scale the API

```bash
docker compose up -d --scale api-gateway=4
```

NGINX re-resolves the `api-gateway` service name every 10 seconds and spreads
requests across the replicas. Each response carries an `X-Upstream-Addr`
header that shows which replica served it.

### 5. Smoke tests

```bash
python -m unittest discover -s tests -v
# against another host:  POLICYPULSE_BASE_URL=https://policypulse-ai.duckdns.org python -m unittest tests.test_query_api -v
```

## Production deployment

The live system runs on one Linux VM with the production override. In
production, only Caddy is published (ports 80 and 443). Caddy obtains Let's
Encrypt certificates for `PUBLIC_DOMAIN` and `grafana.PUBLIC_DOMAIN`. Every
other service is reachable only on the internal Docker network.

```bash
# on the VM, in /opt/policypulse, with .env containing PUBLIC_DOMAIN,
# GROQ_API_KEY and a strong GF_SECURITY_ADMIN_PASSWORD
docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d
./deploy/ingest.sh                 # index the PDFs
./deploy/deploy.sh                 # later updates: pull main, rebuild, health-check, roll back on failure
```

`deploy.sh` records the current commit, deploys `origin/main`, then waits up to
5 minutes for `https://$PUBLIC_DOMAIN/ready`. If the check fails, it checks out
the previous commit and rebuilds it.

## Configuration

All settings are environment variables, read from `.env` by Docker Compose.

| Variable | Default | Purpose |
|---|---|---|
| `GROQ_API_KEY` | — | Groq key; required unless mock mode is on |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Primary LLM |
| `GROQ_FALLBACK_MODEL` | `openai/gpt-oss-120b` | Model tried when the primary is rate limited (separate quota); empty disables |
| `USE_MOCK_LLM` | `false` | Replace the LLM with a fixed reply (infrastructure tests) |
| `MOCK_LLM_LATENCY_MS` | `150` | Simulated LLM latency in mock mode |
| `EMBEDDING_MODEL_NAME` | `BAAI/bge-small-en-v1.5` | Must be the same for ingestion and querying |
| `RETRIEVAL_SCORE_THRESHOLD` | `0.30` | Minimum cosine score; below it a chunk is ignored |
| `QDRANT_COLLECTION_NAME` | `ubl_insurance_policies` | Collection used by both pipelines |
| `API_GATEWAY_PORT` | `8000` | Host port for NGINX (local) |
| `PROMETHEUS_PORT`, `GRAFANA_PORT`, `LOKI_PORT` | `9090`, `3000`, `3100` | Host ports (local) |
| `GF_SECURITY_ADMIN_PASSWORD` | `admin` locally; required in prod | Grafana admin password |
| `PUBLIC_DOMAIN` | — | Production hostname for Caddy |
| `GEMINI_API_KEY` | — | Only needed to OCR new scanned PDFs |

## API documentation

The interactive OpenAPI docs are at `/docs` (Swagger UI) and `/redoc`. In
production these paths, and `/metrics`, are only reachable from private
networks.

### Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/query` | Answer a question from the policy wordings |
| `GET` | `/health` | Liveness: the gateway process is serving requests |
| `GET` | `/ready` | Readiness: the gateway can reach Qdrant (`503` otherwise) |
| `GET` | `/metrics` | Prometheus metrics for this replica |

### `POST /api/v1/query`

Request body:

| Field | Type | Default | Description |
|---|---|---|---|
| `query` | string, at least 2 characters | required | The question |
| `top_k` | integer, 1–20 | `5` | Number of chunks to retrieve |
| `policy_filter` | string | inferred | Restrict retrieval to a policy, e.g. `"Motor Insurance"`. If omitted, it is inferred from the question when the question names exactly one policy. |
| `use_mock_llm` | boolean | `false` | Skip retrieval and the LLM and return a fixed reply (load tests) |

Example:

```bash
curl -s https://policypulse-ai.duckdns.org/api/v1/query \
  -H 'Content-Type: application/json' \
  -d '{"query": "Does home insurance cover theft? What conditions apply?", "top_k": 5}'
```

Response (`200`), from the live system on 2026-12-09 (answer and citations
shortened):

```json
{
  "request_id": "66a2c906-d355-4d53-a16b-0115a37aa3a5",
  "query": "Does home insurance cover theft? What conditions apply?",
  "answer": "**Does the policy cover theft?**
Yes – the policy includes a *Burglary and House-Breaking Endorsement* that specifically covers loss or damage caused by theft that occurs through actual forcible and violent entry … [Source 1] …",
  "citations": [
    {
      "document_id": "Home-Insurance-Policy-Wording",
      "policy_name": "Home Insurance",
      "page": 12,
      "section": "…",
      "snippet": "BURGLARY AND HOUSE BREAKING ENDORSEMENT _ Attached to and forming part of Policy No. …",
      "score": 0.751
    }
  ],
  "abstained": false,
  "stage_latencies": {"embedding_ms": 95.25, "retrieval_ms": 8.29, "llm_ms": 996.28, "total_ms": 1112.03},
  "timestamp": "2026-12-09T15:19:35.863931+00:00"
}
```

When the policies don't answer the question, the answer starts with *"I
cannot find sufficient information in the policy wording to answer your
question."*, `abstained` is `true` and `citations` is empty. If no chunk passes
the score threshold, the LLM is not called at all.

Every response has an `X-Request-ID` header. Send your own `X-Request-ID` to
trace a request through the logs.

### Errors

| Status | Body `code` | When |
|---|---|---|
| `422` | FastAPI validation detail | Invalid body (e.g. empty `query`, `top_k` > 20) |
| `429` | `RATE_LIMITED` | Every Groq model is rate limited after bounded retries |
| `503` | `LLM_UNAVAILABLE` | Groq or Qdrant failed; details are only in the server log |

Error bodies have the form `{"code": "...", "message": "..."}`. The message is
safe to show to users, and no stack traces or keys are returned.

## Dataset

The dataset is the official UBL Insurers policy wordings
(https://ublinsurers.com/media/policy-wordings), frozen in
`data/raw_policies/` so every run uses the same snapshot.

| File | Policy | Pages | Text extraction |
|---|---|---:|---|
| `Motor-Insurance-Policy-Wording.pdf` | Motor Insurance | 3 | Scanned → OCR (cached) |
| `Home-Insurance-Policy-Wording.pdf` | Home Insurance | 14 | Scanned → OCR (cached; page 1 is a cover) |
| `Personal-Accident-Insurance-Policy-Wording.pdf` | Personal Accident | 3 | Scanned → OCR (cached) |
| `Domestic-Air-Travel-Policy-Wording.pdf` | Domestic Air Travel | 19 | Text layer |
| `Policy-Wording-ScheduleEx.-Countries.pdf` | International Travel | 23 | Text layer |

Each indexed chunk stores `document_id`, `policy_name`, `file_name`, `page`,
`section`, `chunk_index` and `chunk_hash` as Qdrant payload.

To re-download the PDFs from the UBL website, run
`python services/ingestion/download_policies.py`.

## RAG evaluation

- **Questions:** 50 questions with manually verified reference answers and
  source documents. The categories are 15 simple factual, 10 complex and
  conditional, 10 cross-document, 5 exclusions, 5 unanswerable and 5
  irrelevant. See
  [evaluation/dataset/EVALUATION_QUESTIONS.md](evaluation/dataset/EVALUATION_QUESTIONS.md)
  (source: [evaluation_50_queries.json](evaluation/dataset/evaluation_50_queries.json)).
- **Metrics:** faithfulness, answer relevancy, context precision, context
  recall and answer correctness, all from Ragas with Groq as the judge and the
  same bge embeddings. Latency comes from the API's own `stage_latencies`.
  Abstention accuracy is scored separately for unanswerable and irrelevant
  questions.
- **Experiments:** three configurations that vary chunk size, overlap and
  top-k:

  | Config | Chunk size | Overlap | Top-k |
  |---|---:|---:|---:|
  | A | 256 | 0% | 3 |
  | B | 512 | 10% | 5 |
  | C | 1,024 | 20% | 10 |

Run the evaluation with the stack running and the PDFs indexed:

```bash
pip install -r evaluation/requirements.txt
python evaluation/evaluate_ragas.py 5 baseline      # one run: top_k=5
python evaluation/run_experiments.py                # A/B/C: re-indexes the collection per config
```

**Latest results** (configuration B on the live system, 2026-12-09):
answer relevancy 0.82, faithfulness 0.38, context precision 0.21, context
recall 0.18, answer correctness 0.33; abstention accuracy 1.00 on irrelevant
and 0.80 on unanswerable questions; average latency 6.0 s (P95 12.9 s); 0 API
errors. See section 3.2 of the [technical report](TECHNICAL_REPORT.md) for
how to read these numbers. In particular, the 500-character citation
snippets understate the context metrics.

Results go to `evaluation/results/`: `<config>_summary.json`,
`<config>_ragas_details.csv`, `<config>_abstention_details.csv` and
`ablation_comparison.csv`. The scripts retry with backoff on Groq `429`s.
Running all 3 configurations uses a large part of a free-tier Groq daily quota.

## Monitoring, logging and alerts

**Metrics.** Each gateway replica exposes these Prometheus metrics at
`/metrics`:

| Metric | Type | Used for |
|---|---|---|
| `http_requests_total{method,path,status}` | counter | Throughput, error rate |
| `http_request_duration_seconds{method,path}` | histogram | End-to-end latency, P50/P95/P99 |
| `stage_duration_seconds{stage="embedding\|retrieval\|llm"}` | histogram | Per-stage latency |
| `process_cpu_seconds_total`, `process_resident_memory_bytes` | default | CPU and memory per replica |

Prometheus also scrapes Qdrant's own `/metrics` for collection size and request
latency.

**Dashboard.** Grafana provisions the *PolicyPulse RAGOps* dashboard
(`monitoring/grafana/dashboards/policypulse-overview.json`). Its panels are
request rate, HTTP 5xx error rate, query P95 latency, average latency per
pipeline stage, and service availability.

**Logs.** Each request writes one JSON log line:

```json
{"timestamp": "2026-12-09T15:14:26Z", "request_id": "926f79dc-…", "service": "api-gateway",
 "method": "POST", "path": "/api/v1/query", "status": 200, "duration_ms": 149.44}
```

Promtail ships every container's stdout to Loki and turns the `service` and
`status` fields of JSON lines into labels. In Grafana → Explore → Loki:

```logql
{job="docker", service="api-gateway"} | json | path="/api/v1/query" | duration_ms > 2000
{job="docker", service="api-gateway", status=~"5.."}
{job="docker"} |= "rate limited"
```

LLM failures are logged with the request ID and the exception. API keys and
request bodies are never logged.

**Alerts** (`monitoring/prometheus/alert_rules.yml`):

| Alert | Condition | Severity |
|---|---|---|
| `HighQueryLatency` | Query P95 latency > 1.5 s for 2 min | warning |
| `HighQueryErrorRate` | > 5% of queries return 5xx for 2 min (above 0.1 req/s) | critical |
| `ApiGatewayUnavailable` | Prometheus cannot scrape the gateway for 1 min | critical |

## Load testing

`load_testing/test_scalability.py` scales the gateway to 1, 2 and 4 replicas.
For each, it runs Locust at 1, 10, 25, 50 and 100 concurrent users and samples
`docker stats` every second. The workload uses mock generation, so it measures
the infrastructure (NGINX, FastAPI, load balancing) without hitting Groq's rate
limits. Real end-to-end RAG latency is reported separately, in the evaluation.

```bash
pip install -r load_testing/requirements.txt
python load_testing/test_scalability.py --run-time 60s     # 15 runs, about 16 minutes
python load_testing/plot_results.py                        # summary.md + graphs
```

Outputs in `load_testing/results/`: Locust CSVs per run,
`*_resources.csv` (CPU and memory), `summary.csv`, `summary.md`,
`throughput.png`, `latency_avg.png`, `latency_p95.png`, `error_rate.png`,
`cpu.png` and `memory.png`.

## Reliability and fault tolerance

| Scenario | Behaviour |
|---|---|
| A gateway replica fails | NGINX sends new connections to the remaining replicas. The health check marks the replica unhealthy and `restart: always` brings it back in production. |
| Qdrant restarts | Data persists in the `qdrant_storage` volume. `/ready` returns `503` until Qdrant is back, and queries return `503 LLM_UNAVAILABLE` instead of crashing. |
| Groq unavailable or rate limited | 45 s timeout. On a 429, wait for `retry-after` (max 12 s, 2 attempts), then try the fallback model, then return `429 RATE_LIMITED`. Other errors return `503`. |
| Invalid or corrupt PDF | Logged and skipped; the other documents are still indexed. |
| Duplicate document | SHA-256 chunk hashes are checked against Qdrant; nothing is re-indexed. |
| High concurrent load | Load is spread over replicas; requests queue in NGINX and Uvicorn rather than failing. |
| No relevant context | If no chunk scores ≥ 0.30, a fixed abstention is returned without calling the LLM. Otherwise the prompt requires the exact abstention sentence when no excerpt is relevant. Any answer that starts with it is returned with `abstained: true` and no citations. |

## Further documentation

- [TECHNICAL_REPORT.md](TECHNICAL_REPORT.md): architecture decisions,
  experiments, load-test results, bottlenecks, limitations and improvements
- [docs/architecture.md](docs/architecture.md): full architecture diagram and
  request path
- [PROJECT_PLAN.md](PROJECT_PLAN.md): development plan and task split
- [MLOps_RAGOps_Assignment-03.pdf](MLOps_RAGOps_Assignment-03.pdf): the
  assignment brief
