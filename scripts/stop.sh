#!/usr/bin/env bash
# =============================================================================
# Stop the laboratory stack.
#
# Usage:
#   ./scripts/stop.sh              stop and remove the containers and network
#   ./scripts/stop.sh --volumes    additionally remove anonymous/named volumes
# =============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ "${1:-}" == "--volumes" ]]; then
  docker compose down --volumes --remove-orphans
else
  docker compose down --remove-orphans
fi

echo "Laboratory stopped."
