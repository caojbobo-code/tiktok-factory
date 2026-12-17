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
import codex_isolation_guard as codex_guard  # noqa: E402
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
        if codex_guard.is_codex_protected(nm)[0]:
            continue
        if any(h and h in nm for h in hints) or (pid and pid in nm):
            return c
    return None


def _verdict(age_h: float, camp: dict | None) -> tuple[str, str]:
    """2026-12-17 本土店A核心玩法统计纪律版：
    - 严禁凭单日 / 1小时 / 低花费(<500K₫或<20单)噪音下结论或恐慌砍计划；
    - 冷启期给满 10-14 天 (240-336h) 观察窗；
    - 跑不过主链的老副链不直接关停，优先转「高 ROI 5.0-7.0 抽脂模式」白捡高利商品卡复购！
    """
    if camp is None:
        return "NEEDS_CAMPAIGN", "尚未建纯商品卡 GMV Max 计划，建议立建 100K/ROI2.2"
    st = str(camp.get("status") or "")
    if "暂停" in st:
        return "PAUSED", "计划已暂停，按14天完整周期复盘决定重启或转高ROI抽脂"
    cost_raw = camp.get("cost")
    orders_raw = camp.get("orders") if camp.get("orders") is not None else camp.get("sku_orders")
    roi_raw = camp.get("roi")
    if cost_raw is None or orders_raw is None:
        return "DATA_INCOMPLETE_HOLD", "窗口期总消耗或总订单缺失(未强行按0处理)，待核实采集数据后再评"
    cost_7d = float(cost_raw)
    orders_7d = int(orders_raw)
    roi_7d = float(roi_raw) if roi_raw is not None else 0.0
    t_orders = camp.get("today_orders")
    t_orders_str = "待核" if t_orders is None else f"{int(t_orders)}单"
    # 1. 仅当7天样本充足 (>=500K₫ 且 >=20单) 才做放量或转抽脂判定
    if cost_7d >= 500000 and orders_7d >= 20:
        if roi_7d >= 2.5:
            return "SCALE_UP_STEP", f"7天样本达标放量 ({orders_7d}单 / 花{cost_7d:,.0f}₫ / ROI {roi_7d:.2f})，可阶梯加预算"
        if age_h >= 240.0 and roi_7d < 1.5:
            return "SWITCH_SKIM_ROI5", f"满10天且7天样本足({orders_7d}单/花{cost_7d:,.0f}₫/ROI {roi_7d:.2f})，建议改高ROI 5.0-7.0 抽脂保利润"
    # 2. 冷启保护窗 (<14天 或 <500K₫)：绝不听风就是雨乱砍！
    if age_h < 336.0:
        return "LEARNING_HOLD_14D", (
            f"冷启保护窗内(上线{age_h/24:.1f}天 / 窗口累耗{cost_7d:,.0f}₫ / 窗口{orders_7d}单 / 今日{t_orders_str}【低样本仅供参考】)，"
            f"保持观察，严禁恐慌调参"
        )
    # 3. 满14天仍几乎0消耗/0单 -> 保持高ROI抽脂或换主图
    if cost_7d < 100000 and orders_7d < 5:
        return "SWITCH_SKIM_OR_RETEST", f"满14天未起量(7天花{cost_7d:,.0f}₫ / {orders_7d}单)，建议设ROI 5.0 抽脂或换新主图赛马"
    return "OBSERVING_7D_WINDOW", f"稳态观察中(上线{age_h/24:.1f}天 / 7天花{cost_7d:,.0f}₫ / {orders_7d}单 / ROI {roi_7d:.2f})"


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
                "total_cost_vnd": camp.get("cost") if camp else None,
                "total_orders": (camp.get("orders") if camp.get("orders") is not None else camp.get("sku_orders")) if camp else None,
                "total_roi": camp.get("roi") if camp else None,
                "today_cost_vnd": camp.get("today_cost") if camp else None,
                "today_orders": camp.get("today_orders") if camp else None,
                "today_gmv_vnd": camp.get("today_gmv") if camp else None,
                "today_roi": camp.get("today_roi") if camp else None,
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
