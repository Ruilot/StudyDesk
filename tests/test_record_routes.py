"""学习记录：新增、校验、统计、编辑换课程、删除与持久化。"""

from __future__ import annotations

import db
from app import create_app
from conftest import FIXED_NOW, build_app, get_csrf, post_form


def _course_id(app, name="数据结构"):
    with app.app_context():
        return db.get_db().execute(
            "SELECT id FROM course WHERE name = ?", (name,)
        ).fetchone()["id"]


def _record_count(app, course_id):
    with app.app_context():
        return db.get_db().execute(
            "SELECT COUNT(*) FROM study_record WHERE course_id = ?", (course_id,)
        ).fetchone()[0]


def _record_id(app, course_id, duration_min):
    with app.app_context():
        return db.get_db().execute(
            "SELECT id FROM study_record WHERE course_id = ? AND duration_min = ?",
            (course_id, duration_min),
        ).fetchone()["id"]


def _detail(client, course_id):
    return client.get(f"/courses/{course_id}").get_data(as_text=True)


def test_add_record_and_stats(client, app):
    c1 = _course_id(app)
    resp = post_form(
        client,
        f"/courses/{c1}/records/new",
        {
            "course_id": str(c1),
            "study_date": "2026-12-01",
            "duration_min": "90",
            "note": "栈与队列",
        },
    )
    assert resp.status_code == 302

    html = _detail(client, c1)
    assert "栈与队列" in html
    assert "2 小时 30 分钟" in html
    assert "2 条学习记录" in html
    assert _record_count(app, c1) == 2


def test_add_record_validation(client, app):
    c1 = _course_id(app)
    cases = [
        ({"course_id": str(c1), "study_date": "2026-12-01", "duration_min": "0"}, "学习时长需为 1～1440 的整数分钟"),
        ({"course_id": str(c1), "study_date": "2026-12-01", "duration_min": "1441"}, "学习时长需为 1～1440 的整数分钟"),
        ({"course_id": str(c1), "study_date": "2026-12-01", "duration_min": "abc"}, "学习时长需为 1～1440 的整数分钟"),
        ({"course_id": str(c1), "study_date": "2026-12-01", "duration_min": ""}, "学习时长不能为空"),
        ({"course_id": str(c1), "study_date": "2026-12-02", "duration_min": "60"}, "学习日期不能晚于今天"),
        ({"course_id": str(c1), "study_date": "2026-13-45", "duration_min": "60"}, "学习日期格式不正确"),
        ({"course_id": str(c1), "study_date": "", "duration_min": "60"}, "学习日期不能为空"),
        ({"course_id": "9999", "study_date": "2026-12-01", "duration_min": "60"}, "课程不存在"),
        ({"course_id": "9999", "study_date": "2026-12-01", "duration_min": "60"}, "请选择有效的课程"),
        ({"course_id": "", "study_date": "2026-12-01", "duration_min": "60"}, "请选择所属课程"),
        ({"course_id": str(c1), "study_date": "2026-12-01", "duration_min": "60", "note": "n" * 1001}, "学习心得不能超过 1000 个字符"),
    ]
    for payload, message in cases:
        resp = post_form(client, f"/courses/{c1}/records/new", payload)
        assert resp.status_code == 200
        assert message in resp.get_data(as_text=True)
    assert _record_count(app, c1) == 1


def test_past_date_allowed(client, app):
    c1 = _course_id(app)
    resp = post_form(
        client,
        f"/courses/{c1}/records/new",
        {
            "course_id": str(c1),
            "study_date": "2026-11-01",
            "duration_min": "45",
            "note": "补录",
        },
    )
    assert resp.status_code == 302
    assert "2026-11-01" in _detail(client, c1)


