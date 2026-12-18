# Test Results

**Work package 04 — Testing, Automation, and Integration (Sergey Lashmanov)**

This page summarises the final quality-assurance runs executed on the Kali VM
on **15 December 2026 (22:02–22:07 UTC system time)** from a clean stop/deploy
of the project. Full logs are stored in `docs/results/`; the commands below
reproduce them.

## 1. Environment of the recorded run

| Item | Value |
|---|---|
| Host | Kali Linux Rolling 2026.3, kernel `7.0.12+kali-amd64`, 4 vCPU, 7.7 GiB RAM |
| Docker / Compose | Docker 29.9.3 · Docker Compose v5.7.0 |
| Application | Flask 3.1.3 · Werkzeug 3.1.9 · Gunicorn 23.0.0 (Python 3.13-slim) |
| Proxy | Nginx 1.30.6 (`nginx:stable-alpine@sha256:583b7f2f…c311`) |
| Host Python | 3.14.8 · pytest 9.1.1 · requests 2.32.5 |
| Clean start | `./scripts/stop.sh` then `./scripts/deploy.sh vulnerable` (both containers healthy) |
| GitHub | `main` at `11d07f9`; `feature/01-infrastructure-diana` pushed at `b7a7e08` |

## 2. Summary of results

| Run | Command | Outcome | Time | Log |
|---|---|---|---|---|
| Flask unit tests | `python3 -m pytest tests/test_app_unit.py -v -rs` | **23 passed** | 0.54 s | `docs/results/test_results_unit.txt` |
| Vulnerable live suite | `python3 -m pytest tests/test_security_regression.py tests/test_live_lab.py -v -rs` (vulnerable deployed) | **16 passed, 11 skipped** | 18.41 s | `docs/results/test_results_vulnerable.txt` |
| Secure live suite | same command (secure deployed) | **24 passed, 3 skipped** | 23.20 s | `docs/results/test_results_secure.txt` |
| Complete suite in secure mode | `python3 -m pytest tests -v -rs` | **47 passed, 3 skipped** | 20.93 s | `docs/results/test_results_secure_full.txt` |
| Cache expiry (short TTL) | `./scripts/run-expiry-test.sh` | **1 passed, 15 deselected**; deployment restored; "Cache expiry test passed." | 9.18 s (test) | `docs/results/test_results_expiry.txt` |
| End-to-end demo | `./scripts/demo.sh` | **exit code 0**; POISONED, DENIAL OF SERVICE, MITIGATED, REJECTED, RECOVERED, Demonstration finished | — | `docs/results/demo_run.txt` |

All commands exited with code `0`. No test failed.

### Skipped tests and why

| Run | Skipped | Reason (as printed by pytest) |
|---|---|---|
| Vulnerable live suite | 6 tests in `test_security_regression.py` | `secure regression tests require secure mode (current mode: vulnerable)` |
| Vulnerable live suite | `test_vulnerable_cached_error_expires_after_ttl` | `cache TTL is 300s; run ./scripts/run-expiry-test.sh to verify expiration with a short TTL` |
| Vulnerable live suite | 4 secure tests in `test_live_lab.py` | `test requires the secure environment (current: vulnerable)` |
| Secure live suite / secure full suite | 3 tests in `test_live_lab.py` | `test requires the vulnerable environment (current: secure)` — the two positive attack tests and the expiry test |

The expiry test is not lost: `./scripts/run-expiry-test.sh` deployed the
vulnerable environment with `CACHE_TTL_SECONDS=6`, executed exactly that test
(1 passed), and restored the default 300-second deployment.

## 3. What passed in each mode

### Vulnerable environment (16 passed)

- All 5 secure-mode unit tests in `test_security_regression.py` (they load the
  Flask app in secure mode in-process and do not need Docker).
- 9 mode-independent live tests: container health, loopback-only publishing,
  health endpoint, public pages availability, observer/BYPASS, security
  headers, home and notice cache lifecycle (`MISS → HIT`), cache reset.
- 2 positive vulnerability tests:
  - `test_vulnerable_web_cache_poisoning` — attacker request with
    `X-Forwarded-Host` is a `MISS` with link `http://campus-notices.example/`;
    independent visitor receives `200 HIT` with the same render time and the
    poisoned link; a second visitor too; cache reset restores the clean page.
  - `test_vulnerable_cache_poisoned_dos` — single request to `/notice?id=999`
    stores a 404; `/notice?id=1` returns `404 HIT` mentioning notice #999 and
    persists one second later; cache reset restores the legitimate `200`.

### Secure environment (24 passed)

- All 5 secure unit tests and 6 secure live regression tests from
  `test_security_regression.py` (forwarded host ignored, unknown host rejected,
  query-string key separation, errors never cached, legitimate caching, observer
  bypass).
- 9 mode-independent live tests (same as above).
- 4 secure integration tests from `test_live_lab.py`:
  forwarding-header poisoning prevented, unknown `Host` rejected with the cache
  untouched, cache-poisoned DoS prevented (`404 MISS` + `no-store` twice, valid
  notice `200 MISS → 200 HIT`), legitimate caching preserved for `/`,
  `/notice?id=1` and separate `/notice?id=2`.

### Complete suite in secure mode (47 passed)

`23` unit tests + `11` security regression tests + `13` live tests = `47 passed`;
`3` vulnerable-only tests skipped.

## 4. Evidence collected after the test runs

