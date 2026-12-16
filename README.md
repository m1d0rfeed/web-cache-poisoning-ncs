# Web Cache Poisoning: Denial of Service Attack and Mitigation

**Innopolis University · Network and Cyber Security · Group project (Application Security category)**

A reproducible, isolated Docker laboratory that demonstrates two different
cache vulnerabilities against a Flask application behind a caching Nginx reverse
proxy, and shows how configuration fixes stop both attacks while keeping
legitimate caching enabled.

| Team member | Work package | Branch |
|---|---|---|
| **Diana Kalugina** | Infrastructure and Application Development | `feature/01-infrastructure-diana` |
| **Ilvina Akhmetzianova** | Vulnerability Research | `feature/02-vulnerability-research` |
| **Sofia Pariiskaia** | Mitigation and Security Engineering | `feature/03-mitigation` |
| **Sergey Lashmanov** | Testing, Automation, and Integration | `feature/04-testing-documentation` |

- Repository: <https://github.com/m1d0rfeed/web-cache-poisoning-ncs>
- Default branch: `main` (initial project skeleton); the first integrated work
  package is on `feature/01-infrastructure-diana`.

## What the laboratory demonstrates

| Scenario | Vulnerable environment | Secure environment |
|---|---|---|
| **A — Web Cache Poisoning** (content integrity) | One `GET /` with `X-Forwarded-Host: campus-notices.example` is cached; independent visitors receive the modified permanent link `http://campus-notices.example/` with `X-Cache-Status: HIT`. | The header is overwritten by Nginx and ignored by Flask; the cached page keeps `http://127.0.0.1:8088/`. Unknown `Host` headers are closed with HTTP 444. |
| **B — Cache-Poisoned Denial of Service** (availability) | One `GET /notice?id=999` (404) is cached under the key shared with `/notice?id=1`; legitimate visitors get `404 HIT` with "Notice #999 does not exist" for the whole TTL. | Query strings are part of the cache key and only `200` responses are cached; `404` is never stored and carries `Cache-Control: no-store`. |
| **Legitimate caching** | `GET /` and `GET /notice?id=1`: `MISS` then `HIT`. | Unchanged: `MISS` then `HIT`, same TTL and headers. |

All experiments are local and harmless. The payload uses the reserved
`.example` domain and never contacts another host. The only published port is
`127.0.0.1:8088` (loopback); Flask is not published.

## Architecture at a glance

```text
local browser / cURL / Burp
        │  http://127.0.0.1:8088 (loopback only)
        ▼
Nginx 1.30.6  (reverse proxy + proxy_cache in tmpfs)
        │  internal Docker network "lab" (no external route)
        ▼
Flask 3.1.3 + Gunicorn  →  Campus Notice Board, /lab observer, /healthz
```

- **Nginx** handles request validation, caching, cache status headers and logs.
- **Flask** renders public pages, the uncached observer page and error pages.
  `LAB_MODE=vulnerable|secure` selects the application behaviour.
- **Docker Compose** runs exactly two containers and pins the Nginx image by digest.

Full description and diagrams: [`docs/architecture/ARCHITECTURE.md`](docs/architecture/ARCHITECTURE.md).

![System architecture](docs/architecture/01_system_architecture.png)

## Requirements

- Linux host with Docker Engine and Docker Compose v2+ (tested on Kali Linux
  2026.3 with Docker 29.9.3 and Docker Compose v5.7.0).
- Python 3.11+ with the packages from `requirements.txt` for running pytest on
  the host (`Flask`, `pytest`, `requests`; already installed on the lab Kali VM).
- `curl`, `bash`, `make` (optional). Internet access is needed only to build or
  pull the images for the first time.

## Quick start

```bash
git clone git@github.com:m1d0rfeed/web-cache-poisoning-ncs.git
cd web-cache-poisoning-ncs

./scripts/deploy.sh vulnerable     # or: make up
./scripts/deploy.sh secure         # or: make up-secure
./scripts/reset-cache.sh           # clear the in-memory Nginx cache
./scripts/stop.sh                  # stop and remove the containers
```

Open in a browser on the Kali VM:

- Notice board: <http://127.0.0.1:8088/>
- Notice page: <http://127.0.0.1:8088/notice?id=1>
- Cache observer (never cached): <http://127.0.0.1:8088/lab>

### Common commands

| Task | Command |
|---|---|
| Deploy the vulnerable environment | `./scripts/deploy.sh vulnerable` · `make up` |
| Deploy the secure environment | `./scripts/deploy.sh secure` · `make up-secure` |
| Switch environment | `./scripts/switch-env.sh secure` · `make switch MODE=secure` |
| Clear the cache | `./scripts/reset-cache.sh` · `make reset-cache` |
| Container/endpoint health | `./scripts/healthcheck.sh` · `make health` |
| Follow logs | `docker compose logs -f nginx` · `make logs` |
| Scenario A cURL demonstration | `./scripts/poc_scenario_a.sh` · `make poc-a` |
| Scenario B cURL demonstration | `./scripts/poc_scenario_b.sh` · `make poc-b` |
| Full automated test suite | `./scripts/run-tests.sh all` · `make test` |
| Short-TTL cache expiry test | `./scripts/run-expiry-test.sh` · `make test-expiry` |
| End-to-end demonstration | `./scripts/demo.sh` · `make demo` |
| Show the Nginx config diff | `./scripts/diff-configs.sh` · `make diff` |
| Stop the lab | `./scripts/stop.sh` · `make down` |

