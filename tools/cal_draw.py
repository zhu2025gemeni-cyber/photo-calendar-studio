#!/usr/bin/env python3
"""
Shared drawing primitives and font resolution for the calendar renderers.

Pure layout concerns live here (fonts, masks, gradients, photo cover-fit, doodle
pasting). Date semantics live in :mod:`cal_dates`; per-month theme in
:mod:`cal_theme`. Nothing here imports those, to keep the dependency one-way.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional, Sequence, Union

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DOODLE_DIR = Path(__file__).resolve().parent / "assets" / "doodles"

# --- fonts -----------------------------------------------------------------
# Resolved in order; first existing path wins. The actual files (cute / OFL) are
# chosen in cal_config.FONTS — edit there, not here.
import cal_config as CFG  # noqa: E402

CJK_FONTS = CFG.FONTS["cjk"]
CJK_BOLD_FONTS = CFG.FONTS["cjk_bold"]
HAND_FONTS = CFG.FONTS["hand"]
LATIN_FONTS = CFG.FONTS["latin"]
LATIN_BOLD_FONTS = CFG.FONTS["latin_bold"]
SERIF_BOLD_FONTS = CFG.FONTS["serif_bold"]
ROUND_FONTS = CFG.FONTS["round"]

# --- layout colors (non date-semantic) -------------------------------------
CARD = (255, 255, 255)
INK = (45, 47, 44)               # near-black text
TITLE_GRAY = (185, 189, 182)     # "i am me." template overlay
HAIRLINE = (228, 230, 224)


def hex2rgb(value: Union[str, Sequence[int]]) -> tuple:
    """Accept '#rrggbb' or an (r,g,b) tuple and return an (r,g,b) tuple."""
    if isinstance(value, str):
        v = value.lstrip("#")
        return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(value)


def _first_existing(paths: Sequence[str]) -> str:
    for p in paths:
        if Path(p).exists():
            return p
    return paths[0]  # let Pillow raise a clear error on the first candidate


@lru_cache(maxsize=128)
def _font_cached(resolved_path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(resolved_path, size)


def font(paths: Sequence[str], size: int) -> ImageFont.FreeTypeFont:
    return _font_cached(_first_existing(tuple(paths)), int(size))


def has_font(paths: Sequence[str]) -> bool:
    return any(Path(p).exists() for p in paths)


# --- image helpers ---------------------------------------------------------
def vertical_gradient(size, top, bottom) -> Image.Image:
    w, h = size
    top, bottom = hex2rgb(top), hex2rgb(bottom)
    grad = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / max(1, h - 1)
        grad.putpixel(
            (0, y),
            tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3)),
        )
    return grad.resize((w, h))


def rounded_mask(size, radius, corners=(True, True, True, True)) -> Image.Image:
    """L mask with selectable rounded corners (tl, tr, br, bl)."""
    w, h = size
    radius = max(0, min(radius, w // 2, h // 2))
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    tl, tr, br, bl = corners
    if not tl:
        d.rectangle([0, 0, radius, radius], fill=255)
    if not tr:
        d.rectangle([w - radius, 0, w, radius], fill=255)
    if not br:
        d.rectangle([w - radius, h - radius, w, h], fill=255)
    if not bl:
        d.rectangle([0, h - radius, radius, h], fill=255)
    return mask


def cover_fit(img: Image.Image, box_w: int, box_h: int) -> Image.Image:
    """Scale to cover the box, then center-crop to exactly box_w x box_h."""
    img = img.convert("RGB")
    src_w, src_h = img.size
    scale = max(box_w / src_w, box_h / src_h)
    new = img.resize((max(1, round(src_w * scale)), max(1, round(src_h * scale))))
    left = (new.width - box_w) // 2
    top = (new.height - box_h) // 2
    return new.crop((left, top, left + box_w, top + box_h))


def centered_text(draw, cx, y, text, fnt, fill, anchor="ma"):
    draw.text((cx, y), text, font=fnt, fill=fill, anchor=anchor)


def vertical_text(draw, x, y, text, fnt, fill, line_gap=2,
                  stroke_width=0, stroke_fill=None):
    """Draw CJK text stacked vertically (one char per line).

    ``stroke_width``/``stroke_fill`` add an outline (描边) around each glyph —
    the key to keeping text legible over a busy photo.
    """
    asc, desc = fnt.getmetrics()
    step = asc + desc + line_gap
    for i, ch in enumerate(text):
        draw.text((x, y + i * step), ch, font=fnt, fill=fill, anchor="ma",
                  stroke_width=stroke_width, stroke_fill=stroke_fill)


def paste_doodle(target: Image.Image, name: Optional[str], box, *, anchor="center"):
    """Paste a transparent doodle PNG from assets/doodles/<name>.png.

    No-op (silent) when name is falsy or the asset is missing, so the layout
    reserves the slot now and "just works" once art is added later. ``box`` is
    (x, y, w, h); the doodle is contain-fit into it. ``anchor`` positions it
    inside the box ('center' or 'lt').
    """
    if not name:
        return False
    path = DOODLE_DIR / f"{name}.png"
    if not path.exists():
        return False
    x, y, w, h = box
    art = Image.open(path).convert("RGBA")
    scale = min(w / art.width, h / art.height)
    art = art.resize((max(1, round(art.width * scale)),
                      max(1, round(art.height * scale))))
    if anchor == "center":
        px = x + (w - art.width) // 2
        py = y + (h - art.height) // 2
    else:  # 'lt'
        px, py = x, y
    target.paste(art, (px, py), art)
    return True


def speech_bubble(draw, xy, text, fnt, *, fill=(255, 255, 255),
                  text_color=(224, 96, 86), pad=14, tail=True,
                  tail_dir="dl", outline=None, outline_w=2):
    """Draw a rounded speech bubble with centered text. xy is the center.

    ``tail_dir`` is 'dl' (down-left) or 'dr' (down-right). ``outline`` adds a
    thin border (e.g. the coral outline on the cover bubbles).
    """
    cx, cy = xy
    l, t, r, b = draw.textbbox((0, 0), text, font=fnt)
    tw, th = r - l, b - t
    w, h = tw + pad * 2, th + pad * 2
    x0, y0 = cx - w // 2, cy - h // 2
    draw.rounded_rectangle([x0, y0, x0 + w, y0 + h], radius=h // 2,
                           fill=fill, outline=outline, width=outline_w)
    if tail:
        if tail_dir == "dr":
            pts = [(x0 + w * 0.7, y0 + h), (x0 + w * 0.55, y0 + h),
                   (x0 + w * 0.68, y0 + h + pad)]
        else:
            pts = [(x0 + w * 0.3, y0 + h), (x0 + w * 0.45, y0 + h),
                   (x0 + w * 0.32, y0 + h + pad)]
        draw.polygon(pts, fill=fill, outline=outline)
    draw.text((cx, cy), text, font=fnt, fill=text_color, anchor="mm")
