#!/usr/bin/env python3
"""V4 Flagship Studio Kit Generator for Batch-1 Priority-1 Hero Links (#N8, #04, #06).

Strictly follows v3 SOP compliance & 100% 1688 Physical DNA Lock:
  - ZERO hardcoded prices on images (zero stale-price risk!)
  - Honest clean multi-tier SKU pricing (NO fake 2x inflation, NO same-name stock=0 dummy tiers)
  - One-Product-One-Hero-Link (`一品一神链`) designed for Video Ignition -> Free Product Card Search
  - 8 Main Gallery Images (1000x1000) + 4 Vertical Detail Infographics (1000x1200) + Clean SKU Cards
  - Strict bottom 18% TikTok safe zone + crisp Vietnamese Unicode vector rendering + anti-bad-review disclaimer
  - Parallel Gemini ZERO-TEXT plate generation (reuses verified raw_01..05 for #06)
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import importlib.util
import json
from pathlib import Path
import shutil
from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parent.parent
REF_DIR = ROOT / "tri_agent_hub/shared_files/ready_to_upload/_batch1_ordered_refs"
OUT_BASE = ROOT / "tri_agent_hub/shared_files/ready_to_upload"
V3_COMB_RAW = OUT_BASE / "volume_comb_kimcat_v3/_raw_plates"


def _load_v3_helpers():
    sp = importlib.util.spec_from_file_location("v3c", ROOT / "engine/06c_v3_magazine_composer.py")
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return mod


H = _load_v3_helpers()
WHITE = (255, 255, 255, 255)
GOLD_ACCENT = (255, 232, 145, 255)

ZERO_TEXT_RULE = (
    "STRICT ZERO TEXT RULE: Absolutely NO text, NO Chinese characters, NO Vietnamese letters, "
    "NO numbers, NO brand logos, NO watermarks, NO price tags anywhere in the image. "
    "Pure clean commercial editorial photography only."
)


def _fit_font(font_name: str, text: str, max_sz: int, max_width: int, min_sz: int = 16):
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    for sz in range(max_sz, min_sz - 1, -2):
        f = H._font(font_name, sz)
        b = tmp.textbbox((0, 0), text, font=f)
        if (b[2] - b[0]) <= max_width:
            return f
    return H._font(font_name, min_sz)


def _extract_padded_crop(raw_img_path: Path, crop_frac: tuple[float, float, float, float]) -> Image.Image:
    src = Image.open(raw_img_path).convert("RGB")
    w, h = src.size
    l, t, r, b = crop_frac
    crop = src.crop((int(w * l), int(h * t), int(w * r), int(h * b)))
    # Sample clean top-center background color from crop edge to avoid visible seams
    cw, ch = crop.size
    samples = [
        crop.getpixel((max(2, cw // 8), 2)),
        crop.getpixel((cw // 2, 2)),
        crop.getpixel((min(cw - 3, cw * 7 // 8), 2)),
        crop.getpixel((cw // 2, ch - 3)),
    ]
    bg = tuple(sum(px[i] for px in samples) // len(samples) for i in range(3))
    canvas = Image.new("RGB", (1000, 1000), bg)
    fitted = ImageOps.contain(crop, (860, 680), method=Image.Resampling.LANCZOS)
    canvas.paste(fitted, ((1000 - fitted.width) // 2, (1000 - fitted.height) // 2 - 6))
    return canvas.convert("RGBA")


def _compose_sku_card(raw_img_path: Path, out_path: Path, badge_top: str, sub_bottom: str, pal: dict, crop_frac=None) -> Path:
    if crop_frac:
        base = _extract_padded_crop(raw_img_path, crop_frac)
    else:
        base = ImageOps.fit(Image.open(raw_img_path).convert("RGBA"), (1000, 1000), method=Image.Resampling.LANCZOS)
    H._draw_top_soft_vignette(base, h_px=155, tint=pal["tint"])
    d = ImageDraw.Draw(base)
    d.rounded_rectangle([18, 18, 982, 982], radius=28, outline=pal["ring"], width=4)
    H._draw_shadow_rounded_rect(base, (72, 34, 928, 114), radius=38, fill=pal["dark"], outline=WHITE, outline_w=3, shadow_alpha=42, shadow_blur=10)
    d = ImageDraw.Draw(base)
    f_top = _fit_font("segoeuib.ttf", badge_top, 30, 810, 18)
    d.text((500, 74), badge_top, font=f_top, fill=WHITE, anchor="mm")
    H._draw_shadow_rounded_rect(base, (82, 862, 918, 946), radius=24, fill=(255, 255, 255, 245), outline=pal["med"], outline_w=3, shadow_alpha=38, shadow_blur=10)
    d = ImageDraw.Draw(base)
    f_sub = _fit_font("segoeuib.ttf", sub_bottom, 23, 800, 16)
    d.text((500, 904), sub_bottom, font=f_sub, fill=pal["dark"], anchor="mm")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    base.convert("RGB").save(out_path, format="PNG")
    return out_path


def _build_qa_sheet(ref_path: Path, main_paths: list[Path], detail_paths: list[Path], sku_paths: list[Path], out_path: Path) -> Path:
    tw, th = 260, 260
    cols = 5
    rows = 4
    canvas = Image.new("RGB", (cols * tw + 40, rows * (th + 40) + 40), (242, 245, 250))
    draw = ImageDraw.Draw(canvas)
    f_lbl = H._font("segoeuib.ttf", 15)

    def _put(im_path: Path, r: int, c: int, label: str):
        if not im_path or not im_path.exists():
            return
        im = ImageOps.contain(Image.open(im_path).convert("RGB"), (tw - 14, th - 14))
        x0 = 20 + c * tw + (tw - im.width) // 2
        y0 = 20 + r * (th + 40) + 26 + (th - 14 - im.height) // 2
        canvas.paste(im, (x0, y0))
        draw.text((20 + c * tw + tw // 2, 20 + r * (th + 40) + 12), label, font=f_lbl, fill=(20, 32, 54), anchor="mm")

    _put(ref_path, 0, 0, "DNA REF (1688)")
    for idx, p in enumerate(main_paths[:4], 1):
        _put(p, 0, idx, f"MAIN {idx:02d}")
    for idx, p in enumerate(main_paths[4:8]):
        _put(p, 1, idx, f"MAIN {idx+5:02d}")
    for idx, p in enumerate(detail_paths[:4]):
        _put(p, 2, idx, f"DETAIL {idx+1:02d}")
    for idx, p in enumerate(sku_paths[:5]):
        _put(p, 3, idx, f"SKU {idx+1:02d}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="JPEG", quality=88)
    return out_path


def compose_v4_kit(cfg: dict, force_regen: bool = False) -> dict:
    slug = cfg["out_slug"]
    ref_imgs = [Path(p) for p in cfg["ref_plates"] if Path(p).exists()]
    if not ref_imgs:
        raise FileNotFoundError(f"Missing ref plates for {slug}: {cfg['ref_plates']}")

    out_root = OUT_BASE / slug
    raw_dir = out_root / "_raw_plates"
    main_dir = out_root / "images"
    detail_dir = out_root / "detail_images"
    sku_dir = out_root / "sku_images"
    for d in (raw_dir, main_dir, detail_dir, sku_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Copy any pre-verified local raw plates first (e.g., #06 comb)
    for dst_name, src_path in (cfg.get("copy_raw_plates") or {}).items():
        dst = raw_dir / dst_name
        if not dst.exists() or force_regen:
            shutil.copy2(src_path, dst)

    # Parallel Gemini plate generation for missing raw plates
    tasks = []
    for fname, sz, ar, pr in cfg.get("plates", []):
        out_p = raw_dir / fname
        if out_p.exists() and not force_regen:
            continue
        tasks.append((fname, sz, ar, pr, out_p))

    if tasks:
        print(f"[V4 {slug}] Generating {len(tasks)} ZERO-TEXT plates in parallel...", flush=True)
        with ThreadPoolExecutor(max_workers=3) as ex:
            futs = {
                ex.submit(H.gen_editorial_plate, ref_imgs, pr, out_p, size=sz, aspect_ratio=ar, force=force_regen): fname
                for fname, sz, ar, pr, out_p in tasks
            }
            for fut in as_completed(futs):
                fn = futs[fut]
                fut.result()
                print(f"  [V4 {slug}] OK: {fn}", flush=True)

    pal = cfg["palette"]
    C_DARK, C_MED, C_PILL, C_RING, C_TINT = pal["dark"], pal["med"], pal["pill"], pal["ring"], pal["tint"]
    C_INK, C_BADGE, C_BG, C_ROW = pal["ink"], pal["accent_badge"], pal["bg_page"], pal["row_alt"]

    # ── MAIN 01: Flagship Product-Card Hero Cover (Price-Free, Bottom 18% Safe Zone) ──
    m1 = ImageOps.fit(Image.open(raw_dir / "raw_01_cover.png").convert("RGBA"), (1000, 1000), method=Image.Resampling.LANCZOS)
    H._draw_top_soft_vignette(m1, h_px=245, tint=C_TINT)
    H._draw_left_soft_veil(m1, w_px=395, y_start=210, y_end=805, tint=C_TINT)
    # Top-left model badge
    H._draw_shadow_rounded_rect(m1, (26, 24, 212, 82), radius=12, fill=(255, 255, 255, 242), outline=C_MED, outline_w=2, shadow_alpha=28, shadow_blur=6)
    d1 = ImageDraw.Draw(m1)
    d1.text((119, 44), "KIM CÁT", font=H._font("timesbd.ttf", 22), fill=C_DARK, anchor="mm")
    d1.text((119, 68), cfg["model_code"], font=H._font("segoeuib.ttf", 13), fill=C_MED, anchor="mm")

    t1, t2 = cfg["m1"]["title_l1"], cfg["m1"]["title_l2"]
    f_t1 = _fit_font("timesbd.ttf", t1, 44, 710, 26)
    f_t2 = _fit_font("timesbd.ttf", t2, 42, 740, 26)
    H._draw_text_with_halo(m1, (585, 56), t1, font=f_t1, fill=C_DARK, halo_w=5, anchor="mm")
    H._draw_text_with_halo(m1, (585, 114), t2, font=f_t2, fill=C_DARK, halo_w=5, anchor="mm")

    H._draw_shadow_rounded_rect(m1, (110, 150, 890, 192), radius=21, fill=C_PILL, outline=(255, 255, 255, 190), outline_w=2, shadow_alpha=36, shadow_blur=8)
    d1 = ImageDraw.Draw(m1)
    f_sp = _fit_font("segoeuib.ttf", cfg["m1"]["sub_pill"], 17, 740, 13)
    d1.text((500, 171), cfg["m1"]["sub_pill"], font=f_sp, fill=WHITE, anchor="mm")

    # Left 3 crisp benefit cards
    by = 236
    for bt, bs in cfg["m1"]["bullets"]:
        H._draw_shadow_rounded_rect(m1, (28, by, 382, by + 98), radius=16, fill=(255, 255, 255, 238), outline=C_RING, outline_w=2, shadow_alpha=30, shadow_blur=8)
        H._draw_tiny_check(m1, 56, by + 32, color=WHITE, bg=C_DARK)
        dd = ImageDraw.Draw(m1)
        dd.text((76, by + 18), bt, font=_fit_font("segoeuib.ttf", bt, 18, 290, 14), fill=C_DARK)
        dd.text((48, by + 56), bs, font=_fit_font("segoeui.ttf", bs, 15, 318, 12), fill=C_INK)
        by += 116

    # Right price-free trust & model card (strictly above y=810 -> bottom 18% safe zone!)
    H._draw_shadow_rounded_rect(m1, (556, 650, 972, 804), radius=20, fill=(255, 255, 255, 246), outline=C_DARK, outline_w=3, shadow_alpha=58, shadow_blur=12)
    H._draw_shadow_rounded_rect(m1, (568, 660, 960, 700), radius=13, fill=C_DARK, shadow_alpha=0, shadow_blur=1)
    d1 = ImageDraw.Draw(m1)
    d1.text((764, 680), cfg["m1"]["card_ribbon"], font=_fit_font("segoeuib.ttf", cfg["m1"]["card_ribbon"], 17, 370, 13), fill=GOLD_ACCENT, anchor="mm")
    d1.text((764, 728), cfg["m1"]["card_line1"], font=_fit_font("segoeuib.ttf", cfg["m1"]["card_line1"], 20, 380, 14), fill=C_DARK, anchor="mm")
    d1.text((764, 768), cfg["m1"]["card_line2"], font=_fit_font("segoeui.ttf", cfg["m1"]["card_line2"], 16, 380, 12), fill=C_MED, anchor="mm")

    # Anti-bad-review disclaimer strip cleanly inside y=812..852? No, keep bottom 18% (y>820) uncluttered! Put subtle note under bullets at y=600..650!
    H._draw_shadow_rounded_rect(m1, (28, 602, 512, 656), radius=14, fill=(255, 255, 255, 232), outline=C_MED, outline_w=2, shadow_alpha=24, shadow_blur=6)
    d1 = ImageDraw.Draw(m1)
    d1.text((270, 629), cfg["m1"]["disclaimer"], font=_fit_font("segoeuib.ttf", cfg["m1"]["disclaimer"], 14, 464, 11), fill=C_INK, anchor="mm")
    m1.convert("RGB").save(main_dir / "main_01_v4_cover.png")

    # ── MAIN 02: Before / After Contrast Proof ──
    m2 = ImageOps.fit(Image.open(raw_dir / "raw_02_compare.png").convert("RGBA"), (1000, 1000), method=Image.Resampling.LANCZOS)
    H._draw_top_soft_vignette(m2, h_px=210, tint=C_TINT)
    H._draw_text_with_halo(m2, (500, 56), cfg["m2"]["title"], font=_fit_font("timesbd.ttf", cfg["m2"]["title"], 40, 920, 24), fill=C_DARK, halo_w=5, anchor="mm")
    H._draw_shadow_rounded_rect(m2, (75, 96, 925, 134), radius=19, fill=C_PILL, shadow_alpha=32, shadow_blur=8)
    d2 = ImageDraw.Draw(m2)
    d2.text((500, 115), cfg["m2"]["sub_pill"], font=_fit_font("segoeuib.ttf", cfg["m2"]["sub_pill"], 16, 810, 13), fill=WHITE, anchor="mm")
    H._draw_shadow_rounded_rect(m2, (36, 162, 330, 216), radius=15, fill=(78, 82, 94, 235), outline=WHITE, outline_w=2)
    H._draw_shadow_rounded_rect(m2, (644, 162, 964, 216), radius=15, fill=C_DARK, outline=WHITE, outline_w=2)
    d2 = ImageDraw.Draw(m2)
    d2.text((183, 189), cfg["m2"]["before_badge"], font=H._font("segoeuib.ttf", 19), fill=WHITE, anchor="mm")
    d2.text((804, 189), cfg["m2"]["after_badge"], font=H._font("segoeuib.ttf", 19), fill=GOLD_ACCENT, anchor="mm")
    H._draw_shadow_rounded_rect(m2, (30, 718, 482, 812), radius=16, fill=(255, 255, 255, 242), outline=(185, 190, 200, 230), outline_w=2)
    H._draw_shadow_rounded_rect(m2, (518, 718, 970, 812), radius=16, fill=(255, 255, 255, 248), outline=C_DARK, outline_w=3)
    H._draw_tiny_check(m2, 542, 746, color=WHITE, bg=C_DARK)
    H._draw_tiny_check(m2, 542, 780, color=WHITE, bg=C_DARK)
    d2 = ImageDraw.Draw(m2)
    d2.text((48, 736), "• " + cfg["m2"]["before_lines"][0], font=_fit_font("segoeui.ttf", "• " + cfg["m2"]["before_lines"][0], 16, 418, 12), fill=(90, 92, 104, 255))
    d2.text((48, 770), "• " + cfg["m2"]["before_lines"][1], font=_fit_font("segoeui.ttf", "• " + cfg["m2"]["before_lines"][1], 16, 418, 12), fill=(90, 92, 104, 255))
    d2.text((560, 736), cfg["m2"]["after_lines"][0], font=_fit_font("segoeuib.ttf", cfg["m2"]["after_lines"][0], 16, 396, 12), fill=C_DARK)
    d2.text((560, 770), cfg["m2"]["after_lines"][1], font=_fit_font("segoeuib.ttf", cfg["m2"]["after_lines"][1], 16, 396, 12), fill=C_DARK)
    m2.convert("RGB").save(main_dir / "main_02_v4_before_after.png")

    # ── MAIN 03: Material & Structural Macro Anatomy ──
    m3 = ImageOps.fit(Image.open(raw_dir / "raw_03_macro.png").convert("RGBA"), (1000, 1000), method=Image.Resampling.LANCZOS)
    H._draw_top_soft_vignette(m3, h_px=215, tint=C_TINT)
    H._draw_text_with_halo(m3, (500, 58), cfg["m3"]["title"], font=_fit_font("timesbd.ttf", cfg["m3"]["title"], 40, 920, 24), fill=C_DARK, halo_w=5, anchor="mm")
    H._draw_shadow_rounded_rect(m3, (75, 98, 925, 136), radius=19, fill=C_PILL, shadow_alpha=32, shadow_blur=8)
    d3 = ImageDraw.Draw(m3)
    d3.text((500, 117), cfg["m3"]["sub_pill"], font=_fit_font("segoeuib.ttf", cfg["m3"]["sub_pill"], 16, 810, 13), fill=WHITE, anchor="mm")
    for box, (ct, l1, l2) in zip(((32, 700, 482, 814), (518, 700, 968, 814)), cfg["m3"]["callouts"]):
        H._draw_shadow_rounded_rect(m3, box, radius=18, fill=(255, 255, 255, 244), outline=C_RING, outline_w=2, shadow_alpha=38, shadow_blur=10)
        dd = ImageDraw.Draw(m3)
        dd.text((box[0] + 18, box[1] + 16), ct, font=_fit_font("segoeuib.ttf", ct, 19, 415, 14), fill=C_DARK)
        dd.text((box[0] + 18, box[1] + 49), l1, font=_fit_font("segoeui.ttf", l1, 16, 415, 12), fill=C_INK)
        dd.text((box[0] + 18, box[1] + 76), l2, font=_fit_font("segoeui.ttf", l2, 16, 415, 12), fill=C_INK)
    m3.convert("RGB").save(main_dir / "main_03_v4_macro.png")

    # ── MAIN 04: 4-Scene Multi-Purpose Lifestyle Grid ──
    m4 = ImageOps.fit(Image.open(raw_dir / "raw_04_4scenes.png").convert("RGBA"), (1000, 1000), method=Image.Resampling.LANCZOS)
    H._draw_top_soft_vignette(m4, h_px=200, tint=C_TINT)
    H._draw_text_with_halo(m4, (500, 56), cfg["m4"]["title"], font=_fit_font("timesbd.ttf", cfg["m4"]["title"], 40, 920, 24), fill=C_DARK, halo_w=5, anchor="mm")
    H._draw_shadow_rounded_rect(m4, (70, 94, 930, 132), radius=19, fill=C_PILL, shadow_alpha=32, shadow_blur=8)
    d4 = ImageDraw.Draw(m4)
    d4.text((500, 113), cfg["m4"]["sub_pill"], font=_fit_font("segoeuib.ttf", cfg["m4"]["sub_pill"], 16, 820, 13), fill=WHITE, anchor="mm")
    for box, txt in zip(((34, 456, 466, 504), (534, 456, 966, 504), (34, 770, 466, 818), (534, 770, 966, 818)), cfg["m4"]["tags"]):
        H._draw_shadow_rounded_rect(m4, box, radius=14, fill=(255, 255, 255, 244), outline=C_RING, outline_w=2, shadow_alpha=32, shadow_blur=6)
        dd = ImageDraw.Draw(m4)
        dd.text(((box[0] + box[2]) // 2, (box[1] + box[3]) // 2), txt, font=_fit_font("segoeuib.ttf", txt, 17, 405, 13), fill=C_DARK, anchor="mm")
    m4.convert("RGB").save(main_dir / "main_04_v4_4scenes.png")

    # ── MAIN 05: 3-Step Visual Usage Guide (1000x1000) ──
    m5 = Image.new("RGBA", (1000, 1000), C_BG)
    H._draw_text_with_halo(m5, (500, 62), "HƯỚNG DẪN SỬ DỤNG 3 BƯỚC ĐƠN GIẢN", font=_fit_font("timesbd.ttf", "HƯỚNG DẪN SỬ DỤNG 3 BƯỚC ĐƠN GIẢN", 38, 920, 24), fill=C_DARK, halo_w=4, anchor="mm")
    H._draw_shadow_rounded_rect(m5, (110, 102, 890, 140), radius=19, fill=C_PILL)
    d5 = ImageDraw.Draw(m5)
    d5.text((500, 121), cfg["m5_steps"]["sub_pill"], font=_fit_font("segoeuib.ttf", cfg["m5_steps"]["sub_pill"], 16, 740, 12), fill=WHITE, anchor="mm")
    # Clean visual preview strip at middle-top
    hero_strip = ImageOps.fit(Image.open(raw_dir / "raw_02_compare.png").convert("RGBA"), (900, 340), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    mask_s = Image.new("L", (900, 340), 0)
    ImageDraw.Draw(mask_s).rounded_rectangle([0, 0, 900, 340], radius=22, fill=255)
    H._draw_shadow_rounded_rect(m5, (46, 162, 954, 510), radius=24, fill=WHITE, outline=C_RING, outline_w=3)
    m5.paste(hero_strip, (50, 166), mask_s)
    sy = 540
    for idx_st, (st_lbl, st_txt) in enumerate(cfg["m5_steps"]["steps"], 1):
        H._draw_shadow_rounded_rect(m5, (50, sy, 950, sy + 78), radius=18, fill=WHITE, outline=C_RING, outline_w=2, shadow_alpha=28, shadow_blur=8)
        H._draw_shadow_rounded_rect(m5, (64, sy + 14, 212, sy + 64), radius=14, fill=C_DARK, shadow_alpha=0, shadow_blur=1)
        dd = ImageDraw.Draw(m5)
        dd.text((138, sy + 39), st_lbl, font=H._font("segoeuib.ttf", 19), fill=GOLD_ACCENT, anchor="mm")
        dd.text((234, sy + 39), st_txt, font=_fit_font("segoeui.ttf", st_txt, 19, 696, 14), fill=C_INK, anchor="lm")
        sy += 96
    m5.convert("RGB").save(main_dir / "main_05_v4_3steps.png")

    # ── MAIN 06: Precise Specs & Size Sheet (1000x1000) ──
    m6 = Image.new("RGBA", (1000, 1000), C_BG)
    H._draw_text_with_halo(m6, (500, 62), "THÔNG SỐ KỸ THUẬT & QUY CÁCH THỰC TẾ", font=_fit_font("timesbd.ttf", "THÔNG SỐ KỸ THUẬT & QUY CÁCH THỰC TẾ", 38, 920, 24), fill=C_DARK, halo_w=4, anchor="mm")
    H._draw_shadow_rounded_rect(m6, (50, 114, 950, 560), radius=22, fill=WHITE, outline=C_RING, outline_w=3)
    d6 = ImageDraw.Draw(m6)
    ry = 136
    for idx_sp, (k, v) in enumerate(cfg["specs"]):
        if idx_sp % 2 == 1:
            d6.rounded_rectangle([68, ry - 6, 932, ry + 54], radius=12, fill=C_ROW)
        d6.text((90, ry + 11), k, font=_fit_font("segoeuib.ttf", k, 18, 240, 14), fill=C_DARK)
        d6.text((348, ry + 11), v, font=_fit_font("segoeui.ttf", v, 18, 572, 14), fill=C_INK)
        ry += 68
    # Macro inset below
    mac_strip = ImageOps.fit(Image.open(raw_dir / "raw_03_macro.png").convert("RGBA"), (900, 290), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    mask_m = Image.new("L", (900, 290), 0)
    ImageDraw.Draw(mask_m).rounded_rectangle([0, 0, 900, 290], radius=22, fill=255)
    H._draw_shadow_rounded_rect(m6, (46, 586, 954, 884), radius=24, fill=WHITE, outline=C_RING, outline_w=2)
    m6.paste(mac_strip, (50, 590), mask_m)
    m6.convert("RGB").save(main_dir / "main_06_v4_specs.png")

    # ── MAIN 07: Price-Free Multi-Tier Variant Selection Guide (1000x1000) ──
    m7 = ImageOps.fit(Image.open(raw_dir / "raw_05_combo.png").convert("RGBA"), (1000, 1000), method=Image.Resampling.LANCZOS)
    H._draw_top_soft_vignette(m7, h_px=215, tint=C_TINT)
    H._draw_text_with_halo(m7, (500, 58), cfg["m7_combo"]["title"], font=_fit_font("timesbd.ttf", cfg["m7_combo"]["title"], 40, 920, 24), fill=C_DARK, halo_w=5, anchor="mm")
    H._draw_shadow_rounded_rect(m7, (95, 98, 905, 136), radius=19, fill=C_PILL)
    d7 = ImageDraw.Draw(m7)
    d7.text((500, 117), cfg["m7_combo"]["sub_pill"], font=_fit_font("segoeuib.ttf", cfg["m7_combo"]["sub_pill"], 16, 780, 13), fill=WHITE, anchor="mm")

    tiers = cfg["m7_combo"]["tiers"]
    n_t = len(tiers)
    gap = 20
    margin = 34
    cw = (1000 - 2 * margin - gap * (n_t - 1)) // n_t
    for idx_t, tinfo in enumerate(tiers):
        x1 = margin + idx_t * (cw + gap)
        x2 = x1 + cw
        is_hot = bool(tinfo.get("hot"))
        y1 = 636 if is_hot else 658
        y2 = 810
        H._draw_shadow_rounded_rect(m7, (x1, y1, x2, y2), radius=18, fill=(255, 255, 255, 248), outline=C_DARK if is_hot else C_RING, outline_w=4 if is_hot else 2, shadow_alpha=55 if is_hot else 35, shadow_blur=12)
        if is_hot:
            H._draw_shadow_rounded_rect(m7, (x1 + 26, y1 - 18, x2 - 26, y1 + 18), radius=14, fill=C_BADGE, shadow_alpha=24, shadow_blur=6)
            dd = ImageDraw.Draw(m7)
            dd.text(((x1 + x2) // 2, y1), "NÊN MUA • TIẾT KIỆM", font=_fit_font("segoeuib.ttf", "NÊN MUA • TIẾT KIỆM", 15, cw - 60, 11), fill=WHITE, anchor="mm")
        dd = ImageDraw.Draw(m7)
        cx = (x1 + x2) // 2
        dd.text((cx, y1 + 42), tinfo["name"], font=_fit_font("segoeuib.ttf", tinfo["name"], 21, cw - 24, 14), fill=C_DARK, anchor="mm")
        dd.text((cx, y1 + 84), tinfo["highlight"], font=_fit_font("segoeuib.ttf", tinfo["highlight"], 17, cw - 24, 13), fill=C_MED, anchor="mm")
        dd.text((cx, y1 + 122), tinfo["desc"], font=_fit_font("segoeui.ttf", tinfo["desc"], 15, cw - 24, 12), fill=C_INK, anchor="mm")
    m7.convert("RGB").save(main_dir / "main_07_v4_combo_guide.png")

    # ── MAIN 08: Local VN Warehouse Trust & Service Guarantee (1000x1000) ──
    m8 = Image.new("RGBA", (1000, 1000), C_BG)
    H._draw_text_with_halo(m8, (500, 68), "CAM KẾT CHÍNH HÃNG TỪ KIM CÁT TÂM ĐIỆN", font=_fit_font("timesbd.ttf", "CAM KẾT CHÍNH HÃNG TỪ KIM CÁT TÂM ĐIỆN", 38, 920, 24), fill=C_DARK, halo_w=4, anchor="mm")
    H._draw_shadow_rounded_rect(m8, (110, 112, 890, 152), radius=20, fill=C_PILL)
    d8 = ImageDraw.Draw(m8)
    d8.text((500, 132), "KHO VIỆT NAM ĐÓNG GÓI KỸ • KIỂM HÀNG CHUẨN • HỖ TRỢ ĐỔI TRẢ", font=H._font("segoeuib.ttf", 16), fill=WHITE, anchor="mm")

    prod_prev = ImageOps.fit(Image.open(raw_dir / "raw_01_cover.png").convert("RGBA"), (900, 370), method=Image.Resampling.LANCZOS, centering=(0.5, 0.45))
    mask_8 = Image.new("L", (900, 370), 0)
    ImageDraw.Draw(mask_8).rounded_rectangle([0, 0, 900, 370], radius=24, fill=255)
    H._draw_shadow_rounded_rect(m8, (46, 176, 954, 554), radius=26, fill=WHITE, outline=C_RING, outline_w=3)
    m8.paste(prod_prev, (50, 180), mask_8)

    H._draw_shadow_rounded_rect(m8, (50, 586, 950, 880), radius=24, fill=C_DARK, outline=WHITE, outline_w=3, shadow_alpha=45, shadow_blur=12)
    trust_lines = [
        "100% đúng mẫu mã, màu sắc và quy cách như hình ảnh & mô tả thực tế.",
        "Hàng kho Việt Nam đóng gói chống sốc cẩn thận, bàn giao vận chuyển nhanh.",
        "Hỗ trợ đổi mới hoặc hoàn tiền theo chính sách TikTok Shop nếu lỗi từ NSX.",
        "Quý khách vui lòng quay video mở hộp để Shop hỗ trợ xử lý nhanh nhất.",
    ]
    d8 = ImageDraw.Draw(m8)
    d8.text((500, 628), f"CHÍNH SÁCH BẢO VỆ NGƯỜI MUA • MÃ {cfg['model_code']}", font=H._font("segoeuib.ttf", 22), fill=GOLD_ACCENT, anchor="mm")
    for idx_tr, tl in enumerate(trust_lines):
        cy_t = 682 + idx_tr * 46
        H._draw_tiny_check(m8, 96, cy_t, color=C_DARK, bg=GOLD_ACCENT)
        d8 = ImageDraw.Draw(m8)
        d8.text((120, cy_t), tl, font=_fit_font("segoeui.ttf", tl, 19, 800, 14), fill=WHITE, anchor="lm")
    m8.convert("RGB").save(main_dir / "main_08_v4_vn_trust.png")

    # ── 4 VERTICAL DETAIL INFOGRAPHICS (1000x1200) ──
    # Detail 01: Hero Story
    dt1 = Image.new("RGBA", (1000, 1200), C_BG)
    H._draw_text_with_halo(dt1, (500, 74), cfg["d1"]["title"], font=_fit_font("timesbd.ttf", cfg["d1"]["title"], 42, 920, 26), fill=C_DARK, halo_w=4, anchor="mm")
    H._draw_shadow_rounded_rect(dt1, (90, 118, 910, 158), radius=20, fill=C_PILL)
    dd1 = ImageDraw.Draw(dt1)
    dd1.text((500, 138), cfg["d1"]["sub"], font=_fit_font("segoeuib.ttf", cfg["d1"]["sub"], 17, 790, 13), fill=WHITE, anchor="mm")
    im_d1 = ImageOps.fit(Image.open(raw_dir / "raw_01_cover.png").convert("RGBA"), (900, 660), method=Image.Resampling.LANCZOS)
    mk_d1 = Image.new("L", (900, 660), 0)
    ImageDraw.Draw(mk_d1).rounded_rectangle([0, 0, 900, 660], radius=24, fill=255)
    H._draw_shadow_rounded_rect(dt1, (46, 184, 954, 852), radius=26, fill=WHITE, outline=C_RING, outline_w=3)
    dt1.paste(im_d1, (50, 188), mk_d1)
    H._draw_shadow_rounded_rect(dt1, (50, 882, 950, 1152), radius=22, fill=WHITE, outline=C_RING, outline_w=2)
    dd1 = ImageDraw.Draw(dt1)
    dd1.text((500, 918), cfg["d1"]["card_title"], font=_fit_font("segoeuib.ttf", cfg["d1"]["card_title"], 22, 860, 15), fill=C_DARK, anchor="mm")
    for idx_b, bl in enumerate(cfg["d1"]["bullets"]):
        cy_b = 970 + idx_b * 48
        H._draw_tiny_check(dt1, 88, cy_b, color=WHITE, bg=C_DARK)
        dd1 = ImageDraw.Draw(dt1)
        dd1.text((112, cy_b), bl, font=_fit_font("segoeui.ttf", bl, 19, 815, 14), fill=C_INK, anchor="lm")
    dt1.convert("RGB").save(detail_dir / "detail_01_v4_story.png")

    # Detail 02: Macro Craft
    dt2 = Image.new("RGBA", (1000, 1200), C_BG)
    H._draw_text_with_halo(dt2, (500, 74), cfg["m3"]["title"], font=_fit_font("timesbd.ttf", cfg["m3"]["title"], 40, 920, 24), fill=C_DARK, halo_w=4, anchor="mm")
    im_d2 = ImageOps.fit(Image.open(raw_dir / "raw_03_macro.png").convert("RGBA"), (900, 620), method=Image.Resampling.LANCZOS)
    mk_d2 = Image.new("L", (900, 620), 0)
    ImageDraw.Draw(mk_d2).rounded_rectangle([0, 0, 900, 620], radius=24, fill=255)
    H._draw_shadow_rounded_rect(dt2, (46, 128, 954, 756), radius=26, fill=WHITE, outline=C_RING, outline_w=3)
    dt2.paste(im_d2, (50, 132), mk_d2)
    yb = 788
    for ct, l1, l2 in cfg["m3"]["callouts"]:
        H._draw_shadow_rounded_rect(dt2, (50, yb, 950, yb + 168), radius=22, fill=WHITE, outline=C_RING, outline_w=2)
        dd2 = ImageDraw.Draw(dt2)
        dd2.text((86, yb + 24), ct, font=H._font("segoeuib.ttf", 23), fill=C_DARK)
        dd2.text((86, yb + 72), l1, font=_fit_font("segoeui.ttf", l1, 20, 830, 15), fill=C_INK)
        dd2.text((86, yb + 110), l2, font=_fit_font("segoeui.ttf", l2, 20, 830, 15), fill=C_INK)
        yb += 190
    dt2.convert("RGB").save(detail_dir / "detail_02_v4_macro.png")

    # Detail 03: Before/After + 3 Steps
    dt3 = Image.new("RGBA", (1000, 1200), C_BG)
    H._draw_text_with_halo(dt3, (500, 74), "HIỆU QUẢ TRỰC QUAN & 3 BƯỚC SỬ DỤNG", font=_fit_font("timesbd.ttf", "HIỆU QUẢ TRỰC QUAN & 3 BƯỚC SỬ DỤNG", 40, 920, 24), fill=C_DARK, halo_w=4, anchor="mm")
    im_d3 = ImageOps.fit(Image.open(raw_dir / "raw_02_compare.png").convert("RGBA"), (900, 560), method=Image.Resampling.LANCZOS)
    mk_d3 = Image.new("L", (900, 560), 0)
    ImageDraw.Draw(mk_d3).rounded_rectangle([0, 0, 900, 560], radius=24, fill=255)
    H._draw_shadow_rounded_rect(dt3, (46, 128, 954, 696), radius=26, fill=WHITE, outline=C_RING, outline_w=3)
    dt3.paste(im_d3, (50, 132), mk_d3)
    sy3 = 736
    for st_lbl, st_txt in cfg["m5_steps"]["steps"]:
        H._draw_shadow_rounded_rect(dt3, (50, sy3, 950, sy3 + 110), radius=20, fill=WHITE, outline=C_RING, outline_w=2)
        H._draw_shadow_rounded_rect(dt3, (70, sy3 + 24, 224, sy3 + 86), radius=15, fill=C_DARK, shadow_alpha=0, shadow_blur=1)
        dd3 = ImageDraw.Draw(dt3)
        dd3.text((147, sy3 + 55), st_lbl, font=H._font("segoeuib.ttf", 21), fill=GOLD_ACCENT, anchor="mm")
        dd3.text((248, sy3 + 55), st_txt, font=_fit_font("segoeui.ttf", st_txt, 20, 680, 15), fill=C_INK, anchor="lm")
        sy3 += 136
    dt3.convert("RGB").save(detail_dir / "detail_03_v4_steps.png")

    # Detail 04: Specs + Warehouse Trust
    dt4 = Image.new("RGBA", (1000, 1200), C_BG)
    H._draw_text_with_halo(dt4, (500, 74), "THÔNG SỐ & CAM KẾT TỪ SHOP KIM CÁT", font=_fit_font("timesbd.ttf", "THÔNG SỐ & CAM KẾT TỪ SHOP KIM CÁT", 40, 920, 24), fill=C_DARK, halo_w=4, anchor="mm")
    H._draw_shadow_rounded_rect(dt4, (50, 130, 950, 580), radius=24, fill=WHITE, outline=C_RING, outline_w=2)
    dd4 = ImageDraw.Draw(dt4)
    ry4 = 152
    for idx_sp, (k, v) in enumerate(cfg["specs"]):
        if idx_sp % 2 == 1:
            dd4.rounded_rectangle([68, ry4 - 6, 932, ry4 + 54], radius=12, fill=C_ROW)
        dd4.text((90, ry4 + 11), k, font=_fit_font("segoeuib.ttf", k, 18, 240, 14), fill=C_DARK)
        dd4.text((348, ry4 + 11), v, font=_fit_font("segoeui.ttf", v, 18, 572, 14), fill=C_INK)
        ry4 += 68
    p5_crop = ImageOps.fit(Image.open(raw_dir / "raw_05_combo.png").convert("RGBA"), (900, 290), method=Image.Resampling.LANCZOS, centering=(0.5, 0.42))
    mk_p5 = Image.new("L", (900, 290), 0)
    ImageDraw.Draw(mk_p5).rounded_rectangle([0, 0, 900, 290], radius=22, fill=255)
    dt4.paste(p5_crop, (50, 610), mk_p5)
    H._draw_shadow_rounded_rect(dt4, (50, 930, 950, 1152), radius=24, fill=C_DARK, outline=WHITE, outline_w=3)
    dd4 = ImageDraw.Draw(dt4)
    dd4.text((500, 972), "CAM KẾT CHẤT LƯỢNG • KIM CÁT TÂM ĐIỆN", font=H._font("segoeuib.ttf", 24), fill=GOLD_ACCENT, anchor="mm")
    for idx_tr, tl in enumerate(trust_lines[:3]):
        cy_t = 1024 + idx_tr * 42
        H._draw_tiny_check(dt4, 96, cy_t, color=C_DARK, bg=GOLD_ACCENT)
        dd4 = ImageDraw.Draw(dt4)
        dd4.text((120, cy_t), tl, font=_fit_font("segoeui.ttf", tl, 18, 800, 14), fill=WHITE, anchor="lm")
    dt4.convert("RGB").save(detail_dir / "detail_04_v4_specs_trust.png")

    # ── SKU VARIANT CARDS (1000x1000 each, 100% price-free!) ──
    sku_paths = []
    sku_listing_entries = []
    for idx_s, sku in enumerate(cfg["skus"], 1):
        raw_p = raw_dir / sku["raw_plate"]
        out_sku = sku_dir / f"sku_{idx_s:02d}_{sku['file_slug']}.png"
        _compose_sku_card(raw_p, out_sku, sku["badge_top"], sku["sub_bottom"], pal, crop_frac=sku.get("crop_frac"))
        sku_paths.append(out_sku)
        sku_listing_entries.append({
            "sku_code": sku["sku_code"],
            "variant_vi": sku["variant_vi"],
            "retail_price_vnd": sku["retail_price_vnd"],
            "init_stock": 0,  # STRICTLY 0 IN WAREHOUSE DRAFT!
            "image": str(out_sku),
        })

    (out_root / "detail_copy_vi.txt").write_text(cfg["description_vi"].strip() + "\n", encoding="utf-8")
    main_paths = sorted(main_dir.glob("main_*.png"))
    detail_paths = sorted(detail_dir.glob("detail_*.png"))
    qa_path = _build_qa_sheet(ref_imgs[0], main_paths, detail_paths, sku_paths, out_root / "qa_contact_sheet.jpg")

    listing = {
        "sku_slug": slug,
        "product_code": cfg["product_code"],
        "product_id": cfg.get("product_id"),
        "model_code": cfg["model_code"],
        "name_zh": cfg["name_zh"],
        "category_search_zh": cfg["category_search_zh"],
        "title_vi": cfg["title_vi"],
        "description_vi": cfg["description_vi"].strip(),
        "weight_g": cfg["weight_g"],
        "dimensions_cm": cfg["dimensions_cm"],
        "skus": sku_listing_entries,
        "main_images": [str(p) for p in main_paths],
        "detail_images": [str(p) for p in detail_paths],
        "sku_images": [str(p) for p in sku_paths],
        "qa_contact_sheet": str(qa_path),
        "draft_only_policy": "SAVE AS DRAFT ONLY (stock=0, NEVER publish live until warehouse arrival confirmed)",
    }
    (out_root / "listing.json").write_text(json.dumps(listing, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ [V4 {slug}] DONE -> {len(main_paths)} Main + {len(detail_paths)} Detail + {len(sku_paths)} SKU | QA={qa_path}", flush=True)
    return listing


# ─── 3 PRIORITY-1 HERO LINK CONFIGS (100% DNA-LOCKED TO REAL 1688 ORDERS) ─────

N8_DNA = (
    "EXACT PRODUCT DNA LOCK (match reference photo 100%): "
    "Pure glossy PEARL-WHITE ergonomic smooth palm-sized oval/egg-shaped manual physical nano-glass hair eraser; "
    "top shell is pure smooth plain white ABS with ZERO text, ZERO 'KY' logo, ZERO print; "
    "bottom face is shimmering micro-etched frosted tempered nano-crystal glass surface. "
    "Purely manual non-electric tool (NO cords, NO buttons, NO LED screen, NO color retail box). "
)

N8_CFG = {
    "out_slug": "nano_hair_remover_kimcat_v4",
    "product_code": "#N8",
    "product_id": None,
    "model_code": "KIM CAT V12",
    "name_zh": "#N8 纳米玻璃无痛物理脱毛器（白色 OPP 实拍款）",
    "category_search_zh": "脱毛工具",
    "title_vi": "Dụng Cụ Tẩy Lông Thủy Tinh Nano V12 KIM CAT Tẩy Lông Tay Chân Nhẹ Nhàng Không Đau Rát Tái Sử Dụng",
    "weight_g": 66,
    "dimensions_cm": {"l": 11, "w": 7, "h": 4},
    "ref_plates": [REF_DIR / "nano_hair_remover_white_real.png"],
    "palette": {
        "dark": (18, 54, 86, 255),
        "med": (34, 118, 148, 255),
        "pill": (26, 108, 140, 240),
        "ring": (74, 170, 198, 255),
        "tint": (238, 249, 253),
        "ink": (34, 48, 64, 255),
        "accent_badge": (218, 62, 86, 255),
        "bg_page": (244, 250, 253, 255),
        "row_alt": (228, 244, 250, 255),
    },
    "plates": [
        ("raw_01_cover.png", (1000, 1000), "1:1",
         "High-end Korean/Vietnamese personal care studio editorial cover photograph on sunlit pale white marble vanity beside a folded clean white cotton towel and crystal water droplets. "
         f"{N8_DNA} Place TWO exact pure-white oval nano-glass hair erasers on the center-right (one showing the smooth pearl-white curved top shell, one angled slightly to showcase the shimmering micro-etched frosted nano-glass bottom face). Keep upper 24%, left 38%, and lower 18% airy and uncluttered for editorial typography. " + ZERO_TEXT_RULE),
        ("raw_02_compare.png", (1000, 1000), "1:1",
         "Clean vertical 50/50 split beauty skincare comparison photograph on a young Vietnamese woman's forearm/lower leg in natural bright daylight. "
         f"{N8_DNA} Left half shows realistic visible fine dark arm/leg hair and dull dry skin surface; Right half shows visibly silky smooth bright hair-free glowing skin with her hand gently gliding the exact pure-white oval nano-glass hair eraser in a soft circular motion. Generous bright uncluttered top 22% and bottom 20%. " + ZERO_TEXT_RULE),
        ("raw_03_macro.png", (1000, 1000), "1:1",
         "Ultra-sharp macro studio product photograph centered on pale icy marble showing ONE exact pure-white ergonomic oval nano-glass hair eraser angled neatly to reveal the ultra-fine frosted micro-etched nano-crystal glass texture and seamless smooth white ABS housing. Soft studio daylight, clean negative space top and bottom. " + ZERO_TEXT_RULE),
        ("raw_04_4scenes.png", (1000, 1000), "1:1",
         "Clean 2x2 photographic grid collage with crisp white dividers showing 4 authentic Vietnamese daily-use scenes of the exact pure-white oval nano-glass hair eraser. "
         f"{N8_DNA} Top-left: gently buffing smooth lower leg on sofa; Top-right: gently buffing forearm at bright vanity; Bottom-left: rinsing the frosted glass face effortlessly under clear running tap water; Bottom-right: slipping the compact white tool into a chic travel pouch. Bright airy daylight. " + ZERO_TEXT_RULE),
        ("raw_05_combo.png", (1000, 1000), "1:1",
         "Clean high-key commercial studio product lineup on pale white marble: left side displays ONE single pure-white oval nano-glass hair eraser; right side displays TWO identical pure-white oval nano-glass hair erasers neatly arranged side by side (one white shell up, one angled showing frosted nano-glass surface). Clean negative space upper 22% and lower 32%. " + ZERO_TEXT_RULE),
        ("raw_sku_single.png", (1000, 1000), "1:1",
         "Pure clean studio product photograph on pale icy-white seamless background: ONE single exact pure-white oval nano-glass hair eraser centered at a refined 3/4 angle with soft natural shadow filling 55% center of frame. "
         f"{N8_DNA} " + ZERO_TEXT_RULE),
    ],
    "m1": {
        "title_l1": "TẨY LÔNG THỦY TINH",
        "title_l2": "NANO VẬT LÝ KHÔNG ĐAU",
        "sub_pill": "MÀI MỊN LÔNG TAY CHÂN • KHÔNG DÙNG ĐIỆN • RỬA NƯỚC TÁI SỬ DỤNG",
        "bullets": [
            ("Kính Nano Khắc Vi Điểm", "Làm sạch lông nhẹ nhàng, hỗ trợ tẩy da chết"),
            ("Không Điện - Không Dao Cạo", "Hạn chế trầy xước, không cần thay lưỡi hay sạc"),
            ("Rửa Nước Sạch Trong 5 Giây", "Nhỏ gọn 66g, tiện mang đi du lịch mỗi ngày"),
        ],
        "card_ribbon": "MÃ KIM CAT V12 • BẢN TRẮNG",
        "card_line1": "DA MỊN MÀNG SAU VÀI VÒNG XOAY",
        "card_line2": "Kho Việt Nam • Giao Nhanh • Đóng Gói Kín Đáo",
        "disclaimer": "Lưu ý: Dụng cụ vật lý thủ công, xoa tròn nhẹ tay, không dùng cho vùng da trầy xước",
    },
    "m2": {
        "title": "KHÁC BIỆT RÕ RỆT CHỈ SAU VÀI PHÚT",
        "sub_pill": "XOA TRÒN NHẸ NHÀNG TRÊN DA ẨM HOẶC KHÔ • KHÔNG LO ĐAU RÁT NHƯ WAX",
        "before_badge": "TRƯỚC KHI DÙNG",
        "after_badge": "SAU KHI DÙNG V12",
        "before_lines": ["Lông tay chân mọc rậm, da sần xỉn màu", "Dao cạo dễ trầy xước, mọc lại cứng rát"],
        "after_lines": ["Bề mặt da mịn thoáng, sáng đều màu hơn", "Êm ái không đau rát, tiết kiệm tái sử dụng"],
    },
    "m3": {
        "title": "BỀ MẶT KÍNH NANO VI ĐIỂM & VỎ CẦM ÔM TAY",
        "sub_pill": "GIA CÔNG KÍNH CƯỜNG LỰC MỊN ĐỀU • THIẾT KẾ GỌN LÒNG BÀN TAY",
        "callouts": [
            ("1. Mặt Kính Nano Khắc Mịn", "Hàng nghìn vi điểm siêu mịn giúp cuốn sạch lông", "và lớp tế bào chết nhẹ nhàng không rát da"),
            ("2. Vỏ ABS Trắng Bóng Công Thái Học", "Bo cong ôm lòng bàn tay, chống trượt khi tắm,", "bền bỉ chống nước, không cần sạc hay thay pin"),
        ],
    },
    "m4": {
        "title": "GỌN NHẸ ĐA NĂNG CHO MỌI NHU CẦU HẰNG NGÀY",
        "sub_pill": "DÙNG CHO TAY, CHÂN, LƯNG • KHÔNG DÙNG CHO VÙNG DA MẶT MỎNG NHẠY CẢM",
        "tags": ["1. Làm Mịn Lông Chân", "2. Làm Mịn Lông Tay", "3. Rửa Sạch Dưới Vòi Nước", "4. Gọn Nhẹ Bỏ Túi Du Lịch"],
    },
    "m5_steps": {
        "sub_pill": "NÊN LÀM ẨM DA BẰNG NƯỚC ẤM TRƯỚC KHI XOA ĐỂ ĐẠT ĐỘ ÊM MỊN TỐT NHẤT",
        "steps": [
            ("BƯỚC 1", "Làm sạch và làm ẩm vùng da tay/chân bằng nước ấm (không cần bôi kem cạo)."),
            ("BƯỚC 2", "Đặt phẳng mặt kính nano lên da, xoa tròn nhẹ nhàng theo 1 chiều với lực vừa phải."),
            ("BƯỚC 3", "Rửa sạch da và mặt kính dưới vòi nước, lau khô và thoa thêm kem dưỡng ẩm."),
        ],
    },
    "specs": [
        ("Tên sản phẩm", "Dụng cụ tẩy lông thủy tinh Nano vật lý V12 KIM CAT"),
        ("Cơ chế hoạt động", "Thủ công 100% không dùng điện, không dùng pin, không lưỡi dao"),
        ("Chất liệu", "Vỏ nhựa ABS mịn bóng + Mặt kính cường lực khắc nano vi điểm"),
        ("Màu sắc & Đóng gói", "Màu trắng ngọc tinh tế • Túi OPP đóng gói chống sốc kín đáo"),
        ("Kích thước & Trọng lượng", "Khoảng 10.5 x 6.5 x 3.5 cm • Siêu nhẹ ~66g"),
        ("Vùng da khuyến nghị", "Cánh tay, cẳng chân, mu bàn chân (tránh da mặt mỏng/vết thương hở)"),
    ],
    "m7_combo": {
        "title": "CHỌN PHÂN LOẠI PHÙ HỢP NHU CẦU",
        "sub_pill": "MỖI CHIẾC TÁI SỬ DỤNG NHIỀU LẦN • COMBO 2 CÁI TIẾT KIỆM HƠN CHO GIA ĐÌNH",
        "tiers": [
            {"name": "1 CÁI (TRẮNG)", "highlight": "Dùng Cá Nhân Gọn Nhẹ", "desc": "Trải nghiệm êm mịn, bỏ túi tiện lợi", "hot": False},
            {"name": "COMBO 2 CÁI", "highlight": "Tiết Kiệm Chi Phí Hơn", "desc": "1 cái phòng tắm + 1 cái mang du lịch", "hot": True},
        ],
    },
    "d1": {
        "title": "BÍ QUYẾT LÀN DA TAY CHÂN MỊN THOÁNG TẠI NHÀ",
        "sub": "KHÔNG ĐAU RÁT NHƯ WAX • KHÔNG LO CẮT XƯỚC NHƯ DAO CẠO",
        "card_title": "VÌ SAO CHỊ EM ƯA CHUỘNG DỤNG CỤ TẨY LÔNG NANO V12?",
        "bullets": [
            "Công nghệ mặt kính khắc vi điểm vật lý giúp làm sạch lông tay chân nhanh gọn, êm ái.",
            "Không cần sạc điện, không cần kem tẩy mùi hắc, không tốn tiền mua lưỡi thay thế.",
            "Xả nước sạch bóng trong vài giây, nhỏ gọn dễ mang theo khi đi biển hoặc công tác.",
        ],
    },
    "skus": [
        {
            "sku_code": "KC-N8-WHT1",
            "file_slug": "1_cai_trang",
            "raw_plate": "raw_sku_single.png",
            "variant_vi": "1 Cái (Trắng - Gọn Nhẹ)",
            "retail_price_vnd": 64000,
            "badge_top": "PHÂN LOẠI: 1 CÁI (MÀU TRẮNG)",
            "sub_bottom": "Kính Nano Khắc Vi Điểm • Thủ Công Không Điện • Gọn Nhẹ 66g",
        },
        {
            "sku_code": "KC-N8-WHT2",
            "file_slug": "combo_2_cai",
            "raw_plate": "raw_05_combo.png",
            "crop_frac": (0.43, 0.22, 0.99, 0.80),
            "variant_vi": "Combo 2 Cái (Tiết Kiệm - Nên mua)",
            "retail_price_vnd": 107000,
            "badge_top": "COMBO 2 CÁI (TIẾT KIỆM - NÊN MUA)",
            "sub_bottom": "Bộ 2 Chiếc Màu Trắng • Tiện Để Nhà & Mang Đi Du Lịch",
        },
    ],
    "description_vi": """✨ ĐIỂM NỔI BẬT CỦA DỤNG CỤ TẨY LÔNG THỦY TINH NANO V12 KIM CAT
