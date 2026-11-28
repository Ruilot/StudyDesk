"""学习资料占位路由（完整功能在 CP5 实现）。"""

from __future__ import annotations

from flask import Blueprint, render_template

import db
import models

bp = Blueprint("materials", __name__, url_prefix="/materials")


@bp.get("")
def index():
    conn = db.get_db()
    return render_template(
        "materials/list.html",
        material_count=models.count(conn, "material"),
    )
