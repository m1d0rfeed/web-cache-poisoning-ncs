"""Shared helpers for the automated tests.

The helpers cover two kinds of tests:

* In-process Flask tests: ``load_flask_app`` imports ``app/app.py`` as a fresh
  module with a chosen laboratory mode, so both modes can be tested without
  starting Docker.
* Live laboratory tests: ``get``, ``live_mode`` and ``reset_cache`` talk to the
  running stack through Nginx at ``BASE_URL`` (default http://127.0.0.1:8088).
"""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

import requests

ROOT = Path(__file__).resolve().parents[1]
APP_FILE = ROOT / "app" / "app.py"
BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8088").rstrip("/")
USER_AGENT = "ncs-lab-tests/1.0"


# ---------------------------------------------------------------------------
# In-process Flask helpers
# ---------------------------------------------------------------------------


def load_flask_app(mode, ttl=300, allowed_hosts="127.0.0.1,localhost", module_name=None):
    """Import ``app/app.py`` as a fresh module configured for ``mode``."""
    saved = {key: os.environ.get(key) for key in ("LAB_MODE", "CACHE_TTL_SECONDS", "ALLOWED_HOSTS")}
    os.environ["LAB_MODE"] = mode
    os.environ["CACHE_TTL_SECONDS"] = str(ttl)
    os.environ["ALLOWED_HOSTS"] = allowed_hosts
    try:
        name = module_name or f"lab_app_{mode}_{ttl}_{id(mode)}"
        spec = importlib.util.spec_from_file_location(name, APP_FILE)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


# ---------------------------------------------------------------------------
# Live laboratory helpers
# ---------------------------------------------------------------------------


def get(path, headers=None, timeout=10):
    """Send a GET request through Nginx as a regular client."""
    request_headers = {"User-Agent": USER_AGENT}
    if headers:
        request_headers.update(headers)
    return requests.get(BASE_URL + path, headers=request_headers, timeout=timeout, allow_redirects=False)


def live_mode(timeout=3):
    """Return the parsed ``/healthz`` JSON of the running lab, or None."""
    try:
        response = requests.get(BASE_URL + "/healthz", timeout=timeout)
    except requests.RequestException:
        return None
    if response.status_code != 200:
        return None
    try:
        return response.json()
    except ValueError:
        return None


def reset_cache():
    """Restart Nginx through the project script, clearing the tmpfs cache."""
    env = dict(os.environ)
    env["BASE_URL"] = BASE_URL
    result = subprocess.run(
        [str(ROOT / "scripts" / "reset-cache.sh")],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=90,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "reset-cache.sh failed with exit code "
            f"{result.returncode}:\n{result.stdout}\n{result.stderr}"
        )
    return result


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------


def canonical_from_html(html):
    """Extract the text of the ``#canonical-link`` element, or None."""
    marker = 'id="canonical-link">'
    if marker not in html:
        return None
    return html.split(marker, 1)[1].split("<", 1)[0].strip()


def host_of(url):
    """Return ``host:port`` of an absolute URL."""
    return urlsplit(url).netloc


def lab_host():
    """Return ``host:port`` of the laboratory base URL."""
    return urlsplit(BASE_URL).netloc
