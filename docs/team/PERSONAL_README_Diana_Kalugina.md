# Personal README — Diana Kalugina

**Work package 01 — Infrastructure and Application Development**
**Git branch:** `feature/01-infrastructure-diana` (completed and pushed to GitHub)

- Repository: <https://github.com/m1d0rfeed/web-cache-poisoning-ncs>
- Branch: <https://github.com/m1d0rfeed/web-cache-poisoning-ncs/tree/feature/01-infrastructure-diana>
- Compare with `main`: <https://github.com/m1d0rfeed/web-cache-poisoning-ncs/compare/main...feature/01-infrastructure-diana>
- Commits (oldest → newest):
  1. `ce8a06d` — feat(app): add Flask Campus Notice Board and laboratory observer page — <https://github.com/m1d0rfeed/web-cache-poisoning-ncs/commit/ce8a06d6aa77deaf8d7dde131af632b806fc5338>
  2. `aaa3afd` — feat(infra): add Docker image, isolated Compose lab and lifecycle scripts — <https://github.com/m1d0rfeed/web-cache-poisoning-ncs/commit/aaa3afd31527d0de663f123304e21db9710bd545>
  3. `97332fe` — feat(nginx): add vulnerable caching reverse proxy configuration — <https://github.com/m1d0rfeed/web-cache-poisoning-ncs/commit/97332fe979b4dfcaa1eedaae5310d8a85d8e610a>
  4. `364f9ad` — docs(architecture): add architecture documentation and diagrams — <https://github.com/m1d0rfeed/web-cache-poisoning-ncs/commit/364f9adc0a74817bf25528ac363b2547ea5f4cef>
  5. `b7a7e08` — docs: add README and personal README for work package 01 — <https://github.com/m1d0rfeed/web-cache-poisoning-ncs/commit/b7a7e08866b6eb88fd6060f02c7c2983772e8218>
- Git identity used for these commits: `Diana Kalugina <132262468+m1d0rfeed@users.noreply.github.com>` (repository-local configuration; no global Git configuration was changed and no credentials are stored in the repository).

## 1. Assigned responsibilities

- System architecture of the isolated laboratory.
- Flask backend and the Campus Notice Board user interface (HTML, CSS, light JavaScript).
- `Dockerfile`, `docker-compose.yml`, `requirements.txt`, `.dockerignore`.
- Initial Nginx configuration (the vulnerable environment).
- Deployment, shutdown, cache reset and environment switching scripts.
- Architecture diagrams and their documentation.
- Initial verification of the infrastructure and application work package.

## 2. Files owned by this work package

| Path | Purpose |
|---|---|
| `app/app.py` | Flask application: routes `/`, `/notice`, `/lab`, `/healthz`; `LAB_MODE` handling; caching and security headers; error pages. |
| `app/templates/base.html`, `index.html`, `notice.html`, `error.html`, `lab.html` | Server-rendered UI and the laboratory observer page. |
| `app/static/css/style.css` | Dependency-free responsive dark stylesheet (near-black background, sans-serif typography, compact tables, one muted accent colour, state colours only for results). |
| `app/static/js/lab.js` | Sends real probe requests from the observer page and renders real status, headers and extracted content. |
| `Dockerfile`, `.dockerignore` | Python 3.13-slim image, unprivileged `app` user, Gunicorn, health check. |
| `docker-compose.yml` | Two services (`app`, `nginx`), pinned Nginx digest, loopback port `127.0.0.1:8088:8080`, tmpfs cache, internal `lab` network + `edge` network, health checks, log rotation. |
| `requirements.txt` | Pinned Flask, Gunicorn, pytest, requests. |
| `nginx/vulnerable/default.conf.template` | Initial (vulnerable) Nginx configuration with cache and logging. |
| `scripts/deploy.sh`, `stop.sh`, `reset-cache.sh`, `switch-env.sh`, `healthcheck.sh` | Lifecycle scripts. |
| `tests/helpers.py`, `tests/test_app_unit.py` | Shared test helpers and 23 application unit tests. |
| `Makefile` | Shortcuts for all common tasks. |
| `docs/architecture/ARCHITECTURE.md`, `01_system_architecture.puml/.png`, `02_http_request_flow.puml/.png`, `03_normal_caching.puml/.png`, `render_diagrams.sh` | Architecture documentation, PlantUML diagram sources and the render script. |
| `README.md` | Setup and usage documentation for the infrastructure. |

