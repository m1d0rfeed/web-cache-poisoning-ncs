"""Security regression tests for the secure laboratory environment.

Work package 03 - Mitigation and Security Engineering (Sofia Pariiskaia).

The file contains two groups of tests:

* Unit tests load ``app/app.py`` in secure mode and check the application-side
  controls (host allowlist, disabled ProxyFix trust, no-store error responses).
* Live tests require the laboratory to be running in secure mode. They check
  that both attack scenarios fail and that legitimate caching is preserved.
  Live tests are skipped automatically when the stack is stopped or when the
  vulnerable environment is active.
"""

import pytest
import requests

from helpers import (
    BASE_URL,
    canonical_from_html,
    get,
    host_of,
    lab_host,
    live_mode,
    load_flask_app,
    reset_cache,
)

POISON_HOST = "campus-notices.example"
LEGIT_NOTICE_TITLE = "Library extended hours during the exam period"
SECOND_NOTICE_TITLE = "Scheduled Wi-Fi maintenance in the Main Building"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def secure_client():
    module = load_flask_app("secure", ttl=300, module_name="test_security_regression_secure")
    return module.app.test_client()


@pytest.fixture(scope="module")
def secure_lab():
    info = live_mode()
    if info is None:
        pytest.skip(f"live laboratory is not reachable at {BASE_URL}; deploy the secure environment first")
    if info.get("mode") != "secure":
        pytest.skip(f"secure regression tests require secure mode (current mode: {info.get('mode')})")
    return info


# ---------------------------------------------------------------------------
# Unit tests: application-side controls in secure mode
# ---------------------------------------------------------------------------


def test_secure_unit_forwarded_host_is_ignored(secure_client):
    response = secure_client.get("/", headers={"X-Forwarded-Host": POISON_HOST})
    assert response.status_code == 200
    assert POISON_HOST not in response.get_data(as_text=True)
    assert 'id="canonical-link">http://localhost/</code>' in response.get_data(as_text=True)


def test_secure_unit_untrusted_host_is_rejected(secure_client):
    response = secure_client.get("/", headers={"Host": POISON_HOST})
    assert response.status_code == 400
    assert "Bad request" in response.get_data(as_text=True)


def test_secure_unit_error_response_is_no_store(secure_client):
    response = secure_client.get("/notice?id=999")
    assert response.status_code == 404
    assert response.headers["Cache-Control"] == "no-store"


def test_secure_unit_public_page_remains_cacheable(secure_client):
    response = secure_client.get("/notice?id=1")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "public, max-age=300"


def test_secure_unit_observer_page_is_no_store(secure_client):
    response = secure_client.get("/lab")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"


# ---------------------------------------------------------------------------
# Live tests: secure environment only
# ---------------------------------------------------------------------------


def test_secure_live_forwarded_host_does_not_poison_cache(secure_lab):
    reset_cache()
    attacker = get("/", headers={"X-Forwarded-Host": POISON_HOST, "User-Agent": "attacker-client"})
    assert attacker.status_code == 200
    assert attacker.headers["X-Cache-Status"] == "MISS"
    assert POISON_HOST not in attacker.text
    assert canonical_from_html(attacker.text) == BASE_URL + "/"
    assert host_of(canonical_from_html(attacker.text)) == lab_host()

    victim = get("/", headers={"User-Agent": "victim-client"})
    assert victim.status_code == 200
    assert victim.headers["X-Cache-Status"] == "HIT"
    assert victim.headers["X-Rendered-At"] == attacker.headers["X-Rendered-At"]
    assert POISON_HOST not in victim.text
    assert canonical_from_html(victim.text) == BASE_URL + "/"
    assert victim.headers["X-Lab-Mode"] == "secure"


def test_secure_live_unknown_host_is_rejected_before_cache(secure_lab):
    reset_cache()
    rejected = False
    try:
        response = requests.get(
            BASE_URL + "/",
            headers={"Host": POISON_HOST, "User-Agent": "attacker-client"},
            timeout=5,
        )
        rejected = response.status_code in (400, 444)
    except requests.RequestException:
        # Nginx answer 444 closes the connection without a response.
        rejected = True
    assert rejected, "Nginx should close or reject requests with an unknown Host header"

    victim = get("/")
    assert victim.status_code == 200
    assert victim.headers["X-Cache-Status"] == "MISS"
    assert canonical_from_html(victim.text) == BASE_URL + "/"
    assert POISON_HOST not in victim.text


def test_secure_live_cache_key_keeps_query_strings_separate(secure_lab):
    reset_cache()
    first = get("/notice?id=1")
    second = get("/notice?id=2")
    assert first.status_code == 200
    assert second.status_code == 200
    assert LEGIT_NOTICE_TITLE in first.text
    assert SECOND_NOTICE_TITLE in second.text

    repeat_first = get("/notice?id=1")
    assert repeat_first.status_code == 200
    assert repeat_first.headers["X-Cache-Status"] == "HIT"
    assert LEGIT_NOTICE_TITLE in repeat_first.text
    assert SECOND_NOTICE_TITLE not in repeat_first.text


def test_secure_live_error_responses_are_never_cached(secure_lab):
    reset_cache()
    first = get("/notice?id=999", headers={"User-Agent": "attacker-client"})
    second = get("/notice?id=999", headers={"User-Agent": "attacker-client"})
    assert first.status_code == 404
    assert second.status_code == 404
    assert first.headers["Cache-Control"] == "no-store"
    assert second.headers["Cache-Control"] == "no-store"
    assert first.headers["X-Cache-Status"] == "MISS"
    assert second.headers["X-Cache-Status"] == "MISS"

    victim = get("/notice?id=1")
    assert victim.status_code == 200
    assert victim.headers["X-Cache-Status"] == "MISS"
    assert LEGIT_NOTICE_TITLE in victim.text


def test_secure_live_legitimate_caching_still_works(secure_lab):
    reset_cache()
    cold = get("/")
    warm = get("/")
    assert cold.status_code == 200
    assert warm.status_code == 200
    assert cold.headers["X-Cache-Status"] == "MISS"
    assert warm.headers["X-Cache-Status"] == "HIT"
    assert warm.headers["X-Rendered-At"] == cold.headers["X-Rendered-At"]
    assert warm.headers["Cache-Control"] == f"public, max-age={secure_lab['cache_ttl_seconds']}"
    assert warm.headers["X-Lab-Mode"] == "secure"

    notice_cold = get("/notice?id=1")
    notice_warm = get("/notice?id=1")
    assert notice_cold.status_code == 200
    assert notice_cold.headers["X-Cache-Status"] == "MISS"
    assert notice_warm.status_code == 200
    assert notice_warm.headers["X-Cache-Status"] == "HIT"
    assert LEGIT_NOTICE_TITLE in notice_warm.text


def test_secure_live_observer_and_health_bypass_cache(secure_lab):
    reset_cache()
    for path in ("/lab", "/healthz", "/static/css/style.css"):
        response = get(path)
        assert response.status_code == 200
        assert response.headers["X-Cache-Status"] == "BYPASS"
        assert response.headers["X-Lab-Mode"] == "secure"
    assert get("/lab").headers["Cache-Control"] == "no-store"
    assert get("/healthz").headers["Cache-Control"] == "no-store"
