"""SQLite WAL storage for Lazy Ledger (懒人AI记账助手) — multi-customer (邦哥 / q) + public auth support."""
from __future__ import annotations

import json
import re
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
VOUCHERS_DIR = DATA_DIR / "vouchers"
EXPORTS_DIR = DATA_DIR / "exports"
DB_PATH = DATA_DIR / "ledger.db"

_LOCK = threading.RLock()

DEFAULT_CUSTOMERS: list[dict[str, str]] = [
    {"name": "邦哥", "aliases": "邦哥,帮哥,阿邦,邦总,bangge", "color": "#2563eb"},
    {"name": "q", "aliases": "q,Q,小q,小Q,阿q,阿Q,q哥,Q哥,q总,Q总", "color": "#7c3aed"},
]

DEFAULT_SETTINGS: dict[str, Any] = {
    "sheet_title": "采购销售对账总表",
    "bank_account_line": "收款账号： 6210286016894667",
    "bank_holder_line": "户名:曹剑波 开户行:浙江稠州商业银行永康支行",
    "wps_webhook_url": "",
    "wps_airscript_token": "",
    "wps_doc_url": "",
    "wps_auto_sync": True,
    "public_domain": "https://124.223.179.99:8443",
    "access_password": "",
    "api_token": "",
    "vlm_strategy": "free_first",
    "vlm_provider": "gemini",
    "vlm_base_url": "https://generativelanguage.googleapis.com/v1beta",
    "vlm_model": "gemini-3.5-flash-lite",
    "vlm_api_key": "",
}

BASELINE_TEMPLATE_ITEMS = [
    {
        "customer_tag": "待归属",
        "product_name": "虎皮凤爪",
        "unit_price": 21.8,
        "quantity": 3000,
        "unit": "",
        "box_spec": "",
        "note": "初始模板既有记录",
    },
    {
        "customer_tag": "待归属",
        "product_name": "黑芝麻丸",
        "unit_price": 7.0,
        "quantity": 2016,
        "unit": "",
        "box_spec": "",
        "note": "初始模板既有记录",
    },
]


def _ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    VOUCHERS_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)


