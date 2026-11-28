"""SQLite 连接生命周期、事务与建表初始化。"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from flask import Flask, current_app, g

import models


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


def init_app(app: Flask) -> None:
    app.teardown_appcontext(close_db)


def ensure_schema(app: Flask) -> None:
    """幂等初始化：只补建缺失的表与索引，不清空、不覆盖已有数据。"""
    path = Path(app.config["DATABASE"])
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = connect(str(path))
    try:
        conn.executescript(models.SCHEMA_SQL)
    finally:
        conn.close()
