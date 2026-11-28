"""学习资料管理：列表、搜索、类型筛选、分页、增删改查与文件管理。"""

from __future__ import annotations

from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

import clock
import db
import models
import services.storage as storage
import services.validation as validation

bp = Blueprint("materials", __name__, url_prefix="/materials")

KIND_LABELS = {
    "link": "网页链接",
    "note": "纯文本笔记",
    "obsidian": "Obsidian 笔记",
    "file": "本地文件",
}


def _split_tags(tags: str | None) -> list[str]:
    """标签以英文逗号分隔，仅用于展示。"""
    if not tags:
        return []
    return [tag.strip() for tag in tags.split(",") if tag.strip()]


def _size_text(size: int | None) -> str:
    if not size:
        return "—"
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def material_view(row: dict) -> dict:
    """补充列表与详情共用的展示字段；首页最近资料复用同一实现。"""
    item = dict(row)
    item["tag_list"] = _split_tags(item["tags"])
    item["type_label"] = KIND_LABELS.get(item["kind"], item["kind"])
    item["size_text"] = _size_text(item["file_size"])
    item["created_text"] = (item["created_at"] or "").replace("T", " ")[:16]
    item["file_label"] = storage.file_type_label(item["file_ext"])
    return item


def _form_values(row: dict) -> dict:
    return {
        "kind": row["kind"],
        "title": row["title"],
        "course_id": str(row["course_id"]) if row["course_id"] is not None else "",
        "url": row["url"] or "",
        "obsidian_url": row["obsidian_url"] or "",
        "note": row["note"] or "",
        "tags": row["tags"] or "",
    }


def _empty_values() -> dict:
    return {
        "kind": "link",
        "title": "",
        "course_id": "",
        "url": "",
        "obsidian_url": "",
        "note": "",
        "tags": "",
    }


def _render_form(values: dict, errors: dict, material: dict | None = None):
    return render_template(
        "materials/form.html",
        values=values,
        errors=errors,
        courses=models.list_courses(db.get_db()),
        material=material,
        mode="edit" if material else "new",
    )


def _course_from_param(conn) -> int | None:
    raw = request.args.get("course", "").strip()
    if not raw.isdigit():
        return None
    candidate = int(raw)
    if candidate > 0 and models.get_course(conn, candidate) is not None:
        return candidate
    return None


def _page_param(total_pages: int) -> int:
    raw = request.args.get("page", "1").strip()
    try:
        page = int(raw)
    except ValueError:
        page = 1
    return max(1, min(page, total_pages))


