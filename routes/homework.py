"""作业管理：列表、筛选、排序、增删改与完成状态切换。"""

from __future__ import annotations

from datetime import datetime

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
import services.rules as rules
import services.validation as validation

bp = Blueprint("homework", __name__, url_prefix="/homework")


def _redirect_back():
    """只允许跳回站内相对路径，避免开放重定向。"""
    target = request.form.get("next", "")
    if target.startswith("/") and not target.startswith("//"):
        return redirect(target)
    return redirect(url_for("homework.index"))


def _form_values(row: dict) -> dict:
    due_at = datetime.fromisoformat(row["due_at"])
    return {
        "title": row["title"],
        "course_id": str(row["course_id"]),
        "due_at": due_at.strftime("%Y-%m-%dT%H:%M"),
        "priority": row["priority"],
        "note": row["note"] or "",
    }


def _render_form(values: dict, errors: dict, homework_id: int | None = None):
    return render_template(
        "homework/form.html",
        values=values,
        errors=errors,
        courses=models.list_courses(db.get_db()),
        homework_id=homework_id,
        mode="edit" if homework_id else "new",
    )


@bp.get("")
def index():
    conn = db.get_db()

    status = request.args.get("status", "all")
    if status not in rules.STATUS_FILTERS:
        status = "all"

    sort = request.args.get("sort", "asc")
    if sort not in ("asc", "desc"):
        sort = "asc"

    course_id = None
    course_param = request.args.get("course", "").strip()
    if course_param.isdigit():
        candidate = int(course_param)
        if models.get_course(conn, candidate) is not None:
            course_id = candidate

    rows = models.list_homeworks(conn, course_id=course_id, sort=sort)
    annotated = rules.annotate(rows, clock.now())
    summary = rules.summarize(annotated)
    visible = rules.filter_by_status(annotated, status)

    return render_template(
        "homework/list.html",
        homeworks=visible,
        summary=summary,
        status=status,
        sort=sort,
        course_id=course_id,
        courses=models.list_courses(conn),
        total_count=models.count(conn, "homework"),
        now_text=clock.now().strftime("%Y-%m-%d %H:%M"),
    )


@bp.get("/new")
def new():
    return _render_form({"priority": "中", "title": "", "course_id": "", "due_at": "", "note": ""}, {})


@bp.post("/new")
def create():
    conn = db.get_db()
    values, cleaned, errors = validation.validate_homework(request.form, conn)
    if errors:
        return _render_form(values, errors), 200

    with db.transaction(conn):
        models.create_homework(
            conn,
            {**cleaned, "due_at": clock.to_iso(cleaned["due_at"])},
            clock.to_iso(clock.now()),
        )
    flash("作业已创建", "success")
    return redirect(url_for("homework.index"))


@bp.get("/<int:homework_id>/edit")
def edit(homework_id: int):
    row = models.get_homework(db.get_db(), homework_id)
    if row is None:
        abort(404)
    return _render_form(_form_values(row), {}, homework_id=homework_id)


@bp.post("/<int:homework_id>/edit")
def update(homework_id: int):
    conn = db.get_db()
    if models.get_homework(conn, homework_id) is None:
        abort(404)

    values, cleaned, errors = validation.validate_homework(request.form, conn)
    if errors:
        return _render_form(values, errors, homework_id=homework_id), 200

    with db.transaction(conn):
        models.update_homework(
            conn,
            homework_id,
            {**cleaned, "due_at": clock.to_iso(cleaned["due_at"])},
        )
    flash("作业已更新", "success")
    return redirect(url_for("homework.index"))


@bp.post("/<int:homework_id>/delete")
def delete(homework_id: int):
    conn = db.get_db()
    row = models.get_homework(conn, homework_id)
    if row is None:
        abort(404)

    with db.transaction(conn):
        models.delete_homework(conn, homework_id)
    flash(f"已删除作业《{row['title']}》", "success")
    return _redirect_back()


@bp.post("/<int:homework_id>/toggle")
def toggle(homework_id: int):
    conn = db.get_db()
    row = models.get_homework(conn, homework_id)
    if row is None:
        abort(404)

    is_done = not bool(row["is_done"])
    with db.transaction(conn):
        models.set_homework_done(conn, homework_id, is_done)
    if is_done:
        flash(f"已将《{row['title']}》标记为已完成", "success")
    else:
        flash(f"已将《{row['title']}》恢复为未完成", "success")
    return _redirect_back()
