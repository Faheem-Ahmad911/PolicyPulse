#!/usr/bin/env bash
# Deploy the latest code on the production VM, with health check and rollback.
# Usage (on the VM):  ./deploy/deploy.sh [branch]      default branch: main
set -euo pipefail

BRANCH="${1:-main}"
APP_DIR="${APP_DIR:-/opt/policypulse}"
COMPOSE=(docker compose -f docker-compose.yml -f docker-compose.prod.yml)

cd "$APP_DIR"
DOMAIN="$(grep -E '^PUBLIC_DOMAIN=' .env | cut -d= -f2- | tr -d '"'"'"' \r')"
if [ -z "$DOMAIN" ]; then
  echo "PUBLIC_DOMAIN is not set in $APP_DIR/.env" >&2
  exit 1
fi

PREV="$(git rev-parse HEAD)"
echo "==> Deploying origin/$BRANCH (current: ${PREV:0:7})"
git fetch --quiet origin "$BRANCH"
# The server checkout is never edited by hand; .env and Docker volumes are untracked and untouched.
git checkout --quiet -B "$BRANCH" "origin/$BRANCH"
echo "==> Now at $(git rev-parse --short HEAD): $(git log -1 --format=%s)"

"${COMPOSE[@]}" up --build -d --remove-orphans

echo "==> Waiting for https://$DOMAIN/ready"
for _ in $(seq 1 30); do
  if curl -fsS --max-time 5 "https://$DOMAIN/ready" >/dev/null; then
    echo "==> Healthy. Deployed $(git rev-parse --short HEAD)."
    docker image prune -f >/dev/null
    exit 0
  fi
  sleep 10
done

echo "==> Health check failed; rolling back to ${PREV:0:7}" >&2
git checkout --quiet -B "$BRANCH" "$PREV"
"${COMPOSE[@]}" up --build -d --remove-orphans
exit 1
