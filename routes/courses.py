"""课程模块（CP3 仅最小创建 + 列表；章节与学习记录在 CP4 实现）。"""

from __future__ import annotations

import sqlite3

from flask import Blueprint, flash, redirect, render_template, request, url_for

import clock
import db
import models
import services.validation as validation

bp = Blueprint("courses", __name__, url_prefix="/courses")


@bp.get("")
def index():
    conn = db.get_db()
    return render_template(
        "courses/list.html",
        courses=models.list_courses(conn),
        values={"name": "", "teacher": "", "description": ""},
        errors={},
        course_count=models.count(conn, "course"),
        chapter_count=models.count(conn, "chapter"),
        record_count=models.count(conn, "study_record"),
    )


@bp.post("/new")
def create():
    conn = db.get_db()
    values, cleaned, errors = validation.validate_course(request.form, conn)
    if errors:
        return (
            render_template(
                "courses/list.html",
                courses=models.list_courses(conn),
                values=values,
                errors=errors,
                course_count=models.count(conn, "course"),
                chapter_count=models.count(conn, "chapter"),
                record_count=models.count(conn, "study_record"),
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
                "courses/list.html",
                courses=models.list_courses(conn),
                values=values,
                errors=errors,
                course_count=models.count(conn, "course"),
                chapter_count=models.count(conn, "chapter"),
                record_count=models.count(conn, "study_record"),
            ),
            200,
        )

    flash("课程已创建，可以开始添加作业", "success")
    return redirect(url_for("courses.index"))
