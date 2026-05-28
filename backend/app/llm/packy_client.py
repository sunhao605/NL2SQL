"""LangChain ChatOpenAI 客户端，对接 PackyAPI OpenAI 兼容网关。

字段与 SSE 约定见项目根目录 docs/Phase2-开发规范.md（reasoning_content、tool_calls、流式 delta）。
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from functools import lru_cache
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.config import settings

MessageDict = dict[str, str]


def _to_langchain_messages(messages: list[MessageDict]) -> list[BaseMessage]:
    result: list[BaseMessage] = []
    for item in messages:
        role = item.get("role", "user")
        content = item.get("content", "")
        if role == "system":
            result.append(SystemMessage(content=content))
        elif role == "assistant":
            result.append(AIMessage(content=content))
        else:
            result.append(HumanMessage(content=content))
    return result


class PackyLangChainClient:
    """通过 LangChain 调用 PackyAPI 上的 DeepSeek 等模型。"""

    def __init__(self) -> None:
        settings.require_llm_configured()

    def _build_llm(self, model: str, *, streaming: bool = False) -> ChatOpenAI:
        return ChatOpenAI(
            model=settings.resolve_model(model),
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            temperature=0.2,
            streaming=streaming,
        )

    async def ainvoke(
        self,
        messages: list[MessageDict],
        *,
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> str:
        lc_messages = _to_langchain_messages(messages)
        if system_prompt:
            lc_messages = [SystemMessage(content=system_prompt), *lc_messages]

        llm = self._build_llm(model or settings.default_model)
        response = await llm.ainvoke(lc_messages)
        return str(response.content)

    async def astream(
        self,
        messages: list[MessageDict],
        *,
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> AsyncGenerator[str, None]:
        lc_messages = _to_langchain_messages(messages)
        if system_prompt:
            lc_messages = [SystemMessage(content=system_prompt), *lc_messages]

        llm = self._build_llm(model or settings.default_model, streaming=True)
        async for chunk in llm.astream(lc_messages):
            text = chunk.content
            if isinstance(text, str) and text:
                yield text


@lru_cache
def get_packy_client() -> PackyLangChainClient:
    return PackyLangChainClient()
