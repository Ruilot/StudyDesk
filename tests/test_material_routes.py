"""CP5 学习资料管理：AC-F04-01～08 与安全覆盖。"""

from __future__ import annotations

import pytest

from conftest import build_app, get_csrf, post_form
from db import get_db

URL_ERROR = "网址需以 http:// 或 https:// 开头并包含有效主机"


def _course_ids(app) -> dict[str, int]:
    with app.app_context():
        rows = get_db().execute("SELECT id, name FROM course ORDER BY id").fetchall()
    return {row["name"]: row["id"] for row in rows}


def _material_rows(app) -> list:
    with app.app_context():
        return get_db().execute(
            "SELECT id, course_id, title, url, note, tags FROM material "
            "ORDER BY created_at DESC, id DESC"
        ).fetchall()


def _material_count(app) -> int:
    with app.app_context():
        return get_db().execute("SELECT COUNT(*) FROM material").fetchone()[0]


# ---------- AC-F04-01 新增资料 ----------


def test_materials_index_lists_baseline(app, client):
    html = client.get("/materials").get_data(as_text=True)
    assert "Flask 官方教程" in html
    assert "四级词汇整理" in html
    assert "数据结构" in html
    assert "大学英语" in html
    # 标签按英文逗号拆分为独立标签
    assert '<span class="tag">Flask</span>' in html
    assert '<span class="tag">后端</span>' in html
    assert "打开链接" in html


def test_materials_list_has_no_inline_create_form(client):
    """列表页默认只展示列表与筛选，不内嵌完整新增表单。"""
    html = client.get("/materials").get_data(as_text=True)
    assert "＋ 添加资料" in html
    assert 'name="title"' not in html
    assert 'action="/materials/new"' not in html

    form_html = client.get("/materials/new").get_data(as_text=True)
    assert 'name="title"' in form_html
    assert 'name="csrf_token"' in form_html
    assert "创建资料" in form_html


def test_create_material_valid(app, client):
    course_ids = _course_ids(app)
    before = _material_count(app)
    resp = post_form(
        client,
        "/materials/new",
        {
            "title": "Flask 官方教程",
            "course_id": str(course_ids["数据结构"]),
            "url": "https://flask.palletsprojects.com",
            "note": "# 快速入门",
            "tags": "Flask,后端",
        },
    )
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/materials")
    assert _material_count(app) == before + 1

    rows = _material_rows(app)
    created = rows[0]
    assert created["title"] == "Flask 官方教程"
    assert created["course_id"] == course_ids["数据结构"]
    # 笔记中的 # 原样保存，标签原文按英文逗号保存
    assert created["note"] == "# 快速入门"
    assert created["tags"] == "Flask,后端"

    html = client.get("/materials").get_data(as_text=True)
    assert "# 快速入门" in html
    assert '<span class="tag">Flask</span>' in html
    assert '<span class="tag">后端</span>' in html


def test_create_material_without_course_is_allowed(app, client):
    resp = post_form(
        client, "/materials/new", {"title": "未归类资料", "course_id": ""}
    )
    assert resp.status_code == 302
    rows = _material_rows(app)
    assert rows[0]["title"] == "未归类资料"
    assert rows[0]["course_id"] is None
    html = client.get("/materials").get_data(as_text=True)
    assert "未归类" in html


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"title": ""}, "资料名称不能为空"),
        ({"title": "   "}, "资料名称不能为空"),
        ({"title": "长" * 101}, "资料名称不能超过 100 个字符"),
        ({"title": "笔记超长", "note": "字" * 5001}, "笔记内容不能超过 5000 字"),
        ({"title": "标签超长", "tags": "标" * 101}, "标签不能超过 100 字"),
    ],
)
def test_create_material_field_errors(app, client, data, message):
    before = _material_count(app)
    resp = post_form(client, "/materials/new", {"course_id": "", **data})
    assert resp.status_code == 200
    assert message in resp.get_data(as_text=True)
    assert _material_count(app) == before


