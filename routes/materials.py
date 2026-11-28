"""学习资料管理：列表、搜索、课程筛选与增删改查。"""

from __future__ import annotations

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
import services.validation as validation

bp = Blueprint("materials", __name__, url_prefix="/materials")

EMPTY_VALUES = {"title": "", "course_id": "", "url": "", "note": "", "tags": ""}


def _split_tags(tags: str | None) -> list[str]:
    """标签以英文逗号分隔，仅用于展示。"""
    if not tags:
        return []
    return [tag.strip() for tag in tags.split(",") if tag.strip()]


def _form_values(row: dict) -> dict:
    return {
        "title": row["title"],
        "course_id": str(row["course_id"]) if row["course_id"] is not None else "",
        "url": row["url"] or "",
        "note": row["note"] or "",
        "tags": row["tags"] or "",
    }


def _render_form(
    values: dict, errors: dict, material_id: int | None = None
):
    return render_template(
        "materials/form.html",
        values=values,
        errors=errors,
        courses=models.list_courses(db.get_db()),
        material_id=material_id,
        mode="edit" if material_id else "new",
    )


@bp.get("")
def index():
    conn = db.get_db()

    keyword = request.args.get("q", "").strip()

    course_id = None
    course_param = request.args.get("course", "").strip()
    if course_param.isdigit():
        candidate = int(course_param)
        if candidate > 0 and models.get_course(conn, candidate) is not None:
            course_id = candidate

    rows = models.list_materials(
        conn, keyword=keyword or None, course_id=course_id
    )
    materials = []
    for row in rows:
        item = dict(row)
        item["tag_list"] = _split_tags(item["tags"])
        materials.append(item)

    return render_template(
        "materials/list.html",
        materials=materials,
        keyword=keyword,
        course_id=course_id,
        courses=models.list_courses(conn),
        total_count=models.count(conn, "material"),
        filtered=bool(keyword) or course_id is not None,
    )


@bp.get("/new")
def new():
    return _render_form(dict(EMPTY_VALUES), {})


@bp.post("/new")
def create():
    conn = db.get_db()
    values, cleaned, errors = validation.validate_material(request.form, conn)
    if errors:
        return _render_form(values, errors), 200

    with db.transaction(conn):
        models.create_material(conn, cleaned, clock.to_iso(clock.now()))
    flash("学习资料已创建", "success")
    return redirect(url_for("materials.index"))


@bp.get("/<int:material_id>")
def detail(material_id: int):
    row = models.get_material(db.get_db(), material_id)
    if row is None:
        abort(404)
    return render_template(
        "materials/detail.html",
        material=row,
        tag_list=_split_tags(row["tags"]),
    )


@bp.get("/<int:material_id>/edit")
def edit(material_id: int):
    row = models.get_material(db.get_db(), material_id)
    if row is None:
        abort(404)
    return _render_form(_form_values(row), {}, material_id=material_id)


@bp.post("/<int:material_id>/edit")
def update(material_id: int):
    conn = db.get_db()
    if models.get_material(conn, material_id) is None:
        abort(404)

    values, cleaned, errors = validation.validate_material(request.form, conn)
    if errors:
        return _render_form(values, errors, material_id=material_id), 200

    with db.transaction(conn):
        models.update_material(conn, material_id, cleaned)
    flash("学习资料已更新", "success")
    return redirect(url_for("materials.detail", material_id=material_id))


@bp.post("/<int:material_id>/delete")
def delete(material_id: int):
    conn = db.get_db()
    row = models.get_material(conn, material_id)
    if row is None:
        abort(404)

    with db.transaction(conn):
        models.delete_material(conn, material_id)
    flash(f"已删除资料《{row['title']}》", "success")
    return redirect(url_for("materials.index"))
