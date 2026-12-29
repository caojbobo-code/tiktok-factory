#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
D-Shop (`jackcao`, Cross-Border CN -> VN, shop_id=7494941859874899251, shop_code=CNVNCBRELN9J)
Official TikTok Shop P0 In-House OMS API Client + Live Console Dashboard Aggregator.

Covers:
  - P0 (`oms_erp`): `JackCao D-Shop In-House OMS` (Service ID: 7724540019369953032, App Key: 6mcg3sd6ctehe)
    26 Active scopes (Fulfillment, Logistics, Orders, Global & Local Products, Promotions, Finance, Shoppable Video/Carousel)
    Long-term auto-refreshing OAuth (`refresh_token` valid ~100 years, `access_token` auto-refreshed when <12h left).
  - P1 (`p1_marketing_api`): `JackCao D-Shop Ads v1.3` (status metadata, zero plaintext secrets exposed)
  - P2 (`p2_tiktok_developers`): `JackCao D-Shop Video Publisher` (`https://jackcao.vnoms88.cfd/publisher`)

Security Guardrails:
  - ZERO plaintext secrets, access tokens, or refresh tokens returned in any status/dashboard output.
  - All sensitive credentials persist strictly in `.gitignore`-ignored `config/d_shop_api_secrets.json`.
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import hmac
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SECRETS_PATH = ROOT / "config" / "d_shop_api_secrets.json"
DASHBOARD_CACHE_PATH = ROOT / "config" / "d_shop_api_dashboard_cache.json"
VN_TZ = timezone(timedelta(hours=7))

D_SHOP_ID = "7494941859874899251"
D_SHOP_NAME = "jackcao"
D_SHOP_CODE = "CNVNCBRELN9J"
D_DEFAULT_WAREHOUSE_ID = "7697667364599875335"
D_DEFAULT_WAREHOUSE_NAME = "VN-01 Unitown"

TIKTOK_SHOP_AUTH_BASE = "https://auth.tiktok-shops.com"
TIKTOK_SHOP_API_BASE = "https://open-api.tiktokglobalshop.com"


def now_vn_str() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def load_secrets() -> dict[str, Any]:
    if not SECRETS_PATH.exists():
        return {"shop_id": D_SHOP_ID, "shop_name": D_SHOP_NAME, "shop_code": D_SHOP_CODE}
    return json.loads(SECRETS_PATH.read_text(encoding="utf-8-sig"))


def save_secrets(data: dict[str, Any]) -> None:
    data["updated_at_vn"] = now_vn_str()
    SECRETS_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = SECRETS_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(SECRETS_PATH)


def sign_tiktok_shop_request(
    path: str,
    query_params: dict[str, Any],
    app_secret: str,
    body_str: str = "",
    content_type: str = "application/json",
) -> str:
    """Official TikTok Shop Open API v2 HMAC-SHA256 request signature."""
    filtered = {
        str(k): str(v)
        for k, v in query_params.items()
        if k not in ("sign", "access_token") and v is not None
    }
    sorted_kv = "".join(f"{k}{filtered[k]}" for k in sorted(filtered.keys()))
    base = f"{app_secret}{path}{sorted_kv}"
    if body_str and "multipart/form-data" not in (content_type or "").lower():
        base += body_str
    base += app_secret
    return hmac.new(app_secret.encode("utf-8"), base.encode("utf-8"), hashlib.sha256).hexdigest()


def _http_json(
    url: str,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
    timeout: int = 25,
) -> tuple[int, dict[str, Any]]:
    hdrs = {"User-Agent": "JackCao-DShop-OMS/1.0"}
    if headers:
        hdrs.update(headers)
    try:
        import requests  # type: ignore

        last_err: Exception | None = None
        for attempt in range(2):
            try:
                resp = requests.request(
                    method=method.upper(),
                    url=url,
                    headers=hdrs,
                    data=body,
                    timeout=timeout,
                )
                raw = resp.text or ""
                try:
                    parsed = resp.json() if raw else {}
                except Exception:
                    parsed = {"error": raw[:400]}
                return resp.status_code, parsed
            except (requests.exceptions.SSLError, requests.exceptions.ConnectionError) as exc:
                last_err = exc
                if attempt == 0:
                    time.sleep(0.6)
                    continue
        return 502, {"code": -1, "message": str(last_err)}
    except ImportError:
        req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return resp.status, json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", errors="replace")
            try:
                parsed = json.loads(raw) if raw else {"error": raw}
            except Exception:
                parsed = {"error": raw[:400]}
            return e.code, parsed
        except Exception as e:
            return 502, {"code": -1, "message": str(e)}


