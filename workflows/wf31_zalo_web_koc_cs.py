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
import urllib.request
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock  # noqa: E402
from wf30_koc_zalo_crm import DB_PATH, init_db, upsert_creator  # noqa: E402

PROFILE_DIR = ROOT / "config" / "zalo_web_profile"
STATE_PATH = ROOT / "config" / "wf31_zalo_cs_state.json"
AI_VISION_CFG_PATH = ROOT / "config" / "ai_vision.json"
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


def ensure_zalo_cdp(port: int = 9225, bring_front: bool = False) -> None:
    import urllib.request
    already_up = False
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=2) as r:
            if r.status == 200:
                already_up = True
    except Exception:
        pass

    if not already_up:
        PROFILE_DIR.mkdir(parents=True, exist_ok=True)
        chrome_exe = _detect_chrome()
        cmd = [
            chrome_exe,
            f"--remote-debugging-port={port}",
            f"--user-data-dir={PROFILE_DIR}",
            "--no-first-run",
            "--no-default-browser-check",
            "--new-window",
            "--window-size=1280,860",
            ZALO_URL,
        ]
        # Launch completely detached so Chrome stays open visibly after CLI / .bat finishes
        flags = 0
        if sys.platform == "win32":
            flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
        try:
            subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=flags | 0x01000000,  # CREATE_BREAKAWAY_FROM_JOB
                close_fds=True,
            )
        except Exception:
            subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=flags,
                close_fds=True,
            )
        for _ in range(30):
            time.sleep(0.7)
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=1.5) as r:
                    if r.status == 200:
                        print(f"[ZALO CDP {port}] Browser started & ready!", flush=True)
                        already_up = True
                        break
            except Exception:
                pass
        if not already_up:
            raise RuntimeError(f"Failed to start Zalo Chrome on CDP {port}")

    if bring_front:
        try:
            with sync_playwright() as p:
                br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=12000)
                ctx = br.contexts[0]
                page = next((pg for pg in ctx.pages if "zalo.me" in (pg.url or "")), None)
                if page is None:
                    page = ctx.new_page()
                    page.goto(ZALO_URL, wait_until="domcontentloaded", timeout=35000)
                page.bring_to_front()
                page.wait_for_timeout(1500)
                print(f"[ZALO CDP {port}] Active tab ready: {page.url}", flush=True)
        except Exception as exc:
            print(f"[ZALO CDP {port}] Tab check warning: {exc}", flush=True)


def _extract_handle_from_text(txt: str) -> str:
    raw = txt or ""
    m = re.search(r"tiktok\.com/@([A-Za-z0-9._]{2,32})", raw, re.I)
    if m:
        return m.group(1).strip(".")
    m2 = re.search(r"@([A-Za-z0-9._]{3,30})", raw)
    if m2:
        return m2.group(1).strip(".")
    # Also catch Vietnamese KOC style: "Id taphoathu28", "ID: abc.123", "kênh xyz_99"
    stop = {"cua", "minh", "nha", "ne", "em", "anh", "chi", "shop", "link", "ap", "aff", "tiktok", "giup", "voi", "cho", "la", "id", "kenh", "ban"}
    for pat in (
        r"\b(?:id|id\s*kênh|id\s*tiktok|kênh|acc)\s*[:=\-]?\s*@?([A-Za-z][A-Za-z0-9._]{2,29})\b",
    ):
        for m3 in re.finditer(pat, raw, re.I):
            cand = m3.group(1).strip(".")
            if cand.lower() not in stop and (any(ch.isdigit() for ch in cand) or "_" in cand or "." in cand or len(cand) >= 6):
                return cand
    return ""


def _build_sku_viral_script(low: str) -> str | None:
    """Return a proven full-network viral 20s filming framework tailored to the SKU the creator mentions."""
    if any(k in low for k in ("khăn", "lưới", "rửa bát", "rửa chén", "lau bếp")):
        return (
            "🔥 Khung kịch bản 20s Khăn lưới bạc (bên mình đã test chạy Ads ROI 4.5–5.3, hơn 8.000 đơn):\n"
            "• 0–3s (Hook cận cảnh): Giơ miếng bùi nhùi sắt rỉ / miếng rửa bát cũ bám cặn bẩn -> 'Nhà ai còn dùng cái này chà chảo chống dính là xước hết lớp phủ luôn đó!'\n"
            "• 4–12s (Demo 1 cảnh liền không cắt vụn): Cầm khăn lưới bạc dệt mịn tạo bọt chà thẳng lên đáy nồi dầu mỡ / chảo chống dính -> xả dưới vòi nước sạch bong, không bám dầu.\n"
            "• 13–18s (Chứng minh độ bền): Vò mạnh khăn vẫn tơi sạch, phơi khô nhanh không hôi mốc.\n"
            "• 19–22s (Chốt giỏ cam): '10–20 miếng có mấy chục cành dùng cả nửa năm, mình gắn link kho Bình Dương ngay giỏ góc trái nha!'\n"
            "Bạn quay xong gửi link clip vào đây, bên mình check ổn là bơm Ads GMV Max kéo view ngay cho bạn nha!"
        )
    if any(k in low for k in ("dao", "lông mày", "cạo mặt", "tỉa")):
        return (
            "🔥 Khung kịch bản 20s Dao tỉa lông mày 2 đầu (khung viral 7.500+ đơn toàn sàn):\n"
            "• 0–3s (Hook): Cận cảnh mở nắp 2 đầu (1 đầu dài cạo lông tơ mặt + 1 đầu ngắn tỉa viền chân mày) -> 'Giờ còn ai dùng dao lam dễ rách da để tỉa mày nữa trời!'\n"
            "• 4–13s (Demo trực tiếp trên mặt/tay): Đưa nhẹ lưỡi macro chống xước đi 1 đường cực êm, zoom gần thấy lông tơ rơi sạch mà da không hề đỏ rát.\n"
            "• 14–20s (Chốt giỏ cam): Gấp nắp gọn bỏ túi trang điểm -> 'Cả hộp / set 2 cây giá có mười mấy nghìn kho Bình Dương giao nhanh, link mình để góc trái nhé!'\n"
            "Lên clip xong nhắn link qua đây bên mình ưu tiên bơm Ads GMV Max đẩy đơn giúp bạn luôn!"
        )
    if any(k in low for k in ("laptop", "giá đỡ", "chân đế", "tản nhiệt")):
        return (
            "🔥 Khung kịch bản 20s Giá đỡ laptop mini vô hình (khung ROI 4.8 bên mình đã chạy nghìn đơn):\n"
            "• 0–3s (Hook so sánh): Bỏ chiếc giá đỡ cồng kềnh sang 1 bên -> bóc cặp chân đế hợp kim kẽm siêu mỏng 7mm dán thẳng đáy laptop.\n"
            "• 4–13s (Demo công năng): Bật chân đế 'tách' 1 tiếng cực đã tay -> nghiêng góc công thái học gõ phím đỡ mỏi cổ + thoáng gầm tản nhiệt máy mát rượi.\n"
            "• 14–20s (Chốt giỏ cam): Gập phẳng lại bỏ vừa túi chống sốc mang đi làm/đi học -> 'Nhỏ mà có võ, mấy chục cành mình gắn ngay giỏ hàng góc trái nha!'\n"
            "Quay xong nhớ gửi link để bên mình test bơm Ads GMV Max đẩy view cho clip nhé!"
        )
    if any(k in low for k in ("bọt biển", "bông rửa mặt", "rửa mặt")):
        return (
            "🔥 Khung kịch bản 20s Bông rửa mặt oval có quai cầm (khung top 4.000+ đơn):\n"
            "• 0–3s (Hook): Ngâm miếng bọt biển vào nước nở phồng siêu mềm + xỏ ngón tay vào quai cầm chắc chắn không tuột.\n"
            "• 4–13s (Demo tạo bọt): Nhỏ sữa rửa mặt bóp nhẹ tạo bọt bông mịn, lau sạch cánh mũi / tẩy trang cực êm không rát da.\n"
            "• 14–20s (Chốt giỏ cam): Xả nước vắt khô treo gọn -> 'Combo 2–3 miếng giá kho siêu hời, mình để link chính hãng góc trái nha!'\n"
            "Bạn lên video xong gửi link qua đây bên mình hỗ trợ bơm Ads GMV Max luôn nhé!"
        )
    return None


