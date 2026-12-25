#!/usr/bin/env python3
"""WF12B: Create Single-Product GMV Max Pro Campaign (Kim Cát Tâm Điện, CDP 9222).

Strictly enforces:
  - ROI target >= 2.0 (guardrail floor)
  - Controlled daily budget (default 100,000 VND for new SKU cold-start)
  - Mode: GMV Max Pro -> 总收入（原模式） -> 选定商品 (single SKU)
  - Logs to config/ops_change_log.json & verifies campaign is live after reload.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
try:
    import silent_win  # noqa: F401
except Exception:
    pass
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser
import guardrails
from playwright.sync_api import sync_playwright

CREATE_URL = "https://seller-vn.tiktok.com/ads-creation/creation?shop_region=VN&mpa=1"
DASH_URL = "https://seller-vn.tiktok.com/ads-creation/dashboard?shop_region=VN"


def _set_input_value(page, el_handle, val: str) -> None:
    page.evaluate(
        """([el, v]) => {
            const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
            el.focus();
            setter.call(el, v);
            el.dispatchEvent(new Event('input', {bubbles: true, composed: true}));
            el.dispatchEvent(new Event('change', {bubbles: true, composed: true}));
            el.blur();
        }""",
        [el_handle, val],
    )


def create_single_sku_gmvmax(
    product_id: str,
    campaign_name: str,
    roi_target: float = 3.4,
    daily_budget_vnd: int = 100000,
    dry_run: bool = False,
    cdp_port: int = 9222,
    allow_below_3: bool = False,
) -> dict:
    # Boss Directive (2026-12-25 16:38): New-SKU GMV Max ROI floor MUST be 3.0-4.0 ("新品投产都先设置3-4吧 2容易亏钱")!
    min_floor = 2.0 if allow_below_3 else 3.0
    if roi_target < min_floor:
        raise ValueError(f"GUARDRAIL BLOCK: roi_target={roi_target} < {min_floor} floor! (Boss directive: new SKUs must start at ROI 3.0-4.0)")
    if daily_budget_vnd < 50000 or daily_budget_vnd > 500000:
        raise ValueError(f"GUARDRAIL BLOCK: daily_budget_vnd={daily_budget_vnd} outside safe [50000, 500000]")

    ev_dir = ROOT / "config" / "logs"
    ev_dir.mkdir(parents=True, exist_ok=True)

    with acquire_cdp_lock("WF12B_CREATE", wait_timeout_s=180, port=cdp_port), sync_playwright() as p:
        ensure_cdp_browser(port=cdp_port)
        br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=30000)
        ctx = br.contexts[0]
        pg = ctx.new_page()
        try:
            pg.goto(DASH_URL, wait_until="domcontentloaded", timeout=35000)
            pg.wait_for_timeout(5000)
            cbtn = pg.get_by_text("创建 GMV Max 广告", exact=False)
            if cbtn.count() > 0:
                cbtn.first.click(timeout=8000)
                pg.wait_for_timeout(5500)
            else:
                pg.goto(CREATE_URL, wait_until="domcontentloaded", timeout=35000)
                pg.wait_for_timeout(6500)

            # 1) Select 总收入（原模式） so ROI target + daily budget cap are strictly enforced
            gross_card = pg.get_by_text("总收入（原模式）", exact=False).first
            gross_card.click(timeout=12000)
            pg.wait_for_timeout(2500)

            # 2) Select 选定商品 and pick our target product_id
            sel_prod = pg.get_by_text("选定商品", exact=False).first
            sel_prod.scroll_into_view_if_needed(timeout=12000)
            sel_prod.click(timeout=8000)
            pg.wait_for_timeout(2000)

            # Click 添加商品 / 选择商品 button if modal doesn't open immediately
            for btn_txt in ("添加商品", "选择商品"):
                loc = pg.locator("button").filter(has_text=btn_txt)
                if loc.count() > 0:
                    try:
                        loc.first.click(timeout=5000)
                        pg.wait_for_timeout(2000)
                        break
                    except Exception:
                        pass

            # Search product_id in visible modal search box (never hidden TikTok username input!)
            search_inp = None
            cand_inps = pg.locator("input[placeholder*='商品'], input[placeholder*='ID'], input[placeholder*='搜索']")
            for si in range(cand_inps.count()):
                el = cand_inps.nth(si)
                try:
                    ph = el.get_attribute("placeholder") or ""
                    if "用户名" in ph or "TikTok" in ph:
                        continue
                    bb = el.bounding_box()
                    if bb and bb["width"] > 80 and bb["height"] > 15:
                        search_inp = el
                except Exception:
                    continue
            if search_inp is not None:
                search_inp.fill(product_id)
                search_inp.press("Enter")
                pg.wait_for_timeout(2500)

            # Check the product row checkbox matching product_id (or first visible product checkbox in drawer)
            picked = pg.evaluate(
                """(pid) => {
                    const rows = Array.from(document.querySelectorAll('tr, [role="row"]')).filter(r => (r.innerText || '').includes(pid));
                    for (const r of rows) {
                        const cb = r.querySelector('input[type="checkbox"], [role="checkbox"], .arco-checkbox');
                        if (cb) {
                            if (cb.tagName === 'INPUT' ? !cb.checked : !cb.className.includes('checked')) cb.click();
                            return 'matched_pid';
                        }
                    }
                    return 'none';
                }""",
                product_id,
            )
            print(f"  [Product Select] pid={product_id} -> {picked}", flush=True)
            pg.wait_for_timeout(1200)

            # Confirm the bottom drawer ("选择商品" -> teal "确认" button)
            confirm_btn = pg.get_by_role("button", name="确认").last
            if confirm_btn.count() > 0:
                confirm_btn.click(timeout=5000)
                pg.wait_for_timeout(2500)

            # Dismiss optional onboarding tour tooltip ("跳过")
            skip_loc = pg.get_by_text("跳过", exact=True)
            if skip_loc.count() > 0:
                try:
                    skip_loc.first.click(force=True, timeout=1500)
                except Exception:
                    pass

            # 3) Fill ROI target, Daily Budget, and Campaign Name (battle-tested WF12 exact numeric scan!)
            pg.evaluate("() => document.querySelectorAll('div').forEach(d => { const st = getComputedStyle(d); if ((st.overflowY === 'auto' || st.overflowY === 'scroll') && d.scrollHeight > d.clientHeight + 200) d.scrollTop = 750; })")
            pg.wait_for_timeout(1200)

            filled = pg.evaluate(
                """({roiStr, budStr, cname}) => {
                    const res = {roi: null, budget_box: null, name: null};
                    const inputs = [];
                    function scan(root) {
                        for (const el of root.querySelectorAll('*')) {
                            if (el.shadowRoot) scan(el.shadowRoot);
                            if (el.tagName === 'INPUT' && (el.type === 'text' || !el.type || el.type === 'number')) {
                                inputs.push(el);
                            }
                        }
                    }
                    scan(document);
                    const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
                    const setVal = (el, v) => {
                        el.scrollIntoView({block: 'center'});
                        el.focus();
                        setter.call(el, v);
                        el.dispatchEvent(new Event('input', {bubbles: true, composed: true}));
                        el.dispatchEvent(new Event('change', {bubbles: true, composed: true}));
                        el.blur();
                    };
                    for (const inp of inputs) {
                        const r = inp.getBoundingClientRect();
                        if (r.width < 30 || r.height < 14 || r.x > 950) continue;
                        const v = (inp.value || '').trim();
                        const numClean = v.replace(/,/g, '');
                        if (!res.roi && /^\d+(\.\d+)?$/.test(numClean) && parseFloat(numClean) >= 0.5 && parseFloat(numClean) <= 20) {
                            setVal(inp, roiStr);
                            res.roi = {old: v, now: roiStr};
                            continue;
                        }
                        if (!res.budget_box && /^\d[\d,]*$/.test(v) && parseInt(numClean, 10) >= 50000 && parseInt(numClean, 10) <= 500000000) {
                            setVal(inp, budStr);
                            res.budget_box = {old: v, now: budStr};
                            continue;
                        }
                        if (!res.name && v.includes('GMV Max')) {
                            setVal(inp, cname);
                            res.name = {old: v, now: cname};
                        }
                    }
                    return res;
                }""",
                {"roiStr": f"{roi_target:.1f}", "budStr": str(daily_budget_vnd), "cname": campaign_name},
            )
            if filled.get("budget_box"):
                # Also re-scroll budget input into center and commit via keyboard in case React masks numeric input
                bb = pg.evaluate(
                    """(budStr) => {
                        let target = null;
                        function scan(root) {
                            for (const el of root.querySelectorAll('*')) {
                                if (el.shadowRoot) scan(el.shadowRoot);
                                if (!target && el.tagName === 'INPUT') {
                                    const v = (el.value || '').replace(/,/g, '').trim();
                                    if (v === budStr || (v.length >= 5 && /^\d+$/.test(v) && parseInt(v,10) >= 50000 && parseInt(v,10) <= 500000000)) {
                                        target = el;
                                    }
                                }
                            }
                        }
                        scan(document);
                        if (!target) return null;
                        target.scrollIntoView({block: 'center'});
                        const r = target.getBoundingClientRect();
                        return {x: Math.round(r.x + 50), y: Math.round(r.y + r.height / 2)};
                    }""",
                    str(daily_budget_vnd),
                )
                if bb:
                    pg.wait_for_timeout(300)
                    pg.mouse.click(bb["x"], bb["y"])
                    pg.wait_for_timeout(250)
                    pg.keyboard.press("Control+a")
                    pg.keyboard.type(str(daily_budget_vnd), delay=35)
                    pg.keyboard.press("Tab")
                    pg.wait_for_timeout(3500)
                filled["budget"] = {"old": filled["budget_box"]["old"], "now": str(daily_budget_vnd)}

            # Turn OFF TikTok's default '促销日' toggle so promo-day discounts NEVER secretly drop ROI below 3.0!
            pg.evaluate(
                """() => {
                    function scanBlocks(root) {
                        const hits = [];
                        for (const el of root.querySelectorAll('*')) {
                            if (el.shadowRoot) hits.push(...scanBlocks(el.shadowRoot));
                            const txt = (el.innerText || '');
                            if (txt.includes('促销日') && (txt.includes('高意向') || txt.includes('预估总收入')) && txt.length < 400) {
                                const sw = el.querySelector('[role="switch"], button[aria-checked], input[type="checkbox"], [class*="switch"]');
                                if (sw) hits.push({sw, len: txt.length});
                            }
                        }
                        return hits;
                    }
                    const hits = scanBlocks(document);
                    if (!hits.length) return;
                    hits.sort((a, b) => a.len - b.len);
                    const sw = hits[0].sw;
                    const on = sw.getAttribute('aria-checked') === 'true' || sw.checked === true || /checked|active/i.test(String(sw.className || ''));
                    if (on) { sw.scrollIntoView({block: 'center'}); sw.click(); }
                }"""
            )
            pg.wait_for_timeout(800)

            # Read back LIVE DOM input values + right-hand summary card BEFORE clicking Publish!
            readback = pg.evaluate(
                """() => {
                    const vals = [];
                    function scan(root) {
                        for (const el of root.querySelectorAll('*')) {
                            if (el.shadowRoot) scan(el.shadowRoot);
                            if (el.tagName === 'INPUT') {
                                const v = (el.value || '').trim();
                                if (v) vals.push(v);
                            }
                        }
                    }
                    scan(document);
                    const cards = Array.from(document.querySelectorAll('div')).filter(d => (d.innerText || '').includes('预算') && (d.innerText || '').includes('ROI') && d.innerText.length < 400);
                    return {vals, summary: cards.length ? cards[cards.length - 1].innerText.replace(/\\n+/g, ' | ') : ''};
                }"""
            )
            summary_txt = readback["summary"]
            live_vals = readback["vals"]
            print("  [Form Fill]", json.dumps(filled, ensure_ascii=False), flush=True)
            print("  [Live Readback]", live_vals, flush=True)
            print("  [Summary Check]", summary_txt, flush=True)
            pre_shot = ev_dir / f"wf12b_pre_publish_{product_id}.png"
            pg.screenshot(path=str(pre_shot), full_page=True)

            bud_formatted = f"{daily_budget_vnd:,}"
            roi_formatted = f"{roi_target:.1f}"
            dom_ok = (bud_formatted in live_vals or str(daily_budget_vnd) in live_vals) and (roi_formatted in live_vals) and ("6,000,000" not in live_vals)
            published = False
            if not dry_run and picked != "none" and dom_ok:
                pub_btn = pg.get_by_role("button", name="发布").last
                pub_btn.scroll_into_view_if_needed()
                pub_btn.click(timeout=8000)
                # Wait up to 20s for TikTok's submit spinner to finish redirecting to dashboard (or show confirm modal)
                try:
                    pg.wait_for_url("**/ads-creation/dashboard**", timeout=20000)
                except Exception:
                    for ok_txt in ("确认", "确定", "继续发布", "仍然发布", "发布"):
                        mb = pg.locator("[role='dialog'] button, .arco-modal button, .theme-arco-modal button").filter(has_text=ok_txt)
                        if mb.count() > 0:
                            try:
                                mb.last.click(timeout=4000)
                                pg.wait_for_timeout(5000)
                            except Exception:
                                pass
                    pg.wait_for_timeout(6000)
                after_pub_shot = ev_dir / f"wf12b_after_pub_{product_id}.png"
                pg.screenshot(path=str(after_pub_shot))
                published = True

            # Verify on dashboard reload
            pg.goto(DASH_URL, wait_until="domcontentloaded", timeout=35000)
            pg.wait_for_timeout(6000)
            dash_txt = pg.evaluate("() => document.body.innerText")
            verified = campaign_name in dash_txt or product_id in dash_txt
            post_shot = ev_dir / f"wf12b_post_dash_{product_id}.png"
            pg.screenshot(path=str(post_shot))

            out = {
                "ok": bool(verified if not dry_run else True),
                "dry_run": dry_run,
                "product_id": product_id,
                "campaign_name": campaign_name,
                "roi_target": roi_target,
                "daily_budget_vnd": daily_budget_vnd,
                "picked": picked,
                "filled": filled,
                "published": published,
                "verified_on_dashboard": verified,
                "pre_shot": str(pre_shot),
                "post_shot": str(post_shot),
            }
            if published and verified:
                try:
                    guardrails.log_change(
                        actor="wf12b_create_gmvmax_campaign",
                        shop="Kim Cát Tâm Điện",
                        action="create_campaign",
                        target=campaign_name,
                        before="none",
                        after=f"pid={product_id} roi={roi_target} budget={daily_budget_vnd}",
                    )
                except Exception:
                    pass
            print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
            return out
        finally:
            try:
                pg.close()
            except Exception:
                pass


def main():
    ap = argparse.ArgumentParser(description="WF12B Create Guarded Single-SKU GMV Max Campaign")
    ap.add_argument("--product-id", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--roi", type=float, default=3.4)
    ap.add_argument("--budget", type=int, default=100000)
    ap.add_argument("--allow-below-3", action="store_true", help="Explicit override below Boss 3.0 new-SKU ROI floor")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--cdp-port", type=int, default=9222)
    args = ap.parse_args()
    res = create_single_sku_gmvmax(
        product_id=args.product_id,
        campaign_name=args.name,
        roi_target=args.roi,
        daily_budget_vnd=args.budget,
        dry_run=args.dry_run,
        cdp_port=args.cdp_port,
        allow_below_3=args.allow_below_3,
    )
    sys.exit(0 if res.get("ok") else 1)


if __name__ == "__main__":
    main()
