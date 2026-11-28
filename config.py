"""配置读取与数据库路径解析。

所有配置只从环境变量读取，不解析 .env 文件：
- STUDYDESK_TEST_MODE=1 开启测试模式
- STUDYDESK_DB 指定数据库路径（测试模式下默认 instance/studydesk_test.db）
- STUDYDESK_NOW 仅在测试模式下允许指定模拟当前时间
- STUDYDESK_SECRET_KEY 未设置时用 secrets 生成一次性随机密钥
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from flask import Flask

TEST_MODE_ENV = "STUDYDESK_TEST_MODE"
DB_ENV = "STUDYDESK_DB"
NOW_ENV = "STUDYDESK_NOW"
SECRET_ENV = "STUDYDESK_SECRET_KEY"

PROD_DB_FILENAME = "studydesk.db"
TEST_DB_FILENAME = "studydesk_test.db"


class ConfigError(RuntimeError):
    """配置非法，应用应停止启动。"""


def base_config() -> dict:
    """从环境变量生成默认配置。"""
    test_mode = os.environ.get(TEST_MODE_ENV, "").strip() == "1"
    secret_key = os.environ.get(SECRET_ENV, "").strip()
    generated = False
    if not secret_key:
        # 本地单用户工具：不落盘、不写死占位值，每次启动生成一次性随机密钥
        secret_key = secrets.token_hex(32)
        generated = True
    return {
        "TEST_MODE": test_mode,
        "DATABASE": os.environ.get(DB_ENV, "").strip() or None,
        "NOW_OVERRIDE": os.environ.get(NOW_ENV, "").strip() or None,
        "SECRET_KEY": secret_key,
        "SECRET_KEY_GENERATED": generated,
    }


def resolve_db_path(app: Flask) -> Path:
    """把配置中的数据库路径解析为绝对路径；未配置时按运行模式取默认库。"""
    raw = app.config.get("DATABASE")
    if not raw:
        filename = TEST_DB_FILENAME if app.config.get("TEST_MODE") else PROD_DB_FILENAME
        raw = str(Path(app.instance_path) / filename)
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = Path(app.root_path) / path
    return path.resolve()


def production_db_path(app: Flask) -> Path:
    """正式数据库的真实路径，用于测试模式的隔离校验。"""
    return (Path(app.instance_path) / PROD_DB_FILENAME).resolve()


def finalize_config(app: Flask) -> None:
    """解析数据库路径并完成模式校验，结果写回 app.config。"""
    path = resolve_db_path(app)
    if app.config.get("TEST_MODE") and path == production_db_path(app):
        raise ConfigError(
            "测试模式禁止使用正式数据库 instance/studydesk.db，"
            "请将 STUDYDESK_DB 指向以 _test.db 结尾的独立测试库"
        )
    app.config["DATABASE"] = str(path)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
