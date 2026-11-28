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


def update_course(
    conn: sqlite3.Connection,
    course_id: int,
    name: str,
    teacher: str | None,
    description: str | None,
) -> None:
    conn.execute(
        "UPDATE course SET name = ?, teacher = ?, description = ? WHERE id = ?",
        (name, teacher, description, course_id),
    )


def delete_course(conn: sqlite3.Connection, course_id: int) -> None:
    conn.execute("DELETE FROM course WHERE id = ?", (course_id,))


def course_relation_counts(conn: sqlite3.Connection, course_id: int) -> dict[str, int]:
    """统计课程的各类关联数据，用于删除前提示。"""
    return {
        "homework": conn.execute(
            "SELECT COUNT(*) FROM homework WHERE course_id = ?", (course_id,)
        ).fetchone()[0],
        "chapter": conn.execute(
            "SELECT COUNT(*) FROM chapter WHERE course_id = ?", (course_id,)
        ).fetchone()[0],
        "study_record": conn.execute(
            "SELECT COUNT(*) FROM study_record WHERE course_id = ?", (course_id,)
        ).fetchone()[0],
        "material": conn.execute(
            "SELECT COUNT(*) FROM material WHERE course_id = ?", (course_id,)
        ).fetchone()[0],
    }


def list_courses_with_progress(conn: sqlite3.Connection) -> list[dict]:
    """课程列表 + 章节进度 + 累计学习时长，全部实时聚合。"""
    rows = conn.execute(
        """
        SELECT c.id, c.name, c.teacher, c.description, c.created_at,
               COUNT(ch.id) AS chapter_total,
               COALESCE(SUM(ch.is_done), 0) AS chapter_done,
               (SELECT COUNT(*) FROM study_record r WHERE r.course_id = c.id)
                   AS record_count,
               (SELECT COALESCE(SUM(r.duration_min), 0) FROM study_record r
                WHERE r.course_id = c.id) AS total_minutes
        FROM course c
        LEFT JOIN chapter ch ON ch.course_id = c.id
        GROUP BY c.id, c.name, c.teacher, c.description, c.created_at
        ORDER BY c.id ASC
        """
    ).fetchall()
    return [dict(row) for row in rows]


def get_course_progress(conn: sqlite3.Connection, course_id: int) -> dict | None:
    """单门课程的详情数据；不存在时返回 None。"""
    row = conn.execute(
        """
        SELECT c.id, c.name, c.teacher, c.description, c.created_at,
               COUNT(ch.id) AS chapter_total,
               COALESCE(SUM(ch.is_done), 0) AS chapter_done,
               (SELECT COUNT(*) FROM study_record r WHERE r.course_id = c.id)
                   AS record_count,
               (SELECT COALESCE(SUM(r.duration_min), 0) FROM study_record r
                WHERE r.course_id = c.id) AS total_minutes
        FROM course c
        LEFT JOIN chapter ch ON ch.course_id = c.id
        WHERE c.id = ?
        GROUP BY c.id, c.name, c.teacher, c.description, c.created_at
        """,
        (course_id,),
    ).fetchone()
    return dict(row) if row else None


# ---------- 章节 ----------


