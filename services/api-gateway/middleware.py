"""Request metrics and structured request logging for the API gateway."""
import json
import logging
import time
import uuid

from fastapi import Request
from prometheus_client import Counter, Histogram
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("policypulse.api")
REQUESTS = Counter("http_requests_total", "HTTP requests", ["method", "path", "status"])
REQUEST_DURATION = Histogram(
    "http_request_duration_seconds", "HTTP request duration", ["method", "path"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
STAGE_DURATION = Histogram(
    "stage_duration_seconds", "RAG pipeline stage duration in seconds", ["stage"],
)


class ObservabilityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            elapsed = time.perf_counter() - started
            path = request.url.path
            REQUESTS.labels(request.method, path, str(status)).inc()
            REQUEST_DURATION.labels(request.method, path).observe(elapsed)
            logger.info(json.dumps({
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "request_id": request_id,
                "service": "api-gateway",
                "method": request.method,
                "path": path,
                "status": status,
                "duration_ms": round(elapsed * 1000, 2),
            }))
