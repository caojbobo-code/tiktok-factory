#!/usr/bin/env python3
"""
Workflow 14: 6-Stage Affiliate Funnel, Sample Approval Recommender,
Fulfillment & Shop Health Guard, and VN Promo Calendar.

STRICTLY READ-ONLY on CDP 9223 (opens a dedicated new tab and closes it in `finally`,
never clicks any mutating button, never sends any message, timeout-safe with offline fallback).

Outputs:
  - `config/affiliate_funnel_state.json`
  - `config/shop_health_alerts.json`

CLI:
  python workflows/wf14_affiliate_funnel_and_health.py               # --read-live (default)
  python workflows/wf14_affiliate_funnel_and_health.py --read-live
  python workflows/wf14_affiliate_funnel_and_health.py --offline
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
import re
import sys
import time
from typing import Any
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
SHOP_ID = "7494953502464379278"
SHOP_NAME = "Kim Cát Tâm Điện"

SAMPLE_REQUEST_URL = f"https://affiliate.tiktok.com/affiliate/sample/sample-request?shop_region=VN&shop_id={SHOP_ID}"
AFF_HOME_URL = f"https://seller-vn.tiktok.com/affiliate/platform/homepage?shop_region=VN&shop_id={SHOP_ID}"
SELLER_HOME_URL = "https://seller-vn.tiktok.com/homepage?shop_region=VN"
ORDER_URL = "https://seller-vn.tiktok.com/order?shop_region=VN"
EXPERIENCE_SCORE_URL = "https://seller-vn.tiktok.com/health-center/experience-score?shop_region=VN"

OUTREACH_LEDGER_PATH = ROOT / "config/outreach_ledger.json"
WF6_LEDGER_PATH = ROOT / "config/wf6_followup_ledger.json"
WF6_STATE_PATH = ROOT / "config/wf6_inbox_state.json"
VIP_CREATORS_PATH = ROOT / "config/vip_creators.json"

FUNNEL_STATE_OUT = ROOT / "config/affiliate_funnel_state.json"
HEALTH_ALERTS_OUT = ROOT / "config/shop_health_alerts.json"

# Hard Shop Health Alert Thresholds
THRESHOLDS = {
    "unshipped_next_day_or_20h_max": 0,       # > 0 => high
    "seller_fault_cancel_rate_pct_max": 2.0,  # > 2.0% => critical
    "bad_reviews_max": 0,                     # > 0 => high
    "unread_buyer_messages_max": 0,           # > 0 => medium
    "shop_rating_min": 4.3,                   # < 4.3 => high
}

# Sample Approval Auto-Recommendation Thresholds
SAMPLE_APPROVE_SCORE_MIN = 70
SAMPLE_APPROVE_GMV_VND_MIN = 5_000_000
SAMPLE_APPROVE_UNITS_MIN = 50
SAMPLE_LOW_FULFILLMENT_PCT = 50.0
STAR_CREATOR_GMV_VND_MIN = 100_000_000


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save_json_atomic(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def cdp_is_up(port: int, timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{int(port)}/json/version", timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def parse_vnd_amount(raw: Any) -> int | None:
    """Parse VND strings like '31.812.203₫', '2,5Tr ₫', '25,1K ₫', or numeric strings."""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return int(round(raw))
    s = str(raw).strip()
    if not s or s in ("-", "--", "未授权", "N/A", "null", "None"):
        return None
    # Handle K / Tr / M shorthand (e.g. '2,5Tr ₫', '25,1K ₫', '5M₫')
    m_short = re.search(r"([\d]+(?:[.,]\d+)?)\s*(Tr|tr|M|m|K|k|万)", s)
    if m_short:
        num = float(m_short.group(1).replace(",", "."))
        unit = m_short.group(2)
        if unit in ("Tr", "tr", "M", "m"):
            return int(round(num * 1_000_000))
        if unit in ("K", "k"):
            return int(round(num * 1_000))
        if unit == "万":
            return int(round(num * 10_000))
    # Standard VND integer with dot/comma thousand separators ('31.812.203₫' or '2,475,380')
    digits = re.sub(r"[^\d]", "", s)
    if not digits:
        return None
    return int(digits)


def parse_int_metric(raw: Any) -> int | None:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return int(round(raw))
    s = str(raw).strip()
    if not s or s in ("-", "--", "未授权", "N/A"):
        return None
    m_cn = re.search(r"([\d.]+)\s*(万|w|K|k|M|m)", s)
    if m_cn:
        val = float(m_cn.group(1))
        unit = m_cn.group(2)
        mult = {"万": 10_000, "w": 10_000, "K": 1_000, "k": 1_000, "M": 1_000_000, "m": 1_000_000}[unit]
        return int(round(val * mult))
    digits = re.sub(r"[^\d]", "", s)
    return int(digits) if digits else None


def parse_percent(raw: Any) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return round(float(raw), 2)
    s = str(raw).strip()
    if not s or s in ("-", "--", "--%", "N/A"):
        return None
    m = re.search(r"(\d+(?:\.\d+)?)\s*%?", s)
    if not m:
        return None
    return round(float(m.group(1)), 2)


def safe_pct(numerator: int | float | None, denominator: int | float | None) -> float | None:
    if numerator is None or denominator is None or denominator <= 0:
        return None
    return round((float(numerator) / float(denominator)) * 100.0, 2)


def recommend_sample_request(req: dict[str, Any]) -> dict[str, Any]:
    """Auto-recommend `approve` vs `reject` for a pending creator sample request.

    Rules:
      - Reject immediately if explicit fulfillment history is low (< 50%).
      - Approve if sample_score >= 70 OR gmv_vnd >= 5,000,000₫ OR units >= 50.
      - Otherwise reject as unproven.
    """
    score = parse_int_metric(req.get("sample_score"))
    fulfillment = parse_percent(req.get("fulfillment_pct"))
    gmv_vnd = parse_vnd_amount(req.get("gmv_vnd"))
    units = parse_int_metric(req.get("units"))

    out = dict(req)
    out["sample_score"] = score
    out["fulfillment_pct"] = fulfillment
    out["gmv_vnd"] = gmv_vnd
    out["units"] = units

    if fulfillment is not None and fulfillment < SAMPLE_LOW_FULFILLMENT_PCT:
        out["recommendation"] = "reject"
        out["reason"] = f"low_fulfillment ({fulfillment:.2f}% < {SAMPLE_LOW_FULFILLMENT_PCT:.0f}%)"
        out["matched_criteria"] = []
        return out

    criteria: list[str] = []
    if score is not None and score >= SAMPLE_APPROVE_SCORE_MIN:
        criteria.append(f"score>={SAMPLE_APPROVE_SCORE_MIN} ({score})")
    if gmv_vnd is not None and gmv_vnd >= SAMPLE_APPROVE_GMV_VND_MIN:
        criteria.append(f"gmv>=5M₫ ({gmv_vnd:,}₫)")
    if units is not None and units >= SAMPLE_APPROVE_UNITS_MIN:
        criteria.append(f"units>={SAMPLE_APPROVE_UNITS_MIN} ({units})")

    if criteria:
        out["recommendation"] = "approve"
        out["reason"] = "qualified: " + ", ".join(criteria)
        out["matched_criteria"] = criteria
    else:
        out["recommendation"] = "reject"
        out["reason"] = (
            f"unproven (score={score}, gmv_vnd={gmv_vnd}, units={units}, fulfillment={fulfillment})"
        )
        out["matched_criteria"] = []
    return out


def parse_sample_tabs_from_text(body_text: str) -> dict[str, int | None]:
    """Parse sample request tab counts from TikTok Affiliate Center DOM body text."""
    tabs: dict[str, int | None] = {
        "待审核": None,
        "待发货": None,
        "已发货": None,
        "处理中": None,
        "已完成": None,
        "已取消": None,
    }
    lines = [ln.strip() for ln in (body_text or "").splitlines() if ln.strip()]
    for idx, ln in enumerate(lines):
        if ln in tabs and tabs[ln] is None:
            if idx + 1 < len(lines) and re.fullmatch(r"\d+", lines[idx + 1]):
                tabs[ln] = int(lines[idx + 1])
    # Also support inline formats like '待审核 (5)' or '待审核 5'
    for label in list(tabs.keys()):
        if tabs[label] is None:
            m = re.search(re.escape(label) + r"[\s（(]+(\d+)[\s）)]*", body_text or "")
            if m:
                tabs[label] = int(m.group(1))
    return tabs


def parse_pending_sample_requests_from_text(body_text: str) -> list[dict[str, Any]]:
    """Parse pending creator sample request rows from Affiliate Sample Request table text."""
    if not body_text or "条申请" not in body_text:
        return []
    # Slice starting after table header ('成交件数')
    start_idx = body_text.find("成交件数")
    table_text = body_text[start_idx + len("成交件数"):] if start_idx != -1 else body_text

    # Split into row blocks terminated by 'N 条申请'
    blocks = re.split(r"(\d+\s*条申请)", table_text)
    rows: list[dict[str, Any]] = []
    for i in range(0, len(blocks) - 1, 2):
        chunk = blocks[i].strip()
        req_badge = blocks[i + 1].strip()
        req_m = re.search(r"(\d+)", req_badge)
        request_count = int(req_m.group(1)) if req_m else 1

        # Tab-separated cells: [..., creator_info_cell, sample_score, fulfillment, avg_views, gmv, units]
        cells = [c.strip() for c in chunk.split("\t") if c.strip()]
        if len(cells) < 6:
            continue
        units_cell = cells[-1]
        gmv_cell = cells[-2]
        avg_views_cell = cells[-3]
        fulfillment_cell = cells[-4]
        score_cell = cells[-5]
        info_cell = cells[-6]

        info_lines = [ln.strip() for ln in info_cell.splitlines() if ln.strip() and ln.strip() not in (".", "新")]
        handle = ""
        display_name = ""
        followers = None
        is_star = "明星达人" in info_cell

        for ln in info_lines:
            if not handle and re.fullmatch(r"[A-Za-z0-9._]{3,40}", ln):
                handle = ln
                continue
            if handle and not display_name and not ln.startswith(",") and "明星达人" not in ln and not re.match(r"^\d+", ln):
                display_name = ln
            fm = re.match(r"^([\d.万wKkMm]+)\s*,", ln)
            if fm:
                followers = parse_int_metric(fm.group(1))

        if not handle and info_lines:
            handle = info_lines[0]

        rec = recommend_sample_request(
            {
                "handle": handle,
                "display_name": display_name,
                "followers": followers,
                "is_star_creator": is_star,
                "sample_score": parse_int_metric(score_cell),
                "fulfillment_pct": parse_percent(fulfillment_cell),
                "avg_video_views": parse_int_metric(avg_views_cell),
                "gmv_vnd": parse_vnd_amount(gmv_cell),
                "gmv_raw": gmv_cell,
                "units": parse_int_metric(units_cell),
                "request_count": request_count,
            }
        )
        rows.append(rec)
    return rows


def load_local_affiliate_sources(
    outreach_path: Path = OUTREACH_LEDGER_PATH,
    wf6_ledger_path: Path = WF6_LEDGER_PATH,
    wf6_state_path: Path = WF6_STATE_PATH,
    vip_path: Path = VIP_CREATORS_PATH,
) -> dict[str, Any]:
    outreach = _read_json(outreach_path, {"total_invited": 0, "batches": [], "by_product": {}})
    wf6_ledger = _read_json(wf6_ledger_path, {"replied": {}, "nudged": {}, "history": []})
    wf6_state = _read_json(wf6_state_path, {})
    vip_data = _read_json(vip_path, {"vips": []})

    total_invited = int(outreach.get("total_invited") or 0)
    batches = outreach.get("batches") or []
    if total_invited == 0 and batches:
        total_invited = sum(int(b.get("sent") or b.get("count") or 0) for b in batches)

    replied_map = wf6_ledger.get("replied") or {}
    nudged_map = wf6_ledger.get("nudged") or {}
    history = wf6_ledger.get("history") or []
    vips_raw = vip_data.get("vips") or []

    # Deduplicate VIPs by merging entries sharing the same creator name OR handle
    vips_merged: list[dict[str, Any]] = []
    for v in vips_raw:
        h_key = (v.get("handle") or "").strip().lower()
        c_key = (v.get("creator") or "").strip().lower()
        if not h_key and not c_key:
            continue
        match = None
        for existing in vips_merged:
            eh = (existing.get("handle") or "").strip().lower()
            ec = (existing.get("creator") or "").strip().lower()
            if (h_key and eh and h_key == eh) or (c_key and ec and c_key == ec):
                match = existing
                break
        if match is None:
            vips_merged.append({k: val for k, val in v.items() if val not in (None, "")})
        else:
            for k, val in v.items():
                if val not in (None, ""):
                    match[k] = val

    return {
        "outreach_total_invited": total_invited,
        "outreach_batch_count": len(batches),
        "outreach_by_product": outreach.get("by_product") or {},
        "wf6_replied": replied_map,
        "wf6_nudged": nudged_map,
        "wf6_history": history,
        "wf6_state": wf6_state,
        "vips": vips_merged,
    }


def segment_creators(
    local_sources: dict[str, Any],
    pending_requests: list[dict[str, Any]],
    extra_creators: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Segment creators into S-Tier, A-Tier, and B-Tier (highest tier wins per handle)."""
    tier_rank = {"S": 3, "A": 2, "B": 1}
    by_handle: dict[str, dict[str, Any]] = {}

    def _upsert(handle: str, tier: str, reason: str, meta: dict[str, Any]) -> None:
        h = (handle or "").strip()
        if not h:
            return
        key = h.lower()
        existing = by_handle.get(key)
        if existing is None or tier_rank[tier] > tier_rank[existing["tier"]]:
            by_handle[key] = {"handle": h, "tier": tier, "reason": reason, **meta}
        elif tier_rank[tier] == tier_rank[existing["tier"]]:
            if reason not in existing["reason"]:
                existing["reason"] = f"{existing['reason']}; {reason}"
            for mk, mv in meta.items():
                if mv is not None and existing.get(mk) is None:
                    existing[mk] = mv

    # 1) VIP creators -> S-Tier (ordered / star VIP)
    for v in local_sources.get("vips") or []:
        handle = v.get("handle") or v.get("creator") or ""
        _upsert(
            handle,
            "S",
            "vip_ordered_creator",
            {
                "display_name": v.get("creator", ""),
                "source": "vip_creators.json",
                "commission_pct": v.get("commission_pct"),
            },
        )

    # 2) WF6 replied / nudged creators
    for handle, info in (local_sources.get("wf6_replied") or {}).items():
        t = str(info.get("tier") or "B").upper()
        if t not in ("S", "A", "B"):
            t = "B"
        _upsert(
            handle,
            t,
            f"wf6_inbox_tier_{t}",
            {"avg_video_views": info.get("views"), "source": "wf6_followup_ledger.json"},
        )

    for handle in (local_sources.get("wf6_nudged") or {}).keys():
        _upsert(handle, "A", "sample_delivered_in_progress", {"source": "wf6_followup_ledger.json"})

    # 3) Live pending sample requests
    for req in pending_requests or []:
        handle = req.get("handle") or ""
        gmv = req.get("gmv_vnd") or 0
        score = req.get("sample_score")
        units = req.get("units") or 0
        is_star = bool(req.get("is_star_creator"))
        if is_star or gmv >= STAR_CREATOR_GMV_VND_MIN:
            tier = "S"
            reason = "star_creator_or_gmv>=100M₫"
        elif (score is not None and score >= SAMPLE_APPROVE_SCORE_MIN) or gmv >= SAMPLE_APPROVE_GMV_VND_MIN or units >= SAMPLE_APPROVE_UNITS_MIN:
            tier = "A"
            reason = req.get("reason") or "qualified_active_creator"
        else:
            tier = "B"
            reason = "showcase_only_no_free_sample"
        _upsert(
            handle,
            tier,
            reason,
            {
                "display_name": req.get("display_name", ""),
                "sample_score": score,
                "fulfillment_pct": req.get("fulfillment_pct"),
                "gmv_vnd": req.get("gmv_vnd"),
                "units": req.get("units"),
                "recommendation": req.get("recommendation"),
                "source": "live_sample_requests",
            },
        )

    # 4) Extra creators (e.g., from completed / ordered API snapshots)
    for c in extra_creators or []:
        handle = c.get("handle") or ""
        gmv = parse_vnd_amount(c.get("gmv_vnd")) or 0
        score = parse_int_metric(c.get("sample_score"))
        has_orders = bool(c.get("has_orders"))
        is_star = bool(c.get("is_star_creator"))
        if has_orders or is_star or gmv >= STAR_CREATOR_GMV_VND_MIN:
            tier, reason = "S", "ordered_or_star_>100M₫"
        elif (score is not None and score >= SAMPLE_APPROVE_SCORE_MIN) or c.get("status") in ("completed", "in_progress"):
            tier, reason = "A", "active_or_in_progress_>=70"
        else:
            tier, reason = "B", "showcase_only_no_free_sample"
        _upsert(handle, tier, reason, {"sample_score": score, "gmv_vnd": gmv or None, "source": c.get("source", "live")})

    s_list = [v for v in by_handle.values() if v["tier"] == "S"]
    a_list = [v for v in by_handle.values() if v["tier"] == "A"]
    b_list = [v for v in by_handle.values() if v["tier"] == "B"]

    return {
        "S_tier": {
            "label": "S-Tier (Ordered / Star >100M₫)",
            "policy": "Priority VIP free samples (all SKUs) + 18% VIP commission + 500K₫/day GMV Max Ads boost",
            "count": len(s_list),
            "creators": s_list,
        },
        "A_tier": {
            "label": "A-Tier (Active / In-Progress >=70 score)",
            "policy": "Approve free sample + 15% comm + shooting hook tips + 300K₫/day GMV Max boost",
            "count": len(a_list),
            "creators": a_list,
        },
        "B_tier": {
            "label": "B-Tier (Showcase-Only, No Free Sample)",
            "policy": "Polite reply & invite to add Core-4 SKUs to showcase first; protect sample budget",
            "count": len(b_list),
            "creators": b_list,
        },
    }