| File | Content |
|---|---|
| `docs/results/environment_info.txt` | System snapshot, clean stop/deploy and health output. |
| `docs/results/test_results_unit.txt` | Full unit test output. |
| `docs/results/test_results_vulnerable.txt` | Full vulnerable live suite output with skip reasons. |
| `docs/results/test_results_secure.txt` | Full secure live suite output with skip reasons. |
| `docs/results/test_results_secure_full.txt` | Full `pytest tests` run in secure mode. |
| `docs/results/test_results_expiry.txt` | Short-TTL expiry run and deployment restore. |
| `docs/results/demo_run.txt` | Complete end-to-end demo output. |
| `docs/results/evidence/scenario_a_vulnerable.txt` | Raw Scenario A PoC output (`poc_scenario_a.sh`). |
| `docs/results/evidence/scenario_b_vulnerable.txt` | Raw Scenario B PoC output (`poc_scenario_b.sh`). |
| `docs/results/evidence/nginx_logs_vulnerable.txt` | Real Nginx log lines for both attacks in the vulnerable environment + healthy container status. |
| `docs/results/evidence/secure_retest_evidence.txt` | Real retest outputs in the secure environment (XFH ignored, Host 444, 404 no-store/MISS, valid notice 200 MISS→HIT, `?id=2` separate, BYPASS headers). |
| `docs/results/evidence/burp_requests.txt` | Requests sent through the Burp Suite proxy and the observed responses. |

Key lines from `nginx_logs_vulnerable.txt`:

```text
2026-12-15T22:06:02+00:00 172.19.0.1 "GET / HTTP/1.1" 200 cache=MISS bytes=4326 rt=0.002 host="127.0.0.1" xfh="campus-notices.example" xff="-" ua="attacker-curl"
2026-12-15T22:06:02+00:00 172.19.0.1 "GET / HTTP/1.1" 200 cache=HIT bytes=4326 rt=0.000 host="127.0.0.1" xfh="-" xff="-" ua="independent-visitor"
2026-12-15T22:06:04+00:00 172.19.0.1 "GET /notice?id=999 HTTP/1.1" 404 cache=MISS bytes=2069 rt=0.006 host="127.0.0.1" xfh="-" xff="-" ua="attacker-curl"
2026-12-15T22:06:04+00:00 172.19.0.1 "GET /notice?id=1 HTTP/1.1" 404 cache=HIT bytes=2069 rt=0.000 host="127.0.0.1" xfh="-" xff="-" ua="independent-visitor"
```

Key lines from `secure_retest_evidence.txt`:

```text
Scenario A attempt: HTTP/1.1 200 OK · X-Cache-Status: MISS · X-Lab-Mode: secure
                    permanent link: http://127.0.0.1:8088/
Independent visitor: HTTP/1.1 200 OK · X-Cache-Status: HIT · X-Lab-Mode: secure
                    permanent link: http://127.0.0.1:8088/
Forged Host:        curl: (52) Empty reply from server
Scenario B:         /notice?id=999 → 404, Cache-Control: no-store, MISS (twice)
                    /notice?id=1  → 200 MISS (heading "Library extended hours during the exam period") then 200 HIT
```

## 5. Screenshots of the same runs

The 28 screenshots in `docs/screenshots/` were captured from the same commands
on the same code before the final documentation pass (no functional code was
changed afterwards; only docs, report and result logs were added). Most relevant
to the test results:

- `24_pytest_secure_full.png` — 47 passed, 3 skipped.
- `16_pytest_vulnerable.png` — 16 passed, 11 skipped.
- `25_pytest_unit_tests.png` — 23 passed.
- `26_expiry_test_short_ttl.png` — expiry test passed with TTL=6 s.
- `19_secure_retest_wcp.png`, `20_secure_retest_cpdos.png`,
  `21_observer_secure.png` — manual secure retest.
- `08_wcp_curl_attack_victim.png`, `09_observer_wcp_poisoned.png`,
  `12_cpdos_curl_attack_victim.png`, `13_observer_cpdos_blocked.png`,
  `14_cpdos_recovery_after_reset.png` — vulnerable demonstrations.

## 6. Reproducing these results

```bash
cd ~/web-cache-poisoning-ncs

# All of the following were run for this page:
python3 -m pytest tests/test_app_unit.py -v -rs
./scripts/deploy.sh vulnerable
python3 -m pytest tests/test_security_regression.py tests/test_live_lab.py -v -rs
./scripts/run-expiry-test.sh
./scripts/demo.sh
./scripts/deploy.sh secure
python3 -m pytest tests/test_security_regression.py tests/test_live_lab.py -v -rs
python3 -m pytest tests -v -rs
```

The final state after these runs is the **secure** environment deployed on
`127.0.0.1:8088`.

## 7. Notes and limitations

- Timestamps in logs and screenshots are real system times of the Kali VM at
  the moment of capture; they differ between runs and that is expected.
- The report (`report/report.md`, exported to `report/report.pdf` from Obsidian)
  and screenshot capture (`docs/screenshots/capture_screenshots.py`) are
  documentation steps; they are not required to run the laboratory or the tests.
  Diagram sources (`docs/architecture/*.puml`) are rendered with PlantUML.
- Burp Suite verification is manual; the captured Burp screenshots cover
  Scenario A, and the Scenario B Repeater sequence is documented in
  `docs/research/BURP_VERIFICATION.md`.
- The silent demonstration video (`demo/demo.mp4`, 6:09, 1920×1080, 25 fps,
  H.264, no audio) was recorded on the Kali VM from live terminal and browser
  sessions. The English narration in `demo/voiceover_en.txt` is recorded
  separately by the team; `demo/DEMO_RECORDING_GUIDE.md` explains how to mux it
  onto the existing video.
