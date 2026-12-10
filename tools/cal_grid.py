#!/usr/bin/env python3
"""
Template B — 背面小图 (month grid).

Left column: big "YEAR / EN" + a portrait photo card (theme word + i am me +
faint watermark + doodle slot). Right area: centered "M 月", a top-right
four-char blessing, and a full Monday-first month grid with coral weekday pills.

Dates come from cal_dates.build_days / day_map — computed, never hand-typed.
"""

from __future__ import annotations

import colorsys
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFilter

import cal_draw as D
import cal_config as CFG
from cal_dates import (RED, GRAY, WEEKDAY_HEADER, day_map, month_weeks)
from cal_theme import MonthTheme, get_theme

MONTH_GRAY = (110, 112, 108)  # the centered "M 月"
SZ = CFG.SIZE["grid"]


def _pun_fill(accent, cp):
    """Fill color for the 双关语. 'accent' keeps the photo's HUE but uses the pun's
    own (boosted) saturation/value, so it stays vivid even on a muted border."""
    if cp["color"] == "accent":
        h, _, _ = colorsys.rgb_to_hsv(accent[0] / 255, accent[1] / 255, accent[2] / 255)
        r, g, b = colorsys.hsv_to_rgb(h, cp.get("sat", 0.88), cp.get("val", 0.92))
        return (round(r * 255), round(g * 255), round(b * 255))
    if cp["color"] == "white":
        return (255, 255, 255)
    return D.hex2rgb(cp["color"])


def _photo_card(photo_path, w, h, radius, th: MonthTheme, S, iamme=True):
    """Build the left portrait photo card (RGBA).

    Only the photo (+ optional white "i am / me." wordmark) live here. The 双关语
    (theme + watermark) are drawn later in render_grid, on the inner card, so they
    can straddle the photo's edges without being clipped by this card's mask.
    Drop ``iamme`` for already-decorated photos (they carry their own lettering).
    """
    card = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    photo = D.cover_fit(Image.open(photo_path), w, h).convert("RGBA")
    card.paste(photo, (0, 0))
    accent = D.hex2rgb(th.accent)

    if iamme:
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        od.text((round(16 * S), round(h * 0.40)), "i am",
                font=D.font(D.SERIF_BOLD_FONTS, round(SZ["card_iamme"] * S)), fill=(255, 255, 255, 235))
        od.text((round(16 * S), round(h * 0.40) + round(36 * S)), "me.",
                font=D.font(D.SERIF_BOLD_FONTS, round(SZ["card_iamme"] * S)), fill=(255, 255, 255, 235))
        card = Image.alpha_composite(card, overlay)
    # doodle slot, bottom-left (no-op until art exists)
    D.paste_doodle(card, th.doodle,
                   (round(10 * S), h - round(86 * S), round(80 * S), round(76 * S)))

    # rounded corners + thin accent border
    rc = card.copy()
    rc.putalpha(D.rounded_mask((w, h), radius))
    bd = ImageDraw.Draw(rc)
    bd.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius,
                         outline=accent + (255,), width=max(2, round(2 * S)))
    return rc


