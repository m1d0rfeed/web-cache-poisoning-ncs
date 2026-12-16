# Mitigation and Security Engineering

**Work package 03 — Mitigation and Security Engineering (Sofia Pariiskaia)**

This document explains every change that turns the vulnerable laboratory into
the secure one. For each change it records the original behaviour, the security
problem, the exact configuration change, why the change is necessary, how it
prevents the attack, and the limitations or trade-offs. The guiding rule was:
**fix the root causes and keep legitimate caching enabled.**

Files owned by this work package:

- `nginx/secure/default.conf.template` — secure reverse proxy configuration
- `app/app.py` — application-side controls selected by `LAB_MODE=secure`
- `tests/test_security_regression.py` — automated regression tests
- `scripts/diff-configs.sh` — shows the full Nginx configuration difference
- `docs/architecture/06_mitigated_request_processing.png` — mitigated flow

## 1. Mitigation overview

![Mitigated request processing](06_mitigated_request_processing.png)

*Figure 6 — Mitigated request processing in the secure environment (source: `docs/architecture/06_mitigated_request_processing.png`).*

| # | Change | Layer | Root cause addressed |
|---|---|---|---|
| 1 | Default server returns `444` for unknown `Host` values | Nginx | Host header validation; poisoned hosts never reach Flask or generated links |
| 2 | Application server restricted to `127.0.0.1` and `localhost` | Nginx | Same |
| 3 | `X-Forwarded-Host` overwritten with `$http_host` instead of forwarding the client value | Nginx | Scenario A: unkeyed header influencing the response |
| 4 | Cache key includes `$is_args$args` | Nginx | Scenario B: query string missing from the cache key |
| 5 | `proxy_cache_valid 404` removed; only `200` is cacheable | Nginx | Scenario B: error responses stored for the whole TTL |
| 6 | `ProxyFix` trust disabled and application host allowlist added | Flask | Scenario A: defence in depth if Nginx rules regress |
| 7 | `Cache-Control: no-store` on 4xx responses | Flask | Scenario B: defence in depth if a cache rule is re-added |

## 2. Change-by-change reasoning

### 2.1 Reject unknown `Host` headers (default server)

**Original behaviour.** The vulnerable configuration has a single server block
with `listen 8080 default_server; server_name _;`. Any `Host` header is
accepted, reaches Flask and becomes the base of generated absolute URLs.

**Security problem.** An attacker can send `Host: campus-notices.example`.
Because the `Host` header is not part of an attacker-controlled cache key
unless the proxy normalises it, host-based attacks (Host header injection,
password-reset link poisoning, cache poisoning) become possible. Absolute URLs
generated from an arbitrary host cannot be trusted.

**Exact change** (`nginx/secure/default.conf.template`):

```nginx
# Default server: reject requests with an unknown Host header.
server {
    listen 8080 default_server;
    server_name _;
    return 444;
}

server {
    listen 8080;
    server_name 127.0.0.1 localhost;
    ...
}
```

**Why it is necessary.** Only requests addressed to the legitimate laboratory
hosts may reach the application. `444` is an Nginx-specific status that closes
the connection without sending a response, so no error page is cacheable and no
cache entry is created.

**How it prevents the attack.** Requests with `Host: campus-notices.example`
never reach the application server block, so the host cannot influence any
generated link or the cache. The configured `server_name` values also define
the only hosts that can appear in the cache key.

**Limitations and trade-offs.** The laboratory is accessed as
`http://127.0.0.1:8088` or `http://localhost:8088`; adding a custom hostname
(such as `lab.internal`) requires extending `server_name` in Nginx and
`ALLOWED_HOSTS` for Flask. A production deployment behind another proxy must
ensure the outermost edge also validates `Host` and sets the real host.

### 2.2 Never forward client-supplied forwarding headers

**Original behaviour.** Nginx copied the client header to Flask:

```nginx
proxy_set_header X-Forwarded-Host $http_x_forwarded_host;
```

Flask in `LAB_MODE=vulnerable` enabled `ProxyFix(x_host=1, ...)`, so the header
became the request host and the permanent link was rendered as
`http://campus-notices.example/`.

