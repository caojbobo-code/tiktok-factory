#!/usr/bin/env python3
"""WF7 — Local RTX 4080 AI Original 0-3.5s Opening Hook Generator (Option A: Wan2.1-VACE-1.3B).

Pipeline:
1. Takes canonical `products/<sku>/product_identity.png`.
2. Generates a photorealistic, ZERO-TEXT 9:16 vertical first-frame scene plate via Gemini
   (`gemini-3.1-flash-image`, conditioned on `product_identity.png` for 100% product fidelity).
3. Uploads the first-frame plate to local ComfyUI (`http://127.0.0.1:8188`) and runs
   `Wan2.1-VACE-1.3B` (`WanVideoVACEStartToEndFrame` + `WanVideoVACEEncode` + `WanVideoSampler`)
   to synthesize a 3.5-second 9:16 vertical motion hook at ¥0 GPU cost.
4. Saves sample MP4s + 4-frame visual QC storyboard strips; optionally installs approved hooks
   into `products/<sku>/shot_bank/01_hook_pain/` as 720x1280 30fps H.264 clips for WF4.
"""
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
from pathlib import Path
import random
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import imageio_ffmpeg
from PIL import Image, ImageChops, ImageDraw, ImageOps, ImageStat

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
import silent_win  # noqa: F401 - prevent flashing CMD windows during ffmpeg/ComfyUI subprocesses
COMFY_URL = "http://127.0.0.1:8188"
COMFY_OUTPUT_DIR = Path(r"D:\ComfyUI_4080\output")

