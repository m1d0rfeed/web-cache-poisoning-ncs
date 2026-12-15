"""Application-level tests for the Flask backend (no Docker required).

These tests load ``app/app.py`` directly with Flask's test client. They verify
the public pages, error handling, caching headers and the application-side
behaviour that differs between the vulnerable and secure modes.
"""

import pytest

from helpers import load_flask_app

POISON_HOST = "campus-notices.example"


@pytest.fixture(scope="module")
def vulnerable_module():
    return load_flask_app("vulnerable", ttl=300, module_name="test_app_vulnerable")


@pytest.fixture(scope="module")
def secure_module():
    return load_flask_app("secure", ttl=300, module_name="test_app_secure")


@pytest.fixture()
def vulnerable_client(vulnerable_module):
    return vulnerable_module.app.test_client()


@pytest.fixture()
def secure_client(secure_module):
    return secure_module.app.test_client()


# ---------------------------------------------------------------------------
# Public pages
# ---------------------------------------------------------------------------


def test_home_page_renders_with_permanent_link(vulnerable_client):
    response = vulnerable_client.get("/")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Campus Notice Board" in html
    assert "Library extended hours during the exam period" in html
    assert 'id="canonical-link">http://localhost/</code>' in html


def test_notice_page_renders_selected_notice(vulnerable_client):
    response = vulnerable_client.get("/notice?id=1")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Library extended hours during the exam period" in html
    assert 'id="canonical-link">http://localhost/notice?id=1</code>' in html


def test_second_notice_has_its_own_content(vulnerable_client):
    response = vulnerable_client.get("/notice?id=2")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Scheduled Wi-Fi maintenance in the Main Building" in html


def test_unknown_notice_returns_404_page(vulnerable_client):
    response = vulnerable_client.get("/notice?id=999")
    html = response.get_data(as_text=True)
    assert response.status_code == 404
    assert "Notice not found" in html
    assert "Notice #999 does not exist on the notice board." in html
    assert 'id="request-url">http://localhost/notice?id=999</code>' in html


@pytest.mark.parametrize("query", ["?id=abc", "?id=", "?id=-1", ""])
def test_invalid_notice_id_returns_404(vulnerable_client, query):
    response = vulnerable_client.get("/notice" + query)
    assert response.status_code == 404
    assert "Notice not found" in response.get_data(as_text=True)


def test_unknown_path_returns_404_page(vulnerable_client):
    response = vulnerable_client.get("/does-not-exist")
    assert response.status_code == 404
    assert "Page not found" in response.get_data(as_text=True)


def test_observer_page_is_never_cacheable(vulnerable_client):
    response = vulnerable_client.get("/lab")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert "Cache observer" in response.get_data(as_text=True)


def test_health_endpoint_reports_configuration(vulnerable_client):
    response = vulnerable_client.get("/healthz")
    payload = response.get_json()
    assert response.status_code == 200
    assert payload["status"] == "ok"
    assert payload["mode"] == "vulnerable"
    assert payload["cache_ttl_seconds"] == 300
    assert response.headers["Cache-Control"] == "no-store"


def test_static_assets_are_served(vulnerable_client):
    css = vulnerable_client.get("/static/css/style.css")
    js = vulnerable_client.get("/static/js/lab.js")
    assert css.status_code == 200
    assert css.content_type.startswith("text/css")
    assert js.status_code == 200
    assert "javascript" in js.content_type


# ---------------------------------------------------------------------------
# Caching headers and security headers
# ---------------------------------------------------------------------------


def test_public_pages_have_cache_headers(vulnerable_client):
    response = vulnerable_client.get("/")
    assert response.headers["Cache-Control"] == "public, max-age=300"
    assert response.headers["X-Rendered-At"].endswith("UTC")
    assert "Set-Cookie" not in response.headers


def test_custom_cache_ttl_is_reflected_in_headers():
    module = load_flask_app("vulnerable", ttl=42, module_name="test_app_ttl_42")
    client = module.app.test_client()
    assert client.get("/").headers["Cache-Control"] == "public, max-age=42"
    assert client.get("/healthz").get_json()["cache_ttl_seconds"] == 42


def test_security_headers_are_present(vulnerable_client):
    response = vulnerable_client.get("/")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert response.headers["Referrer-Policy"] == "same-origin"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]


# ---------------------------------------------------------------------------
# Application behaviour behind the two root causes
# ---------------------------------------------------------------------------


def test_vulnerable_mode_builds_links_from_forwarded_host(vulnerable_client):
    """Root cause of Scenario A at application level: ProxyFix trusts the header."""
    response = vulnerable_client.get("/", headers={"X-Forwarded-Host": POISON_HOST})
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert f'id="canonical-link">http://{POISON_HOST}/</code>' in html


def test_vulnerable_mode_error_response_has_no_no_store_header(vulnerable_client):
    """Root cause of Scenario B at application level: the 404 stays cacheable."""
    response = vulnerable_client.get("/notice?id=999")
    assert response.status_code == 404
    assert "no-store" not in response.headers.get("Cache-Control", "")


def test_secure_mode_ignores_forwarded_host(secure_client):
    response = secure_client.get("/", headers={"X-Forwarded-Host": POISON_HOST})
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert POISON_HOST not in html
    assert 'id="canonical-link">http://localhost/</code>' in html


def test_secure_mode_rejects_unknown_host(secure_client):
    response = secure_client.get("/", headers={"Host": POISON_HOST})
    assert response.status_code == 400
    assert "Bad request" in response.get_data(as_text=True)


def test_secure_mode_allows_configured_host(secure_client):
    for host in ("localhost", "127.0.0.1"):
        response = secure_client.get("/", headers={"Host": host})
        assert response.status_code == 200


def test_secure_mode_error_responses_are_not_cacheable(secure_client):
    notice = secure_client.get("/notice?id=999")
    missing = secure_client.get("/does-not-exist")
    assert notice.status_code == 404
    assert missing.status_code == 404
    assert notice.headers["Cache-Control"] == "no-store"
    assert missing.headers["Cache-Control"] == "no-store"


def test_secure_mode_keeps_public_pages_cacheable(secure_client):
    response = secure_client.get("/notice?id=1")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "public, max-age=300"
    assert "Library extended hours" in response.get_data(as_text=True)


def test_secure_mode_health_reports_secure(secure_client):
    payload = secure_client.get("/healthz").get_json()
    assert payload["mode"] == "secure"
    assert payload["status"] == "ok"
