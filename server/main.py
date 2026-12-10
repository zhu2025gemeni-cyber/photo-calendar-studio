"""FastAPI app for 皮皮的小铺子 — 定制手绘照片日历收图 H5 后端.

Run locally::

    server/.venv/bin/uvicorn server.main:app --reload --port 8000

Endpoints:
    POST /api/upload                          一次一张图（multipart）
    POST /api/order                           提交/续单（json，UPSERT）
    GET  /api/order/{token}                   回填草稿
    GET  /api/samples                         展示区样张映射
    GET  /admin/orders                        订单后台（HTTP Basic）
    GET  /admin/media/orders/{token}/{file}   订单图片（HTTP Basic）

Static mounts:
    /static/samples  -> media/samples         （公开）
    /                 -> ../webapp (html=True) （最后挂，前端首页）

The ``media/orders`` tree is never mounted publicly; order images are only
served through the authenticated admin route.
"""

from __future__ import annotations

import html
import os
import secrets
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db, storage

BASE_DIR = Path(__file__).resolve().parent
MEDIA_DIR = BASE_DIR / "media"
SAMPLES_DIR = MEDIA_DIR / "samples"
WEBAPP_DIR = BASE_DIR.parent / "webapp"

ADMIN_USER = os.environ.get("ADMIN_USER", "pipi")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")

app = FastAPI(title="皮皮的小铺子 收图后端")

@app.on_event("startup")
def _startup() -> None:
    db.init_db()
    # Ensure media dirs exist so the public samples mount has a directory.
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    (MEDIA_DIR / "orders").mkdir(parents=True, exist_ok=True)


# ── 1) POST /api/upload ───────────────────────────────────────────────────
@app.post("/api/upload")
async def api_upload(
    file: UploadFile = File(...),
    order_token: str = Form(...),
    month: str = Form(...),
    slot: str = Form(...),
) -> JSONResponse:
    # slot whitelist
    if slot not in storage.VALID_SLOTS:
        return JSONResponse(status_code=400, content={"ok": False, "error": "slot 不合法"})

    # content-type must be an image
    content_type = (file.content_type or "").lower()
    if not content_type.startswith("image/"):
        return JSONResponse(status_code=400, content={"ok": False, "error": "只允许图片文件"})

    # month: '0' allowed for cover; otherwise '1'..'12'
    try:
        month_int = int(month)
    except (TypeError, ValueError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "month 不合法"})
    if slot != "cover" and not (1 <= month_int <= 12):
        return JSONResponse(status_code=400, content={"ok": False, "error": "month 超出范围"})

    # size guard (<= 20MB). UploadFile has no size attr; read & measure.
    try:
        raw = await file.read()
    except Exception:  # noqa: BLE001
        return JSONResponse(status_code=400, content={"ok": False, "error": "读取文件失败"})
    if len(raw) == 0:
        return JSONResponse(status_code=400, content={"ok": False, "error": "空文件"})
    if len(raw) > 20 * 1024 * 1024:
        return JSONResponse(status_code=400, content={"ok": False, "error": "图片超过 20MB"})

    # Hand a fresh in-memory stream to storage (Pillow reads from .file).
    import io

    class _Buf:
        def __init__(self, data: bytes):
            self.file = io.BytesIO(data)

    try:
        url = storage.save_upload(order_token, month_int, slot, _Buf(raw))
    except storage.StorageError as exc:
        return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(status_code=400, content={"ok": False, "error": f"处理图片失败: {exc}"})

    return JSONResponse(
        content={"ok": True, "url": url, "month": month_int, "slot": slot}
    )


# ── 2) POST /api/order ────────────────────────────────────────────────────
class MonthEntry(BaseModel):
    front_url: Optional[str] = None
    back_url: Optional[str] = None
    description: Optional[str] = None
    theme_words: Optional[str] = None


class OrderIn(BaseModel):
    order_token: str
    template_type: int = 12
    year: int = 2026
    style: str = "no_iamme"
    template_mode: str = "classic24"
    phone: str
    name: str = ""
    calendar_title: str = ""
    design_requirements: str = ""
    cover_url: Optional[str] = None
    months: Dict[str, MonthEntry] = Field(default_factory=dict)


import re as _re

_PHONE_RE = _re.compile(r"^1\d{10}$")


@app.post("/api/order")
async def api_order(body: OrderIn) -> JSONResponse:
    if not body.order_token or not storage.is_safe_token(body.order_token):
        return JSONResponse(status_code=400, content={"ok": False, "error": "order_token 不合法"})

    phone = (body.phone or "").strip()
    if not _PHONE_RE.match(phone):
        return JSONResponse(status_code=400, content={"ok": False, "error": "手机号格式不正确"})

    # Normalise months into plain dicts for JSON storage.
    months: Dict[str, Any] = {}
    for key, entry in body.months.items():
        months[str(key)] = {
            "front_url": entry.front_url,
            "back_url": entry.back_url,
            "description": entry.description,
            "theme_words": entry.theme_words,
        }

    result = db.upsert_order(
        order_token=body.order_token,
        phone=phone,
        name=body.name or "",
        calendar_title=(body.calendar_title or "").strip(),
        template_mode=(body.template_mode or "").strip() or "classic24",
        design_requirements=(body.design_requirements or "").strip(),
        template_type=int(body.template_type),
        year=int(body.year),
        style=body.style or "no_iamme",
        cover_url=body.cover_url,
        months=months,
        status="submitted",
        auto_color=True,
    )

    return JSONResponse(
        content={
            "ok": True,
            "id": result["id"],
            "order_token": result["order_token"],
            "status": result["status"],
        }
    )


