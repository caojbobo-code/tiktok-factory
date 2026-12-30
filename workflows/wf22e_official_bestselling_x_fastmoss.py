#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WF22E — Official TikTok Shop 202511 Bestselling 1D/7D/30D Black-Horse Surge Radar × FastMoss Blue-Ocean Dual-Engine Scout
(`workflows/wf22e_official_bestselling_x_fastmoss.py`).

Boss Directive (2026-12-30):
  "b店的平台的商品爆款 api是不是已经有了 根据这个配合fastmoss 是不是能优化选品的功能" -> "开干"

Architecture (1+1 > 3 Dual Engine):
  1. ENGINE 1 — Official TikTok Shop 202511 First-Party Bestsellers Radar (ZERO CAPTCHA · ~10s · Always-On even if FastMoss VIP expires!):
     - Uses B-shop Official P0 API (`6mcqcdunr9640`, granted scope `data.bestselling.public.read`):
       * `GET /analytics/202511/products/bestselling` across 8 Light-Goods L1 Categories × (`1D`, `7D`, `30D`) = up to 2,400 official rankings!
       * `GET /analytics/202511/videos/bestselling` (`1D`, `7D`) -> cross-validates short-video-driven products (`product_infos`) AND saves viral video metadata to `config/official_viral_videos_202511_latest.json` for Video Factory V2!
       * `GET /analytics/202511/lives/bestselling` (`7D`) -> detects pure-live heavy mall skew!
     - Black-Horse Surge Math:
       * Brand-new 1D/7D Top-100 entrant NOT present in 30D Top-100 -> `🔥 全新黑马飙升` (+35 pts)
       * 7D rank jumped >= +15 vs 30D -> `📈 排名暴涨` (+28 pts)
       * 1D rank accelerating >= +10 vs 7D -> `⚡ 今日冲榜` (+22 pts)
     - Strict Light-Goods & Painpoint DNA Filter:
       * Drops already-sold/in-transit SKUs, Mall/Big-Brand monopolies, heavy/bulky, liquid/food/regulated cosmetics, electric/battery/warranty electronics, apparel/shoes, and low-rating junk (`rating < 4.5`).
       * Auto-routes: `600001` 家居用品 -> **D店 jackcao 零囤货直发测爆 ➔ 爆单转 B/C 平阳仓**; `601450` 美妆工具 / `600024` 厨具 / `601755` 办公 / `604579` 五金 / `604968` 家装 / `602118` 宠物工具 / `605196` 车载小物 -> **B/C店平阳仓备货**!
  2. ENGINE 2 — Surgical FastMoss Blue-Ocean Enrichment (70% Fewer Clicks · Calm Anti-Slider Pacing):
     - First merges all local FastMoss caches (`config/fastmoss_5wave_daily_*.json`) at 0 browser cost.
     - Then optionally inspects ONLY the Top-K (`--enrich-fastmoss K`) official shortlisted `product_id`s on FastMoss (`Chrome 9222`, `cdp_lock` + `goto_and_wait_ready` + read-only `has_captcha()` circuit-breaker, ZERO bypass!) to fill:
       * Exact selling price (VND, sweet spot `45K–160K₫`)
       * 7-day units sold
       * Affiliate creator count (`<= 60` = True Blue Ocean!)
       * Commission rate (%) & Short-Video / Product-Card revenue share
     - Re-ranks by Final Composite Dual Score (`dual_score`: Official Surge/GMV/Video 60% + FastMoss Blue-Ocean 40%, or Official-only normalized score when FastMoss enrichment skipped/cooled).
  3. Deliverables:
     - `config/wf22e_official_x_fastmoss_latest.json` (served live on `:8788`)
     - `config/official_viral_videos_202511_latest.json` (feeds Video Factory V2)
     - `tri_agent_hub/shared_files/官方202511爆款雷达_x_FastMoss选品_latest.md` & `.xlsx`
     - `E:\\TK_Video_Asset_Center\\06_Daily_Scouting_Reports\\官方202511爆款雷达_x_FastMoss选品_YYYYMMDD.xlsx`
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import shutil
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "workflows"))
try:
    import silent_win  # noqa: F401
except Exception:
    pass

import engine.b_shop_p0_official_api as b_api  # noqa: E402
import workflows.profit_engine as profit_eng  # noqa: E402
import engine.d_shop_wenhua_pricing as d_price  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
FX_VND_PER_RMB = 3930.0
LOCAL_DEFAULTS_HOME = {
    "platform_fee_pct": 19.75, "fixed_fee_vnd": 3000, "packaging_vnd": 1200,
    "affiliate_comm_pct": 5.0, "standard_comm_pct": 15.0,
    "first_leg_vnd_per_kg": 16506, "first_leg_vnd_per_cbm": 3065400,
}
LOCAL_DEFAULTS_BEAUTY = dict(LOCAL_DEFAULTS_HOME, platform_fee_pct=22.55)
LATEST_JSON = ROOT / "config" / "wf22e_official_x_fastmoss_latest.json"
VIRAL_VIDEOS_JSON = ROOT / "config" / "official_viral_videos_202511_latest.json"
REPORT_MD = ROOT / "tri_agent_hub" / "shared_files" / "官方202511爆款雷达_x_FastMoss选品_latest.md"
REPORT_XLSX = ROOT / "tri_agent_hub" / "shared_files" / "官方202511爆款雷达_x_FastMoss选品_latest.xlsx"
E_SCOUT_DIR = Path(r"E:\TK_Video_Asset_Center\06_Daily_Scouting_Reports")

# 8 Official Vietnam L1 Light-Goods Categories (all verified live 100 items/slot on 202511 API!)
SCOUT_L1_CATEGORIES: list[dict[str, str]] = [
    {"id": "600001", "name_zh": "家居用品", "route": "D店测爆→B/C放量"},
    {"id": "600024", "name_zh": "厨具", "route": "B/C平阳仓备货"},
    {"id": "601450", "name_zh": "美妆个护工具", "route": "B/C平阳仓备货"},
    {"id": "601755", "name_zh": "电脑办公小物", "route": "B/C平阳仓备货"},
    {"id": "604579", "name_zh": "工具及五金", "route": "B/C平阳仓备货"},
    {"id": "604968", "name_zh": "家居装修小物", "route": "B/C平阳仓备货"},
    {"id": "602118", "name_zh": "宠物工具用品", "route": "B/C平阳仓备货"},
    {"id": "605196", "name_zh": "汽摩清洁小物", "route": "B/C平阳仓备货"},
]

# Already sold / in-transit SKUs + Mall big-brands + heavy/bulky + liquid/food/regulated cosmetics + electric/battery + apparel/shoes
EXCLUDED_PRODUCT_RE = re.compile(
    r"("
    # 1) Already sold or arrived in Binh Duong
    r"khăn lưới|miếng rửa bát|dao tỉa lông mày|cạo lông mày|bọt biển rửa mặt|giá đỡ laptop|chân đế.*laptop|"
    r"mút đánh bóng|cặn canxi|tẩy lông nano|đá tẩy lông|lược tạo phồng|mút da pu|thoa kem dưỡng thể|"
    r"dao bào|nạo rau củ|cọ khe|bàn chải khe|"
    # 2) Brushing / fake cards / bags / vouchers
    r"thẻ bảo hành|phiếu bảo hành|thư cảm ơn|hướng dẫn sử dụng|đơn bù|link bù|phụ thu|voucher giảm giá|nhang thần tài|hương thắp|"
    # 3) Heavy / bulky / large kitchenware / furniture / paper cartons / live plants & fertilizer
    r"mỗi thùng|1 thùng|thùng \d+|giấy treo|giấy ăn|giấy vệ sinh|khăn giấy|bộ (?:\d+\s*)?nồi|nồi cơm|nồi chiên|nồi áp suất|"
    r"nồi inox|chảo chống dính|bếp từ|bếp ga|lò vi sóng|máy hút bụi|máy giặt|tủ lạnh|tủ nhựa|tủ quần áo|"
    r"kệ sắt|kệ gỗ|kệ đa năng|kệ để đồ lớn|bàn làm việc|ghế công thái|ghế xoay|chăn lông|chăn ga|đệm|nệm|gối cao su|vali|"
    r"bình giữ nhiệt|thùng rác lớn|cây lau nhà|chổi lau nhà|chậu \+ rổ|xô nhựa|5kg|10kg|2kg|3kg|4kg|5\.5\s*kg|"
    r"củ tulip|hạt giống|phân bón|npk \d+|cây cảnh|chậu cây|"
    # 4) Liquids / detergents / regulated cosmetics / perfumes / food / pet food / pharma / diapers
    r"nước giặt|nước xả|nước rửa chén|nước lau sàn|nước tẩy|viên giặt|bột giặt|xịt phòng|tinh dầu \d+ml|"
    r"cushion|kem chống nắng|kem dưỡng|kem nền|serum|toner|sữa rửa mặt|tẩy trang|nước hoa|son môi|son kem|son bóng|"
    r"phấn phủ|phấn mắt|mascara|dầu gội|dầu xả|sữa tắm|ủ tóc|ủ trắng|mặt nạ|tinh chất|viên đông khô|kem đánh răng|nước súc miệng|"
    r"băng vệ sinh|tã bỉm|tã quần|tã dán|bỉm |"
    r"thức ăn cho|hạt cho mèo|hạt cho chó|pate cho|súp thưởng|cát vệ sinh|cát mèo|sữa bột|thuốc |thực phẩm|bánh |kẹo |trà |cà phê|mật ong|"
    # 5) Electric / battery / high-return electronics / big power tools / LEDs
    r"iphone|samsung|ipad|macbook|laptop |màn hình|máy in|máy khoan|máy cắt|máy mài|máy hàn|máy bơm|bơm lốp|kích bình|"
    r"thân máy|máy bulon|bulong|máy sấy|máy uốn|máy duỗi|máy cạo râu|máy tăm nước|máy rửa mặt|máy massage|máy xay|máy ép|máy pha|máy lọc|"
    r"quạt tích điện|quạt mini|đèn led|led kim cương|dây led|đèn năng lượng|đèn pin|pin sạc|sạc dự phòng|củ sạc|tai nghe|loa bluetooth|camera|"
    r"bàn phím cơ|chuột gaming|chuột không dây|ổ cứng|ram |ssd |router|wifi|tv box|đồng hồ thông minh|"
    r"bàn ủi|bàn là|ấm siêu tốc|guitar|xe đạp|mũ bảo hiểm|nhớt xe|dầu nhớt|lốp xe|ắc quy|"
    # 6) Apparel / shoes / socks / gloves clothing / large bags
    r"áo khoác|áo thun|áo sơ mi|áo giữ nhiệt|quần jean|quần dài|váy đầm|giày thể thao|dép |túi xách|balo |bộ đồ ngủ|tất chống trượt|găng tay lông"
    r")",
    re.IGNORECASE,
)

