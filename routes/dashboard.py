"""工作台首页。

CP2 只展示数据库真实计数与开发状态，不提供业务统计口径；
作业状态、进度百分比等规则在 CP3～CP6 接统一的 services 实现。
"""

from __future__ import annotations

from flask import Blueprint, render_template

import clock
import db
import models

bp = Blueprint("dashboard", __name__)


@bp.get("/")
def index():
    conn = db.get_db()
    counts = {name: models.count(conn, name) for name in models.TABLES}
    return render_template(
        "dashboard.html",
        counts=counts,
        now_text=clock.now().strftime("%Y-%m-%d %H:%M"),
    )
