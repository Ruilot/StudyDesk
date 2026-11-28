"""CP5.1 文件上传、预览下载、安全隔离与一致性。"""

from __future__ import annotations

import io
import sqlite3
import zipfile
from pathlib import Path

import pytest

import config
import models
import routes.materials as materials_routes
import services.storage as storage
from conftest import build_app, get_csrf
from db import get_db, transaction
from scripts import seed_test_data


def _pdf_bytes(extra: bytes = b"") -> bytes:
    return b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n" + extra


def _office_bytes(part: str, extra: bytes = b"") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr(part, "<doc/>")
        if extra:
            archive.writestr("extra.bin", extra)
    return buffer.getvalue()


def _upload(client, files, course="", tags="", expect=302):
    token = get_csrf(client, "/materials/import")
    data = {
        "csrf_token": token,
        "course_id": course,
        "tags": tags,
        "files": [(io.BytesIO(content), name) for name, content in files],
    }
    resp = client.post(
        "/materials/import", data=data, content_type="multipart/form-data"
    )
    if expect is not None:
        assert resp.status_code == expect
    return resp


def _file_rows(app):
    with app.app_context():
        return get_db().execute(
            "SELECT id, kind, title, file_name, original_name, file_ext, file_size, "
            "content_text FROM material WHERE kind = 'file' ORDER BY id ASC"
        ).fetchall()


def _stored(app, relative: str) -> Path:
    return Path(app.config["UPLOAD_DIR"]) / relative


def _course_id(app, name="数据结构"):
    with app.app_context():
        row = get_db().execute(
            "SELECT id FROM course WHERE name = ?", (name,)
        ).fetchone()
    return row["id"]


# ---------- 上传 ----------


def test_upload_single_pdf(app, client):
    course_id = _course_id(app)
    _upload(client, [("讲义.pdf", _pdf_bytes())], course=str(course_id), tags="课件")

    rows = _file_rows(app)
    assert len(rows) == 1
    row = rows[0]
    assert row["title"] == "讲义"
    assert row["original_name"] == "讲义.pdf"
    assert row["file_ext"] == "pdf"
    assert row["file_size"] > 0
    assert row["file_name"].endswith(".pdf")
    assert _stored(app, row["file_name"]).is_file()
    assert Path(app.config["UPLOAD_DIR"]) == Path(app.config["UPLOAD_DIR"]).resolve()
    assert str(_stored(app, row["file_name"])).startswith(
        str(Path(app.config["UPLOAD_DIR"]))
    )

    html = client.get("/materials").get_data(as_text=True)
    assert "讲义" in html
    assert "PDF" in html


def test_batch_upload_three_files(app, client):
    course_id = _course_id(app)
    _upload(
        client,
        [
            ("第一章.pdf", _pdf_bytes()),
            ("笔记.md", "# 标题\n量子纠缠与信息传递".encode("utf-8")),
            ("报告.docx", _office_bytes("word/document.xml")),
        ],
        course=str(course_id),
        tags="批量,期末",
    )

    rows = _file_rows(app)
    assert [row["file_ext"] for row in rows] == ["pdf", "md", "docx"]
    assert all(row["file_name"] for row in rows)
    assert len({row["file_name"] for row in rows}) == 3
    assert all(_stored(app, row["file_name"]).is_file() for row in rows)
    assert rows[1]["content_text"].startswith("# 标题")

    html = client.get("/materials").get_data(as_text=True)
    assert "批量" in html
    assert "期末" in html


def test_unsupported_type_rejects_whole_batch(app, client):
    before = len(_file_rows(app))
    resp = _upload(
        client,
        [("正常.pdf", _pdf_bytes()), ("木马.exe", b"MZ\x90\x00")],
        expect=200,
    )
    html = resp.get_data(as_text=True)
    assert "不支持的文件类型" in html
    assert "整批未导入" in html
    assert len(_file_rows(app)) == before


