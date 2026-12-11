#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WF9D Step 3A-Finish:
  1. Bump Magic Eraser V4 (1739046218178463118) Open Collab commission 13% -> 15%.
  2. Capture the exact UI after toggling OFF 免费样品 & clicking 应用到 1 件商品 (and inspect 样品设置)
     so we cleanly confirm/finalize Open Collab free-sample policy!
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser

OUT = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\79917fde-25ef-4bfe-b842-a1bf75f9e863\scratch")
OPEN_URL = "https://affiliate.tiktok.com/affiliate/collaboration/open-collaboration?shop_region=VN&shop_id=7494953502464379278"


def _dismiss_popups(pg):
    pg.evaluate("""() => {
        for (const b of document.querySelectorAll('button')) {
            if ((b.innerText || '').trim() === '以后再说') b.click();
        }
    }""")
    pg.wait_for_timeout(400)


def _search_pid(pg, pid: str):
    dd = pg.locator("text=商品名称").first
    if dd.count() > 0 and dd.is_visible():
        dd.click(force=True)
        pg.wait_for_timeout(500)
        opt = pg.locator("[role='option']:has-text('ID'), li:has-text('ID'), span:has-text('商品 ID')").last
        if opt.count() > 0:
            opt.click(force=True)
            pg.wait_for_timeout(400)
    inp = pg.locator("input[placeholder*='填写此字段']").first
    inp.click(force=True)
    inp.fill("")
    inp.fill(pid)
    inp.press("Enter")
    pg.wait_for_timeout(2500)


def main():
    res = {"magic_eraser_comm": "", "post_apply_text": "", "sample_settings_url": "", "sample_settings_text": ""}
    with acquire_cdp_lock("wf9d_step3a_finish", wait_timeout_s=180, port=9222):
        ensure_cdp_browser(port=9222, sync_from_port=9223)
        with sync_playwright() as p:
            b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
            ctx = b.contexts[0]
            pg = ctx.new_page()
            try:
                pg.set_viewport_size({"width": 1600, "height": 950})
                pg.goto(OPEN_URL, wait_until="domcontentloaded", timeout=30000)
                pg.wait_for_timeout(6500)
                _dismiss_popups(pg)

                # 1. Bump Magic Eraser V4 (1739046218178463118) standard comm 13% -> 15%
                _search_pid(pg, "1739046218178463118")
                row = pg.locator("tbody tr:has-text('1739046218178463118')").first
                if row.count() > 0 and "13.00%" in row.inner_text():
                    # Click the edit icon in the standard commission cell
                    pg.evaluate("""() => {
                        const r = document.querySelector('tbody tr');
                        if (!r) return;
                        const cells = Array.from(r.querySelectorAll('td'));
                        const c = cells.find(td => (td.innerText || '').includes('13.00%'));
                        if (c) {
                            const ic = c.querySelector('svg, button, [role="button"]');
                            if (ic) ic.dispatchEvent(new MouseEvent('click', {bubbles: true}));
                        }
                    }""")
                    pg.wait_for_timeout(1500)
                    # Fill 15 and save
                    inp = pg.locator("[role='dialog'] input, .arco-modal input, .arco-popover input, tbody tr input[type='text']").last
                    if inp.count() > 0 and inp.is_visible():
                        inp.click(force=True)
                        pg.keyboard.press("Control+A")
                        inp.fill("15")
                        pg.wait_for_timeout(400)
                    saved = pg.evaluate("""() => {
                        for (const b of document.querySelectorAll('button')) {
                            const t = (b.innerText || '').trim();
                            if ((t === '保存' || t === '确定' || t === '确认' || t === '应用') && !b.disabled) {
                                const r = b.getBoundingClientRect();
                                if (r.width > 30 && r.height > 20) { b.click(); return t; }
                            }
                        }
                        return '';
                    }""")
                    pg.wait_for_timeout(2500)
                    res["magic_eraser_comm"] = f"edited_saved={saved} | row_now={row.inner_text()[:180]}"

                # 2. Check why clicking 应用到 1 件商品 kept 免费样品 ON (capture post-click screenshot & toast!)
                pg.evaluate("""() => {
                    for (const el of document.querySelectorAll('.arco-table-body, [class*="table-body"], [class*="table-content"]')) {
                        if (el.scrollWidth > el.clientWidth) el.scrollLeft = 950;
                    }
                }""")
                pg.wait_for_timeout(500)
                pg.evaluate("""() => {
                    const r = document.querySelector('tbody tr');
                    if (!r) return;
                    const c = Array.from(r.querySelectorAll('td')).find(td => (td.innerText || '').includes('已提供样品'));
                    if (c) {
                        const ic = c.querySelector('svg, button, [role="button"]');
                        if (ic) ic.dispatchEvent(new MouseEvent('click', {bubbles: true}));
                    }
                }""")
                pg.wait_for_timeout(2200)
                pg.evaluate("""() => {
                    const btns = Array.from(document.querySelectorAll('button')).filter(b => {
                        const r = b.getBoundingClientRect();
                        const cls = String(b.className || '');
                        return r.left > 1100 && r.width >= 24 && r.width <= 65 && r.height >= 14 && r.height <= 36 && (cls.includes('switch') || b.getAttribute('role') === 'switch');
                    }).sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top);
                    if (btns.length >= 2) {
                        const s1 = btns[1];
                        if (s1.getAttribute('aria-checked') === 'true' || String(s1.className).includes('checked')) s1.click();
                    }
                }""")
                pg.wait_for_timeout(800)
                # Click 应用到 1 件商品 and IMMEDIATELY screenshot 1.5s later to catch any toast/modal!
                pg.locator("button:has-text('应用到')").last.click(force=True)
                pg.wait_for_timeout(1800)
                pg.screenshot(path=str(OUT / "wf9d_open_post_apply_capture.png"))
                res["post_apply_text"] = pg.inner_text("body")[-800:]

                # 3. Also open 样品 -> 样品设置 to see global auto-sample rules!
                pg.locator("text=样品").first.click(force=True)
                pg.wait_for_timeout(1000)
                ss = pg.locator("text=样品设置").first
                if ss.count() > 0:
                    ss.click(force=True)
                    pg.wait_for_timeout(4000)
                    res["sample_settings_url"] = pg.url
                    pg.screenshot(path=str(OUT / "wf9d_sample_settings.png"))
                    res["sample_settings_text"] = pg.inner_text("body")[120:1400]
            finally:
                try:
                    pg.close()
                except Exception:
                    pass
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
