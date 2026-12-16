<div class="cover">
<div class="cover-kicker">Group project report</div>
<h1 class="cover-title">Web Cache Poisoning:<br>Denial of Service Attack and Mitigation</h1>
<p class="cover-sub">A local Flask and Nginx laboratory: two cache attacks, their root causes, fixes and test results</p>
<div class="cover-rule"></div>
<div class="cover-label">Team</div>
<div class="cover-team">Diana Kalugina &middot; Ilvina Akhmetzianova<br>Sofia Pariiskaia &middot; Sergey Lashmanov</div>
<div class="cover-date">16 December 2026</div>
<div class="cover-repo">github.com/m1d0rfeed/web-cache-poisoning-ncs</div>
</div>

<div class="page-break"></div>

<div class="toc">
<div class="toc-title">Table of Contents</div>
<ol>
<li>Project Goal and Objectives</li>
<li>Team Responsibilities</li>
<li>Execution Plan and Methodology</li>
<li>System Architecture</li>
<li>Attack Surface</li>
<li>Theoretical Background</li>
<li>Vulnerability Description</li>
<li>Environment Preparation</li>
<li>Web Cache Poisoning Demonstration</li>
<li>Cache-Poisoned DoS Demonstration</li>
<li>Root Cause Analysis</li>
<li>Security Impact</li>
<li>Mitigation Implementation</li>
<li>Configuration Changes</li>
<li>Retesting and Results</li>
<li>Difficulties Faced</li>
<li>Skills Acquired</li>
<li>Conclusion</li>
<li>References</li>
<li>Appendices</li>
</ol>
</div>

## 1. Project Goal and Objectives

Our project looks at two different problems that can happen when a web cache is placed in front of an application. The first is classic web cache poisoning: an attacker manages to change what other visitors see on a page. The second is cache-poisoned denial of service: the attacker does not inject content, but makes the cache return an error page for a valid URL. We received feedback asking us to separate these two cases clearly, so we built a small laboratory where each one can be shown on its own.

The laboratory is a Flask notice board behind an Nginx caching reverse proxy, running in Docker on our Kali virtual machine. It uses only loopback and a reserved `.example` hostname, so no external system is involved. Our objectives were:

1. Deploy the Flask application and Nginx cache with Docker Compose, bound to `127.0.0.1:8088` and isolated from external networks.
2. Show normal application behaviour and normal caching, including `MISS`, `HIT` and `BYPASS`, and provide a reliable cache reset.
3. Reproduce web cache poisoning in which one request changes the cached home page for an independent visitor.
4. Reproduce cache-poisoned DoS in which one request for a missing notice caches a 404 page for a valid notice, and show persistence and recovery.
5. Explain both root causes, map them to CWE identifiers and give a CVSS v3.1 estimate with explicit assumptions.
6. Build a secure configuration that removes the causes without disabling caching, and verify it with tests and real requests.

We did not test real CDNs, public websites or traffic floods. Both flaws are in our own configuration and in how the proxy and application work together. Since the application is a custom teaching lab, there is no CVE for it.

## 2. Team Responsibilities

We split the work into four packages. The table shows who owned what and the main deliverables.

| Member | Work package | Main deliverables |
|---|---|---|
| Diana Kalugina | 01: Infrastructure and Application | System architecture, Flask backend and UI, observer page, Dockerfile, Compose file, vulnerable Nginx template, deployment scripts, architecture documentation and PlantUML diagrams. |
| Ilvina Akhmetzianova | 02: Vulnerability Research | cURL scripts for both scenarios, Burp Suite verification, root cause analysis, CWE and CVSS analysis, attack-flow diagrams, evidence logs. |
| Sofia Pariiskaia | 03: Mitigation and Security Engineering | Secure Nginx configuration, cache key and cache policy changes, security regression tests, mitigation reasoning and configuration comparison. |
| Sergey Lashmanov | 04: Testing, Automation and Integration | Live integration tests, test runner, short-TTL expiry test, end-to-end demo script, result logs, screenshots, README, recording materials and final report. |

*Table 1. Work packages and responsibilities.*

Diana's package was pushed first to `feature/01-infrastructure-diana` (commits `ce8a06d`, `aaa3afd`, `97332fe`, `364f9ad`, `b7a7e08` on top of `main` commit `11d07f9`). The other packages are prepared as contribution archives with files, a patch against the previous package, testing steps and suggested commits so that each member can push their own branch in the order 01 to 04.

## 3. Execution Plan and Methodology

