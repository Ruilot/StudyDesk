"""课程、章节与学习记录管理。"""

from __future__ import annotations

import sqlite3

from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

import clock
import db
import models
import services.format as fmt
import services.rules as rules
import services.validation as validation

bp = Blueprint("courses", __name__, url_prefix="/courses")

RELATION_LABELS = (
    ("homework", "作业", "条"),
    ("chapter", "章节", "个"),
    ("study_record", "学习记录", "条"),
    ("material", "资料", "条"),
)


def _get_course_or_404(conn: sqlite3.Connection, course_id: int) -> dict:
    course = models.get_course(conn, course_id)
    if course is None:
        abort(404)
    return course


def _get_chapter_or_404(conn: sqlite3.Connection, course_id: int, chapter_id: int) -> dict:
    chapter = models.get_chapter(conn, chapter_id)
    if chapter is None or chapter["course_id"] != course_id:
        abort(404)
    return chapter


def _get_record_or_404(conn: sqlite3.Connection, course_id: int, record_id: int) -> dict:
    record = models.get_record(conn, record_id)
    if record is None or record["course_id"] != course_id:
        abort(404)
    return record


def _render_list(conn: sqlite3.Connection):
    courses = rules.attach_progress(models.list_courses_with_progress(conn))
    for course in courses:
        course["total_text"] = fmt.format_minutes(course["total_minutes"])
    return render_template(
        "courses/list.html",
        courses=courses,
        course_count=models.count(conn, "course"),
        chapter_count=models.count(conn, "chapter"),
        record_count=models.count(conn, "study_record"),
    )


@bp.get("")
def index():
    return _render_list(db.get_db())


@bp.get("/new")
def new():
    return render_template(
        "courses/form.html",
        course=None,
        values={"name": "", "teacher": "", "description": ""},
        errors={},
        mode="new",
    )


@bp.post("/new")
def create():
    conn = db.get_db()
    values, cleaned, errors = validation.validate_course(request.form, conn)
    if errors:
        return (
            render_template(
                "courses/form.html",
                course=None,
                values=values,
                errors=errors,
                mode="new",
            ),
            200,
        )

    try:
        with db.transaction(conn):
            models.create_course(
                conn,
                cleaned["name"],
                cleaned["teacher"],
                cleaned["description"],
                clock.to_iso(clock.now()),
            )
    except sqlite3.IntegrityError:
        errors["name"] = "课程名称已存在"
        return (
            render_template(
                "courses/form.html",
                course=None,
                values=values,
                errors=errors,
                mode="new",
            ),
            200,
        )

    flash("课程已创建，可以添加章节与学习记录", "success")
    return redirect(url_for("courses.index"))


@bp.get("/<int:course_id>")
def detail(course_id: int):
    conn = db.get_db()
    course = models.get_course_progress(conn, course_id)
    if course is None:
        abort(404)

    chapters = models.list_chapters(conn, course_id)
    records = models.list_records(conn, course_id)
    for record in records:
        record["duration_text"] = fmt.format_minutes(record["duration_min"])
    stats = models.record_stats(conn, course_id)
    course["progress"] = rules.progress_percent(
        course["chapter_done"], course["chapter_total"]
    )
    course["total_text"] = fmt.format_minutes(stats["total_minutes"])

    return render_template(
        "courses/detail.html",
        course=course,
        chapters=chapters,
        records=records,
        stats=stats,
        now_text=clock.now().strftime("%Y-%m-%d %H:%M"),
    )


@bp.get("/<int:course_id>/edit")
def edit(course_id: int):
    conn = db.get_db()
    course = _get_course_or_404(conn, course_id)
    values = {
        "name": course["name"],
        "teacher": course["teacher"] or "",
        "description": course["description"] or "",
    }
    return render_template(
        "courses/form.html",
        course=course,
        values=values,
        errors={},
        mode="edit",
    )


