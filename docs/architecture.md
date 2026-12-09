# PolicyPulse architecture

PolicyPulse is split into two pipelines that share one Qdrant collection.
Both pipelines use the same embedding model (`BAAI/bge-small-en-v1.5`, 384
dimensions, normalised vectors, cosine distance).

## System diagram

```mermaid
flowchart LR
    user([User / browser / Locust])

    subgraph edge["Edge (production only)"]
        caddy["Caddy 2.8<br/>HTTPS (Let's Encrypt)<br/>:80 / :443"]
    end

    subgraph online["Online pipeline: query processing"]
        nginx["NGINX<br/>React UI + load balancer<br/>Docker DNS re-resolved every 10 s<br/>fails over on connect errors"]
        subgraph gw["api-gateway (FastAPI), N replicas"]
            mw["Observability middleware<br/>request ID, JSON log, metrics"]
            st["Small-talk replies<br/>(no LLM call)"]
            rt["Policy routing<br/>(infer policy filter)"]
            emb["Query embedding<br/>bge-small-en-v1.5"]
            ret["Qdrant search<br/>top-k, score ≥ 0.30"]
            gen["Prompt + Groq call<br/>gpt-oss-20b, fallback gpt-oss-120b<br/>bounded 429 retries"]
            mock["Mock LLM<br/>(load tests)"]
        end
    end

    subgraph store["Shared storage"]
        qdrant[("Qdrant v1.9<br/>collection ubl_insurance_policies<br/>persistent volume")]
    end

    subgraph offline["Offline pipeline: ingestion (one-off container)"]
        pdfs[/"data/raw_policies/*.pdf<br/>5 UBL policy wordings"/]
        parse["Parse (PyMuPDF)<br/>clean text, detect sections"]
        ocr["OCR for scanned pages<br/>Gemini, cached in data/ocr_cache"]
        chunk["Chunk<br/>512 words, 10% overlap"]
        dedup["SHA-256 chunk dedupe<br/>vs. hashes already in Qdrant"]
        idx["Embed (batch 32) + upsert<br/>payload: document_id, page, section"]
    end

    groq{{"Groq API<br/>(external LLM)"}}

    subgraph obs["Monitoring stack (independent containers)"]
        prom["Prometheus<br/>scrape 15 s, 3 alert rules"]
        graf["Grafana<br/>RAGOps dashboard"]
        loki["Loki"]
        promtail["Promtail<br/>Docker log discovery"]
    end

    user --> caddy --> nginx
    user -. local dev .-> nginx
    nginx -->|"/api/*, /ready, /health"| mw
    mw --> st
    mw --> rt --> emb --> ret
    ret -->|REST search| qdrant
    ret --> gen -->|HTTPS| groq
    mw --> mock

    pdfs --> parse --> chunk --> dedup --> idx -->|REST upsert| qdrant
    parse -. no text layer .-> ocr

    prom -->|/metrics| gw
    prom -->|/metrics| qdrant
    promtail -->|container stdout| loki
    graf --> prom
    graf --> loki
    caddy -->|"grafana.&lt;domain&gt;"| graf
```

## Request path

1. Caddy terminates HTTPS and forwards to NGINX (production). Locally, NGINX
   is published directly on port 8000.
2. NGINX serves the React UI and proxies `/api/*`, `/ready` and `/health` to
   the `api-gateway` upstream. The upstream name is re-resolved through Docker
   DNS every 10 seconds, so `docker compose up --scale api-gateway=N` adds or
   removes replicas without restarting NGINX. If a replica refuses the
   connection (for example it was stopped), NGINX passes the request to the
   next replica. GET requests are also retried on timeouts and 502/503/504;
   a POST that already reached a replica is not replayed.
3. The middleware assigns or propagates an `X-Request-ID`, records Prometheus
   metrics and writes one JSON log line per request.
4. Greetings and "who are you" questions are answered locally.
5. Otherwise the question is mapped to a policy when it clearly names exactly
   one (for example "motor" → Motor Insurance). Retrieval is filtered to that
   policy and falls back to all policies when the filter finds nothing.
6. The question is embedded and Qdrant returns up to `top_k` chunks with a
   cosine score of at least `RETRIEVAL_SCORE_THRESHOLD` (0.30).
7. No chunks → fixed abstention, without calling the LLM. Otherwise the
   excerpts (max 1,500 characters each) are labelled `[Source n]` and sent to
   Groq with a grounding prompt. On HTTP 429 the gateway waits for the
   `retry-after` time (max 12 s, 2 attempts) and then tries the fallback model.
8. The response contains the answer, citations (document, page, section,
   snippet, score), an `abstained` flag and per-stage latencies.

## Offline ingestion path

`services/ingestion/ingest.py` (or `deploy/ingest.sh` on the server, which
runs it in a throwaway container on the same Docker network):

1. Parses every PDF in `data/raw_policies/`. A PDF that fails to open is logged
   and skipped; ingestion continues with the others.
2. Pages with no text layer are sent to Gemini for OCR once; the text is
   cached in `data/ocr_cache/` and committed, so later runs need no API key.
3. Splits each page into 512-word windows with 10% overlap. Each chunk keeps
   `document_id`, `policy_name`, `file_name`, `page` and `section`.
4. Hashes each chunk (SHA-256) and skips hashes already stored in Qdrant, so
   re-running ingestion or uploading the same document twice adds nothing.
5. Embeds new chunks in batches of 32 and upserts them. Qdrant serves
   searches during upserts, so the online pipeline stays available.

## Containers

| Container | Image | Scales | Ports (local) |
|---|---|---|---|
| `nginx` | built from `frontend/Dockerfile` (UI + `nginx/nginx.conf`) | 1 (entry point) | 8000 → 80 |
| `api-gateway` | built from `services/api-gateway/Dockerfile` | `--scale api-gateway=N` | internal 8000 |
| `qdrant` | `qdrant/qdrant:v1.9.0` | single node, volume `qdrant_storage` | 6333, 6334 |
| `prometheus` | `prom/prometheus:v2.52.0` | independent | 9090 |
| `grafana` | `grafana/grafana:10.4.2` | independent | 3000 |
| `loki` | `grafana/loki:2.9.8` | independent | 3100 |
| `promtail` | `grafana/promtail:2.9.8` | independent | — |
| `caddy` (prod) | `caddy:2.8-alpine` | 1 | 80, 443 |
