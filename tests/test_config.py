"""配置、密钥与正式/测试数据库路径隔离。"""

from __future__ import annotations

from pathlib import Path

import pytest
from flask import Flask

import config
from conftest import ROOT, build_app
from app import create_app


def test_secret_key_from_env(monkeypatch, tmp_path):
    monkeypatch.setenv("STUDYDESK_SECRET_KEY", "env-secret-value")
    app = build_app(tmp_path, seed=False)
    assert app.config["SECRET_KEY"] == "env-secret-value"
    assert app.config["SECRET_KEY_GENERATED"] is False


def test_secret_key_generated_when_missing(monkeypatch, tmp_path):
    monkeypatch.delenv("STUDYDESK_SECRET_KEY", raising=False)
    app1 = build_app(tmp_path / "a", seed=False)
    app2 = build_app(tmp_path / "b", seed=False)
    assert app1.config["SECRET_KEY"] != app2.config["SECRET_KEY"]
    assert len(app1.config["SECRET_KEY"]) >= 32
    assert app1.config["SECRET_KEY_GENERATED"] is True


def test_default_paths_are_separated():
    app = Flask(__name__, instance_relative_config=True)
    app.config["DATABASE"] = None

    app.config["TEST_MODE"] = False
    prod = config.resolve_db_path(app)
    assert prod.name == "studydesk.db"

    app.config["TEST_MODE"] = True
    test = config.resolve_db_path(app)
    assert test.name == "studydesk_test.db"
    assert test != prod


def test_test_mode_rejects_production_db():
    prod_path = ROOT / "instance" / "studydesk.db"
    with pytest.raises(config.ConfigError):
        create_app(
            {
                "TESTING": True,
                "TEST_MODE": True,
                "DATABASE": str(prod_path),
                "SECRET_KEY": "test",
            }
        )


def test_test_mode_default_db_name(tmp_path):
    """测试模式默认库名；用临时 instance 目录解析，避免触碰项目 instance。"""
    app = Flask("config_probe", instance_path=str(tmp_path), instance_relative_config=True)
    app.config["DATABASE"] = None
    app.config["TEST_MODE"] = True
    resolved = config.resolve_db_path(app)
    assert resolved.name == "studydesk_test.db"
    assert resolved.is_relative_to(tmp_path.resolve())

    app.config["TEST_MODE"] = False
    assert config.resolve_db_path(app).name == "studydesk.db"


def test_test_mode_can_use_custom_test_db(tmp_path):
    db_path = tmp_path / "custom_test.db"
    app = build_app(tmp_path, seed=False, DATABASE=str(db_path))
    assert app.config["DATABASE"] == str(db_path.resolve())
    assert Path(app.config["DATABASE"]).exists()
