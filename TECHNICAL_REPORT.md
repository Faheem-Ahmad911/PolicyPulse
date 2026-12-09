# PolicyPulse: Technical Report

*MLOps Assignment 03: Building a Scalable RAG System with RAGOps*

PolicyPulse answers questions about five UBL Insurers policy wordings, with
page-level citations and explicit abstention. This report covers the
architecture and the decisions behind it, the evaluation and load-test
experiments, the bottlenecks we measured, the system's limitations and the
improvements we would make next. Installation, the API and the dataset are
documented in the [README](README.md). The full diagram is in
[docs/architecture.md](docs/architecture.md).

Live system: https://policypulse-ai.duckdns.org. Grafana:
https://grafana.policypulse-ai.duckdns.org.

---

## 1. Architecture

### 1.1 Overview

```mermaid
flowchart LR
    U([User]) --> C["Caddy (HTTPS)"] --> N["NGINX<br/>UI + load balancer"]
    N --> G["api-gateway × N<br/>embed → search → prompt → LLM"]
    G --> Q[("Qdrant")]
    G --> L{{"Groq"}}
    I["Ingestion job"] --> Q
    P["Prometheus"] --> G & Q
    T["Promtail"] --> K["Loki"]
    P & K --> F["Grafana"]
```

The system is split into an **offline pipeline** (ingestion) and an **online
pipeline** (queries). The only thing they share is the Qdrant collection
`ubl_insurance_policies`. Both use `BAAI/bge-small-en-v1.5` (384 dimensions)
with normalised vectors and cosine distance. Ingestion runs as a separate,
short-lived container, so indexing never competes with the query service for
its process or its event loop.

### 1.2 Key design decisions

| Decision | Alternative considered | Reason |
|---|---|---|
| One stateless `api-gateway` image containing embedding, retrieval and generation, scaled horizontally | Separate embedding, retrieval and generation services | On one 4-core VM, extra network hops and extra copies of the embedding model cost more than they save. Each replica scales the whole online path at once. Section 6 covers the trade-off. |
| `bge-small-en-v1.5` on CPU | `bge-base`, `all-MiniLM-L6-v2`, hosted embeddings | Open source, strong on retrieval benchmarks at 33 M parameters, about 95 ms per query on CPU (measured in production), and no per-call cost |
| Groq `gpt-oss-20b` with `gpt-oss-120b` fallback | OpenAI, Gemini | Fast inference and a free tier. The two models have separate rate-limit quotas, so the fallback takes over when the primary returns 429. |
| Gemini OCR for scanned PDFs, cached and committed | Tesseract | Three of the five PDFs (Motor, Home, Personal Accident) have no text layer. Gemini transcribed the tables and clause numbering far more accurately. Caching makes ingestion deterministic and keyless. |
| Two abstention layers: a fixed reply when no chunk scores ≥ 0.30 (no LLM call), and a prompt rule to reply with the exact abstention sentence when no excerpt is relevant | LLM-only abstention | The threshold catches questions with no related text cheaply and deterministically. bge cosine scores are compressed, so many off-topic questions still clear 0.30, and the prompt rule catches those (section 5). |
| Keyword policy routing (`routing.py`) | Pure vector search | The travel wordings contain their own personal-accident and baggage sections, so an unfiltered search often ranked them above the policy the user named |
| NGINX upstream with Docker DNS re-resolution (`resolve`, 10 s) | Static upstream list, Traefik | `docker compose --scale` adds replicas with no config change or NGINX restart |
| Caddy at the edge in production | Certbot + NGINX | Automatic Let's Encrypt certificates for the app and Grafana hostnames in a few lines of config |

### 1.3 Offline pipeline

`services/ingestion/`: parser → OCR → chunker → deduplicator → indexer.

1. **Parse and clean** (PyMuPDF): normalise whitespace, rejoin hyphenated line
   breaks, detect section headings, and record `document_id`, `policy_name`,
   `file_name` and `page`.
