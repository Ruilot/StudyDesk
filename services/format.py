"""时长与时间差文案。

requirements 4.7：所有时间差与学习时长向下取整到分钟，展示格式统一由本模块输出。
"""

from __future__ import annotations


def format_minutes(minutes: int) -> str:
    """把整数分钟格式化为中文时长。

    0 → 0 分钟；1～59 → X 分钟；整小时 → X 小时；
    超过 24 小时 → X 天 Y 小时 Z 分钟（为 0 的项省略）。
    """
    minutes = max(int(minutes), 0)
    if minutes == 0:
        return "0 分钟"
    if minutes < 60:
        return f"{minutes} 分钟"

    days, remainder = divmod(minutes, 1440)
    hours, mins = divmod(remainder, 60)

    if days:
        parts = [f"{days} 天"]
        if hours:
            parts.append(f"{hours} 小时")
        if mins:
            parts.append(f"{mins} 分钟")
        return " ".join(parts)
    if hours and mins:
        return f"{hours} 小时 {mins} 分钟"
    if hours:
        return f"{hours} 小时"
    return f"{mins} 分钟"
