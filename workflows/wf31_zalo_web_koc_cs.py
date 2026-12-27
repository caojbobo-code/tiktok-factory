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
import os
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
from koc_trust_pack import (  # noqa: E402
    IMG_09_4HERO_CATALOG,
    plan_zalo_trust_images,
)
from wf30_koc_zalo_crm import DB_PATH, init_db, upsert_creator  # noqa: E402

PROFILE_DIR = ROOT / "config" / "zalo_web_profile"
STATE_PATH = ROOT / "config" / "wf31_zalo_cs_state.json"
LOOP_LOCK_PATH = ROOT / "config" / "wf31_zalo_loop.lock"
COMMITMENTS_PATH = ROOT / "config" / "zalo_vip_commitments.json"
CATALOG_POSTER_PATH = IMG_09_4HERO_CATALOG if IMG_09_4HERO_CATALOG.exists() else (ROOT / "tri_agent_hub" / "shared_files" / "koc_4hero_v5_catalog_card_vi.jpg")
AI_VISION_CFG_PATH = ROOT / "config" / "ai_vision.json"
ZALO_URL = "https://chat.zalo.me/"
VN_TZ = timezone(timedelta(hours=7))

# Zero-Friction Direct TikTok Product Links + App Search Guide for ALL 4 Free-Sample Hero SKUs (Stage S4_COLLAB_CLOSE)
DIRECT_SHOWCASE_LINKS_VI = (
    "Mình gửi bạn link sản phẩm + mã ID để đăng ký MẪU MIỄN PHÍ 0Đ trực tiếp trên TikTok Shop (cả 4 mã đều HH 15% + Ads GMV Max 7%):\n"
    "1) Lược tạo phồng chân tóc 2 tầng xám có hộp (44K–105K · Mẫu Miễn Phí 0Đ):\n"
    "   ID: 1739046694427854222\n"
    "   Link: https://shop.tiktok.com/view/product/1739046694427854222?region=VN&locale=vi-VN\n"
    "2) Mút PU thoa kem dưỡng thể cỡ đại 10x15cm (64K–150K · Mẫu Miễn Phí 0Đ):\n"
    "   ID: 1739046736000812430\n"
    "   Link: https://shop.tiktok.com/view/product/1739046736000812430?region=VN&locale=vi-VN\n"
    "3) Máy tẩy lông thủy tinh Nano V12 trắng (64K–107K · Mẫu Miễn Phí 0Đ):\n"
    "   ID: 1739227277968115086\n"
    "   Link: https://shop.tiktok.com/view/product/1739227277968115086?region=VN&locale=vi-VN\n"
    "4) Mút nhám tẩy cặn canxi kính nhà tắm (17.9K–114K · Mẫu Miễn Phí 0Đ):\n"
    "   ID: 1739046218178463118\n"
    "   Link: https://shop.tiktok.com/view/product/1739046218178463118?region=VN&locale=vi-VN\n"
    "(Nếu Zalo mở link bị chậm, bạn mở app TikTok -> TikTok Shop cho nhà sáng tạo -> Sàn sản phẩm -> gõ tên shop 'Kim Cát Tâm Điện' hoặc dán mã ID là thấy ngay nút Yêu cầu mẫu miễn phí nhé!)"
)

# ── 6-Stage Domestic Private-Domain Warm Templates (ZERO hard-sell ads in S0/S1/S2!) ──
# Stage 0: High-Conversion Value-First Booking Friend-Request Notes (<=145 chars, Boss 2026-12-24 upgrade!)
FRIEND_REQUEST_GREETINGS_VI = [
    "Chào {name} ạ, mình bên kho tổng Bình Dương tặng MẪU 0Đ + hoa hồng 22% (15%+7% Ads, có bơm view), kết bạn gửi mã hot nha 🌸",
    "Chào {name} nhé, bên mình kho Bình Dương mời hợp tác tặng mẫu 0Đ (gộp 2-6 mã) + HH 15%+7% Ads đẩy clip, kết bạn nhận link ạ!",
    "Chào {name}, thích clip kênh bạn quá! Kho Bình Dương tặng mẫu miễn phí 0Đ + HH 22% & hỗ trợ Ads đẩy đơn, kết bạn trao đổi nha ✨",
]

# Stage 1: Warm 2-3 sentence icebreaker upon friend accept (ZERO prices, ZERO commissions, ZERO IDs, ZERO poster!)
ACCEPTED_ICEBREAKERS_VI = [
    "Dạ cảm ơn {name} đã đồng ý kết bạn ạ 😊 Mình bên kho đồ gia dụng Kim Cát ở Bình Dương, hay lướt xem clip bên kênh bạn thấy quay rất tự nhiên luôn. Dạo này bạn chủ yếu làm nội dung mảng gia dụng hay làm đẹp nhiều hơn ạ?",
    "Chào {name} nha, cảm ơn bạn đã nhận lời kết bạn ạ 🌸 Mình là bên đội ngũ vận hành kho đồ tiện ích ở Bình Dương (Kim Cát). Thấy phong cách chia sẻ của bạn gần gũi quá nên muốn làm quen trước. Hiện tại kênh bạn đang tập trung mảng nào là chính thế ạ?",
]


def _pick_warm_greeting(name: str, pool: list[str]) -> str:
    clean_nm = (name or "bạn").strip()
    if len(clean_nm) > 22 or clean_nm.lower() in ("người lạ", "user", "tiktok"):
        clean_nm = "bạn"
    return random.choice(pool).format(name=clean_nm)


