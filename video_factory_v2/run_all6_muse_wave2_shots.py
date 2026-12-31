#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V3 — Wave 2 Multi-Framework 100% Pure-Muse AI Shot Factory (6 SKUs × 2 = 12 Fresh Shots).

Generates 2 brand-new orthogonal shots per SKU to power Wave-2 empirical viral frameworks
from our 1,092-video study (`knowledge_base/09`):
  1. `MUSE_W2_UNBOX` (8s): Authentic Vietnamese hands-only parcel unboxing + immediate tactile
     physical proof action (`F4 开箱测评实证型` · 60.9% #2 win rate + 576x live-proof rule).
  2. `MUSE_W2_PAIN` (8–10s): Authentic old-way failure / extreme pain-point contrast rescued
     in 3s by exact 1:1 `@Image1` product (`F5 价格锚点脉冲+痛点反差型` · 93.3 #1 signal score)
     AND crisp pure-action physical ASMR footage (`F6 现场ASMR原声型` · 19.2% #2 audio archetype).

All 6 SKU refs are 100% visually-verified 1:1 text-free product photos (including `#06`'s exact
slim non-cushion translucent smoky-grey comb `volume_comb_grey_ref.png`).
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "video_factory_v2"))

from config import FFMPEG, VAULT_ROOT  # noqa: E402
from run_all6_muse_ai_shots import ACCOUNTS, SKU_REFS, build_qc_grid  # noqa: E402
from xp_canvas_muse_driver import XpCanvasClient  # noqa: E402

QC_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\9924a821-a521-42d5-9969-3f90b0e9d2c9\muse_wave2_qc")

WAVE2_ANTI_PLASTIC = (
    "AUTHENTIC SMARTPHONE DOCUMENTARY FOOTAGE: Shot handheld vertically 9:16 on a smartphone in real natural "
    "Vietnamese home daylight, subtle natural handheld micro-movement, true skin and surface texture, "
    "ZERO glossy studio CGI look, ZERO text, ZERO subtitles, ZERO watermarks, ZERO logos, ZERO split-screen. "
    "AUDIO: Natural realistic physical foley sound ONLY — STRICTLY ZERO human speech, ZERO voiceover, ZERO music! "
)


def build_wave2_specs() -> dict[str, list[dict]]:
    p14_lock = (
        "STRICT 1:1 PRODUCT LOCK: The brush MUST exactly match @Image1 — 23cm slim flat black curved handle with "
        "hanging hole, brushed silver alloy metal clamp bar holding one narrow flat row of stiff jet-black bristles. "
        "NO sponge, NO electric motor, NO blue/pink/wooden brush. HANDS-ONLY FIRST-PERSON POV: NEVER show any human face! "
        + WAVE2_ANTI_PLASTIC
    )
    p07_lock = (
        "STRICT 1:1 PRODUCT LOCK: The peeler MUST exactly match @Image1 — brushed silver all-stainless-steel Y-shaped "
        "peeler with open HOLLOW wire-frame loop handle, small rectangular silver band at neck, tiny side potato-eye "
        "scoop, and 5.3cm wide floating stainless swivel blade. ZERO plastic handle, ZERO wood handle, ZERO engraved logo. "
        "HANDS-ONLY FIRST-PERSON POV: NEVER show any human face! "
        + WAVE2_ANTI_PLASTIC
    )
    p01b_lock = (
        "STRICT 1:1 PRODUCT LOCK: The cleaning block MUST exactly match @Image1 — compact rectangular (~9.1x4.1cm) "
        "5-layer emery sponge with dark silver-grey fine sandpaper abrasive outer top & bottom layers, thin white buffer "
        "layers, and bright teal-mint foam center core. NO plain white melamine sponge, NO yellow/green kitchen scourer, "
        "NO spray bottle. HANDS-ONLY FIRST-PERSON POV: NEVER show any human face! "
        + WAVE2_ANTI_PLASTIC
    )
    p04_lock = (
        "STRICT 1:1 PRODUCT LOCK: The body lotion pad MUST exactly match @Image1 — large palm-sized (10x15cm) teardrop "
        "shaped sponge pad with plain solid colored leatherette back (bright yellow, ruby red, or apple green — ZERO "
        "cartoon face, ZERO brand text, ZERO print!), wide black elastic hand strap across the back, and smooth matte "
        "pure-WHITE waterproof PU front face. HANDS-ONLY / LEG-ARM CLOSE-UP POV: NEVER show any human face or head! "
        + WAVE2_ANTI_PLASTIC
    )
    p06_lock = (
        "STRICT 1:1 PRODUCT LOCK: The comb MUST exactly match @Image1 — a SLIM, NARROW, straight-sided rounded-rectangular "
        "translucent smoky-grey clear acrylic comb with NO air-cushion pad, NO black rubber cushion base, smooth tapered "
        "translucent grey handle, and dual-height staggered matte-black ball-tip teeth pins set directly into the slim "
        "clear smoky-grey acrylic body. STRICTLY FORBIDDEN: NO wide oval air-cushion paddle brush, NO black rubber cushion "
        "backing, NO pink/white/wooden brush. NEVER show a front-facing human face looking at camera! Frame strictly from "
        "back-of-head, top-crown close-up, over-the-shoulder, or hands-only close-up with natural straight black hair! "
        + WAVE2_ANTI_PLASTIC
    )
    pn8_lock = (
        "STRICT 1:1 PRODUCT LOCK: The hair remover stone MUST exactly match @Image1 — pure matte-WHITE smooth ergonomic "
        "curved teardrop/pebble-shaped ABS shell on top with silver-grey micro-etched frosted nano-crystal glass rubbing "
        "pad on the flat underside. Hand-held manual stone ONLY — NO pink/purple/blue/black shell, NO razor blade, "
        "NO cord, NO cream tube. HANDS-ONLY / LEG-ARM CLOSE-UP POV: NEVER show any human face! "
        + WAVE2_ANTI_PLASTIC
    )

    return {
        "crevice_brush_vn": [
            {
                "tag": "MUSE_W2_UNBOX",
                "name": "P14_W2_UNBOX_拆快递5把套装实测硬毛",
                "seconds": 8,
                "prompt": (
                    f"{p14_lock}"
                    "Close-up handheld POV on a clean Vietnamese kitchen tile table: realistic Southeast Asian hands tear "
                    "open a plain kraft shipping pouch and slide out a neat bundle of 5 identical exact @Image1 slim flat "
                    "black alloy crevice brushes. Thumb presses firmly across the stiff black bristles and shiny silver "
                    "alloy clamp bar to show rigid quality, then immediately sweeps one brush along a dusty tile edge."
                ),
            },
            {
                "tag": "MUSE_W2_PAIN",
                "name": "P14_W2_PAIN_抹布擦不净水槽缝隙对比",
                "seconds": 10,
                "prompt": (
                    f"{p14_lock}"
                    "Unbroken 10-second handheld POV at a dirty Vietnamese stainless kitchen sink rim with dark black grime "
                    "caked inside the narrow countertop seam: first 3 seconds, a hand tries wiping the narrow seam with a "
                    "folded wet kitchen rag which cannot reach inside and leaves black dirt untouched; last 7 seconds, hand "
                    "switches to the exact @Image1 slim flat black alloy crevice brush, scrubs briskly into the seam raising "
                    "rich soapy foam, and wipes once revealing a gleaming spotless white sealant edge."
                ),
            },
        ],
        "peeler_stainless_y_vn": [
            {
                "tag": "MUSE_W2_UNBOX",
                "name": "P07_W2_UNBOX_拆快递2把一体钢立削胡萝卜",
                "seconds": 8,
                "prompt": (
                    f"{p07_lock}"
                    "Close-up handheld POV on a Vietnamese kitchen counter: realistic Southeast Asian hands tear open a "
                    "simple shipping envelope, pull out 2 gleaming identical exact @Image1 hollow-loop brushed stainless "
                    "Y-peelers, briefly tap the thick steel loop and wiggle the wide 5.3cm floating swivel blade to show "
                    "solid unibody craftsmanship, then immediately glide one smoothly down a fresh orange carrot shaving "
                    "effortless paper-thin ribbons."
                ),
            },
            {
                "tag": "MUSE_W2_PAIN",
                "name": "P07_W2_PAIN_削青芒果厚皮顺滑连贯特写",
                "seconds": 8,
                "prompt": (
                    f"{p07_lock}"
                    "Close-up handheld POV over a bright Vietnamese kitchen wooden board: realistic Southeast Asian hands "
                    "hold a firm dark-green Vietnamese mango with tough thick skin and glide the exact @Image1 wide "
                    "hollow-loop brushed stainless Y-peeler in rapid, crisp continuous downward strokes, peeling wide "
                    "translucent green strips cleanly off with zero snagging to reveal crisp pale-yellow mango flesh."
                ),
            },
        ],
        "bathroom_magic_eraser_vn": [
            {
                "tag": "MUSE_W2_UNBOX",
                "name": "P01B_W2_UNBOX_拆袋3块绿芯5层直擦镜垢",
                "seconds": 8,
                "prompt": (
                    f"{p01b_lock}"
                    "Close-up handheld POV on a bright Vietnamese bathroom sink counter: realistic Southeast Asian hands "
                    "open a clear parcel bag and lay out 3 crisp identical exact @Image1 compact 5-layer teal-core emery "
                    "blocks, tilt one close to camera showing the fine dark-grey emery surface and resilient teal-mint core, "
                    "dip it quickly in clean tap water, and immediately swipe away cloudy white water spots on a faucet base."
                ),
            },
            {
                "tag": "MUSE_W2_PAIN",
                "name": "P01B_W2_PAIN_花洒重度白垢一擦半边反差",
                "seconds": 10,
                "prompt": (
                    f"{p01b_lock}"
                    "Unbroken 10-second handheld POV inside a bright Vietnamese shower: a dull chrome showerhead neck and "
                    "metal holder heavily crusted with thick chalky white calcium limescale. Realistic Southeast Asian hand "
                    "holds the wet exact @Image1 5-layer teal-core grey-emery block (plain water ONLY, no spray) and scrubs "
                    "briskly across the right half of the chrome pipe, then splashes clear water revealing mirror-bright "
                    "gleaming stainless steel in sharp before-and-after contrast next to the uncleaned chalky side."
                ),
            },
        ],
        "pu_lotion_applicator_vn": [
            {
                "tag": "MUSE_W2_UNBOX",
                "name": "P04_W2_UNBOX_拆袋3色纯色实摸白PU面",
                "seconds": 8,
                "prompt": (
                    f"{p04_lock}"
                    "Close-up handheld POV on a warm sunlit Vietnamese bedroom desk: realistic Southeast Asian hands tear "
                    "open a neat delivery pouch and pull out 3 plain unprinted solid-color exact @Image1 teardrop PU pads "
                    "(bright yellow, ruby red, apple green — ZERO cartoon faces, ZERO text!), slip fingers into the wide "
                    "black elastic strap on the green pad, and flip it up to press gently on the plush smooth matte-WHITE "
                    "waterproof PU surface."
                ),
            },
            {
                "tag": "MUSE_W2_PAIN",
                "name": "P04_W2_PAIN_手涂粘腻对比绿扑丝滑抹腿",
                "seconds": 10,
                "prompt": (
                    f"{p04_lock}"
                    "Unbroken 10-second handheld POV in a sunlit Vietnamese bedroom (hands & lower leg ONLY, NO face!): "
                    "first 3 seconds, thick white body lotion sits messy and sticky across bare fingers while trying to "
                    "spread unevenly; last 7 seconds, clean hand wears the exact @Image1 plain solid APPLE-GREEN teardrop "
                    "PU pad via its wide black elastic strap and glides smoothly down the leg blending lotion into even "
                    "radiant moisturized skin with completely clean dry fingertips at the end."
                ),
            },
        ],
        "volume_magic_comb_vn": [
            {
                "tag": "MUSE_W2_UNBOX",
                "name": "P06_W2_UNBOX_拆快递2把透灰细梳日光实拍",
                "seconds": 8,
                "prompt": (
                    f"{p06_lock}"
                    "Close-up hands-only POV on a sunlit Vietnamese vanity table: realistic Southeast Asian hands open a "
                    "neat parcel sleeve and slide out 2 identical exact @Image1 slim narrow translucent smoky-grey acrylic "
                    "combs (NO air-cushion pad, slim rounded-rectangular clear smoky body!), lift one near bright window "
                    "light showing the dual-height staggered matte-black ball-tip teeth, and softly run fingertips across "
                    "the rounded ball tips."
                ),
            },
            {
                "tag": "MUSE_W2_PAIN",
                "name": "P06_W2_PAIN_中分发缝贴头皮3秒挑高蓬松",
                "seconds": 8,
                "prompt": (
                    f"{p06_lock}"
                    "Close-up handheld POV filmed strictly from top-back angle above a Southeast Asian woman's flat center "
                    "hair part clinging lifelessly to her crown (NO front face shown!): a real hand slips the exact @Image1 "
                    "slim narrow translucent smoky-grey acrylic comb (NO air-cushion pad) right beneath the flat center part "
                    "roots and lifts gently in 3 rhythmic strokes, visibly raising an airy, fluffy, high-crown natural bounce."
                ),
            },
        ],
        "nano_hair_remover_vn": [
            {
                "tag": "MUSE_W2_UNBOX",
                "name": "PN8_W2_UNBOX_拆盒2个纯白纳米石近拍磨砂面",
                "seconds": 8,
                "prompt": (
                    f"{pn8_lock}"
                    "Close-up hands-only POV on a bright sunlit Vietnamese bedroom vanity: realistic Southeast Asian hands "
                    "open a clean minimalist white parcel box and take out 2 identical exact @Image1 pure matte-WHITE smooth "
                    "teardrop nano-crystal stones, rotate one slowly in window daylight clearly revealing the fine gleaming "
                    "silver-grey frosted nano glass underside, then lightly glide it in two soft circles on the back of a hand."
                ),
            },
            {
                "tag": "MUSE_W2_PAIN",
                "name": "PN8_W2_PAIN_干燥多毛小腿画圈脱毛+去角质提亮",
                "seconds": 10,
                "prompt": (
                    f"{pn8_lock}"
                    "Unbroken 10-second handheld POV in natural Vietnamese bedroom daylight (lower leg & hands ONLY, NO face!): "
                    "close-up of a Southeast Asian calf with visible dark fine hairs and dull dry skin. Realistic hand grips "
                    "the exact @Image1 pure matte-WHITE smooth teardrop nano-crystal stone and rubs gently in smooth "
                    "overlapping circles along the shin; as the white stone glides past, a visibly brighter, exfoliated, "
                    "silky-smooth hairless strip emerges with zero redness or irritation."
                ),
            },
        ],
    }


def run_wave2_shot(
    cli: XpCanvasClient,
    sku: str,
    sp: dict,
    cs: dict,
    ref_lbl: str,
    ref_asset_id: str,
    start_acc_idx: int,
    inbox_dir: Path,
    verified_dir: Path,
    shots_dir: Path,
) -> tuple[bool, int]:
    tag = sp["tag"]
    acc_idx = start_acc_idx
    cur_cs = cs
    salts = [
        "",
        " Real-life handheld vertical capture, crisp natural indoor lighting.",
        " Authentic natural home daylight documentary shot, sharp texture.",
    ]
    for attempt in range(3):
        acc_name, acc_id = ACCOUNTS[acc_idx % len(ACCOUNTS)]
        if attempt > 0:
            proj_r = cli.create_storyboard_project(
                f"W2Retry_{sku}_{tag}_A{attempt + 1}",
                [
                    {
                        "name": f"{sp['name']}_R{attempt + 1}",
                        "prompt": sp["prompt"] + salts[attempt % len(salts)],
                        "seconds": sp["seconds"],
                        "ratio": "9:16",
                        "video_asset": None,
                        "image_assets": [(ref_lbl, ref_asset_id)],
                    }
                ],
            )
            cur_cs = proj_r["shots"][0]
        print(
            f"\n>>> [W2 {sku} · {tag}] Attempt {attempt + 1}/3 | Account={acc_name} ({acc_id[:8]}) | {sp['seconds']}s <<<",
            flush=True,
        )
        try:
            sub = cli.submit_batch([cur_cs], prefer_id=acc_id)
            jids = sub["ids"]
            res = cli.wait_for_jobs(jids, timeout_s=340, poll_interval_s=8.0, auto_failover=True)
            exported = cli.copy_job_assets_to_dir(res, inbox_dir)
            if exported:
                e = exported[0]
                raw_dst = verified_dir / f"{tag}_xpMuse.mp4"
                shutil.copy2(Path(e["path"]), raw_dst)
                clean_dst = shots_dir / f"{tag}.mp4"
                subprocess.run(
                    [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(raw_dst), "-an", "-c:v", "copy", "-movflags", "+faststart", str(clean_dst)],
                    check=True,
                )
                print(
                    f"  [SAVED ✅] {sku}/{tag} -> {clean_dst} ({clean_dst.stat().st_size / 1024 / 1024:.2f}MB)",
                    flush=True,
                )
                return True, acc_idx
            st_info = res.get(jids[0], {})
            print(
                f"  [RETRY WARN] {sku}/{tag} state={st_info.get('state')} note={st_info.get('note')} -> acknowledging & rotating...",
                flush=True,
            )
            cli.acknowledge_job(jids[0])
        except Exception as exc:
            print(f"  [RETRY ERR] {sku}/{tag} on {acc_name}: {exc} -> releasing uncertain lock & rotating...", flush=True)
            cli.clear_uncertain_by_shot_prefix(sp["name"][:12])
        acc_idx = (acc_idx + 1) % len(ACCOUNTS)
        time.sleep(12.0)
    print(f"  [FAILED ❌] {sku}/{tag} exhausted 3 attempts.", flush=True)
    return False, acc_idx


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--skus",
        default="crevice_brush_vn,peeler_stainless_y_vn,bathroom_magic_eraser_vn,pu_lotion_applicator_vn,volume_magic_comb_vn,nano_hair_remover_vn",
    )
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--start-acc", type=int, default=0)
    args = ap.parse_args()

    want_skus = [s.strip() for s in args.skus.split(",") if s.strip()]
    all_specs = build_wave2_specs()
    cli = XpCanvasClient()
    acc_cursor = args.start_acc % len(ACCOUNTS)
    report: dict[str, dict] = {}

    try:
        for sku in want_skus:
            specs = all_specs[sku]
            ref_lbl, ref_path = SKU_REFS[sku]
            assert ref_path.exists(), f"Missing 1:1 ref for {sku}: {ref_path}"
            inbox_dir = VAULT_ROOT / "01_raw_inbox" / sku / "muse_wave2"
            verified_dir = VAULT_ROOT / "02_verified_raw" / sku
            shots_dir = VAULT_ROOT / "03_clean_shots" / sku
            for d in (inbox_dir, verified_dir, shots_dir):
                d.mkdir(parents=True, exist_ok=True)

            todo = [sp for sp in specs if args.force or not (shots_dir / f"{sp['tag']}.mp4").exists()]
            if not todo:
                print(f"=== [W2 {sku}] ALL {len(specs)} SHOTS ALREADY ON DISK — SKIPPING ===", flush=True)
                existing = [shots_dir / f"{sp['tag']}.mp4" for sp in specs]
                build_qc_grid(existing, QC_DIR / f"{sku}_wave2_qc.jpg")
                report[sku] = {"ok": len(specs), "total": len(specs)}
                continue

            print(f"\n================ [W2 {sku}] Uploading 1:1 ref ({ref_path.name}) & creating xpCanvas project ({len(todo)} shots) ================", flush=True)
            ref_asset = cli.upload_file(ref_path, f"w2_{sku}_1to1_ref{ref_path.suffix}")
            salt_tag = time.strftime("%H%M")
            canvas_shots = [
                {
                    "name": f"{sp['name']}_{salt_tag}",
                    "prompt": sp["prompt"],
                    "seconds": sp["seconds"],
                    "ratio": "9:16",
                    "video_asset": None,
                    "image_assets": [(ref_lbl, ref_asset["id"])],
                }
                for sp in todo
            ]
            proj = cli.create_storyboard_project(f"Wave2_MuseAI_{sku}", canvas_shots)
            created = proj["shots"]

            ok_cnt = len(specs) - len(todo)
            for sp, cs in zip(todo, created):
                ok, acc_cursor = run_wave2_shot(
                    cli, sku, sp, cs, ref_lbl, ref_asset["id"], acc_cursor, inbox_dir, verified_dir, shots_dir
                )
                if ok:
                    ok_cnt += 1

            saved_mp4s = [shots_dir / f"{sp['tag']}.mp4" for sp in specs if (shots_dir / f"{sp['tag']}.mp4").exists()]
            if saved_mp4s:
                build_qc_grid(saved_mp4s, QC_DIR / f"{sku}_wave2_qc.jpg")
            report[sku] = {"ok": ok_cnt, "total": len(specs)}
            print(f"=== [W2 {sku}] DONE: {ok_cnt}/{len(specs)} Wave-2 Muse shots saved ===", flush=True)
    finally:
        cli.cleanup()

    QC_DIR.mkdir(parents=True, exist_ok=True)
    (QC_DIR / "wave2_muse_generation_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n================ WAVE-2 ALL-6 MUSE AI SHOT SUMMARY ================", flush=True)
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    return 0 if all(v["ok"] == v["total"] for v in report.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
