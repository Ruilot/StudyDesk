"""表单校验：返回原始输入、清洗结果与逐字段中文错误。"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from urllib.parse import parse_qsl, quote, urlencode, urlsplit

import clock
import models

PRIORITIES = ("高", "中", "低")
ALLOWED_URL_SCHEMES = ("http", "https")
URL_ERROR = "网址需以 http:// 或 https:// 开头并包含有效主机"
OBSIDIAN_ERROR = "Obsidian 链接只支持 obsidian://open，且参数仅限 vault 与 file"
FILE_KIND_ERROR = "本地文件请通过“批量导入”上传，不能在资料表单中直接创建"


def _has_control(value: str) -> bool:
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in value)


def is_safe_url(value: str) -> bool:
    """只接受 http/https 且主机非空、不含空白的网址。"""
    if not value or any(ch.isspace() for ch in value):
        return False
    try:
        parsed = urlsplit(value)
    except ValueError:
        return False
    if parsed.scheme.lower() not in ALLOWED_URL_SCHEMES:
        return False
    return bool(parsed.netloc) and bool(parsed.hostname)


def parse_obsidian_url(value: str) -> str:
    """严格校验 obsidian://open 链接，返回规范化后的 URL；不合法抛 ValueError。"""
    if not value or _has_control(value):
        raise ValueError(OBSIDIAN_ERROR)
    try:
        parts = urlsplit(value)
    except ValueError:
        raise ValueError(OBSIDIAN_ERROR) from None
    if parts.scheme.lower() != "obsidian" or parts.netloc.lower() != "open":
        raise ValueError(OBSIDIAN_ERROR)
    if parts.path not in ("", "/") or parts.fragment:
        raise ValueError(OBSIDIAN_ERROR)
    try:
        pairs = parse_qsl(parts.query, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        raise ValueError(OBSIDIAN_ERROR) from None
    # 只允许 vault 与 file 各出现一次
    if len(pairs) != 2 or {name for name, _ in pairs} != {"vault", "file"}:
        raise ValueError(OBSIDIAN_ERROR)

    data = dict(pairs)
    vault = data["vault"].strip()
    file_value = data["file"].strip()
    if not vault or not file_value:
        raise ValueError(OBSIDIAN_ERROR)
    if _has_control(vault) or _has_control(file_value):
        raise ValueError(OBSIDIAN_ERROR)
    if "/" in vault or "\\" in vault or ".." in vault:
        raise ValueError(OBSIDIAN_ERROR)
    if (
        file_value.startswith(("/", "\\"))
        or "\\" in file_value
        or "//" in file_value
        or any(segment in ("", ".", "..") for segment in file_value.split("/"))
    ):
        raise ValueError(OBSIDIAN_ERROR)
    return "obsidian://open?" + urlencode(
        {"vault": vault, "file": file_value}, quote_via=quote, safe=""
    )


def validate_homework(form, conn: sqlite3.Connection):
    """校验作业表单。返回值：(原始输入, 清洗结果或 None, 错误字典)。"""
    values = {
        "title": (form.get("title") or "").strip(),
        "course_id": (form.get("course_id") or "").strip(),
        "due_at": (form.get("due_at") or "").strip(),
        "priority": (form.get("priority") or "中").strip(),
        "note": (form.get("note") or "").strip(),
    }
    errors: dict[str, str] = {}

    if not values["title"]:
        errors["title"] = "作业名称不能为空"
    elif len(values["title"]) > 100:
        errors["title"] = "作业名称不能超过 100 个字符"

    course_id: int | None = None
    if not values["course_id"]:
        errors["course_id"] = "请选择所属课程"
    else:
        try:
            course_id = int(values["course_id"])
        except ValueError:
            errors["course_id"] = "请选择有效的课程"
        else:
            if models.get_course(conn, course_id) is None:
                errors["course_id"] = "请选择有效的课程"

    due_at = None
    if not values["due_at"]:
        errors["due_at"] = "截止时间不能为空"
    elif "T" not in values["due_at"]:
        errors["due_at"] = "截止时间格式不正确，请使用 YYYY-MM-DD HH:MM"
    else:
        try:
            due_at = clock.parse_local_datetime(values["due_at"])
        except ValueError:
            errors["due_at"] = "截止时间格式不正确，请使用 YYYY-MM-DD HH:MM"

    if values["priority"] not in PRIORITIES:
        errors["priority"] = "优先级取值不正确"

    if len(values["note"]) > 500:
        errors["note"] = "备注不能超过 500 个字符"

    cleaned = None
    if not errors:
        cleaned = {
            "title": values["title"],
            "course_id": course_id,
            "due_at": due_at,
            "priority": values["priority"],
            "note": values["note"] or None,
        }
    return values, cleaned, errors


def validate_course(form, conn: sqlite3.Connection, course_id: int | None = None):
    """校验课程表单；编辑时排除自身名称。返回值同上。"""
    values = {
        "name": (form.get("name") or "").strip(),
        "teacher": (form.get("teacher") or "").strip(),
        "description": (form.get("description") or "").strip(),
    }
    errors: dict[str, str] = {}

    if not values["name"]:
        errors["name"] = "课程名称不能为空"
    elif len(values["name"]) > 50:
        errors["name"] = "课程名称不能超过 50 个字符"
    else:
        existing = models.get_course_by_name(conn, values["name"])
        if existing is not None and existing["id"] != course_id:
            errors["name"] = "课程名称已存在"

    if len(values["teacher"]) > 50:
        errors["teacher"] = "授课教师不能超过 50 个字符"
    if len(values["description"]) > 200:
        errors["description"] = "课程描述不能超过 200 个字符"

    cleaned = None
    if not errors:
        cleaned = {
            "name": values["name"],
            "teacher": values["teacher"] or None,
            "description": values["description"] or None,
        }
    return values, cleaned, errors


def validate_chapter(form):
    """校验章节表单：名称 1～100，序号 1～999。"""
    values = {
        "title": (form.get("title") or "").strip(),
        "sort_order": (form.get("sort_order") or "").strip(),
    }
    errors: dict[str, str] = {}

    if not values["title"]:
        errors["title"] = "章节名称不能为空"
    elif len(values["title"]) > 100:
        errors["title"] = "章节名称不能超过 100 个字符"

    sort_order = None
    if not values["sort_order"]:
        errors["sort_order"] = "排序序号不能为空"
    else:
        try:
            sort_order = int(values["sort_order"])
        except ValueError:
            errors["sort_order"] = "排序序号需为 1～999 的整数"
        else:
            if not 1 <= sort_order <= 999:
                errors["sort_order"] = "排序序号需为 1～999 的整数"

    cleaned = None
    if not errors:
        cleaned = {"title": values["title"], "sort_order": sort_order}
    return values, cleaned, errors


def validate_record(form, conn: sqlite3.Connection):
    """校验学习记录表单。返回值同上。"""
    values = {
        "course_id": (form.get("course_id") or "").strip(),
        "study_date": (form.get("study_date") or "").strip(),
        "duration_min": (form.get("duration_min") or "").strip(),
        "note": (form.get("note") or "").strip(),
    }
    errors: dict[str, str] = {}

    course_id: int | None = None
    if not values["course_id"]:
        errors["course_id"] = "请选择所属课程"
    else:
        try:
            course_id = int(values["course_id"])
        except ValueError:
            errors["course_id"] = "课程不存在，请选择有效的课程"
        else:
            if models.get_course(conn, course_id) is None:
                errors["course_id"] = "课程不存在，请选择有效的课程"

    study_date = None
    if not values["study_date"]:
        errors["study_date"] = "学习日期不能为空"
    else:
        try:
            study_date = datetime.strptime(values["study_date"], "%Y-%m-%d").date()
        except ValueError:
            errors["study_date"] = "学习日期格式不正确，请使用 YYYY-MM-DD"
        else:
            if study_date > clock.today():
                errors["study_date"] = "学习日期不能晚于今天"

    duration_min = None
    if not values["duration_min"]:
        errors["duration_min"] = "学习时长不能为空"
    else:
        try:
            duration_min = int(values["duration_min"])
        except ValueError:
            errors["duration_min"] = "学习时长需为 1～1440 的整数分钟"
        else:
            if not 1 <= duration_min <= 1440:
                errors["duration_min"] = "学习时长需为 1～1440 的整数分钟"

    if len(values["note"]) > 1000:
        errors["note"] = "学习心得不能超过 1000 个字符"

    cleaned = None
    if not errors:
        cleaned = {
            "course_id": course_id,
            "study_date": study_date.isoformat(),
            "duration_min": duration_min,
            "note": values["note"] or None,
        }
    return values, cleaned, errors


def validate_material(form, conn: sqlite3.Connection, material: dict | None = None):
    """校验学习资料表单：按资料类型分别校验网址或 Obsidian 链接。

    编辑时传入 material，类型沿用数据库中已保存的值，不允许通过表单切换，
    避免文件类资料因切换类型而丢失附件引用。
    """
    values = {
        "kind": (form.get("kind") or "").strip(),
        "title": (form.get("title") or "").strip(),
        "course_id": (form.get("course_id") or "").strip(),
        "url": (form.get("url") or "").strip(),
        "obsidian_url": (form.get("obsidian_url") or "").strip(),
        "note": (form.get("note") or "").strip(),
        "tags": (form.get("tags") or "").strip(),
    }
    errors: dict[str, str] = {}

    if material is not None:
        kind = material["kind"]
    else:
        kind = values["kind"] or "link"
        if kind not in models.MATERIAL_KINDS:
            errors["kind"] = "请选择有效的资料类型"
            kind = "link"
        elif kind == "file":
            errors["kind"] = FILE_KIND_ERROR
    values["kind"] = kind

    if not values["title"]:
        errors["title"] = "资料名称不能为空"
    elif len(values["title"]) > 100:
        errors["title"] = "资料名称不能超过 100 个字符"

    course_id: int | None = None
    if values["course_id"]:
        try:
            course_id = int(values["course_id"])
        except ValueError:
            errors["course_id"] = "请选择有效的课程"
        else:
            if models.get_course(conn, course_id) is None:
                errors["course_id"] = "请选择有效的课程"

    url: str | None = None
    obsidian_url: str | None = None
    if kind == "link":
        if values["url"]:
            if len(values["url"]) > 500:
                errors["url"] = "网址不能超过 500 个字符"
            elif not is_safe_url(values["url"]):
                errors["url"] = URL_ERROR
            else:
                url = values["url"]
    elif kind == "obsidian":
        if not values["obsidian_url"]:
            errors["obsidian_url"] = "请填写 Obsidian 笔记链接"
        elif len(values["obsidian_url"]) > 500:
            errors["obsidian_url"] = "Obsidian 链接不能超过 500 个字符"
        else:
            try:
                obsidian_url = parse_obsidian_url(values["obsidian_url"])
            except ValueError:
                errors["obsidian_url"] = OBSIDIAN_ERROR

    if len(values["note"]) > 5000:
        errors["note"] = "笔记内容不能超过 5000 字"
    if len(values["tags"]) > 100:
        errors["tags"] = "标签不能超过 100 字"

    cleaned = None
    if not errors:
        cleaned = {
            "kind": kind,
            "title": values["title"],
            "course_id": course_id,
            "url": url,
            "obsidian_url": obsidian_url,
            "note": values["note"] or None,
            "tags": values["tags"] or None,
            "file_name": None,
            "original_name": None,
            "file_ext": None,
            "file_size": None,
            "content_text": None,
        }
    return values, cleaned, errors


def validate_upload_meta(form, conn: sqlite3.Connection):
    """校验批量导入的公共字段：所属课程与标签。"""
    values = {
        "course_id": (form.get("course_id") or "").strip(),
        "tags": (form.get("tags") or "").strip(),
    }
    errors: dict[str, str] = {}

    course_id: int | None = None
    if values["course_id"]:
        try:
            course_id = int(values["course_id"])
        except ValueError:
            errors["course_id"] = "请选择有效的课程"
        else:
            if models.get_course(conn, course_id) is None:
                errors["course_id"] = "请选择有效的课程"

    if len(values["tags"]) > 100:
        errors["tags"] = "标签不能超过 100 字"

    cleaned = None
    if not errors:
        cleaned = {"course_id": course_id, "tags": values["tags"] or None}
    return values, cleaned, errors
