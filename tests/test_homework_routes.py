"""作业管理路由：CRUD、校验、排序筛选、状态边界、CSRF 与持久化。"""

from __future__ import annotations

import re

import pytest

import db
import models
from app import create_app
from conftest import FIXED_NOW, build_app, get_csrf, post_form


def _db_count(app, table="homework"):
    with app.app_context():
        return models.count(db.get_db(), table)


def _homework_id(app, title):
    with app.app_context():
        row = db.get_db().execute(
            "SELECT id FROM homework WHERE title = ?", (title,)
        ).fetchone()
        return row["id"]


def _course_id(app, name="数据结构"):
    with app.app_context():
        row = db.get_db().execute(
            "SELECT id FROM course WHERE name = ?", (name,)
        ).fetchone()
        return row["id"]


def _row_count(html):
    return len(re.findall(r'class="badge status-', html))


def test_list_default_ascending_order(client):
    html = client.get("/homework").get_data(as_text=True)
    order = ["习题3", "随堂测验", "实验报告1", "读书笔记"]
    positions = [html.index(title) for title in order]
    assert positions == sorted(positions)


def test_list_descending_order(client):
    html = client.get("/homework?sort=desc").get_data(as_text=True)
    order = ["读书笔记", "实验报告1", "随堂测验", "习题3"]
    positions = [html.index(title) for title in order]
    assert positions == sorted(positions)


def test_invalid_query_params_fallback(client):
    html = client.get("/homework?status=bogus&sort=bogus").get_data(as_text=True)
    assert _row_count(html) == 4
    assert html.index("习题3") < html.index("实验报告1")


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("all", 4),
        ("incomplete", 3),
        ("normal", 1),
        ("due_soon", 1),
        ("overdue", 1),
        ("done", 1),
    ],
)
def test_status_filter(client, status, expected):
    html = client.get(f"/homework?status={status}").get_data(as_text=True)
    assert _row_count(html) == expected


def test_course_filter(client, app):
    c1 = _course_id(app, "数据结构")
    c2 = _course_id(app, "大学英语")

    html1 = client.get(f"/homework?course={c1}").get_data(as_text=True)
    assert _row_count(html1) == 2
    assert "实验报告1" in html1 and "习题3" in html1
    assert "读书笔记" not in html1

    html2 = client.get(f"/homework?course={c2}").get_data(as_text=True)
    assert _row_count(html2) == 2
    assert "读书笔记" in html2 and "随堂测验" in html2


def test_course_filter_without_homework_shows_filtered_empty(client, app):
    with app.app_context():
        conn = db.get_db()
        with db.transaction(conn):
            conn.execute(
                "INSERT INTO course (name, teacher, description, created_at) VALUES (?, ?, ?, ?)",
                ("空课程", None, None, "2026-12-01T20:00:00+08:00"),
            )
        course_id = conn.execute(
            "SELECT id FROM course WHERE name = ?", ("空课程",)
        ).fetchone()["id"]

    html = client.get(f"/homework?course={course_id}").get_data(as_text=True)
    assert "没有符合当前筛选条件的作业" in html
    assert "还没有作业" not in html


def test_create_homework(client, app):
    c1 = _course_id(app)
    resp = post_form(
        client,
        "/homework/new",
        {
            "title": "新建作业",
            "course_id": str(c1),
            "due_at": "2026-12-05T10:00",
            "priority": "低",
            "note": "测试备注",
        },
    )
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/homework")

    with app.app_context():
        row = db.get_db().execute(
            "SELECT * FROM homework WHERE title = ?", ("新建作业",)
        ).fetchone()
    assert row["due_at"] == "2026-12-05T10:00:00+08:00"
    assert row["priority"] == "低"
    assert row["is_done"] == 0
    assert _db_count(app) == 5

    html = client.get("/homework").get_data(as_text=True)
    assert "新建作业" in html


def _valid_payload(app):
    return {
        "title": "保留中的作业",
        "course_id": str(_course_id(app)),
        "due_at": "2026-12-05T10:00",
        "priority": "中",
        "note": "保留的备注",
    }


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("title", "", "作业名称不能为空"),
        ("title", "   ", "作业名称不能为空"),
        ("title", "x" * 101, "作业名称不能超过 100 个字符"),
        ("course_id", "", "请选择所属课程"),
        ("course_id", "9999", "请选择有效的课程"),
        ("due_at", "", "截止时间不能为空"),
        ("due_at", "2026-13-45", "截止时间格式不正确"),
        ("due_at", "abc", "截止时间格式不正确"),
        ("due_at", "2026-12-01T25:00", "截止时间格式不正确"),
        ("priority", "紧急", "优先级取值不正确"),
        ("note", "n" * 501, "备注不能超过 500 个字符"),
    ],
)
def test_create_validation(client, app, field, value, message):
    before = _db_count(app)
    payload = _valid_payload(app)
    payload[field] = value

    resp = post_form(client, "/homework/new", payload)
    html = resp.get_data(as_text=True)

    assert resp.status_code == 200
    assert message in html
    assert _db_count(app) == before
    if field != "title":
        assert 'value="保留中的作业"' in html


