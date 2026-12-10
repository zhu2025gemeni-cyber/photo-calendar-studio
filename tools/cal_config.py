#!/usr/bin/env python3
"""
★ The knobs file — edit THIS to restyle. No other file needs touching. ★

Three sections you can safely change:
  1) FONTS  — which font file each kind of text uses (all cute, OFL, no 宋体/黑体)
  2) SIZE   — font sizes, per template per element (numbers are pt at scale=1.0)
  3) COLOR  — whether to auto-pick each month's color from its photo, and how

After editing, just re-render:
    python3 tools/render_calendar.py --order examples/order.json
or preview one month fast:
    python3 tools/render_calendar.py --preview 6        # June only, quick & opens

Pun words / blessings / month names live in cal_theme.py (they're copy, not style).
"""

from __future__ import annotations

from pathlib import Path

_F = Path(__file__).resolve().parent / "assets" / "fonts"

# Canvas = the print proportion, shared by EVERY page (front / back / cover /
# back-cover) so they're all the same size. 八寸照片 = 8×6 inch = 4:3.
# Values are at scale=1.0; the final pixels = CANVAS × --scale.
# 1491×1118 ≈ 4:3; at --scale 2 -> 2982×2236 (~372 DPI for an 8×6in print).
CANVAS = (1491, 1118)

# Cute, rounded, doodle-style fonts. All OFL = free for commercial use.
#   站酷快乐体 ZCOOL KuaiLe  -> all Chinese (and it has its own latin/digits)
#   Baloo 2 (Bold/SemiBold)  -> latin letters, numbers, "CALENDAR", "2026"
# Each value is a fallback chain: first file that exists wins; a macOS rounded
# CJK is kept only as a last-ditch so nothing ever renders as tofu.
_KUAILE = str(_F / "ZCOOLKuaiLe-Regular.ttf")
_BALOO_B = str(_F / "Baloo2-Bold.ttf")
_BALOO_S = str(_F / "Baloo2-SemiBold.ttf")
_SYS_CJK = "/System/Library/Fonts/Hiragino Sans GB.ttc"   # emergency fallback only

FONTS = {
    "cjk":        [_KUAILE, _SYS_CJK],   # weekday headers, lunar/term sub-labels, 月
    "cjk_bold":   [_KUAILE, _SYS_CJK],   # pun words, blessings (KuaiLe is single-weight)
    "latin":      [_BALOO_S, _BALOO_B],  # subtitles, lighter latin
    "latin_bold": [_BALOO_B],            # day numbers, EN month, big figures
    "round":      [_BALOO_B],            # cover "2026 / CALENDAR"
    "serif_bold": [_BALOO_B],            # the "i am me." wordmark (now cute, not serif)
    "hand":       [_KUAILE],             # back-cover brush phrase 马年莓烦恼
}

# Font sizes in points at scale=1.0 (the renderer multiplies by --scale).
# Bump a number to enlarge that one piece of text; nothing else moves.
SIZE = {
    "strip": dict(title=96, subtitle=26, month_num=44, month_cn=24,
                  hdr=15, day=26, sub=11, brand=46),
    "grid":  dict(year=40, en=96, month_num=58, month_cn=34, blessing=46,
                  pill=23, day=30, sub=13, card_iamme=34),
    "cover": dict(year=86, calendar=30, iamme=40, sub=13, bubble=20),
    "back":  dict(phrase=118, bubble=20, year=86, calendar=30),
}

# Back-card 双关语 (pun words) — VERTICAL. theme = smaller (top-left), watermark
# = larger (bottom-right, the big 大利-style word). color "accent" = the photo's
# 主色调 HUE with its own sat/val (stays vivid on a muted border).
# 立体: a soft drop shadow in a darker shade of the same color (shadow_dark) lifts
# the word off the photo (shadow_blur/dx/dy/alpha tune it). Optionally add a white
# OUTLINE for busy photos via outline>0 (a fraction of the font size) — OFF by
# default. theme_left/theme_top & wm_right/wm_bottom position the words; small or
# negative => the word crosses the photo boundary.
CARD_PUN = dict(theme=68, theme_alpha=255, wm=132, wm_alpha=255,
                color="accent", sat=0.88, val=0.92,
                outline=0, outline_color="white",   # 0 = no 描边 (white border off, per v9)
                shadow_dark=0.4,                      # shadow = same hue, 0.4× brightness
                shadow_blur=4, shadow_dx=8, shadow_dy=14, shadow_alpha=230,
                theme_left=2, theme_top=16,
                wm_right=30, wm_bottom=-14)

# Back-grid photo card: col_frac = left photo column width (bigger = wider
# photo + more compressed calendar). The card fills the full column height.
GRID_PHOTO = dict(col_frac=0.35)

# Weekday-pill color on the back grid. "accent" = follow the photo's main color
# (changes per month with the border); or set an "#rrggbb" to pin one color.
PILL_COLOR = "accent"

# Auto color: each page's border + accent come from that photo's 主色调 (most
# area-dominant color) — never a preset, never the subject. A gray dominant keeps
# its hue and just gets its saturation raised to sat_min. Overall saturation
# follows the photo (floored at sat_min, capped at sat_max); brightness fixed so
# borders stay cheerful. Front & back sample their own photo; same 色系 (hue
# within family_tol) => share one averaged color, else each keeps its own.
AUTO_COLOR = True
COLOR = dict(
    sat_min=0.25,      # gray 主色调 -> keep hue, raise saturation to at least this
    sat_max=0.72,      # cap so a vivid photo doesn't go neon
    accent_val=0.82,   # accent brightness (value)
    top_mul=0.45, top_val=0.95,   # frame top = lighter  (saturation × top_mul)
    bot_mul=0.72, bot_val=0.86,   # frame bottom = a touch deeper
    family_tol=0.08,   # front/back hue closer than this => same 色系 => share one color
)