• Công nghệ kính cường lực khắc nano vi điểm giúp làm sạch lông tay, lông chân nhẹ nhàng theo cơ chế vật lý, đồng thời hỗ trợ lấy đi lớp tế bào chết sần sùi.
• An toàn tuyệt đối: 100% thủ công không dùng điện, không dùng pin, không lưỡi dao sắc bén gây trầy xước.
• Thiết kế bo cong công thái học màu trắng bóng tinh tế, cầm chắc gọn trong lòng bàn tay (~66g).
• Dễ vệ sinh & tái sử dụng nhiều lần: Chỉ cần rửa sạch dưới vòi nước sau mỗi lần dùng và để khô ráo.

📦 PHÂN LOẠI SẢN PHẨM (GIAO ĐÚNG MẪU TRẮNG NHƯ HÌNH)
• 1 Cái (Trắng - Gọn Nhẹ): 1 dụng cụ tẩy lông thủy tinh nano màu trắng.
• Combo 2 Cái (Tiết Kiệm - Nên mua): Bộ 2 dụng cụ màu trắng tiết kiệm hơn (1 để nhà, 1 mang du lịch).

💡 HƯỚNG DẪN SỬ DỤNG ĐÚNG CÁCH
1. Làm sạch và làm ẩm nhẹ vùng da tay/chân bằng nước ấm trước khi dùng.
2. Đặt phẳng mặt kính nano lên da, xoa tròn nhẹ nhàng với lực vừa phải (không chà mạnh quá lâu tại 1 điểm).
3. Rửa sạch da và dụng cụ với nước sạch, lau khô rồi thoa kem dưỡng ẩm làm dịu da.
* Lưu ý: Khuyên dùng cho vùng da tay, chân, lưng. Không dùng lên vùng da mặt mỏng nhạy cảm hoặc vùng da đang có vết thương hở.

