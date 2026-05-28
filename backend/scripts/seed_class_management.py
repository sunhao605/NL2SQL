"""CLI：向 business.db 灌入班级管理演示数据。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db.seed_class_management import seed_class_management_db  # noqa: E402
from app.db.init_db import _get_business_db_path  # noqa: E402

if __name__ == "__main__":
    force = "--force" in sys.argv
    if seed_class_management_db(force=force):
        print(f"班级管理数据已写入: {_get_business_db_path()}")
    else:
        print(f"班级管理数据已存在，跳过（加 --force 重试）: {_get_business_db_path()}")
