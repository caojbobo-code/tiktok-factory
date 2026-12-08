#!/usr/bin/env python3
"""Unit tests for WF15 Product Scoring Card, Break-even ROI bands, 5-Day Test State Machine & Suppliers DB."""
from __future__ import annotations

import json
import math
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workflows"))

from wf15_product_scoring_and_funnel import (  # noqa: E402
    LIFECYCLE_CANDIDATE,
    LIFECYCLE_PROMOTE_BINH_DUONG,
    LIFECYCLE_RETIRED,
    LIFECYCLE_STOCKED_KIMCAT,
    LIFECYCLE_TESTING_JACKCAO,
    SUPPLIERS_DB_PATH,
    calculate_unit_economics,
    evaluate_jackcao_test_decision,
    evaluate_jackcao_tests,
    resolve_lifecycle_status,
    score_compliance,
    score_logistics,
    score_product,
    score_profit,
)


def test_unit_economics_exact_math():
    """Verify exact FX=3600, 18 RMB/kg land shipping, 19%/21.5% + 3,000₫ fixed + 1,200₫ pack, 15% affiliate."""
    # 19% home category example: 90,000 VND, 3.8 RMB, 95g
    ec = calculate_unit_economics(price_vnd=90000, unit_rmb=3.8, weight_g=95, fee_pct=0.19)
    # cogs = 3.8 * 3600 = 13,680
    # land_ship = 0.095 * 18 * 3600 = 6,156
    # pack = 1,200 -> landed = 21,036
    # plat = 90000 * 0.19 + 3000 = 20,100
    # pre_ad = 90000 - 21036 - 20100 = 48,864 -> BE ROI = 90000 / 48864 = 1.84
    # aff15 = 13,500 -> net_aff = 35,364 VND = 9.82 RMB
    assert ec["cogs_vnd"] == 13680
    assert ec["land_shipping_vnd"] == 6156
    assert ec["landed_cost_vnd"] == 21036
    assert ec["platform_fee_vnd"] == 20100
    assert ec["affiliate_comm_vnd"] == 13500
    assert ec["pre_ad_profit_vnd"] == 48864
    assert math.isclose(ec["break_even_roi"], 1.84, abs_tol=0.01)
    assert math.isclose(ec["net_profit_aff15_rmb"], 9.82, abs_tol=0.02)
    assert ec["profitable"] is True

    # 21.5% beauty category example: 69,000 VND, 3.2 RMB, 40g
    ec2 = calculate_unit_economics(price_vnd=69000, unit_rmb=3.2, weight_g=40, fee_pct=0.215)
    # cogs = 11,520; ship = 0.04 * 18 * 3600 = 2,592; pack = 1,200 -> landed = 15,312
    # plat = 69000 * 0.215 + 3000 = 17,835
    # pre_ad = 69000 - 15312 - 17835 = 35,853 -> BE ROI = 1.92
    # aff15 = 10,350 -> net_aff = 25,503 VND = 7.08 RMB
    assert ec2["landed_cost_vnd"] == 15312
    assert ec2["platform_fee_vnd"] == 17835
    assert math.isclose(ec2["break_even_roi"], 1.92, abs_tol=0.01)
    assert math.isclose(ec2["net_profit_aff15_rmb"], 7.08, abs_tol=0.02)


