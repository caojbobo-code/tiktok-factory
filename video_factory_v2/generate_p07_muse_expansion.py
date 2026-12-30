#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V2 — #07 Stainless Unibody Y-Peeler Zero-Face Muse Shot Bank Expansion (6 New HD Shots).

Strictly anchored 1:1 to text-free `base_01_hero.jpg` (hollow wire-frame stainless loop handle,
rectangular center stainless band, side potato-eye scoop, 5.3cm wide swivel blade, NO plastic handle,
NO brand logo/engraving, ZERO human faces).
Automatically rotates across Boss's 3 configured Muse accounts in `xp无限画布`.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "video_factory_v2"))

from config import FFMPEG, VAULT_ROOT  # noqa: E402
from xp_canvas_muse_driver import XpCanvasClient  # noqa: E402

SKU = "peeler_stainless_y_vn"
REF_HERO = ROOT / "tri_agent_hub" / "shared_files" / "gocnhacuanang_v1" / "gncn_06_stainless_peeler_y" / "raw_base" / "base_01_hero.jpg"
INBOX_DIR = VAULT_ROOT / "01_raw_inbox" / SKU / "muse_xp_v2"
VERIFIED_DIR = VAULT_ROOT / "02_verified_raw" / SKU
SHOTS_DIR = VAULT_ROOT / "03_clean_shots" / SKU
QC_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\9924a821-a521-42d5-9969-3f90b0e9d2c9\muse_p07_qc")

ACC_XIAO = "a14de9a5-f3ef-45b4-a55c-f731fccc18f9"
ACC_1927 = "d4fee2e0-7764-476a-8e53-4127f2e7fda5"
ACC_HUGGA = "6069178a-7a5b-44ec-b95a-87e283b3dd63"

IDENTITY_LOCK = (
    "STRICT 1:1 PRODUCT LOCK: The peeler MUST exactly match @Image1 — brushed silver all-stainless-steel "
    "Y-shaped peeler with a large open HOLLOW wire-frame teardrop loop handle, small rectangular silver band "
    "joining the neck, tiny side potato-eye scoop on one shoulder, and 5.3cm wide floating stainless swivel blade. "
    "ZERO plastic handle, ZERO wooden handle, ZERO engraved brand logos or text on the metal! "
    "HANDS-ONLY FIRST-PERSON POV: NEVER show any human face or head! Realistic Southeast Asian hands in a natural "
    "bright Vietnamese home kitchen on granite or wood counter, shot handheld on smartphone (authentic documentary "
    "texture, zero glossy CGI sheen, zero text, zero subtitles, zero watermarks)."
)

