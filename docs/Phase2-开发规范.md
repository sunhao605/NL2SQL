# Phase 2 开发规范

> 本文档为 Phase 2（后端接口）的**强制性字段与 I/O 约定**，基于 PackyAPI + `deepseek-v4-pro` 实测。  
> 探测脚本：`backend/scripts/test_packy_deepseek_v4.py`（基础）、`test_packy_nl2sql_probe.py`（NL2SQL）、`test_nl2sql_agent.py`（Agent 集成）。  
> 原始结果：`backend/data/packy_probe/` 目录。  
> 开发 `/api/chat/stream`、NL2SQL Agent、消息持久化时**必须遵守**，否则会出现流式无内容、多轮 400、工具调用失败等问题。

---

## 1. 模型与网关配置

| 配置项 | 规范值 | 说明 |
|--------|--------|------|
| `OPENAI_BASE_URL` | `https://www.packyapi.com/v1` | PackyAPI OpenAI 兼容根路径（含 `/v1`） |
| 默认对话模型 | `deepseek-v4-pro` | **不要用** `deepseek-v4`（当前分组 `deepseek-officially` 返回 503 `model_not_found`） |
| 轻量模型 | `deepseek-v4-flash` | 简单对话、低延迟场景 |
| 普通对话 SDK | `langchain_openai.ChatOpenAI` | `base_url` + `api_key` 指向 PackyAPI；用于无工具调用的单轮/多轮对话 |
| NL2SQL SDK | `openai.AsyncOpenAI` | 工具调用多轮必须用原生 SDK，原因见 §4.4 |

### 1.1 普通对话实例化（`app/llm/packy_client.py`）

```python
from langchain_openai import ChatOpenAI

ChatOpenAI(
    model="deepseek-v4-pro",
    api_key=settings.openai_api_key,
    base_url=settings.openai_base_url,  # https://www.packyapi.com/v1
    temperature=0.2,
    streaming=True,
)
```

### 1.2 NL2SQL Agent 实例化（`app/llm/nl2sql_agent.py`）

```python
from openai import AsyncOpenAI

AsyncOpenAI(
    api_key=settings.openai_api_key,
    base_url=settings.openai_base_url,
)
```

两个模块共用同一份 `settings`，`.env` 无需额外配置。

---

## 2. 非流式 Chat Completions — `message` 字段规范

### 2.1 上游返回字段（OpenAI SDK / PackyAPI）

`choices[0].message` 实测包含：

| 字段 | 类型 | Phase 2 处理 |
|------|------|----------------|
| `role` | string | 固定 `assistant` |
| `content` | string \| null | **最终对用户可见的回答**，落库 `messages.content` |
| `reasoning_content` | string \| null | **思考过程**（thinking 模式）；落库 `messages.reasoning_content`；**回传 API 时必填**（见 §5） |
| `tool_calls` | array \| null | 函数调用；见 §4 |
| `function_call` | object \| null | 旧版字段，本项目中用 `tool_calls` |
| `refusal` | any | 忽略，除非做安全审计 |
| `annotations` / `audio` | any | 忽略 |

### 2.2 后端持久化（`app.db` / `messages` 表）

| DB 字段 | 来源 | 必填 |
|---------|------|------|
| `content` | `message.content` | 助手消息建议有（工具调用中间轮可能仅有 `tool_calls`） |
| `reasoning_content` | `message.reasoning_content` | 有则存，无则 `NULL` |
| `sql_text` | 业务生成 | NL2SQL 链路写入 |
| `chart_spec_json` | 业务生成 | 可视化链路写入 |
| `tool_calls_json` | 序列化 `tool_calls` | 若启用工具调用则存 |

---

## 3. 流式输出 — `delta` 字段与 SSE 映射

### 3.1 上游 `choices[0].delta` 实测字段

```
content, reasoning_content, role, tool_calls, function_call, refusal
```

**重要**：`deepseek-v4-pro` 流式常**先输出 `reasoning_content`，后输出 `content`**。仅监听 `content` 会导致前端长时间无字。

### 3.2 后端解析规则

```python
delta = chunk.choices[0].delta

# 思考阶段
if getattr(delta, "reasoning_content", None):
    emit_sse("reasoning", {"content": delta.reasoning_content})

# 回答正文
if getattr(delta, "content", None):
    emit_sse("token", {"content": delta.content})

# 流式工具调用（若出现）
if getattr(delta, "tool_calls", None):
    emit_sse("tool_call_delta", {"tool_calls": serialize(delta.tool_calls)})
```

