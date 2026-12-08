#!/usr/bin/env python3
"""
WF15: Phase 4 Product Scoring Card, 5-Day Cross-Border Test Promotion Engine & Funnel Tracker.

Implements:
  1. 6-Dimension Product Scoring Card (100 pts max, >= 75 qualifies for jackcao test):
       - Demand (25 pts): sales_28d & sales_total / GMV
       - Competition Opportunity (15 pts): cross-border slow shipping, low benchmark comm (<12%), moderate video saturation
       - Profit / Break-even ROI (25 pts): FX 3,600, land shipping 18 RMB/kg, platform fee (19% or 21.5% + 3,000₫ fixed + 1,200₫ pack),
         15% affiliate comm; highest when break-even ROI <= 1.85 and net profit/order >= 6 RMB
       - Logistics Friendliness (15 pts): <= 180g, 0 liquid, 0 battery, unbreakable
       - 3s Visual Hookability (10 pts): visual demo / contrast hooks + video traction
       - Category Compliance (10 pts): jackcao-legal (家居用品 19%) vs Kim Cát local-only
     Auto-loads all scout JSONs from `config/scout_12h_rounds/*.json` and scratch `hour_*.json`
     (deduplicated by `pid`) + TOP6 Excel (`TOP6_黄金暴利组合_平阳仓首批采购执行表_20261208.xlsx`),
     ranks all SKUs, tags lifecycle status, and writes `config/product_pool_scored.json`.
  2. 5-Day Cross-Border Test Promotion Engine (`evaluate_jackcao_tests`):
     STRICTLY READ-ONLY check on CDP 9224 (opens a NEW tab and closes it in `finally`) of `jackcao`
     Product Manage + Open Collaboration for Wave-1 test SKUs, evaluating:
       `orders >= 3 OR atc_rate >= 3.0% OR creator_shares >= 2 -> PROMOTE_TO_BINH_DUONG`
       `elif days_live >= 5 -> RETIRE`
       `else -> TESTING (Day X/5)`
     Writes `config/jackcao_test_funnel.json` with clean offline fallback if CDP 9224 is unavailable.

Usage:
    python workflows/wf15_product_scoring_and_funnel.py [--offline] [--top 15]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
try:
    import silent_win  # noqa: F401
except Exception:
    pass

SCOUT_ROUNDS_DIR = ROOT / "config" / "scout_12h_rounds"
SCRATCH_SCOUT_DIR = Path(
    r"C:\Users\Administrator\.gemini\antigravity\brain\79917fde-25ef-4bfe-b842-a1bf75f9e863\scratch"
)
TOP6_XLSX_PATH = (
    ROOT
    / "tri_agent_hub"
    / "shared_files"
    / "TOP6_黄金暴利组合_平阳仓首批采购执行表_20261208.xlsx"
)
SKU_COSTS_PATH = ROOT / "config" / "sku_costs.json"
SUPPLIERS_DB_PATH = ROOT / "config" / "suppliers_db.json"
OUTPUT_SCORED_PATH = ROOT / "config" / "product_pool_scored.json"
OUTPUT_FUNNEL_PATH = ROOT / "config" / "jackcao_test_funnel.json"

# Phase 4 Unit Economics Constants
FX_VND_PER_RMB = 3600.0
LAND_SHIPPING_RMB_PER_KG = 18.0
FIXED_FEE_VND = 3000.0
PACK_VND = 1200.0
DEFAULT_AFFILIATE_COMM_PCT = 0.15
QUALIFY_SCORE_THRESHOLD = 75.0

# Timezone for Vietnam Seller Center ("今日 HH:MM" / "昨日 HH:MM")
VN_TZ = timezone(timedelta(hours=7))

# Lifecycle status enum values
LIFECYCLE_CANDIDATE = "candidate"
LIFECYCLE_TESTING_JACKCAO = "testing_jackcao"
LIFECYCLE_PROMOTE_BINH_DUONG = "promote_to_binh_duong"
LIFECYCLE_STOCKED_KIMCAT = "stocked_kimcat"
LIFECYCLE_RETIRED = "retired"

# Category compliance classification
JACKCAO_LEGAL_SLUGS = {
    "kitchen_gadgets",
    "bathroom_storage",
    "wardrobe_storage",
    "laundry_fabric_care",
    "home_sleep_pest",
    "desk_office_study",
    "home_cleaning_daily",
    "home_supplies",
}
LOCAL_ONLY_19_SLUGS = {
    "3c_passive_acc",
    "car_moto_light",
    "pet_grooming_tools",
    "home_fitness_massage",
    "hardware_tools",
}
LOCAL_ONLY_215_SLUGS = {
    "beauty_tools",
    "hair_styling_tools",
    "personal_care",
}

# Known delisted/retired PIDs from store history
KNOWN_RETIRED_PIDS = {
    "1738967389046670734",  # delisted eagle nail clipper
    "1738967460431103374",  # delisted usb nightlight
    "1738967500706514318",  # delisted 5m tape measure
    "1738409630050256499",  # rejected moto mount
}

# Wave-1 Jackcao 6 Cross-Border Test SKUs
JACKCAO_SHOP_ID = "7494941859874899251"
JACKCAO_CDP_PORT = 9224
JACKCAO_MANAGE_URL = "https://seller.tiktokshopglobalselling.com/product/manage?shop_region=VN"
JACKCAO_OPEN_COLLAB_URL = (
    f"https://seller.tiktokshopglobalselling.com/affiliate/collaboration/open-collaboration"
    f"?shop_region=VN&shop_id={JACKCAO_SHOP_ID}"
)

JACKCAO_WAVE1_SKUS: list[dict[str, Any]] = [
    {
        "pid": "1739003878399116595",
        "name_zh": "金刚砂玻璃水垢魔力擦 (Wave-1)",
        "benchmark_pid": "1737446289758061936",
        "default_launched_at": "2026-12-08T15:21:00+07:00",
    },
    {
        "pid": "1739004267975509299",
        "name_zh": "硅胶防臭地漏芯三件套 (Wave-1)",
        "benchmark_pid": "1738228699750434122",
        "default_launched_at": "2026-12-08T15:24:00+07:00",
    },
    {
        "pid": "1739004411026113843",
        "name_zh": "70g 固体香薰膏 (Wave-1)",
        "benchmark_pid": "1734692768729564890",
        "default_launched_at": "2026-12-08T15:31:00+07:00",
    },
    {
        "pid": "1739004504648942899",
        "name_zh": "厨房水槽过滤网袋 (Wave-1)",
        "benchmark_pid": "1736944204843418841",
        "default_launched_at": "2026-12-08T15:32:00+07:00",
    },
    {
        "pid": "1739004863270061363",
        "name_zh": "加厚弹力PE保鲜防尘罩 (Wave-1)",
        "benchmark_pid": "1737950302021649563",
        "default_launched_at": "2026-12-08T15:38:00+07:00",
    },
    {
        "pid": "1739004406653551923",
        "name_zh": "金属硬毛厨房缝隙清洁刷 (Wave-1)",
        "benchmark_pid": "1732257809340335474",
        "default_launched_at": "2026-12-08T15:48:00+07:00",
    },
]


# ==============================================================================
# Helper Utilities
# ==============================================================================

def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _norm_rate(rate: float) -> float:
    r = float(rate)
    return r / 100.0 if r > 1.0 else r


def _parse_cn_number(num_str: str, unit: str = "") -> float:
    val = float(num_str.replace(",", ""))
    if unit == "亿":
        val *= 1e8
    elif unit == "万":
        val *= 1e4
    elif unit.lower() == "k":
        val *= 1e3
    elif unit.lower() == "m":
        val *= 1e6
    return val


def extract_sales_total_and_gmv(product: dict[str, Any]) -> tuple[int, float]:
    """Extract (sales_total, gmv_vnd) from explicit fields or Chinese text summaries."""
    sales_total = int(product.get("sales_total") or 0)
    gmv_vnd = float(product.get("gmv_vnd") or 0.0)
    blob = " ".join(
        str(product.get(k) or "")
        for k in ("price_sku_text", "mold_rule", "stats_text", "name_zh")
    )
    if sales_total <= 0:
        m = re.search(r"(?:总销|累计|出)\s*([\d,\.]+)\s*(万|亿|k|K)?\s*单?", blob)
        if m:
            sales_total = int(round(_parse_cn_number(m.group(1), m.group(2) or "")))
    if gmv_vnd <= 0:
        m = re.search(r"GMV\s*([\d,\.]+)\s*(亿|万|M|m|K|k)?\s*₫?", blob, re.IGNORECASE)
        if m:
            gmv_vnd = _parse_cn_number(m.group(1), m.group(2) or "")
    return sales_total, gmv_vnd


def _detect_logistics_flags(product: dict[str, Any]) -> dict[str, bool]:
    """Detect has_liquid, has_battery, is_fragile, partial_fragile from flags + text."""
    text = f"{product.get('name_zh', '')} {product.get('mold_rule', '')} {product.get('category_zh', '')}"

    # Remove negated phrases before keyword checks so '0液体/非液体/严禁买液体/空喷雾瓶' aren't flagged!
    cleaned = re.sub(
        r"(?:0|零|无|非|不带|不含|去掉|严禁买|纯干|空)\s*(?:液体|液|喷雾|酒精棉片?|电池|电|插电|破损|易碎|玻璃瓶)",
        " ",
        text,
    )
    cleaned = re.sub(r"无热|无电池|0电0液|0液0电|纯线材无电池|非液体|空喷雾瓶|0破损|不碎", " ", cleaned)

    # Liquid check
    if "has_liquid" in product and product["has_liquid"] is not None:
        has_liquid = bool(product["has_liquid"])
    else:
        has_liquid = bool(re.search(r"(?:液体|喷雾剂|精华液|洗发水|沐浴露|精油|凝胶液|清洁液|酒精棉)", cleaned))

    # Battery check
    if "has_battery" in product and product["has_battery"] is not None:
        has_battery = bool(product["has_battery"])
    else:
        has_battery = bool(re.search(r"(?:锂电池|内置电池|充电宝|带电|电池款|蓄电池|干电池|蓝牙耳机)", cleaned))

    # Fragility check
    if "is_fragile" in product and product["is_fragile"] is not None:
        is_fragile = bool(product["is_fragile"])
        partial_fragile = False
    else:
        # Fully fragile: glass bottles, ceramics, mirrors (not "glass scraper" / "glass limescale sponge")
        is_fragile = bool(re.search(r"(?:玻璃瓶|玻璃杯|玻璃罐|陶瓷|瓷器|水晶摆件|易碎品)", cleaned))
        # Tempered glass screen protectors have mild fragility (managed via rigid box)
        partial_fragile = (not is_fragile) and bool(re.search(r"(?:钢化膜|钢化玻璃)", cleaned))

    return {
        "has_liquid": has_liquid,
        "has_battery": has_battery,
        "is_fragile": is_fragile,
        "partial_fragile": partial_fragile,
    }


# ==============================================================================
# 1. Unit Economics & 6-Dimension Scoring Card (100 pts max)
# ==============================================================================

def calculate_unit_economics(
    price_vnd: float,
    unit_rmb: float,
    weight_g: float,
    fee_pct: float = 0.19,
    fx_vnd_per_rmb: float = FX_VND_PER_RMB,
    land_shipping_rmb_per_kg: float = LAND_SHIPPING_RMB_PER_KG,
    fixed_fee_vnd: float = FIXED_FEE_VND,
    pack_vnd: float = PACK_VND,
    affiliate_comm_pct: float = DEFAULT_AFFILIATE_COMM_PCT,
) -> dict[str, Any]:
    """Calculate exact Phase-4 Vietnam TikTok Shop unit economics & break-even ROI.

    Formulas (all VND unless noted):
        cogs_vnd            = unit_rmb * fx_vnd_per_rmb
        land_shipping_vnd   = (weight_g / 1000) * land_shipping_rmb_per_kg * fx_vnd_per_rmb
        landed_cost_vnd     = cogs_vnd + land_shipping_vnd + pack_vnd
        platform_fee_vnd    = price_vnd * fee_pct + fixed_fee_vnd
        affiliate_comm_vnd  = price_vnd * affiliate_comm_pct
        pre_ad_profit_vnd   = price_vnd - landed_cost_vnd - platform_fee_vnd
        break_even_roi      = price_vnd / pre_ad_profit_vnd  (self-ad GMV Max BE ROI; None if <= 0)
        net_profit_aff_vnd  = pre_ad_profit_vnd - affiliate_comm_vnd
        net_profit_aff_rmb  = net_profit_aff_vnd / fx_vnd_per_rmb
        break_even_roi_with_aff = price_vnd / net_profit_aff_vnd (None if <= 0)
    """
    price = float(price_vnd or 0.0)
    cost_rmb = float(unit_rmb or 0.0)
    wt = max(0.0, float(weight_g or 0.0))
    fee_rate = _norm_rate(fee_pct)
    aff_rate = _norm_rate(affiliate_comm_pct)

    cogs_vnd = cost_rmb * fx_vnd_per_rmb
    land_shipping_vnd = (wt / 1000.0) * land_shipping_rmb_per_kg * fx_vnd_per_rmb
    landed_cost_vnd = cogs_vnd + land_shipping_vnd + pack_vnd
    platform_fee_vnd = price * fee_rate + fixed_fee_vnd
    affiliate_comm_vnd = price * aff_rate

    pre_ad_profit_vnd = price - landed_cost_vnd - platform_fee_vnd
    net_profit_aff_vnd = pre_ad_profit_vnd - affiliate_comm_vnd
    net_profit_aff_rmb = net_profit_aff_vnd / fx_vnd_per_rmb if fx_vnd_per_rmb > 0 else 0.0

    pre_ad_margin_pct = (pre_ad_profit_vnd / price * 100.0) if price > 0 else 0.0
    net_margin_aff_pct = (net_profit_aff_vnd / price * 100.0) if price > 0 else 0.0

    be_roi = round(price / pre_ad_profit_vnd, 2) if (price > 0 and pre_ad_profit_vnd > 0) else None
    be_roi_aff = round(price / net_profit_aff_vnd, 2) if (price > 0 and net_profit_aff_vnd > 0) else None

    return {
        "price_vnd": round(price),
        "unit_rmb": round(cost_rmb, 2),
        "weight_g": round(wt, 1),
        "fx_vnd_per_rmb": fx_vnd_per_rmb,
        "land_shipping_rmb_per_kg": land_shipping_rmb_per_kg,
        "platform_fee_pct": round(fee_rate * 100.0, 2),
        "affiliate_comm_pct": round(aff_rate * 100.0, 2),
        "cogs_vnd": round(cogs_vnd),
        "land_shipping_vnd": round(land_shipping_vnd),
        "pack_vnd": round(pack_vnd),
        "landed_cost_vnd": round(landed_cost_vnd),
        "platform_fee_vnd": round(platform_fee_vnd),
        "affiliate_comm_vnd": round(affiliate_comm_vnd),
        "pre_ad_profit_vnd": round(pre_ad_profit_vnd),
        "pre_ad_margin_pct": round(pre_ad_margin_pct, 1),
        "break_even_roi": be_roi,
        "target_gmvmax_roi": round(be_roi * 1.15, 2) if be_roi is not None else None,
        "net_profit_aff15_vnd": round(net_profit_aff_vnd),
        "net_profit_aff15_rmb": round(net_profit_aff_rmb, 2),
        "net_margin_aff15_pct": round(net_margin_aff_pct, 1),
        "break_even_roi_with_aff15": be_roi_aff,
        "profitable": pre_ad_profit_vnd > 0 and net_profit_aff_vnd > 0,
    }


def score_demand(product: dict[str, Any]) -> dict[str, Any]:
    """Dimension 1: Demand (25 pts max) based on sales_28d & sales_total / GMV."""
    sales_28d = max(0, int(product.get("sales_28d") or 0))
    price_vnd = max(0.0, float(product.get("price_vnd") or 0.0))
    sales_total, gmv_vnd = extract_sales_total_and_gmv(product)
    est_gmv_28d_vnd = sales_28d * price_vnd

    # 28d velocity (0..15 pts)
    if sales_28d >= 10000:
        pts_28d = 15.0
    elif sales_28d >= 3000:
        pts_28d = 13.0
    elif sales_28d >= 1500:
        pts_28d = 11.0
    elif sales_28d >= 800:
        pts_28d = 9.0
    elif sales_28d >= 300:
        pts_28d = 6.0
    elif sales_28d >= 100:
        pts_28d = 3.0
    elif sales_28d > 0:
        pts_28d = 1.0
    else:
        pts_28d = 0.0

    # Cumulative depth / GMV proof (0..10 pts)
    if sales_total >= 50000 or gmv_vnd >= 2_000_000_000 or est_gmv_28d_vnd >= 500_000_000:
        pts_depth = 10.0
    elif sales_total >= 15000 or gmv_vnd >= 500_000_000 or est_gmv_28d_vnd >= 150_000_000:
        pts_depth = 8.0
    elif sales_total >= 5000 or gmv_vnd >= 150_000_000 or est_gmv_28d_vnd >= 60_000_000:
        pts_depth = 6.0
    elif sales_total >= 1500 or gmv_vnd >= 50_000_000 or est_gmv_28d_vnd >= 25_000_000:
        pts_depth = 4.0
    elif sales_total >= 300 or est_gmv_28d_vnd >= 8_000_000:
        pts_depth = 2.0
    elif sales_total > 0 or est_gmv_28d_vnd > 0:
        pts_depth = 1.0
    else:
        pts_depth = 0.0

    total = round(min(25.0, pts_28d + pts_depth), 1)
    return {
        "score": total,
        "max": 25.0,
        "sales_28d": sales_28d,
        "sales_total": sales_total,
        "gmv_vnd": round(gmv_vnd) if gmv_vnd > 0 else round(est_gmv_28d_vnd),
        "pts_28d": pts_28d,
        "pts_depth": pts_depth,
    }


def score_competition(product: dict[str, Any]) -> dict[str, Any]:
    """Dimension 2: Competition Opportunity (15 pts max).

    Rewards:
      - Cross-border slow-shipping competitors (0..5 pts)
      - Low benchmark commission < 12% (0..5 pts)
      - Moderate video saturation sweet spot (0..5 pts)
    """
    is_cb = bool(product.get("is_crossborder", True))
    bench_comm = float(product.get("bench_comm_pct") if product.get("bench_comm_pct") is not None else 10.0)
    video_count = max(0, int(product.get("video_count") or 0))

    # Cross-border slow shipping advantage (0..5 pts)
    pts_cb = 5.0 if is_cb else 1.5

    # Benchmark commission arbitrage (0..5 pts)
    if bench_comm <= 5.0:
        pts_comm = 5.0
    elif bench_comm <= 8.0:
        pts_comm = 4.0
    elif bench_comm < 12.0:
        pts_comm = 3.0
    elif bench_comm <= 15.0:
        pts_comm = 1.5
    else:
        pts_comm = 0.5

    # Moderate video saturation (0..5 pts)
    if 100 <= video_count <= 3000:
        pts_sat = 5.0
    elif (30 <= video_count < 100) or (3000 < video_count <= 8000):
        pts_sat = 3.5
    elif 8000 < video_count <= 15000:
        pts_sat = 2.5
    elif video_count > 15000:
        pts_sat = 2.0
    elif 0 < video_count < 30:
        pts_sat = 2.0
    else:
        pts_sat = 1.0

    total = round(min(15.0, pts_cb + pts_comm + pts_sat), 1)
    return {
        "score": total,
        "max": 15.0,
        "is_crossborder": is_cb,
        "bench_comm_pct": bench_comm,
        "video_count": video_count,
        "pts_crossborder": pts_cb,
        "pts_commission": pts_comm,
        "pts_saturation": pts_sat,
    }


def score_profit(product: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Dimension 3: Profit / Break-even ROI (25 pts max).

    Scores highest (25/25) when break_even_roi <= 1.85 (15 pts) AND net_profit_aff15_rmb >= 6.0 (10 pts).
    """
    fee_pct = product.get("fee_pct")
    if fee_pct is None:
        cat_slug = str(product.get("category_slug") or "")
        fee_pct = 0.215 if cat_slug in LOCAL_ONLY_215_SLUGS else 0.19
    econ = calculate_unit_economics(
        price_vnd=float(product.get("price_vnd") or 0.0),
        unit_rmb=float(product.get("unit_rmb") or 0.0),
        weight_g=float(product.get("weight_g") or 0.0),
        fee_pct=float(fee_pct),
        affiliate_comm_pct=float(product.get("affiliate_comm_pct") or DEFAULT_AFFILIATE_COMM_PCT),
    )

    be = econ["break_even_roi"]
    net_rmb = econ["net_profit_aff15_rmb"]

    # Break-even ROI band (0..15 pts)
    if be is None or be <= 0:
        pts_roi = 0.0
    elif be <= 1.85:
        pts_roi = 15.0
    elif be <= 2.05:
        pts_roi = 12.0
    elif be <= 2.30:
        pts_roi = 9.0
    elif be <= 2.60:
        pts_roi = 6.0
    elif be <= 3.00:
        pts_roi = 3.0
    else:
        pts_roi = 0.0

    # Net profit per order @ 15% affiliate comm (0..10 pts)
    if net_rmb >= 6.0:
        pts_net = 10.0
    elif net_rmb >= 4.5:
        pts_net = 8.0
    elif net_rmb >= 3.0:
        pts_net = 6.0
    elif net_rmb >= 1.5:
        pts_net = 3.0
    elif net_rmb > 0:
        pts_net = 1.0
    else:
        pts_net = 0.0

    total = round(min(25.0, pts_roi + pts_net), 1)
    return (
        {
            "score": total,
            "max": 25.0,
            "break_even_roi": be,
            "net_profit_aff15_rmb": net_rmb,
            "pts_roi": pts_roi,
            "pts_net_profit": pts_net,
        },
        econ,
    )


