#!/usr/bin/env bash
# =============================================================================
# Clear the Nginx proxy cache (controlled cache invalidation).
#
# The cache directory is a tmpfs inside the nginx container, so restarting the
# container removes every stored response and resets the cache manager state.
# The script waits until the public health endpoint answers again.
# =============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

BASE_URL="${BASE_URL:-http://127.0.0.1:8088}"

docker compose restart nginx >/dev/null 2>&1

for _ in $(seq 1 60); do
  if curl -fsS -o /dev/null --max-time 2 "$BASE_URL/healthz" 2>/dev/null; then
    echo "Cache cleared: nginx restarted with an empty in-memory cache."
    exit 0
  fi
  sleep 0.25
done

echo "ERROR: nginx did not become ready after the cache reset." >&2
exit 1
