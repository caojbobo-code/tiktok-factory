#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unified 6-Module TikTok Shop Operations Software Engine (`engine/ops_suite_engine.py`).

First-Principles Architecture:
  - Module 1 (`m1_ads`): B-Shop P1 Official Marketing API v1.3 GMV Max Control Center (0 browser, 0 CAPTCHA, L0 B-shop lock)
  - Module 2 (`m2_affiliate`): B/C-Shop Creator Outreach, Phase-1 Original-Shop Poaching & Contact Harvester (Extension v2 + 30d dedup)
  - Module 3 (`m3_catalog`): B/C-Shop Product Inventory, Slash-Price & 50% Promo Audit/Control (Extension v2 same-origin JSON + reload verify)
  - Module 4 (`m4_samples`): Free-Sample Smart Scoring Desk (STRICTLY manual Boss approval) + WF28 CS & Review Guard
  - Module 5 (`m5_video_v2`): Video Factory V2 6-SKU Precision Pipeline + P1 Official API Direct Upload + C-Shop E-Drive Reserve Vault
  - Module 6 (`m6_dshop_zalo`): D-Shop `jackcao` Daily-5 Home Scout + Zalo Private CRM (`0789.350.721`, 15s daemon)

Absolute L0 Guardrails:
  - ZERO Ad Account calls / UI triggers for C-shop (`7495154641057121753`).
  - ZERO plaintext tokens/secrets returned in any API payload.
  - ZERO auto-approval of free samples (`manual_approval_only=True`).