**Security problem (Scenario A).** `X-Forwarded-Host` was an unkeyed input that
changed the response body. One request cached a modified `200` page for all
visitors for 300 seconds.

**Exact change:**

```nginx
# FIX (Scenario A): never forward client-supplied forwarding headers.
proxy_set_header X-Forwarded-Host $http_host;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

`$http_host` is the host that Nginx has already matched against
`server_name 127.0.0.1 localhost`, so the value is validated by construction.
The incoming `X-Forwarded-Host` is ignored.

**Why it is necessary.** The proxy is the trust boundary. Values that only a
trusted proxy may set must be overwritten at that boundary, never passed
through from the client.

**How it prevents the attack.** Even if Flask still used `ProxyFix`, the host it
would receive is the legitimate host. The response no longer depends on any
attacker-controlled header, so the cache key does not need to include it.

**Limitations and trade-offs.** If the laboratory is placed behind an
additional trusted load balancer in the future, the real client host and scheme
must be restored with a correctly scoped `map`/`real_ip` configuration instead
of trusting arbitrary headers. Caching is unchanged: legitimate pages still hit
the cache.

### 2.3 Include the query string in the cache key

**Original behaviour.** `proxy_cache_key "$scheme$host$uri";` ignored the query
string, so `/notice?id=1`, `/notice?id=2` and `/notice?id=999` shared one entry.

**Security problem (Scenario B).** A 404 for the non-existent `id=999` was
stored under the key `/notice` and served to visitors requesting the valid
`id=1`. The same flaw also served notice 1 when notice 2 was requested — a
content mix-up even without an attacker.

**Exact change:**

```nginx
# FIX (Scenario B): include the query string in the cache key.
proxy_cache_key "$scheme$host$uri$is_args$args";
```

**Why it is necessary.** Every request component that selects a different
resource must be part of the cache key. The `id` argument is the resource
selector of the notice page.

**How it prevents the attack.** `/notice?id=1` and `/notice?id=999` now have
different keys and separate cache entries. An error cached for `id=999` cannot
be returned for `id=1`. Distinct valid notices are also cached separately.

**Limitations and trade-offs.** Query parameters that do not affect the content
(such as marketing parameters) lower the hit ratio because each variant is
cached separately. A production design can normalise the key (for example keep
only an allowlist of meaningful arguments) instead of dropping all arguments.
The laboratory uses the full query string for simplicity and correctness.

### 2.4 Cache only successful responses

**Original behaviour.**

```nginx
proxy_cache_valid 200 ${CACHE_TTL_SECONDS}s;
proxy_cache_valid 404 ${CACHE_TTL_SECONDS}s;
```

**Security problem (Scenario B).** Error responses were stored for the full
TTL (300 s). Combined with the key collision, one request made the valid page
unavailable to all visitors.

**Exact change:**

```nginx
# FIX (Scenario B): only successful responses are cacheable.
proxy_cache_valid 200 ${CACHE_TTL_SECONDS}s;
```

**Why it is necessary.** Errors are often transient or request-specific and
must not be frozen in a shared cache. Nginx does not cache status codes that
are not listed in `proxy_cache_valid` (unless `any` is used, which it is not).

**How it prevents the attack.** A 404 for `/notice?id=999` is never stored
(`X-Cache-Status: MISS` on every attempt) and cannot affect other URLs. The
valid notice is rendered normally (`200 MISS` then `200 HIT`).

**Limitations and trade-offs.** Legitimate caching of `200` pages is fully
preserved (`X-Cache-Status: HIT`). `301/302` redirects are not cached in this
lab because the application does not use them; a production site may add
`proxy_cache_valid 301 302 10m;` for permanent redirects. Error responses still
cost a Flask request each time, which is acceptable and safer than caching them.

### 2.5 Defence in depth in Flask: disable forwarded-host trust and validate the host

**Original behaviour.** In vulnerable mode:

```python
if MODE == "vulnerable":
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
```

No host validation was performed in the application.

**Security problem.** The application blindly accepted a host value supplied by
an intermediary. If Nginx were misconfigured again, the application would
immediately become poisonable again.

**Exact change.** In secure mode `ProxyFix` is not installed. `before_request`
validates the hostname (port stripped) against `ALLOWED_HOSTS` (default
`127.0.0.1,localhost`) and returns `400` for any other value:

```python
if MODE == "secure":
    hostname = (request.host or "").split(":")[0].strip().lower()
    if hostname not in ALLOWED_HOSTS:
        abort(400)
