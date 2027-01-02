#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Góc Nhà Của Nàng (C店) — Zalo Friends Broadcast & Interest-Matched Direct Link Responder (Chrome 9225).

Implements Boss's exact directive (`2026-12-24 11:57 CST`):
  1. Push a warm, anti-spam intro message to existing Zalo friends introducing C店's 6 live products
     with FREE 0₫ samples via TikTok Shop Seller Center (manual seller approval by Boss, 15% Std + 7% Ads + ad budget)
     and asking which product numbers (1–6) they are interested in.
  2. Read every active/replied chat: if a creator ALREADY indicated interest in specific product(s)
     (e.g., "1, 2", "lược", "đá tẩy lông", "cọ khe", "cả 6", "tất cả", "gửi link"), immediately send ONLY the
     exact matching C店 TikTok Shop product link(s) + ID(s) so they can apply for 0₫ free samples right away!
  3. Zero duplicate spam: persisted in `config/gncn_zalo_friends_push_ledger.json`, humanized 6-12s delays,
     and skips system chats (`Cloud của tôi`, `Zalo`, `Truyền File`, groups).
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
import wf31_zalo_web_koc_cs as wf31  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
LEDGER_PATH = ROOT / "config" / "gncn_zalo_friends_push_ledger.json"
REGISTRY_PATH = ROOT / "config" / "gncn_shop_registry.json"

C_PRODUCTS = [
    {
        "num": 1,
        "code": "#N8",
        "pid": "1739316723105105369",
        "short_vi": "Đá tẩy lông thủy tinh Nano trắng (không đau, tái sử dụng)",
        "keywords": ("đá tẩy lông", "tẩy lông", "triệt lông", "nano", "lông"),
    },
    {
        "num": 2,
        "code": "#06",
        "pid": "1739317249046185433",
        "short_vi": "Lược tạo phồng chân tóc xám khói 2 tầng răng (có hộp riêng)",
        "keywords": ("lược", "lượt", "tạo phồng", "chân tóc", "tóc", "phồng"),
    },
    {
        "num": 3,
        "code": "#04",
        "pid": "1739317419875796441",
        "short_vi": "Bông mút da PU cỡ đại 10x15cm thoa kem dưỡng thể (không hút kem)",
        "keywords": ("mút pu", "bông mút", "thoa kem", "dưỡng thể", "kem", "pu"),
    },
    {
        "num": 4,
        "code": "#01B",
        "pid": "1739317132773983705",
        "short_vi": "Miếng mút đánh bóng tẩy cặn canxi vách kính & vòi sen",
        "keywords": ("cặn canxi", "vách kính", "đánh bóng", "tẩy cặn", "vòi sen", "kính", "canxi"),
    },
    {
        "num": 5,
        "code": "#14",
        "pid": "1739317084282324441",
        "short_vi": "Bộ 10-20 cọ khe hở lông cứng nẹp hợp kim 23cm vệ sinh bếp/gạch",
        "keywords": ("cọ khe", "bàn chải", "khe hở", "cọ", "ron gạch"),
    },
    {
        "num": 6,
        "code": "#07",
        "pid": "1739317285828134361",
        "short_vi": "Dao bào gọt vỏ rau củ Inox nguyên khối chữ Y bản rộng",
        "keywords": ("dao bào", "gọt vỏ", "bào vỏ", "rau củ", "inox", "dao"),
    },
]

SKIP_NAME_TOKENS = (
    "cloud của tôi", "my documents", "truyền file", "zalo", "nhóm", "group",
    "official", "báo mới", "zing", "sticker", "thời tiết", "tin nhắn từ người lạ",
)


def _load_ledger() -> dict:
    if LEDGER_PATH.exists():
        try:
            d = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
            d.setdefault("pushed_friends", {})
            d.setdefault("matched_links_sent", {})
            return d
        except Exception:
            pass
    return {"shop": "Góc Nhà Của Nàng", "pushed_friends": {}, "matched_links_sent": {}}