### 3.3 本项目 SSE 事件规范（`POST /api/chat/stream`）

| SSE `event` | `data` 字段 | 来源 | 前端处理 |
|-------------|-------------|------|----------|
| `status` | `{ "phase": "sql" \| "query" \| "chart" \| "streaming" }` | 业务状态机 | 展示阶段提示 |
| `reasoning` | `{ "content": "<增量>" }` | `delta.reasoning_content` | 可选：折叠「思考过程」区 |
| `token` | `{ "content": "<增量>" }` | `delta.content` | 追加助手正文 |
| `sql` | `{ "sql": "..." }` | NL2SQL 完成 | 折叠 SQL 块 |
| `done` | `{ "content", "reasoning_content", "sql", "rows", "chart_spec", "model" }` | 汇总 | 落库 + 刷新图表 |
| `error` | `{ "message": "..." }` | 异常 | Toast / 文案 |

### 3.4 LangChain `astream` 注意

- `AIMessageChunk.content` **可能长期为空**，而思考在 `reasoning_content`。
- Phase 2 **推荐**：问数主流式路径使用 **OpenAI SDK 原生流**（或 LangChain 底层 `client.chat.completions.create(stream=True)`），**不要**仅依赖 `ChatOpenAI.astream()` 的 `chunk.content`。
- 若坚持用 LangChain，需从 `chunk.additional_kwargs` / 原始 chunk 提取 `reasoning_content`（实测默认映射为空，需自行扩展）。

---

## 4. 函数调用（Tool Calls）字段规范

### 4.1 非流式 `tool_calls[]` 结构

```json
{
  "id": "call_00_nP4ANsaxZylFgOILGacC6266",
  "type": "function",
  "index": 0,
  "function": {
    "name": "get_weather",
    "arguments": "{\"city\": \"北京\"}"
  }
}
```

| 字段 | 规范 |
|------|------|
| `id` | 非空字符串；执行工具后作为 `tool` 消息的 `tool_call_id` 回传 |
| `type` | 固定 `"function"` |
| `function.name` | 与工具定义 `name` 一致 |
| `function.arguments` | **JSON 字符串**（非对象）；后端必须 `json.loads()` 后再传参 |
| `finish_reason` | 为 `"tool_calls"` 时表示需走工具执行分支 |

### 4.2 工具执行后的消息序列（回传 API）

```text
user      → { role, content }
assistant → { role, content?, reasoning_content?, tool_calls? }   # 来自模型
tool      → { role: "tool", tool_call_id, content }               # 工具结果
assistant → { role, content }                                     # 最终回答
```

### 4.3 NL2SQL 四工具规范（`app/llm/sql_tools.py` 已实现）

#### 工具列表与 `function.arguments` 实测值

| 工具名 | arguments JSON 字符串 | 返回值类型 |
|--------|----------------------|-----------|
| `sql_db_list_tables` | `"{}"` | 逗号分隔表名，如 `"customers, orders, products"` |
| `sql_db_schema` | `"{\"table_names\": \"orders, products\"}"` | 各表 DDL + 3 行样例，纯文本 |
| `sql_db_query_checker` | `"{\"query\": \"SELECT region, SUM(amount) ...\"}"` | 原 SQL（无误）或 `"Error: ..."` |
| `sql_db_query` | `"{\"query\": \"SELECT region, SUM(amount) ...\"}"` | Python 元组列表字符串，如 `"[('华东', 13796.0), ...]"` 或 `"Error: ..."` |

#### OpenAI `tools[]` 注册格式示例

```json
{
  "type": "function",
  "function": {
    "name": "sql_db_query",
    "description": "执行只读 SQL（SELECT / WITH），返回结果字符串。最多返回 50 行。",
    "parameters": {
      "type": "object",
      "properties": {
        "query": { "type": "string", "description": "已经过 checker 验证的 SQL" }
      },
      "required": ["query"]
    }
  }
}
```

> `sql_db_list_tables` 的 `parameters` 为 `{"type": "object", "properties": {}, "required": []}`（无参数）。

#### 安全规则（`sql_db_query` 内部强制执行）

- 仅允许 `SELECT` / `WITH` 开头（正则白名单）
- 禁止多语句（分号后不能再有可执行语句）
- 最多返回 `ROW_LIMIT = 50` 行
- `arguments` 为 JSON 字符串，后端必须 `json.loads()` 后再取参数值