def test_edit_form_prefilled(client, app):
    homework_id = _homework_id(app, "实验报告1")
    html = client.get(f"/homework/{homework_id}/edit").get_data(as_text=True)
    assert 'value="实验报告1"' in html
    assert 'value="2026-12-01T22:00"' in html
    assert 'value="高"' in html


def test_edit_homework(client, app):
    homework_id = _homework_id(app, "实验报告1")
    c1 = _course_id(app)
    resp = post_form(
        client,
        f"/homework/{homework_id}/edit",
        {
            "title": "实验报告1（修订）",
            "course_id": str(c1),
            "due_at": "2026-12-01T22:00",
            "priority": "低",
            "note": "第一章",
        },
    )
    assert resp.status_code == 302

    with app.app_context():
        row = db.get_db().execute(
            "SELECT * FROM homework WHERE id = ?", (homework_id,)
        ).fetchone()
    assert row["title"] == "实验报告1（修订）"
    assert row["priority"] == "低"
    assert row["note"] == "第一章"

    html = client.get(f"/homework/{homework_id}/edit").get_data(as_text=True)
    assert 'value="实验报告1（修订）"' in html


def test_delete_requires_post(client, app):
    homework_id = _homework_id(app, "读书笔记")
    token = get_csrf(client, "/homework")

    resp = client.get(f"/homework/{homework_id}/delete")
    assert resp.status_code == 405
    assert _db_count(app) == 4

    resp = client.post(
        f"/homework/{homework_id}/delete", data={"csrf_token": token}
    )
    assert resp.status_code == 302
    assert _db_count(app) == 3
    assert client.get(f"/homework/{homework_id}/edit").status_code == 404


def test_toggle_done_and_back(client, app):
    homework_id = _homework_id(app, "习题3")
    token = get_csrf(client, "/homework")

    client.post(f"/homework/{homework_id}/toggle", data={"csrf_token": token})
    with app.app_context():
        assert db.get_db().execute(
            "SELECT is_done FROM homework WHERE id = ?", (homework_id,)
        ).fetchone()["is_done"] == 1

    done_html = client.get("/homework?status=done").get_data(as_text=True)
    assert "习题3" in done_html
    overdue_html = client.get("/homework?status=overdue").get_data(as_text=True)
    assert "习题3" not in overdue_html

    client.post(f"/homework/{homework_id}/toggle", data={"csrf_token": token})
    with app.app_context():
        assert db.get_db().execute(
            "SELECT is_done FROM homework WHERE id = ?", (homework_id,)
        ).fetchone()["is_done"] == 0
    assert "习题3" in client.get("/homework?status=overdue").get_data(as_text=True)


def test_completed_homework_shows_no_deadline_warning(client):
    html = client.get("/homework?status=done").get_data(as_text=True)
    assert "随堂测验" in html
    assert "逾期 " not in html
    assert "剩余 " not in html


def test_note_xss_escaped_in_edit_form(client, app):
    """备注虽只在编辑页渲染，也必须验证转义，不能用标题测试替代。"""
    c1 = _course_id(app)
    payload_note = "</textarea><script>alert('note')</script>"
    resp = post_form(
        client,
        "/homework/new",
        {
            "title": "备注转义作业",
            "course_id": str(c1),
            "due_at": "2026-12-04T09:00",
            "priority": "中",
            "note": payload_note,
        },
    )
    assert resp.status_code == 302

    with app.app_context():
        row = db.get_db().execute(
            "SELECT note FROM homework WHERE title = ?", ("备注转义作业",)
        ).fetchone()
    assert row["note"] == payload_note

    homework_id = _homework_id(app, "备注转义作业")
    html = client.get(f"/homework/{homework_id}/edit").get_data(as_text=True)
    assert "&lt;/textarea&gt;&lt;script&gt;alert(&#39;note&#39;)&lt;/script&gt;" in html
    assert "</textarea><script>" not in html


