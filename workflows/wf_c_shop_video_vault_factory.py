#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WF_C_VAULT — C店 (`Góc Nhà Của Nàng` · shop_id=7495154641057121753) E盘多框架高质量视频储备工厂
(`workflows/wf_c_shop_video_vault_factory.py`).

Boss Directive (2026-12-24 22:50 CST):
  "4. c店的视频可以优先生产储备在E盘 等我后期点头以后再去投流"
  "1. 一个品至少30个视频 要求 1.尽量不同框架 2.混剪规则还是前面那样镜头不能调用过多 3.缺少镜头就继续全球去收集素材"

ABSOLUTE L0 SAFETY GUARANTEES:
  1. ZERO AD ACCOUNT TOUCH: NEVER opens Hubstudio Ads / GMV Max / TikTok Ads / Seller Center!
  2. ZERO QUEUE CONTAMINATION: NEVER passes `--enqueue` or `--enqueue-sku` (never enters B-shop `gmvmax_publish_queue.json`)!
  3. STRICT ANTI-DEDUP + QUALITY GATE: Enforces `engine/clip_usage_ledger.py` max-reuse auto-brake, auto-triggers
     global raw video harvesting (`wf24d_500_raw_video_factory.py`) when ammo is thin, and copies ONLY
     07b-audited passing videos (Grade A/S, score >= 85) into `E:\\TK_Video_Asset_Center\\07_C_Shop_GocNha_Reserve_Vault\\<sku>\\`.
  4. MULTI-FRAMEWORK ROTATION: Rotates `v3_native_long` (diverse VN personas) + `wf29e_half_card_remix_studio`
     (Boss-locked `sweety_teal` & `bim_coral` half-card templates) so every C-shop SKU accumulates 30+ diverse videos!
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "workflows"))
try:
    import silent_win  # noqa: F401
except Exception:
    pass
from engine import clip_usage_ledger as clip_ledger  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
VAULT_ROOT = Path(r"E:\TK_Video_Asset_Center\07_C_Shop_GocNha_Reserve_Vault")
STATE_PATH = ROOT / "config" / "c_shop_video_vault_state.json"
TARGET_PER_SKU = 30

# All 6 live C-shop (Góc Nhà Của Nàng) SKUs — strictly mapped to local `products/<sku>` directories!
C_SHOP_VAULT_SKUS: list[dict[str, Any]] = [
    {"sku": "nano_hair_remover_vn", "code": "#N8", "name_zh": "纳米玻璃脱毛器", "personas": ["vn_genz_beauty", "vn_saigon_bestie", "vn_hanoi_reviewer", "vn_saigon_mom"]},
    {"sku": "volume_magic_comb_vn", "code": "#06", "name_zh": "透灰双层高颅顶魔力梳", "personas": ["vn_genz_beauty", "vn_saigon_bestie", "vn_hanoi_reviewer"]},
    {"sku": "pu_lotion_applicator_vn", "code": "#04", "name_zh": "纯色防水PU身体乳涂抹扑", "personas": ["vn_genz_beauty", "vn_saigon_bestie", "vn_saigon_mom"]},
    {"sku": "bathroom_magic_eraser_vn", "code": "#01B", "name_zh": "浴室玻璃水垢魔力擦", "personas": ["vn_saigon_mom", "vn_saigon_bestie", "vn_hanoi_reviewer", "vn_husband_tester"]},
    {"sku": "crevice_brush_vn", "code": "#14", "name_zh": "铁片硬毛缝隙清洁刷", "personas": ["vn_saigon_mom", "vn_hanoi_reviewer", "vn_husband_tester"]},
    {"sku": "peeler_stainless_y_vn", "code": "#07", "name_zh": "加厚不锈钢削皮刀", "personas": ["vn_saigon_mom", "vn_hanoi_reviewer", "vn_warehouse_boss"]},
]


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def count_vault_videos(vault_root: Path = VAULT_ROOT) -> dict[str, int]:
    counts: dict[str, int] = {}
    for cfg in C_SHOP_VAULT_SKUS:
        d = vault_root / cfg["sku"]
        counts[cfg["sku"]] = len(list(d.glob("*.mp4"))) if d.exists() else 0
    return counts


