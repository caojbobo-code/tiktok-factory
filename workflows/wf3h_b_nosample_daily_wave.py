#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WF3H — B店 (Kim Cát Tâm Điện · shop_id=7494953502464379278) Zero-Sample Competitor-Creator
15% Standard + 7% Shop Ads Commission Daily Wave Engine (Chrome 9223).

Boss Directive (2026-12-24):
  "B店目前寄不了样破局先用自己生产的视频投流 然后 开15佣金7%广告佣金 让原先就有样品和视频的竞品达人挂链和生产视频 继续后台 按这个策略建联."

Key Properties:
  1. STRICT ZERO FREE SAMPLES (`提供免费样品 == OFF`, verified by assertion before clicking Send!).
  2. EXACT 15% Standard Commission + 7% Shop Ads Commission (`22%` total, +2% higher Ads comm than Store A!).
  3. ZERO-CAPTCHA Native `发现达人` Product-Keyword Pool: finds Vietnam Level 0-6 creators already
     promoting the exact same category/product (so they already have samples & video footage on hand!).
  4. ZERO overwrite of existing plans (`从此邀请中移除达人`) + round-robin SKU rotation (2 batches/wave).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "workflows"))
try:
    import silent_win  # noqa: F401
except Exception:
    pass
from cdp_lock import (  # noqa: E402
    acquire_cdp_lock,
    ensure_cdp_browser,
    goto_and_wait_ready,
    has_captcha,
    human_pause,
    wait_page_ready,
)
import wf3_auto_affiliate_outreach as wf3  # noqa: E402
import wf3c_competitor_poach_zero_sample as wf3c  # noqa: E402
try:
    import rsi_telemetry as rsi  # noqa: E402
except Exception:
    rsi = None  # type: ignore

VN_TZ = timezone(timedelta(hours=7))
STATE_PATH = ROOT / "config" / "wf3h_b_nosample_state.json"