🛡️ CAM KẾT TỪ SHOP KIM CÁT TÂM ĐIỆN
• Đóng gói cẩn thận, kín đáo, kiểm tra đúng số lượng trước khi gửi.
• Hỗ trợ đổi trả theo đúng chính sách TikTok Shop (vui lòng quay video mở hộp khi nhận hàng).""",
}


# ─── #04 PURE SOLID WATERPROOF PU LOTION APPLICATOR (ZERO SMILEY FACE!) ──────

PU04_DNA = (
    "CRITICAL EXACT PRODUCT DNA LOCK (match reference photo 100%): "
    "PLAIN PURE SOLID-COLOR smooth matte teardrop/waterdrop-shaped waterproof PU body-lotion applicator pad "
    "(about 15x10cm palm size) with a wide BLACK horizontal elastic ribbon hand strap sewn across the back. "
    "ABSOLUTELY PLAIN SOLID SMOOTH SURFACE — ZERO smiley face, ZERO sunglasses, ZERO cartoon eyes, ZERO mouth, "
    "ZERO illustration, ZERO printed graphic, ZERO brand logo, ZERO printed retail pouch! "
    "Colors strictly: vibrant lemon yellow, berry red, and fresh leaf green. "
)

PU04_CFG = {
    "out_slug": "pu_lotion_kimcat_v4",
    "product_code": "#04",
    "product_id": "1739046736000812430",
    "model_code": "KIM CAT P04",
    "name_zh": "#04 纯色无图案防水 PU 身体乳/防晒涂抹扑（黄/红/绿 OPP 实拍款）",
    "category_search_zh": "化妆海绵",
    "title_vi": "Mút PU Thoa Kem Dưỡng Thể Chống Thấm P04 KIM CAT Tán Kem Chống Nắng Đều Mịn Không Bết Dính Tay Có Dây Đeo",
    "weight_g": 28,
    "dimensions_cm": {"l": 16, "w": 11, "h": 2},
    "ref_plates": [REF_DIR / "pu_lotion_solid_yellow_real.png"],
    "palette": {
        "dark": (118, 52, 22, 255),
        "med": (196, 98, 36, 255),
        "pill": (176, 84, 30, 240),
        "ring": (232, 154, 78, 255),
        "tint": (255, 248, 240),
        "ink": (48, 38, 32, 255),
        "accent_badge": (214, 58, 76, 255),
        "bg_page": (254, 250, 245, 255),
        "row_alt": (252, 242, 230, 255),
    },
    "plates": [
        ("raw_01_cover.png", (1000, 1000), "1:1",
         "High-end sunlit Vietnamese skincare editorial cover photograph on warm pale cream travertine stone vanity with a small silky dollop of white body lotion and an unbranded frosted lotion bottle softly blurred behind. "
         f"{PU04_DNA} Feature THREE plain solid-color teardrop waterproof PU pads neatly arranged on center-right (one lemon-yellow, one berry-red, one fresh leaf-green; angle one slightly to show the sturdy wide black horizontal elastic hand strap on back). Keep upper 24%, left 38%, and bottom 18% clean and uncluttered. " + ZERO_TEXT_RULE),
        ("raw_02_compare.png", (1000, 1000), "1:1",
         "Clean vertical 50/50 split Vietnamese body-skincare comparison photograph in natural daylight. "
         f"{PU04_DNA} Left half: spreading white body sunscreen/lotion with bare fingers leaving messy sticky white lotion residue on palm and patchy uneven white streaks on arm; Right half: young Vietnamese woman slipping fingers neatly under the black elastic hand strap of ONE PLAIN SOLID LEMON-YELLOW teardrop waterproof PU pad smoothly gliding even glowing lotion onto her forearm with 100% clean dry fingers. Uncluttered top 22% and bottom 20%. " + ZERO_TEXT_RULE),
        ("raw_03_macro.png", (1000, 1000), "1:1",
         "Ultra-sharp commercial studio macro close-up on warm pale cream stone showing TWO exact PLAIN SOLID-COLOR teardrop waterproof PU pads: front pad (lemon yellow) showing the ultra-smooth non-absorbent matte hydrophobic PU skin with a pearly bead of white body lotion resting neatly on top without soaking in; back pad angled showing the sturdy wide BLACK elastic ribbon hand strap and clean seam edge. "
         f"{PU04_DNA} Generous negative space top and bottom. " + ZERO_TEXT_RULE),
        ("raw_04_4scenes.png", (1000, 1000), "1:1",
         "Clean 2x2 photographic grid collage with crisp white dividers showing 4 practical daily body-care uses of the exact PLAIN SOLID-COLOR teardrop waterproof PU pads (lemon yellow, berry red, leaf green). "
         f"{PU04_DNA} Top-left: spreading body whitening lotion smoothly on legs/arms; Top-right: applying body sunscreen evenly before outdoor sun; Bottom-left: gently blending tone-up cream on shoulders and neck using the tapered tip; Bottom-right: rinsing lotion off the waterproof PU surface cleanly under running tap water in seconds. " + ZERO_TEXT_RULE),
        ("raw_05_combo.png", (1000, 1000), "1:1",
         "Clean high-key studio tabletop product display on warm pale cream marble showing the complete 3-color lineup of the exact PLAIN SOLID-COLOR teardrop waterproof PU lotion pads: ONE lemon-yellow pad, ONE berry-red pad, ONE fresh leaf-green pad cleanly spaced side by side (one slightly angled showing the wide black elastic strap). "
         f"{PU04_DNA} Clean negative space upper 22% and lower 32%. " + ZERO_TEXT_RULE),
        ("raw_sku_vang.png", (1000, 1000), "1:1",
         "Pure clean studio hero shot on pale warm cream seamless backdrop: ONE single PLAIN SOLID LEMON-YELLOW teardrop waterproof PU lotion pad centered at a clean 3/4 angle with soft shadow, filling 55% center of frame. "
         f"{PU04_DNA} " + ZERO_TEXT_RULE),
        ("raw_sku_do.png", (1000, 1000), "1:1",
         "Pure clean studio hero shot on pale blush-cream seamless backdrop: ONE single PLAIN SOLID BERRY-RED teardrop waterproof PU lotion pad matching the exact reference teardrop shape and smooth texture (with wide black elastic strap subtly visible), centered at a clean 3/4 angle filling 55% center of frame. "
         f"{PU04_DNA} " + ZERO_TEXT_RULE),
        ("raw_sku_xanh.png", (1000, 1000), "1:1",
         "Pure clean studio hero shot on pale mint-cream seamless backdrop: ONE single PLAIN SOLID FRESH LEAF-GREEN teardrop waterproof PU lotion pad matching the exact reference teardrop shape and smooth texture (with wide black elastic strap subtly visible), centered at a clean 3/4 angle filling 55% center of frame. "
         f"{PU04_DNA} " + ZERO_TEXT_RULE),
    ],
    "m1": {
        "title_l1": "MÚT PU THOA KEM BODY",
        "title_l2": "CHỐNG THẤM KHÔNG HÚT KEM",
        "sub_pill": "TÁN KEM CHỐNG NẮNG & DƯỠNG THỂ ĐỀU MỊN • SẠCH TAY KHÔNG BẾT DÍNH",
        "bullets": [
            ("Bề Mặt PU Chống Thấm Mịn", "Không hút ngược kem dưỡng, tiết kiệm mỹ phẩm"),
            ("Quai Thun Đen Co Giãn Chắc", "Luồn tay gọn gàng, ngón tay sạch khô ráo"),
            ("Dáng Giọt Nước 10x15cm", "Đầu nhọn dễ tán vùng cổ, vai, khuỷu tay"),
        ],
        "card_ribbon": "MÃ KIM CAT P04 • BẢN TRƠN",
        "card_line1": "3 MÀU TRƠN: VÀNG • ĐỎ • XANH",
        "card_line2": "Dễ Rửa Nước • Tái Sử Dụng Lâu Bền",
        "disclaimer": "Lưu ý: Sản phẩm là bản PU màu trơn tối giản (không in hình), có quai thun đen mặt sau",
    },
    "m2": {
        "title": "TẠM BIỆT CẢNH BẾT DÍNH BÀN TAY KHI BÔI KEM",
        "sub_pill": "TÁN ĐỀU MỎNG MỊN KHÔNG VỆT TRẮNG • TIẾT KIỆM KEM DƯỠNG THỂ MỖI NGÀY",
        "before_badge": "THOA BẰNG TAY KHÔNG",
        "after_badge": "DÙNG MÚT PU P04",
        "before_lines": ["Kem dính bết lòng bàn tay, phải đi rửa lại", "Kem chống nắng dễ bết vệt trắng không đều"],
        "after_lines": ["Tay sạch khô ráo 100%, không bám kem dính", "Tán mỏng mịn đều tông, không hút ngược kem"],
    },
    "m3": {
        "title": "CHẤT LIỆU PU MỊN CHỐNG THẤM & QUAI THUN CHẮC CHẮN",
        "sub_pill": "KHÔNG HÚT NGƯỢC KEM NHƯ BÔNG MÚT THƯỜNG • XẢ NƯỚC SẠCH TRONG 5 GIÂY",
        "callouts": [
            ("1. Lớp PU Chống Thấm Êm Mịn", "Bề mặt trơn mịn không rỗ khí, giữ trọn lượng kem", "trên bề mặt da giúp tán đều, siêu tiết kiệm kem"),
            ("2. Quai Thun Đen Ôm Chắc Tay", "Dây đeo bản rộng co giãn êm ái không siết tay,", "cố định miếng mút chắc chắn khi thoa toàn thân"),
        ],
    },
    "m4": {
        "title": "ĐA CÔNG DỤNG CHO SKINCARE BODY HẰNG NGÀY",
        "sub_pill": "DÙNG CHO KEM DƯỠNG THỂ • KEM CHỐNG NẮNG • KEM NÂNG TÔNG BODY",
        "tags": ["1. Thoa Kem Dưỡng Thể", "2. Tán Kem Chống Nắng", "3. Đầu Nhọn Tán Cổ & Vai", "4. Rửa Nước Sạch Nhanh"],
    },
    "m5_steps": {
        "sub_pill": "KHÔNG CẦN LÀM ẨM MÚT • THOA TRỰC TIẾP KHÔ RÁO, VỆ SINH CỰC NHANH",
        "steps": [
            ("BƯỚC 1", "Luồn 3-4 ngón tay vào quai thun đen co giãn phía sau miếng mút PU."),
            ("BƯỚC 2", "Lấy kem chống nắng hoặc sữa dưỡng thể lên mặt PU rồi tán đều khắp tay, chân, cổ."),
            ("BƯỚC 3", "Rửa sạch mặt mút dưới vòi nước (hoặc lau khăn ẩm) rồi phơi nơi thoáng mát."),
        ],
    },
    "specs": [
        ("Tên sản phẩm", "Mút PU thoa kem dưỡng thể chống thấm P04 KIM CAT (bản trơn)"),
        ("Chất liệu", "Lớp bề mặt PU mịn chống thấm + lõi đệm êm + quai thun đen co giãn"),
        ("Thiết kế", "Dáng giọt nước màu trơn tối giản (không in hình), đầu thuôn dễ tán góc"),
        ("Màu sắc", "3 màu trơn nổi bật: Vàng Chanh / Đỏ Hồng / Xanh Lá"),
        ("Kích thước & Đóng gói", "Khoảng 10 x 15 cm vừa bàn tay • Đóng gói túi OPP sạch sẽ"),
        ("Công dụng", "Tán kem dưỡng thể, kem chống nắng body, kem nâng tông không dính tay"),
    ],
    "m7_combo": {
        "title": "CHỌN MÀU LẺ HOẶC SET 3 MÀU TIẾT KIỆM",
        "sub_pill": "PHÂN RIÊNG 1 MIẾNG THOA CHỐNG NẮNG + 1 MIẾNG THOA DƯỠNG THỂ CỰC TIỆN",
        "tiers": [
            {"name": "1 MIẾNG LẺ", "highlight": "Vàng / Đỏ / Xanh", "desc": "Chọn đúng màu yêu thích", "hot": False},
            {"name": "COMBO 2 MIẾNG", "highlight": "2 Màu Tiết Kiệm", "desc": "Tách riêng chống nắng & dưỡng", "hot": False},
            {"name": "SET 3 MÀU", "highlight": "Đủ Vàng + Đỏ + Xanh", "desc": "Kinh tế nhất cho cả nhà", "hot": True},
        ],
    },
    "d1": {
        "title": "THOA KEM BODY & CHỐNG NẮNG KHÔNG BẾT DÍNH TAY",
        "sub": "MÚT PU CHỐNG THẤM MÀU TRƠN TỐI GIẢN • TÁN ĐỀU MỊN KHÔNG HAO KEM",
        "card_title": "ƯU ĐIỂM VƯỢT TRỘI CỦA MÚT PU CHỐNG THẤM P04 KIM CAT",
        "bullets": [
            "Không hút ngược kem vào lõi như bông mút thông thường, tiết kiệm tối đa kem dưỡng & chống nắng.",
            "Thiết kế quai thun đen bản rộng ôm chắc tay, thoa kem toàn thân nhanh gọn mà bàn tay vẫn sạch khô.",
            "Bản màu trơn tối giản sang sạch, rửa sạch dưới vòi nước chỉ vài giây và tái sử dụng bền lâu.",
        ],
    },
    "skus": [
        {
            "sku_code": "KC-PU-YL1",
            "file_slug": "1_mieng_vang",
            "raw_plate": "raw_sku_vang.png",
            "variant_vi": "1 Miếng - Vàng Chanh",
            "retail_price_vnd": 64000,
            "badge_top": "1 MIẾNG - MÀU VÀNG CHANH (TRƠN)",
            "sub_bottom": "PU Chống Thấm Không Hút Kem • Quai Thun Đen Chắc Chắn",
        },
        {
            "sku_code": "KC-PU-RD1",
            "file_slug": "1_mieng_do",
            "raw_plate": "raw_sku_do.png",
            "variant_vi": "1 Miếng - Đỏ Hồng",
            "retail_price_vnd": 64000,
            "badge_top": "1 MIẾNG - MÀU ĐỎ HỒNG (TRƠN)",
            "sub_bottom": "PU Chống Thấm Không Hút Kem • Quai Thun Đen Chắc Chắn",
        },
        {
            "sku_code": "KC-PU-GN1",
            "file_slug": "1_mieng_xanh",
            "raw_plate": "raw_sku_xanh.png",
            "variant_vi": "1 Miếng - Xanh Lá",
            "retail_price_vnd": 64000,
            "badge_top": "1 MIẾNG - MÀU XANH LÁ (TRƠN)",
            "sub_bottom": "PU Chống Thấm Không Hút Kem • Quai Thun Đen Chắc Chắn",
        },
        {
            "sku_code": "KC-PU-MX2",
            "file_slug": "combo_2_mieng",
            "raw_plate": "raw_05_combo.png",
            "crop_frac": (0.01, 0.16, 0.67, 0.84),
            "variant_vi": "Combo 2 Miếng (2 Màu Tiết Kiệm)",
            "retail_price_vnd": 107000,
            "badge_top": "COMBO 2 MIẾNG (2 MÀU TIẾT KIỆM)",
            "sub_bottom": "Phân Riêng 1 Miếng Chống Nắng & 1 Miếng Kem Dưỡng Thể",
        },
        {
            "sku_code": "KC-PU-MX3",
            "file_slug": "set_3_mau",
            "raw_plate": "raw_05_combo.png",
            "variant_vi": "Set 3 Màu (Vàng + Đỏ + Xanh - Nên mua)",
            "retail_price_vnd": 150000,
            "badge_top": "SET 3 MÀU ĐỦ BỘ (TIẾT KIỆM - NÊN MUA)",
            "sub_bottom": "Đủ 3 Màu Vàng Chanh + Đỏ Hồng + Xanh Lá • Kinh Tế Nhất",
        },
    ],
    "description_vi": """✨ ĐIỂM NỔI BẬT CỦA MÚT PU THOA KEM DƯỠNG THỂ CHỐNG THẤM P04 KIM CAT
