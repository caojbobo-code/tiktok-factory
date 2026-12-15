#!/usr/bin/env python3
"""
WF9F: Publish permanent -50% Product Discount for Pure Product-Card Laptop Stand & Face Sponge,
fix `2 Lớp` -> `1 Lớp` on Pure Product-Card Dishcloth (`1739070178410464654`),
AND scan all 5 main GMV Max campaigns for real `探索中` affiliate creator videos ready for 本土店A 50K boost!
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import time
import openpyxl
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser  # noqa: E402
from wf9d_step4_giomat_sku_pricing import _set_input_value  # noqa: E402

WF9E_PATH = ROOT / "config" / "wf9e_pc_day1_fix_latest.json"
TEMPLATE_XLSX = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\79917fde-25ef-4bfe-b842-a1bf75f9e863\scratch\tiktok_discount_3skus_50off_live.xlsx")
OUT_XLSX = ROOT / "config" / "_pc_9skus_50off_1215.xlsx"
UNEXPLORED_OUT = ROOT / "config" / "wf19e_unexplored_creators_latest.json"

CREATE_URL = "https://seller-vn.tiktok.com/promotion/marketing-tools/discount/create?back=1&shop_region=VN"
MGMT_URL = "https://seller-vn.tiktok.com/promotion/marketing-tools/management?shop_region=VN"
DASH_URL = "https://seller-vn.tiktok.com/ads-creation/dashboard?shop_region=VN"

TARGET_50_PIDS = ["1739069969059120526", "1739070187082581390"]
MAIN_CAMPS = [
    ("洗碗布", "商品 GMV Max_单品_洗碗布", "1738679748299097486", "1883883987255362"),
    ("笔记本支架", "商品 GMV Max_单品_笔记本支架", "1738967337902704014", "1883894489450642"),
    ("修眉刀", "商品 GMV Max_单品_修眉刀", "1738703397814371726", "1883884001001602"),
    ("洗脸扑", "商品 GMV Max_单品_洗脸扑", "1738967422904927630", "1883883900809393"),
    ("浴室魔力擦", "商品 GMV Max_单品_浴室魔力擦", "1739046218178463118", "1884202902195266"),
]
OFFICIAL_ACCOUNTS = {"kimcattamdien", "kim cat tam dien", "kimcáttâmđiện", "kim.cat.tam.dien", "cửa hàng chính thức"}


def _build_9_sku_excel() -> int:
    data = json.loads(WF9E_PATH.read_text(encoding="utf-8"))
    rows = []
    for item in data:
        pid = str(item.get("pid") or "")
        if pid in TARGET_50_PIDS:
            for s in (item.get("api_skus") or []):
                sid = str(s.get("sku_id") or "").strip()
                if sid:
                    rows.append((pid, sid))
    wb = openpyxl.load_workbook(TEMPLATE_XLSX)
    ws = wb.active
    for r in range(2, ws.max_row + 10):
        for c in range(1, 6):
            ws.cell(r, c).value = None
    for idx, (pid, sid) in enumerate(rows, start=2):
        ws.cell(idx, 1).value = pid
        ws.cell(idx, 2).value = sid
        ws.cell(idx, 3).value = 50
        ws.cell(idx, 4).value = None
        ws.cell(idx, 5).value = 20
    wb.save(OUT_XLSX)
    return len(rows)


def main() -> int:
    n_rows = _build_9_sku_excel()
    promo_name = "PC_50Off_StandSponge_1215"
    summary = {
        "promo_name": promo_name,
        "promo_rows": n_rows,
        "promo_verified": False,
        "dishcloth_title_fixed": False,
        "dishcloth_title_after": "",
        "unexplored_by_campaign": {},
    }
    print(f"[WF9F] Built {n_rows}-SKU -50% Excel -> {OUT_XLSX}", flush=True)

    with acquire_cdp_lock("wf9f_pc50_and_scan", wait_timeout_s=240, port=9222):
        ensure_cdp_browser(port=9222, sync_from_port=9223)
        with sync_playwright() as p:
            b = p.chromium.connect_over_cdp("http://127.0.0.1:9222", timeout=15000)
            ctx = b.contexts[0]
            pg = ctx.new_page()
            try:
                pg.set_viewport_size({"width": 1520, "height": 960})

                # ── PART 1: Publish -50% Product Discount on 9 SKUs (Pure-Card Stand + Face Sponge) ──
                pg.goto(CREATE_URL, wait_until="domcontentloaded", timeout=35000)
                for _ in range(25):
                    try:
                        if pg.evaluate("() => { const i=document.querySelector('input[placeholder*=\"促销活动名称\"]'); return !!(i && i.value && i.value.includes('折扣')); }"):
                            break
                    except Exception:
                        pass
                    pg.wait_for_timeout(1000)

                # Wait out TikTok's 1-time microfrontend re-mount cleanly
                ni0 = pg.locator("input[placeholder*='促销活动名称']").first
                ni0.click()
                pg.keyboard.press("Control+A")
                ni0.fill("WAIT_REMOUNT")
                for _ in range(24):
                    pg.wait_for_timeout(1000)
                    try:
                        v = pg.evaluate("() => document.querySelector('input[placeholder*=\"促销活动名称\"]')?.value || ''")
                        if v.startswith("折扣"):
                            pg.wait_for_timeout(2000)
                            break
                    except Exception:
                        pass

                ni = pg.locator("input[placeholder*='促销活动名称']").first
                ni.click()
                pg.keyboard.press("Control+A")
                ni.fill(promo_name)
                pg.wait_for_timeout(400)
                pg.locator("text=百分比折扣").first.click()
                pg.wait_for_timeout(600)

                pg.locator("button:has-text('选择商品')").first.click()
                pg.wait_for_timeout(2200)
                tab = pg.get_by_text("批量上传", exact=True).last
                box = tab.bounding_box()
                if box:
                    pg.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                    pg.wait_for_timeout(1500)

                pg.locator("input[type='file']").last.set_input_files(str(OUT_XLSX))
                for _ in range(25):
                    pg.wait_for_timeout(1000)
                    imp = pg.locator("button:has-text('导入')").last
                    if imp.count() > 0 and imp.is_visible() and not imp.is_disabled():
                        imp.click()
                        print("  ✓ Clicked 导入!", flush=True)
                        break
                    done_b = pg.locator("button[data-uid*='handleokclick'], button:has-text('完成')").last
                    if done_b.count() > 0 and done_b.is_visible() and not done_b.is_disabled():
                        if "上传中" not in pg.inner_text("body") and "100%" in pg.inner_text("body"):
                            done_b.click()
                            print("  ✓ Clicked 完成 (9/9 100%)!", flush=True)
                            break

                for _ in range(18):
                    pg.wait_for_timeout(1000)
                    if any(pid in pg.inner_text("body") for pid in TARGET_50_PIDS):
                        break

                pub = pg.locator("button:has-text('同意并发布')").last
                if pub.count() > 0 and pub.is_visible():
                    pub.click()
                    pg.wait_for_timeout(4000)
                    pg.evaluate("""() => {
                        for (const b of document.querySelectorAll('[role="dialog"] button, .arco-modal button, .core-modal button')) {
                            const t = (b.innerText || '').trim();
                            if (['确定', '确认', '发布', '同意并发布', '继续'].includes(t) && !b.disabled) {
                                b.click();
                                return true;
                            }
                        }
                        return false;
                    }""")
                    pg.wait_for_timeout(3000)

                # Reload-verify in Promotion Management List!
                pg.goto(MGMT_URL, wait_until="domcontentloaded", timeout=35000)
                pg.wait_for_timeout(5000)
                summary["promo_verified"] = promo_name in pg.inner_text("body")
                print(f"[PART 1 -50% PROMO VERIFIED] {promo_name}: {summary['promo_verified']}", flush=True)

                # ── PART 2: Fix `2 Lớp` -> `1 Lớp` title on Pure-Card Dishcloth (`1739070178410464654`) ──
                dc_url = "https://seller-vn.tiktok.com/product/edit/1739070178410464654"
                pg.goto(dc_url, wait_until="domcontentloaded", timeout=35000)
                pg.wait_for_timeout(6000)
                fixed_info = pg.evaluate("""() => {
                    for (const el of document.querySelectorAll('input, textarea')) {
                        const v = (el.value || '').trim();
                        if (/2\\s*lớp/i.test(v)) {
                            el.setAttribute('data-wf9f-title', '1');
                            return {found: true, old: v};
                        }
                    }
                    return {found: false, old: ''};
                }""")
                if fixed_info.get("found"):
                    new_t = re.sub(r"2\s*Lớp\s*Dày\s*Dặn", "1 Lớp Dệt Mịn", fixed_info["old"], flags=re.I)
                    new_t = re.sub(r"2\s*lớp", "1 lớp", new_t, flags=re.I)
                    t_el = pg.locator("[data-wf9f-title='1']").first
                    _set_input_value(pg, t_el, new_t)
                    pg.wait_for_timeout(800)
                    pg.evaluate("() => window.scrollTo(0, 0)")
                    pg.locator("button:has-text('更新')").first.click(force=True)
                    pg.wait_for_timeout(4000)
                    pg.evaluate("""() => {
                        for (const b of document.querySelectorAll('[role="dialog"] button, [class*="modal"] button')) {
                            const t = (b.innerText || '').trim();
                            if (['确认', '确定', '继续', '提交', '保存', '更新'].includes(t) && !b.disabled) b.click();
                        }
                    }""")
                    pg.wait_for_timeout(3000)
                    # Reload-verify!
                    pg.goto(dc_url, wait_until="domcontentloaded", timeout=35000)
                    pg.wait_for_timeout(5000)
                    after_t = pg.evaluate("""() => {
                        for (const el of document.querySelectorAll('input, textarea')) {
                            const v = (el.value || '').trim();
                            if (v.toLowerCase().includes('khăn rửa')) return v;
                        }
                        return '';
                    }""")
                    summary["dishcloth_title_after"] = after_t
                    summary["dishcloth_title_fixed"] = bool(after_t) and ("2 lớp" not in after_t.lower())
                    print(f"[PART 2 TITLE VERIFIED] fixed={summary['dishcloth_title_fixed']} | title={after_t}", flush=True)
                else:
                    print("[PART 2 TITLE] No '2 Lớp' found on 1739070178410464654 (already clean!)", flush=True)
                    summary["dishcloth_title_fixed"] = True

                # ── PART 3: Scan ALL 5 Main GMV Max Campaigns for Real Unexplored (`探索中`) Creator Videos ──
                for sku_zh, camp_hint, pid, cid in MAIN_CAMPS:
                    c_reqs = []
                    def _on_resp(resp, _cr=c_reqs):
                        if "post_creative_list" in resp.url and resp.request.method == "POST":
                            _cr.append((resp.url, resp.request.post_data or "{}"))
                    pg.on("response", _on_resp)
                    pg.goto(DASH_URL, wait_until="domcontentloaded", timeout=35000)
                    pg.wait_for_timeout(5000)
                    # Click 数据分析 on matching row
                    clicked = pg.evaluate("""(hint) => {
                        for (const r of document.querySelectorAll('tr, [role="row"], div')) {
                            const t = r.innerText || '';
                            if (t.includes(hint) && t.includes('数据分析') && t.length < 550) {
                                for (const b of r.querySelectorAll('a, button, span')) {
                                    if ((b.innerText || '').trim() === '数据分析') { b.click(); return true; }
                                }
                            }
                        }
                        return false;
                    }""", camp_hint)
                    if not clicked:
                        pg.remove_listener("response", _on_resp)
                        continue
                    pg.wait_for_timeout(5500)
                    pg.remove_listener("response", _on_resp)
                    if not c_reqs:
                        continue
                    url_api, body_s = c_reqs[0]
                    base = json.loads(body_s)
                    unexplored_real = []
                    total_real = 0
                    explored_real = 0
                    for pg_i in range(1, 16):
                        q = json.loads(json.dumps(base))
                        q["page"] = pg_i
                        q["page_size"] = 50
                        rj = pg.evaluate(
                            """async ([u, b]) => {
                                const r = await fetch(u, {method:'POST', credentials:'include', headers:{'content-type':'application/json'}, body:JSON.stringify(b)});
                                return await r.json();
                            }""",
                            [url_api, q],
                        )
                        tbl = ((rj or {}).get("data") or {}).get("table") or []
                        if not tbl:
                            break
                        for r in tbl:
                            acct = str(r.get("tt_account_name") or "").strip()
                            al = acct.lower()
                            is_official = (not acct) or any(o in al for o in OFFICIAL_ACCOUNTS) or ("kimcat" in al)
                            if is_official:
                                continue
                            total_real += 1
                            st = str(r.get("item_delivery_status") or "").strip()
                            if st == "3":
                                explored_real += 1
                            else:
                                cost = float(r.get("cost") or 0)
                                orders = int(float(r.get("onsite_shopping") or 0))
                                gmv = float(r.get("onsite_shopping_value") or 0)
                                ctr = float(r.get("ctr") or 0)
                                ret2 = float(r.get("video_views_p25") or r.get("two_second_retention_rate") or 0)
                                unexplored_real.append({
                                    "item_id": str(r.get("item_id") or ""),
                                    "account": acct,
                                    "caption": str(r.get("title") or r.get("caption") or "")[:90],
                                    "status": st,
                                    "cost": cost,
                                    "orders": orders,
                                    "gmv": gmv,
                                    "ctr": ctr,
                                })
                        pag = ((rj or {}).get("data") or {}).get("pagination") or {}
                        if pg_i >= int(pag.get("page_count") or 1):
                            break
                    # Rank unexplored real creator videos: prefer those with existing orders/clicks or freshest zero-spend real human posts
                    unexplored_real.sort(key=lambda x: (x["orders"], x["ctr"], -x["cost"]), reverse=True)
                    summary["unexplored_by_campaign"][sku_zh] = {
                        "campaign_id": cid,
                        "product_id": pid,
                        "total_real_creator_videos": total_real,
                        "explored_real": explored_real,
                        "unexplored_real_count": len(unexplored_real),
                        "top_candidates": unexplored_real[:10],
                    }
                    print(
                        f"[SCAN {sku_zh}] real_creator_videos={total_real} | 已探索={explored_real} | 探索中待点火={len(unexplored_real)}",
                        flush=True,
                    )
            finally:
                pg.close()

    UNEXPLORED_OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n✅ WF9F DONE -> {UNEXPLORED_OUT}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
