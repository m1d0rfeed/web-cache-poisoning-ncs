# Test Plan

**Work package 04 — Testing, Automation, and Integration (Sergey Lashmanov)**

## 1. Objectives

The test suite proves five things using real application code, real containers
and real HTTP traffic:

1. The Flask application and the Docker laboratory are available and healthy.
2. Legitimate HTTP caching works in both environments (`MISS → HIT`).
3. Scenario A (Web Cache Poisoning) and Scenario B (Cache-Poisoned DoS) are
   reproducible in the vulnerable environment.
4. Both scenarios are prevented in the secure environment, including Host
   header and query-string edge cases.
5. Legitimate caching is preserved after mitigation, and a cached error
   disappears when the TTL expires.

Tests never fake results in the frontend: they inspect HTTP status codes,
response headers and HTML bodies returned by Nginx/Flask, and Docker state.

## 2. Test levels

| Level | File | Needs Docker? | What it checks |
|---|---|---|---|
| Unit (Flask in-process) | `tests/test_app_unit.py` | No | Routes, HTML content, 404 handling, caching/security headers, `ProxyFix` difference between modes, secure host allowlist |
| Security regression (unit + live) | `tests/test_security_regression.py` | Only live part | Secure-mode controls: forwarded-host ignored, unknown Host rejected, key separation, errors never cached, legitimate HIT preserved |
| Live integration | `tests/test_live_lab.py` | Yes | Container health, loopback-only publishing, health endpoint, public pages, cache lifecycle, cache reset, vulnerable Scenario A/B, secure prevention, TTL expiry |
| Orchestration / acceptance | `scripts/run-tests.sh`, `scripts/run-expiry-test.sh`, `scripts/demo.sh` | Yes | Clean deployment of both environments, full suite passes in both modes, end-to-end demonstration assertions |

## 3. Test environment

- Host: Kali Linux VM, Docker Engine 29.9.3, Docker Compose v5.7.0, Python
  3.14.8 with Flask 3.1.3, pytest 9.1.1 and requests 2.32.5 installed.
- Containers: `web-cache-poisoning-ncs-app-1` (Flask + Gunicorn) and
  `web-cache-poisoning-ncs-nginx-1` (Nginx 1.30.6, pinned digest).
- Base URL: `http://127.0.0.1:8088` (override with `BASE_URL`).
- Timeouts: cache TTL defaults to 300 s. The expiry test needs a short TTL and
  is therefore executed by a dedicated script that deploys the vulnerable
  environment with `CACHE_TTL_SECONDS=6`.

## 4. How to run

```bash
cd ~/web-cache-poisoning-ncs

# Complete suite: unit -> vulnerable stack -> secure stack (leaves secure running)
./scripts/run-tests.sh all          # or: make test

# Individual parts
./scripts/run-tests.sh unit         # Flask unit tests only
./scripts/run-tests.sh vulnerable   # deploy vulnerable, run live tests
./scripts/run-tests.sh secure       # deploy secure, run live tests

# Real expiry of a cache-poisoned error (short TTL, restores default stack)
./scripts/run-expiry-test.sh        # or: make test-expiry

# End-to-end demonstration (vulnerable attacks + secure retests)
./scripts/demo.sh                   # or: make demo
```

Pytest can also be run directly while a stack is deployed:

```bash
python3 -m pytest tests -v -rs
```

Mode-specific live tests are skipped automatically with an explicit reason when
the current environment is the other mode (for example, secure regression tests
report `requires secure mode (current mode: vulnerable)`).

## 5. Determinism and isolation

- Every live test that depends on a cold cache starts from
  `clean_cache`, which runs `scripts/reset-cache.sh`. The script restarts the
  Nginx container; because the cache directory is a `tmpfs`, the cache is empty
  afterwards. This removes timing dependence and makes results repeatable.
- Tests send requests only to `127.0.0.1:8088`. No external service is
  contacted. The attack payload uses the reserved `.example` domain.
- Each test asserts real values (`X-Cache-Status`, `X-Lab-Mode`, `X-Rendered-At`,
  `Cache-Control`, status code, headings, permanent link) rather than a
  simulated indicator.

## 6. Coverage matrix

