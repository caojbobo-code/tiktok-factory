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
from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parent.parent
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
    url = f"{base}/models/{model}:generateContent?key={cfg['api_key']}"
    data = None
    last_err = None
    for attempt in range(4):
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                break
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")
            if "imageConfig" in err_body or e.code == 400:
                payload["generationConfig"].pop("imageConfig", None)
                continue
            if e.code in (429, 500, 502, 503, 504) and attempt < 3:
                wait_s = 6 * (attempt + 1)
                print(f"  [Gemini transient HTTP {e.code}] retrying in {wait_s}s ({attempt+1}/3)...", flush=True)
                time.sleep(wait_s)
                last_err = e
                continue
            raise RuntimeError(f"Gemini image HTTP {e.code}: {err_body[:300]}") from e
    if data is None:
        raise RuntimeError(f"Gemini image failed after retries: {last_err}")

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


def run_for_sku(
    sku_id: str,
    count: int = 1,
    steps: int = 24,
    num_frames: int = 57,
    publish_to_bank: bool = False,
    reuse_frames: bool = True,
) -> list[dict]:
    sku_dir = ROOT / "products" / sku_id
    identity_png = sku_dir / "product_identity.png"
    if not identity_png.exists():
        raise FileNotFoundError(f"Missing canonical product plate: {identity_png}")
    scenes = SKU_HOOK_SCENES.get(sku_id)
    if not scenes:
        raise ValueError(f"No hook scenes configured for SKU: {sku_id}")

    results = []
    for scene in scenes[:count]:
        sid = scene["id"]
        frame_path = sku_dir / "ai_hooks" / "frames" / f"{sid}.png"
        if not (reuse_frames and frame_path.exists()):
            print(f"[{sku_id} | {sid}] Step 1: Generating 9:16 zero-text first frame via Gemini...", flush=True)
            generate_first_frame_gemini(identity_png, scene["first_frame_prompt"], frame_path)
            print(f"[{sku_id} | {sid}] First frame saved -> {frame_path.name}", flush=True)
        else:
            print(f"[{sku_id} | {sid}] Reusing existing first frame -> {frame_path.name}", flush=True)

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

        bank_path = None
        if publish_to_bank:
            bank_dir = sku_dir / "shot_bank" / "01_hook_pain"
            bank_dir.mkdir(parents=True, exist_ok=True)
            bank_path = bank_dir / f"ai_hook_{sid}.mp4"
            shutil.copy2(sample_mp4, bank_path)

        print(f"[{sku_id} | {sid}] DONE in {elapsed}s -> {sample_mp4} (QC: {qc_jpg.name})", flush=True)
        results.append({
            "sku_id": sku_id,
            "scene_id": sid,
            "title_zh": scene["title_zh"],
            "elapsed_sec": elapsed,
            "first_frame": str(frame_path),
            "sample_mp4": str(sample_mp4),
            "qc_storyboard": str(qc_jpg),
            "bank_mp4": str(bank_path) if bank_path else None,
        })
    return results


def main():
    ap = argparse.ArgumentParser(description="WF7 — Local RTX 4080 Wan2.1-VACE AI Original Opening Hook Generator")
    ap.add_argument("--skus", default="dishcloth_zero_vn,eyebrow_razor_fulltest,oval_face_sponge_vn,laptop_stand_mini_vn")
    ap.add_argument("--count", type=int, default=1, help="Number of hook videos per SKU")
    ap.add_argument("--steps", type=int, default=24)
    ap.add_argument("--frames", type=int, default=57, help="Frames at 16fps (57 = 3.56s)")
    ap.add_argument("--publish-to-bank", action="store_true", help="Copy finished clips into shot_bank/01_hook_pain/")
    ap.add_argument("--no-reuse-frames", action="store_true")
    args = ap.parse_args()

    # Quick health check on ComfyUI :8188
    try:
        urllib.request.urlopen(f"{COMFY_URL}/system_stats", timeout=5).read()
    except Exception as exc:
        raise RuntimeError(f"Local ComfyUI at {COMFY_URL} is not reachable: {exc}") from exc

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
            )
        )
    summary_path = ROOT / "config/wf7_ai_hooks_last_run.json"
    summary_path.write_text(json.dumps(all_res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== WF7 COMPLETE: {len(all_res)} AI original hooks generated -> {summary_path} ===", flush=True)


if __name__ == "__main__":
    main()
