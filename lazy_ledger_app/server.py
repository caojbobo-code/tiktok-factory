"""Lazy Ledger (懒人AI记账助手) aiohttp server — PWA + Online Sheet + iOS Shortcut + WeChat MiniProgram + WPS Sync."""
from __future__ import annotations

import asyncio
import base64
import json
import mimetypes
import socket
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
PORT = 8899
MAX_UPLOAD_MB = 50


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


def _check_auth(request: web.Request) -> bool:
    settings = db.get_settings()
    secret = str(settings.get("api_token") or "").strip()
    if not secret:
        return True
    got = (
        request.headers.get("X-API-Token")
        or request.headers.get("Authorization", "").replace("Bearer ", "").strip()
        or request.query.get("token", "").strip()
    )
    return got == secret


def _save_voucher_bytes(img_bytes: bytes, orig_name: str, mime_type: str) -> dict[str, str]:
    db.VOUCHERS_DIR.mkdir(parents=True, exist_ok=True)
    ext = Path(orig_name).suffix.lower() if orig_name else ""
    if ext not in (".jpg", ".jpeg", ".png", ".webp", ".heic"):
        ext = ".png" if "png" in (mime_type or "").lower() else ".jpg"
    fname = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}{ext}"
    out_path = db.VOUCHERS_DIR / fname
    out_path.write_bytes(img_bytes)
    return {
        "filename": fname,
        "original_name": orig_name or fname,
        "mime_type": mime_type or mimetypes.guess_type(fname)[0] or "image/jpeg",
    }


