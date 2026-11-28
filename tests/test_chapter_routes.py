"""章节管理、排序、完成切换与学习进度联动。"""

from __future__ import annotations

import re

import db
from conftest import get_csrf, post_form


def _course_id(app, name="数据结构"):
    with app.app_context():
        return db.get_db().execute(
            "SELECT id FROM course WHERE name = ?", (name,)
        ).fetchone()["id"]


def _chapter_id(app, title):
    with app.app_context():
        return db.get_db().execute(
            "SELECT id FROM chapter WHERE title = ?", (title,)
        ).fetchone()["id"]


def _chapter_count(app):
    with app.app_context():
        return db.get_db().execute("SELECT COUNT(*) FROM chapter").fetchone()[0]


def _detail(client, course_id):
    return client.get(f"/courses/{course_id}").get_data(as_text=True)


def _progress(html):
    match = re.search(r'progress-text">(\d+)%<', html)
    assert match, "页面未找到进度百分比"
    return int(match.group(1))


def test_zero_chapter_course(empty_client, empty_app):
    html = empty_client.get("/courses").get_data(as_text=True)
    assert "尚未添加课程" in html

    post_form(
        empty_client,
        "/courses/new",
        {"name": "空课程", "teacher": "", "description": ""},
        form_path="/courses/new",
    )
    with empty_app.app_context():
        course_id = db.get_db().execute(
            "SELECT id FROM course WHERE name = ?", ("空课程",)
        ).fetchone()["id"]

    html = _detail(empty_client, course_id)
    assert _progress(html) == 0
    assert "尚未添加章节" in html


def test_add_chapter(client, app):
    c2 = _course_id(app, "大学英语")
    resp = post_form(
        client,
        f"/courses/{c2}/chapters/new",
        {"title": "Unit 1", "sort_order": "1"},
    )
    assert resp.status_code == 302

    html = _detail(client, c2)
    assert "Unit 1" in html
    assert "已完成 0/1 章" in html
    assert _progress(html) == 0


def test_chapter_validation(client, app):
    c2 = _course_id(app, "大学英语")
    cases = [
        ({"title": "", "sort_order": "1"}, "章节名称不能为空"),
        ({"title": "x" * 101, "sort_order": "1"}, "章节名称不能超过 100 个字符"),
        ({"title": "甲", "sort_order": ""}, "排序序号不能为空"),
        ({"title": "甲", "sort_order": "0"}, "排序序号需为 1～999 的整数"),
        ({"title": "甲", "sort_order": "1000"}, "排序序号需为 1～999 的整数"),
        ({"title": "甲", "sort_order": "abc"}, "排序序号需为 1～999 的整数"),
    ]
    for payload, message in cases:
        resp = post_form(client, f"/courses/{c2}/chapters/new", payload)
        assert resp.status_code == 200
        assert message in resp.get_data(as_text=True)
    assert _chapter_count(app) == 3


def test_edit_chapter(client, app):
    c1 = _course_id(app)
    chapter_id = _chapter_id(app, "第2章")
    html = client.get(f"/courses/{c1}/chapters/{chapter_id}/edit").get_data(as_text=True)
    assert 'value="第2章"' in html
    assert 'value="2"' in html

    resp = post_form(
        client,
        f"/courses/{c1}/chapters/{chapter_id}/edit",
        {"title": "第2章 线性表", "sort_order": "5"},
    )
    assert resp.status_code == 302
    with app.app_context():
        row = db.get_db().execute(
            "SELECT title, sort_order FROM chapter WHERE id = ?", (chapter_id,)
        ).fetchone()
    assert row["title"] == "第2章 线性表"
    assert row["sort_order"] == 5


def test_chapter_order_with_duplicate_sort(client, app):
    c2 = _course_id(app, "大学英语")
    for title, order in (("甲", "1"), ("乙", "2"), ("丙", "2"), ("丁", "1")):
        resp = post_form(
            client,
            f"/courses/{c2}/chapters/new",
            {"title": title, "sort_order": order},
        )
        assert resp.status_code == 302

    html = _detail(client, c2)
    positions = [html.index(title) for title in ("甲", "丁", "乙", "丙")]
    assert positions == sorted(positions)
    assert _progress(html) == 0


