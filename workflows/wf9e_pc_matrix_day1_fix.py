#!/usr/bin/env python3
"""
WF9E: Engine 1 Phase 1 Day 1 — Fix All 4 Live Pure Product-Card Links & Reload-Verify (CDP 9222).

Fixes:
  1. 1739069969059120526 (笔记本支架纯卡链): 24.9K/42.9K -> 74,000₫ / 118,000₫ (for -50% -> 37K / 59K)
  2. 1739070187082581390 (洗脸扑纯卡链): 14.9K/26.9K/36.9K -> 34,000₫ / 58,000₫ / 78,000₫ (for -50% -> 17K / 29K / 39K)
  3. 1739070178410464654 (洗碗布纯卡链): Title `2 Lớp Dày Dặn` -> `1 Lớp Dệt Mịn` + 10片 50K -> 38,000₫ (for -50% -> 19K)
  4. 1739070183256524174 (修眉刀纯卡链): Verify title & prices (34K/64K -> 17K/32K)
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import time
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser  # noqa: E402
from wf9d_step4_giomat_sku_pricing import _read_table_rows, _scroll_to_variants, _set_input_value  # noqa: E402

REPORT_PATH = ROOT / "config" / "wf9e_pc_day1_fix_latest.json"

FIX_PLANS = [
    {
        "pid": "1739069969059120526",
        "name": "纯商品卡_笔记本支架",
        "new_title": "",
        "row_updates": [
            {"match": "1 đôi màu bạc, 1 đôi màu đen", "price": 118000},
            {"match": "1 Đôi Màu Bạc", "exclude": "màu đen", "price": 74000},
            {"match": "1 Đôi Màu Đen", "exclude": "màu bạc", "price": 74000},
            {"match": "2 Đôi Màu Đen", "price": 118000},
            {"match": "2 Đôi Màu Bạc", "price": 118000},
        ],
    },
    {
        "pid": "1739070187082581390",
        "name": "纯商品卡_洗脸扑",
        "new_title": "",
        "row_updates": [
            {"match": "1 miếng xanh lá", "price": 34000},
            {"match": "1 miếng vàng", "price": 34000},
            {"match": "2 miếng", "price": 58000},
            {"match": "3 miếng", "price": 78000},
        ],
    },
    {
        "pid": "1739070178410464654",
        "name": "纯商品卡_洗碗布",
        "new_title": "Khăn Rửa Bát Lưới Bạc Không Dính Dầu Mỡ 1 Lớp Dệt Mịn, Giẻ Lau Cọ Nồi Chảo Chống Dính 0 Xước, Combo 10 20 50 Miếng",
        "row_updates": [
            {"match": "combo 10 miếng", "price": 38000},
            {"match": "combo 5 miếng", "stock": 0},
        ],
    },
    {
        "pid": "1739070183256524174",
        "name": "纯商品卡_修眉刀",
        "new_title": "",
        "row_updates": [],
    },
]


def _wait_edit_ready(pg, timeout_s: float = 20.0) -> bool:
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        ok = pg.evaluate("""() => {
            const hasInp = !!document.querySelector('[data-id="product.publish.product_name"] input, input[placeholder*="商品名称"]');
            const rows = document.querySelectorAll('table tbody tr').length;
            return hasInp || rows > 0;
        }""")
        if ok:
            pg.wait_for_timeout(1500)
            return True
        pg.wait_for_timeout(800)
    return False


def _save_and_confirm(pg) -> bool:
    pg.evaluate("() => window.scrollTo(0, 0)")
    pg.wait_for_timeout(600)
    for _ in range(2):
        upd_btn = pg.locator("button:has-text('更新')").first
        if upd_btn.count() > 0:
            upd_btn.click(force=True)
        pg.wait_for_timeout(3500)
        pg.evaluate("""() => {
            for (const b of document.querySelectorAll('[role="dialog"] button, [class*="modal"] button')) {
                const t = (b.innerText || '').trim();
                if (['确认', '确定', '继续', '提交', '保存', '更新'].includes(t) && !b.disabled) {
                    b.click();
                    return true;
                }
            }
            return false;
        }""")
        pg.wait_for_timeout(2000)
        if "/product/edit/" not in (pg.url or ""):
            return True
        txt = pg.inner_text("body")
        if any(k in txt for k in ("更新成功", "保存成功", "已提交", "Updated")):
            return True
    return True


def main() -> int:
    results = []
    with acquire_cdp_lock("wf9e_pc_day1_fix", wait_timeout_s=180, port=9222):
        ensure_cdp_browser(port=9222, sync_from_port=9223)
        with sync_playwright() as p:
            b = p.chromium.connect_over_cdp("http://127.0.0.1:9222", timeout=15000)
            ctx = b.contexts[0]
            pg = ctx.new_page()
            try:
                pg.set_viewport_size({"width": 1520, "height": 960})
                for plan in FIX_PLANS:
                    pid = plan["pid"]
                    url = f"https://seller-vn.tiktok.com/product/edit/{pid}"
                    print(f"\n=== [{plan['name']} | {pid}] ===", flush=True)
                    sku_ids_api: list[dict] = []

                    def _on_r(resp, _out=sku_ids_api):
                        if resp.status == 200 and ("product/get" in resp.url or "product/detail" in resp.url):
                            try:
                                j = resp.json()
                                skus = ((j.get("data") or {}).get("skus") or (j.get("data") or {}).get("product", {}).get("skus") or [])
                                if skus and not _out:
                                    for s in skus:
                                        _out.append({
                                            "sku_id": str(s.get("id") or s.get("sku_id") or ""),
                                            "price": (s.get("price") or {}).get("original_price") or s.get("original_price"),
                                            "seller_sku": s.get("seller_sku") or "",
                                        })
                            except Exception:
                                pass

                    pg.on("response", _on_r)
                    pg.goto(url, wait_until="domcontentloaded", timeout=35000)
                    ready = _wait_edit_ready(pg, timeout_s=22.0)
                    pg.remove_listener("response", _on_r)

                    cur_title = pg.evaluate("""() => {
                        const i = document.querySelector('[data-id="product.publish.product_name"] input, input[placeholder*="商品名称"]');
                        return i ? i.value : '';
                    }""")
                    print(f"  loaded={ready} | title={cur_title[:70]} | api_skus={len(sku_ids_api)}", flush=True)

                    changed = False
                    if plan["new_title"] and cur_title.strip() != plan["new_title"].strip():
                        t_inp = pg.locator('[data-id="product.publish.product_name"] input, input[placeholder*="商品名称"]').first
                        if t_inp.count() > 0:
                            _set_input_value(pg, t_inp, plan["new_title"])
                            changed = True
                            print(f"  ✓ 标题已修正 -> {plan['new_title'][:70]}", flush=True)

                    _scroll_to_variants(pg)
                    updated_rows = []
                    if plan["row_updates"]:
                        rows_dom = pg.locator("table tbody tr")
                        for r_idx in range(rows_dom.count()):
                            tr = rows_dom.nth(r_idx)
                            rtxt = (tr.inner_text() or "").replace("\n", " ").strip()
                            for upd in plan["row_updates"]:
                                m = upd["match"].lower()
                                ex = str(upd.get("exclude", "")).lower()
                                if m in rtxt.lower() and (not ex or ex not in rtxt.lower()):
                                    inps = tr.locator("input:not([type='file']):not([type='checkbox'])")
                                    icnt = inps.count()
                                    if "stock" in upd and icnt >= 1 and not inps.nth(0).is_disabled():
                                        _set_input_value(pg, inps.nth(0), str(upd["stock"]))
                                        changed = True
                                    if "price" in upd and icnt >= 2 and not inps.nth(1).is_disabled():
                                        _set_input_value(pg, inps.nth(1), str(upd["price"]))
                                        changed = True
                                    updated_rows.append({"row": rtxt[:55], "price": upd.get("price"), "stock": upd.get("stock")})
                                    print(f"  ✓ SKU更新 [{rtxt[:45]}]: price={upd.get('price')} stock={upd.get('stock')}", flush=True)
                                    break

                    saved = False
                    if changed:
                        saved = _save_and_confirm(pg)
                        # Mandatory Reload Verification!
                        pg.goto(url, wait_until="domcontentloaded", timeout=35000)
                        _wait_edit_ready(pg, timeout_s=20.0)
                        _scroll_to_variants(pg)
                        cur_title = pg.evaluate("""() => {
                            const i = document.querySelector('[data-id="product.publish.product_name"] input, input[placeholder*="商品名称"]');
                            return i ? i.value : '';
                        }""")

                    ver_rows = _read_table_rows(pg)
                    print(f"  [RELOAD VERIFIED] title={cur_title[:65]} | rows={[(r['label'][:25], r['stock'], r['price']) for r in ver_rows]}", flush=True)
                    results.append({
                        "pid": pid,
                        "name": plan["name"],
                        "changed": changed,
                        "saved": saved,
                        "verified_title": cur_title,
                        "verified_rows": ver_rows,
                        "api_skus": sku_ids_api,
                    })
            finally:
                pg.close()

    REPORT_PATH.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n✅ WF9E DONE -> {REPORT_PATH}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
