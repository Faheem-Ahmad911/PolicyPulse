# PolicyPulse: Development and Deployment Plan

> **Goal:** a complete insurance-policy RAG assistant that anyone can use on a public HTTPS URL:
> a polished chat UI, grounded answers with page-level citations, document upload, and live monitoring,
> deployed with one command and updated automatically on every merge to `main`.
>
> **Team:** Member A (RAG backend and data) · Member B (UI and deployment)
> **Timeline:** 14 days, Mon 7 Dec to Sun 20 Dec 2026
> **This file replaces** `final_development_plan.md` and `MEMBER_B_PLAN.md`.

---

## Contents
1. [Where we are today](#1-where-we-are-today)
2. [What we are building](#2-what-we-are-building)
3. [Technology decisions](#3-technology-decisions)
4. [File ownership](#4-file-ownership)
5. [API contract (agree on Day 1)](#5-api-contract-agree-on-day-1)
6. [Member A tasks](#6-member-a-rag-backend-and-data)
7. [Member B tasks](#7-member-b-ui-and-deployment)
8. [Shared tasks](#8-shared-tasks)
9. [Timeline](#9-timeline)
10. [Git workflow](#10-git-workflow)
11. [Development to deployment pipeline](#11-development-to-deployment-pipeline)
12. [Production deployment runbook](#12-production-deployment-runbook)
13. [Assignment checklist](#13-assignment-checklist)
14. [Risks](#14-risks)
15. [Definition of done](#15-definition-of-done)

---

## 1. Where we are today

| Area | Status |
|---|---|
| Ingestion (parse, chunk, dedupe, index into Qdrant) | ✅ Works. OCR via Gemini added, with a cache in `data/ocr_cache/` |
| OCR coverage | ⚠️ 15 of 20 scanned pages. **Missing:** Home p1 and p12 (burglary/theft), Motor p2 and p3 (exceptions and conditions), Personal Accident p2. Gemini refuses them (`RECITATION`) |
| Query API (`POST /api/v1/query`) | ✅ Retrieval, Groq answer, citations, abstention. ❌ No streaming, no LLM retries, raw exception text in errors |
| NGINX load balancing across 1/2/4 gateway replicas | ✅ |
| Prometheus, Grafana, Loki, 3 alert rules | ✅ Basic. Prometheus scrapes only one replica |
| Locust load tests (mock LLM) | ✅ Run, but results were not committed and no graphs exist |
| Ragas evaluation scripts and 50-question dataset | ✅ Scripts exist. ❌ Never run, no results |
| UI | ❌ None |
| Public deployment | ❌ None |

---

## 2. What we are building

```
                         Internet (HTTPS)
                               │
                ┌──────────────▼──────────────┐
                │ Caddy  (ports 80/443 only)  │  automatic Let's Encrypt certificates
                └───────┬──────────────┬──────┘
   policypulse.<domain> │              │ grafana.policypulse.<domain>
                ┌───────▼──────┐  ┌────▼─────┐
                │ NGINX        │  │ Grafana  │  login required
                │ /     → UI   │  └────▲─────┘
                │ /api  → LB   │       │
                └───────┬──────┘  ┌────┴─────────────┐
                        │         │ Prometheus, Loki,│  internal only
         ┌──────────────┼───┐     │ Promtail,cAdvisor│
         ▼              ▼   ▼     └──────────────────┘
   api-gateway ×N (FastAPI: embed → retrieve → Groq)
         │                         │
         ▼                         ▼
   Qdrant (persistent volume)   Groq API (answers)

   ingestion (one-off job container: PDF → OCR → chunks → Qdrant)
```

**User experience on the live URL**
1. The user opens `https://policypulse.<domain>` and sees a chat screen with example questions and a policy filter.
2. The user asks "Does home insurance cover theft?". The answer appears word by word.
3. Each claim has a `[1]` citation. Clicking it opens a card with the policy name, page number and highlighted snippet.
4. If the answer isn't in the policies, a clear "not found in the policy documents" message is shown instead of an invented answer.
5. An admin can upload a new policy PDF. It is OCR'd and indexed without taking the site down.

---

## 3. Technology decisions

| Decision | Choice | Reason |
|---|---|---|
| UI | **React 18 + Vite + TypeScript + Tailwind CSS** | Professional look; builds to static files, so NGINX serves it with no extra server |
| Answer streaming | **Server-Sent Events** (SSE) over `fetch` | Simple, one-way, works through NGINX and Caddy |
| LLM (answers) | Groq `openai/gpt-oss-20b` (existing) | Already integrated and fast |
| OCR | Gemini `gemini-3.5-flash-lite`, **Tesseract fallback** for refused pages | Gemini is accurate; Tesseract has no refusal filter |
| Embeddings | `BAAI/bge-small-en-v1.5` (existing) | Small, CPU-friendly |
| Hosting | **One cloud VM running Docker Compose**. First choice: Oracle Cloud Always Free (ARM, 4 OCPU, 24 GB RAM). Backup: Azure for Students / AWS / Hetzner (x86, ≥ 8 GB RAM) | The stack needs about 6–8 GB RAM; PaaS hosts can't run multi-container Compose |
| HTTPS and routing | **Caddy 2** | Automatic certificates, about 10 lines of config |
| Domain | **DuckDNS** (free, e.g. `policypulse.duckdns.org`, wildcard sub-subdomains work) or a cheap purchased domain | Free and fast to set up |
| CI/CD | **GitHub Actions**: tests and builds on PR, SSH deploy on merge to `main` | Built into GitHub |
| Caching (optional) | Redis | Faster repeated questions during the demo |

---

## 4. File ownership

Each folder has one owner. To change something in the other person's folder, ask first or open a PR and request their review.

```
PolicyPulse/
├── services/ingestion/          A   parsing, OCR, chunking, indexing, ingestion Dockerfile
├── services/rag-engine/         A   embedder, retriever, generator, prompts
├── services/api-gateway/
│   ├── routes/query.py          A   query + stream endpoints
│   ├── routes/ingest.py         A   upload endpoint (new)
│   ├── routes/policies.py       A   policy list endpoint (new)
│   ├── routes/health.py         B
│   ├── middleware.py            B   metrics + structured request logs
│   ├── main.py                  B   app wiring, CORS
│   └── Dockerfile               B
├── shared/schemas.py            A+B  ⚠ change only after telling the other member
├── evaluation/                  A   Ragas, experiments, results
├── data/                        A   PDFs, OCR cache
├── frontend/                    B   React app (new)
├── nginx/                       B
├── deploy/                      B   Caddyfile, deploy.sh, backup.sh (new)
├── docker-compose.yml           B   (A adds the ingestion service via PR)
├── docker-compose.prod.yml      B   (new)
├── monitoring/                  B
├── load_testing/                B
├── tests/                       Both: each member tests their own code
├── .github/workflows/           B   (new)
├── README.md, TECHNICAL_REPORT.md, docs/   Both (Day 12–14)
```

---

## 5. API contract (agree on Day 1)

Freeze this on Day 1. B builds the UI against a mock of it while A builds the real endpoints.

### 5.1 `POST /api/v1/query` (exists, keep it)
Non-streaming. Used by evaluation and load tests. The response is the existing `QueryResponse`, plus:
```json
"usage": { "input_tokens": 812, "output_tokens": 143, "estimated_cost_usd": 0.00009 }
```

### 5.2 `POST /api/v1/query/stream` (new)
Request (same as `QueryRequest`, plus history):
```json
{
  "query": "Does home insurance cover theft?",
  "policy_filter": null,
  "top_k": 5,
  "history": [
    { "role": "user", "content": "What is covered under home insurance?" },
    { "role": "assistant", "content": "..." }
  ]
}
```
Response: `Content-Type: text/event-stream`. Events are sent in this order:
```
event: meta
data: {"request_id": "9f1c…"}

event: citations
data: [{"id": 1, "document_id": "Home-Insurance-Policy-Wording", "policy_name": "Home Insurance",
        "page": 12, "section": "Burglary and House Breaking Endorsement",
        "snippet": "The property insured … stolen following actual forcible and violent entry…",
        "score": 0.71}]

event: token
data: {"text": "Yes, "}

event: token
data: {"text": "theft is covered only after forcible entry [1]."}

event: done
data: {"abstained": false, "stage_latencies": {"embedding_ms": 14, "retrieval_ms": 9, "llm_ms": 1820, "total_ms": 1851},
       "usage": {"input_tokens": 812, "output_tokens": 143, "estimated_cost_usd": 0.00009}}
```
On failure, send a single error event, then close the stream:
```
event: error
data: {"code": "LLM_UNAVAILABLE", "message": "The answer service is busy. Please try again in a moment."}
```
Error codes: `LLM_UNAVAILABLE`, `RATE_LIMITED`, `RETRIEVAL_FAILED`, `INVALID_REQUEST`, `INTERNAL`.
Error messages are written for users. **Never send stack traces or raw exception text.**

### 5.3 `GET /api/v1/policies` (new)
```json
[{ "document_id": "Motor-Insurance-Policy-Wording", "policy_name": "Motor Insurance", "pages": 3, "chunks": 9 }]
```

### 5.4 `POST /api/v1/ingest` (new, admin only)
- `multipart/form-data`, field `file` (PDF, ≤ 20 MB). Header `X-Admin-Token: <ADMIN_TOKEN from .env>`.
- `202 Accepted` → `{"job_id": "…", "status": "queued"}`.
- `GET /api/v1/ingest/{job_id}` → `{"status": "queued|running|indexed|skipped_duplicate|failed", "chunks": 12, "error": null}`.
- The work runs in the background, so queries keep working during ingestion.

### 5.5 Existing endpoints
`GET /health`, `GET /ready`, `GET /metrics` (internal only in production), `GET /docs`.

---

## 6. Member A: RAG backend and data

Every task gets its own branch and PR (see §10). "Done when" is the acceptance test for that task.

### A1 · Finish OCR coverage (Days 1–2) · `feat/a1-ocr-fallback`
- Add a Tesseract fallback in `services/ingestion/ocr.py`: cache, then Gemini, then on refusal or error `page.get_textpage_ocr(language="eng", dpi=300, full=True)`.
- Record which engine produced each page (`ocr_engine: gemini|tesseract`) in page metadata.
- Re-index: `python services/ingestion/ingest.py --recreate`.
- Commit the 5 new cache files.
- **Done when:** all 5 PDFs report 0 skipped pages; "Does home insurance cover theft?" and "What are the general exceptions of the motor policy?" return answers that cite Home p12 and Motor p2.

### A2 · Ingestion as a container (Days 2–3) · `feat/a2-ingestion-container`
- `services/ingestion/Dockerfile`: `python:3.11-slim` + `apt-get install -y tesseract-ocr` + CPU torch.
- Add an `ingestion` service to `docker-compose.yml` under `profiles: ["jobs"]`, so it only runs when called:
  `docker compose run --rm ingestion`.
- Make the Qdrant host come from the environment (`QDRANT_HOST=qdrant` inside Docker).
- **Done when:** on a fresh machine, `docker compose up -d && docker compose run --rm ingestion` indexes everything with no local Python setup.

### A3 · Reliable generation (Days 3–4) · `feat/a3-llm-reliability`
- In `generator.py`: retry up to 3 times with exponential backoff (1 s, 2 s, 4 s) on 429/5xx and timeouts, respecting Groq's `retry-after` header. Total time limit: 30 s.
- Map failures to the error codes in §5.2. The gateway returns `503` with a user-friendly message instead of a `502` containing raw exception text.
- Read `usage.prompt_tokens` and `usage.completion_tokens` from each Groq response; compute `estimated_cost_usd` from prices set in `.env`.
- Expose Prometheus counters: `llm_tokens_total{type="input|output"}`, `llm_cost_usd_total`, `llm_errors_total{code}`.
- **Done when:** with an invalid `GROQ_API_KEY`, the API returns a clean 503 JSON response within 30 s and the logs show the retries.

### A4 · Streaming endpoint and chat history (Days 4–6) · `feat/a4-streaming`
- `POST /api/v1/query/stream` exactly as in §5.2, using Groq `stream: true` and FastAPI `StreamingResponse`.
- Include the last 4 history turns in the prompt. Use them to rewrite follow-up questions ("what about flood?"), but still answer **only from retrieved context**.
- Number the citations `[1]..[n]` to match the `citations` event.
- **Done when:** `curl -N` against the endpoint shows tokens arriving one by one, and a follow-up question about the previous answer works.

### A5 · Policies and upload endpoints (Days 6–8) · `feat/a5-ingest-api`
- `GET /api/v1/policies`: group Qdrant points by `document_id`; cache the result for 60 s.
- `POST /api/v1/ingest` plus job status, as in §5.4. Check the `X-Admin-Token`, the PDF magic bytes and the size limit. Save to `data/uploads/`, process in the background, and skip duplicates using the file SHA-256.
- **Done when:** uploading a new PDF makes it searchable within about a minute; uploading it again returns `skipped_duplicate`; uploading a `.txt` renamed to `.pdf` returns `failed` without crashing; queries keep working throughout.

### A6 · Structured logging (Day 8) · `feat/a6-rag-logging`
- JSON logs from ingestion and the RAG engine with these fields: `timestamp, service, request_id, stage, duration_ms, retrieved_document_ids, error`.
- Pass the `request_id` from the middleware down into the RAG engine.
- Never log API keys, the admin token or full prompts.
- **Done when:** in Grafana → Explore → Loki, `{service="api-gateway"} |= "<request_id>"` shows the whole lifecycle of one query.

### A7 · Quality evaluation and tuning (Days 9–11) · `feat/a7-evaluation`
- Run `evaluation/evaluate_ragas.py` (baseline) and `run_experiments.py` (configs A/B/C).
  Space out the Groq calls to stay under rate limits, and **coordinate the time with B**, who runs load tests on the same key.
- Tune `top_k` and `RETRIEVAL_SCORE_THRESHOLD` from the results; update the defaults in `.env.example`.
- Commit `evaluation/results/*.json|csv`.
- **Done when:** the results table covers faithfulness, relevancy, precision, recall, correctness, latency and abstention accuracy for all 3 configs.

### A8 · Optional: Redis answer cache (Days 11–12) · `feat/a8-redis-cache`
- Key on `sha256(normalized query + filter + top_k)`, TTL 24 h. Skip the cache for requests that include history.
- **Done when:** the second identical question returns in under 100 ms, and Grafana shows cache hits.

---

## 7. Member B: UI and deployment

### B1 · Deploy the current stack live early (Days 1–2) · `feat/b1-first-deploy`
Deployment problems (RAM, ARM images, firewall, DNS) should come up on Day 1, not Day 13.
- Create the VM (see §12.1), install Docker, clone the repo, create `.env` on the server.
- Add `deploy/Caddyfile` and `docker-compose.prod.yml` (§12.3–12.4).
- **Done when:** `https://policypulse.<domain>/docs` loads with a valid certificate, and a `curl` to `/api/v1/query` returns a real answer.

### B2 · Frontend scaffold and mock API (Days 2–3) · `feat/b2-frontend-scaffold`
- `frontend/` with `npm create vite@latest frontend -- --template react-ts` and Tailwind.
- Write `src/api/client.ts` against the §5 contract, with a **mock mode** (`VITE_USE_MOCK=true`) that simulates SSE events, so the UI doesn't wait for A4.
- Vite dev proxy: `/api` → `http://localhost:8000`.
- **Done when:** `npm run dev` shows a page that streams a mock answer.

### B3 · Chat UI (Days 3–7) · `feat/b3-chat-ui`
Screens and components:
- **Layout:** header (logo, policy filter dropdown filled from `/api/v1/policies`, theme toggle), chat area, input box.
- **Empty state:** 6 example question chips (coverage, exclusions, claims, travel, home theft, motor flood).
- **Message list:** user and assistant bubbles; markdown rendering; `[n]` citations shown as clickable badges.
- **Citation panel:** a side drawer (bottom sheet on mobile) showing policy, page, section, snippet with highlighting, and relevance score.
- **States:** streaming cursor, "thinking" placeholder before the first token, styled abstention notice, error banner with **Retry**, stop-generation button.
- **Extras:** copy answer, new chat, conversation kept in `localStorage`, keyboard shortcuts (Enter to send, Shift+Enter for a new line).
- **Accessibility and responsiveness:** works at 360 px width, labelled buttons, visible focus.
- **Done when:** all states can be shown with mock mode, and Lighthouse scores accessibility ≥ 90 on mobile.

### B4 · Admin upload page (Days 7–8) · `feat/b4-admin-upload`
- Route `/admin`: admin token field (kept in `sessionStorage` only), drag-and-drop PDF upload, job status polling, list of indexed policies.
- **Done when:** a PDF uploaded through the UI becomes answerable (requires A5).

### B5 · Serve the UI from Docker (Day 8) · `feat/b5-frontend-docker`
- `frontend/Dockerfile`, multi-stage: `node:20-alpine` runs `npm ci && npm run build`; `nginx:1.27-alpine` serves `dist/`.
- Update `nginx/nginx.conf` (it now serves the UI and proxies the API):
  - `/` → static UI with an SPA fallback (`try_files $uri /index.html`)
  - `/api/` → `api_gateway` upstream
  - for `/api/v1/query/stream`: `proxy_buffering off; proxy_cache off; proxy_read_timeout 300s;`
  - `/metrics`, `/docs`: deny from outside the Docker network in production
- **Done when:** `docker compose up --build -d` serves the UI at `http://localhost:8000` with live streaming.

### B6 · CI and automatic deployment (Days 8–9) · `feat/b6-ci-cd`
- `.github/workflows/ci.yml` (on PR and push): ruff lint, `pytest`, `npm ci && npm run build`, `docker compose build`.
- `.github/workflows/deploy.yml` (on push to `main`, after CI passes): SSH to the VM and run `deploy/deploy.sh` (§11.3).
- GitHub secrets: `VM_HOST`, `VM_USER`, `VM_SSH_KEY`.
- Branch protection on `main` (§10.1).
- **Done when:** a merged PR is live on the URL within about 10 minutes with no manual steps.

### B7 · Production hardening and observability (Days 9–11) · `feat/b7-prod-hardening`
- Prometheus: replace the static target with `dns_sd_configs` (`api-gateway`, port 8000) so every replica is scraped; add **cAdvisor** for per-container CPU and memory.
- Grafana dashboard panels: requests/s, p50/p95/p99 latency, error rate, stage latencies, tokens, cost, CPU and memory per container, Qdrant vector count.
- Grafana on `grafana.policypulse.<domain>`, with a strong admin password and anonymous access disabled.
- NGINX rate limiting on `/api/` (`limit_req zone=api rate=10r/s burst=20`) to protect the Groq quota.
- `deploy/backup.sh`: a nightly Qdrant snapshot via cron, keeping the last 7.
- An UptimeRobot (free) monitor on `/ready`, with alerts by email.
- **Done when:** stopping one replica raises no user-visible errors; the dashboards show all replicas; an alert fires when the API is down.

### B8 · Load test against the live system (Days 11–12) · `feat/b8-live-loadtest`
- Locust against the live URL: mock LLM mode at 1, 10, 25, 50 and 100 users × 1, 2 and 4 replicas, plus a separate small real-Groq run (≤ 5 users).
- Commit the CSVs and graphs (`load_testing/results/`; fix `.gitignore`); add the graphs to the report.
- **Done when:** the results and graphs are committed, and the bottleneck is identified.

---

## 8. Shared tasks

| When | Task | Lead |
|---|---|---|
| Day 1 | Agree on the API contract (§5), env variable names, branch rules (§10) | Both |
| Day 1 | Create the `develop` branch and GitHub labels; protect branches | B |
| Daily, 15 min | Check-in: done, next, blocked | Both |
| Day 12 | Architecture diagram in `docs/architecture.png` (draw.io/Excalidraw source committed too) | B, reviewed by A |
| Day 12–13 | README: live URL, screenshots, setup, deployment, API docs, dataset, link to the evaluation questions | A writes backend/API/dataset; B writes UI/deploy |
| Day 13 | Technical report: architecture, experiments, load tests, bottlenecks, limitations, improvements | A: evaluation sections; B: infra sections |
| Day 14 | Fresh-clone test, release tag `v1.0.0`, demo rehearsal | Both |

---

## 9. Timeline

| Day | Date | Member A | Member B | Sync point |
|---|---|---|---|---|
| 1 | Mon 7 Dec | A1 OCR fallback | B1 VM, domain, Caddy | **Freeze API contract** |
| 2 | Tue 8 Dec | A1 re-index, A2 start | B1 live; B2 scaffold | Current stack live on HTTPS |
| 3 | Wed 9 Dec | A2 ingestion container | B2 mock client; B3 start | |
| 4 | Thu 10 Dec | A3 retries, tokens, cost | B3 chat UI | |
| 5 | Fri 11 Dec | A4 streaming | B3 | |
| 6 | Sat 12 Dec | A4 history and citations | B3 citation panel and states | **Connect UI to real stream** |
| 7 | Sun 13 Dec | A5 policies endpoint | B3 polish; B4 start | |
| 8 | Mon 14 Dec | A5 ingest API; A6 logging | B4 admin; B5 frontend Docker | **Release `v0.5.0`**: UI live |
| 9 | Tue 15 Dec | A7 Ragas baseline | B6 CI/CD | |
| 10 | Wed 16 Dec | A7 experiments | B7 monitoring and hardening | Coordinate Groq usage |
| 11 | Thu 17 Dec | A7 tuning; A8 Redis (optional) | B7; B8 load tests | |
| 12 | Fri 18 Dec | Bug fixes from testing | B8 graphs; diagram | **Feature freeze, `v0.9.0`** |
| 13 | Sat 19 Dec | README and report sections | README and report sections | |
| 14 | Sun 20 Dec | Fresh-clone test and demo | Fresh-clone test and demo | **Release `v1.0.0`** |

After the Day 12 feature freeze, only bug fixes and documentation are merged.

---

## 10. Git workflow

### 10.1 Branches
| Branch | Purpose | Rules |
|---|---|---|
| `main` | **Production.** Every commit here is deployed automatically to the live URL | Protected: PR only, 1 approval, CI must pass, no force push, no direct commits |
| `develop` | Integration: features meet and are tested together locally | Protected: PR only, CI must pass |
| `feat/<id>-<short-name>` | One task from §6/§7, e.g. `feat/a4-streaming` | Branch from `develop`; delete after merge |
| `fix/<short-name>` | Bug fix found on `develop` | Branch from `develop` |
| `hotfix/<short-name>` | Urgent fix for production | Branch from `main`; merge into `main` **and** `develop` |

```
feat/a4-streaming ──┐
feat/b3-chat-ui ────┼──▶ develop ──(release PR, tested)──▶ main ──▶ auto-deploy to the live URL
fix/... ────────────┘                                        ▲
hotfix/... ──────────────────────────────────────────────────┘ (then also merged into develop)
```

Setup (B, Day 1):
```bash
git checkout main && git pull
git checkout -b develop && git push -u origin develop
# GitHub → Settings → Branches → add rules for main and develop as in the table above
```

### 10.2 Daily routine
```bash
# start a task
git checkout develop && git pull
git checkout -b feat/a3-llm-reliability

# work, committing small logical steps
git add services/rag-engine/generator.py
git commit -m "feat(rag): bounded retries with backoff for Groq calls"

# keep the branch current (at least once a day)
git fetch origin
git rebase origin/develop          # resolve conflicts, then: git rebase --continue
git push --force-with-lease        # safe on your own feature branch ONLY

# finish: open a PR into develop
gh pr create --base develop --title "feat(rag): LLM retries, error codes, token usage" --body "Closes A3 …"
```

### 10.3 Commit messages (Conventional Commits)
`<type>(<scope>): <summary in imperative mood>`

- **Types:** `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `ci`, `perf`
- **Scopes:** `ingestion`, `rag`, `api`, `ui`, `nginx`, `deploy`, `monitoring`, `eval`, `loadtest`

Examples: `feat(ui): citation side panel`, `fix(api): return 503 instead of raw exception`, `ci(deploy): ssh deploy on main`.

### 10.4 Pull requests
- Small PRs: one task, roughly 400 changed lines or fewer where possible.
- The PR description includes what changed, how to test it, screenshots for UI changes, and a link to the task ID (A3, B5, …).
- **The other member reviews within 24 hours.** The reviewer runs the change locally for anything touching `shared/`, `docker-compose*.yml` or `nginx/`.
- Merge into `develop` with **squash merge**; merge `develop` into `main` with a **merge commit**, so releases are visible in history.

### 10.5 Releases
1. When `develop` is stable (Days 8, 12, 14), open PR `develop → main` titled `release: v0.X.0`.
2. Both members test locally with `docker compose up --build -d`, then approve.
3. Merge. GitHub Actions deploys. Check the live URL.
4. Tag it: `git checkout main && git pull && git tag -a v0.X.0 -m "…" && git push origin v0.X.0`.

### 10.6 Avoiding conflicts
- Stay inside the folders you own (§4).
- Before touching `shared/schemas.py`, `docker-compose.yml` or `.env.example`, post in the team chat. The other member pulls right after the merge.
- Never commit `.env`, API keys, `node_modules/`, `dist/`, `.venv/` or Qdrant storage. CI runs a secret scan with `gitleaks`.
- When adding a new env variable, add it to `.env.example` in the same PR, with a placeholder value.

---

## 11. Development to deployment pipeline

### 11.1 Environments
| Environment | Where | How it runs | LLM |
|---|---|---|---|
| Local dev | Your laptop | Backend: `docker compose up -d` · UI: `cd frontend && npm run dev` (hot reload, proxy to :8000) | Groq or `USE_MOCK_LLM=true` |
| Local prod-like | Your laptop | `docker compose up --build -d`, open `http://localhost:8000` | Groq |
| Production | Cloud VM | `docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d`, deployed by CI | Groq |

### 11.2 Local setup (both members, once)
```bash
git clone https://github.com/Faheem-Ahmad911/PolicyPulse.git && cd PolicyPulse
cp .env.example .env               # add GROQ_API_KEY (and GEMINI_API_KEY for OCR)
docker compose up --build -d
docker compose run --rm ingestion  # after A2; before that: python services/ingestion/ingest.py
cd frontend && npm ci && npm run dev   # after B2 → http://localhost:5173
```

### 11.3 Pipeline
```
PR opened ──▶ CI (ci.yml)
               ├─ ruff + pytest            (backend)
               ├─ npm ci + npm run build   (frontend)
               ├─ docker compose build     (all images)
               └─ gitleaks                 (no secrets)
        │ green + 1 approval
        ▼
merge to develop ──▶ CI again
        │ release PR, tested by both
        ▼
merge to main ──▶ deploy.yml ──SSH──▶ VM runs deploy/deploy.sh:

    #!/usr/bin/env bash
    set -euo pipefail
    cd /opt/policypulse
    PREV=$(git rev-parse HEAD)
    git fetch origin main && git checkout -q main && git reset -q --hard origin/main
    docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d --remove-orphans
    for i in $(seq 1 30); do                     # health gate, up to 5 minutes
      curl -fsS https://policypulse.<domain>/ready && exit 0
      sleep 10
    done
    echo "Health check failed, rolling back to $PREV"
    git reset -q --hard "$PREV"
    docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d --remove-orphans
    exit 1
```
The server copy is never edited by hand, so `reset --hard` is safe there. `.env` and the Docker volumes are untracked and are not affected.

### 11.4 Rollback by hand
```bash
ssh <user>@<vm>
cd /opt/policypulse
git checkout v0.9.0      # last good tag
docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d
```
Then fix forward with a `hotfix/` branch.

---

## 12. Production deployment runbook

### 12.1 Create the VM (B, Day 1)
1. **Oracle Cloud → Compute → Create instance:** Ubuntu 24.04, shape `VM.Standard.A1.Flex`, 4 OCPU / 24 GB, boot volume 100 GB, upload your SSH public key.
   *(If A1 capacity is unavailable: Azure B2ms / AWS t3.large / Hetzner CX32, Ubuntu 24.04, ≥ 8 GB RAM.)*
2. **Networking:** in the VCN security list, allow inbound TCP **22, 80 and 443 only**.
3. Install Docker and create a swap file:
   ```bash
   sudo apt update && sudo apt -y upgrade
   curl -fsSL https://get.docker.com | sudo sh
   sudo usermod -aG docker $USER && newgrp docker
   sudo fallocate -l 4G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
   echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
   # Oracle Ubuntu images also have iptables rules; open 80/443:
   sudo iptables -I INPUT 6 -p tcp --dport 80 -j ACCEPT && sudo iptables -I INPUT 6 -p tcp --dport 443 -j ACCEPT
   sudo apt -y install iptables-persistent && sudo netfilter-persistent save
   ```
4. Get the code and the secrets:
   ```bash
   sudo mkdir -p /opt/policypulse && sudo chown $USER /opt/policypulse
   git clone https://github.com/Faheem-Ahmad911/PolicyPulse.git /opt/policypulse
   cd /opt/policypulse && cp .env.example .env && nano .env   # real keys, strong passwords
   chmod 600 .env
   ```

### 12.2 Domain
- DuckDNS: sign in, create `policypulse`, set it to the VM's public IP. `grafana.policypulse.duckdns.org` resolves automatically.
- Check with `nslookup policypulse.duckdns.org`; it should return the VM's IP.

### 12.3 `deploy/Caddyfile`
```caddy
{
    email team-email@example.com
}

policypulse.duckdns.org {
    encode gzip
    reverse_proxy nginx:80 {
        flush_interval -1          # don't buffer SSE streams
    }
}

grafana.policypulse.duckdns.org {
    reverse_proxy grafana:3000
}
```

### 12.4 `docker-compose.prod.yml` (override, production only)
```yaml
services:
  caddy:
    image: caddy:2.8-alpine
    restart: always
    ports: ["80:80", "443:443"]
    volumes:
      - ./deploy/Caddyfile:/etc/caddy/Caddyfile:ro
      - caddy_data:/data
      - caddy_config:/config
    networks: [policypulse_network]
    depends_on: [nginx, grafana]

  # In production only Caddy is public; remove host ports from everything else
  nginx:       { ports: !reset [], restart: always }
  api-gateway: { restart: always, deploy: { replicas: 2 } }
  qdrant:      { ports: !reset [] }
  prometheus:  { ports: !reset [], restart: always }
  loki:        { ports: !reset [], restart: always }
  grafana:
    ports: !reset []
    restart: always
    environment:
      GF_SERVER_ROOT_URL: https://grafana.policypulse.duckdns.org
      GF_AUTH_ANONYMOUS_ENABLED: "false"
      GF_USERS_ALLOW_SIGN_UP: "false"

volumes:
  caddy_data:
  caddy_config:
```
Needs Docker Compose ≥ 2.24 for `!reset`. Check with `docker compose version`.

### 12.5 First launch
```bash
cd /opt/policypulse
docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d
docker compose run --rm ingestion          # index the policies once (Qdrant data persists in its volume)
docker compose ps                          # everything healthy?
curl -fsS https://policypulse.duckdns.org/ready
```

### 12.6 Production `.env` checklist
| Variable | Production value |
|---|---|
| `GROQ_API_KEY` | Real key (production only; ideally a different key from the one used for development) |
| `GEMINI_API_KEY` | Only needed when uploading new scanned PDFs |
| `USE_MOCK_LLM` | `false` |
| `ADMIN_TOKEN` | `openssl rand -hex 32` |
| `GF_SECURITY_ADMIN_PASSWORD` | Strong password (**not** `admin`) |
| `CORS_ORIGINS` | `https://policypulse.duckdns.org` |

### 12.7 Running it
| Task | How |
|---|---|
| Logs | Grafana → Explore → Loki, or `docker compose logs -f api-gateway` |
| Qdrant backup | `deploy/backup.sh` via cron at 02:00, keeping 7 snapshots |
| Disk cleanup | `docker system prune -af --filter "until=168h"` weekly via cron |
| Uptime | UptimeRobot checks `https://policypulse.duckdns.org/ready` every 5 minutes |
| Scale | `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --scale api-gateway=4` |

---

## 13. Assignment checklist

The live product is the main goal, but these items are graded, so each one has an owner.

| Requirement | Owner | Task |
|---|---|---|
| Ingestion with metadata, dedupe, error handling, online during ingestion | A | A1, A2, A5 |
| Query API, citations, abstention, latency stats | A | A3, A4 |
| Containerized, independently scalable services, load balancing | B | B5, B7 |
| Health checks, timeouts, retries, secrets in env | A + B | A3, B7 |
| Prometheus, Grafana, Loki; all §6 metrics; 3 alerts | B (A exports the RAG metrics) | A3, A6, B7 |
| Ragas metrics, 50 questions, 3-config experiment | A | A7 |
| Load test 1/2/4 replicas × 1–100 users, graphs, mock vs real reported separately | B | B8 |
| Fault-tolerance tests for the 7 §9 scenarios | A: invalid/duplicate PDF, LLM down, no context · B: replica down, Qdrant restart, high load | Day 12 |
| GitHub repo, README, architecture diagram, technical report, live URL, demo | Both | §8 |
| *Bonus:* Redis cache, CI/CD | A8, B6 | |

Not planned (stretch, only if time allows): Qdrant multi-node cluster, separate embedding/generation services, Kubernetes, OpenTelemetry tracing.

---

## 14. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Oracle ARM capacity unavailable | No server on Day 1 | Retry in another region or at a different time; fall back to Azure for Students / Hetzner x86 the same day |
| ARM (`aarch64`) image or wheel problems (torch, etc.) | Build fails on the VM | Found on Day 1–2 by B1; all current base images support arm64. If torch fails, use an x86 VM |
| Groq rate limits (429) during demo or evaluation | Failed answers | A3 retries; B7 NGINX rate limit; separate dev/prod keys; schedule evaluation runs; A8 cache |
| Gemini refuses OCR (RECITATION) | Pages missing | A1 Tesseract fallback |
| VM out of memory | Containers killed | 4 GB swap; 2 gateway replicas in prod; `deploy.resources.limits` per service |
| SSE buffered by a proxy | Answer appears all at once | `proxy_buffering off` (NGINX) and `flush_interval -1` (Caddy); test in B1/B5 |
| Merge conflicts in shared files | Lost time | Ownership map (§4), announce changes to shared files, daily rebase |
| API key leaked in git | Key abuse | `.env` is git-ignored; gitleaks in CI; rotate immediately if leaked |

---

## 15. Definition of done

The project is finished when **all** of these are true:

- [ ] `https://policypulse.<domain>` loads over valid HTTPS on desktop and mobile.
- [ ] Questions from all 5 policies get streamed, cited answers; irrelevant questions are declined politely.
- [ ] A PDF uploaded via `/admin` becomes searchable while the site keeps working.
- [ ] `https://grafana.policypulse.<domain>` shows live traffic, latency, errors, tokens, cost and resources (login required).
- [ ] A merge to `main` deploys automatically; a failed health check rolls back.
- [ ] Killing one API replica causes no user-visible failure; Groq downtime shows a friendly message.
- [ ] Ragas results and load-test results with graphs are committed.
- [ ] README, architecture diagram and technical report are complete; a fresh clone works with `docker compose up --build -d`.
- [ ] `v1.0.0` is tagged and the demo has been rehearsed.