def score_logistics(product: dict[str, Any]) -> dict[str, Any]:
    """Dimension 4: Logistics Friendliness (15 pts max).

    Rewards:
      - Weight <= 180g (0..6 pts)
      - 0 liquid (0..3 pts)
      - 0 battery (0..3 pts)
      - Unbreakable (0..3 pts)
    """
    wt = max(0.0, float(product.get("weight_g") if product.get("weight_g") is not None else 120.0))
    flags = _detect_logistics_flags(product)

    if wt <= 60:
        pts_wt = 6.0
    elif wt <= 120:
        pts_wt = 5.5
    elif wt <= 180:
        pts_wt = 4.5
    elif wt <= 250:
        pts_wt = 2.5
    elif wt <= 400:
        pts_wt = 1.0
    else:
        pts_wt = 0.0

    pts_liq = 0.0 if flags["has_liquid"] else 3.0
    pts_bat = 0.0 if flags["has_battery"] else 3.0
    if flags["is_fragile"]:
        pts_frag = 0.0
    elif flags["partial_fragile"]:
        pts_frag = 1.5
    else:
        pts_frag = 3.0

    total = round(min(15.0, pts_wt + pts_liq + pts_bat + pts_frag), 1)
    return {
        "score": total,
        "max": 15.0,
        "weight_g": wt,
        "zero_liquid": not flags["has_liquid"],
        "zero_battery": not flags["has_battery"],
        "unbreakable": not flags["is_fragile"] and not flags["partial_fragile"],
        "pts_weight": pts_wt,
        "pts_liquid": pts_liq,
        "pts_battery": pts_bat,
        "pts_unbreakable": pts_frag,
    }


