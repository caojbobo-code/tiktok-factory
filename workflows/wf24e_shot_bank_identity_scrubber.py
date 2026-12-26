#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WF24E — Local RTX 4080 VLM 1:1 Visual Identity Shot-Bank Scrubber ($0 API cost).

Prevents non-identical lookalike products (e.g., white hair-volume clips, yellow cushion brushes,
round blowout rollers, or black hollow spiral combs inside `#06 volume_magic_comb_vn/shot_bank/`)
from ever entering video assembly by comparing a 3-frame contact sheet of every unique source prefix
directly against `products/<sku>/product_identity.png` on our local RTX 4080 Qwen2.5-VL-7B server.

Any prefix failing 1:1 visual match is permanently quarantined in `config/rsi_clip_blacklist.json`!
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from PIL import Image
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
import clip_usage_ledger as clip_ledger  # noqa: E402

FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


def _load_slicer():
    spec = importlib.util.spec_from_file_location("ai_slicer", ROOT / "engine" / "01d_ai_smart_slicer.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_auditor_locks() -> dict[str, str]:
    spec = importlib.util.spec_from_file_location("aud07b", ROOT / "engine" / "07b_funnel_director_auditor.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return dict(getattr(mod, "SKU_STRICT_VISUAL_IDENTITY_LOCKS", {}) or {})


def _build_3f_strip(mp4: Path, out_jpg: Path) -> bool:
    tmp = out_jpg.parent / f"_f3_{mp4.stem[:24]}"
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        # Extract 3 frames spaced across the clip
        cmd = [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(mp4), "-vf", "fps=1,scale=280:-2", "-frames:v", "3", str(tmp / "f%d.jpg"),
        ]
        subprocess.run(cmd, timeout=12, check=False)
        frames = sorted(tmp.glob("f*.jpg"))
        if not frames:
            return False
        imgs = [Image.open(f).convert("RGB").resize((256, 420), Image.Resampling.LANCZOS) for f in frames[:3]]
        strip = Image.new("RGB", (256 * len(imgs), 420), (15, 15, 20))
        for i, im in enumerate(imgs):
            strip.paste(im, (i * 256, 0))
        strip.save(out_jpg, quality=82)
        return True
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def scrub_sku_shot_bank(sku: str, max_prefixes: int = 200, apply: bool = True) -> dict:
    sku_dir = ROOT / "products" / sku
    sb_dir = sku_dir / "shot_bank"
    id_png = sku_dir / "product_identity.png"
    if not sb_dir.exists() or not id_png.exists():
        return {"ok": False, "error": f"missing shot_bank or product_identity.png for {sku}"}

    slicer = _load_slicer()
    if not (hasattr(slicer, "is_local_4080_vlm_up") and slicer.is_local_4080_vlm_up()):
        return {"ok": False, "error": "local RTX 4080 VLM server offline"}

    locks = _load_auditor_locks()
    lock_rule = locks.get(sku) or "Product shown MUST visually match Image 1 (exact shape, housing color, structure)."
    bl_data = clip_ledger.load_rsi_blacklist()

    by_prefix: dict[str, list[Path]] = defaultdict(list)
    for mp4 in sorted(sb_dir.rglob("*.mp4")):
        hit, _ = clip_ledger.is_rsi_blacklisted_clip(sku, mp4, blacklist_data=bl_data)
        if hit:
            continue
        pfx = mp4.name.rsplit("_", 1)[0] if "_" in mp4.name else mp4.stem
        by_prefix[pfx].append(mp4)

    id_b64 = slicer.img_to_b64(Image.open(id_png).convert("RGB"), 320, 84)
    checked = 0
    kept = 0
    banned: list[dict] = []

    prompt = (
        f"You are a STRICT 1:1 visual product identity inspector for TikTok Shop SKU `{sku}`.\n"
        "Image 1 is our OFFICIAL REAL PRODUCT photo. Image 2 is a 3-frame strip from a candidate source video.\n"
        f"{lock_rule}\n"
        "Answer strictly in JSON:\n"
        "- shows_wrong_product_or_lookalike (bool): true if Image 2 shows ANY different product/shape/color (e.g. hair clip instead of comb, round barrel brush, yellow cushion brush, black hollow spiral brush, wax instead of stone, etc.) OR obvious competitor `tiktok:` username watermark!\n"
        "- matches_exact_product_or_clean_result (bool): true ONLY if Image 2 shows our EXACT product from Image 1 OR pure clean hair/skin before-after result with NO wrong tool visible.\n"
        "- reason_zh (string): concise Chinese explanation (<=40 chars).\n"
        'Return JSON: {"shows_wrong_product_or_lookalike":false,"matches_exact_product_or_clean_result":true,"reason_zh":"..."}'
    )

    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        for pfx, files in list(by_prefix.items())[:max_prefixes]:
            rep = files[len(files) // 2]
            strip_jpg = tdp / f"{pfx[:40]}.jpg"
            if not _build_3f_strip(rep, strip_jpg):
                continue
            checked += 1
            try:
                strip_b64 = slicer.img_to_b64(Image.open(strip_jpg).convert("RGB"), 720, 80)
                res, _ = slicer.call_local_4080_vlm_json(prompt, [id_b64, strip_b64], timeout=45)
                wrong = bool(res.get("shows_wrong_product_or_lookalike"))
                ok_match = bool(res.get("matches_exact_product_or_clean_result"))
                rsn = str(res.get("reason_zh") or "non_identical_product")[:80]
                if wrong or not ok_match:
                    banned.append({"prefix": pfx, "clips": len(files), "reason": rsn})
                    if apply:
                        clip_ledger.blacklist_clip(
                            sku,
                            source_prefix=pfx,
                            reason=f"wf24e_4080_wrong_product:{rsn}",
                            actor="wf24e_4080_identity_scrubber",
                        )
                    print(f"  [BAN {len(banned):2d}] {pfx} ({len(files)} clips) -> {rsn}", flush=True)
                else:
                    kept += 1
            except Exception as exc:
                print(f"  [ERR] {pfx}: {exc}", flush=True)

    out = {
        "ok": True,
        "sku": sku,
        "checked_prefixes": checked,
        "kept_prefixes": kept,
        "banned_prefixes": len(banned),
        "apply": apply,
        "sample_banned": banned[:15],
    }
    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="WF24E Local 4080 1:1 Product Identity Shot-Bank Scrubber")
    ap.add_argument("--sku", required=True)
    ap.add_argument("--max-prefixes", type=int, default=200)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    scrub_sku_shot_bank(args.sku, max_prefixes=args.max_prefixes, apply=not args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
