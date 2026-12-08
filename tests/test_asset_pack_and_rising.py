#!/usr/bin/env python3
"""Unit tests for WF16 4-Piece Asset Pack Studio & Surging Blackhorse Velocity Tracker."""
from __future__ import annotations

import json
import math
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workflows"))

import wf16_asset_pack_and_rising as wf16  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))


def test_character_cards_registry_and_auto_matching():
    """Verify config/character_cards.json schema and deterministic Home vs Beauty/3C auto-matching."""
    reg = wf16.load_character_cards(wf16.CHARACTER_CARDS_PATH)
    chars = reg["characters"]
    by_id = {c["id"]: c for c in chars}

    assert "vn_homemaker_lan" in by_id
    assert "vn_office_minh_anh" in by_id
    for cid in ("vn_homemaker_lan", "vn_office_minh_anh"):
        c = by_id[cid]
        assert c["name"]
        assert c["image_path"].endswith(".png")
        assert isinstance(c["best_for"], list) and len(c["best_for"]) >= 4
        assert len(c["prompt_anchor"]) >= 60

    # Category slug auto-matching
    for home_slug in ("home_cleaning_daily", "kitchen_gadgets", "bathroom_storage", "wardrobe_storage"):
        picked = wf16.select_character_card({"category_slug": home_slug, "name_zh": "测试品"}, "auto", reg)
        assert picked["id"] == "vn_homemaker_lan", f"Expected Lan for {home_slug}"

    for office_slug in ("beauty_tools", "hair_styling_tools", "3c_passive_acc", "desk_office_study"):
        picked = wf16.select_character_card({"category_slug": office_slug, "name_zh": "测试品"}, "auto", reg)
        assert picked["id"] == "vn_office_minh_anh", f"Expected Minh Anh for {office_slug}"

    # Keyword fallback when category_slug is blank
    kw_beauty = wf16.select_character_card({"category_slug": "", "name_zh": "广角无边框太阳花睫毛夹"}, "auto", reg)
    assert kw_beauty["id"] == "vn_office_minh_anh"

    kw_home = wf16.select_character_card({"category_slug": "", "name_zh": "浴室玻璃水垢魔力擦清洁神器"}, "auto", reg)
    assert kw_home["id"] == "vn_homemaker_lan"

    # Explicit override beats auto-match
    override = wf16.select_character_card({"category_slug": "home_cleaning_daily"}, "vn_office_minh_anh", reg)
    assert override["id"] == "vn_office_minh_anh"

    # Unknown char ID raises ValueError
    try:
        wf16.select_character_card({"category_slug": "home_cleaning_daily"}, "nonexistent_host", reg)
        assert False, "Expected ValueError for unknown character ID"
    except ValueError:
        pass


def test_velocity_delta_and_acceleration_math():
    """Verify Day-1 baseline accel_ratio / daily_velocity and Day-2+ delta_sales math."""
    # Day 1 baseline (no prior snapshot): sales_7d=644, sales_28d=701
    # daily_velocity = 644 / 7 = 92.0
    # accel_ratio = (644/7) / max(1, 701/28) = 92.0 / 25.0357 = 3.675
    m1 = wf16.compute_velocity_metrics(
        {"sales_28d": 701, "sales_7d": 644, "video_count": 1260, "price_vnd": 45000},
        prev_item=None,
        total_score=64.0,
    )
    assert m1["has_prior_snapshot"] is False
    assert m1["delta_sales"] == 0
    assert math.isclose(m1["daily_velocity"], 92.0, abs_tol=0.01)
    assert math.isclose(m1["accel_ratio"], 3.675, abs_tol=0.005)
    assert m1["is_blackhorse"] is True

    # Tiny sales_28d denominator safety floor: max(1, sales_28d / 28)
    m_tiny = wf16.compute_velocity_metrics(
        {"sales_28d": 10, "sales_7d": 14, "video_count": 80, "price_vnd": 35000},
        prev_item=None,
        total_score=55.0,
    )
    assert math.isclose(m_tiny["daily_velocity"], 2.0, abs_tol=0.01)
    assert math.isclose(m_tiny["accel_ratio"], 2.0, abs_tol=0.01)  # 2.0 / max(1.0, 0.357) = 2.0
    assert m_tiny["is_blackhorse"] is True

    # Day 2+ snapshot delta calculation
    prev = {"sales_28d": 1000, "sales_7d": 200, "video_count": 900, "price_vnd": 49000}
    cur = {"sales_28d": 1120, "sales_7d": 240, "video_count": 945, "price_vnd": 49000}
    m2 = wf16.compute_velocity_metrics(cur, prev_item=prev, total_score=74.0)
    assert m2["has_prior_snapshot"] is True
    assert m2["delta_sales"] == 120
    assert m2["delta_sales_28d"] == 120
    assert m2["delta_sales_7d"] == 40
    assert m2["delta_video_count"] == 45
    # accel_ratio = (240/7) / (1120/28) = 34.2857 / 40.0 = 0.857 (< 1.25),
    # BUT delta_sales=120 >= 50 AND video_count=945 <= 2500 -> blackhorse!
    assert m2["accel_ratio"] < 1.25
    assert m2["is_blackhorse"] is True


