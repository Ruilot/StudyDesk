"""表单校验：返回原始输入、清洗结果与逐字段中文错误。"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from urllib.parse import urlsplit

import clock
import models

PRIORITIES = ("高", "中", "低")
ALLOWED_URL_SCHEMES = ("http", "https")
URL_ERROR = "网址需以 http:// 或 https:// 开头并包含有效主机"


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


def validate_material(form, conn: sqlite3.Connection):
    """校验学习资料表单：名称 1～100，课程可选，网址限 http(s)，笔记纯文本。"""
    values = {
        "title": (form.get("title") or "").strip(),
        "course_id": (form.get("course_id") or "").strip(),
        "url": (form.get("url") or "").strip(),
        "note": (form.get("note") or "").strip(),
        "tags": (form.get("tags") or "").strip(),
    }
    errors: dict[str, str] = {}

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

    if values["url"]:
        if len(values["url"]) > 500:
            errors["url"] = "网址不能超过 500 个字符"
        elif not is_safe_url(values["url"]):
            errors["url"] = URL_ERROR

    if len(values["note"]) > 5000:
        errors["note"] = "笔记内容不能超过 5000 字"
    if len(values["tags"]) > 100:
        errors["tags"] = "标签不能超过 100 字"

    cleaned = None
    if not errors:
        cleaned = {
            "title": values["title"],
            "course_id": course_id,
            "url": values["url"] or None,
            "note": values["note"] or None,
            "tags": values["tags"] or None,
        }
    return values, cleaned, errors