We worked in short iterations: read the theory, build the environment, reproduce the attacks, fix them, test, then package. The RFC on HTTP caching, Nginx's `proxy_cache` documentation, PortSwigger's cache poisoning material and the CPDoS paper by Nguyen, Lo Iacono and Federrath were the main references. The paper helped us separate "wrong content" from "cached error", which matches the feedback.

The application was kept small on purpose. Every public page shows a permanent link built with `url_for(..., _external=True)`, and the notice page is selected with `/notice?id=1`. Those ordinary features are enough for the two attacks. Nginx stores cached pages in a `tmpfs` directory, which gave us a simple deterministic cache reset. For the evidence we wrote Bash scripts with cURL, a browser observer page that sends real requests, and manual checks in Burp Suite Community Edition. Tests are split into in-process Flask unit tests, security regression tests and live tests against the Docker stack.

We used Flask 3.1.3 with Gunicorn 23.0.0, Nginx 1.30.6 (container image pinned by digest), Docker 29.9.3, Docker Compose v5.7.0, pytest 9.1.1, Burp Suite Community 2026.7.2, Chromium with Selenium on a virtual display for screenshots and the silent video, PlantUML 1.2026.10 for diagrams and Obsidian 1.15.1 for writing and exporting this report.

## 4. System Architecture

The laboratory is one Docker Compose project called `web-cache-poisoning-ncs` with two containers. Nginx is the only service published, and only on `127.0.0.1:8088`. Flask runs with Gunicorn on port 5000 inside the network and is not published. Both containers share an internal Docker network called `lab`; Flask has no interface outside it. Nginx is also attached to a small `edge` bridge because Docker does not publish ports for containers attached only to an internal network.

![[01_system_architecture.png|620]]

*Figure 1. System architecture of the laboratory, drawn in PlantUML.*

Nginx handles request validation, cache lookups, cache status headers and access logging. Its cache lives in `/var/cache/nginx/cache`, a 64 MB `tmpfs` mount. Restarting the Nginx container empties the cache, so `scripts/reset-cache.sh` clears it and waits for `/healthz`. Flask serves `/`, `/notice?id=N`, the observer `/lab` and `/healthz`. The observer is never cached (`X-Cache-Status: BYPASS`) and sends real `fetch()` requests to public pages, showing the actual status, cache result, timestamps and the permanent link found in the HTML. There are no cookies or accounts.

All pages share the same minimal dark interface: a plain top bar with three links, compact tables and colour used only for system states. Figure 2 shows the home page in the vulnerable environment.

![[03_web_home_vulnerable.png|620]]

*Figure 2. Notice board home page in the vulnerable environment, using the dark interface shared by all pages.*

Every response carries `X-Cache-Status` (`MISS`, `HIT` or `BYPASS`), `X-Lab-Mode`, `X-Rendered-At` (the UTC time Flask rendered the page, stored with the cached copy), `Cache-Control` and `Date`. Open-source Nginx does not send an `Age` header for `proxy_cache`, so the observer computes the response age from `Date` and `X-Rendered-At` instead of pretending it exists.

The same image and Compose file are used in both environments. `LAB_MODE=vulnerable` mounts the vulnerable Nginx template and enables `ProxyFix` and cacheable error responses in Flask. `LAB_MODE=secure` mounts the secure template, disables `ProxyFix`, adds a hostname allowlist and marks errors with `Cache-Control: no-store`.

## 5. Attack Surface

We assume an unauthenticated attacker who can send HTTP requests to `http://127.0.0.1:8088`, and ordinary visitors who request the same pages. The assets are content integrity, page availability and the shared cache.

| Entry point | What the attacker controls | Why it matters |
|---|---|---|
| Nginx listener on loopback | Method, path, query string, `Host`, other headers | Input drives server block choice, cache key and forwarded headers. |
| `X-Forwarded-Host` | Any hostname | If forwarded and trusted, it ends up in absolute links stored in the cache. |
| `Host` header | Any hostname | Controls generated links and, in a permissive setup, which host reaches the app. |
| Query string `/notice?id=` | Any value | Selects the notice; if missing from the cache key, different resources share one entry. |
| Error responses (404, 400) | Which request triggers the error | If errors are cached, one failing request can block a valid page. |

*Table 2. Attack surface and trust boundaries.*

Volumetric DDoS, authentication attacks, host compromise and bugs inside Nginx or Flask are out of scope.

## 6. Theoretical Background

HTTP caches store responses so that later requests for the same cache key can be answered without contacting the origin. RFC 9111 describes freshness and cacheable status codes; Nginx implements this through `proxy_cache`, `proxy_cache_key` and `proxy_cache_valid`. The key point for us is that the cache key must contain every part of the request that can change the response. An input that changes the response but is not in the key is called an unkeyed input.

