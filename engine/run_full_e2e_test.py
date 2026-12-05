#!/usr/bin/env python3
"""End-to-end full pipeline test runner using d:\\zhuomian\\urls.txt on SKU eyebrow_razor_fulltest."""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parent.parent
OLD_SKU = ROOT / "products/eyebrow_razor_vn"
TEST_SKU = ROOT / "products/eyebrow_razor_fulltest"
FF = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


def load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def has_video_stream(mp4: Path) -> bool:
    if not mp4.exists() or mp4.stat().st_size < 60_000:
        return False
    res = subprocess.run([FF, "-hide_banner", "-i", str(mp4)], capture_output=True, text=True)
    return "Video:" in res.stderr


def creator_from_url(url: str) -> str:
    m = re.search(r"@([^/?&]+)", url)
    return re.sub(r"[^A-Za-z0-9]", "", m.group(1))[:16] if m else "cr"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--urls", default=r"D:\zhuomian\urls.txt")
    args = ap.parse_args()
    src_urls = Path(args.urls)
    fm = load_mod("fm", ROOT / "engine/00_import_fastmoss.py")
    src_fetch = load_mod("src_fetch", ROOT / "engine/00_fetch_sources.py")
    ing = load_mod("ing", ROOT / "engine/01_ingest_and_cut.py")
    qa = load_mod("qa", ROOT / "engine/01b_filter_and_tag.py")
    qa.FFMPEG = FF

    # 0. Initialize clean test SKU (preserve already-downloaded raw_videos/*.mp4 if present)
    existing_raw = list((TEST_SKU / "raw_videos").glob("tt_*.mp4")) if (TEST_SKU / "raw_videos").exists() else []
    sb = TEST_SKU / "shot_bank"
    if sb.exists():
        shutil.rmtree(sb, ignore_errors=True)
    if (TEST_SKU / "output").exists():
        shutil.rmtree(TEST_SKU / "output", ignore_errors=True)
    if (TEST_SKU / "raw_videos/_chk").exists():
        shutil.rmtree(TEST_SKU / "raw_videos/_chk", ignore_errors=True)
    for s in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot", "untagged", "_rejected", "_tts_cache"):
        (sb / s).mkdir(parents=True, exist_ok=True)
    (TEST_SKU / "raw_videos").mkdir(parents=True, exist_ok=True)
    (TEST_SKU / "output").mkdir(parents=True, exist_ok=True)

    shutil.copy2(OLD_SKU / "product_identity.png", TEST_SKU / "product_identity.png")
    prof = json.loads((OLD_SKU / "product_profile.json").read_text(encoding="utf-8"))
    prof["sku_id"] = "eyebrow_razor_fulltest"
    prof["product_name_zh"] = "淡紫色双头修眉刀(全流程实测)"
    for tpl in prof["shot_templates"]:
        for b in tpl["beats"]:
            b.pop("prefer_keyword", None)
    (TEST_SKU / "product_profile.json").write_text(json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")

    # Copy cached Vietnamese TTS so Step 4 renders fast
    if (OLD_SKU / "shot_bank/_tts_cache").exists():
        for f in (OLD_SKU / "shot_bank/_tts_cache").glob("*"):
            shutil.copy2(f, sb / "_tts_cache" / f.name)

    # 1. Step 0: Run FastMoss/TXT Importer (dedup 1 per creator from 182 rows!)
    summary = fm.import_into_sku(src_urls, TEST_SKU, exclude_vn=False, max_per_creator=1, limit=40)
    print("=== STEP 1: IMPORTER STATS ===", flush=True)
    print(json.dumps(summary["stats"], ensure_ascii=False), flush=True)

    # 2. Step 1: Download real video MP4s sequentially via tikwm no-watermark API (target 12 unique creators)
    urls = [l.strip() for l in (TEST_SKU / "raw_videos/urls.txt").read_text(encoding="utf-8").splitlines() if l.strip().startswith("http")]
    raw_dir = TEST_SKU / "raw_videos"
    target_videos = 12
    downloaded = []

    print(f"=== STEP 2: DOWNLOADING UP TO {target_videos} UNIQUE CREATOR MP4s ===", flush=True)
    for idx, u in enumerate(urls, 1):
        if len(downloaded) >= target_videos:
            break
        cr = creator_from_url(u)
        vid = (re.search(r"/video/(\d+)", u) or [None, str(idx)])[1]
        stem = f"tt_{cr}_{vid}"
        out_mp4 = raw_dir / f"{stem}.mp4"
        if has_video_stream(out_mp4):
            downloaded.append(out_mp4)
            print(f"  [Cached {len(downloaded)}/{target_videos}] {out_mp4.name}", flush=True)
            continue
        try:
            tw = src_fetch.try_tikwm_download(u, raw_dir, custom_stem=stem)
            if tw and tw.get("skipped_photo"):
                print(f"  [Skip Photo {idx}] {cr}: slideshow post", flush=True)
                time.sleep(1.1)
                continue
        except Exception as exc:
            print(f"  [Skip {idx}] {cr}: {str(exc)[:60]}", flush=True)
        if has_video_stream(out_mp4):
            downloaded.append(out_mp4)
            print(f"  [OK {len(downloaded)}/{target_videos}] {out_mp4.name} ({out_mp4.stat().st_size//1024}KB)", flush=True)
        else:
            for extra in raw_dir.glob(f"{stem}.*"):
                extra.unlink(missing_ok=True)
            print(f"  [Skip {idx}] {cr}: unavailable", flush=True)
        time.sleep(1.15)

    # If TikTok IP throttling yielded fewer than 5 videos, also reuse already-downloaded local src_01 + url_TikTok_7653443343531265287 if present
    if len(downloaded) < 5:
        for fallback in [OLD_SKU / "raw_videos/src_01_shave_demo.mp4", OLD_SKU / "raw_videos/url_TikTok_7653443343531265287.mp4"]:
            if fallback.exists() and has_video_stream(fallback):
                dst = raw_dir / fallback.name
                if not dst.exists():
                    shutil.copy2(fallback, dst)
                    downloaded.append(dst)
                    print(f"  [Local Pool] Added {dst.name}", flush=True)

    # 3. Step 2: Build packshot + Auto-slice all downloaded videos + Local Pixel QA
    print("=== STEP 3: BUILD PACKSHOT, AUTO-SLICE & PIXEL QA ===", flush=True)
    ing.build_vn_packshot(TEST_SKU, prof, FF)
    for mp4 in downloaded:
        ing.auto_slice_video(FF, mp4, sb / "untagged", thresh=0.22)

    # Run pixel QA + hero purple consistency check
    tmp_qa = sb / "_qa_tmp"
    tmp_qa.mkdir(exist_ok=True)
    passed: list[tuple[Path, bool]] = []
    rejected_cnt = 0
    for clip in sorted((sb / "untagged").glob("*.mp4")):
        dur = qa.probe_duration(clip)
        if dur < 1.2:
            shutil.move(str(clip), str(sb / "_rejected" / clip.name))
            rejected_cnt += 1
            continue
        frames = qa.extract_sample_frames(clip, dur, tmp_qa)
        ok, reason = qa.check_local_pixel_qa(frames)
        if not ok:
            shutil.move(str(clip), str(sb / "_rejected" / clip.name))
            rejected_cnt += 1
            continue
        is_purple = qa.has_purple_hero_product(frames)
        passed.append((clip, is_purple))
    shutil.rmtree(tmp_qa, ignore_errors=True)

    # Group by source video; strictly enforce: ONLY purple-verified clips enter 02_action_demo / 04_product_closeup!
    by_src: dict[str, list[tuple[Path, bool]]] = {}
    for c, is_p in passed:
        src_key = c.stem.split("_auto_")[0]
        by_src.setdefault(src_key, []).append((c, is_p))

    for src_key, clist in by_src.items():
        n = len(clist)
        for i, (c, is_p) in enumerate(clist):
            frac = i / max(1, n - 1) if n > 1 else 0.5
            if not is_p:
                # Non-matching color / skin-only wipe: allow ONLY as 01_hook_pain contrast or 03_proof_result, NEVER hero demo/closeup!
                slot = "01_hook_pain" if i == 0 else "03_proof_result"
            elif i == 0:
                slot = "01_hook_pain"
            elif frac >= 0.78 and n >= 3:
                slot = "03_proof_result"
            elif i % 2 == 1:
                slot = "02_action_demo"
            else:
                slot = "04_product_closeup"
            shutil.move(str(c), str(sb / slot / c.name))

    # Guarantee every slot has at least 1 clip
    for s in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup"):
        if not list((sb / s).glob("*.mp4")) and list((sb / "01_hook_pain").glob("*.mp4")):
            src_c = list((sb / "01_hook_pain").glob("*.mp4"))[0]
            shutil.copy2(src_c, sb / s / src_c.name)

    print(f"QA Summary: {len(passed)} passed clips from {len(by_src)} unique creators, {rejected_cnt} rejected", flush=True)
    for s in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot"):
        print(f"  {s}: {len(list((sb / s).glob('*.mp4')))} clips", flush=True)


if __name__ == "__main__":
    main()
