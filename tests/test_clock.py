"""统一时钟：固定时间、非法时间、非测试模式忽略。"""

from __future__ import annotations

import pytest
from datetime import datetime

import clock
from app import create_app
from clock import ClockConfigError
from conftest import FIXED_NOW, build_app


def test_fixed_now(app):
    with app.app_context():
        assert clock.now() == FIXED_NOW
        assert clock.today().isoformat() == "2026-12-01"


def test_invalid_now_stops_startup(tmp_path):
    with pytest.raises(ClockConfigError):
        create_app(
            {
                "TESTING": True,
                "TEST_MODE": True,
                "DATABASE": str(tmp_path / "studydesk_test.db"),
                "UPLOAD_DIR": str(tmp_path / "uploads"),
                "NOW_OVERRIDE": "2026-13-01 20:00",
                "SECRET_KEY": "test",
            }
        )


def test_now_without_timezone_is_rejected(tmp_path):
    with pytest.raises(ClockConfigError):
        create_app(
            {
                "TESTING": True,
                "TEST_MODE": True,
                "DATABASE": str(tmp_path / "studydesk_test.db"),
                "UPLOAD_DIR": str(tmp_path / "uploads"),
                "NOW_OVERRIDE": "2026-12-01T20:00:00",
                "SECRET_KEY": "test",
            }
        )


def test_non_test_mode_ignores_now(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "TEST_MODE": False,
            "DATABASE": str(tmp_path / "plain_test.db"),
            "UPLOAD_DIR": str(tmp_path / "uploads"),
            "NOW_OVERRIDE": "2026-12-01T20:00:00+08:00",
            "SECRET_KEY": "test",
        }
    )
    assert app.config["NOW_OVERRIDE"] is None
    with app.app_context():
        assert clock.now() != FIXED_NOW


def test_test_mode_without_now_uses_real_time(tmp_path):
    app = build_app(tmp_path, seed=False, NOW_OVERRIDE=None)
    with app.app_context():
        assert clock.now().tzinfo is not None
        assert abs((clock.now() - datetime.now(clock.TZ)).total_seconds()) < 5


def test_to_iso_keeps_offset():
    assert clock.to_iso(FIXED_NOW) == "2026-12-01T20:00:00+08:00"
