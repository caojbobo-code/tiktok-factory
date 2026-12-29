#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
B-Shop (`Kim Cát Tâm Điện`, Local VN, shop_id=7494953502464379278, shop_code=VNLCNYW2NE)
Official TikTok Shop P0 Console & Samples API Client (`engine/b_shop_p0_official_api.py`).

Uses the dedicated isolated Custom App:
  - App Name: `KimCat B-Shop Console & Samples`
  - Service ID: `7724597845596620551` | App Key: `6mcqcdunr9640`
  - Redirect URL: `https://kimcat.vnoms88.cfd/oauth/callback`
  - 100% isolated from Singapore `DDingERP Pro` (`6mb70go5qq2n1`) — ZERO token refresh contention!

Unlocks ZERO-CAPTCHA official APIs for B-shop:
  - Pending Sample Applications (`POST /affiliate_seller/202508/sample_applications/search`)
  - Mode A Boss-Confirmed Sample Review (`POST /affiliate_seller/202507/sample_applications/{id}/review`)
  - Affiliate Orders (`POST /affiliate_seller/202410/orders/search`) & Open/Target Collaborations
  - Shoppable Video Performance (`GET /analytics/202605/shop_videos/performance`) & Product Funnel
  - Live Orders, Products, Ongoing Promotions, Finance Statements & Returns

Security Guardrails:
  - L0 Shop Lock: Strictly B-shop (`7494953502464379278`) ONLY — NEVER touches C-shop (`7495154641057121753`).
  - Mode A Lock: `review_b_sample_application` raises `PermissionError` unless `confirmed_by_boss=True`.
  - ZERO plaintext secrets, access tokens, or refresh tokens in any output or cache.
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
SECRETS_PATH = ROOT / "config" / "tiktok_api_secrets.json"
DASHBOARD_CACHE_PATH = ROOT / "config" / "b_shop_p0_dashboard_cache.json"
VN_TZ = timezone(timedelta(hours=7))

B_SHOP_ID = "7494953502464379278"
B_SHOP_NAME = "Kim Cát Tâm Điện"
B_SHOP_CODE = "VNLCNYW2NE"
C_SHOP_ID = "7495154641057121753"

TIKTOK_SHOP_AUTH_BASE = "https://auth.tiktok-shops.com"
TIKTOK_SHOP_API_BASE = "https://open-api.tiktokglobalshop.com"


def now_vn_str() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def assert_b_shop_only(shop_id: str | None = None) -> str:
    sid = str(shop_id or B_SHOP_ID).strip()
    if sid == C_SHOP_ID or sid != B_SHOP_ID:
        raise PermissionError(f"L0 隔离锁：b_shop_p0_official_api 仅允许操作 B 店 ({B_SHOP_ID})，禁止触碰 {sid}！")
    return sid


def load_secrets() -> dict[str, Any]:
    if not SECRETS_PATH.exists():
        return {}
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


_KEEPALIVE_SESSION: Any = None


def _get_keepalive_session():
    global _KEEPALIVE_SESSION
    if _KEEPALIVE_SESSION is None:
        import requests  # type: ignore
        from requests.adapters import HTTPAdapter  # type: ignore

        s = requests.Session()
        adapter = HTTPAdapter(pool_connections=16, pool_maxsize=16, max_retries=0)
        s.mount("https://", adapter)
        s.mount("http://", adapter)
        _KEEPALIVE_SESSION = s
    return _KEEPALIVE_SESSION


