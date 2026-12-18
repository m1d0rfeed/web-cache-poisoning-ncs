# Scenario A — Web Cache Poisoning

**Work package 02 — Vulnerability Research (Ilvina Akhmetzianova)**

## 1. Definition and distinction from related attacks

A **web cache** stores responses so that later requests for the same resource
can be answered without contacting the origin server. The cache identifies a
stored response by a **cache key**, typically derived from the scheme, host,
path and selected parts of the request. Any request input that influences the
response but is **not** part of the cache key is called an **unkeyed input**.

**Web cache poisoning (WCP)** occurs when an attacker sends a request that makes
the origin server produce a response containing attacker-influenced data, and
the cache stores that response under a key that is later used by other visitors.
The attacker does not need to compromise the server or the visitors' browsers:
the shared cache distributes the modified response to everyone who requests the
same key.

It is important to separate WCP from two related but different problems:

| Attack | What is stored / abused | Primary impact |
|---|---|---|
| **Web cache poisoning (this scenario)** | A response whose **content** was changed through an unkeyed input | **Integrity** — visitors receive modified content (links, text, scripts in real-world cases) |
| **Cache-poisoned denial of service (Scenario B)** | A legitimate **error response** stored under a key used by a valid page | **Availability** — the page is unreachable for all visitors |
| **Volumetric DDoS** | No cache entry; the attacker floods the network or server with traffic | Availability through resource exhaustion |

The professor's feedback asked for exactly this distinction. In this project
both cases are implemented as independent scenarios: Scenario A changes the
content of a valid page, while Scenario B makes a valid page unavailable
without injecting any content. Both rely on an unkeyed input, but their goals,
payloads and security consequences differ.

## 2. How the vulnerability works in this laboratory

The laboratory uses a realistic pattern for applications behind a reverse
proxy: Flask builds absolute URLs (the "permanent link" shown on every public
page) from the host of the incoming request. In the vulnerable environment two
mistakes are combined:

1. **Nginx forwards a client-controlled header.** The vulnerable configuration
   contains
   ```nginx
   proxy_set_header X-Forwarded-Host $http_x_forwarded_host;
   ```
   so any client can set `X-Forwarded-Host` and Nginx passes it to Flask.
2. **Flask trusts that header.** In `LAB_MODE=vulnerable` the application wraps
   its WSGI interface with Werkzeug `ProxyFix` and trusts one proxy hop for the
   host value:
   ```python
   app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
   ```
   `url_for(..., _external=True)` then uses the forwarded host. The resulting
   absolute URL is rendered into the HTML as the permanent link.

The cache key in the vulnerable Nginx configuration is
`"$scheme$host$uri"`. It does not contain `X-Forwarded-Host`, so two requests to
`/` with different `X-Forwarded-Host` values map to the **same** cache entry. The
response for the first request is stored and served to every later visitor.

The attack payload is harmless: the reserved `.example` domain
`campus-notices.example` is used as the host. It is never contacted; it only
appears as text in the link.

## 3. Attack steps

| Step | Who | Request | Observed result (vulnerable environment) |
|---|---|---|---|
| 0 | Lab operator | `./scripts/reset-cache.sh` | Cache is empty. |
| 1 | Normal visitor | `GET /` | `200`, `X-Cache-Status: MISS`, permanent link `http://127.0.0.1:8088/`. |
| 2 | Normal visitor | `GET /` again | `200`, `X-Cache-Status: HIT`, same `X-Rendered-At`. |
| 3 | Lab operator | `./scripts/reset-cache.sh` | Cache is empty again so the attack is deterministic. |
| 4 | Attacker | `GET /` with `X-Forwarded-Host: campus-notices.example` | `200`, `X-Cache-Status: MISS`; the HTML contains `http://campus-notices.example/` as the permanent link; Nginx stores this response. |
| 5 | Independent visitor | `GET /` with no special headers | `200`, `X-Cache-Status: HIT`; the HTML still contains `http://campus-notices.example/`, and `X-Rendered-At` equals the attacker's render time. Flask is not contacted. |
| 6 | Lab operator | `./scripts/reset-cache.sh` | The poisoned entry disappears; the next visitor receives a clean page. |

