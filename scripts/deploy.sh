#!/usr/bin/env bash
# =============================================================================
# Deploy the Web Cache Poisoning laboratory stack.
#
# Usage:
#   ./scripts/deploy.sh [vulnerable|secure]
#
# Environment variables:
#   CACHE_TTL_SECONDS  cache lifetime in seconds (default: 300)
#   ALLOWED_HOSTS      host allowlist for secure mode (default: 127.0.0.1,localhost)
#
# The script always recreates the containers, so switching modes never keeps a
# cache entry from the previous environment.
# =============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

MODE="${1:-vulnerable}"
case "$MODE" in
  vulnerable|secure) ;;
  *)
    echo "Usage: $0 [vulnerable|secure]" >&2
    exit 2
    ;;
esac

if [[ ! -f "nginx/$MODE/default.conf.template" ]]; then
  echo "ERROR: nginx/$MODE/default.conf.template is missing." >&2
  echo "The secure Nginx configuration is added by the mitigation work package (03)." >&2
  exit 1
fi

export LAB_MODE="$MODE"
export CACHE_TTL_SECONDS="${CACHE_TTL_SECONDS:-300}"
export ALLOWED_HOSTS="${ALLOWED_HOSTS:-127.0.0.1,localhost}"
BASE_URL="${BASE_URL:-http://127.0.0.1:8088}"

echo "Deploying laboratory in '${MODE}' mode (cache TTL: ${CACHE_TTL_SECONDS}s)..."
docker compose up -d --build --force-recreate --remove-orphans

wait_healthy() {
  local service="$1" cid status
  for _ in $(seq 1 60); do
    cid="$(docker compose ps -q "$service" 2>/dev/null || true)"
    if [[ -n "$cid" ]]; then
      status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$cid" 2>/dev/null || echo starting)"
      if [[ "$status" == "healthy" ]]; then
        return 0
      fi
      if [[ "$status" == "unhealthy" || "$status" == "exited" ]]; then
        echo "ERROR: service '$service' is $status." >&2
        docker compose logs --tail=40 "$service" >&2 || true
        return 1
      fi
    fi
    sleep 1
  done
  echo "ERROR: timed out waiting for '$service' to become healthy." >&2
  docker compose logs --tail=40 "$service" >&2 || true
  return 1
}

wait_healthy app
wait_healthy nginx

if ! HEALTH="$(curl -fsS --max-time 5 "$BASE_URL/healthz")"; then
  echo "ERROR: the lab is not reachable at $BASE_URL." >&2
  docker compose ps >&2 || true
  docker compose logs --tail=30 nginx >&2 || true
  exit 1
fi

echo
docker compose ps --format "table {{.Name}}\t{{.Service}}\t{{.Status}}\t{{.Ports}}"
echo
echo "Health check: $HEALTH"
echo "Notice board : $BASE_URL/"
echo "Lab observer : $BASE_URL/lab"
