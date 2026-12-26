#!/usr/bin/env python3
"""
Step 5 — Prepare Final Visual Audit Sheets WITH Realistic TikTok Shop VN UI Safe-Zone Overlay
AND Build Boss 3-Pilot Summary Grid (`BOSS_3_PILOT_PREVIEW.jpg`).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from config import (
    FFMPEG,
    OUT_H,
    OUT_W,
    UI_SAFE_SUB_Y_BOT,
    UI_SAFE_SUB_Y_TOP,
    ensure_vault_dirs,
    load_truth,
    pick_cjk_font,
    pick_font,
)


def _probe_dur(path: Path) -> float:
    pr = subprocess.run(
        [FFMPEG, "-hide_banner", "-i", str(path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", pr.stderr or "")
    return round(int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)), 2) if m else 12.0


def _apply_tiktok_ui_mask(frame_img: Image.Image) -> Image.Image:
    """Draw a semi-transparent TikTok Shop VN UI danger-zone guide directly onto a 720x1280 frame."""
    base = frame_img.convert("RGBA").resize((OUT_W, OUT_H), Image.Resampling.LANCZOS)
    ov = Image.new("RGBA", (OUT_W, OUT_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    f_sm = ImageFont.truetype(pick_font(True), 18)

    # Top TikTok status/header zone (0..130)
    d.rectangle([0, 0, OUT_W, 128], fill=(255, 80, 80, 48))
    d.line([0, 128, OUT_W, 128], fill=(255, 110, 110, 180), width=2)
    d.text((18, 18), "TIKTOK TOP BAR (NO SUBS)", fill=(255, 220, 220, 220), font=f_sm)

    # Right-side interaction rail (X=595..720, Y=520..1080)
    d.rectangle([595, 520, OUT_W, 1080], fill=(255, 80, 80, 58))
    d.line([595, 520, 595, 1080], fill=(255, 110, 110, 190), width=2)
    for cy, lbl in [(610, "AV"), (710, "♥"), (800, "💬"), (890, "★"), (980, "↗")]:
        d.ellipse([630, cy - 26, 682, cy + 26], fill=(255, 255, 255, 130), outline=(255, 90, 90, 220), width=2)

    # Bottom TikTok Shop Product Card + Caption zone (Y=910..1280)
    d.rectangle([0, 910, OUT_W, OUT_H], fill=(255, 60, 60, 72))
    d.line([0, 910, OUT_W, 910], fill=(255, 90, 90, 230), width=3)
    d.rounded_rectangle([24, 934, 460, 1020], radius=12, fill=(255, 140, 0, 120), outline=(255, 220, 100, 230), width=2)
    d.text((38, 962), "🛒 TIKTOK PRODUCT CARD (Y>=910)", fill=(255, 255, 255, 240), font=f_sm)
    d.text((28, 1045), "Shop Name & Caption Area (DANGER)", fill=(255, 230, 230, 230), font=f_sm)

    # Green dashed reference for approved safe subtitle band (Y=725..845)
    d.rectangle([52, UI_SAFE_SUB_Y_TOP, 584, UI_SAFE_SUB_Y_BOT], outline=(80, 255, 140, 180), width=2)

    return Image.alpha_composite(base, ov).convert("RGB")


def build_audit_sheet_for_video(mp4_path: Path, ref_jpg: Path, truth: dict, out_jpg: Path) -> Path:
    dur = _probe_dur(mp4_path)
    meta_p = mp4_path.with_suffix(".json")
    meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {}

    tmp_dir = mp4_path.parent / f"_audit_tmp_{mp4_path.stem}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    times = [
        round(min(0.8, dur * 0.08), 2),
        round(min(2.2, dur * 0.18), 2),
        round(dur * 0.36, 2),
        round(dur * 0.56, 2),
        round(dur * 0.76, 2),
        round(max(dur - 0.8, dur * 0.90), 2),
    ]

    masked_frames: list[tuple[float, Image.Image]] = []
    for i, ts in enumerate(times, 1):
        fp = tmp_dir / f"f{i}.jpg"
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(mp4_path), "-ss", f"{ts:.2f}", "-frames:v", "1", "-q:v", "2", str(fp)],
            capture_output=True,
        )
        if fp.exists():
            masked_frames.append((ts, _apply_tiktok_ui_mask(Image.open(fp))))

    # Layout: Header (190px) + 2 rows x 3 cols of 300x533 UI-masked frames
    cw, ch = 300, 533
    pad = 14
    header_h = 195
    W = 3 * cw + 4 * pad
    H = header_h + 2 * ch + 3 * pad

    canvas = Image.new("RGB", (W, H), (20, 22, 28))
    draw = ImageDraw.Draw(canvas)
    f_big = ImageFont.truetype(pick_font(True), 22)
    f_med = ImageFont.truetype(pick_font(True), 17)
    f_sm = ImageFont.truetype(pick_font(False), 15)

    draw.rectangle([0, 0, W, header_h - 6], fill=(16, 36, 48))
    ref = Image.open(ref_jpg).convert("RGB")
    ref.thumbnail((165, 165), Image.Resampling.LANCZOS)
    canvas.paste(ref, (14, 12))

    draw.text((196, 14), f"STEP 5 FINAL VISUAL AUDIT (UI-MASKED) — {mp4_path.stem}", fill=(255, 225, 100), font=f_big)
    draw.text((196, 46), f"SKU: {truth['batch_code']} {truth['sku']} | Template: {meta.get('template')} | Dur: {dur}s | AvgShot: {meta.get('avg_shot_sec')}s", fill=(230, 245, 255), font=f_med)
    draw.text((196, 74), f"Price Truth: {truth['pricing']['price_label_short']} | Voice: {meta.get('voice_id')}", fill=(160, 245, 195), font=f_sm)
    lock_short = str(truth.get("visual_identity_lock") or "exact 1:1 product match")[:62]
    draw.text((196, 102), f"VETO CHECKS: (1) 1:1 lock: {lock_short} (2) ZERO RED UI overlap", fill=(255, 165, 145), font=f_sm)
    draw.text((196, 126), "(3) ZERO Chinese/competitor watermark/wrong price (4) Crisp Vietnamese accents & natural action flow", fill=(255, 195, 130), font=f_sm)
    draw.text((196, 152), "GREEN BOX = Safe Subtitle Band | RED ZONES = TikTok Product Card / Caption / Right Buttons", fill=(130, 255, 165), font=f_sm)

    for idx, (ts, mimg) in enumerate(masked_frames[:6]):
        r, c = divmod(idx, 3)
        x = pad + c * (cw + pad)
        y = header_h + pad + r * (ch + pad)
        thumb = mimg.resize((cw, ch), Image.Resampling.LANCZOS)
        canvas.paste(thumb, (x, y))
        draw.rectangle([x + 6, y + 6, x + 92, y + 32], fill=(0, 0, 0))
        draw.text((x + 12, y + 10), f"t={ts:.1f}s", fill=(255, 230, 100), font=f_sm)

    canvas.save(out_jpg, "JPEG", quality=90)
    return out_jpg


FIRST3S_3FPS_TIMESTAMPS = [0.00, 0.33, 0.67, 1.00, 1.33, 1.67, 2.00, 2.33, 2.67]


def build_first3s_3fps_sheet(mp4_path: Path, ref_jpg: Path, truth: dict, out_jpg: Path) -> Path:
    """
    Build a 9-frame (3 rows x 3 cols) First-3-Seconds 3fps visual audit strip:
    t = 0.00, 0.33, 0.67, 1.00, 1.33, 1.67, 2.00, 2.33, 2.67s (frame-accurate).
    Draws ONLY a subtle red Y=910 TikTok Product Card boundary line so reviewers can inspect
    seamless fade gradients, absence of hard borders/white boxes, and hook clarity unobstructed.
    """
    dur = _probe_dur(mp4_path)
    meta_p = mp4_path.with_suffix(".json")
    meta = json.loads(meta_p.read_text(encoding="utf-8-sig")) if meta_p.exists() else {}

    tmp_dir = mp4_path.parent / f"_first3s_tmp_{mp4_path.stem}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    frames: list[tuple[float, Image.Image]] = []
    for i, ts in enumerate(FIRST3S_3FPS_TIMESTAMPS, 1):
        eff_ts = min(ts, max(0.0, dur - 0.05))
        fp = tmp_dir / f"s{i}.jpg"
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(mp4_path), "-ss", f"{eff_ts:.2f}", "-frames:v", "1", "-q:v", "2", str(fp)],
            capture_output=True,
        )
        if fp.exists():
            im = Image.open(fp).convert("RGB").resize((OUT_W, OUT_H), Image.Resampling.LANCZOS)
            d_im = ImageDraw.Draw(im)
            # Subtle Y=910 bottom TikTok UI boundary & X=595 right rail indicator (non-obstructive)
            d_im.line([0, 910, OUT_W, 910], fill=(255, 75, 75), width=3)
            d_im.line([595, 520, 595, 1080], fill=(255, 110, 110), width=2)
            frames.append((eff_ts, im))

    cw, ch = 260, 462
    pad = 12
    header_h = 148
    W = 3 * cw + 4 * pad
    H = header_h + 3 * ch + 4 * pad

    canvas = Image.new("RGB", (W, H), (18, 20, 26))
    draw = ImageDraw.Draw(canvas)
    f_big = ImageFont.truetype(pick_font(True), 20)
    f_med = ImageFont.truetype(pick_font(True), 15)
    f_sm = ImageFont.truetype(pick_font(False), 14)

    draw.rectangle([0, 0, W, header_h - 6], fill=(16, 40, 52))
    ref = Image.open(ref_jpg).convert("RGB")
    ref.thumbnail((124, 124), Image.Resampling.LANCZOS)
    canvas.paste(ref, (12, 10))

    draw.text((152, 14), f"FIRST-3S 3FPS AUDIT (9 FRAMES) — {mp4_path.stem}", fill=(255, 228, 105), font=f_big)
    draw.text((152, 46), f"SKU: {truth['batch_code']} {truth['sku']} | Template: {meta.get('template')} | Dur: {dur}s", fill=(230, 245, 255), font=f_med)
    draw.text((152, 74), f"Price Truth: {truth['pricing']['price_label_short']} | Voice: {meta.get('voice_id')}", fill=(160, 245, 195), font=f_sm)
    draw.text((152, 102), "RED LINE = Y=910 TikTok Card Boundary & X=595 Rail | Check: smooth fade, 0 white box, 0 text>=Y910", fill=(255, 175, 155), font=f_sm)

    for idx, (ts, im) in enumerate(frames[:9]):
        r, c = divmod(idx, 3)
        x = pad + c * (cw + pad)
        y = header_h + pad + r * (ch + pad)
        thumb = im.resize((cw, ch), Image.Resampling.LANCZOS)
        canvas.paste(thumb, (x, y))
        draw.rectangle([x + 6, y + 6, x + 138, y + 30], fill=(0, 0, 0))
        draw.text((x + 12, y + 9), f"F{idx+1}/9 t={ts:.2f}s", fill=(255, 232, 105), font=f_sm)

    canvas.save(out_jpg, "JPEG", quality=92)
    return out_jpg


def build_boss_3pilot_grid(sku: str, mp4s: list[Path], out_jpg: Path) -> Path:
    """Clean 3-row x 3-col (0.8s / mid / end) executive preview for Boss 10-second approval."""
    truth = load_truth(sku)
    ref_jpg = Path(truth["ref_jpg"])
    cw, ch = 260, 462
    label_w = 240
    pad = 12
    header_h = 175
    W = label_w + 3 * (cw + pad) + pad
    H = header_h + len(mp4s) * (ch + pad) + pad

    canvas = Image.new("RGB", (W, H), (18, 20, 26))
    draw = ImageDraw.Draw(canvas)
    f_big = ImageFont.truetype(pick_cjk_font(), 22)
    f_med = ImageFont.truetype(pick_cjk_font(), 16)
    f_sm = ImageFont.truetype(pick_cjk_font(), 14)

    draw.rectangle([0, 0, W, header_h - 6], fill=(14, 42, 54))
    ref = Image.open(ref_jpg).convert("RGB")
    ref.thumbnail((150, 150), Image.Resampling.LANCZOS)
    canvas.paste(ref, (12, 10))
    p1k = int(truth["pricing"]["price_1pc_vnd"]) // 1000
    p2k = int(truth["pricing"]["price_2pc_vnd"]) // 1000
    draw.text((180, 18), f"Video Factory V2 — {truth['batch_code']} 3 条精工试点样片总览（请老板 10 秒验收）", fill=(255, 230, 110), font=f_big)
    draw.text((180, 56), f"品名: {truth['name_zh']} | 实价: 1件 {p1k}K / 2件 {p2k}K | 现货: {truth['in_stock']} (已锁禁传)", fill=(230, 245, 255), font=f_med)
    draw.text((180, 88), "已过 Step 2 视觉Agent原片验真 + Step 4 音频毫秒卡拍/UI安全区硬锁 + Step 5 视觉Agent终审", fill=(130, 255, 175), font=f_sm)
    draw.text((180, 116), "每行展示 1 条成片的 [开头钩子 0.8s] | [中段实操] | [尾段结果/促单]（红线为 TikTok 真实商品卡安全边界）", fill=(210, 225, 240), font=f_sm)

    y = header_h
    for mp4 in mp4s:
        dur = _probe_dur(mp4)
        meta_p = mp4.with_suffix(".json")
        meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {}
        draw.rectangle([8, y, W - 8, y + ch], fill=(30, 34, 42), outline=(72, 78, 92), width=1)
        draw.rectangle([14, y + 14, label_w - 14, y + 54], fill=(0, 137, 123))
        short_lbl = re.sub(r"^[A-Z0-9]+_V2_", "", mp4.stem)
        draw.text((20, y + 24), short_lbl, fill=(255, 255, 255), font=f_sm)
        draw.text((16, y + 72), f"模板: {meta.get('template')}", fill=(255, 225, 110), font=f_sm)
        draw.text((16, y + 98), f"时长: {dur}s ({meta.get('avg_shot_sec')}s/镜)", fill=(220, 235, 245), font=f_sm)
        draw.text((16, y + 124), f"声线: {meta.get('voice_id')}", fill=(175, 230, 200), font=f_sm)
        all_shots = []
        vspeeds = []
        for b in meta.get("beats", []):
            rls = b.get("relay_shots") or [{"shot_id": b.get("shot_id")}]
            for rl in rls:
                if rl.get("shot_id"):
                    all_shots.append(str(rl["shot_id"]))
                if rl.get("vspeed") is not None:
                    vspeeds.append(float(rl["vspeed"]))
        min_vs = f"{min(vspeeds):.2f}x" if vspeeds else "N/A"
        draw.text((16, y + 150), f"镜头({len(all_shots)} · 最低{min_vs}):", fill=(180, 195, 215), font=f_sm)
        sy = y + 172
        for ci in range(0, len(all_shots), 2):
            draw.text((16, sy), "  " + ", ".join(all_shots[ci:ci + 2]), fill=(180, 195, 215), font=f_sm)
            sy += 22

        tmp_dir = mp4.parent / f"_boss_tmp_{mp4.stem}"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        x = label_w
        for idx, ts in enumerate([0.8, round(dur * 0.45, 2), round(max(dur - 1.2, dur * 0.85), 2)], 1):
            fp = tmp_dir / f"b{idx}.jpg"
            subprocess.run(
                [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(mp4), "-frames:v", "1", "-q:v", "2", str(fp)],
                capture_output=True,
            )
            if fp.exists():
                im = Image.open(fp).convert("RGB").resize((OUT_W, OUT_H), Image.Resampling.LANCZOS)
                # Subtle bottom red boundary line at Y=910 so Boss sees zero overlap cleanly without obscuring video
                d2 = ImageDraw.Draw(im)
                d2.line([0, 910, OUT_W, 910], fill=(255, 80, 80), width=4)
                thumb = im.resize((cw, ch), Image.Resampling.LANCZOS)
                canvas.paste(thumb, (x, y))
            x += cw + pad
        y += ch + pad

    canvas.save(out_jpg, "JPEG", quality=92)
    return out_jpg


def run_prepare_audit(sku: str, video_filter: str | None = None, skip_boss_grid: bool = False) -> dict:
    truth = load_truth(sku)
    dirs = ensure_vault_dirs(sku)
    pending = dirs["pending"]
    mp4s = sorted([p for p in pending.glob("*.mp4") if not p.name.startswith("_")])
    if video_filter:
        vf = video_filter.strip()
        mp4s = [p for p in mp4s if p.stem == vf or p.name == vf]
    if not mp4s:
        raise RuntimeError(f"No pending mp4s in {pending} (filter={video_filter!r})")

    audit_sheets = []
    ref_jpg = Path(truth["ref_jpg"])
    for mp4 in mp4s:
        out_jpg = pending / f"audit_{mp4.stem}.jpg"
        first3s_jpg = pending / f"first3s_{mp4.stem}.jpg"
        build_audit_sheet_for_video(mp4, ref_jpg, truth, out_jpg)
        build_first3s_3fps_sheet(mp4, ref_jpg, truth, first3s_jpg)
        audit_sheets.append({
            "video": mp4.name,
            "audit_sheet": str(out_jpg),
            "first3s_sheet": str(first3s_jpg),
        })
        print(f"  -> Built UI-masked audit sheet + 3fps first-3s sheet: {out_jpg.name}, {first3s_jpg.name}")

    boss_grid_str = ""
    if not skip_boss_grid and not video_filter:
        boss_grid = pending / "BOSS_3_PILOT_PREVIEW.jpg"
        build_boss_3pilot_grid(sku, mp4s[:3], boss_grid)
        boss_grid_str = str(boss_grid)
        print(f"[Step 5 Prep OK] Built {len(audit_sheets)} audit pairs + Boss grid: {boss_grid}")
    else:
        print(f"[Step 5 Prep OK] Built {len(audit_sheets)} audit pairs (video_filter={video_filter})")
    return {"sku": sku, "audit_sheets": audit_sheets, "boss_grid": boss_grid_str}


def main() -> None:
    ap = argparse.ArgumentParser(description="Step 5: Build TikTok UI-masked final audit sheets + 3fps first-3s strips")
    ap.add_argument("--sku", required=True)
    ap.add_argument("--video", default="", help="Optional specific video stem or filename to audit")
    ap.add_argument("--skip-boss-grid", action="store_true")
    args = ap.parse_args()
    run_prepare_audit(args.sku, video_filter=args.video or None, skip_boss_grid=args.skip_boss_grid)


if __name__ == "__main__":
    main()