def _get_p0_app(sec: dict[str, Any], app_slot: str = "oms_erp") -> dict[str, Any]:
    apps = ((sec.get("p0_tiktok_shop_partner") or {}).get("apps") or {})
    if app_slot not in apps:
        raise ValueError(f"Unknown D-shop P0 app_slot: {app_slot}")
    return apps[app_slot]


def refresh_d_p0_token(app_slot: str = "oms_erp") -> dict[str, Any]:
    """Auto-refresh D-shop P0 access_token using long-term (~100y) refresh_token."""
    sec = load_secrets()
    app = _get_p0_app(sec, app_slot)
    app_key = str(app.get("app_key") or "").strip()
    app_secret = str(app.get("app_secret") or "").strip()
    tok = app.get("oauth_token") or {}
    refresh_token = str(tok.get("refresh_token") or "").strip()
    if not app_key or not app_secret or not refresh_token:
        return {"ok": False, "error": f"Missing credentials or refresh_token for {app_slot}"}

    qs = urllib.parse.urlencode(
        {
            "app_key": app_key,
            "app_secret": app_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }
    )
    url = f"{TIKTOK_SHOP_AUTH_BASE}/api/v2/token/refresh?{qs}"
    status, resp = _http_json(url, method="GET")
    if status != 200 or resp.get("code") != 0:
        return {"ok": False, "http_status": status, "code": resp.get("code"), "message": resp.get("message")}

    data = resp.get("data") or {}
    tok["access_token"] = data.get("access_token", tok.get("access_token", ""))
    tok["refresh_token"] = data.get("refresh_token", refresh_token)
    tok["access_token_expire_in"] = data.get("access_token_expire_in")
    tok["refresh_token_expire_in"] = data.get("refresh_token_expire_in", tok.get("refresh_token_expire_in"))
    tok["refreshed_at_vn"] = now_vn_str()
    app["oauth_token"] = tok
    save_secrets(sec)
    return {"ok": True, "app_slot": app_slot, "refreshed_at_vn": tok["refreshed_at_vn"]}


def ensure_fresh_d_p0_token(app_slot: str = "oms_erp", min_ttl_s: int = 43200) -> dict[str, Any]:
    sec = load_secrets()
    try:
        app = _get_p0_app(sec, app_slot)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    tok = app.get("oauth_token") or {}
    if not tok.get("access_token"):
        return {"ok": False, "authorized": False, "error": f"{app_slot} has no local access_token yet"}
    exp = tok.get("access_token_expire_in")
    if isinstance(exp, (int, float)) and exp > 0 and (exp - time.time()) < min_ttl_s and tok.get("refresh_token"):
        return refresh_d_p0_token(app_slot)
    return {"ok": True, "authorized": True, "refreshed": False}


def call_d_p0_api(
    path: str,
    method: str = "GET",
    query_params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
    include_shop_cipher: bool = True,
    app_slot: str = "oms_erp",
) -> dict[str, Any]:
    sec = load_secrets()
    app = _get_p0_app(sec, app_slot)
    app_key = str(app.get("app_key") or "").strip()
    app_secret = str(app.get("app_secret") or "").strip()
    tok = app.get("oauth_token") or {}
    access_token = str(tok.get("access_token") or "").strip()
    if not app_key or not app_secret or not access_token:
        return {"ok": False, "error": f"D-shop {app_slot} not yet authorized"}

    params = dict(query_params or {})
    params["app_key"] = app_key
    params["timestamp"] = str(int(time.time()))
    if include_shop_cipher and app.get("shop_cipher") and "shop_cipher" not in params:
        params["shop_cipher"] = str(app["shop_cipher"])

    body_str = json.dumps(json_body, ensure_ascii=False, separators=(",", ":")) if json_body is not None else ""
    params["sign"] = sign_tiktok_shop_request(path, params, app_secret, body_str=body_str)

    qs = urllib.parse.urlencode(params)
    url = f"{TIKTOK_SHOP_API_BASE}{path}?{qs}"
    headers = {
        "x-tts-access-token": access_token,
        "Content-Type": "application/json",
    }
    status, resp = _http_json(
        url,
        method=method.upper(),
        headers=headers,
        body=body_str.encode("utf-8") if body_str else None,
    )
    ok = (status == 200 and resp.get("code") == 0)
    return {
        "ok": ok,
        "http_status": status,
        "code": resp.get("code"),
        "message": resp.get("message", ""),
        "data": resp.get("data") or {},
    }