def _process_images_sync(
    images: list[tuple[bytes, str, str]],
    source: str = "pwa",
    sync_wps: bool = True,
) -> dict[str, Any]:
    raw_bytes_list = [b for b, _, _ in images]
    extracted = vision_extractor.extract_from_images(raw_bytes_list)

    # Check potential duplicate before inserting
    dup_warn = db.find_duplicate_order(extracted.get("order_no", ""), extracted.get("items") or [])

    # Persist vouchers
    img_types = extracted.get("image_types") or []
    voucher_metas: list[dict[str, str]] = []
    for idx, (img_bytes, orig_name, mime_type) in enumerate(images):
        meta = _save_voucher_bytes(img_bytes, orig_name, mime_type)
        meta["doc_type"] = img_types[idx] if idx < len(img_types) else "other"
        voucher_metas.append(meta)

    # Create DB batch & items
    prelim_report = ""
    batch = db.create_batch_with_items(
        source=source,
        extracted=extracted,
        voucher_files=voucher_metas,
        report_text=prelim_report,
    )

    # Compute updated snapshot & rebuild Excel
    snap = db.get_ledger_snapshot()
    excel_exporter.export_latest_excel(snap)

    # Sync to WPS / 金山文档 if configured
    settings = snap["settings"]
    wps_ok = False
    wps_msg = "待绑定金山文档 Webhook（本地在线表与 Excel 已实时更新）"
    if sync_wps and settings.get("wps_auto_sync", True):
        wps_ok, wps_msg = wps_sync.sync_batch_to_wps(batch, settings)

    # Build final boss report & persist back on batch
    report_text = vision_extractor.format_boss_report(
        extracted=extracted,
        grand_total=snap["summary"]["grand_total"],
        total_item_count=snap["summary"]["item_count"],
        wps_msg=("✅ " + wps_msg) if wps_ok else wps_msg,
        duplicate_warn=dup_warn,
    )
    db.update_batch_wps_status(batch["id"], wps_ok, wps_msg, report_text=report_text)

    # Re-export Excel with updated WPS sync badge
    snap = db.get_ledger_snapshot()
    excel_exporter.export_latest_excel(snap)

    return {
        "ok": True,
        "batch_id": batch["id"],
        "extracted": extracted,
        "items_added": batch["items"],
        "vouchers": batch["vouchers"],
        "duplicate_warning": dup_warn,
        "wps_synced": wps_ok,
        "wps_msg": wps_msg,
        "report_text": report_text,
        "summary": snap["summary"],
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
    lan_ip = _detect_lan_ip()
    snap = db.get_ledger_snapshot()
    return web.json_response(
        {
            "ok": True,
            "service": "lazy_ledger_app",
            "lan_ip": lan_ip,
            "port": PORT,
            "lan_url": f"http://{lan_ip}:{PORT}",
            "local_url": f"http://127.0.0.1:{PORT}",
            "summary": snap["summary"],
        }
    )


async def handle_get_ledger(request: web.Request) -> web.Response:
    if not _check_auth(request):
        return web.json_response({"ok": False, "error": "API Token 校验失败"}, status=401)
    snap = db.get_ledger_snapshot()
    snap["lan_ip"] = _detect_lan_ip()
    snap["port"] = PORT
    snap["lan_url"] = f"http://{snap['lan_ip']}:{PORT}"
    return web.json_response({"ok": True, **snap})


async def handle_ingest(request: web.Request) -> web.Response:
    if not _check_auth(request):
        return web.json_response({"ok": False, "error": "API Token 校验失败"}, status=401)

    source = request.query.get("source", "pwa")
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
            elif part.filename or part.name in ("file", "files", "image", "images", "photo", "photos"):
                data = await part.read(decode=False)
                if data:
                    images.append((data, part.filename or f"upload_{len(images)+1}.jpg", part.headers.get("Content-Type", "image/jpeg")))
    elif "application/json" in ctype:
        body = await request.json()
        if body.get("source"):
            source = str(body["source"])
        b64_items: list[str] = []
        if isinstance(body.get("images_base64"), list):
            b64_items.extend(str(x) for x in body["images_base64"] if x)
        elif isinstance(body.get("images_base64"), str) and body["images_base64"].strip():
            # iOS Shortcuts sometimes joins multiple Base64 lines with newline or comma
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
                if "png" in header.lower():
                    mime = "image/png"
            s = "".join(s.split())
            try:
                raw_b = base64.b64decode(s)
                if raw_b:
                    images.append((raw_b, f"shortcut_{idx}.jpg", mime))
            except Exception as e:
                return web.json_response({"ok": False, "error": f"第 {idx} 张 Base64 图片解码失败: {e}"}, status=400)
    else:
        # Raw image body fallback (iOS Shortcut sending single raw photo)
        raw_b = await request.read()
        if raw_b:
            images.append((raw_b, "shortcut_raw.jpg", ctype or "image/jpeg"))

    if not images:
        msg = "未收到任何图片，请选择销售单或转账截图后再试。"
        if resp_format == "text":
            return web.Response(text=f"❌ {msg}", status=400)
        return web.json_response({"ok": False, "error": msg}, status=400)

    try:
        result = await asyncio.to_thread(_process_images_sync, images, source, True)
    except Exception as e:
        err_msg = f"AI 识图或入账失败：{e}"
        if resp_format == "text":
            return web.Response(text=f"❌ {err_msg}", status=500)
        return web.json_response({"ok": False, "error": err_msg}, status=500)

    if resp_format == "text":
        return web.Response(text=result["report_text"], content_type="text/plain", charset="utf-8")
    return web.json_response(result)


async def handle_stage_upload(request: web.Request) -> web.Response:
    """Two-step staged upload for WeChat Mini Program wx.uploadFile (1 file per request)."""
    if not _check_auth(request):
        return web.json_response({"ok": False, "error": "API Token 校验失败"}, status=401)
    reader = await request.multipart()
    batch_key = request.query.get("batch_key", "").strip()
    file_bytes = b""
    file_name = "mp_upload.jpg"
    mime_type = "image/jpeg"
    while True:
        part = await reader.next()
        if part is None:
            break
        if part.name == "batch_key":
            batch_key = (await part.text()).strip()
        elif part.filename or part.name in ("file", "image"):
            file_bytes = await part.read(decode=False)
            file_name = part.filename or file_name
            mime_type = part.headers.get("Content-Type", mime_type)

    if not batch_key:
        batch_key = uuid.uuid4().hex[:12]
    safe_key = "".join(c for c in batch_key if c.isalnum() or c in ("-", "_"))[:40]
    if not file_bytes:
        return web.json_response({"ok": False, "error": "未收到文件"}, status=400)

    target_dir = STAGE_DIR / safe_key
    target_dir.mkdir(parents=True, exist_ok=True)
    idx = len(list(target_dir.glob("*"))) + 1
    ext = Path(file_name).suffix.lower() if Path(file_name).suffix else ".jpg"
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        ext = ".jpg"
    out = target_dir / f"{idx:02d}_{uuid.uuid4().hex[:6]}{ext}"
    out.write_bytes(file_bytes)
    return web.json_response({"ok": True, "batch_key": safe_key, "staged_count": idx})


async def handle_stage_commit(request: web.Request) -> web.Response:
    if not _check_auth(request):
        return web.json_response({"ok": False, "error": "API Token 校验失败"}, status=401)
    body = await request.json()
    safe_key = "".join(c for c in str(body.get("batch_key") or "") if c.isalnum() or c in ("-", "_"))[:40]
    source = str(body.get("source") or "miniprogram")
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
        result = await asyncio.to_thread(_process_images_sync, images, source, True)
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
    if not _check_auth(request):
        return web.json_response({"ok": False, "error": "API Token 校验失败"}, status=401)
    body = await request.json()
    name = str(body.get("product_name") or "").strip()
    if not name:
        return web.json_response({"ok": False, "error": "产品名称不能为空"}, status=400)
    item = db.add_manual_item(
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
    if not _check_auth(request):
        return web.json_response({"ok": False, "error": "API Token 校验失败"}, status=401)
    item_id = int(request.match_info["item_id"])
    body = await request.json()
    updated = db.update_item(item_id, body)
    if not updated:
        return web.json_response({"ok": False, "error": "未找到该条记录"}, status=404)
    snap = db.get_ledger_snapshot()
    excel_exporter.export_latest_excel(snap)
    return web.json_response({"ok": True, "item": updated, "summary": snap["summary"]})


async def handle_delete_item(request: web.Request) -> web.Response:
    if not _check_auth(request):
        return web.json_response({"ok": False, "error": "API Token 校验失败"}, status=401)
    item_id = int(request.match_info["item_id"])
    ok = db.delete_item(item_id)
    if not ok:
        return web.json_response({"ok": False, "error": "记录不存在或已删除"}, status=404)
    snap = db.get_ledger_snapshot()
    excel_exporter.export_latest_excel(snap)
    return web.json_response({"ok": True, "summary": snap["summary"]})


async def handle_export_xlsx(request: web.Request) -> web.Response:
    snap = db.get_ledger_snapshot()
    data = excel_exporter.build_excel_bytes(snap)
    excel_exporter.LATEST_XLSX_PATH.parent.mkdir(parents=True, exist_ok=True)
    excel_exporter.LATEST_XLSX_PATH.write_bytes(data)
    date_tag = datetime.now().strftime("%Y%m%d")
    fname = f"懒人采购对账总表_{date_tag}.xlsx"
    return web.Response(
        body=data,
        headers={
            "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(fname)}",
        },
    )


async def handle_get_settings(request: web.Request) -> web.Response:
    return web.json_response({"ok": True, "settings": db.get_settings()})


async def handle_save_settings(request: web.Request) -> web.Response:
    body = await request.json()
    settings = db.update_settings(body)
    snap = db.get_ledger_snapshot()
    excel_exporter.export_latest_excel(snap)
    return web.json_response({"ok": True, "settings": settings})


async def handle_get_wps_script(request: web.Request) -> web.Response:
    return web.json_response({"ok": True, "script": wps_sync.get_airscript_source()})


async def handle_wps_test(request: web.Request) -> web.Response:
    body = await request.json()
    settings = db.get_settings()
    url = str(body.get("wps_webhook_url") or settings.get("wps_webhook_url") or "").strip()
    tok = str(body.get("wps_airscript_token") or settings.get("wps_airscript_token") or "").strip()
    ok, msg, raw = await asyncio.to_thread(wps_sync.test_wps_connection, url, tok)
    return web.json_response({"ok": ok, "message": msg, "detail": raw})


async def handle_wps_sync_all(request: web.Request) -> web.Response:
    snap = db.get_ledger_snapshot()
    ok, msg = await asyncio.to_thread(wps_sync.sync_full_ledger_to_wps, snap)
    if ok:
        db.mark_all_batches_wps_synced(msg)
        snap = db.get_ledger_snapshot()
        excel_exporter.export_latest_excel(snap)
    return web.json_response({"ok": ok, "message": msg})


async def handle_voucher_file(request: web.Request) -> web.StreamResponse:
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
    app.router.add_get("/api/ledger", handle_get_ledger)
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
    app.router.add_get("/vouchers/{filename}", handle_voucher_file)
    app.router.add_static("/static", STATIC_DIR, show_index=False)
    return app


if __name__ == "__main__":
    lan_ip = _detect_lan_ip()
    print("=" * 60)
    print("  懒人AI记账助手 (Lazy Ledger) 已启动!")
    print(f"  本机打开: http://127.0.0.1:{PORT}")
    print(f"  iPhone/同Wi-Fi打开: http://{lan_ip}:{PORT}")
    print("=" * 60)
    web.run_app(create_app(), host="0.0.0.0", port=PORT, print=None)
