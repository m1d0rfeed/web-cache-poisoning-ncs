# Web Cache Poisoning: Denial of Service Attack and Mitigation

**Innopolis University · Network and Cyber Security · Group project (Application Security)**

Work package 01 — Infrastructure and Application Development (Diana Kalugina):
a Flask "Campus Notice Board" application behind a caching Nginx reverse proxy,
running in an isolated two-container Docker laboratory on loopback only.

| Team member | Work package | Branch |
|---|---|---|
| Diana Kalugina | 01 — Infrastructure and Application Development | `feature/01-infrastructure-diana` |
| Ilvina Akhmetzianova | 02 — Vulnerability Research | `feature/02-vulnerability-research` |
| Sofia Pariiskaia | 03 — Mitigation and Security Engineering | `feature/03-mitigation` |
| Sergey Lashmanov | 04 — Testing, Automation, and Integration | `feature/04-testing-documentation` |

## What is in this work package

- Flask application (`app/`) with the public notice board, notice detail page
  (`/notice?id=N`), HTML error page, uncached laboratory observer (`/lab`) and
  health endpoint (`/healthz`).
- Dependency-free responsive UI (HTML, CSS, a small amount of JavaScript).
- `Dockerfile` and `docker-compose.yml` for two services: `app` (Flask +
  Gunicorn, internal only) and `nginx` (reverse proxy + `proxy_cache` in tmpfs,
  published on `127.0.0.1:8088` only).
- Vulnerable Nginx configuration (`nginx/vulnerable/default.conf.template`).
- Scripts for deployment, shutdown, cache reset and environment switching.
- 23 Flask unit tests (`tests/test_app_unit.py`) and shared helpers.
- Architecture documentation and the first three diagrams
  (`docs/architecture/ARCHITECTURE.md`).

The secure Nginx configuration is added by work package 03; until then
`./scripts/deploy.sh secure` reports that `nginx/secure/default.conf.template`
is missing.
The vulnerability demonstrations, full test suite, screenshots, report and demo
materials are added by work packages 02–04. The integrated project lives in the
final course archive.

## Architecture at a glance

```text
local browser / cURL
      │  http://127.0.0.1:8088 (loopback only)
      ▼
Nginx 1.30.6  (reverse proxy + proxy_cache in tmpfs)
      │  internal Docker network "lab" (no external route)
      ▼
Flask 3.1.3 + Gunicorn  →  /, /notice?id=N, /lab, /healthz
```

![System architecture](docs/architecture/01_system_architecture.png)

More details: [`docs/architecture/ARCHITECTURE.md`](docs/architecture/ARCHITECTURE.md).

## Quick start

```bash
./scripts/deploy.sh vulnerable     # or: make up
./scripts/healthcheck.sh           # or: make health
./scripts/reset-cache.sh           # clear the in-memory Nginx cache
./scripts/stop.sh                  # stop and remove the containers
```

URLs:

- Notice board: <http://127.0.0.1:8088/>
- Notice page: <http://127.0.0.1:8088/notice?id=1>
- Cache observer (never cached): <http://127.0.0.1:8088/lab>
- Health endpoint: <http://127.0.0.1:8088/healthz>

### Command reference

| Task | Command |
|---|---|
| Deploy the vulnerable environment | `./scripts/deploy.sh vulnerable` · `make up` |
| Switch environment | `./scripts/switch-env.sh <vulnerable\|secure>` · `make switch MODE=secure` |
| Clear the cache | `./scripts/reset-cache.sh` · `make reset-cache` |
| Health and endpoints | `./scripts/healthcheck.sh` · `make health` |
| Container status | `docker compose ps` · `make ps` |
| Logs | `docker compose logs -f nginx` · `make logs` |
| Stop the lab | `./scripts/stop.sh` · `make down` |
| Unit tests | `python3 -m pytest tests/test_app_unit.py -v` |

Environment variables (optional): `LAB_MODE` (`vulnerable`/`secure`, set by
`deploy.sh`), `CACHE_TTL_SECONDS` (default `300`), `ALLOWED_HOSTS` (default
`127.0.0.1,localhost`), `BASE_URL` (default `http://127.0.0.1:8088`).

## Normal caching

```bash
./scripts/reset-cache.sh
curl -sS -D - -o /dev/null http://127.0.0.1:8088/ | grep -iE 'HTTP/|X-Cache-Status|X-Rendered-At|Cache-Control'
curl -sS -D - -o /dev/null http://127.0.0.1:8088/ | grep -iE 'HTTP/|X-Cache-Status|X-Rendered-At|Cache-Control'
```

The first request is a `MISS` rendered by Flask, the second is a `HIT` from
Nginx with the same `X-Rendered-At`. `/lab`, `/healthz` and `/static/` bypass
the cache (`X-Cache-Status: BYPASS`).

## Project structure (this work package)

```text
├── app/                     Flask app, templates, CSS, observer JavaScript
├── nginx/vulnerable/        vulnerable Nginx template
├── scripts/                 deploy, stop, reset-cache, switch-env, healthcheck
├── tests/                   helpers.py, test_app_unit.py (23 tests)
├── docs/architecture/       ARCHITECTURE.md, PlantUML sources + PNGs 01–03, render_diagrams.sh
├── docs/team/               personal README for work package 01
├── Dockerfile, docker-compose.yml, requirements.txt, Makefile
└── README.md
```

## Safety

This is an educational laboratory. The vulnerable configuration is intentional,
is bound to loopback and must never be exposed to a network or used in
production. All demonstration content is synthetic and harmless.