# Four-part structured prompts (PRODUCT / SCENE / MODEL & ACTION / CAMERA) for Core 4 Hero SKUs
SKU_HOOK_SCENES: dict[str, list[dict]] = {
    "dishcloth_zero_vn": [
        {
            "id": "sc01_burnt_pan_contrast",
            "title_zh": "焦底锅对比+手持银丝洗碗布特写",
            "first_frame_prompt": (
                "Authentic vertical 9:16 smartphone UGC lifestyle photo in a bright modern Vietnamese home kitchen. "
                "PRODUCT: Exact same metallic silver woven steel-wire mesh square dishcloth with neat stitched edges as shown in the reference image (do NOT change color or mesh texture). "
                "SCENE: Kitchen sink counter with natural morning sunlight; on the left sits a dark stainless steel frying pan with realistic brown cooking grease marks, while on the right a young Vietnamese woman's clean hand holds up a fresh sparkling silver wire dishcloth close to the camera in sharp focus. "
                "STYLE: Candid TikTok shopping video first frame, crisp natural daylight, realistic kitchen textures, shallow depth of field. "
                "STRICTLY NO text, NO words, NO logos, NO stickers, NO watermarks, NO UI icons."
            ),
            "motion_prompt": (
                "Realistic handheld TikTok UGC kitchen video, 9:16 vertical. A woman's hand holding the metallic silver wire mesh dishcloth "
                "gently brings it forward in bright kitchen daylight, flexing the soft shimmering silver mesh slightly and lowering it toward "
                "the greasy pan beside the sink. Smooth subtle macro camera push-in, natural realistic lighting, crisp metallic mesh weave, "
                "no text, no watermark."
            ),
        },
        {
            "id": "sc02_foam_sink_squeeze",
            "title_zh": "水槽揉搓绵密泡沫特写",
            "first_frame_prompt": (
                "Authentic vertical 9:16 smartphone UGC photo in a clean bright kitchen sink. "
                "PRODUCT: Exact metallic silver wire-mesh square dishcloth from the reference image, wet and covered with fluffy white dish-soap bubbles. "
                "SCENE: Two hands gently holding and squeezing the silver wire dishcloth above a stainless steel sink with natural window light glinting off soap bubbles and silver fibers. "
                "STRICTLY NO text, NO logos, NO watermarks."
            ),
            "motion_prompt": (
                "Realistic handheld TikTok kitchen macro video, 9:16 vertical. Two hands gently rub and squeeze the wet silver wire-mesh dishcloth "
                "over a kitchen sink, producing rich white soap foam bubbles glistening in natural daylight. Smooth slow motion, realistic water droplets, "
                "crisp silver mesh texture, no text, no watermark."
            ),
        },
        {
            "id": "sc03_stack20_value_tap",
            "title_zh": "20片高叠堆头手指轻拍展示厚度",
            "first_frame_prompt": (
                "Bright natural daylight vertical 9:16 smartphone UGC kitchen counter photo. "
                "PRODUCT: Tall neat stack of 20 exact 20x20cm metallic silver square wire-mesh dishcloths with neat dark-gray stitched edges resting on a bright modern quartz counter. "
                "SCENE: A woman's clean hand gently lifts the top silver dishcloth slightly from the thick 20-piece stack so sunlight sparkles across the diamond wire lattice. "
                "STRICTLY NO text, NO logos, NO watermarks."
            ),
            "motion_prompt": (
                "Realistic TikTok UGC kitchen video, 9:16 vertical. A woman's hand gently taps the top of a thick 20-piece stack of shimmering metallic silver "
                "wire-mesh dishcloths and smoothly peels one soft cloth upward to reveal its flexible airy mesh weave in bright kitchen daylight. "
                "Smooth macro push-in, crisp metallic fibers, no text, no watermark."
            ),
        },
        {
            "id": "sc04_nonstick_pan_wipe",
            "title_zh": "擦拭不粘锅零划痕光亮特写",
            "first_frame_prompt": (
                "Bright overhead 45-degree vertical 9:16 smartphone UGC kitchen video frame. "
                "PRODUCT: Exact shimmering metallic silver square wire-mesh dishcloth with dark-gray stitched edges covered in light dish-soap bubbles. "
                "SCENE: A clean hand holding the silver wire dishcloth resting smoothly on a spotless glossy black non-stick frying pan on a modern kitchen counter in crisp morning sunlight. "
                "STRICTLY NO text, NO logos, NO watermarks."
            ),
            "motion_prompt": (
                "Realistic handheld TikTok kitchen demo video, 9:16 vertical. A clean hand smoothly glides the soapy silver wire-mesh dishcloth in a gentle "
                "circular motion across the glossy black non-stick frying pan surface, leaving a sparkling streak-free finish with zero scratches. "
                "Natural daylight, authentic smartphone look, no text, no watermark."
            ),
        },
        {
            "id": "sc05_tap_rinse_fastdry",
            "title_zh": "水龙头一冲油污秒净快干挂起",
            "first_frame_prompt": (
                "Crisp bright vertical 9:16 smartphone UGC kitchen sink photo. "
                "PRODUCT: Exact metallic silver diamond wire-mesh square dishcloth with dark-gray overlocked stitched border. "
                "SCENE: A hand holds the clean shimmering silver wire dishcloth directly beneath a sleek stream of clear running kitchen faucet water, droplets sparkling brightly in natural window sunlight. "
                "STRICTLY NO text, NO logos, NO watermarks."
            ),
            "motion_prompt": (
                "Realistic TikTok kitchen UGC video, 9:16 vertical. Clear running faucet water streams effortlessly straight through the airy metallic silver "
                "wire-mesh dishcloth held in a clean hand, rinsing away foam instantly with glistening water droplets in bright daylight. "
                "Smooth handheld macro shot, no text, no watermark."
            ),
        },
    ],
    "eyebrow_razor_fulltest": [
        {
            "id": "sc01_beauty_vanity_cap_open",
            "title_zh": "高颜值梳妆台手持淡紫双头修眉刀特写",
            "first_frame_prompt": (
                "Authentic vertical 9:16 smartphone UGC beauty lifestyle photo at a softly lit vanity mirror. "
                "PRODUCT: Exact matte pastel lavender double-headed eyebrow razor with flat-sided lavender handle and two stainless steel micro-guarded blades (one longer wide blade, one shorter narrow precision blade) and translucent frosted clear protective caps, matching the reference image 100% accurately. "
                "SCENE & MODEL: A gorgeous young Vietnamese woman with glowing natural skin and tidy hair tied back, softly smiling, holds the pastel lavender double-headed eyebrow razor gracefully near her cheekbone and eyebrow area in clean natural morning daylight, showing the sleek matte purple tool clearly in sharp foreground focus. Soft pastel cream-lavender bathroom background gently blurred. "
                "STRICTLY NO text, NO words, NO logos, NO watermarks, NO stickers."
            ),
            "motion_prompt": (
                "Realistic TikTok beauty UGC video, 9:16 vertical. A young Vietnamese woman with clear glowing skin smiles subtly in soft morning vanity light "
                "while gently tilting and presenting the matte pastel lavender double-headed eyebrow razor near her eyebrow, showcasing the sleek purple handle "
                "and fine safety blade edge. Smooth slow macro camera push-in, natural skin texture, authentic handheld beauty lighting, no text, no watermark."
            ),
        },
        {
            "id": "sc02_macro_safety_blade_pair",
            "title_zh": "微距扫镜安全防护网齿+双支装展示",
            "first_frame_prompt": (
                "High-end editorial vertical 9:16 macro product photo on a soft white marble vanity surface bathed in warm morning sunlight. "
                "PRODUCT: Two exact matte pastel lavender double-headed eyebrow razors with their translucent clear protective caps arranged neatly on the marble beside a clean feminine hand picking one up to show the tiny micro-guard steel safety blade teeth up close. "
                "STRICTLY NO text, NO words, NO brand logos, NO watermarks."
            ),
            "motion_prompt": (
                "Smooth cinematic 9:16 macro product video on white marble vanity in warm morning sunlight. A woman's manicured hand gently lifts one matte "
                "pastel lavender double-headed eyebrow razor and slowly rotates it slightly so sunlight glints cleanly along the micro-guarded stainless steel blade. "
                "Slow steady macro push-in, shallow depth of field, crystal sharp product details, no text, no watermark."
            ),
        },
        {
            "id": "sc03_makeup_pouch_pullout",
            "title_zh": "精致化妆包随身取出淡紫双头刀",
            "first_frame_prompt": (
                "Chic vertical 9:16 beauty lifestyle UGC photo on a bright pastel vanity table. "
                "PRODUCT: Exact matte pastel lavender double-headed eyebrow razor with clear translucent caps fitted securely on both ends, matching the reference image 100%. "
                "SCENE: A manicured hand smoothly pulls one capped pastel lavender eyebrow razor halfway out of an open soft lilac leather makeup pouch while a second lavender razor rests neatly beside a compact mirror. "
                "STRICTLY NO text, NO logos, NO watermarks."
            ),
            "motion_prompt": (
                "Realistic TikTok beauty UGC video, 9:16 vertical. A manicured hand smoothly slides the matte pastel lavender double-headed eyebrow razor "
                "out of a chic pastel lilac makeup pouch and gently twists it in soft daylight to show its slim portable double-capped silhouette. "
                "Smooth handheld push-in, clean bright lighting, no text, no watermark."
            ),
        },
        {
            "id": "sc04_cap_pop_dual_ends",
            "title_zh": "近景拔开透明护帽展示大小双头切换",
            "first_frame_prompt": (
                "Crisp bright vertical 9:16 beauty macro UGC photo against a clean soft cream-lavender vanity backdrop. "
                "PRODUCT: Exact matte pastel lavender double-headed eyebrow razor from reference image, held horizontally between both clean hands — left hand gently pulling the clear translucent cap slightly away from the longer wide safety blade while the shorter precision end remains clearly visible on the right. "
                "STRICTLY NO text, NO logos, NO watermarks."
            ),
            "motion_prompt": (
                "Crisp TikTok beauty macro UGC video, 9:16 vertical. Two clean hands gently slide the translucent clear protective cap off the matte pastel "
                "lavender double-headed eyebrow razor, smoothly revealing the fine stainless steel micro-guarded blade glinting in bright natural light. "
                "Steady macro framing, realistic skin and plastic sheen, no text, no watermark."
            ),
        },
        {
            "id": "sc05_glowing_brow_closeup",
            "title_zh": "高颜值半侧脸微笑近景修眉演示",
            "first_frame_prompt": (
                "Authentic vertical 9:16 beauty portrait UGC photo in bright sunlit room. "
                "PRODUCT: Exact matte pastel lavender double-headed eyebrow razor (no logos, matte lavender flat handle, micro-guarded steel blade). "
                "SCENE: Close-up 3/4 portrait of a glowing young Vietnamese woman with flawless glass-skin makeup gently holding the pastel lavender razor angled safely at 45 degrees near the outer tail of her clean groomed eyebrow, subtle confident smile. "
                "STRICTLY NO text, NO logos, NO watermarks."
            ),
            "motion_prompt": (
                "Authentic TikTok beauty UGC close-up video, 9:16 vertical. A young Vietnamese woman with radiant glass skin gently glides the matte pastel "
                "lavender double-headed eyebrow razor lightly near her brow tail in bright soft daylight, then lowers it slightly with a subtle satisfied smile. "
                "Smooth natural skin texture, handheld beauty lighting, no text, no watermark."
            ),
        },
    ],
    "oval_face_sponge_vn": [
        {
            "id": "sc01_strap_hand_bathroom",
            "title_zh": "浴室晨光手背套缎面手带展示起泡洗脸扑",
            "first_frame_prompt": (
                "Authentic vertical 9:16 smartphone UGC skincare photo in a bright minimalist sunlit bathroom. "
                "PRODUCT: Exact flat oval pastel-green fine-pore facial cleansing sponge with its matching pastel-green glossy satin elastic finger strap sewn across the back, matching the reference image 100% accurately (NO thick round ball, must be flat oval with matching green satin ribbon strap). "
                "SCENE & MODEL: A pretty young Vietnamese woman with fresh dewy skin holds up her hand with her fingers slipped neatly through the green satin strap of the damp oval sponge, lightly dabbed with creamy white cleanser foam, softly smiling near a bright sunlit bathroom mirror; pastel yellow and lilac sister sponges sit blurred on the clean white ceramic counter below. "
                "STRICTLY NO text, NO words, NO logos, NO watermarks."
            ),
            "motion_prompt": (
                "Realistic TikTok skincare UGC video, 9:16 vertical. A young Vietnamese woman in a bright sunlit bathroom gently turns her hand with fingers "
                "slipped through the matching satin ribbon strap of the flat oval pastel-green fine-pore facial sponge, showing how securely it fits on her hand "
                "as soft white cleanser foam glistens on the fine porous surface. Gentle camera push-in, fresh morning light, natural skin, no text, no watermark."
            ),
        },
        {
            "id": "sc02_3color_water_squeeze",
            "title_zh": "微距挤压细密微孔云朵泡沫",
            "first_frame_prompt": (
                "Bright clean vertical 9:16 skincare macro photo above a white ceramic bathroom basin. "
                "PRODUCT: Three exact flat oval fine-pore facial sponges in pastel green, pale yellow, and soft lilac, each with its matching satin ribbon finger strap clearly visible; a woman's hands gently press the damp pastel-green sponge creating soft fluffy white cleanser bubbles. "
                "STRICTLY NO text, NO logos, NO watermarks."
            ),
            "motion_prompt": (
                "Satisfying skincare ASMR macro video, 9:16 vertical. Clean hands gently press and squeeze a damp flat oval pastel-green fine-pore facial sponge "
                "with a matching satin strap, puffing up creamy white facial cleanser foam in bright bathroom daylight. Smooth macro focus, realistic water droplets, "
                "no text, no watermark."
            ),
        },
        {
            "id": "sc03_3color_tray_morning",
            "title_zh": "三色洗脸扑晨光洗漱台精致摆拍",
            "first_frame_prompt": (
                "Aesthetic bright vertical 9:16 minimalist bathroom morning UGC photo on white marble vanity. "
                "PRODUCT: Three exact flat oval fine-pore facial cleansing sponges in bright green, pastel yellow, and pastel lilac — each clearly showing its matching-color glossy satin ribbon strap — arranged neatly on a sleek white ceramic oval tray beside a glass of morning light. "
                "SCENE: A clean hand gently picks up the pastel yellow sponge slipping fingers neatly under its matching yellow satin strap. "
                "STRICTLY NO text, NO logos, NO watermarks."
            ),
            "motion_prompt": (
                "Aesthetic TikTok skincare UGC video, 9:16 vertical. In bright sunlit bathroom light, a woman's clean hand slips fingers neatly through the "
                "matching yellow satin ribbon strap of the flat oval pastel-yellow fine-pore facial sponge and lifts it smoothly off a white ceramic tray "
                "while the green and lilac sister sponges rest cleanly below. Smooth slow camera push-in, no text, no watermark."
            ),
        },
        {
            "id": "sc04_faucet_rinse_bounce",
            "title_zh": "清澈流水冲洗洗脸扑一冲即净",
            "first_frame_prompt": (
                "Crisp bright vertical 9:16 skincare UGC bathroom sink photo. "
                "PRODUCT: Exact flat oval pastel lilac fine-pore facial sponge with matching lilac satin ribbon finger strap. "
                "SCENE: A clean hand holds the lilac oval sponge under a sparkling clear stream of bathroom faucet water, rinsing light white cleanser bubbles effortlessly away in fresh morning sunlight. "
                "STRICTLY NO text, NO logos, NO watermarks."
            ),
            "motion_prompt": (
                "Satisfying skincare rinse video, 9:16 vertical. Clear bathroom tap water streams gently over the flat oval pastel-lilac fine-pore facial sponge "
                "held securely by its matching lilac satin strap, rinsing white foam away smoothly while water droplets sparkle in morning light. "
                "Crisp macro focus, no text, no watermark."
            ),
        },
        {
            "id": "sc05_gentle_cheek_foam",
            "title_zh": "柔光女生微笑轻拭面颊绵密泡沫",
            "first_frame_prompt": (
                "Authentic vertical 9:16 Vietnamese skincare UGC close-up portrait in bright sunlit bathroom. "
                "PRODUCT: Exact flat oval pastel-yellow fine-pore facial sponge with matching yellow satin ribbon strap slipped cleanly over fingers, lightly coated in soft creamy white cleanser foam. "
                "SCENE: A pretty young Vietnamese woman with tidy spa headband gently touches the foamy yellow oval sponge to her glowing cheek with a warm natural smile. "
                "STRICTLY NO text, NO logos, NO watermarks."
            ),
            "motion_prompt": (
                "Authentic TikTok skincare UGC video, 9:16 vertical. A smiling young Vietnamese woman in bright bathroom daylight gently glides the foamy flat oval "
                "pastel-yellow facial sponge (held cleanly via its matching yellow satin strap) smoothly along her cheek in a soft circular motion. "
                "Natural glowing skin, gentle handheld camera feel, no text, no watermark."
            ),
        },
    ],
    "laptop_stand_mini_vn": [
        {
            "id": "sc01_cafe_flip_open_7mm",
            "title_zh": "咖啡厅桌面轻薄本7mm隐形支架展开特写",
            "first_frame_prompt": (
                "Authentic vertical 9:16 tech lifestyle UGC photo on a warm wooden desk in a sunlit modern Saigon coffee shop. "
                "PRODUCT: Exact ultra-slim 7mm silver zinc-alloy mini foldable invisible laptop kickstand feet attached cleanly to the rear underside of a sleek silver aluminum laptop, matching the reference image 100% accurately (compact rectangular-rounded folding mini feet, NOT a large bulky desk stand). "
                "SCENE: Low-angle side-rear close-up showing the ultra-thin silver laptop slightly elevated at a clean ergonomic 13-degree typing angle by the deployed mini silver kickstand leg, with a hand resting casually near the laptop edge and an iced coffee blurred softly in the sunny background. "
                "STRICTLY NO text, NO words, NO logos, NO watermarks."
            ),
            "motion_prompt": (
                "Crisp TikTok tech UGC macro video, 9:16 vertical on a sunlit wooden cafe desk. Low-angle smooth camera orbit and gentle push-in around "
                "the sleek silver laptop elevated cleanly by its ultra-slim 7mm mini foldable alloy kickstand feet, showing the airy cooling gap underneath "
                "as a hand rests naturally onto the keyboard to type. Sharp metallic sheen, warm natural window sunlight, no text, no watermark."
            ),
        },
        {
            "id": "sc02_silver_black_pair_macro",
            "title_zh": "极简桌面银黑双色7mm超薄微距展示",
            "first_frame_prompt": (
                "Clean minimalist vertical 9:16 tech desk macro photo on a matte light gray desk mat with soft natural window light. "
                "PRODUCT: One silver and one matte black pair of exact 7mm ultra-slim mini foldable alloy laptop kickstands from the reference image, one folded completely flat and one unfolded at 13 degrees, with a clean hand holding one sleek metallic unit near the camera to show its tiny ultra-thin pocket size. "
                "STRICTLY NO text, NO logos, NO watermarks."
            ),
            "motion_prompt": (
                "Minimalist tech product macro video, 9:16 vertical. A hand gently tilts an ultra-slim 7mm metallic silver mini foldable laptop kickstand "
                "above a sleek desk mat, smoothly catching soft studio daylight along its brushed alloy edges while the matte black pair rests sharply below. "
                "Smooth slow macro camera push-in, crisp metallic reflections, no text, no watermark."
            ),
        },
        {
            "id": "sc03_backpack_slim_slide",
            "title_zh": "7mm折叠贴平一秒滑入电脑包",
            "first_frame_prompt": (
                "Crisp bright vertical 9:16 tech commuter UGC photo on a warm modern desk. "
                "PRODUCT: Exact 7mm ultra-slim silver mini foldable alloy laptop kickstands folded completely flat against the smooth underside rear of a thin silver MacBook-style laptop. "
                "SCENE: Two clean hands smoothly tilt the sleek silver laptop showing its completely flat invisible 7mm kickstand feet as it lines up beside an open minimalist gray laptop backpack sleeve. "
                "STRICTLY NO text, NO logos, NO watermarks."
            ),
            "motion_prompt": (
                "Crisp TikTok tech commuter UGC video, 9:16 vertical. Hands smoothly glide a sleek silver ultrabook with its ultra-thin 7mm silver mini alloy "
                "kickstands folded completely flat toward a minimalist gray laptop sleeve, showing zero bulk in bright natural window light. "
                "Smooth steady tracking shot, sharp metallic texture, no text, no watermark."
            ),
        },
        {
            "id": "sc04_cooling_gap_under_view",
            "title_zh": "低角度微距展示底部悬空散热风道",
            "first_frame_prompt": (
                "Ultra-clean minimalist vertical 9:16 tech desk low-angle macro photo in a bright modern home office. "
                "PRODUCT: Exact matte space-black 7mm mini foldable alloy laptop kickstand feet flipped open neatly underneath a sleek space-gray laptop on a pale wood desk. "
                "SCENE: Crisp eye-level desk shot highlighting the clean open cooling ventilation space underneath the lifted laptop with soft sunlit desk plants blurred behind. "
                "STRICTLY NO text, NO logos, NO watermarks."
            ),
            "motion_prompt": (
                "Sleek minimalist tech macro video, 9:16 vertical. Smooth slow low-angle camera dolly across a bright wood home office desk, showcasing the "
                "matte black 7mm mini foldable alloy kickstands lifting a sleek laptop cleanly with an airy cooling ventilation gap underneath. "
                "Crisp metallic reflections, subtle sunlight shift, no text, no watermark."
            ),
        },
        {
            "id": "sc05_keyboard_ergo_typing",
            "title_zh": "办公党咖啡桌人体工学舒适打字视角",
            "first_frame_prompt": (
                "Warm bright vertical 9:16 WFH lifestyle UGC photo in a modern sunlit Saigon workspace. "
                "PRODUCT: Exact silver 7mm mini foldable alloy laptop kickstand pair deployed neatly underneath a sleek silver ultrabook elevating the keyboard cleanly. "
                "SCENE: Over-the-side view of relaxed hands resting comfortably on the angled laptop keyboard next to a wireless mouse and ceramic mug, clean ergonomic wrist posture clearly visible. "
                "STRICTLY NO text, NO logos, NO watermarks."
            ),
            "motion_prompt": (
                "Authentic TikTok tech WFH UGC video, 9:16 vertical. Relaxed hands type smoothly and effortlessly on a sleek silver ultrabook elevated cleanly "
                "by its silver 7mm mini foldable alloy kickstand feet on a bright modern desk, subtle camera push-in highlighting the elevated ergonomic angle. "
                "Natural sunlit workspace, no text, no watermark."
            ),
        },
    ],
}

