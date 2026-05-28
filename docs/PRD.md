# 智能问数平台 — 产品需求文档（PRD）

| 项目 | 内容 |
|------|------|
| 产品名称 | 智能问数平台 |
| 文档版本 | v1.2 |
| 创建日期 | 2026-05-27 |
| 文档状态 | 待评审 |
| 关联文档 | 系统模块规划（`.cursor/plans/智能问数系统规划_3e29a136.plan.md`） |

---

## 1. 产品概述

### 1.1 背景

业务人员分析数据时，通常需要掌握 SQL 与 BI 工具，门槛高、周期长。本产品通过大模型将**自然语言**转为 **SQL**，自动查询数据库，并在界面中**实时展示图表**，降低数据分析门槛。

### 1.2 产品定位

面向单用户、本地/内网部署的**智能数据分析助手**：以对话方式提问，系统自动查库、解读结果并可视化。

### 1.3 产品愿景（首期）

用户用中文提问 → 系统生成并执行安全 SQL → 返回文字结论 + 右侧图表，且支持多轮对话与历史会话回溯。

### 1.4 首期范围说明

| 在范围内 | 不在范围内（后续版本） |
|----------|------------------------|
| PackyAPI + DeepSeek 大模型接入 | 多用户注册登录、权限体系 |
| 自然语言 → SQL → 查询 SQLite | 用户上传/导入自有数据库 |
| 内置演示业务库（订单/产品/客户） | MySQL / PostgreSQL 等外部数据源 |
| 会话管理与上下文记忆 | 多用户注册、行级数据权限、审计日志 |
| React 三栏 UI + 图表展示 | 报表导出、邮件订阅、定时任务 |
| 简单登录（单用户用户名/密码 + JWT） | OAuth、RBAC、多租户 |

---

## 2. 目标用户与使用场景

### 2.1 目标用户

- **主要用户**：业务分析师、运营、产品经理等不具备 SQL 技能但需要看数据的人。
- **次要用户**：开发者/数据工程师，用于演示 NL2SQL 与可视化链路。

### 2.2 典型场景

| 编号 | 场景 | 用户行为 | 期望结果 |
|------|------|----------|----------|
| S1 | 首次使用 | 打开系统，新建会话 | 看到空对话区与演示数据说明 |
| S2 | 简单统计 | 输入「各区域销售额是多少」 | 生成 SQL、返回表格数据、右侧柱状图 |
| S3 | 多轮追问 | 在 S2 后问「只要华东的」 | 结合上文生成新 SQL，图表更新 |
| S4 | 趋势分析 | 输入「最近 6 个月订单金额趋势」 | 折线图展示时间序列 |
| S5 | 会话管理 | 切换/重命名/删除历史会话 | 左侧列表更新，历史消息与图表可恢复 |
| S6 | 非数据问题 | 输入「你好」 | 友好回复，不执行 SQL |
| S7 | 模糊问题 | 输入「看看销售情况」 | 引导补充维度或时间范围 |

---

## 3. 产品目标与成功指标

### 3.1 业务目标

1. 用户无需手写 SQL 即可完成常见聚合、筛选、排序类查询。
2. 查询结果以图表形式直观呈现，减少反复导出 Excel。
3. 对话历史可保存，支持连续分析任务。

### 3.2 成功指标（首期可量化）

| 指标 | 目标值 | 说明 |
|------|--------|------|
| NL2SQL 准确率 | ≥ 80% | 针对演示库 20 条标准问法人工评测 |
| 端到端响应时间 | P95 ≤ 15s | 含 LLM + SQL 执行 + 图表生成 |
| SQL 执行成功率 | ≥ 90% | 含自动修复重试后 |
| 会话恢复完整性 | 100% | 刷新页面后会话、消息、最近图表可还原 |
| 系统可用性 | 本地单实例稳定运行 | 无崩溃、无 Key 硬编码泄露 |

---

## 4. 功能需求

### 4.1 功能结构总览

```mermaid
flowchart TB
    subgraph core [核心能力]
        LLM[大模型接入]
        NL2SQL[自然语言转SQL]
        Query[数据库查询]
        Viz[结果可视化]
    end
    subgraph support [支撑能力]
        Session[会话管理]
        Memory[上下文记忆]
        Safety[SQL安全校验]
    end
    LLM --> NL2SQL
    NL2SQL --> Safety
    Safety --> Query
    Query --> Viz
    Session --> Memory
    Memory --> NL2SQL
```

### 4.2 大模型接入（F-LLM）