def test_script_and_html_files_rejected(app, client):
    for name, content in (
        ("页面.html", b"<html><script>alert(1)</script></html>"),
        ("脚本.js", b"alert(1)"),
        ("图标.svg", b"<svg onload=alert(1)>"),
    ):
        resp = _upload(client, [(name, content)], expect=200)
        assert "不支持的文件类型" in resp.get_data(as_text=True)
    assert _file_rows(app) == []


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("假.pdf", b"not a pdf", "文件内容不是有效的 PDF"),
        (
            "假.docx",
            b"PK\x03\x04" + b"\x00" * 32,
            "文件内容不是有效的 Office 文档",
        ),
        (
            "空壳.xlsx",
            _office_bytes("ppt/presentation.xml"),
            "文件内容不是有效的 Office 文档",
        ),
        ("二进制.txt", b"abc\x00def", "文本文件包含二进制内容"),
        ("空.md", b"", "文件内容为空"),
    ],
)
def test_content_signature_checks(app, client, name, content, message):
    resp = _upload(client, [(name, content)], expect=200)
    assert message in resp.get_data(as_text=True)
    assert _file_rows(app) == []


def test_valid_office_variants_accepted(app, client):
    _upload(
        client,
        [
            ("表格.xlsx", _office_bytes("xl/workbook.xml")),
            ("演示.pptx", _office_bytes("ppt/presentation.xml")),
        ],
    )
    assert [row["file_ext"] for row in _file_rows(app)] == ["xlsx", "pptx"]


def test_file_size_limit_uses_configuration(tmp_path):
    app = build_app(tmp_path, MAX_FILE_BYTES=1024)
    client = app.test_client()
    resp = _upload(client, [("大.pdf", _pdf_bytes(b"0" * 4096))], expect=200)
    assert "超过单文件" in resp.get_data(as_text=True)
    assert _file_rows(app) == []


def test_database_constraint_matches_config(app):
    """数据库 file_size 约束与配置常量保持一致。"""
    with app.app_context():
        conn = get_db()
        with pytest.raises(sqlite3.IntegrityError):
            with transaction(conn):
                conn.execute(
                    "INSERT INTO material (kind, title, file_name, original_name, "
                    "file_ext, file_size, created_at) VALUES ('file', '超限', 'x.pdf', "
                    "'x.pdf', 'pdf', ?, '2026-12-01T20:00:00+08:00')",
                    (config.MAX_FILE_BYTES + 1,),
                )


def test_duplicate_names_get_distinct_storage(app, client):
    _upload(client, [("同名.pdf", _pdf_bytes(b"v1"))])
    _upload(client, [("同名.pdf", _pdf_bytes(b"v2"))])

    rows = _file_rows(app)
    assert len(rows) == 2
    assert rows[0]["original_name"] == rows[1]["original_name"] == "同名.pdf"
    assert rows[0]["file_name"] != rows[1]["file_name"]
    assert _stored(app, rows[0]["file_name"]).read_bytes() != _stored(
        app, rows[1]["file_name"]
    ).read_bytes()


def test_markdown_keeps_full_copy_but_index_truncated(tmp_path):
    app = build_app(tmp_path, CONTENT_INDEX_CHARS=20)
    client = app.test_client()
    body = ("开头" + "内容" * 100).encode("utf-8")
    _upload(client, [("长笔记.md", body)])

    row = _file_rows(app)[0]
    assert len(row["content_text"]) == 20
    stored = _stored(app, row["file_name"]).read_bytes()
    assert stored == body  # 正文索引截断不影响文件完整保存