def _parse_vnd(val: Any) -> int:
    try:
        return int(round(float(str(val or "0").replace(",", "").strip())))
    except Exception:
        return 0


def get_d_shop_warehouses() -> dict[str, Any]:
    res = call_d_p0_api("/logistics/202309/warehouses", method="GET", include_shop_cipher=True)
    if not res.get("ok"):
        return res
    raw = (res.get("data") or {}).get("warehouses") or []
    return {
        "ok": True,
        "warehouses": [
            {
                "id": str(w.get("id") or ""),
                "name": str(w.get("name") or ""),
                "effect_status": str(w.get("effect_status") or ""),
                "is_default": bool(w.get("is_default")),
            }
            for w in raw
        ],
    }


def search_d_shop_products(page_size: int = 50, status: str | None = "ACTIVATE") -> dict[str, Any]:
    body: dict[str, Any] = {}
    if status:
        body["status"] = status
    res = call_d_p0_api(
        "/product/202312/products/search",
        method="POST",
        query_params={"page_size": max(1, min(100, int(page_size)))},
        json_body=body,
        include_shop_cipher=True,
    )
    if not res.get("ok"):
        return res
    raw_list = (res.get("data") or {}).get("products") or []
    products: list[dict[str, Any]] = []
    total_stock = 0
    for p in raw_list:
        skus = p.get("skus") or []
        p_stock = 0
        prices: list[float] = []
        for sk in skus:
            for inv in (sk.get("inventory") or []):
                p_stock += int(inv.get("quantity") or 0)
            pr = sk.get("price") or {}
            try:
                val = float(pr.get("sale_price") or pr.get("tax_exclusive_price") or 0)
                if val > 0:
                    prices.append(val)
            except Exception:
                pass
        total_stock += p_stock
        products.append(
            {
                "pid": str(p.get("id") or ""),
                "name": str(p.get("title") or "")[:64],
                "status": str(p.get("status") or ""),
                "sku_count": len(skus),
                "stock": p_stock,
                "min_price_vnd": int(min(prices)) if prices else 0,
                "max_price_vnd": int(max(prices)) if prices else 0,
            }
        )
    return {
        "ok": True,
        "total_count": int((res.get("data") or {}).get("total_count") or len(products)),
        "total_stock": total_stock,
        "products": products,
    }


