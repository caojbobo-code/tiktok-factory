#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V2 — #14 Crevice Brush Zero-Face Muse Shot Bank Expansion (8 New Photorealistic Shots).

Generates 8 brand-new, 100% zero-face, 1:1 product-locked HD cleaning shots (`MUSE05`..`MUSE12`)
by automatically rotating across Boss's 3 configured Muse accounts in `xp无限画布`
(`huggabooimu` -> `1927039256` -> `xiaochuang`), with direct-URL anti-hang connect & auto-failover.

After generation:
  - Copies raw HD MP4s into `E:\TK_Video_Factory_V2\02_verified_raw\crevice_brush_vn\`
  - Strips audio (`-an`) into `E:\TK_Video_Factory_V2\03_clean_shots\crevice_brush_vn\MUSE05_S01.mp4..MUSE12_S01.mp4`
  - Builds a multi-frame visual QC grid so Chief Agent can inspect every clip before batch rendering.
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

SKU = "crevice_brush_vn"
REF_HERO = VAULT_ROOT / "00_sku_truth" / SKU / "ref.jpg"
RAW_BASE = ROOT / "tri_agent_hub" / "shared_files" / "gocnhacuanang_v1" / "gncn_05_crevice_brush_black" / "raw_base"
REF_BUNDLE = RAW_BASE / "base_04_bundle10.jpg"
if not REF_BUNDLE.exists():
    REF_BUNDLE = REF_HERO

INBOX_DIR = VAULT_ROOT / "01_raw_inbox" / SKU / "muse_xp_v2"
VERIFIED_DIR = VAULT_ROOT / "02_verified_raw" / SKU
SHOTS_DIR = VAULT_ROOT / "03_clean_shots" / SKU
QC_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\9924a821-a521-42d5-9969-3f90b0e9d2c9\muse_v2_qc")

# 3 configured Muse accounts in xpCanvas (distributed 3 + 3 + 2 to balance quota + test rotation)
ACC_HUGGA = "6069178a-7a5b-44ec-b95a-87e283b3dd63"
ACC_1927 = "d4fee2e0-7764-476a-8e53-4127f2e7fda5"
ACC_XIAO = "a14de9a5-f3ef-45b4-a55c-f731fccc18f9"

IDENTITY_LOCK = (
    "STRICT 1:1 PRODUCT LOCK: The brush MUST exactly match @Image1 — 23cm slim flat black curved plastic handle "
    "with hanging hole at the end, thin brushed silver alloy metal clamp bar holding one narrow flat row of stiff "
    "jet-black bristles. NO wide sponge, NO electric motor, NO blue/pink/wooden brush. "
    "HANDS-ONLY FIRST-PERSON POV: NEVER show any human face or head! Only realistic Southeast Asian hands in natural "
    "bright Vietnamese apartment daylight, shot handheld on smartphone (authentic real-life documentary texture, zero "
    "glossy CGI sheen, zero text, zero subtitles, zero logos, zero watermarks)."
)

SHOT_SPECS = [
    # Wave 1 — huggabooimu (3 shots)
    {
        "tag": "MUSE05_S01",
        "account": ACC_HUGGA,
        "name": "MUSE05_灶台油污实刷",
        "seconds": 8,
        "scene": "kitchen_stove_grease",
        "role": "H",
        "ref": "hero",
        "prompt": (
            f"{IDENTITY_LOCK} "
            "Close-up handheld smartphone shot of a Vietnamese home black tempered-glass gas stove burner rim caked "
            "with thick dark brown burnt grease and oil residue inside the narrow seam. A real hand holds the exact "
            "@Image1 slim black alloy crevice brush, inserts the narrow stiff black bristles deep along the burner "
            "ring seam, scrubs back and forth rapidly lifting foamy brownish suds, then wipes once with a clean damp "
            "towel revealing a gleaming spotless black glass and silver stainless seam. Natural kitchen daylight."
        ),
    },
    {
        "tag": "MUSE06_S01",
        "account": ACC_HUGGA,
        "name": "MUSE06_油烟机滤网刷油",
        "seconds": 8,
        "scene": "range_hood_oil",
        "role": "D",
        "ref": "hero",
        "prompt": (
            f"{IDENTITY_LOCK} "
            "Close-up handheld POV shot of a stainless steel kitchen range hood baffle filter with sticky yellow-brown "
            "grease trapped in narrow parallel metal vents. A real hand holds the exact @Image1 slim flat black alloy "
            "crevice brush and slides the stiff black bristles straight through the narrow metal louvers, scrubbing "
            "vigorously with light soapy foam until the yellow grease lifts away and the stainless steel slots shine "
            "clean silver. Natural indoor kitchen lighting."
        ),
    },
    {
        "tag": "MUSE07_S01",
        "account": ACC_HUGGA,
        "name": "MUSE07_淋浴玻璃门槽一镜",
        "seconds": 10,
        "scene": "shower_glass_rail",
        "role": "D",
        "ref": "hero",
        "prompt": (
            f"{IDENTITY_LOCK} "
            "Continuous unbroken 10-second handheld POV shot of a narrow aluminum sliding glass shower door track "
            "filled with dark black mold, soap scum, and wet grime. First 5 seconds: a real hand presses the exact "
            "@Image1 slim black alloy crevice brush deep into the tight aluminum rail and scrubs briskly back and "
            "forth creating rich white cleaning foam that turns grey with lifted dirt. Last 5 seconds: the other hand "
            "pours clear water from a plastic cup straight down the rail, flushing away all dirty foam to reveal a "
            "sparkling spotless silver aluminum track. Bright white-tiled Vietnamese bathroom daylight."
        ),
    },
    # Wave 2 — 1927039256 (3 shots)
    {
        "tag": "MUSE08_S01",
        "account": ACC_1927,
        "name": "MUSE08_马桶铰链地缝刷净",
        "seconds": 8,
        "scene": "toilet_hinge_floor",
        "role": "D",
        "ref": "hero",
        "prompt": (
            f"{IDENTITY_LOCK} "
            "Close-up handheld POV shot of the tight crevice behind a white ceramic toilet seat hinge and the narrow "
            "silicone floor edge stained with yellow limescale and dark black mold. A real hand inserts the exact "
            "@Image1 thin black alloy crevice brush deep behind the hinge bolt and scrubs vigorously with soapy suds, "
            "then splashes clean water with a chrome handheld bathroom bidet sprayer, washing away the grime to reveal "
            "bright spotless white ceramic and crisp grout. Realistic bright bathroom light."
        ),
    },
    {
        "tag": "MUSE09_S01",
        "account": ACC_1927,
        "name": "MUSE09_洗手盆溢水口排水缝",
        "seconds": 8,
        "scene": "sink_overflow_drain",
        "role": "H",
        "ref": "hero",
        "prompt": (
            f"{IDENTITY_LOCK} "
            "Macro handheld POV shot of a white ceramic bathroom washbasin overflow hole and chrome pop-up drain ring "
            "rimmed with dark black slime and yellow water scale. A real hand slides the narrow flat tip of the exact "
            "@Image1 black alloy crevice brush straight inside the slim overflow slot and around the tight drain seam, "
            "scrubbing into rich white foam, then turns on the chrome faucet so clear running water rinses the entire "
            "ceramic basin and chrome ring sparkling clean."
        ),
    },
    {
        "tag": "MUSE10_S01",
        "account": ACC_1927,
        "name": "MUSE10_瓷砖美缝霉斑一镜对比",
        "seconds": 10,
        "scene": "tile_grout_mold",
        "role": "R",
        "ref": "hero",
        "prompt": (
            f"{IDENTITY_LOCK} "
            "Continuous unbroken 10-second handheld close-up POV shot of white ceramic bathroom wall tiles with dark "
            "black mildew lines inside the narrow 2mm recessed grout seams. A real hand presses the exact @Image1 slim "
            "black alloy crevice brush straight along one vertical grout line, scrubbing briskly up and down with white "
            "foaming suds, then rinses with water from a chrome showerhead revealing a dramatic clean bright white "
            "grout line right next to an untouched dark moldy grout line. Authentic smartphone texture."
        ),
    },
    # Wave 3 — xiaochuang (2 shots)
    {
        "tag": "MUSE11_S01",
        "account": ACC_XIAO,
        "name": "MUSE11_冰箱胶条阳台轨道",
        "seconds": 8,
        "scene": "fridge_seal_balcony",
        "role": "D",
        "ref": "hero",
        "prompt": (
            f"{IDENTITY_LOCK} "
            "Close-up handheld POV shot of the accordion rubber gasket fold along a home refrigerator door filled with "
            "trapped dark crumbs, sticky dust, and mildew specks. A real hand holds the exact @Image1 slim black alloy "
            "crevice brush, glides the narrow flat stiff black bristles cleanly along the inner rubber groove sweeping "
            "out every speck of dark grime, then wipes with a damp cloth leaving the pale grey rubber seal completely "
            "fresh and spotless. Bright kitchen daylight."
        ),
    },
    {
        "tag": "MUSE12_S01",
        "account": ACC_XIAO,
        "name": "MUSE12_10把组合与挂钩收纳",
        "seconds": 8,
        "scene": "bundle10_wall_hook",
        "role": "C",
        "ref": "bundle",
        "prompt": (
            f"{IDENTITY_LOCK} "
            "Hands-only overhead-to-45-degree real home shot (NO human face!). First 4 seconds: two realistic "
            "Vietnamese hands fan out 6 to 8 identical @Image1 slim black alloy crevice brushes neatly on a clean bright "
            "light-marble kitchen counter, showing the brushed silver alloy clamp bars and pressing one thumb firmly "
            "against the dense stiff black bristles to show strong bounce-back. Last 4 seconds: the hand hangs 3 brushes "
            "neatly by their handle holes onto white adhesive hooks on a bright tiled wall for tidy zone separation."
        ),
    },
]


def build_qc_grid(mp4_paths: list[Path], out_jpg: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_jpg.parent / "_tmp_frames"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    cw, ch = 220, 390
    cols = 4  # 4 frames per video (0.8s, 3.0s, 5.5s, 7.2s)
    rows = len(mp4_paths)
    if rows == 0:
        return
    canvas = Image.new("RGB", (cols * cw + 20, rows * (ch + 36) + 40), (18, 24, 32))
    draw = ImageDraw.Draw(canvas)
    for r, mp4 in enumerate(mp4_paths):
        y0 = 20 + r * (ch + 36)
        draw.text((12, y0), f"{mp4.stem}", fill=(255, 224, 102))
        for c, ts in enumerate([0.8, 3.0, 5.5, 7.2]):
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

    print("=== Uploading 1:1 #14 Reference Images to xpCanvas ===", flush=True)
    hero_asset = cli.upload_file(REF_HERO, "p14_hero_1to1.jpg")
    bundle_asset = cli.upload_file(REF_BUNDLE, "p14_bundle10_1to1.jpg")
    print(f"  hero={hero_asset['id'][:12]} | bundle={bundle_asset['id'][:12]}", flush=True)

    # Filter out shots already generated cleanly on disk (resumable!)
    todo_specs = [sp for sp in SHOT_SPECS if not (SHOTS_DIR / f"{sp['tag']}.mp4").exists()]
    if not todo_specs:
        print("=== ALL 8 MUSE05..MUSE12 SHOTS ALREADY PRESENT ON DISK! ===", flush=True)
        return 0

    # Create one visible project in xpCanvas holding all todo shots
    canvas_shots = []
    for sp in todo_specs:
        imgs = [("商品实拍图_1比1", hero_asset["id"])]
        if sp["ref"] == "bundle" and bundle_asset["id"] != hero_asset["id"]:
            imgs.append(("组合参考图", bundle_asset["id"]))
        canvas_shots.append({
            "name": sp["name"],
            "prompt": sp["prompt"],
            "seconds": sp["seconds"],
            "ratio": "9:16",
            "video_asset": None,
            "image_assets": imgs,
        })

    proj = cli.create_storyboard_project("#14_缝隙刷_零塑料脸8镜扩充库V2", canvas_shots)
    created = proj["shots"]
    print(f"=== Created xpCanvas project id={proj['project']['id']} ({len(created)} shots) ===", flush=True)

    # Group shots by preferred Muse account to spread quota smoothly across all 3 logged-in accounts!
    waves: list[tuple[str, list[tuple[dict, dict]]]] = []
    by_acc: dict[str, list[tuple[dict, dict]]] = {}
    for sp, cs in zip(todo_specs, created):
        by_acc.setdefault(sp["account"], []).append((sp, cs))
    for acc_id in [ACC_HUGGA, ACC_1927, ACC_XIAO]:
        if acc_id in by_acc:
            waves.append((acc_id, by_acc[acc_id]))

    completed_clean: list[Path] = []
    summary: list[dict] = []
    try:
        for w_idx, (acc_id, pairs) in enumerate(waves, 1):
            print(f"\n>>> WAVE {w_idx}/{len(waves)} | Target Account={acc_id[:8]} | Shots={[p[0]['tag'] for p in pairs]} <<<", flush=True)
            sub = cli.submit_batch([cs for _, cs in pairs], prefer_id=acc_id)
            jids = sub["ids"]
            print(f"  Submitted batch {sub['batch'][:8]} -> jobs={[x[:8] for x in jids]}", flush=True)
            res = cli.wait_for_jobs(jids, timeout_s=1500, poll_interval_s=8.0, auto_failover=True)
            exported = cli.copy_job_assets_to_dir(res, INBOX_DIR)
            exp_by_jid = {e["job_id"]: e for e in exported}
            for jid, (sp, _) in zip(jids, pairs):
                e = exp_by_jid.get(jid)
                if not e:
                    print(f"  [WARN] {sp['tag']} did not return asset (state={res.get(jid, {}).get('state')})", flush=True)
                    continue
                src_mp4 = Path(e["path"])
                raw_dst = VERIFIED_DIR / f"{sp['tag']}_xpMuse.mp4"
                shutil.copy2(src_mp4, raw_dst)
                clean_dst = SHOTS_DIR / f"{sp['tag']}.mp4"
                # Strip audio & faststart so clean shot matches V2 shot bank standard
                subprocess.run(
                    [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(raw_dst), "-an", "-c:v", "copy", "-movflags", "+faststart", str(clean_dst)],
                    check=True,
                )
                completed_clean.append(clean_dst)
                summary.append({**sp, "clean_mp4": str(clean_dst), "raw_mp4": str(raw_dst), "seconds_actual": e.get("seconds")})
                print(f"  [SAVED ✅] {sp['tag']} -> {clean_dst} ({clean_dst.stat().st_size/1024/1024:.2f}MB)", flush=True)
    finally:
        cli.cleanup()

    all_new = sorted(SHOTS_DIR / f"{sp['tag']}.mp4" for sp in SHOT_SPECS if (SHOTS_DIR / f"{sp['tag']}.mp4").exists())
    if all_new:
        build_qc_grid(all_new, QC_DIR / "muse_p14_v2_8shots_qc.jpg")

    print(f"\n=== EXPANSION COMPLETE: {len(all_new)}/8 new zero-face #14 Muse shots ready ===", flush=True)
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