B_NOSAMPLE_SKUS: list[dict[str, Any]] = [
    {
        "pid": "1739046218178463118",
        "sku": "bathroom_magic_eraser_vn",
        "name_zh": "#01B 浴室玻璃水垢魔力擦 (15%+7%零寄样)",
        "plan_prefix": "B_NoSamp15_7_Canxi",
        "std_comm": 15,
        "ads_comm": 7,
        "keywords": ["tẩy cặn canxi", "mút chà kính", "vệ sinh nhà tắm"],
        "msg_vi": (
            "Chào bạn! Thấy kênh bạn quay clip dọn nhà tắm/tẩy cặn canxi cực nét!\n"
            "Shop Kim Cát (kho Bình Dương) mời gắn link Mút Chà Cặn Canxi 2 Mặt (bạn có sẵn mẫu/clip đăng liền không cần chờ mẫu):\n"
            "• Hoa hồng 22% (15% chuẩn + 7% Ads GMV Max) + giá sale 50% (17.9K-49K) + Freeship.\n"
            "• Nhắn Zalo 0789.350.721 gửi @ID để nhận ưu tiên 22% HH & hỗ trợ ngân sách Ads đẩy clip ngay nha ❤️"
        ),
    },
    {
        "pid": "1738703397814371726",
        "sku": "eyebrow_razor_fulltest",
        "name_zh": "淡紫色双头修眉刀 (15%+7%零寄样)",
        "plan_prefix": "B_NoSamp15_7_DaoMay",
        "std_comm": 15,
        "ads_comm": 7,
        "keywords": ["dao tỉa lông mày", "tỉa chân mày", "cạo lông mặt"],
        "msg_vi": (
            "Chào bạn! Mình thấy bạn có nhiều clip beauty/tỉa lông mày cực cuốn!\n"
            "Bạn đã có sẵn dao tỉa mày/clip cũ chỉ cần gắn link Shop Kim Cát (kho Bình Dương) & bật Ủy quyền Ads:\n"
            "• Hoa hồng 22% (15% chuẩn + 7% Ads, cao hơn shop lớn!) + giá dễ chốt 17K-32K + Freeship.\n"
            "• Nhắn Zalo 0789.350.721 gửi @ID để nhận ưu tiên 22% HH & hỗ trợ quỹ GMV Max đẩy view ngay nha ❤️"
        ),
    },
    {
        "pid": "1738679748299097486",
        "sku": "dishcloth_zero_vn",
        "name_zh": "银丝洗碗布 (15%+7%零寄样)",
        "plan_prefix": "B_NoSamp15_7_KhanBac",
        "std_comm": 15,
        "ads_comm": 7,
        "keywords": ["khăn lưới rửa bát", "miếng rửa chén", "đồ dùng nhà bếp"],
        "msg_vi": (
            "Chào bạn! Thấy kênh bạn bán cực chạy đồ bếp & khăn lưới rửa chén!\n"
            "Bạn đã có sẵn hàng/clip cũ chỉ cần gắn link Shop Kim Cát (kho Bình Dương) & bật Ủy quyền Ads:\n"
            "• Hoa hồng 22% (15% chuẩn + 7% Ads) + giá dễ chốt 19K/10 miếng, 34K/20 miếng + Freeship.\n"
            "• Nhắn Zalo 0789.350.721 gửi @ID để nhận ưu tiên 22% HH & bơm ngân sách GMV Max đẩy đơn ngay nha ❤️"
        ),
    },
    {
        "pid": "1739227277968115086",
        "sku": "nano_hair_remover_vn",
        "name_zh": "#N8 纳米玻璃脱毛器 (15%+7%零寄样)",
        "plan_prefix": "B_NoSamp15_7_Nano",
        "std_comm": 15,
        "ads_comm": 7,
        "keywords": ["đá tẩy lông", "tẩy lông nano", "triệt lông tay chân"],
        "msg_vi": (
            "Chào bạn! Thấy kênh bạn review làm đẹp & chăm sóc body rất xịn!\n"
            "Bạn có sẵn Đá Tẩy Lông Nano/tư liệu quay sẵn mời gắn ngay link Shop Kim Cát (kho Bình Dương):\n"
            "• Hoa hồng 22% (15% chuẩn + 7% Ads) + giá sale 50% + Freeship siêu dễ chốt.\n"
            "• Nhắn Zalo 0789.350.721 gửi @ID để nhận ưu tiên 22% HH & hỗ trợ quỹ Ads đẩy clip ngay nhé ❤️"
        ),
    },
    {
        "pid": "1739046694427854222",
        "sku": "volume_magic_comb_vn",
        "name_zh": "#06 透灰双层高颅顶魔力梳 (15%+7%零寄样)",
        "plan_prefix": "B_NoSamp15_7_Luoc",
        "std_comm": 15,
        "ads_comm": 7,
        "keywords": ["lược tạo phồng", "lược gỡ rối", "chăm sóc tóc", "tạo kiểu tóc"],
        "msg_vi": (
            "Chào bạn! Thấy kênh bạn làm clip tóc đẹp & lược tạo phồng cực hút view!\n"
            "Bạn có sẵn lược/tư liệu tóc mời gắn ngay link Shop Kim Cát (kho Bình Dương) & bật Ủy quyền Ads:\n"
            "• Hoa hồng 22% (15% chuẩn + 7% Ads) + giá sale 50% chỉ 44K/cây, 70K/2 cây + Freeship.\n"
            "• Nhắn Zalo 0789.350.721 gửi @ID để nhận ưu tiên 22% HH & bơm ngân sách Ads đẩy clip ngay nhé ❤️"
        ),
    },
    {
        "pid": "1738967422904927630",
        "sku": "oval_face_sponge_vn",
        "name_zh": "椭圆带手带洗脸扑 (15%+7%零寄样)",
        "plan_prefix": "B_NoSamp15_7_MutMat",
        "std_comm": 15,
        "ads_comm": 7,
        "keywords": ["bọt biển rửa mặt", "mút rửa mặt", "skincare", "chăm sóc da"],
        "msg_vi": (
            "Chào bạn! Thấy kênh bạn làm clip skincare/rửa mặt rất cuốn!\n"
            "Bạn đã có sẵn mút rửa mặt/clip skincare chỉ cần gắn link Shop Kim Cát (kho Bình Dương) & bật Ủy quyền Ads:\n"
            "• Hoa hồng 22% (15% chuẩn + 7% Ads) + giá dễ chốt 17K-39K + Freeship.\n"
            "• Nhắn Zalo 0789.350.721 gửi @ID để nhận ưu tiên 22% HH & hỗ trợ ngân sách GMV Max đẩy view ngay nha ❤️"
        ),
    },
    {
        "pid": "1738967337902704014",
        "sku": "laptop_stand_mini_vn",
        "name_zh": "7mm迷你折叠笔记本支架 (15%+7%零寄样)",
        "plan_prefix": "B_NoSamp15_7_Laptop",
        "std_comm": 15,
        "ads_comm": 7,
        "keywords": ["giá đỡ laptop", "phụ kiện máy tính", "góc làm việc", "setup bàn học"],
        "msg_vi": (
            "Chào bạn! Thấy kênh bạn làm clip setup bàn làm việc/công nghệ cực nét!\n"
            "Mời bạn gắn ngay link Giá Đỡ Laptop Mini 7mm Shop Kim Cát (kho Bình Dương) & bật Ủy quyền Ads:\n"
            "• Hoa hồng 22% (15% chuẩn + 7% Ads) + giá 37K-59K dễ ra đơn + Freeship.\n"
            "• Nhắn Zalo 0789.350.721 gửi @ID để nhận ưu tiên 22% HH & bơm ngân sách Ads đẩy clip ngay nhé ❤️"
        ),
    },
]


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def _load_state() -> dict[str, Any]:
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"cursor": 0, "total_sent": 0, "history": []}


