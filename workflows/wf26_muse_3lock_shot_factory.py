#!/usr/bin/env python3
"""
WF26: MuseCanvas 3-Lock Product-Consistency 7x24 Shot Factory ($0 Local Free Pool).

Solves AI e-commerce video product-consistency drift by chaining 3 hard anchors over
local MuseCanvas Protocol API (`http://127.0.0.1:18611`, $0 cost, zero browser popup):
  - LOCK 1: Single-SKU real product reference -> `muse-image-协议` -> 9:16 UGC KeyFrame A (BEFORE)
  - LOCK 2: Chained Dual-Ref [KeyFrame A + Real Product Ref] -> `muse-image-协议` -> Pixel-Locked KeyFrame B (AFTER)
  - LOCK 3: First+Last Frame Video (`mode=frames`, `first_frame=KF1`, `last_frame=KF2`) -> `muse-video-协议` -> 5s 9:16 MP4
  - GATE 4: Automated Multi-Frame Color/Motion Consistency QC -> direct injection into `products/<sku>/shot_bank/`.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime
import json
import mimetypes
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
PRODUCTS_DIR = ROOT_DIR / "products"
READY_DIR = ROOT_DIR / "tri_agent_hub" / "shared_files" / "ready_to_upload"
MUSE_INSTALL_JSON = Path(r"D:\MuseCanvasData\install.json")
FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0

SKU_3LOCK_PRESETS: dict[str, dict] = {
    "dishcloth_zero_vn": {
        "name_zh": "银丝洗碗布 (20×20双层包边)",
        "slot": "01_hook_pain",
        "ref_candidates": [
            PRODUCTS_DIR / "dishcloth_zero_vn" / "product_identity.png",
            READY_DIR / "dishcloth_zero_v3" / "images" / "main_01_v3_magazine_cover.png",
        ],
        "product_dna": "exact square 20x20cm metallic silver-gray woven diamond wire mesh dishcloth with neatly stitched overcast border edges",
        "before_scene": (
            "Vertical 9:16 candid handheld smartphone UGC photo in a real Vietnamese home kitchen sink. "
            "A Vietnamese woman's hand firmly presses the {dna} from the reference image against the bottom of a heavily burnt, dark-brown grease-caked stainless steel frying pan. "
            "Natural daylight kitchen window lighting, authentic smartphone grain, zero text, zero logos."
        ),
        "after_scene": (
            "Strictly edit Image 1 keeping the EXACT same camera angle, kitchen sink, lighting, woman's hand, and the {dna} from Image 1 and Image 2 (zero change to cloth texture/color/edge stitching). "
            "Slide her hand and the silver mesh cloth slightly down-right across the burnt pan bottom, revealing a wide sparkling mirror-clean bright silver stainless-steel wiped path directly behind the cloth while the untouched left side remains burnt dark grease. "
            "Keep the entire hand clean and intact, NO artificial split line crossing her hand. Zero text."
        ),
        "video_motion": (
            "Smooth continuous 5-second vertical 9:16 handheld UGC kitchen demo starting from frame 1: "
            "the woman's hand scrubs the burnt greasy frying pan firmly in steady strokes with the {dna}, effortlessly lifting off dark burnt grease and revealing gleaming clean stainless steel with light suds. "
            "Keep the silver mesh dishcloth's exact weave, color and stitched square edges 100% consistent with ZERO morphing. Natural kitchen lighting, zero text."
        ),
        "variants": {
            "v2_nonstick_rinse": {
                "before_scene": (
                    "Vertical 9:16 candid handheld smartphone UGC kitchen close-up in bright natural window light. "
                    "A Vietnamese woman's hand holds the {dna} from the reference image pressed gently onto a glossy black non-stick frying pan coated with messy orange-red chili cooking oil and grease streaks. "
                    "Ultra-realistic smartphone footage, zero text, zero watermark."
                ),
                "after_scene": (
                    "Strictly edit Image 1 keeping the EXACT same camera angle, black non-stick frying pan, kitchen sink lighting, woman's hand, and the {dna} from Image 1 and Image 2 (zero change to cloth weave or stitched edge). "
                    "Half of the black non-stick pan surface behind her silver mesh cloth is now 100% spotless, grease-free glossy black with ZERO scratches on the delicate coating, while the unwiped side still has orange cooking oil. "
                    "Keep the entire hand intact with no line crossing her fingers. Zero text."
                ),
                "video_motion": (
                    "Smooth continuous 5-second vertical 9:16 handheld kitchen UGC demo starting from frame 1: "
                    "the woman's hand wipes smoothly across the greasy black non-stick frying pan using the {dna}, lifting away all orange cooking oil effortlessly in one sweep leaving the black non-stick coating gleaming and 100% scratch-free. "
                    "Keep the silver wire mesh cloth weave, color and stitched edges 100% consistent with ZERO morphing. Zero text."
                ),
            },
            "v3_foam_red_mesh_killer": {
                "before_scene": (
                    "Vertical 9:16 candid handheld overhead smartphone UGC photo in a real Vietnamese stainless steel kitchen sink. "
                    "A Vietnamese woman's hand squeezes yellow dish soap onto the {dna} from the reference image inside a greasy ceramic bowl, creating rich creamy white soap suds, while a tangled dirty old red plastic mesh scrubber sits beside the sink edge. "
                    "Bright natural kitchen window daylight, authentic smartphone video look, zero text, zero watermark, NO split screen."
                ),
                "after_scene": (
                    "Strictly edit Image 1 keeping the EXACT same camera angle, stainless steel kitchen sink, lighting, hands, and the {dna} from Image 1 and Image 2 (zero change to cloth weave or stitched square border). "
                    "Her hands hold up the rich foaming silver mesh cloth lathered with abundant fluffy white soap bubbles wiping the ceramic bowl spotless gleaming clean, pushing the dirty old red plastic mesh scrubber aside out of focus. "
                    "100% full-screen authentic single-take UGC photo, zero text, zero borders."
                ),
                "video_motion": (
                    "Smooth continuous 5-second vertical 9:16 handheld kitchen UGC close-up starting from frame 1: "
                    "a Vietnamese woman's hands lather yellow dish soap into rich fluffy white foam with the {dna} and scrub a greasy ceramic floral bowl effortlessly until it gleams sparkling clean under natural daylight. "
                    "Keep the square silver mesh dishcloth weave, metallic sheen and overcast border 100% consistent with ZERO morphing. Zero text, zero split borders."
                ),
            },
            "v4_stack20_hands_value": {
                "before_scene": (
                    "Vertical 9:16 candid handheld smartphone UGC close-up in a bright natural-light Vietnamese home kitchen. "
                    "A thick, tall, impressive neat stack of 20 folded {dna} from the reference image sits prominently centered on a warm stone kitchen counter, "
                    "with EXACTLY TWO natural Vietnamese woman's hands gently resting on both sides of the thick 20-piece silver stack to show its generous thickness and metallic diamond mesh texture. "
                    "Strict human anatomy: EXACTLY TWO hands with 5 normal fingers each (NEVER 3 hands). Natural daylight, zero text, zero logos, zero watermarks."
                ),
                "after_scene": (
                    "Strictly edit Image 1 keeping the EXACT same Vietnamese kitchen counter, natural daylight, camera angle, and EXACTLY TWO natural Vietnamese woman's hands (NEVER 3 hands). "
                    "Both hands now lift and softly fan open the thick 20-piece stack of {dna} from Image 1 and Image 2 like a deck of cards toward the camera, clearly revealing the thick bundle of 20 gleaming silver-gray double-layer wire mesh dishcloths with neatly stitched overcast borders. "
                    "Zero morphing, zero text, zero logos, zero split borders."
                ),
                "video_motion": (
                    "Smooth continuous 5-second vertical 9:16 handheld smartphone UGC close-up starting from frame 1: "
                    "EXACTLY TWO natural Vietnamese woman's hands lift the thick 20-piece stack of {dna} from the kitchen counter, gently tap the thick side edge to emphasize the generous 20-piece bundle, and slowly fan through the top silver mesh sheets toward the camera showing soft flexible double-layer metallic weave and neat stitched edges. "
                    "Strict anatomy: NEVER more than two hands, zero morphing, zero text, zero watermarks."
                ),
            },
        },
    },
    "bathroom_magic_eraser_vn": {
        "name_zh": "浴室玻璃水垢魔力擦 V4 (Gió Mát同款 9.1x4.1cm 浅银灰细磨+白边+青绿光滑EVA芯)",
        "slot": "01_hook_pain",
        "ref_candidates": [
            PRODUCTS_DIR / "bathroom_magic_eraser_vn" / "product_identity.png",
            READY_DIR / "bathroom_magic_eraser_kimcat_v4" / "sku_images" / "sku_01_goi_1_mieng.png",
            READY_DIR / "bathroom_magic_eraser_kimcat_v4" / "images" / "main_04_v4_anatomy_size.png",
        ],
        "product_dna": "exact slim slender elongated 9.1x4.1x1.2cm rounded-corner handheld pad with smooth fine light silver-grey micro-abrasive surfaces on both top and bottom, crisp thin pure-white trim rims, and a smooth solid bright turquoise-cyan closed-cell EVA foam core in the middle (NOT a thick dark black brick, NOT porous dish sponge) from the reference image",
        "before_scene": (
            "Vertical 9:16 candid handheld smartphone UGC photo inside a bright real Vietnamese bathroom. "
            "A woman's hand firmly holds the {dna} pressed flat at the top-right of a heavily calcified, cloudy white hard-water limescale glass shower door. "
            "Natural bathroom daylight, authentic UGC smartphone realism, zero text, zero watermark."
        ),
        "after_scene": (
            "Strictly edit Image 1 keeping the EXACT same camera angle, bathroom tiles, lighting, woman's hand, and the {dna} from Image 1 and Image 2 (do NOT alter sponge shape, color, thickness or texture). "
            "Move her hand and sponge halfway down the glass, revealing a wide crystal-clear, spotless transparent wiped path directly above and behind the sponge showing the bathroom tiles clearly, while the untouched left area remains heavily coated in cloudy white limescale. "
            "Keep the entire hand completely on the clean side with NO line crossing the fingers. Realistic water droplets, zero text."
        ),
        "video_motion": (
            "Smooth continuous 5-second vertical 9:16 handheld UGC bathroom demo starting from frame 1: "
            "the woman's hand presses the {dna} firmly against the cloudy white limescale shower glass and wipes steadily downward, instantly dissolving the stubborn calcified scale to reveal crystal-clear sparkling glass. "
            "Keep the rectangular sponge's exact layers, color and abrasive texture 100% rigid and consistent with ZERO morphing. Zero text."
        ),
        "variants": {
            "v2_faucet_limescale": {
                "before_scene": (
                    "Vertical 9:16 candid handheld smartphone UGC close-up in a bright real Vietnamese bathroom. "
                    "EXACTLY ONE natural Vietnamese woman's hand holds the {dna} pressed against a dull, heavily white-crusted hard-water limescale chrome stainless-steel bathroom faucet tap. "
                    "Natural bathroom daylight, authentic smartphone video look, zero text, zero watermarks."
                ),
                "after_scene": (
                    "Strictly edit Image 1 keeping the EXACT same bathroom sink, faucet shape, lighting, camera angle, hand, and the {dna} from Image 1 and Image 2 (keep exact slim light silver-grey abrasive pad, thin white trim, bright turquoise-cyan EVA core). "
                    "Half of the chrome stainless-steel bathroom faucet behind the sponge now gleams mirror-shiny bright silver completely free of white limescale buildup with zero scratches, while the unwiped side still shows chalky white hard-water scale. Zero text."
                ),
                "video_motion": (
                    "Smooth continuous 5-second vertical 9:16 handheld UGC bathroom demo starting from frame 1: "
                    "the woman's hand rubs the wet {dna} steadily back and forth along the white-crusted chrome faucet tap, effortlessly lifting off chalky white hard-water limescale to reveal mirror-bright stainless steel with realistic water droplets and zero scratches. "
                    "Strict anatomy: ONE natural hand only, zero sponge morphing, zero text."
                ),
            },
        },
    },
    "eyebrow_razor_fulltest": {
        "name_zh": "淡紫双头修眉刀",
        "slot": "01_hook_pain",
        "ref_candidates": [
            PRODUCTS_DIR / "eyebrow_razor_fulltest" / "product_identity.png",
            READY_DIR / "eyebrow_razor_v3" / "images" / "main_01_v3_magazine_cover.png",
        ],
        "product_dna": "exact pastel lavender-purple slim dual-ended eyebrow razor with matte lilac plastic handle, one wider micro-guard steel safety blade on one end and one narrow precision micro-guard blade on the opposite end from the reference image",
        "before_scene": (
            "Vertical 9:16 candid handheld smartphone UGC beauty close-up in soft natural bedroom daylight. "
            "A young Vietnamese woman holds the {dna} gently angled near her messy untrimmed eyebrow with visible stray fine dark hairs around the brow bone. "
            "Natural realistic skin texture, authentic handheld smartphone shot, zero text, zero watermark."
        ),
        "after_scene": (
            "Strictly edit Image 1 keeping the EXACT same woman's face, skin tone, lighting, camera framing, hand, and the {dna} from Image 1 and Image 2 (keep exact pastel purple slim dual-ended razor body and silver micro-guard blade). "
            "The stray messy hairs under her eyebrow arch are now cleanly trimmed away leaving a crisp, neat, salon-shaped eyebrow contour while she holds the exact same lavender razor beside her brow smiling softly. Zero text."
        ),
        "video_motion": (
            "Smooth continuous 5-second vertical 9:16 beauty UGC close-up starting from frame 1: "
            "the young Vietnamese woman glides the {dna} gently downward along her brow edge in soft careful strokes, cleanly trimming away stray fine hairs to reveal a sharp neat eyebrow contour with zero skin redness. "
            "Keep the pastel lavender-purple dual-ended eyebrow razor exact shape, color and blade 100% consistent with ZERO morphing. Zero text."
        ),
        "variants": {
            "v2_precision_arch": {
                "before_scene": (
                    "Vertical 9:16 candid handheld smartphone UGC beauty close-up in bright vanity mirror daylight. "
                    "A young Vietnamese woman holds the {dna} using the narrow precision small blade end poised carefully right above the inner bridge and upper arch of her slightly messy eyebrow with fine peach-fuzz hairs visible. "
                    "Natural realistic skin pores, smartphone UGC look, zero text, zero logos."
                ),
                "after_scene": (
                    "Strictly edit Image 1 keeping the EXACT same face, skin tone, lighting, fingers, and the {dna} from Image 1 and Image 2. "
                    "The fine stray hairs above her eyebrow arch and between her brows are now cleanly groomed and smooth, showing crisp defined natural eyebrows while she holds the exact same pastel purple dual-ended razor steady. Zero text."
                ),
                "video_motion": (
                    "Smooth continuous 5-second vertical 9:16 beauty UGC macro demo starting from frame 1: "
                    "she gently uses the narrow precision blade tip of the {dna} in tiny controlled strokes to clean fine hairs along her eyebrow arch and inner brow safely with zero irritation, revealing crisp defined brows. "
                    "Keep the pastel lavender-purple slim dual-ended razor 100% rigid and consistent with ZERO morphing. Zero text."
                ),
            }
        },
    },
    "laptop_stand_mini_vn": {
        "name_zh": "7mm超薄隐形铝合金折叠笔记本支架",
        "slot": "01_hook_pain",
        "ref_candidates": [
            PRODUCTS_DIR / "laptop_stand_mini_vn" / "product_identity.png",
            READY_DIR / "laptop_stand_mini_v3" / "images" / "main_01_v3_magazine_cover.png",
        ],
        "product_dna": "exact ultra-slim 7mm matte silver zinc-alloy mini foldable laptop kickstand foot with a compact rounded U-shaped flip leg and small dark-grey silicone anti-slip pad attached to the rear underside of a sleek silver laptop from the reference image",
        "before_scene": (
            "Vertical 9:16 candid handheld smartphone UGC low-angle SIDE-PROFILE photo on a bright wooden desk. "
            "An ALREADY-OPEN silver laptop sits tilted slightly up in side view with its screen open at 110 degrees; a user's hand gently tilts the rear underside edge of the open laptop up by 4cm showing the {dna} stuck neatly FLAT on the smooth aluminum bottom casing (folded flat, zero parts on the keyboard or screen!). "
            "Authentic smartphone realism, zero text, zero watermark."
        ),
        "after_scene": (
            "Strictly edit Image 1 keeping the EXACT same wooden desk, already-open silver laptop, cafe background, lighting, and the {dna} adhered ONLY to the bottom underside casing of the laptop (NEVER touching keyboard or screen). "
            "The tiny U-shaped matte silver kickstand leg on the underside is now flipped downward against the desk, propping the rear base of the open silver laptop up cleanly at a 15-degree ergonomic angle with an empty triangular airflow gap directly beneath the bottom aluminum casing. Zero text."
        ),
        "video_motion": (
            "Smooth continuous 5-second vertical 9:16 low-angle side-profile tech UGC demo starting from frame 1: "
            "keeping the laptop lid already open, the user's finger flicks open the tiny 7mm matte silver U-shaped kickstand adhered underneath the rear bottom casing and sets the laptop gently back down onto the wooden desk so the entire keyboard base sits elevated at a sturdy 15-degree angle with clear cooling airflow underneath. "
            "Keep the tiny silver kickstand ONLY underneath the bottom casing with ZERO morphing. Zero text."
        ),
    },
    "oval_face_sponge_vn": {
        "name_zh": "椭圆带手带洗脸扑",
        "slot": "01_hook_pain",
        "ref_candidates": [
            PRODUCTS_DIR / "oval_face_sponge_vn" / "product_identity.png",
            READY_DIR / "oval_face_sponge_v3" / "images" / "main_01_v3_magazine_cover.png",
        ],
        "product_dna": "exact flat oval porous Konjac/PVA facial cleansing sponge with matching color elastic finger strap across the back from the reference image",
        "before_scene": (
            "Vertical 9:16 candid handheld smartphone UGC skincare close-up in a bright home bathroom mirror. "
            "A young Vietnamese woman slips her fingers cleanly under the back elastic hand strap of the {dna}, holding the damp sponge topped with a dollop of rich white facial cleanser foam next to her cheek. "
            "Natural daylight, ultra-realistic skin texture, zero text, zero logos."
        ),
        "after_scene": (
            "Strictly edit Image 1 keeping the EXACT same woman, bathroom lighting, hand, and the {dna} worn securely on her fingers via the back strap from Image 1 and Image 2. "
            "She gently massages rich creamy micro-foam onto her cheek with the oval sponge showing fresh dewy glowing clean skin. Zero text."
        ),
        "video_motion": (
            "Smooth continuous 5-second vertical 9:16 skincare UGC demo starting from frame 1: "
            "with her fingers securely tucked through the back strap of the {dna}, she gently massages creamy facial foam in circular motions on her cheek with zero slipping. "
            "Keep the oval sponge shape, color and back hand strap 100% consistent with ZERO morphing. Zero text."
        ),
    },
    "volume_magic_comb_vn": {
        "name_zh": "烟熏透灰分层高颅顶魔力梳 (1688实拍透灰款)",
        "slot": "01_hook_pain",
        "ref_candidates": [
            PRODUCTS_DIR / "volume_magic_comb_vn" / "product_identity.png",
            READY_DIR / "volume_comb_kimcat_v3" / "_raw_plates" / "raw_03.png",
        ],
        "product_dna": "exact translucent smoke-grey curved solid acrylic hairbrush with staggered alternating high-low jet-black ball-tip bristles from the reference image",
        "before_scene": (
            "Vertical 9:16 candid handheld smartphone UGC haircare clip in bright bedroom daylight. "
            "A young Vietnamese woman with flat limp hair roots at the crown holds the {dna} positioned right at her hair part ready to lift the roots. "
            "Authentic smartphone camera realism, zero text, zero watermark."
        ),
        "after_scene": (
            "Strictly edit Image 1 keeping the EXACT same woman, bedroom background, lighting, hand, and the {dna} from Image 1 and Image 2. "
            "Her crown hair now has visibly lifted, airy high-volume roots with smooth glossy waves after one quick lift with the translucent smoke-grey curved comb. Zero text."
        ),
        "video_motion": (
            "Smooth continuous 5-second vertical 9:16 haircare UGC demo starting from frame 1: "
            "the woman glides the {dna} gently into her flat crown hair roots and lifts upward smoothly, creating instant airy natural high-crown hair volume. "
            "Keep the translucent smoke-grey curved comb shape and black ball-tip teeth 100% consistent with ZERO morphing. Zero text."
        ),
    },
    "pu_lotion_applicator_vn": {
        "name_zh": "卡通笑脸水滴形防水PU涂抹扑",
        "slot": "01_hook_pain",
        "ref_candidates": [
            READY_DIR / "pu_lotion_kimcat_v3" / "_raw_plates" / "raw_03.png",
            READY_DIR / "pu_lotion_kimcat_v3" / "_raw_plates" / "raw_01.png",
            PRODUCTS_DIR / "pu_lotion_applicator_vn" / "product_identity.png",
        ],
        "product_dna": "exact flat teardrop-shaped sunshine-yellow smooth waterproof PU leather cosmetic applicator puff with cute black cartoon glasses smiling face on front and black elastic hand strap across the back from the reference image",
        "before_scene": (
            "Vertical 9:16 candid handheld smartphone UGC skincare clip in bright sunlit bedroom light. "
            "A young Vietnamese woman slips her clean hand through the back black elastic strap of the {dna} topped with a fresh white ribbon of body sunscreen, poised right above her bare arm. "
            "Natural skin texture, authentic handheld smartphone look, zero text, zero logos."
        ),
        "after_scene": (
            "Strictly edit Image 1 keeping the EXACT same woman's arm, lighting, camera angle, hand, and the {dna} worn via its black strap from Image 1 and Image 2. "
            "She smoothly glides the waterproof PU puff down her forearm, leaving an even silky moisturized glow while her fingers remain 100% clean, dry and cream-free. Zero text."
        ),
        "video_motion": (
            "Smooth continuous 5-second vertical 9:16 skincare UGC demo starting from frame 1: "
            "wearing the {dna} securely on her hand via the black elastic strap, she glides the smooth waterproof PU puff effortlessly along her arm spreading white sunscreen evenly with zero cream on her fingers. "
            "Keep the yellow teardrop PU puff shape, cartoon smile and black strap 100% consistent with ZERO morphing. Zero text."
        ),
    },
    "peeler_stainless_y_vn": {
        "name_zh": "加厚一体不锈钢Y字宽口削皮刀 (12.7x5.3cm)",
        "slot": "01_hook_pain",
        "ref_candidates": [
            PRODUCTS_DIR / "peeler_stainless_y_vn" / "product_identity.png",
            READY_DIR / "peeler_y_kimcat_v3" / "_raw_plates" / "raw_03.png",
        ],
        "product_dna": "exact 12.7cm monolithic brushed stainless steel Y-shaped horizontal vegetable peeler with wide 5.3cm floating swivel blade, flat metal neck and flared hollow closed-loop steel frame handle from the reference image",
        "before_scene": (
            "Vertical 9:16 candid handheld smartphone UGC kitchen close-up in crisp bright daylight. "
            "A hand grips the hollow flared metal handle of the {dna} positioned right at the top end of a fresh green cucumber held over a wooden cutting board, ready to peel. "
            "Ultra-realistic kitchen UGC lighting, zero text, zero logos."
        ),
        "after_scene": (
            "Strictly edit Image 1 keeping the EXACT same kitchen board, hand, cucumber, lighting, and the {dna} from Image 1 and Image 2. "
            "The stainless steel Y-peeler has glided cleanly down the cucumber producing a long continuous paper-thin translucent green ribbon curl effortlessly in one smooth pass. Zero text."
        ),
        "video_motion": (
            "Smooth continuous 5-second vertical 9:16 kitchen UGC demo starting from frame 1: "
            "the hand glides the {dna} rapidly and smoothly down the fresh cucumber, slicing off a continuous ultra-thin translucent ribbon peel in one effortless stroke with zero snagging. "
            "Keep the brushed stainless steel Y-peeler shape and hollow flared metal handle 100% rigid and consistent with ZERO morphing. Zero text."
        ),
    },
    "crevice_brush_vn": {
        "name_zh": "纯黑金属夹条斜角硬毛缝隙清洁刷 (23cm)",
        "slot": "01_hook_pain",
        "ref_candidates": [
            PRODUCTS_DIR / "crevice_brush_vn" / "product_identity.png",
            READY_DIR / "crevice_brush_kimcat_v3" / "_raw_plates" / "raw_03.png",
        ],
        "product_dna": "exact 23cm pure-black ergonomic curved crevice cleaning brush with rectangular tail hanging hole, bright silver stainless steel metal ferrule clamp strip and dense 9cm stiff angled jet-black bristles from the reference image",
        "before_scene": (
            "Vertical 9:16 candid handheld smartphone UGC home cleaning close-up in bright natural window daylight. "
            "A hand firmly grips the curved black handle of the {dna}, pressing the slim angled black bristles into a heavily dusty, grime-packed narrow aluminum sliding window track. "
            "Authentic handheld smartphone video look, zero text, zero watermark."
        ),
        "after_scene": (
            "Strictly edit Image 1 keeping the EXACT same window track, camera angle, daylight, hand, and the {dna} from Image 1 and Image 2. "
            "The hand has swept the slim black crevice brush halfway down the narrow track, revealing a sparkling spotless clean track directly behind the brush while the untouched front section still has dark grime. Zero text."
        ),
        "video_motion": (
            "Smooth continuous 5-second vertical 9:16 cleaning UGC demo starting from frame 1: "
            "the hand scrubs rapidly and firmly back-and-forth along the narrow dirty window track using the {dna}, instantly sweeping away stubborn black grit and dust to reveal a gleaming spotless clean groove. "
            "Keep the pure-black curved handle, silver metal ferrule strip and angled stiff black bristles 100% rigid and consistent with ZERO morphing. Zero text."
        ),
    },
}


def _load_muse_cfg() -> tuple[str, str]:
    if not MUSE_INSTALL_JSON.exists():
        raise FileNotFoundError(f"MuseCanvas install.json not found at {MUSE_INSTALL_JSON}")
    cfg = json.loads(MUSE_INSTALL_JSON.read_text(encoding="utf-8"))
    key = str(cfg.get("poolKey") or "")
    port = int((cfg.get("ports") or {}).get("protocol") or 18611)
    return f"http://127.0.0.1:{port}", key


def _opener():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _post_multipart(url: str, key: str, fields: dict, files: list[tuple[str, str, bytes]], timeout: int = 120) -> tuple[int, dict]:
    boundary = "----WF26Muse" + uuid.uuid4().hex
    body = bytearray()
    for k, v in fields.items():
        body.extend(f"--{boundary}\r\n".encode())
        body.extend(f'Content-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8"))
    for field_name, filename, data in files:
        ctype = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        body.extend(f"--{boundary}\r\n".encode())
        body.extend(f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode("utf-8"))
        body.extend(f"Content-Type: {ctype}\r\n\r\n".encode("utf-8"))
        body.extend(data)
        body.extend(b"\r\n")
    body.extend(f"--{boundary}--\r\n".encode())
    req = urllib.request.Request(
        url, data=bytes(body),
        headers={"Authorization": f"Bearer {key}", "Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    try:
        with _opener().open(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode("utf-8", errors="replace")[:800]}


def _get_json(url: str, key: str, timeout: int = 30) -> tuple[int, dict]:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}"})
    with _opener().open(req, timeout=timeout) as r:
        return r.status, json.loads(r.read().decode("utf-8", errors="replace"))


def _download(base: str, url: str, key: str, dst: Path):
    full = (base + url) if url.startswith("/") else url
    req = urllib.request.Request(full, headers={"Authorization": f"Bearer {key}"})
    with _opener().open(req, timeout=180) as r:
        dst.write_bytes(r.read())


def _poll_image(base: str, key: str, task_id: str, dst: Path, max_wait_s: int = 240) -> bool:
    t0 = time.time()
    while time.time() - t0 < max_wait_s:
        _, rp = _get_json(f"{base}/v1/images/tasks/{task_id}", key)
        st = rp.get("status")
        if st in ("completed", "succeeded"):
            data = rp.get("data") or []
            if data and isinstance(data, list):
                it = data[0]
                if it.get("b64_json"):
                    dst.write_bytes(base64.b64decode(it["b64_json"]))
                    return True
                if it.get("url"):
                    _download(base, it["url"], key, dst)
                    return True
            if rp.get("url"):
                _download(base, rp["url"], key, dst)
                return True
            return False
        if st in ("failed", "cancelled"):
            print(f"  [IMG FAILED] {json.dumps(rp, ensure_ascii=False)[:300]}", flush=True)
            return False
        time.sleep(3)
    return False


def _poll_video(base: str, key: str, task_id: str, dst: Path, max_wait_s: int = 420) -> bool:
    t0 = time.time()
    while time.time() - t0 < max_wait_s:
        time.sleep(5)
        _, rp = _get_json(f"{base}/v1/videos/{task_id}", key)
        st = rp.get("status")
        if st in ("completed", "succeeded"):
            u = rp.get("url") or rp.get("video_url") or ((rp.get("data") or [{}])[0].get("url") if isinstance(rp.get("data"), list) else "")
            if u:
                _download(base, u, key, dst)
                return True
            return False
        if st in ("failed", "cancelled"):
            print(f"  [VID FAILED] {json.dumps(rp, ensure_ascii=False)[:300]}", flush=True)
            return False
    return False


def _hsv_corr(img_a: Path, img_b: Path) -> float:
    """Fast RGB+HSV color distribution correlation to verify product/scene consistency."""
    def _hist(p: Path):
        im = Image.open(p).convert("HSV").resize((160, 284))
        arr = np.asarray(im, dtype=np.float32)
        h0, _ = np.histogram(arr[:, :, 0], bins=24, range=(0, 256))
        h1, _ = np.histogram(arr[:, :, 1], bins=16, range=(0, 256))
        v = np.concatenate([h0, h1]).astype(np.float32)
        v /= (np.linalg.norm(v) + 1e-6)
        return v
    return float(np.dot(_hist(img_a), _hist(img_b)))


def _consistency_gate(kf1: Path, mp4: Path, work_dir: Path) -> dict:
    frames = []
    for tag, sec in [("t03", "0.3"), ("t18", "1.8"), ("t33", "3.3"), ("t46", "4.6")]:
        fp = work_dir / f"qc_{tag}.jpg"
        subprocess.run(
            [FFMPEG, "-y", "-ss", sec, "-i", str(mp4), "-frames:v", "1", "-q:v", "3", str(fp)],
            capture_output=True, timeout=20, creationflags=_NOWIN,
        )
        if fp.exists():
            frames.append((tag, fp))
    if len(frames) < 3:
        return {"passed": False, "reason": "insufficient_frames"}

    arrs = [np.asarray(Image.open(fp).convert("L").resize((120, 214)), dtype=np.float32) for _, fp in frames]
    means = [float(a.mean()) for a in arrs]
    motion = float(np.mean([np.abs(arrs[i + 1] - arrs[i]).mean() for i in range(len(arrs) - 1)]))
    corrs = [round(_hsv_corr(kf1, fp), 3) for _, fp in frames]
    min_corr = min(corrs)
    ok_bright = all(25.0 <= m <= 238.0 for m in means)
    passed = ok_bright and motion >= 2.5 and min_corr >= 0.55
    return {
        "passed": passed,
        "motion_delta": round(motion, 2),
        "hsv_corrs_vs_kf1": corrs,
        "min_corr": min_corr,
        "frames": [str(fp) for _, fp in frames],
    }


def generate_3lock_shot(sku: str, ref_override: str = "", slot_override: str = "", variant: str = "default") -> dict:
    if sku not in SKU_3LOCK_PRESETS:
        raise ValueError(f"Unknown SKU {sku}; available: {list(SKU_3LOCK_PRESETS.keys())}")
    prof = SKU_3LOCK_PRESETS[sku]
    ref_path = Path(ref_override) if ref_override else next((p for p in prof["ref_candidates"] if p.exists()), None)
    if not ref_path or not ref_path.exists():
        raise FileNotFoundError(f"No valid product reference image found for {sku}")

    base, key = _load_muse_cfg()
    st_h, h_json = _get_json(f"{base}/health", key)
    if st_h != 200 or not h_json.get("ok"):
        raise RuntimeError(f"MuseCanvas protocol service not ready on {base}: {h_json}")

    scene_src = (prof.get("variants") or {}).get(variant, prof) if variant != "default" else prof
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    tag = variant if variant != "default" else "v1"
    work_dir = PRODUCTS_DIR / sku / "_muse_3lock_runs" / f"{stamp}_{tag}"
    work_dir.mkdir(parents=True, exist_ok=True)
    dna = prof["product_dna"]
    p_before = scene_src["before_scene"].format(dna=dna)
    p_after = scene_src["after_scene"].format(dna=dna)
    p_vid = scene_src["video_motion"].format(dna=dna)

    print(f"=== 🎬 WF26 MuseCanvas 3-Lock Shot Factory | {sku} ({prof['name_zh']}) [{tag}] | ref={ref_path.name} ===", flush=True)
    # LOCK 1: KeyFrame A (BEFORE)
    st1, r1 = _post_multipart(
        f"{base}/v1/images/edits", key,
        {"model": "muse-image-协议", "prompt": p_before, "size": "9:16", "aspect_ratio": "9:16"},
        [("image", ref_path.name, ref_path.read_bytes())],
    )
    kf1 = work_dir / "kf1_before.png"
    if st1 != 200 or not r1.get("task_id") or not _poll_image(base, key, r1["task_id"], kf1):
        return {"ok": False, "stage": "lock1_kf1", "resp": r1}
    print(f"  ✅ Lock-1 KeyFrame A ready ({kf1.stat().st_size:,} bytes)", flush=True)

    # LOCK 2: Pixel-Locked Chained Edit -> KeyFrame B (AFTER)
    st2, r2 = _post_multipart(
        f"{base}/v1/images/edits", key,
        {"model": "muse-image-协议", "prompt": p_after, "size": "9:16", "aspect_ratio": "9:16"},
        [("image[]", "kf1_before.png", kf1.read_bytes()), ("image[]", ref_path.name, ref_path.read_bytes())],
    )
    kf2 = work_dir / "kf2_after.png"
    if st2 != 200 or not r2.get("task_id") or not _poll_image(base, key, r2["task_id"], kf2):
        return {"ok": False, "stage": "lock2_kf2", "resp": r2}
    print(f"  ✅ Lock-2 KeyFrame B ready ({kf2.stat().st_size:,} bytes)", flush=True)

    # LOCK 3: First+Last Frame Video (mode=frames)
    st3, r3 = _post_multipart(
        f"{base}/v1/videos", key,
        {
            "model": "muse-video-协议",
            "prompt": p_vid,
            "mode": "frames",
            "seconds": "5",
            "ratio": "9:16",
            "resolution": "720p",
            "generate_audio": "false",
            "watermark": "false",
        },
        [("first_frame", "kf1_before.png", kf1.read_bytes()), ("last_frame", "kf2_after.png", kf2.read_bytes())],
    )
    vid_id = r3.get("id") or r3.get("task_id")
    raw_mp4 = work_dir / f"muse_3lock_{sku}_{stamp}.mp4"
    if st3 != 200 or not vid_id or not _poll_video(base, key, vid_id, raw_mp4):
        return {"ok": False, "stage": "lock3_video", "resp": r3}
    print(f"  ✅ Lock-3 Video ready ({raw_mp4.stat().st_size:,} bytes)", flush=True)

    # GATE 4: Multi-Frame Consistency QC & Shot-Bank Injection
    qc = _consistency_gate(kf1, raw_mp4, work_dir)
    injected_path = ""
    if qc.get("passed"):
        slot = slot_override or prof["slot"]
        dst_dir = PRODUCTS_DIR / sku / "shot_bank" / slot
        dst_dir.mkdir(parents=True, exist_ok=True)
        dst_mp4 = dst_dir / f"muse_3lock_{stamp}.mp4"
        shutil.copy2(raw_mp4, dst_mp4)
        injected_path = str(dst_mp4)
        print(f"  🏆 PASSED Consistency Gate (motion={qc['motion_delta']}, min_corr={qc['min_corr']}) -> {dst_mp4}", flush=True)
    else:
        print(f"  ⚠️ REJECTED by Consistency Gate: {qc}", flush=True)

    out = {"ok": bool(qc.get("passed")), "sku": sku, "work_dir": str(work_dir), "injected_mp4": injected_path, "qc": qc}
    (work_dir / "result.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser(description="WF26 MuseCanvas 3-Lock Product-Consistency Shot Factory")
    ap.add_argument("--sku", required=True, choices=sorted(SKU_3LOCK_PRESETS.keys()))
    ap.add_argument("--variant", default="default", help="Scene variant key (e.g. default, v2_nonstick_rinse, v2_precision_arch)")
    ap.add_argument("--ref", default="", help="Optional explicit single-SKU product reference image path")
    ap.add_argument("--slot", default="", help="Override target shot_bank slot")
    args = ap.parse_args()
    res = generate_3lock_shot(args.sku, ref_override=args.ref, slot_override=args.slot, variant=args.variant)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(0 if res.get("ok") else 1)


if __name__ == "__main__":
    main()