def test_create_material_length_boundaries_accepted(app, client):
    title = "长" * 100
    note = "字" * 5000
    tags = "标" * 100
    resp = post_form(
        client,
        "/materials/new",
        {"title": title, "note": note, "tags": tags, "course_id": ""},
    )
    assert resp.status_code == 302
    rows = _material_rows(app)
    assert rows[0]["title"] == title
    assert rows[0]["note"] == note
    assert rows[0]["tags"] == tags


def test_invalid_course_rejected(app, client):
    before = _material_count(app)
    for value in ("9999", "abc", "-1"):
        resp = post_form(
            client, "/materials/new", {"title": "资料", "course_id": value}
        )
        assert resp.status_code == 200
        assert "请选择有效的课程" in resp.get_data(as_text=True)
    assert _material_count(app) == before


def test_form_error_keeps_user_input(client):
    resp = post_form(
        client,
        "/materials/new",
        {
            "title": "",
            "course_id": "",
            "url": "javascript:alert(1)",
            "note": "这段笔记需要保留",
            "tags": "保留,标签",
        },
    )
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "资料名称不能为空" in html
    assert "这段笔记需要保留" in html
    assert 'value="保留,标签"' in html
    assert 'value="javascript:alert(1)"' in html


# ---------- AC-F04-02 URL 格式与主机校验 ----------


@pytest.mark.parametrize(
    "url",
    [
        "flask.palletsprojects.com",
        "ftp://x.com",
        "javascript:alert(1)",
        "http://",
        "https:///path",
        "http://   ",
        "data:text/html,<script>alert(1)</script>",
    ],
)
def test_url_rejects_unsafe_values(app, client, url):
    before = _material_count(app)
    resp = post_form(
        client, "/materials/new", {"title": "网址测试", "course_id": "", "url": url}
    )
    assert resp.status_code == 200
    assert URL_ERROR in resp.get_data(as_text=True)
    assert _material_count(app) == before


def test_url_accepts_https_example(app, client):
    resp = post_form(
        client,
        "/materials/new",
        {"title": "示例站点", "course_id": "", "url": "https://example.com"},
    )
    assert resp.status_code == 302
    rows = _material_rows(app)
    assert rows[0]["url"] == "https://example.com"


def test_url_length_limit(app, client):
    url = "https://example.com/" + "a" * 490
    assert len(url) > 500
    resp = post_form(
        client, "/materials/new", {"title": "超长网址", "course_id": "", "url": url}
    )
    assert resp.status_code == 200
    assert "网址不能超过 500 个字符" in resp.get_data(as_text=True)


# ---------- AC-F04-03 链接打开方式 ----------


def test_external_link_opens_in_new_tab(client):
    html = client.get("/materials").get_data(as_text=True)
    assert 'href="https://flask.palletsprojects.com"' in html
    assert 'target="_blank"' in html
    assert 'rel="noopener noreferrer"' in html

    detail = client.get("/materials/1").get_data(as_text=True)
    assert 'href="https://flask.palletsprojects.com"' in detail
    assert 'rel="noopener noreferrer"' in detail


# ---------- AC-F04-04 关键词搜索 ----------


def test_keyword_search_fields(client):
    html = client.get("/materials?q=Flask").get_data(as_text=True)
    assert "Flask 官方教程" in html
    assert "四级词汇整理" not in html

    html = client.get("/materials?q=abandon").get_data(as_text=True)
    assert "四级词汇整理" in html
    assert "Flask 官方教程" not in html

    html = client.get("/materials?q=英语").get_data(as_text=True)
    assert "四级词汇整理" in html
    assert "Flask 官方教程" not in html


def test_keyword_search_case_insensitive_for_ascii(client):
    html = client.get("/materials?q=flask").get_data(as_text=True)
    assert "Flask 官方教程" in html
    html = client.get("/materials?q=ABANDON").get_data(as_text=True)
    assert "四级词汇整理" in html


def test_keyword_no_result_keeps_keyword(client):
    html = client.get("/materials?q=zzzz").get_data(as_text=True)
    assert "未找到匹配资料" in html
    assert 'value="zzzz"' in html
    assert "还没有学习资料" not in html


def test_empty_keyword_ignored(client):
    for path in ("/materials?q=", "/materials?q=%20%20"):
        html = client.get(path).get_data(as_text=True)
        assert "Flask 官方教程" in html
        assert "四级词汇整理" in html