def test_breakeven_roi_scoring_bands():
    """Verify monotonic break-even ROI and net profit scoring bands (25 pts max)."""
    # Band 1: BE ROI <= 1.85 AND net >= 6 RMB -> 15 + 10 = 25 pts
    p_top, ec_top = score_profit({"price_vnd": 90000, "unit_rmb": 3.8, "weight_g": 95, "fee_pct": 0.19})
    assert ec_top["break_even_roi"] <= 1.85
    assert ec_top["net_profit_aff15_rmb"] >= 6.0
    assert p_top["pts_roi"] == 15.0
    assert p_top["pts_net_profit"] == 10.0
    assert p_top["score"] == 25.0

    # Band 2: BE ROI in (1.85, 2.05] (12 pts) AND net >= 6 RMB (10 pts) -> 22 pts
    p_b2, ec_b2 = score_profit({"price_vnd": 69000, "unit_rmb": 3.2, "weight_g": 40, "fee_pct": 0.215})
    assert 1.85 < ec_b2["break_even_roi"] <= 2.05
    assert p_b2["pts_roi"] == 12.0
    assert p_b2["pts_net_profit"] == 10.0
    assert p_b2["score"] == 22.0

    # Band 3: BE ROI in (2.05, 2.30] (9 pts) -> 50k, 2.6 RMB, 60g -> BE ROI 2.17
    p_b3, ec_b3 = score_profit({"price_vnd": 50000, "unit_rmb": 2.6, "weight_g": 60, "fee_pct": 0.19})
    assert 2.05 < ec_b3["break_even_roi"] <= 2.30, f"got {ec_b3['break_even_roi']}"
    assert p_b3["pts_roi"] == 9.0

    # Band 4: BE ROI in (2.30, 2.60] (6 pts) -> 50k, 3.3 RMB, 60g -> BE ROI 2.44
    p_b4, ec_b4 = score_profit({"price_vnd": 50000, "unit_rmb": 3.3, "weight_g": 60, "fee_pct": 0.19})
    assert 2.30 < ec_b4["break_even_roi"] <= 2.60, f"got {ec_b4['break_even_roi']}"
    assert p_b4["pts_roi"] == 6.0

    # Band 5: BE ROI in (2.60, 3.00] (3 pts) -> 50k, 4.0 RMB, 60g -> BE ROI 2.78
    p_b5, ec_b5 = score_profit({"price_vnd": 50000, "unit_rmb": 4.0, "weight_g": 60, "fee_pct": 0.19})
    assert 2.60 < ec_b5["break_even_roi"] <= 3.00, f"got {ec_b5['break_even_roi']}"
    assert p_b5["pts_roi"] == 3.0

    # Band 6a: BE ROI > 3.00 (0 ROI pts, low positive net profit) -> 50k, 5.0 RMB, 60g -> BE ROI 3.47
    p_b6, ec_b6 = score_profit({"price_vnd": 50000, "unit_rmb": 5.0, "weight_g": 60, "fee_pct": 0.19})
    assert ec_b6["break_even_roi"] > 3.00
    assert p_b6["pts_roi"] == 0.0

    # Band 6b: Loss-making -> BE ROI None, 0 pts total
    p_loss, ec_loss = score_profit({"price_vnd": 20000, "unit_rmb": 6.0, "weight_g": 200, "fee_pct": 0.19})
    assert ec_loss["break_even_roi"] is None
    assert p_loss["score"] == 0.0

    # Verify monotonicity across ROI bands
    assert p_top["pts_roi"] > p_b2["pts_roi"] > p_b3["pts_roi"] > p_b4["pts_roi"] > p_b5["pts_roi"] > p_b6["pts_roi"] == 0.0


def test_six_dimension_scoring_card_bounds_and_qualification():
    """Verify full 6-dim sum = 100 max, ideal hero scores 100, weak item fails threshold."""
    hero = {
        "pid": "hero_001",
        "name_zh": "金刚砂魔力擦家居清洁神器",
        "category_slug": "kitchen_gadgets",
        "fee_pct": 0.19,
        "price_vnd": 90000,
        "unit_rmb": 2.0,
        "weight_g": 40,
        "sales_28d": 15000,
        "sales_total": 80000,
        "is_crossborder": True,
        "bench_comm_pct": 5.0,
        "video_count": 800,
        "roas": 3.8,
        "mold_rule": "三层EVA海绵0液体0电池0破损，3秒对比镜面解压实测痛点",
        "tiktok_videos": [
            {"url": "u1", "label": "500万播 ROAS 3.5", "hook": "前后对比3秒一擦镜面"},
            {"url": "u2", "label": "高转化", "hook": "反差痛点解压实测"},
            {"url": "u3", "label": "爆单", "hook": "防水一擦即净"},
        ],
    }
    card = score_product(hero)
    dims = card["dimensions"]
    dim_sum = round(sum(d["score"] for d in dims.values()), 1)
    assert card["total_score"] == dim_sum
    assert dims["demand"]["score"] == 25.0
    assert dims["competition_opportunity"]["score"] == 15.0
    assert dims["profit_breakeven_roi"]["score"] == 25.0
    assert dims["logistics_friendliness"]["score"] == 15.0
    assert dims["visual_hookability_3s"]["score"] == 10.0
    assert dims["category_compliance"]["score"] == 10.0
    assert card["total_score"] == 100.0
    assert card["qualifies_threshold"] is True
    assert card["qualifies_jackcao_test"] is True
    assert card["recommended_track"] == "QUALIFIED_JACKCAO_TEST"

    # Weak / hazardous product
    bad = {
        "pid": "bad_001",
        "name_zh": "玻璃瓶装带锂电池喷雾清洁液",
        "category_slug": "beauty_tools",
        "fee_pct": 0.215,
        "price_vnd": 25000,
        "unit_rmb": 8.0,
        "weight_g": 450,
        "sales_28d": 0,
        "sales_total": 0,
        "is_crossborder": False,
        "bench_comm_pct": 20.0,
        "video_count": 0,
        "has_liquid": True,
        "has_battery": True,
        "is_fragile": True,
        "tiktok_videos": [],
    }
    bad_card = score_product(bad)
    assert bad_card["total_score"] < 20.0
    assert bad_card["qualifies_threshold"] is False
    assert bad_card["qualifies_jackcao_test"] is False
    assert bad_card["recommended_track"] == "BELOW_THRESHOLD_HOLD"


