#!/usr/bin/env python3
"""
WF31C: Daily Creator Offline Sample Dispatch Sheet & Commitment Tracker
(每日达人线下寄样发货表 · 自动捕获 Zalo 地址 + 一键生成平阳仓发货 Excel/CSV).

Outputs (always updated atomically):
  - `config/zalo_offline_sample_dispatch.json` (structured source of truth)
  - `tri_agent_hub/shared_files/每日达人线下寄样发货表_latest.xlsx` (2-sheet styled workbook for Binh Duong warehouse)
  - `tri_agent_hub/shared_files/每日达人线下寄样发货表_YYYYMMDD.xlsx` (daily archive)
  - `tri_agent_hub/shared_files/每日达人线下寄样发货表_latest.csv` (UTF-8 BOM CSV for instant copy/import)
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sqlite3
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

ROOT = Path(__file__).resolve().parent.parent
VN_TZ = timezone(timedelta(hours=7))

DISPATCH_JSON = ROOT / "config" / "zalo_offline_sample_dispatch.json"
COMMITMENTS_JSON = ROOT / "config" / "zalo_vip_commitments.json"
CRM_DB = ROOT / "config" / "koc_zalo_crm.db"
SHARED_DIR = ROOT / "tri_agent_hub" / "shared_files"


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")


def _today_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d")


def _extract_vn_phone(txt: str) -> str:
    m = re.search(r"(?:\+?84|0)(?:3|5|7|8|9)[\s.\-]?\d{3}[\s.\-]?\d{2,3}[\s.\-]?\d{2,3}", txt or "")
    if not m:
        return ""
    dig = re.sub(r"[^\d]", "", m.group(0))
    if dig.startswith("84") and len(dig) >= 10:
        dig = "0" + dig[2:]
    return dig[:11]


def _guess_products_from_text(txt: str) -> str:
    low = (txt or "").lower()
    picks: list[str] = []
    if any(k in low for k in ("khăn", "lưới", "rửa chén", "rửa bát", "洗碗")):
        picks.append("不沾油钢丝洗碗布 10片装 (Khăn lưới bạc 1 lớp ×1)")
    if any(k in low for k in ("dao", "lông mày", "tỉa", "修眉")):
        picks.append("淡紫色双头修眉刀 (Dao tỉa lông mày 2 đầu ×1)")
    if any(k in low for k in ("laptop", "giá đỡ", "支架")):
        picks.append("7mm迷你折叠笔记本支架 (Giá đỡ laptop 7mm ×1)")
    if any(k in low for k in ("bọt biển", "rửa mặt", "洗脸")):
        picks.append("椭圆带手带洗脸扑 (Bông rửa mặt oval ×1)")
    if any(k in low for k in ("mút", "cặn", "kính", "魔力擦")):
        picks.append("浴室玻璃水垢魔力擦 V4 (Mút nhám tẩy cặn kính ×1)")
    return " + ".join(picks) if picks else "待确认具体型号（家居/美妆现货任选 1–2 款）"


def load_dispatch_ledger() -> dict:
    if DISPATCH_JSON.exists():
        try:
            d = json.loads(DISPATCH_JSON.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                d.setdefault("orders", [])
                return d
        except Exception:
            pass
    return {"updated_at_vn": _now_vn(), "orders": []}


def save_dispatch_ledger(data: dict) -> None:
    data["updated_at_vn"] = _now_vn()
    DISPATCH_JSON.parent.mkdir(parents=True, exist_ok=True)
    DISPATCH_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def upsert_offline_sample_order(
    zalo_name: str,
    handle: str = "",
    raw_address_text: str = "",
    products_detail: str = "",
    recipient_name: str = "",
    phone: str = "",
    address_vi: str = "",
    status: str = "待老板确认",
    note: str = "",
    date_vn: str = "",
) -> dict:
    """Add or update an offline sample dispatch order cleanly (deduped by date + phone/handle)."""
    data = load_dispatch_ledger()
    orders: list[dict] = data.setdefault("orders", [])
    hl = (handle or "").lstrip("@").strip().lower()
    eff_phone = phone.strip() or _extract_vn_phone(raw_address_text)
    eff_addr = address_vi.strip() or raw_address_text.strip()
    eff_prods = products_detail.strip() or _guess_products_from_text(raw_address_text)
    eff_date = date_vn.strip() or _today_vn()

    # Enrich tier & 30d GMV from koc_zalo_crm.db
    tier_gmv = ""
    if CRM_DB.exists():
        try:
            conn = sqlite3.connect(str(CRM_DB))
            row = None
            if hl:
                row = conn.execute(
                    "SELECT tier, gmv_vnd, followers FROM creators WHERE handle_lower=? LIMIT 1", (hl,)
                ).fetchone()
            if not row and zalo_name:
                row = conn.execute(
                    "SELECT tier, gmv_vnd, followers FROM creators WHERE lower(nick)=? OR lower(handle)=? ORDER BY gmv_vnd DESC LIMIT 1",
                    (zalo_name.lower(), zalo_name.lower()),
                ).fetchone()
            conn.close()
            if row:
                t, gmv, fans = row[0] or "?", int(row[1] or 0), int(row[2] or 0)
                tier_gmv = f"{t}级 | GMV {gmv:,}₫ | 粉 {fans:,}"
        except Exception:
            pass

    for o in orders:
        same_person = (hl and o.get("handle_lower") == hl) or (eff_phone and o.get("phone") == eff_phone)
        if same_person and o.get("date_vn") == eff_date:
            if eff_addr:
                o["address_vi"] = eff_addr
            if eff_phone:
                o["phone"] = eff_phone
            if products_detail:
                o["products_detail"] = eff_prods
            if tier_gmv and not o.get("tier_gmv"):
                o["tier_gmv"] = tier_gmv
            if status:
                o["status"] = status
            if note:
                o["note"] = note
            o["updated_at_vn"] = _now_vn()
            save_dispatch_ledger(data)
            return o

    seq = len(orders) + 1
    rec = {
        "order_no": f"OS-{eff_date.replace('-', '')}-{seq:03d}",
        "date_vn": eff_date,
        "status": status,
        "zalo_name": zalo_name.strip(),
        "handle": handle.lstrip("@").strip() if handle else "",
        "handle_lower": hl,
        "tier_gmv": tier_gmv or "待核验",
        "products_detail": eff_prods,
        "recipient_name": (recipient_name or zalo_name).strip(),
        "phone": eff_phone,
        "address_vi": eff_addr,
        "note": note.strip(),
        "tracking_no": "",
        "created_at_vn": _now_vn(),
        "updated_at_vn": _now_vn(),
    }
    orders.append(rec)
    save_dispatch_ledger(data)
    return rec


def export_dispatch_workbook() -> dict:
    """Export styled Excel (.xlsx) + daily archive + UTF-8 BOM CSV for Binh Duong warehouse."""
    data = load_dispatch_ledger()
    orders = data.get("orders") or []
    commitments = []
    if COMMITMENTS_JSON.exists():
        try:
            commitments = (json.loads(COMMITMENTS_JSON.read_text(encoding="utf-8")).get("items") or [])
        except Exception:
            pass

    SHARED_DIR.mkdir(parents=True, exist_ok=True)
    today_tag = _today_vn().replace("-", "")
    xlsx_latest = SHARED_DIR / "每日达人线下寄样发货表_latest.xlsx"
    xlsx_dated = SHARED_DIR / f"每日达人线下寄样发货表_{today_tag}.xlsx"
    csv_latest = SHARED_DIR / "每日达人线下寄样发货表_latest.csv"

    wb = openpyxl.Workbook()

    # ── Sheet 1: 每日线下寄样发货单 ──
    ws = wb.active
    ws.title = "每日线下寄样发货单"
    headers = [
        "登记日期(VN)",
        "寄样单号",
        "发货状态",
        "达人Zalo名",
        "TikTok ID",
        "等级 / 30天GMV",
        "需寄出产品明细(含规格数量)",
        "收件人",
        "收件电话(SĐT)",
        "越南详细收件地址(直接发快递)",
        "备注 / 履约说明",
        "快递单号(仓管填)",
    ]
    ws.append(headers)

    hdr_fill = PatternFill("solid", fgColor="0F4C5C")
    hdr_font = Font(name="Microsoft YaHei", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Microsoft YaHei", size=10, color="1F2937")
    thin = Side(style="thin", color="D1D5DB")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for col_i in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_i)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
    ws.row_dimensions[1].height = 28

    status_fills = {
        "已批待发货": PatternFill("solid", fgColor="D1FAE5"),
        "待老板确认": PatternFill("solid", fgColor="FEF3C7"),
        "已发货": PatternFill("solid", fgColor="E5E7EB"),
    }

    for r_idx, o in enumerate(orders, 2):
        row_vals = [
            o.get("date_vn", ""),
            o.get("order_no", ""),
            o.get("status", ""),
            o.get("zalo_name", ""),
            f"@{o['handle']}" if o.get("handle") else "",
            o.get("tier_gmv", ""),
            o.get("products_detail", ""),
            o.get("recipient_name", ""),
            o.get("phone", ""),
            o.get("address_vi", ""),
            o.get("note", ""),
            o.get("tracking_no", ""),
        ]
        ws.append(row_vals)
        ws.row_dimensions[r_idx].height = 42
        for col_i in range(1, len(headers) + 1):
            c = ws.cell(row=r_idx, column=col_i)
            c.font = body_font
            c.border = border
            c.alignment = Alignment(
                horizontal="center" if col_i in (1, 2, 3, 8, 9, 12) else "left",
                vertical="center",
                wrap_text=True,
            )
            if col_i == 3 and o.get("status") in status_fills:
                c.fill = status_fills[o["status"]]
                c.font = Font(name="Microsoft YaHei", size=10, bold=True, color="111827")

    col_widths = [13, 18, 13, 15, 18, 28, 42, 13, 15, 44, 34, 18]
    for i, w in enumerate(col_widths, 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    ws.freeze_panes = "A2"

    # ── Sheet 2: Zalo直链与承诺追踪 ──
    ws2 = wb.create_sheet(title="Zalo挂车与承诺追踪")
    h2 = ["编号", "承诺类型", "状态", "达人Zalo名", "TikTok ID", "承诺详情", "创建时间(VN)", "更新/兑现时间(VN)"]
    ws2.append(h2)
    for col_i in range(1, len(h2) + 1):
        c = ws2.cell(row=1, column=col_i)
        c.fill = PatternFill("solid", fgColor="1E3A8A")
        c.font = hdr_font
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = border
    ws2.row_dimensions[1].height = 26

    for r_idx, it in enumerate(commitments, 2):
        ws2.append([
            it.get("id", ""),
            it.get("type", ""),
            it.get("status", ""),
            it.get("zalo_name", ""),
            f"@{it['handle']}" if it.get("handle") else "",
            it.get("detail", ""),
            it.get("created_at_vn", ""),
            it.get("fulfilled_at_vn") or it.get("updated_at_vn", ""),
        ])
        ws2.row_dimensions[r_idx].height = 34
        for col_i in range(1, len(h2) + 1):
            c = ws2.cell(row=r_idx, column=col_i)
            c.font = body_font
            c.border = border
            c.alignment = Alignment(horizontal="center" if col_i in (1, 2, 3) else "left", vertical="center", wrap_text=True)
    for i, w in enumerate([26, 22, 24, 15, 18, 56, 22, 22], 1):
        ws2.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    ws2.freeze_panes = "A2"

    wb.save(xlsx_latest)
    wb.save(xlsx_dated)

    # Also write UTF-8 BOM CSV for instant copy/paste into shipper tools
    with csv_latest.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(headers)
        for o in orders:
            w.writerow([
                o.get("date_vn", ""),
                o.get("order_no", ""),
                o.get("status", ""),
                o.get("zalo_name", ""),
                f"@{o['handle']}" if o.get("handle") else "",
                o.get("tier_gmv", ""),
                o.get("products_detail", ""),
                o.get("recipient_name", ""),
                o.get("phone", ""),
                o.get("address_vi", ""),
                o.get("note", ""),
                o.get("tracking_no", ""),
            ])

    return {
        "ok": True,
        "orders_count": len(orders),
        "commitments_count": len(commitments),
        "xlsx_latest": str(xlsx_latest),
        "xlsx_dated": str(xlsx_dated),
        "csv_latest": str(csv_latest),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="WF31C: Daily Creator Offline Sample Dispatch Exporter")
    ap.add_argument("--seed-today", action="store_true", help="Seed Anh Tú (@builuuanhtu.vn) if ledger is empty")
    args = ap.parse_args()

    if args.seed_today:
        upsert_offline_sample_order(
            zalo_name="Anh Tú",
            handle="builuuanhtu.vn",
            products_detail="不沾油钢丝洗碗布 10片装 ×1 + 7mm迷你折叠笔记本支架 ×1（可选附赠：浴室玻璃水垢魔力擦 V4 ×1 凑单包）",
            recipient_name="Anh Tú",
            phone="0353554873",
            address_vi="Mẫu giáo như ý, 63/5A đường Bà Điểm 5, xã Bà Điểm, TP.HCM",
            status="已批待发货",
            note="12/15 老板确认履约：S级家居达人(30天GMV 7,522万₫)，TikTok样品位满走线下寄样；已同步发5大爆品直链至Zalo，发片后开50K探索加热",
            date_vn="2026-12-15",
        )
    res = export_dispatch_workbook()
    print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