#### 实测调用顺序（标准区域聚合问题）

| 轮次 | 工具 | `function.arguments` |
|------|------|----------------------|
| 0 | `sql_db_list_tables` | `{}` |
| 1 | `sql_db_schema` | `{"table_names": "products, customers, orders"}` |
| 2 | `sql_db_schema` | `{"table_names": "orders"}` |
| 3 | `sql_db_query_checker` | `{"query": "SELECT region, SUM(amount) AS total_amount FROM orders GROUP BY region ORDER BY total_amount DESC LIMIT 5"}` |
| 4 | `sql_db_query` | 同上 query |
| 5 | — | `finish_reason: stop`，输出 Markdown 表格总结 |

### 4.4 LangChain `create_agent` 不可用于 NL2SQL（重要）

`deepseek-v4-pro` 是 thinking 模式，每轮工具调用后返回的 `reasoning_content` **必须在下一轮请求中原样回传**。LangChain `create_agent` / `bind_tools` 在序列化 `AIMessage` 时丢弃该字段，导致第二轮即 400：

```
Error code: 400 - The `reasoning_content` in the thinking mode must be passed back to the API.
```

**修复方案**：`app/llm/nl2sql_agent.py` 中的 `_make_assistant_msg()` 用 OpenAI SDK 原生 `message` 对象直接转 dict，保留 `reasoning_content`：

```python
def _make_assistant_msg(msg) -> dict:
    item = {"role": "assistant", "content": getattr(msg, "content", "") or ""}
    if rc := getattr(msg, "reasoning_content", None):
        item["reasoning_content"] = rc   # 不丢弃，原样回传
    if msg.tool_calls:
        item["tool_calls"] = [...]
    return item
```

此函数已在 `deepseek-v4-pro` 上验证：6 轮工具调用全部成功，无 400。

---

## 5. 多轮对话 — 回传 PackyAPI 的 messages 规范

### 5.1 必须遵守（否则 400）

对 `deepseek-v4-pro` **thinking 模式**：

> **`reasoning_content` 必须在后续请求中原样带回。**

错误示例（会触发 `invalid_request_error`）：

```python
# ❌ 只传 content，丢失 reasoning_content
{"role": "assistant", "content": "好的，我来帮您查询..."}
```

正确示例：

```python
# ✅ 与上游返回一致
{
  "role": "assistant",
  "content": "好的，我来帮您查询北京今天的天气。",
  "reasoning_content": "用户想知道北京今天的天气。我需要使用get_weather工具..."
}
```

### 5.2 构建 history 的算法（Phase 2 统一封装）

```python
def to_api_messages(db_messages: list[Message]) -> list[dict]:
    out = []
    for m in db_messages:
        if m.role == "user":
            out.append({"role": "user", "content": m.content})
        elif m.role == "assistant":
            item = {"role": "assistant", "content": m.content or ""}
            if m.reasoning_content:
                item["reasoning_content"] = m.reasoning_content
            if m.tool_calls_json:
                item["tool_calls"] = json.loads(m.tool_calls_json)
            out.append(item)
        elif m.role == "tool":
            out.append({
                "role": "tool",
                "tool_call_id": m.tool_call_id,
                "content": m.content,
            })
    return out
```

### 5.3 禁止回传字段

| 禁止 | 原因 |
|------|------|
| 仅传 `reasoning_content` 不传 `content`（首轮助手有 content 时） | 部分客户端校验失败 |
| 传 UI 专用字段（`sql_text`、`chart_spec`）给 LLM | 污染上下文、超长 |
| 传已删除/篡改的 `reasoning_content` | API 校验失败 |

---

## 6. LLM 封装层实现状态（Phase 2 已完成）

### 6.1 文件结构

```
backend/app/llm/
├── __init__.py          # 统一导出
├── packy_client.py      # LangChain ChatOpenAI，普通对话（ainvoke / astream）
├── sql_tools.py         # 4 个 SQL 工具函数 + TOOL_SPECS + invoke_tool
└── nl2sql_agent.py      # OpenAI SDK 工具循环 + SSE 事件产生器
```

### 6.2 已实现接口

