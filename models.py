"""数据访问层：建表 DDL 与业务查询封装。

CP3 已提供课程（最小创建）与作业的 CRUD；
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


# ---------- 课程（CP3 最小创建 + 下拉数据） ----------


def list_courses(conn: sqlite3.Connection) -> list[dict]:
    """按创建顺序返回课程，供筛选与下拉使用。"""
    rows = conn.execute(
        "SELECT id, name, teacher, description, created_at FROM course ORDER BY id ASC"
    ).fetchall()
    return [dict(row) for row in rows]


def get_course(conn: sqlite3.Connection, course_id: int) -> dict | None:
    row = conn.execute(
        "SELECT id, name, teacher, description, created_at FROM course WHERE id = ?",
        (course_id,),
    ).fetchone()
    return dict(row) if row else None


def get_course_by_name(conn: sqlite3.Connection, name: str) -> dict | None:
    """重名校验：名称去除首尾空格后比较，由调用方先 strip。"""
    row = conn.execute(
        "SELECT id, name, teacher, description, created_at FROM course WHERE name = ?",
        (name,),
    ).fetchone()
    return dict(row) if row else None


def create_course(
    conn: sqlite3.Connection,
    name: str,
    teacher: str | None,
    description: str | None,
    created_at: str,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO course (name, teacher, description, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (name, teacher, description, created_at),
    )
    return int(cur.lastrowid)


# ---------- 作业 ----------

_HOMEWORK_SELECT = """
SELECT h.id, h.course_id, h.title, h.due_at, h.priority, h.is_done,
       h.note, h.created_at, c.name AS course_name
FROM homework h
JOIN course c ON c.id = h.course_id
"""


def list_homeworks(
    conn: sqlite3.Connection,
    course_id: int | None = None,
    sort: str = "asc",
) -> list[dict]:
    """按截止时间排序；sort 只接受 asc/desc，其他值回退为 asc。"""
    sql = _HOMEWORK_SELECT
    params: list = []
    if course_id is not None:
        sql += " WHERE h.course_id = ?"
        params.append(course_id)
    if sort == "desc":
        sql += " ORDER BY h.due_at DESC, h.id ASC"
    else:
        sql += " ORDER BY h.due_at ASC, h.id ASC"
    return [dict(row) for row in conn.execute(sql, params).fetchall()]


def get_homework(conn: sqlite3.Connection, homework_id: int) -> dict | None:
    row = conn.execute(
        _HOMEWORK_SELECT + " WHERE h.id = ?", (homework_id,)
    ).fetchone()
    return dict(row) if row else None


def create_homework(conn: sqlite3.Connection, data: dict, created_at: str) -> int:
    cur = conn.execute(
        """
        INSERT INTO homework (course_id, title, due_at, priority, is_done, note, created_at)
        VALUES (?, ?, ?, ?, 0, ?, ?)
        """,
        (
            data["course_id"],
            data["title"],
            data["due_at"],
            data["priority"],
            data["note"],
            created_at,
        ),
    )
    return int(cur.lastrowid)


def update_homework(conn: sqlite3.Connection, homework_id: int, data: dict) -> None:
    conn.execute(
        """
        UPDATE homework
        SET course_id = ?, title = ?, due_at = ?, priority = ?, note = ?
        WHERE id = ?
        """,
        (
            data["course_id"],
            data["title"],
            data["due_at"],
            data["priority"],
            data["note"],
            homework_id,
        ),
    )


def delete_homework(conn: sqlite3.Connection, homework_id: int) -> None:
    conn.execute("DELETE FROM homework WHERE id = ?", (homework_id,))


def set_homework_done(conn: sqlite3.Connection, homework_id: int, is_done: bool) -> None:
    conn.execute(
        "UPDATE homework SET is_done = ? WHERE id = ?",
        (1 if is_done else 0, homework_id),
    )