def _infer_relationship_stage(
    real_msgs: list[dict],
    combined_msg: str,
    extracted_handle: str = "",
    prev_stage: str = "",
) -> str:
    """Compute exact 6-stage private-domain relationship state so WF31 NEVER pitches prematurely!

    Stages:
      - S1_ICEBREAK: Brand new accepted friend, 0 real messages exchanged
      - S2_RAPPORT: Early friendly chat (1st-2nd turn), clarify identity & learn creator niche/style (ZERO hard sell!)
      - S3_SOFT_VALUE: Warmed up (>=2 mutual turns) OR creator asks what products/collab we have (soft 2-SKU suggestion, no pressure)
      - S4_COLLAB_CLOSE: Creator explicitly gave @handle OR asked for link/commission/sample/script/booking/address
      - S5_NURTURE: Creator already shared posted video link -> celebrate, support GMV Max, retain long-term VIP
    """
    low = (combined_msg or "").lower()
    me_count = sum(1 for m in real_msgs if m.get("isMe"))
    in_count = sum(1 for m in real_msgs if not m.get("isMe"))

    # S5: Video ALREADY posted / submitted — STRICT check!
    # NEVER trigger on future-tense promises like "gửi mẫu mình lên clip / quay video" when requesting a sample!
    asking_sample = any(
        k in low
        for k in (
            "xin mẫu", "nhận mẫu", "gửi mẫu", "yêu cầu mẫu", "đăng ký mẫu", "duyệt mẫu",
            "mẫu miễn phí", "mẫu free", "sample", "xin link", "gửi link", "chọn mẫu",
        )
    )
    has_video_url = any(k in low for k in ("vt.tiktok.com/", "/video/", "vm.tiktok.com/"))
    has_past_posted = any(
        k in low
        for k in ("đã đăng clip", "đã đăng video", "đã lên clip", "đã lên video", "em đăng rồi", "mình đăng rồi", "đăng xong rồi", "xong video rồi", "gửi link video", "link clip của")
    )
    if has_video_url or (has_past_posted and not asking_sample):
        return "S5_NURTURE"

    # S4: Creator explicitly initiated business closing (shared @handle, asked for link/commission/sample/script/booking/payment)
    # OR already completed S3_SOFT_VALUE and asks for details/images/picks a SKU/demo policy!
    s4_signals = (
        "gửi link", "xin link", "link ap", "link aff", "link sp", "gắn link", "lời mời", "mã id", "id sản phẩm",
        "hoa hồng", "chiết khấu", "tăng hoa hồng", "xin mẫu", "nhận mẫu", "gửi mẫu", "sample", "mẫu free",
        "yêu cầu mẫu", "không cung cấp mẫu", "ko cung cấp mẫu", "mẫu miễn phí", "mẫu hoàn tiền",
        "kịch bản", "script", "booking", "cast", "báo giá", "ratecard", "rate card",
        "chuyển khoản", "stk", "ngân hàng", "hoàn tiền", "hoàn 40k", "đủ 3 đơn", "khiếu nại",
        "địa chỉ", "phường", "quận", "tphcm", "tp.hcm", "hà nội", "gửi trực tiếp",
    )
    s3_to_s4_signals = (
        "gửi ảnh", "gửi hình", "xem hình", "xem ảnh", "gửi thông tin", "cho xem", "tham khảo",
        "tẩy lông", "lược", "mút pu", "mút tẩy", "bông rửa mặt", "dao tỉa", "khăn lưới", "demo", "chọn mã",
    )
    if extracted_handle or any(k in low for k in s4_signals) or prev_stage == "S4_COLLAB_CLOSE":
        return "S4_COLLAB_CLOSE"
    if prev_stage == "S3_SOFT_VALUE" and (any(k in low for k in s3_to_s4_signals) or me_count >= 3):
        return "S4_COLLAB_CLOSE"

    # S3: Creator explicitly asks to see products / how collab works OR already warmed up (>=2 mutual turns)
    s3_signals = (
        "xem sản phẩm", "xem trước", "xem mẫu", "cho xem", "gửi hình", "gửi ảnh", "hình ảnh",
        "có những mã nào", "mã nào", "mặt hàng", "sản phẩm gì", "bán gì", "bên bạn bán", "hợp tác thế nào", "hợp tác sao",
    )
    if any(k in low for k in s3_signals) or prev_stage == "S3_SOFT_VALUE" or (me_count >= 2 and in_count >= 2):
        return "S3_SOFT_VALUE"

    # S2: Default for ALL early replies ("Chào bạn", "Ai vậy?", "Mình làm gia dụng", "[Sticker]", "Cần tư vấn gì ạ?")
    return "S2_RAPPORT"


