"""Qdrant similarity search for policy chunks."""
import os
import time
from typing import Any

import httpx
from qdrant_client import QdrantClient, models

from services.rag_engine.embedder import embed_query


class PolicyRetriever:
    def __init__(self) -> None:
        qdrant_url = os.getenv("QDRANT_URL")
        if qdrant_url:
            self.base_url = qdrant_url.rstrip("/")
            self.client = QdrantClient(url=qdrant_url, timeout=15)
        else:
            host = os.getenv("QDRANT_HOST", "localhost")
            port = int(os.getenv("QDRANT_PORT", "6333"))
            self.base_url = f"http://{host}:{port}"
            self.client = QdrantClient(
                host=host,
                port=port,
                timeout=15,
            )
        self.collection = os.getenv("QDRANT_COLLECTION_NAME", "ubl_insurance_policies")
        self.score_threshold = float(os.getenv("RETRIEVAL_SCORE_THRESHOLD", "0.30"))

    def retrieve_timed(self, query: str, top_k: int = 5, policy_filter: str | None = None):
        """Return relevant chunks and embedding/retrieval durations in milliseconds."""
        embedding_started = time.perf_counter()
        query_vector = embed_query(query)
        embedding_ms = (time.perf_counter() - embedding_started) * 1000
        query_filter = None
        if policy_filter:
            query_filter = models.Filter(
                must=[models.FieldCondition(key="policy_name", match=models.MatchText(text=policy_filter))]
            )
        retrieval_started = time.perf_counter()
        search_body: dict[str, Any] = {
            "vector": query_vector,
            "limit": top_k,
            "with_payload": True,
            "score_threshold": self.score_threshold,
        }
        if query_filter is not None:
            search_body["filter"] = query_filter.model_dump(exclude_none=True)
        resp = httpx.post(
            f"{self.base_url}/collections/{self.collection}/points/search",
            json=search_body,
            timeout=15,
        )
        resp.raise_for_status()
        hits = resp.json().get("result", [])
        retrieval_ms = (time.perf_counter() - retrieval_started) * 1000
        results = []
        for hit in hits:
            payload = hit.get("payload") or {}
            results.append({
                "document_id": str(payload.get("document_id", "unknown")),
                "policy_name": str(payload.get("policy_name", "Unknown policy")),
                "page": int(payload.get("page", 0)),
                "section": str(payload.get("section", "General")),
                "text": str(payload.get("text", "")),
                "score": float(hit.get("score", 0.0)),
            })
        return results, embedding_ms, retrieval_ms