Reverse proxies also set or overwrite `X-Forwarded-Host`, `X-Forwarded-Proto` and `X-Forwarded-For`, and Flask's `ProxyFix` middleware lets an application accept them. Problems appear when the proxy forwards a client-supplied value, or when the application trusts it blindly. Both mistakes exist in our vulnerable setup.

Web cache poisoning happens when an attacker gets a modified response stored in a shared cache and served to other users. The impact is on integrity: the site still works, but a link, canonical URL or script in the page is no longer what the owner intended. Cache-poisoned denial of service works differently. The attacker makes the origin produce an error and the cache stores it; every later visitor gets the cached error. Nguyen et al. showed this class of attack with a single request. In our case the origin legitimately returns a 404 for an invalid notice, and a reduced cache key makes that error apply to a valid page. The impact is on availability, and there is no traffic flood.

In a healthy cache, the first request is a `MISS` rendered by Flask, and the next request for the same key within the TTL is a `HIT` served by Nginx without contacting Flask. This is the behaviour we wanted to keep after the fix.

![[03_normal_caching.png|400]]

*Figure 3. Normal cache behaviour: MISS then HIT with the same render time. PlantUML sequence diagram.*

## 7. Vulnerability Description

### 7.1 Scenario A: web cache poisoning

In the vulnerable Nginx template the server accepts any `Host`, forwards the client's `X-Forwarded-Host` header to Flask (`proxy_set_header X-Forwarded-Host $http_x_forwarded_host;`) and uses the cache key `"$scheme$host$uri"`, which does not contain that header. Flask enables `ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)`, so the forwarded value becomes the request host, and the permanent link is rendered as `http://campus-notices.example/`. The response is a cacheable 200 page, so Nginx stores it under the key for `/` and serves it to any visitor during the TTL of 300 seconds.

![[04_scenario_a_web_cache_poisoning.png|540]]

*Figure 4. Scenario A: one request stores a modified page under the legitimate cache key. PlantUML sequence diagram.*

The hostname uses the reserved `.example` domain and is never contacted. In a real site the same mechanism could point permanent links, password reset links or social metadata to an attacker-controlled domain. The weakness is CWE-349 (the cache treats attacker data as trusted content for a legitimate URL), with CWE-346 (trusting a header from any client) and CWE-16 (configuration) as contributing factors. The CVSS v3.1 vector for the lab payload is `CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:C/C:N/I:L/A:N`, which gives 4.0 Medium.

| Item | Scenario A |
|---|---|
| Primary weakness | CWE-349: acceptance of extraneous untrusted data with trusted data |
| Contributing | CWE-346 origin validation error, CWE-16 configuration |
| CVSS v3.1 | `CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:C/C:N/I:L/A:N`, 4.0 Medium |
| Assumptions | The attacker has to store the response while the cache entry is empty or expired (`AC:H`); in the lab a reset makes this deterministic, and with `AC:L` the score is 5.8. Only a harmless `.example` link changes (`I:L`); for arbitrary content or script injection (`I:H`) the score would be 8.6 High. |

*Table 3. CWE and CVSS assessment for scenario A.*

### 7.2 Scenario B: cache-poisoned denial of service

The vulnerable template uses the cache key `"$scheme$host$uri"` and also caches 404 responses (`proxy_cache_valid 404 300s;`). The key drops the query string, so `/notice?id=1`, `/notice?id=2` and `/notice?id=999` share the entry `http://127.0.0.1:8088/notice`. Flask returns a 200 page for notice IDs 1 to 3 and an HTML 404 page for anything else, and in vulnerable mode it does not send `Cache-Control` on errors. If the cache is empty, one request for `?id=999` stores the 404 page under that shared key. Visitors asking for `/notice?id=1` then receive `404` with `X-Cache-Status: HIT` and the message "Notice #999 does not exist on the notice board." until the TTL expires or the cache is reset.

![[05_scenario_b_cache_poisoned_dos.png|400]]

*Figure 5. Scenario B: a single 404 response is cached under the key used by the valid notice. PlantUML sequence diagram.*

The stored object is the application's own error page, not attacker content, and one request is enough. That is what separates this from classic cache poisoning and from volumetric DoS. We map it to CWE-444 as the primary entry, because the proxy and the origin interpret the request target differently; the CWE description explicitly covers associating one URL with another URL's cached page. CWE-16 (cache key and error caching configuration) and CWE-754 (errors cached without a check) are contributing factors. The vector is `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H`, which gives 7.5 High.

