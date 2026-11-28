"""CP5.1 Obsidian 链接：严格校验、规范化与跳转入口。"""

from __future__ import annotations

import pytest

from conftest import post_form
from db import get_db

VALID_URL = "obsidian://open?vault=MyVault&file=AI%2FAgent.md"
OBSIDIAN_ERROR = "Obsidian 链接只支持 obsidian://open，且参数仅限 vault 与 file"


def _rows(app):
    with app.app_context():
        return get_db().execute(
            "SELECT id, kind, title, url, obsidian_url FROM material ORDER BY id"
        ).fetchall()


def _create_obsidian(client, url, title="Agent 笔记"):
    return post_form(
        client,
        "/materials/new",
        {
            "title": title,
            "kind": "obsidian",
            "course_id": "",
            "obsidian_url": url,
        },
    )


def test_valid_obsidian_link_saved_and_linked(app, client):
    resp = _create_obsidian(client, VALID_URL)
    assert resp.status_code == 302

    rows = _rows(app)
    created = rows[-1]
    assert created["kind"] == "obsidian"
    assert created["url"] is None
    assert created["obsidian_url"] == VALID_URL

    detail = client.get(f"/materials/{created['id']}").get_data(as_text=True)
    assert "在 Obsidian 中打开" in detail
    assert 'href="obsidian://open?vault=MyVault&amp;file=AI%2FAgent.md"' in detail
    assert 'target="_blank"' in detail
    assert 'rel="noopener noreferrer"' in detail

    listing = client.get("/materials").get_data(as_text=True)
    assert "在 Obsidian 中打开" in listing
    assert "Obsidian" in listing


def test_obsidian_link_is_rebuilt_canonically(app, client):
    raw = "obsidian://open?file=AI%2FMy%20Note.md&vault=My%20Vault"
    resp = _create_obsidian(client, raw, title="规范化")
    assert resp.status_code == 302
    stored = _rows(app)[-1]["obsidian_url"]
    assert stored == "obsidian://open?vault=My%20Vault&file=AI%2FMy%20Note.md"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        # Vault 名称含空格：%20 不得变成 +
        (
            "obsidian://open?vault=Obsidian%20Vault&file=%E7%AE%97%E6%B3%95%2F%E4%BA%8C%E5%88%86%E5%9B%BE",
            "obsidian://open?vault=Obsidian%20Vault&file=%E7%AE%97%E6%B3%95%2F%E4%BA%8C%E5%88%86%E5%9B%BE",
        ),
        # 笔记名称含空格
        (
            "obsidian://open?vault=MyVault&file=AI%2FMy%20Note.md",
            "obsidian://open?vault=MyVault&file=AI%2FMy%20Note.md",
        ),
        # 中文 Vault 与中文笔记
        (
            "obsidian://open?vault=%E6%88%91%E7%9A%84%E7%AC%94%E8%AE%B0&file=%E7%AE%97%E6%B3%95.md",
            "obsidian://open?vault=%E6%88%91%E7%9A%84%E7%AC%94%E8%AE%B0&file=%E7%AE%97%E6%B3%95.md",
        ),
        # 中文多级子目录
        (
            "obsidian://open?vault=%E5%AD%A6%E4%B9%A0&file=%E8%AE%A1%E7%AE%97%E6%9C%BA%2F%E7%AE%97%E6%B3%95%2F%E4%BA%8C%E5%88%86%E5%9B%BE.md",
            "obsidian://open?vault=%E5%AD%A6%E4%B9%A0&file=%E8%AE%A1%E7%AE%97%E6%9C%BA%2F%E7%AE%97%E6%B3%95%2F%E4%BA%8C%E5%88%86%E5%9B%BE.md",
        ),
        # 真实加号：%2B 必须保持 %2B，不能变成空格或裸 +
        (
            "obsidian://open?vault=C%2B%2BVault&file=C%2B%2B%2F%E6%A8%A1%E6%9D%BF.md",
            "obsidian://open?vault=C%2B%2BVault&file=C%2B%2B%2F%E6%A8%A1%E6%9D%BF.md",
        ),
        # 未编码的原始空格按空格处理并规范为 %20
        (
            "obsidian://open?vault=Obsidian Vault&file=AI/My Note.md",
            "obsidian://open?vault=Obsidian%20Vault&file=AI%2FMy%20Note.md",
        ),
    ],
)
def test_obsidian_encoding_matches_spec(app, client, raw, expected):
    resp = _create_obsidian(client, raw, title="编码用例")
    assert resp.status_code == 302
    assert _rows(app)[-1]["obsidian_url"] == expected


def test_obsidian_href_in_list_and_detail(app, client):
    url = (
        "obsidian://open?vault=Obsidian%20Vault"
        "&file=%E7%AE%97%E6%B3%95%2F%E4%BA%8C%E5%88%86%E5%9B%BE"
    )
    _create_obsidian(client, url, title="二分图")
    rows = _rows(app)
    material_id = rows[-1]["id"]
    expected_href = (
        'href="obsidian://open?vault=Obsidian%20Vault'
        '&amp;file=%E7%AE%97%E6%B3%95%2F%E4%BA%8C%E5%88%86%E5%9B%BE"'
    )

    listing = client.get("/materials").get_data(as_text=True)
    detail = client.get(f"/materials/{material_id}").get_data(as_text=True)
    assert expected_href in listing
    assert expected_href in detail
    assert "vault=Obsidian+Vault" not in listing
    assert "vault=Obsidian+Vault" not in detail