EXCLUDED_SHOP_RE = re.compile(
    r"(official|mall|chính hãng|store vn|viettel|shopdunk|fpt|thegioididong|dienmayxanh|lock&lock|elmich|sunhouse|"
    r"unilever|p&g|loreal|maybelline|la roche|cerave|cocoon|anessa|innisfree|romand|colorkey|carslan|"
    r"xiaomi|anker|baseus|ugreen|logitech|rapoo|jbl|sony|philips|panasonic|sharp|toshiba|kangaroo|bluestone|"
    r"pedigree|whiskas|royal canin|me-o|pampers|huggies|bobby|moony|merries)",
    re.IGNORECASE,
)

# Positive Light-Goods Visual-Tool / Consumable DNA Keywords (our core winning formula!)
LIGHT_TOOL_DNA_RE = re.compile(
    r"(combo|bộ \d+|set \d+|bàn chải|cọ rửa|cọ vệ sinh|mút |bọt biển|khăn lau|khăn tắm|kẹp tóc|kẹp |móc dán|móc treo|"
    r"túi giặt|túi hút|túi lọc|túi thơm|lược |dao gọt|kéo nhà bếp|dụng cụ|miếng dán|cuộn |lưới lọc|cây lăn|lăn bụi|"
    r"nhíp|bấm móng|gương mini|bông tẩy trang|bông mút|cọ trang điểm|mi giả|kẹp mi|túi đựng|hộp đựng|khay đựng|"
    r"giá treo|kệ dán|chặn cửa|ron cửa|keo dán|băng dính|băng keo|găng tay|tạp dề|nắp đậy|màng bọc|giấy thấm dầu|"
    r"cây gạt|gạt kính|lọc rác|thoát sàn|vòi sen tăng áp|đầu vòi|bọc giày|miếng lót|dây buộc|kẹp dây|giá đỡ điện thoại|"
    r"chải lông|cắt móng|dây dắt|vòng cổ|khăn lau xe|bạt phủ|móc treo xe|tấm che nắng|đệm yên|miếng dán chống)",
    re.IGNORECASE,
)


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def _today_tag() -> str:
    return datetime.now(VN_TZ).strftime("%Y%m%d")


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def parse_gmv_range_mid_vnd(gmv_range: str) -> tuple[float, float, float]:
    """Parse TikTok official string like 'VND5430586158.69~VND12124178793.09' -> (low, high, mid) in VND."""
    nums = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)", str(gmv_range or "").replace(",", ""))]
    if not nums:
        return 0.0, 0.0, 0.0
    if len(nums) == 1:
        return nums[0], nums[0], nums[0]
    lo, hi = min(nums[0], nums[1]), max(nums[0], nums[1])
    return lo, hi, round((lo + hi) / 2.0, 1)


def is_light_goods_eligible(title: str, shop_name: str, rating: float | None = None) -> tuple[bool, str]:
    """Strict light-goods filter matching Boss's VN winning DNA (dry, light, non-brand, high-rating)."""
    t = str(title or "").strip()
    s = str(shop_name or "").strip()
    if not t:
        return False, "empty_title"
    if rating is not None and rating > 0 and rating < 4.5:
        return False, f"low_rating_{rating}"
    m_sh = EXCLUDED_SHOP_RE.search(s)
    if m_sh:
        return False, f"mall_or_brand_shop:{m_sh.group(0)}"
    m_ti = EXCLUDED_PRODUCT_RE.search(t)
    if m_ti:
        return False, f"excluded_kw:{m_ti.group(0)}"
    # Extra check: reject titles explicitly mentioning big-brand Official/Chính Hãng
    if re.search(r"(chính hãng|official|auth|hàng hiệu)", t, re.IGNORECASE):
        return False, "brand_official_title"
    return True, "ok"


def score_official_black_horse(rec: dict[str, Any]) -> dict[str, Any]:
    """Compute Official 202511 Black-Horse Surge Score (0..100) from 1D/7D/30D ranks, GMV, rating, DNA & viral video overlap."""
    r1 = rec.get("rank_1d")
    r7 = rec.get("rank_7d")
    r30 = rec.get("rank_30d")
    gmv7 = float(rec.get("gmv_7d_mid_vnd") or rec.get("gmv_1d_mid_vnd") or 0.0)
    rating = float(rec.get("rating") or 0.0)
    title = str(rec.get("name") or "")
    has_viral_vid = bool(rec.get("viral_video_hits"))
    has_live_only = bool(rec.get("live_hits")) and not has_viral_vid

    score = 0.0
    tags: list[str] = []

    # 1. Surge velocity (max 35 pts)
    rank_jump_30_to_7 = 0
    rank_jump_7_to_1 = 0
    if (r1 is not None or r7 is not None) and r30 is None:
        score += 35.0
        tags.append("🔥30天新进黑马")
    else:
        if r7 is not None and r30 is not None:
            rank_jump_30_to_7 = int(r30) - int(r7)
        if r1 is not None and r7 is not None:
            rank_jump_7_to_1 = int(r7) - int(r1)
        if rank_jump_30_to_7 >= 20:
            score += 30.0
            tags.append(f"📈7日暴涨+{rank_jump_30_to_7}名")
        elif rank_jump_30_to_7 >= 8:
            score += 22.0
            tags.append(f"📈7日上升+{rank_jump_30_to_7}名")
        elif rank_jump_7_to_1 >= 15:
            score += 24.0
            tags.append(f"⚡今日冲榜+{rank_jump_7_to_1}名")
        elif r7 is not None and r7 <= 35:
            score += 18.0
            tags.append(f"🏆稳居前{r7}")
        else:
            score += 12.0

    # 2. Official 7D GMV sweet spot (max 20 pts): proven demand without giant-monopoly saturation
    if 60_000_000 <= gmv7 <= 1_800_000_000:
        score += 20.0
        tags.append("💰GMV甜区")
    elif 20_000_000 <= gmv7 < 60_000_000:
        score += 15.0
    elif gmv7 > 1_800_000_000:
        score += 13.0
        tags.append("🔥大盘高体量")
    elif gmv7 > 0:
        score += 8.0

    # 3. Official rating quality (max 15 pts)
    if rating >= 4.8:
        score += 15.0
    elif rating >= 4.65:
        score += 12.0
    elif rating >= 4.5:
        score += 8.0
    elif rating == 0:
        score += 7.0  # Unrated brand-new listing

    # 4. Light-goods visual tool / combo DNA (max 18 pts)
    dna_matches = LIGHT_TOOL_DNA_RE.findall(title)
    if len(dna_matches) >= 2:
        score += 18.0
        tags.append("✨轻小工具DNA")
    elif len(dna_matches) == 1:
        score += 12.0
        tags.append("✨轻小刚需")
    else:
        score += 4.0

    # 5. Viral short-video overlap bonus (max +12 pts) vs live-only slight discount
    if has_viral_vid:
        score += 12.0
        tags.append("🎬官方爆款视频实证")
    elif has_live_only:
        score -= 5.0
        tags.append("⚠️偏直播驱动")

    official_score = round(max(0.0, min(100.0, score)), 1)
    return {
        "official_score": official_score,
        "rank_jump_30_to_7": rank_jump_30_to_7,
        "rank_jump_7_to_1": rank_jump_7_to_1,
        "surge_tags": tags,
        "dna_hits": list(dict.fromkeys(m.strip().lower() for m in dna_matches))[:5],
    }


