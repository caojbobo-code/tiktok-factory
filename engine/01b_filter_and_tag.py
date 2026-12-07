#!/usr/bin/env python3
"""Step 1b: Automatic quality filter + VLM product-similarity & slot auto-tagger.

Stage 1 (Local zero-cost pixel QA, runs on any PC):
  - Rejects letterboxed horizontal re-uploads (black bars on top/bottom)
  - Rejects dead/frozen clips (near-zero inter-frame motion)

Stage 2 (4080 Local Ollama/vLLM Qwen2.5-VL or OpenAI-compatible Vision API):
  - Compares clip frames against product_identity.png
  - Scores visual similarity (0-100), detects handle color & whether recolor is needed
  - Auto-routes passing clips into 01_hook_pain / 02_action_demo / 03_proof_result / 04_product_closeup
  - Moves rejected clips to shot_bank/_rejected/ (never deletes)
"""
from __future__ import annotations

import argparse
import base64
import io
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
import urllib.request
import numpy as np
from PIL import Image, ImageDraw

FFMPEG = None


def find_ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def probe_duration(path: Path) -> float:
    res = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr)
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def extract_sample_frames(mp4: Path, dur: float, tmp_dir: Path) -> list[Image.Image]:
    frames = []
    for i, frac in enumerate((0.20, 0.50, 0.80)):
        ts = max(0.1, dur * frac)
        fp = tmp_dir / f"{mp4.stem}_s{i}.jpg"
        subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(mp4), "-frames:v", "1", str(fp)], check=True)
        frames.append(Image.open(fp).convert("RGB"))
        fp.unlink(missing_ok=True)
    return frames


def check_local_pixel_qa(frames: list[Image.Image]) -> tuple[bool, str]:
    """Detect letterboxed black bars, static CapCut template borders, and frozen clips."""
    arrs = [np.array(f, dtype=np.float32) for f in frames]
    h = arrs[0].shape[0]
    band = max(16, int(h * 0.12))
    bot_h = max(24, int(h * 0.18))

    # 1. Black bar / letterbox check (pixel-ratio based so text printed on black bars is still caught!)
    black_hits = 0
    for a in arrs:
        top_band = a[:band, :, :]
        bot_band = a[-band:, :, :]
        top_black_ratio = float((top_band.max(axis=2) < 28.0).mean())
        bot_black_ratio = float((bot_band.max(axis=2) < 28.0).mean())
        if top_black_ratio > 0.65 and bot_black_ratio > 0.65:
            black_hits += 1
    if black_hits >= 2:
        return False, "letterbox_black_bars"

    # 2. Static bottom CapCut/template banner check (prevents baked-in bottom borders clashing with captions)
    top_diffs = [float(np.abs(arrs[i + 1][:-bot_h] - arrs[i][:-bot_h]).mean()) for i in range(len(arrs) - 1)]
    bot_diffs = [float(np.abs(arrs[i + 1][-bot_h:] - arrs[i][-bot_h:]).mean()) for i in range(len(arrs) - 1)]
    bot_bright = float((arrs[0][-bot_h:].mean(axis=2) > 205.0).mean())
    if max(top_diffs) > 3.0 and max(bot_diffs) < 1.35 and bot_bright > 0.55:
        return False, "static_bottom_template_banner"

    # 3. Motion check (reject static slide / frozen frame)
    diffs = [float(np.abs(arrs[i + 1] - arrs[i]).mean()) for i in range(len(arrs) - 1)]
    if max(diffs) < 1.8:
        return False, f"static_or_frozen(diff={max(diffs):.2f})"

    return True, f"pass_local(diff={max(diffs):.1f})"


def has_purple_hero_product(frames: list[Image.Image], min_ratio: float = 0.0022) -> bool:
    """Fast HSV/RGB check ensuring hero slots (02_action_demo / 04_product_closeup) show our matte lavender/purple razor."""
    best = 0.0
    for f in frames:
        a = np.array(f, dtype=np.float32)
        r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
        # Lavender/purple hue: blue channel significantly exceeds green and exceeds red, moderate-to-high brightness
        mask = (b > g + 11.0) & (b > r + 4.0) & (r >= g - 10.0) & (b > 80.0) & (b < 248.0)
        best = max(best, float(mask.mean()))
    return best >= min_ratio


def img_to_b64(img: Image.Image, max_w: int = 512) -> str:
    im = img.copy()
    if im.width > max_w:
        im = im.resize((max_w, int(im.height * (max_w / im.width))), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def query_vlm(identity_img: Image.Image, strip_img: Image.Image, profile: dict, vlm_url: str, model: str, api_key: str) -> dict:
    prompt = (
        f"You are a strict TikTok e-commerce video QA inspector.\n"
        f"Image 1 is our official product: {profile.get('product_name_zh')} ({profile.get('product_name_vi')}), target color {profile.get('target_color_hex')}.\n"
        f"Image 2 is a 3-frame strip from a candidate video clip.\n"
        f"Evaluate if the candidate clip shows a matching/80%-similar product (different color like pink/blue/green is OK if shape/function matches) "
        f"and has clean framing without huge Chinese/English subtitles covering the center.\n"
        f"Reply ONLY with valid JSON:\n"
        f'{{"similar_score": 0-100, "needs_recolor": true/false, "detected_color": "purple|pink|blue|green|yellow|other", '
        f'"slot": "01_hook_pain|02_action_demo|03_proof_result|04_product_closeup|reject", "reason": "short reason"}}'
    )
    payload = {
        "model": model,
        "temperature": 0.1,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_to_b64(identity_img, 420)}"}},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_to_b64(strip_img, 720)}"}},
                ],
            }
        ],
    }
    req = urllib.request.Request(
        vlm_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key or 'ollama'}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    content = data["choices"][0]["message"]["content"]
    m = re.search(r"\{.*\}", content, re.S)
    if not m:
        raise ValueError(f"Non-JSON VLM reply: {content}")
    return json.loads(m.group(0))


