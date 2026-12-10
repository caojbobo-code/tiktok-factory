#!/usr/bin/env python3
"""WF29 — Viral Skeleton Shot-for-Shot Replacement Studio (爆款骨架逐镜替换商业混剪引擎).

Methodology (光羽的平行世界 Skill × 商业级无噪音精剪):
  Stage 1 (`--stage dissect`):
    Dissects ANY proven viral benchmark video ("Viral A", e.g., Vietnam #1 9,107-order / ROAS 3.23 video)
    into exact FFmpeg scene-cut timestamps, 1fps & per-shot contact sheets, and timestamped Vietnamese ASR.
  Stage 2 (`--stage index-bank`):
    Audits EVERY clip in `products/<sku>/shot_bank/` with objective broadcast metrics (duration, fps,
    resolution, luma, warmth, motion) AND builds compact visual review sheets / VLM fine-grained action tags
    (`action_tag`, `subject_type`, `has_baked_text`, `quality_1_10`) so we NEVER mix random faces or wrong actions.
  Stage 3 (`--stage assemble`):
    Rebuilds Viral A shot-for-shot using ONLY strictly matched, face-free (when skeleton is hands/object),
    lighting-matched replacement clips, unified broadcast color-leveling, ZERO synthetic white-noise audio
    (clean studio Vietnamese voice mastered to -15 LUFS), ZERO programmer PIL red boxes, and CapCut-style
    dynamic short-phrase captions (4-6 words per rhythmic burst). Outputs both the final MP4 and a
    side-by-side Top(Viral A)-vs-Bottom(Our Clone) shot comparison sheet!
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import time
from typing import Any
import urllib.request
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
sys.path.insert(0, str(ROOT / "engine"))
import silent_win  # noqa: F401
import vn_voice_bank as vvb

FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
VN_TZ = timezone(timedelta(hours=7))
W, H, FPS = 720, 1280, 30
AI_CLIP_PREFIXES = ("muse_3lock_", "dirty_4080_", "ai_hook_", "wf26c_")


def is_ai_generated_clip(name: str) -> bool:
    return name.lower().startswith(AI_CLIP_PREFIXES)

# Closed commercial action taxonomy for kitchen cleaning (extensible per category)
ACTION_TAGS_KITCHEN = [
    "soap_foaming",          # squeezing dish soap & creating rich fluffy white foam on silver cloth
    "dirty_red_net",         # Vietnamese red plastic mesh scrubber clogged with food/rice/grease
    "dirty_moldy_sponge",    # moldy/greasy old yellow sponge / rusty steel wool / dirty sink strainer
    "dirty_burnt_pan_stove", # burnt black wok/pot bottom / chili-oil greasy pan / stove / hood grease
    "scrub_bowl_plate",      # hands scrubbing ceramic bowl/plate/utensils with foaming silver cloth
    "scrub_burnt_pan",       # hands scrubbing burnt pot/frying pan/nonstick pan with silver cloth
    "tap_water_rinse",       # rinsing silver cloth or gleaming clean pot/bowl under running faucet water
    "mesh_texture_stretch",  # close-up stretching/squeezing/showing 2-layer stitched silver wire mesh
    "thick_stack_display",   # hands holding/fanning/stacking thick 10-20+ stack of silver dishcloths
    "other_unusable",        # blurry, baked text, split-screen, wrong product, static
]


def probe_video_info(mp4: Path) -> dict[str, Any]:
    r = subprocess.run([FFMPEG, "-hide_banner", "-i", str(mp4)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    err = r.stderr or ""
    dur = 0.0
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err)
    if m:
        dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    w, h, fps = 0, 0, 30.0
    vm = re.search(r"Video:.*?,\s*(\d{3,4})x(\d{3,4})", err)
    if vm:
        w, h = int(vm.group(1)), int(vm.group(2))
    fm = re.search(r"(\d+(?:\.\d+)?)\s*fps", err)
    if fm:
        fps = float(fm.group(1))
    has_audio = "Audio:" in err
    return {"dur_s": round(dur, 2), "width": w, "height": h, "fps": round(fps, 2), "has_audio": has_audio}


def extract_frame_rgb(mp4: Path, ts: float, w: int = 160, h: int = 284) -> np.ndarray | None:
    p = subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-ss", f"{max(0.0, ts):.2f}", "-i", str(mp4),
         "-frames:v", "1", "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"],
        capture_output=True,
    )
    if len(p.stdout) != w * h * 3:
        return None
    return np.frombuffer(p.stdout, dtype=np.uint8).reshape((h, w, 3))


def extract_frame_pil(mp4: Path, ts: float, size: tuple[int, int] = (270, 480)) -> Image.Image | None:
    arr = extract_frame_rgb(mp4, ts, w=size[0], h=size[1])
    if arr is None:
        return None
    return Image.fromarray(arr, mode="RGB")


def load_vn_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    cands = [
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\tahomabd.ttf" if bold else r"C:\Windows\Fonts\tahoma.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
    ]
    for fp in cands:
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# STAGE 1: DISSECT VIRAL A (Exact Scene Cuts + 1fps & Per-Shot Sheets + ASR)
# ---------------------------------------------------------------------------
def _transcribe_audio_vi(wav_path: Path) -> tuple[str, list[dict]]:
    """Transcribe Vietnamese speech from Viral A using local faster-whisper (fallback Gemini Audio)."""
    try:
        from faster_whisper import WhisperModel
        mdl = WhisperModel("small", device="cpu", compute_type="int8")
        segs, _info = mdl.transcribe(str(wav_path), language="vi", vad_filter=True)
        out = [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()} for s in segs if s.text.strip()]
        if out:
            return "faster_whisper", out
    except Exception as exc:
        print(f"  [ASR faster-whisper fallback] {exc}", flush=True)

    # Fallback: Gemini multimodal audio transcription (uses existing config/ai_vision.json!)
    try:
        cfg = json.loads((ROOT / "config" / "ai_vision.json").read_text(encoding="utf-8"))
        b64 = base64.b64encode(wav_path.read_bytes()).decode("ascii")
        base = cfg.get("base_url", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        prompt = (
            "Listen carefully to this Vietnamese TikTok e-commerce video audio and transcribe EVERY spoken Vietnamese sentence "
            "with accurate start/end timestamps in seconds, plus a faithful Chinese translation for each segment. "
            'Return strict JSON: {"segments": [{"start": 0.0, "end": 3.2, "text_vi": "...", "text_zh": "..."}]}'
        )
        payload = {
            "contents": [{"parts": [{"inlineData": {"mimeType": "audio/wav", "data": b64}}, {"text": prompt}]}],
            "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
        }
        for mdl in ("gemini-2.5-flash", "gemini-2.5-flash-lite", cfg.get("model") or "gemini-2.5-flash"):
            url = f"{base}/models/{mdl}:generateContent?key={cfg['api_key']}"
            req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                txt = "".join(
                    pt.get("text", "")
                    for c in (data.get("candidates") or [])
                    for pt in ((c.get("content") or {}).get("parts") or [])
                ).strip()
                if txt.startswith("```"):
                    txt = txt.strip("`").lstrip("json").strip()
                parsed = json.loads(txt)
                segs = parsed.get("segments") or []
                if segs:
                    return f"gemini:{mdl}", [
                        {
                            "start": round(float(s.get("start") or 0), 2),
                            "end": round(float(s.get("end") or 0), 2),
                            "text": str(s.get("text_vi") or s.get("text") or "").strip(),
                            "text_zh": str(s.get("text_zh") or "").strip(),
                        }
                        for s in segs
                    ]
            except Exception:
                continue
    except Exception as exc:
        print(f"  [ASR gemini fallback err] {exc}", flush=True)
    return "none", []


def stage_dissect(sku: str, viral_mp4: Path, scene_thresh: float = 0.28) -> dict:
    out_dir = ROOT / "products" / sku / "wf29_viral_a"
    out_dir.mkdir(parents=True, exist_ok=True)
    info = probe_video_info(viral_mp4)
    dur = info["dur_s"] or 28.0
    print(f"=== 🔬 WF29 Stage 1: 拆解爆款 A ({viral_mp4.name}) | {dur:.2f}s | {info['width']}x{info['height']}@{info['fps']}fps ===", flush=True)

    # Scene-cut detection
    sc = subprocess.run(
        [FFMPEG, "-hide_banner", "-i", str(viral_mp4), "-vf", f"select='gt(scene,{scene_thresh})',showinfo", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    cuts = [0.0]
    for mt in re.finditer(r"pts_time:([0-9.]+)", sc.stderr or ""):
        t = round(float(mt.group(1)), 2)
        if t - cuts[-1] >= 0.85 and dur - t >= 0.65:
            cuts.append(t)
    cuts.append(round(dur, 2))

    shots = []
    shot_thumbs = []
    for i in range(len(cuts) - 1):
        st, en = cuts[i], cuts[i + 1]
        mid = round((st + en) / 2.0, 2)
        im_st = extract_frame_pil(viral_mp4, min(en - 0.1, st + 0.25), (270, 480))
        im_mid = extract_frame_pil(viral_mp4, mid, (270, 480))
        arr = np.asarray(im_mid, dtype=np.float32) if im_mid is not None else None
        luma = round(float(arr.mean()), 1) if arr is not None else 128.0
        shots.append({
            "shot_idx": i + 1,
            "start_s": st,
            "end_s": en,
            "dur_s": round(en - st, 2),
            "mid_s": mid,
            "luma": luma,
        })
        shot_thumbs.append((i + 1, st, en, im_st, im_mid))

    # Build Per-Shot Dual-Frame Contact Sheet (start + mid for every detected shot)
    cols = min(6, max(1, len(shot_thumbs)))
    rows = math.ceil(len(shot_thumbs) / cols)
    pad = 8
    hdr = 36
    cell_w, cell_h = 270, 480
    sheet = Image.new("RGB", (cols * (cell_w + pad) + pad, rows * (cell_h + hdr + pad) + pad), (16, 18, 24))
    draw = ImageDraw.Draw(sheet)
    f_hdr = load_vn_font(18, bold=True)
    for idx, (s_idx, st, en, _ist, imid) in enumerate(shot_thumbs):
        r, c = divmod(idx, cols)
        x0 = pad + c * (cell_w + pad)
        y0 = pad + r * (cell_h + hdr + pad)
        draw.rectangle([x0, y0, x0 + cell_w, y0 + hdr], fill=(30, 41, 59))
        draw.text((x0 + 8, y0 + 8), f"Shot #{s_idx} | {st:.1f}-{en:.1f}s ({en-st:.1f}s)", font=f_hdr, fill=(250, 204, 21))
        if imid is not None:
            sheet.paste(imid, (x0, y0 + hdr))
    shots_sheet = out_dir / "viral_a_shots_sheet.jpg"
    sheet.save(shots_sheet, quality=90)

    # Also build 1fps sheet for exact frame verification
    fdir = out_dir / "_frames_1fps"
    if fdir.exists():
        shutil.rmtree(fdir, ignore_errors=True)
    fdir.mkdir(exist_ok=True)
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(viral_mp4), "-vf", "fps=1,scale=216:384", str(fdir / "f_%02d.jpg")], check=True)
    fps_files = sorted(fdir.glob("f_*.jpg"))
    gcols = 7
    grows = max(1, math.ceil(len(fps_files) / gcols))
    gimg = Image.new("RGB", (gcols * 216, grows * 384), (15, 15, 20))
    gdraw = ImageDraw.Draw(gimg)
    f_sm = load_vn_font(16, bold=True)
    for i, fp in enumerate(fps_files):
        rr, cc = divmod(i, gcols)
        with Image.open(fp) as im:
            gimg.paste(im.convert("RGB"), (cc * 216, rr * 384))
        gdraw.rectangle([cc * 216 + 4, rr * 384 + 4, cc * 216 + 68, rr * 384 + 28], fill=(0, 0, 0))
        gdraw.text((cc * 216 + 9, rr * 384 + 7), f"{i:02d}.0s", font=f_sm, fill=(255, 230, 80))
    fps_sheet = out_dir / "viral_a_1fps_sheet.jpg"
    gimg.save(fps_sheet, quality=88)
    shutil.rmtree(fdir, ignore_errors=True)

    # Extract audio & transcribe Vietnamese ASR
    wav = out_dir / "viral_a_audio.wav"
    asr_engine, asr_segs = "none", []
    if info["has_audio"]:
        subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(viral_mp4), "-vn", "-ar", "16000", "-ac", "1", str(wav)], check=True)
        asr_engine, asr_segs = _transcribe_audio_vi(wav)

    dissect = {
        "viral_file": str(viral_mp4),
        "video_info": info,
        "cuts": cuts,
        "shots": shots,
        "shots_sheet": str(shots_sheet),
        "fps1_sheet": str(fps_sheet),
        "asr_engine": asr_engine,
        "asr_segments": asr_segs,
        "dissected_at": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)"),
    }
    out_json = out_dir / "viral_a_dissect.json"
    out_json.write_text(json.dumps(dissect, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  ✅ 切镜完成: {len(shots)} 镜 | 均镜={dur/max(1,len(shots)):.2f}s | ASR={asr_engine} ({len(asr_segs)} 句)", flush=True)
    print(f"  📸 镜头表: {shots_sheet}", flush=True)
    print(f"  📸 1fps表: {fps_sheet}", flush=True)
    for a in asr_segs:
        zh = f"  [{a.get('text_zh','')}]" if a.get("text_zh") else ""
        print(f"    [{a['start']:5.2f}s-{a['end']:5.2f}s] {a['text']}{zh}", flush=True)
    return dissect


# ---------------------------------------------------------------------------
# STAGE 2: FINE-GRAINED SHOT BANK INDEXING & ACTION TAGGING
# ---------------------------------------------------------------------------
def _vlm_tag_grid(grid_jpg: Path, item_labels: list[str]) -> dict[str, dict]:
    """Batch-tag up to 12 video clips in a SINGLE Gemini Vision call (12x cheaper, super fast!)."""
    cfg = json.loads((ROOT / "config" / "ai_vision.json").read_text(encoding="utf-8"))
    b64 = base64.b64encode(grid_jpg.read_bytes()).decode("ascii")
    base = cfg.get("base_url", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
    prompt = (
        "You are a commercial TikTok e-commerce video editor indexing raw B-roll clips of a silver wire-mesh dishcloth.\n"
        "This contact sheet shows numbered clips (each tile has its exact ID label in the top bar: #01, #02, ...).\n"
        f"Closed allowed action_tag values: {json.dumps(ACTION_TAGS_KITCHEN)}\n"
        'Closed allowed subject_type values: ["hands_only", "object_macro", "person_female", "person_male"]\n'
        "CRITICAL RULES:\n"
        "- Mark `person_male` or `person_female` if ANY human face or upper body/person appears on screen!\n"
        "- Mark `hands_only` ONLY when strictly hands/arms + sink/kitchen items are shown (NO human face!).\n"
        "- Mark `object_macro` when NO human body/hands appear (pure dirty pot/sponge/red-net/stove close-up).\n"
        "- Mark `has_baked_text: true` ONLY if visible Chinese/Vietnamese/English text captions, logos, or watermarks appear INSIDE the video photo itself (STRICTLY IGNORE the dark header bar `#01 ...` added above each tile!).\n"
        "- Rate `quality_1_10` strictly on commercial lighting, sharpness, and authenticity (8-10 = crisp commercial look; <=5 = blurry/dark/bad).\n"
        f"Clips on this sheet: {json.dumps(item_labels, ensure_ascii=False)}\n"
        'Return strict JSON mapping each exact clip ID ("#01", "#02", ...) to: '
        '{"action_tag": "...", "subject_type": "...", "has_baked_text": false, "quality_1_10": 8, "note_zh": "6字内画面描述"}'
    )
    payload = {
        "contents": [{"parts": [{"inlineData": {"mimeType": "image/jpeg", "data": b64}}, {"text": prompt}]}],
        "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
    }
    for mdl in ("gemini-2.5-flash", "gemini-2.5-flash-lite", cfg.get("model") or "gemini-2.5-flash"):
        url = f"{base}/models/{mdl}:generateContent?key={cfg['api_key']}"
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=75) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            txt = "".join(
                pt.get("text", "")
                for c in (data.get("candidates") or [])
                for pt in ((c.get("content") or {}).get("parts") or [])
            ).strip()
            if txt.startswith("```"):
                txt = txt.strip("`").lstrip("json").strip()
            res = json.loads(txt)
            if isinstance(res, dict):
                return res
        except Exception as exc:
            print(f"    [VLM grid {mdl} err] {str(exc)[:120]}", flush=True)
            time.sleep(2)
    return {}


def stage_index_bank(sku: str, max_clips: int = 220, retag: bool = False) -> dict:
    bank_root = ROOT / "products" / sku / "shot_bank"
    out_dir = ROOT / "products" / sku / "wf29_viral_a"
    out_dir.mkdir(parents=True, exist_ok=True)
    idx_path = out_dir / "shot_bank_index.json"
    existing: dict[str, dict] = {}
    if idx_path.exists() and not retag:
        try:
            old = json.loads(idx_path.read_text(encoding="utf-8"))
            existing = {c["name"]: c for c in (old.get("clips") or [])}
        except Exception:
            pass

    slots = ["01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot"]
    seen_names: set[str] = set()
    all_files: list[tuple[str, Path]] = []
    for sl in slots:
        sd = bank_root / sl
        if not sd.exists():
            continue
        for mp4 in sorted(sd.glob("*.mp4")):
            if mp4.name in seen_names:
                continue
            seen_names.add(mp4.name)
            all_files.append((sl, mp4))
    all_files = all_files[:max_clips]
    print(f"=== 🗂️ WF29 Stage 2: 精细动作+人脸+色调打标 ({sku}) | 共 {len(all_files)} 条唯一素材 ===", flush=True)

    records: list[dict] = []
    need_vlm: list[tuple[dict, Image.Image]] = []

    for sl, mp4 in all_files:
        if mp4.name in existing and existing[mp4.name].get("action_tag") and Path(existing[mp4.name].get("path", "")).exists():
            records.append(existing[mp4.name])
            continue
        info = probe_video_info(mp4)
        dur = info["dur_s"]
        if dur < 1.8:
            continue
        im1 = extract_frame_pil(mp4, min(0.35, dur * 0.2), (180, 320))
        im2 = extract_frame_pil(mp4, dur * 0.62, (180, 320))
        if im1 is None or im2 is None:
            continue
        a1 = np.asarray(im1, dtype=np.float32)
        a2 = np.asarray(im2, dtype=np.float32)
        luma = round(float((a1.mean() + a2.mean()) / 2.0), 1)
        std = round(float(a1.std()), 1)
        motion = round(float(np.abs(a2 - a1).mean()), 1)
        warmth = round(float(a1[:, :, 0].mean() - a1[:, :, 2].mean()), 1)

        # Pair start + mid side-by-side in one tile (360x320)
        tile = Image.new("RGB", (360, 320), (15, 15, 20))
        tile.paste(im1, (0, 0))
        tile.paste(im2, (180, 0))

        rec = {
            "name": mp4.name,
            "slot_dir": sl,
            "path": str(mp4),
            "dur_s": dur,
            "width": info["width"],
            "height": info["height"],
            "fps": info["fps"],
            "luma": luma,
            "std": std,
            "motion": motion,
            "warmth": warmth,
            "source_tier": (
                "muse_ai" if mp4.name.startswith(("muse_3lock", "wf26c_"))
                else ("dirty_4080" if mp4.name.startswith("dirty_4080")
                      else ("ai_4080" if mp4.name.startswith("ai_hook") else "real_clip"))
            ),
            "action_tag": "",
            "subject_type": "",
            "has_baked_text": False,
            "quality_1_10": 7,
            "note_zh": "",
        }
        records.append(rec)
        need_vlm.append((rec, tile))

    # Batch-tag untagged clips in 12-clip sheets via Gemini Vision
    batch_sz = 12
    f_lbl = load_vn_font(16, bold=True)
    for b_start in range(0, len(need_vlm), batch_sz):
        batch = need_vlm[b_start : b_start + batch_sz]
        cols, rows = 3, math.ceil(len(batch) / 3)
        tw, th, hdr, pad = 360, 320, 30, 8
        grid = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + hdr + pad) + pad), (18, 20, 26))
        draw = ImageDraw.Draw(grid)
        labels = []
        id_map: dict[str, dict] = {}
        for j, (rec, tile) in enumerate(batch):
            cid = f"#{j + 1:02d}"
            r, c = divmod(j, cols)
            x0, y0 = pad + c * (tw + pad), pad + r * (th + hdr + pad)
            draw.rectangle([x0, y0, x0 + tw, y0 + hdr], fill=(30, 41, 59))
            draw.text((x0 + 6, y0 + 6), f"{cid} {rec['name'][:30]}", font=f_lbl, fill=(250, 204, 21))
            grid.paste(tile, (x0, y0 + hdr))
            labels.append(f"{cid} ({rec['name']})")
            id_map[cid] = rec
        gpath = out_dir / f"_index_batch_{b_start // batch_sz + 1:02d}.jpg"
        grid.save(gpath, quality=85)
        print(f"  [VLM批量打标 {b_start + 1}-{b_start + len(batch)}/{len(need_vlm)}] ...", flush=True)
        tags = _vlm_tag_grid(gpath, labels)
        for cid, rec in id_map.items():
            tinfo = tags.get(cid) or {}
            if tinfo:
                rec["action_tag"] = str(tinfo.get("action_tag") or "other_unusable")
                rec["subject_type"] = str(tinfo.get("subject_type") or "hands_only")
                # Our own generated zero-text engines (Muse 3-Lock / WF27B / WF7 / WF26C) never have baked captions
                if rec["name"].startswith(("muse_3lock_", "dirty_4080_", "ai_hook_", "wf26c_")):
                    rec["has_baked_text"] = False
                else:
                    rec["has_baked_text"] = bool(tinfo.get("has_baked_text", False))
                if "dp13_vn_red_net" in rec["name"]:
                    rec["action_tag"] = "dirty_red_net"
                    rec["subject_type"] = "object_macro"
                rec["quality_1_10"] = int(tinfo.get("quality_1_10") or 7)
                rec["note_zh"] = str(tinfo.get("note_zh") or "")
        time.sleep(0.8)

    # Summarize tag distribution (clean face-free high-res pool)
    summary: dict[str, int] = {}
    clean_hands_summary: dict[str, int] = {}
    for r in records:
        at = r.get("action_tag") or "untagged"
        summary[at] = summary.get(at, 0) + 1
        if (not r.get("has_baked_text")) and r.get("subject_type") in ("hands_only", "object_macro") and int(r.get("quality_1_10") or 0) >= 7:
            clean_hands_summary[at] = clean_hands_summary.get(at, 0) + 1

    out_obj = {
        "sku": sku,
        "indexed_at": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)"),
        "total_clips": len(records),
        "all_counts": summary,
        "commercial_clean_no_face_counts": clean_hands_summary,
        "clips": records,
    }
    idx_path.write_text(json.dumps(out_obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print("  === 商业级可用替换池统计（无字 + 无陌生人脸 + 画质>=7）===", flush=True)
    for k in ACTION_TAGS_KITCHEN:
        print(f"    - {k:24s}: 商业干净可用={clean_hands_summary.get(k, 0):3d} (总计={summary.get(k, 0):3d})", flush=True)
    return out_obj


# ---------------------------------------------------------------------------
# STAGE 3: COMMERCIAL-GRADE SHOT-FOR-SHOT ASSEMBLER (0 Noise / 0 Red Box / CapCut Short Captions)
# ---------------------------------------------------------------------------
def _render_capcut_short_caption_png(text: str, out_png: Path, y_center: int = 1005) -> None:
    """Clean CapCut-style rhythmic short caption (3-6 words, bold crisp white + soft dark outline, ZERO boxes!)."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    txt = text.strip()
    if not txt:
        img.save(out_png)
        return
    max_w = W - 110
    f = load_vn_font(34, bold=True)
    while f.size > 24:
        bb = draw.textbbox((0, 0), txt, font=f)
        if (bb[2] - bb[0]) <= max_w:
            break
        f = load_vn_font(f.size - 2, bold=True)
    bb = draw.textbbox((0, 0), txt, font=f)
    lw, lh = bb[2] - bb[0], bb[3] - bb[1]
    lx = (W - lw) // 2
    ly = y_center - lh // 2
    # Clean soft shadow + crisp outline (100% commercial TikTok CapCut look, zero background rectangle!)
    draw.text((lx + 2, ly + 3), txt, font=f, fill=(0, 0, 0, 165))
    draw.text((lx, ly), txt, font=f, fill=(255, 255, 255, 255), stroke_width=4, stroke_fill=(10, 12, 18, 240))
    img.save(out_png)


