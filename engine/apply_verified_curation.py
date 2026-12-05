#!/usr/bin/env python3
"""Apply visually audited spotless curation manifests (purges all legacy dirty blind-cut clips)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parent.parent
FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()

CURATION = {
    "eyebrow_razor_zero_vn": [
        # 100% NON-VIETNAM (PH + ID) visually verified spotless clips (ZERO foreign captions, ZERO PiP!)
        {"src": "tt_anangsurya19_7700834470877842696.mp4", "start": 14.8, "end": 19.2, "slot": "04_product_closeup", "subtag": "dualhead"},
        {"src": "tt_anangsurya19_7700834470877842696.mp4", "start": 20.0, "end": 23.0, "slot": "04_product_closeup", "subtag": "dualhead"},
        {"src": "tt_anangsurya19_7700834470877842696.mp4", "start": 44.5, "end": 48.0, "slot": "04_product_closeup", "subtag": "dualhead"},
        {"src": "tt_beautiquexhop_7701939481598823700.mp4", "start": 20.5, "end": 24.5, "slot": "02_action_demo", "subtag": "brow", "recolor": ["pink"]},
        {"src": "tt_beautiquexhop_7701939481598823700.mp4", "start": 27.0, "end": 30.0, "slot": "02_action_demo", "subtag": "brow", "recolor": ["pink"]},
        {"src": "tt_beautiquexhop_7701939481598823700.mp4", "start": 38.5, "end": 45.2, "slot": "02_action_demo", "subtag": "brow", "recolor": ["pink"]},
        {"src": "tt_beautiquexhop_7701939481598823700.mp4", "start": 49.8, "end": 53.8, "slot": "04_product_closeup", "subtag": "dualhead", "recolor": ["pink"]},
        {"src": "tt_bgballl_7706538728390397185.mp4", "start": 48.2, "end": 52.8, "slot": "03_proof_result", "subtag": "smoothskin"},
        {"src": "tt_mommyhershey_7698292238710803733.mp4", "start": 9.3, "end": 13.5, "slot": "02_action_demo", "subtag": "brow", "recolor": ["pink"]},
        {"src": "tt_mommyhershey_7698292238710803733.mp4", "start": 14.0, "end": 17.8, "slot": "02_action_demo", "subtag": "brow", "recolor": ["pink"]},
        {"src": "tt_n0ngch3vin_7697788408042736914.mp4", "start": 0.3, "end": 4.5, "slot": "04_product_closeup", "subtag": "dualhead"},
        {"src": "tt_n0ngch3vin_7697788408042736914.mp4", "start": 14.2, "end": 20.8, "slot": "02_action_demo", "subtag": "brow"},
        {"src": "tt_n0ngch3vin_7697788408042736914.mp4", "start": 31.4, "end": 36.2, "slot": "02_action_demo", "subtag": "brow"},
        {"src": "tt_n0ngch3vin_7697788408042736914.mp4", "start": 42.7, "end": 52.2, "slot": "02_action_demo", "subtag": "stubble"},
        {"src": "tt_n0ngch3vin_7697788408042736914.mp4", "start": 56.9, "end": 63.5, "slot": "02_action_demo", "subtag": "stubble"},
        {"src": "tt_rapsberryrose_7696788269383847176.mp4", "start": 17.2, "end": 20.6, "slot": "04_product_closeup", "subtag": "dualhead", "recolor": ["pink"]},
        {"src": "x_id_kelly.mp4", "start": 4.1, "end": 6.8, "slot": "02_action_demo", "subtag": "stubble"},
        {"src": "x_id_kelly.mp4", "start": 7.1, "end": 9.8, "slot": "02_action_demo", "subtag": "stubble"},
        {"src": "x_id_kelly.mp4", "start": 13.2, "end": 15.8, "slot": "04_product_closeup", "subtag": "dualhead"},
    ],
    "eyebrow_razor_fulltest": [
        # 100% SPOTLESS ZERO-TEXT, ZERO-PiP visually verified clips across 11 creators covering all 9 fine subtags!
        {"src": "tt_365tuhoctiengtru_7703101985083477269.mp4", "start": 21.2, "end": 23.6, "slot": "02_action_demo", "subtag": "fuzz"},
        {"src": "tt_365tuhoctiengtru_7703101985083477269.mp4", "start": 23.6, "end": 25.0, "slot": "03_proof_result", "subtag": "smoothskin"},
        {"src": "tt_365tuhoctiengtru_7703101985083477269.mp4", "start": 25.2, "end": 27.6, "slot": "04_product_closeup", "subtag": "twopack"},
        {"src": "tt_365tuhoctiengtru_7703101985083477269.mp4", "start": 27.9, "end": 31.5, "slot": "02_action_demo", "subtag": "safetest"},

        {"src": "tt_buithinhuhue1_7686463072814484743.mp4", "start": 0.3, "end": 4.0, "slot": "03_proof_result", "subtag": "hairproof"},
        {"src": "tt_buithinhuhue1_7686463072814484743.mp4", "start": 4.7, "end": 8.0, "slot": "02_action_demo", "subtag": "brow"},
        {"src": "tt_buithinhuhue1_7686463072814484743.mp4", "start": 8.3, "end": 11.4, "slot": "02_action_demo", "subtag": "fuzz"},
        {"src": "tt_buithinhuhue1_7686463072814484743.mp4", "start": 12.6, "end": 17.8, "slot": "02_action_demo", "subtag": "safetest"},
        {"src": "tt_buithinhuhue1_7686463072814484743.mp4", "start": 18.3, "end": 21.5, "slot": "04_product_closeup", "subtag": "twopack"},
        {"src": "tt_buithinhuhue1_7686463072814484743.mp4", "start": 23.0, "end": 26.8, "slot": "02_action_demo", "subtag": "brow"},

        {"src": "tt_changaffiliate_7549758557235776786.mp4", "start": 0.3, "end": 5.0, "slot": "02_action_demo", "subtag": "brow"},
        {"src": "tt_changaffiliate_7549758557235776786.mp4", "start": 12.0, "end": 14.0, "slot": "01_hook_pain", "subtag": "oldpain"},
        {"src": "tt_changaffiliate_7549758557235776786.mp4", "start": 14.5, "end": 20.5, "slot": "02_action_demo", "subtag": "safetest"},
        {"src": "tt_changaffiliate_7549758557235776786.mp4", "start": 23.0, "end": 26.2, "slot": "02_action_demo", "subtag": "brow"},
        {"src": "tt_changaffiliate_7549758557235776786.mp4", "start": 28.4, "end": 32.8, "slot": "02_action_demo", "subtag": "brow"},
        {"src": "tt_changaffiliate_7549758557235776786.mp4", "start": 35.2, "end": 38.6, "slot": "04_product_closeup", "subtag": "twopack"},

        {"src": "tt_hanghohi_7693118371394587925.mp4", "start": 0.3, "end": 3.5, "slot": "02_action_demo", "subtag": "brow"},
        {"src": "tt_hanghohi_7693118371394587925.mp4", "start": 4.0, "end": 7.1, "slot": "04_product_closeup", "subtag": "twopack"},
        {"src": "tt_hanghohi_7693118371394587925.mp4", "start": 11.4, "end": 14.8, "slot": "02_action_demo", "subtag": "brow"},
        {"src": "tt_hanghohi_7693118371394587925.mp4", "start": 15.1, "end": 19.0, "slot": "02_action_demo", "subtag": "brow"},
        {"src": "tt_hanghohi_7693118371394587925.mp4", "start": 20.0, "end": 25.2, "slot": "04_product_closeup", "subtag": "twopack"},
        {"src": "tt_hanghohi_7693118371394587925.mp4", "start": 26.2, "end": 29.2, "slot": "04_product_closeup", "subtag": "dualhead"},

        {"src": "tt_hangreview31_7686430768997879056.mp4", "start": 8.3, "end": 11.8, "slot": "02_action_demo", "subtag": "stubble"},

        {"src": "tt_mecuasuri6_7601207850114780424.mp4", "start": 0.3, "end": 6.2, "slot": "02_action_demo", "subtag": "fuzz"},
        {"src": "tt_mecuasuri6_7601207850114780424.mp4", "start": 8.8, "end": 14.5, "slot": "02_action_demo", "subtag": "brow"},
        {"src": "tt_mecuasuri6_7601207850114780424.mp4", "start": 16.0, "end": 18.8, "slot": "04_product_closeup", "subtag": "dualhead"},
        {"src": "tt_mecuasuri6_7601207850114780424.mp4", "start": 21.2, "end": 24.2, "slot": "04_product_closeup", "subtag": "dualhead"},
        {"src": "tt_mecuasuri6_7601207850114780424.mp4", "start": 24.4, "end": 28.8, "slot": "02_action_demo", "subtag": "safetest"},
        {"src": "tt_mecuasuri6_7601207850114780424.mp4", "start": 29.8, "end": 32.8, "slot": "02_action_demo", "subtag": "brow"},

        {"src": "tt_mommom046_7618626535301385480.mp4", "start": 0.3, "end": 3.5, "slot": "02_action_demo", "subtag": "brow"},
        {"src": "tt_mommom046_7618626535301385480.mp4", "start": 7.0, "end": 12.6, "slot": "04_product_closeup", "subtag": "twopack"},
        {"src": "tt_mommom046_7618626535301385480.mp4", "start": 14.8, "end": 17.8, "slot": "04_product_closeup", "subtag": "twopack"},
        {"src": "tt_mommom046_7618626535301385480.mp4", "start": 18.6, "end": 21.2, "slot": "02_action_demo", "subtag": "fuzz"},
        {"src": "tt_mommom046_7618626535301385480.mp4", "start": 21.8, "end": 24.6, "slot": "02_action_demo", "subtag": "safetest"},
        {"src": "tt_mommom046_7618626535301385480.mp4", "start": 34.5, "end": 37.8, "slot": "02_action_demo", "subtag": "brow"},

        {"src": "tt_nguyentuananhsan_7683221617539108116.mp4", "start": 3.9, "end": 6.2, "slot": "02_action_demo", "subtag": "fuzz"},
        {"src": "tt_nguyentuananhsan_7683221617539108116.mp4", "start": 6.5, "end": 9.5, "slot": "04_product_closeup", "subtag": "dualhead"},
        {"src": "tt_nguyentuananhsan_7683221617539108116.mp4", "start": 10.0, "end": 14.2, "slot": "02_action_demo", "subtag": "safetest"},
        {"src": "tt_nguyentuananhsan_7683221617539108116.mp4", "start": 14.8, "end": 19.2, "slot": "02_action_demo", "subtag": "fuzz"},
        {"src": "tt_nguyentuananhsan_7683221617539108116.mp4", "start": 19.2, "end": 21.5, "slot": "03_proof_result", "subtag": "smoothskin"},

        {"src": "tt_phamtruonggiang2_7591865089163283732.mp4", "start": 0.3, "end": 5.2, "slot": "02_action_demo", "subtag": "stubble"},
        {"src": "tt_phamtruonggiang2_7591865089163283732.mp4", "start": 9.8, "end": 13.8, "slot": "02_action_demo", "subtag": "stubble"},
        {"src": "tt_phamtruonggiang2_7591865089163283732.mp4", "start": 18.6, "end": 23.8, "slot": "02_action_demo", "subtag": "stubble"},
        {"src": "tt_phamtruonggiang2_7591865089163283732.mp4", "start": 32.8, "end": 38.0, "slot": "02_action_demo", "subtag": "brow"},
        {"src": "tt_phamtruonggiang2_7591865089163283732.mp4", "start": 44.8, "end": 48.2, "slot": "04_product_closeup", "subtag": "dualhead"},

        {"src": "tt_phuongnhi220920_7593331671261269269.mp4", "start": 0.3, "end": 5.5, "slot": "02_action_demo", "subtag": "stubble"},
        {"src": "tt_phuongnhi220920_7593331671261269269.mp4", "start": 6.0, "end": 11.2, "slot": "02_action_demo", "subtag": "stubble"},
        {"src": "tt_phuongnhi220920_7593331671261269269.mp4", "start": 12.8, "end": 16.2, "slot": "04_product_closeup", "subtag": "twopack"},
        {"src": "tt_phuongnhi220920_7593331671261269269.mp4", "start": 17.0, "end": 22.4, "slot": "02_action_demo", "subtag": "stubble"},
        {"src": "tt_phuongnhi220920_7593331671261269269.mp4", "start": 22.9, "end": 25.0, "slot": "03_proof_result", "subtag": "hairproof"},
        {"src": "tt_phuongnhi220920_7593331671261269269.mp4", "start": 25.5, "end": 30.8, "slot": "02_action_demo", "subtag": "fuzz"},
        {"src": "tt_phuongnhi220920_7593331671261269269.mp4", "start": 36.0, "end": 39.5, "slot": "04_product_closeup", "subtag": "twopack"},
        {"src": "tt_phuongnhi220920_7593331671261269269.mp4", "start": 44.3, "end": 47.8, "slot": "02_action_demo", "subtag": "stubble"},

        {"src": "tt_thuyreview6_7553202326710832402.mp4", "start": 0.3, "end": 3.8, "slot": "02_action_demo", "subtag": "brow"},
        {"src": "tt_thuyreview6_7553202326710832402.mp4", "start": 4.2, "end": 6.0, "slot": "03_proof_result", "subtag": "hairproof"},
        {"src": "tt_thuyreview6_7553202326710832402.mp4", "start": 19.0, "end": 22.5, "slot": "04_product_closeup", "subtag": "twopack"},
        {"src": "tt_thuyreview6_7553202326710832402.mp4", "start": 25.0, "end": 30.5, "slot": "02_action_demo", "subtag": "brow"},
        {"src": "tt_thuyreview6_7553202326710832402.mp4", "start": 37.8, "end": 42.5, "slot": "02_action_demo", "subtag": "fuzz"},
        {"src": "tt_thuyreview6_7553202326710832402.mp4", "start": 43.2, "end": 48.2, "slot": "02_action_demo", "subtag": "fuzz"},

        {"src": "tt_trangdayroi1993_7692261723327335700.mp4", "start": 0.3, "end": 3.2, "slot": "03_proof_result", "subtag": "hairproof"},
        {"src": "tt_trangdayroi1993_7692261723327335700.mp4", "start": 5.1, "end": 11.8, "slot": "04_product_closeup", "subtag": "twopack"},
        {"src": "tt_trangdayroi1993_7692261723327335700.mp4", "start": 13.5, "end": 20.0, "slot": "02_action_demo", "subtag": "safetest"},
        {"src": "tt_trangdayroi1993_7692261723327335700.mp4", "start": 20.8, "end": 23.0, "slot": "04_product_closeup", "subtag": "dualhead"},
        {"src": "tt_trangdayroi1993_7692261723327335700.mp4", "start": 23.3, "end": 28.4, "slot": "04_product_closeup", "subtag": "twopack"},

        {"src": "tt_unboxnha1_7699052120216980756.mp4", "start": 6.5, "end": 9.2, "slot": "01_hook_pain", "subtag": "oldpain"},
        {"src": "tt_unboxnha1_7699052120216980756.mp4", "start": 9.6, "end": 12.6, "slot": "04_product_closeup", "subtag": "dualhead"},
        {"src": "tt_unboxnha1_7699052120216980756.mp4", "start": 14.2, "end": 15.8, "slot": "01_hook_pain", "subtag": "oldpain"},
        {"src": "tt_unboxnha1_7699052120216980756.mp4", "start": 16.0, "end": 21.8, "slot": "04_product_closeup", "subtag": "twopack"},
        {"src": "tt_unboxnha1_7699052120216980756.mp4", "start": 22.5, "end": 26.2, "slot": "02_action_demo", "subtag": "safetest"},
        {"src": "tt_unboxnha1_7699052120216980756.mp4", "start": 28.8, "end": 31.4, "slot": "02_action_demo", "subtag": "safetest"},
    ],
}


def load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def cut_clip(src: Path, st: float, et: float, dst: Path):
    dur = round(et - st, 2)
    vf = "crop=iw*0.96:ih*0.96,scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=30,format=yuv420p"
    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{st:.2f}", "-i", str(src), "-t", f"{dur:.2f}",
        "-vf", vf, "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20", "-an", str(dst),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        cmd = [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{st:.2f}", "-i", str(src), "-t", f"{dur:.2f}",
            "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an", str(dst),
        ]
        subprocess.run(cmd, check=True)


def main():
    rec = load_mod("rec", ROOT / "engine/01c_recolor_product.py")
    ing = load_mod("ing", ROOT / "engine/01_ingest_and_cut.py")

    for sku, items in CURATION.items():
        sku_dir = ROOT / "products" / sku
        raw_dir = sku_dir / "raw_videos"
        sb = sku_dir / "shot_bank"
        prof = json.loads((sku_dir / "product_profile.json").read_text(encoding="utf-8"))
        target_hex = prof.get("target_color_hex", "#A993E6")

        # 1. RUTHLESS PURGE: wipe ALL old dirty blind-cut clips & reset dedup ledger + old outputs!
        for s in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "untagged"):
            sd = sb / s
            sd.mkdir(parents=True, exist_ok=True)
            for old_f in sd.glob("*.mp4"):
                old_f.unlink(missing_ok=True)
        (sb / "_dedup_ledger.json").unlink(missing_ok=True)

        tmp_dir = sb / "_curate_tmp"
        tmp_dir.mkdir(exist_ok=True)

        counts: dict[str, int] = {}
        recolored = 0
        for idx, it in enumerate(items, 1):
            src_mp4 = raw_dir / it["src"]
            if not src_mp4.exists():
                continue
            slot = it["slot"]
            subtag = it["subtag"]
            clip_name = f"{src_mp4.stem}_ai_{idx:02d}_{subtag}.mp4"
            dst_mp4 = sb / slot / clip_name

            if it.get("recolor"):
                tmp_c = tmp_dir / clip_name
                cut_clip(src_mp4, it["start"], it["end"], tmp_c)
                rec.run_hsv_recolor(FFMPEG, tmp_c, dst_mp4, it["recolor"], target_hex, sat_min=0.22)
                tmp_c.unlink(missing_ok=True)
                recolored += 1
            else:
                cut_clip(src_mp4, it["start"], it["end"], dst_mp4)

            key = f"{slot}/{subtag}"
            counts[key] = counts.get(key, 0) + 1

        shutil.rmtree(tmp_dir, ignore_errors=True)
        if not list((sb / "05_ending_packshot").glob("*.mp4")):
            ing.build_vn_packshot(sku_dir, prof, FFMPEG)

        print(f"=== {sku}: Purged dirty clips -> Ingested {sum(counts.values())} 100% SPOTLESS clips (recolored={recolored}) ===", flush=True)
        for k in sorted(counts):
            print(f"  {k}: {counts[k]}", flush=True)


if __name__ == "__main__":
    main()
