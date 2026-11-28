"""作业状态判定与统计：列表、筛选与首页共用同一套逻辑。"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Iterable

from services.format import format_minutes

DONE = "done"
OVERDUE = "overdue"
DUE_SOON = "due_soon"
NORMAL = "normal"

STATUS_LABELS = {
    DONE: "已完成",
    OVERDUE: "已逾期",
    DUE_SOON: "即将截止",
    NORMAL: "正常",
}

STATUS_FILTERS = ("all", "incomplete", NORMAL, DUE_SOON, OVERDUE, DONE)


def classify(is_done: bool, due_at: datetime, now: datetime) -> str:
    """按 requirements 4.2 的顺序判定状态，命中即停止。"""
    if is_done:
        return DONE
    remaining = due_at - now
    if remaining <= timedelta(0):
        return OVERDUE
    if remaining <= timedelta(hours=24):
        return DUE_SOON
    return NORMAL


def delta_minutes(delta: timedelta) -> int:
    """向下取整到分钟，负数按 0 处理。"""
    return max(int(delta.total_seconds() // 60), 0)


def _delta_text(status: str, due_at: datetime, now: datetime) -> str:
    if status == DONE:
        return ""
    if status == OVERDUE:
        return f"逾期 {format_minutes(delta_minutes(now - due_at))}"
    remaining = due_at - now
    if remaining.total_seconds() < 60:
        return "剩余 不足 1 分钟"
    return f"剩余 {format_minutes(delta_minutes(remaining))}"


def annotate(rows: Iterable[dict], now: datetime) -> list[dict]:
    """为作业行补充状态、时长文案与展示用时间。"""
    result: list[dict] = []
    for raw in rows:
        row = dict(raw)
        due_at = datetime.fromisoformat(row["due_at"])
        status = classify(bool(row["is_done"]), due_at, now)
        row["due_at_dt"] = due_at
        row["status"] = status
        row["status_label"] = STATUS_LABELS[status]
        row["delta_text"] = _delta_text(status, due_at, now)
        row["due_display"] = due_at.strftime("%Y-%m-%d %H:%M")
        row["due_input"] = due_at.strftime("%Y-%m-%dT%H:%M")
        result.append(row)
    return result


def summarize(rows: Iterable[dict]) -> dict[str, int]:
    """统计各状态数量；rows 必须已经过 annotate()。"""
    summary = {"total": 0, "incomplete": 0, NORMAL: 0, DUE_SOON: 0, OVERDUE: 0, DONE: 0}
    for row in rows:
        summary["total"] += 1
        summary[row["status"]] += 1
        if row["status"] != DONE:
            summary["incomplete"] += 1
    return summary


def filter_by_status(rows: Iterable[dict], status: str) -> list[dict]:
    """按状态筛选；'incomplete' 包含正常、即将截止、已逾期。"""
    rows = list(rows)
    if status == "all":
        return rows
    if status == "incomplete":
        return [row for row in rows if row["status"] != DONE]
    return [row for row in rows if row["status"] == status]


def progress_percent(done: int, total: int) -> int:
    """学习进度：向下取整，总数为 0 时返回 0。"""
    done = int(done)
    total = int(total)
    if total <= 0:
        return 0
    return (done * 100) // total


def attach_progress(courses: Iterable[dict]) -> list[dict]:
    """为课程行补充进度百分比，模板只读取 progress。"""
    result: list[dict] = []
    for course in courses:
        row = dict(course)
        row["progress"] = progress_percent(row["chapter_done"], row["chapter_total"])
        result.append(row)
    return result