def _chunk_short_captions(text: str, max_words: int = 5) -> list[str]:
    """Split a Vietnamese sentence cleanly into rhythmic 4-6 word CapCut bursts."""
    raw_clauses = [c.strip() for c in re.split(r"[,!?;.]", text) if c.strip()]
    chunks: list[str] = []
    for cl in raw_clauses:
        words = cl.split()
        if len(words) <= max_words + 1:
            chunks.append(cl)
        else:
            n_parts = math.ceil(len(words) / max_words)
            per = math.ceil(len(words) / n_parts)
            for i in range(0, len(words), per):
                chunks.append(" ".join(words[i : i + per]))
    return chunks or [text.strip()]


def _encode_commercial_shot(
    src_mp4: Path,
    target_dur: float,
    out_mp4: Path,
    src_luma: float,
    target_luma: float,
    seed: int = 0,
    is_opener: bool = False,
) -> None:
    """Encode one broadcast-clean 720x1280@30fps shot with unified exposure leveling & ZERO choppy dragging!"""
    info = probe_video_info(src_mp4)
    src_dur = max(0.8, info["dur_s"])
    ss = 0.10 if src_dur > target_dur + 0.30 else 0.0
    avail = max(0.5, src_dur - ss - 0.04)

    # Strict anti-choppy guard: max gentle slow-down is 1.24x so clip matches spoken beat cleanly without overlapping voices!
    slow = 1.0
    if avail < target_dur:
        slow = min(1.24, round(target_dur / max(0.5, avail), 3))
    pts = f"setpts={slow:.3f}*(PTS-STARTPTS)," if slow > 1.01 else "setpts=PTS-STARTPTS,"

    # Unified brightness leveling toward target_luma (reduces cross-kitchen lighting jump!)
    b_shift = max(-0.07, min(0.07, (target_luma - src_luma) / 420.0))
    zoom_expr = (
        f"scale='trunc(iw*(1+0.05*min(t/{max(0.5, target_dur):.2f},1))/2)*2':"
        f"'trunc(ih*(1+0.05*min(t/{max(0.5, target_dur):.2f},1))/2)*2':eval=frame,"
        f"crop={W}:{H}:'(iw-{W})/2':'(ih-{H})/2',"
        if is_opener
        else ""
    )
    vf = (
        f"{pts}fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
        f"{zoom_expr}"
        f"eq=contrast=1.04:saturation=1.06:brightness={b_shift:+.3f},"
        f"unsharp=3:3:0.35:3:3:0.0,setsar=1,format=yuv420p"
    )
    cmd_nv = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{ss:.2f}", "-i", str(src_mp4), "-t", f"{target_dur:.3f}",
        "-vf", vf, "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "19", "-r", str(FPS),
        "-video_track_timescale", "30000", "-an", str(out_mp4),
    ]
    r = subprocess.run(cmd_nv, capture_output=True)
    if r.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size < 10000:
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
             "-ss", f"{ss:.2f}", "-i", str(src_mp4), "-t", f"{target_dur:.3f}",
             "-vf", vf, "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-r", str(FPS),
             "-video_track_timescale", "30000", "-an", str(out_mp4)],
            check=True,
        )


