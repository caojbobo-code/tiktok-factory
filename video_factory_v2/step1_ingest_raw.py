#!/usr/bin/env python3
"""
Step 1 — Ingest Raw Videos into 01_raw_inbox/{sku}/ & Build Numbered 4-Frame Contact Sheets.
STRICT RULE: NEVER slice or move unverified raw videos into clean shots.
Every batch outputs high-res numbered contact sheets (with ref.jpg pinned at top)
ready for our Multimodal Visual Reviewer Subagent (ZERO local 4080!).
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from config import FFMPEG, ensure_vault_dirs, load_truth, pick_font


def _probe_video(path: Path) -> tuple[float, int, int]:
    pr = subprocess.run(
        [FFMPEG, "-hide_banner", "-i", str(path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    err = pr.stderr or ""
    dur = 0.0
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err)
    if m:
        dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    w, h = 0, 0
    for rm in re.finditer(r"Stream.*Video:.*?,\s*(\d{3,4})x(\d{3,4})", err):
        w, h = int(rm.group(1)), int(rm.group(2))
        break
    return round(dur, 2), w, h


def _sha1_head(path: Path) -> str:
    h = hashlib.sha1()
    with path.open("rb") as f:
        h.update(f.read(262144))
    h.update(str(path.stat().st_size).encode("utf-8"))
    return h.hexdigest()[:12]


def _extract_4frames(video_path: Path, dur: float, out_dir: Path, vid_id: str) -> list[Path]:
    pcts = [0.15, 0.38, 0.62, 0.84]
    paths: list[Path] = []
    for idx, pct in enumerate(pcts, 1):
        ts = max(0.3, min(dur - 0.3, dur * pct))
        fp = out_dir / f"{vid_id}_f{idx}.jpg"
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
                str(video_path),
                "-frames:v",
                "1",
                "-vf",
                "scale=240:-2:force_original_aspect_ratio=decrease",
                "-q:v",
                "3",
                str(fp),
            ],
            capture_output=True,
        )
        if fp.exists() and fp.stat().st_size > 1000:
            paths.append(fp)
    return paths


def _build_contact_sheet(
    sheet_idx: int,
    rows: list[dict],
    ref_jpg: Path,
    truth: dict,
    out_path: Path,
) -> Path:
    cell_w, cell_h = 220, 320
    label_w = 180
    pad = 10
    header_h = 210
    cols = 4
    canvas_w = label_w + cols * (cell_w + pad) + pad
    canvas_h = header_h + len(rows) * (cell_h + pad) + pad

    canvas = Image.new("RGB", (canvas_w, canvas_h), (24, 26, 32))
    draw = ImageDraw.Draw(canvas)
    f_big = ImageFont.truetype(pick_font(True), 24)
    f_med = ImageFont.truetype(pick_font(True), 18)
    f_sm = ImageFont.truetype(pick_font(False), 15)

    # Header bar with real product reference photo
    draw.rectangle([0, 0, canvas_w, header_h - 6], fill=(15, 36, 48))
    ref = Image.open(ref_jpg).convert("RGB")
    ref.thumbnail((185, 185), Image.Resampling.LANCZOS)
    canvas.paste(ref, (12, 10))
    draw.text((215, 16), f"STEP 2 INTAKE AUDIT — SHEET #{sheet_idx:02d} | SKU: {truth['batch_code']} {truth['sku']}", fill=(255, 225, 100), font=f_big)
    draw.text((215, 52), f"LOCK: {truth['visual_identity_lock'][:115]}", fill=(235, 245, 255), font=f_sm)
    draw.text((215, 76), f"LOCK+: {truth['visual_identity_lock'][115:230]}", fill=(235, 245, 255), font=f_sm)
    forbid_s = " | ".join(truth.get("forbidden_visuals") or [])
    draw.text((215, 106), f"FORBID: {forbid_s[:115]}", fill=(255, 130, 130), font=f_sm)
    draw.text((215, 136), "RULE: PASS only if 100% SAME product (shape + color + mechanism) & clean usable frames.", fill=(130, 255, 175), font=f_med)
    draw.text((215, 166), "REJECT if different color/shape/tool, heavy watermark/handle, wrong price badge, or blurry.", fill=(255, 190, 120), font=f_sm)

    y = header_h
    for row in rows:
        vid_id = row["id"]
        draw.rectangle([6, y, canvas_w - 6, y + cell_h], fill=(35, 38, 46), outline=(70, 76, 90), width=1)
        draw.rectangle([10, y + 10, label_w - 10, y + 54], fill=(22, 118, 210))
        draw.text((22, y + 18), vid_id, fill=(255, 255, 255), font=f_big)
        draw.text((14, y + 70), f"Dur: {row['duration']}s", fill=(220, 230, 240), font=f_sm)
        draw.text((14, y + 92), f"Res: {row['width']}x{row['height']}", fill=(200, 210, 225), font=f_sm)
        draw.text((14, y + 114), f"Size: {row['size_mb']}MB", fill=(180, 195, 210), font=f_sm)
        fname = row["filename"]
        draw.text((14, y + 146), fname[:18], fill=(160, 170, 185), font=f_sm)
        draw.text((14, y + 166), fname[18:36], fill=(160, 170, 185), font=f_sm)

        x = label_w
        for fpath in row["frame_paths"][:4]:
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


def run_ingest(
    sku: str,
    source_dir: Path,
    limit: int = 50,
    per_sheet: int = 10,
    workers: int = 6,
    offset: int = 0,
) -> dict:
    truth = load_truth(sku)
    dirs = ensure_vault_dirs(sku)
    inbox = dirs["inbox"]
    frames_tmp = inbox / "_frames_tmp"
    sheets_dir = inbox / "_audit_sheets"
    frames_tmp.mkdir(parents=True, exist_ok=True)
    sheets_dir.mkdir(parents=True, exist_ok=True)

    candidates = sorted(
        [p for p in source_dir.glob("*.mp4") if p.is_file() and p.stat().st_size >= 120_000],
        key=lambda p: p.stat().st_size,
        reverse=True,
    )
    print(f"[Step 1] Found {len(candidates)} candidate raw mp4s in {source_dir}")

    # Prefer crisp vertical/good-size videos first; deduplicate by head SHA1
    seen_hashes: set[str] = set()
    selected: list[tuple[Path, str]] = []
    for p in candidates:
        h = _sha1_head(p)
        if h in seen_hashes:
            continue
        seen_hashes.add(h)
        selected.append((p, h))
        if len(selected) >= (offset + limit) * 2:
            break

    # Probe duration & resolution in parallel
    probed: list[dict] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_probe_video, p): (p, h) for p, h in selected}
        for fut in as_completed(futs):
            p, h = futs[fut]
            dur, w, hgt = fut.result()
            if dur < 5.0 or dur > 120.0 or w < 360 or hgt < 360:
                continue
            probed.append({
                "src": p,
                "sha1": h,
                "duration": dur,
                "width": w,
                "height": hgt,
                "size_mb": round(p.stat().st_size / 1_048_576, 2),
                "vertical_score": 1 if hgt >= w else 0,
            })

    # Prioritize vertical videos (9:16) with ideal length 8-45s
    probed.sort(key=lambda r: (-r["vertical_score"], -(1 if 8 <= r["duration"] <= 45 else 0), -r["width"] * r["height"]))
    probed = probed[offset : offset + limit]
    print(f"[Step 1] Selected {len(probed)} deduped valid raw videos (offset={offset}, limit={limit})")

    mpath = inbox / "inbox_manifest.json"
    existing_manifest = json.loads(mpath.read_text(encoding="utf-8")) if (offset > 0 and mpath.exists()) else {"items": [], "sheets": []}
    start_vid_num = len(existing_manifest.get("items", []))
    start_sheet_num = len(existing_manifest.get("sheets", []))

    items: list[dict] = []
    for i, r in enumerate(probed, start_vid_num + 1):
        vid_id = f"V{i:03d}"
        dst = inbox / f"{vid_id}_{r['sha1']}.mp4"
        if not dst.exists():
            shutil.copy2(r["src"], dst)
        r["id"] = vid_id
        r["filename"] = dst.name
        r["inbox_path"] = str(dst)
        r["source_name"] = r["src"].name
        items.append(r)

    # Extract 4 keyframes in parallel
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {
            ex.submit(_extract_4frames, Path(it["inbox_path"]), it["duration"], frames_tmp, it["id"]): it
            for it in items
        }
        for fut in as_completed(futs):
            it = futs[fut]
            it["frame_paths"] = [str(p) for p in fut.result()]

    items = [it for it in items if len(it.get("frame_paths", [])) >= 3]
    ref_jpg = Path(truth["ref_jpg"])

    if offset == 0:
        for old in sheets_dir.glob("sheet_*.jpg"):
            old.unlink()

    sheets: list[dict] = list(existing_manifest.get("sheets", [])) if offset > 0 else []
    for s_idx in range(0, len(items), per_sheet):
        chunk = items[s_idx : s_idx + per_sheet]
        sheet_num = start_sheet_num + (s_idx // per_sheet) + 1
        out_jpg = sheets_dir / f"sheet_{sheet_num:02d}.jpg"
        _build_contact_sheet(sheet_num, chunk, ref_jpg, truth, out_jpg)
        sheets.append({
            "sheet_num": sheet_num,
            "path": str(out_jpg),
            "ids": [c["id"] for c in chunk],
        })
        print(f"  -> Built {out_jpg.name} ({chunk[0]['id']}..{chunk[-1]['id']})")

    all_items = (list(existing_manifest.get("items", [])) if offset > 0 else []) + [
        {k: v for k, v in it.items() if k not in ("src", "frame_paths")}
        for it in items
    ]
    manifest = {
        "sku": sku,
        "source_dir": str(source_dir),
        "total_ingested": len(all_items),
        "sheets": sheets,
        "items": all_items,
    }
    mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[Step 1 OK] Manifest saved: {mpath} ({len(all_items)} total videos across {len(sheets)} sheets)")
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser(description="Step 1: Ingest raw videos & build contact sheets")
    ap.add_argument("--sku", required=True)
    ap.add_argument("--source-dir", required=True)
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--per-sheet", type=int, default=8)
    args = ap.parse_args()
    run_ingest(args.sku, Path(args.source_dir), limit=args.limit, per_sheet=args.per_sheet, offset=args.offset)


if __name__ == "__main__":
    main()