| Item | Scenario B |
|---|---|
| Primary weakness | CWE-444: inconsistent interpretation of HTTP requests between cache and origin |
| Contributing | CWE-16 configuration, CWE-754 improper check for exceptional conditions |
| CVSS v3.1 | `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H`, 7.5 High |
| Assumptions | The attacker sends the request while the entry is empty (after a restart, after TTL expiry or before the first legitimate visit), so `AC:L`. If the attacker has to win a race against constant traffic, `AC:H` gives 5.9 Medium. Availability is fully lost for the TTL and the attacker can renew the effect each TTL. |

*Table 4. CWE and CVSS assessment for scenario B.*

## 8. Environment Preparation

Everything ran on Kali Linux Rolling 2026.3 (kernel 7.0.12, 4 vCPU, 8 GB RAM) with Docker Engine 29.9.3, Docker Compose v5.7.0, Python 3.14.8, cURL 8.22.0 and Git 2.53.0. The application uses `python:3.13-slim` and pinned Python packages (`Flask==3.1.3`, `gunicorn==23.0.0`, `pytest==9.1.1`, `requests==2.32.5`). Nginx is pinned by digest to `nginx:stable-alpine` (Nginx 1.30.6).

```bash
cd ~/web-cache-poisoning-ncs
./scripts/deploy.sh vulnerable    # builds if needed, recreates containers, waits for health
./scripts/healthcheck.sh
# notice board: http://127.0.0.1:8088/    observer: http://127.0.0.1:8088/lab
```

![[02_containers_healthy_loopback.png|620]]

*Figure 6. Container status and isolation checks: Flask is internal on 5000/tcp, Nginx is mapped to 127.0.0.1:8088, and the home page returns HTTP 200.*

For safety, the vulnerable environment is bound to loopback only, the attack host is a `.example` domain that is never resolved, the positive demo scripts refuse to run in secure mode, and the notice content is synthetic. Burp Suite used a temporary in-memory project with default settings and only local traffic.

## 9. Web Cache Poisoning Demonstration

We clear the cache, verify normal caching, poison the entry with one request and then ask for the page as an independent visitor. The script `scripts/poc_scenario_a.sh` runs the sequence automatically and fails if the visitor does not receive the poisoned link.

```bash
./scripts/reset-cache.sh
# attacker request
curl -sS -D /tmp/att.h -o /tmp/att.b \
  -H "X-Forwarded-Host: campus-notices.example" http://127.0.0.1:8088/
# independent visitor, no special headers
curl -sS -D /tmp/vic.h -o /tmp/vic.b http://127.0.0.1:8088/
```

![[08_wcp_curl_attack_victim.png|620]]

*Figure 7. Scenario A with cURL: the attacker request is a MISS with the link http://campus-notices.example/; the independent visitor gets HTTP 200, HIT, the same render time and the same poisoned link.*

The decisive detail is that the visitor sent no special headers, yet `X-Rendered-At` is identical to the attacker's response. The HTML was rendered during the attacker's request and then reused from the cache. The observer page shows the same from a browser: the Home probe returns 200 and HIT with the poisoned link and a red explanation, while the Featured notice probe remains a legitimate cached page.

![[09_observer_wcp_poisoned.png|330]]

*Figure 8. The observer after the poisoning request: Home is a HIT with the poisoned permanent link, while the notice page stays legitimate.*

The Nginx access log confirms the story: the attacker request has `cache=MISS` and `xfh="campus-notices.example"`, and the visitor request has `cache=HIT` and `xfh="-"`. We also repeated the attack in Burp Suite Repeater and HTTP history; the screenshots are in `docs/screenshots/27_burpsuite_repeater_poisoned_link.png` and `28_burpsuite_http_history_hit.png`.

## 10. Cache-Poisoned DoS Demonstration

The valid notice page is `/notice?id=1`. After a cache reset it returns `200 MISS` with the heading "Library extended hours during the exam period", and the next request returns `200 HIT`. We then clear the cache and send one request for a missing notice.

```bash
./scripts/reset-cache.sh
curl -sS -D /tmp/err.h -o /tmp/err.b "http://127.0.0.1:8088/notice?id=999"
# legitimate visitor asks for the real notice
curl -sS -D /tmp/vic.h -o /tmp/vic.b "http://127.0.0.1:8088/notice?id=1"
```

![[12_cpdos_curl_attack_victim.png|620]]

*Figure 9. Scenario B with cURL: the request for ?id=999 returns 404 MISS with no Cache-Control header; the visitor requesting the valid notice gets 404 HIT mentioning notice #999, and one second later it is still broken.*

