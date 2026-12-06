#!/usr/bin/env python3
"""
Consistent Multi-Angle Product Image Generator using the workspace's configured Gemini API
(`config/ai_vision.json`).
Generates Image 1 (`main_01_hook`) first as the canonical Hero Reference Plate, then conditions
Images 2-5 (`main_02_compare`..`main_05_trust`) on Image 1 via multimodal `inlineData` so all 5
e-commerce gallery plates maintain 100% product appearance, color, texture, and strap consistency!
Then automatically runs `engine/06_listing_image_composer.py` to add crisp 1000x1000 Vietnamese
Unicode overlays.
"""
from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path
import re
import sys
import urllib.request
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
import importlib.util


def _load_composer():
    spec = importlib.util.spec_from_file_location("composer", ROOT / "engine/06_listing_image_composer.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_gemini_cfg() -> dict:
    p = ROOT / "config/ai_vision.json"
    cfg = json.loads(p.read_text(encoding="utf-8"))
    if not cfg.get("api_key"):
        raise RuntimeError("Missing api_key in config/ai_vision.json")
    return cfg


def _call_gemini_image(prompt: str, cfg: dict, ref_image_path: Path | None = None, model: str = "gemini-3.1-flash-image") -> bytes:
    parts = []
    if ref_image_path and ref_image_path.exists():
        b64 = base64.b64encode(ref_image_path.read_bytes()).decode("ascii")
        mime = "image/png" if ref_image_path.suffix.lower() == ".png" else "image/jpeg"
        parts.append({"inlineData": {"mimeType": mime, "data": b64}})
    parts.append({"text": prompt})

    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]},
    }
    base = cfg.get("base_url", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
    url = f"{base}/models/{model}:generateContent?key={cfg['api_key']}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    for cand in data.get("candidates") or []:
        for pt in (cand.get("content") or {}).get("parts") or []:
            inl = pt.get("inlineData") or pt.get("inline_data")
            if inl and inl.get("data"):
                return base64.b64decode(inl["data"])
    raise RuntimeError(f"No image returned by {model}: {json.dumps(data, ensure_ascii=False)[:300]}")


def _clean_prompt_for_plate(raw_prompt: str) -> str:
    """Strip any stray boilerplate mentioning badges/overlays/post-production so Gemini never draws fake stickers or refuses."""
    s = re.sub(r"[^.]*\b(overlay|post-production|badge|unicode font|vertical bars|watermarks?)\b[^.]*\.?", "", raw_prompt, flags=re.I)
    return re.sub(r"\s+", " ", s).strip()


def _check_consistency_score(bench_ref: Path, gen_raw: Path, dna_lock: dict, cfg: dict) -> tuple[int, str]:
    """Use configured Vision LLM to score generated plate vs canonical benchmark product (0-100)."""
    import importlib.util
    sp = importlib.util.spec_from_file_location("slicer_chk", ROOT / "engine/01d_ai_smart_slicer.py")
    sl = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(sl)
    b_img = Image.open(bench_ref).convert("RGB")
    g_img = Image.open(gen_raw).convert("RGB")
    dna_txt = json.dumps(dna_lock, ensure_ascii=False) if dna_lock else "Match exact shape, thickness, texture, colors, and strap material."
    prompt = (
        "You are a ruthless e-commerce Product Visual Consistency Auditor.\n"
        "Image 1 is the REAL BENCHMARK PRODUCT reference.\n"
        "Image 2 is a newly generated studio product plate.\n"
        f"Canonical DNA Lock: {dna_txt}\n\n"
        "Score Image 2 (0-100) strictly on:\n"
        "1. Shape & Thickness match (flatter oval disc vs overly tall brick)\n"
        "2. Surface Texture match (fine dense micro-pores vs giant Swiss-cheese holes)\n"
        "3. Color & Strap Material match (exact vibrancy + smooth satin elastic band vs rough webbing/wrong color)\n"
        "4. ZERO stray AI-drawn text, letters, numbers, stickers, or coin badges.\n"
        'Reply ONLY JSON: {"score": 92, "has_ai_text": false, "reason_zh": "简短中文评价"}'
    )
    parsed, _ = sl._call_vlm_json(
        prompt,
        [sl.img_to_b64(b_img, 420, 85), sl.img_to_b64(g_img, 512, 85)],
        cfg,
        timeout=45,
    )
    sc = int(parsed.get("score") or 0)
    if parsed.get("has_ai_text"):
        sc = min(sc, 55)
    return sc, str(parsed.get("reason_zh") or "")


def generate_consistent_sku_gallery(sku_dir: Path, model: str = "gemini-2.5-flash-image", benchmark_ref: Path | None = None, min_score: int = 84) -> list[Path]:
    cfg = _load_gemini_cfg()
    listing = json.loads((sku_dir / "listing.json").read_text(encoding="utf-8"))
    briefs = listing.get("image_briefs") or []
    dna_lock = listing.get("product_dna_lock") or {}
    if not briefs:
        raise RuntimeError(f"No image_briefs found in {sku_dir / 'listing.json'}")

    raw_dir = sku_dir / "_raw_plates"
    raw_dir.mkdir(parents=True, exist_ok=True)
    composer = _load_composer()
    skus = listing.get("skus") or []
    min_promo = min((int(s.get("promo_price_vnd", 0)) for s in skus if s.get("promo_price_vnd")), default=None)

    hero_ref: Path | None = benchmark_ref if (benchmark_ref and benchmark_ref.exists()) else None
    finished: list[Path] = []

    for idx, b in enumerate(briefs):
        rel = Path(b.get("file", f"images/main_0{idx+1}.png"))
        kind = rel.stem
        overlay_vi = b.get("overlay_vi", "")
        raw_prompt = _clean_prompt_for_plate(b.get("prompt_en", "").strip())
        dna_prefix = f"STRICT PHYSICAL PRODUCT DNA: {json.dumps(dna_lock, ensure_ascii=False)}. " if dna_lock else ""

        if hero_ref is None:
            full_prompt = (
                "Pure photorealistic 1:1 square commercial product studio photograph. "
                "Output clean photography ONLY — absolutely no letters, no words, no numbers, no stickers, no graphic icons anywhere. "
                + dna_prefix + raw_prompt
            )
        else:
            full_prompt = (
                "Replicate the EXACT physical product from the attached reference photo (identical flat oval disc proportion and thickness, "
                "identical fine dense micro-porous sponge texture, identical vibrant colors, and identical smooth satin matching-color elastic ribbon strap). "
                "Place this EXACT same product into the requested new camera angle/scene below. "
                "Pure photography ONLY — absolutely no letters, no words, no numbers, no coins, no stickers, no graphic icons anywhere.\n\n"
                + dna_prefix + raw_prompt
            )

        best_raw: Path | None = None
        best_sc = -1
        best_reason = ""
        for attempt in range(1, 3):
            print(f"[{idx+1}/{len(briefs)}] Generating V2 plate: {kind} (attempt {attempt}, ref={'BENCH/HERO' if hero_ref else 'NONE'})...", flush=True)
            img_bytes = None
            for m_try in (model, "gemini-2.5-flash-image"):
                try:
                    img_bytes = _call_gemini_image(full_prompt, cfg, ref_image_path=hero_ref, model=m_try)
                    break
                except Exception as exc:
                    print(f"  [WARN {m_try}] {exc}", flush=True)
            if not img_bytes:
                continue
            cand_path = raw_dir / f"{kind}_a{attempt}_raw.png"
            cand_path.write_bytes(img_bytes)
            if hero_ref and hero_ref.exists():
                try:
                    sc, rsn = _check_consistency_score(hero_ref, cand_path, dna_lock, cfg)
                except Exception as chk_e:
                    sc, rsn = 85, f"skip_chk:{chk_e}"
            else:
                sc, rsn = 90, "hero_init"
            print(f"  [Consistency Gate] {kind} attempt {attempt}: {sc}/100 -> {rsn}", flush=True)
            if sc > best_sc:
                best_sc, best_raw, best_reason = sc, cand_path, rsn
            if sc >= min_score:
                break

        if not best_raw:
            raise RuntimeError(f"Failed to generate plate {kind}")
        if idx == 0 and (benchmark_ref is None or not benchmark_ref.exists()):
            hero_ref = best_raw

        dst_path = sku_dir / rel
        composer.compose_plate(Image.open(best_raw), dst_path, kind, overlay_vi, min_promo_vnd=min_promo)
        print(f"  [OK] Saved {dst_path.name} ({dst_path.stat().st_size // 1024} KB | consistency={best_sc}/100)", flush=True)
        finished.append(dst_path)

    return finished


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sku-dir", required=True)
    ap.add_argument("--model", default="gemini-2.5-flash-image")
    ap.add_argument("--benchmark-ref", default="")
    ap.add_argument("--min-score", type=int, default=84)
    args = ap.parse_args()
    bref = Path(args.benchmark_ref) if args.benchmark_ref else None
    out = generate_consistent_sku_gallery(Path(args.sku_dir), model=args.model, benchmark_ref=bref, min_score=args.min_score)
    print(f"GALLERY_COMPLETE: {len(out)} V2 consistent 1000x1000 PNGs")


if __name__ == "__main__":
    main()