### Reproducing with cURL

```bash
./scripts/deploy.sh vulnerable
./scripts/reset-cache.sh
# attacker request (cold cache)
curl -sS -D - -o /tmp/att.html -H 'X-Forwarded-Host: campus-notices.example' \
     http://127.0.0.1:8088/ | grep -iE 'HTTP/|X-Cache-Status|X-Rendered-At'
grep -o 'id="canonical-link">[^<]*' /tmp/att.html
# independent visitor
curl -sS -D - -o /tmp/vic.html http://127.0.0.1:8088/ \
     | grep -iE 'HTTP/|X-Cache-Status|X-Rendered-At'
grep -o 'id="canonical-link">[^<]*' /tmp/vic.html
```

The complete automated demonstration is `./scripts/poc_scenario_a.sh` (or
`make poc-a`). Actual captured output is stored in
`docs/results/evidence/scenario_a_vulnerable.txt`.

### Evidence from the running laboratory

cURL headers of the attacker request and the independent visitor (screenshot
`08_wcp_curl_attack_victim.png`):

```text
attacker:  HTTP/1.1 200 OK · X-Cache-Status: MISS · X-Rendered-At: 2026-12-15 21:31:58 UTC
           Permanent link: http://campus-notices.example/
visitor:   HTTP/1.1 200 OK · X-Cache-Status: HIT  · X-Rendered-At: 2026-12-15 21:31:58 UTC
           Permanent link: http://campus-notices.example/
```

Nginx access log (screenshot `10_wcp_nginx_logs.png`):

```text
2026-12-15T21:34:00+00:00 172.20.0.1 "GET / HTTP/1.1" 200 cache=MISS bytes=4326 rt=0.002 host="127.0.0.1" xfh="campus-notices.example" xff="-" ua="attacker-curl"
2026-12-15T21:34:00+00:00 172.20.0.1 "GET / HTTP/1.1" 200 cache=HIT bytes=4326 rt=0.000 host="127.0.0.1" xfh="-" xff="-" ua="independent-visitor"
```

The cache observer (`09_observer_wcp_poisoned.png`) shows the same result from
a browser: the Home page returns `HTTP 200`, `Cache: HIT`, and the extracted
permanent link is `http://campus-notices.example/`, while the Featured notice
card remains a legitimate cached page. Burp Suite Repeater
(`27_burpsuite_repeater_poisoned_link.png`) and HTTP history
(`28_burpsuite_http_history_hit.png`) show the same request and response
independently of cURL.

## 4. Relationship between request processing and cache behaviour

The root cause is a **mismatch between the cache key and the inputs that shape
the response**:

- The response depends on `X-Forwarded-Host` (through `ProxyFix` and
  `url_for(_external=True)`).
- The cache key does **not** contain `X-Forwarded-Host`.
- The response is cacheable (`Cache-Control: public, max-age=300`) and Nginx is
  configured to store `200` responses.

If any one of these conditions is removed, the attack fails:

- If Nginx does not forward the client value (secure configuration overwrites
  it with the validated host), the response no longer depends on the header.
- If Flask does not trust the header (`ProxyFix` disabled), the response no
  longer depends on the header.
- If the response were not cached, only the attacker's own request would be
  affected and other visitors would be safe.

In real deployments the attacker often has to win a race against legitimate
traffic: the target URL must be uncached or its cache entry must be close to
expiry. Some cache deployments allow attackers to force a cache miss with a
cache-busting parameter; in this lab the cache is reset explicitly before the
attack to make the experiment repeatable.

## 5. Security impact