@bp.post("/<int:course_id>/edit")
def update(course_id: int):
    conn = db.get_db()
    course = _get_course_or_404(conn, course_id)
    values, cleaned, errors = validation.validate_course(
        request.form, conn, course_id=course_id
    )
    if errors:
        return (
            render_template(
                "courses/form.html",
                course=course,
                values=values,
                errors=errors,
                mode="edit",
            ),
            200,
        )

    try:
        with db.transaction(conn):
            models.update_course(
                conn,
                course_id,
                cleaned["name"],
                cleaned["teacher"],
                cleaned["description"],
            )
    except sqlite3.IntegrityError:
        errors["name"] = "课程名称已存在"
        return (
            render_template(
                "courses/form.html",
                course=course,
                values=values,
                errors=errors,
                mode="edit",
            ),
            200,
        )

    flash("课程已更新", "success")
    return redirect(url_for("courses.detail", course_id=course_id))


@bp.post("/<int:course_id>/delete")
def delete(course_id: int):
    conn = db.get_db()
    course = _get_course_or_404(conn, course_id)
    counts = models.course_relation_counts(conn, course_id)
    blocked = [
        f"{label} {counts[key]} {unit}"
        for key, label, unit in RELATION_LABELS
        if counts[key] > 0
    ]
    if blocked:
        flash(
            "无法删除课程：请先处理关联数据（" + "、".join(blocked) + "）",
            "error",
        )
        return redirect(url_for("courses.detail", course_id=course_id))

    with db.transaction(conn):
        models.delete_course(conn, course_id)
    flash(f"已删除课程《{course['name']}》", "success")
    return redirect(url_for("courses.index"))


# ---------- 章节 ----------


@bp.get("/<int:course_id>/chapters/new")
def chapter_new(course_id: int):
    course = _get_course_or_404(db.get_db(), course_id)
    return render_template(
        "chapters/form.html",
        course=course,
        values={"title": "", "sort_order": ""},
        errors={},
        mode="new",
        chapter_id=None,
    )


@bp.post("/<int:course_id>/chapters/new")
def chapter_create(course_id: int):
    conn = db.get_db()
    course = _get_course_or_404(conn, course_id)
    values, cleaned, errors = validation.validate_chapter(request.form)
    if errors:
        return (
            render_template(
                "chapters/form.html",
                course=course,
                values=values,
                errors=errors,
                mode="new",
                chapter_id=None,
            ),
            200,
        )

    with db.transaction(conn):
        models.create_chapter(
            conn,
            course_id,
            cleaned["title"],
            cleaned["sort_order"],
            clock.to_iso(clock.now()),
        )
    flash("章节已添加", "success")
    return redirect(url_for("courses.detail", course_id=course_id))


@bp.get("/<int:course_id>/chapters/<int:chapter_id>/edit")
def chapter_edit(course_id: int, chapter_id: int):
    conn = db.get_db()
    course = _get_course_or_404(conn, course_id)
    chapter = _get_chapter_or_404(conn, course_id, chapter_id)
    values = {"title": chapter["title"], "sort_order": str(chapter["sort_order"])}
    return render_template(
        "chapters/form.html",
        course=course,
        values=values,
        errors={},
        mode="edit",
        chapter_id=chapter_id,
    )


@bp.post("/<int:course_id>/chapters/<int:chapter_id>/edit")
def chapter_update(course_id: int, chapter_id: int):
    conn = db.get_db()
    course = _get_course_or_404(conn, course_id)
    _get_chapter_or_404(conn, course_id, chapter_id)
    values, cleaned, errors = validation.validate_chapter(request.form)
    if errors:
        return (
            render_template(
                "chapters/form.html",
                course=course,
                values=values,
                errors=errors,
                mode="edit",
                chapter_id=chapter_id,
            ),
            200,
        )

    with db.transaction(conn):
        models.update_chapter(
            conn, chapter_id, cleaned["title"], cleaned["sort_order"]
        )
    flash("章节已更新", "success")
    return redirect(url_for("courses.detail", course_id=course_id))


