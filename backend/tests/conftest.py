"""Shared test configuration.

Functional tests exercise business logic, not the capability-token boundary.
Production authentication enforcement has dedicated tests in test_auth.py,
which explicitly re-enable AUTH_REQUIRED.
"""

import pytest

from app.config import settings


@pytest.fixture(autouse=True)
def _dev_auth_default(monkeypatch):
    monkeypatch.setattr(settings, "AUTH_REQUIRED", False)
    yield
