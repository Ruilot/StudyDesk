"""最小课程创建：空状态、重名校验、与作业表单的联动。"""

from __future__ import annotations

import db
import models
from conftest import get_csrf, post_form


def _course_count(app):
    with app.app_context():
        return models.count(db.get_db(), "course")


def _post_course(client, data):
    """课程表单在列表页内，Token 从 /courses 获取。"""
    return post_form(client, "/courses/new", data, form_path="/courses")


def test_empty_course_page(empty_client):
    html = empty_client.get("/courses").get_data(as_text=True)
    assert "尚未添加课程" in html
    assert "新增课程" in html
    assert "创建课程" in html


def test_create_course(empty_client, empty_app):
    resp = _post_course(
        empty_client,
        {"name": "操作系统", "teacher": "李老师", "description": "进程与内存管理"},
    )
    assert resp.status_code == 302
    assert _course_count(empty_app) == 1

    html = empty_client.get("/courses").get_data(as_text=True)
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
