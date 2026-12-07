#!/usr/bin/env python3
"""WF8 — Profit-Guarded TikTok Shop VN Marketing Campaign Auto-Enroller (CDP 9222).

Enrolls ONLY our 4 Core Hero SKUs (strictly excluding delisted Eagle Nail Clipper
and USB Mini Nightlight!) into boss-approved Green-Light Platform Campaigns with
hard per-SKU profit-floor protection and post-submission verification on
`/promotion/campaign-tools/management`.

Strict safety rules:
- NEVER touches recharge/payment pages.
- NEVER solves/bypasses CAPTCHAs: aborts cleanly if a verification dialog appears.
- NEVER enrolls any SKU whose required campaign price violates the per-SKU hard floor.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import time
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock

# ONLY 4 Core Hero SKUs (delisted 1738967389046670734 & 1738967460431103374 permanently excluded)
CORE4_FLOOR_RULES: dict[str, dict] = {
    "1738679748299097486": {
        "name": "银丝洗碗布",
        # Retail 26k-130k (already includes ~25-35% promo buffer over 19.9k/29.9k)
        "min_ratio_of_retail": 0.48,
        "abs_min_vnd": 11500,
    },
    "1738703397814371726": {
        "name": "淡紫双头修眉刀",
        # Retail 34k-64k (already 2x over 17k/32k target selling price)
        "min_ratio_of_retail": 0.45,
        "abs_min_vnd": 15500,
    },
    "1738967422904927630": {
        "name": "椭圆洗脸扑",
        # Retail 14.9k-36.9k (no inflated buffer -> max 8% discount!)
        "min_ratio_of_retail": 0.92,
        "abs_min_vnd": 13800,
    },
    "1738967337902704014": {
        "name": "7mm笔记本支架",
        # Retail 24.9k-59.9k (no inflated buffer -> max 8% discount!)
        "min_ratio_of_retail": 0.92,
        "abs_min_vnd": 22900,
    },
}

GREEN_LIGHT_CAMPAIGNS: list[dict] = [
    {
        "id": "7707563402555344661",
        "name": "[TikTok Shop 12.12] GATE FOR CAMPAIGN PRODUCT TAG",
        "trim_pct": 0.01,  # only need < retail price
        "note": "零共担成本 · 白嫖 12.12 官方大促徽标与搜索加权",
    },
    {
        "id": "7577659930224920321",
        "name": "【VN】Flash Sale--Daily in Year 2026",
        "trim_pct": 0.025,  # rule: 30d low -2%
        "note": "100%平台赞助最高15%券 + 商城闪购推流 + 达人选品广场精选",
    },
    {
        "id": "7637067912956184321",
        "name": "【VN】Mega Flash Sale Double 12 (3-15/12/2026)",
        "trim_pct": 0.035,  # rule: 30d low -3%
        "note": "100%平台赞助最高26%券(满150k) + 双12与发薪日固定闪购坑位",
    },
    {
        "id": "7709044348129871624",
        "name": "[TikTok Shop 12.12] STANDARD CO-FUNDED VOUCHER",
        "trim_pct": 0.01,
        "note": "常规单0成本(仅满150k+大单触发) + 12.12落地页与优惠渠道曝光",
    },
]

EVIDENCE_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\79917fde-25ef-4bfe-b842-a1bf75f9e863\wf8_evidence")


def _parse_vnd(text: str) -> int | None:
    """Parse Vietnamese currency like '26.000₫' or '14,900' -> 26000."""
    m = re.findall(r"\d[\d\.,]*", text.replace(" ", ""))
    if not m:
        return None
    # Pick largest plausible price number >= 1000
    nums = []
    for tok in m:
        digits = re.sub(r"[^\d]", "", tok)
        if digits:
            val = int(digits)
            if val >= 1000:
                nums.append(val)
    return nums[-1] if nums else None


def _check_captcha(page) -> bool:
    txt = page.inner_text("body")[:1200]
    return ("请完成下列验证后继续" in txt) or ("拖动完成上方拼图" in txt)


def _accept_tc_modals(page):
    for _ in range(6):
        page.wait_for_timeout(1200)
        # Scroll every scrollable container in any visible dialog/overlay to bottom
        page.evaluate("""() => {
            const all = Array.from(document.querySelectorAll('*'));
            for (const el of all) {
                const st = window.getComputedStyle(el);
                if ((st.overflowY === 'auto' || st.overflowY === 'scroll') && el.scrollHeight > el.clientHeight + 20) {
                    const r = el.getBoundingClientRect();
                    if (r.width > 200 && r.height > 100) {
                        el.scrollTop = el.scrollHeight;
                        el.dispatchEvent(new Event('scroll', {bubbles: true}));
                    }
                }
            }
        }""")
        page.wait_for_timeout(800)
        clicked = page.evaluate("""() => {
            const btns = Array.from(document.querySelectorAll('button'));
            for (const b of btns) {
                const t = (b.innerText || '').trim();
                if ((t === '同意' || t === 'Agree' || t === '下一步' || t === '确认并同意' || t === '报名') && !b.disabled) {
                    const r = b.getBoundingClientRect();
                    if (r.width > 20 && r.height > 20) {
                        // Ensure it is inside a dialog/modal (avoid clicking page header buttons)
                        const inModal = b.closest('[role="dialog"], .arco-modal, .core-modal, .pulse-modal, [class*="modal"], [class*="Modal"]');
                        if (inModal) {
                            b.click();
                            return t;
                        }
                    }
                }
            }
            return '';
        }""")
        if not clicked:
            break
        print(f"  [Modal] clicked={clicked!r}", flush=True)
        page.wait_for_timeout(1500)


def _round_100(val: int) -> int:
    return max(1000, (val // 100) * 100)


def enroll_one_campaign(page, camp: dict, dry_run: bool = False) -> dict:
    cid = camp["id"]
    cname = camp["name"]
    trim_pct = camp["trim_pct"]
    print(f"\n=== [WF8] Processing Campaign {cid}: {cname} ===", flush=True)

    # Open campaign detail page and wait explicitly for SPA button to render
    page.goto(f"https://seller-vn.tiktok.com/promotion/campaign/detail/{cid}", wait_until="domcontentloaded", timeout=30000)
    reg_btn = page.locator("button:has-text('报名商品'), button:has-text('立即报名'), button:has-text('管理商品')")
    try:
        reg_btn.first.wait_for(state="visible", timeout=15000)
    except Exception:
        page.wait_for_timeout(2000)
    if _check_captcha(page):
        return {"id": cid, "name": cname, "status": "blocked_captcha"}

    if reg_btn.count() == 0:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(EVIDENCE_DIR / f"err_{cid}_no_reg.png"))
        return {"id": cid, "name": cname, "status": "no_register_button", "snippet": page.inner_text("body")[:300]}
    reg_btn.first.click(force=True)
    page.wait_for_timeout(2000)
    _accept_tc_modals(page)
    page.wait_for_timeout(2500)

    # Step 1: Select 在线报名 -> 下一步 (wait explicitly if on /register/{cid})
    if "/select-online" not in page.url:
        try:
            page.locator("text=在线报名").first.wait_for(state="visible", timeout=10000)
            page.locator("text=在线报名").first.click(force=True)
            page.wait_for_timeout(600)
            page.locator("button:has-text('下一个')").first.click(force=True)
        except Exception:
            pass

    # Wait explicitly for 添加商品 / 选择商品
    add_btn = page.locator("button:has-text('添加商品'), button:has-text('选择商品')")
    try:
        add_btn.first.wait_for(state="visible", timeout=15000)
    except Exception:
        pass
    if add_btn.count() == 0:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(EVIDENCE_DIR / f"err_{cid}_no_add.png"))
        return {"id": cid, "name": cname, "status": "no_add_product_btn", "url": page.url}

    # Check if Core 4 SKUs are ALREADY sitting in the draft table on /select-online!
    page.wait_for_timeout(1500)
    already_in_draft = [pid for pid in CORE4_FLOOR_RULES if pid in (page.inner_text("body") or "")]
    selected_ids = {"picked": list(already_in_draft), "skipped": []}
    if len(already_in_draft) < len(CORE4_FLOOR_RULES):
        add_btn.first.click(force=True)
        page.wait_for_timeout(3000)

        # Inside product picker modal, check ONLY our 4 Core Hero SKU rows that are enabled!
        pick_res = page.evaluate("""(coreIds) => {
            const picked = [];
            const skipped = [];
            const modals = Array.from(document.querySelectorAll('[role="dialog"], .arco-modal, .core-modal, [class*="modal"]'));
            const modal = modals.length ? modals[modals.length - 1] : document;
            const rows = Array.from(modal.querySelectorAll('tbody tr, [role="row"]'));
            for (const r of rows) {
                const txt = r.innerText || '';
                const hitId = coreIds.find(id => txt.includes(id));
                if (!hitId) continue;
                const cb = r.querySelector('input[type="checkbox"]');
                const lbl = r.querySelector('label, .arco-checkbox, .core-checkbox');
                if (cb && cb.disabled) {
                    skipped.push({id: hitId, reason: 'disabled_ineligible'});
                    continue;
                }
                if (cb && !cb.checked) {
                    if (lbl) lbl.click();
                    else cb.click();
                } else if (!cb && lbl) {
                    lbl.click();
                }
                picked.push(hitId);
            }
            return {picked, skipped};
        }""", list(CORE4_FLOOR_RULES.keys()))
        selected_ids["picked"] = sorted(set(selected_ids["picked"] + pick_res["picked"]))
        selected_ids["skipped"] = pick_res["skipped"]
        print(f"  [Picker] picked_new={pick_res['picked']} draft={already_in_draft} skipped={pick_res['skipped']}", flush=True)

        if pick_res["picked"]:
            confirm_add = page.evaluate("""() => {
                const modals = Array.from(document.querySelectorAll('[role="dialog"], .arco-modal, .core-modal, [class*="modal"]'));
                const m = modals.length ? modals[modals.length - 1] : document;
                const btns = Array.from(m.querySelectorAll('button'));
                for (const b of btns) {
                    const t = (b.innerText || '').trim();
                    if ((t === '添加' || t === '确认' || t === '确定') && !b.disabled) {
                        b.click();
                        return t;
                    }
                }
                return '';
            }""")
            print(f"  [Picker confirm] clicked={confirm_add!r}", flush=True)
            page.wait_for_timeout(3500)
        else:
            # Close modal cleanly; proceed ONLY if draft already had products
            cancel = page.locator("[role='dialog'] button:has-text('取消'), .arco-modal button:has-text('取消')")
            if cancel.count() > 0:
                cancel.first.click(force=True)
                page.wait_for_timeout(1200)
            if not already_in_draft:
                return {"id": cid, "name": cname, "status": "no_eligible_core4_skus", **selected_ids}
    else:
        print(f"  [Draft Ready] All {len(already_in_draft)} Core 4 SKUs already in draft table!", flush=True)

    # Expand all SKU rows if collapsed ("展开" / chevron)
    page.evaluate("""() => {
        document.querySelectorAll('button, span').forEach(el => {
            const t = (el.innerText || '').trim();
            if (t === '展开' || t.includes('展开全部')) el.click();
        });
    }""")
    page.wait_for_timeout(1200)

    # Inspect ALL visible price inputs (TikTok uses div-based rows, NOT just tbody tr!)
    # TikTok automatically pre-fills the optimal minimum-discount recommended price (e.g. retail - 1₫ for 12.12 Tag Gate)!
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(EVIDENCE_DIR / f"pre_fill_{cid}.png"))

    fill_report = page.evaluate("""(args) => {
        const {rules} = args;
        const filled = [];
        const violations = [];

        function parseNums(str) {
            const matches = (str || '').replace(/\\s+/g, '').match(/\\d[\\d\\.,]*/g) || [];
            const vals = [];
            for (const m of matches) {
                const d = m.replace(/[^\\d]/g, '');
                if (d && parseInt(d, 10) >= 1000) vals.push(parseInt(d, 10));
            }
            return vals;
        }

        // Scroll through list slightly to render any lazy items
        const allInputs = Array.from(document.querySelectorAll('input')).filter(el => {
            if (el.disabled || el.type === 'checkbox' || el.type === 'radio' || el.type === 'hidden') return false;
            const r = el.getBoundingClientRect();
            if (r.width < 30 || r.height < 16) return false;
            // Must look like a price input (either has numeric value or sits inside a row containing ₫)
            let p = el.parentElement;
            for (let i = 0; i < 6 && p; i++) {
                if ((p.innerText || '').includes('₫')) return true;
                p = p.parentElement;
            }
            return false;
        });

        // Map each input to its closest product block ID and retail price
        let lastPid = '';
        const bodyText = document.body.innerText || '';
        for (const inp of allInputs) {
            const rawVal = (inp.value || '').replace(/[^\\d]/g, '');
            const curVal = rawVal ? parseInt(rawVal, 10) : 0;

            // Climb up to find row text & product ID
            let rowEl = inp.parentElement;
            let rowTxt = '';
            let pid = '';
            for (let i = 0; i < 10 && rowEl; i++) {
                const t = rowEl.innerText || '';
                if (!rowTxt && t.includes('₫') && t.length > 20 && t.length < 400) {
                    rowTxt = t;
                }
                for (const k of Object.keys(rules)) {
                    if (t.includes(k)) { pid = k; break; }
                }
                if (pid) break;
                rowEl = rowEl.parentElement;
            }
            if (!pid) pid = lastPid;
            else lastPid = pid;

            const nums = parseNums(rowTxt);
            const retail = nums.length ? nums[0] : curVal;
            const rule = rules[pid] || {name: 'unknown', min_ratio_of_retail: 0.90, abs_min_vnd: 12000};
            const floor = Math.max(Math.ceil(retail * rule.min_ratio_of_retail), rule.abs_min_vnd);

            if (curVal <= 0) {
                violations.push({pid, retail, curVal, floor, reason: 'empty_price_input', rowSnippet: rowTxt.replace(/\\n+/g, ' | ').slice(0, 140)});
            } else if (curVal < floor) {
                violations.push({pid, retail, curVal, floor, reason: 'below_profit_floor', rowSnippet: rowTxt.replace(/\\n+/g, ' | ').slice(0, 140)});
            } else {
                filled.push({pid, retail, target: curVal, floor, discountPct: retail > 0 ? Math.round((1 - curVal / retail) * 1000) / 10 : 0});
            }
        }
        return {filled, violations, inputCount: allInputs.length};
    }""", {"rules": CORE4_FLOOR_RULES})

    print(f"  [Price Audit] valid_prefilled={len(fill_report['filled'])} violations={len(fill_report['violations'])} inputs={fill_report['inputCount']}", flush=True)
    for f in fill_report["filled"][:16]:
        print(f"    ✓ {f['pid']} retail={f['retail']:,}₫ -> campaign={f['target']:,}₫ (-{f['discountPct']}% | floor={f['floor']:,}₫)", flush=True)
    for v in fill_report["violations"]:
        print(f"    ⚠️ FLOOR BLOCKED {v['pid']}: retail={v['retail']:,}₫ cur={v['curVal']:,}₫ < floor={v['floor']:,}₫ ({v['reason']})", flush=True)

    page.wait_for_timeout(1000)
    page.screenshot(path=str(EVIDENCE_DIR / f"post_fill_{cid}.png"))

    if dry_run:
        return {"id": cid, "name": cname, "status": "dry_run_ok", **selected_ids, **fill_report}

    if fill_report["violations"]:
        return {"id": cid, "name": cname, "status": "skipped_floor_violation", **selected_ids, **fill_report}

    if not fill_report["filled"]:
        return {"id": cid, "name": cname, "status": "no_price_inputs_found", **selected_ids, **fill_report}

    # Click 提交
    submitted = page.evaluate("""() => {
        const btns = Array.from(document.querySelectorAll('button'));
        for (const b of btns) {
            const t = (b.innerText || '').trim();
            if ((t === '提交' || t === '提交报名' || t === '确认提交') && !b.disabled) {
                const r = b.getBoundingClientRect();
                if (r.width > 0 && r.height > 0) {
                    b.click();
                    return t;
                }
            }
        }
        return '';
    }""")
    print(f"  [Submit] clicked={submitted!r}", flush=True)
    page.wait_for_timeout(2500)
    # Check if secondary confirmation modal popped up
    confirm2 = page.evaluate("""() => {
        const modals = Array.from(document.querySelectorAll('[role="dialog"], .arco-modal, .core-modal'));
        if (!modals.length) return '';
        const m = modals[modals.length - 1];
        const btns = Array.from(m.querySelectorAll('button'));
        for (const b of btns) {
            const t = (b.innerText || '').trim();
            if ((t === '确认' || t === '确定' || t === '提交' || t === '确认提交') && !b.disabled) {
                b.click();
                return t;
            }
        }
        return '';
    }""")
    if confirm2:
        print(f"  [Submit Confirm2] clicked={confirm2!r}", flush=True)
        page.wait_for_timeout(3500)

    page.screenshot(path=str(EVIDENCE_DIR / f"after_submit_{cid}.png"))
    after_txt = page.inner_text("body")[:800]
    return {
        "id": cid,
        "name": cname,
        "status": "submitted" if submitted else "submit_btn_disabled",
        "submitted_btn": submitted,
        "confirm2": confirm2,
        "filled_count": len(fill_report["filled"]),
        "picked": selected_ids["picked"],
        "skipped": selected_ids["skipped"],
        "after_snippet": after_txt[:300],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", default="", help="Comma-separated campaign IDs to run")
    args = ap.parse_args()

    only_set = {x.strip() for x in args.only.split(",") if x.strip()}
    targets = [c for c in GREEN_LIGHT_CAMPAIGNS if not only_set or c["id"] in only_set]

    results = []
    with acquire_cdp_lock("wf8_campaigns", wait_timeout_s=180):
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
            ctx = browser.contexts[0]
            page = ctx.new_page()
            try:
                for camp in targets:
                    try:
                        r = enroll_one_campaign(page, camp, dry_run=args.dry_run)
                    except Exception as exc:
                        r = {"id": camp["id"], "name": camp["name"], "status": "error", "error": str(exc)}
                        print(f"  [ERROR] {camp['id']}: {exc}", flush=True)
                    results.append(r)

                # Mandatory Post-Action Verification on Campaign Management Page (AGENTS.md Hard Rule #3)
                page.goto("https://seller-vn.tiktok.com/promotion/campaign-tools/management", wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(4500)
                EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(EVIDENCE_DIR / "99_verified_management.png"))
                mgmt_txt = page.inner_text("body")[:2500]
                print("\n=== [VERIFICATION] /promotion/campaign-tools/management ===", flush=True)
                print(mgmt_txt, flush=True)
            finally:
                page.close()

    out = ROOT / "config/wf8_campaigns_last_run.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== WF8 DONE -> {out} ===", flush=True)


if __name__ == "__main__":
    main()
