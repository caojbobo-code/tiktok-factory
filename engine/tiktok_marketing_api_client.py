#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unified TikTok For Business Marketing API v1.3 Client — STRICTLY LOCKED TO B-SHOP ONLY.

L0 Safety Guardrails:
  1. Single-Shop Hard Lock: ONLY `Kim Cát Tâm Điện`
     (`advertiser_id="7711302844036775943"`, `store_id="7494953502464379278"`).
     Any attempt to target C-shop (`7495154641057121753`) or any other advertiser ID raises PermissionError!
  2. Zero Secret Leakage: Reads token from gitignored `config/tiktok_ads.json` (fallback `config/tiktok_api_secrets.json`),
     NEVER logs, prints, or returns raw tokens or app secrets in any snapshot/UI response.
  3. Read-Only Default: All dashboard/monitoring/funnel methods use pure HTTP GET endpoints.
     Video upload (`upload_ad_video`) strictly enforces Video Factory V2 double-gate (`in_stock=true` + visual-agent PASS)
     and NEVER mutates running campaign budgets, target ROI, or pause/enable state.
"""
from __future__ import annotations

import hashlib
import json
import mimetypes
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ADS_CONFIG_PATH = ROOT / "config" / "tiktok_ads.json"
SECRETS_CONFIG_PATH = ROOT / "config" / "tiktok_api_secrets.json"
BALANCE_ALERT_PATH = ROOT / "config" / "ad_balance_alert_state.json"
WF27_FUNNEL_CACHE = ROOT / "config" / "wf27_live_video_funnel_latest.json"
SNAPSHOT_CACHE_PATH = ROOT / "config" / "bshop_official_api_snapshot_latest.json"
V2_VAULT_ROOT = Path(r"E:\TK_Video_Factory_V2")

API_BASE = "https://business-api.tiktok.com/open_api/v1.3"
VN_TZ = timezone(timedelta(hours=7))

# L0 Hard Lock Constants (B-Shop ONLY!)
B_SHOP_NAME = "Kim Cát Tâm Điện"
B_SHOP_APP_ID = "7723521154090008584"
B_SHOP_APP_NAME = "KimCat B-Shop Ads v1.3"
B_SHOP_ADVERTISER_ID = "7711302844036775943"
B_SHOP_STORE_ID = "7494953502464379278"
C_SHOP_STORE_ID = "7495154641057121753"
P2_APP_ID = "7723231197987358738"
P2_APP_STATUS = "Production · In review"


def now_vn() -> datetime:
    return datetime.now(VN_TZ)


def assert_b_shop_only(advertiser_id: str | None = None, store_id: str | None = None) -> tuple[str, str]:
    """L0 Hard Lock: refuse any call targeting C-shop or any non-B-shop advertiser/store."""
    adv = str(advertiser_id or B_SHOP_ADVERTISER_ID).strip()
    sid = str(store_id or B_SHOP_STORE_ID).strip()
    if sid == C_SHOP_STORE_ID:
        raise PermissionError(f"L0 BLOCKED: C-shop store_id={sid} is STRICTLY FORBIDDEN from any Ads/Marketing API call!")
    if adv != B_SHOP_ADVERTISER_ID:
        raise PermissionError(
            f"L0 BLOCKED: advertiser_id={adv} is not authorized B-shop ({B_SHOP_ADVERTISER_ID}). "
            "Single-shop lock prevents cross-account access!"
        )
    if sid != B_SHOP_STORE_ID:
        raise PermissionError(
            f"L0 BLOCKED: store_id={sid} is not authorized B-shop ({B_SHOP_STORE_ID})."
        )
    return adv, sid


def mask_token(tok: str | None) -> str:
    s = str(tok or "").strip()
    if not s:
        return ""
    if len(s) <= 10:
        return "***"
    return f"{s[:4]}...{s[-4:]}"


def load_p1_credentials() -> dict[str, Any]:
    """Load B-shop P1 token safely from gitignored local files. Never returns secrets to external callers directly."""
    tok = ""
    adv = B_SHOP_ADVERTISER_ID
    sid = B_SHOP_STORE_ID
    scopes: list[Any] = []
    obtained_at = ""

    if ADS_CONFIG_PATH.exists():
        try:
            d = json.loads(ADS_CONFIG_PATH.read_text(encoding="utf-8"))
            tok = str(d.get("access_token") or "").strip()
            if d.get("advertiser_id"):
                adv = str(d["advertiser_id"]).strip()
            if d.get("store_id"):
                sid = str(d["store_id"]).strip()
        except Exception:
            pass

    if SECRETS_CONFIG_PATH.exists():
        try:
            sd = json.loads(SECRETS_CONFIG_PATH.read_text(encoding="utf-8"))
            p1 = sd.get("p1_marketing_api") or {}
            if not tok:
                tok = str(p1.get("access_token") or "").strip()
            scopes = list(p1.get("scopes") or [])
            obtained_at = str(p1.get("token_obtained_at_vn") or sd.get("updated_at_vn") or "")
        except Exception:
            pass

    adv, sid = assert_b_shop_only(adv, sid)
    return {
        "access_token": tok,
        "has_token": bool(tok),
        "masked_token": mask_token(tok),
        "advertiser_id": adv,
        "store_id": sid,
        "app_id": B_SHOP_APP_ID,
        "app_name": B_SHOP_APP_NAME,
        "scope_count": len(scopes) or (9 if tok else 0),
        "token_obtained_at_vn": obtained_at,
    }


def _http_json(
    method: str,
    endpoint: str,
    token: str,
    *,
    params: dict[str, Any] | None = None,
    payload: dict[str, Any] | None = None,
    timeout: int = 25,
    retries: int = 3,
) -> dict[str, Any]:
    if not token:
        raise RuntimeError("Missing B-shop TikTok Marketing API access_token in config/tiktok_ads.json")
    qs = urllib.parse.urlencode(params) if params else ""
    url = f"{API_BASE}{endpoint}" + (f"?{qs}" if qs else "")
    body_bytes = json.dumps(payload).encode("utf-8") if payload is not None else None

    last_err: Exception | None = None
    for attempt in range(1, max(1, retries) + 1):
        req = urllib.request.Request(
            url,
            data=body_bytes,
            headers={
                "Access-Token": token,
                "Content-Type": "application/json",
                "User-Agent": "TikTokFactory/2.1-BShop-API",
            },
            method=method.upper(),
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")[:320]
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(1.5 * attempt)
                last_err = RuntimeError(f"TikTok API HTTP {e.code} on {endpoint}: {err_body}")
                continue
            raise RuntimeError(f"TikTok API HTTP {e.code} on {endpoint}: {err_body}") from e
        except Exception as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(1.5 * attempt)
                continue
            raise RuntimeError(f"TikTok API request failed on {endpoint}: {exc}") from exc
    raise RuntimeError(f"TikTok API request failed on {endpoint}: {last_err}")


def _to_float(val: Any) -> float:
    try:
        return float(val or 0)
    except Exception:
        return 0.0


def _to_int(val: Any) -> int:
    try:
        return int(round(float(val or 0)))
    except Exception:
        return 0


# =============================================================================
# PURE READ-ONLY B-SHOP ENDPOINTS (GET ONLY)
# =============================================================================
def get_advertiser_info() -> dict[str, Any]:
    creds = load_p1_credentials()
    adv, _ = assert_b_shop_only(creds["advertiser_id"], creds["store_id"])
    t0 = time.time()
    res = _http_json("GET", "/advertiser/info/", creds["access_token"], params={"advertiser_ids": json.dumps([adv])})
    if res.get("code") != 0:
        raise RuntimeError(f"/advertiser/info/ code={res.get('code')}: {res.get('message')}")
    info = ((res.get("data") or {}).get("list") or [{}])[0]
    return {
        "ok": True,
        "latency_s": round(time.time() - t0, 2),
        "advertiser_id": adv,
        "advertiser_name": info.get("name") or B_SHOP_NAME,
        "status": info.get("status") or "STATUS_ENABLE",
        "currency": info.get("currency") or "VND",
        "timezone": info.get("timezone") or "Asia/Ho_Chi_Minh",
    }


def get_store_info() -> dict[str, Any]:
    creds = load_p1_credentials()
    adv, sid = assert_b_shop_only(creds["advertiser_id"], creds["store_id"])
    res = _http_json("GET", "/gmv_max/store/list/", creds["access_token"], params={"advertiser_id": adv})
    if res.get("code") != 0:
        raise RuntimeError(f"/gmv_max/store/list/ code={res.get('code')}: {res.get('message')}")
    stores = (res.get("data") or {}).get("store_list") or []
    match = next((s for s in stores if str(s.get("store_id")) == sid), None)
    if not match:
        raise RuntimeError(f"Authorized B-shop store_id={sid} not found in /gmv_max/store/list/")
    return {
        "store_id": str(match.get("store_id")),
        "store_name": str(match.get("store_name") or B_SHOP_NAME),
        "store_code": str(match.get("store_code") or ""),
        "store_status": str(match.get("store_status") or ""),
        "is_gmv_max_available": bool(match.get("is_gmv_max_available")),
        "bc_id": str(match.get("store_authorized_bc_id") or ""),
        "region": (match.get("targeting_region_codes") or ["VN"])[0],
    }


def list_gmv_max_campaigns(promotion_types: list[str] | None = None) -> list[dict[str, Any]]:
    creds = load_p1_credentials()
    adv, _ = assert_b_shop_only(creds["advertiser_id"], creds["store_id"])
    ptypes = promotion_types or ["PRODUCT_GMV_MAX"]
    out: list[dict[str, Any]] = []
    for pg in range(1, 6):
        res = _http_json(
            "GET",
            "/gmv_max/campaign/get/",
            creds["access_token"],
            params={
                "advertiser_id": adv,
                "filtering": json.dumps({"gmv_max_promotion_types": ptypes}),
                "page": pg,
                "page_size": 100,
            },
        )
        if res.get("code") != 0:
            raise RuntimeError(f"/gmv_max/campaign/get/ code={res.get('code')}: {res.get('message')}")
        lst = (res.get("data") or {}).get("list") or []
        out.extend(lst)
        pinfo = (res.get("data") or {}).get("page_info") or {}
        if pg >= int(pinfo.get("total_page") or 1) or not lst:
            break
    return out


def get_gmv_max_campaign_info(campaign_id: str) -> dict[str, Any]:
    creds = load_p1_credentials()
    adv, _ = assert_b_shop_only(creds["advertiser_id"], creds["store_id"])
    res = _http_json(
        "GET",
        "/campaign/gmv_max/info/",
        creds["access_token"],
        params={"advertiser_id": adv, "campaign_id": str(campaign_id)},
    )
    if res.get("code") != 0:
        raise RuntimeError(f"/campaign/gmv_max/info/ ({campaign_id}) code={res.get('code')}: {res.get('message')}")
    return res.get("data") or {}


def get_gmv_max_report(
    start_date: str,
    end_date: str,
    *,
    dimensions: list[str],
    metrics: list[str],
    filtering: dict[str, Any] | None = None,
    page_size: int = 100,
    max_pages: int = 5,
) -> tuple[list[dict[str, Any]], int]:
    """Generic paginated read-only GMV Max report fetcher (strictly B-shop locked)."""
    creds = load_p1_credentials()
    adv, sid = assert_b_shop_only(creds["advertiser_id"], creds["store_id"])
    rows: list[dict[str, Any]] = []
    total_num = 0
    for pg in range(1, max_pages + 1):
        params: dict[str, Any] = {
            "advertiser_id": adv,
            "store_ids": json.dumps([sid]),
            "start_date": start_date,
            "end_date": end_date,
            "dimensions": json.dumps(dimensions),
            "metrics": json.dumps(metrics),
            "page": pg,
            "page_size": page_size,
        }
        if filtering:
            params["filtering"] = json.dumps(filtering)
        res = _http_json("GET", "/gmv_max/report/get/", creds["access_token"], params=params)
        if res.get("code") != 0:
            raise RuntimeError(f"/gmv_max/report/get/ ({dimensions}) code={res.get('code')}: {res.get('message')}")
        data = res.get("data") or {}
        lst = data.get("list") or []
        pinfo = data.get("page_info") or {}
        total_num = int(pinfo.get("total_number") or len(lst))
        rows.extend(lst)
        if pg >= int(pinfo.get("total_page") or 1) or not lst:
            break
    return rows, total_num


def get_daily_ads_series(days: int = 7) -> dict[str, dict[str, Any]]:
    """Return exact per-day B-shop GMV Max cost / orders / revenue / ROI via official API (`stat_time_day`)."""
    end_dt = now_vn()
    start_dt = end_dt - timedelta(days=max(1, days - 1))
    start_s = start_dt.strftime("%Y-%m-%d")
    end_s = end_dt.strftime("%Y-%m-%d")
    metrics = ["cost", "orders", "gross_revenue", "roi"]
    daily: dict[str, dict[str, Any]] = {}
    try:
        rows, _ = get_gmv_max_report(start_s, end_s, dimensions=["stat_time_day"], metrics=metrics, max_pages=2)
        for r in rows:
            raw_d = str((r.get("dimensions") or {}).get("stat_time_day") or "")[:10]
            if len(raw_d) != 10:
                continue
            m = r.get("metrics") or {}
            c = round(_to_float(m.get("cost")))
            rev = round(_to_float(m.get("gross_revenue")))
            ords = _to_int(m.get("orders"))
            roi = round(_to_float(m.get("roi")), 2)
            if roi == 0.0 and c > 0 and rev > 0:
                roi = round(rev / c, 2)
            daily[raw_d] = {"cost": float(c), "revenue": float(rev), "ad_orders": float(ords), "roi": roi, "source": "official_api_v1.3"}
    except Exception:
        # Parallel day-by-day campaign aggregate fallback (fast ~4s instead of 30s sequential!)
        day_list = [(start_dt + timedelta(days=off)).strftime("%Y-%m-%d") for off in range(days)]

        def _fetch_one_day(ds: str) -> tuple[str, dict[str, Any]]:
            rows, _ = get_gmv_max_report(ds, ds, dimensions=["campaign_id"], metrics=metrics, max_pages=1)
            c = sum(_to_float((r.get("metrics") or {}).get("cost")) for r in rows)
            rev = sum(_to_float((r.get("metrics") or {}).get("gross_revenue")) for r in rows)
            ords = sum(_to_int((r.get("metrics") or {}).get("orders")) for r in rows)
            return ds, {
                "cost": float(round(c)),
                "revenue": float(round(rev)),
                "ad_orders": float(ords),
                "roi": round(rev / c, 2) if c > 0 else 0.0,
                "source": "official_api_v1.3",
            }

        with ThreadPoolExecutor(max_workers=min(5, max(1, len(day_list)))) as ex:
            futs = [ex.submit(_fetch_one_day, ds) for ds in day_list]
            for fut in as_completed(futs):
                try:
                    ds, rec = fut.result()
                    daily[ds] = rec
                except Exception:
                    pass
    return dict(sorted(daily.items()))


def get_creative_video_report(
    campaign_id: str,
    item_group_id: str,
    *,
    days: int = 7,
    max_pages: int = 5,
) -> tuple[list[dict[str, Any]], int]:
    """Pull creative/video-level GMV Max funnel via official `/gmv_max/report/get/` (`dimensions=['item_id']`)."""
    end_d = now_vn().strftime("%Y-%m-%d")
    start_d = (now_vn() - timedelta(days=max(1, days - 1))).strftime("%Y-%m-%d")
    metrics = [
        "title",
        "creative_delivery_status",
        "product_impressions",
        "product_clicks",
        "product_click_rate",
        "ad_conversion_rate",
        "ad_video_view_rate_2s",
        "ad_video_view_rate_6s",
        "cost",
        "orders",
        "gross_revenue",
        "roi",
    ]
    return get_gmv_max_report(
        start_d,
        end_d,
        dimensions=["item_id"],
        metrics=metrics,
        filtering={"campaign_ids": [str(campaign_id)], "item_group_ids": [str(item_group_id)]},
        page_size=100,
        max_pages=max_pages,
    )


def _load_seller_wallet_balance() -> tuple[int | None, bool | None]:
    """Read last known Seller Center wallet balance (official /advertiser/info/ reports 0 for BC wallets)."""
    if BALANCE_ALERT_PATH.exists():
        try:
            d = json.loads(BALANCE_ALERT_PATH.read_text(encoding="utf-8"))
            bal = d.get("ad_balance_vnd")
            if bal is not None:
                b_int = int(bal)
                return b_int, (b_int < 500_000)
        except Exception:
            pass
    return None, None


def read_campaigns_for_wf12(days: int = 7) -> list[dict[str, Any]]:
    """Official Marketing API v1.3 replacement for `wf12_gmvmax_tuner.read_campaigns()` (zero Chrome CDP needed!)."""
    try:
        import sys
        wf_dir = str(ROOT / "workflows")
        if wf_dir not in sys.path:
            sys.path.insert(0, wf_dir)
        import codex_isolation_guard as codex_guard
    except Exception:
        codex_guard = None  # type: ignore

    today_vn = now_vn().strftime("%Y-%m-%d")
    start_7d = (now_vn() - timedelta(days=max(1, days - 1))).strftime("%Y-%m-%d")

    camps = list_gmv_max_campaigns(["PRODUCT_GMV_MAX"])
    metrics = ["cost", "orders", "gross_revenue", "roi", "cost_per_order"]
    rep_7d, _ = get_gmv_max_report(start_7d, today_vn, dimensions=["campaign_id"], metrics=metrics, max_pages=2)
    rep_today, _ = get_gmv_max_report(today_vn, today_vn, dimensions=["campaign_id"], metrics=metrics, max_pages=2)

    map_7d = {str((r.get("dimensions") or {}).get("campaign_id") or ""): (r.get("metrics") or {}) for r in rep_7d}
    map_td = {str((r.get("dimensions") or {}).get("campaign_id") or ""): (r.get("metrics") or {}) for r in rep_today}
    ad_balance_vnd, low_bal = _load_seller_wallet_balance()

    # Fetch exact live budget & roas_bid concurrently for ENABLE + paused-new campaigns
    info_targets: list[str] = []
    for c in camps:
        cid = str(c.get("campaign_id") or "")
        nm = str(c.get("campaign_name") or "").strip()
        if not cid or not nm:
            continue
        if codex_guard is not None:
            _cp = codex_guard.is_codex_protected(nm)
            if _cp[0] if isinstance(_cp, tuple) else bool(_cp):
                continue
        op_st = str(c.get("operation_status") or "").upper()
        if op_st == "ENABLE" or "新品" in nm:
            info_targets.append(cid)

    info_map: dict[str, dict[str, Any]] = {}
    if info_targets:
        with ThreadPoolExecutor(max_workers=min(6, len(info_targets))) as ex:
            fmap = {ex.submit(get_gmv_max_campaign_info, cid): cid for cid in info_targets}
            for fut in as_completed(fmap):
                cid = fmap[fut]
                try:
                    info_map[cid] = fut.result() or {}
                except Exception:
                    info_map[cid] = {}

    out: list[dict[str, Any]] = []
    for c in camps:
        cid = str(c.get("campaign_id") or "")
        nm = str(c.get("campaign_name") or "").strip()
        if not cid or not nm:
            continue
        if codex_guard is not None:
            _cp = codex_guard.is_codex_protected(nm)
            if _cp[0] if isinstance(_cp, tuple) else bool(_cp):
                continue
        op_st = str(c.get("operation_status") or "").upper()
        st_zh = "投放中" if op_st == "ENABLE" else ("已暂停" if op_st == "DISABLE" else op_st)

        info = info_map.get(cid) or {}
        budget_val = _to_int(info.get("budget")) if info.get("budget") is not None else None
        rb = info.get("roas_bid")
        roas_bid = round(float(rb), 2) if rb is not None else None
        ig_ids = [str(x) for x in (info.get("item_group_ids") or [])]

        m7 = map_7d.get(cid) or {}
        mtd = map_td.get(cid) or {}
        c7 = _to_int(m7.get("cost"))
        g7 = _to_int(m7.get("gross_revenue"))
        o7 = _to_int(m7.get("orders"))
        r7 = round(_to_float(m7.get("roi")), 2)
        if r7 == 0.0 and c7 > 0 and g7 > 0:
            r7 = round(g7 / c7, 2)

        ct = _to_int(mtd.get("cost"))
        gt = _to_int(mtd.get("gross_revenue"))
        ot = _to_int(mtd.get("orders"))
        rt = round(_to_float(mtd.get("roi")), 2)
        if rt == 0.0 and ct > 0 and gt > 0:
            rt = round(gt / ct, 2)

        # Keep active campaigns, paused new SKUs, or any campaign with 7d spend
        if op_st != "ENABLE" and "新品" not in nm and c7 == 0 and o7 == 0:
            continue

        out.append({
            "campaign_id": cid,
            "name": nm,
            "status": st_zh,
            "operation_status": op_st,
            "budget": budget_val,
            "cost": c7,
            "orders": o7,
            "sku_orders": o7,
            "gmv": g7,
            "roi": r7,
            "roi_target": roas_bid,
            "roi_target_source": "official_api_v1.3",
            "item_group_ids": ig_ids,
            "today_vn": today_vn,
            "today_cost": ct,
            "today_orders": ot,
            "today_gmv": gt,
            "today_roi": rt,
            "ad_balance_vnd": ad_balance_vnd,
            "low_balance_alert": low_bal,
            "data_source": "official_marketing_api_v1.3",
        })

    out.sort(key=lambda x: (0 if x["operation_status"] == "ENABLE" else 1, -int(x["cost"] or 0)))
    return out


# =============================================================================
# STAGE 2: VIDEO FACTORY V2 DOUBLE-GATE (IN_STOCK + VISUAL AGENT PASS) & SAFE UPLOAD
# =============================================================================
def get_v2_sku_gate_summary() -> list[dict[str, Any]]:
    """Inspect Video Factory V2 `truth.json` (`in_stock`, `pilot_3_approved_by_boss`) + `05_approved_ready` counts."""
    truth_root = V2_VAULT_ROOT / "00_sku_truth"
    approved_root = V2_VAULT_ROOT / "05_approved_ready"
    pending_root = V2_VAULT_ROOT / "04_pending_review"
    rows: list[dict[str, Any]] = []
    if not truth_root.exists():
        return rows
    for tp in sorted(truth_root.glob("*/truth.json")):
        try:
            d = json.loads(tp.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        sku = str(d.get("sku") or tp.parent.name)
        in_stock = bool(d.get("in_stock"))
        pilot_ok = bool(d.get("pilot_3_approved_by_boss"))
        ap_dir = approved_root / sku
        pn_dir = pending_root / sku
        ap_cnt = len([p for p in ap_dir.glob("*.mp4") if p.is_file()]) if ap_dir.exists() else 0
        pn_cnt = len([p for p in pn_dir.glob("*.mp4") if p.is_file()]) if pn_dir.exists() else 0
        rows.append({
            "sku": sku,
            "batch_code": str(d.get("batch_code") or ""),
            "name_zh": str(d.get("name_zh") or sku),
            "product_id_b_shop": str(d.get("product_id_b_shop") or ""),
            "in_stock": in_stock,
            "pilot_3_approved_by_boss": pilot_ok,
            "approved_ready_count": ap_cnt,
            "pending_review_count": pn_cnt,
            "upload_unlocked": bool(in_stock and ap_cnt > 0),
            "gate_reason": (
                "已到仓且成片过审，可安全直传" if (in_stock and ap_cnt > 0)
                else ("已到仓，待生成/视觉终审成片入 05_approved_ready" if in_stock else "未到平阳仓 (in_stock=false)，硬锁禁传")
            ),
        })
    return rows


def check_v2_upload_gate(
    sku_id: str,
    mp4_path: Path,
    *,
    require_approved: bool = True,
    v2_vault_root: Path | None = None,
) -> tuple[bool, str]:
    """
    Hard Double-Gate enforced BEFORE any API video upload:
      Gate 1 (Stock Lock): If V2 `00_sku_truth/<sku_id>/truth.json` exists, `in_stock` MUST be True!
      Gate 2 (Visual Audit Lock):
        - If `mp4_path` lives under `TK_Video_Factory_V2`, it MUST reside inside `05_approved_ready/<sku_id>/`.
        - If `mp4_path` lives under `products/<sku_id>/output/`, `_output_meta.json` MUST NOT be `rejected`,
          and when `require_approved=True` MUST have `status == 'approved'` OR `audit_verdict == 'APPROVE'`.
    """
    vroot = v2_vault_root or V2_VAULT_ROOT
    mp4 = Path(mp4_path).resolve()
    if not mp4.exists() or not mp4.is_file() or mp4.suffix.lower() != ".mp4":
        return False, f"无效视频文件: {mp4.name}"

    # Gate 1: In-Stock Lock via V2 truth.json
    truth_p = vroot / "00_sku_truth" / sku_id / "truth.json"
    if truth_p.exists():
        try:
            truth = json.loads(truth_p.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            return False, f"读取 V2 truth.json 失败 ({sku_id}): {exc}"
        if not bool(truth.get("in_stock")):
            return False, f"V2 到仓硬锁拦截: {sku_id} 当前 in_stock=false（尚未确认平阳仓到货），严禁上传广告素材！"

    # Gate 2: Visual-Agent / Approval Gate
    mp4_str_low = str(mp4).lower()
    vroot_low = str(vroot.resolve()).lower()
    if mp4_str_low.startswith(vroot_low):
        expected_dir = (vroot / "05_approved_ready" / sku_id).resolve()
        if mp4.parent != expected_dir:
            return False, f"V2 视觉终审硬锁拦截: {mp4.name} 不在 05_approved_ready/{sku_id}/（禁止上传未终审或已打回素材）！"
        return True, "PASS_V2_IN_STOCK_AND_APPROVED_READY"

    # Legacy products/<sku>/output/ visual-audit metadata check
    meta_p = mp4.parent / "_output_meta.json"
    ometa: dict[str, Any] = {}
    if meta_p.exists():
        try:
            ometa = json.loads(meta_p.read_text(encoding="utf-8"))
        except Exception:
            ometa = {}
    rec = ometa.get(mp4.name) or {}
    st = str(rec.get("status") or "pending").lower()
    verdict = str(rec.get("audit_verdict") or "").upper()
    if st == "rejected":
        return False, f"成片已标记作废 (rejected): {mp4.name}"
    if require_approved and not (st == "approved" or verdict == "APPROVE"):
        return False, f"视觉审片门禁拦截: {mp4.name} 尚未标【✅ 通过】且未通过视觉终审 (status={st}, verdict={verdict or 'NONE'})"
    return True, "PASS_IN_STOCK_AND_AUDITED"


def upload_ad_video(
    mp4_path: Path,
    *,
    sku_id: str,
    require_approved: bool = True,
    v2_vault_root: Path | None = None,
) -> dict[str, Any]:
    """Upload a single gate-verified MP4 to B-shop TikTok Ads Video Library ONLY (never mutates campaign budget/ROI)."""
    ok_gate, reason = check_v2_upload_gate(sku_id, mp4_path, require_approved=require_approved, v2_vault_root=v2_vault_root)
    if not ok_gate:
        raise PermissionError(reason)

    creds = load_p1_credentials()
    adv, _ = assert_b_shop_only(creds["advertiser_id"], creds["store_id"])
    tok = creds["access_token"]
    if not tok:
        raise RuntimeError("Missing B-shop TikTok Marketing API access_token")

    mp4 = Path(mp4_path)
    raw_bytes = mp4.read_bytes()
    md5_sig = hashlib.md5(raw_bytes).hexdigest()
    boundary = f"----TTFactoryBShop{uuid.uuid4().hex}"
    fields = {
        "advertiser_id": adv,
        "upload_type": "UPLOAD_BY_FILE",
        "file_name": mp4.name,
        "video_signature": md5_sig,
    }
    body = bytearray()
    for k, v in fields.items():
        body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8"))
    mime = mimetypes.guess_type(str(mp4))[0] or "video/mp4"
    body.extend(
        f'--{boundary}\r\nContent-Disposition: form-data; name="video_file"; filename="{mp4.name}"\r\nContent-Type: {mime}\r\n\r\n'.encode("utf-8")
    )
    body.extend(raw_bytes)
    body.extend(f"\r\n--{boundary}--\r\n".encode("utf-8"))

    req = urllib.request.Request(
        f"{API_BASE}/file/video/ad/upload/",
        data=bytes(body),
        headers={
            "Access-Token": tok,
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "User-Agent": "TikTokFactory/2.1-BShop-API",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            res = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"上传视频 HTTP {e.code}: {e.read().decode('utf-8', errors='replace')[:260]}") from e

    if res.get("code") != 0:
        raise RuntimeError(f"TikTok API 拒绝上传 (code={res.get('code')}): {res.get('message')}")
    data = res.get("data")
    if isinstance(data, list) and data:
        vid = data[0].get("video_id") or data[0].get("id")
    elif isinstance(data, dict):
        vid = data.get("video_id") or data.get("id")
    else:
        vid = None
    if not vid:
        raise RuntimeError(f"上传成功但未返回 video_id: {str(res)[:200]}")
    return {
        "ok": True,
        "video_id": str(vid),
        "file_name": mp4.name,
        "advertiser_id": adv,
        "gate_reason": reason,
        "uploaded_at_vn": now_vn().strftime("%Y-%m-%d %H:%M:%S GMT+7"),
    }


# =============================================================================
# MODULE 1 SOFTWARE CONTROLS: B-SHOP GMV MAX WRITE APIs (STRICTLY B-SHOP LOCKED)
# =============================================================================
OPS_CHANGE_LOG_PATH = ROOT / "config" / "ops_change_log.json"


def _append_ops_audit(entry: dict[str, Any]) -> None:
    try:
        log = json.loads(OPS_CHANGE_LOG_PATH.read_text(encoding="utf-8")) if OPS_CHANGE_LOG_PATH.exists() else []
        if not isinstance(log, list):
            log = []
        log.append({"ts_vn": now_vn().strftime("%Y-%m-%d %H:%M:%S GMT+7"), **entry})
        OPS_CHANGE_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        OPS_CHANGE_LOG_PATH.write_text(json.dumps(log[-600:], ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _assert_not_codex_protected(campaign_name: str) -> None:
    try:
        import sys as _sys
        wf_dir = str(ROOT / "workflows")
        if wf_dir not in _sys.path:
            _sys.path.insert(0, wf_dir)
        import codex_isolation_guard as _cg  # type: ignore
        _cp = _cg.is_codex_protected(campaign_name or "")
        is_prot = bool(_cp[0]) if isinstance(_cp, tuple) else bool(_cp)
        if is_prot:
            raise PermissionError(f"L0 隔离拦截：计划 [{campaign_name}] 属于 Codex 保护组，禁止自动修改！")
    except PermissionError:
        raise
    except Exception:
        pass


def update_gmv_max_status(
    campaign_id: str,
    operation_status: str,
    *,
    actor: str = "ops_suite_m1",
    reason: str = "",
) -> dict[str, Any]:
    """Toggle a single B-shop GMV Max campaign ENABLE/DISABLE via official P1 API + mandatory re-read verify."""
    op = str(operation_status or "").strip().upper()
    if op not in ("ENABLE", "DISABLE"):
        raise ValueError(f"Invalid operation_status={op}; must be ENABLE or DISABLE")
    creds = load_p1_credentials()
    adv, sid = assert_b_shop_only(creds["advertiser_id"], creds["store_id"])
    tok = creds["access_token"]

    before = get_gmv_max_campaign_info(str(campaign_id))
    cname = str(before.get("campaign_name") or campaign_id)
    _assert_not_codex_protected(cname)
    st_before = str(before.get("operation_status") or "")

    r = _http_json(
        "POST",
        "/campaign/gmv_max/status/update/",
        tok,
        payload={"advertiser_id": adv, "campaign_id": str(campaign_id), "operation_status": op},
    )
    if r.get("code") != 0:
        raise RuntimeError(f"/campaign/gmv_max/status/update/ code={r.get('code')}: {r.get('message')}")

    after = get_gmv_max_campaign_info(str(campaign_id))
    st_after = str(after.get("operation_status") or "")
    verified = st_after == op
    _append_ops_audit({
        "actor": actor,
        "shop_id": sid,
        "advertiser_id": adv,
        "action": "p1_api_gmv_max_status_update",
        "campaign_id": str(campaign_id),
        "campaign_name": cname,
        "before": st_before,
        "after": st_after,
        "verified": verified,
        "reason": reason,
    })
    return {
        "ok": verified,
        "campaign_id": str(campaign_id),
        "campaign_name": cname,
        "before": st_before,
        "after": st_after,
        "verified_status": st_after,
        "verified": verified,
    }


def update_gmv_max_bid_budget(
    campaign_id: str,
    *,
    roas_bid: float | None = None,
    budget: int | None = None,
    actor: str = "ops_suite_m1",
    reason: str = "",
) -> dict[str, Any]:
    """Safely tune B-shop GMV Max target ROI (`roas_bid`) and/or daily `budget` via official P1 API + re-read verify."""
    if roas_bid is None and budget is None:
        raise ValueError("Must provide roas_bid and/or budget")
    creds = load_p1_credentials()
    adv, sid = assert_b_shop_only(creds["advertiser_id"], creds["store_id"])
    tok = creds["access_token"]

    before = get_gmv_max_campaign_info(str(campaign_id))
    cname = str(before.get("campaign_name") or campaign_id)
    _assert_not_codex_protected(cname)

    payload: dict[str, Any] = {
        "advertiser_id": adv,
        "campaign_id": str(campaign_id),
        "store_id": sid,
    }
    if before.get("store_authorized_bc_id"):
        payload["store_authorized_bc_id"] = str(before["store_authorized_bc_id"])

    if roas_bid is not None:
        rb = round(float(roas_bid), 2)
        min_roi = 3.0 if "新品" in cname else 2.0
        if rb < min_roi or rb > 15.0:
            raise ValueError(f"GUARDRAIL BLOCK: roas_bid={rb} 超出安全范围 [{min_roi}, 15.0] ({cname})")
        payload["roas_bid"] = rb
    if budget is not None:
        bud = int(round(float(budget)))
        if bud < 50000 or bud > 500000:
            raise ValueError(f"GUARDRAIL BLOCK: budget={bud} 超出安全日预算范围 [50,000, 500,000] VND")
        payload["budget"] = bud

    r = _http_json("POST", "/campaign/gmv_max/update/", tok, payload=payload)
    if r.get("code") != 0:
        raise RuntimeError(f"/campaign/gmv_max/update/ code={r.get('code')}: {r.get('message')}")

    after = get_gmv_max_campaign_info(str(campaign_id))
    verified_roi = (roas_bid is None) or (abs(_to_float(after.get("roas_bid")) - round(float(roas_bid), 2)) < 0.05)
    verified_bud = (budget is None) or (abs(_to_int(after.get("budget")) - int(round(float(budget)))) <= 100)
    verified = bool(verified_roi and verified_bud)
    _append_ops_audit({
        "actor": actor,
        "shop_id": sid,
        "advertiser_id": adv,
        "action": "p1_api_gmv_max_tune",
        "campaign_id": str(campaign_id),
        "campaign_name": cname,
        "before": {"roas_bid": before.get("roas_bid"), "budget": before.get("budget")},
        "after": {"roas_bid": after.get("roas_bid"), "budget": after.get("budget")},
        "verified": verified,
        "reason": reason,
    })
    after_roi = _to_float(after.get("roas_bid"))
    after_bud = _to_int(after.get("budget"))
    return {
        "ok": verified,
        "campaign_id": str(campaign_id),
        "campaign_name": cname,
        "before": {"roas_bid": _to_float(before.get("roas_bid")), "budget": _to_int(before.get("budget"))},
        "after": {"roas_bid": after_roi, "budget": after_bud},
        "verified_roas_bid": after_roi,
        "verified_budget": after_bud,
        "verified": verified,
    }


def get_weak_videos_summary(limit: int = 25) -> dict[str, Any]:
    """Read-only weak-video diagnostic preview from WF27 P1 Official API funnel cache (feeds Module 1 UI & WF19F)."""
    rows: list[dict[str, Any]] = []
    updated_at = ""
    src = "none"
    if WF27_FUNNEL_CACHE.exists():
        try:
            d = json.loads(WF27_FUNNEL_CACHE.read_text(encoding="utf-8"))
            rows = list(d.get("rows") or [])
            updated_at = str(d.get("updated_at_vn") or "")
            src = str(d.get("data_source") or "official_marketing_api_v1.3")
        except Exception:
            rows = []

    weak: list[dict[str, Any]] = []
    winners: list[dict[str, Any]] = []
    for r in rows:
        cost = _to_int(r.get("cost_vnd") if r.get("cost_vnd") is not None else r.get("cost"))
        orders = _to_int(r.get("orders"))
        gmv = _to_int(r.get("gmv_vnd") if r.get("gmv_vnd") is not None else r.get("gmv"))
        roi = round(_to_float(r.get("roi")), 2)
        if roi == 0.0 and cost > 0 and gmv > 0:
            roi = round(gmv / cost, 2)
        ctr = round(_to_float(r.get("ctr_pct") if r.get("ctr_pct") is not None else r.get("ctr")), 2)
        item = {
            "item_id": str(r.get("item_id") or r.get("video_id") or ""),
            "sku": str(r.get("sku") or ""),
            "campaign_name": str(r.get("campaign_name") or r.get("category") or ""),
            "cost": cost,
            "orders": orders,
            "gmv": gmv,
            "roi": roi,
            "ctr": ctr,
        }
        if (orders == 0 and cost >= 20000) or (cost >= 35000 and roi < 2.2):
            item["verdict"] = "ZERO_CONV_BURN" if orders == 0 else "LOW_ROI_BLEED"
            weak.append(item)
        elif orders >= 2 and roi >= 3.2:
            item["verdict"] = "WINNER"
            winners.append(item)

    weak.sort(key=lambda x: (-x["cost"], x["roi"]))
    winners.sort(key=lambda x: (-x["orders"], -x["roi"]))
    return {
        "ok": True,
        "updated_at_vn": updated_at,
        "data_source": src,
        "total_creatives": len(rows),
        "weak_count": len(weak),
        "winner_count": len(winners),
        "weak_candidates": weak[:limit],
        "top_winners": winners[:10],
    }


# =============================================================================
# 8788 COMMAND CENTER LIVE SNAPSHOT (100% READ-ONLY · ZERO SECRETS)
# =============================================================================
def get_b_shop_live_snapshot(days: int = 7, include_daily_series: bool = False) -> dict[str, Any]:
    """Aggregated read-only B-shop Official Marketing API snapshot for 8788 Command Center & ops reports."""
    creds = load_p1_credentials()
    snapshot: dict[str, Any] = {
        "ok": False,
        "updated_at_vn": now_vn().strftime("%Y-%m-%d %H:%M:%S GMT+7"),
        "shop_lock": f"{B_SHOP_NAME} (B店专属 · 0触碰C店)",
        "p1_api": {
            "app_name": B_SHOP_APP_NAME,
            "app_id": B_SHOP_APP_ID,
            "status": "Approved · Online" if creds["has_token"] else "Missing Token",
            "has_token": creds["has_token"],
            "masked_token": creds["masked_token"],
            "advertiser_id": B_SHOP_ADVERTISER_ID,
            "store_id": B_SHOP_STORE_ID,
            "scope_count": creds["scope_count"],
            "token_obtained_at_vn": creds["token_obtained_at_vn"],
        },
        "p2_api": {
            "app_name": "KimCat B-Shop Video Publisher",
            "app_id": P2_APP_ID,
            "status": P2_APP_STATUS,
        },
        "store": {},
        "summary_today": {"date": now_vn().strftime("%Y-%m-%d"), "cost": 0, "orders": 0, "gmv": 0, "roi": 0.0},
        "summary_7d": {"days": days, "cost": 0, "orders": 0, "gmv": 0, "roi": 0.0},
        "campaigns": [],
        "daily_series": {},
        "v2_gates": get_v2_sku_gate_summary(),
        "wf27_funnel_meta": {},
        "error": "",
    }

    if WF27_FUNNEL_CACHE.exists():
        try:
            wf27 = json.loads(WF27_FUNNEL_CACHE.read_text(encoding="utf-8"))
            snapshot["wf27_funnel_meta"] = {
                "updated_at_vn": wf27.get("updated_at_vn") or "",
                "total_creatives": int(wf27.get("total") or len(wf27.get("rows") or [])),
                "data_source": wf27.get("data_source") or "browser_xhr",
            }
        except Exception:
            pass

    if not creds["has_token"]:
        snapshot["error"] = "未检测到本地 B 店 P1 Access Token"
        return snapshot

    try:
        snapshot["store"] = get_store_info()
        camps = read_campaigns_for_wf12(days=days)
        snapshot["campaigns"] = camps

        c_td = sum(int(x.get("today_cost") or 0) for x in camps)
        o_td = sum(int(x.get("today_orders") or 0) for x in camps)
        g_td = sum(int(x.get("today_gmv") or 0) for x in camps)
        snapshot["summary_today"] = {
            "date": now_vn().strftime("%Y-%m-%d"),
            "cost": c_td,
            "orders": o_td,
            "gmv": g_td,
            "roi": round(g_td / c_td, 2) if c_td > 0 else 0.0,
        }

        c_7d = sum(int(x.get("cost") or 0) for x in camps)
        o_7d = sum(int(x.get("orders") or 0) for x in camps)
        g_7d = sum(int(x.get("gmv") or 0) for x in camps)
        snapshot["summary_7d"] = {
            "days": days,
            "cost": c_7d,
            "orders": o_7d,
            "gmv": g_7d,
            "roi": round(g_7d / c_7d, 2) if c_7d > 0 else 0.0,
        }

        if include_daily_series:
            try:
                snapshot["daily_series"] = get_daily_ads_series(days=days)
            except Exception:
                snapshot["daily_series"] = {}

        bal, low_bal = _load_seller_wallet_balance()
        snapshot["ad_balance_vnd"] = bal
        snapshot["low_balance_alert"] = low_bal
        snapshot["ok"] = True
        try:
            SNAPSHOT_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            SNAPSHOT_CACHE_PATH.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    except Exception as exc:
        snapshot["error"] = str(exc)[:300]
    return snapshot


import threading as _threading

_BG_REFRESH_LOCK = _threading.Lock()
_BG_REFRESH_INFLIGHT = False


def trigger_async_b_shop_refresh(days: int = 7) -> bool:
    """Spawn a single deduplicated background refresh of `bshop_official_api_snapshot.json` (never blocks HTTP)."""
    global _BG_REFRESH_INFLIGHT
    with _BG_REFRESH_LOCK:
        if _BG_REFRESH_INFLIGHT:
            return False
        _BG_REFRESH_INFLIGHT = True

    def _worker() -> None:
        global _BG_REFRESH_INFLIGHT
        try:
            get_b_shop_live_snapshot(days=days)
        except Exception:
            pass
        finally:
            with _BG_REFRESH_LOCK:
                _BG_REFRESH_INFLIGHT = False

    t = _threading.Thread(target=_worker, daemon=True, name="bshop_p1_api_swr")
    t.start()
    return True


def load_cached_b_shop_snapshot(max_age_s: int = 180, force_refresh: bool = False, days: int = 7) -> dict[str, Any]:
    """Stale-While-Revalidate fast snapshot loader (<5ms when cache exists; background-refreshes when stale)."""
    if not force_refresh and SNAPSHOT_CACHE_PATH.exists():
        try:
            age = time.time() - SNAPSHOT_CACHE_PATH.stat().st_mtime
            cached = json.loads(SNAPSHOT_CACHE_PATH.read_text(encoding="utf-8"))
            if isinstance(cached, dict) and cached.get("ok"):
                cached["cache_age_s"] = round(age, 1)
                cached["v2_gates"] = get_v2_sku_gate_summary()
                if age > max_age_s:
                    cached["bg_refreshing"] = trigger_async_b_shop_refresh(days=days)
                return cached
        except Exception:
            pass
    snap = get_b_shop_live_snapshot(days=days)
    snap["cache_age_s"] = 0.0
    return snap


if __name__ == "__main__":
    snap = get_b_shop_live_snapshot(days=7)
    print(json.dumps(snap, ensure_ascii=False, indent=2))
