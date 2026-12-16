# System Architecture

**Work package 01 — Infrastructure and Application Development (Diana Kalugina)**

This document describes the laboratory architecture, the components, the network
isolation model and the request lifecycle. The diagrams referenced here are in
this directory as PlantUML sources (`*.puml`) and rendered to PNG with
`render_diagrams.sh` (requires a PlantUML jar; set `PLANTUML_JAR` if needed).

![System architecture](01_system_architecture.png)

*Figure 1 — Laboratory architecture (source: `01_system_architecture.png`).*

## 1. Design goals

The laboratory has to satisfy four requirements at the same time:

1. **Real behaviour.** The attacks must work against real components: a real HTTP
   cache (Nginx `proxy_cache`), a real Flask application and real HTTP clients
   (cURL, browser, Burp Suite). Nothing is simulated in the user interface.
2. **Isolation.** Everything runs locally in Docker on the Kali VM. The only
   published port is bound to `127.0.0.1:8088`. No external host is contacted.
3. **Repeatability.** A single command deploys either the vulnerable or the secure
   environment. Cache state can be reset deterministically.
4. **Comparability.** Both environments use the same application image, the same
   Compose file and the same public URLs. Only `LAB_MODE`, the mounted Nginx
   configuration and a few environment values differ.

## 2. Components

| Component | Technology | Role |
|---|---|---|
| Reverse proxy and cache | Nginx 1.30.6 (`nginx:stable-alpine`, pinned by digest) | Terminates HTTP on port 8080 inside the container, applies host/header rules, serves cached responses, adds `X-Cache-Status` and `X-Lab-Mode` headers, writes access logs. |
| Backend application | Python 3.13, Flask 3.1.3, Gunicorn 23.0.0 (2 workers) | Renders the Campus Notice Board, the uncached observer page and the health endpoint. Behaviour depends on `LAB_MODE`. |
| Cache storage | `tmpfs` mounted at `/var/cache/nginx/cache` (64 MB) | Holds cached responses in RAM. Restarting the Nginx container removes every entry and resets the cache manager. |
| Docker networks | `lab` (internal bridge) and `edge` (bridge) | `lab` connects Nginx and Flask and has no external route. `edge` exists only because Docker does not publish ports for containers attached solely to an internal network. |
| Lab tooling | Bash scripts, Makefile, Pytest | Deploy, stop, switch environment, reset cache, run demonstrations and tests. |

The Flask container has **no published ports**. It is reachable only from Nginx
over the internal `lab` network at `http://app:5000`.

## 3. Network and port isolation

| Item | Value | Comment |
|---|---|---|
| Host port | `127.0.0.1:8088` → Nginx `8080/tcp` | Loopback binding only; not reachable from the LAN. |
| Flask port | `5000/tcp` (internal `expose`) | Not published on the host (`docker compose port app 5000` returns no host port). |
| Docker network `lab` | `internal: true` | Flask has no route to external networks. |
| Docker network `edge` | bridge | Used by Nginx for the host port mapping. |
| Lab client bindings | `BASE_URL=http://127.0.0.1:8088` | Used by all scripts and tests. |

`docker-compose.yml` defines the topology:

```text
Kali host (127.0.0.1:8088)
        │  published port (loopback)
        ▼
┌──────────────────────────┐        lab (internal)        ┌───────────────────────┐
│ nginx (edge + lab)       │ ───────────────────────────▶ │ app (lab only)        │
│ proxy_cache + reverse px │ ◀─────────────────────────── │ Gunicorn + Flask :5000│
└──────────────────────────┘                              └───────────────────────┘
```

## 4. Application routes and headers

| Route | Cached? | Purpose |
|---|---|---|
| `GET /` | Yes | Home page: featured notice, compact table of more notices, and a page delivery table with the permanent link and render time. |
| `GET /notice?id=N` | Yes | Notice detail page. Valid IDs: 1, 2, 3. Any other value returns the HTML 404 page. |
| `GET /lab` | No (`BYPASS`) | Laboratory observer. Sends real fetch requests to public pages and shows the real status, cache status, headers and extracted content. |
| `GET /healthz` | No (`BYPASS`) | JSON health/configuration endpoint used by Docker health checks and scripts. |
| `GET /static/...` | No (`BYPASS`) | CSS and JavaScript assets. |

Response headers used as observable evidence:

| Header | Set by | Meaning |
|---|---|---|
| `X-Cache-Status` | Nginx | `MISS`, `HIT` or `BYPASS` (empty values are never exposed; bypass locations set the literal `BYPASS`). |
| `X-Lab-Mode` | Nginx | `vulnerable` or `secure`. |
| `X-Rendered-At` | Flask | UTC time when Flask rendered the response. Stored with the cached copy, so it stays constant while a page is served from cache. |
| `Cache-Control` | Flask | `public, max-age=<CACHE_TTL_SECONDS>` for public pages, `no-store` for `/lab`, `/healthz` and (secure mode) error pages. |
| `Date` | Nginx | Time when the response was sent. The observer computes the response age from `Date − X-Rendered-At`. |
| `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Content-Security-Policy` | Flask | Baseline browser hardening. The CSP allows only same-origin resources. |