VISUAL_HOOK_KEYWORDS = (
    "对比", "Trước/Sau", "前后", "反差", "3秒", "2秒", "1秒", "瞬间", "秒",
    "实测", "实拍", "解压", "镜面", "防水", "承重", "防窥", "一擦", "一夹",
    "一刮", "一卷", "一梳", "一贴", "痛点", "变身", "高颅顶", "隐形", "不脏手",
)


def score_visual_hook(product: dict[str, Any]) -> dict[str, Any]:
    """Dimension 5: 3s Visual Hookability (10 pts max)."""
    videos = product.get("tiktok_videos") or []
    n_vids = len(videos)

    # Reference video count (0..3 pts)
    if n_vids >= 3:
        pts_refs = 3.0
    elif n_vids == 2:
        pts_refs = 2.5
    elif n_vids == 1:
        pts_refs = 1.5
    else:
        pts_refs = 0.5

    hook_text = " ".join(
        [str(product.get("name_zh") or ""), str(product.get("mold_rule") or "")]
        + [f"{v.get('label', '')} {v.get('hook', '')}" for v in videos if isinstance(v, dict)]
    )
    matched_cues = [kw for kw in VISUAL_HOOK_KEYWORDS if kw.lower() in hook_text.lower()]
    n_cues = len(matched_cues)

    # Visual contrast / instant demo cues (0..5 pts)
    if n_cues >= 5:
        pts_cues = 5.0
    elif n_cues >= 3:
        pts_cues = 4.0
    elif n_cues >= 2:
        pts_cues = 3.0
    elif n_cues == 1:
        pts_cues = 2.0
    else:
        pts_cues = 0.5

    # Viral / ROAS proof bonus (0..2 pts)
    roas = float(product.get("roas") or 0.0)
    has_viral_proof = bool(re.search(r"(?:\d+(?:\.\d+)?万播|ROAS\s*[2-9]|爆\s*[\d,]+单|高转化)", hook_text, re.IGNORECASE))
    if roas >= 3.0:
        pts_viral = 2.0
    elif roas >= 2.0 or has_viral_proof:
        pts_viral = 1.5
    elif n_vids >= 2:
        pts_viral = 1.0
    else:
        pts_viral = 0.0

    total = round(min(10.0, pts_refs + pts_cues + pts_viral), 1)
    return {
        "score": total,
        "max": 10.0,
        "reference_video_count": n_vids,
        "matched_hook_cues": matched_cues[:8],
        "roas": roas,
        "pts_refs": pts_refs,
        "pts_cues": pts_cues,
        "pts_viral": pts_viral,
    }


