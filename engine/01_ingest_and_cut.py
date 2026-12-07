#!/usr/bin/env python3
"""Ingest raw cross-region videos into normalized atomic shots + Vietnamese ending packshot.

Supports:
1. Manifest-guided slicing (shot_manifest.json) for precision semantic slot tagging.
2. Auto scene-cut slicing for any new video dropped into raw_videos/ without a manifest.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

try:
    import sys as _sw_sys
    from pathlib import Path as _sw_Path
    _sw_wf = str(_sw_Path(__file__).resolve().parent.parent / 'workflows')
    if _sw_wf not in _sw_sys.path:
        _sw_sys.path.insert(0, _sw_wf)
    import silent_win  # noqa: F401
except Exception:
    pass
from PIL import Image, ImageDraw, ImageFont

W, H = 720, 1280
FPS = 30


def find_ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def load_vn_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/tahomabd.ttf" if bold else "C:/Windows/Fonts/tahoma.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def draw_centered_pill(draw: ImageDraw.ImageDraw, y: int, text: str, font, bg_color, fg_color=(255, 255, 255), pad_x=24, pad_y=14, radius=20):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x0 = max(20, (W - (tw + pad_x * 2)) // 2)
    x1 = x0 + tw + pad_x * 2
    y1 = y + th + pad_y * 2
    draw.rounded_rectangle((x0, y, x1, y1), radius=radius, fill=bg_color)
    draw.text((x0 + pad_x, y + pad_y - bbox[1]), text, font=font, fill=fg_color)


PACKSHOT_STYLES: list[dict] = [
    {"id": "01_lavender",    "bg_top": (250, 246, 255), "bg_bot": (232, 222, 252), "head_bg": (124, 86, 200),  "head_fg": (255, 255, 255), "price_bg": (36, 28, 52),   "price_fg": (255, 232, 92),  "cta_bg": (255, 82, 32),  "cta_fg": (255, 255, 255), "prod_y": 0.49, "prod_scale": 0.88, "motion": "zoom_in"},
    {"id": "02_dark_neon",   "bg_top": (20, 16, 36),    "bg_bot": (44, 24, 68),    "head_bg": (168, 85, 247),  "head_fg": (255, 255, 255), "price_bg": (250, 204, 21), "price_fg": (18, 14, 30),    "cta_bg": (236, 72, 153), "cta_fg": (255, 255, 255), "prod_y": 0.50, "prod_scale": 0.84, "motion": "pan_lr"},
    {"id": "03_cream_min",   "bg_top": (255, 251, 244), "bg_bot": (248, 236, 220), "head_bg": (52, 38, 68),    "head_fg": (255, 248, 235), "price_bg": (220, 38, 38),  "price_fg": (255, 255, 255), "cta_bg": (22, 163, 74),  "cta_fg": (255, 255, 255), "prod_y": 0.48, "prod_scale": 0.86, "motion": "drift_ud"},
    {"id": "04_flash_sale",  "bg_top": (255, 245, 238), "bg_bot": (255, 224, 208), "head_bg": (225, 29, 72),   "head_fg": (255, 255, 255), "price_bg": (17, 24, 39),   "price_fg": (253, 224, 71),  "cta_bg": (234, 88, 12),  "cta_fg": (255, 255, 255), "prod_y": 0.51, "prod_scale": 0.85, "motion": "zoom_out"},
    {"id": "05_tech_cyber",  "bg_top": (14, 22, 38),    "bg_bot": (26, 38, 66),    "head_bg": (6, 182, 212),   "head_fg": (10, 16, 28),    "price_bg": (139, 92, 246), "price_fg": (255, 255, 255), "cta_bg": (245, 158, 11), "cta_fg": (15, 23, 42),    "prod_y": 0.49, "prod_scale": 0.82, "motion": "pan_rl"},
    {"id": "06_rose_soft",   "bg_top": (255, 244, 250), "bg_bot": (246, 222, 240), "head_bg": (190, 24, 93),   "head_fg": (255, 255, 255), "price_bg": (88, 28, 135),  "price_fg": (254, 240, 138), "cta_bg": (244, 63, 94),  "cta_fg": (255, 255, 255), "prod_y": 0.50, "prod_scale": 0.87, "motion": "zoom_in"},
    {"id": "07_mint_fresh",  "bg_top": (240, 253, 248), "bg_bot": (209, 250, 234), "head_bg": (15, 118, 110),  "head_fg": (255, 255, 255), "price_bg": (30, 41, 59),   "price_fg": (110, 231, 183), "cta_bg": (249, 115, 22), "cta_fg": (255, 255, 255), "prod_y": 0.48, "prod_scale": 0.85, "motion": "drift_ud"},
    {"id": "08_orange_cart", "bg_top": (255, 255, 255), "bg_bot": (244, 242, 252), "head_bg": (249, 115, 22),  "head_fg": (255, 255, 255), "price_bg": (109, 40, 217), "price_fg": (255, 255, 255), "cta_bg": (220, 38, 38),  "cta_fg": (255, 255, 255), "prod_y": 0.50, "prod_scale": 0.90, "motion": "pan_lr"},
]


def _make_vertical_gradient(w: int, h: int, c1: tuple[int, int, int], c2: tuple[int, int, int]) -> Image.Image:
    im = Image.new("RGB", (w, h))
    px = im.load()
    for y in range(h):
        t = y / max(1, h - 1)
        col = (
            int(c1[0] + (c2[0] - c1[0]) * t),
            int(c1[1] + (c2[1] - c1[1]) * t),
            int(c1[2] + (c2[2] - c1[2]) * t),
        )
        for x in range(w):
            px[x, y] = col
    return im


def build_vn_packshot(sku_dir: Path, profile: dict, ff: str):
    """Build 8 visually distinct Vietnamese pricing packshot videos (anti-dup ending rotation for 500 ads/day)."""
    id_img = sku_dir / "product_identity.png"
    out_dir = sku_dir / "shot_bank/05_ending_packshot"
    out_dir.mkdir(parents=True, exist_ok=True)
    # Remove single legacy packshot_vn.mp4 so all 8 styles rotate evenly
    (out_dir / "packshot_vn.mp4").unlink(missing_ok=True)
    (out_dir / "packshot_vn.jpg").unlink(missing_ok=True)

    prod_raw = Image.open(id_img).convert("RGB")
    pw, ph = prod_raw.size
    f_head = load_vn_font(33, bold=True)
    f_price = load_vn_font(24, bold=True)
    f_cta = load_vn_font(27, bold=True)
    cta_variants = [
        profile.get("packshot_cta", "BẤM GIỎ HÀNG MÀU CAM NGAY"),
        "CHỐT COMBO 2 CÂY SIÊU HỜI",
        "GIỎ HÀNG GÓC TRÁI BÊN DƯỚI",
        "ĐẶT NGAY TRƯỚC KHI HẾT DEAL",
    ]

    for idx, st in enumerate(PACKSHOT_STYLES):
        plate_jpg = out_dir / f"packshot_vn_{st['id']}.jpg"
        out_mp4 = out_dir / f"packshot_vn_{st['id']}.mp4"
        canvas = _make_vertical_gradient(W, H, st["bg_top"], st["bg_bot"])
        d = ImageDraw.Draw(canvas)

        # Clean framed white card behind product on dark backgrounds so white-bg product photo looks studio-native
        target_w = int(W * st["prod_scale"])
        prod = prod_raw.resize((target_w, int(ph * (target_w / pw))), Image.Resampling.LANCZOS)
        px0 = (W - target_w) // 2
        py0 = int(H * st["prod_y"] - prod.height // 2)
        pad = 16
        d.rounded_rectangle((px0 - pad, py0 - pad, px0 + prod.width + pad, py0 + prod.height + pad), radius=26, fill=(255, 255, 255))
        canvas.paste(prod, (px0, py0))

        top_y = 112 if idx % 2 == 0 else 132
        draw_centered_pill(d, top_y, profile["packshot_headline"], f_head, st["head_bg"], st["head_fg"], pad_x=24, pad_y=13, radius=18)
        draw_centered_pill(d, top_y + 82, profile["packshot_price_badge"], f_price, st["price_bg"], st["price_fg"], pad_x=22, pad_y=11, radius=15)
        cta_txt = cta_variants[idx % len(cta_variants)]
        draw_centered_pill(d, 1020 + (idx % 3) * 14, cta_txt, f_cta, st["cta_bg"], st["cta_fg"], pad_x=28, pad_y=14, radius=26)
        canvas.save(plate_jpg, quality=94)

        m = st["motion"]
        if m == "zoom_in":
            vf = f"scale=764:1358:flags=lanczos,crop={W}:{H}:x='22+7*sin(2*PI*t/3.0)':y='39+7*cos(2*PI*t/3.4)',fps={FPS},format=yuv420p"
        elif m == "pan_lr":
            vf = f"scale=772:1372:flags=lanczos,crop={W}:{H}:x='8+36*(t/6.5)':y='46',fps={FPS},format=yuv420p"
        elif m == "pan_rl":
            vf = f"scale=772:1372:flags=lanczos,crop={W}:{H}:x='44-36*(t/6.5)':y='46',fps={FPS},format=yuv420p"
        elif m == "zoom_out":
            vf = f"scale=760:1352:flags=lanczos,crop={W}:{H}:x='20-6*sin(2*PI*t/2.8)':y='36-6*cos(2*PI*t/3.1)',fps={FPS},format=yuv420p"
        else:
            vf = f"scale=756:1344:flags=lanczos,crop={W}:{H}:x='18':y='10+44*(t/6.5)',fps={FPS},format=yuv420p"

        cmd = [
            ff, "-y", "-hide_banner", "-loglevel", "error",
            "-loop", "1", "-t", "6.5", "-i", str(plate_jpg),
            "-vf", vf,
            "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20", "-an", str(out_mp4),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            cmd = [
                ff, "-y", "-hide_banner", "-loglevel", "error",
                "-loop", "1", "-t", "6.5", "-i", str(plate_jpg),
                "-vf", vf,
                "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-an", str(out_mp4),
            ]
            subprocess.run(cmd, check=True)
    print(f"Built 8 anti-dup Vietnamese ending packshots in: {out_dir}", flush=True)


def slice_clip(ff: str, src: Path, start: float, end: float, out_mp4: Path):
    """Extract muted, normalized 720x1280 30fps clip with slight 2% edge crop to remove platform border marks."""
    dur = max(0.5, end - start)
    vf = (
        f"scale=744:1322:force_original_aspect_ratio=increase,"
        f"crop={W}:{H}:(iw-{W})/2:(ih-{H})/2,"
        f"fps={FPS},format=yuv420p"
    )
    cmd = [
        ff, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{start:.2f}", "-t", f"{dur:.2f}", "-i", str(src),
        "-vf", vf,
        "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20",
        "-an", str(out_mp4),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        cmd = [
            ff, "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{start:.2f}", "-t", f"{dur:.2f}", "-i", str(src),
            "-vf", vf,
            "-c:v", "libx264", "-preset", "fast", "-crf", "19",
            "-an", str(out_mp4),
        ]
        subprocess.run(cmd, check=True)


def auto_slice_video(ff: str, src: Path, out_dir: Path, thresh: float = 0.22):
    out_dir.mkdir(parents=True, exist_ok=True)
    info = subprocess.run([ff, "-hide_banner", "-i", str(src)], capture_output=True, text=True).stderr
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", info)
    total_dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))

    sc = subprocess.run([ff, "-hide_banner", "-i", str(src), "-vf", f"select='gt(scene,{thresh})',showinfo", "-f", "null", "-"], capture_output=True, text=True).stderr
    cuts = [0.0] + [float(x.group(1)) for x in re.finditer(r"pts_time:([0-9.]+)", sc)] + [total_dur]
    idx = 0
    for a, b in zip(cuts, cuts[1:]):
        if b - a < 1.2:
            continue
        idx += 1
        slice_clip(ff, src, a + 0.08, b - 0.08, out_dir / f"{src.stem}_auto_{idx:02d}.mp4")
    print(f"Auto-sliced {idx} atomic clips from {src.name} -> {out_dir}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sku-dir", required=True)
    args = ap.parse_args()

    ff = find_ffmpeg()
    sku_dir = Path(args.sku_dir)
    profile = json.loads((sku_dir / "product_profile.json").read_text(encoding="utf-8"))

    # 1. Build Vietnamese ending packshot
    build_vn_packshot(sku_dir, profile, ff)

    # 2. Manifest-guided ingest if present
    manifest_path = sku_dir / "shot_manifest.json"
    ingested_sources = set()
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        src = sku_dir / "raw_videos" / manifest["source_video"]
        ingested_sources.add(src.name)
        for item in manifest["clips"]:
            slot_dir = sku_dir / "shot_bank" / item["slot"]
            slot_dir.mkdir(parents=True, exist_ok=True)
            out_mp4 = slot_dir / f"{item['name']}.mp4"
            slice_clip(ff, src, item["start"], item["end"], out_mp4)
            print(f"  Sliced [{item['slot']}] {out_mp4.name} ({item['end'] - item['start']:.2f}s)")

    # 3. Auto-slice any additional raw videos dropped in raw_videos/ (incremental: skip already sliced)
    untagged_dir = sku_dir / "shot_bank/untagged"
    rejected_dir = sku_dir / "shot_bank/_rejected"
    existing_stems = {p.stem.split("_auto_")[0] for p in list(untagged_dir.glob("*.mp4")) + list(rejected_dir.glob("*.mp4"))} if untagged_dir.exists() else set()
    for mp4 in sorted((sku_dir / "raw_videos").glob("*.mp4")):
        if mp4.name not in ingested_sources and mp4.stem not in existing_stems:
            auto_slice_video(ff, mp4, untagged_dir)


if __name__ == "__main__":
    main()
