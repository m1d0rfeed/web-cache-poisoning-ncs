#!/usr/bin/env bash
# =============================================================================
# Run the automated test suite.
# Work package 04 - Testing, Automation, and Integration (Sergey Lashmanov)
#
# Usage:
#   ./scripts/run-tests.sh              unit + vulnerable + secure (full run)
#   ./scripts/run-tests.sh vulnerable   deploy vulnerable, run live tests
#   ./scripts/run-tests.sh secure       deploy secure, run live tests
#   ./scripts/run-tests.sh unit         in-process Flask tests only
#
# The full run leaves the SECURE environment deployed.
# =============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON:-python3}"
MODE="${1:-all}"
OVERALL_RC=0

run_step() {
  local title="$1"
  shift
  echo
  echo "############################################################################"
  echo "# ${title}"
  echo "############################################################################"
  set +e
  "$@"
  local rc=$?
  set -e
  if [[ $rc -ne 0 ]]; then
    echo "STEP FAILED: ${title} (exit code ${rc})" >&2
    OVERALL_RC=1
  fi
  return 0
}

run_unit() {
  "$PYTHON_BIN" -m pytest tests/test_app_unit.py -v -rs --tb=short
}

run_live() {
  "$PYTHON_BIN" -m pytest tests/test_security_regression.py tests/test_live_lab.py -v -rs --tb=short
}

case "$MODE" in
  unit)
    run_step "Unit tests: Flask application" run_unit
    ;;
  vulnerable)
    run_step "Deploy vulnerable environment" ./scripts/deploy.sh vulnerable
    run_step "Live tests: vulnerable environment" run_live
    ;;
  secure)
    run_step "Deploy secure environment" ./scripts/deploy.sh secure
    run_step "Live tests: secure environment" run_live
    ;;
  all)
    run_step "Unit tests: Flask application" run_unit
    run_step "Deploy vulnerable environment" ./scripts/deploy.sh vulnerable
    run_step "Live tests: vulnerable environment" run_live
    run_step "Deploy secure environment" ./scripts/deploy.sh secure
    run_step "Live tests: secure environment" run_live
    ;;
  *)
    echo "Usage: $0 [all|vulnerable|secure|unit]" >&2
    exit 2
    ;;
esac

echo
if [[ $OVERALL_RC -eq 0 ]]; then
  echo "TEST RUN COMPLETED SUCCESSFULLY (mode: ${MODE})."
else
  echo "TEST RUN FINISHED WITH FAILURES (mode: ${MODE})." >&2
fi
exit $OVERALL_RC