def test_note_xss_escaped_when_validation_fails(client, app):
    """校验失败回填时同样必须转义备注。"""
    c1 = _course_id(app)
    payload_note = "<img src=x onerror=alert('note')>"
    resp = post_form(
        client,
        "/homework/new",
        {
            "title": "",
            "course_id": str(c1),
            "due_at": "2026-12-04T09:00",
            "priority": "中",
            "note": payload_note,
        },
    )
    html = resp.get_data(as_text=True)

    assert resp.status_code == 200
    assert "作业名称不能为空" in html
    assert "&lt;img src=x onerror=alert(&#39;note&#39;)&gt;" in html
    assert payload_note not in html


def test_delete_confirm_contains_title(client):
    html = client.get("/homework").get_data(as_text=True)
    assert 'data-confirm="确定删除作业《读书笔记》吗？此操作不可恢复。"' in html


def test_missing_homework_returns_404(client):
    assert client.get("/homework/9999/edit").status_code == 404
    token = get_csrf(client, "/homework")
    assert (
        client.post("/homework/9999/delete", data={"csrf_token": token}).status_code
        == 404
    )
    assert (
        client.post("/homework/9999/toggle", data={"csrf_token": token}).status_code
        == 404
    )


def test_special_characters_and_sql_injection(client, app):
    c1 = _course_id(app)
    title = "<script>alert('x')</script>'); DROP TABLE homework;--"
    resp = post_form(
        client,
        "/homework/new",
        {
            "title": title,
            "course_id": str(c1),
            "due_at": "2026-12-04T09:00",
            "priority": "中",
            "note": "Robert'); DROP TABLE homework;--",
        },
    )
    assert resp.status_code == 302
    assert _db_count(app) == 5

    with app.app_context():
        row = db.get_db().execute(
            "SELECT title, note FROM homework WHERE title = ?", (title,)
        ).fetchone()
    assert row["title"] == title

    html = client.get("/homework").get_data(as_text=True)
    assert "&lt;script&gt;" in html
    assert "<script>alert('x')</script>" not in html


def test_delta_text_consistent_between_list_and_dashboard(client, app):
    c1 = _course_id(app)
    cases = [
        ("九十分钟", "2026-12-01T21:30"),
        ("逾期一四一零", "2026-11-30T20:30"),
        ("一五零零", "2026-12-02T21:00"),
        ("恰好到期", "2026-12-01T20:00"),
    ]
    for title, due_at in cases:
        resp = post_form(
            client,
            "/homework/new",
            {
                "title": title,
                "course_id": str(c1),
                "due_at": due_at,
                "priority": "中",
                "note": "",
            },
        )
        assert resp.status_code == 302

    list_html = client.get("/homework").get_data(as_text=True)
    dashboard_html = client.get("/").get_data(as_text=True)
    for text in ("剩余 1 小时 30 分钟", "逾期 23 小时 30 分钟", "剩余 1 天 1 小时", "逾期 0 分钟"):
        assert text in list_html
    # 首页只展示即将截止与逾期作业，正常状态（剩余 1 天 1 小时）不进入首页区块
    for text in ("剩余 1 小时 30 分钟", "逾期 23 小时 30 分钟", "逾期 0 分钟"):
        assert text in dashboard_html


def test_csrf_required_for_write(client, app):
    payload = _valid_payload(app)
    resp = client.post("/homework/new", data=payload)
    assert resp.status_code == 400
    assert _db_count(app) == 4

    resp = client.post("/homework/new", data={**payload, "csrf_token": "wrong"})
    assert resp.status_code == 400
    assert _db_count(app) == 4


def test_persistence_across_app_restart(tmp_path):
    app1 = build_app(tmp_path, seed=False)
    client1 = app1.test_client()

    token = get_csrf(client1, "/courses/new")
    client1.post(
        "/courses/new",
        data={
            "csrf_token": token,
            "name": "持久化课程",
            "teacher": "测试老师",
            "description": "",
        },
    )
    with app1.app_context():
        cid = db.get_db().execute(
            "SELECT id FROM course WHERE name = ?", ("持久化课程",)
        ).fetchone()["id"]

    token = get_csrf(client1, "/homework/new")
    client1.post(
        "/homework/new",
        data={
            "csrf_token": token,
            "title": "持久化作业",
            "course_id": str(cid),
            "due_at": "2026-12-03T09:00",
            "priority": "中",
            "note": "",
        },
    )

    app2 = create_app(
        {
            "TESTING": True,
            "TEST_MODE": True,
            "DATABASE": str(tmp_path / "studydesk_test.db"),
            "UPLOAD_DIR": str(tmp_path / "uploads"),
            "NOW_OVERRIDE": FIXED_NOW,
        }
    )
    html = app2.test_client().get("/homework").get_data(as_text=True)
    assert "持久化作业" in html
