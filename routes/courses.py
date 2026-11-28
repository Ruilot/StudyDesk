"""课程与学习进度占位路由（完整功能在 CP3/CP4 实现）。"""

from __future__ import annotations

from flask import Blueprint, render_template

import db
import models

bp = Blueprint("courses", __name__, url_prefix="/courses")


@bp.get("")
def index():
    conn = db.get_db()
    return render_template(
        "courses/list.html",
        course_count=models.count(conn, "course"),
        chapter_count=models.count(conn, "chapter"),
        record_count=models.count(conn, "study_record"),
    )
