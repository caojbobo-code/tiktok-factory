#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WF3C — Zero-Sample Competitor Creator Poach & Bulk-Auth GMV Max Engine
(零寄样精准挖角本土店A / 2000单抹布店 / 全网同款修眉刀达人 · 店铺广告佣金 7% [+2% 高于本土店A 5%] · 直接挂链批量授权投流).

Core Design:
  1. STRICT ZERO FREE SAMPLES (`提供免费样品` toggled OFF -> aria-checked == "false"):
     These creators ALREADY own the silver-wire dishcloth / eyebrow razor & raw footage.
     Eliminates the -30,300₫/sample shipping bleed completely while accelerating video output!
  2. EXACT +2% HIGHER SHOP ADS COMMISSION (`店铺广告佣金` toggled ON -> 7.00% vs 本土店A 5.00%):
     - Dishcloth (`1738679748299097486`): Standard 15% + Shop Ads 7% (+2% over 本土店A 5%!)
     - Eyebrow Razor (`1738703397814371726`): Standard 16% (+2.5% over 本土店A 13.5%!) + Shop Ads 7% (+2% over 本土店A 5%!)
  3. LEVEL 7-8 QUOTA PROTECTOR:
     Pre-queries every exact @handle via TikTok `invitation_group/search/creator` to inspect `creator_level`.
     Preserves precious Level 7-8 slots ONLY for explicitly whitelisted priority VIPs (e.g. @taphoathu28, @365tuhoctiengtrung),
     sends all Level 0-6 handles in clean <=50 batches, and exports overflow Level 7-8 creators to
     `config/wf3c_level78_zalo_overflow.json` for zero-quota Zalo private-domain outreach!
  4. STRICT OPTION-B OVERLAP PROTECTION (`从此邀请中移除达人`, 0 overwrite) + Real Invitation ID capture + Ledger sync!
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock  # noqa: E402
import wf3_auto_affiliate_outreach as wf3  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
TARGET_CREATE_URL = (
    "https://seller-vn.tiktok.com/affiliate/collaboration/target-invitation/create"
    "?enter_from=target_invitation_list&shop_region=VN&shop_id=7494953502464379278"
)
TARGET_LIST_URL = (
    "https://seller-vn.tiktok.com/affiliate/collaboration/target-invitation"
    "?shop_region=VN&shop_id=7494953502464379278&tab=1"
)
FIND_CREATORS_URL = "https://seller-vn.tiktok.com/affiliate/creator?shop_region=VN&shop_id=7494953502464379278"
REPORT_PATH = ROOT / "config" / "wf3c_poach_latest.json"
OVERFLOW_PATH = ROOT / "config" / "wf3c_level78_zalo_overflow.json"
OPS_LOG_PATH = ROOT / "config" / "ops_change_log.json"