def test_upload_requires_csrf(app, client):
    before = len(_file_rows(app))
    resp = client.post(
        "/materials/import",
        data={"files": (io.BytesIO(_pdf_bytes()), "无令牌.pdf")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 400
    assert len(_file_rows(app)) == before


def test_import_invalid_course(app, client):
    resp = _upload(client, [("讲义.pdf", _pdf_bytes())], course="9999", expect=200)
    assert "请选择有效的课程" in resp.get_data(as_text=True)
    assert _file_rows(app) == []


def test_import_file_count_limit(tmp_path):
    app = build_app(tmp_path, MAX_FILES_PER_UPLOAD=2)
    client = app.test_client()
    resp = _upload(
        client,
        [("a.pdf", _pdf_bytes()), ("b.pdf", _pdf_bytes()), ("c.pdf", _pdf_bytes())],
        expect=200,
    )
    assert "一次最多导入 2 个文件" in resp.get_data(as_text=True)
    assert _file_rows(app) == []


# ---------- 预览与下载 ----------


def test_pdf_preview_and_download(app, client):
    _upload(client, [("讲义.pdf", _pdf_bytes())])
    material_id = _file_rows(app)[0]["id"]

    download = client.get(f"/materials/{material_id}/download")
    assert download.status_code == 200
    assert download.mimetype == "application/pdf"
    assert "attachment" in download.headers["Content-Disposition"]

    preview = client.get(f"/materials/{material_id}/preview")
    assert preview.status_code == 200
    assert preview.mimetype == "application/pdf"
    assert "inline" in preview.headers["Content-Disposition"]
    assert preview.headers["X-Content-Type-Options"] == "nosniff"


def test_office_only_download(app, client):
    _upload(client, [("报告.docx", _office_bytes("word/document.xml"))])
    material_id = _file_rows(app)[0]["id"]
    assert client.get(f"/materials/{material_id}/preview").status_code == 404
    assert client.get(f"/materials/{material_id}/download").status_code == 200


def test_text_preview_escaped_and_body_search(app, client):
    content = "<script>alert('x')</script>\n量子纠缠实验记录".encode("utf-8")
    _upload(client, [("实验笔记.md", content)])
    row = _file_rows(app)[0]

    html = client.get(f"/materials/{row['id']}/preview").get_data(as_text=True)
    assert "<script>alert('x')</script>" not in html
    assert "&lt;script&gt;" in html
    assert "量子纠缠实验记录" in html

    searched = client.get("/materials", query_string={"q": "量子纠缠"}).get_data(
        as_text=True
    )
    assert "实验笔记" in searched
    assert "未找到匹配资料" not in searched


def test_download_rejects_traversal(app, client):
    secret = Path(app.config["UPLOAD_DIR"]).parent / "secret.txt"
    secret.write_text("不该被读到", encoding="utf-8")
    with app.app_context():
        conn = get_db()
        with transaction(conn):
            cursor = conn.execute(
                "INSERT INTO material (kind, title, file_name, original_name, "
                "file_ext, file_size, created_at) VALUES "
                "('file', '越界', '../secret.txt', 'secret.txt', 'txt', 10, "
                "'2026-12-01T20:00:00+08:00')"
            )
            material_id = cursor.lastrowid
    assert client.get(f"/materials/{material_id}/download").status_code == 404
    assert client.get(f"/materials/{material_id}/preview").status_code == 404


def test_non_file_material_has_no_download(client):
    assert client.get("/materials/1/download").status_code == 404
    assert client.get("/materials/1/preview").status_code == 404


# ---------- 删除与一致性 ----------


def test_delete_removes_copy_but_not_source(app, client):
    source = Path(app.config["UPLOAD_DIR"]).parent / "原始讲义.pdf"
    source.write_bytes(_pdf_bytes())
    _upload(client, [("原始讲义.pdf", _pdf_bytes())])
    row = _file_rows(app)[0]
    stored = _stored(app, row["file_name"])
    assert stored.is_file()

    token = get_csrf(client, "/materials")
    resp = client.post(
        f"/materials/{row['id']}/delete",
        data={"csrf_token": token},
    )
    assert resp.status_code == 302
    assert _file_rows(app) == []
    assert not stored.exists()
    assert source.exists(), "删除 StudyDesk 副本不应影响用户电脑上的原始文件"


def test_delete_cleanup_failure_reports_warning(app, client, monkeypatch):
    _upload(client, [("讲义.pdf", _pdf_bytes())])
    row = _file_rows(app)[0]
    monkeypatch.setattr(
        materials_routes.storage,
        "delete_stored_file",
        lambda *args, **kwargs: (False, "文件被占用"),
    )
    token = get_csrf(client, "/materials")
    resp = client.post(
        f"/materials/{row['id']}/delete",
        data={"csrf_token": token},
        follow_redirects=True,
    )
    html = resp.get_data(as_text=True)
    assert "清理失败" in html
    assert "及其文件副本" not in html


def test_database_failure_cleans_saved_files(app, client, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("模拟数据库写入失败")

    monkeypatch.setattr(materials_routes.models, "create_material", boom)
    resp = _upload(client, [("讲义.pdf", _pdf_bytes())], expect=200)
    assert "本次文件已回滚清理" in resp.get_data(as_text=True)

    upload_root = Path(app.config["UPLOAD_DIR"])
    leftovers = [path for path in upload_root.rglob("*") if path.is_file()]
    assert leftovers == []


# ---------- 隔离与持久化 ----------


def test_upload_directory_is_isolated(tmp_path):
    app = build_app(tmp_path)
    client = app.test_client()
    _upload(client, [("隔离.pdf", _pdf_bytes())])
    upload_dir = Path(app.config["UPLOAD_DIR"]).resolve()
    prod_upload = (Path(app.root_path) / "instance" / "uploads").resolve()
    assert upload_dir.is_relative_to(tmp_path.resolve())
    assert upload_dir != prod_upload

    row = _file_rows(app)[0]
    stored = _stored(app, row["file_name"]).resolve()
    assert stored.is_relative_to(upload_dir)
    assert not stored.is_relative_to(prod_upload)


def test_test_mode_refuses_production_upload_dir(tmp_path, monkeypatch):
    prod = (Path(__file__).resolve().parents[1] / "instance" / "uploads").resolve()
    from config import ConfigError

    with pytest.raises(ConfigError):
        build_app(tmp_path, UPLOAD_DIR=str(prod))


def test_uploaded_file_persists_across_restart(tmp_path):
    first = build_app(tmp_path)
    first_client = first.test_client()
    _upload(first_client, [("持久化.pdf", _pdf_bytes())])
    with first.app_context():
        row = get_db().execute(
            "SELECT id, file_name FROM material WHERE kind = 'file'"
        ).fetchone()

    second = build_app(tmp_path, seed=False)
    second_client = second.test_client()
    assert _stored(second, row["file_name"]).is_file()
    assert second_client.get(f"/materials/{row['id']}/download").status_code == 200


def test_request_body_limit_returns_413(tmp_path):
    app = build_app(tmp_path, MAX_CONTENT_LENGTH=2048)
    client = app.test_client()
    token = get_csrf(client, "/materials/import")
    resp = client.post(
        "/materials/import",
        data={
            "csrf_token": token,
            "files": (io.BytesIO(_pdf_bytes(b"0" * 8192)), "超大.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert resp.status_code == 413
    assert "上传内容超过单次请求上限" in resp.get_data(as_text=True)


def test_seed_cleanup_only_touches_test_uploads(tmp_path):
    app = build_app(tmp_path)
    client = app.test_client()
    _upload(client, [("种子附件.pdf", _pdf_bytes())])
    upload_root = Path(app.config["UPLOAD_DIR"])
    orphan = upload_root / "2026" / "12" / ("a" * 32 + ".pdf")
    orphan.parent.mkdir(parents=True, exist_ok=True)
    orphan.write_bytes(_pdf_bytes())
    keep = upload_root / "keep.txt"
    keep.write_text("手工放入的文件", encoding="utf-8")
    with app.app_context():
        conn = get_db()
        removed = seed_test_data.cleanup_test_uploads(conn, upload_root)
    # 引用的副本 + 符合系统命名规则的遗留附件
    assert removed == 2
    assert not orphan.exists()
    assert keep.is_file(), "非系统命名的文件不应被清理"


def test_seed_cleanup_refuses_production_dir(tmp_path):
    prod = (Path(__file__).resolve().parents[1] / "instance" / "uploads").resolve()
    with pytest.raises(seed_test_data.SeedRefused):
        seed_test_data.cleanup_test_uploads(None, prod)


# ---------- 文件名 XSS ----------


def test_original_filename_escaped(app, client):
    name = '<img src=x onerror=alert(1)>.pdf'
    _upload(client, [(name, _pdf_bytes())])
    row = _file_rows(app)[0]
    assert row["original_name"] == name

    for path in ("/materials", f"/materials/{row['id']}"):
        html = client.get(path).get_data(as_text=True)
        assert "<img src=x onerror=alert(1)>" not in html
        assert "&lt;img src=x onerror=alert(1)&gt;" in html