def test_keyword_is_stripped(client):
    html = client.get("/materials?q=%20Flask%20").get_data(as_text=True)
    assert "Flask 官方教程" in html
    assert "四级词汇整理" not in html


def test_like_wildcards_are_literal(app, client):
    for title in ("进度 100% 完成", "进度 100 完成", "a_b 笔记", "axb 笔记"):
        post_form(client, "/materials/new", {"title": title, "course_id": ""})

    html = client.get("/materials?q=100%25").get_data(as_text=True)
    assert "进度 100% 完成" in html
    assert "进度 100 完成" not in html

    html = client.get("/materials?q=a_b").get_data(as_text=True)
    assert "a_b 笔记" in html
    assert "axb 笔记" not in html


def test_sql_injection_attempt_is_harmless(app, client):
    html = client.get(
        "/materials", query_string={"q": "' OR 1=1 --"}
    ).get_data(as_text=True)
    assert "未找到匹配资料" in html
    assert _material_count(app) == 2

    title = "'); DROP TABLE material;--"
    resp = post_form(client, "/materials/new", {"title": title, "course_id": ""})
    assert resp.status_code == 302
    assert any(row["title"] == title for row in _material_rows(app))


# ---------- AC-F04-05 / 06 课程筛选与组合筛选 ----------


def test_course_filter(app, client):
    course_ids = _course_ids(app)
    c1, c2 = course_ids["数据结构"], course_ids["大学英语"]

    html = client.get(f"/materials?course={c2}").get_data(as_text=True)
    assert "四级词汇整理" in html
    assert "Flask 官方教程" not in html

    html = client.get(f"/materials?course={c1}").get_data(as_text=True)
    assert "Flask 官方教程" in html
    assert "四级词汇整理" not in html

    html = client.get("/materials?course=").get_data(as_text=True)
    assert "Flask 官方教程" in html
    assert "四级词汇整理" in html


def test_invalid_course_param_ignored(client):
    for value in ("9999", "abc", "0", "all"):
        resp = client.get(f"/materials?course={value}")
        assert resp.status_code == 200
        html = resp.get_data(as_text=True)
        assert "Flask 官方教程" in html
        assert "四级词汇整理" in html


def test_combined_keyword_and_course_filter(app, client):
    course_ids = _course_ids(app)
    c2 = course_ids["大学英语"]
    html = client.get(
        "/materials", query_string={"course": c2, "q": "Flask"}
    ).get_data(as_text=True)
    assert "未找到匹配资料" in html
    assert "Flask 官方教程" not in html

    html = client.get(f"/materials?course={c2}").get_data(as_text=True)
    assert "四级词汇整理" in html


# ---------- AC-F04-07 编辑与删除 ----------


def test_detail_page(app, client):
    html = client.get("/materials/2").get_data(as_text=True)
    assert "四级词汇整理" in html
    assert "abandon 放弃；ability 能力" in html
    assert "大学英语" in html
    assert '<span class="tag">英语</span>' in html


def test_detail_unknown_id_404(client):
    assert client.get("/materials/9999").status_code == 404


def test_edit_form_prefilled_and_update_keeps_other_fields(app, client):
    html = client.get("/materials/2/edit").get_data(as_text=True)
    assert 'value="四级词汇整理"' in html
    assert "abandon 放弃；ability 能力" in html
    assert 'value="英语"' in html

    resp = post_form(
        client,
        "/materials/2/edit",
        {
            "title": "四级词汇整理（新版）",
            "course_id": "",
            "url": "",
            "note": "abandon 放弃；ability 能力",
            "tags": "英语",
        },
    )
    assert resp.status_code == 302

    rows = _material_rows(app)
    edited = next(row for row in rows if row["id"] == 2)
    assert edited["title"] == "四级词汇整理（新版）"
    assert edited["note"] == "abandon 放弃；ability 能力"
    assert edited["tags"] == "英语"
    assert edited["course_id"] is None  # 按提交内容更新，其余字段保持不变


