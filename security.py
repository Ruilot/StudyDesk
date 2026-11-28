"""CSRF 防护：会话内随机 Token + 所有 POST 请求校验。

不引入额外依赖；Token 存放在 Flask session，模板通过 csrf_token() 注入隐藏字段。
"""

from __future__ import annotations

import hmac
import secrets

from flask import Flask, abort, request, session

SESSION_KEY = "_csrf_token"
FORM_FIELD = "csrf_token"


def get_token() -> str:
    token = session.get(SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[SESSION_KEY] = token
    return token


def _verify() -> None:
    expected = session.get(SESSION_KEY, "")
    submitted = request.form.get(FORM_FIELD, "")
    if not expected or not submitted or not hmac.compare_digest(submitted, expected):
        abort(400, description="表单校验失败（CSRF Token 无效），请刷新页面后重试。")


def init_app(app: Flask) -> None:
    app.jinja_env.globals["csrf_token"] = get_token

    @app.before_request
    def _check_csrf():  # noqa: ANN202
        if request.method == "POST":
            _verify()
