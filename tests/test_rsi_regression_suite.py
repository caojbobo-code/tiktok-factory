#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TikTok Factory Engineering RSI V1.0 — Automated Anti-Regression Test Suite
(`tests/test_rsi_regression_suite.py`).

Locks down EVERY real production bug we encountered across C店, B店, Zalo, and Video Factory
so the same bug can NEVER regress silently — plus meta-tests verifying the RSI telemetry collector itself!
Runs in <3 seconds with ZERO browser or network dependencies.
"""
from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "workflows"))

import rsi_telemetry as rsi  # noqa: E402
import clip_usage_ledger as clip_ledger  # noqa: E402
import gncn_affiliate_and_zalo_outreach as gncn  # noqa: E402
import gncn_zalo_friends_c_push as zpush  # noqa: E402
import gncn_zalo_instant_reply_daemon as zdaemon  # noqa: E402
import wf29e_half_card_remix_studio as wf29e  # noqa: E402
import wf17_sku_packs as wf17_packs  # noqa: E402
import wf22b_fastmoss_blueocean_5wave as wf22b  # noqa: E402
import wf3h_b_nosample_daily_wave as wf3h  # noqa: E402
import wf3f_affiliate_zalo_harvester as wf3f  # noqa: E402
import wf_d_shop_daily5_home_scout as wf_d5  # noqa: E402
import wf31_zalo_web_koc_cs as wf31  # noqa: E402
import wf6_affiliate_inbox_and_followup as wf6  # noqa: E402
import cdp_lock  # noqa: E402
import d_shop_wenhua_pricing as d_price  # noqa: E402


class TestRSIMetaTelemetry(unittest.TestCase):
    """Meta-tests: verify the error-collector ITSELF doesn't lose concurrent logs or double-count (AI Change 4.6.2!)."""

    def test_01_concurrent_writes_zero_loss_and_exact_dedup(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "meta_test.db"
            errs = []

            def _worker(idx: int):
                try:
                    for k in range(5):
                        rsi.record_event(
                            "unit_wf", "step_a",
                            f"Timeout waiting for element id 77225170194763794{idx}{k}",
                            category="UI_TIMEOUT", severity="P1", db_path=db,
                        )
                except Exception as exc:
                    errs.append(exc)

            threads = [threading.Thread(target=_worker, args=(i,)) for i in range(6)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            self.assertEqual(errs, [], f"Concurrent telemetry write failed: {errs}")
            chk = rsi.self_check(db)
            self.assertTrue(chk["ok"], f"Self-check failed: {chk}")
            issues = rsi.list_issues(db_path=db)
            # All 30 writes share the SAME normalized root cause -> MUST dedup to 1 issue with occurrences == 30!
            self.assertEqual(len(issues), 1)
            self.assertEqual(issues[0]["occurrences"], 30)

    def test_02_fixed_issue_auto_reopens_as_regressed(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "regress_test.db"
            fp = rsi.record_event("wf_x", "parse", "KeyError: foo", db_path=db)
            self.assertTrue(rsi.mark_resolved(fp, "Fixed missing key", "test_02", db_path=db))
            self.assertEqual(len(rsi.list_issues(db_path=db)), 0)
            # If the exact bug ever comes back, status MUST flip to 'regressed'!
            rsi.record_event("wf_x", "parse", "KeyError: foo", db_path=db)
            reopened = rsi.list_issues(db_path=db)
            self.assertEqual(len(reopened), 1)
            self.assertEqual(reopened[0]["status"], "regressed")

    def test_03_red_zone_vs_green_zone_classification(self):
        self.assertEqual(rsi.classify_fix_zone("gncn_outreach", "captcha", "CAPTCHA", "slider"), "HUMAN_GATE_RED")
        self.assertEqual(rsi.classify_fix_zone("wf12", "budget", "ROI", "gmv_max roi_floor"), "HUMAN_GATE_RED")
        self.assertEqual(rsi.classify_fix_zone("wf29e", "overlay", "CODE_EXCEPTION", "PIL alpha hole"), "AUTO_FIX_GREEN")

    def test_03b_snapshot_harvester_prevents_double_counting(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "snap_test.db"
            r1, fp1 = rsi.record_snapshot_event(
                "zalo_err", "pid1|timeout_a", "zalo_daemon", "poll", "timeout_a", db_path=db
            )
            r2, fp2 = rsi.record_snapshot_event(
                "zalo_err", "pid1|timeout_a", "zalo_daemon", "poll", "timeout_a", db_path=db
            )
            r3, fp3 = rsi.record_snapshot_event(
                "zalo_err", "pid2|timeout_a", "zalo_daemon", "poll", "timeout_a", db_path=db
            )
            self.assertTrue(r1)
            self.assertFalse(r2)
            self.assertTrue(r3)
            self.assertEqual(fp1, fp3)
            self.assertEqual(fp2, "")
            issues = rsi.list_issues(db_path=db)
            self.assertEqual(len(issues), 1)
            self.assertEqual(issues[0]["occurrences"], 2)


class TestCShopSafetyAndOutreach(unittest.TestCase):
    """Locks down C店 L0 ZERO-AD-ACCOUNT redline and parallel ledger merge safety."""

    def test_04_c_shop_l0_zero_ads_guard(self):
        for bad_url in (
            "https://ads.tiktok.com/i18n/perf",
            "https://seller-vn.tiktok.com/ads-creation/dashboard?shop_region=VN",
            "https://seller-vn.tiktok.com/promotion/ads?shop_region=VN",
            "https://seller-vn.tiktok.com/gmv-max/create",
        ):
            with self.assertRaises(RuntimeError):
                gncn.assert_safe_url(bad_url)
        # Affiliate center & seller profile MUST remain allowed
        gncn.assert_safe_url("https://seller-vn.tiktok.com/affiliate/collaboration/target-invitation/create?shop_region=VN")
        gncn.assert_safe_url("https://seller-vn.tiktok.com/profile/seller-profile-v2?shop_region=VN")

    def test_05_parallel_ledger_save_never_overwrites_target_or_zalo(self):
        with tempfile.TemporaryDirectory() as td:
            orig_path = gncn.OUTREACH_LEDGER_PATH
            try:
                gncn.OUTREACH_LEDGER_PATH = Path(td) / "ledger.json"
                # Process A writes target batch + invited handles
                gncn._save_ledger({
                    "invited_handles": ["creator_a", "creator_b"],
                    "target_batches": [{"plan_name": "B6", "ts": "t1", "invitation_id": "111", "sent": True}],
                    "zalo_added_phones": [],
                })
                # Process B (stale snapshot without B6!) writes a new Zalo phone
                gncn._save_ledger({
                    "invited_handles": ["creator_a"],
                    "target_batches": [],
                    "zalo_added_phones": ["0901234567"],
                })
                merged = gncn._load_ledger()
                self.assertIn("creator_b", merged["invited_handles"])
                self.assertIn("0901234567", merged["zalo_added_phones"])
                self.assertEqual(len(merged["target_batches"]), 1)
                self.assertEqual(merged["target_batches"][0]["invitation_id"], "111")
            finally:
                gncn.OUTREACH_LEDGER_PATH = orig_path


class TestZaloAntiSpamAndLinkMatching(unittest.TestCase):
    """Locks down Zalo non-breaking-space filtering and Vietnamese product number/slang matching."""

    def test_06_nbsp_stranger_and_system_chats_skipped(self):
        for raw_name in ("Tin\u00a0nhắn\u00a0từ\u00a0người\u00a0lạ", "Cloud\u00a0của\u00a0tôi", "Truyền\u00a0File"):
            norm = raw_name.replace("\u00a0", " ").lower()
            self.assertTrue(any(tok in norm for tok in zpush.SKIP_NAME_TOKENS), f"Failed to skip {raw_name!r}")

    def test_07_vietnamese_product_interest_matching_and_no_false_numbers(self):
        # Teen slang from real creator Trần Yến: 'Lượt th' -> #2 Comb!
        self.assertEqual(zpush.detect_requested_nums("E chon một mau Lượt th"), [2])
        self.assertEqual(zpush.detect_requested_nums("Cho e xin mã 1, 3 và 5 ạ"), [1, 3, 5])
        self.assertEqual(zpush.detect_requested_nums("Em lấy cả 6 mã luôn nhé shop"), [1, 2, 3, 4, 5, 6])
        # Must NOT misread '24h' or '15%' or '10x15cm' as product numbers 1-6!
        self.assertEqual(zpush.detect_requested_nums("Giao 24h hoa hồng 15% nha"), [])

    def test_16_zalo_me_class_never_false_matches_message_frame(self):
        # Real Zalo incoming bubble DOM class contains 'message-frame' (contains substring 'me'!)
        incoming_cls = "pin-react last-msg card shadow-bubble message-frame focused-item"
        outgoing_cls = "chat-item flx chat-item-audit chat-item-spacing --s2 me"
        self.assertFalse(zdaemon.is_zalo_me_class(incoming_cls))
        self.assertTrue(zdaemon.is_zalo_me_class(outgoing_cls))

    def test_17_zalo_instant_reply_matches_all_real_creator_inquiries(self):
        empty_ledger = {"matched_links_sent": {}}
        samples = [
            ("Nguyễn Nhi", "Cho mình tham khảo được không 13:28 /-strong /-heart :> :o :-(( :-h"),
            ("Linh Chi", "Bên bạn hỗ trợ đi đơn ngoài không ạ 13:12 /-strong /-heart :> :o :-(( :-h"),
            ("Thùy Dương", "Gửi sản phẩm cho mình tham khảo nha 12:58 /-strong /-heart :> :o :-(( :-h"),
            ("Nguyễn Mai Sương", "Bên shop mìn có những mặt hàng nào ạ 12:46 /-strong /-heart :> :o :-(( :-h"),
            ("Hồng Nhung", "Dạ bên mjh spham gì ak Cho e xin link vs ak 12:43 /-strong /-heart :> :o :-(( :-h"),
            ("Nhung Nguyen", "shop có những mẫu gì vậy ạ 14:12 /-strong /-heart :> :o :-(( :-h"),
            ("Nhung Nguyen", "Chào shop 14:12 /-strong /-heart :> :o :-(( :-h"),
        ]
        for cname, msg in samples:
            act, reply, nums = zdaemon._classify_and_build_reply(cname, msg, empty_ledger)
            self.assertEqual(act, "matched_links", f"Missed real creator inquiry from {cname}: {msg}")
            self.assertEqual(nums, [1, 2, 3, 4, 5, 6])
            self.assertIn("shop.tiktok.com", reply)

    def test_18_fastmoss_5wave_blueocean_filter_and_b_nosample_15_7_config(self):
        # Must exclude already-sold SKUs & heavy/clothing items, while keeping sweet-spot blue-ocean light goods
        ok_bad, _, _ = wf22b.score_blue_ocean_candidate({"title": "Khăn lưới rửa bát 20x20cm", "price_vnd": 65000, "sold_7d": 1200, "creators": 10})
        self.assertFalse(ok_bad)
        ok_good, sc, gr = wf22b.score_blue_ocean_candidate({"title": "Kẹp gắp đồ nóng inox mini nhà bếp", "price_vnd": 79000, "sold_7d": 1600, "creators": 8})
        self.assertTrue(ok_good)
        self.assertGreaterEqual(sc, 80.0)
        self.assertIn(gr, ("S+", "S"))
        # Verify ALL B店 zero-sample poach SKUs strictly use 15% std + 7% ads commission & Level 0-4 unlimited quota!
        self.assertGreaterEqual(len(wf3h.B_NOSAMPLE_SKUS), 5)
        self.assertEqual(wf3h.B_UNLIMITED_LEVELS, ["0 级", "1 级", "2 级", "3 级", "4 级"])
        for cfg in wf3h.B_NOSAMPLE_SKUS:
            self.assertEqual(cfg["std_comm"], 15)
            expected_ads = 5 if cfg.get("is_new_sku") else 7
            self.assertEqual(cfg["ads_comm"], expected_ads)

    def test_19_b_shop_stability_no_phantom_wf19d_or_legacy_wf31_collision(self):
        # 1) All historical zero-active WF19 boost files must be marked guard_completed so 9222 never flashes tabs!
        for cf in (ROOT / "config").glob("wf19_active_creator_boost_*.json"):
            d = json.loads(cf.read_text(encoding="utf-8"))
            self.assertTrue(d.get("guard_completed"), f"Stale boost config {cf.name} missing guard_completed=True!")
        # 2) WF0 must guard gncn_zalo_instant_reply_daemon.py (never legacy wf31_zalo_web_koc_cs --loop) & space WF5 >= 3600s!
        wf0_src = (ROOT / "workflows" / "wf0_7x24_keepawake_watchdog.py").read_text(encoding="utf-8")
        self.assertIn("gncn_zalo_instant_reply_daemon.py", wf0_src)
        self.assertIn("(now - last_wf5) >= 3600", wf0_src)
        self.assertIn("(now - last_wf6) >= 10800", wf0_src)

    def test_20_d_shop_wenhua_pricing_and_alias_lock(self):
        # 1) Shop alias D店 MUST be permanently registered in config/shop_aliases.json with ¥1.50 Wenhua fee
        aliases = json.loads((ROOT / "config" / "shop_aliases.json").read_text(encoding="utf-8"))
        self.assertIn("D店", aliases["shops"])
        self.assertEqual(aliases["shops"]["D店"]["shop_id"], "7494941859874899251")
        self.assertAlmostEqual(float(aliases["shops"]["D店"]["wenhua_pack_fee_rmb"]), 1.50, places=2)
        # 2) Pricing engine MUST include ¥1.50 Wenhua fee & flag 39K low-price traps RED while 69K+ hits GREEN
        trap = d_price.calc_d_shop_economics(2.5, 39_000)
        self.assertEqual(trap["wenhua_fee_rmb"], 1.5)
        self.assertEqual(trap["verdict"], "RED_TOO_LOW_RAISE_PRICE_OR_BUNDLE")
        good = d_price.recommend_d_shop_price(2.5, target_be_roi=2.25)
        self.assertEqual(good["verdict"], "GREEN_IDEAL_TEST")
        self.assertLessEqual(good["breakeven_roi"], 2.35)

    def test_21_zalo_growth_hooks_and_char_limits(self):
        # 1) WF31 friend-request notes must be <=145 chars and highlight 0Đ free sample + 22%/15%+7%
        for tpl in wf31.FRIEND_REQUEST_GREETINGS_VI:
            sample = tpl.format(name="Trang")
            self.assertLessEqual(len(sample), 145, f"Zalo greeting too long ({len(sample)}): {sample}")
            self.assertIn("0Đ", sample)
            self.assertTrue(("22%" in sample) or ("15%+7%" in sample))
        # 2) C-shop invite msg must be <=495 chars, include live PC 9225 Zalo 0789.350.721 hook, zero Kim Cat, zero stale 0769!
        c_msg = gncn.build_gncn_invite_msg_vi()
        self.assertLessEqual(len(c_msg), 495)
        self.assertIn("0789.350.721", c_msg)
        self.assertNotIn("0769", c_msg)
        self.assertEqual(gncn.SELLER_ZALO_LOCAL, "789350721")
        self.assertIn("10 PHÚT", c_msg)
        self.assertNotIn("kim cát", c_msg.lower())
        # 3) All B-shop WF3H msgs must be <=495 chars and include live Zalo 0789.350.721 hook (zero stale 0769)
        for cfg in wf3h.B_NOSAMPLE_SKUS:
            self.assertLessEqual(len(cfg["msg_vi"]), 495, f"WF3H msg too long for {cfg['sku']}")
            self.assertIn("0789.350.721", cfg["msg_vi"])
            self.assertNotIn("0769", cfg["msg_vi"])
        # 4) All WF6 Affiliate IM templates must include live Zalo 0789.350.721 hook (zero stale 0769)
        for k, tpl in wf6.REPLY_TEMPLATES.items():
            self.assertIn("0789.350.721", tpl, f"WF6 template {k} missing passive Zalo hook!")
            self.assertNotIn("0769", tpl, f"WF6 template {k} still contains stale 0769 number!")

    def test_22_cdp_page_ready_captcha_and_wf3f_calm_pacing(self):
        # 1) WF3F calm-pacing & anti-CAPTCHA rate limits (Boss 2026-12-24 slow-and-steady rule)
        self.assertLessEqual(wf3f.DEFAULT_MAX_INSPECT, 10)
        self.assertGreaterEqual(wf3f.API_DELAY_SUGGEST_MS[0], 1000)
        self.assertGreaterEqual(wf3f.API_DELAY_FIND_MS[0], 1500)
        self.assertGreaterEqual(wf3f.API_DELAY_PROFILE_MS[0], 1000)
        self.assertGreaterEqual(wf3f.CREATOR_DETAIL_PAUSE_S[0], 7.0)
        self.assertLessEqual(wf3f.MAX_FIND_QUERIES_PER_RUN, 3)
        self.assertLessEqual(wf3f.MAX_PROFILE_PRECHECKS_PER_RUN, 20)
        self.assertGreaterEqual(wf3f.CAPTCHA_COOLDOWN_HOURS, 4)
        # RSI 2026-12-30 self-heal: hard wall-clock lock cap + AbortController fetch timeout + CDP auto-revive on retry
        self.assertLessEqual(wf3f.MAX_LOCK_WALL_S, 900)
        self.assertLessEqual(wf3f.FETCH_TIMEOUT_MS, 20000)
        wf3f_src = (ROOT / "workflows" / "wf3f_affiliate_zalo_harvester.py").read_text(encoding="utf-8")
        self.assertIn("new AbortController()", wf3f_src)
        self.assertIn("page.set_default_timeout(30000)", wf3f_src)
        self.assertNotIn("attempt {attempt}/3 failed", wf3f_src)

        # Cooldown helper blocks while active and releases after expiry
        in_cd, mins = wf3f._is_in_captcha_cooldown({"cooldown_until_ts": 2000.0}, now_ts=1000.0)
        self.assertTrue(in_cd)
        self.assertGreater(mins, 0)
        in_cd2, _ = wf3f._is_in_captcha_cooldown({"cooldown_until_ts": 500.0}, now_ts=1000.0)
        self.assertFalse(in_cd2)

        # 2) cdp_lock.wait_page_ready rejects grey skeleton loaders until they disappear
        class _FakePage:
            def __init__(self, states):
                self.url = "https://affiliate.tiktok.com/affiliate/creator/detail?cid=123"
                self._states = list(states)
                self._idx = 0
                self.waits = 0

            def wait_for_timeout(self, ms):
                self.waits += 1

            def evaluate(self, js, arg=None):
                st = self._states[min(self._idx, len(self._states) - 1)]
                if isinstance(arg, list):  # has_captcha check
                    return bool(st.get("captcha", False))
                self._idx += 1
                return st

        # Tick 1: grey skeleton visible -> must wait; Tick 2: real content loaded -> ready!
        pg_skel = _FakePage([
            {"captcha": False, "ready_state": "complete", "text_len": 40, "loading_only": False, "visible_loaders": 4, "sel_ok": True, "txt_ok": False},
            {"captcha": False, "ready_state": "complete", "text_len": 420, "loading_only": False, "visible_loaders": 0, "sel_ok": True, "txt_ok": True},
        ])
        r_ok = cdp_lock.wait_page_ready(pg_skel, ready_text_any=("样品分",), min_text_len=100, timeout_ms=5000, settle_ms=0, poll_ms=10)
        self.assertTrue(r_ok["ready"])
        self.assertFalse(r_ok["captcha"])
        self.assertGreaterEqual(pg_skel.waits, 1)

        # CAPTCHA popup must abort IMMEDIATELY without waiting for full timeout!
        pg_cap = _FakePage([{"captcha": True}])
        orig_log = cdp_lock._inline_rsi_log
        logged = []
        cdp_lock._inline_rsi_log = lambda *a, **kw: logged.append((a, kw))
        try:
            r_cap = cdp_lock.wait_page_ready(pg_cap, timeout_ms=10000, settle_ms=0, poll_ms=10, workflow="test_wf")
        finally:
            cdp_lock._inline_rsi_log = orig_log
        self.assertFalse(r_cap["ready"])
        self.assertTrue(r_cap["captcha"])
        self.assertEqual(pg_cap.waits, 0)
        self.assertEqual(len(logged), 1)
        self.assertEqual(logged[0][1]["category"], "CAPTCHA_RATE_LIMIT")

        # 3) WF0 schedule lowered wf3f to --max-inspect 8 & WF6 dropped wait_until="commit"
        wf0_src = (ROOT / "workflows" / "wf0_7x24_keepawake_watchdog.py").read_text(encoding="utf-8")
        self.assertIn('wf3f_affiliate_zalo_harvester.py"), "--cdp-port", "9223", "--max-inspect", "8"', wf0_src)
        wf6_src = (ROOT / "workflows" / "wf6_affiliate_inbox_and_followup.py").read_text(encoding="utf-8")
        self.assertNotIn('wait_until="commit"', wf6_src)
        # 4) RSI 2026-12-30: WF3F prunes bloated stale CDP 9223 tabs AND unwedges `bytedance://` iframes BEFORE connect_over_cdp
        wf3f_src = (ROOT / "workflows" / "wf3f_affiliate_zalo_harvester.py").read_text(encoding="utf-8")
        self.assertIn("def _prune_stale_cdp_tabs(", wf3f_src)
        self.assertIn("bytedance://", wf3f_src)
        self.assertIn("/json/new?about:blank", wf3f_src)
        self.assertIn("_prune_stale_cdp_tabs(cdp_port, keep_max=3", wf3f_src)
        self.assertIn("_prune_stale_cdp_tabs(cdp_port, keep_max=1, aggressive=True)", wf3f_src)
        # Unit-test unwedge flow with mocked urllib (verifies new clean anchor created BEFORE closing wedged pages!)
        import urllib.request as _ur
        import wf3f_affiliate_zalo_harvester as wf3f_mod
        calls = []
        class _FakeResp:
            def __init__(self, payload): self._p = payload
            def read(self): return json.dumps(self._p).encode("utf-8")
        def _fake_urlopen(req, timeout=3):
            u = req.full_url if hasattr(req, "full_url") else str(req)
            calls.append(u)
            if "/json/list" in u:
                return _FakeResp([
                    {"id": "W1", "type": "page", "url": "https://seller-vn.tiktok.com/affiliate/creator"},
                    {"id": "W2", "type": "page", "url": "https://affiliate.tiktok.com/affiliate/platform/homepage"},
                    {"id": "IF1", "type": "iframe", "url": "bytedance://dispatch_message/"},
                ])
            if "/json/new?about:blank" in u:
                return _FakeResp({"id": "NEW_CLEAN", "type": "page", "url": "about:blank"})
            return _FakeResp("Target is closing")
        orig_uopen = _ur.urlopen
        _ur.urlopen = _fake_urlopen
        try:
            n_closed = wf3f_mod._prune_stale_cdp_tabs(19993, keep_max=3, aggressive=False)
        finally:
            _ur.urlopen = orig_uopen
        self.assertEqual(n_closed, 2)
        self.assertTrue(any("/json/new?about:blank" in c for c in calls))
        self.assertLess(
            next(i for i, c in enumerate(calls) if "/json/new?about:blank" in c),
            next(i for i, c in enumerate(calls) if "/json/close/W1" in c),
        )

    def test_23_d_shop_hero_images_bind_real_1688_refs_and_remote_env_ready(self):
        # 1) L0 Anti-Hallucination Gate: EVERY D-shop Wave-2 product MUST bind an existing real 1688 reference photo!
        manifest_path = ROOT / "tri_agent_hub" / "shared_files" / "d_shop_jackcao_wave2_miaoshou" / "D店_jackcao_4款S+蓝海_上架包清单.json"
        if manifest_path.exists():
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(data.get("visual_alignment_rule"), "L0_1_TO_1_REAL_1688_REF_ANCHORED")
            self.assertEqual(len(data.get("products") or []), 4)
            for prod in data["products"]:
                ref_rel = prod.get("source_1688_ref_image") or ""
                self.assertTrue(ref_rel, f"Missing source_1688_ref_image for {prod.get('code')}!")
                self.assertTrue(prod.get("visual_alignment_verified"), f"Visual alignment not verified for {prod.get('code')}!")
                self.assertTrue((ROOT / ref_rel).exists(), f"Bound 1688 ref image missing on disk: {ref_rel}")
                hero_p = manifest_path.parent / (prod.get("hero_img") or "")
                self.assertTrue(hero_p.exists(), f"Hero image missing on disk: {hero_p}")
                if prod["code"] == "#N7":
                    self.assertNotIn("túi vải", (prod.get("title_vi") or "").lower(), "#N7 uses blue sliding box, NOT cloth pouch!")
                    self.assertIn("hộp đựng", (prod.get("title_vi") or "").lower())
        # 2) Antigravity Remote Agent cloud sandbox config files must exist
        req_remote = ROOT / "requirements-remote.txt"
        setup_sh = ROOT / "scripts" / "remote_env_setup.sh"
        self.assertTrue(req_remote.exists())
        self.assertTrue(setup_sh.exists())
        req_txt = req_remote.read_text(encoding="utf-8").lower()
        for pkg in ("pillow", "numpy", "openpyxl"):
            self.assertIn(pkg, req_txt)

    def test_24_no_background_9222_tab_storm(self):
        # 1) hub_web background cockpit sync must be >= 180 min default, run WF14 --offline on auto ticks, never auto-run WF18
        hub_src = (ROOT / "tri_agent_hub" / "hub_web.py").read_text(encoding="utf-8")
        self.assertIn('"interval_min": 180', hub_src)
        self.assertIn('wf14_cmd.append("--offline")', hub_src)
        self.assertNotIn('if reason == "manual" or plan_stale:', hub_src)
        # 2) WF13 must use single-tab cdp_lock + goto_and_wait_ready (ZERO 4-subprocess wait_until="commit" storm!)
        wf13_src = (ROOT / "workflows" / "wf13_daily_pnl.py").read_text(encoding="utf-8")
        self.assertIn('acquire_cdp_lock("WF13_DAILY_PNL"', wf13_src)
        self.assertIn("goto_and_wait_ready(", wf13_src)
        self.assertNotIn('wait_until="commit"', wf13_src)
        # 3) WF5 & WF0 must include nano_hair_remover_vn & volume_magic_comb_vn so pending queue never stalls in loop!
        wf5_src = (ROOT / "workflows" / "wf5_auto_creative_uploader.py").read_text(encoding="utf-8")
        wf0_src = (ROOT / "workflows" / "wf0_7x24_keepawake_watchdog.py").read_text(encoding="utf-8")
        for sku in ("nano_hair_remover_vn", "volume_magic_comb_vn"):
            self.assertIn(sku, wf5_src)
            self.assertIn(sku, wf0_src)

    def test_25_d_shop_daily5_home_scout_128_whitelist(self):
        enabled_map = wf_d5.load_enabled_home_cids()
        self.assertGreaterEqual(len(enabled_map), 100, "D-shop 128 enabled Home Supplies category whitelist missing!")
        self.assertGreaterEqual(len(wf_d5.HOME_BLUEOCEAN_SEEDS), 15)
        for seed in wf_d5.HOME_BLUEOCEAN_SEEDS:
            ok, why = wf_d5.validate_seed_in_enabled_128(seed, enabled_map)
            self.assertTrue(ok, f"Seed {seed['slug']} failed 128-whitelist check: {why}")
            # Verify every combo tier has valid break-even ROI under Wenhua ¥1.50/order!
            for sku_vi, qty, sell_vnd in seed["combo_skus"]:
                pnl = d_price.calc_d_shop_economics(cogs_1688_rmb=round(seed["est_cogs_rmb"] * qty, 2), sell_price_vnd=sell_vnd, domestic_ship_rmb=0.5)
                self.assertLessEqual(pnl["breakeven_roi"], 2.75, f"Unprofitable combo on {seed['slug']} / {sku_vi}: BE ROI={pnl['breakeven_roi']}")
        # Verify scheduled in WF0 starting 2026-12-25
        wf0_src = (ROOT / "workflows" / "wf0_7x24_keepawake_watchdog.py").read_text(encoding="utf-8")
        self.assertIn("wf_d_shop_daily5_home_scout.py", wf0_src)
        self.assertEqual(wf_d5.START_DATE_VN, "2026-12-25")


class TestVideoFactoryAndHalfCardQA(unittest.TestCase):
    """Locks down PIL alpha-blending integrity, dishcloth 1-layer rule, AI-clip ban, and SKU routing."""

    def test_08_wf29e_approved_themes_only_and_zero_alpha_black_holes(self):
        with tempfile.TemporaryDirectory() as td:
            for sku, packs in wf29e.HALF_CARD_PACKS.items():
                for pk in packs:
                    self.assertIn(
                        pk["theme"], wf29e.BOSS_APPROVED_THEMES,
                        f"Retired theme {pk['theme']} found in {sku}/{pk['id']} (only {wf29e.BOSS_APPROVED_THEMES} allowed!)",
                    )
                    out_png = Path(td) / f"{sku}_{pk['id']}.png"
                    wf29e.render_bottom_editorial_overlay(pk, out_png)
                    arr = np.asarray(Image.open(out_png).convert("RGBA"))
                    # Bottom card zone (y=850..1260) MUST have solid alpha=255 everywhere (zero alpha-erased black holes!)
                    bottom_alpha_min = int(arr[850:1260, :, 3].min())
                    self.assertEqual(bottom_alpha_min, 255, f"Alpha hole detected in {sku}/{pk['id']}/{pk['theme']} (min={bottom_alpha_min})")
                    # Top transparent zone (y=0..690) MUST stay 100% transparent so top 65% real video shows cleanly!
                    self.assertEqual(int(arr[0:690, :, 3].max()), 0)

    def test_09_dishcloth_never_claims_forbidden_2_lop_or_old_prices(self):
        for pk in wf29e.HALF_CARD_PACKS["dishcloth_zero_vn"]:
            blob = " ".join([pk["headline"], *pk["sublines"], *pk["beats"], pk["caption_vi"]]).lower()
            self.assertNotIn("2 lớp", blob, "L0 Violation: 1-layer dishcloth must NEVER claim '2 lớp'!")
            self.assertNotIn("13k", blob, "L0 Violation: disabled 5-pc 13K price detected!")
            self.assertNotIn("25k", blob, "L0 Violation: outdated 25K price detected!")

    def test_10_ai_clip_prefixes_always_blocked(self):
        for nm in ("muse_3lock_demo_01.mp4", "dirty_4080_02.mp4", "ai_hook_03.mp4", "wf26c_test.mp4"):
            self.assertTrue(nm.lower().startswith(wf29e.AI_PREFIXES))

    def test_11_wf17_sku_packs_resolve_new_hero_skus(self):
        k1, h1, _ = wf17_packs.resolve_sku_pack("nano_hair_remover_vn")
        k2, h2, _ = wf17_packs.resolve_sku_pack("volume_magic_comb_vn")
        k3, h3, _ = wf17_packs.resolve_sku_pack("bathroom_magic_eraser_vn")
        self.assertEqual(k1, "nano_hair_remover_vn")
        self.assertGreaterEqual(len(h1), 3)
        self.assertEqual(k2, "volume_magic_comb_vn")
        self.assertGreaterEqual(len(h2), 3)
        self.assertEqual(k3, "bathroom_magic_eraser_vn")
        self.assertGreaterEqual(len(h3), 6)

    def test_12_07b_auditor_recognizes_new_beauty_skus_and_half_card_mode(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("aud07b", ROOT / "engine" / "07b_funnel_director_auditor.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        cat_n8, _ = mod.resolve_category_rulepack("nano_hair_remover_vn")
        cat_06, _ = mod.resolve_category_rulepack("volume_magic_comb_vn")
        self.assertEqual(cat_n8, "beauty_personal_care")
        self.assertEqual(cat_06, "beauty_personal_care")

    def test_14_rsi_persistent_clip_blacklist_blocks_across_all_factories(self):
        with tempfile.TemporaryDirectory() as td:
            bl = Path(td) / "rsi_bl.json"
            clip_ledger.blacklist_clip(
                "volume_magic_comb_vn",
                source_prefix="wf24_facebook_ads_1838760946669479",
                reason="wrong_product_kitchen_pots_and_phone",
                path=bl,
            )
            hit, why = clip_ledger.is_rsi_blacklisted_clip(
                "volume_magic_comb_vn",
                Path("wf24_facebook_ads_1838760946669479_01.mp4"),
                path=bl,
            )
            self.assertTrue(hit)
            self.assertIn("kitchen_pots", why)
            # Clean unrelated clip must NOT be blocked
            hit_ok, _ = clip_ledger.is_rsi_blacklisted_clip(
                "volume_magic_comb_vn",
                Path("wf24b_fm_seed_7700513970427366662_04.mp4"),
                path=bl,
            )
            self.assertFalse(hit_ok)

    def test_15_rsi_audit_veto_strike_auto_quarantines_repeat_offender(self):
        with tempfile.TemporaryDirectory() as td:
            bl = Path(td) / "rsi_bl_strike.json"
            clips = [{"path": Path(td) / "bad_yellow_sponge_01.mp4"}, {"path": Path(td) / "good_eraser_02.mp4"}]
            # 1st strike -> tracked, NOT yet permanently banned
            b1 = clip_ledger.record_audit_veto_strike(
                "bathroom_magic_eraser_vn", clips, [{"code": "WRONG_PRODUCT"}],
                bad_frames=[1, 2], video_file="v1.mp4", strike_threshold=2, path=bl,
            )
            self.assertEqual(b1, [])
            self.assertFalse(clip_ledger.is_rsi_blacklisted_clip("bathroom_magic_eraser_vn", clips[0]["path"], path=bl)[0])
            # 2nd strike -> auto-quarantined permanently!
            b2 = clip_ledger.record_audit_veto_strike(
                "bathroom_magic_eraser_vn", clips, [{"code": "WRONG_PRODUCT"}],
                bad_frames=[1, 2], video_file="v2.mp4", strike_threshold=2, path=bl,
            )
            self.assertEqual(b2, ["bad_yellow_sponge_01.mp4"])
            self.assertTrue(clip_ledger.is_rsi_blacklisted_clip("bathroom_magic_eraser_vn", clips[0]["path"], path=bl)[0])
            self.assertFalse(clip_ledger.is_rsi_blacklisted_clip("bathroom_magic_eraser_vn", clips[1]["path"], path=bl)[0])

    def test_26_cdp_bg_loader_grace_and_rsi_msg_dedup(self):
        """RSI self-heal (2026-12-24):
        1) Volatile ms/loaders/text_len/query-strings hash to ONE RSI fingerprint (no 33x alert spam).
        2) wait_page_ready distinguishes hard blocking_masks (must keep waiting) from permanent
           background sidebar loaders (returns ready='ok_with_bg_loaders' once target text stabilizes)."""
        from unittest.mock import patch

        fp1 = rsi.make_fingerprint(
            "wf6_affiliate",
            "overview",
            "PAGE_LOAD_TIMEOUT",
            "PAGE_LOAD_TIMEOUT",
            "wf6:overview",
            "Page not ready after 25578ms (loaders=4, text_len=1669, url=https://seller-vn.tiktok.com/affiliate/platform/homepage?shop_region=VN&shop_id=111)",
        )
        fp2 = rsi.make_fingerprint(
            "wf6_affiliate",
            "overview",
            "PAGE_LOAD_TIMEOUT",
            "PAGE_LOAD_TIMEOUT",
            "wf6:overview",
            "Page not ready after 25092ms (loaders=3, text_len=1809, url=https://seller-vn.tiktok.com/affiliate/platform/homepage?shop_region=VN&shop_id=222)",
        )
        self.assertEqual(fp1, fp2)

        import cdp_lock

        class _MockPage:
            url = "https://seller-vn.tiktok.com/affiliate/platform/homepage?shop_region=VN"

            def __init__(self, blocking_masks: int):
                self.blocking_masks = blocking_masks

            def evaluate(self, script, arg=None):
                if isinstance(arg, list):
                    return False  # has_captcha -> False
                return {
                    "ready_state": "complete",
                    "text_len": 1680,
                    "loading_only": False,
                    "visible_loaders": 3,
                    "blocking_masks": self.blocking_masks,
                    "sel_ok": True,
                    "txt_ok": True,
                }

            def wait_for_timeout(self, ms):
                pass

        # Case A: 3 background loaders + 0 blocking masks + stabilized target text -> ready!
        fake_clock = [1000.0]

        def _tick():
            fake_clock[0] += 2.2
            return fake_clock[0]

        with patch.object(cdp_lock.time, "time", side_effect=_tick):
            res_ok = cdp_lock.wait_page_ready(
                _MockPage(blocking_masks=0),
                ready_text_any=("联盟",),
                min_text_len=100,
                timeout_ms=25000,
                settle_ms=0,
                poll_ms=1,
            )
        self.assertTrue(res_ok["ready"])
        self.assertEqual(res_ok["reason"], "ok_with_bg_loaders")

        # Case B: Hard blocking_masks=1 MUST still block (never falsely ready!)
        fake_clock2 = [2000.0]

        def _tick2():
            fake_clock2[0] += 6.0
            return fake_clock2[0]

        with patch.object(cdp_lock.time, "time", side_effect=_tick2), patch.object(cdp_lock, "_inline_rsi_log"):
            res_blk = cdp_lock.wait_page_ready(
                _MockPage(blocking_masks=1),
                ready_text_any=("联盟",),
                min_text_len=100,
                timeout_ms=15000,
                settle_ms=0,
                poll_ms=1,
            )
        self.assertFalse(res_blk["ready"])
        self.assertEqual(res_blk["reason"], "timeout_not_ready")

    def test_27_bcd_daily_briefing_aggregator_clean_and_zero_ads_c_shop(self):
        """Permanent gate for 12:00 & 17:00 B/C/D daily operational briefing aggregator."""
        import wf_bcd_daily_briefing as bcd

        rep = bcd.generate_briefing(day="2026-12-24", slot="evening", write_files=False)
        self.assertEqual(rep["b_shop"]["shop_alias"], "B店")
        self.assertEqual(rep["c_shop"]["shop_alias"], "C店")
        self.assertEqual(rep["d_shop"]["shop_alias"], "D店")
        self.assertFalse(rep["c_shop"]["ads_touched"])
        md = rep["markdown"]
        for req in ("B店", "C店", "D店", "Zalo", "12:00" if rep["slot"] == "noon" else "17:00"):
            self.assertIn(req, md)
        self.assertIn("Kim Cát Tâm Điện", md)
        self.assertIn("Góc Nhà Của Nàng", md)
        self.assertIn("jackcao", md)

    def test_28_zalo_daemon_link_shop_polite_and_sidebar_fp_dedup(self):
        """RSI self-heal (2026-12-24 21:15):
        1) 'bạn gửi giúp mình link của shop để mình xem trc nhé' MUST trigger matched_links [1..6].
        2) 'Vâng ạ' / 'Dạ vâng ạ' MUST be ignored as polite acknowledgement (0 unmatched RSI spam).
        3) Volatile Zalo sidebar timestamps ('15 phút' vs '2 giờ') MUST hash to the exact same fp_side."""
        import gncn_zalo_instant_reply_daemon as zdaemon

        act1, reply1, nums1 = zdaemon._classify_and_build_reply(
            "Thuỷ Đỗ",
            "bạn gửi giúp mình link của shop để mình xem trc nhé 18:41 /-strong /-heart",
            {"matched_links_sent": {}},
        )
        self.assertEqual(act1, "matched_links")
        self.assertEqual(nums1, [1, 2, 3, 4, 5, 6])
        self.assertIn("https://", reply1)

        for polite in ("Vâng ạ 15:48 /-strong /-heart", "Dạ vâng ạ", "Ok shop ạ!"):
            act_p, reply_p, _ = zdaemon._classify_and_build_reply("Huyen Nguyen", polite, {"matched_links_sent": {}})
            self.assertEqual(act_p, "ignore_polite", f"Failed polite match for: {polite}")
            self.assertEqual(reply_p, "")

        fp_a = zdaemon._normalize_sidebar_fp("Huyen Nguyen", "Vâng ạ 15 phút")
        fp_b = zdaemon._normalize_sidebar_fp("Huyen Nguyen", "Vâng ạ 2 giờ")
        self.assertEqual(fp_a, fp_b)

    def test_29_high_velocity_b_c_video_vault_bilingual_wf3h_and_zalo_buffer(self):
        """Boss 7-point velocity upgrade (2026-12-24 22:50):
        1) B-shop video daily quota >= 30/SKU across 7 SKUs with strict anti-dedup.
        2) C-shop E-drive video vault factory produces 30/SKU reserve videos with ads_touched=False & enqueued_to_ads=False.
        3) Bilingual ZH+EN Creator level / Batch invite selectors in WF3 & WF3H (unlocking 700-800/day).
        4) WF31 Zalo add_friend_batch uses 3x candidate buffer so skipped invalid numbers never starve daily 20-25 adds."""
        q_cfg = json.loads((ROOT / "config" / "video_daily_quota.json").read_text(encoding="utf-8"))
        per_sku = q_cfg.get("per_sku_daily_quota") or {}
        self.assertGreaterEqual(len(per_sku), 7)
        for sku, meta in per_sku.items():
            self.assertGreaterEqual(int(meta.get("daily_quota") or 0), 30, f"{sku} daily_quota < 30")

        import wf_c_shop_video_vault_factory as cvault
        from unittest.mock import patch
        fake_ammo = {"safe_videos_now": 5, "auto_brake": False, "virgin_clips": 50, "cooldown_clips": 0, "retired_clips": 0, "total_unique_clips": 50}
        with tempfile.TemporaryDirectory() as td, patch.object(cvault.clip_ledger, "get_sku_ammo_health", return_value=fake_ammo):
            st = cvault.run_vault_wave(max_skus=2, slots_per_sku=2, target_per_sku=30, dry_run=True, vault_root=Path(td))
            self.assertFalse(st["ads_touched"])
            self.assertFalse(st["enqueued_to_ads"])
            self.assertEqual(st["target_per_sku"], 30)
            self.assertGreaterEqual(len(st["per_sku_counts"]), 6)

        wf3_src = (ROOT / "workflows" / "wf3_auto_affiliate_outreach.py").read_text(encoding="utf-8")
        self.assertIn("Creator level", wf3_src)
        self.assertIn("batch invite", wf3_src.lower())
        self.assertIn("Previously invited", wf3_src)

        wf3h_src = (ROOT / "workflows" / "wf3h_b_nosample_daily_wave.py").read_text(encoding="utf-8")
        self.assertIn("Batch invite", wf3h_src)
        self.assertIn("oval_face_sponge_vn", wf3h_src)
        self.assertIn("laptop_stand_mini_vn", wf3h_src)
        self.assertNotIn("text=创建新邀请, text=", wf3h_src, "Invalid Playwright comma-separated text= selector!")
        self.assertNotIn("button:text-is('发送'),", wf3h_src, "Use regex filter instead of comma-separated :text-is()")

        wf22b_src = (ROOT / "workflows" / "wf22b_fastmoss_blueocean_5wave.py").read_text(encoding="utf-8")
        self.assertNotIn('"普通会员"', wf22b_src, "Free tier '普通会员' must not be treated as paid VIP badge")
        self.assertIn("mark_resolved", wf22b_src)

        wf31_src = (ROOT / "workflows" / "wf31_zalo_web_koc_cs.py").read_text(encoding="utf-8")
        self.assertIn("fetch_limit = max(remaining_quota * 3", wf31_src)

        wf0_src = (ROOT / "workflows" / "wf0_7x24_keepawake_watchdog.py").read_text(encoding="utf-8")
        self.assertIn("wf_c_shop_video_vault", wf0_src)
        self.assertIn('"--batch-size", "50"', wf0_src)
        self.assertIn("multi_framework", wf0_src)

    def test_30_four_pillar_scaleup_and_b_shop_weak_video_auto_culler(self):
        """Boss 4-pillar '开干' directive (2026-12-24 23:21):
        1) B-shop WF3H expanded to 12 staggered hourly waves (1,200/day capacity) with 3h CAPTCHA cooldown.
        2) D-shop daily 5-SKU pure Home Supplies scout wired at 09:20 VN.
        3) C-shop A-creator outreach paced at 4x22 = 88/day (clears ~255 remaining in 3 days safely <=25/wave, 0 Ads touch).
        4) B-shop daily weak-video auto-culler (WF19F) culls 2-day 0-conv & ROI<2.2 creatives while protecting cold-start,
           winners, min_keep_per_sku>=10 floor, Codex campaigns, and NEVER touching C-shop!"""
        wf0_src = (ROOT / "workflows" / "wf0_7x24_keepawake_watchdog.py").read_text(encoding="utf-8")
        self.assertIn("range(8, 20)", wf0_src, "WF3H must be scheduled for 12 hourly waves (08:30..19:30 VN)")
        self.assertIn("wf_c_a_outreach_4x", wf0_src)
        self.assertIn('"--max-creators", "35"', wf0_src)
        self.assertIn("wf_d_shop_daily5_home", wf0_src)
        self.assertIn("wf19f_b_weak_video_cull", wf0_src)

        wf3h_src = (ROOT / "workflows" / "wf3h_b_nosample_daily_wave.py").read_text(encoding="utf-8")
        self.assertIn("captcha_cooldown_until_ts", wf3h_src)

        import wf19f_b_shop_weak_video_culler as wf19f
        # Build synthetic 13-video pool for 1 SKU so min_keep_per_sku=10 allows up to 3 culls
        rows = [
            # 1) 2-day consecutive 0-order creative -> MUST CULL
            {"sku": "dishcloth_zero_vn", "product_id": "1738679748299097486", "item_id": "id_2day_zero", "source_type": "官号自产(0%佣)", "explore_status": "探索中", "impressions": 300, "clicks": 5, "cost_vnd": 0, "orders": 0, "gmv_vnd": 0, "roi": 0.0, "ctr_pct": 1.67},
            # 2) Paid ROI < 2.2 bleed -> MUST CULL
            {"sku": "dishcloth_zero_vn", "product_id": "1738679748299097486", "item_id": "id_low_roi", "source_type": "官号自产(0%佣)", "explore_status": "已探索", "impressions": 1200, "clicks": 15, "cost_vnd": 50000, "orders": 1, "gmv_vnd": 70000, "roi": 1.4, "ctr_pct": 1.25},
            # 3) Cold-start video (<250 impr, 0 spend) -> MUST PROTECT
            {"sku": "dishcloth_zero_vn", "product_id": "1738679748299097486", "item_id": "id_cold_start", "source_type": "官号自产(0%佣)", "explore_status": "探索中", "impressions": 40, "clicks": 1, "cost_vnd": 0, "orders": 0, "gmv_vnd": 0, "roi": 0.0, "ctr_pct": 2.5},
            # 4) Day-1 0-order (not explored low-CTR) -> WATCHLIST_DAY1 (not culled yet!)
            {"sku": "dishcloth_zero_vn", "product_id": "1738679748299097486", "item_id": "id_day1_watch", "source_type": "官号自产(0%佣)", "explore_status": "探索中", "impressions": 280, "clicks": 6, "cost_vnd": 0, "orders": 0, "gmv_vnd": 0, "roi": 0.0, "ctr_pct": 2.14},
        ]
        # Add 9 healthy winners so total=13 (>=10 floor)
        for k in range(9):
            rows.append({
                "sku": "dishcloth_zero_vn", "product_id": "1738679748299097486", "item_id": f"id_win_{k}",
                "source_type": "官号自产(0%佣)", "explore_status": "已探索", "impressions": 900, "clicks": 25,
                "cost_vnd": 40000, "orders": 4, "gmv_vnd": 140000, "roi": 3.5, "ctr_pct": 2.78,
            })
        prev_ledger = {
            "items": {
                "id_2day_zero": {"last_seen_day": "2026-12-23", "consecutive_zero_order_days": 1, "status": "WATCHLIST_DAY1"}
            }
        }
        res = wf19f.evaluate_creative_survival(rows, prev_ledger, today_vn="2026-12-24")
        self.assertFalse(res["ads_touched_c_shop"])
        culled_ids = {x["item_id"] for x in res["culled_items"]}
        self.assertIn("id_2day_zero", culled_ids)
        self.assertIn("id_low_roi", culled_ids)
        self.assertNotIn("id_cold_start", culled_ids)
        self.assertNotIn("id_day1_watch", culled_ids)
        self.assertEqual(res["totals"]["winners"], 9)
        self.assertEqual(res["totals"]["watchlist_day1"], 1)

    def test_31_rsi_normalize_volatile_occurrence_counts(self):
        """Meta-RSI fix (2026-12-25 00:15): sliding-window hit counts ('3 times' vs '7 times')
        must normalize to one deterministic fingerprint so open_green_count never duplicates."""
        fp3 = rsi.make_fingerprint("video_factory_07b", "recurring_l0_audio_visual_mismatch", "CLIP_QA_REJECT", "CLIP_QA_REJECT", "loc", "07b Auditor triggered AUDIO_VISUAL_MISMATCH 3 times in last 40 renders")
        fp7 = rsi.make_fingerprint("video_factory_07b", "recurring_l0_audio_visual_mismatch", "CLIP_QA_REJECT", "CLIP_QA_REJECT", "loc", "07b Auditor triggered AUDIO_VISUAL_MISMATCH 7 times in last 40 renders")
        self.assertEqual(fp3, fp7)

    def test_32_half_card_top65_motion_roi_c_vault_dir_and_all6_c_sku_packs(self):
        """RSI 03:15 self-heal (2026-12-25):
        1) 07b L1 gate evaluates half_card_remix motion on top 65% real video ROI (static bottom 35% card never causes false static_0_1s_motion!).
        2) C-shop E-drive video vault scans `half_card_v1` (where wf29e outputs live).
        3) All 6 C-shop SKUs resolve to their OWN dedicated Vietnamese script packs (NEVER falling back to dishcloth_zero_vn!)."""
        aud_src = (ROOT / "engine" / "07b_funnel_director_auditor.py").read_text(encoding="utf-8")
        self.assertIn('render_mode == "half_card_remix"', aud_src)
        self.assertIn("f0.shape[0] * 0.65", aud_src)

        cv_src = (ROOT / "workflows" / "wf_c_shop_video_vault_factory.py").read_text(encoding="utf-8")
        self.assertIn('"half_card_v1"', cv_src)

        import wf17_sku_packs as packs
        import wf_c_shop_video_vault_factory as cvault
        import wf24b_multiregion_shot_harvester as wf24b
        import wf24d_500_raw_video_factory as wf24d
        for cfg in cvault.C_SHOP_VAULT_SKUS:
            sku = cfg["sku"]
            k, hooks, promo = packs.resolve_sku_pack(sku)
            self.assertNotEqual(k, "dishcloth_zero_vn", f"C-shop SKU {sku} wrongly fell back to dishcloth_zero_vn!")
            self.assertGreaterEqual(len(hooks), 2, f"{sku} missing dedicated VN hook packs!")
            self.assertTrue(promo.get("title"), f"{sku} missing promo card spec!")
            self.assertTrue((ROOT / "products" / sku / "product_identity.png").exists(), f"Missing product_identity.png for {sku}!")
            self.assertIn(sku, wf24b.MULTIREGION_PROFILES, f"{sku} missing from wf24b MULTIREGION_PROFILES!")
            self.assertIn(sku, wf24d.ALL_8_HERO_SKUS, f"{sku} missing from wf24d ALL_8_HERO_SKUS!")

    def test_33_zalo_missing_link_resend_and_wf29e_l1_fail_logging(self):
        """RSI 12:15 self-heal (2026-12-25):
        1) Creator saying 'Mình ko nhận được link nào đâu ạ' MUST resend all 6 links + @ID invite fallback even if previously sent!
        2) wf29e logs exact l1_fails into RSI telemetry so distinct L1 gates never collide on one fingerprint."""
        import gncn_zalo_instant_reply_daemon as zdaemon
        act, reply, nums = zdaemon._classify_and_build_reply(
            "Thuỷ Đỗ",
            "Mình ko nhận được link nào đâu ạ",
            {"matched_links_sent": {"Thuỷ Đỗ": {"nums": [1, 2, 3, 4, 5, 6]}}},
        )
        self.assertEqual(act, "matched_links")
        self.assertEqual(nums, [1, 2, 3, 4, 5, 6])
        self.assertIn("1739316723105105369", reply)
        self.assertIn("@ID", reply)

        wf29e_src = (ROOT / "workflows" / "wf29e_half_card_remix_studio.py").read_text(encoding="utf-8")
        self.assertIn("l1={l1_fails}", wf29e_src)

    def test_34_d_shop_4home_1to1_fidelity_and_crossborder_cid_guard(self):
        """D-shop 2026-12-25 autonomous 4-SKU Home Supplies launch + RSI cross-border CID guard:
        1) Cross-border warehouse-yk restricted CID `600458` is blocked in wf_d_shop_daily5_home_scout.CROSSBORDER_RESTRICTED_CIDS.
        2) All 4 live Home SKUs in 2026-12-25 manifest bind real 1688 offer IDs, real on-disk 1688 ref photos,
           verified 1:1 V5 hero images, and live TikTok product IDs (with bogus tuning-fork 693130632786 purged)."""
        import wf_d_shop_daily5_home_scout as d5

        self.assertIn("600458", d5.CROSSBORDER_RESTRICTED_CIDS)
        for seed in d5.HOME_BLUEOCEAN_SEEDS:
            self.assertNotIn(str(seed.get("cid")), d5.CROSSBORDER_RESTRICTED_CIDS, f"Seed {seed['slug']} uses restricted CB CID!")

        pack_json = ROOT / "tri_agent_hub" / "shared_files" / "d_shop_daily5_home_packs" / "2026-12-25" / "D店_每日5款纯家居选品_2026-12-25.json"
        data = json.loads(pack_json.read_text(encoding="utf-8"))
        prods = data.get("products") or []
        self.assertEqual(len(prods), 4)
        for p in prods:
            self.assertNotEqual(str(p.get("offer_id_1688")), "693130632786", "Bogus tuning-fork 1688 ID must be purged!")
            self.assertTrue(str(p.get("offer_id_1688") or "").isdigit(), f"Missing real 1688 offer ID on {p.get('slug')}")
            self.assertTrue(str(p.get("tiktok_product_id") or "").startswith("1739"), f"Missing live TikTok PID on {p.get('slug')}")
            ref_rel = p.get("source_1688_ref_image") or ""
            hero_rel = p.get("v5_hero_image") or ""
            self.assertTrue(ref_rel and (ROOT / ref_rel).exists(), f"Missing real 1688 ref file: {ref_rel}")
            self.assertTrue(hero_rel and (ROOT / hero_rel).exists(), f"Missing V5 hero file: {hero_rel}")

    def test_35_kimcat_b_affiliate_turbo_extension_and_api_guard(self):
        """Boss directive (2026-12-25 14:23): custom zero-cost B-shop Affiliate Turbo Chrome Extension + WF3H Turbo API.
        Verifies MV3 manifest/MAIN-world bridge, strict B-shop lock (C-shop 7495154641057121753 HARD-REJECTED),
        29,000+ local cross-channel dedup bridge, zero-free-sample lock, and CAPTCHA circuit-breaker."""
        ext_dir = ROOT / "chrome_extensions" / "kimcat_b_affiliate_turbo"
        manifest = json.loads((ext_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest.get("manifest_version"), 3)
        cs = manifest.get("content_scripts") or []
        self.assertTrue(any(c.get("world") == "MAIN" and "main_bridge.js" in (c.get("js") or []) for c in cs))
        for fname in ("background.js", "main_bridge.js", "content.js", "panel.css", "icons/icon128.png"):
            self.assertTrue((ext_dir / fname).exists(), f"Missing extension asset: {fname}")

        main_js = (ext_dir / "main_bridge.js").read_text(encoding="utf-8")
        self.assertIn("7494953502464379278", main_js)
        self.assertIn("7495154641057121753", main_js)
        self.assertIn("hasDomCaptcha", main_js)
        self.assertIn("/api/v1/oec/affiliate/seller/invitation_group/create", main_js)
        self.assertIn("target_ads_commission", main_js)

        import b_affiliate_turbo_bridge as bridge
        ok_c, _ = bridge.validate_b_shop_only("7495154641057121753")
        self.assertFalse(ok_c, "C-shop MUST be strictly blocked by B-shop Turbo bridge!")
        self.assertFalse(bridge.get_bootstrap("7495154641057121753").get("ok"))

        boot_b = bridge.get_bootstrap("7494953502464379278")
        self.assertTrue(boot_b.get("ok"))
        self.assertGreaterEqual(len(boot_b.get("skus") or []), 7)
        self.assertGreater(int(boot_b.get("known_total_unique") or 0), 1000)

        wf3h_src = (ROOT / "workflows" / "wf3h_b_nosample_daily_wave.py").read_text(encoding="utf-8")
        self.assertIn("_run_turbo_api_batch", wf3h_src)
        self.assertIn("has_free_sample: false", wf3h_src)

    def test_36_b_shop_4track_weighted_outreach_and_monday_lv58_sniper(self):
        """Boss directive (2026-12-25 15:03): Deploy B-shop 4-Track Outreach System:
        1) All 8 B-shop SKUs (incl. #04 PU applicator 1739046736000812430) with 2:1 priority weight for gap SKUs (#N8/#06/#01B/#04).
        2) Track 2 staggered precision boosters (09:05 / 14:05 / 19:50 VN = +600/day -> 1,800/day total) wired in WF0.
        3) Track 3 Monday 09:15 VN Lv.5-8 golden quota sniper strictly pulls from curated A-shop/competitor pools."""
        import wf3h_b_nosample_daily_wave as wf3h

        pids = {s["pid"] for s in wf3h.B_NOSAMPLE_SKUS}
        self.assertEqual(len(wf3h.B_NOSAMPLE_SKUS), 10)
        self.assertIn("1739046736000812430", pids, "#04 PU applicator must be included in B_NOSAMPLE_SKUS")
        self.assertIn("1739046797641680270", pids, "#14 Crevice brush must be included in B_NOSAMPLE_SKUS")
        self.assertIn("1739412889486132622", pids, "#07 Y-peeler must be included in B_NOSAMPLE_SKUS")
        self.assertEqual(len(wf3h.B_WEIGHTED_ROTATION), 16, "6 arrived new SKUs x2 + 4 core SKUs x1 = 16 weighted slots")
        n8_slots = sum(1 for x in wf3h.B_WEIGHTED_ROTATION if x["sku"] == "nano_hair_remover_vn")
        dc_slots = sum(1 for x in wf3h.B_WEIGHTED_ROTATION if x["sku"] == "dishcloth_zero_vn")
        self.assertEqual(n8_slots, 2)
        self.assertEqual(dc_slots, 1)
        self.assertIsNotNone(wf3h._resolve_target_sku("auto_evening"))
        self.assertGreater(len(wf3h._load_precision_lv58_targets()), 100)

        wf0_src = (ROOT / "workflows" / "wf0_7x24_keepawake_watchdog.py").read_text(encoding="utf-8")
        for jid in ("wf3h_b_boost_n8_am", "wf3h_b_boost_06_pm", "wf3h_b_boost_eve", "wf3h_b_monday_lv58_sniper"):
            self.assertIn(jid, wf0_src, f"Missing scheduled job {jid} in WF0 watchdog!")

    def test_37_wf0_nosample_4track_never_blocked_by_pause_flag_and_zalo_intents(self):
        """RSI 15:15 self-heal (2026-12-25):
        1) Legacy `wf3_outreach_paused.flag` MUST NEVER block Boss-approved B-shop zero-sample 15%+7% 4-track jobs
           (`wf3h_b_*` must never appear in wf0.OUTREACH_CRON_JOBS).
        2) Zalo 15s daemon must recognize bare TikTok handles after 'em gửi nhé' (e.g. 'piggyshop_05') and shop
           confirmation questions ('Cửa hàng của shop đây phai k ạ')."""
        import wf0_7x24_keepawake_watchdog as wf0
        import gncn_zalo_instant_reply_daemon as zdaemon

        overlap = wf0.OUTREACH_CRON_JOBS & wf0.B_NOSAMPLE_4TRACK_JOBS
        self.assertEqual(overlap, set(), f"Zero-sample 4-track jobs wrongly blocked by OUTREACH_CRON_JOBS: {overlap}")
        self.assertIn("wf3h_b_boost_06_pm", wf0.B_NOSAMPLE_4TRACK_JOBS)

        act1, rep1, _ = zdaemon._classify_and_build_reply("Nguyễn Mai Sương", "Dạ em gửi nhé piggyshop_05", {})
        self.assertEqual(act1, "confirm_review")
        self.assertIn("duyệt mẫu", rep1)

        act2, rep2, nums2 = zdaemon._classify_and_build_reply("Hằng", "Cửa hàng của shop đây phai k ạ", {})
        self.assertEqual(act2, "matched_links")
        self.assertEqual(nums2, [1, 2, 3, 4, 5, 6])
        self.assertIn("Góc Nhà Của Nàng", rep2)

    def test_38_b_shop_14d_expiry_and_5lock_zombie_plan_cleaner(self):
        """Boss approved (2026-12-25 15:44): prevent hitting TikTok's 1,000 active target-invitation ceiling:
        1) New B-shop zero-sample invitations expire in 14 days (both WF3H & Chrome extension).
        2) wf3h_b_zombie_plan_cleaner hard-locks B-shop (blocks C-shop), protects ANY plan with accepted/posted/
           sample/sales or age<14d, verifies server-side 0-impact relation guard, and is scheduled in WF0."""
        import wf3h_b_nosample_daily_wave as wf3h
        import wf3h_b_zombie_plan_cleaner as zc
        import wf0_7x24_keepawake_watchdog as wf0

        self.assertEqual(wf3h.INVITATION_EXPIRY_DAYS, 14)
        ext_content = (ROOT / "chrome_extensions" / "kimcat_b_affiliate_turbo" / "content.js").read_text(encoding="utf-8")
        ext_main = (ROOT / "chrome_extensions" / "kimcat_b_affiliate_turbo" / "main_bridge.js").read_text(encoding="utf-8")
        self.assertIn("expiry_days: 14", ext_content)
        self.assertIn("p.expiry_days || 14", ext_main)

        ok_c, _ = zc.validate_b_shop_only("7495154641057121753")
        self.assertFalse(ok_c, "C-shop MUST be hard-blocked in zombie cleaner!")
        ok_b, _ = zc.validate_b_shop_only("7494953502464379278")
        self.assertTrue(ok_b)

        now_ms = 1_800_000_000_000.0
        d16_ms = now_ms - 16.0 * 86_400_000.0
        d5_ms = now_ms - 5.0 * 86_400_000.0
        # Pure 16d zombie -> eligible
        elig, _ = zc.is_pure_zombie_plan({"group_status": 1, "start_time": str(int(d16_ms)), "creator_added_cnt": 0, "creator_posted_cnt": 0, "sample_detail": {"apply_total": 0}, "product_list": [{"item_sold": "0"}]}, now_ms)
        self.assertTrue(elig)
        # Accepted creator >= 1 -> MUST PROTECT
        self.assertFalse(zc.is_pure_zombie_plan({"group_status": 1, "start_time": str(int(d16_ms)), "creator_added_cnt": 1, "creator_posted_cnt": 0}, now_ms)[0])
        # Sample request >= 1 -> MUST PROTECT
        self.assertFalse(zc.is_pure_zombie_plan({"group_status": 1, "start_time": str(int(d16_ms)), "creator_added_cnt": 0, "sample_detail": {"apply_total": 1}}, now_ms)[0])
        # Age < 14d -> MUST PROTECT
        self.assertFalse(zc.is_pure_zombie_plan({"group_status": 1, "start_time": str(int(d5_ms)), "creator_added_cnt": 0}, now_ms)[0])
        # Server relation check guard
        self.assertTrue(zc.is_server_relation_safe({"code": 0, "has_bind_relation": False, "has_active_sample_request": False, "impact_creator_cnt": 0, "impact_product_cnt": 0})[0])
        self.assertFalse(zc.is_server_relation_safe({"code": 0, "has_bind_relation": True, "has_active_sample_request": False, "impact_creator_cnt": 0, "impact_product_cnt": 0})[0])
        self.assertFalse(zc.is_server_relation_safe({"code": 0, "has_bind_relation": False, "has_active_sample_request": True, "impact_creator_cnt": 0, "impact_product_cnt": 0})[0])
        # Scheduled in WF0 & not blocked by legacy pause flag
        self.assertIn("wf3h_b_zombie_cleaner", wf0.B_NOSAMPLE_4TRACK_JOBS)
        self.assertNotIn("wf3h_b_zombie_cleaner", wf0.OUTREACH_CRON_JOBS)

    def test_39_wf5_c_vault_hard_isolation_and_pu_lotion_b_shop_mapping(self):
        """Boss audit (2026-12-25 16:24):
        1) WF5 must hard-block ANY C-shop E-drive reserve vault path (`07_C_Shop_GocNha_Reserve_Vault` / `C_VAULT_`).
        2) B-shop `#04 PU涂抹扑` (`1739046736000812430`) must be wired into WF5 SKU_PRODUCT_MAP, video_daily_quota.json, and WF0."""
        import wf5_auto_creative_uploader as wf5
        import wf0_7x24_keepawake_watchdog as wf0

        self.assertTrue(wf5.is_forbidden_c_vault_path(r"E:\TK_Video_Asset_Center\07_C_Shop_GocNha_Reserve_Vault\nano_hair_remover_vn\C_VAULT_v3_demo.mp4"))
        self.assertTrue(wf5.is_forbidden_c_vault_path(r"D:\tmp\C_VAULT_halfcard_test.mp4"))
        self.assertFalse(wf5.is_forbidden_c_vault_path(r"D:\tk视频工作站\products\nano_hair_remover_vn\half_card_v1\hc_hc_n01_painless_coral.mp4"))

        self.assertIn("pu_lotion_applicator_vn", wf5.SKU_PRODUCT_MAP)
        self.assertEqual(wf5.SKU_PRODUCT_MAP["pu_lotion_applicator_vn"]["product_id"], "1739046736000812430")
        self.assertIn("pu_lotion_applicator_vn", wf0.CORE4_SKUS)

        qcfg = json.loads((ROOT / "config" / "video_daily_quota.json").read_text(encoding="utf-8"))
        self.assertIn("pu_lotion_applicator_vn", qcfg.get("per_sku_daily_quota") or {})

    def test_40_new_sku_roi_3to4_floor_and_6framework_video_diversification(self):
        """Boss directive (2026-12-25 16:38):
        1) New-SKU GMV Max ROI floor >= 3.0 (prevent ROI 2.x losses).
        2) Fix WF17B rc=2 bug (`multi_framework` must map to valid wf17 CLI modes), cap half-card <= 30%
           (alternating waves max 1), and equip #N8/#06/#04 with >=5 distinct non-card viral frameworks."""
        import wf17b_balanced_5sku_factory as wf17b
        import wf17_sku_packs as packs
        import wf12b_create_gmvmax_campaign as wf12b

        # 1) New-SKU ROI floor >= 3.0
        with self.assertRaises(ValueError):
            wf12b.create_single_sku_gmvmax("1739227277968115086", "test", roi_target=2.2, dry_run=True)

        # 2) WF17B never passes invalid `multi_framework` to wf17_hook_elite_studio
        for slot in range(6):
            cli_m = wf17b.resolve_wf17_cli_mode("multi_framework", slot)
            self.assertIn(cli_m, ("v3_native_long", "auto"))

        # 3) Half-card capped to alternating waves <= 1 (<=30% share across 6 waves)
        hc_sum = sum(wf17b.should_add_half_card("multi_framework", s, 5) for s in range(6))
        self.assertEqual(hc_sum, 3, "Half-card must trigger max 1 video on alternating waves only!")
        self.assertGreaterEqual(len(wf17b.VIRAL_FRAMEWORK_ROTATION), 6)

        # 4) #N8, #06, #04 all have >= 5 distinct non-card viral hook packs
        for sku in ("nano_hair_remover_vn", "volume_magic_comb_vn", "pu_lotion_applicator_vn"):
            _, hooks, _ = packs.resolve_sku_pack(sku)
            self.assertGreaterEqual(len(hooks), 5, f"{sku} needs >=5 diverse non-card viral frameworks!")

    def test_41_wf22b_fastmoss_auto_relogin_no_hardcoded_secrets(self):
        """RSI 18:15 self-heal (2026-12-25):
        1) wf22b_fastmoss_blueocean_5wave.py must auto-relogin from gitignored local config/fastmoss.json
           when single-device session drops, using goto_and_wait_ready + strict has_captcha circuit-breaker.
        2) config/fastmoss.json must remain gitignored and ZERO local password may appear in tracked files."""
        import wf22b_fastmoss_blueocean_5wave as wf22b

        src = (ROOT / "workflows" / "wf22b_fastmoss_blueocean_5wave.py").read_text(encoding="utf-8")
        self.assertTrue(callable(getattr(wf22b, "load_fastmoss_creds", None)))
        self.assertTrue(callable(getattr(wf22b, "attempt_fastmoss_auto_login", None)))
        self.assertIn("goto_and_wait_ready", src)
        self.assertIn("has_captcha", src)
        self.assertIn("creds_newer", src)

        gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("config/fastmoss.json", gi)

        # Ensure local credentials never leak into tracked code/docs
        creds = wf22b.load_fastmoss_creds()
        pwd = str(creds.get("password") or "").strip()
        if pwd:
            for rel in (
                "workflows/wf22b_fastmoss_blueocean_5wave.py",
                "AGENTS.md",
                "knowledge_base/00_老板指令与全局上下文记忆库.md",
            ):
                p = ROOT / rel
                if p.exists():
                    self.assertNotIn(pwd, p.read_text(encoding="utf-8"), f"Secret leaked into tracked file {rel}!")

    def test_42_wf22b_rejects_vn_fake_warranty_cards_zero_price_and_red_ocean(self):
        """RSI 18:55 self-heal (2026-12-25):
        WF22B blue-ocean scorer must hard-KILL Vietnam fake thank-you/warranty brushing cards,
        zero-price rows, bulky tissue/basins/incense/LEDs, and red-ocean >120 creator items."""
        import wf22b_fastmoss_blueocean_5wave as wf22b

        junk_cases = [
            {"title": "Thẻ Bảo Hành Sản Phẩm Phiếu Bảo Hành và Voucher Giảm Giá", "price_vnd": 60000, "sold_7d": 58626, "creators": 1},
            {"title": "Thư cảm ơn và Thẻ bảo hành sản phẩm - 07102026", "price_vnd": 100000, "sold_7d": 45632, "creators": 0},
            {"title": "PHIẾU CẢM ƠN, PHIẾU BẢO HÀNH CỦA SHOP", "price_vnd": 100000, "sold_7d": 1160, "creators": 0},
            {"title": "Dây Đèn LED Kim Cương 40M 8 Kiểu Nháy", "price_vnd": 89000, "sold_7d": 2462, "creators": 5},
            {"title": "[10 bịch] Caipiao Giấy treo gấu 10 gói mỗi thùng", "price_vnd": 79999, "sold_7d": 49096, "creators": 6612},
            {"title": "Móc Dán Tường Siêu Chắc Inox", "price_vnd": 0, "sold_7d": 2000, "creators": 3},
            {"title": "Móc Dán Tường Siêu Chắc Inox", "price_vnd": 69000, "sold_7d": 2000, "creators": 500},
        ]
        for case in junk_cases:
            ok, _sc, _reason = wf22b.score_blue_ocean_candidate(case)
            self.assertFalse(ok, f"Should reject junk item: {case}")

        # Real blue-ocean physical item MUST pass
        good = {"title": "Kẹp Gắp Mi Giả Thép Không Gỉ Chống Trượt Cao Cấp", "price_vnd": 69000, "sold_7d": 1200, "creators": 8}
        ok, sc, grade = wf22b.score_blue_ocean_candidate(good)
        self.assertTrue(ok)
        self.assertGreaterEqual(sc, 60.0)

    def test_43_zalo_daemon_matches_product_what_is_it_and_no_reply_nudge(self):
        """RSI 21:15 self-heal (2026-12-25):
        1) Match KOC product-catalog question 'Dạ sản phẩm là gì shop oi' (Nhie).
        2) Match KOC no-reply follow-up nudge 'Sao shop k tl vậy' (Hằng) with warm apology + 6 links.
        3) Verify repeat-offender crevice_brush clip prefix wf24_facebook_ads_1487738919347872 is blacklisted."""
        import gncn_zalo_instant_reply_daemon as zdaem

        ledger = {"matched_links_sent": {}}
        act1, msg1, nums1 = zdaem._classify_and_build_reply("Nhie", "Dạ sản phẩm là gì shop oi", ledger)
        self.assertEqual(act1, "matched_links")
        self.assertEqual(nums1, [1, 2, 3, 4, 5, 6])
        self.assertIn("https://", msg1)

        act2, msg2, nums2 = zdaem._classify_and_build_reply("Hằng", "Sao shop k tl vậy", ledger)
        self.assertEqual(act2, "matched_links")
        self.assertEqual(nums2, [1, 2, 3, 4, 5, 6])
        self.assertIn("xin lỗi", msg2.lower())

        blocked, _why = clip_ledger.is_rsi_blacklisted_clip("crevice_brush_vn", "wf24_facebook_ads_1487738919347872_01.mp4")
        self.assertTrue(blocked)

    def test_44_zalo_daemon_explains_multi_link_preview_card_confusion(self):
        """RSI 00:15 self-heal (2026-12-26):
        1) When a KOC already received all 6 links and taps Zalo's single bottom preview card (#6 dao bao),
           daemon must recognize 'Em bấm vào link thì nó là dao bào a shop ơi' and explain how to tap each link or send @ID.
        2) build_matched_links_vi with multiple items must include the Zalo single-preview disclaimer."""
        import gncn_zalo_instant_reply_daemon as zdaem
        import gncn_zalo_friends_c_push as zpush

        ledger = {"matched_links_sent": {"Phan Mỹ Tâm": {"nums": [1, 2, 3, 4, 5, 6]}}}
        act, msg, nums = zdaem._classify_and_build_reply("Phan Mỹ Tâm", "Em bấm vào link thì nó là dao bào a shop ơi", ledger)
        self.assertEqual(act, "faq_reply")
        self.assertEqual(nums, [])
        self.assertIn("Góc Nhà Của Nàng", msg)
        self.assertIn("@ID", msg)

        multi = zpush.build_matched_links_vi([1, 2, 3, 4, 5, 6])
        self.assertIn("Zalo chỉ hiện ảnh xem trước", multi)

    def test_45_rsi_strike_parses_tail_frame_and_wf29e_logs_used_clips(self):
        """RSI 03:15 self-heal (2026-12-26):
        1) record_audit_veto_strike must parse tail frame (#12 / 尾帧) from summary_text and strike tail slot on PRICE_MISMATCH
           instead of falsely striking slot 0-1 hook clips.
        2) wf29e_half_card_remix_studio.py must pass used clip names into audit_video_v2 meta['clips'] & summary_text.
        3) All 4 clones of 13.000₫ dishcloth video (771351718) & top dirty nano_hair_remover clips must be quarantined."""
        with tempfile.TemporaryDirectory() as td:
            bl = Path(td) / "bl_tail.json"
            fake_clips = [{"path": Path(f"slot_{i}.mp4")} for i in range(6)]
            # Strike 1 & 2 with tail-frame hint in summary_text -> must ban slot_5.mp4, NOT slot_0.mp4!
            clip_ledger.record_audit_veto_strike(
                "dishcloth_zero_vn", fake_clips, [{"code": "PRICE_MISMATCH"}],
                summary_text="尾帧#12出现了已废弃的旧价格13.000đ", strike_threshold=2, path=bl
            )
            banned = clip_ledger.record_audit_veto_strike(
                "dishcloth_zero_vn", fake_clips, [{"code": "PRICE_MISMATCH"}],
                summary_text="尾帧#12出现了已废弃的旧价格13.000đ", strike_threshold=2, path=bl
            )
            self.assertIn("slot_5.mp4", banned)
            self.assertNotIn("slot_0.mp4", banned)

        wf29e_src = (ROOT / "workflows" / "wf29e_half_card_remix_studio.py").read_text(encoding="utf-8")
        self.assertIn('"clips": [Path(c["path"]).name for c in clips]', wf29e_src)
        self.assertIn('summary_text=str(v2_res.get("summary_zh") or "")', wf29e_src)

        # Verify all 4 cloned prefixes of dirty 13.000₫ dishcloth video & key dirty #N8 clips are quarantined
        for clone in (
            "wf24b_arc_0628e75c_fm_viral_77135171866_05.mp4",
            "wf24b_arc_ad6a90b0_fm_viral_77135171866_02.mp4",
            "wf24b_tt_aff_7713517186681179444_05.mp4",
        ):
            hit, _ = clip_ledger.is_rsi_blacklisted_clip("dishcloth_zero_vn", clone)
            self.assertTrue(hit, f"Dirty 13K dishcloth clone must be quarantined: {clone}")
        hit_n8, _ = clip_ledger.is_rsi_blacklisted_clip("nano_hair_remover_vn", "wf24b_fm_seed_7472525813552893227_06.mp4")
        self.assertTrue(hit_n8)

    def test_46_wf17_choppy_retry_swaps_choppy_clips_and_forces_single_shot(self):
        """RSI 06:15 self-heal (2026-12-26):
        When R1 fails L1 `choppy_avg_shot`, wf17_hook_elite_studio.py must force single-shot long-take mode
        (`force_single_shot_retry = True`) and blacklist multi-cut / short clips before R2, AND pass
        summary_text into record_audit_veto_strike."""
        src = (ROOT / "workflows" / "wf17_hook_elite_studio.py").read_text(encoding="utf-8")
        self.assertIn("force_single_shot_retry = True", src)
        self.assertIn('any("choppy_avg_shot" in str(f) for f in l1_fails)', src)
        self.assertIn("v3_native_long=eff_v3_long", src)
        self.assertIn('summary_text=str(v2_res.get("summary_zh") or "")', src)

    def test_47_zalo_daemon_standalone_handle_id_minh_shop_verify_and_da_duoc(self):
        """RSI 09:15 self-heal (2026-12-26):
        1) Standalone single-token TikTok handle ('danghang30997') & 'Id của mình ạ' -> confirm_review.
        2) 'Hằng [Hình ảnh] Này phải của shop mình k ạ' -> shop identity confirm (Góc Nhà Của Nàng).
        3) Polite 'Dạ được ạ' -> ignore_polite (no false unmatched alert)."""
        import gncn_zalo_instant_reply_daemon as zdaem

        ledger = {"matched_links_sent": {"Hằng": {"nums": [1, 2, 3, 4, 5, 6]}}}
        a1, _, _ = zdaem._classify_and_build_reply("Hằng", "danghang30997", ledger)
        self.assertEqual(a1, "confirm_review")

        a2, _, _ = zdaem._classify_and_build_reply("Hằng", "Id của mình ạ", ledger)
        self.assertEqual(a2, "confirm_review")

        a3, m3, _ = zdaem._classify_and_build_reply("Hằng", "Hằng [Hình ảnh] Này phải của shop mình k ạ", ledger)
        self.assertEqual(a3, "faq_reply")
        self.assertIn("Góc Nhà Của Nàng", m3)

        a4, _, _ = zdaem._classify_and_build_reply("Lữ Thị Chung", "Dạ được ạ", {"matched_links_sent": {}})
        self.assertEqual(a4, "ignore_polite")

    def test_48_zalo_1215_intents_hc_d01_no_red_net_and_c_pool_refilled(self):
        """RSI 12:15 self-heal (2026-12-26):
        1) Zalo daemon matches 'Dạ e gửi yc rồi mình shop duyệt ạ' -> confirm_review,
           'Shop của mình bán về sản phẩm nào ạ' -> matched_links,
           'Em thấy sản phẩm rùi ạ' -> faq_reply next-step nudge.
        2) wf29e HC_D01_RED_NET_BACTERIA must NOT mention 'lưới đỏ' (prevents 07b AUDIO_VISUAL_MISMATCH).
        3) wf_c_shop_ops_guard.A_CREATOR_POOLS includes refilled wave4 practical KOC pool (no 10B+ celebs)."""
        import gncn_zalo_instant_reply_daemon as zdaem
        import wf29e_half_card_remix_studio as wf29e
        import wf_c_shop_ops_guard as cguard

        a1, _, _ = zdaem._classify_and_build_reply("Lữ Thị Chung", "Dạ e gửi yc rồi mình shop duyệt ạ", {"matched_links_sent": {}})
        self.assertEqual(a1, "confirm_review")

        a2, m2, nums2 = zdaem._classify_and_build_reply("Kim Ngọc", "Shop của mình bán về sản phẩm nào ạ", {"matched_links_sent": {}})
        self.assertEqual(a2, "matched_links")
        self.assertEqual(nums2, [1, 2, 3, 4, 5, 6])
        self.assertIn("https://", m2)

        a3, m3, _ = zdaem._classify_and_build_reply("Phan Mỹ Tâm", "Em thấy sản phẩm rùi ạ", {"matched_links_sent": {"Phan Mỹ Tâm": {"nums": [1, 2, 3, 4, 5, 6]}}})
        self.assertEqual(a3, "faq_reply")
        self.assertIn("@ID", m3)

        d01 = [p for p in wf29e.HALF_CARD_PACKS["dishcloth_zero_vn"] if p["id"] == "HC_D01_RED_NET_BACTERIA"][0]
        blob = " ".join(d01["sublines"] + d01["beats"] + [d01["caption_vi"]]).lower()
        self.assertNotIn("lưới đỏ", blob)

        pool_names = [p.name for p in cguard.A_CREATOR_POOLS]
        self.assertIn("gncn_store_a_wave4_high_gmv_250.json", pool_names)

    def test_49_in_transit_b_upload_hold_and_strict_06_comb_visual_identity_lock(self):
        """Boss catch (2026-12-26 13:36):
        1) In-transit SKUs (#N8/#06/#04/#14/#07) must be hard-held from B-shop WF5 uploads & unattended WF17B waves.
        2) 07b_funnel_director_auditor must enforce 1:1 visual identity lock on #06 volume_magic_comb_vn
           (rejecting hair clips, yellow cushion brushes, round barrel brushes, black hollow rib combs).
        3) All 4 confirmed non-identical comb prefixes from elite_c03_salon_30s must be quarantined."""
        import wf5_auto_creative_uploader as wf5
        import wf17b_balanced_5sku_factory as wf17b
        import importlib.util as _ilu

        for sku in ("volume_magic_comb_vn", "nano_hair_remover_vn", "pu_lotion_applicator_vn"):
            self.assertTrue(wf5.is_in_transit_hold_sku(sku))
            self.assertNotIn(sku, wf5.DEFAULT_FOCUS_SKUS)
            self.assertIn(sku, wf17b.IN_TRANSIT_B_UPLOAD_HOLD_SKUS)

        # Unattended WF17B wave picker must never pick in-transit SKUs when skus_override is None
        qcfg = wf17b.load_quota()
        picked = [s for s, _, _ in wf17b.pick_skus_for_wave(qcfg, {}, None, 10)]
        for sku in ("volume_magic_comb_vn", "nano_hair_remover_vn", "pu_lotion_applicator_vn"):
            self.assertNotIn(sku, picked)

        spec = _ilu.spec_from_file_location("aud07b_t49", ROOT / "engine" / "07b_funnel_director_auditor.py")
        aud = _ilu.module_from_spec(spec)
        spec.loader.exec_module(aud)
        lock_06 = aud.get_strict_visual_lock("volume_magic_comb_vn")
        self.assertIn("TRANSLUCENT SMOKY-GREY", lock_06)
        self.assertIn("kẹp phồng", lock_06)

        for bad_pfx in (
            "wf24b_fm_seed_7422650429999336722_05.mp4",
            "wf24b_fm_seed_7713142748106345735_02.mp4",
            "wf24b_fm_seed_7451500273039658248_05.mp4",
            "wf24b_fm_seed_7713276660828671252_03.mp4",
        ):
            hit, _ = clip_ledger.is_rsi_blacklisted_clip("volume_magic_comb_vn", bad_pfx)
            self.assertTrue(hit, f"Wrong comb prefix must be quarantined: {bad_pfx}")

    def test_50_video_factory_v2_and_hq_command_bus_guards(self):
        """Boss directives (2026-12-26):
        1) Standalone video_factory_v2 must enforce 3-Mode Rhythm Profiles (vspeed_min >= 0.80, 0 slow-mo drag),
           hard-bind Boss vn_voice_bank.json Google Gemini personas, and lock half-card subtitles inside 480x456 viewport.
        2) Multi-node hq_command_bus must exist with zero region leakage ('国内'/'中国'/'China'), valid 4-track QA standards,
           and working node_exec_poller."""
        import importlib.util as _ilu

        s4_spec = _ilu.spec_from_file_location("vfv2_step4_t50", ROOT / "video_factory_v2" / "step4_render_v2.py")
        s4 = _ilu.module_from_spec(s4_spec)
        sys.path.insert(0, str(ROOT / "video_factory_v2"))
        s4_spec.loader.exec_module(s4)

        for mode in ("FAST", "MEDIUM", "SLOW"):
            self.assertIn(mode, s4.RHYTHM_PROFILES)
            self.assertGreaterEqual(s4.RHYTHM_PROFILES[mode]["vspeed_min"], 0.85)
        p_mom = s4.resolve_voice_persona({"persona_id": "vn_saigon_mom"})
        self.assertEqual(p_mom["gemini_voice"], "vi-vn-training-5")
        p_bestie = s4.resolve_voice_persona({"persona_id": "vn_saigon_bestie"})
        self.assertEqual(p_bestie["gemini_voice"], "vi-vn-tutor-1")

        bus_dir = ROOT / "hq_command_bus"
        for rel in ("PROJECT_BRIEF_FOR_CLAUDE.md", "standards_v1.json", "group_cli.py", "node_exec_poller.py"):
            fp = bus_dir / rel
            self.assertTrue(fp.exists(), f"Missing hq_command_bus file: {rel}")
            txt = fp.read_text(encoding="utf-8")
            for forbidden_region in ("国内", "中国", "China"):
                self.assertNotIn(forbidden_region, txt, f"Region leak '{forbidden_region}' in {rel}")

        stds = json.loads((bus_dir / "standards_v1.json").read_text(encoding="utf-8"))
        self.assertTrue(stds["governance"]["reject_requires_rsi_evolution"])
        for track in ("video_v2", "affiliate_and_zalo", "product_and_listing", "ads_and_profit"):
            self.assertIn(track, stds["tracks"])

    def test_51_v2_half_card_price_pill_and_top_badge_zero_clipping(self):
        """RSI Step-5 VETO self-heal (2026-12-26 #04 Pilot03):
        1) `_render_half_card_header` must auto-shrink wide multi-SKU price lines so dark price text
           stays strictly inside the yellow pill (X <= 688, zero right-edge clipping at X=719).
        2) `_render_subtitle_overlay` must clamp `top_hook_badge` strictly inside X <= 580 (zero entry into X>=595 rail)."""
        import importlib.util as _ilu
        import numpy as np
        from PIL import Image

        s4_spec = _ilu.spec_from_file_location("vfv2_step4_t51", ROOT / "video_factory_v2" / "step4_render_v2.py")
        s4 = _ilu.module_from_spec(s4_spec)
        sys.path.insert(0, str(ROOT / "video_factory_v2"))
        s4_spec.loader.exec_module(s4)

        with tempfile.TemporaryDirectory() as td:
            hc_png = Path(td) / "half_card.png"
            s4._render_half_card_header(
                theme="coral",
                badge="BÔNG MÚT DA PU · KHÔNG HÚT KEM",
                headline="THOA KEM BODY KHÔNG BẾT TAY — ĐỀU MỊN TỨC THÌ!",
                bullets=[
                    "Mặt da PU trắng mịn KHÔNG HÚT KEM · Tiết kiệm tối đa",
                    "Cỡ đại 10x15cm kèm đai thun đen chắc tay · Dễ lau rửa",
                ],
                price_line="SALE 50%: 1 MIẾNG 64K  |  2 MIẾNG 107K  |  3 MIẾNG 150K",
                out_png=hc_png,
            )
            arr = np.array(Image.open(hc_png).convert("RGB"))
            bot = arr[365:420, :, :]
            # Dark maroon price text (R<160, G<60, B<60) must stay cleanly inside yellow pill X=[32..688]
            dark_txt = (bot[:, :, 0] < 160) & (bot[:, :, 1] < 60) & (bot[:, :, 2] < 60)
            _ys, xs = np.where(dark_txt)
            self.assertGreater(len(xs), 100)
            self.assertGreaterEqual(int(xs.min()), 40, f"Price text left edge {xs.min()} too close to pill border!")
            self.assertLessEqual(int(xs.max()), 680, f"Price text right edge {xs.max()} overflowed/clipped yellow pill (688)!")

            sub_png = Path(td) / "sub_top.png"
            s4._render_subtitle_overlay(
                subtitle_text="Xài mút thường hút hết kem đắt tiền?",
                top_hook_badge="KHÔNG HÚT KEM · TIẾT KIỆM GẤP ĐÔI",
                out_png=sub_png,
            )
            s_arr = np.array(Image.open(sub_png).convert("RGBA"))
            top_alpha = s_arr[:400, :, 3]
            _tys, txs = np.where(top_alpha > 0)
            self.assertGreater(len(txs), 100)
            self.assertGreaterEqual(int(txs.min()), 56)
            self.assertLessEqual(int(txs.max()), 580, f"Top hook badge right edge {txs.max()} crossed safe X=580!")

    def test_52_rsi_1815_zalo_6koc_intents_and_wf13_calm_timeout(self):
        """RSI 18:15 self-heal (2026-12-26):
        1) Match all 6 real Vietnamese KOC Zalo intents captured in afternoon telemetry:
           - 'Dạ sp bên mình là gì vậy ạ' (shorthand 'sp bên mình') -> matched_links
           - 'Mấy mã cũng dc luôn hay sao ạ' (multi-SKU bundle inquiry) -> faq_reply/matched_links
           - 'Yêu cầu mẫu nhiều quá e k thấy shop mình ạ' & 'Shop nhắn tiktok e cái nha shop' -> shop name + @ID nudge
           - 'Mình thấy list mẫu của bạn được ạ' & 'Rất vui khi được hợp tác' -> matched_links / faq_reply
        2) WF13 daily PnL scrape must use calm proxy-tolerant timeout (>=60000ms) with retries>=1."""
        import gncn_zalo_instant_reply_daemon as zdaem

        empty = {"matched_links_sent": {}}
        sent = {"matched_links_sent": {"KOC": {"nums": [1, 2, 3, 4, 5, 6]}}}

        a1, m1, n1 = zdaem._classify_and_build_reply("Nguyễn Thị Lợi", "Dạ sp bên mình là gì vậy ạ", empty)
        self.assertEqual(a1, "matched_links")
        self.assertEqual(n1, [1, 2, 3, 4, 5, 6])
        self.assertIn("https://", m1)

        a2, m2, _ = zdaem._classify_and_build_reply("KOC", "Mấy mã cũng dc luôn hay sao ạ", sent)
        self.assertEqual(a2, "faq_reply")
        self.assertIn("6 mã", m2)

        for msg in ("Yêu cầu mẫu nhiều quá e k thấy shop mình ạ", "Shop nhắn tiktok e cái nha shop"):
            a, m, _ = zdaem._classify_and_build_reply("KOC", msg, sent)
            self.assertEqual(a, "faq_reply")
            self.assertIn("Góc Nhà Của Nàng", m)
            self.assertIn("@ID", m)

        for msg in ("Mình thấy list mẫu của bạn được ạ", "Rất vui khi được hợp tác"):
            a, m, n = zdaem._classify_and_build_reply("N", msg, empty)
            self.assertEqual(a, "matched_links")
            self.assertEqual(n, [1, 2, 3, 4, 5, 6])

        wf13_src = (ROOT / "workflows" / "wf13_daily_pnl.py").read_text(encoding="utf-8")
        self.assertIn("nav_timeout_ms=65000", wf13_src)
        self.assertIn("retries=1", wf13_src)

    def test_53_rsi_2115_zalo_vip_id_capture_and_wf22b_brushing_filter(self):
        """RSI 21:15 self-heal (2026-12-26):
        1) Zalo daemon must capture letters-only TikTok handle after 'ID tiktok của em là <Handle>'
           (e.g. Phan Mỹ Tâm -> Taphoacuamiyu -> confirm_review), match 'Dạ em chào ạ' -> matched_links,
           and treat typo 'Dạ vâng an.' as ignore_polite.
        2) WF22B blue-ocean filter must reject apparel/courier-bag/size-chart brushing spam & creators==0 high-volume anomalies."""
        import gncn_zalo_instant_reply_daemon as zdaem
        import wf22b_fastmoss_blueocean_5wave as wf22b

        empty = {"matched_links_sent": {}}
        a1, m1, _ = zdaem._classify_and_build_reply("Phan Mỹ Tâm", "ID tiktok của em là Taphoacuamiyu", empty)
        self.assertEqual(a1, "confirm_review")
        self.assertIn("duyệt mẫu", m1.lower())

        a2, m2, n2 = zdaem._classify_and_build_reply("Thuỳ Dương", "Dạ em chào ạ", empty)
        self.assertEqual(a2, "matched_links")
        self.assertEqual(n2, [1, 2, 3, 4, 5, 6])

        a3, _, _ = zdaem._classify_and_build_reply("Thuỳ Dương", "Dạ vâng an.", empty)
        self.assertEqual(a3, "ignore_polite")

        spam_cases = [
            {"title": "HƯƠNG DÂN S PHÙ HỢP) KICH THUOC", "price_vnd": 99000, "sold_7d": 100243, "creators": 0, "category": "['女装与女士内衣']", "shop_name": "Xưởng chuyên sản xuất đồ bộ nữ"},
            {"title": "Túi PE niêm phong màu Cam đóng hàng", "price_vnd": 99000, "sold_7d": 47847, "creators": 0, "category": "['女装与女士内衣']", "shop_name": "Xưởng May Ngọc Linh HN"},
            {"title": "Móc dán tường đa năng", "price_vnd": 79000, "sold_7d": 12000, "creators": 0, "category": "['家居用品']", "shop_name": "Shop X"},
        ]
        for case in spam_cases:
            ok, _sc, _why = wf22b.score_blue_ocean_candidate(case)
            self.assertFalse(ok, f"WF22B must reject brushing/apparel spam: {case}")

    def test_54_claude_commander_decommissioned_and_v2_boss_qa_direct(self):
        """Boss directive (2026-12-27 12:30):
        1) Claude (`node_hq`) commander role is permanently removed: root CLAUDE.md must not exist.
        2) video_factory_v2/pipeline_rules_v1.json must have ZERO `node_hq` blocking dependency,
           routing QA/upload approval directly through independent Visual Agent + Boss + in_stock_true.
        3) Pure-file hq_command_bus utilities remain cleanly archived with zero region-term leaks."""
        self.assertFalse((ROOT / "CLAUDE.md").exists(), "Root CLAUDE.md commander charter must be removed!")
        rules = json.loads((ROOT / "video_factory_v2" / "pipeline_rules_v1.json").read_text(encoding="utf-8"))
        qa_cfg = rules.get("qa") or {}
        self.assertNotIn("node_hq", qa_cfg)
        self.assertNotIn("node_hq_batch_pass", qa_cfg.get("upload_requires") or [])
        self.assertIn("visual_agent_pass", qa_cfg.get("upload_requires") or [])
        self.assertIn("in_stock_true", qa_cfg.get("upload_requires") or [])
        self.assertIn("boss_ok_for_new", qa_cfg.get("upload_requires") or [])
        for rel in ("hq_command_bus/instant_bus_waiter.py", "hq_command_bus/group_cli.py"):
            txt = (ROOT / rel).read_text(encoding="utf-8")
            for bad in ("国内", "中国", "China"):
                self.assertNotIn(bad, txt, f"Forbidden region term '{bad}' in {rel}")

    def test_55_hq_bus_evolve_tz_vn_and_poller_mixed_tz_comparison(self):
        """ORD_20261226_001 RSI fix:
        1) hq_command_bus/group_cli.py cmd_evolve must use TZ_VN (zero TZ_CST NameError) and log UTC+7.
        2) hq_command_bus/node_exec_poller.py parse_bus_ts must compare real UTC instants so mixed
           GMT+8 and UTC+7 timestamps never silently drop newer messages."""
        import argparse
        import importlib.util as _ilu

        gc_spec = _ilu.spec_from_file_location("hq_gc_t55", ROOT / "hq_command_bus" / "group_cli.py")
        gc = _ilu.module_from_spec(gc_spec)
        gc_spec.loader.exec_module(gc)

        np_spec = _ilu.spec_from_file_location("hq_np_t55", ROOT / "hq_command_bus" / "node_exec_poller.py")
        np_mod = _ilu.module_from_spec(np_spec)
        np_spec.loader.exec_module(np_mod)

        # 23:00:00 UTC+7 == 16:00:00 UTC > 23:30:00 GMT+8 == 15:30:00 UTC (string compare would fail!)
        t_vn = np_mod.parse_bus_ts("2026-12-26 23:00:00 UTC+7")
        t_cst = np_mod.parse_bus_ts("2026-12-26 23:30:00 GMT+8")
        self.assertGreater(t_vn, t_cst, "Mixed UTC+7 vs GMT+8 comparison must use real UTC instants!")

        # Exercise cmd_evolve in an isolated temp dir (proves zero TZ_CST NameError)
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            orig_chat, orig_ev = gc.CHAT_DIR, gc.EVOLUTION_DIR
            orig_ord, orig_del, orig_ver = gc.ORDERS_DIR, gc.DELIVERIES_DIR, gc.VERDICTS_DIR
            try:
                gc.CHAT_DIR = td_p / "group_chat"
                gc.EVOLUTION_DIR = td_p / "05_evolution_log"
                gc.ORDERS_DIR = td_p / "01_orders"
                gc.DELIVERIES_DIR = td_p / "02_deliveries"
                gc.VERDICTS_DIR = td_p / "03_qa_verdicts"
                ns = argparse.Namespace(
                    order="ORD_TEST_001",
                    sender="node_exec",
                    root_cause="TZ_CST typo",
                    code_fix="group_cli.py TZ_VN",
                    test_name="test_55",
                    sync=False,
                )
                gc.cmd_evolve(ns)
                ev_files = list(gc.EVOLUTION_DIR.glob("RSI_*.json"))
                self.assertEqual(len(ev_files), 1)
                rec = json.loads(ev_files[0].read_text(encoding="utf-8"))
                self.assertIn("UTC+7", rec["logged_at"])
            finally:
                gc.CHAT_DIR, gc.EVOLUTION_DIR = orig_chat, orig_ev
                gc.ORDERS_DIR, gc.DELIVERIES_DIR, gc.VERDICTS_DIR = orig_ord, orig_del, orig_ver

    def test_56_v2_step4_relay_cap_same_source_and_subtitle_overflow_error(self):
        """ORD_20261226_001 RSI fix:
        1) Auto-relay extra selector must enforce MAX_USES_PER_SHOT and same-source lock (0 silent face-swap).
        2) _wrap_vi_lines must not silently truncate >2 lines, and _render_subtitle_overlay must raise
           ValueError when subtitle overflows 2 lines even at min font size."""
        import importlib.util as _ilu

        s4_spec = _ilu.spec_from_file_location("vfv2_step4_t56", ROOT / "video_factory_v2" / "step4_render_v2.py")
        s4 = _ilu.module_from_spec(s4_spec)
        sys.path.insert(0, str(ROOT / "video_factory_v2"))
        s4_spec.loader.exec_module(s4)

        self.assertGreaterEqual(s4.RHYTHM_PROFILES["SLOW"]["vspeed_min"], 0.85)

        with tempfile.TemporaryDirectory() as td:
            p1 = Path(td) / "v33_c1.mp4"
            p2 = Path(td) / "v33_c2.mp4"
            p3 = Path(td) / "v33_c3.mp4"
            p4 = Path(td) / "v14_c4.mp4"
            for p in (p1, p2, p3, p4):
                p.write_bytes(b"dummy")

            tagged = [
                {"shot_id": "V033_C1", "source_vid": "V033", "role": "H", "lighting_group": "bright", "score": 10, "path": str(p1)},
                {"shot_id": "V033_C2", "source_vid": "V033", "role": "D", "lighting_group": "bright", "score": 9, "path": str(p2)},
                {"shot_id": "V033_C3", "source_vid": "V033", "role": "R", "lighting_group": "bright", "score": 8, "path": str(p3)},
                {"shot_id": "V014_C4", "source_vid": "V014", "role": "R", "lighting_group": "bright", "score": 10, "path": str(p4)},
            ]
            usage = {"V033_C2": s4.MAX_USES_PER_SHOT, "V033_C3": 0, "V014_C4": 0}
            extras = s4._select_auto_relay_extras([tagged[0]], tagged, usage_map=usage, allow_cross_source=False)
            ids = [x["shot_id"] for x in extras]
            self.assertNotIn("V014_C4", ids, "Auto-relay must refuse cross-source creator face-swap!")
            self.assertNotIn("V033_C2", ids, "Auto-relay must enforce MAX_USES_PER_SHOT!")
            self.assertEqual(ids, ["V033_C3"])

            # Subtitle >2 lines even at 16px must raise ValueError instead of silently truncating [:2]
            huge_sub = " ".join(["Mặt da PU trắng mịn không hút kem thoa cực êm"] * 6)
            with self.assertRaises(ValueError):
                s4._render_subtitle_overlay(
                    subtitle_text=huge_sub,
                    top_hook_badge=None,
                    out_png=Path(td) / "overflow.png",
                    x_left=64,
                    x_right=520,
                    y_top=760,
                    y_bot=844,
                )

    def test_57_hq_delivery_evidence_gate_and_step5_relay_transparency(self):
        """ORD_20261226_001 & QA_C06/P04 RSI fix:
        1) group_cli.validate_delivery_evidence must reject missing files or incomplete video_v2 QA packs
           (must include ref image + step2 intake + UI-masked audit sheet + render telemetry JSON).
        2) step5_prepare_final_audit.py must read `relay_shots` so all relayed clips are disclosed on preview."""
        import importlib.util as _ilu

        gc_spec = _ilu.spec_from_file_location("hq_gc_t57", ROOT / "hq_command_bus" / "group_cli.py")
        gc = _ilu.module_from_spec(gc_spec)
        gc_spec.loader.exec_module(gc)

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            f_ref = td_p / "listing_ref.jpg"
            f_s2 = td_p / "step2_intake_P04.json"
            f_aud = td_p / "audit_P04_V2_Pilot01.jpg"
            f_ren = td_p / "P04_V2_Pilot01.json"
            f_plan = td_p / "plan_N8_sop_v1.json"
            for f in (f_ref, f_s2, f_aud, f_ren, f_plan):
                f.write_bytes(b"ok")

            # Incomplete video_v2 QA delivery (missing audit sheet & render json) -> MUST REJECT
            errs_bad = gc.validate_delivery_evidence("ORD_X", [str(f_ref), str(f_s2)], track="video_v2", summary="样片复验", repo_root=td_p)
            self.assertGreaterEqual(len(errs_bad), 2)

            # Non-existent file -> MUST REJECT
            errs_missing = gc.validate_delivery_evidence("ORD_X", [str(td_p / "ghost.jpg")], track="ads_and_profit", summary="核查", repo_root=td_p)
            self.assertTrue(any("not found" in e for e in errs_missing))

            # Complete 4-part video_v2 QA pack -> MUST PASS
            errs_ok = gc.validate_delivery_evidence(
                "ORD_X", [str(f_ref), str(f_s2), str(f_aud), str(f_ren)], track="video_v2", summary="样片复验", repo_root=td_p
            )
            self.assertEqual(errs_ok, [])

            # Step-1 plan-only video_v2 delivery -> MUST PASS without rendered audit sheets
            errs_plan = gc.validate_delivery_evidence(
                "ORD_X", [str(f_plan)], track="video_v2", summary="第一步镜头盘点与计划（不渲染）", repo_root=td_p
            )
            self.assertEqual(errs_plan, [])

        s5_src = (ROOT / "video_factory_v2" / "step5_prepare_final_audit.py").read_text(encoding="utf-8")
        self.assertIn('b.get("relay_shots")', s5_src, "BOSS preview card must disclose all relay_shots!")

    def test_58_zalo_opt_out_and_refusal_permanent_no_recontact(self):
        """ORD_20261226_002 compliance lock:
        Creators who refuse collaboration or ask to stop messaging must immediately return 'opt_out_silent',
        be recorded in ledger['opt_out_creators'], and NEVER receive automated replies or links again."""
        import gncn_zalo_instant_reply_daemon as zdaem

        ledger = {"matched_links_sent": {}, "opt_out_creators": {}}
        for idx, refusal in enumerate([
            "Mình không có nhu cầu nha shop",
            "Đừng nhắn nữa làm phiền quá",
            "Không hợp tác đâu ạ",
            "Stop",
        ], 1):
            cname = f"Creator_OptOut_{idx}"
            act, msg, nums = zdaem._classify_and_build_reply(cname, refusal, ledger)
            self.assertEqual(act, "opt_out_silent", f"Must silently opt out on: {refusal}")
            self.assertEqual(msg, "")
            self.assertEqual(nums, [])
            self.assertIn(cname, ledger["opt_out_creators"])
            # Even if later message contains keywords, persisted opt-out blocks any reply forever
            act2, msg2, _ = zdaem._classify_and_build_reply(cname, "gửi link 1 2", ledger)
            self.assertEqual(act2, "opt_out_silent")
            self.assertEqual(msg2, "")

    def test_59_v2_b2_top65_layout_zero_below_y910_and_3fps_first3s(self):
        """ORD_20261226_006 regression lock:
        1) half_card_b2_top65 reads b2_layout from pipeline_rules_v1.json;
        2) Y=0..689 is 100% transparent, Y=690..832 fades smoothly into Teal with 0 white border/box;
        3) Static copy stays strictly inside X=[40,580], Y=[735,900], with per_beat_subtitles=False;
        4) Y>=910 is 100% pure uniform solid Teal (ZERO text/pills/lines);
        5) Step 5 exposes 9-frame 3fps first-3s audit sheet builder (0.00..2.67s)."""
        import tempfile
        from PIL import Image

        v2_dir = str(ROOT / "video_factory_v2")
        if v2_dir not in sys.path:
            sys.path.insert(0, v2_dir)
        import step4_render_v2 as s4
        import step5_prepare_final_audit as s5

        b2_cfg = s4.load_b2_layout_rules()
        self.assertEqual(b2_cfg["video_y"], [0, 832])
        self.assertEqual(b2_cfg["fade_y"], [690, 832])
        self.assertEqual(b2_cfg["copy_y"], [735, 900])
        self.assertEqual(b2_cfg["copy_x"], [40, 580])
        self.assertEqual(b2_cfg["blank_below_y"], 910)
        self.assertFalse(b2_cfg["per_beat_subtitles"])

        with tempfile.TemporaryDirectory() as td:
            out_png = Path(td) / "b2_test.png"
            bg_rgb = (10, 128, 122)
            _, audit = s4._render_b2_top65_overlay(
                headline="TÓC XẸP ĐỈNH ĐẦU? KÉO SÁT CHÂN TÓC LÀ PHỒNG!",
                selling_point="Răng 2 tầng đầu bo tròn · Nhỏ gọn bỏ túi",
                price_line="1 CÂY 44K · 2 CÂY 70K",
                out_png=out_png,
                bg_rgb=bg_rgb,
                b2_layout=b2_cfg,
            )
            self.assertTrue(out_png.exists())
            self.assertTrue(audit["blank_below_y_verified_solid"])
            cx0, cy0, cx1, cy1 = audit["copy_pixel_bbox"]
            self.assertGreaterEqual(cx0, 40)
            self.assertGreaterEqual(cy0, 735)
            self.assertLessEqual(cx1, 581)
            self.assertLessEqual(cy1, 901)
            self.assertLess(cy1, 910)

            im = Image.open(out_png).convert("RGBA")
            self.assertEqual(im.size, (720, 1280))
            # Y < 690 must be 100% transparent (alpha == 0)
            self.assertEqual(im.getpixel((360, 0))[3], 0)
            self.assertEqual(im.getpixel((360, 689))[3], 0)
            # Smooth monotonic fade across Y=690..832 on clean column X=700 (zero white border!)
            alphas = [im.getpixel((700, y))[3] for y in range(690, 833)]
            self.assertEqual(alphas[0], 0)
            self.assertEqual(alphas[-1], 255)
            self.assertTrue(all(alphas[i] <= alphas[i + 1] for i in range(len(alphas) - 1)), "Fade alpha must be monotonic!")
            for y in range(690, 833):
                r, g, b, _ = im.getpixel((700, y))
                self.assertEqual((r, g, b), bg_rgb, f"Unexpected non-bg pixel/white border at y={y}: {(r,g,b)}")
            # Y >= 910 must be 100% uniform solid bg_rgb
            below = im.crop((0, 910, 720, 1280))
            self.assertEqual(below.getcolors(maxcolors=4), [(720 * (1280 - 910), (*bg_rgb, 255))])

        # Step 5 first-3s 3fps audit timestamps check + per-beat crop_y_ratio support in Step 4
        s4_src = (ROOT / "video_factory_v2" / "step4_render_v2.py").read_text(encoding="utf-8")
        self.assertIn('beat.get("crop_y_ratio"', s4_src, "half_card_b2_top65 must support per-beat crop_y_ratio!")
        self.assertEqual(len(s5.FIRST3S_3FPS_TIMESTAMPS), 9)
        self.assertEqual(s5.FIRST3S_3FPS_TIMESTAMPS[0], 0.0)
        self.assertLess(s5.FIRST3S_3FPS_TIMESTAMPS[-1], 3.0)
        self.assertTrue(callable(s5.build_first3s_3fps_sheet))

    def test_60_wf13_pnl_sanity_gate_blocks_1d_gt_7d(self):
        """ORD_20261226_010 ②:
        1) When 1d GMV > 7d GMV (exact 2026-12-25 bug: 19,782,228₫ > 4,289,001₫), validate_pnl_sanity MUST fail
           and write_md() MUST raise PnlSanityError and REFUSE to create/overwrite pnl_latest.md.
        2) Valid closed-day P&L (503,630₫ <= 4,289,001₫) MUST pass and render cleanly."""
        import tempfile
        import wf13_daily_pnl as wf13

        bad_pnl = {
            "date": "2026-12-25",
            "shop": "Kim Cát Tâm Điện",
            "gmv": 19782228.0,
            "orders": 16.0,
            "aov": 1236389,
            "ad_cost": 293072,
            "ad_revenue": 505456,
            "ad_roi": 1.72,
            "affiliate_comm": None,
            "platform_fee": 4004446,
            "cogs_est": 5371121,
            "net_profit_est": None,
            "net_profit_is_pre_cogs": False,
            "notes": [],
            "context": {
                "home_7d": {"gmv_7d": 4289001.0, "sku_orders_7d": 153.0},
                "ads_dashboard": {"range": "2026-12-19 - 2026-12-26", "cost": 2935650.0, "revenue": 4546538.0, "roi": 1.55, "balance": None},
                "affiliate_7d": {},
                "ads_daily": {"2026-12-25": {"shop_gmv": 503630.0, "shop_orders": 14.0}},
            },
        }
        ok_bad, errs = wf13.validate_pnl_sanity(bad_pnl)
        self.assertFalse(ok_bad)
        self.assertTrue(any("1d_gmv" in e and "7d_gmv" in e for e in errs), f"Expected 1d>7d error, got: {errs}")
        with tempfile.TemporaryDirectory() as td:
            out_md = Path(td) / "pnl_latest.md"
            with self.assertRaises(wf13.PnlSanityError):
                wf13.write_md(bad_pnl, out_path=out_md)
            self.assertFalse(out_md.exists(), "Refused P&L MUST NOT create pnl_latest.md!")

            good_pnl = dict(bad_pnl)
            good_pnl["gmv"] = 503630.0
            good_pnl["orders"] = 14.0
            good_pnl["aov"] = 35974
            ok_good, errs_good = wf13.validate_pnl_sanity(good_pnl)
            self.assertTrue(ok_good, f"Valid P&L failed sanity check: {errs_good}")
            md = wf13.write_md(good_pnl, out_path=out_md)
            self.assertTrue(out_md.exists())
            self.assertIn("503,630₫", md)
        # 2026-12-30 regression lock: WF13 ads ready anchor must NOT match premature header button "GMV Max",
        # and parse_ads() must reliably extract Seller Center wallet balances (e.g. 3,083,403₫ / VND).
        wf13_src = (ROOT / "workflows" / "wf13_daily_pnl.py").read_text(encoding="utf-8")
        self.assertNotIn('"ads": ("成本", "ROI", "可用余额", "总收入", "GMV Max")', wf13_src)
        parsed_bal = wf13.parse_ads("广告数据面板\n可用余额：\n3,083,403₫\n成本\n500,000₫\n")
        self.assertEqual(parsed_bal["balance"], 3083403.0)

    def test_61_guardrails_closed_5d_autonomy_requires_approval_id(self):
        """ORD_20261226_010 ③:
        1) Expired 2026-12-14 5-day full autonomy is permanently closed in config/guardrails.json.
        2) Any budget/roi/price/stock mutation WITHOUT an explicit approval_id MUST be DENIED.
        3) Emergency stop-loss WITHOUT explicit approval_id MUST return 'alert_only' (zero auto-mutation).
        4) Valid explicit approval_id (e.g. ORD_20261226_009) within hard limits MUST be ALLOWED."""
        import guardrails

        cfg = guardrails.config()
        self.assertEqual(cfg.get("autonomy_mode"), "approval_required")
        self.assertFalse((cfg.get("auto_approve") or {}).get("enabled_5d_full_autonomy"))
        self.assertFalse(guardrails.is_5d_autonomy_active(cfg))
        self.assertTrue(cfg.get("require_approval_id"))
        self.assertTrue(cfg.get("emergency_stop_loss_alert_only"))

        for act, b, a in (("budget", 500000, 550000), ("roi", 3.6, 3.8), ("price", 49000, 44000), ("stock", 50, 100)):
            verdict, why = guardrails.evaluate(act, "TEST_SAFE_TARGET_999", b, a)
            self.assertEqual(verdict, "deny", f"{act} without approval_id must be denied, got {verdict}: {why}")
            cv, _ = guardrails.check_action("Kim Cát Tâm Điện", act, "TEST_SAFE_TARGET_999", b, a, create=False)
            self.assertEqual(cv, "deny", f"check_action({act}) without approval_id must return deny!")

        # Emergency stop-loss without approval_id -> alert_only (NEVER allow!)
        ev_em, _ = guardrails.evaluate("budget", "TEST_SAFE_TARGET_999", 1000000, 100000, is_emergency_stop_loss=True)
        self.assertEqual(ev_em, "alert_only")

        # Valid explicit approval_id within hard limits -> allow
        ev_ok, _ = guardrails.evaluate("budget", "TEST_SAFE_TARGET_999", 1000000, 100000, approval_id="ORD_20261226_009")
        self.assertEqual(ev_ok, "allow")
        cv_ok, aid_ok = guardrails.check_action(
            "Kim Cát Tâm Điện", "budget", "TEST_SAFE_TARGET_999", 1000000, 100000,
            create=False, approval_id="ORD_20261226_009",
        )
        self.assertEqual(cv_ok, "allow")
        self.assertEqual(aid_ok, "ORD_20261226_009")

    def test_62_wf24b_v3_fail_cooldown_cover_prefilter_source_switch_and_v2_inbox(self):
        """ORD_20261226_007 Step 1 + ORD_20261226_008 ①:
        1) wf24b loads pipeline_rules_v1.json v1.1 (enable_youtube=True, enable_bilibili=True, max_fail=2, cooldown=7d, switch=10).
        2) wf24d no longer hardcodes skip_yt=True / skip_bili=True and defaults to v2_inbox=True.
        3) Failed candidates persist in wf24b_harvest_ledger.json and enter 7-day cooldown after 2 fails (dead-loop killed!).
        4) Expired Meta CDN `oe=` hex timestamp is detected pre-download (`meta_cdn_expired_oe`).
        5) HTTP 412 / 429 / captcha / login triggers immediate platform halt (`halted_platforms`) with zero bypass.
        6) 10 consecutive fails on platform A triggers `switched_platforms` and moves to platform B.
        7) V2 inbox mode writes provenance JSON and NEVER runs 4080 VLM or touches legacy shot_bank/."""
        import tempfile
        import unittest.mock as mock
        import wf24b_multiregion_shot_harvester as wf24b

        rules = wf24b.load_harvest_rules()
        self.assertEqual(rules["max_fail_per_candidate"], 2)
        self.assertEqual(rules["fail_cooldown_days"], 7)
        self.assertEqual(rules["switch_source_after_consecutive_fail"], 10)
        self.assertTrue(rules["enable_youtube"])
        self.assertTrue(rules["enable_bilibili"])

        wf24d_src = (ROOT / "workflows" / "wf24d_500_raw_video_factory.py").read_text(encoding="utf-8")
        self.assertNotIn("skip_yt=True", wf24d_src)
        self.assertNotIn("skip_bili=True", wf24d_src)
        self.assertIn("v2_inbox=True", wf24d_src)

        # Meta CDN oe= hex expiry pre-check
        self.assertTrue(wf24b._check_meta_oe_expired("https://video.xx.fbcdn.net/x.mp4?oe=50000000", now_ts=1798300000))
        self.assertFalse(wf24b._check_meta_oe_expired("https://video.xx.fbcdn.net/x.mp4?oe=7FFFFFFF", now_ts=1798300000))
        self.assertEqual(wf24b._classify_failure_reason("ERROR: HTTP Error 412: Precondition Failed"), "rate_limit")
        self.assertEqual(wf24b._classify_failure_reason("Please solve captcha to continue"), "captcha")
        self.assertEqual(wf24b._classify_failure_reason("Sign in to confirm you're not a bot"), "login")

        with tempfile.TemporaryDirectory() as td:
            inbox = Path(td) / "v2_inbox_test"
            cands = (
                [{"platform": "bad_src", "external_id": f"bad_{i}", "source_url": f"https://example.invalid/{i}", "title": "test"} for i in range(12)]
                + [{"platform": "rate_src", "external_id": "rl_1", "source_url": "https://example.invalid/rl", "title": "test"}]
                + [{"platform": "good_src", "external_id": "ok_1", "source_url": "https://example.invalid/ok", "author": "creator_ok", "cover_url": "https://example.invalid/c.jpg", "title": "exact product"}]
            )

            def fake_dl(cand, dest, proxy):
                p = cand["platform"]
                if p == "bad_src":
                    return False, "http_404"
                if p == "rate_src":
                    return False, "rate_limit"
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(b"\x00" * 150_000)
                return True, "ok_mock"

            with mock.patch.object(wf24b, "_download_with_proxy_detailed", side_effect=fake_dl), \
                 mock.patch.object(wf24b.wf24, "_probe_duration", return_value=12.5):
                r1 = wf24b.harvest_sku(
                    "bathroom_magic_eraser_vn",
                    max_new_videos=5,
                    workers=1,
                    v2_inbox=True,
                    skip_cover_prefilter=True,
                    v2_inbox_dir_override=inbox,
                    candidates_override=cands,
                )
                self.assertTrue(r1["ok"])
                self.assertFalse(r1["used_4080_vlm"])
                self.assertEqual(r1["videos_kept_this_run"], 1)
                self.assertIn("rate_src", r1["halted_platforms"])
                self.assertIn("bad_src", r1["switched_platforms"])
                prov_p = inbox / "good_src_ok_1.provenance.json"
                self.assertTrue(prov_p.exists())
                prov = json.loads(prov_p.read_text(encoding="utf-8"))
                self.assertEqual(prov["author"], "creator_ok")
                self.assertEqual(prov["platform"], "good_src")
                self.assertEqual(prov["visual_agent_status"], "PENDING_VISUAL_AGENT_REVIEW")

                # Run 2nd time -> failed items hit fail_count=2 and enter 7-day cooldown
                r2 = wf24b.harvest_sku(
                    "bathroom_magic_eraser_vn",
                    max_new_videos=5,
                    workers=1,
                    v2_inbox=True,
                    skip_cover_prefilter=True,
                    v2_inbox_dir_override=inbox,
                    candidates_override=cands,
                )
                # Run 3rd time -> previously failed candidates MUST be skipped by 7-day cooldown!
                r3 = wf24b.harvest_sku(
                    "bathroom_magic_eraser_vn",
                    max_new_videos=5,
                    workers=1,
                    v2_inbox=True,
                    skip_cover_prefilter=True,
                    v2_inbox_dir_override=inbox,
                    candidates_override=cands,
                )
                self.assertGreaterEqual(r3["skipped_cooldown_count"], 10, f"Expected >=10 cooldown skips on 3rd run, got: {r3}")

    def test_63_reload_verify_sample_approval_rejects_unchanged_pending(self):
        """ORD_20261226_010 ⑤ (Test 1/3 — Sample Approval):
        Must reject false-positive approvals when post-reload 待审核 is unchanged (exact 12-10 bug: 92 -> 92)
        or handles remain pending; only passes when real server state changed."""
        import write_verifier

        # Replay 12-10 failure: clicked approve on 49 creators, but after reload 待审核 stayed 92!
        ok_bad, vh_bad, why_bad = write_verifier.verify_sample_approval_after_reload(
            before_tabs={"待审核": 92, "待发货": 85},
            after_tabs={"待审核": 92, "待发货": 85},
            claimed_approved=["creator_a", "creator_b"],
            remaining_pending_handles={"creator_a", "creator_b", "creator_c"},
        )
        self.assertFalse(ok_bad, f"Unchanged 92->92 must fail reload verification! Got: {why_bad}")
        self.assertEqual(vh_bad, [])

        # Partial silent failure: 待审核 unchanged even without handle list
        ok_bad2, _, _ = write_verifier.verify_sample_approval_after_reload(
            before_tabs={"待审核": 92, "待发货": 85},
            after_tabs={"待审核": 92, "待发货": 85},
            claimed_approved=["creator_a"],
            remaining_pending_handles=None,
        )
        self.assertFalse(ok_bad2)

        # Real persisted approval: 待审核 dropped 92 -> 90, 待发货 grew 85 -> 87, handles absent from pending
        ok_good, vh_good, _ = write_verifier.verify_sample_approval_after_reload(
            before_tabs={"待审核": 92, "待发货": 85},
            after_tabs={"待审核": 90, "待发货": 87},
            claimed_approved=["creator_a", "creator_b"],
            remaining_pending_handles={"creator_c"},
        )
        self.assertTrue(ok_good)
        self.assertEqual(vh_good, ["creator_a", "creator_b"])

        src = (ROOT / "workflows" / "wf6c_auto_sample_approver.py").read_text(encoding="utf-8")
        self.assertIn("write_verifier.verify_sample_approval_after_reload", src)
        self.assertLess(src.index("verify_sample_approval_after_reload"), src.index("_record_today_approved(cap_ledger, verified_approved_handles"))

    def test_64_reload_verify_budget_and_roi_rejects_unpersisted_mutation(self):
        """ORD_20261226_010 ⑤ (Test 2/3 — Budget/ROI):
        Must reject when post-reload re-read value does not match expected target (e.g. stayed 1,000,000₫ instead of 100,000₫)."""
        import write_verifier

        ok_bad, why_bad = write_verifier.verify_budget_or_roi_after_reload("budget", "100000", "1,000,000")
        self.assertFalse(ok_bad, f"Unpersisted budget must fail! {why_bad}")
        ok_none, _ = write_verifier.verify_budget_or_roi_after_reload("budget", "100000", None)
        self.assertFalse(ok_none)
        ok_good, _ = write_verifier.verify_budget_or_roi_after_reload("budget", "100000", "100,000")
        self.assertTrue(ok_good)

        ok_roi_bad, _ = write_verifier.verify_budget_or_roi_after_reload("roi", "3.6", "2.5")
        self.assertFalse(ok_roi_bad)
        ok_roi_good, _ = write_verifier.verify_budget_or_roi_after_reload("roi", "3.6", "3.60")
        self.assertTrue(ok_roi_good)

        src = (ROOT / "workflows" / "wf12_gmvmax_tuner.py").read_text(encoding="utf-8")
        self.assertIn("page.reload(", src)
        self.assertIn("write_verifier.verify_budget_or_roi_after_reload", src)
        self.assertLess(src.index("verify_budget_or_roi_after_reload"), src.index("guardrails.log_change("))

    def test_65_reload_verify_listing_rejects_missing_images_or_errors(self):
        """ORD_20261226_010 ⑤ (Test 3/3 — Listing Update):
        Must reject listing updates if post-reload page has 0 main images, offline status, or error banners."""
        import write_verifier

        ok_zero, _ = write_verifier.verify_listing_after_reload({"mainThumbs": 0, "descImgs": 4, "isLive": True, "errors": []})
        self.assertFalse(ok_zero)
        ok_off, _ = write_verifier.verify_listing_after_reload({"mainThumbs": 5, "descImgs": 4, "isLive": False, "errors": []})
        self.assertFalse(ok_off)
        ok_err, _ = write_verifier.verify_listing_after_reload({"mainThumbs": 5, "descImgs": 4, "isLive": True, "errors": ["图片上传失败"]})
        self.assertFalse(ok_err)
        ok_good, _ = write_verifier.verify_listing_after_reload({"mainThumbs": 5, "descImgs": 4, "isLive": True, "errors": []})
        self.assertTrue(ok_good)

        src = (ROOT / "workflows" / "wf9_v3_listing_updater.py").read_text(encoding="utf-8")
        self.assertIn("write_verifier.verify_listing_after_reload", src)

    def test_66_creator_outreach_30d_dedup_blocks_repeat_within_30_days(self):
        """ORD_20261226_010 ⑥:
        Same creator MUST NOT be invited more than once within 30 days on the same shop (even across different SKUs),
        and becomes eligible again after 30 days."""
        import tempfile
        import creator_outreach_dedup as dedup

        with tempfile.TemporaryDirectory() as td:
            lp = Path(td) / "dedup_30d.json"
            t0 = 1_798_300_000.0
            n = dedup.record_invited_handles("b_shop", ["@Creator_Alpha", "creator_beta"], product_id="PID_01B", invitation_id="INV_1", now_ts=t0, ledger_path=lp)
            self.assertEqual(n, 2)

            # Day 1 & Day 29.9 -> MUST block Creator_Alpha even for a different SKU!
            elig_d1, skip_d1 = dedup.filter_eligible_handles("b_shop", ["creator_alpha", "new_creator"], now_ts=t0 + 86400, ledger_path=lp)
            self.assertEqual(elig_d1, ["new_creator"])
            self.assertEqual(skip_d1, ["creator_alpha"])

            blocked_d29, _ = dedup.is_blocked_within_days("b_shop", "CREATOR_ALPHA", now_ts=t0 + 29.9 * 86400, ledger_path=lp)
            self.assertTrue(blocked_d29)

            # Different shop (c_shop) is tracked independently; Day 30.1 on b_shop -> eligible again!
            blocked_c, _ = dedup.is_blocked_within_days("c_shop", "creator_alpha", now_ts=t0 + 86400, ledger_path=lp)
            self.assertFalse(blocked_c)
            blocked_d31, _ = dedup.is_blocked_within_days("b_shop", "creator_alpha", now_ts=t0 + 30.1 * 86400, ledger_path=lp)
            self.assertFalse(blocked_d31)

        wf3h_src = (ROOT / "workflows" / "wf3h_b_nosample_daily_wave.py").read_text(encoding="utf-8")
        gncn_src = (ROOT / "workflows" / "gncn_affiliate_and_zalo_outreach.py").read_text(encoding="utf-8")
        self.assertIn("get_blocked_handles_30d", wf3h_src)
        self.assertIn("record_invited_handles", wf3h_src)
        self.assertIn("filter_eligible_handles", gncn_src)
        self.assertIn("record_invited_handles", gncn_src)

    def test_67_v2_shot_usage_caps_legacy_merge_and_no_wash_hacks(self):
        """ORD_20261226_007 Step 2 ⑤:
        V2 shot usage caps must enforce all pipeline_rules_v1.json limits (H: 2/7d/distinct_fw, default: 3/3d,
        shared<=1, no repeated adjacent pairs, external source<=60%, fullscreen faces<=1, BGM<=3/wk, voice<=3/batch,
        cross_shop_reuse=False), idempotently merge legacy clip_usage_ledger.json counts, and exclude legacy
        micro-speed / color-shift / mirror wash tricks."""
        import tempfile
        import sys
        v2_dir = str(ROOT / "video_factory_v2")
        if v2_dir not in sys.path:
            sys.path.insert(0, v2_dir)
        import shot_usage_ledger_v2 as sul

        # 1) Verify ZERO legacy wash tricks exist in executable code / function names of V2 modules
        import ast
        for fname in ("shot_usage_ledger_v2.py", "auto_shot_scheduler_v2.py"):
            src_txt = (ROOT / "video_factory_v2" / fname).read_text(encoding="utf-8")
            tree = ast.parse(src_txt)
            doc_nodes = set()
            for node in ast.walk(tree):
                if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
                    first = node.body[0]
                    if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                        doc_nodes.add(id(first.value))
            exec_tokens = []
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    exec_tokens.append(node.name.lower())
                elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in doc_nodes:
                    exec_tokens.append(node.value.lower())
            blob = " ".join(exec_tokens)
            for forbidden in ("hflip", "micro_speed", "color_shift", "hue=", "eq=brightness"):
                self.assertNotIn(forbidden, blob, f"Legacy wash trick `{forbidden}` MUST NOT enter executable code of {fname}!")

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            led = sul.ShotUsageLedgerV2("test_sku_v2", ledger_path=td_p / "led.json")
            t0 = 1_798_300_000.0

            s_h = {"shot_id": "H1", "role": "H", "source_id": "S1", "source_file": "fm_seed_12345.mp4", "duration": 3.0, "face": True, "person_id": "P1", "sha256": "aaa111"}
            s_c = {"shot_id": "C1", "role": "C", "source_id": "S2", "source_file": "fm_seed_22222.mp4", "duration": 3.0, "face": False, "person_id": "none", "sha256": "bbb222"}
            s_d = {"shot_id": "D1", "role": "D", "source_id": "S2", "source_file": "fm_seed_22222.mp4", "duration": 4.2, "face": False, "person_id": "none", "sha256": "ccc333"}
            s_r = {"shot_id": "R1", "role": "R", "source_id": "S3", "source_file": "fm_seed_33333.mp4", "duration": 3.5, "face": True, "person_id": "P2", "sha256": "ddd444"}

            # Legacy merge (exact sha256 + source lineage) must be idempotent!
            leg_p = td_p / "legacy.json"
            leg_p.write_text(json.dumps({
                "skus": {
                    "test_sku_v2": {
                        "clips": {
                            "aaa111": {"sha256": "aaa111", "sample_name": "old_h1.mp4", "total_uses": 1, "slot_uses": {"01_hook_pain": 1}, "last_used_ts": t0 - 10 * 86400},
                            "fff999": {"sha256": "fff999", "sample_name": "wf24b_fm_seed_22222_01.mp4", "total_uses": 1, "slot_uses": {"04_product_closeup": 1}, "last_used_ts": t0 - 10 * 86400},
                        }
                    }
                }
            }), encoding="utf-8")
            m1 = led.merge_historical_ledgers([s_h, s_c, s_d, s_r], legacy_global_path=leg_p, v2_old_ledger_path=td_p / "none.json", scan_v2_video_dirs=[])
            m2 = led.merge_historical_ledgers([s_h, s_c, s_d, s_r], legacy_global_path=leg_p, v2_old_ledger_path=td_p / "none.json", scan_v2_video_dirs=[])
            self.assertEqual(m1["matched_exact_sha256"], 1)
            self.assertEqual(m1["matched_source_lineage"], 1)
            self.assertEqual(led.data["shots"]["H1"]["effective_uses"], 1)
            self.assertEqual(led.data["shots"]["C1"]["effective_uses"], 1)
            self.assertEqual(m2["matched_exact_sha256"], 1)  # Idempotent: no double counting!
            self.assertEqual(led.data["shots"]["H1"]["effective_uses"], 1)

            # Cross-shop isolation: H1 used in B_shop -> MUST block in C_shop!
            ok_cshop, r_cshop = led.shot_eligibility(s_h, role="H", framework="F1", shop="C_shop", ref_ts=t0)
            self.assertFalse(ok_cshop)
            self.assertTrue(any("cross_shop_forbidden" in x for x in r_cshop))

            # Record video V1 using H1 -> C1 -> D1 in F1 at t0
            led.record_video_usage(
                video_id="V1", shot_sequence=["H1", "C1", "D1"], framework="F1", shop="B_shop",
                used_ts=t0, hook_sentence="Kính mờ đục toàn cặn canxi!", title_vi="Title One",
                bgm_track_id="bgm_home_01", shot_roles={"H1": "H", "C1": "C", "D1": "D"}, save=False,
            )
            # H1 now has effective_uses=2 (1 legacy + 1 V2) -> retired!
            ok_h_ret, r_h_ret = led.shot_eligibility(s_h, role="H", framework="F2", shop="B_shop", ref_ts=t0 + 10 * 86400)
            self.assertFalse(ok_h_ret)
            self.assertTrue(any("H_max_uses_reached" in x for x in r_h_ret))

            # Test H distinct framework + 7d cooldown on fresh H2
            s_h2 = {"shot_id": "H2", "role": "H", "source_id": "S4", "duration": 3.0, "face": False, "person_id": "none"}
            led.record_video_usage(video_id="V_H2", shot_sequence=["H2"], framework="F1", shop="B_shop", used_ts=t0, save=False)
            ok_cd, r_cd = led.shot_eligibility(s_h2, role="H", framework="F2", shop="B_shop", ref_ts=t0 + 3 * 86400)
            self.assertFalse(ok_cd)
            self.assertTrue(any("H_cooldown_active" in x for x in r_cd))
            ok_same_fw, r_same_fw = led.shot_eligibility(s_h2, role="H", framework="F1", shop="B_shop", ref_ts=t0 + 8 * 86400)
            self.assertFalse(ok_same_fw)
            self.assertTrue(any("H_same_framework_forbidden" in x for x in r_same_fw))
            ok_diff_fw, _ = led.shot_eligibility(s_h2, role="H", framework="F2", shop="B_shop", ref_ts=t0 + 8 * 86400)
            self.assertTrue(ok_diff_fw)

            # Test D 3d cooldown & 3-use cap
            ok_d_cd, r_d_cd = led.shot_eligibility(s_d, role="D", framework="F2", shop="B_shop", ref_ts=t0 + 1 * 86400)
            self.assertFalse(ok_d_cd)
            self.assertTrue(any("cooldown_active" in x for x in r_d_cd))

            # Test shared shots > 1, repeated adjacent pair, external source > 60%, fullscreen faces > 1, duplicate hook/title
            ok_bad, viols = led.validate_video_plan(
                video_id="V2", framework="F1", template="native_fullscreen",
                shots_with_durations=[
                    {"shot_id": "C1", "role": "C", "source_id": "S2", "alloc_dur": 3.0, "face": True, "person_id": "P1"},
                    {"shot_id": "D1", "role": "D", "source_id": "S2", "alloc_dur": 12.0, "face": True, "person_id": "P2"},
                    {"shot_id": "R1", "role": "R", "source_id": "S3", "alloc_dur": 3.0, "face": False, "person_id": "none"},
                ],
                shop="B_shop", hook_sentence="Kính mờ đục toàn cặn canxi!", title_vi="Title One",
                ref_ts=t0 + 10 * 86400,
            )
            self.assertFalse(ok_bad)
            joined = " | ".join(viols)
            self.assertIn("shared_shots_exceeded", joined)
            self.assertIn("repeated_adjacent_pair", joined)
            self.assertIn("external_source_ratio_exceeded", joined)
            self.assertIn("fullscreen_faces_exceeded", joined)
            self.assertIn("duplicate_hook_sentence", joined)
            self.assertIn("duplicate_title", joined)

            # F4 (half_card_b2_top65) MUST be exempt from max_faces_fullscreen=1, and self_shoot exempt from 60% ratio!
            ok_f4, v_f4 = led.validate_video_plan(
                video_id="V3", framework="F4", template="half_card_b2_top65",
                shots_with_durations=[
                    {"shot_id": "F4_1", "role": "H", "source_id": "SELF1", "is_self_shoot": True, "alloc_dur": 10.0, "face": True, "person_id": "PA"},
                    {"shot_id": "F4_2", "role": "D", "source_id": "S9", "is_self_shoot": False, "alloc_dur": 4.0, "face": True, "person_id": "PB"},
                ],
                shop="B_shop", ref_ts=t0 + 10 * 86400,
            )
            self.assertTrue(ok_f4, f"F4 multi-face & self-shoot should pass! Got: {v_f4}")

            # Voice batch cap <= 3
            ok_vc, _ = led.validate_batch_voice_cap([{"persona_id": "vn_saigon_mom"}] * 4)
            self.assertFalse(ok_vc)
            ok_vc_good, _ = led.validate_batch_voice_cap([{"persona_id": "vn_saigon_mom"}] * 3 + [{"persona_id": "vn_genz_beauty"}])
            self.assertTrue(ok_vc_good)

    def test_68_v2_auto_shot_scheduler_fallback_and_machine_check(self):
        """ORD_20261226_007 Step 3 ⑥:
        Auto shot-scheduler must generate machine-checkable batch plans, auto-fallback on missing H/S_multi,
        confine pain-hook-only shots strictly to role H, and reduce batch count with shoot deficit list when short."""
        import tempfile
        import sys
        v2_dir = str(ROOT / "video_factory_v2")
        if v2_dir not in sys.path:
            sys.path.insert(0, v2_dir)
        import auto_shot_scheduler_v2 as sched
        import shot_usage_ledger_v2 as sul

        def _make_shots(role_counts: dict[str, int], multi_s: bool = True, pain_h: int = 0) -> list[dict]:
            out = []
            idx = 0
            for rl, cnt in role_counts.items():
                for i in range(cnt):
                    idx += 1
                    src = f"V{(idx % 14) + 1:03d}"
                    is_pain = (rl == "H" and i < pain_h)
                    out.append({
                        "shot_id": f"{src}_{rl}{i+1}",
                        "sop_name": f"TST_{rl}_{src}_{i+1:02d}",
                        "role": rl,
                        "source_id": src,
                        "source_vid": src,
                        "source_file": f"{src}.mp4",
                        "face": False,
                        "person_id": "none",
                        "duration": 4.2 if rl == "D" else 3.4,
                        "continuous_4s": (rl == "D"),
                        "is_multi_item": (rl == "S" and multi_s),
                        "is_pain_hook_only": is_pain,
                        "clean_text_free": True,
                        "score": 9,
                    })
            return out

        truth_mock = {"sku": "test_sched", "batch_code": "#TST", "in_stock": False, "real_shop_questions_vi": ["Có trầy kính không shop?"]}

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            # Case A: Healthy 60-shot library -> full 6/6 machine-checkable batch
            lib_a = td_p / "lib_a.json"
            lib_a.write_text(json.dumps({"sku": "test_sched", "shots": _make_shots({"H": 12, "C": 8, "D": 16, "R": 10, "K": 8, "S": 6}, multi_s=True, pain_h=4)}), encoding="utf-8")
            led_a = sul.ShotUsageLedgerV2("test_sched", ledger_path=td_p / "led_a.json")
            res_a = sched.schedule_sku_batch("test_sched", max_videos=6, library_path=lib_a, ledger=led_a, truth=truth_mock)
            self.assertEqual(res_a["planned_count"], 6, f"Expected 6/6 on healthy lib, got: {res_a['reduction_reasons']}")
            self.assertTrue(res_a["batch_machine_check"]["all_passed"])
            for v in res_a["videos"]:
                self.assertTrue(v["machine_check"]["all_passed"])
                self.assertTrue(v["machine_check"]["upload_blocked_until_in_stock"])
                for sh in v["shots"]:
                    if sh["is_pain_hook_only"]:
                        self.assertEqual(sh["role"], "H")

            # Case B: Missing H -> auto-fallback from F1 to F2/F3 (no hard fail!)
            lib_b = td_p / "lib_b.json"
            lib_b.write_text(json.dumps({"sku": "test_sched", "shots": _make_shots({"H": 0, "C": 8, "D": 16, "R": 10, "K": 8, "S": 6}, multi_s=True)}), encoding="utf-8")
            led_b = sul.ShotUsageLedgerV2("test_sched", ledger_path=td_p / "led_b.json")
            res_b = sched.schedule_sku_batch("test_sched", max_videos=4, library_path=lib_b, ledger=led_b, truth=truth_mock)
            self.assertGreaterEqual(res_b["planned_count"], 2)
            self.assertTrue(any(ev["requested"] == "F1" and ev["switched_to"] in ("F2", "F3") for ev in res_b["fallback_events"]))
            self.assertTrue(res_b["batch_machine_check"]["all_passed"])

            # Case C: Missing S_multi -> F6 falls back to F1
            lib_c = td_p / "lib_c.json"
            lib_c.write_text(json.dumps({"sku": "test_sched", "shots": _make_shots({"H": 12, "C": 8, "D": 16, "R": 10, "K": 8, "S": 6}, multi_s=False)}), encoding="utf-8")
            led_c = sul.ShotUsageLedgerV2("test_sched", ledger_path=td_p / "led_c.json")
            res_c = sched.schedule_sku_batch("test_sched", max_videos=6, library_path=lib_c, ledger=led_c, truth=truth_mock)
            self.assertTrue(any(ev["requested"] == "F6" and ev["switched_to"] == "F1" for ev in res_c["fallback_events"]))
            self.assertTrue(res_c["batch_machine_check"]["all_passed"])

            # Case D: Sparse library -> honestly reduces count + writes deficit shoot list
            lib_d = td_p / "lib_d.json"
            lib_d.write_text(json.dumps({"sku": "test_sched", "shots": _make_shots({"H": 1, "C": 1, "D": 1, "R": 0, "K": 0, "S": 0})}), encoding="utf-8")
            led_d = sul.ShotUsageLedgerV2("test_sched", ledger_path=td_p / "led_d.json")
            res_d = sched.schedule_sku_batch("test_sched", max_videos=6, library_path=lib_d, ledger=led_d, truth=truth_mock)
            self.assertEqual(res_d["planned_count"], 0)
            self.assertGreater(len(res_d["deficit_shoot_list"]), 0)

    def test_69_v2_commercial_bgm_ducking_and_inventory_dashboard(self):
        """ORD_20261226_007 Step 3 ⑦ & ⑧:
        12-track commercial BGM registry must pass strict license audit (3 per mood, zero ripped audio),
        ducking mixer must enforce -14 LUFS voice / -14 dB BGM sidechain ducking & run end-to-end FFmpeg mix,
        and daily 08:00 inventory dashboard must report all 4 SKUs against pipeline_rules_v1.json buffers."""
        import subprocess
        import tempfile
        import sys
        v2_dir = str(ROOT / "video_factory_v2")
        if v2_dir not in sys.path:
            sys.path.insert(0, v2_dir)
        import bgm_mixer_v2 as bgm
        import config as v2cfg
        import inventory_dashboard_v2 as dash

        # 1) Commercial 12-track registry validation
        reg = bgm.load_bgm_registry()
        ok, errs = bgm.validate_bgm_registry(reg)
        self.assertTrue(ok, f"BGM registry validation failed: {errs}")
        self.assertGreaterEqual(len(reg["tracks"]), 12)

        # Weekly track cap <= 3
        t1 = bgm.pick_bgm_track(["upbeat_light"], recent_track_counts={"bgm_upbeat_01": 3, "bgm_upbeat_02": 3, "bgm_upbeat_03": 3}, max_uses_per_week=3, registry=reg)
        self.assertIsNone(t1)
        t2 = bgm.pick_bgm_track(["upbeat_light"], recent_track_counts={"bgm_upbeat_01": 3}, max_uses_per_week=3, registry=reg)
        self.assertIsNotNone(t2)
        self.assertNotEqual(t2["track_id"], "bgm_upbeat_01")

        # 2) Ducking filter string & real 2s FFmpeg audio-ducking mix smoke test
        fc = bgm.build_ducking_filter_complex(duration_sec=2.0, voice_lufs=-14.0, bgm_below_voice_db=14.0, ducking=True)
        self.assertIn("loudnorm=I=-14.0", fc)
        self.assertIn("loudnorm=I=-28.0", fc)
        self.assertIn("sidechaincompress", fc)

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            vin = td_p / "voice_in.mp4"
            bgm_wav = td_p / "bgm_in.wav"
            vout = td_p / "mixed_out.mp4"
            subprocess.run(
                [v2cfg.FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                 "-f", "lavfi", "-i", "color=c=black:s=160x160:d=2:r=15",
                 "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
                 "-c:v", "libx264", "-c:a", "aac", "-shortest", str(vin)],
                check=True,
            )
            subprocess.run(
                [v2cfg.FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                 "-f", "lavfi", "-i", "sine=frequency=220:duration=2", str(bgm_wav)],
                check=True,
            )
            # Reject non-commercial track
            with self.assertRaises(ValueError):
                bgm.mix_bgm_into_video(vin, bgm_wav, vout, 2.0, track_meta={"track_id": "bad", "commercial_ok": False, "license_url": ""})
            # Valid commercial track mixes cleanly with sidechain ducking
            meta = bgm.mix_bgm_into_video(vin, bgm_wav, vout, 2.0, track_meta=reg["tracks"][0])
            self.assertTrue(meta["enabled"])
            self.assertTrue(meta["ducking"])
            self.assertEqual(meta["voice_lufs"], -14.0)
            self.assertEqual(meta["bgm_target_lufs"], -28.0)
            self.assertTrue(vout.exists() and vout.stat().st_size > 2000)

        # 3) Daily 08:00 inventory dashboard structure check
        payload, md = dash.generate_inventory_dashboard(shop="B_shop")
        self.assertEqual(len(payload["skus"]), 4)
        self.assertEqual(payload["buffer_thresholds"]["raw_pending_min"], 30)
        self.assertEqual(payload["buffer_thresholds"]["qa_queue_max"], 12)
        self.assertTrue(payload["bgm_vault"]["registry_valid"])
        self.assertIn("每日 08:00 库存看板", md)
        self.assertIn("bathroom_magic_eraser_vn", md)

    def test_70_bc_new_sku_free_sample_manual_only_and_c_turbo_zero_ads(self):
        """Boss directive (2026-12-27 13:03):
        1) B-shop 4 in-stock Monday-inbound new SKUs (#N8/#06/#01B/#04) enable free_sample=True
           with HARD-LOCKED manual approval (`is_free_sample_auto_review: false`); old 4 core SKUs stay free_sample=False.
        2) C-shop 6-SKU Turbo API outreach preserves L0 zero-ad-account guard, 30d dedup, conflict_check,
           and manual-only sample review."""
        import wf3h_b_nosample_daily_wave as wf3h
        import gncn_affiliate_and_zalo_outreach as gncn

        new_skus = [s for s in wf3h.B_NOSAMPLE_SKUS if s.get("is_new_sku")]
        old_skus = [s for s in wf3h.B_NOSAMPLE_SKUS if not s.get("is_new_sku")]
        self.assertEqual(len(new_skus), 6)
        self.assertEqual(len(old_skus), 4)
        for s in new_skus:
            self.assertTrue(s.get("free_sample"), f"New SKU {s['sku']} must enable free_sample=True")
            self.assertIn("0Đ", s["msg_vi"])
            self.assertLessEqual(len(s["msg_vi"]), 495)
        for s in old_skus:
            self.assertFalse(s.get("free_sample"), f"Old SKU {s['sku']} must keep free_sample=False")

        wf3h_src = (ROOT / "workflows" / "wf3h_b_nosample_daily_wave.py").read_text(encoding="utf-8")
        self.assertNotIn("is_free_sample_auto_review: true", wf3h_src)
        self.assertIn("is_free_sample_auto_review: false", wf3h_src)

        gncn_src = (ROOT / "workflows" / "gncn_affiliate_and_zalo_outreach.py").read_text(encoding="utf-8")
        self.assertIn("def run_target_outreach_turbo_api", gncn_src)
        self.assertIn("assert_safe_url", gncn_src)
        self.assertIn("conflict_check", gncn_src)
        self.assertIn("has_free_sample: true, is_free_sample_auto_review: false", gncn_src)
        self.assertNotIn("is_free_sample_auto_review: true", gncn_src)
        prio = gncn._build_c_shop_priority_handles(set(), limit=50)
        self.assertGreater(len(prio), 20)

    def test_71_wf3i_6sku_poach_first_then_high_sales_15_5(self):
        """Boss directive (2026-12-27 13:49):
        1) Phase 1 original-shop poaching enforces std_comm = orig + 2..5% (+5% Ads), ZERO free sample,
           Big-Team 5,000m² Bình Dương warehouse copy, and strict C-shop anti-association (0 Kim Cát words, 0 Ads touch).
        2) Phase 2 high-sales relevant creators enforce exact 15%+5% with manual-review-only Free Sample.
        3) WF3H new SKUs align to 15%+5% manual-only Free Sample."""
        import wf3e_fastmoss_6sku_original_creators as wf3e
        import wf3i_6sku_poach_and_scale as wf3i
        import wf3h_b_nosample_daily_wave as wf3h

        # 6 benchmark SKUs present in harvester
        codes = [s["code"] for s in wf3e.SIX_SKU_BENCHMARKS]
        self.assertEqual(set(codes), {"#N8", "#06", "#04", "#01B", "#07", "#14"})

        # Phase 1 commission math strictly +2..+5% over original + 5% Ads
        for orig in (8, 10, 11, 15):
            p_std, p_ads = wf3i.compute_poach_commission(orig)
            self.assertGreaterEqual(p_std - orig, 2)
            self.assertLessEqual(p_std - orig, 5)
            self.assertEqual(p_ads, 5)

        # Phase 1 & Phase 2 copy: <=495 chars, zero truncation, big-team wording, strict C-shop anti-association
        for code in codes:
            mb = wf3i.build_phase1_poach_msg_vi(code, 10, 14, 5, "Kim Cát")
            mc = wf3i.build_phase1_poach_msg_vi(code, 10, 14, 5, "Góc Nhà Của Nàng")
            m2 = wf3i.build_phase2_freesample_msg_vi(code)
            for m in (mb, mc, m2):
                self.assertLessEqual(len(m), 495)
                self.assertTrue(m.endswith("❤️"))
                self.assertIn("Tổng kho", m)
            self.assertIn("KHÔNG cần chờ mẫu", mb)
            self.assertIn("KHÔNG cần chờ mẫu", mc)
            self.assertNotIn("Kim Cát", mc)
            self.assertIn("Góc Nhà Của Nàng", mc)
            self.assertIn("TẶNG MẪU MIỄN PHÍ 0Đ", m2)
            self.assertIn("15% chuẩn + 5% Ads", m2)

        # Phase 2 constants & source-level guardrails
        self.assertEqual(wf3i.PHASE2_STD_COMM, 15)
        self.assertEqual(wf3i.PHASE2_ADS_COMM, 5)
        wf3i_src = (ROOT / "workflows" / "wf3i_6sku_poach_and_scale.py").read_text(encoding="utf-8")
        self.assertNotIn("is_free_sample_auto_review: true", wf3i_src)
        self.assertIn("gncn.assert_safe_url", wf3i_src)
        self.assertIn("conflict_check", wf3i_src)
        self.assertIn("has_free_sample=False", wf3i_src)
        self.assertGreaterEqual(wf3i_src.count("AbortController"), 2, "Every in-page fetch in WF3I must use AbortController timeout!")
        self.assertIn("Promise.race([fetchPromise, watchdogPromise])", wf3i_src, "WF3I must race fetch against secsdk DOM-CAPTCHA watchdog!")
        self.assertNotIn("await sleep(", wf3i_src, "WF3I must pace via Python time.sleep, NEVER in-JS sleep loops (avoids Chrome background-tab throttling)!")

        # WF3H new SKUs aligned to 15%+5%
        for s in wf3h.B_NOSAMPLE_SKUS:
            if s.get("is_new_sku"):
                self.assertEqual(s["std_comm"], 15)
                self.assertEqual(s["ads_comm"], 5)

    def test_72_wf3f_6sku_orig_priority_and_wf31_high_gmv_fallback(self):
        """Boss directive (2026-12-27 21:35):
        1) WF3F prioritizes 6-SKU original-shop creators (`fm_orig_%`) first when harvesting Zalo phones
           while preserving calm anti-risk limits (<=8 profiles/run, 8-14s delay).
        2) WF31 removes the hard `< 1000000000` block and orders mid-tier (<1B) first with >=1B high-sales fallback
           (and `fm_orig_%` at top priority within each tier) so daily 20-25 Zalo add target never starves."""
        wf3f_src = (ROOT / "workflows" / "wf3f_affiliate_zalo_harvester.py").read_text(encoding="utf-8")
        self.assertIn("source LIKE '%fm_orig_%'", wf3f_src)
        self.assertIn("checked_handles_lower", wf3f_src)
        self.assertIn("cdp_connect_timeout", wf3f_src)

        wf31_src = (ROOT / "workflows" / "wf31_zalo_web_koc_cs.py").read_text(encoding="utf-8")
        self.assertNotIn("AND COALESCE(gmv_vnd, 0) < 1000000000", wf31_src)
        self.assertIn("CASE WHEN COALESCE(gmv_vnd, 0) < 1000000000 THEN 0 ELSE 1 END", wf31_src)
        self.assertIn("WHEN source LIKE '%fm_orig_%' THEN 0", wf31_src)
        self.assertIn("[SKIP/POST_CLICK]", wf31_src)

        wf30_src = (ROOT / "workflows" / "wf30_koc_zalo_crm.py").read_text(encoding="utf-8")
        self.assertIn("CASE WHEN source LIKE '%fm_orig_%' THEN 0 ELSE 1 END", wf30_src)
        wf0_src = (ROOT / "workflows" / "wf0_7x24_keepawake_watchdog.py").read_text(encoding="utf-8")
        self.assertIn("wf30_public_bio_zalo", wf0_src)

    def test_73_zalo_contact_card_screenshot_reply_and_rsi_noise_guards(self):
        """RSI cleanup & Zalo reply hardening (2026-12-27 22:55):
        1) Zalo 15s instant-reply daemon handles Zalo Contact Cards ('Thuỳ Dương 0796807453 Nhắn Tin')
           and short screenshot/delivery confirmations ('Dạ đây ạ') instead of falling into no_auto_match.
        2) rsi_telemetry ignores one-off interactive diag/probe workflows (*_diag / *_probe) so they never pollute triage.
        3) wf_rsi_triage_agent respects legacy_video_pipeline_paused.flag and skips stale 07b/WF29E alerts."""
        import tempfile
        import gncn_zalo_instant_reply_daemon as zdaemon
        import rsi_telemetry as rsi

        ledger = {"matched_links_sent": {}, "opt_out_creators": {}}
        act1, msg1, _ = zdaemon._classify_and_build_reply("Thuỳ Dương", "Thuỳ Dương 0796807453 Nhắn Tin", ledger)
        self.assertEqual(act1, "confirm_review")
        self.assertIn("@ID", msg1)

        act2, msg2, _ = zdaemon._classify_and_build_reply("Võ Loan Thảo", "Dạ đây ạ", ledger)
        self.assertEqual(act2, "confirm_review")
        self.assertIn("@ID", msg2)

        # RSI 06:15 self-heal: VN texting shorthand 'mẫu j' / 'nói rõ' must send full 6-SKU links
        act3, msg3, nums3 = zdaemon._classify_and_build_reply("Thu Yếnn", "Bạn nói rõ bên bạn là mẫu j nhiều đi ạ", ledger)
        self.assertEqual(act3, "matched_links")
        self.assertEqual(nums3, [1, 2, 3, 4, 5, 6])
        self.assertIn("Góc Nhà Của Nàng", msg3)

        # RSI 09:15 self-heal: polite refusal 'k thể nhận đc' -> opt_out_silent; 'trên tiktok à?' -> faq_reply
        act4, msg4, _ = zdaemon._classify_and_build_reply("Thu Yếnn", "Sản phẩm này mik k thể nhận đc nhé shop", ledger)
        self.assertEqual(act4, "opt_out_silent")
        self.assertEqual(msg4, "")
        self.assertIn("Thu Yếnn", ledger["opt_out_creators"])

        act5, msg5, _ = zdaemon._classify_and_build_reply("Trường Nguyễn", "Bạn gửi trực tiếp trên tiktok à?", ledger)
        self.assertEqual(act5, "faq_reply")
        self.assertIn("TikTok Shop", msg5)

        # RSI 12:15 self-heal: 'Dạ anh báo giúp em nha' -> matched_links; WF6 pinned to 9223 + 3x CDP retry
        act6, msg6, nums6 = zdaemon._classify_and_build_reply("Phan Mỹ Tâm", "Dạ anh báo giúp em nha", ledger)
        self.assertEqual(act6, "matched_links")
        self.assertEqual(nums6, [1, 2, 3, 4, 5, 6])
        wf0_src = (ROOT / "workflows" / "wf0_7x24_keepawake_watchdog.py").read_text(encoding="utf-8")
        self.assertIn('"wf6_aff_inbox", [(11, 0), (16, 0)], 12, [py, "-u", str(ROOT / "workflows/wf6_affiliate_inbox_and_followup.py"), "--cdp-port", "9223"]', wf0_src)
        wf6_src = (ROOT / "workflows" / "wf6_affiliate_inbox_and_followup.py").read_text(encoding="utf-8")
        self.assertIn("for attempt in range(1, 4):", wf6_src)

        # Pure polite acks must STILL remain ignore_polite (no spam loop!)
        act_pol, _, _ = zdaemon._classify_and_build_reply("Test", "Dạ ok cảm ơn shop ạ", ledger)
        self.assertEqual(act_pol, "ignore_polite")

        # Ad-hoc diag/probe workflows must NEVER insert into rsi_issues
        self.assertTrue(rsi.is_adhoc_diag_workflow("bshop_diag"))
        self.assertTrue(rsi.is_adhoc_diag_workflow("bshop_health_diag"))
        self.assertFalse(rsi.is_adhoc_diag_workflow("wf3f_affiliate_zalo_harvester"))
        with tempfile.TemporaryDirectory() as td:
            dbp = Path(td) / "rsi_test.db"
            fp = rsi.record_event("bshop_diag", "health", "one-off diag timeout", db_path=dbp)
            self.assertEqual(fp, "")
            self.assertEqual(rsi.list_issues(db_path=dbp), [])

        triage_src = (ROOT / "workflows" / "wf_rsi_triage_agent.py").read_text(encoding="utf-8")
        self.assertIn("legacy_video_pipeline_paused.flag", triage_src)

    def test_74_p1_bshop_official_api_hard_lock_v2_gates_and_dashboard(self):
        """Boss directive (2026-12-28 13:43): P1 B-shop Marketing API v1.3 full integration:
        1) Hard-locks ONLY B-shop (7711302844036775943 / 7494953502464379278); blocks C-shop & other advertiser IDs.
        2) Enforces Video Factory V2 double-gate (in_stock=true + 05_approved_ready / approved) before upload.
        3) Wires official API read-only data into WF12, WF27, WF19F, WF13 & 8788 Command Center (/api/bshop_official_api)."""
        import tempfile
        import tiktok_marketing_api_client as tt_api

        # 1) Single-shop L0 hard lock
        self.assertEqual(
            tt_api.assert_b_shop_only("7711302844036775943", "7494953502464379278"),
            ("7711302844036775943", "7494953502464379278"),
        )
        with self.assertRaises(PermissionError):
            tt_api.assert_b_shop_only("7711302844036775943", "7495154641057121753")  # C-shop forbidden!
        with self.assertRaises(PermissionError):
            tt_api.assert_b_shop_only("7711575627945541650", "7494953502464379278")  # Other OAuth advertiser forbidden!

        # 2) Video Factory V2 Double-Gate (in_stock + 05_approved_ready)
        with tempfile.TemporaryDirectory() as td:
            vroot = Path(td) / "TK_Video_Factory_V2"
            for sku, stock in (("sku_oos", False), ("sku_ok", True)):
                (vroot / "00_sku_truth" / sku).mkdir(parents=True)
                (vroot / "00_sku_truth" / sku / "truth.json").write_text(
                    json.dumps({"sku": sku, "in_stock": stock}), encoding="utf-8"
                )
                (vroot / "04_pending_review" / sku).mkdir(parents=True)
                (vroot / "05_approved_ready" / sku).mkdir(parents=True)
                (vroot / "04_pending_review" / sku / "p.mp4").write_bytes(b"00")
                (vroot / "05_approved_ready" / sku / "a.mp4").write_bytes(b"00")

            ok1, r1 = tt_api.check_v2_upload_gate("sku_oos", vroot / "05_approved_ready" / "sku_oos" / "a.mp4", v2_vault_root=vroot)
            self.assertFalse(ok1, f"Out-of-stock SKU must be blocked: {r1}")
            self.assertIn("in_stock=false", r1)

            ok2, r2 = tt_api.check_v2_upload_gate("sku_ok", vroot / "04_pending_review" / "sku_ok" / "p.mp4", v2_vault_root=vroot)
            self.assertFalse(ok2, f"Unapproved pending_review MP4 must be blocked: {r2}")
            self.assertIn("05_approved_ready", r2)

            ok3, r3 = tt_api.check_v2_upload_gate("sku_ok", vroot / "05_approved_ready" / "sku_ok" / "a.mp4", v2_vault_root=vroot)
            self.assertTrue(ok3, f"In-stock + approved_ready MP4 must pass: {r3}")

        # 3) Integration hooks present across WF12, WF27, WF19F, WF13, 05, 8788 WebUI
        self.assertIn("read_campaigns_for_wf12", (ROOT / "workflows" / "wf12_gmvmax_tuner.py").read_text(encoding="utf-8"))
        self.assertIn("pull_live_gmvmax_video_funnel_api", (ROOT / "workflows" / "wf27_video_asset_iteration_engine.py").read_text(encoding="utf-8"))
        self.assertIn("funnel_source", (ROOT / "workflows" / "wf19f_b_shop_weak_video_culler.py").read_text(encoding="utf-8"))
        self.assertIn("get_daily_ads_series", (ROOT / "workflows" / "wf13_daily_pnl.py").read_text(encoding="utf-8"))
        self.assertIn("check_v2_upload_gate", (ROOT / "engine" / "05_push_to_tiktok_ads.py").read_text(encoding="utf-8"))
        self.assertIn("/api/bshop_official_api", (ROOT / "web" / "app.py").read_text(encoding="utf-8"))
        self.assertIn("bshopApiPanel", (ROOT / "web" / "index.html").read_text(encoding="utf-8"))
        self.assertIn("/api/bshop_official_api", (ROOT / "tri_agent_hub" / "hub_web.py").read_text(encoding="utf-8"))
        self.assertIn("ckOfficialApiCard", (ROOT / "tri_agent_hub" / "index.html").read_text(encoding="utf-8"))

        # 4) Masking check: never expose raw token
        self.assertNotIn("abcdef1234567890", tt_api.mask_token("abcdef1234567890"))

    def test_75_bshop_6sku_arrived_v2_dynamic_unlock_and_07_14_sync(self):
        """Boss directive (2026-12-28 14:07 CST): All 6 Yiwu SKUs arrived in Ho Chi Minh / Binh Duong.
        1) WF5 must include #14 (1739046797641680270) & #07 (1739412889486132622) in SKU_PRODUCT_MAP,
           keep blocking legacy unverified files via is_in_transit_hold_sku(sku), while dynamically unlocking
           Video Factory V2 05_approved_ready MP4s once truth.json in_stock=true.
        2) WF3I & six_sku_original_creators_pool.json must both carry live B-shop #07 PID (1739412889486132622)."""
        import wf5_auto_creative_uploader as wf5
        import wf3i_6sku_poach_and_scale as wf3i

        self.assertEqual(wf5.SKU_PRODUCT_MAP["crevice_brush_vn"]["product_id"], "1739046797641680270")
        self.assertEqual(wf5.SKU_PRODUCT_MAP["peeler_stainless_y_vn"]["product_id"], "1739412889486132622")
        self.assertEqual(wf3i.SKU_META["#07"]["b_pid"], "1739412889486132622")

        pool = json.loads((ROOT / "config" / "six_sku_original_creators_pool.json").read_text(encoding="utf-8"))
        self.assertEqual(pool["skus"]["#07"]["b_pid"], "1739412889486132622")

        # Legacy unverified path stays held; V2 05_approved_ready path with in_stock=true unlocks dynamically
        self.assertTrue(wf5.is_in_transit_hold_sku("nano_hair_remover_vn"))
        self.assertTrue(
            wf5.is_in_transit_hold_sku(
                "nano_hair_remover_vn",
                r"D:\tk视频工作站\products\nano_hair_remover_vn\elite_v3\legacy_demo.mp4",
            )
        )
        truth_n8 = Path(r"E:\TK_Video_Factory_V2\00_sku_truth\nano_hair_remover_vn\truth.json")
        if truth_n8.exists() and json.loads(truth_n8.read_text(encoding="utf-8-sig")).get("in_stock"):
            self.assertFalse(
                wf5.is_in_transit_hold_sku(
                    "nano_hair_remover_vn",
                    r"E:\TK_Video_Factory_V2\05_approved_ready\nano_hair_remover_vn\N8_V2_Pilot01_NativeLegProof.mp4",
                )
            )

    def test_76_cdp_lock_hung_zombie_ttl_eviction(self):
        """Instant RSI fix (2026-12-28): Hung zombie process (5.5h PID 6856 on 9223) must be evicted
        automatically by acquire_cdp_lock once lock age exceeds max_lock_age_s."""
        import cdp_lock
        import time as _time
        import unittest.mock as _mock

        fake_port = 19987
        lpath = cdp_lock.lock_path_for_port(fake_port)
        try:
            lpath.parent.mkdir(parents=True, exist_ok=True)
            lpath.write_text(
                json.dumps({
                    "owner": "HUNG_ZOMBIE_TEST",
                    "port": fake_port,
                    "pid": 999999,
                    "acquired_at": "2026-12-28 00:00:00",
                    "acquired_ts": _time.time() - 5000,
                }),
                encoding="utf-8",
            )
            killed: list[int] = []
            with _mock.patch.object(cdp_lock, "_pid_alive", return_value=True), \
                 _mock.patch.object(cdp_lock, "_terminate_hung_pid", side_effect=lambda p: killed.append(p) or True), \
                 _mock.patch.object(cdp_lock, "_inline_rsi_log", return_value=None):
                with cdp_lock.acquire_cdp_lock("TEST_CALLER", wait_timeout_s=5, port=fake_port, max_lock_age_s=60):
                    cur = json.loads(lpath.read_text(encoding="utf-8"))
                    self.assertEqual(cur["owner"], "TEST_CALLER")
            self.assertEqual(killed, [999999])
        finally:
            lpath.unlink(missing_ok=True)

    def test_77_zalo_daemon_typo_and_channel_fit_intents(self):
        """Auto-healed RSI (2026-12-28 17:15): Common VN typo 'sản pẩm' and channel-fit inquiry
        'E xem có phù hợp kênh k ạ' must auto-send the 6-SKU catalog & 0Đ sample links."""
        import gncn_zalo_instant_reply_daemon as zd

        for sample_msg in (
            "Mình xem sản pẩm ạ",
            "E xem có phù hợp kênh k ạ",
            "Cho mình xem có hợp kênh không nhé",
        ):
            intent, reply, nums = zd._classify_and_build_reply("TestCreator", sample_msg, {})
            self.assertEqual(intent, "matched_links", f"Expected matched_links for {sample_msg!r}, got {intent}")
            self.assertEqual(nums, [1, 2, 3, 4, 5, 6])
            self.assertIn("tiktok.com", reply)

    def test_78_six_module_ops_suite_and_extension_v2_guards(self):
        """Boss approved (2026-12-28): First-principles 6-Module Operations Software Suite (8788 + Extension v2.0).
        Verifies:
          1) All 6 backend modules (`ops_suite_engine.py`) return valid structured payloads with zero secret leaks.
          2) L0 C-shop zero-ads hard lock in Python (`m1_toggle_campaign`/`m1_tune_campaign`), Extension v2
             `manifest.json` (`exclude_matches` blocking `/ads-creation*` & `ads.tiktok.com`), `main_bridge.js`, and `content.js`.
          3) Extension v2 exact Seller API wire protocol (`page_number=1`, `tab_id=2`, `data.promotions`).
          4) M4 sample smart scorer outputs Green/Yellow/Red with `auto_approve_blocked=True` (strictly manual approval).
          5) `b_affiliate_turbo_bridge` keeps legacy C-shop reject (`allow_c_shop=False`) while enabling v2 C-shop (`allow_c_shop=True`, `ads_allowed=False`).
          6) `web/app.py` exposes `/api/ops_suite/*` routes and `web/index.html` renders `#opsSuitePanel`."""
        import ops_suite_engine as suite
        import b_affiliate_turbo_bridge as bridge
        import tiktok_marketing_api_client as tt_api

        # 1) All 6 module state aggregators succeed cleanly
        ov = suite.get_suite_overview(force_refresh_ads=False)
        self.assertTrue(ov.get("ok"))
        self.assertTrue(ov.get("c_shop_ads_blocked"))
        mods = ov.get("modules") or {}
        for k in ("m1_ads", "m2_affiliate", "m3_catalog", "m4_samples", "m5_video_v2", "m6_dshop_zalo"):
            self.assertIn(k, mods)
            self.assertTrue(mods[k].get("ok"), f"Module {k} returned ok=False")
        # Real CRM creators table binding (not empty koc_creators)
        self.assertGreater(int(mods["m6_dshop_zalo"]["zalo"]["crm"]["total_creators"]), 500)
        self.assertGreater(int(mods["m6_dshop_zalo"]["zalo"]["crm"]["with_phone"]), 100)
        # WF27 weak-video summary parses cost_vnd / gmv_vnd properly
        wk = tt_api.get_weak_videos_summary(limit=10)
        self.assertTrue(wk.get("ok"))
        self.assertGreater(int(wk.get("total_creatives") or 0), 0)

        # 2) L0 C-shop hard lock in Python write controllers
        with self.assertRaises(PermissionError):
            suite.m1_toggle_campaign({"shop_id": "7495154641057121753", "campaign_id": "1885534789531921", "operation_status": "DISABLE"})
        with self.assertRaises(PermissionError):
            suite.m1_tune_campaign({"shop_id": "7495154641057121753", "campaign_id": "1885534789531921", "roas_bid": 3.5})

        # 3) Legacy vs v2 bootstrap contract
        self.assertFalse(bridge.get_bootstrap("7495154641057121753").get("ok"))
        c_boot = bridge.get_bootstrap("7495154641057121753", allow_c_shop=True)
        self.assertTrue(c_boot.get("ok"))
        self.assertFalse(c_boot.get("ads_allowed"))
        self.assertEqual(c_boot.get("shop_role"), "C")
        b_boot = bridge.get_bootstrap("7494953502464379278", allow_c_shop=True)
        self.assertTrue(b_boot.get("ok") and b_boot.get("ads_allowed"))
        self.assertEqual(len(b_boot.get("poach_6sku_presets") or []), 6)

        # 4) M4 sample smart scorer: Green / Yellow / Red & NEVER auto-approves
        scored = suite.score_sample_applicants([
            {"handle": "koc_top", "gmv_30d_vnd": 25000000, "units_30d": 180, "followers": 25000, "avg_views": 4000, "sample_post_rate_pct": 85, "category_match": True},
            {"handle": "koc_mid", "gmv_30d_vnd": 6000000, "units_30d": 35, "followers": 3000, "avg_views": 1000, "sample_post_rate_pct": 50, "category_match": True},
            {"handle": "koc_zero", "gmv_30d_vnd": 0, "units_30d": 0, "followers": 100, "avg_views": 20, "sample_post_rate_pct": 0, "category_match": False},
        ])
        self.assertEqual([x["tier"] for x in scored], ["GREEN_RECOMMEND", "YELLOW_REVIEW", "RED_SKIP_LOW_ROI"])
        self.assertTrue(all(x["auto_approve_blocked"] is True for x in scored))

        # 5) Extension v2.0 manifest, main_bridge, content guards
        ext_dir = ROOT / "chrome_extensions" / "kimcat_b_affiliate_turbo"
        mf = json.loads((ext_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(mf.get("version"), "2.0.0")
        for cs in mf.get("content_scripts") or []:
            ex = cs.get("exclude_matches") or []
            self.assertIn("*://*/ads-creation*", ex)
            self.assertIn("*://ads.tiktok.com/*", ex)
        main_js = (ext_dir / "main_bridge.js").read_text(encoding="utf-8")
        self.assertIn("page_number=1&page_size=50", main_js)
        self.assertIn("tab_id=2", main_js)
        self.assertIn("is_free_sample_auto_review: false", main_js)
        content_js = (ext_dir / "content.js").read_text(encoding="utf-8")
        self.assertIn("kc-poach6-select", content_js)
        self.assertIn("save_contacts", content_js)

        # 6) web/app.py & web/index.html wiring
        app_src = (ROOT / "web" / "app.py").read_text(encoding="utf-8")
        for route in ("/api/ops_suite/overview", "/api/ops_suite/m1_ads/toggle", "/api/ops_suite/m3_catalog/sync", "/api/ops_suite/m4_samples/score", "/api/ops_suite/m5_video_v2/action"):
            self.assertIn(route, app_src)
        idx_src = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="opsSuitePanel"', idx_src)
        self.assertIn("loadOpsSuite", idx_src)

    def test_79_c_shop_corp_site_zero_ads_and_p0_p2_scope_lock(self):
        """Boss directive (2026-12-28): C-shop (`Góc Nhà Của Nàng`) P0 (Fulfillment/Shoppable Video) + P2 (TikTok
        Content Posting API) isolated portal (`docs/gncn_corp_site/`).
        Enforces L0 hard lock: ZERO Marketing API / Advertising / GMV Max references anywhere in C-shop portal."""
        import py_compile

        gncn_dir = ROOT / "docs" / "gncn_corp_site"
        required = (
            "index.html",
            "privacy-policy.html",
            "terms-of-service.html",
            "oauth-callback.html",
            "publisher.html",
            "publisher_api.py",
            "nginx_static.conf",
            "styles.css",
        )
        for fn in required:
            p = gncn_dir / fn
            self.assertTrue(p.exists(), f"Missing C-shop corp site file: {fn}")
            txt = p.read_text(encoding="utf-8")
            # L0 ZERO-ADS LOCK across every public HTML/Python file!
            for forbidden in ("Marketing API", "GMV Max", "advertiser_id", "Advertising Policies", "ad_account"):
                self.assertNotIn(forbidden.lower(), txt.lower(), f"L0 VIOLATION: {forbidden!r} found in {fn}")

        py_compile.compile(str(gncn_dir / "publisher_api.py"), doraise=True)
        api_src = (gncn_dir / "publisher_api.py").read_text(encoding="utf-8")
        self.assertIn("gocnha.vnoms88.cfd/oauth/callback", api_src)
        self.assertIn('PORT", "8092"', api_src)
        self.assertIn("user.info.basic,video.list,video.upload,video.publish", api_src)

        idx_html = (gncn_dir / "index.html").read_text(encoding="utf-8")
        self.assertIn("CÔNG TY TNHH DONGDING CÔNG THƯƠNG", idx_html)
        self.assertIn("0319057297", idx_html)
        ledger_p = ROOT / "knowledge_base" / "13_C店TikTok官方API对接台账.md"
        self.assertTrue(ledger_p.exists())
        self.assertIn("gocnha.vnoms88.cfd", ledger_p.read_text(encoding="utf-8"))
        self.assertTrue((ROOT / "tools" / "deploy_gncn_corp_site_sg.sh").exists())

    def test_80_cdp_lock_404_fast_fail_no_timeout_spin(self):
        """RSI auto-heal (fingerprint 9c3bf7fcf5199894): dead 404 routes (e.g. /apps/my-apps returning 17-char
        '404 Page not found') must fast-fail with not_found=True instead of spinning 22s+ and retrying."""
        from workflows import cdp_lock

        class _Mock404Page:
            def __init__(self):
                self.url = "https://seller-vn.tiktok.com/apps/my-apps?shop_region=VN"
                self.goto_calls = 0

            def goto(self, url, **kwargs):
                self.goto_calls += 1
                self.url = url

            def wait_for_timeout(self, ms):
                import time
                time.sleep(min(ms, 450) / 1000.0)

            def evaluate(self, script, arg=None):
                if "captcha" in script.lower() or "secsdk" in script.lower():
                    return False
                return {
                    "ready_state": "complete",
                    "text_len": 17,
                    "loading_only": False,
                    "visible_loaders": 0,
                    "blocking_masks": 0,
                    "sel_ok": True,
                    "txt_ok": False,
                    "is_not_found": True,
                }

        pg = _Mock404Page()
        res = cdp_lock.goto_and_wait_ready(
            pg,
            "https://seller-vn.tiktok.com/apps/my-apps?shop_region=VN",
            ready_timeout_ms=10000,
            retries=2,
            workflow="test_rsi_80",
        )
        self.assertFalse(res.get("ready"))
        self.assertTrue(res.get("not_found"))
        self.assertEqual(res.get("reason"), "http_404_not_found")
        self.assertEqual(pg.goto_calls, 1, "Must NOT retry dead 404 routes!")

    def test_81_c_shop_official_api_l0_zero_ads_and_hmac_sign(self):
        """C-shop Official P0 (OMS + Shoppable Video) & P2 (Video Publisher) API client must:
        1) Strictly block any Ads/Marketing API URL or non-C-shop ID (L0 zero-ads lock);
        2) Produce deterministic TikTok Shop Open API v2 HMAC-SHA256 signatures;
        3) Never leak plaintext app_secret / client_secret / access_token in status snapshots;
        4) Be wired cleanly into web/app.py `/api/ops_suite/c_shop_api` routes."""
        import py_compile
        from engine import c_shop_official_api as c_api

        py_compile.compile(str(ROOT / "engine" / "c_shop_official_api.py"), doraise=True)
        py_compile.compile(str(ROOT / "web" / "app.py"), doraise=True)
        self.assertFalse(c_api.ADS_API_ALLOWED)

        # L0 zero-ads hard block
        for bad_url in (
            "https://business-api.tiktok.com/open_api/v1.3/gmv_max/report/get/",
            "https://ads.tiktok.com/gmv_max/campaign/list",
            "/campaign/gmv_max/update/",
        ):
            with self.assertRaises(PermissionError):
                c_api.assert_c_shop_zero_ads(bad_url)
        with self.assertRaises(PermissionError):
            c_api.assert_c_shop_zero_ads("/order/202309/orders/search", shop_id="7494953502464379278")

        # Deterministic TikTok Shop v2 HMAC-SHA256 sign (excludes sign & access_token)
        sig1 = c_api.sign_tiktok_shop_request(
            "/authorization/202309/shops",
            {"app_key": "6mc7ouoehcd3p", "timestamp": "1735449600", "access_token": "IGNORED", "sign": "IGNORED"},
            "test_secret_123",
        )
        sig2 = c_api.sign_tiktok_shop_request(
            "/authorization/202309/shops",
            {"timestamp": "1735449600", "app_key": "6mc7ouoehcd3p"},
            "test_secret_123",
        )
        self.assertEqual(sig1, sig2)
        self.assertEqual(len(sig1), 64)

        # Status snapshot must never leak secret values
        st = c_api.get_c_shop_api_status()
        self.assertTrue(st["ok"])
        self.assertFalse(st["ads_api_allowed"])
        self.assertEqual(st["p1_ads_status"], "BLOCKED_BY_L0_PERMANENT")
        raw_st = json.dumps(st, ensure_ascii=False)
        sec = c_api.load_secrets()
        for leak_val in (
            (sec.get("p2_tiktok_developers") or {}).get("client_secret"),
            (sec.get("p2_tiktok_developers") or {}).get("sandbox_client_secret"),
            (((sec.get("p0_tiktok_shop_partner") or {}).get("apps") or {}).get("oms_erp") or {}).get("app_secret"),
            (((sec.get("p0_tiktok_shop_partner") or {}).get("apps") or {}).get("shoppable_video") or {}).get("app_secret"),
        ):
            if leak_val:
                self.assertNotIn(str(leak_val), raw_st, "Plaintext secret leaked in get_c_shop_api_status()!")

        app_src = (ROOT / "web" / "app.py").read_text(encoding="utf-8")
        self.assertIn("/api/ops_suite/c_shop_api", app_src)
        self.assertIn("/api/ops_suite/c_shop_api/exchange_code", app_src)

    def test_82_rsi_zalo_safe_eval_and_auto_reply_question_intent(self):
        """RSI 13:15 self-heal (fingerprints e44bc50461b14e23, 66e858c0b1567fdc, 756d672d1aa57971):
        1) Zalo daemon `_safe_eval` must recover cleanly from transient 'Execution context was destroyed' navigation errors.
        2) Creator message asking if replies are automated ('sao bên shop cứ nhắn như tin nhắn tự động vậy ạ?')
           must receive warm human reassurance (`faq_reply`) from Huy instead of `no_auto_match`."""
        import gncn_zalo_instant_reply_daemon as zdaem

        class _FlakyNavPage:
            def __init__(self):
                self.calls = 0

            def evaluate(self, expr):
                self.calls += 1
                if self.calls == 1:
                    raise RuntimeError("Page.evaluate: Execution context was destroyed, most likely because of a navigation")
                return "RECOVERED_OK"

            def wait_for_timeout(self, ms):
                pass

        pg = _FlakyNavPage()
        self.assertEqual(zdaem._safe_eval(pg, "() => 1", default="FALLBACK", retries=2), "RECOVERED_OK")
        self.assertEqual(pg.calls, 2)

        act, reply, nums = zdaem._classify_and_build_reply(
            "Phan Mỹ Tâm",
            "sao bên shop cứ nhắn như tin nhắn tự động vậy ạ?",
            {"matched_links_sent": {}},
        )
        self.assertEqual(act, "faq_reply")
        self.assertEqual(nums, [])
        self.assertIn("Huy", reply)
        self.assertIn("Bình Dương", reply)

    def test_83_c_shop_dashboard_panel_and_token_import_zero_secret_leak(self):
        """2026-12-29 C-Shop live store dashboard on :8788 console:
        1) `load_cached_c_shop_dashboard()` returns structured orders/products/warehouse/ops KPIs with ZERO Ads & ZERO secret leaks.
        2) `web/app.py` exposes `/api/ops_suite/c_shop_api/dashboard` and `/api/ops_suite/c_shop_api/import_token`.
        3) `web/index.html` renders always-visible `#cshopApiPanel` and `importCShopTokenJson()` (fixing `loadOpsSuiteOverview` typo)."""
        import c_shop_official_api as c_api

        dash = c_api.load_cached_c_shop_dashboard(max_age_s=600, force_refresh=False)
        self.assertTrue(dash["ok"])
        self.assertEqual(dash["shop_id"], "7495154641057121753")
        self.assertFalse(dash["ads_api_allowed"])
        self.assertEqual(dash["p1_ads_status"], "BLOCKED_BY_L0_PERMANENT")
        self.assertIn("orders", dash)
        self.assertIn("products", dash)
        self.assertIn("warehouse", dash)
        self.assertIn("ops", dash)
        raw_dash = json.dumps(dash, ensure_ascii=False)
        sec = c_api.load_secrets()
        for leak_val in (
            (sec.get("p2_tiktok_developers") or {}).get("client_secret"),
            (sec.get("p2_tiktok_developers") or {}).get("password"),
            (((sec.get("p0_tiktok_shop_partner") or {}).get("apps") or {}).get("oms_erp") or {}).get("app_secret"),
            (((sec.get("p0_tiktok_shop_partner") or {}).get("apps") or {}).get("shoppable_video") or {}).get("app_secret"),
            (((sec.get("p0_tiktok_shop_partner") or {}).get("apps") or {}).get("console_samples") or {}).get("app_secret"),
            ((((sec.get("p0_tiktok_shop_partner") or {}).get("apps") or {}).get("console_samples") or {}).get("oauth_token") or {}).get("access_token"),
        ):
            if leak_val:
                self.assertNotIn(str(leak_val), raw_dash, "Plaintext secret leaked in load_cached_c_shop_dashboard()!")
        with self.assertRaises(PermissionError):
            c_api.review_c_sample_application("8071935766949365272", "APPROVE", confirmed_by_boss=False)

        app_src = (ROOT / "web" / "app.py").read_text(encoding="utf-8")
        self.assertIn("/api/ops_suite/c_shop_api/dashboard", app_src)
        self.assertIn("/api/ops_suite/c_shop_api/import_token", app_src)

        idx_src = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="cshopApiPanel"', idx_src)
        self.assertIn('id="cApiSmpTbody"', idx_src)
        self.assertIn('id="cApiVidTbody"', idx_src)
        self.assertIn("importCShopTokenJson", idx_src)
        self.assertNotIn("loadOpsSuiteOverview(", idx_src)

    def test_84_d_shop_official_p0_api_dashboard_and_zero_secret_leak(self):
        """2026-12-29 D-Shop (`jackcao`, 7494941859874899251) live P0 API dashboard on :8788 console:
        1) `d_shop_official_api.get_d_shop_api_status()` returns masked readiness + ~100y refresh_token year & ZERO plaintext secrets.
        2) `web/app.py` exposes `/api/ops_suite/d_shop_api/dashboard` & `/api/ops_suite/d_shop_api/shipping_label`.
        3) `web/index.html` renders always-visible `#dshopApiPanel` alongside B & C shops."""
        import d_shop_official_api as d_api

        st = d_api.get_d_shop_api_status()
        self.assertTrue(st["ok"])
        self.assertEqual(st["shop_id"], "7494941859874899251")
        self.assertEqual(st["shop_code"], "CNVNCBRELN9J")
        self.assertTrue(st["p0_oms_erp"]["auto_refresh_enabled"])
        raw_st = json.dumps(st, ensure_ascii=False)
        sec = d_api.load_secrets()
        app_sec = (((sec.get("p0_tiktok_shop_partner") or {}).get("apps") or {}).get("oms_erp") or {})
        tok = app_sec.get("oauth_token") or {}
        for leak_val in (app_sec.get("app_secret"), tok.get("access_token"), tok.get("refresh_token")):
            if leak_val:
                self.assertNotIn(str(leak_val), raw_st, "Plaintext D-shop secret leaked in get_d_shop_api_status()!")

        app_src = (ROOT / "web" / "app.py").read_text(encoding="utf-8")
        self.assertIn("/api/ops_suite/d_shop_api/dashboard", app_src)
        self.assertIn("/api/ops_suite/d_shop_api/shipping_label", app_src)

        idx_src = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="dshopApiPanel"', idx_src)
        self.assertIn("renderDShopDashboard", idx_src)
        self.assertIn('id="dApiVidTbody"', idx_src)
        self.assertIn('id="dApiSmpTbody"', idx_src)
        with self.assertRaises(PermissionError):
            d_api.review_d_sample_application("8071923250788009234", "APPROVE", confirmed_by_boss=False)

    def test_85_daily_quota_contract_nested_conflict_and_graduated_backoff(self):
        """2026-12-29 Boss Outreach & Quota Governance Upgrade:
        1) TikTok nested `conflict_list[].creator_id_list[].base_info.creator_oec_id` extraction works in WF3I, WF3H, Extension v2.
        2) Graduated Calm CAPTCHA Backoff returns 30m -> 60m -> 120m with `bypass_allowed=False`.
        3) Daily Per-Shop Quota Contract (`daily_quota_contract.py`) aggregates B/C/D/Zalo/V2 without hardcoding C-shop 498/500.
        4) WF0 unblocks D-shop `wf3b_jackcao` from legacy pause flag and schedules `wf3i_b_quota_catchup`.
        5) `wf_c_shop_ops_guard.py` dynamically probes C-shop live quota instead of hardcoded `>= 495` stop.
        6) `:8788` exposes `/api/ops_suite/daily_contract` and `#dailyContractBar`."""
        import daily_quota_contract as dqc
        import wf3i_6sku_poach_and_scale as wf3i
        import wf0_7x24_keepawake_watchdog as wf0

        # 1) Nested conflict_list extraction (real TikTok API shape!)
        sample_conflict_resp = {
            "data": {
                "code": 0,
                "message": "success",
                "data": {
                    "conflict_list": [
                        {
                            "id": "7723109591285892871",
                            "name": "B_NoSamp15_7_DaoMay_122512",
                            "creator_id_list": [
                                {"base_info": {"user_name": "mai.ngoc5952", "creator_oec_id": "7494012260788700911"}},
                                {"base_info": {"user_name": "diem.ne", "creator_oec_id": "7494012260788700999"}},
                            ],
                        }
                    ]
                },
            }
        }
        extracted = wf3i._extract_conflict_ids(sample_conflict_resp)
        self.assertEqual(extracted, {"7494012260788700911", "7494012260788700999"})

        wf3h_src = (ROOT / "workflows" / "wf3h_b_nosample_daily_wave.py").read_text(encoding="utf-8")
        self.assertIn("creator_id_list", wf3h_src)
        self.assertIn("extractConflictIds", wf3h_src)
        self.assertIn("(30, 60, 120)", wf3h_src)

        ext_js = (ROOT / "chrome_extensions" / "kimcat_b_affiliate_turbo" / "content.js").read_text(encoding="utf-8")
        self.assertIn("creator_id_list", ext_js)

        # 2) Graduated Calm CAPTCHA Backoff (ZERO bypass)
        b1 = dqc.compute_graduated_captcha_backoff(1)
        b2 = dqc.compute_graduated_captcha_backoff(2)
        b3 = dqc.compute_graduated_captcha_backoff(3)
        b4 = dqc.compute_graduated_captcha_backoff(4)
        self.assertEqual((b1["backoff_minutes"], b2["backoff_minutes"], b3["backoff_minutes"]), (30, 60, 120))
        self.assertFalse(b1["bypass_allowed"] or b3["bypass_allowed"])
        self.assertFalse(b3["needs_human_assist"])
        self.assertTrue(b4["needs_human_assist"])

        # 3) Live Daily Contract Progress
        prog = dqc.get_daily_contract_progress()
        self.assertTrue(prog.get("ok"))
        lanes = prog.get("lanes") or {}
        for k in ("b_shop_outreach", "c_shop_outreach", "d_shop_outreach", "zalo_adds", "video_v2"):
            self.assertIn(k, lanes)
        self.assertFalse(lanes["c_shop_outreach"]["ads_allowed"])
        self.assertGreaterEqual(lanes["b_shop_outreach"]["target"], 2000)

        # 4) WF0 unblocks D-shop & schedules B-shop auto-catchup
        self.assertNotIn("wf3b_jackcao", wf0.OUTREACH_CRON_JOBS)
        wf0_src = (ROOT / "workflows" / "wf0_7x24_keepawake_watchdog.py").read_text(encoding="utf-8")
        self.assertIn("wf3i_b_quota_catchup", wf0_src)

        # 5) C-shop guard removed hardcoded 495 stop
        c_guard_src = (ROOT / "workflows" / "wf_c_shop_ops_guard.py").read_text(encoding="utf-8")
        self.assertNotIn("total_before >= 495", c_guard_src)
        self.assertIn("_probe_c_shop_live_quota", c_guard_src)

        # 6) :8788 route & UI bar
        app_src = (ROOT / "web" / "app.py").read_text(encoding="utf-8")
        self.assertIn("/api/ops_suite/daily_contract", app_src)
        idx_src = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="dailyContractBar"', idx_src)

    def test_86_sample_audit_v4_visual_dna_rubric_and_mode_a_lock(self):
        """2026-12-29 Standalone Sample Intelligent Audit Module V4 (Boss Mode A Semi-Auto):
        1) Mode A safety lock raises PermissionError if `confirmed_by_boss` is False.
        2) 100-pt 5-axis rubric grades Green (real-shot short-video ace), Yellow (80% livestream-skewed MCN),
           Red (zero-sales dorm unboxer), and Red L0 veto (screen-recording flash-sale spammer).
        3) `web/app.py` serves `/sample-audit`, `/api/sample_audit/*`, HTTP 206 Range streaming, and
           `web/sample_audit.html` + `web/index.html` link cleanly."""
        import sample_audit_v4 as sa

        # 1) Mode A safety lock: NEVER execute without confirmed_by_boss=True
        with self.assertRaises(PermissionError):
            sa.execute_boss_batch_decisions("b_shop", ["linhdan10232"], [], confirmed_by_boss=False)

        cfg = sa.load_config()
        self.assertFalse(cfg.get("auto_approve_enabled"))
        # Regression lock for blank TikTok metric dicts without `value` key (live run fix 2026-12-29)
        self.assertIsNone(sa._gv({"x": {"is_authorized": True, "status": 0}}, "x"))
        self.assertEqual(sa._to_int({"is_authorized": True, "status": 0}, "380"), 380)

        # 2a) GREEN_PASS: Real-shot short-video converter matching #01B
        g_case = sa.score_applicant_v4({
            "handle": "linhdan10232",
            "requested_product_title": "#01B Mút Đánh Bóng Tẩy Cặn Canxi Kính Nhà Tắm",
            "total_gmv_vnd": 14_007_608,
            "video_gmv_vnd": 12_690_469,
            "live_gmv_vnd": 0,
            "units_sold": 159,
            "ec_video_gpm_vnd": 210_380,
            "fulfillment_rate_pct": None,
            "sample_credit_total_score": 83,
            "sample_credit_content_quality_score": 88,
            "sample_credit_fulfillment_score": 80,
            "ec_video_publish_cnt_30d": 176,
            "ec_video_med_view_cnt": 118,
            "videos": [
                {"play_cnt": 1607, "products": ["Cây Lau Kính Đa Năng 3 Trong 1"], "visual_audit": {"ok": True, "visual_tag": "REAL_SHOT_CLEAN", "is_screen_recording": False, "is_dark_low_effort": False}},
            ],
        }, cfg)
        self.assertEqual(g_case["tier"], "GREEN_PASS")
        self.assertGreaterEqual(g_case["total_score"], 80)
        self.assertEqual(g_case["red_flags"], [])

        # 2b) YELLOW_REVIEW: 80% livestream GMV MCN creator (must NOT auto-pass as green!)
        y_case = sa.score_applicant_v4({
            "handle": "thuyhan.gocbep",
            "mcn_name": "Zocoby Group",
            "requested_product_title": "#01B Mút Tẩy Cặn Canxi",
            "total_gmv_vnd": 25_495_876,
            "video_gmv_vnd": 4_955_339,
            "live_gmv_vnd": 20_282_613,
            "units_sold": 420,
            "ec_video_gpm_vnd": 121_077,
            "fulfillment_rate_pct": 96.29,
            "sample_credit_total_score": 85,
            "sample_credit_content_quality_score": 75,
            "ec_video_publish_cnt_30d": 337,
            "ec_video_med_view_cnt": 73,
            "videos": [
                {"play_cnt": 1333, "products": ["Viên Diệt Gián Nhà Bếp"], "visual_audit": {"ok": True, "visual_tag": "REAL_SHOT_NORMAL", "is_screen_recording": False, "is_dark_low_effort": False}},
            ],
        }, cfg)
        self.assertEqual(y_case["tier"], "YELLOW_REVIEW")
        self.assertTrue(y_case["is_live_skewed"])

        # 2c) RED_BLOCK: Zero-sales dorm unboxer
        r_zero = sa.score_applicant_v4({
            "handle": "emmeoxinhiua",
            "requested_product_title": "#04 Mút Da PU Thoa Kem Body",
            "total_gmv_vnd": 0,
            "video_gmv_vnd": 0,
            "units_sold": 0,
            "ec_video_gpm_vnd": 0,
            "sample_credit_total_score": 56,
            "sample_credit_content_quality_score": 75,
            "sample_credit_fulfillment_score": 36,
            "ec_video_publish_cnt_30d": 6,
            "videos": [{"play_cnt": 555, "products": ["Sữa dưỡng thể"], "visual_audit": {"ok": True, "visual_tag": "DARK_LOW_EFFORT", "is_screen_recording": False, "is_dark_low_effort": True}}],
        }, cfg)
        self.assertEqual(r_zero["tier"], "RED_BLOCK")
        self.assertLess(r_zero["total_score"], 60)

        # 2d) RED_BLOCK L0 Veto: EVEN 1 screen-recording post blocks GREEN (Boss zero-tolerance rule!)
        r_mixed_rec = sa.score_applicant_v4({
            "handle": "vanhanh946",
            "requested_product_title": "#04 Mút Da PU Thoa Kem Body",
            "total_gmv_vnd": 18_703_910,
            "video_gmv_vnd": 15_301_702,
            "units_sold": 218,
            "ec_video_gpm_vnd": 46_208,
            "fulfillment_rate_pct": 100.0,
            "sample_credit_total_score": 82,
            "sample_credit_content_quality_score": 80,
            "ec_video_publish_cnt_30d": 111,
            "videos": [
                {"play_cnt": 189916, "duration_s": 15.6, "products": [], "visual_audit": {"ok": True, "visual_tag": "SCREEN_RECORD_UI", "is_screen_recording": True, "is_dark_low_effort": False}},
                {"play_cnt": 16142, "duration_s": 37.7, "products": ["Ngũ hoa hạt"], "visual_audit": {"ok": True, "visual_tag": "REAL_SHOT_CLEAN", "is_screen_recording": False, "is_dark_low_effort": False}},
            ],
        }, cfg)
        self.assertEqual(r_mixed_rec["tier"], "RED_BLOCK")
        self.assertEqual(r_mixed_rec["breakdown"]["d1_video_quality"], 0)
        self.assertTrue(any("录屏" in f for f in r_mixed_rec["red_flags"]))
        self.assertGreaterEqual(g_case["breakdown"]["d1_video_quality"], 35)  # 50-pt Short-Video Quality dominates!

        # 2e) V4.2 A-Shop Flywheel Guards:
        #     (i) Un-watched Stage-1 creator (`videos=[]`, 0 hard red flags) MUST stay YELLOW_REVIEW (never falsely killed to RED_BLOCK!)
        #     (ii) Un-authorized GMV (`total_gmv=0`) with high `units_sold=500` gets fair `d2_video_sales >= 18`!
        y_stage1_unauth = sa.score_applicant_v4({
            "handle": "nguoidep_riviu",
            "requested_product_title": "#04 Mút Da PU Thoa Kem Body",
            "total_gmv_vnd": 0,
            "video_gmv_vnd": 0,
            "units_sold": 500,
            "fulfillment_rate_pct": 95.0,
            "sample_credit_total_score": 82,
            "videos": [],
            "deep_audited": False,
        }, cfg)
        self.assertEqual(y_stage1_unauth["tier"], "YELLOW_REVIEW")
        self.assertEqual(y_stage1_unauth["red_flags"], [])
        self.assertGreaterEqual(y_stage1_unauth["breakdown"]["d2_video_sales"], 18)
        # V4.3.1 Anti-Slider Lightning Engine checks: clean 9222 video channel + Official 202508 USD->VND conversion + TRUE 1-call `marketplace/find` (size: 20, query_type: 1) + 1-call pt=[5] fallback
        self.assertEqual(sa._resolve_shop_runtime("b_shop", prefer_clean_video_port=True)[1], 9222)
        self.assertEqual(sa._money_obj_to_vnd({"amount": "100", "currency": "USD"}), 2_550_000)
        sa_src = (ROOT / "engine" / "sample_audit_v4.py").read_text(encoding="utf-8")
        self.assertIn("videos_only ? [[5]]", sa_src)
        self.assertIn("query_type: 1, pagination: {size: 20, page: 0}", sa_src)
        self.assertNotIn("pagination: {size: 5, page: 0}", sa_src)
        self.assertIn("OFFICIAL_TIKTOK_SHOP_P0_API_202507", sa_src)

        # 3) Web routing & standalone studio UI wiring
        app_src = (ROOT / "web" / "app.py").read_text(encoding="utf-8")
        for rpath in ("/sample-audit", "/api/sample_audit/state", "/api/sample_audit/media/", "/api/sample_audit/sync", "/api/sample_audit/deep_one", "/api/sample_audit/execute", "Accept-Ranges"):
            self.assertIn(rpath, app_src)
        sa_html = (ROOT / "web" / "sample_audit.html").read_text(encoding="utf-8")
        self.assertIn("confirmed_by_boss: true", sa_html)
        self.assertIn("站内原生直播", sa_html)
        self.assertIn("selectTopBudget", sa_html)
        self.assertIn("deepAuditOne", sa_html)
        idx_src = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="/sample-audit"', idx_src)

    def test_87_b_shop_p0_isolated_console_api_and_zero_captcha_sample_flow(self):
        """2026-12-29 B-Shop Isolated Official P0 Console & Samples API (`KimCat B-Shop Console & Samples`,
        Service ID 7724597845596620551, App Key 6mcqcdunr9640, isolated from DDingERP Pro):
        1) L0 Shop Lock blocks C-shop (`7495154641057121753`) with PermissionError.
        2) Mode A Lock blocks `review_b_sample_application` unless `confirmed_by_boss=True`.
        3) `get_b_shop_p0_status()` returns masked status with ZERO plaintext secrets/tokens.
        4) Wired into `sample_audit_v4.py`, `web/app.py`, and `web/index.html`."""
        import b_shop_p0_official_api as b_p0

        self.assertEqual(b_p0.assert_b_shop_only("7494953502464379278"), "7494953502464379278")
        with self.assertRaises(PermissionError):
            b_p0.assert_b_shop_only("7495154641057121753")
        with self.assertRaises(PermissionError):
            b_p0.review_b_sample_application("8071935766949365272", "APPROVE", confirmed_by_boss=False)

        st = b_p0.get_b_shop_p0_status()
        self.assertTrue(st["ok"])
        self.assertTrue(st["isolated_from_ddingerp"])
        raw_st = json.dumps(st, ensure_ascii=False)
        sec = b_p0.load_secrets()
        app_sec = (((sec.get("p0_tiktok_shop_partner") or {}).get("apps") or {}).get("console_samples") or {})
        tok = app_sec.get("oauth_token") or {}
        for leak_val in (app_sec.get("app_secret"), tok.get("access_token"), tok.get("refresh_token")):
            if leak_val:
                self.assertNotIn(str(leak_val), raw_st, "Plaintext B-shop P0 secret leaked!")

        self.assertIn("_sync_stage1_via_b_official_p0_api", (ROOT / "engine" / "sample_audit_v4.py").read_text(encoding="utf-8"))
        self.assertIn("OFFICIAL_TIKTOK_SHOP_P0_API_202508", (ROOT / "engine" / "sample_audit_v4.py").read_text(encoding="utf-8"))
        # Permanent regression locks (2026-12-29): Review endpoint MUST use `202507` + valid `NOT_MATCH` enum (never 202508 / CREATOR_UNQUALIFIED!)
        b_api_src = (ROOT / "engine" / "b_shop_p0_official_api.py").read_text(encoding="utf-8")
        c_api_src = (ROOT / "engine" / "c_shop_official_api.py").read_text(encoding="utf-8")
        self.assertIn("/affiliate_seller/202507/sample_applications/{application_id}/review", b_api_src)
        self.assertIn("/affiliate_seller/202507/sample_applications/{application_id}/review", c_api_src)
        self.assertNotIn("202508/sample_applications/{application_id}/review", b_api_src)
        self.assertNotIn("202508/sample_applications/{application_id}/review", c_api_src)
        self.assertNotIn("CREATOR_UNQUALIFIED", b_api_src)
        self.assertNotIn("CREATOR_UNQUALIFIED", c_api_src)
        self.assertIn("/api/ops_suite/b_shop_p0/dashboard", (ROOT / "web" / "app.py").read_text(encoding="utf-8"))
        idx_src = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="bshopP0SubPanel"', idx_src)
        self.assertIn("renderBShopP0Dashboard", idx_src)

    def test_88_vn_viral_academy_10cat_and_v5_scoring_engine(self):
        """2026-12-30 Overnight Boss Directive: 10-Category 1,000+ Real Affiliate GMV-Desc Viral Academy
        (`wf32_vn_viral_academy_10cat.py`) + V5 Category-Calibrated Shooting DNA Scorer (`viral_dna_scoring_v5.py`):
        1) Covers 10 official TikTok Shop VN L1 categories with L1+L2 `category_list` filter & `algorithm=18` GMV-DESC sort.
        2) Strict ZERO CAPTCHA bypass (`has_captcha` circuit breaker) + RTX 4080 GPU CUDA `faster-whisper` ASR.
        3) `viral_dna_scoring_v5.py` maps B/C shop SKUs to exact categories, zeroes out screen-recording traps (L0 veto),
           grades real-shot VN-voice videos cleanly on 0..50 Shooting DNA scale, and preserves Mode A safety lock.
        4) Wired into `sample_audit_v4.py`, `web/app.py` (`/api/sample_audit/v5_rubric`), and `web/sample_audit.html`."""
        import wf32_vn_viral_academy_10cat as wf32
        import viral_dna_scoring_v5 as v5
        import sample_audit_v4 as sa

        # 1) 10 VN official L1 categories + L1+L2 filter protocol
        self.assertEqual(len(wf32.TEN_VN_CATEGORIES), 10)
        wf32_src = (ROOT / "workflows" / "wf32_vn_viral_academy_10cat.py").read_text(encoding="utf-8")
        self.assertIn("filter_params: {category_list: p.cat_list}", wf32_src)
        self.assertIn('"string_list"', wf32_src)
        self.assertIn("has_captcha", wf32_src)

        # 2) SKU -> Category mapping & V5 Shooting DNA rubric
        self.assertEqual(v5.resolve_category_slug("1739046218178463118", "#01B 浴室魔力擦"), "01_居家日用_HomeSupplies")
        self.assertEqual(v5.resolve_category_slug("1739227277968115086", "#N8 纳米玻璃脱毛器"), "02_美妆个护_BeautyPersonalCare")
        self.assertEqual(v5.resolve_category_slug("1739412889486132622", "#07 不锈钢削皮刀"), "03_厨具餐厨_Kitchenware")
        self.assertEqual(v5.resolve_category_slug("1738967337902704014", "7mm笔记本支架"), "06_3C数码办公_TechOffice")

        # L0 screen-recording trap -> 0/50
        trap_dna = v5.score_video_v5_dna({"is_screen_recording": True, "duration_s": 20.0}, "01_居家日用_HomeSupplies")
        self.assertEqual(trap_dna["v5_video_dna_50"], 0)
        self.assertTrue(trap_dna["is_screen_recording"])

        # High-DNA real-shot creator video -> >= 40/50
        ace_dna = v5.score_video_v5_dna({
            "is_screen_recording": False,
            "duration_s": 32.0,
            "avg_shot_s": 5.2,
            "opening_motion_0_3s": 18.5,
            "avg_brightness": 128.0,
            "sharpness_laplacian": 240.0,
            "skin_hand_ratio_pct": 18.0,
            "is_9_16_native": 1,
            "has_letterbox": 0,
            "has_voiceover": 1,
            "speech_start_s": 0.4,
            "has_cta_close": 1,
            "has_pain_hook": 1,
        }, "01_居家日用_HomeSupplies", qual_sc=86)
        self.assertGreaterEqual(ace_dna["v5_video_dna_50"], 42)

        # Vision Agent REJECT_TRAP enforces RED_BLOCK in sample_audit_v4
        rej = sa.score_applicant_v4({
            "handle": "fake_unboxer_test",
            "requested_product_title": "#04 PU涂抹扑",
            "total_gmv_vnd": 15_000_000,
            "video_gmv_vnd": 12_000_000,
            "units_sold": 120,
            "fulfillment_rate_pct": 98.0,
            "v5_vision_agent_verdict": "REJECT_TRAP",
            "v5_visual_critique": "实看抽帧为暗桌盗拍搬运片，无真手演示",
            "videos": [{"play_cnt": 2000, "duration_s": 25.0, "visual_audit": {"ok": True, "visual_tag": "REAL_SHOT_NORMAL"}, "v5_dna": ace_dna}],
        })
        self.assertEqual(rej["tier"], "RED_BLOCK")

        # 3) Web API & UI wiring
        self.assertIn("/api/sample_audit/v5_rubric", (ROOT / "web" / "app.py").read_text(encoding="utf-8"))
        sa_html = (ROOT / "web" / "sample_audit.html").read_text(encoding="utf-8")
        self.assertIn("v5_visual_critique", sa_html)
        self.assertIn("v5_category_slug", sa_html)

    def test_89_sample_audit_full_auto_pull_and_v5_stage3_preservation(self):
        """2026-12-30 Boss UX Upgrade: One-Click Sync MUST auto-pull ALL missing creator videos
        (including Stage-1 low-score/RED un-fetched cards), auto-run Stage 3 V5 FFmpeg/GPU audit,
        preserve durable Vision Agent reviews across syncs, and auto-refresh UI upon completion."""
        import inspect
        import sample_audit_v4 as sa
        import viral_dna_scoring_v5 as v5

        # 1) sync_pending_samples & start_async_sync defaults cover full queue + auto Stage 3 V5 GPU audit
        sig_sync = inspect.signature(sa.sync_pending_samples)
        self.assertGreaterEqual(int(sig_sync.parameters["max_deep_audit"].default), 150)
        self.assertTrue(bool(sig_sync.parameters["auto_v5_gpu_audit"].default))
        sig_async = inspect.signature(sa.start_async_sync)
        self.assertGreaterEqual(int(sig_async.parameters["max_deep_audit"].default), 150)
        self.assertTrue(bool(sig_async.parameters["auto_v5_gpu_audit"].default))

        # 2) Stage 2 must NOT exclude Stage-1 RED_BLOCK un-fetched cards; Stage 3 must run V5 + V6 full-video audit
        sa_src = (ROOT / "engine" / "sample_audit_v4.py").read_text(encoding="utf-8")
        self.assertIn("STAGE 3: AUTO V5 GPU TELEMETRY + V6 FULL-VIDEO SEMANTIC SELLABILITY AUDIT", sa_src)
        self.assertIn("enrich_and_rescore_shop_v5", sa_src)
        self.assertIn("enrich_and_rescore_shop_v6", sa_src)
        self.assertIn("VISION_REVIEWS_PATH", sa_src)
        self.assertIn("_attach_saved_vision_review", sa_src)
        self.assertIn("Execution context was destroyed", sa_src)
        self.assertNotIn('and stage1_map[hk].get("tier") != "RED_BLOCK"', sa_src)

        # 3) Durable Vision Agent review restoration works cleanly
        sample_rec = {"handle": "trangne11.1997"}
        restored = sa._attach_saved_vision_review(
            sample_rec,
            "b_shop",
            {"b_shop:trangne11.1997": {"verdict": "APPROVE_STRONG", "critique_zh": "测试永久保留评语"}},
        )
        self.assertEqual(restored.get("v5_vision_agent_verdict"), "APPROVE_STRONG")
        self.assertEqual(restored.get("v5_visual_critique"), "测试永久保留评语")

        # 4) Auto V5 GPU critique builder returns informative summary
        crit = v5._build_auto_v5_critique(
            {
                "videos": [{
                    "duration_s": 34.0,
                    "visual_audit": {"is_screen_recording": False},
                    "v5_metrics": {"duration_s": 34.0, "avg_shot_s": 17.0, "opening_motion_0_3s": 21.0, "skin_hand_ratio_pct": 38.0, "has_voiceover": 1, "speech_start_s": 0.2},
                    "v5_dna": {"v5_video_dna_50": 46, "tags": ["0-3s动势21.0抓人 ✅"]},
                }]
            },
            "02_美妆个护_BeautyPersonalCare",
        )
        self.assertIn("V5 GPU实拍体检", crit)
        self.assertIn("46/50分", crit)

        # 5) Frontend auto-refresh & completion toast + full deep_audit param wired
        sa_html = (ROOT / "web" / "sample_audit.html").read_text(encoding="utf-8")
        self.assertIn("WAS_SYNCING", sa_html)
        import re as _re
        m_mda = _re.search(r"max_deep_audit:\s*(\d+)", sa_html)
        self.assertIsNotNone(m_mda)
        self.assertGreaterEqual(int(m_mda.group(1)), 200)
        self.assertIn("已自动刷新排序", sa_html)

    def test_90_sample_outcome_tracker_results_first_loop(self):
        """2026-12-30 Boss Directive (以结果论): Closed-loop V5 Sample-to-Ads ROI Cohort Tracker
        (`engine/sample_outcome_tracker.py`) + auto-enrollment hook in `sample_audit_v4.py` +
        `:8788/sample-audit` Outcomes tab + strict L0 zero-ads guard for C-shop."""
        import sample_outcome_tracker as sot

        # 1) Score bucket classification & result-based verdict logic
        self.assertEqual(sot.score_to_bucket(95), "01_90+分_王牌绿灯")
        self.assertEqual(sot.score_to_bucket(84), "02_80-89分_强绿灯")
        self.assertEqual(sot.score_to_bucket(77), "03_75-79分_绿灯门槛")
        self.assertEqual(sot.score_to_bucket(68), "04_60-74分_黄灯复核")

        code_w, _ = sot._classify_outcome({"sample_status": "COMPLETED", "posted_videos_count": 1, "ad_cost_vnd": 100_000, "ad_orders": 6, "ad_gmv_vnd": 420_000, "ad_roi": 4.2, "total_orders": 6, "total_gmv_vnd": 420_000})
        self.assertEqual(code_w, "WINNER_VERIFIED")
        code_b, _ = sot._classify_outcome({"sample_status": "COMPLETED", "posted_videos_count": 1, "ad_cost_vnd": 80_000, "ad_orders": 0, "ad_gmv_vnd": 0, "ad_roi": 0.0, "total_orders": 0, "total_gmv_vnd": 0})
        self.assertEqual(code_b, "AD_BLEEDER_FALSE_POSITIVE")

        # 2) Auto-enrollment hook wired in sample_audit_v4 & web API + UI tab
        sa_src = (ROOT / "engine" / "sample_audit_v4.py").read_text(encoding="utf-8")
        self.assertIn("enroll_approved_creators", sa_src)
        app_src = (ROOT / "web" / "app.py").read_text(encoding="utf-8")
        self.assertIn("/api/sample_audit/outcomes", app_src)
        self.assertIn("/api/sample_audit/outcomes/refresh", app_src)
        sa_html = (ROOT / "web" / "sample_audit.html").read_text(encoding="utf-8")
        self.assertIn('data-tab="OUTCOMES"', sa_html)
        self.assertIn("renderOutcomes", sa_html)

        # 3) Strict L0 C-shop zero-ads guard in outcome tracker
        sot_src = (ROOT / "engine" / "sample_outcome_tracker.py").read_text(encoding="utf-8")
        self.assertIn('if "b_shop" in shops:', sot_src)
        self.assertIn('"ads_touched_c_shop": False', sot_src)

    def test_91_sample_audit_v6_full_video_sellability_engine(self):
        """2026-12-30 Boss Directive (Majestic unopened-sachet fix):
        V6 Full-Video Semantic Sellability Auditor (`engine/sample_video_semantic_v6.py`) watches 00:00->100%
        video + full audio track via Gemini multimodal (`gemini-helium`), directly enforcing our 1,209-video
        Can-Sell vs Cannot-Sell laws:
          1) Unopened box/pouch waving (`WEAK_BOX_WAVER`) is HARD-CAPPED <=20/50 (<=16/50 if AI TTS!)
             and can NEVER unlock `GREEN_PASS` (prevents @shopnhasua22 46/50 false high score!).
          2) Hard traps (`CANNOT_SELL_TRAP`: screen recording, live clip, no product) are capped <=8/50 (0 for screen-rec)
             and trigger L0 `RED_BLOCK` veto.
          3) True physical-proof videos (`CAN_SELL_STRONG`) earn 42..50/50 and unlock `GREEN_PASS`.
          4) UI renders V6 verdict filters, 6-gate checklist, 3-segment timeline, and 9-frame full-video storyboard."""
        import sample_video_semantic_v6 as v6
        import sample_audit_v4 as sa

        # 1) Unopened Majestic softener sachet waving + AI TTS -> HARD-CAPPED <=16/50 even if raw subscores inflated!
        majestic_v6 = v6.enforce_v6_sellability_rules({
            "sellability_verdict": "WEAK_BOX_WAVER",
            "opened_real_product": False,
            "physical_proof_action": False,
            "hook_0_3s_and_scene": True,
            "native_clean_screen": True,
            "voice_persuasion_real": False,
            "production_trust_clarity": True,
            "is_ai_tts_voice": True,
            "is_screen_recording_or_slideshow": False,
            "is_live_clip_or_repost": False,
            "is_no_product_or_offtopic": False,
            "has_blocking_promo_overlay": False,
            "sub_scores": {"g1_opened_8": 8, "g2_physical_proof_16": 16, "g3_hook_scene_8": 8, "g4_clean_screen_8": 8, "g5_voice_real_6": 6, "g6_clarity_4": 4},
            "one_line_verdict_zh": "全程只晃未拆封紫色柔顺剂连包且用AI配音，无撕袋倒液实证",
            "missing_proof_zh": "缺少撕袋倒液与洗护实证动作",
        })
        self.assertEqual(majestic_v6["sellability_verdict"], "WEAK_BOX_WAVER")
        self.assertLessEqual(majestic_v6["v6_video_score_50"], 16)
        self.assertTrue(majestic_v6["traps"]["is_ai_tts_voice"])

        # Even with high sales/fulfillment, a creator whose ONLY video is WEAK_BOX_WAVER can NEVER be GREEN_PASS!
        majestic_creator = sa.score_applicant_v4({
            "handle": "shopnhasua22_test",
            "requested_product_title": "#04 PU身体乳涂抹扑",
            "total_gmv_vnd": 35_000_000,
            "video_gmv_vnd": 30_000_000,
            "units_sold": 260,
            "ec_video_gpm_vnd": 190_000,
            "fulfillment_rate_pct": 98.0,
            "videos": [{"duration_s": 40.4, "play_cnt": 734, "visual_audit": {"ok": True, "visual_tag": "REAL_SHOT_CLEAN"}, "v6_audit": {**majestic_v6, "ok": True}}],
        })
        self.assertNotEqual(majestic_creator["tier"], "GREEN_PASS")
        self.assertLessEqual(majestic_creator["breakdown"]["d1_video_quality"], 16)
        self.assertEqual(majestic_creator["v6_best_verdict"], "WEAK_BOX_WAVER")

        # 2) Screen-recording / live-clip hard trap -> <=8/50 (0 for screen-rec) + L0 RED_BLOCK
        trap_v6 = v6.enforce_v6_sellability_rules({
            "sellability_verdict": "CAN_SELL_STRONG",
            "opened_real_product": False,
            "physical_proof_action": False,
            "is_screen_recording_or_slideshow": True,
            "sub_scores": {"g1_opened_8": 8, "g2_physical_proof_16": 16, "g3_hook_scene_8": 8, "g4_clean_screen_8": 8, "g5_voice_real_6": 6, "g6_clarity_4": 4},
            "one_line_verdict_zh": "电商商品页录屏无实物",
        })
        self.assertEqual(trap_v6["sellability_verdict"], "CANNOT_SELL_TRAP")
        self.assertEqual(trap_v6["v6_video_score_50"], 0)
        trap_creator = sa.score_applicant_v4({
            "handle": "sr_trap_test",
            "requested_product_title": "#N8 脱毛器",
            "total_gmv_vnd": 50_000_000,
            "video_gmv_vnd": 50_000_000,
            "units_sold": 400,
            "fulfillment_rate_pct": 100.0,
            "videos": [{"duration_s": 25.0, "play_cnt": 5000, "visual_audit": {"ok": True}, "v6_audit": {**trap_v6, "ok": True}}],
        })
        self.assertEqual(trap_creator["tier"], "RED_BLOCK")
        self.assertEqual(trap_creator["breakdown"]["d1_video_quality"], 0)

        # 3) True physical-proof ace -> 42..50/50 + GREEN_PASS unlocked
        ace_v6 = v6.enforce_v6_sellability_rules({
            "sellability_verdict": "CAN_SELL_STRONG",
            "opened_real_product": True,
            "physical_proof_action": True,
            "hook_0_3s_and_scene": True,
            "native_clean_screen": True,
            "voice_persuasion_real": True,
            "production_trust_clarity": True,
            "is_ai_tts_voice": False,
            "sub_scores": {"g1_opened_8": 8, "g2_physical_proof_16": 15, "g3_hook_scene_8": 7, "g4_clean_screen_8": 8, "g5_voice_real_6": 6, "g6_clarity_4": 4},
            "proof_action_timestamp": "00:05-00:18 素颜现场撕下痘痘贴展示白点",
            "one_line_verdict_zh": "真实素颜拆封并怼镜实证撕贴效果，自然人声说服力强",
        })
        self.assertEqual(ace_v6["sellability_verdict"], "CAN_SELL_STRONG")
        self.assertGreaterEqual(ace_v6["v6_video_score_50"], 45)
        ace_creator = sa.score_applicant_v4({
            "handle": "ace_proof_test",
            "requested_product_title": "#04 PU身体乳涂抹扑",
            "total_gmv_vnd": 25_000_000,
            "video_gmv_vnd": 20_000_000,
            "units_sold": 160,
            "ec_video_gpm_vnd": 140_000,
            "fulfillment_rate_pct": 98.0,
            "videos": [{"duration_s": 36.0, "play_cnt": 12000, "visual_audit": {"ok": True, "visual_tag": "REAL_SHOT_CLEAN"}, "v6_audit": {**ace_v6, "ok": True}}],
        })
        self.assertEqual(ace_creator["tier"], "GREEN_PASS")
        self.assertGreaterEqual(ace_creator["breakdown"]["d1_video_quality"], 45)

        # 3b) V6 authoritative full-video audit MUST clear legacy RGB orange+white false-positive screen-recording flags
        rgb_fp_creator = sa.score_applicant_v4({
            "handle": "lisatran19_rgb_fp_test",
            "requested_product_title": "#01B 浴室玻璃魔力擦",
            "total_gmv_vnd": 25_000_000,
            "video_gmv_vnd": 20_000_000,
            "units_sold": 160,
            "ec_video_gpm_vnd": 140_000,
            "fulfillment_rate_pct": 98.0,
            "videos": [{"duration_s": 28.0, "play_cnt": 12000, "visual_audit": {"ok": True, "is_screen_recording": True}, "v6_audit": {**ace_v6, "ok": True}}],
        })
        self.assertEqual(rgb_fp_creator["tier"], "GREEN_PASS")
        self.assertGreaterEqual(rgb_fp_creator["breakdown"]["d1_video_quality"], 45)

        # 4) UI wiring, Plan-A zero-cost local preparer + dual provider switch (`api_first` default, `agent_only` ready), & ZERO local weak VLM
        v6_src = (ROOT / "engine" / "sample_video_semantic_v6.py").read_text(encoding="utf-8")
        self.assertIn('PRIMARY_MODEL = "gemini-helium"', v6_src)
        self.assertIn('DEFAULT_AUDIT_MODE = "grid9_asr"', v6_src)
        self.assertIn("quota_stop_event", v6_src)
        self.assertIn("def ingest_v6_agent_reviews", v6_src)
        self.assertIn("PENDING_AGENT_QUEUE_PATH", v6_src)
        self.assertIn("--prepare-only", v6_src)
        self.assertNotIn("11434", v6_src)
        self.assertIn(sa.load_config().get("v6_audit_provider"), ("api_first", "agent_only"))
        sa_html = (ROOT / "web" / "sample_audit.html").read_text(encoding="utf-8")
        for marker in ("setV6Filter", "v6_video_score_50", "local_grid9_url", "timeline_segments", "WEAK_BOX_WAVER", "selV6Provider", "planAQueuePill"):
            self.assertIn(marker, sa_html)

    def test_92_wf3j_p0_4k_category_outreach_and_im_optimization(self):
        """2026-12-30 Boss Directive: B/C 4,000+4,000 Category-Bundled Zero-CAPTCHA Official P0 Outreach & IM Optimization:
        1) Category-First Multi-SKU Bundling maps 601450/600001/600024/lifestyle to 3-6 arrived in-stock SKUs per 1 quota slot.
        2) Creator sample-propensity scorer prioritizes exact-category active Lv.2-4 short-video KOCs over Lv.0 zero-view shells.
        3) Strict Mode A Manual Review lock (`is_sample_approval_exempt=False`) & 30-day invite window (`INVITATION_EXPIRY_DAYS==30`).
        4) Strict L0 C-Shop Anti-Association & Zero-Ads Guard: C-shop products NEVER carry `shop_ads_commission_rate`, and C-shop
           titles/messages/IM copy NEVER mention Kim Cát / Ads / GMV Max.
        5) Daily quota contract raised to B=4,000 & C=4,000 with Official P0 API unblocking C-shop without Hubstudio."""
        import wf3j_p0_4k_category_outreach_and_im as wf3j
        import daily_quota_contract as dqc

        # 1) Category-first 4-lane structure & 3-6 SKU bundling
        lane_ids = [ln["lane_id"] for ln in wf3j.CATEGORY_LANES]
        self.assertEqual(lane_ids, ["beauty_3pack", "home_3pack", "kitchen_3pack", "lifestyle_6pack"])
        self.assertEqual(wf3j.CATEGORY_LANES[0]["category_ids"], ["601450"])
        self.assertEqual(len(wf3j.CATEGORY_LANES[0]["sku_codes"]), 3)
        self.assertEqual(len(wf3j.CATEGORY_LANES[3]["sku_codes"]), 6)
        self.assertEqual(wf3j.INVITATION_EXPIRY_DAYS, 30)

        # 2) Sample-propensity scoring prefers exact-category active Lv.3-4 short-video creator over Lv.0 dead account
        hot_koc = {
            "creator_level": 3,
            "avg_ec_video_view_count": 1200,
            "follower_count": 8500,
            "category_ids": ["601450"],
            "video_gmv": {"amount": "450.0", "currency": "USD"},
        }
        dead_shell = {
            "creator_level": 0,
            "avg_ec_video_view_count": 0,
            "follower_count": 120,
            "category_ids": ["999999"],
            "video_gmv": {"amount": "0", "currency": "USD"},
        }
        self.assertGreater(
            wf3j.score_creator_sample_propensity(hot_koc, ["601450"]),
            wf3j.score_creator_sample_propensity(dead_shell, ["601450"]) + 80.0,
        )

        # 3) Copy length caps, B-shop Ads boost vs C-shop STRICT L0 zero-ads & anti-association!
        for lane in wf3j.CATEGORY_LANES:
            bt, bm = wf3j.build_invitation_copy("b_shop", lane["lane_id"], batch_seq=7)
            ct, cm = wf3j.build_invitation_copy("c_shop", lane["lane_id"], batch_seq=7)
            self.assertLessEqual(len(bt), 30)
            self.assertLessEqual(len(bm), 495)
            self.assertLessEqual(len(ct), 30)
            self.assertLessEqual(len(cm), 495)
            self.assertIn("0Đ", bm)
            self.assertIn("0Đ", cm)
            cim = wf3j.build_im_double_touch_text("c_shop", "testkoc", lane["lane_id"])
            for bad in wf3j.C_SHOP_FORBIDDEN_WORDS:
                self.assertNotIn(bad, (ct + " " + cm + " " + cim).lower())

            # Product commission payload: B-shop includes 5% Ads; C-shop STRICTLY omits shop_ads_commission_rate!
            bp = wf3j.build_product_list_payload("b_shop", lane["sku_codes"], std_comm_pct=15, ads_comm_pct=5)
            cp = wf3j.build_product_list_payload("c_shop", lane["sku_codes"], std_comm_pct=15, ads_comm_pct=5)
            self.assertTrue(all(x.get("shop_ads_commission_rate") == 500 for x in bp))
            self.assertTrue(all("shop_ads_commission_rate" not in x for x in cp))

        # 4) Mode A manual sample review hard lock & Official P0 endpoints
        src = (ROOT / "workflows" / "wf3j_p0_4k_category_outreach_and_im.py").read_text(encoding="utf-8")
        self.assertIn('"is_sample_approval_exempt": False', src)
        self.assertIn("/affiliate_seller/202508/target_collaborations", src)
        self.assertIn("/affiliate_seller/202508/marketplace_creators/search", src)
        self.assertIn("/affiliate_seller/202508/conversations", src)
        self.assertIn("PRODUCT_CARD", src)

        # 4b) Empty-ID ghost-prevention & dual bad-open_id extraction (`target_collaboration_conflicts` + `invalid_open_id_list`)
        cf_oids, inv_oids = wf3j._extract_bad_open_ids_from_resp({
            "invalid_open_id_list": ["bad_inv_1"],
            "target_collaboration_conflicts": [{"creator_user_open_id": "bad_cf_1", "product_id": "1739317285828134361"}],
        })
        self.assertEqual(cf_oids, {"bad_cf_1"})
        self.assertEqual(inv_oids, {"bad_inv_1"})
        # Simulate API returning code=0 with empty target_collaboration on 1st call, then real ID after stripping bad IDs!
        orig_call = wf3j._call_shop_api
        call_log = []
        def _fake_api(shop, path, method="POST", query_params=None, json_body=None):
            oids = list((json_body or {}).get("creator_user_open_ids") or [])
            call_log.append(oids)
            if "bad_cf_1" in oids or "bad_inv_1" in oids:
                return {"ok": True, "code": 0, "data": {
                    "invalid_open_id_list": ["bad_inv_1"] if "bad_inv_1" in oids else [],
                    "target_collaboration_conflicts": [{"creator_user_open_id": "bad_cf_1"}] if "bad_cf_1" in oids else [],
                }}
            return {"ok": True, "code": 0, "data": {"target_collaboration": {"id": "7724999999999999999"}, "target_collaboration_conflicts": []}}
        try:
            wf3j._call_shop_api = _fake_api
            res_heal = wf3j._send_target_collab_group(
                "c_shop", wf3j.CATEGORY_LANES[1],
                [{"open_id": "bad_cf_1", "username": "u1"}, {"open_id": "bad_inv_1", "username": "u2"}, {"open_id": "good_1", "username": "u3"}],
                batch_seq=1, std_comm_pct=15, ads_comm_pct=0,
            )
            self.assertTrue(res_heal["ok"])
            self.assertEqual(res_heal["invitation_id"], "7724999999999999999")
            self.assertEqual(res_heal["sent_cnt"], 1)
            self.assertEqual(len(call_log), 2)
        finally:
            wf3j._call_shop_api = orig_call

        # 5) Daily Quota Contract upgraded to 4,000 + 4,000 & scheduled in WF0
        contract = dqc.load_contract()
        self.assertEqual(contract["shops"]["b_shop"]["daily_outreach_target"], 4000)
        self.assertEqual(contract["shops"]["c_shop"]["daily_outreach_target"], 4000)
        self.assertFalse(contract["shops"]["c_shop"]["ads_allowed"])
        self.assertIn("wf3j_p0_bc_4k_outreach", (ROOT / "workflows" / "wf0_7x24_keepawake_watchdog.py").read_text(encoding="utf-8"))

    def test_93_wf22e_official_bestselling_x_fastmoss_radar(self):
        """2026-12-30 Boss Directive ('开干'): Official TikTok 202511 Bestselling 1D/7D/30D Black-Horse Radar x FastMoss Dual Scout:
        1) Parses official GMV ranges accurately & filters out Mall brands, heavy cartons, liquids/cosmetics, electronics, and <4.5 rating junk.
        2) Black-horse surge scorer rewards 30D-absent brand-new 1D/7D entrants + official viral video overlap over live-only items.
        3) Dual-Engine score fuses Official 60% + FastMoss Blue-Ocean 40% (sweet-spot 45K-160K VND & <=25 creators -> S+).
        4) Wired into :8788 (`/api/ops_suite/scout_radar`), `web/index.html`, and `wf0_7x24_keepawake_watchdog.py`."""
        import wf22e_official_bestselling_x_fastmoss as wf22e

        # 1) GMV parsing & strict light-goods DNA filtering
        lo, hi, mid = wf22e.parse_gmv_range_mid_vnd("VND100000000.00~VND300000000.00")
        self.assertEqual((lo, hi, mid), (100_000_000.0, 300_000_000.0, 200_000_000.0))
        self.assertFalse(wf22e.is_light_goods_eligible("iPhone 18 Pro Max 256GB", "ShopDunk Store", 4.9)[0])
        self.assertFalse(wf22e.is_light_goods_eligible("Combo 10 bịch giấy treo 1 thùng", "Caipiao Store", 4.8)[0])
        self.assertFalse(wf22e.is_light_goods_eligible("Combo móc dán tường siêu chắc", "Gia Dụng Xinh", 4.2)[0])
        self.assertTrue(wf22e.is_light_goods_eligible("Combo 20 Móc Dán Tường Trong Suốt Siêu Dính Chống Nước", "Kho Gia Dụng Miền Nam", 4.8)[0])

        # 2) Black-horse surge + viral video overlap beats live-only stagnant item
        bh = wf22e.score_official_black_horse({
            "name": "Combo 20 Móc Dán Tường Trong Suốt Siêu Dính",
            "rank_1d": 12, "rank_7d": 18, "rank_30d": None,
            "gmv_7d_mid_vnd": 350_000_000, "rating": 4.85,
            "viral_video_hits": [{"video_id": "123", "views": 500000}], "live_hits": 0,
        })
        stale_live = wf22e.score_official_black_horse({
            "name": "Vật dụng bình thường",
            "rank_1d": 90, "rank_7d": 88, "rank_30d": 40,
            "gmv_7d_mid_vnd": 10_000_000, "rating": 4.5,
            "viral_video_hits": [], "live_hits": 1,
        })
        self.assertGreater(bh["official_score"], 85.0)
        self.assertGreater(bh["official_score"], stale_live["official_score"] + 40.0)
        self.assertIn("🔥30天新进黑马", bh["surge_tags"])
        self.assertIn("🎬官方爆款视频实证", bh["surge_tags"])

        # 3) Mandatory Commercial Homework Gate + Anti-Brushing + Relaxed Age/Creators + Market Capacity (Boss 2026-12-30):
        #    - Un-costed item NEVER gets S+ (capped at A-待核价 / A-待核1688)
        #    - Zero-review / brushing links are HARD-REJECTED (`🔴PASS-刷单/无评`)!
        #    - Unprofitable P&L (e.g. heavy 900g item) is HARD-CAPPED to `🔴PASS-难盈利`!
        #    - Mature profitable winner (>180d & >500 creators, real reviews >= 200, 5% BE ROI <= 2.4) IS ALLOWED to earn S+!
        _, g_uncosted, _ = wf22e.compute_dual_score(bh["official_score"], None, None)
        self.assertNotEqual(g_uncosted, "S+")

        # Anti-brushing & zero-review gate
        ok_b0, _ = wf22e.check_anti_brushing_gate({"review_count": 0, "product_rating": 4.8, "sold_total": 5000, "price_vnd": 89000}, "Normal Item")
        self.assertFalse(ok_b0)
        ok_b1, _ = wf22e.check_anti_brushing_gate({"review_count": 4, "product_rating": 4.8, "sold_total": 4000, "price_vnd": 89000}, "Normal Item")
        self.assertFalse(ok_b1)
        ok_b2, _ = wf22e.check_anti_brushing_gate({"review_count": 500, "product_rating": 4.8, "sold_total": 8000, "price_vnd": 89000}, "Thẻ Cảm Ơn Khách Hàng")
        self.assertFalse(ok_b2)
        _, g_brush, _ = wf22e.compute_dual_score(bh["official_score"], {
            "enriched": True, "price_vnd": 99000, "review_count": 0, "product_rating": 0.0, "sold_total": 28000,
        }, None, title="Thẻ Cảm Ơn")
        self.assertEqual(g_brush, "🔴PASS-刷单/无评")

        # Market capacity calculation
        mcap = wf22e.estimate_market_capacity(2800, 280_000_000, [{"sale_cnt": 12000, "sale_amount": 1_200_000_000}])
        self.assertEqual(mcap["origin_monthly_orders"], 3000)
        self.assertEqual(mcap["market_monthly_orders_est"], 5000)
        self.assertEqual(mcap["origin_share_pct"], 60.0)

        pnl_loss = wf22e.compute_candidate_unit_economics(87500, 12.0, 900, 2200, category_id="600024")
        self.assertFalse(pnl_loss["profitable_for_ads"])
        _, g_loss, _ = wf22e.compute_dual_score(bh["official_score"], {
            "enriched": True, "price_vnd": 87500, "creators": 20, "sold_7d": 1000, "commission_pct": 10.0,
            "review_count": 320, "product_rating": 4.7, "sold_total": 5000,
        }, pnl_loss)
        self.assertEqual(g_loss, "🔴PASS-难盈利")

        pnl_win = wf22e.compute_candidate_unit_economics(109000, 4.5, 120, 500, category_id="600001")
        self.assertTrue(pnl_win["profitable_for_ads"])
        self.assertLessEqual(pnl_win["breakeven_roi_5pct"], 2.0)
        # Mature link (>180d, >500 creators) with real reviews & strong profit MUST NOT be blocked!
        dual, grade, fm_tags = wf22e.compute_dual_score(bh["official_score"], {
            "enriched": True, "price_vnd": 109000, "creators": 650, "sold_28d": 4200, "sold_total": 25000,
            "review_count": 1850, "product_rating": 4.8, "launch_date": "2025-05-01",
            "commission_pct": 12.0, "video_share_pct": 65.0, "ad_traffic_pct": 45.0,
        }, pnl_win)
        self.assertEqual(grade, "S+")
        self.assertGreaterEqual(dual, 82.0)
        self.assertTrue(any("真评" in t for t in fm_tags))
        self.assertTrue(any("可盈利" in t for t in fm_tags))

        # 4) Web API, Dashboard UI, and WF0 daily cron wiring
        self.assertIn("/api/ops_suite/scout_radar", (ROOT / "web" / "app.py").read_text(encoding="utf-8"))
        self.assertIn("scoutRadarPanel", (ROOT / "web" / "index.html").read_text(encoding="utf-8"))
        self.assertIn("wf22e_official_x_fastmoss", (ROOT / "workflows" / "wf0_7x24_keepawake_watchdog.py").read_text(encoding="utf-8"))

    def test_94_wf22e_mandatory_video_creators_product_card_metrics(self):
        """2026-12-30 Boss Directive: Every product selection analysis & report MUST include
        短视频占比 (video_share_pct), 带货达人数 (creators), and 商品卡占比 (product_card_share_pct)."""
        import wf22e_official_bestselling_x_fastmoss as wf22e

        sample_dom = (
            "成交渠道占比 | 总销量 | 商品卡 | 17.76% | 2591 | 店铺自营号 | 2.49% | 363 | 达人带货 | 79.75% | 1.16万 | "
            "成交占比 | 总销量 | 视频 | 68.78% | 1.00万 | 直播 | 13.46% | 1964 | 商品卡 | 17.76% | 2591 | "
            "成交投放占比 | 广告投放（视频） | 48.79% | 7119"
        )
        sp = wf22e.parse_fastmoss_channel_splits(sample_dom)
        self.assertEqual(sp["video_share_pct"], 68.78)
        self.assertEqual(sp["product_card_share_pct"], 17.76)
        self.assertEqual(sp["live_share_pct"], 13.46)
        self.assertEqual(sp["affiliate_share_pct"], 79.75)
        self.assertEqual(sp["ad_traffic_pct"], 48.79)

        src = (ROOT / "workflows" / "wf22e_official_bestselling_x_fastmoss.py").read_text(encoding="utf-8")
        self.assertIn("带货达人数", src)
        self.assertIn("短视频% / 商品卡% / 直播%", src)
        self.assertIn("商品卡占比%", src)

        # RSI Green-Zone Lock (2026-12-30): WF5 MUST NOT acquire CDP 9222 lock or start sync_playwright
        # when all remaining queue items are held by is_in_transit_hold_sku!
        wf5_src = (ROOT / "workflows" / "wf5_auto_creative_uploader.py").read_text(encoding="utf-8")
        self.assertNotIn('acquire_cdp_lock("WF5", wait_timeout_s=600, port=cdp_port), sync_playwright()', wf5_src)
        pre_lock_block = wf5_src[wf5_src.find("allowed_skus"):wf5_src.find("acquire_cdp_lock(\"WF5\"")]
        self.assertIn("is_in_transit_hold_sku", pre_lock_block)

    def test_95_wf13_ignores_unsettled_zero_shop_gmv_when_ad_revenue_positive(self):
        """2026-12-31 RSI Green-Zone Guard: Right after midnight VN, post_shop_overview_stat may return
        0₫/0 orders for yday while official Marketing API v1.3 already reports verified ad_revenue > 0
        (exact 12-31 03:25 CST replay: shop_gmv=0 vs ad_revenue=881,912₫ / 27 orders -> bogus -385,761₫ loss).
        WF13 MUST ignore unsettled 0₫ shop_gmv, keep gmv/net_profit_est None, and reject gmv < 50% of ad_revenue in sanity gate."""
        import tempfile
        from datetime import datetime, timedelta
        from unittest import mock
        import wf13_daily_pnl as wf13

        vn_today = datetime.now(wf13.VN_TZ).date()
        yday = (vn_today - timedelta(days=1)).isoformat()
        d_prev = (vn_today - timedelta(days=2)).strftime("%Y/%m/%d")
        raw = {
            "compass": {"range": f"{d_prev} - {d_prev}", "gmv": 887669.0, "orders": 28.0},
            "home": {"gmv_7d": 23940545.0, "sku_orders_7d": 144.0},
            "ads": {"range": f"{yday} - {vn_today.isoformat()}", "cost": 2486602.0, "revenue": 4901866.0, "roi": 1.97},
            "aff": {"aff_gmv_7d": 3181626.0, "aff_comm_7d": 173662.0},
            "ads_daily": {
                yday: {
                    "cost": 385761.0,
                    "revenue": 881912.0,
                    "ad_orders": 27.0,
                    "roi": 2.29,
                    "shop_gmv": 0.0,
                    "shop_orders": 0.0,
                    "ads_source": "official_marketing_api_v1.3",
                },
            },
        }
        with tempfile.TemporaryDirectory() as td:
            fake_out = Path(td) / "pnl_latest.json"
            with mock.patch.object(wf13, "OUT_JSON", fake_out):
                pnl = wf13.build_pnl(raw)

        self.assertIsNone(pnl["gmv"], f"Unsettled 0₫ shop_gmv must NOT be trusted when ad_revenue=881,912₫! Got: {pnl}")
        self.assertIsNone(pnl["net_profit_est"], "Must NOT emit bogus -385,761₫ net loss when shop GMV is unsettled!")
        self.assertIn("gmv", pnl["missing_components"])
        self.assertTrue(any("unsettled" in n for n in pnl["notes"]))

        # Sanity gate must also hard-reject gmv=0₫ when ad_revenue=881,912₫
        ok_bad, errs_bad = wf13.validate_pnl_sanity({
            "date": yday, "gmv": 0.0, "orders": 0.0, "aov": None, "ad_revenue": 881912.0,
            "context": {"home_7d": {"gmv_7d": 23940545.0, "sku_orders_7d": 144.0}, "ads_daily": {}},
        })
        self.assertFalse(ok_bad)
        self.assertTrue(any("ad_revenue" in e for e in errs_bad))

    def test_96_wf0_auto_reload_and_wf3j_in_bcd_briefing(self):
        """2026-12-31 RSI Green-Zone Guard:
        1) WF0 watchdog MUST auto-reload when wf0_7x24_keepawake_watchdog.py changes on disk so newly added
           cron jobs (like wf3j_p0_bc_4k_outreach at 09:05 VN) NEVER get stranded in an old running process.
        2) wf3j_p0_bc_4k_outreach MUST NOT be blocked by OUTREACH_CRON_JOBS pause list.
        3) wf_bcd_daily_briefing MUST aggregate wf3j_p0_outreach_state.json for both B-shop and C-shop."""
        import tempfile
        from unittest import mock
        import wf0_7x24_keepawake_watchdog as wf0
        import wf_bcd_daily_briefing as bcd

        wf0_src = (ROOT / "workflows" / "wf0_7x24_keepawake_watchdog.py").read_text(encoding="utf-8")
        self.assertIn("wf3j_p0_bc_4k_outreach", wf0_src)
        self.assertNotIn("wf3j_p0_bc_4k_outreach", wf0.OUTREACH_CRON_JOBS)
        self.assertIn("WF0 AUTO-RELOAD", wf0_src)
        self.assertIn("script_mtime_start", wf0_src)

        with tempfile.TemporaryDirectory() as td:
            cfg = Path(td)
            (cfg / "wf3j_p0_outreach_state.json").write_text(json.dumps({
                "date_vn": "2026-12-31",
                "shops": {
                    "b_shop": {"today_sent": 4000, "im_sent": 60},
                    "c_shop": {"today_sent": 3995, "im_sent": 45},
                },
            }), encoding="utf-8")
            with mock.patch.object(bcd, "CFG", cfg):
                b = bcd.collect_b_shop("2026-12-31")
                c = bcd.collect_c_shop("2026-12-31")
            self.assertEqual(b["outreach_wf3h"]["p0_wf3j_today_sent"], 4000)
            self.assertEqual(b["outreach_wf3h"]["p0_wf3j_today_im"], 60)
            self.assertEqual(c["outreach"]["p0_wf3j_today_sent"], 3995)
            self.assertEqual(c["outreach"]["today_invited"], 3995)

    def test_97_sample_audit_stage2_anti_slider_pacing_login_vs_captcha_and_atomic_save(self):
        """2026-12-31 RSI Green-Zone Guard:
        1) sample_audit_v4._save_json & sample_video_semantic_v6._save_json must use per-thread unique tmp + retry
           so concurrent B/C/V6 saves on Windows NEVER fail with [WinError 5] PermissionError.
        2) Stage 2 must cleanly distinguish session_logged_out from captcha (0 CAPTCHA bypass, 0 mislabeling),
           use human pacing >= 1.5s (no 0.95s burst!), and expose stage2StatusBanner in web/sample_audit.html."""
        import concurrent.futures
        import tempfile
        import sample_audit_v4 as sa4
        import sample_video_semantic_v6 as v6

        self.assertEqual(sa4._detect_stage2_page_blocker("https://seller-vn.tiktok.com/account/login?x=1", "", False), "session_logged_out")
        self.assertEqual(sa4._detect_stage2_page_blocker("https://affiliate.tiktok.com/affiliate/assets/quota/overview", "请完成下列验证后继续", False), "captcha")
        self.assertEqual(sa4._detect_stage2_page_blocker("https://affiliate.tiktok.com/affiliate/assets/quota/overview", "Affiliate Center", True), "captcha")
        self.assertEqual(sa4._detect_stage2_page_blocker("https://affiliate.tiktok.com/affiliate/assets/quota/overview", "Affiliate Center", False), "ok")

        # Human pacing check: normal >= 1.6s, every 15th includes breather >= 5.0s
        for idx in (1, 2, 7, 14):
            d = sa4._stage2_human_pace_sleep(idx)
            self.assertGreaterEqual(d, 1.55)
            self.assertLessEqual(d, 3.0)
        d15 = sa4._stage2_human_pace_sleep(15)
        self.assertGreaterEqual(d15, 5.2)

        # Concurrent Windows atomic save stress test (zero WinError 5!)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "concurrent_snap.json"
            def _writer(i: int) -> None:
                if i % 2 == 0:
                    sa4._save_json(p, {"writer": "sa4", "i": i})
                else:
                    v6._save_json(p, {"writer": "v6", "i": i})
            with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
                list(pool.map(_writer, range(24)))
            loaded = json.loads(p.read_text(encoding="utf-8"))
            self.assertIn(loaded["writer"], ("sa4", "v6"))

        sa4_src = (ROOT / "engine" / "sample_audit_v4.py").read_text(encoding="utf-8")
        self.assertNotIn("time.sleep(0.95)", sa4_src)
        self.assertIn("stage2_status", sa4_src)
        html_src = (ROOT / "web" / "sample_audit.html").read_text(encoding="utf-8")
        self.assertIn("stage2StatusBanner", html_src)

    def test_98_cdp_lock_login_redirect_fast_fail_no_64s_timeout(self):
        """2026-12-31 13:15 RSI Patrol Self-Heal (fingerprints 0dfe3a48abff6784, a507a880c9bf4153, fcb389cc94a8e865):
        When TikTok Seller/Affiliate briefly bounces a page to /account/login or bare https://seller.tiktok.com/,
        wait_page_ready & goto_and_wait_ready MUST fast-fail (~1s, login_required=True) without burning 32s x 2 retries."""
        from unittest import mock
        import time
        import cdp_lock

        self.assertTrue(cdp_lock.is_login_or_session_redirect(
            "https://seller-vn.tiktok.com/compass/data-overview?shop_region=VN",
            "https://seller-vn.tiktok.com/account/login?redirect_url=https%3A%2F%2Fseller-vn.tiktok.com%2Fcompass",
        ))
        self.assertTrue(cdp_lock.is_login_or_session_redirect(
            "https://affiliate.tiktok.com/connection/creator-im?shop_region=VN",
            "https://seller.tiktok.com/",
        ))
        self.assertFalse(cdp_lock.is_login_or_session_redirect(
            "https://seller-vn.tiktok.com/account/login",
            "https://seller-vn.tiktok.com/account/login",
        ))
        self.assertFalse(cdp_lock.is_login_or_session_redirect(
            "https://seller-vn.tiktok.com/homepage?shop_region=VN",
            "https://seller-vn.tiktok.com/homepage?shop_region=VN",
        ))

        class _FakeLoginPage:
            url = "https://seller-vn.tiktok.com/account/login?redirect_url=homepage"
            goto_calls = 0

            def goto(self, url, **kw):
                self.goto_calls += 1

            def evaluate(self, script, arg=None):
                if isinstance(arg, list):
                    return False  # has_captcha -> False
                return {
                    "ready_state": "complete",
                    "text_len": 104,
                    "loading_only": False,
                    "visible_loaders": 0,
                    "blocking_masks": 0,
                    "sel_ok": True,
                    "txt_ok": False,
                    "is_not_found": False,
                }

            def wait_for_timeout(self, ms):
                time.sleep(min(0.45, ms / 1000.0))

        pg = _FakeLoginPage()
        t0 = time.time()
        with mock.patch.object(cdp_lock, "_inline_rsi_log") as m_log:
            res = cdp_lock.goto_and_wait_ready(
                pg,
                "https://seller-vn.tiktok.com/homepage?shop_region=VN",
                ready_text_any=["GMV"],
                ready_timeout_ms=15000,
                retries=2,
                workflow="wf13_daily_pnl",
                step="read_home",
            )
        elapsed = time.time() - t0
        self.assertFalse(res["ready"])
        self.assertTrue(res.get("login_required"))
        self.assertEqual(res.get("reason"), "session_login_redirect")
        self.assertEqual(pg.goto_calls, 1, "Must NOT retry login redirect!")
        self.assertLess(elapsed, 4.0, f"Login redirect must fast-fail in <4s, took {elapsed:.2f}s")
        self.assertTrue(m_log.called)
        self.assertEqual(m_log.call_args.kwargs.get("category"), "AUTH_SESSION_EXPIRED")

    def test_99_wf3h_target_invite_form_skeleton_reload_recovery_and_captcha_halt(self):
        """2027-01-01 13:15 RSI Patrol Self-Heal (fingerprint 47a844894e8d5ccd):
        Heavy 50-creator target-invitation/create SPA form stalled on visible_loaders=3 at 25s.
        Verify: (1) multilingual case-insensitive selector & 40s initial timeout,
        (2) 1 calm reload recovers skeleton stall without false P1 RSI spam,
        (3) CAPTCHA & login_required halt immediately with 0 reloads (0 bypass),
        (4) persistent failure after reload still logs RSI with workflow='wf3h_b_nosample_daily_wave'."""
        import wf3h_b_nosample_daily_wave as wf3h

        # Multilingual case-insensitive selector check
        self.assertIn("invitation name' i", wf3h.TARGET_INVITE_NAME_SELECTOR)
        self.assertIn("tên lời mời' i", wf3h.TARGET_INVITE_NAME_SELECTOR)
        self.assertIn("邀请名称", wf3h.TARGET_INVITE_NAME_SELECTOR)

        class _StubPage:
            def __init__(self):
                self.reloads = 0

            def reload(self, **kw):
                self.reloads += 1

        # Case 1: Skeleton stall on attempt 0 -> 1 calm reload -> succeeds cleanly (no false RSI log)
        pg1 = _StubPage()
        calls1 = []

        def _wait_recover(page, **kw):
            calls1.append(kw)
            if len(calls1) == 1:
                return {"ready": False, "captcha": False, "snapshot": {"visible_loaders": 3, "sel_ok": False}}
            return {"ready": True, "captcha": False}

        r1 = wf3h._wait_target_invite_form_ready(pg1, wait_fn=_wait_recover, has_captcha_fn=lambda p: False)
        self.assertTrue(r1["ready"])
        self.assertEqual(pg1.reloads, 1)
        self.assertEqual(r1["reloads"], 1)
        self.assertEqual(calls1[0]["timeout_ms"], 40000)
        self.assertFalse(calls1[0]["log_rsi"])
        self.assertTrue(calls1[1]["log_rsi"])
        self.assertEqual(calls1[1]["workflow"], "wf3h_b_nosample_daily_wave")

        # Case 2: CAPTCHA halts immediately with 0 reloads (ZERO bypass)
        pg2 = _StubPage()
        r2 = wf3h._wait_target_invite_form_ready(
            pg2,
            wait_fn=lambda page, **kw: {"ready": False, "captcha": True},
            has_captcha_fn=lambda p: True,
        )
        self.assertFalse(r2["ready"])
        self.assertTrue(r2["captcha"])
        self.assertEqual(pg2.reloads, 0)

        # Case 3: login_required halts immediately with 0 reloads
        pg3 = _StubPage()
        r3 = wf3h._wait_target_invite_form_ready(
            pg3,
            wait_fn=lambda page, **kw: {"ready": False, "login_required": True},
            has_captcha_fn=lambda p: False,
        )
        self.assertFalse(r3["ready"])
        self.assertTrue(r3["login_required"])
        self.assertEqual(pg3.reloads, 0)

        # Case 4: Persistent stall logs RSI on final attempt
        pg4 = _StubPage()
        calls4 = []

        def _wait_always_fail(page, **kw):
            calls4.append(kw)
            return {"ready": False, "captcha": False}

        r4 = wf3h._wait_target_invite_form_ready(pg4, wait_fn=_wait_always_fail, has_captcha_fn=lambda p: False)
        self.assertFalse(r4["ready"])
        self.assertEqual(pg4.reloads, 1)
        self.assertEqual(len(calls4), 2)
        self.assertEqual(calls4[-1]["workflow"], "wf3h_b_nosample_daily_wave")
        self.assertEqual(calls4[-1]["step"], "target_invite_form_load")

    def test_100_wf3h_active_group_cap_guard_and_cdp_lock_log_rsi_flag(self):
        """2027-01-02 11:15 RSI Patrol Self-Heal (fingerprints 47a844894e8d5ccd & edd5393a7196eae6):
        1) cdp_lock.wait_page_ready(..., log_rsi=False) must NOT spam phantom browser_cdp:page_ready RSI logs on soft retries.
        2) wf3h must detect TikTok's 1,000 active invitation-group cap both pre-flight (from wf3j_p0_outreach_state.json)
           and in Turbo API responses (skipping doomed UI target-invitation/create fallback completely)."""
        from unittest import mock
        import tempfile
        import cdp_lock
        import wf3h_b_nosample_daily_wave as wf3h

        # 1) cdp_lock.wait_page_ready log_rsi=False suppresses timeout RSI logging
        class _NeverReadyPage:
            url = "https://seller-vn.tiktok.com/affiliate/collaboration/target-invitation/create"

            def evaluate(self, script, arg=None):
                if isinstance(arg, list):
                    return False  # has_captcha -> False
                return {
                    "ready_state": "complete",
                    "text_len": 141,
                    "loading_only": False,
                    "visible_loaders": 3,
                    "blocking_masks": 0,
                    "sel_ok": False,
                    "txt_ok": True,
                    "is_not_found": False,
                }

            def wait_for_timeout(self, ms):
                pass

        with mock.patch.object(cdp_lock, "_inline_rsi_log") as m_log, \
             mock.patch.object(cdp_lock.time, "time", side_effect=[0.0, 0.1, 0.2, 5.0, 5.1, 5.2]):
            res_silent = cdp_lock.wait_page_ready(
                _NeverReadyPage(),
                ready_selector="input",
                timeout_ms=3000,
                workflow="wf3h_b_nosample_daily_wave",
                step="target_invite_form_load",
                log_rsi=False,
            )
        self.assertFalse(res_silent["ready"])
        self.assertFalse(m_log.called, "log_rsi=False must suppress intermediate timeout RSI log!")

        with mock.patch.object(cdp_lock, "_inline_rsi_log") as m_log2, \
             mock.patch.object(cdp_lock.time, "time", side_effect=[0.0, 0.1, 0.2, 5.0, 5.1, 5.2]):
            res_logged = cdp_lock.wait_page_ready(
                _NeverReadyPage(),
                ready_selector="input",
                timeout_ms=3000,
                workflow="wf3h_b_nosample_daily_wave",
                step="target_invite_form_load",
                log_rsi=True,
            )
        self.assertFalse(res_logged["ready"])
        self.assertTrue(m_log2.called, "log_rsi=True must log final timeout to RSI!")

        # 2) Active-group limit detection
        self.assertTrue(wf3h._is_active_group_limit_error(
            message="Operation Not Allowed. Cannot create another invitation group: the maximum number of active invitation groups has been reached."
        ))
        self.assertTrue(wf3h._is_active_group_limit_error(message="邀请计划数量已达到上限"))
        self.assertFalse(wf3h._is_active_group_limit_error(message="network timeout"))

        # 3) Pre-flight today's WF3J B-shop active-group cap guard
        with tempfile.TemporaryDirectory() as td:
            sp = Path(td) / "wf3j_state.json"
            sp.write_text(json.dumps({
                "date_vn": "2027-01-02",
                "shops": {
                    "b_shop": {
                        "quota_exhausted": True,
                        "quota_msg": "Cannot create another invitation group: the maximum number of active invitation groups has been reached.",
                    },
                    "c_shop": {"quota_exhausted": False, "quota_msg": ""},
                },
            }), encoding="utf-8")
            hit, msg = wf3h._is_b_shop_group_quota_exhausted_today(state_path=sp, today_vn="2027-01-02")
            self.assertTrue(hit)
            self.assertIn("maximum number of active invitation groups", msg)
            hit_stale, _ = wf3h._is_b_shop_group_quota_exhausted_today(state_path=sp, today_vn="2027-01-03")
            self.assertFalse(hit_stale, "Stale previous-day cap must NOT block next day!")

        # 4) Source-level check: Turbo API JS excludes isLimitErr from fallback_ui
        src = (ROOT / "workflows" / "wf3h_b_nosample_daily_wave.py").read_text(encoding="utf-8")
        self.assertIn("fallback_ui: !cRes.ok && !cRes.captcha && !invId && !isLimitErr", src)

    def test_101_sample_audit_bc_stratified_b65_c70_thresholds(self):
        """2027-01-02 Boss Stratified B65 / C70 Sample Audit Rubric:
        1) B-Shop (GMV Max amplifier): V6 selling + ful>=85% + total>=65 (CAN_SELL_STRONG >=60) -> GREEN_PASS.
        2) C-Shop (L0 0-Ads organic): V6 selling + ful>=90% + organic proof (units/gmv>0 or play>=500) + total>=70 -> GREEN_PASS;
           missing organic proof or ful<90% stays YELLOW_REVIEW (never wastes cash on 0-reach accounts!).
        3) WEAK_BOX_WAVER & CANNOT_SELL_TRAP remain permanently blocked from GREEN_PASS on BOTH shops.
        4) UI exposes per-shop stratified slider & rule label (`lblGreenTh`, `kGRule`, `b_green_threshold`, `c_green_threshold`)."""
        import sample_audit_v4 as sa
        import sample_video_semantic_v6 as v6

        cfg = dict(sa.DEFAULT_CONFIG)
        strong_v6 = v6.enforce_v6_sellability_rules({
            "sellability_verdict": "CAN_SELL_STRONG",
            "opened_real_product": True,
            "physical_proof_action": True,
            "hook_0_3s_and_scene": True,
            "native_clean_screen": True,
            "voice_persuasion_real": True,
            "production_trust_clarity": True,
            "sub_scores": {"g1_opened_8": 8, "g2_physical_proof_16": 14, "g3_hook_scene_8": 7, "g4_clean_screen_8": 8, "g5_voice_real_6": 6, "g6_clarity_4": 4},
        })
        ok_v6 = v6.enforce_v6_sellability_rules({
            "sellability_verdict": "CAN_SELL_OK",
            "opened_real_product": True,
            "physical_proof_action": True,
            "hook_0_3s_and_scene": True,
            "native_clean_screen": True,
            "voice_persuasion_real": True,
            "production_trust_clarity": True,
            "sub_scores": {"g1_opened_8": 7, "g2_physical_proof_16": 10, "g3_hook_scene_8": 6, "g4_clean_screen_8": 7, "g5_voice_real_6": 5, "g6_clarity_4": 3},
        })
        waver_v6 = v6.enforce_v6_sellability_rules({
            "sellability_verdict": "WEAK_BOX_WAVER",
            "opened_real_product": False,
            "physical_proof_action": False,
            "sub_scores": {"g1_opened_8": 0, "g2_physical_proof_16": 0, "g3_hook_scene_8": 4, "g4_clean_screen_8": 7, "g5_voice_real_6": 5, "g6_clarity_4": 3},
        })

        # 1) B-shop CAN_SELL_STRONG mid-tail creator scoring ~62..75 unlocks GREEN_PASS!
        b_strong = sa.score_applicant_v4({
            "shop_key": "b_shop",
            "handle": "b_strong_mid",
            "requested_product_title": "#04 PU身体乳涂抹扑",
            "total_gmv_vnd": 0,
            "video_gmv_vnd": 0,
            "units_sold": 12,
            "fulfillment_rate_pct": 92.0,
            "videos": [{"duration_s": 28.0, "play_cnt": 350, "visual_audit": {"ok": True, "visual_tag": "REAL_SHOT_CLEAN"}, "v6_audit": {**strong_v6, "ok": True}}],
        }, cfg)
        self.assertEqual(b_strong["tier"], "GREEN_PASS")
        self.assertGreaterEqual(b_strong["total_score"], 60)

        # 1b) B-shop CAN_SELL_OK with ful=86% & total>=65 -> GREEN_PASS; ful=80% -> stays YELLOW_REVIEW
        b_ok_pass = sa.score_applicant_v4({
            "shop_key": "b_shop",
            "handle": "b_ok_pass",
            "requested_product_title": "#04 PU身体乳涂抹扑",
            "total_gmv_vnd": 5_500_000,
            "video_gmv_vnd": 5_500_000,
            "units_sold": 45,
            "fulfillment_rate_pct": 86.0,
            "videos": [{"duration_s": 25.0, "play_cnt": 600, "products": ["kem body"], "visual_audit": {"ok": True, "visual_tag": "REAL_SHOT_CLEAN"}, "v6_audit": {**ok_v6, "ok": True}}],
        }, cfg)
        self.assertEqual(b_ok_pass["tier"], "GREEN_PASS")
        b_ok_lowful = sa.score_applicant_v4({
            **b_ok_pass,
            "handle": "b_ok_lowful",
            "fulfillment_rate_pct": 80.0,
        }, cfg)
        self.assertEqual(b_ok_lowful["tier"], "YELLOW_REVIEW")

        # 2) C-shop 0-Ads: needs >=70 + ful>=90% + organic proof
        c_pass = sa.score_applicant_v4({
            "shop_key": "c_shop",
            "handle": "c_organic_star",
            "requested_product_title": "#07 不锈钢Y字削皮刀",
            "total_gmv_vnd": 6_000_000,
            "video_gmv_vnd": 6_000_000,
            "units_sold": 55,
            "fulfillment_rate_pct": 94.0,
            "videos": [{"duration_s": 30.0, "play_cnt": 2500, "products": ["dao bào bếp"], "visual_audit": {"ok": True, "visual_tag": "REAL_SHOT_CLEAN"}, "v6_audit": {**strong_v6, "ok": True}}],
        }, cfg)
        self.assertEqual(c_pass["tier"], "GREEN_PASS")
        self.assertGreaterEqual(c_pass["total_score"], 70)

        # C-shop with 88% fulfillment (passes B85, fails C90!) must stay YELLOW_REVIEW
        c_lowful = sa.score_applicant_v4({**c_pass, "handle": "c_lowful", "fulfillment_rate_pct": 88.0}, cfg)
        self.assertEqual(c_lowful["tier"], "YELLOW_REVIEW")

        # C-shop with ZERO units/GMV and low views (play=120 < 500) must stay YELLOW_REVIEW even if strong video!
        c_zero_org = sa.score_applicant_v4({
            "shop_key": "c_shop",
            "handle": "c_no_organic",
            "requested_product_title": "#07 不锈钢Y字削皮刀",
            "total_gmv_vnd": 0,
            "video_gmv_vnd": 0,
            "units_sold": 0,
            "sample_credit_total_score": 82,
            "ec_video_publish_cnt_30d": 25,
            "fulfillment_rate_pct": 100.0,
            "videos": [{"duration_s": 30.0, "play_cnt": 120, "products": ["dao bào bếp"], "visual_audit": {"ok": True, "visual_tag": "REAL_SHOT_CLEAN"}, "v6_audit": {**strong_v6, "ok": True}}],
        }, cfg)
        self.assertNotEqual(c_zero_org["tier"], "GREEN_PASS")

        # 3) WEAK_BOX_WAVER can NEVER be GREEN_PASS even on B65!
        b_waver = sa.score_applicant_v4({
            "shop_key": "b_shop",
            "handle": "b_waver_trap",
            "requested_product_title": "#04 PU身体乳涂抹扑",
            "total_gmv_vnd": 40_000_000,
            "video_gmv_vnd": 40_000_000,
            "units_sold": 300,
            "ec_video_gpm_vnd": 200_000,
            "fulfillment_rate_pct": 100.0,
            "videos": [{"duration_s": 30.0, "play_cnt": 10000, "products": ["kem body"], "visual_audit": {"ok": True, "visual_tag": "REAL_SHOT_CLEAN"}, "v6_audit": {**waver_v6, "ok": True}}],
        }, cfg)
        self.assertNotEqual(b_waver["tier"], "GREEN_PASS")

        # 4) UI markers
        html_src = (ROOT / "web" / "sample_audit.html").read_text(encoding="utf-8")
        for m in ("lblGreenTh", "kGRule", "b_green_threshold", "c_green_threshold"):
            self.assertIn(m, html_src)

    def test_102_wf3j_platform_conflict_dedup_persistence(self):
        """2027-01-02 RSI Live Fix: WF3J must return & persist TikTok-returned `target_collaboration_conflicts`
        into 30d dedup so future runs NEVER repeat `sent=1, conflict=49` and burn 24h invitation-group slots!"""
        from unittest import mock
        import wf3j_p0_4k_category_outreach_and_im as wf3j

        lane = {"lane_id": "beauty_3pack", "sku_codes": ["#N8", "#06", "#04"]}
        creators = [
            {"username": "fresh_koc_1", "open_id": "oid_fresh_1", "propensity_score": 90.0},
            {"username": "conflicted_old_1", "open_id": "oid_conf_1", "propensity_score": 88.0},
            {"username": "invalid_koc_2", "open_id": "oid_inv_2", "propensity_score": 80.0},
        ]
        fake_resp = {
            "ok": True,
            "data": {
                "target_collaboration": {"id": "7726999999999999999"},
                "target_collaboration_conflicts": [{"creator_user_open_id": "oid_conf_1"}],
                "invalid_open_id_list": ["oid_inv_2"],
            },
        }
        with mock.patch.object(wf3j, "_call_shop_api", return_value=fake_resp):
            res = wf3j._send_target_collab_group("c_shop", lane, creators, batch_seq=1, std_comm_pct=15, ads_comm_pct=0)
        self.assertTrue(res["ok"])
        self.assertEqual(res["sent_cnt"], 1)
        self.assertEqual(res["conflict_cnt"], 2)
        conf_users = sorted(c["username"] for c in (res.get("conflicted_creators") or []))
        self.assertEqual(conf_users, ["conflicted_old_1", "invalid_koc_2"])

        known: set[str] = set()
        with mock.patch.object(wf3j.outreach_dedup, "record_invited_handles") as m_rec:
            n_saved = wf3j._persist_conflicted_handles("c_shop", res["conflicted_creators"], ["1739316723105105369"], known)
        self.assertEqual(n_saved, 2)
        self.assertIn("conflicted_old_1", known)
        self.assertIn("invalid_koc_2", known)
        m_rec.assert_called_once()

    def test_103_rsi_zalo_boot_safe_eval_and_cdp_page_closed_fast_fail(self):
        """2027-01-02 14:15 RSI Self-Heal (resolves e44bc50461b14e23, 0d7b56fd0097ec5e, 2043799239af6f8b, 59d0031b2de2e5bc):
        1) gncn_zalo_friends_c_push._safe_zalo_eval absorbs navigation context-destroyed & closed-page errors cleanly.
        2) cdp_lock.wait_page_ready / goto_and_wait_ready fast-fail on closed pages without 30s timeout or phantom RSI."""
        from unittest import mock
        import cdp_lock
        import gncn_zalo_friends_c_push as zpush

        class _NavDestroyedPage:
            def is_closed(self): return False
            def evaluate(self, _s): raise RuntimeError("Page.evaluate: Execution context was destroyed, most likely because of a navigation")

        class _ClosedPage:
            url = "https://affiliate.tiktok.com/connection/creator?shop_region=VN"
            def is_closed(self): return True
            def goto(self, *a, **kw): raise RuntimeError("Page.goto: Target page, context or browser has been closed")
            def evaluate(self, *a, **kw): raise RuntimeError("Page.evaluate: Target page, context or browser has been closed")
            def wait_for_timeout(self, _ms): pass

        val1, cl1 = zpush._safe_zalo_eval(_NavDestroyedPage(), "() => 1", default="FALLBACK")
        self.assertEqual(val1, "FALLBACK")
        self.assertFalse(cl1)

        val2, cl2 = zpush._safe_zalo_eval(_ClosedPage(), "() => 1", default="FALLBACK")
        self.assertEqual(val2, "FALLBACK")
        self.assertTrue(cl2)

        with mock.patch.object(cdp_lock, "_inline_rsi_log") as m_rsi:
            res_w = cdp_lock.wait_page_ready(_ClosedPage(), timeout_ms=30000, workflow="wf3f_affiliate_zalo_harvester", step="affiliate_home_load")
            res_g = cdp_lock.goto_and_wait_ready(_ClosedPage(), "https://affiliate.tiktok.com/connection/creator?shop_region=VN", ready_timeout_ms=30000, retries=1, workflow="wf3f_affiliate_zalo_harvester", step="affiliate_home_load")
        self.assertTrue(res_w.get("page_closed"))
        self.assertEqual(res_w.get("reason"), "page_closed")
        self.assertTrue(res_g.get("page_closed"))
        self.assertFalse(m_rsi.called, "Closed page fast-fail must NOT burn 30s or spam phantom PAGE_LOAD_TIMEOUT RSI!")

        wf3f_src = (ROOT / "workflows" / "wf3f_affiliate_zalo_harvester.py").read_text(encoding="utf-8")
        self.assertIn('home_ready.get("page_closed")', wf3f_src)

    def test_104_v6_grid16_hd_and_ab_calibration_rules(self):
        """2027-01-02 Boss A/B Eval Upgrade:
        1) sample_video_semantic_v6 provides `build_grid16_storyboard` (4x4 HD 16-frame 1440x2560)
           and attaches `grid16_path` + `mp4_path` (for native audio AI-TTS verification) to Plan-A queue items.
        2) `_build_v6_audit_prompt` embeds the 3 A/B error-book calibration rules (#11/#14/#19).
        3) Knowledge base records the 20-video A/B evaluation & error-book in `17_V6审片AB盲测对撞与错题迭代库.md`."""
        import sample_video_semantic_v6 as v6

        self.assertTrue(callable(getattr(v6, "build_grid16_storyboard", None)))
        v6_src = (ROOT / "engine" / "sample_video_semantic_v6.py").read_text(encoding="utf-8")
        for marker in ("def build_grid16_storyboard", "grid16_path", "mp4_path", "2027-01-02 A/B 错题校准"):
            self.assertIn(marker, v6_src)
        prompt_txt = v6._build_v6_audit_prompt("01_居家日用_HomeSupplies", {"title": "test", "duration_s": 25.0})
        self.assertIn("校准①", prompt_txt)
        self.assertIn("校准②", prompt_txt)
        self.assertIn("校准③", prompt_txt)
        kb_ab = ROOT / "knowledge_base" / "17_V6审片AB盲测对撞与错题迭代库.md"
        self.assertTrue(kb_ab.exists(), "17_V6审片AB盲测对撞与错题迭代库.md must exist")

    def test_105_sample_audit_quick_reject_all_v6_red_button(self):
        """2027-01-02 Boss: one-click batch 秒拒(转买返) for V6-audited RED creators.
        1) UI has `btnQuickRejectRed` + `quickRejectAllRed()` that only targets RED_BLOCK & v6_audited & not CAN_SELL_*; chunks requests.
        2) Backend Official API path skips handles missing application_id instead of falling back to slow browser path; 12 parallel workers."""
        html = (ROOT / "web" / "sample_audit.html").read_text(encoding="utf-8")
        for marker in ("btnQuickRejectRed", "function quickRejectAllRed", "function getQuickRejectRedHandles",
                       '.filter(a => a.tier === "RED_BLOCK")', "selectTier('YELLOW_REVIEW')", "CHUNK = 40", "skipped_no_application_id"):
            self.assertIn(marker, html)
        sa_src = (ROOT / "engine" / "sample_audit_v4.py").read_text(encoding="utf-8")
        self.assertIn("skipped_no_id", sa_src)
        self.assertIn('"skipped_no_application_id": skipped_no_id[:50]', sa_src)
        self.assertIn("max_workers=min(12, max(1, len(tasks)))", sa_src)

    def test_106_sample_followup_nudge_ghost_blacklist_and_weekly_sku_review(self):
        """2027-01-02 Boss: 交片追踪（7天自动催片 + 14天白嫖黑名单永久红灯）+ 每周按 SKU 审样复盘表."""
        from datetime import datetime, timedelta
        from unittest import mock
        import sample_followup_engine as sfe
        import sample_audit_v4 as sa

        today_d = datetime.now(sfe.VN_TZ).date()
        d_str = lambda delta: (today_d - timedelta(days=delta)).strftime("%Y-%m-%d 10:00:00 GMT+7")

        # 1) C-shop nudge copy strictly zero forbidden words (L0 zero-ads / zero Kim Cát)
        for n_no in (1, 2):
            c_txt = sfe.build_nudge_text("c_shop", "test_koc", "#06 透灰高颅顶魔力梳 (C店)", n_no, 9)
            b_txt = sfe.build_nudge_text("b_shop", "test_koc", "#06 透灰高颅顶魔力梳", n_no, 9)
            for bad in sfe.C_SHOP_FORBIDDEN_WORDS:
                self.assertNotIn(bad, c_txt.lower())
            self.assertIn("@test_koc", b_txt)

        # 2) plan_followups classifies 7d nudge, 3d gap, 14d ghost, posted, and >2d awaiting-shipment
        recs = [
            {"cohort_key": "b_shop:k1:1", "shop_key": "b_shop", "handle": "k1", "handle_lower": "k1", "creator_open_id": "oid1",
             "product_title": "#06 魔力梳", "sample_status": "SHIPPED", "approved_at_vn": d_str(8), "posted_videos_count": 0},
            {"cohort_key": "b_shop:k2:1", "shop_key": "b_shop", "handle": "k2", "handle_lower": "k2", "creator_open_id": "oid2",
             "product_title": "#07 削皮刀", "sample_status": "CONTENT_PENDING", "approved_at_vn": d_str(15), "posted_videos_count": 0},
            {"cohort_key": "c_shop:k3:1", "shop_key": "c_shop", "handle": "k3", "handle_lower": "k3", "creator_open_id": "oid3",
             "product_title": "#04 涂抹扑", "sample_status": "SHIPPED", "approved_at_vn": d_str(9), "posted_videos_count": 1},
            {"cohort_key": "c_shop:k4:1", "shop_key": "c_shop", "handle": "k4", "handle_lower": "k4", "creator_open_id": "oid4",
             "product_title": "#14 缝隙刷", "sample_status": "AWAITING_SHIPMENT", "approved_at_vn": d_str(3), "posted_videos_count": 0},
        ]
        plan = sfe.plan_followups(recs, {"records": {}})
        self.assertEqual([x["handle"] for x in plan["nudge"]], ["k1"])
        self.assertEqual([x["handle"] for x in plan["ghost"]], ["k2"])
        self.assertEqual([x["handle"] for x in plan["posted"]], ["k3"])
        self.assertEqual([x["handle"] for x in plan["await_ship"]], ["k4"])

        # Same-day or <3d gap suppresses duplicate nudge
        plan2 = sfe.plan_followups(recs, {"records": {"b_shop:k1:1": {"nudges_sent": 1, "last_nudge_date": d_str(1)[:10]}}})
        self.assertEqual(plan2["nudge"], [])

        # 3) Ghost blacklist enforces permanent RED_BLOCK in sample_audit_v4.score_applicant_v4
        fake_ghost = {"handle": "ghost_koc", "reason": "寄样 15 天未交片（已催 2 次）", "blacklisted_at_vn": "2027-01-02 10:00:00 GMT+7"}
        with mock.patch.object(sfe, "is_ghost_creator", return_value=fake_ghost):
            scored = sa.score_applicant_v4({
                "shop_key": "b_shop", "handle": "ghost_koc", "fulfillment_rate_pct": 95.0,
                "units_sold": 100, "video_gmv_vnd": 20_000_000, "total_gmv_vnd": 20_000_000,
                "videos": [{"item_id": "v1", "play_cnt": 5000, "v6_audit": {"ok": True, "sellability_verdict": "CAN_SELL_STRONG", "v6_score_50": 46}}],
            })
        self.assertEqual(scored["tier"], "RED_BLOCK")
        self.assertTrue(any("白嫖黑名单" in f for f in scored["red_flags"]))

        # 4) SKU weekly summary + web routes & UI wiring
        sku_rows = sfe.compute_sku_summary(recs)
        self.assertTrue(len(sku_rows) >= 3)
        app_src = (ROOT / "web" / "app.py").read_text(encoding="utf-8")
        html_src = (ROOT / "web" / "sample_audit.html").read_text(encoding="utf-8")
        self.assertIn('"/api/sample_audit/followup"', app_src)
        self.assertIn('"/api/sample_audit/followup/run"', app_src)
        self.assertIn("function renderFollowupSection", html_src)
        self.assertIn("function runFollowupNow", html_src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