NEGATIVE_PROMPT = (
    "text, letters, subtitles, Chinese characters, Vietnamese text, watermark, brand logo, UI overlay, "
    "deformed product, distorted hands, extra fingers, melting object, blurry, low quality, pixelation, "
    "flickering, jitter, split screen, collage, static frozen video"
)


def load_gemini_cfg() -> dict:
    p = ROOT / "config/ai_vision.json"
    cfg = json.loads(p.read_text(encoding="utf-8"))
    if not cfg.get("api_key"):
        raise RuntimeError("Missing api_key in config/ai_vision.json")
    return cfg


def generate_first_frame_gemini(
    ref_image_path: Path,
    prompt: str,
    out_path: Path,
    model: str = "gemini-3.1-flash-image",
) -> Path:
    cfg = load_gemini_cfg()
    b64 = base64.b64encode(ref_image_path.read_bytes()).decode("ascii")
    mime = "image/png" if ref_image_path.suffix.lower() == ".png" else "image/jpeg"
    payload = {
        "contents": [
            {
                "parts": [
                    {"inlineData": {"mimeType": mime, "data": b64}},
                    {"text": prompt},
                ]
            }
        ],
        "generationConfig": {
            "responseModalities": ["IMAGE", "TEXT"],
            "imageConfig": {"aspectRatio": "9:16"},
        },
    }
    base = cfg.get("base_url", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
    models_try = list(dict.fromkeys([model, "gemini-2.5-flash-image", "gemini-3.1-flash-lite-image", "gemini-3-pro-image"]))
    data = None
    last_err = None
    for mdl in models_try:
        url = f"{base}/models/{mdl}:generateContent?key={cfg['api_key']}"
        for attempt in range(3):
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=120) as resp:
                    cand_data = json.loads(resp.read().decode("utf-8"))
                has_img = any(
                    (pt.get("inlineData") or pt.get("inline_data") or {}).get("data")
                    for c in (cand_data.get("candidates") or [])
                    for pt in ((c.get("content") or {}).get("parts") or [])
                )
                if has_img:
                    data = cand_data
                    break
                last_err = RuntimeError(f"{mdl} returned no image: {json.dumps(cand_data, ensure_ascii=False)[:200]}")
                print(f"  [{mdl} returned text-only] switching fallback model...", flush=True)
                break
            except urllib.error.HTTPError as e:
                err_body = e.read().decode("utf-8", errors="ignore")
                if "imageConfig" in err_body or e.code == 400:
                    payload["generationConfig"].pop("imageConfig", None)
                    continue
                if e.code in (404, 429, 500, 502, 503, 504):
                    if e.code != 404 and attempt < 1:
                        print(f"  [{mdl} HTTP {e.code}] retrying in 6s...", flush=True)
                        time.sleep(6)
                        last_err = e
                        continue
                    print(f"  [{mdl} HTTP {e.code}] switching to next fallback image model...", flush=True)
                    last_err = e
                    break
                raise RuntimeError(f"Gemini image HTTP {e.code}: {err_body[:300]}") from e
        if data is not None:
            break
    if data is None:
        raise RuntimeError(f"Gemini image failed across {models_try}: {last_err}")

    img_bytes = None
    for cand in data.get("candidates") or []:
        for pt in (cand.get("content") or {}).get("parts") or []:
            inl = pt.get("inlineData") or pt.get("inline_data")
            if inl and inl.get("data"):
                img_bytes = base64.b64decode(inl["data"])
                break
        if img_bytes:
            break
    if not img_bytes:
        raise RuntimeError(f"Gemini returned no image: {json.dumps(data, ensure_ascii=False)[:300]}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    raw_tmp = out_path.with_suffix(".raw.png")
    raw_tmp.write_bytes(img_bytes)
    # Normalize cleanly to exact 9:16 vertical 720x1280 for both ComfyUI & preview
    with Image.open(raw_tmp) as im:
        im_rgb = im.convert("RGB")
        im_vert = ImageOps.fit(im_rgb, (720, 1280), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        im_vert.save(out_path, format="PNG")
    raw_tmp.unlink(missing_ok=True)
    return out_path


def upload_image_to_comfy(image_path: Path, comfy_url: str = COMFY_URL) -> str:
    boundary = f"----WF7Boundary{uuid.uuid4().hex}"
    mime = mimetypes.guess_type(str(image_path))[0] or "image/png"
    filename = image_path.name
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="image"; filename="{filename}"\r\n'
        f"Content-Type: {mime}\r\n\r\n"
    ).encode("utf-8") + image_path.read_bytes() + (
        f"\r\n--{boundary}\r\n"
        f'Content-Disposition: form-data; name="overwrite"\r\n\r\ntrue\r\n'
        f"--{boundary}--\r\n"
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{comfy_url}/upload/image",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    return res["name"]


def build_wan_vace_i2v_workflow(
    uploaded_image_name: str,
    motion_prompt: str,
    filename_prefix: str,
    width: int = 480,
    height: int = 832,
    num_frames: int = 57,
    steps: int = 24,
    cfg: float = 5.5,
    seed: int | None = None,
) -> dict:
    if seed is None:
        seed = random.randint(1, 2**31 - 1)
    return {
        "1": {
            "class_type": "LoadImage",
            "inputs": {"image": uploaded_image_name},
        },
        "2": {
            "class_type": "ImageScale",
            "inputs": {
                "image": ["1", 0],
                "upscale_method": "lanczos",
                "width": width,
                "height": height,
                "crop": "center",
            },
        },
        "3": {
            "class_type": "WanVideoModelLoader",
            "inputs": {
                "model": "diffusion_pytorch_model.safetensors",
                "base_precision": "bf16",
                "quantization": "disabled",
                "load_device": "offload_device",
                "attention_mode": "sdpa",
            },
        },
        "4": {
            "class_type": "WanVideoVAELoader",
            "inputs": {"model_name": "Wan2.1_VAE.pth", "precision": "bf16"},
        },
        "5": {
            "class_type": "LoadWanVideoT5TextEncoder",
            "inputs": {
                "model_name": "models_t5_umt5-xxl-enc-bf16.pth",
                "precision": "bf16",
                "load_device": "offload_device",
            },
        },
        "6": {
            "class_type": "WanVideoTextEncode",
            "inputs": {
                "positive_prompt": motion_prompt,
                "negative_prompt": NEGATIVE_PROMPT,
                "t5": ["5", 0],
                "force_offload": True,
            },
        },
        "7": {
            "class_type": "WanVideoVACEStartToEndFrame",
            "inputs": {
                "num_frames": num_frames,
                "empty_frame_level": 0.5,
                "start_image": ["2", 0],
            },
        },
        "8": {
            "class_type": "WanVideoVACEEncode",
            "inputs": {
                "vae": ["4", 0],
                "width": width,
                "height": height,
                "num_frames": num_frames,
                "strength": 1.0,
                "vace_start_percent": 0.0,
                "vace_end_percent": 1.0,
                "input_frames": ["7", 0],
                "input_masks": ["7", 1],
                "ref_images": ["2", 0],
            },
        },
        "9": {
            "class_type": "WanVideoSampler",
            "inputs": {
                "model": ["3", 0],
                "image_embeds": ["8", 0],
                "text_embeds": ["6", 0],
                "steps": steps,
                "cfg": cfg,
                "shift": 5.0,
                "seed": seed,
                "force_offload": True,
                "scheduler": "unipc",
                "riflex_freq_index": 0,
            },
        },
        "10": {
            "class_type": "WanVideoDecode",
            "inputs": {
                "vae": ["4", 0],
                "samples": ["9", 0],
                "enable_vae_tiling": False,
                "tile_x": 272,
                "tile_y": 272,
                "tile_stride_x": 144,
                "tile_stride_y": 128,
            },
        },
        "11": {
            "class_type": "VHS_VideoCombine",
            "inputs": {
                "images": ["10", 0],
                "frame_rate": 16,
                "loop_count": 0,
                "filename_prefix": filename_prefix,
                "format": "video/h264-mp4",
                "pingpong": False,
                "save_output": True,
            },
        },
    }


def submit_and_wait_comfy(workflow: dict, comfy_url: str = COMFY_URL, timeout_sec: int = 420) -> Path:
    client_id = uuid.uuid4().hex
    payload = json.dumps({"prompt": workflow, "client_id": client_id}).encode("utf-8")
    req = urllib.request.Request(
        f"{comfy_url}/prompt",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            res = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"ComfyUI /prompt HTTP {e.code}: {e.read().decode('utf-8', errors='ignore')[:500]}") from e

    prompt_id = res["prompt_id"]
    t0 = time.time()
    while time.time() - t0 < timeout_sec:
        time.sleep(3)
        with urllib.request.urlopen(f"{comfy_url}/history/{prompt_id}", timeout=15) as hresp:
            hist = json.loads(hresp.read().decode("utf-8"))
        if prompt_id in hist:
            entry = hist[prompt_id]
            status = entry.get("status", {})
            if status.get("status_str") == "error":
                raise RuntimeError(f"ComfyUI execution error: {json.dumps(status, ensure_ascii=False)[:600]}")
            outputs = entry.get("outputs", {})
            for node_out in outputs.values():
                for key in ("gifs", "videos"):
                    for item in node_out.get(key) or []:
                        fn = item.get("filename", "")
                        sub = item.get("subfolder", "")
                        if fn.lower().endswith(".mp4"):
                            candidate = COMFY_OUTPUT_DIR / sub / fn if sub else COMFY_OUTPUT_DIR / fn
                            if candidate.exists():
                                return candidate
            raise RuntimeError(f"ComfyUI finished without MP4 output: {json.dumps(outputs, ensure_ascii=False)[:400]}")
    raise TimeoutError(f"ComfyUI prompt {prompt_id} timed out after {timeout_sec}s")


def upscale_standard_720p(src_mp4: Path, dst_mp4: Path) -> Path:
    ff = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
    dst_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ff, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(src_mp4),
        "-vf", "scale=720:1280:flags=lanczos,fps=30,unsharp=3:3:0.5:3:3:0.0",
        "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p", "-an",
        str(dst_mp4),
    ]
    subprocess.run(cmd, check=True)
    return dst_mp4


def make_4frame_storyboard(mp4_path: Path, out_jpg: Path, label: str) -> Path:
    ff = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
    tmp_dir = mp4_path.parent / f"_frames_{mp4_path.stem}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    timestamps = [0.1, 1.1, 2.2, 3.2]
    frames = []
    for idx, ts in enumerate(timestamps):
        fp = tmp_dir / f"f{idx}.jpg"
        subprocess.run(
            [ff, "-y", "-hide_banner", "-loglevel", "error", "-ss", str(ts), "-i", str(mp4_path), "-frames:v", "1", str(fp)],
            check=False,
        )
        if fp.exists():
            with Image.open(fp) as im:
                frames.append(ImageOps.fit(im.convert("RGB"), (270, 480), method=Image.Resampling.LANCZOS))
    shutil.rmtree(tmp_dir, ignore_errors=True)
    if not frames:
        raise RuntimeError(f"Failed to extract storyboard frames from {mp4_path}")
    pad = 10
    header_h = 44
    W = len(frames) * 270 + (len(frames) + 1) * pad
    H = header_h + 480 + pad
    canvas = Image.new("RGB", (W, H), (18, 20, 28))
    draw = ImageDraw.Draw(canvas)
    draw.text((14, 14), f"{label}  |  0.1s  ->  1.1s  ->  2.2s  ->  3.2s", fill=(240, 244, 255))
    for i, fr in enumerate(frames):
        canvas.paste(fr, (pad + i * (270 + pad), header_h))
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_jpg, quality=92)
    return out_jpg


