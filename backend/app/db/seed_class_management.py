"""向 business.db 灌入班级管理演示数据（幂等）。"""

from __future__ import annotations

import sqlite3

from app.db.init_db import _get_business_db_path

CLASS_DDL = """
CREATE TABLE IF NOT EXISTS classes (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    grade TEXT NOT NULL,
    head_teacher_id INTEGER,
    room TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS teachers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    subject TEXT NOT NULL,
    phone TEXT
);

CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    gender TEXT NOT NULL,
    enroll_year INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS class_students (
    id INTEGER PRIMARY KEY,
    class_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    join_date TEXT NOT NULL,
    FOREIGN KEY (class_id) REFERENCES classes(id),
    FOREIGN KEY (student_id) REFERENCES students(id)
);

CREATE TABLE IF NOT EXISTS exam_scores (
    id INTEGER PRIMARY KEY,
    student_id INTEGER NOT NULL,
    subject TEXT NOT NULL,
    score REAL NOT NULL,
    exam_date TEXT NOT NULL,
    FOREIGN KEY (student_id) REFERENCES students(id)
);
"""

CLASS_DATA = """
INSERT OR IGNORE INTO teachers (id, name, subject, phone) VALUES
    (1, '张明', '语文', '13800001001'),
    (2, '李芳', '数学', '13800001002'),
    (3, '王强', '英语', '13800001003'),
    (4, '赵敏', '物理', '13800001004'),
    (5, '刘洋', '班主任', '13800001005');

INSERT OR IGNORE INTO classes (id, name, grade, head_teacher_id, room) VALUES
    (1, '高一(1)班', '高一', 5, '教学楼A-301'),
    (2, '高一(2)班', '高一', 2, '教学楼A-302'),
    (3, '高二(1)班', '高二', 1, '教学楼B-201'),
    (4, '高二(2)班', '高二', 3, '教学楼B-202'),
    (5, '高三(1)班', '高三', 4, '教学楼C-101');

INSERT OR IGNORE INTO students (id, name, gender, enroll_year) VALUES
    (1,  '陈小雨', '女', 2024),
    (2,  '林浩然', '男', 2024),
    (3,  '周思琪', '女', 2024),
    (4,  '吴子轩', '男', 2023),
    (5,  '郑雅婷', '女', 2023),
    (6,  '孙宇航', '男', 2023),
    (7,  '黄嘉怡', '女', 2023),
    (8,  '徐博文', '男', 2022),
    (9,  '马思远', '男', 2022),
    (10, '何欣怡', '女', 2022),
    (11, '罗俊杰', '男', 2024),
    (12, '韩雪',   '女', 2024),
    (13, '唐磊',   '男', 2023),
    (14, '冯晓月', '女', 2023),
    (15, '邓凯',   '男', 2022);

INSERT OR IGNORE INTO class_students (id, class_id, student_id, join_date) VALUES
    (1,  1, 1,  '2024-09-01'),
    (2,  1, 2,  '2024-09-01'),
    (3,  1, 3,  '2024-09-01'),
    (4,  1, 11, '2024-09-01'),
    (5,  1, 12, '2024-09-01'),
    (6,  2, 2,  '2024-09-01'),
    (7,  2, 11, '2024-09-01'),
    (8,  3, 4,  '2023-09-01'),
    (9,  3, 5,  '2023-09-01'),
    (10, 3, 6,  '2023-09-01'),
    (11, 3, 7,  '2023-09-01'),
    (12, 3, 13, '2023-09-01'),
    (13, 3, 14, '2023-09-01'),
    (14, 4, 5,  '2023-09-01'),
    (15, 4, 6,  '2023-09-01'),
    (16, 4, 7,  '2023-09-01'),
    (17, 5, 8,  '2022-09-01'),
    (18, 5, 9,  '2022-09-01'),
    (19, 5, 10, '2022-09-01'),
    (20, 5, 15, '2022-09-01');

INSERT OR IGNORE INTO exam_scores (id, student_id, subject, score, exam_date) VALUES
    (1,  1,  '语文', 88.0, '2025-01-15'),
    (2,  1,  '数学', 92.0, '2025-01-15'),
    (3,  2,  '语文', 76.0, '2025-01-15'),
    (4,  2,  '数学', 85.0, '2025-01-15'),
    (5,  3,  '语文', 95.0, '2025-01-15'),
    (6,  3,  '数学', 90.0, '2025-01-15'),
    (7,  4,  '语文', 82.0, '2025-01-15'),
    (8,  4,  '数学', 78.0, '2025-01-15'),
    (9,  5,  '语文', 91.0, '2025-01-15'),
    (10, 5,  '数学', 88.0, '2025-01-15'),
    (11, 8,  '语文', 79.0, '2025-01-15'),
    (12, 8,  '数学', 72.0, '2025-01-15'),
    (13, 9,  '语文', 85.0, '2025-01-15'),
    (14, 9,  '数学', 94.0, '2025-01-15'),
    (15, 10, '语文', 90.0, '2025-01-15'),
    (16, 10, '数学', 86.0, '2025-01-15'),
    (17, 11, '语文', 68.0, '2025-01-15'),
    (18, 11, '数学', 74.0, '2025-01-15'),
    (19, 1,  '英语', 90.0, '2025-03-10'),
    (20, 2,  '英语', 82.0, '2025-03-10'),
    (21, 8,  '英语', 75.0, '2025-03-10'),
    (22, 9,  '英语', 88.0, '2025-03-10');
"""


def seed_class_management_db(force: bool = False) -> bool:
    """灌入班级管理数据。已有 classes 数据且 force=False 时跳过。"""
    db_path = _get_business_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)

    con = sqlite3.connect(db_path)
    try:
        cur = con.cursor()
        cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='classes';"
        )
        if cur.fetchone() and not force:
            cur.execute("SELECT COUNT(*) FROM classes")
            if cur.fetchone()[0] > 0:
                return False

        con.executescript(CLASS_DDL + CLASS_DATA)
        con.commit()
        return True
    finally:
        con.close()
