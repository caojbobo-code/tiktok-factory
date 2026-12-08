"""Profit engine: per-SKU unit economics + GMV Max ROI targets (7% Shop Ads Commission).

Usage:
    python workflows/profit_engine.py [--fx 3930] [--shop "Kim Cát"]

Reads config/sku_costs.json, prints a table, writes config/profit_targets.json.
Formulas (all VND, per unit at main price):
    freight       = max(weight_kg*first_leg_vnd_per_kg, vol_cbm*first_leg_vnd_per_cbm)
    landed_cost   = unit_cost_rmb*fx + freight + packaging_vnd
    platform_fees = price*platform_fee_pct% + fixed_fee_vnd
    commission    = price*affiliate_comm_pct%   (Shop Ads commission, default 7.0%, non-stacking)
    unit_margin   = price - landed_cost - platform_fees - commission
    break_even_roi = price / unit_margin   (inf if margin <= 0)
    target_roi    = break_even_roi * 1.15
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COSTS = ROOT / "config" / "sku_costs.json"
TARGETS = ROOT / "config" / "profit_targets.json"
SAFETY = 1.15


def compute_sku(sku: dict, fx: float, defaults: dict | None = None, include_commission: bool = True) -> dict:
    d = dict(defaults or {})
    d.update({k: v for k, v in sku.items() if v is not None})
    price = float(sku.get("price_vnd_main") or 0)
    out = {"key": sku.get("key"), "product_id": sku.get("product_id"), "name": sku.get("name"),
           "shop": sku.get("shop"), "price_vnd": price}
    if sku.get("unit_cost_rmb") is None or price <= 0:
        out.update(status="missing_cost", todo=sku.get("todo", "unit_cost_rmb missing"))
        return out
    weight_kg = float(d.get("weight_g") or 0) / 1000.0
    freight_kg = weight_kg * float(d.get("first_leg_vnd_per_kg", 0))
    vol_cm3 = float(d.get("vol_cm3") or 0)
    cbm_rate = float(d.get("first_leg_vnd_per_cbm") or 0)
    freight_vol = (vol_cm3 / 1_000_000.0) * cbm_rate if (vol_cm3 > 0 and cbm_rate > 0) else 0.0
    freight = max(freight_kg, freight_vol)
    freight_mode = "抛货" if (freight_vol > freight_kg and freight_vol > 0) else "重货"

    landed = float(sku["unit_cost_rmb"]) * fx + freight + float(d.get("packaging_vnd", 0))
    fees = price * float(d.get("platform_fee_pct", 0)) / 100.0 + float(d.get("fixed_fee_vnd", 0))
    comm_pct = float(d.get("affiliate_comm_pct", 0)) if include_commission else 0.0
    std_comm_pct = float(d.get("standard_comm_pct", 15.0))
    comm = price * comm_pct / 100.0
    std_comm = price * std_comm_pct / 100.0

    margin = price - landed - fees - comm
    margin_no_aff = price - landed - fees
    margin_organic = price - landed - fees - std_comm

    be = price / margin if margin > 0 else math.inf
    be_na = price / margin_no_aff if margin_no_aff > 0 else math.inf

    net_roi3_vnd = margin - price / 3.0
    net_roi4_vnd = margin - price / 4.0

    out.update(
        status="ok",
        affiliate_comm_pct=comm_pct,
        standard_comm_pct=std_comm_pct,
        freight_mode=freight_mode,
        landed_cost_vnd=round(landed),
        platform_fees_vnd=round(fees),
        commission_vnd=round(comm),
        unit_margin_vnd=round(margin),
        unit_margin_rmb=round(margin / fx, 2),
        margin_pct=round(margin / price * 100, 1),
        organic_margin_vnd=round(margin_organic),
        organic_margin_rmb=round(margin_organic / fx, 2),
        ads_net_roi3_rmb=round(net_roi3_vnd / fx, 2),
        ads_net_roi4_rmb=round(net_roi4_vnd / fx, 2),
        break_even_roi=round(be, 2) if be != math.inf else None,
        target_roi=round(be * SAFETY, 2) if be != math.inf else None,
        break_even_roi_no_affiliate=round(be_na, 2) if be_na != math.inf else None,
        target_roi_no_affiliate=round(be_na * SAFETY, 2) if be_na != math.inf else None,
    )
    if be == math.inf:
        out["status"] = "loss_making"
    return out


def load_costs(path: Path = COSTS) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def run(fx: float | None = None, shop: str | None = None, write: bool = True) -> list[dict]:
    data = load_costs()
    meta = data.get("_meta", {})
    defaults = meta.get("defaults", {})
    fx = float(fx or meta.get("fx_vnd_per_rmb", 3930))
    rows = [compute_sku(s, fx, defaults) for s in data["skus"] if not shop or s.get("shop") == shop]
    if write:
        TARGETS.write_text(json.dumps({
            "generated": datetime.now().isoformat(timespec="seconds"),
            "fx_vnd_per_rmb": fx,
            "affiliate_comm_pct": float(defaults.get("affiliate_comm_pct", 7.0)),
            "standard_comm_pct": float(defaults.get("standard_comm_pct", 15.0)),
            "logistics_note": "义乌→胡志明 重货 ¥4.2/kg | 抛货 ¥780/方",
            "safety_factor": SAFETY,
            "skus": rows,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
    return rows


def print_table(rows: list[dict]) -> None:
    hdr = f"{'SKU':<34}{'price':>8}{'landed':>8}{'fees':>8}{'comm7%':>7}{'margin':>8}{'BE(7%)':>8}{'target':>8}{'BE(0%)':>8}{'R3(¥)':>7}{'R4(¥)':>7}"
    print(hdr); print("-" * len(hdr))
    for r in rows:
        name = (r.get("name") or "")[:32]
        if r["status"] == "missing_cost":
            print(f"{name:<34}{r['price_vnd']:>8.0f}  TODO: {r.get('todo')}")
            continue
        f = lambda v: "LOSS" if v is None else f"{v:.2f}"
        print(f"{name:<34}{r['price_vnd']:>8.0f}{r['landed_cost_vnd']:>8}{r['platform_fees_vnd']:>8}{r['commission_vnd']:>7}"
              f"{r['unit_margin_vnd']:>8}{f(r['break_even_roi']):>8}{f(r['target_roi']):>8}{f(r['break_even_roi_no_affiliate']):>8}"
              f"{r['ads_net_roi3_rmb']:>7.2f}{r['ads_net_roi4_rmb']:>7.2f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fx", type=float, default=None)
    ap.add_argument("--shop", default=None)
    a = ap.parse_args()
    rs = run(a.fx, a.shop)
    print_table(rs)
    print(f"\n-> {TARGETS}")