def test_blackhorse_filter_rules_all_branches():
    """Verify (accel >= 1.25 OR delta >= 50) AND (video_count <= 2500 OR score >= 78)."""
    # Branch 1: accel >= 1.25, video_count <= 2500, score < 78 -> True
    b1 = wf16.compute_velocity_metrics(
        {"sales_28d": 400, "sales_7d": 140, "video_count": 1500, "price_vnd": 40000},
        prev_item=None,
        total_score=60.0,
    )
    assert b1["accel_ratio"] >= 1.25
    assert b1["is_blackhorse"] is True

    # Branch 2: accel >= 1.25, video_count > 2500, score >= 78 -> True
    b2 = wf16.compute_velocity_metrics(
        {"sales_28d": 400, "sales_7d": 140, "video_count": 8000, "price_vnd": 40000},
        prev_item=None,
        total_score=82.0,
    )
    assert b2["is_blackhorse"] is True

    # Branch 3: accel >= 1.25, video_count > 2500, score < 78 -> False (saturated low-score)
    b3 = wf16.compute_velocity_metrics(
        {"sales_28d": 400, "sales_7d": 140, "video_count": 4200, "price_vnd": 40000},
        prev_item=None,
        total_score=72.0,
    )
    assert b3["accel_ratio"] >= 1.25
    assert b3["is_blackhorse"] is False

    # Branch 4: accel < 1.25 AND delta < 50 -> False even with low competition & high score
    b4 = wf16.compute_velocity_metrics(
        {"sales_28d": 2000, "sales_7d": 500, "video_count": 300, "price_vnd": 59000},
        prev_item={"sales_28d": 1970, "sales_7d": 490, "video_count": 295, "price_vnd": 59000},
        total_score=91.0,
    )
    assert b4["accel_ratio"] == 1.0
    assert b4["delta_sales"] == 30
    assert b4["is_blackhorse"] is False

    # Higher acceleration + daily velocity + low comp beats weaker blackhorse in rank score
    strong = wf16.compute_velocity_metrics(
        {"sales_28d": 700, "sales_7d": 630, "video_count": 400, "price_vnd": 49000},
        prev_item=None,
        total_score=80.0,
    )
    weak = wf16.compute_velocity_metrics(
        {"sales_28d": 40, "sales_7d": 14, "video_count": 2400, "price_vnd": 49000},
        prev_item=None,
        total_score=50.0,
    )
    assert strong["blackhorse_rank_score"] > weak["blackhorse_rank_score"]


