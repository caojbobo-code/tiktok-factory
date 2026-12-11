#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WF6E — Proven-Converting VIP Creator Cross-SKU Targeted Invitation (Gió Mát Pillar 3).

Pulls all unique already-converting VIP creators (`paid_orders >= 1`) from
`config/creator_boost_whitelist.json` (+ `quyengiadung2000`) and creates ONE
consolidated VIP Cross-SKU Targeted Invitation (`15%` comm, `+35d`, Short Video,
Free Sample ON exclusively for these proven converters!) across ALL 5 live
Kim Cát Tâm Điện products (including new Magic Eraser V4, Face Sponge, Laptop Stand).
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import time
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser
import wf3_auto_affiliate_outreach as wf3

OUT = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\79917fde-25ef-4bfe-b842-a1bf75f9e863\scratch")
WL_PATH = ROOT / "config" / "creator_boost_whitelist.json"
VIP_LEDGER = ROOT / "config" / "vip_creators.json"
TARGET_CREATE_URL = "https://affiliate.tiktok.com/affiliate/collaboration/target-invitation/create?shop_region=VN&shop_id=7494953502464379278"

ALL5_PIDS = [
    "1738679748299097486",  # 洗碗布
    "1738703397814371726",  # 修眉刀
    "1738967422904927630",  # 洗脸扑
    "1738967337902704014",  # 笔记本支架
    "1739046218178463118",  # 魔力擦 V4
]

VIP_CROSS_MSG = (
    "Chào bạn VIP của Shop Kim Cát Tâm Điện (kho tổng Bình Dương) ạ ❤️\n"
    "Cảm ơn video siêu xịn đã ra đơn thật của kênh! Shop vừa kích hoạt gói Voucher Xtra Freeship 50K toàn sàn + mở riêng quyền lợi VIP cho kênh:\n"
    "• Hoa hồng cao 15% + Tặng MẪU MIỄN PHÍ 24h cho cả 5 mã chủ lực (Khăn lưới bạc dày dặn, Dao tỉa lông mày 2 đầu, Bọt biển rửa mặt oval, Giá đỡ laptop 7mm, Mút tẩy cặn kính phòng tắm mới về).\n"
    "• Shop bơm thẳng ngân sách GMV Max 300K-500K₫/ngày vào clip mới của kênh để nhân đôi đơn & hoa hồng tháng 12 này!\n"
    "Bấm nhận mẫu chéo các mã mới để lên thêm clip bùng nổ doanh số cùng Shop nhé!"
)


def load_vip_handles() -> list[str]:
    handles: list[str] = []
    if WL_PATH.exists():
        d = json.loads(WL_PATH.read_text(encoding="utf-8"))
        wl = sorted(
            d.get("ready_whitelist", []),
            key=lambda x: (-int(x.get("paid_orders") or 0), -float(x.get("boost_score") or 0)),
        )
        for row in wl:
            h = str(row.get("creator_handle") or "").strip().lstrip("@")
            if int(row.get("paid_orders") or 0) >= 1 and h and h not in handles:
                handles.append(h)
    if "quyengiadung2000" not in handles:
        handles.append("quyengiadung2000")
    return handles


