#!/usr/bin/env bash
# =============================================================================
# Show the exact differences between the vulnerable and secure Nginx configs.
# Work package 03 - Mitigation and Security Engineering (Sofia Pariiskaia)
# =============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "Nginx configuration diff: vulnerable (left) -> secure (right)"
echo "  nginx/vulnerable/default.conf.template"
echo "  nginx/secure/default.conf.template"
echo

# diff exits with code 1 when files differ, which is expected here.
diff -u nginx/vulnerable/default.conf.template nginx/secure/default.conf.template || true
