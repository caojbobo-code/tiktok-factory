#!/usr/bin/env python3
"""
WF24D: 8-SKU x 500 Clean Raw Video Round-Robin Continuous Factory (`E:\TK_Video_Asset_Center\`).

Implements Boss's directive (2026-12-22):
  "继续采集原片 尽量都做到每个品 500个视频"

Architecture:
  - Resumable, lock-protected, zero-token cron-friendly factory wired into WF0 Video-Only mode.
  - Sorts all 8 Hero SKUs by lowest `raw_videos / 500` completion ratio first so thinnest SKUs
    catch up immediately while all 8 SKUs march steadily to `500 / 500` clean archived raw MP4s.
  - Strictly enforces RTX 4080 VLM product-match + zero-heavy-text/watermark screening + SHA-256
    clip deduplication (`wf24b_multiregion_shot_harvester.py`).
  - Persists live progress dashboard in `config/wf24d_500_raw_progress.json` and refreshes
    `E:\TK_Video_Asset_Center\02_Product_Shot_Libraries\全品镜头库分类总台账_latest.xlsx`.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "workflows"))
sys.path.insert(0, str(ROOT / "engine"))
try:
    import silent_win  # noqa: F401
except Exception:
    pass

import wf24b_multiregion_shot_harvester as wf24b
import wf24c_meta_adlib_harvester as wf24c

VN_TZ = timezone(timedelta(hours=7))
PROGRESS_PATH = ROOT / "config" / "wf24d_500_raw_progress.json"
LOCK_PATH = ROOT / "config" / "wf24d_500_raw_factory.lock"

ALL_8_HERO_SKUS: list[str] = [
    "volume_magic_comb_vn",
    "pu_lotion_applicator_vn",
    "eyebrow_razor_fulltest",
    "nano_hair_remover_vn",
    "bathroom_magic_eraser_vn",
    "laptop_stand_mini_vn",
    "dishcloth_zero_vn",
    "oval_face_sponge_vn",
    "crevice_brush_vn",
    "peeler_stainless_y_vn",
]


def _count_raw_and_clips(sku: str) -> tuple[int, int]:
    _, raw_dir, bank_dir = wf24b._e_sku_paths(sku)
    raw_n = len(list(raw_dir.glob("*.mp4")))
    clip_n = sum(len(list((bank_dir / sl).glob("*.mp4"))) for sl in wf24b.SLOTS)
    return raw_n, clip_n


def _write_progress(target_raw: int, last_wave: list[dict]) -> dict:
    rows = []
    tot_raw = 0
    tot_clips = 0
    done_skus = 0
    for sku in ALL_8_HERO_SKUS:
        rn, cn = _count_raw_and_clips(sku)
        tot_raw += rn
        tot_clips += cn
        if rn >= target_raw:
            done_skus += 1
        rows.append({
            "sku": sku,
            "name_zh": (wf24b.MULTIREGION_PROFILES.get(sku) or {}).get("name_zh", sku),
            "raw_videos": rn,
            "target_raw": target_raw,
            "pct": round(min(100.0, rn * 100.0 / max(1, target_raw)), 1),
            "total_clips": cn,
        })
    obj = {
        "updated_at_vn": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S VN"),
        "target_raw_per_sku": target_raw,
        "skus_reached_target": f"{done_skus}/{len(ALL_8_HERO_SKUS)}",
        "total_raw_videos": tot_raw,
        "total_target_raw": target_raw * len(ALL_8_HERO_SKUS),
        "total_clips": tot_clips,
        "skus": rows,
        "last_wave": last_wave,
    }
    PROGRESS_PATH.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return obj


def run_factory(
    target_raw: int = 500,
    per_sku_wave: int = 15,
    max_skus_per_wave: int = 4,
    waves: int = 1,
    workers: int = 4,
    skus_override: list[str] | None = None,
    run_discovery_first: bool = False,
) -> dict:
    # Single-instance Windows file lock so overlapping crons never contend on 4080
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    lock_fh = LOCK_PATH.open("a+b")
    locked = False
    try:
        if os.name == "nt":
            import msvcrt
            try:
                lock_fh.seek(0)
                msvcrt.locking(lock_fh.fileno(), msvcrt.LK_NBLCK, 1)
                locked = True
            except OSError:
                print("[WF24D] Another WF24D 500-raw-video worker is already running; skipping overlap.", flush=True)
                return {"ok": True, "skipped_locked": True}

        if run_discovery_first:
            print("[WF24D] Running Stage 0: Store-A Top-2800 sort + Deep Multi-Country Discovery...", flush=True)
            wf24c.sort_and_cap_store_a_seeds(max_per_sku=2800)
            disc_skus = [s for s in (skus_override or ALL_8_HERO_SKUS) if s in wf24c.DEFAULT_BING_QUERIES]
            if disc_skus:
                wf24c.discover_exact_videos(disc_skus, video_scrolls=6, meta_scrolls=8)

        all_results: list[dict] = []
        target_pool = skus_override or ALL_8_HERO_SKUS
        deferred_skus: set[str] = set()
        zero_streak: dict[str, int] = {}

        for w_idx in range(1, max(1, waves) + 1):
            ranked = []
            for sku in target_pool:
                if sku in deferred_skus:
                    continue
                rn, cn = _count_raw_and_clips(sku)
                if rn >= target_raw:
                    continue
                ranked.append((rn / max(1, target_raw), rn, sku, cn))
            if not ranked and deferred_skus:
                # Re-discover deferred SKUs once before retrying
                redisc = [s for s in sorted(deferred_skus) if s in wf24c.DEFAULT_BING_QUERIES]
                if redisc:
                    print(f"[WF24D] Triggering fresh WF24C deep discovery for deferred SKUs: {redisc}", flush=True)
                    wf24c.discover_exact_videos(redisc, video_scrolls=8, meta_scrolls=10)
                    deferred_skus.clear()
                    zero_streak.clear()
                    for sku in target_pool:
                        rn, cn = _count_raw_and_clips(sku)
                        if rn < target_raw:
                            ranked.append((rn / max(1, target_raw), rn, sku, cn))
            ranked.sort()
            if not ranked:
                print(f"[WF24D] ALL {len(target_pool)} SKUs reached target {target_raw} clean raw videos (or exhausted pools)!", flush=True)
                break

            pick = ranked[:max_skus_per_wave]
            print(f"\n=== [WF24D WAVE {w_idx}/{waves}] Target={target_raw} raw/SKU | Picked={[x[2] for x in pick]} ===", flush=True)
            for _, rn, sku, cn in pick:
                print(f"  [STATUS] {sku:26s} raw={rn:3d}/{target_raw} ({rn*100/target_raw:4.1f}%) | clips={cn}", flush=True)

            wave_res: list[dict] = []
            h_rules = wf24b.load_harvest_rules()
            use_skip_yt = not bool(h_rules.get("enable_youtube", True))
            use_skip_bili = not bool(h_rules.get("enable_bilibili", True))
            for _, rn, sku, _ in pick:
                need_now = min(per_sku_wave, max(1, target_raw - rn))
                res = wf24b.harvest_sku(
                    sku,
                    max_new_videos=need_now,
                    target_clips=9999,
                    workers=workers,
                    skip_yt=use_skip_yt,
                    target_raw_videos=target_raw,
                    skip_bili=use_skip_bili,
                    max_attempts=120,
                    v2_inbox=True,
                )
                kept_now = int(res.get("videos_kept_this_run") or 0)
                if kept_now == 0:
                    zero_streak[sku] = zero_streak.get(sku, 0) + 1
                else:
                    zero_streak[sku] = 0
                if (kept_now == 0 and int(res.get("fresh_pool_size") or 0) < 20) or zero_streak.get(sku, 0) >= 2:
                    deferred_skus.add(sku)
                    print(f"  [DEFER] {sku} hit 0-keep streak ({zero_streak.get(sku, 0)}); deferring so high-yield SKUs sprint to 500.", flush=True)
                wave_res.append(res)
                all_results.append(res)
                _write_progress(target_raw, wave_res)
                wf24b._export_master_catalog()

        final_prog = _write_progress(target_raw, all_results[-max_skus_per_wave:])
        wf24b._export_master_catalog()
        print("\n=== [WF24D SUMMARY] ===", flush=True)
        for row in final_prog["skus"]:
            print(f"  {row['sku']:26s} | raw={row['raw_videos']:3d}/{row['target_raw']} ({row['pct']:5.1f}%) | clips={row['total_clips']:4d}", flush=True)
        return final_prog
    finally:
        if locked and os.name == "nt":
            import msvcrt
            try:
                lock_fh.seek(0)
                msvcrt.locking(lock_fh.fileno(), msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
        lock_fh.close()


def main() -> int:
    ap = argparse.ArgumentParser(description="WF24D 8-SKU x 500 Clean Raw Video Continuous Factory")
    ap.add_argument("--skus", default="", help="Optional comma-separated SKU subset")
    ap.add_argument("--target-raw", type=int, default=500, help="Target clean raw videos per SKU (default 500)")
    ap.add_argument("--per-sku-wave", type=int, default=15, help="Max new raw videos kept per SKU per wave")
    ap.add_argument("--max-skus", type=int, default=4, help="SKUs processed per wave (thinnest first)")
    ap.add_argument("--waves", type=int, default=1, help="Number of round-robin waves to run")
    ap.add_argument("--workers", type=int, default=4, help="Parallel download + 4080 VLM workers")
    ap.add_argument("--discover-first", action="store_true", help="Run Store-A Top-1200 sort + WF24C deep discovery first")
    args = ap.parse_args()
    ov = [s.strip() for s in args.skus.split(",") if s.strip()] or None
    run_factory(
        target_raw=args.target_raw,
        per_sku_wave=args.per_sku_wave,
        max_skus_per_wave=args.max_skus,
        waves=args.waves,
        workers=args.workers,
        skus_override=ov,
        run_discovery_first=args.discover_first,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
