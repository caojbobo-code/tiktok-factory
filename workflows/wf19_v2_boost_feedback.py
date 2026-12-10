#!/usr/bin/env python3
"""
WF19: V2-Rule AI Video Creative Boost Tracker & Spend-Completion Feedback Engine.

Reads `config/dishcloth_v2_boost_test.json`, pulls live per-video & boost-session telemetry
from TikTok Shop VN Seller Center (CDP 9223, read-only), updates `creative_metrics.json`,
triggers Phase-3 `07c_auditor_calibrator.py`, and generates an executive Chinese feedback report
ranking every boosted V2 hook archetype (SCALE / HOLD / ITERATE-KILL).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
TEST_CFG_PATH = ROOT / "config" / "dishcloth_v2_boost_test.json"
LATEST_JSON_PATH = ROOT / "config" / "dishcloth_v2_boost_feedback_latest.json"
REPORT_MD_PATH = ROOT / "tri_agent_hub" / "shared_files" / "洗碗巾V2_AI视频20万加热复盘报告_latest.md"


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _num(v: Any, default: float = 0.0) -> float:
    try:
        if v is None or v == "" or v == "-":
            return default
        return float(str(v).replace(",", "").replace("%", "").strip())
    except Exception:
        return default


def _pct(v: Any) -> float:
    # TikTok oec_ads stat APIs return percentage points directly as strings (e.g. "0.60" = 0.60%, "44.2" = 44.2%).
    return round(_num(v, 0.0), 2)


def fetch_live_boost_metrics(cfg: dict, cdp_port: int = 9223) -> dict:
    """Pull live per-video creative stats & active Creative Boost sessions via CDP 9223 (read-only)."""
    shop_id = str(cfg.get("shop_id") or "7494953502464379278")
    aadvid = str(cfg.get("aadvid") or "7711302844036775943")
    campaign_id = str(cfg.get("campaign_id") or "1883883987255362")
    product_id = str(cfg.get("product_id") or "1738679748299097486")
    target_item_ids = {str(v.get("item_id") or "") for v in (cfg.get("boosted_videos") or []) if v.get("item_id")}
    target_caps = [str(v.get("caption_vi") or "")[:36] for v in (cfg.get("boosted_videos") or []) if v.get("caption_vi")]

    # Build date range from boost start date (VN TZ) through today (VN TZ)
    now_vn = datetime.now(VN_TZ)
    start_date = str(cfg.get("start_date_vn") or now_vn.strftime("%Y-%m-%d"))
    end_date = now_vn.strftime("%Y-%m-%d")

    sessions: list[dict] = []
    creative_rows: dict[str, dict] = {}
    session_raw: dict = {}

    use_port = cdp_port
    if use_port == 9223 and (ROOT / "config" / ".cdp9223.lock").exists():
        use_port = 9222

    with acquire_cdp_lock("WF19", wait_timeout_s=180, port=use_port):
        with sync_playwright() as p:
            attached = False
            try:
                browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{use_port}", timeout=8000)
                ctx = browser.contexts[0]
                attached = True
                page = ctx.new_page()
            except Exception:
                pdir = ROOT / "config" / ("seller_browser_profile" if use_port == 9222 else "seller_browser_profile_affiliate")
                ctx = p.chromium.launch_persistent_context(
                    user_data_dir=str(pdir),
                    channel="chrome",
                    headless=False,
                    viewport={"width": 1600, "height": 1000},
                    args=["--disable-blink-features=AutomationControlled", f"--remote-debugging-port={use_port}"],
                )
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
            try:
                page.set_viewport_size({"width": 1600, "height": 1000})
                captured_sessions = []
                captured_session_reqs = []
                captured_creatives = []

                def on_resp(resp):
                    u = resp.url
                    if resp.status != 200 or resp.request.method != "POST":
                        return
                    if "post_session_list" in u:
                        try:
                            captured_sessions.append(json.loads(resp.text()))
                        except Exception:
                            pass
                    elif "post_creative_list" in u or "post_video_list" in u:
                        try:
                            captured_creatives.append({"url": u, "data": json.loads(resp.text())})
                        except Exception:
                            pass

                def on_sreq(req):
                    if "post_session_list" in req.url and req.method == "POST":
                        try:
                            captured_session_reqs.append((req.url, json.loads(req.post_data or "{}")))
                        except Exception:
                            pass

                page.on("response", on_resp)
                page.on("request", on_sreq)
                page.goto("https://seller-vn.tiktok.com/ads-creation/dashboard?mpa=1&shop_region=VN", wait_until="domcontentloaded", timeout=60000)
                camp_hint = str(cfg.get("campaign_name") or "商品 GMV Max_单品_洗碗布")[:16]
                page.get_by_text(camp_hint, exact=False).first.wait_for(timeout=30000)
                time.sleep(2.5)
                try:
                    if page.locator("[data-testid='gmv-revamp-announcement-modal']").count() > 0:
                        page.keyboard.press("Escape")
                        time.sleep(1.0)
                except Exception:
                    pass

                # Open target campaign's Creative Boost drawer cleanly (y-aligned across split virtual tables!)
                # Active campaigns display "修改创意作品加热 (N)"; empty campaigns display "创意作品加热".
                clicked_row = False
                try:
                    nel = page.get_by_text(camp_hint, exact=False).first
                    nel.evaluate("el => el.scrollIntoView({block: 'center'})")
                    page.wait_for_timeout(800)
                    camp_box = nel.bounding_box()
                    if camp_box:
                        cy = camp_box["y"] + camp_box["height"] / 2.0
                        best_el = None
                        best_dy = 9999.0
                        for txt, is_exact in (("修改创意作品加热", False), ("创意作品加热", True)):
                            btns = page.get_by_text(txt, exact=is_exact)
                            for i in range(btns.count()):
                                el = btns.nth(i)
                                b = el.bounding_box()
                                if not b or b["width"] <= 0:
                                    continue
                                dy = abs((b["y"] + b["height"] / 2.0) - cy)
                                if dy < 55.0 and dy < best_dy:
                                    best_dy = dy
                                    best_el = el
                            if best_el is not None:
                                break
                        if best_el is not None:
                            best_el.click(force=True)
                            clicked_row = True
                except Exception:
                    pass
                if not clicked_row:
                    try:
                        mod_btn = page.get_by_text("修改创意作品加热", exact=False).first
                        if mod_btn.count() > 0:
                            mod_btn.click(force=True)
                            clicked_row = True
                    except Exception:
                        pass
                if not clicked_row:
                    page.get_by_text("创意作品加热", exact=True).nth(0).click(force=True)

                # Pump Playwright's event loop (NEVER bare time.sleep!) while waiting for post_session_list
                try:
                    page.get_by_text("正在加热", exact=False).first.wait_for(state="visible", timeout=10000)
                except Exception:
                    pass
                t_wait = time.time()
                while time.time() - t_wait < 8.0:
                    if captured_sessions:
                        page.wait_for_timeout(1200)
                        break
                    page.wait_for_timeout(400)

                # Inspect captured sessions & paginate if page_count > 1
                seen_sess_keys: set[str] = set()

                def _ingest_session_table(rows_list):
                    for r in (rows_list or []):
                        if not isinstance(r, dict):
                            continue
                        sk = str(r.get("gmv_max_session_id") or r.get("item_id") or "")
                        if sk and sk in seen_sess_keys:
                            continue
                        if sk:
                            seen_sess_keys.add(sk)
                        sessions.append(r)

                max_pages = 1
                for sc in captured_sessions:
                    session_raw = sc
                    d = sc.get("data") or {}
                    tbl = d.get("table") or d.get("table_v2") or []
                    if isinstance(tbl, list):
                        _ingest_session_table(tbl)
                    pag = d.get("pagination") or {}
                    try:
                        max_pages = max(max_pages, int(pag.get("page_count") or 1))
                    except Exception:
                        pass

                if max_pages > 1 and captured_session_reqs:
                    s_url, s_base = captured_session_reqs[-1]
                    for pg in range(2, min(max_pages + 1, 15)):
                        sq = json.loads(json.dumps(s_base))
                        if "common_req" in sq and isinstance(sq["common_req"], dict):
                            sq["common_req"]["page"] = pg
                        else:
                            sq["page"] = pg
                        try:
                            rj = page.evaluate(
                                """async ([u, body]) => {
                                    const r = await fetch(u, {
                                        method: 'POST',
                                        credentials: 'include',
                                        headers: {'content-type': 'application/json'},
                                        body: JSON.stringify(body),
                                    });
                                    return await r.json();
                                }""",
                                [s_url, sq],
                            )
                            tbl = ((rj or {}).get("data") or {}).get("table") or ((rj or {}).get("data") or {}).get("table_v2") or []
                            _ingest_session_table(tbl)
                        except Exception:
                            break

                # Query post_creative_list only if empty boost drawer opened (no sessions yet)
                api_url = (
                    f"https://seller-vn.tiktok.com/oec_ads/shopping/v1/oec/stat/post_creative_list"
                    f"?locale=zh&language=zh&oec_seller_id={shop_id}&aadvid={aadvid}"
                )
                req_payload_holder = []

                def on_req(req):
                    if "post_creative_list" in req.url and req.method == "POST":
                        try:
                            req_payload_holder.append(json.loads(req.post_data or "{}"))
                        except Exception:
                            pass

                page.on("request", on_req)
                if not sessions:
                    try:
                        ph = page.get_by_text("选择商品", exact=True)
                        if ph.count() >= 2:
                            box = ph.nth(1).bounding_box()
                            if box:
                                page.mouse.click(box["x"] + 80, box["y"] + box["height"] / 2)
                                time.sleep(1.5)
                                page.locator(f"text={product_id}").first.click(force=True)
                                time.sleep(3.5)
                    except Exception:
                        pass

                # Harvest any creatives already captured
                def _ingest_creative_table(rows_list):
                    for r in (rows_list or []):
                        if not isinstance(r, dict):
                            continue
                        iid = str(r.get("item_id") or "")
                        if iid:
                            creative_rows[iid] = r

                for cc in captured_creatives:
                    _ingest_creative_table(((cc.get("data") or {}).get("data") or {}).get("table"))

                # If we captured the exact request template, paginate post_creative_list cleanly (top-level page/page_size!)
                missing_ids = [iid for iid in target_item_ids if iid and iid not in creative_rows]
                if missing_ids and req_payload_holder:
                    base_req = dict(req_payload_holder[-1])
                    for pg in range(1, 35):
                        q_req = json.loads(json.dumps(base_req))
                        q_req["page"] = pg
                        q_req["page_size"] = 50
                        try:
                            resp_json = page.evaluate(
                                """async ([u, body]) => {
                                    const r = await fetch(u, {
                                        method: 'POST',
                                        credentials: 'include',
                                        headers: {'content-type': 'application/json'},
                                        body: JSON.stringify(body),
                                    });
                                    return await r.json();
                                }""",
                                [api_url, q_req],
                            )
                            tbl = ((resp_json or {}).get("data") or {}).get("table") or []
                            _ingest_creative_table(tbl)
                            if all(iid in creative_rows for iid in target_item_ids):
                                break
                            pag = ((resp_json or {}).get("data") or {}).get("pagination") or {}
                            if pg >= int(pag.get("page_count") or 1) or not tbl:
                                break
                        except Exception:
                            break

                # Fallback: also query Creative Assets `post_video_list` on manage-analyze for all boosted item_ids!
                missing_ids2 = [iid for iid in target_item_ids if iid and iid not in creative_rows]
                if missing_ids2 or not creative_rows:
                    vid_req_holder = []
                    def on_vreq(req):
                        if "post_video_list" in req.url and req.method == "POST":
                            try:
                                vid_req_holder.append((req.url, json.loads(req.post_data or "{}")))
                            except Exception:
                                pass
                    page.on("request", on_vreq)
                    page.goto(
                        "https://seller-vn.tiktok.com/ads-creation/manage-analyze"
                        "?origin=SC_ads_tab_button_PC&mpa=1&shop_region=VN&reporting_type=video",
                        wait_until="domcontentloaded",
                        timeout=60000,
                    )
                    try:
                        page.get_by_text("作品 ID").first.wait_for(timeout=25000)
                    except Exception:
                        pass
                    page.wait_for_timeout(2500)
                    for cc in captured_creatives:
                        if "post_video_list" in cc.get("url", ""):
                            _ingest_creative_table(((cc.get("data") or {}).get("data") or {}).get("table"))
                    if vid_req_holder:
                        v_url, v_base = vid_req_holder[-1]
                        vq = json.loads(json.dumps(v_base))
                        if "common_req" in vq and isinstance(vq["common_req"], dict):
                            creq = vq["common_req"]
                            creq["st"] = start_date
                            creq["et"] = end_date
                            creq["page"] = 1
                            creq["page_size"] = 50
                            flts = [f for f in (creq.get("filters") or []) if f.get("field") not in ("item_id", "spu_id")]
                            if target_item_ids:
                                flts.append({"field": "item_id", "filter_type": 10, "in_field_values": list(target_item_ids)})
                            else:
                                flts.append({"field": "spu_id", "filter_type": 10, "in_field_values": [product_id]})
                            creq["filters"] = flts
                        try:
                            for vpg in range(1, 15):
                                if "common_req" in vq and isinstance(vq["common_req"], dict):
                                    vq["common_req"]["page"] = vpg
                                rj = page.evaluate(
                                    """async ([u, body]) => {
                                        const r = await fetch(u, {
                                            method: 'POST',
                                            credentials: 'include',
                                            headers: {'content-type': 'application/json'},
                                            body: JSON.stringify(body),
                                        });
                                        return await r.json();
                                    }""",
                                    [v_url, vq],
                                )
                                vtbl = ((rj or {}).get("data") or {}).get("table") or []
                                _ingest_creative_table(vtbl)
                                if all(iid in creative_rows for iid in target_item_ids):
                                    break
                                vpag = ((rj or {}).get("data") or {}).get("pagination") or {}
                                if vpg >= int(vpag.get("page_count") or 1) or not vtbl:
                                    break
                        except Exception:
                            pass
            finally:
                try:
                    if attached:
                        page.close()
                    else:
                        ctx.close()
                except Exception:
                    pass

    return {
        "fetched_at": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)"),
        "date_range_vn": f"{start_date} ~ {end_date}",
        "sessions": sessions,
        "session_raw_count": len(sessions),
        "creatives_by_id": creative_rows,
    }


def classify_video(m: dict) -> tuple[str, str]:
    spend = m["cost_vnd"]
    impr = m["impressions"]
    p2s = m["play_2s_pct"]
    ctr = m["ctr_pct"]
    cvr = m["cvr_pct"]
    orders = m["orders"]
    roi = m["roi"]

    if impr < 200 and spend < 15000:
        return "WARMING", "曝光爬坡中（<200曝光），继续观察"
    if (orders >= 2 and roi >= 2.2) or (orders >= 3 and roi >= 1.65):
        return "SCALE", f"🔥 爆款赢家！实盘出 {orders} 单 / ROI {roi:.2f} (0%佣金保本1.45) / CVR={cvr:.1f}%，建议裂变+加注"
    if spend >= 40000 and orders == 0:
        if cvr >= 5.0 and spend < 58000:
            return "HOLD", f"🟡 已出站内转化(CVR={cvr:.1f}% / 2s={p2s:.1f}%)但ROI2归因延迟中，待归因落账后定夺"
        if p2s < 30.0:
            return "KILL_HOOK", f"❌ 止损重做钩子：花 {spend:,}₫ 0单且 2s={p2s:.1f}% 偏低（前2秒未拦住划走）"
        return "KILL_CLOSE", f"⚠️ 钩子过关但尾帧转化弱：2s={p2s:.1f}% / CTR={ctr:.2f}% 但 0单，需强化后半段痛点证据与价格促单"
    if spend >= 50000 and orders == 1 and roi < 0.6:
        return "KILL_CLOSE", f"❌ 止损低效单：花 {spend:,}₫ 仅 1 单 (ROI={roi:.2f})，远低于 1.45 保本线，建议关停止血"
    if p2s >= 48.0 and (ctr >= 2.5 or orders >= 1):
        return "HOLD", f"🟡 潜力股：2s={p2s:.1f}% / CTR={ctr:.2f}% / 出单={orders}，继续放量跑满观察转化"
    return "HOLD", f"🟡 测试中：花 {spend:,}₫ / 曝光 {impr:,} / 2s={p2s:.1f}% / 出单 {orders}"


def build_feedback(
    cfg: dict,
    live: dict,
    run_calibrator: bool = True,
    out_json_path: Path | None = None,
    out_md_path: Path | None = None,
) -> dict:
    boosted = cfg.get("boosted_videos") or []
    by_id = live.get("creatives_by_id") or {}
    # Index Creative Boost sessions (post_session_list) by item_id — authoritative source of real boost spend!
    sess_by_id: dict[str, dict] = {}
    for sr in (live.get("sessions") or []):
        if not isinstance(sr, dict):
            continue
        siid = str(sr.get("item_id") or "")
        if siid:
            # Prefer row with higher mixed_real_cost if duplicate sessions exist
            prev = sess_by_id.get(siid)
            if not prev or _num(sr.get("mixed_real_cost")) >= _num(prev.get("mixed_real_cost")):
                sess_by_id[siid] = sr

    # Also index video analytics (post_video_list) by prefix of material_name
    by_cap = {}
    for iid, row in by_id.items():
        mn = str(row.get("material_name") or row.get("video_name") or "").strip().lower()
        if mn:
            by_cap[mn[:32]] = row

    rows_out = []
    tot_spend = 0.0
    tot_gmv = 0.0
    tot_orders = 0
    tot_impr = 0
    tot_clicks = 0

    for bv in boosted:
        iid = str(bv.get("item_id") or "")
        cap_key = str(bv.get("caption_vi") or "").strip().lower()[:32]
        raw = by_id.get(iid) or by_cap.get(cap_key) or {}
        sraw = sess_by_id.get(iid) or {}

        # Merge authoritative Creative Boost session metrics (spend/show/click) + Video analytics (2s/6s/CVR/orders/GMV)
        s_cost = round(_num(sraw.get("mixed_real_cost") or sraw.get("cost") or sraw.get("billed_cost")))
        v_cost = round(_num(raw.get("mixed_real_cost") or raw.get("cost") or raw.get("billed_cost")))
        cost = max(s_cost, v_cost)

        s_gmv = round(_num(sraw.get("onsite_roi2_shopping_value") or sraw.get("gross_revenue") or sraw.get("gmv")))
        v_gmv = round(_num(raw.get("onsite_roi2_shopping_value") or raw.get("gross_revenue") or raw.get("gmv")))
        gmv = max(s_gmv, v_gmv)

        s_orders = int(round(_num(sraw.get("onsite_roi2_shopping_sku") or sraw.get("orders"))))
        v_orders = int(round(_num(raw.get("onsite_roi2_shopping_sku") or raw.get("orders"))))
        orders = max(s_orders, v_orders)

        s_impr = int(round(_num(sraw.get("roi2_show_cnt") or sraw.get("impressions"))))
        v_impr = int(round(_num(raw.get("roi2_show_cnt") or raw.get("impressions"))))
        impr = max(s_impr, v_impr)

        s_clicks = int(round(_num(sraw.get("roi2_click_cnt") or sraw.get("clicks"))))
        v_clicks = int(round(_num(raw.get("roi2_click_cnt") or raw.get("clicks"))))
        clicks = max(s_clicks, v_clicks)

        ctr = _pct(raw.get("roi2_ctr") or raw.get("ctr") or sraw.get("roi2_ctr"))
        if ctr == 0.0 and impr > 0 and clicks > 0:
            ctr = round(clicks / impr * 100.0, 2)
        cvr = _pct(raw.get("onsite_shopping_sku_cvr") or raw.get("cvr"))
        if cvr == 0.0 and clicks > 0 and orders > 0:
            cvr = round(orders / clicks * 100.0, 2)
        p2s = _pct(raw.get("play_2s_rate"))
        p6s = _pct(raw.get("play_6s_rate"))
        pover = _pct(raw.get("play_over_rate"))
        roi = round(_num(raw.get("onsite_mixed_real_roi2_shopping") or raw.get("roi") or sraw.get("onsite_mixed_real_roi2_shopping")), 2)
        if roi == 0.0 and cost > 0 and gmv > 0:
            roi = round(gmv / cost, 2)

        sinfo = sraw.get("session_info") if isinstance(sraw.get("session_info"), dict) else {}
        rec = {
            "slot_id": bv.get("slot_id"),
            "archetype": bv.get("archetype"),
            "psychology_engine": bv.get("psychology_engine"),
            "file": bv.get("file"),
            "item_id": iid or str(raw.get("item_id") or sraw.get("item_id") or ""),
            "ai_score": bv.get("ai_score"),
            "daily_budget_vnd": int(bv.get("daily_budget_vnd") or 50000),
            "caption_vi": bv.get("caption_vi"),
            "caption_zh": bv.get("caption_zh"),
            "cost_vnd": cost,
            "budget_spent_pct": round(cost / max(1, int(bv.get("daily_budget_vnd") or 50000)) * 100, 1),
            "impressions": impr,
            "clicks": clicks,
            "ctr_pct": ctr,
            "cvr_pct": cvr,
            "play_2s_pct": p2s,
            "play_6s_pct": p6s,
            "play_over_pct": pover,
            "orders": orders,
            "boost_session_orders": s_orders,
            "video_total_orders": v_orders,
            "gmv_vnd": gmv,
            "roi": roi,
            "session_active": bool(sraw),
            "session_id": str(sraw.get("gmv_max_session_id") or ""),
            "session_status": str(sinfo.get("status") or sinfo.get("session_status") or ""),
            "matched_live": bool(raw or sraw),
        }
        verdict, reason_zh = classify_video(rec)
        rec["verdict"] = verdict
        rec["reason_zh"] = reason_zh
        rows_out.append(rec)

        tot_spend += cost
        tot_gmv += gmv
        tot_orders += orders
        tot_impr += impr
        tot_clicks += clicks

    target_budget = int(cfg.get("total_daily_budget_vnd") or 200000)
    spend_pct = round(tot_spend / max(1, target_budget) * 100.0, 1)
    blended_roi = round(tot_gmv / tot_spend, 2) if tot_spend > 0 else 0.0
    start_ts = float(cfg.get("started_ts") or time.time())
    elapsed_hours = round((time.time() - start_ts) / 3600.0, 2)
    test_complete = bool(tot_spend >= target_budget * 0.90 or elapsed_hours >= float(cfg.get("duration_hours") or 24.0))

    # Sync back to products/dishcloth_zero_vn/creative_metrics.json for Phase 3 Calibrator!
    cm_path = ROOT / "products" / "dishcloth_zero_vn" / "creative_metrics.json"
    cm = _load_json(cm_path, {})
    if not isinstance(cm, dict):
        cm = {}
    for rec in rows_out:
        if rec["file"]:
            cm[rec["file"]] = {
                "item_id": rec["item_id"],
                "impressions": rec["impressions"],
                "clicks": rec["clicks"],
                "ctr_pct": rec["ctr_pct"],
                "cvr_pct": rec["cvr_pct"],
                "play_2s_rate": rec["play_2s_pct"],
                "play_6s_rate": rec["play_6s_pct"],
                "cost_vnd": rec["cost_vnd"],
                "orders": rec["orders"],
                "gmv_vnd": rec["gmv_vnd"],
                "roi": rec["roi"],
                "updated_at": live["fetched_at"],
            }
    _save_json(cm_path, cm)

    calibrator_summary = ""
    if run_calibrator and tot_impr >= 500:
        try:
            cp = subprocess.run(
                [sys.executable, str(ROOT / "engine" / "07c_auditor_calibrator.py")],
                capture_output=True,
                text=True,
                timeout=120,
            )
            calibrator_summary = (cp.stdout or "").strip()[-400:]
        except Exception as exc:
            calibrator_summary = f"calibrator_err: {exc}"

    rows_sorted = sorted(rows_out, key=lambda x: (x["orders"], x["roi"], x["play_2s_pct"]), reverse=True)
    summary = {
        "generated_at": live["fetched_at"],
        "date_range_vn": live["date_range_vn"],
        "campaign_id": cfg.get("campaign_id"),
        "campaign_name": cfg.get("campaign_name"),
        "product_id": cfg.get("product_id"),
        "target_budget_vnd": target_budget,
        "total_spend_vnd": int(tot_spend),
        "spend_pct": spend_pct,
        "total_impressions": tot_impr,
        "total_clicks": tot_clicks,
        "blended_ctr_pct": round(tot_clicks / max(1, tot_impr) * 100.0, 2),
        "total_orders": tot_orders,
        "total_gmv_vnd": int(tot_gmv),
        "blended_roi": blended_roi,
        "elapsed_hours": elapsed_hours,
        "test_complete": test_complete,
        "status_banner": "BOOST_COMPLETE" if test_complete else "BOOST_IN_PROGRESS",
        "videos": rows_sorted,
        "calibrator_summary": calibrator_summary,
    }
    _save_json(out_json_path or LATEST_JSON_PATH, summary)

    # Render concise Chinese CFO/Director Markdown feedback report
    title_str = str(cfg.get("test_name") or "洗碗巾 V2 最新规则 AI 视频 · 20万₫ 创意加热赛马复盘")
    md_lines = [
        f"# {title_str}",
        f"",
        f"- **统计时间**: {summary['generated_at']} | **已跑时长**: {elapsed_hours:.1f} 小时",
        f"- **状态**: {'✅ 已花完 / 到期，可决策放大' if test_complete else '⏳ 加热投放爬坡中'}",
        f"- **总消耗 / 预算**: **{int(tot_spend):,}₫ / {target_budget:,}₫ ({spend_pct:.1f}%)**",
        f"- **总成交**: **{tot_orders} 单** | **总 GMV**: **{int(tot_gmv):,}₫** | **综合 ROI**: **{blended_roi:.2f}** (0% 达人佣金，保本 ROI ≈ 1.45)",
        f"- **总曝光 / 点击 / CTR**: {tot_impr:,} / {tot_clicks:,} / {summary['blended_ctr_pct']:.2f}%",
        f"- **对标标杆（本店 15% 佣金达人爆款）**: Quyền Gia Dụng (2s=75.7%, 6s=65.1%, CTR=3.22%, CVR=21.3%, ROI=2.31)",
        f"",
        f"## 逐条 V2 钩子视频实盘排行",
        f"",
        f"| 钩子类型 | AI分 | 消耗 / 预算 | 曝光 | 2s播放 | 6s留存 | CTR | CVR | 单量 | GMV | ROI | 结论与动作 |",
        f"|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in rows_sorted:
        md_lines.append(
            f"| `{r['slot_id']}` ({r['psychology_engine']}) | {r['ai_score']} | "
            f"{r['cost_vnd']:,}₫ / {r['daily_budget_vnd']:,}₫ | {r['impressions']:,} | "
            f"{r['play_2s_pct']:.1f}% | {r['play_6s_pct']:.1f}% | {r['ctr_pct']:.2f}% | {r['cvr_pct']:.1f}% | "
            f"**{r['orders']}** | {r['gmv_vnd']:,}₫ | **{r['roi']:.2f}** | {r['reason_zh']} |"
        )
    if calibrator_summary:
        md_lines += ["", "## Phase 3 AI 审计官自动校准", f"```", calibrator_summary, "```"]
    md_target = out_md_path or REPORT_MD_PATH
    md_target.parent.mkdir(parents=True, exist_ok=True)
    md_target.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return summary


def main():
    ap = argparse.ArgumentParser(description="WF19: Dishcloth V2/V2.2 AI Video 200K Boost Tracker & Feedback")
    ap.add_argument("--cdp-port", type=int, default=9223)
    ap.add_argument("--no-calibrator", action="store_true")
    ap.add_argument("--test-cfg", default=str(TEST_CFG_PATH), help="Path to boost test config JSON")
    args = ap.parse_args()

    cfg_path = Path(args.test_cfg)
    cfg = _load_json(cfg_path, {})
    if not cfg or not cfg.get("boosted_videos"):
        print(f"[WF19 ERROR] Missing or empty {cfg_path}", flush=True)
        sys.exit(2)

    low_nm = cfg_path.name.lower()
    if "v25" in low_nm:
        out_json = ROOT / "config" / "dishcloth_link1_v25_boost_feedback_latest.json"
        out_md = ROOT / "tri_agent_hub" / "shared_files" / "洗碗布老主链_V2.5_双引擎合体_10万加热复盘报告_latest.md"
    elif "v24" in low_nm:
        out_json = ROOT / "config" / "dishcloth_link1_v24_boost_feedback_latest.json"
        out_md = ROOT / "tri_agent_hub" / "shared_files" / "洗碗布老主链_V2.4_王炸合体真分屏_15万加热复盘报告_latest.md"
    elif "v23" in low_nm:
        out_json = ROOT / "config" / "dishcloth_link1_v23_boost_feedback_latest.json"
        out_md = ROOT / "tri_agent_hub" / "shared_files" / "洗碗布老主链_V2.3_强对比真分屏_20万加热复盘报告_latest.md"
    elif "race2" in low_nm:
        out_json = ROOT / "config" / "dishcloth_race2_v22_boost_feedback_latest.json"
        out_md = ROOT / "tri_agent_hub" / "shared_files" / "洗碗巾赛马2链_V2.2_NativeUGC_20万加热复盘报告_latest.md"
    else:
        out_json = LATEST_JSON_PATH
        out_md = REPORT_MD_PATH

    live = fetch_live_boost_metrics(cfg, cdp_port=args.cdp_port)
    summary = build_feedback(cfg, live, run_calibrator=not args.no_calibrator, out_json_path=out_json, out_md_path=out_md)
    print(f"[{summary['status_banner']}] ({cfg.get('campaign_name','')}) Spend={summary['total_spend_vnd']:,}/{summary['target_budget_vnd']:,} VND ({summary['spend_pct']}%) | Orders={summary['total_orders']} | GMV={summary['total_gmv_vnd']:,} VND | ROI={summary['blended_roi']} | Elapsed={summary['elapsed_hours']}h", flush=True)
    for r in summary["videos"]:
        print(f"  - {r['slot_id']:22s} | item={r['item_id']} | spend={r['cost_vnd']:6,} | impr={r['impressions']:5,} | 2s={r['play_2s_pct']:4.1f}% | 6s={r['play_6s_pct']:4.1f}% | CTR={r['ctr_pct']:4.2f}% | CVR={r['cvr_pct']:4.1f}% | ord={r['orders']:2d} | ROI={r['roi']:4.2f} | {r['verdict']}", flush=True)
    print(f"[REPORT] {out_md}", flush=True)


if __name__ == "__main__":
    main()