The attacker request is a 404 with `X-Cache-Status: MISS` and no `Cache-Control`. The visitor request for `/notice?id=1` returns `404 Not Found` with `X-Cache-Status: HIT`, the same `X-Rendered-At` and the message about notice #999. The real heading is gone, and a request one second later still gets the cached error. One request was enough; there is no loop or large payload. The observer shows the Featured notice as `HTTP 404` and `Cache: HIT`, while the Home page still returns a legitimate 200.

![[13_observer_cpdos_blocked.png|330]]

*Figure 10. The observer after the cached 404: the Featured notice probe is blocked, while the Home page still works.*

Recovery happens in two ways. `./scripts/reset-cache.sh` removes the error immediately and `/notice?id=1` returns `200 MISS` with the correct heading again. Without a manual reset, the entry expires with the TTL: `scripts/run-expiry-test.sh` deploys the vulnerable environment with `CACHE_TTL_SECONDS=6`, confirms the cached 404, waits for expiry and checks that the valid notice returns 200 again.

## 11. Root Cause Analysis

Both scenarios come from the same pattern: the cache stores a response for a request it does not fully describe. In scenario A the missing part is a header; in scenario B it is the query string.

```text
Scenario A
X-Forwarded-Host: campus-notices.example
  -> Nginx forwards the header to Flask
  -> ProxyFix uses it as the request host
  -> url_for builds http://campus-notices.example/
  -> Nginx caches the 200 page under "$scheme$host$uri"
  -> every visitor receives the modified page

Scenario B
GET /notice?id=999 (cache empty)
  -> Nginx key = http://127.0.0.1:8088/notice (query string dropped)
  -> Flask returns 404 without Cache-Control
  -> Nginx caches the 404 under the shared key for 300 s
  -> GET /notice?id=1 hits the same key and returns the cached 404
```

For scenario A four conditions must hold: the header is forwarded, Flask trusts it, the header is not in the cache key and the response is cached. Removing any one of them stops the attack. For scenario B the key must omit the query string and 404 responses must be cacheable; the missing `no-store` on errors is a third factor. Both attacks also need the cache entry to be empty at the time of the request. In a real deployment the attacker would wait for expiry or target an uncached page; in the lab the reset script makes it deterministic. The vulnerable key also causes a harmless content mix-up between valid notices, since `/notice?id=2` returns notice 1 if it is already cached.

## 12. Security Impact

For scenario A the immediate effect is that every visitor of the home page sees a permanent link to a host chosen by the attacker. In our lab this is a harmless `.example` host, but in a real application the same flaw could redirect users to a phishing page, poison canonical or social links, or escalate to stored cross-site scripting if the unkeyed value reaches an executable context. The origin server is not modified at all, and one request affects everyone using that cache entry. The custom access log helped us notice the attack because it records `cache=` and `xfh=`.

For scenario B the notice detail page, which is the main content linked from the home page, is unavailable to all visitors for the whole TTL. The error is generated once and served from memory, so the cache does the work for the attacker. The single request can be repeated after each expiry to keep the page down. The 404 page is the application's own page, so input filtering alone would not help; the bug is in the caching policy.

We rated the lab payload of scenario A as 4.0 Medium (`AC:H`, `I:L`) and scenario B as 7.5 High. The assumptions and alternative scores are in Tables 3 and 4. No confidentiality impact was found in either scenario.

## 13. Mitigation Implementation

We did not disable caching. The secure environment fixes the causes at the proxy layer and adds application controls in Flask as a second line of defence.

![[06_mitigated_request_processing.png|390]]

*Figure 11. Secure request processing. PlantUML sequence diagram.*

| Change | Layer | What it fixes |
|---|---|---|
| Default server returns `444`; application server uses `server_name 127.0.0.1 localhost` | Nginx | Unknown hosts never reach Flask or the generated links. |
| `proxy_set_header X-Forwarded-Host $http_host` replaces forwarding of the client header | Nginx | Scenario A: a client header can no longer change the response. |
| `proxy_cache_key "$scheme$host$uri$is_args$args"` | Nginx | Scenario B: the query string is now part of the key. |
| `proxy_cache_valid 404` removed; only `200` responses are cached | Nginx | Scenario B: error pages are never stored. |
| `ProxyFix` disabled in secure mode; hostname checked against `ALLOWED_HOSTS` and rejected with 400 | Flask | Scenario A: second line of defence. |
| `Cache-Control: no-store` on 4xx responses in secure mode | Flask | Scenario B: second line of defence. |

*Table 5. Mitigation changes and the root cause each one addresses.*

