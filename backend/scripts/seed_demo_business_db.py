#!/usr/bin/env python3
"""创建演示业务库 backend/data/business.db（products / orders / customers）。"""

from __future__ import annotations

import sqlite3
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BACKEND_DIR / "data" / "business.db"


def main() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    con = sqlite3.connect(DB_PATH)
    try:
        cur = con.cursor()
        cur.executescript(
            """
            CREATE TABLE products (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                price REAL NOT NULL
            );
            CREATE TABLE customers (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                city TEXT NOT NULL,
                segment TEXT NOT NULL
            );
            CREATE TABLE orders (
                id INTEGER PRIMARY KEY,
                product_id INTEGER NOT NULL,
                region TEXT NOT NULL,
                amount REAL NOT NULL,
                order_date TEXT NOT NULL,
                FOREIGN KEY (product_id) REFERENCES products(id)
            );

            INSERT INTO products (id, name, category, price) VALUES
                (1, '笔记本电脑', '电子', 5999.0),
                (2, '办公椅', '家具', 899.0),
                (3, '咖啡豆', '食品', 128.0);

            INSERT INTO customers (id, name, city, segment) VALUES
                (1, '华东商贸', '上海', '企业'),
                (2, '北方零售', '北京', '零售'),
                (3, '华南连锁', '广州', '企业');

            INSERT INTO orders (id, product_id, region, amount, order_date) VALUES
                (1, 1, '华东', 5999.0, '2025-01-10'),
                (2, 2, '华东', 1798.0, '2025-01-12'),
                (3, 1, '华北', 5999.0, '2025-02-01'),
                (4, 3, '华南', 384.0, '2025-02-05'),
                (5, 2, '华南', 899.0, '2025-02-08'),
                (6, 1, '华东', 5999.0, '2025-03-01');
            """
        )
        con.commit()
        cur.execute("SELECT COUNT(*) FROM orders")
        n = cur.fetchone()[0]
        print(f"✓ 已创建 {DB_PATH}，orders 行数: {n}")
    finally:
        con.close()


if __name__ == "__main__":
    main()
