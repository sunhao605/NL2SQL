"""会话 CRUD 测试：/api/conversations。"""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _get_token() -> str:
    return client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "changeme"},
    ).json()["access_token"]


@pytest.fixture()
def auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {_get_token()}"}


def test_list_conversations_empty(auth_headers: dict[str, str]) -> None:
    resp = client.get("/api/conversations", headers=auth_headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_create_and_get_conversation(auth_headers: dict[str, str]) -> None:
    # 创建
    resp = client.post(
        "/api/conversations",
        json={"title": "测试会话"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "测试会话"
    conv_id = data["id"]

    # 获取详情
    resp = client.get(f"/api/conversations/{conv_id}", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["id"] == conv_id


def test_update_conversation_title(auth_headers: dict[str, str]) -> None:
    conv_id = client.post(
        "/api/conversations",
        json={"title": "旧标题"},
        headers=auth_headers,
    ).json()["id"]

    resp = client.patch(
        f"/api/conversations/{conv_id}",
        json={"title": "新标题"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["title"] == "新标题"


def test_delete_conversation(auth_headers: dict[str, str]) -> None:
    conv_id = client.post(
        "/api/conversations",
        json={"title": "待删除"},
        headers=auth_headers,
    ).json()["id"]

    resp = client.delete(f"/api/conversations/{conv_id}", headers=auth_headers)
    assert resp.status_code == 204

    resp = client.get(f"/api/conversations/{conv_id}", headers=auth_headers)
    assert resp.status_code == 404


def test_get_nonexistent_conversation(auth_headers: dict[str, str]) -> None:
    resp = client.get("/api/conversations/999999", headers=auth_headers)
    assert resp.status_code == 404


def test_list_messages_empty(auth_headers: dict[str, str]) -> None:
    conv_id = client.post(
        "/api/conversations",
        json={"title": "消息测试"},
        headers=auth_headers,
    ).json()["id"]

    resp = client.get(f"/api/conversations/{conv_id}/messages", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json() == []


def test_conversations_require_auth() -> None:
    resp = client.get("/api/conversations")
    assert resp.status_code in (401, 403)
