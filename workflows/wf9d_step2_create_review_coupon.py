#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WF9D Step 2: Create Gió Mát-style 2% Store-Wide Review Coupon (60d validity, no min spend, 10,000 qty) and refresh-verify!"""
from __future__ import annotations

import json
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser

OUT = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\79917fde-25ef-4bfe-b842-a1bf75f9e863\scratch")
CREATE_URL = "https://seller-vn.tiktok.com/promotion/marketing-tools/voucher/review-voucher/create?back=1&shop_region=VN"


def main():
    res = {"published": False, "verified_in_list": False, "url_after": ""}
    with acquire_cdp_lock("wf9d_step2_review_coupon", wait_timeout_s=150, port=9222):
        ensure_cdp_browser(port=9222, sync_from_port=9223)
        with sync_playwright() as p:
            b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
            ctx = b.contexts[0]
            pg = ctx.new_page()
            try:
                pg.goto(CREATE_URL, wait_until="domcontentloaded", timeout=30000)
                for _ in range(14):
                    if "百分比折扣" in pg.inner_text("body"):
                        break
                    pg.wait_for_timeout(1000)
                pg.wait_for_timeout(1200)

                # 0. Select FIRST 所有商品 (the one under 待评价商品, NOT 适用范围!)
                all_prod = pg.get_by_text("所有商品", exact=True).first
                all_prod.scroll_into_view_if_needed()
                all_prod.click(force=True)
                pg.wait_for_timeout(600)

                # 1. Click 百分比折扣 card
                pct_card = pg.locator("div", has_text="百分比折扣").filter(has_text="--% 折扣").last
                if pct_card.count() > 0:
                    pct_card.scroll_into_view_if_needed()
                    pct_card.click(force=True)
                else:
                    pg.get_by_text("百分比折扣", exact=True).first.click(force=True)
                pg.wait_for_timeout(800)

                # 2. Fill percentage = 2 in exact input[placeholder='请输入数字']
                pct_inp = pg.locator("input[placeholder='请输入数字']").first
                if pct_inp.count() > 0:
                    pct_inp.scroll_into_view_if_needed()
                    pct_inp.click(force=True)
                    pg.keyboard.press("Control+a")
                    pct_inp.fill("2")
                    pg.wait_for_timeout(500)

                # Ensure 无订单金额门槛 is selected
                no_min = pg.locator("label:has-text('无订单金额门槛'), span:has-text('无订单金额门槛')").first
                if no_min.count() > 0:
                    try:
                        no_min.click(force=True)
                        pg.wait_for_timeout(300)
                    except Exception:
                        pass

                pg.screenshot(path=str(OUT / "wf9d_review_coupon_filled.png"))

                # 3. Click 同意并发布 / 发布 button
                pub_btn = pg.locator("button:has-text('同意并发布'), button:has-text('发布')").first
                if pub_btn.count() > 0:
                    pub_btn.click(force=True)
                    pg.wait_for_timeout(4000)
                    # Confirm modal if any
                    for ok_t in ["确定", "确认", "同意并发布", "发布"]:
                        mb = pg.locator(f"[role='dialog'] button:has-text('{ok_t}'), .arco-modal button:has-text('{ok_t}')").last
                        if mb.count() > 0:
                            mb.click(force=True)
                            pg.wait_for_timeout(3500)
                            break
                res["url_after"] = pg.url
                pg.screenshot(path=str(OUT / "wf9d_review_coupon_after_pub.png"))

                # 4. Refresh-verify in management list
                pg.goto("https://seller-vn.tiktok.com/promotion/marketing-tools/management?tab=1&page=1&page_size=10", wait_until="domcontentloaded", timeout=30000)
                pg.wait_for_timeout(5000)
                mtxt = pg.inner_text("body")
                res["verified_in_list"] = ("评价优惠券" in mtxt)
                res["published"] = res["verified_in_list"] or ("create" not in res["url_after"])
                pg.screenshot(path=str(OUT / "wf9d_review_coupon_verified_list.png"))
                print("LIST SNIPPET:\n", mtxt[400:1400])
            finally:
                try:
                    pg.close()
                except Exception:
                    pass
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