The host allowlist means only requests for `127.0.0.1` or `localhost` enter the application server block; anything else is closed with 444. Overwriting `X-Forwarded-Host` with the already validated `$http_host` removes the unkeyed input, so the response no longer depends on it. Including `$is_args$args` gives every notice ID its own entry, and caching only 200 responses keeps errors out of the cache. In Flask, disabling `ProxyFix` and adding the hostname check means an accidental proxy misconfiguration would not immediately make the application poisonable again; `no-store` on 4xx responses is respected by Nginx even if a 404 cache rule were added back by mistake.

The trade-offs are small. New hostnames must be added to both Nginx and `ALLOWED_HOSTS`. Query parameters that do not change the page, such as tracking tags, are cached separately and can lower the hit ratio; a larger site could normalise the key with an allowlist of meaningful parameters. Error responses now reach Flask every time, which adds a little load during failures but is preferable to serving stale errors. Caching for normal 200 pages, the default TTL and the interface are unchanged.

## 14. Configuration Changes

`./scripts/diff-configs.sh` prints the full diff. Ignoring comments, blank lines and the `X-Lab-Mode` label, the functional change is small:

```diff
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
     location / {
         proxy_cache campus_cache;
-        proxy_cache_key "$scheme$host$uri";
+        proxy_cache_key "$scheme$host$uri$is_args$args";
         proxy_cache_valid 200 ${CACHE_TTL_SECONDS}s;
-        proxy_cache_valid 404 ${CACHE_TTL_SECONDS}s;
```

![[18_config_changes_diff.png|620]]

*Figure 12. Functional Nginx diff captured from the running project.*

| Directive | Vulnerable | Secure |
|---|---|---|
| Server blocks | One permissive default server | Default `return 444` plus allowed-hosts server |
| `server_name` | `_` | `127.0.0.1 localhost` |
| `X-Forwarded-Host` to Flask | Client value `$http_x_forwarded_host` | Validated `$http_host` |
| Cache key | `$scheme$host$uri` | `$scheme$host$uri$is_args$args` |
| Cacheable statuses | `200` and `404` | `200` only |
| Flask `ProxyFix` and host check | Enabled, no check | Disabled, `ALLOWED_HOSTS` returns 400 |
| 4xx `Cache-Control` | Not sent | `no-store` |

*Table 6. Before and after the configuration changes.*

Switching environments with `./scripts/deploy.sh secure` or `./scripts/switch-env.sh secure` exports `LAB_MODE=secure`, mounts the secure template and recreates both containers. Because the containers are recreated, the old cache cannot survive the switch, and `/healthz` then reports `"mode":"secure"`.

## 15. Retesting and Results

We repeated the same requests in the secure environment. In scenario A, the attacker request with `X-Forwarded-Host: campus-notices.example` returns `200 MISS` with the link still on `http://127.0.0.1:8088/`, and the visitor gets a clean `200 HIT`. A request with `Host: campus-notices.example` is closed by Nginx; curl reports exit code 52, "Empty reply from server". In scenario B, two requests for `/notice?id=999` both return `404 MISS` with `Cache-Control: no-store`; `/notice?id=1` returns `200 MISS` with the correct heading, then `200 HIT` with the same legitimate content. `/notice?id=2` has its own cache entry.

![[19_secure_retest_wcp.png|620]]

*Figure 13. Scenario A retest in secure mode: the forwarded header is ignored, the page is cached normally, and a forged Host header is rejected.*

![[20_secure_retest_cpdos.png|620]]

*Figure 14. Scenario B retest in secure mode: errors stay MISS with no-store, and the valid notice works and is cached.*

The observer in the secure environment reports both public pages as legitimate cached responses, and the home page itself is unchanged for users.

![[21_observer_secure.png|330]]

*Figure 15. Observer in secure mode after the attack attempts: both pages are legitimate HTTP 200 / Cache HIT responses.*

| Check | Observed in secure mode |
|---|---|
| Scenario A attack and visitor | `200 MISS` then `200 HIT`, link stays `http://127.0.0.1:8088/` |
| Forged `Host` header | Connection closed by Nginx (curl exit code 52); cache untouched |
| Scenario B poison requests | `404 MISS` with `Cache-Control: no-store` every time |
| Valid notice after poison attempts | `200 MISS` with the correct heading, then `200 HIT` |
| Different notice | Own cache entry with its own title |
| Observer and health | `200`, `X-Cache-Status: BYPASS`, `no-store` for `/lab` and `/healthz` |

*Table 7. Manual retest results.*

