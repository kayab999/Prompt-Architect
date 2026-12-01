"""
Provider error contract (G7).

Timeouts, provider failures and internal faults must be distinguishable by the
API: 504 / 502 / 500 (with an incident id, never the raw exception text).
"""

from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.errors import ProviderError, ProviderTimeout
from app.main import app

client = TestClient(app)

PAYLOAD = {
    "user_input": "write a summary",
    "profile_key": "technical",
    "model": "qwen2.5:0.5b",
}


def test_g7_provider_timeout_is_504():
    with patch("app.api_router.run_refinement", new_callable=AsyncMock) as mock_ref:
        mock_ref.side_effect = ProviderTimeout("ollama", "timed out after 1s")
        response = client.post("/generate", json=PAYLOAD)
    assert response.status_code == 504
    assert response.json()["detail"] == "Provider timed out"


def test_g7_provider_error_is_502():
    with patch("app.api_router.run_refinement", new_callable=AsyncMock) as mock_ref:
        mock_ref.side_effect = ProviderError("groq", "connection reset")
        response = client.post("/generate", json=PAYLOAD)
    assert response.status_code == 502
    assert response.json()["detail"] == "Provider error"


def test_g7_internal_error_is_500_with_incident_id():
    with patch("app.api_router.run_refinement", new_callable=AsyncMock) as mock_ref:
        mock_ref.side_effect = RuntimeError("secret internal detail")
        response = client.post("/generate", json=PAYLOAD)
    assert response.status_code == 500
    detail = response.json()["detail"]
    assert detail["message"] == "Internal error"
    assert detail["incident_id"]
    # Raw exception text must not leak to the client.
    assert "secret internal detail" not in response.text


def test_g7_optimize_timeout_is_504():
    with patch("app.api_router.run_refinement", new_callable=AsyncMock) as mock_ref:
        mock_ref.side_effect = ProviderTimeout("ollama", "timed out")
        response = client.post(
            "/optimize",
            json={
                "prompt": "draft",
                "intent": "make it clearer",
                "target_model": "gpt-4",
                "refiner_model": "qwen2.5:0.5b",
            },
        )
    assert response.status_code == 504
