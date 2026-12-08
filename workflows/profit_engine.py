"""Profit engine: per-SKU unit economics + GMV Max ROI targets.

Usage:
    python workflows/profit_engine.py [--fx 3600] [--shop "Kim Cát"]

Reads config/sku_costs.json, prints a table, writes config/profit_targets.json.
Formulas (all VND, per unit at main price):
    landed_cost   = unit_cost_rmb*fx + weight_kg*first_leg_vnd_per_kg + packaging_vnd
    platform_fees = price*platform_fee_pct% + fixed_fee_vnd
    commission    = price*affiliate_comm_pct%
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
    landed = float(sku["unit_cost_rmb"]) * fx + weight_kg * float(d.get("first_leg_vnd_per_kg", 0)) + float(d.get("packaging_vnd", 0))
    fees = price * float(d.get("platform_fee_pct", 0)) / 100.0 + float(d.get("fixed_fee_vnd", 0))
    comm = price * float(d.get("affiliate_comm_pct", 0)) / 100.0 if include_commission else 0.0
    margin = price - landed - fees - comm
    margin_no_aff = price - landed - fees
    be = price / margin if margin > 0 else math.inf
    be_na = price / margin_no_aff if margin_no_aff > 0 else math.inf
    out.update(status="ok", landed_cost_vnd=round(landed), platform_fees_vnd=round(fees),
               commission_vnd=round(comm), unit_margin_vnd=round(margin),
               margin_pct=round(margin / price * 100, 1),
               break_even_roi=round(be, 2) if be != math.inf else None,
               target_roi=round(be * SAFETY, 2) if be != math.inf else None,
               break_even_roi_no_affiliate=round(be_na, 2) if be_na != math.inf else None,
               target_roi_no_affiliate=round(be_na * SAFETY, 2) if be_na != math.inf else None)
    if be == math.inf:
        out["status"] = "loss_making"
    return out


def load_costs(path: Path = COSTS) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def run(fx: float | None = None, shop: str | None = None, write: bool = True) -> list[dict]:
    data = load_costs()
    meta = data.get("_meta", {})
    fx = float(fx or meta.get("fx_vnd_per_rmb", 3600))
    rows = [compute_sku(s, fx, meta.get("defaults")) for s in data["skus"] if not shop or s.get("shop") == shop]
    if write:
        TARGETS.write_text(json.dumps({"generated": datetime.now().isoformat(timespec="seconds"), "fx_vnd_per_rmb": fx,
                                       "safety_factor": SAFETY, "skus": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    return rows


def print_table(rows: list[dict]) -> None:
    hdr = f"{'SKU':<34}{'price':>8}{'landed':>8}{'fees':>8}{'comm':>7}{'margin':>8}{'BE ROI':>8}{'target':>8}{'BE(noAff)':>10}"
    print(hdr); print("-" * len(hdr))
    for r in rows:
        name = (r.get("name") or "")[:32]
        if r["status"] == "missing_cost":
            print(f"{name:<34}{r['price_vnd']:>8.0f}  TODO: {r.get('todo')}")
            continue
        f = lambda v: "LOSS" if v is None else f"{v:.2f}"
        print(f"{name:<34}{r['price_vnd']:>8.0f}{r['landed_cost_vnd']:>8}{r['platform_fees_vnd']:>8}{r['commission_vnd']:>7}"
              f"{r['unit_margin_vnd']:>8}{f(r['break_even_roi']):>8}{f(r['target_roi']):>8}{f(r['break_even_roi_no_affiliate']):>10}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fx", type=float, default=None)
    ap.add_argument("--shop", default=None)
    a = ap.parse_args()
    rs = run(a.fx, a.shop)
    print_table(rs)
    print(f"\n-> {TARGETS}")
