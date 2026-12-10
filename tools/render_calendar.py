#!/usr/bin/env python3
"""
Deterministic photo-calendar renderer — CLI entry point.

Templates (see docs/PRODUCT_TECH_PLAN.md, the render_calendar step):
- strip : Template A 正面主图 — full-bleed photo + bottom horizontal date strip
          (this module). The "i am me" landscape desk-calendar.
- grid  : Template B 背面小图 — photo card + full month grid (cal_grid.py)
- cover / back : Template C 封面封底 (cal_cover.py)

The rules are strict: the customer photo is the only user input. Everything else
is fixed layout from cal_theme.py. The bottom dates are the *real* dates of the
month, computed by cal_dates.build_days — never hand-typed or AI-generated.

Usage:
    # single strip (back-compatible with the original CLI)
    python3 tools/render_calendar.py --photo may.jpg --year 2026 --month 5 \
        --out dist/2026-05.png --scale 2

    # other templates
    python3 tools/render_calendar.py --template grid  --photo p.jpg --year 2026 --month 8 --out g.png
    python3 tools/render_calendar.py --template cover --photo p.jpg --year 2026 --out cover.png

    # whole 26-image set from an order file
    python3 tools/render_calendar.py --order order.json
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional, Sequence

# Let sibling cal_* modules import cleanly however this script is launched.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image, ImageDraw  # noqa: E402

import cal_draw as D  # noqa: E402
import cal_config as CFG  # noqa: E402
from cal_dates import RED, GRAY, build_days  # noqa: E402
from cal_theme import MonthTheme, get_theme  # noqa: E402


def render_strip(
    photo_path: str,
    year: int,
    month: int,
    out_path: str,
    *,
    theme: Optional[MonthTheme] = None,
    title: Optional[str] = "i am me.",
    subtitle: Optional[str] = "IN THE FLOWERS.|IN THE SUNSHINE.",
    scale: float = 1.0,
) -> str:
    """Template A: full-bleed photo with a bottom horizontal date strip."""
    th = theme or get_theme(month)
    S = scale
    SZ = CFG.SIZE["strip"]
    W, H = round(CFG.CANVAS[0] * S), round(CFG.CANVAS[1] * S)
    BORDER, RADIUS, STRIP_H = round(30 * S), round(26 * S), round(118 * S)

    cells = build_days(year, month)

    # 1) green frame (gradient) with rounded outer corners.
    canvas = Image.new("RGB", (W, H), D.hex2rgb(th.frame_bottom))
    frame = D.vertical_gradient((W, H), th.frame_top, th.frame_bottom)
    canvas.paste(frame, (0, 0), D.rounded_mask((W, H), RADIUS))

    # 2) white inner card.
    cx0, cy0, cx1, cy1 = BORDER, BORDER, W - BORDER, H - BORDER
    cw, ch = cx1 - cx0, cy1 - cy0
    card = Image.new("RGB", (cw, ch), D.CARD)
    card_mask = D.rounded_mask((cw, ch), RADIUS)

    # 3) photo region = card minus the bottom strip; top corners rounded only.
    photo_h = ch - STRIP_H
    photo = D.cover_fit(Image.open(photo_path), cw, photo_h)
    card.paste(photo, (0, 0),
               D.rounded_mask((cw, photo_h), RADIUS, corners=(1, 1, 0, 0)))

    cd = ImageDraw.Draw(card)

    # 4) template title overlay (fixed text, light gray, right side).
    if title:
        tf = D.font(D.SERIF_BOLD_FONTS, round(SZ["title"] * S))
        tx, ty, lh = round(cw * 0.66), round(photo_h * 0.30), round(104 * S)
        for i, line in enumerate(title.split("|")):
            cd.text((tx, ty + i * lh), line, font=tf, fill=D.TITLE_GRAY)
    if subtitle:
        sf = D.font(D.LATIN_BOLD_FONTS, round(SZ["subtitle"] * S))
        sx = round(cw * 0.66)
        sy = round(photo_h * 0.30) + round(104 * S) * (
            len(title.split("|")) if title else 0) + round(24 * S)
        for i, line in enumerate(subtitle.split("|")):
            cd.text((sx, sy + i * round(36 * S)), " ".join(line),
                    font=sf, fill=D.TITLE_GRAY)

    # 5) bottom strip background + hairline separator.
    sy0 = photo_h
    cd.rectangle([0, sy0, cw, ch], fill=D.CARD)
    cd.line([0, sy0, cw, sy0], fill=D.HAIRLINE, width=max(1, round(S)))

    # 5a) month block: doodle slot (or brand text) + month number + cn name.
    pad = round(28 * S)
    slot = (pad, sy0 + round(24 * S), round(46 * S), round(66 * S))
    if not D.paste_doodle(card, th.doodle, slot) and th.brand:
        bf = D.font(D.SERIF_BOLD_FONTS, round(SZ["brand"] * S))
        cd.text((pad, sy0 + round(30 * S)), th.brand, font=bf, fill=D.hex2rgb(th.accent))

    mx = pad + round(58 * S)
    cd.text((mx, sy0 + round(22 * S)), f"{month:02d}",
            font=D.font(D.LATIN_BOLD_FONTS, round(SZ["month_num"] * S)), fill=D.INK)
    cd.text((mx, sy0 + round(74 * S)), th.upper,
            font=D.font(D.CJK_FONTS, round(SZ["month_cn"] * S)), fill=GRAY)

    block_right = mx + round(86 * S)
    cd.line([block_right, sy0 + round(20 * S), block_right, ch - round(20 * S)],
            fill=D.HAIRLINE, width=max(1, round(S)))

    # 5b) horizontal date row (the real dates).
    rx0, rx1 = block_right + round(18 * S), cw - round(14 * S)
    col_w = (rx1 - rx0) / len(cells)
    hf = D.font(D.CJK_FONTS, round(SZ["hdr"] * S))
    df = D.font(D.LATIN_BOLD_FONTS, round(SZ["day"] * S))
    sf2 = D.font(D.CJK_FONTS, round(SZ["sub"] * S))
    hdr_y, day_y, sub_y = sy0 + round(16 * S), sy0 + round(40 * S), sy0 + round(80 * S)
    for i, c in enumerate(cells):
        ccx = round(rx0 + col_w * (i + 0.5))
        day_color = RED if c.is_red else D.INK
        D.centered_text(cd, ccx, hdr_y, c.header, hf, RED if c.is_red else GRAY)
        D.centered_text(cd, ccx, day_y, str(c.day), df, day_color)
        if c.sub:
            D.centered_text(cd, ccx, sub_y, c.sub, sf2, c.sub_color)

    # 6) compose card onto frame and save.
    canvas.paste(card, (cx0, cy0), card_mask)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    return str(out)


def _parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Render a deterministic photo calendar.")
    p.add_argument("--order", help="order JSON -> render the full 26-image set")
    p.add_argument("--preview", type=int, metavar="MONTH",
                   help="fast low-res preview of one month (front+back); opens it. "
                        "Uses --order (default examples/order.json) for photos+style.")
    p.add_argument("--template", default="strip",
                   choices=["strip", "grid", "cover", "back"])
    p.add_argument("--photo", help="customer photo path (only user input)")
    p.add_argument("--year", type=int)
    p.add_argument("--month", type=int, choices=range(1, 13), metavar="1-12")
    p.add_argument("--out", help="output PNG path")
    p.add_argument("--title", default="i am me.",
                   help="overlay title; use | for line breaks, '' to disable")
    p.add_argument("--subtitle", default="IN THE FLOWERS.|IN THE SUNSHINE.",
                   help="overlay subtitle; use | for line breaks, '' to disable")
    p.add_argument("--scale", type=float, default=2.0,
                   help="resolution multiplier (default 2)")
    return p.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> None:
    a = _parse_args(argv)

    if a.preview:
        import subprocess
        import cal_batch
        order_path = a.order or "examples/order.json"
        if not Path(order_path).is_file():
            raise SystemExit(f"--preview needs an order file (got {order_path!r}); "
                             "pass --order your.json")
        scale = a.scale if a.scale and a.scale < 2.0 else 1.1
        out = cal_batch.preview_from_file(order_path, a.preview, scale=scale)
        if not out:
            raise SystemExit(f"month {a.preview} has no photos in {order_path}")
        print(f"preview -> {out}")
        subprocess.run(["open", out], check=False)
        return

    if a.order:
        import cal_batch
        cal_batch.build_set_from_file(a.order)
        return

    if a.template in ("strip", "grid") and not (a.photo and a.year and a.month):
        raise SystemExit("strip/grid need --photo --year --month --out")
    if a.template in ("cover", "back") and not (a.photo and a.year and a.out):
        raise SystemExit("cover/back need --photo --year --out")

    if a.template == "strip":
        out = render_strip(a.photo, a.year, a.month, a.out,
                           title=a.title or None, subtitle=a.subtitle or None,
                           scale=a.scale)
    elif a.template == "grid":
        import cal_grid
        out = cal_grid.render_grid(a.photo, a.year, a.month, a.out, scale=a.scale)
    elif a.template == "cover":
        import cal_cover
        out = cal_cover.render_cover(a.photo, a.year, a.out, scale=a.scale)
    else:
        import cal_cover
        out = cal_cover.render_back_cover(a.year, a.out, scale=a.scale)

    print(f"saved {out}")
    if not __import__("cal_dates").HAS_LUNAR:
        print("note: cnlunar not installed -> lunar/festival sub-labels skipped")


if __name__ == "__main__":
    main()