• Bề mặt PU láng mịn chống thấm tuyệt đối: Không hút ngược sữa dưỡng thể hay kem chống nắng vào bên trong, giúp tiết kiệm mỹ phẩm và tán đều mỏng mịn không vệt trắng.
• Thiết kế bản màu trơn tối giản (không in họa tiết), dáng giọt nước (~10 x 15 cm) vừa bàn tay, đầu nhọn dễ tán vùng cổ, vai, khuỷu tay và toàn thân.
• Quai thun đen bản rộng co giãn mặt sau ôm chắc bàn tay, giữ tay luôn sạch sẽ, không bết dính khi thoa kem.
• Cực kỳ dễ vệ sinh: Chỉ cần rửa nhẹ dưới vòi nước sạch hoặc lau khăn ẩm là sạch bóng, nhanh khô, tái sử dụng lâu dài.

📦 PHÂN LOẠI SẢN PHẨM (BẢN MÀU TRƠN KHÔNG IN HÌNH)
• 1 Miếng - Vàng Chanh / Đỏ Hồng / Xanh Lá: 1 miếng mút PU chống thấm màu trơn theo màu chọn.
• Combo 2 Miếng (2 Màu Tiết Kiệm): 2 miếng khác màu tiện phân riêng kem chống nắng và kem dưỡng thể.
• Set 3 Màu (Vàng + Đỏ + Xanh - Nên mua): Trọn bộ 3 màu tiết kiệm nhất.

