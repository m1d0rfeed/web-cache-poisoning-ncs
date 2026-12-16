#!/usr/bin/env bash
# =============================================================================
# Verify that a cache-poisoned error expires after the Nginx cache TTL.
# Work package 04 - Testing, Automation, and Integration (Sergey Lashmanov)
#
# The script deploys the vulnerable environment with a short TTL (6 seconds),
# runs the dedicated pytest test that waits for the entry to expire, and then
# restores the default vulnerable deployment (300 seconds).
# =============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON:-python3}"
SHORT_TTL="${SHORT_TTL:-6}"

echo "Deploying vulnerable environment with CACHE_TTL_SECONDS=${SHORT_TTL} ..."
CACHE_TTL_SECONDS="$SHORT_TTL" ./scripts/deploy.sh vulnerable >/dev/null

set +e
"$PYTHON_BIN" -m pytest tests/test_live_lab.py -k "expires_after_ttl" -v -rs --tb=short
TEST_RC=$?
set -e

echo
echo "Restoring the default vulnerable deployment (CACHE_TTL_SECONDS=300) ..."
./scripts/deploy.sh vulnerable >/dev/null

if [[ $TEST_RC -eq 0 ]]; then
  echo "Cache expiry test passed."
else
  echo "Cache expiry test FAILED (pytest exit code $TEST_RC)." >&2
fi
exit $TEST_RC
