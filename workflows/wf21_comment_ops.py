#!/usr/bin/env python3
"""
WF21: Compliant Official-Shop Public Comment Ops & Moderation Engine
(`workflows/wf21_comment_ops.py`).

STRICT COMPLIANCE BOUNDARY (Zero Fake Accounts / Zero Fake Reviews / Zero CAPTCHA Bypass):
  - Operates EXCLUSIVELY as the shop's OWN official or linked Marketing TikTok account
    (`Kim Cát Tâm Điện` / Boss's bound channel accounts) on our OWN public videos.
  - NEVER creates or operates fake customer accounts, NEVER posts fabricated buyer reviews.
  - NEVER bypasses login or CAPTCHA verification: pauses immediately and notifies Boss.

Core Conversion & Reputation Capabilities:
  1. `--mode login`: Opens dedicated persistent Chrome profile at TikTok Studio Comment Manager
     so Boss logs in once via QR code (isolated from WF3/WF5 Seller Center profiles!).
  2. `--mode pin-faq`: Posts & pins 1 transparent Official Shop FAQ comment per boosted/viral
     public video (Bình Dương warehouse 24h dispatch, exact live SKU combos, key objection killer),
     idempotently tracked in `config/comment_ops_ledger.json`.
  3. `--mode patrol`: Scans incoming comments on our own public videos in TikTok Studio:
     - `HARD_SPAM` / `MALICIOUS_NEGATIVE` -> flags (or deletes/hides with `--auto-hide-negative`)
     - `REAL_BUYER_QA` / `SERVICE_COMPLAINT` -> drafts (or posts with `--auto-reply-qa`) fast,
       native Vietnamese Official Shop replies turning genuine shopper questions into CVR lift!
  4. `--mode selftest`: Deterministic offline QA of Vietnamese comment classifier & FAQ templates.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_PATH = ROOT / "config" / "comment_faq_templates.json"
ACCOUNTS_PATH = ROOT / "config" / "channel_accounts.json"
BOOST_CFG_PATH = ROOT / "config" / "dishcloth_v2_boost_test.json"
LEDGER_PATH = ROOT / "config" / "comment_ops_ledger.json"

STUDIO_COMMENT_URL = "https://www.tiktok.com/tiktokstudio/comment"


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _load_ledger() -> dict:
    d = _load_json(LEDGER_PATH, {})
    if not isinstance(d, dict):
        d = {}
    d.setdefault("pinned_videos", {})
    d.setdefault("moderated_comments", {})
    d.setdefault("replied_comments", {})
    d.setdefault("patrol_runs", [])
    return d


def _resolve_account(alias: str) -> dict:
    cfg = _load_json(ACCOUNTS_PATH, {})
    want = (alias or cfg.get("default_account") or "official_shop").strip()
    for acc in (cfg.get("accounts") or []):
        if str(acc.get("alias") or "").strip() == want:
            return acc
    return {
        "alias": want,
        "display_name_vi": "Kim Cát Tâm Điện Official",
        "tiktok_handle": "",
        "comment_profile_dir": "config/tiktok_comment_profile_official",
    }


def _detect_channel() -> str | None:
    for p, ch in (
        (r"C:\Program Files\Google\Chrome\Application\chrome.exe", "chrome"),
        (r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe", "chrome"),
        (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", "msedge"),
    ):
        if Path(p).exists():
            return ch
    return None


def _has_captcha_or_login(page) -> tuple[bool, str]:
    url = (page.url or "").lower()
    if "/login" in url or "verify" in url:
        return True, f"need_login_or_verify (url={url[:80]})"
    try:
        body_head = (page.locator("body").inner_text(timeout=3000) or "")[:800].lower()
        for tok in ("登录 tiktok", "log in to tiktok", "đăng nhập vào tiktok", "sử dụng mã qr", "use qr code"):
            if tok in body_head:
                return True, f"need_login ({tok})"
        for sel in ("iframe[src*='captcha']", "div[id*='captcha']", "text=Verify to continue", "text=Kéo thanh trượt"):
            if page.locator(sel).first.is_visible(timeout=400):
                return True, f"captcha_detected ({sel})"
    except Exception:
        pass
    return False, ""


def classify_comment(text: str, templates: dict | None = None) -> dict:
    """Classify a Vietnamese comment on our own shop's public video cleanly & deterministically."""
    cfg = templates or _load_json(TEMPLATES_PATH, {})
    low = (text or "").strip().lower()
    neg = cfg.get("negative_spam_rules") or {}

    for kw in (neg.get("hard_spam_keywords") or []):
        if kw.lower() in low:
            return {
                "category": "HARD_SPAM",
                "matched": kw,
                "action": "delete_hide",
                "reply_vi": "",
                "reason_zh": f"命中竞品引流/垃圾广告词 ({kw})",
            }

    for kw in (neg.get("malicious_negative_keywords") or []):
        if kw.lower() in low:
            return {
                "category": "MALICIOUS_NEGATIVE",
                "matched": kw,
                "action": "delete_hide",
                "reply_vi": "",
                "reason_zh": f"命中恶意差评/抹黑词 ({kw})",
            }

    # Check real buyer Q&A & legitimate service issues (handle service issues via warm DM guidance!)
    for rule in (cfg.get("real_buyer_qa_rules") or []):
        for kw in (rule.get("keywords") or []):
            if kw.lower() in low:
                is_svc = rule.get("intent") == "service_issue_private"
                return {
                    "category": "SERVICE_COMPLAINT" if is_svc else "REAL_BUYER_QA",
                    "intent": rule.get("intent", ""),
                    "matched": kw,
                    "action": "reply_official",
                    "reply_vi": str(rule.get("reply_vi") or ""),
                    "reason_zh": f"{'真实售后求助→官方致歉引导私信补发' if is_svc else '真实买家咨询→官方秒回促转化'} ({kw})",
                }

    return {
        "category": "ORGANIC_NEUTRAL",
        "matched": "",
        "action": "keep",
        "reply_vi": "",
        "reason_zh": "普通自然互动评论，保留",
    }


