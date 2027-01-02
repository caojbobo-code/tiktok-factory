#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
V5 Sample-to-Ads ROI Outcome Tracker (`engine/sample_outcome_tracker.py`) — 「以结果论 · 闭环复盘引擎」.

Records EVERY creator approved & shipped under our V4/V5 Sample Audit rubric with their immutable
Pre-Ship V5 Score Snapshot (`total_score`, `d1..d4`, `v5_category_slug`, `v5_vision_agent_verdict`,
`v5_visual_critique`, `sample_cost_rmb`), and automatically reconciles REAL post-ship results:
  1) Sample Fulfillment & Video Posting via Official P0 API (`202508/sample_applications/search`)
  2) Organic/Affiliate Video Views, Orders & GMV via Official P0 APIs (`202605/shop_videos/performance`, `202410/orders/search`)
  3) Real GMV Max Ad Spend, Ad Orders, Ad GMV, Ad ROI, CTR, CVR, 2s/6s View Rate via Official P1 API
     (`get_creative_video_report`) — **STRICTLY B-SHOP ONLY (L0 ZERO TOUCH ON C-SHOP ADS!)**.

Produces:
  - Durable JSON ledger: `config/sample_roi_cohort_ledger.json`
  - 3-Sheet Excel Post-Mortem Workbook: `tri_agent_hub/shared_files/V5审样寄样投流复盘台账_latest.xlsx`
  - Markdown Summary: `tri_agent_hub/shared_files/V5审样寄样投流复盘台账_latest.md`
  - Live JSON payload for `:8788/sample-audit` tab `📊 寄样投流复盘 (以结果论)`.
