#!/usr/bin/env python3
"""
Pick a month's color from its photo — pure-Pillow, deterministic (no AI).

Rule (what the user asked for): take the photo's **dominant** color = the most
area-dominant non-black/non-white tone (画面主色调). Keep its hue. If that color
is too gray, we DON'T swap to another part of the image — we keep the hue and
simply raise the saturation to a floor (COLOR.sat_min). The result renders as a
light border + a stronger accent; overall saturation follows the photo, floored
at sat_min and capped at sat_max so it's neither washed-out nor neon.
"""

from __future__ import annotations

import colorsys
from typing import Iterator

from PIL import Image


def _hex(h: float, s: float, v: float) -> str:
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def _swatches(img: Image.Image, colors: int = 12) -> Iterator[tuple]:
    """Yield (count, h, s, v) for each color in a small quantized palette."""
    q = img.convert("RGB").quantize(colors=colors, method=Image.Quantize.FASTOCTREE)
    pal = q.getpalette()
    for count, idx in (q.getcolors() or []):
        r, g, b = pal[idx * 3:idx * 3 + 3]
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        yield count, h, s, v


def dominant(path: str, sample: int = 150) -> tuple[float, float]:
    """(hue, saturation) of the photo's 主色调 — the most prominent color tone.

    Scored by area × a small chroma weight, so a large gray/beige neutral (whose
    hue is just noise) loses to the most prominent *hue-carrying* color. That's
    the tone a person reads as the picture's main color. Saturation is returned
    raw; the floor is applied later in :func:`bands`.
    """
    im = Image.open(path).convert("RGB")
    im.thumbnail((sample, sample))
    best, best_score = None, -1.0
    for count, h, s, v in _swatches(im):
        if v < 0.10 or v > 0.97:          # ignore near-black / near-white
            continue
        score = count * (0.15 + s)        # area, but lean to colors with real hue
        if score > best_score:
            best, best_score = (h, s), score
    return best if best is not None else (0.0, 0.0)


def hue_distance(a: float, b: float) -> float:
    """Shortest distance between two hues on the 0–1 color wheel (0…0.5)."""
    d = abs(a - b) % 1.0
    return min(d, 1.0 - d)


def bands(hue: float, sat: float, cfg: dict) -> tuple[str, str, str]:
    """(frame_top, frame_bottom, accent) hex from a hue + saturation.

    Saturation is floored at cfg['sat_min'] (a gray 主色调 keeps its hue but gets
    visible color) and capped at cfg['sat_max']. The frame is a lighter version
    of the accent (top lightest, bottom a touch deeper).
    """
    s = min(cfg["sat_max"], max(cfg["sat_min"], sat))
    return (_hex(hue, s * cfg["top_mul"], cfg["top_val"]),
            _hex(hue, s * cfg["bot_mul"], cfg["bot_val"]),
            _hex(hue, s, cfg["accent_val"]))


def theme_colors(path: str, cfg: dict) -> tuple[str, str, str]:
    """(frame_top, frame_bottom, accent) hex sampled from one photo."""
    return bands(*dominant(path), cfg)
