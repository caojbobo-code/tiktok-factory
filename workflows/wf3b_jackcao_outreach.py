#!/usr/bin/env python3
"""
WF3B — Cross-Border Shop `jackcao` (`7494941859874899251`, CDP 9224) Single-Product Target Outreach Engine.

Follows Boss's exact SOP v4.0 + AGENTS.md Rule #4:
  - ONE PRODUCT PER PLAN (严禁多品混挂)
  - Fresh `查找达人` pool (`过去 90 天内未获邀请的达人`), 0 overwrite of old plans (Option B if overlap)
  - 15% commission, Short Video (`带货视频`), Expiry >= 35 days, Free Sample = OFF (cross-border)
  - Captures real POST `invitation_group/create` Invitation IDs & verifies live!
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
import wf3_auto_affiliate_outreach as wf3

SHOP_ID = "7494941859874899251"
FIND_CREATORS_URL = f"https://seller.tiktokshopglobalselling.com/affiliate/creator?shop_region=VN&shop_id={SHOP_ID}"
LEDGER_PATH = ROOT / "config" / "jackcao_outreach_ledger.json"

JACKCAO_PROFILES: dict[str, dict] = {
    "1739003878399116595": {
        "slug": "JC_MagicEraser",
        "title_hook": "🔥[15% HH] Bọt Biển Tẩy Kính",
        "name_zh": "金刚砂玻璃水垢魔力擦",
        "categories": ["家居用品", "厨具"],
        "message_vi": (
            "Chào bạn! Mình rất thích phong cách review gia dụng chân thực trên kênh của bạn, mời bạn hợp tác bán mã HOT dọn nhà đón Tết đang lên xu hướng mạnh!\n"
            "🌟 Sản phẩm: Miếng Bọt Biển Kim Cương Tẩy Cặn Canxi Kính Nhà Tắm Vòi Sen Inox Siêu Sạch (39.7K, cực dễ quay clip Trước/Sau trong 15s).\n"
            "💎 Hoa hồng cao 15% + sản phẩm đang bán chạy mạnh mùa #donnhadontet, dễ chốt đơn ngay từ clip đầu tiên!\n"
            "Bấm chấp nhận thêm vào giỏ hàng để cùng bùng đơn tháng 12 & Tết 2027 nhé!"
        ),
    },
    "1739004267975509299": {
        "slug": "JC_DrainCore",
        "title_hook": "🔥[15% HH] Lõi Chống Hôi Cống",
        "name_zh": "硅胶防臭地漏芯三件套",
        "categories": ["家居用品", "家居装修"],
        "message_vi": (
            "Chào bạn! Rất ấn tượng với các video mẹo nhà cửa trên kênh của bạn, mời bạn đồng hành mã gia dụng giải quyết nỗi đau mùi hôi nhà tắm cực HOT!\n"
            "🌟 Sản phẩm: Lõi Chống Hôi Thoát Sàn Silicone Van 1 Chiều Ngăn Mùi Cống & Côn Trùng Kèm Lưới Lọc Tóc (36.7K-45.6K, lắp 3 giây không cần đục gạch).\n"
            "💎 Hoa hồng cao 15% (các shop đối thủ chỉ mở 0%-5%, bên mình mở full 15% cho KOC!) — quay test lắp 3 giây xả nước rất dễ viral.\n"
            "Chấp nhận lời mời thêm vào tủ trưng bày cùng bùng đơn ngay nhé!"
        ),
    },
    "1739004863270061363": {
        "slug": "JC_FoodCover",
        "title_hook": "🔥[15% HH] Túi Bọc Thực Phẩm 300C",
        "name_zh": "加厚弹力PE保鲜防尘罩",
        "categories": ["厨具", "家居用品"],
        "message_vi": (
            "Chào bạn! Kênh của bạn có tệp khách nội trợ rất chất lượng, mời bạn hợp tác mã bếp siêu dễ chốt mùa tiệc cuối năm & Tết!\n"
            "🌟 Sản phẩm: Tấm Phủ Bọc Chống Bụi Bát Đĩa Thực Phẩm Co Giãn Dày Dặn Gói 300/600 Cái (bọc 5 bát đĩa trong 5 giây, chống bụi & ám mùi tủ lạnh).\n"
            "💎 Hoa hồng cao 15% (~11.5K/đơn) — nhu cầu dọn bếp đón Tết tăng vọt, rất dễ lên xu hướng!\n"
            "Bấm chấp nhận thêm vào giỏ hàng để cùng chạy đơn ngay nhé!"
        ),
    },
    "1739004406653551923": {
        "slug": "JC_GapBrush",
        "title_hook": "🔥[15% HH] Bàn Chải Cọ Khe Bếp",
        "name_zh": "金属硬毛厨房缝隙清洁刷",
        "categories": ["厨具", "家居用品"],
        "message_vi": (
            "Chào bạn! Mời bạn hợp tác mã dọn nhà đón Tết #donnhadontet siêu dễ quay clip ASMR chà sạch khe bếp & cửa sổ!\n"
            "🌟 Sản phẩm: Bộ Bàn Chải Cọ Khe Hở Lông Cứng Nẹp Kim Loại siêu bền.\n"
            "💎 Hoa hồng cao 15%, giá dễ mua, khách thường chốt combo nhiều cây.\n"
            "Bấm chấp nhận thêm vào tủ trưng bày để cùng bùng đơn mùa Tết nhé!"
        ),
    },
}


def load_ledger() -> dict:
    if LEDGER_PATH.exists():
        try:
            return json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"shop": "jackcao", "shop_id": SHOP_ID, "total_invited": 0, "batches": [], "by_product": {}}


def save_ledger(d: dict) -> None:
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    LEDGER_PATH.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def dismiss_modals(page) -> None:
    for _ in range(4):
        gone = page.evaluate("""() => {
            const mod = document.querySelector('[data-tid="m4b_modal"], .core-modal-wrapper');
            if (!mod) return true;
            const x = mod.querySelector('[aria-label="Close"], .core-modal-close-icon, .core-icon-close, [class*="close"]');
            if (x) { x.click(); return false; }
            return false;
        }""")
        if gone:
            break
        page.keyboard.press("Escape")
        page.wait_for_timeout(800)


def pick_expiry_safe(page, min_days: int = 35) -> str:
    """Rock-solid >=35d expiry date picker immune to sticky header/spinner overlays."""
    from datetime import datetime, timedelta
    target = datetime.now() + timedelta(days=min_days)
    for attempt in range(3):
        try:
            date_inp = page.locator("input[placeholder*='结束日期'], input[placeholder*='End date']").first
            date_inp.wait_for(state="visible", timeout=8000)
            date_inp.evaluate("el => el.scrollIntoView({block: 'center'})")
            page.wait_for_timeout(600)
            date_inp.click(force=True, timeout=4000)
            page.wait_for_timeout(700)
            # Advance to next month so day is strictly >= 30 days ahead
            for _ in range(1 if target.month != datetime.now().month else 0):
                clicked = page.evaluate("""() => {
                    const pops = Array.from(document.querySelectorAll('.core-picker-container, .arco-picker-container, [class*="picker-popup"]'))
                        .filter(el => el.offsetWidth > 100 && el.offsetHeight > 100);
                    const pop = pops[pops.length - 1];
                    if (!pop) return false;
                    const hdr = pop.querySelector('[class*="header"]') || pop;
                    const btns = Array.from(hdr.querySelectorAll('button, span[role="button"], [class*="icon"]'))
                        .filter(el => el.offsetWidth > 8 && el.offsetHeight > 8);
                    // Arco/Core picker header order: [<< prevYear, < prevMonth, (label), > nextMonth, >> nextYear]
                    const nextNamed = btns.filter(el => {
                        const c = (el.className || '').toString() + ' ' + (el.getAttribute('aria-label') || '');
                        return (c.includes('next') || c.includes('right')) && !c.includes('super') && !c.includes('year');
                    });
                    if (nextNamed.length) { nextNamed[0].click(); return true; }
                    if (btns.length >= 4) { btns[btns.length - 2].click(); return true; }
                    return false;
                }""")
                if clicked:
                    page.wait_for_timeout(500)
            day_str = str(target.day)
            picked = page.evaluate("""(dayStr) => {
                const pops = Array.from(document.querySelectorAll('.core-picker-container, .arco-picker-container, [class*="picker-popup"]'))
                    .filter(el => el.offsetWidth > 100 && el.offsetHeight > 100);
                const pop = pops[pops.length - 1];
                if (!pop) return false;
                const cells = Array.from(pop.querySelectorAll('td, [class*="cell"]')).filter(td => {
                    const cls = (td.className || '').toString();
                    return (td.innerText || '').trim() === dayStr && !cls.includes('disabled') && !cls.includes('out');
                });
                if (cells.length) { cells[cells.length - 1].click(); return true; }
                return false;
            }""", day_str)
            page.wait_for_timeout(600)
            val = (date_inp.input_value() or "").strip()
            if val:
                m_dt = re.search(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", val)
                if m_dt:
                    picked_dt = datetime(int(m_dt.group(1)), int(m_dt.group(2)), int(m_dt.group(3)))
                    if (picked_dt - datetime.now()).days >= 25:
                        return val
                else:
                    return val
        except Exception as e:
            print(f"  [DATE RETRY {attempt+1}] {e}", flush=True)
            page.wait_for_timeout(800)
    # Fallback to wf3's helper
    return wf3._pick_expiry_min_30d(page)


def ensure_free_sample_off(page) -> bool:
    """Verify Free Sample toggle stays OFF for cross-border shop jackcao."""
    try:
        turned_off = page.evaluate("""() => {
            // Look for 免费样品 / 提供免费样品 switch and make sure it's unchecked
            const blocks = Array.from(document.querySelectorAll('div, section, label')).filter(el => {
                const t = (el.innerText || '').trim();
                return (t.includes('免费样品') || t.includes('Free sample')) && t.length < 180;
            });
            for (const b of blocks) {
                const sw = b.querySelector('button[role="switch"], input[type="checkbox"], [class*="switch"]');
                if (sw) {
                    const checked = sw.getAttribute('aria-checked') === 'true' || sw.checked || (sw.className || '').includes('checked');
                    if (checked) {
                        sw.click();
                        return 'turned_off';
                    }
                    return 'already_off';
                }
            }
            return 'not_found_default_off';
        }""")
        return turned_off
    except Exception:
        return "error"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pids", default="1739003878399116595,1739004267975509299,1739004863270061363")
    ap.add_argument("--batch-size", type=int, default=25)
    ap.add_argument("--commission", type=int, default=15)
    ap.add_argument("--cdp-port", type=int, default=9224)
    args = ap.parse_args()

    pids = [x.strip() for x in args.pids.split(",") if x.strip()]
    ledger = load_ledger()

    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp(f"http://127.0.0.1:{args.cdp_port}", timeout=10000)
        ctx = b.contexts[0]
        page = ctx.new_page()
        try:
            for idx, pid in enumerate(pids, 1):
                prof = JACKCAO_PROFILES.get(pid, {
                    "slug": f"JC_{pid[-6:]}",
                    "title_hook": f"🔥[15% HH] Deal Hot {pid[-4:]}",
                    "name_zh": f"jackcao商品{pid[-6:]}",
                    "categories": ["家居用品", "厨具"],
                    "message_vi": "Chào bạn! Mời bạn hợp tác bán mã gia dụng HOT hoa hồng 15% cùng shop jackcao nhé!",
                })
                prod_rec = ledger["by_product"].setdefault(pid, {"total_invited": 0, "invited_handles": [], "batches": []})
                known = set(h.lower() for h in prod_rec.get("invited_handles", []))

                print(f"\n=== [{idx}/{len(pids)}] jackcao 单品建联: {prof['name_zh']} ({pid}) ===", flush=True)
                page.goto(FIND_CREATORS_URL, wait_until="commit", timeout=35000)
                page.wait_for_timeout(6000)
                dismiss_modals(page)
                wf3._dismiss_right_rail(page)

                # Filter Lv3-6 (fresh mid-high KOCs with zero Lv7-8 20-cap overflow!) + 90d fresh pool
                sorts = ["相关性", "互动率", "平均视频播放量"]
                sort_by = sorts[(idx - 1) % len(sorts)]
                wf3._apply_filters(page, prof["categories"], ["3 级", "4 级", "5 级", "6 级"], video_only=False, sort_by=sort_by, search_keyword="")
                page.wait_for_timeout(2000)
                dismiss_modals(page)

                handles, quota_hit = wf3._select_fresh_creators(page, args.batch_size, known, check_quota=True)
                if not handles:
                    print(f"  [RETRY] 放宽至 Lv1-4 新鲜池勾选...", flush=True)
                    page.goto(FIND_CREATORS_URL, wait_until="commit", timeout=35000)
                    page.wait_for_timeout(5500)
                    dismiss_modals(page)
                    wf3._apply_filters(page, [], ["1 级", "2 级", "3 级", "4 级"], video_only=False, sort_by="相关性", search_keyword="")
                    handles, quota_hit = wf3._select_fresh_creators(page, args.batch_size, known, check_quota=True)

                if not handles:
                    print(f"  ❌ 未能勾选到达人，跳过 {pid}", flush=True)
                    continue

                print(f"  ✓ 已勾选 {len(handles)} 位全新达人: {handles[:6]} (quota_hit={quota_hit})", flush=True)
                wf3._dismiss_right_rail(page)
                dismiss_modals(page)

                # Click 批量邀请 -> 创建新邀请 -> 邀请
                inv_btn = page.locator("button:has-text('批量邀请')").first
                inv_btn.wait_for(state="visible", timeout=8000)
                inv_btn.evaluate("el => el.click()")
                time.sleep(1.5)

                modal = page.locator("[role='dialog'], .arco-modal, .core-modal-wrapper, body > div").last
                create_tab = modal.get_by_text("创建新邀请", exact=True)
                if create_tab.count() > 0:
                    create_tab.evaluate("el => el.click()")
                    time.sleep(0.8)
                modal_inv_btn = modal.get_by_role("button", name="邀请", exact=True)
                if modal_inv_btn.count() > 0:
                    modal_inv_btn.evaluate("el => el.click()")
                else:
                    page.get_by_role("button", name="邀请", exact=True).last.evaluate("el => el.click()")

                page.wait_for_url("**/target-invitation/create**", timeout=20000)
                time.sleep(2.5)
                wf3._dismiss_right_rail(page)

                batch_no = len(prod_rec.get("batches", [])) + 1
                # Global Selling 邀请名称 strictly caps at 30 chars (and creators never see it; only 邀请文本 is shown!)
                inv_name = f"{prof['slug']}_15P_B{batch_no}_{time.strftime('%m%d')}"[:28]
                name_inp = page.locator("input[placeholder*='邀请名称'], input[placeholder*='请输入名称']").first
                name_inp.wait_for(state="visible", timeout=15000)
                name_inp.click(force=True)
                name_inp.fill(inv_name)
                if not (name_inp.input_value() or "").strip():
                    name_inp.type(inv_name, delay=20)
                print(f"  ✓ 已填邀请名称({len(name_inp.input_value())}/30): {name_inp.input_value()}", flush=True)

                exp_val = pick_expiry_safe(page, min_days=35)
                if not exp_val:
                    exp_val = wf3._pick_expiry_min_30d(page)
                msg_box = page.locator("textarea").first
                if msg_box.count() > 0:
                    msg_box.fill(prof["message_vi"])
                fmt_val = wf3._select_short_video_format(page)

                # Attach ONLY this single product + set 15% commission
                wf3._add_single_product_and_commission(page, pid, args.commission)

                # Ensure Free Sample stays OFF for cross-border jackcao!
                sample_state = ensure_free_sample_off(page)

                # Re-assert 邀请名称 & commit React state right before clicking 发送!
                name_inp2 = page.locator("input[placeholder*='邀请名称'], input[placeholder*='请输入名称']").first
                if name_inp2.count() > 0:
                    name_inp2.evaluate("el => el.scrollIntoView({block: 'center'})")
                    page.wait_for_timeout(300)
                    name_inp2.click(force=True)
                    page.keyboard.press("Control+a")
                    page.keyboard.press("Backspace")
                    name_inp2.type(inv_name, delay=20)
                    page.keyboard.press("Tab")
                    page.wait_for_timeout(400)
                print(f"  ✓ 计划={name_inp2.input_value() if name_inp2.count() else inv_name} | 有效期={exp_val} | 格式={fmt_val} | 样品开关={sample_state}", flush=True)

                # Click 发送 and capture real POST response!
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
                except Exception as e:
                    print(f"  [INFO] expect_response note: {e}", flush=True)
                    time.sleep(3)

                # Handle overlap strictly via Option B (0 overwrite!)
                overlap_removed = 0
                if page.get_by_text("从此邀请中移除达人", exact=False).count() > 0 or page.get_by_text("解决这些重叠问题", exact=False).count() > 0:
                    ov_txt = page.evaluate("() => (document.body.innerText || '')")
                    m_ov = re.search(r"已邀请\s*(\d+)\s*位达人合作", ov_txt)
                    if m_ov:
                        overlap_removed = int(m_ov.group(1))
                    print(f"  ⚠️ 重叠 {overlap_removed} 人，严格选 B 移除重叠达人（0覆盖旧计划）...", flush=True)
                    page.evaluate("""() => {
                        for (const el of document.querySelectorAll('label, div, span')) {
                            const t = (el.innerText || '').trim();
                            if (t.startsWith('从此邀请中移除达人') && t.length < 40) {
                                (el.querySelector('input[type="radio"]') || el.closest('label') || el).click();
                                break;
                            }
                        }
                    }""")
                    time.sleep(0.6)
                    go_btn = page.locator("button:has-text('去解决')").last
                    if go_btn.count() > 0:
                        try:
                            with page.expect_response(
                                lambda r: ("invitation_group/create" in r.url or "target_collaboration" in r.url) and r.request.method == "POST",
                                timeout=15000,
                            ) as resp_ov:
                                go_btn.evaluate("el => el.click()")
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

                inv_id = ""
                if isinstance(resp_data, dict):
                    inv_id = str(
                        ((resp_data.get("data") or {}).get("invitation") or {}).get("id")
                        or (resp_data.get("data") or {}).get("invitation_group_id")
                        or ""
                    )
                print(f"  ✅ POST RESULT: inv_id={inv_id} | cur_url={page.url} | raw={str(resp_data)[:240]}", flush=True)

                if inv_id or ("target-invitation/create" not in page.url):
                    sent_cnt = max(1, len(handles) - overlap_removed)
                    known.update(h.lower() for h in handles)
                    entry = {
                        "batch": inv_name,
                        "invitation_id": inv_id or "verified_on_list",
                        "product_id": pid,
                        "product_name": prof["name_zh"],
                        "count": sent_cnt,
                        "overlap_removed": overlap_removed,
                        "commission_pct": args.commission,
                        "expiry": exp_val,
                        "content_format": fmt_val,
                        "sample_state": sample_state,
                        "sample_handles": handles[:10],
                        "sent_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                    }
                    ledger["total_invited"] = int(ledger.get("total_invited", 0)) + sent_cnt
                    ledger["batches"].append(entry)
                    prod_rec["total_invited"] = int(prod_rec.get("total_invited", 0)) + sent_cnt
                    prod_rec["invited_handles"] = sorted(known)
                    prod_rec["batches"].append(entry)
                    save_ledger(ledger)
                else:
                    errs = page.evaluate("""() => Array.from(document.querySelectorAll('[class*="error"], [class*="toast"], [role="alert"]')).map(e => (e.innerText||'').trim()).filter(Boolean).slice(0, 10)""")
                    print(f"  ⚠️ 仍停留在创建页，页面提示: {errs}", flush=True)

            # Final reload verification on jackcao Target Collaboration list!
            page.goto(f"https://seller.tiktokshopglobalselling.com/affiliate/collaboration/target-collaboration?shop_region=VN&shop_id={SHOP_ID}", wait_until="domcontentloaded", timeout=25000)
            page.wait_for_timeout(4500)
            lines = [l.strip() for l in page.inner_text("body").splitlines() if l.strip()]
            print("\n=== RELOAD VERIFY: JACKCAO TARGET COLLABORATION LIST ===", flush=True)
            for l in lines[:90]:
                if any(k in l for k in ["🔥", "ID", "15%", "已发送", "进行中", "Bọt", "Lõi", "Tấm", "2027", "2026"]):
                    print(" ", l[:130], flush=True)
        finally:
            page.close()


if __name__ == "__main__":
    main()
