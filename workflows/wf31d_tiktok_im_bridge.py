#!/usr/bin/env python3
"""
WF31D: Zalo -> TikTok Affiliate In-App IM Bridge (Zalo 聊信任 + TikTok 站内私信一键挂车闭环).

For every creator who connected on Zalo and provided/matched a TikTok `@handle`:
  1. Path A (0-Quota Existing Thread): Searches `@handle` in `seller-vn.tiktok.com/affiliate/im`.
     If a thread already exists (any level 0–8!), immediately sends a warm Vietnamese follow-up
     referencing our Zalo conversation + shop name `Kim Cát Tâm Điện` + 5-SKU IDs (and attaches
     a clickable in-app product card if the IM toolbar offers one).
  2. Path B (New IM via Creator Detail): If not in IM yet, opens `affiliate.tiktok.com/affiliate/creator`,
     locates `@handle`, checks if the Message (`alliance-icon-Message`) button is enabled (always
     enabled for Lv0-2 unlimited quota, and automatically enabled for Lv3-8 upon weekly quota reset).
     - If enabled -> opens IM, sends warm Vietnamese message, logs `sent` in `config/wf31d_tiktok_im_ledger.json`.
     - If disabled (Lv3-8 weekly quota currently 0) -> logs `queued_waiting_quota_reset` cleanly so it
       auto-fires the instant weekly quota resets or the creator initiates IM!
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import sys
import time
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser, install_bytedance_blocker
from koc_trust_pack import IMG_08_TIKTOK_IM_SAFE, send_tiktok_im_safe_image  # noqa: E402
from wf30_koc_zalo_crm import DB_PATH, init_db  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
SHOP_ID = "7494953502464379278"
IM_URL = f"https://seller-vn.tiktok.com/affiliate/im?shop_region=VN&shop_id={SHOP_ID}"
FIND_URL = f"https://affiliate.tiktok.com/affiliate/creator?shop_region=VN&shop_id={SHOP_ID}"
COMMITMENTS_PATH = ROOT / "config" / "zalo_vip_commitments.json"
LEDGER_PATH = ROOT / "config" / "wf31d_tiktok_im_ledger.json"


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")


def _load_ledger() -> dict:
    if LEDGER_PATH.exists():
        try:
            d = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                d.setdefault("sent", {})
                d.setdefault("queued_quota", {})
                d.setdefault("history", [])
                return d
        except Exception:
            pass
    return {"sent": {}, "queued_quota": {}, "history": []}


def _save_ledger(data: dict) -> None:
    data["updated_at_vn"] = _now_vn()
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = LEDGER_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(LEDGER_PATH)


def _collect_pending_zalo_handles(ledger: dict, explicit_handles: list[str] | None = None) -> list[dict]:
    """Collect Zalo-connected creators with TikTok handles not yet sent an in-app TikTok IM bridge."""
    sent = ledger.get("sent") or {}
    out: dict[str, dict] = {}

    if explicit_handles:
        for h in explicit_handles:
            hl = h.lstrip("@").strip().lower()
            if hl and hl not in sent:
                out[hl] = {"handle": hl, "zalo_name": hl, "source": "cli"}
        return list(out.values())

    # 1) Commitments ledger (highest priority: creators who actively messaged us on Zalo!)
    if COMMITMENTS_PATH.exists():
        try:
            cmt = json.loads(COMMITMENTS_PATH.read_text(encoding="utf-8"))
            for it in (cmt.get("items") or []):
                hl = str(it.get("handle_lower") or it.get("handle") or "").lstrip("@").strip().lower()
                if hl and hl not in sent and hl not in out:
                    out[hl] = {
                        "handle": hl,
                        "zalo_name": str(it.get("zalo_name") or hl),
                        "source": "zalo_commitment",
                    }
        except Exception:
            pass

    # 2) CRM creators who accepted Zalo friend / replied on Zalo
    try:
        conn = init_db(DB_PATH)
        rows = conn.execute(
            """SELECT handle_lower, nick, zalo_status FROM creators
               WHERE length(handle_lower) >= 3
                 AND zalo_status IN ('已加好友', '已报ID待发VIP9链', '已发直链待挂车', '合作中')
               ORDER BY gmv_vnd DESC LIMIT 20"""
        ).fetchall()
        conn.close()
        for hl, nick, st in rows:
            hl_c = str(hl or "").lstrip("@").strip().lower()
            if hl_c and hl_c not in sent and hl_c not in out:
                out[hl_c] = {"handle": hl_c, "zalo_name": str(nick or hl_c), "source": f"crm:{st}"}
    except Exception:
        pass

    return list(out.values())


def _build_tiktok_im_text(zalo_name: str, handle: str) -> str:
    return (
        f"Chào {zalo_name} (@{handle}) ạ ❤️ Mình là bên kho Bình Dương - shop Kim Cát Tâm Điện vừa nhắn tin với bạn bên Zalo đây nha!\n"
        "Mình nhắn thẳng trong TikTok để bạn bấm vào tên shop Kim Cát Tâm Điện gắn giỏ hàng ngay trong 3 giây (không sợ lỗi link mở từ Zalo):\n"
        "• Mút nhám tẩy cặn kính (17.9K · HH 15% + Ads 7% · CÓ MẪU FREE)\n"
        "• Khăn lưới bạc 1 lớp (19K/10m · HH 15% + Ads 7%)\n"
        "• Dao tỉa lông mày 2 đầu (17K · HH 16% + Ads 7%)\n"
        "• Giá đỡ laptop mini 7mm (37K · HH 16% + Ads 7%)\n"
        "• Bông rửa mặt oval (17K · HH 15% + Ads 7%)\n"
        "Bạn gắn giỏ & bật Ủy quyền hàng loạt Ads, lên clip nhắn mình 1 tiếng là shop bơm ngay 50K₫ Ads GMV Max kéo view cho kênh nhé! ✨"
    )


def _send_im_in_active_thread(page, text: str) -> bool:
    ta = page.locator("textarea[placeholder*='发送消息'], textarea[placeholder*='消息'], textarea").first
    if ta.count() == 0 or not ta.is_visible():
        return False
    ta.click(force=True, timeout=4000)
    ta.fill(text)
    page.wait_for_timeout(600)
    send_btn = page.get_by_role("button", name="发送", exact=True).last
    if send_btn.count() > 0 and send_btn.is_visible() and not send_btn.is_disabled():
        send_btn.click(force=True, timeout=4000)
    else:
        ta.press("Enter")
    page.wait_for_timeout(1800)
    return True


def run_bridge(
    apply: bool = False,
    cdp_port: int = 9222,
    max_targets: int = 5,
    explicit_handles: list[str] | None = None,
) -> dict:
    ledger = _load_ledger()
    targets = _collect_pending_zalo_handles(ledger, explicit_handles)[:max_targets]
    if not targets:
        print("[WF31D] No pending Zalo-connected handles need TikTok IM bridge.", flush=True)
        return {"ok": True, "processed": 0, "sent": [], "queued_quota": []}

    print(f"=== 🔗 WF31D Zalo->TikTok 站内私信闭环启动 | targets={len(targets)} | apply={apply} | CDP={cdp_port} ===", flush=True)
    sent_now: list[str] = []
    queued_now: list[str] = []

    ensure_cdp_browser(port=cdp_port, sync_from_port=9223)
    with acquire_cdp_lock("WF31D_IM_BRIDGE", wait_timeout_s=180, port=cdp_port):
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
            ctx = br.contexts[0]
            page = ctx.new_page()
            install_bytedance_blocker(page)
            try:
                page.set_viewport_size({"width": 1440, "height": 900})
                for item in targets:
                    handle = item["handle"]
                    zname = item["zalo_name"]
                    msg_vi = _build_tiktok_im_text(zname, handle)

                    # Path A: Try zero-quota existing IM inbox thread first!
                    page.goto(IM_URL, wait_until="domcontentloaded", timeout=35000)
                    page.wait_for_timeout(5000)
                    s_inp = page.locator("input[placeholder*='搜索用户'], input[placeholder*='搜索']").first
                    found_existing = False
                    if s_inp.count() > 0:
                        s_inp.click(force=True)
                        s_inp.fill("")
                        s_inp.fill(handle)
                        page.wait_for_timeout(2800)
                        hit_pt = page.evaluate(
                            """(h) => {
                                const low = h.toLowerCase();
                                for (const el of document.querySelectorAll('div, li')) {
                                    const r = el.getBoundingClientRect();
                                    const t = (el.innerText || '').trim();
                                    if (r.x > 160 && r.x < 460 && r.y > 70 && r.y < 850 && r.height > 30 && r.height < 130 && t.toLowerCase().includes(low)) {
                                        return {x: r.x + r.width/2, y: r.y + r.height/2};
                                    }
                                }
                                return null;
                            }""",
                            handle,
                        )
                        if hit_pt:
                            page.mouse.click(hit_pt["x"], hit_pt["y"])
                            page.wait_for_timeout(2000)
                            found_existing = True

                    if found_existing:
                        print(f"  [PATH-A ZERO-QUOTA IM] Found existing thread for @{handle} ({zname})!", flush=True)
                        if apply and _send_im_in_active_thread(page, msg_vi):
                            img_ok = False
                            img_sent_map = ledger.setdefault("safe_card_sent", {})
                            if handle not in img_sent_map and send_tiktok_im_safe_image(page, IMG_08_TIKTOK_IM_SAFE):
                                img_sent_map[handle] = _now_vn()
                                img_ok = True
                            ledger["sent"][handle] = {"at_vn": _now_vn(), "path": "existing_im", "zalo_name": zname, "safe_card": img_ok}
                            ledger["queued_quota"].pop(handle, None)
                            ledger["history"].append({"at_vn": _now_vn(), "handle": handle, "status": "sent_existing_im", "safe_card": img_ok})
                            sent_now.append(handle)
                            print(f"  [✅ SENT TIKTOK IM] @{handle} (Path A | safe_card={img_ok})", flush=True)
                        continue

                    # Path B: Check Creator Detail Message icon (enabled for Lv0-2 unlimited OR when Lv3-8 quota > 0)
                    page.goto(FIND_URL, wait_until="domcontentloaded", timeout=35000)
                    page.wait_for_timeout(4000)
                    f_inp = page.locator("input[placeholder*='搜索姓名']").first
                    if f_inp.count() == 0:
                        continue
                    f_inp.click(force=True)
                    f_inp.fill(handle)
                    page.wait_for_timeout(800)
                    page.keyboard.press("Enter")
                    page.wait_for_timeout(3500)

                    row_loc = page.locator("tr").filter(has_text=handle).first
                    if row_loc.count() == 0:
                        print(f"  [SKIP] @{handle} not found in Find Creators.", flush=True)
                        continue

                    pages_before = len(ctx.pages)
                    row_loc.get_by_text(handle, exact=False).first.click(force=True)
                    page.wait_for_timeout(3500)
                    d_pg = ctx.pages[-1] if len(ctx.pages) > pages_before else page
                    try:
                        d_pg.get_by_text(handle, exact=False).first.wait_for(timeout=15000)
                        d_pg.wait_for_timeout(1500)
                        d_pg.mouse.move(100, 100)
                        btn_state = d_pg.evaluate(
                            """() => {
                                const inv = Array.from(document.querySelectorAll('button')).find(b => (b.innerText || '').trim() === '邀请');
                                if (!inv) return null;
                                const ir = inv.getBoundingClientRect();
                                const sibs = Array.from(document.querySelectorAll('button')).filter(b => {
                                    const r = b.getBoundingClientRect();
                                    return r.x > ir.right - 2 && Math.abs(r.y - ir.y) < 15 && r.width > 20;
                                }).sort((a, b) => a.getBoundingClientRect().x - b.getBoundingClientRect().x);
                                if (!sibs.length) return null;
                                const b = sibs[0];
                                const r = b.getBoundingClientRect();
                                const dis = b.disabled || (b.className || '').includes('disabled') || getComputedStyle(b).cursor === 'not-allowed' || getComputedStyle(b).pointerEvents === 'none';
                                return {x: Math.round(r.x + r.width/2), y: Math.round(r.y + r.height/2), disabled: dis};
                            }"""
                        )
                        if not btn_state or btn_state.get("disabled"):
                            ledger["queued_quota"][handle] = {
                                "at_vn": _now_vn(),
                                "zalo_name": zname,
                                "reason": "weekly_tier_reach_quota_exhausted_auto_retry_on_reset",
                            }
                            queued_now.append(handle)
                            print(f"  [QUEUED QUOTA] @{handle} ({zname}): IM icon disabled (Lv3-8 weekly quota=0), will auto-fire on reset!", flush=True)
                        else:
                            p_b2 = len(ctx.pages)
                            d_pg.mouse.click(btn_state["x"], btn_state["y"])
                            d_pg.wait_for_timeout(4500)
                            im2 = ctx.pages[-1] if len(ctx.pages) > p_b2 else d_pg
                            if apply and _send_im_in_active_thread(im2, msg_vi):
                                img_ok = False
                                img_sent_map = ledger.setdefault("safe_card_sent", {})
                                if handle not in img_sent_map and send_tiktok_im_safe_image(im2, IMG_08_TIKTOK_IM_SAFE):
                                    img_sent_map[handle] = _now_vn()
                                    img_ok = True
                                ledger["sent"][handle] = {"at_vn": _now_vn(), "path": "creator_detail_im", "zalo_name": zname, "safe_card": img_ok}
                                ledger["queued_quota"].pop(handle, None)
                                ledger["history"].append({"at_vn": _now_vn(), "handle": handle, "status": "sent_detail_im", "safe_card": img_ok})
                                sent_now.append(handle)
                                print(f"  [✅ SENT TIKTOK IM] @{handle} (Path B | safe_card={img_ok})", flush=True)
                            if im2 not in (d_pg, page):
                                im2.close()
                    finally:
                        if d_pg != page:
                            d_pg.close()
                    time.sleep(2.0)
            finally:
                page.close()

    _save_ledger(ledger)
    out = {"ok": True, "processed": len(targets), "sent": sent_now, "queued_quota": queued_now}
    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="WF31D: Zalo -> TikTok Affiliate In-App IM Bridge")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--cdp-port", type=int, default=9222)
    ap.add_argument("--max-targets", type=int, default=5)
    ap.add_argument("--handles", default="", help="Optional comma-separated handles override")
    args = ap.parse_args()
    ov = [h.strip() for h in args.handles.split(",") if h.strip()] or None
    run_bridge(apply=args.apply, cdp_port=args.cdp_port, max_targets=args.max_targets, explicit_handles=ov)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
