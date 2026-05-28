# NL2SQL · 智能问数平台

基于 LangChain + FastAPI + React 的自然语言数据分析系统（NL2SQL + 可视化）。

> GitHub 仓库名：**NL2SQL**

- 产品需求：[docs/PRD.md](docs/PRD.md)
- Phase 2 字段规范：[docs/Phase2-开发规范.md](docs/Phase2-开发规范.md)
- Phase 2 NL2SQL 实测接口：[docs/Phase2-NL2SQL-LangChain.md](docs/Phase2-NL2SQL-LangChain.md)
- 开发阶段：Phase 0（基础框架）→ Phase 3（联调）

## 项目结构

```
智能问数平台/
├── backend/     # FastAPI
├── frontend/    # Vite + React
└── docs/
```

## Phase 0 快速启动

### 后端

```bash
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # 按需编辑
pytest -q
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- 健康检查：<http://localhost:8000/health>
- API 文档：<http://localhost:8000/docs>
- LangChain + PackyAPI：`GET /api/llm/status`、`POST /api/llm/chat`、`POST /api/llm/chat/stream`

### LangChain 调用 PackyAPI

后端使用 [LangChain `ChatOpenAI`](https://docs.langchain.com/oss/python/integrations/chat/openai) + 自定义 `base_url` 对接 [PackyAPI](https://www.packyapi.com)（OpenAI 兼容 `/v1`）。

```bash
# 配置 backend/.env 中的 OPENAI_API_KEY 后
python scripts/test_langchain_packy.py
```

```bash
curl -X POST http://localhost:8000/api/llm/chat \
  -H "Content-Type: application/json" \
  -d '{"messages":[{"role":"user","content":"你好"}],"model":"deepseek-v4-flash"}'
```

### 前端

```bash
cd frontend
npm install
cp .env.example .env
npm test
npm run dev
```

访问：<http://localhost:5173>

### Phase 1 演示登录

| 字段 | 默认值 |
|------|--------|
| 用户名 | `admin` |
| 密码 | `changeme` |

可在 `frontend/.env` 中修改 `VITE_DEMO_USER` / `VITE_DEMO_PASSWORD`。

## 环境变量

| 位置 | 说明 |
|------|------|
| `backend/.env` | API Key、数据库、CORS 等（见 `.env.example`） |
| `frontend/.env` | `VITE_API_URL` 指向后端（见 `.env.example`） |

勿将 `.env` 提交到 Git。

## 发布到 GitHub（NL2SQL）

本地已完成 `git init` 与首次提交。首次推送需登录 GitHub CLI：

```bash
# 1. 安装并登录（仅需一次）
brew install gh          # 或见 https://cli.github.com/
gh auth login

# 2. 创建远程仓库 NL2SQL 并推送
chmod +x scripts/publish-github.sh
./scripts/publish-github.sh
```

仓库地址：<https://github.com/sunhao605/NL2SQL>（若你的 GitHub 用户名不同，可设置 `GITHUB_USER=你的用户名` 再执行脚本）。

也可在 GitHub 网页 **New repository** 创建名为 `NL2SQL` 的空仓库后执行：

```bash
git remote add origin git@github.com:<你的用户名>/NL2SQL.git
git push -u origin main
```

## Linear

开发任务在 Linear 项目「智能问数平台」中按 Phase 跟踪（如 SUN-6 Phase0）。
