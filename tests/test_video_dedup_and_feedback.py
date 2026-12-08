#!/usr/bin/env python3
"""Unit & integration tests for Phase 3 Video Optimization & Feedback Engine:
  - engine/08b_video_dedup_and_fission.py
  - engine/08_creative_feedback_optimizer.py
  - config/holiday_templates.json
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ENGINE_DIR = ROOT / "engine"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


dedup_mod = _load_module("video_dedup_and_fission", ENGINE_DIR / "08b_video_dedup_and_fission.py")
opt_mod = _load_module("creative_feedback_optimizer", ENGINE_DIR / "08_creative_feedback_optimizer.py")


def _make_patterned_image(seed: int, size: tuple[int, int] = (180, 320)) -> Image.Image:
    """Create a high-contrast geometric image with distinct horizontal gradients per seed."""
    rng = random.Random(seed)
    img = Image.new("RGB", size, (rng.randint(10, 60), rng.randint(10, 60), rng.randint(10, 60)))
    draw = ImageDraw.Draw(img)
    for _ in range(14):
        x0 = rng.randint(0, size[0] - 20)
        y0 = rng.randint(0, size[1] - 20)
        x1 = rng.randint(x0 + 15, size[0])
        y1 = rng.randint(y0 + 15, size[1])
        color = (rng.randint(40, 255), rng.randint(40, 255), rng.randint(40, 255))
        draw.rectangle([x0, y0, x1, y1], fill=color)
    return img


def _make_synthetic_mp4(img: Image.Image, out_mp4: Path, duration_s: float = 2.0) -> None:
    ffmpeg = dedup_mod._get_ffmpeg()
    png_path = out_mp4.with_suffix(".png")
    img.save(png_path)
    cmd = [
        ffmpeg,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-loop",
        "1",
        "-i",
        str(png_path),
        "-t",
        f"{duration_s:.1f}",
        "-vf",
        "fps=10,format=yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        str(out_mp4),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    assert res.returncode == 0, f"ffmpeg synthetic mp4 failed: {res.stderr}"
    png_path.unlink(missing_ok=True)


def test_dhash_image_and_mp4_dedup_gate():
    """Verify >85% duplicate match is caught and distinct visual content passes."""
    img_a = _make_patterned_image(seed=101)
    # Near-clone: tiny brightness/noise tweak (visually near-identical)
    img_a_clone = img_a.point(lambda p: min(255, int(p * 0.96 + 4)))
    img_b = _make_patterned_image(seed=9999)

    h_a = dedup_mod.compute_image_dhash(img_a)
    h_a_clone = dedup_mod.compute_image_dhash(img_a_clone)
    h_b = dedup_mod.compute_image_dhash(img_b)

    sim_clone = dedup_mod.hamming_similarity(h_a, h_a_clone)
    sim_distinct = dedup_mod.hamming_similarity(h_a, h_b)
    assert sim_clone >= 0.90, f"Expected near-clone similarity >= 0.90, got {sim_clone}"
    assert sim_distinct < 0.80, f"Expected distinct image similarity < 0.80, got {sim_distinct}"

    with tempfile.TemporaryDirectory(prefix="test_dedup_") as td:
        sku_dir = Path(td) / "test_sku"
        sku_dir.mkdir(parents=True, exist_ok=True)
        mp4_a = sku_dir / "vid_a.mp4"
        mp4_a_dup = sku_dir / "vid_a_reencode.mp4"
        mp4_b = sku_dir / "vid_b_distinct.mp4"

        _make_synthetic_mp4(img_a, mp4_a)
        _make_synthetic_mp4(img_a_clone, mp4_a_dup)
        _make_synthetic_mp4(img_b, mp4_b)

        # 1st video registers cleanly
        is_dup_1, sim_1, matched_1 = dedup_mod.check_duplicate(mp4_a, sku_dir, threshold=0.85)
        assert not is_dup_1 and sim_1 == 0.0 and matched_1 == ""

        # Verify persisted 3-frame 64-bit hashes in dedup_hashes.json
        store = json.loads((sku_dir / "dedup_hashes.json").read_text(encoding="utf-8"))
        assert "vid_a.mp4" in store["videos"]
        assert len(store["videos"]["vid_a.mp4"]["hashes"]) == 3
        assert all(len(h) == 16 for h in store["videos"]["vid_a.mp4"]["hashes"])

        # Near-duplicate video caught (>85% match)
        is_dup_2, sim_2, matched_2 = dedup_mod.check_duplicate(mp4_a_dup, sku_dir, threshold=0.85)
        assert is_dup_2, f"Expected near-duplicate to be caught, got sim={sim_2}"
        assert sim_2 >= 0.85, f"Expected sim >= 0.85, got {sim_2}"
        assert matched_2 == "vid_a.mp4"

        # Distinct video passes (<85% match)
        is_dup_3, sim_3, matched_3 = dedup_mod.check_duplicate(mp4_b, sku_dir, threshold=0.85)
        assert not is_dup_3, f"Expected distinct video to pass, got sim={sim_3} matched={matched_3}"
        assert sim_3 < 0.85


def test_viral_fission_10_variants_50_50_split():
    """Verify 10-variant fission manifest with exact 50/50 AI/real hook split and locked core body."""
    with tempfile.TemporaryDirectory(prefix="test_fission_") as td:
        sku_dir = Path(td) / "dishcloth_test"
        (sku_dir / "ai_hooks").mkdir(parents=True)
        (sku_dir / "shot_bank" / "01_hook_pain").mkdir(parents=True)
        for i in range(1, 6):
            (sku_dir / "ai_hooks" / f"ai_hook_sc{i:02d}.mp4").write_bytes(b"")
            (sku_dir / "shot_bank" / "01_hook_pain" / f"real_clip_{i:02d}.mp4").write_bytes(b"")

        # Below threshold (orders < 3) should not be eligible
        low_res = dedup_mod.plan_viral_fission(
            {"video": "v01.mp4", "framework_id": "dc_fw01", "orders": 2, "roas": 2.0},
            sku_dir,
            today="2026-12-08",
        )
        assert not low_res["eligible"] and low_res["variants"] == []

        # Winner with orders >= 3 generates 10 variants
        winner = {
            "video": "dishcloth_winner_v01.mp4",
            "framework_id": "dc_fw01_grease_wipe_proof",
            "orders": 6,
            "roas": 4.8,
            "clips": ["orig_hook.mp4", "body_demo_1.mp4", "body_proof_2.mp4", "packshot_end.mp4"],
        }
        plan = dedup_mod.plan_viral_fission(winner, sku_dir, today="2026-12-08")
        assert plan["eligible"] is True
        assert len(plan["variants"]) == 10
        assert plan["ab_split"]["ai_hook"] == 5
        assert plan["ab_split"]["real_hook"] == 5
        assert plan["ab_split"]["ai_pct"] == 50.0
        assert plan["ab_split"]["real_pct"] == 50.0
        assert plan["active_holiday_template"] == "12.12_mega_sale"

        ai_vars = [v for v in plan["variants"] if v["opener_type"] == "ai_hook"]
        real_vars = [v for v in plan["variants"] if v["opener_type"] == "real_hook"]
        assert len(ai_vars) == 5 and len(real_vars) == 5

        # Distinct BGM tracks and Vietnamese subtitle hooks across all 10 variants
        assert len({v["bgm_track"] for v in plan["variants"]}) == 10
        assert len({v["subtitle_hook_vi"] for v in plan["variants"]}) == 10

        # Core body structure locked across all 10 variants
        expected_body = ["body_demo_1.mp4", "body_proof_2.mp4", "packshot_end.mp4"]
        for v in plan["variants"]:
            assert v["locked_framework_id"] == "dc_fw01_grease_wipe_proof"
            assert v["locked_body_clips"] == expected_body
            assert v["opener_clip"] != "orig_hook.mp4"
            assert v["holiday_template_id"] == "12.12_mega_sale"

        # Persisted manifest exists and is valid JSON
        q_file = sku_dir / "fission_queue.json"
        assert q_file.exists()
        q_doc = json.loads(q_file.read_text(encoding="utf-8"))
        assert q_doc["total_variants"] == 10


def test_holiday_template_date_windows():
    """Verify auto-activation windows for 12.12_mega_sale and vn_tet_2027."""
    t_1212_start = dedup_mod.get_active_holiday_template("2026-12-03")
    t_1212_mid = dedup_mod.get_active_holiday_template("2026-12-08")
    t_1212_end = dedup_mod.get_active_holiday_template("2026-12-15")
    assert t_1212_start and t_1212_start["id"] == "12.12_mega_sale"
    assert t_1212_mid and t_1212_mid["id"] == "12.12_mega_sale"
    assert t_1212_end and t_1212_end["id"] == "12.12_mega_sale"
    assert len(t_1212_mid.get("promo_hooks_vi") or []) >= 3
    assert t_1212_mid.get("badge_text")
    assert t_1212_mid.get("color_accents", {}).get("primary")

    assert dedup_mod.get_active_holiday_template("2026-12-02") is None
    assert dedup_mod.get_active_holiday_template("2026-12-16") is None

    t_tet_jan = dedup_mod.get_active_holiday_template("2027-01-20")
    t_tet_feb = dedup_mod.get_active_holiday_template("2027-02-10")
    assert t_tet_jan and t_tet_jan["id"] == "vn_tet_2027"
    assert t_tet_feb and t_tet_feb["id"] == "vn_tet_2027"
    assert dedup_mod.get_active_holiday_template("2027-03-01") is None


def test_source_deficits_and_cold_start_planner():
    """Verify <30 source deficit alert, dedup hub dispatch, and 30-video (6x5) cold-start plan."""
    with tempfile.TemporaryDirectory(prefix="test_strat_") as td:
        p_root = Path(td) / "products"
        state_path = Path(td) / "video_strategy_state.json"

        # SKU A: only 10 raw videos -> deficit
        (p_root / "sku_low" / "raw_sources").mkdir(parents=True)
        for i in range(10):
            (p_root / "sku_low" / "raw_sources" / f"r{i:02d}.mp4").write_bytes(b"")

        # SKU B: 35 raw videos -> healthy
        (p_root / "sku_ok" / "raw_sources").mkdir(parents=True)
        for i in range(35):
            (p_root / "sku_ok" / "raw_sources" / f"r{i:02d}.mp4").write_bytes(b"")

        # Fake hub_cli that logs calls and returns task JSON
        call_log = Path(td) / "hub_calls.log"
        fake_hub = Path(td) / "fake_hub_cli.py"
        fake_hub.write_text(
            "import json, sys\n"
            f"log = open({str(call_log)!r}, 'a', encoding='utf-8')\n"
            "log.write(' '.join(sys.argv[1:]) + '\\n')\n"
            "log.close()\n"
            "if sys.argv[1] == 'tasks':\n"
            "    print('[]')\n"
            "else:\n"
            "    print(json.dumps({'id': 777, 'status': 'pending'}))\n",
            encoding="utf-8",
        )

        st1 = dedup_mod.check_source_deficits(
            skus=["sku_low", "sku_ok"],
            products_root=p_root,
            state_path=state_path,
            min_raw_sources=30,
            dispatch_hub=True,
            hub_cli=fake_hub,
            today="2026-12-08",
        )
        assert st1["deficit_count"] == 1
        assert st1["deficit_alerts"][0]["sku"] == "sku_low"
        assert st1["deficit_alerts"][0]["hub_dispatch"]["action"] == "dispatched"
        assert st1["sources_by_sku"]["sku_ok"]["deficit"] is False

        # Second call must deduplicate and NOT create another Hub task
        st2 = dedup_mod.check_source_deficits(
            skus=["sku_low", "sku_ok"],
            products_root=p_root,
            state_path=state_path,
            min_raw_sources=30,
            dispatch_hub=True,
            hub_cli=fake_hub,
            today="2026-12-08",
        )
        assert st2["deficit_alerts"][0]["hub_dispatch"]["action"] == "skipped_dedup_state"
        hub_lines = [l for l in call_log.read_text(encoding="utf-8").splitlines() if l.startswith("task-new")]
        assert len(hub_lines) == 1, f"Expected exactly 1 hub task dispatch, got {len(hub_lines)}"

        # Cold-start planner: 30 videos across 6 distinct frameworks (5 per framework)
        cs = dedup_mod.plan_cold_start("new_glass_eraser_vn", sku_dir=p_root / "new_glass_eraser_vn", today="2026-12-08")
        assert cs["total_videos"] == 30
        assert cs["frameworks_count"] == 6
        assert cs["videos_per_framework"] == 5
        assert len(cs["videos"]) == 30
        per_fw: dict[str, int] = {}
        for v in cs["videos"]:
            per_fw[v["framework_id"]] = per_fw.get(v["framework_id"], 0) + 1
        assert len(per_fw) == 6
        assert all(cnt == 5 for cnt in per_fw.values())
        assert cs["schedule"]["day2_pruning"]["keep_top_k_frameworks"] == 3
        assert (p_root / "new_glass_eraser_vn" / "cold_start_plan.json").exists()


def test_framework_weight_boosting_pruning_and_ab_ratio():
    """Verify GMV Max framework boosting, bottom-20% pruning, AI vs Real A/B win rate & schema."""
    # 5 frameworks with distinct performance levels
    records = [
        # Winner framework (orders=8, roas=4.2) with AI hooks
        {"video": "v1.mp4", "framework_id": "fw_1_winner", "opener_type": "ai_hook", "impressions": 3000, "orders": 5, "roas": 4.4, "ctr": 0.045, "cvr": 0.05, "hook_2s_rate": 0.48, "hold_6s_rate": 0.22},
        {"video": "v2.mp4", "framework_id": "fw_1_winner", "opener_type": "ai_hook", "impressions": 2500, "orders": 3, "roas": 3.8, "ctr": 0.040, "cvr": 0.042, "hook_2s_rate": 0.45, "hold_6s_rate": 0.20},
        # Solid 2nd framework (orders=3, roas=2.8)
        {"video": "v3.mp4", "framework_id": "fw_2_solid", "opener_type": "ai_hook", "impressions": 2000, "orders": 3, "roas": 2.8, "ctr": 0.032, "cvr": 0.030, "hook_2s_rate": 0.40, "hold_6s_rate": 0.16},
        # Mid 3rd framework
        {"video": "v4.mp4", "framework_id": "fw_3_mid", "opener_type": "real_hook", "impressions": 1500, "orders": 1, "roas": 1.8, "ctr": 0.024, "cvr": 0.018, "hook_2s_rate": 0.36, "hold_6s_rate": 0.12},
        # Mid 4th framework
        {"video": "v5.mp4", "framework_id": "fw_4_weak_mid", "opener_type": "real_hook", "impressions": 1400, "orders": 0, "roas": 1.1, "ctr": 0.018, "cvr": 0.010, "hook_2s_rate": 0.33, "hold_6s_rate": 0.09},
        # Bottom 20% loser framework (0 orders, poor ROI)
        {"video": "v6.mp4", "framework_id": "fw_5_loser", "opener_type": "real_hook", "hook_clip": "bad_opener.mp4", "impressions": 1800, "orders": 0, "roas": 0.4, "ctr": 0.008, "cvr": 0.003, "hook_2s_rate": 0.18, "hold_6s_rate": 0.04},
    ]

    res = opt_mod.compute_framework_weights(records, min_impr=500, prune_pct=0.20)
    assert res["weights"]["fw_1_winner"] >= 2.5
    assert res["weights"]["fw_2_solid"] >= 2.5
    assert "fw_5_loser" in res["pruned"]
    assert res["weights"]["fw_5_loser"] == 0.2
    assert "fw_1_winner" not in res["pruned"]
    assert "bad_opener.mp4" in res["blacklisted_hooks"]

    # AI hook outperformed Real hook (3/3 wins vs 1/3 wins)
    ab = res["ab_hook_ratio"]
    assert ab["ai_pct"] > ab["real_pct"], f"Expected AI hook pct > Real hook pct, got {ab}"
    assert abs((ab["ai_pct"] + ab["real_pct"]) - 100.0) < 0.05
    assert ab["winner"] == "ai_hook"

    # Top winners includes fission_eligible flag for orders >= 3
    assert len(res["top_winners"]) >= 2
    assert res["top_winners"][0]["video"] == "v1.mp4"
    assert res["top_winners"][0]["fission_eligible"] is True

    # 10 frameworks -> bottom 20% = 2 pruned
    ten_recs = [
        {"video": f"m{i}.mp4", "framework_id": f"fw_{i:02d}", "opener_type": "real_hook", "impressions": 1000, "orders": max(0, 10 - i), "roas": round(max(0.3, (10 - i) * 0.5), 2), "ctr": 0.02, "cvr": 0.02, "hook_2s_rate": 0.35}
        for i in range(1, 11)
    ]
    res10 = opt_mod.compute_framework_weights(ten_recs, min_impr=500, prune_pct=0.20)
    assert len(res10["pruned"]) == 2
    assert set(res10["pruned"]) == {"fw_09", "fw_10"}


def test_global_optimizer_offline_and_cdp_fallback_schema():
    """Verify config/framework_weights.json schema and graceful fallback when CDP port is closed."""
    with tempfile.TemporaryDirectory(prefix="test_opt_") as td:
        p_root = Path(td) / "products"
        sdir = p_root / "demo_sku"
        (sdir / "output").mkdir(parents=True)
        (sdir / "output" / "_output_meta.json").write_text(
            json.dumps(
                {
                    "demo_v1.mp4": {"framework_id": "fw_a", "hook_clip": "ai_hook_1.mp4", "opener_type": "ai_hook", "audit_verdict": "APPROVE", "audit_score": 95, "archived_uploaded": True},
                    "demo_v2.mp4": {"framework_id": "fw_b", "hook_clip": "real_1.mp4", "opener_type": "real_ugc", "audit_verdict": "APPROVE", "audit_score": 88, "archived_uploaded": True},
                    "demo_v3.mp4": {"framework_id": "fw_c", "hook_clip": "real_2.mp4", "opener_type": "real_ugc", "audit_verdict": "REJECT_REEDIT", "audit_score": 45, "archived_uploaded": False},
                }
            ),
            encoding="utf-8",
        )
        out_path = Path(td) / "framework_weights.json"
        # Live mode targeting closed port 19999 must fall back gracefully to offline
        doc = opt_mod.run_global_optimization(
            skus=["demo_sku"],
            products_root=p_root,
            output_path=out_path,
            queue_path=Path(td) / "no_queue.json",
            offline=False,
            cdp_port=19999,
        )
        assert out_path.exists()
        assert doc["mode"] == "offline"
        assert "unreachable_fallback_offline" in str(doc["cdp_status"])
        assert "updated_at" in doc and "skus" in doc
        sku_entry = doc["skus"]["demo_sku"]
        assert set(["weights", "pruned", "ab_hook_ratio", "top_winners"]).issubset(sku_entry.keys())
        assert "ai_pct" in sku_entry["ab_hook_ratio"] and "real_pct" in sku_entry["ab_hook_ratio"]
        assert "fw_c" in sku_entry["pruned"]
        assert sku_entry["weights"]["fw_a"] > sku_entry["weights"]["fw_c"]


if __name__ == "__main__":
    tests = [
        test_dhash_image_and_mp4_dedup_gate,
        test_viral_fission_10_variants_50_50_split,
        test_holiday_template_date_windows,
        test_source_deficits_and_cold_start_planner,
        test_framework_weight_boosting_pruning_and_ab_ratio,
        test_global_optimizer_offline_and_cdp_fallback_schema,
    ]
    for fn in tests:
        fn()
        print(f"PASS: {fn.__name__}")
    print(f"ALL {len(tests)} TESTS PASSED")