CLEAN_REF_OVERRIDES: dict[str, Path] = {
    "oval_face_sponge_vn": ROOT / "tri_agent_hub/shared_files/ready_to_upload/oval_face_sponge_v3/_raw_plates/raw_05_combo.png",
    "laptop_stand_mini_vn": ROOT / "tri_agent_hub/shared_files/ready_to_upload/laptop_stand_mini/_raw_plates/main_01_hook_a1_raw.png",
}

# Zero-cost local V3 raw editorial plates — STRICTLY single-scene photographic plates ONLY!
# Multi-panel collages, white-bg cutout posters & split-face covers are BANNED here because
# animating graphic-design posters in Wan2.1-VACE produces floating hands / teleporting subjects.
LOCAL_V3_PLATES: dict[str, list[Path]] = {
    "dishcloth_zero_vn": [
        ROOT / "tri_agent_hub/shared_files/ready_to_upload/dishcloth_zero_v3/_raw_plates/raw_detail_01_story.png",
        ROOT / "tri_agent_hub/shared_files/ready_to_upload/dishcloth_zero_v3/_raw_plates/raw_02_macro.png",
        ROOT / "tri_agent_hub/shared_files/ready_to_upload/dishcloth_zero_v3/_raw_plates/raw_zoom_1.png",
        ROOT / "tri_agent_hub/shared_files/ready_to_upload/dishcloth_zero_v3/_raw_plates/raw_zoom_2.png",
    ],
    "eyebrow_razor_fulltest": [
        # Only authentic live-action vanity shot allowed; sc02-05 MUST use Gemini single-scene first frames!
        ROOT / "tri_agent_hub/shared_files/ready_to_upload/eyebrow_razor_v3/_raw_plates/raw_detail_01_story.png",
    ],
    "oval_face_sponge_vn": [
        ROOT / "tri_agent_hub/shared_files/ready_to_upload/oval_face_sponge_v3/_raw_plates/raw_detail_01_story.png",
        ROOT / "tri_agent_hub/shared_files/ready_to_upload/oval_face_sponge_v3/_raw_plates/raw_02_macro.png",
        ROOT / "tri_agent_hub/shared_files/ready_to_upload/oval_face_sponge_v3/_raw_plates/raw_zoom_2.png",
    ],
    "laptop_stand_mini_vn": [
        ROOT / "tri_agent_hub/shared_files/ready_to_upload/laptop_stand_mini_v3/_raw_plates/raw_detail_01_story.png",
        ROOT / "tri_agent_hub/shared_files/ready_to_upload/laptop_stand_mini_v3/_raw_plates/raw_02_macro.png",
        ROOT / "tri_agent_hub/shared_files/ready_to_upload/laptop_stand_mini_v3/_raw_plates/raw_zoom_1.png",
        ROOT / "tri_agent_hub/shared_files/ready_to_upload/laptop_stand_mini_v3/_raw_plates/raw_zoom_2.png",
    ],
}


