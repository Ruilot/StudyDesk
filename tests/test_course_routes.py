"""课程管理：最小创建、编辑、删除阻止、详情与进度展示。"""

from __future__ import annotations

import db
import models
from conftest import get_csrf, post_form


def _course_count(app):
    with app.app_context():
        return models.count(db.get_db(), "course")


def _course_id(app, name="数据结构"):
    with app.app_context():
        row = db.get_db().execute(
            "SELECT id FROM course WHERE name = ?", (name,)
        ).fetchone()
        return row["id"]


def _post_course(client, data):
    """课程新增为独立页面，Token 从 /courses/new 获取。"""
    return post_form(client, "/courses/new", data, form_path="/courses/new")


def test_empty_course_page(empty_client):
    html = empty_client.get("/courses").get_data(as_text=True)
    assert "尚未添加课程" in html
    assert "添加课程" in html
    assert 'href="/courses/new"' in html
    # 新增表单已移到独立页面，列表页不再内嵌完整表单
    assert 'action="/courses/new"' not in html
    assert 'name="teacher"' not in html


def test_course_list_has_no_inline_create_form(client):
    html = client.get("/courses").get_data(as_text=True)
    assert "＋ 添加课程" in html
    assert 'action="/courses/new"' not in html
    assert 'name="description"' not in html


def test_new_course_page(empty_client):
    resp = empty_client.get("/courses/new")
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert 'action="/courses/new"' in html
    assert 'name="csrf_token"' in html
    assert 'name="name"' in html
    assert 'name="teacher"' in html
    assert 'name="description"' in html
    assert "创建课程" in html
    assert "取消" in html
    assert 'href="/courses"' in html


def test_cancel_does_not_create(empty_client, empty_app):
    page = empty_client.get("/courses/new").get_data(as_text=True)
    assert 'href="/courses"' in page

    # 取消链接指向课程列表，只做 GET，不产生任何写入
    empty_client.get("/courses")
    assert _course_count(empty_app) == 0


def test_create_course(empty_client, empty_app):
    resp = _post_course(
        empty_client,
        {"name": "操作系统", "teacher": "李老师", "description": "进程与内存管理"},
    )
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/courses")
    assert _course_count(empty_app) == 1

    html = empty_client.get("/courses").get_data(as_text=True)
    assert "课程已创建" in html
    assert "操作系统" in html
    assert "李老师" in html


def test_duplicate_course_name_blocked(empty_client, empty_app):
    _post_course(
        empty_client,
        {"name": "操作系统", "teacher": "", "description": ""},
    )
    resp = _post_course(
        empty_client,
        {"name": " 操作系统 ", "teacher": "", "description": ""},
    )
    html = resp.get_data(as_text=True)

    assert resp.status_code == 200
    assert 'action="/courses/new"' in html
    assert "课程名称已存在" in html
    assert _course_count(empty_app) == 1


def test_course_name_required(empty_client, empty_app):
    resp = _post_course(
        empty_client,
        {"name": "   ", "teacher": "", "description": ""},
    )
    assert resp.status_code == 200
    assert "课程名称不能为空" in resp.get_data(as_text=True)
    assert _course_count(empty_app) == 0


def test_new_course_error_keeps_input_and_page(empty_client, empty_app):
    resp = _post_course(
        empty_client,
        {"name": "", "teacher": "张老师", "description": "保留的描述"},
    )
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert 'action="/courses/new"' in html
    assert "课程名称不能为空" in html
    assert 'value="张老师"' in html
    assert "保留的描述" in html
    assert "创建课程" in html
    assert _course_count(empty_app) == 0


def test_course_name_length_limit(empty_client, empty_app):
    resp = _post_course(
        empty_client,
        {"name": "课" * 51, "teacher": "", "description": ""},
    )
    assert resp.status_code == 200
    assert "课程名称不能超过 50 个字符" in resp.get_data(as_text=True)
    assert _course_count(empty_app) == 0


def test_course_appears_in_homework_form(empty_client, empty_app):
    _post_course(
        empty_client,
        {"name": "操作系统", "teacher": "", "description": ""},
    )
    html = empty_client.get("/homework/new").get_data(as_text=True)
    assert "操作系统" in html
    assert "还没有课程" not in html


def test_course_csrf_required(empty_client, empty_app):
    resp = empty_client.post(
        "/courses/new", data={"name": "操作系统", "teacher": "", "description": ""}
    )
    assert resp.status_code == 400
    assert _course_count(empty_app) == 0


def test_course_creation_unblocks_homework(empty_client, empty_app):
    _post_course(
        empty_client,
        {"name": "操作系统", "teacher": "", "description": ""},
    )
    with empty_app.app_context():
        course_id = db.get_db().execute(
            "SELECT id FROM course WHERE name = ?", ("操作系统",)
        ).fetchone()["id"]

    resp = post_form(
        empty_client,
        "/homework/new",
        {
            "title": "进程调度实验",
            "course_id": str(course_id),
            "due_at": "2026-12-05T18:00",
            "priority": "高",
            "note": "",
        },
    )
    assert resp.status_code == 302
    assert "进程调度实验" in empty_client.get("/homework").get_data(as_text=True)


# ---------- CP4：编辑 / 删除 / 详情 ----------