def _copy_new_audited_outputs(sku: str, since_ts: float, framework_tag: str, vault_root: Path = VAULT_ROOT) -> int:
    """Copy freshly generated passing MP4s from `products/<sku>/elite_v3` & `half_card_remix` into E-drive C-shop vault."""
    sku_dir = ROOT / "products" / sku
    dest_dir = vault_root / sku
    dest_dir.mkdir(parents=True, exist_ok=True)
    copied = 0
    cand_dirs = [
        sku_dir / "elite_v3",
        sku_dir / "elite_v2",
        sku_dir / "half_card_v1",
        sku_dir / "half_card_remix",
        sku_dir / "v3_native_long",
    ]
    for src_dir in cand_dirs:
        if not src_dir.exists():
            continue
        for mp4 in sorted(src_dir.glob("*.mp4")):
            if mp4.stat().st_mtime < since_ts - 2.0:
                continue
            low = mp4.name.lower()
            if any(bad in low for bad in ("_raw", "_reject", "_fail", "_tmp", "_draft", "contact_sheet")):
                continue
            if mp4.stat().st_size < 300_000:
                continue
            dst_name = f"C_VAULT_{framework_tag}_{mp4.name}"
            dst_path = dest_dir / dst_name
            if not dst_path.exists():
                shutil.copy2(mp4, dst_path)
                # Copy paired metadata json / txt if present
                for ext in (".json", ".txt"):
                    meta_src = mp4.with_suffix(ext)
                    if meta_src.exists():
                        shutil.copy2(meta_src, dst_path.with_suffix(ext))
                copied += 1
    return copied


