"""Auth 端点测试：/api/auth/login + /api/auth/me。"""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_login_success() -> None:
    resp = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "changeme"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["username"] == "admin"


def test_login_wrong_password() -> None:
    resp = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "wrong"},
    )
    assert resp.status_code == 401


def test_me_with_valid_token() -> None:
    token = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "changeme"},
    ).json()["access_token"]

    resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["username"] == "admin"


def test_me_without_token() -> None:
    resp = client.get("/api/auth/me")
    assert resp.status_code in (401, 403)  # HTTPBearer: 403 newer / 401 older FastAPI


def test_me_with_invalid_token() -> None:
    resp = client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.token.here"})
    assert resp.status_code == 401
