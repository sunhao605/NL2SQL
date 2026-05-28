from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_200() -> None:
    response = client.get("/health")
    assert response.status_code == 200


def test_health_payload() -> None:
    data = client.get("/health").json()
    assert data["status"] == "ok"
    assert data["service"] == "smart-query-backend"
    assert "phase" in data
    assert data.get("llm_configured") is not None