def get_d_shop_orders_summary(days: int = 7) -> dict[str, Any]:
    now_ts = int(time.time())
    start_ts = now_ts - max(1, int(days)) * 86400
    today_start_ts = int(datetime.now(VN_TZ).replace(hour=0, minute=0, second=0, microsecond=0).timestamp())

    all_orders: list[dict[str, Any]] = []
    next_token = ""
    total_all_time = 0
    for _ in range(5):
        qp: dict[str, Any] = {"page_size": 50, "sort_field": "create_time", "sort_order": "DESC"}
        if next_token:
            qp["page_token"] = next_token
        res = call_d_p0_api(
            "/order/202309/orders/search",
            method="POST",
            query_params=qp,
            json_body={"create_time_ge": start_ts, "create_time_lt": now_ts + 60},
            include_shop_cipher=True,
        )
        if not res.get("ok"):
            if all_orders:
                break
            return res
        data = res.get("data") or {}
        batch = data.get("orders") or []
        all_orders.extend(batch)
        next_token = str(data.get("next_page_token") or "")
        if not next_token or len(batch) < 50:
            break

    # Also grab all-time total count (lightweight page_size=1)
    tot_res = call_d_p0_api("/order/202309/orders/search", method="POST", query_params={"page_size": 1}, json_body={}, include_shop_cipher=True)
    if tot_res.get("ok"):
        total_all_time = int((tot_res.get("data") or {}).get("total_count") or len(all_orders))

    today_orders = today_gmv = today_cancelled = 0
    d7_orders = d7_gmv = d7_cancelled = 0
    pending_ship = in_transit = completed = 0
    status_counts: dict[str, int] = {}
    recent_orders: list[dict[str, Any]] = []

    for o in all_orders:
        st = str(o.get("status") or "").upper()
        status_counts[st] = status_counts.get(st, 0) + 1
        cts = int(o.get("create_time") or 0)
        pay = o.get("payment") or {}
        amt = _parse_vnd(pay.get("total_amount") or pay.get("sub_total") or 0)
        is_cancel = st in ("CANCELLED", "CANCELED")
        if is_cancel:
            d7_cancelled += 1
            if cts >= today_start_ts:
                today_cancelled += 1
        else:
            d7_orders += 1
            d7_gmv += amt
            if cts >= today_start_ts:
                today_orders += 1
                today_gmv += amt
        if st in ("AWAITING_SHIPMENT", "AWAITING_COLLECTION"):
            pending_ship += 1
        elif st == "IN_TRANSIT":
            in_transit += 1
        elif st in ("DELIVERED", "COMPLETED"):
            completed += 1

        if len(recent_orders) < 12:
            items = o.get("line_items") or []
            pkgs = o.get("packages") or []
            recent_orders.append(
                {
                    "order_id": str(o.get("id") or ""),
                    "status": st,
                    "amount_vnd": amt,
                    "item_count": len(items),
                    "first_item": str((items[0].get("product_name") if items else "") or "")[:48],
                    "package_id": str((pkgs[0].get("id") if pkgs else "") or ""),
                    "create_time_vn": datetime.fromtimestamp(cts, VN_TZ).strftime("%m-%d %H:%M") if cts > 0 else "",
                }
            )

    return {
        "ok": True,
        "days": days,
        "total_all_time": total_all_time,
        "today": {"orders": today_orders, "gmv_vnd": today_gmv, "cancelled": today_cancelled},
        "d7": {
            "orders": d7_orders,
            "gmv_vnd": d7_gmv,
            "aov_vnd": int(round(d7_gmv / d7_orders)) if d7_orders > 0 else 0,
            "cancelled": d7_cancelled,
        },
        "fulfillment": {
            "pending_shipment": pending_ship,
            "in_transit": in_transit,
            "completed": completed,
            "status_counts": status_counts,
        },
        "recent_orders": recent_orders,
    }


def get_d_shop_shipping_document(package_id: str, doc_type: str = "SHIPPING_LABEL") -> dict[str, Any]:
    return call_d_p0_api(
        f"/fulfillment/202309/packages/{package_id}/shipping_documents",
        method="GET",
        query_params={"document_type": doc_type, "document_size": "A6"},
        include_shop_cipher=True,
    )