💡 HƯỚNG DẪN SỬ DỤNG
1. Luồn ngón tay qua quai thun đen phía sau miếng mút.
2. Cho kem chống nắng hoặc sữa dưỡng thể lên mặt PU, tán đều nhẹ nhàng lên vùng da cần chăm sóc.
3. Rửa sạch mặt mút bằng nước sạch sau khi dùng và để nơi khô thoáng.

🛡️ CAM KẾT TỪ SHOP KIM CÁT TÂM ĐIỆN
• Giao đúng bản PU màu trơn, đúng màu và số lượng khách đặt.
• Hỗ trợ đổi trả theo chính sách TikTok Shop (vui lòng quay video mở hộp khi nhận hàng).""",
}


# ─── #06 SMOKY GREY DUAL-LAYER VOLUME COMB (REUSES VERIFIED raw_01..05!) ───────

C06_DNA = (
    "EXACT PRODUCT DNA LOCK (match reference photo 100%): "
    "Translucent smoky-grey curved ergonomic solid back hairbrush comb with staggered dual-layer matte BLACK round-tip massage bristles. "
    "NO brand logo, NO text on comb handle. "
)

C06_CFG = {
    "out_slug": "volume_comb_kimcat_v4",
    "product_code": "#06",
    "product_id": "1739046694427854222",
    "model_code": "KIM CAT C06",
    "name_zh": "#06 透灰双层分层高颅顶魔力梳（盒装实拍款）",
    "category_search_zh": "梳子",
    "title_vi": "Lược Tạo Phồng Chân Tóc Lưng Cong Răng Phân Tầng C06 KIM CAT Chải Mượt Giảm Rối Tóc Khô Ướt Xám Trong Mờ",
    "weight_g": 45,
    "dimensions_cm": {"l": 23, "w": 7, "h": 4},
    "ref_plates": [REF_DIR / "volume_comb_grey_ref.png"],
    "copy_raw_plates": {
        "raw_01_cover.png": V3_COMB_RAW / "raw_01.png",
        "raw_02_compare.png": V3_COMB_RAW / "raw_02.png",
        "raw_03_macro.png": V3_COMB_RAW / "raw_03.png",
        "raw_04_4scenes.png": V3_COMB_RAW / "raw_04.png",
        "raw_05_combo.png": V3_COMB_RAW / "raw_05.png",
    },
    "plates": [
        ("raw_06_set3.png", (1000, 1000), "1:1",
         "Clean high-key luxury studio flatlay on pale marble countertop neatly displaying THREE identical translucent smoky-grey curved ergonomic hairbrushes with staggered black round-tip teeth arranged fanned neatly side-by-side. "
         f"{C06_DNA} Bright minimalist studio lighting, clean negative space top and bottom. " + ZERO_TEXT_RULE),
        ("raw_sku_single.png", (1000, 1000), "1:1",
         "Pure clean studio hero shot on pale off-white seamless surface: ONE single translucent smoky-grey curved hairbrush with staggered black round-tip massage teeth centered upright at a clean angle, filling 58% center of frame. "
         f"{C06_DNA} " + ZERO_TEXT_RULE),
    ],
    "palette": {
        "dark": (36, 44, 56, 255),
        "med": (82, 96, 114, 255),
        "pill": (52, 62, 78, 240),
        "ring": (132, 146, 166, 255),
        "tint": (242, 244, 248),
        "ink": (40, 46, 56, 255),
        "accent_badge": (208, 62, 82, 255),
        "bg_page": (246, 247, 250, 255),
        "row_alt": (234, 238, 245, 255),
    },
    "m1": {
        "title_l1": "LƯỢC TẠO PHỒNG CHÂN TÓC",
        "title_l2": "LƯNG CONG • RĂNG PHÂN TẦNG",
        "sub_pill": "XÁM TRONG MỜ SANG TRỌNG • GỠ RỐI TÓC KHÔ ƯỚT • MASSAGE DA ĐẦU ÊM ÁI",
        "bullets": [
            ("Răng Đen Cao Thấp Xen Kẽ", "Gỡ rối tóc mượt mà, hạn chế kéo đau đứt tóc"),
            ("Lưng Cong Ôm Sát Da Đầu", "Nâng phồng chân tóc đỉnh đầu & mái bồng bềnh"),
            ("Đầu Răng Bo Tròn Êm Ái", "Chải massage thư giãn, rửa nước sạch nhanh"),
        ],
        "card_ribbon": "MÃ KIM CAT C06 • XÁM TRONG MỜ",
        "card_line1": "TÓC BỒNG BỀNH TỰ NHIÊN MỖI SÁNG",
        "card_line2": "Hộp Riêng Chỉn Chu • Chống Nước Bền Đẹp",
        "disclaimer": "Lưu ý: Màu xám khói trong mờ nguyên khối, răng đen cao thấp đầu bo tròn",
    },
    "m2": {
        "title": "NÂNG PHỒNG CHÂN TÓC TỰ NHIÊN • CHẢI MƯỢT KHÔNG RỐI",
        "sub_pill": "TẠM BIỆT TÓC BẾT XẸP SÁT DA ĐẦU CHỈ VỚI VÀI ĐƯỜNG CHẢI",
        "before_badge": "TRƯỚC KHI CHẢI",
        "after_badge": "SAU KHI CHẢI C06",
        "before_lines": ["Tóc đỉnh đầu bết xẹp, mặt trông kém thanh thoát", "Lược thường dễ giật rối, rụng tóc khi chải ướt"],
        "after_lines": ["Chân tóc nâng phồng bồng bềnh tự nhiên", "Gỡ rối nhẹ êm từ ngọn đến chân tóc"],
    },
    "m3": {
        "title": "THIẾT KẾ RĂNG PHÂN TẦNG & LƯNG CONG CÔNG THÁI HỌC",
        "sub_pill": "NHỰA XÁM TRONG MỜ NGUYÊN KHỐI CHỐNG NƯỚC • RĂNG ĐÀN HỒI DẺO DAI",
        "callouts": [
            ("1. Hệ Răng Đen Cao Thấp Xen Kẽ", "Chải tơi từng lớp tóc dày & mỏng dễ dàng,", "đầu răng bo tròn êm ái không gây rát da đầu"),
            ("2. Thân Lược Lưng Cong Xám Trong Mờ", "Ôm sát đường cong da đầu, nhẹ tay dễ cầm,", "chống nước rửa sạch cực nhanh trong phòng tắm"),
        ],
    },
    "m4": {
        "title": "ĐA NĂNG CHO MỌI KIỂU TÓC HẰNG NGÀY",
        "sub_pill": "TÓC THẲNG • TÓC XOĂN • TÓC ƯỚT SAU KHI GỘI • TẠO PHỒNG CHÂN TÓC",
        "tags": ["1. Gỡ Rối Nhẹ Không Đau", "2. Nâng Phồng Chân Tóc", "3. Massage Thư Giãn Da Đầu", "4. Rửa Nước Sạch Dễ Dàng"],
    },
    "m5_steps": {
        "sub_pill": "KẾT HỢP SẤY NHẸ 5–10 GIÂY GIÚP GIỮ ĐỘ PHỒNG CHÂN TÓC LÂU HƠN",
        "steps": [
            ("BƯỚC 1", "Chải gỡ rối nhẹ nhàng từ phần ngọn tóc lên dần thân tóc và chân tóc."),
            ("BƯỚC 2", "Đặt mặt răng lược sát đường ngôi, đẩy nhẹ ngược lên và sấy ấm 5–10 giây để tạo phồng."),
            ("BƯỚC 3", "Gỡ tóc thừa và xả nhanh dưới vòi nước sạch sau vài ngày sử dụng."),
        ],
    },
    "specs": [
        ("Tên sản phẩm", "Lược tạo phồng chân tóc lưng cong răng phân tầng C06 KIM CAT"),
        ("Màu sắc", "Thân nhựa xám khói trong mờ sang trọng + răng đen bo tròn"),
        ("Thiết kế răng", "Răng phân tầng cao thấp đàn hồi, gỡ rối êm cả tóc khô & ướt"),
        ("Thiết kế thân", "Lưng cong công thái học ôm da đầu, nguyên khối chống nước"),
        ("Kích thước & Đóng gói", "Khoảng 22.5 x 7 cm • Hộp riêng từng cây gọn đẹp"),
        ("Phù hợp", "Mọi chất tóc (tóc mỏng xẹp, tóc dày dễ rối, tóc uốn xoăn)"),
    ],
    "m7_combo": {
        "title": "CHỌN PHÂN LOẠI TIẾT KIỆM CHO CÁ NHÂN & GIA ĐÌNH",
        "sub_pill": "MỖI CÂY CÓ HỘP RIÊNG SẠCH ĐẸP • COMBO 2–3 CÂY TIẾT KIỆM HƠN HẲN",
        "tiers": [
            {"name": "1 CÂY LẺ", "highlight": "Xám Trong Mờ (Hộp Riêng)", "desc": "Gọn nhẹ dùng cá nhân", "hot": False},
            {"name": "COMBO 2 CÂY", "highlight": "Tiết Kiệm Hơn", "desc": "1 ở nhà + 1 bỏ túi đi làm", "hot": True},
            {"name": "BỘ 3 CÂY", "highlight": "Gia Đình Siêu Hời", "desc": "Dùng chung hoặc làm quà tặng", "hot": False},
        ],
    },
    "d1": {
        "title": "BÍ QUYẾT MÁI TÓC BỒNG BỀNH TỰ NHIÊN MỖI SÁNG",
        "sub": "LƯỢC LƯNG CONG XÁM TRONG MỜ • RĂNG CAO THẤP GỠ RỐI MƯỢT & NÂNG CHÂN TÓC",
        "card_title": "VÌ SAO CHỊ EM NÊN SỞ HỮU LƯỢC TẠO PHỒNG PHÂN TẦNG C06?",
        "bullets": [
            "Hệ răng đen cao thấp xen kẽ gỡ rối mượt cả tóc ướt sau gội mà không giật đau da đầu.",
            "Lưng lược uốn cong ôm sát da đầu, dễ dàng đẩy phồng chân tóc đỉnh đầu và tóc mái.",
            "Nhựa xám trong mờ nguyên khối sang trọng, chống nước tuyệt đối, dễ vệ sinh & bền đẹp.",
        ],
    },
    "skus": [
        {
            "sku_code": "KC-CB-GR1",
            "file_slug": "1_cay_xam",
            "raw_plate": "raw_sku_single.png",
            "variant_vi": "1 Cây (Xám Trong Mờ - Hộp Riêng)",
            "retail_price_vnd": 44000,
            "badge_top": "1 CÂY (XÁM TRONG MỜ • HỘP RIÊNG)",
            "sub_bottom": "Lưng Cong Ôm Da Đầu • Răng Đen Phân Tầng Cao Thấp",
        },
        {
            "sku_code": "KC-CB-GR2",
            "file_slug": "combo_2_cay",
            "raw_plate": "raw_05_combo.png",
            "crop_frac": (0.47, 0.14, 0.99, 0.86),
            "variant_vi": "Combo 2 Cây (Tiết Kiệm - Nên mua)",
            "retail_price_vnd": 75000,
            "badge_top": "COMBO 2 CÂY (TIẾT KIỆM - NÊN MUA)",
            "sub_bottom": "2 Cây Xám Trong Mờ Hộp Riêng • Tiện Dùng Nhà & Bỏ Túi",
        },
        {
            "sku_code": "KC-CB-GR3",
            "file_slug": "bo_3_cay",
            "raw_plate": "raw_06_set3.png",
            "variant_vi": "Bộ 3 Cây (Gia Đình Siêu Hời)",
            "retail_price_vnd": 105000,
            "badge_top": "BỘ 3 CÂY (GIA ĐÌNH SIÊU HỜI)",
            "sub_bottom": "3 Cây Xám Trong Mờ Hộp Riêng • Tiết Kiệm Tối Đa",
        },
    ],
    "description_vi": """✨ ĐIỂM NỔI BẬT CỦA LƯỢC TẠO PHỒNG CHÂN TÓC C06 KIM CAT
