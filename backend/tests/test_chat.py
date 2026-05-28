"""chat stream 端点测试（mock run_nl2sql，无需真实 API Key）。"""

from __future__ import annotations

from typing import AsyncGenerator
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.llm.nl2sql_agent import DoneEvent, SqlEvent, StatusEvent, TokenEvent

app_client = None


def _get_app_client() -> TestClient:
    global app_client
    if app_client is None:
        from app.main import app
        app_client = TestClient(app)
    return app_client


def _get_token() -> str:
    c = _get_app_client()
    return c.post(
        "/api/auth/login",
        json={"username": "admin", "password": "changeme"},
    ).json()["access_token"]


async def _mock_run_nl2sql(
    question: str,
    history=None,
    *,
    model=None,
) -> AsyncGenerator:
    yield StatusEvent(phase="sql")
    yield SqlEvent(sql="SELECT region, SUM(amount) FROM orders GROUP BY region")
    yield StatusEvent(phase="query")
    yield StatusEvent(phase="chart")
    yield TokenEvent(content="华东最高，总金额 13796 元。")
    yield DoneEvent(
        content="华东最高，总金额 13796 元。",
        reasoning_content="分析了 orders 表。",
        sql="SELECT region, SUM(amount) FROM orders GROUP BY region",
        rows=[["华东", 13796.0]],
        chart_spec={"chartType": "bar", "data": [{"col0": "华东", "col1": 13796.0}]},
        model="deepseek-v4-pro",
    )


def test_chat_stream_requires_auth() -> None:
    c = _get_app_client()
    resp = c.post("/api/chat/stream", json={"conversation_id": 1, "message": "hi"})
    assert resp.status_code in (401, 403)


def test_chat_stream_nonexistent_conversation() -> None:
    c = _get_app_client()
    token = _get_token()
    resp = c.post(
        "/api/chat/stream",
        json={"conversation_id": 999999, "message": "测试"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 404


def test_chat_stream_full_flow() -> None:
    c = _get_app_client()
    token = _get_token()

    # 创建会话
    conv_id = c.post(
        "/api/conversations",
        json={"title": "stream测试"},
        headers={"Authorization": f"Bearer {token}"},
    ).json()["id"]

    with patch("app.routers.chat.run_nl2sql", side_effect=_mock_run_nl2sql):
        with patch("app.routers.chat.settings.openai_api_key", "test-key"):
            resp = c.post(
                "/api/chat/stream",
                json={"conversation_id": conv_id, "message": "各区域销售额"},
                headers={"Authorization": f"Bearer {token}"},
            )

    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers["content-type"]
    body = resp.text

    assert "event: status" in body
    assert "event: sql" in body
    assert "event: token" in body
    assert "event: done" in body
    assert "华东" in body

    # 验证消息已落库
    msgs = c.get(
        f"/api/conversations/{conv_id}/messages",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert len(msgs) == 2
    user_msg = msgs[0]
    assert user_msg["role"] == "user"
    assert user_msg["content"] == "各区域销售额"
    assistant_msg = msgs[1]
    assert assistant_msg["role"] == "assistant"
    assert assistant_msg["sql_text"] is not None
    assert assistant_msg["chart_spec_json"] is not None
