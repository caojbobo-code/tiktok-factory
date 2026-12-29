#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Góc Nhà Của Nàng (C店) — 0-Token 15-Second Zalo Instant-Reply Daemon (Chrome 9225).

Boss Directive (`2026-12-24 12:39 CST`):
  "需要的你可以挂个秒回的 这样达人的体验度会更高"

What this lightweight 0-Token local daemon does on Chrome 9225 ONLY (ZERO touch on Hubstudio / B店 / Ads!):
  1. Every ~15s checks Zalo Web (`chat.zalo.me`) for ANY unread or newly replied creator chat:
     - Case A (Picked product numbers 1-6 or product keywords like 'lược', 'đá tẩy lông', 'cọ khe', 'cả 6', 'tất cả'):
       Instantly sends ONLY the exact matching C店 TikTok Shop cooperation link(s) + Product ID(s) so they
       can apply directly for 0₫ free samples for Boss's manual approval!
     - Case B (Sent their TikTok `@ID` or confirmed 'đã gửi yêu cầu' / 'đã đăng ký' / 'bấm rồi'):
       Instantly replies warmly confirming Boss will review & approve today, and records their `@ID` in
       `config/gncn_zalo_vip_requests.json`.
     - Case C (Asked FAQ: 'shop mới à', 'miễn phí thật không', 'phí ship', 'mấy clip'):
       Instantly answers naturally in warm Vietnamese (Binh Duong big warehouse, 0₫ free sample on TikTok Shop,
       combine 2-6 SKUs in 1 package, 15% + 7% Ads).
     - Case D (Pure polite 'cảm ơn', 'ok', 'dạ', emoji/thumbs-up after we already replied):
       Does NOT loop or spam! Marks seen cleanly.
  2. Every 5 minutes checks newly accepted friends (`Bạn mới` / top chats without `"Góc Nhà Của Nàng"`) and
     automatically sends them C店's warm 6-SKU 0₫ free-sample intro menu!
"""
from __future__ import annotations

import json
import os
import random
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "workflows"))
import gncn_zalo_friends_c_push as zpush  # noqa: E402
import wf31_zalo_web_koc_cs as wf31  # noqa: E402
try:
    import rsi_telemetry as rsi  # noqa: E402
except Exception:
    rsi = None  # type: ignore

VN_TZ = timezone(timedelta(hours=7))
LOCK_PATH = ROOT / "config" / "gncn_zalo_instant_reply.lock"
VIP_LOG_PATH = ROOT / "config" / "gncn_zalo_vip_requests.json"
STATE_PATH = ROOT / "config" / "gncn_zalo_instant_reply_state.json"

POLITE_ONLY_RE = re.compile(
    r"^(ok+|oke+|okie+|dạ+|da+|vâng\s+an|vang\s+an|dạ\s+an|da\s+an|vâng|vang|được|duoc|đc|dc|rồi|roi|ạ|a|nha+|nhé|nhe|shop|ơi|oi|cảm ơn.*|cam on.*|thank.*|tks|ty|👍|❤️|❤|🙏|😊|🌸|✨|🥰|\s|\.|!|,)+$",
    re.IGNORECASE,
)

# Hard opt-out / refusal guard (ORD_20261226_002): NEVER reply or re-contact creators who refuse or ask to stop!
OPT_OUT_RE = re.compile(
    r"(không\s+có\s+nhu\s+cầu|khong\s+co\s+nhu\s+cau|ko\s+có\s+nhu\s+cầu|k\s+có\s+nhu\s+cầu|"
    r"không\s+hợp\s+tác|khong\s+hop\s+tac|ko\s+hợp\s+tác|k\s+hợp\s+tác|"
    r"không\s+nhận\s+mẫu|khong\s+nhan\s+mau|ko\s+nhận\s+mẫu|k\s+nhận\s+mẫu|"
    r"không\s+thể\s+nhận|khong\s+the\s+nhan|ko\s+thể\s+nhận|k\s+thể\s+nhận|k\s+the\s+nhan|"
    r"không\s+nhận\s+đc|khong\s+nhan\s+dc|ko\s+nhận\s+đc|k\s+nhận\s+đc|không\s+nhận\s+được|k\s+nhận\s+được|"
    r"không\s+phù\s+hợp|khong\s+phu\s+hop|ko\s+phù\s+hợp|k\s+phù\s+hợp|chưa\s+phù\s+hợp|"
    r"không\s+làm|khong\s+lam|ko\s+làm|k\s+làm\s+đâu|không\s+quan\s+tâm|khong\s+quan\s+tam|ko\s+quan\s+tâm|"
    r"đừng\s+nhắn|dung\s+nhan|ngừng\s+nhắn|ngung\s+nhan|đừng\s+gửi|dung\s+gui|"
    r"làm\s+phiền|lam\s+phien|bỏ\s+qua\s+nha|hủy\s+nhận\s+tin|\bstop\b|\bunsubscribe\b)",
    re.IGNORECASE,
)

SIDEBAR_TIME_RE = re.compile(
    r"\b(?:\d+\s*(?:giây|phút|phut|giờ|gio|ngày|ngay|tuần|tuan|mins?|hrs?|hours?|days?|secs?)|vài giây|vai giay|just now|hôm qua|hom qua|yesterday|\d{1,2}:\d{2})\b",
    re.IGNORECASE,
)


def _normalize_sidebar_fp(cname: str, rest: str) -> str:
    """Strip volatile Zalo relative timestamps ('15 phút', '2 giờ', '18:41') so sidebar previews don't re-trigger 64x."""
    s = (rest or "").replace("\u00a0", " ")
    s = SIDEBAR_TIME_RE.sub("", s)
    s = re.sub(r"\s+", " ", s).strip()
    return f"{cname}|{s[:80]}"


