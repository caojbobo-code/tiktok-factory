#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WF9D Step 4A: Apply Gió Mát 7K-Order Pricing & Reserve-SKU Architecture to All 5 Live Kim Cát Products (CDP 9222).

Boss's explicit directive:
  "去模仿它把 价格标高 然后打折 预留sku 报名免运费的活动 还有你提的 1 2 3 4 5 全干"
  "先预留sku 高价就可以了 保证我的收到的 钱是不变的就可以了"

Changes applied (then reload-verified on every single product per AGENTS.md Rule #3):
  1. 洗脸扑 (1738967422904927630):
       - 2x list prices (for immediate -50% Product Discount -> 17K / 29K / 39K net, covering VXP 0.75% + 2% review coupon!)
       - Rename 3-pack -> `3 miếng: xanh + vàng + tím - Nên mua`
       - Add reserve high-price SKU `stock=0`: `3 miếng (Dự phòng)` @ 90,000₫ (-50% = 45K, +15.4% campaign buffer)
  2. 笔记本支架 (1738967337902704014):
       - Fix structural -¥2.02 bleed at 24.9K! 2x list prices -> 74,000₫ (-50%=37K) / 118,000₫ (-50%=59K)
       - Rename `2 Đôi Màu Bạc` -> `2 Đôi Màu Bạc - Nên mua`
       - Add reserve high-price SKU `stock=0`: `2 Đôi (Dự phòng)` @ 138,000₫ (-50% = 69K, +16.9% campaign buffer)
  3. 浴室魔力擦 V4 (1739046218178463118):
       - 2x list prices -> 44,000₫ (-50%=22K) / 74,000₫ (-50%=37K) / 98,000₫ (-50%=49K)
       - Rename `Combo 2 miếng` -> `Combo 2 miếng - Nên mua`
       - Add reserve high-price SKU `stock=0`: `Bộ 3 miếng (Dự phòng)` @ 114,000₫ (-50% = 57K, +16.3% campaign buffer)
  4. 银丝洗碗布 (1738679748299097486) [already -50% active!]:
       - Set `combo 5 miếng khăn rửa chén` (H5, 13K bleed) stock -> `0`!
       - Keep winning active prices (50K/68K/130K -> 25K/34K/65K) intact!
       - Rename `combo 50 miếng khăn rửa chén` -> `combo 50 miếng khăn rửa chén - Nên mua`
       - Add reserve high-price SKUs `stock=0`:
           `combo 20 miếng (Dự phòng)` @ 78,000₫ (-50%=39K, +14.7% buffer)
           `combo 50 miếng (Dự phòng)` @ 150,000₫ (-50%=75K, +15.4% buffer)
  5. 双头修眉刀 (1738703397814371726) [already -50% active!]:
       - Keep winning active prices (34K/64K -> 17K/32K) intact!
       - Rename `1 màu hông + 1 màu xanh` -> `1 màu hông + 1 màu xanh - Nên mua`
       - Add reserve high-price SKUs `stock=0`:
           `2 cây (Dự phòng)` @ 74,000₫ (-50%=37K, +15.6% buffer)
           `Combo 3 cây - Nên mua` @ 96,000₫ (-50%=48K, stock=0 ready for Mega Campaign / profit-ladder launch)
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

PLANS = [
    {
        "pid": "1738967422904927630",
        "name": "洗脸扑",
        "renames": {
            "3 miếng: xanh + vàng + tím": "3 miếng: xanh + vàng + tím - Nên mua",
        },
        "add_options": [
            {"label": "3 miếng (Dự phòng)", "stock": 0, "price": 90000, "sku": "KC-SP-3DP"},
        ],
        "row_updates": [
            {"match": "1 miếng xanh lá", "price": 34000},
            {"match": "1 miếng vàng", "price": 34000},
            {"match": "2 miếng", "price": 58000},
            {"match": "3 miếng: xanh", "price": 78000},
        ],
    },
    {
        "pid": "1738967337902704014",
        "name": "笔记本支架",
        "renames": {
            "2 Đôi Màu Bạc": "2 Đôi Màu Bạc - Nên mua",
        },
        "add_options": [
            {"label": "2 Đôi (Dự phòng)", "stock": 0, "price": 138000, "sku": "KC-LS-2DP"},
        ],
        "row_updates": [
            {"match": "1 đôi màu bạc, 1 đôi màu đen", "price": 118000},
            {"match": "1 Đôi Màu Bạc", "exclude": "màu đen", "price": 74000},
            {"match": "1 Đôi Màu Đen", "exclude": "màu bạc", "price": 74000},
            {"match": "2 Đôi Màu Đen", "price": 118000},
            {"match": "2 Đôi Màu Bạc", "price": 118000},
        ],
    },
    {
        "pid": "1739046218178463118",
        "name": "浴室魔力擦 V4",
        "renames": {
            "Combo 2 miếng": "Combo 2 miếng - Nên mua",
        },
        "add_options": [
            {"label": "Bộ 3 miếng (Dự phòng)", "stock": 0, "price": 114000, "sku": "KC-ME-3DP"},
        ],
        "row_updates": [
            {"match": "Gói 1 miếng", "price": 44000},
            {"match": "Combo 2 miếng", "price": 74000},
            {"match": "Bộ 3 miếng", "exclude": "Dự phòng", "price": 98000},
        ],
    },
    {
        "pid": "1738679748299097486",
        "name": "银丝洗碗布",
        "renames": {
            "combo 50 miếng khăn rửa chén": "combo 50 miếng khăn rửa chén - Nên mua",
        },
        "add_options": [
            {"label": "combo 20 miếng (Dự phòng)", "stock": 0, "price": 78000, "sku": "H20-DP"},
            {"label": "combo 50 miếng (Dự phòng)", "stock": 0, "price": 150000, "sku": "H50-DP"},
        ],
        "row_updates": [
            {"match": "combo 5 miếng", "stock": 0},
        ],
    },
    {
        "pid": "1738703397814371726",
        "name": "双头修眉刀",
        "renames": {
            "1 màu hông + 1 màu xanh": "1 màu hông + 1 màu xanh - Nên mua",
        },
        "add_options": [
            {"label": "2 cây (Dự phòng)", "stock": 0, "price": 74000, "sku": "DTLM-2DP"},
            {"label": "Combo 3 cây - Nên mua", "stock": 0, "price": 96000, "sku": "DTLM-3DP"},
        ],
        "row_updates": [],
    },
]


def _set_input_value(pg, locator, val_str: str):
    locator.scroll_into_view_if_needed(timeout=4000)
    locator.click(force=True)
    pg.wait_for_timeout(120)
    pg.keyboard.press("Control+A")
    pg.keyboard.press("Backspace")
    pg.wait_for_timeout(100)
    locator.fill(val_str)
    pg.keyboard.press("Tab")
    pg.wait_for_timeout(200)


def _scroll_to_variants(pg):
    pg.evaluate("""() => {
        const el = Array.from(document.querySelectorAll('div, h2, h3, span')).find(
            e => (e.innerText || '').trim() === '商品变量' || (e.innerText || '').trim() === '变体列表'
        );
        if (el) el.scrollIntoView({block: 'start'});
    }""")
    pg.wait_for_timeout(800)


def _read_table_rows(pg) -> list[dict]:
    return pg.evaluate("""() => {
        return Array.from(document.querySelectorAll('table tbody tr')).map((tr, idx) => {
            const textInps = Array.from(tr.querySelectorAll('input')).filter(i => i.type !== 'file' && i.type !== 'checkbox');
            return {
                idx,
                label: (tr.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 90),
                stock: textInps[0] ? textInps[0].value : '',
                price: textInps[1] ? textInps[1].value : '',
                sku: textInps[2] ? textInps[2].value : '',
                price_disabled: textInps[1] ? textInps[1].disabled : true
            };
        });
    }""")


def update_one_product(pg, plan: dict) -> dict:
    pid = plan["pid"]
    url = f"https://seller-vn.tiktok.com/product/edit/{pid}"
    print(f"\n=== [{plan['name']} | {pid}] Opening {url} ===", flush=True)
    pg.goto(url, wait_until="domcontentloaded", timeout=30000)
    pg.wait_for_timeout(6000)
    btxt0 = pg.inner_text("body")
    if "按住左边按钮" in btxt0 or "请完成下列验证" in btxt0 or pg.locator("iframe[src*='captcha']").count() > 0:
        print(f"  [CAPTCHA_BLOCKED] Stopped cleanly on {pid}", flush=True)
        return {"pid": pid, "name": plan["name"], "captcha_blocked": True, "saved": False}
    _scroll_to_variants(pg)

    out = {"pid": pid, "name": plan["name"], "renamed": [], "added": [], "updated_rows": [], "saved": False, "verified_rows": []}

    # 1. Rename hero profit SKU options (add "- Nên mua")
    for old_lbl, new_lbl in plan.get("renames", {}).items():
        # Find option input whose current value matches old_lbl (and isn't already renamed!)
        opt_inputs = pg.locator("input[type='text'], input:not([type])")
        renamed_flag = False
        for i in range(opt_inputs.count()):
            inp = opt_inputs.nth(i)
            try:
                if not inp.is_visible() or inp.is_disabled():
                    continue
                cur = (inp.input_value() or "").strip()
                if cur == new_lbl:
                    renamed_flag = True
                    out["renamed"].append(f"already:{new_lbl}")
                    break
                if cur == old_lbl:
                    _set_input_value(pg, inp, new_lbl)
                    renamed_flag = True
                    out["renamed"].append(f"{old_lbl} -> {new_lbl}")
                    print(f"  ✓ 重命名选项: {old_lbl} -> {new_lbl}", flush=True)
                    break
            except Exception:
                continue
        if not renamed_flag:
            print(f"  [note] 选项 '{old_lbl}' 未匹配或已改名", flush=True)

    # 2. Add Reserve High-Price SKUs (stock = 0) via "+ 添加选项"
    for add_spec in plan.get("add_options", []):
        lbl = add_spec["label"]
        # Check if already present in table
        cur_rows = _read_table_rows(pg)
        if any(lbl.lower() in r["label"].lower() for r in cur_rows):
            out["added"].append(f"already:{lbl}")
            print(f"  [skip] 预留SKU '{lbl}' 已存在", flush=True)
            continue
        add_btn = pg.locator("button:has-text('添加选项'), span:has-text('添加选项'), div:has-text('添加选项')").last
        # Use exact text match for "+ 添加选项"
        add_exact = pg.get_by_text("添加选项", exact=False).first
        if add_exact.count() > 0:
            add_exact.scroll_into_view_if_needed()
            add_exact.click(force=True)
            pg.wait_for_timeout(800)
            # Find the newly created empty option input (right above "添加选项")
            filled_new = pg.evaluate("""(lbl) => {
                const addEl = Array.from(document.querySelectorAll('span, div, button')).find(e => (e.innerText || '').trim().includes('添加选项') && e.children.length === 0);
                if (!addEl) return -1;
                const addTop = addEl.getBoundingClientRect().top;
                const cands = Array.from(document.querySelectorAll('input')).filter(i => {
                    const r = i.getBoundingClientRect();
                    return r.width > 120 && r.top > 100 && r.top < addTop + 20 && !i.disabled && (i.value || '').trim() === '';
                }).sort((a, b) => b.getBoundingClientRect().top - a.getBoundingClientRect().top);
                if (!cands.length) return -2;
                cands[0].setAttribute('data-wf9d-newopt', '1');
                return 1;
            }""", lbl)
            if filled_new == 1:
                new_inp = pg.locator("input[data-wf9d-newopt='1']").first
                _set_input_value(pg, new_inp, lbl)
                pg.evaluate("() => { const e = document.querySelector('input[data-wf9d-newopt]'); if (e) e.removeAttribute('data-wf9d-newopt'); }")
                pg.wait_for_timeout(1200)
                out["added"].append(lbl)
                print(f"  ✓ 新增预留SKU选项: {lbl}", flush=True)
            else:
                print(f"  [WARN] 未定位到新增空输入框 (code={filled_new}) for {lbl}", flush=True)

    # 3. Set prices & stock in 变体列表 for both existing rows and newly added reserve SKUs
    #    AND if existing rows have SKU images, auto-clone one to any newly added row lacking a SKU image!
    pg.wait_for_timeout(1000)
    sku_clone_img: Path | None = None
    existing_img_url = pg.evaluate("""() => {
        const imgs = Array.from(document.querySelectorAll('table tbody tr img')).map(i => i.src || '').filter(s => s.startsWith('http'));
        return imgs.length ? imgs[imgs.length - 1] : '';
    }""")
    if existing_img_url:
        try:
            resp = pg.request.get(existing_img_url, timeout=15000)
            if resp.ok:
                sku_clone_img = OUT / f"tmp_sku_clone_{pid}.jpg"
                sku_clone_img.write_bytes(resp.body())
                print(f"  ✓ 已克隆同款SKU图供新增预留SKU使用 ({sku_clone_img.stat().st_size}B)", flush=True)
        except Exception as exc:
            print(f"  [WARN clone sku img] {exc}", flush=True)

    all_updates = list(plan.get("row_updates", []))
    for add_spec in plan.get("add_options", []):
        all_updates.append({
            "match": add_spec["label"],
            "stock": add_spec["stock"],
            "price": add_spec["price"],
            "sku": add_spec.get("sku", ""),
            "is_new": True,
        })

    rows_dom = pg.locator("table tbody tr")
    for r_idx in range(rows_dom.count()):
        tr = rows_dom.nth(r_idx)
        rtxt = (tr.inner_text() or "").replace("\n", " ").strip()
        for upd in all_updates:
            m = upd["match"].lower()
            ex = str(upd.get("exclude", "")).lower()
            if m in rtxt.lower() and (not ex or ex not in rtxt.lower()):
                if upd.get("is_new") and sku_clone_img and tr.locator("img").count() == 0:
                    f_inp = tr.locator("input[type='file']").first
                    if f_inp.count() > 0:
                        f_inp.set_input_files(str(sku_clone_img))
                        pg.wait_for_timeout(2200)
                        print(f"  ✓ 预留SKU已自动配图 [{rtxt[:40]}]", flush=True)
                inps = tr.locator("input:not([type='file']):not([type='checkbox'])")
                icnt = inps.count()
                if "stock" in upd and icnt >= 1 and not inps.nth(0).is_disabled():
                    _set_input_value(pg, inps.nth(0), str(upd["stock"]))
                if "price" in upd and icnt >= 2 and not inps.nth(1).is_disabled():
                    _set_input_value(pg, inps.nth(1), str(upd["price"]))
                if upd.get("sku") and icnt >= 3 and not inps.nth(2).is_disabled():
                    if not (inps.nth(2).input_value() or "").strip():
                        _set_input_value(pg, inps.nth(2), str(upd["sku"]))
                out["updated_rows"].append({"row": rtxt[:60], "stock": upd.get("stock"), "price": upd.get("price")})
                print(f"  ✓ 行更新 [{rtxt[:45]}]: stock={upd.get('stock', 'keep')} | price={upd.get('price', 'keep')}", flush=True)
                break

    pg.screenshot(path=str(OUT / f"wf9d_step4_presave_{pid}.png"))

    # 4. Click 更新 and handle confirm modal
    pg.evaluate("() => window.scrollTo(0, 0)")
    pg.wait_for_timeout(800)
    for attempt in range(2):
        upd_btn = pg.locator("button:has-text('更新')").first
        if upd_btn.count() > 0:
            upd_btn.click(force=True)
        pg.wait_for_timeout(3500)
        c_ok = pg.evaluate("""() => {
            const modals = Array.from(document.querySelectorAll('[role="dialog"], .arco-modal, .core-modal'));
            if (!modals.length) return '';
            const m = modals[modals.length - 1];
            for (const b of m.querySelectorAll('button')) {
                const t = (b.innerText || '').trim();
                if ((t === '确认' || t === '确定' || t === '更新' || t === '提交' || t === '继续') && !b.disabled) {
                    b.click();
                    return t;
                }
            }
            return '';
        }""")
        if c_ok:
            print(f"  [确认弹窗] clicked={c_ok!r}", flush=True)
            pg.wait_for_timeout(4500)
        else:
            pg.wait_for_timeout(2500)
        bnow = pg.inner_text("body")
        if "提交成功" in bnow or "审核通过后生效" in bnow or "已更新" in bnow or "/product/manage" in pg.url:
            out["saved"] = True
            print(f"  ✅ [{plan['name']}] 更新提交成功！", flush=True)
            break
        errs = pg.evaluate("""() => {
            return Array.from(document.querySelectorAll('[class*="error"], .arco-form-message, .core-form-message, [role="alert"]'))
                .map(e => (e.innerText || '').trim()).filter(t => t && t.length < 180).slice(0, 8);
        }""")
        print(f"  [Save check #{attempt+1}] errs={errs}", flush=True)
        pg.wait_for_timeout(2000)

    # 5. Mandatory reload & verify (`AGENTS.md` Rule #3)
    pg.goto(url, wait_until="domcontentloaded", timeout=30000)
    pg.wait_for_timeout(5500)
    _scroll_to_variants(pg)
    pg.screenshot(path=str(OUT / f"wf9d_step4_verified_{pid}.png"))
    out["verified_rows"] = _read_table_rows(pg)
    print(f"  [VERIFIED {plan['name']}] {len(out['verified_rows'])} SKUs live:", flush=True)
    for vr in out["verified_rows"]:
        print(f"    • {vr['label']} | stock={vr['stock']} | price={vr['price']} | sku={vr['sku']}", flush=True)
    return out


def main():
    results = []
    with acquire_cdp_lock("wf9d_step4_sku_pricing", wait_timeout_s=240, port=9222):
        ensure_cdp_browser(port=9222, sync_from_port=9223)
        with sync_playwright() as p:
            b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
            ctx = b.contexts[0]
            pg = ctx.new_page()
            try:
                pg.set_viewport_size({"width": 1500, "height": 950})
                for plan in PLANS:
                    try:
                        results.append(update_one_product(pg, plan))
                    except Exception as exc:
                        print(f"  [ERR {plan['pid']}] {exc}", flush=True)
                        results.append({"pid": plan["pid"], "name": plan["name"], "error": str(exc)})
            finally:
                try:
                    pg.close()
                except Exception:
                    pass
    out_path = ROOT / "config" / "wf9d_step4_sku_results.json"
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n=== STEP 4A SUMMARY SAVED ->", out_path, "===", flush=True)


if __name__ == "__main__":
    main()
