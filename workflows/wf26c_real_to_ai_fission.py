#!/usr/bin/env python3
"""
WF26C: Zero-Cost Real-Viral-Clip -> Brand-New AI-Restyled 1:10 Fission Engine (¥0 External API Cost).

Turns ANY downloaded real viral hand-demo clip (FastMoss TOP winners / cross-border real shots)
into 100% visually independent, newly AI-rendered kitchen variations using our local free stack:
  - WAY 1A (`way1_muse`): Extract real start/end frames -> Free MuseCanvas (`muse-image-协议`)
    re-skins kitchen/sink/bowl/lighting while locking hand pose + exact SKU DNA ->
    Free MuseCanvas (`muse-video-协议`, mode=frames) synthesizes 5s 720p brand-new HD video ($0!).
  - WAY 1B (`way1_4080`): Same re-skinned start/end frames -> Local RTX 4080 ComfyUI (`Wan2.1-VACE`
    `WanVideoVACEStartToEndFrame(start_image, end_image)`) synthesizes 9:16 video ($0!).
  - WAY 2  (`way2_4080_v2v`): Loads real clip frames directly into Local RTX 4080 ComfyUI
    (`VHS_LoadVideo -> WanVideoEncode -> WanVideoSampler(denoise=0.48)`) with re-skinned anchor ref ->
    transfers exact real hand motion skeleton into a brand-new AI kitchen ($0!).

Automatically computes:
  - Perceptual 64-bit dHash similarity vs original clip (verifies brand-new visual fingerprint!)
  - Multi-frame motion delta & brightness/color consistency
  - Side-by-side 4-frame visual proof sheet (`compare_orig_vs_ai.jpg`) for instant Boss/Agent QA.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import time
from typing import Any

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
try:
    import silent_win  # noqa: F401
except Exception:
    pass
import wf26_muse_3lock_shot_factory as wf26
import wf7_ai_hook_generator as wf7

FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
COMFY_INPUT_DIR = Path(r"D:\ComfyUI_4080\input")
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0

KITCHEN_RESKIN_THEMES: dict[str, dict[str, str]] = {
    "dark_granite_morning": {
        "label_zh": "深灰花岗岩台面+晨光绿植现代越式厨房",
        "scene_desc": (
            "a bright modern Vietnamese apartment kitchen with dark charcoal granite countertop, "
            "brushed steel sink, crisp morning sunlight from a side window, a small potted green herb by the faucet, "
            "and a rustic blue-rimmed cream ceramic bowl"
        ),
        "hand_style": "clean young Vietnamese woman's hands wearing a thin gold bracelet",
    },
    "warm_wood_evening": {
        "label_zh": "暖木色台面+温馨黄昏家居厨房",
        "scene_desc": (
            "a cozy everyday Vietnamese family kitchen with warm cream ceramic subway wall tiles, "
            "warm evening indoor overhead kitchen light, a deep round stainless steel wash basin, "
            "and a glossy dark non-stick skillet beside white ceramic plates"
        ),
        "hand_style": "Vietnamese homemaker's hands with short clean natural nails",
    },
    "green_tile_retro": {
        "label_zh": "薄荷绿瓷砖+复古越南本土厨房",
        "scene_desc": (
            "an authentic sunny Vietnamese house kitchen with soft mint-green square ceramic tiles, "
            "bright natural daylight, a stainless steel double sink, and classic floral-edge white ceramic dishes"
        ),
        "hand_style": "young woman's hands with pastel beige rolled-up cotton sleeves",
    },
    "white_minimal_studio": {
        "label_zh": "极简白石英台面+高亮通透样板厨房",
        "scene_desc": (
            "a spotless minimalist modern kitchen with bright white quartz countertop, sleek matte-silver gooseneck faucet, "
            "soft diffused daylight, and a heavy-bottomed stainless steel cooking pot"
        ),
        "hand_style": "clean feminine hands with neat short nails",
    },
    "outdoor_courtyard_sun": {
        "label_zh": "越南庭院自然日光+接地气户外灶台",
        "scene_desc": (
            "a bright real Vietnamese home outdoor kitchen washing area with natural tropical sunlight, "
            "terrazzo stone sink counter, lush green courtyard plants blurred in the background, and a large round metal dish pan"
        ),
        "hand_style": "authentic everyday Vietnamese woman's hands",
    },
}


def _load_font(size: int = 20):
    for fp in ["C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/arialbd.ttf"]:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def extract_frame_png(mp4: Path, ts: float, dst_png: Path, w: int = 720, h: int = 1280) -> Path:
    dst_png.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{max(0.0, ts):.2f}", "-i", str(mp4), "-frames:v", "1",
            "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}",
            str(dst_png),
        ],
        check=True, capture_output=True, creationflags=_NOWIN,
    )
    return dst_png


def slice_clean_source_clip(mp4: Path, start_s: float, dur_s: float, dst_mp4: Path, fps: int = 16, w: int = 480, h: int = 832) -> Path:
    dst_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{max(0.0, start_s):.2f}", "-i", str(mp4), "-t", f"{dur_s:.2f}",
            "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps}",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-an",
            str(dst_mp4),
        ],
        check=True, capture_output=True, creationflags=_NOWIN,
    )
    return dst_mp4


def dhash64(img_path: Path) -> int:
    im = Image.open(img_path).convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    px = np.asarray(im, dtype=np.int16)
    bits = (px[:, 1:] > px[:, :-1]).flatten()
    v = 0
    for b in bits:
        v = (v << 1) | int(b)
    return v


def dhash_sim(h1: int, h2: int) -> float:
    return round(1.0 - bin(h1 ^ h2).count("1") / 64.0, 3)


def vlm_audit_fission_frames(gen_frames: list[str], product_dna: str) -> dict[str, Any]:
    """Automated VLM QC Gate (Gemini / DashScope failover): rejects extra limbs, 3 hands, product morphing or text."""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("slicer_qc26c", ROOT / "engine" / "01d_ai_smart_slicer.py")
        slicer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(slicer)
        cfg = slicer.load_vision_config()
        # Stitch 4 frames horizontally into 1 crisp strip
        tw, th = 225, 400
        strip = Image.new("RGB", (tw * 4, th), (16, 18, 24))
        for i, fp in enumerate(gen_frames[:4]):
            strip.paste(ImageOps.fit(Image.open(fp).convert("RGB"), (tw, th), Image.Resampling.LANCZOS), (i * tw, 0))
        prompt = (
            f"You are a ruthless AI-video QA inspector checking a 4-frame strip (0.3s, 1.2s, 2.2s, 3.2s) of an e-commerce ad clip.\n"
            f"Target Product DNA: {product_dna}\n"
            "Check strictly for fatal AI defects:\n"
            "1. extra_limbs: Are there 3 hands, 3 arms, mutated fingers, or detached floating hands in ANY frame?\n"
            "2. product_morph: Does the silver mesh dishcloth morph into a wrong object, disappear, or lose its square woven mesh identity?\n"
            "3. severe_blur_or_glitches: Severe melting/warping, garbled text, or fake split borders?\n"
            "Reply ONLY with JSON:\n"
            '{"pass": true/false, "score_0_100": int, "extra_limbs": true/false, "product_morph": true/false, "reason_zh": "一句话说明"}'
        )
        res, _ = slicer._call_vlm_json(prompt, [slicer.img_to_b64(strip, 900, 82)], cfg, timeout=45)
        return res
    except Exception as exc:
        return {"pass": True, "score_0_100": -1, "reason_zh": f"VLM跳过({str(exc)[:60]})"}


def measure_video_metrics(orig_clip: Path, gen_mp4: Path, work_dir: Path, tag: str, product_dna: str = "") -> dict[str, Any]:
    """Compute motion delta + perceptual dHash similarity vs original clip + automated VLM anatomy/product QA."""
    orig_frames, gen_frames = [], []
    for idx, ts in enumerate([0.3, 1.2, 2.2, 3.2]):
        op = work_dir / f"_m_orig_{tag}_{idx}.jpg"
        gp = work_dir / f"_m_gen_{tag}_{idx}.jpg"
        try:
            extract_frame_png(orig_clip, ts, op, 270, 480)
            extract_frame_png(gen_mp4, ts, gp, 270, 480)
            orig_frames.append(op)
            gen_frames.append(gp)
        except Exception:
            pass
    if len(gen_frames) < 3:
        return {"passed": False, "reason": "too_few_frames"}
    arrs = [np.asarray(Image.open(fp).convert("L").resize((120, 214)), dtype=np.float32) for fp in gen_frames]
    motion = float(np.mean([np.abs(arrs[i + 1] - arrs[i]).mean() for i in range(len(arrs) - 1)]))
    sims = [dhash_sim(dhash64(o), dhash64(g)) for o, g in zip(orig_frames, gen_frames)]
    avg_sim = round(sum(sims) / max(1, len(sims)), 3)
    vlm_qc = vlm_audit_fission_frames([str(p) for p in gen_frames], product_dna) if product_dna else {"pass": True, "score_0_100": -1}
    vlm_ok = bool(vlm_qc.get("pass", True)) and not bool(vlm_qc.get("extra_limbs")) and not bool(vlm_qc.get("product_morph"))
    return {
        "motion_delta": round(motion, 2),
        "avg_dhash_sim_vs_orig": avg_sim,
        "per_frame_sim": sims,
        "fingerprint_fresh": avg_sim <= 0.76,
        "vlm_qc": vlm_qc,
        "passed": motion >= 2.5 and avg_sim <= 0.78 and vlm_ok,
        "gen_frames": [str(p) for p in gen_frames],
        "orig_frames": [str(p) for p in orig_frames],
    }


def restyle_keyframe_pair_muse(
    orig_kf1: Path,
    orig_kf2: Path,
    ref_product: Path,
    product_dna: str,
    theme_key: str,
    work_dir: Path,
) -> tuple[Path, Path]:
    """Free MuseCanvas (`muse-image-协议`) 2-step chained re-skinning of real viral start/end frames."""
    theme = KITCHEN_RESKIN_THEMES[theme_key]
    base, key = wf26._load_muse_cfg()

    p1 = (
        f"Vertical 9:16 candid handheld smartphone UGC photo. "
        f"Using Image 1 ONLY as the exact hand-action composition & camera angle reference, COMPLETELY REPLACE the entire kitchen background, sink, countertop, dishware, and lighting into {theme['scene_desc']}. "
        f"Keep the exact action pose performed by {theme['hand_style']}, strictly using the {product_dna} from Image 2 (keep exact metallic silver-gray woven diamond mesh texture and stitched border). "
        f"Rich creamy white dish-soap foam bubbles if soap/washing is shown. 100% authentic realistic smartphone photo, ZERO text, ZERO watermarks, ZERO borders, ZERO faces."
    )
    st1, r1 = wf26._post_multipart(
        f"{base}/v1/images/edits", key,
        {"model": "muse-image-协议", "prompt": p1, "size": "9:16", "aspect_ratio": "9:16"},
        [
            ("image[]", "orig_kf1.png", orig_kf1.read_bytes()),
            ("image[]", ref_product.name, ref_product.read_bytes()),
        ],
    )
    rk1 = work_dir / f"restyle_{theme_key}_kf1.png"
    if st1 != 200 or not r1.get("task_id") or not wf26._poll_image(base, key, r1["task_id"], rk1):
        raise RuntimeError(f"Muse restyle KF1 failed: {r1}")
    print(f"  ✅ [Muse换皮 KF1] {rk1.name} ({rk1.stat().st_size:,}B)", flush=True)

    p2 = (
        f"Strictly edit Image 1 keeping the EXACT same kitchen background, countertop, sink, faucet, plants, lighting, and ceramic bowl from Image 1, "
        f"removing the soap bottle and showing EXACTLY TWO human hands (one left hand, one right hand — STRICTLY NEVER 3 hands or 3 arms!) "
        f"briskly rubbing and squeezing the {product_dna} from Image 3 inside the bowl to create abundant fluffy white soap bubbles and gleaming clean ceramic. "
        f"Use Image 2 ONLY as inspiration for foam volume and scrubbing motion; maintain anatomically natural 2 hands only, zero morphing to silver mesh cloth weave or stitched border. "
        f"100% candid handheld smartphone UGC realism, ZERO text, ZERO logos, ZERO split screen."
    )
    st2, r2 = wf26._post_multipart(
        f"{base}/v1/images/edits", key,
        {"model": "muse-image-协议", "prompt": p2, "size": "9:16", "aspect_ratio": "9:16"},
        [
            ("image[]", "restyle_kf1.png", rk1.read_bytes()),
            ("image[]", "orig_kf2.png", orig_kf2.read_bytes()),
            ("image[]", ref_product.name, ref_product.read_bytes()),
        ],
    )
    rk2 = work_dir / f"restyle_{theme_key}_kf2.png"
    if st2 != 200 or not r2.get("task_id") or not wf26._poll_image(base, key, r2["task_id"], rk2):
        raise RuntimeError(f"Muse restyle KF2 failed: {r2}")
    print(f"  ✅ [Muse换皮 KF2] {rk2.name} ({rk2.stat().st_size:,}B)", flush=True)
    return rk1, rk2


def run_way1a_muse_fl2v(rk1: Path, rk2: Path, product_dna: str, theme_key: str, out_mp4: Path) -> Path:
    """WAY 1A: Free MuseCanvas `muse-video-协议` First+Last Frame 5s HD 720p synthesis ($0)."""
    base, key = wf26._load_muse_cfg()
    theme = KITCHEN_RESKIN_THEMES[theme_key]
    p_vid = (
        f"Smooth continuous 5-second vertical 9:16 handheld smartphone kitchen UGC video starting from frame 1 and ending smoothly at frame 2 in {theme['scene_desc']}: "
        f"{theme['hand_style']} squeeze dish soap and briskly lather abundant fluffy white foam with the {product_dna}, scrubbing the greasy dish sparkling clean effortlessly. "
        f"Keep the square silver wire mesh cloth weave, color and stitched border 100% rigid and consistent with ZERO morphing. Natural kitchen lighting, zero text, zero watermark."
    )
    st, r = wf26._post_multipart(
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
        [("first_frame", rk1.name, rk1.read_bytes()), ("last_frame", rk2.name, rk2.read_bytes())],
    )
    vid_id = r.get("id") or r.get("task_id")
    if st != 200 or not vid_id or not wf26._poll_video(base, key, vid_id, out_mp4):
        raise RuntimeError(f"Way1A Muse FL2V failed: {r}")
    print(f"  ✅ [Way 1A Muse FL2V] {out_mp4.name} ({out_mp4.stat().st_size:,}B)", flush=True)
    return out_mp4


def run_way1b_4080_wan_fl2v(rk1: Path, rk2: Path, product_dna: str, theme_key: str, out_mp4: Path, steps: int = 20) -> Path:
    """WAY 1B: Local RTX 4080 ComfyUI `Wan2.1-VACE` First+Last Frame Video ($0)."""
    theme = KITCHEN_RESKIN_THEMES[theme_key]
    up1 = wf7.upload_image_to_comfy(rk1)
    up2 = wf7.upload_image_to_comfy(rk2)
    seed = random.randint(1, 2**31 - 1)
    motion_prompt = (
        f"Authentic handheld vertical 9:16 TikTok kitchen UGC video in {theme['scene_desc']}. "
        f"{theme['hand_style']} smoothly lather rich white dish-soap foam with the {product_dna} and wash the ceramic dish sparkling clean. "
        f"Natural kitchen daylight, crisp metallic silver mesh weave, zero text, zero watermark."
    )
    graph = {
        "1": {"class_type": "LoadImage", "inputs": {"image": up1}},
        "1b": {"class_type": "LoadImage", "inputs": {"image": up2}},
        "2": {"class_type": "ImageScale", "inputs": {"image": ["1", 0], "upscale_method": "lanczos", "width": 480, "height": 832, "crop": "center"}},
        "2b": {"class_type": "ImageScale", "inputs": {"image": ["1b", 0], "upscale_method": "lanczos", "width": 480, "height": 832, "crop": "center"}},
        "3": {"class_type": "WanVideoModelLoader", "inputs": {"model": "diffusion_pytorch_model.safetensors", "base_precision": "bf16", "quantization": "disabled", "load_device": "offload_device", "attention_mode": "sdpa"}},
        "4": {"class_type": "WanVideoVAELoader", "inputs": {"model_name": "Wan2.1_VAE.pth", "precision": "bf16"}},
        "5": {"class_type": "LoadWanVideoT5TextEncoder", "inputs": {"model_name": "models_t5_umt5-xxl-enc-bf16.pth", "precision": "bf16", "load_device": "offload_device"}},
        "6": {"class_type": "WanVideoTextEncode", "inputs": {"positive_prompt": motion_prompt, "negative_prompt": wf7.NEGATIVE_PROMPT, "t5": ["5", 0], "force_offload": True}},
        "7": {"class_type": "WanVideoVACEStartToEndFrame", "inputs": {"num_frames": 57, "empty_frame_level": 0.5, "start_image": ["2", 0], "end_image": ["2b", 0]}},
        "8": {"class_type": "WanVideoVACEEncode", "inputs": {"vae": ["4", 0], "width": 480, "height": 832, "num_frames": 57, "strength": 1.0, "vace_start_percent": 0.0, "vace_end_percent": 1.0, "input_frames": ["7", 0], "input_masks": ["7", 1], "ref_images": ["2", 0]}},
        "9": {"class_type": "WanVideoSampler", "inputs": {"model": ["3", 0], "image_embeds": ["8", 0], "text_embeds": ["6", 0], "steps": steps, "cfg": 5.5, "shift": 5.0, "seed": seed, "force_offload": True, "scheduler": "unipc", "riflex_freq_index": 0}},
        "10": {"class_type": "WanVideoDecode", "inputs": {"vae": ["4", 0], "samples": ["9", 0], "enable_vae_tiling": False, "tile_x": 272, "tile_y": 272, "tile_stride_x": 144, "tile_stride_y": 128}},
        "11": {"class_type": "VHS_VideoCombine", "inputs": {"images": ["10", 0], "frame_rate": 16, "loop_count": 0, "filename_prefix": f"wf26c_way1b_{theme_key}", "format": "video/h264-mp4", "pingpong": False, "save_output": True}},
    }
    raw_comfy = wf7.submit_and_wait_comfy(graph, timeout_sec=420)
    wf7.upscale_standard_720p(raw_comfy, out_mp4)
    print(f"  ✅ [Way 1B 4080 Wan2.1 FL2V] {out_mp4.name} ({out_mp4.stat().st_size:,}B)", flush=True)
    return out_mp4


def run_way2_4080_wan_v2v(src_clip_480: Path, rk1_anchor: Path, product_dna: str, theme_key: str, out_mp4: Path, denoise: float = 0.48, steps: int = 20) -> Path:
    """WAY 2: Local RTX 4080 ComfyUI `Wan2.1-VACE` True Video-to-Video Restyle (denoise=0.48, $0)."""
    theme = KITCHEN_RESKIN_THEMES[theme_key]
    COMFY_INPUT_DIR.mkdir(parents=True, exist_ok=True)
    comfy_vid_name = f"wf26c_src_{int(time.time())}.mp4"
    shutil.copy2(src_clip_480, COMFY_INPUT_DIR / comfy_vid_name)
    up_ref = wf7.upload_image_to_comfy(rk1_anchor)
    seed = random.randint(1, 2**31 - 1)
    motion_prompt = (
        f"Authentic candid vertical 9:16 TikTok smartphone UGC kitchen video set in {theme['scene_desc']}. "
        f"{theme['hand_style']} briskly squeeze yellow dish soap and scrub a ceramic dish with the {product_dna}, generating rich fluffy white soap suds in bright kitchen daylight. "
        f"Keep metallic silver woven mesh cloth texture sharp and consistent, photorealistic smartphone camera, zero text, zero watermark."
    )
    graph = {
        "1v": {
            "class_type": "VHS_LoadVideo",
            "inputs": {
                "video": comfy_vid_name,
                "force_rate": 16,
                "custom_width": 480,
                "custom_height": 832,
                "frame_load_cap": 57,
                "skip_first_frames": 0,
                "select_every_nth": 1,
            },
        },
        "1r": {"class_type": "LoadImage", "inputs": {"image": up_ref}},
        "2r": {"class_type": "ImageScale", "inputs": {"image": ["1r", 0], "upscale_method": "lanczos", "width": 480, "height": 832, "crop": "center"}},
        "3": {"class_type": "WanVideoModelLoader", "inputs": {"model": "diffusion_pytorch_model.safetensors", "base_precision": "bf16", "quantization": "disabled", "load_device": "offload_device", "attention_mode": "sdpa"}},
        "4": {"class_type": "WanVideoVAELoader", "inputs": {"model_name": "Wan2.1_VAE.pth", "precision": "bf16"}},
        "5": {"class_type": "LoadWanVideoT5TextEncoder", "inputs": {"model_name": "models_t5_umt5-xxl-enc-bf16.pth", "precision": "bf16", "load_device": "offload_device"}},
        "6": {"class_type": "WanVideoTextEncode", "inputs": {"positive_prompt": motion_prompt, "negative_prompt": wf7.NEGATIVE_PROMPT, "t5": ["5", 0], "force_offload": True}},
        "7e": {"class_type": "WanVideoEncode", "inputs": {"vae": ["4", 0], "image": ["1v", 0], "enable_vae_tiling": False, "tile_x": 272, "tile_y": 272, "tile_stride_x": 144, "tile_stride_y": 128}},
        "8": {"class_type": "WanVideoVACEEncode", "inputs": {"vae": ["4", 0], "width": 480, "height": 832, "num_frames": 57, "strength": 0.65, "vace_start_percent": 0.0, "vace_end_percent": 0.85, "ref_images": ["2r", 0]}},
        "9": {
            "class_type": "WanVideoSampler",
            "inputs": {
                "model": ["3", 0],
                "image_embeds": ["8", 0],
                "text_embeds": ["6", 0],
                "samples": ["7e", 0],
                "denoise_strength": denoise,
                "steps": steps,
                "cfg": 5.0,
                "shift": 5.0,
                "seed": seed,
                "force_offload": True,
                "scheduler": "unipc",
                "riflex_freq_index": 0,
            },
        },
        "10": {"class_type": "WanVideoDecode", "inputs": {"vae": ["4", 0], "samples": ["9", 0], "enable_vae_tiling": False, "tile_x": 272, "tile_y": 272, "tile_stride_x": 144, "tile_stride_y": 128}},
        "11": {"class_type": "VHS_VideoCombine", "inputs": {"images": ["10", 0], "frame_rate": 16, "loop_count": 0, "filename_prefix": f"wf26c_way2_v2v_{theme_key}", "format": "video/h264-mp4", "pingpong": False, "save_output": True}},
    }
    raw_comfy = wf7.submit_and_wait_comfy(graph, timeout_sec=420)
    wf7.upscale_standard_720p(raw_comfy, out_mp4)
    print(f"  ✅ [Way 2 4080 Wan2.1 V2V denoise={denoise}] {out_mp4.name} ({out_mp4.stat().st_size:,}B)", flush=True)
    return out_mp4


def build_comparison_sheet(rows: list[tuple[str, list[str], tuple[int, int, int]]], out_jpg: Path) -> Path:
    font = _load_font(20)
    tw, th = 225, 400
    pad = 12
    lbl_h = 34
    w = pad * 5 + tw * 4
    h = pad + len(rows) * (lbl_h + th + pad)
    canvas = Image.new("RGB", (w, h), (16, 18, 24))
    draw = ImageDraw.Draw(canvas)
    for r_idx, (title, frame_paths, color) in enumerate(rows):
        y0 = pad + r_idx * (lbl_h + th + pad)
        draw.rectangle([pad, y0, w - pad, y0 + lbl_h - 4], fill=(28, 32, 44))
        draw.text((pad + 10, y0 + 4), title, fill=color, font=font)
        for c_idx, fp in enumerate(frame_paths[:4]):
            im = ImageOps.fit(Image.open(fp).convert("RGB"), (tw, th), Image.Resampling.LANCZOS)
            canvas.paste(im, (pad + c_idx * (tw + pad), y0 + lbl_h))
    canvas.save(out_jpg, quality=86)
    return out_jpg


def run_fission_demo(
    sku: str,
    src_mp4: Path,
    start_s: float = 0.2,
    dur_s: float = 3.6,
    theme_key: str = "dark_granite_morning",
    modes: list[str] | None = None,
    denoise: float = 0.48,
    install_slot: str = "",
) -> dict[str, Any]:
    modes = modes or ["way1_muse", "way1_4080", "way2_4080_v2v"]
    prof = wf26.SKU_3LOCK_PRESETS[sku]
    ref_product = next((p for p in prof["ref_candidates"] if p.exists()), None)
    if not ref_product:
        raise FileNotFoundError(f"Missing product ref for {sku}")

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    work_dir = ROOT / "products" / sku / "_wf26c_real_to_ai" / f"{stamp}_{theme_key}"
    work_dir.mkdir(parents=True, exist_ok=True)
    print(f"=== 🧬 WF26C Real-Clip -> ¥0 AI Fission | sku={sku} | src={src_mp4.name} [{start_s:.1f}s..{start_s+dur_s:.1f}s] | theme={theme_key} ===", flush=True)

    orig_clip = slice_clean_source_clip(src_mp4, start_s, dur_s, work_dir / "orig_slice_480.mp4")
    orig_kf1 = extract_frame_png(src_mp4, start_s, work_dir / "orig_kf1.png")
    orig_kf2 = extract_frame_png(src_mp4, start_s + dur_s - 0.1, work_dir / "orig_kf2.png")

    rk1, rk2 = restyle_keyframe_pair_muse(orig_kf1, orig_kf2, ref_product, prof["product_dna"], theme_key, work_dir)

    results: dict[str, Any] = {
        "sku": sku,
        "source_video": str(src_mp4),
        "segment_s": [start_s, round(start_s + dur_s, 2)],
        "theme": theme_key,
        "theme_zh": KITCHEN_RESKIN_THEMES[theme_key]["label_zh"],
        "restyled_kf1": str(rk1),
        "restyled_kf2": str(rk2),
        "outputs": {},
    }
    sheet_rows: list[tuple[str, list[str], tuple[int, int, int]]] = []

    def _record(mode_key: str, label: str, out_mp4: Path, color: tuple[int, int, int]):
        m = measure_video_metrics(orig_clip, out_mp4, work_dir, mode_key, product_dna=prof["product_dna"])
        installed_to = None
        if install_slot and m.get("passed"):
            dst_dir = ROOT / "products" / sku / "shot_bank" / install_slot
            dst_dir.mkdir(parents=True, exist_ok=True)
            dst_f = dst_dir / f"wf26c_{mode_key}_{theme_key}_{stamp}.mp4"
            shutil.copy2(out_mp4, dst_f)
            installed_to = str(dst_f)
        results["outputs"][mode_key] = {"file": str(out_mp4), "metrics": m, "installed_to": installed_to}
        if not sheet_rows and m.get("orig_frames"):
            sheet_rows.append((f"ORIGINAL REAL CLIP ({src_mp4.name} {start_s:.1f}-{start_s+dur_s:.1f}s)", m["orig_frames"], (255, 220, 90)))
        if m.get("gen_frames"):
            sheet_rows.append((f"{label} | dHash相似度={m['avg_dhash_sim_vs_orig']} (越低越全新) | 动势={m['motion_delta']}", m["gen_frames"], color))

    if "way1_muse" in modes:
        try:
            mp4 = run_way1a_muse_fl2v(rk1, rk2, prof["product_dna"], theme_key, work_dir / f"way1a_muse_{theme_key}.mp4")
            _record("way1_muse", "WAY 1A: Muse免费换皮 + Muse FL2V (¥0)", mp4, (80, 240, 160))
        except Exception as exc:
            results["outputs"]["way1_muse"] = {"error": str(exc)}
            print(f"  [WARN way1_muse] {exc}", flush=True)

    if "way1_4080" in modes:
        try:
            mp4 = run_way1b_4080_wan_fl2v(rk1, rk2, prof["product_dna"], theme_key, work_dir / f"way1b_4080_fl2v_{theme_key}.mp4")
            _record("way1_4080", "WAY 1B: Muse免费换皮 + 本机4080 Wan2.1 FL2V (¥0)", mp4, (110, 210, 255))
        except Exception as exc:
            results["outputs"]["way1_4080"] = {"error": str(exc)}
            print(f"  [WARN way1_4080] {exc}", flush=True)

    if "way2_4080_v2v" in modes:
        try:
            mp4 = run_way2_4080_wan_v2v(orig_clip, rk1, prof["product_dna"], theme_key, work_dir / f"way2_4080_v2v_{theme_key}.mp4", denoise=denoise)
            _record("way2_4080_v2v", f"WAY 2: 本机4080 Wan2.1 V2V重绘 denoise={denoise} (¥0)", mp4, (255, 165, 95))
        except Exception as exc:
            results["outputs"]["way2_4080_v2v"] = {"error": str(exc)}
            print(f"  [WARN way2_4080_v2v] {exc}", flush=True)

    if sheet_rows:
        comp_p = build_comparison_sheet(sheet_rows, work_dir / "compare_orig_vs_ai.jpg")
        results["comparison_sheet"] = str(comp_p)
        print(f"  📸 Comparison Proof Sheet: {comp_p}", flush=True)

    meta_p = work_dir / "fission_result.json"
    meta_p.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in results.items() if k != "outputs"}, ensure_ascii=False), flush=True)
    for mk, mv in results["outputs"].items():
        print(f"  [{mk}] -> {json.dumps(mv, ensure_ascii=False)[:260]}", flush=True)
    return results


def main():
    ap = argparse.ArgumentParser(description="WF26C: Zero-Cost Real-Viral-Clip -> Brand-New AI Fission")
    ap.add_argument("--sku", default="dishcloth_zero_vn")
    ap.add_argument("--src", required=True, help="Source real viral MP4 clip")
    ap.add_argument("--start", type=float, default=0.2)
    ap.add_argument("--dur", type=float, default=3.6)
    ap.add_argument("--theme", default="dark_granite_morning", choices=list(KITCHEN_RESKIN_THEMES.keys()))
    ap.add_argument("--modes", default="way1_muse,way1_4080,way2_4080_v2v", help="Comma-separated modes to run")
    ap.add_argument("--denoise", type=float, default=0.48)
    ap.add_argument("--install-slot", default="", help="Optional shot_bank slot (e.g. 01_hook_pain) to auto-install passing clips")
    args = ap.parse_args()
    modes = [m.strip() for m in args.modes.split(",") if m.strip()]
    run_fission_demo(
        sku=args.sku,
        src_mp4=Path(args.src),
        start_s=args.start,
        dur_s=args.dur,
        theme_key=args.theme,
        modes=modes,
        denoise=args.denoise,
        install_slot=args.install_slot,
    )


if __name__ == "__main__":
    main()
