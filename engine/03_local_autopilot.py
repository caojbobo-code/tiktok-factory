#!/usr/bin/env python3
"""Step 3: Zero-Token Local Unattended Autopilot & Inbox Folder Watcher.

100% standalone local execution (0 LLM API tokens, 0 cloud fees):
  Mode A - One-Click Daily Batch:
    python engine/03_local_autopilot.py --sku eyebrow_razor_vn --render-count 50
  Mode B - Drop-and-Go Inbox Watcher (24/7 Unattended Daemon):
    python engine/03_local_autopilot.py --watch --render-count 30

Drop any FastMoss .xlsx / .csv / .txt file into products/<sku>/inbox/ and Autopilot will:
  1. Deduplicate creators (1 video per creator) & append fresh URLs
  2. Download no-watermark HD MP4s (incremental: skips already-downloaded videos)
  3. Auto-slice ONLY newly added raw videos & run zero-token Pixel + Color-Consistency QA
  4. Render N 6D-anti-dup Vietnamese ads tracked by _dedup_ledger.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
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
import time
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parent.parent
PRODUCTS_DIR = ROOT / "products"
ENGINE_DIR = ROOT / "engine"
FF = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


def load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def has_video_stream(mp4: Path) -> bool:
    if not mp4.exists() or mp4.stat().st_size < 55_000:
        return False
    res = subprocess.run([FF, "-hide_banner", "-i", str(mp4)], capture_output=True, text=True)
    return "Video:" in res.stderr


def creator_from_url(url: str) -> str:
    m = re.search(r"@([^/?&]+)", url)
    return re.sub(r"[^A-Za-z0-9]", "", m.group(1))[:16] if m else "cr"


def ensure_sku_dirs(sku_dir: Path):
    sb = sku_dir / "shot_bank"
    for s in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot", "untagged", "_rejected", "_tts_cache"):
        (sb / s).mkdir(parents=True, exist_ok=True)
    (sku_dir / "raw_videos").mkdir(parents=True, exist_ok=True)
    (sku_dir / "output").mkdir(parents=True, exist_ok=True)
    (sku_dir / "inbox/processed").mkdir(parents=True, exist_ok=True)


def run_sku_pipeline(
    sku_dir: Path,
    input_file: Path | None = None,
    exclude_vn: bool = False,
    max_downloads: int = 25,
    render_count: int = 20,
) -> dict:
    ensure_sku_dirs(sku_dir)
    fm = load_mod("fm", ENGINE_DIR / "00_import_fastmoss.py")
    src_fetch = load_mod("src_fetch", ENGINE_DIR / "00_fetch_sources.py")
    ing = load_mod("ing", ENGINE_DIR / "01_ingest_and_cut.py")
    qa = load_mod("qa", ENGINE_DIR / "01b_filter_and_tag.py")
    mix = load_mod("mix", ENGINE_DIR / "02_mix_and_render.py")
    qa.FFMPEG = FF
    mix.FFMPEG = FF

    prof = json.loads((sku_dir / "product_profile.json").read_text(encoding="utf-8"))
    raw_dir = sku_dir / "raw_videos"
    sb = sku_dir / "shot_bank"

    # 1. Process explicit input file or any new files in inbox/
    inbox_files = []
    if input_file and input_file.exists():
        inbox_files.append(input_file)
    for ext in ("*.xlsx", "*.csv", "*.txt"):
        for f in sorted((sku_dir / "inbox").glob(ext)):
            if f.is_file() and f not in inbox_files:
                inbox_files.append(f)

    imported_urls = 0
    for f in inbox_files:
        print(f"[Autopilot] Importing creator sheet: {f.name}", flush=True)
        res = fm.import_into_sku(f, sku_dir, exclude_vn=exclude_vn, max_per_creator=1, limit=200)
        imported_urls += res["stats"]["kept"]
        if f.parent == (sku_dir / "inbox"):
            stamp = time.strftime("%Y%m%d_%H%M%S")
            shutil.move(str(f), str(sku_dir / "inbox/processed" / f"{stamp}_{f.name}"))

    # 2. Incremental no-watermark video download (skips already-downloaded video IDs)
    urls_path = raw_dir / "urls.txt"
    new_mp4s: list[Path] = []
    if urls_path.exists() and max_downloads > 0:
        urls = [ln.strip() for ln in urls_path.read_text(encoding="utf-8").splitlines() if ln.strip().startswith("http")]
        existing_vids = {p.stem.split("_")[-1] for p in raw_dir.glob("*.mp4")}
        dl_cnt = 0
        for idx, u in enumerate(urls, 1):
            if dl_cnt >= max_downloads:
                break
            vid = (re.search(r"/video/(\d+)", u) or [None, ""])[1]
            if vid and vid in existing_vids:
                continue
            cr = creator_from_url(u)
            stem = f"tt_{cr}_{vid or idx}"
            out_mp4 = raw_dir / f"{stem}.mp4"
            if has_video_stream(out_mp4):
                continue
            try:
                tw = src_fetch.try_tikwm_download(u, raw_dir, custom_stem=stem)
                if tw and tw.get("skipped_photo"):
                    time.sleep(1.05)
                    continue
            except Exception as exc:
                print(f"  [Skip] {cr}: {str(exc)[:60]}", flush=True)
            if has_video_stream(out_mp4):
                new_mp4s.append(out_mp4)
                dl_cnt += 1
                print(f"  [Downloaded {dl_cnt}/{max_downloads}] {out_mp4.name}", flush=True)
            time.sleep(1.1)

    # 3. Smart slicing: automatically use 01d_ai_smart_slicer if VLM API key or local Ollama is active; else fallback to local QA
    ai_slicer = load_mod("ai_slicer", ENGINE_DIR / "01d_ai_smart_slicer.py")
    vcfg = ai_slicer.load_vision_config()
    use_ai_slicer = False
    if vcfg.get("mode", "rule") == "vlm":
        if vcfg.get("provider") != "ollama" and vcfg.get("api_key"):
            use_ai_slicer = True
        elif vcfg.get("provider") == "ollama":
            try:
                import urllib.request
                urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=1.5)
                use_ai_slicer = True
            except Exception:
                use_ai_slicer = False

    passed_new = 0
    rejected_new = 0
    if use_ai_slicer:
        print(f"[Autopilot] 检测到 AI 视觉大脑已就绪 ({vcfg.get('model')})，启用时间戳故事板精准语义拆镜 + 自动改色！", flush=True)
        ai_sum = ai_slicer.run_ai_smart_slice(sku_dir, max_videos=max(10, max_downloads))
        passed_new = ai_sum["saved_ai_clips"]
    else:
        sliced_manifest_path = raw_dir / "_sliced_manifest.json"
        sliced_done: set[str] = set()
        if sliced_manifest_path.exists():
            try:
                sliced_done = set(json.loads(sliced_manifest_path.read_text(encoding="utf-8")))
            except Exception:
                sliced_done = set()

        to_slice = [p for p in sorted(raw_dir.glob("*.mp4")) if p.name not in sliced_done and has_video_stream(p)]
        for mp4 in to_slice:
            ing.auto_slice_video(FF, mp4, sb / "untagged", thresh=0.22)
            sliced_done.add(mp4.name)
        sliced_manifest_path.write_text(json.dumps(sorted(sliced_done), ensure_ascii=False, indent=2), encoding="utf-8")

        untagged_clips = sorted((sb / "untagged").glob("*.mp4"))
        if untagged_clips:
            tmp_qa = sb / "_qa_tmp"
            tmp_qa.mkdir(exist_ok=True)
            check_purple = prof.get("target_color_hex", "").upper() == "#A993E6"
            by_src: dict[str, list[tuple[Path, bool]]] = {}
            for clip in untagged_clips:
                dur = qa.probe_duration(clip)
                if dur < 1.2:
                    shutil.move(str(clip), str(sb / "_rejected" / clip.name))
                    rejected_new += 1
                    continue
                frames = qa.extract_sample_frames(clip, dur, tmp_qa)
                ok, _ = qa.check_local_pixel_qa(frames)
                if not ok:
                    shutil.move(str(clip), str(sb / "_rejected" / clip.name))
                    rejected_new += 1
                    continue
                hero_ok = qa.has_purple_hero_product(frames) if check_purple else True
                src_key = clip.stem.split("_auto_")[0]
                by_src.setdefault(src_key, []).append((clip, hero_ok))
                passed_new += 1
            shutil.rmtree(tmp_qa, ignore_errors=True)

            for _, clist in by_src.items():
                n = len(clist)
                for i, (c, hero_ok) in enumerate(clist):
                    frac = i / max(1, n - 1) if n > 1 else 0.5
                    if not hero_ok:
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

    # Build official ending packshot if not built yet
    if not list((sb / "05_ending_packshot").glob("*.mp4")):
        ing.build_vn_packshot(sku_dir, prof, FF)

    # Ensure every slot has >=1 clip if shot bank has clips
    any_hero = sorted((sb / "02_action_demo").glob("*.mp4")) or sorted((sb / "01_hook_pain").glob("*.mp4"))
    if any_hero:
        for s in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup"):
            if not list((sb / s).glob("*.mp4")):
                shutil.copy2(any_hero[0], sb / s / any_hero[0].name)

    # 4. Diagnose capacity & batch render N 6D-anti-dup ads
    ledger = mix.load_ledger(sb)
    diag = mix.compute_capacity_diagnostic(sb, ledger)
    print(f"[Autopilot Capacity] {diag['status']} - {diag['advice']}", flush=True)

    rendered = []
    if render_count > 0 and diag["total_atomic_clips"] > 0:
        out_dir = sku_dir / "output"
        for i in range(1, render_count + 1):
            mp4, qc, dur = mix.build_one_ad(i, sku_dir, prof, out_dir, ledger)
            rendered.append(mp4.name)
            print(f"  [Rendered {i}/{render_count}] {mp4.name} ({dur}s)", flush=True)

    return {
        "sku": sku_dir.name,
        "imported_urls": imported_urls,
        "new_downloads": len(new_mp4s),
        "passed_new_clips": passed_new,
        "rejected_new_clips": rejected_new,
        "rendered_count": len(rendered),
        "diagnostic": diag,
    }


def watch_loop(poll_seconds: int, exclude_vn: bool, max_downloads: int, render_count: int):
    print(f"=== Zero-Token Local Autopilot Watcher Active (polling every {poll_seconds}s) ===", flush=True)
    print(f"Drop any FastMoss .xlsx/.csv/.txt into: {PRODUCTS_DIR}\\<sku>\\inbox\\", flush=True)
    for p in sorted(PRODUCTS_DIR.iterdir()):
        if p.is_dir() and (p / "product_profile.json").exists():
            ensure_sku_dirs(p)
    while True:
        for p in sorted(PRODUCTS_DIR.iterdir()):
            if not (p.is_dir() and (p / "product_profile.json").exists()):
                continue
            inbox = p / "inbox"
            pending = []
            if inbox.exists():
                for ext in ("*.xlsx", "*.csv", "*.txt"):
                    pending.extend([f for f in inbox.glob(ext) if f.is_file()])
            if pending:
                print(f"\n[{time.strftime('%H:%M:%S')}] Detected {len(pending)} file(s) in {p.name}/inbox! Running full pipeline...", flush=True)
                try:
                    run_sku_pipeline(p, exclude_vn=exclude_vn, max_downloads=max_downloads, render_count=render_count)
                except Exception as exc:
                    print(f"[Autopilot Error] {p.name}: {exc}", flush=True)
        time.sleep(poll_seconds)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sku", default="eyebrow_razor_fulltest", help="SKU folder name under products/")
    ap.add_argument("--input", default="", help="Optional FastMoss .xlsx/.csv/.txt path")
    ap.add_argument("--exclude-vn", action="store_true", help="Exclude VN region rows when importing FastMoss table")
    ap.add_argument("--max-downloads", type=int, default=20)
    ap.add_argument("--render-count", type=int, default=10)
    ap.add_argument("--watch", action="store_true", help="Run 24/7 zero-token inbox folder watcher across all SKUs")
    ap.add_argument("--poll-seconds", type=int, default=15)
    args = ap.parse_args()

    if args.watch:
        watch_loop(args.poll_seconds, args.exclude_vn, args.max_downloads, args.render_count)
        return

    sku_dir = PRODUCTS_DIR / args.sku
    inp = Path(args.input) if args.input else None
    summary = run_sku_pipeline(
        sku_dir,
        input_file=inp,
        exclude_vn=args.exclude_vn,
        max_downloads=args.max_downloads,
        render_count=args.render_count,
    )
    print("=== AUTOPILOT SUMMARY ===", flush=True)
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