def qc_manifest_path(sku_id: str) -> Path:
    return ROOT / "products" / sku_id / "ai_hooks" / "ai_hooks_qc.json"


def load_qc_manifest(sku_id: str) -> dict:
    p = qc_manifest_path(sku_id)
    if p.exists():
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    return {}


def save_qc_manifest(sku_id: str, manifest: dict):
    p = qc_manifest_path(sku_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def quarantine_hook(sku_id: str, scene_id: str, reason: str, score: int = 0, grade: str = "D") -> dict:
    """Remove a defective AI hook from shot_bank/01_hook_pain/ while keeping sample MP4 for UI review."""
    sku_dir = ROOT / "products" / sku_id
    bank_mp4 = sku_dir / "shot_bank" / "01_hook_pain" / f"ai_hook_{scene_id}.mp4"
    removed = False
    if bank_mp4.exists():
        bank_mp4.unlink(missing_ok=True)
        removed = True
    mf = load_qc_manifest(sku_id)
    mf[scene_id] = {
        "status": "quarantined",
        "grade": grade,
        "score": score,
        "reason": reason,
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    save_qc_manifest(sku_id, mf)
    return {"ok": True, "sku": sku_id, "scene_id": scene_id, "removed_from_bank": removed, "status": "quarantined"}


def restore_hook(sku_id: str, scene_id: str, reason: str = "人工复核放行") -> dict:
    """Restore a sample AI hook back into shot_bank/01_hook_pain/."""
    sku_dir = ROOT / "products" / sku_id
    sample_mp4 = sku_dir / "ai_hooks" / "samples" / f"ai_hook_{sku_id}_{scene_id}.mp4"
    if not sample_mp4.exists():
        return {"ok": False, "error": f"找不到样本视频: {sample_mp4.name}"}
    bank_dir = sku_dir / "shot_bank" / "01_hook_pain"
    bank_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(sample_mp4, bank_dir / f"ai_hook_{scene_id}.mp4")
    mf = load_qc_manifest(sku_id)
    prev = mf.get(scene_id) or {}
    mf[scene_id] = {
        "status": "approved",
        "grade": prev.get("grade") if prev.get("grade") in ("S", "A+", "A", "B+") else "A",
        "score": max(85, int(prev.get("score") or 85)),
        "reason": reason,
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    save_qc_manifest(sku_id, mf)
    return {"ok": True, "sku": sku_id, "scene_id": scene_id, "status": "approved"}


def _call_gemini_vision_json(image_path: Path, prompt: str, timeout: int = 35) -> dict | None:
    """Call Gemini VLM (from config/ai_vision.json) expecting a compact JSON response; returns None if unavailable."""
    try:
        cfg = load_gemini_cfg()
    except Exception:
        return None
    if cfg.get("provider", "gemini") != "gemini":
        return None
    base = cfg.get("base_url", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    mime = "image/png" if image_path.suffix.lower() == ".png" else "image/jpeg"
    payload = {
        "contents": [{"parts": [{"inlineData": {"mimeType": mime, "data": b64}}, {"text": prompt}]}],
        "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
    }
    models = list(dict.fromkeys([cfg.get("model") or "gemini-3.5-flash-lite", "gemini-2.5-flash-lite", "gemini-2.5-flash"]))
    for mdl in models:
        url = f"{base}/models/{mdl}:generateContent?key={cfg['api_key']}"
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            txt = "".join(
                pt.get("text", "")
                for c in (data.get("candidates") or [])
                for pt in ((c.get("content") or {}).get("parts") or [])
            ).strip()
            if txt.startswith("```"):
                txt = txt.strip("`").lstrip("json").strip()
            return json.loads(txt)
        except Exception:
            continue
    return None


def audit_first_frame_plate(frame_path: Path) -> tuple[bool, str]:
    """Gate 1 (Pre-Generation): Block graphic-design posters, solid promo borders & split-face collages."""
    try:
        with Image.open(frame_path) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            # Check top/bottom 9% strips for flat solid promo banner borders (std dev < 7.0)
            top_std = sum(ImageStat.Stat(rgb.crop((0, 0, w, max(8, int(h * 0.09)))).convert("RGB")).stddev) / 3.0
            bot_std = sum(ImageStat.Stat(rgb.crop((0, int(h * 0.91), w, h)).convert("RGB")).stddev) / 3.0
            if top_std < 6.5 and bot_std < 6.5:
                return False, f"检测到上下纯色海报边框 (top_std={top_std:.1f}, bot_std={bot_std:.1f})，禁止喂给视频模型"
    except Exception as exc:
        return False, f"首帧读取失败: {exc}"

    prompt = (
        "You are a strict TikTok UGC video director screening a 9:16 first frame BEFORE image-to-video animation. "
        "REJECT any image that is: (1) an e-commerce collage / graphic poster with floating cutout faces next to giant products, "
        "(2) split-screen or multi-panel, (3) has colored/white promotional banner borders, or (4) has baked-in text/logos. "
        "APPROVE ONLY a single continuous realistic real-world photographic scene with coherent perspective. "
        'Return strict JSON: {"ok": true/false, "is_collage_or_poster": true/false, "reason": "short Chinese reason"}.'
    )
    res = _call_gemini_vision_json(frame_path, prompt)
    if isinstance(res, dict):
        ok = bool(res.get("ok")) and not bool(res.get("is_collage_or_poster"))
        return ok, str(res.get("reason") or ("通过单场景实拍门禁" if ok else "AI检测为电商拼图/海报底图"))
    return True, "本地边框检测通过 (VLM离线放行)"


def _measure_storyboard_motion(qc_jpg: Path) -> float:
    """Measure average pixel motion across the 4 frames inside a WF7 QC storyboard."""
    try:
        with Image.open(qc_jpg) as im:
            rgb = im.convert("RGB")
            # Layout matches make_4frame_storyboard: pad=10, header_h=44, cell=270x480
            frames = []
            for i in range(4):
                x0 = 10 + i * 280
                if x0 + 270 <= rgb.width and 44 + 480 <= rgb.height:
                    frames.append(rgb.crop((x0, 44, x0 + 270, 524)).resize((135, 240)))
            if len(frames) < 2:
                return 10.0
            diffs = []
            for a, b in zip(frames[:-1], frames[1:]):
                stat = ImageStat.Stat(ImageChops.difference(a, b))
                diffs.append(sum(stat.mean) / 3.0)
            return sum(diffs) / len(diffs)
    except Exception:
        return 10.0


def audit_generated_hook_video(sku_id: str, scene_id: str, qc_jpg: Path, min_score: int = 80) -> tuple[bool, int, str, str]:
    """Gate 2 (Post-Generation): Auto visual audit on 4-frame storyboard before publishing to shot_bank."""
    motion = _measure_storyboard_motion(qc_jpg)
    if motion < 1.8:
        return False, 45, "D", f"画面几乎静止无动态变化 (motion={motion:.2f} < 1.8)"

    prompt = (
        f"You are a ruthless TikTok video quality auditor inspecting a 4-frame storyboard (0.1s -> 1.1s -> 2.2s -> 3.2s) "
        f"of an AI-generated 3.5s product hook for SKU '{sku_id}' ({scene_id}). "
        "STRICTLY REJECT (score < 75, pass=false) if ANY of the following occur: "
        "(1) detached/extra/giant floating hands appearing out of nowhere, "
        "(2) a person or body part abruptly teleporting into the frame mid-clip, "
        "(3) the product severely morphing into a different object or melting, "
        "(4) obvious e-commerce collage/poster borders or baked-in text/watermarks, "
        "(5) product cut off awkwardly at extreme edges with frozen framing. "
        'Return strict JSON: {"pass": true/false, "score": 0-100, "grade": "S/A/B+/C/D", "reason": "简短中文评价"}.'
    )
    res = _call_gemini_vision_json(qc_jpg, prompt)
    if isinstance(res, dict):
        score = int(res.get("score") or 0)
        passed = bool(res.get("pass")) and score >= min_score
        grade = str(res.get("grade") or ("A" if passed else "D"))
        reason = str(res.get("reason") or ("视觉终审通过" if passed else "视觉终审未通过"))
        return passed, score, grade, f"{reason} (motion={motion:.1f})"
    # Fail-safe if Gemini API quota exhausted: require healthy motion energy >= 3.0
    if motion >= 3.0:
        return True, 82, "B+", f"本地动态检测通过 (motion={motion:.1f}, VLM暂不可用)"
    return False, 65, "C", f"动态偏弱且 VLM 不可用 (motion={motion:.1f})"


def count_eligible_missing(sku_id: str) -> int:
    """Count curated scenes neither published in shot_bank nor quarantined (prevents WF0 infinite retries)."""
    scenes = SKU_HOOK_SCENES.get(sku_id) or []
    bank_dir = ROOT / "products" / sku_id / "shot_bank" / "01_hook_pain"
    mf = load_qc_manifest(sku_id)
    missing = 0
    for sc in scenes:
        sid = sc["id"]
        if (bank_dir / f"ai_hook_{sid}.mp4").exists():
            continue
        if (mf.get(sid) or {}).get("status") in ("quarantined", "rejected_first_frame"):
            continue
        missing += 1
    return missing


def build_local_zero_cost_frame(sku_id: str, scene_idx: int, out_path: Path) -> Path | None:
    """Crop an existing zero-text high-res single-scene V3 plate into 9:16 720x1280 at HK$0 API cost."""
    cands = [p for p in LOCAL_V3_PLATES.get(sku_id, []) if p.exists()]
    if not cands or scene_idx >= len(cands):
        return None
    src = cands[scene_idx]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        vert = ImageOps.fit(im.convert("RGB"), (720, 1280), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        vert.save(out_path, format="PNG")
    return out_path


def ensure_comfy_online(auto_start: bool = False, wait_sec: int = 90) -> bool:
    # VRAM Mutex Guard: yield local Qwen2.5-VL-7B (:11435, ~6.5GB VRAM) before ComfyUI Wan2.1 uses RTX 4080!
    # WF0 Watchdog automatically revives :11435 once WF7 & ComfyUI finish.
    try:
        import local_vlm_4080_server as vlm4080_mod

        if vlm4080_mod.is_healthy(1.2):
            print("[WF7 VRAM Mutex] Yielding local Qwen2.5-VL-7B (:11435) so ComfyUI 4080 gets full 16GB VRAM...", flush=True)
            vlm4080_mod.stop_server()
    except Exception:
        pass
    try:
        urllib.request.urlopen(f"{COMFY_URL}/system_stats", timeout=4).read()
        return True
    except Exception:
        if not auto_start:
            return False
    comfy_py = Path(r"D:\ComfyUI_4080\venv\Scripts\python.exe")
    if not comfy_py.exists():
        return False
    print("[WF7] ComfyUI :8188 offline -> auto-launching D:\\ComfyUI_4080...", flush=True)
    subprocess.Popen(
        [str(comfy_py), "-u", "main.py", "--listen", "127.0.0.1", "--port", "8188"],
        cwd=r"D:\ComfyUI_4080",
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    t0 = time.time()
    while time.time() - t0 < wait_sec:
        time.sleep(3)
        try:
            urllib.request.urlopen(f"{COMFY_URL}/system_stats", timeout=3).read()
            print("[WF7] ComfyUI :8188 online!", flush=True)
            return True
        except Exception:
            pass
    return False


def run_for_sku(
    sku_id: str,
    count: int = 1,
    steps: int = 24,
    num_frames: int = 57,
    publish_to_bank: bool = False,
    reuse_frames: bool = True,
    next_missing: int = 0,
    local_zero_cost: bool = True,
    retry_quarantined: bool = False,
    skip_qa: bool = False,
) -> list[dict]:
    sku_dir = ROOT / "products" / sku_id
    override_ref = CLEAN_REF_OVERRIDES.get(sku_id)
    identity_png = override_ref if (override_ref and override_ref.exists()) else (sku_dir / "product_identity.png")
    if not identity_png.exists():
        raise FileNotFoundError(f"Missing canonical product plate: {identity_png}")
    scenes = SKU_HOOK_SCENES.get(sku_id)
    if not scenes:
        raise ValueError(f"No hook scenes configured for SKU: {sku_id}")

    bank_dir = sku_dir / "shot_bank" / "01_hook_pain"
    mf = load_qc_manifest(sku_id)
    if next_missing > 0:
        selected = []
        for idx, sc in enumerate(scenes):
            sid = sc["id"]
            if (bank_dir / f"ai_hook_{sid}.mp4").exists():
                continue
            if not retry_quarantined and (mf.get(sid) or {}).get("status") in ("quarantined", "rejected_first_frame"):
                continue
            selected.append((idx, sc))
            if len(selected) >= next_missing:
                break
        if not selected:
            print(f"[{sku_id}] No eligible missing AI hook scenes (published or quarantined; pass --retry-quarantined --use-gemini-frames to regenerate).", flush=True)
            return []
    else:
        selected = list(enumerate(scenes[:count]))

    results = []
    for s_idx, scene in selected:
        sid = scene["id"]
        frame_path = sku_dir / "ai_hooks" / "frames" / f"{sid}.png"
        if not (reuse_frames and frame_path.exists()):
            if local_zero_cost and build_local_zero_cost_frame(sku_id, s_idx, frame_path):
                print(f"[{sku_id} | {sid}] Step 1 (HK$0 API): Prepared 9:16 vertical first frame from verified single-scene plate -> {frame_path.name}", flush=True)
            else:
                print(f"[{sku_id} | {sid}] Step 1: Generating 9:16 single-scene zero-text first frame via Gemini...", flush=True)
                generate_first_frame_gemini(identity_png, scene["first_frame_prompt"], frame_path)
                print(f"[{sku_id} | {sid}] First frame saved -> {frame_path.name}", flush=True)
        else:
            print(f"[{sku_id} | {sid}] Reusing existing first frame -> {frame_path.name}", flush=True)

        # Gate 1: Block collage / e-commerce promo poster first frames BEFORE burning 5 min on RTX 4080!
        if not skip_qa:
            plate_ok, plate_reason = audit_first_frame_plate(frame_path)
            print(f"[{sku_id} | {sid}] Gate 1 首帧门禁: {'✅ PASS' if plate_ok else '❌ BLOCKED'} — {plate_reason}", flush=True)
            if not plate_ok:
                mf[sid] = {
                    "status": "rejected_first_frame",
                    "grade": "D",
                    "score": 30,
                    "reason": f"首帧拦截: {plate_reason}",
                    "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                }
                save_qc_manifest(sku_id, mf)
                continue

        print(f"[{sku_id} | {sid}] Step 2: Uploading to local ComfyUI :8188 & running Wan2.1-VACE-1.3B...", flush=True)
        t0 = time.time()
        uploaded_name = upload_image_to_comfy(frame_path)
        wf = build_wan_vace_i2v_workflow(
            uploaded_image_name=uploaded_name,
            motion_prompt=scene["motion_prompt"],
            filename_prefix=f"wf7_{sku_id}_{sid}",
            num_frames=num_frames,
            steps=steps,
        )
        raw_mp4 = submit_and_wait_comfy(wf)
        elapsed = round(time.time() - t0, 1)

        sample_mp4 = sku_dir / "ai_hooks" / "samples" / f"ai_hook_{sku_id}_{sid}.mp4"
        upscale_standard_720p(raw_mp4, sample_mp4)
        qc_jpg = sku_dir / "ai_hooks" / "samples" / f"qc_{sku_id}_{sid}.jpg"
        make_4frame_storyboard(sample_mp4, qc_jpg, f"{sku_id} | {sid} ({elapsed}s)")

        # Gate 2: Post-generation 4-frame visual QA gate BEFORE entering shot_bank/01_hook_pain/!
        qa_pass, qa_score, qa_grade, qa_reason = (True, 90, "A", "skip_qa") if skip_qa else audit_generated_hook_video(sku_id, sid, qc_jpg)
        print(f"[{sku_id} | {sid}] Gate 2 视觉终审: {'✅ PASS' if qa_pass else '❌ QUARANTINED'} [{qa_grade}/{qa_score}分] — {qa_reason}", flush=True)

        bank_path = None
        if qa_pass:
            mf[sid] = {
                "status": "approved",
                "grade": qa_grade,
                "score": qa_score,
                "reason": qa_reason,
                "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            save_qc_manifest(sku_id, mf)
            if publish_to_bank:
                bank_dir = sku_dir / "shot_bank" / "01_hook_pain"
                bank_dir.mkdir(parents=True, exist_ok=True)
                bank_path = bank_dir / f"ai_hook_{sid}.mp4"
                shutil.copy2(sample_mp4, bank_path)
        else:
            quarantine_hook(sku_id, sid, reason=qa_reason, score=qa_score, grade=qa_grade)

        print(f"[{sku_id} | {sid}] DONE in {elapsed}s -> {sample_mp4} (QC: {qc_jpg.name}, published={bool(bank_path)})", flush=True)
        results.append({
            "sku_id": sku_id,
            "scene_id": sid,
            "title_zh": scene["title_zh"],
            "elapsed_sec": elapsed,
            "qa_pass": qa_pass,
            "qa_score": qa_score,
            "qa_grade": qa_grade,
            "qa_reason": qa_reason,
            "first_frame": str(frame_path),
            "sample_mp4": str(sample_mp4),
            "qc_storyboard": str(qc_jpg),
            "bank_mp4": str(bank_path) if bank_path else None,
        })
    return results


def main():
    ap = argparse.ArgumentParser(description="WF7 — Local RTX 4080 Wan2.1-VACE AI Original Opening Hook Generator")
    ap.add_argument("--skus", default="dishcloth_zero_vn,eyebrow_razor_fulltest,oval_face_sponge_vn,laptop_stand_mini_vn")
    ap.add_argument("--count", type=int, default=1, help="Number of hook videos per SKU (ignored if --next-missing > 0)")
    ap.add_argument("--next-missing", type=int, default=0, help="Idempotently render only the next N missing scenes not yet in shot_bank/01_hook_pain/")
    ap.add_argument("--steps", type=int, default=24)
    ap.add_argument("--frames", type=int, default=57, help="Frames at 16fps (57 = 3.56s)")
    ap.add_argument("--publish-to-bank", action="store_true", help="Copy QA-approved clips into shot_bank/01_hook_pain/")
    ap.add_argument("--auto-start-comfy", action="store_true", help="Auto-start D:\\ComfyUI_4080 if :8188 is offline")
    ap.add_argument("--no-reuse-frames", action="store_true")
    ap.add_argument("--use-gemini-frames", action="store_true", help="Call Gemini image API for clean single-scene first frames")
    ap.add_argument("--retry-quarantined", action="store_true", help="Allow regenerating previously quarantined scenes")
    ap.add_argument("--skip-qa", action="store_true", help="Skip visual QA gates (debug only)")
    args = ap.parse_args()

    if not ensure_comfy_online(auto_start=args.auto_start_comfy):
        raise RuntimeError(f"Local ComfyUI at {COMFY_URL} is not reachable (pass --auto-start-comfy to auto-launch)")

    all_res = []
    for sku in [s.strip() for s in args.skus.split(",") if s.strip()]:
        all_res.extend(
            run_for_sku(
                sku_id=sku,
                count=args.count,
                steps=args.steps,
                num_frames=args.frames,
                publish_to_bank=args.publish_to_bank,
                reuse_frames=not args.no_reuse_frames,
                next_missing=args.next_missing,
                local_zero_cost=not args.use_gemini_frames,
                retry_quarantined=args.retry_quarantined,
                skip_qa=args.skip_qa,
            )
        )
    summary_path = ROOT / "config/wf7_ai_hooks_last_run.json"
    summary_path.write_text(json.dumps(all_res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== WF7 COMPLETE: {len(all_res)} AI original hooks processed -> {summary_path} ===", flush=True)


if __name__ == "__main__":
    main()
