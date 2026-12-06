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


def generate_consistent_sku_gallery(sku_dir: Path, model: str = "gemini-3.1-flash-image") -> list[Path]:
    cfg = _load_gemini_cfg()
    listing = json.loads((sku_dir / "listing.json").read_text(encoding="utf-8"))
    briefs = listing.get("image_briefs") or []
    if not briefs:
        raise RuntimeError(f"No image_briefs found in {sku_dir / 'listing.json'}")

    raw_dir = sku_dir / "_raw_plates"
    raw_dir.mkdir(parents=True, exist_ok=True)
    composer = _load_composer()
    skus = listing.get("skus") or []
    min_promo = min((int(s.get("promo_price_vnd", 0)) for s in skus if s.get("promo_price_vnd")), default=None)

    hero_ref: Path | None = None
    finished: list[Path] = []

    for idx, b in enumerate(briefs):
        rel = Path(b.get("file", f"images/main_0{idx+1}.png"))
        kind = rel.stem
        overlay_vi = b.get("overlay_vi", "")
        raw_prompt = b.get("prompt_en", "").strip()
        # Enforce zero baked-in AI text & 100% hero reference consistency
        if idx == 0:
            full_prompt = (
                "Generate a photorealistic 1:1 square commercial e-commerce studio product photograph. "
                "CRITICAL: ZERO text, ZERO letters, ZERO numbers, ZERO badges, ZERO logos, ZERO watermarks anywhere in the image. "
                "Leave clean uncluttered negative space near the top and bottom edges for post-production overlays.\n\n"
                + raw_prompt
            )
        else:
            full_prompt = (
                "Using the attached reference product photo as the EXACT canonical product (preserve the IDENTICAL product shape, "
                "open-cell porous honeycomb texture, thickness, colors, and matching-color wide ribbon hand strap — DO NOT alter the product design or strap color!), "
                "generate a photorealistic 1:1 square commercial e-commerce photograph for this angle/scene. "
                "CRITICAL: ZERO text, ZERO letters, ZERO numbers, ZERO badges, ZERO logos, ZERO watermarks anywhere in the image. "
                "Leave clean negative space near the top and bottom edges.\n\n"
                + raw_prompt
            )

        print(f"[{idx+1}/{len(briefs)}] Generating consistent plate: {kind} (ref={'YES' if hero_ref else 'HERO'})...", flush=True)
        img_bytes = None
        for m_try in (model, "gemini-2.5-flash-image"):
            try:
                img_bytes = _call_gemini_image(full_prompt, cfg, ref_image_path=hero_ref, model=m_try)
                break
            except Exception as exc:
                print(f"  [WARN {m_try}] {exc}", flush=True)
        if not img_bytes:
            raise RuntimeError(f"Failed to generate plate {kind}")

        raw_path = raw_dir / f"{kind}_raw.png"
        raw_path.write_bytes(img_bytes)
        if idx == 0:
            hero_ref = raw_path

        dst_path = sku_dir / rel
        composer.compose_plate(Image.open(raw_path), dst_path, kind, overlay_vi, min_promo_vnd=min_promo)
        print(f"  [OK] Composed {dst_path.name} ({dst_path.stat().st_size // 1024} KB)", flush=True)
        finished.append(dst_path)

    return finished


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sku-dir", required=True)
    ap.add_argument("--model", default="gemini-3.1-flash-image")
    args = ap.parse_args()
    out = generate_consistent_sku_gallery(Path(args.sku_dir), model=args.model)
    print(f"GALLERY_COMPLETE: {len(out)} consistent 1000x1000 PNGs")


if __name__ == "__main__":
    main()