def render_grid(photo_path: str, year: int, month: int, out_path: str, *,
                theme: Optional[MonthTheme] = None, scale: float = 1.0,
                photo_puns: bool = True, photo_iamme: bool = True) -> str:
    th = theme or get_theme(month)
    S = scale
    W, H = round(CFG.CANVAS[0] * S), round(CFG.CANVAS[1] * S)
    BORDER, RADIUS = round(30 * S), round(26 * S)
    pad = round(36 * S)
    accent = D.hex2rgb(th.accent)

    # frame + white card
    canvas = Image.new("RGB", (W, H), D.hex2rgb(th.frame_bottom))
    canvas.paste(D.vertical_gradient((W, H), th.frame_top, th.frame_bottom),
                 (0, 0), D.rounded_mask((W, H), RADIUS))
    cx0, cy0 = BORDER, BORDER
    cw, ch = W - 2 * BORDER, H - 2 * BORDER
    card = Image.new("RGB", (cw, ch), D.CARD)
    cd = ImageDraw.Draw(card)

    L = round(cw * CFG.GRID_PHOTO["col_frac"])

    # left: 2026 / EN title (bigger; EN nudged up so it isn't crowding the photo)
    cd.text((pad, round(12 * S)), str(year),
            font=D.font(D.LATIN_BOLD_FONTS, round(SZ["year"] * S)), fill=accent)
    cd.text((pad - round(2 * S), round(50 * S)), th.en,
            font=D.font(D.LATIN_BOLD_FONTS, round(SZ["en"] * S)), fill=accent)

    # left: photo card — width from col_frac, fills the column.
    # Starts lower (180) to leave clear air under the bigger EN month.
    pcx, pcy = pad, round(180 * S)
    pcw, pch = L - pad, ch - pcy - pad
    pcard = _photo_card(photo_path, pcw, pch, RADIUS, th, S, iamme=photo_iamme)
    card.paste(pcard, (pcx, pcy), pcard)

    # 双关语 — drawn on the inner card (not the clipped photo card) so the words can
    # straddle the photo's edges. Style C for legibility on busy photos: a white
    # OUTLINE (描边) cleanly separates the text from the photo, and a soft BLURRED
    # drop shadow (虚化投影) underneath gives the 立体 depth.
    cp = CFG.CARD_PUN
    if photo_puns and (th.theme or th.watermark):
        pun_col = _pun_fill(accent, cp)
        # shadow = a darker shade of the same color (v9 look), not black.
        shadow_rgb = tuple(int(c * cp.get("shadow_dark", 0.4)) for c in pun_col)
        oc = (255, 255, 255) if cp["outline_color"] == "white" else D.hex2rgb(cp["outline_color"])
        ov = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))   # the text
        shl = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))   # its drop-shadow silhouette
        od2, sd = ImageDraw.Draw(ov), ImageDraw.Draw(shl)

        def vpun(text, size, x, y, alpha):
            f = D.font(D.CJK_BOLD_FONTS, round(size * S))
            sw = round(size * cp["outline"] * S)   # 0 => no outline
            sa = cp["shadow_alpha"]
            D.vertical_text(sd, x, y, text, f, shadow_rgb + (sa,),
                            stroke_width=sw, stroke_fill=shadow_rgb + (sa,))
            D.vertical_text(od2, x, y, text, f, pun_col + (alpha,),
                            stroke_width=sw, stroke_fill=oc + (alpha,))
            return f

        if th.theme:   # top-left, crosses the left edge
            vpun(th.theme, cp["theme"], pcx + round(cp["theme_left"] * S),
                 pcy + round(cp["theme_top"] * S), cp["theme_alpha"])
        if th.watermark:   # bottom-right, crosses the right/bottom edge
            wf = D.font(D.CJK_BOLD_FONTS, round(cp["wm"] * S))
            a_, d_ = wf.getmetrics()
            wm_h = (a_ + d_ + 2) * len(th.watermark)
            vpun(th.watermark, cp["wm"], pcx + pcw - round(cp["wm_right"] * S),
                 pcy + pch - wm_h - round(cp["wm_bottom"] * S), cp["wm_alpha"])

        shl = shl.filter(ImageFilter.GaussianBlur(round(cp["shadow_blur"] * S)))
        card.paste(shl, (round(cp["shadow_dx"] * S), round(cp["shadow_dy"] * S)), shl)
        card.paste(ov, (0, 0), ov)

    # center-top: "M 月"
    mx = L + round(28 * S)
    cd.text((mx, round(40 * S)), f"{month}",
            font=D.font(D.LATIN_BOLD_FONTS, round(SZ["month_num"] * S)), fill=MONTH_GRAY)
    mnw = cd.textlength(f"{month}", font=D.font(D.LATIN_BOLD_FONTS, round(SZ["month_num"] * S)))
    cd.text((mx + mnw + round(8 * S), round(56 * S)), "月",
            font=D.font(D.CJK_FONTS, round(SZ["month_cn"] * S)), fill=MONTH_GRAY)

    # top-right: four-char blessing (faint accent, letter-spaced)
    bf = D.font(D.CJK_BOLD_FONTS, round(SZ["blessing"] * S))
    cd.text((cw - pad, round(46 * S)), "  ".join(th.blessing),
            font=bf, fill=accent, anchor="ra")

    # right: month grid. Weekday pills follow the photo's main color (accent),
    # so the top row changes per month with the border — unless PILL_COLOR pins one.
    pill = accent if CFG.PILL_COLOR == "accent" else D.hex2rgb(CFG.PILL_COLOR)
    gx0, gx1 = L + round(18 * S), cw - pad
    gw = gx1 - gx0
    col_w = gw / 7
    header_y, header_h = round(150 * S), round(46 * S)
    hf = D.font(D.CJK_BOLD_FONTS, round(SZ["pill"] * S))
    for i, name in enumerate(WEEKDAY_HEADER):
        x0 = gx0 + col_w * i + round(4 * S)
        x1 = gx0 + col_w * (i + 1) - round(4 * S)
        cd.rounded_rectangle([x0, header_y, x1, header_y + header_h],
                             radius=header_h // 2, fill=pill)
        cd.text(((x0 + x1) / 2, header_y + header_h / 2), name,
                font=hf, fill=(255, 255, 255), anchor="mm")

    weeks = month_weeks(year, month)
    dm = day_map(year, month)
    grid_top = header_y + header_h + round(22 * S)
    grid_bottom = ch - pad - round(6 * S)
    row_h = (grid_bottom - grid_top) / len(weeks)
    nf = D.font(D.LATIN_BOLD_FONTS, round(SZ["day"] * S))
    sf = D.font(D.CJK_FONTS, round(SZ["sub"] * S))
    for r, week in enumerate(weeks):
        for i, day in enumerate(week):
            if not day:
                continue
            c = dm[day]
            ccx = gx0 + col_w * (i + 0.5)
            top = grid_top + row_h * r
            D.centered_text(cd, ccx, top + round(6 * S), str(day), nf,
                            RED if c.is_red else D.INK)
            if c.sub:
                D.centered_text(cd, ccx, top + round(40 * S), c.sub, sf, c.sub_color)

    canvas.paste(card, (cx0, cy0), D.rounded_mask((cw, ch), RADIUS))
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    return str(out)
