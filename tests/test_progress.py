"""学习进度纯函数：公式、取整与零章节边界。"""

from __future__ import annotations

import pytest

from services.rules import attach_progress, progress_percent


@pytest.mark.parametrize(
    ("done", "total", "expected"),
    [
        (0, 0, 0),   # 无章节：不除零
        (0, 8, 0),
        (1, 3, 33),  # 向下取整，不得四舍五入为 33 以外的值
        (2, 3, 66),  # 66.67 → 66
        (2, 4, 50),
        (4, 8, 50),  # AC-F03-02 与需求示例
        (7, 8, 87),
        (3, 3, 100),
        (8, 8, 100),
    ],
)
def test_progress_percent(done, total, expected):
    assert progress_percent(done, total) == expected


def test_progress_percent_never_exceeds_bounds():
    for done in range(0, 11):
        total = 10
        value = progress_percent(done, total)
        assert 0 <= value <= 100


def test_attach_progress_adds_percent_from_aggregates():
    courses = [
        {"id": 1, "chapter_done": 1, "chapter_total": 3},
        {"id": 2, "chapter_done": 0, "chapter_total": 0},
        {"id": 3, "chapter_done": 4, "chapter_total": 8},
    ]
    result = {row["id"]: row["progress"] for row in attach_progress(courses)}
    assert result == {1: 33, 2: 0, 3: 50}
    # 不修改调用方传入的原始行
    assert "progress" not in courses[0]
