#!/usr/bin/env python3
"""
Step 0 — Initialize SKU Product Truth Pack (00_sku_truth/{sku}/).
Hard gate: refuses to initialize without a real physical reference image (ref.jpg)
and explicit real pricing / in_stock status.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from PIL import Image

from config import ensure_vault_dirs


def init_sku(
    sku: str,
    ref_image: Path,
    batch_code: str,
    name_zh: str,
    name_vi: str,
    visual_identity_lock: str,
    forbidden_visuals: list[str],
    price_1pc_vnd: int,
    price_2pc_vnd: int,
    price_label_short: str,
    in_stock: bool,
    selling_points_vi: list[str],
) -> Path:
    if not ref_image.exists():
        raise FileNotFoundError(f"Real physical reference image not found: {ref_image}")

    dirs = ensure_vault_dirs(sku)
    truth_dir = dirs["truth"]
    ref_dst = truth_dir / "ref.jpg"

    img = Image.open(ref_image).convert("RGB")
    img.thumbnail((1080, 1080), Image.Resampling.LANCZOS)
    img.save(ref_dst, "JPEG", quality=93)

    truth = {
        "schema_version": "v2.0",
        "sku": sku,
        "batch_code": batch_code,
        "name_zh": name_zh,
        "name_vi": name_vi,
        "source_ref_path": str(ref_image),
        "ref_jpg": str(ref_dst),
        "visual_identity_lock": visual_identity_lock,
        "forbidden_visuals": forbidden_visuals,
        "pricing": {
            "price_1pc_vnd": price_1pc_vnd,
            "price_2pc_vnd": price_2pc_vnd,
            "price_label_short": price_label_short,
            "discount_badge": "-50% · FREESHIP",
        },
        "in_stock": bool(in_stock),
        "pilot_3_approved_by_boss": False,
        "selling_points_vi": selling_points_vi,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    truth_path = truth_dir / "truth.json"
    truth_path.write_text(json.dumps(truth, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[Step 0 OK] Initialized truth pack for {sku} -> {truth_dir}")
    print(f"  ref.jpg : {ref_dst} ({img.size[0]}x{img.size[1]})")
    print(f"  in_stock: {in_stock} | price: {price_label_short}")
    return truth_path


def main() -> None:
    ap = argparse.ArgumentParser(description="Step 0: Initialize SKU Truth Pack")
    ap.add_argument("--sku", required=True)
    ap.add_argument("--ref-image", required=True)
    ap.add_argument("--batch-code", required=True)
    ap.add_argument("--name-zh", required=True)
    ap.add_argument("--name-vi", required=True)
    ap.add_argument("--visual-lock", required=True)
    ap.add_argument("--forbidden", default="")
    ap.add_argument("--price-1pc", type=int, required=True)
    ap.add_argument("--price-2pc", type=int, required=True)
    ap.add_argument("--price-label", required=True)
    ap.add_argument("--in-stock", action="store_true", default=False)
    ap.add_argument("--points", nargs="*", default=[])
    args = ap.parse_args()

    forbid = [x.strip() for x in args.forbidden.split("|") if x.strip()]
    init_sku(
        sku=args.sku,
        ref_image=Path(args.ref_image),
        batch_code=args.batch_code,
        name_zh=args.name_zh,
        name_vi=args.name_vi,
        visual_identity_lock=args.visual_lock,
        forbidden_visuals=forbid,
        price_1pc_vnd=args.price_1pc,
        price_2pc_vnd=args.price_2pc,
        price_label_short=args.price_label,
        in_stock=args.in_stock,
        selling_points_vi=args.points,
    )


if __name__ == "__main__":
    main()