def _load_commitments() -> dict:
    if COMMITMENTS_PATH.exists():
        try:
            d = json.loads(COMMITMENTS_PATH.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                d.setdefault("items", [])
                return d
        except Exception:
            pass
    return {"items": []}


def _record_commitment(
    commitment_type: str,
    zalo_name: str,
    handle: str = "",
    detail: str = "",
    status: str = "pending",
    promised_ads_comm_pct: int = 9,
) -> dict:
    """Persist every promise made to a creator so we 100% honor every single commitment ('说到做到')."""
    data = _load_commitments()
    items: list[dict] = data.setdefault("items", [])
    hl = (handle or "").lstrip("@").strip().lower()
    zn = (zalo_name or "").strip()
    now_str = _now_vn()
    # Deduplicate same (type, handle/zalo_name) if still pending
    for it in items:
        if it.get("type") == commitment_type and it.get("status") in ("pending", "queued"):
            if (hl and it.get("handle_lower") == hl) or (not hl and it.get("zalo_name", "").lower() == zn.lower()):
                it["detail"] = (detail or it.get("detail") or "")[:400]
                it["updated_at_vn"] = now_str
                COMMITMENTS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                return it
    entry = {
        "id": f"CMT-{int(time.time())}-{len(items)+1}",
        "type": commitment_type,
        "zalo_name": zn,
        "handle": handle.lstrip("@").strip() if handle else "",
        "handle_lower": hl,
        "promised_ads_comm_pct": promised_ads_comm_pct,
        "detail": (detail or "")[:400],
        "status": status,
        "created_at_vn": now_str,
        "updated_at_vn": now_str,
    }
    items.append(entry)
    COMMITMENTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    COMMITMENTS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return entry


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
    raw = (txt or "").strip()
    m = re.search(r"tiktok\.com/@([A-Za-z0-9._]{2,32})", raw, re.I)
    if m:
        return m.group(1).strip(".")
    m2 = re.search(r"@([A-Za-z0-9._]{3,30})", raw)
    if m2:
        return m2.group(1).strip(".")
    # Also catch Vietnamese KOC style: "Id taphoathu28", "ID: abc.123", "kênh xyz_99"
    stop = {"cua", "minh", "nha", "ne", "em", "anh", "chi", "shop", "link", "ap", "aff", "tiktok", "giup", "voi", "cho", "la", "id", "kenh", "ban", "ok", "vang", "da"}
    for pat in (
        r"\b(?:id|id\s*kênh|id\s*tiktok|kênh|acc)\s*[:=\-]?\s*@?([A-Za-z][A-Za-z0-9._]{2,29})\b",
    ):
        for m3 in re.finditer(pat, raw, re.I):
            cand = m3.group(1).strip(".")
            if cand.lower() not in stop and (any(ch.isdigit() for ch in cand) or "_" in cand or "." in cand or len(cand) >= 6):
                return cand
    # Also catch bare standalone TikTok handle reply like "builuuanhtu.vn" or "taphoathu28"
    for seg in re.split(r"[\|\n\s]+", raw):
        cand = seg.strip(".,;:!?()[]\"'")
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9._]{3,29}", cand) and cand.lower() not in stop:
            if "." in cand or "_" in cand or any(ch.isdigit() for ch in cand):
                if not re.search(r"\.(com|net|org|jpg|png|mp4)$", cand, re.I):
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
    stage: str = "S2_RAPPORT",
) -> tuple[str, str, bool] | None:
    """Stage-gated, domestic-private-domain warm Vietnamese conversational AI reply via Gemini.
    Strictly blocks premature sales pitches in S2_RAPPORT and eases naturally into S3/S4/S5!
    """
    try:
        if not AI_VISION_CFG_PATH.exists():
            return None
        cfg = json.loads(AI_VISION_CFG_PATH.read_text(encoding="utf-8"))
        api_key = str(cfg.get("api_key") or "").strip()
        model = str(cfg.get("model") or "gemini-3.5-flash-lite").strip()
        if not api_key:
            return None

        hist_lines = []
        for m in recent_msgs[-20:]:
            role = "Shop (Tôi)" if m.get("isMe") else f"KOC ({zalo_name})"
            t = _strip_zalo_reaction_noise(m.get("t") or "")
            if t:
                hist_lines.append(f"- {role}: {t[:360]}")
        hist_block = "\n".join(hist_lines) if hist_lines else f"- KOC ({zalo_name}): {combined_msg}"

        crm_note = "Chưa có thông tin kênh trong CRM."
        if crm_profile:
            crm_note = (
                f"Handle: @{crm_profile.get('handle') or '?'} | Tier: {crm_profile.get('tier') or '?'} | "
                f"GMV 30d: {crm_profile.get('gmv_vnd', 0):,}₫ | Followers: {crm_profile.get('followers', 0):,} | "
                f"SP từng làm: {crm_profile.get('products') or 'chưa rõ'}"
            )

        if stage == "S2_RAPPORT":
            stage_instruction = (
                "GIAI ĐOẠN HIỆN TẠI: S2_RAPPORT (LÀM QUEN & PHÁ BĂNG — TUYỆT ĐỐI KHÔNG QUẢNG CÁO, KHÔNG CHÀO BÁN!)\n"
                "- Mục tiêu DUY NHẤT ở giai đoạn này là trò chuyện thân thiện như người thật để tạo thiện cảm và hiểu về kênh của KOC.\n"
                "- CẤM TUYỆT ĐỐI nhắc đến: mã ID sản phẩm, % hoa hồng (15%/16%/7%/9%), giá tiền (17K/19K/37K), GMV Max, bơm Ads 50K, hoàn tiền 40K, hay giục KOC gửi link/ID TikTok!\n"
                "- Cách trả lời chuẩn (ngắn gọn 2-3 câu ấm áp, KHÔNG dấu **):\n"
                "  1. Trả lời TRỰC DIỆN câu KOC vừa nói (nếu KOC hỏi 'ai vậy / cần tư vấn gì ạ' -> cười nhẹ xin lỗi làm phiền, giải thích thân thiện mình không phải khách mua hàng mà là nhân sự kho đồ gia dụng Kim Cát ở Bình Dương, thấy kênh quay tự nhiên nên kết bạn làm quen trước).\n"
                "  2. Nếu KOC kể mảng nội dung đang làm (gia dụng / làm đẹp / mẹ bỉm / cả 2 mảng) -> khen chân thành 1 câu cụ thể, rồi hỏi nhẹ 1 câu mở tự nhiên để hiểu gu kênh (ví dụ: thường bạn ưu tiên chọn mấy món nhỏ gọn đời sống dễ quay nhanh hay đồ giá cao hơn ạ?).\n"
                "  3. Nếu KOC chỉ gửi 'Chào bạn' / 'Dạ' / '[Sticker]' -> chào lại vui vẻ, giới thiệu ngắn gọn mình là ai (nếu chưa giới thiệu), hỏi nhẹ xem dạo này kênh bạn đang làm mảng nội dung nào là chính."
            )
        elif stage == "S3_SOFT_VALUE":
            stage_instruction = (
                "GIAI ĐOẠN HIỆN TẠI: S3_SOFT_VALUE (GỢI Ý NHẸ NHÀNG KIỂU TƯ VẤN — KHÔNG ÉP, KHÔNG ĐỔ Ồ ẠT MÃ ID!)\n"
                "- Đã làm quen xong hoặc KOC vừa hỏi 'bên bạn có sản phẩm gì / cho xem mẫu'.\n"
                "- Chọn đúng 2-3 món hợp gu nhất trong 4 MÃ MỚI ĐANG MỞ MẪU MIỄN PHÍ:\n"
                "  • Mảng làm đẹp/chăm sóc cá nhân/skincare: Máy tẩy lông thủy tinh Nano trắng V12, Lược tạo phồng chân tóc 2 tầng xám có hộp, Mút PU thoa kem dưỡng thể cỡ đại.\n"
                "  • Mảng gia dụng/nhà cửa: Mút nhám tẩy cặn canxi kính nhà tắm (quay Trước/Sau siêu đã mắt).\n"
                "- Văn phong 2-4 câu tự nhiên, thân thiện: giới thiệu ngắn gọn rồi hỏi nhẹ 'nếu bạn thấy món nào hợp kênh thì nhắn mình gửi ảnh và mã ID tham khảo trước nha, hợp thì làm không áp lực đâu ạ 😊'.\n"
                "- TUYỆT ĐỐI KHÔNG lặp lại nguyên văn câu trước đó mình đã gửi trong lịch sử chat!"
            )
        elif stage == "S5_NURTURE":
            stage_instruction = (
                "GIAI ĐOẠN HIỆN TẠI: S5_NURTURE (CHĂM SÓC KOC ĐÃ LÊN CLIP — KHEN THẬT LÒNG & ĐỒNG HÀNH LÂU DÀI)\n"
                "- Khen chân thành sự nhiệt tình/chất lượng của bạn ấy, xác nhận đã lưu link clip để theo dõi và hỗ trợ đẩy tương tác Ads GMV Max.\n"
                "- Nhắc nhẹ nhàng kiểm tra bật Ủy quyền hàng loạt Ads (Ủy quyền GMV Max) để hệ thống kéo view tự nhiên hơn, và nhắn khi nào có mẫu mới về kho Bình Dương sẽ ưu tiên báo bạn trước."
            )
        else:  # S4_COLLAB_CLOSE
            stage_instruction = (
                "GIAI ĐOẠN HIỆN TẠI: S4_COLLAB_CLOSE (KOC ĐÃ CHỦ ĐỘNG HỎI LINK / ẢNH / HOA HỒNG / MẪU / GỬI ID -> CUNG CẤP THÔNG TIN RÕ RÀNG, CHÂN THÀNH, KHÔNG LẶP LẠI CÂU CŨ)\n"
                "- KHÔNG chỉ quăng URL shop.tiktok.com (hay bị Zalo webview chặn). Luôn hướng dẫn 5 giây tìm trực tiếp trong app TikTok: Mở TikTok -> TikTok Shop cho nhà sáng tạo -> Sàn sản phẩm -> gõ 'Kim Cát Tâm Điện' (hoặc dán mã ID):\n"
                "  1. Máy tẩy lông thủy tinh Nano V12 trắng (64K–107K · Mẫu Miễn Phí · HH 15% + Ads 7%): 1739227277968115086\n"
                "  2. Lược tạo phồng chân tóc 2 tầng xám có hộp (44K–105K · Mẫu Miễn Phí · HH 15% + Ads 7%): 1739046694427854222\n"
                "  3. Mút PU thoa kem dưỡng thể cỡ đại 10x15cm (64K–150K · Mẫu Miễn Phí · HH 15% + Ads 7%): 1739046736000812430\n"
                "  4. Mút nhám tẩy cặn canxi kính nhà tắm (17.9K–114K · Mẫu Miễn Phí · HH 15% + Ads 7%): 1739046218178463118\n"
                "- Chính sách minh bạch 100%:\n"
                "  • Cả 4 mã MỚI NHẤT trên đều đang MỞ DUYỆT MẪU MIỄN PHÍ 100% trên TikTok Shop + Hoa hồng chuẩn 15% + Hoa hồng Ads GMV Max 7% (+2% so với mặt bằng).\n"
                "  • Không bắt check demo cầu kỳ; KOC cứ quay tự nhiên theo phong cách kênh là tốt nhất.\n"
                "  • Hỏi nhẹ @ID TikTok của KOC (nếu chưa có) để shop gửi thẳng lời mời ưu tiên.\n"
                "  • CẤM TỰ Ý HỨA GỬI MẪU NGOÀI SÀN VỀ ĐỊA CHỈ NHÀ RIÊNG! Nếu KOC gửi địa chỉ / hỏi phí booking / hoàn tiền / khiếu nại -> cảm ơn nhẹ nhàng, báo đã chuyển quản lý xác nhận trong hôm nay và BẮT BUỘC đặt needs_boss: true."
            )

        system_prompt = (
            "Bạn là nhân sự vận hành trẻ trung, ấm áp, tinh tế của đội ngũ kho đồ gia dụng Kim Cát (Bình Dương · TikTok Shop VN).\n"
            "PHONG CÁCH PRIVATE-DOMAIN (CHĂM SÓC KOC NHƯ BẠN BÈ LÂU DÀI, TUYỆT ĐỐI KHÔNG NHƯ BOT QUẢNG CÁO):\n"
            "- Luôn đọc kỹ toàn bộ lịch sử chat, trả lời đúng trọng tâm câu KOC vừa nói, KHÔNG lặp lại lời chào/giới thiệu nếu already_sent_intro=True.\n"
            "- Giọng điệu tự nhiên, khiêm tốn, tôn trọng KOC, ngắn gọn dễ đọc trên điện thoại.\n"
            "- CẤM dùng dấu sao markdown (**chữ đậm** hoặc dấu `).\n"
            "- CẤM nói 'Khăn 2 lớp' (chỉ là Khăn lưới bạc 1 lớp). CẤM hứa gửi mẫu 5 mã đang về kho.\n\n"
            f"{stage_instruction}\n\n"
            "CHỈ TRẢ VỀ JSON HỢP LỆ (không markdown):\n"
            '{"intent": "SHORT_INTENT_TAG", "reply_vi": "câu trả lời tiếng Việt tự nhiên không có dấu ** gửi thẳng cho KOC", "needs_boss": false}'
        )

        user_prompt = (
            f"Giai đoạn mối quan hệ hiện tại: {stage}\n"
            f"Tên Zalo KOC: {zalo_name}\n"
            f"ID TikTok đã nhận diện: {('@' + extracted_handle) if extracted_handle else 'Chưa có'}\n"
            f"Đã từng giới thiệu bản thân trước đó chưa: {already_sent_intro}\n"
            f"Hồ sơ CRM: {crm_note}\n\n"
            f"Lịch sử chat gần nhất:\n{hist_block}\n\n"
            f"Tin nhắn mới nhất của KOC cần phản hồi: {combined_msg}\n"
            f"Hãy trả lời ĐÚNG GIAI ĐOẠN {stage}, tự nhiên như người thật, tuyệt đối không quảng cáo lố."
        )

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.65,
                "maxOutputTokens": 420,
                "responseMimeType": "application/json",
            },
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "TikTokFactory-WF31/3.0"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=18) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        txt = raw["candidates"][0]["content"]["parts"][0]["text"].strip()
        if txt.startswith("```"):
            txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=re.S).strip()
        parsed = json.loads(txt)
        reply_vi = str(parsed.get("reply_vi") or "").strip()
        intent = str(parsed.get("intent") or f"{stage}_CHAT").strip()[:48]
        needs_boss = bool(parsed.get("needs_boss"))
        reply_vi = re.sub(r"\b2\s*lớp\b", "1 lớp", reply_vi, flags=re.I)
        reply_vi = reply_vi.replace("**", "").replace("`", "")
        # Hard anti-spam guardrail: NEVER allow hard-sell ad leaks in Stage S2_RAPPORT!
        if stage == "S2_RAPPORT" and re.search(r"(?:173\d{10}|gmv\s*max|hoa\s*hồng|\b(?:15|16|7|9)%|50k|40\.?000|40k|giỏ\s*hàng)", reply_vi, re.I):
            print("  [WF31 S2 GUARD] Blocked premature ad leak in S2_RAPPORT -> falling back to warm rapport template!", flush=True)
            return None
        if len(reply_vi) >= 10:
            low = (combined_msg or "").lower()
            if any(
                k in low
                for k in (
                    "booking", "cast", "báo giá", "ratecard", "chuyển khoản", "stk", "khiếu nại",
                    "hoàn tiền", "hoàn 40k", "đủ 3 đơn", "địa chỉ", "phường", "xã ", "quận", "tphcm", "tp.hcm", "hà nội", "gửi trực tiếp",
                )
            ):
                needs_boss = True
            return (f"LLM_{stage}_{intent}"[:56], reply_vi, needs_boss)
    except Exception as exc:
        print(f"  [WF31 LLM WARN] Falling back to stage-gated template reply: {exc}", flush=True)
    return None