def test_track_rising_velocity_multi_snapshot_lifecycle():
    """Verify rolling snapshot persistence, same-day dedup, and Day-2 delta surge detection."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        scored_p = tmp / "product_pool_scored.json"
        scout_dir = tmp / "scout_rounds"
        scout_dir.mkdir()
        hist_p = tmp / "scout_velocity_history.json"
        state_p = tmp / "rising_blackhorse_state.json"
        idx_p = tmp / "asset_packs_index.json"

        def _write_pool(s28_a: int, s7_a: int, s28_b: int, s7_b: int):
            scored_p.write_text(
                json.dumps(
                    {
                        "products": [
                            {
                                "rank": 1,
                                "pid": "100001",
                                "name_zh": "测试黑马收纳盒",
                                "category_slug": "kitchen_gadgets",
                                "category_zh": "厨房神器",
                                "total_score": 81.0,
                                "dimensions": {
                                    "demand": {"sales_28d": s28_a},
                                    "competition_opportunity": {"video_count": 800},
                                },
                                "economics": {"price_vnd": 49000},
                            },
                            {
                                "rank": 2,
                                "pid": "100002",
                                "name_zh": "测试慢速红海品",
                                "category_slug": "home_cleaning_daily",
                                "category_zh": "家居清洁",
                                "total_score": 68.0,
                                "dimensions": {
                                    "demand": {"sales_28d": s28_b},
                                    "competition_opportunity": {"video_count": 9000},
                                },
                                "economics": {"price_vnd": 39000},
                            },
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (scout_dir / "hour_01.json").write_text(
                json.dumps(
                    {
                        "products": [
                            {"pid": "100001", "sales_7d": s7_a, "sales_28d": s28_a, "video_count": 800},
                            {"pid": "100002", "sales_7d": s7_b, "sales_28d": s28_b, "video_count": 9000},
                        ]
                    }
                ),
                encoding="utf-8",
            )

        day1 = datetime(2026, 12, 8, 10, 0, tzinfo=VN_TZ)
        _write_pool(s28_a=1000, s7_a=250, s28_b=2000, s7_b=400)
        st1 = wf16.track_rising_velocity(
            scored_path=scored_p,
            scout_rounds_dir=scout_dir,
            fastmoss_path=tmp / "missing_fm.json",
            history_path=hist_p,
            state_path=state_p,
            asset_index_path=idx_p,
            now_dt=day1,
        )
        assert st1["snapshot_count"] == 1
        assert st1["baseline_mode"] is True
        assert st1["blackhorse_count"] == 0

        # Re-run same day with identical numbers -> stays at 1 snapshot (no bogus zero-delta dupe)
        st1_repeat = wf16.track_rising_velocity(
            scored_path=scored_p,
            scout_rounds_dir=scout_dir,
            fastmoss_path=tmp / "missing_fm.json",
            history_path=hist_p,
            state_path=state_p,
            asset_index_path=idx_p,
            now_dt=day1 + timedelta(hours=2),
        )
        assert st1_repeat["snapshot_count"] == 1

        # Day 2: SKU 100001 surges by +95 orders -> triggers delta_sales >= 50 blackhorse!
        day2 = day1 + timedelta(days=1)
        _write_pool(s28_a=1095, s7_a=310, s28_b=2010, s7_b=402)
        st2 = wf16.track_rising_velocity(
            scored_path=scored_p,
            scout_rounds_dir=scout_dir,
            fastmoss_path=tmp / "missing_fm.json",
            history_path=hist_p,
            state_path=state_p,
            asset_index_path=idx_p,
            now_dt=day2,
        )
        assert st2["snapshot_count"] == 2
        assert st2["baseline_mode"] is False
        assert st2["blackhorse_count"] == 1
        assert st2["blackhorse_pids"] == ["100001"]
        top = st2["items"][0]
        assert top["pid"] == "100001"
        assert top["delta_sales"] == 95
        assert top["is_blackhorse"] is True


def test_generate_asset_pack_fallback_and_muse_anti_morph_guardrails():
    """Verify full 4-Piece Asset Pack generation in fallback/mocked-error mode + Muse anti-morph prompts."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        packs_dir = tmp / "asset_packs"
        idx_path = tmp / "asset_packs_index.json"
        scout_imgs = tmp / "scout_imgs"
        scout_imgs.mkdir()

        # Create clean local reference image for synthetic PID
        ref_png = scout_imgs / "pid_999888777.png"
        Image.new("RGB", (600, 600), (80, 175, 225)).save(ref_png)

        fake_product = {
            "pid": "999888777",
            "jackcao_test_pid": "173999888777",
            "name_zh": "浴室玻璃水垢魔力擦 (金刚砂三层海绵块)",
            "category_slug": "home_cleaning_daily",
            "category_zh": "家居用品与厨卫清洁",
            "mold_rule": "无手柄长方形三层海绵磨砂块（金刚砂层+彩色EVA海绵+白背层，约10×5cm）。严禁买液体喷雾！",
            "price_sku_text": "1块 39,000₫ | 2块 69,000₫ | 4块 119,000₫",
            "economics": {"price_vnd": 39000, "unit_rmb": 0.96, "weight_g": 30.0},
            "total_score": 92.5,
        }

        # Simulate Gemini API 429 outage -> must gracefully fall back to Pillow and complete all 4 pieces!
        with mock.patch.object(
            wf16, "gemini_generate_image", side_effect=RuntimeError("HTTP 429 rate limited")
        ):
            manifest = wf16.generate_asset_pack(
                pid="999888777",
                char_id="auto",
                use_ai=True,
                force=True,
                asset_packs_dir=packs_dir,
                index_path=idx_path,
                scout_imgs_dir=scout_imgs,
                ready_dir=tmp / "no_ready",
                product_override=fake_product,
            )

        assert manifest["pid"] == "999888777"
        assert manifest["character_id"] == "vn_homemaker_lan"
        assert manifest["status"] == "ready"
        assert manifest["badge"] == "已出4件套"
        assert manifest["generation_mode"] == "pillow_fallback"
        assert manifest["fallback_count"] == 6
        assert len(manifest["fallback_notes"]) == 6

        pack_dir = packs_dir / "999888777"
        # Verify all 4 pieces + 4 individual 9:16 frames exist with exact dimensions
        with Image.open(pack_dir / "01_white_bg_views.png") as im1:
            assert im1.size == (1440, 810)
        with Image.open(pack_dir / "02_detail_4grid.png") as im2:
            assert im2.size == (1200, 1200)
        with Image.open(pack_dir / "03_storyboard_9x16.png") as im3:
            assert im3.width > 1200 and im3.height > 700

        expected_frames = [
            "03_frame_01_hook.png",
            "03_frame_02_demo.png",
            "03_frame_03_contrast.png",
            "03_frame_04_cta.png",
        ]
        for fname in expected_frames:
            fpath = pack_dir / fname
            assert fpath.exists(), f"Missing frame {fname}"
            with Image.open(fpath) as fim:
                assert fim.size == (720, 1280), f"Expected 9:16 720x1280 for {fname}, got {fim.size}"

        # Verify Piece 4: 04_video_prompts.json & 04_video_prompts.txt + Muse Anti-Morph Guardrails
        prompts_json = json.loads((pack_dir / "04_video_prompts.json").read_text(encoding="utf-8"))
        prompts_txt = (pack_dir / "04_video_prompts.txt").read_text(encoding="utf-8")
        assert len(prompts_txt) > 1000

        muse = prompts_json["muse_i2v_anti_morph_prompts"]
        assert len(muse["scenes"]) == 4
        for sc, fname in zip(muse["scenes"], expected_frames):
            p_text = sc["prompt"]
            assert fname in p_text
            assert "01_white_bg_views.png" in p_text
            assert "02_detail_4grid.png" in p_text
            assert "DO NOT morph" in p_text
            assert "geometry" in p_text.lower()
            assert "STRICTLY NO text" in p_text

        wan = prompts_json["local_4080_wan21_vace_jobs"]
        assert len(wan["jobs"]) == 4
        for job in wan["jobs"]:
            assert Path(job["start_image_path"]).exists()
            wp = job["workflow_params"]
            assert wp["width"] == 480 and wp["height"] == 832
            assert wp["num_frames"] == 57 and wp["strength"] == 1.0
            assert "morphing product" in job["negative_prompt"]

        sd = prompts_json["seedance_jimeng_backup_prompts"]
        assert len(sd["zh_storyboard_15s"]) == 4
        assert len(sd["en_storyboard_15s"]) == 4
        assert len(sd["vi_voiceover_15s"]["segments"]) == 4
        assert len(sd["vi_voiceover_15s"]["full_script_vi"]) > 50

        # Verify manifest & index update
        assert (pack_dir / "manifest.json").exists()
        idx_data = json.loads(idx_path.read_text(encoding="utf-8"))
        assert idx_data["pack_count"] == 1
        assert "999888777" in idx_data["packs"]
        assert idx_data["packs"]["999888777"]["badge"] == "已出4件套"
        assert idx_data["jackcao_pid_map"]["173999888777"] == "999888777"


def test_lookup_product_falls_back_to_suppliers_db():
    """Verify lookup_product resolves from suppliers_db.json when missing from product_pool_scored.json."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        empty_scored = tmp / "empty_scored.json"
        empty_scored.write_text(json.dumps({"products": []}), encoding="utf-8")

        prod = wf16.lookup_product(
            "1737446289758061936",
            scored_path=empty_scored,
            suppliers_path=wf16.SUPPLIERS_DB_PATH,
        )
        assert prod["pid"] == "1737446289758061936"
        assert prod["jackcao_test_pid"] == "1739003878399116595"
        assert "魔力擦" in prod["name_zh"]
        assert prod["mold_rule"]


if __name__ == "__main__":
    test_character_cards_registry_and_auto_matching()
    test_velocity_delta_and_acceleration_math()
    test_blackhorse_filter_rules_all_branches()
    test_track_rising_velocity_multi_snapshot_lifecycle()
    test_generate_asset_pack_fallback_and_muse_anti_morph_guardrails()
    test_lookup_product_falls_back_to_suppliers_db()
    print("ALL WF16 UNIT TESTS PASSED!")