def list_chapters(conn: sqlite3.Connection, course_id: int) -> list[dict]:
    rows = conn.execute(
        """
        SELECT id, course_id, title, sort_order, is_done, completed_at, created_at
        FROM chapter
        WHERE course_id = ?
        ORDER BY sort_order ASC, id ASC
        """,
        (course_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def get_chapter(conn: sqlite3.Connection, chapter_id: int) -> dict | None:
    row = conn.execute(
        """
        SELECT id, course_id, title, sort_order, is_done, completed_at, created_at
        FROM chapter WHERE id = ?
        """,
        (chapter_id,),
    ).fetchone()
    return dict(row) if row else None


def create_chapter(
    conn: sqlite3.Connection,
    course_id: int,
    title: str,
    sort_order: int,
    created_at: str,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO chapter (course_id, title, sort_order, is_done, completed_at, created_at)
        VALUES (?, ?, ?, 0, NULL, ?)
        """,
        (course_id, title, sort_order, created_at),
    )
    return int(cur.lastrowid)


def update_chapter(
    conn: sqlite3.Connection, chapter_id: int, title: str, sort_order: int
) -> None:
    conn.execute(
        "UPDATE chapter SET title = ?, sort_order = ? WHERE id = ?",
        (title, sort_order, chapter_id),
    )


def delete_chapter(conn: sqlite3.Connection, chapter_id: int) -> None:
    conn.execute("DELETE FROM chapter WHERE id = ?", (chapter_id,))


def set_chapter_done(
    conn: sqlite3.Connection,
    chapter_id: int,
    is_done: bool,
    completed_at: str | None,
) -> None:
    conn.execute(
        "UPDATE chapter SET is_done = ?, completed_at = ? WHERE id = ?",
        (1 if is_done else 0, completed_at, chapter_id),
    )


# ---------- 学习记录 ----------


def list_records(conn: sqlite3.Connection, course_id: int) -> list[dict]:
    rows = conn.execute(
        """
        SELECT id, course_id, study_date, duration_min, note, created_at
        FROM study_record
        WHERE course_id = ?
        ORDER BY study_date DESC, id DESC
        """,
        (course_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def get_record(conn: sqlite3.Connection, record_id: int) -> dict | None:
    row = conn.execute(
        """
        SELECT id, course_id, study_date, duration_min, note, created_at
        FROM study_record WHERE id = ?
        """,
        (record_id,),
    ).fetchone()
    return dict(row) if row else None


def create_record(
    conn: sqlite3.Connection,
    course_id: int,
    study_date: str,
    duration_min: int,
    note: str | None,
    created_at: str,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO study_record (course_id, study_date, duration_min, note, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (course_id, study_date, duration_min, note, created_at),
    )
    return int(cur.lastrowid)


def update_record(
    conn: sqlite3.Connection,
    record_id: int,
    course_id: int,
    study_date: str,
    duration_min: int,
    note: str | None,
) -> None:
    conn.execute(
        """
        UPDATE study_record
        SET course_id = ?, study_date = ?, duration_min = ?, note = ?
        WHERE id = ?
        """,
        (course_id, study_date, duration_min, note, record_id),
    )


def delete_record(conn: sqlite3.Connection, record_id: int) -> None:
    conn.execute("DELETE FROM study_record WHERE id = ?", (record_id,))


def record_stats(conn: sqlite3.Connection, course_id: int) -> dict[str, int]:
    row = conn.execute(
        """
        SELECT COUNT(*) AS record_count,
               COALESCE(SUM(duration_min), 0) AS total_minutes
        FROM study_record WHERE course_id = ?
        """,
        (course_id,),
    ).fetchone()
    return {
        "record_count": int(row["record_count"]),
        "total_minutes": int(row["total_minutes"]),
    }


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


# ---------- 学习资料 ----------

_MATERIAL_SELECT = """
SELECT m.id, m.course_id, m.title, m.url, m.note, m.tags, m.created_at,
       c.name AS course_name
FROM material m
LEFT JOIN course c ON c.id = m.course_id
"""


def escape_like(keyword: str) -> str:
    """转义 LIKE 通配符；调用方需在 SQL 中声明 ESCAPE '\\'。"""
    return keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_materials(
    conn: sqlite3.Connection,
    keyword: str | None = None,
    course_id: int | None = None,
) -> list[dict]:
    """按关键词（名称 / 笔记 / 标签）与课程筛选资料，全部使用参数化查询。"""
    sql = _MATERIAL_SELECT
    conditions: list[str] = []
    params: list = []

    if keyword:
        like = f"%{escape_like(keyword)}%"
        conditions.append(
            "(m.title LIKE ? ESCAPE '\\' OR m.note LIKE ? ESCAPE '\\' "
            "OR m.tags LIKE ? ESCAPE '\\')"
        )
        params.extend((like, like, like))
    if course_id is not None:
        conditions.append("m.course_id = ?")
        params.append(course_id)

    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY m.created_at DESC, m.id DESC"
    return [dict(row) for row in conn.execute(sql, params).fetchall()]


def get_material(conn: sqlite3.Connection, material_id: int) -> dict | None:
    row = conn.execute(
        _MATERIAL_SELECT + " WHERE m.id = ?", (material_id,)
    ).fetchone()
    return dict(row) if row else None


def create_material(conn: sqlite3.Connection, data: dict, created_at: str) -> int:
    cur = conn.execute(
        """
        INSERT INTO material (course_id, title, url, note, tags, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            data["course_id"],
            data["title"],
            data["url"],
            data["note"],
            data["tags"],
            created_at,
        ),
    )
    return int(cur.lastrowid)


def update_material(conn: sqlite3.Connection, material_id: int, data: dict) -> None:
    conn.execute(
        """
        UPDATE material
        SET course_id = ?, title = ?, url = ?, note = ?, tags = ?
        WHERE id = ?
        """,
        (
            data["course_id"],
            data["title"],
            data["url"],
            data["note"],
            data["tags"],
            material_id,
        ),
    )


def delete_material(conn: sqlite3.Connection, material_id: int) -> None:
    conn.execute("DELETE FROM material WHERE id = ?", (material_id,))
