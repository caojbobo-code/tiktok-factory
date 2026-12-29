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
VN_TZ = timezone(timedelta(hours=7))

C_SHOP_ID = "7495154641057121753"
C_SHOP_NAME = "Góc Nhà Của Nàng"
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


def _http_json(
    url: str,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
    timeout: int = 25,
) -> tuple[int, dict[str, Any]]:
    assert_c_shop_zero_ads(url)
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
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