def score_compliance(product: dict[str, Any]) -> dict[str, Any]:
    """Dimension 6: Category Compliance (10 pts max).

    Distinguishes:
      - jackcao-legal (家居用品 / 厨房 / 卫浴 / 收纳, 19% fee) -> 10 pts
      - Kim Cát local-only (19% non-home like 3C/car/pet/fitness) -> 6 pts
      - Kim Cát local-only (21.5% beauty/hair tools) -> 5 pts
      - Liquid / battery restricted items -> penalty down to 1-2 pts
    """
    cat_slug = str(product.get("category_slug") or "").strip().lower()
    fee_pct = _norm_rate(float(product.get("fee_pct") if product.get("fee_pct") is not None else 0.19))
    name_zh = str(product.get("name_zh") or "")
    mold = str(product.get("mold_rule") or "")
    fee_label = str(product.get("fee_label") or "")
    flags = _detect_logistics_flags(product)

    explicit_jc = product.get("jackcao_eligible")
    if explicit_jc is not None:
        jackcao_eligible = bool(explicit_jc)
    else:
        text_jc_hint = (
            ("jackcao合规" in name_zh.lower())
            or ("jackcao 100% 合规" in mold.lower())
            or ("家居用品" in mold)
            or ("家居" in fee_label and fee_pct <= 0.195)
        )
        if cat_slug in JACKCAO_LEGAL_SLUGS:
            jackcao_eligible = True
        elif cat_slug in LOCAL_ONLY_19_SLUGS:
            jackcao_eligible = False
        elif cat_slug in LOCAL_ONLY_215_SLUGS:
            jackcao_eligible = text_jc_hint and fee_pct <= 0.195
        else:
            jackcao_eligible = (fee_pct <= 0.195) and (
                text_jc_hint or bool(re.search(r"(?:厨房|卫浴|收纳|家居|清洁|地漏|香薰|保鲜|滤网|挂钩|刷)", name_zh))
            )

    if flags["has_liquid"] or flags["has_battery"]:
        jackcao_eligible = False
        pts = 2.0
        channel = "restricted_review_required"
        tier = "restricted_hazmat"
    elif jackcao_eligible:
        pts = 10.0
        channel = "jackcao_and_kimcat"
        tier = "jackcao_home_19pct"
    elif fee_pct <= 0.195:
        pts = 6.0
        channel = "kimcat_local_only"
        tier = "kimcat_local_19pct"
    else:
        pts = 5.0
        channel = "kimcat_local_only"
        tier = "kimcat_local_21_5pct"

    return {
        "score": pts,
        "max": 10.0,
        "jackcao_eligible": jackcao_eligible,
        "platform_fee_pct": round(fee_pct * 100.0, 2),
        "channel_eligibility": channel,
        "compliance_tier": tier,
    }


def score_product(product: dict[str, Any]) -> dict[str, Any]:
    """Run full 6-dimension scoring card (100 pts max) on a product record."""
    d_demand = score_demand(product)
    d_comp = score_competition(product)
    d_profit, econ = score_profit(product)
    d_logi = score_logistics(product)
    d_hook = score_visual_hook(product)
    d_compl = score_compliance(product)

    total_score = round(
        d_demand["score"]
        + d_comp["score"]
        + d_profit["score"]
        + d_logi["score"]
        + d_hook["score"]
        + d_compl["score"],
        1,
    )
    qualifies_threshold = total_score >= QUALIFY_SCORE_THRESHOLD
    qualifies_jackcao = qualifies_threshold and d_compl["jackcao_eligible"]

    if qualifies_jackcao:
        rec_track = "QUALIFIED_JACKCAO_TEST"
    elif qualifies_threshold:
        rec_track = "QUALIFIED_KIMCAT_LOCAL_ONLY"
    else:
        rec_track = "BELOW_THRESHOLD_HOLD"

    return {
        "total_score": total_score,
        "max_score": 100.0,
        "qualifies_threshold": qualifies_threshold,
        "qualifies_jackcao_test": qualifies_jackcao,
        "recommended_track": rec_track,
        "dimensions": {
            "demand": d_demand,
            "competition_opportunity": d_comp,
            "profit_breakeven_roi": d_profit,
            "logistics_friendliness": d_logi,
            "visual_hookability_3s": d_hook,
            "category_compliance": d_compl,
        },
        "economics": econ,
    }


# ==============================================================================
# 2. Multi-Source Product Pool Loader (Scout JSONs + Scratch + TOP6 Excel)
# ==============================================================================

