import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "workflows"))
from profit_engine import compute_sku  # noqa: E402


def test_basic_formula():
    sku = {"key": "t", "price_vnd_main": 100000, "unit_cost_rmb": 5, "weight_g": 100,
           "platform_fee_pct": 20, "fixed_fee_vnd": 3000, "packaging_vnd": 1000,
           "affiliate_comm_pct": 10, "first_leg_vnd_per_kg": 40000}
    r = compute_sku(sku, fx=3600)
    # landed = 18000 + 4000 + 1000 = 23000; fees = 23000; comm = 10000 -> margin 44000
    assert r["landed_cost_vnd"] == 23000
    assert r["platform_fees_vnd"] == 23000
    assert r["unit_margin_vnd"] == 44000
    assert math.isclose(r["break_even_roi"], round(100000 / 44000, 2))
    assert math.isclose(r["target_roi"], round(100000 / 44000 * 1.15, 2))


def test_missing_cost():
    assert compute_sku({"price_vnd_main": 10000, "unit_cost_rmb": None}, 3600)["status"] == "missing_cost"


def test_loss_making():
    r = compute_sku({"price_vnd_main": 10000, "unit_cost_rmb": 5, "platform_fee_pct": 20}, 3600)
    assert r["status"] == "loss_making" and r["break_even_roi"] is None


if __name__ == "__main__":
    test_basic_formula(); test_missing_cost(); test_loss_making(); print("OK")