def _save_ledger(d: dict) -> None:
    d["updated_at_vn"] = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    LEDGER_PATH.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def build_intro_menu_vi() -> str:
    lines = [
        "Chào bạn nha 🌸 Mình bên kho tổng Góc Nhà Của Nàng (kho lớn Bình Dương, sẵn hàng giao nhanh 24h) đang có chương trình TẶNG MẪU MIỄN PHÍ 0Đ hợp tác qua hệ thống TikTok Shop (hoa hồng cao 15% + 7% Ads + có ngân sách Ads hỗ trợ đẩy view & đơn cho clip tốt, gửi gộp nhiều mẫu chung 1 kiện luôn ạ!):",
    ]
    for p in C_PRODUCTS:
        lines.append(f"{p['num']}) {p['short_vi']}")
    lines.append(
        "Bạn ưng những mã số mấy nhắn lại cho mình nhé (chọn gộp 2-6 mã càng tiện quay nhiều clip ạ)! "
        "Mình gửi ngay link hợp tác sản phẩm tương ứng để bạn bấm đăng ký nhận mẫu 0Đ trực tiếp trên TikTok Shop rồi bên mình duyệt ngay nha ✨"
    )
    return "\n".join(lines)


def build_matched_links_vi(nums: list[int]) -> str:
    picked = [p for p in C_PRODUCTS if p["num"] in nums]
    if not picked:
        picked = C_PRODUCTS
    lines = [
        "Dạ tuyệt vời luôn ạ ❤️ Mình gửi bạn đúng link hợp tác trên TikTok Shop của Góc Nhà Của Nàng cho các mã bạn chọn (15% + 7% Ads · Tặng mẫu miễn phí 0Đ):"
    ]
    for p in picked:
        lines.append(f"• Mã {p['num']}) {p['short_vi']}")
        lines.append(f"  ID: {p['pid']} | Link: https://shop.tiktok.com/view/product/{p['pid']}?region=VN&locale=vi-VN")
    if len(picked) > 1:
        lines.append(
            "(Lưu ý: Zalo chỉ hiện ảnh xem trước của link cuối cùng, bạn bấm từng dòng link mã ở trên hoặc nhắn mình @ID kênh TikTok để shop gửi thẳng lời mời 0Đ vào hộp thư TikTok Shop nhé!)"
        )
    lines.append(
        "Bạn bấm trực tiếp link (hoặc vào TikTok Shop Nhà sáng tạo -> Sàn sản phẩm -> dán mã ID trên) để bấm Yêu cầu mẫu miễn phí giúp mình nhé, xong nhắn mình @ID kênh TikTok để bên mình vào duyệt mẫu gửi đi ngay ạ ✨"
    )
    return "\n".join(lines)


def detect_requested_nums(reply_text: str) -> list[int]:
    low = (reply_text or "").lower()
    if not low.strip():
        return []
    if any(k in low for k in ("cả 6", "6 mã", "6 sp", "6 món", "tất cả", "lấy hết", "chọn hết", "full 6", "hết 6", "cho e xin link", "gửi link")):
        return [1, 2, 3, 4, 5, 6]
    found: set[int] = set()
    # Keyword match
    for p in C_PRODUCTS:
        if any(kw in low for kw in p["keywords"]):
            found.add(p["num"])
    # Explicit standalone numbers 1-6 (strip @handles, bare handles like piggyshop_05, phone numbers, timestamps, prices like 24h, 15%, 10x15)
    cleaned = re.sub(r"@[a-z0-9._]+", " ", low)
    cleaned = re.sub(r"\b[a-z0-9._]*[a-z_][a-z0-9._]*\d+[a-z0-9._]*\b", " ", cleaned)
    cleaned = re.sub(r"\b\d{2,}\b", " ", cleaned)
    cleaned = re.sub(r"\d+[kđ%h]", " ", cleaned)
    for m in re.findall(r"(?:^|[\s,./+&-]|(?:mã|số|mẫu|sp|cái)\s*)([1-6])(?=\s|,|\.|/|và|với|\+|-|$)", cleaned):
        found.add(int(m))
    return sorted(found)


def _send_zalo_multiline(pg, text: str) -> bool:
    inp = pg.locator("#richInput, div[contenteditable='true'][data-id*='input'], [contenteditable='true']").last
    if inp.count() == 0 or not inp.is_visible():
        return False
    inp.click(force=True)
    pg.wait_for_timeout(200)
    lines = text.splitlines()
    for li, ln in enumerate(lines):
        if ln:
            pg.keyboard.insert_text(ln)
        if li < len(lines) - 1:
            pg.keyboard.press("Shift+Enter")
            pg.wait_for_timeout(35)
    pg.wait_for_timeout(350)
    pg.keyboard.press("Enter")
    pg.wait_for_timeout(1200)
    return True


