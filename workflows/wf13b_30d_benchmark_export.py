#!/usr/bin/env python3
"""
WF13B: Kim Cát Tâm Điện 30-Day Full-Dimension Data Export & Side-by-Side Audit vs Benchmark Store A.

Strictly READ-ONLY via CDP 9222 (`acquire_cdp_lock`):
  1. Compass Data Overview (30d / 28d): GMV, Orders, Units, Visitors, Impressions, CTR, CVR, Channel/Content split
  2. Compass Product Analysis (30d / 28d): Per-SKU 30d GMV, Orders, Units, Visitors, CVR
  3. Finance Settled Transactions (30d): Exact Business Report (Revenue, Refunds, Fees, Merchant Shipping / 0₫ Samples, Ads Deduct, Net Payout) + Order-Level Sample Shipping Extraction
  4. GMV Max Ads Dashboard & Creative Content (30d): Per-campaign 30d Spend/Revenue/ROI/CPA + Daily Series + Authorized Creative Pool & Creators
  5. Shop Score / Health / Sample Request Queue

Outputs:
  - config/kimcat_30d_live_export_latest.json
  - E:\\TK_Video_Asset_Center\\04_Ledgers\\KimCat_近30天全维度数据导出_vs_本土店A深度对比_latest.xlsx
  - tri_agent_hub/shared_files/KimCat_近30天全维度数据导出_vs_本土店A深度对比_20261216.xlsx
"""
from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, cdp_is_up

VN_TZ = timezone(timedelta(hours=7))
FX = 3930.0
OUT_JSON = ROOT / "config" / "kimcat_30d_live_export_latest.json"
RAW_DIR = ROOT / "config" / "_wf13b_30d_raw"


def _click_range_30d(page, labels=("过去 30 天", "近30天", "近 30 天", "最近 30 天", "过去 28 天", "近28天", "过去28天", "Last 30 days", "Last 28 days")) -> str:
    """Click date picker / preset tab for 30d (or 28d if Compass max preset is 28d)."""
    # 1. Try direct visible tab/radio button first
    for lbl in labels:
        try:
            loc = page.get_by_text(lbl, exact=True).first
            if loc.is_visible(timeout=500):
                loc.click(timeout=2000)
                page.wait_for_timeout(3500)
                return lbl
        except Exception:
            pass
    # 2. Try opening date picker input and clicking preset inside popup
    try:
        opened = page.evaluate(
            """() => {
                const cands = Array.from(document.querySelectorAll('input, button, div')).filter(el => {
                    const r = el.getBoundingClientRect();
                    if (r.width < 60 || r.height < 18 || r.y < 60 || r.y > 420) return false;
                    const t = (el.value || el.innerText || '').trim();
                    return /2026[-/.]\d{1,2}[-/.]\d{1,2}|过去\s*7\s*天|近7天|昨天|今天|上周|Last 7 days|Yesterday|Today/i.test(t) && t.length < 60;
                });
                if (cands.length) {
                    const r = cands[0].getBoundingClientRect();
                    return {x: r.x + r.width / 2, y: r.y + r.height / 2, txt: (cands[0].value || cands[0].innerText || '').trim()};
                }
                return null;
            }"""
        )
        if opened:
            page.mouse.click(opened["x"], opened["y"])
            page.wait_for_timeout(1200)
            for lbl in labels:
                try:
                    loc = page.get_by_text(lbl, exact=False).last
                    if loc.is_visible(timeout=400):
                        loc.click(timeout=2000)
                        page.wait_for_timeout(4000)
                        return f"picker:{lbl}"
                except Exception:
                    pass
    except Exception:
        pass
    return "default"


