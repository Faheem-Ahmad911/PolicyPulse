# PolicyPulse — Member B Execution Plan

## Overview
All `main` branch fixes for Qdrant 1.9.0 compatibility (`services/rag-engine/retriever.py`) and the active Groq model (`openai/gpt-oss-20b` in `services/rag-engine/generator.py`) are now merged and pushed.

Your remaining scope covers:
1. **Ragas Evaluation & Ablation Experiments** (`evaluation/`)
2. **NGINX Load Balancing & Scaling** (`nginx/`, `docker-compose.yml`)
3. **Grafana Dashboard & Prometheus Alerting** (`monitoring/`)
4. **Locust Load Testing** (`load_testing/`)
5. **Joint Fault-Tolerance Drills & Final Submission** (`tests/`, `README.md`, Technical Report)

---

## Prerequisites (Important for Ragas on Your Laptop)
The Ragas evaluation scripts **will not run** until you install the evaluation dependencies locally. Before running `evaluate_ragas.py` or `run_experiments.py`:

1. **Pull latest `main`**:
   ```powershell
   git checkout main
   git pull origin main
   ```
2. **Create/activate a Python virtual environment and install dependencies**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\pip.exe install -r evaluation\requirements.txt
   ```
3. **Verify `.env` configuration**:
   Ensure `.env` at the repo root has:
   ```env
   GROQ_API_KEY=<your-groq-api-key>
   GROQ_MODEL=openai/gpt-oss-20b
   ```
4. **Start the Docker stack & verify ingestion**:
   ```powershell
   docker compose up -d --build
   .\.venv\Scripts\python.exe services/ingestion/ingest.py
   ```
   *(Verify `ubl_insurance_policies` has 48 indexed chunks in Qdrant.)*

---

## Step 1: Run Ragas Evaluation & Ablation
1. **Run the 50-query Ragas evaluation**:
   ```powershell
   .\.venv\Scripts\python.exe evaluation/evaluate_ragas.py
   ```
2. **Run the Config A / B / C ablation experiments**:
   ```powershell
   .\.venv\Scripts\python.exe evaluation/run_experiments.py
   ```
3. **Collect metrics**:
   - Faithfulness, Answer Relevancy, Context Precision, Context Recall, Answer Correctness
   - Abstention Accuracy
   - End-to-end & per-stage Latency (`embedding_ms`, `retrieval_ms`, `llm_ms`, `total_ms`)

---

## Step 2: NGINX Load Balancer & Replica Scaling
1. Add `nginx/nginx.conf` to round-robin traffic across `api-gateway` replicas.
2. Update `docker-compose.yml` to route through NGINX and support:
   - `docker compose up -d --scale api-gateway=2`
   - `docker compose up -d --scale api-gateway=4`

---

## Step 3: Grafana Dashboard & Prometheus Alerts
1. Add `monitoring/prometheus/alert_rules.yml` with 3 alerts:
   - High latency
   - High error rate
   - Service unavailability
2. Provision a Grafana dashboard JSON in `monitoring/grafana/` visualizing request rate, error rate, stage latencies, and container health.

---

## Step 4: Locust Load Testing
1. Create `load_testing/locustfile.py`.
2. Benchmark **1, 10, 25, 50, and 100 concurrent users** across **1, 2, and 4 replicas** using `use_mock_llm=True` for infrastructure scaling.
3. Document real Groq LLM rate-limit behavior separately.

---

## Step 5: Joint Final Verification
1. Run fault-tolerance drills in `tests/` (replica failure, Qdrant restart, LLM timeout/retries, corrupt PDF ingestion, duplicate upload, abstention).
2. Update `README.md` and compile the Technical Report with Ragas tables and Locust graphs.
3. Verify a clean `docker compose up --build -d` from `main`.
