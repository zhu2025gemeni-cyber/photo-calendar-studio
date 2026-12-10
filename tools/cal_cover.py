#!/usr/bin/env python3
"""
Template C — 封面 / 封底 (cover + back cover).

cover: flat pink ground + centered framed landscape photo ("i am me." overlay)
       + scattered doodle slots + HAPPINESS / NICE! speech bubbles + 2026 CALENDAR.
back : flat pink ground + a white brush blob + the big brush phrase 马年莓烦恼
       + a HAPPINESS bubble + 2026 CALENDAR.

No dates here, so nothing is computed from cal_dates — but the year/zodiac and
all copy come from cal_theme.year_config so the cover restyles with the set.
The brush phrase wants a handwriting font; if the system has none we fall back
to bold CJK and print a one-line note (see HAND_FONTS in cal_draw).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

import cal_draw as D
import cal_config as CFG
from cal_theme import year_config


def _title_block(draw, cx, y, year_cfg, S, sz):
    """Centered '2026' + 'CALENDAR' in the rounded marker face."""
    accent = D.hex2rgb(year_cfg["accent"])
    yf = D.font(D.ROUND_FONTS, round(sz["year"] * S))
    draw.text((cx, y), year_cfg["cover_title"], font=yf, fill=accent, anchor="ma")
    cf = D.font(D.ROUND_FONTS, round(sz["calendar"] * S))
    draw.text((cx, y + round(96 * S)), " ".join(year_cfg["cover_subtitle"]),
              font=cf, fill=accent, anchor="ma")


def _i_am_me(overlay_draw, x, y, S):
    """White 'i am / me.' + faint subtitle, the fixed photo overlay."""
    sf = D.font(D.SERIF_BOLD_FONTS, round(CFG.SIZE["cover"]["iamme"] * S))
    overlay_draw.text((x, y), "i am", font=sf, fill=(255, 255, 255, 240))
    overlay_draw.text((x, y + round(44 * S)), "me.", font=sf, fill=(255, 255, 255, 240))
    tf = D.font(D.LATIN_FONTS, round(CFG.SIZE["cover"]["sub"] * S))
    overlay_draw.text((x + round(2 * S), y + round(96 * S)), "IN THE FLOWERS.",
                      font=tf, fill=(255, 255, 255, 170))
    overlay_draw.text((x + round(2 * S), y + round(114 * S)), "IN THE SUNSHINE.",
                      font=tf, fill=(255, 255, 255, 170))


def render_cover(photo_path: str, year: int, out_path: str, *,
                 scale: float = 1.0) -> str:
    cfg = year_config(year)
    S = scale
    W, H = round(CFG.CANVAS[0] * S), round(CFG.CANVAS[1] * S)
    accent = D.hex2rgb(cfg["accent"])
    frame_c = D.hex2rgb(cfg["cover_frame"])

    canvas = Image.new("RGB", (W, H), D.hex2rgb(cfg["cover_bg"]))
    cd = ImageDraw.Draw(canvas)

    # centered landscape photo card (slightly above middle, room for title).
    cw, chh = round(W * 0.58), round(H * 0.56)
    cx, cy = W // 2, round(H * 0.43)
    px0, py0 = cx - cw // 2, cy - chh // 2
    radius = round(14 * S)

    photo = D.cover_fit(Image.open(photo_path), cw, chh)
    canvas.paste(photo, (px0, py0), D.rounded_mask((cw, chh), radius))

    overlay = Image.new("RGBA", (cw, chh), (0, 0, 0, 0))
    _i_am_me(ImageDraw.Draw(overlay), round(40 * S), round(chh * 0.42), S)
    canvas.paste(overlay, (px0, py0), overlay)

    # thin coral frame, slightly outset from the photo (polaroid feel).
    g = round(13 * S)
    cd.rounded_rectangle([px0 - g, py0 - g, px0 + cw + g, py0 + chh + g],
                         radius=radius + g, outline=frame_c,
                         width=max(2, round(3 * S)))

    # scattered doodle slots around the frame (no-op until art is dropped in).
    box = round(96 * S)
    slots = [
        ("strawberry", px0 - round(150 * S), py0 - round(40 * S)),
        ("flower",     px0 - round(120 * S), py0 + round(150 * S)),
        ("flower",     px0 - round(150 * S), py0 + chh - round(60 * S)),
        ("flower",     px0 + cw + round(40 * S), py0 + round(40 * S)),
        ("strawberry", px0 + cw + round(70 * S), py0 + round(170 * S)),
        ("strawberry", px0 + cw + round(30 * S), py0 + chh - round(40 * S)),
    ]
    for name, sx, sy in slots:
        D.paste_doodle(canvas, name, (sx, sy, box, box))

    # speech bubbles (drawn text, not art).
    bf = D.font(D.ROUND_FONTS, round(CFG.SIZE["cover"]["bubble"] * S))
    D.speech_bubble(cd, (round(W * 0.72), round(H * 0.11)), "HAPPINESS", bf,
                    text_color=accent, pad=round(14 * S), tail_dir="dl",
                    outline=frame_c, outline_w=max(2, round(2 * S)))
    D.speech_bubble(cd, (round(W * 0.13), round(H * 0.72)), "NICE!", bf,
                    text_color=accent, pad=round(14 * S), tail_dir="dl",
                    outline=frame_c, outline_w=max(2, round(2 * S)))

    _title_block(cd, W // 2, round(H * 0.83), cfg, S, CFG.SIZE["cover"])

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    return str(out)


def _white_brush(draw, cx, cy, w, h, S):
    """A rough white paint squiggle (W-ish) behind the back-cover phrase."""
    n = max(6, round(14 * S))
    pts = [
        (cx - w * 0.42, cy - h * 0.30),
        (cx - w * 0.22, cy + h * 0.42),
        (cx - w * 0.02, cy - h * 0.18),
        (cx + w * 0.20, cy + h * 0.46),
        (cx + w * 0.40, cy - h * 0.26),
    ]
    draw.line(pts, fill=(255, 255, 255), width=round(64 * S), joint="curve")
    for x, y in pts:  # round caps
        draw.ellipse([x - n, y - n, x + n, y + n], fill=(255, 255, 255))


def render_back_cover(year: int, out_path: str, *, scale: float = 1.0) -> str:
    cfg = year_config(year)
    S = scale
    W, H = round(CFG.CANVAS[0] * S), round(CFG.CANVAS[1] * S)
    accent = D.hex2rgb(cfg["accent"])

    canvas = Image.new("RGB", (W, H), D.hex2rgb(cfg["back_bg"]))
    cd = ImageDraw.Draw(canvas)

    cx, cy = W // 2, round(H * 0.37)
    _white_brush(cd, cx, cy, round(W * 0.34), round(H * 0.30), S)

    phrase = cfg["back_phrase"]
    pf = D.font(D.HAND_FONTS, round(CFG.SIZE["back"]["phrase"] * S))
    cd.text((cx, cy), "  ".join(phrase), font=pf, fill=accent, anchor="mm")

    bf = D.font(D.ROUND_FONTS, round(CFG.SIZE["back"]["bubble"] * S))
    D.speech_bubble(cd, (round(W * 0.63), round(H * 0.21)), "HAPPINESS", bf,
                    text_color=accent, pad=round(14 * S), tail_dir="dl",
                    outline=D.hex2rgb(cfg["cover_frame"]), outline_w=max(2, round(2 * S)))

    _title_block(cd, W // 2, round(H * 0.74), cfg, S, CFG.SIZE["back"])

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    return str(out)
