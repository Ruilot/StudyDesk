"""手动初始化数据库（幂等，不写入或清空业务数据）。

用法：
    .venv\\Scripts\\python.exe scripts\\init_db.py
数据库路径由 STUDYDESK_DB 与 STUDYDESK_TEST_MODE 决定，规则与启动应用一致。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import config  # noqa: E402
import db  # noqa: E402
import models  # noqa: E402
from app import create_app  # noqa: E402


def main() -> int:
    try:
        app = create_app()
    except config.ConfigError as exc:
        print(f"初始化失败：{exc}", file=sys.stderr)
        return 1

    with app.app_context():
        conn = db.get_db()
        counts = {name: models.count(conn, name) for name in models.TABLES}

    print(f"数据库已就绪：{app.config['DATABASE']}")
    print(f"运行模式：{'测试模式' if app.config['TEST_MODE'] else '正式模式'}")
    for name, value in counts.items():
        print(f"  {name}: {value}")
    print("说明：本脚本只建表，不会清空或覆盖已有数据。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