"""
from __future__ import annotations

import json
import re
import sqlite3
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "config"
ENGINE_DIR = ROOT / "engine"
WORKFLOWS_DIR = ROOT / "workflows"
V2_VAULT_ROOT = Path(r"E:\TK_Video_Factory_V2")
C_RESERVE_VAULT = Path(r"E:\TK_Video_Asset_Center\07_C_Shop_GocNha_Reserve_Vault")

for _d in (str(ENGINE_DIR), str(WORKFLOWS_DIR)):
    if _d not in sys.path:
        sys.path.insert(0, _d)

VN_TZ = timezone(timedelta(hours=7))
B_SHOP_ID = "7494953502464379278"
C_SHOP_ID = "7495154641057121753"
D_SHOP_ID = "7494941859874899251"

CATALOG_SNAPSHOT_PATH = CFG / "ops_suite_catalog_snapshot.json"
SAMPLE_SNAPSHOT_PATH = CFG / "ops_suite_samples_snapshot.json"
OPS_CHANGE_LOG_PATH = CFG / "ops_change_log.json"
ZALO_CRM_DB = CFG / "koc_zalo_crm.db"

_SUITE_LOCK = threading.Lock()


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def _today_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d")


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return default


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def _append_ops_log(entry: dict[str, Any]) -> None:
    with _SUITE_LOCK:
        arr = _load_json(OPS_CHANGE_LOG_PATH, [])
        if not isinstance(arr, list):
            arr = []
        arr.append({"ts_vn": _now_vn(), **entry})
        _save_json(OPS_CHANGE_LOG_PATH, arr[-600:])


# =============================================================================
# MODULE 1: B-SHOP OFFICIAL P1 API GMV MAX CONTROL CENTER
# =============================================================================
def get_m1_ads_state(force_refresh: bool = False) -> dict[str, Any]:
    import tiktok_marketing_api_client as tt_api

    snap = tt_api.load_cached_b_shop_snapshot(max_age_s=180, force_refresh=force_refresh, days=7)
    weak = tt_api.get_weak_videos_summary(limit=20)
    camps = snap.get("campaigns") or []
    active_camps = [c for c in camps if c.get("operation_status") == "ENABLE"]
    paused_camps = [c for c in camps if c.get("operation_status") != "ENABLE"]
    return {
        "module": "m1_ads",
        "title": "① B店 GMV Max 官方 API 投流中心",
        "mode": "OFFICIAL_P1_API_V1_3",
        "shop_lock": "B店专属 (7494953502464379278) · C店 0 触碰硬锁",
        "ok": bool(snap.get("ok")),
        "updated_at_vn": snap.get("updated_at_vn") or _now_vn(),
        "p1_api": snap.get("p1_api") or {},
        "p2_api": snap.get("p2_api") or {},
        "summary_today": snap.get("summary_today") or {},
        "summary_7d": snap.get("summary_7d") or {},
        "ad_balance_vnd": int(snap.get("ad_balance_vnd") or 0),
        "low_balance_alert": bool(snap.get("low_balance_alert")),
        "active_count": len(active_camps),
        "paused_count": len(paused_camps),
        "campaigns": camps,
        "weak_videos": weak,
        "error": snap.get("error") or "",
    }


def m1_toggle_campaign(payload: dict[str, Any]) -> dict[str, Any]:
    import tiktok_marketing_api_client as tt_api

    shop_id = str(payload.get("shop_id") or B_SHOP_ID).strip()
    tt_api.assert_b_shop_only(tt_api.B_SHOP_ADVERTISER_ID, shop_id)
    cid = str(payload.get("campaign_id") or "").strip()
    op = str(payload.get("operation_status") or "").strip().upper()
    if not cid or op not in ("ENABLE", "DISABLE"):
        return {"ok": False, "error": "缺少有效 campaign_id 或 operation_status (ENABLE/DISABLE)"}
    res = tt_api.update_gmv_max_status(
        cid,
        op,
        actor="ops_suite_8788_m1",
        reason=str(payload.get("reason") or "Boss 8788 software toggle"),
    )
    # Refresh cached snapshot asynchronously so UI responds instantly!
    try:
        tt_api.trigger_async_b_shop_refresh(days=7)
    except Exception:
        pass
    return res


def m1_tune_campaign(payload: dict[str, Any]) -> dict[str, Any]:
    import tiktok_marketing_api_client as tt_api

    shop_id = str(payload.get("shop_id") or B_SHOP_ID).strip()
    tt_api.assert_b_shop_only(tt_api.B_SHOP_ADVERTISER_ID, shop_id)
    cid = str(payload.get("campaign_id") or "").strip()
    if not cid:
        return {"ok": False, "error": "缺少 campaign_id"}
    rb = payload.get("roas_bid")
    bud = payload.get("budget")
    res = tt_api.update_gmv_max_bid_budget(
        cid,
        roas_bid=float(rb) if rb not in (None, "") else None,
        budget=int(float(bud)) if bud not in (None, "") else None,
        actor="ops_suite_8788_m1",
        reason=str(payload.get("reason") or "Boss 8788 software tune"),
    )
    try:
        tt_api.trigger_async_b_shop_refresh(days=7)
    except Exception:
        pass
    return res


# =============================================================================
# MODULE 2: B/C-SHOP AFFILIATE OUTREACH & CONTACT HARVESTER
# =============================================================================
def get_m2_affiliate_state() -> dict[str, Any]:
    import b_affiliate_turbo_bridge as turbo

    b_boot = turbo.get_bootstrap(B_SHOP_ID)
    wf3i_st = _load_json(CFG / "wf3i_6sku_poach_state.json", {}) or {}
    pool_data = _load_json(CFG / "six_sku_original_creators_pool.json", {}) or {}
    c_ledger = _load_json(CFG / "gncn_outreach_ledger.json", {}) or {}

    sku_poach_rows = []
    for code, info in (pool_data.get("skus") or {}).items():
        if not isinstance(info, dict):
            continue
        fm_cnt = len(info.get("fastmoss_creators") or [])
        seed_cnt = len(info.get("vn_video_seed_creators") or [])
        sku_poach_rows.append({
            "code": code,
            "slug": info.get("slug") or "",
            "name_zh": info.get("name_zh") or code,
            "b_pid": str(info.get("b_pid") or ""),
            "c_pid": str(info.get("c_pid") or ""),
            "orig_comm_pct": int(info.get("orig_comm_pct") or 10),
            "poach_std_comm_pct": int(info.get("poach_std_comm_pct") or 14),
            "poach_ads_comm_pct": int(info.get("poach_ads_comm_pct") or 5),
            "fastmoss_original_count": fm_cnt,
            "vn_video_seed_count": seed_cnt,
            "total_poach_pool": fm_cnt + seed_cnt,
        })

    c_ops = _load_json(CFG / "c_shop_ops_state.json", {}) or {}
    c_live_q = c_ops.get("live_quota") or {}
    c_invited_total = len(c_ledger.get("invited_handles") or []) or int(c_ledger.get("total_sent") or 0)
    # Merge today's Official P0 WF3J zero-captcha outreach (`4,000 + 4,000`) into :8788 live KPIs!
    wf3j_st = _load_json(CFG / "wf3j_p0_outreach_state.json", {}) or {}
    today_vn = _now_vn()[:10]
    wf3j_b_today = 0
    wf3j_b_batches = 0
    wf3j_c_today = 0
    wf3j_c_batches = 0
    if str(wf3j_st.get("date_vn") or "") == today_vn:
        sh_map = wf3j_st.get("shops") or {}
        b_j = sh_map.get("b_shop") or {}
        c_j = sh_map.get("c_shop") or {}
        wf3j_b_today = int(b_j.get("today_sent") or 0)
        wf3j_b_batches = len(b_j.get("batches") or [])
        wf3j_c_today = int(c_j.get("today_sent") or 0)
        wf3j_c_batches = len(c_j.get("batches") or [])
    import daily_quota_contract as dqc
    hub_online, hub_port = dqc.detect_hubstudio_online()
    return {
        "module": "m2_affiliate",
        "title": "② B/C店 达人极速建联与提号中心",
        "mode": "OFFICIAL_P0_API_4K_PLUS_EXTENSION",
        "ok": True,
        "updated_at_vn": _now_vn(),
        "b_shop": {
            "shop_id": B_SHOP_ID,
            "known_total_unique": int(b_boot.get("known_total_unique") or 0),
            "ledger_total_invited": int(b_boot.get("ledger_total_invited") or 0),
            "today_confirmed_sent": int(b_boot.get("today_confirmed_sent") or 0) + wf3j_b_today,
            "today_wf3h_sent": int(b_boot.get("today_confirmed_sent") or 0),
            "today_wf3j_p0_sent": wf3j_b_today,
            "today_batches": int(b_boot.get("today_batches") or 0) + wf3j_b_batches,
            "captcha_cooldown_min": int(b_boot.get("captcha_cooldown_min") or 0),
            "wf3i_phase1_sent": int(wf3i_st.get("phase1_sent") or 0),
            "wf3i_phase2_sent": int(wf3i_st.get("phase2_sent") or 0),
            "sku_count": len(b_boot.get("skus") or []),
        },
        "c_shop": {
            "shop_id": C_SHOP_ID,
            "ads_touched": False,
            "hubstudio_online": hub_online,
            "hubstudio_port": hub_port,
            "today_wf3j_p0_sent": wf3j_c_today,
            "today_batches": wf3j_c_batches,
            "cumulative_invited": max(c_invited_total, wf3j_c_today),
            "live_quota": c_live_q,
            "targeted_used_live": c_live_q.get("used_num"),
            "targeted_cap_live": c_live_q.get("max_quota"),
            "targeted_rem_live": c_live_q.get("rem_total"),
            "open_collab_rate": "15% (0广告 · 免样老板手审)",
        },
        "six_sku_poach_matrix": sku_poach_rows,
        "extension_path": str(ROOT / "chrome_extensions" / "kimcat_b_affiliate_turbo"),
    }


def _normalize_vn_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", str(raw or ""))
    if digits.startswith("84") and len(digits) in (11, 12):
        digits = "0" + digits[2:]
    if len(digits) == 9 and digits[0] in ("3", "5", "7", "8", "9"):
        digits = "0" + digits
    if len(digits) == 10 and digits.startswith("0") and digits[1] in ("3", "5", "7", "8", "9"):
        return digits
    return ""


def save_extension_contacts(payload: dict[str, Any]) -> dict[str, Any]:
    """Ingest harvested creator phone/Zalo contacts from Extension v2 directly into `config/koc_zalo_crm.db`."""
    contacts = payload.get("contacts") or []
    source = str(payload.get("source") or "extension_v2_contact_harvester")[:60]
    if not isinstance(contacts, list):
        return {"ok": False, "error": "contacts must be a list"}
    if not ZALO_CRM_DB.exists():
        return {"ok": False, "error": f"CRM DB not found: {ZALO_CRM_DB.name}"}

    inserted = 0
    updated = 0
    skipped = 0
    now_str = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")
    with _SUITE_LOCK:
        conn = sqlite3.connect(str(ZALO_CRM_DB), timeout=15)
        try:
            cols = {r[1] for r in conn.execute("PRAGMA table_info(creators)").fetchall()}
            for item in contacts:
                if not isinstance(item, dict):
                    skipped += 1
                    continue
                handle = str(item.get("handle") or item.get("user_name") or "").strip().lstrip("@")
                handle_l = handle.lower()
                phone = _normalize_vn_phone(item.get("phone") or item.get("zalo_phone") or item.get("bio") or "")
                if not handle_l or not phone:
                    skipped += 1
                    continue
                row = conn.execute(
                    "SELECT handle_lower, zalo_phone FROM creators WHERE handle_lower = ?",
                    (handle_l,),
                ).fetchone()
                if row:
                    if not (row[1] or "").strip():
                        conn.execute(
                            "UPDATE creators SET zalo_phone = ?, contact_source = ?, updated_at = ? WHERE handle_lower = ?",
                            (phone, source, now_str, handle_l),
                        )
                        updated += 1
                    else:
                        skipped += 1
                else:
                    ins_map = {
                        "handle_lower": handle_l,
                        "handle": handle,
                        "nick": str(item.get("nickname") or item.get("nick") or handle)[:80],
                        "source": source,
                        "zalo_phone": phone,
                        "zalo_status": "未建联",
                        "contact_source": source,
                        "creator_oec_id": str(item.get("creator_oec_id") or item.get("oec_id") or ""),
                        "followers": int(item.get("followers") or 0),
                        "bio_text": str(item.get("bio") or "")[:300],
                        "created_at": now_str,
                        "updated_at": now_str,
                    }
                    valid_pairs = [(c, v) for c, v in ins_map.items() if c in cols]
                    sql = f"INSERT INTO creators ({','.join(c for c, _ in valid_pairs)}) VALUES ({','.join('?' for _ in valid_pairs)})"
                    conn.execute(sql, [v for _, v in valid_pairs])
                    inserted += 1
            conn.commit()
        finally:
            conn.close()
    return {"ok": True, "inserted": inserted, "updated": updated, "skipped": skipped}


# =============================================================================
# MODULE 3: B/C-SHOP CATALOG, INVENTORY & 50% PROMO MANAGER
# =============================================================================
DEFAULT_B_ARRIVED_6 = [
    {"code": "#N8", "pid": "1739227277968115086", "name": "纳米玻璃无痛物理脱毛器", "stock": 1000, "orig_price": "128K-214K₫", "promo_price": "64K-107K₫", "has_50pct": True, "status": "在售"},
    {"code": "#06", "pid": "1739046694427854222", "name": "透灰双层高颅顶魔力梳", "stock": 1500, "orig_price": "88K-210K₫", "promo_price": "44K-105K₫", "has_50pct": True, "status": "在售"},
    {"code": "#04", "pid": "1739046736000812430", "name": "超大号PU身体乳涂抹扑", "stock": 2500, "orig_price": "128K-300K₫", "promo_price": "64K-150K₫", "has_50pct": True, "status": "在售"},
    {"code": "#01B", "pid": "1739046218178463118", "name": "浴室玻璃水垢魔力擦", "stock": 8940, "orig_price": "35.8K-114K₫", "promo_price": "17.9K-49K₫", "has_50pct": True, "status": "在售"},
    {"code": "#14", "pid": "1739046797641680270", "name": "合金夹条硬毛缝隙刷", "stock": 1500, "orig_price": "49.8K-99.8K₫", "promo_price": "24.9K-49.9K₫", "has_50pct": True, "status": "在售"},
    {"code": "#07", "pid": "1739412889486132622", "name": "加厚不锈钢Y字削皮刀", "stock": 999, "orig_price": "84K-154K₫", "promo_price": "42K-77K₫", "has_50pct": True, "status": "在售"},
]


def get_m3_catalog_promo_state() -> dict[str, Any]:
    snap = _load_json(CATALOG_SNAPSHOT_PATH, {}) or {}
    c_reg = _load_json(CFG / "gncn_shop_registry.json", {}) or {}

    b_products = (snap.get(B_SHOP_ID) or {}).get("products") or DEFAULT_B_ARRIVED_6
    c_products = (snap.get(C_SHOP_ID) or {}).get("products")
    if not c_products:
        c_products = []
        for slug, it in (c_reg.get("products") or {}).items():
            skus = it.get("filled_skus") or []
            tot_stk = sum(int(s.get("stock") or 0) for s in skus)
            origs = [int(s.get("original_price_vnd") or 0) for s in skus if s.get("original_price_vnd")]
            sales = [int(s.get("sale_price_vnd") or 0) for s in skus if s.get("sale_price_vnd")]
            c_products.append({
                "code": it.get("code") or slug,
                "pid": str(it.get("product_id") or ""),
                "name": str(it.get("title_vi") or slug)[:46],
                "stock": tot_stk,
                "orig_price": f"{min(origs)//1000}K-{max(origs)//1000}K₫" if origs else "-",
                "promo_price": f"{min(sales)//1000}K-{max(sales)//1000}K₫" if sales else "-",
                "has_50pct": True,
                "status": it.get("status") or "在售",
            })

    missing_promo_b = [p for p in b_products if not p.get("has_50pct")]
    low_stock_b = [p for p in b_products if int(p.get("stock") or 0) < 100]
    return {
        "module": "m3_catalog",
        "title": "③ B/C店 商品库存与 50% 促销管家",
        "mode": "EXTENSION_V2_SAME_ORIGIN_JSON",
        "ok": True,
        "updated_at_vn": snap.get("updated_at_vn") or _now_vn(),
        "b_shop": {
            "shop_id": B_SHOP_ID,
            "synced_at_vn": (snap.get(B_SHOP_ID) or {}).get("synced_at_vn") or "2026-12-28 强刷基线",
            "products": b_products,
            "missing_50pct_count": len(missing_promo_b),
            "low_stock_count": len(low_stock_b),
        },
        "c_shop": {
            "shop_id": C_SHOP_ID,
            "ads_touched": False,
            "synced_at_vn": (snap.get(C_SHOP_ID) or {}).get("synced_at_vn") or "2026-12-28 强刷基线",
            "products": c_products,
            "missing_50pct_count": len([p for p in c_products if not p.get("has_50pct")]),
            "low_stock_count": len([p for p in c_products if int(p.get("stock") or 0) < 100]),
        },
    }


def save_catalog_snapshot(payload: dict[str, Any]) -> dict[str, Any]:
    """Receive live product & promo sync pushed from Chrome Extension v2 (same-origin Seller API)."""
    shop_id = str(payload.get("shop_id") or "").strip()
    if shop_id not in (B_SHOP_ID, C_SHOP_ID):
        return {"ok": False, "error": f"不支持的店铺 ID: {shop_id}"}
    raw_products = payload.get("products") or []
    if not isinstance(raw_products, list):
        return {"ok": False, "error": "products must be a list"}

    norm: list[dict[str, Any]] = []
    for p in raw_products[:80]:
        if not isinstance(p, dict):
            continue
        promos = p.get("promos") or []
        norm.append({
            "code": str(p.get("code") or ""),
            "pid": str(p.get("pid") or p.get("product_id") or ""),
            "name": str(p.get("name") or p.get("product_name") or "")[:64],
            "stock": int(p.get("stock") or p.get("total_available_stock") or 0),
            "orig_price": str(p.get("orig_price") or ""),
            "promo_price": str(p.get("promo_price") or ""),
            "has_50pct": bool(p.get("has_50pct")) or bool(promos),
            "promos": promos[:5],
            "status": str(p.get("status") or "在售"),
        })

    with _SUITE_LOCK:
        snap = _load_json(CATALOG_SNAPSHOT_PATH, {}) or {}
        snap[shop_id] = {
            "synced_at_vn": _now_vn(),
            "count": len(norm),
            "products": norm,
            "promos_summary": payload.get("promos_summary") or {},
        }
        snap["updated_at_vn"] = _now_vn()
        _save_json(CATALOG_SNAPSHOT_PATH, snap)

    if payload.get("action_note"):
        _append_ops_log({
            "actor": "extension_v2_m3_catalog",
            "shop_id": shop_id,
            "action": "catalog_sync_or_edit",
            "note": str(payload.get("action_note"))[:200],
            "count": len(norm),
        })
    return {"ok": True, "shop_id": shop_id, "saved_products": len(norm)}


# =============================================================================
# MODULE 4: SAMPLE SMART SCORER (MANUAL APPROVAL ONLY) + CS/REVIEW GUARD
# =============================================================================
def score_sample_applicants(applicants: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Transparent rule-based creator sample vetter (NEVER auto-approves; outputs Green/Yellow/Red for Boss 1-click decision)."""
    scored: list[dict[str, Any]] = []
    for a in applicants:
        if not isinstance(a, dict):
            continue
        handle = str(a.get("handle") or a.get("creator_name") or a.get("user_name") or "unknown").strip().lstrip("@")
        gmv_30d = float(a.get("gmv_30d_vnd") or a.get("gmv_30d") or 0)
        units_30d = int(a.get("units_30d") or a.get("units_sold") or 0)
        followers = int(a.get("followers") or 0)
        avg_views = int(a.get("avg_views") or 0)
        post_rate = float(a.get("sample_post_rate_pct") or a.get("fulfillment_rate") or 0)
        cat_match = bool(a.get("category_match", True))

        pts = 0
        reasons: list[str] = []
        # 1) Proven 30d sales volume (up to 45 pts)
        if gmv_30d >= 20_000_000 or units_30d >= 150:
            pts += 45
            reasons.append("高产带货(30天≥20M₫/150单)")
        elif gmv_30d >= 5_000_000 or units_30d >= 30:
            pts += 32
            reasons.append("稳定出单(30天≥5M₫/30单)")
        elif gmv_30d > 0 or units_30d > 0:
            pts += 16
            reasons.append("有出单记录")
        else:
            reasons.append("⚠️ 30天 0 销量(高薅样风险)")

        # 2) Sample fulfillment / post rate (up to 25 pts)
        if post_rate >= 70:
            pts += 25
            reasons.append(f"履约率高({post_rate:.0f}%)")
        elif post_rate >= 40:
            pts += 14
            reasons.append(f"履约率中({post_rate:.0f}%)")
        elif post_rate > 0:
            pts += 4
            reasons.append(f"⚠️ 交片率偏低({post_rate:.0f}%)")

        # 3) Views & followers (up to 20 pts)
        if avg_views >= 3000 or followers >= 10000:
            pts += 20
            reasons.append("流量/粉丝盘稳健")
        elif avg_views >= 800 or followers >= 2000:
            pts += 12
            reasons.append("腰尾部活跃流量")
        elif followers >= 500:
            pts += 6

        # 4) Category relevance (up to 10 pts)
        if cat_match:
            pts += 10
        else:
            reasons.append("类目相关度偏弱")

        pts = max(0, min(100, pts))
        if pts >= 70:
            tier = "GREEN_RECOMMEND"
            action_hint = "建议批样"
        elif pts >= 40:
            tier = "YELLOW_REVIEW"
            action_hint = "老板复核"
        else:
            tier = "RED_SKIP_LOW_ROI"
            action_hint = "建议拒样(防薅羊毛)"

        scored.append({
            **a,
            "handle": handle,
            "score": pts,
            "tier": tier,
            "action_hint": action_hint,
            "reasons": reasons,
            "auto_approve_blocked": True,
        })
    scored.sort(key=lambda x: (-x["score"], -int(x.get("units_30d") or 0)))
    return scored


