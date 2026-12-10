"""SQLite persistence for 皮皮的小铺子 orders.

Uses the standard-library ``sqlite3`` module. The database file lives at
``server/pipi.db`` (already excluded by .gitignore). All paths are anchored to
this file's location so the module works regardless of the process CWD.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "pipi.db"


def _now_iso() -> str:
    """Current time as a stable ISO-8601 string (UTC, seconds precision)."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create the ``orders`` table if it does not exist. Idempotent."""
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                order_token   TEXT UNIQUE,
                phone         TEXT,
                name          TEXT,
                calendar_title TEXT,
                template_mode TEXT,
                design_requirements TEXT,
                template_type INTEGER,
                year          INTEGER,
                style         TEXT,
                auto_color    INTEGER DEFAULT 1,
                cover_url     TEXT,
                months_json   TEXT,
                status        TEXT,
                created_at    TEXT,
                updated_at    TEXT
            )
            """
        )
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(orders)").fetchall()
        }
        if "calendar_title" not in columns:
            conn.execute("ALTER TABLE orders ADD COLUMN calendar_title TEXT")
        if "template_mode" not in columns:
            conn.execute("ALTER TABLE orders ADD COLUMN template_mode TEXT")
        if "design_requirements" not in columns:
            conn.execute("ALTER TABLE orders ADD COLUMN design_requirements TEXT")
        conn.commit()


def upsert_order(
    *,
    order_token: str,
    phone: str,
    name: str,
    calendar_title: str,
    template_mode: str,
    design_requirements: str,
    template_type: int,
    year: int,
    style: str,
    cover_url: Optional[str],
    months: Dict[str, Any],
    status: str = "submitted",
    auto_color: bool = True,
) -> Dict[str, Any]:
    """Insert or update an order keyed on ``order_token``.

    On insert ``created_at``/``updated_at`` are set to now; on update only
    ``updated_at`` is refreshed and the original ``created_at`` is preserved.
    Returns a dict with the row's ``id``, ``order_token`` and ``status``.
    """
    months_json = json.dumps(months, ensure_ascii=False)
    now = _now_iso()
    auto_color_int = 1 if auto_color else 0

    with _connect() as conn:
        existing = conn.execute(
            "SELECT id, created_at FROM orders WHERE order_token = ?",
            (order_token,),
        ).fetchone()

        if existing is None:
            cur = conn.execute(
                """
                INSERT INTO orders (
                    order_token, phone, name, calendar_title, template_mode,
                    design_requirements, template_type, year, style,
                    auto_color, cover_url, months_json, status,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_token, phone, name, calendar_title, template_mode,
                    design_requirements, template_type, year, style,
                    auto_color_int, cover_url, months_json, status, now, now,
                ),
            )
            order_id = int(cur.lastrowid)
        else:
            order_id = int(existing["id"])
            conn.execute(
                """
                UPDATE orders SET
                    phone = ?, name = ?, calendar_title = ?, template_mode = ?,
                    design_requirements = ?, template_type = ?, year = ?,
                    style = ?, auto_color = ?, cover_url = ?, months_json = ?,
                    status = ?, updated_at = ?
                WHERE order_token = ?
                """,
                (
                    phone, name, calendar_title, template_mode, design_requirements,
                    template_type, year, style, auto_color_int,
                    cover_url, months_json, status, now, order_token,
                ),
            )
        conn.commit()

    return {"id": order_id, "order_token": order_token, "status": status}


def _row_to_order(row: sqlite3.Row) -> Dict[str, Any]:
    """Convert a DB row into the contract-shaped order dict."""
    try:
        months = json.loads(row["months_json"]) if row["months_json"] else {}
    except (ValueError, TypeError):
        months = {}
    return {
        "order_token": row["order_token"],
        "template_type": row["template_type"],
        "year": row["year"],
        "style": row["style"],
        "phone": row["phone"],
        "name": row["name"],
        "calendar_title": row["calendar_title"],
        "template_mode": row["template_mode"],
        "design_requirements": row["design_requirements"],
        "cover_url": row["cover_url"],
        "months": months,
        "status": row["status"],
    }


def get_order(token: str) -> Optional[Dict[str, Any]]:
    """Return the contract-shaped order dict for ``token`` or ``None``."""
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM orders WHERE order_token = ?", (token,)
        ).fetchone()
    if row is None:
        return None
    return _row_to_order(row)


def list_orders() -> List[Dict[str, Any]]:
    """Return all orders (newest first) as raw dicts for the admin page.

    Each dict carries the raw columns plus a parsed ``months`` dict so the
    admin view can count uploaded photos and render thumbnails.
    """
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM orders ORDER BY id DESC"
        ).fetchall()

    result: List[Dict[str, Any]] = []
    for row in rows:
        try:
            months = json.loads(row["months_json"]) if row["months_json"] else {}
        except (ValueError, TypeError):
            months = {}
        result.append(
            {
                "id": row["id"],
                "order_token": row["order_token"],
                "phone": row["phone"],
                "name": row["name"],
                "calendar_title": row["calendar_title"],
                "template_mode": row["template_mode"],
                "design_requirements": row["design_requirements"],
                "template_type": row["template_type"],
                "year": row["year"],
                "style": row["style"],
                "auto_color": row["auto_color"],
                "cover_url": row["cover_url"],
                "months": months,
                "status": row["status"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
        )
    return result
