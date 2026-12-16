#!/usr/bin/env bash
# =============================================================================
# Complete end-to-end demonstration of the laboratory.
# Work package 04 - Testing, Automation, and Integration (Sergey Lashmanov)
#
# 1. Deploys the vulnerable environment.
# 2. Runs Scenario A (Web Cache Poisoning) and Scenario B (Cache-Poisoned DoS).
# 3. Switches to the secure environment.
# 4. Retests both attack requests with cURL and shows that they fail while
#    legitimate caching still works.
# =============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

BASE_URL="${BASE_URL:-http://127.0.0.1:8088}"
POISON_HOST="campus-notices.example"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

banner() { printf '\n\n############################################################################\n# %s\n############################################################################\n' "$*"; }
header() {
  local name="$1" file="$2"
  { grep -iE "^${name}:" "$file" | tr -d '\r' | tail -n 1 | sed 's/^[^:]*:[[:space:]]*//'; } || true
}
status_code() { head -n 1 "$1" | tr -d '\r' | awk '{print $2}'; }
canonical() { { grep -o 'id="canonical-link">[^<]*' "$1" | head -n 1 | sed 's/.*>//'; } || true; }

banner "1. Deploy the VULNERABLE environment"
./scripts/deploy.sh vulnerable

banner "2. Scenario A - Web Cache Poisoning (vulnerable)"
./scripts/poc_scenario_a.sh

banner "3. Scenario B - Cache-Poisoned Denial of Service (vulnerable)"
./scripts/poc_scenario_b.sh

banner "4. Switch to the SECURE environment"
./scripts/deploy.sh secure

banner "5. Retest Scenario A - X-Forwarded-Host must be ignored"
./scripts/reset-cache.sh
curl -sS -D "$TMP_DIR/a_att.h" -o "$TMP_DIR/a_att.b" -A "attacker-client" \
  -H "X-Forwarded-Host: $POISON_HOST" "$BASE_URL/"
curl -sS -D "$TMP_DIR/a_vic.h" -o "$TMP_DIR/a_vic.b" -A "independent-visitor" "$BASE_URL/"
echo "Attacker request : HTTP $(status_code "$TMP_DIR/a_att.h"), cache $(header X-Cache-Status "$TMP_DIR/a_att.h"), link $(canonical "$TMP_DIR/a_att.b")"
echo "Visitor request  : HTTP $(status_code "$TMP_DIR/a_vic.h"), cache $(header X-Cache-Status "$TMP_DIR/a_vic.h"), link $(canonical "$TMP_DIR/a_vic.b")"
if [[ "$(canonical "$TMP_DIR/a_vic.b")" == "$BASE_URL/" && "$(header X-Cache-Status "$TMP_DIR/a_vic.h")" == "HIT" ]] \
   && ! grep -q "$POISON_HOST" "$TMP_DIR/a_vic.b"; then
  echo "MITIGATED: the poisoned host does not appear and legitimate caching still works."
else
  echo "ERROR: Scenario A was not mitigated." >&2
  exit 1
fi

banner "6. Retest scenario A - unknown Host header must be rejected"
if curl -sS -o /dev/null -H "Host: $POISON_HOST" "$BASE_URL/" 2>/dev/null; then
  echo "ERROR: request with an unknown Host header was not rejected." >&2
  exit 1
else
  echo "REJECTED: Nginx closed the connection for Host: $POISON_HOST (default server, HTTP 444)."
fi

banner "7. Retest Scenario B - error responses must not be cached"
./scripts/reset-cache.sh
for attempt in 1 2; do
  curl -sS -D "$TMP_DIR/b_err_$attempt.h" -o "$TMP_DIR/b_err_$attempt.b" -A "attacker-client" "$BASE_URL/notice?id=999"
  echo "Poison attempt $attempt : HTTP $(status_code "$TMP_DIR/b_err_$attempt.h"), cache $(header X-Cache-Status "$TMP_DIR/b_err_$attempt.h"), Cache-Control: $(header Cache-Control "$TMP_DIR/b_err_$attempt.h")"
done
curl -sS -D "$TMP_DIR/b_ok.h" -o "$TMP_DIR/b_ok.b" -A "independent-visitor" "$BASE_URL/notice?id=1"
curl -sS -D "$TMP_DIR/b_ok2.h" -o "$TMP_DIR/b_ok2.b" -A "independent-visitor" "$BASE_URL/notice?id=1"
echo "Visitor request 1 : HTTP $(status_code "$TMP_DIR/b_ok.h"), cache $(header X-Cache-Status "$TMP_DIR/b_ok.h")"
echo "Visitor request 2 : HTTP $(status_code "$TMP_DIR/b_ok2.h"), cache $(header X-Cache-Status "$TMP_DIR/b_ok2.h")"
if [[ "$(status_code "$TMP_DIR/b_ok.h")" == "200" && "$(header X-Cache-Status "$TMP_DIR/b_ok2.h")" == "HIT" ]] \
   && grep -q "Library extended hours" "$TMP_DIR/b_ok2.b" \
   && [[ "$(header X-Cache-Status "$TMP_DIR/b_err_2.h")" == "MISS" ]]; then
  echo "MITIGATED: errors are never cached, the valid notice is available, and legitimate caching still works."
else
  echo "ERROR: Scenario B was not mitigated." >&2
  exit 1
fi

banner "8. Observer page"
curl -sS -D "$TMP_DIR/lab.h" -o /dev/null "$BASE_URL/lab"
echo "GET /lab : HTTP $(status_code "$TMP_DIR/lab.h"), cache $(header X-Cache-Status "$TMP_DIR/lab.h"), Cache-Control: $(header Cache-Control "$TMP_DIR/lab.h")"
echo "Open http://127.0.0.1:8088/lab in a browser to probe both pages interactively."

banner "Demonstration finished"
echo "The secure environment remains deployed."
