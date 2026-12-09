"""Query endpoint; mock mode provides the Day 2 integration contract."""
import logging
import os
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool
from shared.schemas import QueryRequest, QueryResponse
from services.api_gateway.mock_generator import generate_mock_answer
from services.api_gateway.middleware import STAGE_DURATION
from fastapi.responses import JSONResponse
from services.rag_engine.generator import ABSTENTION, LLMRateLimited, PolicyAnswerGenerator
from services.rag_engine.retriever import PolicyRetriever
from services.rag_engine.routing import infer_policy
from services.rag_engine.smalltalk import smalltalk_reply

logger = logging.getLogger("policypulse.query")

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
        policy_filter = payload.policy_filter or infer_policy(payload.query)
        contexts, embedding_ms, retrieval_ms = await run_in_threadpool(
            retriever.retrieve_timed, payload.query, payload.top_k, policy_filter
        )
        if not contexts and policy_filter and not payload.policy_filter:
            # The inferred policy had nothing relevant: fall back to searching every policy
            contexts, embedding_ms, retrieval_ms = await run_in_threadpool(
                retriever.retrieve_timed, payload.query, payload.top_k, None
            )
        STAGE_DURATION.labels("embedding").observe(embedding_ms / 1000)
        STAGE_DURATION.labels("retrieval").observe(retrieval_ms / 1000)

        llm_started = time.perf_counter()
        answer = await PolicyAnswerGenerator().generate(payload.query, contexts)
        llm_ms = (time.perf_counter() - llm_started) * 1000
        STAGE_DURATION.labels("llm").observe(llm_ms / 1000)
        # The model sometimes follows the abstention sentence with advice
        # ("...consult a financial source"); that is still an abstention.
        abstained = answer.strip().startswith(ABSTENTION)
        citations = [] if abstained else [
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
            abstained=abstained,
            stage_latencies={"embedding_ms": embedding_ms, "retrieval_ms": round(retrieval_ms, 2),
                             "llm_ms": round(llm_ms, 2),
                             "total_ms": round((time.perf_counter() - started) * 1000, 2)},
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
    except LLMRateLimited as exc:
        logger.warning("request %s rate limited: %s", request.state.request_id, exc)
        return JSONResponse(status_code=429, content={
            "code": "RATE_LIMITED",
            "message": "The assistant is getting a lot of questions right now. Please wait a few seconds and try again.",
        })
    except Exception as exc:
        # Full detail goes to the logs; clients get a stable code and a safe message
        logger.exception("request %s failed: %s", request.state.request_id, exc)
        return JSONResponse(status_code=503, content={
            "code": "LLM_UNAVAILABLE",
            "message": "The answer service is temporarily unavailable. Please try again in a moment.",
        })
