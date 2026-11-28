"""数据库表结构、外键约束、幂等初始化与删除限制。"""

from __future__ import annotations

import sqlite3

import pytest

import db
import models
from db import get_db, transaction


def test_five_business_tables_created(app):
    with app.app_context():
        conn = get_db()
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    names = {row["name"] for row in rows}
    assert set(models.TABLES) <= names


def test_foreign_keys_enabled(app):
    with app.app_context():
        value = get_db().execute("PRAGMA foreign_keys").fetchone()[0]
    assert value == 1


def test_ensure_schema_is_idempotent(app):
    with app.app_context():
        conn = get_db()
        with transaction(conn):
            conn.execute(
                "INSERT INTO course (name, teacher, description, created_at) VALUES (?, ?, ?, ?)",
                ("操作系统", "李老师", None, "2026-12-01T20:00:00+08:00"),
            )
        before = models.count(conn, "course")

    db.ensure_schema(app)

    with app.app_context():
        after = models.count(get_db(), "course")
    assert before == after == 3


def test_foreign_key_violation_rejected(app):
    with app.app_context():
        conn = get_db()
        with pytest.raises(sqlite3.IntegrityError):
            with transaction(conn):
                conn.execute(
                    """
                    INSERT INTO chapter (course_id, title, sort_order, is_done, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (9999, "孤立章节", 1, 0, "2026-12-01T20:00:00+08:00"),
                )
        assert models.count(conn, "chapter") == 3


def test_course_with_relations_cannot_be_deleted(app):
    with app.app_context():
        conn = get_db()
        course_id = conn.execute(
            "SELECT id FROM course WHERE name = ?", ("数据结构",)
        ).fetchone()["id"]
        with pytest.raises(sqlite3.IntegrityError):
            with transaction(conn):
                conn.execute("DELETE FROM course WHERE id = ?", (course_id,))
        assert models.count(conn, "course") == 2