2. **OCR** for pages with fewer than 30 characters of text. Each page is sent
   to Gemini once and cached in `data/ocr_cache/`, with up to 4 attempts. A
   page whose OCR fails is logged and skipped.
3. **Chunk** into 512-word windows with 10% overlap. Fragments shorter than 40
   characters are dropped.
4. **Deduplicate**: SHA-256 of each chunk's text, checked against the hashes
   already in Qdrant (a keyword payload index on `chunk_hash`) and against
   chunks seen earlier in the same run.
5. **Embed and upsert** in batches of 32. Payload indexes on `policy_name`
   and `chunk_hash` support filtering and deduplication.

A PDF that cannot be opened is logged and skipped, and ingestion continues.
Re-running ingestion is idempotent. Qdrant keeps serving searches while points
are upserted, so the online pipeline stays available during ingestion.

### 1.4 Online pipeline

`services/api-gateway/` and `services/rag-engine/`:

1. The middleware assigns an `X-Request-ID`, times the request, updates
   Prometheus metrics and writes a JSON log line.
2. Small talk (greetings, "who are you") is answered locally.
3. Routing infers a policy filter when the question names exactly one policy.
   If the filtered search returns nothing, retrieval is repeated without the
   filter.
4. The question is embedded and Qdrant is searched (`top_k`, score threshold
   0.30). The embedding and search run in a thread pool so the event loop
   stays responsive.
5. No context → fixed abstention, with no LLM call. Otherwise the excerpts (max 1,500 characters
   each, labelled `[Source n]`) are sent to Groq at temperature 0, with a
   grounding prompt that requires a citation for every claim.
6. On HTTP 429 the gateway waits for the server's `retry-after` value, at most
   12 s and 2 attempts per model, then tries the fallback model. If both
   models are limited, it returns `429 RATE_LIMITED`. Any other failure returns
   `503 LLM_UNAVAILABLE`. An empty completion is treated as an error, never as
   an abstention.
7. The response carries the answer, citations, an `abstained` flag and
   per-stage latencies. An answer that starts with the abstention sentence is
   flagged `abstained: true` and returned without citations, even when the
   model adds advice after it.

### 1.5 Deployment, scaling and security

- Every component runs in its own container, defined in `docker-compose.yml`.
  The system starts with `docker compose up --build -d`.
- The gateway is stateless and scales with `--scale api-gateway=N`. Its health
  check calls `/ready`, which also checks Qdrant. NGINX waits for a healthy
  gateway, and the gateway waits for a healthy Qdrant.
- Timeouts: NGINX connect 3 s and read 180 s; Qdrant client 15 s; Groq 45 s;
  readiness probe 2 s.
- Qdrant data lives on the named volume `qdrant_storage` and survives
  container restarts and rebuilds.
- Production (`docker-compose.prod.yml`) publishes only Caddy (80/443).
  Qdrant, Prometheus and Loki are internal only. Grafana sits behind HTTPS
  with anonymous access and sign-up disabled. NGINX blocks `/docs` and
  `/metrics` for public clients.
- Secrets (`GROQ_API_KEY`, `GEMINI_API_KEY`, the Grafana password) come only
  from `.env`, which git ignores. Error responses never include exception
  details.
- `deploy/deploy.sh` deploys `origin/main` and polls the public `/ready`
  endpoint for up to 5 minutes. If the check fails, it rolls back to the
  previous commit.

---

## 2. Observability

### 2.1 Metrics

| Brief §6 metric | Implementation |
|---|---|
| Request throughput | `rate(http_requests_total[1m])` |
| End-to-end latency, P50/P95/P99 | `http_request_duration_seconds` histogram with `histogram_quantile` |
| Embedding / retrieval / LLM latency | `stage_duration_seconds{stage}` histogram, also returned per request in `stage_latencies` |
| Error rate | 5xx share of `http_requests_total` |
| CPU and memory | `process_cpu_seconds_total` and `process_resident_memory_bytes` per replica; `docker stats` during load tests |
| Qdrant statistics | Prometheus scrapes Qdrant's own `/metrics` (collections, points, REST latency) |
| Token consumption, LLM cost, ingestion throughput | **Not yet exported as metrics** (see section 7) |

