"""启动时初始化数据库：创建 app.db 表结构 + 自动 seed business.db。"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from app.config import settings
from app.db.database import Base, engine


async def create_tables() -> None:
    """在 app.db 中创建所有 ORM 表（幂等）。"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


def _get_business_db_path() -> Path:
    p = Path(settings.business_db_path)
    if not p.is_absolute():
        p = Path(__file__).resolve().parent.parent.parent / p
    return p


def seed_business_db() -> None:
    """若 business.db 不存在则创建并灌入演示数据（幂等）。"""
    db_path = _get_business_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)

    if db_path.exists():
        # 已存在则检查数据完整性
        con = sqlite3.connect(db_path)
        try:
            cur = con.cursor()
            cur.execute("SELECT COUNT(*) FROM orders")
            if cur.fetchone()[0] > 0:
                return
        except Exception:  # noqa: BLE001
            pass
        finally:
            con.close()

    con = sqlite3.connect(db_path)
    try:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                price REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                city TEXT NOT NULL,
                segment TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY,
                product_id INTEGER NOT NULL,
                region TEXT NOT NULL,
                amount REAL NOT NULL,
                order_date TEXT NOT NULL,
                FOREIGN KEY (product_id) REFERENCES products(id)
            );

            INSERT OR IGNORE INTO products (id, name, category, price) VALUES
                (1, '笔记本电脑', '电子', 5999.0),
                (2, '办公椅',     '家具',  899.0),
                (3, '咖啡豆',     '食品',  128.0),
                (4, '机械键盘',   '电子', 399.0),
                (5, '显示器',     '电子', 2199.0);

            INSERT OR IGNORE INTO customers (id, name, city, segment) VALUES
                (1, '华东商贸', '上海', '企业'),
                (2, '北方零售', '北京', '零售'),
                (3, '华南连锁', '广州', '企业'),
                (4, '西南贸易', '成都', '零售'),
                (5, '中原电商', '郑州', '电商');

            INSERT OR IGNORE INTO orders (id, product_id, region, amount, order_date) VALUES
                (1,  1, '华东', 5999.0, '2025-01-10'),
                (2,  2, '华东', 1798.0, '2025-01-12'),
                (3,  1, '华北', 5999.0, '2025-02-01'),
                (4,  3, '华南',  384.0, '2025-02-05'),
                (5,  2, '华南',  899.0, '2025-02-08'),
                (6,  1, '华东', 5999.0, '2025-03-01'),
                (7,  4, '西南',  399.0, '2025-03-10'),
                (8,  5, '华北', 2199.0, '2025-03-15'),
                (9,  3, '华东',  256.0, '2025-04-01'),
                (10, 4, '华东',  798.0, '2025-04-05'),
                (11, 5, '华南', 2199.0, '2025-04-10'),
                (12, 1, '西南', 5999.0, '2025-04-15'),
                (13, 2, '中原',  899.0, '2025-05-01'),
                (14, 4, '中原',  399.0, '2025-05-08'),
                (15, 3, '华北',  128.0, '2025-05-12');
            """
        )
        con.commit()
    finally:
        con.close()


async def init_db() -> None:
    """应用启动时调用：建表 + seed。"""
    from app.db.seed_class_management import seed_class_management_db

    await create_tables()
    seed_business_db()
    seed_class_management_db(force=False)
