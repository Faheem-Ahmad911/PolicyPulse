# PolicyPulse: Final Collaborative Engineering Execution Plan
## Scalable RAG System with RAGOps (2-Engineer Delivery Blueprint)

This document is the official, operational execution plan for **Member A** and **Member B**. It provides day-by-day deliverables, exact file ownership, interface contracts, and clear verification gates to avoid blockers and merge conflicts.

---

## 1. Team Roles & Direct File Ownership

To ensure zero conflicts in Git, file trees are strictly divided by primary owner:

```
PolicyPulse/
├── .env.example                                      [Shared / Agreed on Day 1]
├── docker-compose.yml                                [Member B Primary]
├── nginx/
│   └── nginx.conf                                    [Member B]
├── shared/                                           [Shared Contracts]
│   ├── __init__.py
│   └── schemas.py                                    [Shared / Agreed on Day 1]
├── services/
│   ├── api-gateway/                                  [Member B Primary]
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   ├── main.py
│   │   ├── middleware.py                             [Prometheus & Loki context]
│   │   └── routes/
│   │       ├── health.py
│   │       └── query.py
│   ├── ingestion/                                    [Member A Primary]
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   ├── parser.py                                 [PDF parser & cleaner]
│   │   ├── chunker.py                                [Token-based chunking]
│   │   ├── deduplicator.py                           [SHA-256 hash checks]
│   │   └── indexer.py                                [Qdrant batch upsert]
│   └── rag-engine/                                   [Member A Primary]
│       ├── __init__.py
│       ├── embedder.py                               [Sentence-transformers]
│       ├── retriever.py                              [Qdrant similarity search]
│       ├── generator.py                              [LLM prompt, citations, abstention]
│       └── mock_generator.py                         [Member B for load testing]
├── monitoring/                                       [Member B Primary]
│   ├── prometheus/
│   │   ├── prometheus.yml
│   │   └── alert_rules.yml                           [3 required alerts]
│   ├── loki/
│   │   └── loki-config.yml
│   ├── promtail/
│   │   └── promtail-config.yml
│   └── grafana/
│       ├── provisioning/
│       │   ├── datasources/datasources.yml
│       │   └── dashboards/dashboards.yml
│       └── dashboards/
│           └── ragops_dashboard.json                 [Pre-provisioned dashboard]
├── evaluation/                                       [Member A Primary]
│   ├── dataset/
│   │   └── evaluation_50_queries.json                [50 verified Q&As across 6 categories]
│   ├── evaluate_ragas.py                             [Automated Ragas pipeline]
│   └── run_experiments.py                           [Chunking & top-k ablation matrix]
├── load_testing/                                     [Member B Primary]
│   ├── locustfile.py                                 [Locust scenarios: 1, 10, 25, 50, 100 users]
│   ├── test_scalability.py                           [Runner script across 1, 2, 4 replicas]
│   └── results/                                      [CSV/HTML outputs & graphs]
└── tests/
    ├── test_ingestion.py                             [Member A]
    ├── test_query_api.py                             [Member B]
    └── test_fault_tolerance.py                       [Member B & Member A joint]
```

---

## 2. Core Shared Contracts (Frozen on Day 1)

Both team members must place these models in `shared/schemas.py`.

```python
from pydantic import BaseModel, Field
from typing import List, Optional, Dict

class Citation(BaseModel):
    document_id: str
    policy_name: str
    page: int
    section: Optional[str] = "General"
    snippet: str
    score: float

class QueryRequest(BaseModel):
    query: str
    policy_filter: Optional[str] = None
    top_k: int = Field(default=5, ge=1, le=20)
    use_mock_llm: bool = False  # Used during Locust load tests to bypass API rate caps

class QueryResponse(BaseModel):
    request_id: str
    query: str
    answer: str
    citations: List[Citation]
    abstained: bool
    stage_latencies: Dict[str, float]  # {"embedding_ms": 12.0, "retrieval_ms": 25.0, "llm_ms": 450.0, "total_ms": 487.0}
    timestamp: str

class IngestionStatus(BaseModel):
    document_id: str
    file_name: str
    total_chunks: int
    status: str
    doc_hash: str
```

---

## 3. Day-by-Day Sprint Execution Matrix