Environment variables (optional):

| Variable | Default | Purpose |
|---|---|---|
| `LAB_MODE` | `vulnerable` | Selects the Nginx configuration and Flask behaviour. Set by `deploy.sh`. |
| `CACHE_TTL_SECONDS` | `300` | Cache lifetime used by Nginx and Flask. |
| `ALLOWED_HOSTS` | `127.0.0.1,localhost` | Host allowlist for secure mode. |
| `BASE_URL` | `http://127.0.0.1:8088` | Base URL used by scripts and tests. |

## Observing the scenarios

### Normal caching

```bash
./scripts/reset-cache.sh
curl -sS -D - -o /dev/null http://127.0.0.1:8088/ | grep -iE 'HTTP/|X-Cache-Status|X-Rendered-At|Cache-Control'
curl -sS -D - -o /dev/null http://127.0.0.1:8088/ | grep -iE 'HTTP/|X-Cache-Status|X-Rendered-At|Cache-Control'
```

The first request is a `MISS` rendered by Flask; the second is a `HIT` with the
same `X-Rendered-At`. The observer page sends the same real requests and shows
status, cache result, computed response age, headers and the permanent link
extracted from the returned HTML.

### Scenario A — Web Cache Poisoning (vulnerable)

```bash
./scripts/reset-cache.sh
# attacker: one request with the unkeyed header (cold cache)
curl -sS -D - -o /dev/null -H 'X-Forwarded-Host: campus-notices.example' http://127.0.0.1:8088/
# independent visitor: receives the cached modified page
curl -sS http://127.0.0.1:8088/ | grep -o 'id="canonical-link">[^<]*'
```

### Scenario B — Cache-Poisoned DoS (vulnerable)

```bash
./scripts/reset-cache.sh
# attacker: one request for a non-existent notice
curl -sS -D - -o /dev/null 'http://127.0.0.1:8088/notice?id=999'
# legitimate visitor: gets the cached 404
curl -sS -D - -o /dev/null 'http://127.0.0.1:8088/notice?id=1'
```

The complete guided versions with assertions are `scripts/poc_scenario_a.sh`,
`scripts/poc_scenario_b.sh` and `scripts/demo.sh`.

## Testing

```bash
./scripts/run-tests.sh all
```

The script runs the in-process unit tests, deploys the vulnerable environment
and runs the live suite, then deploys the secure environment and runs the live
suite again. Mode-specific tests are skipped with an explicit reason in the
other environment. The full run leaves the secure environment deployed.

Typical results from the recorded QA runs:

| Run | Result |
|---|---|
| Flask unit tests (`tests/test_app_unit.py`) | 23 passed |
| Vulnerable environment (`test_security_regression.py` + `test_live_lab.py`) | 16 passed, 11 skipped (secure-only tests and long-TTL expiry test) |
| Secure environment (same files) | 24 passed, 3 skipped (vulnerable-only tests) |
| Complete suite in secure environment | 47 passed, 3 skipped |
| Cache expiry with `CACHE_TTL_SECONDS=6` | 1 passed (about 9 s) |

See [`docs/testing/TEST_PLAN.md`](docs/testing/TEST_PLAN.md) and
[`docs/testing/TEST_RESULTS.md`](docs/testing/TEST_RESULTS.md) for the matrix
and the saved outputs in `docs/results/`.

## Vulnerable vs secure configuration

| Aspect | Vulnerable | Secure |
|---|---|---|
| Nginx config | `nginx/vulnerable/default.conf.template` | `nginx/secure/default.conf.template` |
| Unknown `Host` | Accepted | Closed by default server (`return 444`) |
| `X-Forwarded-Host` | Forwarded from client | Overwritten with validated `$http_host` |
| Cache key | `$scheme$host$uri` | `$scheme$host$uri$is_args$args` |
| Cached status codes | `200`, `404` | `200` only |
| Flask `ProxyFix` | Trusts forwarded host | Disabled; hostname allowlist |
| 4xx `Cache-Control` | Not sent | `no-store` |

Full reasoning, trade-offs and retest results:
[`docs/mitigation/MITIGATION.md`](docs/mitigation/MITIGATION.md).

## Project structure

