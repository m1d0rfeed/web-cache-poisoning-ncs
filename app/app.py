"""Flask backend for the Campus Notice Board laboratory application.

The application supports two laboratory modes, selected with LAB_MODE:

* ``vulnerable`` - reproduces the conditions needed for the two cache attacks.
* ``secure``     - applies the application-side mitigations.

The app is intentionally small. It renders public notice pages that are cached
by Nginx, plus an uncached observer page used during demonstrations.
"""

import os
from datetime import datetime, timezone

from flask import Flask, abort, g, jsonify, render_template, request, url_for
from werkzeug.middleware.proxy_fix import ProxyFix

APP_VERSION = "1.0.0"


def _read_mode() -> str:
    """Return the laboratory mode, falling back to ``vulnerable``."""
    mode = os.environ.get("LAB_MODE", "vulnerable").strip().lower()
    return mode if mode in {"vulnerable", "secure"} else "vulnerable"


def _read_allowed_hosts() -> set[str]:
    raw = os.environ.get("ALLOWED_HOSTS", "127.0.0.1,localhost")
    return {item.strip().lower() for item in raw.split(",") if item.strip()}


MODE = _read_mode()
CACHE_TTL_SECONDS = int(os.environ.get("CACHE_TTL_SECONDS", "300"))
ALLOWED_HOSTS = _read_allowed_hosts()

# Use an explicit root path so the module can also be loaded from tests.
app = Flask(
    __name__,
    root_path=os.path.dirname(os.path.abspath(__file__)),
    template_folder="templates",
    static_folder="static",
)

if MODE == "vulnerable":
    # VULNERABLE (Scenario A): trust the X-Forwarded-* headers sent by Nginx.
    # In the vulnerable Nginx configuration, X-Forwarded-Host is copied from the
    # client request. ProxyFix then uses that value as the request host, so
    # absolute URLs rendered by the application point to a host chosen by the
    # client. The modified HTML is cached by Nginx and served to other visitors.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
else:
    # SECURE: ProxyFix is deliberately not enabled. The application uses the
    # Host header normalized and validated by Nginx, and it performs its own
    # host allowlist check in ``before_request`` as defence in depth.
    pass


# ---------------------------------------------------------------------------
# Notice board content (harmless, synthetic demonstration data)
# ---------------------------------------------------------------------------

FEATURED_ID = 1

NOTICES = {
    1: {
        "id": 1,
        "ref": "N-2026-014",
        "title": "Library extended hours during the exam period",
        "category": "Academics",
        "date": "15 December 2026",
        "summary": (
            "From 21 December to 10 January the main library will stay open "
            "until 02:00 on weekdays and until midnight on weekends."
        ),
        "body": [
            "The main library on the first floor of the Academic Building will "
            "operate with extended opening hours for the winter examination "
            "period. On weekdays the reading rooms will be open from 08:00 to "
            "02:00, and on weekends from 09:00 to 00:00.",
            "Group study rooms can still be booked through the student portal. "
            "Bookings made for the extended hours are limited to three hours per "
            "student per day.",
            "The quiet study zone on the third floor will remain open around the "
            "clock during the final week of examinations. Please bring your "
            "student card, as access after 22:00 is checked at the entrance.",
        ],
    },
    2: {
        "id": 2,
        "ref": "N-2026-013",
        "title": "Scheduled Wi-Fi maintenance in the Main Building",
        "category": "Campus services",
        "date": "12 December 2026",
        "summary": (
            "Wireless network maintenance is planned for 20 December between "
            "07:00 and 09:00. Wired connections will remain available."
        ),
        "body": [
            "The campus IT team will replace two network switches that serve the "
            "Main Building. Wireless access points on floors one to three will "
            "be briefly unavailable during the maintenance window.",
            "Wired connections in laboratories and offices are not affected. If "
            "you notice problems with Wi-Fi after 09:00, please contact the IT "
            "help desk.",
        ],
    },
    3: {
        "id": 3,
        "ref": "N-2026-012",
        "title": "Student survey on campus services",
        "category": "Student life",
        "date": "9 December 2026",
        "summary": (
            "The student council invites everyone to share feedback on campus "
            "services. The survey takes about ten minutes and is open until "
            "26 December."
        ),
        "body": [
            "Your feedback helps the student council prioritise improvements to "
            "study spaces, catering and transport. The survey is anonymous and "
            "the results will be published in January.",
            "A summary of last year's survey and the changes it led to is "
            "available from the student council office.",
        ],
    },
}