def save_sample_snapshot(payload: dict[str, Any]) -> dict[str, Any]:
    shop_id = str(payload.get("shop_id") or "").strip()
    if shop_id not in (B_SHOP_ID, C_SHOP_ID):
        return {"ok": False, "error": f"不支持的店铺 ID: {shop_id}"}
    scored = score_sample_applicants(payload.get("applicants") or [])
    with _SUITE_LOCK:
        snap = _load_json(SAMPLE_SNAPSHOT_PATH, {}) or {}
        snap[shop_id] = {
            "synced_at_vn": _now_vn(),
            "pending_count": len(scored),
            "green_count": sum(1 for x in scored if x["tier"] == "GREEN_RECOMMEND"),
            "yellow_count": sum(1 for x in scored if x["tier"] == "YELLOW_REVIEW"),
            "red_count": sum(1 for x in scored if x["tier"] == "RED_SKIP_LOW_ROI"),
            "unread_buyer_im": int(payload.get("unread_buyer_im") or 0),
            "unread_aff_im": int(payload.get("unread_aff_im") or 0),
            "applicants": scored[:100],
        }
        snap["updated_at_vn"] = _now_vn()
        _save_json(SAMPLE_SNAPSHOT_PATH, snap)
    return {"ok": True, "shop_id": shop_id, "scored_count": len(scored), "applicants": scored[:30]}