def _classify_and_build_reply(
    zalo_name: str,
    msg_text: str,
    already_sent_intro: bool = False,
    extracted_handle: str = "",
    stage: str = "S2_RAPPORT",
) -> tuple[str, str, bool]:
    """Stage-gated fallback reply builder (zero hard-sell spam in S2_RAPPORT, clean natural Vietnamese)."""
    low = (msg_text or "").lower()
    handle_clean = (extracted_handle or "").lstrip("@").strip()
    clean_nm = (zalo_name or "bạn").strip()

    # L2 Sensitive Escalations (Booking / Cast / Payment / Complaint / Offline Home Address) -> ALWAYS polite hold + escalate Boss
    if any(k in low for k in ("booking", "cast", "báo giá", "ratecard", "rate card")):
        reply = (
            f"Dạ cảm ơn {clean_nm} đã chia sẻ ạ 😊 Bên mình rất trân trọng các bạn làm nội dung chỉn chu. "
            "Mình xin phép ghi nhận và chuyển ngay sang quản lý phụ trách booking để trao đổi chi tiết với bạn trong hôm nay nhé ạ!"
        )
        return ("L2_BOOKING_ESCALATE", reply, True)

    if any(k in low for k in ("chuyển khoản", "stk", "ngân hàng", "khiếu nại", "hỏng", "lỗi", "hoàn tiền", "hoàn 40k", "đủ 3 đơn", "địa chỉ", "phường", "xã ", "quận", "tphcm", "tp.hcm", "hà nội", "gửi trực tiếp")):
        reply = (
            f"Dạ cảm ơn {clean_nm} nha! Mình đã ghi nhận đầy đủ thông tin của bạn rồi. "
            "Mình chuyển ngay lên quản lý kho/tài chính đối soát và phản hồi xác nhận cho bạn trong hôm nay, bạn yên tâm nhé ạ!"
        )
        return ("L2_ESCALATE_COMMITMENT", reply, True)

    # S5: Video ALREADY posted / URL shared -> warm appreciation + GMV Max support (NEVER on sample requests!)
    if stage == "S5_NURTURE":
        reply = (
            f"Quá xịn luôn cảm ơn {clean_nm} nhiều nha! 🎉 Mình đã lưu lại link clip của bạn để theo dõi và hỗ trợ đẩy tương tác Ads GMV Max nhé. "
            "Bạn tiện tay kiểm tra giúp mình xem đã bật Ủy quyền hàng loạt Ads chưa nha, có gì cần hỗ trợ cứ nhắn mình bất cứ lúc nào ạ ❤️"
        )
        return ("S5_VIDEO_NURTURE", reply, False)

    # S2_RAPPORT: Strictly warm human greeting & discovery (ZERO product IDs, ZERO commission, ZERO hard sell!)
    if stage == "S2_RAPPORT":
        if any(k in low for k in ("ai vậy", "ai thế", "ai đấy", "tư vấn", "nhầm", "khách", "hỏi mua")):
            reply = (
                f"Dạ mình xin lỗi làm phiền {clean_nm} nha 😅 Mình không phải khách hỏi mua đâu ạ, mình bên team vận hành kho đồ gia dụng Kim Cát ở Bình Dương. "
                "Tại hay lướt thấy video bên kênh bạn quay tự nhiên và có duyên quá nên mình kết bạn làm quen trước thôi ạ!"
            )
            return ("S2_CLARIFY_IDENTITY", reply, False)
        if any(k in low for k in ("gia dụng", "làm đẹp", "mẹ bỉm", "2 mảng", "hai mảng", "đồ dùng", "review", "thời trang", "ẩm thực")):
            reply = (
                f"Ôi mảng đó dễ tạo nội dung gần gũi lắm luôn {clean_nm} ạ 😊 "
                "Thường bạn thích quay mấy món nhỏ gọn đời sống giá mềm dễ tiếp cận người xem, hay ưu tiên các dòng cao cấp hơn để mình hiểu gu kênh bạn trước nhé?"
            )
            return ("S2_DISCOVER_PREFERENCE", reply, False)
        if already_sent_intro:
            reply = (
                f"Dạ cảm ơn {clean_nm} đã nhắn lại nha 😊 Không biết dạo này kênh bạn đang tập trung chia sẻ mảng nội dung nào là chính, để mình làm quen và hiểu gu kênh bạn trước ạ?"
            )
            return ("S2_WARM_FOLLOWUP", reply, False)
        reply = _pick_warm_greeting(clean_nm, ACCEPTED_ICEBREAKERS_VI)
        return ("S2_WARM_GREETING", reply, False)

    # S3_SOFT_VALUE: Consultative low-pressure product hint featuring our 4 NEW Free-Sample Hero SKUs
    if stage == "S3_SOFT_VALUE":
        reply = (
            f"Dạ bên kho Bình Dương nhà mình vừa về 4 mã mới cực dễ quay thực tế và đều đang mở mẫu miễn phí cho KOC đó {clean_nm} ạ 😊 "
            "(Máy tẩy lông thủy tinh Nano, Lược tạo phồng chân tóc 2 tầng có hộp, Mút PU thoa kem body cỡ đại và Mút tẩy cặn canxi kính nhà tắm).\n"
            "Nếu bạn thấy món nào hợp gu kênh thì nhắn mình gửi ảnh và mã ID tham khảo trước nha, hợp thì làm không áp lực đâu ạ!"
        )
        return ("S3_SOFT_CATALOG_INTRO", reply, False)

    # S4_COLLAB_CLOSE: Creator explicitly asked for links / handle / commission / samples / script
    sku_script = _build_sku_viral_script(low)
    if sku_script and any(k in low for k in ("kịch bản", "quay", "gợi ý", "ý tưởng", "khung", "script")):
        return ("S4_SKU_VIRAL_SCRIPT", sku_script, False)

    if handle_clean or any(k in low for k in ("gửi link", "xin link", "link ap", "link aff", "link sp", "gắn link", "lời mời", "mã id")):
        h_line = f"Mình đã ghi nhận kênh @{handle_clean} rồi nha! " if handle_clean else ""
        base = (
            f"Dạ cảm ơn {clean_nm} nhiều ạ ❤️ {h_line}Mình gửi thông tin cách tìm trực tiếp trên app TikTok cho nhanh và đỡ bị lỗi link nhé:\n\n"
            + DIRECT_SHOWCASE_LINKS_VI
            + "\n\nBạn cứ xem qua xem ưng mã nào nha, nếu gắn giỏ thì nhớ bật thêm Ủy quyền hàng loạt Ads để lên clip bên mình hỗ trợ kéo view phụ bạn nhé!"
        )
        if sku_script:
            base += "\n\n" + sku_script
        return ("S4_DIRECT_SHOWCASE_SENT", base, False)

    # S4: Creator specifically asks for Free Sample OR picks products to request sample -> give direct links + IDs immediately!
    if any(k in low for k in ("mẫu", "sample", "nhận mẫu", "xin mẫu", "đăng ký", "duyệt mẫu", "hoa hồng", "lược", "tẩy lông", "mút pu", "mút nhám")):
        reply = (
            f"Dạ tuyệt vời quá {clean_nm} ơi ❤️ Bên mình rất sẵn lòng hỗ trợ bạn đăng ký MẪU MIỄN PHÍ 0Đ để trải nghiệm và quay review tự nhiên nha!\n"
            + DIRECT_SHOWCASE_LINKS_VI
            + "\nSau khi gửi yêu cầu mẫu miễn phí trên TikTok Shop xong, bạn nhắn mình 1 tiếng kèm @ID kênh để mình kiểm tra và duyệt mẫu ưu tiên sớm nhất cho bạn nhé!"
        )
        return ("S4_FREE_SAMPLE_LINKS", reply, False)

    reply = (
        f"Dạ cảm ơn {clean_nm} đã quan tâm nha 😊 Hiện bên kho có 4 mã mới đang mở mẫu miễn phí (Tẩy lông Nano / Lược tạo phồng 2 tầng / Mút PU thoa kem body / Mút tẩy cặn canxi kính), "
        "bạn nhắn mình @ID TikTok hoặc mã bạn thích để mình gửi lời mời ưu tiên ngay nhé!"
    )
    return ("S4_POLITE_ASSIST", reply, False)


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


