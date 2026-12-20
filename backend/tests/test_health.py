"""Unit tests for the Phase 1 FastAPI /health endpoint."""

from fastapi.testclient import TestClient

from backend.app.config import get_settings
from backend.app.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    """GET /health returns HTTP 200 with expected metadata and no leaked secrets."""
    response = client.get("/health")
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "lorelock-backend"
    assert data["phase"] == "phase-1-foundation"
    assert isinstance(data["version"], str)
    assert isinstance(data["environment"], str)
    assert isinstance(data["gemini_model_configured"], str)
    assert isinstance(data["gemini_api_key_set"], bool)

    # Ensure raw API key (if present in the environment) is never exposed in the payload.
    raw_key = get_settings().gemini_api_key.strip()
    if raw_key:
        assert raw_key not in response.text
    assert "gemini_api_key" not in data
