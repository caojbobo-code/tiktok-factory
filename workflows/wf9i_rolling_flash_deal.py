#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WF9I — 72-Hour Rolling Seller Flash Deal Publisher (本土店A 256次滚动秒杀核心玩法 · CDP 9222).

Launches a 72-hour all-channel Seller Flash Deal (`商家秒杀活动`) on new & mid-tier links so
Product Cards display the bright red Flash Sale countdown badge, while strictly defending profit floors!

Official TikTok Shop VN Rules Verified:
  - Overlap priority: Flash Deal overrides permanent -50% Product Discount while active;
    when 72h ends, permanent -50% seamlessly catches the price (ZERO spike to 2x retail!).
  - 14-day lowest price rule: Flash price must be < 14d lowest sold price (or < retail if no 14d sales).
  - Hard Profit Floor Guard: If a SKU's 14d floor forces a loss (e.g. old 24.9K Laptop Stand bleed),
    that SKU is automatically unchecked / excluded rather than selling at a loss!
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser  # noqa: E402
import codex_isolation_guard as codex_guard  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
CREATE_URL = "https://seller-vn.tiktok.com/promotion/marketing-tools/flash-sale/create?back=1&shop_region=VN"
MGMT_URL = "https://seller-vn.tiktok.com/promotion/marketing-tools/management?shop_region=VN"
SCRATCH = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\c5855756-f643-4ae3-ae20-fd58a601c400\scratch")
OUT_JSON = ROOT / "config" / "wf9i_rolling_flash_deal_latest.json"

# Target links + per-SKU safe flash pricing rules (target_vnd, hard_min_safe_vnd)
TARGET_PRODUCTS: dict[str, dict] = {
    # 浴室魔力擦 V4 三链
    "1739046218178463118": {
        "label": "浴室魔力擦主链",
        "rules": [
            ("dự phòng", None, None),
            ("1 miếng", 17888, 16500),
            ("2 miếng", 36888, 33000),
            ("3 miếng", 48888, 44000),
        ],
    },
    "1739149592661951886": {
        "label": "浴室魔力擦B链",
        "rules": [
            ("dự phòng", None, None),
            ("1 miếng", 17888, 16500),
            ("2 miếng", 36888, 33000),
            ("3 miếng", 48888, 44000),
        ],
    },
    "1739149569624737166": {
        "label": "浴室魔力擦C链",
        "rules": [
            ("dự phòng", None, None),
            ("1 miếng", 17888, 16500),
            ("2 miếng", 36888, 33000),
            ("3 miếng", 48888, 44000),
        ],
    },
    # 椭圆洗脸扑 双链
    "1738967422904927630": {
        "label": "椭圆洗脸扑主链",
        "rules": [
            ("dự phòng", None, None),
            ("1 miếng", 16888, 14900),
            ("2 miếng", 28888, 26000),
            ("3 miếng", 38888, 35000),
        ],
    },
    "1739070187082581390": {
        "label": "椭圆洗脸扑副链",
        "rules": [
            ("dự phòng", None, None),
            ("1 miếng", 16888, 14900),
            ("2 miếng", 28888, 26000),
            ("3 miếng", 38888, 35000),
        ],
    },
    # 笔记本支架 三链 (硬底线 >= 34,000₫ 绝不回跌到 24.9K 亏本价!)
    "1738967337902704014": {
        "label": "笔记本支架主链",
        "rules": [
            ("dự phòng", None, None),
            ("1 đôi màu bạc, 1 đôi màu đen", 58888, 52000),
            ("2 đôi", 58888, 52000),
            ("1 đôi", 36888, 34000),
        ],
    },
    "1739069969059120526": {
        "label": "笔记本支架B链",
        "rules": [
            ("dự phòng", None, None),
            ("1 đôi màu bạc, 1 đôi màu đen", 58888, 52000),
            ("2 đôi", 58888, 52000),
            ("1 đôi", 36888, 34000),
        ],
    },
    "1739149599098570126": {
        "label": "笔记本支架C链",
        "rules": [
            ("dự phòng", None, None),
            ("1 đôi màu bạc, 1 đôi màu đen", 58888, 52000),
            ("2 đôi", 58888, 52000),
            ("1 đôi", 36888, 34000),
        ],
    },
}


