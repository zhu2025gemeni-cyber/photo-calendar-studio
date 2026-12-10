#!/usr/bin/env python3
"""
Per-month and per-year theme config — the file you edit to restyle the set.

Everything visual that varies month to month lives here: border color, accent,
the 大写 month name, the doodle slot, the fruit-pun words (theme + watermark)
and the four-character blessing. Colors are '#rrggbb' strings (or (r,g,b)).

The pun words and blessings below are a *draft* derived from the reference set
(柿柿顺心 / 莓有烦恼 / 大橘大利 / 平步青云 ...). Tweak freely — nothing else
needs to change.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Optional

from cal_dates import MONTH_CN_UPPER, MONTH_EN


@dataclass(frozen=True)
class MonthTheme:
    month: int
    upper: str            # 大写月名, e.g. "伍月"
    en: str               # English abbrev, e.g. "MAY"
    frame_top: str        # border gradient, top
    frame_bottom: str     # border gradient, bottom
    accent: str           # big 2026/EN, blessing, watermark color
    doodle: str           # asset slot name -> assets/doodles/<doodle>.png
    theme: str            # photo-card word (pun, first half)
    watermark: str        # big faint word on photo card (pun, second half)
    blessing: str         # four-char blessing, top-right of grid
    brand: str = ""       # optional logo text in the strip month block (May: Jr)


# Draft palette + copy. Color families follow the reference set:
# pink (2/3/10/11), green (5/6/7), blue (8/9), teal (12), coral (4), red (1).
# theme + watermark together form each month's 双关语 (fruit-pun idiom), read
# straight off the reference 背面小图 cards. Don't paraphrase — these are the
# exact words the reference uses. (idiom in the trailing comment.)
_RAW = {
    1:  dict(top="#f6b0a8", bot="#ea8377", accent="#d65a4a", doodle="lantern",
             theme="岁岁", watermark="苹安", blessing="新年快乐"),   # 岁岁平安（苹）
    2:  dict(top="#f7c5cb", bot="#ef9aa6", accent="#e7808f", doodle="strawberry",
             theme="莓有", watermark="烦恼", blessing="前程似锦"),   # 莓有烦恼（没）
    3:  dict(top="#f9cdd6", bot="#f2a8bb", accent="#ec88a3", doodle="flower",
             theme="投桃", watermark="报李", blessing="桃花朵朵"),   # 投桃报李
    4:  dict(top="#f0a98f", bot="#e67a5a", accent="#d9694a", doodle="persimmon",
             theme="柿柿", watermark="顺心", blessing="万事如意"),   # 柿柿顺心（事事）
    5:  dict(top="#c8d98a", bot="#aac265", accent="#9fb84f", doodle="",
             theme="停止", watermark="蕉绿", blessing="一鸣惊人", brand="Jr"),  # 停止焦虑（蕉）
    6:  dict(top="#bcd98f", bot="#9cc265", accent="#8fb84f", doodle="pear",
             theme="无柚", watermark="无虑", blessing="顺顺利利"),   # 无忧无虑（柚）
    7:  dict(top="#a9cf86", bot="#84b35a", accent="#79a64f", doodle="avocado",
             theme="富得", watermark="牛油", blessing="平安喜乐"),   # 富得流油（牛油果）
    8:  dict(top="#bfe0e8", bot="#93c6d6", accent="#5fa6bc", doodle="cherry",
             theme="平步", watermark="青云", blessing="开门见喜"),   # 平步青云
    9:  dict(top="#c5dcef", bot="#9cc0e6", accent="#6f9ed6", doodle="grape",
             theme="橙风", watermark="破浪", blessing="步步高升"),   # 乘风破浪（橙）
    10: dict(top="#f6c1c4", bot="#ef9aa0", accent="#e8806f", doodle="orange",
             theme="大橘", watermark="大利", blessing="万物可爱"),   # 大橘大利（吉）
    11: dict(top="#f7bfca", bot="#ef98ab", accent="#ea8399", doodle="raspberry",
             theme="莓得", watermark="我心", blessing="心想事成"),   # 深得我心（莓）
    12: dict(top="#b8ddd2", bot="#8fc7b6", accent="#5fb29c", doodle="strawberry",
             theme="顺顺", watermark="荔荔", blessing="岁岁平安"),   # 顺顺利利（荔）
}

MONTH_THEME: dict[int, MonthTheme] = {
    m: MonthTheme(
        month=m, upper=f"{MONTH_CN_UPPER[m]}月", en=MONTH_EN[m],
        frame_top=r["top"], frame_bottom=r["bot"], accent=r["accent"],
        doodle=r["doodle"], theme=r["theme"], watermark=r["watermark"],
        blessing=r["blessing"], brand=r.get("brand", ""),
    )
    for m, r in _RAW.items()
}


def get_theme(month: int, **overrides) -> MonthTheme:
    """Return a month's theme, with optional per-call field overrides."""
    base = MONTH_THEME[month]
    return replace(base, **overrides) if overrides else base


# --- year-level config (cover / back cover) --------------------------------
YEAR_CONFIG = {
    2026: dict(
        zodiac="马",
        cover_title="2026",
        cover_subtitle="CALENDAR",
        cover_bg="#f6c9cf",            # pink cover background
        cover_frame="#e7808f",
        back_phrase="马年莓烦恼",        # 生肖 + 草莓双关 (没烦恼)
        back_bg="#f6c9cf",
        bubbles=["HAPPINESS", "NICE!"],
        accent="#e06056",
    ),
}


def year_config(year: int) -> dict:
    """Year config with a sane fallback for years not explicitly themed."""
    cfg = dict(YEAR_CONFIG.get(2026))  # template defaults
    cfg.update(YEAR_CONFIG.get(year, {}))
    cfg["cover_title"] = str(year)
    # zodiac auto for any year (子1900 cycle): 鼠牛虎兔龙蛇马羊猴鸡狗猪
    zodiacs = "鼠牛虎兔龙蛇马羊猴鸡狗猪"
    cfg["zodiac"] = zodiacs[(year - 4) % 12]
    if year not in YEAR_CONFIG:
        cfg["back_phrase"] = f"{cfg['zodiac']}年莓烦恼"
    return cfg
