#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WF9D Step 1 & 2:
1. Enroll Kim Cát Tâm Điện into `Voucher Xtra Program Plus(1.5%)` (ID 7579956988134737681, new-seller 0.75% waived rate!) and refresh-verify in `我的计划`.
2. Create `评价优惠券` (2% off, no threshold, 60d validity, 10,000 qty, whole shop) matching Gió Mát and refresh-verify in `管理你的促销活动`.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import time
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser

OUT = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\79917fde-25ef-4bfe-b842-a1bf75f9e863\scratch")


def has_captcha(pg) -> bool:
    try:
        t = pg.inner_text("body")
        return ("拖动完成上方拼图" in t) or ("完成下列验证" in t)
    except Exception:
        return False


def main():
    res = {"vxp_enrolled": False, "review_coupon_created": False, "notes": []}
    with acquire_cdp_lock("wf9d_step12_vxp_review", wait_timeout_s=150, port=9222):
        ensure_cdp_browser(port=9222, sync_from_port=9223)
        with sync_playwright() as p:
            b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
            ctx = b.contexts[0]
            pg = ctx.new_page()
            try:
                # ── STEP 1: Enroll Voucher Xtra Program Plus(1.5%) ──
                url_vxp = "https://seller-vn.tiktok.com/promotion/program/bundle-group/detail/7579929590773155600?itemId=7579956988134737681&shop_region=VN"
                pg.goto(url_vxp, wait_until="domcontentloaded", timeout=30000)
                for _ in range(16):
                    t = pg.inner_text("body")
                    if "7579956988134737681" in t or has_captcha(pg):
                        break
                    pg.wait_for_timeout(1000)
                if has_captcha(pg):
                    res["notes"].append("CAPTCHA on VXP page")
                    print(json.dumps(res, ensure_ascii=False))
                    return

                # Ensure Voucher Xtra Program Plus(1.5%) radio is selected
                card = pg.locator("div", has_text="7579956988134737681").last
                if card.count():
                    try:
                        card.click(force=True)
                        pg.wait_for_timeout(600)
                    except Exception:
                        pass

                # Click 报名 button at top right
                btn_enroll = pg.get_by_role("button", name="报名").first
                if btn_enroll.count() == 0:
                    btn_enroll = pg.locator("button:has-text('报名')").first
                if btn_enroll.count() > 0:
                    btn_enroll.click(force=True)
                    pg.wait_for_timeout(2500)
                    pg.screenshot(path=str(OUT / "wf9d_vxp_after_click1.png"))
                    # Handle confirmation modal (checkbox / agree / confirm button)
                    modal = pg.locator("[role='dialog'], .arco-modal, .pulse-modal").last
                    if modal.count() > 0:
                        # Check any unchecked agreement checkbox inside modal
                        cbs = modal.locator("input[type='checkbox']")
                        for i in range(cbs.count()):
                            try:
                                if not cbs.nth(i).is_checked():
                                    cbs.nth(i).click(force=True)
                                    pg.wait_for_timeout(300)
                            except Exception:
                                pass
                        # Also click arco-checkbox wrapper if needed
                        acbs = modal.locator(".arco-checkbox, label:has-text('同意'), label:has-text('阅读')")
                        for i in range(acbs.count()):
                            try:
                                acbs.nth(i).click(force=True)
                                pg.wait_for_timeout(300)
                            except Exception:
                                pass
                        # Click confirm/submit button inside modal
                        for btxt in ["确定", "确认报名", "确认", "同意并报名", "提交", "报名"]:
                            mb = modal.locator(f"button:has-text('{btxt}')").last
                            if mb.count() > 0:
                                mb.click(force=True)
                                pg.wait_for_timeout(4500)
                                break
                    pg.screenshot(path=str(OUT / "wf9d_vxp_after_confirm.png"))

                # Refresh-verify in 我的计划!
                pg.goto("https://seller-vn.tiktok.com/promotion/program?shop_region=VN", wait_until="domcontentloaded", timeout=30000)
                for _ in range(12):
                    if pg.get_by_text("我的计划").count():
                        break
                    pg.wait_for_timeout(1000)
                if pg.get_by_text("我的计划").count():
                    pg.get_by_text("我的计划").first.click(force=True)
                    for _ in range(12):
                        t_my = pg.inner_text("body")
                        if "Voucher Xtra" in t_my or "7579956988134737681" in t_my or "暂无工单" in t_my:
                            break
                        pg.wait_for_timeout(1000)
                my_txt = pg.inner_text("body")
                pg.screenshot(path=str(OUT / "wf9d_vxp_verified_my_programs.png"))
                res["vxp_enrolled"] = ("7579956988134737681" in my_txt or "Voucher Xtra" in my_txt)
                res["my_programs_after"] = my_txt[180:1100]
                print(f"[STEP 1 VXP] enrolled={res['vxp_enrolled']}")

                # ── STEP 2: Go straight to Review Coupon create URL & inspect form ──
                pg.goto("https://seller-vn.tiktok.com/promotion/marketing-tools/voucher/review-voucher/create?back=1&shop_region=VN", wait_until="domcontentloaded", timeout=30000)
                for _ in range(12):
                    t_rc = pg.inner_text("body")
                    if "评价优惠券" in t_rc or "折扣" in t_rc or has_captcha(pg):
                        break
                    pg.wait_for_timeout(1000)
                pg.wait_for_timeout(1500)
                pg.screenshot(path=str(OUT / "wf9d_review_coupon_form.png"))
                print("=== REVIEW COUPON FORM ===", pg.url)
                print(pg.inner_text("body")[150:2200])
                res["review_form_loaded"] = ("评价优惠券" in pg.inner_text("body"))
            finally:
                try:
                    pg.close()
                except Exception:
                    pass
    print("\n=== RESULT ===")
    print(json.dumps({k: v for k, v in res.items() if k != "my_programs_after"}, ensure_ascii=False, indent=2))
    if "my_programs_after" in res:
        print("MY PROGRAMS AFTER:\n", res["my_programs_after"])


if __name__ == "__main__":
    main()
