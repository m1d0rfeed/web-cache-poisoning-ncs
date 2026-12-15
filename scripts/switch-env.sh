#!/usr/bin/env bash
# =============================================================================
# Switch the laboratory between the vulnerable and the secure environment.
#
# Usage:
#   ./scripts/switch-env.sh vulnerable
#   ./scripts/switch-env.sh secure
#
# This is a thin wrapper around deploy.sh. Containers are recreated, so the
# previous environment's cache can never survive the switch.
# =============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 [vulnerable|secure]" >&2
  exit 2
fi

exec "$ROOT_DIR/scripts/deploy.sh" "$1"