def test_edit_unknown_id_404(client):
    assert client.get("/materials/9999/edit").status_code == 404
    resp = post_form(
        client,
        "/materials/9999/edit",
        {"title": "不存在", "course_id": ""},
        form_path="/materials/new",
    )
    assert resp.status_code == 404


def test_delete_requires_post(client):
    assert client.get("/materials/1/delete").status_code == 405


def test_delete_material(app, client):
    resp = post_form(
        client, "/materials/1/delete", {}, form_path="/materials"
    )
    assert resp.status_code == 302
    assert _material_count(app) == 1
    html = client.get("/materials").get_data(as_text=True)
    # flash 成功提示会带出标题，这里检查列表表格内已无该资料入口
    assert 'href="/materials/1"' not in html
    assert "四级词汇整理" in html
    assert "已删除资料《Flask 官方教程》" in html


def test_delete_unknown_id_404(client):
    resp = post_form(
        client, "/materials/9999/delete", {}, form_path="/materials"
    )
    assert resp.status_code == 404


def test_delete_confirm_prompt_present(client):
    html = client.get("/materials").get_data(as_text=True)
    assert "data-confirm" in html
    assert "确定删除资料《四级词汇整理》吗" in html


# ---------- AC-F04-08 笔记纯文本与 XSS 防护 ----------


def test_note_is_plain_text_and_escaped(app, client):
    note = "<script>alert('x')</script> **粗体** # 标题"
    title = '<img src=x onerror=alert(1)>'
    resp = post_form(
        client, "/materials/new", {"title": title, "course_id": "", "note": note}
    )
    assert resp.status_code == 302

    rows = _material_rows(app)
    created = rows[0]
    assert created["title"] == title
    assert created["note"] == note

    for path in ("/materials", f"/materials/{created['id']}"):
        html = client.get(path).get_data(as_text=True)
        assert "<script>alert('x')</script>" not in html
        assert "&lt;script&gt;alert(&#39;x&#39;)&lt;/script&gt;" in html
        assert "**粗体**" in html
        assert "# 标题" in html
        assert "<strong>粗体</strong>" not in html
        assert "<h1>标题</h1>" not in html
        assert "<img src=x onerror=alert(1)>" not in html
        assert "&lt;img src=x onerror=alert(1)&gt;" in html


# ---------- 空态与空数据库 ----------


def test_empty_database_empty_state(empty_client):
    html = empty_client.get("/materials").get_data(as_text=True)
    assert "还没有学习资料" in html
    assert "未找到匹配资料" not in html

    html = empty_client.get("/materials?q=zzzz").get_data(as_text=True)
    assert "还没有学习资料" in html
    assert "未找到匹配资料" not in html


def test_new_material_form_without_courses(empty_client):
    html = empty_client.get("/materials/new").get_data(as_text=True)
    assert 'name="title"' in html
    assert "还没有课程" in html
    assert "未归类" in html

    resp = post_form(empty_client, "/materials/new", {"title": "无课程资料"})
    assert resp.status_code == 302


# ---------- CSRF ----------


def test_create_without_csrf_rejected(app, client):
    before = _material_count(app)
    resp = client.post("/materials/new", data={"title": "无 Token", "course_id": ""})
    assert resp.status_code == 400
    assert _material_count(app) == before


def test_delete_without_csrf_rejected(app, client):
    resp = client.post("/materials/1/delete", data={})
    assert resp.status_code == 400
    assert _material_count(app) == 2


# ---------- 课程删除保护与持久化 ----------


def test_course_with_materials_cannot_be_deleted(app, client):
    from models import create_course

    with app.app_context():
        conn = get_db()
        from db import transaction

        with transaction(conn):
            course_id = create_course(
                conn, "仅含资料的课程", None, None, "2026-12-01T12:00:00+08:00"
            )

    post_form(
        client,
        "/materials/new",
        {"title": "关联资料", "course_id": str(course_id)},
    )

    resp = post_form(
        client,
        f"/courses/{course_id}/delete",
        {},
        form_path=f"/courses/{course_id}",
    )
    assert resp.status_code == 302
    html = client.get(f"/courses/{course_id}").get_data(as_text=True)
    assert "无法删除课程" in html
    assert "资料 1 条" in html

    with app.app_context():
        row = get_db().execute(
            "SELECT id FROM course WHERE id = ?", (course_id,)
        ).fetchone()
    assert row is not None