def _connect() -> sqlite3.Connection:
    _ensure_dirs()
    conn = sqlite3.connect(str(DB_PATH), timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def _ensure_column(conn: sqlite3.Connection, table: str, col: str, ddl: str) -> None:
    cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if col not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")


def init_db(seed_baseline: bool = True) -> None:
    with _LOCK:
        conn = _connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS customers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    aliases TEXT DEFAULT '',
                    color TEXT DEFAULT '#059669',
                    sort_order INTEGER NOT NULL DEFAULT 10,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS batches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'pwa',
                    customer_tag TEXT NOT NULL DEFAULT '待归属',
                    order_date TEXT DEFAULT '',
                    order_no TEXT DEFAULT '',
                    customer_name TEXT DEFAULT '',
                    warehouse TEXT DEFAULT '',
                    order_total REAL DEFAULT 0,
                    transfer_amount REAL,
                    transfer_account TEXT DEFAULT '',
                    transfer_channel TEXT DEFAULT '',
                    transfer_time TEXT DEFAULT '',
                    match_status TEXT NOT NULL DEFAULT 'order_only',
                    match_note TEXT DEFAULT '',
                    report_text TEXT DEFAULT '',
                    wps_synced INTEGER NOT NULL DEFAULT 0,
                    wps_sync_msg TEXT DEFAULT '',
                    raw_ai_json TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_id INTEGER REFERENCES batches(id) ON DELETE SET NULL,
                    created_at TEXT NOT NULL,
                    customer_tag TEXT NOT NULL DEFAULT '待归属',
                    order_date TEXT DEFAULT '',
                    order_no TEXT DEFAULT '',
                    product_name TEXT NOT NULL,
                    unit_price REAL NOT NULL DEFAULT 0,
                    quantity REAL NOT NULL DEFAULT 0,
                    unit TEXT DEFAULT '',
                    box_spec TEXT DEFAULT '',
                    line_total REAL NOT NULL DEFAULT 0,
                    is_baseline INTEGER NOT NULL DEFAULT 0,
                    note TEXT DEFAULT '',
                    deleted INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS vouchers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_id INTEGER NOT NULL REFERENCES batches(id) ON DELETE CASCADE,
                    doc_type TEXT NOT NULL DEFAULT 'other',
                    filename TEXT NOT NULL,
                    original_name TEXT DEFAULT '',
                    mime_type TEXT DEFAULT 'image/jpeg',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )

            # Safe online schema upgrade for existing ledger.db
            _ensure_column(conn, "batches", "customer_tag", "TEXT NOT NULL DEFAULT '待归属'")
            _ensure_column(conn, "items", "customer_tag", "TEXT NOT NULL DEFAULT '待归属'")

            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            for idx, c in enumerate(DEFAULT_CUSTOMERS, 1):
                conn.execute(
                    """
                    INSERT OR IGNORE INTO customers (name, aliases, color, sort_order, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (c["name"], c["aliases"], c["color"], idx, now_str),
                )

            for k, v in DEFAULT_SETTINGS.items():
                conn.execute(
                    "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                    (k, json.dumps(v, ensure_ascii=False)),
                )

            if seed_baseline:
                row_count = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
                if row_count == 0:
                    for item in BASELINE_TEMPLATE_ITEMS:
                        lt = round(float(item["unit_price"]) * float(item["quantity"]), 2)
                        conn.execute(
                            """
                            INSERT INTO items (
                                batch_id, created_at, customer_tag, order_date, order_no,
                                product_name, unit_price, quantity, unit, box_spec,
                                line_total, is_baseline, note, deleted
                            ) VALUES (NULL, ?, ?, '', '', ?, ?, ?, ?, ?, ?, 1, ?, 0)
                            """,
                            (
                                now_str,
                                item["customer_tag"],
                                item["product_name"],
                                float(item["unit_price"]),
                                float(item["quantity"]),
                                item["unit"],
                                item["box_spec"],
                                lt,
                                item["note"],
                            ),
                        )
            conn.commit()
        finally:
            conn.close()


def list_customers() -> list[dict[str, Any]]:
    with _LOCK:
        conn = _connect()
        try:
            rows = conn.execute(
                "SELECT id, name, aliases, color, sort_order FROM customers ORDER BY sort_order ASC, id ASC"
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()


def add_customer(name: str, aliases: str = "", color: str = "#059669") -> dict[str, Any]:
    clean = name.strip()
    if not clean:
        raise ValueError("客户名称不能为空")
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    alias_str = aliases.strip() or clean
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT OR IGNORE INTO customers (name, aliases, color, sort_order, created_at)
                VALUES (?, ?, ?, 50, ?)
                """,
                (clean, alias_str, color or "#059669", now_str),
            )
            conn.commit()
            row = conn.execute("SELECT id, name, aliases, color, sort_order FROM customers WHERE name = ?", (clean,)).fetchone()
            return dict(row)
        finally:
            conn.close()