def test_course_list_shows_progress_and_stats(client):
    html = client.get("/courses").get_data(as_text=True)
    assert "33%" in html
    assert "已完成 1/3 章" in html
    assert "1 小时" in html
    assert "1 条记录" in html
    assert "尚未添加章节" in html


def test_course_detail(client, app):
    course_id = _course_id(app)
    resp = client.get(f"/courses/{course_id}")
    html = resp.get_data(as_text=True)

    assert resp.status_code == 200
    assert "数据结构" in html
    assert "王老师" in html
    assert "33%" in html
    assert "已完成 1/3 章" in html
    assert "1 小时" in html
    assert "1 条学习记录" in html
    assert "第1章" in html and "第2章" in html and "第3章" in html
    assert "链表基础" in html


def test_edit_course(client, app):
    course_id = _course_id(app)
    html = client.get(f"/courses/{course_id}/edit").get_data(as_text=True)
    assert 'value="数据结构"' in html
    assert 'value="王老师"' in html

    resp = post_form(
        client,
        f"/courses/{course_id}/edit",
        {"name": "数据结构（新版）", "teacher": "王教授", "description": "线性结构"},
    )
    assert resp.status_code == 302

    with app.app_context():
        row = db.get_db().execute(
            "SELECT * FROM course WHERE id = ?", (course_id,)
        ).fetchone()
    assert row["name"] == "数据结构（新版）"
    assert row["teacher"] == "王教授"
    assert row["description"] == "线性结构"


def test_edit_course_keeps_own_name(client, app):
    course_id = _course_id(app)
    resp = post_form(
        client,
        f"/courses/{course_id}/edit",
        {"name": "数据结构", "teacher": "王老师", "description": ""},
    )
    assert resp.status_code == 302
    with app.app_context():
        assert db.get_db().execute(
            "SELECT COUNT(*) FROM course WHERE name = ?", ("数据结构",)
        ).fetchone()[0] == 1


def test_edit_course_duplicate_other_name_blocked(client, app):
    course_id = _course_id(app)
    resp = post_form(
        client,
        f"/courses/{course_id}/edit",
        {"name": "大学英语", "teacher": "王老师", "description": ""},
    )
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "课程名称已存在" in html
    assert _course_count(app) == 2


def test_delete_course_with_relations_blocked(client, app):
    course_id = _course_id(app)
    before = _course_count(app)
    resp = post_form(
        client,
        f"/courses/{course_id}/delete",
        {},
        form_path=f"/courses/{course_id}",
    )
    html = client.get(f"/courses/{course_id}").get_data(as_text=True)

    assert resp.status_code == 302
    assert "请先处理关联数据" in html
    assert "作业 2 条" in html
    assert "章节 3 个" in html
    assert "学习记录 1 条" in html
    assert "资料 1 条" in html
    assert _course_count(app) == before


def test_delete_course_without_relations(empty_client, empty_app):
    _post_course(
        empty_client,
        {"name": "临时课程", "teacher": "", "description": ""},
    )
    with empty_app.app_context():
        course_id = db.get_db().execute(
            "SELECT id FROM course WHERE name = ?", ("临时课程",)
        ).fetchone()["id"]

    resp = post_form(
        empty_client,
        f"/courses/{course_id}/delete",
        {},
        form_path=f"/courses/{course_id}",
    )
    assert resp.status_code == 302
    assert _course_count(empty_app) == 0


def test_course_csrf_required_for_delete(client, app):
    course_id = _course_id(app)
    resp = client.post(f"/courses/{course_id}/delete")
    assert resp.status_code == 400
    assert _course_count(app) == 2


def test_course_name_sql_injection_is_stored_as_text(empty_client, empty_app):
    payload = "'); DROP TABLE course;--"
    resp = _post_course(
        empty_client,
        {"name": payload, "teacher": "", "description": ""},
    )
    assert resp.status_code == 302
    assert _course_count(empty_app) == 1

    html = empty_client.get("/courses").get_data(as_text=True)
    assert "DROP TABLE course" in html
    with empty_app.app_context():
        row = db.get_db().execute(
            "SELECT name FROM course WHERE name = ?", (payload,)
        ).fetchone()
    assert row["name"] == payload


def test_course_name_xss_escaped(empty_client, empty_app):
    payload = "<script>alert('course')</script>"
    _post_course(
        empty_client,
        {"name": payload, "teacher": "", "description": ""},
    )
    with empty_app.app_context():
        course_id = db.get_db().execute(
            "SELECT id FROM course WHERE name = ?", (payload,)
        ).fetchone()["id"]

    list_html = empty_client.get("/courses").get_data(as_text=True)
    detail_html = empty_client.get(f"/courses/{course_id}").get_data(as_text=True)
    assert payload not in list_html and payload not in detail_html
    assert "&lt;script&gt;alert(&#39;course&#39;)&lt;/script&gt;" in list_html
    assert "&lt;script&gt;alert(&#39;course&#39;)&lt;/script&gt;" in detail_html


def test_missing_course_returns_404(client):
    assert client.get("/courses/9999").status_code == 404
    assert client.get("/courses/9999/edit").status_code == 404
    token = get_csrf(client, "/courses")
    assert (
        client.post("/courses/9999/delete", data={"csrf_token": token}).status_code
        == 404
    )
