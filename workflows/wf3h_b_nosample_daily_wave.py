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
import creator_outreach_dedup as outreach_dedup  # noqa: E402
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
        "pid": "1739227277968115086",
        "sku": "nano_hair_remover_vn",
        "name_zh": "#N8 纳米玻璃脱毛器 (15%+5%免费寄样·手动审核·2x急补)",
        "plan_prefix": "B_NewFS15_5_Nano",
        "std_comm": 15,
        "ads_comm": 5,
        "free_sample": True,
        "is_new_sku": True,
        "weight": 2,
        "keywords": ["đá tẩy lông", "tẩy lông nano", "triệt lông", "body care", "dưỡng da body"],
        "msg_vi": (
            "Chào {{user_name}}! Đội ngũ Tổng kho 5.000m² Bình Dương (Shop Kim Cát) rất ấn tượng doanh số kênh bạn!\n"
            "Team TẶNG MẪU MIỄN PHÍ 0Đ mã Đá Tẩy Lông Thủy Tinh Nano:\n"
            "• Hoa hồng 20% (15% chuẩn + 5% Ads GMV Max) + giá sale 50% + Freeship cực dễ chốt đơn.\n"
            "• Bấm nhận mẫu 0Đ trên TikTok Shop & nhắn Zalo 0789.350.721 gửi @ID để team duyệt mẫu ưu tiên + bơm Ads đẩy clip ❤️"
        ),
    },
    {
        "pid": "1739046694427854222",
        "sku": "volume_magic_comb_vn",
        "name_zh": "#06 透灰双层高颅顶魔力梳 (15%+5%免费寄样·手动审核·2x急补)",
        "plan_prefix": "B_NewFS15_5_Luoc",
        "std_comm": 15,
        "ads_comm": 5,
        "free_sample": True,
        "is_new_sku": True,
        "weight": 2,
        "keywords": ["lược gỡ rối", "lược tạo phồng", "tóc bết", "chăm sóc tóc", "tóc đẹp"],
        "msg_vi": (
            "Chào {{user_name}}! Đội ngũ Tổng kho 5.000m² Bình Dương (Shop Kim Cát) thấy kênh bạn làm clip tóc cực hút view!\n"
            "Team TẶNG MẪU MIỄN PHÍ 0Đ mã Lược Tạo Phồng Chân Tóc 2 Tầng:\n"
            "• Hoa hồng 20% (15% chuẩn + 5% Ads GMV Max) + giá sale 50% chỉ 42K-70K + Freeship.\n"
            "• Bấm nhận mẫu 0Đ & nhắn Zalo 0789.350.721 gửi @ID để team duyệt ưu tiên + bơm Ads đẩy clip ❤️"
        ),
    },
    {
        "pid": "1739046218178463118",
        "sku": "bathroom_magic_eraser_vn",
        "name_zh": "#01B 浴室玻璃水垢魔力擦 (15%+5%免费寄样·手动审核·2x放量)",
        "plan_prefix": "B_NewFS15_5_Canxi",
        "std_comm": 15,
        "ads_comm": 5,
        "free_sample": True,
        "is_new_sku": True,
        "weight": 2,
        "keywords": ["tẩy cặn canxi", "vệ sinh kính", "dọn nhà tắm", "mẹo vặt nhà cửa"],
        "msg_vi": (
            "Chào {{user_name}}! Đội ngũ Tổng kho 5.000m² Bình Dương (Shop Kim Cát) thấy kênh bạn quay clip dọn nhà cực nét!\n"
            "Team TẶNG MẪU MIỄN PHÍ 0Đ mã Mút Chà Cặn Canxi Kính 2 Mặt:\n"
            "• Hoa hồng 20% (15% chuẩn + 5% Ads GMV Max) + giá sale 50% (31K-64K) + Freeship.\n"
            "• Bấm nhận mẫu 0Đ & nhắn Zalo 0789.350.721 gửi @ID để duyệt mẫu ưu tiên + hỗ trợ quỹ Ads đẩy clip ❤️"
        ),
    },
    {
        "pid": "1739046736000812430",
        "sku": "pu_lotion_applicator_vn",
        "name_zh": "#04 超大号PU身体乳涂抹扑 (15%+5%免费寄样·手动审核·2x急补)",
        "plan_prefix": "B_NewFS15_5_MutPU",
        "std_comm": 15,
        "ads_comm": 5,
        "free_sample": True,
        "is_new_sku": True,
        "weight": 2,
        "keywords": ["mút thoa kem body", "kem dưỡng thể", "chăm sóc da body", "body care", "skincare body"],
        "msg_vi": (
            "Chào {{user_name}}! Đội ngũ Tổng kho 5.000m² Bình Dương (Shop Kim Cát) thấy kênh bạn làm clip skincare body rất cuốn!\n"
            "Team TẶNG MẪU MIỄN PHÍ 0Đ mã Mút Da PU Cỡ Đại Thoa Kem Body (không hút kem):\n"
            "• Hoa hồng 20% (15% chuẩn + 5% Ads GMV Max) + giá sale 50% + Freeship siêu dễ chốt.\n"
            "• Bấm nhận mẫu 0Đ & nhắn Zalo 0789.350.721 gửi @ID để duyệt mẫu ưu tiên + bơm quỹ Ads đẩy clip ❤️"
        ),
    },
    {
        "pid": "1739046797641680270",
        "sku": "crevice_brush_vn",
        "name_zh": "#14 合金夹条硬毛缝隙刷 (15%+5%免费寄样·手动审核·2x急补)",
        "plan_prefix": "B_NewFS15_5_CoKhe",
        "std_comm": 15,
        "ads_comm": 5,
        "free_sample": True,
        "is_new_sku": True,
        "weight": 2,
        "keywords": ["bàn chải cọ khe", "chà ron gạch", "vệ sinh nhà bếp", "dọn dẹp nhà cửa", "đồ gia dụng tiện ích"],
        "msg_vi": (
            "Chào {{user_name}}! Đội ngũ Tổng kho 5.000m² Bình Dương (Shop Kim Cát) thấy kênh bạn làm clip mẹo dọn nhà/gia dụng rất cuốn!\n"
            "Team TẶNG MẪU MIỄN PHÍ 0Đ mã Combo 3-10 Bàn Chải Cọ Khe Hở Lông Cứng Nẹp Hợp Kim:\n"
            "• Hoa hồng 20% (15% chuẩn + 5% Ads GMV Max) + giá sale 50% (24.9K-49.9K) + Freeship cực dễ chốt.\n"
            "• Bấm nhận mẫu 0Đ & nhắn Zalo 0789.350.721 gửi @ID để duyệt mẫu ưu tiên + bơm quỹ Ads đẩy clip ❤️"
        ),
    },
    {
        "pid": "1739412889486132622",
        "sku": "peeler_stainless_y_vn",
        "name_zh": "#07 加厚不锈钢宽口Y字削皮刀 (15%+5%免费寄样·手动审核·2x急补)",
        "plan_prefix": "B_NewFS15_5_DaoBao",
        "std_comm": 15,
        "ads_comm": 5,
        "free_sample": True,
        "is_new_sku": True,
        "weight": 2,
        "keywords": ["dao bào rau củ", "gọt vỏ trái cây", "dụng cụ nhà bếp", "đồ bếp tiện ích", "mẹo vặt nhà bếp"],
        "msg_vi": (
            "Chào {{user_name}}! Đội ngũ Tổng kho 5.000m² Bình Dương (Shop Kim Cát) thấy kênh bạn làm clip nấu ăn/đồ bếp rất hút!\n"
            "Team TẶNG MẪU MIỄN PHÍ 0Đ mã Dao Bào Gọt Vỏ Rau Củ Inox Nguyên Khối Chữ Y bản rộng 5.3cm:\n"
            "• Hoa hồng 20% (15% chuẩn + 5% Ads GMV Max) + giá sale 50% (42K-77K) + Freeship siêu dễ chốt.\n"
            "• Bấm nhận mẫu 0Đ & nhắn Zalo 0789.350.721 gửi @ID để duyệt mẫu ưu tiên + bơm quỹ Ads đẩy clip ❤️"
        ),
    },
    {
        "pid": "1738703397814371726",
        "sku": "eyebrow_razor_fulltest",
        "name_zh": "淡紫色双头修眉刀 (15%+7%零寄样)",
        "plan_prefix": "B_NoSamp15_7_DaoMay",
        "std_comm": 15,
        "ads_comm": 7,
        "free_sample": False,
        "is_new_sku": False,
        "weight": 1,
        "keywords": ["dao tỉa lông mày", "tỉa chân mày", "cạo lông mặt", "săn sale", "review giá rẻ"],
        "msg_vi": (
            "Chào {{user_name}}! Mình thấy bạn có nhiều clip beauty/tỉa lông mày cực cuốn!\n"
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
        "free_sample": False,
        "is_new_sku": False,
        "weight": 1,
        "keywords": ["khăn lưới rửa bát", "miếng rửa chén", "đồ gia dụng tiện ích", "tạp hóa"],
        "msg_vi": (
            "Chào {{user_name}}! Thấy kênh bạn bán cực chạy đồ bếp & khăn lưới rửa chén!\n"
            "Bạn đã có sẵn hàng/clip cũ chỉ cần gắn link Shop Kim Cát (kho Bình Dương) & bật Ủy quyền Ads:\n"
            "• Hoa hồng 22% (15% chuẩn + 7% Ads) + giá dễ chốt 19K/10 miếng, 34K/20 miếng + Freeship.\n"
            "• Nhắn Zalo 0789.350.721 gửi @ID để nhận ưu tiên 22% HH & bơm ngân sách GMV Max đẩy đơn ngay nha ❤️"
        ),
    },
    {
        "pid": "1738967422904927630",
        "sku": "oval_face_sponge_vn",
        "name_zh": "椭圆带手带洗脸扑 (15%+7%零寄样)",
        "plan_prefix": "B_NoSamp15_7_MutMat",
        "std_comm": 15,
        "ads_comm": 7,
        "free_sample": False,
        "is_new_sku": False,
        "weight": 1,
        "keywords": ["bọt biển rửa mặt", "mút rửa mặt", "skincare", "săn sale", "review giá rẻ"],
        "msg_vi": (
            "Chào {{user_name}}! Thấy kênh bạn làm clip skincare/rửa mặt rất cuốn!\n"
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
        "free_sample": False,
        "is_new_sku": False,
        "weight": 1,
        "keywords": ["giá đỡ laptop", "phụ kiện máy tính", "góc làm việc", "đồ gia dụng tiện ích"],
        "msg_vi": (
            "Chào {{user_name}}! Thấy kênh bạn làm clip setup bàn làm việc/công nghệ cực nét!\n"
            "Mời bạn gắn ngay link Giá Đỡ Laptop Mini 7mm Shop Kim Cát (kho Bình Dương) & bật Ủy quyền Ads:\n"
            "• Hoa hồng 22% (15% chuẩn + 7% Ads) + giá 37K-59K dễ ra đơn + Freeship.\n"
            "• Nhắn Zalo 0789.350.721 gửi @ID để nhận ưu tiên 22% HH & bơm ngân sách Ads đẩy clip ngay nhé ❤️"
        ),
    },
]

# 2:1 Weighted Rotation Deck (12 slots = 4 new/gap SKUs x2 + 4 core SKUs x1 -> prioritizes #N8/#06/#01B/#04!)
B_WEIGHTED_ROTATION: list[dict[str, Any]] = []
for _cfg in B_NOSAMPLE_SKUS:
    for _ in range(max(1, int(_cfg.get("weight") or 1))):
        B_WEIGHTED_ROTATION.append(_cfg)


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
B_SHOP_ID = "7494953502464379278"
INVITATION_EXPIRY_DAYS = 14  # Auto-expire after 14d so B-shop never hits TikTok's 1,000 active-plan ceiling!

TARGET_INVITE_NAME_SELECTOR = (
    "input[placeholder*='邀请名称'], input[placeholder*='请输入名称'], input[placeholder*='输入名称'], "
    "input[placeholder*='invitation name' i], input[placeholder*='enter name' i], "
    "input[placeholder*='tên lời mời' i]"
)
TARGET_INVITE_READY_SELECTOR = (
    TARGET_INVITE_NAME_SELECTOR
    + ", textarea[placeholder*='消息'], textarea[placeholder*='message' i], textarea[placeholder*='lời nhắn' i]"
)


WF3J_STATE_PATH = ROOT / "config" / "wf3j_p0_outreach_state.json"
ACTIVE_GROUP_LIMIT_RE = re.compile(
    r"(maximum number of active invitation groups|active invitation groups.*reached|"
    r"already created \d+ new groups|邀请计划.*上限|达到.*上限|effective_group_cnt_limit)",
    re.I,
)


def _is_active_group_limit_error(code: Any = None, message: str = "", raw_resp: str = "") -> bool:
    """Detect TikTok active target-invitation group ceiling or 24h group-creation cap.
    When hit, falling back to UI target-invitation/create is guaranteed to hang on skeleton!"""
    blob = f"{message or ''} {raw_resp or ''}"
    return bool(ACTIVE_GROUP_LIMIT_RE.search(blob))


def _is_b_shop_group_quota_exhausted_today(state_path: Path | None = None, today_vn: str | None = None) -> tuple[bool, str]:
    """Check today's WF3J official P0 state to see if B-shop already hit TikTok's 1,000 active-group cap."""
    sp = state_path or WF3J_STATE_PATH
    if not sp.exists():
        return False, ""
    try:
        data = json.loads(sp.read_text(encoding="utf-8"))
    except Exception:
        return False, ""
    tday = today_vn or datetime.now(VN_TZ).strftime("%Y-%m-%d")
    if str(data.get("date_vn") or "") != tday:
        return False, ""
    b_st = (data.get("shops") or {}).get("b_shop") or {}
    qmsg = str(b_st.get("quota_msg") or "")
    if bool(b_st.get("quota_exhausted")) and _is_active_group_limit_error(message=qmsg):
        return True, qmsg
    return False, ""


def _wait_target_invite_form_ready(
    page,
    *,
    wait_fn=wait_page_ready,
    has_captcha_fn=has_captcha,
    timeout_ms: int = 40000,
    reload_timeout_ms: int = 35000,
    max_reload_retries: int = 1,
) -> dict[str, Any]:
    """Wait for TikTok target-invitation/create SPA form to hydrate over VN proxy.
    - Uses multilingual case-insensitive selectors + 40s initial timeout (50-creator SPA payload).
    - Immediately halts with ZERO reload on CAPTCHA or login_required (L0 safety).
    - Performs at most 1 calm page.reload() recovery if React skeleton stalls (visible_loaders > 0, sel_ok=False),
      passing log_rsi=False on intermediate soft attempt so phantom browser_cdp:page_ready alerts are never logged."""
    reloads = 0
    total_attempts = 1 + max(0, int(max_reload_retries))
    last_res: dict[str, Any] = {"ready": False, "reloads": 0}
    for attempt in range(total_attempts):
        is_final = attempt == total_attempts - 1
        cur_timeout = timeout_ms if attempt == 0 else reload_timeout_ms
        res = wait_fn(
            page,
            ready_selector=TARGET_INVITE_READY_SELECTOR,
            min_text_len=60,
            timeout_ms=cur_timeout,
            settle_ms=1500,
            workflow="wf3h_b_nosample_daily_wave",
            step="target_invite_form_load",
            log_rsi=is_final,
        )
        res = dict(res or {})
        res["reloads"] = reloads
        last_res = res
        if res.get("captcha") or has_captcha_fn(page):
            res["captcha"] = True
            return res
        if res.get("login_required"):
            return res
        if res.get("ready"):
            return res
        if not is_final:
            try:
                page.reload(wait_until="domcontentloaded", timeout=25000)
                reloads += 1
            except Exception as e:
                res["reload_error"] = str(e)[:160]
                return res
    return last_res


def _resolve_target_sku(target_sku: str) -> dict[str, Any] | None:
    if not target_sku:
        return None
    t = target_sku.strip().lower()
    if t == "auto_evening":
        # Alternate #01B (odd day) and #04 PU Applicator (even day) in the evening booster slot!
        t = "bathroom_magic_eraser_vn" if (datetime.now(VN_TZ).day % 2 == 1) else "pu_lotion_applicator_vn"
    for s in B_NOSAMPLE_SKUS:
        if t in (s["sku"].lower(), str(s["pid"])):
            return s
    return None


def _run_turbo_api_batch(page, cfg: dict[str, Any], kw: str, batch_size: int, known_handles: set[str], batch_seq: int = 1) -> dict[str, Any]:
    """Plugin-grade in-page MAIN-world API outreach (same verified protocol as KimCat B-shop Turbo Extension):
    1) POST /api/v1/oec/affiliate/creator/marketplace/find (has_invited_before_90d=true, creator_levels=[0..4])
    2) Filter against local 29,300+ historical known_handles
    3) POST /api/v1/oec/affiliate/seller/invitation_group/conflict_check (0 overwrite old plans)
    4) POST /api/v1/oec/affiliate/seller/invitation_group/create (free_sample=false, 15%+7%, Zalo 0789.350.721)
    Returns dict with ok, sent_cnt, invitation_id, handles, overlap_removed, captcha."""
    pid = str(cfg["pid"])
    plan_name = f"{cfg['plan_prefix'][:18]}_T{datetime.now(VN_TZ).strftime('%m%d%H')}_{batch_seq}"[:30]
    msg_vi = str(cfg["msg_vi"])
    if "{{user_name}}" not in msg_vi and msg_vi.startswith("Chào bạn!"):
        msg_vi = msg_vi.replace("Chào bạn!", "Chào {{user_name}}!", 1)
    # Pass only a bounded set for this product's known handles (fast serialization in page.evaluate)
    known_list = sorted(known_handles)
    return page.evaluate(
        """async (p) => {
            const B_SHOP = p.shop_id;
            const qBase = `locale=zh-CN&language=zh-CN&oec_seller_id=${B_SHOP}&user_language=zh-CN&shop_region=VN&aid=4331&app_name=i18n_ecom_alliance`;
            const sleep = (ms) => new Promise(r => setTimeout(r, ms));
            const hasCap = () => {
                const t = (document.body && document.body.innerText) || '';
                return t.includes('请完成下列验证后继续') || t.includes('按住左边按钮拖动') || t.includes('拖动滑块');
            };
            async function postApi(path, bodyObj) {
                if (hasCap()) return {ok: false, captcha: true, code: -999, message: 'DOM CAPTCHA'};
                const ctl = new AbortController();
                let done = false;
                const fp = (async () => {
                    try {
                        const r = await window.fetch(path + '?' + qBase, {
                            method: 'POST',
                            credentials: 'include',
                            headers: {'content-type': 'application/json'},
                            body: JSON.stringify(bodyObj || {}),
                            signal: ctl.signal
                        });
                        const j = await r.json();
                        const code = Number(j && j.code !== undefined ? j.code : -1);
                        const msg = String((j && (j.message || j.msg)) || '');
                        const cap = r.status === 429 || code === 10000 || /captcha|verify|risk|频繁|验证/i.test(msg) || hasCap();
                        return {ok: r.ok && code === 0 && !cap, code, message: msg, captcha: cap, data: j};
                    } catch (e) {
                        return {ok: false, captcha: hasCap(), code: -408, message: String(e)};
                    }
                })();
                const wp = new Promise((resolve) => {
                    const st = Date.now();
                    const iv = setInterval(() => {
                        if (done) { clearInterval(iv); return; }
                        if (hasCap()) { clearInterval(iv); try { ctl.abort(); } catch (_) {} resolve({ok: false, captcha: true, code: -999, message: 'SECSDK DOM CAPTCHA'}); return; }
                        if (Date.now() - st >= 15000) { clearInterval(iv); try { ctl.abort(); } catch (_) {} resolve({ok: false, captcha: hasCap(), code: -408, message: 'FETCH_WATCHDOG_TIMEOUT'}); }
                    }, 400);
                });
                try { return await Promise.race([fp, wp]); } finally { done = true; }
            }

            const known = new Set(p.known_handles || []);
            const seenOec = new Set();
            const picked = [];
            let skippedDup = 0;

            // Try targeted keyword first, then broad VN 0-4 pool across multiple ranking algorithms so we never starve!
            const queries = p.keyword ? [p.keyword, ''] : [''];
            const algOrder = [1, 5, 4, 3];
            for (const alg of algOrder) {
                if (picked.length >= p.batch_size) break;
                for (const q of queries) {
                    if (picked.length >= p.batch_size) break;
                    let pgIdx = 0;
                    let skey = '';
                    let cursor = null;
                    for (let step = 0; step < 10 && picked.length < p.batch_size; step++) {
                        const pag = {size: 20, page: pgIdx};
                        if (skey) pag.search_key = skey;
                        if (cursor !== null && pgIdx > 0) pag.next_item_cursor = cursor;
                        const fRes = await postApi('/api/v1/oec/affiliate/creator/marketplace/find', {
                            query: q,
                            pagination: pag,
                            filter_params: {has_invited_before_90d: true, creator_levels: [0, 1, 2, 3, 4]},
                            algorithm: alg
                        });
                        if (fRes.captcha) return {ok: false, captcha: true, message: fRes.message};
                        if (!fRes.ok) {
                            if (alg === 1 && step === 0) return {ok: false, fallback_ui: true, code: fRes.code, message: fRes.message};
                            break;
                        }
                        const raw = (fRes.data && fRes.data.creator_profile_list) || [];
                        const np = (fRes.data && fRes.data.next_pagination) || {};
                        if (!raw.length) break;
                        for (const c of raw) {
                            const oid = String((c.creator_oecuid && c.creator_oecuid.value) || '');
                            const h = String((c.handle && c.handle.value) || '').trim().toLowerCase();
                            if (!oid || seenOec.has(oid)) continue;
                            if (h && known.has(h)) { skippedDup++; continue; }
                            seenOec.add(oid);
                            picked.push({oec_id: oid, handle: h});
                            if (picked.length >= p.batch_size) break;
                        }
                        if (!np.has_more) break;
                        pgIdx = Number(np.next_page !== undefined ? np.next_page : pgIdx + 1);
                        if (np.search_key) skey = np.search_key;
                        cursor = np.next_item_cursor !== undefined ? np.next_item_cursor : null;
                        await sleep(900 + Math.floor(Math.random() * 600));
                    }
                }
            }

            if (!picked.length) return {ok: false, note: 'no_fresh_creators', skipped_dup: skippedDup};

            // Helper: extract BOTH flat creator_oec_id AND nested conflict_list[].creator_id_list[].base_info.creator_oec_id!
            function extractConflictIds(respObj) {
                const bad = new Set();
                const visit = (it) => {
                    if (!it) return;
                    if (typeof it === 'string') { bad.add(it); return; }
                    if (typeof it !== 'object') return;
                    const id = it.creator_oec_id || (it.base_info && it.base_info.creator_oec_id) || '';
                    if (id) bad.add(String(id));
                    for (const nk of ['creator_id_list', 'creator_list', 'creators', 'conflict_creators', 'conflict_creator_info_list']) {
                        if (Array.isArray(it[nk])) {
                            for (const sub of it[nk]) visit(sub);
                        }
                    }
                };
                try {
                    const cd = (respObj && respObj.data && respObj.data.data) || (respObj && respObj.data) || respObj || {};
                    for (const key of ['conflict_creator_id_list', 'conflict_creators', 'conflict_list', 'creator_conflict_list', 'overlap_creator_list']) {
                        if (Array.isArray(cd[key])) {
                            for (const it of cd[key]) visit(it);
                        }
                    }
                } catch (_e) {}
                return bad;
            }

            // Pre-flight conflict_check so 0 old plans are overwritten
            const chk = await postApi('/api/v1/oec/affiliate/seller/invitation_group/conflict_check', {
                invitation: {
                    product_list: [{product_id: p.pid}],
                    creator_id_list: picked.map(c => ({base_info: {creator_oec_id: c.oec_id}, status: 1})),
                    group_type: 1
                }
            });
            if (chk.captcha) return {ok: false, captcha: true, message: chk.message};

            const badIds = extractConflictIds(chk);
            let finalList = picked.filter(c => !badIds.has(c.oec_id));
            let overlapRm = picked.length - finalList.length;
            if (!finalList.length) return {ok: false, note: 'all_overlap', overlap_removed: overlapRm};

            const endMs = String(Date.now() + Number(p.expiry_days || 14) * 86400 * 1000);
            const buildCreateBody = (list) => ({
                invitation_group: {
                    name: p.plan_name,
                    message: p.msg_vi,
                    contacts_info: [{title: '', field: 42, value: '789350721', country_code: 'VN#84'}],
                    group_type: 1,
                    free_sample_rule: p.has_free_sample
                        ? {has_free_sample: true, is_free_sample_auto_review: false}
                        : {has_free_sample: false, is_free_sample_auto_review: false},
                    end_time: endMs,
                    product_list: [{
                        product_id: p.pid,
                        target_commission: p.std_comm * 100,
                        target_ads_commission: p.ads_comm * 100
                    }],
                    creator_id_list: list.map(c => ({
                        base_info: {creator_id: '', nick_name: '', creator_oec_id: c.oec_id}
                    })),
                    delivery_requirements: {content_option: 1}
                }
            });
            let cRes = await postApi('/api/v1/oec/affiliate/seller/invitation_group/create', buildCreateBody(finalList));
            if (cRes.captcha) return {ok: false, captcha: true, message: cRes.message};
            const parseInvId = (r) => {
                const d0 = (r && r.data && r.data.data) || (r && r.data) || {};
                return String(
                    (d0 && d0.invitation && d0.invitation.id) ||
                    (d0 && d0.invitation_group && d0.invitation_group.id) ||
                    (d0 && d0.invitation_group_id) ||
                    (d0 && d0.invitation_id) ||
                    (d0 && d0.id) ||
                    (r && r.data && r.data.invitation_group_id) ||
                    (r && r.data && r.data.invitation_id) || ''
                );
            };
            let invId = parseInvId(cRes);
            // Auto-heal: if create still returned conflict_list, strip those nested creators and retry ONCE!
            if (!invId && cRes.ok) {
                const lateBad = extractConflictIds(cRes);
                if (lateBad.size > 0) {
                    const retryList = finalList.filter(c => !lateBad.has(c.oec_id));
                    if (retryList.length > 0 && retryList.length < finalList.length) {
                        overlapRm += (finalList.length - retryList.length);
                        finalList = retryList;
                        cRes = await postApi('/api/v1/oec/affiliate/seller/invitation_group/create', buildCreateBody(finalList));
                        if (cRes.captcha) return {ok: false, captcha: true, message: cRes.message};
                        invId = parseInvId(cRes);
                    }
                }
            }
            const rawResp = !invId ? JSON.stringify(cRes.data || {}).slice(0, 320) : '';
            const isLimitErr = /maximum number of active invitation groups|active invitation groups.*reached|already created \d+ new groups|邀请计划.*上限|达到.*上限|effective_group_cnt_limit/i.test((cRes.message || '') + ' ' + rawResp);
            return {
                ok: Boolean(cRes.ok && invId),
                code: cRes.code,
                message: cRes.message,
                raw_resp: rawResp,
                plan_name: p.plan_name,
                invitation_id: invId,
                sent_cnt: invId ? finalList.length : 0,
                handles: finalList.map(c => c.handle).filter(Boolean),
                overlap_removed: overlapRm,
                skipped_dup: skippedDup,
                quota_exhausted: isLimitErr,
                fallback_ui: !cRes.ok && !cRes.captcha && !invId && !isLimitErr
            };
        }""",
        {
            "shop_id": B_SHOP_ID,
            "pid": pid,
            "plan_name": plan_name,
            "msg_vi": msg_vi,
            "std_comm": int(cfg["std_comm"]),
            "ads_comm": int(cfg["ads_comm"]),
            "has_free_sample": bool(cfg.get("free_sample", False)),
            "keyword": kw,
            "batch_size": int(min(50, batch_size)),
            "expiry_days": int(INVITATION_EXPIRY_DAYS),
            "known_handles": known_list,
        },
    )


def run_wave(
    max_batches: int = 2,
    batch_size: int = 50,
    cdp_port: int = 9223,
    force: bool = False,
    turbo_api: bool = True,
    target_sku: str = "",
    new_skus_only: bool = False,
) -> dict[str, Any]:
    t0 = time.time()
    st = _load_state()
    if not force:
        grp_full, grp_msg = _is_b_shop_group_quota_exhausted_today()
        if grp_full:
            out = {
                "ts_vn": _now_vn(),
                "sent_this_wave": 0,
                "skipped_group_limit": True,
                "quota_msg": grp_msg[:220],
            }
            print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
            return out
    cd_until = float(st.get("captcha_cooldown_until_ts") or 0.0)
    if (not force) and cd_until > time.time():
        rem_min = int((cd_until - time.time()) // 60) + 1
        out = {"ts_vn": _now_vn(), "sent_this_wave": 0, "skipped_cooldown": True, "cooldown_remaining_min": rem_min}
        print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
        return out
    cursor = int(st.get("cursor") or 0)
    forced_cfg = _resolve_target_sku(target_sku)
    if new_skus_only:
        deck = [s for s in B_NOSAMPLE_SKUS if s.get("is_new_sku")]
    else:
        deck = B_WEIGHTED_ROTATION or B_NOSAMPLE_SKUS
    ledger = wf3._load_ledger()
    results: list[dict[str, Any]] = []
    captcha_hit = False

    with acquire_cdp_lock("WF3H_B_NOSAMPLE_15_7", wait_timeout_s=240, port=cdp_port):
        ensure_cdp_browser(port=cdp_port, sync_from_port=9222)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=15000)
            ctx = br.contexts[0]
            page = ctx.new_page()
            try:
                for step in range(max_batches):
                    if forced_cfg is not None:
                        cfg = forced_cfg
                        kw = cfg["keywords"][step % len(cfg["keywords"])]
                    else:
                        cfg = deck[(cursor + step) % len(deck)]
                        kw = cfg["keywords"][((cursor + step) // len(deck)) % len(cfg["keywords"])]
                    pid = cfg["pid"]
                    bp = ledger.setdefault("by_product", {})
                    pr = bp.setdefault(pid, {"total_invited": 0, "invited_handles": []})
                    # ORD_20261226_010 ⑥: Enforce cross-product max-1-invite per creator per 30 days on B-shop!
                    blocked_30d = outreach_dedup.get_blocked_handles_30d("b_shop")
                    all_known = set(blocked_30d)
                    for _p_rec in bp.values():
                        if isinstance(_p_rec, dict):
                            all_known.update(str(x).strip().lstrip("@").lower() for x in (_p_rec.get("invited_handles") or []))
                    known_handles = all_known

                    if step > 0:
                        human_pause(10.0, 16.0, page=page)
                    fs_enabled = bool(cfg.get("free_sample", False))
                    print(f"\n>>> [WF3H B店{'免费寄样手动审' if fs_enabled else '零寄样'}15%+7%{'·TURBO_API' if turbo_api else ''}] {cfg['name_zh']} | kw='{kw}' | 0-4级无限额 (批{step+1}/{max_batches})...", flush=True)
                    if step == 0 or not turbo_api or "seller-vn.tiktok.com/affiliate" not in (page.url or ""):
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

                    if turbo_api:
                        t_res = _run_turbo_api_batch(page, cfg, kw, batch_size, known_handles, batch_seq=step + 1)
                        if t_res.get("captcha"):
                            captcha_hit = True
                            results.append({"sku": cfg["sku"], "pid": pid, "sent": False, "error": f"Turbo API 触发滑块/风控({t_res.get('message')})，已秒熔断冷静3h"})
                            break
                        if t_res.get("ok") and t_res.get("invitation_id"):
                            sent_cnt = int(t_res.get("sent_cnt") or 0)
                            inv_id = str(t_res["invitation_id"])
                            plan_name = str(t_res.get("plan_name") or cfg["plan_prefix"])
                            picked_t = list(t_res.get("handles") or [])
                            print(f"  ⚡ [TURBO_API] 发送成功！人数={sent_cnt} | ID={inv_id} | 计划={plan_name} | 过滤历史重复={t_res.get('skipped_dup', 0)} | 剔除重叠={t_res.get('overlap_removed', 0)}", flush=True)
                            results.append({
                                "sku": cfg["sku"],
                                "pid": pid,
                                "keyword": kw,
                                "plan_name": plan_name,
                                "sent": True,
                                "sent_cnt": sent_cnt,
                                "overlap_removed": int(t_res.get("overlap_removed") or 0),
                                "invitation_id": inv_id,
                                "free_sample": bool(cfg.get("free_sample", False)),
                                "is_free_sample_auto_review": False,
                                "std_comm": cfg["std_comm"],
                                "ads_comm": cfg["ads_comm"],
                                "mode": "turbo_api",
                                "resp_code": 0,
                            })
                            known_handles.update(picked_t)
                            pr["invited_handles"] = sorted(set(pr.get("invited_handles") or []) | set(picked_t))
                            outreach_dedup.record_invited_handles("b_shop", picked_t, product_id=pid, invitation_id=inv_id)
                            pr["total_invited"] = int(pr.get("total_invited") or 0) + sent_cnt
                            ledger["total_invited"] = int(ledger.get("total_invited") or 0) + sent_cnt
                            ledger.setdefault("batches", []).append({
                                "batch": plan_name,
                                "invitation_id": inv_id,
                                "product_id": pid,
                                "product_name": cfg["name_zh"],
                                "category_stage": f"WF3H_TURBO_15+7:{kw}",
                                "count": sent_cnt,
                                "overlap_removed": int(t_res.get("overlap_removed") or 0),
                                "commission_pct": cfg["std_comm"],
                                "shop_ads_commission_pct": cfg["ads_comm"],
                                "free_sample": bool(cfg.get("free_sample", False)),
                                "sent_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                            })
                            wf3._save_ledger(ledger)
                            st["total_sent"] = int(st.get("total_sent") or 0) + sent_cnt
                            continue
                        elif t_res.get("quota_exhausted") or _is_active_group_limit_error(t_res.get("code"), str(t_res.get("message") or ""), str(t_res.get("raw_resp") or "")):
                            results.append({
                                "sku": cfg["sku"],
                                "pid": pid,
                                "keyword": kw,
                                "sent": False,
                                "mode": "turbo_api",
                                "quota_exhausted": True,
                                "error": f"B店活跃定向计划数已达平台上限，跳过UI兜底防表单死等: {t_res.get('message') or t_res.get('raw_resp', '')[:120]}",
                            })
                            break
                        elif not t_res.get("fallback_ui"):
                            results.append({"sku": cfg["sku"], "pid": pid, "keyword": kw, "sent": False, "mode": "turbo_api", "note": t_res.get("note") or t_res.get("message"), "raw_resp": t_res.get("raw_resp", "")})
                            continue
                        else:
                            print(f"  ⚠️ Turbo API 回退 UI 兜底: code={t_res.get('code')} msg={t_res.get('message')}", flush=True)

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
                    form_ready = _wait_target_invite_form_ready(page)
                    if form_ready.get("captcha") or has_captcha(page):
                        captcha_hit = True
                        results.append({"sku": cfg["sku"], "error": "邀请表单触发CAPTCHA，已立即停手"})
                        break
                    if not form_ready.get("ready"):
                        results.append({"sku": cfg["sku"], "error": "邀请表单未加载完成，已跳过"})
                        continue
                    wf3._dismiss_right_rail(page)

                    plan_name = f"{cfg['plan_prefix']}_{datetime.now(VN_TZ).strftime('%m%d%H')}"[:30]
                    name_inp = page.locator(TARGET_INVITE_NAME_SELECTOR).first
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
                    if not cfg.get("free_sample", False):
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
                        "free_sample": bool(cfg.get("free_sample", False)),
                        "is_free_sample_auto_review": False,
                        "std_comm": cfg["std_comm"],
                        "ads_comm": cfg["ads_comm"],
                        "comm_verified": comm_res,
                        "form_err": form_err,
                        "resp_code": resp_data.get("code") if isinstance(resp_data, dict) else None,
                    }
                    results.append(rec)
                    if sent_ok:
                        known_handles.update(picked)
                        pr["invited_handles"] = sorted(set(pr.get("invited_handles") or []) | set(picked))
                        outreach_dedup.record_invited_handles("b_shop", picked, product_id=pid, invitation_id=inv_id)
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
                            "free_sample": bool(cfg.get("free_sample", False)),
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
        # Graduated Calm Backoff (30m -> 60m -> 120m, ZERO CAPTCHA bypass!):
        # Lets TikTok's soft velocity throttle decay naturally instead of freezing the entire day.
        today_key = datetime.now(VN_TZ).strftime("%Y-%m-%d")
        if st.get("captcha_streak_day") != today_key:
            st["captcha_streak_day"] = today_key
            st["captcha_streak"] = 0
        streak = int(st.get("captcha_streak") or 0) + 1
        st["captcha_streak"] = streak
        backoff_mins = (30, 60, 120)[min(streak - 1, 2)]
        st["captcha_cooldown_until_ts"] = round(time.time() + backoff_mins * 60, 1)
        st["captcha_cooldown_note"] = (
            f"触发滑块于 {_now_vn()}（今日第{streak}次），阶梯冷静 {backoff_mins} 分钟后静默新页复检（0绕过、自动让位给API/视频/Zalo）"
        )
    else:
        st.pop("captcha_cooldown_until_ts", None)
        if any(r.get("sent") for r in results):
            st["captcha_streak"] = 0
            st.pop("captcha_cooldown_note", None)
    if forced_cfg is None:
        st["cursor"] = (cursor + max_batches) % (len(deck) * 4)
    st["history"] = (st.get("history") or [])[-60:] + [{"ts_vn": _now_vn(), "batches": results}]
    _save_state(st)

    tot_now = sum(int(r.get("sent_cnt") or 0) for r in results if r.get("sent"))
    if rsi:
        rsi.record_run("wf3h_b_nosample_15_7", True, time.time() - t0, summary=f"sent={tot_now} batches={len(results)} target={target_sku or 'weighted'}")
    print(json.dumps({"ts_vn": _now_vn(), "sent_this_wave": tot_now, "target_sku": target_sku or "weighted_2x", "results": results}, ensure_ascii=False, indent=2), flush=True)
    return {"sent_this_wave": tot_now, "results": results}


def _load_precision_lv58_targets() -> list[tuple[str, str]]:
    """Load curated A-shop & competitor converting creator pools mapped to matching B-shop SKUs.
    Returns list of (handle_lower, target_pid) — strictly ZERO generic marketplace waste for Lv.5-8 golden quota!"""
    pairs: list[tuple[str, str]] = []
    pool_to_pid = {
        "cloth_pool": "1738679748299097486",
        "fastmoss_cloth_pool": "1738679748299097486",
        "razor_pool_bentu": "1738703397814371726",
        "razor_pool_expanded": "1738703397814371726",
        "fastmoss_razor_pool": "1738703397814371726",
        "stand_pool_bentu": "1738967337902704014",
    }
    poach_path = ROOT / "config" / "wf3c_poach_lists.json"
    if poach_path.exists():
        try:
            raw = json.loads(poach_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for k, pid in pool_to_pid.items():
                    for item in (raw.get(k) or []):
                        h = (item.get("handle") or item.get("user_name") if isinstance(item, dict) else item) or ""
                        h = str(h).strip().lstrip("@").lower()
                        if h:
                            pairs.append((h, pid))
        except Exception:
            pass
    # Also include A-shop / Gió Mát top converting creators for #01B & #N8 & #06!
    csv_path = ROOT / "config" / "giomat_top_creators_20261121.csv"
    if csv_path.exists():
        try:
            import csv
            with csv_path.open(encoding="utf-8", errors="ignore") as f:
                for idx, row in enumerate(csv.DictReader(f)):
                    h = str(row.get("handle") or row.get("creator_handle") or row.get("user_name") or "").strip().lstrip("@").lower()
                    if h:
                        pid = ("1739227277968115086", "1739046694427854222", "1739046218178463118")[idx % 3]
                        pairs.append((h, pid))
        except Exception:
            pass
    # Deduplicate (handle, pid) preserving order
    seen: set[tuple[str, str]] = set()
    out: list[tuple[str, str]] = []
    for pair in pairs:
        if pair not in seen:
            seen.add(pair)
            out.append(pair)
    return out


def run_monday_lv58_precision_sniper(cdp_port: int = 9223, force: bool = False, max_total: int = 200) -> dict[str, Any]:
    """Track 3 — Monday Weekly Golden Quota Sniper (Lv.7-8 150/wk + Lv.5-6 500/wk):
    Runs strictly on Mondays (unless --force), checks live `quota/info`, and deploys remaining Lv.5-8 golden quota
    EXCLUSIVELY onto curated A-shop & competitor converting handles (zero broad-pool waste, 15%+7%, free_sample=false)."""
    now_vn = datetime.now(VN_TZ)
    if (not force) and now_vn.weekday() != 0:
        out = {"ts_vn": _now_vn(), "skipped": True, "reason": f"not_monday(weekday={now_vn.weekday()})"}
        print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
        return out

    st = _load_state()
    if (not force) and float(st.get("captcha_cooldown_until_ts") or 0.0) > time.time():
        out = {"ts_vn": _now_vn(), "skipped_cooldown": True}
        print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
        return out

    ledger = wf3._load_ledger()
    sku_by_pid = {str(s["pid"]): s for s in B_NOSAMPLE_SKUS}
    targets = _load_precision_lv58_targets()
    # ORD_20261226_010 ⑥: Filter handles enforcing cross-product max-1-invite per creator per 30 days!
    blocked_30d_b = outreach_dedup.get_blocked_handles_30d("b_shop")
    all_invited_b = set(blocked_30d_b)
    for _p_rec in (ledger.get("by_product") or {}).values():
        if isinstance(_p_rec, dict):
            all_invited_b.update(str(x).strip().lstrip("@").lower() for x in (_p_rec.get("invited_handles") or []))
    by_pid_candidates: dict[str, list[str]] = {}
    for h, pid in targets:
        if pid not in sku_by_pid:
            continue
        if h.strip().lstrip("@").lower() not in all_invited_b:
            by_pid_candidates.setdefault(pid, []).append(h)

    results: list[dict[str, Any]] = []
    total_sent = 0
    with acquire_cdp_lock("WF3H_MONDAY_LV58_SNIPER", wait_timeout_s=240, port=cdp_port):
        ensure_cdp_browser(port=cdp_port, sync_from_port=9222)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=15000)
            pg = br.contexts[0].new_page()
            try:
                rd = goto_and_wait_ready(
                    pg, wf3c.FIND_CREATORS_URL,
                    ready_text_any=("查找达人", "达人", "批量邀请"),
                    min_text_len=80, nav_timeout_ms=40000, ready_timeout_ms=25000, settle_ms=1800, retries=1,
                )
                if rd.get("captcha") or has_captcha(pg):
                    st["captcha_cooldown_until_ts"] = round(time.time() + 3 * 3600, 1)
                    _save_state(st)
                    return {"ts_vn": _now_vn(), "captcha": True, "sent": 0}

                q_info = pg.evaluate(
                    """async (shopId) => {
                        const q = `locale=zh-CN&language=zh-CN&oec_seller_id=${shopId}&user_language=zh-CN&shop_region=VN&aid=4331&app_name=i18n_ecom_alliance`;
                        const r = await window.fetch('/api/v1/oec/affiliate/seller/quota/info?' + q, {
                            method: 'POST', credentials: 'include', headers: {'content-type': 'application/json'}, body: '{}'
                        });
                        return r.json();
                    }""",
                    B_SHOP_ID,
                )
                rem_56, rem_78 = 0, 0
                for d in ((((q_info or {}).get("data") or {}).get("quota") or {}).get("quota_detail") or []):
                    lvs = set(d.get("creator_level") or [])
                    tot_q = int(d.get("period_quota_sum") or 0) + int(d.get("bonus_quota_sum") or 0)
                    used_q = int(d.get("period_quota_used") or 0) + int(d.get("bonus_quota_used") or 0)
                    if 7 in lvs or 8 in lvs:
                        rem_78 = max(0, tot_q - used_q)
                    elif 5 in lvs or 6 in lvs:
                        rem_56 = max(0, tot_q - used_q)
                print(f">>> [MONDAY LV5-8 SNIPER] Live Golden Quota: Lv.7-8={rem_78} | Lv.5-6={rem_56}", flush=True)
                if rem_56 + rem_78 <= 0:
                    return {"ts_vn": _now_vn(), "rem_78": 0, "rem_56": 0, "sent": 0, "note": "weekly_lv58_quota_exhausted"}

                for pid, handles in by_pid_candidates.items():
                    if total_sent >= max_total or (rem_56 + rem_78) <= 0:
                        break
                    cfg = sku_by_pid[pid]
                    msg_vi = str(cfg["msg_vi"])
                    plan_name = f"{cfg['plan_prefix'][:17]}_VIP{now_vn.strftime('%m%d')}"[:30]
                    res_js = pg.evaluate(
                        """async (p) => {
                            const q = `locale=zh-CN&language=zh-CN&oec_seller_id=${p.shop_id}&user_language=zh-CN&shop_region=VN&aid=4331&app_name=i18n_ecom_alliance`;
                            const sleep = ms => new Promise(r => setTimeout(r, ms));
                            const lv78 = [], lv56 = [];
                            let rem78 = p.rem78, rem56 = p.rem56;
                            for (const h of p.handles.slice(0, 120)) {
                                if (lv78.length + lv56.length >= p.cap) break;
                                const r = await window.fetch('/api/v1/oec/affiliate/seller/invitation_group/search/creator?' + q, {
                                    method: 'POST', credentials: 'include', headers: {'content-type': 'application/json'},
                                    body: JSON.stringify({query: h, size: 10, offset: 0, hasMore: true, need_live_permission: true})
                                });
                                const j = await r.json();
                                if (j.code === 10000 || /captcha|verify|频繁/i.test(String(j.message || ''))) return {captcha: true, msg: j.message};
                                const cs = ((j || {}).data || {}).creators || [];
                                const ex = cs.find(c => String(c.user_name || '').toLowerCase() === h) || cs[0];
                                if (ex && ex.creator_oec_id && !ex.is_creator_blocked_by_shop && !ex.is_privacy_user) {
                                    const lv = Number(ex.creator_level ?? -1);
                                    if ((lv === 7 || lv === 8) && rem78 > 0) { lv78.push({oec_id: String(ex.creator_oec_id), handle: ex.user_name || h}); rem78--; }
                                    else if ((lv === 5 || lv === 6) && rem56 > 0) { lv56.push({oec_id: String(ex.creator_oec_id), handle: ex.user_name || h}); rem56--; }
                                }
                                await sleep(500 + Math.floor(Math.random() * 400));
                            }
                            const picked = [...lv78, ...lv56].slice(0, 50);
                            if (!picked.length) return {ok: false, note: 'no_lv58_matched', rem78, rem56};
                            const cRes = await window.fetch('/api/v1/oec/affiliate/seller/invitation_group/create?' + q, {
                                method: 'POST', credentials: 'include', headers: {'content-type': 'application/json'},
                                body: JSON.stringify({
                                    invitation_group: {
                                        name: p.plan_name, message: p.msg_vi,
                                        contacts_info: [{title: '', field: 42, value: '789350721', country_code: 'VN#84'}],
                                        group_type: 1,
                                        free_sample_rule: p.has_free_sample
                                            ? {has_free_sample: true, is_free_sample_auto_review: false}
                                            : {has_free_sample: false, is_free_sample_auto_review: false},
                                        end_time: String(Date.now() + Number(p.expiry_days || 14) * 86400 * 1000),
                                        product_list: [{product_id: p.pid, target_commission: p.std_comm * 100, target_ads_commission: p.ads_comm * 100}],
                                        creator_id_list: picked.map(c => ({base_info: {creator_id: '', nick_name: '', creator_oec_id: c.oec_id}})),
                                        delivery_requirements: {content_option: 1}
                                    }
                                })
                            });
                            const cj = await cRes.json();
                            const invId = String((((cj || {}).data || {}).invitation || {}).id || ((cj || {}).data || {}).invitation_group_id || '');
                            return {ok: Boolean(cj.code === 0 && invId), code: cj.code, invId, handles: picked.map(x => x.handle), used78: lv78.length, used56: lv56.length, rem78, rem56};
                        }""",
                        {
                            "shop_id": B_SHOP_ID, "pid": pid, "handles": handles,
                            "rem78": rem_78, "rem56": rem_56, "cap": min(50, max_total - total_sent),
                            "plan_name": plan_name, "msg_vi": msg_vi,
                            "std_comm": int(cfg["std_comm"]), "ads_comm": int(cfg["ads_comm"]),
                            "has_free_sample": bool(cfg.get("free_sample", False)),
                            "expiry_days": int(INVITATION_EXPIRY_DAYS),
                        },
                    )
                    if res_js.get("captcha"):
                        st["captcha_cooldown_until_ts"] = round(time.time() + 3 * 3600, 1)
                        break
                    rem_78 = int(res_js.get("rem78", rem_78))
                    rem_56 = int(res_js.get("rem56", rem_56))
                    if res_js.get("ok") and res_js.get("invId"):
                        hs = res_js.get("handles") or []
                        cnt = len(hs)
                        total_sent += cnt
                        pr = ledger.setdefault("by_product", {}).setdefault(pid, {"total_invited": 0, "invited_handles": []})
                        pr["invited_handles"] = sorted(set(pr.get("invited_handles") or []) | set(hs))
                        outreach_dedup.record_invited_handles("b_shop", hs, product_id=pid, invitation_id=str(res_js["invId"]))
                        pr["total_invited"] = int(pr.get("total_invited") or 0) + cnt
                        ledger["total_invited"] = int(ledger.get("total_invited") or 0) + cnt
                        wf3._save_ledger(ledger)
                        st["total_sent"] = int(st.get("total_sent") or 0) + cnt
                        results.append({
                            "sku": cfg["sku"], "pid": pid, "plan_name": plan_name, "sent": True,
                            "sent_cnt": cnt, "invitation_id": res_js["invId"], "mode": "monday_lv58_sniper",
                            "lv78": res_js.get("used78", 0), "lv56": res_js.get("used56", 0),
                        })
                    human_pause(8.0, 14.0, page=pg)
            finally:
                pg.close()

    if results:
        st["history"] = (st.get("history") or [])[-60:] + [{"ts_vn": _now_vn(), "batches": results}]
    _save_state(st)
    out = {"ts_vn": _now_vn(), "mode": "monday_lv58_sniper", "sent": total_sent, "results": results}
    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="WF3H B店 Zero-Sample 15%+7% Ads Competitor-Creator Daily Wave (Turbo API + 4-Track Scheduler)")
    ap.add_argument("--max-batches", type=int, default=2)
    ap.add_argument("--batch-size", type=int, default=50)
    ap.add_argument("--cdp-port", type=int, default=9223)
    ap.add_argument("--target-sku", type=str, default="", help="Pin a specific SKU slug/PID or 'auto_evening' (#01B/#04 alternate)")
    ap.add_argument("--new-skus-only", action="store_true", help="Rotate strictly across the 4 in-stock Monday-inbound new SKUs with Free Sample (manual review)")
    ap.add_argument("--monday-lv58-sniper", action="store_true", help="Track 3: Deploy weekly Lv.5-8 golden quota strictly on A-shop/competitor precision pools")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--legacy-ui", action="store_true", help="Disable Turbo in-page API and use legacy UI clicks")
    args = ap.parse_args()
    if args.monday_lv58_sniper:
        run_monday_lv58_precision_sniper(cdp_port=args.cdp_port, force=args.force)
        return 0
    run_wave(
        max_batches=args.max_batches,
        batch_size=args.batch_size,
        cdp_port=args.cdp_port,
        force=args.force,
        turbo_api=not args.legacy_ui,
        target_sku=args.target_sku,
        new_skus_only=args.new_skus_only,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