| 函数 / 类 | 模块 | 说明 |
|-----------|------|------|
| `PackyLangChainClient.ainvoke()` | `packy_client` | LangChain 非流式对话 |
| `PackyLangChainClient.astream()` | `packy_client` | LangChain 流式对话（`content` 增量） |
| `run_nl2sql(question, history)` | `nl2sql_agent` | 异步生成器，产生 SSE 事件序列 |
| `ainvoke_nl2sql(question, history)` | `nl2sql_agent` | 非流式封装，返回 `NL2SQLResult` |
| `TOOL_SPECS` | `sql_tools` | OpenAI `tools[]` 格式的工具定义列表 |
| `invoke_tool(name, arguments_json)` | `sql_tools` | 执行单个工具；`arguments_json` 为 JSON 字符串 |

### 6.3 SSE 事件数据类（`run_nl2sql` 产生）

| 事件类 | 字段 | 对应 SSE `event` |
|--------|------|-----------------|
| `StatusEvent` | `phase: str` | `status` |
| `ReasoningEvent` | `content: str` | `reasoning` |
| `TokenEvent` | `content: str` | `token` |
| `SqlEvent` | `sql: str` | `sql` |
| `DoneEvent` | `content, reasoning_content, sql, rows, chart_spec, model` | `done` |
| `ErrorEvent` | `message: str` | `error` |

### 6.4 `NL2SQLResult` 字段（`ainvoke_nl2sql` 返回）

| 字段 | 类型 | 来源 |
|------|------|------|
| `content` | `str` | 最终轮 `message.content`，落库 + 显示 |
| `reasoning_content` | `str` | 最终轮 `message.reasoning_content`，落库 |
| `sql` | `str` | `sql_db_query` 工具的 `arguments.query`，落库 `sql_text` |
| `rows` | `list` | `sql_db_query` 结果解析，用于生成 `chart_spec` |
| `chart_spec` | `dict \| None` | 自动推断，传给前端 ECharts |
| `model` | `str` | 实际使用的模型名 |

---

## 7. 环境变量（与 `.env.example` 对齐）

```bash
OPENAI_API_KEY=            # PackyAPI 密钥，勿提交 Git
OPENAI_BASE_URL=https://www.packyapi.com/v1
DEFAULT_MODEL=deepseek-v4-pro
CHAT_MODEL=deepseek-v4-pro
FLASH_MODEL=deepseek-v4-flash
```

---

## 8. 验收自检（Phase 2 合并前必跑）

```bash
cd backend
source .venv/bin/activate
cp .env.example .env          # 首次，填入 OPENAI_API_KEY
export OPENAI_API_KEY='...'   # 或直接写入 .env

# 基础模型探测
python scripts/test_packy_deepseek_v4.py

# 演示库 + NL2SQL 历史探测
python scripts/seed_demo_business_db.py
python scripts/test_packy_nl2sql_probe.py

# NL2SQL Agent 集成测试（最终验证）
python scripts/test_nl2sql_agent.py

# 单元测试
pytest tests/ -q
```

| 检查项 | 通过标准 |
|--------|----------|
| 模型可用 | 日志出现 `使用模型: deepseek-v4-pro` |
| 流式 delta | `delta_keys` 含 `reasoning_content` 与 `content` |
| 工具调用 | `tool_calls[].function.arguments` 可 `json.loads` |
| 多轮回传（旧 SDK 循环） | `nl2sql_probe.json` → `openai_sql_agent` 末轮 `finish_reason: stop` |
| NL2SQL Agent 区域聚合 | `nl2sql_agent_probe.json` → `ainvoke.rows[0]` = `['华东', 13796.0]` |
| NL2SQL Agent 简单计数 | `ainvoke` 第二条 `sql` 含 `COUNT`，`rows` = `[[3]]` |
| 流式事件顺序 | `stream` 含 `StatusEvent(sql)` → `SqlEvent` → `DoneEvent` |
| DML 拦截 | `query_checker_dml` 返回 `"Error: 仅允许 SELECT / WITH 查询"` |
| SSE 契约 | `/api/chat/stream` 能发出 `reasoning` + `token` + `done` |

---

## 9. 修订记录

| 版本 | 日期 | 说明 |
|------|------|------|
| v1.0 | 2026-05-28 | 基于 `test_packy_deepseek_v4.py` 探测结果首版 |
| v1.1 | 2026-05-28 | 增加 NL2SQL 探测脚本与 [`Phase2-NL2SQL-LangChain.md`](Phase2-NL2SQL-LangChain.md) |
| v1.2 | 2026-05-28 | §1 补充双 SDK 说明；§4.3 实测工具参数表；§4.4 LangChain 失败根因与修复；§6 替换 TODO 为已实现接口清单；§8 补充全套验收脚本与通过标准 |
