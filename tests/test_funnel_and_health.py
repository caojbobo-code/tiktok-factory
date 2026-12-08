"""Unit tests for WF14 (Affiliate Funnel, Sample Recommender, Shop Health Guard, Promo Calendar)
and WF14b (Vietnamese Customer Service FAQ Matcher).
"""
from __future__ import annotations

from datetime import date
import json
import math
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workflows"))

import wf14_affiliate_funnel_and_health as wf14  # noqa: E402
import wf14b_vn_customer_faq_helper as wf14b  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Parsing & Sample Approval Recommender Tests
# ---------------------------------------------------------------------------
def test_parse_vnd_and_percent():
    assert wf14.parse_vnd_amount("31.812.203₫") == 31_812_203
    assert wf14.parse_vnd_amount("2,5Tr ₫") == 2_500_000
    assert wf14.parse_vnd_amount("25,1K ₫") == 25_100
    assert wf14.parse_vnd_amount("未授权") is None
    assert wf14.parse_vnd_amount("-") is None
    assert wf14.parse_percent("100.00%") == 100.0
    assert wf14.parse_percent("3.60%") == 3.6
    assert wf14.parse_percent("--%") is None


def test_sample_recommender_rules():
    # Approve via score >= 70
    r1 = wf14.recommend_sample_request(
        {"handle": "koc_score70", "sample_score": 70, "fulfillment_pct": 100.0, "gmv_vnd": 0, "units": 5}
    )
    assert r1["recommendation"] == "approve"

    # Approve via GMV >= 5M₫ even if score < 70
    r2 = wf14.recommend_sample_request(
        {"handle": "koc_gmv5m", "sample_score": 62, "fulfillment_pct": 85.0, "gmv_vnd": 5_000_000, "units": 12}
    )
    assert r2["recommendation"] == "approve"

    # Approve via units >= 50 even if GMV unauthorized & score missing
    r3 = wf14.recommend_sample_request(
        {"handle": "me4con289", "sample_score": None, "fulfillment_pct": None, "gmv_vnd": None, "units": 50}
    )
    assert r3["recommendation"] == "approve"

    # Reject unproven (strictly below all 3 thresholds)
    r4 = wf14.recommend_sample_request(
        {"handle": "ebehaykh0k", "sample_score": 69, "fulfillment_pct": None, "gmv_vnd": 3_855_002, "units": 45}
    )
    assert r4["recommendation"] == "reject"
    assert "unproven" in r4["reason"]

    # Reject low fulfillment (< 50%) even if score/units look high
    r5 = wf14.recommend_sample_request(
        {"handle": "flaky_koc", "sample_score": 82, "fulfillment_pct": 33.3, "gmv_vnd": 12_000_000, "units": 300}
    )
    assert r5["recommendation"] == "reject"
    assert "low_fulfillment" in r5["reason"]


def test_parse_sample_request_dom():
    sample_dom = (
        "全部\n待审核\n5\n待发货\n0\n已发货\n93\n处理中\n153\n已完成\n已取消\n"
        "达人昵称\t样品分\t履约\t平均每个视频的播放量\t销量\t成交件数\n"
        "新\n.\nhuong.iu9\nHuong.iu\n家居用品\n1416, 女性 23%, 25-34\t86\t100.00%\t101\t31.812.203₫\t1497\t1 条申请\n"
        "新\n.\nshop.cuabiiii\nTrúc Nhi\n运动与户外\n3359, 男性 31%, 35-44\n明星达人\t78\t100.00%\t139\t未授权\t1682\t1 条申请\n"
        "新\n.\ndtcnhhu\nDang Cam Nhu\n母婴用品\n283, 女性 13%, 25-34\t-\t-\t218\t未授权\t9\t1 条申请\n"
    )
    tabs = wf14.parse_sample_tabs_from_text(sample_dom)
    assert tabs["待审核"] == 5
    assert tabs["待发货"] == 0
    assert tabs["已发货"] == 93
    assert tabs["处理中"] == 153

    rows = wf14.parse_pending_sample_requests_from_text(sample_dom)
    assert len(rows) == 3
    by_h = {r["handle"]: r for r in rows}
    assert by_h["huong.iu9"]["sample_score"] == 86
    assert by_h["huong.iu9"]["gmv_vnd"] == 31_812_203
    assert by_h["huong.iu9"]["recommendation"] == "approve"
    assert by_h["shop.cuabiiii"]["is_star_creator"] is True
    assert by_h["shop.cuabiiii"]["recommendation"] == "approve"
    assert by_h["dtcnhhu"]["recommendation"] == "reject"


