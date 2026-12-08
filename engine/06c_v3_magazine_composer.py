#!/usr/bin/env python3
"""V3 Brand-Magazine Editorial Main Image & Visual Detail Page Studio.

Upgrades our product listings from V2 plain studio plates + dark pills to
V3 Luxury Beauty/Lifestyle Brand-Magazine art direction (benchmarked against
the 218K-sold J-Mornics / Vince Beauty cover & outperforming it with strict
18% bottom safe-zone protection for TikTok 12.12 / Freeship XTRA banners!).

Hybrid Architecture:
  1. Gemini (`gemini-3.1-flash-image`) conditioned on `product_identity.png`
     generates 100% ZERO-TEXT, photorealistic editorial photography plates
     (Asian/VN model in action + multi-unit lineup + macro zoom insets + 4-scene collage).
  2. Supersampled Pillow Brand-Magazine Typography & Vector Layout Composer adds
     100%-accurate Vietnamese Unicode Serif + Sans typography (`Times New Roman Bold`
     + `Segoe UI`), circular macro callout medallions with soft drop shadows,
     sleek minimalist line icons, and safe-zone price anchor cards.
"""
from __future__ import annotations

import argparse
import base64
import json
import math
from pathlib import Path
import time
import urllib.error
import urllib.request
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
FONT_DIR = Path(r"C:\Windows\Fonts")


def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        FONT_DIR / name,
        FONT_DIR / "timesbd.ttf",
        FONT_DIR / "segoeuib.ttf",
        FONT_DIR / "arialbd.ttf",
    ]
    for p in candidates:
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def load_gemini_cfg() -> dict:
    p = ROOT / "config/ai_vision.json"
    cfg = json.loads(p.read_text(encoding="utf-8"))
    if not cfg.get("api_key"):
        raise RuntimeError("Missing api_key in config/ai_vision.json")
    return cfg