def _parse_top6_excel(xlsx_path: Path = TOP6_XLSX_PATH) -> list[dict[str, Any]]:
    """Load TOP6 golden SKUs from Excel workbook if readable via openpyxl."""
    if not xlsx_path.exists():
        return []
    try:
        import openpyxl
        wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    except Exception:
        return []

    if "TOP6采购总表（含图+链接）" not in wb.sheetnames:
        return []
    ws1 = wb["TOP6采购总表（含图+链接）"]
    ws2 = wb["全部1688源头链接明细"] if "全部1688源头链接明细" in wb.sheetnames else None
    ws3 = wb["TikTok爆款参考视频库"] if "TikTok爆款参考视频库" in wb.sheetnames else None

    # Pre-index 1688 offers & videos by "#1".."#6"
    offers_by_tag: dict[str, list[dict[str, Any]]] = {}
    if ws2 is not None:
        for r in range(2, ws2.max_row + 1):
            label = str(ws2.cell(r, 1).value or "")
            m = re.match(r"(#\d+)", label.strip())
            if not m:
                continue
            url_c = ws2.cell(r, 7)
            u = url_c.hyperlink.target if url_c.hyperlink else str(url_c.value or "")
            offers_by_tag.setdefault(m.group(1), []).append({
                "status": "✅ 1688实链",
                "factory": str(ws2.cell(r, 3).value or "").strip(),
                "price_text": str(ws2.cell(r, 4).value or "").strip(),
                "moq_weight": str(ws2.cell(r, 5).value or "").strip(),
                "rep_sales": str(ws2.cell(r, 6).value or "").strip(),
                "url": u.strip(),
                "note": str(ws2.cell(r, 8).value or "").strip(),
            })

    vids_by_tag: dict[str, list[dict[str, Any]]] = {}
    if ws3 is not None:
        for r in range(2, ws3.max_row + 1):
            label = str(ws3.cell(r, 1).value or "")
            m = re.match(r"(#\d+)", label.strip())
            if not m:
                continue
            vc = ws3.cell(r, 3)
            vurl = vc.hyperlink.target if vc.hyperlink else str(vc.value or "")
            vids_by_tag.setdefault(m.group(1), []).append({
                "url": vurl.strip(),
                "label": str(ws3.cell(r, 4).value or "").strip(),
                "hook": str(ws3.cell(r, 5).value or "").strip(),
            })

    items: list[dict[str, Any]] = []
    for r in range(4, 10):
        tag = f"#{r - 3}"
        name_raw = str(ws1.cell(r, 3).value or "").replace("\n", " ").strip()
        if not name_raw:
            continue
        mold = str(ws1.cell(r, 4).value or "").strip()
        tt_c = ws1.cell(r, 7)
        tt_url = tt_c.hyperlink.target if tt_c.hyperlink else ""
        fm_c = ws1.cell(r, 8)
        fm_url = fm_c.hyperlink.target if fm_c.hyperlink else ""
        pid_m = re.search(r"/product/(\d+)", tt_url)
        pid = pid_m.group(1) if pid_m else f"top6_{r - 3}"

        price_sku_text = str(ws1.cell(r, 11).value or "").strip()
        first_price_m = re.search(r"(\d{2,3}[,\.]\d{3})\s*₫", price_sku_text)
        price_vnd = float(first_price_m.group(1).replace(",", "").replace(".", "")) if first_price_m else 49000.0

        unit_rmb = float(ws1.cell(r, 12).value or 0.0)
        weight_g = float(ws1.cell(r, 13).value or 0.0)
        # For multi-pack main price like TOP6#5 ("2盒 59,000₫" where C12=0.32/盒, C13=100g/盒), scale pack qty!
        first_line = price_sku_text.splitlines()[0] if price_sku_text else ""
        pack_m = re.match(r"^\s*(\d+)\s*(?:盒|块|套|把|个|包|条)", first_line)
        pack_qty = int(pack_m.group(1)) if pack_m else 1
        if pack_qty > 1 and ("盒" in first_line and ("/盒" in str(ws1.cell(r, 5).value or "") or "单盒" in mold)):
            unit_rmb = round(unit_rmb * pack_qty, 2)
            weight_g = round(weight_g * pack_qty, 1)

        fee_cell = str(ws1.cell(r, 18).value or "")
        fee_pct = 0.215 if "21.5" in fee_cell else 0.19
        if "3C" in fee_cell:
            cat_slug, cat_zh = "3c_passive_acc", "3C手机电脑无电池轻小配件"
        elif "美妆" in fee_cell:
            if "梳" in name_raw:
                cat_slug, cat_zh = "hair_styling_tools", "美发造型工具与头皮按摩梳饰"
            else:
                cat_slug, cat_zh = "beauty_tools", "美妆工具与护肤辅具(非液体)"
        else:
            cat_slug, cat_zh = "home_cleaning_daily", "家居用品与厨卫清洁"

        stats_text = str(ws1.cell(r, 20).value or "").strip()
        roas_m = re.search(r"ROAS\s*([\d\.]+)", stats_text, re.IGNORECASE)
        roas = float(roas_m.group(1)) if roas_m else 0.0
        s28_m = re.search(r"28天\s*([\d,\.]+)\s*(万)?单", stats_text)
        sales_28d = int(round(_parse_cn_number(s28_m.group(1), s28_m.group(2) or ""))) if s28_m else 0
        stot_m = re.search(r"累计\s*([\d,\.]+)\s*(万|亿)?单", stats_text)
        sales_total = int(round(_parse_cn_number(stot_m.group(1), stot_m.group(2) or ""))) if stot_m else sales_28d
        vid_m = re.search(r"([\d,]+)\s*视频", stats_text)
        video_count = int(vid_m.group(1).replace(",", "")) if vid_m else 0
        comm_m = re.search(r"对标\s*(\d+(?:\.\d+)?)%\s*佣金", price_sku_text + " " + stats_text)
        bench_comm_pct = float(comm_m.group(1)) if comm_m else 8.0

        items.append({
            "pid": pid,
            "name_zh": f"[TOP6 {tag}] {name_raw}",
            "category_slug": cat_slug,
            "category_zh": cat_zh,
            "fee_pct": fee_pct,
            "fee_label": fee_cell.splitlines()[0] if fee_cell else "",
            "is_crossborder": True,
            "bench_comm_pct": bench_comm_pct,
            "price_vnd": price_vnd,
            "price_sku_text": price_sku_text,
            "unit_rmb": unit_rmb,
            "weight_g": weight_g,
            "sales_28d": sales_28d,
            "sales_total": sales_total,
            "video_count": video_count,
            "roas": roas,
            "mold_rule": mold,
            "stats_text": stats_text,
            "shop_url": tt_url,
            "fastmoss_url": fm_url,
            "tiktok_videos": vids_by_tag.get(tag, []),
            "links_1688": offers_by_tag.get(tag, []),
            "source_file": xlsx_path.name,
            "source_type": "top6_excel",
        })
    return items


def _merge_product_records(existing: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    """Merge duplicate PID records, keeping richer fields (e.g. links_1688, tiktok_videos, roas)."""
    merged = dict(existing)
    for k, v in incoming.items():
        if k in ("source_file", "source_type"):
            continue
        cur = merged.get(k)
        if isinstance(v, list) and v and (not isinstance(cur, list) or len(v) > len(cur)):
            merged[k] = v
        elif (cur is None or cur == "" or cur == 0) and v not in (None, "", 0):
            merged[k] = v
    sources = list(dict.fromkeys((existing.get("sources") or [existing.get("source_file", "")]) + [incoming.get("source_file", "")]))
    merged["sources"] = [s for s in sources if s]
    return merged


def load_all_scout_products(
    scout_rounds_dir: Path = SCOUT_ROUNDS_DIR,
    scratch_dir: Path = SCRATCH_SCOUT_DIR,
    top6_xlsx: Path = TOP6_XLSX_PATH,
) -> list[dict[str, Any]]:
    """Auto-load & deduplicate by `pid` across config/scout_12h_rounds, scratch/hour_*.json, and TOP6 Excel."""
    by_pid: dict[str, dict[str, Any]] = {}

    def _ingest_json(fp: Path, source_type: str) -> None:
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            return
        cat_slug = data.get("category_slug", "")
        cat_zh = data.get("category_zh", "")
        default_fee = data.get("fee_pct", 0.19)
        default_fee_label = data.get("fee_label", "")
        hr = data.get("hour")
        for raw in data.get("products") or []:
            pid = str(raw.get("pid") or "").strip()
            if not pid:
                continue
            item = dict(raw)
            item["pid"] = pid
            item.setdefault("category_slug", cat_slug)
            item.setdefault("category_zh", cat_zh)
            item.setdefault("fee_pct", default_fee)
            item.setdefault("fee_label", default_fee_label)
            if hr is not None:
                item.setdefault("scout_hour", hr)
            item["source_file"] = fp.name
            item["source_type"] = source_type
            item["sources"] = [fp.name]
            if pid in by_pid:
                by_pid[pid] = _merge_product_records(by_pid[pid], item)
            else:
                by_pid[pid] = item

    # 1. Primary scout_12h_rounds/*.json
    if scout_rounds_dir.exists():
        for fp in sorted(scout_rounds_dir.glob("*.json")):
            _ingest_json(fp, "scout_12h_round")

    # 2. Scratch hour_*.json (picks up any additional rounds not yet copied, deduplicates overlaps)
    if scratch_dir.exists():
        for fp in sorted(scratch_dir.glob("hour_*.json")):
            _ingest_json(fp, "scratch_hour")

    # 3. TOP6 Excel workbook
    for item in _parse_top6_excel(top6_xlsx):
        pid = item["pid"]
        item["sources"] = [item["source_file"]]
        if pid in by_pid:
            by_pid[pid] = _merge_product_records(by_pid[pid], item)
        else:
            by_pid[pid] = item

    return list(by_pid.values())


# ==============================================================================
# 3. 5-Day Cross-Border Test Promotion Engine (jackcao CDP 9224 Read-Only)
# ==============================================================================

def evaluate_jackcao_test_decision(
    orders: int,
    atc_rate_pct: float,
    creator_shares: int,
    days_live: float,
) -> dict[str, Any]:
    """Pure state-machine evaluation for jackcao 5-day cross-border test funnel.

    Rules:
      - `orders >= 3 OR atc_rate_pct >= 3.0 OR creator_shares >= 2` -> `PROMOTE_TO_BINH_DUONG`
      - Else if `days_live >= 5` -> `RETIRE`
      - Else -> `TESTING (Day X/5)` where X = clamp(ceil(days_live), 1, 5)
    """
    orders_i = max(0, int(orders or 0))
    atc = max(0.0, float(atc_rate_pct or 0.0))
    shares = max(0, int(creator_shares or 0))
    dl = max(0.0, float(days_live or 0.0))

    triggers: list[str] = []
    if orders_i >= 3:
        triggers.append(f"orders={orders_i}>=3")
    if atc >= 3.0:
        triggers.append(f"atc_rate={atc:.2f}%>=3.0%")
    if shares >= 2:
        triggers.append(f"creator_shares={shares}>=2")

    if triggers:
        return {
            "status": "PROMOTE_TO_BINH_DUONG",
            "lifecycle_status": LIFECYCLE_PROMOTE_BINH_DUONG,
            "triggered_rules": triggers,
            "day_number": max(1, int(math.ceil(dl))) if dl > 0 else 1,
            "days_live": round(dl, 2),
            "next_action": "Lock 1688 bulk PO -> ship to Binh Duong warehouse -> list on Kim Cát Tâm Điện + WF3 outreach + GMV Max",
        }

    if dl >= 5.0:
        return {
            "status": "RETIRE",
            "lifecycle_status": LIFECYCLE_RETIRED,
            "triggered_rules": ["days_live>=5_without_signal"],
            "day_number": int(math.ceil(dl)),
            "days_live": round(dl, 2),
            "next_action": "Delist from jackcao test pool (zero inventory loss) and rotate next >=75-score candidate",
        }

    day_num = max(1, min(5, int(math.ceil(dl)))) if dl > 0 else 1
    return {
        "status": f"TESTING (Day {day_num}/5)",
        "lifecycle_status": LIFECYCLE_TESTING_JACKCAO,
        "triggered_rules": [],
        "day_number": day_num,
        "days_live": round(dl, 2),
        "next_action": f"Continue 5-day organic/open-collab observation (Day {day_num}/5; keep 15% open commission active)",
    }


def _parse_listing_launch_time(status_text: str, fallback_iso: str, now_vn: datetime) -> datetime:
    """Parse TikTok Seller status timestamp ('今日 15:48', '昨日 10:12', '2026/12/08 15:48', etc.)."""
    txt = status_text or ""
    m_today = re.search(r"今日\s*(\d{1,2}):(\d{2})", txt)
    if m_today:
        hh, mm = int(m_today.group(1)), int(m_today.group(2))
        dt = now_vn.replace(hour=hh, minute=mm, second=0, microsecond=0)
        return dt

    m_yest = re.search(r"昨日\s*(\d{1,2}):(\d{2})", txt)
    if m_yest:
        hh, mm = int(m_yest.group(1)), int(m_yest.group(2))
        return (now_vn - timedelta(days=1)).replace(hour=hh, minute=mm, second=0, microsecond=0)

    m_iso = re.search(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})(?:\s+(\d{1,2}):(\d{2}))?", txt)
    if m_iso:
        y, mo, d = int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))
        hh = int(m_iso.group(4) or 0)
        mm = int(m_iso.group(5) or 0)
        return datetime(y, mo, d, hh, mm, tzinfo=VN_TZ)

    try:
        parsed = datetime.fromisoformat(fallback_iso)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=VN_TZ)
    except Exception:
        return now_vn


