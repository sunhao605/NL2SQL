"""NL2SQL Agent — 基于 OpenAI SDK 手写工具循环。

为何不用 LangChain create_agent：
  PackyAPI deepseek-v4-pro 是 thinking 模式，每轮响应带有 reasoning_content，
  且要求后续请求必须原样回传该字段。LangChain 的 AIMessage 抽象层会丢弃该字段，
  导致多轮工具调用时 API 返回 400 invalid_request_error。

解决方案：
  用 OpenAI SDK 直接管理 messages 列表，把完整的 message dict（含 reasoning_content）
  按 §5 规范原样追加后回传，绕开 LangChain 消息序列化。

用法：
    from app.llm.nl2sql_agent import NL2SQLAgent, NL2SQLResult, run_nl2sql

    async for event in run_nl2sql("各区域销售额是多少？"):
        # event = StatusEvent | ReasoningEvent | TokenEvent | SqlEvent | DoneEvent | ErrorEvent
        yield sse_encode(event)
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, AsyncGenerator

from openai import AsyncOpenAI

from app.config import settings
from app.llm.sql_tools import TOOL_SPECS, invoke_tool

# 单次对话最大工具调用轮次（防止死循环）
MAX_TOOL_ROUNDS = 10

NL2SQL_SYSTEM_PROMPT = """你是 SQL 数据分析助手，使用 SQLite 方言。
处理步骤（必须按顺序）：
1. 先调用 sql_db_list_tables 查看有哪些表
2. 调用 sql_db_schema 获取相关表的结构与样例
3. 调用 sql_db_query_checker 检查 SQL 正确性
4. 调用 sql_db_query 执行查询
5. 用中文总结查询结果