def _match_price_rule(pid: str, sku_text: str) -> tuple[int | None, int | None]:
    cfg = TARGET_PRODUCTS.get(pid)
    if not cfg:
        return None, None
    low = (sku_text or "").lower()
    for pat, tgt, floor in cfg["rules"]:
        if pat in low:
            return tgt, floor
    return None, None


def _parse_vnd(s: str) -> int:
    digits = re.sub(r"[^\d]", "", str(s or ""))
    return int(digits) if digits else 0


def _fill_input(pg, loc, val: str) -> None:
    loc.scroll_into_view_if_needed(timeout=4000)
    loc.click(force=True)
    pg.wait_for_timeout(80)
    pg.keyboard.press("Control+A")
    pg.keyboard.press("Backspace")
    pg.wait_for_timeout(60)
    loc.fill(str(val))
    pg.keyboard.press("Tab")
    pg.wait_for_timeout(120)


def run_flash_deal(publish: bool = False, hours: int = 72, cdp_port: int = 9222) -> dict:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    now_vn = datetime.now(VN_TZ)
    start_dt = now_vn + timedelta(minutes=15)
    end_dt = start_dt + timedelta(hours=hours) - timedelta(minutes=2)
    promo_name = f"KimCat_{hours}hFlash_{now_vn.strftime('%m%d_%H%M')}"
    res: dict = {
        "promo_name": promo_name,
        "start_vn": start_dt.strftime("%Y-%m-%d %H:%M (UTC+7)"),
        "end_vn": end_dt.strftime("%Y-%m-%d %H:%M (UTC+7)"),
        "selected_pids": [],
        "sku_actions": [],
        "skipped_floor_skus": [],
        "published": False,
        "verified": False,
        "publish_errors": [],
        "sku_ladder_reverify": {},
    }

    with acquire_cdp_lock("wf9i_rolling_flash_deal", wait_timeout_s=240, port=cdp_port):
        ensure_cdp_browser(port=cdp_port, sync_from_port=9223)
        with sync_playwright() as p:
            b = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
            ctx = b.contexts[0]
            pg = ctx.new_page()
            try:
                pg.set_viewport_size({"width": 1520, "height": 960})

                # ── STEP 1: Open Flash Sale Create Page & wait out TikTok's async mount + remount ──
                pg.goto(CREATE_URL, wait_until="domcontentloaded", timeout=35000)
                for _ in range(30):
                    try:
                        if pg.evaluate("() => { const i=document.querySelector('input[placeholder*=\"促销活动名称\"]'); return !!(i && i.value && i.value.includes('秒杀')); }"):
                            break
                    except Exception:
                        pass
                    pg.wait_for_timeout(1000)

                # Wait out 1-time remount cleanly (just like discount/create)
                ni0 = pg.locator("input[placeholder*='促销活动名称']").first
                ni0.click()
                pg.keyboard.press("Control+A")
                ni0.fill("WAIT_REMOUNT")
                for sec in range(20):
                    pg.wait_for_timeout(1000)
                    v = pg.evaluate("() => document.querySelector('input[placeholder*=\"促销活动名称\"]')?.value || ''")
                    if v.startswith("商家秒杀"):
                        print(f"  ✓ Survived 1-time remount at +{sec+1}s", flush=True)
                        pg.wait_for_timeout(1500)
                        break

                # Fill real promo name
                ni = pg.locator("input[placeholder*='促销活动名称']").first
                _fill_input(pg, ni, promo_name)

                # Keep default valid start time (starts soon) and push End Date +1 day (48h -> 72h exact!) via calendar popup click
                try:
                    end_date_inp = pg.locator("input[placeholder='结束时间']").first
                    end_date_inp.click(force=True)
                    pg.wait_for_timeout(600)
                    target_day = str(end_dt.day)
                    clicked_day = pg.evaluate("""(dayStr) => {
                        const cells = Array.from(document.querySelectorAll('.arco-picker-cell-in-view, [class*="picker-cell"], td')).filter(el => {
                            const cls = String(el.className || '');
                            const txt = (el.innerText || '').trim();
                            return txt === dayStr && !cls.includes('disabled') && el.getBoundingClientRect().width > 15;
                        });
                        if (cells.length) {
                            cells[cells.length - 1].click();
                            return true;
                        }
                        return false;
                    }""", target_day)
                    print(f"  [DatePicker] End day={target_day} clicked={clicked_day}", flush=True)
                    pg.wait_for_timeout(500)
                    # Click neutral area to close any picker popup
                    pg.mouse.click(200, 150)
                    pg.wait_for_timeout(400)
                except Exception as exc:
                    print(f"  [DatePicker note] kept default window ({exc})", flush=True)

                # ── STEP 2: Open 选择商品 modal & select ALL available target PIDs ──
                pg.locator("button:has-text('选择商品')").first.click()
                pg.wait_for_timeout(3500)

                # Tick checkboxes matching TARGET_PRODUCTS PIDs inside modal (strictly excluding Codex-isolated & in-transit PIDs!)
                target_list = []
                for pid in TARGET_PRODUCTS.keys():
                    blk_cx, why_cx = codex_guard.is_codex_protected(pid, include_active_members=True)
                    blk_tr, why_tr = codex_guard.is_in_transit_protected(pid)
                    if blk_cx or blk_tr:
                        print(f"  [ISOLATION SKIP] pid={pid} ({why_cx or why_tr})", flush=True)
                        res.setdefault("skipped_isolated_pids", []).append({"pid": pid, "reason": why_cx or why_tr})
                        continue
                    target_list.append(pid)
                picked = []
                for pid in target_list:
                    # Scroll modal list to make sure all 14 rows are reachable, then locate exact "ID:{pid}"
                    coords = pg.evaluate("""(pid) => {
                        const modal = document.querySelector('[role="dialog"], .arco-modal, .core-modal, .theme-arco-modal') || document.body;
                        // Find element containing exact ID:{pid}
                        const walker = document.createTreeWalker(modal, NodeFilter.SHOW_TEXT);
                        let targetEl = null;
                        while (walker.nextNode()) {
                            if ((walker.currentNode.nodeValue || '').includes(pid)) {
                                targetEl = walker.currentNode.parentElement;
                                break;
                            }
                        }
                        if (!targetEl) return null;
                        // Walk up until we find a container with a checkbox input/label on the left
                        let row = targetEl;
                        for (let i = 0; i < 8 && row && row !== modal; i++) {
                            const cb = row.querySelector('label[class*="checkbox"], span[class*="checkbox-mask"], div[class*="checkbox-mask"], input[type="checkbox"]');
                            if (cb) {
                                row.scrollIntoView({block: 'center'});
                                const r = cb.getBoundingClientRect();
                                const rr = row.getBoundingClientRect();
                                return {x: r.width > 0 ? r.left + r.width/2 : rr.left + 16, y: r.height > 0 ? r.top + r.height/2 : rr.top + rr.height/2};
                            }
                            row = row.parentElement;
                        }
                        return null;
                    }""", pid)
                    if not coords:
                        # Scroll modal body down once and retry
                        pg.evaluate("""() => {
                            const modal = document.querySelector('[role="dialog"], .arco-modal, .core-modal, .theme-arco-modal') || document.body;
                            for (const d of modal.querySelectorAll('div')) {
                                if (d.scrollHeight > d.clientHeight + 50 && d.clientHeight > 150) {
                                    d.scrollTop = d.scrollHeight;
                                }
                            }
                        }""")
                        pg.wait_for_timeout(400)
                        coords = pg.evaluate("""(pid) => {
                            const modal = document.querySelector('[role="dialog"], .arco-modal, .core-modal, .theme-arco-modal') || document.body;
                            const walker = document.createTreeWalker(modal, NodeFilter.SHOW_TEXT);
                            let targetEl = null;
                            while (walker.nextNode()) {
                                if ((walker.currentNode.nodeValue || '').includes(pid)) {
                                    targetEl = walker.currentNode.parentElement;
                                    break;
                                }
                            }
                            if (!targetEl) return null;
                            let row = targetEl;
                            for (let i = 0; i < 8 && row && row !== modal; i++) {
                                const cb = row.querySelector('label[class*="checkbox"], span[class*="checkbox-mask"], div[class*="checkbox-mask"], input[type="checkbox"]');
                                if (cb) {
                                    row.scrollIntoView({block: 'center'});
                                    const r = cb.getBoundingClientRect();
                                    const rr = row.getBoundingClientRect();
                                    return {x: r.width > 0 ? r.left + r.width/2 : rr.left + 16, y: r.height > 0 ? r.top + r.height/2 : rr.top + rr.height/2};
                                }
                                row = row.parentElement;
                            }
                            return null;
                        }""", pid)
                    if coords:
                        pg.mouse.click(coords["x"], coords["y"])
                        pg.wait_for_timeout(250)
                        picked.append(pid)
                sel_info = picked
                res["selected_pids"] = sel_info
                print(f"[WF9I] Selected {len(sel_info)}/{len(target_list)} target PIDs: {sel_info}", flush=True)
                pg.wait_for_timeout(800)

                # Click 完成 in modal
                done_btn = pg.locator("button:has-text('完成')").last
                if done_btn.count() > 0 and not done_btn.is_disabled():
                    done_btn.click()
                    pg.wait_for_timeout(4500)

                # Scroll BOTH window (to bring table into view) AND the table's INNER scrollable container!
                pg.evaluate("() => window.scrollTo(0, 580)")
                pg.wait_for_timeout(1200)
                pg.screenshot(path=str(SCRATCH / "wf9i_flash_table_raw.png"))

                last_seen_pid = ""
                processed_keys: set[str] = set()
                end_hits = 0
                for scroll_step in range(36):
                    # Expand any visible collapsed product group
                    pg.evaluate("""() => {
                        for (const el of document.querySelectorAll('span, div, button, a')) {
                            const t = (el.innerText || '').replace(/\\s+/g, ' ').trim();
                            if ((t === '展开' || (t.startsWith('展开') && t.length <= 10)) && el.children.length <= 2) {
                                try { el.click(); } catch (e) {}
                            }
                        }
                    }""")
                    pg.wait_for_timeout(250)

                    # Scan currently rendered headers + full-width SKU rows + detect inner table scroll container!
                    batch = pg.evaluate("""(fallbackPid) => {
                        const headers = [];
                        const seenPid = new Set();
                        for (const el of document.querySelectorAll('div, span, p, td')) {
                            const raw = (el.innerText || '').replace(/\\s+/g, ' ').trim();
                            if (raw.length < 40) {
                                const m = raw.match(/(?:^ID\\s*[:：]\\s*|^)(173\\d{16})$/);
                                if (m && !seenPid.has(m[1])) {
                                    const r = el.getBoundingClientRect();
                                    if (r.height > 0 && r.width > 0) {
                                        seenPid.add(m[1]);
                                        headers.push({pid: m[1], y: r.top});
                                    }
                                }
                            }
                        }
                        headers.sort((a, b) => a.y - b.y);

                        // Locate inner scrollable container wrapping the product list
                        let scroller = null;
                        for (const d of document.querySelectorAll('div')) {
                            const st = getComputedStyle(d);
                            if ((st.overflowY === 'auto' || st.overflowY === 'scroll') && d.scrollHeight > d.clientHeight + 40 && d.clientHeight >= 180 && d.clientWidth >= 700) {
                                if (!scroller || d.scrollHeight > scroller.scrollHeight) scroller = d;
                            }
                        }
                        if (scroller) scroller.setAttribute('data-wf9i-scroller', '1');

                        const seenRows = new Set();
                        const rows = [];
                        let rid = 0;
                        for (const inp of document.querySelectorAll('input')) {
                            if (inp.type === 'checkbox' || inp.type === 'radio' || inp.type === 'file') continue;
                            const ir = inp.getBoundingClientRect();
                            if (ir.width < 30 || ir.height < 15 || ir.top < 120) continue;
                            let row = inp.parentElement;
                            let found = null;
                            for (let k = 0; k < 10 && row; k++) {
                                const rr = row.getBoundingClientRect();
                                const rInps = Array.from(row.querySelectorAll('input')).filter(x => x.type !== 'checkbox' && x.type !== 'radio' && x.type !== 'file');
                                const hasSw = !!row.querySelector('button[role="switch"], [role="switch"], button[class*="switch"], [class*="arco-switch"]');
                                if (rr.width > 750 && rr.height >= 36 && rr.height <= 230 && rInps.length >= 2 && rInps.length <= 4 && hasSw) {
                                    found = row;
                                    break;
                                }
                                row = row.parentElement;
                            }
                            if (!found || seenRows.has(found) || found.getAttribute('data-wf9i-done') === '1') continue;
                            seenRows.add(found);
                            const ry = found.getBoundingClientRect().top;
                            let ownerPid = fallbackPid || '';
                            for (const h of headers) {
                                if (h.y < ry) ownerPid = h.pid;
                            }
                            if (!ownerPid) continue;
                            const tag = 'wf9i-r-' + scrollStepId(ry) + '-' + (++rid);
                            function scrollStepId(v) { return Math.round(v) + '_' + Math.round(scroller ? scroller.scrollTop : window.scrollY); }
                            found.setAttribute('data-wf9i-row', tag);
                            // Prefer actual <button> switch for reliable click!
                            const sw = found.querySelector('button[role="switch"], button[class*="switch"], [role="switch"], [class*="arco-switch"]');
                            if (sw) sw.setAttribute('data-wf9i-sw', tag);
                            const lines = (found.innerText || '').split('\\n').map(s => s.trim()).filter(Boolean);
                            const skuName = lines.find(l => l.length > 2 && !/^[\\d.,₫%\\-\\s或]+$/.test(l) && !l.includes('% 折扣') && l !== '必填') || lines[0] || '';
                            // Retail price line (e.g. "78.000₫" or "34.000₫")
                            const priceLine = lines.find(l => /[\\d.,]+\\s*₫/.test(l) && l.length < 20) || '';
                            const intLines = lines.filter(l => /^\\d+$/.test(l));
                            const stockVal = intLines.length ? parseInt(intLines[intLines.length - 1], 10) : -1;
                            const swOn = sw ? (sw.getAttribute('aria-checked') === 'true' || String(sw.className||'').includes('checked')) : false;
                            rows.push({tag, pid: ownerPid, skuName, priceLine, stockVal, y: Math.round(ry), swOn});
                        }
                        rows.sort((a, b) => a.y - b.y);
                        const atBottom = scroller
                            ? (scroller.scrollTop + scroller.clientHeight >= scroller.scrollHeight - 15)
                            : (window.scrollY + window.innerHeight >= document.body.scrollHeight - 25);
                        return {
                            headers,
                            rows,
                            atBottom,
                            hasScroller: !!scroller,
                            scrollTop: scroller ? scroller.scrollTop : window.scrollY,
                            scrollH: scroller ? scroller.scrollHeight : document.body.scrollHeight
                        };
                    }""", last_seen_pid)

                    if batch["headers"]:
                        last_seen_pid = batch["headers"][-1]["pid"]

                    def _turn_off_switch(sw_loc) -> bool:
                        if sw_loc.count() == 0:
                            return False
                        sw_loc.scroll_into_view_if_needed(timeout=4000)
                        box = sw_loc.bounding_box()
                        if box:
                            pg.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                        else:
                            sw_loc.click(force=True)
                        pg.wait_for_timeout(200)
                        return True

                    for item in batch["rows"]:
                        tag = item["tag"]
                        pid = item["pid"]
                        sku_label = item["skuName"]
                        retail_vnd = _parse_vnd(item["priceLine"])
                        stock_val = item["stockVal"]
                        key = f"{pid}::{sku_label}::{stock_val}"
                        row_loc = pg.locator(f"[data-wf9i-row='{tag}']").first
                        if pid not in TARGET_PRODUCTS or key in processed_keys:
                            try:
                                row_loc.evaluate("el => el.setAttribute('data-wf9i-done', '1')")
                            except Exception:
                                pass
                            continue
                        processed_keys.add(key)
                        sw = pg.locator(f"[data-wf9i-sw='{tag}']").first
                        inps = row_loc.locator("input:not([type='checkbox']):not([type='radio'])")
                        tgt, floor = _match_price_rule(pid, sku_label)

                        if tgt is None or stock_val == 0 or inps.count() < 2:
                            if item.get("swOn"):
                                _turn_off_switch(sw)
                            res["skipped_floor_skus"].append({"pid": pid, "sku": sku_label[:50], "reason": f"reserve_or_zero_stock(stock={stock_val})"})
                            print(f"  [OFF] {TARGET_PRODUCTS[pid]['label']} [{sku_label[:40]}] (stock={stock_val})", flush=True)
                            row_loc.evaluate("el => el.setAttribute('data-wf9i-done', '1')")
                            continue

                        # Vietnam commercial law caps discount at 1%..50%!
                        # - If 2x list price (retail >= tgt * 1.9): set `% 折扣` = 50 (exact 50% off, ZERO >50% error!)
                        # - If 1x direct price (e.g. 魔力擦B/C, 支架C): set `% 折扣` = 2 (strictly >=1% & well above profit floor!)
                        price_inp = inps.nth(0)
                        pct_inp = inps.nth(1)
                        if price_inp.is_disabled():
                            row_loc.evaluate("el => el.setAttribute('data-wf9i-done', '1')")
                            continue

                        if retail_vnd > 0 and retail_vnd >= tgt * 1.85:
                            # 2x list price -> exact 50% legal cap!
                            _fill_input(pg, pct_inp, "50")
                            final_price = retail_vnd // 2
                        else:
                            # 1x direct price -> 2% Flash discount (strictly >=1% legal minimum & above profit floor!)
                            cand_p = int(round(retail_vnd * 0.98 / 100.0) * 100) if retail_vnd > 0 else tgt
                            if floor and cand_p < floor:
                                _turn_off_switch(sw)
                                res["skipped_floor_skus"].append({"pid": pid, "sku": sku_label[:50], "reason": f"2pct_breaches_floor({cand_p}<{floor})"})
                                print(f"  [PROFIT GUARD] Skipped {TARGET_PRODUCTS[pid]['label']} [{sku_label[:35]}]", flush=True)
                                row_loc.evaluate("el => el.setAttribute('data-wf9i-done', '1')")
                                continue
                            _fill_input(pg, pct_inp, "2")
                            final_price = cand_p
                        pg.wait_for_timeout(300)

                        # Check immediate inline validation (ONLY match actual VND >= 1000 errors, ignore `%` text!)
                        row_txt = row_loc.inner_text()
                        if "高于50%" in row_txt or "不能超过50%" in row_txt:
                            _fill_input(pg, pct_inp, "49")
                            pg.wait_for_timeout(200)
                            row_txt = row_loc.inner_text()
                        m_low = re.search(r"(?:低于|不超过|小于)\s*([\d.,]+)\s*₫", row_txt)
                        if m_low:
                            req_max = _parse_vnd(m_low.group(1))
                            if req_max >= 1000:
                                cand = req_max - 100
                                # Also must not exceed 50% off retail!
                                legal_min = (retail_vnd + 1) // 2 if retail_vnd > 0 else 0
                                if floor and cand >= floor and cand >= legal_min:
                                    final_price = cand
                                    _fill_input(pg, price_inp, str(final_price))
                                else:
                                    _turn_off_switch(sw)
                                    res["skipped_floor_skus"].append({
                                        "pid": pid, "sku": sku_label[:50],
                                        "reason": f"14d_floor_or_50pct_cap_conflict(req<{req_max},legal_min={legal_min},floor={floor})",
                                    })
                                    print(f"  [GUARD OFF] {TARGET_PRODUCTS[pid]['label']} [{sku_label[:35]}] (req<{req_max} vs cap/floor)", flush=True)
                                    row_loc.evaluate("el => el.setAttribute('data-wf9i-done', '1')")
                                    continue

                        res["sku_actions"].append({"pid": pid, "label": TARGET_PRODUCTS[pid]["label"], "sku": sku_label[:45], "retail_vnd": retail_vnd, "flash_price_vnd": final_price})
                        print(f"  ✓ Set {TARGET_PRODUCTS[pid]['label']} [{sku_label[:38]}] retail={retail_vnd:,}₫ -> flash≈{final_price:,}₫ (stock={stock_val})", flush=True)
                        row_loc.evaluate("el => el.setAttribute('data-wf9i-done', '1')")

                    if batch["atBottom"]:
                        end_hits += 1
                        if end_hits >= 2:
                            break
                    # Scroll the inner table container if present, otherwise window!
                    pg.evaluate("""() => {
                        const sc = document.querySelector('[data-wf9i-scroller="1"]');
                        if (sc) sc.scrollTop += 340;
                        else window.scrollBy(0, 420);
                    }""")
                    pg.wait_for_timeout(550)

                print(f"[WF9I] Sweep complete: configured={len(res['sku_actions'])} SKUs | skipped/off={len(res['skipped_floor_skus'])} SKUs", flush=True)
                pg.screenshot(path=str(SCRATCH / "wf9i_flash_table_filled.png"))

                # ── STEP 3: Publish (if --publish) & auto-handle any remaining 14d-price-error rows ──
                if publish and res["sku_actions"]:
                    for pub_try in range(4):
                        pub_btn = pg.locator("button:has-text('同意并发布')").last
                        pub_btn.scroll_into_view_if_needed()
                        pub_btn.click(force=True)
                        pg.wait_for_timeout(4500)

                        # Handle confirmation modal if popped
                        c_ok = pg.evaluate("""() => {
                            const btns = Array.from(document.querySelectorAll('[role="dialog"] button, .arco-modal button, .core-modal button')).filter(b => {
                                const t = (b.innerText || '').trim();
                                return (t === '确定' || t === '确认' || t === '发布' || t === '同意并发布' || t === '继续') && !b.disabled;
                            });
                            if (btns.length) { btns[btns.length - 1].click(); return btns[btns.length - 1].innerText.trim(); }
                            return '';
                        }""")
                        if c_ok:
                            print(f"  [Confirm Modal] clicked={c_ok!r}", flush=True)
                            pg.wait_for_timeout(4500)

                        if "/flash-sale/create" not in pg.url or "促销创建成功" in pg.inner_text("body"):
                            res["published"] = True
                            try:
                                if pg.get_by_text("我知道了").count() > 0:
                                    pg.get_by_text("我知道了").first.click()
                                    pg.wait_for_timeout(4000)
                            except Exception:
                                pass
                            break

                        errs = pg.evaluate("""() => Array.from(document.querySelectorAll('[class*="error"], .arco-form-message, .core-form-message, [role="alert"], [style*="color: rgb(245"]'))
                            .map(e => (e.innerText || '').trim()).filter(t => t && t.length < 220).slice(0, 20)""")
                        res["publish_errors"] = errs
                        print(f"  [Publish attempt #{pub_try+1}] url={pg.url[:90]} | errs={errs[:6]}", flush=True)
                        # Check for per-row errors and auto-disable violating SKU rows cleanly!
                        fixed_rows = pg.evaluate("""() => {
                            const fixed = [];
                            for (const row of document.querySelectorAll('[data-wf9i-row]')) {
                                const txt = row.innerText || '';
                                const errEl = row.querySelector('[class*="error"], .arco-form-message, .core-form-message');
                                if ((errEl && (errEl.innerText || '').trim()) || txt.includes('低于') || txt.includes('无效') || txt.includes('必须') || txt.includes('大于')) {
                                    const tag = row.getAttribute('data-wf9i-row');
                                    const sw = document.querySelector(`[data-wf9i-sw="${tag}"]`);
                                    const isOn = sw && (sw.getAttribute('aria-checked') === 'true' || String(sw.className||'').includes('checked'));
                                    if (isOn) {
                                        sw.click();
                                        fixed.push(txt.replace(/\\s+/g,' ').slice(0,110));
                                    }
                                }
                            }
                            return fixed;
                        }""")
                        print(f"  [Auto-fix] Disabled {len(fixed_rows)} error SKU rows: {fixed_rows[:5]}", flush=True)
                        if not fixed_rows:
                            if not errs:
                                res["published"] = True
                            break
                        pg.wait_for_timeout(1200)

                    pg.screenshot(path=str(SCRATCH / "wf9i_flash_after_publish.png"))

                    # ── STEP 4: Mandatory Reload & Verify in Promotions Management List! ──
                    pg.goto(MGMT_URL, wait_until="domcontentloaded", timeout=30000)
                    pg.wait_for_timeout(6500)
                    vtxt = pg.inner_text("body")
                    res["verified"] = (promo_name in vtxt)
                    res["mgmt_matches"] = [ln.strip() for ln in vtxt.splitlines() if promo_name in ln or "秒杀" in ln][:12]
                    pg.screenshot(path=str(SCRATCH / "wf9i_flash_verified_mgmt.png"))
                    print(f"[WF9I] Reload-Verified in Management List: verified={res['verified']} | matches={res['mgmt_matches'][:5]}", flush=True)
            finally:
                pg.close()

    OUT_JSON.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--publish", action="store_true")
    ap.add_argument("--hours", type=int, default=72)
    ap.add_argument("--cdp-port", type=int, default=9222)
    args = ap.parse_args()
    out = run_flash_deal(publish=args.publish, hours=args.hours, cdp_port=args.cdp_port)
    print(json.dumps({k: v for k, v in out.items() if k != "sku_actions"}, ensure_ascii=False, indent=2))