def test_material_persists_across_app_restart(tmp_path):
    first = build_app(tmp_path)
    first_client = first.test_client()
    post_form(
        first_client,
        "/materials/new",
        {"title": "持久化资料", "course_id": "", "tags": "持久化"},
    )

    second = build_app(tmp_path, seed=False)
    html = second.test_client().get("/materials").get_data(as_text=True)
    assert "持久化资料" in html
    assert '<span class="tag">持久化</span>' in html


def test_csrf_token_available_on_form(client):
    token = get_csrf(client, "/materials/new")
    assert token


# ---------- CP5.1 类型筛选与分页 ----------


def _insert_materials(app, count, kind="note", title_prefix="分页资料"):
    import models
    from db import get_db, transaction

    with app.app_context():
        conn = get_db()
        with transaction(conn):
            for index in range(count):
                models.create_material(
                    conn,
                    {
                        "kind": kind,
                        "title": f"{title_prefix}{index:02d}",
                        "course_id": None,
                        "url": None,
                        "obsidian_url": None,
                        "file_name": None,
                        "original_name": None,
                        "file_ext": None,
                        "file_size": None,
                        "content_text": None,
                        "note": None,
                        "tags": "分页",
                    },
                    "2026-11-29T09:00:00+08:00",
                )


def test_type_filter(client):
    html = client.get("/materials?type=note").get_data(as_text=True)
    assert "四级词汇整理" in html
    assert "Flask 官方教程" not in html

    html = client.get("/materials?type=link").get_data(as_text=True)
    assert "Flask 官方教程" in html
    assert "四级词汇整理" not in html

    html = client.get("/materials?type=file").get_data(as_text=True)
    assert "未找到匹配资料" in html

    html = client.get("/materials?type=unknown").get_data(as_text=True)
    assert "Flask 官方教程" in html
    assert "四级词汇整理" in html


def test_type_filter_combines_with_course_and_keyword(app, client):
    c2 = _course_ids(app)["大学英语"]
    html = client.get(
        "/materials", query_string={"type": "note", "course": c2, "q": "英语"}
    ).get_data(as_text=True)
    assert "四级词汇整理" in html
    assert "未找到匹配资料" not in html

    html = client.get(
        "/materials", query_string={"type": "link", "course": c2}
    ).get_data(as_text=True)
    assert "未找到匹配资料" in html


def test_pagination_default_page_size(app, client):
    _insert_materials(app, 19)  # 基线 2 条 + 19 条 = 21 条
    first = client.get("/materials").get_data(as_text=True)
    assert first.count('class="cell-title"') == 20
    assert "第 1 / 2 页" in first
    assert "共 21 条" in first

    second = client.get("/materials?page=2").get_data(as_text=True)
    assert second.count('class="cell-title"') == 1
    assert "第 2 / 2 页" in second


def test_pagination_keeps_search_and_filters(app, client):
    _insert_materials(app, 25)
    html = client.get(
        "/materials", query_string={"q": "分页资料", "type": "note"}
    ).get_data(as_text=True)
    assert "第 1 / 2 页" in html
    assert "page=2" in html
    assert "type=note" in html
    assert "q=" in html

    page_two = client.get(
        "/materials", query_string={"q": "分页资料", "type": "note", "page": 2}
    ).get_data(as_text=True)
    assert "第 2 / 2 页" in page_two
    assert "分页资料" in page_two


def test_pagination_page_out_of_range_clamped(app, client):
    _insert_materials(app, 19)
    html = client.get("/materials?page=99").get_data(as_text=True)
    assert "第 2 / 2 页" in html
    assert html.count('class="cell-title"') == 1


def test_list_shows_type_badges(client):
    html = client.get("/materials").get_data(as_text=True)
    assert 'class="type-badge type-link"' in html
    assert 'class="type-badge type-note"' in html


def test_detail_shows_file_metadata_not_applicable(client):
    html = client.get("/materials/1").get_data(as_text=True)
    assert "资料类型" in html
    assert "网页链接" in html
