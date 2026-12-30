#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V3 — All-6-SKU 100% Pure-Muse AI Shot Factory (`xp无限画布` + 3-Account Auto-Rotation).

Generates 22 brand-new, 100% zero-plastic-face, 1:1 `@Image1`-locked HD 9:16 vertical shots across
ALL 6 arrived B-shop SKUs (`#14`, `#07`, `#01B`, `#04`, `#06`, `#N8`), tailored directly to our
1,092-video empirical SOP (`knowledge_base/09`):
  - Action-in-progress hands-only / POV / back-of-head framing (0 stiff AI talking heads!)
  - Long 8s–10s unbroken takes matching empirical median shot length (`6.75s–13.34s`)
  - 100% clean text-free 1:1 real product reference image uploaded as `@Image1`
  - Automatic round-robin + failover across Boss's 3 configured Muse accounts
    (`1927039256`, `xiaochuang`, `huggabooimu@counsellor.c`), with auto-detach & retry on
    `model_overloaded`, fully resumable (skips any `MUSE_AI_0X.mp4` already saved on disk),
    and builds PNG-extracted visual QC contact sheets for mandatory Rule #9 visual inspection!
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
from xp_canvas_muse_driver import XpCanvasClient  # noqa: E402

GNCN_RAW = ROOT / "tri_agent_hub" / "shared_files" / "gocnhacuanang_v1"
QC_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\9924a821-a521-42d5-9969-3f90b0e9d2c9\muse_all6_qc")

ACCOUNTS = [
    ("1927039256", "d4fee2e0-7764-476a-8e53-4127f2e7fda5"),
    ("xiaochuang", "a14de9a5-f3ef-45b4-a55c-f731fccc18f9"),
    ("huggabooimu", "6069178a-7a5b-44ec-b95a-87e283b3dd63"),
]

COMMON_ANTI_PLASTIC = (
    "AUTHENTIC SMARTPHONE DOCUMENTARY FOOTAGE: Shot handheld vertically 9:16 on a smartphone in real natural "
    "Vietnamese apartment daylight, slight natural handheld camera micro-movement, true skin and surface texture, "
    "ZERO glossy studio CGI look, ZERO text, ZERO subtitles, ZERO watermarks, ZERO logos, ZERO split-screen. "
)

SKU_REFS: dict[str, tuple[str, Path]] = {
    "crevice_brush_vn": (
        "#14_缝隙刷_1比1原图",
        VAULT_ROOT / "00_sku_truth" / "crevice_brush_vn" / "ref.jpg",
    ),
    "peeler_stainless_y_vn": (
        "#07_不锈钢削皮刀_1比1无字原图",
        GNCN_RAW / "gncn_06_stainless_peeler_y" / "raw_base" / "base_01_hero.jpg",
    ),
    "bathroom_magic_eraser_vn": (
        "#01B_绿芯5层魔力擦_1比1无字原图",
        ROOT / "products" / "bathroom_magic_eraser_vn" / "product_identity.png",
    ),
    "pu_lotion_applicator_vn": (
        "#04_纯色PU身体乳扑_1比1无字原图",
        GNCN_RAW / "gncn_03_pu_lotion_applicator" / "raw_base" / "base_01_hero.jpg",
    ),
    "volume_magic_comb_vn": (
        "#06_透灰窄版无气囊魔力梳_1比1实物原图",
        ROOT / "tri_agent_hub" / "shared_files" / "ready_to_upload" / "_batch1_ordered_refs" / "volume_comb_grey_ref.png",
    ),
    "nano_hair_remover_vn": (
        "#N8_纯白纳米脱毛石_1比1无字原图",
        GNCN_RAW / "gncn_01_nano_hair_remover" / "raw_base" / "base_01_hero.jpg",
    ),
}


