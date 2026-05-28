#!/usr/bin/env python3
"""
PackyAPI + LangChain NL2SQL 探测脚本

测试项：
1. SQL 工具定义与 invoke 入参/出参
2. OpenAI SDK 手动 SQL Agent 循环（含 reasoning_content 多轮回传）
3. LangChain create_agent 非流式 / 流式 state 结构
4. bind_tools 单轮 tool_calls 字段（对比 SQL 工具名）

运行：
    cd backend
    source .venv/bin/activate
    python scripts/seed_demo_business_db.py
    export OPENAI_API_KEY='your-key'
    python scripts/test_packy_nl2sql_probe.py

结果：backend/data/packy_probe/nl2sql_probe.json
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from openai import OpenAI

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
BASE_URL = os.getenv("OPENAI_BASE_URL", "https://www.packyapi.com/v1").strip()
TEST_MODEL = os.getenv("TEST_MODEL", "deepseek-v4-pro").strip()
FALLBACK_MODELS = ["deepseek-v4-pro", "deepseek-v4-flash"]
BUSINESS_DB = BACKEND_DIR / "data" / "business.db"
OUTPUT_DIR = BACKEND_DIR / "data" / "packy_probe"
OUTPUT_JSON = OUTPUT_DIR / "nl2sql_probe.json"

NL2SQL_QUESTION = "各区域的订单总金额分别是多少？按金额从高到低排序，最多返回 5 条。"

SYSTEM_PROMPT = """
你是 SQL 数据分析助手，使用 SQLite 方言。
给定用户问题：先列出表，再查相关表 schema，校验 SQL 后执行查询，最后用中文总结结果。
禁止 INSERT/UPDATE/DELETE/DROP。
查询最多返回 5 行。
""".strip()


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


def _message_record(msg: BaseMessage) -> dict[str, Any]:
    record: dict[str, Any] = {
        "type": type(msg).__name__,
        "content": getattr(msg, "content", None),
        "additional_kwargs_keys": list(getattr(msg, "additional_kwargs", {}).keys()),
        "additional_kwargs": _serialize(getattr(msg, "additional_kwargs", {})),
        "response_metadata_keys": list(getattr(msg, "response_metadata", {}).keys()),
    }
    if isinstance(msg, AIMessage):
        record["tool_calls"] = _serialize(getattr(msg, "tool_calls", None))
        record["text"] = msg.text if hasattr(msg, "text") else None
    if isinstance(msg, ToolMessage):
        record["tool_call_id"] = getattr(msg, "tool_call_id", None)
        record["name"] = getattr(msg, "name", None)
    return record


def _require_key() -> None:
    if API_KEY:
        return
    print("ERROR: 请设置 OPENAI_API_KEY 或配置 backend/.env", file=sys.stderr)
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
    raise RuntimeError("无可用模型")


def _connect() -> sqlite3.Connection:
    if not BUSINESS_DB.exists():
        raise FileNotFoundError(f"请先运行: python scripts/seed_demo_business_db.py ({BUSINESS_DB})")
    return sqlite3.connect(BUSINESS_DB)


@tool
def sql_db_list_tables() -> str:
    """列出数据库中所有表名，输入为空字符串。"""
    con = _connect()
    try:
        cur = con.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [r[0] for r in cur.fetchall() if not r[0].startswith("sqlite_")]
        return ", ".join(tables)
    finally:
        con.close()


@tool
def sql_db_schema(table_names: str) -> str:
    """输入逗号分隔的表名，返回 DDL 与最多 3 行样例数据。须先调用 sql_db_list_tables。"""
    con = _connect()
    try:
        cur = con.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
        valid = {r[0] for r in cur.fetchall() if not r[0].startswith("sqlite_")}
        parts: list[str] = []
        for raw in table_names.split(","):
            table = raw.strip()
            if table not in valid:
                parts.append(f"Error: table {table!r} not found")
                continue
            cur.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name=?;",
                (table,),
            )
            row = cur.fetchone()
            if row and row[0]:
                parts.append(row[0])
            quoted = '"' + table.replace('"', '""') + '"'
            cur.execute(f"SELECT * FROM {quoted} LIMIT 3;")
            rows = cur.fetchall()
            if rows:
                cols = [d[0] for d in cur.description]
                parts.append(
                    f"/*\n3 rows from {table}:\n"
                    + "\t".join(cols)
                    + "\n"
                    + "\n".join("\t".join(str(x) for x in r) for r in rows)
                    + "\n*/"
                )
        return "\n\n".join(parts)
    finally:
        con.close()


@tool
def sql_db_query(query: str) -> str:
    """执行只读 SQL（SELECT/WITH），返回查询结果字符串；错误时返回 Error: ..."""
    q = query.strip()
    if not re.match(r"^(SELECT|WITH)\b", q, re.IGNORECASE):
        return "Error: 仅允许 SELECT 或 WITH 查询"
    con = _connect()
    try:
        cur = con.cursor()
        cur.execute(q)
        rows = cur.fetchmany(6)
        return str(rows)
    except Exception as exc:  # noqa: BLE001
        return f"Error: {exc}"
    finally:
        con.close()


@tool
def sql_db_query_checker(query: str) -> str:
    """在执行前用 LLM 检查 SQL 常见错误，输出修正后的 SQL 或原 SQL。"""
    return query


SQL_TOOLS = [sql_db_list_tables, sql_db_schema, sql_db_query, sql_db_query_checker]

OPENAI_TOOL_SPECS = [
    {
        "type": "function",
        "function": {
            "name": t.name,
            "description": (t.description or "")[:512],
            "parameters": t.args_schema.model_json_schema() if t.args_schema else {"type": "object", "properties": {}},
        },
    }
    for t in SQL_TOOLS
]

TOOL_BY_NAME = {t.name: t for t in SQL_TOOLS}


def probe_tools_direct() -> dict[str, Any]:
    list_out = sql_db_list_tables.invoke({})
    schema_out = sql_db_schema.invoke({"table_names": "orders, products"})
    query_out = sql_db_query.invoke(
        {
            "query": (
                "SELECT region, SUM(amount) AS total "
                "FROM orders GROUP BY region ORDER BY total DESC LIMIT 5"
            )
        }
    )
    return {
        "sql_db_list_tables": {"input": {}, "output": list_out},
        "sql_db_schema": {
            "input": {"table_names": "orders, products"},
            "output_preview": schema_out[:800],
            "output_len": len(schema_out),
        },
        "sql_db_query": {
            "input": {
                "query": "SELECT region, SUM(amount) AS total FROM orders GROUP BY region ORDER BY total DESC LIMIT 5"
            },
            "output": query_out,
        },
        "tool_schemas": [
            {
                "name": t.name,
                "description": t.description,
                "args_schema": _serialize(t.args_schema.model_json_schema() if t.args_schema else None),
            }
            for t in SQL_TOOLS
        ],
    }


def _api_message_from_openai(msg: Any) -> dict[str, Any]:
    item: dict[str, Any] = {"role": getattr(msg, "role", "assistant")}
    content = getattr(msg, "content", None)
    if content is not None:
        item["content"] = content
    rc = getattr(msg, "reasoning_content", None)
    if rc:
        item["reasoning_content"] = rc
    tool_calls = getattr(msg, "tool_calls", None)
    if tool_calls:
        item["tool_calls"] = _serialize(tool_calls)
    return item


def _run_tool_call(tc: Any) -> dict[str, Any]:
    fn = getattr(tc, "function", None)
    name = getattr(fn, "name", None)
    args_raw = getattr(fn, "arguments", "{}")
    args = json.loads(args_raw) if isinstance(args_raw, str) else args_raw
    tool_fn = TOOL_BY_NAME.get(name or "")
    if not tool_fn:
        result = f"Error: unknown tool {name}"
    else:
        result = tool_fn.invoke(args)
    return {
        "tool_call_id": getattr(tc, "id", None),
        "name": name,
        "arguments_parsed": args,
        "result_preview": str(result)[:500],
    }


def probe_openai_sql_agent(client: OpenAI, model: str, *, max_rounds: int = 8) -> dict[str, Any]:
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": NL2SQL_QUESTION},
    ]
    rounds: list[dict[str, Any]] = []

    for round_idx in range(max_rounds):
        resp = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=OPENAI_TOOL_SPECS,
            tool_choice="auto",
            stream=False,
        )
        choice = resp.choices[0]
        msg = choice.message
        api_msg = _api_message_from_openai(msg)
        messages.append(api_msg)

        round_info: dict[str, Any] = {
            "round": round_idx,
            "finish_reason": choice.finish_reason,
            "assistant_api_message": api_msg,
            "tool_executions": [],
        }

        if choice.finish_reason == "tool_calls" and getattr(msg, "tool_calls", None):
            for tc in msg.tool_calls:
                exec_info = _run_tool_call(tc)
                round_info["tool_executions"].append(exec_info)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": exec_info["tool_call_id"],
                        "content": exec_info["result_preview"],
                    }
                )
            rounds.append(round_info)
            continue

        round_info["final_content"] = getattr(msg, "content", None)
        round_info["final_reasoning_content"] = getattr(msg, "reasoning_content", None)
        rounds.append(round_info)
        break

    return {
        "input_first_messages": messages[:2],
        "rounds": rounds,
        "final_messages_count": len(messages),
        "final_assistant_preview": (rounds[-1].get("final_content") or "")[:500] if rounds else None,
    }


def _build_llm(model: str, *, streaming: bool = False) -> ChatOpenAI:
    return ChatOpenAI(
        model=model,
        api_key=API_KEY,
        base_url=BASE_URL,
        temperature=0,
        streaming=streaming,
    )


async def probe_langchain_create_agent(model: str) -> dict[str, Any]:
    llm = _build_llm(model)
    agent = create_agent(llm, SQL_TOOLS, system_prompt=SYSTEM_PROMPT)

    graph_info = {
        "graph_type": type(agent).__name__,
        "input_schema_hint": "AgentState: { messages: list[AnyMessage|dict] }",
    }

    inp = {"messages": [HumanMessage(content=NL2SQL_QUESTION)]}
    try:
        result = await agent.ainvoke(inp)
        msgs = result.get("messages", [])
        return {
            "graph_info": graph_info,
            "invoke_input": {"messages": [_message_record(inp["messages"][0])]},
            "invoke_output_keys": sorted(result.keys()),
            "messages_count": len(msgs),
            "messages": [_message_record(m) for m in msgs],
            "last_message_preview": _message_record(msgs[-1]) if msgs else None,
        }
    except Exception as exc:  # noqa: BLE001
        return {"graph_info": graph_info, "error": str(exc)}


async def probe_langchain_create_agent_stream(model: str) -> dict[str, Any]:
    llm = _build_llm(model, streaming=True)
    agent = create_agent(llm, SQL_TOOLS, system_prompt=SYSTEM_PROMPT)

    events: list[dict[str, Any]] = []
    inp = {"messages": [HumanMessage(content=NL2SQL_QUESTION)]}
    try:
        async for chunk in agent.astream(inp, stream_mode="updates"):
            preview = json.dumps(_serialize(chunk), ensure_ascii=False)
            events.append(
                {
                    "chunk_keys": sorted(chunk.keys()) if isinstance(chunk, dict) else None,
                    "chunk_preview": preview[:4000],
                }
            )
            if len(events) >= 12:
                break
        return {
            "stream_mode": "updates",
            "events_collected": len(events),
            "events": events,
        }
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc)}


async def probe_langchain_bind_sql_tools(model: str) -> dict[str, Any]:
    """单轮 bind_tools：记录 AIMessage 上 tool_calls / additional_kwargs（多轮需 reasoning）。"""
    llm = _build_llm(model)
    bound = llm.bind_tools(SQL_TOOLS)
    prompt = f"{NL2SQL_QUESTION} 请先调用 sql_db_list_tables，再查 schema，再执行查询。"
    ai_msg: AIMessage = await bound.ainvoke([HumanMessage(content=prompt)])

    follow_up: dict[str, Any] | None = None
    follow_up_error: str | None = None
    if ai_msg.tool_calls:
        tool_msg = ToolMessage(
            content=sql_db_list_tables.invoke({}),
            tool_call_id=ai_msg.tool_calls[0]["id"],
        )
        # 尝试在 AIMessage 中保留 reasoning_content（PackyAPI 多轮必填）
        rc = ai_msg.additional_kwargs.get("reasoning_content")
        ai_for_history = AIMessage(
            content=ai_msg.content or "",
            tool_calls=ai_msg.tool_calls,
            additional_kwargs={"reasoning_content": rc} if rc else {},
        )
        try:
            final: AIMessage = await bound.ainvoke(
                [HumanMessage(content=prompt), ai_for_history, tool_msg]
            )
            follow_up = _message_record(final)
        except Exception as exc:  # noqa: BLE001
            follow_up_error = str(exc)

    return {
        "first_turn": _message_record(ai_msg),
        "follow_up_second_turn": follow_up,
        "follow_up_error": follow_up_error,
        "note": "若 follow_up_error 含 reasoning_content，需用 OpenAI SDK 原生 messages 回传",
    }


async def async_main() -> int:
    _require_key()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if not BUSINESS_DB.exists():
        print("正在创建演示库...")
        import subprocess

        subprocess.run(
            [sys.executable, str(BACKEND_DIR / "scripts" / "seed_demo_business_db.py")],
            check=True,
        )

    client = OpenAI(api_key=API_KEY, base_url=BASE_URL)
    model = _resolve_model(client)

    results: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base_url": BASE_URL,
        "model": model,
        "business_db": str(BUSINESS_DB),
        "question": NL2SQL_QUESTION,
        "tests": {},
    }

    print("\n=== 1. SQL 工具直连 ===")
    results["tests"]["tools_direct"] = probe_tools_direct()
    print(json.dumps(results["tests"]["tools_direct"]["sql_db_query"], ensure_ascii=False, indent=2))

    print("\n=== 2. OpenAI SDK SQL Agent 循环 ===")
    try:
        results["tests"]["openai_sql_agent"] = probe_openai_sql_agent(client, model)
        rounds = results["tests"]["openai_sql_agent"]["rounds"]
        print(f"轮次: {len(rounds)}")
        for r in rounds:
            print(f"  round {r['round']}: finish={r['finish_reason']}, tools={len(r.get('tool_executions', []))}")
    except Exception as exc:  # noqa: BLE001
        results["tests"]["openai_sql_agent"] = {"error": str(exc)}
        print(f"ERROR: {exc}")

    print("\n=== 3. LangChain create_agent.ainvoke ===")
    try:
        results["tests"]["langchain_create_agent"] = await probe_langchain_create_agent(model)
        err = results["tests"]["langchain_create_agent"].get("error")
        if err:
            print(f"ERROR: {err}")
        else:
            print(f"messages_count: {results['tests']['langchain_create_agent']['messages_count']}")
    except Exception as exc:  # noqa: BLE001
        results["tests"]["langchain_create_agent"] = {"error": str(exc)}
        print(f"ERROR: {exc}")

    print("\n=== 4. LangChain create_agent.astream ===")
    try:
        results["tests"]["langchain_create_agent_stream"] = await probe_langchain_create_agent_stream(model)
        print(f"events: {results['tests']['langchain_create_agent_stream'].get('events_collected')}")
    except Exception as exc:  # noqa: BLE001
        results["tests"]["langchain_create_agent_stream"] = {"error": str(exc)}
        print(f"ERROR: {exc}")

    print("\n=== 5. LangChain bind_tools 单轮+二轮 ===")
    try:
        results["tests"]["langchain_bind_sql_tools"] = await probe_langchain_bind_sql_tools(model)
        print(json.dumps(results["tests"]["langchain_bind_sql_tools"]["first_turn"], ensure_ascii=False, indent=2)[:2500])
    except Exception as exc:  # noqa: BLE001
        results["tests"]["langchain_bind_sql_tools"] = {"error": str(exc)}
        print(f"ERROR: {exc}")

    OUTPUT_JSON.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n✓ 完整结果: {OUTPUT_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(async_main()))