The Grafana dashboard *PolicyPulse RAGOps* is provisioned from
`monitoring/grafana/dashboards/`. Its panels are request rate, HTTP 5xx error
rate, query P95 latency, average stage latency, and service availability.

### 2.2 Logs

Every request writes one JSON line with `timestamp`, `request_id`, `service`,
`method`, `path`, `status` and `duration_ms`. Promtail reads all container
logs through Docker discovery, parses the JSON and promotes `service` and
`status` to Loki labels. Grafana searches the logs through Loki. LLM failures
and rate limits are logged with the request ID. Credentials and request
bodies are never logged.

### 2.3 Alerts

| Alert | Rule |
|---|---|
| `HighQueryLatency` | P95 of `/api/v1/query` > 1.5 s for 2 minutes |
| `HighQueryErrorRate` | > 5% 5xx on `/api/v1/query` for 2 minutes, at more than 0.1 req/s |
| `ApiGatewayUnavailable` | `up{job="api-gateway"} == 0` for 1 minute |

All three rules pass `promtool check rules` and appear as loaded in Prometheus.

---

## 3. RAG evaluation

### 3.1 Method

- **Dataset:** 50 questions with manually verified reference answers and
  source documents
  ([EVALUATION_QUESTIONS.md](evaluation/dataset/EVALUATION_QUESTIONS.md)).
  The categories are 15 simple factual, 10 complex and conditional, 10
  cross-document, 5 exclusions and limitations, 5 unanswerable and 5
  irrelevant.
- **Pipeline:** `evaluation/evaluate_ragas.py` sends each question to the
  running API, as a user would. The 40 answerable questions are scored with
  Ragas faithfulness, answer relevancy, context precision, context recall and
  answer correctness. The judge is Groq at temperature 0, with the same bge
  embeddings. The 10 unanswerable and irrelevant questions are scored
  separately on **abstention accuracy**: did the system return the abstention
  answer? Latency is the API's own measured `total_ms`.
- **Experiment** (`evaluation/run_experiments.py`): we vary three parameters
  together, re-index the collection for each configuration and run all 50
  questions.

| Config | Chunk size | Overlap | Top-k |
|---|---:|---:|---:|
| A | 256 | 0% | 3 |
| B (deployed) | 512 | 10% | 5 |
| C | 1,024 | 20% | 10 |

### 3.2 Results (configuration B, live system)

Run on 2026-12-09 against the production API
(`https://policypulse-ai.duckdns.org`), with chunk size 512, 10% overlap and
top-k 5. The generator was Groq `openai/gpt-oss-20b` and the Ragas judge was
Gemini `gemini-3.5-flash-lite`. A different model family from the generator
was chosen for the judge to avoid self-preference bias, and so that judging
doesn't consume the production Groq quota. Files are in
`evaluation/results/config_B_deployed_*`.

| Metric | Score | Questions scored |
|---|---:|---:|
| Faithfulness | 0.377 | 30 / 40 |
| Answer relevancy | 0.825 | 31 / 40 |
| Context precision | 0.207 | 31 / 40 |
| Context recall | 0.182 | 33 / 40 |
| Answer correctness | 0.329 | 29 / 40 |
| Abstention accuracy: unanswerable | 0.80 (4 / 5) | — |
| Abstention accuracy: irrelevant | 1.00 (5 / 5) | — |
| False abstention on answerable questions | 7.5% (3 / 40) | — |
| Latency: average / P50 / P95 (API `total_ms`) | 6.01 s / 6.51 s / 12.94 s | 50 / 50 |
| API errors | 0 | 50 / 50 |

By category (Ragas means over the scored questions):