For automation, `tests/test_app_unit.py` contains 23 Flask unit tests, `tests/test_security_regression.py` contains 5 unit and 6 live security tests, and `tests/test_live_lab.py` contains 16 live integration tests. Mode-specific tests are skipped with an explicit reason in the other environment, and the runner deploys each environment before its suite. The short TTL expiry test is run separately because waiting 300 seconds in every test is not practical.

| Run | Result |
|---|---|
| Flask unit tests | 23 passed |
| Vulnerable live suite | 16 passed, 11 skipped (secure-only tests and the long-TTL expiry test) |
| Secure live suite | 24 passed, 3 skipped (vulnerable-only tests) |
| Complete suite in secure mode (`pytest tests`) | 47 passed, 3 skipped |
| Short-TTL expiry test (`run-expiry-test.sh`, TTL 6 s) | 1 passed; default deployment restored |
| End-to-end demo (`scripts/demo.sh`) | Exit code 0; both attacks reproduced and both mitigations asserted |

*Table 8. Automated test results.*

![[24_pytest_secure_full.png|600]]

*Figure 16. Complete test run in the secure environment: 47 passed, 3 skipped.*

The full logs are stored in `docs/results/`: unit, vulnerable, secure, full secure and expiry test results, `demo_run.txt` with the end-to-end demo, and evidence files for both scenarios, Nginx logs and the secure retest.

## 16. Difficulties Faced

**Published port with an internal network.** Our first Compose file attached both containers only to an internal network. Both were healthy, but nothing listened on `127.0.0.1:8088`. Docker does not publish ports for containers attached only to an internal network. We fixed it by keeping Flask on the internal `lab` network and attaching Nginx also to a small `edge` bridge.

**A test assumed the wrong Compose output.** A test expected `docker compose port app 5000` to fail for an unpublished port; on this Compose version it returns `:0` with exit code 0. We adjusted the test to accept an empty value or `:0`.

**No `Age` header.** Our observer originally had a row for `Age`, but open-source Nginx does not send it for `proxy_cache`. We removed the row and calculated the response age from `Date` and `X-Rendered-At`.

**Cache state was not deterministic.** A warm cache prevents both attacks. Moving the cache to `tmpfs` and restarting Nginx in `reset-cache.sh` made every experiment start from an empty cache. Tests also had to wait for `/healthz` after a restart because Docker's health state stays in `starting` for a few seconds.

**Screenshots and Burp.** The remote desktop was not usable for screenshots over SSH, so we used a virtual display with real `xterm` windows and Chromium through Selenium. Burp Suite was driven through its real UI for scenario A; scenario B in Repeater remains a documented manual check.

**Demonstration video.** The first recording of the final test scene was too short for the pytest summary, so we recorded it again with a longer hold on the result; the final silent video is 6 minutes 9 seconds. The narration is not synthesized and is recorded separately by the team.

**Report format.** The first report was generated by a Python script with matplotlib diagrams; editing it was slow and the diagrams looked uniform. We rewrote the report in Markdown, shortened it, exported the PDF from Obsidian and redrew all diagrams in PlantUML.

## 17. Skills Acquired

We learned how Nginx `proxy_cache` actually works: what goes into the cache key, how `proxy_cache_valid` interacts with `Cache-Control`, how `X-Cache-Status` is produced and how access logs expose cache decisions. We practised Docker networking, health checks, tmpfs mounts, pinning images by digest and debugging a port publishing problem on a real runtime.

On the security side, the most useful skill was separating root causes from symptoms: writing the causal chains showed which configuration line or code branch really matters, and mapping them to CWE and CVSS made the reasoning explicit. We also gained practical experience with unit, regression and live tests, fixtures and explicit skip reasons, plus tools such as cURL, Burp Suite, Selenium, PlantUML and Obsidian, and with splitting work across branches and contribution archives.

## 18. Conclusion

We built an isolated laboratory with a Flask notice board behind a caching Nginx proxy and reproduced two different cache problems with real clients and real responses. In the vulnerable environment, one request with an extra header changed the cached home page seen by independent visitors, and one request for a non-existent notice made the valid notice return a cached 404 for the whole TTL. The first is an integrity problem, the second an availability problem, and neither is a traffic flood.

Both were fixed at their root causes: host validation, overwriting the forwarded host header, including the query string in the cache key, caching only 200 responses, and application checks in Flask. Tests, cURL, the browser observer and logs show that both attacks fail in the secure environment while normal pages still go from MISS to HIT with the configured TTL. A short-TTL test confirmed that a cached error expires on its own in the vulnerable setup.