## 3. Implementation explanation

**Application.** The Campus Notice Board is a small Flask application with
three public notices (IDs 1–3) and a featured notice page at
`/notice?id=1`. Every public page shows a "permanent link" built with
`url_for(..., _external=True)`. This is realistic behaviour for a site behind a
reverse proxy and it is the value used in Scenario A. Error pages (404 for an
unknown notice, 400 for a rejected host) are rendered as HTML templates.

**Modes.** `LAB_MODE` selects between `vulnerable` and `secure`:
- vulnerable mode installs `ProxyFix(x_for=1, x_proto=1, x_host=1)` and does
  not send `Cache-Control` on error responses;
- secure mode leaves `ProxyFix` disabled, validates the hostname against
  `ALLOWED_HOSTS` in `before_request`, sends `Cache-Control: no-store` on 4xx
  responses, and keeps `Cache-Control: public, max-age=<TTL>` on public pages.

The same image is used in both modes. The mitigation-specific reasoning is
documented by Sofia in `docs/mitigation/MITIGATION.md`.

**Observer (`/lab`).** The page is rendered by Flask with `Cache-Control:
no-store` and served by Nginx with `X-Cache-Status: BYPASS`. Its JavaScript
sends real `fetch()` requests to `/` and `/notice?id=1`, reads the actual HTTP
status and response headers, parses the returned HTML, and displays:
status, cache status, computed response age (`Date − X-Rendered-At`),
`Cache-Control`, render time, `X-Lab-Mode`, the heading, and the permanent link
found in the HTML. A short interpretation is derived only from these real
values. Nothing is faked in the frontend.

**Caching topology.** Nginx uses `proxy_cache_path` in a 64 MB `tmpfs`
directory. `CACHE_TTL_SECONDS` (default 300) is injected into the Nginx template
by the official image entrypoint and also passed to Flask so that
`Cache-Control: max-age` matches. `/lab`, `/healthz` and `/static/` bypass the
cache; `location /` caches public pages. Access logs use a custom `lab` format
with `cache=`, `host=`, `xfh=` and `rt=` fields.

**Isolation.** Only Nginx is published, on `127.0.0.1:8088`. Flask uses
`expose: 5000` and is attached only to the internal `lab` network. Because
Docker does not publish ports for containers attached solely to an internal
network, Nginx is also attached to a plain `edge` bridge; Flask has no route
outside the VM.

**Scripts.** `deploy.sh <mode>` exports `LAB_MODE`, runs
`docker compose up -d --build --force-recreate --remove-orphans`, waits for both
services to become healthy, prints a compact status table and verifies
`/healthz` with curl. `reset-cache.sh` restarts Nginx (the tmpfs cache is
emptied) and waits for `/healthz`. `stop.sh` removes the containers and
network.

## 4. Reviewing and integrating this contribution (for Diana)

GitHub branch: `feature/01-infrastructure-diana`. The branch is based on the
`main` skeleton commit and contains all files listed above, except that the
secure Nginx configuration, research documents, full test suite, screenshots,
report and demonstration materials are added later by work packages 02–04.

To review and integrate with your own GitHub account:

```bash
git clone git@github.com:m1d0rfeed/web-cache-poisoning-ncs.git
cd web-cache-poisoning-ncs
git fetch origin
git checkout main
git pull
git checkout -b feature/01-infrastructure-diana origin/feature/01-infrastructure-diana   # or work on the existing remote branch
git log --oneline --decorate -5
git diff --stat main...HEAD
```

Verification from the contribution archive (`01_Diana_Kalugina.zip`), if the
branch is not yet available:

```bash
unzip 01_Diana_Kalugina.zip -d diana
cd web-cache-poisoning-ncs
git checkout main
git checkout -b feature/01-infrastructure-diana
cp -a ../diana/files/. .
# or: git apply ../diana/patches/01_diana_infrastructure.patch
git add -A
git commit -m "feat: add Flask notice board and isolated Docker laboratory"
git push -u origin feature/01-infrastructure-diana
```

Integration order: this work package is **first**. Merge it into `main` before
applying `02_Ilvina_Akhmetzianova.zip`, then `03_Sofia_Pariiskaia.zip`, then
`04_Sergey_Lashmanov.zip`. Later packages build on the files created here.

## 5. Testing instructions

