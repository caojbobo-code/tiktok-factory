#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WF3J — Official TikTok Shop P0 Zero-CAPTCHA 4,000+4,000 Category-Bundled Creator Outreach & IM Double-Touch Engine.

Boss Directive (2026-12-30):
  1. "建联今天的达人 B C店各 4000人 产品和对应类目相关的达人优先 额度都有 你自己看下 用掉"
  2. "增加一点达人愿意申请的意愿 按目前这套模式下去的话 一天真正发出去的样不到100
      就需要要么邀约更多的达人 要么邀请相同数量达人的前提下 增加达人申请的意愿"
  3. "2.怎么样发建联消息这些环节记得优化下"

Core Architecture (100% Official TikTok Shop Open API 202508 + 202412 — ZERO CAPTCHA · ZERO Browser · ZERO Hubstudio):
  - Discovery (`POST /affiliate_seller/202508/marketplace_creators/search`):
      * Exact product-category matching FIRST:
        - `601450` Beauty & Personal Care -> bundles `#N8 + #06 + #04` (3 SKUs in 1 invite!)
        - `600001` Home Supplies          -> bundles `#01B + #14 + #07` (3 SKUs in 1 invite!)
        - `600024` Kitchenware            -> bundles `#07 + #14 + #01B` (3 SKUs in 1 invite!)
        - Adjacent high-converting Lifestyle/Daily-Use categories -> bundles ALL 6 in-stock hero SKUs!
      * Prioritizes "Hungry Active Short-Video KOCs" (`Lv.1-4` unlimited quota tier + `UNITS_SOLD_RANGE_10_100`
        -> `GMV_RANGE_100_1000` -> `UNITS_SOLD_RANGE_0_10` -> `GMV_RANGE_0_100`, strictly requiring active video views
        or proven followers so ZERO quota is wasted on dead Lv.0 shells or unreachable Lv.7-8 megastars!).
  - Target Collaboration (`POST /affiliate_seller/202508/target_collaborations`):
      * Packs 50 creators × 3-6 category-matched SKUs per API call (80 calls = 4,000 creators/shop!).
      * Creator-facing Vietnamese titles (<=30 chars, NO robotic internal IDs!) + 5-trigger Vietnamese pitch (<=495 chars)
        + 30-day invitation window (`end_time = now + 30d`).
      * HARD-LOCKED Mode A Manual Review: `free_sample_rule = {"has_free_sample": True, "is_sample_approval_exempt": False}`.
      * STRICT L0 C-Shop Guardrails: `assert_c_shop_zero_ads`, NEVER sends `shop_ads_commission_rate`, NEVER mentions
        Ads / GMV Max / Kim Cát anywhere in C-shop titles, invitation messages, or IM DMs!
      * Cross-product 30-day dedup (`creator_outreach_dedup.py`) + conflict auto-heal + batch split on single bad open_id.
  - Official P0 IM Messaging Optimization (`POST /affiliate_seller/202508/conversations` + `202412` messages):
      * Stage A (`im_double_touch`): Picks the Top-scoring invited creators (highest `video_gmv` & active views) and sends
        a 1-2 Combo IM Double-Touch (`TEXT` personalized with `@username` + clickable `PRODUCT_CARD` so creators can 1-tap
        request the 0Đ sample right inside chat!). Auto-stops cleanly on TikTok weekly IM quota boundary.
      * Stage B (`im_inbox_reply`): Zero-CAPTCHA official API auto-reply for UNREPLIED creator messages on BOTH B-shop & C-shop,
        sending a warm Vietnamese reply + clickable `PRODUCT_CARD` (with 12h per-creator dedup).
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import random
import re
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "workflows"))

import engine.b_shop_p0_official_api as b_api
import engine.c_shop_official_api as c_api
import workflows.creator_outreach_dedup as outreach_dedup

VN_TZ = timezone(timedelta(hours=7))
STATE_PATH = ROOT / "config" / "wf3j_p0_outreach_state.json"
B_LEDGER_PATH = ROOT / "config" / "wf3_outreach_ledger.json"
C_LEDGER_PATH = ROOT / "config" / "gncn_outreach_ledger.json"
IM_LEDGER_PATH = ROOT / "config" / "wf6_followup_ledger.json"

INVITATION_EXPIRY_DAYS = 30
MAX_CREATORS_PER_GROUP = 50
SELLER_ZALO_DISPLAY = "0789.350.721"
_FILE_LOCK = threading.Lock()

# Forbidden substrings in ANY C-shop title, invite message, or IM message (L0 anti-association + 0-ads lock!)
C_SHOP_FORBIDDEN_WORDS = ("kim cát", "kim cat", "gmv max", "ads", "quảng cáo", "bơm quỹ")

# Verified live in-stock 6 Hero SKUs (Binh Duong warehouse)
SHOP_SKUS: dict[str, dict[str, str]] = {
    "b_shop": {
        "#N8": "1739227277968115086",   # 601450 Beauty: Nano Hair Remover
        "#06": "1739046694427854222",   # 601450 Beauty: Magic Volume Comb
        "#04": "1739046736000812430",   # 601450 Beauty: PU Body Lotion Puff
        "#01B": "1739046218178463118",  # 600001 Home: Bathroom Magic Eraser
        "#14": "1739046797641680270",   # 600001 Home: Alloy Crevice Brush
        "#07": "1739412889486132622",   # 600024 Kitchen: Stainless Y-Peeler
    },
    "c_shop": {
        "#N8": "1739316723105105369",
        "#06": "1739317249046185433",
        "#04": "1739317419875796441",
        "#01B": "1739317132773983705",
        "#14": "1739317084282324441",
        "#07": "1739317285828134361",
    },
}

# Category-First Multi-SKU Bundles: 1 Creator Quota Slot -> 3 to 6 Hot Free-Sample Choices!
CATEGORY_LANES: list[dict[str, Any]] = [
    {
        "lane_id": "beauty_3pack",
        "label": "Làm đẹp & Chăm sóc cá nhân (601450)",
        "share": 0.45,
        "category_ids": ["601450"],
        "sku_codes": ["#N8", "#06", "#04"],
        "primary_sku": "#N8",
        "keywords": [
            "", "review", "skincare", "lam dep", "duong da", "body",
            "toc", "makeup", "my pham", "tay long", "cham soc da", "unbox",
            "koc", "san sale", "dep", "trang da", "spa", "hair",
        ],
    },
    {
        "lane_id": "home_3pack",
        "label": "Đồ gia dụng & Vệ sinh nhà cửa (600001)",
        "share": 0.30,
        "category_ids": ["600001"],
        "sku_codes": ["#01B", "#14", "#07"],
        "primary_sku": "#01B",
        "keywords": [
            "", "gia dung", "don nha", "ve sinh", "nha cua", "meo vat",
            "tien ich", "review", "nha tam", "decor", "unbox", "thong minh",
            "koc", "san sale", "do dung", "sach se", "phong tam", "lau don",
        ],
    },
    {
        "lane_id": "kitchen_3pack",
        "label": "Đồ dùng nhà bếp & Nấu ăn (600024)",
        "share": 0.18,
        "category_ids": ["600024"],
        "sku_codes": ["#07", "#14", "#01B"],
        "primary_sku": "#07",
        "keywords": [
            "", "nha bep", "nau an", "do bep", "gia dung", "noi tro",
            "review", "tien ich", "meo vat", "mon ngon", "unbox", "bep",
            "koc", "san sale", "trai cay", "rau cu", "an uong",
        ],
    },
    {
        "lane_id": "lifestyle_6pack",
        "label": "Đời sống & Mẹ Bé / Gia dụng điện (All 6 Hero SKUs)",
        "share": 0.07,
        "category_ids": ["605196", "602284", "601152"],
        "sku_codes": ["#N8", "#06", "#04", "#01B", "#14", "#07"],
        "primary_sku": "#N8",
        "keywords": [
            "", "review", "gia dung", "me be", "lam dep", "tien ich",
            "san sale", "unbox", "koc", "do dung", "thoi trang", "chăm sóc",
        ],
    },
]

