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
WHITELIST_PATH = ROOT / "config" / "creator_boost_whitelist.json"

PID_TO_SKU_META: dict[str, dict] = {
    "1738679748299097486": {
        "sku": "dishcloth_zero_vn",
        "campaign_match": "商品 GMV Max_单品_洗碗布",
        "campaign_id": "1883883987255362",
        "campaign_name": "商品 GMV Max_单品_洗碗布_ROI2.3_500K",
    },
    "1738703397814371726": {
        "sku": "eyebrow_razor_fulltest",
        "campaign_match": "商品 GMV Max_单品_修眉刀",
        "campaign_id": "",
        "campaign_name": "商品 GMV Max_单品_修眉刀",
    },
    "1738967422904927630": {
        "sku": "oval_face_sponge_vn",
        "campaign_match": "商品 GMV Max_单品_洗脸扑",
        "campaign_id": "",
        "campaign_name": "商品 GMV Max_单品_洗脸扑",
    },
    "1738967337902704014": {
        "sku": "laptop_stand_mini_vn",
        "campaign_match": "商品 GMV Max_单品_笔记本支架",
        "campaign_id": "",
        "campaign_name": "商品 GMV Max_单品_笔记本支架",
    },
    "1739046218178463118": {
        "sku": "bathroom_magic_eraser_vn",
        "campaign_match": "商品 GMV Max_单品_浴室魔力擦",
        "campaign_id": "",
        "campaign_name": "商品 GMV Max_单品_浴室魔力擦_ROI2.4_100K",
    },
}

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
        "11-18s (Chốt đơn): chốt deal combo 2 đôi 42.9K siêu tiết kiệm (dùng cho cả laptop lẫn bàn phím/iPad) trong giỏ cam!",
    ),
    "1739046218178463118": (
        "Miếng mút nhám 2 mặt tẩy cặn canxi kính nhà tắm",
        "0-2s (Móc câu giữ chân): cận cảnh vòi sen inox & vách kính nhà tắm đóng cặn canxi trắng xóa — chỉ cần nhúng nước lạnh chà 3 giây sáng bóng như gương KHÔNG cần hóa chất hôi nồng; "
        "3-10s (Chứng minh niềm tin): soi rõ thiết kế 2 mặt nhám xám + lõi xốp xanh đàn hồi cầm cực chắc tay, chà sạch cặn vôi không làm xước kính; "
        "11-18s (Chốt đơn): deal kho Bình Dương 1 miếng 19.9K, combo 2 miếng 34.9K, bộ 3 miếng 46.9K bấm giỏ hàng cam ngay!",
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
    """Click a non-approval tab (`已发货`, `处理中`, or `已完成`) and paginate its group list."""
    expected_tab_code = {"已发货": 30, "处理中": 40, "已完成": 100}.get(tab_label)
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


def _harvest_completed_videos_to_wf19(
    page,
    completed_raw: list[dict],
    ts_vn: str,
    dry_run: bool = False,
    max_apply_fetch: int = 80,
) -> dict:
    """
    Harvest posted TikTok videos from the `已完成` (Completed) sample tab via
    `/api/v1/affiliate/sample/performance`, score every posted video, update
    `config/creator_boost_whitelist.json`, write ready-to-run per-SKU WF19C boost plans
    (`config/wf19_creator_whitelist_<sku>.json`), and notify Window A via Tri-Agent Hub
    when new Tier S/A creator videos are ready for WF19C boost & WF29 1:10 cloning.
    """
    prev_wl = {}
    if WHITELIST_PATH.exists():
        try:
            prev_wl = json.loads(WHITELIST_PATH.read_text(encoding="utf-8"))
        except Exception:
            prev_wl = {}
    prev_videos: dict[str, dict] = {
        str(v.get("item_id")): v for v in (prev_wl.get("videos") or []) if v.get("item_id")
    }

    # Build lookup of completed sample apply_ids -> creator/product context
    apply_rows: list[dict] = []
    seen_apply: set[str] = set()
    for g in completed_raw:
        ad = g.get("apply_deatil") or g.get("apply_detail") or {}
        ai = ad.get("apply_info") or g.get("apply_info") or {}
        ci = ad.get("creator_info") or g.get("creator_info") or {}
        apply_id = str(ai.get("apply_id") or "").strip()
        if not apply_id or apply_id in seen_apply:
            continue
        seen_apply.add(apply_id)
        comm_raw = _parse_int(ai.get("commission_rate"))
        apply_rows.append({
            "apply_id": apply_id,
            "product_id": str(ai.get("product_id") or "").strip(),
            "product_title": str(ai.get("product_title") or "").strip(),
            "commission_pct": round(comm_raw / 100.0, 2) if comm_raw > 0 else 15.0,
            "handle": str(ci.get("name") or ci.get("handle") or "").strip(),
            "nick": str(ci.get("nick_name") or ci.get("name") or "").strip(),
            "followers": _parse_int(ci.get("follower_num") or ci.get("follower_cnt")),
            "creator_gmv_vnd": _parse_vnd(ci.get("gmv")),
            "fulfill_pct": _parse_pct(ci.get("fulfillment_rate")),
            "is_star": any(
                str(lb.get("label_id") or "") == "is_star_creator"
                for lb in (ci.get("creator_label") or []) if isinstance(lb, dict)
            ),
        })

    # Capture a live signed performance endpoint base via clicking first 查看内容 once
    perf_hits: list[tuple[str, dict]] = []

    def _on_perf(resp):
        if resp.status == 200 and "affiliate/sample/performance" in resp.url:
            try:
                perf_hits.append((resp.url, resp.json()))
            except Exception:
                pass

    page.on("response", _on_perf)
    try:
        view_btns = page.get_by_text("查看内容", exact=True)
        if view_btns.count() > 0:
            view_btns.first.click(force=True, timeout=5000)
            for _ in range(12):
                page.wait_for_timeout(350)
                if perf_hits:
                    break
            # Dismiss content modal cleanly
            for lbl in ("确定", "关闭"):
                b = page.locator("[role='dialog'] button, .core-modal button").filter(has_text=lbl)
                if b.count() > 0:
                    try:
                        b.last.click(timeout=1500)
                        page.wait_for_timeout(300)
                        break
                    except Exception:
                        pass
    except Exception:
        pass
    finally:
        try:
            page.remove_listener("response", _on_perf)
        except Exception:
            pass

    base_perf_url = perf_hits[0][0] if perf_hits else ""
    first_apply_from_url = ""
    if base_perf_url:
        m_aid = re.search(r"[?&]apply_id=(\d+)", base_perf_url)
        if m_aid:
            first_apply_from_url = m_aid.group(1)

    perf_by_apply: dict[str, list[dict]] = {}
    if perf_hits and first_apply_from_url:
        perf_by_apply[first_apply_from_url] = ((perf_hits[0][1] or {}).get("data") or {}).get("contents") or []

    # Batch-fetch performance API for completed apply_ids using 4-way Promise.race (immune to secsdk ignoring AbortSignal)
    if apply_rows:
        target_ids = [r["apply_id"] for r in apply_rows[:max_apply_fetch] if r["apply_id"] not in perf_by_apply]
        print(f"  [已完成视频抓取] base_url_ok={bool(base_perf_url)} | 待查履约单={len(target_ids)} 份", flush=True)
        if target_ids:
            clean_base = re.sub(r"&(X-Bogus|X-Gnarly|X-Tts-Oec-Bsid|msToken)=[^&]*", "", base_perf_url) if base_perf_url else (
                f"https://affiliate.tiktok.com/api/v1/affiliate/sample/performance?apply_id={{AID}}&content_type=2&size=20&offset=0&oec_seller_id={SHOP_ID}&shop_region=VN"
            )
            batch_res = page.evaluate(
                """async ([baseUrl, aids]) => {
                    const out = {};
                    let okCnt = 0;
                    let failSample = '';
                    async function fetchOne(aid) {
                        const u = baseUrl.includes('{AID}')
                            ? baseUrl.replace('{AID}', aid)
                            : baseUrl.replace(/apply_id=\\d+/, 'apply_id=' + aid);
                        try {
                            const reqP = fetch(u, {method: 'GET', credentials: 'include'}).then(r => r.json()).catch(e => ({_err: String(e)}));
                            const j = await Promise.race([
                                reqP,
                                new Promise(res => setTimeout(() => res({_err: 'TIMEOUT_3500MS'}), 3500))
                            ]);
                            if (j && j.code === 0 && j.data && Array.isArray(j.data.contents)) {
                                out[aid] = j.data.contents;
                                okCnt++;
                            } else if (!failSample && j) {
                                failSample = JSON.stringify(j).slice(0, 160);
                            }
                        } catch (e) {
                            if (!failSample) failSample = String(e).slice(0, 120);
                        }
                    }
                    const CHUNK = 4;
                    for (let i = 0; i < aids.length; i += CHUNK) {
                        await Promise.all(aids.slice(i, i + CHUNK).map(fetchOne));
                        await new Promise(r => setTimeout(r, 120));
                    }
                    return {okCnt, failSample, out};
                }""",
                [clean_base, target_ids],
            )
            for aid, contents in ((batch_res or {}).get("out") or {}).items():
                perf_by_apply[str(aid)] = contents
            print(
                f"  [已完成视频抓取] 4并发查询 {len(target_ids)} 份履约单 -> 成功拿到 {len(perf_by_apply)} 份视频明细"
                + (f" (sample_err={batch_res.get('failSample')})" if batch_res and batch_res.get("failSample") and len(perf_by_apply) <= 2 else ""),
                flush=True,
            )

    # Merge, score, and classify every harvested video
    merged: dict[str, dict] = dict(prev_videos)
    newly_discovered_iids: list[str] = []
    newly_whitelisted_iids: list[str] = []
    now_ms = int(time.time() * 1000)

    for ar in apply_rows:
        contents = perf_by_apply.get(ar["apply_id"]) or []
        for c in contents:
            iid = str(c.get("content_id") or "").strip()
            if not iid:
                continue
            pid = str(c.get("product_id") or ar["product_id"]).strip()
            sku_meta = PID_TO_SKU_META.get(pid) or {"sku": f"pid_{pid}", "campaign_match": "", "campaign_id": "", "campaign_name": ""}
            views = _parse_int(c.get("view_num"))
            likes = _parse_int(c.get("like_num"))
            comments = _parse_int(c.get("comment_num"))
            orders = _parse_int(c.get("paid_order_num"))
            desc = str(c.get("desc") or "").strip()
            web_url = str(c.get("web_schema") or f"https://www.tiktok.com/@{ar['handle']}/video/{iid}").split("?")[0]
            source_url = str(c.get("source_url") or "")
            ctime_ms = _parse_int(c.get("create_time"))
            age_hours = round((now_ms - ctime_ms) / 3_600_000.0, 1) if ctime_ms > 1_000_000_000_000 else None

            # Scoring for WF19 Boost Whitelist & WF29 1:10 Clone Trigger
            boost_score = round(
                orders * 50.0
                + min(views, 20000) * 0.025
                + likes * 1.5
                + comments * 3.0
                + (18.0 if ar["is_star"] else 0.0)
                + min(ar["creator_gmv_vnd"] / 5_000_000.0, 20.0),
                1,
            )
            if orders >= 1 or (views >= 1000 and likes >= 15):
                tier = "S_MUST_BOOST"
                daily_budget = 50000
                clone_for_wf29 = True
            elif views >= 300 or (views >= 150 and likes >= 5) or (ar["creator_gmv_vnd"] >= 20_000_000 and views >= 50):
                tier = "A_BOOST_TEST"
                daily_budget = 50000
                clone_for_wf29 = orders >= 1 or views >= 600
            else:
                tier = "B_WATCH"
                daily_budget = 0
                clone_for_wf29 = False

            prev = merged.get(iid) or {}
            prev_status = prev.get("wf19_status") or ("ready_for_wf19" if tier in ("S_MUST_BOOST", "A_BOOST_TEST") else "watch")
            if tier in ("S_MUST_BOOST", "A_BOOST_TEST") and prev_status == "watch":
                prev_status = "ready_for_wf19"

            is_new = iid not in prev_videos
            if is_new:
                newly_discovered_iids.append(iid)
            if tier in ("S_MUST_BOOST", "A_BOOST_TEST") and prev_status == "ready_for_wf19" and (
                is_new or prev.get("boost_tier") not in ("S_MUST_BOOST", "A_BOOST_TEST")
            ):
                newly_whitelisted_iids.append(iid)

            merged[iid] = {
                "slot_id": f"CREATOR_{ar['handle'][:16]}_{iid[-6:]}",
                "item_id": iid,
                "product_id": pid,
                "sku": sku_meta["sku"],
                "campaign_match": sku_meta["campaign_match"],
                "creator_handle": ar["handle"],
                "creator_nick": ar["nick"],
                "creator_gmv_vnd": ar["creator_gmv_vnd"],
                "creator_followers": ar["followers"],
                "creator_is_star": ar["is_star"],
                "commission_pct": ar["commission_pct"],
                "caption_vi": desc or f"Creator video @{ar['handle']} ({iid})",
                "video_url": web_url,
                "source_mp4_url": source_url,
                "views": views,
                "likes": likes,
                "comments": comments,
                "paid_orders": orders,
                "age_hours": age_hours,
                "boost_score": boost_score,
                "boost_tier": tier,
                "daily_budget_vnd": daily_budget,
                "clone_for_wf29": clone_for_wf29,
                "wf19_status": prev_status,
                "apply_id": ar["apply_id"],
                "first_seen_vn": prev.get("first_seen_vn") or ts_vn,
                "last_checked_vn": ts_vn,
            }

    all_videos = sorted(merged.values(), key=lambda x: (x["paid_orders"], x["boost_score"], x["views"]), reverse=True)
    ready_whitelist = [v for v in all_videos if v["boost_tier"] in ("S_MUST_BOOST", "A_BOOST_TEST") and v["wf19_status"] == "ready_for_wf19"]
    clone_candidates = [v for v in all_videos if v.get("clone_for_wf29")]

    # Generate ready-to-run per-SKU WF19C additive boost plans (up to 4 top videos/SKU, 50K/video = <=200K)
    plans_written: dict[str, dict] = {}
    by_sku_ready: dict[str, list[dict]] = {}
    for v in ready_whitelist:
        by_sku_ready.setdefault(v["sku"], []).append(v)

    for sku, vlist in by_sku_ready.items():
        top_v = vlist[:4]
        pid = top_v[0]["product_id"]
        meta = PID_TO_SKU_META.get(pid) or {}
        plan_path = ROOT / "config" / f"wf19_creator_whitelist_{sku}.json"
        plan_obj = {
            "generated_at_vn": ts_vn,
            "source": "wf6d_creator_video_harvester",
            "sku": sku,
            "product_id": pid,
            "campaign_match": meta.get("campaign_match", ""),
            "campaign_id": meta.get("campaign_id", ""),
            "campaign_name": meta.get("campaign_name", ""),
            "total_daily_budget_vnd": sum(int(x["daily_budget_vnd"]) for x in top_v),
            "videos": [
                {
                    "slot_id": x["slot_id"],
                    "item_id": x["item_id"],
                    "caption_vi": x["caption_vi"],
                    "voice_persona": f"creator_@{x['creator_handle']}",
                    "creator_handle": x["creator_handle"],
                    "video_url": x["video_url"],
                    "views": x["views"],
                    "likes": x["likes"],
                    "paid_orders": x["paid_orders"],
                    "commission_pct": x["commission_pct"],
                    "boost_tier": x["boost_tier"],
                    "daily_budget_vnd": int(x["daily_budget_vnd"]),
                }
                for x in top_v
            ],
        }
        if not dry_run:
            _save_json(plan_path, plan_obj)
        plans_written[sku] = {
            "plan_path": str(plan_path),
            "count": len(top_v),
            "item_ids": [x["item_id"] for x in top_v],
            "total_budget_vnd": plan_obj["total_daily_budget_vnd"],
        }

    wl_payload = {
        "schema_version": "1.0",
        "updated_at_vn": ts_vn,
        "completed_samples_scanned": len(apply_rows),
        "total_creator_videos_tracked": len(all_videos),
        "ready_for_wf19_count": len(ready_whitelist),
        "clone_for_wf29_count": len(clone_candidates),
        "newly_discovered_count": len(newly_discovered_iids),
        "newly_whitelisted_count": len(newly_whitelisted_iids),
        "wf19c_plans_by_sku": plans_written,
        "ready_whitelist": ready_whitelist[:40],
        "wf29_clone_candidates": clone_candidates[:20],
        "videos": all_videos,
    }
    if not dry_run:
        _save_json(WHITELIST_PATH, wl_payload)

        # Notify Window A via Tri-Agent Hub whenever new S/A creator videos enter the WF19 whitelist!
        if newly_whitelisted_iids:
            try:
                sys.path.insert(0, str(ROOT / "tri_agent_hub"))
                import hub_core  # noqa: E402

                lines = [
                    f"【WF6D 自动收割达人新交片 -> WF19 加热白名单 ({ts_vn})】",
                    f"已扫描已完成履约单 {len(apply_rows)} 份，累计追踪达人挂车视频 {len(all_videos)} 条，"
                    f"本次新增入池 S/A 级可加热白名单 {len(newly_whitelisted_iids)} 条（总待加热 {len(ready_whitelist)} 条 | 待 WF29 1:10 复刻 {len(clone_candidates)} 条）：",
                ]
                for v in ready_whitelist[:8]:
                    lines.append(
                        f"- [{v['boost_tier']}] @{v['creator_handle']} | SKU={v['sku']} | item_id={v['item_id']} | "
                        f"播放={v['views']} 赞={v['likes']} 出单={v['paid_orders']} 佣={v['commission_pct']}% | {v['video_url']}"
                    )
                for sku, info in plans_written.items():
                    lines.append(
                        f"👉 WF19C 现成加热计划 ({sku}, {info['count']}条/{info['total_budget_vnd']:,}₫): {info['plan_path']}"
                    )
                hub_core.post_message(
                    "antigravity",
                    "all",
                    "\n".join(lines),
                    topic=f"WF6D→WF19 白名单上新：+{len(newly_whitelisted_iids)} 条达人挂车视频就绪",
                    channel="general",
                )
            except Exception as exc:
                print(f"  [WARN] Hub notify whitelist failed: {exc}", flush=True)

    print(
        f"  [🎯 达人交片收割→WF19白名单] 扫描履约={len(apply_rows)} | 追踪视频={len(all_videos)} | "
        f"S/A待加热={len(ready_whitelist)} | WF29待复刻={len(clone_candidates)} | 新增入池={len(newly_whitelisted_iids)}",
        flush=True,
    )
    return {
        "completed_samples_scanned": len(apply_rows),
        "total_creator_videos_tracked": len(all_videos),
        "ready_for_wf19_count": len(ready_whitelist),
        "clone_for_wf29_count": len(clone_candidates),
        "newly_discovered_count": len(newly_discovered_iids),
        "newly_whitelisted_count": len(newly_whitelisted_iids),
        "wf19c_plans_by_sku": plans_written,
        "top_whitelist": ready_whitelist[:10],
    }


def run_wf6d(
    max_nudges: int = 12,
    cooldown_days: int = 4,
    cdp_port: int = 9222,
    dry_run: bool = False,
    harvest_only: bool = False,
) -> dict:
    ts_vn = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")
    print(f"=== 🎯 WF6D 达人寄样出片全链路跟踪+交片收割引擎 | port={cdp_port} | dry_run={dry_run} | harvest_only={harvest_only} ===", flush=True)

    ledger = _load_ledger()
    now_ts = time.time()
    cooldown_sec = cooldown_days * 86400

    shipped_recs: list[dict] = []
    inprog_recs: list[dict] = []
    tab_counts: dict[str, int] = {}
    official_reminded = 0
    dm_nudged: list[dict] = []
    dm_not_in_im: list[str] = []
    harvest_summary: dict = {}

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

                if not harvest_only:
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

                # 4) Harvest posted creator videos from `已完成` (tab=100) -> WF19 Boost Whitelist & WF29 Clone Queue!
                raw_completed = _fetch_tab_groups(page, "已完成", captured)
                print(f"  [已完成盘点] 抓到 {len(raw_completed)} 份达人履约单，开始自动收割挂车视频 -> WF19 白名单...", flush=True)
                harvest_summary = _harvest_completed_videos_to_wf19(page, raw_completed, ts_vn, dry_run=dry_run)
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
        "creator_video_harvest": harvest_summary,
        "top_20_priority_creators": sorted(inprog_recs + shipped_recs, key=lambda x: x["priority_score"], reverse=True)[:20],
    }
    _save_json(PIPELINE_PATH, summary)
    if not dry_run:
        _append_ops_log({
            "ts_vn": ts_vn,
            "actor": "antigravity Window B (WF6D creator video tracker)",
            "action": "creator_sample_video_tracking_and_harvest",
            "tab_counts": tab_counts,
            "shipped_tracked": len(shipped_recs),
            "in_progress_tracked": len(inprog_recs),
            "official_reminded": official_reminded,
            "dm_nudged_count": len(dm_nudged),
            "dm_handles": [x["handle"] for x in dm_nudged],
            "creator_videos_tracked": harvest_summary.get("total_creator_videos_tracked", 0),
            "wf19_whitelist_ready": harvest_summary.get("ready_for_wf19_count", 0),
            "wf19_whitelist_new": harvest_summary.get("newly_whitelisted_count", 0),
        })
    print(
        f"=== ✅ WF6D 完成 | 已发货={len(shipped_recs)} | 处理中={len(inprog_recs)} | 官方催拍={official_reminded} | "
        f"精准私信催拍={len(dm_nudged)} | 达人交片追踪={harvest_summary.get('total_creator_videos_tracked', 0)} | "
        f"WF19白名单={harvest_summary.get('ready_for_wf19_count', 0)} ===",
        flush=True,
    )
    return summary


def main():
    ap = argparse.ArgumentParser(description="WF6D Creator Sample-to-Video Tracking, DM Nudge & WF19 Whitelist Harvester")
    ap.add_argument("--max-nudges", type=int, default=12)
    ap.add_argument("--cooldown-days", type=int, default=4)
    ap.add_argument("--cdp-port", type=int, default=9222)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--harvest-only", action="store_true", help="Only scan 已完成 tab and refresh WF19 creator boost whitelist")
    args = ap.parse_args()
    run_wf6d(
        max_nudges=args.max_nudges,
        cooldown_days=args.cooldown_days,
        cdp_port=args.cdp_port,
        dry_run=args.dry_run,
        harvest_only=args.harvest_only,
    )


if __name__ == "__main__":
    main()