def test_category_compliance_and_logistics_negations():
    """Verify jackcao-legal 19% vs Kim Cát local-only (3C 19%, beauty 21.5%) & safe negation parsing."""
    c_home = score_compliance({"category_slug": "kitchen_gadgets", "fee_pct": 0.19, "name_zh": "水槽滤网"})
    assert c_home["jackcao_eligible"] is True
    assert c_home["score"] == 10.0
    assert c_home["channel_eligibility"] == "jackcao_and_kimcat"

    c_3c = score_compliance({"category_slug": "3c_passive_acc", "fee_pct": 0.19, "name_zh": "100W液态硅胶快充线(纯线材无电池)"})
    assert c_3c["jackcao_eligible"] is False
    assert c_3c["score"] == 6.0
    assert c_3c["channel_eligibility"] == "kimcat_local_only"

    c_beauty = score_compliance({"category_slug": "beauty_tools", "fee_pct": 0.215, "name_zh": "广角睫毛夹"})
    assert c_beauty["jackcao_eligible"] is False
    assert c_beauty["score"] == 5.0
    assert c_beauty["channel_eligibility"] == "kimcat_local_only"

    # Negation safety: "严禁买液体喷雾 / 0液体纯空瓶 / 纯线材无电池" should get full 15/15 logistics when <=60g
    l_safe = score_logistics({
        "name_zh": "浴室玻璃水垢魔力擦 严禁买液体喷雾 纯线材无电池",
        "mold_rule": "0液体纯空瓶发货，0电0液，耐压0破损",
        "weight_g": 45,
    })
    assert l_safe["zero_liquid"] is True
    assert l_safe["zero_battery"] is True
    assert l_safe["unbreakable"] is True
    assert l_safe["score"] == 15.0