SHOT_SPECS = [
    {
        "tag": "MUSE01_S01",
        "account": ACC_XIAO,
        "name": "P07_MUSE01_削青木瓜丝",
        "seconds": 8,
        "scene": "green_papaya",
        "role": "H",
        "prompt": (
            f"{IDENTITY_LOCK} "
            "Close-up handheld POV smartphone shot of Vietnamese hands holding a fresh whole dark-green papaya "
            "over a stainless steel basin in a bright home kitchen. Using the exact @Image1 hollow-loop stainless "
            "Y-peeler, the hand makes rapid, effortless downward strokes peeling long, wide, crisp paper-thin green "
            "skin ribbons cleanly off the papaya with zero snagging, revealing crisp pale-white papaya flesh underneath."
        ),
    },
    {
        "tag": "MUSE02_S01",
        "account": ACC_XIAO,
        "name": "P07_MUSE02_削青芒果长条",
        "seconds": 8,
        "scene": "green_mango",
        "role": "D",
        "prompt": (
            f"{IDENTITY_LOCK} "
            "Close-up handheld POV shot of realistic Vietnamese hands holding a firm crisp Vietnamese green mango "
            "(xoài xanh) over a clean kitchen cutting board. Gliding the exact @Image1 wide brushed-stainless "
            "hollow-handle Y-peeler smoothly from stem to tip in long continuous strokes, peeling razor-thin dark "
            "green skin curls effortlessly to reveal crisp light-yellow mango flesh without wasting fruit."
        ),
    },
    {
        "tag": "MUSE03_S01",
        "account": ACC_1927,
        "name": "P07_MUSE03_削紫皮红薯",
        "seconds": 8,
        "scene": "sweet_potato",
        "role": "D",
        "prompt": (
            f"{IDENTITY_LOCK} "
            "Close-up handheld POV shot of Vietnamese hands peeling a thick tough-skinned purple-red sweet potato "
            "(khoai lang) over a granite kitchen counter using the exact @Image1 hollow-loop brushed stainless Y-peeler. "
            "Each downward pull effortlessly glides through the tough skin into smooth curling purple ribbons, exposing "
            "bright golden-yellow sweet potato flesh cleanly with zero resistance."
        ),
    },
    {
        "tag": "MUSE04_S01",
        "account": ACC_1927,
        "name": "P07_MUSE04_削黄瓜红苹果薄片",
        "seconds": 8,
        "scene": "cucumber_apple",
        "role": "R",
        "prompt": (
            f"{IDENTITY_LOCK} "
            "Close-up handheld POV kitchen shot: first 4 seconds, hands use the exact @Image1 wide brushed-stainless "
            "hollow-handle Y-peeler to shave long translucent paper-thin ribbons down a fresh crisp green cucumber onto "
            "a white ceramic plate; last 4 seconds, smoothly peeling a shiny red apple in one continuous razor-thin spiral "
            "strip without bruising or digging into the white apple flesh."
        ),
    },
    {
        "tag": "MUSE05_S01",
        "account": ACC_HUGGA,
        "name": "P07_MUSE05_一体不锈钢冲洗特写",
        "seconds": 8,
        "scene": "macro_tap_rinse",
        "role": "K",
        "prompt": (
            f"{IDENTITY_LOCK} "
            "Bright crisp macro POV shot of hands holding the exact @Image1 hollow-loop brushed stainless steel "
            "Y-peeler in clear daylight, slowly rotating it to show the thick solid unibody stainless steel hollow "
            "frame, spotless smooth metal collar (ZERO logo text!), and wide 5.3cm floating swivel blade, then holding "
            "it under a running chrome kitchen sink faucet for 3 seconds as clear water rinses off vegetable peels instantly."
        ),
    },
    {
        "tag": "MUSE06_S01",
        "account": ACC_HUGGA,
        "name": "P07_MUSE06_2把套装挂钩收纳",
        "seconds": 8,
        "scene": "combo2_wallhook",
        "role": "C",
        "prompt": (
            f"{IDENTITY_LOCK} "
            "Bright hands-only Vietnamese kitchen shot (NO human face!). First 4 seconds: two hands place 2 identical "
            "@Image1 hollow-loop brushed stainless steel Y-peelers side by side on a clean granite counter beside fresh "
            "orange carrots on the left and shiny red apples on the right (showing 1 peeler for vegetables, 1 for fruit). "
            "Last 4 seconds: one hand hangs both stainless peelers neatly by their hollow loop handles onto silver hooks "
            "on a tiled kitchen backsplash."
        ),
    },
]


def build_qc_grid(mp4_paths: list[Path], out_jpg: Path) -> None:
    from PIL import Image, ImageDraw

    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_jpg.parent / "_tmp_frames"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    cw, ch = 220, 390
    cols = 4
    rows = len(mp4_paths)
    if rows == 0:
        return
    canvas = Image.new("RGB", (cols * cw + 20, rows * (ch + 36) + 40), (18, 24, 32))
    draw = ImageDraw.Draw(canvas)
    for r, mp4 in enumerate(mp4_paths):
        y0 = 20 + r * (ch + 36)
        draw.text((12, y0), f"{mp4.stem}", fill=(255, 224, 102))
        for c, ts in enumerate([0.8, 3.0, 5.2, 7.0]):
            fp = tmp_dir / f"{mp4.stem}_f{c}.jpg"
            subprocess.run(
                [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(mp4), "-frames:v", "1", "-q:v", "3", str(fp)],
                check=False,
            )
            if fp.exists():
                im = Image.open(fp).convert("RGB").resize((cw - 6, ch - 6))
                canvas.paste(im, (10 + c * cw, y0 + 24))
    canvas.save(out_jpg, quality=88)
    print(f"[QC_GRID] Saved {out_jpg}", flush=True)