def main():
    global FFMPEG
    FFMPEG = find_ffmpeg()

    ap = argparse.ArgumentParser()
    ap.add_argument("--sku-dir", required=True)
    ap.add_argument("--local-only", action="store_true", help="Run only local pixel QA (black-bar/motion), skip VLM")
    ap.add_argument("--vlm-url", default="http://127.0.0.1:11434/v1/chat/completions", help="Local Ollama/vLLM or cloud OpenAI-compatible VLM URL")
    ap.add_argument("--vlm-model", default="qwen2.5vl:7b")
    ap.add_argument("--vlm-api-key", default=os.environ.get("VLM_API_KEY", ""))
    ap.add_argument("--min-score", type=int, default=75)
    args = ap.parse_args()

    sku_dir = Path(args.sku_dir)
    untagged = sku_dir / "shot_bank/untagged"
    rejected = sku_dir / "shot_bank/_rejected"
    rejected.mkdir(parents=True, exist_ok=True)
    tmp_dir = sku_dir / "shot_bank/_qa_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    profile = json.loads((sku_dir / "product_profile.json").read_text(encoding="utf-8"))
    identity_img = Image.open(sku_dir / "product_identity.png").convert("RGB")

    clips = sorted(untagged.glob("*.mp4")) if untagged.exists() else []
    report = []
    review_strips = []

    for mp4 in clips:
        dur = probe_duration(mp4)
        if dur < 1.0:
            shutil.move(str(mp4), str(rejected / mp4.name))
            report.append({"file": mp4.name, "status": "rejected", "reason": "too_short"})
            print(f"[REJECT] {mp4.name}: too short ({dur:.2f}s)")
            continue

        frames = extract_sample_frames(mp4, dur, tmp_dir)
        ok, reason = check_local_pixel_qa(frames)

        # Build 3-frame horizontal strip
        sw, sh = 200, 356
        strip = Image.new("RGB", (sw * 3, sh), (20, 20, 20))
        for i, fr in enumerate(frames):
            strip.paste(fr.resize((sw, sh), Image.Resampling.LANCZOS), (i * sw, 0))

        if not ok:
            shutil.move(str(mp4), str(rejected / mp4.name))
            report.append({"file": mp4.name, "status": "rejected", "reason": reason})
            print(f"[REJECT] {mp4.name}: {reason}")
            continue

        if args.local_only:
            review_strips.append((mp4.name, strip))
            report.append({"file": mp4.name, "status": "passed_local_qa", "reason": reason})
            print(f"[PASS-LOCAL] {mp4.name}: {reason}")
            continue

        # Stage 2: VLM product-similarity & slot classification (4080 Ollama/vLLM or API)
        try:
            verdict = query_vlm(identity_img, strip, profile, args.vlm_url, args.vlm_model, args.vlm_api_key)
        except Exception as exc:
            report.append({"file": mp4.name, "status": "vlm_error", "reason": str(exc)})
            print(f"[WARN-VLM] {mp4.name}: {exc}")
            continue

        score = int(verdict.get("similar_score", 0))
        slot = verdict.get("slot", "reject")
        valid_slots = {"01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup"}
        if score >= args.min_score and slot in valid_slots:
            dst_dir = sku_dir / "shot_bank" / slot
            dst_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(mp4), str(dst_dir / mp4.name))
            report.append({"file": mp4.name, "status": "accepted", "slot": slot, **verdict})
            print(f"[ACCEPT -> {slot}] {mp4.name}: score={score}, color={verdict.get('detected_color')}, recolor={verdict.get('needs_recolor')}")
        else:
            shutil.move(str(mp4), str(rejected / mp4.name))
            report.append({"file": mp4.name, "status": "rejected_vlm", **verdict})
            print(f"[REJECT-VLM] {mp4.name}: score={score}, slot={slot}, reason={verdict.get('reason')}")

    # Save paginated visual review sheets (25 clips per JPEG so height stays well under 65535px JPEG limit)
    if review_strips:
        row_h = 386
        page_size = 25
        for page_i in range(0, len(review_strips), page_size):
            batch = review_strips[page_i:page_i + page_size]
            sheet = Image.new("RGB", (600, row_h * len(batch)), (18, 18, 22))
            d = ImageDraw.Draw(sheet)
            for idx, (name, st) in enumerate(batch):
                y = idx * row_h
                d.text((10, y + 6), name, fill=(255, 240, 120))
                sheet.paste(st, (0, y + 30))
            sheet.save(sku_dir / f"shot_bank/untagged_review_p{page_i // page_size + 1:02d}.jpg", quality=88)

    (sku_dir / "shot_bank/qa_filter_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.rmtree(tmp_dir, ignore_errors=True)
    print(f"QA filter complete: processed {len(clips)} clips.")


if __name__ == "__main__":
    main()