def _safe_zalo_eval(pg, script: str, default=None):
    """Evaluate JS on Zalo Web safely: absorb transient navigation destruction & closed-page errors."""
    try:
        if hasattr(pg, "is_closed") and pg.is_closed():
            return default, True
        return pg.evaluate(script), False
    except Exception as exc:
        s = str(exc or "").lower()
        closed = (
            "target page, context or browser has been closed" in s
            or "target closed" in s
            or "browser has been closed" in s
        )
        if closed or "execution context was destroyed" in s or "most likely because of a navigation" in s:
            return default, closed
        return default, False


def _boot_zalo(p):
    wf31.ensure_zalo_cdp(9225, bring_front=False)
    time.sleep(2.5)
    br = p.chromium.connect_over_cdp("http://127.0.0.1:9225", timeout=15000)
    ctx = br.contexts[0]
    z_pages = [x for x in ctx.pages if not x.is_closed() and "zalo.me" in (x.url or "")]
    if not z_pages:
        pg = ctx.new_page()
        pg.goto("https://chat.zalo.me/", wait_until="domcontentloaded", timeout=35000)
    else:
        pg = z_pages[-1]
        for extra in z_pages[:-1]:
            try:
                extra.close()
            except Exception:
                pass
    reopened = False
    for _ in range(20):
        try:
            pg.wait_for_timeout(1000)
        except Exception:
            time.sleep(1.0)
        bt, was_closed = _safe_zalo_eval(pg, "() => (document.body.innerText || '').slice(0, 1500)", default="")
        if was_closed:
            if reopened:
                break
            reopened = True
            z_live = [x for x in ctx.pages if not x.is_closed() and "zalo.me" in (x.url or "")]
            if z_live:
                pg = z_live[-1]
            else:
                pg = ctx.new_page()
                pg.goto("https://chat.zalo.me/", wait_until="domcontentloaded", timeout=35000)
            continue
        bt = bt or ""
        if "Kích hoạt" in bt or "Activate" in bt:
            try:
                act = pg.locator("button:has-text('Kích hoạt'), div:has-text('Kích hoạt'), span:has-text('Kích hoạt')").last
                if act.count() > 0:
                    act.click(force=True)
                    pg.wait_for_timeout(3000)
                    continue
            except Exception:
                pass
        try:
            if pg.locator('[data-id="btn_Main_AddFrd"], .msg-item, [id^="conv-item"]').count() > 0:
                break
        except Exception:
            continue
    # Ensure 'Tất cả' tab and no stuck filter
    _safe_zalo_eval(pg, """() => {
      const closeBtn = document.querySelector('.label-filter-preview.mc-selected .close, .filter-preview-v2.mc-selected .close');
      if (closeBtn) closeBtn.click();
      for (const el of document.querySelectorAll('.tab-item')) {
        const t = (el.innerText || '').trim();
        if (t.includes('Tất cả') && !(el.className || '').includes('selected')) el.click();
      }
    }""")
    try:
        pg.wait_for_timeout(700)
    except Exception:
        time.sleep(0.7)
    return br, pg