### Day 1: Project Scaffolding & Contract Freezing
- **Member A (AI/Data)**:
  1. Download UBL insurance policy PDFs (Motor, Travel, Home, Health) from `https://ublinsurers.com/media/policy-wordings`.
  2. Inspect document tables, headers, and footers.
  3. Validate embedding model: `BAAI/bge-small-en-v1.5` (or `all-MiniLM-L6-v2`).
- **Member B (Platform/Infra)**:
  1. Initialize repository structure and create `shared/schemas.py`.
  2. Setup root `.env.example` with standard defaults (Qdrant ports, model names, mock flags).
  3. Create baseline `docker-compose.yml` defining services: `qdrant`, `api-gateway`, `prometheus`, `grafana`.
- **Day 1 Verification Gate**: Both run `git clone` and `docker compose up qdrant` successfully.

---

### Day 2: Ingestion Engine & API Gateway Setup
- **Member A (AI/Data)**:
  1. Build `services/ingestion/parser.py` using PyMuPDF (`fitz`) to extract text while capturing metadata (doc ID, page, section).
  2. Build `services/ingestion/deduplicator.py`: Computes SHA-256 hashes of PDF files and chunks. Checks if already stored in Qdrant to avoid duplicate indexing.
  3. Build `services/ingestion/indexer.py`: Connects to Qdrant, creates collection (`ubl_policies`, 384 dimensions, cosine distance), and batch upserts embeddings + payloads.
- **Member B (Platform/Infra)**:
  1. Build `services/api-gateway/main.py` with FastAPI.
  2. Implement `/health` (probes Qdrant reachability) and `/ready`.
  3. Add Prometheus Middleware (`prometheus_client`) to track:
     - `http_requests_total`
     - `http_request_duration_seconds` (P50, P95, P99)
     - `stage_duration_seconds` (embedding, retrieval, LLM)
  4. Integrate `mock_generator.py` in API gateway so Member B can test full HTTP endpoints immediately without waiting for Member A's LLM code.
- **Day 2 Verification Gate**: Member A successfully indexes 1 PDF into Qdrant. Member B hits `POST /api/v1/query` and receives a mock response with Prometheus metrics exposed on `/metrics`.

---

### Day 3: End-to-End Query Integration & Centralized Logging
- **Member A (AI/Data)**:
  1. Build `services/rag-engine/retriever.py`: Vector search against Qdrant with score thresholding.
  2. Build `services/rag-engine/generator.py`: Prompt builder + LLM API client (Groq / Gemini) with:
     - Strict grounding: answers must come strictly from context.
     - Source citations returned with page number and snippet.
     - **Abstention logic**: If retrieved score is below threshold or info is missing, output: *"I cannot find sufficient information in the policy wording to answer your question."*
  3. Wire real RAG engine into `services/api-gateway/routes/query.py`.
- **Member B (Platform/Infra)**:
  1. Add **Loki** and **Promtail** to `docker-compose.yml`.
  2. Configure structured JSON logging middleware in FastAPI:
     `{"timestamp": "...", "request_id": "...", "service": "api-gateway", "duration_ms": 142, "retrieved_docs": ["motor_p3", "motor_p4"], "error": null}`.
  3. Configure Promtail to scrape Docker container logs and ship to Loki.
  4. Build Grafana pre-provisioned datasource for Loki and Prometheus.
- **Day 3 Verification Gate**: Run a real query (`"What risks are covered under the motor insurance policy?"`). It returns a cited answer, logs to Loki, and updates Prometheus counters in Grafana.

---

### Day 4: Horizontal Scaling, Ragas Dataset & Mock LLM
- **Member A (AI/Data)**:
  1. Curate the **50-Question Ground Truth Dataset** (`evaluation/dataset/evaluation_50_queries.json`):
     - Simple factual (15)
     - Complex & conditional (10)
     - Cross-document reasoning (10)
     - Exclusions and limitations (5)
     - Unanswerable (5) — tests abstention
     - Irrelevant (5) — tests abstention
  2. Build `evaluation/evaluate_ragas.py` using Ragas to measure:
     - Faithfulness
     - Answer Relevancy
     - Context Precision
     - Context Recall
     - Answer Correctness