def get_d_shop_affiliate_summary() -> dict[str, Any]:
    """Pull live Affiliate & Sample data from official 33-scope TikTok Shop P0 APIs (ZERO CAPTCHA)."""
    smp_res = call_d_p0_api(
        "/affiliate_seller/202508/sample_applications/search",
        method="POST",
        query_params={"page_size": 20},
        json_body={},
        include_shop_cipher=True,
    )
    aff_ord_res = call_d_p0_api(
        "/affiliate_seller/202410/orders/search",
        method="POST",
        query_params={"page_size": 20},
        json_body={},
        include_shop_cipher=True,
    )
    open_res = call_d_p0_api(
        "/affiliate_seller/202412/open_collaborations/search",
        method="POST",
        query_params={"page_size": 20},
        json_body={},
        include_shop_cipher=True,
    )
    target_res = call_d_p0_api(
        "/affiliate_seller/202508/target_collaborations/search",
        method="POST",
        query_params={"page_size": 20},
        json_body={"collaboration_status": "ONGOING"},
        include_shop_cipher=True,
    )

    raw_samples = ((smp_res.get("data") or {}).get("sample_applications") or []) if smp_res.get("ok") else []
    samples_list: list[dict[str, Any]] = []
    pending_cnt = 0
    completed_cnt = 0
    for s in raw_samples:
        st = str(s.get("status") or "").upper()
        if st in ("PENDING", "TO_REVIEW", "WAIT_APPROVE"):
            pending_cnt += 1
        elif st == "COMPLETED":
            completed_cnt += 1
        cr = s.get("creator") or {}
        pr = s.get("product") or {}
        gmv_amt = _parse_vnd((cr.get("gmv") or {}).get("amount"))
        samples_list.append({
            "application_id": str(s.get("id") or ""),
            "status": st,
            "is_approvable": bool(s.get("is_approvable")),
            "username": str(cr.get("username") or ""),
            "nickname": str(cr.get("nickname") or ""),
            "level": str(cr.get("creator_level") or ""),
            "followers": int(cr.get("follower_count") or 0),
            "fulfillment_pct": str(cr.get("fulfillment_percentage") or ""),
            "gmv_vnd": gmv_amt,
            "ec_video_view": int(cr.get("ec_video_view") or 0),
            "product_id": str(pr.get("id") or ""),
            "product_title": str(pr.get("title") or "")[:44],
            "sku_name": str(pr.get("sku_name") or "")[:24],
            "commission_rate": str(s.get("commission_rate") or ""),
        })

    return {
        "ok": any(x.get("ok") for x in (smp_res, aff_ord_res, open_res, target_res)),
        "live_from_api": True,
        "samples_total": int((smp_res.get("data") or {}).get("total_count") or len(raw_samples)) if smp_res.get("ok") else 0,
        "samples_pending": pending_cnt,
        "samples_completed": completed_cnt,
        "recent_samples": samples_list[:10],
        "affiliate_orders_total": int((aff_ord_res.get("data") or {}).get("total_count") or 0) if aff_ord_res.get("ok") else 0,
        "open_collaborations_total": int((open_res.get("data") or {}).get("total_count") or 0) if open_res.get("ok") else 0,
        "target_collaborations_ongoing": int((target_res.get("data") or {}).get("total_count") or 0) if target_res.get("ok") else 0,
    }


def review_d_sample_application(
    application_id: str,
    decision: str,
    reject_reason: str = "",
    *,
    confirmed_by_boss: bool = False,
) -> dict[str, Any]:
    """Mode A Hard-Locked Official Sample Review API (NEVER runs without confirmed_by_boss=True!)."""
    if not confirmed_by_boss:
        raise PermissionError("模式 A 安全锁：D 店官方 API 批样/拒样必须由老板确认 (confirmed_by_boss=True) 才允许执行！")
    act = str(decision or "").upper().strip()
    if act not in ("APPROVE", "REJECT"):
        raise ValueError("decision must be APPROVE or REJECT")
    body: dict[str, Any] = {"review_result": act}
    if act == "REJECT" and reject_reason:
        body["reject_reason"] = reject_reason
    return call_d_p0_api(
        f"/affiliate_seller/202508/sample_applications/{application_id}/review",
        method="POST",
        json_body=body,
        include_shop_cipher=True,
    )