# ---------------------------------------------------------------------------
# 2. 6-Stage Funnel Math & Creator Segmentation Tests
# ---------------------------------------------------------------------------
def test_funnel_math_and_segmentation():
    local = {
        "outreach_total_invited": 5000,
        "outreach_batch_count": 100,
        "wf6_replied": {
            "koc_a": {"tier": "A", "views": 600},
            "koc_b": {"tier": "B", "views": 80},
        },
        "wf6_nudged": {"koc_nudge": {"at": "2026-12-07"}},
        "vips": [{"creator": "VIP Star", "handle": "vip_star", "commission_pct": 18}],
        "wf6_state": {},
    }
    tabs = {"待审核": 5, "待发货": 10, "已发货": 90, "处理中": 150, "已完成": 50, "已取消": 60}
    aff_7d = {
        "gmv_7d_vnd": 2_475_380,
        "units_7d": 120,
        "est_commission_7d_vnd": 199_240,
        "refund_7d_vnd": 25_090,
        "unread_creator_chats": 2,
    }
    pending = [
        wf14.recommend_sample_request(
            {
                "handle": "mega_star",
                "sample_score": 92,
                "fulfillment_pct": 100.0,
                "gmv_vnd": 150_000_000,
                "units": 4000,
                "is_star_creator": True,
            }
        ),
        wf14.recommend_sample_request(
            {
                "handle": "solid_a",
                "sample_score": 78,
                "fulfillment_pct": 95.0,
                "gmv_vnd": 12_000_000,
                "units": 200,
            }
        ),
        wf14.recommend_sample_request(
            {
                "handle": "newbie_b",
                "sample_score": None,
                "fulfillment_pct": None,
                "gmv_vnd": None,
                "units": 5,
            }
        ),
    ]

    funnel = wf14.compute_affiliate_funnel(local, tabs, aff_7d, pending)
    st = funnel["stages"]
    cr = funnel["conversion_rates"]

    # Reply = 2 (replied) + 1 (vip) + 2 (unread chats) = 5
    assert st["outreach"] == 5000
    assert st["reply"] == 5
    # Approved = 10 + 90 + 150 + 50 = 300
    assert st["sample_approved"] == 300
    # Shipped/In-Progress cumulative = 90 + 150 + 50 = 290
    assert st["shipped_in_progress"] == 290
    assert st["completed"] == 50
    assert st["orders"] == 120

    assert math.isclose(cr["outreach_to_reply_pct"], 0.1, abs_tol=1e-6)
    assert math.isclose(cr["outreach_to_sample_approved_pct"], 6.0, abs_tol=1e-6)
    assert math.isclose(cr["sample_approved_to_shipped_in_progress_pct"], round(290 / 300 * 100, 2))
    assert math.isclose(cr["shipped_in_progress_to_completed_pct"], round(50 / 290 * 100, 2))
    assert math.isclose(cr["completed_to_orders_pct"], 240.0, abs_tol=1e-6)
    assert math.isclose(cr["orders_per_completed_sample"], 2.4, abs_tol=1e-6)

    segs = funnel["creator_segments"]
    s_handles = {c["handle"] for c in segs["S_tier"]["creators"]}
    a_handles = {c["handle"] for c in segs["A_tier"]["creators"]}
    b_handles = {c["handle"] for c in segs["B_tier"]["creators"]}
    assert {"vip_star", "mega_star"}.issubset(s_handles)
    assert {"koc_a", "koc_nudge", "solid_a"}.issubset(a_handles)
    assert {"koc_b", "newbie_b"}.issubset(b_handles)


def test_funnel_math_zero_denominators():
    local = {"outreach_total_invited": 0, "wf6_replied": {}, "wf6_nudged": {}, "vips": [], "wf6_state": {}}
    tabs = {"待审核": 0, "待发货": 0, "已发货": 0, "处理中": 0, "已完成": 0, "已取消": 0}
    aff_7d = {"units_7d": 0, "unread_creator_chats": 0}
    funnel = wf14.compute_affiliate_funnel(local, tabs, aff_7d, [])
    for k in (
        "outreach_to_reply_pct",
        "outreach_to_sample_approved_pct",
        "sample_approved_to_shipped_in_progress_pct",
        "shipped_in_progress_to_completed_pct",
        "completed_to_orders_pct",
        "orders_per_completed_sample",
    ):
        assert funnel["conversion_rates"][k] is None


# ---------------------------------------------------------------------------
# 3. Shop Health Alert Thresholds, Parsers & Promo Calendar Tests
# ---------------------------------------------------------------------------
def test_health_alerts_all_clear_and_boundaries():
    healthy = {
        "unshipped_next_day_or_20h_count": 0,
        "seller_fault_cancel_rate_pct": 2.0,  # exactly at threshold -> OK
        "bad_reviews_count": 0,
        "unread_buyer_messages": 0,
        "shop_rating": 4.3,  # exactly at floor -> OK
    }
    ev = wf14.evaluate_health_alerts(healthy)
    assert ev["overall_status"] == "ok"
    assert ev["alert_count"] == 0


