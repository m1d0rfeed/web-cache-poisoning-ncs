"""Live integration tests against the Docker laboratory.

Work package 04 - Testing, Automation, and Integration (Sergey Lashmanov).

Deploy an environment first:

    ./scripts/deploy.sh vulnerable    # vulnerability tests run
    ./scripts/deploy.sh secure        # prevention tests run

Mode-specific tests are skipped automatically in the other environment. The
tests use real HTTP requests through Nginx and real Docker state. They never
simulate results in the application.
"""

import subprocess
import time

import pytest
import requests

from helpers import (
    BASE_URL,
    ROOT,
    canonical_from_html,
    get,
    host_of,
    lab_host,
    reset_cache,
)

POISON_HOST = "campus-notices.example"
LEGIT_NOTICE_TITLE = "Library extended hours during the exam period"
SECOND_NOTICE_TITLE = "Scheduled Wi-Fi maintenance in the Main Building"


# ---------------------------------------------------------------------------
# Docker helper
# ---------------------------------------------------------------------------


def _compose_services():
    """Return {service: (state, health)} from ``docker compose ps``."""
    result = subprocess.run(
        ["docker", "compose", "ps", "--format", "{{.Service}}|{{.State}}|{{.Health}}"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=30,
    )
    if result.returncode != 0:
        return {}
    services = {}
    for line in result.stdout.strip().splitlines():
        parts = line.split("|")
        if len(parts) == 3:
            services[parts[0]] = (parts[1], parts[2])
    return services


# ---------------------------------------------------------------------------
# Infrastructure and availability
# ---------------------------------------------------------------------------


def test_containers_are_running_and_healthy():
    """Both Docker Compose services must be running and report healthy."""
    try:
        services = _compose_services()
    except FileNotFoundError:
        pytest.skip("docker CLI is not available on this machine")
    if not services:
        pytest.skip("Docker Compose stack is not running")

    # A cache reset restarts Nginx, so give the health check a few seconds.
    deadline = time.time() + 15
    while time.time() < deadline:
        services = _compose_services()
        if all(
            name in services and services[name] == ("running", "healthy")
            for name in ("app", "nginx")
        ):
            break
        time.sleep(1)

    for name in ("app", "nginx"):
        assert name in services, f"service '{name}' is missing from docker compose ps"
        state, health = services[name]
        assert state == "running", f"service '{name}' state is {state!r}"
        assert health == "healthy", f"service '{name}' health is {health!r}"


def test_nginx_is_published_on_loopback_only():
    """Nginx must be bound to 127.0.0.1 and Flask must not be published."""
    try:
        nginx_port = subprocess.run(
            ["docker", "compose", "port", "nginx", "8080"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=30,
        )
        app_port = subprocess.run(
            ["docker", "compose", "port", "app", "5000"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=30,
        )
    except FileNotFoundError:
        pytest.skip("docker CLI is not available on this machine")

    assert nginx_port.returncode == 0, "nginx port mapping is missing"
    assert nginx_port.stdout.strip() == "127.0.0.1:8088"
    # Compose may report an unpublished port as ":0" instead of an empty value.
    assert app_port.returncode != 0 or app_port.stdout.strip() in ("", ":0"), (
        "Flask must not be published on the host"
    )


def test_health_endpoint_reports_lab_configuration(lab_info):
    response = get("/healthz")
    payload = response.json()
    assert response.status_code == 200
    assert payload["status"] == "ok"
    assert payload["mode"] == lab_info["mode"]
    assert payload["cache_ttl_seconds"] == lab_info["cache_ttl_seconds"]
    assert response.headers["X-Cache-Status"] == "BYPASS"
    assert response.headers["X-Lab-Mode"] == lab_info["mode"]
    assert response.headers["Cache-Control"] == "no-store"


def test_public_pages_are_available(clean_cache):
    home = get("/")
    assert home.status_code == 200
    assert "Campus Notice Board" in home.text
    assert canonical_from_html(home.text) == BASE_URL + "/"
    assert home.headers["X-Rendered-At"].endswith("UTC")

    notice = get("/notice?id=1")
    assert notice.status_code == 200
    assert LEGIT_NOTICE_TITLE in notice.text
    assert canonical_from_html(notice.text) == BASE_URL + "/notice?id=1"


def test_observer_page_is_available_and_uncached(lab_info):
    observer = get("/lab")
    assert observer.status_code == 200
    assert "Cache observer" in observer.text
    assert observer.headers["X-Cache-Status"] == "BYPASS"
    assert observer.headers["Cache-Control"] == "no-store"
    assert observer.headers["X-Lab-Mode"] == lab_info["mode"]

    static = get("/static/css/style.css")
    assert static.status_code == 200
    assert static.headers["X-Cache-Status"] == "BYPASS"


def test_security_headers_on_public_page(clean_cache):
    response = get("/")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]
    assert "Set-Cookie" not in response.headers


# ---------------------------------------------------------------------------
# Normal HTTP caching (both environments)
# ---------------------------------------------------------------------------


def test_home_page_normal_cache_lifecycle(clean_cache):
    """First request is a MISS rendered by Flask, second is a HIT from Nginx."""
    cold = get("/")
    assert cold.status_code == 200
    assert cold.headers["X-Cache-Status"] == "MISS"
    rendered_at = cold.headers["X-Rendered-At"]
    assert canonical_from_html(cold.text) == BASE_URL + "/"

    time.sleep(1.2)
    warm = get("/")
    assert warm.status_code == 200
    assert warm.headers["X-Cache-Status"] == "HIT"
    assert warm.headers["X-Rendered-At"] == rendered_at
    assert canonical_from_html(warm.text) == BASE_URL + "/"
    assert warm.headers["X-Lab-Mode"] == clean_cache["mode"]
    assert warm.headers["Cache-Control"] == f"public, max-age={clean_cache['cache_ttl_seconds']}"
    assert "Age" not in warm.headers  # open-source Nginx does not send Age; UI computes it


def test_notice_page_normal_cache_lifecycle(clean_cache):
    cold = get("/notice?id=1")
    assert cold.status_code == 200
    assert cold.headers["X-Cache-Status"] == "MISS"
    assert LEGIT_NOTICE_TITLE in cold.text
    rendered_at = cold.headers["X-Rendered-At"]

    warm = get("/notice?id=1")
    assert warm.status_code == 200
    assert warm.headers["X-Cache-Status"] == "HIT"
    assert warm.headers["X-Rendered-At"] == rendered_at
    assert LEGIT_NOTICE_TITLE in warm.text
    assert canonical_from_html(warm.text) == BASE_URL + "/notice?id=1"


def test_cache_reset_makes_the_cache_cold_again(clean_cache):
    assert get("/").headers["X-Cache-Status"] == "MISS"
    assert get("/").headers["X-Cache-Status"] == "HIT"

    reset_cache()

    after_reset = get("/")
    assert after_reset.status_code == 200
    assert after_reset.headers["X-Cache-Status"] == "MISS"


# ---------------------------------------------------------------------------
# Scenario A: Web Cache Poisoning (vulnerable environment only)
# ---------------------------------------------------------------------------


def test_vulnerable_web_cache_poisoning(vulnerable_lab, clean_cache):
    """One request with X-Forwarded-Host poisons the cached home page."""
    normal = get("/")
    assert normal.status_code == 200
    assert normal.headers["X-Cache-Status"] == "MISS"
    assert canonical_from_html(normal.text) == BASE_URL + "/"

    reset_cache()

    attacker = get(
        "/",
        headers={"X-Forwarded-Host": POISON_HOST, "User-Agent": "attacker-curl"},
    )
    assert attacker.status_code == 200
    assert attacker.headers["X-Cache-Status"] == "MISS"
    assert attacker.headers["X-Lab-Mode"] == "vulnerable"
    poisoned_url = canonical_from_html(attacker.text)
    assert host_of(poisoned_url) == POISON_HOST

    # An independent client sends a completely normal request.
    victim = get("/", headers={"User-Agent": "independent-visitor"})
    assert victim.status_code == 200
    assert victim.headers["X-Cache-Status"] == "HIT"
    assert victim.headers["X-Rendered-At"] == attacker.headers["X-Rendered-At"]
    assert canonical_from_html(victim.text) == poisoned_url
    assert POISON_HOST in victim.text

    # The modified response stays cached for further visitors.
    another = get("/", headers={"User-Agent": "another-visitor"})
    assert another.status_code == 200
    assert another.headers["X-Cache-Status"] == "HIT"
    assert canonical_from_html(another.text) == poisoned_url

    # A controlled cache reset removes the poisoned entry.
    reset_cache()
    clean = get("/")
    assert clean.status_code == 200
    assert clean.headers["X-Cache-Status"] == "MISS"
    assert canonical_from_html(clean.text) == BASE_URL + "/"
    assert POISON_HOST not in clean.text


# ---------------------------------------------------------------------------
# Scenario B: Cache-Poisoned Denial of Service (vulnerable environment only)
# ---------------------------------------------------------------------------


def test_vulnerable_cache_poisoned_dos(vulnerable_lab, clean_cache):
    """One invalid notice request stores a 404 under the valid notice's key."""
    baseline = get("/notice?id=1")
    assert baseline.status_code == 200
    assert baseline.headers["X-Cache-Status"] == "MISS"
    assert LEGIT_NOTICE_TITLE in baseline.text
    assert get("/notice?id=1").headers["X-Cache-Status"] == "HIT"

    reset_cache()

    # A single low-volume request for a non-existent notice.
    attacker = get(
        "/notice?id=999",
        headers={"User-Agent": "attacker-curl"},
    )
    assert attacker.status_code == 404
    assert attacker.headers["X-Cache-Status"] == "MISS"
    assert "Notice #999 does not exist on the notice board." in attacker.text
    assert "no-store" not in attacker.headers.get("Cache-Control", "")

    # Legitimate visitors now receive the cached error instead of the notice.
    victim = get("/notice?id=1", headers={"User-Agent": "independent-visitor"})
    assert victim.status_code == 404
    assert victim.headers["X-Cache-Status"] == "HIT"
    assert victim.headers["X-Rendered-At"] == attacker.headers["X-Rendered-At"]
    assert "Notice #999 does not exist on the notice board." in victim.text
    assert LEGIT_NOTICE_TITLE not in victim.text

    # The error persists for later requests.
    time.sleep(1.2)
    later = get("/notice?id=1", headers={"User-Agent": "visitor-one-second-later"})
    assert later.status_code == 404
    assert later.headers["X-Cache-Status"] == "HIT"
    assert "Notice #999 does not exist on the notice board." in later.text

    # A controlled cache reset restores the legitimate page.
    reset_cache()
    recovered = get("/notice?id=1")
    assert recovered.status_code == 200
    assert recovered.headers["X-Cache-Status"] == "MISS"
    assert LEGIT_NOTICE_TITLE in recovered.text


def test_vulnerable_cached_error_expires_after_ttl(vulnerable_lab, clean_cache):
    """Without a manual reset, the poisoned error disappears after the TTL."""
    ttl = int(vulnerable_lab["cache_ttl_seconds"])
    if ttl > 15:
        pytest.skip(
            f"cache TTL is {ttl}s; run ./scripts/run-expiry-test.sh to verify expiration with a short TTL"
        )

    attacker = get("/notice?id=999")
    assert attacker.status_code == 404
    assert attacker.headers["X-Cache-Status"] == "MISS"
    victim = get("/notice?id=1")
    assert victim.status_code == 404
    assert victim.headers["X-Cache-Status"] == "HIT"

    time.sleep(ttl + 2)

    recovered = get("/notice?id=1")
    assert recovered.status_code == 200
    assert LEGIT_NOTICE_TITLE in recovered.text


# ---------------------------------------------------------------------------
# Security retesting (secure environment only)
# ---------------------------------------------------------------------------


def test_secure_web_cache_poisoning_is_prevented(secure_lab, clean_cache):
    attacker = get(
        "/",
        headers={"X-Forwarded-Host": POISON_HOST, "User-Agent": "attacker-curl"},
    )
    assert attacker.status_code == 200
    assert attacker.headers["X-Cache-Status"] == "MISS"
    assert attacker.headers["X-Lab-Mode"] == "secure"
    assert POISON_HOST not in attacker.text
    assert canonical_from_html(attacker.text) == BASE_URL + "/"

    victim = get("/", headers={"User-Agent": "independent-visitor"})
    assert victim.status_code == 200
    assert victim.headers["X-Cache-Status"] == "HIT"
    assert victim.headers["X-Rendered-At"] == attacker.headers["X-Rendered-At"]
    assert canonical_from_html(victim.text) == BASE_URL + "/"
    assert host_of(canonical_from_html(victim.text)) == lab_host()
    assert POISON_HOST not in victim.text


def test_secure_unknown_host_is_rejected(secure_lab, clean_cache):
    rejected = False
    try:
        response = requests.get(
            BASE_URL + "/",
            headers={"Host": POISON_HOST, "User-Agent": "attacker-curl"},
            timeout=5,
        )
        rejected = response.status_code in (400, 444)
    except requests.RequestException:
        rejected = True
    assert rejected, "Nginx should reject requests with an unknown Host header"

    victim = get("/")
    assert victim.status_code == 200
    assert victim.headers["X-Cache-Status"] == "MISS"
    assert canonical_from_html(victim.text) == BASE_URL + "/"
    assert POISON_HOST not in victim.text


def test_secure_cache_poisoned_dos_is_prevented(secure_lab, clean_cache):
    attacker = get("/notice?id=999", headers={"User-Agent": "attacker-curl"})
    again = get("/notice?id=999", headers={"User-Agent": "attacker-curl"})
    assert attacker.status_code == 404
    assert again.status_code == 404
    assert attacker.headers["X-Cache-Status"] == "MISS"
    assert again.headers["X-Cache-Status"] == "MISS"
    assert attacker.headers["Cache-Control"] == "no-store"
    assert again.headers["Cache-Control"] == "no-store"

    victim = get("/notice?id=1", headers={"User-Agent": "independent-visitor"})
    assert victim.status_code == 200
    assert victim.headers["X-Cache-Status"] == "MISS"
    assert LEGIT_NOTICE_TITLE in victim.text

    warm = get("/notice?id=1")
    assert warm.status_code == 200
    assert warm.headers["X-Cache-Status"] == "HIT"
    assert LEGIT_NOTICE_TITLE in warm.text


def test_secure_legitimate_caching_is_preserved(secure_lab, clean_cache):
    home_cold = get("/")
    home_warm = get("/")
    assert home_cold.status_code == 200 and home_warm.status_code == 200
    assert home_cold.headers["X-Cache-Status"] == "MISS"
    assert home_warm.headers["X-Cache-Status"] == "HIT"
    assert home_warm.headers["X-Rendered-At"] == home_cold.headers["X-Rendered-At"]
    assert home_warm.headers["Cache-Control"] == f"public, max-age={secure_lab['cache_ttl_seconds']}"

    notice_one = get("/notice?id=1")
    notice_one_again = get("/notice?id=1")
    notice_two = get("/notice?id=2")
    assert notice_one.status_code == 200
    assert notice_one.headers["X-Cache-Status"] == "MISS"
    assert notice_one_again.status_code == 200
    assert notice_one_again.headers["X-Cache-Status"] == "HIT"
    assert LEGIT_NOTICE_TITLE in notice_one_again.text
    assert notice_two.status_code == 200
    assert notice_two.headers["X-Cache-Status"] == "MISS"
    assert SECOND_NOTICE_TITLE in notice_two.text
    assert SECOND_NOTICE_TITLE not in notice_one_again.text
