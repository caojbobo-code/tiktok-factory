"""Lazy Ledger (懒人AI记账助手) aiohttp server — Multi-Customer (邦哥/q) + Public Auth Gate + VPS Ready."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import mimetypes
import os
import socket
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

from aiohttp import web

import db
import excel_exporter
import vision_extractor
import wps_sync

APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"
STAGE_DIR = db.DATA_DIR / "_staged"
HOST = os.environ.get("LAZY_LEDGER_HOST", "0.0.0.0")
PORT = int(os.environ.get("LAZY_LEDGER_PORT", "8899"))
MAX_UPLOAD_MB = 50
COOKIE_NAME = "ll_session"
COOKIE_MAX_AGE = 30 * 24 * 3600  # 30 days remember-device


def _detect_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith("127.") and not ip.startswith("198.18."):
            return ip
    except Exception:
        pass
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if ip.startswith(("192.168.", "10.", "172.")):
                return ip
    except Exception:
        pass
    return "127.0.0.1"


def _get_auth_secrets() -> tuple[str, str]:
    settings = db.get_settings()
    access_pw = str(os.environ.get("LAZY_LEDGER_PASSWORD") or settings.get("access_password") or "").strip()
    api_tok = str(os.environ.get("LAZY_LEDGER_API_TOKEN") or settings.get("api_token") or "").strip()
    return access_pw, api_tok


def _sign_session(secret: str, exp_ts: int) -> str:
    payload = f"v1.{exp_ts}"
    sig = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def _verify_session(cookie_val: str, secret: str) -> bool:
    if not cookie_val or not secret:
        return False
    parts = cookie_val.split(".")
    if len(parts) != 3 or parts[0] != "v1":
        return False
    try:
        exp_ts = int(parts[1])
    except ValueError:
        return False
    if exp_ts < int(time.time()):
        return False
    expected = _sign_session(secret, exp_ts)
    return hmac.compare_digest(cookie_val, expected)


def _is_authenticated(request: web.Request) -> bool:
    access_pw, api_tok = _get_auth_secrets()
    if not access_pw and not api_tok:
        return True

    # 1. Check API Token (Shortcuts / Mini Program / API scripts)
    got_token = (
        request.headers.get("X-API-Token")
        or request.headers.get("Authorization", "").replace("Bearer ", "").strip()
        or request.query.get("token", "").strip()
    )
    if got_token:
        if api_tok and hmac.compare_digest(got_token, api_tok):
            return True
        if access_pw and hmac.compare_digest(got_token, access_pw):
            return True

    # 2. Check 30-day signed session cookie (PWA / Browser)
    signing_key = access_pw or api_tok
    cookie_val = request.cookies.get(COOKIE_NAME, "")
    if cookie_val and _verify_session(cookie_val, signing_key):
        return True

    return False


def _save_voucher_bytes(raw_bytes: bytes | bytearray, orig_name: str, mime_type: str) -> dict[str, str]:
    db.VOUCHERS_DIR.mkdir(parents=True, exist_ok=True)
    b = bytes(raw_bytes)
    is_pdf = b[:5] == b"%PDF-" or (orig_name or "").lower().endswith(".pdf") or "pdf" in (mime_type or "").lower()
    ext = Path(orig_name).suffix.lower() if orig_name else ""
    if is_pdf:
        ext = ".pdf"
        final_mime = "application/pdf"
    else:
        if ext not in (".jpg", ".jpeg", ".png", ".webp", ".heic"):
            ext = ".png" if "png" in (mime_type or "").lower() else ".jpg"
        final_mime = mime_type or mimetypes.guess_type(f"a{ext}")[0] or "image/jpeg"
    fname = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}{ext}"
    (db.VOUCHERS_DIR / fname).write_bytes(b)
    return {
        "filename": fname,
        "original_name": orig_name or fname,
        "mime_type": final_mime,
    }


def _process_images_sync(
    images: list[tuple[bytes, str, str]],
    source: str = "pwa",
    customer_hint: str = "",
    sync_wps: bool = True,
) -> dict[str, Any]:
    clean_files = [(bytes(b), str(fn or "upload.jpg"), str(mt or "application/octet-stream")) for b, fn, mt in images]
    extracted = vision_extractor.extract_from_files(clean_files)

    # Resolve target customer ('邦哥', 'q', etc.) from user hint first, fallback to image text
    fallback_text = " ".join(
        [
            str(extracted.get("customer_name") or ""),
            str(extracted.get("transfer_account") or ""),
            str(extracted.get("notes") or ""),
        ]
    )
    customer_tag = db.resolve_customer_tag(customer_hint, fallback_text=fallback_text)

    dup_warn = db.find_duplicate_order(extracted.get("order_no", ""), extracted.get("items") or [])

    img_types = extracted.get("image_types") or []
    voucher_metas: list[dict[str, str]] = []
    for idx, (img_bytes, orig_name, mime_type) in enumerate(images):
        meta = _save_voucher_bytes(img_bytes, orig_name, mime_type)
        meta["doc_type"] = img_types[idx] if idx < len(img_types) else "other"
        voucher_metas.append(meta)

    batch = db.create_batch_with_items(
        source=source,
        customer_tag=customer_tag,
        extracted=extracted,
        voucher_files=voucher_metas,
        report_text="",
    )

    snap_all = db.get_ledger_snapshot()
    snap_cust = db.get_ledger_snapshot(customer_filter=customer_tag)
    excel_exporter.export_latest_excel(snap_all)

    settings = snap_all["settings"]
    wps_ok = False
    wps_msg = "待绑定金山文档 Webhook（在线表与 Excel 已实时更新）"
    if sync_wps and settings.get("wps_auto_sync", True):
        wps_ok, wps_msg = wps_sync.sync_batch_to_wps(batch, settings)

    report_text = vision_extractor.format_boss_report(
        customer_tag=customer_tag,
        extracted=extracted,
        customer_total=snap_cust["summary"]["grand_total"],
        customer_item_count=snap_cust["summary"]["item_count"],
        all_grand_total=snap_all["summary"]["all_grand_total"],
        all_item_count=snap_all["summary"]["all_item_count"],
        wps_msg=("✅ " + wps_msg) if wps_ok else wps_msg,
        duplicate_warn=dup_warn,
    )
    db.update_batch_wps_status(batch["id"], wps_ok, wps_msg, report_text=report_text)

    snap_all = db.get_ledger_snapshot()
    excel_exporter.export_latest_excel(snap_all)

    return {
        "ok": True,
        "batch_id": batch["id"],
        "customer_tag": customer_tag,
        "extracted": extracted,
        "items_added": batch["items"],
        "vouchers": batch["vouchers"],
        "duplicate_warning": dup_warn,
        "wps_synced": wps_ok,
        "wps_msg": wps_msg,
        "report_text": report_text,
        "summary": snap_all["summary"],
        "customer_summaries": snap_all["customer_summaries"],
    }


@web.middleware
async def cors_middleware(request: web.Request, handler):
    if request.method == "OPTIONS":
        return web.Response(
            status=204,
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET, POST, PATCH, DELETE, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type, X-API-Token, Authorization",
            },
        )
    resp = await handler(request)
    resp.headers["Access-Control-Allow-Origin"] = "*"
    return resp


async def handle_index(request: web.Request) -> web.StreamResponse:
    return web.FileResponse(STATIC_DIR / "index.html")


async def handle_manifest(request: web.Request) -> web.StreamResponse:
    return web.FileResponse(STATIC_DIR / "manifest.json", headers={"Content-Type": "application/manifest+json"})


async def handle_sw(request: web.Request) -> web.StreamResponse:
    return web.FileResponse(STATIC_DIR / "sw.js", headers={"Content-Type": "application/javascript"})


async def handle_health(request: web.Request) -> web.Response:
    access_pw, api_tok = _get_auth_secrets()
    return web.json_response(
        {
            "ok": True,
            "service": "lazy_ledger_app",
            "auth_required": bool(access_pw or api_tok),
            "port": PORT,
        }
    )


async def handle_auth_status(request: web.Request) -> web.Response:
    access_pw, api_tok = _get_auth_secrets()
    return web.json_response(
        {
            "ok": True,
            "auth_required": bool(access_pw or api_tok),
            "authenticated": _is_authenticated(request),
        }
    )


async def handle_auth_login(request: web.Request) -> web.Response:
    access_pw, api_tok = _get_auth_secrets()
    if not access_pw and not api_tok:
        return web.json_response({"ok": True, "authenticated": True})
    body = await request.json()
    pw = str(body.get("password") or "").strip()
    valid = (access_pw and hmac.compare_digest(pw, access_pw)) or (api_tok and hmac.compare_digest(pw, api_tok))
    if not valid:
        return web.json_response({"ok": False, "error": "口令不正确，请重试"}, status=401)
    signing_key = access_pw or api_tok
    exp_ts = int(time.time()) + COOKIE_MAX_AGE
    token = _sign_session(signing_key, exp_ts)
    resp = web.json_response({"ok": True, "authenticated": True})
    is_https = request.scheme == "https" or request.headers.get("X-Forwarded-Proto", "").lower() == "https"
    resp.set_cookie(
        COOKIE_NAME,
        token,
        max_age=COOKIE_MAX_AGE,
        httponly=True,
        samesite="Lax",
        secure=is_https,
        path="/",
    )
    return resp


async def handle_auth_logout(request: web.Request) -> web.Response:
    resp = web.json_response({"ok": True})
    resp.del_cookie(COOKIE_NAME, path="/")
    return resp


def _unauthorized_response(request: web.Request) -> web.Response:
    if request.query.get("format", "").lower() == "text":
        return web.Response(text="❌ 访问被拒绝：请检查快捷指令里的口令 token 参数", status=401)
    return web.json_response({"ok": False, "error": "未登录或访问口令校验失败", "auth_required": True}, status=401)


async def handle_get_ledger(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return _unauthorized_response(request)
    customer = request.query.get("customer", "")
    snap = db.get_ledger_snapshot(customer_filter=customer)
    lan_ip = _detect_lan_ip()
    snap["lan_ip"] = lan_ip
    snap["port"] = PORT
    snap["lan_url"] = f"http://{lan_ip}:{PORT}"
    # Mask sensitive secrets slightly? No, owner is authenticated so they can view/edit their own settings
    return web.json_response({"ok": True, **snap})


async def handle_customers_list(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return _unauthorized_response(request)
    return web.json_response({"ok": True, "customers": db.list_customers()})


async def handle_customers_add(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return _unauthorized_response(request)
    body = await request.json()
    name = str(body.get("name") or "").strip()
    aliases = str(body.get("aliases") or "").strip()
    color = str(body.get("color") or "#059669").strip()
    if not name:
        return web.json_response({"ok": False, "error": "客户名称不能为空"}, status=400)
    cust = db.add_customer(name, aliases=aliases, color=color)
    return web.json_response({"ok": True, "customer": cust, "customers": db.list_customers()})


async def handle_ingest(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return _unauthorized_response(request)

    source = request.query.get("source", "pwa")
    customer_hint = request.query.get("customer", "") or request.query.get("customer_hint", "")
    resp_format = request.query.get("format", "json").lower()
    images: list[tuple[bytes, str, str]] = []

    ctype = (request.content_type or "").lower()
    if "multipart/" in ctype:
        reader = await request.multipart()
        while True:
            part = await reader.next()
            if part is None:
                break
            if part.name == "source":
                val = (await part.text()).strip()
                if val:
                    source = val
            elif part.name in ("customer", "customer_hint", "client", "note"):
                val = (await part.text()).strip()
                if val:
                    customer_hint = val
            elif part.filename or part.name in ("file", "files", "image", "images", "photo", "photos"):
                data = bytes(await part.read(decode=False))
                if data:
                    images.append((data, part.filename or f"upload_{len(images)+1}.jpg", part.headers.get("Content-Type", "application/octet-stream")))
    elif "application/json" in ctype:
        body = await request.json()
        if body.get("source"):
            source = str(body["source"])
        if body.get("customer") or body.get("customer_hint"):
            customer_hint = str(body.get("customer") or body.get("customer_hint") or "").strip()
        b64_items: list[str] = []
        if isinstance(body.get("images_base64"), list):
            b64_items.extend(str(x) for x in body["images_base64"] if x)
        elif isinstance(body.get("images_base64"), str) and body["images_base64"].strip():
            raw_str = body["images_base64"].strip()
            for chunk in raw_str.splitlines():
                c = chunk.strip()
                if len(c) > 80:
                    b64_items.append(c)
            if not b64_items:
                b64_items.append(raw_str)
        if body.get("image_base64"):
            b64_items.append(str(body["image_base64"]))
        for idx, b64s in enumerate(b64_items, 1):
            s = b64s.strip()
            mime = "image/jpeg"
            if s.startswith("data:") and "," in s:
                header, s = s.split(",", 1)
                if "pdf" in header.lower():
                    mime = "application/pdf"
                elif "png" in header.lower():
                    mime = "image/png"
            s = "".join(s.split())
            try:
                raw_b = base64.b64decode(s)
                if raw_b:
                    is_pdf = raw_b[:5] == b"%PDF-" or mime == "application/pdf"
                    ext = "pdf" if is_pdf else "jpg"
                    images.append((bytes(raw_b), f"shortcut_{idx}.{ext}", "application/pdf" if is_pdf else mime))
            except Exception as e:
                return web.json_response({"ok": False, "error": f"第 {idx} 张 Base64 图片解码失败: {e}"}, status=400)
    else:
        raw_b = await request.read()
        if raw_b:
            images.append((raw_b, "shortcut_raw.jpg", ctype or "image/jpeg"))

    if not images:
        msg = "未收到任何图片，请选择销售单或转账截图后再试。"
        if resp_format == "text":
            return web.Response(text=f"❌ {msg}", status=400)
        return web.json_response({"ok": False, "error": msg}, status=400)

    try:
        result = await asyncio.to_thread(_process_images_sync, images, source, customer_hint, True)
    except Exception as e:
        err_msg = f"AI 识图或入账失败：{e}"
        if resp_format == "text":
            return web.Response(text=f"❌ {err_msg}", status=500)
        return web.json_response({"ok": False, "error": err_msg}, status=500)

    if resp_format == "text":
        return web.Response(text=result["report_text"], content_type="text/plain", charset="utf-8")
    return web.json_response(result)


async def handle_stage_upload(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return _unauthorized_response(request)
    reader = await request.multipart()
    batch_key = request.query.get("batch_key", "").strip()
    file_bytes = b""
    file_name = "mp_upload.jpg"
    while True:
        part = await reader.next()
        if part is None:
            break
        if part.name == "batch_key":
            batch_key = (await part.text()).strip()
        elif part.filename or part.name in ("file", "image"):
            file_bytes = bytes(await part.read(decode=False))
            file_name = part.filename or file_name

    if not batch_key:
        batch_key = uuid.uuid4().hex[:12]
    safe_key = "".join(c for c in batch_key if c.isalnum() or c in ("-", "_"))[:40]
    if not file_bytes:
        return web.json_response({"ok": False, "error": "未收到文件"}, status=400)

    target_dir = STAGE_DIR / safe_key
    target_dir.mkdir(parents=True, exist_ok=True)
    idx = len(list(target_dir.glob("*"))) + 1
    ext = Path(file_name).suffix.lower() if Path(file_name).suffix else ".jpg"
    if file_bytes[:5] == b"%PDF-":
        ext = ".pdf"
    elif ext not in (".jpg", ".jpeg", ".png", ".webp", ".pdf"):
        ext = ".jpg"
    (target_dir / f"{idx:02d}_{uuid.uuid4().hex[:6]}{ext}").write_bytes(file_bytes)
    return web.json_response({"ok": True, "batch_key": safe_key, "staged_count": idx})


async def handle_stage_commit(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return _unauthorized_response(request)
    body = await request.json()
    safe_key = "".join(c for c in str(body.get("batch_key") or "") if c.isalnum() or c in ("-", "_"))[:40]
    source = str(body.get("source") or "miniprogram")
    customer_hint = str(body.get("customer") or body.get("customer_hint") or "").strip()
    target_dir = STAGE_DIR / safe_key
    if not safe_key or not target_dir.exists():
        return web.json_response({"ok": False, "error": "未找到暂存图片批次"}, status=404)

    files = sorted(target_dir.glob("*"))
    images = [
        (f.read_bytes(), f.name, mimetypes.guess_type(f.name)[0] or "image/jpeg")
        for f in files
        if f.is_file()
    ]
    if not images:
        return web.json_response({"ok": False, "error": "批次内没有图片"}, status=400)

    try:
        result = await asyncio.to_thread(_process_images_sync, images, source, customer_hint, True)
    finally:
        for f in files:
            try:
                f.unlink()
            except Exception:
                pass
        try:
            target_dir.rmdir()
        except Exception:
            pass
    return web.json_response(result)


async def handle_add_item(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return _unauthorized_response(request)
    body = await request.json()
    name = str(body.get("product_name") or "").strip()
    if not name:
        return web.json_response({"ok": False, "error": "产品名称不能为空"}, status=400)
    item = db.add_manual_item(
        customer_tag=str(body.get("customer_tag") or "邦哥"),
        product_name=name,
        unit_price=float(body.get("unit_price") or 0),
        quantity=float(body.get("quantity") or 0),
        unit=str(body.get("unit") or ""),
        order_date=str(body.get("order_date") or ""),
        order_no=str(body.get("order_no") or ""),
        note=str(body.get("note") or ""),
    )
    snap = db.get_ledger_snapshot()
    excel_exporter.export_latest_excel(snap)
    return web.json_response({"ok": True, "item": item, "summary": snap["summary"]})


async def handle_update_item(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return _unauthorized_response(request)
    item_id = int(request.match_info["item_id"])
    body = await request.json()
    updated = db.update_item(item_id, body)
    if not updated:
        return web.json_response({"ok": False, "error": "未找到该条记录"}, status=404)
    snap = db.get_ledger_snapshot()
    excel_exporter.export_latest_excel(snap)
    return web.json_response({"ok": True, "item": updated, "summary": snap["summary"]})


async def handle_delete_item(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return _unauthorized_response(request)
    item_id = int(request.match_info["item_id"])
    ok = db.delete_item(item_id)
    if not ok:
        return web.json_response({"ok": False, "error": "记录不存在或已删除"}, status=404)
    snap = db.get_ledger_snapshot()
    excel_exporter.export_latest_excel(snap)
    return web.json_response({"ok": True, "summary": snap["summary"]})


async def handle_export_xlsx(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return _unauthorized_response(request)
    customer = request.query.get("customer", "").strip()
    snap = db.get_ledger_snapshot()
    if customer and customer not in ("全部", "all"):
        data = excel_exporter.build_excel_bytes(snap, single_customer=customer)
        fname = f"{customer}_对账单_{datetime.now().strftime('%Y%m%d')}.xlsx"
    else:
        data = excel_exporter.build_excel_bytes(snap)
        excel_exporter.LATEST_XLSX_PATH.parent.mkdir(parents=True, exist_ok=True)
        excel_exporter.LATEST_XLSX_PATH.write_bytes(data)
        fname = f"懒人采购对账总表_{datetime.now().strftime('%Y%m%d')}.xlsx"
    return web.Response(
        body=data,
        headers={
            "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(fname)}",
        },
    )


async def handle_get_settings(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return _unauthorized_response(request)
    return web.json_response({"ok": True, "settings": db.get_settings()})


async def handle_save_settings(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return _unauthorized_response(request)
    body = await request.json()
    settings = db.update_settings(body)
    snap = db.get_ledger_snapshot()
    excel_exporter.export_latest_excel(snap)
    return web.json_response({"ok": True, "settings": settings})


async def handle_get_wps_script(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return _unauthorized_response(request)
    return web.json_response({"ok": True, "script": wps_sync.get_airscript_source()})


async def handle_vlm_test(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return _unauthorized_response(request)
    body = await request.json()
    settings = db.get_settings()
    prov = str(body.get("vlm_provider") or settings.get("vlm_provider") or "gemini")
    url = str(body.get("vlm_base_url") or settings.get("vlm_base_url") or "")
    model = str(body.get("vlm_model") or settings.get("vlm_model") or "gemini-3.5-flash-lite")
    key = str(body.get("vlm_api_key") or settings.get("vlm_api_key") or "")
    ok, msg = await asyncio.to_thread(vision_extractor.test_vlm_connection, prov, url, model, key)
    return web.json_response({"ok": ok, "message": msg})


async def handle_wps_test(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return _unauthorized_response(request)
    body = await request.json()
    settings = db.get_settings()
    url = str(body.get("wps_webhook_url") or settings.get("wps_webhook_url") or "").strip()
    tok = str(body.get("wps_airscript_token") or settings.get("wps_airscript_token") or "").strip()
    ok, msg, raw = await asyncio.to_thread(wps_sync.test_wps_connection, url, tok)
    return web.json_response({"ok": ok, "message": msg, "detail": raw})


async def handle_wps_sync_all(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return _unauthorized_response(request)
    snap = db.get_ledger_snapshot()
    ok, msg = await asyncio.to_thread(wps_sync.sync_full_ledger_to_wps, snap)
    if ok:
        db.mark_all_batches_wps_synced(msg)
        snap = db.get_ledger_snapshot()
        excel_exporter.export_latest_excel(snap)
    return web.json_response({"ok": ok, "message": msg})


async def handle_voucher_file(request: web.Request) -> web.StreamResponse:
    if not _is_authenticated(request):
        return _unauthorized_response(request)
    fname = Path(request.match_info["filename"]).name
    fp = db.VOUCHERS_DIR / fname
    if not fp.exists() or not fp.is_file():
        raise web.HTTPNotFound(text="Voucher image not found")
    return web.FileResponse(fp)


def create_app() -> web.Application:
    db.init_db(seed_baseline=True)
    snap = db.get_ledger_snapshot()
    excel_exporter.export_latest_excel(snap)

    app = web.Application(
        client_max_size=MAX_UPLOAD_MB * 1024 * 1024,
        middlewares=[cors_middleware],
    )
    app.router.add_get("/", handle_index)
    app.router.add_get("/manifest.json", handle_manifest)
    app.router.add_get("/sw.js", handle_sw)
    app.router.add_get("/api/health", handle_health)
    app.router.add_get("/api/auth/status", handle_auth_status)
    app.router.add_post("/api/auth/login", handle_auth_login)
    app.router.add_post("/api/auth/logout", handle_auth_logout)
    app.router.add_get("/api/ledger", handle_get_ledger)
    app.router.add_get("/api/customers", handle_customers_list)
    app.router.add_post("/api/customers", handle_customers_add)
    app.router.add_post("/api/ingest", handle_ingest)
    app.router.add_post("/api/stage/upload", handle_stage_upload)
    app.router.add_post("/api/stage/commit", handle_stage_commit)
    app.router.add_post("/api/items", handle_add_item)
    app.router.add_patch("/api/items/{item_id}", handle_update_item)
    app.router.add_delete("/api/items/{item_id}", handle_delete_item)
    app.router.add_get("/api/export/xlsx", handle_export_xlsx)
    app.router.add_get("/api/settings", handle_get_settings)
    app.router.add_post("/api/settings", handle_save_settings)
    app.router.add_get("/api/wps/script", handle_get_wps_script)
    app.router.add_post("/api/wps/test", handle_wps_test)
    app.router.add_post("/api/wps/sync-all", handle_wps_sync_all)
    app.router.add_post("/api/vlm/test", handle_vlm_test)
    app.router.add_get("/vouchers/{filename}", handle_voucher_file)
    app.router.add_static("/static", STATIC_DIR, show_index=False)
    return app


if __name__ == "__main__":
    lan_ip = _detect_lan_ip()
    print("=" * 60)
    print("  懒人AI记账助手 (Lazy Ledger · 分客版 邦哥/q) 已启动!")
    print(f"  本机打开: http://127.0.0.1:{PORT}")
    print(f"  局域网打开: http://{lan_ip}:{PORT}")
    print("=" * 60)
    web.run_app(create_app(), host=HOST, port=PORT, print=None)