def build_all_specs() -> dict[str, list[dict]]:
    # 1. #14 Crevice Brush (already has 4 verified zero-face Muse shots: MUSE01, MUSE02, MUSE03, MUSE06; add 2 fresh!)
    p14_lock = (
        "STRICT 1:1 PRODUCT LOCK: The brush MUST exactly match @Image1 — 23cm slim flat black curved handle with "
        "hanging hole, brushed silver alloy metal clamp bar holding one narrow flat row of stiff jet-black bristles. "
        "NO sponge, NO electric motor, NO blue/pink/wooden brush. HANDS-ONLY FIRST-PERSON POV: NEVER show any human face! "
        + COMMON_ANTI_PLASTIC
    )
    # 2. #07 Stainless Y-Peeler (4 fresh zero-face hands-only POV shots)
    p07_lock = (
        "STRICT 1:1 PRODUCT LOCK: The peeler MUST exactly match @Image1 — brushed silver all-stainless-steel Y-shaped "
        "peeler with open HOLLOW wire-frame loop handle, small rectangular silver band at neck, tiny side potato-eye "
        "scoop, and 5.3cm wide floating stainless swivel blade. ZERO plastic handle, ZERO wood handle, ZERO engraved logo. "
        "HANDS-ONLY FIRST-PERSON POV: NEVER show any human face! "
        + COMMON_ANTI_PLASTIC
    )
    # 3. #01B Bathroom Magic Eraser (4 fresh zero-face hands-only POV shots)
    p01b_lock = (
        "STRICT 1:1 PRODUCT LOCK: The cleaning block MUST exactly match @Image1 — compact rectangular (~9.1x4.1cm) "
        "5-layer emery sponge with dark silver-grey fine sandpaper abrasive outer top & bottom layers, thin white buffer "
        "layers, and bright teal-mint foam center core. NO plain white melamine sponge, NO yellow/green kitchen scourer, "
        "NO blue bottle or spray. HANDS-ONLY FIRST-PERSON POV: NEVER show any human face! "
        + COMMON_ANTI_PLASTIC
    )
    # 4. #04 PU Body Lotion Applicator (4 fresh zero-face hands-only / leg-arm POV shots)
    p04_lock = (
        "STRICT 1:1 PRODUCT LOCK: The body lotion pad MUST exactly match @Image1 — large palm-sized (10x15cm) teardrop "
        "shaped sponge pad with plain solid colored leatherette back (bright yellow, ruby red, or apple green — ZERO "
        "cartoon face, ZERO brand text, ZERO print!), wide black elastic hand strap across the back, and smooth matte "
        "pure-WHITE waterproof PU front face. HANDS-ONLY / LEG-ARM CLOSE-UP POV: NEVER show any human face or head! "
        + COMMON_ANTI_PLASTIC
    )
    # 5. #06 Double-Layer Volume Magic Comb (4 fresh back-of-head / side / hands-only shots — ZERO staring AI face!)
    p06_lock = (
        "STRICT 1:1 PRODUCT LOCK: The comb MUST exactly match @Image1 — a SLIM, NARROW, straight-sided rounded-rectangular "
        "translucent smoky-grey clear acrylic comb with NO air-cushion pad, NO black rubber cushion base, smooth tapered "
        "translucent grey handle, and dual-height staggered matte-black ball-tip teeth pins set directly into the slim "
        "clear smoky-grey acrylic body. STRICTLY FORBIDDEN: NO wide oval air-cushion paddle brush, NO black rubber cushion "
        "backing, NO pink/white/wooden brush, NO electric hot comb. "
        "NEVER show a front-facing human face looking at camera! Frame strictly from back-of-head, top-crown close-up, "
        "over-the-shoulder, or hands-only close-up with natural straight black Southeast Asian hair! "
        + COMMON_ANTI_PLASTIC
    )
    # 6. #N8 Nano Crystal Glass Hair Remover (4 fresh hands-only / leg-arm close-up shots — ZERO staring AI face!)
    pn8_lock = (
        "STRICT 1:1 PRODUCT LOCK: The hair remover stone MUST exactly match @Image1 — pure matte-WHITE smooth ergonomic "
        "curved teardrop/mango-shaped ABS shell on top with silver-grey micro-etched frosted nano-crystal glass rubbing "
        "pad on the flat underside. Hand-held manual stone ONLY — NO pink/purple/blue/black shell, NO razor blade, "
        "NO cord, NO wax, NO cream tube. HANDS-ONLY / LEG-ARM CLOSE-UP POV: NEVER show any human face! "
        + COMMON_ANTI_PLASTIC
    )

    return {
        "crevice_brush_vn": [
            {
                "tag": "MUSE_AI_01",
                "name": "P14_AI01_灶台烧焦缝隙一刷净",
                "seconds": 8,
                "prompt": (
                    f"{p14_lock}"
                    "Close-up handheld POV of a Vietnamese kitchen black glass gas stove burner ring caked with dark brown "
                    "burnt grease inside the narrow groove. A realistic Southeast Asian hand grips the exact @Image1 flat "
                    "black alloy crevice brush, inserts the stiff black bristles deep along the greasy groove, scrubs "
                    "briskly lifting white-brown soapy foam, then wipes once with a damp kitchen cloth revealing a gleaming "
                    "spotless black glass and stainless burner seam."
                ),
            },
            {
                "tag": "MUSE_AI_02",
                "name": "P14_AI02_淋浴玻璃门滑轨10s一镜",
                "seconds": 10,
                "prompt": (
                    f"{p14_lock}"
                    "Unbroken 10-second handheld POV shot of a dirty aluminum sliding glass bathroom door track filled "
                    "with dark black mold and wet soap scum. First 5 seconds: a real Southeast Asian hand presses the exact "
                    "@Image1 slim black alloy crevice brush deep into the narrow aluminum track and scrubs rapidly back "
                    "and forth creating rich foam turning dark grey with lifted grime. Last 5 seconds: the other hand pours "
                    "clear water from a plastic cup straight along the track, flushing away all dirty foam to reveal a "
                    "sparkling clean silver aluminum rail."
                ),
            },
        ],
        "peeler_stainless_y_vn": [
            {
                "tag": "MUSE_AI_01",
                "name": "P07_AI01_削青木瓜薄如蝉翼",
                "seconds": 8,
                "prompt": (
                    f"{p07_lock}"
                    "Close-up handheld POV in a bright Vietnamese kitchen: realistic Southeast Asian hands hold a fresh "
                    "whole dark-green papaya over a stainless steel basin. Using the exact @Image1 hollow-loop brushed "
                    "stainless Y-peeler, the hand makes smooth continuous downward pulls shaving wide, paper-thin green "
                    "skin ribbons effortlessly with zero snagging, revealing crisp pale papaya flesh underneath."
                ),
            },
            {
                "tag": "MUSE_AI_02",
                "name": "P07_AI02_10s连续削红薯青芒果",
                "seconds": 8,
                "prompt": (
                    f"{p07_lock}"
                    "Continuous handheld POV kitchen demo: realistic Southeast Asian hands hold a thick tough-skinned "
                    "purple-red sweet potato over a granite kitchen counter, gliding the exact @Image1 wide brushed "
                    "stainless hollow-loop Y-peeler effortlessly in rapid smooth downward strokes peeling curling purple "
                    "ribbons cleanly off to expose bright golden-yellow sweet potato flesh with zero clogging."
                ),
            },
            {
                "tag": "MUSE_AI_03",
                "name": "P07_AI03_削青瓜红苹果极薄不费肉",
                "seconds": 8,
                "prompt": (
                    f"{p07_lock}"
                    "Close-up handheld POV on a bright Vietnamese kitchen cutting board: realistic Southeast Asian hands "
                    "use the exact @Image1 wide brushed-stainless hollow-handle Y-peeler to shave ultra-thin translucent "
                    "ribbons along a fresh green cucumber onto a white plate, then smoothly glide across a shiny red apple "
                    "peeling a razor-thin continuous strip without bruising or wasting fruit flesh."
                ),
            },
            {
                "tag": "MUSE_AI_04",
                "name": "P07_AI04_一体钢水龙头冲洗+2把收纳",
                "seconds": 8,
                "prompt": (
                    f"{p07_lock}"
                    "Bright macro hands-only POV: first 4 seconds, a Southeast Asian hand holds the exact @Image1 hollow "
                    "unibody brushed stainless Y-peeler under a running chrome kitchen tap as clear water instantly rinses "
                    "off peel shreds, rotating it to show thick solid stainless metal and wide 5.3cm swivel blade; last "
                    "4 seconds, hands place 2 identical @Image1 stainless peelers neatly side by side on a clean kitchen counter."
                ),
            },
        ],
        "bathroom_magic_eraser_vn": [
            {
                "tag": "MUSE_AI_01",
                "name": "P01B_AI01_浴室玻璃厚水垢一擦透亮",
                "seconds": 8,
                "prompt": (
                    f"{p01b_lock}"
                    "Close-up handheld POV inside a bright Vietnamese bathroom: a shower glass partition covered in heavy "
                    "cloudy white hard-water limescale spots. A realistic Southeast Asian hand dips the exact @Image1 "
                    "5-layer teal-core emery cleaning block in clean water (no soap, no spray) and rubs smoothly in circular "
                    "strokes across the glass; a clear transparent window immediately emerges contrasting sharply against "
                    "the remaining foggy water spots."
                ),
            },
            {
                "tag": "MUSE_AI_02",
                "name": "P01B_AI02_10s水龙头白垢水冲如镜",
                "seconds": 10,
                "prompt": (
                    f"{p01b_lock}"
                    "Unbroken 10-second handheld POV in a bright Vietnamese bathroom sink: a dull chrome faucet heavily "
                    "crusted with chalky white calcium scale. First 6 seconds: realistic Southeast Asian fingers hold the "
                    "wet exact @Image1 compact 5-layer teal-core grey-emery block and scrub firmly across the faucet body "
                    "and handle with clean water only. Last 4 seconds: hand splashes clean tap water over the faucet, "
                    "revealing gleaming mirror-like stainless chrome reflecting the bathroom tiles."
                ),
            },
            {
                "tag": "MUSE_AI_03",
                "name": "P01B_AI03_浴室镜子水渍+不锈钢架翻新",
                "seconds": 8,
                "prompt": (
                    f"{p01b_lock}"
                    "Close-up handheld POV in a Vietnamese home bathroom: realistic Southeast Asian hand rubs the damp "
                    "exact @Image1 5-layer teal-core grey-emery cleaning block smoothly across dried white water stains on "
                    "a bathroom mirror and a rusted stainless steel towel bar, then wipes dry with a cloth revealing "
                    "crystal-clear spotless mirror glass and shiny bright stainless steel."
                ),
            },
            {
                "tag": "MUSE_AI_04",
                "name": "P01B_AI04_绿芯5层结构特写+3块套装",
                "seconds": 8,
                "prompt": (
                    f"{p01b_lock}"
                    "Bright close-up hands-only POV on a clean bathroom sink counter: realistic Southeast Asian hands hold "
                    "up the exact @Image1 rectangular 5-layer block clearly showing its dark grey fine emery outer surfaces, "
                    "thin white layers, and thick resilient teal-mint core, gently flexing it under running tap water to "
                    "show it stays firm without crumbling, then fanning out a neat stack of 3 identical blocks in palm."
                ),
            },
        ],
        "pu_lotion_applicator_vn": [
            {
                "tag": "MUSE_AI_01",
                "name": "P04_AI01_白PU面0吸霜+纸巾2秒擦净",
                "seconds": 8,
                "prompt": (
                    f"{p04_lock}"
                    "Bright macro hands-only POV in a warm Vietnamese bedroom: a Southeast Asian hand holds the exact "
                    "@Image1 yellow-backed teardrop PU pad flipped face-up showing its smooth matte pure-WHITE waterproof "
                    "PU surface with a thick dollop of white body cream resting cleanly on top without soaking in; the "
                    "other hand wipes the white PU surface once with a dry white tissue, leaving the white PU face 100% "
                    "spotless and dry in two seconds."
                ),
            },
            {
                "tag": "MUSE_AI_02",
                "name": "P04_AI02_10s小腿涂身体乳均匀不粘手",
                "seconds": 10,
                "prompt": (
                    f"{p04_lock}"
                    "Unbroken 10-second handheld POV in a cozy sunlit Vietnamese bedroom (framed leg & hand only, NO face): "
                    "several white dots of body lotion sit on a Southeast Asian woman's lower leg. Hand slips four fingers "
                    "tightly into the wide black elastic strap of the exact @Image1 plain solid bright-YELLOW teardrop PU "
                    "pad and glides effortlessly down the shin in long smooth strokes, blending every white streak into "
                    "even glowing moisturized skin, then shows spotless clean dry fingers at the end."
                ),
            },
            {
                "tag": "MUSE_AI_03",
                "name": "P04_AI03_红色扑涂手臂防晒霜无白痕",
                "seconds": 8,
                "prompt": (
                    f"{p04_lock}"
                    "Close-up handheld POV (arm & hands only, NO face) in warm daylight: white tone-up sunscreen streaks "
                    "on a Southeast Asian forearm. The other hand wears the exact @Image1 plain solid RUBY-RED teardrop PU "
                    "pad via its black elastic strap and glides smoothly from wrist to elbow, blending the sunscreen "
                    "instantly into smooth even bright skin with zero white streaks and zero sticky cream on palm."
                ),
            },
            {
                "tag": "MUSE_AI_04",
                "name": "P04_AI04_红黄绿3色纯色实物特写",
                "seconds": 8,
                "prompt": (
                    f"{p04_lock}"
                    "Bright close-up hands-only POV on a clean wooden bedroom vanity: realistic Southeast Asian hands "
                    "neatly lay out all 3 plain unprinted solid-color @Image1 teardrop PU pads side by side (yellow, ruby "
                    "red, apple green — ZERO cartoon faces, ZERO text!), slip fingers into the snug black elastic strap on "
                    "the green pad, and flip it smoothly to reveal the plush smooth white waterproof PU underside."
                ),
            },
        ],
        "volume_magic_comb_vn": [
            {
                "tag": "MUSE_AI_01",
                "name": "P06_AI01_后脑勺扁塌发3秒梳出高颅顶",
                "seconds": 8,
                "prompt": (
                    f"{p06_lock}"
                    "Close-up handheld POV filmed strictly from behind and slightly above the top crown of a Southeast "
                    "Asian woman's straight flat black hair (NO front face shown!). A real hand inserts the exact @Image1 "
                    "slim narrow translucent smoky-grey acrylic comb (NO air-cushion pad) with staggered black ball-tip teeth "
                    "deep at the flat crown roots and lifts upward in 3 smooth sweeping strokes, transforming flat oily-looking "
                    "roots into airy, bouncy high-crown natural volume."
                ),
            },
            {
                "tag": "MUSE_AI_02",
                "name": "P06_AI02_10s双层高低圆珠梳齿顺滑实梳",
                "seconds": 10,
                "prompt": (
                    f"{p06_lock}"
                    "Unbroken 10-second handheld POV (hands & hair close-up only, NO face): first 4 seconds, realistic "
                    "Southeast Asian hand holds the exact @Image1 translucent smoky-grey acrylic comb in bright window "
                    "light, slowly tilting it to clearly display the staggered tall-and-short matte-black ball-tip teeth; "
                    "last 6 seconds, hand smoothly glides the comb through long straight black hair from crown roots to "
                    "ends lifting natural bouncy volume with zero tangling or pulling."
                ),
            },
            {
                "tag": "MUSE_AI_03",
                "name": "P06_AI03_摘头盔发根扁塌急救侧后视角",
                "seconds": 8,
                "prompt": (
                    f"{p06_lock}"
                    "Realistic Vietnamese apartment entryway handheld shot framed strictly from side-back over-the-shoulder "
                    "(NO front face looking at camera!): a Southeast Asian woman sets down a motorbike helmet revealing "
                    "flattened black hair at the crown, pulls the exact @Image1 compact translucent smoky-grey comb out of "
                    "her small shoulder bag, and gently combs upward at the hair roots for 4 seconds until the hair bounces "
                    "back full and fluffy."
                ),
            },
            {
                "tag": "MUSE_AI_04",
                "name": "P06_AI04_小巧装包+2把套装洗手台实拍",
                "seconds": 8,
                "prompt": (
                    f"{p06_lock}"
                    "Bright hands-only POV on a clean vanity desk: first 4 seconds, Southeast Asian hands place 2 identical "
                    "@Image1 slim narrow translucent smoky-grey acrylic combs (NO air-cushion pad) with staggered black "
                    "ball-tip teeth side by side on a marble tray; last 4 seconds, one hand effortlessly slips one compact "
                    "slim comb straight into a cute mini everyday handbag and zips it halfway to show how lightweight and "
                    "travel-friendly it is."
                ),
            },
        ],
        "nano_hair_remover_vn": [
            {
                "tag": "MUSE_AI_01",
                "name": "PN8_AI01_小腿毛发画圈15s秒出光滑条",
                "seconds": 8,
                "prompt": (
                    f"{pn8_lock}"
                    "Close-up handheld POV in a sunlit Vietnamese bedroom (lower leg & hand only, NO face!): a Southeast "
                    "Asian lower leg with clearly visible dark fine leg hair. A realistic hand holds the exact @Image1 pure "
                    "matte-WHITE teardrop nano-crystal stone and rubs it gently in smooth circular motions down the center "
                    "of the shin; as the white stone glides past, a visibly bare, smooth, clean hairless strip immediately "
                    "appears with zero redness or irritation."
                ),
            },
            {
                "tag": "MUSE_AI_02",
                "name": "PN8_AI02_10s一镜手臂画圈脱毛+翻面展示磨砂面",
                "seconds": 10,
                "prompt": (
                    f"{pn8_lock}"
                    "Unbroken 10-second handheld POV (arm & hands only, NO face!) in natural bedroom daylight: first 6 "
                    "seconds, a Southeast Asian hand holds the exact @Image1 pure matte-WHITE teardrop nano glass stone "
                    "and rubs gently in small circles along a hairy forearm, leaving the skin noticeably smooth, clean, "
                    "and bright without any redness; last 4 seconds, the hand flips the stone over close to camera revealing "
                    "the silver-grey frosted nano-crystal glass underside with tiny fine removed hairs resting on the pad."
                ),
            },
            {
                "tag": "MUSE_AI_03",
                "name": "PN8_AI03_水龙头冲净反复用+光滑腿特写",
                "seconds": 8,
                "prompt": (
                    f"{pn8_lock}"
                    "Bright hands-only POV in a clean Vietnamese home bathroom: first 4 seconds, Southeast Asian hands hold "
                    "the exact @Image1 pure matte-WHITE teardrop stone crystal-side-up under a running chrome bathroom tap "
                    "as clear water instantly rinses the frosted glass pad spotless clean; last 4 seconds, close-up of "
                    "hands lightly stroking smooth glowing hairless skin on a leg with the clean white stone held beside it."
                ),
            },
            {
                "tag": "MUSE_AI_04",
                "name": "PN8_AI04_纯白2个套装正反双面特写",
                "seconds": 8,
                "prompt": (
                    f"{pn8_lock}"
                    "Bright macro hands-only POV on a clean cream marble vanity counter: realistic Southeast Asian hands "
                    "place 2 identical @Image1 pure matte-WHITE curved teardrop nano-crystal stones side by side — one "
                    "showing the smooth matte-white ergonomic shell and one showing the silver-grey frosted nano glass pad "
                    "— then pick one up comfortably in palm to show its sleek compact pocket size."
                ),
            },
        ],
    }


