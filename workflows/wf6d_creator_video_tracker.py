#!/usr/bin/env python3
"""
WF6D: Creator Sample-to-Video Tracking, Official Overdue Reminder & High-Value DM Nudge Engine
(达人寄样出片全链路跟踪引擎 · 已发货/处理中全量盘点 + 官方一键催拍 + 高GMV达人分级脚本私信促产).

Ownership: Window B (`config/agent_ownership_charter.json`).
STRICT BOUNDARY: NEVER clicks Approve or Reject on `待审核` (owned exclusively by Window A's WF6C).
Operates strictly on `已发货` (Shipped) & `处理中` (In-Progress) tabs + `affiliate/im` DM follow-ups.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone, timedelta
import json
import os
from pathlib import Path
import re
import sys
import time

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
SHOP_ID = "7494953502464379278"
SAMPLE_URL = f"https://affiliate.tiktok.com/affiliate/sample/sample-request?shop_region=VN&shop_id={SHOP_ID}"
IM_URL = f"https://seller-vn.tiktok.com/affiliate/im?shop_region=VN&shop_id={SHOP_ID}"

PIPELINE_PATH = ROOT / "config" / "creator_video_pipeline.json"
LEDGER_PATH = ROOT / "config" / "wf6_followup_ledger.json"
OPS_LOG_PATH = ROOT / "config" / "ops_change_log.json"

SKU_HOOK_TIPS: dict[str, tuple[str, str]] = {
    "1738679748299097486": (
        "Khăn lưới bạc 2 lớp không dính dầu",
        "0-2s (Móc câu giữ chân): so sánh trực diện bùi nhùi sắt cũ gỉ sét VS khăn lưới bạc 2 lớp chà thẳng nồi cháy khét / chảo chống dính KHÔNG 1 VẾT XƯỚC; "
        "3-10s (Chứng minh niềm tin): xả nhẹ dưới vòi nước 3 giây trôi sạch dầu mỡ, không ám mùi, không tích vi khuẩn; "
        "11-18s (Chốt đơn bùng nổ): nhấn mạnh deal kho Bình Dương — 10 miếng 25K, thêm chỉ 9K nhân đôi lên combo 20 miếng 34K (chỉ 1.7K/miếng) bấm giỏ hàng cam ngay!",
    ),
    "1738703397814371726": (
        "Dao tỉa lông mày 2 đầu có lược chải",
        "0-2s (Móc câu giữ chân): quay cận cảnh 1 đường chải + cạo gọn lông mày thừa chỉ trong 5 giây (lưỡi vi lưới an toàn KHÔNG sợ rách da cho người mới); "
        "3-10s (Chứng minh niềm tin): so sánh trực tiếp 2 bên mày trước–sau cực nét & test cạo nhẹ trên tay chứng minh êm ru; "
        "11-18s (Chốt đơn): khoe thiết kế 2 đầu kèm lược chải + nắp đậy vệ sinh, giá siêu mềm sẵn kho Bình Dương giao nhanh trong giỏ cam!",
    ),
    "1738967422904927630": (
        "Bọt biển rửa mặt oval có quai đeo tay",
        "0-2s (Móc câu giữ chân): nhúng nước bóp nhẹ nở phồng tạo bọt siêu mịn + luồn ngón tay vào quai đeo chống trơn tuột cực tiện; "
        "3-10s (Chứng minh niềm tin): lau sạch lớp kem chống nắng / makeup trên mặt hoặc mu bàn tay êm ru không rát da; "
        "11-18s (Chốt đơn): nhắc chị em nên thay miếng rửa mặt định kỳ tránh mụn, chốt combo siêu hời trong giỏ cam!",
    ),
    "1738967337902704014": (
        "Giá đỡ laptop mini siêu mỏng 7mm",
        "0-2s (Móc câu giữ chân): dán gọn sau đáy máy mỏng chỉ 7mm tàng hình, gẩy 1 cái bật góc nghiêng 15° gõ phím hết mỏi cổ tay; "
        "3-10s (Chứng minh niềm tin): test ấn lực mạnh lên bàn phím vẫn cực chắc chắn + kê thoáng đáy tản nhiệt mát máy; "
        "11-18s (Chốt đơn): chốt deal combo 2 đôi 43.9K siêu tiết kiệm (dùng cho cả laptop lẫn bàn phím/iPad) trong giỏ cam!",
    ),
}


def _parse_vnd(raw) -> int:
    if raw is None or "未" in str(raw) or str(raw).strip() in ("", "-"):
        return 0
    s = str(raw).strip()
    m = re.search(r"([\d.,]+)\s*(Tr|tr|M|m|K|k|万)", s)
    if m:
        val = float(m.group(1).replace(",", "."))
        u = m.group(2)
        if u in ("Tr", "tr", "M", "m"):
            return int(round(val * 1_000_000))
        if u in ("K", "k"):
            return int(round(val * 1_000))
        if u == "万":
            return int(round(val * 10_000))
    dig = re.sub(r"[^\d]", "", s)
    return int(dig) if dig else 0


def _parse_int(raw) -> int:
    dig = re.sub(r"[^\d]", "", str(raw or ""))
    return int(dig) if dig else 0


def _parse_pct(raw) -> float | None:
    if raw is None or "%" not in str(raw):
        return None
    m = re.search(r"([\d.]+)", str(raw))
    return float(m.group(1)) if m else None


def _save_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _load_ledger() -> dict:
    if LEDGER_PATH.exists():
        try:
            d = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
            d.setdefault("replied", {})
            d.setdefault("nudged", {})
            d.setdefault("history", [])
            return d
        except Exception:
            pass
    return {"replied": {}, "nudged": {}, "history": []}


def _append_ops_log(entry: dict):
    arr = []
    if OPS_LOG_PATH.exists():
        try:
            arr = json.loads(OPS_LOG_PATH.read_text(encoding="utf-8"))
            if not isinstance(arr, list):
                arr = []
        except Exception:
            arr = []
    arr.append(entry)
    _save_json(OPS_LOG_PATH, arr)


def _extract_creator_record(g: dict, stage: str) -> dict:
    ad = g.get("apply_deatil") or g.get("apply_detail") or {}
    ag = g.get("apply_group") or ad.get("apply_info") or g.get("apply_info") or g
    ci = (
        ad.get("creator_info")
        or ag.get("creator_info")
        or g.get("creator_info")
        or (g.get("apply_info") or {}).get("creator_info")
        or {}
    )
    handle = str(
        ci.get("name")
        or ci.get("handle")
        or ci.get("unique_id")
        or ci.get("creator_name")
        or ag.get("creator_name")
        or ag.get("creator_handle")
        or ag.get("handle")
        or ""
    ).strip()
    nick = str(ci.get("nick_name") or ci.get("nickname") or ag.get("creator_nick_name") or handle).strip()
    gmv = _parse_vnd(ci.get("gmv") or ag.get("gmv"))
    units = _parse_int(ci.get("units_sold") or ci.get("item_sold") or ag.get("units_sold") or ag.get("item_sold"))
    followers = _parse_int(ci.get("follower_cnt") or ci.get("followers") or ag.get("follower_cnt"))
    level = _parse_int(ci.get("ecom_level") or ag.get("ecom_level"))
    score = _parse_int(ci.get("credit_score_overall") or ag.get("credit_score_overall"))
    fulfill = _parse_pct(ci.get("fulfillment_rate") or ag.get("fulfillment_rate"))
    views = _parse_int(ci.get("content_video_views") or ag.get("content_video_views"))
    star = int(ci.get("is_star_creator") or 0)
    reqs = g.get("apply_infos") or ad.get("apply_infos") or ag.get("apply_infos") or g.get("samples") or []
    pids: list[str] = []
    if ag.get("product_id"):
        pids.append(str(ag.get("product_id")))
    for r in (reqs if isinstance(reqs, list) else []):
        pid = str(r.get("product_id") or (r.get("product_info") or {}).get("product_id") or "").strip()
        if pid and pid not in pids:
            pids.append(pid)
    # Priority score for video-production follow-up (rewards GMV, units, followers, star status & high fulfillment)
    prio = (
        (gmv / 1_000_000.0) * 10.0
        + units * 0.25
        + (followers / 1_000.0) * 1.5
        + level * 15.0
        + (50.0 if star else 0.0)
        + (views / 100.0)
        + (10.0 if (fulfill is not None and fulfill >= 80.0) else 0.0)
    )
    return {
        "stage": stage,
        "group_id": str(ag.get("group_id") or ag.get("apply_id") or g.get("group_id") or ""),
        "creator_oec_id": str(ci.get("creator_oec_id") or ci.get("creator_id") or ag.get("creator_id") or ""),
        "handle": handle,
        "nick": nick,
        "followers": followers,
        "level": level,
        "star": star,
        "gmv_vnd": gmv,
        "units_30d": units,
        "views_30d": views,
        "score": score,
        "fulfill_pct": fulfill,
        "product_ids": pids,
        "req_count": len(reqs) if isinstance(reqs, list) and reqs else int(ag.get("apply_cnt") or ag.get("apply_num") or 1),
        "priority_score": round(prio, 1),
    }


def _build_nudge_message(rec: dict) -> str:
    handle = rec.get("nick") or rec.get("handle") or "bạn"
    pids = [p for p in (rec.get("product_ids") or []) if p in SKU_HOOK_TIPS]
    pid = pids[0] if pids else "1738679748299097486"
    prod_name, hook_tip = SKU_HOOK_TIPS[pid]
    is_vip = (
        rec.get("gmv_vnd", 0) >= 5_000_000
        or rec.get("units_30d", 0) >= 80
        or rec.get("followers", 0) >= 20_000
        or rec.get("level", 0) >= 4
        or rec.get("star", 0) == 1
    )
    ads_tier = "500K₫/ngày (Gói Ưu Tiên VIP)" if is_vip else "300K₫/ngày"
    multi_note = ""
    if len(pids) >= 2:
        other_names = [SKU_HOOK_TIPS[p][0] for p in pids[1:3]]
        multi_note = f"\n📦 Kênh mình đang giữ thêm mẫu ({', '.join(other_names)}) — quay chuỗi clip sẽ ăn đề xuất kép cực mạnh!"
    if rec.get("stage") == "已发货":
        return (
            f"Chào {handle} ạ ❤️ Mẫu {prod_name} từ kho Bình Dương của Shop Kim Cát Tâm Điện đang giao hỏa tốc tới bạn rồi nha!\n"
            f"🎬 Khung kịch bản 18s thực chiến đang cắn đề xuất & chốt đơn 25%+:\n"
            f"• {hook_tip}{multi_note}\n"
            f"🎁 Ưu đãi độc quyền 3 tầng cho kênh:\n"
            f"1️⃣ Lên clip rõ nét trong 72h sau nhận hàng → Shop bơm thẳng Ads GMV Max {ads_tier} đẩy view & hoa hồng 15%.\n"
            f"2️⃣ Clip đạt ≥20 đơn → Mở hoa hồng VIP 18% + tặng hỏa tốc Full Combo 3 mã Best-Seller còn lại.\n"
            f"3️⃣ Clip đạt ≥50 đơn → Nâng hoa hồng đỉnh 20% + bơm Ads duy trì 1.000K₫/ngày!"
        )
    return (
        f"Chào {handle} ạ 🌸 Mẫu {prod_name} từ Shop Kim Cát Tâm Điện bạn đã nhận được và test thử chưa ạ?\n"
        f"🔥 Đang cao điểm traffic 12.12 — Shop gửi sẵn khung quay 18s đang chốt đơn cực mạnh (CVR 25%+) để bạn lên nhanh khỏi nghĩ kịch bản:\n"
        f"• {hook_tip}{multi_note}\n"
        f"🎁 Chính sách thưởng 3 tầng 0 rủi ro cho kênh:\n"
        f"1️⃣ Lên sớm trong 72h → Shop bơm thẳng Ads GMV Max {ads_tier} vào clip để kéo view & bùng hoa hồng 15%.\n"
        f"2️⃣ Clip chạm mốc 20 đơn → Mở khóa hoa hồng VIP 18% + gửi tặng hỏa tốc Full Combo 3 mã Best-Seller còn lại.\n"
        f"3️⃣ Clip chạm mốc 50 đơn → Nâng hoa hồng đỉnh 20% + duy trì bơm Ads 1.000K₫/ngày + hỗ trợ Ads cho clip 2 & 3!\n"
        f"Cần thêm góc quay hoặc mã mẫu mới cứ nhắn Shop hỗ trợ ngay nha ❤️"
    )


def _click_sample_tab(page, tab_label: str) -> bool:
    """Click a top tab (`已发货`, `处理中`, etc.) precisely inside the tab bar (y in 230..400)."""
    xy = page.evaluate(
        r"""(lbl) => {
            const re = new RegExp('^' + lbl + '(\\s*\\(?\\d+\\)?)?$');
            let best = null;
            for (const el of document.querySelectorAll('div, span, button, [role="tab"]')) {
                const r = el.getBoundingClientRect();
                const t = (el.innerText || '').trim();
                if (r.y > 230 && r.y < 400 && r.height > 12 && r.height < 60 && r.width > 20 && t.length < 22 && re.test(t)) {
                    if (!best || r.width < best.w) {
                        best = {x: r.x + r.width / 2, y: r.y + r.height / 2, w: r.width, t};
                    }
                }
            }
            return best;
        }""",
        tab_label,
    )
    if xy:
        page.mouse.click(xy["x"], xy["y"])
        return True
    loc = page.get_by_text(tab_label, exact=False)
    if loc.count() > 0:
        loc.first.click(force=True, timeout=3000)
        return True
    return False


def _fetch_tab_groups(page, tab_label: str, captured: list[tuple[str, dict, dict]]) -> list[dict]:
    """Click a non-approval tab (`已发货` or `处理中`) and paginate its group list."""
    expected_tab_code = {"已发货": 30, "处理中": 40}.get(tab_label)
    before_len = len(captured)
    _click_sample_tab(page, tab_label)
    # Pump Playwright's event loop with wait_for_timeout (NOT time.sleep!) so response listeners fire reliably!
    t0 = time.time()
    matched = None
    while time.time() - t0 < 12.0:
        page.wait_for_timeout(400)
        if len(captured) > before_len:
            for item in reversed(captured[before_len:]):
                if expected_tab_code is None or item[1].get("tab") == expected_tab_code:
                    matched = item
                    break
            if matched:
                page.wait_for_timeout(600)
                break
    if not matched and len(captured) > before_len:
        matched = captured[-1]
    if not matched:
        return []
    url, req_body, first_json = matched
    out: list[dict] = []
    seen_ids: set[str] = set()

    def _add(lst):
        for g in (lst or []):
            ag = g.get("apply_group") or {}
            gid = str(ag.get("group_id") or g.get("group_id") or "")
            key = gid or json.dumps(g, sort_keys=True)[:80]
            if key not in seen_ids:
                seen_ids.add(key)
                out.append(g)

    _add(first_json.get("agg_info") or first_json.get("apply_list") or first_json.get("list") or first_json.get("data"))
    if out and not _extract_creator_record(out[0], tab_label)["handle"]:
        print(f"  [DEBUG {tab_label} full] {json.dumps(out[0], ensure_ascii=False)[:900]}", flush=True)
    has_more = bool(first_json.get("has_more"))
    pg = 2
    while has_more and pg <= 12:
        q = json.loads(json.dumps(req_body))
        q["cur_page"] = pg
        try:
            rj = page.evaluate(
                """async ([u, body]) => {
                    const r = await fetch(u, {
                        method: 'POST', credentials: 'include',
                        headers: {'content-type': 'application/json'},
                        body: JSON.stringify(body),
                    });
                    return await r.json();
                }""",
                [url, q],
            )
            _add((rj or {}).get("agg_info") or (rj or {}).get("apply_list") or (rj or {}).get("list") or (rj or {}).get("data"))
            has_more = bool((rj or {}).get("has_more"))
        except Exception:
            break
        pg += 1
    return out


def _extract_handle_from_row_text(row_txt: str) -> str:
    """Extract clean TikTok handle from a 处理中 table row inner_text."""
    for tok in re.split(r"[\t\n]+", row_txt or ""):
        t = tok.strip()
        if not t or t in (".", "-", "·"):
            continue
        if re.fullmatch(r"[A-Za-z0-9._]{3,32}", t) and not t.isdigit():
            return t
    return ""


def _infer_pid_from_text(row_txt: str) -> str:
    tl = (row_txt or "").lower()
    if "dao tỉa" in tl or "lông mày" in tl:
        return "1738703397814371726"
    if "bọt biển" in tl or "rửa mặt" in tl:
        return "1738967422904927630"
    if "giá đỡ laptop" in tl or "laptop" in tl:
        return "1738967337902704014"
    return "1738679748299097486"


def _send_in_inline_im_popup(
    page,
    chat_x: float,
    chat_y: float,
    msg: str,
    send_reminder_card: bool = True,
    proof_shot: Path | None = None,
) -> tuple[bool, str]:
    """Click a 处理中 row's 💬 SVG icon (td[3], x≈834) and send via TikTok's inline bottom-right IM widget."""
    page.mouse.click(chat_x, chat_y)
    page.wait_for_timeout(2800)

    # Locate the inline IM message textarea
    box = page.locator("textarea[placeholder='发送消息'], textarea[placeholder*='发送消息'], textarea[placeholder*='消息']").last
    if box.count() == 0:
        return False, "no_im_textarea"
    try:
        if not box.is_visible():
            return False, "im_textarea_hidden"
        if box.is_disabled():
            return False, "im_textarea_disabled"
    except Exception as exc:
        return False, f"textarea_check_err:{exc}"

    # Optional: click TikTok's official "发送内容发布提醒" push-notification button inside the popup!
    reminded_official = False
    if send_reminder_card:
        try:
            rem_btn = page.locator("button").filter(has_text=re.compile(r"^发送内容发布提醒$")).last
            if rem_btn.count() > 0 and rem_btn.is_visible() and rem_btn.is_enabled():
                rem_btn.click(timeout=2500)
                page.wait_for_timeout(900)
                reminded_official = True
        except Exception:
            pass

    box.click(timeout=3000)
    box.fill(msg)
    page.wait_for_timeout(450)

    # Find the exact bottom-right teal "发送" button (y > 850, x > 1300) — NOT the product-card "发送" at y≈786!
    send_xy = page.evaluate("""() => {
        const cands = [];
        for (const b of document.querySelectorAll('button')) {
            const t = (b.innerText || '').trim();
            if (t !== '发送' && t !== 'Send') continue;
            const r = b.getBoundingClientRect();
            if (r.width > 15 && r.height > 15 && r.y > 830 && r.x > 1200) {
                cands.push({x: r.x + r.width / 2, y: r.y + r.height / 2, y0: r.y, disabled: !!b.disabled});
            }
        }
        cands.sort((a, b) => b.y0 - a.y0);
        return cands[0] || null;
    }""")
    if send_xy and not send_xy.get("disabled"):
        page.mouse.click(send_xy["x"], send_xy["y"])
    else:
        box.press("Enter")
    page.wait_for_timeout(1600)

    # Verify textarea actually cleared (confirms TikTok accepted & sent the message!)
    rem_val = ""
    try:
        rem_val = (box.input_value() or "").strip()
    except Exception:
        pass
    if rem_val:
        # Retry once with Enter if click didn't fire
        try:
            box.focus()
            box.press("Enter")
            page.wait_for_timeout(1400)
            rem_val = (box.input_value() or "").strip()
        except Exception:
            pass

    if proof_shot is not None:
        try:
            page.screenshot(path=str(proof_shot))
        except Exception:
            pass

    # Collapse/minimize the bottom-right IM popup so it doesn't cover the `1 份样品` expand column on the next VIP search!
    try:
        min_xy = page.evaluate("""() => {
            const svgs = Array.from(document.querySelectorAll('svg')).map(s => {
                const r = s.getBoundingClientRect();
                return {x: r.x + r.width/2, y: r.y + r.height/2, w: r.width, h: r.height};
            }).filter(s => s.x > 1480 && s.x < 1595 && s.y > 490 && s.y < 570 && s.w >= 10 && s.w <= 28);
            svgs.sort((a, b) => b.x - a.x);
            return svgs[0] || null;
        }""")
        if min_xy:
            page.mouse.click(min_xy["x"], min_xy["y"])
            page.wait_for_timeout(450)
    except Exception:
        pass

    if rem_val:
        return False, "msg_not_cleared_maybe_rate_limited"
    return True, ("sent+official_card" if reminded_official else "sent")


def _find_td3_chat_svg_for_row(page, row_index: int = 0) -> dict | None:
    """Return handle, row text, and the rightmost 12-26px 💬 <svg> inside td[3] (商品名称) of a 处理中 tbody tr."""
    return page.evaluate(
        """(idx) => {
            const trs = Array.from(document.querySelectorAll('tbody tr'));
            const tr = trs[idx];
            if (!tr) return null;
            const tds = Array.from(tr.querySelectorAll('td'));
            if (tds.length < 4) return null;
            const td1 = (tds[1]?.innerText || '').trim();
            const td3 = tds[3];
            const td3_txt = (td3?.innerText || '').trim();
            if (!td1 || td1.includes('列表为空')) return null;
            const svgs = Array.from(td3.querySelectorAll('svg')).map(s => {
                const r = s.getBoundingClientRect();
                return {x: r.x + r.width / 2, y: r.y + r.height / 2, w: r.width, h: r.height};
            }).filter(s => s.w >= 11 && s.w <= 26 && s.h >= 11 && s.h <= 26 && s.y > 380 && s.y < 930);
            svgs.sort((a, b) => b.x - a.x);
            if (!svgs.length) return null;
            return {td1, td3_txt, row_txt: (tr.innerText || '').trim(), chat_x: svgs[0].x, chat_y: svgs[0].y};
        }""",
        row_index,
    )


def _nudge_via_inprog_inline_drawer(
    page,
    by_handle: dict[str, dict],
    eligible_inprog: list[dict],
    ledger: dict,
    now_ts: float,
    ts_vn: str,
    cooldown_sec: float,
    max_nudges: int,
    dry_run: bool,
) -> list[dict]:
    """Coach delivered 处理中 creators via TikTok's inline IM popup: VIP priority search first, then visible-row sweep."""
    sent: list[dict] = []
    seen_this_run: set[str] = set()
    proof_path = ROOT / "config" / "_wf6d_first_sent_im.png"
    proof_saved = False

    # Ensure we are on 处理中 tab
    _click_sample_tab(page, "处理中")
    page.wait_for_timeout(2500)

    # PHASE 1: VIP-First Priority Search via `达人昵称` filter so highest-GMV / highest-follower delivered creators get coached FIRST!
    vip_candidates = [r for r in eligible_inprog if r.get("handle") and r.get("stage") == "处理中"][: max(max_nudges * 3, 30)]
    dropdown_switched = False
    if vip_candidates:
        try:
            # Click the smallest element matching "商品名称" inside the search bar (x in 240..380, y in 340..410, width < 120)
            dd_xy = page.evaluate("""() => {
                let best = null;
                for (const el of document.querySelectorAll('div, span, input')) {
                    const r = el.getBoundingClientRect();
                    const t = (el.innerText || el.value || '').trim();
                    if (r.y > 340 && r.y < 410 && r.x > 240 && r.x < 380 && r.width > 20 && r.width < 120 && t === '商品名称') {
                        if (!best || r.width < best.w) best = {x: r.x + r.width/2, y: r.y + r.height/2, w: r.width};
                    }
                }
                return best;
            }""")
            if dd_xy:
                page.mouse.click(dd_xy["x"], dd_xy["y"])
                page.wait_for_timeout(700)
                opt_xy = page.evaluate("""() => {
                    let best = null;
                    for (const el of document.querySelectorAll('[role="option"], li, div, span')) {
                        const r = el.getBoundingClientRect();
                        const t = (el.innerText || '').trim();
                        if (r.y > 385 && r.y < 432 && r.x > 250 && r.x < 400 && r.width > 20 && r.width < 130 && t === '达人昵称') {
                            if (!best || r.width < best.w) best = {x: r.x + r.width/2, y: r.y + r.height/2, w: r.width};
                        }
                    }
                    return best;
                }""")
                if opt_xy:
                    page.mouse.click(opt_xy["x"], opt_xy["y"])
                    page.wait_for_timeout(700)
                    ph = page.locator("input[placeholder*='搜索']").first.get_attribute("placeholder") or ""
                    dropdown_switched = "达人" in ph
        except Exception as exc:
            print(f"  [WARN] 切换达人昵称搜索下拉失败: {exc}", flush=True)

    if dropdown_switched:
        inp = page.locator("input[placeholder*='搜索达人'], input[placeholder*='搜索']").first
        for rec in vip_candidates:
            if len(sent) >= max_nudges:
                break
            handle = rec["handle"]
            if handle in seen_this_run:
                continue
            last_n = ledger["nudged"].get(handle)
            if last_n and (now_ts - float(last_n.get("ts") or 0)) < cooldown_sec:
                continue
            seen_this_run.add(handle)

            if dry_run:
                sent.append({
                    "handle": handle, "nick": rec.get("nick", handle), "stage": "处理中",
                    "gmv_vnd": rec.get("gmv_vnd", 0), "followers": rec.get("followers", 0),
                    "product_ids": rec.get("product_ids", []), "dry_run": True,
                })
                continue

            try:
                inp.click(timeout=3000)
                inp.fill(handle)
                inp.press("Enter")
                page.wait_for_timeout(2400)

                # Check row 0 matches our handle
                row0_txt = page.evaluate("() => (document.querySelector('tbody tr')?.innerText || '').trim()")
                if not row0_txt or "列表为空" in row0_txt or handle.lower() not in row0_txt.lower():
                    continue

                # Try flat row first (td[3] chat SVG); if collapsed group row ("1 份样品"), click "份样品" to expand!
                chat_info = _find_td3_chat_svg_for_row(page, 0)
                if not chat_info:
                    exp_el = page.locator("tbody tr").first.get_by_text("份样品", exact=False)
                    if exp_el.count() > 0:
                        exp_el.first.click(force=True, timeout=2500)
                        page.wait_for_timeout(1400)
                        chat_info = page.evaluate("""() => {
                            const trs = Array.from(document.querySelectorAll('tbody tr'));
                            for (let i = 1; i < trs.length; i++) {
                                const tr = trs[i];
                                const txt = (tr.innerText || '').trim();
                                const svgs = Array.from(tr.querySelectorAll('svg')).map(s => {
                                    const r = s.getBoundingClientRect();
                                    return {x: r.x + r.width/2, y: r.y + r.height/2, w: r.width, h: r.height};
                                }).filter(s => s.w >= 11 && s.w <= 26 && s.h >= 11 && s.h <= 26 && s.x > 450 && s.x < 1100 && s.y > 400 && s.y < 960);
                                if (svgs.length) {
                                    svgs.sort((a, b) => b.x - a.x);
                                    return {td3_txt: txt, chat_x: svgs[0].x, chat_y: svgs[0].y};
                                }
                            }
                            return null;
                        }""")
                if not chat_info:
                    continue
                if not rec.get("product_ids"):
                    rec["product_ids"] = [_infer_pid_from_text(chat_info.get("td3_txt") or row0_txt)]
                msg = _build_nudge_message(rec)
                ok, detail = _send_in_inline_im_popup(
                    page, chat_info["chat_x"], chat_info["chat_y"], msg,
                    send_reminder_card=True,
                    proof_shot=(proof_path if not proof_saved else None),
                )
                if ok:
                    proof_saved = True
                    ledger["nudged"][handle] = {
                        "ts": now_ts, "at": ts_vn, "stage": "处理中",
                        "source": f"wf6d_vip_inline_im:{detail}",
                    }
                    ledger["history"].append({
                        "action": "wf6d_nudge", "handle": handle, "stage": "处理中",
                        "gmv_vnd": rec.get("gmv_vnd", 0), "followers": rec.get("followers", 0),
                        "detail": detail, "at": ts_vn,
                    })
                    _save_json(LEDGER_PATH, ledger)
                    sent.append({
                        "handle": handle, "nick": rec.get("nick", handle), "stage": "处理中",
                        "gmv_vnd": rec.get("gmv_vnd", 0), "followers": rec.get("followers", 0),
                        "product_ids": rec.get("product_ids", []), "detail": detail,
                    })
                    print(
                        f"  [✅ VIP内嵌IM已精准赋能催拍] @{handle} "
                        f"(GMV={rec.get('gmv_vnd', 0):,}₫ | 履约={rec.get('fulfill_pct')}% | SKU={rec['product_ids'][0][-6:]} | {detail})",
                        flush=True,
                    )
                else:
                    print(f"  [WARN] VIP inline IM @{handle} skipped: {detail}", flush=True)
            except Exception as exc:
                print(f"  [WARN] VIP inline DM @{handle} failed: {exc}", flush=True)

        # Reset search filter if we still need fallback rows
        if len(sent) < max_nudges:
            try:
                reset_btn = page.get_by_role("button", name="重置").first
                if reset_btn.count() > 0 and reset_btn.is_visible():
                    reset_btn.click(timeout=2500)
                    page.wait_for_timeout(2400)
            except Exception:
                pass

    # PHASE 2: Visible-Row Fallback Sweep on 处理中 page 1 (covers high-follower accounts even if search skipped them)
    if len(sent) < max_nudges:
        row_count = page.locator("tbody tr").count()
        for idx in range(min(row_count, 30)):
            if len(sent) >= max_nudges:
                break
            row_info = _find_td3_chat_svg_for_row(page, idx)
            if not row_info:
                continue
            handle = _extract_handle_from_row_text(row_info["td1"])
            if not handle or handle in seen_this_run:
                continue
            last_n = ledger["nudged"].get(handle)
            if last_n and (now_ts - float(last_n.get("ts") or 0)) < cooldown_sec:
                continue
            seen_this_run.add(handle)
            rec = by_handle.get(handle) or {
                "handle": handle, "nick": handle, "stage": "处理中",
                "gmv_vnd": 0, "followers": 0, "units_30d": 0, "level": 3, "star": 0,
                "product_ids": [_infer_pid_from_text(row_info["td3_txt"])],
            }
            if not rec.get("product_ids"):
                rec["product_ids"] = [_infer_pid_from_text(row_info["td3_txt"])]
            msg = _build_nudge_message(rec)
            if dry_run:
                sent.append({"handle": handle, "stage": "处理中", "gmv_vnd": rec.get("gmv_vnd", 0), "dry_run": True})
                continue
            try:
                ok, detail = _send_in_inline_im_popup(
                    page, row_info["chat_x"], row_info["chat_y"], msg,
                    send_reminder_card=True,
                    proof_shot=(proof_path if not proof_saved else None),
                )
                if ok:
                    proof_saved = True
                    ledger["nudged"][handle] = {
                        "ts": now_ts, "at": ts_vn, "stage": "处理中",
                        "source": f"wf6d_row_inline_im:{detail}",
                    }
                    ledger["history"].append({
                        "action": "wf6d_nudge", "handle": handle, "stage": "处理中",
                        "gmv_vnd": rec.get("gmv_vnd", 0), "detail": detail, "at": ts_vn,
                    })
                    _save_json(LEDGER_PATH, ledger)
                    sent.append({
                        "handle": handle, "nick": rec.get("nick", handle), "stage": "处理中",
                        "gmv_vnd": rec.get("gmv_vnd", 0), "followers": rec.get("followers", 0),
                        "product_ids": rec.get("product_ids", []), "detail": detail,
                    })
                    print(
                        f"  [✅ 内嵌IM已精准赋能催拍] @{handle} "
                        f"(GMV={rec.get('gmv_vnd', 0):,}₫ | SKU={rec['product_ids'][0][-6:]} | {detail})",
                        flush=True,
                    )
                else:
                    print(f"  [WARN] row inline IM @{handle} skipped: {detail}", flush=True)
            except Exception as exc:
                print(f"  [WARN] row inline DM @{handle} failed: {exc}", flush=True)
    return sent


