"""数据访问层：建表 DDL 与业务查询封装。

CP3 已提供课程（最小创建）与作业的 CRUD；
CP4 补充章节、学习记录与课程进度；
CP5 提供学习资料 CRUD 与检索；
CP5.1 扩展资料类型、文件元数据、Obsidian 链接与正文索引。
所有 SQL 均使用参数占位符，禁止拼接用户输入。
"""

from __future__ import annotations

import sqlite3

import config

TABLES = ("course", "chapter", "homework", "study_record", "material")

# 数据库结构版本：0 为 CP5 及以前（无资料类型字段），1 为 CP5.1
SCHEMA_VERSION = 1

MATERIAL_KINDS = ("link", "note", "obsidian", "file")

SCHEMA_SQL = f"""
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
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id     INTEGER
                  REFERENCES course(id) ON DELETE RESTRICT ON UPDATE CASCADE,
    kind          TEXT NOT NULL DEFAULT 'link'
                  CHECK (kind IN ('link', 'note', 'obsidian', 'file')),
    title         TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 100),
    url           TEXT CHECK (url IS NULL OR length(url) <= 500),
    obsidian_url  TEXT
                  CHECK (obsidian_url IS NULL OR length(obsidian_url) <= 500),
    file_name     TEXT CHECK (file_name IS NULL OR length(file_name) <= 200),
    original_name TEXT
                  CHECK (original_name IS NULL OR length(original_name) <= 255),
    file_ext      TEXT CHECK (file_ext IS NULL OR length(file_ext) <= 10),
    file_size     INTEGER
                  CHECK (file_size IS NULL OR
                         (file_size >= 0 AND file_size <= {config.MAX_FILE_BYTES})),
    content_text  TEXT
                  CHECK (content_text IS NULL OR
                         length(content_text) <= {config.CONTENT_INDEX_CHARS}),
    note          TEXT CHECK (note IS NULL OR length(note) <= 5000),
    tags          TEXT CHECK (tags IS NULL OR length(tags) <= 100),
    created_at    TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_chapter_course_sort  ON chapter(course_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_homework_due         ON homework(due_at);
CREATE INDEX IF NOT EXISTS idx_homework_course      ON homework(course_id);
CREATE INDEX IF NOT EXISTS idx_homework_done        ON homework(is_done);
CREATE INDEX IF NOT EXISTS idx_record_course_date   ON study_record(course_id, study_date DESC);
CREATE INDEX IF NOT EXISTS idx_material_course      ON material(course_id);
CREATE INDEX IF NOT EXISTS idx_material_created     ON material(created_at DESC, id DESC);
"""

# 依赖 CP5.1 新列的索引必须放在迁移之后执行，旧库不会因缺列而报错
MATERIAL_INDEX_SQL = """
CREATE UNIQUE INDEX IF NOT EXISTS idx_material_file_name ON material(file_name);
CREATE INDEX IF NOT EXISTS idx_material_kind ON material(kind);
"""

# CP5.1 增量迁移：按列声明 ADD COLUMN，已有列自动跳过
MATERIAL_V1_COLUMNS: dict[str, str] = {
    "kind": "TEXT NOT NULL DEFAULT 'link' "
    "CHECK (kind IN ('link', 'note', 'obsidian', 'file'))",
    "obsidian_url": "TEXT CHECK (obsidian_url IS NULL OR length(obsidian_url) <= 500)",
    "file_name": "TEXT CHECK (file_name IS NULL OR length(file_name) <= 200)",
    "original_name": "TEXT CHECK (original_name IS NULL OR length(original_name) <= 255)",
    "file_ext": "TEXT CHECK (file_ext IS NULL OR length(file_ext) <= 10)",
    "file_size": "INTEGER CHECK (file_size IS NULL OR "
    f"(file_size >= 0 AND file_size <= {config.MAX_FILE_BYTES}))",
    "content_text": "TEXT CHECK (content_text IS NULL OR "
    f"length(content_text) <= {config.CONTENT_INDEX_CHARS})",
}


def material_alter_sql(column: str) -> str:
    """返回给定新列的 ALTER TABLE 语句；列名来自内部白名单。"""
    definition = MATERIAL_V1_COLUMNS.get(column)
    if definition is None:
        raise ValueError(f"未知资料字段：{column}")
    return f"ALTER TABLE material ADD COLUMN {column} {definition}"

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
SELECT m.id, m.course_id, m.kind, m.title, m.url, m.obsidian_url,
       m.file_name, m.original_name, m.file_ext, m.file_size,
       m.content_text, m.note, m.tags, m.created_at,
       c.name AS course_name
