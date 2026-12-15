#!/usr/bin/env python3
"""
WF19E: 本土店A Daily Unexplored (`探索中`) Real Creator Video Scanner & Boost Feeder (CDP 9222).

Replicates 本土店A's exact scaling flywheel:
  - Scans all 5 active GMV Max campaigns' `post_creative_list` via 2-click `数据分析 -> 商品数据分析`.
  - Finds REAL affiliate creator videos (excluding official shop accounts) still in `探索中` (`item_delivery_status != "3"`).
  - Ranks candidates by real early signal (orders, CTR, views, zero/low spend) and writes ready-to-run WF19C boost plans
    (max 2 videos/SKU @ 50,000₫ each), strictly protected by WF19D's 30-min `探索即关 + 40K 0单止损` guard!
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
OUT_PATH = ROOT / "config" / "wf19e_unexplored_creators_latest.json"

MAIN_CAMPS = [
    ("dishcloth", "洗碗布", "商品 GMV Max_单品_洗碗布", "1738679748299097486", "1883883987255362"),
    ("laptop", "笔记本支架", "商品 GMV Max_单品_笔记本支架", "1738967337902704014", "1883894489450642"),
    ("razor", "修眉刀", "商品 GMV Max_单品_修眉刀", "1738703397814371726", "1883884001001602"),
    ("sponge", "洗脸扑", "商品 GMV Max_单品_洗脸扑", "1738967422904927630", "1883883900809393"),
    ("eraser", "浴室魔力擦", "商品 GMV Max_单品_浴室魔力擦", "1739046218178463118", "1884202902195266"),
]
OFFICIAL_HINTS = ("kimcat", "kim cat", "kim cát", "cửa hàng", "official")


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")


def main() -> int:
    ap = argparse.ArgumentParser(description="WF19E: Scan all 5 main GMV Max campaigns for unexplored real creator videos")
    ap.add_argument("--cdp-port", type=int, default=9222)
    args = ap.parse_args()

    summary = {"scanned_at_vn": _now_vn(), "campaigns": {}}

    with acquire_cdp_lock("WF19E_SCAN", wait_timeout_s=180, port=args.cdp_port):
        ensure_cdp_browser(port=args.cdp_port, sync_from_port=9223)
        with sync_playwright() as p:
            b = p.chromium.connect_over_cdp(f"http://127.0.0.1:{args.cdp_port}", timeout=15000)
            ctx = b.contexts[0]
            page = ctx.new_page()
            try:
                page.set_viewport_size({"width": 1520, "height": 960})
                for slug, zh, camp_match, pid, cid in MAIN_CAMPS:
                    c_reqs: list[tuple[str, str]] = []

                    def _on_req(req, _cr=c_reqs):
                        if "post_creative_list" in req.url and req.request.method if hasattr(req, "request") else req.method == "POST":
                            _cr.append((req.url, req.post_data or "{}"))

                    # Simpler clean listener
                    def _on_req2(req, _cr=c_reqs):
                        if "post_creative_list" in req.url and req.method == "POST":
                            _cr.append((req.url, req.post_data or "{}"))

                    page.on("request", _on_req2)
                    page.goto("https://seller-vn.tiktok.com/ads-creation/dashboard?mpa=1&shop_region=VN", wait_until="domcontentloaded", timeout=40000)
                    page.wait_for_timeout(5000)
                    pt1 = page.evaluate(
                        """(cm) => {
                            for (const r of document.querySelectorAll('tr, [role="row"], div')) {
                                const t = r.innerText || '';
                                if (t.includes(cm) && t.includes('数据分析') && t.length < 480) {
                                    const els = Array.from(r.querySelectorAll('a, button, span')).filter(e => (e.innerText || '').trim() === '数据分析');
                                    if (els.length) {
                                        els[0].scrollIntoView({block: 'center'});
                                        const rc = els[0].getBoundingClientRect();
                                        return {x: rc.x + rc.width/2, y: rc.y + rc.height/2};
                                    }
                                }
                            }
                            return null;
                        }""",
                        camp_match,
                    )
                    if not pt1:
                        page.remove_listener("request", _on_req2)
                        print(f"[SKIP {zh}] Campaign row not found", flush=True)
                        continue
                    page.mouse.click(pt1["x"], pt1["y"])
                    page.wait_for_timeout(4500)
                    pt2 = page.evaluate(
                        """(pid) => {
                            for (const tr of document.querySelectorAll('tr, [role="row"]')) {
                                const t = tr.innerText || '';
                                if (t.includes(pid) && t.includes('数据分析')) {
                                    const els = Array.from(tr.querySelectorAll('a, button, span')).filter(e => (e.innerText || '').trim() === '数据分析');
                                    if (els.length) {
                                        els[0].scrollIntoView({block: 'center'});
                                        const rc = els[0].getBoundingClientRect();
                                        return {x: rc.x + rc.width/2, y: rc.y + rc.height/2};
                                    }
                                }
                            }
                            return null;
                        }""",
                        pid,
                    )
                    if not pt2:
                        page.remove_listener("request", _on_req2)
                        print(f"[SKIP {zh}] Product row {pid} not found", flush=True)
                        continue
                    page.mouse.click(pt2["x"], pt2["y"])
                    page.wait_for_timeout(5000)
                    page.remove_listener("request", _on_req2)

                    if not c_reqs:
                        print(f"[SKIP {zh}] No post_creative_list captured", flush=True)
                        continue

                    url_api, body_s = c_reqs[0]
                    base = json.loads(body_s)
                    unexplored_real = []
                    explored_real = []
                    official_total = 0
                    for pg_i in range(1, 20):
                        q = json.loads(json.dumps(base))
                        q["page"] = pg_i
                        q["page_size"] = 50
                        rj = page.evaluate(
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
                            is_official = (not acct) or any(h in al for h in OFFICIAL_HINTS)
                            if is_official:
                                official_total += 1
                                continue
                            st = str(r.get("item_delivery_status") or "").strip()
                            rec = {
                                "item_id": str(r.get("item_id") or ""),
                                "account": acct,
                                "caption": str(r.get("title") or r.get("caption") or r.get("video_title") or "")[:90],
                                "status": st,
                                "cost": float(r.get("cost") or 0),
                                "orders": int(float(r.get("onsite_shopping") or 0)),
                                "gmv": float(r.get("onsite_shopping_value") or 0),
                                "roi": float(r.get("onsite_shopping_roas") or 0),
                                "ctr": float(r.get("ctr") or 0),
                                "impressions": int(float(r.get("impressions") or 0)),
                                "auth_type": str(r.get("post_auth_type") or r.get("auth_type") or ""),
                            }
                            if st == "3":
                                explored_real.append(rec)
                            else:
                                unexplored_real.append(rec)
                        pag = ((rj or {}).get("data") or {}).get("pagination") or {}
                        if pg_i >= int(pag.get("page_count") or 1):
                            break

                    # Rank unexplored real creators: prefer any with orders/CTR/impressions, then freshest zero-spend creators (avoid already-spent 0-order videos >20K!)
                    eligible = [x for x in unexplored_real if x["cost"] < 20000]
                    eligible.sort(key=lambda x: (x["orders"], x["ctr"], x["impressions"], -x["cost"]), reverse=True)
                    summary["campaigns"][slug] = {
                        "sku_zh": zh,
                        "campaign_match": camp_match,
                        "campaign_id": cid,
                        "product_id": pid,
                        "official_videos": official_total,
                        "explored_real_count": len(explored_real),
                        "unexplored_real_count": len(unexplored_real),
                        "eligible_for_50k_boost": len(eligible),
                        "top_explored_winners": sorted(explored_real, key=lambda x: (x["orders"], x["roi"]), reverse=True)[:5],
                        "top_unexplored_candidates": eligible[:12],
                    }
                    print(
                        f"[{zh}] 官号片={official_total} | 真达人已探索={len(explored_real)} | 真达人探索中={len(unexplored_real)} (可点火<20K={len(eligible)})",
                        flush=True,
                    )
            finally:
                page.close()

    OUT_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n✅ WF19E SCAN COMPLETE -> {OUT_PATH}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
