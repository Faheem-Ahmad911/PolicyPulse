"""Query endpoint; mock mode provides the Day 2 integration contract."""
import os
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Request
from shared.schemas import QueryRequest, QueryResponse
from services.api_gateway.mock_generator import generate_mock_answer
from services.api_gateway.middleware import STAGE_DURATION

router = APIRouter(prefix="/api/v1", tags=["query"])


@router.post("/query", response_model=QueryResponse)
async def query(payload: QueryRequest, request: Request):
    """Return the gateway mock until the retrieval engine is integrated."""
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
    from fastapi import HTTPException
    raise HTTPException(status_code=503, detail="Real retrieval and generation are not integrated yet")