```text
web-cache-poisoning-ncs/
├── app/                         Flask application, templates, CSS, JS
├── nginx/
│   ├── vulnerable/              vulnerable Nginx template
│   └── secure/                  mitigated Nginx template
├── tests/                       pytest unit, security regression and live tests
├── scripts/                     deploy, stop, reset, switch, PoC, demo, tests
├── docs/
│   ├── architecture/            architecture docs, 6 PlantUML diagrams (+ .puml sources and render script)
│   ├── research/                WCP, CPDoS, root cause, Burp verification
│   ├── mitigation/              mitigation decisions and config comparison
│   ├── testing/                 test plan and test results
│   ├── screenshots/             28 real screenshots + index + capture script
│   ├── results/                 real test, demo and evidence logs
│   └── team/                    personal READMEs for each team member
├── report/                      report.md, report.pdf, Obsidian print snippet (obsidian/)
├── demo/                        demo.mp4 (silent, 6:09), voiceover_en.txt, demo_timeline.txt, guide
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── Makefile
├── .gitignore / .dockerignore
└── README.md
```

## Documentation map

| Document | Content |
|---|---|
| [`docs/architecture/ARCHITECTURE.md`](docs/architecture/ARCHITECTURE.md) | Components, isolation, routes, headers, request lifecycle, cache reset |
| [`docs/research/WEB_CACHE_POISONING.md`](docs/research/WEB_CACHE_POISONING.md) | Scenario A theory, steps, evidence, CWE and CVSS |
| [`docs/research/CACHE_POISONED_DOS.md`](docs/research/CACHE_POISONED_DOS.md) | Scenario B theory, difference from WCP and volumetric DoS, CWE and CVSS |
| [`docs/research/ROOT_CAUSE_ANALYSIS.md`](docs/research/ROOT_CAUSE_ANALYSIS.md) | Causal chains, fix mapping, verification summary |
| [`docs/research/BURP_VERIFICATION.md`](docs/research/BURP_VERIFICATION.md) | Burp Suite Repeater/HTTP history reproduction steps and captured evidence |
| [`docs/mitigation/MITIGATION.md`](docs/mitigation/MITIGATION.md) | Each configuration change, rationale, trade-offs, retesting |
| [`docs/testing/TEST_PLAN.md`](docs/testing/TEST_PLAN.md) | Test levels, coverage matrix, pass criteria |
| [`docs/testing/TEST_RESULTS.md`](docs/testing/TEST_RESULTS.md) | Actual test run results with links to logs |
| [`docs/screenshots/SCREENSHOTS_INDEX.md`](docs/screenshots/SCREENSHOTS_INDEX.md) | All 28 screenshots with captions and evidence purpose |
| [`docs/team/`](docs/team) | Personal READMEs with responsibilities, defence notes and Q&A |
| [`report/report.md`](report/report.md) · [`report/report.pdf`](report/report.pdf) | Full report in Markdown, exported to PDF from Obsidian (print snippet in `report/obsidian/`) |
| [`demo/DEMO_RECORDING_GUIDE.md`](demo/DEMO_RECORDING_GUIDE.md) | Recorded silent video, scene-by-scene recording guide, voiceover and timeline |

## Report highlights

- **CWE:** Scenario A — CWE-349 (primary), CWE-346, CWE-16. Scenario B —
  CWE-444 (primary, cache/origin URI interpretation mismatch), CWE-16, CWE-754.
- **CVSS v3.1 (lab assumptions):**
  - Scenario A — `CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:C/C:N/I:L/A:N` = **4.0 Medium**
    (harmless link-only payload; `AC:L` gives 5.8, `I:H` gives 8.6 for a
    production content-injection payload).
  - Scenario B — `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H` = **7.5 High**.
- No CVE identifier is assigned: this is a custom laboratory application, not a
  published product vulnerability.
- **Report and diagrams:** the report is written in Markdown (`report/report.md`)
  and exported to PDF from Obsidian using the print snippet in `report/obsidian/`.
  All six diagrams are PlantUML sources (`docs/architecture/*.puml`), rendered
  with `docs/architecture/render_diagrams.sh`.

## Screenshots and demonstration

- 28 screenshots in `docs/screenshots/` were captured on the Kali VM from real
  command output (xterm on Xvfb) and real browser sessions (Chromium via
  Selenium), including Burp Suite Community Edition 2026.7.2.
- Reproduction script: `docs/screenshots/capture_screenshots.py` (documents how
  each image was produced; not needed to run the lab).
- Demonstration video: `demo/demo.mp4` is a silent 6:09 screen recording
  (1920×1080, 25 fps, H.264, no audio) made from live terminal commands and
  real browser interactions on the Kali VM. The recording guide
  (`demo/DEMO_RECORDING_GUIDE.md`), the English narration script with
  timestamps (`demo/voiceover_en.txt`) and the scene timeline
  (`demo/demo_timeline.txt`) explain the scenes and how to add the voiceover.

## Safety and responsible use

This project is an educational laboratory. Both weaknesses are intentional and
only exist in the `vulnerable` configuration, which is bound to loopback and
uses harmless `.example` content. Do not expose the vulnerable environment to a
network or reuse its configuration in production. The secure configuration
keeps caching enabled and applies the mitigations described in the report.

## License and academic use

Course project for Network and Cyber Security at Innopolis University. The code
and documentation are provided for academic and educational use.
