from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_llm_models_endpoint() -> None:
    response = client.get("/api/llm/models")
    assert response.status_code == 200
    data = response.json()
    assert data["provider"] == "packyapi"
    assert len(data["models"]) >= 2


def test_llm_status_endpoint() -> None:
    response = client.get("/api/llm/status")
    assert response.status_code == 200
    assert response.json()["framework"] == "langchain"


def test_chat_without_api_key_returns_503() -> None:
    with patch("app.routers.llm.settings.openai_api_key", ""):
        response = client.post(
            "/api/llm/chat",
            json={"messages": [{"role": "user", "content": "hi"}]},
        )
    assert response.status_code == 503


@pytest.mark.asyncio
async def test_packy_client_ainvoke() -> None:
    mock_response = MagicMock()
    mock_response.content = "你好，我是智能问数助手。"

    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock(return_value=mock_response)

    with (
        patch("app.llm.packy_client.settings.openai_api_key", "test-key"),
        patch("app.llm.packy_client.ChatOpenAI", return_value=mock_llm),
    ):
        from app.llm.packy_client import PackyLangChainClient

        client_instance = PackyLangChainClient()
        result = await client_instance.ainvoke(
            [{"role": "user", "content": "你好"}],
            model="deepseek-v4-flash",
        )

    assert result == "你好，我是智能问数助手。"
    mock_llm.ainvoke.assert_awaited_once()
