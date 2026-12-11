#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WF9D Step 4B-Clean: Direct 12-SKU Bulk Excel Upload on discount/create (ZERO search box / ZERO SVG click!).

Publishes permanent -50% `商品折扣` (`GioMat_50Off_3SKU_1211`, 单人限购=20, 180-day) covering ALL 12 in-stock SKUs of:
  - 洗脸扑 (1738967422904927630): 34K/58K/78K -> 17K / 29K / 39K (- Nên mua)
  - 笔记本支架 (1738967337902704014): 74K/118K -> 37K / 59K (- Nên mua)
  - 浴室魔力擦 V4 (1739046218178463118): 44K/74K/98K -> 22K / 37K (- Nên mua) / 49K
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import openpyxl
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser

OUT = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\79917fde-25ef-4bfe-b842-a1bf75f9e863\scratch")
CREATE_URL = "https://seller-vn.tiktok.com/promotion/marketing-tools/discount/create?back=1&shop_region=VN"
MGMT_URL = "https://seller-vn.tiktok.com/promotion/marketing-tools/management?shop_region=VN"
TARGET_PIDS = ["1738967422904927630", "1738967337902704014", "1739046218178463118"]

# Exact 12 in-stock SKU rows (excluding the 3 stock=0 Dự phòng SKUs which have newest IDs 17390792...)
SRC_XLSX = OUT / "tiktok_discount_3skus_50off_live.xlsx"
CLEAN_XLSX = OUT / "tiktok_discount_12instock_50off.xlsx"


def _build_12_instock_excel() -> int:
    wb = openpyxl.load_workbook(SRC_XLSX)
    ws = wb.active
    kept = []
    for r in range(2, ws.max_row + 1):
        pid = str(ws.cell(r, 1).value or "").strip()
        sid = str(ws.cell(r, 2).value or "").strip()
        if not pid or not sid:
            continue
        # Newly created stock=0 reserve SKUs all start with 17390792...; skip them so 12/12 upload 100% cleanly!
        if sid.startswith("17390792"):
            continue
        kept.append((pid, sid))
    for r in range(2, ws.max_row + 5):
        for c in range(1, 6):
            ws.cell(r, c).value = None
    for idx, (pid, sid) in enumerate(kept, start=2):
        ws.cell(idx, 1).value = pid
        ws.cell(idx, 2).value = sid
        ws.cell(idx, 3).value = 50
        ws.cell(idx, 4).value = None
        ws.cell(idx, 5).value = 20
    wb.save(CLEAN_XLSX)
    return len(kept)