约束：
- 禁止 INSERT / UPDATE / DELETE / DROP 等写操作
- 查询最多返回 5 条，除非用户明确指定更多
- 若用户问题与数据库无关，直接用自然语言回复，不调用任何工具""".strip()


# ---------------------------------------------------------------------------
# SSE 事件数据类
# ---------------------------------------------------------------------------


@dataclass
class StatusEvent:
    phase: str  # "sql" | "query" | "chart" | "streaming"


@dataclass
class ReasoningEvent:
    content: str


@dataclass
class TokenEvent:
    content: str


@dataclass
class SqlEvent:
    sql: str


@dataclass
class DoneEvent:
    content: str
    reasoning_content: str
    sql: str
    rows: list[Any]
    chart_spec: dict[str, Any] | None
    model: str


@dataclass
class ErrorEvent:
    message: str


NL2SQLEvent = StatusEvent | ReasoningEvent | TokenEvent | SqlEvent | DoneEvent | ErrorEvent


# ---------------------------------------------------------------------------
# 结果数据类（ainvoke 场景）
# ---------------------------------------------------------------------------


@dataclass
class NL2SQLResult:
    content: str
    reasoning_content: str
    sql: str
    rows: list[Any]
    chart_spec: dict[str, Any] | None = None
    model: str = ""
    tool_trace: list[dict[str, Any]] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Agent 实现
# ---------------------------------------------------------------------------


def _build_client() -> AsyncOpenAI:
    return AsyncOpenAI(
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
    )


def _extract_sql_from_query_call(tool_name: str, arguments_json: str) -> str | None:
    if tool_name != "sql_db_query":
        return None
    try:
        args = json.loads(arguments_json)
        return args.get("query")
    except Exception:  # noqa: BLE001
        return None


def _make_assistant_msg(msg: Any) -> dict[str, Any]:
    """把 OpenAI API 返回的 message 对象转成可回传的 dict，保留 reasoning_content。"""
    item: dict[str, Any] = {"role": "assistant"}
    content = getattr(msg, "content", None)
    # content 为空字符串时也需要传，否则部分客户端报错
    item["content"] = content or ""
    rc = getattr(msg, "reasoning_content", None)
    if rc:
        item["reasoning_content"] = rc
    tool_calls = getattr(msg, "tool_calls", None)
    if tool_calls:
        item["tool_calls"] = [
            {
                "id": tc.id,
                "type": tc.type,
                "function": {
                    "name": tc.function.name,
                    "arguments": tc.function.arguments,
                },
            }
            for tc in tool_calls
        ]
    return item


def _make_tool_msg(tool_call_id: str, content: str) -> dict[str, Any]:
    return {"role": "tool", "tool_call_id": tool_call_id, "content": content}


_CHART_CAPABLE_PATTERN = re.compile(
    r"(GROUP\s+BY|SUM\s*\(|COUNT\s*\(|AVG\s*\(|MIN\s*\(|MAX\s*\()",
    re.IGNORECASE,
)


def _infer_chart_spec(sql: str, rows: list[Any]) -> dict[str, Any] | None:
    """根据 SQL 与结果行数推断基础图表配置（用于 SSE done 事件）。"""
    if not rows or not _CHART_CAPABLE_PATTERN.search(sql):
        return None
    if not isinstance(rows[0], (list, tuple)) or len(rows[0]) < 2:
        return None
    col_names = [f"col{i}" for i in range(len(rows[0]))]
    return {
        "chartType": "bar",
        "title": "查询结果",
        "xField": col_names[0],
        "yField": col_names[1],
        "seriesField": None,
        "data": [dict(zip(col_names, r)) for r in rows],
    }


def _parse_rows(rows_str: str) -> list[Any]:
    """尝试把 sql_db_query 返回的元组字符串解析为嵌套列表。"""
    try:
        import ast

        val = ast.literal_eval(rows_str.split("\n")[0])
        if isinstance(val, list):
            return [list(r) if isinstance(r, tuple) else r for r in val]
    except Exception:  # noqa: BLE001
        pass
    return []


async def run_nl2sql(
    question: str,
    history: list[dict[str, Any]] | None = None,
    *,
    model: str | None = None,
) -> AsyncGenerator[NL2SQLEvent, None]:
    """流式 NL2SQL：产生 SSE 事件序列。

    history 为可选多轮历史（已含 reasoning_content 的 API dict 格式）。
    """
    settings.require_llm_configured()
    client = _build_client()
    resolved_model = settings.resolve_model(model)

    messages: list[dict[str, Any]] = [{"role": "system", "content": NL2SQL_SYSTEM_PROMPT}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": question})

    final_content = ""
    final_reasoning = ""
    extracted_sql = ""
    extracted_rows: list[Any] = []
    tool_trace: list[dict[str, Any]] = []

    try:
        for round_idx in range(MAX_TOOL_ROUNDS):
            resp = await client.chat.completions.create(
                model=resolved_model,
                messages=messages,
                tools=TOOL_SPECS,
                tool_choice="auto",
                stream=False,
            )
            choice = resp.choices[0]
            msg = choice.message
            assistant_dict = _make_assistant_msg(msg)
            messages.append(assistant_dict)

            rc = getattr(msg, "reasoning_content", None) or ""
            if rc:
                yield ReasoningEvent(content=rc)

            if choice.finish_reason != "tool_calls" or not getattr(msg, "tool_calls", None):
                # 最终回答轮
                final_content = getattr(msg, "content", "") or ""
                final_reasoning = rc
                if final_content:
                    yield StatusEvent(phase="streaming")
                    yield TokenEvent(content=final_content)
                break

            # 工具调用轮
            for tc in msg.tool_calls:
                tool_name = tc.function.name
                tool_args = tc.function.arguments

                # SQL 生成阶段提示
                if tool_name == "sql_db_query_checker":
                    yield StatusEvent(phase="sql")
                elif tool_name == "sql_db_query":
                    yield StatusEvent(phase="query")

                result = invoke_tool(tool_name, tool_args)

                # 捕获 SQL 与查询结果
                sql_candidate = _extract_sql_from_query_call(tool_name, tool_args)
                if sql_candidate:
                    extracted_sql = sql_candidate
                    yield SqlEvent(sql=extracted_sql)
                if tool_name == "sql_db_query" and not result.startswith("Error:"):
                    extracted_rows = _parse_rows(result)

                tool_trace.append(
                    {
                        "round": round_idx,
                        "tool": tool_name,
                        "arguments": tool_args,
                        "result_preview": result[:300],
                    }
                )
                messages.append(_make_tool_msg(tc.id, result))

        chart_spec = _infer_chart_spec(extracted_sql, extracted_rows)
        if extracted_rows:
            yield StatusEvent(phase="chart")

        yield DoneEvent(
            content=final_content,
            reasoning_content=final_reasoning,
            sql=extracted_sql,
            rows=extracted_rows,
            chart_spec=chart_spec,
            model=resolved_model,
        )

    except Exception as exc:  # noqa: BLE001
        yield ErrorEvent(message=str(exc))


async def ainvoke_nl2sql(
    question: str,
    history: list[dict[str, Any]] | None = None,
    *,
    model: str | None = None,
) -> NL2SQLResult:
    """非流式封装：收集所有事件，返回 NL2SQLResult。"""
    result = NL2SQLResult(content="", reasoning_content="", sql="", rows=[])
    async for event in run_nl2sql(question, history, model=model):
        if isinstance(event, DoneEvent):
            result.content = event.content
            result.reasoning_content = event.reasoning_content
            result.sql = event.sql
            result.rows = event.rows
            result.chart_spec = event.chart_spec
            result.model = event.model
        elif isinstance(event, ErrorEvent):
            raise RuntimeError(event.message)
    return result
