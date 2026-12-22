#!/usr/bin/env python3
"""Unit tests for Global Cross-Lane SHA-256 Clip Usage Ledger & Physical Anti-Dedup Engine."""
from __future__ import annotations

import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine import clip_usage_ledger as cl


class TestClipUsageLedger(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="clip_ledger_test_"))
        self.orig_ledger = cl.LEDGER_PATH
        self.orig_lock = cl.LOCK_PATH
        cl.LEDGER_PATH = self.tmp / "clip_usage_ledger.json"
        cl.LOCK_PATH = self.tmp / "clip_usage_ledger.lock"

    def tearDown(self):
        cl.LEDGER_PATH = self.orig_ledger
        cl.LOCK_PATH = self.orig_lock
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _make_clip(self, name: str, payload: bytes) -> Path:
        p = self.tmp / name
        p.write_bytes(payload)
        return p

    def test_static_packshot_banned_and_rename_invariant_hash(self):
        static_p = self._make_clip("packshot_vn.mp4", b"static_packshot_bytes" * 100)
        ok, reason, _ = cl.check_clip_eligibility("test_sku", static_p, "05_ending_packshot")
        self.assertFalse(ok)
        self.assertEqual(reason, "banned_static_packshot")

        a = self._make_clip("clip_a.mp4", b"unique_footage_A" * 50000)
        b = self._make_clip("clip_a_renamed.mp4", b"unique_footage_A" * 50000)
        self.assertEqual(cl.clip_sha256(a), cl.clip_sha256(b))

    def test_s1_cap_and_7d_cooldown_and_lifetime_cap(self):
        clips = [self._make_clip(f"c{i}.mp4", f"video_bytes_{i}_".encode() * 1000) for i in range(10)]
        t0 = 1700000000.0
        # 1st use of c0 as S1 -> eligible virgin
        ok, reason, info = cl.check_clip_eligibility("sku1", clips[0], "01_hook_pain", now_ts=t0)
        self.assertTrue(ok)
        self.assertEqual(reason, "virgin")
        self.assertEqual(info["total_uses"], 0)

        cl.record_video_usage(
            "sku1", "lane_a_ag", "v1.mp4",
            [("01_hook_pain", clips[0]), ("02_action_demo", clips[1]), ("03_proof_result", clips[2]),
             ("04_product_closeup", clips[3]), ("05_ending_packshot", clips[4])],
            recorded_ts=t0,
        )

        # Within 7 days -> blocked by S1 cooldown
        ok2, reason2, _ = cl.check_clip_eligibility("sku1", clips[0], "01_hook_pain", now_ts=t0 + 3 * 86400)
        self.assertFalse(ok2)
        self.assertIn("cooldown", reason2)

        # After 7.1 days -> eligible for 2nd S1 use
        ok3, reason3, info3 = cl.check_clip_eligibility("sku1", clips[0], "01_hook_pain", now_ts=t0 + 7.1 * 86400)
        self.assertTrue(ok3)
        self.assertEqual(info3["slot_uses"], 1)

        # Record 2nd S1 use
        cl.record_video_usage(
            "sku1", "lane_b_codex", "v2.mp4",
            [("01_hook_pain", clips[0]), ("02_action_demo", clips[5]), ("03_proof_result", clips[6]),
             ("04_product_closeup", clips[7]), ("05_ending_packshot", clips[8])],
            recorded_ts=t0 + 7.1 * 86400,
        )

        # 3rd S1 use even after 30 days -> permanently retired for S1!
        ok4, reason4, _ = cl.check_clip_eligibility("sku1", clips[0], "01_hook_pain", now_ts=t0 + 40 * 86400)
        self.assertFalse(ok4)
        self.assertIn("retired_01_hook_pain_cap", reason4)

    def test_combo_dedup_max_1_shared_and_no_adjacent_pair(self):
        clips = [self._make_clip(f"k{i}.mp4", f"payload_{i}_".encode() * 1000) for i in range(10)]
        hashes = [cl.clip_sha256(c) for c in clips]
        cl.record_video_usage(
            "sku2", "lane_a_ag", "v1.mp4",
            [(cl.SLOT_KEYS[i], clips[i]) for i in range(5)],
            recorded_ts=time.time() - 10 * 86400,
        )
        # 1 shared clip -> PASS
        ok1, _ = cl.check_video_combo_dedup("sku2", [hashes[0], hashes[5], hashes[6], hashes[7], hashes[8]])
        self.assertTrue(ok1)
        # 2 shared clips (non-adjacent) -> FAIL
        ok2, r2 = cl.check_video_combo_dedup("sku2", [hashes[0], hashes[5], hashes[2], hashes[7], hashes[8]])
        self.assertFalse(ok2)
        self.assertIn("overlap=2", r2)
        # Adjacent pair (0 -> 1) -> FAIL (also triggers overlap=2, test pure pair check directly)
        self.assertFalse(cl.check_video_combo_dedup("sku2", [hashes[5], hashes[0], hashes[1], hashes[7], hashes[8]])[0])

    def test_physical_dedup_variation_on_reuse(self):
        h = "abcdef0123456789" * 4
        spec0 = cl.compute_physical_dedup_spec(h, 0, "01_hook_pain", 10.0, 5.0)
        spec1 = cl.compute_physical_dedup_spec(h, 1, "01_hook_pain", 10.0, 5.0)
        self.assertFalse(spec0["is_reused"])
        self.assertTrue(spec1["is_reused"])
        self.assertGreaterEqual(spec1["start_offset_s"], 1.25)
        self.assertGreaterEqual(spec1["zoom_scale"], 1.06)
        self.assertLessEqual(spec1["zoom_scale"], 1.12)
        self.assertNotEqual(spec1["speed_factor"], 1.0)
        self.assertTrue(spec1["strip_audio"])
        self.assertTrue(spec1["strip_metadata"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