```

**Why it is necessary.** Security controls should not depend on a single layer.
The application enforces its own invariant: it generates absolute URLs only
from an approved host.

**How it prevents the attack.** Even if an attacker could reach Flask directly
with `X-Forwarded-Host` or a forged `Host`, the application ignores the
forwarded header (no `ProxyFix`) and rejects an unapproved `Host` with `400`.

**Limitations and trade-offs.** `ALLOWED_HOSTS` must be updated when the lab is
deployed under a different hostname. Because the Flask port is not published
(only Nginx can reach it on the internal Docker network), this control is a
second line of defence rather than the primary one.

### 2.6 Explicit `Cache-Control: no-store` on error responses

**Original behaviour.** Error responses had no `Cache-Control` header. That was
harmless for a browser, but allowed the vulnerable Nginx rule to cache 404s.

**Security problem.** An intermediary could legally store an error response and
reuse it for other users.

**Exact change.** In secure mode every response with status `>= 400`
(`404`, `400`) receives `Cache-Control: no-store` in `after_request`. Public
`200` pages keep `Cache-Control: public, max-age=<TTL>`. `/lab` and `/healthz`
remain `no-store`.

**Why it is necessary.** It tells every cache on the path — including future
ones — that error responses are not reusable. Nginx respects upstream
`Cache-Control: no-store` by default.

**How it prevents the attack.** A second, independent reason why 404 responses
cannot be stored. The regression test verifies `Cache-Control: no-store` and
`X-Cache-Status: MISS` on repeated requests to `/notice?id=999`.

**Limitations and trade-offs.** `no-store` on errors slightly increases load
during an outage (each failing request reaches Flask), which is negligible and
preferable to serving stale errors. Public error pages remain informative for
users.

## 3. What was deliberately not changed

- **Caching is still enabled.** `proxy_cache campus_cache;` and
  `proxy_cache_valid 200` remain active. Both `/` and `/notice?id=1` return
  `MISS` on the first request and `HIT` on the second, with a stable
  `X-Rendered-At` and the configured `Cache-Control`.
- **The cache TTL is preserved.** `CACHE_TTL_SECONDS` (default 300 seconds)
  controls both Nginx and Flask in both environments.
- **The application and UI are the same.** The same image and templates are
  used; only `LAB_MODE` changes behaviour.
- **The observer remains uncached** (`BYPASS`) so it can measure the real state
  of public pages.
- **A cache reset is still needed for deterministic labs.** Switching
  environments recreates the containers and therefore starts with an empty
  cache.

## 4. Before/after configuration comparison

Functional diff (comments and blank lines omitted; full diff via
`./scripts/diff-configs.sh` and screenshot `18_config_changes_diff.png`):

```diff
--- nginx/vulnerable/default.conf.template
+++ nginx/secure/default.conf.template
@@ server block @@
 server {
     listen 8080 default_server;
     server_name _;
+    return 444;
+}
+server {
+    listen 8080;
+    server_name 127.0.0.1 localhost;
     ...
-    proxy_set_header X-Forwarded-Host $http_x_forwarded_host;
+    proxy_set_header X-Forwarded-Host $http_host;
     ...
@@ location / @@
         proxy_pass http://campus_app;
         proxy_cache campus_cache;
-        proxy_cache_key "$scheme$host$uri";
+        proxy_cache_key "$scheme$host$uri$is_args$args";
         proxy_cache_valid 200 ${CACHE_TTL_SECONDS}s;
-        proxy_cache_valid 404 ${CACHE_TTL_SECONDS}s;
         add_header X-Cache-Status $upstream_cache_status always;
         add_header X-Lab-Mode "vulnerable" always;   # "secure" in secure config
     }
