"""Shared pytest fixtures for the live laboratory tests."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import BASE_URL, live_mode, reset_cache  # noqa: E402


@pytest.fixture(scope="session")
def base_url():
    """Base URL of the laboratory as seen from the host."""
    return BASE_URL


@pytest.fixture(scope="session")
def lab_info():
    """Configuration reported by the running lab; skips live tests if stopped."""
    info = live_mode()
    if info is None:
        pytest.skip(f"live laboratory is not reachable at {BASE_URL}; run ./scripts/deploy.sh first")
    return info


@pytest.fixture()
def clean_cache(lab_info):
    """Reset the Nginx cache before a test that depends on a cold cache."""
    reset_cache()
    return lab_info


@pytest.fixture()
def vulnerable_lab(lab_info):
    """Run only against the vulnerable environment."""
    if lab_info.get("mode") != "vulnerable":
        pytest.skip("test requires the vulnerable environment (current: %s)" % lab_info.get("mode"))
    return lab_info


@pytest.fixture()
def secure_lab(lab_info):
    """Run only against the secure environment."""
    if lab_info.get("mode") != "secure":
        pytest.skip("test requires the secure environment (current: %s)" % lab_info.get("mode"))
    return lab_info