def _parse_int_from_text(text: str) -> int:
    if not text:
        return 0
    m = re.search(r"(\d[\d,]*)", text)
    return int(m.group(1).replace(",", "")) if m else 0


def _parse_perf_metrics(perf_text: str) -> tuple[int, float]:
    """Extract (orders, atc_rate_pct) from Product Manage '表现' cell text if present."""
    if not perf_text or perf_text.strip().startswith("--"):
        return 0, 0.0
    orders = 0
    atc_pct = 0.0
    m_ord = re.search(r"(?:订单|销量|已售|orders?|sold)\s*[:：]?\s*(\d[\d,]*)", perf_text, re.IGNORECASE)
    if m_ord:
        orders = int(m_ord.group(1).replace(",", ""))
    m_atc = re.search(r"(?:加购率|ATC|add[- ]?to[- ]?cart)\s*[:：]?\s*(\d+(?:\.\d+)?)\s*%", perf_text, re.IGNORECASE)
    if m_atc:
        atc_pct = float(m_atc.group(1))
    return orders, atc_pct


def _sniff_xhr_metrics(payload: Any, target_ids: set[str], sink: dict[str, dict[str, Any]]) -> None:
    """Recursively inspect passive read-only TikTok JSON responses for Wave-1 SKU metrics."""
    if isinstance(payload, dict):
        # Check if this dict represents one of our products
        pid_val = None
        for key in ("product_id", "id", "productId", "item_id"):
            val = payload.get(key)
            if val is not None and str(val) in target_ids:
                pid_val = str(val)
                break
        if pid_val:
            entry = sink.setdefault(pid_val, {})
            for k in ("sold_count", "sales", "order_count", "orders", "total_sales"):
                if payload.get(k) is not None:
                    try:
                        entry["orders"] = max(int(entry.get("orders") or 0), int(payload[k]))
                    except Exception:
                        pass
            for k in ("atc_rate", "add_to_cart_rate"):
                if payload.get(k) is not None:
                    try:
                        v = float(payload[k])
                        entry["atc_rate_pct"] = v * 100.0 if 0 < v <= 1.0 else v
                    except Exception:
                        pass
            for k in ("creator_count", "shared_creator_count", "affiliate_creator_count"):
                if payload.get(k) is not None:
                    try:
                        entry["creator_shares"] = max(int(entry.get("creator_shares") or 0), int(payload[k]))
                    except Exception:
                        pass
        for v in payload.values():
            if isinstance(v, (dict, list)):
                _sniff_xhr_metrics(v, target_ids, sink)
    elif isinstance(payload, list):
        for item in payload[:120]:
            if isinstance(item, (dict, list)):
                _sniff_xhr_metrics(item, target_ids, sink)


def _goto_with_retry(page, url: str, target_ids: list[str], wait_rounds: int = 12) -> bool:
    """Navigate safely on a read-only tab with 1 retry; returns True if any target ID renders."""
    for attempt in range(2):
        try:
            page.goto(url, wait_until="commit", timeout=35000)
        except Exception:
            if attempt == 1:
                raise
            page.wait_for_timeout(1500)
            continue
        for _ in range(wait_rounds):
            page.wait_for_timeout(1200)
            try:
                matched = page.evaluate(
                    """(ids) => {
                        const txt = document.body ? (document.body.innerText || '') : '';
                        return ids.filter(id => txt.includes(id)).length;
                    }""",
                    target_ids,
                )
                if matched >= 1:
                    page.wait_for_timeout(1500)
                    return True
            except Exception:
                pass
    return False


def _scrape_rows_scrolling(page, target_ids: list[str]) -> dict[str, dict[str, Any]]:
    """Scroll down a table page read-only and capture all matching rows."""
    rows: dict[str, dict[str, Any]] = {}
    for y in (0, 600, 1400, 2200):
        page.evaluate(f"window.scrollTo(0, {y})")
        page.wait_for_timeout(450)
        batch = page.evaluate(
            """(ids) => {
                const out = {};
                for (const tr of document.querySelectorAll('tr, [role="row"]')) {
                    const txt = tr.innerText || '';
                    const pid = ids.find(id => txt.includes(id));
                    if (pid) {
                        const cells = Array.from(tr.querySelectorAll('td, [role="cell"]'))
                            .map(c => (c.innerText || '').trim());
                        out[pid] = {cells: cells, raw: txt.slice(0, 500)};
                    }
                }
                return out;
            }""",
            target_ids,
        )
        rows.update(batch)
    return rows


def _fetch_jackcao_live_via_cdp(
    wave1_skus: list[dict[str, Any]],
    port: int = JACKCAO_CDP_PORT,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """STRICTLY READ-ONLY CDP 9224 inspection using a NEW tab closed in `finally`."""
    from cdp_lock import acquire_cdp_lock, cdp_is_up, install_bytedance_blocker
    from playwright.sync_api import sync_playwright

    if not cdp_is_up(port, timeout=2.5):
        raise ConnectionError(f"CDP port {port} is offline")

    target_ids = [s["pid"] for s in wave1_skus]
    xhr_metrics: dict[str, dict[str, Any]] = {}
    manage_rows: dict[str, dict[str, Any]] = {}
    collab_rows: dict[str, dict[str, Any]] = {}

    with acquire_cdp_lock("wf15_jackcao_funnel", wait_timeout_s=60, port=port):
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=8000)
            ctx = browser.contexts[0]
            page = ctx.new_page()
            install_bytedance_blocker(page)
            try:
                # 1. Product Manage (read-only, new tab)
                _goto_with_retry(page, JACKCAO_MANAGE_URL, target_ids, wait_rounds=12)
                manage_rows = _scrape_rows_scrolling(page, target_ids)

                # 2. Open Collaboration (read-only, same temporary tab)
                _goto_with_retry(page, JACKCAO_OPEN_COLLAB_URL, target_ids, wait_rounds=15)
                collab_rows = _scrape_rows_scrolling(page, target_ids)
            finally:
                try:
                    page.close()
                except Exception:
                    pass

    return manage_rows, collab_rows, xhr_metrics