def _send_im_message_by_handle(page, handle: str, msg_text: str, creator_oec_id: str = "") -> bool:
    """Open creator IM chat directly by creator_oec_id (works even for first-time chat!) or sidebar search."""
    if not handle and not creator_oec_id:
        return False
    opened = False
    if creator_oec_id:
        for base in (
            f"https://affiliate.tiktok.com/affiliate/im?shop_region=VN&shop_id={SHOP_ID}&creator_oec_id={creator_oec_id}",
            f"https://seller-vn.tiktok.com/affiliate/im?shop_region=VN&shop_id={SHOP_ID}&creator_id={creator_oec_id}",
        ):
            try:
                page.goto(base, wait_until="domcontentloaded", timeout=30000)
                time.sleep(3.5)
                box = page.locator("textarea[placeholder*='发送消息'], textarea[placeholder*='消息'], textarea").first
                if box.count() > 0 and box.is_visible():
                    opened = True
                    break
            except Exception:
                continue

    if not opened and handle:
        search_inp = page.locator("input[placeholder*='搜索'], input[placeholder*='达人'], input[placeholder*='Search']").first
        if search_inp.count() > 0:
            search_inp.click(timeout=5000)
            search_inp.fill("")
            time.sleep(0.3)
            search_inp.fill(handle)
            search_inp.press("Enter")
            time.sleep(2.2)
            clicked = page.evaluate(
                """(h) => {
                    const hl = h.toLowerCase();
                    const items = Array.from(document.querySelectorAll('div, li, span'));
                    for (const el of items) {
                        const r = el.getBoundingClientRect();
                        if (r.x > 460 || r.width < 40 || r.height < 14 || r.height > 120 || r.y < 80) continue;
                        const t = (el.innerText || '').trim().toLowerCase();
                        if (t && (t === hl || t.includes(hl)) && t.length < 180) {
                            el.click();
                            return true;
                        }
                    }
                    return false;
                }""",
                handle,
            )
            if clicked:
                time.sleep(1.8)
                opened = True

    if not opened:
        return False

    box = page.locator("textarea[placeholder*='发送消息'], textarea[placeholder*='消息'], textarea").first
    if box.count() == 0 or not box.is_visible():
        return False
    box.click(timeout=4000)
    box.fill(msg_text)
    time.sleep(0.4)
    send_btn = page.get_by_role("button", name="发送").last
    if send_btn.count() > 0 and send_btn.is_visible():
        send_btn.click(timeout=4000)
    else:
        box.press("Enter")
    time.sleep(1.2)
    return True


