"""首页作业区块：实时统计、列表内容与状态联动。"""

from __future__ import annotations

import re

import db
from conftest import get_csrf


def _homework_id(app, title):
    with app.app_context():
        row = db.get_db().execute(
            "SELECT id FROM homework WHERE title = ?", (title,)
        ).fetchone()
        return row["id"]


def test_dashboard_homework_summary(client):
    html = client.get("/").get_data(as_text=True)
    assert 'stat-value">3<' in html
    assert 'stat-value text-due-soon">1<' in html
    assert 'stat-value text-overdue">1<' in html
    assert 'stat-value text-done">1<' in html


def test_dashboard_due_soon_and_overdue_lists(client):
    html = client.get("/").get_data(as_text=True)
    assert "实验报告1" in html
    assert "剩余 2 小时" in html
    assert "习题3" in html
    assert "逾期 1 天" in html
    # 已完成作业不进入任何截止区块
    assert "随堂测验" not in html


def test_dashboard_and_list_use_same_delta_text(client):
    dashboard = client.get("/").get_data(as_text=True)
    homework_list = client.get("/homework").get_data(as_text=True)
    for text in ("剩余 2 小时", "逾期 1 天"):
        assert text in dashboard
        assert text in homework_list


def test_dashboard_updates_after_complete(client, app):
    homework_id = _homework_id(app, "习题3")
    token = get_csrf(client, "/homework")
    # follow_redirects 消费 flash，避免提示文案干扰首页断言
    client.post(
        f"/homework/{homework_id}/toggle",
        data={"csrf_token": token},
        follow_redirects=True,
    )

    html = client.get("/").get_data(as_text=True)
    assert re.search(r"未完成作业</div>\s*<div class=\"stat-value\">2</div>", html)
    assert "暂无逾期作业" in html
    assert "习题3" not in html


def test_empty_dashboard_homework_states(empty_client):
    html = empty_client.get("/").get_data(as_text=True)
    assert "暂无即将截止的作业" in html
    assert "暂无逾期作业" in html


def test_dashboard_course_progress(client):
    html = client.get("/").get_data(as_text=True)
    assert "课程进度" in html
    assert "33%" in html
    assert "1/3 章" in html
    assert "1 小时" in html
    assert "尚未添加章节" in html


def test_dashboard_course_progress_updates(client, app):
    with app.app_context():
        chapter_id = db.get_db().execute(
            "SELECT id FROM chapter WHERE title = ?", ("第2章",)
        ).fetchone()["id"]

    token = get_csrf(client, "/courses/1")
    client.post(
        f"/courses/1/chapters/{chapter_id}/toggle",
        data={"csrf_token": token},
        follow_redirects=True,
    )

    html = client.get("/").get_data(as_text=True)
    assert "66%" in html
    assert "2/3 章" in html