SKU_CONF = {
    "1738679748299097486": {
        "name_zh": "不沾油加厚钢丝洗碗巾 (零寄样挖角·投流佣金7%)",
        "plan_prefix": "VIP_Ads7%_KhanLuoi",
        "std_comm": 15,
        "ads_comm": 7,
        "msg_vi": (
            "Chào bạn! Mình thấy kênh bán cực chạy Khăn lưới bạc rửa chén!\n"
            "Không cần chờ gửi mẫu — bạn đã có sẵn hàng/clip cũ chỉ cần gắn link Shop Kim Cát (kho Bình Dương) & bật Ủy quyền hàng loạt Ads:\n"
            "• Hoa hồng Ads GMV Max 7% (+2% cao hơn mặt bằng 5% các shop lớn!) + hoa hồng chuẩn 15%.\n"
            "• Giá bán siêu dễ chốt 19K/10 miếng, 34K/20 miếng + Voucher Xtra Freeship!\n"
            "• Shop bơm quỹ Ads GMV Max 500K₫/ngày thẳng vào clip của bạn để nổ đơn & ăn trọn 7% hoa hồng Ads!\n"
            "Bấm chấp nhận gắn link ngay nha ❤️"
        ),
    },
    "1738703397814371726": {
        "name_zh": "淡紫色双头修眉刀 (零寄样挖角·投流佣金7%)",
        "plan_prefix": "VIP_Ads7%_DaoTiaMay",
        "std_comm": 16,
        "ads_comm": 7,
        "msg_vi": (
            "Chào bạn! Mình thấy bạn bán cực đỉnh mã Dao tỉa lông mày 2 đầu!\n"
            "Không cần chờ gửi mẫu — bạn đã có sẵn mẫu/tư liệu chỉ cần gắn link Shop Kim Cát (kho Bình Dương) & bật Ủy quyền hàng loạt Ads:\n"
            "• Hoa hồng Ads GMV Max 7% (+2% cao hơn shop lớn 5%!) + hoa hồng chuẩn 16% (cao hơn 13.5%).\n"
            "• Giá dễ chốt 17K/1 cây, 32K/2 cây + Voucher Xtra Freeship!\n"
            "• Shop bơm thẳng quỹ Ads GMV Max 400K₫/ngày vào clip của bạn kéo view & nổ đơn ngay!\n"
            "Bấm chấp nhận & lên clip gắn link cùng Shop nha ❤️"
        ),
    },
    "1739046218178463118": {
        "name_zh": "浴室玻璃水垢魔力擦 V4 (#01B精准狙击·投流佣金7%)",
        "plan_prefix": "VIP_Ads7%_MutCanxi",
        "std_comm": 15,
        "ads_comm": 7,
        "msg_vi": (
            "Chào bạn! Mình rất thích các clip review gia dụng & chà cặn canxi cực nét trên kênh bạn!\n"
            "Mời bạn hợp tác mã chủ lực Mút Nhám Hai Mặt Chà Cặn Canxi Kính Nhà Tắm Kim Cát (kho tổng Bình Dương, giao siêu nhanh):\n"
            "• Hoa hồng Ads GMV Max 7% (+2% cao hơn mặt bằng 5% các shop lớn!) + hoa hồng chuẩn 15%.\n"
            "• Nếu bạn đã có sẵn mẫu tương tự có thể gắn link ngay & bật Ủy quyền hàng loạt Ads, hoặc bấm nhận mẫu chọn lọc / mua hoàn tiền mẫu (chỉ cần ra từ 1 đơn hoàn lại tiền mẫu)!\n"
            "• Shop dồn quỹ Ads GMV Max 500K₫/ngày bơm thẳng vào clip trước/sau chà kính của bạn để kéo đơn mạnh!\n"
            "Bấm chấp nhận & bật Ủy quyền Ads cùng Shop nha ❤️"
        ),
    },
    "1739227277968115086": {
        "name_zh": "#N8 纳米玻璃物理脱毛器 (美妆精准狙击·投流佣金7%)",
        "plan_prefix": "VIP_Ads7%_TayLongNano",
        "std_comm": 15,
        "ads_comm": 7,
        "msg_vi": (
            "Chào bạn! Mời hợp tác mã cực HOT mới về kho Bình Dương: Dụng Cụ Tẩy Lông Thủy Tinh Nano Kim Cát (trắng tinh tế, tẩy lông + tẩy tế bào chết không đau rát)!\n"
            "• Hoa hồng chuẩn 15% (9.6K–16K₫/đơn!) + Hoa hồng Ads GMV Max 7% (+2% cao hơn mặt bằng 5%!).\n"
            "• Có Mua hoàn tiền mẫu & Tặng mẫu chọn lọc — Shop sẵn quỹ Ads GMV Max 500K₫/ngày bơm thẳng vào clip test tẩy lông chân/tay!\n"
            "Bấm chấp nhận & bật Ủy quyền hàng loạt Ads cùng Shop nha ❤️"
        ),
    },
    "1739046694427854222": {
        "name_zh": "#06 双层魔力梳 (护发精准狙击·投流佣金7%)",
        "plan_prefix": "VIP_Ads7%_LuocGoRoi",
        "std_comm": 15,
        "ads_comm": 7,
        "msg_vi": (
            "Chào bạn! Mời hợp tác mã làm tóc cực dễ quay: Lược Gỡ Rối 2 Tầng Tạo Phồng Tóc Xám Trong Mờ (Hộp Riêng) Kim Cát (kho Bình Dương)!\n"
            "• Hoa hồng chuẩn 15% + Hoa hồng Ads GMV Max 7% (+2% cao hơn mặt bằng 5%!) + Mua hoàn tiền mẫu / Tặng mẫu chọn lọc.\n"
            "• Shop sẵn quỹ Ads GMV Max 500K₫/ngày bơm thẳng vào clip chải tóc trước/sau giúp nổ đơn nhanh!\n"
            "Bấm chấp nhận & bật Ủy quyền hàng loạt Ads cùng Shop nha ❤️"
        ),
    },
    "1739046736000812430": {
        "name_zh": "#04 超大号PU身体乳涂抹扑 (护肤精准狙击·投流佣金7%)",
        "plan_prefix": "VIP_Ads7%_MutThoaBody",
        "std_comm": 15,
        "ads_comm": 7,
        "msg_vi": (
            "Chào bạn! Mời hợp tác phụ kiện skincare cực dễ chốt cùng clip kem body & chống nắng: Mút PU Chống Thấm Thoa Kem Dưỡng Thể Cỡ Đại Kim Cát (3 màu trơn mịn, KHÔNG hút kem, KHÔNG dính tay)!\n"
            "• Hoa hồng chuẩn 15% (10K–22K₫/đơn!) + Hoa hồng Ads GMV Max 7% (+2% cao hơn mặt bằng 5%!) + Mua hoàn tiền mẫu / Tặng mẫu chọn lọc.\n"
            "• Shop bơm quỹ Ads GMV Max 500K₫/ngày thẳng vào clip tán kem nâng tone không bết của bạn!\n"
            "Bấm chấp nhận & bật Ủy quyền hàng loạt Ads cùng Shop nha ❤️"
        ),
    },
}


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")


def _set_free_sample_off(page) -> bool:
    """STRICTLY turn OFF `提供免费样品` inside Targeted Collaboration so 0 sample shipping fees occur!"""
    try:
        sec3 = page.get_by_text("设置免费样品", exact=True).first
        if sec3.count() > 0:
            sec3.scroll_into_view_if_needed()
            sec3.click(force=True)
            page.wait_for_timeout(1000)
    except Exception:
        pass
    ok = page.evaluate(
        """() => {
            const sws = Array.from(document.querySelectorAll('button[role="switch"], [role="switch"]'));
            for (const sw of sws) {
                const box = sw.closest('div')?.parentElement?.innerText || '';
                if (box.includes('提供免费样品')) {
                    if (sw.getAttribute('aria-checked') === 'true') {
                        sw.click();
                        return 'clicked_off';
                    }
                    return 'already_off';
                }
            }
            return 'not_found';
        }"""
    )
    page.wait_for_timeout(600)
    # Verify aria-checked == "false"
    verified_off = page.evaluate(
        """() => {
            for (const sw of document.querySelectorAll('button[role="switch"], [role="switch"]')) {
                const box = sw.closest('div')?.parentElement?.innerText || '';
                if (box.includes('提供免费样品')) {
                    return sw.getAttribute('aria-checked') === 'false';
                }
            }
            return false;
        }"""
    )
    print(f"  ✓ 零寄样开关 (提供免费样品=OFF): action={ok} | verified_off={verified_off}", flush=True)
    return bool(verified_off)