def test_record_order_and_cumulative_stats(client, app):
    c1 = _course_id(app)
    for study_date, duration in (
        ("2026-11-30", "30"),
        ("2026-11-29", "90"),
        ("2026-11-28", "20"),
    ):
        post_form(
            client,
            f"/courses/{c1}/records/new",
            {
                "course_id": str(c1),
                "study_date": study_date,
                "duration_min": duration,
                "note": "",
            },
        )

    html = _detail(client, c1)
    # 只在“学习记录”表格区域内比对行顺序，避免页脚当前日期等文本干扰
    record_section = html[html.index("<h2>学习记录</h2>"):]
    positions = [
        record_section.index(f'cell-nowrap">{day}<')
        for day in ("2026-12-01", "2026-11-30", "2026-11-29", "2026-11-28")
    ]
    assert positions == sorted(positions)
    assert "3 小时 20 分钟" in html
    assert "4 条学习记录" in html


def test_edit_record_and_change_course(client, app):
    c1 = _course_id(app)
    c2 = _course_id(app, "大学英语")

    post_form(
        client,
        f"/courses/{c2}/records/new",
        {
            "course_id": str(c2),
            "study_date": "2026-12-01",
            "duration_min": "30",
            "note": "单词",
        },
    )
    record_id = _record_id(app, c1, 60)

    html = client.get(f"/courses/{c1}/records/{record_id}/edit").get_data(as_text=True)
    assert 'value="2026-12-01"' in html
    assert 'value="60"' in html
    assert "链表基础" in html

    resp = post_form(
        client,
        f"/courses/{c1}/records/{record_id}/edit",
        {
            "course_id": str(c1),
            "study_date": "2026-12-01",
            "duration_min": "90",
            "note": "链表与栈",
        },
    )
    assert resp.status_code == 302
    assert "链表与栈" in _detail(client, c1)

    resp = post_form(
        client,
        f"/courses/{c1}/records/{record_id}/edit",
        {
            "course_id": str(c2),
            "study_date": "2026-12-01",
            "duration_min": "90",
            "note": "链表与栈",
        },
    )
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith(f"/courses/{c2}")

    c1_html = _detail(client, c1)
    c2_html = _detail(client, c2)
    assert "0 条学习记录" in c1_html
    assert "0 分钟" in c1_html
    assert "2 小时" in c2_html
    assert "2 条学习记录" in c2_html
    # 更换记录所属课程不影响章节完成状态与进度
    assert "33%" in c1_html


def test_edit_record_invalid_course_and_duration(client, app):
    c1 = _course_id(app)
    record_id = _record_id(app, c1, 60)

    resp = post_form(
        client,
        f"/courses/{c1}/records/{record_id}/edit",
        {
            "course_id": "9999",
            "study_date": "2026-12-01",
            "duration_min": "90",
            "note": "应被拒绝",
        },
    )
    assert resp.status_code == 200
    assert "请选择有效的课程" in resp.get_data(as_text=True)

    resp = post_form(
        client,
        f"/courses/{c1}/records/{record_id}/edit",
        {
            "course_id": str(c1),
            "study_date": "2026-12-01",
            "duration_min": "0",
            "note": "应被拒绝",
        },
    )
    assert resp.status_code == 200
    assert "学习时长需为 1～1440 的整数分钟" in resp.get_data(as_text=True)

    with app.app_context():
        row = db.get_db().execute(
            "SELECT course_id, duration_min, note FROM study_record WHERE id = ?",
            (record_id,),
        ).fetchone()
    assert row["course_id"] == c1
    assert row["duration_min"] == 60
    assert row["note"] == "链表基础"


def test_delete_record_and_stats(client, app):
    c1 = _course_id(app)
    post_form(
        client,
        f"/courses/{c1}/records/new",
        {
            "course_id": str(c1),
            "study_date": "2026-12-01",
            "duration_min": "90",
            "note": "追加",
        },
    )
    record_id = _record_id(app, c1, 90)

    html = _detail(client, c1)
    assert f'data-confirm="确定删除 2026-12-01 的 1 小时 30 分钟 学习记录吗？"' in html
    assert "2 小时 30 分钟" in html

    assert client.get(f"/courses/{c1}/records/{record_id}/delete").status_code == 405

    resp = post_form(
        client,
        f"/courses/{c1}/records/{record_id}/delete",
        {},
        form_path=f"/courses/{c1}",
    )
    assert resp.status_code == 302
    html = _detail(client, c1)
    assert "1 小时" in html
    assert "1 条学习记录" in html
    assert _record_count(app, c1) == 1


