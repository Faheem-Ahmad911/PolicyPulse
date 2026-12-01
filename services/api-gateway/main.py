"""FastAPI application for the PolicyPulse query gateway."""
import logging

from fastapi import FastAPI
from prometheus_client import make_asgi_app

from services.api_gateway.middleware import ObservabilityMiddleware
from services.api_gateway.routes.health import router as health_router
from services.api_gateway.routes.query import router as query_router

logging.basicConfig(level=logging.INFO, format="%(message)s")
app = FastAPI(title="PolicyPulse API Gateway", version="0.1.0")
app.add_middleware(ObservabilityMiddleware)
app.include_router(health_router)
app.include_router(query_router)
app.mount("/metrics", make_asgi_app())