Nginx does not send an `Age` header for `proxy_cache` responses. The observer
therefore calculates the age from the real `Date` and `X-Rendered-At` headers
instead of pretending that an `Age` header exists.

## 5. Laboratory modes

The variable `LAB_MODE` selects both the mounted Nginx configuration and the
application behaviour:

| Aspect | `vulnerable` | `secure` |
|---|---|---|
| Nginx config | `nginx/vulnerable/default.conf.template` | `nginx/secure/default.conf.template` |
| Server block | Single permissive default server | Default server returns `444`; application server only for `127.0.0.1` and `localhost` |
| `X-Forwarded-Host` to Flask | Forwarded from the client (`$http_x_forwarded_host`) | Overwritten with the validated host (`$http_host`) |
| Cache key | `$scheme$host$uri` (query string omitted) | `$scheme$host$uri$is_args$args` |
| Cacheable status codes | `200` and `404` | `200` only |
| Flask `ProxyFix` | Enabled with trust for one proxy hop | Not enabled |
| Flask host validation | None (Nginx permissive) | Hostname must be in `ALLOWED_HOSTS` |
| Flask 4xx `Cache-Control` | Not sent | `no-store` |

Both modes keep caching enabled for public `200` pages. The secure environment
is therefore a mitigation, not a shutdown of the cache.

## 6. Request lifecycle

![HTTP request and response flow](02_http_request_flow.png)

*Figure 2 — HTTP request and response flow (source: `02_http_request_flow.png`).*

1. A client connects to `127.0.0.1:8088`.
2. Nginx selects the server block and location. In secure mode unknown `Host`
   values are closed by the default server (`return 444`).
3. For cached locations (`location /`), Nginx computes the cache key, looks up
   the entry and serves a `HIT` if the entry is fresh. Otherwise it forwards the
   request to `http://app:5000` and reports `MISS`.
4. Flask runs `before_request` (render timestamp, host allowlist in secure mode),
   executes the view and applies response headers in `after_request`.
5. Nginx stores the response if its status code is listed in `proxy_cache_valid`.
6. The client receives the response with `X-Cache-Status`, `X-Lab-Mode`,
   `X-Rendered-At` and `Cache-Control`.

## 7. Cache configuration

| Parameter | Value | Reason |
|---|---|---|
| `proxy_cache_path` | `levels=1:2 keys_zone=campus_cache:10m max_size=64m inactive=10m use_temp_path=off` | Small in-memory cache adequate for the lab. |
| Cache directory | `tmpfs` with `uid=101,gid=101,mode=700,size=64m,noexec,nosuid` | Lives in RAM; cleared on container restart. |
| `CACHE_TTL_SECONDS` | 300 by default | Injected into both Nginx (`proxy_cache_valid`) and Flask (`Cache-Control: max-age`). Short values (for example 6) are used by the expiry test. |
| `proxy_cache_methods` | Default (`GET HEAD`) | No other method is cached. |
| `Cache-Control` from Flask | `public, max-age=300` on public pages | Nginx respects the upstream max-age for cacheable responses. Error pages in secure mode are `no-store`. |

## 8. Deterministic cache reset

`scripts/reset-cache.sh` runs `docker compose restart nginx` and waits until
`/healthz` answers. Because the cache directory is a `tmpfs`, the restart removes
every stored response and resets shared-memory zone metadata. The next request
to any public URL is guaranteed to be a `MISS`. This is the controlled cache
invalidation mechanism used by the demonstration and test scripts.

## 9. Logging

Nginx uses a custom `lab` log format written to stdout, so entries are visible
with `docker compose logs nginx`:

```text
$time_iso8601 $remote_addr "$request" $status cache=$upstream_cache_status
bytes=$body_bytes_sent rt=$request_time host="$host" xfh="$http_x_forwarded_host"
xff="$http_x_forwarded_for" ua="$http_user_agent"
```

Gunicorn writes access and error logs to stdout as well. Example:

```text
2026-12-15T21:34:00+00:00 172.20.0.1 "GET / HTTP/1.1" 200 cache=MISS bytes=4326 rt=0.002 host="127.0.0.1" xfh="campus-notices.example" xff="-" ua="attacker-curl"
2026-12-15T21:34:00+00:00 172.20.0.1 "GET / HTTP/1.1" 200 cache=HIT bytes=4326 rt=0.000 host="127.0.0.1" xfh="-" xff="-" ua="independent-visitor"
```

The `cache=` and `xfh=` fields directly connect a cache decision to the header
that caused it.

## 10. Clean start and reproducibility

- Docker images: `python:3.13-slim` for the application build and
  `nginx:stable-alpine@sha256:583b7f2fce1cdb8da5ad5c39ebd3c33b98b87d493190e548bdee1fa8c619c311`
  (Nginx 1.30.6). The application image tag is `web-cache-poisoning-ncs-app:1.0.0`.
- Python dependencies are pinned in `requirements.txt`.
- The Compose project name is fixed to `web-cache-poisoning-ncs`.
- `scripts/stop.sh` removes containers and the project network; `make clean` also
  removes volumes.
