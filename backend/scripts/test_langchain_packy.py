#!/usr/bin/env python3
"""
LangChain + PackyAPI 连通性测试

运行：
    cd backend
    source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env   # 填入 OPENAI_API_KEY
    python scripts/test_langchain_packy.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from dotenv import load_dotenv

load_dotenv(BACKEND_DIR / ".env")

from app.config import settings  # noqa: E402
from app.llm.packy_client import PackyLangChainClient  # noqa: E402


async def main() -> int:
    settings.require_llm_configured()
    print(f"Base URL: {settings.openai_base_url}")
    print(f"Model: {settings.default_model}")

    client = PackyLangChainClient()
    question = "用一句话介绍你能做什么。"

    print("\n--- 非流式 ---")
    text = await client.ainvoke(
        [{"role": "user", "content": question}],
        model=settings.default_model,
    )
    print(text)

    print("\n--- 流式 ---")
    parts: list[str] = []
    async for chunk in client.astream(
        [{"role": "user", "content": question}],
        model=settings.flash_model,
    ):
        parts.append(chunk)
        print(chunk, end="", flush=True)
    print(f"\n\n流式共 {len(''.join(parts))} 字符")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(asyncio.run(main()))
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
