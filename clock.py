"""统一时间入口。

- 业务时区固定为 Asia/Shanghai，不依赖操作系统时区。
- 仅当 STUDYDESK_TEST_MODE=1 时才允许用 STUDYDESK_NOW 指定模拟时间。
- 测试模式下模拟时间非法时抛出 ClockConfigError，由启动入口停止进程。
- 非测试模式检测到 STUDYDESK_NOW 时只警告并忽略。
"""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from flask import Flask, current_app

from config import ConfigError

TZ = ZoneInfo("Asia/Shanghai")


class ClockConfigError(ConfigError):
    """模拟时间配置非法。"""


def configure(app: Flask) -> None:
    """应用启动时校验并固化模拟时间。"""
    raw = app.config.get("NOW_OVERRIDE")
    if not raw:
        app.config["NOW_OVERRIDE"] = None
        return

    if not app.config.get("TEST_MODE"):
        app.logger.warning(
            "检测到 STUDYDESK_NOW，但未开启 STUDYDESK_TEST_MODE，已忽略该变量并使用真实时间"
        )
        app.config["NOW_OVERRIDE"] = None
        return

    if isinstance(raw, datetime):
        dt = raw
    else:
        try:
            dt = datetime.fromisoformat(str(raw).strip())
        except ValueError as exc:
            raise ClockConfigError(
                "STUDYDESK_NOW 格式非法：应为 ISO 8601 且包含时区偏移，"
                "例如 2026-12-01T20:00:00+08:00"
            ) from exc

    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ClockConfigError(
            "STUDYDESK_NOW 必须包含时区偏移，例如 2026-12-01T20:00:00+08:00"
        )

    app.config["NOW_OVERRIDE"] = dt.astimezone(TZ)


def now() -> datetime:
    """当前时间：测试模式下为固定时间，否则为 Asia/Shanghai 真实时间。"""
    fixed = current_app.config.get("NOW_OVERRIDE")
    if isinstance(fixed, datetime):
        return fixed.astimezone(TZ)
    return datetime.now(TZ)


def today() -> date:
    """当前日期，用于"不得晚于今天"等校验。"""
    return now().date()


def to_iso(dt: datetime) -> str:
    """统一存储格式：带 +08:00 偏移、精确到秒的 ISO 8601。"""
    if dt.tzinfo is None or dt.utcoffset() is None:
        dt = dt.replace(tzinfo=TZ)
    return dt.astimezone(TZ).isoformat(timespec="seconds")


def parse_local_datetime(text: str) -> datetime:
    """把用户输入的日期时间按 Asia/Shanghai 解释（缺少偏移时补 +08:00）。"""
    dt = datetime.fromisoformat(str(text).strip())
    if dt.tzinfo is None or dt.utcoffset() is None:
        dt = dt.replace(tzinfo=TZ)
    return dt.astimezone(TZ)
