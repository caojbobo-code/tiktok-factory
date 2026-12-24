#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
D店（跨境店 jackcao · shop_id=7494941859874899251）
1688采购 × 妙手ERP × 文华货代代发 (¥1.50/单) 精准定价与 GMV Max 投产 ROI 计算引擎
(`engine/d_shop_wenhua_pricing.py`).

Boss Directive (2026-12-24):
  "跨境店以后就叫D店 我也想把它拉起来做测品用 因为全部货要发到越南去测试成本太高
   我就想根据我的选品思路 以及运营方法 用文华那一套 1688进货 走妙手erp 文华货代包货 发出 投流
   文华那边的费用差不多一单要1.5rmb 定价和投流设置投产的时候得算上"
"""
from __future__ import annotations

import argparse
import json
import math
from typing import Any

FX_VND_PER_RMB = 3930.0
WENHUA_PACK_FEE_RMB = 1.50           # 老板实报：文华货代代收/验货/贴单/打包 ≈ ¥1.50/单
DEFAULT_DOMESTIC_SHIP_RMB = 0.50     # 1688 -> 文华仓单件均摊国内运费（小单测品）
DEFAULT_CB_BUFFER_RMB = 0.80         # 跨境单笔固定杂费/包材缓冲（约 3,000₫）
DEFAULT_PLATFORM_FEE_RATE = 0.22     # TikTok Shop VN 跨境佣金 + 交易费 + 跨境服务费/Voucher共担
DEFAULT_REFUND_LOSS_RATE = 0.03      # 跨境退货/拒收/汇损预留 3%


def calc_d_shop_economics(
    cogs_1688_rmb: float,
    sell_price_vnd: int,
    *,
    domestic_ship_rmb: float = DEFAULT_DOMESTIC_SHIP_RMB,
    wenhua_fee_rmb: float = WENHUA_PACK_FEE_RMB,
    cb_fixed_buffer_rmb: float = DEFAULT_CB_BUFFER_RMB,
    platform_fee_rate: float = DEFAULT_PLATFORM_FEE_RATE,
    refund_loss_rate: float = DEFAULT_REFUND_LOSS_RATE,
    ads_commission_rate: float = 0.0,  # 0.00 = 0%自产视频测品；0.07 = 7%广告佣金达人
    target_net_margin: float = 0.10,   # 测品期盈利安全垫 10%
) -> dict[str, Any]:
    """Compute exact D店 cross-border unit economics including mandatory ¥1.50 Wenhua pack fee."""
    sell_rmb = sell_price_vnd / FX_VND_PER_RMB
    hard_cost_rmb = float(cogs_1688_rmb) + float(domestic_ship_rmb) + float(wenhua_fee_rmb) + float(cb_fixed_buffer_rmb)
    var_rate = float(platform_fee_rate) + float(refund_loss_rate) + float(ads_commission_rate)
    net_rev_rmb = sell_rmb * (1.0 - var_rate)
    margin_before_ads_rmb = net_rev_rmb - hard_cost_rmb
    margin_pct = (margin_before_ads_rmb / sell_rmb) if sell_rmb > 0 else -1.0

    if margin_before_ads_rmb <= 0.05:
        be_roi = 99.9
        safe_roi = 99.9
        test_set_roi = 99.9
    else:
        be_roi = round(sell_rmb / margin_before_ads_rmb, 2)
        prof_margin = margin_before_ads_rmb - sell_rmb * target_net_margin
        safe_roi = round(sell_rmb / prof_margin, 2) if prof_margin > 0.05 else round(be_roi * 1.25, 2)
        # Recommended GMV Max initial test target ROI: slightly above break-even so test runs don't bleed!
        test_set_roi = round(max(1.90, be_roi * 1.08), 2)

    # 50% permanent slash-price anchor (round to clean x9,000₫ or x,000₫)
    strike_price_vnd = int(round((sell_price_vnd * 2) / 1000.0) * 1000)

    if be_roi <= 2.35 and sell_price_vnd >= 65_000:
        verdict = "GREEN_IDEAL_TEST"
    elif be_roi <= 2.85 and sell_price_vnd >= 55_000:
        verdict = "YELLOW_OK_USE_COMBO"
    else:
        verdict = "RED_TOO_LOW_RAISE_PRICE_OR_BUNDLE"

    return {
        "cogs_1688_rmb": round(cogs_1688_rmb, 2),
        "wenhua_fee_rmb": round(wenhua_fee_rmb, 2),
        "hard_cost_total_rmb": round(hard_cost_rmb, 2),
        "sell_price_vnd": int(sell_price_vnd),
        "strike_price_50off_vnd": strike_price_vnd,
        "sell_price_rmb": round(sell_rmb, 2),
        "var_deduct_pct": round(var_rate * 100.0, 1),
        "margin_before_ads_rmb": round(margin_before_ads_rmb, 2),
        "margin_before_ads_pct": round(margin_pct * 100.0, 1),
        "breakeven_roi": be_roi,
        "gmvmax_test_set_roi": test_set_roi,
        "profit10_roi": safe_roi,
        "verdict": verdict,
    }


def recommend_d_shop_price(
    cogs_1688_rmb: float,
    *,
    target_be_roi: float = 2.25,
    domestic_ship_rmb: float = DEFAULT_DOMESTIC_SHIP_RMB,
    wenhua_fee_rmb: float = WENHUA_PACK_FEE_RMB,
    cb_fixed_buffer_rmb: float = DEFAULT_CB_BUFFER_RMB,
    platform_fee_rate: float = DEFAULT_PLATFORM_FEE_RATE,
    refund_loss_rate: float = DEFAULT_REFUND_LOSS_RATE,
    ads_commission_rate: float = 0.0,
) -> dict[str, Any]:
    """Back-solve the minimum VND selling price needed on D店 (incl. ¥1.50 Wenhua fee) to hit `target_be_roi`."""
    hard_cost = float(cogs_1688_rmb) + float(domestic_ship_rmb) + float(wenhua_fee_rmb) + float(cb_fixed_buffer_rmb)
    var_rate = float(platform_fee_rate) + float(refund_loss_rate) + float(ads_commission_rate)
    denom = (1.0 - var_rate) - (1.0 / max(1.2, float(target_be_roi)))
    if denom <= 0.05:
        denom = 0.05
    min_sell_rmb = hard_cost / denom
    # Round up to crisp Vietnamese psychological pricing ending in 9,000₫ (e.g. 69,000₫, 79,000₫, 89,000₫)
    raw_vnd = min_sell_rmb * FX_VND_PER_RMB
    step10k = math.ceil((raw_vnd + 1000.0) / 10000.0) * 10000 - 1000
    rec_vnd = max(59_000, int(step10k))
    return calc_d_shop_economics(
        cogs_1688_rmb,
        rec_vnd,
        domestic_ship_rmb=domestic_ship_rmb,
        wenhua_fee_rmb=wenhua_fee_rmb,
        cb_fixed_buffer_rmb=cb_fixed_buffer_rmb,
        platform_fee_rate=platform_fee_rate,
        refund_loss_rate=refund_loss_rate,
        ads_commission_rate=ads_commission_rate,
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="D店 (jackcao) 文华货代 ¥1.50/单 跨境定价与 GMV Max ROI 计算器")
    ap.add_argument("--cogs", type=float, default=0.0, help="1688单件货本 (RMB)")
    ap.add_argument("--price-vnd", type=int, default=0, help="拟定折后售价 (VND); 留0则自动反推黄金定价")
    ap.add_argument("--ads-comm", type=float, default=0.0, help="达人广告佣金比例 (0=自产视频, 0.07=7%%达人)")
    ap.add_argument("--demo", action="store_true", help="输出常见 1688 货本档位定价与投产速查表")
    args = ap.parse_args()

    if args.demo or args.cogs <= 0:
        rows = []
        for cogs in (1.5, 2.5, 3.5, 5.0, 7.0, 10.0):
            r0 = recommend_d_shop_price(cogs, target_be_roi=2.25, ads_commission_rate=0.0)
            r7 = calc_d_shop_economics(cogs, r0["sell_price_vnd"], ads_commission_rate=0.07)
            rows.append({
                "cogs_1688": cogs,
                "hard_cost_incl_wenhua1.5": r0["hard_cost_total_rmb"],
                "rec_sell_vnd": r0["sell_price_vnd"],
                "strike_50off_vnd": r0["strike_price_50off_vnd"],
                "be_roi_0pct_own": r0["breakeven_roi"],
                "gmvmax_set_roi_0pct": r0["gmvmax_test_set_roi"],
                "be_roi_7pct_aff": r7["breakeven_roi"],
                "margin_rmb_0pct": r0["margin_before_ads_rmb"],
            })
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0

    if args.price_vnd > 0:
        res = calc_d_shop_economics(args.cogs, args.price_vnd, ads_commission_rate=args.ads_comm)
    else:
        res = recommend_d_shop_price(args.cogs, ads_commission_rate=args.ads_comm)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