def test_saved_plus_link_repaired_after_resave(app, client):
    """CP5.1 旧版本保存的 + 形式链接，重新编辑保存后应规范为 %20 且不重复编码。"""
    legacy = (
        "obsidian://open?vault=Obsidian+Vault"
        "&file=%E7%AE%97%E6%B3%95%2F%E4%BA%8C%E5%88%86%E5%9B%BE"
    )
    with app.app_context():
        conn = get_db()
        from db import transaction

        with transaction(conn):
            cursor = conn.execute(
                "INSERT INTO material (kind, title, obsidian_url, created_at) "
                "VALUES ('obsidian', '旧链接', ?, '2026-12-01T20:00:00+08:00')",
                (legacy,),
            )
            material_id = cursor.lastrowid

    edit_html = client.get(f"/materials/{material_id}/edit").get_data(as_text=True)
    assert "Obsidian+Vault" in edit_html  # 回填历史原值

    resp = post_form(
        client,
        f"/materials/{material_id}/edit",
        {
            "title": "旧链接",
            "course_id": "",
            "obsidian_url": legacy,
        },
    )
    assert resp.status_code == 302

    with app.app_context():
        stored = get_db().execute(
            "SELECT obsidian_url FROM material WHERE id = ?", (material_id,)
        ).fetchone()[0]
    assert stored == (
        "obsidian://open?vault=Obsidian%20Vault"
        "&file=%E7%AE%97%E6%B3%95%2F%E4%BA%8C%E5%88%86%E5%9B%BE"
    )
    assert "%2520" not in stored

    detail = client.get(f"/materials/{material_id}").get_data(as_text=True)
    assert "vault=Obsidian%20Vault" in detail


@pytest.mark.parametrize(
    "url",
    [
        "obsidian://new?vault=MyVault&file=AI%2FAgent.md",
        "obsidian://search?vault=MyVault&query=test",
        "obsidian://hook?vault=MyVault&file=x.md",
        "obsidian://advanced-uri?vault=MyVault&file=x.md",
        "obsidian://open",
        "obsidian://open?vault=MyVault",
        "obsidian://open?file=AI%2FAgent.md",
        "obsidian://open?vault=MyVault&file=AI%2FAgent.md&mode=append",
        "obsidian://open?vault=MyVault&vault=Other&file=x.md",
        "obsidian://open?vault=MyVault&file=x.md&x-success=https://evil.test",
        "obsidian://open?vault=MyVault&file=../secret.md",
        "obsidian://open?vault=MyVault&file=%2Fetc%2Fpasswd",
        "obsidian://open?vault=MyVault&file=AI%5CAgent.md",
        "obsidian://open?vault=..&file=x.md",
        "obsidian://open?vault=MyVault&file=x.md#fragment",
        "obsidian://open/extra?vault=MyVault&file=x.md",
        "javascript:alert(1)",
        "https://example.com/note.md",
        "file:///C:/secret.md",
        "data:text/plain,hello",
        "obsidian://open?vault=&file=x.md",
        "obsidian://open?vault=MyVault&file=",
        "obsidian://open?vault=MyVault&file=x.md&file=y.md",
    ],
)
def test_invalid_obsidian_links_rejected(app, client, url):
    before = len(_rows(app))
    resp = _create_obsidian(client, url)
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert OBSIDIAN_ERROR in html
    assert len(_rows(app)) == before


def test_obsidian_link_required(app, client):
    resp = post_form(
        client,
        "/materials/new",
        {"title": "缺少链接", "kind": "obsidian", "obsidian_url": ""},
    )
    assert resp.status_code == 200
    assert "请填写 Obsidian 笔记链接" in resp.get_data(as_text=True)


def test_obsidian_edit_keeps_type(app, client):
    _create_obsidian(client, VALID_URL)
    with app.app_context():
        material_id = get_db().execute(
            "SELECT id FROM material WHERE kind = 'obsidian' ORDER BY id DESC"
        ).fetchone()["id"]

    new_url = "obsidian://open?vault=Study&file=CS%2FOS.md"
    resp = post_form(
        client,
        f"/materials/{material_id}/edit",
        {
            "title": "操作系统笔记",
            "course_id": "",
            "obsidian_url": new_url,
            "note": "仅引用",
            "tags": "OS",
        },
    )
    assert resp.status_code == 302

    rows = _rows(app)
    row = next(item for item in rows if item["id"] == material_id)
    assert row["kind"] == "obsidian"
    assert row["obsidian_url"] == new_url
    assert row["url"] is None

    detail = client.get(f"/materials/{material_id}").get_data(as_text=True)
    assert "操作系统笔记" in detail
    assert "仅引用" in detail


def test_obsidian_edit_rejects_unsafe_link(app, client):
    _create_obsidian(client, VALID_URL)
    with app.app_context():
        material_id = get_db().execute(
            "SELECT id FROM material WHERE kind = 'obsidian' ORDER BY id DESC"
        ).fetchone()["id"]

    resp = post_form(
        client,
        f"/materials/{material_id}/edit",
        {
            "title": "Agent 笔记",
            "course_id": "",
            "obsidian_url": "obsidian://new?vault=MyVault&file=x.md",
        },
    )
    assert resp.status_code == 200
    assert OBSIDIAN_ERROR in resp.get_data(as_text=True)

    with app.app_context():
        stored = get_db().execute(
            "SELECT obsidian_url FROM material WHERE id = ?", (material_id,)
        ).fetchone()[0]
    assert stored == VALID_URL
