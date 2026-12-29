#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WF3I — 6-SKU Two-Phase Creator Blitz Engine (Phase 1: Zero-Sample Original-Shop Poach +2~5% -> Phase 2: High-Sales Relevant Free-Sample 15%+5%).

Boss Directive (2026-12-27 13:49 CST):
  "我觉得B和c店 都优先去撬 我现在发过来的6个品的原先的达人 原先店铺给他开几个点的 我们多2-5个点
   不发样品，就叫他们重新拍个视频挂我们的链接 我们也说是大团队那套话术，全部撬完以后，
   再去找别的相关类的达人 高销量的去免费寄样 15+5%邀约   今天目标2000个人"

Architecture & Hard Guardrails:
  1. PHASE 1 (ABSOLUTE PRIORITY — Poach Original-Shop Creators of the 6 Inbound SKUs):
     - Source: `config/six_sku_original_creators_pool.json` (harvested from FastMoss `商品关联达人` + VN same-product seeds).
     - Commission: `orig_comm + 3~4%` (strictly within Boss's +2% to +5% over original shop) + `5%` Shop Ads Commission.
     - Free Sample: STRICTLY OFF (`has_free_sample=False`, `is_free_sample_auto_review=False`) — they already own the product!
     - Copy: Big-Team 5,000m² Bình Dương Warehouse pitch ("大团队话术") asking them to shoot 1 fresh video & attach our link.
     - Quota Intelligence: Uses B-shop's UNLIMITED Lv.0-4 + fresh weekly Lv.5-6 (500) & Lv.7-8 (150, ONLY for verified FastMoss originals!).
     - C-shop Support: Uses C-shop's remaining target quota (strictly ZERO Ad Account touch via `gncn.assert_safe_url`, 100% `Góc Nhà Của Nàng` anti-association copy).
  2. PHASE 2 (RUNS ONLY AFTER PHASE 1 EXHAUSTS ORIGINAL POOLS — Scale High-Sales Relevant Creators to 2,000/day):
     - Commission: EXACTLY `15%` Standard + `5%` Shop Ads Commission (`20%` total).
     - Free Sample: ON with HARD-LOCKED MANUAL REVIEW (`has_free_sample=True`, `is_free_sample_auto_review=False`).
     - Targeting: Multi-algorithm high-sales discovery (`algorithm=5` Units Sold DESC, `algorithm=4` Video GMV DESC, `algorithm=1` Relevance+GMV, `algorithm=3` Followers+Sales), sorted by `(units_sold, video_gmv, med_gmv_revenue)` DESC across Lv.5-6 (capped) -> Lv.3-4 (unlimited) -> Lv.1-2 (unlimited).
  3. Safety & Dedup:
     - 30-day cross-product dedup (`creator_outreach_dedup.py`) + historical ledger dedup + TikTok `conflict_check` (0 overwrite old plans).
     - Instant CAPTCHA circuit-breaker (zero bypass, zero dirty ledger writes).
     - Atomic state persistence after every single batch (`config/wf3i_6sku_poach_state.json`).
"""
from __future__ import annotations

import argparse
import json
import random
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
)
import creator_outreach_dedup as outreach_dedup  # noqa: E402
import gncn_affiliate_and_zalo_outreach as gncn  # noqa: E402
import wf3_auto_affiliate_outreach as wf3  # noqa: E402
import wf3c_competitor_poach_zero_sample as wf3c  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
POOL_JSON = ROOT / "config" / "six_sku_original_creators_pool.json"
STATE_JSON = ROOT / "config" / "wf3i_6sku_poach_state.json"

B_SHOP_ID = "7494953502464379278"
C_SHOP_ID = "7495154641057121753"
SELLER_ZALO_LOCAL = "789350721"
INVITATION_EXPIRY_DAYS = 14

# Phase-2 High-Sales Relevant Category Keywords per live B-shop inbound SKU
SKU_META: dict[str, dict[str, Any]] = {
    "#N8": {
        "slug": "nano_hair_remover_vn",
        "b_pid": "1739227277968115086",
        "c_pid": "1739316723105105369",
        "vi_short": "Đá Tẩy Lông Thủy Tinh Nano",
        "price_tag": "59K-99K",
        "plan_tag": "Nano",
        "phase2_keywords": [
            "đá tẩy lông", "tẩy lông nano", "triệt lông", "wax lông",
            "dưỡng da body", "chăm sóc cơ thể", "body care", "làm đẹp da",
            "mỹ phẩm dưỡng trắng", "skincare body", "review làm đẹp", "chăm sóc da",
        ],
    },
    "#06": {
        "slug": "volume_magic_comb_vn",
        "b_pid": "1739046694427854222",
        "c_pid": "1739317249046185433",
        "vi_short": "Lược Tạo Phồng Chân Tóc 2 Tầng Xám Khói",
        "price_tag": "42K-70K",
        "plan_tag": "Luoc",
        "phase2_keywords": [
            "lược tạo phồng", "lược gỡ rối", "tóc bết", "chăm sóc tóc",
            "tạo kiểu tóc", "dầu gội xả", "tóc đẹp", "phụ kiện tóc",
            "máy uốn tóc", "kẹp tóc", "tóc mỏng", "làm đẹp tóc",
        ],
    },
    "#04": {
        "slug": "pu_lotion_applicator_vn",
        "b_pid": "1739046736000812430",
        "c_pid": "1739317419875796441",
        "vi_short": "Mút Da PU Cỡ Đại Thoa Kem Body (Không Hút Kem)",
        "price_tag": "64K-107K",
        "plan_tag": "MutPU",
        "phase2_keywords": [
            "mút thoa kem body", "kem dưỡng thể", "kem nâng tone", "kem chống nắng body",
            "bông mút trang điểm", "dưỡng trắng body", "body lotion", "skincare",
            "makeup", "làm đẹp", "review mỹ phẩm", "cọ trang điểm",
        ],
    },
    "#01B": {
        "slug": "bathroom_magic_eraser_vn",
        "b_pid": "1739046218178463118",
        "c_pid": "1739317132773983705",
        "vi_short": "Mút Đánh Bóng Tẩy Cặn Canxi Kính Nhà Tắm 2 Mặt",
        "price_tag": "31K-64K",
        "plan_tag": "Canxi",
        "phase2_keywords": [
            "tẩy cặn canxi", "vệ sinh kính", "dọn nhà tắm", "tẩy rửa nhà tắm",
            "mẹo vặt nhà cửa", "đồ gia dụng tiện ích", "dọn dẹp nhà cửa", "vệ sinh nhà bếp",
            "nước tẩy rửa", "khăn lau bếp", "dụng cụ vệ sinh", "gia dụng thông minh",
        ],
    },
    "#07": {
        "slug": "peeler_stainless_y_vn",
        "b_pid": "1739412889486132622",
        "c_pid": "1739317285828134361",
        "vi_short": "Dao Bào Gọt Vỏ Rau Củ Inox Nguyên Khối Chữ Y",
        "price_tag": "42K-77K",
        "plan_tag": "DaoBao",
        "phase2_keywords": [
            "dao bào rau củ", "gọt vỏ trái cây", "dụng cụ nhà bếp", "đồ bếp tiện ích",
            "nấu ăn ngon", "mẹo vặt nhà bếp", "gia dụng thông minh", "review đồ bếp",
            "nội trợ đảm đang", "chế biến món ăn", "đồ gia dụng inox", "gọt xoài khoai tây",
        ],
    },
    "#14": {
        "slug": "crevice_brush_vn",
        "b_pid": "1739046797641680270",
        "c_pid": "1739317084282324441",
        "vi_short": "Bàn Chải Cọ Khe Hở Lông Cứng Nẹp Hợp Kim",
        "price_tag": "24.9K-49.9K",
        "plan_tag": "CoKhe",
        "phase2_keywords": [
            "bàn chải cọ khe", "chà ron gạch", "vệ sinh nhà bếp", "vệ sinh nhà tắm",
            "dọn dẹp nhà cửa", "mẹo vặt nhà cửa", "đồ gia dụng tiện ích", "dụng cụ vệ sinh",
            "lau dọn cửa sổ", "tẩy rửa bếp gas", "gia dụng thông minh", "review đồ gia dụng",
        ],
    },
}

PHASE2_STD_COMM = 15
PHASE2_ADS_COMM = 5


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def _today_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d")


def _load_state() -> dict[str, Any]:
    if STATE_JSON.exists():
        try:
            return json.loads(STATE_JSON.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "date_vn": _today_vn(),
        "phase1_poach_done_skus": {},
        "phase1_sent": 0,
        "phase2_sent": 0,
        "c_shop_phase1_sent": 0,
        "batches": [],
        "updated_at_vn": _now_vn(),
    }


def _save_state(st: dict[str, Any]) -> None:
    st["updated_at_vn"] = _now_vn()
    STATE_JSON.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_JSON.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(STATE_JSON)


def compute_poach_commission(orig_comm_pct: int, delta: int = 4) -> tuple[int, int]:
    """Compute Boss's exact Phase-1 poaching commission:
    Standard commission = orig + 2..5% (clamped cleanly within +2..+5%), Ads commission = 5%."""
    orig = max(1, int(orig_comm_pct))
    # For high base commissions (>=15%), use +3% to stay profitable while clearly beating original shop
    eff_delta = 3 if orig >= 15 else max(2, min(5, int(delta)))
    poach_std = min(25, orig + eff_delta)
    return poach_std, 5


def build_phase1_poach_msg_vi(
    code: str,
    orig_comm: int,
    poach_std: int,
    poach_ads: int = 5,
    shop_brand: str = "Kim Cát",
) -> str:
    """Big-Team 5,000m² Warehouse Zero-Sample Original-Creator Poach Message (<=460 chars, never truncated!).
    Explicitly states +2~5% higher commission than original shop, zero sample wait -> shoot 1 fresh video & link!"""
    meta = SKU_META[code]
    delta = poach_std - orig_comm
    if shop_brand == "Góc Nhà Của Nàng":
        # 100% anti-association C-shop branding (zero Kim Cát references!)
        msg = (
            f"Chào {{{{user_name}}}}! Team Tổng kho lớn Bình Dương — Góc Nhà Của Nàng thấy kênh bạn bán cực đỉnh {meta['vi_short']}!\n"
            f"Bạn có sẵn hàng nên KHÔNG cần chờ mẫu — chỉ cần quay mới 1 clip ngắn gắn link & bật Ủy quyền Ads:\n"
            f"• HH chuẩn {poach_std}% (+{delta}% CAO HƠN shop cũ {orig_comm}%!) + {poach_ads}% Ads GMV Max.\n"
            f"• Sale 50% ({meta['price_tag']}) + Freeship 24h, team Ads đẩy view thẳng clip mới!\n"
            f"• Zalo 0789.350.721 gửi @ID để team hỗ trợ ngay ❤️"
        )
    else:
        msg = (
            f"Chào {{{{user_name}}}}! Đội ngũ Tổng kho 5.000m² Bình Dương (Shop Kim Cát) thấy kênh bạn lên đơn cực tốt {meta['vi_short']}!\n"
            f"Bạn đã có sẵn hàng nên KHÔNG cần chờ mẫu — chỉ cần quay mới 1 clip gắn link & bật Ủy quyền Ads:\n"
            f"• HH chuẩn {poach_std}% (+{delta}% CAO HƠN shop cũ {orig_comm}%!) + {poach_ads}% Ads GMV Max.\n"
            f"• Giao nhanh 24h, sale 50% ({meta['price_tag']}) + Freeship, team Ads bơm quỹ đẩy clip!\n"
            f"• Zalo 0789.350.721 gửi @ID để ưu tiên đẩy view ❤️"
        )
    return msg[:495]


def build_phase2_freesample_msg_vi(code: str, std_comm: int = PHASE2_STD_COMM, ads_comm: int = PHASE2_ADS_COMM) -> str:
    """Big-Team High-Sales Relevant Creator Free-Sample (Manual Review) 15%+5% Message (<=460 chars, never truncated!)."""
    meta = SKU_META[code]
    tot = std_comm + ads_comm
    msg = (
        f"Chào {{{{user_name}}}}! Đội ngũ Tổng kho 5.000m² Bình Dương (Shop Kim Cát) rất ấn tượng doanh số kênh bạn!\n"
        f"Team TẶNG MẪU MIỄN PHÍ 0Đ mã hot {meta['vi_short']} để bạn test & lên clip:\n"
        f"• Hoa hồng {tot}% ({std_comm}% chuẩn + {ads_comm}% Ads GMV Max) + sale 50% ({meta['price_tag']}) + Freeship.\n"
        f"• Team Ads sẵn quỹ GMV Max đẩy mạnh clip khi bật Ủy quyền Ads.\n"
        f"• Bấm nhận mẫu 0Đ & nhắn Zalo 0789.350.721 gửi @ID để duyệt ưu tiên ❤️"
    )
    return msg[:495]


def _read_live_quota(page, shop_id: str) -> dict[str, Any]:
    raw = page.evaluate(
        """async (sid) => {
            const q = `locale=zh-CN&language=zh-CN&oec_seller_id=${sid}&user_language=zh-CN&shop_region=VN&aid=4331&app_name=i18n_ecom_alliance`;
            const ctl = new AbortController();
            const t = setTimeout(() => ctl.abort(), 15000);
            try {
                const r = await window.fetch('/api/v1/oec/affiliate/seller/quota/info?' + q, {
                    method: 'POST', credentials: 'include', headers: {'content-type': 'application/json'}, body: '{}',
                    signal: ctl.signal
                });
                return await r.json();
            } finally {
                clearTimeout(t);
            }
        }""",
        shop_id,
    )
    data = (raw or {}).get("data") or {}
    qobj = data.get("quota") or {}
    rate = data.get("invitation_rate_limit_info") or {}
    rem_56, rem_78 = 0, 0
    for d in (qobj.get("quota_detail") or []):
        lvs = set(d.get("creator_level") or [])
        s = int(d.get("period_quota_sum") or 0)
        b = int(d.get("bonus_quota_sum") or 0)
        u = int(d.get("period_quota_used") or 0) + int(d.get("bonus_quota_used") or 0)
        if 7 in lvs or 8 in lvs:
            rem_78 = 99999 if s < 0 else max(0, s + b - u)
        elif 5 in lvs or 6 in lvs:
            rem_56 = 99999 if s < 0 else max(0, s + b - u)
    max_q = int(qobj.get("max_quota") or -1)
    used_q = int(qobj.get("used_num") or 0)
    return {
        "is_unlimited": bool(qobj.get("is_unlimited")),
        "max_quota": max_q,
        "used_num": used_q,
        "rem_total": 99999 if max_q < 0 else max(0, max_q - used_q),
        "rem_56": rem_56,
        "rem_78": rem_78,
        "group_24h_used": int(rate.get("current_group_cnt_for24") or 0),
        "group_24h_limit": int(rate.get("group_cnt_limit_for24") or 200),
        "can_invite": bool(rate.get("can_invite", True)),
    }


def _post_aff_api(page, shop_id: str, path: str, body_obj: dict[str, Any], timeout_ms: int = 15000) -> dict[str, Any]:
    """Single-request TikTok Affiliate POST with Promise.race(fetch, DOM-CAPTCHA-poller + wall-clock deadline).
    Why Promise.race? ByteDance `secsdk` monkey-patches `window.fetch` and swallows AbortController when a slider pops,
    holding the fetch Promise open forever. Polling DOM CAPTCHA + wall-clock deadline guarantees instant <=1s circuit-break!"""
    return page.evaluate(
        """async (p) => {
            const q = `locale=zh-CN&language=zh-CN&oec_seller_id=${p.shop_id}&user_language=zh-CN&shop_region=VN&aid=4331&app_name=i18n_ecom_alliance`;
            const hasDomCap = () => {
                const t = (document.body && document.body.innerText) || '';
                if (t.includes('请完成下列验证后继续') || t.includes('按住左边按钮拖动') || t.includes('拖动滑块')) return true;
                for (const sel of ['#captcha_container', '[class*="secsdk-captcha"]', 'iframe[src*="captcha"]']) {
                    for (const el of document.querySelectorAll(sel)) {
                        const r = el.getBoundingClientRect();
                        if (r.width > 40 && r.height > 40) return true;
                    }
                }
                return false;
            };
            if (hasDomCap()) {
                return {ok: false, captcha: true, code: -999, message: 'DOM CAPTCHA', data: null};
            }
            const ctl = new AbortController();
            let done = false;
            const fetchPromise = (async () => {
                try {
                    const r = await window.fetch(p.path + '?' + q, {
                        method: 'POST', credentials: 'include',
                        headers: {'content-type': 'application/json'},
                        body: JSON.stringify(p.body_obj || {}),
                        signal: ctl.signal
                    });
                    const j = await r.json();
                    const code = Number(j && j.code !== undefined ? j.code : -1);
                    const msg = String((j && (j.message || j.msg)) || '');
                    const cap = r.status === 429 || code === 10000 || /captcha|verify|risk|频繁|验证/i.test(msg) || hasDomCap();
                    return {ok: r.ok && code === 0 && !cap, code, message: msg, captcha: cap, data: j};
                } catch (err) {
                    return {ok: false, timeout: true, code: -408, message: String((err && err.message) || err), captcha: hasDomCap(), data: null};
                }
            })();
            const watchdogPromise = new Promise((resolve) => {
                const start = Date.now();
                const iv = setInterval(() => {
                    if (done) { clearInterval(iv); return; }
                    if (hasDomCap()) {
                        clearInterval(iv);
                        try { ctl.abort(); } catch (_) {}
                        resolve({ok: false, captcha: true, code: -999, message: 'SECSDK DOM CAPTCHA INTERCEPT', data: null});
                        return;
                    }
                    if (Date.now() - start >= p.timeout_ms) {
                        clearInterval(iv);
                        try { ctl.abort(); } catch (_) {}
                        resolve({ok: false, timeout: true, captcha: hasDomCap(), code: -408, message: 'FETCH_WATCHDOG_TIMEOUT', data: null});
                    }
                }, 400);
            });
            try {
                return await Promise.race([fetchPromise, watchdogPromise]);
            } finally {
                done = true;
            }
        }""",
        {"shop_id": shop_id, "path": path, "body_obj": body_obj, "timeout_ms": int(timeout_ms)},
    )


def _extract_conflict_ids(chk: dict[str, Any]) -> set[str]:
    """Extract conflicting creator_oec_ids from BOTH flat lists and TikTok's nested
    `conflict_list[].creator_id_list[].base_info.creator_oec_id` plan-conflict objects."""
    bad: set[str] = set()
    cd = ((chk.get("data") or {}).get("data") or chk.get("data") or {}) if isinstance(chk, dict) else {}
    if not isinstance(cd, dict):
        return bad

    def _collect_item(it: Any) -> None:
        if isinstance(it, str) and it.strip():
            bad.add(it.strip())
            return
        if not isinstance(it, dict):
            return
        cid = it.get("creator_oec_id") or ((it.get("base_info") or {}).get("creator_oec_id")) or ""
        if cid:
            bad.add(str(cid))
        for nested_k in ("creator_id_list", "creator_list", "creators", "conflict_creators", "conflict_creator_info_list"):
            sub = it.get(nested_k)
            if isinstance(sub, list):
                for sub_it in sub:
                    _collect_item(sub_it)

    for key in ("conflict_creator_id_list", "conflict_creators", "conflict_list", "creator_conflict_list", "overlap_creator_list"):
        arr = cd.get(key)
        if isinstance(arr, list):
            for it in arr:
                _collect_item(it)
    return bad


def _extract_inv_id(c_res: dict[str, Any]) -> str:
    raw = (c_res.get("data") or {}) if isinstance(c_res, dict) else {}
    d0 = (raw.get("data") if isinstance(raw, dict) else None) or raw or {}
    if not isinstance(d0, dict):
        return ""
    for val in (
        ((d0.get("invitation") or {}).get("id") if isinstance(d0.get("invitation"), dict) else None),
        ((d0.get("invitation_group") or {}).get("id") if isinstance(d0.get("invitation_group"), dict) else None),
        d0.get("invitation_group_id"),
        d0.get("invitation_id"),
        d0.get("id"),
        raw.get("invitation_group_id") if isinstance(raw, dict) else None,
        raw.get("invitation_id") if isinstance(raw, dict) else None,
    ):
        if val:
            return str(val)
    return ""


def _send_exact_handles_batch(
    page,
    *,
    shop_id: str,
    pid: str,
    handles_meta: list[dict[str, Any]],
    known_lower: set[str],
    plan_name: str,
    msg_vi: str,
    std_comm: int,
    ads_comm: int,
    has_free_sample: bool,
    rem_56: int,
    rem_78: int,
    allow_lv78: bool,
    batch_cap: int = 50,
    is_c_shop: bool = False,
    c_pids_bundle: list[str] | None = None,
) -> dict[str, Any]:
    """Resolve exact @handles in TikTok Affiliate (Python-paced, 0 JS sleep throttling),
    check level/quota/conflict, and create invitation batch."""
    if is_c_shop:
        gncn.assert_safe_url(page.url)

    seen_oec: set[str] = set()
    picked: list[dict[str, Any]] = []
    skipped_lv78: list[dict[str, Any]] = []
    not_found: list[str] = []
    rem56 = int(rem_56)
    rem78 = int(rem_78)
    searched = 0
    consumed = 0
    cap = min(50, int(batch_cap))

    for item in handles_meta:
        if len(picked) >= cap:
            break
        consumed += 1
        raw_h = str(item.get("handle") or "").strip().lstrip("@")
        low = raw_h.lower()
        if not low or low in known_lower:
            continue
        searched += 1
        s_res = _post_aff_api(
            page, shop_id, "/api/v1/oec/affiliate/seller/invitation_group/search/creator",
            {"query": low, "size": 10, "offset": 0, "hasMore": True, "need_live_permission": True},
        )
        if s_res.get("captcha"):
            return {"ok": False, "captcha": True, "message": s_res.get("message"), "searched": searched, "consumed": consumed, "rem56": rem56, "rem78": rem78}
        if s_res.get("ok"):
            cs = (((s_res.get("data") or {}).get("data") or {}).get("creators") or [])
            ex = next((c for c in cs if str(c.get("user_name") or "").strip().lower() == low), None)
            if ex and ex.get("creator_oec_id") and not ex.get("is_creator_blocked_by_shop") and not ex.get("is_privacy_user"):
                oid = str(ex["creator_oec_id"])
                uname = str(ex.get("user_name") or raw_h).strip()
                lv = int(ex.get("creator_level") if ex.get("creator_level") is not None else -1)
                if oid in seen_oec or uname.lower() in known_lower:
                    pass
                elif (not is_c_shop) and lv in (7, 8):
                    if allow_lv78 and item.get("verified_original") and rem78 > 0:
                        seen_oec.add(oid)
                        picked.append({"oec_id": oid, "handle": uname, "lv": lv})
                        rem78 -= 1
                    else:
                        skipped_lv78.append({"handle": uname, "lv": lv})
                elif (not is_c_shop) and lv in (5, 6):
                    if item.get("verified_original") and rem56 > 0:
                        seen_oec.add(oid)
                        picked.append({"oec_id": oid, "handle": uname, "lv": lv})
                        rem56 -= 1
                else:
                    seen_oec.add(oid)
                    picked.append({"oec_id": oid, "handle": uname, "lv": lv})
            else:
                not_found.append(raw_h)
        time.sleep(random.uniform(1.15, 1.85))

    if not picked:
        return {
            "ok": False, "note": "no_resolvable_creators", "searched": searched, "consumed": consumed,
            "not_found_cnt": len(not_found), "skipped_lv78_cnt": len(skipped_lv78), "rem56": rem56, "rem78": rem78,
        }

    pid_list = [str(x) for x in c_pids_bundle] if c_pids_bundle else [str(pid)]
    chk = _post_aff_api(
        page, shop_id, "/api/v1/oec/affiliate/seller/invitation_group/conflict_check",
        {
            "invitation": {
                "product_list": [{"product_id": x} for x in pid_list],
                "creator_id_list": [{"base_info": {"creator_oec_id": c["oec_id"]}, "status": 1} for c in picked],
                "group_type": 1,
            }
        },
    )
    if chk.get("captcha"):
        return {"ok": False, "captcha": True, "message": chk.get("message"), "searched": searched, "consumed": consumed, "rem56": rem56, "rem78": rem78}
    bad_ids = _extract_conflict_ids(chk)
    final_list = [c for c in picked if c["oec_id"] not in bad_ids]
    overlap_rm = len(picked) - len(final_list)
    if not final_list:
        return {"ok": False, "note": "all_overlap", "overlap_removed": overlap_rm, "searched": searched, "consumed": consumed, "rem56": rem56, "rem78": rem78}

    end_ms = str(int((time.time() + INVITATION_EXPIRY_DAYS * 86400) * 1000))
    free_sample_rule = (
        {"has_free_sample": True, "is_free_sample_auto_review": False}
        if has_free_sample
        else {"has_free_sample": False, "is_free_sample_auto_review": False}
    )
    c_res = _post_aff_api(
        page, shop_id, "/api/v1/oec/affiliate/seller/invitation_group/create",
        {
            "invitation_group": {
                "name": plan_name[:30],
                "message": msg_vi[:495],
                "contacts_info": [{"title": "", "field": 42, "value": SELLER_ZALO_LOCAL, "country_code": "VN#84"}],
                "group_type": 1,
                "free_sample_rule": free_sample_rule,
                "end_time": end_ms,
                "product_list": [
                    {"product_id": x, "target_commission": int(std_comm) * 100, "target_ads_commission": int(ads_comm) * 100}
                    for x in pid_list
                ],
                "creator_id_list": [
                    {"base_info": {"creator_id": "", "nick_name": "", "creator_oec_id": c["oec_id"]}}
                    for c in final_list
                ],
                "delivery_requirements": {"content_option": 1},
            }
        },
    )
    if c_res.get("captcha"):
        return {"ok": False, "captcha": True, "message": c_res.get("message"), "searched": searched, "consumed": consumed, "rem56": rem56, "rem78": rem78}
    inv_id = _extract_inv_id(c_res)
    lv_counts = {"lv04": 0, "lv56": 0, "lv78": 0}
    for c in final_list:
        if c["lv"] in (7, 8):
            lv_counts["lv78"] += 1
        elif c["lv"] in (5, 6):
            lv_counts["lv56"] += 1
        else:
            lv_counts["lv04"] += 1
    return {
        "ok": bool(c_res.get("ok") and inv_id),
        "code": c_res.get("code"),
        "message": c_res.get("message"),
        "raw_resp": "" if inv_id else json.dumps(c_res.get("data") or {}, ensure_ascii=False)[:320],
        "invitation_id": inv_id,
        "sent_cnt": len(final_list) if inv_id else 0,
        "handles": [c["handle"] for c in final_list],
        "lv_counts": lv_counts,
        "overlap_removed": overlap_rm,
        "searched": searched,
        "consumed": consumed,
        "not_found_cnt": len(not_found),
        "skipped_lv78_cnt": len(skipped_lv78),
        "rem56": rem56,
        "rem78": rem78,
    }


def _send_phase2_high_sales_batch(
    page,
    *,
    pid: str,
    code: str,
    keywords: list[str],
    creator_levels: list[int],
    algorithms: list[int],
    known_lower: set[str],
    plan_name: str,
    msg_vi: str,
    batch_size: int = 50,
    min_units_prefer: int = 1,
) -> dict[str, Any]:
    """Phase 2 (Python-paced, 0 JS sleep throttling): Discover HIGH-SALES relevant creators via multi-algorithm
    `marketplace/find`, rank by `(units_sold, video_gmv, med_gmv_revenue)` DESC, conflict-check, and invite at
    15%+5% Free Sample (manual review)."""
    seen_oec: set[str] = set()
    cands: list[dict[str, Any]] = []
    bcap = min(50, int(batch_size))
    target_pool = max(bcap + 30, 80)

    for alg in algorithms:
        if len(cands) >= target_pool:
            break
        for kw in keywords:
            if len(cands) >= target_pool:
                break
            pg_idx = 0
            skey = ""
            cursor = None
            for _step in range(6):
                if len(cands) >= target_pool:
                    break
                pag: dict[str, Any] = {"size": 20, "page": pg_idx}
                if skey:
                    pag["search_key"] = skey
                if cursor is not None and pg_idx > 0:
                    pag["next_item_cursor"] = cursor
                f_res = _post_aff_api(
                    page, B_SHOP_ID, "/api/v1/oec/affiliate/creator/marketplace/find",
                    {
                        "query": kw,
                        "pagination": pag,
                        "filter_params": {"has_invited_before_90d": True, "creator_levels": creator_levels},
                        "algorithm": alg,
                    },
                )
                if f_res.get("captcha"):
                    return {"ok": False, "captcha": True, "message": f_res.get("message")}
                if not f_res.get("ok"):
                    break
                f_data = f_res.get("data") or {}
                raw = f_data.get("creator_profile_list") or []
                np = f_data.get("next_pagination") or {}
                if not raw:
                    break
                for c in raw:
                    oid = str(((c.get("creator_oecuid") or {}).get("value")) or "")
                    h = str(((c.get("handle") or {}).get("value")) or "").strip().lower()
                    if not oid or not h or oid in seen_oec or h in known_lower:
                        continue
                    try:
                        units = int(float(((c.get("units_sold") or {}).get("value")) or 0))
                    except Exception:
                        units = 0
                    try:
                        gmv = float((((c.get("med_gmv_revenue") or {}).get("value") or {}).get("value")) or 0)
                    except Exception:
                        gmv = 0.0
                    try:
                        vgmv_obj = (c.get("video_gmv") or {}).get("value")
                        vgmv = float(vgmv_obj.get("value") if isinstance(vgmv_obj, dict) else (vgmv_obj or 0))
                    except Exception:
                        vgmv = 0.0
                    try:
                        lv = int(((c.get("creator_level") or {}).get("value")) or 0)
                    except Exception:
                        lv = 0
                    seen_oec.add(oid)
                    cands.append({"oec_id": oid, "handle": h, "lv": lv, "units": units, "gmv": gmv, "vgmv": vgmv})
                if not np.get("has_more"):
                    break
                pg_idx = int(np["next_page"]) if np.get("next_page") is not None else (pg_idx + 1)
                if np.get("search_key"):
                    skey = str(np["search_key"])
                cursor = np.get("next_item_cursor")
                time.sleep(random.uniform(0.45, 0.75))

    if not cands:
        return {"ok": False, "note": "no_fresh_high_sales_creators"}

    cands.sort(key=lambda x: (x["units"], x["vgmv"], x["gmv"], x["lv"]), reverse=True)
    high_only = [c for c in cands if c["units"] >= min_units_prefer or c["vgmv"] > 0 or c["gmv"] > 0]
    chosen = (high_only if len(high_only) >= bcap else cands)[:bcap]

    chk = _post_aff_api(
        page, B_SHOP_ID, "/api/v1/oec/affiliate/seller/invitation_group/conflict_check",
        {
            "invitation": {
                "product_list": [{"product_id": str(pid)}],
                "creator_id_list": [{"base_info": {"creator_oec_id": c["oec_id"]}, "status": 1} for c in chosen],
                "group_type": 1,
            }
        },
    )
    if chk.get("captcha"):
        return {"ok": False, "captcha": True, "message": chk.get("message")}
    bad_ids = _extract_conflict_ids(chk)
    final_list = [c for c in chosen if c["oec_id"] not in bad_ids]
    overlap_rm = len(chosen) - len(final_list)
    if not final_list:
        return {"ok": False, "note": "all_overlap", "overlap_removed": overlap_rm}

    end_ms = str(int((time.time() + INVITATION_EXPIRY_DAYS * 86400) * 1000))
    c_res = _post_aff_api(
        page, B_SHOP_ID, "/api/v1/oec/affiliate/seller/invitation_group/create",
        {
            "invitation_group": {
                "name": plan_name[:30],
                "message": msg_vi[:495],
                "contacts_info": [{"title": "", "field": 42, "value": SELLER_ZALO_LOCAL, "country_code": "VN#84"}],
                "group_type": 1,
                "free_sample_rule": {"has_free_sample": True, "is_free_sample_auto_review": False},
                "end_time": end_ms,
                "product_list": [{
                    "product_id": str(pid),
                    "target_commission": PHASE2_STD_COMM * 100,
                    "target_ads_commission": PHASE2_ADS_COMM * 100,
                }],
                "creator_id_list": [
                    {"base_info": {"creator_id": "", "nick_name": "", "creator_oec_id": c["oec_id"]}}
                    for c in final_list
                ],
                "delivery_requirements": {"content_option": 1},
            }
        },
    )
    if c_res.get("captcha"):
        return {"ok": False, "captcha": True, "message": c_res.get("message")}
    inv_id = _extract_inv_id(c_res)
    # Auto-heal: if create returned nested conflict_list without invitation_id, strip those exact creators and retry ONCE!
    if not inv_id and c_res.get("ok"):
        late_bad = _extract_conflict_ids(c_res)
        if late_bad:
            retry_list = [c for c in final_list if c["oec_id"] not in late_bad]
            if retry_list and len(retry_list) < len(final_list):
                overlap_rm += (len(final_list) - len(retry_list))
                final_list = retry_list
                c_res = _post_aff_api(
                    page, B_SHOP_ID, "/api/v1/oec/affiliate/seller/invitation_group/create",
                    {
                        "invitation_group": {
                            "name": plan_name[:30],
                            "message": msg_vi[:495],
                            "contacts_info": [{"title": "", "field": 42, "value": SELLER_ZALO_LOCAL, "country_code": "VN#84"}],
                            "group_type": 1,
                            "free_sample_rule": {"has_free_sample": True, "is_free_sample_auto_review": False},
                            "end_time": end_ms,
                            "product_list": [{
                                "product_id": str(pid),
                                "target_commission": PHASE2_STD_COMM * 100,
                                "target_ads_commission": PHASE2_ADS_COMM * 100,
                            }],
                            "creator_id_list": [
                                {"base_info": {"creator_id": "", "nick_name": "", "creator_oec_id": c["oec_id"]}}
                                for c in final_list
                            ],
                            "delivery_requirements": {"content_option": 1},
                        }
                    },
                )
                if c_res.get("captcha"):
                    return {"ok": False, "captcha": True, "message": c_res.get("message")}
                inv_id = _extract_inv_id(c_res)
    avg_units = int(round(sum(x["units"] for x in final_list) / len(final_list))) if final_list else 0
    max_units = max((x["units"] for x in final_list), default=0)
    return {
        "ok": bool(c_res.get("ok") and inv_id),
        "code": c_res.get("code"),
        "message": c_res.get("message"),
        "raw_resp": "" if inv_id else json.dumps(c_res.get("data") or {}, ensure_ascii=False)[:320],
        "invitation_id": inv_id,
        "sent_cnt": len(final_list) if inv_id else 0,
        "handles": [c["handle"] for c in final_list],
        "overlap_removed": overlap_rm,
        "avg_units": avg_units,
        "max_units": max_units,
        "scanned_pool": len(cands),
    }


def run_c_shop_phase1_poach(pool: dict[str, Any], st: dict[str, Any]) -> dict[str, Any]:
    """Use C-shop's remaining target quota (strictly ZERO Ad Account touch) on Top original-shop creators."""
    c_ledger = gncn._load_ledger()
    blocked_c = outreach_dedup.get_blocked_handles_30d("c_shop")
    already_c = set(blocked_c) | {str(h).strip().lstrip("@").lower() for h in (c_ledger.get("invited_handles") or [])}

    # Pick Top original-shop creators ranked by sold_count_on_sku across all 6 C-shop live SKUs
    top_originals: list[dict[str, Any]] = []
    seen_h: set[str] = set()
    for code in ("#06", "#N8", "#04", "#01B", "#07", "#14"):
        rec = (pool.get("skus") or {}).get(code) or {}
        for c in (rec.get("fastmoss_creators") or []):
            h = str(c.get("handle") or "").strip().lstrip("@")
            hl = h.lower()
            if not h or hl in already_c or hl in seen_h:
                continue
            seen_h.add(hl)
            top_originals.append({
                "handle": h,
                "code": code,
                "c_pid": rec.get("c_pid") or SKU_META[code]["c_pid"],
                "orig_comm": int(rec.get("orig_comm_pct") or 10),
                "poach_std": int(rec.get("poach_std_comm_pct") or 14),
                "poach_ads": int(rec.get("poach_ads_comm_pct") or 5),
                "sold": int(c.get("sold_count_on_sku") or 0),
                "verified_original": True,
            })
    top_originals.sort(key=lambda x: x["sold"], reverse=True)

    cport = gncn.detect_hubstudio_cdp_port()
    target_url = f"https://seller-vn.tiktok.com/affiliate/creator?shop_region=VN&shop_id={C_SHOP_ID}"
    gncn.assert_safe_url(target_url)

    out = {"ok": False, "sent": 0, "quota_before": {}, "quota_after": {}, "batches": [], "ads_touched": False}
    with sync_playwright() as p:
        br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cport}", timeout=20000)
        pg = br.contexts[0].new_page()
        try:
            rd = goto_and_wait_ready(
                pg, target_url, workflow="wf3i_c_poach", step="open",
                ready_text_any=("查找达人", "达人", "联盟"),
                nav_timeout_ms=35000, ready_timeout_ms=20000, settle_ms=2000,
            )
            gncn.assert_safe_url(pg.url)
            if rd.get("captcha") or has_captcha(pg):
                out["note"] = "c_shop_captcha"
                return out

            qb = _read_live_quota(pg, C_SHOP_ID)
            out["quota_before"] = qb
            rem = int(qb.get("rem_total") or 0)
            print(f"\n>>> [C店 Phase 1 撬原店] Live Quota: used={qb['used_num']}/{qb['max_quota']} | remaining={rem}", flush=True)
            if rem <= 0:
                out["ok"] = True
                out["note"] = f"C店新手期额度已满 ({qb['used_num']}/{qb['max_quota']})"
                return out

            # Group top_originals by highest-volume SKU to spend remaining slots cleanly
            # Pick the top candidate's SKU so commission matches exact orig_comm + 3~4%!
            lead = top_originals[0] if top_originals else None
            if lead:
                lead_code = lead["code"]
                same_sku = [x for x in top_originals if x["code"] == lead_code][:max(rem + 8, 12)]
                plan_name = f"C_Poach_{SKU_META[lead_code]['plan_tag']}_{lead['poach_std']}p5_{datetime.now(VN_TZ).strftime('%m%d')}"[:30]
                msg_vi = build_phase1_poach_msg_vi(
                    lead_code, lead["orig_comm"], lead["poach_std"], lead["poach_ads"], shop_brand="Góc Nhà Của Nàng"
                )
                rjs = _send_exact_handles_batch(
                    pg,
                    shop_id=C_SHOP_ID,
                    pid=lead["c_pid"],
                    handles_meta=same_sku,
                    known_lower=already_c,
                    plan_name=plan_name,
                    msg_vi=msg_vi,
                    std_comm=lead["poach_std"],
                    ads_comm=lead["poach_ads"],
                    has_free_sample=False,
                    rem_56=rem,
                    rem_78=rem,
                    allow_lv78=True,
                    batch_cap=rem,
                    is_c_shop=True,
                )
                if rjs.get("ok") and rjs.get("invitation_id"):
                    hs = list(rjs.get("handles") or [])
                    inv_id = str(rjs["invitation_id"])
                    out["sent"] += len(hs)
                    out["ok"] = True
                    c_ledger["invited_handles"] = list(c_ledger.get("invited_handles") or []) + hs
                    outreach_dedup.record_invited_handles("c_shop", hs, product_id=lead["c_pid"], invitation_id=inv_id)
                    b_rec = {
                        "phase": "phase1_poach_c_shop",
                        "sku_code": lead_code,
                        "pid": lead["c_pid"],
                        "plan_name": plan_name,
                        "orig_comm": lead["orig_comm"],
                        "std_comm": lead["poach_std"],
                        "ads_comm": lead["poach_ads"],
                        "free_sample": False,
                        "sent_cnt": len(hs),
                        "handles": hs,
                        "invitation_id": inv_id,
                        "ts": _now_vn(),
                    }
                    c_ledger["target_batches"].append({**b_rec, "sent": True, "mode": "wf3i_poach_c"})
                    gncn._save_ledger(c_ledger)
                    out["batches"].append(b_rec)
                    st["c_shop_phase1_sent"] = int(st.get("c_shop_phase1_sent") or 0) + len(hs)
                    st["batches"].append(b_rec)
                    _save_state(st)
                    print(f"  ✅ [C店 Phase 1 成功] {lead_code} | {lead['poach_std']}%+{lead['poach_ads']}% 零寄样 | sent={len(hs)} | ID={inv_id} | handles={hs}", flush=True)
                else:
                    print(f"  ⚠️ [C店 Phase 1] {rjs}", flush=True)
                    out["note"] = str(rjs.get("message") or rjs.get("note") or "")
            out["quota_after"] = _read_live_quota(pg, C_SHOP_ID)
        finally:
            try:
                pg.close()
            except Exception:
                pass
    return out


