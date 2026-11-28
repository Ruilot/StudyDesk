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
UPLOAD_ENV = "STUDYDESK_UPLOAD_DIR"

PROD_DB_FILENAME = "studydesk.db"
TEST_DB_FILENAME = "studydesk_test.db"
PROD_UPLOAD_DIRNAME = "uploads"
TEST_UPLOAD_DIRNAME = "uploads_test"

# ---------- 文件与列表限制（业务、数据库约束、前端提示、验收与测试统一引用） ----------
MAX_FILE_BYTES = 50 * 1024 * 1024        # 单文件 ≤ 50 MiB
MAX_FILES_PER_UPLOAD = 10                # 单次批量 ≤ 10 个文件
MAX_REQUEST_BYTES = 100 * 1024 * 1024    # 单次 HTTP 请求体 ≤ 100 MiB
CONTENT_INDEX_CHARS = 100_000            # TXT/Markdown 正文索引上限
PREVIEW_CHARS = 200_000                  # 纯文本预览单次展示上限
PAGE_SIZE = 20                           # 资料列表每页条数

LIMIT_SUMMARY = {
    "max_file_bytes": MAX_FILE_BYTES,
    "max_files_per_upload": MAX_FILES_PER_UPLOAD,
    "max_request_bytes": MAX_REQUEST_BYTES,
    "content_index_chars": CONTENT_INDEX_CHARS,
    "page_size": PAGE_SIZE,
}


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
        "UPLOAD_DIR": os.environ.get(UPLOAD_ENV, "").strip() or None,
        "MAX_FILE_BYTES": MAX_FILE_BYTES,
        "MAX_FILES_PER_UPLOAD": MAX_FILES_PER_UPLOAD,
        "MAX_REQUEST_BYTES": MAX_REQUEST_BYTES,
        "MAX_CONTENT_LENGTH": MAX_REQUEST_BYTES,
        "CONTENT_INDEX_CHARS": CONTENT_INDEX_CHARS,
        "PREVIEW_CHARS": PREVIEW_CHARS,
        "PAGE_SIZE": PAGE_SIZE,
    }


def resolve_upload_path(app: Flask) -> Path:
    """解析上传目录：配置优先，其次按运行模式取默认目录。"""
    raw = app.config.get("UPLOAD_DIR")
    if not raw:
        dirname = (
            TEST_UPLOAD_DIRNAME if app.config.get("TEST_MODE") else PROD_UPLOAD_DIRNAME
        )
        raw = str(Path(app.instance_path) / dirname)
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = Path(app.root_path) / path
    return path.resolve()


def production_upload_path(app: Flask) -> Path:
    """正式上传目录，用于测试模式隔离校验。"""
    return (Path(app.instance_path) / PROD_UPLOAD_DIRNAME).resolve()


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
    """解析数据库与上传目录并完成模式校验，结果写回 app.config。"""
    path = resolve_db_path(app)
    if app.config.get("TEST_MODE") and path == production_db_path(app):
        raise ConfigError(
            "测试模式禁止使用正式数据库 instance/studydesk.db，"
            "请将 STUDYDESK_DB 指向以 _test.db 结尾的独立测试库"
        )
    app.config["DATABASE"] = str(path)
    Path(path).parent.mkdir(parents=True, exist_ok=True)

    upload = resolve_upload_path(app)
    prod_upload = production_upload_path(app)
    if app.config.get("TEST_MODE") and (
        upload == prod_upload or upload.is_relative_to(prod_upload)
    ):
        raise ConfigError(
            "测试模式禁止使用正式上传目录 instance/uploads，"
            "请将 STUDYDESK_UPLOAD_DIR 指向独立测试目录"
        )
    upload.mkdir(parents=True, exist_ok=True)
    app.config["UPLOAD_DIR"] = str(upload)
