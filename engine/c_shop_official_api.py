#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
C-Shop (`Góc Nhà Của Nàng`, shop_id=7495154641057121753) Official TikTok API Client (P0 + P2).

Covers ONLY:
  - P0-A (`oms_erp`): TikTok Shop Partner Center `GocNha C-Shop Internal OMS`
    (Service ID: 7724225882109806343, App Key: 6mc7ouoehcd3p, 14/14 Active OMS/Fulfillment/Orders/Finance)
  - P0-B (`shoppable_video`): TikTok Shop Partner Center `GocNha C-Shop Shoppable Video`
    (Service ID: 7724054998649587463, App Key: 6mcfqu2m8qu8s, 13/13 Active creator.video.write / carousel / showcase + OMS)
  - P2 (`p2_tiktok_developers`): TikTok for Developers `GocNha C-Shop Video Publisher`
    (App ID: 7724381425270130709, Client Key: awp1fsb3p0zio055, Production · Live)

ABSOLUTE L0 GUARDRAILS:
  - ZERO Ads / Marketing API (`P1`) calls, URLs, or ad-account bindings for C-shop (`ADS_API_ALLOWED = False`).
  - ZERO plaintext secrets/tokens returned by any public status/snapshot function.
  - All secrets/tokens persist strictly in `.gitignore`-ignored `config/c_shop_api_secrets.json`.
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
SECRETS_PATH = ROOT / "config" / "c_shop_api_secrets.json"
DASHBOARD_CACHE_PATH = ROOT / "config" / "c_shop_api_dashboard_cache.json"
C_RESERVE_VAULT = Path(r"E:\TK_Video_Asset_Center\07_C_Shop_GocNha_Reserve_Vault")
VN_TZ = timezone(timedelta(hours=7))

C_SHOP_ID = "7495154641057121753"
C_SHOP_NAME = "Góc Nhà Của Nàng"
C_SHOP_CODE = "VNVNLCUUL4N8"
C_WAREHOUSE_ID = "7722401668760241928"
C_WAREHOUSE_NAME = "Kho Bình Dương Unitown"
ADS_API_ALLOWED = False

TIKTOK_SHOP_AUTH_BASE = "https://auth.tiktok-shops.com"
TIKTOK_SHOP_API_BASE = "https://open-api.tiktokglobalshop.com"
FORBIDDEN_ADS_KEYWORDS = (
    "business-api.tiktok.com",
    "/gmv_max/",
    "/campaign/",
    "/advertiser/",
    "ads.tiktok.com",
)


def now_vn_str() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def assert_c_shop_zero_ads(url: str = "", shop_id: str | None = None) -> None:
    """Hard L0 block: refuse any Ads/Marketing endpoint or non-C-shop mismatch."""
    if ADS_API_ALLOWED:
        raise PermissionError("L0 VIOLATION: C-shop ADS_API_ALLOWED must stay False forever.")
    low = (url or "").lower()
    for bad in FORBIDDEN_ADS_KEYWORDS:
        if bad in low:
            raise PermissionError(f"L0 VIOLATION: Refused Ads/Marketing URL on C-shop client: {bad}")
    if shop_id and str(shop_id).strip() != C_SHOP_ID:
        raise PermissionError(f"L0 VIOLATION: C-shop API client locked to {C_SHOP_ID}, got {shop_id}")


def mask_secret(val: str | None) -> str:
    s = str(val or "").strip()
    if not s:
        return ""
    if len(s) <= 8:
        return "***"
    return f"{s[:4]}...{s[-4:]} (len={len(s)})"


def load_secrets() -> dict[str, Any]:
    if not SECRETS_PATH.exists():
        return {"shop_id": C_SHOP_ID, "shop_name": C_SHOP_NAME, "ads_api_allowed": False}
    data = json.loads(SECRETS_PATH.read_text(encoding="utf-8-sig"))
    data["ads_api_allowed"] = False
    return data


def save_secrets(data: dict[str, Any]) -> None:
    data["ads_api_allowed"] = False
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
    assert_c_shop_zero_ads(url)
    hdrs = {"User-Agent": "GocNha-OMS-Client/2.0", "Connection": "keep-alive"}
    if headers:
        hdrs.update(headers)
    # Persistent HTTP Keep-Alive session (reuses TLS socket to open-api.tiktokglobalshop.com, ~2x faster!).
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


def _get_p0_app(sec: dict[str, Any], app_slot: str) -> dict[str, Any]:
    apps = ((sec.get("p0_tiktok_shop_partner") or {}).get("apps") or {})
    if app_slot not in apps:
        raise ValueError(f"Unknown P0 app_slot: {app_slot} (expected 'oms_erp' or 'shoppable_video')")
    return apps[app_slot]