# Discovery tiers ordered from HIGHEST proven sales + free-sample hunger -> broad active micro-KOCs
SEARCH_TIERS: list[dict[str, Any]] = [
    {"tier": "T1_U10_100", "filter": {"units_sold_ranges": ["UNITS_SOLD_RANGE_10_100"]}, "max_pages": 12},
    {"tier": "T2_GMV100_1K", "filter": {"gmv_ranges": ["GMV_RANGE_100_1000"]}, "max_pages": 12},
    {"tier": "T3_U0_10", "filter": {"units_sold_ranges": ["UNITS_SOLD_RANGE_0_10"]}, "max_pages": 12},
    {"tier": "T4_GMV0_100", "filter": {"gmv_ranges": ["GMV_RANGE_0_100"]}, "max_pages": 12},
]


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def _today_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d")


def _load_json(path: Path, default: Any) -> Any:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8-sig"))
        except Exception:
            pass
    return default


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _call_shop_api(
    shop: str,
    path: str,
    method: str = "POST",
    query_params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if shop == "b_shop":
        return b_api.call_b_p0_api(path, method=method, query_params=query_params, json_body=json_body, include_shop_cipher=True)
    if shop == "c_shop":
        c_api.assert_c_shop_zero_ads(path)
        return c_api.call_p0_api("console_samples", path, method=method, query_params=query_params, json_body=json_body, include_shop_cipher=True)
    raise ValueError(f"Unsupported shop: {shop}")


def build_invitation_copy(shop: str, lane_id: str, batch_seq: int = 1) -> tuple[str, str]:
    """Build creator-facing high-conversion Vietnamese title (<=30 chars) & message (<=495 chars).
    Enforces strict L0 C-shop anti-association & zero-ads compliance."""
    tag_s = str(batch_seq % 100)
    if shop == "b_shop":
        titles = {
            "beauty_3pack": f"Mau 0D LamDep 3Ma+20%HH #{tag_s}",
            "home_3pack": f"Mau 0D GiaDung 3Ma+20%HH #{tag_s}",
            "kitchen_3pack": f"Mau 0D NhaBep 3Ma+20%HH #{tag_s}",
            "lifestyle_6pack": f"Mau 0D 6Ma Hot+20%HH #{tag_s}",
        }
        hooks = {
            "beauty_3pack": "3 mã làm đẹp siêu dễ lên xu hướng (Đá tẩy lông Nano + Lược tạo phồng chân tóc + Mút PU thoa kem body)",
            "home_3pack": "3 mã gia dụng quay 15s thấy sạch ngay (Mút tẩy cặn canxi kính + Bàn chải cọ khe hợp kim + Dao bào inox chữ Y)",
            "kitchen_3pack": "3 mã bếp-gia dụng cực dễ chốt đơn (Dao bào inox chữ Y sắc bén + Bàn chải cọ khe + Mút tẩy cặn canxi kính)",
            "lifestyle_6pack": "trọn bộ 6 mã hot Làm Đẹp + Gia Dụng bán chạy nhất tại kho (chọn gộp nhiều mã gửi 1 kiện)",
        }
        title = titles.get(lane_id, f"Mau 0D Hot 3Ma+20%HH #{tag_s}")[:30]
        msg = (
            f"Chào bạn ❤️ Kho lớn 5.000m² Bình Dương (Shop Kim Cát) TẶNG MẪU 0Đ {hooks.get(lane_id, hooks['beauty_3pack'])}!\n"
            f"• Nhận gộp 2-3 mã trong 1 kiện hỏa tốc, DUYỆT MẪU SIÊU NHANH trong ngày.\n"
            f"• Hoa hồng 20% (15% chuẩn + 5% Ads GMV Max) — clip quay thực tế 15-30s được đội Ads bơm quỹ kéo view!\n"
            f"• Giá sale 50% + Voucher Xtra cực dễ ra đơn.\n"
            f"• Bấm nhận mẫu 0Đ ngay hoặc nhắn Zalo {SELLER_ZALO_DISPLAY} gửi @ID để duyệt ưu tiên 10 phút ✨"
        )
        return title, msg[:495]

    # C-SHOP (`Góc Nhà Của Nàng`): STRICT L0 ZERO ADS / ZERO KIM CÁT!
    titles_c = {
        "beauty_3pack": f"Mau 0D LamDep 3Ma+15%HH #{tag_s}",
        "home_3pack": f"Mau 0D GiaDung 3Ma+15%HH #{tag_s}",
        "kitchen_3pack": f"Mau 0D NhaBep 3Ma+15%HH #{tag_s}",
        "lifestyle_6pack": f"Mau 0D 6Ma Hot+15%HH #{tag_s}",
    }
    hooks_c = {
        "beauty_3pack": "3 mã làm đẹp siêu dễ quay 15-30s (Đá tẩy lông Nano + Lược tạo phồng chân tóc + Mút PU thoa kem body)",
        "home_3pack": "3 mã gia dụng thực tế cực dễ chốt đơn (Mút tẩy cặn canxi kính + Bàn chải cọ khe hợp kim + Dao bào inox chữ Y)",
        "kitchen_3pack": "3 mã nhà bếp tiện ích bán chạy (Dao bào inox chữ Y nguyên khối + Bàn chải cọ khe + Mút tẩy cặn canxi kính)",
        "lifestyle_6pack": "trọn bộ 6 mã hot Gia Dụng & Chăm Sóc Cá Nhân tại kho Bình Dương (chọn gộp gửi nhanh 1 kiện)",
    }
    title_c = titles_c.get(lane_id, f"Mau 0D Hot 3Ma+15%HH #{tag_s}")[:30]
    msg_c = (
        f"Chào bạn ❤️ Kho Bình Dương (Shop Góc Nhà Của Nàng) TẶNG MẪU 0Đ {hooks_c.get(lane_id, hooks_c['home_3pack'])}!\n"
        f"• Chọn gộp 2-3 mã gửi 1 kiện nhanh 24h, DUYỆT MẪU SIÊU NHANH trong ngày.\n"
        f"• Hoa hồng chuẩn 15% + Giá đã sale 50% + Voucher Xtra & Combo mua nhiều giảm sâu — cực dễ lên đơn tự nhiên!\n"
        f"• Sản phẩm thực tế quay 15-30s thấy rõ hiệu quả ngay.\n"
        f"• Bấm nhận mẫu 0Đ ngay hoặc nhắn Zalo {SELLER_ZALO_DISPLAY} gửi @ID duyệt ưu tiên 10 phút ✨"
    )
    low_check = (title_c + " " + msg_c).lower()
    for bad in C_SHOP_FORBIDDEN_WORDS:
        if bad in low_check:
            raise ValueError(f"L0 C-SHOP VIOLATION: Forbidden term '{bad}' in C-shop copy!")
    return title_c, msg_c[:495]


def build_im_double_touch_text(shop: str, username: str, lane_id: str) -> str:
    """Personalized direct IM nudge paired with a clickable PRODUCT_CARD right after Target Collab."""
    u = str(username or "").strip().lstrip("@")
    greet = f"@{u}" if u else "bạn"
    lane_vi = {
        "beauty_3pack": "3 mã làm đẹp siêu hot (Đá tẩy lông Nano / Lược phồng tóc / Mút PU thoa body)",
        "home_3pack": "3 mã gia dụng siêu dễ ra đơn (Mút tẩy cặn canxi / Bàn chải cọ khe / Dao bào inox)",
        "kitchen_3pack": "3 mã bếp tiện ích (Dao bào inox chữ Y / Bàn chải cọ khe / Mút tẩy cặn canxi)",
        "lifestyle_6pack": "trọn bộ 6 mã hot Gia Dụng & Làm Đẹp",
    }.get(lane_id, "bộ mã hot kho Bình Dương")

    if shop == "b_shop":
        return (
            f"Chào {greet} ❤️ Kho Bình Dương (Shop Kim Cát) vừa gửi lời mời TẶNG MẪU 0Đ {lane_vi} "
            f"(HH 15% + 5% Ads = 20%, giá sale 50% + Voucher Xtra, team Ads sẵn quỹ kéo view cho clip lên sớm!). "
            f"Bạn bấm thẻ sản phẩm bên dưới để yêu cầu mẫu 0Đ ngay hoặc nhắn Zalo {SELLER_ZALO_DISPLAY} gửi @ID để mình duyệt ưu tiên trong 10 phút nha ✨"
        )
    msg_c = (
        f"Chào {greet} ❤️ Kho Bình Dương (Shop Góc Nhà Của Nàng) vừa gửi lời mời TẶNG MẪU 0Đ {lane_vi} "
        f"(HH chuẩn 15%, giá đã sale 50% + Voucher Xtra & Combo mua nhiều cực dễ chốt đơn tự nhiên!). "
        f"Bạn bấm thẻ sản phẩm bên dưới yêu cầu mẫu 0Đ ngay hoặc nhắn Zalo {SELLER_ZALO_DISPLAY} gửi @ID để mình duyệt ưu tiên trong 10 phút nhé ✨"
    )
    for bad in C_SHOP_FORBIDDEN_WORDS:
        if bad in msg_c.lower():
            raise ValueError(f"L0 C-SHOP VIOLATION: Forbidden term '{bad}' in C-shop IM copy!")
    return msg_c


def build_product_list_payload(shop: str, sku_codes: list[str], std_comm_pct: int = 15, ads_comm_pct: int = 5) -> list[dict[str, Any]]:
    """Construct official 202508 `products` array. Strictly omits `shop_ads_commission_rate` on C-shop (L0 zero-ads!)."""
    sku_map = SHOP_SKUS[shop]
    out: list[dict[str, Any]] = []
    for code in sku_codes:
        pid = sku_map.get(code)
        if not pid:
            continue
        item: dict[str, Any] = {
            "id": str(pid),
            "target_commission_rate": int(std_comm_pct) * 100,
        }
        if shop == "b_shop" and int(ads_comm_pct) > 0:
            item["shop_ads_commission_rate"] = int(ads_comm_pct) * 100
        out.append(item)
    return out


def score_creator_sample_propensity(creator: dict[str, Any], target_cat_ids: list[str]) -> float:
    """Rank creators by likelihood to APPLY for 0Đ free samples AND shoot converting short videos."""
    lv = int(creator.get("creator_level") or 0)
    views = int(creator.get("avg_ec_video_view_count") or 0)
    fol = int(creator.get("follower_count") or 0)
    cats = [str(x) for x in (creator.get("category_ids") or [])]
    try:
        vgmv = float(((creator.get("video_gmv") or {}).get("amount")) or 0.0)
    except Exception:
        vgmv = 0.0

    score = 0.0
    # 1. Exact category overlap (Boss: 产品和对应类目相关的达人优先!)
    if any(c in cats for c in target_cat_ids):
        score += 35.0
    # 2. Level sweet spot: Lv.2-4 are active, proven, and HUNGRY for 0Đ samples (and UNLIMITED quota!)
    if lv in (3, 4):
        score += 28.0
    elif lv in (1, 2):
        score += 22.0
    elif lv == 0:
        score += 5.0
    # 3. Short-video activity (short videos = #1 productivity!)
    if 300 <= views <= 15000:
        score += 25.0
    elif views >= 100:
        score += 18.0
    elif views > 0:
        score += 10.0
    elif views > 15000:
        score += 20.0
    # 4. Proven video GMV
    if vgmv >= 200:
        score += 20.0
    elif vgmv > 0:
        score += 12.0
    # 5. Micro/mid KOC follower range (1K-50K apply at highest rates)
    if 1000 <= fol <= 50000:
        score += 10.0
    elif fol >= 300:
        score += 5.0
    return round(score, 2)


def discover_category_creators_p0(
    shop: str,
    lane: dict[str, Any],
    need_count: int,
    *,
    known_handles: set[str],
    seen_open_ids: set[str],
    max_level: int = 4,
    allow_lv0_min_views: int = 50,
    allow_lv0_min_followers: int = 800,
    api_pause_s: float = 0.08,
) -> list[dict[str, Any]]:
    """Discover up to `need_count` fresh, category-matched, active short-video creators via Official P0 API (0 CAPTCHA)."""
    found: list[dict[str, Any]] = []
    cat_ids = list(lane["category_ids"])
    keywords = list(lane["keywords"])

    # Over-collect by 18% so we can sort by propensity score and pick the hungriest video KOCs!
    collect_cap = int(need_count * 1.18) + 40

    for tier_cfg in SEARCH_TIERS:
        if len(found) >= collect_cap:
            break
        tier_name = tier_cfg["tier"]
        base_filter = dict(tier_cfg["filter"])
        max_pages = int(tier_cfg["max_pages"])

        for kw in keywords:
            if len(found) >= collect_cap:
                break
            page_token = ""
            consecutive_empty_new = 0
            for pg_no in range(max_pages):
                if len(found) >= collect_cap:
                    break
                body: dict[str, Any] = {"category_ids": cat_ids, **base_filter}
                if kw:
                    body["keyword"] = kw
                qp: dict[str, Any] = {"page_size": 20}
                if page_token:
                    qp["page_token"] = page_token
                r = _call_shop_api(
                    shop,
                    "/affiliate_seller/202508/marketplace_creators/search",
                    method="POST",
                    query_params=qp,
                    json_body=body,
                )
                if not r.get("ok"):
                    # Rate limit gentle backoff once
                    if r.get("http_status") == 429 or "limit" in str(r.get("message") or "").lower():
                        time.sleep(1.5)
                        r = _call_shop_api(
                            shop,
                            "/affiliate_seller/202508/marketplace_creators/search",
                            method="POST",
                            query_params=qp,
                            json_body=body,
                        )
                    if not r.get("ok"):
                        break
                data = r.get("data") or {}
                creators = data.get("creators") or []
                if not creators:
                    break

                added_this_page = 0
                for c in creators:
                    oid = str(c.get("creator_open_id") or "").strip()
                    uname = str(c.get("username") or "").strip().lstrip("@")
                    ulow = uname.lower()
                    if not oid or not ulow:
                        continue
                    if oid in seen_open_ids or ulow in known_handles:
                        continue
                    lv = int(c.get("creator_level") or 0)
                    if lv > max_level:
                        continue
                    views = int(c.get("avg_ec_video_view_count") or 0)
                    fol = int(c.get("follower_count") or 0)
                    # Filter out zero-activity shell Lv.0 accounts (preserve quota for real active KOCs!)
                    if lv == 0 and views < allow_lv0_min_views and fol < allow_lv0_min_followers:
                        continue
                    seen_open_ids.add(oid)
                    sc = score_creator_sample_propensity(c, cat_ids)
                    try:
                        vgmv = float(((c.get("video_gmv") or {}).get("amount")) or 0.0)
                    except Exception:
                        vgmv = 0.0
                    found.append({
                        "open_id": oid,
                        "username": uname,
                        "level": lv,
                        "avg_video_views": views,
                        "follower_count": fol,
                        "video_gmv": vgmv,
                        "category_ids": c.get("category_ids") or [],
                        "tier": tier_name,
                        "lane_id": lane["lane_id"],
                        "propensity_score": sc,
                    })
                    added_this_page += 1
                    if len(found) % 250 == 0:
                        print(f"     … [{shop} · {lane['lane_id']}] 已挖掘 {len(found)}/{need_count} 位品类活跃短视频达人 (tier={tier_name}, kw='{kw}')", flush=True)

                if added_this_page == 0:
                    consecutive_empty_new += 1
                    if consecutive_empty_new >= 3:
                        break
                else:
                    consecutive_empty_new = 0

                page_token = str(data.get("next_page_token") or "")
                if not page_token:
                    break
                if api_pause_s > 0:
                    time.sleep(api_pause_s)

    found.sort(key=lambda x: (x["propensity_score"], x["video_gmv"], x["avg_video_views"], x["level"]), reverse=True)
    return found[:need_count]


def _is_quota_exhausted_error(resp: dict[str, Any]) -> bool:
    code = int(resp.get("code") or 0)
    msg = str(resp.get("message") or "").lower()
    # Common TikTok Shop Target Collaboration quota / daily limit signals
    return any(
        k in msg
        for k in (
            "quota", "limit exceeded", "maximum number", "reach the limit",
            "exceed the limit", "invitation limit", "target collaboration limit",
            "insufficient", "no remaining", "daily limit", "weekly limit",
            "exceeds the maximum", "exceeded the max",
        )
    ) or code in (16021004, 16021005, 16021015, 16021016, 16021022, 16021030)


def _extract_bad_open_ids_from_resp(data: dict[str, Any]) -> tuple[set[str], set[str]]:
    """Extract BOTH conflicted open_ids (`target_collaboration_conflicts`) and invalid open_ids (`invalid_open_id_list`)
    from TikTok Shop Open API 202508 response."""
    conflict_oids: set[str] = set()
    invalid_oids: set[str] = set()
    for cf in (data.get("target_collaboration_conflicts") or []):
        if isinstance(cf, dict):
            oid = str(cf.get("creator_user_open_id") or cf.get("creator_open_id") or "").strip()
            if oid:
                conflict_oids.add(oid)
        elif isinstance(cf, str) and cf.strip():
            conflict_oids.add(cf.strip())
    for inv in (data.get("invalid_open_id_list") or []):
        if isinstance(inv, dict):
            oid = str(inv.get("creator_user_open_id") or inv.get("creator_open_id") or inv.get("open_id") or "").strip()
            if oid:
                invalid_oids.add(oid)
        elif isinstance(inv, str) and inv.strip():
            invalid_oids.add(inv.strip())
    return conflict_oids, invalid_oids


def _send_target_collab_group(
    shop: str,
    lane: dict[str, Any],
    creators: list[dict[str, Any]],
    *,
    batch_seq: int,
    std_comm_pct: int = 15,
    ads_comm_pct: int = 5,
    depth: int = 0,
) -> dict[str, Any]:
    """Create 1 Target Collaboration (up to 50 creators × 3-6 SKUs) via Official 202508 API.
    HARD INVARIANT:
      - NEVER returns `ok=True` unless TikTok returns a REAL non-empty `target_collaboration.id`!
      - When TikTok returns `code=0` with empty `target_collaboration` due to `target_collaboration_conflicts`
        or `invalid_open_id_list`, automatically strips ONLY those bad open_ids and retries the remaining
        clean creators up to 3 times!"""
    if not creators:
        return {"ok": False, "sent_cnt": 0, "reason": "empty"}

    title, msg = build_invitation_copy(shop, lane["lane_id"], batch_seq=batch_seq)
    products = build_product_list_payload(shop, lane["sku_codes"], std_comm_pct=std_comm_pct, ads_comm_pct=ads_comm_pct)
    email = "kimcat@vnoms88.cfd" if shop == "b_shop" else "gocnha@vnoms88.cfd"
    end_s = str(int(time.time() + INVITATION_EXPIRY_DAYS * 86400))

    working = list(creators)
    all_bad_oids: set[str] = set()
    total_stripped = 0
    last_raw_data: dict[str, Any] = {}
    last_err_resp: dict[str, Any] = {}

    for attempt in range(4):
        if not working:
            conflicted_all = [c for c in creators if c["open_id"] in all_bad_oids]
            return {
                "ok": False,
                "sent_cnt": 0,
                "conflict_cnt": total_stripped,
                "conflicted_creators": conflicted_all,
                "quota_exhausted": False,
                "message": "all_creators_conflicted_or_invalid",
            }
        payload: dict[str, Any] = {
            "name": title[:30],
            "message": msg[:495],
            "end_time": end_s,
            "products": products,
            "seller_contact_info": {"email": email},
            # HARD-LOCKED Mode A Manual Review (NEVER auto-approve free samples!)
            "free_sample_rule": {"has_free_sample": True, "is_sample_approval_exempt": False},
            "creator_user_open_ids": [c["open_id"] for c in working],
        }
        r = _call_shop_api(shop, "/affiliate_seller/202508/target_collaborations", method="POST", json_body=payload)
        last_err_resp = r

        # Transient rate limit -> calm backoff & retry
        if not r.get("ok") and (r.get("http_status") == 429 or "too many requests" in str(r.get("message") or "").lower() or "rate" in str(r.get("message") or "").lower()):
            time.sleep(2.5 * (attempt + 1))
            continue

        if not r.get("ok"):
            if _is_quota_exhausted_error(r):
                return {
                    "ok": False,
                    "sent_cnt": 0,
                    "quota_exhausted": True,
                    "code": r.get("code"),
                    "message": r.get("message"),
                }
            break

        data = r.get("data") or {}
        last_raw_data = data
        tc_id = str(((data.get("target_collaboration") or {}).get("id")) or data.get("id") or "").strip()
        conflict_oids, invalid_oids = _extract_bad_open_ids_from_resp(data)
        bad_oids = conflict_oids | invalid_oids
        all_bad_oids.update(bad_oids)

        # SUCCESS ONLY WHEN A REAL NON-EMPTY target_collaboration.id WAS CREATED!
        if tc_id:
            sent_creators = [c for c in working if c["open_id"] not in bad_oids]
            conflicted_all = [c for c in creators if c["open_id"] in all_bad_oids]
            return {
                "ok": True,
                "invitation_id": tc_id,
                "title": title,
                "sent_cnt": len(sent_creators),
                "conflict_cnt": total_stripped + (len(working) - len(sent_creators)),
                "sent_creators": sent_creators,
                "conflicted_creators": conflicted_all,
                "product_ids": [p["id"] for p in products],
                "quota_exhausted": False,
            }

        # TikTok returned code=0 with NO target_collaboration.id -> strip bad open_ids & retry immediately!
        if bad_oids:
            before_n = len(working)
            working = [c for c in working if c["open_id"] not in bad_oids]
            stripped_now = before_n - len(working)
            total_stripped += stripped_now
            if stripped_now > 0 and working:
                time.sleep(0.25)
                continue
        # Otherwise unknown empty-ID rejection (e.g. invalid_product_id_list or hidden error)
        break

    # Fallback split ONCE if a group >= 10 still failed due to creator/invalid issue (never loops infinitely!)
    err_msg = str(last_err_resp.get("message") or "")
    raw_s = json.dumps(last_raw_data, ensure_ascii=False)[:220] if last_raw_data else ""
    if depth < 1 and len(working) >= 10 and (
        any(k in err_msg.lower() for k in ("open_id", "creator", "conflict", "invalid", "level", "duplicate"))
        or (last_err_resp.get("ok") and not last_raw_data.get("invalid_product_id_list"))
    ):
        mid = len(working) // 2
        left = _send_target_collab_group(shop, lane, working[:mid], batch_seq=batch_seq, std_comm_pct=std_comm_pct, ads_comm_pct=ads_comm_pct, depth=depth + 1)
        right = _send_target_collab_group(shop, lane, working[mid:], batch_seq=batch_seq + 1000, std_comm_pct=std_comm_pct, ads_comm_pct=ads_comm_pct, depth=depth + 1)
        sent_all = list(left.get("sent_creators") or []) + list(right.get("sent_creators") or [])
        conf_all = list(left.get("conflicted_creators") or []) + list(right.get("conflicted_creators") or [])
        ids = [x for x in (left.get("invitation_id"), right.get("invitation_id")) if x]
        if sent_all and ids:
            return {
                "ok": True,
                "invitation_id": ",".join(ids),
                "title": title,
                "sent_cnt": len(sent_all),
                "conflict_cnt": len(creators) - len(sent_all),
                "sent_creators": sent_all,
                "conflicted_creators": conf_all,
                "product_ids": [p["id"] for p in products],
                "quota_exhausted": bool(left.get("quota_exhausted") or right.get("quota_exhausted")),
            }

    return {
        "ok": False,
        "sent_cnt": 0,
        "conflict_cnt": total_stripped,
        "conflicted_creators": [c for c in creators if c["open_id"] in all_bad_oids],
        "quota_exhausted": False,
        "code": last_err_resp.get("code"),
        "message": f"{err_msg} raw={raw_s}".strip(),
    }


def _persist_conflicted_handles(shop: str, conflicted_creators: list[dict[str, Any]], product_ids: list[str], known_handles: set[str]) -> int:
    """Persist TikTok-returned conflicted/invalid creators into 30d dedup so future batches
    NEVER waste 24h invitation-group slots on repeat `conflict=49, sent=1` collisions!"""
    hs = [str(c.get("username") or "").strip().lstrip("@") for c in (conflicted_creators or []) if str(c.get("username") or "").strip()]
    if not hs:
        return 0
    known_handles.update(h.lower() for h in hs)
    pid_str = ",".join(product_ids or [])
    with _FILE_LOCK:
        outreach_dedup.record_invited_handles(shop, hs, product_id=pid_str, invitation_id="platform_conflict_dedup")
    return len(hs)


def _persist_shop_batch(shop: str, batch_rec: dict[str, Any], handles: list[str], state: dict[str, Any]) -> None:
    """Thread-safe atomic persist of every confirmed batch into:
    1) 30-day dedup ledger (`creator_outreach_30d_dedup.json`)
    2) WF3J state (`config/wf3j_p0_outreach_state.json`)
    3) Shop native outreach ledger (`wf3_outreach_ledger.json` or `gncn_outreach_ledger.json`) for :8788 dashboard parity!"""
    inv_id = str(batch_rec.get("invitation_id") or "")
    pid_str = ",".join(batch_rec.get("product_ids") or [])
    with _FILE_LOCK:
        outreach_dedup.record_invited_handles(shop, handles, product_id=pid_str, invitation_id=inv_id)

        # Always reload latest STATE_PATH under lock so parallel B & C threads never overwrite each other!
        today = _today_vn()
        live_st = _load_json(STATE_PATH, {"date_vn": today, "shops": {}})
        if live_st.get("date_vn") != today:
            live_st = {"date_vn": today, "shops": {}}
        shop_st = live_st.setdefault("shops", {}).setdefault(shop, {"today_sent": 0, "batches": [], "im_sent": 0, "im_replies": 0})
        shop_st["today_sent"] = int(shop_st.get("today_sent") or 0) + len(handles)
        shop_st["batches"].append(batch_rec)
        live_st["updated_at_vn"] = _now_vn()
        _save_json(STATE_PATH, live_st)

        if shop == "b_shop":
            led = _load_json(B_LEDGER_PATH, {"total_invited": 0, "by_product": {}, "batches": []})
            led["total_invited"] = int(led.get("total_invited") or 0) + len(handles)
            led.setdefault("batches", []).append({
                "plan_name": batch_rec["title"],
                "lane_id": batch_rec["lane_id"],
                "product_ids": batch_rec["product_ids"],
                "count": len(handles),
                "invitation_id": inv_id,
                "mode": "wf3j_p0_official_api",
                "sent_at": batch_rec["ts_vn"],
            })
            _save_json(B_LEDGER_PATH, led)
        elif shop == "c_shop":
            cled = _load_json(C_LEDGER_PATH, {"invited_handles": [], "target_batches": []})
            existing_set = {str(h).strip().lstrip("@").lower() for h in (cled.get("invited_handles") or [])}
            for h in handles:
                if h.lower() not in existing_set:
                    cled.setdefault("invited_handles", []).append(h)
                    existing_set.add(h.lower())
            cled.setdefault("target_batches", []).append({
                "plan_name": batch_rec["title"],
                "lane_id": batch_rec["lane_id"],
                "product_count": len(batch_rec["product_ids"]),
                "std_comm": 15,
                "ads_comm": 0,
                "free_sample_manual": True,
                "sent_cnt": len(handles),
                "sent": True,
                "invitation_id": inv_id,
                "mode": "wf3j_p0_official_api_zero_ads",
                "ts": batch_rec["ts_vn"],
            })
            _save_json(C_LEDGER_PATH, cled)


def run_im_double_touch_for_top_creators(
    shop: str,
    invited_creators: list[dict[str, Any]],
    *,
    max_im_send: int = 40,
    pause_s: float = 1.25,
) -> dict[str, Any]:
    """Send 1-2 Combo Official IM Double-Touch (personalized TEXT + clickable PRODUCT_CARD)
    to the highest-propensity invited creators (`video_gmv` & active views).
    Calmly backs off on transient QPS rate limits (`Too many requests`), and stops cleanly on real weekly IM quota."""
    if max_im_send <= 0 or not invited_creators:
        return {"ok": True, "im_sent": 0, "cards_sent": 0, "quota_hit": False}

    # Pick top-value short-video creators (highest propensity + video views + video GMV)
    ranked = sorted(
        invited_creators,
        key=lambda c: (c.get("video_gmv", 0.0) > 0, c.get("propensity_score", 0.0), c.get("avg_video_views", 0)),
        reverse=True,
    )
    sku_map = SHOP_SKUS[shop]
    lane_primary_pid = {ln["lane_id"]: sku_map[ln["primary_sku"]] for ln in CATEGORY_LANES}

    im_sent = 0
    cards_sent = 0
    quota_hit = False
    quota_msg = ""
    sent_handles: list[str] = []

    for c in ranked[:max_im_send]:
        oid = c["open_id"]
        uname = c["username"]
        lane_id = c.get("lane_id") or "beauty_3pack"
        primary_pid = lane_primary_pid.get(lane_id, next(iter(sku_map.values())))

        r_cv = _call_shop_api(
            shop,
            "/affiliate_seller/202508/conversations",
            method="POST",
            json_body={"creator_open_id": oid, "only_need_conversation_id": False},
        )
        if not r_cv.get("ok") and ("too many requests" in str(r_cv.get("message") or "").lower() or r_cv.get("http_status") == 429):
            time.sleep(3.5)
            r_cv = _call_shop_api(
                shop,
                "/affiliate_seller/202508/conversations",
                method="POST",
                json_body={"creator_open_id": oid, "only_need_conversation_id": False},
            )
        if not r_cv.get("ok"):
            msg_l = str(r_cv.get("message") or "").lower()
            if any(k in msg_l for k in ("quota", "weekly", "daily", "conversation limit", "outreach limit", "too many requests")):
                quota_hit = True
                quota_msg = str(r_cv.get("message") or "")
                print(f"  [{shop} IM触达止步] 触发平台私信触达/频控边界 ({quota_msg})，已安全停止 (已发 {im_sent} 位)。", flush=True)
                break
            continue

        conv_id = str(
            ((r_cv.get("data") or {}).get("conversation_id"))
            or (((r_cv.get("data") or {}).get("conversation") or {}).get("id"))
            or ""
        )
        if not conv_id:
            continue

        text_body = build_im_double_touch_text(shop, uname, lane_id)
        r_m1 = _call_shop_api(
            shop,
            f"/affiliate_seller/202412/conversations/{conv_id}/messages",
            method="POST",
            json_body={"msg_type": "TEXT", "content": json.dumps({"content": text_body}, ensure_ascii=False)},
        )
        if not r_m1.get("ok") and ("too many requests" in str(r_m1.get("message") or "").lower() or r_m1.get("http_status") == 429):
            time.sleep(3.5)
            r_m1 = _call_shop_api(
                shop,
                f"/affiliate_seller/202412/conversations/{conv_id}/messages",
                method="POST",
                json_body={"msg_type": "TEXT", "content": json.dumps({"content": text_body}, ensure_ascii=False)},
            )
        if not r_m1.get("ok"):
            msg_l = str(r_m1.get("message") or "").lower()
            if any(k in msg_l for k in ("quota", "weekly", "daily", "limit", "exceed", "reach", "max")):
                quota_hit = True
                quota_msg = str(r_m1.get("message") or "")
                print(f"  [{shop} IM发信止步] 触发私信额度边界 ({quota_msg})，已发 {im_sent} 位。", flush=True)
                break
            continue
        im_sent += 1
        sent_handles.append(uname)
        time.sleep(0.35)

        # Immediately follow with clickable PRODUCT_CARD so creator can tap 1 button to request 0Đ free sample!
        r_m2 = _call_shop_api(
            shop,
            f"/affiliate_seller/202412/conversations/{conv_id}/messages",
            method="POST",
            json_body={"msg_type": "PRODUCT_CARD", "content": json.dumps({"product_id": str(primary_pid)}, ensure_ascii=False)},
        )
        if r_m2.get("ok"):
            cards_sent += 1
        time.sleep(pause_s)

    print(f"  💬 [{shop} IM双触达完成] 精选高潜达人私信={im_sent}位 · 附带可点商品卡={cards_sent}张 · quota_hit={quota_hit}", flush=True)
    return {
        "ok": True,
        "im_sent": im_sent,
        "cards_sent": cards_sent,
        "quota_hit": quota_hit,
        "quota_msg": quota_msg,
        "sample_handles": sent_handles[:10],
    }


def run_p0_inbox_auto_reply(shop: str, *, max_replies: int = 30) -> dict[str, Any]:
    """Zero-CAPTCHA Official P0 API Affiliate Inbox UNREPLIED triage & warm Vietnamese reply + Product Card!"""
    with _FILE_LOCK:
        im_led = _load_json(IM_LEDGER_PATH, {"replied": {}, "nudged": {}, "history": []})
    now_ts = time.time()
    replied_cnt = 0
    checked_cnt = 0
    replied_ids: list[str] = []

    r = _call_shop_api(
        shop,
        "/affiliate_seller/202412/conversations",
        method="GET",
        query_params={"page_size": 30, "only_need_conversation_id": "false"},
    )
    if not r.get("ok"):
        return {"ok": False, "replied": 0, "error": r.get("message")}

    convs = (r.get("data") or {}).get("conversations") or []
    primary_pid = SHOP_SKUS[shop]["#N8"] if shop == "b_shop" else SHOP_SKUS[shop]["#01B"]

    for cv in convs:
        if replied_cnt >= max_replies:
            break
        conv_id = str(cv.get("id") or cv.get("conversation_id") or "")
        if not conv_id:
            continue
        checked_cnt += 1
        dedup_key = f"{shop}:conv:{conv_id}"
        last_ts = float(((im_led.get("replied") or {}).get(dedup_key) or {}).get("ts") or 0.0)
        if now_ts - last_ts < 12 * 3600:
            continue

        rm = _call_shop_api(
            shop,
            f"/affiliate_seller/202412/conversation/{conv_id}/messages",
            method="GET",
            query_params={"page_size": 5},
        )
        if not rm.get("ok"):
            continue
        msgs = (rm.get("data") or {}).get("messages") or []
        if not msgs:
            continue
        # Only reply when the latest message is from the creator (not already answered by seller)
        latest = msgs[0]
        body_obj = latest.get("message_body") or latest
        sender_role = str(body_obj.get("sender_role") or latest.get("sender_role") or "").upper()
        unread_c = int(cv.get("unread_count") or 0)
        if sender_role == "SELLER" or (unread_c == 0 and sender_role not in ("CREATOR", "BUYER")):
            continue

        if shop == "b_shop":
            reply_txt = (
                f"Chào bạn ❤️ Cảm ơn bạn đã phản hồi Shop Kim Cát! "
                f"Các mã chủ lực kho Bình Dương đều mở TẶNG MẪU 0Đ + Hoa hồng 20% (15% chuẩn + 5% Ads GMV Max) & sale 50% + Voucher Xtra cực dễ chốt đơn. "
                f"Bạn bấm yêu cầu mẫu ở thẻ dưới hoặc nhắn Zalo {SELLER_ZALO_DISPLAY} gửi @ID để bên mình duyệt ưu tiên trong 10 phút nha ✨"
            )
        else:
            reply_txt = (
                f"Chào bạn ❤️ Cảm ơn bạn đã phản hồi Shop Góc Nhà Của Nàng! "
                f"Các mã hot kho Bình Dương đều mở TẶNG MẪU 0Đ + Hoa hồng chuẩn 15% + giá sale 50% + Voucher Xtra cực dễ lên đơn tự nhiên. "
                f"Bạn bấm yêu cầu mẫu ở thẻ dưới hoặc nhắn Zalo {SELLER_ZALO_DISPLAY} gửi @ID để mình duyệt ưu tiên trong 10 phút nhé ✨"
            )
        r_send = _call_shop_api(
            shop,
            f"/affiliate_seller/202412/conversations/{conv_id}/messages",
            method="POST",
            json_body={"msg_type": "TEXT", "content": json.dumps({"content": reply_txt}, ensure_ascii=False)},
        )
        if r_send.get("ok"):
            _call_shop_api(
                shop,
                f"/affiliate_seller/202412/conversations/{conv_id}/messages",
                method="POST",
                json_body={"msg_type": "PRODUCT_CARD", "content": json.dumps({"product_id": str(primary_pid)}, ensure_ascii=False)},
            )
            replied_cnt += 1
            replied_ids.append(conv_id)
            with _FILE_LOCK:
                im_led = _load_json(IM_LEDGER_PATH, {"replied": {}, "nudged": {}, "history": []})
                im_led.setdefault("replied", {})[dedup_key] = {"ts": now_ts, "at": _now_vn(), "shop": shop}
                _save_json(IM_LEDGER_PATH, im_led)
            time.sleep(0.25)

    return {"ok": True, "checked": checked_cnt, "replied": replied_cnt, "replied_conv_ids": replied_ids}


def run_shop_blitz(
    shop: str,
    target_total: int = 4000,
    *,
    max_level: int = 4,
    im_top_k: int = 40,
    run_inbox_reply: bool = True,
    max_groups_cap: int = 120,
) -> dict[str, Any]:
    """Execute full Official P0 Zero-CAPTCHA category-bundled outreach blitz for `b_shop` or `c_shop`."""
    if shop == "b_shop":
        b_api.ensure_fresh_b_p0_token("console_samples")
    else:
        c_api.assert_c_shop_zero_ads()
        c_api.ensure_fresh_p0_token("console_samples")

    today = _today_vn()
    state = _load_json(STATE_PATH, {"date_vn": today, "shops": {}})
    if state.get("date_vn") != today:
        state = {"date_vn": today, "shops": {}}
    shop_st = state.setdefault("shops", {}).setdefault(shop, {"today_sent": 0, "batches": [], "im_sent": 0, "im_replies": 0})
    already_today = int(shop_st.get("today_sent") or 0)
    need_total = max(0, int(target_total) - already_today)

    # Load 30-day dedup + historical ledger handles (ZERO duplicate invites!)
    known_handles: set[str] = set(outreach_dedup.get_blocked_handles_30d(shop))
    if shop == "b_shop":
        bled = _load_json(B_LEDGER_PATH, {})
        for rec in (bled.get("by_product") or {}).values():
            if isinstance(rec, dict):
                known_handles.update(str(h).strip().lstrip("@").lower() for h in (rec.get("invited_handles") or []))
    else:
        cled = _load_json(C_LEDGER_PATH, {})
        known_handles.update(str(h).strip().lstrip("@").lower() for h in (cled.get("invited_handles") or []))

    print(
        f"\n🚀 [{shop.upper()} P0 零滑块品类打包建联启动] 今日已发={already_today} | 目标={target_total} | 需发={need_total} | 30天去重库={len(known_handles)}人",
        flush=True,
    )

    seen_open_ids: set[str] = set()
    sent_this_run = 0
    groups_created = 0
    quota_exhausted = False
    quota_msg = ""
    per_lane_sent: dict[str, int] = {}
    all_sent_creators: list[dict[str, Any]] = []
    batch_seq_base = len(shop_st.get("batches") or []) + 1

    # Compute exact per-lane verified counts already sent today so catch-up runs fill ONLY the missing quota per category!
    already_per_lane: dict[str, int] = {}
    for _b in (shop_st.get("batches") or []):
        if str(_b.get("invitation_id") or "").strip():
            _lid = str(_b.get("lane_id") or "")
            already_per_lane[_lid] = already_per_lane.get(_lid, 0) + int(_b.get("sent_cnt") or 0)

    # Allocate target_total across our 4 product-category lanes, filling missing balance per lane cleanly!
    remaining_need = need_total
    for idx, lane in enumerate(CATEGORY_LANES):
        if remaining_need <= 0 or quota_exhausted or groups_created >= max_groups_cap:
            break
        if idx == len(CATEGORY_LANES) - 1:
            lane_goal = remaining_need
        else:
            ideal_lane_total = int(round(target_total * float(lane["share"])))
            lane_missing = max(0, ideal_lane_total - already_per_lane.get(lane["lane_id"], 0))
            if lane_missing == 0:
                continue
            lane_goal = min(remaining_need, lane_missing)

        print(
            f"\n  🎯 [{shop} · {lane['lane_id']}] {lane['label']} | 打包SKU={lane['sku_codes']} | 计划建联={lane_goal}人",
            flush=True,
        )
        cands = discover_category_creators_p0(
            shop,
            lane,
            lane_goal,
            known_handles=known_handles,
            seen_open_ids=seen_open_ids,
            max_level=max_level,
        )
        print(
            f"     🔎 官方API精准拉取完成: {len(cands)} 位活跃短视频达人 (Lv分布: "
            f"{ {lv: sum(1 for x in cands if x['level']==lv) for lv in sorted(set(x['level'] for x in cands))} })",
            flush=True,
        )

        lane_sent = 0
        cursor = 0
        while cursor < len(cands) and remaining_need > 0 and not quota_exhausted and groups_created < max_groups_cap:
            bsize = min(MAX_CREATORS_PER_GROUP, remaining_need, len(cands) - cursor)
            chunk = cands[cursor:cursor + bsize]
            cursor += bsize

            seq = batch_seq_base + groups_created
            res = _send_target_collab_group(
                shop,
                lane,
                chunk,
                batch_seq=seq,
                std_comm_pct=15,
                ads_comm_pct=5 if shop == "b_shop" else 0,
            )
            if res.get("quota_exhausted"):
                quota_exhausted = True
                quota_msg = str(res.get("message") or "")
                print(f"  🛑 [{shop} 额度已用满] 平台返回: {quota_msg} (本轮已成功建联 {sent_this_run} 人 / {groups_created} 组)", flush=True)
                break

            if res.get("conflicted_creators"):
                _persist_conflicted_handles(
                    shop,
                    list(res.get("conflicted_creators") or []),
                    list(res.get("product_ids") or [SHOP_SKUS[shop][c] for c in lane["sku_codes"]]),
                    known_handles,
                )

            sc = list(res.get("sent_creators") or [])
            inv_id_real = str(res.get("invitation_id") or "").strip()
            if res.get("ok") and sc and inv_id_real:
                groups_created += 1
                cnt = len(sc)
                sent_this_run += cnt
                lane_sent += cnt
                remaining_need = max(0, remaining_need - cnt)
                hs = [x["username"] for x in sc]
                known_handles.update(h.lower() for h in hs)
                all_sent_creators.extend(sc)

                b_rec = {
                    "shop": shop,
                    "lane_id": lane["lane_id"],
                    "title": res["title"],
                    "product_ids": res["product_ids"],
                    "std_comm_pct": 15,
                    "ads_comm_pct": 5 if shop == "b_shop" else 0,
                    "free_sample_manual_only": True,
                    "sent_cnt": cnt,
                    "conflict_cnt": int(res.get("conflict_cnt") or 0),
                    "invitation_id": inv_id_real,
                    "avg_propensity": round(sum(x["propensity_score"] for x in sc) / cnt, 1),
                    "ts_vn": _now_vn(),
                }
                _persist_shop_batch(shop, b_rec, hs, state)
                if groups_created <= 3 or groups_created % 5 == 0 or remaining_need == 0:
                    print(
                        f"     ✅ [{shop} #{groups_created:02d} {lane['lane_id']}] {res['title']} | "
                        f"sent={cnt} (冲突剔除={res.get('conflict_cnt',0)}) | ID={res['invitation_id']} | "
                        f"今日总进度={already_today + sent_this_run}/{target_total}",
                        flush=True,
                    )
            else:
                print(
                    f"     ⚠️ [{shop} 批次跳过] code={res.get('code')} msg={str(res.get('message') or '')[:120]}",
                    flush=True,
                )
            time.sleep(0.18)

        per_lane_sent[lane["lane_id"]] = lane_sent

    # If exact-category lanes finished short of remaining_need (e.g. heavy 30d dedup overlap), run one broad 6-SKU expansion pass!
    if remaining_need > 0 and not quota_exhausted and groups_created < max_groups_cap:
        print(f"\n  🌐 [{shop} 补充6品全包扩展通道] 剩余需补 {remaining_need} 人 -> 扩大关联生活/日用/美妆词池 (6码全打包!)", flush=True)
        extra_lane = {
            "lane_id": "lifestyle_6pack",
            "label": "关联泛居家/日用/美妆全6品扩展池",
            "category_ids": ["601450", "600001", "600024", "605196", "602284", "601152", "601352", "600154"],
            "sku_codes": ["#N8", "#06", "#04", "#01B", "#14", "#07"],
            "primary_sku": "#N8",
            "keywords": [
                "", "shop", "review", "hang", "mua", "dep", "nha", "bep", "da", "toc",
                "xinh", "re", "tot", "sale", "deal", "hot", "trend", "vlog", "daily", "home",
                "tiktok", "koc", "be", "me", "gia", "dung", "sach", "thom", "tien", "moi",
            ],
        }
        extra_cands = discover_category_creators_p0(
            shop,
            extra_lane,
            remaining_need,
            known_handles=known_handles,
            seen_open_ids=seen_open_ids,
            max_level=max_level,
            allow_lv0_min_views=1,
            allow_lv0_min_followers=200,
        )
        print(f"     🔎 扩展池拉取: {len(extra_cands)} 位新鲜活跃达人", flush=True)
        cursor = 0
        while cursor < len(extra_cands) and remaining_need > 0 and not quota_exhausted and groups_created < max_groups_cap:
            bsize = min(MAX_CREATORS_PER_GROUP, remaining_need, len(extra_cands) - cursor)
            chunk = extra_cands[cursor:cursor + bsize]
            cursor += bsize
            seq = batch_seq_base + groups_created
            res = _send_target_collab_group(
                shop, extra_lane, chunk, batch_seq=seq, std_comm_pct=15, ads_comm_pct=5 if shop == "b_shop" else 0
            )
            if res.get("quota_exhausted"):
                quota_exhausted = True
                quota_msg = str(res.get("message") or "")
                print(f"  🛑 [{shop} 额度已用满] {quota_msg}", flush=True)
                break
            if res.get("conflicted_creators"):
                _persist_conflicted_handles(
                    shop,
                    list(res.get("conflicted_creators") or []),
                    list(res.get("product_ids") or [SHOP_SKUS[shop][c] for c in extra_lane["sku_codes"]]),
                    known_handles,
                )
            sc = list(res.get("sent_creators") or [])
            inv_id_real = str(res.get("invitation_id") or "").strip()
            if res.get("ok") and sc and inv_id_real:
                groups_created += 1
                cnt = len(sc)
                sent_this_run += cnt
                remaining_need = max(0, remaining_need - cnt)
                hs = [x["username"] for x in sc]
                known_handles.update(h.lower() for h in hs)
                all_sent_creators.extend(sc)
                per_lane_sent["lifestyle_6pack_ext"] = per_lane_sent.get("lifestyle_6pack_ext", 0) + cnt
                b_rec = {
                    "shop": shop,
                    "lane_id": "lifestyle_6pack",
                    "title": res["title"],
                    "product_ids": res["product_ids"],
                    "std_comm_pct": 15,
                    "ads_comm_pct": 5 if shop == "b_shop" else 0,
                    "free_sample_manual_only": True,
                    "sent_cnt": cnt,
                    "conflict_cnt": int(res.get("conflict_cnt") or 0),
                    "invitation_id": inv_id_real,
                    "avg_propensity": round(sum(x["propensity_score"] for x in sc) / cnt, 1),
                    "ts_vn": _now_vn(),
                }
                _persist_shop_batch(shop, b_rec, hs, state)
                if groups_created % 5 == 0 or remaining_need == 0:
                    print(
                        f"     ✅ [{shop} #{groups_created:02d} EXT-6Pack] sent={cnt} | ID={res['invitation_id']} | 今日总进度={already_today + sent_this_run}/{target_total}",
                        flush=True,
                    )
            time.sleep(0.18)

    # Stage A: IM Double-Touch (TEXT + clickable PRODUCT_CARD) for Top-Scoring Invited Creators!
    im_touch_res = run_im_double_touch_for_top_creators(shop, all_sent_creators, max_im_send=im_top_k)

    # Stage B: Zero-CAPTCHA Official P0 Inbox Auto-Reply for UNREPLIED Creators!
    im_inbox_res = run_p0_inbox_auto_reply(shop, max_replies=30) if run_inbox_reply else {"ok": True, "replied": 0}

    # Update summary in state under thread lock
    with _FILE_LOCK:
        live_st = _load_json(STATE_PATH, {"date_vn": today, "shops": {}})
        if live_st.get("date_vn") != today:
            live_st = {"date_vn": today, "shops": {}}
        shop_st = live_st.setdefault("shops", {}).setdefault(shop, {"today_sent": 0, "batches": [], "im_sent": 0, "im_replies": 0})
        shop_st["im_sent"] = int(shop_st.get("im_sent") or 0) + int(im_touch_res.get("im_sent") or 0)
        shop_st["im_replies"] = int(shop_st.get("im_replies") or 0) + int(im_inbox_res.get("replied") or 0)
        shop_st["quota_exhausted"] = quota_exhausted
        shop_st["quota_msg"] = quota_msg
        shop_st["per_lane_sent"] = per_lane_sent
        live_st["updated_at_vn"] = _now_vn()
        _save_json(STATE_PATH, live_st)

    return {
        "ok": sent_this_run > 0 or already_today >= target_total,
        "shop": shop,
        "target_total": target_total,
        "already_today_before": already_today,
        "sent_this_run": sent_this_run,
        "today_total_after": already_today + sent_this_run,
        "groups_created": groups_created,
        "per_lane_sent": per_lane_sent,
        "quota_exhausted": quota_exhausted,
        "quota_msg": quota_msg,
        "im_double_touch": im_touch_res,
        "im_inbox_reply": im_inbox_res,
        "ads_touched": False if shop == "c_shop" else None,
        "finished_at_vn": _now_vn(),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="WF3J Official P0 Zero-CAPTCHA 4,000+4,000 Category-Bundled Outreach & IM Engine")
    ap.add_argument("--shop", choices=["b_shop", "c_shop", "both"], default="both")
    ap.add_argument("--target-b", type=int, default=4000)
    ap.add_argument("--target-c", type=int, default=4000)
    ap.add_argument("--max-level", type=int, default=4, help="Max creator level to invite (default 4 = UNLIMITED quota sweet spot)")
    ap.add_argument("--im-top-k", type=int, default=40, help="Top invited creators per shop to receive IM TEXT + PRODUCT_CARD double-touch")
    ap.add_argument("--no-inbox-reply", action="store_true")
    ap.add_argument("--max-groups", type=int, default=120)
    args = ap.parse_args()

    out: dict[str, Any] = {"started_at_vn": _now_vn(), "results": {}}
    if args.shop == "both":
        # Run B-shop & C-shop in TRUE PARALLEL threads (completely separate P0 apps/tokens + _FILE_LOCK!)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            fb = pool.submit(
                run_shop_blitz,
                "b_shop", target_total=args.target_b, max_level=args.max_level,
                im_top_k=args.im_top_k, run_inbox_reply=not args.no_inbox_reply, max_groups_cap=args.max_groups,
            )
            fc = pool.submit(
                run_shop_blitz,
                "c_shop", target_total=args.target_c, max_level=args.max_level,
                im_top_k=args.im_top_k, run_inbox_reply=not args.no_inbox_reply, max_groups_cap=args.max_groups,
            )
            out["results"]["b_shop"] = fb.result()
            out["results"]["c_shop"] = fc.result()
    elif args.shop == "b_shop":
        out["results"]["b_shop"] = run_shop_blitz(
            "b_shop", target_total=args.target_b, max_level=args.max_level,
            im_top_k=args.im_top_k, run_inbox_reply=not args.no_inbox_reply, max_groups_cap=args.max_groups,
        )
    else:
        out["results"]["c_shop"] = run_shop_blitz(
            "c_shop", target_total=args.target_c, max_level=args.max_level,
            im_top_k=args.im_top_k, run_inbox_reply=not args.no_inbox_reply, max_groups_cap=args.max_groups,
        )
    out["finished_at_vn"] = _now_vn()
    print("\n=== WF3J P0 BLITZ SUMMARY ===", json.dumps(out, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
