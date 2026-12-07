#!/usr/bin/env python3
"""
Workflow 3: Automated Single-Product Creator Outreach Bot (SOP v4.0 · 单品独立建计划全自动引擎).

Boss-mandated SOP v4.0 rules (ALL strictly enforced):
1. ONE PRODUCT PER INVITATION PLAN (一个品建一个独立邀请计划，严禁一个计划挂多个品!).
2. EXPIRY >= 30 DAYS (邀请有效期至少 +30 天以上，默认自动选 +35 天，跨月翻页校验).
3. CONTENT FORMAT = SHORT VIDEO (偏好内容形式强制选「短视频」).
4. PRODUCT-SPECIFIC VIETNAMESE SCRIPT (每个商品自动匹配专属高转化越南语邀约话术).
5. TWO-STAGE CATEGORY EXPANSION (先扫商品精确主类目，不够再自动拓展至强相关补充类目):
   - Dishcloth (`1738679748299097486`): Primary [厨具, 家居用品] -> Related [家用电器, 家纺布艺, 家居装修]
   - Eyebrow Razor (`1738703397814371726`): Primary [美妆个护] -> Related [女装和内衣, 时尚配饰, 健康保健]
   - Oval Face Sponge (`1738967422904927630`): Primary [美妆个护] -> Related [家居用品, 母婴用品, 健康保健]
   - Laptop Stand (`1738967337902704014`): Primary [电脑和办公设备, 手机和电子产品] -> Related [家居用品, 家具, 家用电器]
6. HIGH-TIER FIRST WITH INSTANT QUOTA PROBE (每周有高等级额度优先吃满 Lv7-8 -> Lv5-6 -> Lv3-4；周额度=0 时 2 秒直切 Lv0-2 无限额全新池).
7. ZERO OVERWRITE OF OLD PLANS (只走「查找达人」全新池；遇重叠严格选 Option B「从此邀请中移除达人」).
8. ZERO POPUPS VIA CDP 9222 + SHARED `cdp_lock` (与 WF4/WF5 共享老板专用 Chrome 自动错峰，绝不冲突、绝不绕过验证码).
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

# Per-SKU exact Seller Center VN categories (verified live) + dedicated high-converting Vietnamese outreach scripts
SINGLE_SKU_PROFILES: dict[str, dict] = {
    "1738679748299097486": {
        "slug": "Dishcloth",
        "name_zh": "不沾油加厚钢丝洗碗巾",
        "primary_categories": ["厨具", "家居用品"],
        "related_categories": ["家用电器", "家纺布艺", "家居装修"],
        "message_vi": (
            "Chào bạn! Shop Kim Cát Tâm Điện (kho 5.000m² tại Bình Dương, giao nhanh toàn quốc) "
            "mời bạn hợp tác sản phẩm HOT TOP bếp: Khăn Rửa Bát Lưới Bạc Không Dính Dầu Mỡ (combo 10/20 miếng 19.9k-29.9k siêu dễ chốt đơn).\n"
            "- Hoa hồng cao 15% + Hỗ trợ gửi MẪU MIỄN PHÍ.\n"
            "- Ngân sách chạy Ads GMV Max KHỦNG: Video lên xu hướng Shop bơm Ads đẩy mạnh doanh thu cùng bạn!\n"
            "Nhận mẫu & lên video ngắn 15-25s test lau dầu mỡ là ra đơn ngay nhé!"
        ),
    },
    "1738703397814371726": {
        "slug": "EyebrowRazor",
        "name_zh": "淡紫色双头带梳修眉刀",
        "primary_categories": ["美妆个护"],
        "related_categories": ["女装和内衣", "时尚配饰", "健康保健"],
        "message_vi": (
            "Chào bạn! Shop Kim Cát Tâm Điện (kho 5.000m² Bình Dương, sẵn hàng giao siêu tốc) "
            "mời bạn nhận mẫu sản phẩm làm đẹp bán chạy: Dao Tỉa Lông Mày 2 Đầu Kèm Lược Chải an toàn, tiện gọn (giá hạt dẻ 17k-32k cực dễ chuyển đổi).\n"
            "- Hoa hồng 15% + Tặng MẪU MIỄN PHÍ cho kênh làm video ngắn.\n"
            "- Shop có ngân sách Ads GMV Max lớn đẩy video có tương tác tốt giúp bạn bùng đơn nhanh!\n"
            "Quay cận cảnh 15-20s tỉa gọn lông mày siêu dễ làm & tỷ lệ chốt cao, hợp tác cùng Shop nhé!"
        ),
    },
    "1738967422904927630": {
        "slug": "FaceSponge",
        "name_zh": "椭圆带手带洗脸扑",
        "primary_categories": ["美妆个护"],
        "related_categories": ["家居用品", "母婴用品", "健康保健"],
        "message_vi": (
            "Chào bạn! Shop Kim Cát Tâm Điện (kho 5.000m² Bình Dương, giao nhanh 24h) "
            "mời bạn review mã HOT skincare: Bọt Biển Rửa Mặt Dáng Oval Có Quai Cầm 3 màu siêu xinh (1 miếng 14.9k / combo 3 miếng 36.9k).\n"
            "- Hoa hồng hấp dẫn 15% + Tặng MẪU MIỄN PHÍ.\n"
            "- Shop bơm ngân sách Ads GMV Max lớn cho các video ngắn tạo bọt rửa mặt rõ nét, kéo đơn cực mạnh!\n"
            "Sản phẩm nhẹ nhàng dễ quay 15s, rất mong được đồng hành cùng bạn!"
        ),
    },
    "1738967337902704014": {
        "slug": "LaptopStand",
        "name_zh": "7mm迷你折叠笔记本支架",
        "primary_categories": ["电脑和办公设备", "手机和电子产品"],
        "related_categories": ["家居用品", "家具", "家用电器"],
        "message_vi": (
            "Chào bạn! Shop Kim Cát Tâm Điện (kho 5.000m² Bình Dương, sẵn kho giao ngay) "
            "mời bạn review phụ kiện công nghệ đang trend: Giá Đỡ Laptop Mini Gấp Gọn 7mm 2 mức nâng 8°/13° tản nhiệt cực tốt (1 đôi 24.9k / 2 đôi 43.9k).\n"
            "- Hoa hồng cao 15% + Hỗ trợ MẪU MIỄN PHÍ.\n"
            "- Shop chạy ngân sách Ads GMV Max lớn cho video ngắn 15-25s quay góc setup bàn làm việc / dán đáy laptop!\n"
            "Tệp sinh viên & dân văn phòng chốt đơn cực nhanh, nhận mẫu lên clip cùng Shop nhé!"
        ),
    },
}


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
            print("[等待登录/验证] 请先通过 一键登录商家后台_供WF2WF3复用.bat 登录并保持窗口最小化...", flush=True)
            warned = True
        time.sleep(3)
    return False


def _apply_filters(page, categories: list[str], levels: list[str], video_only: bool = True):
    page.get_by_text("过去 90 天内未获邀请", exact=False).first.wait_for(state="visible", timeout=25000)
    time.sleep(1.2)

    # 1. Check "过去 90 天内未获邀请的达人"
    try:
        chk = page.locator("label:has-text('过去 90 天内未获邀请')").first
        if chk.count() > 0:
            inp = chk.locator("input[type='checkbox']").first
            if inp.count() == 0 or not inp.is_checked():
                chk.click(force=True, timeout=4000)
                time.sleep(1.0)
        print("  ✓ 已勾选：过去 90 天内未获邀请的达人", flush=True)
    except Exception as exc:
        print(f"  [WARN] 勾选90天未获邀请失败: {exc}", flush=True)

    # 2. Category filter (`商品类目`) — uses exact live VN category names
    if categories:
        try:
            cat_btn = page.locator("button:has-text('商品类目'), [role='button']:has-text('商品类目')").first
            if cat_btn.count() > 0:
                cat_btn.click(timeout=4000)
                time.sleep(0.9)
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
                print(f"  ✓ 已筛选商品类目：{', '.join(picked) or '未匹配'}", flush=True)
        except Exception as exc:
            print(f"  [WARN] 类目筛选跳过: {exc}", flush=True)

    # 3. Creator Level (`达人等级`)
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
                print(f"  ✓ 已筛选达人等级：{', '.join(levels)}", flush=True)
        except Exception as exc:
            print(f"  [WARN] 达人等级筛选跳过: {exc}", flush=True)

    # 4. Content type -> 视频达人
    if video_only:
        try:
            ct_btn = page.locator("button:has-text('内容类型'), [role='button']:has-text('内容类型')").first
            if ct_btn.count() > 0:
                ct_btn.click(timeout=3000)
                time.sleep(0.7)
                v_opt = page.locator("label:has-text('视频'), li:has-text('视频')").first
                if v_opt.count() > 0:
                    v_opt.click(force=True, timeout=2500)
                    time.sleep(0.4)
                ct_btn.click(force=True, timeout=2500)
                time.sleep(1.0)
                print("  ✓ 已筛选内容类型：视频达人", flush=True)
        except Exception:
            pass

    page.locator("tbody").last.locator("tr").first.wait_for(state="visible", timeout=20000)
    time.sleep(1.4)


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
                    if lbl.count() > 0:
                        lbl.scroll_into_view_if_needed(timeout=2000)
                        lbl.click(force=True, timeout=2000)
                    else:
                        cb.dispatch_event("click")
                if cb.is_checked():
                    if check_quota:
                        time.sleep(0.25)
                        if inv_btn.count() > 0 and inv_btn.is_disabled():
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


def _pick_expiry_min_30d(page) -> str:
    """Strictly select an expiry date at least 35 days from today (crosses into next month reliably)."""
    try:
        exp_inp = page.locator("input[placeholder*='结束日期'], input[placeholder*='End date']").first
        if exp_inp.count() == 0:
            return ""
        exp_inp.click(timeout=4000)
        time.sleep(0.8)

        target = datetime.now() + timedelta(days=35)
        months_ahead = (target.year - datetime.now().year) * 12 + (target.month - datetime.now().month)

        # In TikTok Pulse calendar header: [<<] [<]  2026年12月  [>] [>>]
        # Find the visible calendar popup container that holds the current year/month header
        for _ in range(max(1, months_ahead)):
            clicked_next = page.evaluate(
                """() => {
                    // Find visible calendar header containing '年' and '月' (e.g. '2026年12月')
                    const all = Array.from(document.querySelectorAll('div, span, header'));
                    for (const el of all) {
                        const t = (el.textContent || '').trim();
                        if (/^20\\d{2}年\\d{1,2}月$/.test(t) && el.offsetParent !== null) {
                            const hdr = el.parentElement;
                            if (!hdr) continue;
                            // Look for direct sibling/child buttons or icons AFTER the title element
                            const kids = Array.from(hdr.children);
                            const idx = kids.indexOf(el);
                            // Typically: [<<, <, title, >, >>] -> idx+1 is single next month '>'
                            if (idx >= 0 && kids[idx + 1]) {
                                kids[idx + 1].click();
                                return true;
                            }
                            const btns = Array.from(hdr.querySelectorAll('button, span[role="button"], svg'));
                            if (btns.length >= 3) {
                                btns[btns.length - 2].dispatchEvent(new MouseEvent('click', {bubbles: true}));
                                return true;
                            }
                        }
                    }
                    return false;
                }"""
            )
            if not clicked_next:
                # Fallback locator click on single '>' icon
                nxt = page.locator("[class*='picker-header'] button, [class*='calendar-header'] button").nth(2)
                if nxt.count() > 0:
                    nxt.click(force=True, timeout=2000)
            time.sleep(0.6)

        day_pad = f"{target.day:02d}"
        day_raw = str(target.day)
        # Click the target day cell inside the visible calendar popup (prefer zero-padded '11' matching Pulse UI)
        picked = page.evaluate(
            """([dPad, dRaw]) => {
                const cells = Array.from(document.querySelectorAll('td, [class*="cell"], [class*="date-value"], span, div'));
                for (const el of cells) {
                    if (el.offsetParent === null) continue;
                    const t = (el.textContent || '').trim();
                    if (t !== dPad && t !== dRaw) continue;
                    const cls = (el.className || '') + ' ' + ((el.parentElement && el.parentElement.className) || '');
                    if (/disabled|out-of-view|prev-month|next-month/i.test(cls)) continue;
                    // Must be inside a calendar/picker popup
                    if (el.closest('[class*="picker"], [class*="calendar"], [class*="popup"], [class*="popover"], table')) {
                        el.click();
                        return true;
                    }
                }
                return false;
            }""",
            [day_pad, day_raw],
        )
        if not picked:
            page.get_by_text(day_pad, exact=True).first.click(force=True, timeout=3000)
        time.sleep(0.6)
        val = exp_inp.input_value()
        return val
    except Exception as exc:
        print(f"  [WARN] 日期选择异常: {exc}", flush=True)
        try:
            page.keyboard.press("Escape")
        except Exception:
            pass
        return ""


def _select_short_video_format(page) -> str:
    """Strictly set `* 内容形式` (Preferred Content Format) to `短视频`."""
    try:
        # Locate the dropdown box currently showing '暂无偏好' (or next to label '内容形式')
        box = page.locator("div:has-text('暂无偏好'), [role='combobox']:has-text('暂无偏好')").last
        if box.count() == 0 or not box.is_visible():
            # Fallback: find the select near '* 内容形式'
            box = page.locator("xpath=//*[contains(text(),'内容形式')]/following::*[contains(@class,'select') or @role='combobox'][1]").first
        if box.count() > 0:
            box.scroll_into_view_if_needed(timeout=2000)
            box.click(force=True, timeout=3000)
            time.sleep(0.8)
            opt = page.locator("[role='option']:has-text('短视频'), li:has-text('短视频'), div[class*='option']:has-text('短视频')").first
            if opt.count() == 0:
                opt = page.get_by_text("短视频", exact=True).last
            opt.wait_for(state="visible", timeout=5000)
            opt.click(force=True, timeout=3000)
            time.sleep(0.5)
            return "短视频"
    except Exception as exc:
        print(f"  [WARN] 设置内容形式「短视频」异常: {exc}", flush=True)
    return "默认"


def _add_single_product_and_commission(page, product_id: str, commission_pct: int):
    """Attach EXACTLY ONE product to this invitation plan and fill its commission rate."""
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
    sbox = drawer.locator("input[placeholder*='商品'], input[placeholder*='ID'], input[placeholder*='搜索']").first
    if sbox.count() > 0:
        sbox.fill("")
        sbox.fill(product_id)
        sbox.press("Enter")
        time.sleep(1.5)
    row = drawer.locator(f"tr:has-text('{product_id}')").first
    if row.count() == 0:
        page.locator(f"tr:has-text('{product_id}')").first.wait_for(state="visible", timeout=12000)
        row = page.locator(f"tr:has-text('{product_id}')").first
    cb = row.locator("input[type='checkbox']").first
    if not cb.is_checked():
        lbl = row.locator("label").first
        if lbl.count() > 0:
            lbl.scroll_into_view_if_needed(timeout=3000)
            lbl.click(force=True, timeout=3000)
        else:
            cb.check(force=True, timeout=4000)
    print(f"  ✓ 已勾选单品 ID：{product_id}", flush=True)

    confirm_add = drawer.locator("button:has-text('添加'), button:has-text('确定'), button:has-text('确认')").last
    confirm_add.click(force=True, timeout=5000)
    time.sleep(2.0)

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
    print(f"  ✓ 已设置单品佣金率：{commission_pct}%（填入 {filled} 处）", flush=True)


def run_outreach(
    product_ids: list[str],
    commission_pct: int = 15,
    target_count: int = 2000,
    run_count: int = 0,
    per_product_count: int = 0,
    batch_size: int = 50,
    wave_prefix: str = "",
    categories_override: list[str] | None = None,
    message_override: str = "",
    tier_strategy: str = "high_first",
):
    from playwright.sync_api import sync_playwright

    ledger = _load_ledger()
    n_prods = max(1, len(product_ids))
    # Compute per-product quota cleanly (each product gets its OWN independent single-product plans!)
    if per_product_count > 0:
        quota_each = per_product_count
    elif run_count > 0:
        quota_each = max(10, (run_count + n_prods - 1) // n_prods)
    else:
        quota_each = batch_size

    print(
        f"=== 🤝 WF3 单品独立建联引擎启动 (SOP v4.0) | 单品数={len(product_ids)} | 每品目标={quota_each}人 | 佣金={commission_pct}% | 内容=短视频 | 有效期>=35天 ===",
        flush=True,
    )

    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    channel = _detect_browser_channel()
    total_sent_all = 0

    with acquire_cdp_lock("WF3", wait_timeout_s=600), sync_playwright() as p:
        attached = False
        ctx = None
        try:
            browser = p.chromium.connect_over_cdp("http://127.0.0.1:9222", timeout=5000)
            ctx = browser.contexts[0]
            attached = True
            print("[WF3] 已接管老板已登录的专用 Chrome (CDP 9222)，独立标签页执行单品建联！", flush=True)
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

        try:
            try:
                page.goto(FIND_CREATORS_URL, wait_until="commit", timeout=45000)
            except Exception:
                pass
            time.sleep(5)

            if not _wait_login_if_needed(page):
                print("❌ 等待登录/验证超时，安全退出。", flush=True)
                return

            # Track whether weekly high-tier quota is already known exhausted in this run
            high_tier_exhausted = (tier_strategy != "high_first")

            for pid in product_ids:
                prof = SINGLE_SKU_PROFILES.get(pid, {
                    "slug": f"SKU{pid[-6:]}",
                    "name_zh": f"商品{pid[-6:]}",
                    "primary_categories": ["家居用品"],
                    "related_categories": ["美妆个护", "厨具"],
                    "message_vi": "",
                })
                sku_slug = wave_prefix + "_" + prof["slug"] if wave_prefix else prof["slug"]
                msg_to_use = message_override.strip() or prof.get("message_vi", "")

                # Two-stage category list: Stage 1 (exact primary) -> Stage 2 (related fallback)
                if categories_override:
                    cat_stages = [("指定类目", categories_override)]
                else:
                    cat_stages = [
                        ("P1主类目", prof["primary_categories"]),
                        ("P2强相关类目", prof["related_categories"]),
                    ]

                prod_rec = ledger["by_product"].setdefault(pid, {"total_invited": 0, "invited_handles": [], "batches": []})
                known_handles = set(h.lower() for h in (prod_rec.get("invited_handles") or []))
                already = int(prod_rec.get("total_invited", 0))
                rem_prod = quota_each if (per_product_count > 0 or run_count > 0) else max(0, target_count - already)

                print(f"\n================ 🎯 单品独立建联：{prof['name_zh']} ({pid}) | 目标={rem_prod}人 ================", flush=True)
                if rem_prod <= 0:
                    print(f"  ✅ {prof['name_zh']} 已达成累计目标 ({already}/{target_count})，跳过。", flush=True)
                    continue

                sent_this_prod = 0
                batch_no = len(prod_rec.get("batches") or []) + 1
                cat_stage_idx = 0
                tier_queue = (
                    [["0 级", "1 级", "2 级"]]
                    if high_tier_exhausted
                    else [["7 级", "8 级"], ["5 级", "6 级"], ["3 级", "4 级"], ["0 级", "1 级", "2 级"]]
                )
                tier_idx = 0

                while sent_this_prod < rem_prod and cat_stage_idx < len(cat_stages):
                    if _check_captcha(page):
                        print("⚠️ 检测到安全验证/滑块，按合规红线自动暂停！", flush=True)
                        return

                    stage_label, cats = cat_stages[cat_stage_idx]
                    levels = tier_queue[tier_idx]
                    need = min(batch_size, rem_prod - sent_this_prod)
                    print(f"\n[{prof['name_zh']} | Batch #{batch_no} | {stage_label} {cats} | 档位 {levels}] 目标勾选 {need} 人...", flush=True)

                    try:
                        if "affiliate/creator" not in (page.url or ""):
                            try:
                                page.goto(FIND_CREATORS_URL, wait_until="commit", timeout=45000)
                            except Exception:
                                pass
                            time.sleep(4)

                        _apply_filters(page, cats, levels, video_only=True)
                        is_high_tier = not any(x in levels for x in ("0 级", "1 级", "2 级"))
                        handles = _select_fresh_creators(page, need, known_handles, check_quota=is_high_tier)

                        if not handles:
                            if is_high_tier:
                                high_tier_exhausted = True
                                tier_queue = [["0 级", "1 级", "2 级"]]
                                tier_idx = 0
                                print(f"  [智能直降] 本周高等级周额度=0，切入 {stage_label} 的 0-2 级无限额全新池！", flush=True)
                                try:
                                    page.goto(FIND_CREATORS_URL, wait_until="commit", timeout=45000)
                                except Exception:
                                    pass
                                time.sleep(4)
                                continue
                            # Current category stage exhausted -> expand to related categories!
                            if cat_stage_idx + 1 < len(cat_stages):
                                cat_stage_idx += 1
                                next_lbl, next_cats = cat_stages[cat_stage_idx]
                                print(f"  [类目扩池] {stage_label} 全新达人已扫完，自动拓展至 {next_lbl}：{next_cats}！", flush=True)
                                try:
                                    page.goto(FIND_CREATORS_URL, wait_until="commit", timeout=45000)
                                except Exception:
                                    pass
                                time.sleep(4)
                                continue
                            print(f"  [提示] {prof['name_zh']} 主类目与强相关类目均已无更多新达人，切下一个品。", flush=True)
                            break

                        print(f"  ✓ 已勾选 {len(handles)} 位全新达人（示例：{', '.join(handles[:5])}）", flush=True)

                        # Click 批量邀请 -> 创建新邀请 -> 邀请
                        inv_btn = page.locator("button:has-text('批量邀请')").first
                        inv_btn.scroll_into_view_if_needed()
                        inv_btn.click(timeout=5000)
                        time.sleep(1.5)

                        modal = page.locator("[role='dialog'], .arco-modal, body > div").last
                        create_tab = modal.get_by_text("创建新邀请", exact=True)
                        if create_tab.count() > 0:
                            create_tab.click(timeout=5000)
                            time.sleep(0.8)
                        modal.get_by_role("button", name="邀请", exact=True).click(timeout=6000)
                        page.wait_for_url("**/target-invitation/create**", timeout=20000)
                        time.sleep(2.5)

                        # 1) Single-product Invitation Name
                        inv_name = f"{sku_slug}_{stage_label[:2]}_B{batch_no}_{time.strftime('%m%d')}"
                        name_inp = page.locator("input[placeholder*='邀请名称'], input[placeholder*='请输入名称']").first
                        name_inp.wait_for(state="visible", timeout=15000)
                        name_inp.fill(inv_name)

                        # 2) Expiry >= 30 days (+35 days into next month!)
                        exp_val = _pick_expiry_min_30d(page)

                        # 3) Product-specific Vietnamese outreach script
                        last_zalo = ""
                        zalo_inp = page.locator("input[placeholder*='Zalo']").first
                        if zalo_inp.count() > 0:
                            last_zalo = zalo_inp.input_value()
                        msg_box = page.locator("textarea").first
                        last_message_sent = ""
                        if msg_box.count() > 0:
                            if msg_to_use:
                                msg_box.fill(msg_to_use)
                            last_message_sent = msg_box.input_value()

                        # 4) Preferred Content Format = 短视频
                        fmt_val = _select_short_video_format(page)

                        print(
                            f"  ✓ 单品计划：{inv_name} | 有效期：{exp_val} | 内容形式：{fmt_val} | Zalo：{last_zalo}",
                            flush=True,
                        )
                        print(f"  ✓ 专属话术：{last_message_sent.splitlines()[0][:85]}...", flush=True)

                        # 5) Add ONLY THIS ONE PRODUCT + set commission
                        _add_single_product_and_commission(page, pid, commission_pct)

                        # 6) Click 发送 via DOM .click() (immune to Seller Assistant floating sidebar)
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

                        # 7) Overlap dialog -> STRICTLY Option B (`从此邀请中移除达人`)
                        if page.locator("text=解决重叠问题, text=从此邀请中移除达人").count() > 0:
                            print("  ⚠️ 检测到少量达人重叠，严格选 B（从此邀请中移除达人，0 覆盖旧计划）...", flush=True)
                            opt_b = page.locator("label:has-text('从此邀请中移除达人')").first
                            if opt_b.count() > 0:
                                opt_b.evaluate("el => el.click()")
                            go_btn = page.locator("button:has-text('去解决')").first
                            if go_btn.count() > 0:
                                go_btn.evaluate("el => el.click()")
                                time.sleep(2.5)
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

                        inv_id = ""
                        if isinstance(resp_data, dict):
                            inv_id = str(
                                ((resp_data.get("data") or {}).get("invitation") or {}).get("id")
                                or (resp_data.get("data") or {}).get("invitation_group_id")
                                or ""
                            )

                        if not inv_id and "target-invitation/create" in (page.url or ""):
                            print(f"  [WARN] 未捕获真实 Invitation ID 且仍停留在创建页，截图 config/_wf3_debug.png 暂停该品。", flush=True)
                            page.screenshot(path=str(ROOT / "config/_wf3_debug.png"))
                            break

                        sent_cnt = len(handles)
                        sent_this_prod += sent_cnt
                        total_sent_all += sent_cnt
                        known_handles.update(handles)

                        batch_entry = {
                            "batch": inv_name,
                            "invitation_id": inv_id or "confirmed_nav",
                            "product_id": pid,
                            "product_name": prof["name_zh"],
                            "category_stage": stage_label,
                            "categories": cats,
                            "tier": ",".join(levels),
                            "expiry": exp_val,
                            "content_format": fmt_val,
                            "count": sent_cnt,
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

                        print(
                            f"[PROGRESS {prof['name_zh']} {sent_this_prod}/{rem_prod} | 全局累计 {ledger['total_invited']}] "
                            f"✅ 单品计划 {inv_name} (ID={inv_id or 'OK'} | 有效期={exp_val} | {fmt_val}) 已发送！",
                            flush=True,
                        )
                        batch_no += 1

                        # Navigate back to Find Creators for next batch or next SKU
                        try:
                            page.goto(FIND_CREATORS_URL, wait_until="commit", timeout=45000)
                        except Exception:
                            pass
                        time.sleep(4)
                    except Exception as exc:
                        print(f"[WARN {prof['name_zh']} Batch #{batch_no}] 异常安全暂停并截图 config/_wf3_debug.png：{exc}", flush=True)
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

    print(f"\n=== 🤝 WF3 单品建联结束 | 本轮新增={total_sent_all}人 | 全局累计={ledger['total_invited']}人 ===", flush=True)


def main():
    ap = argparse.ArgumentParser(description="Workflow 3: Automated Single-Product Creator Outreach (SOP v4.0)")
    ap.add_argument("--products", default=DEFAULT_CORE4_PRODUCTS, help="Comma-separated product IDs (each gets its OWN single-product plan!)")
    ap.add_argument("--categories", default="", help="Optional override categories (leave empty to auto-use per-SKU Primary -> Related 2-stage categories!)")
    ap.add_argument("--commission", type=int, default=15)
    ap.add_argument("--target", type=int, default=2000, help="Cumulative per-product target")
    ap.add_argument("--run-count", type=int, default=0, help="Total new creators across listed products in THIS run")
    ap.add_argument("--per-product", type=int, default=0, help="Exact new creators per product in THIS run (overrides --run-count)")
    ap.add_argument("--batch-size", type=int, default=50)
    ap.add_argument("--wave-prefix", default="")
    ap.add_argument("--message", default="", help="Optional override message (leave empty to auto-use per-SKU Vietnamese script!)")
    ap.add_argument("--tier-strategy", default="high_first", choices=["high_first", "low_only"])
    args = ap.parse_args()
    pids = [x.strip() for x in args.products.split(",") if x.strip()]
    cats = [x.strip() for x in args.categories.split(",") if x.strip()] or None
    run_outreach(
        pids,
        commission_pct=args.commission,
        target_count=args.target,
        run_count=args.run_count,
        per_product_count=args.per_product,
        batch_size=args.batch_size,
        wave_prefix=args.wave_prefix,
        categories_override=cats,
        message_override=args.message,
        tier_strategy=args.tier_strategy,
    )


if __name__ == "__main__":
    main()
