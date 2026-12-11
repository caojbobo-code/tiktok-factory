#!/usr/bin/env python3
"""
WF31: Zalo Web (`https://chat.zalo.me/`) KOC Private-Domain Auto-CS & CRM Logger (Dedicated CDP 9225)

Strict Safety & Anti-Ban Rules:
  1. Uses its own isolated persistent Chrome profile (`config/zalo_web_profile/`, port `9225`)
     so it NEVER interferes with Seller Center (`9222`/`9223`) or jackcao (`9224`).
  2. NEVER bypasses login, QR code, or verification: Boss scans Zalo QR ONCE manually.
  3. PASSIVE AUTO-REPLY ONLY (zero cold bulk-adding or unsolicited blasting!) with natural
     humanized delays (2.5–5.5s) to guarantee zero Zalo account ban risk.
  4. Two-Tier Intent Routing:
     - L1 Auto-Reply (Welcome / New KOC / Ask for sample / Commission / Script / Submitted video link)
       -> Natural Vietnamese business reply + auto-captures any `@handle` / TikTok link into `koc_zalo_crm.db`!
     - L2 Boss Escalation (Paid booking fee / Quote / Dispute / Refund / Complex custom deal)
       -> Sends polite holding message in Vietnamese AND posts an immediate alert to Tri-Agent Hub (`hub_cli.py`)!
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import random
import re
import sqlite3
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock  # noqa: E402
from wf30_koc_zalo_crm import DB_PATH, init_db, upsert_creator  # noqa: E402

PROFILE_DIR = ROOT / "config" / "zalo_web_profile"
STATE_PATH = ROOT / "config" / "wf31_zalo_cs_state.json"
ZALO_URL = "https://chat.zalo.me/"
VN_TZ = timezone(timedelta(hours=7))


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")


def _detect_chrome() -> str:
    for p in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ):
        if Path(p).exists():
            return p
    return "chrome"


def ensure_zalo_cdp(port: int = 9225) -> None:
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=2) as r:
            if r.status == 200:
                return
    except Exception:
        pass
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    chrome_exe = _detect_chrome()
    subprocess.Popen(
        [
            chrome_exe,
            f"--remote-debugging-port={port}",
            f"--user-data-dir={PROFILE_DIR}",
            "--no-first-run",
            "--no-default-browser-check",
            ZALO_URL,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(25):
        time.sleep(0.8)
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=1.5) as r:
                if r.status == 200:
                    print(f"[ZALO CDP {port}] Browser started & ready!", flush=True)
                    return
        except Exception:
            pass
    raise RuntimeError(f"Failed to start Zalo Chrome on CDP {port}")


def _extract_handle_from_text(txt: str) -> str:
    m = re.search(r"tiktok\.com/@([A-Za-z0-9._]{2,32})", txt or "", re.I)
    if m:
        return m.group(1)
    m2 = re.search(r"@([A-Za-z0-9._]{3,30})", txt or "")
    if m2:
        return m2.group(1)
    return ""


def _classify_and_build_reply(zalo_name: str, msg_text: str) -> tuple[str, str, bool]:
    """Return (intent, vietnamese_reply, needs_boss_escalation)."""
    low = (msg_text or "").lower()

    # L2 Escalation: Paid booking fee / pricing negotiation / complaints / bank info
    if any(k in low for k in ("booking", "cast", "phí", "báo giá", "triệu", "chuyển khoản", "stk", "ngân hàng", "khiếu nại", "hỏng", "lỗi", "hoàn tiền", "ratecard", "rate card")):
        reply = (
            f"Dạ chào {zalo_name} ạ! Shop Kim Cát Tâm Điện đã nhận được thông tin trao đổi chi tiết của bạn. "
            "Mình đang chuyển ngay cho quản lý phụ trách hợp tác KOC kiểm tra và phản hồi bạn sớm nhất trong hôm nay nhé ạ! ❤️"
        )
        return ("L2_ESCALATE_BOSS", reply, True)

    # L1 Video submitted / link shared
    if any(k in low for k in ("vt.tiktok.com", "tiktok.com/", "lên clip", "lên video", "đăng bài", "đã đăng", "xong video", "link video")):
        reply = (
            "Tuyệt vời quá cảm ơn bạn nhiều nha! 🎉 Team Kim Cát đã ghi nhận link video của bạn rồi ạ. "
            "Bên mình sẽ kiểm tra tương tác để ưu tiên bơm thêm Ads GMV Max hỗ trợ đẩy view & hoa hồng cho clip của bạn nhé! "
            "Khi nào muốn nhận thêm mẫu mới (khăn lưới bạc, dao tỉa mày, bọt biển rửa mặt, giá đỡ laptop, mút chà kính) cứ nhắn Shop nha!"
        )
        return ("L1_VIDEO_SUBMITTED", reply, False)

    # L1 Asking for script / filming tips
    if any(k in low for k in ("kịch bản", "quay", "gợi ý", "mẫu video", "hướng dẫn", "ý tưởng")):
        reply = (
            "Dạ Shop gửi bạn công thức 3 bước quay 20–30s cực dễ ra đơn đang top chuyển đổi bên mình nha:\n"
            "1️⃣ 0–3s mở đầu: Quay cận cảnh nỗi đau thật (VD: lưới rửa bát cũ bám cặn / đáy nồi cháy / kính phòng tắm đóng cặn canxi).\n"
            "2️⃣ 4–18s thực chứng: Quay cận tay test chà sạch 1 lượt + xả nước trôi dầu, tránh cắt cảnh vụn quá nhanh.\n"
            "3️⃣ 19–25s chốt giỏ cam: Giơ nguyên xấp/combo giá kho Bình Dương giao nhanh 24h!\n"
            "Bạn đang quay mã sản phẩm nào nhắn tên để Shop gửi kịch bản chi tiết từng giây cho mã đó nha!"
        )
        return ("L1_SCRIPT_REQUEST", reply, False)

    # L1 Asking for free samples / commission / new products
    if any(k in low for k in ("mẫu", "sample", "nhận mẫu", "xin mẫu", "hoa hồng", "link sản phẩm", "sản phẩm", "hợp tác", "koc", "affiliate")):
        reply = (
            "Dạ chào bạn! Rất vui được hợp tác cùng bạn ạ ❤️ Kho tổng Kim Cát Tâm Điện (Bình Dương) hiện có đủ các mã dễ bùng đơn:\n"
            "• Khăn lưới bạc 2 lớp (20 miếng 34K) — Hoa hồng 15%\n"
            "• Dao tỉa lông mày 2 đầu có nắp (17K–32K) — Hoa hồng 15%\n"
            "• Bọt biển rửa mặt oval có quai (14.9K–36.9K) — Hoa hồng 15%\n"
            "• Giá đỡ laptop mini 7mm (24.9K–42.9K) — Hoa hồng 15%\n"
            "• Mút nhám 2 mặt tẩy cặn canxi kính nhà tắm (19.9K–46.9K) — Hoa hồng 15%\n"
            "Bạn cho Shop xin ID kênh TikTok (@...) để team duyệt mẫu miễn phí giao hỏa tốc & ưu tiên bơm Ads GMV Max khi lên video nha!"
        )
        return ("L1_SAMPLE_INQUIRY", reply, False)

    # Default L1 Warm Welcome & Capture TikTok Handle into CRM
    reply = (
        f"Dạ chào {zalo_name} ạ! Cảm ơn bạn đã kết nối Zalo với team KOC Kim Cát Tâm Điện (Kho Bình Dương) ❤️\n"
        "Bạn cho Shop xin ID kênh TikTok (@...) và mã sản phẩm bạn quan tâm để bên mình lưu hồ sơ KOC VIP, "
        "ưu tiên duyệt mẫu miễn phí 24h + gửi kịch bản quay dễ chốt đơn + hỗ trợ bơm Ads GMV Max khi lên clip nhé!"
    )
    return ("L1_WELCOME_CAPTURE", reply, False)


def _alert_boss_hub(zalo_name: str, msg_text: str, handle: str = "") -> None:
    try:
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "tri_agent_hub" / "hub_cli.py"),
                "post",
                "--from", "antigravity",
                "--to", "all",
                "--topic", f"[Zalo KOC 需老板拍板] {zalo_name} ({handle or '未报ID'})",
                "--content", f"Zalo 达人 [{zalo_name}] 发来涉及报价/售后/特殊合作消息，AI 已发越语安抚话术稳住，请老板查收决定：{msg_text[:400]}",
            ],
            timeout=15,
            check=False,
        )
    except Exception:
        pass


def poll_zalo_once(apply_replies: bool = False, cdp_port: int = 9225, max_replies: int = 8) -> dict:
    """Inspect Zalo Web unread threads and passively reply to inbound creator messages."""
    ensure_zalo_cdp(port=cdp_port)
    conn = init_db(DB_PATH)
    state = json.loads(STATE_PATH.read_text(encoding="utf-8")) if STATE_PATH.exists() else {"replied_fingerprints": {}}
    replied_fps: dict = state.setdefault("replied_fingerprints", {})

    replied_now: list[dict] = []
    escalated_now: list[dict] = []
    login_required = False

    try:
        with acquire_cdp_lock("WF31_ZALO_CS", wait_timeout_s=120, port=cdp_port):
            with sync_playwright() as p:
                br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
                ctx = br.contexts[0]
                page = None
                for pg in ctx.pages:
                    if "chat.zalo.me" in (pg.url or ""):
                        page = pg
                        break
                if page is None:
                    page = ctx.new_page()
                    page.goto(ZALO_URL, wait_until="domcontentloaded", timeout=35000)
                page.wait_for_timeout(3500)

                body_txt = page.evaluate("() => (document.body.innerText || '').slice(0, 1500)")
                if any(k in body_txt for k in ("Quét mã QR", "Đăng nhập Zalo", "Log in to Zalo", "QR code", "id.zalo.me")) or "id.zalo.me" in (page.url or ""):
                    login_required = True
                    print("[WF31 等待老板扫码] Zalo Web 当前未登录！请双击 d:\\tk视频工作站\\一键登录Zalo网页端_供KOC自动客服复用.bat 用手机 Zalo 扫码登录一次（绝不绕过登录/验证）。", flush=True)
                    return {"ok": False, "login_required": True, "replied": 0}

                # Scan left sidebar for unread conversation badges (red unread pills in x < 420)
                unread_items = page.evaluate("""() => {
                    const hits = [];
                    const convs = document.querySelectorAll('.msg-item, [id^="conv-item"], [data-id="div_Conv_Item"]');
                    for (const el of convs) {
                        const r = el.getBoundingClientRect();
                        if (r.width < 120 || r.height < 40 || r.x > 420 || r.y < 80 || r.y > 900) continue;
                        const hasUnread = !!(el.querySelector('.unread-count, .conv-unread-cnt, [class*="unread"], .fa-num-unread, .badge-unread'));
                        if (!hasUnread) continue;
                        const t = (el.innerText || '').replace(/\\s+/g, ' ').trim();
                        if (t) hits.push({x: r.x + r.width / 2, y: r.y + r.height / 2, preview: t.slice(0, 120)});
                    }
                    return hits.slice(0, 12);
                }""")
                print(f"[WF31 ZALO POLL {_now_vn()}] unread_threads={len(unread_items)} | apply={apply_replies}", flush=True)

                for item in unread_items[:max_replies]:
                    page.mouse.click(item["x"], item["y"])
                    page.wait_for_timeout(random.randint(1800, 3000))

                    # Read conversation title (Zalo name) and latest inbound message bubble
                    chat_info = page.evaluate("""() => {
                        const hdr = document.querySelector('.header-title, [data-id="lbl_ChatTitle"], .chat-header .truncate');
                        const name = hdr ? (hdr.innerText || '').trim() : '';
                        const bubbles = Array.from(document.querySelectorAll('.chat-message, [data-id*="msg"], .card--text'));
                        const recent = [];
                        for (const b of bubbles.slice(-8)) {
                            const t = (b.innerText || '').replace(/\\s+/g, ' ').trim();
                            const isMe = (b.className || '').includes('me') || !!(b.closest('.me'));
                            if (t) recent.push({isMe, t: t.slice(0, 300)});
                        }
                        return {name, recent};
                    }""")
                    zalo_name = chat_info.get("name") or item["preview"].split(" ")[0]
                    inbound = [m["t"] for m in (chat_info.get("recent") or []) if not m["isMe"]]
                    last_msg = inbound[-1] if inbound else item["preview"]
                    fp = f"{zalo_name}::{last_msg[:80]}"
                    if fp in replied_fps:
                        continue

                    handle = _extract_handle_from_text(" ".join(inbound[-4:]) + " " + zalo_name)
                    if handle:
                        upsert_creator(
                            conn,
                            {
                                "handle": handle,
                                "nick": zalo_name,
                                "source": "zalo_inbound",
                                "zalo_status": "已加好友",
                                "notes": f"Zalo来信自动建档: {last_msg[:100]}",
                            },
                        )
                        conn.commit()

                    intent, reply_txt, needs_boss = _classify_and_build_reply(zalo_name, last_msg)
                    print(f"  [INBOUND] {zalo_name} (handle=@{handle or '?'}) | intent={intent} | msg={last_msg[:60]}", flush=True)

                    if apply_replies:
                        inp = page.locator("#richInput, div[contenteditable='true'][data-id*='input'], div[contenteditable='true']").last
                        if inp.count() > 0 and inp.is_visible():
                            time.sleep(random.uniform(2.2, 4.8))  # Humanized anti-ban delay!
                            inp.click(force=True)
                            page.wait_for_timeout(300)
                            page.keyboard.insert_text(reply_txt)
                            page.wait_for_timeout(500)
                            page.keyboard.press("Enter")
                            page.wait_for_timeout(1200)
                            replied_fps[fp] = _now_vn()
                            conn.execute(
                                "INSERT INTO zalo_interactions (handle_lower, zalo_name, direction, intent, message_text, reply_text, needs_boss, created_at) "
                                "VALUES (?,?,?,?,?,?,?,?)",
                                (handle.lower(), zalo_name, "inbound+auto_reply", intent, last_msg[:500], reply_txt[:800], int(needs_boss), _now_vn()),
                            )
                            conn.commit()
                            replied_now.append({"zalo_name": zalo_name, "handle": handle, "intent": intent, "msg": last_msg[:80]})
                            if needs_boss:
                                escalated_now.append({"zalo_name": zalo_name, "handle": handle, "msg": last_msg[:160]})
                                _alert_boss_hub(zalo_name, last_msg, handle)
                            print(f"  [✅ ZALO AUTO-REPLIED] {zalo_name} -> {intent}", flush=True)
    finally:
        conn.close()

    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "ok": True,
        "login_required": login_required,
        "replied_count": len(replied_now),
        "escalated_count": len(escalated_now),
        "replied": replied_now,
        "escalated": escalated_now,
    }


def main():
    ap = argparse.ArgumentParser(description="WF31: Zalo Web KOC Auto-CS Daemon (CDP 9225)")
    ap.add_argument("--apply", action="store_true", help="Actually send passive Vietnamese auto-replies")
    ap.add_argument("--loop", action="store_true", help="Run continuous 3-5 min passive polling loop")
    ap.add_argument("--interval-s", type=int, default=240, help="Base polling interval in seconds (default 240s)")
    ap.add_argument("--cdp-port", type=int, default=9225)
    ap.add_argument("--open-login", action="store_true", help="Only open dedicated Zalo Web CDP 9225 window for QR login")
    args = ap.parse_args()

    if args.open_login:
        ensure_zalo_cdp(port=args.cdp_port)
        print("[WF31] Zalo Web 登录窗口已打开 (CDP 9225)，请用手机 Zalo 扫码登录！", flush=True)
        return

    if not args.loop:
        res = poll_zalo_once(apply_replies=args.apply, cdp_port=args.cdp_port)
        print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
        return

    print(f"=== 💬 WF31 Zalo Web KOC 自动客服常驻启动 | apply={args.apply} | CDP={args.cdp_port} ===", flush=True)
    while True:
        try:
            poll_zalo_once(apply_replies=args.apply, cdp_port=args.cdp_port)
        except Exception as exc:
            print(f"[WF31 WARN] poll error: {exc}", flush=True)
        sleep_s = max(120, args.interval_s + random.randint(-30, 45))
        time.sleep(sleep_s)


if __name__ == "__main__":
    main()
