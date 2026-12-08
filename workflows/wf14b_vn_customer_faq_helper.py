#!/usr/bin/env python3
"""
Workflow 14b: Vietnamese Customer Service FAQ Matcher & Read-Only Unread Draft Generator.

Capabilities:
  1. `match_faq(vietnamese_msg)` -> `{intent, confidence, reply_vi, needs_human, matched_keywords}`
     Backed by `config/vn_cs_faq.json` covering:
       - Bình Dương 5,000m² warehouse & 24h dispatch SLA
       - Tracking / J&T Express / GHTK / SPX / GHN carriers
       - Combo 2pc/3pc discounts & 59K-5K store voucher
       - Product usage & specs for all 4 Kim Cát hero SKUs + 6 jackcao Wave 1 SKUs
       - Damaged / wrong-item / missing-item polite replacement protocol (`needs_human=True`)
       - Order cancellation/edit & creator affiliate inquiries (`needs_human=True`)
  2. CLI `--test-msg "..."`: tests intent matching & prints JSON response.
  3. CLI `--scan-unread-drafts`: STRICTLY READ-ONLY CDP 9223 scan of Seller Center buyer chat
     (opens a new tab, closes in `finally`, NEVER types or clicks send) and produces draft replies.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FAQ_PATH = ROOT / "config" / "vn_cs_faq.json"
BUYER_CHAT_URLS = [
    "https://seller-vn.tiktok.com/chat?shop_region=VN",
    "https://seller-vn.tiktok.com/im?shop_region=VN",
    "https://seller-vn.tiktok.com/homepage?shop_region=VN",
]

# Intents that represent urgent customer issues and take priority over product-spec matches
ESCALATION_INTENTS = {"damaged_wrong_item", "cancel_or_change_order"}


def strip_vietnamese_accents(text: str) -> str:
    """Normalize Vietnamese text to lowercase ASCII for accent-insensitive matching."""
    if not text:
        return ""
    s = text.replace("đ", "d").replace("Đ", "D").lower()
    nfd = unicodedata.normalize("NFD", s)
    stripped = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    stripped = re.sub(r"[^\w\s&/+.-]", " ", stripped)
    return re.sub(r"\s+", " ", stripped).strip()


def normalize_vietnamese_lower(text: str) -> str:
    """Keep Vietnamese diacritics while normalizing case and punctuation."""
    if not text:
        return ""
    s = text.lower()
    s = re.sub(r"[^\w\s&/+.-]", " ", s, flags=re.UNICODE)
    return re.sub(r"\s+", " ", s).strip()


def load_faq_kb(faq_path: Path | str | None = None) -> dict[str, Any]:
    path = Path(faq_path) if faq_path else DEFAULT_FAQ_PATH
    return json.loads(path.read_text(encoding="utf-8"))


def _phrase_in_text(phrase: str, text: str) -> bool:
    """Check phrase match with word-boundary safety for short tokens (e.g. 'jt', 'vo')."""
    if not phrase or not text:
        return False
    # Use token boundary regex so 'jt' won't match inside another word, and 'vo' won't match 'voucher'
    pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"
    return re.search(pattern, text) is not None


def match_faq(vietnamese_msg: str, faq_path: Path | str | None = None) -> dict[str, Any]:
    """Match a Vietnamese customer message against the FAQ knowledge base.

    Returns:
        {
            "intent": str,
            "confidence": float,
            "reply_vi": str,
            "needs_human": bool,
            "matched_keywords": list[str],
        }
    """
    kb = load_faq_kb(faq_path)
    fallback = kb.get("default_fallback") or {
        "intent": "unknown_escalate",
        "reply_vi": (
            "Dạ chào anh/chị ạ ❤️ Shop đã tiếp nhận tin nhắn và chuyển nhân viên CSKH "
            "kiểm tra phản hồi anh/chị ngay trong ít phút nữa ạ!"
        ),
        "needs_human": True,
    }

    raw_msg = (vietnamese_msg or "").strip()
    if not raw_msg:
        return {
            "intent": fallback["intent"],
            "confidence": 0.0,
            "reply_vi": fallback["reply_vi"],
            "needs_human": True,
            "matched_keywords": [],
        }

    msg_lower = normalize_vietnamese_lower(raw_msg)
    msg_ascii = strip_vietnamese_accents(raw_msg)

    best_score = 0.0
    best_entry: dict[str, Any] | None = None
    best_matched: list[str] = []
    best_raw_strength = 0.0

    for entry in kb.get("faqs", []):
        intent = entry.get("intent", "")
        priority = float(entry.get("priority", 50))
        keywords = entry.get("keywords", [])

        # Deduplicate keywords by their accent-stripped canonical form so accented + unaccented
        # variants of the exact same phrase are not double-counted.
        canonical_hits: dict[str, tuple[float, str]] = {}
        for kw in keywords:
            kw_low = normalize_vietnamese_lower(kw)
            kw_asc = strip_vietnamese_accents(kw)
            if not kw_asc:
                continue

            exact_hit = _phrase_in_text(kw_low, msg_lower)
            ascii_hit = _phrase_in_text(kw_asc, msg_ascii)
            if not (exact_hit or ascii_hit):
                continue

            word_count = len(kw_asc.split())
            # Multi-word phrases carry higher specificity than single words
            w = 1.0 + 0.45 * max(0, word_count - 1) + min(0.35, len(kw_asc) * 0.025)
            if exact_hit:
                w += 0.15

            prev = canonical_hits.get(kw_asc)
            if prev is None or w > prev[0]:
                canonical_hits[kw_asc] = (w, kw)

        if not canonical_hits:
            continue

        raw_strength = sum(v[0] for v in canonical_hits.values())
        # Urgent escalation intents (damaged/wrong-item, cancel/change order) override
        # pure product-spec matches when a customer mentions a damaged/wrong SKU.
        intent_boost = 1.8 if intent in ESCALATION_INTENTS else 0.0
        total_score = raw_strength + intent_boost + (priority / 1000.0)

        if total_score > best_score:
            best_score = total_score
            best_entry = entry
            best_matched = [v[1] for v in canonical_hits.values()]
            best_raw_strength = raw_strength

    if best_entry is None:
        return {
            "intent": fallback["intent"],
            "confidence": 0.0,
            "reply_vi": fallback["reply_vi"],
            "needs_human": True,
            "matched_keywords": [],
        }

    # Map match strength smoothly to [0.55, 0.99]
    # Single short word (~1.05) -> ~0.68; single multi-word phrase (~1.7) -> ~0.82; 2+ phrases (~3.0+) -> ~0.95+
    confidence = min(0.99, round(0.45 + 0.54 * (1.0 - (1.0 / (1.0 + best_raw_strength * 0.95))), 3))
    needs_human = bool(best_entry.get("needs_human", False)) or (confidence < 0.55)

    return {
        "intent": best_entry["intent"],
        "confidence": confidence,
        "reply_vi": best_entry["reply_vi"],
        "needs_human": needs_human,
        "matched_keywords": best_matched,
    }


def _extract_unread_buyer_messages_from_dom(page) -> list[dict[str, Any]]:
    """Read-only DOM extraction of visible unread buyer chats from TikTok Seller IM/Chat."""
    try:
        items = page.evaluate(
            """() => {
                const out = [];
                const seen = new Set();
                const nodes = document.querySelectorAll('div, li, a');
                for (const el of nodes) {
                    const txt = (el.innerText || '').trim();
                    if (!txt || txt.length < 4 || txt.length > 320) continue;
                    // Look for conversation row patterns with unread badges or timestamps
                    const hasUnreadDot = !!el.querySelector('[class*="badge"], [class*="unread"], [class*="red-dot"]');
                    const lines = txt.split('\\n').map(s => s.trim()).filter(Boolean);
                    if (lines.length < 2) continue;
                    const looksLikeRow = hasUnreadDot || /未读|chưa đọc|unread/i.test(txt);
                    if (!looksLikeRow) continue;
                    // Skip header/nav blocks and Seller Center chrome
                    if (/商家中心|Seller Center|搜索功能|订单管理|商品管理|Kim Cát Tâm Điện|客户消息|助手/.test(txt)) continue;
                    const buyer = lines[0];
                    const msg = lines.length >= 2 ? lines[lines.length - 1] : '';
                    if (!buyer || !msg || buyer.length > 60) continue;
                    const key = buyer + '::' + msg;
                    if (seen.has(key)) continue;
                    seen.add(key);
                    out.push({buyer, message: msg, raw_lines: lines.slice(0, 5)});
                    if (out.length >= 20) break;
                }
                return out;
            }"""
        )
        return items or []
    except Exception:
        return []


def scan_unread_drafts(cdp_port: int = 9223, timeout_ms: int = 18000, faq_path: Path | str | None = None) -> dict[str, Any]:
    """STRICTLY READ-ONLY scan of unread buyer messages via CDP (new tab closed in finally).
    Generates Vietnamese FAQ draft replies WITHOUT sending or clicking any mutating button.
    """
    now_str = time.strftime("%Y-%m-%d %H:%M:%S")
    result: dict[str, Any] = {
        "ok": False,
        "mode": "read_only_drafts",
        "scanned_at": now_str,
        "cdp_port": cdp_port,
        "source_url": "",
        "unread_count_badge": None,
        "drafts": [],
        "note": "",
    }

    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        result["note"] = f"playwright unavailable: {exc}"
        return result

    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{int(cdp_port)}", timeout=8000)
            if not browser.contexts:
                result["note"] = f"No browser context on CDP {cdp_port}"
                return result
            ctx = browser.contexts[0]
            page = ctx.new_page()
            try:
                api_unread = [None]

                def _on_resp(resp) -> None:
                    if "shop_im/shop/user/get_shop_live_metrics" in resp.url:
                        try:
                            j = resp.json()
                            ml = (j.get("data") or {}).get("shop_live_metrics") or []
                            if ml:
                                api_unread[0] = int(ml[0].get("unread_count") or 0)
                        except Exception:
                            pass

                page.on("response", _on_resp)

                body_text = ""
                loaded_url = ""
                on_chat_page = False
                for candidate in BUYER_CHAT_URLS:
                    try:
                        try:
                            page.goto(candidate, wait_until="commit", timeout=timeout_ms)
                        except Exception:
                            pass
                        time.sleep(4.5)
                        loaded_url = page.url or candidate
                        body_text = page.inner_text("body") or ""
                        if "login" in loaded_url.lower():
                            result["note"] = "Seller Center session requires login; returning empty drafts."
                            result["source_url"] = loaded_url
                            return result
                        if (
                            ("chat" in loaded_url.lower() or "/im" in loaded_url.lower())
                            and len(body_text) > 120
                            and "404" not in body_text[:300]
                        ):
                            on_chat_page = True
                            break
                    except Exception:
                        continue

                result["source_url"] = loaded_url
                if api_unread[0] is not None:
                    result["unread_count_badge"] = api_unread[0]
                else:
                    for pat in (
                        r"(?:未读买家消息|买家消息|未读消息|未回复)\s*[:：]?\s*(\d+)",
                        r"(\d+)\s*(?:未读|unread|tin nhắn chưa đọc)",
                    ):
                        m = re.search(pat, body_text, flags=re.IGNORECASE)
                        if m:
                            result["unread_count_badge"] = int(m.group(1))
                            break

                rows = _extract_unread_buyer_messages_from_dom(page) if on_chat_page else []
                drafts = []
                for row in rows:
                    msg_text = row.get("message", "")
                    matched = match_faq(msg_text, faq_path=faq_path)
                    drafts.append(
                        {
                            "buyer": row.get("buyer", ""),
                            "incoming_message": msg_text,
                            "draft_only_not_sent": True,
                            **matched,
                        }
                    )
                result["drafts"] = drafts
                result["ok"] = True
                if not drafts:
                    if result["unread_count_badge"] == 0:
                        result["note"] = "Read-only scan verified 0 unread buyer messages (inbox clear)."
                    else:
                        result["note"] = (
                            "Read-only scan completed with 0 extractable unread buyer chat threads "
                            "(either inbox is clear or chat uses an iframe/sandboxed IM view)."
                        )
                else:
                    result["note"] = f"Generated {len(drafts)} draft replies (NOT sent)."
                return result
            finally:
                try:
                    page.close()
                except Exception:
                    pass
    except Exception as exc:
        result["note"] = f"Offline / CDP {cdp_port} unavailable: {exc}"
        return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="WF14b: Vietnamese Customer Service FAQ Matcher & Read-Only Unread Draft Helper"
    )
    ap.add_argument("--test-msg", type=str, help="Test a Vietnamese customer message against the FAQ matcher")
    ap.add_argument(
        "--scan-unread-drafts",
        action="store_true",
        help="Read-only CDP scan of unread buyer messages to generate draft replies (NEVER sends)",
    )
    ap.add_argument("--cdp-port", type=int, default=9223, help="Chrome CDP port (default 9223)")
    ap.add_argument("--faq-path", type=str, default=str(DEFAULT_FAQ_PATH), help="Path to vn_cs_faq.json")
    ap.add_argument("--out", type=str, default="", help="Optional path to save scan JSON output")
    args = ap.parse_args(argv)

    if args.test_msg is not None:
        res = match_faq(args.test_msg, faq_path=args.faq_path)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.scan_unread_drafts:
        res = scan_unread_drafts(cdp_port=args.cdp_port, faq_path=args.faq_path)
        if args.out:
            out_p = Path(args.out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
