"""路由蓝图注册。"""

from __future__ import annotations

from flask import Flask


def register_blueprints(app: Flask) -> None:
    from . import courses, dashboard, homework, materials

    app.register_blueprint(dashboard.bp)
    app.register_blueprint(homework.bp)
    app.register_blueprint(courses.bp)
    app.register_blueprint(materials.bp)