- **Content integrity.** The cached page is served to every visitor with a
  permanent link pointing to a host chosen by the attacker. In the laboratory
  the host is a harmless `.example` domain. In a real application the same
  primitive can redirect users to a phishing site, poison canonical/Open Graph
  links, inject tracking parameters, or lead to cross-site scripting if the
  unkeyed value is reflected into executable content.
- **Scale.** One request affects all users of the cache entry for the whole TTL
  (300 seconds by default). The attacker does not need to contact the victims.
- **Persistence.** The modified response stays until the TTL expires or the
  cache is purged. Repeating the request after each expiry keeps the poisoned
  state active.
- **Detection difficulty.** The server and the database are not modified; logs
  are the main evidence (`xfh=` and `cache=` fields in our custom log format).

## 6. CWE mapping

| CWE | Name | How it applies |
|---|---|---|
| **CWE-349** (primary) | Acceptance of Extraneous Untrusted Data With Trusted Data | The cache accepts and stores a response containing attacker-supplied data (the forwarded host) as trusted content for the legitimate URL. CAPEC-141 *Cache Poisoning* maps to this weakness. |
| CWE-346 | Origin Validation Error | The application and proxy trust `X-Forwarded-Host` from arbitrary clients instead of verifying that it was set by a trusted proxy. |
| CWE-16 | Configuration | Nginx forwards the client-supplied header and the cache key omits an input that affects the response. |

## 7. CVSS v3.1 assessment

**Vector: `CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:C/C:N/I:L/A:N` — Base score 4.0 (Medium).**

| Metric | Value | Justification and assumptions |
|---|---|---|
| Attack Vector | Network | The attacker sends an ordinary HTTP request to the public cache. |
| Attack Complexity | High | Assumption: the attacker must store the response before legitimate traffic fills the entry (for example when the entry is uncached, after TTL expiry, or with a cache-busting technique). In the lab this is made deterministic by an explicit cache reset; if one assumes an empty cache is always available, `AC:L` gives 5.8 (Medium). |
| Privileges Required | None | No account or authentication is needed. |
| User Interaction | None | Visitors only need to request the page. |
| Scope | Changed | The vulnerable component is the shared cache/proxy; the impacted component is the site content seen by other users. |
| Confidentiality | None | No protected data is disclosed in this lab. |
| Integrity | Low | In the lab only the permanent link is modified (harmless `.example` host). In a production system with arbitrary content injection the value would be High; with `I:H` the same vector scores 8.6 (High). |
| Availability | None | The page stays available. |

The score describes the **laboratory payload**. The report discusses how the
same root cause can raise the integrity impact in production.

## 8. Fixes applied in the secure environment

1. **Do not trust client-supplied forwarding headers.** Nginx overwrites
   `X-Forwarded-Host` with `$http_host` after validating the `Host` header
   against the allowed server names.
2. **Strict Host allowlist.** The default server closes unknown `Host` values
   with HTTP 444, so attacker-chosen hosts never reach Flask or the cache key.
3. **Do not enable `ProxyFix` trust in Flask.** The application builds URLs from
   the validated `Host` header and validates the hostname itself as defence in
   depth.

The cache key still does not need to contain `X-Forwarded-Host` after the fix,
because the header can no longer change the response. The mitigation is
analysed in detail in `docs/mitigation/MITIGATION.md`.

## 9. References

- PortSwigger Web Security Academy — Web cache poisoning:
  <https://portswigger.net/web-security/web-cache-poisoning>
- RFC 9111 — HTTP Caching: <https://www.rfc-editor.org/rfc/rfc9111.html>
- Nginx `ngx_http_proxy_module` (`proxy_cache_key`, `proxy_set_header`):
  <https://nginx.org/en/docs/http/ngx_http_proxy_module.html>
- Werkzeug `ProxyFix` documentation:
  <https://werkzeug.palletsprojects.com/en/stable/middleware/proxy_fix/>
- MITRE CWE-349: <https://cwe.mitre.org/data/definitions/349.html>
- MITRE CAPEC-141 Cache Poisoning:
  <https://capec.mitre.org/data/definitions/141.html>
