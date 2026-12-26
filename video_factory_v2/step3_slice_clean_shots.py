#!/usr/bin/env python3
"""
Step 3 — Slice ONLY Agent-Verified Raw Videos (02_verified_raw/{sku}/) into Clean Shots
(03_clean_shots/{sku}/) & Build Numbered Shot Contact Sheets for Visual Role Tagging (H/D/R/C).
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import re
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from config import FFMPEG, OUT_FPS, OUT_H, OUT_W, ensure_vault_dirs, load_truth, pick_font


def _probe_dur(path: Path) -> float:
    pr = subprocess.run(
        [FFMPEG, "-hide_banner", "-i", str(path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", pr.stderr or "")
    return round(int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)), 2) if m else 0.0


def _frame_stats(img_path: Path) -> tuple[float, float]:
    im = Image.open(img_path).convert("L")
    arr = np.asarray(im, dtype=np.float32)
    return float(arr.mean()), float(arr.std())


def _extract_3frames(clip_path: Path, dur: float, out_dir: Path, sid: str) -> list[Path]:
    paths: list[Path] = []
    for idx, pct in enumerate([0.15, 0.50, 0.85], 1):
        ts = max(0.15, min(dur - 0.15, dur * pct))
        fp = out_dir / f"{sid}_f{idx}.jpg"
        subprocess.run(
            [
                FFMPEG,
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-ss",
                f"{ts:.2f}",
                "-i",
                str(clip_path),
                "-frames:v",
                "1",
                "-vf",
                "scale=220:-2",
                "-q:v",
                "3",
                str(fp),
            ],
            capture_output=True,
        )
        if fp.exists() and fp.stat().st_size > 800:
            paths.append(fp)
    return paths


def _slice_one_video(vrec: dict, shots_dir: Path, frames_tmp: Path, clip_len: float = 4.2, max_clips: int = 4) -> list[dict]:
    src = Path(vrec["verified_path"])
    if not src.exists():
        return []
    dur = _probe_dur(src)
    if dur < 3.2:
        return []

    usable_start = 0.4
    usable_end = max(usable_start + 2.8, dur - 0.4)
    span = usable_end - usable_start
    n_clips = min(max_clips, max(1, int(span // 3.4)))
    if n_clips == 1:
        starts = [usable_start]
    else:
        step = (span - min(clip_len, span)) / max(1, n_clips - 1)
        starts = [round(usable_start + i * step, 2) for i in range(n_clips)]

    out_rows: list[dict] = []
    for c_idx, st in enumerate(starts, 1):
        seg_dur = round(min(clip_len, usable_end - st), 2)
        if seg_dur < 2.6:
            continue
        sid = f"{vrec['id']}_C{c_idx}"
        dst = shots_dir / f"{sid}.mp4"
        # Clean 9:16 upscale/crop, strip original audio to prevent competitor BGM/voice leaks
        vf = f"scale={OUT_W}:{OUT_H}:force_original_aspect_ratio=increase,crop={OUT_W}:{OUT_H},fps={OUT_FPS}"
        cmd = [
            FFMPEG,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{st:.2f}",
            "-t",
            f"{seg_dur:.2f}",
            "-i",
            str(src),
            "-vf",
            vf,
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            str(dst),
        ]
        subprocess.run(cmd, capture_output=True)
        if not dst.exists() or dst.stat().st_size < 30_000:
            continue

        fpaths = _extract_3frames(dst, seg_dur, frames_tmp, sid)
        if len(fpaths) < 3:
            dst.unlink(missing_ok=True)
            continue

        # Reject black / blown-out / frozen frames
        means, stds = [], []
        arrs = []
        for fp in fpaths:
            m, s = _frame_stats(fp)
            means.append(m)
            stds.append(s)
            arrs.append(np.asarray(Image.open(fp).convert("L").resize((64, 64)), dtype=np.float32))
        if min(means) < 18 or max(means) > 246 or min(stds) < 12:
            dst.unlink(missing_ok=True)
            continue
        motion_diff = float(np.mean(np.abs(arrs[2] - arrs[0])) + np.mean(np.abs(arrs[1] - arrs[0]))) / 2.0
        if motion_diff < 2.2:
            # Static/frozen image clip — reject
            dst.unlink(missing_ok=True)
            continue

        out_rows.append({
            "shot_id": sid,
            "source_vid": vrec["id"],
            "source_file": vrec["filename"],
            "path": str(dst),
            "start_sec": st,
            "duration": seg_dur,
            "motion_score": round(motion_diff, 1),
            "avg_luma": round(sum(means) / len(means), 1),
            "frame_paths": [str(p) for p in fpaths],
        })
    return out_rows


def _build_shot_sheet(sheet_idx: int, rows: list[dict], ref_jpg: Path, truth: dict, out_path: Path) -> Path:
    cell_w, cell_h = 210, 310
    label_w = 190
    pad = 10
    header_h = 185
    cols = 3
    canvas_w = label_w + cols * (cell_w + pad) + pad
    canvas_h = header_h + len(rows) * (cell_h + pad) + pad

    canvas = Image.new("RGB", (canvas_w, canvas_h), (22, 24, 30))
    draw = ImageDraw.Draw(canvas)
    f_big = ImageFont.truetype(pick_font(True), 22)
    f_med = ImageFont.truetype(pick_font(True), 17)
    f_sm = ImageFont.truetype(pick_font(False), 15)

    draw.rectangle([0, 0, canvas_w, header_h - 6], fill=(18, 42, 54))
    ref = Image.open(ref_jpg).convert("RGB")
    ref.thumbnail((160, 160), Image.Resampling.LANCZOS)
    canvas.paste(ref, (12, 10))
    draw.text((190, 14), f"STEP 3 SHOT ROLE TAGGING — SHEET #{sheet_idx:02d} ({truth['batch_code']})", fill=(255, 225, 100), font=f_big)
    draw.text((190, 48), "Assign each shot ONE role: H | D | R | C | DROP + lighting_group + score (1-10):", fill=(235, 245, 255), font=f_med)
    draw.text((190, 78), "  H = Hook (0-2.5s visceral rubbing/hairy skin contrast with white nano stone)", fill=(130, 255, 175), font=f_sm)
    draw.text((190, 100), "  D = Demo (hand circular rubbing white nano stone on leg/arm smoothly)", fill=(150, 220, 255), font=f_sm)
    draw.text((190, 122), "  R = Result (smooth clean skin, hair wiped off, rinsing stone, before/after)", fill=(255, 215, 130), font=f_sm)
    draw.text((190, 144), "  C = Closeup (white teardrop stone / hexagonal glass texture) | DROP = text clutter/blur/no product", fill=(255, 145, 145), font=f_sm)

    y = header_h
    for row in rows:
        sid = row["shot_id"]
        draw.rectangle([6, y, canvas_w - 6, y + cell_h], fill=(34, 37, 45), outline=(70, 76, 90), width=1)
        draw.rectangle([10, y + 10, label_w - 10, y + 50], fill=(0, 137, 123))
        draw.text((20, y + 16), sid, fill=(255, 255, 255), font=f_big)
        draw.text((14, y + 66), f"Src: {row['source_vid']}", fill=(220, 230, 240), font=f_sm)
        draw.text((14, y + 88), f"Dur: {row['duration']}s", fill=(200, 215, 230), font=f_sm)
        draw.text((14, y + 110), f"Motion: {row['motion_score']}", fill=(180, 220, 195), font=f_sm)
        draw.text((14, y + 132), f"Luma: {row['avg_luma']}", fill=(180, 195, 210), font=f_sm)
        draw.text((14, y + 165), "Start | Mid | End", fill=(150, 165, 180), font=f_sm)

        x = label_w
        for fpath in row["frame_paths"][:3]:
            try:
                im = Image.open(fpath).convert("RGB")
                im.thumbnail((cell_w - 6, cell_h - 10), Image.Resampling.LANCZOS)
                ox = x + (cell_w - im.width) // 2
                oy = y + (cell_h - im.height) // 2
                canvas.paste(im, (ox, oy))
            except Exception:
                pass
            x += cell_w + pad
        y += cell_h + pad

    canvas.save(out_path, "JPEG", quality=88)
    return out_path


def run_slice(sku: str, max_clips_per_vid: int = 4, per_sheet: int = 10, workers: int = 4) -> dict:
    truth = load_truth(sku)
    dirs = ensure_vault_dirs(sku)
    ver_manifest_p = dirs["verified"] / "verified_manifest.json"
    if not ver_manifest_p.exists():
        raise FileNotFoundError(f"Step 2 gate failed: {ver_manifest_p} missing! Run visual intake audit first.")

    ver = json.loads(ver_manifest_p.read_text(encoding="utf-8"))
    passed = ver.get("passed", [])
    if not passed:
        raise RuntimeError(f"Step 2 gate failed: 0 verified raw videos for {sku}!")

    shots_dir = dirs["shots"]
    frames_tmp = shots_dir / "_frames_tmp"
    sheets_dir = shots_dir / "_shot_sheets"
    frames_tmp.mkdir(parents=True, exist_ok=True)
    sheets_dir.mkdir(parents=True, exist_ok=True)

    all_shots: list[dict] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_slice_one_video, v, shots_dir, frames_tmp, 4.4, max_clips_per_vid): v for v in passed}
        for fut in as_completed(futs):
            all_shots.extend(fut.result())

    all_shots.sort(key=lambda x: x["shot_id"])
    ref_jpg = Path(truth["ref_jpg"])

    for old in sheets_dir.glob("shot_sheet_*.jpg"):
        old.unlink()

    sheets: list[dict] = []
    for i in range(0, len(all_shots), per_sheet):
        chunk = all_shots[i : i + per_sheet]
        snum = i // per_sheet + 1
        out_jpg = sheets_dir / f"shot_sheet_{snum:02d}.jpg"
        _build_shot_sheet(snum, chunk, ref_jpg, truth, out_jpg)
        sheets.append({"sheet_num": snum, "path": str(out_jpg), "shot_ids": [c["shot_id"] for c in chunk]})
        print(f"  -> Built {out_jpg.name} ({chunk[0]['shot_id']}..{chunk[-1]['shot_id']})")

    manifest = {
        "sku": sku,
        "verified_videos_used": len(passed),
        "total_clean_shots": len(all_shots),
        "sheets": sheets,
        "shots": [{k: v for k, v in s.items() if k != "frame_paths"} for s in all_shots],
    }
    mpath = shots_dir / "shots_manifest.json"
    mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # Initialize anti-dedup usage ledger if not present
    ledger_p = shots_dir / "clip_usage_ledger.json"
    if not ledger_p.exists():
        ledger_p.write_text(json.dumps({"sku": sku, "uses": {}}, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[Step 3 OK] Sliced {len(all_shots)} clean motion shots from {len(passed)} verified videos -> {mpath}")
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser(description="Step 3: Slice verified raw videos into clean shots")
    ap.add_argument("--sku", required=True)
    ap.add_argument("--max-clips-per-vid", type=int, default=4)
    ap.add_argument("--per-sheet", type=int, default=10)
    args = ap.parse_args()
    run_slice(args.sku, max_clips_per_vid=args.max_clips_per_vid, per_sheet=args.per_sheet)


if __name__ == "__main__":
    main()