• Thiết kế lưng cong nguyên khối màu xám khói trong mờ sang trọng, ôm sát đường cong da đầu giúp nâng chân tóc tự nhiên.
• Hệ răng đen phân tầng cao thấp xen kẽ gỡ rối mượt mà cả tóc khô và tóc ướt, hạn chế kéo giật gây rụng tóc.
• Đầu răng bo tròn êm ái giúp massage thư giãn da đầu mỗi ngày.
• Chất liệu nhựa chống nước nguyên khối dễ rửa sạch, mỗi cây có hộp riêng gọn đẹp, tiện mang đi làm, đi học, du lịch.

📦 PHÂN LOẠI SẢN PHẨM
• 1 Cây (Xám Trong Mờ - Hộp Riêng): 1 lược lưng cong màu xám trong mờ răng đen.
• Combo 2 Cây (Tiết Kiệm - Nên mua): 2 cây hộp riêng (1 để nhà, 1 mang túi).
• Bộ 3 Cây (Gia Đình Siêu Hời): 3 cây hộp riêng tiết kiệm nhất cho gia đình.

💡 HƯỚNG DẪN SỬ DỤNG
1. Chải gỡ rối nhẹ từ phần đuôi tóc lên dần chân tóc.
2. Đặt lược sát đường ngôi, đẩy nhẹ ngược lên kết hợp sấy ấm 5–10 giây để giữ độ phồng chân tóc lâu hơn.
3. Gỡ tóc thừa và rửa sạch với nước ấm, để khô ráo.

🛡️ CAM KẾT TỪ SHOP KIM CÁT TÂM ĐIỆN
• Đóng gói chống sốc cẩn thận, kiểm tra đúng số lượng trước khi xuất kho.
• Hỗ trợ đổi trả theo chính sách TikTok Shop (vui lòng quay video mở hộp khi nhận hàng).""",
}


ALL_CFGS = {
    "n8": N8_CFG,
    "pu04": PU04_CFG,
    "c06": C06_CFG,
}


def main():
    ap = argparse.ArgumentParser(description="Build V4 Studio Kits for Batch-1 Priority-1 Hero Links (#N8, #04, #06)")
    ap.add_argument("--only", default="n8,pu04,c06", help="Comma-separated keys: n8,pu04,c06")
    ap.add_argument("--force", action="store_true", help="Force regenerate raw plates")
    args = ap.parse_args()
    keys = [k.strip().lower() for k in args.only.split(",") if k.strip()]
    results = {}
    for k in keys:
        if k not in ALL_CFGS:
            raise ValueError(f"Unknown key: {k}")
        results[k] = compose_v4_kit(ALL_CFGS[k], force_regen=args.force)
    print(json.dumps({k: v["qa_contact_sheet"] for k, v in results.items()}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