def gen_editorial_plate(
    ref_images: list[Path],
    prompt: str,
    out_path: Path,
    size: tuple[int, int] = (1000, 1000),
    aspect_ratio: str = "1:1",
    model: str = "gemini-3.1-flash-image",
    force: bool = False,
) -> Path:
    if out_path.exists() and not force:
        return out_path
    cfg = load_gemini_cfg()
    parts = []
    for rp in ref_images:
        if rp.exists():
            b64 = base64.b64encode(rp.read_bytes()).decode("ascii")
            mime = "image/png" if rp.suffix.lower() == ".png" else "image/jpeg"
            parts.append({"inlineData": {"mimeType": mime, "data": b64}})
    parts.append({"text": prompt})
    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {
            "responseModalities": ["IMAGE", "TEXT"],
            "imageConfig": {"aspectRatio": aspect_ratio},
        },
    }
    base = cfg.get("base_url", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
    fallback_models = [model, "gemini-2.5-flash-image", "gemini-3.1-flash-lite-image", "gemini-3-pro-image"]
    # deduplicate preserving order
    models_try = list(dict.fromkeys(fallback_models))

    def _call(pl: dict, mdl: str) -> dict:
        u = f"{base}/models/{mdl}:generateContent?key={cfg['api_key']}"
        req = urllib.request.Request(
            u,
            data=json.dumps(pl).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8"))

    data = None
    last_err = None
    for mdl in models_try:
        for attempt in range(3):
            try:
                cand_data = _call(payload, mdl)
                # Verify an image part actually came back; if model returned refusal text, try next model
                has_img = any(
                    (pt.get("inlineData") or pt.get("inline_data") or {}).get("data")
                    for c in (cand_data.get("candidates") or [])
                    for pt in ((c.get("content") or {}).get("parts") or [])
                )
                if has_img:
                    data = cand_data
                    break
                last_err = RuntimeError(f"{mdl} returned no image: {json.dumps(cand_data, ensure_ascii=False)[:200]}")
                print(f"  [{mdl} returned text-only] switching fallback model...", flush=True)
                break
            except urllib.error.HTTPError as e:
                err = e.read().decode("utf-8", errors="ignore")
                if e.code == 400 and "imageConfig" in err:
                    payload["generationConfig"].pop("imageConfig", None)
                    continue
                if e.code in (404, 429, 500, 502, 503, 504):
                    if e.code != 404 and attempt < 2:
                        wait_s = 22 if e.code == 429 else 6
                        print(f"  [{mdl} HTTP {e.code}] retrying in {wait_s}s ({attempt+1}/2)...", flush=True)
                        time.sleep(wait_s)
                        last_err = e
                        continue
                    print(f"  [{mdl} HTTP {e.code}] switching to next fallback image model...", flush=True)
                    last_err = e
                    break
                raise RuntimeError(f"Gemini plate HTTP {e.code}: {err[:300]}") from e
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
                print(f"  [{mdl} network/SSL error: {str(e)[:120]}] retrying in 4s ({attempt+1}/3)...", flush=True)
                last_err = e
                time.sleep(4)
                continue
        if data is not None:
            break
    if data is None:
        raise RuntimeError(f"Gemini plate failed across {models_try}: {last_err}")

    img_bytes = None
    for cand in data.get("candidates") or []:
        for pt in (cand.get("content") or {}).get("parts") or []:
            inl = pt.get("inlineData") or pt.get("inline_data")
            if inl and inl.get("data"):
                img_bytes = base64.b64decode(inl["data"])
                break
        if img_bytes:
            break
    if not img_bytes:
        raise RuntimeError(f"No image returned by Gemini: {json.dumps(data, ensure_ascii=False)[:300]}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(".tmp.png")
    tmp.write_bytes(img_bytes)
    with Image.open(tmp) as im:
        fitted = ImageOps.fit(im.convert("RGB"), size, method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        fitted.save(out_path, format="PNG")
    tmp.unlink(missing_ok=True)
    time.sleep(4)  # polite pacing to stay comfortably under Gemini RPM burst cap
    return out_path


# ─── Vector / Typography Helpers ──────────────────────────────────────────────

def _draw_shadow_rounded_rect(
    canvas: Image.Image,
    xy: tuple[int, int, int, int],
    radius: int,
    fill: tuple,
    outline: tuple | None = None,
    outline_w: int = 2,
    shadow_alpha: int = 45,
    shadow_offset: tuple[int, int] = (0, 6),
    shadow_blur: int = 12,
):
    x1, y1, x2, y2 = xy
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.rounded_rectangle(
        [x1 + shadow_offset[0], y1 + shadow_offset[1], x2 + shadow_offset[0], y2 + shadow_offset[1]],
        radius=radius,
        fill=(45, 25, 85, shadow_alpha),
    )
    sh = sh.filter(ImageFilter.GaussianBlur(shadow_blur))
    canvas.alpha_composite(sh)

    ov = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.rounded_rectangle([x1, y1, x2, y2], radius=radius, fill=fill, outline=outline, width=outline_w)
    canvas.alpha_composite(ov)


def _draw_text_with_halo(
    canvas: Image.Image,
    pos: tuple[int, int],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple,
    halo_fill: tuple = (255, 255, 255, 225),
    halo_w: int = 4,
    anchor: str = "la",
):
    ov = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.text(pos, text, font=font, fill=fill, anchor=anchor, stroke_width=halo_w, stroke_fill=halo_fill)
    canvas.alpha_composite(ov)


def _paste_circular_zoom(
    canvas: Image.Image,
    zoom_img_path: Path,
    center: tuple[int, int],
    diameter: int,
    ring_color: tuple = (152, 118, 214, 255),
):
    cx, cy = center
    r = diameter // 2
    x0, y0 = cx - r, cy - r

    # Soft shadow behind circle
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.ellipse([x0 - 2, y0 + 5, x0 + diameter + 2, y0 + diameter + 9], fill=(55, 32, 100, 60))
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    canvas.alpha_composite(sh)

    # Crop & mask circular zoom photo (2x supersampled edge)
    with Image.open(zoom_img_path) as zim:
        sq = ImageOps.fit(zim.convert("RGBA"), (diameter, diameter), method=Image.Resampling.LANCZOS)
    mask_hi = Image.new("L", (diameter * 2, diameter * 2), 0)
    md = ImageDraw.Draw(mask_hi)
    md.ellipse([4, 4, diameter * 2 - 4, diameter * 2 - 4], fill=255)
    mask = mask_hi.resize((diameter, diameter), Image.Resampling.LANCZOS)

    circle_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    circle_layer.paste(sq, (x0, y0), mask)
    canvas.alpha_composite(circle_layer)

    # Crisp double ring (white outer + soft lavender inner)
    ring = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.ellipse([x0 - 4, y0 - 4, x0 + diameter + 4, y0 + diameter + 4], outline=(255, 255, 255, 250), width=5)
    rd.ellipse([x0, y0, x0 + diameter, y0 + diameter], outline=ring_color, width=3)
    canvas.alpha_composite(ring)


def _draw_4pt_star(canvas: Image.Image, cx: int, cy: int, r: int = 16, fill=(138, 96, 208, 255)):
    ov = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    inner = max(3, int(r * 0.28))
    pts = [
        (cx, cy - r),
        (cx + inner, cy - inner),
        (cx + r, cy),
        (cx + inner, cy + inner),
        (cx, cy + r),
        (cx - inner, cy + inner),
        (cx - r, cy),
        (cx - inner, cy - inner),
    ]
    d.polygon(pts, fill=fill, outline=(255, 255, 255, 230))
    canvas.alpha_composite(ov)


def _draw_tiny_check(canvas: Image.Image, cx: int, cy: int, color=(98, 56, 172, 255), bg=(236, 226, 255, 255)):
    ov = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    r = 10
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=bg)
    d.line([(cx - 5, cy), (cx - 1, cy + 4), (cx + 5, cy - 4)], fill=color, width=3)
    canvas.alpha_composite(ov)


def _draw_minimal_badge_icon(canvas: Image.Image, cx: int, cy: int, kind: str, color=(94, 58, 158, 255)):
    ov = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    r = 22
    # Translucent frosted circle
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 232), outline=(170, 142, 224, 220), width=2)
    if kind == "check":
        d.line([(cx - 9, cy + 1), (cx - 2, cy + 8), (cx + 10, cy - 7)], fill=color, width=3)
    elif kind == "shield":
        pts = [(cx, cy - 11), (cx + 10, cy - 6), (cx + 8, cy + 5), (cx, cy + 12), (cx - 8, cy + 5), (cx - 10, cy - 6)]
        d.polygon(pts, outline=color, fill=(242, 235, 255, 220))
        d.line([(cx - 4, cy + 1), (cx - 1, cy + 4), (cx + 5, cy - 3)], fill=color, width=2)
    elif kind == "sparkle":
        d.line([(cx, cy - 11), (cx, cy + 11)], fill=color, width=2)
        d.line([(cx - 11, cy), (cx + 11, cy)], fill=color, width=2)
        d.line([(cx - 6, cy - 6), (cx + 6, cy + 6)], fill=color, width=2)
        d.line([(cx - 6, cy + 6), (cx + 6, cy - 6)], fill=color, width=2)
    canvas.alpha_composite(ov)


def _draw_top_soft_vignette(canvas: Image.Image, h_px: int = 235, tint=(246, 240, 255)):
    """Subtle top luminous pastel veil so magazine serif title always reads effortlessly."""
    W, H = canvas.size
    veil = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = veil.load()
    for y in range(min(h_px, H)):
        alpha = int(195 * (1.0 - (y / h_px)) ** 1.6)
        for x in range(W):
            px[x, y] = (tint[0], tint[1], tint[2], alpha)
    canvas.alpha_composite(veil)


def _draw_left_soft_veil(canvas: Image.Image, w_px: int = 345, y_start: int = 200, y_end: int = 810, tint=(248, 244, 255)):
    W, H = canvas.size
    veil = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = veil.load()
    for y in range(max(0, y_start), min(H, y_end)):
        # Vertical fade in/out
        vf = 1.0
        if y - y_start < 40:
            vf = (y - y_start) / 40.0
        elif y_end - y < 50:
            vf = (y_end - y) / 50.0
        for x in range(min(w_px, W)):
            hf = (1.0 - (x / w_px)) ** 1.35
            a = int(165 * vf * hf)
            px[x, y] = (tint[0], tint[1], tint[2], a)
    canvas.alpha_composite(veil)


# ─── Eyebrow Razor V3 Flagship Kit (5 Main + 4 Visual Detail Infographics) ────

EYEBROW_DNA_DESC = (
    "EXACT PRODUCT APPEARANCE LOCK (match reference image 100%): "
    "Matte pastel-lavender (#B79CED) flat-sided ergonomic handle double-headed eyebrow razor with NO logo or text on the handle; "
    "one end has a longer wide stainless-steel micro-guarded safety blade, the opposite end has a shorter narrow precision micro-guarded blade; "
    "both ends fit frosted translucent clear plastic protective caps. Do NOT change color, do NOT make it pink or blue, do NOT add brand logos or text."
)


def build_eyebrow_v3_kit(force_regen: bool = False) -> dict:
    ref_plate = ROOT / "products/eyebrow_razor_fulltest/product_identity.png"
    if not ref_plate.exists():
        raise FileNotFoundError(ref_plate)

    out_root = ROOT / "tri_agent_hub/shared_files/ready_to_upload/eyebrow_razor_v3"
    raw_dir = out_root / "_raw_plates"
    main_dir = out_root / "images"
    detail_dir = out_root / "detail_images"
    for d in (raw_dir, main_dir, detail_dir):
        d.mkdir(parents=True, exist_ok=True)

    # ── STEP 1: Generate ZERO-TEXT Luxury Beauty Editorial Plates via Gemini ──
    plates_spec = [
        (
            "raw_01_cover.png", (1000, 1000), "1:1",
            "High-end Vietnamese K-beauty e-commerce hero cover photograph, 1:1 square, luxury magazine editorial lighting, "
            "soft dreamy pastel lavender-to-pearl-white smooth studio gradient background. "
            f"{EYEBROW_DNA_DESC} "
            "COMPOSITION (follow exact spatial layout!): "
            "- TOP 22% of frame: clean airy soft lavender-white studio background gradient (completely empty for magazine typography). "
            "- LEFT 34% of frame: clean airy soft pastel lavender-white space (completely empty for circular macro badges). "
            "- CENTER (x=34% to 58%, y=25% to 78%): TWO exact matte pastel-lavender double-headed eyebrow razors standing neatly upright side-by-side on a sleek low minimalist white-lavender glossy round pedestal, with their translucent clear caps standing neatly beside them. "
            "- RIGHT 42% of frame (x=56% to 98%, y=18% to 92%): A gorgeous young Vietnamese beauty model in her early 20s with glowing porcelain skin, tidy hair in a chic high bun, soft natural makeup, gentle confident smile looking toward camera, gracefully holding ONE exact matte pastel-lavender double-headed eyebrow razor delicately near her eyebrow arch to demonstrate effortless precision trimming. "
            "- BOTTOM 18% of frame: soft clean pastel lavender gradient pedestal shadow, completely uncluttered. "
            "CRITICAL: ZERO text, ZERO letters, ZERO numbers, ZERO watermarks, ZERO icons, ZERO stickers anywhere in the image!"
        ),
        (
            "raw_zoom_wide.png", (512, 512), "1:1",
            "Ultra-crisp beauty macro close-up photograph of a young Vietnamese woman's clean eyebrow and upper eye area in soft studio lighting. "
            f"{EYEBROW_DNA_DESC} "
            "Her fingers gently glide the LONGER WIDE stainless-steel micro-guarded blade end of the matte pastel-lavender eyebrow razor along the upper edge of her neat natural eyebrow. "
            "Clean bright skin texture, photorealistic editorial beauty shot. ZERO text, ZERO icons, ZERO watermarks."
        ),
        (
            "raw_zoom_mini.png", (512, 512), "1:1",
            "Ultra-crisp beauty macro close-up photograph of a young Vietnamese woman's neat eyebrow tail and brow bone in soft bright beauty lighting. "
            f"{EYEBROW_DNA_DESC} "
            "Her fingers delicately angle the SHORTER NARROW PRECISION stainless-steel micro-guarded blade end of the matte pastel-lavender eyebrow razor to trim tiny fine stray hairs at the brow arch and tail. "
            "Photorealistic clean skincare photography. ZERO text, ZERO icons, ZERO watermarks."
        ),
        (
            "raw_02_macro_anatomy.png", (1000, 1000), "1:1",
            "Luxury beauty editorial macro product photography on a luminous pearl-white marble & soft lavender silk backdrop, 1:1 square. "
            f"{EYEBROW_DNA_DESC} "
            "One matte pastel-lavender double-headed eyebrow razor rests cleanly across the center-middle at a slight elegant diagonal, caps removed and resting nearby on the lower right, clearly showcasing BOTH the longer wide micro-guarded steel blade on one end and the shorter narrow precision blade on the opposite end with crisp metallic micro-guard teeth sparkling gently in soft daylight. "
            "Leave generous clean airy pastel-white space along top 24%, left/right margins, and bottom 20% for callout annotations. ZERO text, ZERO arrows, ZERO logos."
        ),
        (
            "raw_03_before_after.png", (1000, 1000), "1:1",
            "High-end clean skincare Before-and-After editorial split photograph, 1:1 square, soft pastel lavender-cream studio aesthetic. "
            f"{EYEBROW_DNA_DESC} "
            "Left half shows a realistic close-up of slightly messy untrimmed eyebrow hairs and fine facial peach fuzz looking dull under foundation; "
            "right half shows the same young Vietnamese woman's freshly groomed crisp eyebrow arch and radiant silky glass-skin cheek finish with zero redness, while the matte pastel-lavender double-headed eyebrow razor rests cleanly in the lower center foreground on pearl marble. "
            "Leave clean soft space at top 20% and bottom 18%. ZERO text, ZERO labels, ZERO watermarks."
        ),
        (
            "raw_04_unisex_4scenes.png", (1000, 1000), "1:1",
            "Clean luxury beauty lifestyle 2x2 grid photo collage with crisp thin white borders, 1:1 square, pastel bright natural daylight aesthetic. "
            f"{EYEBROW_DNA_DESC} "
            "4 authentic Vietnamese daily-use scenes inside the 2x2 grid (centered between y=20% and y=84% with clean pastel lavender header space at top 18% and footer space at bottom 15%): "
            "Top-Left: young Vietnamese woman shaping eyebrow neatly at vanity mirror with the matte lavender razor; "
            "Top-Right: woman gently dermaplaning fine facial cheek peach fuzz before applying foundation; "
            "Bottom-Left: clean young Vietnamese man neatly trimming stray beard/sideburn detail with the small precision tip of the matte lavender razor; "
            "Bottom-Right: two matte lavender razors with clear protective caps tucked neatly into a chic pastel lilac travel makeup pouch. "
            "ZERO text, ZERO numbers, ZERO watermarks."
        ),
        (
            "raw_05_combo_value.png", (1000, 1000), "1:1",
            "Luxury pastel beauty studio tabletop product display on a soft lavender-white stepped acrylic pedestal, 1:1 square, airy editorial lighting. "
            f"{EYEBROW_DNA_DESC} "
            "Left side of middle pedestal displays 1 matte pastel-lavender double-headed razor + its 2 translucent clear caps neatly; "
            "right side of middle pedestal displays a generous value bundle of 2 matte pastel-lavender double-headed razors + 4 translucent clear caps standing upright with subtle pearlescent light glow. "
            "Generous clean soft lavender-white space in top 24% and bottom 26% for combo comparison pricing and shipping badges. ZERO text, ZERO logos."
        ),
        (
            "raw_detail_01_story.png", (1000, 1200), "3:4",
            "Luxury Korean/Vietnamese beauty magazine full-page vertical editorial photograph, 3:4 portrait, soft dreamy lavender-pearl studio daylight. "
            f"{EYEBROW_DNA_DESC} "
            "A radiant young Vietnamese woman with flawless luminous glass-skin makeup smiles warmly at a sunlit vanity mirror holding the exact matte pastel-lavender double-headed eyebrow razor gracefully near her cheek, with clean airy pastel-lavender negative space in the upper 30% and lower 24% for editorial Vietnamese typography. ZERO text, ZERO watermarks."
        ),
        (
            "raw_detail_02_steps.png", (1000, 1200), "3:4",
            "Clean pastel beauty editorial 3-panel vertical step-by-step skincare visual photo on pearl-white and lavender stone, 3:4 portrait, soft daylight. "
            f"{EYEBROW_DNA_DESC} "
            "Three clean horizontal rounded-edge photographic frames stacked neatly in the middle (leaving clean top 18% and bottom 16%): "
            "Frame 1: clean fingers smoothly pulling the translucent clear cap off the matte lavender razor; "
            "Frame 2: close-up of the razor angled gently at 45 degrees gliding smoothly along a neat eyebrow arch; "
            "Frame 3: wiping the steel micro-guard blade gently on a soft white tissue and snapping the clear protective cap back on. "
            "ZERO text, ZERO numbers, ZERO arrows."
        ),
    ]

    for fname, sz, ar, pr in plates_spec:
        print(f"[V3 Plate] Generating {fname} ({sz[0]}x{sz[1]})...", flush=True)
        gen_editorial_plate([ref_plate], pr, raw_dir / fname, size=sz, aspect_ratio=ar, force=force_regen)

    # ── STEP 2: Compose 5 V3 Brand-Magazine Main Images (1000x1000) ──
    PLUM_DARK = (62, 34, 114, 255)
    PLUM_MED = (104, 68, 168, 255)
    LAV_PILL = (128, 92, 192, 240)
    WHITE = (255, 255, 255, 255)
    INK_DARK = (46, 36, 68, 255)
    GOLD_ACCENT = (255, 232, 145, 255)

    # === MAIN 01: Brand-Magazine Flagship Cover (Directly beating 218K competitor!) ===
    m1 = Image.open(raw_dir / "raw_01_cover.png").convert("RGBA")
    _draw_top_soft_vignette(m1, h_px=245, tint=(245, 238, 255))
    _draw_left_soft_veil(m1, w_px=375, y_start=215, y_end=805, tint=(249, 245, 255))

    # Top-left clean store brand tag (subtle, minimalist like VINCE BEAUTY)
    _draw_shadow_rounded_rect(m1, (26, 24, 198, 76), radius=10, fill=(255, 255, 255, 235), outline=(112, 76, 176, 230), outline_w=2, shadow_alpha=25, shadow_blur=6)
    d1 = ImageDraw.Draw(m1)
    d1.text((112, 41), "KIM CÁT", font=_font("timesbd.ttf", 23), fill=PLUM_DARK, anchor="mm")
    d1.text((112, 63), "BEAUTY TOOLS", font=_font("segoeuib.ttf", 11), fill=PLUM_MED, anchor="mm")

    # Magazine Serif Display Title (centered-upper, airy & bold with crisp vector 4-pt stars)
    _draw_text_with_halo(m1, (515, 58), "DAO TỈA", font=_font("timesbd.ttf", 54), fill=PLUM_DARK, halo_w=5, anchor="mm")
    _draw_4pt_star(m1, 365, 56, r=17)
    _draw_4pt_star(m1, 665, 56, r=17)
    _draw_text_with_halo(m1, (515, 118), "LÔNG MÀY 2 ĐẦU", font=_font("timesbd.ttf", 54), fill=PLUM_DARK, halo_w=5, anchor="mm")

    # Sleek Lavender Pill Subheadline
    _draw_shadow_rounded_rect(m1, (190, 154, 840, 194), radius=20, fill=LAV_PILL, outline=(255, 255, 255, 180), outline_w=2, shadow_alpha=40, shadow_blur=8)
    d1 = ImageDraw.Draw(m1)
    d1.text((515, 174), "TỈA DỄ DÀNG  •  CHUẨN TỪNG NÉT  •  LƯỚI AN TOÀN CHO DA", font=_font("segoeuib.ttf", 18), fill=WHITE, anchor="mm")

    # Left Column: 2 Circular Macro Functional Zoom Bubbles + Crisp Labels
    _paste_circular_zoom(m1, raw_dir / "raw_zoom_wide.png", center=(104, 304), diameter=136)
    _draw_shadow_rounded_rect(m1, (162, 248, 366, 358), radius=16, fill=(255, 255, 255, 228), outline=(196, 174, 236, 210), outline_w=2, shadow_alpha=28, shadow_blur=8)
    d1 = ImageDraw.Draw(m1)
    d1.text((178, 260), "ĐẦU DAO LỚN", font=_font("segoeuib.ttf", 20), fill=PLUM_DARK)
    d1.text((178, 288), "Tỉa vùng rộng, cạo", font=_font("segoeui.ttf", 17), fill=INK_DARK)
    d1.text((178, 310), "lông tơ má & trán", font=_font("segoeui.ttf", 17), fill=INK_DARK)
    d1.text((178, 332), "mịn ăn kem nền", font=_font("segoeui.ttf", 17), fill=INK_DARK)

    _paste_circular_zoom(m1, raw_dir / "raw_zoom_mini.png", center=(104, 466), diameter=136)
    _draw_shadow_rounded_rect(m1, (162, 410, 366, 520), radius=16, fill=(255, 255, 255, 228), outline=(196, 174, 236, 210), outline_w=2, shadow_alpha=28, shadow_blur=8)
    d1 = ImageDraw.Draw(m1)
    d1.text((178, 422), "ĐẦU DAO NHỎ", font=_font("segoeuib.ttf", 20), fill=PLUM_DARK)
    d1.text((178, 450), "Tỉa đuôi mày, góc", font=_font("segoeui.ttf", 17), fill=INK_DARK)
    d1.text((178, 472), "hẹp quanh mũi tai", font=_font("segoeui.ttf", 17), fill=INK_DARK)
    d1.text((178, 494), "siêu gọn tinh tế", font=_font("segoeui.ttf", 17), fill=INK_DARK)

    # Left Lower-Mid: 3 Minimalist Line Icons + Benefits (STRICTLY ABOVE y=800 safe zone!)
    benefits = [
        ("sparkle", "LƯỚT ÊM MƯỢT", "Không rát hay ửng đỏ"),
        ("shield", "LƯỚI BẢO VỆ AN TOÀN", "Người mới dùng yên tâm"),
        ("check", "KÈM 2 NẮP ĐẬY SẠCH", "Gọn nhẹ mang theo túi"),
    ]
    by = 576
    for kind, btitle, bsub in benefits:
        _draw_minimal_badge_icon(m1, 64, by + 16, kind)
        _draw_text_with_halo(m1, (98, by - 2), btitle, font=_font("segoeuib.ttf", 18), fill=PLUM_DARK, halo_w=3)
        _draw_text_with_halo(m1, (98, by + 20), bsub, font=_font("segoeui.ttf", 15), fill=INK_DARK, halo_w=2)
        by += 68

    # Right Lower-Mid Price Anchor Card — STRICTLY ABOVE y=810 (ZERO overlap with TikTok 12.12/Freeship bottom 18% bar!!)
    px1, py1, px2, py2 = 590, 622, 974, 804
    _draw_shadow_rounded_rect(m1, (px1, py1, px2, py2), radius=22, fill=(255, 255, 255, 242), outline=(146, 108, 212, 245), outline_w=3, shadow_alpha=65, shadow_blur=14)
    # Top header ribbon inside card
    _draw_shadow_rounded_rect(m1, (px1 + 10, py1 + 10, px2 - 10, py1 + 48), radius=14, fill=(108, 68, 178, 255), shadow_alpha=0, shadow_blur=1)
    d1 = ImageDraw.Draw(m1)
    d1.text(((px1 + px2) // 2, py1 + 29), "DEAL COMBO 2 CÂY (4 NẮP ĐẬY)", font=_font("segoeuib.ttf", 19), fill=WHITE, anchor="mm")
    # Strikethrough anchor + pill (pixel-accurate bbox over ONLY 45.000₫)
    f_strike = _font("segoeui.ttf", 18)
    lbl_prefix = "Giá gốc "
    lbl_price = "45.000₫"
    d1.text((px1 + 24, py1 + 60), lbl_prefix + lbl_price, font=f_strike, fill=(135, 125, 155, 255))
    b_pref = d1.textbbox((px1 + 24, py1 + 60), lbl_prefix, font=f_strike)
    b_full = d1.textbbox((px1 + 24, py1 + 60), lbl_prefix + lbl_price, font=f_strike)
    mid_y = (b_full[1] + b_full[3]) // 2 + 1
    d1.line([(b_pref[2] - 2, mid_y), (b_full[2] + 2, mid_y)], fill=(210, 58, 92, 235), width=2)
    _draw_shadow_rounded_rect(m1, (px1 + 194, py1 + 56, px2 - 16, py1 + 84), radius=12, fill=(236, 72, 120, 255), shadow_alpha=0, shadow_blur=1)
    d1 = ImageDraw.Draw(m1)
    d1.text(((px1 + 194 + px2 - 16) // 2, py1 + 70), "TIẾT KIỆM HƠN", font=_font("segoeuib.ttf", 14), fill=WHITE, anchor="mm")
    # Huge Price Hero
    d1.text((px1 + 26, py1 + 92), "32.000₫", font=_font("timesbd.ttf", 52), fill=(98, 42, 168, 255))
    d1.text((px1 + 225, py1 + 112), "/ 2 CÂY", font=_font("segoeuib.ttf", 22), fill=PLUM_MED)
    # Sub line: single unit entry price
    d1.text(((px1 + px2) // 2, py1 + 162), "Mua lẻ 1 cây chỉ 17.000₫  •  Kho VN giao 24h", font=_font("segoeuib.ttf", 15), fill=(95, 76, 132, 255), anchor="mm")

    m1.convert("RGB").save(main_dir / "main_01_v3_magazine_cover.png")

    # === MAIN 02: Dual-Head Micro-Guard Anatomy ===
    m2 = Image.open(raw_dir / "raw_02_macro_anatomy.png").convert("RGBA")
    _draw_top_soft_vignette(m2, h_px=220, tint=(247, 242, 255))
    _draw_text_with_halo(m2, (500, 62), "THIẾT KẾ 2 ĐẦU LƯỠI THÔNG MINH", font=_font("timesbd.ttf", 44), fill=PLUM_DARK, halo_w=5, anchor="mm")
    _draw_shadow_rounded_rect(m2, (215, 100, 785, 140), radius=20, fill=LAV_PILL, shadow_alpha=35, shadow_blur=8)
    d2 = ImageDraw.Draw(m2)
    d2.text((500, 120), "LƯỠI THÉP KHÔNG GỈ CÓ RĂNG LƯỚI BẢO VỆ CHỐNG XƯỚC", font=_font("segoeuib.ttf", 18), fill=WHITE, anchor="mm")

    callouts_m2 = [
        ((32, 182, 442, 294), "1. ĐẦU LỚN BẢN RỘNG", "Gạt nhanh lông tơ trán, má & định", "khung chân mày gọn chỉ trong 1 phút."),
        ((558, 182, 968, 294), "2. ĐẦU NHỎ SIÊU CHÍNH XÁC", "Tỉa sắc nét đuôi mày, kẽ mày & góc", "hẹp quanh mũi, vành tai không lo lẹm."),
        ((32, 704, 474, 816), "3. RĂNG LƯỚI MICRO-GUARD", "Lưới thép mịn bảo vệ da nhạy cảm,", "người mới tự tỉa tại nhà vẫn êm ru."),
        ((516, 704, 968, 816), "4. THÂN NHÁM + 2 NẮP ĐẬY", "Màu tím pastel nhám chống trơn tay,", "mỗi đầu đều có nắp sạch sẽ vệ sinh."),
    ]
    for box, t, l1, l2 in callouts_m2:
        _draw_shadow_rounded_rect(m2, box, radius=18, fill=(255, 255, 255, 238), outline=(176, 148, 228, 230), outline_w=2, shadow_alpha=40, shadow_blur=10)
        dd = ImageDraw.Draw(m2)
        dd.text((box[0] + 18, box[1] + 15), t, font=_font("segoeuib.ttf", 20), fill=PLUM_DARK)
        dd.text((box[0] + 18, box[1] + 47), l1, font=_font("segoeui.ttf", 17), fill=INK_DARK)
        dd.text((box[0] + 18, box[1] + 72), l2, font=_font("segoeui.ttf", 17), fill=INK_DARK)
    m2.convert("RGB").save(main_dir / "main_02_v3_dual_head_macro.png")

    # === MAIN 03: Before / After Safety & Smooth Makeup Proof ===
    m3 = Image.open(raw_dir / "raw_03_before_after.png").convert("RGBA")
    _draw_top_soft_vignette(m3, h_px=215, tint=(247, 242, 255))
    _draw_text_with_halo(m3, (500, 60), "BÍ QUYẾT NỀN MỊN & CHÂN MÀY NÉT CĂNG", font=_font("timesbd.ttf", 40), fill=PLUM_DARK, halo_w=5, anchor="mm")
    _draw_shadow_rounded_rect(m3, (230, 98, 770, 136), radius=19, fill=LAV_PILL, shadow_alpha=35, shadow_blur=8)
    d3 = ImageDraw.Draw(m3)
    d3.text((500, 117), "DỌN SẠCH LÔNG TƠ  •  ĐÁNH PHẤN TIỆP DA KHÔNG MỐC CAKEY", font=_font("segoeuib.ttf", 17), fill=WHITE, anchor="mm")

    _draw_shadow_rounded_rect(m3, (34, 166, 304, 224), radius=16, fill=(78, 72, 96, 228), outline=WHITE, outline_w=2)
    _draw_shadow_rounded_rect(m3, (696, 166, 966, 224), radius=16, fill=(112, 68, 186, 240), outline=WHITE, outline_w=2)
    d3 = ImageDraw.Draw(m3)
    d3.text((169, 195), "TRƯỚC KHI TỈA", font=_font("segoeuib.ttf", 22), fill=WHITE, anchor="mm")
    d3.text((831, 195), "SAU 1 PHÚT TỈA", font=_font("segoeuib.ttf", 22), fill=WHITE, anchor="mm")
    _draw_4pt_star(m3, 938, 195, r=10, fill=GOLD_ACCENT)

    _draw_shadow_rounded_rect(m3, (34, 718, 474, 816), radius=18, fill=(255, 255, 255, 236), outline=(190, 184, 205, 220), outline_w=2)
    _draw_shadow_rounded_rect(m3, (526, 718, 966, 816), radius=18, fill=(255, 255, 255, 244), outline=(146, 108, 212, 240), outline_w=3)
    _draw_tiny_check(m3, 550, 746)
    _draw_tiny_check(m3, 550, 780)
    d3 = ImageDraw.Draw(m3)
    d3.text((54, 734), "• Lông mày mọc thừa kém gọn gàng", font=_font("segoeui.ttf", 19), fill=(92, 86, 108, 255))
    d3.text((54, 768), "• Lông tơ làm kem nền dễ mốc, loang", font=_font("segoeui.ttf", 19), fill=(92, 86, 108, 255))
    d3.text((570, 734), "Khung mày sắc nét, gương mặt sáng hẳn", font=_font("segoeuib.ttf", 19), fill=PLUM_DARK)
    d3.text((570, 768), "Da mịn êm nhờ răng lưới chống xước", font=_font("segoeuib.ttf", 19), fill=PLUM_DARK)
    m3.convert("RGB").save(main_dir / "main_03_v3_before_after_safe.png")

    # === MAIN 04: Unisex 4-Scene Multi-Purpose Collage ===
    m4 = Image.open(raw_dir / "raw_04_unisex_4scenes.png").convert("RGBA")
    _draw_top_soft_vignette(m4, h_px=205, tint=(247, 242, 255))
    _draw_text_with_halo(m4, (500, 58), "1 CÂY ĐA NĂNG • NAM NỮ ĐỀU DÙNG TỐT", font=_font("timesbd.ttf", 41), fill=PLUM_DARK, halo_w=5, anchor="mm")
    _draw_shadow_rounded_rect(m4, (215, 96, 785, 134), radius=19, fill=LAV_PILL, shadow_alpha=35, shadow_blur=8)
    d4 = ImageDraw.Draw(m4)
    d4.text((500, 115), "TỈA MÀY  •  CẠO LÔNG TƠ  •  TỈA RÂU TÓC MAI  •  MANG DU LỊCH", font=_font("segoeuib.ttf", 17), fill=WHITE, anchor="mm")

    tags_m4 = [
        ((38, 456, 360, 504), "1. Tỉa khung chân mày sắc nét"),
        ((530, 456, 890, 504), "2. Cạo lông tơ mặt trước trang điểm"),
        ((38, 780, 396, 828), "3. Nam tỉa ria mép, râu cằm gọn gàng"),
        ((530, 780, 886, 828), "4. Có nắp đậy gọn nhẹ bỏ túi xách"),
    ]
    for box, txt in tags_m4:
        _draw_shadow_rounded_rect(m4, box, radius=14, fill=(255, 255, 255, 238), outline=(156, 122, 218, 225), outline_w=2, shadow_alpha=35, shadow_blur=6)
        dd = ImageDraw.Draw(m4)
        dd.text(((box[0] + box[2]) // 2, (box[1] + box[3]) // 2), txt, font=_font("segoeuib.ttf", 18), fill=PLUM_DARK, anchor="mm")
    m4.convert("RGB").save(main_dir / "main_04_v3_unisex_4scenes.png")

    # === MAIN 05: Combo Value + Bình Dương Warehouse Trust ===
    m5 = Image.open(raw_dir / "raw_05_combo_value.png").convert("RGBA")
    _draw_top_soft_vignette(m5, h_px=220, tint=(247, 242, 255))
    _draw_text_with_halo(m5, (500, 58), "MUA COMBO 2 CÂY TIẾT KIỆM HƠN", font=_font("timesbd.ttf", 44), fill=PLUM_DARK, halo_w=5, anchor="mm")
    _draw_shadow_rounded_rect(m5, (190, 98, 810, 138), radius=20, fill=LAV_PILL, shadow_alpha=35, shadow_blur=8)
    d5 = ImageDraw.Draw(m5)
    d5.text((500, 118), "SẴN HÀNG KHO BÌNH DƯƠNG  •  GIAO NHANH 24H  •  ĐỔI TRẢ MIỄN PHÍ", font=_font("segoeuib.ttf", 17), fill=WHITE, anchor="mm")

    # Left vs Right price cards (strictly above y=812!)
    _draw_shadow_rounded_rect(m5, (38, 636, 466, 804), radius=20, fill=(255, 255, 255, 238), outline=(182, 162, 222, 230), outline_w=2)
    _draw_shadow_rounded_rect(m5, (514, 616, 962, 804), radius=22, fill=(255, 255, 255, 248), outline=(126, 76, 206, 250), outline_w=4, shadow_alpha=70, shadow_blur=14)
    _draw_shadow_rounded_rect(m5, (618, 594, 858, 634), radius=16, fill=(236, 72, 120, 255), shadow_alpha=30, shadow_blur=6)
    d5 = ImageDraw.Draw(m5)
    d5.text((252, 666), "PHÂN LOẠI 1 CÂY", font=_font("segoeuib.ttf", 22), fill=PLUM_MED, anchor="mm")
    d5.text((252, 720), "17.000₫", font=_font("timesbd.ttf", 46), fill=INK_DARK, anchor="mm")
    d5.text((252, 770), "Gồm 1 dao 2 đầu + 2 nắp đậy", font=_font("segoeui.ttf", 18), fill=(110, 100, 132, 255), anchor="mm")

    d5.text((738, 614), "BÁN CHẠY NHẤT", font=_font("segoeuib.ttf", 18), fill=WHITE, anchor="mm")
    _draw_4pt_star(m5, 646, 614, r=9, fill=GOLD_ACCENT)
    _draw_4pt_star(m5, 830, 614, r=9, fill=GOLD_ACCENT)
    d5 = ImageDraw.Draw(m5)
    d5.text((738, 666), "COMBO 2 CÂY GIA ĐÌNH", font=_font("segoeuib.ttf", 23), fill=PLUM_DARK, anchor="mm")
    d5.text((738, 722), "32.000₫", font=_font("timesbd.ttf", 52), fill=(98, 42, 168, 255), anchor="mm")
    d5.text((738, 774), "Chỉ 16.000₫/cây • Gồm 2 dao + 4 nắp", font=_font("segoeuib.ttf", 18), fill=(214, 52, 102, 255), anchor="mm")
    m5.convert("RGB").save(main_dir / "main_05_v3_combo_trust_vn.png")

    # ── STEP 3: Compose 4 Vertical Visual Detail-Page Infographics (1000x1200) ──
    # DETAIL 01: Editorial Opening Story
    dt1 = Image.open(raw_dir / "raw_detail_01_story.png").convert("RGBA")
    _draw_top_soft_vignette(dt1, h_px=310, tint=(245, 238, 255))
    _draw_text_with_halo(dt1, (500, 82), "DAO TỈA LÔNG MÀY 2 ĐẦU", font=_font("timesbd.ttf", 54), fill=PLUM_DARK, halo_w=5, anchor="mm")
    _draw_text_with_halo(dt1, (500, 146), "Bí Quyết Chân Mày Gọn Đẹp & Nền Mịn Không Mốc", font=_font("segoeuib.ttf", 28), fill=PLUM_MED, halo_w=4, anchor="mm")
    _draw_shadow_rounded_rect(dt1, (64, 960, 936, 1146), radius=24, fill=(255, 255, 255, 240), outline=(168, 136, 224, 235), outline_w=3)
    _draw_tiny_check(dt1, 108, 1057)
    _draw_tiny_check(dt1, 108, 1099)
    dd1 = ImageDraw.Draw(dt1)
    dd1.text((500, 1002), "TẠI SAO NÊN CHỌN DAO 2 ĐẦU LƯỚI BẢO VỆ?", font=_font("segoeuib.ttf", 24), fill=PLUM_DARK, anchor="mm")
    dd1.text((130, 1044), "2 đầu lưỡi lớn & nhỏ tích hợp — tỉa nhanh cả mặt lẫn góc hẹp đuôi mày", font=_font("segoeui.ttf", 21), fill=INK_DARK)
    dd1.text((130, 1086), "Răng lưới micro-guard chống trầy xước — an toàn tuyệt đối cho người mới", font=_font("segoeui.ttf", 21), fill=INK_DARK)
    dt1.convert("RGB").save(detail_dir / "detail_01_v3_hero_story.png")

    # DETAIL 02: Macro Craft & Dual-Head Breakdown (vertical 1000x1200 layout reusing macro & zoom plates)
    dt2 = Image.new("RGBA", (1000, 1200), (247, 242, 255, 255))
    macro_crop = ImageOps.fit(Image.open(raw_dir / "raw_02_macro_anatomy.png").convert("RGBA"), (900, 560), method=Image.Resampling.LANCZOS)
    _draw_text_with_halo(dt2, (500, 68), "CẬN CẢNH THIẾT KẾ AN TOÀN TỪNG MILIMÉT", font=_font("timesbd.ttf", 40), fill=PLUM_DARK, halo_w=4, anchor="mm")
    _draw_shadow_rounded_rect(dt2, (46, 118, 954, 686), radius=26, fill=WHITE, outline=(190, 166, 234, 240), outline_w=3)
    mask_r = Image.new("L", (900, 560), 0)
    ImageDraw.Draw(mask_r).rounded_rectangle([0, 0, 900, 560], radius=22, fill=255)
    dt2.paste(macro_crop, (50, 122), mask_r)
    _paste_circular_zoom(dt2, raw_dir / "raw_zoom_wide.png", center=(160, 845), diameter=170)
    _paste_circular_zoom(dt2, raw_dir / "raw_zoom_mini.png", center=(160, 1055), diameter=170)
    _draw_shadow_rounded_rect(dt2, (272, 768, 950, 922), radius=22, fill=WHITE, outline=(182, 154, 232, 225), outline_w=2)
    _draw_shadow_rounded_rect(dt2, (272, 978, 950, 1132), radius=22, fill=WHITE, outline=(182, 154, 232, 225), outline_w=2)
    dd2 = ImageDraw.Draw(dt2)
    dd2.text((302, 792), "ĐẦU DAO LỚN — CẠO NHANH & MỊN DA", font=_font("segoeuib.ttf", 25), fill=PLUM_DARK)
    dd2.text((302, 834), "Dễ dàng dọn sạch lông tơ vùng trán, má và định hình", font=_font("segoeui.ttf", 21), fill=INK_DARK)
    dd2.text((302, 868), "khung chân mày nhanh chóng, giúp lớp nền ăn mịn tiệp da.", font=_font("segoeui.ttf", 21), fill=INK_DARK)
    dd2.text((302, 1002), "ĐẦU DAO NHỎ — TINH CHỈNH TỪNG GÓC HẸP", font=_font("segoeuib.ttf", 25), fill=PLUM_DARK)
    dd2.text((302, 1044), "Lưỡi gọn siêu linh hoạt, xử lý chuẩn xác đuôi mày, kẽ mày,", font=_font("segoeui.ttf", 21), fill=INK_DARK)
    dd2.text((302, 1078), "ria mép và lông quanh mũi tai mà không lo lẹm mày.", font=_font("segoeui.ttf", 21), fill=INK_DARK)
    dt2.convert("RGB").save(detail_dir / "detail_02_v3_macro_craft.png")

    # DETAIL 03: 3-Step Visual Usage Guide
    dt3 = Image.open(raw_dir / "raw_detail_02_steps.png").convert("RGBA")
    _draw_top_soft_vignette(dt3, h_px=240, tint=(246, 240, 255))
    _draw_text_with_halo(dt3, (500, 74), "HƯỚNG DẪN SỬ DỤNG 3 BƯỚC ÊM ÁI", font=_font("timesbd.ttf", 44), fill=PLUM_DARK, halo_w=5, anchor="mm")
    _draw_shadow_rounded_rect(dt3, (235, 116, 765, 156), radius=20, fill=LAV_PILL)
    dd3 = ImageDraw.Draw(dt3)
    dd3.text((500, 136), "NGƯỜI MỚI TẬP TỈA TẠI NHÀ LÀM CHUẨN NGAY LẦN ĐẦU", font=_font("segoeuib.ttf", 17), fill=WHITE, anchor="mm")
    step_labels = [
        (308, "BƯỚC 1", "Mở nắp trong suốt, làm sạch & lau khô vùng da cần tỉa"),
        (722, "BƯỚC 2", "Nghiêng lưỡi dao 45°, lướt nhẹ nhàng theo chiều mọc lông"),
        (1096, "BƯỚC 3", "Lau sạch lưỡi dao bằng khăn khô & đậy nắp bảo quản vệ sinh"),
    ]
    for sy, st, sd in step_labels:
        _draw_shadow_rounded_rect(dt3, (56, sy, 944, sy + 64), radius=18, fill=(255, 255, 255, 244), outline=(162, 128, 224, 235), outline_w=2)
        _draw_shadow_rounded_rect(dt3, (68, sy + 10, 198, sy + 54), radius=14, fill=PLUM_DARK, shadow_alpha=0, shadow_blur=1)
        dd3 = ImageDraw.Draw(dt3)
        dd3.text((133, sy + 32), st, font=_font("segoeuib.ttf", 20), fill=WHITE, anchor="mm")
        dd3.text((220, sy + 32), sd, font=_font("segoeuib.ttf", 20), fill=INK_DARK, anchor="lm")
    dt3.convert("RGB").save(detail_dir / "detail_03_v3_3steps_guide.png")

    # DETAIL 04: Specs + Combo + Bình Dương Warehouse Trust Guarantee
    dt4 = Image.new("RGBA", (1000, 1200), (247, 242, 255, 255))
    _draw_text_with_halo(dt4, (500, 74), "THÔNG SỐ & CAM KẾT TỪ SHOP", font=_font("timesbd.ttf", 46), fill=PLUM_DARK, halo_w=4, anchor="mm")
    _draw_shadow_rounded_rect(dt4, (54, 136, 946, 560), radius=24, fill=WHITE, outline=(186, 160, 234, 235), outline_w=2)
    dd4 = ImageDraw.Draw(dt4)
    specs = [
        ("Tên sản phẩm", "Dao tỉa lông mày & cạo lông mặt 2 đầu lưới bảo vệ"),
        ("Chất liệu", "Lưỡi thép không gỉ răng lưới bảo vệ + thân nhựa nhám pastel"),
        ("Màu sắc", "Tím pastel nhám sang trọng (kèm nắp đậy trong suốt 2 đầu)"),
        ("Phân loại", "1 Cây (17.000₫)  •  Combo 2 Cây (32.000₫ - Tiết kiệm hơn)"),
        ("Đối tượng", "Phù hợp cho cả nữ (tỉa mày, lông tơ) & nam (tỉa râu, tóc mai)"),
    ]
    ry = 166
    for idx, (k, v) in enumerate(specs):
        if idx % 2 == 1:
            dd4.rounded_rectangle([74, ry - 8, 926, ry + 56], radius=12, fill=(249, 246, 255, 255))
        dd4.text((98, ry + 10), k, font=_font("segoeuib.ttf", 22), fill=PLUM_DARK)
        dd4.text((310, ry + 10), v, font=_font("segoeui.ttf", 21), fill=INK_DARK)
        ry += 74

    # Product flatlay thumbnail strip
    p5_crop = ImageOps.fit(Image.open(raw_dir / "raw_05_combo_value.png").convert("RGBA"), (892, 300), method=Image.Resampling.LANCZOS)
    mask_p = Image.new("L", (892, 300), 0)
    ImageDraw.Draw(mask_p).rounded_rectangle([0, 0, 892, 300], radius=22, fill=255)
    dt4.paste(p5_crop, (54, 594), mask_p)

    # Trust guarantee card (vector shield + vector checkmarks, ZERO tofu boxes!)
    _draw_shadow_rounded_rect(dt4, (54, 926, 946, 1144), radius=24, fill=(98, 58, 166, 255), outline=WHITE, outline_w=3)
    _draw_4pt_star(dt4, 242, 968, r=12, fill=GOLD_ACCENT)
    _draw_4pt_star(dt4, 758, 968, r=12, fill=GOLD_ACCENT)
    _draw_tiny_check(dt4, 106, 1025, color=(98, 58, 166, 255), bg=GOLD_ACCENT)
    _draw_tiny_check(dt4, 106, 1065, color=(98, 58, 166, 255), bg=GOLD_ACCENT)
    _draw_tiny_check(dt4, 106, 1105, color=(98, 58, 166, 255), bg=GOLD_ACCENT)
    dd4 = ImageDraw.Draw(dt4)
    dd4.text((500, 968), "CAM KẾT CỦA KIM CÁT TÂM ĐIỆN", font=_font("segoeuib.ttf", 27), fill=GOLD_ACCENT, anchor="mm")
    dd4.text((128, 1012), "Hàng sẵn tại kho Bình Dương — đóng gói & bàn giao vận chuyển trong 24h", font=_font("segoeui.ttf", 21), fill=WHITE)
    dd4.text((128, 1052), "Kiểm tra kỹ sản phẩm đủ 2 đầu lưỡi & nắp đậy nguyên vẹn trước khi gửi", font=_font("segoeui.ttf", 21), fill=WHITE)
    dd4.text((128, 1092), "Hỗ trợ đổi trả / hoàn tiền nhanh chóng nếu lỗi sản xuất hoặc giao thiếu", font=_font("segoeui.ttf", 21), fill=WHITE)
    dt4.convert("RGB").save(detail_dir / "detail_04_v3_specs_warehouse.png")

    result = {
        "sku_id": "eyebrow_razor_fulltest",
        "v3_main_images": [str(p) for p in sorted(main_dir.glob("*.png"))],
        "v3_detail_images": [str(p) for p in sorted(detail_dir.glob("*.png"))],
    }
    (out_root / "v3_manifest.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== V3 EYEBROW RAZOR KIT COMPLETE: {len(result['v3_main_images'])} main + {len(result['v3_detail_images'])} detail images ===", flush=True)
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sku", default="eyebrow_razor_fulltest")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    if args.sku == "eyebrow_razor_fulltest":
        build_eyebrow_v3_kit(force_regen=args.force)
    else:
        raise ValueError(f"Unsupported V3 SKU yet: {args.sku}")
