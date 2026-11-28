"""StudyDesk 应用入口。

用法：
    python app.py
默认监听 http://127.0.0.1:5000
"""

from __future__ import annotations

import os
import sys

from flask import Flask, render_template

import clock
import config
import db
import security
from routes import register_blueprints


def create_app(overrides: dict | None = None) -> Flask:
    """应用工厂：便于测试时注入独立数据库与固定时间。"""
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)

    app.config.from_mapping(config.base_config())
    if overrides:
        app.config.update(overrides)

    # 先校验数据库路径与模拟时间，非法配置直接抛错，不产生任何数据库文件
    config.finalize_config(app)
    clock.configure(app)

    app.json.ensure_ascii = False

    db.init_app(app)
    db.ensure_schema(app)
    security.init_app(app)

    register_blueprints(app)
    _register_error_handlers(app)

    if app.config.get("SECRET_KEY_GENERATED"):
        app.logger.warning(
            "未设置 STUDYDESK_SECRET_KEY，已生成一次性随机密钥；"
            "重启后 flash 会话失效，如需固定请通过环境变量指定"
        )
    return app


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(404)
    def page_not_found(error):  # noqa: ANN001
        return render_template("errors/404.html"), 404

    @app.errorhandler(413)
    def request_too_large(error):  # noqa: ANN001
        limit_mib = int(app.config.get("MAX_REQUEST_BYTES", 0)) // (1024 * 1024)
        return render_template("errors/413.html", limit_mib=limit_mib), 413

    @app.errorhandler(500)
    def internal_error(error):  # noqa: ANN001
        return render_template("errors/500.html"), 500

    @app.after_request
    def security_headers(response):  # noqa: ANN001
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        return response


def main() -> int:
    try:
        app = create_app()
    except config.ConfigError as exc:
        print(f"启动失败：{exc}", file=sys.stderr)
        return 1

    mode = "测试模式" if app.config["TEST_MODE"] else "正式模式"
    with app.app_context():
        current = clock.now().strftime("%Y-%m-%d %H:%M:%S")
    print("StudyDesk 已启动：http://127.0.0.1:5000")
    print(f"运行模式：{mode}")
    print(f"数据库：{app.config['DATABASE']}")
    print(f"当前时间（Asia/Shanghai）：{current}")

    app.run(host="127.0.0.1", port=5000, debug=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
