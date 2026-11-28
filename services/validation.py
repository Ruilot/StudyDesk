"""表单校验：返回原始输入、清洗结果与逐字段中文错误。"""

from __future__ import annotations

import sqlite3

import clock
import models

PRIORITIES = ("高", "中", "低")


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


def validate_course(form, conn: sqlite3.Connection):
    """校验最小课程创建表单。返回值同上。"""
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
    elif models.get_course_by_name(conn, values["name"]) is not None:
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
