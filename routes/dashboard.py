"""工作台首页：基础计数 + 作业截止概览。

作业状态与列表页共用 services.rules.annotate()，不在此处另写判定逻辑。
"""

from __future__ import annotations

from flask import Blueprint, render_template

import clock
import db
import models
import services.format as fmt
import services.rules as rules

bp = Blueprint("dashboard", __name__)


@bp.get("/")
def index():
    conn = db.get_db()
    counts = {name: models.count(conn, name) for name in models.TABLES}

    annotated = rules.annotate(models.list_homeworks(conn), clock.now())
    summary = rules.summarize(annotated)
    due_soon = [row for row in annotated if row["status"] == rules.DUE_SOON]
    overdue = [row for row in annotated if row["status"] == rules.OVERDUE]
    due_soon.sort(key=lambda row: row["due_at_dt"])
    overdue.sort(key=lambda row: row["due_at_dt"])

    courses = rules.attach_progress(models.list_courses_with_progress(conn))
    for course in courses:
        course["total_text"] = fmt.format_minutes(course["total_minutes"])

    return render_template(
        "dashboard.html",
        counts=counts,
        summary=summary,
        due_soon=due_soon,
        overdue=overdue,
        courses=courses,
        now_text=clock.now().strftime("%Y-%m-%d %H:%M"),
    )
