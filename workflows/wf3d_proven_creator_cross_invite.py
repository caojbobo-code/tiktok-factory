#!/usr/bin/env python3
"""
WF3D: Proven/Existing Creator Cross-SKU Re-Inviter & Permanent Multi-Category Creator Asset Workbook.

Breaks the old "1 creator = 1 SKU" restriction:
  1. Audits all 692+ creators in `config/koc_zalo_crm.db` + live GMV Max converting creators (`wf27_live_video_funnel_latest.json`).
  2. Separates:
     - Sheet 1: `1_本店已合作出单老达人_跨品复邀池` (proven/sampled Kim Cat creators mapped to their UNPROMOTED SKUs,
       prioritizing in-warehouse `浴室魔力擦 V4 1739046218178463118` with FREE SAMPLE=ON + 4 core SKUs!)
     - Sheet 2: `2_竞品高销挖角达人库(含Zalo)` (high-GMV S/A creators from 本土店A & competitors with Zalo phones)
     - Sheet 3: `3_FastMoss全类目高销储备库` (multi-category FastMoss high-GMV reserve pool for Monday quota reset & new arrivals)
     - Sheet 4: `4_有Zalo号优先建联总清单` (every creator with a valid Zalo phone sorted by 30d GMV desc)
  3. Saves permanently to:
     - `E:\\TK_Video_Asset_Center\\05_Creator_Assets\\全类目高销达人资产总表_latest.xlsx` (+ dated archive)
     - `tri_agent_hub/shared_files/全类目高销达人资产总表_latest.xlsx`
  4. Optional `--apply-cross-invite`: sends live targeted cross-SKU invitations (WITHOUT the 90-day-uninvited filter!)
     on CDP 9222 to proven creators who haven't been invited to `浴室魔力擦 V4 (1739046218178463118)` yet!
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import sys
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from wf30_koc_zalo_crm import DB_PATH, init_db  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
E_CREATOR_DIR = Path(r"E:\TK_Video_Asset_Center\05_Creator_Assets")
OUT_E_LATEST = E_CREATOR_DIR / "全类目高销达人资产总表_latest.xlsx"
OUT_HUB_LATEST = ROOT / "tri_agent_hub" / "shared_files" / "全类目高销达人资产总表_latest.xlsx"
CROSS_QUEUE_PATH = ROOT / "config" / "wf3d_cross_invite_queue.json"
FUNNEL_PATH = ROOT / "config" / "wf27_live_video_funnel_latest.json"

ALL_5_LIVE_SKUS = [
    ("1739046218178463118", "浴室魔力擦V4(免费样)", "浴室清洁"),
    ("1738679748299097486", "钢丝洗碗布(1层)", "家居厨具"),
    ("1738703397814371726", "淡紫双头修眉刀", "美妆个护"),
    ("1738967337902704014", "7mm笔记本支架", "3C办公"),
    ("1738967422904927630", "椭圆带手带洗脸扑", "美妆个护"),
]


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")


def _infer_category(prods: str, notes: str, src: str) -> str:
    s = f"{prods} {notes} {src}".lower()
    if any(k in s for k in ("1739046218178463118", "魔力擦", "浴室", "水垢", "缝隙")):
        return "浴室清洁"
    if any(k in s for k in ("1738703397814371726", "修眉", "1738967422904927630", "洗脸扑", "美妆", "个护", "beauty", "skincare")):
        return "美妆个护"
    if any(k in s for k in ("1738967337902704014", "支架", "laptop", "3c", "卷尺", "小夜灯", "数码", "电子", "手机")):
        return "3C办公/五金"
    if any(k in s for k in ("1738679748299097486", "洗碗", "抹布", "giomat", "thegioi", "gia dụng", "厨", "家居", "居家", "家电")):
        return "家居厨具"
    return "综合日用"


def _missing_skus(already_str: str) -> list[tuple[str, str]]:
    al = (already_str or "").lower()
    missing = []
    for pid, zh, _cat in ALL_5_LIVE_SKUS:
        hints = [pid]
        if pid == "1739046218178463118":
            hints.extend(["魔力擦", "mút nhám"])
        elif pid == "1738679748299097486":
            hints.extend(["洗碗", "抹布", "khăn lưới"])
        elif pid == "1738703397814371726":
            hints.extend(["修眉", "dao tỉa"])
        elif pid == "1738967337902704014":
            hints.extend(["支架", "laptop"])
        elif pid == "1738967422904927630":
            hints.extend(["洗脸扑", "bọt biển", "oval"])
        if not any(h in al for h in hints):
            missing.append((pid, zh))
    return missing


def build_creator_asset_workbook() -> dict:
    conn = init_db(DB_PATH)
    rows = conn.execute(
        """SELECT handle, nick, tier, gmv_vnd, followers, zalo_phone, products_cooperated,
                  source, zalo_status, notes, updated_at
           FROM creators
           WHERE tier != 'BLACKLIST'
           ORDER BY gmv_vnd DESC, followers DESC"""
    ).fetchall()
    conn.close()

    # Merge any live GMV Max converting accounts from WF27 cache
    live_orders_by_acct: dict[str, dict] = {}
    if FUNNEL_PATH.exists():
        try:
            fd = json.loads(FUNNEL_PATH.read_text(encoding="utf-8"))
            for r in (fd.get("rows") or []):
                if r.get("source_type") == "真人达人" and int(r.get("orders") or 0) > 0:
                    acct_k = str(r.get("account") or "").strip().lower()
                    if acct_k:
                        b = live_orders_by_acct.setdefault(acct_k, {"orders": 0, "gmv": 0, "skus": set()})
                        b["orders"] += int(r.get("orders") or 0)
                        b["gmv"] += int(r.get("gmv_vnd") or 0)
                        b["skus"].add(str(r.get("product_id") or ""))
        except Exception:
            pass

    proven_rows = []
    competitor_rows = []
    fastmoss_rows = []
    zalo_ready_rows = []
    cross_invite_queue = []

    for r in rows:
        handle, nick, tier, gmv, fol, phone, prods, src, zst, notes, upd = r
        gmv = int(gmv or 0)
        fol = int(fol or 0)
        phone = str(phone or "").strip()
        prods = str(prods or "")
        src = str(src or "")
        notes = str(notes or "")
        zst = str(zst or "未建联")
        cat = _infer_category(prods, notes, src)
        missing = _missing_skus(prods + " " + notes)
        next_sku_str = " / ".join(zh for _, zh in missing[:3]) if missing else "全5品已覆盖"

        live_hit = live_orders_by_acct.get((nick or "").strip().lower()) or live_orders_by_acct.get((handle or "").strip().lower())
        live_ord = live_hit["orders"] if live_hit else 0

        rec = {
            "handle": handle,
            "nick": nick or "",
            "category": cat,
            "tier": tier or "B",
            "gmv_vnd": gmv,
            "followers": fol,
            "zalo_phone": phone,
            "zalo_status": zst,
            "products_cooperated": prods,
            "next_cross_skus": next_sku_str,
            "missing_pids": [pid for pid, _ in missing],
            "live_shop_orders": live_ord,
            "source": src,
            "notes": notes[:120],
            "updated_at": str(upd or "")[:16],
        }

        if "kimcat" in src.lower() or live_ord > 0:
            proven_rows.append(rec)
            if missing:
                cross_invite_queue.append(
                    {
                        "handle": handle,
                        "nick": nick or "",
                        "tier": tier or "B",
                        "gmv_vnd": gmv,
                        "live_shop_orders": live_ord,
                        "zalo_phone": phone,
                        "recommend_pid": missing[0][0],
                        "recommend_sku": missing[0][1],
                        "all_missing_pids": [pid for pid, _ in missing],
                    }
                )
        if any(k in src.lower() for k in ("giomat", "thegioi", "poach", "competitor")):
            competitor_rows.append(rec)
        if "fastmoss" in src.lower():
            fastmoss_rows.append(rec)
        if len(phone) >= 9:
            zalo_ready_rows.append(rec)

    proven_rows.sort(key=lambda x: (x["live_shop_orders"], x["gmv_vnd"], len(x["zalo_phone"])), reverse=True)
    cross_invite_queue.sort(key=lambda x: (x["live_shop_orders"], x["gmv_vnd"]), reverse=True)
    CROSS_QUEUE_PATH.write_text(
        json.dumps(
            {
                "generated_at_vn": _now_vn(),
                "total_cross_candidates": len(cross_invite_queue),
                "top_candidates": cross_invite_queue[:200],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    # Build permanent 4-sheet Excel workbook
    wb = openpyxl.Workbook()
    hdr_fill = PatternFill("solid", fgColor="0F172A")
    hdr_font = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="Microsoft YaHei", size=10)
    s_fill = PatternFill("solid", fgColor="DCFCE7")
    a_fill = PatternFill("solid", fgColor="DBEAFE")

    def _fill_sheet(ws, title: str, data: list[dict], cols: list[tuple[str, str, int]]):
        ws.title = title
        for ci, (h, _k, w) in enumerate(cols, 1):
            c = ws.cell(row=1, column=ci, value=h)
            c.fill = hdr_fill
            c.font = hdr_font
            c.alignment = Alignment(horizontal="center", vertical="center")
            ws.column_dimensions[openpyxl.utils.get_column_letter(ci)].width = w
        ws.row_dimensions[1].height = 26
        for ri, d in enumerate(data, 2):
            for ci, (_h, k, _w) in enumerate(cols, 1):
                cell = ws.cell(row=ri, column=ci, value=d.get(k, ""))
                cell.font = body_font
                if k == "tier":
                    if d.get(k) == "S":
                        cell.fill = s_fill
                        cell.font = Font(name="Microsoft YaHei", size=10, bold=True)
                    elif d.get(k) == "A":
                        cell.fill = a_fill
        ws.freeze_panes = "A2"
        last_col = openpyxl.utils.get_column_letter(len(cols))
        ws.auto_filter.ref = f"A1:{last_col}{max(2, len(data) + 1)}"

    cols_proven = [
        ("等级", "tier", 8),
        ("类目", "category", 14),
        ("@TikTok_ID", "handle", 24),
        ("达人昵称", "nick", 22),
        ("本店实盘出单", "live_shop_orders", 13),
        ("30天GMV(₫)", "gmv_vnd", 16),
        ("粉丝数", "followers", 12),
        ("Zalo手机号", "zalo_phone", 15),
        ("Zalo状态", "zalo_status", 16),
        ("已合作/申样商品", "products_cooperated", 26),
        ("建议跨品一键复邀SKU(优先)", "next_cross_skus", 36),
        ("来源", "source", 18),
        ("备注", "notes", 34),
    ]
    _fill_sheet(wb.active, "1_本店老达人跨品复邀池", proven_rows, cols_proven)

    cols_comp = [
        ("等级", "tier", 8),
        ("类目", "category", 14),
        ("@TikTok_ID", "handle", 24),
        ("达人昵称", "nick", 22),
        ("30天GMV(₫)", "gmv_vnd", 16),
        ("粉丝数", "followers", 12),
        ("Zalo手机号", "zalo_phone", 15),
        ("Zalo好友状态", "zalo_status", 16),
        ("竞品历史爆款", "products_cooperated", 28),
        ("建议优先主推SKU", "next_cross_skus", 34),
        ("来源店铺", "source", 20),
        ("备注", "notes", 32),
    ]
    _fill_sheet(wb.create_sheet(), "2_竞品高销挖角达人库", competitor_rows, cols_comp)
    _fill_sheet(wb.create_sheet(), "3_FastMoss全类目储备榜", fastmoss_rows, cols_comp)
    _fill_sheet(wb.create_sheet(), "4_有Zalo号优先建联总表", zalo_ready_rows, cols_comp)

    day_tag = datetime.now(VN_TZ).strftime("%Y%m%d")
    saved = []
    for p in (OUT_E_LATEST, E_CREATOR_DIR / f"全类目高销达人资产总表_{day_tag}.xlsx", OUT_HUB_LATEST):
        p.parent.mkdir(parents=True, exist_ok=True)
        wb.save(str(p))
        saved.append(str(p))

    res = {
        "ok": True,
        "generated_at_vn": _now_vn(),
        "total_active_creators": len(rows),
        "proven_kimcat_cross_pool": len(proven_rows),
        "cross_invite_ready_queue": len(cross_invite_queue),
        "competitor_poach_pool": len(competitor_rows),
        "fastmoss_reserve_pool": len(fastmoss_rows),
        "zalo_phone_ready_total": len(zalo_ready_rows),
        "excel_paths": saved,
    }
    print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description="WF3D: Proven Creator Cross-SKU Asset Builder")
    ap.add_argument("--export-only", action="store_true", default=True)
    args = ap.parse_args()
    build_creator_asset_workbook()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