- **Member B (Platform/Infra)**:
  1. Configure **NGINX** reverse proxy as load balancer (`nginx/nginx.conf`).
  2. Update `docker-compose.yml` to support scaling:
     `docker compose up --scale api-gateway=2` and `--scale api-gateway=4`.
  3. Build `load_testing/locustfile.py` with 5 scenarios:
     - Baseline (1 user)
     - Light (10 users)
     - Moderate (25 users)
     - High (50 users)
     - Peak (100 users)
  4. Ensure `use_mock_llm=True` is supported in load tests so external API rate limits do not artificially cap infrastructure throughput tests.
- **Day 4 Verification Gate**: Run `docker compose up --scale api-gateway=2 -d` and confirm NGINX distributes requests evenly across both replicas.

---

### Day 5: Experiments, Load Benchmarking & Fault Injection
- **Member A (AI/Data)**:
  1. Run the **Parameter Ablation Study** (`evaluation/run_experiments.py`):
     - Config A: Chunk size 256, Overlap 0%, Top-k 3
     - Config B: Chunk size 512, Overlap 10%, Top-k 5
     - Config C: Chunk size 1024, Overlap 20%, Top-k 10
  2. Generate comparative metrics table (Faithfulness, Relevancy, Precision, Recall, Latency) and export summary graphs.
- **Member B (Platform/Infra)**:
  1. Run Locust tests comparing **1 replica vs. 2 replicas vs. 4 replicas** across 1, 10, 25, 50, and 100 concurrent users.
  2. Collect RPS, P50/P95 latencies, and CPU/memory utilization curves.
  3. Execute **Fault-Tolerance Drills**:
     - Kill 1 API replica while under load $\rightarrow$ NGINX routes to remaining replicas without failure.
     - Ingest corrupt PDF $\rightarrow$ Pipeline logs error cleanly without crashing.
     - Re-upload duplicate PDF $\rightarrow$ Deduplication prevents re-indexing.
     - Query unanswerable question $\rightarrow$ Clean abstention returned.
  4. Verify **3 Grafana Alert Rules** fire as intended (High Latency, High Error Rate, Service Downtime).
- **Day 5 Verification Gate**: Both members review experiment tables, Locust scaling graphs, and alert firing logs.

---

### Day 6: Final Polish, Submission Package & Live Rehearsal
- **Member A (AI/Data)**:
  1. Document dataset statistics, chunking trade-offs, and Ragas quality findings.
  2. Write Evaluation & RAG quality section of the Technical Report.
  3. Check all 50 ground truth answers and verify sample queries from assignment PDF work flawlessly.
- **Member B (Platform/Infra)**:
  1. Write Architecture, Scalability Benchmarks, and Observability sections of the Technical Report.
  2. Provide clean `README.md` with:
     - Exact one-line command deployment: `docker compose up --build -d`
     - Live Grafana dashboard URL and Prometheus credentials
     - API docs (`/docs` endpoint)
  3. Test fresh clone deployment from scratch on a clean directory to guarantee reproducibility.
- **Day 6 Verification Gate**: Complete end-to-end rehearsal of the live demo.

---

## 4. Operational Checklist for Both Members

| Step | Task | Owner | Done? |
| :---: | :--- | :---: | :---: |
| 1 | Freeze Pydantic schemas in `shared/schemas.py` | Both | [ ] |
| 2 | Download UBL insurance PDFs & verify text readability | Member A | [ ] |
| 3 | Stand up Qdrant + FastAPI + Docker Compose skeleton | Member B | [ ] |
| 4 | Implement chunking, SHA-256 deduplication & Qdrant indexing | Member A | [ ] |
| 5 | Implement Prometheus metrics & Loki JSON logging middleware | Member B | [ ] |
| 6 | Implement vector retrieval, LLM prompt, citations & abstention | Member A | [ ] |
| 7 | Configure NGINX load balancer with `--scale api-gateway=2/4` | Member B | [ ] |
| 8 | Create 50-question evaluation dataset across 6 categories | Member A | [ ] |
| 9 | Implement Ragas automated evaluation & run 3 ablation configs | Member A | [ ] |
| 10 | Configure 3 Grafana alert rules & pre-provision dashboards | Member B | [ ] |
| 11 | Run Locust load tests for 1, 10, 25, 50, 100 users on 1, 2, 4 replicas | Member B | [ ] |
| 12 | Perform and record 6 fault-tolerance / reliability tests | Both | [ ] |
| 13 | Verify clean deployment via `docker compose up --build -d` | Both | [ ] |
| 14 | Finalize Technical Report & submission repository | Both | [ ] |
