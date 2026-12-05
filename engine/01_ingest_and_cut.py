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


def build_vn_packshot(sku_dir: Path, profile: dict, ff: str):
    """Build clean official white-bg Vietnamese ending packshot video (5.5s)."""
    id_img = sku_dir / "product_identity.png"
    out_dir = sku_dir / "shot_bank/05_ending_packshot"
    out_dir.mkdir(parents=True, exist_ok=True)
    plate_jpg = out_dir / "packshot_vn.jpg"
    out_mp4 = out_dir / "packshot_vn.mp4"

    canvas = Image.new("RGB", (W, H), (255, 255, 255))
    prod = Image.open(id_img).convert("RGB")
    pw, ph = prod.size
    target_w = int(W * 0.92)
    prod = prod.resize((target_w, int(ph * (target_w / pw))), Image.Resampling.LANCZOS)
    canvas.paste(prod, ((W - target_w) // 2, int(H * 0.49 - prod.height // 2)))

    d = ImageDraw.Draw(canvas)
    f_head = load_vn_font(34, bold=True)
    f_price = load_vn_font(24, bold=True)
    f_cta = load_vn_font(27, bold=True)

    draw_centered_pill(d, 130, profile["packshot_headline"], f_head, (124, 86, 200), (255, 255, 255), pad_x=26, pad_y=14, radius=18)
    draw_centered_pill(d, 212, profile["packshot_price_badge"], f_price, (36, 28, 52), (255, 232, 92), pad_x=22, pad_y=12, radius=16)
    draw_centered_pill(d, 1025, profile["packshot_cta"], f_cta, (255, 82, 32), (255, 255, 255), pad_x=28, pad_y=15, radius=26)
    canvas.save(plate_jpg, quality=95)

    # Render smooth 6s packshot clip with gentle micro-motion
    cmd = [
        ff, "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-t", "6.5", "-i", str(plate_jpg),
        "-vf", f"scale=760:1352:flags=lanczos,crop={W}:{H}:x='20+6*sin(2*PI*t/3.0)':y='36+6*cos(2*PI*t/3.4)',fps={FPS},format=yuv420p",
        "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20", "-an", str(out_mp4),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        cmd = [
            ff, "-y", "-hide_banner", "-loglevel", "error",
            "-loop", "1", "-t", "6.5", "-i", str(plate_jpg),
            "-vf", f"scale=760:1352:flags=lanczos,crop={W}:{H}:x='20+6*sin(2*PI*t/3.0)':y='36+6*cos(2*PI*t/3.4)',fps={FPS},format=yuv420p",
            "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-an", str(out_mp4),
        ]
        subprocess.run(cmd, check=True)
    print(f"Built Vietnamese ending packshot: {out_mp4}")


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