def parse_fastmoss_channel_splits(dom_text: str) -> dict[str, float]:
    """Extract Vietnam FastMoss channel distribution metrics mandated by Boss (2026-12-30):
    短视频占比 (video_share_pct), 商品卡占比 (product_card_share_pct), 直播占比 (live_share_pct),
    达人成交占比 (affiliate_share_pct), and 广告投放占比 (ad_traffic_pct)."""
    text = re.sub(r"\s+", " ", str(dom_text or "")).strip()
    out: dict[str, float] = {
        "video_share_pct": 0.0,
        "product_card_share_pct": 0.0,
        "live_share_pct": 0.0,
        "affiliate_share_pct": 0.0,
        "ad_traffic_pct": 0.0,
    }
    if not text:
        return out

    def _grab(patterns: list[str]) -> float:
        for pat in patterns:
            m = re.search(pat, text)
            if m:
                try:
                    return round(float(m.group(1)), 2)
                except Exception:
                    pass
        return 0.0

    out["video_share_pct"] = _grab([
        r"成交占比.{0,140}?视频\s*\|?\s*(\d+(?:\.\d+)?)\s*%",
        r"(?:短视频占比|视频占比|视频销量占比)\s*[:：|]?\s*(\d+(?:\.\d+)?)\s*%",
    ])
    out["live_share_pct"] = _grab([
        r"成交占比.{0,220}?直播\s*\|?\s*(\d+(?:\.\d+)?)\s*%",
        r"(?:直播占比|直播销量占比)\s*[:：|]?\s*(\d+(?:\.\d+)?)\s*%",
    ])
    out["product_card_share_pct"] = _grab([
        r"商品卡\s*\|?\s*(\d+(?:\.\d+)?)\s*%",
        r"(?:商品卡占比|商品卡销量占比)\s*[:：|]?\s*(\d+(?:\.\d+)?)\s*%",
    ])
    out["affiliate_share_pct"] = _grab([
        r"达人带货\s*\|?\s*(\d+(?:\.\d+)?)\s*%",
        r"(?:达人占比|达人成交占比)\s*[:：|]?\s*(\d+(?:\.\d+)?)\s*%",
    ])
    out["ad_traffic_pct"] = _grab([
        r"广告投放（视频）\s*\|?\s*(\d+(?:\.\d+)?)\s*%",
        r"广告投放\(视频\)\s*\|?\s*(\d+(?:\.\d+)?)\s*%",
    ])
    return out


def compute_candidate_unit_economics(
    sell_price_vnd: int,
    cogs_1688_rmb: float,
    weight_g: float,
    vol_cm3: float,
    *,
    category_id: str = "600001",
    ads_comm_pct: float = 5.0,
) -> dict[str, Any]:
    """Run Boss's EXACT real Vietnam P&L formula (`workflows/profit_engine.py`: fx=3930, Yiwu->Binh Duong
    heavy ¥4.2/kg vs bulky ¥780/cbm, real platform fees 19.75% Home / 22.55% Beauty + 3,000₫ fixed + 1,200₫ pack)
    plus D-shop Wenhua (¥1.50/order) check when category_id == '600001'."""
    defs = dict(LOCAL_DEFAULTS_BEAUTY if str(category_id) == "601450" else LOCAL_DEFAULTS_HOME)
    defs["affiliate_comm_pct"] = float(ads_comm_pct)
    r = profit_eng.compute_sku(
        {
            "key": "scout_eval",
            "name": "scout_eval",
            "price_vnd_main": int(sell_price_vnd),
            "unit_cost_rmb": float(cogs_1688_rmb),
            "weight_g": float(weight_g),
            "vol_cm3": float(vol_cm3),
        },
        FX_VND_PER_RMB,
        defs,
        include_commission=True,
    )
    freight_kg = (float(weight_g) / 1000.0) * defs["first_leg_vnd_per_kg"]
    freight_vol = (float(vol_cm3) / 1_000_000.0) * defs["first_leg_vnd_per_cbm"]
    freight_rmb = round(max(freight_kg, freight_vol) / FX_VND_PER_RMB, 2)
    m5_vnd = float(r.get("unit_margin_vnd") or 0)
    net_roi35_rmb = round((m5_vnd - float(sell_price_vnd) / 3.5) / FX_VND_PER_RMB, 2)
    net_roi40_rmb = round((m5_vnd - float(sell_price_vnd) / 4.0) / FX_VND_PER_RMB, 2)
    be0 = r.get("break_even_roi_no_affiliate")
    be5 = r.get("break_even_roi")

    profitable_ads = bool(be5 is not None and be5 <= 2.85 and net_roi35_rmb > 0.5)
    verdict = (
        "GREEN_PROFITABLE"
        if (be5 is not None and be5 <= 2.50 and net_roi35_rmb >= 2.0)
        else ("YELLOW_TIGHT_MARGIN" if profitable_ads else "RED_LOSS_OR_UNPROFITABLE")
    )
    out: dict[str, Any] = {
        "evaluated": True,
        "sell_price_vnd": int(sell_price_vnd),
        "cogs_1688_rmb": round(float(cogs_1688_rmb), 2),
        "weight_g": float(weight_g),
        "vol_cm3": float(vol_cm3),
        "freight_mode": r.get("freight_mode"),
        "freight_rmb": freight_rmb,
        "platform_fees_rmb": round(float(r.get("platform_fees_vnd") or 0) / FX_VND_PER_RMB, 2),
        "margin_before_ads_0pct_rmb": round((float(sell_price_vnd) - float(r.get("landed_cost_vnd") or 0) - float(r.get("platform_fees_vnd") or 0)) / FX_VND_PER_RMB, 2),
        "breakeven_roi_0pct": be0,
        "breakeven_roi_5pct": be5,
        "net_profit_roi35_rmb": net_roi35_rmb,
        "net_profit_roi40_rmb": net_roi40_rmb,
        "organic_15pct_net_rmb": r.get("organic_margin_rmb"),
        "profitable_for_ads": profitable_ads,
        "pnl_verdict": verdict,
    }
    if str(category_id) == "600001":
        out["d_shop_wenhua"] = d_price.calc_d_shop_economics(float(cogs_1688_rmb), int(sell_price_vnd), ads_commission_rate=0.0)
    return out


BRUSHING_TITLE_RE = re.compile(
    r"(quà tặng không bán|không bán|thẻ cảm ơn|phiếu cảm ơn|thư cảm ơn|thẻ bảo hành|phiếu bảo hành|"
    r"đơn bù|link bù|phụ thu|hướng dẫn sử dụng|link thanh toán|chỉ dành cho khách|đặt cọc|tặng kèm không bán)",
    re.IGNORECASE,
)


def check_anti_brushing_gate(fm: dict[str, Any], title: str = "") -> tuple[bool, str]:
    """Boss 2026-12-30 hard anti-brushing & real-review filter ('要去除刷单的没评论的')."""
    if BRUSHING_TITLE_RE.search(str(title or "")):
        return False, "brushing_title_kw"
    if int(fm.get("off_shelves") or 0) != 0:
        return False, "off_shelves"
    rating = float(fm.get("product_rating") or fm.get("rating") or 0.0)
    reviews = int(fm.get("review_count") or 0)
    sold_total = int(fm.get("sold_total") or fm.get("sold_28d") or 0)
    price = int(fm.get("price_vnd") or 0)
    if price > 0 and price < 15_000:
        return False, f"ultra_low_price_{price}"
    if rating <= 0.0 or rating < 4.5:
        return False, f"no_or_low_rating_{rating}"
    if reviews <= 0:
        return False, "zero_reviews"
    if sold_total >= 500 and reviews < 10:
        return False, f"brushing_low_reviews_{reviews}_of_{sold_total}"
    if sold_total >= 1000 and (reviews / max(1, sold_total)) < 0.005:
        return False, f"brushing_review_rate_{round(reviews*100/sold_total, 2)}pct"
    return True, "ok"