@bp.get("")
def index():
    conn = db.get_db()
    page_size = int(current_app.config["PAGE_SIZE"])

    keyword = request.args.get("q", "").strip()
    kind = request.args.get("type", "").strip()
    if kind not in models.MATERIAL_KINDS:
        kind = ""
    course_id = _course_from_param(conn)

    total_count = models.count(conn, "material")
    matched = models.count_materials(
        conn, keyword or None, course_id, kind or None
    )
    total_pages = max(1, (matched + page_size - 1) // page_size)
    page = _page_param(total_pages)

    rows = models.list_materials(
        conn,
        keyword=keyword or None,
        course_id=course_id,
        kind=kind or None,
        limit=page_size,
        offset=(page - 1) * page_size,
    )
    materials = [material_view(row) for row in rows]

    return render_template(
        "materials/list.html",
        materials=materials,
        keyword=keyword,
        kind=kind,
        course_id=course_id,
        courses=models.list_courses(conn),
        total_count=total_count,
        matched=matched,
        page=page,
        total_pages=total_pages,
        page_size=page_size,
        filtered=bool(keyword) or course_id is not None or bool(kind),
    )


@bp.get("/new")
def new():
    return _render_form(_empty_values(), {})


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


@bp.get("/import")
def import_form():
    return _render_import(_empty_import_values(), {}, [], [])


def _empty_import_values() -> dict:
    return {"course_id": "", "tags": ""}


def _render_import(values: dict, errors: dict, file_errors: list[str], names: list[str]):
    return render_template(
        "materials/import.html",
        values=values,
        errors=errors,
        file_errors=file_errors,
        file_names=names,
        courses=models.list_courses(db.get_db()),
        max_file_mib=int(current_app.config["MAX_FILE_BYTES"]) // (1024 * 1024),
        max_files=int(current_app.config["MAX_FILES_PER_UPLOAD"]),
        max_request_mib=int(current_app.config["MAX_REQUEST_BYTES"]) // (1024 * 1024),
        content_limit=int(current_app.config["CONTENT_INDEX_CHARS"]),
    )


def _title_from_filename(original_name: str) -> str:
    stem = Path(original_name).stem.strip() or original_name
    return stem[:100]


@bp.post("/import")
def import_upload():
    conn = db.get_db()
    max_files = int(current_app.config["MAX_FILES_PER_UPLOAD"])
    max_bytes = int(current_app.config["MAX_FILE_BYTES"])

    files = [item for item in request.files.getlist("files") if item and item.filename]
    names = [storage.sanitize_original_name(item.filename) for item in files]
    values, cleaned, errors = validation.validate_upload_meta(request.form, conn)

    if not files:
        errors["files"] = "请选择至少一个文件"
    elif len(files) > max_files:
        errors["files"] = f"一次最多导入 {max_files} 个文件"

    metas: list[dict] = []
    file_errors: list[str] = []
    if not errors:
        for item, name in zip(files, names):
            try:
                metas.append(storage.validate_upload(item, max_bytes))
            except storage.UploadError as exc:
                file_errors.append(f"{name}：{exc}")

    if errors or file_errors:
        return _render_import(values, errors, file_errors, names), 200

    upload_dir = current_app.config["UPLOAD_DIR"]
    now = clock.now()
    created_at = clock.to_iso(now)
    content_limit = int(current_app.config["CONTENT_INDEX_CHARS"])

    saved: list[str] = []
    rows: list[dict] = []
    try:
        for item, meta in zip(files, metas):
            relative = storage.save_file(item.stream, upload_dir, meta["file_ext"], now)
            saved.append(relative)
            content_text = None
            if meta["file_ext"] in ("txt", "md"):
                stored = storage.resolve_stored_path(upload_dir, relative)
                if stored is not None:
                    content_text, _ = storage.read_text(stored, content_limit)
            rows.append(
                {
                    "kind": "file",
                    "title": _title_from_filename(meta["original_name"]),
                    "course_id": cleaned["course_id"],
                    "url": None,
                    "obsidian_url": None,
                    "file_name": relative,
                    "original_name": meta["original_name"],
                    "file_ext": meta["file_ext"],
                    "file_size": meta["file_size"],
                    "content_text": content_text,
                    "note": None,
                    "tags": cleaned["tags"],
                }
            )
    except OSError as exc:
        for relative in saved:
            storage.delete_stored_file(upload_dir, relative)
        current_app.logger.warning("保存上传文件失败：%s", exc)
        return (
            _render_import(
                values, {}, ["文件保存失败，请重试或检查上传目录权限"], names
            ),
            200,
        )

    try:
        with db.transaction(conn):
            for row in rows:
                models.create_material(conn, row, created_at)
    except Exception:
        for relative in saved:
            storage.delete_stored_file(upload_dir, relative)
        current_app.logger.exception("批量导入写入数据库失败，已清理本次文件")
        return (
            _render_import(values, {}, ["导入失败：数据库写入异常，本次文件已回滚清理"], names),
            200,
        )

    flash(f"已导入 {len(rows)} 个文件到学习资料库", "success")
    return redirect(url_for("materials.index"))


@bp.get("/<int:material_id>")
def detail(material_id: int):
    row = models.get_material(db.get_db(), material_id)
    if row is None:
        abort(404)
    return render_template(
        "materials/detail.html",
        material=material_view(row),
        previewable=row["kind"] == "file"
        and (row["file_ext"] or "") in ("pdf", "txt", "md"),
        content_limit=int(current_app.config["CONTENT_INDEX_CHARS"]),
    )


@bp.get("/<int:material_id>/edit")
def edit(material_id: int):
    row = models.get_material(db.get_db(), material_id)
    if row is None:
        abort(404)
    return _render_form(_form_values(row), {}, material=row)


@bp.post("/<int:material_id>/edit")
def update(material_id: int):
    conn = db.get_db()
    row = models.get_material(conn, material_id)
    if row is None:
        abort(404)

    values, cleaned, errors = validation.validate_material(
        request.form, conn, material=row
    )
    if errors:
        return _render_form(values, errors, material=row), 200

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

    if row["kind"] == "file" and row["file_name"]:
        ok, reason = storage.delete_stored_file(
            current_app.config["UPLOAD_DIR"], row["file_name"]
        )
        if ok:
            flash(f"已删除资料《{row['title']}》及其文件副本", "success")
        else:
            current_app.logger.warning(
                "删除资料 id=%s 的文件副本失败：%s", material_id, reason
            )
            flash(
                f"已删除资料《{row['title']}》的记录，但文件副本清理失败，请查看日志",
                "warning",
            )
    else:
        flash(f"已删除资料《{row['title']}》", "success")
    return redirect(url_for("materials.index"))


def _file_row_or_404(material_id: int):
    conn = db.get_db()
    row = models.get_material(conn, material_id)
    if row is None or row["kind"] != "file":
        abort(404)
    path = storage.resolve_stored_path(
        current_app.config["UPLOAD_DIR"], row["file_name"]
    )
    if path is None:
        abort(404)
    return row, path


@bp.get("/<int:material_id>/download")
def download(material_id: int):
    row, path = _file_row_or_404(material_id)
    download_name = row["original_name"] or f"{row['title']}.{row['file_ext']}"
    return send_file(
        path,
        as_attachment=True,
        download_name=download_name,
        mimetype=storage.mimetype_for(row["file_ext"]),
    )


@bp.get("/<int:material_id>/preview")
def preview(material_id: int):
    row, path = _file_row_or_404(material_id)
    ext = f".{(row['file_ext'] or '').lower()}"
    if ext == ".pdf":
        return send_file(
            path,
            as_attachment=False,
            download_name=row["original_name"] or f"{row['title']}.pdf",
            mimetype="application/pdf",
        )
    if ext in (".txt", ".md"):
        limit = int(current_app.config["PREVIEW_CHARS"])
        text, truncated = storage.read_text(path, limit)
        return render_template(
            "materials/preview.html",
            material=material_view(row),
            text=text,
            truncated=truncated,
            preview_limit=limit,
        )
    abort(404)