def test_toggle_chapter_and_completed_at(client, app):
    c1 = _course_id(app)
    chapter_id = _chapter_id(app, "第2章")
    post_form(
        client,
        f"/courses/{c1}/chapters/{chapter_id}/toggle",
        {},
        form_path=f"/courses/{c1}",
    )

    with app.app_context():
        row = db.get_db().execute(
            "SELECT is_done, completed_at FROM chapter WHERE id = ?", (chapter_id,)
        ).fetchone()
    assert row["is_done"] == 1
    assert row["completed_at"] == "2026-12-01T20:00:00+08:00"

    html = _detail(client, c1)
    assert _progress(html) == 66
    assert "已完成 2/3 章" in html

    post_form(
        client,
        f"/courses/{c1}/chapters/{chapter_id}/toggle",
        {},
        form_path=f"/courses/{c1}",
    )
    with app.app_context():
        row = db.get_db().execute(
            "SELECT is_done, completed_at FROM chapter WHERE id = ?", (chapter_id,)
        ).fetchone()
    assert row["is_done"] == 0
    assert row["completed_at"] is None
    assert _progress(_detail(client, c1)) == 33


def test_delete_chapter_recalculates_progress(client, app):
    c1 = _course_id(app)
    chapter_id = _chapter_id(app, "第3章")
    resp = post_form(
        client,
        f"/courses/{c1}/chapters/{chapter_id}/delete",
        {},
        form_path=f"/courses/{c1}",
    )
    assert resp.status_code == 302
    assert _chapter_count(app) == 2

    # 提示条会包含《第3章》，这里只校验章节表格中不再有该行
    html = _detail(client, c1)
    assert 'cell-title">第3章' not in html
    # 删除未完成章节后总章节数 3 → 2，已完成仍为 1，进度按公式重算为 50%
    assert "已完成 1/2 章" in html
    assert _progress(html) == 50


def test_full_progress_flow_matches_acceptance(client, app):
    """AC-F03-02：33 → 66 → 50 → 33 → 100。"""
    c1 = _course_id(app)
    assert _progress(_detail(client, c1)) == 33

    post_form(
        client,
        f"/courses/{c1}/chapters/{_chapter_id(app, '第2章')}/toggle",
        {},
        form_path=f"/courses/{c1}",
    )
    assert _progress(_detail(client, c1)) == 66

    post_form(
        client,
        f"/courses/{c1}/chapters/new",
        {"title": "第4章", "sort_order": "4"},
    )
    html = _detail(client, c1)
    assert _progress(html) == 50
    assert "已完成 2/4 章" in html

    post_form(
        client,
        f"/courses/{c1}/chapters/{_chapter_id(app, '第1章')}/delete",
        {},
        form_path=f"/courses/{c1}",
    )
    html = _detail(client, c1)
    assert _progress(html) == 33
    assert "已完成 1/3 章" in html

    for title in ("第3章", "第4章"):
        post_form(
            client,
            f"/courses/{c1}/chapters/{_chapter_id(app, title)}/toggle",
            {},
            form_path=f"/courses/{c1}",
        )
    html = _detail(client, c1)
    assert _progress(html) == 100
    assert "已完成 3/3 章" in html


def test_chapter_title_xss_escaped(client, app):
    c1 = _course_id(app)
    payload = "<script>alert('chapter')</script>"
    post_form(
        client,
        f"/courses/{c1}/chapters/new",
        {"title": payload, "sort_order": "9"},
    )

    html = _detail(client, c1)
    assert payload not in html
    assert "&lt;script&gt;alert(&#39;chapter&#39;)&lt;/script&gt;" in html


def test_missing_chapter_returns_404(client, app):
    c1 = _course_id(app)
    c2 = _course_id(app, "大学英语")
    chapter_id = _chapter_id(app, "第2章")

    assert client.get(f"/courses/{c1}/chapters/9999/edit").status_code == 404
    assert client.get(f"/courses/{c2}/chapters/{chapter_id}/edit").status_code == 404
    token = get_csrf(client, f"/courses/{c1}")
    assert (
        client.post(
            f"/courses/{c1}/chapters/9999/toggle",
            data={"csrf_token": token},
        ).status_code
        == 404
    )


def test_chapter_csrf_required(client, app):
    c1 = _course_id(app)
    resp = client.post(
        f"/courses/{c1}/chapters/new", data={"title": "甲", "sort_order": "1"}
    )
    assert resp.status_code == 400
    assert _chapter_count(app) == 3
