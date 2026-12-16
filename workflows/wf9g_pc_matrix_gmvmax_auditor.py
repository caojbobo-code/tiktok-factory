#!/usr/bin/env python3
"""WF9G: Pure Product-Card Matrix 7-Link GMV Max Race Auditor (Read-Only, CDP 9222).

Reads `config/product_card_only_test.json` and live GMV Max campaigns via `wf12_gmvmax_tuner.read_campaigns`,
computes each pure product-card link's age, spend, orders, ROI, and 72h race verdict
(`NEEDS_CAMPAIGN` / `STALLED_LOWER_ROI` / `SCALE_UP_30PCT` / `KILL_72H_FAIL` / `LEARNING_HOLD` / `PAUSED`),
and saves `config/wf9g_pc_matrix_audit_latest.json`.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser  # noqa: E402
import wf12_gmvmax_tuner as wf12  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
PC_CFG_PATH = ROOT / "config" / "product_card_only_test.json"
OUT_PATH = ROOT / "config" / "wf9g_pc_matrix_audit_latest.json"

SLUG_NAME_HINTS = {
    "pc_v4_laptop_stand": ["纯商品卡测试_电脑支架"],
    "pc_v4_dishcloth": ["纯商品卡测试_洗碗布"],
    "pc_v4_eyebrow_razor": ["纯商品卡测试_修眉刀"],
    "pc_v4_face_sponge": ["纯商品卡测试_洗脸扑"],
    "pc_v5_magic_eraser_b": ["纯商品卡V5_魔力擦B", "魔力擦B"],
    "pc_v5_magic_eraser_c": ["纯商品卡V5_魔力擦C", "魔力擦C"],
    "pc_v5_laptop_stand_c": ["纯商品卡V5_支架C", "支架C"],
}


def _age_hours(published_at_vn: str) -> float:
    s = (published_at_vn or "").strip()[:19]
    if not s:
        return 0.0
    try:
        dt = datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=VN_TZ)
        return round(max(0.0, (datetime.now(VN_TZ) - dt).total_seconds() / 3600.0), 1)
    except Exception:
        return 0.0


def _match_campaign(slug: str, listing: dict, campaigns: list[dict]) -> dict | None:
    explicit = str(listing.get("gmvmax_campaign_name") or "").strip()
    hints = [explicit] if explicit else []
    hints.extend(SLUG_NAME_HINTS.get(slug, []))
    pid = str(listing.get("new_product_id") or "")
    for c in campaigns:
        nm = str(c.get("name") or "")
        if any(h and h in nm for h in hints) or (pid and pid in nm):
            return c
    return None


def _verdict(age_h: float, camp: dict | None) -> tuple[str, str]:
    if camp is None:
        return "NEEDS_CAMPAIGN", "尚未建纯商品卡 GMV Max 计划，建议立建 100K/ROI2.0"
    st = str(camp.get("status") or "")
    if "暂停" in st:
        return "PAUSED", "计划已暂停，按72h赛马复盘决定重启或换新链"
    cost = float(camp.get("cost") or 0)
    t_cost = float(camp.get("today_cost") or 0)
    t_orders = int(camp.get("today_orders") or 0)
    t_roi = float(camp.get("today_roi") or 0)
    roi_tgt = float(camp.get("roi_target") or 0)
    if t_orders >= 2 and t_roi >= 2.2 and t_cost >= 50000:
        return "SCALE_UP_30PCT", f"今日放量胜出 ({t_orders}单 / ROI {t_roi:.2f})，可加预算 +30%"
    if age_h >= 72.0 and cost >= 150000 and t_orders == 0 and t_roi < 1.0:
        return "KILL_72H_FAIL", f"满72h消耗 {cost:,.0f}₫ 无起量，建议停掉换主图"
    if age_h >= 18.0 and cost < 20000 and roi_tgt > 2.0:
        return "STALLED_LOWER_ROI", f"冷启动未起量 (累耗 {cost:,.0f}₫)，建议 ROI 目标从 {roi_tgt} 下调至 2.0"
    return "LEARNING_HOLD", f"冷启动观察中 (已上线 {age_h:.0f}h / 累耗 {cost:,.0f}₫ / 今日 {t_orders}单)"


def main() -> int:
    ap = argparse.ArgumentParser(description="WF9G: Pure Product-Card 7-Link GMV Max Race Auditor")
    ap.add_argument("--cdp-port", type=int, default=9222)
    args = ap.parse_args()

    pc_cfg = json.loads(PC_CFG_PATH.read_text(encoding="utf-8"))
    listings = pc_cfg.get("listings") or {}

    with acquire_cdp_lock("WF9G_AUDIT", wait_timeout_s=180, port=args.cdp_port):
        ensure_cdp_browser(port=args.cdp_port, sync_from_port=9223)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{args.cdp_port}", timeout=20000)
            ctx = br.contexts[0]
            page = ctx.new_page()
            try:
                campaigns = wf12.read_campaigns(page)
            finally:
                page.close()

    rows = []
    for slug, info in listings.items():
        age_h = _age_hours(info.get("published_at_vn", ""))
        camp = _match_campaign(slug, info, campaigns)
        verdict, note = _verdict(age_h, camp)
        rows.append(
            {
                "slug": slug,
                "product_id": info.get("new_product_id"),
                "source_product_id": info.get("source_product_id"),
                "age_hours": age_h,
                "campaign_name": camp.get("name") if camp else None,
                "status": camp.get("status") if camp else "NONE",
                "budget_vnd": camp.get("budget") if camp else 0,
                "roi_target": camp.get("roi_target") if camp else None,
                "total_cost_vnd": camp.get("cost") if camp else 0,
                "today_cost_vnd": camp.get("today_cost") if camp else 0,
                "today_orders": camp.get("today_orders") if camp else 0,
                "today_gmv_vnd": camp.get("today_gmv") if camp else 0,
                "today_roi": camp.get("today_roi") if camp else 0.0,
                "verdict": verdict,
                "note": note,
            }
        )

    out = {
        "audited_at_vn": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)"),
        "total_links": len(rows),
        "ad_balance_vnd": campaigns[0].get("ad_balance_vnd") if campaigns else None,
        "summary_counts": {
            v: sum(1 for r in rows if r["verdict"] == v)
            for v in sorted({r["verdict"] for r in rows})
        },
        "links": rows,
    }
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