```

| Directive | Vulnerable | Secure | Effect of the change |
|---|---|---|---|
| `server` blocks | 1 permissive default | default `return 444` + allowed-hosts server | Unknown hosts rejected before cache/app |
| `server_name` | `_` | `127.0.0.1 localhost` | Host allowlist |
| `proxy_set_header X-Forwarded-Host` | `$http_x_forwarded_host` | `$http_host` | Client value ignored; validated host used |
| `proxy_cache_key` | `$scheme$host$uri` | `$scheme$host$uri$is_args$args` | Query string becomes part of the key |
| `proxy_cache_valid` | `200` + `404` | `200` only | Errors never cached |
| Flask `ProxyFix` | enabled | disabled | App does not trust `X-Forwarded-*` |
| Flask host check | none | `ALLOWED_HOSTS` → `400` | App-level allowlist |
| Flask 4xx `Cache-Control` | not sent | `no-store` | Errors explicitly non-cacheable |

## 5. Security retesting

The secure environment was retested with the same attack requests used against
the vulnerable environment. Actual results:

| Retest | Command / test | Result |
|---|---|---|
| Scenario A attack request | `GET /` with `X-Forwarded-Host: campus-notices.example` | `200 MISS`, permanent link stays `http://127.0.0.1:8088/`; response cached clean (`HIT` for the next visitor) |
| Scenario A Host forgery | `Host: campus-notices.example` | connection closed by Nginx (curl exit code 52, `Empty reply from server`), cache untouched |
| Scenario B poison request | `GET /notice?id=999` twice | `404`, `Cache-Control: no-store`, `X-Cache-Status: MISS` on both attempts (never cached) |
| Scenario B legitimate page | `GET /notice?id=1` twice | `200 MISS` with the correct heading, then `200 HIT` with the correct heading |
| Distinct notices | `GET /notice?id=2` | own cache entry, heading "Scheduled Wi-Fi maintenance in the Main Building" |
| Legitimate caching | `/` and `/notice?id=1` | `MISS → HIT`, stable `X-Rendered-At`, `Cache-Control: public, max-age=300` |
| Observer/health | `/lab`, `/healthz`, `/static/css/style.css` | `200`, `BYPASS`, `Cache-Control: no-store` for lab/health |

Automated verification (work package 03 and 04):

- `tests/test_security_regression.py`: 5 secure-mode unit tests and 6 secure live
  tests — all passed in the secure run.
- `tests/test_live_lab.py` secure subset: both attack retests and legitimate
  caching checks — all passed.
- Full suite in the secure environment: **47 passed, 3 skipped** (the 3 skipped
  tests are the vulnerable-only scenario tests, skipped by design).
- Full suite in the vulnerable environment: **16 passed, 11 skipped** (secure
  tests skipped; both vulnerability scenarios passed).
- Short-TTL expiry test (`./scripts/run-expiry-test.sh`): **1 passed** in about
  9 seconds.

Screenshots: `18_config_changes_diff.png`, `19_secure_retest_wcp.png`,
`20_secure_retest_cpdos.png`, `21_observer_secure.png`,
`24_pytest_secure_full.png`.

## 6. Further hardening (out of scope but recommended in production)

- Add TLS at the edge and HSTS; the lab uses plain HTTP on loopback only.
- Monitor cache status ratios and alert on sudden spikes of cached `4xx/5xx`
  responses (even though they are no longer cached here).
- Restrict `proxy_cache_valid` to statuses that are explicitly understood and
  add `proxy_no_cache`/`proxy_cache_bypass` rules for authenticated or
  personalised responses (for example `$http_authorization`, `$cookie_*`).
- Keep the application and Nginx patched; pin images by digest and rebuild
  regularly.
- Run automated cache-poisoning regression tests (this test suite) in CI.

## 7. Conclusion

The secure configuration closes both root causes at the proxy layer and adds
application-level defence in depth. It does **not** disable caching: legitimate
pages are still served from the Nginx cache with `HIT` responses and the same
TTL, while both attack requests fail and leave the cache in a clean state.