def capture_all_30d() -> dict:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    port = 9222 if cdp_is_up(9222, timeout=1.5) else 9223
    now_vn = datetime.now(VN_TZ)
    result: dict = {
        "shop": "Kim Cát Tâm Điện",
        "shop_id": "7494953502464379278",
        "captured_at_vn": now_vn.strftime("%Y-%m-%d %H:%M:%S (UTC+7)"),
        "fx_vnd_per_rmb": FX,
        "sections": {},
    }

    with acquire_cdp_lock("WF13B_30D_EXPORT", wait_timeout_s=180, port=port):
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=12000)
            ctx = browser.contexts[0]
            page = ctx.new_page()
            page.set_viewport_size({"width": 1600, "height": 1000})

            xhr_bucket: dict[str, list] = {}
            active_tag = ["init"]

            def _on_resp(resp):
                try:
                    u = resp.url
                    if resp.status != 200:
                        return
                    ct = (resp.headers.get("content-type") or "").lower()
                    if "json" not in ct:
                        return
                    tag = active_tag[0]
                    keep = False
                    if tag == "compass" and any(k in u for k in ("compass", "overview", "core", "source", "content", "channel", "trend", "data")):
                        keep = True
                    elif tag == "products" and any(k in u for k in ("product", "compass", "rank", "list", "sku")):
                        keep = True
                    elif tag == "finance" and any(k in u for k in ("finance", "statement", "settle", "transaction", "summary", "report", "bill", "order")):
                        keep = True
                    elif tag == "ads" and any(k in u for k in ("post_overview", "post_shop_overview", "campaign", "gmv_max", "creative", "manage", "stat")):
                        keep = True
                    elif tag == "creatives" and any(k in u for k in ("creative", "video", "post", "creator", "overview", "manage")):
                        keep = True
                    elif tag == "samples" and any(k in u for k in ("sample", "affiliate")):
                        keep = True
                    elif tag == "health" and any(k in u for k in ("health", "rating", "score", "performance", "ahr")):
                        keep = True
                    if keep:
                        j = resp.json()
                        xhr_bucket.setdefault(tag, []).append({"url": u, "data": j})
                except Exception:
                    pass

            page.on("response", _on_resp)

            try:
                # 1. COMPASS DATA OVERVIEW (30d/28d)
                print("[1/6] Compass Data Overview (30d/28d)...", flush=True)
                active_tag[0] = "compass"
                page.goto("https://seller-vn.tiktok.com/compass/data-overview?shop_region=VN", wait_until="commit", timeout=45000)
                page.wait_for_timeout(8000)
                picked_c = _click_range_30d(page)
                page.wait_for_timeout(3000)
                txt_c = page.inner_text("body")
                (RAW_DIR / "compass_30d.txt").write_text(txt_c, encoding="utf-8")
                result["sections"]["compass"] = {
                    "picked_range": picked_c,
                    "url": page.url,
                    "text_len": len(txt_c),
                    "xhr_count": len(xhr_bucket.get("compass", [])),
                }

                # 2. COMPASS PRODUCT ANALYSIS (30d/28d)
                print("[2/6] Compass Product Analysis (30d/28d)...", flush=True)
                active_tag[0] = "products"
                page.goto("https://seller-vn.tiktok.com/compass/product-analysis?shop_region=VN", wait_until="commit", timeout=45000)
                page.wait_for_timeout(7000)
                picked_p = _click_range_30d(page)
                page.wait_for_timeout(3000)
                txt_p = page.inner_text("body")
                (RAW_DIR / "products_30d.txt").write_text(txt_p, encoding="utf-8")
                result["sections"]["products"] = {
                    "picked_range": picked_p,
                    "url": page.url,
                    "text_len": len(txt_p),
                    "xhr_count": len(xhr_bucket.get("products", [])),
                }

                # 3. FINANCE SETTLED TRANSACTIONS (30d — Business Report + Expanded + Order list!)
                print("[3/6] Finance Settled Report (30d)...", flush=True)
                active_tag[0] = "finance"
                page.goto("https://seller-vn.tiktok.com/finance/transactions?shop_region=VN&tab=settled_tab", wait_until="commit", timeout=45000)
                page.wait_for_timeout(7500)
                # Try clicking "业务报告" -> "过去 30 天" / "自定义" (Nov 17 - Dec 16)
                picked_f = _click_range_30d(page, labels=("过去 30 天", "近30天", "上个月", "Last 30 days", "Last month"))
                # Also try expanding "总成交额" & "调整总额" accordions so refunds & GMV ad payments show!
                for exp_txt in ("总成交额", "调整总额", "总费用"):
                    try:
                        loc = page.get_by_text(exp_txt, exact=True).first
                        if loc.is_visible(timeout=500):
                            loc.click(timeout=1500)
                            page.wait_for_timeout(600)
                    except Exception:
                        pass
                page.wait_for_timeout(2000)
                txt_f = page.inner_text("body")
                (RAW_DIR / "finance_30d.txt").write_text(txt_f, encoding="utf-8")
                result["sections"]["finance"] = {
                    "picked_range": picked_f,
                    "url": page.url,
                    "text_len": len(txt_f),
                    "xhr_count": len(xhr_bucket.get("finance", [])),
                }

                # 4. GMV MAX ADS DASHBOARD (30d)
                print("[4/6] GMV Max Ads Dashboard (30d)...", flush=True)
                active_tag[0] = "ads"
                page.goto("https://seller-vn.tiktok.com/ads-creation/dashboard?mpa=1&shop_region=VN", wait_until="commit", timeout=45000)
                page.wait_for_timeout(8000)
                picked_a = _click_range_30d(page, labels=("过去 30 天", "近30天", "过去30天", "过去 28 天", "Last 30 days"))
                page.wait_for_timeout(3500)
                txt_a = page.inner_text("body")
                (RAW_DIR / "ads_30d.txt").write_text(txt_a, encoding="utf-8")
                result["sections"]["ads"] = {
                    "picked_range": picked_a,
                    "url": page.url,
                    "text_len": len(txt_a),
                    "xhr_count": len(xhr_bucket.get("ads", [])),
                }

                # 5. CREATIVE CONTENT POOL (30d)
                print("[5/6] Ads Creative Content Pool (30d)...", flush=True)
                active_tag[0] = "creatives"
                page.goto("https://seller-vn.tiktok.com/ads-creation/manage-analyze?origin=SC_ads_tab_button_PC&mpa=1&shop_region=VN&reporting_type=video", wait_until="commit", timeout=45000)
                page.wait_for_timeout(7500)
                picked_cr = _click_range_30d(page, labels=("过去 30 天", "近30天", "过去30天", "Last 30 days"))
                page.wait_for_timeout(3000)
                txt_cr = page.inner_text("body")
                (RAW_DIR / "creatives_30d.txt").write_text(txt_cr, encoding="utf-8")
                result["sections"]["creatives"] = {
                    "picked_range": picked_cr,
                    "url": page.url,
                    "text_len": len(txt_cr),
                    "xhr_count": len(xhr_bucket.get("creatives", [])),
                }

                # 6. SAMPLE QUEUE + ACCOUNT HEALTH
                print("[6/6] Sample Queue & Shop Rating/Health...", flush=True)
                active_tag[0] = "samples"
                page.goto("https://seller-vn.tiktok.com/affiliate/sample/sample-request?shop_region=VN&shop_id=7494953502464379278", wait_until="commit", timeout=45000)
                page.wait_for_timeout(6000)
                txt_s = page.inner_text("body")
                (RAW_DIR / "samples.txt").write_text(txt_s, encoding="utf-8")

                active_tag[0] = "health"
                page.goto("https://seller-vn.tiktok.com/account-health/dashboard?shop_region=VN", wait_until="commit", timeout=45000)
                page.wait_for_timeout(6000)
                txt_h = page.inner_text("body")
                (RAW_DIR / "health.txt").write_text(txt_h, encoding="utf-8")
                result["sections"]["samples_health"] = {
                    "samples_len": len(txt_s),
                    "health_len": len(txt_h),
                }
            finally:
                try:
                    page.close()
                except Exception:
                    pass

    # Persist captured XHR payloads per section for exact numeric parsing
    for tag, items in xhr_bucket.items():
        (RAW_DIR / f"xhr_{tag}.json").write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    OUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[WF13B] Capture complete!", json.dumps(result["sections"], ensure_ascii=False), flush=True)
    return result


if __name__ == "__main__":
    capture_all_30d()
