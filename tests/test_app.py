"""应用初始化、基础导航、Dashboard 与错误页面。"""

from __future__ import annotations

import re

import pytest

from conftest import build_app, get_csrf, post_form
from db import get_db


def test_app_initializes(client):
    resp = client.get("/")
    assert resp.status_code == 200


def test_dashboard_shows_real_counts(client):
    html = client.get("/").get_data(as_text=True)
    # 基线：2 门课程、3 个章节、4 条作业、2 条资料
    assert 'stat-value">2<' in html
    assert 'stat-value">3<' in html
    assert 'stat-value">4<' in html
    assert "工作台" in html


def test_empty_dashboard_counts_zero(empty_client):
    html = empty_client.get("/").get_data(as_text=True)
    for label in (
        "课程总数",
        "章节总数",
        "作业总数",
        "资料总数",
        "未完成作业",
        "即将截止",
        "已逾期",
        "已完成",
    ):
        assert re.search(
            rf'{label}</div>\s*<div class="stat-value[^"]*">0</div>', html
        ), f"{label} 未显示 0"


def test_base_navigation_present(client):
    html = client.get("/").get_data(as_text=True)
    for label in ("工作台", "作业管理", "学习进度", "学习资料"):
        assert label in html
    assert "/homework" in html
    assert "/courses" in html
    assert "/materials" in html


@pytest.mark.parametrize(
    ("path", "keyword"),
    [
        ("/materials", "学习资料"),
    ],
)
def test_placeholder_pages(client, path, keyword):
    resp = client.get(path)
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert keyword in html


def test_materials_page_is_no_longer_placeholder(client):
    resp = client.get("/materials")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "学习资料" in html
    assert "＋ 添加资料" in html
    assert "Flask 官方教程" in html
    assert "待开发" not in html


def test_courses_page_is_no_longer_placeholder(client):
    resp = client.get("/courses")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "学习进度" in html
    assert "添加课程" in html
    assert "33%" in html


def test_homework_page_is_no_longer_placeholder(client):
    resp = client.get("/homework")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "作业管理" in html
    assert "+ 新增作业" in html


def test_404_page(client):
    resp = client.get("/this-page-does-not-exist")
    assert resp.status_code == 404
    html = resp.get_data(as_text=True)
    assert "页面不存在" in html
    assert "404" in html


def test_500_page(tmp_path):
    app = build_app(tmp_path, seed=False)
    app.config["PROPAGATE_EXCEPTIONS"] = False

    @app.get("/boom")
    def boom():
        raise RuntimeError("测试用异常")

    resp = app.test_client().get("/boom")
    assert resp.status_code == 500
    assert "服务器开小差了" in resp.get_data(as_text=True)


# ---------- 首页最近学习资料（AC-F01-05、AC-F01-07、AC-F04-07 第 3 条） ----------


def _insert_material(app, title: str, kind: str = "note", created_at: str = "") -> int:
    """向测试库直接插入资料，返回自增 ID。"""
    with app.app_context():
        conn = get_db()
        cur = conn.execute(
            "INSERT INTO material (kind, title, created_at) VALUES (?, ?, ?)",
            (kind, title, created_at or "2026-12-01T10:00:00+08:00"),
        )
        conn.commit()
        return int(cur.lastrowid)


def test_dashboard_recent_materials_baseline(client):
    html = client.get("/").get_data(as_text=True)
    assert "最近学习资料" in html
    assert "查看全部资料" in html
    assert 'href="/materials"' in html
    # 基线资料名称、课程与类型标识
    assert "Flask 官方教程" in html
    assert "四级词汇整理" in html
    assert "数据结构" in html
    assert "大学英语" in html
    assert 'class="type-badge type-link"' in html
    assert 'class="type-badge type-note"' in html
    # 点击名称可进入详情
    assert 'href="/materials/1"' in html
    assert 'href="/materials/2"' in html
    # 不在首页展示笔记正文
    assert "abandon" not in html
    assert "放弃；ability" not in html


def test_dashboard_recent_materials_limit_and_order(empty_app):
    for index in range(1, 7):
        _insert_material(
            empty_app, f"资料{index}", created_at=f"2026-11-{index:02d}T10:00:00+08:00"
        )
    html = empty_app.test_client().get("/").get_data(as_text=True)

    # 最多 5 条：最旧的“资料1”不出现
    assert "资料1<" not in html
    positions = [html.index(f"资料{index}<") for index in range(2, 7)]
    assert positions == sorted(positions, reverse=True), "最近资料应按时间倒序"


def test_dashboard_recent_materials_tie_break_by_id(empty_app):
    _insert_material(empty_app, "同刻资料甲", created_at="2026-12-01T12:00:00+08:00")
    _insert_material(empty_app, "同刻资料乙", created_at="2026-12-01T12:00:00+08:00")
    html = empty_app.test_client().get("/").get_data(as_text=True)
    assert html.index("同刻资料乙") < html.index("同刻资料甲")


def test_dashboard_recent_materials_empty_state(empty_client):
    html = empty_client.get("/").get_data(as_text=True)
    assert "最近学习资料" in html
    assert "还没有学习资料" in html
    assert "查看全部资料" in html


def test_dashboard_recent_materials_reflect_crud(app, client):
    with app.app_context():
        course_id = get_db().execute(
            "SELECT id FROM course WHERE name = '数据结构'"
        ).fetchone()[0]

    post_form(
        client,
        "/materials/new",
        {
            "kind": "link",
            "title": "首页联动资料",
            "course_id": str(course_id),
            "url": "https://example.com/linkage",
        },
    )
    html = client.get("/").get_data(as_text=True)
    assert "首页联动资料" in html

    with app.app_context():
        material_id = get_db().execute(
            "SELECT id FROM material WHERE title = '首页联动资料'"
        ).fetchone()[0]

    post_form(
        client,
        f"/materials/{material_id}/edit",
        {
            "title": "首页联动资料（已改名）",
            "course_id": str(course_id),
            "url": "https://example.com/linkage",
        },
    )
    html = client.get("/").get_data(as_text=True)
    assert "首页联动资料（已改名）" in html
    assert ">首页联动资料<" not in html

    post_form(
        client,
        f"/materials/{material_id}/delete",
        {},
        form_path=f"/materials/{material_id}",
    )
    html = client.get("/").get_data(as_text=True)
    # flash 提示会回显已删除资料的名称，这里只检查最近资料区块不再有该条目
    assert f'href="/materials/{material_id}"' not in html
    assert ">首页联动资料（已改名）<" not in html


def test_dashboard_has_no_stage_markers(client):
    html = client.get("/").get_data(as_text=True)
    for marker in ("待开发", "CP4", "CP5", "CP6", "模块开发进度"):
        assert marker not in html, f"首页仍存在阶段标识：{marker}"
    courses_html = client.get("/courses").get_data(as_text=True)
    assert "CP4" not in courses_html
