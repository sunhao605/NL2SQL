"""GET /api/schema — 返回 business.db 的表结构（供前端展示 / 调试）。"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends

from app.auth.jwt_utils import get_current_user
from app.config import settings

router = APIRouter(prefix="/api", tags=["schema"])


def _get_db_path() -> Path:
    p = Path(settings.business_db_path)
    if not p.is_absolute():
        p = Path(__file__).resolve().parent.parent.parent / p
    return p


@router.get("/schema")
async def get_schema(_: str = Depends(get_current_user)) -> dict[str, Any]:
    db_path = _get_db_path()
    if not db_path.exists():
        return {"tables": [], "note": "business.db 尚未初始化"}

    con = sqlite3.connect(db_path)
    try:
        cur = con.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")
        table_names = [r[0] for r in cur.fetchall() if not r[0].startswith("sqlite_")]

        tables: list[dict[str, Any]] = []
        for table in table_names:
            cur.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name=?;", (table,)
            )
            ddl_row = cur.fetchone()
            cur.execute(f'PRAGMA table_info("{table}");')  # noqa: S608
            columns = [
                {
                    "name": row[1],
                    "type": row[2],
                    "not_null": bool(row[3]),
                    "pk": bool(row[5]),
                }
                for row in cur.fetchall()
            ]
            cur.execute(f'SELECT COUNT(*) FROM "{table}";')  # noqa: S608
            row_count = cur.fetchone()[0]
            tables.append(
                {
                    "name": table,
                    "ddl": ddl_row[0] if ddl_row else None,
                    "columns": columns,
                    "row_count": row_count,
                }
            )
        return {"tables": tables, "db_path": str(db_path)}
    finally:
        con.close()