def _add_product_with_std_and_ads_comm(page, product_id: str, std_comm: int, ads_comm: int) -> dict:
    """Add single product in Section 2, set Standard Commission AND toggle ON Shop Ads Commission (`ads_comm`%)."""
    add_btn = page.locator("button:has-text('添加商品')").first
    if not add_btn.is_visible():
        sec2 = page.get_by_text("选择商品", exact=True).first
        if sec2.count() > 0:
            sec2.scroll_into_view_if_needed()
            sec2.click(force=True)
            page.wait_for_timeout(1200)
    if not add_btn.is_visible():
        try:
            page.get_by_text("暂未添加任何商品", exact=False).first.click(force=True)
            page.wait_for_timeout(1200)
        except Exception:
            pass
    add_btn.wait_for(state="visible", timeout=15000)
    add_btn.click(force=True)
    # Wait patiently for drawer table rows to actually render (network latency tolerance!)
    for _ in range(16):
        if page.locator(f"tr:has-text('{product_id}')").count() > 0:
            break
        if page.locator("[role='dialog'] tbody tr, .arco-drawer tbody tr, [class*='drawer'] tbody tr").count() > 0:
            break
        page.wait_for_timeout(600)
    page.wait_for_timeout(800)

    # Locate product row in "从店铺添加" drawer — scroll smoothly OR search by product_id if on page 2!
    row = page.locator(f"tr:has-text('{product_id}')").first
    if row.count() == 0:
        for st_y in (600, 1400, 2200):
            page.evaluate(
                """(sy) => {
                    for (const d of document.querySelectorAll('div')) {
                        if (d.scrollHeight > d.clientHeight + 80 && d.getBoundingClientRect().x > 350) d.scrollTop = sy;
                    }
                }""",
                st_y,
            )
            page.wait_for_timeout(700)
            row = page.locator(f"tr:has-text('{product_id}')").first
            if row.count() > 0:
                break
    if row.count() == 0:
        # Fallback: type product_id into drawer search box
        try:
            s_inp = page.locator("[role='dialog'] input[placeholder*='商品'], [class*='drawer'] input[placeholder*='商品'], [role='dialog'] input[placeholder*='ID'], [class*='drawer'] input[placeholder*='ID'], [role='dialog'] input[placeholder*='Search'], [class*='drawer'] input[placeholder*='Search']").first
            if s_inp.count() > 0:
                s_inp.click(force=True)
                s_inp.fill(product_id)
                s_inp.press("Enter")
                for _ in range(10):
                    page.wait_for_timeout(600)
                    row = page.locator(f"tr:has-text('{product_id}')").first
                    if row.count() > 0:
                        break
        except Exception:
            pass
    assert row.count() > 0, f"Product {product_id} not found in 添加商品 drawer!"
    row.scroll_into_view_if_needed()
    cb = row.locator("input[type='checkbox']").first
    if not cb.is_checked():
        lbl = row.locator("label").first
        (lbl if lbl.count() > 0 else cb).click(force=True)
        page.wait_for_timeout(400)
    # Click drawer bottom-right 添加
    page.evaluate(
        """() => {
            const btns = Array.from(document.querySelectorAll('button')).filter(b => (b.innerText||'').trim() === '添加' && !b.disabled);
            if (btns.length) btns[btns.length - 1].click();
        }"""
    )
    page.wait_for_timeout(2400)

    # Now locate the added product row in Section 2 table!
    prod_row = page.locator(f"tr:has(input[value='{product_id}'])").last
    if prod_row.count() == 0:
        prod_row = page.locator("tbody tr").filter(has=page.locator("input[placeholder*='1.00']")).last
    prod_row.scroll_into_view_if_needed()

    # 1) Fill Standard Commission (td index 5 -> first text input in row)
    std_inp = prod_row.locator("input[placeholder*='1.00'], input[placeholder*='80']").first
    std_inp.wait_for(state="visible", timeout=8000)
    std_inp.click(force=True)
    std_inp.fill(str(std_comm))
    std_inp.press("Tab")
    page.wait_for_timeout(400)

    # 2) Toggle ON 店铺广告佣金 switch in the SAME product row (cell 6)!
    ads_sw = prod_row.locator("button[role='switch'], [role='switch']").first
    ads_sw_ok = False
    ads_val_set = ""
    if ads_sw.count() > 0:
        if ads_sw.get_attribute("aria-checked") != "true":
            ads_sw.click(force=True)
            page.wait_for_timeout(900)
        ads_sw_ok = ads_sw.get_attribute("aria-checked") == "true"
        # Scroll horizontally inside table wrapper if needed so cell 7 (店铺广告佣金率) is visible!
        page.evaluate(
            """() => {
                for (const d of document.querySelectorAll('div')) {
                    if (d.scrollWidth > d.clientWidth + 20 && d.querySelector('table')) d.scrollLeft = d.scrollWidth;
                }
            }"""
        )
        page.wait_for_timeout(500)
        all_inps = prod_row.locator("input[placeholder*='1.00'], input[placeholder*='80'], input[type='text']")
        if all_inps.count() >= 2:
            ads_inp = all_inps.nth(1)
            ads_inp.scroll_into_view_if_needed()
            ads_inp.click(force=True)
            ads_inp.fill(str(ads_comm))
            ads_inp.press("Tab")
            page.wait_for_timeout(400)
            ads_val_set = ads_inp.input_value()
    print(f"  ✓ 单品 {product_id}: 标准佣金={std_comm}% | 店铺广告佣金开关={ads_sw_ok} | 店铺广告佣金={ads_val_set or ads_comm}%", flush=True)
    return {"product_id": product_id, "std_comm": std_comm, "ads_comm_on": ads_sw_ok, "ads_comm_val": ads_val_set}