def get_d_shop_video_and_product_analytics(days: int = 7) -> dict[str, Any]:
    """Pull official 7-day Shop, Video (202605), and Product (202405) funnel analytics."""
    today = datetime.now(VN_TZ).date()
    start_s = (today - timedelta(days=max(1, int(days)))).isoformat()
    end_s = today.isoformat()

    vid_res = call_d_p0_api(
        "/analytics/202605/shop_videos/performance",
        method="GET",
        query_params={"start_date_ge": start_s, "end_date_lt": end_s, "page_size": 10, "currency": "LOCAL"},
        include_shop_cipher=True,
    )
    prod_res = call_d_p0_api(
        "/analytics/202405/shop_products/performance",
        method="GET",
        query_params={"start_date_ge": start_s, "end_date_lt": end_s, "page_size": 10, "currency": "LOCAL"},
        include_shop_cipher=True,
    )

    raw_vids = ((vid_res.get("data") or {}).get("videos") or []) if vid_res.get("ok") else []
    top_videos: list[dict[str, Any]] = []
    vid_gmv_sum = 0
    for v in raw_vids:
        gmv = _parse_vnd((v.get("attributed_gmv") or {}).get("amount"))
        vid_gmv_sum += gmv
        cr = v.get("creator") or {}
        try:
            ctr_pct = round(float(v.get("click_through_rate") or 0) * 100.0, 2)
        except Exception:
            ctr_pct = 0.0
        top_videos.append({
            "video_id": str(v.get("id") or ""),
            "title": str(v.get("title") or "")[:44],
            "creator": str(cr.get("user_name") or cr.get("nick_name") or ""),
            "author_type": str(cr.get("author_type") or ""),
            "gmv_vnd": gmv,
            "ctr_pct": ctr_pct,
            "views": int(v.get("views") or 0),
            "orders": int(v.get("sku_orders") or v.get("orders") or 0),
            "avg_customers": int(v.get("avg_customers") or 0),
            "likes": int(v.get("likes") or 0),
        })

    raw_prods = ((prod_res.get("data") or {}).get("products") or []) if prod_res.get("ok") else []
    top_products: list[dict[str, Any]] = []
    for p in raw_prods[:8]:
        try:
            ctr_pct = round(float(p.get("click_through_rate") or 0) * 100.0, 2)
        except Exception:
            ctr_pct = 0.0
        top_products.append({
            "pid": str(p.get("id") or ""),
            "gmv_vnd": _parse_vnd((p.get("gmv") or {}).get("amount")),
            "orders": int(p.get("orders") or 0),
            "units_sold": int(p.get("units_sold") or 0),
            "ctr_pct": ctr_pct,
        })

    return {
        "ok": bool(vid_res.get("ok") or prod_res.get("ok")),
        "live_from_api": True,
        "days": days,
        "videos_total": int((vid_res.get("data") or {}).get("total_count") or len(raw_vids)) if vid_res.get("ok") else 0,
        "videos_latest_date": str((vid_res.get("data") or {}).get("latest_available_date") or "") if vid_res.get("ok") else "",
        "videos_top_gmv_vnd": vid_gmv_sum,
        "top_videos": top_videos[:10],
        "products_analytics_total": int((prod_res.get("data") or {}).get("total_count") or len(raw_prods)) if prod_res.get("ok") else 0,
        "top_products": top_products,
    }


def get_d_shop_promotions_and_finance() -> dict[str, Any]:
    """Pull live ongoing Promotions, Finance Statements, and Return/Refund counts."""
    promo_res = call_d_p0_api(
        "/promotion/202309/activities/search",
        method="POST",
        json_body={"status": "ONGOING", "page_size": 20},
        include_shop_cipher=True,
    )
    fin_res = call_d_p0_api(
        "/finance/202309/statements",
        method="GET",
        query_params={"page_size": 5, "sort_field": "statement_time", "sort_order": "DESC"},
        include_shop_cipher=True,
    )
    ret_res = call_d_p0_api(
        "/return_refund/202309/returns/search",
        method="POST",
        query_params={"page_size": 10},
        json_body={},
        include_shop_cipher=True,
    )

    acts = ((promo_res.get("data") or {}).get("activities") or []) if promo_res.get("ok") else []
    promos = [
        {"id": str(a.get("id") or ""), "title": str(a.get("title") or "")[:40], "type": str(a.get("activity_type") or ""), "status": str(a.get("status") or "")}
        for a in acts[:10]
    ]
    stmts = ((fin_res.get("data") or {}).get("statements") or []) if fin_res.get("ok") else []
    settled_sum = sum(_parse_vnd(s.get("settlement_amount")) for s in stmts)
    revenue_sum = sum(_parse_vnd(s.get("revenue_amount")) for s in stmts)

    return {
        "ok": any(x.get("ok") for x in (promo_res, fin_res, ret_res)),
        "promotions_ongoing_count": int((promo_res.get("data") or {}).get("total_count") or len(acts)) if promo_res.get("ok") else 0,
        "promotions": promos,
        "finance_statements_count": len(stmts),
        "finance_recent_settled_vnd": settled_sum,
        "finance_recent_revenue_vnd": revenue_sum,
        "returns_total": int((ret_res.get("data") or {}).get("total_count") or 0) if ret_res.get("ok") else 0,
    }