def test_delete_record_unblocks_course_deletion(client, app):
    post_form(
        client,
        "/courses/new",
        {"name": "临时课程", "teacher": "", "description": ""},
        form_path="/courses/new",
    )
    with app.app_context():
        course_id = db.get_db().execute(
            "SELECT id FROM course WHERE name = ?", ("临时课程",)
        ).fetchone()["id"]

    post_form(
        client,
        f"/courses/{course_id}/records/new",
        {
            "course_id": str(course_id),
            "study_date": "2026-12-01",
            "duration_min": "600",
            "note": "",
        },
    )
    record_id = _record_id(app, course_id, 600)

    post_form(
        client,
        f"/courses/{course_id}/delete",
        {},
        form_path=f"/courses/{course_id}",
    )
    html = _detail(client, course_id)
    assert "请先处理关联数据" in html
    assert "学习记录 1 条" in html

    post_form(
        client,
        f"/courses/{course_id}/records/{record_id}/delete",
        {},
        form_path=f"/courses/{course_id}",
    )
    resp = post_form(
        client,
        f"/courses/{course_id}/delete",
        {},
        form_path="/courses",
    )
    assert resp.status_code == 302
    assert client.get(f"/courses/{course_id}").status_code == 404


def test_record_note_xss_escaped(client, app):
    c1 = _course_id(app)
    note = "<script>alert('record')</script>"
    post_form(
        client,
        f"/courses/{c1}/records/new",
        {
            "course_id": str(c1),
            "study_date": "2026-12-01",
            "duration_min": "15",
            "note": note,
        },
    )

    html = _detail(client, c1)
    assert "&lt;script&gt;alert(&#39;record&#39;)&lt;/script&gt;" in html
    assert note not in html

    record_id = _record_id(app, c1, 15)
    edit_html = client.get(
        f"/courses/{c1}/records/{record_id}/edit"
    ).get_data(as_text=True)
    assert "&lt;script&gt;alert(&#39;record&#39;)&lt;/script&gt;" in edit_html
    assert note not in edit_html


def test_missing_record_returns_404(client, app):
    c1 = _course_id(app)
    c2 = _course_id(app, "大学英语")
    record_id = _record_id(app, c1, 60)

    assert client.get(f"/courses/{c1}/records/9999/edit").status_code == 404
    assert client.get(f"/courses/{c2}/records/{record_id}/edit").status_code == 404
    token = get_csrf(client, f"/courses/{c1}")
    assert (
        client.post(
            f"/courses/{c1}/records/9999/delete", data={"csrf_token": token}
        ).status_code
        == 404
    )


def test_record_csrf_required(client, app):
    c1 = _course_id(app)
    resp = client.post(
        f"/courses/{c1}/records/new",
        data={
            "course_id": str(c1),
            "study_date": "2026-12-01",
            "duration_min": "60",
        },
    )
    assert resp.status_code == 400
    assert _record_count(app, c1) == 1


def test_record_persistence(tmp_path):
    app1 = build_app(tmp_path, seed=True)
    c1 = _course_id(app1)
    client1 = app1.test_client()
    post_form(
        client1,
        f"/courses/{c1}/records/new",
        {
            "course_id": str(c1),
            "study_date": "2026-12-01",
            "duration_min": "75",
            "note": "持久化记录",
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
    html = app2.test_client().get(f"/courses/{c1}").get_data(as_text=True)
    assert "持久化记录" in html
    assert "2 小时 15 分钟" in html