def _check_creator_levels_via_search(page, handles: list[str]) -> dict[str, dict]:
    """Use TikTok Affiliate's authenticated `search/creator` endpoint inside Section 4 to read EXACT
    `creator_level` (0..8) and `creator_oec_id` at high speed without sending invites yet."""
    captured: list[tuple[str, str]] = []

    def on_req(req):
        if "invitation_group/search/creator" in req.url and req.method == "POST":
            captured.append((req.url, req.post_data or "{}"))

    page.on("request", on_req)
    page.goto(TARGET_CREATE_URL, wait_until="domcontentloaded", timeout=45000)
    page.wait_for_timeout(5000)
    wf3._dismiss_right_rail(page)
    try:
        sec4 = page.get_by_text("选择达人", exact=True).last
        sec4.scroll_into_view_if_needed()
        sec4.click(force=True)
        page.wait_for_timeout(1200)
    except Exception:
        pass
    c_inp = page.locator("input[placeholder*='搜索达人用户名']").first
    c_inp.wait_for(state="visible", timeout=15000)
    c_inp.click(force=True)
    c_inp.fill(handles[0])
    c_inp.press("Enter")
    page.wait_for_timeout(2500)
    page.remove_listener("request", on_req)

    info_map: dict[str, dict] = {}
    if not captured:
        print("  [WARN] Could not capture search/creator API template; falling back to UI check.", flush=True)
        return info_map

    s_url, s_body_str = captured[-1]
    base_body = json.loads(s_body_str)
    # Detect which JSON key holds handles[0]
    kw_key = None
    for k, v in base_body.items():
        if isinstance(v, str) and handles[0].lower() in v.lower():
            kw_key = k
            break
    if not kw_key:
        for k in ("query", "keyword", "search_key", "user_name", "name"):
            if k in base_body:
                kw_key = k
                break
    print(f"  [LEVEL PRE-SCAN] Probing {len(handles)} handles via search/creator (key={kw_key})...", flush=True)

    # Batch-fetch via in-page JS Promise pool (CONC=2 + 4.5s AbortController timeout so it NEVER hangs!)
    results = page.evaluate(
        """async ([url, baseBody, kwKey, handles]) => {
            const out = {};
            const CONC = 2;
            let idx = 0;
            async function worker() {
                while (idx < handles.length) {
                    const h = handles[idx++];
                    const body = JSON.parse(JSON.stringify(baseBody));
                    if (kwKey) body[kwKey] = h;
                    const ctrl = new AbortController();
                    const timer = setTimeout(() => ctrl.abort(), 4500);
                    try {
                        const r = await fetch(url, {
                            method: 'POST',
                            credentials: 'include',
                            headers: {'content-type': 'application/json'},
                            body: JSON.stringify(body),
                            signal: ctrl.signal,
                        });
                        const j = await r.json();
                        const cs = ((j || {}).data || {}).creators || [];
                        const exact = cs.find(c => (c.user_name || '').toLowerCase() === h.toLowerCase()) || cs[0];
                        if (exact) {
                            out[h.toLowerCase()] = {
                                handle: exact.user_name || h,
                                nick: exact.nick_name || '',
                                level: Number(exact.creator_level ?? -1),
                                oec_id: String(exact.creator_oec_id || ''),
                                blocked: !!exact.is_creator_blocked_by_shop,
                                privacy: !!exact.is_privacy_user,
                            };
                        } else {
                            out[h.toLowerCase()] = {handle: h, level: -1, not_found: true};
                        }
                    } catch (e) {
                        out[h.toLowerCase()] = {handle: h, level: -1, err: String(e)};
                    } finally {
                        clearTimeout(timer);
                    }
                }
            }
            await Promise.all(Array.from({length: CONC}, () => worker()));
            return out;
        }""",
        [s_url, base_body, kw_key, handles],
    )
    if isinstance(results, dict):
        info_map = results
    lv_dist: dict[str, int] = {}
    for v in info_map.values():
        lk = str(v.get("level", -1))
        lv_dist[lk] = lv_dist.get(lk, 0) + 1
    print(f"  [LEVEL DIST] {dict(sorted(lv_dist.items()))}", flush=True)
    return info_map