def compute_affiliate_funnel(
    local_sources: dict[str, Any],
    sample_tabs: dict[str, int | None],
    affiliate_7d: dict[str, Any],
    pending_requests: list[dict[str, Any]],
    extra_creators: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compute the 6-stage affiliate funnel counts, stage-to-stage conversion rates, and creator tiers."""
    outreach_n = int(local_sources.get("outreach_total_invited") or 0)

    # Reply stage: unique creators who replied in WF6 ledger + VIP engaged + live unread creator chats
    replied_handles = set(k.lower() for k in (local_sources.get("wf6_replied") or {}).keys())
    vip_handles = set(
        (v.get("handle") or v.get("creator") or "").strip().lower()
        for v in (local_sources.get("vips") or [])
        if (v.get("handle") or v.get("creator"))
    )
    unread_chats = int(affiliate_7d.get("unread_creator_chats") or 0)
    reply_n = len(replied_handles | vip_handles) + unread_chats

    pending_n = int(sample_tabs.get("待审核") or 0)
    to_ship_n = int(sample_tabs.get("待发货") or 0)
    shipped_n = int(sample_tabs.get("已发货") or 0)
    in_progress_n = int(sample_tabs.get("处理中") or 0)
    completed_n = int(sample_tabs.get("已完成") or 0)
    cancelled_n = int(sample_tabs.get("已取消") or 0)

    # Cumulative funnel counts through the sample lifecycle
    sample_approved_n = to_ship_n + shipped_n + in_progress_n + completed_n
    shipped_in_progress_n = shipped_n + in_progress_n + completed_n
    orders_7d_units = int(affiliate_7d.get("units_7d") or 0)

    stages = {
        "outreach": outreach_n,
        "reply": reply_n,
        "sample_approved": sample_approved_n,
        "shipped_in_progress": shipped_in_progress_n,
        "completed": completed_n,
        "orders": orders_7d_units,
    }

    conversion_rates = {
        "outreach_to_reply_pct": safe_pct(reply_n, outreach_n),
        "reply_to_sample_approved_pct": safe_pct(sample_approved_n, reply_n),
        "outreach_to_sample_approved_pct": safe_pct(sample_approved_n, outreach_n),
        "sample_approved_to_shipped_in_progress_pct": safe_pct(shipped_in_progress_n, sample_approved_n),
        "shipped_in_progress_to_completed_pct": safe_pct(completed_n, shipped_in_progress_n),
        "completed_to_orders_pct": safe_pct(orders_7d_units, completed_n),
        "orders_per_completed_sample": round(orders_7d_units / completed_n, 2) if completed_n > 0 else None,
        "overall_outreach_to_orders_pct": safe_pct(orders_7d_units, outreach_n),
    }

    approve_recs = [r for r in pending_requests if r.get("recommendation") == "approve"]
    reject_recs = [r for r in pending_requests if r.get("recommendation") == "reject"]

    segments = segment_creators(local_sources, pending_requests, extra_creators=extra_creators)

    return {
        "stages": stages,
        "conversion_rates": conversion_rates,
        "sample_tabs": {
            "待审核": pending_n,
            "待发货": to_ship_n,
            "已发货": shipped_n,
            "处理中": in_progress_n,
            "已完成": completed_n,
            "已取消": cancelled_n,
            "active_shipped_plus_in_progress": shipped_n + in_progress_n,
        },
        "affiliate_7d": affiliate_7d,
        "pending_sample_requests": {
            "total": len(pending_requests),
            "recommend_approve_count": len(approve_recs),
            "recommend_reject_count": len(reject_recs),
            "items": pending_requests,
        },
        "creator_segments": segments,
        "local_ledger_summary": {
            "outreach_batches": local_sources.get("outreach_batch_count", 0),
            "wf6_replied_handles": len(replied_handles),
            "wf6_nudged_handles": len(local_sources.get("wf6_nudged") or {}),
            "vip_creators_count": len(local_sources.get("vips") or []),
            "wf6_last_updated": (local_sources.get("wf6_state") or {}).get("updated_at"),
            "wf6_quota": (local_sources.get("wf6_state") or {}).get("quota") or {},
        },
    }


def parse_seller_home_health(body_text: str) -> dict[str, Any]:
    """Parse key operational & shop health indicators from seller-vn.tiktok.com/homepage."""
    txt = body_text or ""

    def _after_label(label: str) -> int | None:
        m = re.search(re.escape(label) + r"\s*\n?\s*(\d+)", txt)
        return int(m.group(1)) if m else None

    health_status = None
    m_health = re.search(r"店铺健康\s*\n\s*([^\n]+)", txt)
    if m_health:
        health_status = m_health.group(1).strip()

    cancel_rate = None
    m_cancel = re.search(r"商家过错取消率\s*[（(]\s*([\d.]+)%\s*[）)]", txt)
    if not m_cancel:
        m_cancel = re.search(r"商家过错取消率\s*\n?\s*([\d.]+)%", txt)
    if m_cancel:
        cancel_rate = round(float(m_cancel.group(1)), 2)

    unread_buyer = None
    for pat in (
        r"未读买家消息\s*[:：\n]?\s*(\d+)",
        r"客户消息\s*\n\s*(\d+)",
    ):
        m_msg = re.search(pat, txt)
        if m_msg:
            unread_buyer = int(m_msg.group(1))
            break

    shop_rating = None
    m_rating = re.search(r"店铺评分\s*\n?\s*([\d.]+)\s*/\s*5", txt)
    if m_rating:
        shop_rating = round(float(m_rating.group(1)), 2)

    gmv_7d = None
    m_gmv = re.search(r"GMV\s*\n\s*([\d.,]+₫)", txt)
    if m_gmv:
        gmv_7d = parse_vnd_amount(m_gmv.group(1))

    return {
        "to_ship_count": _after_label("待发货"),
        "pending_returns_count": _after_label("待退货"),
        "rejected_products_count": _after_label("被拒商品"),
        "low_stock_count": _after_label("低库存"),
        "bad_reviews_count": _after_label("差评"),
        "unread_buyer_messages": unread_buyer,
        "shop_health_status": health_status,
        "seller_fault_cancel_rate_pct": cancel_rate,
        "shop_rating": shop_rating,
        "shop_7d_gmv_vnd": gmv_7d,
        "shop_7d_customers": _after_label("客户数"),
        "shop_7d_sku_orders": _after_label("SKU 订单数"),
    }


def parse_orders_health(body_text: str) -> dict[str, Any]:
    """Parse fulfillment counts and detect next-day or >20h unshipped orders from /order."""
    txt = body_text or ""

    def _card_count(label: str) -> int | None:
        m = re.search(re.escape(label) + r"\s*\n+\s*(\d+)", txt)
        return int(m.group(1)) if m else None

    ship_within_24h = _card_count("24 小时内发货")
    if ship_within_24h is None:
        ship_within_24h = _card_count("24小时内发货")

    auto_cancel_24h = _card_count("24 小时内自动取消")
    prep_overdue = _card_count("备货超时")
    order_cancel = _card_count("订单取消")
    logistics_issues = _card_count("发货和物流问题")
    return_refund_req = _card_count("已申请退货/退款")

    found_to_ship = None
    m_found = re.search(r"找到\s*(\d+)\s*个订单", txt)
    if m_found:
        found_to_ship = int(m_found.group(1))

    # Detect individual unshipped orders that are Next-Day ('次日达' inside an order row)
    # or aged > 20 hours ('昨天', '天前', '20..23 小时前', or dated earlier than today),
    # strictly deduplicating by order ID and NEVER lumping normal '24小时内发货' into urgent/overdue!
    next_day_ids: set[str] = set()
    over_20h_ids: set[str] = set()
    parsed_order_rows = 0
    table_part = txt[m_found.end():] if m_found else txt
    order_chunks = re.split(r"(?=\b\d{17,20}\b)", table_part)
    for chunk in order_chunks:
        m_oid = re.match(r"^(\d{17,20})\b", chunk.strip())
        if not m_oid:
            continue
        if "待发货" not in chunk:
            continue
        oid = m_oid.group(1)
        parsed_order_rows += 1
        if "次日达" in chunk:
            next_day_ids.add(oid)
        if re.search(r"昨天|\d+\s*天前|(?:2[0-9]|[3-9]\d)\s*小时前", chunk):
            over_20h_ids.add(oid)

    next_day_row_orders: int | None = len(next_day_ids) if (parsed_order_rows > 0 or found_to_ship == 0) else None
    over_20h_orders: int | None = len(over_20h_ids) if (parsed_order_rows > 0 or found_to_ship == 0) else None
    dedup_urgent_rows = len(next_day_ids | over_20h_ids) if (parsed_order_rows > 0 or found_to_ship == 0) else None

    # Only truly urgent/overdue buckets count as urgent (NOT normal ship_within_24h_count!):
    urgent_candidates = [x for x in (dedup_urgent_rows, prep_overdue, auto_cancel_24h) if x is not None]
    unshipped_urgent_total: int | None = max(urgent_candidates) if urgent_candidates else None

    return {
        "to_ship_orders_found": found_to_ship,
        "ship_within_24h_count": ship_within_24h,
        "auto_cancel_24h_count": auto_cancel_24h,
        "prep_overdue_count": prep_overdue,
        "order_cancel_count": order_cancel,
        "logistics_issues_count": logistics_issues,
        "return_refund_requested_count": return_refund_req,
        "next_day_order_rows": next_day_row_orders,
        "unshipped_over_20h_count": over_20h_orders,
        "unshipped_next_day_or_20h_count": unshipped_urgent_total,
    }


def parse_experience_score_page(body_text: str) -> dict[str, Any]:
    """Parse Shop Rating (SPS) & sub-scores from /health-center/experience-score."""
    txt = body_text or ""
    out: dict[str, Any] = {}
    m_sps = re.search(r"(\d\.\d)\s*\n?\s*/\s*5", txt)
    if m_sps:
        out["shop_rating"] = round(float(m_sps.group(1)), 2)
    m_prod = re.search(r"商品满意度\s*\n?\s*(\d(?:\.\d)?)", txt)
    if m_prod:
        out["product_satisfaction_score"] = round(float(m_prod.group(1)), 2)
    m_ful = re.search(r"物流和履约\s*\n?\s*(\d(?:\.\d)?)", txt)
    if m_ful:
        out["fulfillment_score"] = round(float(m_ful.group(1)), 2)
    m_cs = re.search(r"客户服务\s*\n?\s*(\d(?:\.\d)?)", txt)
    if m_cs:
        out["customer_service_score"] = round(float(m_cs.group(1)), 2)
    m_cancel30 = re.search(r"30\s*天商责取消率\s*\n?\s*([\d.]+)%", txt)
    if m_cancel30:
        out["seller_fault_cancel_30d_pct"] = round(float(m_cancel30.group(1)), 2)
    m_resp = re.search(r"(?:30\s*天\s*)?12\s*小时响应率\s*\n?\s*([\d.]+)%", txt)
    if m_resp:
        out["response_rate_12h_pct"] = round(float(m_resp.group(1)), 2)
    m_fast = re.search(r"30\s*天快速发货率\s*\n?\s*([\d.]+)%", txt)
    if m_fast:
        out["fast_dispatch_rate_30d_pct"] = round(float(m_fast.group(1)), 2)
    m_badrate = re.search(r"60\s*天差评率\s*\n?\s*([\d.]+)%", txt)
    if m_badrate:
        out["bad_review_rate_60d_pct"] = round(float(m_badrate.group(1)), 2)
    return out


def evaluate_health_alerts(metrics: dict[str, Any]) -> dict[str, Any]:
    """Evaluate hard operational alert thresholds for TikTok Shop VN.

    Hard Thresholds:
      1. unshipped next-day / >20h orders > 0    -> severity: high
      2. seller-fault cancellation rate > 2.0%   -> severity: critical
      3. bad reviews > 0                         -> severity: high
      4. unread buyer messages > 0               -> severity: medium
      5. shop rating < 4.3                       -> severity: high
    """
    alerts: list[dict[str, Any]] = []
    advisories: list[dict[str, Any]] = []

    urgent_orders = metrics.get("unshipped_next_day_or_20h_count")
    if urgent_orders is None:
        urgent_parts = [
            int(metrics[k])
            for k in ("next_day_order_rows", "unshipped_over_20h_count", "prep_overdue_count", "auto_cancel_24h_count")
            if metrics.get(k) is not None
        ]
        urgent_orders = max(urgent_parts) if urgent_parts else None
    if urgent_orders is not None and urgent_orders > THRESHOLDS["unshipped_next_day_or_20h_max"]:
        detail_parts = []
        for k, lbl in (
            ("next_day_order_rows", "次日达"),
            ("unshipped_over_20h_count", ">20h未发"),
            ("prep_overdue_count", "备货超时"),
            ("auto_cancel_24h_count", "24h自动取消"),
            ("ship_within_24h_count", "24h内正常待发(非超时)"),
        ):
            v = metrics.get(k)
            if v is not None:
                detail_parts.append(f"{lbl}={v}")
        alerts.append(
            {
                "code": "unshipped_next_day_or_20h",
                "severity": "high",
                "metric": "unshipped_next_day_or_20h_count",
                "value": urgent_orders,
                "threshold": f"> {THRESHOLDS['unshipped_next_day_or_20h_max']}",
                "message": f"{urgent_orders} truly urgent order(s) ({', '.join(detail_parts)}) — dispatch immediately from Bình Dương warehouse!",
            }
        )

    cancel_rate = metrics.get("seller_fault_cancel_rate_pct")
    if cancel_rate is not None and float(cancel_rate) > THRESHOLDS["seller_fault_cancel_rate_pct_max"]:
        alerts.append(
            {
                "code": "seller_fault_cancellation_rate",
                "severity": "critical",
                "metric": "seller_fault_cancel_rate_pct",
                "value": round(float(cancel_rate), 2),
                "threshold": f"> {THRESHOLDS['seller_fault_cancel_rate_pct_max']}%",
                "message": (
                    f"Seller-fault cancellation rate is {float(cancel_rate):.2f}% "
                    f"(limit <= {THRESHOLDS['seller_fault_cancel_rate_pct_max']:.1f}%) — audit stock sync & warehouse packing SOP immediately!"
                ),
            }
        )

    bad_reviews = metrics.get("bad_reviews_count")
    if bad_reviews is not None and int(bad_reviews) > THRESHOLDS["bad_reviews_max"]:
        alerts.append(
            {
                "code": "bad_reviews",
                "severity": "high",
                "metric": "bad_reviews_count",
                "value": int(bad_reviews),
                "threshold": f"> {THRESHOLDS['bad_reviews_max']}",
                "message": f"{int(bad_reviews)} new negative review(s) detected — initiate polite VN replacement/refund outreach!",
            }
        )

    unread_msgs = metrics.get("unread_buyer_messages")
    if unread_msgs is not None and int(unread_msgs) > THRESHOLDS["unread_buyer_messages_max"]:
        alerts.append(
            {
                "code": "unread_buyer_messages",
                "severity": "medium",
                "metric": "unread_buyer_messages",
                "value": int(unread_msgs),
                "threshold": f"> {THRESHOLDS['unread_buyer_messages_max']}",
                "message": f"{int(unread_msgs)} unread buyer message(s) — run wf14b_vn_customer_faq_helper.py to draft replies and protect 12h response SLA!",
            }
        )

    shop_rating = metrics.get("shop_rating")
    if shop_rating is not None and float(shop_rating) < THRESHOLDS["shop_rating_min"]:
        alerts.append(
            {
                "code": "shop_rating_low",
                "severity": "high",
                "metric": "shop_rating",
                "value": round(float(shop_rating), 2),
                "threshold": f"< {THRESHOLDS['shop_rating_min']}",
                "message": f"Shop rating dropped to {float(shop_rating):.2f}/5.0 (minimum safe floor {THRESHOLDS['shop_rating_min']})!",
            }
        )

    # Secondary operational advisories (non-blocking extra visibility)
    if (metrics.get("logistics_issues_count") or 0) > 0:
        advisories.append(
            {
                "code": "logistics_issues",
                "severity": "low",
                "value": int(metrics["logistics_issues_count"]),
                "message": f"{int(metrics['logistics_issues_count'])} order(s) flagged with shipping/logistics issue — verify J&T/GHTK handoff.",
            }
        )
    resp_12h = metrics.get("response_rate_12h_pct")
    if resp_12h is not None and float(resp_12h) < 85.0:
        advisories.append(
            {
                "code": "cs_12h_response_rate_below_target",
                "severity": "medium",
                "value": round(float(resp_12h), 2),
                "message": f"30-day 12h CS response rate is {float(resp_12h):.1f}% (target >= 85%) — impacts customer service score ({metrics.get('customer_service_score')}/5).",
            }
        )

    sev_rank = {"critical": 3, "high": 2, "medium": 1, "ok": 0}
    overall = "ok"
    for a in alerts:
        if sev_rank.get(a["severity"], 0) > sev_rank[overall]:
            overall = a["severity"]

    return {
        "overall_status": overall,
        "alert_count": len(alerts),
        "critical_count": sum(1 for a in alerts if a["severity"] == "critical"),
        "high_count": sum(1 for a in alerts if a["severity"] == "high"),
        "medium_count": sum(1 for a in alerts if a["severity"] == "medium"),
        "alerts": alerts,
        "advisories": advisories,
    }


def build_promo_calendar(today: date | None = None) -> list[dict[str, Any]]:
    """Build VN TikTok Shop promotional calendar with 3-week (21-day) prep countdowns."""
    ref = today or date.today()
    events = [
        {
            "id": "12.12_sale",
            "name": "TikTok Shop VN 12.12 Year-End Mega Sale",
            "event_date": date(2026, 12, 12),
            "campaign_window": "2026-12-03 to 2026-12-15",
            "prep_checklist": [
                "Verify 12.12 Flash Sale & Standard Co-Funded Voucher enrollment on Core-4 SKUs",
                "Maintain >= 14 days safety stock at Bình Dương 5,000m² warehouse",
                "Approve qualified A/S-Tier creator samples & boost top GMV Max creatives",
                "Enforce <24h dispatch SLA to prevent seller-fault cancellations during surge",
            ],
        },
        {
            "id": "christmas_2026",
            "name": "Christmas & Year-End Gifting 2026",
            "event_date": date(2026, 12, 25),
            "campaign_window": "2026-12-18 to 2026-12-26",
            "prep_checklist": [
                "Push 2pc/3pc gift combos & 59K-5K shop voucher across product cards and CS FAQ",
                "Ship creator samples >= 10 days ahead so holiday videos peak Dec 18–24",
                "Prepare festive short-video hooks for Beauty (eyebrow razor, oval sponge) & 3C (laptop stand)",
            ],
        },
        {
            "id": "vn_tet_2027",
            "name": "Tết Nguyên Đán 2027 (Vietnamese Lunar New Year — Mùng 1: 2027-02-06)",
            "event_date": date(2027, 2, 6),
            "campaign_window": "2027-01-16 to 2027-02-05 (pre-Tết home cleaning & gifting peak)",
            "prep_checklist": [
                "Pre-stock home-cleaning hero bundles (Dishcloth 20pc, Glass Sponge, Crevice Brush, Drain Core, PE Food Cover 600pc)",
                "Lock Bình Dương local inventory before China factory & VN J&T/GHTK Tết cutoffs (~10 days pre-Tết)",
                "Schedule Tết-themed creator briefs & GMV Max scale-up 3 weeks prior (from 2027-01-16)",
                "Configure Tết holiday auto-reply in VN CS FAQ before carrier cutoff",
            ],
        },
    ]

    cal: list[dict[str, Any]] = []
    for ev in events:
        ev_date: date = ev["event_date"]
        prep_start = ev_date - timedelta(days=21)
        days_to_event = (ev_date - ref).days
        days_to_prep = (prep_start - ref).days

        if days_to_event < 0:
            status = "completed"
        elif days_to_event <= 7:
            status = "active_or_imminent"
        elif days_to_prep <= 0:
            status = "prep_window_active"
        else:
            status = "upcoming"

        cal.append(
            {
                "id": ev["id"],
                "name": ev["name"],
                "event_date": ev_date.isoformat(),
                "prep_start_date": prep_start.isoformat(),
                "prep_lead_days": 21,
                "campaign_window": ev["campaign_window"],
                "as_of_date": ref.isoformat(),
                "days_until_event": days_to_event,
                "days_until_prep_start": days_to_prep,
                "in_prep_window": (days_to_prep <= 0 and days_to_event >= 0),
                "status": status,
                "prep_checklist": ev["prep_checklist"],
            }
        )
    return cal


def _scrape_live_cdp(cdp_port: int = 9223, timeout_ms: int = 25000) -> dict[str, Any]:
    """Strictly READ-ONLY live scrape via Chrome CDP (opens a new tab, closes it in `finally`)."""
    if not cdp_is_up(cdp_port, timeout=2.5):
        return {"ok": False, "error": f"CDP {cdp_port} is not reachable"}

    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        return {"ok": False, "error": f"Playwright import error: {exc}"}

    api_tabs_map: dict[int, int] = {}
    api_group_by_tab: dict[int, int] = {}
    api_aff_core: dict[str, Any] = {}
    api_aff_unread_chats: int | None = None
    api_buyer_unread_msgs: int | None = None

    out: dict[str, Any] = {
        "ok": False,
        "cdp_port": cdp_port,
        "sample_tabs": {},
        "pending_requests": [],
        "affiliate_7d": {},
        "shop_health": {},
        "orders_health": {},
        "experience_score": {},
        "errors": [],
    }

    with sync_playwright() as p:
        try:
            browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{int(cdp_port)}", timeout=10000)
            if not browser.contexts:
                return {"ok": False, "error": f"No active browser context on CDP {cdp_port}"}
            ctx = browser.contexts[0]
        except Exception as exc:
            return {"ok": False, "error": f"Failed to connect to CDP {cdp_port}: {exc}"}

        page = ctx.new_page()
        try:
            def _safe_goto(url: str, wait_s: float = 5.5) -> None:
                try:
                    page.goto(url, wait_until="commit", timeout=timeout_ms)
                except Exception:
                    pass
                time.sleep(wait_s)

            def _on_response(resp) -> None:
                nonlocal api_aff_unread_chats, api_buyer_unread_msgs
                u = resp.url
                if "json" not in (resp.headers.get("content-type") or "").lower():
                    return
                try:
                    if "affiliate/sample/tab/list" in u:
                        j = resp.json()
                        for t in j.get("tabs") or []:
                            tid = int(t.get("id", -1))
                            cnt = int(t.get("total_count", 0))
                            if tid in (10, 20, 30, 40, 50, 100):
                                api_tabs_map[tid] = max(api_tabs_map.get(tid, 0), cnt)
                    elif "affiliate/sample/group/list" in u:
                        j = resp.json()
                        if "total_count" in j:
                            req_tab = None
                            try:
                                pd = resp.request.post_data or ""
                                if pd:
                                    req_tab = int(json.loads(pd).get("tab"))
                            except Exception:
                                req_tab = None
                            if req_tab is not None:
                                api_group_by_tab[req_tab] = int(j.get("total_count") or 0)
                    elif "compass/transaction/core_performance/get" in u:
                        j = resp.json()
                        segs = ((j.get("data") or {}).get("segments")) or []
                        if segs:
                            mlist = segs[0].get("time_split_metrics_list") or []
                            if mlist:
                                m = mlist[0].get("metrics") or {}
                                api_aff_core.update(
                                    {
                                        "gmv_7d_vnd": parse_vnd_amount((m.get("affiliate_gmv") or {}).get("amount")),
                                        "gmv_7d_formatted": (m.get("affiliate_gmv") or {}).get("amount_formatted"),
                                        "units_7d": parse_int_metric((m.get("affiliate_items_sold_cnt") or {}).get("value")),
                                        "est_commission_7d_vnd": parse_vnd_amount((m.get("estimated_commission") or {}).get("amount")),
                                        "est_commission_7d_formatted": (m.get("estimated_commission") or {}).get("amount_formatted"),
                                        "refund_7d_vnd": parse_vnd_amount((m.get("affiliate_refunded_gmv") or {}).get("amount")),
                                        "refund_7d_formatted": (m.get("affiliate_refunded_gmv") or {}).get("amount_formatted"),
                                        "products_with_sales_7d": parse_int_metric((m.get("affiliate_products_with_sales_cnt") or {}).get("value")),
                                    }
                                )
                            if len(segs) > 1:
                                prev_list = segs[1].get("time_split_metrics_list") or []
                                if prev_list:
                                    pm = prev_list[0].get("metrics") or {}
                                    api_aff_core["prev_7d_gmv_vnd"] = parse_vnd_amount((pm.get("affiliate_gmv") or {}).get("amount"))
                    elif "affiliate/seller/im/unread/count" in u:
                        j = resp.json()
                        umap = j.get("unread_count_map") or {}
                        if "VN" in umap:
                            api_aff_unread_chats = int(umap["VN"])
                        elif umap:
                            api_aff_unread_chats = sum(int(v) for v in umap.values())
                    elif "shop_im/shop/user/get_shop_live_metrics" in u:
                        j = resp.json()
                        metrics_list = (j.get("data") or {}).get("shop_live_metrics") or []
                        if metrics_list:
                            api_buyer_unread_msgs = int(metrics_list[0].get("unread_count") or 0)
                except Exception:
                    pass

            page.on("response", _on_response)

            # 1) Sample Requests (Read-Only)
            try:
                _safe_goto(SAMPLE_REQUEST_URL, wait_s=5.0)
                if "login" in (page.url or "").lower():
                    return {"ok": False, "error": "TikTok Seller session requires login"}
                # Wait for initial pending table to finish hydrating before viewing other tabs
                for _ in range(18):
                    if 10 in api_group_by_tab and api_tabs_map:
                        break
                    time.sleep(0.5)
                time.sleep(2.5)
                sample_body = page.inner_text("body")
                dom_tabs = parse_sample_tabs_from_text(sample_body)
                pending_reqs = parse_pending_sample_requests_from_text(sample_body)

                # Read-only view of 已完成 (tab=100) and 已取消 (tab=50) solely to read total_count
                for tab_id, tab_label in ((100, "已完成"), (50, "已取消")):
                    for _attempt in range(3):
                        if tab_id in api_group_by_tab:
                            break
                        try:
                            loc = page.locator('[role="tab"]').filter(has_text=tab_label).first
                            if loc.count() == 0:
                                loc = page.locator(".pulse-tabs-pane-title-content", has_text=tab_label).first
                            if loc.count() == 0:
                                loc = page.get_by_text(tab_label, exact=True).first
                            if loc.count() > 0:
                                loc.click(force=True, no_wait_after=True, timeout=3000)
                                for _ in range(14):
                                    if tab_id in api_group_by_tab:
                                        break
                                    time.sleep(0.4)
                        except Exception:
                            pass

                id_to_label = {10: "待审核", 20: "待发货", 30: "已发货", 40: "处理中", 100: "已完成", 50: "已取消"}
                merged_tabs: dict[str, int] = {}
                for tid, lbl in id_to_label.items():
                    if tid in api_group_by_tab:
                        merged_tabs[lbl] = int(api_group_by_tab[tid])
                    elif tid in api_tabs_map and api_tabs_map[tid] > 0:
                        merged_tabs[lbl] = int(api_tabs_map[tid])
                    elif dom_tabs.get(lbl) is not None:
                        merged_tabs[lbl] = int(dom_tabs[lbl] or 0)
                    else:
                        merged_tabs[lbl] = int(api_tabs_map.get(tid, 0))

                out["sample_tabs"] = merged_tabs
                out["pending_requests"] = pending_reqs
            except Exception as exc:
                out["errors"].append(f"sample_request_scrape: {exc}")

            # 2) Affiliate Platform Homepage (Read-Only)
            try:
                _safe_goto(AFF_HOME_URL, wait_s=6.5)
                aff_body = page.inner_text("body")
                if api_aff_unread_chats is None:
                    m_chat = re.search(r"达人消息\s*\n?\s*(\d+)", aff_body)
                    if m_chat:
                        api_aff_unread_chats = int(m_chat.group(1))
                m_pending_aff = re.search(r"样品申请\s*\n?\s*(\d+)", aff_body)
                out["affiliate_7d"] = {
                    "gmv_7d_vnd": api_aff_core.get("gmv_7d_vnd", 0),
                    "gmv_7d_formatted": api_aff_core.get("gmv_7d_formatted") or "0₫",
                    "prev_7d_gmv_vnd": api_aff_core.get("prev_7d_gmv_vnd"),
                    "units_7d": api_aff_core.get("units_7d", 0),
                    "est_commission_7d_vnd": api_aff_core.get("est_commission_7d_vnd", 0),
                    "est_commission_7d_formatted": api_aff_core.get("est_commission_7d_formatted") or "0₫",
                    "refund_7d_vnd": api_aff_core.get("refund_7d_vnd", 0),
                    "refund_7d_formatted": api_aff_core.get("refund_7d_formatted") or "0₫",
                    "products_with_sales_7d": api_aff_core.get("products_with_sales_7d", 0),
                    "unread_creator_chats": int(api_aff_unread_chats or 0),
                    "homepage_sample_pending_badge": int(m_pending_aff.group(1)) if m_pending_aff else None,
                }
            except Exception as exc:
                out["errors"].append(f"aff_home_scrape: {exc}")

            # 3) Seller Center Homepage (Read-Only)
            try:
                _safe_goto(SELLER_HOME_URL, wait_s=5.5)
                home_body = page.inner_text("body")
                sh = parse_seller_home_health(home_body)
                if api_buyer_unread_msgs is not None:
                    sh["unread_buyer_messages"] = api_buyer_unread_msgs
                out["shop_health"] = sh
            except Exception as exc:
                out["errors"].append(f"seller_home_scrape: {exc}")

            # 4) Orders Page (Read-Only)
            try:
                _safe_goto(ORDER_URL, wait_s=6.0)
                order_body = page.inner_text("body")
                out["orders_health"] = parse_orders_health(order_body)
            except Exception as exc:
                out["errors"].append(f"orders_scrape: {exc}")

            # 5) Shop Experience Score (Read-Only, gets live shop rating X.X / 5)
            try:
                _safe_goto(EXPERIENCE_SCORE_URL, wait_s=5.0)
                exp_body = ""
                for _ in range(14):
                    exp_body = page.inner_text("body")
                    if "/ 5" in exp_body or "商品满意度" in exp_body or "30 天商责取消率" in exp_body:
                        break
                    time.sleep(0.8)
                out["experience_score"] = parse_experience_score_page(exp_body)
            except Exception as exc:
                out["errors"].append(f"experience_score_scrape: {exc}")

            out["ok"] = True
            return out
        finally:
            try:
                page.close()
            except Exception:
                pass


def run_funnel_and_health(
    read_live: bool = True,
    cdp_port: int = 9223,
    funnel_out_path: Path = FUNNEL_STATE_OUT,
    health_out_path: Path = HEALTH_ALERTS_OUT,
    today: date | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run the complete WF14 affiliate funnel + shop health guard + promo calendar pipeline."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    local_sources = load_local_affiliate_sources()

    mode = "offline"
    scrape: dict[str, Any] = {"ok": False}
    if read_live:
        scrape = _scrape_live_cdp(cdp_port=cdp_port)
        if scrape.get("ok"):
            mode = "live_cdp_readonly"
        else:
            mode = "offline_fallback"

    if mode == "live_cdp_readonly":
        sample_tabs = scrape.get("sample_tabs") or {}
        pending_requests = scrape.get("pending_requests") or []
        affiliate_7d = scrape.get("affiliate_7d") or {}
        sh = scrape.get("shop_health") or {}
        oh = scrape.get("orders_health") or {}
        exp = scrape.get("experience_score") or {}
    else:
        # Clean offline fallback using local WF6 state / previously saved snapshot if present
        wf6_st = local_sources.get("wf6_state") or {}
        sample_tabs = {
            "待审核": int(wf6_st.get("sample_pending_count") or 0),
            "待发货": 0,
            "已发货": 0,
            "处理中": len(local_sources.get("wf6_nudged") or {}),
            "已完成": 0,
            "已取消": 0,
        }
        pending_requests = []
        affiliate_7d = {
            "gmv_7d_vnd": 0,
            "gmv_7d_formatted": "0₫",
            "units_7d": 0,
            "est_commission_7d_vnd": 0,
            "est_commission_7d_formatted": "0₫",
            "refund_7d_vnd": 0,
            "refund_7d_formatted": "0₫",
            "unread_creator_chats": 0,
        }
        sh = {
            "to_ship_count": None,
            "pending_returns_count": None,
            "bad_reviews_count": None,
            "unread_buyer_messages": None,
            "shop_health_status": "unknown_offline",
            "seller_fault_cancel_rate_pct": None,
            "shop_rating": None,
        }
        oh = {
            "ship_within_24h_count": None,
            "prep_overdue_count": None,
            "unshipped_next_day_or_20h_count": 0,
        }
        exp = {}

    funnel_core = compute_affiliate_funnel(
        local_sources=local_sources,
        sample_tabs=sample_tabs,
        affiliate_7d=affiliate_7d,
        pending_requests=pending_requests,
    )
    funnel_payload: dict[str, Any] = {
        "schema_version": "1.0",
        "shop_id": SHOP_ID,
        "shop_name": SHOP_NAME,
        "mode": mode,
        "updated_at": now_str,
        "cdp_error": None if mode != "offline_fallback" else scrape.get("error"),
        "scrape_warnings": scrape.get("errors") or [],
        **funnel_core,
    }

    prev_health = _read_json(health_out_path, {})
    prev_m = (prev_health.get("metrics") or {}) if isinstance(prev_health, dict) else {}

    def _pick(*vals):
        for v in vals:
            if v is not None:
                return v
        return None

    combined_health_metrics: dict[str, Any] = {
        "to_ship_count": _pick(sh.get("to_ship_count"), oh.get("to_ship_orders_found"), prev_m.get("to_ship_count")),
        "ship_within_24h_count": oh.get("ship_within_24h_count"),
        "auto_cancel_24h_count": oh.get("auto_cancel_24h_count"),
        "next_day_order_rows": oh.get("next_day_order_rows"),
        "unshipped_over_20h_count": oh.get("unshipped_over_20h_count"),
        "unshipped_next_day_or_20h_count": oh.get("unshipped_next_day_or_20h_count"),
        "prep_overdue_count": oh.get("prep_overdue_count"),
        "pending_returns_count": _pick(sh.get("pending_returns_count"), prev_m.get("pending_returns_count")),
        "return_refund_requested_count": oh.get("return_refund_requested_count"),
        "logistics_issues_count": oh.get("logistics_issues_count"),
        "bad_reviews_count": _pick(sh.get("bad_reviews_count"), prev_m.get("bad_reviews_count")),
        "unread_buyer_messages": _pick(sh.get("unread_buyer_messages"), prev_m.get("unread_buyer_messages")),
        "shop_health_status": _pick(sh.get("shop_health_status"), prev_m.get("shop_health_status")),
        "seller_fault_cancel_rate_pct": _pick(sh.get("seller_fault_cancel_rate_pct"), exp.get("seller_fault_cancel_30d_pct"), prev_m.get("seller_fault_cancel_rate_pct")),
        "seller_fault_cancel_30d_pct": _pick(exp.get("seller_fault_cancel_30d_pct"), prev_m.get("seller_fault_cancel_30d_pct")),
        "shop_rating": _pick(exp.get("shop_rating"), sh.get("shop_rating"), prev_m.get("shop_rating")),
        "product_satisfaction_score": _pick(exp.get("product_satisfaction_score"), prev_m.get("product_satisfaction_score")),
        "fulfillment_score": _pick(exp.get("fulfillment_score"), prev_m.get("fulfillment_score")),
        "customer_service_score": _pick(exp.get("customer_service_score"), prev_m.get("customer_service_score")),
        "response_rate_12h_pct": _pick(exp.get("response_rate_12h_pct"), prev_m.get("response_rate_12h_pct")),
        "fast_dispatch_rate_30d_pct": _pick(exp.get("fast_dispatch_rate_30d_pct"), prev_m.get("fast_dispatch_rate_30d_pct")),
        "bad_review_rate_60d_pct": _pick(exp.get("bad_review_rate_60d_pct"), prev_m.get("bad_review_rate_60d_pct")),
        "low_stock_count": _pick(sh.get("low_stock_count"), prev_m.get("low_stock_count")),
        "rejected_products_count": _pick(sh.get("rejected_products_count"), prev_m.get("rejected_products_count")),
        "shop_7d_gmv_vnd": _pick(sh.get("shop_7d_gmv_vnd"), prev_m.get("shop_7d_gmv_vnd")),
        "shop_7d_customers": _pick(sh.get("shop_7d_customers"), prev_m.get("shop_7d_customers")),
        "shop_7d_sku_orders": _pick(sh.get("shop_7d_sku_orders"), prev_m.get("shop_7d_sku_orders")),
    }

    alert_eval = evaluate_health_alerts(combined_health_metrics)
    promo_cal = build_promo_calendar(today=today)

    health_payload: dict[str, Any] = {
        "schema_version": "1.0",
        "shop_id": SHOP_ID,
        "shop_name": SHOP_NAME,
        "mode": mode,
        "updated_at": now_str,
        "cdp_error": None if mode != "offline_fallback" else scrape.get("error"),
        "scrape_warnings": scrape.get("errors") or [],
        "thresholds": THRESHOLDS,
        "metrics": combined_health_metrics,
        "health_guard": alert_eval,
        "promo_calendar": promo_cal,
    }

    _save_json_atomic(funnel_out_path, funnel_payload)
    _save_json_atomic(health_out_path, health_payload)
    return funnel_payload, health_payload


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="WF14: 6-Stage Affiliate Funnel, Shop Health Guard & VN Promo Calendar (Read-Only)"
    )
    mode_grp = ap.add_mutually_exclusive_group()
    mode_grp.add_argument(
        "--read-live",
        action="store_true",
        default=True,
        help="Read-only live CDP 9223 scrape with offline fallback (default)",
    )
    mode_grp.add_argument(
        "--offline",
        action="store_true",
        help="Offline mode: read local JSON ledgers only without connecting to Chrome CDP",
    )
    ap.add_argument("--cdp-port", type=int, default=9223, help="Chrome CDP port (default 9223)")
    args = ap.parse_args(argv)

    read_live = not args.offline
    funnel, health = run_funnel_and_health(read_live=read_live, cdp_port=args.cdp_port)

    summary = {
        "mode": funnel["mode"],
        "updated_at": funnel["updated_at"],
        "funnel_stages": funnel["stages"],
        "sample_tabs": funnel["sample_tabs"],
        "affiliate_7d": funnel["affiliate_7d"],
        "pending_recommendations": {
            "total": funnel["pending_sample_requests"]["total"],
            "approve": funnel["pending_sample_requests"]["recommend_approve_count"],
            "reject": funnel["pending_sample_requests"]["recommend_reject_count"],
        },
        "creator_segments_counts": {k: v["count"] for k, v in funnel["creator_segments"].items()},
        "health_guard_status": health["health_guard"]["overall_status"],
        "health_alerts": health["health_guard"]["alerts"],
        "promo_calendar_countdown": [
            {"id": p["id"], "event_date": p["event_date"], "days_until_event": p["days_until_event"], "status": p["status"]}
            for p in health["promo_calendar"]
        ],
        "outputs": {
            "affiliate_funnel_state": str(FUNNEL_STATE_OUT),
            "shop_health_alerts": str(HEALTH_ALERTS_OUT),
        },
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
