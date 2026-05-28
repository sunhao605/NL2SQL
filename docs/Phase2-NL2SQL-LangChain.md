# Phase 2 — LangChain NL2SQL 方案与实测接口（含修复方案）

> 基于 LangChain 官方文档（`user-docs-langchain` MCP）与 PackyAPI `deepseek-v4-pro` 实测。  
> 探测脚本：`backend/scripts/test_packy_nl2sql_probe.py`  
> 原始结果：`backend/data/packy_probe/nl2sql_probe.json`  
> 字段/SSE 总规范：[`Phase2-开发规范.md`](Phase2-开发规范.md)

---

## 1. LangChain 是否有「NL2SQL 组件」？

**没有**名为 `NL2SQLChain` 的独立包。官方实现方式为：

| 方案 | 文档 | 适用 |
|------|------|------|
| **SQL Agent** | [langchain/sql-agent](https://docs.langchain.com/oss/python/langchain/sql-agent) | 4 个 `@tool` + `create_agent` |
| **LangGraph SQL Agent** | [langgraph/sql-agent](https://docs.langchain.com/oss/python/langgraph/sql-agent) | 固定节点流程（先 list_tables 再 query） |
| **Skills SQL Assistant** | multi-agent/skills-sql-assistant | 大 Schema 按需加载 |

本项目演示库仅 3 张表，采用 **SQL Agent 四工具** 即可。

---

## 2. 四工具定义（实测入参 / 出参）

与官方教程一致，工具名与 JSON Schema 如下（来自 `tools_direct` 探测）。

### 2.1 `sql_db_list_tables`

| 项 | 值 |
|----|-----|
| **OpenAI `function.arguments`** | `"{}"`（空对象 JSON 字符串） |
| **LangChain `tool_calls[].args`** | `{}` |
| **返回** | `"products, customers, orders"` |

### 2.2 `sql_db_schema`

| 项 | 值 |
|----|-----|
| **arguments** | `{"table_names": "orders, products"}`（逗号分隔） |
| **返回** | 各表 `CREATE TABLE ...` + `/* 3 rows ... */` 样例 |

### 2.3 `sql_db_query_checker`

| 项 | 值 |
|----|-----|
| **arguments** | `{"query": "SELECT region, SUM(amount) ..."}` |
| **返回（当前桩实现）** | 原样返回 query 字符串；生产环境应再调一次 LLM |

### 2.4 `sql_db_query`

| 项 | 值 |
|----|-----|
| **arguments** | `{"query": "SELECT ..."}` |
| **返回** | Python 元组列表字符串，如 `"[('华东', 13796.0), ...]"` |
| **服务端校验** | 仅允许 `SELECT` / `WITH` 开头（见脚本内正则） |

### 2.5 OpenAI `tools[]` 注册格式

```json
{
  "type": "function",
  "function": {
    "name": "sql_db_query",
    "description": "执行只读 SQL（SELECT/WITH）...",
    "parameters": {
      "type": "object",
      "properties": { "query": { "type": "string", "title": "Query" } },
      "required": ["query"]
    }
  }
}
```

---

## 3. PackyAPI + OpenAI SDK 手动 Agent 循环（**推荐用于 Phase 2**）

`create_agent` 在 `deepseek-v4-pro` 上**第二轮即 400**（未回传 `reasoning_content`）。  
**OpenAI SDK 手写循环** 在同样模型上 **6 轮工具调用后成功**（见 `nl2sql_probe.json` → `openai_sql_agent`）。

### 3.1 请求体（每轮相同结构）

```http
POST https://www.packyapi.com/v1/chat/completions
```

```json
{
  "model": "deepseek-v4-pro",
  "messages": [
    { "role": "system", "content": "<SYSTEM_PROMPT>" },
    { "role": "user", "content": "<用户问题>" },
    { "role": "assistant", "content": "...", "reasoning_content": "...", "tool_calls": [...] },
    { "role": "tool", "tool_call_id": "call_00_...", "content": "<工具结果字符串>" }
  ],
  "tools": [ /* 见 §2.5 */ ],
  "tool_choice": "auto",
  "stream": false
}
```

### 3.2 助手轮 `finish_reason: "tool_calls"` 时 message 字段

实测（round 0，`sql_db_list_tables`）：

```json
{
  "role": "assistant",
  "content": "我来按照步骤处理：先列出数据库中的所有表。",
  "reasoning_content": "用户想知道各区域的订单总金额...",
  "tool_calls": [
    {
      "id": "call_00_camWPN5uhLM6B0nbjLHM0056",
      "type": "function",
      "index": 0,
      "function": {
        "name": "sql_db_list_tables",
        "arguments": "{}"
      }
    }
  ]
}
```

| 字段 | 规范 |
|------|------|
| `function.arguments` | **JSON 字符串**，需 `json.loads()` |
| `reasoning_content` | **下一请求必须原样带回** |
| `content` | 可有自然语言说明，与 tool_calls 并存 |

### 3.3 工具结果消息

```json
{
  "role": "tool",
  "tool_call_id": "call_00_camWPN5uhLM6B0nbjLHM0056",
  "content": "products, customers, orders"
}
```

### 3.4 实测调用顺序（标准问法）

问题：「各区域的订单总金额分别是多少？按金额从高到低排序，最多返回 5 条。」

| 轮次 | 工具 | arguments |
|------|------|-----------|
| 0 | `sql_db_list_tables` | `{}` |
| 1 | `sql_db_schema` | `{"table_names": "products, customers, orders"}` |
| 2 | `sql_db_schema` | `{"table_names": "orders"}` |
| 3 | `sql_db_query_checker` | `{"query": "SELECT region, SUM(amount) AS total_amount ..."}` |
| 4 | `sql_db_query` | 同上 query |
| 5 | — | `finish_reason: "stop"`，返回 Markdown 表格总结 |

最终 SQL（可写入 `messages.sql_text`）：

```sql
SELECT region, SUM(amount) AS total_amount
FROM orders
GROUP BY region
ORDER BY total_amount DESC
LIMIT 5
```

### 3.5 结束轮 `finish_reason: "stop"`

```json
{
  "role": "assistant",
  "content": "查询结果如下：\n\n## 各区域订单总金额...",
  "reasoning_content": "查询结果：\n- 华东：13796.00\n..."
}
```

**业务映射**：

| 上游字段 | 落库 / SSE |
|----------|------------|
| 第 4 轮 `sql_db_query` 的 `arguments.query` | `messages.sql_text` |
| 第 4 轮工具返回的元组字符串 | 解析为 `query_result_json` → `chart_spec` |
| 第 5 轮 `content` | `messages.content` |
| 第 5 轮 `reasoning_content` | `messages.reasoning_content` |

---

## 4. 问题根因与修复方案（**已解决**）

### 4.1 根因

| 失败路径 | 错误 | 原因 |
|----------|------|------|
| `create_agent.ainvoke` | 400 | LangGraph 内部把 `AIMessage` 序列化为 `{"role":"assistant","content":"..."}` 时**丢失** `reasoning_content` |
| `bind_tools` 二轮 | 400 | 同上；`AIMessage.additional_kwargs` 虽存了 `reasoning_content`，但 `ChatOpenAI._convert_message_to_dict` 不写入请求体 |
| `langchain_create_agent_stream` | `unhashable type: 'slice'` | LangGraph 版本与 `stream_mode` 参数不兼容（次要问题） |

### 4.2 解决方案：绕开 LangChain 消息序列化

**核心思路**：用 OpenAI SDK 直接管理 `messages[]`，把 API 返回的完整 message dict（含 `reasoning_content`）原样存入列表后回传，不经过任何 LangChain 消息抽象层。

**实现位置**：

```
backend/app/llm/
├── sql_tools.py        # 4 个 SQL 工具 + TOOL_SPECS + invoke_tool
└── nl2sql_agent.py     # OpenAI SDK 工具循环 + SSE 事件 + reasoning 回传
```

### 4.3 关键代码：`_make_assistant_msg`

```python
def _make_assistant_msg(msg: Any) -> dict[str, Any]:
    """把 API 返回的 message 对象转成可回传的 dict，保留 reasoning_content。"""
    item = {"role": "assistant", "content": getattr(msg, "content", "") or ""}
    rc = getattr(msg, "reasoning_content", None)
    if rc:
        item["reasoning_content"] = rc          # ← 核心：不丢弃
    tool_calls = getattr(msg, "tool_calls", None)
    if tool_calls:
        item["tool_calls"] = [...]              # 序列化工具调用
    return item
```

之后每轮都把这个 dict 追加回 `messages`，PackyAPI 400 问题消失。

### 4.4 实测结果（修复后 `deepseek-v4-pro`）

```
ainvoke Q: 各区域的订单总金额...
  SQL  : SELECT region, SUM(amount) AS total_amount FROM orders GROUP BY region ORDER BY total_amount DESC LIMIT 5
  rows : [['华东', 13796.0], ['华北', 5999.0], ['华南', 1283.0]]
  ans  : ## 📊 各区域订单总金额排名 | 华东 ¥13,796 | 华北 ¥5,999 | 华南 ¥1,283 ...

ainvoke Q: 共有多少个产品？
  SQL  : SELECT COUNT(*) AS total FROM products
  rows : [[3]]
  ans  : 数据库中一共有 3 个产品 ...

stream  : StatusEvent → ReasoningEvent → StatusEvent(sql) → SqlEvent → StatusEvent(query) → StatusEvent(chart) → TokenEvent → DoneEvent
```

---

## 5. `NL2SQLAgent` 公开接口

### 5.1 流式（SSE 场景）

```python
from app.llm import run_nl2sql, DoneEvent, SqlEvent, StatusEvent

async for event in run_nl2sql(question, history=api_history):
    if isinstance(event, StatusEvent):
        yield sse("status", {"phase": event.phase})
    elif isinstance(event, ReasoningEvent):
        yield sse("reasoning", {"content": event.content})
    elif isinstance(event, TokenEvent):
        yield sse("token", {"content": event.content})
    elif isinstance(event, SqlEvent):
        yield sse("sql", {"sql": event.sql})
    elif isinstance(event, DoneEvent):
        yield sse("done", {
            "content": event.content,
            "reasoning_content": event.reasoning_content,
            "sql": event.sql,
            "rows": event.rows,
            "chart_spec": event.chart_spec,
        })
    elif isinstance(event, ErrorEvent):
        yield sse("error", {"message": event.message})
```

### 5.2 非流式（测试 / 批处理场景）

```python
from app.llm import ainvoke_nl2sql, NL2SQLResult

result: NL2SQLResult = await ainvoke_nl2sql(question, history=api_history)
# result.content / result.sql / result.rows / result.chart_spec
```

### 5.3 多轮传参

`history` 为已有对话轮次的 API dict 列表，格式同 Phase2-开发规范 §5.2（含 `reasoning_content`）：

```python
history = [
    {"role": "user", "content": "上一条问题"},
    {
        "role": "assistant",
        "content": "上一条回答",
        "reasoning_content": "...",   # 必填
    },
]
result = await ainvoke_nl2sql("追问问题", history=history)
```

---

## 6. LangChain `create_agent` 接口（实测结论，仅参考）

### 4.1 创建

```python
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(model="deepseek-v4-pro", api_key=..., base_url="https://www.packyapi.com/v1")
agent = create_agent(llm, tools, system_prompt=SYSTEM_PROMPT)
# agent 类型: CompiledStateGraph
```

### 4.2 调用入参

```python
result = await agent.ainvoke({
    "messages": [HumanMessage(content="各区域的订单总金额...")]
})
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `messages` | `list[AnyMessage \| dict]` | **唯一必填**输入（`AgentState`） |

### 4.3 调用出参（设计态；当前 PackyAPI 未跑通）

```python
{
  "messages": [HumanMessage, AIMessage, ToolMessage, ...],  # 完整轨迹
  "structured_response": ...  # 仅当配置 response_format 时
}
```

### 4.4 实测错误（`deepseek-v4-pro`）

```
Error code: 400 - The `reasoning_content` in the thinking mode must be passed back to the API.
```

**原因**：LangGraph Agent 在工具轮之间用 LangChain `AIMessage` 回传历史，**未保留** PackyAPI 的 `reasoning_content`。

**Phase 2 决策**：问数主路径使用 **§3 OpenAI SDK 循环**；`create_agent` 待封装 `reasoning_content` 适配后再启用。

### 4.5 流式 `astream`

```python
async for chunk in agent.astream(
    {"messages": [HumanMessage(content=...)]},
    stream_mode="updates",
):
    ...
```

当前同样受 `reasoning_content` 限制；且 `ChatOpenAI.astream` 的 `chunk.content` 常为空（见 `deepseek_v4_probe.json`）。  
**流式问数**：用 OpenAI SDK `stream=True` 解析 `delta.reasoning_content` / `delta.content`（见 Phase2-开发规范 §3）。

---

## 5. LangChain `bind_tools` 与 OpenAI 字段差异

单轮 `bind_tools` 成功触发 `sql_db_list_tables`，`AIMessage` 结构：

| 字段 | 实测值 |
|------|--------|
| `content` | `""`（常为空） |
| `tool_calls` | `[{"name": "sql_db_list_tables", "args": {}, "id": "call_00_...", "type": "tool_call"}]` |
| `additional_kwargs` | 仅 `refusal`，**无** `reasoning_content` |

第二轮 `ainvoke`（带 `ToolMessage`）→ **400**，与 `deepseek_v4_probe.json` 中 `langchain_tools` 一致。

| 对比项 | OpenAI API message | LangChain AIMessage |
|--------|-------------------|---------------------|
| 工具名 | `tool_calls[].function.name` | `tool_calls[].name` |
| 参数 | `function.arguments`（JSON 字符串） | `tool_calls[].args`（已解析 dict） |
| 思考 | `reasoning_content` 顶层字段 | 应在 `additional_kwargs["reasoning_content"]`，实测常丢失 |

---

## 6. 与 PRD / SSE 的对接建议

```mermaid
sequenceDiagram
    participant FE as 前端
    participant API as /api/chat/stream
    participant LLM as PackyAPI
    participant DB as business.db

    FE->>API: POST message
    loop OpenAI SDK 工具循环
        API->>LLM: messages + tools
        LLM-->>API: tool_calls + reasoning_content
        API-->>FE: SSE status/sql/reasoning
        API->>DB: sql_db_query（校验后）
        API->>LLM: tool 结果 + 完整 history
    end
    LLM-->>API: content 总结
    API-->>FE: SSE token + done
```

| SSE `event` | 触发时机 |
|-------------|----------|
| `status` | `phase: sql`（checker/query 前）、`query`（执行后）、`chart` |
| `reasoning` | 每轮 `delta.reasoning_content` |
| `token` | 最终轮 `delta.content` |
| `sql` | 捕获 `sql_db_query` 的 `arguments.query` |
| `done` | `content`, `reasoning_content`, `sql`, `rows`, `chart_spec` |

---

## 8. 验收命令

```bash
cd backend
source .venv/bin/activate
python scripts/seed_demo_business_db.py
export OPENAI_API_KEY='...'   # 或配置 backend/.env

# 基础探测（OpenAI SDK 手工循环 — 参考/历史用）
python scripts/test_packy_nl2sql_probe.py

# NL2SQL Agent 集成测试（推荐，验证修复后新模块）
python scripts/test_nl2sql_agent.py
```

| 检查项 | 通过标准 |
|--------|----------|
| 工具直连 | `query_checker_dml` 含 `Error:`；`query_result` 含华东/华北/华南 |
| ainvoke 区域问题 | `sql` 包含 `GROUP BY region`，`rows[0]` 为 `['华东', 13796.0]` |
| ainvoke 简单问题 | `sql` 含 `COUNT`，`rows` = `[[3]]` |
| 流式事件 | 事件序列含 `StatusEvent(sql)` → `SqlEvent` → `DoneEvent` |
| 多轮 400 | 不再出现（`_make_assistant_msg` 回传 `reasoning_content`） |

---

## 9. 修订记录

| 版本 | 日期 | 说明 |
|------|------|------|
| v1.0 | 2026-05-28 | 首版：LangChain 文档调研 + `nl2sql_probe.json` 实测 |
| v1.1 | 2026-05-28 | 修复 `reasoning_content` 多轮 400；新增 `sql_tools.py` / `nl2sql_agent.py` / `test_nl2sql_agent.py` |