```bash
# from the project directory on Kali
./scripts/deploy.sh vulnerable
./scripts/healthcheck.sh
python3 -m pytest tests/test_app_unit.py -v       # 23 passed
curl -sS http://127.0.0.1:8088/healthz
./scripts/reset-cache.sh
curl -sS -D - -o /dev/null http://127.0.0.1:8088/ | grep -i x-cache-status   # MISS
curl -sS -D - -o /dev/null http://127.0.0.1:8088/ | grep -i x-cache-status   # HIT
./scripts/stop.sh
```

Expected: both containers `healthy`, only `127.0.0.1:8088` published, unit
tests pass, first request `MISS` and second `HIT`.

## 6. Suggested commit messages

1. `feat: add Flask Campus Notice Board with lab observer page`
2. `feat: add Docker image and isolated two-container Compose laboratory`
3. `feat: add vulnerable Nginx caching reverse proxy configuration`
4. `feat: add deploy, stop, cache reset and environment switching scripts`
5. `test: add Flask unit tests and shared test helpers`
6. `docs: add architecture documentation and diagrams`
7. `docs: add setup and usage README for the laboratory`

## 7. Short oral defense explanation

> I designed the laboratory infrastructure and the Flask application. The
> application is a small campus notice board that shows a permanent link on each
> page. It runs behind Nginx, which caches public pages in memory. Only Nginx is
> reachable, and only on the local loopback interface, so the lab is isolated.
> The same application and Compose file are used in both the vulnerable and the
> secure environment; a single variable, `LAB_MODE`, changes the mounted Nginx
> configuration and a few application settings. I also built the observer page
> that sends real requests and shows the real cache status and page content, so
> the audience can see what a visitor actually receives without trusting a
> simulated indicator. Deployment, cache reset and switching are one-command
> scripts, and the tmpfs cache makes the reset deterministic.

## 8. Potential professor questions and answers

**Q: Why is the Flask port not published?**
A: Only Nginx needs to be reachable by clients. Keeping Flask internal means
attackers cannot bypass the proxy to reach the application directly in the
vulnerable setup, which mirrors a realistic deployment and keeps the lab
isolated.

**Q: Why did you need two Docker networks?**
A: The `lab` network is internal, so Flask has no route to external networks.
Docker did not publish the port when Nginx was attached only to that internal
network, so Nginx is also attached to a small `edge` bridge for the loopback
port mapping. Flask is still only on the internal network.

**Q: Why is the cache stored in tmpfs?**
A: It lives in memory, suits a small lab, and disappears when the Nginx
container restarts. That gives us a deterministic way to clear the cache with
`docker compose restart nginx`; the next request is always a `MISS`.

**Q: How does the observer page avoid faking results?**
A: It is served with caching disabled (`BYPASS`) and its JavaScript sends real
HTTP requests to the public pages. It reads the actual status code, the
`X-Cache-Status` header, `X-Rendered-At` and the returned HTML. The
interpretation text is computed only from those values; if the real values are
legitimate, it says so; if they are modified or show an error, it reports that.

**Q: Why does the application behave differently in the two modes? Is that not
cheating?**
A: The vulnerable mode uses `ProxyFix` and omits `no-store` on errors because
those are realistic mistakes in applications behind proxies. The secure mode
removes them. Both modes share the same routes, templates and UI. Nginx
mitigations are separate, so we can also show that each layer contributes.

**Q: Why is there no `Age` header shown in the observer?**
A: Open-source Nginx `proxy_cache` does not add an `Age` header. Rather than
pretending it exists, the observer computes the response age from two real
headers: the response `Date` and `X-Rendered-At`. On a `HIT`, `X-Rendered-At`
stays the same while `Date` advances, so the computed age grows.

**Q: How do you know the containers are healthy?**
A: The Compose file defines health checks. Flask answers `/healthz` with JSON
containing the mode and TTL; Nginx checks the same endpoint through itself, so
it tests the whole path. `deploy.sh` waits for both services to become healthy
and fails if `/healthz` is not reachable.

**Q: What would you change for a real deployment?**
A: Add TLS and real hostnames, keep Flask internal, pin images by digest as we
did for Nginx, add CI tests, monitor logs and cache status, and make sure the
outermost proxy overwrites forwarding headers instead of trusting clients.

**Q: Which files should I look at first?**
A: `docker-compose.yml` for the topology and isolation, `nginx/vulnerable/default.conf.template`
for the cache rules, `app/app.py` for the application behaviour and headers, and
`docs/architecture/ARCHITECTURE.md` for the overview and diagrams.
