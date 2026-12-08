#!/usr/bin/env bash
# Index the policy PDFs into the running Qdrant from a one-off container.
# Temporary until the ingestion service has its own image (plan task A2).
# Usage (on the VM, stack running):  ./deploy/ingest.sh [--recreate]
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/policypulse}"
cd "$APP_DIR"
NETWORK="$(docker network ls --format '{{.Name}}' | grep -m1 'policypulse_network$')"

docker run --rm \
  --network "$NETWORK" \
  -v "$APP_DIR":/app -w /app \
  -v policypulse_pip_cache:/root/.cache/pip \
  -v policypulse_hf_cache:/root/.cache/huggingface \
  -e QDRANT_HOST=qdrant -e QDRANT_PORT=6333 -e PYTHONPATH=/app \
  python:3.11-slim sh -c '
    pip install -q --index-url https://download.pytorch.org/whl/cpu torch &&
    pip install -q -r services/ingestion/requirements.txt &&
    python services/ingestion/ingest.py "$@"' ingest "$@"