"""
from __future__ import annotations

import concurrent.futures
import json
import sys
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "config"
SHARED_DIR = ROOT / "tri_agent_hub" / "shared_files"
for _p in (str(ROOT), str(ROOT / "engine"), str(ROOT / "workflows")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

LEDGER_PATH = CFG / "sample_roi_cohort_ledger.json"
EXCEL_OUT = SHARED_DIR / "V5审样寄样投流复盘台账_latest.xlsx"
MD_OUT = SHARED_DIR / "V5审样寄样投流复盘台账_latest.md"
ACADEMY_XLSX = SHARED_DIR / "越南10类目_千条真实达人爆款逐镜拆解与剪辑蓝图_latest.xlsx"

VN_TZ = timezone(timedelta(hours=7))
FX_VND_PER_RMB = 3930.0
_LOCK = threading.Lock()


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def _today_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d")


def _load_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return default


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None or v == "":
            return default
        return float(str(v).replace(",", "").strip())
    except Exception:
        return default


def _to_int(v: Any, default: int = 0) -> int:
    try:
        return int(round(_to_float(v, float(default))))
    except Exception:
        return default


def score_to_bucket(score: int | None, vision_verdict: str = "") -> str:
    if score is None or score <= 0:
        return "00_历史未录基线"
    if score >= 90:
        return "01_90+分_王牌绿灯"
    if score >= 80:
        return "02_80-89分_强绿灯"
    if score >= 75:
        return "03_75-79分_绿灯门槛"
    if score >= 60:
        return "04_60-74分_黄灯复核"
    return "05_60分以下_特批观察"


def _days_since(ts_str: str) -> int:
    if not ts_str:
        return 0
    s = str(ts_str).strip()[:10]
    try:
        dt = datetime.strptime(s, "%Y-%m-%d").date()
        return max(0, (datetime.now(VN_TZ).date() - dt).days)
    except Exception:
        return 0


def load_ledger() -> dict[str, Any]:
    raw = _load_json(LEDGER_PATH, None)
    if isinstance(raw, dict) and isinstance(raw.get("records"), dict):
        return raw
    return {
        "schema_version": "1.0.0",
        "created_at_vn": _now_vn(),
        "updated_at_vn": _now_vn(),
        "last_outcome_refresh_vn": "",
        "records": {},
        "bucket_summary": [],
        "vision_summary": [],
        "calibration_notes": [],
    }


def save_ledger(data: dict[str, Any]) -> None:
    data["updated_at_vn"] = _now_vn()
    _save_json(LEDGER_PATH, data)


def enroll_approved_creators(
    shop_key: str,
    applicant_records: list[dict[str, Any]],
    *,
    unit_sample_cost_rmb: float = 7.5,
    approved_at_vn: str | None = None,
    source_tag: str = "BOSS_AUDIT_UI_V5",
) -> int:
    """Permanently snapshot pre-ship V5 scoring baseline for every approved creator (append/upsert safe)."""
    if shop_key not in ("b_shop", "c_shop") or not applicant_records:
        return 0
    ts = approved_at_vn or _now_vn()
    enrolled = 0
    with _LOCK:
        ledger = load_ledger()
        recs = ledger.setdefault("records", {})
        for a in applicant_records:
            handle = str(a.get("handle") or "").strip().lstrip("@")
            if not handle:
                continue
            hk = handle.lower()
            pid = str(a.get("requested_product_id") or "").strip()
            key = f"{shop_key}:{hk}:{pid or 'any'}"
            # Migrate old `:any` key if we now know exact product_id
            old_any = f"{shop_key}:{hk}:any"
            if pid and old_any in recs and key not in recs:
                recs[key] = recs.pop(old_any)
            existing = recs.get(key) or {}

            bd = a.get("breakdown") or {}
            tot_sc = _to_int(a.get("total_score"), _to_int(existing.get("v5_total_score"), 0))
            vr_v = str(a.get("v5_vision_agent_verdict") or existing.get("v5_vision_agent_verdict") or "").strip()
            crit = str(a.get("v5_visual_critique") or existing.get("v5_visual_critique") or "").strip()
            tier = str(a.get("tier") or existing.get("v5_tier") or "").strip()
            tier_lbl = str(a.get("tier_label") or existing.get("v5_tier_label") or "").strip()
            cat_slug = str(a.get("v5_category_slug") or existing.get("v5_category_slug") or "").strip()

            base = dict(existing)
            base.update({
                "cohort_key": key,
                "shop_key": shop_key,
                "shop_name": "B店(Kim Cát)" if shop_key == "b_shop" else "C店(Góc Nhà·0广告)",
                "handle": handle,
                "handle_lower": hk,
                "creator_open_id": str(a.get("creator_open_id") or existing.get("creator_open_id") or ""),
                "level": _to_int(a.get("level"), _to_int(existing.get("level"), 0)),
                "mcn_name": str(a.get("mcn_name") or existing.get("mcn_name") or ""),
                "approved_at_vn": str(existing.get("approved_at_vn") or ts),
                "source_tag": str(existing.get("source_tag") or source_tag),
                "application_ids": sorted(set(list(existing.get("application_ids") or []) + list(a.get("application_ids") or []))),
                "product_id": pid or str(existing.get("product_id") or ""),
                "product_title": str(a.get("requested_product_title") or existing.get("product_title") or ""),
                "sample_cost_rmb": float(existing.get("sample_cost_rmb") or unit_sample_cost_rmb or 7.5),
                # Immutable V5 Pre-Ship Score Baseline (only fill if higher fidelity / missing)
                "v5_total_score": tot_sc,
                "v5_bucket": score_to_bucket(tot_sc, vr_v),
                "v5_tier": tier,
                "v5_tier_label": tier_lbl,
                "v5_category_slug": cat_slug,
                "d1_video_quality_50": _to_int(bd.get("d1_video_quality"), _to_int(existing.get("d1_video_quality_50"), 0)),
                "d2_video_sales_25": _to_int(bd.get("d2_video_sales"), _to_int(existing.get("d2_video_sales_25"), 0)),
                "d3_fulfillment_15": _to_int(bd.get("d3_fulfillment"), _to_int(existing.get("d3_fulfillment_15"), 0)),
                "d4_fit_traffic_10": _to_int(bd.get("d4_fit_traffic"), _to_int(existing.get("d4_fit_traffic_10"), 0)),
                "v5_vision_agent_verdict": vr_v,
                "v5_visual_critique": crit,
                "v6_best_verdict": str(a.get("v6_best_verdict") or existing.get("v6_best_verdict") or ""),
                "v6_verdict_label": str(a.get("v6_verdict_label") or existing.get("v6_verdict_label") or ""),
                "v6_physical_proof": bool(a.get("v6_physical_proof")) if a.get("v6_audited") else existing.get("v6_physical_proof"),
                "v6_one_line_verdict_zh": str(a.get("v6_one_line_verdict_zh") or existing.get("v6_one_line_verdict_zh") or ""),
                "pre_ship_video_gmv_vnd": _to_int(a.get("video_gmv_vnd"), _to_int(existing.get("pre_ship_video_gmv_vnd"), 0)),
                "pre_ship_total_gmv_vnd": _to_int(a.get("total_gmv_vnd"), _to_int(existing.get("pre_ship_total_gmv_vnd"), 0)),
                "pre_ship_units_sold": _to_int(a.get("units_sold"), _to_int(existing.get("pre_ship_units_sold"), 0)),
                "pre_ship_fulfillment_pct": a.get("fulfillment_rate_pct") if a.get("fulfillment_rate_pct") is not None else existing.get("pre_ship_fulfillment_pct"),
            })
            # Initialize post-ship outcome fields if new
            base.setdefault("sample_status", "APPROVED_LOCAL")
            base.setdefault("fulfillment_status", "")
            base.setdefault("order_id", "")
            base.setdefault("posted_videos_count", 0)
            base.setdefault("posted_video_ids", [])
            base.setdefault("video_views", 0)
            base.setdefault("organic_video_orders", 0)
            base.setdefault("organic_video_gmv_vnd", 0)
            base.setdefault("affiliate_orders", 0)
            base.setdefault("affiliate_gmv_vnd", 0)
            base.setdefault("gmv_max_active", False)
            base.setdefault("gmv_max_video_count", 0)
            base.setdefault("ad_cost_vnd", 0)
            base.setdefault("ad_orders", 0)
            base.setdefault("ad_gmv_vnd", 0)
            base.setdefault("ad_roi", 0.0)
            base.setdefault("ad_ctr_pct", 0.0)
            base.setdefault("ad_cvr_pct", 0.0)
            base.setdefault("ad_2s_rate_pct", 0.0)
            base.setdefault("ad_6s_rate_pct", 0.0)
            base.setdefault("total_orders", 0)
            base.setdefault("total_gmv_vnd", 0)
            base.setdefault("sample_payback_x", 0.0)
            base.setdefault("outcome_verdict", "📦 待发货/待交片")
            base.setdefault("outcome_code", "PENDING_SHIP_OR_POST")
            recs[key] = base
            enrolled += 1
        save_ledger(ledger)
    return enrolled


def _load_sheet6_baseline_map() -> dict[tuple[str, str], dict[str, Any]]:
    """Read Sheet 6 (`06_BC店待审达人V5复审清单`) from the Master V5 Excel to recover exact pre-ship scores."""
    out: dict[tuple[str, str], dict[str, Any]] = {}
    if not ACADEMY_XLSX.exists():
        return out
    try:
        import openpyxl  # type: ignore

        wb = openpyxl.load_workbook(ACADEMY_XLSX, read_only=True, data_only=True)
        target_sheet = next((s for s in wb.sheetnames if "06_" in s or "复审" in s), None)
        if not target_sheet:
            return out
        ws = wb[target_sheet]
        rows = list(ws.iter_rows(values_only=True))
        for r in rows[1:]:
            if not r or len(r) < 12:
                continue
            shop_cn = str(r[0] or "")
            sk = "c_shop" if "C店" in shop_cn else "b_shop"
            hk = str(r[1] or "").strip().lstrip("@").lower()
            if not hk:
                continue
            lvl_s = str(r[2] or "").replace("Lv.", "").strip()
            tier_lbl = str(r[10] or "")
            tier = "GREEN_PASS" if "绿灯" in tier_lbl else ("RED_BLOCK" if "红灯" in tier_lbl else "YELLOW_REVIEW")
            out[(sk, hk)] = {
                "handle": str(r[1] or "").strip().lstrip("@"),
                "level": _to_int(lvl_s, 0),
                "requested_product_title": str(r[3] or ""),
                "v5_category_slug": str(r[4] or ""),
                "total_score": _to_int(r[5], 0),
                "breakdown": {
                    "d1_video_quality": _to_int(r[6], 0),
                    "d2_video_sales": _to_int(r[7], 0),
                    "d3_fulfillment": _to_int(r[8], 0),
                    "d4_fit_traffic": _to_int(r[9], 0),
                },
                "tier": tier,
                "tier_label": tier_lbl,
                "v5_visual_critique": str(r[11] or ""),
            }
    except Exception:
        pass
    return out


def backfill_from_decisions_and_excel() -> dict[str, Any]:
    """Backfill ALL creators approved in `sample_audit_v4_decisions_log.json` with exact pre-ship V5 baselines."""
    import sample_audit_v4 as sa

    dlog = _load_json(sa.DECISIONS_LOG_PATH, []) or []
    vr_map = sa._load_vision_reviews()
    sc_cache = sa._load_shared_video_cache()
    s6_map = _load_sheet6_baseline_map()

    snap = _load_json(sa.SNAPSHOT_PATH, {"shops": {}}) or {"shops": {}}
    snap_by_sh: dict[tuple[str, str], dict[str, Any]] = {}
    for sk, sv in (snap.get("shops") or {}).items():
        for a in (sv.get("applicants") or []):
            hk = str(a.get("handle") or "").strip().lstrip("@").lower()
            if hk:
                snap_by_sh[(sk, hk)] = a

    total_enrolled = 0
    for e in dlog:
        if not isinstance(e, dict):
            continue
        sk = str(e.get("shop") or "b_shop")
        ts = str(e.get("ts_vn") or _now_vn())
        approved = [str(h).strip().lstrip("@") for h in (e.get("approved_handles") or []) if str(h).strip()]
        if not approved:
            continue
        batch_recs: list[dict[str, Any]] = []
        for h in approved:
            hk = h.lower()
            rec: dict[str, Any] = {"handle": h}
            # Merge lowest-priority -> highest-priority baseline info
            if hk in sc_cache:
                rec["mcn_name"] = sc_cache[hk].get("mcn_name", "")
            if (sk, hk) in snap_by_sh:
                rec.update(snap_by_sh[(sk, hk)])
            if (sk, hk) in s6_map:
                rec.update(s6_map[(sk, hk)])
            vr = vr_map.get(f"{sk}:{hk}") or vr_map.get(hk)
            if isinstance(vr, dict) and vr.get("verdict"):
                rec["v5_vision_agent_verdict"] = str(vr.get("verdict") or "")
                if vr.get("critique_zh"):
                    rec["v5_visual_critique"] = str(vr["critique_zh"])
            batch_recs.append(rec)
        total_enrolled += enroll_approved_creators(
            sk,
            batch_recs,
            unit_sample_cost_rmb=7.5,
            approved_at_vn=ts,
            source_tag="V5_AUDIT_BATCH" if ts >= "2026-12-30" else "V4_AUDIT_EARLY",
        )
    return {"ok": True, "backfilled_count": total_enrolled}


def _fetch_all_shop_samples_by_statuses(shop_key: str, statuses: list[str], max_pages_each: int = 3) -> list[dict[str, Any]]:
    """Fetch sample applications across target statuses via Official P0 API (ZERO CAPTCHA, ZERO C-shop Ads!)."""
    out: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    if shop_key == "c_shop":
        import c_shop_official_api as capi
        call_fn = lambda q, b: capi.call_p0_api("console_samples", "/affiliate_seller/202508/sample_applications/search", method="POST", query_params=q, json_body=b)
    else:
        import b_shop_p0_official_api as bapi
        call_fn = lambda q, b: bapi.call_b_p0_api("/affiliate_seller/202508/sample_applications/search", method="POST", query_params=q, json_body=b)

    for st in statuses:
        page_token = ""
        for _ in range(max_pages_each):
            q: dict[str, Any] = {"page_size": "50"}
            if page_token:
                q["page_token"] = page_token
            r = call_fn(q, {"status": st})
            if not r.get("ok"):
                break
            d = r.get("data") or {}
            apps = d.get("sample_applications") or []
            for a in apps:
                aid = str(a.get("id") or "")
                if aid and aid not in seen_ids:
                    seen_ids.add(aid)
                    out.append(a)
            page_token = str(d.get("next_page_token") or "")
            if not page_token or not apps:
                break
    return out


def _fetch_shop_videos_perf(shop_key: str, days: int = 30) -> list[dict[str, Any]]:
    """Fetch ALL shop videos performance via Official P0 `/analytics/202605/shop_videos/performance`."""
    today = datetime.now(VN_TZ).date()
    start_s = (today - timedelta(days=max(1, int(days)))).isoformat()
    end_s = (today + timedelta(days=1)).isoformat()
    if shop_key == "c_shop":
        import c_shop_official_api as capi
        call_fn = lambda q: capi.call_p0_api("console_samples", "/analytics/202605/shop_videos/performance", method="GET", query_params=q)
    else:
        import b_shop_p0_official_api as bapi
        call_fn = lambda q: bapi.call_b_p0_api("/analytics/202605/shop_videos/performance", method="GET", query_params=q)

    vids: list[dict[str, Any]] = []
    page_token = ""
    for _ in range(8):
        q: dict[str, Any] = {"start_date_ge": start_s, "end_date_lt": end_s, "page_size": "50", "currency": "LOCAL"}
        if page_token:
            q["page_token"] = page_token
        r = call_fn(q)
        if not r.get("ok"):
            break
        d = r.get("data") or {}
        batch = d.get("videos") or []
        vids.extend(batch)
        page_token = str(d.get("next_page_token") or "")
        if not page_token or not batch:
            break
    return vids


def _fetch_affiliate_orders_by_creator(shop_key: str, days: int = 30) -> dict[str, dict[str, int]]:
    """Aggregate recent affiliate orders (count & GMV VND) by creator username via Official P0 `202410/orders/search`."""
    now_ts = int(datetime.now(VN_TZ).timestamp())
    start_ts = now_ts - max(1, int(days)) * 86400
    if shop_key == "c_shop":
        import c_shop_official_api as capi
        call_fn = lambda q, b: capi.call_p0_api("console_samples", "/affiliate_seller/202410/orders/search", method="POST", query_params=q, json_body=b)
    else:
        import b_shop_p0_official_api as bapi
        call_fn = lambda q, b: bapi.call_b_p0_api("/affiliate_seller/202410/orders/search", method="POST", query_params=q, json_body=b)

    agg: dict[str, dict[str, int]] = {}
    page_token = ""
    for _ in range(6):
        q: dict[str, Any] = {"page_size": "50"}
        if page_token:
            q["page_token"] = page_token
        r = call_fn(q, {"create_time_ge": start_ts, "create_time_lt": now_ts + 60})
        if not r.get("ok"):
            break
        d = r.get("data") or {}
        orders = d.get("orders") or []
        for o in orders:
            for li in (o.get("skus") or [o]):
                uname = str((li.get("creator_username") or o.get("creator_username") or "")).strip().lstrip("@").lower()
                if not uname:
                    continue
                gmv = _to_int(((li.get("price") or {}).get("amount")) or ((o.get("payment") or {}).get("total_amount")) or 0)
                qty = max(1, _to_int(li.get("quantity"), 1))
                rec = agg.setdefault(uname, {"orders": 0, "gmv_vnd": 0})
                rec["orders"] += qty
                rec["gmv_vnd"] += gmv
        page_token = str(d.get("next_page_token") or "")
        if not page_token or not orders:
            break
    return agg


def _fetch_b_shop_gmv_max_item_perf(days: int = 30) -> dict[str, dict[str, Any]]:
    """STRICTLY B-SHOP ONLY (NEVER touches C-shop!): Pull ALL creative item_id GMV Max ad performance
    across active B-shop campaigns via Official P1 Marketing API v1.3."""
    import tiktok_marketing_api_client as p1

    snap = p1.load_cached_b_shop_snapshot() or {}
    camps = snap.get("campaigns") or []
    if not camps:
        try:
            snap = p1.get_b_shop_live_snapshot()
            camps = snap.get("campaigns") or []
        except Exception:
            camps = []

    pairs: list[tuple[str, str]] = []
    for c in camps:
        cid = str(c.get("campaign_id") or "")
        igids = c.get("item_group_ids") or []
        if cid and igids:
            pairs.append((cid, str(igids[0])))

    item_perf: dict[str, dict[str, Any]] = {}

    def _pull_one(pair: tuple[str, str]) -> list[dict[str, Any]]:
        cid, igid = pair
        try:
            rows, _ = p1.get_creative_video_report(cid, igid, days=days, max_pages=3)
            return rows or []
        except Exception:
            return []

    if pairs:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(5, len(pairs))) as pool:
            for rows in pool.map(_pull_one, pairs):
                for row in rows:
                    dims = row.get("dimensions") or {}
                    m = row.get("metrics") or {}
                    iid = str(dims.get("item_id") or "").strip()
                    if not iid:
                        continue
                    cur = item_perf.setdefault(iid, {
                        "item_id": iid,
                        "cost_vnd": 0.0,
                        "orders": 0,
                        "gmv_vnd": 0.0,
                        "impressions": 0,
                        "clicks": 0,
                        "ctr_pct": 0.0,
                        "cvr_pct": 0.0,
                        "rate_2s_pct": 0.0,
                        "rate_6s_pct": 0.0,
                        "status": str(m.get("creative_delivery_status") or ""),
                    })
                    cur["cost_vnd"] += _to_float(m.get("cost"))
                    cur["orders"] += _to_int(m.get("orders"))
                    cur["gmv_vnd"] += _to_float(m.get("gross_revenue"))
                    cur["impressions"] += _to_int(m.get("product_impressions"))
                    cur["clicks"] += _to_int(m.get("product_clicks"))
                    cur["ctr_pct"] = max(cur["ctr_pct"], round(_to_float(m.get("product_click_rate")) * 100.0, 2))
                    cur["cvr_pct"] = max(cur["cvr_pct"], round(_to_float(m.get("ad_conversion_rate")) * 100.0, 2))
                    cur["rate_2s_pct"] = max(cur["rate_2s_pct"], round(_to_float(m.get("ad_video_view_rate_2s")) * 100.0, 2))
                    cur["rate_6s_pct"] = max(cur["rate_6s_pct"], round(_to_float(m.get("ad_video_view_rate_6s")) * 100.0, 2))
    return item_perf


def _classify_outcome(rec: dict[str, Any]) -> tuple[str, str]:
    st = str(rec.get("sample_status") or "").upper()
    days = _days_since(str(rec.get("approved_at_vn") or ""))
    posted = _to_int(rec.get("posted_videos_count"), 0)
    ad_cost = _to_float(rec.get("ad_cost_vnd"), 0.0)
    ad_ord = _to_int(rec.get("ad_orders"), 0)
    ad_roi = _to_float(rec.get("ad_roi"), 0.0)
    tot_ord = _to_int(rec.get("total_orders"), 0)
    tot_gmv = _to_float(rec.get("total_gmv_vnd"), 0.0)

    if st in ("WITHDRAW_CANCELLED", "REJECT_CANCELLED", "EXPIRED"):
        return "CANCELLED", "❌ 取消/过期"
    if (ad_roi >= 3.0 and ad_ord >= 3) or (tot_ord >= 5 and (ad_cost == 0 or ad_roi >= 2.5)) or (tot_gmv >= 500_000 and (ad_cost == 0 or ad_roi >= 2.5)):
        return "WINNER_VERIFIED", "🏆 爆单印钞机"
    if tot_ord >= 1 or (ad_cost > 0 and ad_roi >= 2.0):
        return "POSITIVE_CONVERTING", "✅ 正向出单"
    if ad_cost >= 30_000 and (ad_ord == 0 or ad_roi < 1.8):
        return "AD_BLEEDER_FALSE_POSITIVE", "⚠️ 投流起量偏弱(假阳性)"
    if posted >= 1 or st == "COMPLETED":
        return "POSTED_OBSERVING", "🎬 已交片待起量"
    if days >= 14 and st in ("SHIPPED", "CONTENT_PENDING", "AWAITING_SHIPMENT", "APPROVED_LOCAL"):
        return "GHOSTED_OVERDUE", "👻 超期未交片(白嫖预警)"
    if st == "CONTENT_PENDING":
        return "DELIVERED_WAIT_POST", "📬 已签收待拍片"
    if st == "SHIPPED":
        return "SHIPPED_IN_TRANSIT", "🚚 已发货在途"
    return "AWAITING_SHIPMENT", "📦 待打单发货"


def _compute_summaries_and_calibration(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    def _agg_groups(key_fn) -> list[dict[str, Any]]:
        buckets: dict[str, list[dict[str, Any]]] = {}
        for r in records:
            if r.get("outcome_code") == "CANCELLED":
                continue
            k = key_fn(r)
            buckets.setdefault(k, []).append(r)
        rows = []
        for k in sorted(buckets.keys()):
            arr = buckets[k]
            n = len(arr)
            sample_rmb = round(sum(_to_float(x.get("sample_cost_rmb"), 7.5) for x in arr), 1)
            posted_n = sum(1 for x in arr if _to_int(x.get("posted_videos_count")) > 0 or x.get("sample_status") == "COMPLETED")
            ad_active_n = sum(1 for x in arr if _to_float(x.get("ad_cost_vnd")) > 0)
            winner_n = sum(1 for x in arr if x.get("outcome_code") in ("WINNER_VERIFIED", "POSITIVE_CONVERTING"))
            bleeder_n = sum(1 for x in arr if x.get("outcome_code") == "AD_BLEEDER_FALSE_POSITIVE")
            ghost_n = sum(1 for x in arr if x.get("outcome_code") == "GHOSTED_OVERDUE")
            ad_cost = sum(_to_float(x.get("ad_cost_vnd")) for x in arr)
            ad_gmv = sum(_to_float(x.get("ad_gmv_vnd")) for x in arr)
            tot_gmv = sum(_to_float(x.get("total_gmv_vnd")) for x in arr)
            tot_ord = sum(_to_int(x.get("total_orders")) for x in arr)
            ad_roi = round(ad_gmv / ad_cost, 2) if ad_cost > 0 else 0.0
            payback_x = round((tot_gmv / FX_VND_PER_RMB) / sample_rmb, 2) if sample_rmb > 0 else 0.0
            rows.append({
                "group": k,
                "shipped_count": n,
                "sample_cost_rmb": sample_rmb,
                "posted_count": posted_n,
                "post_rate_pct": round(posted_n * 100.0 / n, 1) if n else 0.0,
                "ad_active_count": ad_active_n,
                "converting_count": winner_n,
                "convert_rate_pct": round(winner_n * 100.0 / n, 1) if n else 0.0,
                "bleeder_count": bleeder_n,
                "ghosted_count": ghost_n,
                "ad_cost_vnd": int(round(ad_cost)),
                "ad_gmv_vnd": int(round(ad_gmv)),
                "ad_roi": ad_roi,
                "total_orders": tot_ord,
                "total_gmv_vnd": int(round(tot_gmv)),
                "sample_payback_x": payback_x,
            })
        return rows

    bucket_rows = _agg_groups(lambda r: str(r.get("v5_bucket") or "00_历史未录基线"))
    vision_rows = _agg_groups(
        lambda r: (
            f"V6全片:{r.get('v6_verdict_label') or r.get('v6_best_verdict')}"
            if r.get("v6_best_verdict")
            else f"视觉:{r.get('v5_vision_agent_verdict') or 'GPU自动评分'}"
        )
    )

    notes: list[str] = []
    tot_n = sum(r["shipped_count"] for r in bucket_rows)
    tot_posted = sum(r["posted_count"] for r in bucket_rows)
    tot_ad_cost = sum(r["ad_cost_vnd"] for r in bucket_rows)
    tot_ad_gmv = sum(r["ad_gmv_vnd"] for r in bucket_rows)
    if tot_posted == 0:
        notes.append(f"⏳ 当前已建档跟踪 {tot_n} 位寄样达人（多为今日/昨日新批样，正在打包/在途），预计 4–7 天内陆续签收交片，届时点击「刷新投流效果」即可自动对比各分数段真实投流 ROI！")
    else:
        overall_roi = round(tot_ad_gmv / tot_ad_cost, 2) if tot_ad_cost > 0 else 0.0
        notes.append(f"📊 实盘闭环已回收 {tot_posted}/{tot_n} 位交片（交片率 {tot_posted*100/max(1,tot_n):.1f}%），B店 GMV Max 累计消耗 {tot_ad_cost:,}₫ → 产出 {tot_ad_gmv:,}₫（综合 ROI {overall_roi:.2f}）。")
    for br in bucket_rows:
        if br["shipped_count"] >= 5 and br["ad_cost_vnd"] >= 100_000:
            if br["ad_roi"] >= 3.0:
                notes.append(f"✅ 【{br['group']}】实盘验证过硬：投流 ROI {br['ad_roi']:.2f}（样本 {br['shipped_count']} 人），建议保持或放宽该档日预算！")
            elif br["ad_roi"] < 1.8:
                notes.append(f"🚨 【{br['group']}】实盘假阳性预警：投流 ROI 仅 {br['ad_roi']:.2f}（消耗 {br['ad_cost_vnd']:,}₫），建议收紧该档准入门槛并抽查对应达人拍法！")
    return bucket_rows, vision_rows, notes


def export_excel_and_md(ledger: dict[str, Any]) -> None:
    """Export 3-sheet Excel Post-Mortem Workbook + clean Markdown report."""
    import openpyxl  # type: ignore
    from openpyxl.styles import Alignment, Font, PatternFill  # type: ignore

    SHARED_DIR.mkdir(parents=True, exist_ok=True)
    recs = sorted(
        (ledger.get("records") or {}).values(),
        key=lambda x: (
            -_to_float(x.get("ad_gmv_vnd"), 0),
            -_to_float(x.get("total_gmv_vnd"), 0),
            -_to_int(x.get("v5_total_score"), 0),
            str(x.get("approved_at_vn") or ""),
        ),
    )
    b_rows = ledger.get("bucket_summary") or []
    v_rows = ledger.get("vision_summary") or []
    notes = ledger.get("calibration_notes") or []

    wb = openpyxl.Workbook()
    hdr_fill = PatternFill("solid", fgColor="1E3A5F")
    hdr_font = Font(bold=True, color="FFFFFF", size=11)

    # Sheet 1: 分档复盘汇总 (以结果论)
    ws1 = wb.active
    ws1.title = "1_分档复盘汇总_以结果论"
    h1 = ["评分档位 / 视觉结论", "寄样人数", "样品成本(¥)", "已交片数", "交片率%", "GMV Max起量人数", "出单达人数", "出单率%", "投流假阳性", "超期未交片", "B店广告花费(₫)", "B店广告GMV(₫)", "综合投流ROI", "总成交单", "总GMV(₫)", "样品费回报倍数"]
    ws1.append(h1)
    for c in range(1, len(h1) + 1):
        cell = ws1.cell(1, c)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center")
    for r in b_rows + [{"group": "--- 按视觉Agent结论复盘 ---", "shipped_count": "", "sample_cost_rmb": "", "posted_count": "", "post_rate_pct": "", "ad_active_count": "", "converting_count": "", "convert_rate_pct": "", "bleeder_count": "", "ghosted_count": "", "ad_cost_vnd": "", "ad_gmv_vnd": "", "ad_roi": "", "total_orders": "", "total_gmv_vnd": "", "sample_payback_x": ""}] + v_rows:
        ws1.append([
            r["group"], r["shipped_count"], r["sample_cost_rmb"], r["posted_count"], r["post_rate_pct"],
            r["ad_active_count"], r["converting_count"], r["convert_rate_pct"], r["bleeder_count"],
            r["ghosted_count"], r["ad_cost_vnd"], r["ad_gmv_vnd"], r["ad_roi"], r["total_orders"],
            r["total_gmv_vnd"], r["sample_payback_x"],
        ])

    # Sheet 2: 已寄样达人明细与投流ROI
    ws2 = wb.create_sheet("2_已寄样达人明细与投流ROI")
    h2 = [
        "店铺", "达人@Handle", "等级", "批样时间", "批样天数", "寄样商品", "V5总分", "分档",
        "拍摄DNA(50)", "带货(25)", "履约(15)", "类目(10)", "视觉Agent结论", "批样前评语",
        "样品状态", "已交片数", "视频播放", "B店广告花费(₫)", "B店广告单", "B店广告GMV(₫)",
        "B店投流ROI", "CTR%", "CVR%", "2s停留%", "总成交单", "总GMV(₫)", "样费回报倍数", "结果定级(以结果论)",
    ]
    ws2.append(h2)
    for c in range(1, len(h2) + 1):
        cell = ws2.cell(1, c)
        cell.fill = hdr_fill
        cell.font = hdr_font
    for r in recs:
        ws2.append([
            r.get("shop_name"), f"@{r.get('handle')}", f"Lv.{r.get('level', 0)}", r.get("approved_at_vn"),
            _days_since(str(r.get("approved_at_vn") or "")), r.get("product_title"), r.get("v5_total_score"),
            r.get("v5_bucket"), r.get("d1_video_quality_50"), r.get("d2_video_sales_25"), r.get("d3_fulfillment_15"),
            r.get("d4_fit_traffic_10"), r.get("v5_vision_agent_verdict") or "GPU自动评分",
            str(r.get("v5_visual_critique") or "")[:90], r.get("sample_status"), r.get("posted_videos_count"),
            r.get("video_views"), r.get("ad_cost_vnd"), r.get("ad_orders"), r.get("ad_gmv_vnd"),
            r.get("ad_roi"), r.get("ad_ctr_pct"), r.get("ad_cvr_pct"), r.get("ad_2s_rate_pct"),
            r.get("total_orders"), r.get("total_gmv_vnd"), r.get("sample_payback_x"), r.get("outcome_verdict"),
        ])

    # Sheet 3: V5评分校准反哺建议
    ws3 = wb.create_sheet("3_V5评分校准反哺建议")
    ws3.append(["更新时间", "复盘洞察与打分权重校准建议"])
    ws3.cell(1, 1).fill = hdr_fill
    ws3.cell(1, 1).font = hdr_font
    ws3.cell(1, 2).fill = hdr_fill
    ws3.cell(1, 2).font = hdr_font
    for n in notes:
        ws3.append([ledger.get("last_outcome_refresh_vn") or _now_vn(), n])

    for ws in (ws1, ws2, ws3):
        ws.freeze_panes = "A2"
        for col in ws.columns:
            w = max(len(str(cell.value or "")) for cell in list(col)[:40])
            ws.column_dimensions[col[0].column_letter].width = min(46, max(12, w + 4))

    wb.save(EXCEL_OUT)

    # Markdown report
    lines = [
        f"# 📊 V5 审样寄样 → 交片 & 投流 ROI 闭环复盘台账（以结果论）",
        "",
        f"> **最新刷新**：`{ledger.get('last_outcome_refresh_vn') or _now_vn()}` ｜ **在册跟踪寄样达人**：**`{len(recs)}` 位** ｜ **C 店 L0 零广告触碰 ✅**",
        "",
        "## 一、按 V5 评分分档复盘汇总（以结果论）",
        "| V5 评分档位 | 寄样人数 | 样费(¥) | 交片数 (交片率) | GMV Max起量 | 出单人数 | B店广告花费 | B店广告GMV | **综合投流ROI** | 样费回报倍数 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in b_rows:
        lines.append(
            f"| **{r['group']}** | {r['shipped_count']} | ¥{r['sample_cost_rmb']} | {r['posted_count']} ({r['post_rate_pct']}%) | "
            f"{r['ad_active_count']} | {r['converting_count']} | {r['ad_cost_vnd']:,}₫ | {r['ad_gmv_vnd']:,}₫ | **{r['ad_roi']:.2f}** | {r['sample_payback_x']:.2f}x |"
        )
    lines.extend(["", "## 二、动态校准与复盘结论"])
    for n in notes:
        lines.append(f"- {n}")
    lines.extend([
        "",
        "## 三、已建档寄样达人明细（Top 40）",
        "| 店铺 | 达人 | 批样日期 | 商品 | V5分 | 视觉结论 | 样品状态 | 交片 | B店广告花费 | B店投流ROI | 总单/GMV | 结果定级 |",
        "|---|---|---|---|---:|---|---|---:|---:|---:|---|---|",
    ])
    for r in recs[:40]:
        lines.append(
            f"| {r.get('shop_name')} | `@{r.get('handle')}` | {str(r.get('approved_at_vn') or '')[:10]} | "
            f"{str(r.get('product_title') or '')[:18]} | **{r.get('v5_total_score') or '--'}** | "
            f"{r.get('v5_vision_agent_verdict') or 'GPU自动'} | {r.get('sample_status')} | {r.get('posted_videos_count')} | "
            f"{int(r.get('ad_cost_vnd') or 0):,}₫ | **{float(r.get('ad_roi') or 0):.2f}** | "
            f"{int(r.get('total_orders') or 0)}单 / {int(r.get('total_gmv_vnd') or 0):,}₫ | {r.get('outcome_verdict')} |"
        )
    MD_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def refresh_outcomes(shop_scope: str = "both", days: int = 30, include_backfill: bool = True) -> dict[str, Any]:
    """Pull REAL post-ship fulfillment, organic video performance, affiliate orders, and B-shop GMV Max ROI
    from Official P0 + P1 APIs (L0: C-shop NEVER touches Ads API!), update cohort ledger & export Excel/MD."""
    if include_backfill:
        backfill_from_decisions_and_excel()

    shops = ["b_shop", "c_shop"] if shop_scope in ("both", "all") else [shop_scope]

    # Parallel fetch per shop
    samples_by_shop: dict[str, list[dict[str, Any]]] = {}
    vids_by_shop: dict[str, list[dict[str, Any]]] = {}
    aff_ord_by_shop: dict[str, dict[str, dict[str, int]]] = {}
    b_item_ad_perf: dict[str, dict[str, Any]] = {}

    for sk in shops:
        samples_by_shop[sk] = _fetch_all_shop_samples_by_statuses(
            sk, ["AWAITING_SHIPMENT", "SHIPPED", "CONTENT_PENDING", "COMPLETED", "WITHDRAW_CANCELLED"], max_pages_each=3
        )
        vids_by_shop[sk] = _fetch_shop_videos_perf(sk, days=days)
        aff_ord_by_shop[sk] = _fetch_affiliate_orders_by_creator(sk, days=days)

    # STRICT L0: ONLY B-shop queries P1 Marketing API! C-shop NEVER touches Ads API!
    if "b_shop" in shops:
        b_item_ad_perf = _fetch_b_shop_gmv_max_item_perf(days=days)

    import sample_audit_v4 as sa
    vr_map = sa._load_vision_reviews()

    with _LOCK:
        ledger = load_ledger()
        recs = ledger.setdefault("records", {})

        # Auto-enroll C-shop's real SHIPPED samples too if not yet in ledger so Boss has full visibility
        for sk in shops:
            # Index sample applications by creator handle
            smp_by_hk: dict[str, list[dict[str, Any]]] = {}
            for s in samples_by_shop.get(sk, []):
                cr = s.get("creator") or {}
                hk = str(cr.get("username") or "").strip().lstrip("@").lower()
                if hk:
                    smp_by_hk.setdefault(hk, []).append(s)

            # Enroll C-shop already-shipped creators (historical pre-V5 or C-shop batch) if missing
            if sk == "c_shop":
                for hk, slist in smp_by_hk.items():
                    has_shipped = any(str(x.get("status") or "") in ("AWAITING_SHIPMENT", "SHIPPED", "CONTENT_PENDING", "COMPLETED") for x in slist)
                    already = any(r.get("shop_key") == "c_shop" and r.get("handle_lower") == hk for r in recs.values())
                    if has_shipped and not already:
                        s0 = slist[0]
                        pr = s0.get("product") or {}
                        cr = s0.get("creator") or {}
                        pid = str(pr.get("id") or "")
                        key = f"c_shop:{hk}:{pid or 'any'}"
                        ct = _to_int(s0.get("create_time"), 0)
                        c_dt = datetime.fromtimestamp(ct, VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7") if ct > 0 else _now_vn()
                        lvl_s = str(cr.get("creator_level") or "").replace("L", "")
                        recs[key] = {
                            "cohort_key": key,
                            "shop_key": "c_shop",
                            "shop_name": "C店(Góc Nhà·0广告)",
                            "handle": str(cr.get("username") or hk).lstrip("@"),
                            "handle_lower": hk,
                            "creator_open_id": str(cr.get("creator_open_id") or ""),
                            "level": _to_int(lvl_s, 0),
                            "mcn_name": "",
                            "approved_at_vn": c_dt,
                            "source_tag": "C_SHOP_SHIPPED_SYNC",
                            "application_ids": [str(x.get("id") or "") for x in slist if x.get("id")],
                            "product_id": pid,
                            "product_title": sa._guess_sku_name_from_pid(pid) if pid else str(pr.get("title") or ""),
                            "sample_cost_rmb": 7.5,
                            "v5_total_score": 0,
                            "v5_bucket": "00_历史未录基线",
                            "v5_tier": "",
                            "v5_tier_label": "历史已寄样",
                            "v5_category_slug": "",
                            "d1_video_quality_50": 0,
                            "d2_video_sales_25": 0,
                            "d3_fulfillment_15": 0,
                            "d4_fit_traffic_10": 0,
                            "v5_vision_agent_verdict": "",
                            "v5_visual_critique": "C店历史已寄样达人（自动纳管跟踪交片与自然出单，0广告触碰）",
                        }

            # Index shop_videos/performance by creator handle
            vids_by_hk: dict[str, list[dict[str, Any]]] = {}
            for v in vids_by_shop.get(sk, []):
                cr = v.get("creator") or {}
                hk = str(cr.get("user_name") or "").strip().lstrip("@").lower()
                if hk:
                    vids_by_hk.setdefault(hk, []).append(v)

            aff_map = aff_ord_by_shop.get(sk, {})

            # Update every cohort record belonging to `sk`
            status_rank = {"COMPLETED": 5, "CONTENT_PENDING": 4, "SHIPPED": 3, "AWAITING_SHIPMENT": 2, "APPROVED_LOCAL": 1, "WITHDRAW_CANCELLED": 0}
            for key, rec in recs.items():
                if rec.get("shop_key") != sk:
                    continue
                hk = str(rec.get("handle_lower") or rec.get("handle") or "").lower()

                # Re-attach durable Vision review if missing
                if not rec.get("v5_vision_agent_verdict"):
                    vr = vr_map.get(f"{sk}:{hk}") or vr_map.get(hk)
                    if isinstance(vr, dict) and vr.get("verdict"):
                        rec["v5_vision_agent_verdict"] = str(vr["verdict"])
                        if vr.get("critique_zh") and not rec.get("v5_visual_critique"):
                            rec["v5_visual_critique"] = str(vr["critique_zh"])

                # 1) Sample fulfillment status from P0 202508
                matched_smps = smp_by_hk.get(hk, [])
                if rec.get("product_id"):
                    exact = [s for s in matched_smps if str((s.get("product") or {}).get("id") or "") == str(rec["product_id"])]
                    if exact:
                        matched_smps = exact
                if matched_smps:
                    best_s = max(matched_smps, key=lambda x: status_rank.get(str(x.get("status") or ""), 0))
                    rec["sample_status"] = str(best_s.get("status") or rec.get("sample_status") or "APPROVED_LOCAL")
                    rec["fulfillment_status"] = str(best_s.get("fulfillment_status") or "")
                    if best_s.get("order_id"):
                        rec["order_id"] = str(best_s["order_id"])
                    if not rec.get("creator_open_id"):
                        _oid = str(((best_s.get("creator") or {}).get("creator_open_id")) or ((best_s.get("creator") or {}).get("open_id")) or "")
                        if _oid:
                            rec["creator_open_id"] = _oid
                    if not rec.get("product_id"):
                        pid_found = str((best_s.get("product") or {}).get("id") or "")
                        if pid_found:
                            rec["product_id"] = pid_found
                            if not rec.get("product_title"):
                                rec["product_title"] = sa._guess_sku_name_from_pid(pid_found)

                # 2) Posted Videos & Organic Performance from P0 202605
                c_vids = vids_by_hk.get(hk, [])
                v_ids = [str(v.get("id") or "") for v in c_vids if v.get("id")]
                v_views = sum(_to_int(v.get("views")) for v in c_vids)
                v_orders = sum(_to_int(v.get("sku_orders") or v.get("orders")) for v in c_vids)
                v_gmv = sum(_to_int((v.get("attributed_gmv") or {}).get("amount")) for v in c_vids)
                rec["posted_videos_count"] = len(v_ids)
                rec["posted_video_ids"] = v_ids
                rec["video_views"] = v_views
                rec["organic_video_orders"] = v_orders
                rec["organic_video_gmv_vnd"] = v_gmv

                # 3) Affiliate orders from P0 202410
                af = aff_map.get(hk) or {}
                rec["affiliate_orders"] = _to_int(af.get("orders"))
                rec["affiliate_gmv_vnd"] = _to_int(af.get("gmv_vnd"))

                # 4) GMV Max Ad Performance (STRICTLY B-SHOP ONLY!)
                if sk == "b_shop":
                    ad_cost = ad_gmv = 0.0
                    ad_ord = ad_v_cnt = 0
                    ctr_max = cvr_max = r2s_max = r6s_max = 0.0
                    for vid in v_ids:
                        ap = b_item_ad_perf.get(vid)
                        if ap:
                            ad_v_cnt += 1
                            ad_cost += _to_float(ap.get("cost_vnd"))
                            ad_ord += _to_int(ap.get("orders"))
                            ad_gmv += _to_float(ap.get("gmv_vnd"))
                            ctr_max = max(ctr_max, _to_float(ap.get("ctr_pct")))
                            cvr_max = max(cvr_max, _to_float(ap.get("cvr_pct")))
                            r2s_max = max(r2s_max, _to_float(ap.get("rate_2s_pct")))
                            r6s_max = max(r6s_max, _to_float(ap.get("rate_6s_pct")))
                    rec["gmv_max_active"] = bool(ad_v_cnt > 0 or ad_cost > 0)
                    rec["gmv_max_video_count"] = ad_v_cnt
                    rec["ad_cost_vnd"] = int(round(ad_cost))
                    rec["ad_orders"] = ad_ord
                    rec["ad_gmv_vnd"] = int(round(ad_gmv))
                    rec["ad_roi"] = round(ad_gmv / ad_cost, 2) if ad_cost > 0 else 0.0
                    rec["ad_ctr_pct"] = round(ctr_max, 2)
                    rec["ad_cvr_pct"] = round(cvr_max, 2)
                    rec["ad_2s_rate_pct"] = round(r2s_max, 2)
                    rec["ad_6s_rate_pct"] = round(r6s_max, 2)
                else:
                    # C-shop L0 strict zero ads
                    rec["gmv_max_active"] = False
                    rec["gmv_max_video_count"] = 0
                    rec["ad_cost_vnd"] = 0
                    rec["ad_orders"] = 0
                    rec["ad_gmv_vnd"] = 0
                    rec["ad_roi"] = 0.0

                rec["total_orders"] = max(v_orders, rec["affiliate_orders"], _to_int(rec.get("ad_orders")))
                rec["total_gmv_vnd"] = max(v_gmv, rec["affiliate_gmv_vnd"], _to_int(rec.get("ad_gmv_vnd")))
                cost_rmb = max(0.1, _to_float(rec.get("sample_cost_rmb"), 7.5))
                rec["sample_payback_x"] = round((rec["total_gmv_vnd"] / FX_VND_PER_RMB) / cost_rmb, 2)
                code_o, lbl_o = _classify_outcome(rec)
                rec["outcome_code"] = code_o
                rec["outcome_verdict"] = lbl_o

        all_recs = list(recs.values())
        b_sum, v_sum, notes = _compute_summaries_and_calibration(all_recs)
        ledger["bucket_summary"] = b_sum
        ledger["vision_summary"] = v_sum
        ledger["calibration_notes"] = notes
        ledger["last_outcome_refresh_vn"] = _now_vn()
        save_ledger(ledger)
        export_excel_and_md(ledger)

    return get_outcome_report(shop_scope)


def get_outcome_report(shop_scope: str = "all") -> dict[str, Any]:
    ledger = load_ledger()
    all_recs = list((ledger.get("records") or {}).values())
    if shop_scope in ("b_shop", "c_shop"):
        filtered = [r for r in all_recs if r.get("shop_key") == shop_scope]
    else:
        filtered = all_recs

    filtered.sort(
        key=lambda x: (
            -_to_float(x.get("ad_gmv_vnd"), 0),
            -_to_float(x.get("total_gmv_vnd"), 0),
            -_to_int(x.get("v5_total_score"), 0),
            str(x.get("approved_at_vn") or ""),
        )
    )
    b_sum, v_sum, notes = _compute_summaries_and_calibration(filtered)
    active_recs = [r for r in filtered if r.get("outcome_code") != "CANCELLED"]
    tot_cost_rmb = round(sum(_to_float(r.get("sample_cost_rmb"), 7.5) for r in active_recs), 1)
    tot_ad_cost = sum(_to_int(r.get("ad_cost_vnd")) for r in active_recs)
    tot_ad_gmv = sum(_to_int(r.get("ad_gmv_vnd")) for r in active_recs)
    tot_gmv = sum(_to_int(r.get("total_gmv_vnd")) for r in active_recs)
    tot_orders = sum(_to_int(r.get("total_orders")) for r in active_recs)
    posted_cnt = sum(1 for r in active_recs if _to_int(r.get("posted_videos_count")) > 0 or r.get("sample_status") == "COMPLETED")

    return {
        "ok": True,
        "shop_scope": shop_scope,
        "ads_touched_c_shop": False,
        "last_refresh_vn": ledger.get("last_outcome_refresh_vn") or "",
        "excel_path": str(EXCEL_OUT),
        "md_path": str(MD_OUT),
        "kpi": {
            "tracked_creators": len(active_recs),
            "sample_cost_rmb": tot_cost_rmb,
            "posted_count": posted_cnt,
            "post_rate_pct": round(posted_cnt * 100.0 / len(active_recs), 1) if active_recs else 0.0,
            "ad_cost_vnd": tot_ad_cost,
            "ad_gmv_vnd": tot_ad_gmv,
            "ad_roi": round(tot_ad_gmv / tot_ad_cost, 2) if tot_ad_cost > 0 else 0.0,
            "total_orders": tot_orders,
            "total_gmv_vnd": tot_gmv,
            "sample_payback_x": round((tot_gmv / FX_VND_PER_RMB) / tot_cost_rmb, 2) if tot_cost_rmb > 0 else 0.0,
        },
        "bucket_summary": b_sum,
        "vision_summary": v_sum,
        "calibration_notes": notes,
        "records": filtered,
    }


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="V5 Sample-to-Ads ROI Outcome Tracker (以结果论复盘)")
    ap.add_argument("--shop", choices=["b_shop", "c_shop", "both"], default="both")
    ap.add_argument("--days", type=int, default=30)
    args = ap.parse_args()
    rep = refresh_outcomes(shop_scope=args.shop, days=args.days, include_backfill=True)
    print(json.dumps({k: rep[k] for k in ("ok", "last_refresh_vn", "kpi", "bucket_summary", "calibration_notes")}, ensure_ascii=False, indent=2), flush=True)
