#!/usr/bin/env python3
"""
NL2SQLAgent 集成测试脚本

验证 app/llm/nl2sql_agent.py 在 deepseek-v4-pro 上的实际输出，
确认 reasoning_content 多轮回传问题已修复。

运行：
    cd backend
    source .venv/bin/activate
    export OPENAI_API_KEY='your-key'    # 或配置 backend/.env
    python scripts/seed_demo_business_db.py
    python scripts/test_nl2sql_agent.py

结果：backend/data/packy_probe/nl2sql_agent_probe.json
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

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
load_dotenv(BACKEND_DIR / ".env")

OUTPUT_DIR = BACKEND_DIR / "data" / "packy_probe"
OUTPUT_JSON = OUTPUT_DIR / "nl2sql_agent_probe.json"

QUESTIONS = [
    "各区域的订单总金额分别是多少？按金额从高到低排序，最多返回 5 条。",
    "共有多少个产品？",
]


def _serialize(obj: Any) -> Any:
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if isinstance(obj, list):
        return [_serialize(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    if hasattr(obj, "__dataclass_fields__"):
        return {k: _serialize(getattr(obj, k)) for k in obj.__dataclass_fields__}
    return str(obj)


async def test_ainvoke(question: str) -> dict[str, Any]:
    from app.llm.nl2sql_agent import ainvoke_nl2sql

    print(f"\n  Q: {question}")
    try:
        result = await ainvoke_nl2sql(question)
        print(f"  SQL  : {result.sql or '(无)'}")
        print(f"  rows : {result.rows[:3]}")
        print(f"  ans  : {result.content[:200]}")
        return {"status": "ok", "result": _serialize(result)}
    except Exception as exc:  # noqa: BLE001
        print(f"  ERROR: {exc}")
        return {"status": "error", "error": str(exc)}


async def test_stream(question: str) -> dict[str, Any]:
    from app.llm.nl2sql_agent import DoneEvent, ErrorEvent, NL2SQLEvent, run_nl2sql

    events: list[dict[str, Any]] = []
    print(f"\n  Q(stream): {question}")
    try:
        async for event in run_nl2sql(question):
            events.append({"type": type(event).__name__, "data": _serialize(event)})
            if isinstance(event, DoneEvent):
                print(f"  SQL: {event.sql[:120] or '(无)'}")
                print(f"  ans: {event.content[:200]}")
            elif isinstance(event, ErrorEvent):
                print(f"  ERROR: {event.message}")
        return {"status": "ok", "events": events, "events_count": len(events)}
    except Exception as exc:  # noqa: BLE001
        print(f"  ERROR: {exc}")
        return {"status": "error", "error": str(exc)}


async def test_sql_tools_direct() -> dict[str, Any]:
    from app.llm.sql_tools import do_list_tables, do_query, do_query_checker, do_schema

    return {
        "list_tables": do_list_tables(),
        "schema_orders": do_schema("orders")[:600],
        "query_checker_ok": do_query_checker(
            "SELECT region, SUM(amount) FROM orders GROUP BY region LIMIT 5"
        ),
        "query_checker_dml": do_query_checker("DELETE FROM orders"),
        "query_result": do_query(
            "SELECT region, SUM(amount) AS total FROM orders GROUP BY region ORDER BY total DESC LIMIT 5"
        ),
    }


async def async_main() -> int:
    if not os.getenv("OPENAI_API_KEY", "").strip():
        print("ERROR: 请设置 OPENAI_API_KEY 或配置 backend/.env", file=sys.stderr)
        return 1

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    results: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "tests": {},
    }

    print("=== 1. SQL 工具直连验证 ===")
    results["tests"]["sql_tools_direct"] = await test_sql_tools_direct()
    print(json.dumps(results["tests"]["sql_tools_direct"], ensure_ascii=False, indent=2))

    print("\n=== 2. ainvoke_nl2sql（非流式） ===")
    results["tests"]["ainvoke"] = {}
    for q in QUESTIONS:
        results["tests"]["ainvoke"][q] = await test_ainvoke(q)

    print("\n=== 3. run_nl2sql（流式事件） ===")
    results["tests"]["stream"] = {}
    for q in QUESTIONS[:1]:  # 只跑第一条，节省 token
        results["tests"]["stream"][q] = await test_stream(q)

    OUTPUT_JSON.write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n✓ 完整结果: {OUTPUT_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(async_main()))