def test_health_alerts_all_five_hard_triggers():
    bad = {
        "unshipped_next_day_or_20h_count": 2,
        "seller_fault_cancel_rate_pct": 3.60,
        "bad_reviews_count": 1,
        "unread_buyer_messages": 4,
        "shop_rating": 4.25,
    }
    ev = wf14.evaluate_health_alerts(bad)
    assert ev["overall_status"] == "critical"
    assert ev["alert_count"] == 5
    assert ev["critical_count"] == 1
    assert ev["high_count"] == 3
    assert ev["medium_count"] == 1

    by_code = {a["code"]: a["severity"] for a in ev["alerts"]}
    assert by_code == {
        "unshipped_next_day_or_20h": "high",
        "seller_fault_cancellation_rate": "critical",
        "bad_reviews": "high",
        "unread_buyer_messages": "medium",
        "shop_rating_low": "high",
    }


def test_parse_seller_home_and_orders_health():
    home_txt = (
        "待发货\n7\n待退货\n0\n差评\n0\n店铺健康\n良好\n"
        "3 项指标低于标准: 商家过错取消率 (3.60%), 以及其他 2 项。\n"
        "GMV\n16.056.680₫\n客户数\n138\nSKU 订单数\n142\n"
    )
    sh = wf14.parse_seller_home_health(home_txt)
    assert sh["to_ship_count"] == 7
    assert sh["pending_returns_count"] == 0
    assert sh["bad_reviews_count"] == 0
    assert sh["shop_health_status"] == "良好"
    assert math.isclose(sh["seller_fault_cancel_rate_pct"], 3.60)
    assert sh["shop_7d_gmv_vnd"] == 16_056_680

    orders_txt = (
        "24 小时内发货\n\n1\n\n备货超时\n\n0\n\n发货和物流问题\n\n2\n\n"
        "找到 2 个订单\n"
        "587661368038623130\n昨天 18:06:04\t1 件商品\t待发货\t次日达\t34.900₫\n"
        "587663302519129919\n26 分钟前\t1 件商品\t待发货\t标准运输\t13.000₫\n"
    )
    oh = wf14.parse_orders_health(orders_txt)
    assert oh["ship_within_24h_count"] == 1
    assert oh["prep_overdue_count"] == 0
    assert oh["logistics_issues_count"] == 2
    assert oh["next_day_order_rows"] == 1
    assert oh["unshipped_over_20h_count"] == 1
    assert oh["unshipped_next_day_or_20h_count"] >= 1


def test_promo_calendar_3week_countdowns():
    cal = wf14.build_promo_calendar(today=date(2026, 12, 8))
    by_id = {c["id"]: c for c in cal}
    assert set(by_id.keys()) == {"12.12_sale", "christmas_2026", "vn_tet_2027"}

    assert by_id["12.12_sale"]["days_until_event"] == 4
    assert by_id["12.12_sale"]["prep_start_date"] == "2026-11-21"
    assert by_id["12.12_sale"]["in_prep_window"] is True

    assert by_id["christmas_2026"]["days_until_event"] == 17
    assert by_id["christmas_2026"]["prep_start_date"] == "2026-12-04"
    assert by_id["christmas_2026"]["status"] == "prep_window_active"

    assert by_id["vn_tet_2027"]["event_date"] == "2027-02-06"
    assert by_id["vn_tet_2027"]["prep_start_date"] == "2027-01-16"
    assert by_id["vn_tet_2027"]["days_until_event"] == 60
    assert by_id["vn_tet_2027"]["days_until_prep_start"] == 39
    assert by_id["vn_tet_2027"]["status"] == "upcoming"


# ---------------------------------------------------------------------------
# 4. Vietnamese Customer Service FAQ Matcher Tests (WF14b)
# ---------------------------------------------------------------------------
def test_vn_faq_core_intents():
    # Shipping Bình Dương 5,000m² 24h
    r_ship = wf14b.match_faq("Shop oi kho o dau, ship ve Ha Noi may ngay?")
    assert r_ship["intent"] == "shipping_dispatch_time"
    assert r_ship["confidence"] >= 0.7
    assert r_ship["needs_human"] is False
    assert "Bình Dương" in r_ship["reply_vi"] and "24 giờ" in r_ship["reply_vi"]

    # Tracking / J&T / GHTK
    r_track = wf14b.match_faq("Cho minh hoi ma van don J&T don hang toi dau roi a?")
    assert r_track["intent"] == "tracking_carrier"
    assert r_track["needs_human"] is False
    assert "J&T" in r_track["reply_vi"] and "GHTK" in r_track["reply_vi"]

    # Combo & 59K-5K voucher
    r_vouch = wf14b.match_faq("Mua combo 3 mieng co ma giam gia voucher 59k khong shop?")
    assert r_vouch["intent"] == "voucher_combo_discount"
    assert r_vouch["needs_human"] is False
    assert "59.000₫" in r_vouch["reply_vi"] and "5.000₫" in r_vouch["reply_vi"]