def _http_json(
    url: str,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
    timeout: int = 25,
) -> tuple[int, dict[str, Any]]:
    hdrs = {"User-Agent": "KimCat-BShop-Console/1.0", "Connection": "keep-alive"}
    if headers:
        hdrs.update(headers)
    try:
        import requests  # type: ignore

        sess = _get_keepalive_session()
        last_err: Exception | None = None
        for attempt in range(2):
            try:
                resp = sess.request(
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
                    time.sleep(0.4)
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


def _get_app(sec: dict[str, Any], app_slot: str = "console_samples") -> dict[str, Any]:
    apps = ((sec.get("p0_tiktok_shop_partner") or {}).get("apps") or {})
    if app_slot not in apps:
        raise ValueError(f"Missing B-shop P0 app_slot: {app_slot}")
    app = apps[app_slot]
    assert_b_shop_only(app.get("shop_id") or B_SHOP_ID)
    return app


def refresh_b_p0_token(app_slot: str = "console_samples") -> dict[str, Any]:
    sec = load_secrets()
    app = _get_app(sec, app_slot)
    app_key = str(app.get("app_key") or "").strip()
    app_secret = str(app.get("app_secret") or "").strip()
    tok = app.get("oauth_token") or {}
    refresh_token = str(tok.get("refresh_token") or "").strip()
    if not app_key or not app_secret or not refresh_token:
        return {"ok": False, "error": f"Missing B-shop P0 credentials or refresh_token for {app_slot}"}

    qs = urllib.parse.urlencode(
        {
            "app_key": app_key,
            "app_secret": app_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }
    )
    status, resp = _http_json(f"{TIKTOK_SHOP_AUTH_BASE}/api/v2/token/refresh?{qs}", method="GET")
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


def ensure_fresh_b_p0_token(app_slot: str = "console_samples", min_ttl_s: int = 43200) -> dict[str, Any]:
    sec = load_secrets()
    try:
        app = _get_app(sec, app_slot)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    tok = app.get("oauth_token") or {}
    if not tok.get("access_token"):
        return {"ok": False, "authorized": False, "error": f"B-shop {app_slot} not yet authorized"}
    exp = tok.get("access_token_expire_in")
    if isinstance(exp, (int, float)) and exp > 0 and (exp - time.time()) < min_ttl_s and tok.get("refresh_token"):
        return refresh_b_p0_token(app_slot)
    return {"ok": True, "authorized": True, "refreshed": False}


def call_b_p0_api(
    path: str,
    method: str = "GET",
    query_params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
    include_shop_cipher: bool = True,
    app_slot: str = "console_samples",
) -> dict[str, Any]:
    sec = load_secrets()
    app = _get_app(sec, app_slot)
    app_key = str(app.get("app_key") or "").strip()
    app_secret = str(app.get("app_secret") or "").strip()
    tok = app.get("oauth_token") or {}
    access_token = str(tok.get("access_token") or "").strip()
    if not app_key or not app_secret or not access_token:
        return {"ok": False, "error": f"B-shop {app_slot} not yet authorized"}

    params = dict(query_params or {})
    params["app_key"] = app_key
    params["timestamp"] = str(int(time.time()))
    if include_shop_cipher and app.get("shop_cipher") and "shop_cipher" not in params:
        params["shop_cipher"] = str(app["shop_cipher"])

    body_str = json.dumps(json_body, ensure_ascii=False, separators=(",", ":")) if json_body is not None else ""
    params["sign"] = sign_tiktok_shop_request(path, params, app_secret, body_str=body_str)

    qs = urllib.parse.urlencode(params)
    url = f"{TIKTOK_SHOP_API_BASE}{path}?{qs}"
    headers = {"x-tts-access-token": access_token, "Content-Type": "application/json"}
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


def get_all_b_pending_sample_applications(max_pages: int = 10) -> dict[str, Any]:
    """Fetch ALL pending B-shop free sample applications via Official 202508 API (ZERO browser · ZERO CAPTCHA!)."""
    ensure_fresh_b_p0_token("console_samples")
    all_apps: list[dict[str, Any]] = []
    next_token = ""
    total_count = 0
    for _ in range(max_pages):
        qp: dict[str, Any] = {"page_size": 50}
        if next_token:
            qp["page_token"] = next_token
        r = call_b_p0_api(
            "/affiliate_seller/202508/sample_applications/search",
            method="POST",
            query_params=qp,
            json_body={"status": "PENDING"},
            include_shop_cipher=True,
        )
        if not r.get("ok"):
            if all_apps:
                break
            # Fallback without status filter in case status enum differs
            r2 = call_b_p0_api(
                "/affiliate_seller/202508/sample_applications/search",
                method="POST",
                query_params=qp,
                json_body={},
                include_shop_cipher=True,
            )
            if not r2.get("ok"):
                return r
            r = r2
        data = r.get("data") or {}
        total_count = int(data.get("total_count") or total_count)
        batch = data.get("sample_applications") or []
        all_apps.extend(batch)
        next_token = str(data.get("next_page_token") or "")
        if not next_token or not batch:
            break
    # Filter strictly to pending / approvable items if unfiltered fallback was used
    pending_only = [
        a for a in all_apps
        if str(a.get("status") or "").upper() in ("PENDING", "TO_REVIEW", "WAIT_APPROVE", "AWAITING_APPROVAL")
    ]
    return {
        "ok": True,
        "total_api_count": total_count or len(pending_only),
        "pending_count": len(pending_only),
        "all_fetched_count": len(all_apps),
        "sample_applications": pending_only if pending_only else all_apps,
    }


def get_b_pending_sample_count_fast() -> int | None:
    """Single-call (<0.4s) exact pending sample application count for instant post-review verification."""
    ensure_fresh_b_p0_token("console_samples")
    r = call_b_p0_api(
        "/affiliate_seller/202508/sample_applications/search",
        method="POST",
        query_params={"page_size": 1},
        json_body={"status": "PENDING"},
        include_shop_cipher=True,
    )
    if r.get("ok"):
        return int((r.get("data") or {}).get("total_count") or 0)
    return None


def review_b_sample_application(
    application_id: str,
    decision: str,
    reject_reason: str = "",
    *,
    confirmed_by_boss: bool = False,
) -> dict[str, Any]:
    """Mode A Hard-Locked Official B-Shop Sample Review API (`202507` · 0 CAPTCHA · <0.5s · NEVER runs without confirmed_by_boss=True!)."""
    if not confirmed_by_boss:
        raise PermissionError("模式 A 安全锁：B 店官方 API 批样/拒样必须由老板勾选确认 (confirmed_by_boss=True) 才允许执行！")
    act = str(decision or "").upper().strip()
    if act not in ("APPROVE", "REJECT"):
        raise ValueError("decision must be APPROVE or REJECT")
    ensure_fresh_b_p0_token("console_samples")
    body: dict[str, Any] = {"review_result": act}
    if act == "REJECT":
        allowed_reasons = {"NOT_MATCH", "OFFLINE", "OUT_OF_STOCK", "OTHER"}
        rr = str(reject_reason or "").upper().strip()
        body["reject_reason"] = rr if rr in allowed_reasons else "NOT_MATCH"
    return call_b_p0_api(
        f"/affiliate_seller/202507/sample_applications/{application_id}/review",
        method="POST",
        json_body=body,
        include_shop_cipher=True,
    )


def get_b_shop_affiliate_summary() -> dict[str, Any]:
    def _pull_smp():
        r = call_b_p0_api(
            "/affiliate_seller/202508/sample_applications/search",
            method="POST",
            query_params={"page_size": 50},
            json_body={"status": "PENDING"},
            include_shop_cipher=True,
        )
        if not r.get("ok"):
            r = call_b_p0_api(
                "/affiliate_seller/202508/sample_applications/search",
                method="POST",
                query_params={"page_size": 50},
                json_body={},
                include_shop_cipher=True,
            )
        return r

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        f_smp = pool.submit(_pull_smp)
        f_ord = pool.submit(call_b_p0_api, "/affiliate_seller/202410/orders/search", "POST", {"page_size": 20}, {}, True)
        f_opn = pool.submit(call_b_p0_api, "/affiliate_seller/202412/open_collaborations/search", "POST", {"page_size": 20}, {}, True)
        f_tgt = pool.submit(call_b_p0_api, "/affiliate_seller/202508/target_collaborations/search", "POST", {"page_size": 20}, {"collaboration_status": "ONGOING"}, True)
        smp_res, aff_ord_res, open_res, target_res = f_smp.result(), f_ord.result(), f_opn.result(), f_tgt.result()

    raw_samples = ((smp_res.get("data") or {}).get("sample_applications") or []) if smp_res.get("ok") else []
    samples_list: list[dict[str, Any]] = []
    pending_cnt = 0
    for s in raw_samples:
        st = str(s.get("status") or "").upper()
        if st in ("PENDING", "TO_REVIEW", "WAIT_APPROVE", "AWAITING_APPROVAL"):
            pending_cnt += 1
        cr = s.get("creator") or {}
        pr = s.get("product") or {}
        samples_list.append({
            "application_id": str(s.get("id") or ""),
            "status": st,
            "is_approvable": bool(s.get("is_approvable")),
            "username": str(cr.get("username") or ""),
            "nickname": str(cr.get("nickname") or ""),
            "level": str(cr.get("creator_level") or ""),
            "followers": int(cr.get("follower_count") or 0),
            "fulfillment_pct": str(cr.get("fulfillment_percentage") or ""),
            "gmv_vnd": _parse_vnd((cr.get("gmv") or {}).get("amount")),
            "ec_video_view": int(cr.get("ec_video_view") or 0),
            "product_id": str(pr.get("id") or ""),
            "product_title": str(pr.get("title") or "")[:44],
            "sku_name": str(pr.get("sku_name") or "")[:24],
            "commission_rate": str(s.get("commission_rate") or ""),
        })

    smp_total = int((smp_res.get("data") or {}).get("total_count") or len(raw_samples)) if smp_res.get("ok") else 0
    return {
        "ok": any(x.get("ok") for x in (smp_res, aff_ord_res, open_res, target_res)),
        "live_from_api": True,
        "samples_total": smp_total,
        "samples_pending": smp_total if pending_cnt > 0 else pending_cnt,
        "recent_samples": samples_list[:12],
        "affiliate_orders_total": int((aff_ord_res.get("data") or {}).get("total_count") or 0) if aff_ord_res.get("ok") else 0,
        "open_collaborations_total": int((open_res.get("data") or {}).get("total_count") or 0) if open_res.get("ok") else 0,
        "target_collaborations_ongoing": int((target_res.get("data") or {}).get("total_count") or 0) if target_res.get("ok") else 0,
    }


def get_b_shop_video_and_product_analytics(days: int = 7) -> dict[str, Any]:
    today = datetime.now(VN_TZ).date()
    start_s = (today - timedelta(days=max(1, int(days)))).isoformat()
    end_s = today.isoformat()

    vid_res = call_b_p0_api(
        "/analytics/202605/shop_videos/performance",
        method="GET",
        query_params={"start_date_ge": start_s, "end_date_lt": end_s, "page_size": 10, "currency": "LOCAL"},
        include_shop_cipher=True,
    )
    prod_res = call_b_p0_api(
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


def get_b_shop_orders_and_extras(days: int = 7) -> dict[str, Any]:
    now_ts = int(time.time())
    start_ts = now_ts - max(1, int(days)) * 86400
    today_start_ts = int(datetime.now(VN_TZ).replace(hour=0, minute=0, second=0, microsecond=0).timestamp())

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        f_ord = pool.submit(call_b_p0_api, "/order/202309/orders/search", "POST", {"page_size": 50, "sort_field": "create_time", "sort_order": "DESC"}, {"create_time_ge": start_ts, "create_time_lt": now_ts + 60}, True)
        f_prm = pool.submit(call_b_p0_api, "/promotion/202309/activities/search", "POST", None, {"status": "ONGOING", "page_size": 20}, True)
        f_fin = pool.submit(call_b_p0_api, "/finance/202309/statements", "GET", {"page_size": 5, "sort_field": "statement_time", "sort_order": "DESC"}, None, True)
        f_ret = pool.submit(call_b_p0_api, "/return_refund/202309/returns/search", "POST", {"page_size": 10}, {}, True)
        ord_res, promo_res, fin_res, ret_res = f_ord.result(), f_prm.result(), f_fin.result(), f_ret.result()

    orders_raw = ((ord_res.get("data") or {}).get("orders") or []) if ord_res.get("ok") else []
    today_orders = today_gmv = pending_ship = 0
    for o in orders_raw:
        st = str(o.get("status") or "").upper()
        cts = int(o.get("create_time") or 0)
        amt = _parse_vnd((o.get("payment") or {}).get("total_amount"))
        if st not in ("CANCELLED", "CANCELED") and cts >= today_start_ts:
            today_orders += 1
            today_gmv += amt
        if st in ("AWAITING_SHIPMENT", "AWAITING_COLLECTION"):
            pending_ship += 1

    acts = ((promo_res.get("data") or {}).get("activities") or []) if promo_res.get("ok") else []
    stmts = ((fin_res.get("data") or {}).get("statements") or []) if fin_res.get("ok") else []
    settled_sum = sum(_parse_vnd(s.get("settlement_amount")) for s in stmts)

    return {
        "ok": any(x.get("ok") for x in (ord_res, promo_res, fin_res, ret_res)),
        "orders_7d_total": int((ord_res.get("data") or {}).get("total_count") or len(orders_raw)) if ord_res.get("ok") else 0,
        "today_orders": today_orders,
        "today_gmv_vnd": today_gmv,
        "pending_shipment": pending_ship,
        "promotions_ongoing_count": int((promo_res.get("data") or {}).get("total_count") or len(acts)) if promo_res.get("ok") else 0,
        "promotions": [
            {"id": str(a.get("id") or ""), "title": str(a.get("title") or "")[:40], "type": str(a.get("activity_type") or "")}
            for a in acts[:10]
        ],
        "finance_statements_count": len(stmts),
        "finance_recent_settled_vnd": settled_sum,
        "returns_total": int((ret_res.get("data") or {}).get("total_count") or 0) if ret_res.get("ok") else 0,
    }


def get_b_shop_p0_status() -> dict[str, Any]:
    """100% masked, secret-free readiness status."""
    sec = load_secrets()
    p0 = sec.get("p0_tiktok_shop_partner") or {}
    app = ((p0.get("apps") or {}).get("console_samples") or {})
    tok = app.get("oauth_token") or {}
    exp_ts = tok.get("access_token_expire_in")
    rt_exp_ts = tok.get("refresh_token_expire_in")
    days_left = round((exp_ts - time.time()) / 86400.0, 1) if isinstance(exp_ts, (int, float)) and exp_ts > 0 else None
    rt_year = datetime.fromtimestamp(int(rt_exp_ts), timezone.utc).year if isinstance(rt_exp_ts, (int, float)) and rt_exp_ts > 0 else None
    return {
        "ok": True,
        "shop_id": B_SHOP_ID,
        "shop_name": B_SHOP_NAME,
        "shop_code": app.get("shop_code", B_SHOP_CODE),
        "isolated_from_ddingerp": True,
        "app_name": app.get("name", "KimCat B-Shop Console & Samples"),
        "service_id": app.get("service_id", "7724597845596620551"),
        "app_key": app.get("app_key", "6mcqcdunr9640"),
        "authorized": bool(tok.get("access_token")),
        "has_refresh_token": bool(tok.get("refresh_token")),
        "has_shop_cipher": bool(app.get("shop_cipher")),
        "token_days_left": days_left,
        "refresh_token_valid_until_year": rt_year,
        "scopes_count": len(tok.get("granted_scopes") or []) or int(app.get("scopes_count") or 0),
        "auto_refresh_enabled": True,
        "updated_at_vn": now_vn_str(),
    }


def load_cached_b_shop_p0_dashboard(max_age_s: int = 180, force_refresh: bool = False) -> dict[str, Any]:
    if not force_refresh and DASHBOARD_CACHE_PATH.exists():
        try:
            cached = json.loads(DASHBOARD_CACHE_PATH.read_text(encoding="utf-8-sig"))
            if (time.time() - float(cached.get("_cached_ts") or 0)) < max_age_s:
                return cached
        except Exception:
            pass

    st = get_b_shop_p0_status()
    dash: dict[str, Any] = {
        "ok": True,
        "shop_id": B_SHOP_ID,
        "shop_name": B_SHOP_NAME,
        "official_p0_live": False,
        "api_status": st,
        "affiliate": {"samples_pending": 0, "samples_total": 0, "recent_samples": [], "affiliate_orders_total": 0, "open_collaborations_total": 0, "target_collaborations_ongoing": 0},
        "analytics": {"videos_total": 0, "videos_top_gmv_vnd": 0, "top_videos": [], "top_products": []},
        "ops_extras": {"orders_7d_total": 0, "today_orders": 0, "today_gmv_vnd": 0, "pending_shipment": 0, "promotions_ongoing_count": 0, "promotions": [], "finance_recent_settled_vnd": 0, "returns_total": 0},
        "updated_at_vn": now_vn_str(),
        "_cached_ts": time.time(),
    }
    if st.get("authorized"):
        ensure_fresh_b_p0_token("console_samples")
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            f_aff = pool.submit(get_b_shop_affiliate_summary)
            f_ana = pool.submit(get_b_shop_video_and_product_analytics, 7)
            f_ext = pool.submit(get_b_shop_orders_and_extras, 7)
            aff_res = f_aff.result()
            ana_res = f_ana.result()
            ext_res = f_ext.result()
        if aff_res.get("ok"):
            dash["affiliate"] = aff_res
            dash["official_p0_live"] = True
        if ana_res.get("ok"):
            dash["analytics"] = ana_res
            dash["official_p0_live"] = True
        if ext_res.get("ok"):
            dash["ops_extras"] = ext_res
            dash["official_p0_live"] = True
        dash["api_status"] = get_b_shop_p0_status()

    try:
        tmp = DASHBOARD_CACHE_PATH.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(dash, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(DASHBOARD_CACHE_PATH)
    except Exception:
        pass
    return dash


if __name__ == "__main__":
    print(json.dumps(load_cached_b_shop_p0_dashboard(force_refresh=True), ensure_ascii=False, indent=2)[:2500])