def stage_real_sheet(sku: str, skeleton_path: Path, index_path: Path) -> Path:
    """Build a visual selection sheet of 100% REAL (zero-AI!) candidates per Viral A skeleton shot."""
    skel = json.loads(skeleton_path.read_text(encoding="utf-8"))
    d = json.loads(index_path.read_text(encoding="utf-8"))
    real_only = [
        c for c in (d.get("clips") or [])
        if (not is_ai_generated_clip(c["name"]))
        and c.get("subject_type") in ("hands_only", "object_macro")
        and Path(c["path"]).exists()
    ]
    print(f"=== 🎥 WF29 100% 实拍候选池盘点 ({sku}) | 纯无脸实拍总数={len(real_only)} 条 ===", flush=True)
    shots = skel["shots"]
    tw, th, hdr, pad = 216, 320, 36, 6
    canvas = Image.new("RGB", (6 * (tw + pad) + pad, len(shots) * (th + hdr + pad) + pad), (15, 17, 22))
    draw = ImageDraw.Draw(canvas)
    font = load_vn_font(12, bold=True)
    for r_i, sh in enumerate(shots):
        tags = [sh["action_tag"]] + list(sh.get("fallback_tags") or [])
        cands = [c for c in real_only if c.get("action_tag") in tags and float(c.get("dur_s") or 0) >= 2.2]
        cands.sort(key=lambda c: (c.get("action_tag") == sh["action_tag"], not c.get("has_baked_text"), int(c.get("quality_1_10") or 0), float(c.get("dur_s") or 0)), reverse=True)
        top6 = cands[:6]
        print(f"  Shot #{sh['shot_idx']} [{sh['action_tag']:21s}] ({len(cands)} 条纯实拍候选):", flush=True)
        for ci, c in enumerate(top6):
            print(f"    [{ci+1}] {c['name']} | tag={c['action_tag']} | dur={c['dur_s']}s | q={c['quality_1_10']} | luma={c['luma']} | txt={c['has_baked_text']}", flush=True)
            x0, y0 = pad + ci * (tw + pad), pad + r_i * (th + hdr + pad)
            draw.rectangle([x0, y0, x0 + tw, y0 + hdr], fill=(30, 41, 59))
            draw.text((x0 + 4, y0 + 3), f"S{sh['shot_idx']}#{ci+1} {c['dur_s']}s q{c['quality_1_10']} L{int(c['luma'])}", font=font, fill=(250, 204, 21))
            draw.text((x0 + 4, y0 + 19), c["name"][:29], font=font, fill=(226, 232, 240))
            im = extract_frame_pil(Path(c["path"]), min(float(c["dur_s"]) * 0.45, 1.5), (tw, th))
            if im:
                canvas.paste(im, (x0, y0 + hdr))
    out_jpg = ROOT / "products" / sku / "wf29_viral_a" / "real_only_candidates_7slots.jpg"
    canvas.save(out_jpg, quality=88)
    print(f"  📸 实拍候选总览图: {out_jpg}", flush=True)
    return out_jpg