def run_vip_cross_invite(cdp_port: int = 9222, commission_pct: int = 15) -> dict:
    handles = load_vip_handles()
    plan_name = f"VIP_Cross5SKU_{time.strftime('%m%d_%H%M')}"
    res = {
        "plan_name": plan_name,
        "target_handles": handles,
        "added_handles": [],
        "added_products": [],
        "commission_pct": commission_pct,
        "invitation_id": "",
        "sent": False,
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    print(f"=== 🌟 WF6E VIP 出单达人全店5品交叉定向邀约 | VIP数={len(handles)} | 佣金={commission_pct}% ===", flush=True)
    with acquire_cdp_lock("wf6e_vip_cross_invite", wait_timeout_s=180, port=cdp_port):
        if cdp_port == 9222:
            ensure_cdp_browser(port=9222, sync_from_port=9223)
        with sync_playwright() as p:
            b = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}")
            ctx = b.contexts[0]
            pg = ctx.new_page()
            try:
                pg.set_viewport_size({"width": 1440, "height": 920})
                pg.goto(TARGET_CREATE_URL, wait_until="domcontentloaded", timeout=30000)
                pg.wait_for_timeout(5500)
                wf3._dismiss_right_rail(pg)

                # 1. Fill invitation name, expiry >= 35d, message, short-video format
                name_inp = pg.locator("input[placeholder*='邀请名称'], input[placeholder*='请输入名称']").first
                name_inp.wait_for(state="visible", timeout=15000)
                name_inp.fill(plan_name)
                res["expiry"] = wf3._pick_expiry_min_30d(pg)
                msg_box = pg.locator("textarea").first
                if msg_box.count() > 0:
                    msg_box.fill(VIP_CROSS_MSG)
                res["format"] = wf3._select_short_video_format(pg)

                # 2. Add ALL 5 core products in ONE single drawer open + fill 15% comm
                add_prod_btn = pg.locator("button:has-text('添加商品')").first
                if not add_prod_btn.is_visible():
                    sec_hdr = pg.get_by_text("选择商品", exact=True).first
                    if sec_hdr.count() > 0:
                        sec_hdr.scroll_into_view_if_needed()
                        sec_hdr.click(force=True)
                        pg.wait_for_timeout(1000)
                add_prod_btn.wait_for(state="visible", timeout=12000)
                add_prod_btn.click(force=True)
                pg.wait_for_timeout(2000)
                for pid in ALL5_PIDS:
                    row = pg.locator(f"tr:has-text('{pid}')").first
                    if row.count() > 0:
                        try:
                            row.scroll_into_view_if_needed(timeout=3000)
                            pg.wait_for_timeout(200)
                        except Exception:
                            pass
                        cb = row.locator("input[type='checkbox']").first
                        if cb.count() > 0 and not cb.is_checked():
                            lbl = row.locator("label").first
                            if lbl.count() > 0:
                                lbl.click(force=True)
                            else:
                                cb.check(force=True)
                            pg.wait_for_timeout(300)
                        res["added_products"].append(pid)
                        print(f"  ✓ 勾选商品 ID: {pid}", flush=True)
                pg.wait_for_timeout(600)
                # Click bottom-right teal 添加 button in drawer via JS
                pg.evaluate("""() => {
                    const btns = Array.from(document.querySelectorAll('button')).filter(b => (b.innerText||'').trim() === '添加' && !b.disabled);
                    if (btns.length) btns[btns.length - 1].click();
                }""")
                pg.wait_for_timeout(2200)
                # Fill 15% commission into all visible commission inputs
                comm_inputs = pg.locator("table input:not([type='checkbox']):not([type='radio']):not([type='search']), input[placeholder*='佣金'], input[placeholder*='80'], input[placeholder*='1.00']")
                filled = 0
                for i in range(comm_inputs.count()):
                    inp = comm_inputs.nth(i)
                    try:
                        if not inp.is_visible():
                            continue
                        ph = (inp.get_attribute("placeholder") or "").lower()
                        if any(bad in ph for bad in ("搜索", "名称", "日期", "zalo", "phone", "email", "whats")):
                            continue
                        inp.click(force=True)
                        inp.fill(str(commission_pct))
                        inp.press("Tab")
                        filled += 1
                    except Exception:
                        continue
                print(f"  ✓ 5品批量设置佣金 {commission_pct}%（填入 {filled} 处）", flush=True)

                # Ensure 免费样品 toggle is ON for this exclusive VIP converting-creator plan
                try:
                    sws = pg.locator("button[role='switch']")
                    for i in range(sws.count()):
                        sw = sws.nth(i)
                        ptxt = ""
                        try:
                            ptxt = sw.locator("xpath=ancestor::div[2]").inner_text()
                        except Exception:
                            pass
                        if "免费样品" in ptxt and sw.get_attribute("aria-checked") != "true":
                            sw.click(force=True)
                            pg.wait_for_timeout(500)
                            print("  ✓ VIP 定向计划已开启免费样品", flush=True)
                except Exception:
                    pass

                # 3. Always expand "4 选择达人" accordion card first, scroll to bottom, then add all 11 VIP handles!
                sec4 = pg.get_by_text("选择达人", exact=True).last
                sec4.scroll_into_view_if_needed()
                sec4.click(force=True)
                pg.wait_for_timeout(1500)
                pg.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
                pg.wait_for_timeout(1000)
                pg.screenshot(path=str(OUT / "wf6e_step4_expanded.png"))

                # Click "添加达人" / "查找达人" button inside section 4 if present
                add_c = pg.locator("button:has-text('添加达人'), button:has-text('查找达人'), button:has-text('选择达人')").last
                if add_c.count() > 0 and add_c.is_visible():
                    add_c.click(force=True)
                    pg.wait_for_timeout(1800)
                    pg.screenshot(path=str(OUT / "wf6e_add_creator_drawer.png"))

                # Find the visible creator search input (in section 4 or opened drawer)
                s_inp = pg.evaluate("""() => {
                    const inps = Array.from(document.querySelectorAll('input, textarea')).filter(el => {
                        const r = el.getBoundingClientRect();
                        const ph = (el.placeholder || '');
                        return r.width > 120 && r.height > 20 && r.top > 120 && (ph.includes('达人') || ph.includes('用户名') || ph.includes('名称') || ph.includes('搜索') || ph.includes('账号') || ph.includes('输入'));
                    });
                    if (!inps.length) return '';
                    const el = inps[inps.length - 1];
                    el.setAttribute('data-wf6e-cinp', '1');
                    return el.tagName + ':' + (el.placeholder || '');
                }""")
                print(f"  [Creator Input] {s_inp!r}", flush=True)
                if s_inp:
                    cinp = pg.locator("[data-wf6e-cinp='1']").first
                    if s_inp.startswith("TEXTAREA"):
                        # Batch paste handles!
                        cinp.click(force=True)
                        cinp.fill("\n".join(handles))
                        pg.wait_for_timeout(1000)
                        res["added_handles"] = list(handles)
                    else:
                        for h in handles:
                            try:
                                cinp.click(force=True)
                                pg.keyboard.press("Control+A")
                                pg.keyboard.press("Backspace")
                                cinp.fill(h)
                                cinp.press("Enter")
                                pg.wait_for_timeout(2000)
                                opt = pg.locator(f"[role='option']:has-text('{h}'), li:has-text('{h}'), tr:has-text('{h}'), [class*='creator']:has-text('{h}')").first
                                if opt.count() > 0 and opt.is_visible():
                                    cb = opt.locator("input[type='checkbox']").first
                                    if cb.count() > 0:
                                        if not cb.is_checked():
                                            lbl = opt.locator("label").first
                                            (lbl if lbl.count() > 0 else cb).click(force=True)
                                    else:
                                        opt.click(force=True)
                                    res["added_handles"].append(h)
                                    print(f"  ✓ VIP 达人已添加: @{h}", flush=True)
                                else:
                                    print(f"  [skip] @{h} 未检索到匹配项", flush=True)
                            except Exception as exc:
                                print(f"  [WARN @{h}] {exc}", flush=True)
                    # Click confirm button in creator drawer if open
                    pg.evaluate("""() => {
                        const btns = Array.from(document.querySelectorAll('button')).filter(b => {
                            const t = (b.innerText || '').trim();
                            const r = b.getBoundingClientRect();
                            return (t === '添加' || t === '确定' || t === '确认' || t === '导入') && !b.disabled && r.width > 35 && r.height > 20;
                        });
                        if (btns.length) btns[btns.length - 1].click();
                    }""")
                    pg.wait_for_timeout(1800)

                pg.screenshot(path=str(OUT / "wf6e_pre_send.png"))

                # 4. Send invitation if at least 1 creator and 1 product added
                if res["added_handles"] and res["added_products"]:
                    send_btn = pg.get_by_role("button", name="发送", exact=True).last
                    resp_data = None
                    try:
                        with pg.expect_response(
                            lambda r: ("invitation_group/create" in r.url or "target_collaboration" in r.url) and r.request.method == "POST",
                            timeout=20000,
                        ) as ri:
                            send_btn.evaluate("el => el.click()")
                        resp_data = ri.value.json()
                    except Exception:
                        pg.wait_for_timeout(3000)

                    # Handle overlap dialog safely (choose Option B: skip overlapped product/creator so 0 old plans overwritten!)
                    if pg.locator("text=解决重叠问题").count() > 0:
                        pg.screenshot(path=str(OUT / "wf6e_overlap.png"))
                        # Choose "不邀请重叠" / "跳过" (last radio option) so existing invitations are preserved!
                        opt_skip = pg.locator("label").filter(has_text="不邀请").first
                        if opt_skip.count() == 0:
                            opt_skip = pg.locator("label").filter(has_text="跳过").first
                        if opt_skip.count() == 0:
                            opt_skip = pg.locator("label").last
                        opt_skip.evaluate("el => el.click()")
                        go_btn = pg.locator("button:has-text('去解决'), button:has-text('确认'), button:has-text('确定')").last
                        if go_btn.count() > 0:
                            go_btn.evaluate("el => el.click()")
                            pg.wait_for_timeout(2500)
                        if "target-invitation/create" in (pg.url or ""):
                            try:
                                with pg.expect_response(
                                    lambda r: ("invitation_group/create" in r.url or "target_collaboration" in r.url) and r.request.method == "POST",
                                    timeout=20000,
                                ) as ri2:
                                    send_btn.evaluate("el => el.click()")
                                resp_data = ri2.value.json()
                            except Exception:
                                pg.wait_for_timeout(3000)

                    pg.wait_for_timeout(3000)
                    pg.screenshot(path=str(OUT / "wf6e_post_send.png"))
                    inv_id = ""
                    if isinstance(resp_data, dict):
                        inv_id = str(
                            ((resp_data.get("data") or {}).get("invitation") or {}).get("id")
                            or (resp_data.get("data") or {}).get("invitation_group_id")
                            or ""
                        )
                    res["invitation_id"] = inv_id or ("nav_confirmed" if "target-invitation/create" not in (pg.url or "") else "")
                    res["sent"] = bool(res["invitation_id"])
            finally:
                try:
                    pg.close()
                except Exception:
                    pass

    ledger = {"vips": []}
    if VIP_LEDGER.exists():
        try:
            ledger = json.loads(VIP_LEDGER.read_text(encoding="utf-8"))
        except Exception:
            pass
    ledger.setdefault("vips", []).append(res)
    VIP_LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
    return res


if __name__ == "__main__":
    run_vip_cross_invite()