def _save_state(st: dict[str, Any]) -> None:
    st["updated_at_vn"] = _now_vn()
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


B_UNLIMITED_LEVELS: list[str] = ["0 级", "1 级", "2 级", "3 级", "4 级"]


def run_wave(max_batches: int = 2, batch_size: int = 50, cdp_port: int = 9223, force: bool = False) -> dict[str, Any]:
    t0 = time.time()
    st = _load_state()
    cd_until = float(st.get("captcha_cooldown_until_ts") or 0.0)
    if (not force) and cd_until > time.time():
        rem_min = int((cd_until - time.time()) // 60) + 1
        out = {"ts_vn": _now_vn(), "sent_this_wave": 0, "skipped_cooldown": True, "cooldown_remaining_min": rem_min}
        print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
        return out
    cursor = int(st.get("cursor") or 0)
    ledger = wf3._load_ledger()
    results: list[dict[str, Any]] = []
    captcha_hit = False

    with acquire_cdp_lock("WF3H_B_NOSAMPLE_15_7", wait_timeout_s=240, port=cdp_port):
        ensure_cdp_browser(port=cdp_port, sync_from_port=9222)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=15000)
            ctx = br.contexts[0]
            page = ctx.new_page()
            page.set_viewport_size({"width": 1600, "height": 1000})
            try:
                for step in range(max_batches):
                    cfg = B_NOSAMPLE_SKUS[(cursor + step) % len(B_NOSAMPLE_SKUS)]
                    kw = cfg["keywords"][((cursor + step) // len(B_NOSAMPLE_SKUS)) % len(cfg["keywords"])]
                    pid = cfg["pid"]
                    bp = ledger.setdefault("by_product", {})
                    pr = bp.setdefault(pid, {"total_invited": 0, "invited_handles": []})
                    known_handles = set(pr.get("invited_handles") or [])

                    if step > 0:
                        human_pause(3.0, 5.5, page=page)
                    print(f"\n>>> [WF3H B店零寄样15%+7%] {cfg['name_zh']} | kw='{kw}' | 0-4级无限额...", flush=True)
                    ready_info = goto_and_wait_ready(
                        page,
                        wf3c.FIND_CREATORS_URL,
                        ready_text_any=("查找达人", "达人", "Creator", "批量邀请"),
                        min_text_len=80,
                        nav_timeout_ms=45000,
                        ready_timeout_ms=30000,
                        settle_ms=1800,
                        retries=1,
                        workflow="wf3h_b_nosample_daily_wave",
                        step="find_creators_load",
                    )
                    if ready_info.get("captcha") or has_captcha(page):
                        captcha_hit = True
                        results.append({"sku": cfg["sku"], "error": "CAPTCHA触发，已立即停手保护账号"})
                        break
                    if not ready_info.get("ready"):
                        results.append({"sku": cfg["sku"], "error": f"网页未加载完成({ready_info.get('reason')})，已跳过防误操作"})
                        continue
                    if "login" in page.url.lower():
                        results.append({"sku": cfg["sku"], "error": "B店 9223 登录失效"})
                        break

                    wf3._apply_filters(
                        page,
                        categories=[],
                        levels=B_UNLIMITED_LEVELS,
                        video_only=False,
                        sort_by="相关性",
                        search_keyword=kw,
                    )
                    picked, _ = wf3._select_fresh_creators(page, need=batch_size, known_handles=known_handles, check_quota=True)
                    if not picked:
                        results.append({"sku": cfg["sku"], "keyword": kw, "sent": False, "note": "no_fresh_creators"})
                        continue

                    wf3._dismiss_right_rail(page)
                    batch_btn = page.locator("button:has-text('批量邀请'), button:has-text('Batch invite')").first
                    batch_btn.wait_for(state="visible", timeout=8000)
                    if batch_btn.is_disabled():
                        results.append({"sku": cfg["sku"], "keyword": kw, "sent": False, "note": "batch_btn_disabled_quota"})
                        continue
                    batch_btn.scroll_into_view_if_needed()
                    try:
                        batch_btn.click(timeout=5000)
                    except Exception:
                        batch_btn.evaluate("el => el.click()")
                    page.wait_for_timeout(1800)
                    # Strictly target the REAL invite dialog (must contain 邀请/Invite text — NEVER match unrelated 查看详情 banners!)
                    dlg_info = page.evaluate(
                        """() => {
                            const dialogs = Array.from(document.querySelectorAll('[role="dialog"], .arco-modal, .arco-modal-wrapper'))
                                .filter(d => {
                                    const r = d.getBoundingClientRect();
                                    const st = getComputedStyle(d);
                                    const t = (d.innerText || '');
                                    return r.width > 200 && r.height > 120 && st.display !== 'none' && st.visibility !== 'hidden'
                                        && (/创建新邀请|目标邀请|定向邀请|Create new invitation|target invitation|批量邀请|Batch invite/i.test(t));
                                });
                            const dlg = dialogs.length ? dialogs[dialogs.length - 1] : null;
                            if (!dlg) return {found: false, tab: '', btn: '', url: location.href};
                            let tabClicked = '';
                            const createLabels = ['创建新邀请', 'Create new invitation', '创建新定向邀请', 'New invitation'];
                            for (const el of dlg.querySelectorAll('div, span, label, button, p')) {
                                const t = (el.innerText || '').trim();
                                if (createLabels.includes(t)) {
                                    el.click();
                                    tabClicked = t;
                                    break;
                                }
                            }
                            return {found: true, tab: tabClicked, text: (dlg.innerText || '').slice(0, 300), url: location.href};
                        }"""
                    )
                    page.wait_for_timeout(900)
                    dlg_clicked = ""
                    if dlg_info.get("found"):
                        dlg_clicked = page.evaluate(
                            """() => {
                                const dialogs = Array.from(document.querySelectorAll('[role="dialog"], .arco-modal, .arco-modal-wrapper'))
                                    .filter(d => {
                                        const r = d.getBoundingClientRect();
                                        const st = getComputedStyle(d);
                                        const t = (d.innerText || '');
                                        return r.width > 200 && r.height > 120 && st.display !== 'none' && st.visibility !== 'hidden'
                                            && (/创建新邀请|目标邀请|定向邀请|Create new invitation|target invitation|批量邀请|Batch invite/i.test(t));
                                    });
                                const dlg = dialogs.length ? dialogs[dialogs.length - 1] : null;
                                if (!dlg) return '';
                                const confirmLabels = ['邀请', 'Invite', '确定', 'Confirm', '下一步', 'Next', '继续', 'Continue'];
                                const btns = Array.from(dlg.querySelectorAll('button')).filter(b => !b.disabled && b.getBoundingClientRect().width > 20);
                                for (const lbl of confirmLabels) {
                                    const hit = btns.find(b => (b.innerText || '').trim() === lbl);
                                    if (hit) { hit.click(); return lbl; }
                                }
                                return 'NONE:' + btns.map(b => (b.innerText || '').trim()).join('|');
                            }"""
                        )
                    print(f"  ✓ 批量邀请弹窗：found={dlg_info.get('found')} tab='{dlg_info.get('tab')}' btn='{dlg_clicked}' url={page.url[:80]}", flush=True)
                    page.wait_for_url("**/target-invitation/create**", timeout=35000)
                    form_ready = wait_page_ready(
                        page,
                        ready_selector="input[placeholder*='邀请名称'], input[placeholder*='请输入名称'], input[placeholder*='invitation name'], input[placeholder*='Enter name']",
                        min_text_len=60,
                        timeout_ms=25000,
                        settle_ms=1500,
                        workflow="wf3h_b_nosample_daily_wave",
                        step="target_invite_form_load",
                    )
                    if form_ready.get("captcha") or has_captcha(page):
                        captcha_hit = True
                        results.append({"sku": cfg["sku"], "error": "邀请表单触发CAPTCHA，已立即停手"})
                        break
                    if not form_ready.get("ready"):
                        results.append({"sku": cfg["sku"], "error": "邀请表单未加载完成，已跳过"})
                        continue
                    wf3._dismiss_right_rail(page)

                    plan_name = f"{cfg['plan_prefix']}_{datetime.now(VN_TZ).strftime('%m%d%H')}"[:30]
                    name_inp = page.locator("input[placeholder*='邀请名称'], input[placeholder*='请输入名称'], input[placeholder*='invitation name'], input[placeholder*='Enter name']").first
                    name_inp.wait_for(state="visible", timeout=15000)
                    name_inp.fill(plan_name)
                    wf3._pick_expiry_min_30d(page)
                    # Override Seller Center default Zalo field with live PC 9225 Zalo (0789.350.721 -> 789350721)
                    try:
                        zalo_inp = page.locator("input[placeholder='输入Zalo 账号'], input[placeholder*='Zalo']").first
                        if zalo_inp.count() > 0:
                            zalo_inp.click(force=True)
                            page.keyboard.press("Control+A")
                            page.keyboard.press("Backspace")
                            zalo_inp.fill("789350721")
                            zalo_inp.press("Tab")
                    except Exception:
                        pass
                    msg_box = page.locator("textarea").first
                    if msg_box.count() > 0:
                        msg_box.fill(cfg["msg_vi"])
                    wf3._select_short_video_format(page)
                    comm_res = wf3c._add_product_with_std_and_ads_comm(page, pid, cfg["std_comm"], cfg["ads_comm"])
                    fs_off = wf3c._set_free_sample_off(page)
                    assert fs_off, "L0 SAFETY ABORT: Failed to verify 提供免费样品 == OFF on B店!"

                    send_btn = page.locator("button").filter(
                        has_text=re.compile(r"^\s*(发送|发送邀请|Send|Send invitation|提交|Submit)\s*$", re.I)
                    ).last
                    send_btn.scroll_into_view_if_needed(timeout=12000)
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

                    # Check if TikTok popped a puzzle slider CAPTCHA right upon clicking 发送!
                    if has_captcha(page):
                        captcha_hit = True
                        results.append({
                            "sku": cfg["sku"],
                            "pid": pid,
                            "keyword": kw,
                            "plan_name": plan_name,
                            "sent": False,
                            "error": "点击发送后触发TikTok拼图滑块，已立即停手并进入3h冷静保护（请老板在9223顺手滑一次）",
                        })
                        break

                    overlap_removed = 0
                    if (
                        page.get_by_text("从此邀请中移除达人", exact=False).count() > 0
                        or page.get_by_text("解决这些重叠问题", exact=False).count() > 0
                        or page.get_by_text("Remove creators from this invitation", exact=False).count() > 0
                    ):
                        try:
                            ov_txt = page.evaluate("() => (document.body.innerText || '')")
                            m_ov = re.search(r"已邀请\s*(\d+)\s*位达人合作|(\d+)\s+creators?\s+already", ov_txt, re.I)
                            if m_ov:
                                overlap_removed = int(m_ov.group(1) or m_ov.group(2))
                        except Exception:
                            pass
                        page.evaluate(
                            """() => {
                                for (const el of document.querySelectorAll('label, div, span')) {
                                    const t = (el.innerText || '').trim();
                                    if ((t.startsWith('从此邀请中移除达人') || t.startsWith('Remove creators from this invitation')) && t.length < 55) {
                                        (el.querySelector('input[type="radio"]') || el.closest('label') || el).click();
                                        break;
                                    }
                                }
                            }"""
                        )
                        page.wait_for_timeout(600)
                        go_btn = page.locator("button:has-text('去解决'), button:has-text('Resolve')").last
                        if go_btn.count() > 0:
                            go_btn.evaluate("el => el.click()")
                            page.wait_for_timeout(1200)
                            rm_btn = page.locator("button").filter(has_text=re.compile(r"^(移除|Remove)$")).last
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
                            or (resp_data.get("data") or {}).get("id")
                            or ""
                        )
                    sent_ok = bool(inv_id) or ("/target-invitation/create" not in (page.url or ""))
                    sent_cnt = max(0, len(picked) - overlap_removed) if sent_ok else 0
                    form_err = ""
                    if not sent_ok:
                        try:
                            form_err = page.evaluate(
                                """() => Array.from(document.querySelectorAll('[class*="error"], [role="alert"], .arco-form-message')).map(e => (e.innerText||'').trim()).filter(Boolean).slice(0,5).join(' | ')"""
                            )[:220]
                            page.screenshot(path=str(ROOT / "config/_wf3h_debug.png"), timeout=5000)
                        except Exception:
                            pass

                    rec = {
                        "sku": cfg["sku"],
                        "pid": pid,
                        "keyword": kw,
                        "plan_name": plan_name,
                        "sent": sent_ok,
                        "sent_cnt": sent_cnt,
                        "overlap_removed": overlap_removed,
                        "invitation_id": inv_id,
                        "free_sample": False,
                        "std_comm": cfg["std_comm"],
                        "ads_comm": cfg["ads_comm"],
                        "comm_verified": comm_res,
                        "form_err": form_err,
                        "resp_code": resp_data.get("code") if isinstance(resp_data, dict) else None,
                    }
                    results.append(rec)
                    if sent_ok:
                        known_handles.update(picked)
                        pr["invited_handles"] = sorted(known_handles)
                        pr["total_invited"] = int(pr.get("total_invited") or 0) + sent_cnt
                        ledger["total_invited"] = int(ledger.get("total_invited") or 0) + sent_cnt
                        ledger.setdefault("batches", []).append({
                            "batch": plan_name,
                            "invitation_id": inv_id,
                            "product_id": pid,
                            "product_name": cfg["name_zh"],
                            "category_stage": f"WF3H_B零寄样15+7:{kw}",
                            "count": sent_cnt,
                            "overlap_removed": overlap_removed,
                            "commission_pct": cfg["std_comm"],
                            "shop_ads_commission_pct": cfg["ads_comm"],
                            "free_sample": False,
                            "sent_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                        })
                        wf3._save_ledger(ledger)
                        st["total_sent"] = int(st.get("total_sent") or 0) + sent_cnt
            finally:
                try:
                    page.close()
                except Exception:
                    pass

    if captcha_hit:
        st["captcha_cooldown_until_ts"] = round(time.time() + 3 * 3600, 1)
        st["captcha_cooldown_note"] = f"触发滑块于 {_now_vn()}，已自动冷静 3 小时保护 9223 账号"
    else:
        st.pop("captcha_cooldown_until_ts", None)
    st["cursor"] = (cursor + max_batches) % (len(B_NOSAMPLE_SKUS) * 3)
    st["history"] = (st.get("history") or [])[-20:] + [{"ts_vn": _now_vn(), "batches": results}]
    _save_state(st)

    tot_now = sum(int(r.get("sent_cnt") or 0) for r in results if r.get("sent"))
    if rsi:
        rsi.record_run("wf3h_b_nosample_15_7", True, time.time() - t0, summary=f"sent={tot_now} batches={len(results)}")
    print(json.dumps({"ts_vn": _now_vn(), "sent_this_wave": tot_now, "results": results}, ensure_ascii=False, indent=2), flush=True)
    return {"sent_this_wave": tot_now, "results": results}


def main() -> int:
    ap = argparse.ArgumentParser(description="WF3H B店 Zero-Sample 15%+7% Ads Competitor-Creator Daily Wave (700-800/day)")
    ap.add_argument("--max-batches", type=int, default=2)
    ap.add_argument("--batch-size", type=int, default=50)
    ap.add_argument("--cdp-port", type=int, default=9223)
    args = ap.parse_args()
    run_wave(max_batches=args.max_batches, batch_size=args.batch_size, cdp_port=args.cdp_port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