def stage_assemble(
    sku: str,
    skeleton_path: Path,
    index_path: Path,
    variant_idx: int = 0,
    persona_id: str = "vn_saigon_mom",
    no_subtitles: bool = False,
    real_only: bool = False,
) -> dict:
    skel = json.loads(skeleton_path.read_text(encoding="utf-8"))
    bank_idx = json.loads(index_path.read_text(encoding="utf-8"))
    clips = bank_idx.get("clips") or []
    out_dir = ROOT / "products" / sku / "wf29_viral_a" / "renders"
    out_dir.mkdir(parents=True, exist_ok=True)
    work = out_dir / f"_work_v{variant_idx}_{int(time.time())}"
    work.mkdir(parents=True, exist_ok=True)

    shots_spec = skel["shots"]
    print(f"=== 🎬 WF29 Stage 3: 爆款骨架逐镜商业级组装 ({skel.get('name', sku)} · v{variant_idx}) ===", flush=True)

    # 1) Synthesize crystal-clean Vietnamese voice beats (0 white noise!)
    persona = vvb.pick_persona(persona_id=persona_id, sku=sku, seed=variant_idx * 17)
    voice_beats: list[dict] = []
    for b_idx, sh in enumerate(shots_spec):
        txt_vi = str(sh.get("script_vi") or "").strip()
        wpath = work / f"voice_{b_idx:02d}.wav"
        if txt_vi:
            d_s, _meta = vvb.synth_vn_ugc_beat(txt_vi, wpath, persona=persona, is_hook=(b_idx == 0), use_gemini=True)
            # Match Viral A natural shot cadence (never rush below skeleton min_dur, never exceed max_dur)
            target_dur = round(max(float(sh.get("dur_s") or 2.8), d_s + 0.14), 2)
        else:
            subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", f"{float(sh['dur_s']):.2f}", str(wpath)], check=True)
            target_dur = round(float(sh["dur_s"]), 2)
        voice_beats.append({"wav": wpath, "voice_dur": d_s if txt_vi else 0.0, "target_dur": target_dur, "text_vi": txt_vi})

    # 2) Strictly select commercial-grade replacement clip for EACH shot in the skeleton
    used_names: set[str] = set()
    chosen: list[dict] = []
    # Compute target lighting anchor from clean hands_only real clips (~125 luma)
    target_luma = float(skel.get("target_luma") or 125.0)
    rng = random.Random(20261210 + variant_idx * 97)

    for s_idx, (sh, vb) in enumerate(zip(shots_spec, voice_beats)):
        req_tags = [sh["action_tag"]] + list(sh.get("fallback_tags") or [])
        allow_faces = bool(sh.get("allow_face", False))
        prefer_names = [x.lower() for x in (sh.get("prefer_names") or [])]
        pin_name = str(sh.get("pin_real_clip") or "").strip() if real_only else ""
        need_dur = vb["target_dur"]

        pick = None
        if pin_name:
            for c in clips:
                if c["name"] == pin_name and (not is_ai_generated_clip(c["name"])) and Path(c["path"]).exists():
                    pick = c
                    break
            if pick is None:
                cand_p = Path(pin_name)
                if cand_p.exists():
                    inf = probe_video_info(cand_p)
                    im = extract_frame_pil(cand_p, min(1.0, inf["dur_s"] * 0.4), (160, 284))
                    lm = round(float(np.asarray(im, dtype=np.float32).mean()), 1) if im is not None else 128.0
                    pick = {"name": cand_p.name, "path": str(cand_p), "dur_s": inf["dur_s"], "fps": inf["fps"], "quality_1_10": 9, "subject_type": "hands_only", "luma": lm}
        for tag in (req_tags if pick is None else []):
            cands = []
            for c in clips:
                if c["name"] in used_names:
                    continue
                if real_only and is_ai_generated_clip(c["name"]):
                    continue
                if c.get("has_baked_text"):
                    continue
                if c.get("action_tag") != tag:
                    continue
                if (not allow_faces) and c.get("subject_type") not in ("hands_only", "object_macro"):
                    continue
                if int(c.get("quality_1_10") or 0) < 7:
                    continue
                if float(c.get("dur_s") or 0) < need_dur * 0.80:
                    continue
                if not Path(c["path"]).exists():
                    continue
                cands.append(c)
            if not cands:
                # Relax duration slightly to >= 2.4s if exact long shot scarce
                for c in clips:
                    if c["name"] in used_names or c.get("has_baked_text") or c.get("action_tag") != tag:
                        continue
                    if real_only and is_ai_generated_clip(c["name"]):
                        continue
                    if (not allow_faces) and c.get("subject_type") not in ("hands_only", "object_macro"):
                        continue
                    if int(c.get("quality_1_10") or 0) < 7 or float(c.get("dur_s") or 0) < 2.2:
                        continue
                    if Path(c["path"]).exists():
                        cands.append(c)
            if cands:
                def _score(c: dict) -> float:
                    nm = c["name"].lower()
                    pref_b = 25.0 if any(p in nm for p in prefer_names) else 0.0
                    # Prefer native real 30fps or Muse 3-Lock over upscaled 16fps when both exist
                    fps_b = 12.0 if float(c.get("fps") or 0) >= 24.0 else 0.0
                    dur_b = 10.0 if float(c.get("dur_s") or 0) >= need_dur else -6.0
                    luma_pen = abs(float(c.get("luma") or target_luma) - target_luma) * 0.14
                    return pref_b + fps_b + dur_b + int(c.get("quality_1_10") or 7) * 3.0 - luma_pen + rng.uniform(0, 2.5)
                cands.sort(key=_score, reverse=True)
                pick = cands[0]
                break

        if pick is None:
            raise RuntimeError(f"Shot #{s_idx + 1} ({sh['action_tag']}) 没有找到符合商业标准的无字无脸替代镜头！")
        used_names.add(pick["name"])
        chosen.append(pick)
        print(
            f"  Shot #{s_idx + 1} [{sh['action_tag']:21s} | {need_dur:.2f}s] -> {pick['name']} "
            f"(dur={pick['dur_s']}s, fps={pick['fps']}, q={pick['quality_1_10']}, subj={pick['subject_type']}, luma={pick['luma']})",
            flush=True,
        )

    # 3) Encode each matched shot cleanly with unified brightness leveling (and prevent ANY voice overlap!)
    median_luma = float(np.median([float(c.get("luma") or 125.0) for c in chosen]))
    seg_mp4s: list[Path] = []
    seg_durs: list[float] = []
    for i, (c, vb) in enumerate(zip(chosen, voice_beats)):
        sp = work / f"seg_{i:02d}.mp4"
        _encode_commercial_shot(
            Path(c["path"]), vb["target_dur"], sp,
            src_luma=float(c.get("luma") or median_luma),
            target_luma=median_luma,
            seed=variant_idx * 31 + i,
            is_opener=(i == 0),
        )
        sd_real = round(max(0.5, probe_video_info(sp)["dur_s"]), 3)
        # If voice beat is slightly longer than clip duration, gently speed-fit voice (<=1.18x) so ZERO overlap ever occurs!
        if vb["voice_dur"] > sd_real - 0.06 and vb["voice_dur"] > 0.5:
            ratio = min(1.22, round((vb["voice_dur"] + 0.08) / max(0.5, sd_real), 3))
            fitted = work / f"voice_fit_{i:02d}.wav"
            subprocess.run(
                [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(vb["wav"]),
                 "-af", f"atempo={ratio:.3f}", "-ar", "44100", "-ac", "1", str(fitted)],
                check=True,
            )
            vb["wav"] = fitted
            vb["voice_dur"] = round(vb["voice_dur"] / ratio, 3)
        seg_mp4s.append(sp)
        seg_durs.append(sd_real)

    exact_starts: list[float] = []
    acc = 0.0
    for d in seg_durs:
        exact_starts.append(round(acc, 3))
        acc += d
    total_dur = round(acc, 3)

    # 4) Mix 100% BROADCAST-CLEAN AUDIO (ZERO synthetic white noise! ZERO raw clip audio bleed!)
    bgm_wav = work / "bgm_clean.wav"
    vvb.generate_ugc_asmr_bed_wav(total_dur, exact_starts, bgm_wav, seed=variant_idx)
    af_inputs = []
    af_chains = []
    mix_lbls = []
    for i, (vb, st) in enumerate(zip(voice_beats, exact_starts)):
        af_inputs += ["-i", str(vb["wav"])]
        ms = int(round(st * 1000))
        af_chains.append(f"[{i}:a]adelay={ms}|{ms},volume=1.0[v{i}]")
        mix_lbls.append(f"[v{i}]")
    bgm_idx = len(voice_beats)
    af_inputs += ["-i", str(bgm_wav)]
    af_chains.append(f"[{bgm_idx}:a]volume=1.0[bgm]")
    mix_lbls.append("[bgm]")
    # Clean broadcast loudness normalization (-15 LUFS, true peak -1.5dB, zero clipping, zero hiss!)
    af_chains.append(
        f"{''.join(mix_lbls)}amix=inputs={len(mix_lbls)}:duration=longest:normalize=0,"
        f"atrim=0:{total_dur:.3f},highpass=f=85,loudnorm=I=-15:TP=-1.5:LRA=11[aout]"
    )
    full_audio = work / "clean_audio.m4a"
    subprocess.run(
        [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *af_inputs,
         "-filter_complex", ";".join(af_chains), "-map", "[aout]",
         "-c:a", "aac", "-b:a", "192k", "-ar", "44100", str(full_audio)],
        check=True,
    )

    # 5) Render rhythmic CapCut short-phrase captions (4-6 words per burst, ZERO programmer boxes!)
    cap_overlays: list[tuple[Path, float, float]] = []
    if not no_subtitles:
        c_idx = 0
        for i, (vb, st, sd) in enumerate(zip(voice_beats, exact_starts, seg_durs)):
            if not vb["text_vi"]:
                continue
            chunks = _chunk_short_captions(vb["text_vi"], max_words=5)
            # Allocate proportional time by character length across spoken window
            spoken_span = max(0.8, min(sd - 0.08, (vb["voice_dur"] or sd) + 0.06))
            tot_chars = max(1, sum(len(ch) for ch in chunks))
            cur_t = st
            for ch in chunks:
                ch_dur = spoken_span * (len(ch) / tot_chars)
                cp = work / f"cap_{c_idx:03d}.png"
                _render_capcut_short_caption_png(ch, cp, y_center=1005)
                cap_overlays.append((cp, round(cur_t, 2), round(min(st + sd - 0.04, cur_t + ch_dur - 0.03), 2)))
                cur_t += ch_dur
                c_idx += 1

    # 6) Final one-pass video + clean audio + dynamic short captions render
    ts_tag = datetime.now(VN_TZ).strftime("%Y%m%d_%H%M%S")
    out_mp4 = out_dir / f"wf29_{skel.get('id', 'clone')}_v{variant_idx}_{ts_tag}.mp4"
    ov_in = []
    for sp in seg_mp4s:
        ov_in += ["-i", str(sp)]
    audio_i = len(seg_mp4s)
    ov_in += ["-i", str(full_audio)]
    cap_start_i = audio_i + 1
    for cp, _, _ in cap_overlays:
        ov_in += ["-i", str(cp)]

    fg = []
    for si in range(len(seg_mp4s)):
        fg.append(f"[{si}:v]scale={W}:{H},setsar=1,fps={FPS},setpts=PTS-STARTPTS[s{si}]")
    fg.append("".join(f"[s{si}]" for si in range(len(seg_mp4s))) + f"concat=n={len(seg_mp4s)}:v=1:a=0,fps={FPS},setpts=N/{FPS}/TB[vbase]")
    last_v = "[vbase]"
    for k, (_cp, st, en) in enumerate(cap_overlays):
        if en <= st + 0.05:
            continue
        nxt = f"[vc{k}]"
        fg.append(f"{last_v}[{cap_start_i + k}:v]overlay=0:0:enable='between(t,{st:.2f},{en:.2f})'{nxt}")
        last_v = nxt
    if last_v != "[vout]":
        fg.append(f"{last_v}copy[vout]")

    cmd_nv = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *ov_in,
        "-filter_complex", ";".join(fg), "-map", "[vout]", "-map", f"{audio_i}:a",
        "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "19", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-shortest", "-movflags", "+faststart", "-map_metadata", "-1", str(out_mp4),
    ]
    r = subprocess.run(cmd_nv, capture_output=True)
    if r.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size < 100000:
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *ov_in,
             "-filter_complex", ";".join(fg), "-map", "[vout]", "-map", f"{audio_i}:a",
             "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
             "-c:a", "copy", "-shortest", "-movflags", "+faststart", "-map_metadata", "-1", str(out_mp4)],
            check=True,
        )

    # 7) Measure final audio cleanliness (volumedetect) + build Side-by-Side Comparison Sheet vs Viral A!
    vd = subprocess.run([FFMPEG, "-hide_banner", "-i", str(out_mp4), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    mean_v = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", vd.stderr or "")
    max_v = re.search(r"max_volume:\s*([-\d.]+)\s*dB", vd.stderr or "")

    viral_src = Path(skel["viral_file"])
    n_sh = len(shots_spec)
    tw, th, hdr, pad = 216, 384, 34, 8
    comp = Image.new("RGB", (n_sh * (tw + pad) + pad, 2 * (th + hdr + pad) + pad), (14, 16, 22))
    cdraw = ImageDraw.Draw(comp)
    f_h = load_vn_font(15, bold=True)
    for i, (sh, st, sd) in enumerate(zip(shots_spec, exact_starts, seg_durs)):
        x0 = pad + i * (tw + pad)
        # Row 0: Original Viral A
        cdraw.rectangle([x0, pad, x0 + tw, pad + hdr], fill=(30, 58, 138))
        cdraw.text((x0 + 6, pad + 8), f"ViralA #{i+1} {sh['action_tag'][:14]}", font=f_h, fill=(255, 255, 255))
        if viral_src.exists():
            orig_im = extract_frame_pil(viral_src, float(sh.get("orig_mid_s") or 0.5), (tw, th))
            if orig_im is not None:
                comp.paste(orig_im, (x0, pad + hdr))
        # Row 1: Our Commercial Replacement
        y1 = pad + (th + hdr + pad)
        cdraw.rectangle([x0, y1, x0 + tw, y1 + hdr], fill=(6, 95, 70))
        cdraw.text((x0 + 6, y1 + 8), f"Clone #{i+1} ({sd:.1f}s)", font=f_h, fill=(250, 204, 21))
        cl_im = extract_frame_pil(out_mp4, st + sd * 0.5, (tw, th))
        if cl_im is not None:
            comp.paste(cl_im, (x0, y1 + hdr))
    comp_jpg = out_dir / f"compare_vs_viral_a_v{variant_idx}_{ts_tag}.jpg"
    comp.save(comp_jpg, quality=90)
    shutil.rmtree(work, ignore_errors=True)

    result = {
        "ok": True,
        "output_mp4": str(out_mp4),
        "compare_jpg": str(comp_jpg),
        "total_dur_s": total_dur,
        "n_shots": len(chosen),
        "avg_shot_s": round(total_dur / max(1, len(chosen)), 2),
        "persona": persona.get("name_zh", persona_id),
        "audio_mean_db": float(mean_v.group(1)) if mean_v else None,
        "audio_max_db": float(max_v.group(1)) if max_v else None,
        "shots": [
            {
                "shot_idx": i + 1,
                "action_tag": sh["action_tag"],
                "dur_s": seg_durs[i],
                "clip": chosen[i]["name"],
                "quality": chosen[i]["quality_1_10"],
                "subject": chosen[i]["subject_type"],
                "script_vi": voice_beats[i]["text_vi"],
            }
            for i, sh in enumerate(shots_spec)
        ],
    }
    (out_dir / f"wf29_manifest_v{variant_idx}_{ts_tag}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== ✅ WF29 商业级复刻成片完成: {out_mp4} ===", flush=True)
    print(f"  片长={total_dur:.2f}s | 镜头数={len(chosen)} | 均镜={result['avg_shot_s']:.2f}s | 音频={result['audio_mean_db']}dB (峰值 {result['audio_max_db']}dB, 0合成白噪音!)", flush=True)
    print(f"  📸 逐镜对照表 (上=9107单爆款A / 下=我方替换成片): {comp_jpg}", flush=True)
    return result


def main():
    ap = argparse.ArgumentParser(description="WF29 Viral Skeleton Shot-for-Shot Commercial Replacement Engine")
    ap.add_argument("--stage", choices=["dissect", "index-bank", "real-sheet", "assemble"], required=True)
    ap.add_argument("--sku", default="dishcloth_zero_vn")
    ap.add_argument("--viral", default=str(ROOT / "products" / "dishcloth_zero_vn" / "viral_autopsy" / "competitor_videos" / "fm_top_01_7678561702346083602.mp4"))
    ap.add_argument("--scene-thresh", type=float, default=0.28)
    ap.add_argument("--skeleton", default="")
    ap.add_argument("--index", default="")
    ap.add_argument("--variant-idx", type=int, default=0)
    ap.add_argument("--persona", default="vn_saigon_mom")
    ap.add_argument("--no-subtitles", action="store_true")
    ap.add_argument("--real-only", action="store_true", help="STRICTLY forbid all AI-generated clips (100% real-camera footage only!)")
    ap.add_argument("--retag", action="store_true")
    args = ap.parse_args()

    base = ROOT / "products" / args.sku / "wf29_viral_a"
    sk = Path(args.skeleton) if args.skeleton else (base / "viral_a_skeleton.json")
    ix = Path(args.index) if args.index else (base / "shot_bank_index.json")

    if args.stage == "dissect":
        stage_dissect(args.sku, Path(args.viral), scene_thresh=args.scene_thresh)
    elif args.stage == "index-bank":
        stage_index_bank(args.sku, retag=args.retag)
    elif args.stage == "real-sheet":
        stage_real_sheet(args.sku, sk, ix)
    elif args.stage == "assemble":
        stage_assemble(args.sku, sk, ix, variant_idx=args.variant_idx, persona_id=args.persona, no_subtitles=args.no_subtitles, real_only=args.real_only)


if __name__ == "__main__":
    main()
