"""pytest 公共夹具：所有测试使用临时目录中的独立测试数据库与固定时间。"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from db import get_db, transaction  # noqa: E402
from scripts.seed_test_data import BASE_NOW, seed_baseline  # noqa: E402

FIXED_NOW = BASE_NOW
CSRF_PATTERN = re.compile(r'name="csrf_token" value="([^"]+)"')


def get_csrf(client, path: str) -> str:
    """从页面隐藏字段读取 CSRF Token；测试中的写操作必须携带。"""
    html = client.get(path).get_data(as_text=True)
    match = CSRF_PATTERN.search(html)
    assert match, f"{path} 页面未找到 csrf_token"
    return match.group(1)


def post_form(client, path: str, data: dict, form_path: str | None = None):
    """带 CSRF Token 提交表单。"""
    token = get_csrf(client, form_path or path)
    return client.post(path, data={**data, "csrf_token": token})


def build_app(tmp_path: Path, *, seed: bool = True, **overrides):
    """创建测试用应用；默认写入验收基线数据。"""
    config = {
        "TESTING": True,
        "TEST_MODE": True,
        "DATABASE": str(tmp_path / "studydesk_test.db"),
        "UPLOAD_DIR": str(tmp_path / "uploads"),
        "NOW_OVERRIDE": FIXED_NOW,
    }
    config.update(overrides)
    app = create_app(config)
    if seed:
        with app.app_context():
            with transaction(get_db()) as conn:
                seed_baseline(conn)
    return app


@pytest.fixture
def app(tmp_path):
    return build_app(tmp_path)


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def empty_app(tmp_path):
    return build_app(tmp_path, seed=False)


@pytest.fixture
def empty_client(empty_app):
    return empty_app.test_client()
