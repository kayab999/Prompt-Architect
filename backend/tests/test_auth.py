"""
Capability-token boundary (G9).

Private endpoints must fail closed in production: missing or wrong token is
403. /health and /status stay public for sidecar discovery. PA_DEV=1 is the
explicit development exception (covered by conftest for the rest of the suite).
"""

from fastapi.testclient import TestClient
import logging

import pytest

from app.config import _resolve_auth_required, settings
from app.main import CapabilityTokenMiddleware, app

client = TestClient(app)
TOKEN = "test-capability-token-abc123"


def _enable_auth(monkeypatch):
    monkeypatch.setattr(settings, "AUTH_REQUIRED", True)
    monkeypatch.setattr(settings, "CAPABILITY_TOKEN", TOKEN)


def test_private_endpoint_requires_token(monkeypatch):
    _enable_auth(monkeypatch)
    response = client.get("/settings/groq")
    assert response.status_code == 403
    assert "capability" in response.json()["detail"].lower()


def test_private_endpoint_rejects_wrong_token(monkeypatch):
    _enable_auth(monkeypatch)
    response = client.get("/settings/groq", headers={"x-pa-token": "wrong-token"})
    assert response.status_code == 403


def test_private_endpoint_accepts_correct_token(monkeypatch):
    _enable_auth(monkeypatch)
    response = client.get("/settings/groq", headers={"x-pa-token": TOKEN})
    assert response.status_code == 200
    assert "groq_configured" in response.json()


def test_generate_requires_token(monkeypatch):
    _enable_auth(monkeypatch)
    response = client.post(
        "/generate",
        json={
            "user_input": "write a summary",
            "profile_key": "technical",
            "model": "qwen2.5:0.5b",
        },
    )
    assert response.status_code == 403


def test_public_health_and_status_without_token(monkeypatch):
    _enable_auth(monkeypatch)
    assert client.get("/health").status_code == 200
    assert client.get("/status").status_code == 200


def test_dev_mode_disables_enforcement(monkeypatch):
    monkeypatch.setattr(settings, "AUTH_REQUIRED", False)
    assert client.get("/settings/groq").status_code == 200


def test_generate_with_token_under_production_auth(monkeypatch):
    """The authenticated happy path must keep working end to end."""
    from unittest.mock import AsyncMock, patch

    _enable_auth(monkeypatch)
    trace = {
        "response": "<Task>ok</Task>",
        "success": True,
        "iterations": 1,
        "token_usage": {},
        "audit_tags": [],
        "completion": {
            "completed": True,
            "reason": "stop",
            "provider_reason": "stop",
            "signal_present": True,
        },
        "full_trace": {"success_gate": {"passed": True}},
    }
    with patch("app.api_router.run_refinement", new_callable=AsyncMock) as mock_ref:
        mock_ref.return_value = trace
        response = client.post(
            "/generate",
            json={
                "user_input": "write a summary",
                "profile_key": "technical",
                "model": "qwen2.5:0.5b",
            },
            headers={"x-pa-token": TOKEN},
        )
    assert response.status_code == 200
    assert response.json()["success"] is True


def test_shutdown_requires_capability_token(monkeypatch):
    """The shutdown key alone is not enough: the token boundary applies too."""
    _enable_auth(monkeypatch)
    response = client.post("/shutdown", headers={"X-Shutdown-Key": settings.SYSTEM_KEY})
    assert response.status_code == 403
    assert "capability" in response.json()["detail"].lower()


def test_cors_preflight_is_not_blocked_by_token(monkeypatch):
    """OPTIONS preflight must reach CORS, not be rejected with 403."""
    _enable_auth(monkeypatch)
    response = client.options(
        "/generate",
        headers={
            "Origin": "tauri://localhost",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "x-pa-token",
        },
    )
    assert response.status_code in (200, 204)
    assert response.status_code != 403


def test_public_paths_are_an_explicit_allowlist():
    """Only discovery endpoints are public; everything else is default-deny."""
    assert CapabilityTokenMiddleware.PUBLIC_PATHS == {"/health", "/status"}


def test_unknown_path_is_denied_by_default(monkeypatch):
    _enable_auth(monkeypatch)
    response = client.get("/not-a-real-endpoint")
    assert response.status_code == 403


def test_capability_token_never_appears_in_logs(monkeypatch, caplog):
    _enable_auth(monkeypatch)
    with caplog.at_level(logging.DEBUG):
        response = client.get("/settings/groq", headers={"x-pa-token": TOKEN})
    assert response.status_code == 200
    assert TOKEN not in caplog.text


@pytest.mark.parametrize(
    "env,expected",
    [
        ({}, True),
        ({"PA_DEV": "0"}, True),
        ({"PA_DEV": "1"}, False),
        ({"PA_PACKAGED": "1"}, True),
        # Packaged builds must ignore the dev escape hatch.
        ({"PA_PACKAGED": "1", "PA_DEV": "1"}, True),
    ],
)
def test_auth_resolution_fails_closed(env, expected):
    assert _resolve_auth_required(env) is expected
