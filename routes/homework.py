"""作业管理占位路由（完整功能在 CP3 实现）。"""

from __future__ import annotations

from flask import Blueprint, render_template

import db
import models

bp = Blueprint("homework", __name__, url_prefix="/homework")


@bp.get("")
def index():
    conn = db.get_db()
    return render_template(
        "homework/list.html",
        homework_count=models.count(conn, "homework"),
    )
