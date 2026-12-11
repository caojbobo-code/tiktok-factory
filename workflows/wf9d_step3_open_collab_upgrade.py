#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WF9D Step 3A: Upgrade Open Collaboration (`公开合作`) per Gió Mát 7K-Order Playbook + 12/11 P&L Audit:
  - Keep `买返样品: 产生订单数 ≥ 3` ON, `标准佣金 = 15%`, `店铺广告佣金 = 7%`, `GMV Max = 已启用`.
  - Turn OFF `免费样品` on Open Collaboration for all 5 core Kim Cát products via each row's `已提供样品 ✎` edit button
    (stops random 0-sales creators from draining -¥6.06/sample shipping; proven VIP converters still get free samples via WF6E/WF3!).
  - Refresh-verify every product (`AGENTS.md` Rule #3).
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
CORE5_PIDS = [
    "1738679748299097486",  # 洗碗布
    "1738703397814371726",  # 修眉刀
    "1738967422904927630",  # 洗脸扑
    "1738967337902704014",  # 笔记本支架
    "1739046218178463118",  # 魔力擦 V4
]


def _dismiss_popups(pg):
    pg.evaluate("""() => {
        for (const b of document.querySelectorAll('button')) {
            const t = (b.innerText || '').trim();
            if (t === '以后再说') b.click();
        }
    }""")
    pg.wait_for_timeout(400)


def _scroll_table_right(pg):
    pg.evaluate("""() => {
        for (const el of document.querySelectorAll('.arco-table-body, [class*="table-body"], [class*="table-content"]')) {
            if (el.scrollWidth > el.clientWidth) el.scrollLeft = 950;
        }
    }""")
    pg.wait_for_timeout(400)


def _search_pid(pg, pid: str):
    _dismiss_popups(pg)
    for _ in range(3):
        dd = pg.locator("text=商品名称").first
        if dd.count() > 0 and dd.is_visible():
            dd.click(force=True)
            pg.wait_for_timeout(600)
            opt = pg.locator("[role='option']:has-text('ID'), li:has-text('ID'), span:has-text('商品 ID')").last
            if opt.count() > 0:
                opt.click(force=True)
                pg.wait_for_timeout(500)
        else:
            break
    inp = pg.locator("input[placeholder*='填写此字段']").first
    inp.click(force=True)
    inp.fill("")
    inp.fill(pid)
    inp.press("Enter")
    pg.wait_for_timeout(2800)


def main():
    res = {"results": {}, "verified": {}}
    with acquire_cdp_lock("wf9d_step3_open_collab_per_row", wait_timeout_s=180, port=9222):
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

                for idx, pid in enumerate(CORE5_PIDS):
                    _search_pid(pg, pid)
                    _scroll_table_right(pg)
                    row = pg.locator(f"tbody tr:has-text('{pid}')").first
                    if row.count() == 0:
                        res["results"][pid] = "not_found_in_open_collab"
                        continue
                    rtxt = row.inner_text()
                    if "已提供样品" not in rtxt:
                        res["results"][pid] = f"already_off ({rtxt[:80]})"
                        continue

                    # Click the edit icon inside the cell containing "已提供样品"
                    clicked_edit = pg.evaluate("""(pid) => {
                        const rows = Array.from(document.querySelectorAll('tbody tr'));
                        const r = rows.find(tr => (tr.innerText || '').includes(pid));
                        if (!r) return false;
                        const cells = Array.from(r.querySelectorAll('td'));
                        const c = cells.find(td => (td.innerText || '').includes('已提供样品'));
                        if (!c) return false;
                        const icon = c.querySelector('svg, button, [role="button"], span[class*="icon"]');
                        if (icon) { icon.dispatchEvent(new MouseEvent('click', {bubbles: true})); return true; }
                        return false;
                    }""", pid)
                    pg.wait_for_timeout(4500)
                    if idx == 0:
                        pg.screenshot(path=str(OUT / "wf9d_open_single_sample_modal.png"))

                    # Inspect opened single-product drawer and toggle OFF ONLY Switch #1 (提供免费样品), preserving Switch #0 (买返样品 >= 3)!
                    modal_res = pg.evaluate("""() => {
                        const btns = Array.from(document.querySelectorAll('button')).filter(b => {
                            const r = b.getBoundingClientRect();
                            const cls = String(b.className || '');
                            return r.left > 1100 && r.width >= 24 && r.width <= 65 && r.height >= 14 && r.height <= 36 && (cls.includes('switch') || b.getAttribute('role') === 'switch');
                        }).sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top);
                        let toggled = 0;
                        if (btns.length >= 2) {
                            const s1 = btns[1];
                            const on1 = s1.getAttribute('aria-checked') === 'true' || String(s1.className).includes('checked');
                            if (on1) { s1.click(); toggled = 1; }
                        }
                        return {sw_count: btns.length, toggled};
                    }""")
                    pg.wait_for_timeout(1200)
                    if idx == 0:
                        pg.screenshot(path=str(OUT / "wf9d_open_single_sample_after_toggle.png"))
                    # Click "应用到 1 件商品"
                    saved = pg.evaluate("""() => {
                        const btns = Array.from(document.querySelectorAll('button')).filter(b => {
                            const t = (b.innerText || '').trim();
                            const r = b.getBoundingClientRect();
                            return t.includes('应用到') && !b.disabled && r.width > 40 && r.height > 20;
                        });
                        if (btns.length) { btns[btns.length - 1].click(); return btns[btns.length - 1].innerText.trim(); }
                        return '';
                    }""")
                    pg.wait_for_timeout(2000)
                    # Secondary confirm modal: "将设置应用到所选商品？ -> 应用"
                    saved2 = pg.evaluate("""() => {
                        const btns = Array.from(document.querySelectorAll('button')).filter(b => {
                            const t = (b.innerText || '').trim();
                            const r = b.getBoundingClientRect();
                            return (t === '应用' || t === '确认' || t === '确定') && !b.disabled && r.width > 30 && r.height > 20;
                        });
                        if (btns.length) { btns[btns.length - 1].click(); return btns[btns.length - 1].innerText.trim(); }
                        return '';
                    }""")
                    if saved2:
                        pg.wait_for_timeout(4000)
                    # If Magic Eraser (1739046218178463118) is still 13.00%, bump to 15.00%!
                    comm_note = ""
                    if pid == "1739046218178463118":
                        pg.evaluate("""() => {
                            for (const el of document.querySelectorAll('.arco-table-body, [class*="table-body"], [class*="table-content"]')) {
                                if (el.scrollWidth > el.clientWidth) el.scrollLeft = 0;
                            }
                        }""")
                        pg.wait_for_timeout(600)
                        if "13.00%" in pg.locator(f"tbody tr:has-text('{pid}')").first.inner_text():
                            pg.evaluate("""(pid) => {
                                const r = Array.from(document.querySelectorAll('tbody tr')).find(tr => (tr.innerText||'').includes(pid));
                                if (!r) return;
                                const c = Array.from(r.querySelectorAll('td')).find(td => (td.innerText||'').includes('13.00%'));
                                if (c) {
                                    const ic = c.querySelector('svg, button, [role="button"]');
                                    if (ic) ic.dispatchEvent(new MouseEvent('click', {bubbles: true}));
                                }
                            }""", pid)
                            pg.wait_for_timeout(2000)
                            # Mark the commission input inside the right drawer and fill via Playwright .fill()
                            has_ci = pg.evaluate("""() => {
                                const inps = Array.from(document.querySelectorAll('input')).filter(i => {
                                    const r = i.getBoundingClientRect();
                                    return r.left > 800 && r.width > 40 && r.height > 18 && !i.disabled && i.type !== 'checkbox' && i.type !== 'radio';
                                });
                                if (inps.length) { inps[0].setAttribute('data-wf9d-comm', '1'); return true; }
                                return false;
                            }""")
                            if has_ci:
                                ci = pg.locator("input[data-wf9d-comm='1']").first
                                ci.click(force=True)
                                pg.keyboard.press("Control+A")
                                pg.keyboard.press("Backspace")
                                ci.type("15", delay=80)
                                pg.wait_for_timeout(600)
                            c_s1 = pg.evaluate("""() => {
                                const btns = Array.from(document.querySelectorAll('button')).filter(b => (b.innerText||'').includes('应用到') && !b.disabled);
                                if (btns.length) { btns[btns.length - 1].click(); return btns[btns.length - 1].innerText.trim(); }
                                return '';
                            }""")
                            pg.wait_for_timeout(1800)
                            c_s2 = pg.evaluate("""() => {
                                const btns = Array.from(document.querySelectorAll('button')).filter(b => {
                                    const t = (b.innerText||'').trim();
                                    return (t === '应用' || t === '确认' || t === '确定') && !b.disabled;
                                });
                                if (btns.length) { btns[btns.length - 1].click(); return btns[btns.length - 1].innerText.trim(); }
                                return '';
                            }""")
                            if c_s2:
                                pg.wait_for_timeout(4500)
                            comm_note = f"13->15 ({c_s1}/{c_s2})"
                    res["results"][pid] = {"clicked_edit": clicked_edit, "modal": modal_res, "saved": saved, "saved2": saved2, "comm": comm_note}
                    print(f"[{pid}] {res['results'][pid]}", flush=True)

                # Mandatory reload & verify all 5 core products!
                pg.reload(wait_until="domcontentloaded", timeout=30000)
                pg.wait_for_timeout(5500)
                _dismiss_popups(pg)
                for pid in CORE5_PIDS:
                    _search_pid(pg, pid)
                    _scroll_table_right(pg)
                    row = pg.locator(f"tbody tr:has-text('{pid}')").first
                    if row.count() > 0:
                        rtxt = row.inner_text().replace("\n", " | ")
                        res["verified"][pid] = {
                            "still_free_sample": ("已提供样品" in rtxt),
                            "has_refundable_3": ("产生订单数 ≥ 3" in rtxt),
                            "has_15pct": ("15.00%" in rtxt),
                            "has_gmvmax": ("已启用" in rtxt),
                            "snippet": rtxt[:240],
                        }
                pg.screenshot(path=str(OUT / "wf9d_open_verified_core5.png"))
            finally:
                try:
                    pg.close()
                except Exception:
                    pass
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