def exchange_p0_auth_code(app_slot: str, auth_code: str) -> dict[str, Any]:
    """Exchange a fresh TikTok Shop Partner OAuth auth_code for long-lived access/refresh tokens."""
    sec = load_secrets()
    app = _get_p0_app(sec, app_slot)
    app_key = str(app.get("app_key") or "").strip()
    app_secret = str(app.get("app_secret") or "").strip()
    if not app_key or not app_secret:
        return {"ok": False, "error": f"Missing app_key or app_secret for {app_slot}"}

    qs = urllib.parse.urlencode(
        {
            "app_key": app_key,
            "app_secret": app_secret,
            "auth_code": auth_code.strip(),
            "grant_type": "authorized_code",
        }
    )
    url = f"{TIKTOK_SHOP_AUTH_BASE}/api/v2/token/get?{qs}"
    status, resp = _http_json(url, method="GET")
    if status != 200 or resp.get("code") != 0:
        return {"ok": False, "http_status": status, "code": resp.get("code"), "message": resp.get("message") or str(resp)[:240]}

    data = resp.get("data") or {}
    tok_record = {
        "access_token": data.get("access_token", ""),
        "refresh_token": data.get("refresh_token", ""),
        "access_token_expire_in": data.get("access_token_expire_in"),
        "refresh_token_expire_in": data.get("refresh_token_expire_in"),
        "open_id": data.get("open_id", ""),
        "seller_name": data.get("seller_name", ""),
        "seller_base_region": data.get("seller_base_region", ""),
        "user_type": data.get("user_type"),
        "granted_scopes": data.get("granted_scopes") or [],
        "obtained_at_vn": now_vn_str(),
    }
    app["oauth_token"] = tok_record
    save_secrets(sec)

    # Immediately verify authorized shops & capture shop_cipher if seller token
    shops_res = get_authorized_shops(app_slot)
    return {
        "ok": True,
        "app_slot": app_slot,
        "app_key": app_key,
        "seller_name": tok_record["seller_name"],
        "seller_base_region": tok_record["seller_base_region"],
        "user_type": tok_record["user_type"],
        "granted_scopes_count": len(tok_record["granted_scopes"]),
        "authorized_shops": shops_res.get("shops", []) if shops_res.get("ok") else [],
        "shops_verify_ok": bool(shops_res.get("ok")),
    }


def refresh_p0_token(app_slot: str) -> dict[str, Any]:
    """Refresh an existing P0 access token using its saved refresh_token."""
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
    tok["refresh_token_expire_in"] = data.get("refresh_token_expire_in")
    tok["refreshed_at_vn"] = now_vn_str()
    app["oauth_token"] = tok
    save_secrets(sec)
    return {"ok": True, "app_slot": app_slot, "refreshed_at_vn": tok["refreshed_at_vn"]}


def call_p0_api(
    app_slot: str,
    path: str,
    method: str = "GET",
    query_params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
    include_shop_cipher: bool = True,
) -> dict[str, Any]:
    """Execute a signed TikTok Shop Open API v2 call for C-shop (strictly zero Ads)."""
    assert_c_shop_zero_ads(path)
    sec = load_secrets()
    app = _get_p0_app(sec, app_slot)
    app_key = str(app.get("app_key") or "").strip()
    app_secret = str(app.get("app_secret") or "").strip()
    tok = app.get("oauth_token") or {}
    access_token = str(tok.get("access_token") or "").strip()
    if not app_key or not app_secret or not access_token:
        return {"ok": False, "error": f"{app_slot} not yet authorized (missing token or secret)"}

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


def get_authorized_shops(app_slot: str = "oms_erp") -> dict[str, Any]:
    """Call GET /authorization/202309/shops and persist C-shop shop_cipher if found."""
    res = call_p0_api(app_slot, "/authorization/202309/shops", method="GET", include_shop_cipher=False)
    if not res.get("ok"):
        return res
    shops = (res.get("data") or {}).get("shops") or []
    sec = load_secrets()
    app = _get_p0_app(sec, app_slot)
    matched = None
    for s in shops:
        if str(s.get("id") or "") == C_SHOP_ID or "Góc Nhà" in str(s.get("name") or ""):
            matched = s
            break
    if matched:
        app["shop_id"] = str(matched.get("id") or C_SHOP_ID)
        app["shop_name"] = str(matched.get("name") or C_SHOP_NAME)
        app["shop_cipher"] = str(matched.get("cipher") or "")
        app["shop_code"] = str(matched.get("code") or "")
        app["shop_region"] = str(matched.get("region") or "VN")
        sec["p0_tiktok_shop_partner"]["authorized_shop"] = {
            "shop_id": app["shop_id"],
            "shop_name": app["shop_name"],
            "shop_code": app["shop_code"],
            "verified_at_vn": now_vn_str(),
        }
        save_secrets(sec)
    return {
        "ok": True,
        "shops": [
            {
                "id": s.get("id"),
                "name": s.get("name"),
                "region": s.get("region"),
                "code": s.get("code"),
                "seller_type": s.get("seller_type"),
                "has_cipher": bool(s.get("cipher")),
            }
            for s in shops
        ],
        "c_shop_matched": bool(matched),
    }