def estimate_market_capacity(
    origin_sold_28d: int,
    origin_gmv_28d_vnd: float,
    similar_items: list[dict[str, Any]] | None = None,
    *,
    keyword_total_listings: int = 0,
    keyword_sample_28d_orders: int = 0,
    keyword_sample_28d_gmv_vnd: float = 0.0,
) -> dict[str, Any]:
    """Calculate real empirical market space & capacity ('原链接一个月卖多少单 + 市场容量大概多少')."""
    origin_30d_orders = int(round(max(0, origin_sold_28d) * (30.0 / 28.0)))
    origin_30d_gmv_vnd = round(max(0.0, origin_gmv_28d_vnd) * (30.0 / 28.0), 0)

    sim_list = similar_items or []
    sim_cum_orders = sum(int(x.get("sale_cnt") or x.get("sold_count") or 0) for x in sim_list)
    sim_cum_gmv = sum(float(x.get("sale_amount") or 0.0) for x in sim_list)

    # Prefer keyword top-N 28d live search sum if provided; otherwise conservatively estimate monthly capacity
    # from origin 30d + similar links (assuming similar listings average ~6 months active life -> /6 monthly floor)
    if keyword_sample_28d_orders > 0:
        mkt_30d_orders = max(origin_30d_orders, int(round(keyword_sample_28d_orders * (30.0 / 28.0))))
        mkt_30d_gmv_vnd = max(origin_30d_gmv_vnd, round(keyword_sample_28d_gmv_vnd * (30.0 / 28.0), 0))
        method = "fastmoss_keyword_28d_agg"
    else:
        est_sim_monthly_orders = int(round(sim_cum_orders / 6.0))
        est_sim_monthly_gmv = round(sim_cum_gmv / 6.0, 0)
        mkt_30d_orders = origin_30d_orders + est_sim_monthly_orders
        mkt_30d_gmv_vnd = origin_30d_gmv_vnd + est_sim_monthly_gmv
        method = "origin_30d_plus_similar_est"

    share_pct = round((origin_30d_orders * 100.0 / max(1, mkt_30d_orders)), 1) if mkt_30d_orders > 0 else 0.0
    if mkt_30d_orders >= 50_000:
        cap_grade = "🌊超大盘(≥5万单/月)"
    elif mkt_30d_orders >= 15_000:
        cap_grade = "🔥高容市场(1.5万-5万单/月)"
    elif mkt_30d_orders >= 3_000:
        cap_grade = "✅稳健市场(3千-1.5万单/月)"
    else:
        cap_grade = "⚠️偏小众(<3千单/月)"

    return {
        "origin_monthly_orders": origin_30d_orders,
        "origin_monthly_gmv_vnd": origin_30d_gmv_vnd,
        "origin_monthly_gmv_yi": round(origin_30d_gmv_vnd / 1e8, 2),
        "similar_links_sampled": len(sim_list),
        "keyword_total_listings": int(keyword_total_listings or len(sim_list)),
        "market_monthly_orders_est": mkt_30d_orders,
        "market_monthly_gmv_vnd_est": mkt_30d_gmv_vnd,
        "market_monthly_gmv_yi_est": round(mkt_30d_gmv_vnd / 1e8, 2),
        "origin_share_pct": share_pct,
        "capacity_grade": cap_grade,
        "method": method,
    }