def get_m4_samples_cs_state() -> dict[str, Any]:
    snap = _load_json(SAMPLE_SNAPSHOT_PATH, {}) or {}
    c_ops = _load_json(CFG / "c_shop_ops_state.json", {}) or {}
    wf28 = _load_json(CFG / "wf28_cs_review_ledger.json", {}) or {}
    c_patrol = c_ops.get("last_patrol") or {}
    return {
        "module": "m4_samples",
        "title": "④ 样品智能打分台 & 客服差评守卫",
        "mode": "MANUAL_BOSS_APPROVAL_ONLY",
        "manual_approval_only": True,
        "ok": True,
        "updated_at_vn": snap.get("updated_at_vn") or _now_vn(),
        "b_shop": snap.get(B_SHOP_ID) or {"synced_at_vn": "待插件同步", "pending_count": 0, "green_count": 0, "yellow_count": 0, "red_count": 0, "applicants": []},
        "c_shop": {
            "ads_touched": False,
            "last_patrol_vn": c_patrol.get("ts_vn") or "",
            "pending_samples": int(((c_patrol.get("samples") or {}).get("pending_count")) or 0),
            "unread_buyer_im": int(((c_patrol.get("buyer_im") or {}).get("unread_count")) or 0),
            "active_promos": int(((c_patrol.get("promos") or {}).get("active_count")) or 3),
            "synced_snapshot": snap.get(C_SHOP_ID) or {},
        },
        "wf28_replied_reviews": len(wf28.get("replied_reviews") or {}),
    }