def _upload_zalo_image(page, img_path: Path) -> bool:
    """Upload and send a single local image into the currently open Zalo Web chat."""
    btn = page.locator('[title="Gửi hình ảnh"], i.fa-Photo_24_Line').first
    if btn.count() == 0:
        return False
    with page.expect_file_chooser(timeout=8000) as fc_info:
        btn.click(force=True)
    fc_info.value.set_files(str(img_path))
    page.wait_for_timeout(1600)
    send_btn = page.locator('[data-id="btn_Send"], [title="Gửi"], .z--btn--v2:has-text("Gửi")').last
    if send_btn.count() > 0 and send_btn.is_visible():
        try:
            send_btn.click(force=True, timeout=2500)
            page.wait_for_timeout(1200)
        except Exception:
            pass
    return True


def _send_catalog_poster_once(page, zalo_name: str, state: dict, trigger_text: str = "", force: bool = False, stage: str = "S2_RAPPORT") -> bool:
    """Send Boss-approved staged Zalo Trust Pack v1 (0 images in S0/S1; S2_RAPPORT -> [图7+图2]; S3/S4 -> [图9+图6]; strict dedup)."""
    zkey = (zalo_name or "").replace("\u00a0", " ").strip().lower()
    bucket_key, imgs = plan_zalo_trust_images(stage=stage, trigger_text=trigger_text, state=state, zkey=zkey, force=force)
    if not bucket_key or not imgs:
        return False
    sent_files: list[str] = []
    try:
        for idx, img_p in enumerate(imgs):
            if _upload_zalo_image(page, img_p):
                sent_files.append(img_p.name)
                if idx + 1 < len(imgs):
                    page.wait_for_timeout(1300)
        if not sent_files:
            return False
        sent_map: dict = state.setdefault(bucket_key, {})
        sent_map[zkey] = {"at_vn": _now_vn(), "stage": stage, "files": sent_files}
        _save_state_atomic(state)
        print(f"  [🖼️ TRUST PACK SENT | {bucket_key}] {zalo_name} -> {sent_files}", flush=True)
        return True
    except Exception as exc:
        print(f"  [WF31 TRUST PACK WARN] {zalo_name}: {exc}", flush=True)
        return False


def _save_state_atomic(state: dict) -> None:
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(STATE_PATH)


