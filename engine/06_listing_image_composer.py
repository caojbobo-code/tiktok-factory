#!/usr/bin/env python3
"""
Compose crisp 1000x1000 TikTok Shop Vietnam product main images from clean studio plates
+ listing.json Vietnamese Unicode overlays (LISTING_TEMPLATE_V1.md compliant).
Also synthesizes clean derivative detail/bundle/trust cards from existing studio plates
when cloud image-gen quota is partially capped, ensuring every SKU has a complete 5/5 gallery.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

SIZE = 1000
FONT_CANDIDATES = [
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\tahomabd.ttf",
]
REG_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\arial.ttf",
]


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    for p in (FONT_CANDIDATES if bold else REG_FONT_CANDIDATES):
        if Path(p).exists():
            return ImageFont.truetype(p, size=size)
    return ImageFont.load_default()


def _fit_font(draw: ImageDraw.ImageDraw, text: str, max_w: int, start_size: int, min_size: int = 16, bold: bool = True) -> ImageFont.FreeTypeFont:
    sz = start_size
    while sz >= min_size:
        f = _load_font(sz, bold=bold)
        bbox = draw.textbbox((0, 0), text, font=f)
        if (bbox[2] - bbox[0]) <= max_w:
            return f
        sz -= 2
    return _load_font(min_size, bold=bold)


def _draw_check_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int = 14) -> None:
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(16, 185, 129, 255))
    pts = [
        (cx - r * 0.45, cy + r * 0.02),
        (cx - r * 0.12, cy + r * 0.38),
        (cx + r * 0.48, cy - r * 0.36),
    ]
    draw.line(pts, fill=(255, 255, 255, 255), width=max(3, r // 4), joint="curve")


def _draw_pill(
    overlay: Image.Image,
    x: int,
    y: int,
    text: str,
    bg_rgba: tuple[int, int, int, int],
    fg_rgba: tuple[int, int, int, int] = (255, 255, 255, 255),
    border_rgba: tuple[int, int, int, int] | None = None,
    max_w: int = 860,
    font_size: int = 38,
    pad_x: int = 28,
    pad_y: int = 16,
    align: str = "left",
    radius: int = 22,
    accent_bar_rgba: tuple[int, int, int, int] | None = None,
) -> tuple[int, int, int, int]:
    draw = ImageDraw.Draw(overlay)
    font = _fit_font(draw, text, max_w - pad_x * 2 - (14 if accent_bar_rgba else 0), font_size)
    tb = draw.textbbox((0, 0), text, font=font)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    extra_l = 16 if accent_bar_rgba else 0
    pw = tw + pad_x * 2 + extra_l
    ph = th + pad_y * 2 + 4

    if align == "center":
        x0 = int(x - pw / 2)
    elif align == "right":
        x0 = int(x - pw)
    else:
        x0 = int(x)
    y0 = int(y)
    x1, y1 = x0 + pw, y0 + ph

    draw.rounded_rectangle([x0 + 3, y0 + 5, x1 + 3, y1 + 5], radius=radius, fill=(0, 0, 0, 85))
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=bg_rgba, outline=border_rgba, width=2 if border_rgba else 0)
    if accent_bar_rgba:
        draw.rounded_rectangle([x0 + 12, y0 + 12, x0 + 20, y1 - 12], radius=4, fill=accent_bar_rgba)
    tx = x0 + pad_x + extra_l - tb[0]
    ty = y0 + (ph - th) // 2 - tb[1]
    draw.text((tx, ty), text, font=font, fill=fg_rgba)
    return (x0, y0, x1, y1)


def _draw_trust_band(ov: Image.Image, parts: list[str]) -> None:
    draw = ImageDraw.Draw(ov)
    band_y = 856
    draw.rectangle([0, band_y, SIZE, SIZE], fill=(15, 23, 42, 236))
    draw.line([(0, band_y), (SIZE, band_y)], fill=(250, 204, 21, 235), width=4)
    items = parts[:3] if parts else ["GIAO NHANH 24H", "ĐÓNG GÓI KỸ", "ĐỔI TRẢ DỄ DÀNG"]
    col_w = SIZE // len(items)
    cy = band_y + (SIZE - band_y) // 2
    for i, it in enumerate(items):
        font = _fit_font(draw, it, col_w - 64, 26, min_size=16)
        tb = draw.textbbox((0, 0), it, font=font)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        icon_r = 13
        gap = 10
        tot_w = icon_r * 2 + gap + tw
        start_x = i * col_w + (col_w - tot_w) // 2
        _draw_check_icon(draw, start_x + icon_r, cy, r=icon_r)
        draw.text((start_x + icon_r * 2 + gap - tb[0], cy - th // 2 - tb[1]), it, font=font, fill=(255, 255, 255, 255))
        if i > 0:
            draw.line([(i * col_w, band_y + 28), (i * col_w, SIZE - 28)], fill=(255, 255, 255, 65), width=2)
    _draw_pill(
        ov, SIZE - 28, 28, "SHOP KIM CÁT TÂM ĐIỆN",
        bg_rgba=(15, 23, 42, 195),
        fg_rgba=(253, 224, 71, 255),
        border_rgba=(253, 224, 71, 130),
        max_w=400, font_size=22, pad_x=16, pad_y=9, align="right", radius=14,
    )


def compose_plate(
    base_img: Image.Image,
    dst_img: Path,
    kind: str,
    overlay_vi: str,
    min_promo_vnd: int | None = None,
) -> None:
    base = ImageOps.fit(base_img.convert("RGBA"), (SIZE, SIZE), method=Image.Resampling.LANCZOS)
    ov = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)
    parts = [p.strip() for p in (overlay_vi or "").split("|") if p.strip()]

    if kind == "main_01_hook":
        if parts:
            _draw_pill(
                ov, 36, 36, parts[0],
                bg_rgba=(18, 24, 38, 222),
                fg_rgba=(255, 255, 255, 255),
                border_rgba=(255, 255, 255, 55),
                accent_bar_rgba=(250, 204, 21, 255),
                max_w=680, font_size=40, pad_x=26, pad_y=16, align="left", radius=20,
            )
        if len(parts) >= 2:
            _draw_pill(
                ov, SIZE - 36, SIZE - 116, parts[1],
                bg_rgba=(225, 29, 72, 238),
                fg_rgba=(255, 255, 255, 255),
                border_rgba=(255, 255, 255, 110),
                max_w=460, font_size=38, pad_x=28, pad_y=16, align="right", radius=24,
            )
        if min_promo_vnd:
            price_txt = f"TỪ {min_promo_vnd:,}₫".replace(",", ".")
            _draw_pill(
                ov, 36, SIZE - 96, price_txt,
                bg_rgba=(245, 158, 11, 242),
                fg_rgba=(17, 24, 39, 255),
                border_rgba=(255, 255, 255, 140),
                max_w=360, font_size=32, pad_x=22, pad_y=12, align="left", radius=18,
            )

    elif kind == "main_02_compare":
        draw.line([(SIZE // 2, 0), (SIZE // 2, SIZE)], fill=(255, 255, 255, 210), width=4)
        if parts:
            _draw_pill(
                ov, 250, 34, parts[0],
                bg_rgba=(51, 65, 85, 232),
                fg_rgba=(241, 245, 249, 255),
                border_rgba=(255, 255, 255, 70),
                max_w=460, font_size=30, pad_x=20, pad_y=14, align="center", radius=18,
            )
        if len(parts) >= 2:
            _draw_pill(
                ov, 750, 34, parts[1],
                bg_rgba=(5, 150, 105, 240),
                fg_rgba=(255, 255, 255, 255),
                border_rgba=(255, 255, 255, 110),
                max_w=460, font_size=30, pad_x=20, pad_y=14, align="center", radius=18,
            )

    elif kind == "main_03_bundle":
        badge = parts[3] if len(parts) >= 4 else "COMBO TIẾT KIỆM"
        _draw_pill(
            ov, SIZE // 2, 28, badge,
            bg_rgba=(225, 29, 72, 240),
            fg_rgba=(255, 255, 255, 255),
            border_rgba=(254, 240, 138, 220),
            max_w=640, font_size=36, pad_x=34, pad_y=14, align="center", radius=24,
        )
        col_xs = [175, 500, 825]
        for idx in range(min(3, len(parts))):
            is_mid = (idx == 1)
            _draw_pill(
                ov, col_xs[idx], SIZE - 102, parts[idx],
                bg_rgba=(234, 88, 12, 242) if is_mid else (15, 23, 42, 226),
                fg_rgba=(255, 255, 255, 255),
                border_rgba=(253, 224, 71, 240) if is_mid else (255, 255, 255, 80),
                max_w=308, font_size=26, pad_x=16, pad_y=14, align="center", radius=16,
            )

    elif kind == "main_04_detail":
        if parts:
            _draw_pill(
                ov, 36, 36, parts[0],
                bg_rgba=(15, 23, 42, 228),
                fg_rgba=(255, 255, 255, 255),
                border_rgba=(56, 189, 248, 200),
                accent_bar_rgba=(56, 189, 248, 255),
                max_w=540, font_size=36, pad_x=24, pad_y=15, align="left", radius=18,
            )
        if len(parts) >= 2:
            _draw_pill(
                ov, SIZE - 36, SIZE - 106, parts[1],
                bg_rgba=(15, 23, 42, 228),
                fg_rgba=(255, 255, 255, 255),
                border_rgba=(52, 211, 153, 210),
                accent_bar_rgba=(52, 211, 153, 255),
                max_w=560, font_size=36, pad_x=24, pad_y=15, align="right", radius=18,
            )

    elif kind == "main_05_trust":
        _draw_trust_band(ov, parts)

    out = Image.alpha_composite(base, ov).convert("RGB")
    dst_img.parent.mkdir(parents=True, exist_ok=True)
    out.save(dst_img, format="PNG", optimize=True)


def _make_sponge_hook_plate(bundle_src: Path) -> Image.Image:
    """Create a crisp studio hero plate for oval_face_sponge from the center 2-sponge bundle card."""
    im = ImageOps.fit(Image.open(bundle_src).convert("RGB"), (SIZE, SIZE), Image.Resampling.LANCZOS)
    # Center card sits cleanly around x=365..635, y=408..592
    crop = im.crop((368, 412, 632, 588))
    canvas = Image.new("RGB", (SIZE, SIZE), (233, 230, 240))
    # Subtle soft radial/vertical Morandi gradient
    cdraw = ImageDraw.Draw(canvas)
    for y in range(SIZE):
        t = y / SIZE
        r = int(238 - t * 18)
        g = int(235 - t * 16)
        b = int(244 - t * 12)
        cdraw.line([(0, y), (SIZE, y)], fill=(r, g, b))
    # Crisp rounded white studio card in center
    card_w, card_h = 840, 560
    card = crop.resize((card_w, card_h), Image.Resampling.LANCZOS)
    mask = Image.new("L", (card_w, card_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, card_w, card_h], radius=44, fill=255)
    # Soft drop shadow
    sh = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([88, 228, 88 + card_w, 228 + card_h], radius=44, fill=(30, 41, 59, 55))
    sh = sh.filter(ImageFilter.GaussianBlur(18))
    out = Image.alpha_composite(canvas.convert("RGBA"), sh)
    out.paste(card.convert("RGBA"), (80, 220), mask)
    return out.convert("RGB")


def _make_detail_loupe_plate(hero_src: Path, zoom_box: tuple[float, float, float, float]) -> Image.Image:
    """Create a genuine macro-detail plate with a crisp circular magnifying loupe from the real studio hero."""
    im = ImageOps.fit(Image.open(hero_src).convert("RGBA"), (SIZE, SIZE), Image.Resampling.LANCZOS)
    # Slight tasteful 1.15x zoom on base
    pad = 75
    base = im.crop((pad, pad, SIZE - pad, SIZE - pad)).resize((SIZE, SIZE), Image.Resampling.LANCZOS)
    # Extract macro loupe area from hero
    x0, y0, x1, y1 = [int(v * SIZE) for v in zoom_box]
    loupe_d = 350
    crop = im.crop((x0, y0, x1, y1)).resize((loupe_d, loupe_d), Image.Resampling.LANCZOS)
    mask = Image.new("L", (loupe_d, loupe_d), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, loupe_d, loupe_d], fill=255)

    lx, ly = 605, 115
    sh = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([lx + 4, ly + 8, lx + loupe_d + 4, ly + loupe_d + 8], fill=(0, 0, 0, 95))
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    out = Image.alpha_composite(base, sh)
    out.paste(crop, (lx, ly), mask)
    d = ImageDraw.Draw(out)
    d.ellipse([lx, ly, lx + loupe_d, ly + loupe_d], outline=(255, 255, 255, 245), width=8)
    d.ellipse([lx + 4, ly + 4, lx + loupe_d - 4, ly + loupe_d - 4], outline=(56, 189, 248, 220), width=3)
    return out.convert("RGB")


def _make_trust_showcase_plate(hero_src: Path, listing: dict) -> Image.Image:
    """Create a clean Vietnam Local Warehouse 24H trust card showcasing the real studio hero product."""
    im = ImageOps.fit(Image.open(hero_src).convert("RGB"), (SIZE, SIZE), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (SIZE, SIZE), (242, 244, 248))
    cdraw = ImageDraw.Draw(canvas)
    for y in range(SIZE):
        t = y / SIZE
        cdraw.line([(0, y), (SIZE, y)], fill=(int(244 - t * 14), int(246 - t * 12), int(250 - t * 8)))
    # Top hero product framed cleanly in upper-middle card
    card_w, card_h = 880, 620
    crop = ImageOps.fit(im, (card_w, card_h), Image.Resampling.LANCZOS)
    mask = Image.new("L", (card_w, card_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, card_w, card_h], radius=34, fill=255)
    sh = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([64, 108, 64 + card_w, 108 + card_h], radius=34, fill=(15, 23, 42, 55))
    sh = sh.filter(ImageFilter.GaussianBlur(16))
    out = Image.alpha_composite(canvas.convert("RGBA"), sh)
    out.paste(crop.convert("RGBA"), (60, 100), mask)

    # Clean warehouse dispatch badge strip above bottom band
    _draw_pill(
        out, SIZE // 2, 748, "KHO SẴN VIỆT NAM · KIỂM HÀNG TRƯỚC KHI GỬI",
        bg_rgba=(255, 255, 255, 242),
        fg_rgba=(15, 23, 42, 255),
        border_rgba=(148, 163, 184, 160),
        max_w=880, font_size=28, pad_x=28, pad_y=13, align="center", radius=20,
    )
    return out.convert("RGB")


def _make_bundle_infographic_card(hero_src: Path, dst_img: Path, listing: dict) -> None:
    """Create a sleek 3-tier combo pricing card directly from listing.json skus + real studio hero."""
    im = ImageOps.fit(Image.open(hero_src).convert("RGB"), (SIZE, SIZE), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (SIZE, SIZE), (241, 243, 248, 255))
    cdraw = ImageDraw.Draw(canvas)
    for y in range(SIZE):
        t = y / SIZE
        cdraw.line([(0, y), (SIZE, y)], fill=(int(243 - t * 14), int(245 - t * 14), int(250 - t * 10), 255))

    _draw_pill(
        canvas, SIZE // 2, 32, "COMBO TIẾT KIỆM · CHỌN PHÂN LOẠI",
        bg_rgba=(225, 29, 72, 242),
        fg_rgba=(255, 255, 255, 255),
        border_rgba=(254, 240, 138, 220),
        max_w=820, font_size=34, pad_x=34, pad_y=14, align="center", radius=24,
    )

    # Real product photo banner in top half
    pw, ph = 880, 420
    prod = ImageOps.fit(im, (pw, ph), Image.Resampling.LANCZOS)
    mask = Image.new("L", (pw, ph), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, pw, ph], radius=30, fill=255)
    canvas.paste(prod.convert("RGBA"), (60, 122), mask)

    # Bottom 3 pricing tier cards from listing.json
    skus = listing.get("skus") or []
    # Deduplicate to 3 price tiers (entry, recommended mid combo, bulk combo)
    tiers = []
    seen_p = set()
    for s in skus:
        p = int(s.get("promo_price_vnd", 0))
        if p not in seen_p:
            seen_p.add(p)
            tiers.append(s)
    tiers = tiers[:3]
    card_w, card_h = 278, 340
    gap = 23
    start_x = (SIZE - (card_w * len(tiers) + gap * (len(tiers) - 1))) // 2
    cy0 = 580

    for idx, s in enumerate(tiers):
        x0 = start_x + idx * (card_w + gap)
        is_mid = (idx == 1)
        bg = (255, 251, 235, 255) if is_mid else (255, 255, 255, 255)
        bd = (234, 88, 12, 255) if is_mid else (203, 213, 225, 255)
        cdraw.rounded_rectangle([x0 + 3, cy0 + 6, x0 + card_w + 3, cy0 + card_h + 6], radius=24, fill=(15, 23, 42, 42))
        cdraw.rounded_rectangle([x0, cy0, x0 + card_w, cy0 + card_h], radius=24, fill=bg, outline=bd, width=5 if is_mid else 2)

        tag = "BÁN CHẠY NHẤT" if is_mid else ("DÙNG THỬ" if idx == 0 else "SIÊU TIẾT KIỆM")
        _draw_pill(
            canvas, x0 + card_w // 2, cy0 + 22, tag,
            bg_rgba=(234, 88, 12, 245) if is_mid else (30, 41, 59, 230),
            fg_rgba=(255, 255, 255, 255),
            max_w=card_w - 30, font_size=20, pad_x=14, pad_y=8, align="center", radius=12,
        )
        vname = str(s.get("variant_vi", "")).upper()
        f_v = _fit_font(cdraw, vname, card_w - 30, 26, min_size=16)
        vb = cdraw.textbbox((0, 0), vname, font=f_v)
        cdraw.text((x0 + (card_w - (vb[2] - vb[0])) // 2 - vb[0], cy0 + 112), vname, font=f_v, fill=(15, 23, 42, 255))

        promo = f"{int(s.get('promo_price_vnd', 0)):,}₫".replace(",", ".")
        f_p = _fit_font(cdraw, promo, card_w - 30, 42, min_size=24)
        pb = cdraw.textbbox((0, 0), promo, font=f_p)
        cdraw.text((x0 + (card_w - (pb[2] - pb[0])) // 2 - pb[0], cy0 + 180), promo, font=f_p, fill=(225, 29, 72, 255))

        retail_v = int(s.get("retail_price_vnd", 0))
        if retail_v:
            ret = f"Giá gốc {retail_v:,}₫".replace(",", ".")
            f_r = _fit_font(cdraw, ret, card_w - 30, 20, min_size=14, bold=False)
            rb = cdraw.textbbox((0, 0), ret, font=f_r)
            rx = x0 + (card_w - (rb[2] - rb[0])) // 2 - rb[0]
            cdraw.text((rx, cy0 + 258), ret, font=f_r, fill=(100, 116, 139, 255))

    dst_img.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(dst_img, format="PNG", optimize=True)


def _make_compare_highlight_card(hero_src: Path, dst_img: Path, overlay_vi: str, listing: dict) -> None:
    """Create a crisp before/after benefit spotlight card when split-screen AI plate was quota-capped."""
    im = ImageOps.fit(Image.open(hero_src).convert("RGB"), (SIZE, SIZE), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (SIZE, SIZE), (242, 245, 249, 255))
    cdraw = ImageDraw.Draw(canvas)
    parts = [p.strip() for p in (overlay_vi or "").split("|") if p.strip()]

    # Top split badges
    if parts:
        _draw_pill(canvas, 250, 34, parts[0], (51, 65, 85, 238), max_w=450, font_size=26, pad_x=18, pad_y=13, align="center", radius=16)
    if len(parts) >= 2:
        _draw_pill(canvas, 750, 34, parts[1], (5, 150, 105, 242), max_w=450, font_size=26, pad_x=18, pad_y=13, align="center", radius=16)

    # Center studio hero
    pw, ph = 880, 500
    prod = ImageOps.fit(im, (pw, ph), Image.Resampling.LANCZOS)
    mask = Image.new("L", (pw, ph), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, pw, ph], radius=30, fill=255)
    canvas.paste(prod.convert("RGBA"), (60, 128), mask)

    # Extract first 3 bullet points from description_vi
    bullets = [ln.lstrip("• ").strip() for ln in listing.get("description_vi", "").splitlines() if ln.strip().startswith("•")][:3]
    y_cur = 668
    for b in bullets:
        cdraw.rounded_rectangle([60, y_cur, 940, y_cur + 84], radius=18, fill=(255, 255, 255, 250), outline=(203, 213, 225, 255), width=2)
        _draw_check_icon(cdraw, 100, y_cur + 42, r=15)
        fb = _fit_font(cdraw, b, 795, 25, min_size=16)
        tb = cdraw.textbbox((0, 0), b, font=fb)
        cdraw.text((132 - tb[0], y_cur + (84 - (tb[3] - tb[1])) // 2 - tb[1]), b, font=fb, fill=(15, 23, 42, 255))
        y_cur += 98

    dst_img.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(dst_img, format="PNG", optimize=True)


def compose_batch(manifest_path: Path) -> None:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    root = Path(manifest["ready_to_upload_root"])
    zoom_boxes = {
        "laptop_stand_mini": (0.28, 0.36, 0.64, 0.72),
        "oval_face_sponge": (0.34, 0.28, 0.68, 0.62),
        "tape_measure_5m": (0.26, 0.60, 0.64, 0.96),
    }

    total = 0
    for sku_slug, plate_map in manifest["plates"].items():
        sku_dir = root / sku_slug
        listing = json.loads((sku_dir / "listing.json").read_text(encoding="utf-8"))
        skus = listing.get("skus") or []
        min_promo = min((int(s.get("promo_price_vnd", 0)) for s in skus if s.get("promo_price_vnd")), default=None)
        brief_by_kind = {Path(b.get("file", "")).stem: b.get("overlay_vi", "") for b in (listing.get("image_briefs") or [])}

        # 1) Compose all direct AI studio plates first
        for kind, raw_path in plate_map.items():
            src = Path(raw_path)
            dst = sku_dir / "images" / f"{kind}.png"
            compose_plate(Image.open(src), dst, kind, brief_by_kind.get(kind, ""), min_promo_vnd=min_promo)
            print(f"[AI_PLATE] {sku_slug}/images/{kind}.png ({dst.stat().st_size // 1024} KB)")
            total += 1

        # Pick best real studio reference plate for this SKU
        ref_hero = Path(plate_map.get("main_01_hook") or plate_map.get("main_05_trust") or next(iter(plate_map.values())))

        # 2) Fill any remaining slots cleanly so every SKU has all 5/5 gallery PNGs
        if "main_01_hook" not in plate_map and sku_slug == "oval_face_sponge":
            plate = _make_sponge_hook_plate(Path(plate_map["main_03_bundle"]))
            dst = sku_dir / "images" / "main_01_hook.png"
            compose_plate(plate, dst, "main_01_hook", brief_by_kind.get("main_01_hook", ""), min_promo_vnd=min_promo)
            print(f"[DERIVED]  {sku_slug}/images/main_01_hook.png ({dst.stat().st_size // 1024} KB)")
            total += 1

        if "main_02_compare" not in plate_map:
            dst = sku_dir / "images" / "main_02_compare.png"
            _make_compare_highlight_card(ref_hero, dst, brief_by_kind.get("main_02_compare", ""), listing)
            print(f"[DERIVED]  {sku_slug}/images/main_02_compare.png ({dst.stat().st_size // 1024} KB)")
            total += 1

        if "main_03_bundle" not in plate_map:
            dst = sku_dir / "images" / "main_03_bundle.png"
            _make_bundle_infographic_card(ref_hero, dst, listing)
            print(f"[DERIVED]  {sku_slug}/images/main_03_bundle.png ({dst.stat().st_size // 1024} KB)")
            total += 1

        if "main_04_detail" not in plate_map:
            plate = _make_detail_loupe_plate(ref_hero, zoom_boxes.get(sku_slug, (0.30, 0.30, 0.70, 0.70)))
            dst = sku_dir / "images" / "main_04_detail.png"
            compose_plate(plate, dst, "main_04_detail", brief_by_kind.get("main_04_detail", ""), min_promo_vnd=min_promo)
            print(f"[DERIVED]  {sku_slug}/images/main_04_detail.png ({dst.stat().st_size // 1024} KB)")
            total += 1

        if "main_05_trust" not in plate_map:
            plate = _make_trust_showcase_plate(ref_hero, listing)
            dst = sku_dir / "images" / "main_05_trust.png"
            compose_plate(plate, dst, "main_05_trust", brief_by_kind.get("main_05_trust", ""), min_promo_vnd=min_promo)
            print(f"[DERIVED]  {sku_slug}/images/main_05_trust.png ({dst.stat().st_size // 1024} KB)")
            total += 1

    print(f"ALL_COMPOSED: {total} images (expected 25)")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python engine/06_listing_image_composer.py <manifest.json>")
        sys.exit(1)
    compose_batch(Path(sys.argv[1]))
