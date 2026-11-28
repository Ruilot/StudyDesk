"""种子脚本：安全校验、重复执行一致性与字段基线。"""

from __future__ import annotations

import hashlib
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

import models
from conftest import ROOT
from db import connect
from scripts.seed_test_data import SeedRefused, resolve_target

SCRIPT = ROOT / "scripts" / "seed_test_data.py"


def test_requires_test_mode(tmp_path):
    env = {"STUDYDESK_DB": str(tmp_path / "studydesk_test.db")}
    with pytest.raises(SeedRefused, match="测试模式"):
        resolve_target(env)


def test_requires_explicit_database(tmp_path):
    env = {"STUDYDESK_TEST_MODE": "1"}
    with pytest.raises(SeedRefused, match="STUDYDESK_DB"):
        resolve_target(env)


def test_refuses_production_database():
    env = {
        "STUDYDESK_TEST_MODE": "1",
        "STUDYDESK_DB": str(ROOT / "instance" / "studydesk.db"),
    }
    with pytest.raises(SeedRefused, match="正式数据库"):
        resolve_target(env)


def test_requires_test_filename_suffix(tmp_path):
    env = {
        "STUDYDESK_TEST_MODE": "1",
        "STUDYDESK_DB": str(tmp_path / "studydesk.db"),
    }
    with pytest.raises(SeedRefused, match="_test.db"):
        resolve_target(env)


def _run_seed(db_path: Path, test_mode: str = "1") -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["STUDYDESK_TEST_MODE"] = test_mode
    env["STUDYDESK_DB"] = str(db_path)
    # 上传目录同样隔离到临时目录，避免测试清理到 instance/uploads_test
    env["STUDYDESK_UPLOAD_DIR"] = str(db_path.parent / "uploads")
    env.pop("STUDYDESK_NOW", None)
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def _counts(db_path: Path) -> dict[str, int]:
    conn = connect(str(db_path))
    try:
        return {name: models.count(conn, name) for name in models.TABLES}
    finally:
        conn.close()


def test_script_refuses_without_test_mode(tmp_path):
    db_path = tmp_path / "refused_test.db"
    result = _run_seed(db_path, test_mode="0")
    assert result.returncode == 1
    assert "测试模式" in result.stderr
    assert not db_path.exists()


def test_script_refuses_production_db_untouched(tmp_path):
    prod = ROOT / "instance" / "studydesk.db"
    before = None
    if prod.exists():
        before = hashlib.sha256(prod.read_bytes()).hexdigest()

    result = _run_seed(prod)

    assert result.returncode == 1
    assert "正式数据库" in result.stderr
    if before is not None:
        assert hashlib.sha256(prod.read_bytes()).hexdigest() == before


def test_seed_is_repeatable(tmp_path):
    db_path = tmp_path / "studydesk_test.db"

    first = _run_seed(db_path)
    assert first.returncode == 0, first.stderr
    counts_first = _counts(db_path)
    assert counts_first == {
        "course": 2,
        "chapter": 3,
        "homework": 4,
        "study_record": 1,
        "material": 2,
    }

    second = _run_seed(db_path)
    assert second.returncode == 0, second.stderr
    assert _counts(db_path) == counts_first

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        names = [row["name"] for row in conn.execute("SELECT name FROM course ORDER BY id")]
        assert names == ["数据结构", "大学英语"]

        due = conn.execute(
            "SELECT due_at, is_done FROM homework WHERE title = ?", ("实验报告1",)
        ).fetchone()
        assert due["due_at"] == "2026-12-01T22:00:00+08:00"
        assert due["is_done"] == 0

        done_chapters = conn.execute(
            "SELECT COUNT(*) FROM chapter WHERE is_done = 1"
        ).fetchone()[0]
        assert done_chapters == 1

        record = conn.execute(
            "SELECT study_date, duration_min FROM study_record"
        ).fetchone()
        assert record["study_date"] == "2026-12-01"
        assert record["duration_min"] == 60

        materials = conn.execute(
            "SELECT title FROM material ORDER BY created_at, id"
        ).fetchall()
        assert [row["title"] for row in materials] == ["Flask 官方教程", "四级词汇整理"]
    finally:
        conn.close()