Some work remains outside this report: recording the English voiceover for the silent demonstration video, pushing and merging contribution branches 02 to 04 by their owners, and optionally adding a CI workflow. The custom image is built locally and not published on Docker Hub.

## 19. References

1. R. Fielding, M. Nottingham, J. Reschke (eds.). RFC 9111: HTTP Caching. IETF, 2022. https://www.rfc-editor.org/rfc/rfc9111.html
2. R. Fielding, M. Nottingham, J. Reschke (eds.). RFC 9110: HTTP Semantics. IETF, 2022. https://www.rfc-editor.org/rfc/rfc9110.html
3. PortSwigger Web Security Academy. Web cache poisoning. https://portswigger.net/web-security/web-cache-poisoning
4. H. V. Nguyen, L. Lo Iacono, H. Federrath. Your Cache Has Fallen: Cache-Poisoned Denial-of-Service Attack. ACM CCS 2019. https://cpdos.org/
5. Nginx. ngx_http_proxy_module. https://nginx.org/en/docs/http/ngx_http_proxy_module.html
6. Nginx. ngx_http_core_module. https://nginx.org/en/docs/http/ngx_http_core_module.html
7. Pallets Projects. Werkzeug: ProxyFix middleware. https://werkzeug.palletsprojects.com/en/stable/middleware/proxy_fix/
8. Pallets Projects. Flask documentation. https://flask.palletsprojects.com/
9. Docker. Docker Compose documentation. https://docs.docker.com/compose/
10. OWASP. A05:2021 Security Misconfiguration. https://owasp.org/Top10/A05_2021-Security_Misconfiguration/
11. MITRE. CWE-349, CWE-346, CWE-444, CWE-16, CWE-754. https://cwe.mitre.org/
12. MITRE. CAPEC-141: Cache Poisoning. https://capec.mitre.org/data/definitions/141.html
13. FIRST. CVSS v3.1 Specification Document. https://www.first.org/cvss/v3.1/specification-document
14. Project repository. https://github.com/m1d0rfeed/web-cache-poisoning-ncs
15. PlantUML. https://plantuml.com/
16. Obsidian. https://obsidian.md/

## 20. Appendices

### Appendix A. Repository, branches and archives

The repository is public at https://github.com/m1d0rfeed/web-cache-poisoning-ncs. The `main` branch contains the initial skeleton commit `11d07f9`. Diana's package is pushed on `feature/01-infrastructure-diana` with commits `ce8a06d`, `aaa3afd`, `97332fe`, `364f9ad` and `b7a7e08`. Packages 02 to 04 are delivered as contribution archives (`contributions/01_Diana_Kalugina.zip` to `04_Sergey_Lashmanov.zip`) containing the files, a patch, personal README, integration guide and manifest; their owners apply, test, commit and push them in order 01, 02, 03, 04.

The final archive `NCS_Web_Cache_Poisoning_FINAL.zip` contains `full_project/`, the four contribution archives, the report in `report/`, the 28 screenshots, the demonstration materials in `demo/`, `SUBMISSION_GUIDE.md` and `PROJECT_STATUS.md`.

### Appendix B. Commands

```bash
./scripts/deploy.sh vulnerable      # start the vulnerable environment (make up)
./scripts/deploy.sh secure          # start the secure environment (make up-secure)
./scripts/switch-env.sh secure      # switch environments, containers are recreated
./scripts/reset-cache.sh            # clear the Nginx tmpfs cache
./scripts/healthcheck.sh            # container status and endpoint checks
./scripts/poc_scenario_a.sh         # scenario A demonstration (vulnerable only)
./scripts/poc_scenario_b.sh         # scenario B demonstration (vulnerable only)
./scripts/diff-configs.sh           # vulnerable to secure Nginx diff
./scripts/run-tests.sh all          # unit, vulnerable and secure test runs
./scripts/run-expiry-test.sh        # short-TTL cache expiry test
./scripts/demo.sh                   # complete end-to-end demonstration
./scripts/stop.sh                   # stop and remove containers
```

### Appendix C. Evidence and materials

All 28 screenshots are stored in `docs/screenshots/` with `SCREENSHOTS_INDEX.md`, and the test and demo logs are in `docs/results/`. The silent demonstration video is `demo/demo.mp4` (6 min 9 s, 1920x1080, 25 fps); the narration script, scene timeline and recording guide are in `demo/`. The report source is `report/report.md`; this PDF was exported from Obsidian 1.15.1 using the print stylesheet in `report/obsidian/ncs-print.css`. The six diagrams are PlantUML sources in `docs/architecture/*.puml`, rendered with `docs/architecture/render_diagrams.sh`.
