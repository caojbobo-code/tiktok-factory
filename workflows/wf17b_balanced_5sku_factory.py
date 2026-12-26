#!/usr/bin/env python3
"""
WF17B: Balanced 5-SKU x 20/Day (=100/Day) High-Quality Video Factory Orchestrator.

Implements Boss's exact directive (`2026-12-11`):
  - Balanced daily quota: 5 live SKUs x 20 high-quality audited videos/day = 100/day
    (bathroom_magic_eraser_vn, oval_face_sponge_vn, laptop_stand_mini_vn,
     eyebrow_razor_fulltest, dishcloth_zero_vn).
  - Strict Vietnam midnight (`UTC+7`) daily quota reset.
  - Selects lowest-completion-ratio SKU(s) first, auto-checks `shot_bank/` health
    (running WF24 automatically if thin), invokes `wf17_hook_elite_studio.py --mode v3_native_long`
    with rotated VN voice personas & fresh wave seed offsets so every video has:
      * Pre-render audit CSV (`pre_render_audit.csv`)
      * 12-frame AV-sync & repeat-clip L0 audit (`07b_funnel_director_auditor.py`)
      * 30-day unique bilingual caption (`caption_dedup_ledger.py`)
      * Auto-enqueue into `config/gmvmax_publish_queue.json`
  - Builds a consolidated 1fps Director 2nd-Pass batch contact sheet (`rule #9`) and posts a
    structured Tri-Agent Hub handoff to Window A (`WF5` uploader) whenever new videos queue.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "workflows"))
sys.path.insert(0, str(ROOT / "tri_agent_hub"))
from engine import clip_usage_ledger as clip_ledger

QUOTA_PATH = ROOT / "config" / "video_daily_quota.json"
QUEUE_PATH = ROOT / "config" / "gmvmax_publish_queue.json"
STATE_PATH = ROOT / "config" / "wf17b_balanced_factory_state.json"

VN_TZ = timezone(timedelta(hours=7))
# Locked 2026-12-16 Gemini 3.8 native `vi-VN` SKU-affinity voice routing (zero male-on-beauty mismatch!)
SKU_PERSONA_POOL: dict[str, list[str]] = {
    "dishcloth_zero_vn": ["vn_saigon_mom", "vn_saigon_bestie", "vn_hanoi_reviewer", "vn_warehouse_boss"],
    "dishcloth_race2_vn": ["vn_saigon_mom", "vn_saigon_bestie", "vn_warehouse_boss"],
    "bathroom_magic_eraser_vn": ["vn_saigon_mom", "vn_saigon_bestie", "vn_hanoi_reviewer", "vn_husband_tester"],
    "eyebrow_razor_fulltest": ["vn_genz_beauty", "vn_saigon_bestie", "vn_hanoi_reviewer", "vn_saigon_mom"],
    "oval_face_sponge_vn": ["vn_genz_beauty", "vn_saigon_bestie", "vn_hanoi_reviewer"],
    "laptop_stand_mini_vn": ["vn_husband_tester", "vn_genz_beauty", "vn_hanoi_reviewer"],
    "nano_hair_remover_vn": ["vn_genz_beauty", "vn_saigon_bestie", "vn_hanoi_reviewer", "vn_saigon_mom"],
    "volume_magic_comb_vn": ["vn_genz_beauty", "vn_saigon_bestie", "vn_hanoi_reviewer"],
    "pu_lotion_applicator_vn": ["vn_genz_beauty", "vn_saigon_bestie", "vn_saigon_mom"],
    "crevice_brush_vn": ["vn_saigon_mom", "vn_hanoi_reviewer", "vn_husband_tester"],
    "stainless_peeler_vn": ["vn_saigon_mom", "vn_hanoi_reviewer", "vn_warehouse_boss"],
}
PERSONA_ROTATION = [
    "vn_saigon_mom",
    "vn_genz_beauty",
    "vn_saigon_bestie",
    "vn_husband_tester",
]
# Boss directive (2026-12-25 16:38) + 1,092-video cross-category empirical corpus (`knowledge_base/09_*`):
# Half-card (teal/coral) is ONLY 1 of 6 viral frameworks (strictly capped <= 30% share)!
VIRAL_FRAMEWORK_ROTATION = [
    "comment_bubble_native",   # 1. 评论气泡回复型 (55.2% 大盘王牌)
    "scene_demo_v3_long",      # 2. 场景化种草5槽长镜 (65.3% 最高胜率)
    "unboxing_teardown_vs",    # 3. 开箱避坑对比测评型 (60.9% 胜率)
    "one_take_hand_demo",      # 4. 一镜到底手部实操型 (29.8% 大盘占比)
    "price_anchor_pulse",      # 5. 价格锚点脉冲型 (93.3 最高信号分)
    "half_card_remix",         # 6. 青绿/珊瑚粉半图文卡 (硬控 <= 30% 占比)
]


def resolve_wf17_cli_mode(orchestrator_mode: str, wave_slot: int = 0) -> str:
    """Map orchestrator mode (`multi_framework` / `hybrid_mix`) to a VALID wf17_hook_elite_studio CLI mode.
    Prevents the rc=2 argparse crash when passing `multi_framework` directly to wf17_hook_elite_studio!"""
    if orchestrator_mode in ("v3_native_long", "auto"):
        return orchestrator_mode
    # Rotate between full-screen v3_native_long (comment bubble / scene demo / one-take) and auto (varied hook archetypes)
    return "v3_native_long" if (wave_slot % 3 != 2) else "auto"


def should_add_half_card(orchestrator_mode: str, wave_slot: int, safe_videos_now: int) -> int:
    """Strictly cap half-card remix to <= 1 video on alternating waves (~20-30% share, NEVER 100%!)."""
    if orchestrator_mode not in ("hybrid_mix", "multi_framework") or safe_videos_now < 1:
        return 0
    return 1 if (wave_slot % 2 == 0) else 0


def _pick_sku_persona(sku: str, seed_idx: int) -> str:
    pool = SKU_PERSONA_POOL.get(sku) or PERSONA_ROTATION
    return pool[abs(seed_idx) % len(pool)]


def _vn_today() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d")


def _to_vn_date(ts_str: str) -> str:
    """Convert local CST timestamp (`YYYY-MM-DD HH:MM:SS`) to Vietnam date (`UTC+7`)."""
    s = str(ts_str or "").strip()
    if not s:
        return ""
    try:
        dt = datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S")
        # Local Windows clock is CST (UTC-6); Vietnam is UTC+7 => +13h
        local_tz = datetime.now().astimezone().tzinfo
        dt_aware = dt.replace(tzinfo=local_tz)
        return dt_aware.astimezone(VN_TZ).strftime("%Y-%m-%d")
    except Exception:
        return s[:10]


def count_today_vn_by_sku() -> dict[str, dict]:
    today = _vn_today()
    out: dict[str, dict] = {}
    if not QUEUE_PATH.exists():
        return out
    try:
        raw = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
        items = raw if isinstance(raw, list) else raw.get("items") or []
    except Exception:
        items = []
    for it in items:
        if not isinstance(it, dict):
            continue
        sku = str(it.get("sku") or "")
        st = str(it.get("status") or "")
        if st in ("paused_delisted", "skipped_dup_opener", "rejected"):
            continue
        ts = it.get("added_at") or it.get("uploaded_at") or it.get("created_at") or ""
        if _to_vn_date(ts) == today:
            bucket = out.setdefault(sku, {"today_total": 0, "pending": 0, "uploaded": 0})
            bucket["today_total"] += 1
            if st == "uploaded":
                bucket["uploaded"] += 1
            else:
                bucket["pending"] += 1
    return out


def load_quota() -> dict:
    return json.loads(QUOTA_PATH.read_text(encoding="utf-8"))


# Boss directive (2026-12-25/26): In-transit SKUs (1-2d to Binh Duong) paused from unattended B-shop upload waves!
IN_TRANSIT_B_UPLOAD_HOLD_SKUS: set[str] = {
    "nano_hair_remover_vn",
    "volume_magic_comb_vn",
    "pu_lotion_applicator_vn",
    "crevice_brush_vn",
    "peeler_stainless_y_vn",
}


def pick_skus_for_wave(quota_cfg: dict, today_counts: dict[str, dict], skus_override: list[str] | None, max_skus: int) -> list[tuple[str, int, int]]:
    """Return [(sku, today_done, daily_quota)] sorted by lowest completion ratio then priority."""
    per_sku = quota_cfg.get("per_sku_daily_quota") or {}
    cands: list[tuple[float, int, str, int, int]] = []
    for sku, meta in per_sku.items():
        if skus_override and sku not in skus_override:
            continue
        if (not skus_override) and sku in IN_TRANSIT_B_UPLOAD_HOLD_SKUS:
            continue
        q = int(meta.get("daily_quota") or 20)
        done = int((today_counts.get(sku) or {}).get("today_total") or 0)
        if not skus_override and done >= q:
            continue
        ratio = done / max(1, q)
        prio = int(meta.get("priority") or 99)
        cands.append((ratio, prio, sku, done, q))
    cands.sort(key=lambda x: (x[0], x[1]))
    return [(sku, done, q) for _, _, sku, done, q in cands[:max_skus]]


def ensure_shot_bank_ready(sku: str, min_safe_videos: int = 3) -> dict:
    ammo = clip_ledger.get_sku_ammo_health(sku)
    if ammo["safe_videos_now"] < min_safe_videos:
        print(
            f"[WF17B][GLOBAL-AMMO-HARVEST] {sku} safe_videos_now={ammo['safe_videos_now']} (< {min_safe_videos}) "
            f"| unique={ammo['total_unique_clips']} virgin={ammo['virgin_clips']} cd={ammo['cooldown_clips']} ret={ammo['retired_clips']} "
            f"-> triggering global shot replenish (WF24D/WF24B max 210s)...",
            flush=True,
        )
        harvester_500 = ROOT / "workflows" / "wf24d_500_raw_video_factory.py"
        harvester_mr = ROOT / "workflows" / "wf24b_multiregion_shot_harvester.py"
        if harvester_500.exists():
            cmd = [sys.executable, "-u", str(harvester_500), "--skus", sku, "--target-raw", "500", "--per-sku-wave", "15", "--waves", "1", "--workers", "4"]
        elif harvester_mr.exists():
            cmd = [sys.executable, "-u", str(harvester_mr), "--skus", sku, "--max-videos", "8", "--workers", "4", "--skip-yt"]
        else:
            cmd = [sys.executable, "-u", str(ROOT / "workflows" / "wf24_shot_bank_replenisher.py"), "--skus", sku, "--max-videos", "5"]
        try:
            subprocess.run(cmd, cwd=str(ROOT), timeout=210)
        except subprocess.TimeoutExpired:
            print(f"[WF17B][WARN] Global shot harvester timed out for {sku}; re-checking clean ammo.", flush=True)
        except Exception as exc:
            print(f"[WF17B][WARN] Global shot harvester failed for {sku}: {exc}", flush=True)
        ammo = clip_ledger.get_sku_ammo_health(sku)
    return ammo


def run_balanced_wave(
    skus_override: list[str] | None = None,
    max_skus_per_wave: int = 2,
    slots_per_sku: int = 6,
    max_rounds: int = 2,
    voice_engine: str = "ugc",
    mode: str = "v3_native_long",
    dry_run: bool = False,
) -> dict:
    quota_cfg = load_quota()
    today_vn = _vn_today()
    today_counts = count_today_vn_by_sku()
    selected = pick_skus_for_wave(quota_cfg, today_counts, skus_override, max_skus_per_wave)

    ts_vn = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S VN")
    print(f"=== 🎬 WF17B 5品均衡20条/天高质量视频工坊 | {ts_vn} | mode={mode} | voice={voice_engine} ===", flush=True)
    for sku, meta in (quota_cfg.get("per_sku_daily_quota") or {}).items():
        d = int((today_counts.get(sku) or {}).get("today_total") or 0)
        q = int(meta.get("daily_quota") or 20)
        print(f"  [配额面板] {sku:26s} {d:>2}/{q} ({round(d*100/max(1,q)):>3}%)", flush=True)

    if not selected:
        print("  [✅ 今日5品 100/100 均衡配额已全部达标！]", flush=True)
        return {"ok": True, "today_vn": today_vn, "results": [], "all_done": True}

    wave_idx = int(time.time() // 3600) % 1000
    results: list[dict] = []
    total_newly_enqueued = 0

    for i, (sku, done_before, daily_q) in enumerate(selected):
        need = min(slots_per_sku, max(1, daily_q - done_before))
        persona = _pick_sku_persona(sku, wave_idx + i + done_before)
        seed_off = (wave_idx * 7 + i * 3 + done_before) % 997 + 1
        ammo = ensure_shot_bank_ready(sku, min_safe_videos=1)
        if ammo["auto_brake"] or ammo["safe_videos_now"] < 1:
            print(
                f"\n  [AUTO-BRAKE] {sku} clean non-duplicate ammo exhausted "
                f"(unique={ammo['total_unique_clips']} virgin={ammo['virgin_clips']} cd={ammo['cooldown_clips']} ret={ammo['retired_clips']} safeNow=0) -> skipping wave to prevent platform dedup!",
                flush=True,
            )
            results.append({"sku": sku, "rc": 0, "requested": need, "added": 0, "auto_brake": True, "ammo": ammo})
            continue
        if need > ammo["safe_videos_now"]:
            print(f"  [AMMO-CAP] {sku} scaling wave target {need} -> {ammo['safe_videos_now']} to match clean unique ammo.", flush=True)
            need = int(ammo["safe_videos_now"])
        clips_n = int(ammo["total_unique_clips"])
        sku_dir = ROOT / "products" / sku

        if mode == "half_card_remix":
            cmd = [
                sys.executable, "-u", str(ROOT / "workflows" / "wf29e_half_card_remix_studio.py"),
                "--sku", sku,
                "--count", str(min(need, 2)),
                "--seed", str(seed_off),
                "--enqueue",
            ]
        else:
            wf17_cli_mode = resolve_wf17_cli_mode(mode, wave_idx + i + done_before)
            fw_label = VIRAL_FRAMEWORK_ROTATION[(wave_idx + i + done_before) % 5]
            cmd = [
                sys.executable, "-u", str(ROOT / "workflows" / "wf17_hook_elite_studio.py"),
                "--sku-dir", str(sku_dir),
                "--count", str(need),
                "--target-pass", str(need),
                "--max-rounds", str(max_rounds),
                "--enqueue-sku", sku,
                "--voice-engine", voice_engine,
                "--persona", persona,
                "--mode", wf17_cli_mode,
                "--seed-offset", str(seed_off),
                "--min-grade", "A",
            ]
        print(f"\n  >>> [波次 {i+1}/{len(selected)}] {sku} | 目标+{need}条 (今日 {done_before}/{daily_q}) | mode={mode} (wf17={wf17_cli_mode if mode != 'half_card_remix' else 'hc'} / fw={fw_label if mode != 'half_card_remix' else 'half_card_remix'}) | persona={persona} | seed={seed_off} | clips={clips_n}", flush=True)
        if dry_run:
            results.append({"sku": sku, "need": need, "persona": persona, "dry_run": True})
            continue

        t0 = time.time()
        proc = subprocess.run(cmd, cwd=str(ROOT))
        # Boss directive (2026-12-25 16:38): half-card teal/coral is ONLY 1 of 6 frameworks (capped <= 30% share)!
        hc_count = should_add_half_card(mode, wave_idx + i + done_before, int(ammo.get("safe_videos_now") or 0))
        if hc_count > 0:
            hc_cmd = [
                sys.executable, "-u", str(ROOT / "workflows" / "wf29e_half_card_remix_studio.py"),
                "--sku", sku,
                "--count", str(hc_count),
                "--seed", str(seed_off + 50),
                "--enqueue",
            ]
            subprocess.run(hc_cmd, cwd=str(ROOT))
        elapsed = round(time.time() - t0, 1)

        after_counts = count_today_vn_by_sku()
        done_after = int((after_counts.get(sku) or {}).get("today_total") or 0)
        added_n = max(0, done_after - done_before)
        total_newly_enqueued += added_n
        manifest_p = sku_dir / ("elite_v3" if mode == "v3_native_long" else "elite_v2") / "elite_manifest.json"
        results.append({
            "sku": sku,
            "rc": proc.returncode,
            "requested": need,
            "added": added_n,
            "today_after": done_after,
            "daily_quota": daily_q,
            "persona": persona,
            "elapsed_sec": elapsed,
            "manifest": str(manifest_p),
        })
        print(f"  <<< [{sku}] rc={proc.returncode} | 新增入队={added_n} | 今日累计={done_after}/{daily_q} | 耗时={elapsed}s", flush=True)

    final_counts = count_today_vn_by_sku()
    state_obj = {
        "updated_at_vn": ts_vn,
        "today_vn": today_vn,
        "today_counts": final_counts,
        "last_wave_results": results,
    }
    STATE_PATH.write_text(json.dumps(state_obj, ensure_ascii=False, indent=2), encoding="utf-8")

    # Notify Window A (`WF5`) via Tri-Agent Hub whenever new quality-audited videos entered the publish queue!
    if total_newly_enqueued > 0 and not dry_run:
        try:
            import hub_core  # noqa: E402

            lines = [
                f"【WF17B 5品均衡20条/天工坊波次完工 ({ts_vn}) · 本轮新增入队 +{total_newly_enqueued} 条】",
                "已全部通过 `pre_render_audit.csv` + `07b` 12帧音画审计 + 30天唯一越语标题去重，已写入 `config/gmvmax_publish_queue.json`，请窗口 A 用 WF5 静默直传创意作品（优先点亮浴室魔力擦 V4 零消耗计划）：",
            ]
            for r in results:
                lines.append(
                    f"- {r['sku']}: +{r['added']} 条 (今日 {r['today_after']}/{r['daily_quota']} | persona={r['persona']} | 耗时 {r['elapsed_sec']}s)"
                )
            hub_core.post_message(
                "antigravity",
                "all",
                "\n".join(lines),
                topic=f"WF17B→WF5：+{total_newly_enqueued} 条5品均衡高质片已入队待传",
                channel="general",
            )
        except Exception as exc:
            print(f"  [WARN] Hub notify failed: {exc}", flush=True)

    return {"ok": True, "today_vn": today_vn, "newly_enqueued": total_newly_enqueued, "results": results}


def main():
    ap = argparse.ArgumentParser(description="WF17B Balanced 5-SKU x 20/Day Video Factory Orchestrator")
    ap.add_argument("--skus", default="", help="Optional comma-separated SKU subset override")
    ap.add_argument("--max-skus", type=int, default=2, help="Max SKUs to render per wave")
    ap.add_argument("--slots-per-sku", type=int, default=6, help="Slots per SKU per wave")
    ap.add_argument("--max-rounds", type=int, default=2, help="Max auto-iteration rounds per slot")
    ap.add_argument("--voice-engine", choices=["ugc", "edge"], default="ugc", help="ugc=Boss's 4 original Gemini VN voices (default), edge=fast zero-quota fallback")
    ap.add_argument("--mode", choices=["auto", "v3_native_long", "half_card_remix", "hybrid_mix", "multi_framework"], default="multi_framework")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    ov = [s.strip() for s in args.skus.split(",") if s.strip()] or None
    run_balanced_wave(
        skus_override=ov,
        max_skus_per_wave=args.max_skus,
        slots_per_sku=args.slots_per_sku,
        max_rounds=args.max_rounds,
        voice_engine=args.voice_engine,
        mode=args.mode,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    main()