| Requirement / risk | Test(s) |
|---|---|
| Flask backend works (pages, notice IDs, 404, observer, health, static) | `test_app_unit.py::test_home_page_renders_with_permanent_link`, `test_notice_page_renders_selected_notice`, `test_unknown_notice_returns_404_page`, `test_invalid_notice_id_returns_404`, `test_observer_page_is_never_cacheable`, `test_health_endpoint_reports_configuration`, `test_static_assets_are_served` |
| Cache headers and TTL are consistent | `test_public_pages_have_cache_headers`, `test_custom_cache_ttl_is_reflected_in_headers` |
| Security headers | `test_security_headers_are_present`, `test_live_lab.py::test_security_headers_on_public_page` |
| Docker containers are running and healthy | `test_live_lab.py::test_containers_are_running_and_healthy` |
| Only loopback is exposed; Flask is not published | `test_live_lab.py::test_nginx_is_published_on_loopback_only` |
| Application availability | `test_live_lab.py::test_public_pages_are_available`, `test_observer_page_is_available_and_uncached`, `test_health_endpoint_reports_lab_configuration` |
| Normal caching `MISS → HIT` for `/` and `/notice?id=1` | `test_home_page_normal_cache_lifecycle`, `test_notice_page_normal_cache_lifecycle` |
| Controlled cache reset works | `test_cache_reset_makes_the_cache_cold_again` |
| `BYPASS` for observer/health/static | `test_observer_page_is_available_and_uncached`, `test_secure_live_observer_and_health_bypass_cache` |
| Scenario A works in vulnerable mode | `test_vulnerable_web_cache_poisoning`, `test_app_unit.py::test_vulnerable_mode_builds_links_from_forwarded_host` |
| Scenario B works in vulnerable mode | `test_vulnerable_cache_poisoned_dos`, `test_app_unit.py::test_vulnerable_mode_error_response_has_no_no_store_header` |
| Cached error persists and expires with TTL | `test_vulnerable_cache_poisoned_dos` (persistence), `test_vulnerable_cached_error_expires_after_ttl` (expiry) |
| Scenario A is prevented in secure mode | `test_secure_web_cache_poisoning_is_prevented`, `test_secure_unknown_host_is_rejected`, `test_security_regression.py::test_secure_live_forwarded_host_does_not_poison_cache`, `test_secure_live_unknown_host_is_rejected_before_cache` |
| Scenario B is prevented in secure mode | `test_secure_cache_poisoned_dos_is_prevented`, `test_security_regression.py::test_secure_live_error_responses_are_never_cached` |
| Query strings are part of the cache key | `test_secure_live_cache_key_keeps_query_strings_separate`, `test_secure_legitimate_caching_is_preserved` |
| Legitimate caching preserved after mitigation | `test_secure_legitimate_caching_is_preserved`, `test_secure_live_legitimate_caching_still_works` |
| Application-level secure controls | `test_secure_mode_ignores_forwarded_host`, `test_secure_mode_rejects_unknown_host`, `test_secure_mode_error_responses_are_not_cacheable`, `test_secure_mode_keeps_public_pages_cacheable` |
| Regression: no stale cookies/personalised caching | `test_public_pages_have_cache_headers` (no `Set-Cookie`), `test_security_headers_on_public_page` |

## 7. Pass/fail criteria

- Exit code 0 from `scripts/run-tests.sh all`.
- Unit tests: all pass in any environment.
- Vulnerable run: all non-mode tests and all vulnerable-scenario tests pass;
  expiry test either passes (short TTL) or is skipped with the documented
  reason; secure-only tests are skipped with an explicit reason.
- Secure run: all non-mode tests, secure regression tests and prevention tests
  pass; vulnerable-only tests are skipped with an explicit reason.
- Expiry script: the dedicated pytest test passes with `CACHE_TTL_SECONDS=6`.
- No test may modify the application code or fabricate evidence.

## 8. Known limitations

- The expiry test is skipped in the 300-second default run to keep the suite
  fast; it is executed separately by `scripts/run-expiry-test.sh` (about 9 s).
- Tests assume the lab is already built (the orchestration script deploys both
  environments, which builds the image if needed).
- Docker health checks run every 5 seconds; the container-health test waits up
  to 15 seconds after a cache reset restart before asserting.
- Burp Suite verification is manual (see `docs/research/BURP_VERIFICATION.md`);
  the automated suite covers the same requests with cURL/requests.
