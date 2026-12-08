"""Query endpoint; mock mode provides the Day 2 integration contract."""
import os
import time
from datetime import datetime, timezone

from fastapi import HTTPException
from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool
from shared.schemas import QueryRequest, QueryResponse
from services.api_gateway.mock_generator import generate_mock_answer
from services.api_gateway.middleware import STAGE_DURATION
from services.rag_engine.generator import ABSTENTION, PolicyAnswerGenerator
from services.rag_engine.retriever import PolicyRetriever
from services.rag_engine.smalltalk import smalltalk_reply

router = APIRouter(prefix="/api/v1", tags=["query"])


@router.post("/query", response_model=QueryResponse)
async def query(payload: QueryRequest, request: Request):
    """Retrieve policy evidence and return a grounded or mock response."""
    started = time.perf_counter()
    mock_enabled = payload.use_mock_llm or os.getenv("USE_MOCK_LLM", "true").lower() == "true"
    if mock_enabled:
        llm_started = time.perf_counter()
        answer = await generate_mock_answer(payload.query)
        llm_ms = (time.perf_counter() - llm_started) * 1000
        STAGE_DURATION.labels("llm").observe(llm_ms / 1000)
        return QueryResponse(
            request_id=request.state.request_id,
            query=payload.query,
            answer=answer,
            citations=[],
            abstained=False,
            stage_latencies={"embedding_ms": 0.0, "retrieval_ms": 0.0, "llm_ms": round(llm_ms, 2),
                             "total_ms": round((time.perf_counter() - started) * 1000, 2)},
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

    reply = smalltalk_reply(payload.query)
    if reply is not None:
        return QueryResponse(
            request_id=request.state.request_id,
            query=payload.query,
            answer=reply,
            citations=[],
            abstained=False,
            stage_latencies={"embedding_ms": 0.0, "retrieval_ms": 0.0, "llm_ms": 0.0,
                             "total_ms": round((time.perf_counter() - started) * 1000, 2)},
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

    try:
        retriever = PolicyRetriever()
        contexts, embedding_ms, retrieval_ms = await run_in_threadpool(
            retriever.retrieve_timed, payload.query, payload.top_k, payload.policy_filter
        )
        STAGE_DURATION.labels("embedding").observe(embedding_ms / 1000)
        STAGE_DURATION.labels("retrieval").observe(retrieval_ms / 1000)

        llm_started = time.perf_counter()
        answer = await PolicyAnswerGenerator().generate(payload.query, contexts)
        llm_ms = (time.perf_counter() - llm_started) * 1000
        STAGE_DURATION.labels("llm").observe(llm_ms / 1000)
        citations = [] if answer == ABSTENTION else [
            {
                "document_id": item["document_id"],
                "policy_name": item["policy_name"],
                "page": item["page"],
                "section": item["section"],
                "snippet": item["text"][:500],
                "score": item["score"],
            }
            for item in contexts
        ]
        return QueryResponse(
            request_id=request.state.request_id,
            query=payload.query,
            answer=answer,
            citations=citations,
            abstained=answer == ABSTENTION,
            stage_latencies={"embedding_ms": embedding_ms, "retrieval_ms": round(retrieval_ms, 2),
                             "llm_ms": round(llm_ms, 2),
                             "total_ms": round((time.perf_counter() - started) * 1000, 2)},
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Query pipeline failed: {exc}") from exc