def run_wf6d(max_nudges: int = 12, cooldown_days: int = 4, cdp_port: int = 9222, dry_run: bool = False) -> dict:
    ts_vn = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")
    print(f"=== 🎯 WF6D 达人寄样出片全链路跟踪引擎 | port={cdp_port} | dry_run={dry_run} ===", flush=True)

    ledger = _load_ledger()
    now_ts = time.time()
    cooldown_sec = cooldown_days * 86400

    shipped_recs: list[dict] = []
    inprog_recs: list[dict] = []
    tab_counts: dict[str, int] = {}
    official_reminded = 0
    dm_nudged: list[dict] = []
    dm_not_in_im: list[str] = []

    with acquire_cdp_lock("WF6D_TRACKER", wait_timeout_s=300, port=cdp_port):
        if cdp_port == 9222:
            ensure_cdp_browser(port=9222, sync_from_port=9223)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=15000)
            ctx = br.contexts[0]
            page = ctx.new_page()
            page.set_viewport_size({"width": 1600, "height": 1000})
            try:
                captured: list[tuple[str, dict, dict]] = []

                def on_resp(resp):
                    u = resp.url
                    if resp.status == 200 and "affiliate/sample/group/list" in u and resp.request.method == "POST":
                        try:
                            captured.append((u, json.loads(resp.request.post_data or "{}"), resp.json()))
                        except Exception:
                            pass

                page.on("response", on_resp)
                page.goto(SAMPLE_URL, wait_until="domcontentloaded", timeout=45000)
                time.sleep(6)

                # Dismiss onboarding if present
                try:
                    sb = page.get_by_text("开始", exact=True)
                    if sb.count() > 0 and sb.first.is_visible():
                        sb.first.click(force=True)
                        time.sleep(1)
                except Exception:
                    pass

                # Parse tab counters from top bar
                body_top = page.inner_text("body")[:2000]
                for label in ("待审核", "待发货", "已发货", "处理中", "已完成"):
                    m = re.search(rf"{label}\s*\(?(\d+)\)?", body_top)
                    if m:
                        tab_counts[label] = int(m.group(1))
                print(f"  [Tab 实时计数] {tab_counts}", flush=True)

                # 1) Read 已发货 (Shipped) tab
                raw_shipped = _fetch_tab_groups(page, "已发货", captured)
                shipped_recs = [_extract_creator_record(g, "已发货") for g in raw_shipped]
                print(f"  [已发货盘点] 抓到 {len(shipped_recs)} 位达人", flush=True)

                # 2) Read 处理中 (In-Progress / Delivered awaiting video) tab
                raw_inprog = _fetch_tab_groups(page, "处理中", captured)
                inprog_recs = [_extract_creator_record(g, "处理中") for g in raw_inprog]
                print(f"  [处理中盘点] 抓到 {len(inprog_recs)} 位达人", flush=True)

                # 2b) Official one-click 全部提醒 on 处理中 if overdue creators exist
                body_inprog = page.inner_text("body")[:3000]
                om = re.search(r"(\d+)\s*位达人收到样品满\s*\d+\s*天", body_inprog)
                overdue_n = int(om.group(1)) if om else 0
                remind_btn = page.get_by_role("button", name="全部提醒")
                if overdue_n > 0 and remind_btn.count() > 0:
                    if not dry_run:
                        try:
                            remind_btn.first.click(timeout=3500)
                            time.sleep(1.5)
                            for lbl in ("发送提醒", "发送", "确认", "确定"):
                                mb = page.locator("[role='dialog'] button, .core-modal button, .pulse-modal button").filter(has_text=lbl)
                                if mb.count() > 0:
                                    mb.last.click(timeout=3000)
                                    time.sleep(1.5)
                                    official_reminded = overdue_n
                                    print(f"  [📣 官方全部提醒] 已向 {overdue_n} 位超期未出片达人触发官方催拍！", flush=True)
                                    break
                        except Exception as exc:
                            print(f"  [WARN] 官方提醒异常: {exc}", flush=True)
                    else:
                        print(f"  [DRY 官方全部提醒] 检测到 {overdue_n} 位超期未出片达人", flush=True)

                # 3) Deduplicate by handle (merge multi-SKU sample holders into 1 VIP message!) & rank
                by_handle: dict[str, dict] = {}
                for r in (inprog_recs + shipped_recs):
                    h = r["handle"]
                    if not h:
                        continue
                    if h not in by_handle:
                        by_handle[h] = json.loads(json.dumps(r))
                    else:
                        for pid in r.get("product_ids") or []:
                            if pid not in by_handle[h]["product_ids"]:
                                by_handle[h]["product_ids"].append(pid)
                        by_handle[h]["req_count"] += r.get("req_count", 1)
                combined = sorted(
                    by_handle.values(),
                    key=lambda x: (x["stage"] == "处理中", x["priority_score"]),
                    reverse=True,
                )
                eligible = []
                for r in combined:
                    last_n = ledger["nudged"].get(r["handle"])
                    if last_n and (now_ts - float(last_n.get("ts") or 0)) < cooldown_sec:
                        continue
                    eligible.append(r)

                print(f"  [精准催拍池] 去重后={len(combined)} 人 | 过冷却可触达={len(eligible)} 人 | 本轮上限={max_nudges}", flush=True)

                if max_nudges > 0:
                    # Primary path: use TikTok's built-in inline IM popup right on the 处理中 table rows (VIP-priority first)!
                    dm_nudged.extend(
                        _nudge_via_inprog_inline_drawer(
                            page, by_handle, eligible, ledger, now_ts, ts_vn, cooldown_sec, max_nudges, dry_run
                        )
                    )
            finally:
                try:
                    page.close()
                except Exception:
                    pass

    summary = {
        "ok": True,
        "ts_vn": ts_vn,
        "dry_run": dry_run,
        "tab_counts": tab_counts,
        "shipped_tracked": len(shipped_recs),
        "in_progress_tracked": len(inprog_recs),
        "official_reminded_count": official_reminded,
        "dm_nudged_count": len(dm_nudged),
        "dm_nudged": dm_nudged,
        "dm_not_found_in_im_count": len(dm_not_in_im),
        "top_20_priority_creators": sorted(inprog_recs + shipped_recs, key=lambda x: x["priority_score"], reverse=True)[:20],
    }
    _save_json(PIPELINE_PATH, summary)
    if not dry_run:
        _append_ops_log({
            "ts_vn": ts_vn,
            "actor": "antigravity Window B (WF6D creator video tracker)",
            "action": "creator_sample_video_tracking_and_nudge",
            "tab_counts": tab_counts,
            "shipped_tracked": len(shipped_recs),
            "in_progress_tracked": len(inprog_recs),
            "official_reminded": official_reminded,
            "dm_nudged_count": len(dm_nudged),
            "dm_handles": [x["handle"] for x in dm_nudged],
        })
    print(
        f"=== ✅ WF6D 完成 | 已发货={len(shipped_recs)} | 处理中={len(inprog_recs)} | 官方催拍={official_reminded} | 精准私信催拍={len(dm_nudged)} ===",
        flush=True,
    )
    return summary


def main():
    ap = argparse.ArgumentParser(description="WF6D Creator Sample-to-Video Tracking & DM Nudge Engine")
    ap.add_argument("--max-nudges", type=int, default=12)
    ap.add_argument("--cooldown-days", type=int, default=4)
    ap.add_argument("--cdp-port", type=int, default=9222)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    run_wf6d(max_nudges=args.max_nudges, cooldown_days=args.cooldown_days, cdp_port=args.cdp_port, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