def _comment_hash(author: str, text: str) -> str:
    return hashlib.sha1(f"{author.strip().lower()}||{text.strip().lower()}".encode("utf-8")).hexdigest()[:16]


def run_login(account_alias: str = "official_shop") -> dict:
    from playwright.sync_api import sync_playwright

    acc = _resolve_account(account_alias)
    pdir = ROOT / str(acc.get("comment_profile_dir") or "config/tiktok_comment_profile_official")
    pdir.mkdir(parents=True, exist_ok=True)
    ch = _detect_channel()

    print(f"=== [WF21 登录引导] 账号={acc.get('alias')} ({acc.get('display_name_vi')}) | Profile={pdir} ===", flush=True)
    print("  请在弹出的 Chrome 窗口中使用手机 TikTok 官方号扫码登录 TikTok Studio（绝不绕过验证码），登录成功进入评论管理页后程序将自动保存登录态并退出！", flush=True)

    with sync_playwright() as p:
        kw: dict[str, Any] = dict(
            user_data_dir=str(pdir), headless=False, viewport={"width": 1366, "height": 860},
            args=["--disable-blink-features=AutomationControlled"],
        )
        if ch:
            kw["channel"] = ch
        ctx = p.chromium.launch_persistent_context(**kw)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(STUDIO_COMMENT_URL, wait_until="domcontentloaded", timeout=45000)
            t0 = time.time()
            while time.time() - t0 < 300:
                time.sleep(3)
                blocked, reason = _has_captcha_or_login(page)
                if not blocked and "tiktokstudio" in (page.url or "").lower():
                    print(f"  [SUCCESS ✅] 已检测到 TikTok Studio 登录态 ({page.url})！以后 WF21 将自动复用该账号控评与置顶官方 FAQ。", flush=True)
                    time.sleep(2)
                    return {"ok": True, "account": acc.get("alias"), "url": page.url}
            print("  [TIMEOUT] 5分钟内未完成登录，可稍后重新运行 `--mode login`。", flush=True)
            return {"ok": False, "error": "login_timeout"}
        finally:
            try:
                ctx.close()
            except Exception:
                pass


