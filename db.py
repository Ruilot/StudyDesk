"""SQLite 连接生命周期、事务、建表与版本迁移。

迁移策略（CP5.1）：优先 ALTER TABLE ADD COLUMN 增量加列，不重建表；
迁移前使用 SQLite 在线备份 API 保存旧库，迁移过程受事务保护，失败回滚。
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from flask import Flask, current_app, g

import models

BACKUP_SUFFIX = ".pre-cp5.1.bak"


def connect(path: str) -> sqlite3.Connection:
    """建立连接并开启外键约束；脚本与测试也复用该入口。"""
    conn = sqlite3.connect(path, timeout=5)
    conn.row_factory = sqlite3.Row
    # 关闭 sqlite3 的隐式事务，统一由 transaction() 显式 BEGIN / COMMIT
    conn.isolation_level = None
    # SQLite 默认关闭外键约束，每个连接都必须显式开启
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db() -> sqlite3.Connection:
    """获取当前请求 / 应用上下文的连接。"""
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(exc: BaseException | None = None) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """写操作统一事务：成功提交，异常回滚。"""
    try:
        conn.execute("BEGIN")
        yield conn
    except Exception:
        conn.rollback()
        raise
    else:
        conn.commit()


def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
    ).fetchone()
    return row is not None


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}


def _sequence_value(conn: sqlite3.Connection, table: str) -> int | None:
    if not _table_exists(conn, "sqlite_sequence"):
        return None
    row = conn.execute(
        "SELECT seq FROM sqlite_sequence WHERE name = ?", (table,)
    ).fetchone()
    return int(row[0]) if row else None


def _snapshot(conn: sqlite3.Connection) -> dict:
    """在迁移前记录资料表结构、行数、最大 id 与自增序列。"""
    exists = _table_exists(conn, "material")
    if not exists:
        return {
            "exists": False,
            "columns": set(),
            "count": 0,
            "max_id": 0,
            "seq": None,
        }
    return {
        "exists": True,
        "columns": _columns(conn, "material"),
        "count": int(conn.execute("SELECT COUNT(*) FROM material").fetchone()[0]),
        "max_id": int(
            conn.execute("SELECT COALESCE(MAX(id), 0) FROM material").fetchone()[0]
        ),
        "seq": _sequence_value(conn, "material"),
    }


def _backup_database(conn: sqlite3.Connection, path: Path) -> Path:
    """迁移前用 SQLite 在线备份 API 保存旧库；已存在备份则不覆盖。"""
    backup_path = path.with_name(path.name + BACKUP_SUFFIX)
    if backup_path.exists():
        return backup_path
    dest = sqlite3.connect(str(backup_path))
    try:
        conn.backup(dest)
    finally:
        dest.close()
    return backup_path


def _verify_material_migration(conn: sqlite3.Connection, before: dict) -> None:
    """迁移后校验结构、数据量、主键与自增序列，任何不一致都回滚。"""
    columns = _columns(conn, "material")
    missing = [name for name in models.MATERIAL_V1_COLUMNS if name not in columns]
    if missing:
        raise RuntimeError(f"资料表迁移缺少字段：{', '.join(missing)}")

    count = int(conn.execute("SELECT COUNT(*) FROM material").fetchone()[0])
    max_id = int(
        conn.execute("SELECT COALESCE(MAX(id), 0) FROM material").fetchone()[0]
    )
    if count != before["count"]:
        raise RuntimeError(
            f"资料迁移行数不一致：迁移前 {before['count']}，迁移后 {count}"
        )
    if max_id != before["max_id"]:
        raise RuntimeError(
            f"资料迁移主键不一致：迁移前 {before['max_id']}，迁移后 {max_id}"
        )
    seq = _sequence_value(conn, "material")
    if seq != before["seq"]:
        raise RuntimeError(
            f"资料迁移自增序列不一致：迁移前 {before['seq']}，迁移后 {seq}"
        )
    if conn.execute("PRAGMA foreign_key_check").fetchall():
        raise RuntimeError("资料迁移后外键检查未通过")


def _migrate_material(
    conn: sqlite3.Connection, path: Path, before: dict
) -> Path | None:
    """v0 → v1：增量添加资料类型与文件元数据列，旧数据按网址归为 link / note。"""
    version = int(conn.execute("PRAGMA user_version").fetchone()[0])
    if version >= models.SCHEMA_VERSION:
        return None
    if not before["exists"]:
        # 全新数据库已按最新 DDL 建表，无需加列
        conn.execute(f"PRAGMA user_version = {models.SCHEMA_VERSION}")
        return None

    missing = [
        column
        for column in models.MATERIAL_V1_COLUMNS
        if column not in before["columns"]
    ]
    backup = _backup_database(conn, path) if missing else None

    try:
        conn.execute("BEGIN")
        for column in missing:
            conn.execute(models.material_alter_sql(column))
        if "kind" in missing:
            conn.execute(
                "UPDATE material SET kind = 'note' "
                "WHERE url IS NULL OR trim(url) = ''"
            )
        _verify_material_migration(conn, before)
        conn.execute(f"PRAGMA user_version = {models.SCHEMA_VERSION}")
    except Exception:
        conn.rollback()
        raise
    else:
        conn.commit()

    result = conn.execute("PRAGMA integrity_check").fetchone()[0]
    if result != "ok":
        raise RuntimeError(f"迁移后数据库完整性检查失败：{result}")
    return backup


def ensure_schema(app: Flask) -> None:
    """幂等初始化：建缺失表、执行版本迁移，不清空、不覆盖已有数据。

    依赖新列的索引在迁移之后创建，旧库不会因缺列提前报错。
    """
    path = Path(app.config["DATABASE"])
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = connect(str(path))
    try:
        before = _snapshot(conn)
        conn.executescript(models.SCHEMA_SQL)
        backup = _migrate_material(conn, path, before)
        conn.executescript(models.MATERIAL_INDEX_SQL)
        conn.execute(f"PRAGMA user_version = {models.SCHEMA_VERSION}")
        if backup is not None:
            app.logger.info("资料表已增量迁移，旧库备份：%s", backup)
    finally:
        conn.close()


def init_app(app: Flask) -> None:
    app.teardown_appcontext(close_db)
