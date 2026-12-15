#!/usr/bin/env bash
# =============================================================================
# Show the health of the laboratory stack and probe the public endpoints.
# =============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

BASE_URL="${BASE_URL:-http://127.0.0.1:8088}"

echo "== Docker Compose services =="
docker compose ps --format "table {{.Name}}\t{{.Service}}\t{{.Status}}\t{{.Ports}}"

echo
echo "== Endpoint checks =="
for path in /healthz /lab / /notice?id=1; do
  code="$(curl -sS -o /dev/null -w '%{http_code}' "$BASE_URL$path")"
  printf '%-16s -> HTTP %s\n' "$path" "$code"
done

echo
echo "== /healthz response =="
curl -fsS "$BASE_URL/healthz"
echo