# ---------------------------------------------------------------------------
# Request lifecycle hooks
# ---------------------------------------------------------------------------


@app.before_request
def prepare_request():
    """Record the render time and enforce the host allowlist in secure mode."""
    g.rendered_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    if MODE == "secure":
        # Defence in depth: Nginx already rejects unknown Host headers, but the
        # application validates the Host header as well. Only the hostname is
        # compared, so valid requests with the lab port keep working.
        hostname = (request.host or "").split(":")[0].strip().lower()
        if hostname not in ALLOWED_HOSTS:
            abort(400)


@app.context_processor
def inject_template_globals():
    """Values available to every template."""
    return {
        "mode": MODE,
        "rendered_at": g.get("rendered_at", ""),
        "cache_ttl_seconds": CACHE_TTL_SECONDS,
        "app_version": APP_VERSION,
    }


@app.after_request
def apply_response_policy(response):
    """Set logging, security and caching headers for every response."""
    response.headers["X-Rendered-At"] = g.get("rendered_at", "")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self'; script-src 'self'; "
        "img-src 'self' data:; connect-src 'self'; base-uri 'none'; "
        "frame-ancestors 'self'"
    )

    path = request.path
    if path in ("/lab", "/healthz"):
        # The observer page and the health endpoint must never be cached.
        response.headers["Cache-Control"] = "no-store"
    elif path.startswith("/static/"):
        response.headers["Cache-Control"] = "public, max-age=3600"
    elif response.status_code >= 400:
        if MODE == "secure":
            # SECURE: error responses must never be stored by an intermediary.
            response.headers["Cache-Control"] = "no-store"
        # VULNERABLE (Scenario B): no Cache-Control header is sent on error
        # responses. The vulnerable Nginx configuration has a proxy_cache_valid
        # rule for 404 responses, so the error page is cached.
    else:
        # Public pages may be stored for the configured cache lifetime.
        response.headers["Cache-Control"] = f"public, max-age={CACHE_TTL_SECONDS}"

    # The app does not use cookies. Removing Set-Cookie guarantees that pages
    # stay cacheable and that no per-user state is stored in the shared cache.
    response.headers.pop("Set-Cookie", None)
    return response


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/")
def index():
    """Public home page: featured notice, short announcements and delivery info."""
    more_notices = [NOTICES[key] for key in sorted(NOTICES) if key != FEATURED_ID]
    return render_template(
        "index.html",
        featured=NOTICES[FEATURED_ID],
        more_notices=more_notices,
        canonical_url=url_for("index", _external=True),
    )


@app.get("/notice")
def notice():
    """Public notice detail page selected with the ``id`` query parameter."""
    raw_id = request.args.get("id")
    if raw_id is None or not raw_id.isdigit():
        abort(404)
    item = NOTICES.get(int(raw_id))
    if item is None:
        abort(404)
    return render_template(
        "notice.html",
        notice=item,
        canonical_url=url_for("notice", id=item["id"], _external=True),
    )


@app.get("/lab")
def lab():
    """Uncached laboratory observer page (never stored by Nginx)."""
    return render_template(
        "lab.html",
        allowed_hosts=", ".join(sorted(ALLOWED_HOSTS)),
        nginx_config=f"nginx/{MODE}/default.conf.template",
    )


@app.get("/healthz")
def healthz():
    """Health endpoint used by Docker health checks and test scripts."""
    return jsonify(
        status="ok",
        mode=MODE,
        cache_ttl_seconds=CACHE_TTL_SECONDS,
        version=APP_VERSION,
        time=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------


@app.errorhandler(404)
def handle_not_found(_error):
    """Render a clear HTML error page for missing notices and pages."""
    if request.path == "/notice":
        raw_id = request.args.get("id", "")
        title = "Notice not found"
        if raw_id.isdigit():
            message = f"Notice #{raw_id} does not exist on the notice board."
        else:
            message = "No valid notice number was provided."
    else:
        title = "Page not found"
        message = "The page you requested could not be found on this server."
    return (
        render_template(
            "error.html",
            code=404,
            title=title,
            message=message,
            requested_url=request.url,
        ),
        404,
    )


@app.errorhandler(400)
def handle_bad_request(_error):
    """Render an HTML error page for requests rejected by the application."""
    return (
        render_template(
            "error.html",
            code=400,
            title="Bad request",
            message="The request was rejected by the application.",
            requested_url=request.url,
        ),
        400,
    )
