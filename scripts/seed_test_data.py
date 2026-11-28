"""测试数据种子脚本（仅允许操作独立测试数据库）。

安全校验（任一不满足即拒绝执行，退出码 1）：
1. STUDYDESK_TEST_MODE 必须为 1；
2. 必须显式设置 STUDYDESK_DB；
3. 解析后的数据库路径不得等于正式库 instance/studydesk.db；
4. 目标数据库文件名必须以 _test.db 结尾。

重复执行时先清空测试库业务数据再重新生成，结果保持一致。
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Mapping
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import clock  # noqa: E402
import db  # noqa: E402
import models  # noqa: E402
from config import PROD_DB_FILENAME  # noqa: E402

TZ = ZoneInfo("Asia/Shanghai")
# 验收文档 1.3 规定的固定基准时间
BASE_NOW = datetime(2026, 12, 1, 20, 0, tzinfo=TZ)

DELETE_SQL = (
    "DELETE FROM study_record",
    "DELETE FROM homework",
    "DELETE FROM chapter",
    "DELETE FROM material",
    "DELETE FROM course",
)


class SeedRefused(RuntimeError):
    """环境不满足安全条件，拒绝执行种子脚本。"""


def resolve_target(env: Mapping[str, str] | None = None, root: Path = ROOT) -> Path:
    """校验运行环境并返回测试数据库的绝对路径。"""
    env = os.environ if env is None else env
    if env.get("STUDYDESK_TEST_MODE", "").strip() != "1":
        raise SeedRefused("拒绝执行：必须开启测试模式（STUDYDESK_TEST_MODE=1）")

    raw = env.get("STUDYDESK_DB", "").strip()
    if not raw:
        raise SeedRefused("拒绝执行：必须显式设置 STUDYDESK_DB 指向独立测试数据库")

    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = Path(root) / path
    path = path.resolve()

    prod_path = (Path(root) / "instance" / PROD_DB_FILENAME).resolve()
    if path == prod_path:
        raise SeedRefused(
            "拒绝执行：目标为正式数据库 instance/studydesk.db，种子脚本禁止操作正式库"
        )
    if not path.name.endswith("_test.db"):
        raise SeedRefused("拒绝执行：测试数据库文件名必须以 _test.db 结尾")
    return path


def seed_baseline(conn, base_now: datetime = BASE_NOW) -> dict[str, int]:
    """清空业务数据并写入 acceptance 1.3 基线；调用方负责事务。"""
    for sql in DELETE_SQL:
        conn.execute(sql)
    # 重置自增序列，保证重复执行后主键与首次一致
    conn.execute(
        "DELETE FROM sqlite_sequence WHERE name IN (?, ?, ?, ?, ?)", models.TABLES
    )

    course_created = clock.to_iso(base_now - timedelta(days=6))
    chapter_created = clock.to_iso(base_now - timedelta(days=6) + timedelta(minutes=10))
    chapter_done_at = clock.to_iso(base_now - timedelta(days=3))
    homework_created = clock.to_iso(base_now - timedelta(days=2))
    record_created = clock.to_iso(base_now - timedelta(minutes=30))

    c1 = conn.execute(
        "INSERT INTO course (name, teacher, description, created_at) VALUES (?, ?, ?, ?)",
        ("数据结构", "王老师", None, course_created),
    ).lastrowid
    c2 = conn.execute(
        "INSERT INTO course (name, teacher, description, created_at) VALUES (?, ?, ?, ?)",
        ("大学英语", None, None, course_created),
    ).lastrowid

    chapters = (
        (c1, "第1章", 1, 1, chapter_done_at),
        (c1, "第2章", 2, 0, None),
        (c1, "第3章", 3, 0, None),
    )
    conn.executemany(
        """
        INSERT INTO chapter (course_id, title, sort_order, is_done, completed_at, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        [(cid, title, order, done, completed, chapter_created) for cid, title, order, done, completed in chapters],
    )

    homeworks = (
        (c1, "实验报告1", datetime(2026, 12, 1, 22, 0, tzinfo=TZ), "高", 0, "第一章"),
        (c1, "习题3", datetime(2026, 11, 30, 20, 0, tzinfo=TZ), "中", 0, None),
        (c2, "读书笔记", datetime(2026, 12, 6, 20, 0, tzinfo=TZ), "中", 0, None),
        (c2, "随堂测验", datetime(2026, 12, 1, 18, 0, tzinfo=TZ), "中", 1, None),
    )
    conn.executemany(
        """
        INSERT INTO homework (course_id, title, due_at, priority, is_done, note, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [(cid, title, clock.to_iso(due), priority, done, note, homework_created)
         for cid, title, due, priority, done, note in homeworks],
    )

    conn.execute(
        """
        INSERT INTO study_record (course_id, study_date, duration_min, note, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (c1, "2026-12-01", 60, "链表基础", record_created),
    )

    m1_created = clock.to_iso(base_now - timedelta(days=1) + timedelta(minutes=5))
    m2_created = clock.to_iso(base_now - timedelta(days=1) + timedelta(minutes=70))
    conn.execute(
        """
        INSERT INTO material (course_id, title, url, note, tags, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (c1, "Flask 官方教程", "https://flask.palletsprojects.com", None, "Flask,后端", m1_created),
    )
    conn.execute(
        """
        INSERT INTO material (course_id, title, url, note, tags, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (c2, "四级词汇整理", None, "abandon 放弃；ability 能力", "英语", m2_created),
    )

    return {name: models.count(conn, name) for name in models.TABLES}


def main() -> int:
    try:
        target = resolve_target()
    except SeedRefused as exc:
        print(f"种子脚本{exc}", file=sys.stderr)
        return 1

    target.parent.mkdir(parents=True, exist_ok=True)
    conn = db.connect(str(target))
    try:
        conn.executescript(models.SCHEMA_SQL)
        with db.transaction(conn):
            counts = seed_baseline(conn)
    finally:
        conn.close()

    print(f"已重建测试数据：{target}")
    for name, value in counts.items():
        print(f"  {name}: {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