def run_push_and_reply(max_push: int = 25, scan_chats: int = 35, include_contacts: bool = True) -> dict:
    ledger = _load_ledger()
    intro_msg = build_intro_menu_vi()
    res = {
        "chats_scanned": 0,
        "matched_replies_sent": [],
        "intro_pushed_from_chats": [],
        "intro_pushed_from_contacts": [],
        "skipped": [],
        "notes": [],
    }

    with sync_playwright() as p:
        _br, pg = _boot_zalo(p)

        # Make sure we are on Messages tab AND 'Tất cả' (NOT 'Người lạ'!)
        msg_tab = pg.locator('[data-id="btn_Main_Msg"], [title*="Tin nhắn"], [title*="Messages"]').first
        if msg_tab.count() > 0:
            try:
                msg_tab.click(force=True)
                pg.wait_for_timeout(1000)
            except Exception:
                pass
        pg.evaluate("""() => {
          for (const el of document.querySelectorAll('.tab-item, [class*="tab"], div, span')) {
            const t = (el.innerText || '').replace(/\\u00a0/g, ' ').trim();
            if (t === 'Tất cả' && el.getBoundingClientRect().y < 140 && el.getBoundingClientRect().x < 250) {
              el.click();
              break;
            }
          }
        }""")
        pg.wait_for_timeout(1200)

        # Scroll conversation list slightly to load friends, then iterate cleanly
        conv_items = pg.locator(".msg-item, [id^='conv-item'], [data-id='div_Conv_Item']")
        total_c = min(conv_items.count(), scan_chats)
        res["chats_scanned"] = total_c
        pushed_cnt = 0

        for i in range(total_c):
            try:
                item = conv_items.nth(i)
                preview = re.sub(r"\s+", " ", (item.inner_text() or "").replace("\u00a0", " ")).strip()
                if not preview:
                    continue
                low_prev = preview.lower()
                if any(tok in low_prev for tok in SKIP_NAME_TOKENS):
                    continue
                # Extract clean contact name from first line
                raw_lines = [re.sub(r"\s+", " ", ln.replace("\u00a0", " ")).strip() for ln in (item.inner_text() or "").splitlines() if ln.strip()]
                cname = (raw_lines[0] if raw_lines else preview[:28]).strip()
                if not cname or any(tok in cname.lower() for tok in SKIP_NAME_TOKENS):
                    continue
                # Skip group chats (usually have member count / sender prefix 'Name: ...')
                if re.search(r"\(\d+\)", cname):
                    continue

                item.click(force=True)
                pg.wait_for_timeout(1300)

                # Inspect bubbles inside message view to see who spoke last & full thread context!
                chat_info = pg.evaluate("""() => {
                  const box = document.querySelector('#messageViewScroll, .message-view__scroll');
                  if (!box) return {text: '', last_incoming: '', is_group: false};
                  const hdr = (document.querySelector('#header, .header-info, .chat-header')?.innerText || '').toLowerCase();
                  const isGroup = hdr.includes('thành viên') || hdr.includes('members');
                  const fullText = (box.innerText || '').trim();
                  // Collect last few message nodes (incoming vs me)
                  const msgs = Array.from(box.querySelectorAll('.chat-item, [data-id^="div_Msg"], .message-item, .card'));
                  let lastIn = '';
                  let lastIsMe = false;
                  for (const m of msgs.slice(-10)) {
                    const cls = (m.className || '') + ' ' + (m.parentElement?.className || '');
                    const t = (m.innerText || '').replace(/\\s+/g, ' ').trim();
                    if (!t) continue;
                    if (cls.includes('me') || cls.includes('self') || cls.includes('send')) {
                      lastIsMe = true;
                    } else {
                      lastIsMe = false;
                      lastIn = t;
                    }
                  }
                  return {text: fullText.slice(-3000), last_incoming: lastIn.slice(0, 400), last_is_me: lastIsMe, is_group: isGroup};
                }""")

                if chat_info.get("is_group"):
                    res["skipped"].append(f"{cname}:group")
                    continue

                full_txt = chat_info.get("text") or ""
                low_txt = full_txt.lower()
                last_in = chat_info.get("last_incoming") or ""
                last_is_me = bool(chat_info.get("last_is_me"))

                has_c_shop = "góc nhà của nàng" in low_txt

                # CASE 1: Already received C店 intro AND creator replied AFTER us -> detect product interest & send EXACT links!
                if has_c_shop and (not last_is_me) and last_in:
                    # Skip pure polite thanks like 'cảm ơn shop' / 'ok ạ' when we ALREADY sent matching links
                    prev_sent = ledger["matched_links_sent"].get(cname)
                    want_nums = detect_requested_nums(last_in)
                    if want_nums and (not prev_sent or set(want_nums) - set(prev_sent.get("nums", []))):
                        msg_links = build_matched_links_vi(want_nums)
                        if _send_zalo_multiline(pg, msg_links):
                            ledger["matched_links_sent"][cname] = {
                                "nums": want_nums,
                                "reply_seen": last_in[:120],
                                "ts": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7"),
                            }
                            _save_ledger(ledger)
                            res["matched_replies_sent"].append({"name": cname, "nums": want_nums, "reply": last_in[:80]})
                            print(f"  [✅ MATCHED LINKS SENT] {cname} -> nums={want_nums} (reply='{last_in[:50]}')", flush=True)
                            time.sleep(random.uniform(5, 9))
                    continue

                # CASE 2: Has NOT received C店 6-product free-sample intro yet!
                if (not has_c_shop) and (cname not in ledger["pushed_friends"]) and pushed_cnt < max_push:
                    if _send_zalo_multiline(pg, intro_msg):
                        ledger["pushed_friends"][cname] = {
                            "source": "chat_list",
                            "ts": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7"),
                        }
                        _save_ledger(ledger)
                        res["intro_pushed_from_chats"].append(cname)
                        pushed_cnt += 1
                        print(f"  [📨 PUSHED C店 6-SKU MENU {pushed_cnt}/{max_push}] -> {cname}", flush=True)
                        time.sleep(random.uniform(6, 11))
            except Exception as exc:
                res["notes"].append(f"chat_{i}_err={str(exc)[:80]}")

        # PHASE 2: Push to ALL real accepted friends in Contacts (`Danh bạ` -> `Danh sách bạn bè`, exact `.contact-item-v2-wrapper` selector!)
        if include_contacts and pushed_cnt < max_push:
            try:
                ct_tab = pg.locator('[data-id="btn_Main_Contact"], i.fa-Contact-List, [title*="Danh bạ"], [title*="Contacts"]').first
                if ct_tab.count() > 0:
                    ct_tab.click(force=True)
                    pg.wait_for_timeout(1800)
                    fl_item = pg.locator("text=Danh sách bạn bè").first
                    if fl_item.count() > 0:
                        fl_item.click(force=True)
                        pg.wait_for_timeout(1400)

                    # Collect ALL friend names across virtualized list via mouse-wheel scrolling over the friend list pane!
                    all_friend_names = []
                    seen_fn = set()
                    box_fr = pg.locator(".contact-item-v2-wrapper").first.bounding_box()
                    if box_fr:
                        pg.mouse.move(box_fr["x"] + 120, box_fr["y"] + 80)
                    for _sc in range(18):
                        names_now = pg.evaluate("""() => Array.from(document.querySelectorAll('.contact-item-v2-wrapper .friend-info, .contact-item-v2-wrapper')).map(e => (e.innerText||'').replace(/\\u00a0/g,' ').split('\\n')[0].trim()).filter(Boolean)""")
                        for nm in names_now:
                            if nm not in seen_fn and len(nm) >= 2 and not any(tok in nm.lower() for tok in SKIP_NAME_TOKENS):
                                seen_fn.add(nm)
                                all_friend_names.append(nm)
                        if box_fr:
                            pg.mouse.wheel(0, 520)
                        pg.wait_for_timeout(380)
                    res["notes"].append(f"contacts_discovered={len(all_friend_names)}")
                    print(f"  [CONTACTS] Discovered {len(all_friend_names)} real Zalo friends!", flush=True)

                    for fname in all_friend_names:
                        if pushed_cnt >= max_push:
                            break
                        if fname in ledger["pushed_friends"]:
                            continue
                        # Find friend via top search box cleanly (100% immune to virtualized scrolling!)
                        s_inp = pg.locator('#contact-search-input, input[placeholder*="Tìm kiếm"], input[placeholder*="Search"]').first
                        if s_inp.count() == 0:
                            break
                        s_inp.click(force=True)
                        pg.keyboard.press("Control+A")
                        pg.keyboard.press("Backspace")
                        pg.keyboard.insert_text(fname)
                        pg.wait_for_timeout(1200)
                        hit = pg.locator(f".global-search-item:has-text('{fname}'), [id^='friend-item']:has-text('{fname}'), .search-result-list .conv-item:has-text('{fname}')").first
                        if hit.count() == 0:
                            # Close search and continue
                            pg.keyboard.press("Escape")
                            pg.wait_for_timeout(300)
                            continue
                        hit.click(force=True)
                        pg.wait_for_timeout(1500)
                        body_chat = (pg.locator("#messageViewScroll, .message-view__scroll").first.inner_text() if pg.locator("#messageViewScroll, .message-view__scroll").count() > 0 else "")
                        if "góc nhà của nàng" in body_chat.lower():
                            ledger["pushed_friends"][fname] = {"source": "already_had_c_shop", "ts": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")}
                            _save_ledger(ledger)
                            continue
                        if _send_zalo_multiline(pg, intro_msg):
                            ledger["pushed_friends"][fname] = {
                                "source": "contacts_list",
                                "ts": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7"),
                            }
                            _save_ledger(ledger)
                            res["intro_pushed_from_contacts"].append(fname)
                            pushed_cnt += 1
                            print(f"  [📨 FRIEND PUSH {pushed_cnt}/{max_push}] -> {fname}", flush=True)
                            time.sleep(random.uniform(5, 9))
            except Exception as exc:
                res["notes"].append(f"contacts_err={str(exc)[:90]}")

    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-push", type=int, default=25)
    ap.add_argument("--scan-chats", type=int, default=35)
    ap.add_argument("--no-contacts", action="store_true")
    args = ap.parse_args()
    out = run_push_and_reply(max_push=args.max_push, scan_chats=args.scan_chats, include_contacts=not args.no_contacts)
    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