def get_d_shop_api_status() -> dict[str, Any]:
    """100% masked, secret-free readiness & authorization status for :8788 console."""
    sec = load_secrets()
    p0 = sec.get("p0_tiktok_shop_partner") or {}
    app = ((p0.get("apps") or {}).get("oms_erp") or {})
    tok = app.get("oauth_token") or {}
    exp_ts = tok.get("access_token_expire_in")
    rt_exp_ts = tok.get("refresh_token_expire_in")
    days_left = round((exp_ts - time.time()) / 86400.0, 1) if isinstance(exp_ts, (int, float)) and exp_ts > 0 else None
    rt_year = datetime.fromtimestamp(int(rt_exp_ts), timezone.utc).year if isinstance(rt_exp_ts, (int, float)) and rt_exp_ts > 0 else None
    p1 = sec.get("p1_marketing_api") or {}
    p2 = sec.get("p2_tiktok_developers") or {}
    return {
        "ok": True,
        "shop_id": D_SHOP_ID,
        "shop_name": D_SHOP_NAME,
        "shop_code": D_SHOP_CODE,
        "seller_region": "CN_CROSS_BORDER_TO_VN",
        "partner_id": p0.get("partner_id", D_SHOP_ID),
        "p0_oms_erp": {
            "name": app.get("name", "JackCao D-Shop In-House OMS"),
            "service_id": app.get("service_id", "7724540019369953032"),
            "app_key": app.get("app_key", "6mcg3sd6ctehe"),
            "has_secret": bool(app.get("app_secret")),
            "authorized": bool(tok.get("access_token")),
            "has_refresh_token": bool(tok.get("refresh_token")),
            "has_shop_cipher": bool(app.get("shop_cipher")),
            "token_days_left": days_left,
            "refresh_token_valid_until_year": rt_year,
            "auto_refresh_enabled": True,
            "scopes_count": len(tok.get("granted_scopes") or []) or int(app.get("scopes_count") or 26),
            "auth_link": app.get("auth_link", "https://services.tiktokshop.com/open/authorize?service_id=7724540019369953032"),
        },
        "p1_marketing_api": {
            "app_name": p1.get("app_name", "JackCao D-Shop Ads v1.3"),
            "app_id": p1.get("app_id", ""),
            "status": p1.get("status", "Applying"),
        },
        "p2_video_publisher": {
            "app_name": p2.get("app_name", "JackCao D-Shop Video Publisher"),
            "app_id": p2.get("app_id", ""),
            "status": p2.get("status", "Applying"),
            "publisher_url": "https://jackcao.vnoms88.cfd/publisher",
        },
        "updated_at_vn": now_vn_str(),
    }


def _probe_d_p2_health() -> dict[str, Any]:
    code, data = _http_json("https://jackcao.vnoms88.cfd/api/tiktok/health", method="GET", timeout=6)
    return {
        "ok": code == 200 and bool(data.get("ok")),
        "http_status": code,
        "configured": bool(data.get("configured")),
        "client_key_prefix": str(data.get("client_key_prefix") or ""),
    }