def _acquire_single_instance() -> bool:
    if LOCK_PATH.exists():
        try:
            old = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
            pid = int(old.get("pid") or 0)
            if pid > 0 and pid != os.getpid():
                # Check if PID still alive on Windows
                out = os.popen(f'tasklist /FI "PID eq {pid}"').read()
                if str(pid) in out:
                    return False
        except Exception:
            pass
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    LOCK_PATH.write_text(json.dumps({"pid": os.getpid(), "started_at": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")}), encoding="utf-8")
    return True


def _record_vip(name: str, text: str, handles: list[str]) -> None:
    data = []
    if VIP_LOG_PATH.exists():
        try:
            data = json.loads(VIP_LOG_PATH.read_text(encoding="utf-8"))
        except Exception:
            data = []
    data.append({
        "name": name,
        "handles": handles,
        "msg": text[:200],
        "ts_vn": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7"),
    })
    VIP_LOG_PATH.write_text(json.dumps(data[-200:], ensure_ascii=False, indent=2), encoding="utf-8")


def _save_state(st: dict) -> None:
    st["updated_at_vn"] = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")
    st["pid"] = os.getpid()
    STATE_PATH.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")


def is_zalo_me_class(class_str: str) -> bool:
    """Exact token check for Zalo outgoing bubbles. NEVER match substring 'me' inside 'message-frame'!"""
    tokens = set(re.split(r"\s+", (class_str or "").strip().lower()))
    return bool(tokens & {"me", "self", "is-me", "chat-item--me"})


def _clean_zalo_bubble_text(raw: str) -> str:
    s = (raw or "").replace("\u00a0", " ")
    # Strip Zalo reaction tooltip strip & trailing HH:MM timestamp
    s = re.sub(r"/-strong\s*/-heart.*", "", s)
    s = re.sub(r"\b\d{1,2}:\d{2}\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _classify_and_build_reply(cname: str, last_in: str, ledger: dict) -> tuple[str, str, list[int]]:
    """Returns (action_type, reply_text, matched_nums)."""
    opt_outs = ledger.get("opt_out_creators") or {}
    if cname in opt_outs:
        return "opt_out_silent", "", []
    clean = _clean_zalo_bubble_text(last_in)
    low = clean.lower()
    if not clean or POLITE_ONLY_RE.match(clean):
        return "ignore_polite", "", []
    if OPT_OUT_RE.search(clean):
        ledger.setdefault("opt_out_creators", {})[cname] = {
            "reason_snippet": clean[:120],
            "ts_vn": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7"),
        }
        return "opt_out_silent", "", []

    # 1) Check if creator selected specific product numbers or product names!
    nums = zpush.detect_requested_nums(clean)
    prev_sent = ledger.get("matched_links_sent", {}).get(cname) or {}
    already_nums = set(prev_sent.get("nums") or [])
    new_nums = [n for n in nums if n not in already_nums]
    if new_nums:
        return "matched_links", zpush.build_matched_links_vi(new_nums), new_nums

    # 2) Check if creator sent their @TikTok ID (with '@', standalone single-token handle like 'danghang30997', or 'Dạ em gửi nhé piggyshop_05') or confirmed they applied for sample!
    handles = re.findall(r"@([a-zA-Z0-9._]{3,30})", clean)
    if not handles and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9._]{3,29}", clean):
        tl = clean.lower()
        if (re.search(r"\d", tl) or "_" in tl or "." in tl) and tl not in {"tiktok", "http", "https", "www", "zalo", "shop"}:
            handles.append(clean)
    if not handles and any(k in low for k in ("em gửi", "e gửi", "em gui", "e gui", "mình gửi", "minh gui", "gửi shop", "gui shop", "gửi nhé", "gui nhe", "id ", "kênh", "kenh", "nick", "acc")):
        bare_tokens = re.findall(r"\b([a-zA-Z][a-zA-Z0-9._]{2,29})\b", clean)
        for tok in bare_tokens:
            tl = tok.lower()
            if ("_" in tl or re.search(r"\d", tl)) and tl not in {"tiktok", "http", "https", "www", "zalo", "shop", "0d", "15", "7"} and not tl.startswith(("http", "www.")):
                handles.append(tok)
        if not handles and any(k in low for k in ("id tiktok", "id kênh", "id kenh", "id của", "id cua", "nick tiktok", "kênh tiktok")):
            m_id = re.search(r"(?:là|la|:)\s*@?([a-zA-Z][a-zA-Z0-9._]{3,29})\b", clean, re.IGNORECASE)
            if m_id and m_id.group(1).lower() not in {"tiktok", "http", "https", "www", "zalo", "shop"}:
                handles.append(m_id.group(1))
    applied = any(k in low for k in (
        "đã gửi", "da gui", "gửi yc", "gui yc", "gửi yêu cầu", "gui yeu cau",
        "shop duyệt", "shop duyet", "duyệt giúp", "duyet giup", "duyệt ạ", "duyet a",
        "đăng ký rồi", "dang ky roi", "bấm rồi", "bam roi", "yêu cầu rồi", "yeu cau roi",
        "id tiktok", "id kênh", "id kenh", "id của em", "id cua em",
        "id của e", "id em", "id của mình", "id cua minh", "id mình", "id minh",
        "kênh em", "kenh em", "kênh mình", "kenh minh", "tiktok.com/@",
    ))
    if handles or applied:
        _record_vip(cname, clean, handles)
        msg = (
            "Dạ em đã nhận được thông tin của mình rồi ạ ❤️ "
            "Để bên em báo quản lý vào TikTok Shop duyệt mẫu miễn phí 0Đ và đóng gói gửi nhanh từ kho Bình Dương ngay cho chị nha! "
            "Khi nào nhận được hàng chị quay clip xinh xỉu gắn giỏ hàng giúp shop nhé ✨"
        )
        return "confirm_review", msg, []

    # 2a-1) Zalo Contact Card bubble ('Thuỳ Dương 0796807453 Nhắn Tin') or phone contact share
    if re.search(r"\b(?:\+?84|0)(?:3|5|7|8|9)\d{8}\b", clean) and any(
        k in low for k in ("nhắn tin", "nhan tin", "gọi điện", "goi dien", "sđt", "sdt", "zalo", "liên hệ", "lien he")
    ):
        _record_vip(cname, clean, [])
        msg = (
            "Dạ em đã nhận được danh thiếp / thông tin liên hệ của chị rồi ạ ❤️ "
            "Để bên em gửi đúng link và duyệt mẫu miễn phí 0Đ giao nhanh từ kho Bình Dương, "
            "chị nhắn thêm giúp em @ID kênh TikTok hoặc mã số 1–6 chị ưng nha ✨"
        )
        return "confirm_review", msg, []

    # 2a-2) Short delivery/screenshot confirmation ('Dạ đây ạ', 'đây ạ', 'em gửi ạ', 'gửi shop ạ')
    if re.fullmatch(
        r"(?:dạ|da|vâng|vang|em|e|mình|minh|chị|chi|shop)?\s*(?:em|e|mình|minh|chị|chi)?\s*(?:gửi|gui)?\s*(?:đây|day|nè|ne|nha|nhé|nhe|ạ|a)(?:\s+(?:shop|nha|nhé|nhe|ạ|a|chị|chi|em|e))*[.!,\s❤️❤🌸✨🙏😊🥰]*",
        low,
    ) and any(k in low for k in ("đây", "day", "gửi", "gui", "nè", "ne")):
        _record_vip(cname, clean, [])
        msg = (
            "Dạ em đã nhận được thông tin của mình rồi ạ ❤️ "
            "Nếu chị vừa gửi ảnh kênh hoặc ảnh đã bấm yêu cầu mẫu, chị nhắn thêm giúp em @ID kênh TikTok (dạng chữ) "
            "hoặc mã số 1–6 chị ưng để quản lý bên em vào TikTok Shop duyệt mẫu miễn phí 0Đ nhanh nhất trong ngày cho chị nha ✨"
        )
        return "confirm_review", msg, []

    # 2b-0) Creator asks whether messages are automated/bot ('nhắn như tin nhắn tự động', 'tin nhắn tự động', 'trả lời tự động')
    if any(k in low for k in (
        "tin nhắn tự động", "tin nhan tu dong", "nhắn tự động", "nhan tu dong",
        "trả lời tự động", "tra loi tu dong", "như bot", "nhu bot", "auto reply", "trả lời auto",
    )):
        msg = (
            "Dạ em Huy bên team kho Bình Dương đang trực tiếp nhắn với chị đây ạ 😊 "
            "Lúc nãy em có copy sẵn mẫu danh sách 6 sản phẩm gửi cho nhanh thôi ạ! "
            "Chị đang cần tìm sản phẩm nào hay gặp khó gì khi xin mẫu, cứ nhắn thẳng cho em ở đây em hỗ trợ riêng ngay nha ❤️"
        )
        return "faq_reply", msg, []

    # 2b) Creator asks to confirm our shop identity (e.g. 'Cửa hàng của shop đây phai k ạ', 'Này phải của shop mình k ạ')
    if any(k in low for k in (
        "cửa hàng của shop", "cua hang cua shop", "shop đây phải", "shop day phai", "shop đây phai",
        "đúng shop", "dung shop", "phải shop", "phai shop", "shop này phải", "shop nay phai",
        "phải của shop", "phai cua shop", "của shop mình", "cua shop minh",
        "shop mình đây", "shop minh day", "kênh của shop", "kenh cua shop",
    )):
        links_block = "" if already_nums else ("\n\n" + zpush.build_matched_links_vi([1, 2, 3, 4, 5, 6]))
        msg = (
            "Dạ đúng rồi chị ơi ❤️ Góc Nhà Của Nàng là chi nhánh kho tổng bên em tại Bình Dương ạ! "
            "Chị cứ bấm trực tiếp Yêu cầu mẫu miễn phí 0Đ trên TikTok Shop (gộp 2–6 mã gửi chung 1 kiện được luôn), bên em vào duyệt nhanh trong ngày cho mình nha ✨"
            + links_block
        )
        return ("matched_links" if not already_nums else "faq_reply"), msg, ([] if already_nums else [1, 2, 3, 4, 5, 6])

    # 3) Off-platform / external sample shipping inquiry ('đi đơn ngoài', 'ship ngoài', 'gửi ngoài')
    if any(k in low for k in ("đơn ngoài", "don ngoai", "đi ngoài", "di ngoai", "ship ngoài", "ship ngoai", "gửi ngoài", "gui ngoai")):
        links_block = "" if already_nums else ("\n\n" + zpush.build_matched_links_vi([1, 2, 3, 4, 5, 6]))
        msg = (
            "Dạ để đảm bảo nhận mẫu MIỄN PHÍ 0Đ (không mất tiền hàng & phí ship) và tự động cộng hoa hồng cao 15% + 7% Ads trên hệ thống, bên mình ưu tiên duyệt mẫu trực tiếp qua TikTok Shop ạ 🌸\n"
            "• Bạn chỉ cần bấm Yêu cầu mẫu miễn phí ở link bên dưới (gộp 2–6 mã gửi chung 1 kiện được luôn), quản lý bên mình duyệt trong ngày ạ!\n"
            "• Nếu kênh bạn chưa bật giỏ hàng hoặc cần hỗ trợ gửi lời mời trực tiếp, bạn nhắn mình @ID TikTok để mình hỗ trợ ngay nha ✨"
            + links_block
        )
        return ("matched_links" if not already_nums else "faq_reply"), msg, ([] if already_nums else [1, 2, 3, 4, 5, 6])

    # 4) Common creator FAQs (new shop / free shipping / how many videos / how to apply / direct on TikTok Shop?)
    if any(k in low for k in (
        "shop mới", "shop moi", "phí ship", "phi ship", "mất phí", "mat phi", "miễn phí thật",
        "mấy clip", "may clip", "mấy video", "làm sao", "lam sao", "cách nhận", "cach nhan", "gửi thế nào",
        "trên tiktok à", "tren tiktok a", "trên tiktok ạ", "qua tiktok à", "qua tiktok ạ",
        "gửi trực tiếp trên tiktok", "gui truc tiep tren tiktok", "gửi trên tiktok", "gui tren tiktok",
        "duyệt trên tiktok", "duyet tren tiktok", "đặt trên tiktok", "dat tren tiktok",
    )):
        msg = (
            "Dạ đúng rồi ạ! Bên em duyệt và gửi mẫu MIỄN PHÍ 0Đ trực tiếp qua hệ thống TikTok Shop (không tốn tiền hàng hay phí ship, tự động tính hoa hồng 15% + 7% Ads ạ) 🌸\n"
            "• Anh/chị chỉ cần bấm Yêu cầu mẫu miễn phí ở các link phía trên (gộp 2–6 mã gửi chung 1 kiện được luôn), HOẶC nhắn em @ID kênh TikTok để bên em gửi thẳng lời mời hợp tác 0Đ vào hộp thư TikTok Shop duyệt ngay trong ngày ạ ✨"
        )
        return "faq_reply", msg, []

    # 4b) Creator explicitly says they didn't receive / can't see any link -> ALWAYS resend all 6 links + @ID fallback!
    if any(k in low for k in (
        "ko nhận được link", "không nhận được link", "chưa nhận được link", "chua nhan duoc link",
        "ko nhan duoc link", "khong nhan duoc link", "không thấy link", "khong thay link",
        "ko thấy link", "ko thay link", "chưa thấy link", "chua thay link", "gửi lại link", "gui lai link",
        "đâu có link", "dau co link", "có thấy link đâu",
    )):
        msg = (
            "Dạ em xin lỗi chị nhiều ạ, em gửi lại ngay bộ 6 mã sản phẩm kèm link trực tiếp bên dưới đây ạ 🌸\n\n"
            + zpush.build_matched_links_vi([1, 2, 3, 4, 5, 6])
            + "\n\n👉 Nếu trên Zalo bị ẩn link khó bấm, chị nhắn em @ID kênh TikTok của chị để bên em gửi thẳng lời mời hợp tác 0Đ (15% + 7% Ads) vào hộp thư TikTok Shop luôn cho tiện nhất nha ✨"
        )
        return "matched_links", msg, [1, 2, 3, 4, 5, 6]

    # 4c) Creator nudges why shop hasn't replied yet ('Sao shop k tl vậy', 'ko rep', 'shop đâu rồi')
    if any(k in low for k in (
        "k tl", "ko tl", "không tl", "khong tl", "k trả lời", "ko trả lời", "không trả lời",
        "k tra loi", "ko tra loi", "khong tra loi", "k rep", "ko rep", "không rep", "khong rep",
        "sao shop k", "sao k rep", "shop đâu rồi", "shop dau roi", "alo shop",
    )):
        links_block = "" if already_nums else ("\n\n" + zpush.build_matched_links_vi([1, 2, 3, 4, 5, 6]))
        msg = (
            "Dạ em xin lỗi chị nhiều nha, tin nhắn vừa bị trôi nên em rep chậm ạ 🙏❤️ "
            "Bên em vẫn đang duyệt mẫu MIỄN PHÍ 0Đ (hoa hồng 15% + 7% Ads) gửi nhanh từ kho Bình Dương đây ạ! "
            "Chị chọn ưng mã nào bấm trực tiếp Yêu cầu mẫu miễn phí bên dưới hoặc nhắn em @ID TikTok để em gửi lời mời thẳng vào hộp thư duyệt liền cho mình nha ✨"
            + links_block
        )
        return ("matched_links" if not already_nums else "faq_reply"), msg, ([] if already_nums else [1, 2, 3, 4, 5, 6])

    # 4d) Creator tapped Zalo's single bottom link preview card (which always shows #6 dao bao) or reports link confusion
    if any(k in low for k in (
        "bấm vào link", "bam vao link", "vào link", "vao link", "mở link", "mo link",
        "link thì", "link thi", "link bị", "link bi", "link chỉ", "link chi", "nó là dao", "ra dao bào",
    )):
        msg = (
            "Dạ đúng rồi chị ơi, trên Zalo khi gửi nhiều link cùng 1 tin nhắn thì ô xem trước ở dưới cùng chỉ hiện riêng link cuối (Mã 6 - Dao bào Inox) ạ 🌸\n"
            "• Chị có thể bấm trực tiếp từng dòng link Mã 1 đến Mã 5 ở ngay phía trên, HOẶC vào thẳng gian hàng Góc Nhà Của Nàng để xem đủ cả 6 mã (gộp 2–6 mẫu miễn phí 0Đ chung 1 kiện luôn ạ).\n"
            "• Nhanh nhất chị nhắn em @ID kênh TikTok của chị để bên em gửi thẳng lời mời hợp tác 0Đ (15% + 7% Ads) vào hộp thư TikTok Shop cho chị bấm chọn nhận mẫu 1 chạm nha ✨"
        )
        return "faq_reply", msg, []

    # 4e) Creator confirms they can now see the products ('Em thấy sản phẩm rùi ạ', 'thấy rồi ạ')
    if any(k in low for k in (
        "thấy sản phẩm", "thay san pham", "thấy sp", "thay sp", "thấy link rồi", "thay link roi",
        "thấy rồi ạ", "thấy rùi", "thay roi a", "thay rui",
    )):
        msg = (
            "Tuyệt vời quá chị ơi ❤️ Chị ưng mã nào cứ bấm trực tiếp Yêu cầu mẫu miễn phí 0Đ trên TikTok Shop "
            "(gộp 2–6 mã gửi chung 1 kiện được luôn ạ), bấm xong nhắn em @ID kênh TikTok để quản lý bên em vào duyệt gửi nhanh từ kho Bình Dương ngay nha ✨"
        )
        return "faq_reply", msg, []

    # 4f) Creator asks if multiple/all SKUs can be requested together ('Mấy mã cũng dc luôn hay sao ạ')
    if any(k in low for k in (
        "mấy mã", "may ma", "bao nhiêu mã", "bao nhieu ma", "chọn mấy", "chon may",
        "gộp mấy", "gop may", "lấy hết", "lay het", "cả 6", "ca 6", "nhiều mã", "nhieu ma",
        "tất cả các mã", "tat ca cac ma", "được mấy mẫu", "duoc may mau",
    )):
        links_block = "" if already_nums else ("\n\n" + zpush.build_matched_links_vi([1, 2, 3, 4, 5, 6]))
        msg = (
            "Dạ được luôn chị ơi ❤️ Chị ưng mã nào cứ chọn gộp từ 2 đến cả 6 mã gửi chung 1 kiện luôn ạ "
            "(miễn phí 0Đ hoàn toàn, không tốn tiền hàng hay phí ship)! "
            "Chị bấm Yêu cầu mẫu miễn phí xong nhắn em @ID kênh TikTok để quản lý bên em vào duyệt nhanh trong ngày cho mình nha ✨"
            + links_block
        )
        return ("matched_links" if not already_nums else "faq_reply"), msg, ([] if already_nums else [1, 2, 3, 4, 5, 6])

    # 4g) Creator cannot spot our shop in TikTok inbox or asks us to DM/invite them on TikTok
    if any(k in low for k in (
        "k thấy shop", "ko thấy shop", "không thấy shop", "khong thay shop",
        "k thay shop", "ko thay shop", "chưa thấy shop", "chua thay shop",
        "nhắn tiktok", "nhan tiktok", "nhắn bên tiktok", "nhan ben tiktok",
        "ib tiktok", "inbox tiktok", "gửi lời mời", "gui loi moi", "mời qua tiktok", "moi qua tiktok",
    )):
        links_block = "" if already_nums else ("\n\n" + zpush.build_matched_links_vi([1, 2, 3, 4, 5, 6]))
        msg = (
            "Dạ tên gian hàng bên em là Góc Nhà Của Nàng ạ ❤️ "
            "Chị nhắn giúp em @ID kênh TikTok của chị ngay tại đây để em gửi lời mời hợp tác 0Đ mới nhất "
            "(15% hoa hồng + 7% Ads) và nhắn trực tiếp lên đầu hộp thư TikTok cho chị bấm 1 chạm nhận mẫu luôn cho đỡ phải tìm nha ✨"
            + links_block
        )
        return ("matched_links" if not already_nums else "faq_reply"), msg, ([] if already_nums else [1, 2, 3, 4, 5, 6])

    # 5) Product catalog / link / reference interest ('tham khảo', 'sản phẩm nào', 'sp bên mình là gì', 'list mẫu', 'rất vui được hợp tác', ...)
    if any(k in low for k in (
        "quan tâm", "quan tam", "nhận mẫu", "nhan mau", "xin mẫu", "xin mau", "đăng ký", "dang ky",
        "ok shop", "dạ gửi", "gui e", "gửi e", "gửi chị", "gui chi", "cho e", "cho mình", "cho minh",
        "tham khảo", "tham khao", "sản phẩm nào", "san pham nao", "bán về", "ban ve",
        "sản phẩm là gì", "san pham la gi", "sp là gì", "sp la gi",
        "sp bên mình", "sp ben minh", "sp của shop", "sp cua shop", "sp của mình", "sp cua minh",
        "sp bên bạn", "sp ben ban", "sp nào", "sp nao", "bên mình bán", "ben minh ban",
        "sản phẩm gì", "san pham gi", "spham", "sp gì", "sp gi", "bán gì", "ban gi", "bán những gì",
        "mặt hàng", "mat hang", "xin link", "gửi link", "gui link", "gửi sản phẩm", "gui san pham",
        "xem mẫu", "xem mau", "có những gì", "co nhung gi", "mẫu nào", "mau nao", "link vs", "link với",
        "mẫu gì", "mau gi", "mẫu j", "mau j", "sp j", "sản phẩm j", "san pham j", "bán j", "ban j",
        "mặt hàng j", "mat hang j", "hàng gì", "hang gi", "hàng j", "hang j",
        "nói rõ", "noi ro", "chi tiết", "chi tiet", "cụ thể", "cu the",
        "những mẫu", "nhung mau", "có mẫu", "co mau",
        "chào shop", "chao shop", "em chào", "e chào", "em chao", "e chao", "chào ạ", "chao a", "chào bạn", "chao ban",
        "list mẫu", "list mau", "mẫu của bạn", "mau cua ban", "rất vui", "rat vui", "hợp tác", "hop tac",
        "link shop", "link của shop", "link cua shop", "link sp", "gửi giúp", "gui giup",
        "báo giúp", "bao giup", "báo em", "bao em", "báo e", "bao e", "báo mình", "bao minh",
        "nhắn giúp", "nhan giup", "tư vấn", "tu van",
        "xem trc", "xem trước", "xem truoc", "xem sp", "xem sản phẩm", "xem san pham", "cho xem", "để xem", "de xem",
        "sản pẩm", "san pam", "sảm phẩm", "sam pham", "xem hàng", "xem hang",
        "phù hợp kênh", "phu hop kenh", "hợp kênh", "hop kenh", "hợp với kênh", "hop voi kenh",
        "xem có phù hợp", "xem co phu hop", "xem có hợp", "xem co hop", "có phù hợp k", "co phu hop k",
    )):
        if not already_nums:
            return "matched_links", zpush.build_matched_links_vi([1, 2, 3, 4, 5, 6]), [1, 2, 3, 4, 5, 6]
        msg = (
            "Dạ em gửi đầy đủ 6 link sản phẩm ở ngay phía trên rồi đó ạ 🌸 "
            "Chị ưng mã nào cứ bấm trực tiếp vào link để Yêu cầu mẫu miễn phí 0Đ trên TikTok Shop (hoặc nhắn em @ID TikTok để em gửi lời mời thẳng vào hộp thư duyệt nhanh cho mình nha ✨)"
        )
        return "faq_reply", msg, []

    return "no_auto_match", "", []


def _safe_eval(pg, expr: str, default: Any = None, retries: int = 2) -> Any:
    """Navigation-tolerant pg.evaluate wrapper (RSI fix for transient 'Execution context was destroyed')."""
    last_exc: Exception | None = None
    for attempt in range(max(1, retries)):
        try:
            return pg.evaluate(expr)
        except Exception as exc:
            last_exc = exc
            msg = str(exc)
            if any(k in msg for k in ("Execution context was destroyed", "Cannot find context", "navigation")):
                try:
                    pg.wait_for_timeout(1500)
                except Exception:
                    time.sleep(1.5)
                continue
            raise
    if last_exc is not None:
        return default
    return default


def run_daemon() -> int:
    if not _acquire_single_instance():
        print("[ZALO INSTANT] Another instant-reply daemon is already running; exiting cleanly.", flush=True)
        return 0

    print(f"=== ⚡ C店 Zalo 15s 秒回守护进程启动 (PID={os.getpid()} | Chrome 9225 ONLY) ===", flush=True)
    state = {"replied_total": 0, "new_friends_greeted": 0, "last_events": [], "loops": 0}
    _save_state(state)
    intro_msg = zpush.build_intro_menu_vi()

    with sync_playwright() as p:
        br, pg = zpush._boot_zalo(p)
        last_new_friend_sweep = 0.0

        while True:
            try:
                state["loops"] += 1
                ledger = zpush._load_ledger()
                ledger.setdefault("replied_fingerprints", {})

                # Ensure page alive & activated on Messages -> Tất cả
                if pg.is_closed():
                    br, pg = zpush._boot_zalo(p)
                bt = _safe_eval(pg, "() => (document.body.innerText || '').slice(0, 600)", default="") or ""
                if "Kích hoạt" in bt or "Activate" in bt:
                    act = pg.locator("button:has-text('Kích hoạt'), div:has-text('Kích hoạt'), span:has-text('Kích hoạt')").last
                    if act.count() > 0:
                        act.click(force=True)
                        pg.wait_for_timeout(3000)
                if any(k in bt for k in ("Quét mã QR", "Đăng nhập Zalo", "id.zalo.me")):
                    state["status"] = "need_qr_login"
                    _save_state(state)
                    if rsi is not None:
                        rsi.record_event(
                            "gncn_zalo_instant_reply_daemon",
                            "session_check",
                            "Zalo Chrome 9225 requires QR login",
                            category="SESSION_EXPIRED",
                            severity="P1",
                        )
                    time.sleep(30)
                    continue

                state["status"] = "watching_15s"

                # Scan top 8 visible active conversations (any new incoming message in Zalo jumps straight to the top!)
                sidebar_rows = _safe_eval(pg, """() => {
                  const out = [];
                  const nodes = Array.from(document.querySelectorAll('.msg-item, [id^="conv-item"], [data-id="div_Conv_Item"]')).filter(e => e.getBoundingClientRect().height > 20).slice(0, 8);
                  nodes.forEach((el, idx) => {
                    const txt = (el.innerText || '').replace(/\\u00a0/g, ' ').trim();
                    const lines = txt.split('\\n').map(s => s.trim()).filter(Boolean);
                    const name = lines[0] || '';
                    const rest = lines.slice(1).join(' ');
                    const hasUnread = !!el.querySelector('.unread-badge, [class*="unread"], .conv-item-unread, .num-unread') || /\\b\\d+\\s*$/.test(txt);
                    const isFromMe = rest.includes('Bạn:') || rest.includes('You:');
                    const isNewHello = rest.includes('Say hello') || rest.includes('Hãy gửi lời chào') || rest.includes('kết bạn');
                    out.push({idx, name, rest: rest.slice(0, 120), hasUnread, isFromMe, isNewHello});
                  });
                  return out;
                }""", default=[])

                for row in (sidebar_rows or []):
                    cname = (row.get("name") or "").strip()
                    low_nm = cname.lower()
                    if not cname or any(tok in low_nm for tok in zpush.SKIP_NAME_TOKENS) or re.search(r"\(\d+\)", cname):
                        continue

                    need_check = bool(row.get("hasUnread")) or (not row.get("isFromMe")) or bool(row.get("isNewHello"))
                    if not need_check:
                        continue

                    # Skip if we ALREADY processed this exact normalized sidebar preview string!
                    fp_side = _normalize_sidebar_fp(cname, row.get("rest", ""))
                    if ledger["replied_fingerprints"].get(cname) == fp_side:
                        continue

                    # Open chat safely (only visible items, short 5s timeout)
                    conv_loc = pg.locator(".msg-item, [id^='conv-item'], [data-id='div_Conv_Item']").nth(int(row["idx"]))
                    if conv_loc.count() == 0:
                        continue
                    conv_loc.click(force=True, timeout=5000)
                    pg.wait_for_timeout(1200)

                    chat_info = pg.evaluate("""() => {
                      const box = document.querySelector('#messageViewScroll, .message-view__scroll');
                      if (!box) return {text: '', last_incoming: '', last_is_me: true, is_group: false};
                      const hdr = (document.querySelector('#header, .header-info, .chat-header')?.innerText || '').toLowerCase();
                      const isGroup = hdr.includes('thành viên') || hdr.includes('members');
                      const fullText = (box.innerText || '').replace(/\\u00a0/g, ' ').trim();
                      const msgs = Array.from(box.querySelectorAll('.chat-item'));
                      let lastIn = '';
                      let lastIsMe = false;
                      for (const m of msgs.slice(-12)) {
                        const isMe = m.classList.contains('me') || m.classList.contains('self') || m.classList.contains('chat-item--me');
                        const t = (m.innerText || '').replace(/\\u00a0/g, ' ').replace(/\\s+/g, ' ').trim();
                        if (!t) continue;
                        if (isMe) {
                          lastIsMe = true;
                        } else {
                          lastIsMe = false;
                          lastIn = t;
                        }
                      }
                      return {text: fullText.slice(-3000), last_incoming: lastIn.slice(0, 400), last_is_me: lastIsMe, is_group: isGroup};
                    }""")

                    if chat_info.get("is_group"):
                        ledger["replied_fingerprints"][cname] = fp_side
                        zpush._save_ledger(ledger)
                        continue

                    full_txt = chat_info.get("text") or ""
                    last_in = chat_info.get("last_incoming") or ""
                    last_is_me = bool(chat_info.get("last_is_me"))
                    has_c = "góc nhà của nàng" in full_txt.lower()

                    # New accepted friend greeting!
                    if (not has_c) and row.get("isNewHello") and (cname not in ledger["pushed_friends"]):
                        if zpush._send_zalo_multiline(pg, intro_msg):
                            ledger["pushed_friends"][cname] = {"source": "instant_new_friend", "ts": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")}
                            ledger["replied_fingerprints"][cname] = fp_side
                            zpush._save_ledger(ledger)
                            state["new_friends_greeted"] += 1
                            ev = f"[{datetime.now(VN_TZ).strftime('%H:%M:%S')}] GREET NEW FRIEND -> {cname}"
                            state["last_events"] = (state["last_events"] + [ev])[-25:]
                            _save_state(state)
                            print(f"  ⚡ {ev}", flush=True)
                            time.sleep(random.uniform(3, 5))
                        continue

                    # Incoming reply after our C店 pitch!
                    if (not last_is_me) and last_in:
                        act, reply_txt, matched_nums = _classify_and_build_reply(cname, last_in, ledger)
                        if reply_txt:
                            if zpush._send_zalo_multiline(pg, reply_txt):
                                if act == "matched_links":
                                    prev = ledger["matched_links_sent"].get(cname) or {"nums": []}
                                    merged_nums = sorted(set(prev.get("nums") or []) | set(matched_nums))
                                    ledger["matched_links_sent"][cname] = {
                                        "nums": merged_nums,
                                        "reply_seen": last_in[:120],
                                        "ts": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7"),
                                    }
                                ledger["replied_fingerprints"][cname] = fp_side
                                zpush._save_ledger(ledger)
                                state["replied_total"] += 1
                                ev = f"[{datetime.now(VN_TZ).strftime('%H:%M:%S')}] {act.upper()} -> {cname} (nums={matched_nums}) | in='{last_in[:45]}'"
                                state["last_events"] = (state["last_events"] + [ev])[-25:]
                                _save_state(state)
                                print(f"  ⚡ {ev}", flush=True)
                                time.sleep(random.uniform(2.5, 4.5))
                        else:
                            clean_in = _clean_zalo_bubble_text(last_in)
                            unm_key = f"{cname}|{clean_in[:80]}"
                            seen_unm = ledger.setdefault("seen_unmatched", {})
                            if act == "no_auto_match" and rsi is not None and seen_unm.get(cname) != unm_key:
                                rsi.record_event(
                                    "gncn_zalo_instant_reply_daemon",
                                    "unmatched_creator_intent",
                                    f"Unmatched Zalo reply from {cname}: {clean_in[:120]}",
                                    category="ZALO_UNMATCHED_INTENT",
                                    severity="P2",
                                )
                                seen_unm[cname] = unm_key
                            ledger["replied_fingerprints"][cname] = fp_side
                            zpush._save_ledger(ledger)

                # Every 5 min update heartbeat state file cleanly
                if time.time() - last_new_friend_sweep > 300:
                    last_new_friend_sweep = time.time()
                    _save_state(state)

            except Exception as exc:
                state["last_error"] = str(exc)[:180]
                _save_state(state)
                if rsi is not None:
                    cat = "UI_TIMEOUT" if "timeout" in str(exc).lower() else "CODE_EXCEPTION"
                    rsi.record_event(
                        "gncn_zalo_instant_reply_daemon",
                        "poll_loop",
                        str(exc),
                        category=cat,
                        severity="P1",
                        exc=exc,
                        context={"loops": state.get("loops", 0)},
                    )
                time.sleep(8)

            time.sleep(15)


if __name__ == "__main__":
    raise SystemExit(run_daemon())
