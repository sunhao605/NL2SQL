"""测试配置：使用命名临时文件数据库，所有连接共享同一文件。"""

from __future__ import annotations

import asyncio
import os
import tempfile

# ---- 必须在所有 app 模块导入之前设置环境变量 ----
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
_DB_URL = f"sqlite+aiosqlite:///{_tmp_db.name}"
os.environ["DATABASE_URL"] = _DB_URL
os.environ["AUTH_USERNAME"] = "admin"
os.environ["AUTH_PASSWORD"] = "changeme"
os.environ["JWT_SECRET"] = "test-secret-for-pytest"
# -------------------------------------------------

# 现在才导入 app 模块（保证 settings 读到上面的环境变量）
from app.db.database import Base, engine  # noqa: E402
from app.db import models as _models  # noqa: E402, F401 — 触发模型注册到 Base.metadata


def _create_tables_sync() -> None:
    async def _run():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        # 建表后清空连接池，使 TestClient 的 event loop 能拿到干净连接
        await engine.dispose()

    asyncio.run(_run())


# 在 conftest 加载时（所有测试收集之前）立即建表
_create_tables_sync()


def pytest_sessionfinish(session, exitstatus):  # noqa: ANN001
    """测试会话结束后清理临时文件。"""
    try:
        asyncio.run(engine.dispose())
    except Exception:  # noqa: BLE001
        pass
    try:
        os.unlink(_tmp_db.name)
    except OSError:
        pass
