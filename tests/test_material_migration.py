"""CP5.1 v0 → v1 数据库增量迁移测试（仅使用临时数据库）。"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from conftest import build_app
from db import get_db, transaction

OLD_SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE course (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE
                CHECK (length(trim(name)) BETWEEN 1 AND 50),
    teacher     TEXT CHECK (teacher IS NULL OR length(teacher) <= 50),
    description TEXT CHECK (description IS NULL OR length(description) <= 200),
    created_at  TEXT NOT NULL
);

CREATE TABLE material (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id  INTEGER
               REFERENCES course(id) ON DELETE RESTRICT ON UPDATE CASCADE,
    title      TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 100),
    url        TEXT CHECK (url IS NULL OR length(url) <= 500),
    note       TEXT CHECK (note IS NULL OR length(note) <= 5000),
    tags       TEXT CHECK (tags IS NULL OR length(tags) <= 100),
    created_at TEXT NOT NULL
);

CREATE INDEX idx_material_course  ON material(course_id);
CREATE INDEX idx_material_created ON material(created_at DESC, id DESC);
"""

LEGACY_ROWS = [
    (
        1,
        "Flask 官方教程",
        "https://flask.palletsprojects.com",
        None,
        "Flask,后端",
        "2026-11-30T20:05:00+08:00",
    ),
    (2, "四级词汇整理", None, "abandon 放弃", "英语", "2026-11-30T21:10:00+08:00"),
    (2, "无网址资料", None, "只有笔记内容", "杂项", "2026-11-30T21:20:00+08:00"),
]


def _make_legacy_db(path: Path) -> None:
    conn = sqlite3.connect(str(path))
    try:
        conn.executescript(OLD_SCHEMA)
        conn.executemany(
            "INSERT INTO course (id, name, teacher, description, created_at) "
            "VALUES (?, ?, NULL, NULL, ?)",
            [(1, "数据结构", "2026-11-20T08:00:00+08:00"),
             (2, "大学英语", "2026-11-20T08:00:00+08:00")],
        )
        conn.executemany(
            "INSERT INTO material (course_id, title, url, note, tags, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            LEGACY_ROWS,
        )
        conn.commit()
    finally:
        conn.close()


def _rows(app):
    with app.app_context():
        return get_db().execute(
            "SELECT id, course_id, kind, title, url, note, tags, created_at "
            "FROM material ORDER BY id ASC"
        ).fetchall()


def _columns(path: Path) -> set[str]:
    conn = sqlite3.connect(str(path))
    try:
        return {row[1] for row in conn.execute("PRAGMA table_info(material)")}
    finally:
        conn.close()


def test_legacy_database_migrates_without_data_loss(tmp_path):
    db_path = tmp_path / "studydesk_test.db"
    _make_legacy_db(db_path)

    app = build_app(tmp_path, seed=False)
    rows = _rows(app)

    assert len(rows) == 3, "迁移前后资料条数必须一致"
    assert [row["id"] for row in rows] == [1, 2, 3]
    assert [row["title"] for row in rows] == [item[1] for item in LEGACY_ROWS]
    assert [row["created_at"] for row in rows] == [item[5] for item in LEGACY_ROWS]
    assert [row["tags"] for row in rows] == [item[4] for item in LEGACY_ROWS]
    assert [row["note"] for row in rows] == [item[3] for item in LEGACY_ROWS]
    # 有网址归为 link，无网址归为 note
    assert [row["kind"] for row in rows] == ["link", "note", "note"]

    columns = _columns(Path(app.config["DATABASE"]))
    for name in (
        "kind",
        "obsidian_url",
        "file_name",
        "original_name",
        "file_ext",
        "file_size",
        "content_text",
    ):
        assert name in columns

    with app.app_context():
        conn = get_db()
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        assert version == 1
        names = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index'"
            )
        }
        assert "idx_material_kind" in names
        assert "idx_material_file_name" in names
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        seq = conn.execute(
            "SELECT seq FROM sqlite_sequence WHERE name = 'material'"
        ).fetchone()[0]
        assert seq == 3


def test_migration_creates_backup_of_old_database(tmp_path):
    db_path = tmp_path / "studydesk_test.db"
    _make_legacy_db(db_path)

    app = build_app(tmp_path, seed=False)
    backups = list(tmp_path.glob("*.pre-cp5.1.bak"))
    assert len(backups) == 1
    assert "kind" not in _columns(backups[0])

    conn = sqlite3.connect(str(backups[0]))
    try:
        assert conn.execute("SELECT COUNT(*) FROM material").fetchone()[0] == 3
    finally:
        conn.close()
    assert Path(app.config["DATABASE"]) == db_path


def test_migration_is_idempotent_and_keeps_new_kinds(tmp_path):
    db_path = tmp_path / "studydesk_test.db"
    _make_legacy_db(db_path)

    app = build_app(tmp_path, seed=False)
    with app.app_context():
        conn = get_db()
        with transaction(conn):
            conn.execute(
                "UPDATE material SET kind = 'obsidian', obsidian_url = ? WHERE id = 2",
                ("obsidian://open?vault=V&file=n.md",),
            )

    second = build_app(tmp_path, seed=False)
    rows = _rows(second)
    assert [row["kind"] for row in rows] == ["link", "obsidian", "note"]
    with second.app_context():
        conn = get_db()
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
    # 不重复备份、不重复归类
    assert len(list(tmp_path.glob("*.pre-cp5.1.bak"))) == 1


def test_fresh_database_has_current_schema(empty_app):
    with empty_app.app_context():
        conn = get_db()
        columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(material)")
        }
        assert "kind" in columns
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
    assert list(Path(empty_app.config["DATABASE"]).parent.glob("*.pre-cp5.1.bak")) == []


def test_migration_does_not_touch_production_database():
    """静态保障：迁移只作用于当前配置的数据库路径。"""
    import inspect

    import db

    source = inspect.getsource(db.ensure_schema)
    assert 'app.config["DATABASE"]' in source
    assert "studydesk.db" not in source