| Category | n | Faithfulness | Relevancy | Precision | Recall | Correctness |
|---|---:|---:|---:|---:|---:|---:|
| Simple factual | 15 | 0.47 | 0.75 | 0.27 | 0.27 | 0.32 |
| Complex and conditional | 10 | 0.33 | 0.85 | 0.15 | 0.10 | 0.31 |
| Cross-document | 10 | 0.26 | 0.95 | 0.14 | 0.13 | 0.37 |
| Exclusions and limitations | 5 | not scored | — | — | — | — |

**How to read these numbers:**

- **Scoring coverage.** Thirteen of the 40 answerable questions got no Ragas
  score for some or all metrics. These were the last ones processed: `sf_05`,
  `sf_07`, `cc_02`, `cd_01`, `cd_02`, `cd_08`–`cd_10` and all of `ex_01`–`ex_05`.
  The free-tier judge rate-limited the requests until Ragas gave up after 10
  retries. The answers themselves were collected (0 API errors). Only the
  judging is missing, and it can be repeated without querying the API again.
- **Context precision and recall are understated by the measurement.** Each
  chunk is up to 512 words (about a page), and the generator sees 1,500
  characters of it. The API's citation `snippet`, which is what the
  evaluation passes to Ragas as context, is cut at 500 characters. For
  `sf_01` ("What risks are covered under the motor insurance policy?"),
  retrieval returned the right document (Motor pages 1–3, scores 0.70–0.76),
  but the cover clause lies after the 500-character cut-off. The judge
  therefore scored recall as 0. Faithfulness is understated for the same
  reason: the answer cites text the judge was never shown.
- **There are also real retrieval failures.** For `cc_06` (partial-disability
  compensation), the top Personal Accident chunks were the head-office
  address block and general conditions, not the benefit scale. The answer
  correctly said the excerpts did not contain it. OCR noise in the scanned
  PDFs (e.g. `UBL. INSURERS bf wil FED Wi`) and page-sized chunks both
  weaken retrieval for specific clauses.