def search_c_shop_orders(page_size: int = 20, order_status: str | None = None) -> dict[str, Any]:
    """Read-only order query for C-shop OMS (defaults to oms_erp)."""
    body: dict[str, Any] = {}
    if order_status:
        body["order_status"] = order_status
    return call_p0_api(
        "oms_erp",
        "/order/202309/orders/search",
        method="POST",
        query_params={"page_size": max(1, min(50, int(page_size)))},
        json_body=body,
        include_shop_cipher=True,
    )


def get_c_shop_shipping_document(package_id: str, doc_type: str = "SHIPPING_LABEL") -> dict[str, Any]:
    """Fetch official TikTok Shop PDF shipping label URL for a C-shop package."""
    return call_p0_api(
        "oms_erp",
        f"/fulfillment/202309/packages/{package_id}/shipping_documents",
        method="GET",
        query_params={"document_type": doc_type, "document_size": "A6"},
        include_shop_cipher=True,
    )


def ensure_fresh_p0_token(app_slot: str = "oms_erp", min_ttl_s: int = 43200) -> dict[str, Any]:
    """Auto-refresh P0 access_token when expiring within min_ttl_s (default 12h)."""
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
        return refresh_p0_token(app_slot)
    return {"ok": True, "authorized": True, "refreshed": False}


def import_p0_token_bundle(payload: dict[str, Any]) -> dict[str, Any]:
    """
    Import already-exchanged P0 OAuth tokens (e.g. synced from Vietnam PC's config/c_shop_api_secrets.json)
    WITHOUT re-authorizing or rotating tokens active on DDingERP Pro.
    Accepts either:
      1) Full c_shop_api_secrets.json object (`p0_tiktok_shop_partner.apps.{oms_erp,shoppable_video}`)
      2) Direct slot dict (`{app_slot, access_token, refresh_token, shop_cipher, ...}`).
    """
    if not isinstance(payload, dict):
        return {"ok": False, "error": "Payload must be a JSON object"}
    sec = load_secrets()
    p0_dst = sec.setdefault("p0_tiktok_shop_partner", {})
    apps_dst = p0_dst.setdefault("apps", {})
    imported_slots: list[str] = []

    def _merge_slot(slot: str, src_app: dict[str, Any]) -> None:
        if slot not in ("oms_erp", "shoppable_video"):
            return
        dst_app = apps_dst.setdefault(slot, {})
        tok = src_app.get("oauth_token") if isinstance(src_app.get("oauth_token"), dict) else None
        if not tok and src_app.get("access_token"):
            tok = {
                "access_token": str(src_app.get("access_token") or "").strip(),
                "refresh_token": str(src_app.get("refresh_token") or "").strip(),
                "access_token_expire_in": src_app.get("access_token_expire_in"),
                "refresh_token_expire_in": src_app.get("refresh_token_expire_in"),
                "open_id": str(src_app.get("open_id") or ""),
                "seller_name": str(src_app.get("seller_name") or C_SHOP_NAME),
                "seller_base_region": str(src_app.get("seller_base_region") or "VN"),
                "granted_scopes": src_app.get("granted_scopes") or [],
                "obtained_at_vn": str(src_app.get("obtained_at_vn") or now_vn_str()),
            }
        if tok and str(tok.get("access_token") or "").strip():
            dst_app["oauth_token"] = tok
            if src_app.get("shop_cipher"):
                dst_app["shop_cipher"] = str(src_app["shop_cipher"]).strip()
            if src_app.get("shop_id"):
                dst_app["shop_id"] = str(src_app["shop_id"]).strip()
            if src_app.get("shop_name"):
                dst_app["shop_name"] = str(src_app["shop_name"]).strip()
            if src_app.get("shop_code"):
                dst_app["shop_code"] = str(src_app["shop_code"]).strip()
            if src_app.get("shop_region"):
                dst_app["shop_region"] = str(src_app["shop_region"]).strip()
            imported_slots.append(slot)

    if isinstance(payload.get("p0_tiktok_shop_partner"), dict):
        src_apps = (payload["p0_tiktok_shop_partner"].get("apps") or {})
        for sl in ("oms_erp", "shoppable_video"):
            if isinstance(src_apps.get(sl), dict):
                _merge_slot(sl, src_apps[sl])
        if isinstance(payload["p0_tiktok_shop_partner"].get("authorized_shop"), dict):
            p0_dst["authorized_shop"] = payload["p0_tiktok_shop_partner"]["authorized_shop"]
    elif isinstance(payload.get("apps"), dict):
        for sl in ("oms_erp", "shoppable_video"):
            if isinstance(payload["apps"].get(sl), dict):
                _merge_slot(sl, payload["apps"][sl])
    elif payload.get("access_token") or isinstance(payload.get("oauth_token"), dict):
        sl = str(payload.get("app_slot") or "oms_erp").strip()
        _merge_slot(sl, payload)

    if not imported_slots:
        return {"ok": False, "error": "未在 JSON 中找到有效的 oauth_token / access_token"}

    save_secrets(sec)
    verify: dict[str, Any] = {}
    for sl in imported_slots:
        verify[sl] = get_authorized_shops(sl)
    # Invalidate dashboard cache so next console load pulls live P0 data immediately
    try:
        if DASHBOARD_CACHE_PATH.exists():
            DASHBOARD_CACHE_PATH.unlink()
    except Exception:
        pass
    return {
        "ok": True,
        "imported_slots": imported_slots,
        "verified": {k: {"ok": bool(v.get("ok")), "c_shop_matched": bool(v.get("c_shop_matched"))} for k, v in verify.items()},
    }


