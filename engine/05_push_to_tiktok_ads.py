#!/usr/bin/env python3
"""Step 5: Dual-Mode TikTok Shop GMV Max Creative Push Engine (Browser Assist + Official Marketing API v1.3).

Two sanctioned, transparent push modes sharing one deduplication ledger (`output/_pushed_ads_ledger.json`):
  1. `browser` (Ready NOW without developer API):
     - Launches a VISIBLE local Google Chrome window using a persistent profile (`config/seller_browser_profile/`)
       so you stay logged into TikTok Shop Seller Center (seller-vn.tiktok.com).
     - NEVER bypasses login or CAPTCHAs: waits cleanly while you log in / open the target GMV Max campaign's
       "Add Videos / Upload" panel, then automatically injects the queued local MP4 batch into the page's
       native `<input type="file">` uploader, waits for upload progress, and records pushed files in the ledger.
  2. `api` (Official TikTok Marketing API v1.3 — unattended 500/day once Access Token is configured):
     - Uploads each queued MP4 via `POST /open_api/v1.3/file/video/ad/upload/` (multipart + MD5 signature) -> `video_id`.
     - Attaches uploaded `video_id`s to the target Product GMV Max campaign via `POST /open_api/v1.3/campaign/gmv_max/update/`
       (or standard ad video library if campaign_id is blank).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
from pathlib import Path
import time
import urllib.error
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config/tiktok_ads.json"
PROFILE_DIR = ROOT / "config/seller_browser_profile"
API_BASE = "https://business-api.tiktok.com/open_api/v1.3"

DEFAULT_ADS_CONFIG = {
    "mode": "api",  # "browser" | "api" (P1 Approved: safe library upload with V2 double-gate!)
    "seller_gmv_url": "https://seller-vn.tiktok.com/compass/gmv-max",
    "access_token": "",
    "advertiser_id": "7711302844036775943",
    "store_id": "7494953502464379278",
    "campaign_id": "",
    "item_group_id": "",
    "batch_size": 10,
    "only_approved": True,
}


def _load_api_client():
    import sys
    eng_dir = str(ROOT / "engine")
    if eng_dir not in sys.path:
        sys.path.insert(0, eng_dir)
    import tiktok_marketing_api_client as tt_api
    return tt_api


def load_ads_config() -> dict:
    cfg = dict(DEFAULT_ADS_CONFIG)
    if CONFIG_PATH.exists():
        try:
            saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                cfg.update({k: v for k, v in saved.items() if v is not None})
        except Exception:
            pass
    cfg["mode"] = "api" if cfg.get("mode") == "api" else "browser"
    cfg["batch_size"] = max(1, min(100, int(cfg.get("batch_size", 10) or 10)))
    cfg["only_approved"] = bool(cfg.get("only_approved", False))
    return cfg


def save_ads_config(updates: dict) -> dict:
    old = load_ads_config()
    new_tok = str(updates.get("access_token", "") or "").strip()
    adv = str(updates.get("advertiser_id", old["advertiser_id"]) or "").strip()
    sid = str(updates.get("store_id", old["store_id"]) or "").strip()
    tt_api = _load_api_client()
    if adv or sid:
        adv, sid = tt_api.assert_b_shop_only(adv or tt_api.B_SHOP_ADVERTISER_ID, sid or tt_api.B_SHOP_STORE_ID)
    merged = {
        "mode": "api" if updates.get("mode", old["mode"]) == "api" else "browser",
        "seller_gmv_url": str(updates.get("seller_gmv_url", old["seller_gmv_url"]) or "").strip() or DEFAULT_ADS_CONFIG["seller_gmv_url"],
        "access_token": new_tok if new_tok else old.get("access_token", ""),
        "advertiser_id": adv,
        "store_id": sid,
        "campaign_id": str(updates.get("campaign_id", old["campaign_id"]) or "").strip(),
        "item_group_id": str(updates.get("item_group_id", old["item_group_id"]) or "").strip(),
        "batch_size": max(1, min(100, int(updates.get("batch_size", old["batch_size"]) or 10))),
        "only_approved": bool(updates.get("only_approved", old["only_approved"])),
    }
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    return merged


def load_push_ledger(out_dir: Path) -> dict:
    p = out_dir / "_pushed_ads_ledger.json"
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def save_push_ledger(out_dir: Path, ledger: dict):
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "_pushed_ads_ledger.json").write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")


def get_push_queue(sku_dir: Path, only_approved: bool = True) -> dict:
    """Return pending-to-push MP4s (checking Video Factory V2 `05_approved_ready` + `in_stock` gate + legacy output)."""
    sku_id = sku_dir.name
    out_dir = sku_dir / "output"
    ledger = load_push_ledger(out_dir)
    ometa = {}
    mp = out_dir / "_output_meta.json"
    if mp.exists():
        try:
            ometa = json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            ometa = {}

    tt_api = _load_api_client()
    v2_gates = {r["sku"]: r for r in tt_api.get_v2_sku_gate_summary()}
    v2_info = v2_gates.get(sku_id)

    pending: list[Path] = []
    pushed: list[str] = []
    skipped_rejected = 0
    skipped_gate = 0

    # Priority 1: Video Factory V2 visual-agent approved MP4s (`E:\TK_Video_Factory_V2\05_approved_ready\<sku>\`)
    v2_ap_dir = tt_api.V2_VAULT_ROOT / "05_approved_ready" / sku_id
    if v2_ap_dir.exists():
        for mp4 in sorted(v2_ap_dir.glob("*.mp4"), key=lambda x: x.stat().st_mtime):
            if mp4.name in ledger:
                pushed.append(mp4.name)
                continue
            ok_g, _ = tt_api.check_v2_upload_gate(sku_id, mp4, require_approved=only_approved)
            if ok_g:
                pending.append(mp4)
            else:
                skipped_gate += 1

    # Priority 2: Workspace `products/<sku>/output/` MP4s (still subject to V2 `in_stock` & approval gate!)
    if out_dir.exists():
        seen_names = {p.name for p in pending} | set(pushed)
        for mp4 in sorted(out_dir.glob("*.mp4"), key=lambda x: x.stat().st_mtime):
            if mp4.name in seen_names:
                continue
            st = (ometa.get(mp4.name) or {}).get("status", "pending")
            if st == "rejected":
                skipped_rejected += 1
                continue
            if mp4.name in ledger:
                pushed.append(mp4.name)
                continue
            ok_g, _ = tt_api.check_v2_upload_gate(sku_id, mp4, require_approved=only_approved)
            if not ok_g:
                skipped_gate += 1
                continue
            pending.append(mp4)

    return {
        "pending": pending,
        "pending_names": [p.name for p in pending],
        "pushed_count": len(pushed),
        "skipped_rejected": skipped_rejected,
        "skipped_gate": skipped_gate,
        "v2_gate": v2_info,
        "ledger": ledger,
    }


# =============================================================================
# MODE B: OFFICIAL TIKTOK MARKETING API v1.3 (500 ads/day unattended)
# =============================================================================
def _api_json_request(method: str, endpoint: str, token: str, payload: dict | None = None, query: str = "", timeout: int = 30) -> dict:
    url = f"{API_BASE}{endpoint}" + (f"?{query}" if query else "")
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Access-Token": token,
            "Content-Type": "application/json",
            "User-Agent": "TikTokFactory/2.0",
        },
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"TikTok API HTTP {e.code}: {err_body[:260]}") from e


def _api_upload_video(mp4: Path, token: str, advertiser_id: str) -> str:
    """Upload local MP4 to TikTok Ads library via official multipart /file/video/ad/upload/."""
    raw_bytes = mp4.read_bytes()
    md5_sig = hashlib.md5(raw_bytes).hexdigest()
    boundary = f"----TTFactory{uuid.uuid4().hex}"
    fields = {
        "advertiser_id": advertiser_id,
        "upload_type": "UPLOAD_BY_FILE",
        "file_name": mp4.name,
        "video_signature": md5_sig,
    }
    body = bytearray()
    for k, v in fields.items():
        body.extend(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf-8"))
    mime = mimetypes.guess_type(str(mp4))[0] or "video/mp4"
    body.extend(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"video_file\"; filename=\"{mp4.name}\"\r\nContent-Type: {mime}\r\n\r\n".encode("utf-8")
    )
    body.extend(raw_bytes)
    body.extend(f"\r\n--{boundary}--\r\n".encode("utf-8"))

    req = urllib.request.Request(
        f"{API_BASE}/file/video/ad/upload/",
        data=bytes(body),
        headers={
            "Access-Token": token,
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "User-Agent": "TikTokFactory/2.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            res = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"上传视频 HTTP {e.code}: {err_body[:260]}") from e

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
    return str(vid)


def test_api_connection(cfg: dict | None = None) -> dict:
    tt_api = _load_api_client()
    c = cfg or load_ads_config()
    tok = c.get("access_token", "").strip()
    adv = c.get("advertiser_id", "").strip() or tt_api.B_SHOP_ADVERTISER_ID
    sid = c.get("store_id", "").strip() or tt_api.B_SHOP_STORE_ID
    adv, sid = tt_api.assert_b_shop_only(adv, sid)
    if not tok:
        return {"ok": False, "error": "请先填写 TikTok Marketing API 的 Access Token 并保存。"}
    t0 = time.time()
    q = f"advertiser_ids=%5B%22{adv}%22%5D"
    res = _api_json_request("GET", "/advertiser/info/", tok, query=q, timeout=20)
    if res.get("code") != 0:
        return {"ok": False, "error": f"API code={res.get('code')}: {res.get('message')}"}
    info = ((res.get("data") or {}).get("list") or [{}])[0]
    return {
        "ok": True,
        "latency_s": round(time.time() - t0, 2),
        "advertiser_id": adv,
        "store_id": sid,
        "advertiser_name": info.get("name", adv),
        "status": info.get("status", "OK"),
        "shop_lock": "B_SHOP_ONLY",
    }


def push_via_api(sku_dir: Path, cfg: dict, batch: list[Path], ledger: dict) -> int:
    tt_api = _load_api_client()
    tok = cfg.get("access_token", "").strip()
    adv = cfg.get("advertiser_id", "").strip() or tt_api.B_SHOP_ADVERTISER_ID
    camp_id = cfg.get("campaign_id", "").strip()
    store_id = cfg.get("store_id", "").strip() or tt_api.B_SHOP_STORE_ID
    adv, store_id = tt_api.assert_b_shop_only(adv, store_id)
    if not tok:
        raise RuntimeError("官方 API 模式缺少 B 店 Access Token，请先在【🚀 投流推送】页确认配置。")

    sku_id = sku_dir.name
    require_approved = bool(cfg.get("only_approved", True))
    out_dir = sku_dir / "output"
    uploaded_ids: list[str] = []
    uploaded_files: list[str] = []
    total = len(batch)
    print(
        f"=== TikTok Marketing API v1.3 安全直传启动 | B店硬锁={adv} | 目标={camp_id or '仅传B店素材库(0动预算/ROI)'} | 双门禁=ON | 待推={total} 条 ===",
        flush=True,
    )

    for idx, mp4 in enumerate(batch, 1):
        try:
            ok_gate, gate_reason = tt_api.check_v2_upload_gate(sku_id, mp4, require_approved=require_approved)
            if not ok_gate:
                print(f"  [拦截·V2双门禁] {mp4.name}: {gate_reason}", flush=True)
                continue
            vid = _api_upload_video(mp4, tok, adv)
            uploaded_ids.append(vid)
            uploaded_files.append(mp4.name)
            ledger[mp4.name] = {
                "mode": "api",
                "video_id": vid,
                "advertiser_id": adv,
                "campaign_id": camp_id,
                "gate_reason": gate_reason,
                "pushed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "status": "uploaded_library",
            }
            save_push_ledger(out_dir, ledger)
            print(f"[PROGRESS {idx}/{total} | 已上传={len(uploaded_ids)}] {mp4.name} -> video_id={vid} ({gate_reason})", flush=True)
        except Exception as exc:
            print(f"  [API Error] {mp4.name}: {exc}", flush=True)

    # Only attach custom_anchor_video_id if Boss explicitly picked a target campaign_id (NEVER touches budget/roas_bid/status!)
    if uploaded_ids and camp_id:
        print(f"正在将 {len(uploaded_ids)} 条 video_id 绑定到 B 店 GMV Max 计划 ({camp_id} · 绝不修改预算/ROI)...", flush=True)
        upd_payload: dict = {
            "advertiser_id": adv,
            "campaign_id": camp_id,
            "custom_anchor_video_id": uploaded_ids,
            "store_id": store_id,
        }
        try:
            res = _api_json_request("POST", "/campaign/gmv_max/update/", tok, payload=upd_payload, timeout=30)
            if res.get("code") == 0:
                for fn in uploaded_files:
                    ledger[fn]["status"] = "attached_gmv_max"
                save_push_ledger(out_dir, ledger)
                print(f"=== 已成功把 {len(uploaded_ids)} 条视频追加到 B 店 GMV Max 计划 {camp_id}！ ===", flush=True)
            else:
                print(f"  [提示] 视频已全部传进广告素材库，但自动挂计划返回 code={res.get('code')}: {res.get('message')}", flush=True)
        except Exception as exc:
            print(f"  [提示] 视频已传进素材库，自动绑定 GMV Max 计划失败（可在后台直接勾选素材库视频）: {exc}", flush=True)
    return len(uploaded_ids)


# =============================================================================
# MODE A: VISIBLE LOGGED-IN SELLER CENTER BROWSER ASSIST (Ready NOW!)
# =============================================================================
def _find_chrome_exe() -> str | None:
    for p in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ):
        if Path(p).exists():
            return p
    return None


def push_via_browser(sku_dir: Path, cfg: dict, batch: list[Path], ledger: dict) -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("未安装 playwright，请先运行 pip install playwright。") from exc

    chrome_exe = _find_chrome_exe()
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    target_url = cfg.get("seller_gmv_url") or DEFAULT_ADS_CONFIG["seller_gmv_url"]
    out_dir = sku_dir / "output"
    file_paths = [str(p.resolve()) for p in batch]

    print(f"=== 启动可见浏览器辅助上传模式 | 待推 {len(batch)} 条成片 ===", flush=True)
    print(f"  目标店铺后台链接: {target_url}", flush=True)
    print("  [指引 1] 即将弹出独立的 Chrome 窗口（登录态会自动保存在本地，以后无需重复扫码）。", flush=True)
    print("  [指引 2] 如弹出登录或验证码，请你本人手动完成，并点进目标 GMV Max 计划的【添加视频 / 上传视频】弹窗。", flush=True)
    print("  [指引 3] 一旦页面出现视频上传框，脚本会自动把这批本地 MP4 全部注入上传！", flush=True)
    print(f"[PROGRESS 0/{len(batch)} | 等待进入上传页] 等待检测到视频上传框...", flush=True)

    with sync_playwright() as pw:
        launch_kw: dict = {
            "user_data_dir": str(PROFILE_DIR),
            "headless": False,
            "viewport": {"width": 1380, "height": 880},
            "args": ["--disable-blink-features=AutomationControlled"],
        }
        if chrome_exe:
            launch_kw["executable_path"] = chrome_exe
        ctx = pw.chromium.launch_persistent_context(**launch_kw)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(target_url, wait_until="domcontentloaded", timeout=60000)

        # Wait up to 5 minutes for user to finish manual login/CAPTCHA and navigate to the upload input
        deadline = time.time() + 300
        injected = False
        while time.time() < deadline:
            # Scan all open pages/tabs in case Seller Center opened the GMV Max campaign in a new tab!
            for pg in list(ctx.pages):
                try:
                    loc = pg.locator('input[type="file"][accept*="video"], input[type="file"][accept*="mp4"], input[type="file"]')
                    cnt = loc.count()
                    if cnt > 0:
                        for i in range(cnt):
                            inp = loc.nth(i)
                            acc = (inp.get_attribute("accept") or "").lower()
                            if "image" in acc and "video" not in acc and "mp4" not in acc:
                                continue
                            print(f"  [检测到上传框] 正在向当前页面自动注入 {len(file_paths)} 个本地 MP4 文件...", flush=True)
                            try:
                                inp.set_input_files(file_paths)
                            except Exception:
                                # Fallback if input does not support multiple files: inject one by one
                                for f_idx, fp in enumerate(file_paths, 1):
                                    inp.set_input_files(fp)
                                    print(f"[PROGRESS {f_idx}/{len(batch)} | 逐条注入上传] {Path(fp).name}", flush=True)
                                    time.sleep(2.5)
                            injected = True
                            break
                    if injected:
                        break
                except Exception:
                    continue
            if injected:
                break
            time.sleep(2.0)

        if not injected:
            print("  [超时] 5 分钟内未检测到视频上传框（可能停留在登录页或未点开【上传视频】按钮）。请打开上传弹窗后再点重试。", flush=True)
            ctx.close()
            return 0

        print(f"[PROGRESS {len(batch)}/{len(batch)} | 已注入 {len(batch)} 条视频] 请在浏览器中等待上传条读完并点击【保存/提交】！", flush=True)
        for mp4 in batch:
            ledger[mp4.name] = {
                "mode": "browser",
                "campaign_id": target_url,
                "pushed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "status": "injected_browser",
            }
        save_push_ledger(out_dir, ledger)
        print("  [完成] 已记录到推送账本（避免重复上传）。浏览器窗口将保持打开，供你确认上传进度并点击提交；关闭窗口即可结束任务。", flush=True)
        # Keep browser alive until user closes it (or max 10 min) so uploads finish cleanly!
        keep_until = time.time() + 600
        while time.time() < keep_until and len(ctx.pages) > 0:
            time.sleep(2.0)
        try:
            ctx.close()
        except Exception:
            pass
    return len(batch)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sku-dir", required=True)
    ap.add_argument("--mode", default="", choices=["", "browser", "api"])
    ap.add_argument("--batch-size", type=int, default=0)
    args = ap.parse_args()

    cfg = load_ads_config()
    mode = args.mode or cfg["mode"]
    batch_sz = args.batch_size or cfg["batch_size"]
    sku_dir = Path(args.sku_dir)

    q = get_push_queue(sku_dir, only_approved=cfg["only_approved"])
    pending: list[Path] = q["pending"]
    if not pending:
        print(f"=== 当前 SKU 无待推送的新成片（已推送 {q['pushed_count']} 条 · 已作废跳过 {q['skipped_rejected']} 条）===", flush=True)
        return

    batch = pending[:batch_sz]
    if mode == "api":
        push_via_api(sku_dir, cfg, batch, q["ledger"])
    else:
        push_via_browser(sku_dir, cfg, batch, q["ledger"])


if __name__ == "__main__":
    main()