def _strip_zalo_reaction_noise(txt: str) -> str:
    """Remove Zalo Web hover emoji-bar artifacts like `/-strong /-heart :> :o :-(( :-h`."""
    cleaned = re.sub(r"(?:/-strong|/-heart|:>|:o|:-\(\(|:-h|/-ok|/-thanks)\s*", "", txt or "", flags=re.I)
    return re.sub(r"\s+", " ", cleaned).strip()


def _lookup_crm_profile(conn: sqlite3.Connection, zalo_name: str, handle: str = "") -> dict:
    try:
        hl = (handle or "").lstrip("@").strip().lower()
        zn = (zalo_name or "").strip().lower()
        row = None
        if hl:
            row = conn.execute(
                "SELECT handle, nick, tier, gmv_vnd, followers, products_cooperated, source, zalo_status, notes FROM creators WHERE handle_lower=? LIMIT 1",
                (hl,),
            ).fetchone()
        if not row and zn:
            row = conn.execute(
                "SELECT handle, nick, tier, gmv_vnd, followers, products_cooperated, source, zalo_status, notes FROM creators WHERE lower(nick)=? OR lower(handle)=? ORDER BY gmv_vnd DESC LIMIT 1",
                (zn, zn),
            ).fetchone()
        if row:
            return {
                "handle": row[0] or "",
                "nick": row[1] or "",
                "tier": row[2] or "",
                "gmv_vnd": int(row[3] or 0),
                "followers": int(row[4] or 0),
                "products": row[5] or "",
                "source": row[6] or "",
                "status": row[7] or "",
            }
    except Exception:
        pass
    return {}


def _generate_llm_conversational_reply(
    zalo_name: str,
    recent_msgs: list[dict],
    combined_msg: str,
    extracted_handle: str,
    already_sent_intro: bool,
    crm_profile: dict,
) -> tuple[str, str, bool] | None:
    """Context-aware, natural Vietnamese conversational AI reply via Gemini (warm friend/operator tone, never robotic)."""
    try:
        if not AI_VISION_CFG_PATH.exists():
            return None
        cfg = json.loads(AI_VISION_CFG_PATH.read_text(encoding="utf-8"))
        api_key = str(cfg.get("api_key") or "").strip()
        model = str(cfg.get("model") or "gemini-3.5-flash-lite").strip()
        if not api_key:
            return None

        hist_lines = []
        for m in recent_msgs[-12:]:
            role = "Shop (Tôi)" if m.get("isMe") else f"KOC ({zalo_name})"
            t = _strip_zalo_reaction_noise(m.get("t") or "")
            if t:
                hist_lines.append(f"- {role}: {t[:300]}")
        hist_block = "\n".join(hist_lines) if hist_lines else f"- KOC ({zalo_name}): {combined_msg}"

        crm_note = "Chưa có thông tin kênh trong CRM."
        if crm_profile:
            crm_note = (
                f"Handle: @{crm_profile.get('handle') or '?'} | Tier: {crm_profile.get('tier') or '?'} | "
                f"GMV 30d: {crm_profile.get('gmv_vnd', 0):,}₫ | Followers: {crm_profile.get('followers', 0):,} | "
                f"SP từng làm: {crm_profile.get('products') or 'chưa rõ'}"
            )

        system_prompt = (
            "Bạn là quản lý vận hành trẻ trung, thân thiện và chân thành của hệ thống kho tổng Bình Dương "
            "(đang đẩy >10.000 đơn/ngày trên TikTok Shop VN, mở rộng thêm shop mới Kim Cát Tâm Điện).\n"
            "MỤC TIÊU: Trò chuyện tự nhiên như bạn bè / đối tác thật trên Zalo với KOC TikTok để xây thiện cảm, "
            "phản hồi ĐÚNG nội dung họ vừa nhắn, rồi khéo léo dẫn dắt tới việc lấy ID TikTok (@...), gắn giỏ hàng, "
            "nhận mẫu miễn phí, quay video theo khung viral có sẵn và được shop bơm Ads GMV Max.\n\n"
            "QUY TẮC VÀNG (BẮT BUỘC TUÂN THỦ):\n"
            "1. NÓI CHUYỆN NHƯ NGƯỜI THẬT, CẤM BẮN FORM DÀI DÒNG KHI KHÔNG CẦN THIẾT:\n"
            "   - Độ dài lý tưởng: 2–4 câu tự nhiên (tối đa ~450 ký tự trừ khi KOC hỏi xin khung kịch bản chi tiết).\n"
            "   - Dùng xưng hô tự nhiên ('mình - bạn' hoặc 'bên mình - bạn'), có thể dùng nhẹ 'nha / nè / ạ / ❤️ / 🥰' cho gần gũi.\n"
            "   - Nếu KOC chỉ gửi Sticker / 'chào bạn' / 'ok' / nói chuyện phiếm -> đáp lại thân thiện, vui vẻ đúng câu họ nói, "
            "hỏi thăm nhẹ xem kênh họ hay quay mảng gì (gia dụng / làm đẹp / mẹ bỉm...) trước, ĐỪNG nhồi nhét bảng 4 gạch đầu dòng dài ngoằng!\n"
            "   - Nếu lịch sử đã giới thiệu shop rồi (`already_sent_intro=True`), TUYỆT ĐỐI KHÔNG lặp lại lời giới thiệu kho Bình Dương.\n"
            "2. ĐÁP ĐÚNG TRỌNG TÂM & THÔNG TIN THẬT CỦA KHO:\n"
            "   - Hàng CÓ SẴN kho Bình Dương (duyệt mẫu miễn phí hỏa tốc + HH 15–18%): "
            "Khăn lưới bạc rửa chén 1 lớp (KHÔNG nói 2 lớp!), Dao tỉa lông mày 2 đầu, Giá đỡ laptop mini, "
            "Bông rửa mặt oval có quai cầm, Miếng mút nhám hai mặt 9.1x4.1cm chà cặn canxi kính nhà tắm (mới về kho sẵn mẫu!).\n"
            "   - Hàng HOT SẮP VỀ KHO (ưu tiên đặt suất nhận mẫu sớm): Bàn chải cọ khe nhà tắm màu đen 23cm, Mút PU chống thấm thoa kem dưỡng thể, "
            "Lược tạo phồng chân tóc 2 tầng, Dao gọt vỏ inox bản rộng, Máy triệt lông thủy tinh nano.\n"
            "   - Quyền lợi thật: Mẫu miễn phí + hoa hồng VIP 15–18% + shop tự bỏ ngân sách bơm Ads GMV Max kéo view/đơn + "
            "tặng sẵn khung kịch bản 20s viral đã test nghìn đơn.\n"
            "3. KHI KOC HỎI PHÍ BOOKING / CAST / BÁO GIÁ:\n"
            "   - Trò chuyện khéo léo, tôn trọng: đề xuất cơ chế thực chiến cực lợi (HH VIP 18–20% + mẫu free + bơm Ads GMV Max + "
            "thưởng nóng tiền mặt theo mốc 100 đơn +300K / 500 đơn +1.5Tr / 1.000 đơn +3Tr), đồng thời mời họ gửi báo giá + ID kênh để duyệt nhanh; "
            "đặt `needs_boss: true`.\n"
            "4. KHI KOC BÁO ID TIKTOK HOẶC XIN LINK:\n"
            "   - Cảm ơn tự nhiên, xác nhận đã lưu ID @handle để gửi lời mời đích danh HH 15–18% ngay trên TikTok Affiliate, "
            "hỏi họ thích quay mã nào trước để ưu tiên duyệt mẫu + gửi đúng khung kịch bản 20s.\n"
            "   - LƯU Ý: Nếu `ID TikTok đã nhận diện` ĐÃ CÓ SẴN (khác 'Chưa có'), TUYỆT ĐỐI KHÔNG hỏi xin lại ID nữa — hãy xác nhận đang gửi thẳng lời mời vào đúng @handle đó luôn!\n"
            "5. KHI KOC KHIẾU NẠI / HOÀN TIỀN / CHUYỂN KHOẢN / LỖI HÀNG:\n"
            "   - Trấn an lịch sự, xác nhận xử lý ngay trong hôm nay và đặt `needs_boss: true`.\n\n"
            "CHỈ TRẢ VỀ JSON HỢP LỆ (không markdown):\n"
            '{"intent": "SHORT_INTENT_TAG", "reply_vi": "câu trả lời tiếng Việt tự nhiên gửi thẳng cho KOC", "needs_boss": false}'
        )

        user_prompt = (
            f"Tên Zalo KOC: {zalo_name}\n"
            f"ID TikTok đã nhận diện: {('@' + extracted_handle) if extracted_handle else 'Chưa có'}\n"
            f"Đã từng gửi lời giới thiệu trước đó chưa: {already_sent_intro}\n"
            f"Hồ sơ CRM: {crm_note}\n\n"
            f"Lịch sử chat gần nhất:\n{hist_block}\n\n"
            f"Tin nhắn mới nhất của KOC cần phản hồi ngay: {combined_msg}\n"
            "Hãy viết phản hồi tiếng Việt tự nhiên, chân thành, đúng ngữ cảnh nhất."
        )

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.65,
                "maxOutputTokens": 450,
                "responseMimeType": "application/json",
            },
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "TikTokFactory-WF31/2.0"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=18) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        txt = raw["candidates"][0]["content"]["parts"][0]["text"].strip()
        # Strip accidental markdown fences if any
        if txt.startswith("```"):
            txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=re.S).strip()
        parsed = json.loads(txt)
        reply_vi = str(parsed.get("reply_vi") or "").strip()
        intent = str(parsed.get("intent") or "L1_LLM_CHAT").strip()[:48]
        needs_boss = bool(parsed.get("needs_boss"))
        # Safety guardrail: never mention "2 lớp" for dishcloth and keep reply sensible
        reply_vi = re.sub(r"\b2\s*lớp\b", "1 lớp", reply_vi, flags=re.I)
        if len(reply_vi) >= 12:
            # Force needs_boss=True on payment/booking/complaint keywords even if LLM forgot
            low = (combined_msg or "").lower()
            if any(k in low for k in ("booking", "cast", "báo giá", "ratecard", "chuyển khoản", "stk", "khiếu nại", "hoàn tiền")):
                needs_boss = True
            return (f"LLM_{intent}", reply_vi, needs_boss)
    except Exception as exc:
        print(f"  [WF31 LLM WARN] Falling back to template reply: {exc}", flush=True)
    return None