def test_vn_faq_all_4_hero_and_6_jackcao_skus():
    cases = [
        ("Khăn rửa bát lưới bạc này có làm xước chảo chống dính không shop?", "sku_kc_dishcloth"),
        ("Dao tỉa lông mày 2 đầu có lưới bảo vệ cho người mới dùng không?", "sku_kc_eyebrow_razor"),
        ("Bọt biển rửa mặt oval có quai cầm gồm mấy màu vậy shop?", "sku_kc_face_sponge"),
        ("Giá đỡ laptop mini 7mm dán keo nano có chịu lực cho MacBook không?", "sku_kc_laptop_stand"),
        ("Miếng bọt biển kim cương tẩy cặn canxi vách kính dùng sao ạ?", "sku_jc_glass_sponge"),
        ("Lõi chống hôi thoát sàn van 1 chiều lắp vừa ống bao nhiêu mm?", "sku_jc_drain_core"),
        ("Sáp thơm phòng 70g mùi oải hương lavender dùng cho nhà vệ sinh được ko?", "sku_jc_aroma_balm"),
        ("Túi lọc rác bồn rửa bát lưới mịn có vừa giỏ lọc vuông không?", "sku_jc_sink_net"),
        ("Tấm phủ bọc thực phẩm 600 cái bọc vừa tô lớn với dưa hấu không?", "sku_jc_food_cover"),
        ("Bàn chải cọ khe hở lông cứng có chà sạch rãnh cửa sổ và ron gạch không?", "sku_jc_gap_brush"),
    ]
    for msg, expected_intent in cases:
        res = wf14b.match_faq(msg)
        assert res["intent"] == expected_intent, f"Expected {expected_intent} for '{msg}', got {res['intent']}"
        assert res["confidence"] >= 0.7
        assert res["needs_human"] is False
        assert len(res["reply_vi"]) > 50


def test_vn_faq_damaged_override_and_unknown_escalation():
    # Even when mentioning a SKU name, damaged/missing item MUST escalate to human!
    r_dmg = wf14b.match_faq("Shop ơi khăn rửa bát mình nhận bị rách và giao thiếu 5 miếng, đổi trả sao ạ?")
    assert r_dmg["intent"] == "damaged_wrong_item"
    assert r_dmg["needs_human"] is True
    assert "xin lỗi" in r_dmg["reply_vi"].lower()

    # Unknown message must escalate safely
    r_unk = wf14b.match_faq("xyz qwerty 987654321")
    assert r_unk["intent"] == "unknown_escalate"
    assert r_unk["confidence"] == 0.0
    assert r_unk["needs_human"] is True


def test_wf14_offline_end_to_end():
    with tempfile.TemporaryDirectory() as td:
        f_out = Path(td) / "affiliate_funnel_state.json"
        h_out = Path(td) / "shop_health_alerts.json"
        funnel, health = wf14.run_funnel_and_health(
            read_live=False,
            funnel_out_path=f_out,
            health_out_path=h_out,
            today=date(2026, 12, 8),
        )
        assert f_out.exists() and h_out.exists()
        assert funnel["mode"] == "offline"
        assert health["mode"] == "offline"
        assert len(health["promo_calendar"]) == 3
        # Validate JSON serialization round-trip
        loaded_f = json.loads(f_out.read_text(encoding="utf-8"))
        loaded_h = json.loads(h_out.read_text(encoding="utf-8"))
        assert "stages" in loaded_f and "conversion_rates" in loaded_f
        assert "health_guard" in loaded_h and "promo_calendar" in loaded_h


if __name__ == "__main__":
    tests = [
        test_parse_vnd_and_percent,
        test_sample_recommender_rules,
        test_parse_sample_request_dom,
        test_funnel_math_and_segmentation,
        test_funnel_math_zero_denominators,
        test_health_alerts_all_clear_and_boundaries,
        test_health_alerts_all_five_hard_triggers,
        test_parse_seller_home_and_orders_health,
        test_promo_calendar_3week_countdowns,
        test_vn_faq_core_intents,
        test_vn_faq_all_4_hero_and_6_jackcao_skus,
        test_vn_faq_damaged_override_and_unknown_escalation,
        test_wf14_offline_end_to_end,
    ]
    for fn in tests:
        fn()
        print(f"PASS: {fn.__name__}")
    print(f"ALL {len(tests)} TESTS PASSED!")
