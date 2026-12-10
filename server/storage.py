"""Local-disk image storage for 皮皮的小铺子 uploads.

Layout (all under ``server/media``)::

    media/orders/<order_token>/01_front.jpg   slot=front
    media/orders/<order_token>/01_back.jpg    slot=back
    media/orders/<order_token>/01.jpg         slot=single
    media/orders/<order_token>/cover.jpg      slot=cover
    media/samples/...                         public sample images

The ``orders`` tree is deliberately NOT mounted as a public StaticFiles dir;
it is only ever served through the authenticated admin route. Filenames follow
the convention consumed by ``tools/cal_batch.order_from_dir``.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, Optional

from PIL import Image, ImageOps

BASE_DIR = Path(__file__).resolve().parent
MEDIA_DIR = BASE_DIR / "media"
ORDERS_DIR = MEDIA_DIR / "orders"
SAMPLES_DIR = MEDIA_DIR / "samples"

MAX_LONG_EDGE = 3200
JPEG_QUALITY = 90
VALID_SLOTS = {"front", "back", "single", "cover"}

# Tokens / filenames may only contain these characters (defeats path traversal).
_SAFE_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_SAFE_FILE_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


class StorageError(Exception):
    """Raised for invalid uploads or unsafe path inputs."""


def _ensure_dirs() -> None:
    ORDERS_DIR.mkdir(parents=True, exist_ok=True)
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)


def is_safe_token(token: str) -> bool:
    return bool(token) and bool(_SAFE_TOKEN_RE.match(token)) and ".." not in token


def is_safe_filename(name: str) -> bool:
    return (
        bool(name)
        and bool(_SAFE_FILE_RE.match(name))
        and ".." not in name
        and "/" not in name
        and "\\" not in name
    )


def _filename_for(month: int, slot: str) -> str:
    """Return the on-disk filename for a (month, slot) per the contract."""
    nn = f"{month:02d}"
    if slot == "front":
        return f"{nn}_front.jpg"
    if slot == "back":
        return f"{nn}_back.jpg"
    if slot == "single":
        return f"{nn}.jpg"
    if slot == "cover":
        return "cover.jpg"
    raise StorageError("slot 不合法")


def save_upload(order_token: str, month: int, slot: str, upload_file: Any) -> str:
    """Process and persist one uploaded image.

    ``upload_file`` is a Starlette ``UploadFile``. The bytes are run through
    ``ImageOps.exif_transpose`` (orientation fix), down-scaled so the long edge
    is at most ``MAX_LONG_EDGE``, converted to RGB and written as JPEG q90.

    Returns the relative URL string ``/media/orders/<token>/<NAME>``.
    Raises ``StorageError`` on bad input (caller maps to a 4xx).
    """
    if not is_safe_token(order_token):
        raise StorageError("order_token 不合法")
    if slot not in VALID_SLOTS:
        raise StorageError("slot 不合法")
    if slot != "cover" and not (1 <= month <= 12):
        raise StorageError("month 超出范围")

    try:
        img = Image.open(upload_file.file)
        img = ImageOps.exif_transpose(img)
    except Exception as exc:  # noqa: BLE001 - any decode failure is a bad image
        raise StorageError("无法识别的图片文件") from exc

    # Down-scale so the long edge is at most MAX_LONG_EDGE (keep aspect ratio).
    w, h = img.size
    long_edge = max(w, h)
    if long_edge > MAX_LONG_EDGE:
        ratio = MAX_LONG_EDGE / float(long_edge)
        new_size = (max(1, round(w * ratio)), max(1, round(h * ratio)))
        img = img.resize(new_size, Image.LANCZOS)

    if img.mode != "RGB":
        img = img.convert("RGB")

    _ensure_dirs()
    name = _filename_for(month, slot)
    order_dir = ORDERS_DIR / order_token
    order_dir.mkdir(parents=True, exist_ok=True)

    # Final containment check: resolved path must stay inside the order dir.
    dest = (order_dir / name).resolve()
    if not str(dest).startswith(str(order_dir.resolve())):
        raise StorageError("路径不合法")

    img.save(dest, format="JPEG", quality=JPEG_QUALITY)
    return f"/media/orders/{order_token}/{name}"


def order_image_path(order_token: str, filename: str) -> Optional[Path]:
    """Resolve an order image path for the authenticated admin route.

    Returns the absolute ``Path`` if it exists and is safely inside the
    order's directory, otherwise ``None``.
    """
    if not is_safe_token(order_token) or not is_safe_filename(filename):
        return None
    order_dir = (ORDERS_DIR / order_token).resolve()
    candidate = (order_dir / filename).resolve()
    if not str(candidate).startswith(str(order_dir)):
        return None
    if not candidate.is_file():
        return None
    return candidate


def samples_map() -> Dict[str, Any]:
    """Scan ``media/samples`` and return the GET /api/samples payload.

    Sample filenames follow the upload convention: ``cover.jpg``,
    ``01_front.jpg``, ``01_back.jpg``, and a plain ``01.jpg`` (treated as the
    front sample for that month). Missing files yield ``null`` so the frontend
    can gracefully degrade. URLs point at the public ``/static/samples`` mount.
    """
    _ensure_dirs()

    def existing(name: str) -> Optional[str]:
        return f"/static/samples/{name}" if (SAMPLES_DIR / name).is_file() else None

    cover = existing("cover.jpg")

    months: Dict[str, Dict[str, Optional[str]]] = {}
    for m in range(1, 13):
        nn = f"{m:02d}"
        front = existing(f"{nn}_front.jpg")
        # A plain NN.jpg acts as the front sample when no explicit front exists.
        if front is None:
            front = existing(f"{nn}.jpg")
        back = existing(f"{nn}_back.jpg")
        months[str(m)] = {"front": front, "back": back}

    return {"ok": True, "cover": cover, "months": months}
