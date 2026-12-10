#!/usr/bin/env python3
"""
Batch pipeline — one order file -> the whole 26-image set.

12 fronts (Template A strip) + 12 backs (Template B grid) + cover + back cover,
written to ``<output_dir>/<year>/`` with stable, sortable names:

    01_正面_壹月.png   02_正面_贰月.png   ...   12_正面_拾贰月.png
    01_背面_壹月.png   02_背面_贰月.png   ...   12_背面_拾贰月.png
    封面.png           封底.png

A missing photo is a warning, never a crash — that page is skipped and the rest
of the set still renders. Dates are still 100% computed by cal_dates.

Order file (JSON)::

    {
      "year": 2026,
      "output_dir": "dist/calendar",   // optional, default dist/calendar
      "scale": 2.0,                     // optional, default 2.0
      "style": "no_iamme",             // full | no_iamme | clean (see _STYLES)
      "auto_color": true,               // pick each month's color from its photo
      "cover_photo": "photos/cover.jpg",
      "months": {
        "1": {"front_photo": "photos/01.jpg", "back_photo": "photos/01.jpg"},
        "2": {"photo": "photos/02.jpg"},     // 'photo' fills both sides
        "7": {"photo": "p7.jpg", "theme_overrides": {"accent": "#79a64f"}}  // pin a color
      }
    }

Or skip the JSON and auto-assemble from a folder (see order_from_dir): files
named like 01_front.jpg / 01_back.jpg / 01.jpg / cover.jpg are matched by month.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from dataclasses import replace
from typing import Optional

# Make the sibling cal_* modules importable no matter the caller's CWD, so this
# file works both as `import cal_batch` (with tools/ on the path) and as a script
# run from anywhere: `python3 tools/cal_batch.py --order ...`.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cal_cover
import cal_config as CFG
import cal_grid
import cal_palette
import render_calendar
from cal_dates import HAS_LUNAR
from cal_theme import get_theme

IMG_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".heic")
_COLOR_KEYS = {"frame_top", "frame_bottom", "accent"}


def _photo_ok(path: Optional[str]) -> bool:
    return bool(path) and Path(path).is_file()


def _recolor(base, hue: float, sat: float):
    top, bot, acc = cal_palette.bands(hue, sat, CFG.COLOR)
    return replace(base, frame_top=top, frame_bottom=bot, accent=acc)


def _circular_avg(a: float, b: float) -> float:
    """Average two hues on the wheel (handles the 0/1 seam)."""
    if abs(a - b) > 0.5:
        a, b = (a + 1, b) if a < b else (a, b + 1)
    return ((a + b) / 2) % 1.0


def _photo_color(path):
    """(hue, saturation) of a photo's 主色调, or None if there's no photo."""
    return cal_palette.dominant(path) if _photo_ok(path) else None


def _month_themes(m: int, entry: dict, auto: bool):
    """Return (front_theme, back_theme), each recolored from ITS OWN photo.

    Front and back sample their own 主色调 (hue + saturation). If the two hues are
    in the same 色系 (within COLOR.family_tol) they share one averaged color; if
    they're in different families, each page keeps its own. Pun words / blessing
    are unchanged. An explicit color in ``theme_overrides`` pins both pages.
    """
    overrides = entry.get("theme_overrides") or {}
    base = get_theme(m, **overrides)
    if not auto or (_COLOR_KEYS & set(overrides)):
        return base, base
    front, back = _month_photos(entry)
    fc, bc = _photo_color(front), _photo_color(back)
    if fc and bc:
        if cal_palette.hue_distance(fc[0], bc[0]) <= CFG.COLOR.get("family_tol", 0.08):
            sh, ss = _circular_avg(fc[0], bc[0]), (fc[1] + bc[1]) / 2   # same family
            return _recolor(base, sh, ss), _recolor(base, sh, ss)
        return _recolor(base, *fc), _recolor(base, *bc)                 # each its own
    c = fc or bc
    return (_recolor(base, *c), _recolor(base, *c)) if c else (base, base)


# How much template chrome to stamp onto the (possibly self-decorated) photos.
#   full     -> i am me. + pun words + blessing (the original reference look)
#   no_iamme -> drop "i am me." wordmark, keep the fruit-pun words + blessing
#   clean    -> dates only; photos shown untouched
_STYLES = {
    "full":     dict(title="i am me.", subtitle="IN THE FLOWERS.|IN THE SUNSHINE.",
                     puns=True,  iamme=True),
    "no_iamme": dict(title="", subtitle="", puns=True,  iamme=False),
    "clean":    dict(title="", subtitle="", puns=False, iamme=False),
}


def _style(order: dict) -> dict:
    """Resolve the page style, with per-field overrides winning over the preset."""
    base = dict(_STYLES.get(order.get("style", "full"), _STYLES["full"]))
    for k in ("title", "subtitle", "puns", "iamme"):
        ok = "photo_" + k if k in ("puns", "iamme") else "front_" + k
        if ok in order:
            base[k] = order[ok]
    return base


def _month_photos(entry: dict) -> tuple[Optional[str], Optional[str]]:
    """Resolve (front, back) photo for a month entry; 'photo' fills both."""
    shared = entry.get("photo")
    return entry.get("front_photo", shared), entry.get("back_photo", shared)


def build_set(order: dict) -> dict:
    """Render the full set described by ``order``. Returns a summary dict."""
    year = int(order["year"])
    scale = float(order.get("scale", 2.0))
    out_dir = Path(order.get("output_dir", "dist/calendar")) / str(year)
    out_dir.mkdir(parents=True, exist_ok=True)
    months = order.get("months", {}) or {}
    st = _style(order)
    auto = bool(order.get("auto_color", CFG.AUTO_COLOR))

    rendered: list[str] = []
    skipped: list[str] = []

    for m in range(1, 13):
        entry = months.get(str(m)) or months.get(m) or {}
        front_th, back_th = _month_themes(m, entry, auto)
        upper = front_th.upper
        front_photo, back_photo = _month_photos(entry)

        # front (Template A strip) — colored from the front photo
        front_out = out_dir / f"{m:02d}_正面_{upper}.png"
        if _photo_ok(front_photo):
            render_calendar.render_strip(front_photo, year, m, str(front_out),
                                         theme=front_th, scale=scale,
                                         title=st["title"] or None,
                                         subtitle=st["subtitle"] or None)
            rendered.append(front_out.name)
        else:
            skipped.append(f"{front_out.name} (missing front photo: {front_photo!r})")

        # back (Template B grid) — colored from the back photo
        back_out = out_dir / f"{m:02d}_背面_{upper}.png"
        if _photo_ok(back_photo):
            cal_grid.render_grid(back_photo, year, m, str(back_out),
                                 theme=back_th, scale=scale,
                                 photo_puns=st["puns"], photo_iamme=st["iamme"])
            rendered.append(back_out.name)
        else:
            skipped.append(f"{back_out.name} (missing back photo: {back_photo!r})")

    # cover (needs a photo) + back cover (text only, always renders)
    cover_photo = order.get("cover_photo")
    cover_out = out_dir / "封面.png"
    if _photo_ok(cover_photo):
        cal_cover.render_cover(cover_photo, year, str(cover_out), scale=scale)
        rendered.append(cover_out.name)
    else:
        skipped.append(f"封面.png (missing cover photo: {cover_photo!r})")

    back_out = out_dir / "封底.png"
    cal_cover.render_back_cover(year, str(back_out), scale=scale)
    rendered.append(back_out.name)

    _report(out_dir, rendered, skipped)
    return {"output_dir": str(out_dir), "rendered": rendered, "skipped": skipped}


def order_from_dir(photo_dir: str, year: int, *, scale: float = 2.0,
                   output_dir: str = "dist/calendar") -> dict:
    """Assemble an order from a folder by filename convention.

    Matches, per month NN (01..12): ``NN_front.*`` / ``NN_back.*`` and a plain
    ``NN.*`` that fills both. ``cover.*`` becomes the cover photo.
    """
    root = Path(photo_dir)
    by_stem = {p.stem.lower(): str(p) for p in root.iterdir()
               if p.suffix.lower() in IMG_EXTS}
    months: dict[str, dict] = {}
    for m in range(1, 13):
        nn = f"{m:02d}"
        entry = {}
        if nn in by_stem:
            entry["photo"] = by_stem[nn]
        if f"{nn}_front" in by_stem:
            entry["front_photo"] = by_stem[f"{nn}_front"]
        if f"{nn}_back" in by_stem:
            entry["back_photo"] = by_stem[f"{nn}_back"]
        if entry:
            months[str(m)] = entry
    return {"year": year, "scale": scale, "output_dir": output_dir,
            "cover_photo": by_stem.get("cover"), "months": months}


def build_set_from_file(order_path: str) -> dict:
    order = json.loads(Path(order_path).read_text(encoding="utf-8"))
    return build_set(order)


def render_preview(order: dict, month: int, scale: float = 1.1) -> Optional[str]:
    """Render one month's front+back fast, stacked into a single preview PNG.

    Honors the order's style + auto-color so what you see matches the final set.
    Returns the montage path (under /tmp), or None if the month has no photos.
    """
    from PIL import Image  # local: batch core stays image-lib-light

    year = int(order["year"])
    months = order.get("months", {}) or {}
    st = _style(order)
    auto = bool(order.get("auto_color", CFG.AUTO_COLOR))
    entry = months.get(str(month)) or months.get(month) or {}
    front_th, back_th = _month_themes(month, entry, auto)
    front, back = _month_photos(entry)

    imgs = []
    if _photo_ok(front):
        p = f"/tmp/cal_preview_{month:02d}_front.png"
        render_calendar.render_strip(front, year, month, p, theme=front_th, scale=scale,
                                     title=st["title"] or None,
                                     subtitle=st["subtitle"] or None)
        imgs.append(p)
    if _photo_ok(back):
        p = f"/tmp/cal_preview_{month:02d}_back.png"
        cal_grid.render_grid(back, year, month, p, theme=back_th, scale=scale,
                             photo_puns=st["puns"], photo_iamme=st["iamme"])
        imgs.append(p)
    if not imgs:
        return None
    tiles = [Image.open(p).convert("RGB") for p in imgs]
    w = max(t.width for t in tiles)
    montage = Image.new("RGB", (w, sum(t.height for t in tiles) + 12 * (len(tiles) - 1)),
                        (255, 255, 255))
    y = 0
    for t in tiles:
        montage.paste(t, ((w - t.width) // 2, y))
        y += t.height + 12
    out = f"/tmp/cal_preview_{month:02d}.png"
    montage.save(out)
    return out


def preview_from_file(order_path: str, month: int, scale: float = 1.1) -> Optional[str]:
    order = json.loads(Path(order_path).read_text(encoding="utf-8"))
    return render_preview(order, month, scale)


def _report(out_dir: Path, rendered: list[str], skipped: list[str]) -> None:
    print(f"\n=== batch done -> {out_dir} ===")
    print(f"rendered {len(rendered)} image(s)")
    for name in skipped:
        print(f"  WARN skipped {name}")
    if skipped:
        print(f"({len(skipped)} skipped — add the photo(s) and re-run)")
    if not HAS_LUNAR:
        print("note: cnlunar not installed -> lunar/festival sub-labels skipped")


def main(argv=None) -> dict:
    """CLI: render a full set from an order.json or straight from a photo folder.

        python3 tools/cal_batch.py --order dist/orders/<token>/order.json
        python3 tools/cal_batch.py --dir server/media/orders/<token> --year 2026

    --order wins if both are given. Thin wrapper over build_set_from_file /
    order_from_dir + build_set; the rendering contract is unchanged.
    """
    import argparse

    ap = argparse.ArgumentParser(
        description="Render the full 26-image calendar set from an order.")
    ap.add_argument("--order", help="path to an order.json (see module docstring)")
    ap.add_argument("--dir", dest="photo_dir",
                    help="folder of photos named 01_front.* / 01_back.* / 01.* / cover.*")
    ap.add_argument("--year", type=int, help="year (required with --dir)")
    ap.add_argument("--scale", type=float, default=2.0,
                    help="render scale (default 2.0; --dir only, --order keeps its own)")
    ap.add_argument("--out", dest="output_dir", default="dist/calendar",
                    help="output_dir (--dir only; --order keeps its own)")
    a = ap.parse_args(argv)

    if a.order:
        return build_set_from_file(a.order)
    if a.photo_dir:
        if a.year is None:
            ap.error("--dir requires --year")
        order = order_from_dir(a.photo_dir, a.year, scale=a.scale,
                               output_dir=a.output_dir)
        return build_set(order)
    ap.error("give --order <order.json> or --dir <photo_dir> --year <YYYY>")


if __name__ == "__main__":
    main()