FROM material m
LEFT JOIN course c ON c.id = m.course_id
"""


def escape_like(keyword: str) -> str:
    """转义 LIKE 通配符；调用方需在 SQL 中声明 ESCAPE '\\'。"""
    return keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _material_conditions(
    keyword: str | None = None,
    course_id: int | None = None,
    kind: str | None = None,
) -> tuple[list[str], list]:
    """构造资料检索条件；关键词覆盖名称、笔记、标签与正文索引。"""
    conditions: list[str] = []
    params: list = []

    if keyword:
        like = f"%{escape_like(keyword)}%"
        conditions.append(
            "(m.title LIKE ? ESCAPE '\\' OR m.note LIKE ? ESCAPE '\\' "
            "OR m.tags LIKE ? ESCAPE '\\' OR m.content_text LIKE ? ESCAPE '\\')"
        )
        params.extend((like, like, like, like))
    if course_id is not None:
        conditions.append("m.course_id = ?")
        params.append(course_id)
    if kind:
        conditions.append("m.kind = ?")
        params.append(kind)
    return conditions, params


def count_materials(
    conn: sqlite3.Connection,
    keyword: str | None = None,
    course_id: int | None = None,
    kind: str | None = None,
) -> int:
    """当前筛选条件下的资料总数，用于分页。"""
    conditions, params = _material_conditions(keyword, course_id, kind)
    sql = "SELECT COUNT(*) FROM material m"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    return int(conn.execute(sql, params).fetchone()[0])


def list_materials(
    conn: sqlite3.Connection,
    keyword: str | None = None,
    course_id: int | None = None,
    kind: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[dict]:
    """按关键词、课程与类型筛选资料；稳定排序 created_at DESC, id DESC。"""
    sql = _MATERIAL_SELECT
    conditions, params = _material_conditions(keyword, course_id, kind)
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY m.created_at DESC, m.id DESC"
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        params.extend((int(limit), int(offset)))
    return [dict(row) for row in conn.execute(sql, params).fetchall()]


RECENT_MATERIAL_LIMIT = 5


def list_recent_materials(
    conn: sqlite3.Connection, limit: int = RECENT_MATERIAL_LIMIT
) -> list[dict]:
    """首页最近资料：复用列表查询的稳定排序 created_at DESC, id DESC。"""
    return list_materials(conn, limit=limit)


def get_material(conn: sqlite3.Connection, material_id: int) -> dict | None:
    row = conn.execute(
        _MATERIAL_SELECT + " WHERE m.id = ?", (material_id,)
    ).fetchone()
    return dict(row) if row else None


def create_material(conn: sqlite3.Connection, data: dict, created_at: str) -> int:
    cur = conn.execute(
        """
        INSERT INTO material (
            course_id, kind, title, url, obsidian_url,
            file_name, original_name, file_ext, file_size,
            content_text, note, tags, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            data["course_id"],
            data["kind"],
            data["title"],
            data["url"],
            data["obsidian_url"],
            data["file_name"],
            data["original_name"],
            data["file_ext"],
            data["file_size"],
            data["content_text"],
            data["note"],
            data["tags"],
            created_at,
        ),
    )
    return int(cur.lastrowid)


def update_material(conn: sqlite3.Connection, material_id: int, data: dict) -> None:
    """更新可编辑字段；资料类型与附件元数据创建后不可通过表单更改。"""
    conn.execute(
        """
        UPDATE material
        SET course_id = ?, title = ?, url = ?, obsidian_url = ?,
            note = ?, tags = ?
        WHERE id = ?
        """,
        (
            data["course_id"],
            data["title"],
            data["url"],
            data["obsidian_url"],
            data["note"],
            data["tags"],
            material_id,
        ),
    )


def delete_material(conn: sqlite3.Connection, material_id: int) -> None:
    conn.execute("DELETE FROM material WHERE id = ?", (material_id,))


def list_stored_file_names(conn: sqlite3.Connection) -> list[str]:
    """所有已保存到上传目录的相对文件名，供清理脚本使用。"""
    rows = conn.execute(
        "SELECT file_name FROM material WHERE file_name IS NOT NULL"
    ).fetchall()
    return [row[0] for row in rows]