def run_pin_faq(
    sku: str = "dishcloth_zero_vn",
    video_ids: list[str] | None = None,
    account_alias: str = "official_shop",
    dry_run: bool = False,
) -> dict:
    templates = _load_json(TEMPLATES_PATH, {})
    faq_entry = (templates.get("sku_pinned_faqs") or {}).get(sku)
    if not faq_entry:
        raise ValueError(f"No pinned FAQ template configured for SKU={sku} in {TEMPLATES_PATH}")

    faq_vi = str(faq_entry.get("pinned_faq_vi") or "").strip()
    targets: list[dict] = []
    if video_ids:
        for vid in video_ids:
            targets.append({"item_id": str(vid).strip(), "slot_id": sku})
    else:
        bcfg = _load_json(BOOST_CFG_PATH, {})
        for v in (bcfg.get("boosted_videos") or []):
            if v.get("item_id"):
                targets.append({"item_id": str(v["item_id"]), "slot_id": str(v.get("slot_id") or sku)})

    ledger = _load_ledger()
    pending = [t for t in targets if t["item_id"] not in ledger["pinned_videos"]]

    print(f"=== [WF21 官方透明置顶 FAQ] SKU={sku} | 目标={len(targets)} | 待置顶={len(pending)} | dry_run={dry_run} ===", flush=True)
    print(f"  官方话术(越): {faq_vi}", flush=True)
    if dry_run or not pending:
        for t in pending:
            print(f"  [DRY-RUN] 将以官方号在自家视频 item_id={t['item_id']} ({t['slot_id']}) 下发布并置顶上述官方 FAQ", flush=True)
        return {"ok": True, "dry_run": dry_run, "pending": len(pending), "posted": 0}

    from playwright.sync_api import sync_playwright

    acc = _resolve_account(account_alias)
    pdir = ROOT / str(acc.get("comment_profile_dir") or "config/tiktok_comment_profile_official")
    pdir.mkdir(parents=True, exist_ok=True)
    ch = _detect_channel()
    handle = str(acc.get("tiktok_handle") or "").strip().lstrip("@")
    posted = 0

    with sync_playwright() as p:
        kw: dict[str, Any] = dict(
            user_data_dir=str(pdir), headless=False, viewport={"width": 1366, "height": 860},
            args=["--disable-blink-features=AutomationControlled"],
        )
        if ch:
            kw["channel"] = ch
        ctx = p.chromium.launch_persistent_context(**kw)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(STUDIO_COMMENT_URL, wait_until="domcontentloaded", timeout=45000)
            time.sleep(3)
            blocked, reason = _has_captcha_or_login(page)
            if blocked:
                msg = f"检测到 TikTok 账号未登录或需安全验证 ({reason})，已安全暂停。请先双击 一键登录TikTok评论区_供WF21置顶与控评复用.bat 扫码登录官方号！"
                print(f"  [SAFE PAUSE] {msg}", flush=True)
                return {"ok": False, "need_login": True, "error": msg}

            for t in pending:
                iid = t["item_id"]
                v_url = f"https://www.tiktok.com/@{handle}/video/{iid}" if handle else f"https://www.tiktok.com/video/{iid}"
                print(f"  -> 打开自家视频: {v_url}", flush=True)
                page.goto(v_url, wait_until="domcontentloaded", timeout=45000)
                time.sleep(4)
                blocked2, reason2 = _has_captcha_or_login(page)
                if blocked2:
                    print(f"  [SAFE PAUSE] 触发验证/登录拦截 ({reason2})，立即停止。", flush=True)
                    break
                # Locate TikTok web comment input box
                box = page.locator("div[contenteditable='true'][data-e2e='comment-input'], div[contenteditable='true'][role='textbox']").first
                if not box.is_visible(timeout=8000):
                    print(f"  [SKIP] 未找到视频 {iid} 评论输入框（可能尚未公开或需核对 handle）", flush=True)
                    continue
                box.click()
                time.sleep(0.5)
                page.keyboard.type(faq_vi, delay=18)
                time.sleep(0.8)
                post_btn = page.locator("div[data-e2e='comment-post'], button:has-text('Post'), button:has-text('Đăng'), button:has-text('发布')").first
                post_btn.click()
                time.sleep(3.5)

                # Attempt to click Pin (Ghim / 置顶 / Pin) on our newly posted official comment
                pinned_ok = False
                try:
                    more_btn = page.locator("div[data-e2e='comment-more'], button[aria-label*='More'], svg").first
                    if more_btn.is_visible(timeout=2500):
                        more_btn.click()
                        time.sleep(0.8)
                        pin_opt = page.locator("text=/^(Pin|Ghim|置顶)$/i").first
                        if pin_opt.is_visible(timeout=2000):
                            pin_opt.click()
                            time.sleep(1.0)
                            pinned_ok = True
                except Exception:
                    pass

                ledger["pinned_videos"][iid] = {
                    "sku": sku,
                    "slot_id": t["slot_id"],
                    "account": acc.get("alias"),
                    "posted_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "pinned_ui_confirmed": pinned_ok,
                    "comment_vi": faq_vi,
                }
                _save_json(LEDGER_PATH, ledger)
                posted += 1
                print(f"  [POSTED ✅] item_id={iid} 官方FAQ已发布 | pin_confirmed={pinned_ok}", flush=True)
        finally:
            try:
                ctx.close()
            except Exception:
                pass
    return {"ok": True, "posted": posted, "pending": len(pending) - posted}