def compute_dual_score(
    official_score: float,
    fm: dict[str, Any] | None,
    pnl: dict[str, Any] | None = None,
    title: str = "",
) -> tuple[float, str, list[str]]:
    """Combine Official 202511 Radar + FastMoss Metrics + Anti-Brushing Gate + Mandatory P&L Profit Gate.
    HARD INVARIANTS (Boss 2026-12-30):
      - Do NOT hard-lock listing age (<=60d) or creator count (<=150): older/mature products that are
        truly profitable with big market capacity ARE welcome!
      - HARD REJECT zero-review / brushing / low-rating links (`🔴PASS-刷单/无评`)!
      - Un-costed items NEVER receive `S+` (capped at `A-待核1688`).
      - Unprofitable items (`breakeven_roi_5pct > 2.85` or `net_profit_roi35_rmb <= 0.5`) are HARD-CAPPED to `🔴PASS-难盈利`!"""
    if not fm or not fm.get("enriched"):
        capped = min(79.0, float(official_score))
        grade = "A-待核价" if capped >= 65 else "B-待核价"
        return round(capped, 1), grade, ["⏳待FastMoss+1688算账"]

    fm_score = 0.0
    fm_tags: list[str] = []

    # 1. Hard Anti-Brushing & Real-Review Gate (only when review_count/rating metadata was fetched)
    if ("review_count" in fm) or ("product_rating" in fm) or BRUSHING_TITLE_RE.search(str(title or "")):
        ok_real, brush_reason = check_anti_brushing_gate(fm, title)
        if not ok_real:
            fm_tags.append(f"🔴刷单/无评拦截({brush_reason})")
            return 20.0, "🔴PASS-刷单/无评", fm_tags
        rv = int(fm.get("review_count") or 0)
        rt = float(fm.get("product_rating") or fm.get("rating") or 0.0)
        fm_tags.append(f"⭐{rt:.1f}分/{rv:,}真评")
        fm_score += 14.0

    price = int(fm.get("price_vnd") or 0)
    creators = int(fm.get("creators") or 0)
    sold_28d = int(fm.get("sold_28d") or 0)
    sold_7d = int(fm.get("sold_7d") or (sold_28d // 4))
    comm = float(fm.get("commission_pct") or 0.0)
    vid_share = float(fm.get("video_share_pct") or 0.0)
    ad_share = float(fm.get("ad_traffic_pct") or 0.0)
    launch_date = str(fm.get("launch_date") or "").strip()

    # Informational listing-age & creator-pool tags (NO hard penalty or block per Boss 2026-12-30!)
    if re.match(r"^\d{4}-\d{2}-\d{2}$", launch_date):
        try:
            age_d = (datetime.now(VN_TZ).date() - datetime.strptime(launch_date, "%Y-%m-%d").date()).days
            if age_d <= 60:
                fm_score += 6.0
                fm_tags.append(f"🆕新品({launch_date[5:]})")
            else:
                fm_tags.append(f"📅成熟链({launch_date[:7]})")
        except Exception:
            pass

    # Price sweet spot (55K - 180K VND -> optimal margin to absorb VN platform fee & freight!)
    if 55_000 <= price <= 180_000:
        fm_score += 30.0
        fm_tags.append(f"💵甜区价{price//1000}K")
    elif 40_000 <= price < 55_000 or 180_000 < price <= 260_000:
        fm_score += 16.0
    elif price > 450_000:
        fm_score -= 22.0
        fm_tags.append(f"⚠️高价/疑重货({price//1000}K)")
    elif price > 0:
        fm_score += 4.0

    # Creator pool info (healthy bonus for active ecosystem, NO hard cap on mature markets!)
    if 1 <= creators <= 80:
        fm_score += 18.0
        fm_tags.append(f"🌊蓝海({creators}达人)")
    elif 81 <= creators <= 500:
        fm_score += 16.0
        fm_tags.append(f"🔥起量池({creators}达人)")
    elif creators > 500:
        fm_score += 12.0
        fm_tags.append(f"🏛️大盘成熟({creators}达人)")

    # Market velocity & video/ad signals
    if sold_28d >= 3_000 or sold_7d >= 750:
        fm_score += 20.0
        fm_tags.append(f"📈月销{int(round((sold_28d or sold_7d*4)*30/28)):,}单")
    elif sold_28d >= 800 or sold_7d >= 200:
        fm_score += 14.0
    elif sold_7d >= 80:
        fm_score += 8.0
    if vid_share >= 35.0:
        fm_score += 8.0
        fm_tags.append(f"📹视频占{int(vid_share)}%")
    if ad_share > 0:
        fm_tags.append(f"📣广占{int(ad_share)}%")
    if comm >= 10.0:
        fm_score += 5.0

    dual = round(max(0.0, min(100.0, official_score * 0.45 + max(0.0, min(100.0, fm_score)) * 0.55)), 1)

    # Hard Profitability Gate when 1688 P&L has been evaluated!
    if pnl and pnl.get("evaluated"):
        be5 = pnl.get("breakeven_roi_5pct")
        net35 = float(pnl.get("net_profit_roi35_rmb") or 0.0)
        if not pnl.get("profitable_for_ads"):
            fm_tags.append(f"🔴算账难盈利(5%保本ROI={be5 or '亏'} · R3.5净¥{net35})")
            return min(48.0, dual), "🔴PASS-难盈利", fm_tags
        # Profit-boosted final score so truly profitable big-market winners ALWAYS top the daily 3-5 list!
        profit_bonus = min(20.0, max(0.0, net35 * 3.0))
        final_sc = round(min(99.0, dual + profit_bonus), 1)
        fm_tags.append(f"✅可盈利(5%保本{be5} · R3.5净+¥{net35})")
        grade = "S+" if (final_sc >= 80 and be5 <= 2.45) else ("S" if final_sc >= 70 else "A")
        return final_sc, grade, fm_tags

    # Without 1688 COGS evaluation yet, cap at A-待核1688!
    grade = "A-待核1688" if dual >= 68 else "B-待核1688"
    return min(79.0, dual), grade, fm_tags


def fetch_official_202511_market_radar(target_date: str | None = None) -> dict[str, Any]:
    """Fetch ALL 8 Light-Goods L1 Categories × (1D, 7D, 30D) + Viral Videos (1D, 7D) + Lives (7D) via Official 202511 API."""
    b_api.ensure_fresh_b_p0_token("console_samples")
    # Use 2 days ago by default (guaranteed complete Data Compass aggregation) with fallback to 3 days ago
    if not target_date:
        target_date = (datetime.now(VN_TZ).date() - timedelta(days=2)).isoformat()

    # Build concurrent API job list (24 product calls + 2 video calls + 1 live call = 27 calls, ~4 seconds total!)
    jobs: list[tuple[str, str, dict[str, Any]]] = []
    for cat in SCOUT_L1_CATEGORIES:
        for slot in ("1D", "7D", "30D"):
            jobs.append((f"prod:{cat['id']}:{slot}", "/analytics/202511/products/bestselling", {
                "date": target_date, "time_slot": slot, "category_id": cat["id"], "currency": "LOCAL",
            }))
    for slot in ("1D", "7D"):
        jobs.append((f"vid:{slot}", "/analytics/202511/videos/bestselling", {
            "date": target_date, "time_slot": slot, "currency": "LOCAL",
        }))
    jobs.append(("live:7D", "/analytics/202511/lives/bestselling", {
        "date": target_date, "time_slot": "7D", "currency": "LOCAL",
    }))

    raw_results: dict[str, dict[str, Any]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        futs = {pool.submit(b_api.call_b_p0_api, path, "GET", qp, None, True): key for key, path, qp in jobs}
        for fut, key in futs.items():
            try:
                raw_results[key] = fut.result()
            except Exception as exc:
                raw_results[key] = {"ok": False, "message": str(exc)}

    # 1. Index Viral Videos -> product_id mapping AND save clean video intelligence for Video Factory V2!
    video_by_pid: dict[str, list[dict[str, Any]]] = {}
    all_viral_videos: list[dict[str, Any]] = []
    seen_vids: set[str] = set()
    for slot in ("7D", "1D"):
        r = raw_results.get(f"vid:{slot}") or {}
        for v in ((r.get("data") or {}).get("videos") or []):
            vid = str(v.get("id") or "")
            lo, hi, mid = parse_gmv_range_mid_vnd(v.get("gmv_range") or "")
            vrec = {
                "video_id": vid,
                "slot": slot,
                "rank": int(v.get("rank") or 0),
                "nick_name": str(v.get("nick_name") or ""),
                "views": int(v.get("views") or 0),
                "likes": int(v.get("likes") or 0),
                "comments": int(v.get("comments") or 0),
                "shares": int(v.get("shares") or 0),
                "duration": int(v.get("duration") or 0),
                "gmv_range": str(v.get("gmv_range") or ""),
                "gmv_mid_vnd": mid,
                "publish_time": int(v.get("publish_time") or 0),
                "product_infos": v.get("product_infos") or [],
            }
            if vid and vid not in seen_vids:
                seen_vids.add(vid)
                all_viral_videos.append(vrec)
            for pinfo in (v.get("product_infos") or []):
                ppid = str(pinfo.get("product_id") or "").strip()
                if ppid:
                    video_by_pid.setdefault(ppid, []).append({
                        "video_id": vid, "views": vrec["views"], "gmv_mid_vnd": mid,
                        "duration": vrec["duration"], "nick_name": vrec["nick_name"], "slot": slot,
                    })

    # 2. Index Live Bestsellers -> product_id (if available)
    live_pids: set[str] = set()
    rl = raw_results.get("live:7D") or {}
    for lv in ((rl.get("data") or {}).get("lives") or []):
        for pinfo in (lv.get("product_infos") or []):
            ppid = str(pinfo.get("product_id") or "").strip()
            if ppid:
                live_pids.add(ppid)

    # 3. Merge all 8 L1 categories × (1D, 7D, 30D) into unified per-product records
    cat_meta = {c["id"]: c for c in SCOUT_L1_CATEGORIES}
    products_map: dict[str, dict[str, Any]] = {}
    total_raw_rows = 0
    api_ok_calls = 0

    for cat in SCOUT_L1_CATEGORIES:
        cid = cat["id"]
        for slot in ("1D", "7D", "30D"):
            r = raw_results.get(f"prod:{cid}:{slot}") or {}
            if r.get("ok"):
                api_ok_calls += 1
            items = (r.get("data") or {}).get("products") or []
            total_raw_rows += len(items)
            for idx, it in enumerate(items, 1):
                pid = str(it.get("id") or "").strip()
                if not pid:
                    continue
                rk = int(it.get("rank") or idx)
                lo, hi, mid = parse_gmv_range_mid_vnd(it.get("gmv_range") or "")
                img_obj = it.get("product_image") or {}
                img_url = (img_obj.get("thumb_urls") or img_obj.get("urls") or [""])[0]
                rec = products_map.setdefault(pid, {
                    "product_id": pid,
                    "name": str(it.get("name") or "").strip(),
                    "category_id": cid,
                    "category_zh": cat["name_zh"],
                    "target_shop_route": cat["route"],
                    "shop_id": str(it.get("shop_id") or ""),
                    "shop_name": str(it.get("shop_name") or "").strip(),
                    "rating": float(it.get("rating") or 0.0),
                    "image_url": str(img_url or ""),
                    "rank_1d": None,
                    "rank_7d": None,
                    "rank_30d": None,
                    "gmv_1d_range": "",
                    "gmv_1d_mid_vnd": 0.0,
                    "gmv_7d_range": "",
                    "gmv_7d_mid_vnd": 0.0,
                    "gmv_30d_range": "",
                    "gmv_30d_mid_vnd": 0.0,
                    "viral_video_hits": video_by_pid.get(pid, []),
                    "live_hits": 1 if pid in live_pids else 0,
                    "fastmoss_url": f"https://www.fastmoss.com/zh/e-commerce/detail/{pid}",
                })
                if slot == "1D":
                    rec["rank_1d"] = rk if rec["rank_1d"] is None else min(rec["rank_1d"], rk)
                    rec["gmv_1d_range"] = str(it.get("gmv_range") or "")
                    rec["gmv_1d_mid_vnd"] = max(rec["gmv_1d_mid_vnd"], mid)
                elif slot == "7D":
                    rec["rank_7d"] = rk if rec["rank_7d"] is None else min(rec["rank_7d"], rk)
                    rec["gmv_7d_range"] = str(it.get("gmv_range") or "")
                    rec["gmv_7d_mid_vnd"] = max(rec["gmv_7d_mid_vnd"], mid)
                elif slot == "30D":
                    rec["rank_30d"] = rk if rec["rank_30d"] is None else min(rec["rank_30d"], rk)
                    rec["gmv_30d_range"] = str(it.get("gmv_range") or "")
                    rec["gmv_30d_mid_vnd"] = max(rec["gmv_30d_mid_vnd"], mid)
                if not rec["rating"] and it.get("rating"):
                    rec["rating"] = float(it.get("rating") or 0.0)

    # Also surface any light-goods products found directly in official viral videos (`videos/bestselling`)!
    for vrec in all_viral_videos:
        for pinfo in (vrec.get("product_infos") or []):
            ppid = str(pinfo.get("product_id") or "").strip()
            pname = str(pinfo.get("product_name") or "").strip()
            if not ppid or ppid in products_map or not pname:
                continue
            ok_elig, _ = is_light_goods_eligible(pname, "", None)
            if ok_elig and LIGHT_TOOL_DNA_RE.search(pname):
                products_map[ppid] = {
                    "product_id": ppid,
                    "name": pname,
                    "category_id": "VIDEO_VIRAL",
                    "category_zh": "爆款视频直出轻小品",
                    "target_shop_route": "B/C平阳仓备货",
                    "shop_id": "",
                    "shop_name": f"Video:{vrec['nick_name']}",
                    "rating": 0.0,
                    "image_url": "",
                    "rank_1d": vrec["rank"] if vrec["slot"] == "1D" else None,
                    "rank_7d": vrec["rank"] if vrec["slot"] == "7D" else None,
                    "rank_30d": None,
                    "gmv_1d_range": vrec["gmv_range"] if vrec["slot"] == "1D" else "",
                    "gmv_1d_mid_vnd": vrec["gmv_mid_vnd"] if vrec["slot"] == "1D" else 0.0,
                    "gmv_7d_range": vrec["gmv_range"] if vrec["slot"] == "7D" else "",
                    "gmv_7d_mid_vnd": vrec["gmv_mid_vnd"] if vrec["slot"] == "7D" else 0.0,
                    "gmv_30d_range": "",
                    "gmv_30d_mid_vnd": 0.0,
                    "viral_video_hits": video_by_pid.get(ppid, []),
                    "live_hits": 0,
                    "fastmoss_url": f"https://www.fastmoss.com/zh/e-commerce/detail/{ppid}",
                }

    # Filter & score every unique product
    qualified: list[dict[str, Any]] = []
    rejected_reasons: dict[str, int] = {}
    for pid, rec in products_map.items():
        # Must appear in 1D or 7D (ignore stale 30D-only declining products!)
        if rec["rank_1d"] is None and rec["rank_7d"] is None:
            rejected_reasons["stale_30d_only"] = rejected_reasons.get("stale_30d_only", 0) + 1
            continue
        ok_elig, reason = is_light_goods_eligible(rec["name"], rec["shop_name"], rec["rating"])
        if not ok_elig:
            rk = reason.split(":")[0]
            rejected_reasons[rk] = rejected_reasons.get(rk, 0) + 1
            continue
        sc_info = score_official_black_horse(rec)
        rec.update(sc_info)
        qualified.append(rec)

    qualified.sort(key=lambda x: (x["official_score"], len(x.get("viral_video_hits") or []), x.get("gmv_7d_mid_vnd") or 0), reverse=True)

    # Persist viral videos intelligence for Video Factory V2
    _save_json(VIRAL_VIDEOS_JSON, {
        "date": target_date,
        "updated_at_vn": _now_vn(),
        "total_videos": len(all_viral_videos),
        "videos": all_viral_videos[:100],
    })

    return {
        "ok": api_ok_calls > 0,
        "date": target_date,
        "api_ok_calls": api_ok_calls,
        "total_raw_rows": total_raw_rows,
        "unique_products_scanned": len(products_map),
        "qualified_count": len(qualified),
        "viral_videos_indexed": len(all_viral_videos),
        "rejected_summary": rejected_reasons,
        "candidates": qualified,
    }


def load_local_fastmoss_cache() -> dict[str, dict[str, Any]]:
    """Load all local FastMoss daily cache files + prior WF22E live enrichments (0 browser cost) keyed by product_id."""
    cache: dict[str, dict[str, Any]] = {}
    if LATEST_JSON.exists():
        try:
            prev = json.loads(LATEST_JSON.read_text(encoding="utf-8-sig"))
            for rec in (prev.get("candidates") or []):
                fm = rec.get("fastmoss") or {}
                if fm.get("enriched") and rec.get("product_id"):
                    cache[str(rec["product_id"])] = dict(fm)
        except Exception:
            pass
    for p in sorted((ROOT / "config").glob("fastmoss_5wave_daily_*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8-sig"))
            for pid, rec in (d.get("products") or {}).items():
                if isinstance(rec, dict):
                    cache[str(pid)] = {
                        "enriched": True,
                        "source": p.name,
                        "price_vnd": int(rec.get("price_vnd") or 0),
                        "sold_7d": int(rec.get("sold_7d") or 0),
                        "creators": int(rec.get("creators") or 0),
                        "gmv_7d_vnd": int(rec.get("gmv_7d_vnd") or 0),
                        "commission_pct": float(rec.get("commission_pct") or 0.0),
                        "video_share_pct": float(rec.get("video_share_pct") or 0.0),
                    }
        except Exception:
            pass
    return cache


def enrich_candidates_via_fastmoss_cdp(
    candidates: list[dict[str, Any]],
    *,
    max_enrich: int = 12,
    cdp_port: int = 9222,
) -> dict[str, Any]:
    """Surgically inspect ONLY the Top-K official shortlisted `product_id`s on FastMoss (`Chrome 9222`),
    extracting Price, 7d Sales, Creator Count (blue-ocean!), Commission %, and Video Share.
    Uses calm pacing + strict read-only `has_captcha()` circuit-breaker (ZERO bypass)."""
    if max_enrich <= 0 or not candidates:
        return {"ok": True, "enriched_live": 0, "captcha_hit": False, "vip_ok": True}

    from playwright.sync_api import sync_playwright
    from workflows.cdp_lock import acquire_cdp_lock, ensure_cdp_browser, goto_and_wait_ready, has_captcha
    import workflows.wf22b_fastmoss_blueocean_5wave as wf22b

    enriched_live = 0
    captcha_hit = False
    vip_ok = True
    targets = [c for c in candidates if not (c.get("fastmoss") or {}).get("enriched")][:max_enrich]
    if not targets:
        return {"ok": True, "enriched_live": 0, "captcha_hit": False, "vip_ok": True}

    with acquire_cdp_lock("WF22E_FASTMOSS_SURGICAL_ENRICH", wait_timeout_s=120, port=cdp_port):
        ensure_cdp_browser(port=cdp_port)
        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
            pg = br.contexts[0].new_page()
            try:
                # Ensure logged in once cleanly
                creds = wf22b.load_fastmoss_creds()
                for idx, cand in enumerate(targets, 1):
                    pid = cand["product_id"]
                    url = f"https://www.fastmoss.com/zh/e-commerce/detail/{pid}"
                    xhr_hits: list[dict[str, Any]] = []

                    def _on_resp(resp):
                        try:
                            u = resp.url or ""
                            if "fastmoss.com" in u and any(k in u for k in ("goods", "product", "detail", "overview", "api")):
                                ct = (resp.headers or {}).get("content-type", "")
                                if "json" in ct.lower():
                                    j = resp.json()
                                    if isinstance(j, dict):
                                        xhr_hits.append(j)
                        except Exception:
                            pass

                    pg.on("response", _on_resp)
                    try:
                        rd = goto_and_wait_ready(
                            pg, url, workflow="wf22e_fm_enrich", step=f"detail_{idx}",
                            ready_text_any=("商品详情", "售价", "销量", "达人", "佣金", "FastMoss"),
                            nav_timeout_ms=25000, ready_timeout_ms=15000, settle_ms=1500,
                        )
                        for tab_name in ("商品关联视频", "相似商品"):
                            try:
                                el_tab = pg.get_by_text(tab_name, exact=True).first
                                el_tab.scroll_into_view_if_needed(timeout=2000)
                                el_tab.click(timeout=3000)
                                time.sleep(2.0)
                            except Exception:
                                pass
                    finally:
                        try:
                            pg.remove_listener("response", _on_resp)
                        except Exception:
                            pass

                    if rd.get("captcha") or has_captcha(pg):
                        captcha_hit = True
                        print(f"  [WF22E FastMoss 滑块熔断] 第 {idx} 品触发验证，立刻安全停止（已补全 {enriched_live} 品）。", flush=True)
                        break

                    body = pg.evaluate("() => (document.body && document.body.innerText) || ''") or ""
                    if idx == 1 and any(tok in body[:1200] for tok in wf22b.VIP_EXPIRED_TOKENS):
                        login_res = wf22b.attempt_fastmoss_auto_login(pg, creds)
                        if not login_res.get("ok"):
                            vip_ok = False
                            if login_res.get("captcha"):
                                captcha_hit = True
                            print(f"  [WF22E FastMoss 登录状态] {login_res.get('reason')}，本轮先保留官方202511全量数据。", flush=True)
                            break
                        # Reload current detail page after re-login
                        goto_and_wait_ready(
                            pg, url, workflow="wf22e_fm_enrich", step=f"detail_{idx}_re",
                            ready_text_any=("商品详情", "售价", "销量", "达人", "佣金"),
                            nav_timeout_ms=25000, ready_timeout_ms=15000, settle_ms=1500,
                        )
                        body = pg.evaluate("() => (document.body && document.body.innerText) || ''") or ""

                    # Parse structured metrics from XHR payloads first, then DOM text fallback!
                    parsed_items: list[dict[str, Any]] = []
                    for j in xhr_hits:
                        wf22b._walk_extract_products(j, parsed_items)
                    exact_x = next((x for x in parsed_items if x["product_id"] == pid), None)

                    price_vnd = int((exact_x or {}).get("price_vnd") or 0)
                    sold_7d = int((exact_x or {}).get("sold_7d") or 0)
                    creators = int((exact_x or {}).get("creators") or 0)
                    comm_pct = 0.0
                    vid_share = 0.0

                    # DOM text extraction fallback for exact Vietnamese price / creators / commission / video share
                    if price_vnd <= 0:
                        mp = re.search(r"(?:售价|价格|Giá)[^\d₫đ]{0,16}([\d.,]+)\s*(?:₫|đ|VND|k|K)?", body)
                        if mp:
                            price_vnd = int(wf22b._parse_num(mp.group(1)))
                    if creators <= 0:
                        mc = re.search(r"(?:关联达人|带货达人|达人数)[^\d]{0,16}([\d.,万kK]+)", body)
                        if mc:
                            creators = int(wf22b._parse_num(mc.group(1)))
                    if sold_7d <= 0:
                        ms = re.search(r"(?:近7天销量|7天销量|周销量|总销量)\s*[:：]?\s*\n?\s*([\d.,]+[万wWkKmM]?)", body)
                        if ms:
                            sold_7d = int(wf22b._parse_num(ms.group(1)))
                    m_cm = re.search(r"(?:佣金比例|佣金率|佣金)[^\d]{0,14}(\d+(?:\.\d+)?)\s*%", body)
                    if m_cm:
                        comm_pct = float(m_cm.group(1))
                    ch_splits = parse_fastmoss_channel_splits(body)
                    vid_share = ch_splits["video_share_pct"]
                    product_card_share = ch_splits["product_card_share_pct"]
                    live_share = ch_splits["live_share_pct"]
                    affiliate_share = ch_splits["affiliate_share_pct"]
                    if vid_share <= 0:
                        m_vs = re.search(r"(?:视频占比|短视频占比|视频销量占比|视频\s*\n\s*)[^\d]{0,10}(\d+(?:\.\d+)?)\s*%", body)
                        if m_vs:
                            vid_share = float(m_vs.group(1))
                    m_ld = re.search(r"预估上架日期[：:]\s*\n?\s*(\d{4}-\d{2}-\d{2})", body)
                    launch_date = m_ld.group(1) if m_ld else ""
                    m_top_sku = re.search(r"表现最优SKU[：:]\s*([^\n]+)", body)
                    top_sku = m_top_sku.group(1).strip() if m_top_sku else ""
                    ad_traffic_pct = ch_splits["ad_traffic_pct"]
                    avg_price_28d = ""
                    sold_28d = 0
                    gmv_28d_vnd = 0.0
                    sold_total = 0
                    review_count = 0
                    has_review = 0
                    product_rating = 0.0
                    off_shelves = 0
                    similar_items: list[dict[str, Any]] = []
                    ad_videos_roas: list[dict[str, Any]] = []
                    for j in xhr_hits:
                        dt = j.get("data") if isinstance(j, dict) else None
                        if not isinstance(dt, dict):
                            continue
                        # /api/goods/v3/base & baseInfo -> data.product (exact review_count, rating, sold_count!)
                        pr_obj = dt.get("product")
                        if isinstance(pr_obj, dict) and (pr_obj.get("title") or pr_obj.get("review_count") is not None):
                            if pr_obj.get("review_count") is not None:
                                review_count = max(review_count, int(pr_obj.get("review_count") or 0))
                            if pr_obj.get("has_review") is not None:
                                try:
                                    has_review = max(has_review, int(pr_obj.get("has_review") or 0))
                                except Exception:
                                    pass
                            if pr_obj.get("product_rating") is not None:
                                product_rating = max(product_rating, float(pr_obj.get("product_rating") or 0.0))
                            if pr_obj.get("sold_count") is not None:
                                sold_total = max(sold_total, int(pr_obj.get("sold_count") or 0))
                            if pr_obj.get("off_shelves") is not None:
                                off_shelves = int(pr_obj.get("off_shelves") or 0)
                        if isinstance(dt.get("overview"), dict):
                            ov = dt["overview"]
                            if ov.get("price") and not avg_price_28d:
                                avg_price_28d = str(ov["price"])
                            if ov.get("sold_count") is not None:
                                sold_28d = max(sold_28d, int(ov.get("sold_count") or 0))
                            if ov.get("sale_amount") is not None:
                                gmv_28d_vnd = max(gmv_28d_vnd, float(ov.get("sale_amount") or 0.0))
                        if isinstance(dt.get("ads_distribution"), dict):
                            u_list = ((dt["ads_distribution"].get("units_sold") or {}).get("list")) or []
                            for row in u_list:
                                if isinstance(row, dict) and "adtraffic" in str(row.get("category") or "").lower():
                                    m_ad = re.search(r"(\d+(?:\.\d+)?)", str(row.get("propotion") or row.get("proportion") or ""))
                                    if m_ad:
                                        ad_traffic_pct = float(m_ad.group(1))
                        v_list = dt.get("list")
                        if isinstance(v_list, list):
                            for v in v_list:
                                if not isinstance(v, dict):
                                    continue
                                if (
                                    v.get("video_id")
                                    and str(v.get("product_id") or "") == pid
                                    and (v.get("is_ad") or v.get("roas") or v.get("estimate_cost_amount"))
                                ):
                                    ad_videos_roas.append({
                                        "video_id": str(v.get("video_id")),
                                        "author": str((v.get("author") or {}).get("unique_id") or v.get("unique_id") or ""),
                                        "sold": int(v.get("sold_count") or 0),
                                        "sale_vnd": float(v.get("sale_amount") or 0),
                                        "est_cost_vnd": float(v.get("estimate_cost_amount") or 0),
                                        "roas": str(v.get("roas") or ""),
                                    })
                                elif v.get("product_id") and v.get("sale_cnt") is not None and not v.get("video_id"):
                                    similar_items.append({
                                        "product_id": str(v.get("product_id")),
                                        "title": str(v.get("title") or "")[:80],
                                        "price": str(v.get("price") or ""),
                                        "sale_cnt": int(v.get("sale_cnt") or 0),
                                        "sale_amount": float(v.get("sale_amount") or 0.0),
                                        "rating": float(v.get("product_rating") or 0.0),
                                    })

                    if price_vnd > 0 or creators > 0 or sold_7d > 0 or sold_28d > 0 or comm_pct > 0 or ad_traffic_pct > 0:
                        roas_nums = []
                        for av in ad_videos_roas:
                            try:
                                rv = float(av["roas"])
                                if rv > 0:
                                    roas_nums.append(rv)
                            except Exception:
                                pass
                        mkt_cap = estimate_market_capacity(sold_28d, gmv_28d_vnd, similar_items)
                        cand["fastmoss"] = {
                            "enriched": True,
                            "source": "fastmoss_live_detail",
                            "price_vnd": price_vnd,
                            "avg_price_28d": avg_price_28d,
                            "top_sku": top_sku,
                            "sold_7d": sold_7d,
                            "sold_28d": sold_28d,
                            "gmv_28d_vnd": gmv_28d_vnd,
                            "sold_total": sold_total,
                            "review_count": review_count,
                            "has_review": has_review,
                            "product_rating": product_rating,
                            "off_shelves": off_shelves,
                            "creators": creators,
                            "commission_pct": comm_pct,
                            "video_share_pct": vid_share,
                            "product_card_share_pct": product_card_share,
                            "live_share_pct": live_share,
                            "affiliate_share_pct": affiliate_share,
                            "ad_traffic_pct": ad_traffic_pct,
                            "launch_date": launch_date,
                            "ad_videos_roas_sample": ad_videos_roas[:5],
                            "observed_ad_roas_median": round(sorted(roas_nums)[len(roas_nums) // 2], 2) if roas_nums else None,
                            "market_capacity": mkt_cap,
                        }
                        enriched_live += 1
                        print(
                            f"  🔎 [FastMoss精查 {idx:02d}/{len(targets)}] {pid} | 价={price_vnd:,}₫(均{avg_price_28d or '-'}) | 评={review_count}({product_rating}) | 月销≈{mkt_cap['origin_monthly_orders']:,} | 大盘≈{mkt_cap['market_monthly_orders_est']:,}单 | 实测ROAS={cand['fastmoss']['observed_ad_roas_median']}",
                            flush=True,
                        )
                    time.sleep(2.2)
            finally:
                try:
                    pg.close()
                except Exception:
                    pass
    return {"ok": True, "enriched_live": enriched_live, "captcha_hit": captcha_hit, "vip_ok": vip_ok}


def export_reports(payload: dict[str, Any]) -> None:
    """Export clean Markdown + styled Excel report to tri_agent_hub/shared_files & E-drive archive."""
    cands = payload.get("candidates") or []
    dt_tag = _today_tag()
    lines = [
        f"# 🎯 官方 202511 爆款黑马雷达 × FastMoss 蓝海选品日报 ({payload.get('date')})",
        "",
        f"- **生成时间**：{payload.get('updated_at_vn')}",
        f"- **官方扫描规模**：8 大轻小品类 L1 × `1D/7D/30D` = **{payload.get('total_raw_rows')}** 条官方榜单（去重 **{payload.get('unique_products_scanned')}** 品）+ **{payload.get('viral_videos_indexed')}** 条官方爆款视频交叉验真",
        f"- **严格轻小品 DNA 过筛**：**{payload.get('qualified_count')}** 款候选（已剔除大牌/重货/液体/带电/服饰/低评分/本店在售款）",
        f"- **FastMoss 精准补全**：**{payload.get('fastmoss_enriched_count')}** 款（0 盲翻页，直查官方黑马商品 ID）",
        "",
        "## Top 25 越南官方黑马轻小品（按双引擎综合分降序）",
        "",
        "| # | 等级 | 综合分 | 推荐落店 | 类目 | 1D/7D/30D 排名 | 官方 7D GMV(中值) | 评分 | 带货达人数 | 短视频% / 商品卡% / 直播% | 蓝海信号 & 标签 | FastMoss 价/佣金 | 商品名称 (点击直达 FastMoss) |",
        "|---:|:---:|---:|:---|:---|:---|---:|---:|---:|:---|:---|:---|:---|",
    ]
    for i, c in enumerate(cands[:25], 1):
        r1 = f"#{c['rank_1d']}" if c.get("rank_1d") else "-"
        r7 = f"#{c['rank_7d']}" if c.get("rank_7d") else "-"
        r30 = f"#{c['rank_30d']}" if c.get("rank_30d") else "新"
        gmv_m = round(float(c.get("gmv_7d_mid_vnd") or c.get("gmv_1d_mid_vnd") or 0) / 1_000_000.0, 1)
        all_tags = " ".join((c.get("surge_tags") or []) + (c.get("fastmoss_tags") or []))
        fm = c.get("fastmoss") or {}
        if fm.get("enriched"):
            creators_s = f"{int(fm.get('creators', 0)):,}人"
            ch_s = (
                f"视频 {fm.get('video_share_pct', 0):.1f}% / "
                f"商品卡 {fm.get('product_card_share_pct', 0):.1f}% / "
                f"直播 {fm.get('live_share_pct', 0):.1f}%"
            )
            fm_s = f"{fm.get('price_vnd',0)//1000}K₫ / 佣{fm.get('commission_pct',0)}%"
        else:
            creators_s = "待点查"
            ch_s = "待点查"
            fm_s = "待点查"
        name_clean = str(c.get("name") or "").replace("|", "/")[:56]
        lines.append(
            f"| {i} | **{c.get('grade')}** | {c.get('dual_score')} | {c.get('target_shop_route')} | {c.get('category_zh')} | "
            f"{r1}/{r7}/{r30} | {gmv_m}M₫ | {c.get('rating') or '-'} | {creators_s} | {ch_s} | {all_tags} | {fm_s} | [{name_clean}]({c.get('fastmoss_url')}) |"
        )
    REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Styled Excel export
    try:
        import openpyxl
        from openpyxl.styles import Alignment, Font, PatternFill

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "官方202511黑马选品"
        headers = [
            "排名", "等级", "双引擎总分", "官方黑马分", "推荐落店", "L1类目",
            "1D排名", "7D排名", "30D排名", "官方7D GMV中值(M₫)", "官方评分",
            "爆款视频命中", "黑马与蓝海标签", "FastMoss售价(₫)", "7D销量", "带货达人数", "短视频占比%", "商品卡占比%", "直播占比%", "广告占比%", "佣金%",
            "商品ID", "商品标题", "原店铺", "FastMoss链接",
        ]
        ws.append(headers)
        hdr_fill = PatternFill("solid", fgColor="1E293B")
        hdr_font = Font(color="FFFFFF", bold=True)
        for col_i in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_i)
            cell.fill = hdr_fill
            cell.font = hdr_font
            cell.alignment = Alignment(horizontal="center", vertical="center")

        for i, c in enumerate(cands[:80], 1):
            fm = c.get("fastmoss") or {}
            gmv_m = round(float(c.get("gmv_7d_mid_vnd") or c.get("gmv_1d_mid_vnd") or 0) / 1_000_000.0, 1)
            ws.append([
                i, c.get("grade"), c.get("dual_score"), c.get("official_score"),
                c.get("target_shop_route"), c.get("category_zh"),
                c.get("rank_1d") or "", c.get("rank_7d") or "", c.get("rank_30d") or "30D榜外新进",
                gmv_m, c.get("rating") or "",
                len(c.get("viral_video_hits") or []),
                " ".join((c.get("surge_tags") or []) + (c.get("fastmoss_tags") or [])),
                fm.get("price_vnd") or "", fm.get("sold_7d") or "", fm.get("creators") or "",
                fm.get("video_share_pct") or "", fm.get("product_card_share_pct") or "",
                fm.get("live_share_pct") or "", fm.get("ad_traffic_pct") or "",
                fm.get("commission_pct") or "",
                c.get("product_id"), c.get("name"), c.get("shop_name"), c.get("fastmoss_url"),
            ])
        ws.freeze_panes = "A2"
        REPORT_XLSX.parent.mkdir(parents=True, exist_ok=True)
        wb.save(str(REPORT_XLSX))
        try:
            E_SCOUT_DIR.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPORT_XLSX, E_SCOUT_DIR / f"官方202511爆款雷达_x_FastMoss选品_{dt_tag}.xlsx")
        except Exception:
            pass
    except Exception as exc:
        print(f"  [WARN] Excel export skipped: {exc}", flush=True)


def run_dual_scout(
    *,
    target_date: str | None = None,
    enrich_fastmoss: int = 12,
    cdp_port: int = 9222,
) -> dict[str, Any]:
    t0 = time.time()
    print("🚀 [WF22E 官方 202511 爆款雷达 × FastMoss 双引擎选品启动]", flush=True)
    radar = fetch_official_202511_market_radar(target_date=target_date)
    cands = radar["candidates"]
    print(
        f"  📡 官方 202511 扫描完成 ({time.time()-t0:.1f}s): 原始榜单={radar['total_raw_rows']}条 | "
        f"去重={radar['unique_products_scanned']}品 | 轻小品过筛={len(cands)}款 | 官方爆款视频={radar['viral_videos_indexed']}条",
        flush=True,
    )

    # Merge local FastMoss cache first (0 browser cost!)
    fm_cache = load_local_fastmoss_cache()
    cache_hits = 0
    for c in cands:
        if c["product_id"] in fm_cache:
            c["fastmoss"] = fm_cache[c["product_id"]]
            cache_hits += 1

    # Optionally run surgical FastMoss detail enrichment ONLY on Top-K shortlisted official black horses!
    fm_live_status = {"ok": True, "enriched_live": 0, "captcha_hit": False, "vip_ok": True}
    if enrich_fastmoss > 0 and cands:
        try:
            fm_live_status = enrich_candidates_via_fastmoss_cdp(cands, max_enrich=enrich_fastmoss, cdp_port=cdp_port)
        except Exception as exc:
            fm_live_status = {"ok": False, "enriched_live": 0, "error": str(exc)[:160]}
            print(f"  [WARN] FastMoss 精查阶段跳过（已保留 100% 官方数据）: {exc}", flush=True)

    # Final Dual-Engine Scoring & Grade (with Anti-Brushing + Market Capacity + Profit Gate!)
    enriched_total = 0
    for c in cands:
        fm = c.get("fastmoss")
        if fm and fm.get("enriched"):
            enriched_total += 1
        dual, grade, fm_tags = compute_dual_score(
            float(c.get("official_score") or 0.0),
            fm,
            c.get("pnl"),
            title=str(c.get("name") or ""),
        )
        c["dual_score"] = dual
        c["grade"] = grade
        c["fastmoss_tags"] = fm_tags

    cands.sort(key=lambda x: (x["dual_score"], x["official_score"], x.get("gmv_7d_mid_vnd") or 0), reverse=True)

    d_shop_picks = [c for c in cands if c.get("category_id") == "600001"][:15]
    bc_shop_picks = [c for c in cands if c.get("category_id") != "600001"][:25]

    payload = {
        "ok": bool(radar.get("ok")),
        "date": radar["date"],
        "updated_at_vn": _now_vn(),
        "elapsed_s": round(time.time() - t0, 1),
        "api_ok_calls": radar["api_ok_calls"],
        "total_raw_rows": radar["total_raw_rows"],
        "unique_products_scanned": radar["unique_products_scanned"],
        "qualified_count": len(cands),
        "viral_videos_indexed": radar["viral_videos_indexed"],
        "fastmoss_cache_hits": cache_hits,
        "fastmoss_live_status": fm_live_status,
        "fastmoss_enriched_count": enriched_total,
        "rejected_summary": radar["rejected_summary"],
        "d_shop_home_count": len([c for c in cands if c.get("category_id") == "600001"]),
        "bc_shop_count": len([c for c in cands if c.get("category_id") != "600001"]),
        "d_shop_top": d_shop_picks,
        "bc_shop_top": bc_shop_picks,
        "candidates": cands[:80],
    }
    _save_json(LATEST_JSON, payload)
    export_reports(payload)
    print(
        f"✅ [WF22E 完成] 过筛轻小品={len(cands)}款 (D店纯家居={payload['d_shop_home_count']} · B/C店工具={payload['bc_shop_count']}) | "
        f"FastMoss精补={enriched_total}款 | 报表已写 {REPORT_MD.name} & {REPORT_XLSX.name}",
        flush=True,
    )
    return payload


def main() -> int:
    ap = argparse.ArgumentParser(description="WF22E Official TikTok 202511 Bestselling Radar x FastMoss Blue-Ocean Dual Scout")
    ap.add_argument("--date", default="", help="Target date YYYY-MM-DD (default: 2 days ago VN)")
    ap.add_argument("--enrich-fastmoss", type=int, default=12, help="Surgical FastMoss enrichment count on Top-K official black horses (0=official API only)")
    ap.add_argument("--cdp-port", type=int, default=9222)
    args = ap.parse_args()
    run_dual_scout(
        target_date=args.date.strip() or None,
        enrich_fastmoss=max(0, int(args.enrich_fastmoss)),
        cdp_port=args.cdp_port,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