def resolve_customer_tag(hint: str | None, fallback_text: str = "") -> str:
    """Resolve spoken/typed customer hint (e.g. '邦哥', '帮哥', '记给Q', '小q') to canonical customer name."""
    customers = list_customers()
    raw_hint = (hint or "").strip()
    search_sources = [raw_hint, (fallback_text or "").strip()]

    # Exact / alias match first (case-insensitive)
    for text in search_sources:
        if not text:
            continue
        low = text.lower().strip()
        # Direct exact match against canonical name or comma-separated aliases
        for c in customers:
            cname = c["name"]
            alias_list = [a.strip() for a in str(c.get("aliases") or "").split(",") if a.strip()]
            all_keys = [cname] + alias_list
            for key in all_keys:
                if low == key.lower():
                    return cname
        # Phrase match (e.g. "这是邦哥的订单", "记在邦哥名下", "给q记账", "客户q")
        for c in customers:
            cname = c["name"]
            alias_list = [a.strip() for a in str(c.get("aliases") or "").split(",") if a.strip()]
            all_keys = sorted(set([cname] + alias_list), key=len, reverse=True)
            for key in all_keys:
                kl = key.lower()
                if len(kl) >= 2 and kl in low:
                    return cname
                if len(kl) == 1:
                    # Single-letter customer like 'q': match standalone letter or surrounded by Chinese/punctuation
                    if re.search(rf"(?:^|[^a-z0-9]){re.escape(kl)}(?:$|[^a-z0-9])", low):
                        return cname

    # If user explicitly typed a brand new short customer name in hint, auto-register & use it
    if raw_hint and len(raw_hint) <= 16 and not any(w in raw_hint for w in ("http", "未指定", "待归属")):
        # Strip common spoken wrappers like "记给" / "客户" / "发给"
        cleaned = re.sub(r"^(?:客户[:：]?|记给|给|这是|归属[:：]?|转给)", "", raw_hint).strip()
        cleaned = re.sub(r"(?:的账|的订单|的单|的货|的)$", "", cleaned).strip()
        if cleaned and len(cleaned) <= 12:
            # Re-check against existing customers after stripping wrappers
            for c in customers:
                if cleaned.lower() == c["name"].lower():
                    return c["name"]
            add_customer(cleaned)
            return cleaned

    return "待归属"


def get_settings() -> dict[str, Any]:
    with _LOCK:
        conn = _connect()
        try:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
            out = dict(DEFAULT_SETTINGS)
            for r in rows:
                try:
                    out[r["key"]] = json.loads(r["value"])
                except Exception:
                    out[r["key"]] = r["value"]
            return out
        finally:
            conn.close()


def update_settings(patch: dict[str, Any]) -> dict[str, Any]:
    allowed = set(DEFAULT_SETTINGS.keys())
    with _LOCK:
        conn = _connect()
        try:
            for k, v in patch.items():
                if k in allowed:
                    conn.execute(
                        "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                        (k, json.dumps(v, ensure_ascii=False)),
                    )
            conn.commit()
        finally:
            conn.close()
    return get_settings()


def find_duplicate_order(order_no: str, items: list[dict[str, Any]]) -> dict[str, Any] | None:
    order_no_clean = (order_no or "").strip()
    with _LOCK:
        conn = _connect()
        try:
            if order_no_clean:
                row = conn.execute(
                    """
                    SELECT b.id, b.created_at, b.customer_tag, b.order_no, b.order_total
                    FROM batches b
                    WHERE b.order_no = ?
                      AND EXISTS (SELECT 1 FROM items i WHERE i.batch_id = b.id AND i.deleted = 0)
                    ORDER BY b.id DESC LIMIT 1
                    """,
                    (order_no_clean,),
                ).fetchone()
                if row:
                    return dict(row)
            if items:
                first = items[0]
                row = conn.execute(
                    """
                    SELECT i.id, i.batch_id, i.created_at, i.customer_tag, i.product_name, i.unit_price, i.quantity, i.order_date
                    FROM items i
                    WHERE i.deleted = 0
                      AND i.product_name = ?
                      AND ABS(i.unit_price - ?) < 0.001
                      AND ABS(i.quantity - ?) < 0.001
                      AND (? = '' OR i.order_date = ?)
                    ORDER BY i.id DESC LIMIT 1
                    """,
                    (
                        str(first.get("product_name") or "").strip(),
                        float(first.get("unit_price") or 0),
                        float(first.get("quantity") or 0),
                        str(first.get("order_date") or "").strip(),
                        str(first.get("order_date") or "").strip(),
                    ),
                ).fetchone()
                if row:
                    return dict(row)
            return None
        finally:
            conn.close()