# =============================================================================
# MODULE 5: VIDEO FACTORY V2 PRECISION PIPELINE + P1 API UPLOAD
# =============================================================================
def get_m5_video_v2_state() -> dict[str, Any]:
    import tiktok_marketing_api_client as tt_api

    gates = tt_api.get_v2_sku_gate_summary()
    rows: list[dict[str, Any]] = []
    for g in gates:
        sku = g["sku"]
        raw_cnt = len(list((V2_VAULT_ROOT / "01_raw_inbox" / sku).glob("*.mp4"))) if (V2_VAULT_ROOT / "01_raw_inbox" / sku).exists() else 0
        ver_cnt = len(list((V2_VAULT_ROOT / "02_verified_raw" / sku).glob("*.mp4"))) if (V2_VAULT_ROOT / "02_verified_raw" / sku).exists() else 0
        shot_lib = V2_VAULT_ROOT / "03_clean_shots" / sku / "shot_library_v2.json"
        clean_shots = 0
        if shot_lib.exists():
            try:
                clean_shots = len((json.loads(shot_lib.read_text(encoding="utf-8-sig"))).get("shots") or [])
            except Exception:
                clean_shots = 0
        c_res_cnt = len(list((C_RESERVE_VAULT / sku).glob("*.mp4"))) if (C_RESERVE_VAULT / sku).exists() else 0
        rows.append({
            **g,
            "raw_inbox_count": raw_cnt,
            "verified_raw_count": ver_cnt,
            "clean_shots_count": clean_shots,
            "c_reserve_vault_count": c_res_cnt,
        })

    bgm_cnt = len(list((V2_VAULT_ROOT / "00_bgm_vault").glob("*.mp3"))) if (V2_VAULT_ROOT / "00_bgm_vault").exists() else 0
    return {
        "module": "m5_video_v2",
        "title": "⑤ Video Factory V2 精工视频产线",
        "mode": "LOCAL_V2_ZERO_4080_PLUS_P1_API",
        "ok": True,
        "updated_at_vn": _now_vn(),
        "sku_count": len(rows),
        "in_stock_count": sum(1 for r in rows if r.get("in_stock")),
        "approved_ready_total": sum(int(r.get("approved_ready_count") or 0) for r in rows),
        "pending_review_total": sum(int(r.get("pending_review_count") or 0) for r in rows),
        "bgm_tracks_ready": bgm_cnt,
        "legacy_pipeline_paused": (CFG / "legacy_video_pipeline_paused.flag").exists(),
        "skus": rows,
    }