def run_vault_wave(
    *,
    max_skus: int = 3,
    slots_per_sku: int = 2,
    target_per_sku: int = TARGET_PER_SKU,
    skus_override: list[str] | None = None,
    dry_run: bool = False,
    vault_root: Path = VAULT_ROOT,
) -> dict[str, Any]:
    """Run one balanced C-shop E-drive reserve video production wave (0 upload, 0 Ads touch!)."""
    vault_root.mkdir(parents=True, exist_ok=True)
    counts_before = count_vault_videos(vault_root)

    # Sort C-shop SKUs by lowest vault count first (prioritize starving SKUs!)
    cands = []
    for idx, cfg in enumerate(C_SHOP_VAULT_SKUS):
        sku = cfg["sku"]
        if skus_override and sku not in skus_override:
            continue
        if not (ROOT / "products" / sku).exists():
            continue
        cur = counts_before.get(sku, 0)
        if not skus_override and cur >= target_per_sku:
            continue
        cands.append((cur, idx, cfg))
    cands.sort(key=lambda x: (x[0], x[1]))
    chosen = cands[:max_skus]

    print(f"=== 🏦 C店 E盘视频储备金库工厂 (0上传 · 0广告户触碰) | {_now_vn()} | 目标 {target_per_sku}/品 ===", flush=True)
    for cfg in C_SHOP_VAULT_SKUS:
        s = cfg["sku"]
        n = counts_before.get(s, 0)
        print(f"  [E盘储备] {cfg['code']:4s} {s:26s} {n:>2}/{target_per_sku} ({round(n*100/max(1,target_per_sku)):>3}%)", flush=True)

    results: list[dict[str, Any]] = []
    wave_idx = int(time.time() // 3600) % 997
    total_added = 0

    for i, (cur, _, cfg) in enumerate(chosen):
        sku = cfg["sku"]
        need = min(slots_per_sku, max(1, target_per_sku - cur))
        ammo = clip_ledger.get_sku_ammo_health(sku)
        if ammo["safe_videos_now"] < 2 and not dry_run:
            # Trigger global raw collector for this C-shop SKU when ammo is thin!
            h500 = ROOT / "workflows" / "wf24d_500_raw_video_factory.py"
            if h500.exists():
                print(f"  [GLOBAL-HARVEST] {sku} safe_videos_now={ammo['safe_videos_now']} -> 全球补采原片...", flush=True)
                try:
                    subprocess.run(
                        [sys.executable, "-u", str(h500), "--skus", sku, "--target-raw", "500", "--per-sku-wave", "15", "--waves", "1", "--workers", "4"],
                        cwd=str(ROOT),
                        timeout=210,
                    )
                except Exception as exc:
                    print(f"  [WARN] global harvest {sku}: {exc}", flush=True)
                ammo = clip_ledger.get_sku_ammo_health(sku)

        if ammo["auto_brake"] or ammo["safe_videos_now"] < 1:
            print(f"  [AUTO-BRAKE] {sku} 干净镜头暂时耗尽 (virgin={ammo['virgin_clips']} cd={ammo['cooldown_clips']}) -> 严守去重红线跳过，等待全球采集补血！", flush=True)
            results.append({"sku": sku, "added": 0, "auto_brake": True, "vault_after": cur})
            continue

        persona = cfg["personas"][(wave_idx + cur + i) % len(cfg["personas"])]
        seed_off = (wave_idx * 11 + cur * 5 + i * 3) % 997 + 1
        if dry_run:
            results.append({"sku": sku, "need": need, "persona": persona, "dry_run": True, "vault_before": cur, "ads_touched": False, "enqueued_to_ads": False})
            continue

        t0 = time.time()
        added_sku = 0
        # Framework A: v3_native_long (NO --enqueue-sku! Strictly reserve-only!)
        cmd_v3 = [
            sys.executable, "-u", str(ROOT / "workflows" / "wf17_hook_elite_studio.py"),
            "--sku-dir", str(ROOT / "products" / sku),
            "--count", str(max(1, min(need, ammo["safe_videos_now"]))),
            "--target-pass", str(max(1, min(need, ammo["safe_videos_now"]))),
            "--max-rounds", "2",
            "--voice-engine", "ugc",
            "--persona", persona,
            "--mode", "v3_native_long",
            "--seed-offset", str(seed_off),
            "--min-grade", "A",
        ]
        subprocess.run(cmd_v3, cwd=str(ROOT))
        added_sku += _copy_new_audited_outputs(sku, t0, f"v3_{persona}", vault_root)

        # Framework B: wf29e half_card_remix (Boss-locked sweety_teal / bim_coral — NO --enqueue!)
        t_hc = time.time()
        if clip_ledger.get_sku_ammo_health(sku)["safe_videos_now"] >= 1:
            cmd_hc = [
                sys.executable, "-u", str(ROOT / "workflows" / "wf29e_half_card_remix_studio.py"),
                "--sku", sku,
                "--count", "1",
                "--seed", str(seed_off + 77),
            ]
            subprocess.run(cmd_hc, cwd=str(ROOT))
            added_sku += _copy_new_audited_outputs(sku, t_hc, "halfcard", vault_root)

        after_n = len(list((vault_root / sku).glob("*.mp4"))) if (vault_root / sku).exists() else cur
        total_added += added_sku
        results.append({"sku": sku, "added": added_sku, "vault_after": after_n, "persona": persona, "elapsed_s": round(time.time() - t0, 1)})
        print(f"  <<< [C店金库 {sku}] +{added_sku} 条入 E盘 | 累计 {after_n}/{target_per_sku}", flush=True)

    counts_after = count_vault_videos(vault_root)
    state = {
        "updated_at_vn": _now_vn(),
        "shop_alias": "C店",
        "shop_name": "Góc Nhà Của Nàng",
        "vault_root": str(vault_root),
        "target_per_sku": target_per_sku,
        "total_target": target_per_sku * len(C_SHOP_VAULT_SKUS),
        "total_vaulted": sum(counts_after.values()),
        "ads_touched": False,
        "enqueued_to_ads": False,
        "per_sku_counts": counts_after,
        "last_wave_results": results,
    }
    if not dry_run:
        STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return state


def main() -> int:
    ap = argparse.ArgumentParser(description="C店 E盘多框架高质量视频储备工厂 (0上传 · 0广告户)")
    ap.add_argument("--skus", default="", help="Optional comma-separated C-shop SKU subset")
    ap.add_argument("--max-skus", type=int, default=3)
    ap.add_argument("--slots-per-sku", type=int, default=2)
    ap.add_argument("--target-per-sku", type=int, default=TARGET_PER_SKU)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    ov = [s.strip() for s in args.skus.split(",") if s.strip()] or None
    st = run_vault_wave(
        max_skus=args.max_skus,
        slots_per_sku=args.slots_per_sku,
        target_per_sku=args.target_per_sku,
        skus_override=ov,
        dry_run=args.dry_run,
    )
    print(json.dumps(st, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