def run_blitz(
    *,
    phase: str = "all",
    target_total: int = 2000,
    include_c_shop: bool = True,
    include_vn_seeds_in_phase1: bool = False,
    lv56_phase2_cap: int = 250,
    cdp_port: int = 9223,
    skus: list[str] | None = None,
) -> dict[str, Any]:
    if not POOL_JSON.exists():
        raise FileNotFoundError(f"Missing {POOL_JSON}; run wf3e_fastmoss_6sku_original_creators.py first!")
    pool = json.loads(POOL_JSON.read_text(encoding="utf-8"))
    st = _load_state()
    if st.get("date_vn") != _today_vn():
        st = {
            "date_vn": _today_vn(),
            "phase1_poach_done_skus": {},
            "phase1_sent": 0,
            "phase2_sent": 0,
            "c_shop_phase1_sent": 0,
            "batches": [],
            "updated_at_vn": _now_vn(),
        }

    summary: dict[str, Any] = {
        "started_at_vn": _now_vn(),
        "target_total": target_total,
        "phase1_b_sent": 0,
        "phase1_c_sent": 0,
        "phase2_b_sent": 0,
        "total_sent_this_run": 0,
        "captcha_hit": False,
        "quota_before_b": {},
        "quota_after_b": {},
        "per_sku_phase1": {},
        "per_sku_phase2": {},
        "c_shop": {},
    }

    # 1. C-shop Phase 1 (spend remaining slots on Top original-shop creators, 0 Ad Account touch!)
    if include_c_shop and phase in ("poach", "all"):
        try:
            c_res = run_c_shop_phase1_poach(pool, st)
            summary["c_shop"] = c_res
            summary["phase1_c_sent"] = int(c_res.get("sent") or 0)
        except Exception as exc:
            print(f"  [WARN] C店 Phase 1 skipped: {exc}", flush=True)
            summary["c_shop"] = {"error": str(exc)}

    # 2. B-shop Phase 1 (Zero-sample original-shop poach +2~5%) -> Phase 2 (High-sales relevant 15%+5% Free Sample)
    ledger = wf3._load_ledger()
    bp = ledger.setdefault("by_product", {})
    blocked_30d_b = outreach_dedup.get_blocked_handles_30d("b_shop")
    all_known_b: set[str] = set(blocked_30d_b)
    for _rec in bp.values():
        if isinstance(_rec, dict):
            all_known_b.update(str(x).strip().lstrip("@").lower() for x in (_rec.get("invited_handles") or []))

    # Active B-shop inbound SKUs (all 6 arrived at Binh Duong warehouse 2026-12-28 with live 50% promo & GMV Max)
    default_b_codes = ["#14", "#07", "#N8", "#06", "#04", "#01B"]
    if skus:
        active_b_codes = [c for c in skus if c in SKU_META]
        if not active_b_codes:
            active_b_codes = default_b_codes
    else:
        active_b_codes = default_b_codes

    with acquire_cdp_lock("WF3I_6SKU_POACH_AND_SCALE", wait_timeout_s=300, port=cdp_port):
        ensure_cdp_browser(port=cdp_port, sync_from_port=9222)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
            pg = br.contexts[0].new_page()
            try:
                rd = goto_and_wait_ready(
                    pg, wf3c.FIND_CREATORS_URL, workflow="wf3i_b_blitz", step="open",
                    ready_text_any=("查找达人", "达人", "联盟"),
                    nav_timeout_ms=35000, ready_timeout_ms=25000, settle_ms=2000,
                )
                if rd.get("captcha") or has_captcha(pg):
                    summary["captcha_hit"] = True
                    return summary

                qb = _read_live_quota(pg, B_SHOP_ID)
                summary["quota_before_b"] = qb
                rem_56 = int(qb["rem_56"])
                rem_78 = int(qb["rem_78"])
                print(
                    f"\n>>> [B店 实时额度] 0-4级=无限 | 5-6级={rem_56} | 7-8级={rem_78} | "
                    f"24h批次={qb['group_24h_used']}/{qb['group_24h_limit']}",
                    flush=True,
                )

                # ==================== PHASE 1: POACH ORIGINAL-SHOP CREATORS ====================
                if phase in ("poach", "all") and not summary["captcha_hit"]:
                    print("\n================ PHASE 1: B店 优先撬6品原店达人 (零寄样 · +3~4%高佣 · 大团队话术) ================", flush=True)
                    for code in active_b_codes:
                        if summary["captcha_hit"] or (summary["phase1_b_sent"] + summary["phase1_c_sent"]) >= target_total:
                            break
                        rec = (pool.get("skus") or {}).get(code) or {}
                        pid = str(rec.get("b_pid") or SKU_META[code]["b_pid"])
                        if not pid:
                            continue
                        orig_comm = int(rec.get("orig_comm_pct") or 10)
                        poach_std, poach_ads = compute_poach_commission(orig_comm, delta=int(rec.get("poach_delta_over_orig_pct") or 4))
                        msg_vi = build_phase1_poach_msg_vi(code, orig_comm, poach_std, poach_ads, shop_brand="Kim Cát")

                        # Build ordered candidate list: Tier 1 FastMoss Verified Originals FIRST, then Tier 2 VN same-product video seeds!
                        cands: list[dict[str, Any]] = []
                        local_seen: set[str] = set()
                        for c in (rec.get("fastmoss_creators") or []):
                            h = str(c.get("handle") or "").strip().lstrip("@")
                            hl = h.lower()
                            if h and hl not in all_known_b and hl not in local_seen:
                                local_seen.add(hl)
                                cands.append({"handle": h, "verified_original": True, "sold": int(c.get("sold_count_on_sku") or 0)})
                        if include_vn_seeds_in_phase1:
                            for c in (rec.get("vn_video_seed_creators") or []):
                                h = str(c.get("handle") or "").strip().lstrip("@")
                                hl = h.lower()
                                if h and hl not in all_known_b and hl not in local_seen:
                                    local_seen.add(hl)
                                    cands.append({"handle": h, "verified_original": False, "sold": 0})

                        print(
                            f"\n>>> [Phase 1 · {code} {SKU_META[code]['vi_short'][:28]}] "
                            f"原店佣金={orig_comm}% -> 我方撬单={poach_std}% (+{poach_std - orig_comm}%) + {poach_ads}% Ads (零寄样) | "
                            f"待撬池={len(cands)} (FastMoss原店={sum(1 for x in cands if x['verified_original'])}, 同款视频={sum(1 for x in cands if not x['verified_original'])})",
                            flush=True,
                        )
                        sku_sent = 0
                        batch_idx = 0
                        cursor = 0
                        while cursor < len(cands) and not summary["captcha_hit"]:
                            if (summary["phase1_b_sent"] + summary["phase1_c_sent"]) >= target_total:
                                break
                            # Feed up to 40 handles per calm wave (batch_cap=30) to stay safely under TikTok search/creator slider rate-limit
                            chunk = cands[cursor:cursor + 40]
                            batch_idx += 1
                            plan_name = f"B_Poach_{SKU_META[code]['plan_tag']}_{poach_std}p5_{datetime.now(VN_TZ).strftime('%m%d')}_{batch_idx}"[:30]
                            if batch_idx > 1 or summary["phase1_b_sent"] > 0:
                                time.sleep(random.uniform(10.0, 15.0))

                            rjs = _send_exact_handles_batch(
                                pg,
                                shop_id=B_SHOP_ID,
                                pid=pid,
                                handles_meta=chunk,
                                known_lower=all_known_b,
                                plan_name=plan_name,
                                msg_vi=msg_vi,
                                std_comm=poach_std,
                                ads_comm=poach_ads,
                                has_free_sample=False,
                                rem_56=rem_56,
                                rem_78=rem_78,
                                allow_lv78=True,
                                batch_cap=min(30, target_total - (summary["phase1_b_sent"] + summary["phase1_c_sent"])),
                            )
                            cursor += max(1, int(rjs.get("consumed") or len(chunk)))
                            if rjs.get("captcha"):
                                summary["captcha_hit"] = True
                                print(f"  [CAPTCHA STOP] Phase 1 {code}: {rjs.get('message')}", flush=True)
                                break
                            rem_56 = int(rjs.get("rem56", rem_56))
                            rem_78 = int(rjs.get("rem78", rem_78))

                            if rjs.get("ok") and rjs.get("invitation_id"):
                                hs = list(rjs.get("handles") or [])
                                inv_id = str(rjs["invitation_id"])
                                cnt = len(hs)
                                sku_sent += cnt
                                summary["phase1_b_sent"] += cnt
                                all_known_b.update(h.lower() for h in hs)
                                pr = bp.setdefault(pid, {"total_invited": 0, "invited_handles": []})
                                pr["invited_handles"] = sorted(set(pr.get("invited_handles") or []) | set(hs))
                                pr["total_invited"] = int(pr.get("total_invited") or 0) + cnt
                                ledger["total_invited"] = int(ledger.get("total_invited") or 0) + cnt
                                wf3._save_ledger(ledger)
                                outreach_dedup.record_invited_handles("b_shop", hs, product_id=pid, invitation_id=inv_id)
                                b_rec = {
                                    "phase": "phase1_poach_b_shop",
                                    "sku_code": code,
                                    "pid": pid,
                                    "plan_name": plan_name,
                                    "orig_comm": orig_comm,
                                    "std_comm": poach_std,
                                    "ads_comm": poach_ads,
                                    "free_sample": False,
                                    "sent_cnt": cnt,
                                    "lv_counts": rjs.get("lv_counts"),
                                    "overlap_removed": rjs.get("overlap_removed", 0),
                                    "invitation_id": inv_id,
                                    "ts": _now_vn(),
                                }
                                st["phase1_sent"] = int(st.get("phase1_sent") or 0) + cnt
                                st["batches"].append(b_rec)
                                _save_state(st)
                                print(
                                    f"  ✅ [P1 {code} #{batch_idx}] {plan_name} | {poach_std}%+{poach_ads}% 零寄样 | "
                                    f"sent={cnt} ({rjs.get('lv_counts')}) | ID={inv_id} | 累计P1={summary['phase1_b_sent']}",
                                    flush=True,
                                )
                            else:
                                print(
                                    f"  · [P1 {code} #{batch_idx}] note={rjs.get('note')} code={rjs.get('code')} "
                                    f"searched={rjs.get('searched')} not_found={rjs.get('not_found_cnt')} msg={rjs.get('message')}",
                                    flush=True,
                                )
                                if rjs.get("code") not in (None, 0) and not rjs.get("note"):
                                    break
                        summary["per_sku_phase1"][code] = {
                            "orig_comm": orig_comm,
                            "poach_std": poach_std,
                            "poach_ads": poach_ads,
                            "sent": sku_sent,
                            "pool_checked": cursor,
                        }
                        st["phase1_poach_done_skus"][code] = {"ts": _now_vn(), "sent": sku_sent, "pool_checked": cursor}
                        _save_state(st)

                # ==================== PHASE 2: HIGH-SALES RELEVANT CREATORS 15%+5% FREE SAMPLE ====================
                if phase in ("scale", "all") and not summary["captcha_hit"]:
                    already_today = int(st.get("phase1_sent") or 0) + int(st.get("c_shop_phase1_sent") or 0) + int(st.get("phase2_sent") or 0)
                    need_phase2 = max(0, int(target_total) - already_today)
                    print(
                        f"\n================ PHASE 2: B店 相关类高销量达人 15%+5% 免费寄样(手动审核) | 今日已发={already_today} 需补冲={need_phase2} 人 ================",
                        flush=True,
                    )
                    # Level bands in strict high-sales descending priority:
                    #   Band 1: Lv.5-6 (up to lv56_phase2_cap of remaining golden quota!)
                    #   Band 2: Lv.3-4 (UNLIMITED! High sales & proven GMV)
                    #   Band 3: Lv.1-2 (UNLIMITED! Ranked by units_sold & video_gmv DESC)
                    #   Band 4: Lv.0-4 fallback (UNLIMITED!)
                    lv56_budget = min(int(lv56_phase2_cap), max(0, rem_56))
                    lv56_used_p2 = 0
                    p2_batch_no = 0
                    kw_cursor = {c: 0 for c in active_b_codes}
                    alg_cycle = [[5, 4], [4, 1], [3, 5], [1, 4]]
                    empty_streak = 0

                    while summary["phase2_b_sent"] < need_phase2 and not summary["captcha_hit"]:
                        if empty_streak >= 8:
                            print("  [STOP] 8 consecutive empty sweeps in Phase 2, halting cleanly.", flush=True)
                            break
                        code = active_b_codes[p2_batch_no % len(active_b_codes)]
                        meta = SKU_META[code]
                        pid = meta["b_pid"]
                        rem_need = need_phase2 - summary["phase2_b_sent"]
                        bsize = min(50, rem_need)

                        # Choose highest-sales creator level band first!
                        if lv56_used_p2 < lv56_budget and (lv56_budget - lv56_used_p2) >= 20:
                            lv_band = [5, 6]
                            band_tag = "L56"
                            bsize = min(bsize, lv56_budget - lv56_used_p2)
                        elif empty_streak < 2:
                            lv_band = [3, 4]
                            band_tag = "L34"
                        elif empty_streak < 5:
                            lv_band = [1, 2]
                            band_tag = "L12"
                        else:
                            lv_band = [0, 1, 2, 3, 4]
                            band_tag = "L04"

                        all_kws = meta["phase2_keywords"]
                        start_k = kw_cursor[code] % len(all_kws)
                        # Pass 3 rotating vertical keywords per sweep (+ broad fallback on final band)
                        kws_slice = [all_kws[(start_k + j) % len(all_kws)] for j in range(3)]
                        if band_tag == "L04":
                            kws_slice.append("")
                        kw_cursor[code] += 2
                        algs = alg_cycle[(p2_batch_no // len(active_b_codes)) % len(alg_cycle)]

                        p2_batch_no += 1
                        plan_name = f"B_FS15_5_{meta['plan_tag']}_{band_tag}_{datetime.now(VN_TZ).strftime('%m%d')}_{p2_batch_no}"[:30]
                        msg_vi = build_phase2_freesample_msg_vi(code, PHASE2_STD_COMM, PHASE2_ADS_COMM)

                        time.sleep(random.uniform(4.5, 7.0))
                        rjs = _send_phase2_high_sales_batch(
                            pg,
                            pid=pid,
                            code=code,
                            keywords=kws_slice,
                            creator_levels=lv_band,
                            algorithms=algs,
                            known_lower=all_known_b,
                            plan_name=plan_name,
                            msg_vi=msg_vi,
                            batch_size=bsize,
                            min_units_prefer=5 if band_tag in ("L56", "L34") else 1,
                        )
                        if rjs.get("captcha"):
                            summary["captcha_hit"] = True
                            print(f"  [CAPTCHA STOP] Phase 2 {code}/{band_tag}: {rjs.get('message')}", flush=True)
                            break

                        if rjs.get("ok") and rjs.get("invitation_id"):
                            empty_streak = 0
                            hs = list(rjs.get("handles") or [])
                            inv_id = str(rjs["invitation_id"])
                            cnt = len(hs)
                            summary["phase2_b_sent"] += cnt
                            summary["per_sku_phase2"][code] = summary["per_sku_phase2"].get(code, 0) + cnt
                            if band_tag == "L56":
                                lv56_used_p2 += cnt
                                rem_56 = max(0, rem_56 - cnt)
                            all_known_b.update(h.lower() for h in hs)
                            pr = bp.setdefault(pid, {"total_invited": 0, "invited_handles": []})
                            pr["invited_handles"] = sorted(set(pr.get("invited_handles") or []) | set(hs))
                            pr["total_invited"] = int(pr.get("total_invited") or 0) + cnt
                            ledger["total_invited"] = int(ledger.get("total_invited") or 0) + cnt
                            wf3._save_ledger(ledger)
                            outreach_dedup.record_invited_handles("b_shop", hs, product_id=pid, invitation_id=inv_id)
                            b_rec = {
                                "phase": "phase2_high_sales_fs15_5",
                                "sku_code": code,
                                "pid": pid,
                                "band": band_tag,
                                "keywords": kws_slice,
                                "plan_name": plan_name,
                                "std_comm": PHASE2_STD_COMM,
                                "ads_comm": PHASE2_ADS_COMM,
                                "free_sample": True,
                                "manual_review_only": True,
                                "sent_cnt": cnt,
                                "avg_units": rjs.get("avg_units", 0),
                                "max_units": rjs.get("max_units", 0),
                                "overlap_removed": rjs.get("overlap_removed", 0),
                                "invitation_id": inv_id,
                                "ts": _now_vn(),
                            }
                            st["phase2_sent"] = int(st.get("phase2_sent") or 0) + cnt
                            st["batches"].append(b_rec)
                            _save_state(st)
                            tot_now = int(st.get("phase1_sent") or 0) + int(st.get("c_shop_phase1_sent") or 0) + int(st.get("phase2_sent") or 0)
                            print(
                                f"  ✅ [P2 {code} {band_tag} #{p2_batch_no}] {plan_name} | 15%+5% 免样手审 | "
                                f"sent={cnt} (均销={rjs.get('avg_units')} 最高={rjs.get('max_units')}单) | "
                                f"ID={inv_id} | 今日总进度={tot_now}/{target_total}",
                                flush=True,
                            )
                        else:
                            empty_streak += 1
                            if band_tag == "L56" and rjs.get("code") not in (None, 0):
                                # If Lv5-6 quota hit a boundary, fall through immediately to unlimited Lv3-4
                                lv56_used_p2 = lv56_budget
                                empty_streak = 0
                            print(
                                f"  · [P2 {code} {band_tag} #{p2_batch_no}] note={rjs.get('note')} code={rjs.get('code')} "
                                f"msg={rjs.get('message')} raw={str(rjs.get('raw_resp') or '')[:120]}",
                                flush=True,
                            )

                summary["quota_after_b"] = _read_live_quota(pg, B_SHOP_ID)
            finally:
                try:
                    pg.close()
                except Exception:
                    pass

    summary["total_sent_this_run"] = summary["phase1_b_sent"] + summary["phase1_c_sent"] + summary["phase2_b_sent"]
    summary["finished_at_vn"] = _now_vn()
    st["last_run_summary"] = summary
    _save_state(st)
    print("\n=== WF3I BLITZ COMPLETE ===", json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description="WF3I 6-SKU Original-Creator Zero-Sample Poach + High-Sales 15%+5% Free-Sample Scale Blitz")
    ap.add_argument("--phase", choices=["poach", "scale", "all"], default="all")
    ap.add_argument("--target-total", type=int, default=2000)
    ap.add_argument("--no-c-shop", action="store_true")
    ap.add_argument("--include-vn-seeds", action="store_true", help="Also include unverified Bing VN video seeds in Phase 1 (default: FastMoss verified originals only)")
    ap.add_argument("--lv56-phase2-cap", type=int, default=250)
    ap.add_argument("--cdp-port", type=int, default=9223)
    ap.add_argument("--skus", default="", help="Optional comma-separated SKU codes e.g. '#14,#07' (default: all 6 arrived SKUs)")
    args = ap.parse_args()
    sku_list = [s.strip() for s in args.skus.split(",") if s.strip()] if args.skus else None
    run_blitz(
        phase=args.phase,
        target_total=args.target_total,
        include_c_shop=not args.no_c_shop,
        include_vn_seeds_in_phase1=bool(args.include_vn_seeds),
        lv56_phase2_cap=args.lv56_phase2_cap,
        cdp_port=args.cdp_port,
        skus=sku_list,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
