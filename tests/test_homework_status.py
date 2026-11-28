"""作业状态、时长文案与统计规则的单元测试。"""

from __future__ import annotations

from datetime import timedelta

import pytest

import services.format as fmt
import services.rules as rules
from conftest import FIXED_NOW


def _row(due_at, is_done=0):
    return {"due_at": due_at.isoformat(timespec="seconds"), "is_done": is_done}


@pytest.mark.parametrize(
    ("offset", "expected"),
    [
        (timedelta(minutes=-1), rules.OVERDUE),
        (timedelta(0), rules.OVERDUE),
        (timedelta(minutes=1), rules.DUE_SOON),
        (timedelta(hours=23, minutes=59), rules.DUE_SOON),
        (timedelta(hours=24), rules.DUE_SOON),
        (timedelta(hours=24, minutes=1), rules.NORMAL),
    ],
)
def test_classify_boundaries(offset, expected):
    assert rules.classify(False, FIXED_NOW + offset, FIXED_NOW) == expected


def test_completed_takes_priority_over_overdue():
    assert rules.classify(True, FIXED_NOW - timedelta(days=3), FIXED_NOW) == rules.DONE
    assert rules.classify(True, FIXED_NOW, FIXED_NOW) == rules.DONE


@pytest.mark.parametrize(
    ("minutes", "text"),
    [
        (0, "0 分钟"),
        (1, "1 分钟"),
        (59, "59 分钟"),
        (60, "1 小时"),
        (90, "1 小时 30 分钟"),
        (120, "2 小时"),
        (1410, "23 小时 30 分钟"),
        (1440, "1 天"),
        (1500, "1 天 1 小时"),
        (1530, "1 天 1 小时 30 分钟"),
    ],
)
def test_format_minutes(minutes, text):
    assert fmt.format_minutes(minutes) == text


@pytest.mark.parametrize(
    ("due_at", "is_done", "text"),
    [
        (FIXED_NOW + timedelta(minutes=90), 0, "剩余 1 小时 30 分钟"),
        (FIXED_NOW + timedelta(minutes=1500), 0, "剩余 1 天 1 小时"),
        (FIXED_NOW + timedelta(seconds=30), 0, "剩余 不足 1 分钟"),
        (FIXED_NOW - timedelta(minutes=1410), 0, "逾期 23 小时 30 分钟"),
        (FIXED_NOW, 0, "逾期 0 分钟"),
        (FIXED_NOW - timedelta(days=1), 1, ""),
    ],
)
def test_delta_text(due_at, is_done, text):
    row = rules.annotate([_row(due_at, is_done)], FIXED_NOW)[0]
    assert row["delta_text"] == text


def test_annotate_and_summarize():
    rows = [
        _row(FIXED_NOW + timedelta(hours=1)),
        _row(FIXED_NOW + timedelta(days=5)),
        _row(FIXED_NOW - timedelta(hours=1)),
        _row(FIXED_NOW - timedelta(days=2), is_done=1),
    ]
    annotated = rules.annotate(rows, FIXED_NOW)
    summary = rules.summarize(annotated)
    assert summary == {
        "total": 4,
        "incomplete": 3,
        rules.DUE_SOON: 1,
        rules.NORMAL: 1,
        rules.OVERDUE: 1,
        rules.DONE: 1,
    }
    assert [row["status"] for row in rules.filter_by_status(annotated, "incomplete")] == [
        rules.DUE_SOON,
        rules.NORMAL,
        rules.OVERDUE,
    ]