def get_c_shop_warehouses(app_slot: str = "oms_erp") -> dict[str, Any]:
    """Read-only official warehouse list (`GET /logistics/202309/warehouses`)."""
    res = call_p0_api(app_slot, "/logistics/202309/warehouses", method="GET", include_shop_cipher=True)
    if not res.get("ok"):
        return res
    raw = (res.get("data") or {}).get("warehouses") or []
    return {
        "ok": True,
        "warehouses": [
            {
                "id": str(w.get("id") or ""),
                "name": str(w.get("name") or ""),
                "type": str(w.get("type") or ""),
                "effect_status": str(w.get("effect_status") or ""),
                "is_default": bool(w.get("is_default")),
            }
            for w in raw
        ],
    }


def search_c_shop_products(page_size: int = 50, status: str | None = "ACTIVATE", app_slot: str = "oms_erp") -> dict[str, Any]:
    """Read-only live product & SKU inventory list (`POST /product/202312/products/search`)."""
    body: dict[str, Any] = {}
    if status:
        body["status"] = status
    res = call_p0_api(
        app_slot,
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


def get_c_shop_finance_statements(page_size: int = 10, app_slot: str = "oms_erp") -> dict[str, Any]:
    """Read-only recent finance statements (`GET /finance/202309/statements`)."""
    res = call_p0_api(
        app_slot,
        "/finance/202309/statements",
        method="GET",
        query_params={"page_size": max(1, min(50, int(page_size))), "sort_field": "statement_time", "sort_order": "DESC"},
        include_shop_cipher=True,
    )
    if not res.get("ok"):
        return res
    stmts = (res.get("data") or {}).get("statements") or []
    net_total = 0.0
    for st in stmts:
        try:
            net_total += float(st.get("settlement_amount") or st.get("net_sales_amount") or 0)
        except Exception:
            pass
    return {
        "ok": True,
        "count": len(stmts),
        "recent_settlement_vnd": int(round(net_total)),
        "statements": [
            {
                "id": str(s.get("id") or ""),
                "status": str(s.get("payment_status") or ""),
                "settlement_amount": s.get("settlement_amount") or "0",
                "currency": s.get("currency") or "VND",
                "statement_time": s.get("statement_time"),
            }
            for s in stmts[:5]
        ],
    }


def get_all_c_pending_sample_applications(max_pages: int = 10) -> dict[str, Any]:
    """Fetch ALL pending C-shop free sample applications via isolated `console_samples` 202508 API
    (ZERO Hubstudio · ZERO browser · ZERO CAPTCHA · L0 ZERO Ads!)."""
    ensure_fresh_p0_token("console_samples")
    all_apps: list[dict[str, Any]] = []
    next_token = ""
    total_count = 0
    for _ in range(max_pages):
        qp: dict[str, Any] = {"page_size": 50}
        if next_token:
            qp["page_token"] = next_token
        r = call_p0_api(
            "console_samples",
            "/affiliate_seller/202508/sample_applications/search",
            method="POST",
            query_params=qp,
            json_body={"status": "PENDING"},
            include_shop_cipher=True,
        )
        if not r.get("ok"):
            if all_apps:
                break
            r2 = call_p0_api(
                "console_samples",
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
    pending_only = [
        a for a in all_apps
        if str(a.get("status") or "").upper() in ("PENDING", "TO_REVIEW", "WAIT_APPROVE", "AWAITING_APPROVAL")
    ]
    return {
        "ok": True,
        "ads_api_allowed": False,
        "total_api_count": total_count or len(pending_only),
        "pending_count": len(pending_only),
        "all_fetched_count": len(all_apps),
        "sample_applications": pending_only if pending_only else all_apps,
    }


def get_c_pending_sample_count_fast() -> int | None:
    """Single-call (<0.4s) exact pending sample application count for instant post-review verification."""
    ensure_fresh_p0_token("console_samples")
    r = call_p0_api(
        "console_samples",
        "/affiliate_seller/202508/sample_applications/search",
        method="POST",
        query_params={"page_size": 1},
        json_body={"status": "PENDING"},
        include_shop_cipher=True,
    )
    if r.get("ok"):
        return int((r.get("data") or {}).get("total_count") or 0)
    return None


def review_c_sample_application(
    application_id: str,
    decision: str,
    reject_reason: str = "",
    *,
    confirmed_by_boss: bool = False,
) -> dict[str, Any]:
    """Mode A Hard-Locked Official C-Shop Sample Review API (`202507` · 0 Hubstudio · 0 CAPTCHA · <0.5s · NEVER auto-runs!)."""
    if not confirmed_by_boss:
        raise PermissionError("模式 A 安全锁：C 店官方 API 批样/拒样必须由老板勾选确认 (confirmed_by_boss=True) 才允许执行！")
    act = str(decision or "").upper().strip()
    if act not in ("APPROVE", "REJECT"):
        raise ValueError("decision must be APPROVE or REJECT")
    ensure_fresh_p0_token("console_samples")
    body: dict[str, Any] = {"review_result": act}
    if act == "REJECT":
        allowed_reasons = {"NOT_MATCH", "OFFLINE", "OUT_OF_STOCK", "OTHER"}
        rr = str(reject_reason or "").upper().strip()
        body["reject_reason"] = rr if rr in allowed_reasons else "NOT_MATCH"
    return call_p0_api(
        "console_samples",
        f"/affiliate_seller/202507/sample_applications/{application_id}/review",
        method="POST",
        json_body=body,
        include_shop_cipher=True,
    )


def get_c_shop_affiliate_summary() -> dict[str, Any]:
    """Parallelized 4-way official C-shop Affiliate & Sample summary via isolated `console_samples` app."""
    def _pull_smp():
        r = call_p0_api(
            "console_samples",
            "/affiliate_seller/202508/sample_applications/search",
            method="POST",
            query_params={"page_size": 50},
            json_body={"status": "PENDING"},
            include_shop_cipher=True,
        )
        if not r.get("ok"):
            r = call_p0_api(
                "console_samples",
                "/affiliate_seller/202508/sample_applications/search",
                method="POST",
                query_params={"page_size": 50},
                json_body={},
                include_shop_cipher=True,
            )
        return r

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        f_smp = pool.submit(_pull_smp)
        f_ord = pool.submit(call_p0_api, "console_samples", "/affiliate_seller/202410/orders/search", "POST", {"page_size": 20}, {}, True)
        f_opn = pool.submit(call_p0_api, "console_samples", "/affiliate_seller/202412/open_collaborations/search", "POST", {"page_size": 20}, {}, True)
        f_tgt = pool.submit(call_p0_api, "console_samples", "/affiliate_seller/202508/target_collaborations/search", "POST", {"page_size": 20}, {"collaboration_status": "ONGOING"}, True)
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


def get_c_shop_video_and_promo_summary(days: int = 7) -> dict[str, Any]:
    """Parallelized 3-way official C-shop Shoppable Videos (202605), Promotions (202309), and Returns."""
    today = datetime.now(VN_TZ).date()
    start_s = (today - timedelta(days=max(1, int(days)))).isoformat()
    end_s = today.isoformat()

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        f_vid = pool.submit(
            call_p0_api,
            "console_samples",
            "/analytics/202605/shop_videos/performance",
            "GET",
            {"start_date_ge": start_s, "end_date_lt": end_s, "page_size": 10, "currency": "LOCAL"},
            None,
            True,
        )
        f_prm = pool.submit(
            call_p0_api,
            "console_samples",
            "/promotion/202309/activities/search",
            "POST",
            None,
            {"status": "ONGOING", "page_size": 20},
            True,
        )
        f_ret = pool.submit(
            call_p0_api,
            "console_samples",
            "/return_refund/202309/returns/search",
            "POST",
            {"page_size": 10},
            {},
            True,
        )
        vid_res, promo_res, ret_res = f_vid.result(), f_prm.result(), f_ret.result()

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
            "gmv_vnd": gmv,
            "ctr_pct": ctr_pct,
            "avg_customers": int(v.get("avg_customers") or 0),
            "likes": int(v.get("likes") or 0),
        })

    acts = ((promo_res.get("data") or {}).get("activities") or []) if promo_res.get("ok") else []
    return {
        "ok": any(x.get("ok") for x in (vid_res, promo_res, ret_res)),
        "live_from_api": True,
        "videos_total": int((vid_res.get("data") or {}).get("total_count") or len(raw_vids)) if vid_res.get("ok") else 0,
        "videos_latest_date": str((vid_res.get("data") or {}).get("latest_available_date") or "") if vid_res.get("ok") else "",
        "videos_top_gmv_vnd": vid_gmv_sum,
        "top_videos": top_videos[:10],
        "promotions_ongoing_count": int((promo_res.get("data") or {}).get("total_count") or len(acts)) if promo_res.get("ok") else 0,
        "promotions": [
            {"id": str(a.get("id") or ""), "title": str(a.get("title") or "")[:40], "type": str(a.get("activity_type") or "")}
            for a in acts[:10]
        ],
        "returns_total": int((ret_res.get("data") or {}).get("total_count") or 0) if ret_res.get("ok") else 0,
    }


