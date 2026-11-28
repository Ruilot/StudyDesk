"""应用初始化、基础导航、Dashboard 与错误页面。"""

from __future__ import annotations

import re

import pytest

from conftest import build_app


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