def evaluate_jackcao_tests(
    use_cdp: bool = True,
    output_path: Path = OUTPUT_FUNNEL_PATH,
    now: datetime | None = None,
    wave1_skus: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Evaluate 5-day cross-border test funnel on jackcao (CDP 9224 read-only with offline fallback)."""
    now_vn = (now.astimezone(VN_TZ) if (now and now.tzinfo) else (now.replace(tzinfo=VN_TZ) if now else datetime.now(VN_TZ)))
    skus = wave1_skus if wave1_skus is not None else JACKCAO_WAVE1_SKUS

    # Load previous funnel cache (preserves earliest launched_at and provides offline fallback metrics)
    prev_by_pid: dict[str, dict[str, Any]] = {}
    if output_path.exists():
        try:
            prev_data = json.loads(output_path.read_text(encoding="utf-8"))
            for row in prev_data.get("skus") or []:
                if row.get("pid"):
                    prev_by_pid[str(row["pid"])] = row
        except Exception:
            pass

    mode = "live_cdp_9224"
    cdp_error: str | None = None
    manage_rows: dict[str, dict[str, Any]] = {}
    collab_rows: dict[str, dict[str, Any]] = {}
    xhr_metrics: dict[str, dict[str, Any]] = {}

    if use_cdp:
        try:
            manage_rows, collab_rows, xhr_metrics = _fetch_jackcao_live_via_cdp(skus)
            if not manage_rows and not collab_rows:
                mode = "offline_fallback"
                cdp_error = "CDP 9224 reachable but no Wave-1 rows returned (login or page timeout)"
        except Exception as exc:
            mode = "offline_fallback"
            cdp_error = str(exc)
    else:
        mode = "offline_fallback"
        cdp_error = "Offline mode requested (--offline)"

    results: list[dict[str, Any]] = []
    for sku in skus:
        pid = sku["pid"]
        prev = prev_by_pid.get(pid, {})
        m_row = manage_rows.get(pid, {})
        c_row = collab_rows.get(pid, {})
        x_row = xhr_metrics.get(pid, {})

        m_cells = m_row.get("cells") or []
        c_cells = c_row.get("cells") or []

        # Product Manage columns: ['', '', '商品', '表现', '状态', '库存', '零售价', '操作']
        title_vi = ""
        perf_text = ""
        status_text = ""
        stock_val = prev.get("stock", 0)
        price_text = prev.get("price_text", "")
        if len(m_cells) >= 7:
            title_vi = m_cells[2].splitlines()[0].strip() if m_cells[2] else ""
            perf_text = m_cells[3]
            status_text = m_cells[4]
            stock_val = _parse_int_from_text(m_cells[5])
            price_text = m_cells[6]
        elif prev:
            title_vi = prev.get("title_vi", "")
            status_text = prev.get("raw_status", "offline_cached")

        listing_status = "LIVE" if ("在售" in status_text or "Active" in status_text or "LIVE" in status_text) else (
            prev.get("listing_status", "UNKNOWN") if mode == "offline_fallback" else (status_text.splitlines()[0] if status_text else "NOT_FOUND")
        )

        # Open Collab columns:
        # ['', '商品信息', '库存量', '标准佣金', '店铺广告佣金', '直播拍卖佣金', '买返样品', '免费样品', 'GMV Max', '分享的达人', '为店铺广告而授权的视频数', '操作']
        commission_pct = prev.get("open_commission_pct", 15.0)
        creator_shares = int(prev.get("creator_shares", 0))
        authorized_videos = int(prev.get("authorized_videos", 0))
        if len(c_cells) >= 11:
            cm = re.search(r"(\d+(?:\.\d+)?)%", c_cells[3])
            if cm:
                commission_pct = float(cm.group(1))
            creator_shares = _parse_int_from_text(c_cells[9])
            authorized_videos = _parse_int_from_text(c_cells[10])
            if not title_vi and c_cells[1]:
                title_vi = c_cells[1].splitlines()[0].strip()

        # Orders & ATC rate (DOM + passive XHR + fallback)
        dom_orders, dom_atc = _parse_perf_metrics(perf_text)
        orders = max(dom_orders, int(x_row.get("orders") or 0), int(prev.get("orders") or 0) if mode == "offline_fallback" else 0)
        atc_rate_pct = max(dom_atc, float(x_row.get("atc_rate_pct") or 0.0), float(prev.get("atc_rate_pct") or 0.0) if mode == "offline_fallback" else 0.0)
        if x_row.get("creator_shares") is not None:
            creator_shares = max(creator_shares, int(x_row["creator_shares"]))

        # Launch timestamp & elapsed days_live
        launch_dt = _parse_listing_launch_time(
            status_text,
            prev.get("launched_at") or sku["default_launched_at"],
            now_vn,
        )
        # Preserve earliest recorded launch time across days
        if prev.get("launched_at"):
            try:
                prev_dt = datetime.fromisoformat(prev["launched_at"])
                if prev_dt.tzinfo is None:
                    prev_dt = prev_dt.replace(tzinfo=VN_TZ)
                if prev_dt < launch_dt:
                    launch_dt = prev_dt
            except Exception:
                pass

        elapsed_days = max(0.0, (now_vn - launch_dt).total_seconds() / 86400.0)
        # If listed today (< 1 day elapsed), elapsed_days in (0, 1) -> evaluate_jackcao_test_decision renders Day 1/5
        decision = evaluate_jackcao_test_decision(
            orders=orders,
            atc_rate_pct=atc_rate_pct,
            creator_shares=creator_shares,
            days_live=elapsed_days,
        )

        results.append({
            "pid": pid,
            "name_zh": sku["name_zh"],
            "title_vi": title_vi,
            "benchmark_pid": sku.get("benchmark_pid"),
            "listing_status": listing_status,
            "raw_status": status_text.replace("\n", " | "),
            "price_text": price_text,
            "stock": stock_val,
            "open_commission_pct": commission_pct,
            "orders": orders,
            "atc_rate_pct": round(atc_rate_pct, 2),
            "creator_shares": creator_shares,
            "authorized_videos": authorized_videos,
            "launched_at": launch_dt.isoformat(timespec="seconds"),
            "days_live": decision["days_live"],
            "day_number": decision["day_number"],
            "decision": decision["status"],
            "lifecycle_status": decision["lifecycle_status"],
            "triggered_rules": decision["triggered_rules"],
            "next_action": decision["next_action"],
            "seen_in_manage": pid in manage_rows,
            "seen_in_open_collab": pid in collab_rows,
        })

    summary = {
        "total_wave1_skus": len(results),
        "live_count": sum(1 for r in results if r["listing_status"] == "LIVE"),
        "promote_count": sum(1 for r in results if r["decision"] == "PROMOTE_TO_BINH_DUONG"),
        "testing_count": sum(1 for r in results if r["decision"].startswith("TESTING")),
        "retire_count": sum(1 for r in results if r["decision"] == "RETIRE"),
    }
    report = {
        "generated_at": now_vn.isoformat(timespec="seconds"),
        "shop": "jackcao",
        "shop_id": JACKCAO_SHOP_ID,
        "cdp_port": JACKCAO_CDP_PORT,
        "mode": mode,
        "cdp_error": cdp_error,
        "promotion_rule": "orders >= 3 OR atc_rate >= 3.0% OR creator_shares >= 2 -> PROMOTE_TO_BINH_DUONG; elif days_live >= 5 -> RETIRE; else TESTING (Day X/5)",
        "summary": summary,
        "skus": results,
    }
    _atomic_write_json(output_path, report)
    return report


# ==============================================================================
# 4. Lifecycle Tagging & Master Pipeline
# ==============================================================================

def _load_stocked_kimcat_pids(sku_costs_path: Path = SKU_COSTS_PATH) -> set[str]:
    pids: set[str] = set()
    if sku_costs_path.exists():
        try:
            data = json.loads(sku_costs_path.read_text(encoding="utf-8"))
            for s in data.get("skus") or []:
                if s.get("shop") == "Kim Cát" and s.get("product_id"):
                    pids.add(str(s["product_id"]))
        except Exception:
            pass
    return pids


def _load_supplier_index(suppliers_path: Path = SUPPLIERS_DB_PATH) -> dict[str, dict[str, Any]]:
    idx: dict[str, dict[str, Any]] = {}
    if suppliers_path.exists():
        try:
            data = json.loads(suppliers_path.read_text(encoding="utf-8"))
            for s in data.get("suppliers") or []:
                bpid = str(s.get("benchmark_pid") or "").strip()
                if bpid:
                    idx[bpid] = s
        except Exception:
            pass
    return idx


def resolve_lifecycle_status(
    pid: str,
    funnel_by_benchmark: dict[str, dict[str, Any]],
    stocked_kimcat_pids: set[str],
    retired_pids: set[str] = KNOWN_RETIRED_PIDS,
) -> tuple[str, str | None]:
    """Resolve canonical lifecycle status and optional linked jackcao test PID."""
    if pid in stocked_kimcat_pids:
        return LIFECYCLE_STOCKED_KIMCAT, None
    if pid in funnel_by_benchmark:
        f = funnel_by_benchmark[pid]
        return f["lifecycle_status"], f["pid"]
    if pid in retired_pids:
        return LIFECYCLE_RETIRED, None
    return LIFECYCLE_CANDIDATE, None


def build_scored_product_pool(
    funnel_report: dict[str, Any] | None = None,
    output_path: Path = OUTPUT_SCORED_PATH,
    scout_rounds_dir: Path = SCOUT_ROUNDS_DIR,
    scratch_dir: Path = SCRATCH_SCOUT_DIR,
    top6_xlsx: Path = TOP6_XLSX_PATH,
) -> dict[str, Any]:
    """Load all scout sources, score all unique products, tag lifecycle, rank, and write JSON."""
    raw_products = load_all_scout_products(scout_rounds_dir, scratch_dir, top6_xlsx)
    stocked_pids = _load_stocked_kimcat_pids()
    supplier_idx = _load_supplier_index()

    funnel_by_benchmark: dict[str, dict[str, Any]] = {}
    if funnel_report:
        for row in funnel_report.get("skus") or []:
            bpid = row.get("benchmark_pid")
            if bpid:
                funnel_by_benchmark[str(bpid)] = row
            funnel_by_benchmark[str(row["pid"])] = row

    scored_rows: list[dict[str, Any]] = []
    for prod in raw_products:
        pid = prod["pid"]
        card = score_product(prod)
        lifecycle, jackcao_pid = resolve_lifecycle_status(pid, funnel_by_benchmark, stocked_pids)
        sup = supplier_idx.get(pid, {})

        scored_rows.append({
            "rank": 0,
            "pid": pid,
            "name_zh": prod.get("name_zh", ""),
            "category_slug": prod.get("category_slug", ""),
            "category_zh": prod.get("category_zh", ""),
            "lifecycle_status": lifecycle,
            "jackcao_test_pid": jackcao_pid,
            "total_score": card["total_score"],
            "qualifies_threshold": card["qualifies_threshold"],
            "qualifies_jackcao_test": card["qualifies_jackcao_test"],
            "recommended_track": card["recommended_track"],
            "dimensions": card["dimensions"],
            "economics": card["economics"],
            "price_sku_text": prod.get("price_sku_text", ""),
            "mold_rule": prod.get("mold_rule", ""),
            "shop_url": prod.get("shop_url", ""),
            "fastmoss_url": prod.get("fastmoss_url", ""),
            "primary_1688_url": sup.get("primary_1688_url") or (
                prod["links_1688"][0]["url"] if prod.get("links_1688") else ""
            ),
            "supplier_verification": sup.get("verification_status") or (
                "verified_1688_offers" if prod.get("links_1688") else "search_link_ready"
            ),
            "sources": prod.get("sources") or [prod.get("source_file", "")],
        })

    scored_rows.sort(
        key=lambda r: (
            r["total_score"],
            r["dimensions"]["profit_breakeven_roi"]["score"],
            r["dimensions"]["demand"]["score"],
        ),
        reverse=True,
    )
    for idx, row in enumerate(scored_rows, start=1):
        row["rank"] = idx

    lifecycle_counts: dict[str, int] = {}
    for row in scored_rows:
        lc = row["lifecycle_status"]
        lifecycle_counts[lc] = lifecycle_counts.get(lc, 0) + 1

    payload = {
        "generated_at": datetime.now(VN_TZ).isoformat(timespec="seconds"),
        "scoring_model": {
            "max_score": 100,
            "jackcao_qualify_threshold": QUALIFY_SCORE_THRESHOLD,
            "weights": {
                "demand": 25,
                "competition_opportunity": 15,
                "profit_breakeven_roi": 25,
                "logistics_friendliness": 15,
                "visual_hookability_3s": 10,
                "category_compliance": 10,
            },
            "economics_assumptions": {
                "fx_vnd_per_rmb": FX_VND_PER_RMB,
                "land_shipping_rmb_per_kg": LAND_SHIPPING_RMB_PER_KG,
                "fixed_fee_vnd": FIXED_FEE_VND,
                "pack_vnd": PACK_VND,
                "affiliate_comm_pct": DEFAULT_AFFILIATE_COMM_PCT * 100,
            },
        },
        "summary": {
            "total_unique_skus": len(scored_rows),
            "qualified_ge_75": sum(1 for r in scored_rows if r["qualifies_threshold"]),
            "qualified_jackcao_test": sum(1 for r in scored_rows if r["qualifies_jackcao_test"]),
            "qualified_kimcat_local_only": sum(
                1 for r in scored_rows if r["recommended_track"] == "QUALIFIED_KIMCAT_LOCAL_ONLY"
            ),
            "lifecycle_counts": lifecycle_counts,
        },
        "products": scored_rows,
    }
    _atomic_write_json(output_path, payload)
    return payload


def run_all(use_cdp: bool = True, top_n: int = 10) -> tuple[dict[str, Any], dict[str, Any]]:
    funnel = evaluate_jackcao_tests(use_cdp=use_cdp)
    pool = build_scored_product_pool(funnel_report=funnel)

    print(f"=== WF15 PRODUCT SCORING CARD (Total={pool['summary']['total_unique_skus']} | >=75={pool['summary']['qualified_ge_75']} | jackcao_ok={pool['summary']['qualified_jackcao_test']}) ===")
    for p in pool["products"][:top_n]:
        d = p["dimensions"]
        ec = p["economics"]
        be_str = f"{ec['break_even_roi']:.2f}" if ec["break_even_roi"] is not None else "LOSS"
        print(
            f"  #{p['rank']:02d} [{p['total_score']:5.1f}] {p['name_zh'][:34]:<34} | "
            f"D:{d['demand']['score']:4.1f} C:{d['competition_opportunity']['score']:4.1f} "
            f"P:{d['profit_breakeven_roi']['score']:4.1f}(ROI {be_str}/¥{ec['net_profit_aff15_rmb']:4.2f}) "
            f"L:{d['logistics_friendliness']['score']:4.1f} H:{d['visual_hookability_3s']['score']:4.1f} "
            f"Cm:{d['category_compliance']['score']:4.1f} | {p['lifecycle_status']} | {p['recommended_track']}"
        )

    print(f"\n=== WF15 JACKCAO 5-DAY TEST FUNNEL (mode={funnel['mode']}) ===")
    for s in funnel["skus"]:
        print(
            f"  {s['pid']} | {s['name_zh'][:24]:<24} | {s['listing_status']:<5} | "
            f"comm={s['open_commission_pct']:.1f}% | orders={s['orders']} | atc={s['atc_rate_pct']:.1f}% | "
            f"shares={s['creator_shares']} | {s['decision']}"
        )

    print(f"\n-> {OUTPUT_SCORED_PATH}")
    print(f"-> {OUTPUT_FUNNEL_PATH}")
    return pool, funnel


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="WF15 Product Scoring Card & Jackcao 5-Day Test Funnel")
    ap.add_argument("--offline", action="store_true", help="Skip live CDP 9224 query and use offline fallback")
    ap.add_argument("--top", type=int, default=10, help="Number of top scored products to print")
    args = ap.parse_args()
    run_all(use_cdp=not args.offline, top_n=args.top)