def main() -> int:
    cli = XpCanvasClient()
    INBOX_DIR.mkdir(parents=True, exist_ok=True)
    VERIFIED_DIR.mkdir(parents=True, exist_ok=True)
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)

    print("=== Uploading 1:1 Text-Free #07 Peeler Ref to xpCanvas ===", flush=True)
    hero_asset = cli.upload_file(REF_HERO, "p07_peeler_1to1_clean.jpg")
    print(f"  hero={hero_asset['id'][:12]}", flush=True)

    todo_specs = [sp for sp in SHOT_SPECS if not (SHOTS_DIR / f"{sp['tag']}.mp4").exists()]
    if not todo_specs:
        print("=== ALL 6 P07 MUSE01..06 SHOTS ALREADY ON DISK! ===", flush=True)
        return 0

    canvas_shots = [
        {
            "name": sp["name"],
            "prompt": sp["prompt"],
            "seconds": sp["seconds"],
            "ratio": "9:16",
            "video_asset": None,
            "image_assets": [("削皮刀1比1无字实拍图", hero_asset["id"])],
        }
        for sp in todo_specs
    ]
    proj = cli.create_storyboard_project("#07_不锈钢Y字削皮刀_零塑料脸6镜扩充库", canvas_shots)
    created = proj["shots"]
    print(f"=== Created xpCanvas project id={proj['project']['id']} ({len(created)} shots) ===", flush=True)

    by_acc: dict[str, list[tuple[dict, dict]]] = {}
    for sp, cs in zip(todo_specs, created):
        by_acc.setdefault(sp["account"], []).append((sp, cs))
    waves = [(aid, by_acc[aid]) for aid in [ACC_XIAO, ACC_1927, ACC_HUGGA] if aid in by_acc]

    summary = []
    try:
        for w_idx, (acc_id, pairs) in enumerate(waves, 1):
            print(f"\n>>> WAVE {w_idx}/{len(waves)} | Target Account={acc_id[:8]} | Shots={[p[0]['tag'] for p in pairs]} <<<", flush=True)
            sub = cli.submit_batch([cs for _, cs in pairs], prefer_id=acc_id)
            jids = sub["ids"]
            res = cli.wait_for_jobs(jids, timeout_s=1500, poll_interval_s=8.0, auto_failover=True)
            exported = cli.copy_job_assets_to_dir(res, INBOX_DIR)
            exp_by_jid = {e["job_id"]: e for e in exported}
            for jid, (sp, _) in zip(jids, pairs):
                e = exp_by_jid.get(jid)
                if not e:
                    print(f"  [WARN] {sp['tag']} missing asset (state={res.get(jid, {}).get('state')})", flush=True)
                    continue
                raw_dst = VERIFIED_DIR / f"{sp['tag']}_xpMuse.mp4"
                shutil.copy2(Path(e["path"]), raw_dst)
                clean_dst = SHOTS_DIR / f"{sp['tag']}.mp4"
                subprocess.run(
                    [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(raw_dst), "-an", "-c:v", "copy", "-movflags", "+faststart", str(clean_dst)],
                    check=True,
                )
                summary.append({**sp, "clean_mp4": str(clean_dst)})
                print(f"  [SAVED ✅] {sp['tag']} -> {clean_dst} ({clean_dst.stat().st_size/1024/1024:.2f}MB)", flush=True)
    finally:
        cli.cleanup()

    all_new = sorted(SHOTS_DIR / f"{sp['tag']}.mp4" for sp in SHOT_SPECS if (SHOTS_DIR / f"{sp['tag']}.mp4").exists())
    if all_new:
        build_qc_grid(all_new, QC_DIR / "muse_p07_6shots_qc.jpg")
    print(f"\n=== P07 EXPANSION COMPLETE: {len(all_new)}/6 new zero-face shots ready ===", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