def load_cached_d_shop_dashboard(max_age_s: int = 180, force_refresh: bool = False) -> dict[str, Any]:
    if not force_refresh and DASHBOARD_CACHE_PATH.exists():
        try:
            cached = json.loads(DASHBOARD_CACHE_PATH.read_text(encoding="utf-8-sig"))
            if (time.time() - float(cached.get("_cached_ts") or 0)) < max_age_s:
                return cached
        except Exception:
            pass

    status = get_d_shop_api_status()
    p0a = status.get("p0_oms_erp") or {}
    p2_live = _probe_d_p2_health()

    dashboard: dict[str, Any] = {
        "ok": True,
        "shop_id": D_SHOP_ID,
        "shop_name": D_SHOP_NAME,
        "shop_code": D_SHOP_CODE,
        "ddingerp_synced": True,
        "ddingerp_url": "https://vnoms88.cfd/#/shops",
        "data_source": "LOCAL_FALLBACK",
        "official_p0_live": False,
        "api_status": status,
        "p2_health": p2_live,
        "warehouses": [{"id": D_DEFAULT_WAREHOUSE_ID, "name": D_DEFAULT_WAREHOUSE_NAME, "effect_status": "ENABLED", "is_default": True}],
        "orders": {
            "total_all_time": 0,
            "today": {"orders": 0, "gmv_vnd": 0, "cancelled": 0},
            "d7": {"orders": 0, "gmv_vnd": 0, "aov_vnd": 0, "cancelled": 0},
            "fulfillment": {"pending_shipment": 0, "in_transit": 0, "completed": 0, "status_counts": {}},
            "recent_orders": [],
            "live_from_api": False,
        },
        "products": {"count": 0, "total_stock": 0, "items": [], "live_from_api": False},
        "affiliate": {"samples_total": 0, "samples_pending": 0, "samples_completed": 0, "recent_samples": [], "affiliate_orders_total": 0, "open_collaborations_total": 0, "target_collaborations_ongoing": 0, "live_from_api": False},
        "analytics": {"videos_total": 0, "videos_top_gmv_vnd": 0, "top_videos": [], "top_products": [], "live_from_api": False},
        "ops_extras": {"promotions_ongoing_count": 0, "promotions": [], "finance_recent_settled_vnd": 0, "finance_recent_revenue_vnd": 0, "returns_total": 0},
        "updated_at_vn": now_vn_str(),
        "_cached_ts": time.time(),
    }

    if p0a.get("authorized"):
        ensure_fresh_d_p0_token("oms_erp")
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            f_ord = pool.submit(get_d_shop_orders_summary, 7)
            f_prod = pool.submit(search_d_shop_products, 50, "ACTIVATE")
            f_wh = pool.submit(get_d_shop_warehouses)
            f_aff = pool.submit(get_d_shop_affiliate_summary)
            f_ana = pool.submit(get_d_shop_video_and_product_analytics, 7)
            f_ext = pool.submit(get_d_shop_promotions_and_finance)
            ord_res = f_ord.result()
            prod_res = f_prod.result()
            wh_res = f_wh.result()
            aff_res = f_aff.result()
            ana_res = f_ana.result()
            ext_res = f_ext.result()

        if ord_res.get("ok"):
            dashboard["orders"] = {
                "total_all_time": ord_res["total_all_time"],
                "today": ord_res["today"],
                "d7": ord_res["d7"],
                "fulfillment": ord_res["fulfillment"],
                "recent_orders": ord_res["recent_orders"],
                "live_from_api": True,
            }
            dashboard["official_p0_live"] = True
            dashboard["data_source"] = "OFFICIAL_TIKTOK_SHOP_P0_API_LIVE"

        if prod_res.get("ok"):
            dashboard["products"] = {
                "count": prod_res["total_count"],
                "total_stock": prod_res["total_stock"],
                "items": prod_res["products"],
                "live_from_api": True,
            }
            dashboard["official_p0_live"] = True
            dashboard["data_source"] = "OFFICIAL_TIKTOK_SHOP_P0_API_LIVE"

        if wh_res.get("ok") and wh_res.get("warehouses"):
            dashboard["warehouses"] = wh_res["warehouses"]
        if aff_res.get("ok"):
            dashboard["affiliate"] = aff_res
        if ana_res.get("ok"):
            dashboard["analytics"] = ana_res
        if ext_res.get("ok"):
            dashboard["ops_extras"] = ext_res

        dashboard["api_status"] = get_d_shop_api_status()

    try:
        tmp = DASHBOARD_CACHE_PATH.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(dashboard, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(DASHBOARD_CACHE_PATH)
    except Exception:
        pass
    return dashboard


if __name__ == "__main__":
    print(json.dumps(get_d_shop_api_status(), ensure_ascii=False, indent=2))