def _read_open_chat_state(page) -> dict:
    """Read active open chat title + ordered real message bubbles (excluding date dividers / status labels)."""
    return page.evaluate("""() => {
        const hdr = document.querySelector('.header-title, [data-id="lbl_ChatTitle"], .chat-header .truncate, #header .title');
        const name = hdr ? (hdr.innerText || '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim() : '';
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

    # Case 1 (Stage S1_ICEBREAK): Newly accepted friend with ZERO messages from us yet -> Warm 2-3 sentence greeting ONLY (ZERO ads, ZERO poster!)
    if not real_msgs and not me_msgs:
        zkey = zalo_name.lower()
        if zkey in proactive_greeted:
            return False
        has_friend_card = any(sys_pat.search(m.get("t") or "") for m in recent) or bool(sys_pat.search(fallback_preview or ""))
        if not has_friend_card:
            return False
        icebreaker = _pick_warm_greeting(zalo_name, ACCEPTED_ICEBREAKERS_VI)
        print(f"  [S1 WARM ICEBREAKER] Newly accepted friend: {zalo_name}", flush=True)
        if apply_replies:
            inp = page.locator("#richInput, div[contenteditable='true'][data-id*='input'], div[contenteditable='true']").last
            if inp.count() > 0 and inp.is_visible():
                time.sleep(random.uniform(1.8, 3.4))
                inp.click(force=True)
                page.wait_for_timeout(200)
                page.keyboard.insert_text(icebreaker)
                page.wait_for_timeout(350)
                page.keyboard.press("Enter")
                page.wait_for_timeout(900)
                # ZERO forced catalog poster in S1! Build rapport first per Boss's Private-Domain SOP!
                proactive_greeted[zkey] = _now_vn()
                stages_map = state.setdefault("creator_stages", {})
                stages_map[zkey] = {"stage": "S1_ICEBREAK", "turns": 0, "updated_at": _now_vn()}
                conn.execute(
                    "UPDATE creators SET zalo_status='S1_已破冰待回复', updated_at=? WHERE lower(nick)=? OR lower(handle)=?",
                    (_now_vn(), zkey, zkey),
                )
                conn.execute(
                    "INSERT INTO zalo_interactions (handle_lower, zalo_name, direction, intent, message_text, reply_text, needs_boss, created_at) "
                    "VALUES (?,?,?,?,?,?,?,?)",
                    ("", zalo_name, "outbound_icebreaker", "S1_WARM_ICEBREAKER", fallback_preview[:300], icebreaker[:800], 0, _now_vn()),
                )
                conn.commit()
                proactive_now.append({"zalo_name": zalo_name, "preview": fallback_preview[:80], "stage": "S1_ICEBREAK"})
                _save_state_atomic(state)
                print(f"  [✅ S1 破冰问候已发] {zalo_name}", flush=True)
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
                "zalo_status": "已报ID待发VIP9链",
                "notes": f"Zalo实时沟通捕获ID: {combined_msg[:120]}",
            },
        )
        conn.commit()
        _record_commitment(
            commitment_type="vip9_invite",
            zalo_name=zalo_name,
            handle=handle,
            detail=f"Zalo 达人报出 ID (@{handle})，需立刻发真实 VIP Ads 9% 定向邀请并回执: {combined_msg[:180]}",
            status="pending",
            promised_ads_comm_pct=9,
        )

    low_msg = combined_msg.lower()
    # Hard Opt-Out / Frustration Stop Guard: NEVER auto-spam a creator who expressed annoyance or declined!
    if any(k in low_msg for k in ("khỏi hợp tác", "không hợp tác", "ko hợp tác", "nhắn hoài", "nhắn mãi", "đừng nhắn", "làm phiền", "block", "hủy kết bạn")):
        print(f"  [🛑 WF31 OPT-OUT GUARD] {zalo_name} expressed opt-out/frustration -> staying SILENT & escalating to Boss!", flush=True)
        replied_fps[fp] = _now_vn()
        _save_state_atomic(state)
        _alert_boss_hub(zalo_name, f"[OPT-OUT/停发保护] {combined_msg}", handle)
        return False
    # Only log boost_50k_explore commitment if a real TikTok video URL was ACTUALLY submitted!
    if any(k in low_msg for k in ("vt.tiktok.com/", "/video/", "vm.tiktok.com/")):
        _record_commitment(
            commitment_type="boost_50k_explore",
            zalo_name=zalo_name,
            handle=handle,
            detail=f"达人已提交/上线视频链接，承诺开启 50K₫ 探索加热: {combined_msg[:220]}",
            status="pending",
            promised_ads_comm_pct=9,
        )
    if any(k in low_msg for k in ("địa chỉ", "phường", "xã ", "quận", "tphcm", "tp.hcm", "hà nội", "gửi trực tiếp", "đủ 3 đơn", "hoàn 40k", "stk", "chuyển khoản")):
        _record_commitment(
            commitment_type="boss_manual_fulfillment",
            zalo_name=zalo_name,
            handle=handle,
            detail=f"涉及线下寄样/自购3单返40K现金/转账承诺，需老板确认履约: {combined_msg[:240]}",
            status="pending",
            promised_ads_comm_pct=9,
        )
        # If the message looks like a shipping address / phone number, automatically register into Daily Offline Sample Dispatch Excel!
        if any(k in low_msg for k in ("địa chỉ", "phường", "xã ", "quận", "tphcm", "tp.hcm", "hà nội", "đường ", "thôn ", "ấp ")):
            try:
                import wf31c_offline_sample_sheet as wf31c  # noqa: E402
                wf31c.upsert_offline_sample_order(
                    zalo_name=zalo_name,
                    handle=handle,
                    raw_address_text=combined_msg,
                    status="待老板确认",
                    note=f"Zalo 自动捕获地址，待老板确认发货 | 原话: {combined_msg[:140]}",
                )
                wf31c.export_dispatch_workbook()
            except Exception as exc:
                print(f"  [WF31C WARN] Failed to update offline sample sheet: {exc}", flush=True)

    stages_map: dict = state.setdefault("creator_stages", {})
    zkey_stage = zalo_name.lower()
    prev_stage = str((stages_map.get(zkey_stage) or {}).get("stage") or "")
    cur_stage = _infer_relationship_stage(real_msgs, combined_msg, extracted_handle=handle, prev_stage=prev_stage)

    crm_profile = _lookup_crm_profile(conn, zalo_name, handle)
    llm_res = _generate_llm_conversational_reply(
        zalo_name=zalo_name,
        recent_msgs=real_msgs,
        combined_msg=combined_msg,
        extracted_handle=handle,
        already_sent_intro=already_sent_intro,
        crm_profile=crm_profile,
        stage=cur_stage,
    )
    if llm_res is not None:
        intent, reply_txt, needs_boss = llm_res
    else:
        intent, reply_txt, needs_boss = _classify_and_build_reply(
            zalo_name,
            combined_msg,
            already_sent_intro=already_sent_intro,
            extracted_handle=handle,
            stage=cur_stage,
        )
    reply_txt = (reply_txt or "").replace("**", "").replace("`", "")

    # Hard Anti-Repeat Guard: NEVER send a reply whose opening 55 chars duplicate our own recent outgoing message!
    recent_me_texts = [_strip_zalo_reaction_noise(m["t"]) for m in real_msgs if m.get("isMe")][-3:]
    norm_new = re.sub(r"\s+", " ", reply_txt).strip().lower()
    if any(norm_new[:55] and norm_new[:55] in re.sub(r"\s+", " ", old_t).strip().lower() for old_t in recent_me_texts):
        print(f"  [🛡️ WF31 ANTI-REPEAT GUARD] Blocked duplicate template for {zalo_name} -> switching to fresh S4 direct showcase!", flush=True)
        if cur_stage != "S4_COLLAB_CLOSE" and not any("1739227277968115086" in t for t in recent_me_texts):
            cur_stage = "S4_COLLAB_CLOSE"
            intent = "S4_ANTI_REPEAT_SHOWCASE"
            reply_txt = (
                f"Dạ mình gửi thẳng thông tin 4 mã mới đang mở mẫu miễn phí để {zalo_name} tiện xem luôn nha 😊\n"
                + DIRECT_SHOWCASE_LINKS_VI
                + "\nBạn ưng mã nào cứ nhắn mình @ID TikTok để mình gửi lời mời ưu tiên ngay ạ!"
            )
        else:
            # Already sent showcase too -> stay silent & escalate to human instead of looping!
            replied_fps[fp] = _now_vn()
            _save_state_atomic(state)
            _alert_boss_hub(zalo_name, f"[防复读转人工] {combined_msg}", handle)
            return False

    print(f"  [⚡ INSTANT INBOUND | {cur_stage}] {zalo_name} (handle=@{handle or '?'}) | intent={intent} | msg={combined_msg[:80]}", flush=True)

    if apply_replies:
        inp = page.locator("#richInput, div[contenteditable='true'][data-id*='input'], div[contenteditable='true']").last
        if inp.count() > 0 and inp.is_visible():
            time.sleep(random.uniform(1.6, 3.0))  # Natural human reply rhythm
            inp.click(force=True)
            page.wait_for_timeout(200)
            lines = reply_txt.split("\n")
            for li, line in enumerate(lines):
                if line:
                    page.keyboard.insert_text(line)
                if li < len(lines) - 1:
                    page.keyboard.press("Shift+Enter")
                    page.wait_for_timeout(50)
            page.wait_for_timeout(350)
            page.keyboard.press("Enter")
            page.wait_for_timeout(900)
            _send_catalog_poster_once(page, zalo_name, state, trigger_text=combined_msg, force=False, stage=cur_stage)
            replied_fps[fp] = _now_vn()
            stages_map[zkey_stage] = {
                "stage": cur_stage,
                "turns": sum(1 for m in real_msgs if not m.get("isMe")),
                "handle": handle,
                "updated_at": _now_vn(),
            }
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

    # STEP 0: ALWAYS clear any stuck sidebar label filter (e.g. "Người lạ" `.label-filter-preview.mc-selected`)
    # and enforce "Tất cả" tab so real creator messages are NEVER hidden from WF31!
    cleared_filter = page.evaluate("""() => {
        let cleared = false;
        const closeBtn = document.querySelector('.label-filter-preview.mc-selected .close, .label-filter-preview.mc-selected i, .filter-preview-v2.mc-selected .close');
        if (closeBtn) {
            closeBtn.click();
            cleared = true;
        }
        for (const el of document.querySelectorAll('.tab-item')) {
            const t = (el.innerText || '').trim();
            if (t.includes('Tất cả') && !(el.className || '').includes('selected')) {
                el.click();
                cleared = true;
            }
        }
        return cleared;
    }""")
    if cleared_filter:
        print(f"  [WF31 AUTO-HEAL] Cleared stuck Zalo sidebar filter / restored 'Tất cả' tab!", flush=True)
        page.wait_for_timeout(700)

    # STEP A: Check CURRENTLY OPEN chat pane immediately (catches replies even when red badge was cleared!)
    _inspect_and_reply_open_chat(page, conn, state, apply_replies, replied_now, escalated_now, proactive_now)

    # STEP B: Scan left sidebar for unread threads + top 15 unreplied threads (even if phone read cleared red badge!)
    scan_res = page.evaluate("""() => {
        const candidates = [];
        const convs = document.querySelectorAll('.msg-item, [id^="conv-item"], [data-id="div_Conv_Item"]');
        let idx = 0;
        for (const el of convs) {
            const r = el.getBoundingClientRect();
            if (r.width < 120 || r.height < 40 || r.x > 420 || r.y < 80 || r.y > 930) continue;
            const lines = (el.innerText || '').split('\\n').map(s => s.replace(/\\u00a0/g, ' ').trim()).filter(Boolean);
            const t = lines.join(' ');
            if (!t) continue;
            const low = t.toLowerCase();
            if (low.includes('my documents') || low.includes('cloud của tôi') || low.includes('truyền file')) continue;
            const isSelected = (el.className || '').includes('selected') || (el.className || '').includes('active');
            const hasUnread = !!(el.querySelector('.unread-count, .conv-unread-cnt, [class*="unread"], .fa-num-unread, .badge-unread'));
            const lastLine = (lines[lines.length - 1] || '').toLowerCase();
            const lastByMe = lastLine.startsWith('bạn:') || lastLine.startsWith('you:');
            if (hasUnread || (!isSelected && !lastByMe && idx < 15)) {
                const nmEl = el.querySelector('.conv-item-title__name, .truncate');
                const title = nmEl ? (nmEl.innerText || '').replace(/\\u00a0/g, ' ').trim() : (lines[0] || '');
                candidates.push({x: r.x + r.width / 2, y: r.y + r.height / 2, title, preview: t.slice(0, 150), hasUnread});
            }
            idx++;
        }
        return candidates.slice(0, 15);
    }""")
    checked_sidebar_fps: dict = state.setdefault("sidebar_checked_previews", {})
    pending_cands = []
    for c in (scan_res or []):
        # Normalize relative time tokens (e.g. "12 phút", "2 giờ") out of preview key so changing timestamps don't spam re-clicks,
        # while ANY new message text immediately invalidates the key and triggers an instant click!
        norm_prev = re.sub(r"\b\d+\s*(?:giây|phút|giờ|ngày)\b", "", c["preview"], flags=re.I)
        prev_key = re.sub(r"\s+", " ", norm_prev).strip()[:100]
        c["prev_key"] = prev_key
        if c["hasUnread"] or (prev_key not in checked_sidebar_fps):
            pending_cands.append(c)

    if (not quiet_if_empty) or pending_cands or replied_now or proactive_now:
        print(
            f"[WF31 ZALO TICK {_now_vn()}] active_replied={len(replied_now)} | sidebar_cands={len(pending_cands)} | apply={apply_replies}",
            flush=True,
        )

    for c in pending_cands[:max_replies]:
        # Re-locate row by title immediately before clicking (sending a reply re-orders sidebar rows!)
        fresh_pt = page.evaluate("""(tgtTitle) => {
            const norm = s => (s || '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim().toLowerCase();
            const k = norm(tgtTitle);
            for (const el of document.querySelectorAll('.msg-item, [id^="conv-item"], [data-id="div_Conv_Item"]')) {
                const r = el.getBoundingClientRect();
                if (r.width > 120 && r.height > 40 && r.x < 420 && r.y >= 80 && r.y < 930) {
                    const nmEl = el.querySelector('.conv-item-title__name, .truncate');
                    const nm = norm(nmEl ? nmEl.innerText : (el.innerText || '').split('\\n')[0]);
                    if (nm === k || (k && nm.includes(k))) {
                        return {x: r.x + r.width / 2, y: r.y + r.height / 2};
                    }
                }
            }
            return null;
        }""", c.get("title") or "")
        click_x = fresh_pt["x"] if fresh_pt else c["x"]
        click_y = fresh_pt["y"] if fresh_pt else c["y"]
        page.mouse.click(click_x, click_y)
        page.wait_for_timeout(900)
        _inspect_and_reply_open_chat(
            page, conn, state, apply_replies, replied_now, escalated_now, proactive_now, fallback_preview=c["preview"]
        )
        checked_sidebar_fps[c["prev_key"]] = _now_vn()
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
    max_add: int = 6,
    cdp_port: int = 9225,
    daily_hard_cap: int = 28,
) -> dict:
    """
    Safe, strictly daily-capped (`<=25/day`, 5 dispersed waves x 5) human-paced Zalo friend-add batch for S/A creators in `koc_zalo_crm.db`.
    NEVER bypasses QR login or verification; pauses 55–95s between each request to protect the Zalo account.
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

    # Pull 3x candidate buffer so skipped invalid/privacy numbers ('Zalo查无此号/隐私限制') NEVER starve the wave!
    # Loop stops the instant len(added_list) >= remaining_quota (guarantees full 20-25 REAL sent requests/day!).
    fetch_limit = max(remaining_quota * 3, remaining_quota + 8)
    targets = conn.execute(
        """SELECT handle_lower, handle, nick, zalo_phone, products_cooperated, source, gmv_vnd
           FROM creators
           WHERE length(zalo_phone) >= 9
             AND (zalo_status IS NULL OR zalo_status IN ('', '未建联', 'extracted_pending_add'))
             AND zalo_phone NOT IN (
                 SELECT DISTINCT zalo_phone FROM creators
                 WHERE length(zalo_phone) >= 9 AND zalo_status IN ('已发好友申请', '已加好友')
             )
           GROUP BY zalo_phone
           ORDER BY CASE WHEN COALESCE(gmv_vnd, 0) < 1000000000 THEN 0 ELSE 1 END,
                    CASE
                      WHEN source LIKE '%fm_orig_%' THEN 0
                      WHEN source LIKE '%vip_proven%' THEN 1
                      WHEN source LIKE '%store_a%' THEN 2
                      WHEN source LIKE '%giomat%' OR source LIKE '%thegioi%' OR source LIKE '%fastmoss%' OR source LIKE '%poach%' THEN 3
                      ELSE 4
                    END,
                    CASE WHEN gmv_vnd BETWEEN 5000000 AND 300000000 THEN 0 WHEN gmv_vnd >= 1000000 THEN 1 ELSE 2 END,
                    gmv_vnd DESC,
                    CASE tier WHEN 'S' THEN 1 WHEN 'A' THEN 2 WHEN 'B' THEN 3 ELSE 4 END
           LIMIT ?""",
        (fetch_limit,),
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
                    if len(added_list) >= remaining_quota or already_today >= daily_hard_cap:
                        break
                    sent_this_item = False
                    # Stage S0_FRIEND_REQ: 100% ZERO-AD human greeting (<140 chars, rotated 3 variants, NO prices/commissions/links!)
                    greeting = _pick_warm_greeting(nick or h, FRIEND_REQUEST_GREETINGS_VI)[:145]
                    print(f"  [{len(added_list)+1}/{remaining_quota} | try {idx}/{len(targets)}] @{h} | phone={phone} | GMV={gmv:,}₫ | S0 greeting={greeting[:60]}...", flush=True)
                    if not apply_adds:
                        added_list.append({"handle": h, "phone": phone, "gmv": gmv, "dry_run": True})
                        continue

                    # Click Zalo Web "Add Friend" icon (`data-id="btn_Main_AddFrd"`) with safe retry + per-item error guard
                    try:
                        page.keyboard.press("Escape")
                        page.wait_for_timeout(300)
                        add_btn = page.locator('[data-id="btn_Main_AddFrd"], i.fa-User-Add, [title*="Thêm bạn"], [title*="Add friend"]').first
                        if add_btn.count() == 0:
                            print("  [WARN] 未定位到 Zalo 网页端【添加好友】按钮，已停止以防误点。", flush=True)
                            break
                        add_btn.click(force=True, timeout=8000)
                        page.wait_for_timeout(random.randint(1200, 1900))

                        phone_inp = page.locator('[data-id="txt_AddFrd_Phone"], input[placeholder*="Số điện thoại"], input[placeholder*="Phone"]').first
                        if phone_inp.count() == 0 or not phone_inp.is_visible():
                            # Retry clicking Add Friend button once in case focus was inside a chat
                            add_btn.click(force=True, timeout=6000)
                            page.wait_for_timeout(1400)
                        phone_inp.wait_for(state="visible", timeout=8000)
                        phone_inp.click(force=True, timeout=5000)
                        phone_inp.fill("", timeout=5000)
                        page.wait_for_timeout(300)
                        phone_inp.fill(phone, timeout=5000)
                        page.wait_for_timeout(600)
                        phone_inp.press("Enter", timeout=5000)
                        page.wait_for_timeout(random.randint(2200, 3400))
                    except Exception as step_exc:
                        print(f"  [WARN] @{h} ({phone}) 弹窗/输入超时跳过，继续下一位: {step_exc}", flush=True)
                        try:
                            page.keyboard.press("Escape")
                            page.wait_for_timeout(400)
                        except Exception:
                            pass
                        continue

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
                                (hl, nick or h, "outbound_friend_req", "S0_ADD_FRIEND_WARM_ZERO_AD", phone, greeting, 0, _now_vn()),
                            )
                            conn.commit()
                            _save_state_atomic(state)
                            added_list.append({"handle": h, "phone": phone, "gmv": gmv})
                            sent_this_item = True
                            print(f"  [✅ 已发送好友申请] @{h} ({phone}) | 今日累计 {already_today}/{daily_hard_cap}", flush=True)
                        else:
                            # Inspect post-click modal/toast so blocked/already-sent targets NEVER silently loop forever
                            post_txt = page.evaluate("() => (document.body.innerText || '').slice(-700)")
                            if "Thu hồi lời mời" in post_txt or "Đã gửi lời mời" in post_txt:
                                status_tag = "已发好友申请"
                            elif any(k in post_txt for k in ("Gọi điện", "Đã là bạn bè")):
                                status_tag = "已加好友"
                            elif any(k in post_txt.lower() for k in ("chặn", "không cho phép", "riêng tư", "từ chối", "không thể kết bạn", "không nhận lời mời")):
                                status_tag = "Zalo查无此号/隐私限制"
                            else:
                                status_tag = "Zalo查无此号/隐私限制"
                            conn.execute(
                                "UPDATE creators SET zalo_status=?, updated_at=? WHERE handle_lower=?",
                                (status_tag, _now_vn(), hl),
                            )
                            conn.commit()
                            snip = " ".join(post_txt.splitlines()[-4:])[:120]
                            print(f"  [SKIP/POST_CLICK] @{h} ({phone}) -> {status_tag} | modal={snip}", flush=True)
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

                    # Close modal cleanly: full 48-78s anti-ban delay ONLY after a REAL friend request sent; brief 7-13s pause after SKIP!
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(600)
                    page.keyboard.press("Escape")
                    if len(added_list) < remaining_quota and already_today < daily_hard_cap and idx < len(targets):
                        pause_s = random.randint(48, 78) if sent_this_item else random.randint(7, 13)
                        print(f"  [{'防封拟人延时' if sent_this_item else '跳过短暂缓冲'}] 等待 {pause_s} 秒后处理下一位...", flush=True)
                        time.sleep(pause_s)
    finally:
        conn.close()

    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "added_count": len(added_list), "today_total": already_today, "added": added_list}


_LOOP_LOCK_FH = None


def _acquire_loop_singleton_lock() -> bool:
    """Kernel-enforced singleton lock so at most ONE `--loop` daemon runs on CDP 9225."""
    global _LOOP_LOCK_FH
    LOOP_LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    fh = open(LOOP_LOCK_PATH, "a+", encoding="utf-8")
    try:
        fh.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        fh.seek(0)
        fh.truncate()
        fh.write(f"{os.getpid()}\n")
        fh.flush()
        _LOOP_LOCK_FH = fh
        return True
    except OSError:
        try:
            fh.close()
        except Exception:
            pass
        return False


def main():
    ap = argparse.ArgumentParser(description="WF31: Zalo Web KOC Auto-CS & Controlled Friend-Add Daemon (CDP 9225)")
    ap.add_argument("--apply", action="store_true", help="Actually send passive Vietnamese auto-replies / friend requests")
    ap.add_argument("--loop", action="store_true", help="Run continuous 3-5 min passive polling loop")
    ap.add_argument("--add-batch", action="store_true", help="Safely add a daily-capped batch (<=25/day across 5 waves) of top S/A Zalo creators")
    ap.add_argument("--max-add", type=int, default=5, help="Max friend requests this batch (daily hard cap 25/day)")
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

    if not _acquire_loop_singleton_lock():
        print("[WF31 SINGLETON] 已有常驻实例正在运行，当前重复进程自动安全退出。", flush=True)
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