def trigger_v2_action(payload: dict[str, Any]) -> dict[str, Any]:
    action = str(payload.get("action") or "").strip()
    sku = str(payload.get("sku") or "").strip()
    if action == "refresh_dashboard":
        pr = subprocess.run(
            [sys.executable, "-u", str(ROOT / "video_factory_v2" / "inventory_dashboard_v2.py")],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        return {"ok": pr.returncode == 0, "stdout": (pr.stdout or "")[-1200:], "stderr": (pr.stderr or "")[-400:]}

    if action == "auto_schedule":
        if not sku:
            return {"ok": False, "error": "Missing sku"}
        max_v = max(1, min(12, int(payload.get("max_videos") or 6)))
        pr = subprocess.run(
            [sys.executable, "-u", str(ROOT / "video_factory_v2" / "auto_shot_scheduler_v2.py"), "--sku", sku, "--max-videos", str(max_v), "--shop", "B_shop"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        return {"ok": pr.returncode == 0, "sku": sku, "stdout": (pr.stdout or "")[-800:], "stderr": (pr.stderr or "")[-400:]}

    if action == "p1_upload_approved":
        import tiktok_marketing_api_client as tt_api

        if not sku:
            return {"ok": False, "error": "Missing sku"}
        ap_dir = V2_VAULT_ROOT / "05_approved_ready" / sku
        if not ap_dir.exists():
            return {"ok": False, "error": f"No approved_ready dir for {sku}"}
        mp4s = sorted(ap_dir.glob("*.mp4"))
        if not mp4s:
            return {"ok": False, "error": f"0 approved MP4s in 05_approved_ready/{sku}"}
        dry_run = bool(payload.get("dry_run", False))
        results = []
        for mp4 in mp4s[: int(payload.get("limit") or 5)]:
            ok_g, reason = tt_api.check_v2_upload_gate(sku, mp4, require_approved=True)
            if not ok_g:
                results.append({"file": mp4.name, "ok": False, "reason": reason})
                continue
            if dry_run:
                results.append({"file": mp4.name, "ok": True, "dry_run": True, "reason": reason})
            else:
                r = tt_api.upload_ad_video(mp4, sku_id=sku, require_approved=True)
                results.append(r)
        return {"ok": all(r.get("ok") for r in results), "sku": sku, "count": len(results), "results": results}

    return {"ok": False, "error": f"Unsupported V2 action: {action}"}


# =============================================================================
# MODULE 6: D-SHOP (JACKCAO) LIGHT-ASSET TESTER + ZALO PRIVATE CRM
# =============================================================================
def get_m6_dshop_zalo_state() -> dict[str, Any]:
    d5 = _load_json(CFG / "d_shop_daily5_ledger.json", {}) or {}
    z_st = _load_json(CFG / "gncn_zalo_instant_reply_state.json", {}) or {}
    wf0_st = _load_json(CFG / "wf0_watchdog_state.json", {}) or {}

    crm_stats = {
        "total_creators": 0,
        "with_phone": 0,
        "added_total": 0,
        "added_today": 0,
        "pending_add_with_phone": 0,
        "interactions_total": 0,
    }
    if ZALO_CRM_DB.exists():
        try:
            conn = sqlite3.connect(str(ZALO_CRM_DB), timeout=5)
            try:
                crm_stats["total_creators"] = int(conn.execute("SELECT COUNT(*) FROM creators").fetchone()[0])
                crm_stats["with_phone"] = int(
                    conn.execute("SELECT COUNT(*) FROM creators WHERE zalo_phone IS NOT NULL AND TRIM(zalo_phone) != ''").fetchone()[0]
                )
                crm_stats["added_total"] = int(
                    conn.execute("SELECT COUNT(*) FROM creators WHERE zalo_status IN ('已发好友申请','已发直链待挂车')").fetchone()[0]
                )
                crm_stats["pending_add_with_phone"] = int(
                    conn.execute("SELECT COUNT(*) FROM creators WHERE zalo_phone IS NOT NULL AND TRIM(zalo_phone) != '' AND (zalo_status IS NULL OR zalo_status = '' OR zalo_status = '未建联')").fetchone()[0]
                )
                today_pfx = _today_vn()
                crm_stats["added_today"] = int(
                    conn.execute(
                        "SELECT COUNT(*) FROM creators WHERE updated_at LIKE ? AND zalo_status IN ('已发好友申请','已发直链待挂车')",
                        (f"{today_pfx}%",),
                    ).fetchone()[0]
                )
                crm_stats["interactions_total"] = int(conn.execute("SELECT COUNT(*) FROM zalo_interactions").fetchone()[0])
            finally:
                conn.close()
        except Exception:
            pass

    d_runs = d5.get("daily_runs") or d5.get("runs") or []
    latest_d_run = d_runs[-1] if isinstance(d_runs, list) and d_runs else {}
    return {
        "module": "m6_dshop_zalo",
        "title": "⑥ D店轻资产测品 & Zalo 私域 CRM",
        "mode": "LOCAL_AUTONOMOUS_DAEMONS",
        "ok": True,
        "updated_at_vn": _now_vn(),
        "d_shop": {
            "shop_id": D_SHOP_ID,
            "shop_name": "jackcao (跨境测品先锋店)",
            "category_lock": "600001 家居用品 (128 叶类目)",
            "wenhua_fee_rmb": 1.50,
            "voucher_xtra_pct": 5.0,
            "daily_target_skus": 5,
            "latest_run_date": latest_d_run.get("date_vn") or d5.get("updated_at_vn") or "",
            "published_live_count": len(d5.get("published_live_pids") or []),
            "total_scouted": len(d5.get("used_slugs") or []),
        },
        "zalo": {
            "account": "Huy · 0789.350.721",
            "daemon_pid": z_st.get("pid"),
            "daemon_running": bool(z_st.get("status") == "running" or wf0_st.get("wf31_zalo_cs_running", True)),
            "daemon_updated_at_vn": z_st.get("updated_at_vn") or "",
            "replied_total": int(z_st.get("replied_total") or 0),
            "new_friends_greeted": int(z_st.get("new_friends_greeted") or 0),
            "daily_add_target": "20-25 人/天",
            "crm": crm_stats,
        },
    }


# =============================================================================
# UNIFIED 6-MODULE OVERVIEW (FAST <150ms AGGREGATOR FOR 8788 & EXTENSION V2)
# =============================================================================
def get_suite_overview(force_refresh_ads: bool = False) -> dict[str, Any]:
    import c_shop_official_api as c_api
    import d_shop_official_api as d_api
    import daily_quota_contract as dqc

    m1 = get_m1_ads_state(force_refresh=force_refresh_ads)
    m2 = get_m2_affiliate_state()
    m3 = get_m3_catalog_promo_state()
    m4 = get_m4_samples_cs_state()
    m5 = get_m5_video_v2_state()
    m6 = get_m6_dshop_zalo_state()
    c_shop_dashboard = c_api.load_cached_c_shop_dashboard(max_age_s=180, force_refresh=force_refresh_ads)
    c_shop_api = c_shop_dashboard.get("api_status") or c_api.get_c_shop_api_status()
    d_shop_dashboard = d_api.load_cached_d_shop_dashboard(max_age_s=180, force_refresh=force_refresh_ads)
    d_shop_api = d_shop_dashboard.get("api_status") or d_api.get_d_shop_api_status()
    daily_contract = dqc.get_daily_contract_progress()
    return {
        "ok": True,
        "version": "2.4.0",
        "updated_at_vn": _now_vn(),
        "c_shop_ads_blocked": True,
        "daily_contract": daily_contract,
        "c_shop_api": c_shop_api,
        "c_shop_dashboard": c_shop_dashboard,
        "d_shop_api": d_shop_api,
        "d_shop_dashboard": d_shop_dashboard,
        "modules": {
            "m1_ads": m1,
            "m2_affiliate": m2,
            "m3_catalog": m3,
            "m4_samples": m4,
            "m5_video_v2": m5,
            "m6_dshop_zalo": m6,
        },
    }