def _parse_vnd(val: Any) -> int:
    try:
        return int(round(float(str(val or "0").replace(",", "").strip())))
    except Exception:
        return 0


def get_c_shop_orders_summary(days: int = 7, app_slot: str = "oms_erp") -> dict[str, Any]:
    """Aggregate today & N-day C-shop order KPIs (non-PII) via official P0-A `/order/202309/orders/search`."""
    now_ts = int(time.time())
    start_ts = now_ts - max(1, int(days)) * 86400
    today_vn_start = datetime.now(VN_TZ).replace(hour=0, minute=0, second=0, microsecond=0)
    today_start_ts = int(today_vn_start.timestamp())

    all_orders: list[dict[str, Any]] = []
    next_token = ""
    for _ in range(5):
        qp: dict[str, Any] = {"page_size": 50, "sort_field": "create_time", "sort_order": "DESC"}
        if next_token:
            qp["page_token"] = next_token
        res = call_p0_api(
            app_slot,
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

    today_orders = 0
    today_gmv = 0
    today_cancelled = 0
    d7_orders = 0
    d7_gmv = 0
    d7_cancelled = 0
    pending_ship = 0
    in_transit = 0
    completed = 0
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
        if st in ("AWAITING_SHIPMENT", "AWAITING_COLLECTION", "UNPAID"):
            if st != "UNPAID":
                pending_ship += 1
        elif st == "IN_TRANSIT":
            in_transit += 1
        elif st in ("DELIVERED", "COMPLETED"):
            completed += 1

        if len(recent_orders) < 10:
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
        "total_fetched": len(all_orders),
        "today": {
            "orders": today_orders,
            "gmv_vnd": today_gmv,
            "cancelled": today_cancelled,
        },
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


def _collect_local_c_shop_ops() -> dict[str, Any]:
    """Read local C-shop catalog, affiliate quota & E-drive reserve video vault (zero ads, fast <20ms)."""
    cfg = ROOT / "config"

    def _rd(p: Path, default: Any) -> Any:
        try:
            return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else default
        except Exception:
            return default

    reg = _rd(cfg / "gncn_shop_registry.json", {}) or {}
    cat_snap = _rd(cfg / "ops_suite_catalog_snapshot.json", {}) or {}
    outreach = _rd(cfg / "gncn_outreach_ledger.json", {}) or {}
    products = (cat_snap.get(C_SHOP_ID) or {}).get("products") or []
    if not products:
        for slug, it in (reg.get("products") or {}).items():
            skus = it.get("filled_skus") or []
            tot_stk = sum(int(s.get("stock") or 0) for s in skus)
            sales = [int(s.get("sale_price_vnd") or 0) for s in skus if s.get("sale_price_vnd")]
            products.append(
                {
                    "pid": str(it.get("product_id") or ""),
                    "code": str(it.get("code") or slug),
                    "name": str(it.get("title_vi") or slug)[:56],
                    "status": str(it.get("status") or "在售"),
                    "stock": tot_stk,
                    "min_price_vnd": min(sales) if sales else 0,
                    "max_price_vnd": max(sales) if sales else 0,
                    "has_50pct": True,
                }
            )
    reserve_videos = 0
    try:
        if C_RESERVE_VAULT.exists():
            reserve_videos = sum(1 for f in C_RESERVE_VAULT.rglob("*.mp4"))
    except Exception:
        pass
    sent_cnt = len(outreach.get("invited_handles") or outreach.get("sent_handles") or outreach.get("invited_creators") or [])
    c_ops: dict[str, Any] = {}
    c_ops_p = ROOT / "config" / "c_shop_ops_state.json"
    if c_ops_p.exists():
        try:
            c_ops = json.loads(c_ops_p.read_text(encoding="utf-8-sig")) or {}
        except Exception:
            c_ops = {}
    live_q = c_ops.get("live_quota") or {}
    return {
        "products": products,
        "product_count": len(products),
        "total_stock": sum(int(p.get("stock") or 0) for p in products),
        "affiliate_targeted_used": int(live_q.get("used_num")) if live_q.get("used_num") is not None else sent_cnt,
        "affiliate_targeted_cap": int(live_q.get("max_quota")) if live_q.get("max_quota") is not None else 0,
        "affiliate_live_quota": live_q,
        "reserve_videos_count": reserve_videos,
    }


def _probe_p2_health() -> dict[str, Any]:
    """Read-only probe of https://gocnha.vnoms88.cfd/api/tiktok/health (never blocks long)."""
    code, data = _http_json("https://gocnha.vnoms88.cfd/api/tiktok/health", method="GET", timeout=6)
    return {
        "ok": code == 200 and bool(data.get("ok") or data.get("configured")),
        "http_status": code,
        "configured": bool(data.get("configured")),
        "client_key_prefix": str(data.get("client_key_prefix") or ""),
    }


def load_cached_c_shop_dashboard(max_age_s: int = 180, force_refresh: bool = False) -> dict[str, Any]:
    """
    Unified C-Shop Live Store Dashboard aggregator for :8788 console (ZERO ADS · ZERO PLAINTEXT SECRETS).
    Uses Official P0-A API whenever local oauth_token exists; gracefully serves local catalog/ledger + P2 health
    with 1-click Vietnam-PC Token sync guidance otherwise.
    """
    if not force_refresh and DASHBOARD_CACHE_PATH.exists():
        try:
            cached = json.loads(DASHBOARD_CACHE_PATH.read_text(encoding="utf-8-sig"))
            if (time.time() - float(cached.get("_cached_ts") or 0)) < max_age_s:
                return cached
        except Exception:
            pass

    status = get_c_shop_api_status()
    local_ops = _collect_local_c_shop_ops()
    p0a = status.get("p0_oms_erp") or {}
    p0c = status.get("p0_console_samples") or {}
    p2_live = _probe_p2_health()
    active_slot = "console_samples" if p0c.get("authorized") else ("oms_erp" if p0a.get("authorized") else "")

    dashboard: dict[str, Any] = {
        "ok": True,
        "shop_id": C_SHOP_ID,
        "shop_name": C_SHOP_NAME,
        "shop_code": C_SHOP_CODE,
        "ads_api_allowed": False,
        "p1_ads_status": "BLOCKED_BY_L0_PERMANENT",
        "ddingerp_synced": True,
        "ddingerp_url": "https://vnoms88.cfd/#/shops",
        "data_source": "LOCAL_CATALOG_AND_LEDGER_BRIDGE",
        "official_p0_live": False,
        "token_sync_hint": "越南电脑已完成 P0-A/P0-B 主号授权并接入 DDingERP Pro；把越南电脑的 config/c_shop_api_secrets.json 粘贴导入下方，即可在本机直连官方实时拉单（且不顶掉 DDingERP Pro Token）。",
        "api_status": status,
        "p2_health": p2_live,
        "warehouse": {"id": C_WAREHOUSE_ID, "name": C_WAREHOUSE_NAME, "status": "ENABLED"},
        "orders": {
            "today": {"orders": 0, "gmv_vnd": 0, "cancelled": 0},
            "d7": {"orders": 0, "gmv_vnd": 0, "aov_vnd": 0, "cancelled": 0},
            "fulfillment": {"pending_shipment": 0, "in_transit": 0, "completed": 0, "status_counts": {}},
            "recent_orders": [],
            "live_from_api": False,
        },
        "products": {
            "count": local_ops["product_count"],
            "total_stock": local_ops["total_stock"],
            "items": local_ops["products"],
            "live_from_api": False,
        },
        "finance": {"recent_settlement_vnd": 0, "statements": [], "live_from_api": False},
        "affiliate": {"samples_pending": 0, "samples_total": 0, "recent_samples": [], "affiliate_orders_total": 0, "open_collaborations_total": 0, "target_collaborations_ongoing": 0, "live_from_api": False},
        "analytics": {"videos_total": 0, "videos_top_gmv_vnd": 0, "top_videos": [], "promotions_ongoing_count": 0, "promotions": [], "returns_total": 0, "live_from_api": False},
        "ops": {
            "affiliate_targeted_used": local_ops["affiliate_targeted_used"],
            "affiliate_targeted_cap": local_ops["affiliate_targeted_cap"],
            "reserve_videos_count": local_ops["reserve_videos_count"],
        },
        "updated_at_vn": now_vn_str(),
        "_cached_ts": time.time(),
    }

    if active_slot:
        ensure_fresh_p0_token(active_slot)
        slot_view = p0c if active_slot == "console_samples" else p0a
        if not slot_view.get("has_shop_cipher"):
            get_authorized_shops(active_slot)

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            f_ord = pool.submit(get_c_shop_orders_summary, 7, active_slot)
            f_prod = pool.submit(search_c_shop_products, 50, "ACTIVATE", active_slot)
            f_wh = pool.submit(get_c_shop_warehouses, active_slot)
            f_fin = pool.submit(get_c_shop_finance_statements, 10, active_slot)
            f_aff = pool.submit(get_c_shop_affiliate_summary) if p0c.get("authorized") else None
            f_ana = pool.submit(get_c_shop_video_and_promo_summary, 7) if p0c.get("authorized") else None
            ord_res = f_ord.result()
            prod_res = f_prod.result()
            wh_res = f_wh.result()
            fin_res = f_fin.result()
            aff_res = f_aff.result() if f_aff else {"ok": False}
            ana_res = f_ana.result() if f_ana else {"ok": False}

        if ord_res.get("ok"):
            dashboard["orders"] = {
                "today": ord_res["today"],
                "d7": ord_res["d7"],
                "fulfillment": ord_res["fulfillment"],
                "recent_orders": ord_res["recent_orders"],
                "live_from_api": True,
            }
            dashboard["official_p0_live"] = True
            dashboard["data_source"] = "OFFICIAL_TIKTOK_SHOP_P0_API_LIVE"
            dashboard["token_sync_hint"] = ""

        if prod_res.get("ok") and prod_res.get("products"):
            dashboard["products"] = {
                "count": prod_res["total_count"],
                "total_stock": prod_res["total_stock"],
                "items": prod_res["products"],
                "live_from_api": True,
            }
            dashboard["official_p0_live"] = True
            dashboard["data_source"] = "OFFICIAL_TIKTOK_SHOP_P0_API_LIVE"

        if wh_res.get("ok") and wh_res.get("warehouses"):
            wh0 = next((w for w in wh_res["warehouses"] if w.get("is_default")), wh_res["warehouses"][0])
            dashboard["warehouse"] = {
                "id": wh0.get("id") or C_WAREHOUSE_ID,
                "name": wh0.get("name") or C_WAREHOUSE_NAME,
                "status": wh0.get("effect_status") or "ENABLED",
            }

        if fin_res.get("ok"):
            dashboard["finance"] = {
                "recent_settlement_vnd": fin_res["recent_settlement_vnd"],
                "statements": fin_res["statements"],
                "live_from_api": True,
            }

        if aff_res.get("ok"):
            dashboard["affiliate"] = aff_res
            dashboard["official_p0_live"] = True
            dashboard["token_sync_hint"] = ""

        if ana_res.get("ok"):
            dashboard["analytics"] = ana_res

        dashboard["api_status"] = get_c_shop_api_status()

    try:
        tmp = DASHBOARD_CACHE_PATH.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(dashboard, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(DASHBOARD_CACHE_PATH)
    except Exception:
        pass
    return dashboard


def get_c_shop_api_status() -> dict[str, Any]:
    """Return 100% masked, secret-free readiness & authorization status for :8788 console."""
    sec = load_secrets()
    p0 = sec.get("p0_tiktok_shop_partner") or {}
    apps = p0.get("apps") or {}
    p2 = sec.get("p2_tiktok_developers") or {}

    def _app_view(slot: str) -> dict[str, Any]:
        a = apps.get(slot) or {}
        tok = a.get("oauth_token") or {}
        exp_ts = tok.get("access_token_expire_in")
        days_left = None
        if isinstance(exp_ts, (int, float)) and exp_ts > 0:
            days_left = round((exp_ts - time.time()) / 86400.0, 1)
        return {
            "name": a.get("name", slot),
            "service_id": a.get("service_id", ""),
            "app_key": a.get("app_key", ""),
            "has_secret": bool(a.get("app_secret")),
            "authorized": bool(tok.get("access_token")),
            "seller_name": tok.get("seller_name") or a.get("shop_name") or "",
            "has_shop_cipher": bool(a.get("shop_cipher")),
            "token_days_left": days_left,
            "obtained_at_vn": tok.get("obtained_at_vn", ""),
            "authorization_links": a.get("authorization_links") or [],
        }

    return {
        "ok": True,
        "shop_id": C_SHOP_ID,
        "shop_name": C_SHOP_NAME,
        "ads_api_allowed": False,
        "p1_ads_status": "BLOCKED_BY_L0_PERMANENT",
        "partner_id": p0.get("partner_id", ""),
        "company_legal_name_vn": p0.get("company_legal_name_vn", ""),
        "enterprise_code": p0.get("enterprise_code", ""),
        "p0_oms_erp": _app_view("oms_erp"),
        "p0_shoppable_video": _app_view("shoppable_video"),
        "p0_console_samples": _app_view("console_samples"),
        "p2_video_publisher": {
            "app_name": p2.get("app_name", "GocNha C-Shop Video Publisher"),
            "app_id": p2.get("app_id", ""),
            "client_key": p2.get("client_key", ""),
            "status": p2.get("status", "Production_Live"),
            "has_prod_secret": bool(p2.get("client_secret")),
            "publisher_url": "https://gocnha.vnoms88.cfd/publisher",
            "oauth_callback": "https://gocnha.vnoms88.cfd/oauth/callback",
        },
        "updated_at_vn": now_vn_str(),
    }


if __name__ == "__main__":
    print(json.dumps(get_c_shop_api_status(), ensure_ascii=False, indent=2))
