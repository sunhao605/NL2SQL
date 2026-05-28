#!/usr/bin/env python3
"""
PackyAPI + DeepSeek V4 探测脚本

测试项：
1. 非流式 / 流式 Chat Completions（记录 delta / message 字段）
2. LangChain bind_tools 函数调用（记录 tool_calls、additional_kwargs 等）

运行（勿将 Key 写入仓库）：
    cd backend
    source .venv/bin/activate
    export OPENAI_API_KEY='your-key'
    python scripts/test_packy_deepseek_v4.py

可选环境变量：
    OPENAI_BASE_URL  默认 https://www.packyapi.com/v1
    TEST_MODEL       默认 deepseek-v4（失败时自动尝试 deepseek-v4-pro）
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from openai import OpenAI

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
BASE_URL = os.getenv("OPENAI_BASE_URL", "https://www.packyapi.com/v1").strip()
TEST_MODEL = os.getenv("TEST_MODEL", "deepseek-v4").strip()
FALLBACK_MODELS = ["deepseek-v4-pro", "deepseek-v4-flash"]
TEST_PROMPT = "北京今天天气怎么样？如果需要查天气请调用工具。"
OUTPUT_DIR = BACKEND_DIR / "data" / "packy_probe"
OUTPUT_JSON = OUTPUT_DIR / "deepseek_v4_probe.json"


def _serialize(obj: Any) -> Any:
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if isinstance(obj, list):
        return [_serialize(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    if hasattr(obj, "model_dump"):
        return _serialize(obj.model_dump())
    if hasattr(obj, "__dict__"):
        return _serialize(vars(obj))
    return str(obj)


def _require_key() -> None:
    if API_KEY:
        return
    print("ERROR: 请设置环境变量 OPENAI_API_KEY", file=sys.stderr)
    sys.exit(1)


def _resolve_model(client: OpenAI) -> str:
    candidates = [TEST_MODEL, *FALLBACK_MODELS]
    seen: set[str] = set()
    for model in candidates:
        if model in seen:
            continue
        seen.add(model)
        try:
            client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=5,
                stream=False,
            )
            print(f"✓ 使用模型: {model}")
            return model
        except Exception as exc:  # noqa: BLE001
            print(f"✗ 模型不可用 {model}: {exc}")
    raise RuntimeError("无可用模型，请检查 PackyAPI 令牌分组支持的模型名")


@tool
def get_weather(city: str) -> str:
    """查询指定城市的天气（演示用）。"""
    return f"{city}：晴，25°C，湿度 40%"


def probe_openai_non_stream(client: OpenAI, model: str) -> dict[str, Any]:
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": "用一句话介绍你自己"}],
        stream=False,
    )
    msg = resp.choices[0].message
    return {
        "response_keys": list(_serialize(resp).keys()),
        "message_keys": list(_serialize(msg).keys()),
        "content": getattr(msg, "content", None),
        "reasoning_content": getattr(msg, "reasoning_content", None),
        "tool_calls": _serialize(getattr(msg, "tool_calls", None)),
        "message_full": _serialize(msg),
    }


def probe_openai_stream(client: OpenAI, model: str, max_chunks: int = 40) -> dict[str, Any]:
    stream = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": "数数从1到5"}],
        stream=True,
    )
    chunks: list[dict[str, Any]] = []
    delta_keys: set[str] = set()
    chunk_keys: set[str] = set()
    content_parts: list[str] = []
    reasoning_parts: list[str] = []

    for i, chunk in enumerate(stream):
        cd = _serialize(chunk)
        chunks.append(cd)
        chunk_keys.update(cd.keys())
        if chunk.choices:
            delta = chunk.choices[0].delta
            dd = _serialize(delta)
            delta_keys.update(dd.keys())
            rc = getattr(delta, "reasoning_content", None)
            if rc:
                reasoning_parts.append(str(rc))
            c = getattr(delta, "content", None)
            if c:
                content_parts.append(str(c))
        if i + 1 >= max_chunks:
            break

    return {
        "chunks_collected": len(chunks),
        "chunk_top_level_keys": sorted(chunk_keys),
        "delta_keys_seen": sorted(delta_keys),
        "first_chunk": chunks[0] if chunks else None,
        "last_chunk": chunks[-1] if chunks else None,
        "sample_chunks": chunks[:8],
        "aggregated_content": "".join(content_parts) or None,
        "aggregated_reasoning_content": "".join(reasoning_parts) or None,
    }


def probe_openai_tools(client: OpenAI, model: str) -> dict[str, Any]:
    tools = [
        {
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "查询指定城市的天气",
                "parameters": {
                    "type": "object",
                    "properties": {"city": {"type": "string", "description": "城市名"}},
                    "required": ["city"],
                },
            },
        }
    ]
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": TEST_PROMPT}],
        tools=tools,
        tool_choice="auto",
        stream=False,
    )
    msg = resp.choices[0].message
    tool_calls_raw = getattr(msg, "tool_calls", None)
    parsed_calls: list[dict[str, Any]] = []
    if tool_calls_raw:
        for tc in tool_calls_raw:
            parsed_calls.append(
                {
                    "id": getattr(tc, "id", None),
                    "type": getattr(tc, "type", None),
                    "function_name": getattr(getattr(tc, "function", None), "name", None),
                    "function_arguments": getattr(getattr(tc, "function", None), "arguments", None),
                    "raw": _serialize(tc),
                }
            )
    return {
        "message_keys": list(_serialize(msg).keys()),
        "content": getattr(msg, "content", None),
        "tool_calls_parsed": parsed_calls,
        "finish_reason": resp.choices[0].finish_reason,
        "message_full": _serialize(msg),
    }


async def probe_langchain_stream(model: str) -> dict[str, Any]:
    llm = ChatOpenAI(
        model=model,
        api_key=API_KEY,
        base_url=BASE_URL,
        temperature=0,
        streaming=True,
    )
    chunks_meta: list[dict[str, Any]] = []
    content_parts: list[str] = []

    async for chunk in llm.astream([HumanMessage(content="流式说 hello")]):
        meta = {
            "content": chunk.content,
            "type": type(chunk).__name__,
            "additional_kwargs_keys": list(chunk.additional_kwargs.keys()),
            "additional_kwargs": _serialize(chunk.additional_kwargs),
            "response_metadata_keys": list(chunk.response_metadata.keys()),
            "response_metadata": _serialize(chunk.response_metadata),
        }
        if isinstance(chunk.content, str) and chunk.content:
            content_parts.append(chunk.content)
        chunks_meta.append(meta)
        if len(chunks_meta) >= 25:
            break

    return {
        "chunks_collected": len(chunks_meta),
        "aggregated_content": "".join(content_parts),
        "sample_chunks": chunks_meta[:10],
        "last_chunk": chunks_meta[-1] if chunks_meta else None,
    }


async def probe_langchain_tools(model: str) -> dict[str, Any]:
    llm = ChatOpenAI(
        model=model,
        api_key=API_KEY,
        base_url=BASE_URL,
        temperature=0,
    )
    bound = llm.bind_tools([get_weather])
    ai_msg: AIMessage = await bound.ainvoke([HumanMessage(content=TEST_PROMPT)])

    tool_calls_detail: list[dict[str, Any]] = []
    for tc in ai_msg.tool_calls or []:
        tool_calls_detail.append(_serialize(tc))

    # 若有 tool_calls，执行工具并记录第二轮返回字段
    follow_up: dict[str, Any] | None = None
    if ai_msg.tool_calls:
        tool_msg = ToolMessage(
            content=get_weather.invoke(ai_msg.tool_calls[0]["args"]),
            tool_call_id=ai_msg.tool_calls[0]["id"],
        )
        final: AIMessage = await bound.ainvoke([HumanMessage(content=TEST_PROMPT), ai_msg, tool_msg])
        follow_up = {
            "content": final.content,
            "additional_kwargs_keys": list(final.additional_kwargs.keys()),
            "additional_kwargs": _serialize(final.additional_kwargs),
            "response_metadata": _serialize(final.response_metadata),
            "tool_calls": _serialize(final.tool_calls),
        }

    return {
        "type": type(ai_msg).__name__,
        "content": ai_msg.content,
        "additional_kwargs_keys": list(ai_msg.additional_kwargs.keys()),
        "additional_kwargs": _serialize(ai_msg.additional_kwargs),
        "response_metadata_keys": list(ai_msg.response_metadata.keys()),
        "response_metadata": _serialize(ai_msg.response_metadata),
        "tool_calls": tool_calls_detail,
        "follow_up_after_tool": follow_up,
    }


async def async_main() -> int:
    _require_key()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    client = OpenAI(api_key=API_KEY, base_url=BASE_URL)
    model = _resolve_model(client)

    results: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base_url": BASE_URL,
        "model": model,
        "tests": {},
    }

    print("\n=== OpenAI SDK 非流式 ===")
    try:
        results["tests"]["openai_non_stream"] = probe_openai_non_stream(client, model)
        print(json.dumps(results["tests"]["openai_non_stream"], ensure_ascii=False, indent=2)[:2000])
    except Exception as exc:  # noqa: BLE001
        results["tests"]["openai_non_stream"] = {"error": str(exc)}
        print(f"ERROR: {exc}")

    print("\n=== OpenAI SDK 流式 ===")
    try:
        results["tests"]["openai_stream"] = probe_openai_stream(client, model)
        s = results["tests"]["openai_stream"]
        print(f"delta_keys: {s.get('delta_keys_seen')}")
        print(f"content preview: {(s.get('aggregated_content') or '')[:200]}")
    except Exception as exc:  # noqa: BLE001
        results["tests"]["openai_stream"] = {"error": str(exc)}
        print(f"ERROR: {exc}")

    print("\n=== OpenAI SDK 函数调用 ===")
    try:
        results["tests"]["openai_tools"] = probe_openai_tools(client, model)
        print(json.dumps(results["tests"]["openai_tools"], ensure_ascii=False, indent=2)[:3000])
    except Exception as exc:  # noqa: BLE001
        results["tests"]["openai_tools"] = {"error": str(exc)}
        print(f"ERROR: {exc}")

    print("\n=== LangChain 流式 ===")
    try:
        results["tests"]["langchain_stream"] = await probe_langchain_stream(model)
        print(json.dumps(results["tests"]["langchain_stream"], ensure_ascii=False, indent=2)[:2500])
    except Exception as exc:  # noqa: BLE001
        results["tests"]["langchain_stream"] = {"error": str(exc)}
        print(f"ERROR: {exc}")

    print("\n=== LangChain 函数调用 ===")
    try:
        results["tests"]["langchain_tools"] = await probe_langchain_tools(model)
        print(json.dumps(results["tests"]["langchain_tools"], ensure_ascii=False, indent=2)[:3500])
    except Exception as exc:  # noqa: BLE001
        results["tests"]["langchain_tools"] = {"error": str(exc)}
        print(f"ERROR: {exc}")

    OUTPUT_JSON.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n✓ 完整结果已写入: {OUTPUT_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(async_main()))
