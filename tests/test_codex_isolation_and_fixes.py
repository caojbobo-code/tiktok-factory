"""Regression tests for Codex isolation guards (fail-closed) and 4 code-review fixes (WF14/WF13/WF23/WF5)."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workflows"))

import codex_isolation_guard as cg  # noqa: E402
import guardrails  # noqa: E402
import wf5_auto_creative_uploader as wf5  # noqa: E402
import wf6c_auto_sample_approver as wf6c  # noqa: E402
import wf9g_pc_matrix_gmvmax_auditor as wf9g  # noqa: E402
import wf13_daily_pnl as wf13  # noqa: E402
import wf14_affiliate_funnel_and_health as wf14  # noqa: E402


class TestCodexIsolationAndFixes(unittest.TestCase):
    def test_codex_guard_blocks_c02_and_allows_a01_members(self):
        self.assertTrue(cg.is_codex_protected("1739153086755603854")[0])
        self.assertTrue(cg.is_codex_protected("7720186255975204616")[0])
        self.assertTrue(cg.is_codex_protected({"7720186255975204616"})[0])
        self.assertTrue(cg.is_codex_protected("[Codex] C02 Clean 7D")[0])
        self.assertTrue(cg.is_codex_protected("1739046218178463118", include_active_members=True)[0])
        self.assertTrue(cg.is_codex_protected("1738679748299097486", include_active_members=True)[0])
        self.assertFalse(cg.is_codex_protected("1738703397814371726", include_active_members=True)[0])
        self.assertFalse(cg.is_codex_protected("1738967422904927630", include_active_members=True)[0])

    def test_codex_guard_fails_closed_on_unreadable_config(self):
        orig_race, orig_tr = cg.RACE_CFG_PATH, cg.IN_TRANSIT_CFG_PATH
        try:
            cg.RACE_CFG_PATH = ROOT / "config" / "_nonexistent_race_cfg.json"
            cg.IN_TRANSIT_CFG_PATH = ROOT / "config" / "_nonexistent_transit_cfg.json"
            b1, r1 = cg.is_codex_protected("1739046218178463118", include_active_members=True)
            b2, r2 = cg.is_in_transit_protected("1739046736000812430")
            self.assertTrue(b1)
            self.assertIn("fail_closed", r1)
            self.assertTrue(b2)
            self.assertIn("fail_closed", r2)
        finally:
            cg.RACE_CFG_PATH, cg.IN_TRANSIT_CFG_PATH = orig_race, orig_tr

    def test_guardrails_and_wf6c_block_codex_and_in_transit(self):
        self.assertEqual(guardrails.evaluate("budget", "[Codex] C02 Clean 7D", 100000, 110000)[0], "deny")
        self.assertEqual(guardrails.evaluate("promo", "7720186255975204616", 0, 1)[0], "deny")
        self.assertEqual(guardrails.evaluate("price", "1739046218178463118", 17900, 18000)[0], "deny")
        self.assertEqual(guardrails.evaluate("stock", "1739046797641680270", 0, 100)[0], "deny")
        self.assertIsNotNone(wf6c._matches_in_transit_hold({"product_id": "1739153086755603854"}, set(), []))
        self.assertIsNotNone(wf6c._matches_in_transit_hold({"product_id": "1739046797641680270"}, set(), []))

    def test_wf14_separates_normal_24h_from_nextday_and_deduplicates_orders(self):
        sample = (
            "24 小时内发货\n10\n24 小时内自动取消\n0\n备货超时\n0\n找到 10 个订单\n"
            "587000000000000001 待发货 次日达 昨天\n"
            "587000000000000002 待发货 次日达 2 小时前\n"
            "587000000000000003 待发货 次日达 1 小时前\n"
            "587000000000000004 待发货 3 小时前\n"
        )
        parsed = wf14.parse_orders_health(sample)
        self.assertEqual(parsed["ship_within_24h_count"], 10)
        self.assertEqual(parsed["next_day_order_rows"], 3)
        self.assertEqual(parsed["unshipped_over_20h_count"], 1)
        self.assertEqual(parsed["unshipped_next_day_or_20h_count"], 3)
        ev = wf14.evaluate_health_alerts(parsed)
        self.assertEqual(ev["alerts"][0]["value"], 3)

        unscraped = wf14.parse_orders_health("24 小时内发货\n10\n24 小时内自动取消\n0\n备货超时\n0\n")
        self.assertIsNone(unscraped["next_day_order_rows"])
        self.assertEqual(len(wf14.evaluate_health_alerts(unscraped)["alerts"]), 0)

    def test_wf13_distinguishes_missing_zero_and_prorated_estimates(self):
        vn_now = datetime.now(timezone(timedelta(hours=7)))
        yday_s = (vn_now.date() - timedelta(days=1)).strftime("%Y/%m/%d")
        yday_iso = (vn_now.date() - timedelta(days=1)).isoformat()

        raw_prorated = {
            "compass": {"range": f"{yday_s} - {yday_s}", "gmv": 1000000.0, "orders": 40.0, "affiliate_video_gmv": 200000.0},
            "ads": {"range": "2026-12-10 - 2026-12-17", "cost": 5600000.0, "revenue": 8000000.0, "roi": 1.43},
            "aff": {"aff_gmv_7d": 10000000.0, "aff_comm_7d": 600000.0},
            "ads_daily": {},
        }
        p_a = wf13.build_pnl(raw_prorated)
        self.assertIsNone(p_a["ad_cost"])
        self.assertEqual(p_a["ad_cost_prorated_ref"], 700000)
        self.assertIsNone(p_a["net_profit_est"])

        raw_zero = {
            "compass": {"range": f"{yday_s} - {yday_s}", "gmv": 0.0, "orders": 0.0, "affiliate_video_gmv": 0.0},
            "ads": {},
            "aff": {"aff_gmv_7d": 10000000.0, "aff_comm_7d": 600000.0},
            "ads_daily": {yday_iso: {"cost": 0.0, "revenue": 0.0, "ad_orders": 0.0}},
        }
        p_z = wf13.build_pnl(raw_zero)
        self.assertEqual(p_z["gmv"], 0.0)
        self.assertEqual(p_z["net_profit_est"], 0)

        raw_nocomm = {
            "compass": {"range": f"{yday_s} - {yday_s}", "gmv": 1000000.0, "orders": 40.0, "affiliate_video_gmv": None},
            "ads": {},
            "aff": {"aff_gmv_7d": 10000000.0, "aff_comm_7d": 600000.0},
            "ads_daily": {yday_iso: {"cost": 500000.0, "revenue": 900000.0, "ad_orders": 35.0}},
        }
        p_nc = wf13.build_pnl(raw_nocomm)
        self.assertIsNone(p_nc["affiliate_comm"])
        self.assertIsNone(p_nc["net_profit_est"])

    def test_wf9g_and_wf5_compliance(self):
        self.assertEqual(wf9g._verdict(100.0, {"status": "已生效", "cost": None, "orders": None, "roi": None})[0], "DATA_INCOMPLETE_HOLD")
        import json
        blob = json.dumps(wf5.SKU_PRODUCT_MAP, ensure_ascii=False).lower()
        self.assertNotIn("2 lớp", blob)
        self.assertNotIn("10 miếng 25k", blob)
        self.assertNotIn("19.9k", blob)


if __name__ == "__main__":
    unittest.main()