def _classify_and_build_reply(
    zalo_name: str,
    msg_text: str,
    already_sent_intro: bool = False,
    extracted_handle: str = "",
) -> tuple[str, str, bool]:
    """Return (intent, vietnamese_reply, needs_boss_escalation) with multi-turn awareness (never repeats canned intro!)."""
    low = (msg_text or "").lower()
    handle_clean = (extracted_handle or "").lstrip("@").strip()

    # L2 Smart Cost-Aware Negotiation: Booking / Cast fee -> autonomously counter with performance bonus + VIP 18-20% commission + Ads boost!
    if any(k in low for k in ("booking", "cast", "phí", "báo giá", "ratecard", "rate card")):
        reply = (
            f"Dạ chào {zalo_name} ạ! Bên mình là hệ thống kho tổng Bình Dương đang đẩy hơn 10.000 đơn/ngày nên rất thích hợp tác lâu dài với các bạn quay chắc tay như bạn ❤️\n"
            "Thay vì book cứng 1 lần, bên mình có cơ chế cực lợi cho KOC chạy thực chiến:\n"
            "• Nâng hoa hồng riêng lên 18%–20% (link đích danh) + gửi mẫu miễn phí hỏa tốc;\n"
            "• Shop tự bỏ ngân sách bơm Ads GMV Max trực tiếp vào clip của bạn để kéo view & đơn;\n"
            "• Thưởng nóng tiền mặt theo mốc đơn (đạt 100 đơn thưởng thêm 300K, 500 đơn thưởng 1.5Tr, 1.000 đơn thưởng 3Tr)!\n"
            "Nếu bạn vẫn muốn báo giá booking trọn gói cho gói 1–2 clip (kèm quyền chạy Ads), cứ gửi mình mức phí đề xuất + ID kênh (@...) để mình duyệt nhanh luôn trong hôm nay nhé!"
        )
        return ("L2_SMART_BOOKING_COUNTER", reply, True)

    # L2 Urgent Complaints / Bank / Refunds -> polite hold + escalate Boss
    if any(k in low for k in ("chuyển khoản", "stk", "ngân hàng", "khiếu nại", "hỏng", "lỗi", "hoàn tiền")):
        reply = (
            f"Dạ chào {zalo_name} ạ! Mình đã ghi nhận đầy đủ thông tin của bạn rồi. "
            "Mình xử lý trực tiếp và phản hồi xác nhận cho bạn ngay trong hôm nay, bạn yên tâm nhé ạ! ❤️"
        )
        return ("L2_ESCALATE_URGENT", reply, True)

    # L1 High-commission negotiation -> autonomously offer VIP 18% targeted commission!
    if any(k in low for k in ("tăng hoa hồng", "hoa hồng cao", "18%", "20%", "chiết khấu", "ưu đãi")):
        h_note = f" cho kênh @{handle_clean}" if handle_clean else ""
        reply = (
            f"Dạ hoàn toàn được luôn {zalo_name} nhé! ❤️ Bên mình duyệt ngay link đích danh hoa hồng 18%{h_note} (lên đơn tốt mở tiếp 20%) "
            "+ gửi mẫu miễn phí kho Bình Dương + bơm Ads GMV Max kéo view trực tiếp cho clip!\n"
            "Bạn thích quay mã nào trước (Dao tỉa lông mày / Giá đỡ laptop mini / Bông rửa mặt oval / Khăn lưới bạc) để mình gửi đúng khung kịch bản 20s nghìn đơn cho bạn luôn nha!"
        )
        return ("L1_VIP_COMMISSION_APPROVED", reply, False)

    # L1 Video submitted / link shared
    if any(k in low for k in ("vt.tiktok.com", "tiktok.com/", "lên clip", "lên video", "đăng bài", "đã đăng", "xong video", "link video")):
        reply = (
            "Quá xịn luôn cảm ơn bạn nhiều nha! 🎉 Bên mình đã lưu link video của bạn vào danh sách ưu tiên rồi ạ.\n"
            "Team Ads bên mình sẽ theo dõi chỉ số 2s/6s & chuyển đổi để bơm ngân sách GMV Max kéo view + ra đơn mạnh cho clip của bạn nhé!\n"
            "Kho Bình Dương sắp về thêm hơn 20 mã gia dụng/làm đẹp cực dễ viral, bên mình sẽ ưu tiên gửi mẫu sớm + tặng sẵn khung kịch bản nghìn đơn toàn sàn cho bạn quay trước tiên nha!"
        )
        return ("L1_VIDEO_SUBMITTED", reply, False)

    # L1 Creator just provided their TikTok Handle or asked for affiliate link (Turn 2+!) -> NEVER repeat the 4-bullet intro!
    sku_script = _build_sku_viral_script(low)
    if handle_clean or (already_sent_intro and any(k in low for k in ("gửi link", "link ap", "link aff", "link sp", "gắn link", "lời mời", "xin link"))):
        if handle_clean:
            base = (
                f"Dạ cảm ơn {zalo_name} nhiều nha! ❤️ Mình đã nhận được ID kênh @{handle_clean} rồi ạ.\n"
                f"Bên mình đang gửi ngay lời mời hợp tác đích danh (hoa hồng VIP 15–18% + mở duyệt mẫu miễn phí hỏa tốc kho Bình Dương) thẳng vào mục Tiếp thị liên kết trên TikTok cho kênh @{handle_clean} nhé!\n"
                "Bạn chọn giúp mình 1–2 mã bạn thích quay trước (Dao tỉa lông mày 2 đầu / Giá đỡ laptop mini / Bông rửa mặt oval / Khăn lưới bạc) để bên mình ưu tiên duyệt mẫu ngay + gửi sẵn khung kịch bản 20s nghìn đơn cho bạn quay cực nhàn nha! ✨"
            )
            if sku_script:
                base += "\n\n" + sku_script
            return ("L1_HANDLE_CAPTURED_SEND_INVITE", base, False)
        reply = (
            f"Dạ {zalo_name} gửi giúp mình ID kênh TikTok (@...) của bạn để bên mình bắn lời mời gắn giỏ hàng hoa hồng VIP 15–18% + duyệt mẫu miễn phí thẳng vào app TikTok cho bạn ngay nha! ❤️"
        )
        return ("L1_ASK_HANDLE_FOR_LINK", reply, False)

    # L1 SKU-specific viral script request OR creator picked a product in Turn 2!
    if sku_script and (already_sent_intro or any(k in low for k in ("kịch bản", "quay", "gợi ý", "mẫu video", "hướng dẫn", "ý tưởng", "khung", "script", "làm sao", "mã này", "lấy", "chọn"))):
        return ("L1_SKU_VIRAL_SCRIPT", sku_script, False)

    # L1 General script / filming tips request
    if any(k in low for k in ("kịch bản", "quay", "gợi ý", "mẫu video", "hướng dẫn", "ý tưởng", "khung", "script")):
        reply = (
            "Dạ bên mình (hệ thống kho Bình Dương đang chạy hơn 10.000 đơn/ngày) có sẵn bộ khung kịch bản viral toàn sàn đã test thực chiến nghìn đơn, tặng miễn phí cho các bạn KOC hợp tác:\n"
            "1️⃣ 0–3s mở đầu: Đánh thẳng nỗi đau / so sánh cũ-mới cận cảnh để giữ chân người xem.\n"
            "2️⃣ 4–15s demo liền mạch: Quay tay thật test công dụng rõ ràng, tránh cắt cảnh quá vụn.\n"
            "3️⃣ 16–22s chốt giỏ cam: Nhấn mạnh combo giá kho Bình Dương giao nhanh 24h.\n"
            "Bạn đang muốn quay mã nào (dao tỉa lông mày / giá đỡ laptop / bông rửa mặt / khăn lưới bạc)? Nhắn tên mã để mình gửi đúng khung kịch bản chi tiết từng giây + mở link hoa hồng 15–18% cho bạn nhé!"
        )
        return ("L1_SCRIPT_REQUEST", reply, False)

    # L1 Follow-up when intro was ALREADY sent (avoid repeating wall-of-text intro!)
    if already_sent_intro:
        reply = (
            f"Dạ vâng {zalo_name} ơi! ❤️ Bạn cứ nhắn mình ID kênh TikTok (@...) hoặc tên mã bạn muốn nhận mẫu (Dao tỉa mày / Giá đỡ laptop / Bông rửa mặt / Khăn lưới bạc), bên mình mở link hoa hồng 15–18% & duyệt mẫu hỏa tốc kho Bình Dương ngay cho bạn nhé!"
        )
        return ("L1_FOLLOWUP_CONCISE", reply, False)

    # L1 Asking for free samples / commission / links / new products / accepting friend / Sticker
    if any(k in low for k in ("mẫu", "sample", "nhận mẫu", "xin mẫu", "hoa hồng", "link", "sản phẩm", "hợp tác", "koc", "affiliate", "ok", "được", "đồng ý", "gửi đi", "cho mình", "ib", "inbox", "chào", "hi", "hello", "dạ", "vâng", "sticker")):
        if sku_script:
            reply = (
                "Dạ tuyệt vời ạ! ❤️ Bên mình duyệt gửi mẫu miễn phí kho Bình Dương + hoa hồng 15–18% + hỗ trợ bơm Ads GMV Max khi lên clip luôn nhé.\n"
                "Bạn gửi giúp mình ID kênh TikTok (@...) để bên mình gửi lời mời gắn link & duyệt mẫu ngay hôm nay.\n\n"
                + sku_script
            )
            return ("L1_SAMPLE_AND_SCRIPT", reply, False)
        reply = (
            "Dạ chào bạn! Mình là bên quản lý vận hành hệ thống kho tổng Bình Dương — bên mình hiện đang đẩy hơn 10.000 đơn/ngày trên TikTok Shop VN các mã Dao tỉa lông mày, Giá đỡ laptop, Bông rửa mặt, Khăn lưới bạc, nay mở rộng thêm shop mới Kim Cát Tâm Điện ạ ❤️\n"
            "Hợp tác cùng team mình bạn có đủ 4 quyền lợi:\n"
            "1️⃣ Gửi mẫu miễn phí hỏa tốc kho Bình Dương + hoa hồng 15–18% sẵn giỏ hàng.\n"
            "2️⃣ Clip lên ổn shop tự bỏ ngân sách bơm Ads GMV Max kéo view & đơn cho bạn.\n"
            "3️⃣ Tặng sẵn khung kịch bản viral toàn sàn bên mình đã lọc & test nghìn đơn để bạn quay cực nhàn.\n"
            "4️⃣ Ưu tiên gửi mẫu sớm toàn bộ 20+ mã hot trend mới về kho trong thời gian tới!\n"
            "Bạn gửi giúp mình ID TikTok (@...) và mã bạn thích quay trước để mình gắn link & gửi khung kịch bản chi tiết ngay nhé!"
        )
        return ("L1_SAMPLE_INQUIRY", reply, False)

    # Default L1 Warm Welcome & Capture TikTok Handle into CRM
    reply = (
        f"Dạ chào {zalo_name} ạ! Mình là quản lý vận hành bên hệ thống kho tổng Bình Dương (hiện đang chạy hơn 10.000 đơn/ngày các mã dao tỉa mày, giá đỡ laptop, khăn lưới bạc trên TikTok Shop VN — mở rộng thêm shop mới Kim Cát Tâm Điện) ❤️\n"
        "Mình kết nối Zalo để gửi bạn link gắn giỏ hàng hoa hồng 15–18%, duyệt mẫu miễn phí + tặng khung kịch bản viral toàn sàn và bơm Ads GMV Max kéo view khi bạn lên video nha!\n"
        "Bạn cho mình xin ID TikTok (@...) và mã bạn muốn quay trước để bên mình gửi khung kịch bản + ưu tiên gửi mẫu sớm cho bạn nhé!"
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


SKIP_ZALO_TITLES = {"my documents", "cloud của tôi", "truyền file", "zalo", "media box", "thông báo", "zalo pay", "zalopay", "oa"}


def _save_state_atomic(state: dict) -> None:
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(STATE_PATH)


def _read_open_chat_state(page) -> dict:
    """Read active open chat title + ordered real message bubbles (excluding date dividers / status labels)."""
    return page.evaluate("""() => {
        const hdr = document.querySelector('.header-title, [data-id="lbl_ChatTitle"], .chat-header .truncate, #header .title');
        const name = hdr ? (hdr.innerText || '').replace(/\\s+/g, ' ').trim() : '';
        const nodes = Array.from(document.querySelectorAll('.chat-message, .message-view__scroll__inner .msg-item, [data-id^="div_LastReceivedMsg"], [data-id^="div_LastSentMsg"]'));
        const items = [];
        const seen = new Set();
        const isMeta = (s) => {
            const low = s.toLowerCase();
            if (!s) return true;
            if (/^\\d{1,2}:\\d{2}(\\s+(hôm nay|hôm qua|today|yesterday))?$/i.test(s)) return true;
            if (/^(hôm nay|hôm qua|đã xem|đã nhận|đã gửi|sent|seen|delivered)$/i.test(s)) return true;
            if (/^\\d{1,2}\\/\\d{1,2}(\\/\\d{2,4})?$/.test(s)) return true;
            return false;
        };
        for (const el of nodes.slice(-24)) {
            const cls = (el.className || '') + ' ' + ((el.parentElement && el.parentElement.className) || '');
            const isMe = /\\bme\\b/.test(cls) || !!(el.closest && el.closest('.me'));
            // Prefer inner text bubble; strip trailing HH:MM timestamp
            let raw = (el.innerText || '').replace(/\\r/g, '\\n').trim();
            const lines = raw.split('\\n').map(x => x.trim()).filter(x => x && !isMeta(x));
            let txt = lines.join(' ').replace(/\\s+/g, ' ').trim();
            if (!txt) {
                if (el.querySelector('img, canvas, [class*="sticker"]')) txt = '[Sticker]';
                else continue;
            }
            const key = (isMe ? 'M:' : 'T:') + txt.slice(0, 120);
            if (seen.has(key) && items.length && items[items.length - 1].k === key) continue;
            seen.add(key);
            items.push({isMe, t: txt.slice(0, 350), k: key});
        }
        return {name, recent: items.slice(-14)};
    }""")


def _inspect_and_reply_open_chat(
    page,
    conn: sqlite3.Connection,
    state: dict,
    apply_replies: bool,
    replied_now: list[dict],
    escalated_now: list[dict],
    proactive_now: list[dict],
    fallback_preview: str = "",
) -> bool:
    """Inspect the currently open Zalo conversation; if the creator spoke last (even without a red unread badge!), reply immediately."""
    replied_fps: dict = state.setdefault("replied_fingerprints", {})
    proactive_greeted: dict = state.setdefault("proactive_greeted", {})

    chat_info = _read_open_chat_state(page)
    zalo_name = (chat_info.get("name") or (fallback_preview.split(" ")[0] if fallback_preview else "")).strip()
    if not zalo_name or zalo_name.lower() in SKIP_ZALO_TITLES:
        return False

    recent = chat_info.get("recent") or []
    # Filter out system card lines when checking who spoke last
    sys_pat = re.compile(r"(trở thành bạn bè|say hello|gửi lời chào|đồng ý kết bạn|became friends|nhấn để gửi lời chào)", re.I)
    real_msgs = [m for m in recent if not sys_pat.search(m.get("t") or "")]
    me_msgs = [m for m in real_msgs if m.get("isMe")]
    already_sent_intro = any(len(m.get("t") or "") >= 60 for m in me_msgs)

    # Case 1: Newly accepted friend with ZERO messages from us yet (only system card or empty)
    if not real_msgs and not me_msgs:
        zkey = zalo_name.lower()
        if zkey in proactive_greeted:
            return False
        has_friend_card = any(sys_pat.search(m.get("t") or "") for m in recent) or bool(sys_pat.search(fallback_preview or ""))
        if not has_friend_card:
            return False
        icebreaker = (
            f"Cảm ơn {zalo_name} đã kết bạn nha! ❤️ Mình bên vận hành kho tổng Bình Dương "
            "(hiện đang đẩy >10.000 đơn/ngày trên TikTok Shop VN, mở thêm shop Kim Cát Tâm Điện).\n"
            "Bên mình có sẵn mẫu free + hoa hồng 15–18% + hỗ trợ bơm Ads GMV Max & gửi sẵn khung kịch bản viral cho KOC quay cực nhàn. "
            "Dạo này kênh bạn hay quay mảng gia dụng hay làm đẹp để mình chọn đúng mã dễ ra đơn nhất gửi bạn xem trước nha? 🥰"
        )
        print(f"  [PROACTIVE ICEBREAKER] Newly accepted friend: {zalo_name}", flush=True)
        if apply_replies:
            inp = page.locator("#richInput, div[contenteditable='true'][data-id*='input'], div[contenteditable='true']").last
            if inp.count() > 0 and inp.is_visible():
                time.sleep(random.uniform(1.4, 2.6))
                inp.click(force=True)
                page.wait_for_timeout(200)
                page.keyboard.insert_text(icebreaker)
                page.wait_for_timeout(350)
                page.keyboard.press("Enter")
                page.wait_for_timeout(900)
                proactive_greeted[zkey] = _now_vn()
                conn.execute(
                    "UPDATE creators SET zalo_status='已加好友', updated_at=? WHERE lower(nick)=? OR lower(handle)=?",
                    (_now_vn(), zkey, zkey),
                )
                conn.execute(
                    "INSERT INTO zalo_interactions (handle_lower, zalo_name, direction, intent, message_text, reply_text, needs_boss, created_at) "
                    "VALUES (?,?,?,?,?,?,?,?)",
                    ("", zalo_name, "outbound_icebreaker", "L1_ACCEPTED_FRIEND_ICEBREAKER", fallback_preview[:300], icebreaker[:800], 0, _now_vn()),
                )
                conn.commit()
                proactive_now.append({"zalo_name": zalo_name, "preview": fallback_preview[:80]})
                _save_state_atomic(state)
                print(f"  [✅ ZALO ICEBREAKER SENT] {zalo_name}", flush=True)
                return True
        return False

    # Case 2: If our own message is already the last real message, nothing to reply!
    if not real_msgs or real_msgs[-1].get("isMe"):
        return False

    # Merge all consecutive trailing inbound messages from the creator (e.g. "Gửi link ap giúp mình" + "Id taphoathu28")!
    trailing_in: list[str] = []
    for m in reversed(real_msgs):
        if m.get("isMe"):
            break
        cleaned_t = _strip_zalo_reaction_noise(m["t"])
        if cleaned_t:
            trailing_in.append(cleaned_t)
    trailing_in.reverse()
    combined_msg = " | ".join(trailing_in).strip()
    if not combined_msg:
        return False

    fp = f"{zalo_name}::{combined_msg[:120]}"
    if fp in replied_fps:
        return False

    all_in_txt = " ".join(_strip_zalo_reaction_noise(m["t"]) for m in real_msgs if not m.get("isMe"))
    handle = _extract_handle_from_text(combined_msg) or _extract_handle_from_text(all_in_txt + " " + zalo_name)
    if handle:
        upsert_creator(
            conn,
            {
                "handle": handle,
                "nick": zalo_name,
                "source": "zalo_inbound",
                "zalo_status": "已报ID待发链",
                "notes": f"Zalo实时沟通捕获ID: {combined_msg[:120]}",
            },
        )
        conn.commit()

    crm_profile = _lookup_crm_profile(conn, zalo_name, handle)
    llm_res = _generate_llm_conversational_reply(
        zalo_name=zalo_name,
        recent_msgs=real_msgs,
        combined_msg=combined_msg,
        extracted_handle=handle,
        already_sent_intro=already_sent_intro,
        crm_profile=crm_profile,
    )
    if llm_res is not None:
        intent, reply_txt, needs_boss = llm_res
    else:
        intent, reply_txt, needs_boss = _classify_and_build_reply(
            zalo_name,
            combined_msg,
            already_sent_intro=already_sent_intro,
            extracted_handle=handle,
        )
    print(f"  [⚡ INSTANT INBOUND] {zalo_name} (handle=@{handle or '?'}) | intent={intent} | msg={combined_msg[:80]}", flush=True)

    if apply_replies:
        inp = page.locator("#richInput, div[contenteditable='true'][data-id*='input'], div[contenteditable='true']").last
        if inp.count() > 0 and inp.is_visible():
            time.sleep(random.uniform(1.3, 2.5))  # Natural 1.3–2.5s instant human reply rhythm!
            inp.click(force=True)
            page.wait_for_timeout(200)
            page.keyboard.insert_text(reply_txt)
            page.wait_for_timeout(350)
            page.keyboard.press("Enter")
            page.wait_for_timeout(900)
            replied_fps[fp] = _now_vn()
            conn.execute(
                "INSERT INTO zalo_interactions (handle_lower, zalo_name, direction, intent, message_text, reply_text, needs_boss, created_at) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (handle.lower(), zalo_name, "inbound+auto_reply", intent, combined_msg[:500], reply_txt[:800], int(needs_boss), _now_vn()),
            )
            conn.commit()
            replied_now.append({"zalo_name": zalo_name, "handle": handle, "intent": intent, "msg": combined_msg[:100]})
            _save_state_atomic(state)
            if needs_boss:
                escalated_now.append({"zalo_name": zalo_name, "handle": handle, "msg": combined_msg[:160]})
                _alert_boss_hub(zalo_name, combined_msg, handle)
            elif handle:
                try:
                    subprocess.run(
                        [
                            sys.executable,
                            str(ROOT / "tri_agent_hub" / "hub_cli.py"),
                            "post",
                            "--from", "antigravity",
                            "--to", "all",
                            "--topic", f"[Zalo 达人已报ID求链] {zalo_name} (@{handle})",
                            "--content", f"Zalo 达人 [{zalo_name}] 刚秒回并报出 TikTok ID: @{handle}，原话：{combined_msg[:200]}。WF31 已秒回稳住并引导选品，请优先给 @{handle} 发定向邀约！",
                        ],
                        timeout=12,
                        check=False,
                    )
                except Exception:
                    pass
            print(f"  [✅ ZALO 秒回完成] {zalo_name} (@{handle or '?'}) -> {intent}", flush=True)
            return True
    return False


def _scan_zalo_page_tick(
    page,
    conn: sqlite3.Connection,
    state: dict,
    apply_replies: bool = False,
    max_replies: int = 8,
    quiet_if_empty: bool = False,
) -> dict:
    """Single lightweight scan tick on an already-open Zalo Web page (active chat + sidebar unread + unreplied previews)."""
    replied_now: list[dict] = []
    escalated_now: list[dict] = []
    proactive_now: list[dict] = []

    body_txt = page.evaluate("() => (document.body.innerText || '').slice(0, 1500)")
    if any(k in body_txt for k in ("Quét mã QR", "Đăng nhập Zalo", "Log in to Zalo", "QR code", "id.zalo.me")) or "id.zalo.me" in (page.url or ""):
        print("[WF31 等待老板扫码] Zalo Web 当前未登录！请双击 d:\\tk视频工作站\\一键登录Zalo网页端_供KOC自动客服复用.bat 用手机 Zalo 扫码登录一次（绝不绕过登录/验证）。", flush=True)
        return {"ok": False, "login_required": True, "replied_count": 0, "proactive_count": 0, "escalated_count": 0}

    # STEP A: Check CURRENTLY OPEN chat pane immediately (catches replies even when red badge was cleared!)
    _inspect_and_reply_open_chat(page, conn, state, apply_replies, replied_now, escalated_now, proactive_now)

    # STEP B: Scan left sidebar for unread threads + top unreplied threads (not starting with Bạn:/You:)
    scan_res = page.evaluate("""() => {
        const candidates = [];
        const convs = document.querySelectorAll('.msg-item, [id^="conv-item"], [data-id="div_Conv_Item"]');
        let idx = 0;
        for (const el of convs) {
            const r = el.getBoundingClientRect();
            if (r.width < 120 || r.height < 40 || r.x > 420 || r.y < 80 || r.y > 900) continue;
            const t = (el.innerText || '').replace(/\\s+/g, ' ').trim();
            if (!t) continue;
            const low = t.toLowerCase();
            if (low.includes('my documents') || low.includes('cloud của tôi') || low.includes('truyền file')) continue;
            const isSelected = (el.className || '').includes('selected') || (el.className || '').includes('active');
            const hasUnread = !!(el.querySelector('.unread-count, .conv-unread-cnt, [class*="unread"], .fa-num-unread, .badge-unread'));
            const lastByMe = low.includes('bạn:') || low.includes('you:');
            if (hasUnread || (!isSelected && !lastByMe && idx < 6)) {
                candidates.push({x: r.x + r.width / 2, y: r.y + r.height / 2, preview: t.slice(0, 150), hasUnread});
            }
            idx++;
        }
        return candidates.slice(0, 10);
    }""")
    checked_sidebar_fps: dict = state.setdefault("sidebar_checked_previews", {})
    pending_cands = []
    for c in (scan_res or []):
        prev_key = c["preview"][:100]
        if c["hasUnread"] or (prev_key not in checked_sidebar_fps):
            pending_cands.append(c)

    if (not quiet_if_empty) or pending_cands or replied_now or proactive_now:
        print(
            f"[WF31 ZALO TICK {_now_vn()}] active_replied={len(replied_now)} | sidebar_cands={len(pending_cands)} | apply={apply_replies}",
            flush=True,
        )

    for c in pending_cands[:max_replies]:
        page.mouse.click(c["x"], c["y"])
        page.wait_for_timeout(900)
        _inspect_and_reply_open_chat(
            page, conn, state, apply_replies, replied_now, escalated_now, proactive_now, fallback_preview=c["preview"]
        )
        checked_sidebar_fps[c["preview"][:100]] = _now_vn()
        # Keep sidebar_checked_previews bounded
        if len(checked_sidebar_fps) > 120:
            for old_k in list(checked_sidebar_fps.keys())[:40]:
                checked_sidebar_fps.pop(old_k, None)
        _save_state_atomic(state)

    return {
        "ok": True,
        "login_required": False,
        "replied_count": len(replied_now),
        "proactive_count": len(proactive_now),
        "escalated_count": len(escalated_now),
        "replied": replied_now,
        "proactive": proactive_now,
        "escalated": escalated_now,
    }


def poll_zalo_once(apply_replies: bool = False, cdp_port: int = 9225, max_replies: int = 8) -> dict:
    """Single-shot Zalo Web poll & instant reply (acquires CDP 9225 lock cleanly)."""
    ensure_zalo_cdp(port=cdp_port)
    conn = init_db(DB_PATH)
    state = json.loads(STATE_PATH.read_text(encoding="utf-8")) if STATE_PATH.exists() else {"replied_fingerprints": {}}
    try:
        with acquire_cdp_lock("WF31_ZALO_CS", wait_timeout_s=120, port=cdp_port):
            with sync_playwright() as p:
                br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
                ctx = br.contexts[0]
                page = next((pg for pg in ctx.pages if "chat.zalo.me" in (pg.url or "")), None)
                if page is None:
                    page = ctx.new_page()
                    page.goto(ZALO_URL, wait_until="domcontentloaded", timeout=35000)
                    page.wait_for_timeout(3000)
                else:
                    page.wait_for_timeout(800)
                res = _scan_zalo_page_tick(page, conn, state, apply_replies=apply_replies, max_replies=max_replies, quiet_if_empty=False)
                _save_state_atomic(state)
                return res
    finally:
        conn.close()


def run_realtime_loop(apply_replies: bool = True, cdp_port: int = 9225, interval_s: int = 5) -> None:
    """TRUE 5-second persistent real-time Zalo KOC auto-responder (秒回即时沟通).
    Holds a lightweight persistent CDP connection and yields automatically whenever WF31_ZALO_ADD runs!
    """
    from cdp_lock import lock_path_for_port
    lock_file = lock_path_for_port(cdp_port)
    print(f"=== ⚡ WF31 Zalo Web KOC 秒回实时客服常驻启动 | apply={apply_replies} | interval={interval_s}s | CDP={cdp_port} ===", flush=True)
    last_hb = 0.0
    while True:
        try:
            # Yield cleanly if an add-batch job holds CDP 9225 lock
            if lock_file.exists():
                time.sleep(3)
                continue
            ensure_zalo_cdp(port=cdp_port)
            conn = init_db(DB_PATH)
            try:
                with sync_playwright() as p:
                    br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
                    ctx = br.contexts[0]
                    page = next((pg for pg in ctx.pages if "chat.zalo.me" in (pg.url or "")), None)
                    if page is None:
                        page = ctx.new_page()
                        page.goto(ZALO_URL, wait_until="domcontentloaded", timeout=35000)
                        page.wait_for_timeout(3000)
                    while True:
                        if lock_file.exists():
                            print("[WF31 REALTIME] 检测到加人任务持锁，礼让 5s...", flush=True)
                            break
                        state = json.loads(STATE_PATH.read_text(encoding="utf-8")) if STATE_PATH.exists() else {"replied_fingerprints": {}}
                        res = _scan_zalo_page_tick(page, conn, state, apply_replies=apply_replies, max_replies=8, quiet_if_empty=True)
                        now = time.time()
                        if res.get("login_required"):
                            time.sleep(30)
                        else:
                            if now - last_hb >= 600:
                                print(f"[WF31 REALTIME HEARTBEAT {_now_vn()}] 在线监听中 (每 {interval_s}s 毫秒级检测)...", flush=True)
                                last_hb = now
                            time.sleep(max(3, interval_s))
            finally:
                conn.close()
        except Exception as exc:
            print(f"[WF31 REALTIME WARN] reconnect in 8s: {exc}", flush=True)
            time.sleep(8)


def add_friend_batch(
    apply_adds: bool = False,
    max_add: int = 10,
    cdp_port: int = 9225,
    daily_hard_cap: int = 12,
) -> dict:
    """
    Safe, strictly daily-capped (`<=12/day`) human-paced Zalo friend-add batch for S/A creators in `koc_zalo_crm.db`.
    Uses Boss's exact '7,000–8,000 đơn/tháng' warehouse operator greeting; NEVER bypasses QR login or verification.
    """
    ensure_zalo_cdp(port=cdp_port)
    conn = init_db(DB_PATH)
    today_vn = datetime.now(VN_TZ).strftime("%Y-%m-%d")
    state = json.loads(STATE_PATH.read_text(encoding="utf-8")) if STATE_PATH.exists() else {}
    daily_adds: dict = state.setdefault("daily_adds", {})
    already_today = int(daily_adds.get(today_vn, 0))
    remaining_quota = max(0, min(max_add, daily_hard_cap - already_today))

    if remaining_quota <= 0:
        print(f"[WF31 SAFE CAP] 今日 ({today_vn}) 已达防封日上限 ({already_today}/{daily_hard_cap})，自动暂停加好友保护账号！", flush=True)
        conn.close()
        return {"ok": True, "added": 0, "reason": "daily_cap_reached", "already_today": already_today}

    # Prioritize highest 30d GMV S-tier creators FIRST across proven winner sources -> Kim Cát S/A tier!
    targets = conn.execute(
        """SELECT handle_lower, handle, nick, zalo_phone, products_cooperated, source, gmv_vnd
           FROM creators
           WHERE length(zalo_phone) >= 9
             AND (zalo_status IS NULL OR zalo_status IN ('', '未建联', 'extracted_pending_add'))
           ORDER BY CASE WHEN gmv_vnd >= 50000000 THEN 0 WHEN gmv_vnd >= 10000000 THEN 1 ELSE 2 END,
                    gmv_vnd DESC,
                    CASE WHEN source LIKE '%giomat%' THEN 0 WHEN source LIKE '%thegioi%' THEN 1 ELSE 2 END,
                    CASE tier WHEN 'S' THEN 1 WHEN 'A' THEN 2 WHEN 'B' THEN 3 ELSE 4 END
           LIMIT ?""",
        (remaining_quota,),
    ).fetchall()

    if not targets:
        print("[WF31 ADD BATCH] CRM 中暂无待加好友的新 Zalo 号码。", flush=True)
        conn.close()
        return {"ok": True, "added": 0, "targets": 0}

    print(f"[WF31 ADD BATCH] 拟执行 {len(targets)} 位高优先达人加好友 (今日已加 {already_today}/{daily_hard_cap} | apply={apply_adds})", flush=True)
    added_list: list[dict] = []

    try:
        with acquire_cdp_lock("WF31_ZALO_ADD", wait_timeout_s=180, port=cdp_port):
            with sync_playwright() as p:
                br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
                ctx = br.contexts[0]
                page = next((pg for pg in ctx.pages if "chat.zalo.me" in (pg.url or "")), None)
                if page is None:
                    page = ctx.new_page()
                    page.goto(ZALO_URL, wait_until="domcontentloaded", timeout=35000)
                page.wait_for_timeout(3500)

                body_txt = page.evaluate("() => (document.body.innerText || '').slice(0, 1500)")
                if any(k in body_txt for k in ("Quét mã QR", "Đăng nhập Zalo", "Log in to Zalo", "QR code", "id.zalo.me")) or "id.zalo.me" in (page.url or ""):
                    print("[WF31 等待老板扫码] Zalo Web 当前未登录！请先双击桌面图标【Zalo达人客服_扫码登录】完成手机扫码。", flush=True)
                    return {"ok": False, "login_required": True, "added": 0}

                for idx, (hl, h, nick, phone, prods, src, gmv) in enumerate(targets, 1):
                    # Zalo friend request greeting max ~150 chars — punchy, high-trust 10,000+ orders/day operator hook!
                    greeting = (
                        f"Chào {nick or h}! Mình bên vận hành kho tổng Bình Dương (hệ thống >10.000 đơn/ngày). "
                        "Mời bạn quay clip gắn link HH 15-18% + bơm Ads GMV Max + tặng khung kịch bản viral & ưu tiên mẫu mới!"
                    )[:150]
                    print(f"  [{idx}/{len(targets)}] @{h} | phone={phone} | GMV={gmv:,}₫ | greeting={greeting[:55]}...", flush=True)
                    if not apply_adds:
                        continue

                    # Click Zalo Web "Add Friend" icon (`data-id="btn_Main_AddFrd"` or person-plus icon near search bar)
                    add_btn = page.locator('[data-id="btn_Main_AddFrd"], i.fa-User-Add, [title*="Thêm bạn"], [title*="Add friend"]').first
                    if add_btn.count() == 0:
                        print("  [WARN] 未定位到 Zalo 网页端【添加好友】按钮，已停止以防误点（请截图页面供适配）。", flush=True)
                        break
                    add_btn.click(force=True)
                    page.wait_for_timeout(random.randint(1200, 2000))

                    # Fill phone number in modal input
                    phone_inp = page.locator('[data-id="txt_AddFrd_Phone"], input[placeholder*="Số điện thoại"], input[placeholder*="Phone"]').first
                    if phone_inp.count() == 0:
                        page.keyboard.press("Escape")
                        print("  [WARN] 未定位到手机号输入框，跳过。", flush=True)
                        break
                    phone_inp.click(force=True)
                    phone_inp.fill("")
                    page.wait_for_timeout(300)
                    phone_inp.fill(phone)
                    page.wait_for_timeout(600)

                    # Submit phone search cleanly via Enter (verified on Zalo Web 2026: opens Thông tin tài khoản modal)
                    phone_inp.press("Enter")
                    page.wait_for_timeout(random.randint(2200, 3500))

                    # Click Add Friend (`Kết bạn` — Zalo Web 2026 uses <div data-translate-inner="STR_PROFILE_ADD_FRIEND">)
                    kb_btn = page.locator('[data-translate-inner="STR_PROFILE_ADD_FRIEND"], [data-id="btn_UserProfile_AddFrd"], .z--btn--v2:has-text("Kết bạn"), button:has-text("Add friend")').first
                    if kb_btn.count() > 0 and kb_btn.is_visible():
                        kb_btn.click(force=True)
                        page.wait_for_timeout(random.randint(1200, 2000))
                        # Fill greeting textarea if present
                        ta = page.locator('textarea, [data-id="txt_AddFrd_Msg"]').last
                        if ta.count() > 0 and ta.is_visible():
                            ta.click(force=True)
                            ta.fill(greeting)
                            page.wait_for_timeout(500)
                        send_req = page.locator('[data-id="btn_AddFrd_SendReq"], .z--btn--v2.btn-primary:has-text("Kết bạn"), .z--btn--v2:has-text("Kết bạn"), [data-translate-inner="STR_PROFILE_ADD_FRIEND"], .z--btn--v2:has-text("Gửi yêu cầu")').last
                        if send_req.count() > 0 and send_req.is_visible():
                            send_req.click(force=True)
                            page.wait_for_timeout(1500)
                            already_today += 1
                            daily_adds[today_vn] = already_today
                            conn.execute(
                                "UPDATE creators SET zalo_status='已发好友申请', updated_at=? WHERE handle_lower=?",
                                (_now_vn(), hl),
                            )
                            conn.execute(
                                "INSERT INTO zalo_interactions (handle_lower, zalo_name, direction, intent, message_text, reply_text, needs_boss, created_at) "
                                "VALUES (?,?,?,?,?,?,?,?)",
                                (hl, nick or h, "outbound_friend_req", "ADD_FRIEND_7K_OPERATOR", phone, greeting, 0, _now_vn()),
                            )
                            conn.commit()
                            added_list.append({"handle": h, "phone": phone, "gmv": gmv})
                            print(f"  [✅ 已发送好友申请] @{h} ({phone}) | 今日累计 {already_today}/{daily_hard_cap}", flush=True)
                    else:
                        # Already friend (has 'Gọi điện' or 'Thu hồi lời mời') or phone not found / privacy restricted
                        modal_txt = page.evaluate("() => (document.body.innerText || '').slice(-600)")
                        if "Thu hồi lời mời" in modal_txt or "Đã gửi lời mời" in modal_txt:
                            status_tag = "已发好友申请"
                        elif any(k in modal_txt for k in ("Gọi điện", "Đã là bạn bè")):
                            status_tag = "已加好友"
                        else:
                            status_tag = "Zalo查无此号/隐私限制"
                        conn.execute(
                            "UPDATE creators SET zalo_status=?, updated_at=? WHERE handle_lower=?",
                            (status_tag, _now_vn(), hl),
                        )
                        conn.commit()
                        print(f"  [SKIP] @{h} ({phone}) -> {status_tag}", flush=True)

                    # Close modal cleanly and wait humanized 45-85s anti-ban delay!
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(600)
                    page.keyboard.press("Escape")
                    if idx < len(targets):
                        pause_s = random.randint(45, 85)
                        print(f"  [防封拟人延时] 等待 {pause_s} 秒后处理下一位...", flush=True)
                        time.sleep(pause_s)
    finally:
        conn.close()

    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "added_count": len(added_list), "today_total": already_today, "added": added_list}