def create_batch_with_items(
    *,
    source: str,
    customer_tag: str,
    extracted: dict[str, Any],
    voucher_files: list[dict[str, str]],
    report_text: str,
) -> dict[str, Any]:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ctag = (customer_tag or "待归属").strip() or "待归属"
    with _LOCK:
        conn = _connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO batches (
                    created_at, source, customer_tag, order_date, order_no, customer_name, warehouse,
                    order_total, transfer_amount, transfer_account, transfer_channel,
                    transfer_time, match_status, match_note, report_text,
                    wps_synced, wps_sync_msg, raw_ai_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, '', ?)
                """,
                (
                    now_str,
                    source or "pwa",
                    ctag,
                    str(extracted.get("order_date") or ""),
                    str(extracted.get("order_no") or ""),
                    str(extracted.get("customer_name") or ""),
                    str(extracted.get("warehouse") or ""),
                    float(extracted.get("order_total") or 0),
                    extracted.get("transfer_amount"),
                    str(extracted.get("transfer_account") or ""),
                    str(extracted.get("transfer_channel") or ""),
                    str(extracted.get("transfer_time") or ""),
                    str(extracted.get("match_status") or "order_only"),
                    str(extracted.get("match_note") or ""),
                    report_text,
                    json.dumps(extracted, ensure_ascii=False),
                ),
            )
            batch_id = int(cur.lastrowid)

            created_items: list[dict[str, Any]] = []
            for it in (extracted.get("items") or []):
                price = float(it.get("unit_price") or 0)
                qty = float(it.get("quantity") or 0)
                lt = round(price * qty, 2) if (price > 0 and qty > 0) else round(float(it.get("amount") or 0), 2)
                c2 = conn.execute(
                    """
                    INSERT INTO items (
                        batch_id, created_at, customer_tag, order_date, order_no,
                        product_name, unit_price, quantity, unit, box_spec,
                        line_total, is_baseline, note, deleted
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 0)
                    """,
                    (
                        batch_id,
                        now_str,
                        ctag,
                        str(extracted.get("order_date") or ""),
                        str(extracted.get("order_no") or ""),
                        str(it.get("product_name") or "未命名货品").strip(),
                        price,
                        qty,
                        str(it.get("unit") or ""),
                        str(it.get("box_spec") or ""),
                        lt,
                        str(it.get("note") or ""),
                    ),
                )
                created_items.append(
                    {
                        "id": int(c2.lastrowid),
                        "batch_id": batch_id,
                        "created_at": now_str,
                        "customer_tag": ctag,
                        "order_date": str(extracted.get("order_date") or ""),
                        "order_no": str(extracted.get("order_no") or ""),
                        "product_name": str(it.get("product_name") or "未命名货品").strip(),
                        "unit_price": price,
                        "quantity": qty,
                        "unit": str(it.get("unit") or ""),
                        "box_spec": str(it.get("box_spec") or ""),
                        "line_total": lt,
                        "note": str(it.get("note") or ""),
                    }
                )

            saved_vouchers: list[dict[str, Any]] = []
            for vf in voucher_files:
                c3 = conn.execute(
                    """
                    INSERT INTO vouchers (batch_id, doc_type, filename, original_name, mime_type, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        batch_id,
                        str(vf.get("doc_type") or "other"),
                        str(vf["filename"]),
                        str(vf.get("original_name") or ""),
                        str(vf.get("mime_type") or "image/jpeg"),
                        now_str,
                    ),
                )
                saved_vouchers.append(
                    {
                        "id": int(c3.lastrowid),
                        "batch_id": batch_id,
                        "doc_type": str(vf.get("doc_type") or "other"),
                        "filename": str(vf["filename"]),
                        "original_name": str(vf.get("original_name") or ""),
                        "mime_type": str(vf.get("mime_type") or "image/jpeg"),
                        "created_at": now_str,
                    }
                )

            conn.commit()
            batch_row = dict(conn.execute("SELECT * FROM batches WHERE id = ?", (batch_id,)).fetchone())
            batch_row["items"] = created_items
            batch_row["vouchers"] = saved_vouchers
            return batch_row
        finally:
            conn.close()