def build_qc_grid(mp4_paths: list[Path], out_jpg: Path) -> None:
    from PIL import Image, ImageDraw

    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_jpg.parent / f"_tmp_{out_jpg.stem}"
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
        for c, ts in enumerate([0.6, 2.8, 5.2, 7.2]):
            fp = tmp_dir / f"{mp4.stem}_f{c}.png"
            subprocess.run(
                [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(mp4), "-frames:v", "1", str(fp)],
                check=False,
            )
            if fp.exists():
                im = Image.open(fp).convert("RGB").resize((cw - 6, ch - 6), Image.Resampling.LANCZOS)
                canvas.paste(im, (10 + c * cw, y0 + 24))
    canvas.save(out_jpg, "JPEG", quality=88)
    print(f"[QC_GRID] Saved {out_jpg}", flush=True)


def run_single_shot_with_rotation(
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
    """Run 1 Muse shot with automatic 3-account rotation + fresh shot_id retry on `model_overloaded` / quota."""
    tag = sp["tag"]
    acc_idx = start_acc_idx
    cur_cs = cs
    salts = [
        "",
        " Natural authentic indoor lighting, crisp real-life focus.",
        " Realistic handheld vertical smartphone capture, sharp natural texture.",
    ]
    for attempt in range(3):
        acc_name, acc_id = ACCOUNTS[acc_idx % len(ACCOUNTS)]
        if attempt > 0:
            # Create a fresh shot_id + tiny natural cinematography salt so xpCanvas's uncertain-hash protection never blocks retry!
            proj_r = cli.create_storyboard_project(
                f"Retry_{sku}_{tag}_A{attempt + 1}",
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
            f"\n>>> [{sku} · {tag}] Attempt {attempt + 1}/3 | Account={acc_name} ({acc_id[:8]}) | {sp['seconds']}s <<<",
            flush=True,
        )
        try:
            sub = cli.submit_batch([cur_cs], prefer_id=acc_id)
            jids = sub["ids"]
            res = cli.wait_for_jobs(jids, timeout_s=310, poll_interval_s=8.0, auto_failover=True)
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
                # Keep sticky on the currently healthy working Muse account (only rotate on failure/quota exhaustion!)
                return True, acc_idx
            st_info = res.get(jids[0], {})
            print(
                f"  [RETRY WARN] {sku}/{tag} no asset returned (state={st_info.get('state')}, note={st_info.get('note')}) -> acknowledging lock, rotating account & cooling 15s...",
                flush=True,
            )
            cli.acknowledge_job(jids[0])
        except Exception as exc:
            print(f"  [RETRY ERR] {sku}/{tag} on {acc_name}: {exc} -> releasing uncertain lock, rotating account & cooling 15s...", flush=True)
            cli.clear_uncertain_by_shot_prefix(sp["name"][:12])
        acc_idx = (acc_idx + 1) % len(ACCOUNTS)
        time.sleep(15.0)
    print(f"  [FAILED ❌] {sku}/{tag} exhausted 3 attempts across Muse accounts.", flush=True)
    return False, acc_idx


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--skus",
        default="crevice_brush_vn,peeler_stainless_y_vn,bathroom_magic_eraser_vn,pu_lotion_applicator_vn,volume_magic_comb_vn,nano_hair_remover_vn",
    )
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--start-acc", type=int, default=0, help="Initial account cursor (0=1927, 1=xiaochuang, 2=huggabooimu)")
    ap.add_argument("--fresh-salt", action="store_true", help="Append fresh natural cinematography wording to bypass prior uncertain prompt-hash lock")
    args = ap.parse_args()

    want_skus = [s.strip() for s in args.skus.split(",") if s.strip()]
    all_specs = build_all_specs()
    cli = XpCanvasClient()
    acc_cursor = args.start_acc % len(ACCOUNTS)
    report: dict[str, dict] = {}

    try:
        for sku in want_skus:
            specs = all_specs[sku]
            ref_lbl, ref_path = SKU_REFS[sku]
            assert ref_path.exists(), f"Missing 1:1 ref for {sku}: {ref_path}"
            inbox_dir = VAULT_ROOT / "01_raw_inbox" / sku / "muse_all6"
            verified_dir = VAULT_ROOT / "02_verified_raw" / sku
            shots_dir = VAULT_ROOT / "03_clean_shots" / sku
            for d in (inbox_dir, verified_dir, shots_dir):
                d.mkdir(parents=True, exist_ok=True)

            todo = [sp for sp in specs if args.force or not (shots_dir / f"{sp['tag']}.mp4").exists()]
            if not todo:
                print(f"=== [{sku}] ALL {len(specs)} MUSE_AI SHOTS ALREADY ON DISK — SKIPPING ===", flush=True)
                existing = [shots_dir / f"{sp['tag']}.mp4" for sp in specs]
                build_qc_grid(existing, QC_DIR / f"{sku}_muse_ai_qc.jpg")
                report[sku] = {"ok": len(specs), "total": len(specs)}
                continue

            print(f"\n================ [{sku}] Uploading 1:1 ref & creating xpCanvas project ({len(todo)} shots) ================", flush=True)
            ref_asset = cli.upload_file(ref_path, f"{sku}_1to1_clean_ref{ref_path.suffix}")
            salt_tag = time.strftime("%H%M")
            canvas_shots = [
                {
                    "name": sp["name"] + (f"_R{salt_tag}" if args.fresh_salt else ""),
                    "prompt": sp["prompt"] + (" Real-life handheld vertical capture, crisp natural indoor lighting." if args.fresh_salt else ""),
                    "seconds": sp["seconds"],
                    "ratio": "9:16",
                    "video_asset": None,
                    "image_assets": [(ref_lbl, ref_asset["id"])],
                }
                for sp in todo
            ]
            proj = cli.create_storyboard_project(f"All6_MuseAI_{sku}", canvas_shots)
            created = proj["shots"]
            print(f"  Created xpCanvas project id={proj['project']['id']} ({len(created)} shots)", flush=True)

            ok_cnt = len(specs) - len(todo)
            for sp, cs in zip(todo, created):
                ok, acc_cursor = run_single_shot_with_rotation(
                    cli, sku, sp, cs, ref_lbl, ref_asset["id"], acc_cursor, inbox_dir, verified_dir, shots_dir
                )
                if ok:
                    ok_cnt += 1

            saved_mp4s = [shots_dir / f"{sp['tag']}.mp4" for sp in specs if (shots_dir / f"{sp['tag']}.mp4").exists()]
            if saved_mp4s:
                build_qc_grid(saved_mp4s, QC_DIR / f"{sku}_muse_ai_qc.jpg")
            report[sku] = {"ok": ok_cnt, "total": len(specs)}
            print(f"=== [{sku}] DONE: {ok_cnt}/{len(specs)} Pure-Muse AI shots saved ===", flush=True)
    finally:
        cli.cleanup()

    QC_DIR.mkdir(parents=True, exist_ok=True)
    (QC_DIR / "all6_muse_generation_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n================ ALL-6 MUSE AI SHOT SUMMARY ================", flush=True)
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    return 0 if all(v["ok"] == v["total"] for v in report.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