def test_five_day_promote_retire_state_machine():
    """Verify exact 5-day jackcao promotion/retire/testing decision state machine."""
    # Trigger 1: orders >= 3 (even Day 1) -> PROMOTE_TO_BINH_DUONG
    r1 = evaluate_jackcao_test_decision(orders=3, atc_rate_pct=0.0, creator_shares=0, days_live=1)
    assert r1["status"] == "PROMOTE_TO_BINH_DUONG"
    assert r1["lifecycle_status"] == LIFECYCLE_PROMOTE_BINH_DUONG
    assert any("orders" in t for t in r1["triggered_rules"])

    # Trigger 2: atc_rate >= 3.0% -> PROMOTE_TO_BINH_DUONG
    r2 = evaluate_jackcao_test_decision(orders=0, atc_rate_pct=3.0, creator_shares=0, days_live=2)
    assert r2["status"] == "PROMOTE_TO_BINH_DUONG"
    assert any("atc_rate" in t for t in r2["triggered_rules"])

    # Trigger 3: creator_shares >= 2 -> PROMOTE_TO_BINH_DUONG
    r3 = evaluate_jackcao_test_decision(orders=0, atc_rate_pct=1.2, creator_shares=2, days_live=3)
    assert r3["status"] == "PROMOTE_TO_BINH_DUONG"
    assert any("creator_shares" in t for t in r3["triggered_rules"])

    # Promotion beats Retire on Day 5+ if trigger is met
    r4 = evaluate_jackcao_test_decision(orders=4, atc_rate_pct=0.5, creator_shares=0, days_live=5)
    assert r4["status"] == "PROMOTE_TO_BINH_DUONG"

    # Retire at days_live >= 5 when all triggers fall short
    r5 = evaluate_jackcao_test_decision(orders=2, atc_rate_pct=2.99, creator_shares=1, days_live=5)
    assert r5["status"] == "RETIRE"
    assert r5["lifecycle_status"] == LIFECYCLE_RETIRED

    # Testing states before Day 5
    r_d0 = evaluate_jackcao_test_decision(orders=0, atc_rate_pct=0.0, creator_shares=0, days_live=0.2)
    assert r_d0["status"] == "TESTING (Day 1/5)"
    assert r_d0["lifecycle_status"] == LIFECYCLE_TESTING_JACKCAO

    r_d3 = evaluate_jackcao_test_decision(orders=1, atc_rate_pct=1.5, creator_shares=1, days_live=3)
    assert r_d3["status"] == "TESTING (Day 3/5)"

    r_d4 = evaluate_jackcao_test_decision(orders=2, atc_rate_pct=2.9, creator_shares=1, days_live=4)
    assert r_d4["status"] == "TESTING (Day 4/5)"


def test_offline_fallback_and_lifecycle_statuses():
    """Verify offline funnel fallback writes valid JSON and lifecycle tagging supports all 5 states."""
    with tempfile.TemporaryDirectory() as td:
        tmp_out = Path(td) / "funnel_offline.json"
        rep = evaluate_jackcao_tests(use_cdp=False, output_path=tmp_out)
        assert rep["mode"] == "offline_fallback"
        assert len(rep["skus"]) == 6
        assert tmp_out.exists()

    funnel_map = {
        "p_test": {"pid": "jc1", "lifecycle_status": LIFECYCLE_TESTING_JACKCAO},
        "p_promo": {"pid": "jc2", "lifecycle_status": LIFECYCLE_PROMOTE_BINH_DUONG},
        "p_ret_f": {"pid": "jc3", "lifecycle_status": LIFECYCLE_RETIRED},
    }
    stocked = {"p_kimcat"}
    assert resolve_lifecycle_status("p_new", funnel_map, stocked)[0] == LIFECYCLE_CANDIDATE
    assert resolve_lifecycle_status("p_test", funnel_map, stocked)[0] == LIFECYCLE_TESTING_JACKCAO
    assert resolve_lifecycle_status("p_promo", funnel_map, stocked)[0] == LIFECYCLE_PROMOTE_BINH_DUONG
    assert resolve_lifecycle_status("p_kimcat", funnel_map, stocked)[0] == LIFECYCLE_STOCKED_KIMCAT
    assert resolve_lifecycle_status("p_ret_f", funnel_map, stocked)[0] == LIFECYCLE_RETIRED


def test_suppliers_db_and_tet_calendar():
    """Verify config/suppliers_db.json contains verified 1688 entries and 6-week Tết 2027 schedule."""
    assert SUPPLIERS_DB_PATH.exists()
    db = json.loads(SUPPLIERS_DB_PATH.read_text(encoding="utf-8"))
    assert len(db["suppliers"]) >= 30
    verified_urls = [
        o["url_1688"]
        for s in db["suppliers"]
        for o in s.get("offers_1688", [])
        if o.get("verified")
    ]
    assert len(verified_urls) >= 25
    assert all("detail.1688.com/offer/" in u for u in verified_urls)
    cal = db["seasonal_calendar"]
    assert cal["tet_day_1"] == "2027-02-06"
    assert len(cal["weekly_schedule_6w"]) == 6


if __name__ == "__main__":
    test_unit_economics_exact_math()
    test_breakeven_roi_scoring_bands()
    test_six_dimension_scoring_card_bounds_and_qualification()
    test_category_compliance_and_logistics_negations()
    test_five_day_promote_retire_state_machine()
    test_offline_fallback_and_lifecycle_statuses()
    test_suppliers_db_and_tet_calendar()
    print("ALL 7 TEST SUITES PASSED OK")