def update_batch_wps_status(batch_id: int, synced: bool, msg: str, report_text: str | None = None) -> None:
    with _LOCK:
        conn = _connect()
        try:
            if report_text is not None:
                conn.execute(
                    "UPDATE batches SET wps_synced = ?, wps_sync_msg = ?, report_text = ? WHERE id = ?",
                    (1 if synced else 0, msg[:500], report_text, batch_id),
                )
            else:
                conn.execute(
                    "UPDATE batches SET wps_synced = ?, wps_sync_msg = ? WHERE id = ?",
                    (1 if synced else 0, msg[:500], batch_id),
                )
            conn.commit()
        finally:
            conn.close()


def mark_all_batches_wps_synced(msg: str) -> None:
    with _LOCK:
        conn = _connect()
        try:
            conn.execute("UPDATE batches SET wps_synced = 1, wps_sync_msg = ?", (msg[:500],))
            conn.commit()
        finally:
            conn.close()


def add_manual_item(
    *,
    customer_tag: str = "邦哥",
    product_name: str,
    unit_price: float,
    quantity: float,
    unit: str = "",
    order_date: str = "",
    order_no: str = "",
    note: str = "",
) -> dict[str, Any]:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lt = round(float(unit_price) * float(quantity), 2)
    ctag = resolve_customer_tag(customer_tag) if customer_tag else "待归属"
    with _LOCK:
        conn = _connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO items (
                    batch_id, created_at, customer_tag, order_date, order_no,
                    product_name, unit_price, quantity, unit, box_spec,
                    line_total, is_baseline, note, deleted
                ) VALUES (NULL, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, 0, ?, 0)
                """,
                (
                    now_str,
                    ctag,
                    order_date or datetime.now().strftime("%Y-%m-%d"),
                    order_no,
                    product_name.strip(),
                    float(unit_price),
                    float(quantity),
                    unit,
                    lt,
                    note,
                ),
            )
            item_id = int(cur.lastrowid)
            conn.commit()
            return dict(conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone())
        finally:
            conn.close()


def update_item(item_id: int, patch: dict[str, Any]) -> dict[str, Any] | None:
    with _LOCK:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM items WHERE id = ? AND deleted = 0", (item_id,)).fetchone()
            if not row:
                return None
            cur = dict(row)
            name = str(patch.get("product_name", cur["product_name"])).strip() or cur["product_name"]
            price = float(patch.get("unit_price", cur["unit_price"]))
            qty = float(patch.get("quantity", cur["quantity"]))
            unit = str(patch.get("unit", cur["unit"]) or "")
            note = str(patch.get("note", cur["note"]) or "")
            order_date = str(patch.get("order_date", cur["order_date"]) or "")
            order_no = str(patch.get("order_no", cur["order_no"]) or "")
            ctag = str(patch.get("customer_tag", cur.get("customer_tag") or "待归属")).strip() or "待归属"
            lt = round(price * qty, 2)
            conn.execute(
                """
                UPDATE items
                SET customer_tag = ?, product_name = ?, unit_price = ?, quantity = ?, unit = ?,
                    line_total = ?, note = ?, order_date = ?, order_no = ?
                WHERE id = ?
                """,
                (ctag, name, price, qty, unit, lt, note, order_date, order_no, item_id),
            )
            if cur.get("batch_id") and "customer_tag" in patch:
                conn.execute("UPDATE batches SET customer_tag = ? WHERE id = ?", (ctag, cur["batch_id"]))
            conn.commit()
            return dict(conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone())
        finally:
            conn.close()


def delete_item(item_id: int) -> bool:
    with _LOCK:
        conn = _connect()
        try:
            cur = conn.execute("UPDATE items SET deleted = 1 WHERE id = ? AND deleted = 0", (item_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def get_ledger_snapshot(customer_filter: str | None = None) -> dict[str, Any]:
    c_filter = (customer_filter or "").strip()
    if c_filter in ("", "all", "全部"):
        c_filter = ""

    with _LOCK:
        conn = _connect()
        try:
            customers = [
                dict(r)
                for r in conn.execute(
                    "SELECT id, name, aliases, color, sort_order FROM customers ORDER BY sort_order ASC, id ASC"
                ).fetchall()
            ]
            item_rows = conn.execute(
                """
                SELECT i.*,
                       b.customer_name,
                       b.transfer_amount,
                       b.transfer_account,
                       b.transfer_channel,
                       b.match_status,
                       b.match_note,
                       b.wps_synced,
                       b.wps_sync_msg,
                       b.source
                FROM items i
                LEFT JOIN batches b ON i.batch_id = b.id
                WHERE i.deleted = 0
                ORDER BY i.id ASC
                """
            ).fetchall()
            all_items = [dict(r) for r in item_rows]

            batch_rows = conn.execute("SELECT * FROM batches ORDER BY id DESC LIMIT 150").fetchall()
            all_batches = [dict(r) for r in batch_rows]

            voucher_rows = conn.execute("SELECT * FROM vouchers ORDER BY id ASC").fetchall()
            vouchers_by_batch: dict[int, list[dict[str, Any]]] = {}
            for vr in voucher_rows:
                d = dict(vr)
                vouchers_by_batch.setdefault(int(d["batch_id"]), []).append(d)

            for b in all_batches:
                b["vouchers"] = vouchers_by_batch.get(int(b["id"]), [])
            for it in all_items:
                bid = it.get("batch_id")
                it["vouchers"] = vouchers_by_batch.get(int(bid), []) if bid else []

            # Per-customer rollup across ALL active items
            by_customer_map: dict[str, dict[str, Any]] = {}
            for c in customers:
                by_customer_map[c["name"]] = {
                    "name": c["name"],
                    "color": c["color"],
                    "item_count": 0,
                    "total_quantity": 0.0,
                    "grand_total": 0.0,
                }
            for it in all_items:
                tag = str(it.get("customer_tag") or "待归属")
                if tag not in by_customer_map:
                    by_customer_map[tag] = {
                        "name": tag,
                        "color": "#64748b",
                        "item_count": 0,
                        "total_quantity": 0.0,
                        "grand_total": 0.0,
                    }
                by_customer_map[tag]["item_count"] += 1
                by_customer_map[tag]["total_quantity"] = round(by_customer_map[tag]["total_quantity"] + float(it["quantity"] or 0), 2)
                by_customer_map[tag]["grand_total"] = round(by_customer_map[tag]["grand_total"] + float(it["line_total"] or 0), 2)

            items = [it for it in all_items if (not c_filter or it.get("customer_tag") == c_filter)]
            batches = [b for b in all_batches if (not c_filter or b.get("customer_tag") == c_filter)]

            grand_total = round(sum(float(x["line_total"] or 0) for x in items), 2)
            total_qty = round(sum(float(x["quantity"] or 0) for x in items), 2)
            matched_batches = sum(1 for b in batches if b.get("match_status") == "matched")
            all_grand_total = round(sum(float(x["line_total"] or 0) for x in all_items), 2)

            return {
                "customers": customers,
                "customer_summaries": list(by_customer_map.values()),
                "active_customer": c_filter or "全部",
                "items": items,
                "batches": batches,
                "summary": {
                    "item_count": len(items),
                    "batch_count": len(batches),
                    "matched_batches": matched_batches,
                    "total_quantity": total_qty,
                    "grand_total": grand_total,
                    "all_grand_total": all_grand_total,
                    "all_item_count": len(all_items),
                },
                "settings": get_settings(),
            }
        finally:
            conn.close()
