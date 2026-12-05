#!/usr/bin/env python3
"""Step 1c: Recolor similar-product handles (e.g. pink/blue/green/yellow -> lavender purple)
while preserving 100% real blade reflections, shadows, hands, and hair-shaving physics.

Two modes:
  --mode hsv  : Fast vectorized NumPy HSV hue-transfer with skin-tone exclusion (works on any PC).
  --mode sam2 : Precision SAM2 video-mask tracking + HSV recolor (for 4080 PC when background/clothes
                share the same color as the product handle).
"""
from __future__ import annotations

import argparse
import colorsys
from pathlib import Path
import re
import shutil
import subprocess
import numpy as np
from PIL import Image

# Non-skin HSV hue ranges in degrees [0, 360)
COLOR_PRESETS = {
    "pink": [(305.0, 355.0)],
    "blue": [(185.0, 248.0)],
    "cyan": [(160.0, 210.0)],
    "green": [(78.0, 162.0)],
    "yellow": [(42.0, 74.0)],
}


def find_ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def hex_to_hsv_deg(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    hh, ss, vv = colorsys.rgb_to_hsv(r, g, b)
    return hh * 360.0, ss, vv


def probe_video_meta(ff: str, path: Path) -> tuple[int, int, float]:
    res = subprocess.run([ff, "-hide_banner", "-i", str(path)], capture_output=True, text=True)
    m_dim = re.search(r"(\d{3,4})x(\d{3,4})", res.stderr)
    m_fps = re.search(r"(\d+(?:\.\d+)?)\s*fps", res.stderr)
    if not m_dim:
        raise RuntimeError(f"Cannot parse dimensions for {path}")
    w, h = int(m_dim.group(1)), int(m_dim.group(2))
    fps = float(m_fps.group(1)) if m_fps else 30.0
    return w, h, fps


def rgb_to_hsv_np(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vectorized RGB [0..255] -> H [0..360), S [0..1], V [0..1]."""
    arr = rgb.astype(np.float32) / 255.0
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    delta = cmax - cmin

    h = np.zeros_like(cmax)
    nz = delta > 1e-6
    rm = nz & (cmax == r)
    gm = nz & (cmax == g)
    bm = nz & (cmax == b)
    h[rm] = (60.0 * (((g[rm] - b[rm]) / delta[rm]) % 6.0))
    h[gm] = (60.0 * (((b[gm] - r[gm]) / delta[gm]) + 2.0))
    h[bm] = (60.0 * (((r[bm] - g[bm]) / delta[bm]) + 4.0))

    s = np.zeros_like(cmax)
    v_nz = cmax > 1e-6
    s[v_nz] = delta[v_nz] / cmax[v_nz]
    return h, s, cmax


def hsv_to_rgb_np(h: np.ndarray, s: np.ndarray, v: np.ndarray) -> np.ndarray:
    c = v * s
    x = c * (1.0 - np.abs(((h / 60.0) % 2.0) - 1.0))
    m = v - c
    r = np.zeros_like(h)
    g = np.zeros_like(h)
    b = np.zeros_like(h)

    h6 = (h % 360.0) / 60.0
    i0 = (h6 >= 0) & (h6 < 1)
    i1 = (h6 >= 1) & (h6 < 2)
    i2 = (h6 >= 2) & (h6 < 3)
    i3 = (h6 >= 3) & (h6 < 4)
    i4 = (h6 >= 4) & (h6 < 5)
    i5 = (h6 >= 5) & (h6 < 6)

    r[i0], g[i0], b[i0] = c[i0], x[i0], 0
    r[i1], g[i1], b[i1] = x[i1], c[i1], 0
    r[i2], g[i2], b[i2] = 0, c[i2], x[i2]
    r[i3], g[i3], b[i3] = 0, x[i3], c[i3]
    r[i4], g[i4], b[i4] = x[i4], 0, c[i4]
    r[i5], g[i5], b[i5] = c[i5], 0, x[i5]

    out = np.stack([r + m, g + m, b + m], axis=-1)
    return np.clip(out * 255.0, 0, 255).astype(np.uint8)


def recolor_frame(
    frame_rgb: np.ndarray,
    source_colors: list[str],
    target_h: float,
    target_s: float,
    sat_min: float = 0.20,
    ext_mask: np.ndarray | None = None,
) -> np.ndarray:
    h, s, v = rgb_to_hsv_np(frame_rgb)
    if ext_mask is not None:
        mask = ext_mask.astype(bool) & (s >= 0.12) & (v >= 0.20)
    else:
        mask = np.zeros(h.shape, dtype=bool)
        for cname in source_colors:
            for lo, hi in COLOR_PRESETS[cname]:
                mask |= (h >= lo) & (h <= hi)
        # Strict saturation & brightness guard (protects skin tones, steel blades, and shadows)
        mask &= (s >= sat_min) & (v >= 0.25)

    if not mask.any():
        return frame_rgb

    h_new = h.copy()
    s_new = s.copy()
    h_new[mask] = target_h
    # Blend saturation smoothly toward target matte lavender while keeping natural shading
    s_new[mask] = np.clip(s[mask] * 0.45 + target_s * 0.55, 0.18, 0.55)
    return hsv_to_rgb_np(h_new, s_new, v)


def run_hsv_recolor(ff: str, src: Path, dst: Path, source_colors: list[str], target_hex: str, sat_min: float):
    w, h, fps = probe_video_meta(ff, src)
    target_h, target_s, _ = hex_to_hsv_deg(target_hex)
    frame_bytes = w * h * 3

    dec = subprocess.Popen(
        [ff, "-hide_banner", "-loglevel", "error", "-i", str(src), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        stdout=subprocess.PIPE,
    )
    enc = subprocess.Popen(
        [
            ff, "-y", "-hide_banner", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:.3f}", "-i", "-",
            "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p", "-an", str(dst),
        ],
        stdin=subprocess.PIPE,
    )

    n_frames = 0
    while True:
        raw = dec.stdout.read(frame_bytes)
        if len(raw) < frame_bytes:
            break
        arr = np.frombuffer(raw, dtype=np.uint8).reshape((h, w, 3))
        out = recolor_frame(arr, source_colors, target_h, target_s, sat_min=sat_min)
        enc.stdin.write(out.tobytes())
        n_frames += 1

    dec.stdout.close()
    enc.stdin.close()
    dec.wait()
    enc.wait()
    if enc.returncode != 0:
        raise RuntimeError(f"FFmpeg encode failed with code {enc.returncode}")
    print(f"Recolored {n_frames} frames ({','.join(source_colors)} -> {target_hex}) -> {dst.name}")


def run_sam2_recolor(ff: str, src: Path, dst: Path, target_hex: str, point_xy: str, checkpoint: str, cfg: str):
    """4080-ready SAM2 video tracking recolor (tracks exact product handle mask across frames)."""
    try:
        import torch
        from sam2.build_sam import build_sam2_video_predictor
    except ImportError as exc:
        raise SystemExit(
            "SAM2 mode requires torch + segment-anything-2 installed on your 4080 PC:\n"
            "  pip install torch torchvision git+https://github.com/facebookresearch/sam2.git\n"
            "Or run --mode hsv on any PC without GPU dependencies."
        ) from exc

    px, py = [float(x) for x in point_xy.split(",")]
    tmp_frames = dst.parent / f"_sam2_{src.stem}"
    tmp_frames.mkdir(parents=True, exist_ok=True)
    w, h, fps = probe_video_meta(ff, src)
    subprocess.run([ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-q:v", "2", str(tmp_frames / "%05d.jpg")], check=True)

    predictor = build_sam2_video_predictor(cfg, checkpoint, device="cuda")
    state = predictor.init_state(video_path=str(tmp_frames))
    predictor.add_new_points_or_box(
        inference_state=state, frame_idx=0, obj_id=1,
        points=np.array([[px, py]], dtype=np.float32),
        labels=np.array([1], dtype=np.int32),
    )

    target_h, target_s, _ = hex_to_hsv_deg(target_hex)
    enc = subprocess.Popen(
        [
            ff, "-y", "-hide_banner", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", f"{fps:.3f}", "-i", "-",
            "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20", "-pix_fmt", "yuv420p", "-an", str(dst),
        ],
        stdin=subprocess.PIPE,
    )
    for f_idx, _, mask_logits in predictor.propagate_in_video(state):
        img = np.array(Image.open(tmp_frames / f"{f_idx + 1:05d}.jpg").convert("RGB"))
        mask = (mask_logits[0] > 0.0).cpu().numpy().squeeze()
        out = recolor_frame(img, [], target_h, target_s, ext_mask=mask)
        enc.stdin.write(out.tobytes())
    enc.stdin.close()
    enc.wait()
    shutil.rmtree(tmp_frames, ignore_errors=True)
    print(f"SAM2 recolor complete -> {dst.name}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="Source MP4 clip")
    ap.add_argument("--output", required=True, help="Recolored MP4 output")
    ap.add_argument("--mode", choices=["hsv", "sam2"], default="hsv")
    ap.add_argument("--source-colors", default="pink,cyan,blue", help="Comma-separated colors to shift in hsv mode")
    ap.add_argument("--target-hex", default="#A993E6", help="Target product hex color (default lavender purple)")
    ap.add_argument("--sat-min", type=float, default=0.20)
    ap.add_argument("--sam2-point", default="360,640", help="x,y click coordinate on product handle in frame 0")
    ap.add_argument("--sam2-ckpt", default="sam2.1_hiera_small.pt")
    ap.add_argument("--sam2-cfg", default="configs/sam2.1/sam2.1_hiera_s.yaml")
    args = ap.parse_args()

    ff = find_ffmpeg()
    src, dst = Path(args.input), Path(args.output)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if args.mode == "hsv":
        cols = [c.strip().lower() for c in args.source_colors.split(",") if c.strip() in COLOR_PRESETS]
        run_hsv_recolor(ff, src, dst, cols, args.target_hex, args.sat_min)
    else:
        run_sam2_recolor(ff, src, dst, args.target_hex, args.sam2_point, args.sam2_ckpt, args.sam2_cfg)


if __name__ == "__main__":
    main()