def run_patrol(
    account_alias: str = "official_shop",
    auto_hide_negative: bool = False,
    auto_reply_qa: bool = False,
    dry_run: bool = False,
) -> dict:
    from playwright.sync_api import sync_playwright

    acc = _resolve_account(account_alias)
    pdir = ROOT / str(acc.get("comment_profile_dir") or "config/tiktok_comment_profile_official")
    pdir.mkdir(parents=True, exist_ok=True)
    templates = _load_json(TEMPLATES_PATH, {})
    ledger = _load_ledger()
    ch = _detect_channel()

    print(
        f"=== [WF21 官方评论区巡检] 账号={acc.get('alias')} | auto_hide_neg={auto_hide_negative} | auto_reply_qa={auto_reply_qa} | dry_run={dry_run} ===",
        flush=True,
    )
    summary = {"scanned": 0, "negative_flagged": 0, "negative_hidden": 0, "qa_matched": 0, "qa_replied": 0}

    with sync_playwright() as p:
        kw: dict[str, Any] = dict(
            user_data_dir=str(pdir), headless=False, viewport={"width": 1366, "height": 860},
            args=["--disable-blink-features=AutomationControlled"],
        )
        if ch:
            kw["channel"] = ch
        ctx = p.chromium.launch_persistent_context(**kw)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(STUDIO_COMMENT_URL, wait_until="domcontentloaded", timeout=45000)
            time.sleep(4)
            blocked, reason = _has_captcha_or_login(page)
            if blocked:
                msg = f"TikTok Studio 未登录或需人工安全验证 ({reason})，已安全暂停。请先运行 `python workflows/wf21_comment_ops.py --mode login` 扫码登录官方号！"
                print(f"  [SAFE PAUSE] {msg}", flush=True)
                return {"ok": False, "need_login": True, "error": msg}

            # Read visible comment cards in TikTok Studio Comment Manager
            rows = page.locator("div[class*='comment-item'], div[data-tt*='Comment'], tr")
            cnt = min(50, rows.count())
            for i in range(cnt):
                row = rows.nth(i)
                try:
                    raw_txt = (row.inner_text(timeout=1500) or "").strip()
                except Exception:
                    continue
                if len(raw_txt) < 4:
                    continue
                lines = [ln.strip() for ln in raw_txt.splitlines() if ln.strip()]
                author = lines[0][:40] if lines else "user"
                body = " ".join(lines[1:3]) if len(lines) > 1 else raw_txt
                chash = _comment_hash(author, body)
                cls = classify_comment(body, templates)
                summary["scanned"] += 1

                if cls["action"] == "delete_hide":
                    summary["negative_flagged"] += 1
                    print(f"  [⚠️ 差评/引流] {author}: {body[:70]} -> {cls['reason_zh']}", flush=True)
                    if auto_hide_negative and not dry_run and chash not in ledger["moderated_comments"]:
                        try:
                            del_btn = row.locator("button:has-text('Delete'), button:has-text('Xóa'), button:has-text('删除'), svg[data-icon='delete']").first
                            if del_btn.is_visible(timeout=1500):
                                del_btn.click()
                                time.sleep(0.8)
                                conf = page.locator("button:has-text('Delete'), button:has-text('Xóa'), button:has-text('删除'), button:has-text('确认')").last
                                if conf.is_visible(timeout=2000):
                                    conf.click()
                                    time.sleep(1.2)
                                summary["negative_hidden"] += 1
                                ledger["moderated_comments"][chash] = {
                                    "author": author, "body": body[:200], "category": cls["category"],
                                    "matched": cls["matched"], "deleted_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                                }
                        except Exception as exc:
                            print(f"    [WARN] 删除按钮点击失败: {exc}", flush=True)

                elif cls["action"] == "reply_official":
                    summary["qa_matched"] += 1
                    print(f"  [💬 真实买家问答] {author}: {body[:70]} -> {cls['reason_zh']}", flush=True)
                    if auto_reply_qa and not dry_run and chash not in ledger["replied_comments"] and cls.get("reply_vi"):
                        try:
                            rep_btn = row.locator("button:has-text('Reply'), button:has-text('Trả lời'), button:has-text('回复')").first
                            if rep_btn.is_visible(timeout=1500):
                                rep_btn.click()
                                time.sleep(0.6)
                                inp = row.locator("input, textarea, div[contenteditable='true']").first
                                if inp.is_visible(timeout=2000):
                                    inp.click()
                                    page.keyboard.type(cls["reply_vi"], delay=15)
                                    time.sleep(0.5)
                                    send_b = row.locator("button:has-text('Post'), button:has-text('Gửi'), button:has-text('发送'), button:has-text('回复')").last
                                    send_b.click()
                                    time.sleep(1.5)
                                    summary["qa_replied"] += 1
                                    ledger["replied_comments"][chash] = {
                                        "author": author, "question": body[:200], "reply_vi": cls["reply_vi"],
                                        "replied_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                                    }
                        except Exception as exc:
                            print(f"    [WARN] 回复失败: {exc}", flush=True)

            ledger["patrol_runs"].append({"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "account": acc.get("alias"), **summary})
            ledger["patrol_runs"] = ledger["patrol_runs"][-50:]
            _save_json(LEDGER_PATH, ledger)
        finally:
            try:
                ctx.close()
            except Exception:
                pass
    print(f"[WF21 PATROL DONE] {summary}", flush=True)
    return {"ok": True, **summary}


def run_selftest() -> bool:
    templates = _load_json(TEMPLATES_PATH, {})
    cases = [
        ("Shop ơi giao về HCM mất mấy ngày, có freeship không?", "REAL_BUYER_QA"),
        ("Chà chảo chống dính có bị xước chảo không shop?", "REAL_BUYER_QA"),
        ("Combo 20 miếng giá bao nhiêu vậy ạ?", "REAL_BUYER_QA"),
        ("Đồ lừa đảo hàng rác đừng mua mọi người ơi", "MALICIOUS_NEGATIVE"),
        ("Inbox mình bán rẻ hơn nhắn zalo 0912345678", "HARD_SPAM"),
        ("Shop ơi đơn mình bị giao thiếu 2 miếng hỗ trợ giúp", "SERVICE_COMPLAINT"),
        ("Khăn này dùng thích lắm luôn á!", "ORGANIC_NEUTRAL"),
    ]
    all_ok = True
    print("=== [WF21 合规控评 & 官方问答引擎自检] ===", flush=True)
    for txt, expect in cases:
        res = classify_comment(txt, templates)
        ok = res["category"] == expect
        all_ok = all_ok and ok
        print(f"  [{'PASS' if ok else 'FAIL'}] expect={expect:18s} got={res['category']:18s} | {txt[:46]} | {res['reason_zh']}", flush=True)
    faqs = templates.get("sku_pinned_faqs") or {}
    print(f"  已载入官方透明置顶 FAQ 模板 SKU 数: {len(faqs)} ({', '.join(faqs.keys())})", flush=True)
    return all_ok


def main():
    ap = argparse.ArgumentParser(description="WF21: Compliant Official-Shop Comment Moderation & Pinned FAQ Ops")
    ap.add_argument("--mode", choices=["selftest", "login", "pin-faq", "patrol"], default="selftest")
    ap.add_argument("--sku", default="dishcloth_zero_vn", help="SKU key for --mode pin-faq")
    ap.add_argument("--video-ids", default="", help="Optional comma-separated video item_ids for --mode pin-faq")
    ap.add_argument("--account", default="official_shop", help="Account alias from config/channel_accounts.json")
    ap.add_argument("--dry-run", action="store_true", help="Preview actions without posting/deleting")
    ap.add_argument("--auto-hide-negative", action="store_true", help="Auto-delete/hide flagged spam & malicious negative comments on our own videos")
    ap.add_argument("--auto-reply-qa", action="store_true", help="Auto-reply to real Vietnamese buyer questions as the Official Shop")
    args = ap.parse_args()

    if args.mode == "selftest":
        ok = run_selftest()
        sys.exit(0 if ok else 1)
    elif args.mode == "login":
        res = run_login(args.account)
        sys.exit(0 if res.get("ok") else 1)
    elif args.mode == "pin-faq":
        vids = [v.strip() for v in args.video_ids.split(",") if v.strip()] or None
        res = run_pin_faq(sku=args.sku, video_ids=vids, account_alias=args.account, dry_run=args.dry_run)
        sys.exit(0 if res.get("ok") else 1)
    elif args.mode == "patrol":
        res = run_patrol(
            account_alias=args.account,
            auto_hide_negative=args.auto_hide_negative,
            auto_reply_qa=args.auto_reply_qa,
            dry_run=args.dry_run,
        )
        sys.exit(0 if res.get("ok") else 1)


if __name__ == "__main__":
    main()