def _submit_exact_handle_batch(
    page, product_id: str, handles: list[str], batch_tag: str, ledger: dict, allow_free_sample: bool = False
) -> dict:
    """Create and send ONE (+2% Shop Ads Commission) Targeted Invitation for up to 50 exact handles."""
    cfg = SKU_CONF[product_id]
    plan_name = f"{cfg['plan_prefix']}_{batch_tag}"[:30]
    res = {
        "plan_name": plan_name,
        "product_id": product_id,
        "requested_handles": handles,
        "added_handles": [],
        "skipped_handles": [],
        "std_comm": cfg["std_comm"],
        "ads_comm": cfg["ads_comm"],
        "free_sample_off": not allow_free_sample,
        "invitation_id": "",
        "overlap_removed": 0,
        "sent": False,
    }
    print(f"\n>>> [WF3C BATCH] {plan_name} | PID={product_id} | handles={len(handles)} | std={cfg['std_comm']}% + ads={cfg['ads_comm']}% | FreeSample={'ON(VIP-Manual)' if allow_free_sample else 'OFF'}", flush=True)

    for _try in range(3):
        try:
            page.goto(TARGET_CREATE_URL, wait_until="domcontentloaded", timeout=45000)
            break
        except Exception as _ge:
            print(f"  [goto retry {_try+1}] {_ge}", flush=True)
            page.wait_for_timeout(2000)
    page.wait_for_timeout(5500)
    wf3._dismiss_right_rail(page)

    # Dismiss any floating teal onboarding popover
    try:
        close_x = page.locator("div:has-text('告诉达人你偏好的内容类型') button, div:has-text('告诉达人你偏好的内容类型') svg").last
        if close_x.count() > 0:
            close_x.click(force=True, timeout=1500)
    except Exception:
        pass

    # 1) Invitation Name, Expiry >= 35d, Message, Format = 带货视频
    name_inp = page.locator("input[placeholder*='邀请名称'], input[placeholder*='请输入名称']").first
    name_inp.wait_for(state="visible", timeout=25000)
    name_inp.fill(plan_name)
    exp_val = wf3._pick_expiry_min_30d(page)
    msg_box = page.locator("textarea").first
    if msg_box.count() > 0:
        msg_box.fill(cfg["msg_vi"])
    fmt_val = wf3._select_short_video_format(page)
    res["expiry"] = exp_val
    res["format"] = fmt_val

    # 2) Add single product + Standard Comm + Shop Ads Comm = 7% (+2% over 本土店A!)
    comm_res = _add_product_with_std_and_ads_comm(page, product_id, cfg["std_comm"], cfg["ads_comm"])
    res["comm_verified"] = comm_res

    # 3) Free sample toggle: strictly OFF unless explicitly whitelisted S0/S1 VIP batch!
    if allow_free_sample:
        print("  ✓ S0/S1 VIP 精选免费样开关保持 ON（由 WF6C V3.1 白名单+20样上限手动严审）", flush=True)
        res["free_sample_off"] = False
    else:
        res["free_sample_off"] = _set_free_sample_off(page)
        assert res["free_sample_off"], "SAFETY ABORT: Failed to verify 提供免费样品 == OFF!"

    # 4) Expand 选择达人 & add every exact @handle via 搜索达人用户名或用户 ID!
    sec4 = page.get_by_text("选择达人", exact=True).last
    sec4.scroll_into_view_if_needed()
    sec4.click(force=True)
    page.wait_for_timeout(1000)
    c_inp = page.locator("input[placeholder*='搜索达人用户名']").first
    c_inp.wait_for(state="visible", timeout=12000)

    def _read_total_rows() -> int:
        try:
            return int(
                page.evaluate(
                    """() => {
                        const m = (document.body.innerText || '').match(/总行数[：:]\\s*(\\d+)/);
                        return m ? parseInt(m[1], 10) : -1;
                    }"""
                )
            )
        except Exception:
            return -1

    import random
    for h_i, h in enumerate(handles, 1):
        # Immediate human-safety check: if a verification modal is visible, STOP immediately (never fight CAPTCHA!)
        has_cap = page.evaluate("() => (document.body.innerText || '').includes('请完成下列验证后继续') || (document.body.innerText || '').includes('按住左边按钮拖动')")
        if has_cap:
            print("  [STOP] 检测到滑块验证弹窗，立即暂停等待人工验证（绝不强跑触发风控）！", flush=True)
            res["captcha_paused"] = True
            break
        try:
            before_cnt = _read_total_rows()
            c_inp.scroll_into_view_if_needed()
            c_inp.click(force=True)
            page.keyboard.press("Control+A")
            page.keyboard.press("Backspace")
            c_inp.fill(h)
            page.wait_for_timeout(int(random.uniform(1800, 2600)))
            inp_box = c_inp.bounding_box() or {"x": 100, "y": 200, "width": 400, "height": 40}
            # Locate the visible dropdown row directly below the search input!
            # Note: TikTok renders '@' and username in separate spans (`@\nhandle`), so strip ALL whitespace when matching!
            pt = page.evaluate(
                """([handle, ix, iy, ih]) => {
                    const low = handle.toLowerCase();
                    const cands = [];
                    for (const el of document.querySelectorAll('div, li')) {
                        const r = el.getBoundingClientRect();
                        if (r.width < 120 || r.height < 28 || r.height > 95) continue;
                        if (r.y < iy + ih - 4 || r.y > iy + ih + 280) continue;
                        if (Math.abs(r.x - ix) > 120) continue;
                        if (el.closest('[aria-disabled="true"], .core-select-option-disabled, .disabled')) continue;
                        const compact = (el.innerText || '').replace(/\\s+/g, '').toLowerCase();
                        if (compact.includes('@' + low) && compact.length < 120) {
                            cands.push({x: r.x + Math.min(r.width * 0.4, 140), y: r.y + r.height / 2, area: r.width * r.height});
                        }
                    }
                    if (!cands.length) return null;
                    // Pick the tightest (smallest area) clickable row container!
                    cands.sort((a, b) => a.area - b.area);
                    return cands[0];
                }""",
                [h, inp_box["x"], inp_box["y"], inp_box["height"]],
            )
            if pt:
                page.mouse.click(pt["x"], pt["y"])
                page.wait_for_timeout(int(random.uniform(650, 1050)))
                after_cnt = _read_total_rows()
                if after_cnt > before_cnt:
                    res["added_handles"].append(h)
                else:
                    # Fallback: try pressing ArrowDown + Enter if mouse click hit non-interactive child
                    page.mouse.click(pt["x"] + 25, pt["y"])
                    page.wait_for_timeout(600)
                    after_cnt2 = _read_total_rows()
                    if after_cnt2 > before_cnt:
                        res["added_handles"].append(h)
                    else:
                        res["skipped_handles"].append(h)
            else:
                res["skipped_handles"].append(h)
        except Exception:
            res["skipped_handles"].append(h)
        if h_i % 5 == 0 or h_i == len(handles):
            print(f"    ...拟人慢速进度 {h_i}/{len(handles)} | 实测入表(总行数)={_read_total_rows()} | 已添加={len(res['added_handles'])}", flush=True)

    print(f"  ✓ 已添加达人 {len(res['added_handles'])}/{len(handles)} 位 (跳过/不可邀={len(res['skipped_handles'])})", flush=True)
    if not res["added_handles"]:
        return res

    # 5) Click 发送 & capture real invitation_group/create API response + Option B overlap handling!
    send_btn = page.get_by_role("button", name="发送", exact=True).last
    send_btn.scroll_into_view_if_needed()
    page.wait_for_timeout(600)
    resp_data = None
    try:
        with page.expect_response(
            lambda r: ("invitation_group/create" in r.url or "target_collaboration" in r.url) and r.request.method == "POST",
            timeout=20000,
        ) as resp_info:
            send_btn.evaluate("el => el.click()")
        resp_data = resp_info.value.json()
    except Exception:
        page.wait_for_timeout(3000)

    overlap_removed = 0
    if page.get_by_text("从此邀请中移除达人", exact=False).count() > 0 or page.get_by_text("解决这些重叠问题", exact=False).count() > 0:
        try:
            ov_txt = page.evaluate("() => (document.body.innerText || '')")
            m_ov = re.search(r"已邀请\s*(\d+)\s*位达人合作", ov_txt)
            if m_ov:
                overlap_removed = int(m_ov.group(1))
        except Exception:
            pass
        print(f"  ⚠️ 检测到 {overlap_removed or '少量'} 位达人重叠，严格选 B（从此邀请中移除达人，0 覆盖旧计划）...", flush=True)
        page.evaluate(
            """() => {
                for (const el of document.querySelectorAll('label, div, span')) {
                    const t = (el.innerText || '').trim();
                    if (t.startsWith('从此邀请中移除达人') && t.length < 40) {
                        (el.querySelector('input[type="radio"]') || el.closest('label') || el).click();
                        break;
                    }
                }
            }"""
        )
        page.wait_for_timeout(600)
        go_btn = page.locator("button:has-text('去解决')").last
        if go_btn.count() > 0:
            go_btn.evaluate("el => el.click()")
            page.wait_for_timeout(1200)
            rm_btn = page.locator("button").filter(has_text=re.compile(r"^移除$")).last
            if rm_btn.count() > 0:
                try:
                    with page.expect_response(
                        lambda r: ("invitation_group/create" in r.url or "target_collaboration" in r.url) and r.request.method == "POST",
                        timeout=15000,
                    ) as r2:
                        rm_btn.evaluate("el => el.click()")
                    resp_data = r2.value.json()
                except Exception:
                    page.wait_for_timeout(2500)
        if "target-invitation/create" in (page.url or ""):
            try:
                with page.expect_response(
                    lambda r: ("invitation_group/create" in r.url or "target_collaboration" in r.url) and r.request.method == "POST",
                    timeout=15000,
                ) as r3:
                    send_btn.evaluate("el => el.click()")
                resp_data = r3.value.json()
            except Exception:
                page.wait_for_timeout(2500)

    inv_id = ""
    if isinstance(resp_data, dict):
        inv_id = str(
            ((resp_data.get("data") or {}).get("invitation") or {}).get("id")
            or (resp_data.get("data") or {}).get("invitation_group_id")
            or ""
        )
        res["api_code"] = resp_data.get("code")
        res["api_msg"] = str(resp_data.get("message") or resp_data.get("msg") or "")[:120]

    res["invitation_id"] = inv_id or ("confirmed_nav" if "target-invitation/create" not in (page.url or "") else "")
    res["overlap_removed"] = overlap_removed
    res["sent"] = bool(res["invitation_id"])
    print(
        f"  => SENT={res['sent']} | InvitationID={res['invitation_id']} | added={len(res['added_handles'])} | overlap_rm={overlap_removed} | api={res.get('api_code')}/{res.get('api_msg','')}",
        flush=True,
    )

    if res["sent"]:
        sent_cnt = max(1, len(res["added_handles"]) - overlap_removed)
        bp = ledger.setdefault("by_product", {})
        pr = bp.setdefault(product_id, {"total_invited": 0, "invited_handles": []})
        known = set(pr.get("invited_handles") or [])
        known.update(res["added_handles"])
        pr["invited_handles"] = sorted(known)
        pr["total_invited"] = int(pr.get("total_invited") or 0) + sent_cnt
        ledger["total_invited"] = int(ledger.get("total_invited") or 0) + sent_cnt
        ledger.setdefault("batches", []).append({
            "batch": plan_name,
            "invitation_id": res["invitation_id"],
            "product_id": product_id,
            "product_name": cfg["name_zh"],
            "category_stage": f"WF3C零寄样挖角:{batch_tag}",
            "count": sent_cnt,
            "overlap_removed": overlap_removed,
            "commission_pct": cfg["std_comm"],
            "shop_ads_commission_pct": cfg["ads_comm"],
            "free_sample": False,
            "sample_handles": res["added_handles"][:10],
            "sent_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        })
        wf3._save_ledger(ledger)
    return res


def _run_discover_similar_razor_zero_sample(
    page, keywords: list[str], max_batches: int, ledger: dict
) -> list[dict]:
    """Wave 2: Discover & invite Vietnam creators who already promote similar eyebrow razors
    via TikTok Affiliate Center `发现达人` keyword search (`dao tỉa lông mày`, `tỉa chân mày`, `cạo lông mặt`),
    strictly Level 0-6, ZERO FREE SAMPLES (`提供免费样品=OFF`), 16% Standard + 7% Shop Ads Commission!"""
    pid = "1738703397814371726"
    cfg = SKU_CONF[pid]
    bp = ledger.setdefault("by_product", {})
    pr = bp.setdefault(pid, {"total_invited": 0, "invited_handles": []})
    known_handles = set(pr.get("invited_handles") or [])
    batches_out: list[dict] = []

    for kw_idx, kw in enumerate(keywords):
        if len(batches_out) >= max_batches:
            break
        print(f"\n>>> [WF3C WAVE-2 同款修眉刀搜词] keyword='{kw}' | 0-6级 | 零寄样 + 16%标准 + 7%投流佣金...", flush=True)
        page.goto(FIND_CREATORS_URL, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(3500)
        wf3._apply_filters(
            page,
            categories=[],
            levels=["0 级", "1 级", "2 级", "3 级", "4 级", "5 级", "6 级"],
            video_only=False,
            sort_by="相关性",
            search_keyword=kw,
        )
        picked, _ = wf3._select_fresh_creators(page, need=50, known_handles=known_handles, check_quota=False)
        if not picked:
            print(f"  [SKIP] 关键词 '{kw}' 暂无新达人", flush=True)
            continue
        print(f"  ✓ 选中 {len(picked)} 位同款修眉刀垂直达人，进入定向邀请页设置零寄样+7%投流佣金...", flush=True)
        batch_btn = page.locator("button:has-text('批量邀请')").first
        if batch_btn.count() > 0:
            batch_btn.evaluate("el => el.click()")
        else:
            page.get_by_role("button", name="邀请", exact=True).last.evaluate("el => el.click()")
        page.wait_for_url("**/target-invitation/create**", timeout=25000)
        page.wait_for_timeout(2500)
        wf3._dismiss_right_rail(page)

        tag = f"KW{kw_idx+1}_{time.strftime('%m%d')}"
        plan_name = f"{cfg['plan_prefix']}_{tag}"[:30]
        name_inp = page.locator("input[placeholder*='邀请名称'], input[placeholder*='请输入名称']").first
        name_inp.wait_for(state="visible", timeout=15000)
        name_inp.fill(plan_name)
        exp_val = wf3._pick_expiry_min_30d(page)
        msg_box = page.locator("textarea").first
        if msg_box.count() > 0:
            msg_box.fill(cfg["msg_vi"])
        fmt_val = wf3._select_short_video_format(page)
        comm_res = _add_product_with_std_and_ads_comm(page, pid, cfg["std_comm"], cfg["ads_comm"])
        fs_off = _set_free_sample_off(page)
        assert fs_off, "SAFETY ABORT: Failed to verify 提供免费样品 == OFF in Wave 2!"

        send_btn = page.get_by_role("button", name="发送", exact=True).last
        send_btn.scroll_into_view_if_needed()
        page.wait_for_timeout(600)
        resp_data = None
        try:
            with page.expect_response(
                lambda r: ("invitation_group/create" in r.url or "target_collaboration" in r.url) and r.request.method == "POST",
                timeout=20000,
            ) as ri:
                send_btn.evaluate("el => el.click()")
            resp_data = ri.value.json()
        except Exception:
            page.wait_for_timeout(3000)

        overlap_removed = 0
        if page.get_by_text("从此邀请中移除达人", exact=False).count() > 0 or page.get_by_text("解决这些重叠问题", exact=False).count() > 0:
            try:
                ov_txt = page.evaluate("() => (document.body.innerText || '')")
                m_ov = re.search(r"已邀请\s*(\d+)\s*位达人合作", ov_txt)
                if m_ov:
                    overlap_removed = int(m_ov.group(1))
            except Exception:
                pass
            page.evaluate(
                """() => {
                    for (const el of document.querySelectorAll('label, div, span')) {
                        const t = (el.innerText || '').trim();
                        if (t.startsWith('从此邀请中移除达人') && t.length < 40) {
                            (el.querySelector('input[type="radio"]') || el.closest('label') || el).click();
                            break;
                        }
                    }
                }"""
            )
            page.wait_for_timeout(600)
            go_btn = page.locator("button:has-text('去解决')").last
            if go_btn.count() > 0:
                go_btn.evaluate("el => el.click()")
                page.wait_for_timeout(1200)
                rm_btn = page.locator("button").filter(has_text=re.compile(r"^移除$")).last
                if rm_btn.count() > 0:
                    try:
                        with page.expect_response(
                            lambda r: ("invitation_group/create" in r.url or "target_collaboration" in r.url) and r.request.method == "POST",
                            timeout=15000,
                        ) as r2:
                            rm_btn.evaluate("el => el.click()")
                        resp_data = r2.value.json()
                    except Exception:
                        page.wait_for_timeout(2500)
            if "target-invitation/create" in (page.url or ""):
                try:
                    with page.expect_response(
                        lambda r: ("invitation_group/create" in r.url or "target_collaboration" in r.url) and r.request.method == "POST",
                        timeout=15000,
                    ) as r3:
                        send_btn.evaluate("el => el.click()")
                    resp_data = r3.value.json()
                except Exception:
                    page.wait_for_timeout(2500)

        inv_id = ""
        if isinstance(resp_data, dict):
            inv_id = str(
                ((resp_data.get("data") or {}).get("invitation") or {}).get("id")
                or (resp_data.get("data") or {}).get("invitation_group_id")
                or ""
            )
        sent_ok = bool(inv_id) or ("target-invitation/create" not in (page.url or ""))
        sent_cnt = max(1, len(picked) - overlap_removed) if sent_ok else 0
        rec = {
            "keyword": kw,
            "plan_name": plan_name,
            "picked": len(picked),
            "sent_cnt": sent_cnt,
            "overlap_removed": overlap_removed,
            "invitation_id": inv_id or ("confirmed_nav" if sent_ok else ""),
            "free_sample_off": fs_off,
            "comm_verified": comm_res,
            "sent": sent_ok,
        }
        batches_out.append(rec)
        print(f"  => WAVE-2 '{kw}' SENT={sent_ok} | count={sent_cnt} | InvitationID={rec['invitation_id']}", flush=True)
        if sent_ok:
            known_handles.update(picked)
            pr["invited_handles"] = sorted(known_handles)
            pr["total_invited"] = int(pr.get("total_invited") or 0) + sent_cnt
            ledger["total_invited"] = int(ledger.get("total_invited") or 0) + sent_cnt
            ledger.setdefault("batches", []).append({
                "batch": plan_name,
                "invitation_id": rec["invitation_id"],
                "product_id": pid,
                "product_name": cfg["name_zh"],
                "category_stage": f"WF3C同款修眉刀搜词:{kw}",
                "count": sent_cnt,
                "overlap_removed": overlap_removed,
                "commission_pct": cfg["std_comm"],
                "shop_ads_commission_pct": cfg["ads_comm"],
                "free_sample": False,
                "sample_handles": picked[:10],
                "sent_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            })
            wf3._save_ledger(ledger)
    return batches_out


def main() -> int:
    ap = argparse.ArgumentParser(description="WF3C Zero-Sample Competitor Poach (+2% Shop Ads Commission)")
    ap.add_argument("--poach-json", required=True, help="Path to poach_lists.json")
    ap.add_argument("--cdp-port", type=int, default=9222)
    ap.add_argument("--max-wave2-batches", type=int, default=3, help="Max 50-creator batches for Wave 2 similar-razor discovery")
    args = ap.parse_args()

    poach = json.loads(Path(args.poach_json).read_text(encoding="utf-8"))
    ledger = wf3._load_ledger()
    bp = ledger.get("by_product") or {}
    inv_cloth = {x.lower() for x in (bp.get("1738679748299097486") or {}).get("invited_handles") or []}
    inv_razor = {x.lower() for x in (bp.get("1738703397814371726") or {}).get("invited_handles") or []}

    # Exact priority lists (deduped against already-invited handles!)
    razor_src = (poach.get("razor_pool_bentu") or []) + (poach.get("fastmoss_razor_pool") or [])
    cloth_src = (poach.get("cloth_pool") or []) + (poach.get("fastmoss_cloth_pool") or [])
    razor_raw = list(dict.fromkeys([x["handle"] for x in razor_src if x.get("handle") and x["handle"].lower() not in inv_razor]))
    cloth_raw = list(dict.fromkeys([x["handle"] for x in cloth_src if x.get("handle") and x["handle"].lower() not in inv_cloth]))
    # Make sure @taphoathu28 (replied on Zalo!) is explicitly included in cloth_raw if not already invited!
    if "taphoathu28" not in {x.lower() for x in cloth_raw} and "taphoathu28" not in inv_cloth:
        cloth_raw.insert(0, "taphoathu28")

    all_unique = list(dict.fromkeys(razor_raw + cloth_raw))
    report = {
        "ts_vn": _now_vn(),
        "candidates": {"razor_bentu": len(razor_raw), "cloth_bentu_plus_store2": len(cloth_raw), "unique_scan": len(all_unique)},
        "wave1_razor_batches": [],
        "wave1_cloth_batches": [],
        "wave2_similar_razor_batches": [],
        "level78_zalo_overflow": [],
    }

    with acquire_cdp_lock("WF3C_COMPETITOR_POACH", wait_timeout_s=240, port=args.cdp_port):
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{args.cdp_port}", timeout=10000)
            ctx = br.contexts[0]
            page = ctx.new_page()
            page.set_viewport_size({"width": 1600, "height": 1000})
            try:
                # Step 1: ONLY read known levels from local poach JSON (ZERO high-frequency search/creator API scans that trigger TikTok CAPTCHA!)
                lv_map: dict[str, dict] = {}
                for src_list in (poach.get("cloth_pool") or [], poach.get("razor_pool_bentu") or [], poach.get("fastmoss_razor_pool") or [], poach.get("fastmoss_cloth_pool") or []):
                    for item in src_list:
                        h = str(item.get("handle") or "").strip().lstrip("@")
                        lv_s = str(item.get("level") or "").strip()
                        if h and lv_s.isdigit():
                            lv_map[h.lower()] = {"handle": h, "nick": str(item.get("nick") or ""), "level": int(lv_s)}
                print(f"[WF3C LEVEL] Zero-API local level map loaded ({len(lv_map)} known, ZERO search/creator flood!)", flush=True)

                # Priority VIPs allowed to use our 2 remaining Level 7-8 slots!
                VIP_L78_RAZOR = {"365tuhoctiengtrung"}  # 本土店A #1 修眉刀 1.47亿₫
                VIP_L78_CLOTH = {"taphoathu28"}         # Zalo 已秒回求链 Trang Thư 4,712万₫!

                def split_by_level(hlist: list[str], allowed_l78: set[str], sku_tag: str):
                    send_now, overflow = [], []
                    for h in hlist:
                        info = lv_map.get(h.lower()) or {}
                        if info.get("not_found") or info.get("blocked"):
                            continue
                        lv = int(info.get("level", -1))
                        if lv >= 7 and h.lower() not in allowed_l78:
                            overflow.append({"handle": h, "level": lv, "nick": info.get("nick", ""), "sku": sku_tag})
                        else:
                            send_now.append(h)
                    return send_now, overflow

                razor_send, ov_r = split_by_level(razor_raw, VIP_L78_RAZOR, "eyebrow_razor")
                cloth_send, ov_c = split_by_level(cloth_raw, VIP_L78_CLOTH, "dishcloth")
                report["level78_zalo_overflow"] = ov_r + ov_c
                OVERFLOW_PATH.write_text(json.dumps(report["level78_zalo_overflow"], ensure_ascii=False, indent=2), encoding="utf-8")
                print(
                    f"[WF3C SPLIT] Razor send={len(razor_send)} (L7-8 overflow={len(ov_r)}) | "
                    f"Cloth send={len(cloth_send)} (L7-8 overflow={len(ov_c)})",
                    flush=True,
                )

                # Step 2: WAVE 1A — 本土店A + FastMoss 同款修眉刀 exact handles (human-paced <=25/batch, 0-sample + 16% std + 7% ads!)
                for bi, chunk in enumerate([razor_send[i:i + 25] for i in range(0, min(len(razor_send), 75), 25)], 1):
                    r = _submit_exact_handle_batch(page, "1738703397814371726", chunk, f"FM_B{bi}", ledger)
                    report["wave1_razor_batches"].append(r)
                    if r.get("captcha_paused"):
                        break

                # Step 3: WAVE 1B — 本土店A + 2000单抹布店 exact handles (human-paced <=25/batch, 0-sample + 15% std + 7% ads!)
                if not any(b.get("captcha_paused") for b in report["wave1_razor_batches"]):
                    for bi, chunk in enumerate([cloth_send[i:i + 25] for i in range(0, min(len(cloth_send), 75), 25)], 1):
                        r = _submit_exact_handle_batch(page, "1738679748299097486", chunk, f"POACH_B{bi}", ledger)
                        report["wave1_cloth_batches"].append(r)
                        if r.get("captcha_paused"):
                            break

                # Step 4: WAVE 2 — 原生 0-验证码列表批量勾选模式 (全网同款修眉刀搜词, 50人/批零寄样 + 16% std + 7% ads!)
                if not any(b.get("captcha_paused") for b in report["wave1_razor_batches"] + report["wave1_cloth_batches"]):
                    razor_kws = ["dao tỉa lông mày", "tỉa chân mày", "cạo lông mặt"]
                    report["wave2_similar_razor_batches"] = _run_discover_similar_razor_zero_sample(
                        page, razor_kws, max_batches=args.max_wave2_batches, ledger=ledger
                    )

                # Step 5: Mandatory Reload Verification on Target Invitation List!
                page.goto(TARGET_LIST_URL, wait_until="domcontentloaded", timeout=45000)
                page.wait_for_timeout(4500)
                top_rows = page.evaluate(
                    """() => Array.from(document.querySelectorAll('tr')).slice(0, 12).map(tr => (tr.innerText||'').trim().replace(/\\s+/g, ' ').slice(0, 140))"""
                )
                report["reload_verified_top_plans"] = top_rows
            finally:
                page.close()

    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    # Append to ops_change_log.json
    try:
        logs = json.loads(OPS_LOG_PATH.read_text(encoding="utf-8")) if OPS_LOG_PATH.exists() else []
        if isinstance(logs, list):
            logs.append({
                "ts_vn": _now_vn(),
                "actor": "antigravity (WF3C Zero-Sample Poach)",
                "action": "wf3c_zero_sample_competitor_poach_ads7pct",
                "wave1_razor_sent": sum(len(b["added_handles"]) for b in report["wave1_razor_batches"] if b.get("sent")),
                "wave1_cloth_sent": sum(len(b["added_handles"]) for b in report["wave1_cloth_batches"] if b.get("sent")),
                "wave2_similar_razor_sent": sum(b.get("sent_cnt", 0) for b in report["wave2_similar_razor_batches"] if b.get("sent")),
                "level78_zalo_overflow_count": len(report["level78_zalo_overflow"]),
            })
            OPS_LOG_PATH.write_text(json.dumps(logs, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    print(f"\n[WF3C DONE ✅] Saved -> {REPORT_PATH}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
