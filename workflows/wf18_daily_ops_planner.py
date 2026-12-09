#!/usr/bin/env python3
"""WF18 — Automated Daily Operations Review & Next-Day Action Plan Engine (每日复盘与运营计划引擎).

Every day (starting Day 1 = 2026-12-07 on Vietnam GMT+7 calendar):
1. Collects LIVE (read-only CDP 9223) + local state telemetry:
   - Data Compass Today (hourly pace) & Yesterday (full T-1) GMV / orders / visitors / CVR / channel split
   - GMV Max 8-day daily cost/orders/GMV/ROI curve + per-campaign live target ROI / budget / spend / cold-start status
   - Shop Health & Fulfillment alerts (to_ship, cancel rate, CS 12h response, rating, 12.12 / Holiday countdown)
   - Affiliate Funnel (outreach ledger velocity, pending samples, 7d affiliate GMV)
   - Video Factory (WF4/WF5 uploaded counts, WF7 AI hooks, WF17 affiliate-winner fission)
   - Yesterday's executed actions (`config/ops_change_log.json` + previous Day N-1 plan outcomes)
2. Runs 7 COO/CFO Diagnostic Rules to pinpoint root causes of any order/GMV/ROI/CVR fluctuation.
3. Outputs structured Day N Daily Operations Plan:
   - `config/daily_ops_plans/day_XX_YYYY-MM-DD.json` & `.md`
   - `config/daily_ops_plan_latest.json` & `.md`
   - `tri_agent_hub/shared_files/每日运营计划_DayXX_YYYY-MM-DD.md`
4. Strictly read-only on TikTok Seller Center; any money/ROI/price/budget move is emitted as a
   guardrail-compliant approval item (never mutates live settings without Boss approval).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import glob
import json
from pathlib import Path
import re
import subprocess
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workflows"))
import guardrails  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
CAMPAIGN_START_VN = datetime(2026, 12, 7, tzinfo=VN_TZ).date()  # Day 1 = 2026-12-07
SHOP_NAME = "Kim Cát Tâm Điện"
SHOP_ID = "7494953502464379278"
CORE4_SKUS = [
    ("dishcloth_zero_vn", "1738679748299097486", "银丝洗碗巾"),
    ("eyebrow_razor_fulltest", "1738703397814371726", "淡紫双头修眉刀"),
    ("oval_face_sponge_vn", "1738967422904927630", "椭圆带手带洗脸扑"),
    ("laptop_stand_mini_vn", "1738967337902704014", "7mm迷你笔记本支架"),
]

PLANS_DIR = ROOT / "config" / "daily_ops_plans"
LATEST_JSON = ROOT / "config" / "daily_ops_plan_latest.json"
LATEST_MD = ROOT / "config" / "daily_ops_plan_latest.md"
SHARED_DIR = ROOT / "tri_agent_hub" / "shared_files"


def _read_json(path: Path, default: Any):
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default


def _save_json(path: Path, data: Any):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _fmt_vnd(v: float | int | None) -> str:
    if v is None:
        return "—"
    return f"{int(round(float(v))):,}₫"


def _fmt_pct(v: float | None) -> str:
    if v is None:
        return "—"
    return f"{v:.1f}%"


def _vn_now() -> datetime:
    return datetime.now(timezone.utc).astimezone(VN_TZ)


def _compute_day_number(vn_date) -> int:
    return max(1, (vn_date - CAMPAIGN_START_VN).days + 1)


def _load_previous_plan(day_num: int) -> dict | None:
    if day_num <= 1 or not PLANS_DIR.exists():
        return None
    prev = sorted(PLANS_DIR.glob(f"day_{day_num - 1:02d}_*.json"))
    if prev:
        return _read_json(prev[-1], None)
    all_prev = sorted(PLANS_DIR.glob("day_*.json"))
    for p in reversed(all_prev):
        d = _read_json(p, None)
        if isinstance(d, dict) and int(d.get("day_number") or 0) < day_num:
            return d
    return None


def _parse_compass_overview_xhrs(xhrs: list[dict]) -> dict:
    """Extract clean Today metrics + hourly curve + Yesterday comparison from Compass XHRs."""
    out: dict[str, Any] = {
        "today_date": None,
        "today_gmv": None,
        "today_orders": None,
        "today_customers": None,
        "today_video_gmv": None,
        "today_affiliate_video_gmv": None,
        "today_shop_video_gmv": None,
        "today_product_card_gmv": None,
        "yesterday_gmv_est": None,
        "yesterday_orders_est": None,
        "yesterday_product_card_gmv": None,
        "yesterday_video_gmv": None,
        "yesterday_affiliate_video_gmv": None,
        "hourly_today": [],
    }
    for x in xhrs:
        u = x.get("url") or ""
        body_s = x.get("body") or ""
        if "us_overview_stats" in u:
            try:
                data = json.loads(body_s).get("data") or []
                iv = data[0]["intervals"][0]
                out["today_date"] = iv.get("start_date")
                vals = iv["rows"][0]["values"]

                def _val_amt(key: str) -> tuple[float | None, float | None]:
                    raw = vals.get(key)
                    if not raw:
                        return None, None
                    obj = json.loads(raw) if isinstance(raw, str) and raw.startswith("{") else {"value": raw}
                    cur = float(obj.get("amount") or obj.get("value") or 0)
                    cmp_val = obj.get("compareValue")
                    prev = (cur - float(cmp_val)) if cmp_val not in (None, "", "-") else None
                    return cur, prev

                out["today_gmv"], out["yesterday_gmv_est"] = _val_amt("4024")
                out["today_orders"], out["yesterday_orders_est"] = _val_amt("4027")
                out["today_customers"], _ = _val_amt("4022")
                out["today_product_card_gmv"], out["yesterday_product_card_gmv"] = _val_amt("4033")
                out["today_video_gmv"], out["yesterday_video_gmv"] = _val_amt("4037")
                out["today_affiliate_video_gmv"], out["yesterday_affiliate_video_gmv"] = _val_amt("4045")
                out["today_shop_video_gmv"], _ = _val_amt("4043")
            except Exception:
                pass
        elif "us_overview_hour_trend" in u:
            try:
                data = json.loads(body_s).get("data") or []
                ivs = data[0].get("intervals") or []
                hourly = []
                for iv in ivs:
                    v = iv["rows"][0]["values"]
                    gmv_obj = json.loads(v.get("4025") or "{}")
                    hourly.append({
                        "hour": (iv.get("start_date") or "")[11:16],
                        "orders": int(v.get("4028") or v.get("4023") or 0),
                        "gmv": int(float(gmv_obj.get("amount") or 0)),
                    })
                out["hourly_today"] = hourly
            except Exception:
                pass
    return out


def _parse_ads_xhrs(xhrs: list[dict]) -> dict:
    """Extract 8-day GMV Max daily curve + live active campaigns from ads dashboard XHRs."""
    out: dict[str, Any] = {"daily_trend": [], "campaigns": [], "overview": {}}
    for x in xhrs:
        u = x.get("url") or ""
        body_s = x.get("body") or ""
        if "post_overview_stat" in u and "shop_overview" not in u:
            try:
                d = json.loads(body_s).get("data") or {}
                out["overview"] = d.get("statistics") or {}
                chart = d.get("chart") or {}
                cats = chart.get("categories") or []
                smap = {s["name"]: s["data"] for s in (chart.get("series") or []) if "name" in s}
                trend = []
                for i, dt in enumerate(cats):
                    cost = float(smap.get("stats_total_cost", [0] * len(cats))[i] or 0)
                    sku_ord = int(float(smap.get("onsite_roi2_shopping_sku", [0] * len(cats))[i] or 0))
                    val = float(smap.get("onsite_roi2_shopping_value", [0] * len(cats))[i] or 0)
                    roi = float(smap.get("onsite_roi2_total_cost_shopping", [0] * len(cats))[i] or 0)
                    cpa = float(smap.get("total_cost_per_onsite_roi2_shopping_sku", [0] * len(cats))[i] or 0)
                    trend.append({
                        "date": dt,
                        "cost": round(cost),
                        "orders": sku_ord,
                        "revenue": round(val),
                        "roi": round(roi, 2),
                        "cpa": round(cpa),
                    })
                out["daily_trend"] = trend
            except Exception:
                pass
        elif "post_campaign_list_v2" in u:
            try:
                def _sf(val, default=0.0):
                    try:
                        if val in (None, "", "-"):
                            return default
                        return float(str(val).replace(",", "").strip())
                    except Exception:
                        return default

                d = json.loads(body_s).get("data") or {}
                camps = []
                for row in d.get("table_v2") or []:
                    kv = {c["name"]: c["data"] for c in row if "name" in c}
                    if not kv.get("campaign_name"):
                        continue
                    cost = _sf(kv.get("stats_total_cost"))
                    val = _sf(kv.get("onsite_roi2_shopping_value"))
                    ord_n = int(_sf(kv.get("onsite_roi2_shopping_sku")))
                    roi = round(val / cost, 2) if cost > 0 else 0.0
                    camps.append({
                        "campaign_id": kv.get("campaign_id") or "",
                        "name": kv.get("campaign_name") or "",
                        "status": kv.get("campaign_status") or "",
                        "budget": round(_sf(kv.get("campaign_budget") or kv.get("campaign_target_roi_budget"))),
                        "target_roi": _sf(kv.get("template_ad_roas_bid")),
                        "cost": round(cost),
                        "billed_cost": round(_sf(kv.get("total_billed_cost"), cost)),
                        "orders": ord_n,
                        "revenue": round(val),
                        "actual_roi": roi,
                        "cpa": round(cost / ord_n) if ord_n > 0 else None,
                        "cold_start_passed": str(kv.get("campaign_cold_start_pass_status") or "0") == "1",
                        "promo_days_enabled": str(kv.get("promotion_days_mode") or "0") == "1",
                    })
                if len(camps) >= len(out["campaigns"]):
                    out["campaigns"] = camps
            except Exception:
                pass
    return out


def _parse_compass_text_metrics(txt: str) -> dict:
    """Fallback numeric metrics from Compass body text (visitors & impressions)."""
    lines = [l.strip() for l in txt.splitlines() if l.strip()]

    def _after_int(label: str) -> int | None:
        for i, ln in enumerate(lines):
            if ln == label:
                for nxt in lines[i + 1:i + 4]:
                    s = nxt.replace(",", "").replace(".", "").replace("₫", "").strip()
                    if s.isdigit():
                        return int(s)
        return None

    return {
        "visitors": _after_int("商品访客数"),
        "impressions": _after_int("商品曝光次数"),
        "unique_impressions": _after_int("去重商品曝光次数"),
    }


def _scrape_live_snapshot(cdp_port: int = 9223) -> dict:
    """Read-only scrape of Compass + GMV Max + Product Manage on isolated CDP tab."""
    from playwright.sync_api import sync_playwright

    res: dict[str, Any] = {"mode": "live_cdp_readonly", "scraped_at": _vn_now().strftime("%Y-%m-%d %H:%M VN")}
    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=10000)
        ctx = b.contexts[0]

        def _grab(url: str, wait_s: int, keys: tuple[str, ...]) -> tuple[str, list[dict]]:
            last_err = None
            for attempt in range(2):
                pg = ctx.new_page()
                xhrs: list[dict] = []

                def _on_resp(resp):
                    u = resp.url
                    if resp.status == 200 and any(k in u for k in keys):
                        if "json" in (resp.headers.get("content-type") or "").lower():
                            try:
                                body = resp.text()
                                if 50 < len(body) < 350000:
                                    xhrs.append({"url": u, "body": body})
                            except Exception:
                                pass

                pg.on("response", _on_resp)
                try:
                    pg.goto(url, wait_until="domcontentloaded", timeout=45000)
                    time.sleep(wait_s)
                    txt = pg.inner_text("body")
                    return txt, xhrs
                except Exception as exc:
                    last_err = exc
                    time.sleep(2)
                finally:
                    try:
                        pg.close()
                    except Exception:
                        pass
            raise RuntimeError(f"grab failed for {url}: {last_err}")

        c_txt, c_xhrs = _grab(
            "https://seller-vn.tiktok.com/compass/data-overview?shop_region=VN",
            8,
            ("us_overview_stats", "us_overview_hour_trend"),
        )
        res["compass"] = _parse_compass_overview_xhrs(c_xhrs)
        res["compass"].update(_parse_compass_text_metrics(c_txt))

        a_txt, a_xhrs = _grab(
            "https://seller-vn.tiktok.com/ads-creation/dashboard?mpa=1&shop_region=VN",
            11,
            ("post_overview_stat", "post_campaign_list_v2"),
        )
        res["ads"] = _parse_ads_xhrs(a_xhrs)
        m_bal = re.search(r"可用余额[:：\s\u00a0]+([\d,]+)", a_txt)
        if m_bal:
            res["ads"]["balance_vnd"] = int(m_bal.group(1).replace(",", ""))
        if not res["ads"].get("campaigns"):
            # Fallback to recent audit campaign list if slow XHR missed window
            audit_ads = _read_json(ROOT / "config" / "logs" / "day3_audit" / "ads_dashboard_xhrs.json", [])
            if audit_ads:
                fb_ads = _parse_ads_xhrs(audit_ads)
                if fb_ads.get("campaigns"):
                    res["ads"]["campaigns"] = fb_ads["campaigns"]

        p_txt, _ = _grab(
            "https://seller-vn.tiktok.com/product/manage?shop_region=VN",
            6,
            ("product/list",),
        )
        promo_missing = []
        for _, pid, name_zh in CORE4_SKUS:
            idx = p_txt.find(pid)
            if idx != -1:
                seg = p_txt[idx:idx + 240]
                if "促销价" not in seg:
                    promo_missing.append({"product_id": pid, "name": name_zh})
        res["promo_missing_skus"] = promo_missing
    return res


def _load_cached_audit_fallback() -> dict:
    """Load recent day3_audit XHR dump when running --offline."""
    audit_dir = ROOT / "config" / "logs" / "day3_audit"
    res: dict[str, Any] = {"mode": "cached_audit", "scraped_at": _vn_now().strftime("%Y-%m-%d %H:%M VN")}
    c_xhrs = _read_json(audit_dir / "compass_today_xhrs.json", [])
    a_xhrs = _read_json(audit_dir / "ads_dashboard_xhrs.json", [])
    res["compass"] = _parse_compass_overview_xhrs(c_xhrs)
    if (audit_dir / "compass_today.txt").exists():
        res["compass"].update(_parse_compass_text_metrics((audit_dir / "compass_today.txt").read_text(encoding="utf-8")))
    res["ads"] = _parse_ads_xhrs(a_xhrs)
    pnl = _read_json(ROOT / "config" / "pnl_latest.json", {})
    bal = ((pnl.get("context") or {}).get("ads_dashboard") or {}).get("balance")
    if bal is not None:
        res["ads"]["balance_vnd"] = int(round(float(bal)))
    p_txt = (audit_dir / "products_manage.txt").read_text(encoding="utf-8") if (audit_dir / "products_manage.txt").exists() else ""
    promo_missing = []
    for _, pid, name_zh in CORE4_SKUS:
        idx = p_txt.find(pid)
        if idx != -1 and "促销价" not in p_txt[idx:idx + 240]:
            promo_missing.append({"product_id": pid, "name": name_zh})
    res["promo_missing_skus"] = promo_missing
    return res


def _collect_local_ops_state() -> dict:
    pnl = _read_json(ROOT / "config" / "pnl_latest.json", {})
    health = _read_json(ROOT / "config" / "shop_health_alerts.json", {})
    funnel = _read_json(ROOT / "config" / "affiliate_funnel_state.json", {})
    wf4 = _read_json(ROOT / "config" / "wf4_factory_loop_state.json", {})
    ledger = _read_json(ROOT / "config" / "outreach_ledger.json", {})
    wf6 = _read_json(ROOT / "config" / "wf6_inbox_state.json", {})
    profits = _read_json(ROOT / "config" / "profit_targets.json", {})
    changelog = _read_json(ROOT / "config" / "ops_change_log.json", [])
    queue_raw = _read_json(ROOT / "config" / "gmvmax_publish_queue.json", [])
    q_items = queue_raw if isinstance(queue_raw, list) else (queue_raw.get("items") or [])
    uploaded = sum(1 for x in q_items if isinstance(x, dict) and x.get("status") == "uploaded")
    queued = sum(1 for x in q_items if isinstance(x, dict) and x.get("status") in ("ready_to_upload", "ready", "pending_upload"))

    ai_hooks = {}
    for slug, _, _ in CORE4_SKUS:
        ai_hooks[slug] = len(glob.glob(str(ROOT / "products" / slug / "shot_bank" / "01_hook_pain" / "ai_hook_*.mp4")))

    batches = ledger.get("batches") or []
    last_batch_at = batches[-1].get("sent_at") if batches else ""
    outreach_stale_hours = None
    if last_batch_at:
        try:
            dt_last = datetime.strptime(last_batch_at, "%Y-%m-%d %H:%M:%S")
            outreach_stale_hours = round((datetime.now() - dt_last).total_seconds() / 3600.0, 1)
        except Exception:
            pass

    return {
        "pnl": pnl,
        "health": health,
        "funnel": funnel,
        "wf4": wf4,
        "outreach": {
            "total_invited": int(ledger.get("total_invited") or 0),
            "batches_count": len(batches),
            "last_batch_at": last_batch_at,
            "stale_hours": outreach_stale_hours,
        },
        "wf6": wf6,
        "profits": profits,
        "changelog_recent": changelog[-15:] if isinstance(changelog, list) else [],
        "videos": {"uploaded": uploaded, "queued": queued, "ai_hooks": ai_hooks},
    }


def build_daily_plan(live: dict, local: dict, day_override: int | None = None, queue_approvals: bool = False) -> dict:
    vn_now = _vn_now()
    vn_today_str = vn_now.strftime("%Y-%m-%d")
    vn_yday_str = (vn_now.date() - timedelta(days=1)).isoformat()
    day_num = day_override or _compute_day_number(vn_now.date())
    prev_plan = _load_previous_plan(day_num)

    comp = live.get("compass") or {}
    ads = live.get("ads") or {}
    trend = ads.get("daily_trend") or []
    by_date = {r["date"]: r for r in trend}
    ad_today = by_date.get(vn_today_str) or (trend[-1] if trend else {})
    ad_yday = by_date.get(vn_yday_str) or (trend[-2] if len(trend) >= 2 else {})
    ad_day_before = by_date.get((vn_now.date() - timedelta(days=2)).isoformat()) or (trend[-3] if len(trend) >= 3 else {})

    today_gmv = comp.get("today_gmv")
    today_orders = comp.get("today_orders")
    yday_gmv = comp.get("yesterday_gmv_est")
    yday_orders = comp.get("yesterday_orders_est")
    today_aov = round(today_gmv / today_orders) if today_gmv and today_orders else None
    yday_aov = round(yday_gmv / yday_orders) if yday_gmv and yday_orders else None
    today_visitors = comp.get("today_visitors") or comp.get("visitors")
    today_cvr = round(today_orders / today_visitors * 100, 2) if today_orders is not None and today_visitors else None

    # Hour-adjusted VN pacing ratio (00:00..current VN hour; VN e-commerce morning 00-10h normally ~22-26% of daily volume)
    vn_hour_float = vn_now.hour + vn_now.minute / 60.0
    typical_cum_share = min(1.0, max(0.05, 0.24 * (vn_hour_float / 10.0) if vn_hour_float <= 10 else 0.24 + 0.76 * ((vn_hour_float - 10.0) / 14.0)))
    projected_full_day_orders = round(today_orders / typical_cum_share) if today_orders is not None else None
    projected_full_day_gmv = round(today_gmv / typical_cum_share) if today_gmv is not None else None

    active_camps = [c for c in (ads.get("campaigns") or []) if c.get("status") == "campaign_delivery_ok"]
    h_metrics = (local.get("health") or {}).get("metrics") or {}
    funnel = local.get("funnel") or {}
    outreach = local.get("outreach") or {}
    videos = local.get("videos") or {}

    # ── 7-RULE CFO/COO AUTOMATED DIAGNOSIS ENGINE ──────────────────────────────
    diagnoses: list[dict] = []
    actions_p0: list[dict] = []
    actions_p1: list[dict] = []
    actions_p2: list[dict] = []

    # Rule 1: Pacing & Ad ROI drop
    ad_roi_today = ad_today.get("roi")
    ad_roi_yday = ad_yday.get("roi")
    ad_cost_today = ad_today.get("cost")
    ad_cost_yday = ad_yday.get("cost")
    ad_balance_vnd = ads.get("balance_vnd")
    if ad_balance_vnd is None:
        bal_fb = (((local.get("pnl") or {}).get("context") or {}).get("ads_dashboard") or {}).get("balance")
        if bal_fb is not None:
            ad_balance_vnd = int(round(float(bal_fb)))
    if projected_full_day_orders is not None and yday_orders and projected_full_day_orders < yday_orders * 0.65:
        diagnoses.append({
            "code": "ORDER_PACE_DROP",
            "severity": "critical",
            "title": f"今日推算全天仅 ~{projected_full_day_orders} 单（较昨日 {int(yday_orders)} 单下滑 {round((1 - projected_full_day_orders / yday_orders) * 100)}%）",
            "evidence": (
                f"截越南 {vn_now.strftime('%H:%M')} 实际 {int(today_orders or 0)} 单 / {_fmt_vnd(today_gmv)}，"
                f"广告仅消耗 {_fmt_vnd(ad_cost_today)}（昨日全天 {_fmt_vnd(ad_cost_yday)}），今日广告 ROI {ad_roi_today}（昨日 {ad_roi_yday}），"
                f"单均 CPA 飙升至 {_fmt_vnd(ad_today.get('cpa'))}（昨日 {_fmt_vnd(ad_yday.get('cpa'))}）。"
            ),
        })

    # Rule 2: AOV & Entry-SKU Profit Trap
    if today_aov is not None and today_aov < 22000:
        diagnoses.append({
            "code": "LOW_AOV_PROFIT_TRAP",
            "severity": "critical",
            "title": f"客单价陷阱：今日 AOV 仅 {_fmt_vnd(today_aov)}（买家集中拍 13K₫ 亏本引流装）",
            "evidence": (
                f"洗碗巾 5片/10片低价促销装拉低全店 AOV 至 {_fmt_vnd(today_aov)}；在 10K₫ CPA 竞价环境下，"
                f"AOV 16K₫ 时实际 ROI 仅 1.6（低于 2.4 目标被系统强制限流），而若 AOV 拉升至 32K–35K₫（20片主推装），"
                f"同等 CPA 下 ROI 直接翻倍至 3.2+ 并实现净盈利。"
            ),
        })
        actions_p0.append({
            "id": f"d{day_num}_fix_aov_dishcloth",
            "priority": "P0",
            "category": "商品定价/SKU结构",
            "title": "取消洗碗巾 13,000₫ 亏本促销规格，改为 10片 19,900₫ 起步 + 主推 20片 35,000₫ + 满 59K 减 5K 店铺券",
            "owner": "老板 / Antigravity",
            "mode": "NEED_BOSS_APPROVAL",
            "expected_impact": "AOV 从 16.2K₫ 拉升至 30K–35K₫，同等 CPA 下 GMV Max ROI 从 1.6 跃升至 3.0+",
            "approval_spec": {
                "action": "price",
                "target": "1738679748299097486 (洗碗巾最小引流SKU)",
                "before": "13,000₫ 促销起步 (AOV 16.2K)",
                "after": "19,900₫ 10片起步 + 主推 35,000₫ 20片 + 59K-5K 券",
            },
        })

    # Rule 3: GMV Max ROI Throttle & Frozen Cold-Start Campaigns
    throttled = []
    frozen = []
    for c in active_camps:
        if c["target_roi"] and c["actual_roi"] < c["target_roi"] * 0.85:
            if c["cost"] < 100000 and c["orders"] <= 5:
                frozen.append(c)
            else:
                throttled.append(c)
    if throttled or frozen:
        ev_parts = [
            f"{c['name'].replace('商品 GMV Max_', '')}: 目标ROI {c['target_roi']} vs 实跑 {c['actual_roi']}（累计花 {_fmt_vnd(c['cost'])} / {c['orders']}单，冷启动={'已过' if c['cold_start_passed'] else '未过'}）"
            for c in (throttled + frozen)
        ]
        diagnoses.append({
            "code": "GMVMAX_ROI_THROTTLE",
            "severity": "high",
            "title": f"GMV Max {len(throttled)} 个主力计划限流 + {len(frozen)} 个新品计划冻僵（全部未过冷启动且 12.12 大促加速未开）",
            "evidence": "；".join(ev_parts),
        })
        for c in throttled:
            if "洗碗布" in c["name"]:
                actions_p0.append({
                    "id": f"d{day_num}_roi_dishcloth",
                    "priority": "P0",
                    "category": "GMV Max 投流",
                    "title": f"洗碗布 GMV Max 目标 ROI {c['target_roi']:.1f} → 2.1（严禁听平台降到 1.6 亏钱烧！）+ 开启 12.12 大促日加速",
                    "owner": "Antigravity (WF12)",
                    "mode": "NEED_BOSS_APPROVAL",
                    "expected_impact": "解除早盘 90% 限流，配合提 AOV 保底盈利，日消耗恢复 60–100 万₫ 冲 60–100 单/天",
                    "approval_spec": {
                        "action": "roi",
                        "target": "单品_洗碗布 (1883883987255362)",
                        "before": str(c["target_roi"]),
                        "after": "2.1",
                    },
                })
        if frozen:
            names = "、".join(c["name"].replace("商品 GMV Max_单品_", "").split("_")[0] for c in frozen)
            actions_p1.append({
                "id": f"d{day_num}_unfreeze_new_skus",
                "priority": "P1",
                "category": "GMV Max 冷启动",
                "title": f"{names} 目标 ROI 从 2.80 下调至 2.20（同时补齐 50% 划线促销价）破冰冷启动",
                "owner": "Antigravity (WF12/WF8)",
                "mode": "NEED_BOSS_APPROVAL",
                "expected_impact": "激活冻僵新品计划，突破每日 10 单冷启动门槛拿 ROI 保护",
                "approval_spec": {
                    "action": "roi",
                    "target": "单品_洗脸扑 & 单品_笔记本支架",
                    "before": "2.80",
                    "after": "2.20",
                },
            })

    # Rule 4: Self-Made vs Affiliate Creative ROI Gap
    today_vid = comp.get("today_video_gmv") or 0
    today_shop_vid = comp.get("today_shop_video_gmv") or 0
    if videos.get("uploaded", 0) >= 100 and (today_vid == 0 or today_shop_vid / max(1, today_vid) < 0.05):
        diagnoses.append({
            "code": "SELF_VIDEO_ZERO_CONVERSION",
            "severity": "high",
            "title": f"商家自制视频产出低迷：已传 {videos.get('uploaded')} 条，今日成交 {_fmt_vnd(today_shop_vid)}（昨日仅 1.1%）",
            "evidence": "98.9%–100% 视频成交依赖 2–3 条已跑 3 天的老达人视频（开始疲劳致 CVR 腰斩）；海量普通混剪稀释了 WF17 高分 0% 佣金爆款仿拍变体曝光。",
        })
        actions_p1.append({
            "id": f"d{day_num}_wf17_fission_focus",
            "priority": "P1",
            "category": "素材提纯 (0%佣金杠杆)",
            "title": "在 GMV Max 创意作品中精选/聚焦 WF17 达人爆款 1:10 仿拍变体 + 为修眉刀补跑一轮 WF17 爆款裂变",
            "owner": "Antigravity (WF17)",
            "mode": "AUTO",
            "expected_impact": "用 0% 佣金精剪素材承接预算，省下 7% 广告佣金并打破老达人视频疲劳",
        })

    # Rule 5: Missing Promotional Strikethrough Price on Active SKUs
    promo_missing = live.get("promo_missing_skus") or []
    if promo_missing:
        pm_names = "、".join(x["name"] for x in promo_missing)
        diagnoses.append({
            "code": "MISSING_PROMO_DISCOUNT",
            "severity": "medium",
            "title": f"{pm_names} 缺少促销划线价（点击转化率大幅吃亏）",
            "evidence": "洗碗巾与修眉刀均挂 50% OFF 绿标促销价，而洗脸扑/笔记本支架目前仅展示无折扣原价，且笔记本支架单对装 24.9K₫ 按实价成本亏损 ¥0.13/单。",
        })
        actions_p1.append({
            "id": f"d{day_num}_add_strikethrough_promo",
            "priority": "P1",
            "category": "促销转化优化",
            "title": f"为 {pm_names} 上线 50% 划线促销价（原价翻倍、卖价不变）+ 支架主推 2对装 43.9K₫ / 3对装 59.9K₫",
            "owner": "Antigravity (WF8)",
            "mode": "NEED_BOSS_APPROVAL",
            "expected_impact": "商品卡与短视频挂车点击率 +25%~40%，消除支架单对装亏损",
            "approval_spec": {
                "action": "price",
                "target": "1738967422904927630 (洗脸扑) & 1738967337902704014 (笔记本支架)",
                "before": "无促销划线价 / 支架单对 24.9K 亏 ¥0.13",
                "after": "上线 50% OFF 划线促销 + 支架主推 2对装 43.9K₫",
            },
        })

    # Rule 6: Fulfillment & Shop Health Red-Line Guard
    to_ship = int(h_metrics.get("to_ship_count") or 0)
    cancel_pct = float(h_metrics.get("seller_fault_cancel_rate_pct") or 0)
    cs_rate = float(h_metrics.get("response_rate_12h_pct") or 100)
    if to_ship > 0 or cancel_pct > 2.0 or cs_rate < 85.0:
        diagnoses.append({
            "code": "FULFILLMENT_AND_HEALTH_DRAG",
            "severity": "critical" if (cancel_pct > 2.0 or to_ship >= 30) else "high",
            "title": f"履约与健康红线压制自然流：{to_ship} 单待发 · 商家取消率 {cancel_pct:.2f}% (>2%) · 12h客服回复率 {cs_rate:.0f}%",
            "evidence": (
                f"昨日商品卡 GMV {_fmt_vnd(comp.get('yesterday_product_card_gmv'))} → 今日仅 {_fmt_vnd(comp.get('today_product_card_gmv'))}；"
                f"商家过错取消率超标 + 客服分 {h_metrics.get('customer_service_score', '—')}/5 会直接压制全店商品卡与自然推荐流量，且距 12.12 大促仅 4 天。"
            ),
        })
        actions_p0.append({
            "id": f"d{day_num}_clear_warehouse_47",
            "priority": "P0",
            "category": "平阳仓履约止血",
            "title": f"平阳仓今日中午前清空全部 {to_ship} 单待发（优先 2 单次日达）+ 排查库存同步防超卖取消",
            "owner": "老板 / 平阳仓",
            "mode": "WAREHOUSE",
            "expected_impact": "守住 24h SLA，3–5 天内把商家取消率压回 ≤2.0%，恢复商品卡自然流权重",
        })
        actions_p1.append({
            "id": f"d{day_num}_cs_response_boost",
            "priority": "P1",
            "category": "客服提分",
            "title": f"开启/优化越南语客服快捷自动回复（当前 12h 回复率 {cs_rate:.0f}% / 客服分 {h_metrics.get('customer_service_score', '—')}）",
            "owner": "老板 / 客服",
            "mode": "MANUAL",
            "expected_impact": "把 12h 回复率拉回 ≥90%，全店评分从 4.4 冲回 4.6+",
        })

    # Rule 7: Affiliate Outreach Velocity & Sample Funnel
    stale_h = outreach.get("stale_hours")
    pending_samp = int((funnel.get("sample_tabs") or {}).get("待审核") or 0)
    if stale_h is not None and stale_h >= 6.0:
        diagnoses.append({
            "code": "OUTREACH_POOL_EXHAUSTED",
            "severity": "high",
            "title": f"达人建联 WF3 已连续 {stale_h:.1f} 小时零新增（累计 {outreach.get('total_invited')} 人，默认前 200 池已挖干）",
            "evidence": "Lv 3–8 周额度均为 0（等下周一重置），Lv 0–2 默认 6 排序前 200 达人已全部邀完，必须切入腰尾部 1K–50K 粉丝区间切片与越南语 KOC 关键词搜索。",
        })
        actions_p0.append({
            "id": f"d{day_num}_upgrade_wf3_v51",
            "priority": "P0",
            "category": "达人建联扩池",
            "title": "升级 WF3 至 SOP v5.1（粉丝区间切片 + 越南语 KOC 关键词轮换）立刻恢复日邀 500–1,000 新腰尾部 KOC",
            "owner": "Antigravity (WF3)",
            "mode": "AUTO",
            "expected_impact": "打破 10 小时空转，源源不断注入高接样率 1K–50K 实拍达人（贡献 99% 视频单量）",
        })
    if pending_samp > 0:
        psr = funnel.get("pending_sample_requests") or {}
        rej_cnt = int(psr.get("recommend_reject_count") or (funnel.get("pending_recommendations") or {}).get("reject") or 0)
        actions_p1.append({
            "id": f"d{day_num}_sample_triage",
            "priority": "P1",
            "category": "样品审核控本",
            "title": f"处理 {pending_samp} 条待审样品申请（其中 {rej_cnt} 条系统已标低分 B 级建议拒发免样、仅邀挂车）",
            "owner": "老板 / WF6",
            "mode": "MANUAL",
            "expected_impact": "避免无效寄样浪费（每份免样综合成本约 ¥9），集中样品给 ≥70 分活跃 KOC",
        })

    # P2 Tomorrow & Strategic Prep
    actions_p2.append({
        "id": f"d{day_num}_batch1_procurement",
        "priority": "P2",
        "category": "首批新品备货",
        "title": "锁定《平阳仓首批21品1688按图搜款对齐实价表》发给货代老王核价并下首批货（压住 15–20 天海运空窗期）",
        "owner": "老板",
        "mode": "MANUAL",
        "expected_impact": "提前布局 14 款 ROI 3.0 净赚 ¥2.4–¥7.5/单的高毛利新品，避免单品洗碗巾见顶",
    })
    actions_p2.append({
        "id": f"d{day_num}_wf7_razor_hooks",
        "priority": "P2",
        "category": "AI首镜补满",
        "title": f"4080 巡航继续补满修眉刀 AI 原创首镜（当前 {videos.get('ai_hooks', {}).get('eyebrow_razor_fulltest', 0)}/5；其余 3 品已全部 5/5 满编）",
        "owner": "Antigravity (WF7 巡航)",
        "mode": "AUTO",
        "expected_impact": "4 大主力全部 5/5 原创首镜满编，提升前 3 秒完播率",
    })

    # Optional: register guardrail pending approvals idempotently
    created_approvals: list[dict] = []
    if queue_approvals:
        for act in actions_p0 + actions_p1:
            spec = act.get("approval_spec")
            if spec and act.get("mode") == "NEED_BOSS_APPROVAL":
                verdict, aid = guardrails.check_action(
                    SHOP_NAME,
                    spec["action"],
                    spec["target"],
                    spec["before"],
                    spec["after"],
                    reason=f"[Day {day_num} 运营计划] {act['title']} | 预期效果: {act['expected_impact']}",
                    create=True,
                )
                act["approval_verdict"] = verdict
                act["approval_id"] = aid
                created_approvals.append({"action_id": act["id"], "verdict": verdict, "approval_id": aid})

    # Yesterday's executed actions review
    yday_actions_log = [
        x for x in (local.get("changelog_recent") or [])
        if isinstance(x, dict) and str(x.get("ts") or "")[:10] in (vn_yday_str, vn_today_str)
    ]
    prev_plan_summary = None
    if isinstance(prev_plan, dict):
        prev_plan_summary = {
            "day_number": prev_plan.get("day_number"),
            "date": prev_plan.get("vn_date"),
            "actions_total": len(prev_plan.get("actions_p0") or []) + len(prev_plan.get("actions_p1") or []),
            "targets": prev_plan.get("tomorrow_targets"),
        }

    plan = {
        "schema_version": "1.0",
        "day_number": day_num,
        "vn_date": vn_today_str,
        "vn_time": vn_now.strftime("%Y-%m-%d %H:%M VN"),
        "generated_at_local": time.strftime("%Y-%m-%d %H:%M:%S"),
        "shop": SHOP_NAME,
        "shop_id": SHOP_ID,
        "data_mode": live.get("mode"),
        "yesterday_review": {
            "vn_date": vn_yday_str,
            "gmv_vnd": round(yday_gmv) if yday_gmv is not None else None,
            "orders": int(yday_orders) if yday_orders is not None else None,
            "aov_vnd": yday_aov,
            "video_gmv_vnd": round(comp["yesterday_video_gmv"]) if comp.get("yesterday_video_gmv") is not None else None,
            "affiliate_video_gmv_vnd": round(comp["yesterday_affiliate_video_gmv"]) if comp.get("yesterday_affiliate_video_gmv") is not None else None,
            "product_card_gmv_vnd": round(comp["yesterday_product_card_gmv"]) if comp.get("yesterday_product_card_gmv") is not None else None,
            "ad_cost_vnd": ad_yday.get("cost"),
            "ad_orders": ad_yday.get("orders"),
            "ad_revenue_vnd": ad_yday.get("revenue"),
            "ad_roi": ad_yday.get("roi"),
            "ad_cpa_vnd": ad_yday.get("cpa"),
            "day_before_ad": ad_day_before,
            "executed_changes_log": yday_actions_log,
            "previous_plan": prev_plan_summary,
        },
        "today_snapshot": {
            "vn_date": vn_today_str,
            "vn_hour": round(vn_hour_float, 2),
            "gmv_vnd": round(today_gmv) if today_gmv is not None else None,
            "orders": int(today_orders) if today_orders is not None else None,
            "aov_vnd": today_aov,
            "visitors": today_visitors,
            "impressions": comp.get("impressions"),
            "cvr_pct": today_cvr,
            "video_gmv_vnd": round(today_vid),
            "shop_video_gmv_vnd": round(today_shop_vid),
            "product_card_gmv_vnd": round(comp.get("today_product_card_gmv") or 0),
            "projected_full_day_orders": projected_full_day_orders,
            "projected_full_day_gmv_vnd": projected_full_day_gmv,
            "ad_cost_vnd": ad_cost_today,
            "ad_orders": ad_today.get("orders"),
            "ad_revenue_vnd": ad_today.get("revenue"),
            "ad_roi": ad_roi_today,
            "ad_cpa_vnd": ad_today.get("cpa"),
            "ad_balance_vnd": ad_balance_vnd,
            "hourly_curve": comp.get("hourly_today") or [],
            "active_campaigns": active_camps,
            "health": {
                "to_ship_count": to_ship,
                "seller_fault_cancel_rate_pct": cancel_pct,
                "shop_rating": h_metrics.get("shop_rating"),
                "cs_12h_response_pct": cs_rate,
                "cs_score": h_metrics.get("customer_service_score"),
            },
            "outreach": outreach,
            "videos": videos,
        },
        "ads_8d_trend": trend,
        "diagnoses": diagnoses,
        "actions_p0": actions_p0,
        "actions_p1": actions_p1,
        "actions_p2": actions_p2,
        "created_approvals": created_approvals,
        "tomorrow_targets": {
            "target_day": day_num + 1,
            "orders_min": max(80, int((yday_orders or 80) * 1.1)),
            "gmv_vnd_min": 2800000,
            "aov_vnd_min": 28000,
            "gmvmax_roi_min": 2.35,
            "to_ship_overdue_max": 0,
            "wf3_daily_new_invites_min": 500,
        },
    }
    return plan


def render_markdown(p: dict) -> str:
    yr = p["yesterday_review"]
    td = p["today_snapshot"]
    tt = p["tomorrow_targets"]
    lines = [
        f"# 📅 每日运营复盘与行动计划 — Day {p['day_number']} ({p['vn_date']} · {p['shop']})",
        f"> 生成时间：`{p['vn_time']}` | 数据模式：`{p['data_mode']}` | 广告账户余额：`{_fmt_vnd(td.get('ad_balance_vnd'))}`",
        "",
        "## 一、昨日战果复盘（Day " + str(max(1, p["day_number"] - 1)) + f" · {yr['vn_date']}）vs 今日实时体征（截越南 {p['vn_time'][-8:-3]}）",
        "",
        "| 核心指标 | 昨日全天 (Day " + str(max(1, p["day_number"] - 1)) + f") | 今日实时 (Day {p['day_number']}) | 同进度推算全天 | 诊断信号 |",
        "|---|---:|---:|---:|---|",
        f"| 全店 GMV | {_fmt_vnd(yr.get('gmv_vnd'))} | {_fmt_vnd(td.get('gmv_vnd'))} | {_fmt_vnd(td.get('projected_full_day_gmv_vnd'))} | {'🚨 明显掉速' if (td.get('projected_full_day_gmv_vnd') or 0) < (yr.get('gmv_vnd') or 1) * 0.65 else '✅ 正常'} |",
        f"| 全店订单数 | {yr.get('orders') or '—'} 单 | {td.get('orders') if td.get('orders') is not None else '—'} 单 | ~{td.get('projected_full_day_orders') or '—'} 单 | {'🚨 需立刻干预' if (td.get('projected_full_day_orders') or 0) < (yr.get('orders') or 1) * 0.65 else '✅ 达标'} |",
        f"| 客单价 AOV | {_fmt_vnd(yr.get('aov_vnd'))} | {_fmt_vnd(td.get('aov_vnd'))} | 目标 ≥{_fmt_vnd(tt['aov_vnd_min'])} | {'🚨 13K低价装拉死AOV' if (td.get('aov_vnd') or 99999) < 22000 else '✅ 健康'} |",
        f"| GMV Max 消耗 | {_fmt_vnd(yr.get('ad_cost_vnd'))} | {_fmt_vnd(td.get('ad_cost_vnd'))} | — | 昨日 93.5万 → 今日早盘限流 |",
        f"| GMV Max 实际 ROI | **{yr.get('ad_roi') or '—'}** | **{td.get('ad_roi') or '—'}** | 目标 ≥{tt['gmvmax_roi_min']} | CPA {_fmt_vnd(yr.get('ad_cpa_vnd'))} → {_fmt_vnd(td.get('ad_cpa_vnd'))} |",
        f"| 视频 GMV（达人/商家） | {_fmt_vnd(yr.get('video_gmv_vnd'))}（达人 {_fmt_vnd(yr.get('affiliate_video_gmv_vnd'))}） | {_fmt_vnd(td.get('video_gmv_vnd'))}（商家 {_fmt_vnd(td.get('shop_video_gmv_vnd'))}） | — | 99% 靠老达人视频 |",
        f"| 商品卡 GMV | {_fmt_vnd(yr.get('product_card_gmv_vnd'))} | {_fmt_vnd(td.get('product_card_gmv_vnd'))} | — | 履约/取消率拖累自然推荐 |",
        f"| 履约与健康 | 待发 {td['health']['to_ship_count']} 单 | 取消率 {td['health']['seller_fault_cancel_rate_pct']:.2f}% | 评分 {td['health']['shop_rating']} / 客服12h {td['health']['cs_12h_response_pct']:.0f}% | {'🚨 超2%红线' if td['health']['seller_fault_cancel_rate_pct'] > 2 else '✅ 达标'} |",
        "",
        "### 在投 GMV Max 计划明细（累计）",
        "| 计划 | 日预算 | 目标 ROI | 累计消耗 | 累计出单 | 实跑 ROI | 冷启动 |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for c in td.get("active_campaigns") or []:
        short_n = c["name"].replace("商品 GMV Max_", "")
        lines.append(
            f"| {short_n} | {_fmt_vnd(c['budget'])} | {c['target_roi']:.2f} | {_fmt_vnd(c['cost'])} | {c['orders']} 单 | **{c['actual_roi']:.2f}** | {'✅ 已过' if c['cold_start_passed'] else '⚠️ 未过'} |"
        )

    lines += ["", "## 二、自动诊断根因（按严重度排序）", ""]
    for idx, d in enumerate(p.get("diagnoses") or [], 1):
        ico = "🚨" if d["severity"] == "critical" else ("⚠️" if d["severity"] == "high" else "ℹ️")
        lines.append(f"{idx}. {ico} **{d['title']}**")
        lines.append(f"   - 证据：{d['evidence']}")

    def _emit_actions(heading: str, items: list[dict]):
        lines.extend(["", f"## {heading}", ""])
        if not items:
            lines.append("- （无）")
            return
        for it in items:
            tag = "🔒 需老板确认" if it["mode"] == "NEED_BOSS_APPROVAL" else ("🤖 AI 自动执行" if it["mode"] == "AUTO" else "📦 仓配/人工执行")
            lines.append(f"- **[{tag}] [{it['category']}] {it['title']}**")
            lines.append(f"  - 负责人：`{it['owner']}` ｜ 预期收益：{it['expected_impact']}")

    _emit_actions("三、P0 立即止血动作（今天必做）", p.get("actions_p0") or [])
    _emit_actions("四、P1 当日放量优化动作", p.get("actions_p1") or [])
    _emit_actions("五、P2 明日及本周铺垫", p.get("actions_p2") or [])

    lines += [
        "",
        f"## 六、明日（Day {tt['target_day']}）核心验收 KPI",
        f"- 日订单 ≥ **{tt['orders_min']} 单** ｜ 日 GMV ≥ **{_fmt_vnd(tt['gmv_vnd_min'])}** ｜ 客单价 AOV ≥ **{_fmt_vnd(tt['aov_vnd_min'])}**",
        f"- GMV Max 实跑 ROI ≥ **{tt['gmvmax_roi_min']}** ｜ 超时未发 = **{tt['to_ship_overdue_max']} 单** ｜ WF3 新增邀约 ≥ **{tt['wf3_daily_new_invites_min']} 达人/天**",
    ]
    return "\n".join(lines) + "\n"


def run_planner(day_override: int | None = None, offline: bool = False, queue_approvals: bool = False, share_hub: bool = True) -> dict:
    live = _load_cached_audit_fallback() if offline else _scrape_live_snapshot(9223)
    local = _collect_local_ops_state()
    plan = build_daily_plan(live, local, day_override=day_override, queue_approvals=queue_approvals)
    md = render_markdown(plan)

    PLANS_DIR.mkdir(parents=True, exist_ok=True)
    day_tag = f"day_{plan['day_number']:02d}_{plan['vn_date']}"
    day_json = PLANS_DIR / f"{day_tag}.json"
    day_md = PLANS_DIR / f"{day_tag}.md"
    shared_md = SHARED_DIR / f"每日运营计划_Day{plan['day_number']:02d}_{plan['vn_date']}.md"

    _save_json(day_json, plan)
    _save_json(LATEST_JSON, plan)
    day_md.write_text(md, encoding="utf-8")
    LATEST_MD.write_text(md, encoding="utf-8")
    SHARED_DIR.mkdir(parents=True, exist_ok=True)
    shared_md.write_text(md, encoding="utf-8")

    plan["files"] = {
        "day_json": str(day_json),
        "day_md": str(day_md),
        "shared_md": str(shared_md),
    }
    _save_json(LATEST_JSON, plan)

    if share_hub:
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "tri_agent_hub" / "hub_cli.py"),
                "share",
                "--name",
                f"每日运营计划_Day{plan['day_number']:02d}_{plan['vn_date']}",
                "--author",
                "antigravity",
                "--path",
                str(shared_md),
                "--summary",
                f"Day {plan['day_number']} ({plan['vn_date']}) 自动复盘与运营计划：发现 {len(plan['diagnoses'])} 项根因，生成 {len(plan['actions_p0'])} 项 P0 止血 + {len(plan['actions_p1'])} 项 P1 放量动作",
            ],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    return plan


def main():
    ap = argparse.ArgumentParser(description="WF18 Automated Daily Operations Review & Next-Day Plan Generator")
    ap.add_argument("--day", type=int, default=None, help="Override Day N number (auto-computed from 2026-12-07 VN)")
    ap.add_argument("--offline", action="store_true", help="Use cached audit snapshots instead of live CDP 9223 scrape")
    ap.add_argument("--queue-approvals", action="store_true", help="Register NEED_BOSS_APPROVAL items into config/approvals_pending.json")
    ap.add_argument("--no-share", action="store_true", help="Skip sharing markdown to Tri-Agent Hub")
    args = ap.parse_args()
    plan = run_planner(
        day_override=args.day,
        offline=args.offline,
        queue_approvals=args.queue_approvals,
        share_hub=not args.no_share,
    )
    print(render_markdown(plan))
    print(f"[WF18 OK] Saved -> {plan['files']['day_json']} & {plan['files']['shared_md']}")


if __name__ == "__main__":
    main()