# ── 3) GET /api/order/{token} ─────────────────────────────────────────────
@app.get("/api/order/{token}")
async def api_get_order(token: str) -> JSONResponse:
    if not storage.is_safe_token(token):
        return JSONResponse(status_code=404, content={"ok": False})
    order = db.get_order(token)
    if order is None:
        return JSONResponse(status_code=404, content={"ok": False})
    return JSONResponse(content={"ok": True, "order": order})


# ── 4) GET /api/samples ───────────────────────────────────────────────────
@app.get("/api/samples")
async def api_samples() -> JSONResponse:
    return JSONResponse(content=storage.samples_map())


# ── Admin HTTP Basic auth ─────────────────────────────────────────────────
security = HTTPBasic()


def require_admin(credentials: HTTPBasicCredentials = Depends(security)) -> str:
    user_ok = secrets.compare_digest(credentials.username, ADMIN_USER)
    pass_ok = ADMIN_PASSWORD is not None and secrets.compare_digest(credentials.password, ADMIN_PASSWORD)
    if not (user_ok and pass_ok):
        raise HTTPException(
            status_code=401,
            detail="未授权",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


def _count_uploaded(months: Dict[str, Any], cover_url: Optional[str]) -> int:
    n = 1 if cover_url else 0
    for entry in (months or {}).values():
        if not isinstance(entry, dict):
            continue
        if entry.get("front_url"):
            n += 1
        if entry.get("back_url"):
            n += 1
    return n


def _esc(value: Any) -> str:
    return html.escape("" if value is None else str(value))


def _url_to_admin_file(url: Optional[str], token: str) -> Optional[str]:
    """Map a stored /media/orders/<token>/<file> url to the admin route."""
    if not url:
        return None
    name = url.rsplit("/", 1)[-1]
    if not storage.is_safe_filename(name):
        return None
    return f"/admin/media/orders/{_esc(token)}/{_esc(name)}"


# ── 5) GET /admin/orders ──────────────────────────────────────────────────
@app.get("/admin/orders", response_class=HTMLResponse)
async def admin_orders(_: str = Depends(require_admin)) -> HTMLResponse:
    orders = db.list_orders()

    rows_html = []
    for o in orders:
        token = o["order_token"]
        count = _count_uploaded(o.get("months"), o.get("cover_url"))
        template_mode = o.get("template_mode") or ("simple12" if o.get("template_type") == 12 else "classic24")
        mode_label = {
            "classic24": "24张双图",
            "simple12": "12张精简",
            "custom24": "想法创意",
        }.get(template_mode, _esc(template_mode))

        # Per-month thumbnail + description blocks.
        month_blocks = []
        cover_admin = _url_to_admin_file(o.get("cover_url"), token)
        if cover_admin:
            month_blocks.append(
                f'<div class="m"><div class="mh">封面</div>'
                f'<img src="{cover_admin}" loading="lazy" alt="cover"></div>'
            )
        months = o.get("months") or {}
        for m in range(1, 13):
            entry = months.get(str(m)) or {}
            if not isinstance(entry, dict):
                entry = {}
            front = _url_to_admin_file(entry.get("front_url"), token)
            back = _url_to_admin_file(entry.get("back_url"), token)
            desc = _esc(entry.get("description"))
            theme_words = _esc(entry.get("theme_words"))
            if not (front or back or desc or theme_words):
                continue
            imgs = ""
            if front:
                imgs += f'<img src="{front}" loading="lazy" alt="{m}月正">'
            if back:
                imgs += f'<img src="{back}" loading="lazy" alt="{m}月背">'
            text_bits = ""
            if desc:
                text_bits += f'<div class="desc">{desc}</div>'
            if theme_words:
                text_bits += f'<div class="theme-words">立体字：{theme_words}</div>'
            month_blocks.append(
                f'<div class="m"><div class="mh">{m}月</div>{imgs}'
                f'{text_bits}</div>'
            )

        custom_detail = ""
        if o.get("design_requirements"):
            custom_detail = (
                '<div class="custom-req"><div class="mh">想法创意</div>'
                f'<div class="desc">{_esc(o.get("design_requirements"))}</div></div>'
            )

        detail = custom_detail + ("".join(month_blocks) or '<div class="empty">（暂无图片）</div>')

        rows_html.append(
            f"""
            <details class="order">
              <summary>
                <span class="oid">#{_esc(o['id'])}</span>
                <span class="ophone">{_esc(o['phone'])}</span>
                <span class="oname">{_esc(o['name']) or '—'}</span>
                <span class="otitle">{_esc(o.get('calendar_title')) or '未命名日历'}</span>
                <span class="otpl">{_esc(mode_label)}</span>
                <span class="ocount">已传 {count} 张</span>
                <span class="ostatus">{_esc(o['status'])}</span>
                <span class="otime">{_esc(o['created_at'])}</span>
              </summary>
              <div class="body">
                <div class="meta">
                  token: <code>{_esc(token)}</code> ·
                  日历名 {_esc(o.get('calendar_title')) or '未命名'} ·
                  模板 {_esc(mode_label)} ·
                  年份 {_esc(o['year'])} · style {_esc(o['style'])} ·
                  auto_color {_esc(o['auto_color'])} ·
                  更新 {_esc(o['updated_at'])}
                </div>
                <div class="export">导出此单：在仓库根目录运行
                  <code>tools/order_export.py {_esc(token)}</code>
                </div>
                <div class="months">{detail}</div>
              </div>
            </details>
            """
        )

    body = "".join(rows_html) or '<p class="empty">还没有订单。</p>'
    page = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>皮皮的小铺子 · 订单后台</title>
<style>
  :root {{ --bg:#FBF6EF; --line:#E7D2BF; --brand:#C98A5E; --ink:#6E4329; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; padding:16px; background:var(--bg); color:var(--ink);
         font-family:-apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif; }}
  h1 {{ font-size:20px; margin:0 0 4px; }}
  .sub {{ color:var(--brand); font-size:13px; margin-bottom:16px; }}
  .order {{ background:#fff; border:1px solid var(--line); border-radius:14px;
            margin-bottom:12px; overflow:hidden; }}
  summary {{ cursor:pointer; list-style:none; padding:12px 14px; display:flex;
             flex-wrap:wrap; gap:8px 12px; align-items:center; font-size:13px; }}
  summary::-webkit-details-marker {{ display:none; }}
  .oid {{ font-weight:700; color:var(--brand); }}
  .ophone {{ font-weight:600; }}
  .otitle {{ color:var(--brand); font-weight:600; }}
  .ocount {{ color:var(--brand); }}
  .ostatus {{ background:var(--bg); border:1px solid var(--line);
              border-radius:8px; padding:1px 8px; }}
  .otime {{ color:#a98; margin-left:auto; }}
  .body {{ border-top:1px dashed var(--line); padding:12px 14px; }}
  .meta {{ font-size:12px; color:#8a6a52; margin-bottom:8px; line-height:1.6; }}
  .export {{ font-size:12px; background:var(--bg); border:1px solid var(--line);
             border-radius:10px; padding:8px 10px; margin-bottom:12px; }}
  code {{ background:var(--bg); border:1px solid var(--line); border-radius:6px;
          padding:1px 5px; font-size:12px; }}
  .months {{ display:flex; flex-wrap:wrap; gap:12px; }}
  .m {{ width:140px; }}
  .custom-req {{ width:100%; max-width:720px; background:var(--bg); border:1px solid var(--line);
                 border-radius:10px; padding:10px 12px; }}
  .mh {{ font-weight:600; font-size:13px; margin-bottom:4px; }}
  .m img {{ width:140px; height:auto; border-radius:10px; border:1px solid var(--line);
            display:block; margin-bottom:4px; background:var(--bg); }}
  .desc {{ font-size:12px; color:#8a6a52; white-space:pre-wrap; word-break:break-word; }}
  .theme-words {{ font-size:12px; color:var(--brand); font-weight:600;
                  margin-top:4px; white-space:pre-wrap; word-break:break-word; }}
  .empty {{ color:#a98; font-size:13px; }}
</style>
</head>
<body>
  <h1>皮皮的小铺子 · 订单后台</h1>
  <div class="sub">共 {len(orders)} 单 · 点单展开看每月图与描述</div>
  {body}
</body>
</html>"""
    return HTMLResponse(content=page)


# ── 5b) GET /admin/media/orders/{token}/{file} (authenticated images) ─────
@app.get("/admin/media/orders/{token}/{file}")
async def admin_order_media(
    token: str, file: str, _: str = Depends(require_admin)
) -> FileResponse:
    path = storage.order_image_path(token, file)
    if path is None:
        raise HTTPException(status_code=404, detail="not found")
    return FileResponse(str(path), media_type="image/jpeg")


# ── Static mounts (order matters: API/admin above, mounts below) ──────────
# Public samples directory (= media/samples). Created on startup too, but the
# mount needs the dir to exist at import time.
SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static/samples", StaticFiles(directory=str(SAMPLES_DIR)), name="samples")

# Frontend SPA — mounted LAST at '/' so it never shadows /api /admin /static.
# Only mount if the webapp dir exists (it is built by the frontend task).
if WEBAPP_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(WEBAPP_DIR), html=True), name="webapp")
