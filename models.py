"""数据访问层：建表 DDL 与最小查询封装。

CP2 只提供表结构与计数查询，业务 CRUD 在 CP3 之后按设计文档补充。
所有 SQL 均使用参数占位符，禁止拼接用户输入。
"""

from __future__ import annotations

import sqlite3

TABLES = ("course", "chapter", "homework", "study_record", "material")

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS course (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE
                CHECK (length(trim(name)) BETWEEN 1 AND 50),
    teacher     TEXT CHECK (teacher IS NULL OR length(teacher) <= 50),
    description TEXT CHECK (description IS NULL OR length(description) <= 200),
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chapter (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id    INTEGER NOT NULL
                 REFERENCES course(id) ON DELETE RESTRICT ON UPDATE CASCADE,
    title        TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 100),
    sort_order   INTEGER NOT NULL CHECK (sort_order BETWEEN 1 AND 999),
    is_done      INTEGER NOT NULL DEFAULT 0 CHECK (is_done IN (0, 1)),
    completed_at TEXT,
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS homework (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id  INTEGER NOT NULL
               REFERENCES course(id) ON DELETE RESTRICT ON UPDATE CASCADE,
    title      TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 100),
    due_at     TEXT NOT NULL,
    priority   TEXT NOT NULL DEFAULT '中'
               CHECK (priority IN ('高', '中', '低')),
    is_done    INTEGER NOT NULL DEFAULT 0 CHECK (is_done IN (0, 1)),
    note       TEXT CHECK (note IS NULL OR length(note) <= 500),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS study_record (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id    INTEGER NOT NULL
                 REFERENCES course(id) ON DELETE RESTRICT ON UPDATE CASCADE,
    study_date   TEXT NOT NULL
                 CHECK (study_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    duration_min INTEGER NOT NULL CHECK (duration_min BETWEEN 1 AND 1440),
    note         TEXT CHECK (note IS NULL OR length(note) <= 1000),
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS material (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id  INTEGER
               REFERENCES course(id) ON DELETE RESTRICT ON UPDATE CASCADE,
    title      TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 100),
    url        TEXT CHECK (url IS NULL OR length(url) <= 500),
    note       TEXT CHECK (note IS NULL OR length(note) <= 5000),
    tags       TEXT CHECK (tags IS NULL OR length(tags) <= 100),
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_chapter_course_sort  ON chapter(course_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_homework_due         ON homework(due_at);
CREATE INDEX IF NOT EXISTS idx_homework_course      ON homework(course_id);
CREATE INDEX IF NOT EXISTS idx_homework_done        ON homework(is_done);
CREATE INDEX IF NOT EXISTS idx_record_course_date   ON study_record(course_id, study_date DESC);
CREATE INDEX IF NOT EXISTS idx_material_course      ON material(course_id);
CREATE INDEX IF NOT EXISTS idx_material_created     ON material(created_at DESC, id DESC);
"""

# 显式列出计数 SQL：既有表名白名单作用，也避免字符串拼接表名
_COUNT_SQL = {
    "course": "SELECT COUNT(*) FROM course",
    "chapter": "SELECT COUNT(*) FROM chapter",
    "homework": "SELECT COUNT(*) FROM homework",
    "study_record": "SELECT COUNT(*) FROM study_record",
    "material": "SELECT COUNT(*) FROM material",
}


def count(conn: sqlite3.Connection, table: str) -> int:
    """返回指定业务表的记录数；表名只接受白名单内的值。"""
    sql = _COUNT_SQL.get(table)
    if sql is None:
        raise ValueError(f"未知数据表：{table}")
    row = conn.execute(sql).fetchone()
    return int(row[0])