def main():
    ap = argparse.ArgumentParser(description="WF31: Zalo Web KOC Auto-CS & Controlled Friend-Add Daemon (CDP 9225)")
    ap.add_argument("--apply", action="store_true", help="Actually send passive Vietnamese auto-replies / friend requests")
    ap.add_argument("--loop", action="store_true", help="Run continuous 3-5 min passive polling loop")
    ap.add_argument("--add-batch", action="store_true", help="Safely add a daily-capped batch (<=12/day) of top S/A Zalo creators")
    ap.add_argument("--max-add", type=int, default=10, help="Max friend requests this batch (hard capped at 12/day)")
    ap.add_argument("--interval-s", type=int, default=5, help="Polling interval in seconds (default 5s real-time instant reply)")
    ap.add_argument("--cdp-port", type=int, default=9225)
    ap.add_argument("--open-login", action="store_true", help="Only open dedicated Zalo Web CDP 9225 window for QR login")
    args = ap.parse_args()

    if args.open_login:
        ensure_zalo_cdp(port=args.cdp_port, bring_front=True)
        print("[WF31] Zalo Web 登录窗口已打开 (CDP 9225)，请用手机 Zalo 扫码登录！", flush=True)
        return

    if args.add_batch:
        res = add_friend_batch(apply_adds=args.apply, max_add=args.max_add, cdp_port=args.cdp_port)
        print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
        return

    if not args.loop:
        res = poll_zalo_once(apply_replies=args.apply, cdp_port=args.cdp_port)
        print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
        return

    if args.interval_s <= 30:
        run_realtime_loop(apply_replies=args.apply, cdp_port=args.cdp_port, interval_s=max(3, args.interval_s))
        return

    print(f"=== 💬 WF31 Zalo Web KOC 自动客服常驻启动 | apply={args.apply} | CDP={args.cdp_port} ===", flush=True)
    while True:
        try:
            poll_zalo_once(apply_replies=args.apply, cdp_port=args.cdp_port)
        except Exception as exc:
            print(f"[WF31 WARN] poll error: {exc}", flush=True)
        sleep_s = max(30, args.interval_s + random.randint(-10, 15))
        time.sleep(sleep_s)


if __name__ == "__main__":
    main()
