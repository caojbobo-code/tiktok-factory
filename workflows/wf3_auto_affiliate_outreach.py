#!/usr/bin/env python3
"""
Workflow 3: Automated Brand-New Creator Outreach Bot (查找达人公海自动建联 · SOP v3.0).
- Strictly targets BRAND-NEW creators via `https://seller-vn.tiktok.com/affiliate/creator`
  (NEVER old `从达人管理添加` pool!).
- Real verified Seller Center VN selectors:
  1) Filter: `过去 90 天内未获邀请的达人` + `--categories` (e.g. 家居用品,美妆个护) + `达人等级` (0/1/2 级无限额)
  2) Infinite-scroll creator table, skip any `以前邀请过` or already-invited handles for this product
  3) Batch-select `--batch-size` (up to 50) -> `批量邀请` -> `创建新邀请` -> `邀请`
  4) On `/target-invitation/create`: fill `邀请名称`, `+30d 有效期`, optional custom Vietnamese `--message`,
     `选择商品` -> `添加商品` -> match exact `--products` IDs -> set `--commission`% -> `发送`
  5) If overlap dialog appears, STRICTLY select Option B (`从此邀请中移除达人`, NEVER overwrite old plans)
- Persistent dedup ledger (`config/outreach_ledger.json`) tracks global + per-product history.
- Cleanly stops on `--run-count` / `--target` or on CAPTCHA/login/daily limit (NEVER bypasses CAPTCHAs).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta
import json
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock
PROFILE_DIR = ROOT / "config/seller_browser_profile"
LEDGER_PATH = ROOT / "config/outreach_ledger.json"
SHOP_ID = "7494953502464379278"
DEFAULT_CORE4_PRODUCTS = "1738679748299097486,1738703397814371726,1738967422904927630,1738967337902704014"
FIND_CREATORS_URL = f"https://seller-vn.tiktok.com/affiliate/creator?shop_region=VN&shop_id={SHOP_ID}"


def _detect_browser_channel() -> str | None:
    if Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe").exists():
        return "chrome"
    if Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe").exists():
        return "msedge"
    return None


def _load_ledger() -> dict:
    if LEDGER_PATH.exists():
        try:
            d = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
            d.setdefault("total_invited", 0)
            d.setdefault("batches", [])
            d.setdefault("invited_handles", [])
            d.setdefault("by_product", {})
            return d
        except Exception:
            pass
    return {"total_invited": 0, "batches": [], "invited_handles": [], "by_product": {}}


def _save_ledger(d: dict):
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    LEDGER_PATH.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def _check_captcha(page) -> bool:
    try:
        return page.locator(
            "iframe[src*='captcha'], [class*='captcha-verify'], [id*='captcha'], text=请完成安全验证"
        ).count() > 0
    except Exception:
        return False


def _wait_login_if_needed(page, max_wait_s: int = 300) -> bool:
    t0 = time.time()
    warned = False
    while time.time() - t0 < max_wait_s:
        url = (page.url or "").lower()
        if "login" not in url and "account" not in url and "verify" not in url and not _check_captcha(page):
            return True
        if not warned:
            print("[等待登录/验证] 检测到需要登录或安全验证，请在弹出的 Chrome 窗口完成登录（仅首次需要，之后永久免登录）...", flush=True)
            warned = True
        time.sleep(3)
    return False


def _apply_filters(page, categories: list[str], levels: list[str], video_only: bool = True):
    # Wait for table or filter bar
    page.get_by_text("过去 90 天内未获邀请", exact=False).first.wait_for(state="visible", timeout=25000)
    time.sleep(1.2)

    # 1. Check "过去 90 天内未获邀请的达人"
    try:
        chk = page.locator("label:has-text('过去 90 天内未获邀请')").first
        if chk.count() > 0:
            inp = chk.locator("input[type='checkbox']").first
            if inp.count() == 0 or not inp.is_checked():
                chk.click(force=True, timeout=4000)
                time.sleep(1.2)
        print("  ✓ 已勾选：过去 90 天内未获邀请的达人", flush=True)
    except Exception as exc:
        print(f"  [WARN] 勾选90天未获邀请失败: {exc}", flush=True)

    # 2. Category filter (`商品类目`)
    if categories:
        try:
            cat_btn = page.locator("button:has-text('商品类目'), [role='button']:has-text('商品类目')").first
            if cat_btn.count() > 0:
                cat_btn.click(timeout=4000)
                time.sleep(0.8)
                picked = []
                for cat in categories:
                    opt = page.locator(f"label:has-text('{cat}'), [role='menuitem']:has-text('{cat}'), li:has-text('{cat}')").first
                    if opt.count() > 0:
                        opt.scroll_into_view_if_needed()
                        opt.click(force=True, timeout=3000)
                        picked.append(cat)
                        time.sleep(0.4)
                cat_btn.click(force=True, timeout=3000)
                time.sleep(1.0)
                print(f"  ✓ 已筛选商品类目：{', '.join(picked) or '默认'}", flush=True)
        except Exception as exc:
            print(f"  [WARN] 类目筛选跳过: {exc}", flush=True)

    # 3. Creator Level (`达人等级`: 0级/1级/2级 unlimited quota)
    if levels:
        try:
            lv_btn = page.locator("button:has-text('达人等级'), [role='button']:has-text('达人等级')").first
            if lv_btn.count() > 0:
                lv_btn.click(timeout=4000)
                time.sleep(0.8)
                for lv in levels:
                    opt = page.locator(f"label:has-text('{lv}'), li:has-text('{lv}')").first
                    if opt.count() > 0:
                        opt.click(force=True, timeout=2500)
                        time.sleep(0.3)
                lv_btn.click(force=True, timeout=3000)
                time.sleep(1.0)
                print(f"  ✓ 已筛选达人等级（无限额池）：{', '.join(levels)}", flush=True)
        except Exception as exc:
            print(f"  [WARN] 达人等级筛选跳过: {exc}", flush=True)

    # 4. Content type -> 视频数据 (optional)
    if video_only:
        try:
            ct_btn = page.get_by_role("button", name="内容类型").first
            if ct_btn.count() > 0:
                ct_btn.click(timeout=3000)
                time.sleep(0.6)
                v_opt = page.locator("label:has-text('视频'), li:has-text('视频数据')").first
                if v_opt.count() > 0:
                    v_opt.click(force=True, timeout=2500)
                    time.sleep(0.5)
                ct_btn.click(force=True, timeout=2500)
                time.sleep(1.0)
                print("  ✓ 已筛选内容类型：视频达人", flush=True)
        except Exception:
            pass

    # Wait for rows to settle
    page.locator("tbody").last.locator("tr").first.wait_for(state="visible", timeout=20000)
    time.sleep(1.5)


def _select_fresh_creators(page, need: int, known_handles: set[str], check_quota: bool = False) -> list[str]:
    selected_handles: list[str] = []
    seen_handles: set[str] = set()
    inv_btn = page.locator("button:has-text('批量邀请')").first

    for scroll_round in range(14):
        rows = page.locator("table tbody tr").filter(has=page.locator("input[type='checkbox']"))
        total = rows.count()
        if total == 0:
            rows = page.locator("table tr").filter(has=page.locator("input[type='checkbox']"))
            total = rows.count()
        try:
            texts = rows.all_inner_texts()
        except Exception:
            texts = []
        for idx, raw_txt in enumerate(texts):
            if len(selected_handles) >= need:
                break
            txt = (raw_txt or "").strip()
            if not txt or "以前邀请过" in txt or "达人姓名" in txt:
                continue
            m = re.search(r"@?([A-Za-z0-9._]{3,40})", txt.splitlines()[0] if txt.splitlines() else txt)
            handle = m.group(1).lower() if m else f"row_{scroll_round}_{idx}"
            if handle in known_handles or handle in seen_handles:
                continue
            seen_handles.add(handle)
            try:
                cb = rows.nth(idx).locator("input[type='checkbox']").first
                lbl = rows.nth(idx).locator("label").first
                if not cb.is_checked():
                    # TikTok Arco hides <input type="checkbox"> off-viewport; click its visible <label> instead!
                    if lbl.count() > 0:
                        lbl.scroll_into_view_if_needed(timeout=2000)
                        lbl.click(force=True, timeout=2000)
                    else:
                        cb.dispatch_event("click")
                if cb.is_checked():
                    if check_quota:
                        time.sleep(0.25)
                        if inv_btn.count() > 0 and inv_btn.is_disabled():
                            # Uncheck the creator that pushed over weekly high-tier quota
                            if lbl.count() > 0:
                                lbl.click(force=True, timeout=1500)
                            if len(selected_handles) == 0:
                                print("  [高档位额度探针] 勾选第 1 人即显示「批量邀请」置灰（本周高等级额度=0），秒切下一档位！", flush=True)
                                return []
                            print(f"  [高档位额度探针] 本周剩余高等级精确额度={len(selected_handles)} 人，立刻发车不浪费！", flush=True)
                            return selected_handles
                    selected_handles.append(handle)
            except Exception:
                continue

        if len(selected_handles) >= need:
            break
        try:
            if total > 0:
                rows.last.scroll_into_view_if_needed(timeout=3000)
            page.mouse.wheel(0, 2000)
            time.sleep(1.5)
        except Exception:
            break

    return selected_handles


def _pick_expiry_plus_30d(page):
    try:
        exp_inp = page.locator("input[placeholder*='结束日期'], input[placeholder*='End date']").first
        if exp_inp.count() == 0:
            return ""
        exp_inp.click(timeout=4000)
        time.sleep(0.8)
        now = datetime.now()
        # Pick end of current month if >= 14 days left, else advance next month and pick day 20
        if now.day <= 16:
            day_str = "28"
        else:
            # Click single '>' next-month arrow in Pulse/Core calendar header
            nxt = page.locator("button:has-text('›'), span:has-text('›'), [class*='next-month'], [class*='picker-next']").first
            if nxt.count() > 0:
                nxt.click(force=True, timeout=2500)
                time.sleep(0.5)
            day_str = "20"
        cell = page.locator(f"td:not([class*='disabled']):has-text('{day_str}'), div[class*='date-cell']:not([class*='disabled']):has-text('{day_str}'), span:text-is('{day_str}')").last
        if cell.count() > 0:
            cell.click(force=True, timeout=3000)
        else:
            page.get_by_text(day_str, exact=True).last.click(force=True, timeout=3000)
        time.sleep(0.5)
        return exp_inp.input_value()
    except Exception as exc:
        print(f"  [WARN] 日期选择异常: {exc}", flush=True)
        try:
            page.keyboard.press("Escape")
        except Exception:
            pass
        return ""


def _add_products_and_commission(page, product_ids: list[str], commission_pct: int):
    # Expand Section "2 选择商品" accordion (header is a div/span, not always a <button>)
    add_prod_btn = page.locator("button:has-text('添加商品')").first
    if not add_prod_btn.is_visible():
        sec_hdr = page.get_by_text("选择商品", exact=True).first
        if sec_hdr.count() > 0:
            sec_hdr.scroll_into_view_if_needed()
            sec_hdr.click(force=True, timeout=4000)
            time.sleep(1.0)

    add_prod_btn.wait_for(state="visible", timeout=12000)
    add_prod_btn.scroll_into_view_if_needed()
    add_prod_btn.click(force=True, timeout=5000)
    time.sleep(1.5)

    drawer = page.locator("[role='dialog'], .arco-drawer, body > div").last
    matched = 0
    for pid in product_ids:
        # Search by product ID if search box exists in drawer
        sbox = drawer.locator("input[placeholder*='商品'], input[placeholder*='ID'], input[placeholder*='搜索']").first
        if sbox.count() > 0:
            sbox.fill("")
            sbox.fill(pid)
            sbox.press("Enter")
            time.sleep(1.5)
        row = drawer.locator(f"tr:has-text('{pid}')").first
        if row.count() == 0:
            # Fallback: wait on full list
            page.locator(f"tr:has-text('{pid}')").first.wait_for(state="visible", timeout=12000)
            row = page.locator(f"tr:has-text('{pid}')").first
        cb = row.locator("input[type='checkbox']").first
        if not cb.is_checked():
            lbl = row.locator("label").first
            if lbl.count() > 0:
                lbl.scroll_into_view_if_needed(timeout=3000)
                lbl.click(force=True, timeout=3000)
            else:
                cb.check(force=True, timeout=4000)
        matched += 1
        print(f"  ✓ 已勾选商品 ID：{pid}", flush=True)

    confirm_add = drawer.locator("button:has-text('添加'), button:has-text('确定'), button:has-text('确认')").last
    confirm_add.click(force=True, timeout=5000)
    time.sleep(2.0)

    # Fill commission inputs for all added products (TikTok Pulse uses text inputs inside table rows with % suffix, e.g. placeholder '1.00 - 80.00')
    comm_inputs = page.locator(
        "table input:not([type='checkbox']):not([type='radio']):not([type='search']), "
        "input[placeholder*='佣金'], input[placeholder*='80'], input[placeholder*='1.00']"
    )
    filled = 0
    for i in range(comm_inputs.count()):
        inp = comm_inputs.nth(i)
        try:
            if not inp.is_visible():
                continue
            ph = (inp.get_attribute("placeholder") or "").lower()
            if any(bad in ph for bad in ("搜索", "名称", "日期", "zalo", "phone", "email", "whats")):
                continue
            inp.scroll_into_view_if_needed(timeout=2000)
            inp.click(force=True, timeout=2000)
            inp.fill(str(commission_pct))
            inp.press("Tab")
            filled += 1
        except Exception:
            continue
    print(f"  ✓ 已设置佣金率：{commission_pct}%（匹配 {matched} 品 / 填入 {filled} 处）", flush=True)


def run_outreach(
    product_ids: list[str],
    commission_pct: int = 15,
    target_count: int = 2000,
    run_count: int = 0,
    batch_size: int = 50,
    wave_prefix: str = "AutoNewPool",
    categories: list[str] | None = None,
    message: str = "",
    tier_strategy: str = "high_first",
):
    from playwright.sync_api import sync_playwright

    ledger = _load_ledger()
    prod_key = ",".join(sorted(product_ids))
    prod_rec = ledger["by_product"].setdefault(prod_key, {"total_invited": 0, "invited_handles": [], "batches": []})
    known_handles = set(h.lower() for h in (prod_rec.get("invited_handles") or []))

    if run_count > 0:
        remaining = run_count
    else:
        already = int(prod_rec.get("total_invited", 0))
        remaining = max(0, target_count - already)

    cats = categories if categories is not None else ["家居用品", "美妆个护"]
    # High-tier first strategy (Boss directive): exhaust scarce Lv7-8 / Lv5-6 / Lv3-4 quota first, then sweep Lv0-2 unlimited pool!
    tier_queue = (
        [["7 级", "8 级"], ["5 级", "6 级"], ["3 级", "4 级"], ["0 级", "1 级", "2 级"]]
        if tier_strategy == "high_first"
        else [["0 级", "1 级", "2 级"]]
    )
    tier_idx = 0
    levels = tier_queue[tier_idx]

    print(
        f"=== 🤝 工作流 3 达人公海自动建联启动 (SOP v3.0) | 商品={prod_key} | 类目={cats} | 佣金={commission_pct}% | 本轮目标={remaining}人 ===",
        flush=True,
    )
    if remaining == 0:
        print("✅ 该商品已达成目标建联人数，无需重复发送！", flush=True)
        return

    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    channel = _detect_browser_channel()

    with acquire_cdp_lock("WF3", wait_timeout_s=600), sync_playwright() as p:
        attached = False
        ctx = None
        try:
            browser = p.chromium.connect_over_cdp("http://127.0.0.1:9222", timeout=4000)
            ctx = browser.contexts[0]
            attached = True
            print("[WF3] 已接管老板已登录的专用 Chrome (CDP 9222)，独立新开标签页自动建联！", flush=True)
        except Exception:
            pass
        if not attached:
            launch_kwargs = dict(
                user_data_dir=str(PROFILE_DIR),
                headless=False,
                viewport={"width": 1440, "height": 920},
                args=["--disable-blink-features=AutomationControlled"],
            )
            if channel:
                launch_kwargs["channel"] = channel
            ctx = p.chromium.launch_persistent_context(**launch_kwargs)
        page = ctx.new_page() if attached else (ctx.pages[0] if ctx.pages else ctx.new_page())
        sent_this_run = 0
        try:
            # Affiliate page redirects across seller-vn -> affiliate SPA; use wait_until="commit" then wait for filter UI!
            try:
                page.goto(FIND_CREATORS_URL, wait_until="commit", timeout=45000)
            except Exception:
                pass
            time.sleep(5)

            if not _wait_login_if_needed(page):
                print("❌ 等待登录/验证超时 (300s)，安全退出。", flush=True)
                return

            batch_no = len(prod_rec.get("batches") or []) + 1
            last_message_sent = ""
            last_zalo = ""

            while sent_this_run < remaining:
                if _check_captcha(page):
                    print("⚠️ 检测到安全验证/滑块，按合规红线自动暂停！请手动滑完后重新点击启动（自动断点续跑）。", flush=True)
                    break

                need = min(batch_size, remaining - sent_this_run)
                print(f"\n[Batch #{batch_no} | 档位 {levels}] 正在配置筛选条件并勾选 {need} 位全新达人...", flush=True)
                try:
                    _apply_filters(page, cats, levels, video_only=True)
                    is_high_tier = not any(x in levels for x in ("0 级", "1 级", "2 级"))
                    handles = _select_fresh_creators(page, need, known_handles, check_quota=is_high_tier)
                    if not handles:
                        if is_high_tier and tier_idx + 1 < len(tier_queue):
                            # All Lv3-8 share the same weekly quota pool; if Lv7-8 quota=0, jump straight to Lv0-2 unlimited pool!
                            tier_idx = len(tier_queue) - 1
                            levels = tier_queue[tier_idx]
                            print(f"[智能直降] 高等级周额度已用尽，直接切入无限额全新池：{levels}", flush=True)
                            try:
                                page.goto(FIND_CREATORS_URL, wait_until="commit", timeout=45000)
                            except Exception:
                                pass
                            time.sleep(4)
                            continue
                        if tier_idx + 1 < len(tier_queue):
                            tier_idx += 1
                            levels = tier_queue[tier_idx]
                            print(f"[档位降级] 当前档位无剩余可邀，切换至下一梯队：{levels}", flush=True)
                            try:
                                page.goto(FIND_CREATORS_URL, wait_until="commit", timeout=45000)
                            except Exception:
                                pass
                            time.sleep(4)
                            continue
                        print("[提示] 全部等级梯队下均未找到更多全新未邀达人，停止本轮。", flush=True)
                        break
                    print(f"  ✓ 已勾选 {len(handles)} 位全新达人（示例：{', '.join(handles[:5])}）", flush=True)

                    # Click 批量邀请
                    inv_btn = page.locator("button:has-text('批量邀请')").first
                    inv_btn.scroll_into_view_if_needed()
                    inv_btn.click(timeout=5000)
                    time.sleep(1.5)

                    # Portal modal -> 创建新邀请 -> 邀请
                    modal = page.locator("[role='dialog'], .arco-modal, body > div").last
                    create_tab = modal.get_by_text("创建新邀请", exact=True)
                    if create_tab.count() > 0:
                        create_tab.click(timeout=5000)
                        time.sleep(0.8)
                    modal.get_by_role("button", name="邀请", exact=True).click(timeout=6000)
                    page.wait_for_url("**/target-invitation/create**", timeout=20000)
                    time.sleep(2.5)

                    # Fill 邀请名称
                    inv_name = f"{wave_prefix}_B{batch_no}_{time.strftime('%m%d')}"
                    name_inp = page.locator("input[placeholder*='邀请名称'], input[placeholder*='请输入名称']").first
                    name_inp.wait_for(state="visible", timeout=15000)
                    name_inp.fill(inv_name)

                    # Expiry date
                    exp_val = _pick_expiry_plus_30d(page)

                    # Read Zalo & fill/read Message
                    zalo_inp = page.locator("input[placeholder*='Zalo']").first
                    if zalo_inp.count() > 0:
                        last_zalo = zalo_inp.input_value()
                    msg_box = page.locator("textarea").first
                    if msg_box.count() > 0:
                        if message.strip():
                            msg_box.fill(message.strip())
                        last_message_sent = msg_box.input_value()

                    print(f"  ✓ 邀请名称：{inv_name} | 有效期：{exp_val or '默认'} | Zalo：{last_zalo}", flush=True)
                    print(f"  ✓ 发送留言：{last_message_sent[:90]}", flush=True)

                    # Add products & set commission
                    _add_products_and_commission(page, product_ids, commission_pct)

                    # Click 发送 via DOM .click() so floating Seller Assistant sidebar can NEVER intercept pointer coordinates!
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

                    # Handle overlap modal STRICTLY with Option B (`从此邀请中移除达人`)
                    if page.locator("text=解决重叠问题, text=从此邀请中移除达人").count() > 0:
                        print("  ⚠️ 检测到少量达人重叠，严格执行 SOP v3.0 选项 B（从此邀请中移除达人，绝不覆盖旧计划）...", flush=True)
                        opt_b = page.locator("label:has-text('从此邀请中移除达人')").first
                        if opt_b.count() > 0:
                            opt_b.evaluate("el => el.click()")
                        go_btn = page.locator("button:has-text('去解决')").first
                        if go_btn.count() > 0:
                            go_btn.evaluate("el => el.click()")
                            time.sleep(2.5)
                        # Final confirm / send if still on form
                        if "target-invitation/create" in page.url:
                            try:
                                with page.expect_response(
                                    lambda r: ("invitation_group/create" in r.url or "target_collaboration" in r.url) and r.request.method == "POST",
                                    timeout=20000,
                                ) as resp_info2:
                                    send_btn.evaluate("el => el.click()")
                                resp_data = resp_info2.value.json()
                            except Exception:
                                time.sleep(3)

                    # Detect quota-limit / failure on high-tier creators and auto-downgrade!
                    page_txt = ""
                    try:
                        page_txt = page.inner_text("body")[:1200]
                    except Exception:
                        pass
                    inv_id = ""
                    api_code = None
                    if isinstance(resp_data, dict):
                        api_code = resp_data.get("code")
                        inv_id = str(
                            ((resp_data.get("data") or {}).get("invitation") or {}).get("id")
                            or (resp_data.get("data") or {}).get("invitation_group_id")
                            or ""
                        )

                    quota_hit = any(k in page_txt for k in ("额度已用完", "超出限制", "达到上限", "limit reached", "quota")) or (api_code not in (None, 0))
                    if quota_hit and not inv_id:
                        print(f"  [额度已满/受限] 当前档位 {levels} 触发平台限额 (code={api_code})，尝试降级下一档位...", flush=True)
                        if tier_idx + 1 < len(tier_queue):
                            tier_idx += 1
                            levels = tier_queue[tier_idx]
                            try:
                                page.goto(FIND_CREATORS_URL, wait_until="commit", timeout=45000)
                            except Exception:
                                pass
                            time.sleep(4)
                            continue
                        break

                    if not inv_id and "target-invitation/create" in (page.url or ""):
                        print(f"  [WARN Batch #{batch_no}] 未捕获真实 Invitation ID 且页面仍停留在创建页，暂不计入账本，截图留证 config/_wf3_debug.png", flush=True)
                        page.screenshot(path=str(ROOT / "config/_wf3_debug.png"))
                        break

                    sent_cnt = len(handles)
                    sent_this_run += sent_cnt
                    known_handles.update(handles)

                    batch_entry = {
                        "batch": inv_name,
                        "invitation_id": inv_id or "confirmed_nav",
                        "tier": ",".join(levels),
                        "count": sent_cnt,
                        "products": product_ids,
                        "categories": cats,
                        "commission_pct": commission_pct,
                        "zalo": last_zalo,
                        "message": last_message_sent,
                        "sample_handles": handles[:10],
                        "sent_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                    }
                    ledger["total_invited"] = int(ledger.get("total_invited", 0)) + sent_cnt
                    ledger["batches"].append(batch_entry)
                    prod_rec["total_invited"] = int(prod_rec.get("total_invited", 0)) + sent_cnt
                    prod_rec["invited_handles"] = sorted(known_handles)
                    prod_rec["batches"].append(batch_entry)
                    _save_ledger(ledger)

                    print(f"[PROGRESS 本轮 {sent_this_run}/{remaining} | 全局累计 {ledger['total_invited']}] ✅ 批次 {inv_name} (ID={inv_id or 'OK'}) 已发送！", flush=True)
                    batch_no += 1

                    if sent_this_run < remaining:
                        try:
                            page.goto(FIND_CREATORS_URL, wait_until="commit", timeout=45000)
                        except Exception:
                            pass
                        time.sleep(4)
                except Exception as exc:
                    print(f"[WARN Batch #{batch_no}] 遇到页面变化或限流，截图至 config/_wf3_debug.png 并安全暂停：{exc}", flush=True)
                    try:
                        page.screenshot(path=str(ROOT / "config/_wf3_debug.png"))
                    except Exception:
                        pass
                    break
        finally:
            try:
                if attached:
                    page.close()
                elif ctx is not None:
                    ctx.close()
            except Exception:
                pass
    print(f"\n=== 🤝 工作流 3 结束 | 本轮新增={sent_this_run} | 该品累计={prod_rec['total_invited']} | 全局累计={ledger['total_invited']} ===", flush=True)


def main():
    ap = argparse.ArgumentParser(description="Workflow 3: Automated Brand-New Creator Outreach (SOP v3.0)")
    ap.add_argument("--products", default=DEFAULT_CORE4_PRODUCTS)
    ap.add_argument("--categories", default="家居用品,美妆个护", help="Comma-separated Seller Center creator categories")
    ap.add_argument("--commission", type=int, default=15)
    ap.add_argument("--target", type=int, default=2000, help="Cumulative per-product target (ignored if --run-count > 0)")
    ap.add_argument("--run-count", type=int, default=0, help="Send exactly N new creators in THIS run")
    ap.add_argument("--batch-size", type=int, default=50)
    ap.add_argument("--wave-prefix", default="AutoNewPool")
    ap.add_argument("--message", default="", help="Custom Vietnamese invitation message (leave empty to use store default)")
    ap.add_argument("--tier-strategy", default="high_first", choices=["high_first", "low_only"], help="high_first: prioritize Lv7-8 -> Lv5-6 -> Lv3-4 quota before Lv0-2 unlimited pool")
    args = ap.parse_args()
    pids = [x.strip() for x in args.products.split(",") if x.strip()]
    cats = [x.strip() for x in args.categories.split(",") if x.strip()]
    run_outreach(
        pids,
        commission_pct=args.commission,
        target_count=args.target,
        run_count=args.run_count,
        batch_size=args.batch_size,
        wave_prefix=args.wave_prefix,
        categories=cats,
        message=args.message,
        tier_strategy=args.tier_strategy,
    )


if __name__ == "__main__":
    main()