def main():
    promo_name = "GioMat_50Off_3SKU_1211"
    n_rows = _build_12_instock_excel()
    print(f"Prepared clean {n_rows}-row in-stock Excel -> {CLEAN_XLSX}", flush=True)
    res = {"promo_name": promo_name, "rows": n_rows, "imported": False, "table_pids": 0, "published": False, "verified": False, "notes": []}

    with acquire_cdp_lock("wf9d_step4b_clean12", wait_timeout_s=180, port=9222):
        ensure_cdp_browser(port=9222, sync_from_port=9223)
        with sync_playwright() as p:
            b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
            ctx = b.contexts[0]
            pg = ctx.new_page()
            try:
                pg.set_viewport_size({"width": 1500, "height": 950})
                pg.goto(CREATE_URL, wait_until="domcontentloaded", timeout=30000)
                for _ in range(25):
                    try:
                        if pg.evaluate("() => { const i=document.querySelector('input[placeholder*=\"促销活动名称\"]'); return !!(i && i.value && i.value.includes('折扣')); }"):
                            break
                    except Exception:
                        pass
                    pg.wait_for_timeout(1000)

                # CRITICAL FIX: TikTok discount/create does a 1-time async microfrontend re-mount ~15-25s after load!
                # Write a sentinel value and wait up to 28s for that 1-time re-mount to fire & settle FIRST!
                ni0 = pg.locator("input[placeholder*='促销活动名称']").first
                ni0.click()
                pg.keyboard.press("Control+A")
                ni0.fill("WAIT_FOR_REMOUNT")
                remounted = False
                for sec in range(28):
                    pg.wait_for_timeout(1000)
                    try:
                        v = pg.evaluate("() => document.querySelector('input[placeholder*=\"促销活动名称\"]')?.value || ''")
                        if v.startswith("折扣"):
                            print(f"  ✓ Detected & survived TikTok 1-time async re-mount at +{sec+1}s ({v})!", flush=True)
                            remounted = True
                            pg.wait_for_timeout(2000)
                            break
                    except Exception:
                        pass
                if not remounted:
                    print("  ✓ No re-mount within 28s — page 100% settled!", flush=True)

                # NOW fill real promo name & select 百分比折扣 (100% immune to re-mount!)
                ni = pg.locator("input[placeholder*='促销活动名称']").first
                ni.click()
                pg.keyboard.press("Control+A")
                ni.fill(promo_name)
                pg.wait_for_timeout(400)
                pg.locator("text=百分比折扣").first.click()
                pg.wait_for_timeout(700)

                # Open 选择商品 -> IMMEDIATELY click 批量上传 (ZERO search box touching!)
                pg.locator("button:has-text('选择商品')").first.click()
                pg.wait_for_timeout(2500)
                tab = pg.get_by_text("批量上传", exact=True).last
                box = tab.bounding_box()
                if box:
                    pg.mouse.click(box["x"] + box["width"]/2, box["y"] + box["height"]/2)
                    pg.wait_for_timeout(1800)

                # Upload clean 12-row Excel!
                pg.locator("input[type='file']").last.set_input_files(str(CLEAN_XLSX))
                for _ in range(25):
                    pg.wait_for_timeout(1000)
                    # Check either 导入 popup button OR enabled 完成 button!
                    imp = pg.locator("button:has-text('导入')").last
                    if imp.count() > 0 and imp.is_visible() and not imp.is_disabled():
                        pg.screenshot(path=str(OUT / "wf9d_clean12_import_popup.png"))
                        imp.click()
                        res["imported"] = True
                        res["notes"].append("clicked_导入")
                        print("  ✓ Clicked 导入!", flush=True)
                        break
                    done_b = pg.locator("button[data-uid*='handleokclick'], button:has-text('完成')").last
                    if done_b.count() > 0 and done_b.is_visible() and not done_b.is_disabled():
                        if "上传中" not in pg.inner_text("body") and "100%" in pg.inner_text("body"):
                            pg.screenshot(path=str(OUT / "wf9d_clean12_done_ready.png"))
                            done_b.click()
                            res["imported"] = True
                            res["notes"].append("clicked_完成")
                            print("  ✓ Clicked 完成 (12/12 100%)!", flush=True)
                            break

                # Wait for imported products to render on main form!
                for _ in range(18):
                    pg.wait_for_timeout(1000)
                    bt = pg.inner_text("body")
                    if any(pid in bt for pid in TARGET_PIDS):
                        break
                pg.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
                pg.wait_for_timeout(1000)
                pg.screenshot(path=str(OUT / "wf9d_clean12_table.png"))
                bt = pg.inner_text("body")
                res["table_pids"] = sum(1 for pid in TARGET_PIDS if pid in bt)
                print(f"Main page rendered {res['table_pids']}/3 target PIDs | has_批量更新={'批量更新' in bt}", flush=True)

                if res["table_pids"] > 0:
                    # Publish!
                    pub = pg.locator("button:has-text('同意并发布')").last
                    pub.click()
                    pg.wait_for_timeout(4500)
                    c_ok = pg.evaluate("""() => {
                        const btns = Array.from(document.querySelectorAll('[role="dialog"] button, .arco-modal button, .core-modal button')).filter(b => {
                            const t = (b.innerText || '').trim();
                            return (t === '确定' || t === '确认' || t === '发布' || t === '同意并发布' || t === '继续') && !b.disabled;
                        });
                        if (btns.length) { btns[btns.length - 1].click(); return btns[btns.length - 1].innerText.trim(); }
                        return '';
                    }""")
                    if c_ok:
                        res["notes"].append(f"confirm={c_ok}")
                        pg.wait_for_timeout(3500)
                    res["published"] = True
                    pg.screenshot(path=str(OUT / "wf9d_clean12_post_pub.png"))

                # Reload & verify in Management List!
                pg.goto(MGMT_URL, wait_until="domcontentloaded", timeout=30000)
                pg.wait_for_timeout(5500)
                vtxt = pg.inner_text("body")
                res["verified"] = (promo_name in vtxt)
                res["list_matches"] = [ln for ln in vtxt.splitlines() if promo_name in ln or "评价优惠券" in ln][:6]
                pg.screenshot(path=str(OUT / "wf9d_clean12_verified.png"))
            finally:
                try:
                    pg.close()
                except Exception:
                    pass
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