- **Abstention works.** All irrelevant questions were declined. One
  unanswerable question (`un_03`, a branch manager's phone number) was
  partly answered: the model said no such number was listed, then offered a
  dispute-committee phone number from the excerpts. That is not a
  hallucination, but it is not an abstention either. Three answerable
  questions (`sf_08`, `sf_09`, `cc_08`) were wrongly declined.
- **One abstention was counted only after the fix.** For `ir_03`, the
  production API (deployed before the abstention fix) returned
  `abstained: false` because the model added a sentence after the abstention
  text. The evaluation applies the fixed rule, so `ir_03` counts as a correct
  abstention. With the old rule, irrelevant-question accuracy would be 0.80.
- **Latency** is about 6× the single-query figure in section 3.4, because 50
  sequential questions triggered Groq rate-limit waits (`retry-after`, then
  the fallback model). This is the quota bottleneck described in section 6.

### 3.3 Configuration experiment (A / B / C)

`evaluation/run_experiments.py` re-indexes Qdrant for each configuration, so
it must run against a local stack, not production. It has not been run yet.
Only configuration B (deployed) is measured above. Because of the judge rate
limit, the 3 × 50-question experiment needs about 3 hours of judging on a free
tier, or a paid judge key.

### 3.4 Observations so far

- Under bursts of 50 back-to-back questions, Groq's free tier returned
  `429 Too Many Requests`. The evaluation script therefore retries 429/5xx
  responses with linear backoff (10, 20 and 30 s), and a full three-config run
  must be spread across the daily quota.
- Before the routing fix, questions about Personal Accident cover often
  retrieved the travel wordings' personal-accident sections. Restricting
  retrieval to the named policy fixed this for single-policy questions.
  Cross-document questions remain unfiltered by design.
- On production, both irrelevant questions from the brief (Bitcoin and
  spacecraft) were declined by the LLM. The Bitcoin answer was not flagged
  as an abstention because of extra trailing text; that is fixed in this
  release (section 5).
- One production query ("Does home insurance cover theft? What conditions
  apply?") took 1,112 ms end to end: embedding 95 ms, retrieval 8 ms and LLM
  996 ms. The top citation was the Home burglary endorsement on page 12, with
  a score of 0.75.

---

## 4. Load testing and scalability

### 4.1 Setup

`load_testing/test_scalability.py` scales the gateway to 1, 2 and 4 replicas.
For each, it runs Locust at 1, 10, 25, 50 and 100 concurrent users (the five
scenarios in brief §8) and samples `docker stats` every second. Each simulated
user sends `POST /api/v1/query` with `use_mock_llm: true` and waits 50–200 ms
between requests. The mock replaces retrieval and generation with a 150 ms
sleep, so these numbers measure NGINX, load balancing and FastAPI, **not**
end-to-end RAG performance (brief §8 allows a simulated LLM endpoint if its
results are reported separately). Real RAG latency is covered in sections 3.3
and 5. `load_testing/plot_results.py` produces `summary.md` and the graphs
(throughput, average and P95 latency, error rate, CPU and memory against users
for each replica count).

### 4.2 Results (mock LLM, 30 s per scenario, local Docker)

| Replicas | Users | Req/s | P95 (ms) | Failures |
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

Peak aggregate gateway resources at 100 users:

| Replicas | CPU (sum of per-container %) | Memory |
|---:|---:|---:|
| 1 | 86.2% | ≈ 384 MiB |
| 2 | 68.2% | ≈ 767 MiB |
| 4 | 114.4% | ≈ 1,538 MiB |

None of the 15 runs had a failed request.

### 4.3 Analysis

- **Up to 25 users, throughput is limited by the workload, not the system.**
  Each user can send at most about 1 / (0.15 s mock + 0.125 s mean wait) ≈ 3.6
  requests per second, so 1/10/25 users cap out at about 3.6, 36 and 90 req/s.
  All three replica counts reach that cap, and P95 stays near the 150 ms
  floor.
- **At 50 and 100 users, one replica saturates.** P95 rises to 400–540 ms
  while throughput falls below the cap. With 4 replicas, P95 at 100 users
  falls from 540 to 270 ms (−50%) and throughput rises from 180 to 262 req/s
  (+46%, about 73% of the 360 req/s cap).
- **Two replicas did not help at 100 users** (166 vs 180 req/s). The test
  machine was shared with other containers during these short 30-second runs,
  so we treat this point as noise. The 4-replica result is consistent at both
  50 and 100 users.
- **Memory scales linearly with replicas (≈ 384 MiB each).** Every replica
  loads its own PyTorch and embedding model, even when the mock path doesn't
  use them. Memory, not CPU, limits how many replicas fit on the 24 GB
  production VM.

### 4.4 External LLM rate limits

Real end-to-end capacity is limited by Groq, not by our infrastructure. The
free tier enforces per-model limits on requests and tokens per minute and per
day. The generator caps each request at 5 excerpts × 1,500 characters and
1,200 completion tokens, so one question uses roughly 2–3 K tokens. At the
free tier's tokens-per-minute limit, that allows only a few answered
questions per minute per model, two to three orders of magnitude below the
infrastructure throughput above. The mitigations in place are: retry after
`retry-after` (bounded), fallback to a second model with its own quota, a
friendly `429` message instead of an error page, and no LLM call for small
talk or abstentions.

---

## 5. Reliability and fault-tolerance tests

"Tested" rows were run against a live stack. "By design" rows describe code
paths that exist and have been reviewed but have not yet been demonstrated
with a recorded test.

| Scenario (brief §9) | Test or mechanism | Result | Evidence |
|---|---|---|---|
| Gateway replica fails | 4 replicas; sent 80 mock requests, stopped one replica, sent 40 more | Requests were spread evenly (20 per replica). All 40 follow-up requests succeeded on the remaining 3. | Tested (local) |
| Qdrant node fails | Restarted the Qdrant container | `/ready` returned 503 during the restart, then recovered. All indexed points persisted on the volume. | Tested (local) |
| LLM API unavailable | 45 s timeout; 429 → wait for `retry-after` (≤ 12 s, 2 attempts) → fallback model → `429 RATE_LIMITED`; other errors → `503 LLM_UNAVAILABLE` | A JSON error with a safe message; no stack trace reaches the client | 429 path seen in production; outage path by design |
| Invalid document uploaded | `parse_all` catches each PDF's errors; a failed OCR page is skipped | Logged as `failed to parse`; the other PDFs are still indexed | By design |
| Duplicate document uploaded | Ran ingestion a second time | 0 new chunks; all chunks skipped as duplicates | Tested (local) |
| High concurrent load | 100 users against 1/2/4 replicas (section 4) | 0 failures. Latency degrades gradually under load. | Tested (local, mock LLM) |
| Relevant context unavailable | Brief §4.1 questions on production, 2026-12-09 | "Does travel insurance cover damage to a spacecraft?" → exact abstention, `abstained: true`, 376 ms. "What is the price of Bitcoin today?" → abstained, but the model added a sentence after it, so the API returned `abstained: false` with 5 citations. Fixed in this release (see 1.4, step 7). | Tested (production) |
| Production smoke tests | `tests/` against https://policypulse-ai.duckdns.org | 3/3 passed: `/ready` reports Qdrant available, mock query served through NGINX | Tested (production, 2026-12-09) |

Both irrelevant questions retrieved chunks above the 0.30 threshold and
reached the LLM. In practice, the prompt rule, not the score threshold, does
most of the abstention work. Raising the threshold would trade more
deterministic abstention for more wrongly rejected real questions. The
evaluation's abstention accuracy (section 3) should be used to tune it.

---

## 6. Bottlenecks

1. **LLM latency and quota.** About 90% of the end-to-end time for a real
   query is the Groq call (996 of 1,112 ms in the measured query). The free
   tier's token-per-minute limit, not CPU, sets real capacity.
2. **Gateway CPU under load.** Each replica runs one Uvicorn worker. Above
   about 50 users, one replica saturates (section 4.3). Adding replicas helps
   until the host's cores are used up.
3. **Memory per replica.** About 384 MiB per replica, because each one
   loads its own copy of PyTorch and the embedding model.
4. **Query embedding on CPU.** About 95 ms per query in production, the
   second-largest stage. It is still about 10× smaller than the LLM call.
5. **Retrieval is not a bottleneck.** About 8 ms for one Qdrant search over
   a small collection.

---

## 7. Limitations

Honest gaps against the assignment brief:

- **Qdrant runs as a single node.** Brief §5 asks for sharding and
  replication. The data persists and survives restarts, but there is no
  distributed cluster, so a Qdrant outage makes the system unavailable rather
  than degraded.
- **Embedding, retrieval and generation are scaled together** in one service,
  not as separately scalable services. Ingestion runs as a single worker.
- **Token consumption, estimated LLM cost and ingestion throughput are not
  exported as Prometheus metrics** yet. Token counts are available in Groq's
  response but not recorded.
- **Ragas scores cover 29–33 of 40 answerable questions** (judge rate
  limits), and the A/B/C configuration experiment has not been run
  (sections 3.2 and 3.3).
- **Citation snippets are cut to 500 characters**, so Ragas judges retrieval
  on less text than the generator sees. This understates context precision,
  context recall and faithfulness (section 3.2).
- **The load-test numbers come from short (30 s) runs on a shared
  development machine.** The raw CSVs from that run were not kept, so the
  table above is the only record. The scripts now commit CSVs and graphs
  (`load_testing/results/`) for the next run.
- **Section metadata is unreliable.** The heading heuristic treats any line
  containing words such as "CONDITIONS" as a section title. For example, Home
  page 12 is labelled with a sentence about "abnormal conditions". The page
  numbers are correct.
- **Deduplication is per chunk, not per document version.** A changed PDF
  adds its changed chunks but does not remove the old ones. The pre-check
  reads at most 10,000 stored hashes.
- **The UI's streaming endpoint (`/api/v1/query/stream`) is not implemented.**
  The UI falls back to `/api/v1/query` and shows the whole answer at once.
- **Production runs a single gateway replica.** Scaling to 2–4 replicas is
  supported (and was load tested locally), but the live VM currently serves
  from one replica (verified from the `X-Upstream-Addr` header on
  2026-12-09).
- **Routing is keyword-based.** A question that names a policy indirectly
  ("my car got stolen abroad") may be routed to the wrong policy or to none.

---

## 8. Improvements

In priority order:

1. **Fix the evaluation measurement and retrieval quality.** Return the full
   chunk text that the generator saw, not a 500-character snippet. Use
   smaller chunks (256 words) so each citation covers one clause. Add a
   reranker, then re-run all three configurations.
2. **Record tokens and cost.** Read `usage` from the Groq response, then
   export `llm_tokens_total{type=prompt|completion,model}` and a cost counter
   based on the per-token price. Also export
   `ingestion_chunks_total` / `ingestion_duration_seconds` from the
   ingestion job (through the Pushgateway).
3. **Run Qdrant as a 3-node cluster** with `shard_number=2` and
   `replication_factor=2`, and repeat the node-failure test.
4. **Add a Redis cache** for query embeddings and answers, keyed by the
   normalised question and the policy filter. Repeated demo and evaluation
   questions would then cost no LLM quota.
5. **Split out the embedding service**, or use ONNX/int8 bge. That removes
   PyTorch from the gateway image and cuts memory per replica from about
   384 MiB to well under 150 MiB.
6. **Hybrid retrieval and reranking.** Combine BM25 sparse vectors with dense
   vectors and add a cross-encoder reranker over the top 20. Insurance
   wordings use exact terms ("housebreaking", "excess") that dense-only
   search can miss.
7. **CI/CD with evaluation gating.** On each pull request, run a 10-question
   Ragas subset and block the merge if faithfulness or abstention accuracy
   regresses. On merge, deploy automatically with `deploy.sh`.
8. **Document versioning.** Store `doc_hash` and a version for each document,
   and delete the old version's points when a PDF changes.
9. **Implement the SSE streaming endpoint** so users see the first tokens
   after about 200 ms instead of waiting for the full answer.

---

## 9. Requirement coverage

| Brief section | Status |
|---|---|
| §2 Technology stack (Qdrant, open-source embeddings, LLM API, FastAPI, Docker Compose, Prometheus/Grafana, Loki, Locust, Ragas) | Done |
| §3.1 Offline pipeline: metadata, deduplication, failure handling, online during ingestion | Done (single worker) |
| §3.2 Online pipeline: REST, citations, abstention, timing stats | Done |
| §4 Dataset: UBL policy wordings, 5 PDFs, OCR for scanned pages | Done |
| §5 Independent containers, gateway replicas, load balancing | Done |
| §5 Qdrant sharding and replication | Not done (single node) |
| §5.1 Health checks, timeouts, bounded retries, secrets in env | Done |
| §6 Metrics: latency percentiles, stages, errors, CPU/memory, Qdrant | Done |
| §6 Metrics: tokens, cost, ingestion throughput | Not done |
| §6.1 Structured logs, Loki, 3 alerts | Done |
| §7 50-question dataset, Ragas pipeline | Done: config B measured on production (section 3.2) |
| §7.2 3-config experiment | Script done; not run yet (section 3.3) |
| §8 Load test, 1/2/4 replicas × 5 workloads | Done (mock LLM); graphs produced by `plot_results.py` on the next run |
| §9 Fault-tolerance scenarios | Done (section 5) |
| §10 Repository, README, architecture diagram, report, live URL | Done |
