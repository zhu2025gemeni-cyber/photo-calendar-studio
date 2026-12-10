#!/usr/bin/env python3
"""
Date engine for the calendar renderers.

This is the single source of truth for "what are the real dates of a month".
Every template (strip / grid / cover) reuses :func:`build_days` so the dates,
weekday alignment, weekend/holiday coloring, solar terms and lunar days are
computed once and never hand-typed or AI-generated.

Lunar / festival / solar-term sub-labels need the optional ``cnlunar`` package.
Without it the dates still render correctly, just without the tiny sub-labels.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from typing import Optional

try:  # optional, only for the tiny lunar / festival sub-labels
    import cnlunar  # type: ignore
    from datetime import datetime as _dt

    HAS_LUNAR = True
except Exception:  # pragma: no cover - lib is optional
    HAS_LUNAR = False


# --- date-cell palette (semantic, tied to date meaning) --------------------
RED = (224, 96, 86)    # weekends + legal holidays
GRAY = (150, 154, 148)  # weekday header / lunar sub-label
TERM = (120, 170, 120)  # solar terms (节气)

WEEKDAY_CN = ["一", "二", "三", "四", "五", "六", "日"]  # Mon..Sun
WEEKDAY_HEADER = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
MONTH_CN = ["", "一", "二", "三", "四", "五", "六",
            "七", "八", "九", "十", "十一", "十二"]
# 大写月名 as used by the reference set: 壹 贰 叁 ... 拾 拾壹 拾贰
MONTH_CN_UPPER = ["", "壹", "贰", "叁", "肆", "伍", "陆",
                  "柒", "捌", "玖", "拾", "拾壹", "拾贰"]
MONTH_EN = ["", "JAN", "FEB", "MAR", "APR", "MAY", "JUN",
            "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]

# Drop noisy "世界xx日" markers; keep only widely-recognized soft festivals so
# the strip stays clean like the reference. Legal holidays are always kept.
KEEP_SOFT = {"母亲节", "父亲节", "情人节", "七夕", "七夕节",
             "平安夜", "圣诞节", "万圣节", "感恩节", "愚人节"}


@dataclass(frozen=True)
class DayCell:
    day: int
    weekday: int          # 0=Mon .. 6=Sun
    header: str           # weekday char shown above the number (一..日)
    is_red: bool          # weekend or legal holiday
    sub: str              # tiny label under the number ("初一", "立夏", "劳动节")
    sub_color: tuple      # color for the sub label


def _short(name: str) -> str:
    """Trim festival names to a clean <=3 char label (国际劳动节 -> 劳动节)."""
    for prefix in ("国际", "中国", "世界", "全国"):
        if name.startswith(prefix) and len(name) > len(prefix):
            name = name[len(prefix):]
    name = name.rstrip("节")  # 劳动节 -> 劳动, then keep at most 3 chars
    return (name[:3] + "节") if name else name


def _lunar_label(year: int, month: int, day: int) -> tuple[str, tuple, bool]:
    """Return (sub_label, color, is_holiday) for a date.

    Priority: legal holiday > solar term > curated soft festival > lunar.
    is_holiday is True only for a legal holiday (drives red coloring).
    """
    if not HAS_LUNAR:
        return "", GRAY, False
    d = cnlunar.Lunar(_dt(year, month, day), godType="8char")
    legal = (d.get_legalHolidays() or "").strip().split(" ")[0]
    if legal:
        return _short(legal), RED, True
    term = (d.todaySolarTerms or "").strip()
    if term and term != "无":
        return term, TERM, False
    for src in (d.get_otherHolidays(), d.get_otherLunarHolidays()):
        for name in (src or "").split(" "):
            name = name.strip()
            if name in KEEP_SOFT:
                return _short(name), RED, False
    # 初一 -> show lunar month name instead of the day, like real calendars.
    if d.lunarDayCn == "初一":
        return d.lunarMonthCn.replace("大", "").replace("小", ""), GRAY, False
    return d.lunarDayCn, GRAY, False


def build_days(year: int, month: int) -> list[DayCell]:
    """Compute the real date cells for a month (the heart of correctness)."""
    n_days = calendar.monthrange(year, month)[1]
    cells: list[DayCell] = []
    for day in range(1, n_days + 1):
        wd = calendar.weekday(year, month, day)  # 0=Mon..6=Sun
        weekend = wd >= 5
        sub, sub_color, holiday = _lunar_label(year, month, day)
        cells.append(
            DayCell(
                day=day,
                weekday=wd,
                header=WEEKDAY_CN[wd],
                is_red=weekend or holiday,
                sub=sub,
                sub_color=sub_color,
            )
        )
    return cells


def day_map(year: int, month: int) -> dict[int, DayCell]:
    """build_days() keyed by day number, for O(1) grid lookup."""
    return {c.day: c for c in build_days(year, month)}


def month_weeks(year: int, month: int) -> list[list[int]]:
    """Weeks as lists of 7 ints (0 = blank), Monday-first. Wraps stdlib."""
    return calendar.Calendar(firstweekday=0).monthdayscalendar(year, month)
