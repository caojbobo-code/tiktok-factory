#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V2 — Generic Post-Visual-Audit Approver & Dual-Track B-Shop Uploader (Any Arrived SKU).

ONLY call AFTER Chief Agent has visually inspected EVERY video's `audit_6f.jpg` + `1fps.jpg` (Rule #9)!
Performs:
  1. Copies approved MP4s + metadata from `04_pending_review/<sku>/` -> `05_approved_ready/<sku>/`
  2. Pushes each approved MP4 to B-shop Official P1 Marketing API v1.3 Video Library (zero budget/ROI touch)
  3. Enqueues each approved MP4 with its unique Vietnamese caption into `config/gmvmax_publish_queue.json`
  4. Runs patched `workflows/wf5_auto_creative_uploader.py --skus <sku> --cdp-port 9222 --max-per-sku 25`
     so every video lands in B-shop 创意作品 -> auto-ingested by that SKU's AUTO_SELECTION GMV Max campaign!
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VAULT_ROOT = Path(r"E:\TK_Video_Factory_V2")

SKU_B_PIDS = {
    "crevice_brush_vn": "1739046797641680270",
    "peeler_stainless_y_vn": "1739412889486132622",
    "nano_hair_remover_vn": "1739227277968115086",
    "volume_magic_comb_vn": "1739046694427854222",
    "pu_lotion_applicator_vn": "1739046736000812430",
    "bathroom_magic_eraser_vn": "1739046218178463118",
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sku", required=True, choices=sorted(SKU_B_PIDS.keys()))
    ap.add_argument("--prefix", required=True, help="Filename prefix of visually-audited videos to approve & upload")
    ap.add_argument("--exclude", default="", help="Comma-separated video stems to exclude")
    ap.add_argument("--skip-wf5", action="store_true", help="Only stage + P1 API upload")
    args = ap.parse_args()

    sku = args.sku
    b_pid = SKU_B_PIDS[sku]
    pend_dir = VAULT_ROOT / "04_pending_review" / sku
    appr_dir = VAULT_ROOT / "05_approved_ready" / sku
    appr_dir.mkdir(parents=True, exist_ok=True)
    excl = {s.strip() for s in args.exclude.split(",") if s.strip()}

    mp4s = sorted(p for p in pend_dir.glob(f"{args.prefix}*.mp4") if p.stem not in excl)
    if not mp4s:
        print(f"No matching MP4s for sku={sku} prefix={args.prefix}!", flush=True)
        return 1

    approved_targets: list[tuple[Path, str]] = []
    for src in mp4s:
        dst = appr_dir / src.name
        shutil.copy2(src, dst)
        js = src.with_suffix(".json")
        cap = f"Sản phẩm gia dụng tiện ích siêu bền ưu đãi -50% #giadung #review"
        if js.exists():
            meta = json.loads(js.read_text(encoding="utf-8"))
            meta["visual_audit_status"] = "PASS"
            meta["boss_batch_mandate"] = f"{sku}_SCALE_TO_20"
            dst.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
            if meta.get("title_vi"):
                cap = str(meta["title_vi"])[:95]
        approved_targets.append((dst, cap))
    print(f"=== Staged {len(approved_targets)} visually-audited {sku} videos to 05_approved_ready ===", flush=True)

    # Push to B-shop P1 Marketing API v1.3 Video Library
    sys.path.insert(0, str(ROOT / "engine"))
    spec = importlib.util.spec_from_file_location("push_ads", str(ROOT / "engine" / "05_push_to_tiktok_ads.py"))
    push_ads = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(push_ads)

    cfg = push_ads.load_ads_config()
    cfg["campaign_id"] = ""
    sku_dir = ROOT / "products" / sku
    out_dir = sku_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    ledger = push_ads.load_push_ledger(out_dir)

    to_api = [p for p, _ in approved_targets if p.name not in ledger]
    if to_api:
        n_api = push_ads.push_via_api(sku_dir, cfg, to_api, ledger)
        print(f"=== P1 API Library uploaded ({sku}): {n_api}/{len(to_api)} ===", flush=True)
    else:
        print(f"=== P1 API Library ({sku}): all already uploaded ===", flush=True)

    # Enqueue into WF5 publish queue
    qp = ROOT / "config" / "gmvmax_publish_queue.json"
    q = json.loads(qp.read_text(encoding="utf-8")) if qp.exists() else {"items": []}
    items = q.get("items") or []
    existing_paths = {str(it.get("path") or "") for it in items}
    added = 0
    for p, cap in approved_targets:
        sp = str(p)
        if sp not in existing_paths:
            items.append({
                "sku": sku,
                "product_id": b_pid,
                "path": sp,
                "filename": p.name,
                "caption_vi": cap,
                "status": "ready_to_upload",
                "source": f"video_factory_v2_{sku}_scale20",
                "boss_approved": True,
            })
            added += 1
    q["items"] = items
    qp.write_text(json.dumps(q, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"=== WF5 queue enqueued ({sku}): {added} new items ===", flush=True)

    if args.skip_wf5:
        return 0

    cmd = [sys.executable, str(ROOT / "workflows" / "wf5_auto_creative_uploader.py"), "--skus", sku, "--cdp-port", "9222", "--max-per-sku", "25"]
    print(f"=== Running WF5 creative uploader for B-shop {sku} ({b_pid}) ===", flush=True)
    return subprocess.run(cmd, cwd=str(ROOT)).returncode


if __name__ == "__main__":
    raise SystemExit(main())
