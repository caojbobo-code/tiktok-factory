#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V2 — Approve (Post-Visual-Audit) & Dual-Track Upload #14 Batch to B-Shop.

ONLY call this AFTER Chief Agent has visually inspected EVERY video's `audit_6f.jpg` + `1fps.jpg` (Rule #9)!
Performs:
  1. Copies approved MP4s + metadata from `04_pending_review/crevice_brush_vn/` -> `05_approved_ready/crevice_brush_vn/`
  2. Pushes each approved MP4 to B-shop Official P1 Marketing API v1.3 Video Library (zero budget/ROI mutation)
  3. Enqueues each approved MP4 with its unique Vietnamese caption into `config/gmvmax_publish_queue.json`
  4. Runs patched `workflows/wf5_auto_creative_uploader.py --skus crevice_brush_vn --cdp-port 9222 --max-per-sku 20`
     so every video lands in B-shop `#14` 创意作品 (`1739046797641680270`) -> auto-ingested by GMV Max (`1885800720788577`).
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
PENDING_DIR = Path(r"E:\TK_Video_Factory_V2\04_pending_review\crevice_brush_vn")
APPROVED_DIR = Path(r"E:\TK_Video_Factory_V2\05_approved_ready\crevice_brush_vn")
SKU = "crevice_brush_vn"
B_PID = "1739046797641680270"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default="P14_S20_", help="Filename prefix of visually-audited videos to approve & upload")
    ap.add_argument("--exclude", default="", help="Comma-separated video stems to exclude")
    ap.add_argument("--skip-wf5", action="store_true", help="Only stage + P1 API upload (skip WF5 browser upload)")
    args = ap.parse_args()

    excl = {s.strip() for s in args.exclude.split(",") if s.strip()}
    APPROVED_DIR.mkdir(parents=True, exist_ok=True)

    mp4s = sorted(
        p for p in PENDING_DIR.glob(f"{args.prefix}*.mp4")
        if p.stem not in excl
    )
    if not mp4s:
        print("No matching MP4s found in pending dir!", flush=True)
        return 1

    # 1. Stage to 05_approved_ready with visual_audit_status=PASS
    approved_targets: list[tuple[Path, str]] = []
    for src in mp4s:
        dst = APPROVED_DIR / src.name
        shutil.copy2(src, dst)
        js = src.with_suffix(".json")
        cap = "Bàn chải cọ khe hợp kim 23cm lông cứng chà sạch mọi khe hẹp bếp & nhà tắm #giadung #donnha"
        if js.exists():
            meta = json.loads(js.read_text(encoding="utf-8"))
            meta["visual_audit_status"] = "PASS"
            meta["boss_batch_mandate"] = "P14_SCALE_TO_20"
            dst.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
            if meta.get("title_vi"):
                cap = str(meta["title_vi"])[:95]
        approved_targets.append((dst, cap))
    print(f"=== Staged {len(approved_targets)} visually-audited #14 videos to 05_approved_ready ===", flush=True)

    # 2. Push to B-shop Official P1 Marketing API v1.3 Video Library
    sys.path.insert(0, str(ROOT / "engine"))
    spec = importlib.util.spec_from_file_location("push_ads", str(ROOT / "engine" / "05_push_to_tiktok_ads.py"))
    push_ads = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(push_ads)

    cfg = push_ads.load_ads_config()
    cfg["campaign_id"] = ""  # AUTO_SELECTION GMV Max pulls automatically; never touch budget/ROI
    sku_dir = ROOT / "products" / SKU
    out_dir = sku_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    ledger = push_ads.load_push_ledger(out_dir)

    to_api = [p for p, _ in approved_targets if p.name not in ledger]
    if to_api:
        n_api = push_ads.push_via_api(sku_dir, cfg, to_api, ledger)
        print(f"=== P1 Official API Library uploaded: {n_api}/{len(to_api)} ===", flush=True)
    else:
        print("=== P1 Official API Library: all already uploaded ===", flush=True)

    # 3. Enqueue into config/gmvmax_publish_queue.json (unique caption per video!)
    qp = ROOT / "config" / "gmvmax_publish_queue.json"
    q = json.loads(qp.read_text(encoding="utf-8")) if qp.exists() else {"items": []}
    items = q.get("items") or []
    existing_paths = {str(it.get("path") or "") for it in items}
    added = 0
    for p, cap in approved_targets:
        sp = str(p)
        if sp not in existing_paths:
            items.append({
                "sku": SKU,
                "product_id": B_PID,
                "path": sp,
                "filename": p.name,
                "caption_vi": cap,
                "status": "ready_to_upload",
                "source": "video_factory_v2_p14_scale20",
                "boss_approved": True,
            })
            added += 1
    q["items"] = items
    qp.write_text(json.dumps(q, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"=== WF5 queue enqueued: {added} new items ===", flush=True)

    if args.skip_wf5:
        return 0

    # 4. Run patched WF5 auto creative uploader -> B-shop #14 创意作品 -> GMV Max 1885800720788577
    cmd = [sys.executable, str(ROOT / "workflows" / "wf5_auto_creative_uploader.py"), "--skus", SKU, "--cdp-port", "9222", "--max-per-sku", "20"]
    print("=== Running WF5 creative uploader for B-shop #14 ===", flush=True)
    r = subprocess.run(cmd, cwd=str(ROOT))
    return r.returncode


if __name__ == "__main__":
    raise SystemExit(main())
