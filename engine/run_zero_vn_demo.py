#!/usr/bin/env python3
"""Download 10 non-VN exact-mold Mlen Diary / Amortals videos, slice, recolor pink->purple,
and assemble a 100% ZERO-VIETNAM exact-mold SKU (products/eyebrow_razor_zero_vn).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import imageio_ffmpeg
import yt_dlp

ROOT = Path(r"C:\Users\Administrator\.gemini\antigravity\scratch\tiktok-factory")
OLD_SKU = ROOT / "products/eyebrow_razor_vn"
NEW_SKU = ROOT / "products/eyebrow_razor_zero_vn"
FF = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()

URLS = [
    ("ph_lypomii", "purple", "demo", "https://www.tiktok.com/@ly.pomii/video/7579602502199282952"),
    ("ph_mlendiary", "purple", "demo", "https://www.tiktok.com/@mlendiary_ph/video/7656045611006971153"),
    ("id_kelly", "purple", "demo", "https://www.tiktok.com/@kelly.11ww/video/7690902054662884626"),
    ("id_anggi", "purple", "demo", "https://www.tiktok.com/@anggi_laksmana/video/7689853851075202322"),
    ("id_rayfy", "purple", "closeup", "https://www.tiktok.com/@rayfypyey/video/7681317410577714453"),
    ("id_milo", "purple", "closeup", "https://www.tiktok.com/@milosaurs19/video/7558684377064983815"),
    ("ph_mich", "purple", "closeup", "https://www.tiktok.com/@onlybymich_/video/7690934323758894342"),
    ("ph_rollyn", "pink", "demo", "https://www.tiktok.com/@rollynmdc/video/7668557113538432277"),
    ("ph_aeiaxx", "pink", "demo", "https://www.tiktok.com/@shopwithaeiaxx_/video/7583897582200556818"),
    ("ph_vee", "pink", "demo", "https://www.tiktok.com/@veeforsuree/video/7701326473747008775"),
]


def load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ing = load_mod("ing", ROOT / "engine/01_ingest_and_cut.py")
    rec = load_mod("rec", ROOT / "engine/01c_recolor_product.py")

    raw_dir = NEW_SKU / "raw_videos"
    sb = NEW_SKU / "shot_bank"
    for s in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot", "_tts_cache"):
        (sb / s).mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)
    (NEW_SKU / "output").mkdir(parents=True, exist_ok=True)

    # Copy profile, identity, TTS cache, and Vietnamese packshot
    shutil.copy2(OLD_SKU / "product_identity.png", NEW_SKU / "product_identity.png")
    prof = json.loads((OLD_SKU / "product_profile.json").read_text(encoding="utf-8"))
    prof["sku_id"] = "eyebrow_razor_zero_vn"
    # Remove any 'female'/'precision'/'net_' keyword lock so every slot draws freely from diverse non-VN exact-mold pool
    for tpl in prof["shot_templates"]:
        for b in tpl["beats"]:
            b.pop("prefer_keyword", None)
    (NEW_SKU / "product_profile.json").write_text(json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.copy2(OLD_SKU / "shot_bank/05_ending_packshot/packshot_vn.mp4", sb / "05_ending_packshot/packshot_vn.mp4")
    if (OLD_SKU / "shot_bank/_tts_cache").exists():
        for f in (OLD_SKU / "shot_bank/_tts_cache").glob("*"):
            shutil.copy2(f, sb / "_tts_cache" / f.name)

    # Copy ONLY non-VN pain/proof/purple-exact clips we already verified from US/MY/TH/AU
    old_sb = OLD_SKU / "shot_bank"
    for fn in ("net_bare_blade_pain.mp4", "xtt_7338073743115308330_auto_01.mp4", "xtt_7561671136577146143_auto_01.mp4", "xtt_7686072602565119246_auto_01.mp4"):
        p = old_sb / "01_hook_pain" / fn
        if p.exists():
            shutil.copy2(p, sb / "01_hook_pain" / fn)
    for fn in ("xtt_7643350235913260309_auto_02.mp4", "xtt_7697170497380896031_auto_01.mp4"):
        p = old_sb / "02_action_demo" / fn
        if p.exists():
            shutil.copy2(p, sb / "02_action_demo" / fn)
    for fn in ("xtt_7338073743115308330_auto_05.mp4",):
        p = old_sb / "03_proof_result" / fn
        if p.exists():
            shutil.copy2(p, sb / "03_proof_result" / fn)
    for fn in ("xtt_7643350235913260309_auto_05.mp4", "xtt_7690862385753525510_auto_01.mp4", "xtt_7690862385753525510_auto_02.mp4"):
        p = old_sb / "04_product_closeup" / fn
        if p.exists():
            shutil.copy2(p, sb / "04_product_closeup" / fn)

    # Download the 10 new PH/ID exact-mold TikTok videos
    ydl_opts = {
        "format": "bv*+ba/best",
        "merge_output_format": "mp4",
        "ffmpeg_location": FF,
        "ignoreerrors": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 20,
        "sleep_interval": 1,
        "retries": 2,
    }
    ok_count = 0
    for tag, color, role, url in URLS:
        out_mp4 = raw_dir / f"x_{tag}.mp4"
        if not out_mp4.exists():
            opts = {**ydl_opts, "outtmpl": str(raw_dir / f"x_{tag}.%(ext)s")}
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    ydl.extract_info(url, download=True)
            except Exception as exc:
                print(f"[Warn] {tag}: {exc}", flush=True)
        # Skip if audio-only / missing
        if not out_mp4.exists() or out_mp4.stat().st_size < 60_000:
            for extra in raw_dir.glob(f"x_{tag}.*"):
                extra.unlink(missing_ok=True)
            print(f"[Skip] {tag} (no video stream)", flush=True)
            continue

        ok_count += 1
        print(f"[OK {ok_count}] Downloaded {out_mp4.name} ({out_mp4.stat().st_size//1024}KB, {color}, {role})", flush=True)
        tmp_slice = sb / f"_tmp_{tag}"
        tmp_slice.mkdir(exist_ok=True)
        ing.auto_slice_video(FF, out_mp4, tmp_slice, thresh=0.24)
        clips = sorted(tmp_slice.glob("*.mp4"))
        if not clips:
            ing.slice_clip(FF, out_mp4, 0.5, 5.5, tmp_slice / f"x_{tag}_auto_01.mp4")
            clips = [tmp_slice / f"x_{tag}_auto_01.mp4"]

        # Pick up to 2 best clips (mid-video action + closeup)
        chosen = clips[:2]
        dst_slot = sb / ("04_product_closeup" if role == "closeup" else "02_action_demo")
        for c in chosen:
            final_clip = dst_slot / c.name
            if color == "pink":
                rec.run_hsv_recolor(FF, c, final_clip, ["pink"], "#A993E6", sat_min=0.16)
            else:
                shutil.copy2(c, final_clip)
        # Also route 1 later clip to 03_proof_result if available
        if len(clips) >= 3:
            c_res = clips[-1]
            dst_res = sb / "03_proof_result" / c_res.name
            if color == "pink":
                rec.run_hsv_recolor(FF, c_res, dst_res, ["pink"], "#A993E6", sat_min=0.16)
            else:
                shutil.copy2(c_res, dst_res)
        shutil.rmtree(tmp_slice, ignore_errors=True)

    print("=== ZERO-VN EXACT-MOLD SLOT COUNTS ===", flush=True)
    for s in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot"):
        print(f"  {s}: {len(list((sb / s).glob('*.mp4')))} clips", flush=True)


if __name__ == "__main__":
    main()
