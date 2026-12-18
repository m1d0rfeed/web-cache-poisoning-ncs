# Root Cause Analysis

**Work package 02 — Vulnerability Research (Ilvina Akhmetzianova)**

## 1. Summary

Both laboratory vulnerabilities are caused by the same general problem — the
cache stores a response for a request it does not fully describe — but the
untrusted input and the security consequence are different.

| Question | Scenario A — Web Cache Poisoning | Scenario B — Cache-Poisoned DoS |
|---|---|---|
| Unkeyed input | HTTP header `X-Forwarded-Host` | Query argument `id` in `/notice?id=...` |
| Why the cache ignores it | Cache key is `$scheme$host$uri` and does not include the header | Cache key is `$scheme$host$uri` and does not include `$args` |
| Role of the application | `ProxyFix` trusts the header and renders it into the permanent link | Returns a 404 page when `id` is unknown; error is cacheable |
| Role of the cache policy | Stores any `200` response for 300 s | Also stores `404` responses for 300 s |
| Cached object | A `200` page with an attacker-selected permanent link | A `404` error page that belongs to a different request |
| Security consequence | Integrity of content served to all visitors | Availability of the valid notice page for all visitors |
| Primary CWE | CWE-349 | CWE-444 (configuration: CWE-16, CWE-754) |
| CVSS v3.1 (lab assumptions) | 4.0 Medium (`AV:N/AC:H/PR:N/UI:N/S:C/C:N/I:L/A:N`) | 7.5 High (`AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H`) |
| Trigger | Cold cache + one request with header | Cold cache + one request with invalid `id` |
| Recovery | TTL expiry or cache reset | TTL expiry or cache reset |

## 2. Causal chain

### Scenario A — Web Cache Poisoning

```text
Attacker controls X-Forwarded-Host
        │
        ▼
Nginx forwards header unchanged (proxy_set_header X-Forwarded-Host $http_x_forwarded_host)
        │
        ▼
Flask ProxyFix sets request host = header value
        │
        ▼
url_for(..., _external=True) builds http://campus-notices.example/...
        │
        ▼
HTML contains the attacker value in the permanent link          ← response is cacheable (200)
        │
        ▼
Nginx stores response under key "$scheme$host$uri"              ← header is not in the key
        │
        ▼
Every visitor receives the modified cached response              ← integrity impact
```

Three conditions are necessary and sufficient: the header must be **forwarded**,
**trusted** by the origin and **absent from the cache key**. Removing any one of
them breaks the attack.

### Scenario B — Cache-Poisoned DoS

```text
Attacker controls the query string (?id=999)
        │
        ▼
Nginx computes cache key "$scheme$host$uri" = http://127.0.0.1:8088/notice
        │
        ├── key empty → MISS → forward full request (including ?id=999) to Flask
        │                        │
        │                        ▼
        │                 Flask returns 404 (no Cache-Control: no-store)
        │                        │
        │                        ▼
        │                 Nginx caches 404 under key /notice for the whole TTL
        │
        ▼
Visitor requests /notice?id=1
        │
        ▼
Nginx computes the same key /notice → HIT → serves cached 404   ← availability impact
```

Two configuration choices are necessary: the **key must omit the query
string** and **404 responses must be cacheable**. The lack of `no-store` on
errors in the vulnerable application is a third contributing factor.

## 3. Why the laboratory is deterministic

In production, cache poisoning often requires timing: the attacker must hit the
cache when the entry is missing or expired. The lab removes this variable with
an explicit controlled reset (`./scripts/reset-cache.sh`), which restarts Nginx
and clears the `tmpfs` cache. The attack then works on the first request every
time. The timing caveat is recorded in the CVSS assumptions (`AC:H` for
Scenario A, `AC:L` under the stated assumption for Scenario B).

## 4. Fix mapping

| Root cause | Exact fix | Where |
|---|---|---|
| Client-supplied `X-Forwarded-Host` is forwarded | `proxy_set_header X-Forwarded-Host $http_host;` and removal of `$http_x_forwarded_host` | `nginx/secure/default.conf.template` |
| Arbitrary `Host` reaches the application | Default server `return 444;`; application server `server_name 127.0.0.1 localhost;` | `nginx/secure/default.conf.template` |
| Application trusts the forwarded header | `ProxyFix` is not enabled in secure mode; `before_request` validates hostname against `ALLOWED_HOSTS` | `app/app.py` (`LAB_MODE=secure`) |
| Query string missing from cache key | `proxy_cache_key "$scheme$host$uri$is_args$args";` | `nginx/secure/default.conf.template` |
| 404 responses are cached | Remove `proxy_cache_valid 404 ...`; only `proxy_cache_valid 200 ...` remains | `nginx/secure/default.conf.template` |
| Error responses lack explicit cache policy | `Cache-Control: no-store` on 4xx responses in secure mode | `app/app.py` |

Detailed reasoning, including trade-offs and limitations, is in
`docs/mitigation/MITIGATION.md`.

## 5. Verification summary

| Check | Vulnerable | Secure |
|---|---|---|
| `X-Forwarded-Host` changes permanent link | Yes (`campus-notices.example`) | No (link stays `http://127.0.0.1:8088/`) |
| Unknown `Host` header | Accepted (permissive server) | Connection closed (HTTP 444) |
| 404 via `/notice?id=999` cached | Yes (`404 HIT` for `/notice?id=1`) | No (`404 MISS` every time, `Cache-Control: no-store`) |
| Valid notice `/notice?id=1` | Poisoned to 404 after attack | `200 MISS` then `200 HIT` with legitimate content |
| Distinct notices `/notice?id=2` | Collides with `?id=1` under the same key | Separate cache entry with its own title |
| Legitimate caching of `/` and `/notice?id=1` | Works (`MISS → HIT`) | Works (`MISS → HIT`) |
| Recovery | Cache reset or TTL expiry | Not needed; cache is never poisoned |
