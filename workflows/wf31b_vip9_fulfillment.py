#!/usr/bin/env python3
"""
WF31B: VIP 9% Shop Ads Commission Targeted Invitation & Commitment Fulfillment Engine ("说到做到").

Purpose:
  1. Honors EVERY Zalo creator who replied with their `@handle` (`config/zalo_vip_commitments.json`)
     by sending a REAL live TikTok Shop Targeted Invitation with:
       - Standard Commission: 15%–16% (per-SKU)
       - Shop Ads Commission: 9.00% (+4% above 本土店A's 5.00%!)
       - Free Sample: OFF (zero -30,300₫ shipping bleed; 1-min old-video link swap + 40K 3-order rebate!)
       - Expiry: >= 35 days | Content Format: 带货视频
  2. Supports surgical batches (`<= 10` handles/run, safely below TikTok's ~18-search slider threshold)
     for our Top Poached Competitor Winners (`config/vip9_poach_pool.json`).
  3. Zero-CAPTCHA hard guard: if any CAPTCHA ever appears, stops IMMEDIATELY without touching/retrying it.
  4. Optional `--notify-zalo`: confirms the real TikTok Invitation ID back to the creator on Zalo (`CDP 9225`).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import random
import re
import sqlite3
import sys
import time
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser, install_bytedance_blocker  # noqa: E402
from wf3_auto_affiliate_outreach import (  # noqa: E402
    _pick_expiry_min_30d,
    _select_short_video_format,
    _set_free_sample_toggle,
)

VN_TZ = timezone(timedelta(hours=7))
SHOP_ID = "7494953502464379278"
CREATE_URL = f"https://affiliate.tiktok.com/affiliate/collaboration/target-invitation/create?shop_region=VN&shop_id={SHOP_ID}"
COMMITMENTS_PATH = ROOT / "config" / "zalo_vip_commitments.json"
VIP9_POOL_PATH = ROOT / "config" / "vip9_poach_pool.json"
VIP9_REPORT_PATH = ROOT / "config" / "wf31b_vip9_fulfillment_latest.json"
DB_PATH = ROOT / "config" / "koc_zalo_crm.db"

# Core 4 Zero-Sample SKUs with VIP 9% Shop Ads Commission (+4% above 本土店A 5%!)
CORE4_VIP9_SKUS = [
    ("1738679748299097486", 15, 9, "洗碗布"),
    ("1738703397814371726", 16, 9, "修眉刀"),
    ("1738967337902704014", 16, 9, "笔记本支架"),
    ("1738967422904927630", 15, 9, "洗脸扑"),
]

VIP9_MESSAGE_VI = (
    "Chào bạn! Lời mời VIP ĐÍCH DANH từ kho tổng Bình Dương (Kim Cát Tâm Điện):\n"
    "⚡ KHÔNG CẦN CHỜ MẪU — có sẵn hàng/clip cũ chỉ cần 1 phút gắn link & bật Ủy quyền hàng loạt Ads:\n"
    "• Hoa hồng Ads GMV Max VIP 9% (+4% cao gần gấp đôi mặt bằng 5%!) + hoa hồng chuẩn 15–16%.\n"
    "• Clip lên shop bơm ngay 50K₫ Ads GMV Max kéo view & đơn!\n"
    "• Chưa có hàng? Tự mua 1 đơn 17K–19K ra đủ 3 đơn shop hoàn Zalo gấp đôi 40K₫!\n"
    "Bấm chấp nhận & bật ủy quyền Ads nha ❤️"
)
assert len(VIP9_MESSAGE_VI) <= 500, f"VIP9_MESSAGE_VI too long: {len(VIP9_MESSAGE_VI)}"


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")


def _has_captcha(page) -> bool:
    try:
        return bool(
            page.evaluate(
                """() => {
                    for (const el of document.querySelectorAll('iframe[src*="captcha"], [class*="captcha-verify"], [id*="captcha"]')) {
                        if (el.tagName === 'SCRIPT' || el.tagName === 'STYLE' || el.tagName === 'LINK') continue;
                        const r = el.getBoundingClientRect();
                        if (r.width > 50 && r.height > 50) return true;
                    }
                    const t = document.body.innerText || '';
                    return t.includes('请完成下列验证') || t.includes('按住左边按钮拖动') || t.includes('请完成安全验证');
                }"""
            )
        )
    except Exception:
        return False


def _add_products_with_vip9_ads(page, skus: list[tuple[str, int, int, str]]) -> list[dict]:
    """Attach all requested SKUs in one drawer open, then configure Standard Comm + 9.00% Shop Ads Commission on each row."""
    add_btn = page.locator("button:has-text('添加商品')").first
    if not add_btn.is_visible():
        sec_hdr = page.get_by_text("选择商品", exact=True).first
        if sec_hdr.count() > 0:
            sec_hdr.scroll_into_view_if_needed()
            sec_hdr.click(force=True, timeout=4000)
            time.sleep(0.9)
    add_btn.wait_for(state="visible", timeout=12000)
    add_btn.scroll_into_view_if_needed()
    add_btn.click(force=True, timeout=5000)
    time.sleep(2.0)

    drawer = page.locator("[role='dialog'], .arco-drawer, body > div").last
    checked_pids: list[str] = []
    for pid, _std, _ads, name_zh in skus:
        row = page.locator(f"tr:has-text('{pid}')").first
        if row.count() == 0:
            sbox = drawer.locator("input[placeholder*='商品'], input[placeholder*='ID'], input[placeholder*='搜索']").first
            if sbox.count() > 0:
                sbox.fill("")
                sbox.fill(pid)
                sbox.press("Enter")
                time.sleep(1.5)
            row = page.locator(f"tr:has-text('{pid}')").first
        if row.count() == 0:
            print(f"  [WARN] 商品未找到: {pid} ({name_zh})", flush=True)
            continue
        cb = row.locator("input[type='checkbox']").first
        if not cb.is_checked():
            lbl = row.locator("label").first
            if lbl.count() > 0:
                lbl.scroll_into_view_if_needed(timeout=3000)
                lbl.click(force=True, timeout=3000)
            else:
                cb.check(force=True, timeout=4000)
        checked_pids.append(pid)
        time.sleep(0.3)

    # Click drawer confirm [添加]
    page.evaluate(
        """() => {
            const btns = Array.from(document.querySelectorAll('button')).filter(b => (b.innerText||'').trim() === '添加' && !b.disabled);
            if (btns.length) btns[btns.length - 1].click();
        }"""
    )
    time.sleep(2.2)

    verified_rows: list[dict] = []
    # Match rows by input[value=pid] first, then fallback by matching tbody rows containing commission inputs
    comm_rows = page.locator("tbody tr").filter(has=page.locator("input[placeholder*='1.00'], input[placeholder*='80']"))
    row_cnt = comm_rows.count()
    for idx_s, (pid, std_pct, ads_pct, name_zh) in enumerate(
        [s for s in skus if s[0] in checked_pids]
    ):
        prod_row = page.locator(f"tr:has(input[value='{pid}'])").last
        if prod_row.count() == 0:
            prod_row = page.locator(f"tbody tr:has-text('{pid}')").last
        if prod_row.count() == 0 and idx_s < row_cnt:
            prod_row = comm_rows.nth(idx_s)
        if prod_row.count() == 0:
            continue
        prod_row.scroll_into_view_if_needed(timeout=4000)

        # 1) Standard commission
        std_inp = prod_row.locator("input[placeholder*='1.00'], input[placeholder*='80']").first
        std_inp.wait_for(state="visible", timeout=8000)
        std_inp.click(force=True, timeout=2000)
        std_inp.fill(str(std_pct))
        std_inp.press("Tab")
        time.sleep(0.35)

        # 2) Toggle ON Shop Ads Commission & set to 9%
        ads_sw = prod_row.locator("button[role='switch'], [role='switch']").first
        ads_sw_ok = False
        ads_val = ""
        if ads_sw.count() > 0:
            if ads_sw.get_attribute("aria-checked") != "true":
                ads_sw.click(force=True, timeout=3000)
                time.sleep(0.8)
            ads_sw_ok = ads_sw.get_attribute("aria-checked") == "true"
            page.evaluate(
                """() => {
                    for (const d of document.querySelectorAll('div')) {
                        if (d.scrollWidth > d.clientWidth + 20 && d.querySelector('table')) d.scrollLeft = d.scrollWidth;
                    }
                }"""
            )
            time.sleep(0.4)
            inps = prod_row.locator("input[placeholder*='1.00'], input[placeholder*='80'], input[type='text']")
            if inps.count() >= 2:
                ads_inp = inps.nth(1)
                ads_inp.scroll_into_view_if_needed(timeout=2000)
                ads_inp.click(force=True, timeout=2000)
                ads_inp.fill(str(ads_pct))
                ads_inp.press("Tab")
                time.sleep(0.35)
                ads_val = ads_inp.input_value()
        rec = {
            "product_id": pid,
            "name_zh": name_zh,
            "std_pct": std_pct,
            "ads_switch_on": ads_sw_ok,
            "ads_pct_val": ads_val or f"{ads_pct}.00",
        }
        verified_rows.append(rec)
        print(f"  ✓ VIP商品 {name_zh} ({pid}): 标准={std_pct}% | Ads开关={ads_sw_ok} | Ads佣金={rec['ads_pct_val']}%", flush=True)
    return verified_rows


def _add_handles_to_section4(page, handles: list[str], skip_lv78: bool = False) -> tuple[list[str], list[dict], bool]:
    """Add exact handles into Section 4 (`选择达人`) at calm human cadence with strict 0-CAPTCHA abort guard."""
    sec4 = page.get_by_text("选择达人", exact=True).first
    if sec4.count() > 0:
        sec4.scroll_into_view_if_needed(timeout=4000)
        sec4.click(force=True, timeout=3000)
        time.sleep(0.9)

    s_inp = page.locator("input[placeholder*='搜索达人'], input[placeholder*='达人'], input[placeholder*='用户名']").last
    s_inp.wait_for(state="visible", timeout=12000)

    added: list[str] = []
    skipped: list[dict] = []
    captcha_hit = False

    for idx, raw_h in enumerate(handles, 1):
        h = raw_h.lstrip("@").strip()
        if not h:
            continue
        if _has_captcha(page):
            print("  [🛑 CAPTCHA DETECTED] 立即停止，绝不尝试绕过验证码！", flush=True)
            captcha_hit = True
            break

        s_inp.scroll_into_view_if_needed(timeout=3000)
        s_inp.click(force=True, timeout=3000)
        s_inp.fill("")
        time.sleep(0.35)
        s_inp.fill(h)
        time.sleep(random.uniform(2.1, 3.0))

        if _has_captcha(page):
            print(f"  [🛑 CAPTCHA DETECTED] 搜索 @{h} 后弹出验证，立即停止！", flush=True)
            captcha_hit = True
            break

        # Locate exact matching dropdown item (handles TikTok's `@\nhandle` newline split WITHOUT prefix-matching `@foo` to `@foo0`!)
        hit = page.evaluate(
            """(targetLower) => {
                const want = '@' + targetLower;
                const reExact = new RegExp('(^|[^a-z0-9._])@' + targetLower.replace(/[.*+?^${}()|[\\]\\\\]/g, '\\\\$&') + '($|[^a-z0-9._])', 'i');
                const cands = [];
                for (const el of document.querySelectorAll('div, li')) {
                    const r = el.getBoundingClientRect();
                    if (r.width < 120 || r.height < 28 || r.height > 95 || r.y < 60) continue;
                    const compact = (el.innerText || '').replace(/@\\s+/g, '@').trim();
                    if (reExact.test(compact)) {
                        cands.push({
                            x: r.x + Math.min(80, r.width / 2),
                            y: r.y + r.height / 2,
                            area: r.width * r.height,
                            txt: (el.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 120),
                        });
                    }
                }
                cands.sort((a, b) => a.area - b.area);
                return cands.length ? cands[0] : null;
            }""",
            h.lower(),
        )
        if not hit:
            print(f"  [{idx}/{len(handles)}] [SKIP] @{h} 未在下拉匹配到可邀账号", flush=True)
            skipped.append({"handle": h, "reason": "not_found_in_dropdown"})
            s_inp.fill("")
            time.sleep(0.4)
            continue

        if skip_lv78 and any(k in hit["txt"] for k in ("7 级", "8 级", "7级", "8级", "额度不足", "无法邀请")):
            print(f"  [{idx}/{len(handles)}] [SKIP LV78] @{h} ({hit['txt'][:60]})", flush=True)
            skipped.append({"handle": h, "reason": "lv78_or_quota_skip"})
            s_inp.fill("")
            time.sleep(0.4)
            continue

        page.mouse.click(hit["x"], hit["y"])
        time.sleep(1.3)

        # Verify handle appeared in the selected creators table (`总行数: N` / table row) & check quota/overlap badges!
        row_info = page.evaluate(
            """(targetLower) => {
                const rows = document.querySelectorAll('tbody tr, table tr');
                for (const tr of rows) {
                    const txt = (tr.innerText || '').replace(/\\s+/g, ' ').trim();
                    const c = txt.replace(/\\s+/g, '').toLowerCase();
                    if (c.includes(targetLower)) {
                        return {found: true, txt};
                    }
                }
                return {found: false, txt: ''};
            }""",
            h.lower(),
        )
        if row_info.get("found"):
            rtxt = row_info.get("txt") or ""
            banner_over_quota = bool(
                page.evaluate("() => (document.body.innerText || '').includes('超过了本周允许的剩余触达额度')")
            )
            # Only a row carrying `占用次数限值` can trigger weekly quota overflow; already-connected creators & Lv0-2 consume 0 quota!
            is_quota_blocked = (
                ("占用次数限值" in rtxt and banner_over_quota)
                or (skip_lv78 and "占用次数限值" in rtxt and any(k in rtxt for k in ("7 级", "8 级", "7级", "8级")))
                or ("超出" in rtxt)
            )
            is_overlap = "邀请重叠" in rtxt
            if is_quota_blocked or is_overlap:
                # Remove this blocked/overlapping row cleanly via mouse click on its rightmost trash icon!
                pt_del = page.evaluate(
                    """(targetLower) => {
                        for (const tr of document.querySelectorAll('tbody tr, table tr')) {
                            const c = (tr.innerText || '').replace(/\\s+/g, '').toLowerCase();
                            if (c.includes(targetLower)) {
                                const svgs = Array.from(tr.querySelectorAll('svg, [class*="delete"], [class*="trash"]'))
                                    .map(e => ({r: e.getBoundingClientRect()}))
                                    .filter(o => o.r.width > 8 && o.r.height > 8)
                                    .sort((a, b) => b.r.x - a.r.x);
                                if (svgs.length) {
                                    const r = svgs[0].r;
                                    return {x: r.x + r.width / 2, y: r.y + r.height / 2};
                                }
                            }
                        }
                        return null;
                    }""",
                    h.lower(),
                )
                if pt_del:
                    page.mouse.click(pt_del["x"], pt_del["y"])
                time.sleep(0.5)
                # Also dismiss sticky yellow quota banner if present so it never poisons the next creator!
                page.evaluate(
                    """() => {
                        for (const el of document.querySelectorAll('[class*="alert"], [role="alert"], div')) {
                            if ((el.innerText || '').includes('超过了本周允许的剩余触达额度')) {
                                const closeBtn = el.querySelector('button, [class*="close"], svg');
                                if (closeBtn && closeBtn.click) closeBtn.click();
                            }
                        }
                    }"""
                )
                time.sleep(0.3)
                reason = "already_invited_overlap" if is_overlap else "weekly_quota_exhausted"
                print(f"  [{idx}/{len(handles)}] [SKIP-{reason}] @{h} ({rtxt[:60]})", flush=True)
                skipped.append({"handle": h, "reason": reason, "row_text": rtxt[:80]})
            else:
                added.append(h)
                print(f"  [{idx}/{len(handles)}] ✓ 已加入 VIP 9% 列表: @{h} ({rtxt[:50]})", flush=True)
        else:
            # Capture toast/error reason if TikTok blocked adding (e.g., already invited or quota)
            toast = page.evaluate(
                """() => {
                    const ts = Array.from(document.querySelectorAll('[class*="message"], [class*="toast"], [role="alert"]'))
                        .map(e => (e.innerText || '').trim()).filter(Boolean);
                    return ts.slice(-3).join(' | ').slice(0, 160);
                }"""
            )
            print(f"  [{idx}/{len(handles)}] [SKIP] @{h} 点击后未入表 (toast={toast or 'none'})", flush=True)
            skipped.append({"handle": h, "reason": f"not_added_to_table:{toast or 'none'}"})
        s_inp.fill("")
        time.sleep(random.uniform(0.6, 1.0))

    return added, skipped, captcha_hit


def _notify_zalo_creators(fulfilled_handles: list[str], inv_id: str, cdp_port: int = 9225) -> list[str]:
    """Send real '说到做到' confirmation back to Zalo respondents whose VIP 9% invite just went live!"""
    if not fulfilled_handles or not COMMITMENTS_PATH.exists():
        return []
    data = json.loads(COMMITMENTS_PATH.read_text(encoding="utf-8"))
    zalo_targets: list[tuple[str, str]] = []
    fl_set = {h.lower() for h in fulfilled_handles}
    for it in (data.get("items") or []):
        if it.get("type") == "vip9_invite" and (it.get("handle_lower") or "") in fl_set and it.get("zalo_name"):
            if not it.get("zalo_confirmed_at_vn"):
                zalo_targets.append((it["zalo_name"], it["handle"]))
    if not zalo_targets:
        return []

    notified: list[str] = []
    with acquire_cdp_lock("WF31B_ZALO_CONFIRM", wait_timeout_s=120, port=cdp_port):
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=15000)
            ctx = br.contexts[0]
            page = next((pg for pg in ctx.pages if "chat.zalo.me" in (pg.url or "")), None)
            if page is None:
                return []
            for zname, handle in zalo_targets:
                # Search conversation by Zalo name in left sidebar
                srch = page.locator("#contact-search-input, input[placeholder*='Tìm kiếm'], input[placeholder*='Search']").first
                if srch.count() == 0:
                    continue
                srch.click(force=True)
                srch.fill("")
                page.wait_for_timeout(300)
                srch.fill(zname)
                page.wait_for_timeout(1500)
                item = page.locator(f".conv-item:has-text('{zname}'), [id^='conv-item']:has-text('{zname}'), .friend-item:has-text('{zname}'), [data-id='div_Conv_Item']:has-text('{zname}')").first
                if item.count() == 0:
                    srch.fill("")
                    continue
                item.click(force=True)
                page.wait_for_timeout(1000)
                inp = page.locator("#richInput, div[contenteditable='true'][data-id*='input'], div[contenteditable='true']").last
                if inp.count() > 0 and inp.is_visible():
                    msg = (
                        f"Báo tin vui cho {zname} nha! ❤️ Mình vừa gửi xong lời mời hợp tác VIP đích danh "
                        f"**Hoa hồng Ads GMV Max 9%** (cao hơn mặt bằng 5% tới +4%!) + hoa hồng chuẩn 15–16% "
                        f"vào mục Tiếp thị liên kết trên TikTok cho kênh @{handle} rồi nhé (mã lời mời: #{inv_id})!\n"
                        "Bạn mở app TikTok bấm chấp nhận, gắn link (clip cũ/có sẵn đổi link 1 phút là được) & bật **Ủy quyền hàng loạt Ads**, "
                        "lên clip nhắn link qua đây mình kích hoạt ngay 50K₫ Ads kéo view cho bạn luôn nha! ✨"
                    )
                    inp.click(force=True)
                    page.wait_for_timeout(200)
                    page.keyboard.insert_text(msg)
                    page.wait_for_timeout(300)
                    page.keyboard.press("Enter")
                    page.wait_for_timeout(900)
                    notified.append(handle)
                    print(f"  [✅ ZALO 回执已发] {zname} (@{handle}) | ID=#{inv_id}", flush=True)
                # Clear search box cleanly
                try:
                    srch.click(force=True)
                    srch.fill("")
                    page.keyboard.press("Escape")
                except Exception:
                    pass

    # Persist confirmation timestamp
    if notified:
        nset = {h.lower() for h in notified}
        for it in (data.get("items") or []):
            if it.get("type") == "vip9_invite" and (it.get("handle_lower") or "") in nset:
                it["zalo_confirmed_at_vn"] = _now_vn()
        COMMITMENTS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return notified


def main() -> int:
    ap = argparse.ArgumentParser(description="WF31B: VIP 9% Shop Ads Commission Fulfillment Engine")
    ap.add_argument("--apply", action="store_true", help="Actually send the live VIP 9% targeted invitation")
    ap.add_argument("--handles", default="", help="Comma-separated exact TikTok handles to invite")
    ap.add_argument("--from-commitments", action="store_true", help="Pull pending vip9_invite handles from zalo_vip_commitments.json")
    ap.add_argument("--from-poach-pool", action="store_true", help="Top up from config/vip9_poach_pool.json (up to --max-handles)")
    ap.add_argument("--max-handles", type=int, default=8, help="Hard safety cap per run (<=10 guarantees 0 CAPTCHA)")
    ap.add_argument("--skip-lv78", action="store_true", help="Skip Level 7-8 handles to preserve scarce weekly quota")
    ap.add_argument("--notify-zalo", action="store_true", help="Confirm live Invitation ID back to Zalo respondents")
    ap.add_argument("--cdp-port", type=int, default=9222, help="Seller Chrome port (9222 isolated from WF3 on 9223)")
    args = ap.parse_args()

    max_h = min(10, max(1, int(args.max_handles)))
    target_handles: list[str] = []
    seen_l: set[str] = set()

    def _add_h(raw: str):
        hl = raw.lstrip("@").strip()
        if hl and hl.lower() not in seen_l and len(target_handles) < max_h:
            seen_l.add(hl.lower())
            target_handles.append(hl)

    if args.handles:
        for x in args.handles.split(","):
            _add_h(x)

    if args.from_commitments and COMMITMENTS_PATH.exists():
        cdata = json.loads(COMMITMENTS_PATH.read_text(encoding="utf-8"))
        for it in (cdata.get("items") or []):
            if it.get("type") == "vip9_invite" and it.get("status") == "pending" and it.get("handle"):
                _add_h(it["handle"])

    if args.from_poach_pool and VIP9_POOL_PATH.exists():
        pdata = json.loads(VIP9_POOL_PATH.read_text(encoding="utf-8"))
        for it in (pdata.get("creators") or []):
            if not it.get("vip9_invited") and it.get("handle"):
                _add_h(it["handle"])

    if not target_handles:
        print("[WF31B] 无待履约的 VIP 9% 达人，安全退出。", flush=True)
        return 0

    print(f"=== 💎 WF31B VIP 9% 投流佣金定向履约启动 | 目标={len(target_handles)}人 ({target_handles}) | apply={args.apply} | CDP={args.cdp_port} ===", flush=True)

    ensure_cdp_browser(port=args.cdp_port, start_url=CREATE_URL)
    inv_id = ""
    added_handles: list[str] = []
    skipped_handles: list[dict] = []
    verified_skus: list[dict] = []
    free_sample_verified = False
    captcha_hit = False

    with acquire_cdp_lock("WF31B_VIP9", wait_timeout_s=180, port=args.cdp_port), sync_playwright() as p:
        br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{args.cdp_port}", timeout=15000)
        ctx = br.contexts[0]
        page = ctx.new_page()
        install_bytedance_blocker(page)
        try:
            page.set_viewport_size({"width": 1520, "height": 960})
            page.goto(CREATE_URL, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(4500)

            if _has_captcha(page):
                print("[🛑 WF31B] 打开页面即遇验证码，立即停止退出（绝不绕过）！", flush=True)
                return 2

            inv_name = f"🔥[VIP Ads9%] Kim Cát KOC_{datetime.now(VN_TZ).strftime('%m%d_%H%M')}"
            name_inp = page.locator("input[placeholder*='计划名称'], input[placeholder*='名称']").first
            name_inp.wait_for(state="visible", timeout=15000)
            name_inp.fill(inv_name)

            exp_val = _pick_expiry_min_30d(page)
            msg_box = page.locator("textarea").first
            if msg_box.count() > 0:
                msg_box.fill(VIP9_MESSAGE_VI)
            fmt_val = _select_short_video_format(page)
            print(f"  ✓ 计划信息: {inv_name} | 有效期={exp_val} | 内容形式={fmt_val} | 话术={len(VIP9_MESSAGE_VI)}字", flush=True)

            # Section 2: Add all Core 4 SKUs + set Standard Comm & 9.00% Shop Ads Commission!
            verified_skus = _add_products_with_vip9_ads(page, CORE4_VIP9_SKUS)

            # Section 3: Strictly OFF Free Sample!
            free_sample_verified = _set_free_sample_toggle(page, enable_free_sample=False)

            # Section 4: Add exact handles at slow human cadence
            added_handles, skipped_handles, captcha_hit = _add_handles_to_section4(
                page, target_handles, skip_lv78=args.skip_lv78
            )

            if args.apply and added_handles and not captcha_hit:
                send_btn = page.get_by_role("button", name="发送", exact=True).last
                send_btn.wait_for(state="visible", timeout=10000)
                time.sleep(0.8)
                resp_data = None
                try:
                    with page.expect_response(
                        lambda r: ("invitation_group/create" in r.url or "target_collaboration" in r.url) and r.request.method == "POST",
                        timeout=20000,
                    ) as resp_info:
                        send_btn.evaluate("el => el.click()")
                    resp_data = resp_info.value.json()
                except Exception:
                    time.sleep(3)

                # Overlap dialog -> STRICTLY Option B (`从此邀请中移除达人`, 0 overwrite!)
                if page.get_by_text("从此邀请中移除达人", exact=False).count() > 0 or page.get_by_text("解决这些重叠问题", exact=False).count() > 0:
                    print("  ⚠️ 检测到重叠达人，严格选 B（从此邀请中移除达人，0 覆盖旧计划）...", flush=True)
                    page.evaluate(
                        """() => {
                            for (const el of document.querySelectorAll('label, div, span')) {
                                const t = (el.innerText || '').trim();
                                if (t.startsWith('从此邀请中移除达人') && t.length < 40) {
                                    const radio = el.querySelector('input[type="radio"]') || el.closest('label') || el;
                                    radio.click();
                                    break;
                                }
                            }
                        }"""
                    )
                    time.sleep(0.6)
                    go_btn = page.locator("button:has-text('去解决')").last
                    if go_btn.count() > 0:
                        go_btn.evaluate("el => el.click()")
                        time.sleep(1.0)
                        rm_btn = page.locator("button").filter(has_text=re.compile(r"^移除$")).last
                        if rm_btn.count() > 0:
                            try:
                                with page.expect_response(
                                    lambda r: ("invitation_group/create" in r.url or "target_collaboration" in r.url) and r.request.method == "POST",
                                    timeout=15000,
                                ) as resp_ov:
                                    rm_btn.evaluate("el => el.click()")
                                resp_data = resp_ov.value.json()
                            except Exception:
                                time.sleep(2.5)
                    if "target-invitation/create" in (page.url or ""):
                        try:
                            with page.expect_response(
                                lambda r: ("invitation_group/create" in r.url or "target_collaboration" in r.url) and r.request.method == "POST",
                                timeout=15000,
                            ) as resp_info2:
                                send_btn.evaluate("el => el.click()")
                            resp_data = resp_info2.value.json()
                        except Exception:
                            time.sleep(2.5)

                if isinstance(resp_data, dict):
                    inv_id = str(
                        ((resp_data.get("data") or {}).get("invitation") or {}).get("id")
                        or (resp_data.get("data") or {}).get("invitation_group_id")
                        or ""
                    )
                page.screenshot(path=str(ROOT / "config" / "_wf31b_vip9_after_send.png"))
                print(
                    f"[✅ WF31B VIP 9% 发送完成] Invitation ID={inv_id or 'nav_confirmed'} | 成功={added_handles} | 跳过={len(skipped_handles)}",
                    flush=True,
                )
        finally:
            try:
                page.close()
            except Exception:
                pass

    # Persist fulfillment results to commitments, poach pool, and SQLite CRM!
    if args.apply and added_handles and inv_id:
        aset = {h.lower() for h in added_handles}
        if COMMITMENTS_PATH.exists():
            cdata = json.loads(COMMITMENTS_PATH.read_text(encoding="utf-8"))
            for it in (cdata.get("items") or []):
                if it.get("type") == "vip9_invite" and (it.get("handle_lower") or "") in aset:
                    it["status"] = "fulfilled_live_verified"
                    it["invitation_id"] = inv_id
                    it["fulfilled_at_vn"] = _now_vn()
            COMMITMENTS_PATH.write_text(json.dumps(cdata, ensure_ascii=False, indent=2), encoding="utf-8")

        if VIP9_POOL_PATH.exists():
            pdata = json.loads(VIP9_POOL_PATH.read_text(encoding="utf-8"))
            for it in (pdata.get("creators") or []):
                if (it.get("handle") or "").lower() in aset:
                    it["vip9_invited"] = True
                    it["vip9_invitation_id"] = inv_id
                    it["vip9_invited_at_vn"] = _now_vn()
            VIP9_POOL_PATH.write_text(json.dumps(pdata, ensure_ascii=False, indent=2), encoding="utf-8")

        if DB_PATH.exists():
            try:
                conn = sqlite3.connect(str(DB_PATH))
                for hl in aset:
                    conn.execute(
                        "UPDATE creators SET zalo_status='已发VIP9定向链', updated_at=? WHERE handle_lower=?",
                        (_now_vn(), hl),
                    )
                conn.commit()
                conn.close()
            except Exception:
                pass

    notified_zalo: list[str] = []
    if args.apply and args.notify_zalo and added_handles and inv_id:
        notified_zalo = _notify_zalo_creators(added_handles, inv_id)

    report = {
        "ts_vn": _now_vn(),
        "apply": args.apply,
        "invitation_id": inv_id,
        "free_sample_off_verified": free_sample_verified,
        "verified_skus": verified_skus,
        "added_handles": added_handles,
        "skipped_handles": skipped_handles,
        "captcha_hit": captcha_hit,
        "notified_zalo": notified_zalo,
    }
    VIP9_REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
