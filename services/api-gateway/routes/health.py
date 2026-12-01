"""Liveness and dependency readiness endpoints."""
import os

import httpx
from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    """Liveness probe; reports whether the process is serving requests."""
    return {"status": "ok", "service": "api-gateway"}


@router.get("/ready")
async def ready():
    """Readiness probe includes Qdrant availability."""
    qdrant_url = os.getenv("QDRANT_URL", "http://localhost:6333").rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            response = await client.get(f"{qdrant_url}/readyz")
            response.raise_for_status()
        return {"status": "ready", "qdrant": "available"}
    except (httpx.HTTPError, ValueError):
        from fastapi import HTTPException
        raise HTTPException(status_code=503, detail={"status": "not_ready", "qdrant": "unavailable"})
