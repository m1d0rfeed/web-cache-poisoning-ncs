# Screenshots Index

All 28 images in this directory were captured on the Kali Linux VM from real
command output and real browser sessions while the Docker laboratory was
running. No image is mocked, edited to add evidence, or generated from expected
results.

How they were produced (`capture_screenshots.py`):

- **Terminal images** are real `xterm` windows in a virtual display (Xvfb
  `:99`, 1920×1080) running actual commands in the project directory. The
  window is captured with ImageMagick `import` and trimmed of empty background.
- **Browser images** are Chromium screenshots taken with Selenium against the
  running stack at `http://127.0.0.1:8088`.
- **Burp Suite images** are screenshots of Burp Suite Community Edition
  `v2026.7.2` running in the same virtual display, driven through its real UI
  (requests were sent through Burp's proxy on `127.0.0.1:8080`).
- **Interface screenshots** `03`, `06`, `09`, `11`, `13`, `21`, `22` and `23`
  were recaptured after the web interface was redesigned as a dark, minimal
  laboratory application.

## Vulnerable environment

| # | File | Evidence shown |
|---|---|---|
| 01 | `01_deploy_vulnerable.png` | `./scripts/deploy.sh vulnerable` output: both containers healthy, `127.0.0.1:8088->8080/tcp`, `/healthz` returns `"mode":"vulnerable"`. |
| 02 | `02_containers_healthy_loopback.png` | `docker compose ps` (app `5000/tcp` internal; nginx published on loopback only), `docker compose port nginx 8080` = `127.0.0.1:8088`, `/healthz` JSON and `GET /` status 200. |
| 03 | `03_web_home_vulnerable.png` | Public home page in vulnerable mode: featured notice, permanent link `http://127.0.0.1:8088/`, rendered time, cache policy. |
| 04 | `04_cache_miss.png` | After a controlled cache reset, the first `GET /` returns `HTTP 200`, `X-Cache-Status: MISS`, `Cache-Control: public, max-age=300`, permanent link `http://127.0.0.1:8088/`. |
| 05 | `05_cache_hit.png` | Second `GET /` two seconds later returns `X-Cache-Status: HIT` with the same `X-Rendered-At` as the first render and a later `Date`. |
| 06 | `06_observer_normal.png` | Cache observer in vulnerable mode after probing both pages twice: Home `HTTP 200 / HIT`, Featured notice `HTTP 200 / HIT`, both legitimate, permanent links on `127.0.0.1:8088`. |
| 07 | `07_vulnerable_nginx_config.png` | Numbered excerpts of `nginx/vulnerable/default.conf.template`: client `X-Forwarded-Host` forwarded, cache key `"$scheme$host$uri"`, `proxy_cache_valid 404`. |
| 08 | `08_wcp_curl_attack_victim.png` | Scenario A cURL demonstration: attacker request with `X-Forwarded-Host: campus-notices.example` → `MISS`, link `http://campus-notices.example/`; independent visitor → `HIT`, same poisoned link and render time. |
| 09 | `09_observer_wcp_poisoned.png` | Cache observer after the poisoning request: Home `200 / HIT` with permanent link `http://campus-notices.example/` and a red "Modified page" interpretation; Featured notice remains a legitimate cached page. |
| 10 | `10_wcp_nginx_logs.png` | Real Nginx access log: attacker request `cache=MISS ... xfh="campus-notices.example"`, visitor request `cache=HIT ... xfh="-"`. |
| 11 | `11_web_notice_normal.png` | Legitimate notice page `N-2026-014` ("Library extended hours during the exam period") in the browser, with notice information and permanent link. |
| 12 | `12_cpdos_curl_attack_victim.png` | Scenario B cURL demonstration: one request for `/notice?id=999` → `404 MISS`, no `Cache-Control`; visitor requesting `/notice?id=1` → `404 HIT` with "Notice #999 does not exist…"; second visitor one second later still gets `404 HIT`. |
| 13 | `13_observer_cpdos_blocked.png` | Cache observer after the 404 was cached: Featured notice probe shows `HTTP 404`, `Cache: HIT`, "Notice #999 does not exist…", red "Error response" interpretation; Home page still `200 MISS` legitimate. |
| 14 | `14_cpdos_recovery_after_reset.png` | After `./scripts/reset-cache.sh`, `/notice?id=1` returns `HTTP 200 MISS` and then `200 HIT` with the legitimate heading "Library extended hours during the exam period". |
| 15 | `15_cpdos_nginx_logs.png` | Real Nginx access log: `/notice?id=999` `404 cache=MISS` and `/notice?id=1` `404 cache=HIT`. |
| 16 | `16_pytest_vulnerable.png` | pytest in the vulnerable environment: 16 passed, 11 skipped; skipped reasons are secure-only tests and the long-TTL expiry test. |

## Secure environment

| # | File | Evidence shown |
|---|---|---|
| 17 | `17_switch_to_secure.png` | `./scripts/deploy.sh secure` output: both containers healthy on loopback, `/healthz` returns `"mode":"secure"`. |
| 18 | `18_config_changes_diff.png` | Functional Nginx diff (comments and mode labels omitted): default server `return 444`, `server_name 127.0.0.1 localhost`, `X-Forwarded-Host $http_host`, cache key with `$is_args$args`, removal of `proxy_cache_valid 404`. |
| 19 | `19_secure_retest_wcp.png` | Scenario A retest in secure mode: attacker request with `X-Forwarded-Host` → `200 MISS`, "secure", permanent link stays `http://127.0.0.1:8088/`; visitor → `200 HIT` clean; `Host: campus-notices.example` → curl exit code 52 ("Empty reply from server", Nginx 444); visitor still gets clean `HIT`. |
| 20 | `20_secure_retest_cpdos.png` | Scenario B retest: `/notice?id=999` twice → `404 MISS` with `Cache-Control: no-store` both times; `/notice?id=1` → `200 MISS` then `200 HIT` with the legitimate heading. |
| 21 | `21_observer_secure.png` | Cache observer in secure mode after attempted attacks: both Home and Featured notice show `HTTP 200`, `Cache: HIT`, legitimate links on `127.0.0.1:8088`, green "Cached copy served by Nginx" interpretations. |
| 22 | `22_web_home_secure.png` | Public home page in secure mode (clean cached page, green secure mode label). |
| 23 | `23_web_home_mobile_secure.png` | Responsive mobile layout of the home page (430 px viewport). |
| 24 | `24_pytest_secure_full.png` | Complete pytest run in secure mode: 47 passed, 3 skipped (vulnerable-only tests skipped by design). |
| 25 | `25_pytest_unit_tests.png` | Flask unit tests: 23 passed. |
| 26 | `26_expiry_test_short_ttl.png` | `./scripts/run-expiry-test.sh`: deploys vulnerable with `CACHE_TTL_SECONDS=6`, test `test_vulnerable_cached_error_expires_after_ttl` PASSED, default deployment restored, "Cache expiry test passed." |

## Burp Suite Community Edition

| # | File | Evidence shown |
|---|---|---|
| 27 | `27_burpsuite_repeater_poisoned_link.png` | Burp Repeater with the attacker request (`X-Forwarded-Host: campus-notices.example`); the response HTML panel is scrolled to the highlighted permanent link `http://campus-notices.example/`. |
| 28 | `28_burpsuite_http_history_hit.png` | Burp Proxy HTTP history with the independent `burp-victim` request selected: response headers include `X-Cache-Status: HIT`, `X-Rendered-At`, `Cache-Control: public, max-age=300`, `X-Lab-Mode: vulnerable`. The victim request itself has no `X-Forwarded-Host` header. |

## Mapping to report figures

The report uses these images together with the six diagrams from
`docs/architecture/`. Terminal screenshots are presented at readable width;
the report captions identify the figure and what it proves.
