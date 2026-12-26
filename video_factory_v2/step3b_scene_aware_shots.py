#!/usr/bin/env python3
"""
Step 3B — Scene-Aware Clean Shot Extractor for Zero-Text Verified Master Videos.
Detects exact scene cuts via FFmpeg `select='gt(scene,0.28)'` so EVERY extracted shot
is a 100% continuous single-camera take (ZERO mid-shot awkward scene jumps!).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image

from config import FFMPEG, OUT_FPS, OUT_H, OUT_W, ensure_vault_dirs, load_truth
from step3_slice_clean_shots import _build_shot_sheet, _extract_3frames, _frame_stats, _probe_dur


def detect_scene_cuts(video_path: Path, threshold: float = 0.28) -> list[float]:
    pr = subprocess.run(
        [
            FFMPEG,
            "-hide_banner",
            "-i",
            str(video_path),
            "-vf",
            f"select='gt(scene,{threshold})',showinfo",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    cuts = [0.0]
    for m in re.finditer(r"pts_time:(\d+(?:\.\d+)?)", pr.stderr or ""):
        t = round(float(m.group(1)), 2)
        if t - cuts[-1] >= 0.4:
            cuts.append(t)
    dur = _probe_dur(video_path)
    if dur - cuts[-1] >= 0.4:
        cuts.append(dur)
    return cuts


def slice_scene_aware(sku: str, video_ids: list[str], min_scene_sec: float = 1.6) -> dict:
    truth = load_truth(sku)
    dirs = ensure_vault_dirs(sku)
    ver = json.loads((dirs["verified"] / "verified_manifest.json").read_text(encoding="utf-8"))
    by_id = {v["id"]: v for v in ver.get("passed", [])}

    shots_dir = dirs["shots"]
    frames_tmp = shots_dir / "_frames_tmp_sc"
    sheets_dir = shots_dir / "_shot_sheets"
    frames_tmp.mkdir(parents=True, exist_ok=True)
    sheets_dir.mkdir(parents=True, exist_ok=True)

    new_shots: list[dict] = []
    for vid in video_ids:
        vrec = by_id.get(vid)
        if not vrec:
            continue
        src = Path(vrec["verified_path"])
        cuts = detect_scene_cuts(src, threshold=0.26)
        print(f"  [{vid}] detected {len(cuts)-1} scene intervals: {cuts}")
        s_idx = 0
        for a, b in zip(cuts[:-1], cuts[1:]):
            # Inset 0.12s from both edges to guarantee ZERO bleed from neighboring scene
            st = round(a + 0.12, 2)
            ed = round(b - 0.12, 2)
            seg_dur = round(ed - st, 2)
            if seg_dur < min_scene_sec:
                continue
            seg_dur = min(seg_dur, 4.8)
            s_idx += 1
            sid = f"{vid}_S{s_idx:02d}"
            dst = shots_dir / f"{sid}.mp4"
            vf = f"scale={OUT_W}:{OUT_H}:force_original_aspect_ratio=increase,crop={OUT_W}:{OUT_H},fps={OUT_FPS}"
            subprocess.run(
                [
                    FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", f"{st:.2f}", "-t", f"{seg_dur:.2f}",
                    "-i", str(src), "-vf", vf, "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                    str(dst),
                ],
                capture_output=True,
            )
            if not dst.exists() or dst.stat().st_size < 25_000:
                continue
            fpaths = _extract_3frames(dst, seg_dur, frames_tmp, sid)
            if len(fpaths) < 3:
                dst.unlink(missing_ok=True)
                continue
            means, stds, arrs = [], [], []
            for fp in fpaths:
                m, s = _frame_stats(fp)
                means.append(m)
                stds.append(s)
                arrs.append(np.asarray(Image.open(fp).convert("L").resize((64, 64)), dtype=np.float32))
            if min(means) < 18 or max(means) > 246 or min(stds) < 12:
                dst.unlink(missing_ok=True)
                continue
            motion = float(np.mean(np.abs(arrs[2] - arrs[0])) + np.mean(np.abs(arrs[1] - arrs[0]))) / 2.0
            new_shots.append({
                "shot_id": sid,
                "source_vid": vid,
                "source_file": vrec["filename"],
                "path": str(dst),
                "start_sec": st,
                "duration": seg_dur,
                "motion_score": round(motion, 1),
                "avg_luma": round(sum(means) / len(means), 1),
                "single_take_scene_aware": True,
                "frame_paths": [str(p) for p in fpaths],
            })

    # Append into shots_manifest.json cleanly
    mpath = shots_dir / "shots_manifest.json"
    manifest = json.loads(mpath.read_text(encoding="utf-8")) if mpath.exists() else {"sku": sku, "shots": [], "sheets": []}
    existing_ids = {s["shot_id"] for s in manifest["shots"]}
    for ns in new_shots:
        row = {k: v for k, v in ns.items() if k != "frame_paths"}
        if row["shot_id"] not in existing_ids:
            manifest["shots"].append(row)
            existing_ids.add(row["shot_id"])

    # Build clean scene-aware contact sheet(s)
    ref_jpg = Path(truth["ref_jpg"])
    sc_sheets = []
    for i in range(0, len(new_shots), 10):
        chunk = new_shots[i : i + 10]
        snum = 90 + (i // 10) + 1
        out_jpg = sheets_dir / f"shot_sheet_sc_{i//10 + 1:02d}.jpg"
        _build_shot_sheet(snum, chunk, ref_jpg, truth, out_jpg)
        sc_sheets.append({"sheet_num": snum, "path": str(out_jpg), "shot_ids": [c["shot_id"] for c in chunk]})
        print(f"  -> Built {out_jpg.name} ({chunk[0]['shot_id']}..{chunk[-1]['shot_id']})")

    manifest["scene_aware_sheets"] = sc_sheets
    manifest["total_clean_shots"] = len(manifest["shots"])
    mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[Step 3B OK] Extracted {len(new_shots)} single-take scene-aware shots across {len(sc_sheets)} sheet(s)")
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser(description="Step 3B: Scene-aware single-take shot extraction")
    ap.add_argument("--sku", required=True)
    ap.add_argument("--vids", required=True, help="Comma-separated verified video IDs, e.g. V054,V077,V078")
    ap.add_argument("--min-sec", type=float, default=1.6)
    args = ap.parse_args()
    vids = [x.strip() for x in args.vids.split(",") if x.strip()]
    slice_scene_aware(args.sku, vids, min_scene_sec=args.min_sec)


if __name__ == "__main__":
    main()