| 需求 ID | 需求描述 | 优先级 |
|---------|----------|--------|
| F-LLM-01 | 通过 [PackyAPI](https://www.packyapi.com) OpenAI 兼容接口调用 DeepSeek 模型 | P0 |
| F-LLM-02 | API Key 仅通过环境变量配置，不得写入代码仓库 | P0 |
| F-LLM-03 | 默认使用 `deepseek-v4-pro` 处理 SQL 生成与结果解读 | P0 |
| F-LLM-04 | 支持流式输出至前端中间问答区 | P0 |
| F-LLM-05 | LLM 调用失败时展示可读错误（如 Key 未配置、余额不足） | P1 |

### 4.3 自然语言转 SQL（F-NL2SQL）

| 需求 ID | 需求描述 | 优先级 |
|---------|----------|--------|
| F-SQL-01 | 根据用户自然语言、数据库 Schema、对话历史生成 SQLite 方言 SQL | P0 |
| F-SQL-02 | 仅允许 `SELECT` / `WITH` 只读查询 | P0 |
| F-SQL-03 | 禁止 `INSERT/UPDATE/DELETE/DROP/ATTACH` 及多语句执行 | P0 |
| F-SQL-04 | 表名必须在当前 Schema 白名单内 | P0 |
| F-SQL-05 | SQL 执行失败时，将错误反馈给模型自动修复，最多重试 2 次 | P1 |
| F-SQL-06 | 查询超时 5 秒、结果行数上限 500 行 | P0 |
| F-SQL-07 | 助手回复中可折叠展示本次生成的 SQL | P1 |
| F-SQL-08 | 识别纯闲聊意图，不触发查库 | P1 |
| F-SQL-09 | 识别信息不足问题，向用户发起澄清（如缺时间范围） | P2 |

### 4.4 数据库与演示数据（F-DB）

| 需求 ID | 需求描述 | 优先级 |
|---------|----------|--------|
| F-DB-01 | 业务数据存储于独立 SQLite 文件 `business.db` | P0 |
| F-DB-02 | 首期内置演示表：`products`、`orders`、`customers` | P0 |
| F-DB-03 | 应用首次启动时自动初始化 Schema 并灌入演示数据 | P0 |
| F-DB-04 | 提供 Schema 自省能力（表结构 + 每表 2–3 行样例）供模型使用 | P0 |
| F-DB-05 | 会话与消息元数据存储于 `app.db`，与业务库分离 | P0 |

### 4.5 会话与上下文记忆（F-Session）

| 需求 ID | 需求描述 | 优先级 |
|---------|----------|--------|
| F-SES-01 | 支持创建、列表展示、切换、重命名、删除会话 | P0 |
| F-SES-02 | 每条消息记录角色（user/assistant）、文本内容、时间戳 | P0 |
| F-SES-03 | 助手消息额外持久化：`sql_text`、`query_result_json`、`chart_spec_json` | P0 |
| F-SES-04 | 多轮对话加载最近 N 条历史（可配置，默认 20 条）作为模型上下文 | P0 |
| F-SES-05 | 切换会话后，中间区展示对应历史，右侧展示该会话最后一次有效图表 | P1 |
| F-SES-06 | 新会话默认标题为「新对话」，首条用户消息后可自动摘要为标题 | P2 |

### 4.6 可视化（F-Viz）

| 需求 ID | 需求描述 | 优先级 |
|---------|----------|--------|
| F-VIZ-01 | 查询完成后，右侧面板实时渲染图表 | P0 |
| F-VIZ-02 | 支持图表类型：柱状图、折线图、饼图、散点图、表格降级 | P0 |
| F-VIZ-03 | 后端输出统一 `chart_spec` JSON，前端按类型映射 ECharts 配置 | P0 |
| F-VIZ-04 | 无查询结果或无法图表化时，展示 Empty 或表格视图 | P1 |
| F-VIZ-05 | 图表标题、坐标轴字段由后端/模型指定，前端不二次推断 | P1 |
| F-VIZ-06 | 图表区域随窗口自适应 resize | P2 |

### 4.8 登录认证（F-Auth）

| 需求 ID | 需求描述 | 优先级 |
|---------|----------|--------|
| F-AUTH-01 | 提供登录页（用户名 + 密码） | P0 |
| F-AUTH-02 | 后端 `POST /api/auth/login` 校验固定单用户凭证并返回 JWT | P0 |
| F-AUTH-03 | 未登录访问主界面时跳转登录页；Token 存 localStorage | P0 |
| F-AUTH-04 | 业务 API 需携带 `Authorization: Bearer <token>` | P0 |
| F-AUTH-05 | 登录失败展示明确错误，不泄露内部信息 | P1 |

### 4.9 前端界面（F-UI）

| 需求 ID | 需求描述 | 优先级 |
|---------|----------|--------|
| F-UI-01 | 三栏布局：左 260px 会话栏 / 中 问答区 / 右 380px 图表区 | P0 |
| F-UI-02 | 左侧：新建会话按钮 + 会话列表（按最近更新时间排序） | P0 |
| F-UI-03 | 中间：消息气泡、流式打字效果、输入框、发送按钮 | P0 |
| F-UI-04 | 中间：展示处理阶段状态（生成 SQL / 查询中 / 生成图表） | P1 |
| F-UI-05 | 右侧：当前会话最新 `chart_spec` 对应图表 | P0 |
| F-UI-06 | 响应式：宽度不足时优先保证中间问答区，图表区可折叠 | P2 |

---

## 5. 非功能需求

### 5.1 性能

- 单次问答端到端 P95 ≤ 15 秒（依赖 PackyAPI 网络）。
- 前端流式首 token 可见时间 ≤ 3 秒（正常网络下）。
- 前端列表与历史消息加载 ≤ 1 秒（本地 SQLite）。

### 5.2 安全

- API Key 仅存 `backend/.env`，加入 `.gitignore`。
- SQL 静态校验 + 表白名单 + 只读限制。
- 错误信息对用户友好，不暴露服务器堆栈与内部路径。
- 建议用户在 PackyAPI 控制台定期轮换 Key。

### 5.3 可用性与兼容性

- 支持 macOS / Windows / Linux 本地开发运行。
- 浏览器：Chrome、Edge、Safari 最新两个大版本。
- 后端 Python 3.11+，前端 Node 18+。

### 5.4 可维护性

- Monorepo 结构：`backend/` + `frontend/` + `docs/`。
- 提供 README：环境配置、启动命令、演示问法示例。
- 后端 OpenAPI 文档（FastAPI `/docs`）。

---

## 6. 信息架构与界面说明

### 6.1 页面结构（单页应用）

```
┌─────────────────────────────────────────────────────────────┐
│  Header: 产品名「智能问数平台」                    [可选: 设置] │
├──────────┬──────────────────────────────┬─────────────────┤
│ 会话列表  │  问答区域                     │  可视化区域      │
│          │  - 消息流（用户/助手）         │  - 图表标题      │
│ [+ 新建] │  - SQL 折叠块（助手消息）      │  - ECharts 画布  │
│          │  - 状态条                     │  - 空状态提示    │
│ 会话项…  │  - 输入框 + 发送               │                  │
└──────────┴──────────────────────────────┴─────────────────┘
```

### 6.2 关键交互流程

```mermaid
sequenceDiagram
    participant U as User
    participant L as LeftSidebar
    participant C as ChatPanel
    participant R as ChartPanel
    participant API as Backend

    U->>L: 点击「新建会话」
    L->>API: POST /conversations
    U->>C: 输入问题并发送
    C->>API: POST /chat/stream
    API-->>C: SSE status/token
    API-->>C: SSE done(sql, chart_spec)
    C->>R: 更新图表
```

---

## 7. 数据需求

### 7.1 演示业务库 Schema（首期）

**products**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER | 主键 |
| name | TEXT | 产品名 |
| category | TEXT | 品类 |
| price | REAL | 单价 |

**orders**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER | 主键 |
| product_id | INTEGER | 关联 products |
| region | TEXT | 区域 |
| amount | REAL | 订单金额 |
| order_date | TEXT | 订单日期 |

**customers**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER | 主键 |
| name | TEXT | 客户名 |
| city | TEXT | 城市 |
| segment | TEXT | 客户分层 |

### 7.2 元数据模型（app.db）

**conversations**：id, title, created_at, updated_at

**messages**：id, conversation_id, role, content, sql_text, query_result_json, chart_spec_json, created_at

### 7.3 chart_spec 数据结构

```json
{
  "chartType": "bar",
  "title": "各区域销售额",
  "xField": "region",
  "yField": "total_amount",
  "seriesField": null,
  "data": []
}
```

`chartType` 枚举：`bar` | `line` | `pie` | `scatter` | `table`

---

## 8. 接口需求概要

| 接口 | 方法 | 说明 |
|------|------|------|
| `/health` | GET | 健康检查 |
| `/api/schema` | GET | 返回业务库表结构（可选给前端展示） |
| `/api/conversations` | GET/POST | 会话列表 / 新建 |
| `/api/conversations/{id}` | GET/PATCH/DELETE | 会话详情 / 改标题 / 删除 |
| `/api/conversations/{id}/messages` | GET | 消息历史 |
| `/api/auth/login` | POST | 登录，返回 JWT |
| `/api/auth/me` | GET | 校验当前 Token |
| `/api/chat/stream` | POST | SSE 流式问数（body: conversation_id, message） |

**SSE 事件类型**：`status` | `token` | `done` | `error`

---

## 9. 技术约束（产品层）

| 层级 | 约束 |
|------|------|
| 大模型 | PackyAPI + DeepSeek（OpenAI 兼容，`base_url=https://www.packyapi.com/v1`） |
| 后端 | LangChain + FastAPI |
| 业务库 | SQLite |
| 前端 | React（Vite）+ TypeScript + ECharts |
| 用户体系 | 单用户 + 简单登录（JWT） |

---

## 10. 用户故事与验收标准

### US-01 自然语言查数

**作为**业务用户，**我希望**用中文提问，**以便**无需 SQL 即可获得统计结果。

**验收标准**：

- 输入「各区域总销售额」能返回正确聚合数据；
- 助手消息含文字总结；
- 右侧展示柱状图或合理图表类型。

### US-02 查看生成 SQL

**作为**进阶用户，**我希望**查看系统生成的 SQL，**以便**核对逻辑是否正确。

**验收标准**：

- 助手消息内 SQL 默认折叠，可展开查看；
- SQL 仅为 SELECT/WITH。

### US-03 多轮对话

**作为**业务用户，**我希望**追问时系统理解上文，**以便**连续分析。

**验收标准**：

- 先问「各区域销售额」，再问「只要华东」能生成带 `WHERE region='华东'` 的 SQL；
- 历史消息参与 prompt。

### US-04 会话管理

**作为**用户，**我希望**管理多个分析话题，**以便**并行推进不同任务。

**验收标准**：

- 可新建至少 10 个会话；
- 删除会话后列表与消息一并清除；
- 切换会话后加载对应历史。

### US-05 图表展示

**作为**用户，**我希望**查询结果自动变成图表，**以便**快速洞察。

**验收标准**：

- 有分类+数值数据时默认柱状图；
- 有时间维度时支持折线图；
- 无法绘图时降级为表格。

### US-06 安全与异常

**作为**系统管理员，**我希望**危险 SQL 被拦截，**以便**避免数据被破坏。

**验收标准**：

- 注入 `DROP TABLE` 类意图不会执行；
- 执行超时或失败有明确用户提示；
- 不展示 Python 堆栈。

---

## 11. 里程碑与交付计划（Phase 0 → 3）

| Phase | 名称 | 交付内容 | 验收 |
|-------|------|----------|------|
| **Phase 0** | 基础框架 | Monorepo、FastAPI `/health`、Vite React 壳、pytest + vitest | 前后端可启动且测试通过 |
| **Phase 1** | 前端 UI + 登录 | 登录页、三栏布局、Mock 数据与图表；路由守卫 | 演示账号可登录并走通 UI |
| **Phase 2** | 后端接口 | JWT、双库、会话 CRUD、LangChain NL2SQL、SSE（含 PackyAPI 字段规范） | 见 [Phase2-开发规范.md](Phase2-开发规范.md) + pytest |
| **Phase 3** | 前后端联调 | 替换 Mock、真实流式问数、图表与多轮记忆 | PRD 演示问法 E2E ≥8/10 |

```mermaid
flowchart LR
    P0[Phase0 框架+测试] --> P1[Phase1 前端UI+登录]
    P1 --> P2[Phase2 后端API]
    P2 --> P3[Phase3 联调]
```

---

## 11.1 Phase 2 开发规范（PackyAPI / DeepSeek 字段）

Phase 2 实现须遵守 **[Phase2-开发规范.md](Phase2-开发规范.md)**，核心要点：

| 类别 | 规范摘要 |
|------|----------|
| 模型 | 默认 `deepseek-v4-pro`（`deepseek-v4` 当前分组不可用） |
| 流式 delta | 同时处理 `reasoning_content` 与 `content`；先 reasoning 后 content |
| 工具调用 | `tool_calls[].function.arguments` 为 **JSON 字符串**，需 `json.loads()` |
| 多轮回传 | assistant 消息必须带回 `reasoning_content`，否则 API 400 |
| 普通对话 | LangChain `ChatOpenAI`（`packy_client.py`）|
| NL2SQL | OpenAI SDK 手写工具循环（`nl2sql_agent.py`）；LangChain `create_agent` 因 `reasoning_content` 问题多轮 400 |

### NL2SQL Agent 模块（`app/llm/`）

```
packy_client.py   ← LangChain，普通对话
sql_tools.py      ← 4 个 SQL 工具 + TOOL_SPECS
nl2sql_agent.py   ← OpenAI SDK 工具循环，产生 SSE 事件
```

#### 四工具入参（`function.arguments` 实测值）

| 工具名 | `arguments` JSON 字符串 | 返回 |
|--------|------------------------|------|
| `sql_db_list_tables` | `{}` | 表名，逗号分隔 |
| `sql_db_schema` | `{"table_names": "orders, products"}` | DDL + 3 行样例 |
| `sql_db_query_checker` | `{"query": "SELECT ..."}` | 原 SQL 或 `Error: ...` |
| `sql_db_query` | `{"query": "SELECT ..."}` | 结果元组列表字符串 |

#### SSE 事件序列（`POST /api/chat/stream`）

| `event` | `data` 字段 | 触发时机 |
|---------|------------|---------|
| `status` | `{"phase": "sql"\|"query"\|"chart"\|"streaming"}` | 阶段切换 |
| `reasoning` | `{"content": "..."}` | 每轮 `reasoning_content` 增量 |
| `token` | `{"content": "..."}` | 最终轮 `content` 增量 |
| `sql` | `{"sql": "SELECT ..."}` | 捕获到 `sql_db_query` 的 SQL |
| `done` | `{"content","reasoning_content","sql","rows","chart_spec","model"}` | 全部完成 |
| `error` | `{"message": "..."}` | 异常 |

#### 探测脚本与结果文件

| 脚本 | 用途 | 结果文件 |
|------|------|---------|
| `test_packy_deepseek_v4.py` | 基础字段探测 | `deepseek_v4_probe.json` |
| `test_packy_nl2sql_probe.py` | NL2SQL 原始循环探测 | `nl2sql_probe.json` |
| `test_nl2sql_agent.py` | Agent 集成测试（最终验证） | `nl2sql_agent_probe.json` |

---

## 12. 风险、假设与依赖

### 12.1 假设

- 用户具备稳定网络访问 PackyAPI。
- 演示数据足以覆盖首期演示与验收。
- 单用户本地使用，无需高并发。

### 12.2 依赖

- [PackyAPI](https://www.packyapi.com) 服务可用性与计费账户。
- [PackyAPI 文档](https://docs.packyapi.com)、[DeepSeek API 文档](https://api-docs.deepseek.com/)。
- LangChain 与 `langchain-openai` 版本兼容。

### 12.3 风险

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| LLM 生成错误 SQL | 查询失败或结果不准 | SQL 校验 + 自动修复 + 人工可见 SQL |
| PackyAPI 限流/宕机 | 无法问答 | 友好错误提示、重试按钮 |
| Prompt 超长 | 调用失败 | 限制历史条数与 Schema 字符数 |
| LangChain 阻塞事件循环 | 接口卡顿 | 线程池包装同步调用 |
| 未回传 `reasoning_content` | 多轮/工具调用 400 | 见 Phase2 规范 §5；DB 存、API 回传 |
| 流式只读 `content` | 前端长时间无输出 | 同时订阅 `delta.reasoning_content` |

---

## 13. 附录

### 13.1 演示验收问法（示例 10 条）

1. 各区域销售额是多少？
2. 销量最高的 5 个产品是什么？
3. 华东区域最近 30 天订单总金额？
4. 按客户分层统计订单数量。
5. 2024 年每月订单金额趋势。
6. 各品类平均单价对比。
7. 北京客户有多少个？
8. 销售额占比最高的区域是哪个？
9. 订单金额大于 1000 的订单列表（前 20 条）。
10. 各区域客单价（总金额/订单数）。

### 13.2 术语表

| 术语 | 说明 |
|------|------|
| NL2SQL | Natural Language to SQL，自然语言转 SQL |
| chart_spec | 后端下发的图表描述 JSON，前端据此渲染 |
| PackyAPI | AI API 聚合网关，OpenAI 兼容 |
| SSE | Server-Sent Events，服务端推送流式事件 |

### 13.3 修订记录

| 版本 | 日期 | 说明 |
|------|------|------|
| v1.0 | 2026-05-27 | 初稿，对齐系统模块规划 v1 |
| v1.1 | 2026-05-27 | 拆分为 Phase0–3；增加简单登录（F-Auth） |
| v1.2 | 2026-05-28 | 新增 Phase2-开发规范（PackyAPI 流式/工具/多轮字段） |
| v1.3 | 2026-05-28 | §11.1 补充 NL2SQL Agent 模块、四工具入参表、SSE 事件完整列表、探测脚本索引 |