@bp.post("/<int:course_id>/chapters/<int:chapter_id>/toggle")
def chapter_toggle(course_id: int, chapter_id: int):
    conn = db.get_db()
    _get_course_or_404(conn, course_id)
    chapter = _get_chapter_or_404(conn, course_id, chapter_id)

    is_done = not bool(chapter["is_done"])
    with db.transaction(conn):
        models.set_chapter_done(
            conn,
            chapter_id,
            is_done,
            clock.to_iso(clock.now()) if is_done else None,
        )
    flash(
        f"章节《{chapter['title']}》已标记完成"
        if is_done
        else f"章节《{chapter['title']}》已恢复未完成",
        "success",
    )
    return redirect(url_for("courses.detail", course_id=course_id))


@bp.post("/<int:course_id>/chapters/<int:chapter_id>/delete")
def chapter_delete(course_id: int, chapter_id: int):
    conn = db.get_db()
    _get_course_or_404(conn, course_id)
    chapter = _get_chapter_or_404(conn, course_id, chapter_id)

    with db.transaction(conn):
        models.delete_chapter(conn, chapter_id)
    flash(f"已删除章节《{chapter['title']}》", "success")
    return redirect(url_for("courses.detail", course_id=course_id))


# ---------- 学习记录 ----------


def _render_record_form(
    conn: sqlite3.Connection,
    course: dict,
    values: dict,
    errors: dict,
    record_id: int | None = None,
):
    return render_template(
        "records/form.html",
        course=course,
        courses=models.list_courses(conn),
        values=values,
        errors=errors,
        mode="edit" if record_id else "new",
        record_id=record_id,
    )


@bp.get("/<int:course_id>/records/new")
def record_new(course_id: int):
    conn = db.get_db()
    course = _get_course_or_404(conn, course_id)
    return _render_record_form(
        conn,
        course,
        {
            "course_id": str(course_id),
            "study_date": clock.today().isoformat(),
            "duration_min": "",
            "note": "",
        },
        {},
    )


@bp.post("/<int:course_id>/records/new")
def record_create(course_id: int):
    conn = db.get_db()
    course = _get_course_or_404(conn, course_id)
    values, cleaned, errors = validation.validate_record(request.form, conn)
    if errors:
        return _render_record_form(conn, course, values, errors), 200

    with db.transaction(conn):
        models.create_record(
            conn,
            cleaned["course_id"],
            cleaned["study_date"],
            cleaned["duration_min"],
            cleaned["note"],
            clock.to_iso(clock.now()),
        )
    flash("学习记录已添加", "success")
    return redirect(url_for("courses.detail", course_id=cleaned["course_id"]))


@bp.get("/<int:course_id>/records/<int:record_id>/edit")
def record_edit(course_id: int, record_id: int):
    conn = db.get_db()
    course = _get_course_or_404(conn, course_id)
    record = _get_record_or_404(conn, course_id, record_id)
    return _render_record_form(
        conn,
        course,
        {
            "course_id": str(record["course_id"]),
            "study_date": record["study_date"],
            "duration_min": str(record["duration_min"]),
            "note": record["note"] or "",
        },
        {},
        record_id=record_id,
    )


@bp.post("/<int:course_id>/records/<int:record_id>/edit")
def record_update(course_id: int, record_id: int):
    conn = db.get_db()
    course = _get_course_or_404(conn, course_id)
    _get_record_or_404(conn, course_id, record_id)
    values, cleaned, errors = validation.validate_record(request.form, conn)
    if errors:
        return (
            _render_record_form(conn, course, values, errors, record_id=record_id),
            200,
        )

    with db.transaction(conn):
        models.update_record(
            conn,
            record_id,
            cleaned["course_id"],
            cleaned["study_date"],
            cleaned["duration_min"],
            cleaned["note"],
        )
    flash("学习记录已更新", "success")
    return redirect(url_for("courses.detail", course_id=cleaned["course_id"]))


@bp.post("/<int:course_id>/records/<int:record_id>/delete")
def record_delete(course_id: int, record_id: int):
    conn = db.get_db()
    _get_course_or_404(conn, course_id)
    _get_record_or_404(conn, course_id, record_id)

    with db.transaction(conn):
        models.delete_record(conn, record_id)
    flash("学习记录已删除", "success")
    return redirect(url_for("courses.detail", course_id=course_id))
