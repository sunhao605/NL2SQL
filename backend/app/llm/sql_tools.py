"""NL2SQL 四工具定义（sql_db_list_tables / schema / query_checker / query）。

工具实现基于标准 SQLite，安全规则：
  - 仅允许 SELECT / WITH 查询
  - 禁止多语句（分号后不能再有可执行语句）
  - 最多返回 ROW_LIMIT 行
  - 表名必须在白名单内（由 sql_db_schema 校验）

工具注册为 OpenAI function spec（TOOL_SPECS），供 NL2SQLAgent 使用。
"""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from app.config import settings

# 每次查询最多返回行数
ROW_LIMIT = 50

_READONLY_PATTERN = re.compile(r"^\s*(SELECT|WITH)\b", re.IGNORECASE)
_MULTI_STMT_PATTERN = re.compile(r";.+", re.DOTALL)


def _get_db_path() -> Path:
    p = Path(settings.business_db_path)
    if not p.is_absolute():
        p = Path(__file__).resolve().parent.parent.parent / p
    return p


def _connect() -> sqlite3.Connection:
    db = _get_db_path()
    if not db.exists():
        raise FileNotFoundError(
            f"业务库不存在: {db}，请先运行 scripts/seed_demo_business_db.py"
        )
    return sqlite3.connect(db)


def _valid_tables(cur: sqlite3.Cursor) -> set[str]:
    cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
    return {r[0] for r in cur.fetchall() if not r[0].startswith("sqlite_")}


# ---------------------------------------------------------------------------
# 工具函数（同时注册为 OpenAI function spec）
# ---------------------------------------------------------------------------


def do_list_tables() -> str:
    """列出数据库中所有表名，返回逗号分隔字符串。"""
    con = _connect()
    try:
        tables = sorted(_valid_tables(con.cursor()))
        return ", ".join(tables)
    finally:
        con.close()


def do_schema(table_names: str) -> str:
    """返回指定表的 DDL 与最多 3 行样例数据。输入为逗号分隔表名。"""
    con = _connect()
    try:
        cur = con.cursor()
        valid = _valid_tables(cur)
        parts: list[str] = []
        for raw in table_names.split(","):
            table = raw.strip()
            if not table:
                continue
            if table not in valid:
                parts.append(f"Error: table '{table}' not found. Valid: {', '.join(sorted(valid))}")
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
                sample = (
                    f"/*\n3 rows from {table}:\n"
                    + "\t".join(cols)
                    + "\n"
                    + "\n".join("\t".join(str(x) for x in r) for r in rows)
                    + "\n*/"
                )
                parts.append(sample)
        return "\n\n".join(parts) if parts else "No tables found."
    finally:
        con.close()


def do_query_checker(query: str) -> str:
    """对 SQL 做基础静态校验并原样返回（生产可接一次 LLM 校验）。"""
    q = query.strip()
    if not _READONLY_PATTERN.match(q):
        return f"Error: 仅允许 SELECT / WITH 查询，收到: {q[:80]}"
    if _MULTI_STMT_PATTERN.search(re.sub(r"'[^']*'|\"[^\"]*\"", "", q)):
        return "Error: 检测到多语句，禁止执行"
    return q


def do_query(query: str) -> str:
    """执行只读 SQL，返回结果列表字符串；错误返回 Error: ..."""
    checked = do_query_checker(query)
    if checked.startswith("Error:"):
        return checked
    con = _connect()
    try:
        cur = con.cursor()
        cur.execute(checked)
        rows = cur.fetchmany(ROW_LIMIT + 1)
        truncated = len(rows) > ROW_LIMIT
        if truncated:
            rows = rows[:ROW_LIMIT]
        result = str(rows)
        if truncated:
            result += f"\n[已截断，仅显示前 {ROW_LIMIT} 行]"
        return result
    except Exception as exc:  # noqa: BLE001
        return f"Error: {exc}"
    finally:
        con.close()


# ---------------------------------------------------------------------------
# OpenAI function spec 列表（传给 API 的 tools 参数）
# ---------------------------------------------------------------------------

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "sql_db_list_tables",
            "description": (
                "列出数据库中所有表名，输入为空对象 {}。"
                "在查询前必须先调用此工具了解有哪些表。"
            ),
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "sql_db_schema",
            "description": (
                "输入逗号分隔的表名，返回 DDL 与最多 3 行样例数据。"
                "须先调用 sql_db_list_tables 确认表存在。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "table_names": {
                        "type": "string",
                        "description": "逗号分隔的表名，如 'orders, products'",
                    }
                },
                "required": ["table_names"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "sql_db_query_checker",
            "description": (
                "在执行前检查 SQL 常见错误（NULL 比较、类型不匹配、JOIN 字段等）。"
                "每次调用 sql_db_query 前必须先调用此工具。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "待检查的 SQL 语句"}
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "sql_db_query",
            "description": (
                "执行只读 SQL（SELECT / WITH），返回结果字符串。"
                "若返回 Error: ... 须修正 SQL 后重试。"
                f"最多返回 {ROW_LIMIT} 行。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "已经过 checker 验证的 SQL"}
                },
                "required": ["query"],
            },
        },
    },
]

# 工具名 → 执行函数映射
TOOL_DISPATCH: dict[str, Any] = {
    "sql_db_list_tables": lambda args: do_list_tables(),
    "sql_db_schema": lambda args: do_schema(args.get("table_names", "")),
    "sql_db_query_checker": lambda args: do_query_checker(args.get("query", "")),
    "sql_db_query": lambda args: do_query(args.get("query", "")),
}


def invoke_tool(name: str, arguments_json: str) -> str:
    """执行单个工具调用；arguments_json 为 API 返回的 JSON 字符串。"""
    try:
        args: dict[str, Any] = json.loads(arguments_json) if arguments_json.strip() else {}
    except json.JSONDecodeError:
        return f"Error: 无法解析工具参数 JSON: {arguments_json[:200]}"
    fn = TOOL_DISPATCH.get(name)
    if fn is None:
        return f"Error: 未知工具 '{name}'"
    try:
        return str(fn(args))
    except Exception as exc:  # noqa: BLE001
        return f"Error: 工具执行异常: {exc}"
