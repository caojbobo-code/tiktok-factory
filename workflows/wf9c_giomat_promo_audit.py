#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WF9C — Gió Mát 7K-Order Store Promotion Stack & Voucher Xtra Auditor / Deployer (CDP 9222).

Ownership: Window B (`WF9` pricing & promotions).
Audits Kim Cát Tâm Điện against the empirically verified Gió Mát Liệu Lượng 4-layer stack:
  1. Voucher Xtra Program / Plus enrollment status (`营销 -> 计划`)
  2. Active 50% permanent slash-price `商品折扣`
  3. Active `多买多优惠` (Hero 满2件减3% + Store-wide 满2件减1%)
  4. Active `评价优惠券` (2% no-threshold repeat coupon)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser

OUT_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\79917fde-25ef-4bfe-b842-a1bf75f9e863\scratch")


def audit_shop(cdp_port: int = 9222) -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    report: dict = {"shop": "Kim Cát Tâm Điện", "checked_at": time.strftime("%Y-%m-%d %H:%M:%S")}
    with acquire_cdp_lock("wf9c_giomat_audit", wait_timeout_s=150, port=cdp_port):
        if cdp_port == 9222:
            ensure_cdp_browser(port=9222, sync_from_port=9223)
        with sync_playwright() as p:
            b = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}")
            ctx = b.contexts[0]
            pg = ctx.new_page()
            try:
                # 1. Check Available Programs (wait up to 12s for Voucher Xtra card to load!)
                pg.goto("https://seller-vn.tiktok.com/promotion/program?shop_region=VN", wait_until="domcontentloaded", timeout=30000)
                for _ in range(12):
                    txt = pg.inner_text("body")
                    if "Voucher Xtra" in txt or "Semi Accelerated" in txt or "组合计划" in txt:
                        break
                    pg.wait_for_timeout(1000)
                pg.screenshot(path=str(OUT_DIR / "wf9c_programs_available.png"))
                avail_txt = pg.inner_text("body")
                report["voucher_xtra_available"] = ("Voucher Xtra" in avail_txt)
                report["programs_available_snippet"] = avail_txt[180:1600]

                # 2. Check My Programs
                if pg.get_by_text("我的计划").count():
                    pg.get_by_text("我的计划").first.click(force=True)
                    pg.wait_for_timeout(3500)
                my_txt = pg.inner_text("body")
                report["voucher_xtra_enrolled"] = ("Voucher Xtra" in my_txt and "暂无工单" not in my_txt)
                report["my_programs_snippet"] = my_txt[180:1000]

                # 3. Check Manage Promotions
                pg.goto("https://seller-vn.tiktok.com/promotion/marketing-tools/tool-choose?shop_region=VN", wait_until="domcontentloaded", timeout=30000)
                pg.wait_for_timeout(4500)
                if pg.get_by_text("管理你的促销活动").count():
                    pg.get_by_text("管理你的促销活动").first.click(force=True)
                    pg.wait_for_timeout(5000)
                pg.screenshot(path=str(OUT_DIR / "wf9c_active_promos.png"))
                promo_txt = pg.inner_text("body")
                report["active_promos_snippet"] = promo_txt[180:2800]
                report["has_multibuy"] = ("多买多优惠" in promo_txt or "买2件" in promo_txt or "多件" in promo_txt)
                report["has_review_coupon"] = ("评价优惠券" in promo_txt or "评价券" in promo_txt)
                report["has_product_discount"] = ("商品折扣" in promo_txt)
            finally:
                try:
                    pg.close()
                except Exception:
                    pass
    out_json = ROOT / "config" / "wf9c_giomat_gap_audit.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if "snippet" not in k}, ensure_ascii=False, indent=2))
    print("\n--- AVAILABLE PROGRAMS ---\n", report["programs_available_snippet"][:900])
    print("\n--- ACTIVE PROMOS ---\n", report["active_promos_snippet"][:1800])
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cdp-port", type=int, default=9222)
    args = ap.parse_args()
    audit_shop(cdp_port=args.cdp_port)
