#!/usr/bin/env python3
"""V3 Brand-Magazine Editorial Main + Detail + SKU Image Studio for `jackcao` Cross-Border Wave 1.

Strict V3 Aesthetic Pipeline:
  1. Product DNA Lock: Every raw plate is conditioned directly on the real 1688 reference photo
     stored in `ready_to_upload/_jackcao_wave1_refs/<slug>_ref_1.jpg`.
  2. ZERO-TEXT Photorealistic Editorial Raw Plates generated via Gemini (`gemini-3.1-flash-image`
     with automatic fallback to `gemini-2.5-flash-image`).
  3. Supersampled Pillow Brand-Magazine Vector + Vietnamese Unicode Composer (`Times New Roman Bold`
     + `Segoe UI`, ZERO Chinese text, ZERO garbled diacritics, strict bottom 18% TikTok safe-zone).
  4. Honest Cross-Border Trust Copy (`JACKCAO • HOME STUDIO`, NO false local warehouse claims!).
  5. Generates per product:
     - 5 Main Images (`images/main_01..05_v3_*.png`, 1000x1000)
     - 4 Vertical Detail Infographics (`detail_images/detail_01..04_v3_*.png`, 1000x1200)
     - Clean V3 SKU Variant Cards (`sku_images/sku_01..N_v3_*.png`, 1000x1000)
     - Visual QA Contact Sheet (`qa_contact_sheet.jpg`) for mandatory Antigravity audit!
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parent.parent
REF_DIR = ROOT / "tri_agent_hub/shared_files/ready_to_upload/_jackcao_wave1_refs"
OUT_BASE = ROOT / "tri_agent_hub/shared_files/ready_to_upload"


def _load_v3_helpers():
    sp = importlib.util.spec_from_file_location("v3c", ROOT / "engine/06c_v3_magazine_composer.py")
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return mod


H = _load_v3_helpers()
WHITE = (255, 255, 255, 255)
GOLD_ACCENT = (255, 232, 145, 255)


def _fit_font(font_name: str, text: str, max_sz: int, max_width: int, min_sz: int = 20):
    """Auto-shrink font cleanly until text fits strictly inside `max_width` px (ZERO edge clipping!)."""
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    for sz in range(max_sz, min_sz - 1, -2):
        f = H._font(font_name, sz)
        b = tmp.textbbox((0, 0), text, font=f)
        if (b[2] - b[0]) <= max_width:
            return f
    return H._font(font_name, min_sz)


def _compose_sku_card(raw_img_path: Path, out_path: Path, badge_top: str, sub_bottom: str, palette: dict) -> Path:
    """Compose a clean 1000x1000 V3 Brand-Magazine SKU Variant Card (zero Chinese text)."""
    C_DARK = palette["dark"]
    C_MED = palette["med"]
    C_RING = palette["ring"]
    C_TINT = palette["tint"]
    C_INK = palette["ink"]

    base = ImageOps.fit(Image.open(raw_img_path).convert("RGBA"), (1000, 1000), method=Image.Resampling.LANCZOS)
    H._draw_top_soft_vignette(base, h_px=165, tint=C_TINT)
    # Clean border frame
    d = ImageDraw.Draw(base)
    d.rounded_rectangle([18, 18, 982, 982], radius=28, outline=C_RING, width=4)
    # Top variant pill
    H._draw_shadow_rounded_rect(base, (90, 36, 910, 114), radius=38, fill=C_DARK, outline=WHITE, outline_w=3, shadow_alpha=45, shadow_blur=10)
    d = ImageDraw.Draw(base)
    f_sz = 30 if len(badge_top) <= 24 else 24
    d.text((500, 75), badge_top, font=H._font("segoeuib.ttf", f_sz), fill=WHITE, anchor="mm")
    # Bottom clean spec strip (above bottom edge)
    H._draw_shadow_rounded_rect(base, (120, 862, 880, 944), radius=24, fill=(255, 255, 255, 242), outline=C_MED, outline_w=3, shadow_alpha=40, shadow_blur=10)
    d = ImageDraw.Draw(base)
    d.text((500, 903), sub_bottom, font=H._font("segoeuib.ttf", 24), fill=C_DARK, anchor="mm")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    base.convert("RGB").save(out_path, format="PNG")
    return out_path


def _build_qa_contact_sheet(main_paths: list[Path], detail_paths: list[Path], sku_paths: list[Path], ref_path: Path, out_path: Path) -> Path:
    """Create a 3-row visual QA montage (Row 1: Ref + 5 Main | Row 2: 4 Detail | Row 3: SKUs) for Antigravity audit."""
    thumb_w, thumb_h = 300, 300
    cols = 6
    rows = 3
    canvas = Image.new("RGB", (cols * thumb_w + 40, rows * (thumb_h + 44) + 40), (244, 246, 250))
    draw = ImageDraw.Draw(canvas)
    f_lbl = H._font("segoeuib.ttf", 16)

    def _put(im_path: Path, r: int, c: int, label: str):
        if not im_path.exists():
            return
        im = ImageOps.contain(Image.open(im_path).convert("RGB"), (thumb_w - 16, thumb_h - 16))
        x0 = 20 + c * thumb_w + (thumb_w - im.width) // 2
        y0 = 20 + r * (thumb_h + 44) + 28 + (thumb_h - 16 - im.height) // 2
        canvas.paste(im, (x0, y0))
        draw.text((20 + c * thumb_w + thumb_w // 2, 20 + r * (thumb_h + 44) + 12), label, font=f_lbl, fill=(20, 32, 54), anchor="mm")

    _put(ref_path, 0, 0, "DNA REF (1688)")
    for idx, p in enumerate(main_paths[:5], 1):
        _put(p, 0, idx, f"MAIN {idx:02d}")
    for idx, p in enumerate(detail_paths[:4]):
        _put(p, 1, idx, f"DETAIL {idx+1:02d}")
    for idx, p in enumerate(sku_paths[:6]):
        _put(p, 2, idx, f"SKU {idx+1:02d}")

    canvas.save(out_path, format="JPEG", quality=88)
    return out_path


def compose_jackcao_v3_kit(cfg: dict, force_regen: bool = False) -> dict:
    """Generate DNA-locked ZERO-TEXT plates & compose full V3 Main (5) + Detail (4) + SKU cards + QA sheet."""
    slug = cfg["out_slug"]
    ref_imgs = [Path(p) for p in cfg["ref_plates"] if Path(p).exists()]
    if not ref_imgs:
        raise FileNotFoundError(f"No reference images found for {slug}: {cfg['ref_plates']}")

    out_root = OUT_BASE / slug
    raw_dir = out_root / "_raw_plates"
    main_dir = out_root / "images"
    detail_dir = out_root / "detail_images"
    sku_dir = out_root / "sku_images"
    for d in (raw_dir, main_dir, detail_dir, sku_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Step 1: Generate ZERO-TEXT editorial photography plates conditioned on real 1688 refs
    for fname, sz, ar, pr in cfg["plates"]:
        print(f"[V3 {slug}] Plate {fname} ({sz[0]}x{sz[1]})...", flush=True)
        H.gen_editorial_plate(ref_imgs, pr, raw_dir / fname, size=sz, aspect_ratio=ar, force=force_regen)

    # Palette
    pal = cfg["palette"]
    C_DARK, C_MED, C_PILL, C_RING, C_TINT = pal["dark"], pal["med"], pal["pill"], pal["ring"], pal["tint"]
    C_INK, C_ACCENT_BADGE, C_PRICE, C_BG_PAGE, C_ROW_ALT = pal["ink"], pal["accent_badge"], pal["price"], pal["bg_page"], pal["row_alt"]

    # ── MAIN 01: Brand-Magazine Flagship Cover (Strict Bottom 18% Safe Zone) ──
    m1 = Image.open(raw_dir / "raw_01_cover.png").convert("RGBA")
    H._draw_top_soft_vignette(m1, h_px=248, tint=C_TINT)
    H._draw_left_soft_veil(m1, w_px=380, y_start=210, y_end=808, tint=C_TINT)

    H._draw_shadow_rounded_rect(m1, (26, 24, 198, 76), radius=10, fill=(255, 255, 255, 238), outline=C_MED, outline_w=2, shadow_alpha=25, shadow_blur=6)
    d1 = ImageDraw.Draw(m1)
    d1.text((112, 41), "JACKCAO", font=H._font("timesbd.ttf", 22), fill=C_DARK, anchor="mm")
    d1.text((112, 63), cfg["brand_sub"], font=H._font("segoeuib.ttf", 11), fill=C_MED, anchor="mm")

    t_l1, t_l2 = cfg["m1"]["title_l1"], cfg["m1"]["title_l2"]
    f_t1 = _fit_font("timesbd.ttf", t_l1, cfg["m1"].get("t1_sz", 46), 700, 28)
    f_t2 = _fit_font("timesbd.ttf", t_l2, cfg["m1"].get("t2_sz", 46), 740, 28)
    H._draw_text_with_halo(m1, (535, 58), t_l1, font=f_t1, fill=C_DARK, halo_w=5, anchor="mm")
    tmp_d = ImageDraw.Draw(m1)
    b_t1 = tmp_d.textbbox((535, 58), t_l1, font=f_t1, anchor="mm")
    H._draw_4pt_star(m1, max(218, b_t1[0] - 26), 56, r=14, fill=C_RING)
    H._draw_4pt_star(m1, min(972, b_t1[2] + 26), 56, r=14, fill=C_RING)
    H._draw_text_with_halo(m1, (535, 118), t_l2, font=f_t2, fill=C_DARK, halo_w=5, anchor="mm")

    H._draw_shadow_rounded_rect(m1, (145, 154, 895, 194), radius=20, fill=C_PILL, outline=(255, 255, 255, 185), outline_w=2, shadow_alpha=40, shadow_blur=8)
    d1 = ImageDraw.Draw(m1)
    d1.text((520, 174), cfg["m1"]["sub_pill"], font=H._font("segoeuib.ttf", 16), fill=WHITE, anchor="mm")

    z1, z2 = cfg["m1"]["zoom1"], cfg["m1"]["zoom2"]
    H._paste_circular_zoom(m1, raw_dir / "raw_zoom_1.png", center=(104, 304), diameter=136, ring_color=C_RING)
    H._draw_shadow_rounded_rect(m1, (162, 248, 396, 358), radius=16, fill=(255, 255, 255, 238), outline=C_RING, outline_w=2, shadow_alpha=28, shadow_blur=8)
    d1 = ImageDraw.Draw(m1)
    d1.text((178, 260), z1["title"], font=H._font("segoeuib.ttf", 17), fill=C_DARK)
    for idx_l, ln in enumerate(z1["lines"]):
        d1.text((178, 288 + idx_l * 22), ln, font=H._font("segoeui.ttf", 15), fill=C_INK)

    H._paste_circular_zoom(m1, raw_dir / "raw_zoom_2.png", center=(104, 466), diameter=136, ring_color=C_RING)
    H._draw_shadow_rounded_rect(m1, (162, 410, 396, 520), radius=16, fill=(255, 255, 255, 238), outline=C_RING, outline_w=2, shadow_alpha=28, shadow_blur=8)
    d1 = ImageDraw.Draw(m1)
    d1.text((178, 422), z2["title"], font=H._font("segoeuib.ttf", 17), fill=C_DARK)
    for idx_l, ln in enumerate(z2["lines"]):
        d1.text((178, 450 + idx_l * 22), ln, font=H._font("segoeui.ttf", 15), fill=C_INK)

    by = 576
    for kind, btitle, bsub in cfg["m1"]["benefits"]:
        H._draw_minimal_badge_icon(m1, 64, by + 16, kind, color=C_DARK)
        H._draw_text_with_halo(m1, (98, by - 2), btitle, font=H._font("segoeuib.ttf", 17), fill=C_DARK, halo_w=3)
        H._draw_text_with_halo(m1, (98, by + 20), bsub, font=H._font("segoeui.ttf", 15), fill=C_INK, halo_w=2)
        by += 68

    px1, py1, px2, py2 = 572, 622, 974, 804
    H._draw_shadow_rounded_rect(m1, (px1, py1, px2, py2), radius=22, fill=(255, 255, 255, 246), outline=C_MED, outline_w=3, shadow_alpha=65, shadow_blur=14)
    H._draw_shadow_rounded_rect(m1, (px1 + 10, py1 + 10, px2 - 10, py1 + 48), radius=14, fill=C_DARK, shadow_alpha=0, shadow_blur=1)
    d1 = ImageDraw.Draw(m1)
    pc = cfg["m1"]["price_card"]
    d1.text(((px1 + px2) // 2, py1 + 29), pc["ribbon"], font=H._font("segoeuib.ttf", 17), fill=WHITE, anchor="mm")

    f_strike = H._font("segoeui.ttf", 17)
    lbl_pref = "Giá gốc "
    lbl_orig = pc["orig_price"]
    d1.text((px1 + 20, py1 + 60), lbl_pref + lbl_orig, font=f_strike, fill=(130, 130, 145, 255))
    b_pref = d1.textbbox((px1 + 20, py1 + 60), lbl_pref, font=f_strike)
    b_full = d1.textbbox((px1 + 20, py1 + 60), lbl_pref + lbl_orig, font=f_strike)
    mid_y = (b_full[1] + b_full[3]) // 2 + 1
    d1.line([(b_pref[2] - 2, mid_y), (b_full[2] + 2, mid_y)], fill=(215, 58, 92, 235), width=2)
    H._draw_shadow_rounded_rect(m1, (px1 + 214, py1 + 56, px2 - 16, py1 + 84), radius=12, fill=C_ACCENT_BADGE, shadow_alpha=0, shadow_blur=1)
    d1 = ImageDraw.Draw(m1)
    d1.text(((px1 + 214 + px2 - 16) // 2, py1 + 70), "SIÊU TIẾT KIỆM", font=H._font("segoeuib.ttf", 13), fill=WHITE, anchor="mm")

    d1.text((px1 + 20, py1 + 92), pc["hero_price"], font=H._font("timesbd.ttf", 46), fill=C_PRICE)
    d1.text((px1 + 220, py1 + 112), pc["hero_unit"], font=H._font("segoeuib.ttf", 19), fill=C_MED)
    d1.text(((px1 + px2) // 2, py1 + 162), pc["foot_line"], font=H._font("segoeuib.ttf", 13), fill=C_INK, anchor="mm")
    m1.convert("RGB").save(main_dir / "main_01_v3_magazine_cover.png")

    # ── MAIN 02: Structure / Material Macro Anatomy ──
    m2 = Image.open(raw_dir / "raw_02_macro.png").convert("RGBA")
    H._draw_top_soft_vignette(m2, h_px=220, tint=C_TINT)
    H._draw_text_with_halo(m2, (500, 62), cfg["m2"]["title"], font=_fit_font("timesbd.ttf", cfg["m2"]["title"], 42, 920, 24), fill=C_DARK, halo_w=5, anchor="mm")
    H._draw_shadow_rounded_rect(m2, (75, 100, 925, 140), radius=20, fill=C_PILL, shadow_alpha=35, shadow_blur=8)
    d2 = ImageDraw.Draw(m2)
    d2.text((500, 120), cfg["m2"]["sub_pill"], font=H._font("segoeuib.ttf", 16), fill=WHITE, anchor="mm")
    boxes_m2 = [(32, 180, 466, 292), (534, 180, 968, 292), (32, 704, 474, 816), (516, 704, 968, 816)]
    for box, (ct, l1, l2) in zip(boxes_m2, cfg["m2"]["callouts"]):
        H._draw_shadow_rounded_rect(m2, box, radius=18, fill=(255, 255, 255, 242), outline=C_RING, outline_w=2, shadow_alpha=40, shadow_blur=10)
        dd = ImageDraw.Draw(m2)
        dd.text((box[0] + 18, box[1] + 15), ct, font=H._font("segoeuib.ttf", 19), fill=C_DARK)
        dd.text((box[0] + 18, box[1] + 47), l1, font=H._font("segoeui.ttf", 16), fill=C_INK)
        dd.text((box[0] + 18, box[1] + 72), l2, font=H._font("segoeui.ttf", 16), fill=C_INK)
    m2.convert("RGB").save(main_dir / "main_02_v3_macro_anatomy.png")

    # ── MAIN 03: Pain-Point Before / After Comparison ──
    m3 = Image.open(raw_dir / "raw_03_before_after.png").convert("RGBA")
    H._draw_top_soft_vignette(m3, h_px=215, tint=C_TINT)
    H._draw_text_with_halo(m3, (500, 60), cfg["m3"]["title"], font=_fit_font("timesbd.ttf", cfg["m3"]["title"], 40, 920, 24), fill=C_DARK, halo_w=5, anchor="mm")
    H._draw_shadow_rounded_rect(m3, (75, 98, 925, 136), radius=19, fill=C_PILL, shadow_alpha=35, shadow_blur=8)
    d3 = ImageDraw.Draw(m3)
    d3.text((500, 117), cfg["m3"]["sub_pill"], font=H._font("segoeuib.ttf", 15), fill=WHITE, anchor="mm")
    H._draw_shadow_rounded_rect(m3, (34, 166, 344, 224), radius=16, fill=(82, 84, 96, 232), outline=WHITE, outline_w=2)
    H._draw_shadow_rounded_rect(m3, (634, 166, 970, 224), radius=16, fill=C_DARK, outline=WHITE, outline_w=2)
    d3 = ImageDraw.Draw(m3)
    d3.text((189, 195), cfg["m3"]["before_badge"], font=H._font("segoeuib.ttf", 19), fill=WHITE, anchor="mm")
    d3.text((792, 195), cfg["m3"]["after_badge"], font=H._font("segoeuib.ttf", 18), fill=WHITE, anchor="mm")
    H._draw_4pt_star(m3, 948, 195, r=10, fill=GOLD_ACCENT)

    H._draw_shadow_rounded_rect(m3, (30, 716, 480, 816), radius=18, fill=(255, 255, 255, 240), outline=(190, 192, 205, 220), outline_w=2)
    H._draw_shadow_rounded_rect(m3, (518, 716, 970, 816), radius=18, fill=(255, 255, 255, 246), outline=C_MED, outline_w=3)
    H._draw_tiny_check(m3, 540, 746, color=C_DARK, bg=C_ROW_ALT)
    H._draw_tiny_check(m3, 540, 780, color=C_DARK, bg=C_ROW_ALT)
    d3 = ImageDraw.Draw(m3)
    d3.text((48, 736), "• " + cfg["m3"]["before_lines"][0], font=H._font("segoeui.ttf", 15), fill=(92, 92, 106, 255))
    d3.text((48, 770), "• " + cfg["m3"]["before_lines"][1], font=H._font("segoeui.ttf", 15), fill=(92, 92, 106, 255))
    d3.text((558, 736), cfg["m3"]["after_lines"][0], font=H._font("segoeuib.ttf", 15), fill=C_DARK)
    d3.text((558, 770), cfg["m3"]["after_lines"][1], font=H._font("segoeuib.ttf", 15), fill=C_DARK)
    m3.convert("RGB").save(main_dir / "main_03_v3_before_after.png")

    # ── MAIN 04: 4-Scene Multi-Purpose Lifestyle Collage ──
    m4 = Image.open(raw_dir / "raw_04_4scenes.png").convert("RGBA")
    H._draw_top_soft_vignette(m4, h_px=205, tint=C_TINT)
    H._draw_text_with_halo(m4, (500, 58), cfg["m4"]["title"], font=_fit_font("timesbd.ttf", cfg["m4"]["title"], 40, 920, 24), fill=C_DARK, halo_w=5, anchor="mm")
    H._draw_shadow_rounded_rect(m4, (65, 96, 935, 134), radius=19, fill=C_PILL, shadow_alpha=35, shadow_blur=8)
    d4 = ImageDraw.Draw(m4)
    d4.text((500, 115), cfg["m4"]["sub_pill"], font=H._font("segoeuib.ttf", 15), fill=WHITE, anchor="mm")
    tag_boxes = [(36, 456, 446, 504), (536, 456, 964, 504), (36, 774, 446, 822), (536, 774, 964, 822)]
    for box, txt in zip(tag_boxes, cfg["m4"]["tags"]):
        H._draw_shadow_rounded_rect(m4, box, radius=14, fill=(255, 255, 255, 242), outline=C_RING, outline_w=2, shadow_alpha=35, shadow_blur=6)
        dd = ImageDraw.Draw(m4)
        dd.text(((box[0] + box[2]) // 2, (box[1] + box[3]) // 2), txt, font=H._font("segoeuib.ttf", 17), fill=C_DARK, anchor="mm")
    m4.convert("RGB").save(main_dir / "main_04_v3_4scenes.png")

    # ── MAIN 05: Value & Quality Trust Card (Honest Cross-Border Copy!) ──
    m5 = Image.open(raw_dir / "raw_05_combo.png").convert("RGBA")
    H._draw_top_soft_vignette(m5, h_px=220, tint=C_TINT)
    H._draw_text_with_halo(m5, (500, 58), cfg["m5"]["title"], font=_fit_font("timesbd.ttf", cfg["m5"]["title"], 42, 920, 24), fill=C_DARK, halo_w=5, anchor="mm")
    H._draw_shadow_rounded_rect(m5, (115, 98, 885, 138), radius=20, fill=C_PILL, shadow_alpha=35, shadow_blur=8)
    d5 = ImageDraw.Draw(m5)
    d5.text((500, 118), "HÀNG TUYỂN CHỌN LOẠI 1  •  ĐÓNG GÓI KỸ  •  ĐỔI TRẢ MIỄN PHÍ", font=H._font("segoeuib.ttf", 16), fill=WHITE, anchor="mm")

    H._draw_shadow_rounded_rect(m5, (38, 636, 466, 804), radius=20, fill=(255, 255, 255, 242), outline=C_RING, outline_w=2)
    H._draw_shadow_rounded_rect(m5, (514, 616, 962, 804), radius=22, fill=(255, 255, 255, 248), outline=C_DARK, outline_w=4, shadow_alpha=70, shadow_blur=14)
    H._draw_shadow_rounded_rect(m5, (618, 594, 858, 634), radius=16, fill=C_ACCENT_BADGE, shadow_alpha=30, shadow_blur=6)
    H._draw_4pt_star(m5, 646, 614, r=9, fill=GOLD_ACCENT)
    H._draw_4pt_star(m5, 830, 614, r=9, fill=GOLD_ACCENT)
    d5 = ImageDraw.Draw(m5)
    d5.text((252, 666), cfg["m5"]["left_title"], font=H._font("segoeuib.ttf", 21), fill=C_MED, anchor="mm")
    d5.text((252, 720), cfg["m5"]["left_price"], font=H._font("timesbd.ttf", 44), fill=C_INK, anchor="mm")
    d5.text((252, 770), cfg["m5"]["left_sub"], font=H._font("segoeui.ttf", 17), fill=(105, 105, 120, 255), anchor="mm")
    d5.text((738, 614), "ĐƯỢC CHỌN NHIỀU", font=H._font("segoeuib.ttf", 17), fill=WHITE, anchor="mm")
    d5.text((738, 666), cfg["m5"]["right_title"], font=H._font("segoeuib.ttf", 21), fill=C_DARK, anchor="mm")
    d5.text((738, 722), cfg["m5"]["right_price"], font=H._font("timesbd.ttf", 48), fill=C_PRICE, anchor="mm")
    d5.text((738, 774), cfg["m5"]["right_sub"], font=H._font("segoeuib.ttf", 16), fill=C_ACCENT_BADGE, anchor="mm")
    m5.convert("RGB").save(main_dir / "main_05_v3_combo_trust.png")

    # ── DETAIL 01: Editorial Opening Story (1000x1200) ──
    dt1 = Image.open(raw_dir / "raw_detail_01_story.png").convert("RGBA")
    H._draw_top_soft_vignette(dt1, h_px=300, tint=C_TINT)
    H._draw_text_with_halo(dt1, (500, 82), cfg["d1"]["title"], font=_fit_font("timesbd.ttf", cfg["d1"]["title"], 46, 920, 26), fill=C_DARK, halo_w=5, anchor="mm")
    H._draw_text_with_halo(dt1, (500, 146), cfg["d1"]["sub"], font=_fit_font("segoeuib.ttf", cfg["d1"]["sub"], 24, 920, 16), fill=C_MED, halo_w=4, anchor="mm")
    H._draw_shadow_rounded_rect(dt1, (56, 956, 944, 1146), radius=24, fill=(255, 255, 255, 244), outline=C_RING, outline_w=3)
    H._draw_tiny_check(dt1, 100, 1056, color=C_DARK, bg=C_ROW_ALT)
    H._draw_tiny_check(dt1, 100, 1098, color=C_DARK, bg=C_ROW_ALT)
    dd1 = ImageDraw.Draw(dt1)
    dd1.text((500, 1000), cfg["d1"]["card_title"], font=H._font("segoeuib.ttf", 22), fill=C_DARK, anchor="mm")
    dd1.text((122, 1042), cfg["d1"]["bullets"][0], font=H._font("segoeui.ttf", 19), fill=C_INK)
    dd1.text((122, 1084), cfg["d1"]["bullets"][1], font=H._font("segoeui.ttf", 19), fill=C_INK)
    dt1.convert("RGB").save(detail_dir / "detail_01_v3_hero_story.png")

    # ── DETAIL 02: Macro Craft + Dual Feature Medallions (1000x1200) ──
    dt2 = Image.new("RGBA", (1000, 1200), C_BG_PAGE)
    macro_crop = ImageOps.fit(Image.open(raw_dir / "raw_02_macro.png").convert("RGBA"), (900, 560), method=Image.Resampling.LANCZOS)
    H._draw_text_with_halo(dt2, (500, 68), cfg["d2"]["title"], font=_fit_font("timesbd.ttf", cfg["d2"]["title"], 40, 920, 24), fill=C_DARK, halo_w=4, anchor="mm")
    H._draw_shadow_rounded_rect(dt2, (46, 118, 954, 686), radius=26, fill=WHITE, outline=C_RING, outline_w=3)
    mask_r = Image.new("L", (900, 560), 0)
    ImageDraw.Draw(mask_r).rounded_rectangle([0, 0, 900, 560], radius=22, fill=255)
    dt2.paste(macro_crop, (50, 122), mask_r)
    H._paste_circular_zoom(dt2, raw_dir / "raw_zoom_1.png", center=(160, 845), diameter=170, ring_color=C_RING)
    H._paste_circular_zoom(dt2, raw_dir / "raw_zoom_2.png", center=(160, 1055), diameter=170, ring_color=C_RING)
    H._draw_shadow_rounded_rect(dt2, (272, 768, 950, 922), radius=22, fill=WHITE, outline=C_RING, outline_w=2)
    H._draw_shadow_rounded_rect(dt2, (272, 978, 950, 1132), radius=22, fill=WHITE, outline=C_RING, outline_w=2)
    dd2 = ImageDraw.Draw(dt2)
    for y_base, blk in ((792, cfg["d2"]["blk1"]), (1002, cfg["d2"]["blk2"])):
        dd2.text((302, y_base), blk["title"], font=H._font("segoeuib.ttf", 23), fill=C_DARK)
        dd2.text((302, y_base + 42), blk["l1"], font=H._font("segoeui.ttf", 19), fill=C_INK)
        dd2.text((302, y_base + 76), blk["l2"], font=H._font("segoeui.ttf", 19), fill=C_INK)
    dt2.convert("RGB").save(detail_dir / "detail_02_v3_macro_craft.png")

    # ── DETAIL 03: 3-Step Visual Usage Guide (1000x1200) ──
    dt3 = Image.open(raw_dir / "raw_detail_02_steps.png").convert("RGBA")
    H._draw_top_soft_vignette(dt3, h_px=240, tint=C_TINT)
    H._draw_text_with_halo(dt3, (500, 74), cfg["d3"]["title"], font=_fit_font("timesbd.ttf", cfg["d3"]["title"], 40, 920, 24), fill=C_DARK, halo_w=5, anchor="mm")
    H._draw_shadow_rounded_rect(dt3, (75, 116, 925, 156), radius=20, fill=C_PILL)
    dd3 = ImageDraw.Draw(dt3)
    dd3.text((500, 136), cfg["d3"]["sub_pill"], font=H._font("segoeuib.ttf", 16), fill=WHITE, anchor="mm")
    for sy, (st, sd) in zip((308, 722, 1096), cfg["d3"]["steps"]):
        H._draw_shadow_rounded_rect(dt3, (56, sy, 944, sy + 64), radius=18, fill=(255, 255, 255, 244), outline=C_RING, outline_w=2)
        H._draw_shadow_rounded_rect(dt3, (68, sy + 10, 198, sy + 54), radius=14, fill=C_DARK, shadow_alpha=0, shadow_blur=1)
        dd3 = ImageDraw.Draw(dt3)
        dd3.text((133, sy + 32), st, font=H._font("segoeuib.ttf", 19), fill=WHITE, anchor="mm")
        dd3.text((220, sy + 32), sd, font=H._font("segoeui.ttf", 18), fill=C_INK, anchor="lm")
    dt3.convert("RGB").save(detail_dir / "detail_03_v3_3steps_guide.png")

    # ── DETAIL 04: Specs + Product Flatlay + JACKCAO Cross-Border Trust (1000x1200) ──
    dt4 = Image.new("RGBA", (1000, 1200), C_BG_PAGE)
    H._draw_text_with_halo(dt4, (500, 74), "THÔNG SỐ & CAM KẾT TỪ SHOP", font=H._font("timesbd.ttf", 44), fill=C_DARK, halo_w=4, anchor="mm")
    H._draw_shadow_rounded_rect(dt4, (54, 136, 946, 560), radius=24, fill=WHITE, outline=C_RING, outline_w=2)
    dd4 = ImageDraw.Draw(dt4)
    ry = 166
    for idx, (k, v) in enumerate(cfg["d4"]["specs"]):
        if idx % 2 == 1:
            dd4.rounded_rectangle([74, ry - 8, 926, ry + 56], radius=12, fill=C_ROW_ALT)
        dd4.text((98, ry + 10), k, font=H._font("segoeuib.ttf", 21), fill=C_DARK)
        dd4.text((310, ry + 10), v, font=H._font("segoeui.ttf", 19), fill=C_INK)
        ry += 74

    raw_p5 = Image.open(raw_dir / "raw_05_combo.png").convert("RGBA")
    p5_crop = ImageOps.fit(raw_p5, (892, 300), method=Image.Resampling.LANCZOS, centering=(0.5, 0.36))
    mask_p = Image.new("L", (892, 300), 0)
    ImageDraw.Draw(mask_p).rounded_rectangle([0, 0, 892, 300], radius=22, fill=255)
    dt4.paste(p5_crop, (54, 594), mask_p)

    H._draw_shadow_rounded_rect(dt4, (54, 926, 946, 1144), radius=24, fill=C_DARK, outline=WHITE, outline_w=3)
    H._draw_4pt_star(dt4, 232, 968, r=12, fill=GOLD_ACCENT)
    H._draw_4pt_star(dt4, 768, 968, r=12, fill=GOLD_ACCENT)
    for cy_chk in (1025, 1065, 1105):
        H._draw_tiny_check(dt4, 106, cy_chk, color=C_DARK, bg=GOLD_ACCENT)
    dd4 = ImageDraw.Draw(dt4)
    dd4.text((500, 968), "CAM KẾT CỦA JACKCAO HOME", font=H._font("segoeuib.ttf", 27), fill=GOLD_ACCENT, anchor="mm")
    for idx_t, tline in enumerate(cfg["d4"]["trust"]):
        dd4.text((128, 1012 + idx_t * 40), tline, font=H._font("segoeui.ttf", 20), fill=WHITE)
    dt4.convert("RGB").save(detail_dir / "detail_04_v3_specs_warehouse.png")

    # ── SKU VARIANT CARDS (1000x1000 each, DNA-locked, zero Chinese text!) ──
    sku_paths = []
    for idx_s, sku_spec in enumerate(cfg.get("sku_cards", []), 1):
        raw_sku_name = sku_spec.get("raw_plate")
        if sku_spec.get("prompt"):
            raw_sku_path = raw_dir / raw_sku_name
            print(f"[V3 {slug}] SKU Plate {raw_sku_name}...", flush=True)
            H.gen_editorial_plate(ref_imgs, sku_spec["prompt"], raw_sku_path, size=(1000, 1000), aspect_ratio="1:1", force=force_regen)
        else:
            raw_sku_path = raw_dir / (raw_sku_name or "raw_05_combo.png")
        out_sku = sku_dir / f"sku_{idx_s:02d}_{sku_spec['file_slug']}.png"
        _compose_sku_card(raw_sku_path, out_sku, sku_spec["badge_top"], sku_spec["sub_bottom"], pal)
        sku_paths.append(out_sku)

    (out_root / "detail_copy_vi.txt").write_text(cfg["detail_copy_vi"].strip() + "\n", encoding="utf-8")

    main_paths = sorted(main_dir.glob("main_*.png"))
    detail_paths = sorted(detail_dir.glob("detail_*.png"))
    qa_path = _build_qa_contact_sheet(main_paths, detail_paths, sku_paths, ref_imgs[0], out_root / "qa_contact_sheet.jpg")

    manifest = {
        "sku_id": slug,
        "product_id": cfg["product_id"],
        "store": "jackcao",
        "version": "v3_brand_magazine_jackcao",
        "main_images": [str(p) for p in main_paths],
        "detail_images": [str(p) for p in detail_paths],
        "sku_images": [str(p) for p in sku_paths],
        "qa_contact_sheet": str(qa_path),
    }
    (out_root / "v3_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ [V3 {slug}] COMPLETE -> {len(main_paths)} Main + {len(detail_paths)} Detail + {len(sku_paths)} SKU | QA={qa_path}", flush=True)
    return manifest


ZERO_TEXT_RULE = (
    "STRICT ZERO TEXT RULE: Absolutely NO text, NO Chinese characters, NO Vietnamese letters, "
    "NO numbers, NO logos, NO watermarks, NO price tags anywhere in the image. Pure clean commercial editorial photography only."
)

# ─── 6 LIVE JACKCAO WAVE-1 CONFIGS (100% DNA-LOCKED TO REAL 1688 REFS) ─────────

MAGIC_ERASER_CFG = {
    "out_slug": "bathroom_magic_eraser_v3",
    "product_id": "1739003878399116595",
    "brand_sub": "BATH & GLASS",
    "ref_plates": [REF_DIR / "bathroom_magic_eraser_ref_1.jpg", REF_DIR / "bathroom_magic_eraser_ref_2.jpg"],
    "palette": {
        "dark": (14, 62, 108, 255),
        "med": (26, 118, 168, 255),
        "pill": (24, 126, 168, 238),
        "ring": (54, 166, 198, 255),
        "tint": (236, 248, 254),
        "ink": (34, 48, 66, 255),
        "accent_badge": (222, 62, 86, 255),
        "price": (18, 78, 134, 255),
        "bg_page": (244, 250, 253, 255),
        "row_alt": (228, 244, 250, 255),
    },
    "plates": [
        ("raw_01_cover.png", (1000, 1000), "1:1",
         "High-end minimalist Japanese/Korean home lifestyle editorial photograph. Match the exact rectangular 3-layer diamond fish-scale sponge blocks from the reference image: sky-blue foam block with brown/black fish-scale diamond abrasive top AND mint-teal foam block with white fish-scale abrasive top. Right side: smiling young Vietnamese woman in crisp white linen shirt holding the blue/mint diamond sponge gently wiping a sparkling clean glass shower door with fresh water droplets in a bright white luxury marble bathroom. Keep upper 20% and lower-right quiet and uncluttered for layout. " + ZERO_TEXT_RULE),
        ("raw_02_macro.png", (1000, 1000), "1:1",
         "Ultra-sharp studio macro product photograph centered on a pale icy-blue marble pedestal. Show both exact rectangular diamond fish-scale abrasive sponge blocks from the reference (one blue body with tan/black fish-scale texture top, one mint-teal body with crisp white fish-scale texture top) angled cleanly to reveal the dense high-elasticity sponge layers and fine fish-scale diamond abrasive surface, glistening with tiny clean water droplets. Bright soft studio daylight, plenty of negative space top and bottom. " + ZERO_TEXT_RULE),
        ("raw_03_before_after.png", (1000, 1000), "1:1",
         "Clean vertical 50/50 split bathroom glass & chrome faucet cleaning comparison photograph. Left half: bathroom glass door and stainless faucet covered in dull cloudy white limescale and soap scum spots. Right half: crystal-clear sparkling mirror-bright glass and gleaming chrome faucet freshly wiped with the exact blue-and-mint rectangular fish-scale diamond sponge from the reference. Soft bright daylight, clean negative space at top and bottom. " + ZERO_TEXT_RULE),
        ("raw_04_4scenes.png", (1000, 1000), "1:1",
         "Clean 2x2 photographic grid collage with crisp white dividers showing 4 practical household uses of the exact rectangular fish-scale diamond sponge from the reference: Top-left: wiping bathroom shower glass door; Top-right: polishing chrome bathroom faucet and mirror; Bottom-left: scrubbing stainless kitchen sink; Bottom-right: cleaning ceramic stovetop/tiles. Bright airy modern home lighting. " + ZERO_TEXT_RULE),
        ("raw_05_combo.png", (1000, 1000), "1:1",
         "Clean high-key luxury commercial product lineup on a smooth light marble countertop in a sunlit bathroom: neatly arranged set showing both color variants from the reference (sky-blue foam block with tan/black fish-scale diamond top, and mint-teal foam block with crisp white fish-scale top) with clean water mist and folded white cotton towel in background. Upper half clean for editorial headline, lower 35% clean countertop. " + ZERO_TEXT_RULE),
        ("raw_zoom_1.png", (420, 420), "1:1",
         "Extreme macro close-up of the fine diamond fish-scale abrasive top layer of the exact rectangular sponge from the reference, wet with sparkling crystal water droplets. " + ZERO_TEXT_RULE),
        ("raw_zoom_2.png", (420, 420), "1:1",
         "Close-up of a hand gently squeezing the thick high-density blue/mint ergonomic sponge block under running clear tap water showing rich elasticity and quick rinsing. " + ZERO_TEXT_RULE),
        ("raw_detail_01_story.png", (1000, 1200), "3:4",
         "Sunlit modern Vietnamese luxury bathroom editorial portrait. Young Vietnamese woman smiling happily beside a gleaming crystal-clear glass shower partition and sparkling stainless faucet, holding the exact blue/mint fish-scale diamond sponge block from the reference. Clean bright airy top 22% and lower 20%. " + ZERO_TEXT_RULE),
        ("raw_detail_02_steps.png", (1000, 1200), "3:4",
         "Clean 3-row horizontal editorial photo storyboard separated by clean white bands showing 3 simple usage steps with the exact rectangular diamond sponge from the reference: Row 1: Wetting the sponge under clear running tap water; Row 2: Gently wiping water stains off glass shower door and chrome faucet with clean hand; Row 3: Rinsing the sponge clean and standing it upright to dry next to sparkling glass. " + ZERO_TEXT_RULE),
    ],
    "sku_cards": [
        {
            "file_slug": "xanh_la_1_mieng",
            "raw_plate": "raw_sku_mint.png",
            "prompt": "Pure clean commercial studio product photograph on a soft pale mint-white seamless pedestal: ONE single rectangular mint-teal foam sponge block with crisp white fish-scale diamond abrasive top matching the exact right-side sponge in the reference image, shot at a clean 3/4 hero angle with soft natural shadow, filling 55% center of frame. " + ZERO_TEXT_RULE,
            "badge_top": "PHÂN LOẠI: XANH LÁ (1 MIẾNG)",
            "sub_bottom": "Bề Mặt Vảy Cá Kim Cương Mịn • Tẩy Cặn Canxi Kính & Inox",
        },
        {
            "file_slug": "xanh_duong_1_mieng",
            "raw_plate": "raw_sku_blue.png",
            "prompt": "Pure clean commercial studio product photograph on a soft pale sky-blue-white seamless pedestal: ONE single rectangular sky-blue foam sponge block with tan/dark fish-scale diamond abrasive top matching the exact left-side sponge in the reference image, shot at a clean 3/4 hero angle with soft natural shadow, filling 55% center of frame. " + ZERO_TEXT_RULE,
            "badge_top": "PHÂN LOẠI: XANH DƯƠNG (1 MIẾNG)",
            "sub_bottom": "Bề Mặt Hạt Mài Siêu Sạch • Chà Kính, Vòi Sen & Gương Soi",
        },
    ],
    "m1": {
        "title_l1": "MIẾNG BỌT BIỂN",
        "title_l2": "TẨY CẶN CANXI KÍNH",
        "t1_sz": 48, "t2_sz": 44,
        "sub_pill": "CHỈ CẦN NƯỚC SẠCH  •  ĐÁNH BAY VẾT Ố KÍNH  •  KHÔNG HÓA CHẤT",
        "zoom1": {"title": "VẢY CÁ KIM CƯƠNG", "lines": ["Hạt mài siêu mịn tẩy sạch", "cặn canxi & ố nước cứng"]},
        "zoom2": {"title": "MÚT DÀY ĐÀN HỒI", "lines": ["Cầm vừa tay không đau,", "xả nước sạch ngay lập tức"]},
        "benefits": [
            ("sparkle", "CHỈ CẦN LÀM ƯỚT", "Không cần hóa chất tẩy độc hại"),
            ("shield", "AN TOÀN KÍNH & INOX", "Không để lại vết xước bề mặt"),
            ("check", "TÁI SỬ DỤNG BỀN BỈ", "Xả sạch, nhanh khô, dùng lâu dài"),
        ],
        "price_card": {
            "ribbon": "GIÁ TRẢI NGHIỆM SIÊU TỐT",
            "orig_price": "59.000₫",
            "hero_price": "39.737₫",
            "hero_unit": "/ 1 MIẾNG",
            "foot_line": "2 màu Xanh Lá / Xanh Dương • Đổi trả miễn phí",
        },
    },
    "m2": {
        "title": "CẤU TẠO VẢY CÁ KIM CƯƠNG 3 LỚP",
        "sub_pill": "ĐÁNH BẬT CẶN XÀ PHÒNG & VẾT Ố LÂU NGÀY CHỈ TRONG VÀI ĐƯỜNG CHÀ",
        "callouts": [
            ("Lớp Mài Vảy Cá Siêu Mịn", "Phá vỡ mảng bám canxi cứng đầu", "trên kính phòng tắm & gương soi"),
            ("Lõi Mút Đàn Hồi Dày Dặn", "Ôm sát bề mặt cong vòi sen,", "cầm chắc tay không mỏi khi chà"),
            ("Tẩy Sạch Bằng Nước Thường", "An toàn cho da tay, không mùi hắc", "như các loại dung dịch tẩy axit"),
            ("Bền Bỉ Không Bở Vụn", "Rửa sạch dễ dàng dưới vòi nước,", "tái sử dụng bền bỉ nhiều tuần"),
        ],
    },
    "m3": {
        "title": "KHÁC BIỆT RÕ RỆT CHỈ SAU 30 GIÂY",
        "sub_pill": "TRẢ LẠI ĐỘ TRONG SUỐT SÁNG BÓNG CHO VÁCH KÍNH & VÒI SEN",
        "before_badge": "TRƯỚC KHI DÙNG",
        "after_badge": "SAU KHI CHÀ SẠCH",
        "before_lines": ["Kính mờ đục, đóng váng trắng canxi", "Vòi inox xỉn màu, dùng khăn thường không ra"],
        "after_lines": ["Kính trong vắt sáng bóng như mới lắp", "Vòi sen ánh gương, không mùi hóa chất"],
    },
    "m4": {
        "title": "ĐA NĂNG CHO MỌI GÓC NHÀ TẮM & BẾP",
        "sub_pill": "MỘT MIẾNG NHỎ GỌN — XỬ LÝ GỌN MỌI VẾT Ố NƯỚC CỨNG TRONG NHÀ",
        "tags": ["1. Vách Kính Phòng Tắm", "2. Vòi Sen & Gương Soi", "3. Bồn Rửa Bát Inox", "4. Mặt Bếp & Gạch Men"],
    },
    "m5": {
        "title": "2 MÀU TÙY CHỌN — CHẤT LƯỢNG ĐỒNG ĐỀU",
        "left_title": "XANH LÁ (1 MIẾNG)",
        "left_price": "39.737₫",
        "left_sub": "Mặt vảy cá trắng mịn màng",
        "right_title": "XANH DƯƠNG (1 MIẾNG)",
        "right_price": "39.737₫",
        "right_sub": "Mặt kim cương chà vết ố lì",
    },
    "d1": {
        "title": "BÍ QUYẾT KÍNH PHÒNG TẮM SÁNG NHƯ KHÁCH SẠN",
        "sub": "Sạch Bóng Cặn Canxi — Không Cần Hóa Chất Tẩy Độc Hại",
        "card_title": "VÌ SAO MỖI NHÀ NÊN CÓ SẴN MIẾNG BỌT BIỂN KIM CƯƠNG?",
        "bullets": [
            "Tẩy bay vết ố nước cứng, cặn xà phòng bám lâu ngày trên vách kính, gương & vòi inox",
            "Chỉ cần làm ướt bằng nước sạch rồi chà nhẹ — an toàn da tay, không mùi hóa chất",
        ],
    },
    "d2": {
        "title": "CHI TIẾT BỀ MẶT HẠT MÀI & LÕI MÚT DÀY",
        "blk1": {"title": "1. Họa Tiết Vảy Cá Phân Tán Lực Đều", "l1": "Tăng ma sát làm sạch mảng bám canxi mà không cần tì lực mạnh.", "l2": "An toàn trên kính cường lực, gương soi, inox và sứ men bóng."},
        "blk2": {"title": "2. Khối Mút Đàn Hồi Khó Xẹp Lún", "l1": "Thiết kế chữ nhật bo gọn vừa vặn bàn tay, dễ len vào chân vòi.", "l2": "Không giữ bẩn, xả nước sạch nhanh và mau ráo nước."},
    },
    "d3": {
        "title": "HƯỚNG DẪN SỬ DỤNG 3 BƯỚC ĐƠN GIẢN",
        "sub_pill": "LÀM ƯỚT ĐẦY ĐỦ TRƯỚC KHI CHÀ ĐỂ ĐẠT HIỆU QUẢ TỐT NHẤT",
        "steps": [
            ("BƯỚC 1", "Làm ướt kỹ cả bề mặt kính/vòi sen và miếng bọt biển bằng nước sạch"),
            ("BƯỚC 2", "Dùng mặt vảy cá chà nhẹ nhàng theo vòng tròn lên vùng có vết ố canxi"),
            ("BƯỚC 3", "Xả lại kính và miếng mút bằng nước sạch, dựng ráo nước cho lần dùng sau"),
        ],
    },
    "d4": {
        "specs": [
            ("Tên sản phẩm", "Miếng bọt biển kim cương 3 lớp tẩy cặn canxi kính & vòi inox"),
            ("Phân loại", "Xanh Lá (1 Miếng) • Xanh Dương (1 Miếng)"),
            ("Trọng lượng", "~45g nhẹ tay, kích thước gọn dễ cầm nắm"),
            ("Cách dùng", "Làm ướt với nước sạch rồi chà trực tiếp (không cần hóa chất)"),
            ("Ứng dụng", "Vách kính phòng tắm, gương soi, vòi sen inox, bồn rửa, gạch men"),
        ],
        "trust": [
            "Tuyển chọn hàng chuẩn mẫu, kiểm tra kỹ bề mặt & màu sắc trước khi đóng gói",
            "Đóng gói chống móp méo cẩn thận, giao đúng phân loại màu khách chọn",
            "Hỗ trợ đổi trả / hoàn tiền nhanh chóng theo chính sách TikTok Shop",
        ],
    },
    "detail_copy_vi": """✨ MIẾNG BỌT BIỂN KIM CƯƠNG 3 LỚP TẨY CẶN CANXI KÍNH NHÀ TẮM & VÒI SEN INOX
• Bề mặt hạt mài vảy cá siêu mịn chuyên xử lý vết ố nước cứng, cặn canxi và màng xà phòng bám lâu ngày trên vách kính phòng tắm, gương soi và vòi sen inox.
• Chỉ cần làm ướt với nước sạch rồi chà nhẹ — không cần hóa chất tẩy rửa hắc mùi, êm dịu cho da tay.
• Lõi mút dày đàn hồi cao giúp cầm nắm chắc tay, dễ dàng chà sạch các khe chân vòi nước, sau khi dùng xả sạch và mau khô.

📦 PHÂN LOẠI (1 MIẾNG / ĐƠN)
• Xanh Lá (1 Miếng) — Mặt vảy cá trắng tinh mịn
• Xanh Dương (1 Miếng) — Mặt vảy cá kim cương chà ố lì

💡 HƯỚNG DẪN SỬ DỤNG
1. Làm ướt kỹ miếng bọt biển và bề mặt kính/inox.
2. Chà nhẹ đều tay lên khu vực đóng cặn canxi.
3. Xả lại bằng nước sạch và để ráo cho lần dùng tiếp theo.""",
}

DRAIN_CORE_CFG = {
    "out_slug": "silicone_drain_core_v3",
    "product_id": "1739004267975509299",
    "brand_sub": "BATH & DRAIN",
    "ref_plates": [REF_DIR / "silicone_drain_core_ref_1.jpg", REF_DIR / "silicone_drain_core_ref_2.jpg"],
    "palette": {
        "dark": (16, 54, 128, 255),
        "med": (34, 110, 206, 255),
        "pill": (28, 108, 198, 238),
        "ring": (68, 152, 234, 255),
        "tint": (236, 244, 255),
        "ink": (34, 46, 68, 255),
        "accent_badge": (224, 62, 86, 255),
        "price": (18, 66, 152, 255),
        "bg_page": (244, 248, 254, 255),
        "row_alt": (230, 240, 252, 255),
    },
    "plates": [
        ("raw_01_cover.png", (1000, 1000), "1:1",
         "High-end clean Japanese bathroom home-care editorial photograph. Match the exact translucent royal-blue ribbed-top flattened-duckbill silicone drain core and white stepped adapter ring from the reference image. Right side: clean minimalist bright white tiled shower bathroom with a young Vietnamese woman's neat hand holding the exact blue silicone drain core above a spotless chrome floor drain opening, clean fresh water gleam. Keep upper 20% and left/lower-right clean for layout. " + ZERO_TEXT_RULE),
        ("raw_02_macro.png", (1000, 1000), "1:1",
         "Ultra-sharp commercial studio macro product photograph on a pale cool-white marble pedestal: centered hero shot of the exact translucent royal-blue duckbill silicone anti-odor drain insert with multi-ring top collar alongside its crisp white stepped adapter rings from the reference image. Crisp rim lighting showcasing the flexible seamless silicone flat-close bottom lip. Generous negative space top and bottom. " + ZERO_TEXT_RULE),
        ("raw_03_before_after.png", (1000, 1000), "1:1",
         "Clean 50/50 split visual comparison photograph of a bathroom floor drain. Left half: old open dark floor drain pipe with murky shadow looking unhygienic and stale. Right half: bright clean tiled shower floor with the exact royal-blue silicone drain core + white adapter neatly fitted inside, crystal-clear water draining smoothly. No cartoon bugs or fake smoke icons, purely clean architectural photography. " + ZERO_TEXT_RULE),
        ("raw_04_4scenes.png", (1000, 1000), "1:1",
         "Clean 2x2 photographic grid collage with crisp white borders showing 4 home drain locations suitable for the exact royal-blue silicone drain core from the reference: Top-left: modern shower floor drain; Top-right: kitchen under-sink drain pipe; Bottom-left: bathroom vanity washbasin drain; Bottom-right: balcony washing machine floor drain. Bright airy modern apartment lighting. " + ZERO_TEXT_RULE),
        ("raw_05_combo.png", (1000, 1000), "1:1",
         "High-key commercial studio flatlay on a pale marble surface showing the exact translucent royal-blue silicone drain cores and white stepped adapter rings from the reference neatly grouped (single set on left, multi-piece combo set on right) with crisp soft daylight shadows. Upper 22% and lower 35% kept clean for typography. " + ZERO_TEXT_RULE),
        ("raw_zoom_1.png", (420, 420), "1:1",
         "Extreme macro close-up of the flattened seamless duckbill bottom outlet of the translucent royal-blue silicone drain core from the reference, closed tightly with clean studio light. " + ZERO_TEXT_RULE),
        ("raw_zoom_2.png", (420, 420), "1:1",
         "Macro close-up of the ribbed upper sealing rings of the royal-blue silicone drain core paired with the clean white stepped adapter ring from the reference. " + ZERO_TEXT_RULE),
        ("raw_detail_01_story.png", (1000, 1200), "3:4",
         "Bright sunlit modern Vietnamese bathroom interior editorial shot: clean white porcelain tiles, glass shower, spotless floor drain, with a clean tray beside the sink displaying the exact royal-blue silicone drain core and white adapter ring from the reference. Clean airy top 22% and bottom 20%. " + ZERO_TEXT_RULE),
        ("raw_detail_02_steps.png", (1000, 1200), "3:4",
         "Clean 3-row horizontal editorial photo storyboard separated by white bands showing 3 tool-free installation steps with the exact royal-blue silicone drain core from the reference: Row 1: Lifting the metal floor drain grate cleanly; Row 2: Hand pressing the royal-blue silicone core with white adapter smoothly into the pipe mouth; Row 3: Placing the drain grate back flat and testing clean running water flow. " + ZERO_TEXT_RULE),
    ],
    "sku_cards": [
        {
            "file_slug": "loai_ngan_tieu_chuan",
            "raw_plate": "raw_02_macro.png",
            "badge_top": "LÕI SILICONE CHỐNG HÔI + VÒNG ĐỆM",
            "sub_bottom": "Van 1 Chiều Đóng Kín Tự Động • Lắp Trong 30 Giây",
        },
        {
            "file_slug": "combo_da_kich_co",
            "raw_plate": "raw_05_combo.png",
            "badge_top": "TÙY CHỌN ỐNG 32–50MM • ĐA VỊ TRÍ",
            "sub_bottom": "Phòng Tắm • Bồn Rửa • Máy Giặt • Ban Công",
        },
    ],
    "m1": {
        "title_l1": "LÕI CHỐNG HÔI",
        "title_l2": "THOÁT SÀN SILICONE",
        "t1_sz": 48, "t2_sz": 45,
        "sub_pill": "VAN 1 CHIỀU ĐÓNG KÍN  •  NGĂN MÙI CỐNG & CÔN TRÙNG  •  LẮP 30 GIÂY",
        "zoom1": {"title": "VAN MỎ VỊT 1 CHIỀU", "lines": ["Xả nước tự mở rộng,", "hết nước khép kín ngăn mùi"]},
        "zoom2": {"title": "SILICONE ĐÀN HỒI", "lines": ["Kèm vòng chuyển cỡ,", "khít nhiều loại ống thoát"]},
        "benefits": [
            ("shield", "NGĂN MÙI & CÔN TRÙNG", "Chặn mùi hôi cống bốc ngược"),
            ("sparkle", "LẮP ĐẶT KHÔNG ĐỤC PHÁ", "Nhấc nắp đặt vào là xong ngay"),
            ("check", "THOÁT NƯỚC NHANH", "Không ứ đọng, dễ nhấc ra rửa"),
        ],
        "price_card": {
            "ribbon": "GIẢI PHÁP PHÒNG TẮM THƠM SẠCH",
            "orig_price": "65.000₫",
            "hero_price": "36.727₫",
            "hero_unit": "/ BỘ",
            "foot_line": "Nhiều kích cỡ & phiên bản • Đổi trả miễn phí",
        },
    },
    "m2": {
        "title": "NGUYÊN LÝ VAN SILICONE 1 CHIỀU THÔNG MINH",
        "sub_pill": "TỰ ĐỘNG MỞ KHI XẢ NƯỚC — KHÉP CHẶT NGAY KHI HẾT NƯỚC",
        "callouts": [
            ("Miệng Ren Chống Trượt", "Ôm khít thành miệng ống,", "không xê dịch khi nước xả mạnh"),
            ("Vòng Chuyển Cỡ Linh Hoạt", "Tương thích đa dạng ống thoát", "phòng tắm, bồn rửa & máy giặt"),
            ("Đáy Van Mỏ Vịt Khép Kín", "Chặn mùi hôi, khí cống và", "gián/muỗi bò ngược lên sàn"),
            ("Silicone Mềm Bền Bỉ", "Chịu nước nóng, chống ăn mòn,", "dễ nhấc ra vệ sinh định kỳ"),
        ],
    },
    "m3": {
        "title": "TẠM BIỆT MÙI CỐNG HÔI TRONG PHÒNG TẮM",
        "sub_pill": "KHÔNG CẦN ĐỤC GẠCH THAY PHỄU — CHỈ CẦN ĐẶT LÕI SILICONE VÀO LÀ XONG",
        "before_badge": "PHỄU CŨ KHÔNG LÕI",
        "after_badge": "SAU KHI LẮP LÕI VAN",
        "before_lines": ["Ống hở bốc mùi hôi nồng nặc mỗi ngày", "Gián, bọ cánh cứng bò từ cống lên nhà"],
        "after_lines": ["Van khép kín giữ phòng tắm luôn thơm sạch", "Nước thoát êm, ngăn mùi & côn trùng hiệu quả"],
    },
    "m4": {
        "title": "ỨNG DỤNG CHO 4 VỊ TRÍ THOÁT NƯỚC TRONG NHÀ",
        "sub_pill": "CHỌN ĐÚNG KÍCH CỠ ỐNG — LẮP GỌN MỌI PHỄU THOÁT SÀN & BỒN RỬA",
        "tags": ["1. Sàn Phòng Tắm", "2. Ống Bồn Rửa Bát", "3. Lavabo Rửa Mặt", "4. Ống Xả Máy Giặt"],
    },
    "m5": {
        "title": "NHIỀU PHIÊN BẢN KÍCH CỠ — DỄ CHỌN ĐÚNG ỐNG",
        "left_title": "BẢN TIÊU CHUẨN",
        "left_price": "36.727₫",
        "left_sub": "Lõi silicone van 1 chiều",
        "right_title": "BẢN NÂNG CẤP KÈM VÒNG",
        "right_price": "45.687₫",
        "right_sub": "Kèm vòng đệm / lưới lọc tóc",
    },
    "d1": {
        "title": "GIỮ PHÒNG TẮM KHÔ THOÁNG, KHÔNG CÒN MÙI CỐNG",
        "sub": "Van Silicone 1 Chiều — Lắp Nhanh 30 Giây Không Cần Thợ",
        "card_title": "ĐIỂM NỔI BẬT CỦA LÕI CHỐNG HÔI THOÁT SÀN SILICONE",
        "bullets": [
            "Tự động mở rộng khi có dòng nước chảy qua và khép kín ngay khi hết nước",
            "Ngăn mùi hôi bốc ngược và chặn côn trùng bò lên mà không cần thay cả phễu thoát sàn",
        ],
    },
    "d2": {
        "title": "CẤU TẠO SILICONE DẺO DAI & VÒNG CHUYỂN CỠ",
        "blk1": {"title": "1. Miệng Van Mỏ Vịt Tự Khép Kín", "l1": "Chất liệu silicone đàn hồi cao giúp mép van ôm khít tự nhiên.", "l2": "Bền bỉ trong môi trường ẩm ướt, không rỉ sét như lò xo kim loại."},
        "blk2": {"title": "2. Vòng Đệm Gờ Nổi Chống Rò Khí", "l1": "Cố định chắc chắn vào lòng ống, lắp vừa nhiều đường kính phổ biến.", "l2": "Dễ dàng nhấc ra xả sạch cặn bẩn định kỳ để thoát nước luôn nhanh."},
    },
    "d3": {
        "title": "LẮP ĐẶT CỰC DỄ TRONG 3 BƯỚC KHÔNG CẦN DỤNG CỤ",
        "sub_pill": "ĐO ĐƯỜNG KÍNH TRONG MIỆNG ỐNG TRƯỚC KHI CHỌN PHÂN LOẠI PHÙ HỢP",
        "steps": [
            ("BƯỚC 1", "Nhấc nắp phễu thoát sàn cũ lên và lau sạch cặn bẩn quanh miệng ống"),
            ("BƯỚC 2", "Đặt lõi silicone (kèm vòng chuyển cỡ nếu cần) ấn khít vào miệng ống"),
            ("BƯỚC 3", "Đậy lại nắp phễu phẳng phiu và xả thử nước kiểm tra độ thoát êm"),
        ],
    },
    "d4": {
        "specs": [
            ("Tên sản phẩm", "Lõi chống hôi thoát sàn silicone van 1 chiều ngăn mùi & côn trùng"),
            ("Chất liệu", "Silicone đàn hồi cao cấp + vòng chuyển cỡ nhựa/inox tùy phân loại"),
            ("Cơ chế", "Van 1 chiều tự mở khi xả nước, tự đóng kín khi hết nước"),
            ("Vị trí lắp", "Thoát sàn nhà tắm, ban công, bếp, lavabo, ống xả máy giặt"),
            ("Lưu ý chọn", "Đo đường kính trong miệng ống và độ sâu trước khi đặt phân loại"),
        ],
        "trust": [
            "Kiểm tra kỹ độ đàn hồi & mép van khít trước khi đóng gói gửi đi",
            "Giao đúng mẫu, đúng kích cỡ phân loại khách hàng đã chọn trên đơn",
            "Hỗ trợ đổi trả / hoàn tiền minh bạch theo chính sách TikTok Shop",
        ],
    },
    "detail_copy_vi": """✨ LÕI CHỐNG HÔI THOÁT SÀN SILICONE VAN 1 CHIỀU NGĂN MÙI & CÔN TRÙNG
• Van silicone mỏ vịt tự động mở khi xả nước và đóng kín ngay khi hết nước — giúp ngăn mùi hôi cống bốc ngược và hạn chế gián/muỗi bò lên sàn.
• Lắp đặt siêu dễ trong 30 giây không cần đục phá hay gọi thợ, chỉ cần mở nắp thoát sàn và đặt trực tiếp vào miệng ống tương thích.
• Chất liệu silicone đàn hồi bền bỉ, không rỉ sét, dễ nhấc ra rửa sạch khi cần.
• Phù hợp lắp cho thoát sàn nhà tắm, ban công, bồn rửa bếp, lavabo và ống xả máy giặt.

💡 LƯU Ý CHỌN PHÂN LOẠI
• Quý khách vui lòng đo đường kính trong tại miệng ống thoát sàn và độ sâu bên dưới nắp để chọn đúng phiên bản phù hợp nhất.""",
}

AIR_FRESHENER_CFG = {
    "out_slug": "solid_air_freshener_70g_v3",
    "product_id": "1739004411026113843",
    "brand_sub": "HOME AROMA",
    "ref_plates": [REF_DIR / "solid_air_freshener_70g_ref_1.jpg", REF_DIR / "solid_air_freshener_70g_ref_2.jpg"],
    "palette": {
        "dark": (84, 38, 112, 255),
        "med": (132, 74, 166, 255),
        "pill": (122, 68, 156, 238),
        "ring": (176, 122, 206, 255),
        "tint": (249, 243, 254),
        "ink": (44, 36, 56, 255),
        "accent_badge": (222, 64, 96, 255),
        "price": (108, 42, 138, 255),
        "bg_page": (251, 247, 254, 255),
        "row_alt": (243, 234, 250, 255),
    },
    "plates": [
        ("raw_01_cover.png", (1000, 1000), "1:1",
         "Luxury Parisian-Vietnamese lifestyle editorial photograph in a sunlit pastel bedroom/bathroom vanity. Match the exact round low 70g solid air freshener tubs with leaf-cutout vented lids in 4 bright fruit/floral colors from the reference image (purple lavender tub, yellow lemon tub, red/pink rose tub, lime-green apple tub) — remove any brand text on the label so the tubs look clean and unbranded. Right side: smiling young Vietnamese woman relaxing in bright airy room with fresh lavender sprigs, lemon slice, rose petals softly arranged beside the colorful tubs on a white marble shelf. Clean top 20% and lower-right for typography. " + ZERO_TEXT_RULE),
        ("raw_02_macro.png", (1000, 1000), "1:1",
         "Ultra-sharp studio macro product photograph on a pale cream-lavender pedestal: centered lineup of the 4 colorful round 70g solid air freshener tubs from the reference (purple lavender, yellow lemon, red rose, green apple) showing their distinctive decorative leaf-cutout vented lids clearly, surrounded by subtle fresh lavender blossoms, lemon slices, and rose petals. Unbranded clean labels, generous negative space top and bottom. " + ZERO_TEXT_RULE),
        ("raw_03_before_after.png", (1000, 1000), "1:1",
         "Clean 50/50 split home-space atmosphere comparison photograph. Left half: dim stuffy closet and bathroom corner feeling stale and cluttered. Right half: bright sunlit airy closet shelf and fresh bathroom counter with the colorful round leaf-lid solid air freshener tub from the reference surrounded by fresh clean white towels and botanical elegance. " + ZERO_TEXT_RULE),
        ("raw_04_4scenes.png", (1000, 1000), "1:1",
         "Clean 2x2 photographic grid collage with crisp white borders showing 4 home spaces using the exact round colorful leaf-lid 70g solid air freshener tub from the reference: Top-left: bathroom ceramic shelf beside mirror; Top-right: bedroom bedside nightstand; Bottom-left: inside neat wardrobe/closet; Bottom-right: entryway shoe cabinet or office desk. Bright sunlit lifestyle look. " + ZERO_TEXT_RULE),
        ("raw_05_combo.png", (1000, 1000), "1:1",
         "High-key studio tabletop photograph on white marble: neatly arranged 4-scent collection of the exact round 70g solid air freshener tubs with leaf-cutout vented lids (purple, yellow, rose-red, lime-green) cleanly unbranded with delicate fresh lavender, rose, lemon, and green apple accents behind them. Upper 22% and lower 35% kept clean for typography. " + ZERO_TEXT_RULE),
        ("raw_zoom_1.png", (420, 420), "1:1",
         "Macro close-up of the decorative leaf-pattern vented lid on top of the purple round 70g solid air freshener tub from the reference, crisp clean studio daylight. " + ZERO_TEXT_RULE),
        ("raw_zoom_2.png", (420, 420), "1:1",
         "Macro close-up of smooth solid botanical fragrance balm inside an open round tub surrounded by subtle fresh citrus and flower petals, solid non-spill gel/wax texture. " + ZERO_TEXT_RULE),
        ("raw_detail_01_story.png", (1000, 1200), "3:4",
         "Sunlit modern Vietnamese bedroom & dressing room editorial photograph: young Vietnamese woman smiling beside a neat wooden shelf and white wardrobe holding one colorful round 70g solid air freshener tub with leaf-cutout lid from the reference. Bright airy negative space top 22% and bottom 20%. " + ZERO_TEXT_RULE),
        ("raw_detail_02_steps.png", (1000, 1200), "3:4",
         "Clean 3-row horizontal editorial photo storyboard separated by white bands showing 3 effortless steps with the exact round 70g solid air freshener tub from the reference: Row 1: Hand lifting the decorative vented lid and peeling off the inner freshness seal; Row 2: Snapping the decorative leaf-vented lid back onto the tub; Row 3: Placing the tub upright on a dry bathroom/wardrobe shelf. " + ZERO_TEXT_RULE),
    ],
    "sku_cards": [
        {
            "file_slug": "oai_huong_lavender",
            "raw_plate": "raw_sku_lavender.png",
            "prompt": "Pure clean studio product photograph on soft pale lavender-white seamless pedestal: ONE single purple round 70g solid air freshener tub with purple leaf-cutout vented lid matching the purple tub in the reference (unbranded clean label), accented by 2 tiny fresh lavender sprigs beside it, soft natural shadow, centered 55% of frame. " + ZERO_TEXT_RULE,
            "badge_top": "HƯƠNG OẢI HƯƠNG (LAVENDER) • 70G",
            "sub_bottom": "Thơm Dịu Thư Giãn • Phòng Ngủ & Tủ Quần Áo",
        },
        {
            "file_slug": "tao_xanh_apple",
            "raw_plate": "raw_sku_apple.png",
            "prompt": "Pure clean studio product photograph on soft pale mint-white seamless pedestal: ONE single lime-green round 70g solid air freshener tub with lime-green leaf-cutout vented lid matching the green tub in the reference (unbranded clean label), accented by a crisp green apple slice beside it, centered 55% of frame. " + ZERO_TEXT_RULE,
            "badge_top": "HƯƠNG TÁO XANH (APPLE) • 70G",
            "sub_bottom": "Tươi Mát Thanh Khiết • Phòng Khách & Kệ Giày",
        },
        {
            "file_slug": "chanh_tuoi_lemon",
            "raw_plate": "raw_sku_lemon.png",
            "prompt": "Pure clean studio product photograph on soft pale lemon-cream seamless pedestal: ONE single sunny yellow round 70g solid air freshener tub with yellow leaf-cutout vented lid matching the yellow tub in the reference (unbranded clean label), accented by a fresh yellow lemon slice beside it, centered 55% of frame. " + ZERO_TEXT_RULE,
            "badge_top": "HƯƠNG CHANH TƯƠI (LEMON) • 70G",
            "sub_bottom": "Khử Mùi Ẩm Mốc Cực Tốt • Nhà Vệ Sinh & Bếp",
        },
        {
            "file_slug": "hoa_hong_rose",
            "raw_plate": "raw_sku_rose.png",
            "prompt": "Pure clean studio product photograph on soft pale blush-white seamless pedestal: ONE single coral-red round 70g solid air freshener tub with coral-red leaf-cutout vented lid matching the red tub in the reference (unbranded clean label), accented by two fresh pink rose petals beside it, centered 55% of frame. " + ZERO_TEXT_RULE,
            "badge_top": "HƯƠNG HOA HỒNG (ROSE) • 70G",
            "sub_bottom": "Ngọt Ngào Sang Trọng • Phòng Ngủ & Bàn Trang Điểm",
        },
        {
            "file_slug": "huong_ngau_nhien",
            "raw_plate": "raw_05_combo.png",
            "badge_top": "HƯƠNG NGẪU NHIÊN (1 HỘP 70G)",
            "sub_bottom": "4 Mùi Hương Thiên Nhiên Dễ Chịu • Giao Ngẫu Nhiên",
        },
    ],
    "m1": {
        "title_l1": "SÁP THƠM PHÒNG 70G",
        "title_l2": "KHỬ MÙI LƯU HƯƠNG",
        "t1_sz": 46, "t2_sz": 46,
        "sub_pill": "4 HƯƠNG THƠM TỰ NHIÊN  •  DẠNG SÁP ĐẶC KHÔNG ĐỔ  •  KHỬ MÙI NHÀ TẮM",
        "zoom1": {"title": "NẮP THOÁNG HỌA TIẾT", "lines": ["Tỏa hương đều dịu nhẹ,", "không nồng gắt khó chịu"]},
        "zoom2": {"title": "SÁP ĐẶC AN TOÀN", "lines": ["Không chảy nước khi đổ,", "không cần điện hay lửa"]},
        "benefits": [
            ("sparkle", "4 MÙI HƯƠNG ĐA DẠNG", "Oải Hương • Chanh • Táo • Hồng"),
            ("shield", "KHỬ MÙI HÔI HIỆU QUẢ", "Nhà vệ sinh, tủ đồ, phòng kín"),
            ("check", "NHỎ GỌN TIỆN ĐẶT MỌI NƠI", "70g dùng bền bỉ nhiều tuần"),
        ],
        "price_card": {
            "ribbon": "HƯƠNG THƠM DỊU NHẸ MỖI NGÀY",
            "orig_price": "55.000₫",
            "hero_price": "37.117₫",
            "hero_unit": "/ HỘP 70G",
            "foot_line": "Chọn đúng hương yêu thích • Đổi trả miễn phí",
        },
    },
    "m2": {
        "title": "4 TẦNG HƯƠNG TỰ NHIÊN — TỎA HƯƠNG ÊM ÁI",
        "sub_pill": "NẮP LỖ THOÁNG TỎA ĐỀU HƯƠNG THƠM KHẮP KHÔNG GIAN PHÒNG",
        "callouts": [
            ("Hương Oải Hương (Tím)", "Dịu nhẹ thư giãn giấc ngủ,", "rất hợp phòng ngủ & tủ quần áo"),
            ("Hương Chanh Tươi (Vàng)", "Thanh mát khử mùi ẩm hiệu quả,", "lý tưởng cho nhà tắm & bếp"),
            ("Hương Hoa Hồng (Đỏ)", "Ngọt ngào tinh tế kiểu Pháp,", "tạo cảm giác sang trọng cho phòng"),
            ("Hương Táo Xanh (Xanh)", "Tươi mới dễ chịu nhẹ nhàng,", "hợp phòng khách, xe hơi & kệ giày"),
        ],
    },
    "m3": {
        "title": "XUA TAN MÙI ẨM MỐC TRONG KHÔNG GIAN KÍN",
        "sub_pill": "CHỈ CẦN MỞ NẮP ĐẶT LÊN KỆ — KHÔNG GIAN THƠM MÁT SUỐT NGÀY DÀI",
        "before_badge": "PHÒNG KÍN BÍ MÙI",
        "after_badge": "THƠM MÁT DỄ CHỊU",
        "before_lines": ["Nhà vệ sinh & tủ quần áo dễ ám mùi ẩm", "Tốn công xịt phòng nhiều lần vẫn bay mùi"],
        "after_lines": ["Tỏa hương liên tục tự nhiên 24/7", "Dạng sáp đặc gọn gàng, sạch sẽ an toàn"],
    },
    "m4": {
        "title": "ĐẶT GỌN MỌI GÓC NHÀ — KHÔNG TỐN DIỆN TÍCH",
        "sub_pill": "PHÙ HỢP PHÒNG TẮM, PHÒNG NGỦ, TỦ QUẦN ÁO & KỆ GIÀY DÉP",
        "tags": ["1. Kệ Nhà Vệ Sinh", "2. Đầu Giường Phòng Ngủ", "3. Tủ Quần Áo Kín", "4. Kệ Giày & Bàn Làm Việc"],
    },
    "m5": {
        "title": "CHỌN HƯƠNG THEO SỞ THÍCH — MUA NHIỀU THÊM LỢI",
        "left_title": "1 HỘP CHỌN MÙI (70G)",
        "left_price": "37.117₫",
        "left_sub": "Oải Hương / Chanh / Hồng / Táo",
        "right_title": "MUA KÈM ĐA PHÒNG",
        "right_price": "37.117₫",
        "right_sub": "Đặt mỗi phòng 1 hương riêng biệt",
    },
    "d1": {
        "title": "KHÔNG GIAN SỐNG THƠM MÁT TỪ CHI TIẾT NHỎ",
        "sub": "Sáp Thơm Phòng 70g — 4 Hương Hoa Quả Dịu Nhẹ Thanh Khiết",
        "card_title": "LÝ DO SÁP THƠM RẮN 70G ĐƯỢC GIA ĐÌNH ƯA CHUỘNG",
        "bullets": [
            "Dạng sáp đặc không đổ tràn, không cần cắm điện hay đốt nến — cực kỳ tiện lợi",
            "4 mùi hương dễ chịu (Oải Hương, Chanh, Hoa Hồng, Táo Xanh) hợp nhiều không gian",
        ],
    },
    "d2": {
        "title": "THIẾT KẾ NẮP THOÁNG & KẾT CẤU SÁP ĐẶC 70G",
        "blk1": {"title": "1. Nắp Lỗ Họa Tiết Chiếc Lá Tỏa Hương Đều", "l1": "Giúp hương thơm khuếch tán tự nhiên, êm dịu khắp góc phòng.", "l2": "Thiết kế tròn nhỏ gọn thẩm mỹ, đặt trên kệ vẫn rất đẹp mắt."},
        "blk2": {"title": "2. Kết Cấu Sáp Rắn Khô Ráo 70g", "l1": "An toàn không lo nghiêng đổ chảy nước lên gỗ hay quần áo.", "l2": "Chỉ cần mở lớp niêm phong là bắt đầu khử mùi & tỏa hương ngay."},
    },
    "d3": {
        "title": "3 BƯỚC SỬ DỤNG CỰC KỲ ĐƠN GIẢN",
        "sub_pill": "ĐẶT TRÊN BỀ MẶT PHẲNG KHÔ RÁO — TRÁNH ÁNH NẮNG TRỰC TIẾP",
        "steps": [
            ("BƯỚC 1", "Mở nắp nhựa họa tiết phía trên và bóc bỏ màng niêm phong bên trong"),
            ("BƯỚC 2", "Đậy lại nắp thoáng khí họa tiết lá vào khớp hộp chắc chắn"),
            ("BƯỚC 3", "Đặt hộp ngay ngắn tại nhà tắm, tủ quần áo, kệ giày hoặc phòng ngủ"),
        ],
    },
    "d4": {
        "specs": [
            ("Tên sản phẩm", "Sáp thơm phòng khử mùi dạng rắn 70g hương thiên nhiên"),
            ("Khối lượng tịnh", "70g / hộp nhỏ gọn dễ đặt trên mọi kệ tủ"),
            ("Phân loại mùi", "Oải Hương (Tím) • Chanh (Vàng) • Hoa Hồng (Đỏ) • Táo Xanh • Ngẫu Nhiên"),
            ("Vị trí dùng", "Nhà vệ sinh, tủ quần áo, phòng ngủ, kệ giày, bàn làm việc"),
            ("Bảo quản", "Đặt nơi khô ráo, tránh nguồn nhiệt & để xa tầm tay trẻ nhỏ"),
        ],
        "trust": [
            "Kiểm tra kỹ nắp hộp & màng niêm phong nguyên vẹn trước khi gửi hàng",
            "Đóng gói chống sốc cẩn thận, giao chuẩn mùi hương theo phân loại đơn",
            "Hỗ trợ đổi trả / hoàn tiền nhanh chóng theo chính sách TikTok Shop",
        ],
    },
    "detail_copy_vi": """✨ SÁP THƠM PHÒNG KHỬ MÙI 70G DẠNG RẮN HƯƠNG THIÊN NHIÊN
• Sáp thơm dạng rắn 70g giúp khử mùi hôi ẩm mốc và mang lại hương thơm dịu nhẹ cho phòng ngủ, nhà vệ sinh, tủ quần áo, kệ giày hoặc bàn làm việc.
• 4 mùi hương tươi mát dễ chọn: Oải Hương (Tím), Chanh Tươi (Vàng), Hoa Hồng (Đỏ), Táo Xanh (Xanh Lá) hoặc giao ngẫu nhiên.
• Thiết kế sáp đặc gọn gàng, không chảy nước, không cần cắm điện hay đốt lửa — chỉ cần bóc màng niêm phong và đặt lên kệ phẳng khô ráo.

💡 LƯU Ý
• Đặt xa tầm tay trẻ em, vật nuôi, thực phẩm và tránh ánh nắng trực tiếp để lưu hương lâu nhất.""",
}

SINK_STRAINER_CFG = {
    "out_slug": "sink_strainer_mesh_v3",
    "product_id": "1739004504648942899",
    "brand_sub": "CLEAN KITCHEN",
    "ref_plates": [REF_DIR / "sink_strainer_mesh_ref_1.jpg", REF_DIR / "sink_strainer_mesh_ref_2.jpg"],
    "palette": {
        "dark": (16, 88, 66, 255),
        "med": (34, 146, 106, 255),
        "pill": (28, 134, 96, 238),
        "ring": (68, 184, 142, 255),
        "tint": (238, 252, 246),
        "ink": (32, 52, 46, 255),
        "accent_badge": (224, 62, 82, 255),
        "price": (16, 102, 74, 255),
        "bg_page": (244, 252, 249, 255),
        "row_alt": (230, 247, 240, 255),
    },
    "plates": [
        ("raw_01_cover.png", (1000, 1000), "1:1",
         "High-end crisp modern kitchen lifestyle editorial photograph. Match the exact white ultra-fine elastic disposable mesh sink strainer bag stretched neatly over a brushed stainless-steel kitchen sink drain basket from the reference image. Right side: smiling young Vietnamese woman in a clean bright minimalist white kitchen lifting a neat mesh bag from a gleaming stainless sink effortlessly keeping hands clean. Clean top 20% and lower-right for typography. " + ZERO_TEXT_RULE),
        ("raw_02_macro.png", (1000, 1000), "1:1",
         "Ultra-sharp studio macro product photograph on a pale mint-white countertop: clean stainless sink strainer basket fitted with the exact white ultra-fine elastic mesh filter bag from the reference, beside neat stacks of white folded disposable mesh filter bags showing fine uniform weave and elastic cuff. Bright crisp daylight, generous top/bottom negative space. " + ZERO_TEXT_RULE),
        ("raw_03_before_after.png", (1000, 1000), "1:1",
         "Clean 50/50 split kitchen sink drain comparison photograph. Left half: bare metal sink basket clogged with messy wet food bits sticking inside metal holes, hard to scoop out by hand. Right half: exact white fine-mesh elastic strainer bag from the reference stretched cleanly over the stainless basket catching vegetable scraps cleanly, ready to lift out in 3 seconds with clean hands. " + ZERO_TEXT_RULE),
        ("raw_04_4scenes.png", (1000, 1000), "1:1",
         "Clean 2x2 photographic grid collage with crisp white borders showing 4 practical uses of the exact white elastic fine-mesh sink filter bag from the reference: Top-left: stretched on round stainless kitchen sink basket; Top-right: stretched on square/triangular sink corner rack; Bottom-left: catching fine tea leaves and rice grains cleanly; Bottom-right: lifting full mesh bag cleanly into trash bin with spotless hands. " + ZERO_TEXT_RULE),
        ("raw_05_combo.png", (1000, 1000), "1:1",
         "High-key commercial studio product lineup on clean white marble kitchen counter: neat translucent packs of abundant white fine-mesh sink strainer bags arranged cleanly beside one stainless sink basket wearing a fitted mesh bag from the reference. Clean upper 22% and lower 35% for typography. " + ZERO_TEXT_RULE),
        ("raw_zoom_1.png", (420, 420), "1:1",
         "Extreme macro close-up of the ultra-fine dense white polyester mesh weave from the reference trapping tiny tea leaves while letting clear water pass rapidly. " + ZERO_TEXT_RULE),
        ("raw_zoom_2.png", (420, 420), "1:1",
         "Close-up of clean hands gently stretching the elastic top rim of the white mesh filter bag showing strong tear-resistant elasticity. " + ZERO_TEXT_RULE),
        ("raw_detail_01_story.png", (1000, 1200), "3:4",
         "Sunlit modern Vietnamese apartment kitchen editorial shot: young Vietnamese woman smiling beside a spotless stainless steel kitchen sink with the exact white fine-mesh strainer bag neatly fitted in the drain basket. Bright airy top 22% and lower 20%. " + ZERO_TEXT_RULE),
        ("raw_detail_02_steps.png", (1000, 1200), "3:4",
         "Clean 3-row horizontal editorial photo storyboard separated by white bands showing 3 effortless steps with the exact white mesh sink strainer bag from the reference: Row 1: Stretching the elastic mesh bag neatly over the stainless sink drain basket; Row 2: Rinsing dishes & vegetables as the mesh traps food scraps cleanly; Row 3: Lifting the mesh bag by its clean rim and discarding in 3 seconds without dirtying hands. " + ZERO_TEXT_RULE),
    ],
    "sku_cards": [
        {
            "file_slug": "goi_tieu_chuan",
            "raw_plate": "raw_02_macro.png",
            "badge_top": "TÚI LỌC RÁC BỒN RỬA LƯỚI MỊN",
            "sub_bottom": "Co Giãn Mọi Giỏ Lọc • Chống Tắc Ống Thoát Nước",
        },
        {
            "file_slug": "combo_sieu_nhieu",
            "raw_plate": "raw_05_combo.png",
            "badge_top": "COMBO TIẾT KIỆM DÙNG NHIỀU THÁNG",
            "sub_bottom": "Lưới Siêu Mịn Giữ Cả Cặn Trà • Nhấc Bỏ 3 Giây Không Bẩn Tay",
        },
    ],
    "m1": {
        "title_l1": "TÚI LỌC RÁC BỒN RỬA",
        "title_l2": "LƯỚI MỊN CO GIÃN",
        "t1_sz": 44, "t2_sz": 46,
        "sub_pill": "CHỐNG TẮC ĐƯỜNG ỐNG  •  KHÔNG BẨN TAY  •  VỪA MỌI GIỎ LỌC BẾP",
        "zoom1": {"title": "MẮT LƯỚI SIÊU MỊN", "lines": ["Giữ sạch vụn thức ăn,", "cặn trà & hạt cơm nhỏ"]},
        "zoom2": {"title": "CO GIÃN DAI BỀN", "lines": ["Bọc khít giỏ tròn, vuông,", "nhấc lên không lo rách"]},
        "benefits": [
            ("shield", "NGĂN TẮC NGHẼN ỐNG", "Giảm hẳn chi phí thông cống"),
            ("sparkle", "NHẤC BỎ TRONG 3 GIÂY", "Không phải móc rác bẩn tay"),
            ("check", "DÙNG SIÊU TIẾT KIỆM", "Chỉ vài trăm đồng mỗi ngày"),
        ],
        "price_card": {
            "ribbon": "TRỢ THỦ BẾP SẠCH MỖI NGÀY",
            "orig_price": "69.000₫",
            "hero_price": "37.896₫",
            "hero_unit": "/ GÓI LỚN",
            "foot_line": "Nhiều quy cách gói tiết kiệm • Đổi trả miễn phí",
        },
    },
    "m2": {
        "title": "LƯỚI MỊN ĐÀN HỒI — CHẶN RÁC NHƯNG THOÁT NƯỚC NHANH",
        "sub_pill": "GIỮ GỌN VỤN THỨC ĂN, DẦU MỠ & CẶN TRÀ — BỒN RỬA LUÔN SẠCH BÓNG",
        "callouts": [
            ("Sợi Lưới Mịn Không Sót Cặn", "Lọc sạch từ vỏ rau, cơm thừa", "đến bã trà và vụn thức ăn nhỏ"),
            ("Miệng Chun Đàn Hồi Mạnh", "Ôm chắc thành giỏ lọc inox,", "không bị tụt khi xả nước mạnh"),
            ("Dai Bền Khó Rách Vỡ", "Chịu được sức nặng rác ướt", "khi nhấc gọn ra khỏi bồn rửa"),
            ("Thoát Nước Siêu Nhanh", "Không gây ứ đọng nước bẩn", "trong bồn khi rửa chén bát"),
        ],
    },
    "m3": {
        "title": "HẾT CẢNH MÓC RÁC BỒN RỬA BẰNG TAY KHÔNG",
        "sub_pill": "CHỈ CẦN NHẤC TÚI BỎ ĐI — GIỎ LỌC INOX LÚC NÀO CŨNG SẠCH NHƯ MỚI",
        "before_badge": "KHÔNG DÙNG TÚI LỌC",
        "after_badge": "CÓ TÚI LỌC LƯỚI MỊN",
        "before_lines": ["Rác kẹt lỗ giỏ inox gây hôi, phải cọ rửa", "Vụn thức ăn lọt xuống gây tắc ống thoát"],
        "after_lines": ["Nhấc gọn túi bỏ thùng rác trong 3 giây", "Giỏ lọc sạch bong, đường ống luôn thông thoáng"],
    },
    "m4": {
        "title": "CO GIÃN VỪA VẶN NHIỀU LOẠI GIỎ LỌC BẾP",
        "sub_pill": "DÙNG ĐƯỢC CHO GIỎ TRÒN, GIỎ VUÔNG & KỆ GÓC BỒN RỬA BÁT",
        "tags": ["1. Giỏ Lọc Inox Tròn", "2. Kệ Góc Tam Giác", "3. Lọc Bã Trà & Cơm", "4. Nhấc Bỏ Sạch Tay"],
    },
    "m5": {
        "title": "CHỌN GÓI PHÙ HỢP — DÙNG THOẢI MÁI NHIỀU THÁNG",
        "left_title": "GÓI DÙNG THỬ",
        "left_price": "37.896₫",
        "left_sub": "Gọn nhẹ tiện trải nghiệm",
        "right_title": "COMBO TIẾT KIỆM",
        "right_price": "53.479₫",
        "right_sub": "Số lượng lớn dùng nhiều tháng",
    },
    "d1": {
        "title": "BÍ QUYẾT BỒN RỬA BÁT SẠCH BÓNG KHÔNG BAO GIỜ TẮC",
        "sub": "Túi Lọc Rác Lưới Mịn Co Giãn — Giải Phóng Đôi Tay Nội Trợ",
        "card_title": "TẠI SAO NHÀ BẾP HIỆN ĐẠI ĐỀU DÙNG TÚI LỌC RÁC BỒN RỬA?",
        "bullets": [
            "Ngăn triệt để vụn thức ăn, cặn trà và tóc trôi xuống làm tắc nghẽn đường ống bồn rửa",
            "Không cần dùng tay móc rác ướt hay cọ giỏ inox — nhấc túi thay mới chỉ mất 3 giây",
        ],
    },
    "d2": {
        "title": "CHI TIẾT SỢI LƯỚI SIÊU MỊN & VIỀN CHUN CO GIÃN",
        "blk1": {"title": "1. Mắt Lưới Dệt Mịn Thoát Nước Cực Nhanh", "l1": "Lọc giữ cả những mảnh vụn nhỏ li ti mà vẫn đảm bảo xả nước trơn tru.", "l2": "Hạn chế tối đa mảng bám dầu mỡ đóng lâu ngày trong đường ống."},
        "blk2": {"title": "2. Độ Co Giãn Cao — Bọc Chặt Không Bung", "l1": "Ôm khít nhiều kích thước giỏ lọc inox, nhựa tròn hoặc vuông.", "l2": "Sợi lưới dẻo dai chịu tải tốt, nhấc lên bỏ rác không lo bục đáy."},
    },
    "d3": {
        "title": "3 BƯỚC SỬ DỤNG NHANH GỌN MỖI NGÀY",
        "sub_pill": "THAY MỚI MỖI NGÀY ĐỂ GIAN BẾP LUÔN KHÔ RÁO & KHÔNG MÙI HÔI",
        "steps": [
            ("BƯỚC 1", "Bọc túi lưới co giãn trùm gọn vào giỏ lọc rác của bồn rửa bát"),
            ("BƯỚC 2", "Rửa chén bát, rau củ bình thường — túi lưới tự giữ toàn bộ rác thừa"),
            ("BƯỚC 3", "Khi đầy chỉ cần nhấc túi lên bỏ vào thùng rác và thay túi mới trong 3 giây"),
        ],
    },
    "d4": {
        "specs": [
            ("Tên sản phẩm", "Túi lọc rác bồn rửa bát lưới mịn co giãn chống tắc đường ống"),
            ("Chất liệu", "Sợi lưới Polyester mịn dẻo dai, độ đàn hồi cao, an toàn"),
            ("Tương thích", "Hầu hết các loại giỏ lọc rác inox, nhựa tròn/vuông & kệ góc"),
            ("Công dụng", "Lọc vụn thức ăn, cặn trà, dầu mỡ, tóc — chống tắc bồn rửa"),
            ("Quy cách", "Nhiều phân loại gói tiết kiệm tùy chọn trong giỏ hàng"),
        ],
        "trust": [
            "Đóng gói sạch sẽ gọn gàng, kiểm tra đủ số lượng gói theo phân loại đơn",
            "Sợi lưới chuẩn mịn dẻo dai, không dễ rách như loại lưới quá mỏng",
            "Hỗ trợ đổi trả / hoàn tiền nhanh chóng theo chính sách TikTok Shop",
        ],
    },
    "detail_copy_vi": """✨ TÚI LỌC RÁC BỒN RỬA BÁT LƯỚI MỊN CO GIÃN CHỐNG TẮC ĐƯỜNG ỐNG
• Mắt lưới siêu mịn giữ sạch vụn thức ăn, cặn trà, vỏ rau củ và tóc — bảo vệ đường ống thoát nước nhà bếp luôn thông thoáng.
• Viền chun co giãn linh hoạt vừa vặn hầu hết các loại giỏ lọc rác inox, nhựa tròn/vuông và kệ góc tam giác.
• Khi rác đầy chỉ cần nhấc gọn túi bỏ vào thùng rác trong 3 giây — không bẩn tay, không cần cọ rửa giỏ lọc mỗi ngày.

📦 QUY CÁCH ĐA DẠNG
• Nhiều phân loại gói tiết kiệm dùng thoải mái nhiều tháng cho cả gia đình.""",
}

CREVICE_BRUSH_CFG = {
    "out_slug": "crevice_brush_set_v3",
    "product_id": "1739004406653551923",
    "brand_sub": "DEEP CLEAN",
    "ref_plates": [REF_DIR / "crevice_brush_set_ref_1.jpg", REF_DIR / "crevice_brush_set_ref_2.jpg"],
    "palette": {
        "dark": (30, 40, 56, 255),
        "med": (58, 92, 128, 255),
        "pill": (46, 78, 114, 238),
        "ring": (92, 134, 174, 255),
        "tint": (242, 246, 251),
        "ink": (38, 44, 54, 255),
        "accent_badge": (222, 64, 72, 255),
        "price": (28, 62, 108, 255),
        "bg_page": (246, 248, 252, 255),
        "row_alt": (234, 240, 248, 255),
    },
    "plates": [
        ("raw_01_cover.png", (1000, 1000), "1:1",
         "High-end minimalist Japanese home-cleaning editorial photograph. Match the exact slim 22cm flat hard-bristle crevice brushes (black ergonomic handles with black or white stiff bristles) and 16.5cm small 3-color stove brushes (red, yellow, black handles) from the reference image. Right side: smiling young Vietnamese woman in clean apron holding the slim flat black-handle crevice brush scrubbing sparkling clean window tracks and faucet base in a sunlit modern white kitchen. Clean upper 20% and lower-right for typography. " + ZERO_TEXT_RULE),
        ("raw_02_macro.png", (1000, 1000), "1:1",
         "Ultra-sharp studio macro product photograph on a pale cool-gray architectural stone pedestal: centered hero arrangement of the exact slim flat hard-bristle crevice brushes (black ergonomic handle with black stiff bristles & white stiff bristles) plus the 3-color small stove brushes (red, yellow, black handles) from the reference image. Crisp lighting showcasing the ultra-thin angled flat bristle profile. Generous top/bottom negative space. " + ZERO_TEXT_RULE),
        ("raw_03_before_after.png", (1000, 1000), "1:1",
         "Clean 50/50 split household gap cleaning comparison photograph. Left half: dirty dark grease and grime stuck inside aluminum window track and around kitchen faucet base. Right half: gleaming spotless white-bright window track and clean chrome faucet base freshly scrubbed with the exact slim flat black-handle hard-bristle crevice brush from the reference. " + ZERO_TEXT_RULE),
        ("raw_04_4scenes.png", (1000, 1000), "1:1",
         "Clean 2x2 photographic grid collage with crisp white borders showing 4 tight household gaps being cleaned by the exact slim flat hard-bristle crevice brushes from the reference: Top-left: sliding window rail track; Top-right: narrow gap around bathroom faucet base; Bottom-left: kitchen gas stove burner crevices; Bottom-right: bathroom ceramic tile grout lines. Bright clean daylight. " + ZERO_TEXT_RULE),
        ("raw_05_combo.png", (1000, 1000), "1:1",
         "High-key studio product flatlay on pale stone surface: neatly organized multi-brush cleaning toolkit featuring the exact slim black-handle crevice brushes, 3-color stove wire brushes (red/yellow/black), and compact flat scrapers from the reference. Clean upper 22% and lower 35% for typography. " + ZERO_TEXT_RULE),
        ("raw_zoom_1.png", (420, 420), "1:1",
         "Extreme macro close-up of the ultra-thin angled stiff flat bristles of the exact black-handle crevice brush from the reference, showing dense firm bristles aligned in a razor-slim line. " + ZERO_TEXT_RULE),
        ("raw_zoom_2.png", (420, 420), "1:1",
         "Macro close-up of the ergonomic non-slip curved black handle with built-in hanging hole at the end of the crevice brush from the reference. " + ZERO_TEXT_RULE),
        ("raw_detail_01_story.png", (1000, 1200), "3:4",
         "Sunlit modern Vietnamese kitchen & balcony editorial portrait: clean white marble counter and sliding glass window frame with the exact slim flat crevice brushes neatly organized in a minimalist ceramic holder beside the sink. Airy negative space top 22% and bottom 20%. " + ZERO_TEXT_RULE),
        ("raw_detail_02_steps.png", (1000, 1200), "3:4",
         "Clean 3-row horizontal editorial photo storyboard separated by white bands showing 3 cleaning steps with the exact slim flat crevice brush from the reference: Row 1: Spraying light water/soap into narrow window rail or faucet gap; Row 2: Scrubbing deeply into the narrow crevice with the angled stiff flat bristles; Row 3: Wiping clean and hanging the rinsed brush by its handle hole. " + ZERO_TEXT_RULE),
    ],
    "sku_cards": [
        {
            "file_slug": "bo_co_khe_ho_chuyen_dung",
            "raw_plate": "raw_02_macro.png",
            "badge_top": "BÀN CHẢI CỌ KHE HỞ LÔNG CỨNG",
            "sub_bottom": "Đầu Cọ Dẹt Siêu Mảnh • Chà Sạch Rãnh Cửa & Chân Vòi",
        },
        {
            "file_slug": "combo_nhieu_mon_bep_tam",
            "raw_plate": "raw_05_combo.png",
            "badge_top": "COMBO ĐA NĂNG BẾP GA & NHÀ TẮM",
            "sub_bottom": "Cọ Khe Hở + Cọ Bếp 3 Màu + Xẻng Cạo Vết Bẩn Cứng Đầu",
        },
    ],
    "m1": {
        "title_l1": "BỘ BÀN CHẢI CỌ KHE HỞ",
        "title_l2": "LÔNG CỨNG ĐA NĂNG",
        "t1_sz": 42, "t2_sz": 44,
        "sub_pill": "ĐẦU CỌ DẸT SIÊU MẢNH  •  LEN MỌI NGÓC NGÁCH  •  ĐÁNH BAY MẢNG BÁM",
        "zoom1": {"title": "LÔNG CỨNG BỀN BỈ", "lines": ["Đầu dẹt nghiêng nhẹ,", "len sâu mọi khe rãnh hẹp"]},
        "zoom2": {"title": "CÁN CẦM CHẮC TAY", "lines": ["Thiết kế chống trượt,", "có lỗ treo phơi gọn gàng"]},
        "benefits": [
            ("sparkle", "CHÀ SẠCH KHE KHÓ RỬA", "Rãnh cửa sổ, chân vòi, kẽ gạch"),
            ("shield", "LÔNG CHẢI KHÓ XÙ GÃY", "Tì lực mạnh đánh bật vết ố lì"),
            ("check", "NHIỀU COMBO CHUYÊN DỤNG", "Cọ khe, cọ bếp ga & xẻng cạo"),
        ],
        "price_card": {
            "ribbon": "CHUYÊN GIA LÀM SẠCH GÓC KHUẤT",
            "orig_price": "59.000₫",
            "hero_price": "35.753₫",
            "hero_unit": "/ BỘ COMBO",
            "foot_line": "Đa dạng combo 5–12 món • Đổi trả miễn phí",
        },
    },
    "m2": {
        "title": "THIẾT KẾ ĐẦU DẸT CHUYÊN TRỊ KHE RÃNH SIÊU HẸP",
        "sub_pill": "NƠI KHĂN LAU KHÔNG CHẠM TỚI — BÀN CHẢI LÔNG CỨNG XỬ LÝ GỌN",
        "callouts": [
            ("Đầu Cọ Mảnh Dẹt 15°", "Dễ dàng luồn sâu vào rãnh trượt", "cửa kính & chân vòi bồn rửa"),
            ("Lông Cước Cứng Dày Đều", "Đánh bật cặn bẩn, nấm mốc đen", "trên ron gạch mà không xù lông"),
            ("Tay Cầm Công Thái Học", "Cầm đầm tay, tạo lực chà tốt,", "không trơn trượt khi dính xà phòng"),
            ("Bộ Dụng Cụ Phối Hợp", "Nhiều combo kèm cọ bếp 3 màu", "và xẻng cạo dầu mỡ cháy khét"),
        ],
    },
    "m3": {
        "title": "XỬ LÝ SẠCH TẬN GỐC CÁC VẾT BẨN KHE RÃNH",
        "sub_pill": "TẠM BIỆT RÃNH CỬA ĐEN KỊT & CHÂN VÒI NƯỚC ĐÓNG RÊU MỐC",
        "before_badge": "TRƯỚC KHI CỌ",
        "after_badge": "SAU KHI CHÀ SẠCH",
        "before_lines": ["Bụi bẩn, nấm mốc tích tụ trong khe hẹp", "Bàn chải thường quá to không chui lọt"],
        "after_lines": ["Rãnh cửa sổ & chân vòi sáng bóng như mới", "Chà nhẹ nhàng nhanh gọn, tiết kiệm thời gian"],
    },
    "m4": {
        "title": "4 KHU VỰC CỌ RỬA HIỆU QUẢ NHẤT TRONG NHÀ",
        "sub_pill": "PHÒNG BẾP, PHÒNG TẮM, CỬA SỔ ĐỀU SẠCH BONG KHÔNG GÓC CHẾT",
        "tags": ["1. Rãnh Trượt Cửa Sổ", "2. Khe Chân Vòi Nước", "3. Kẽ Bếp Ga & Đáy Nồi", "4. Đường Ron Gạch Men"],
    },
    "m5": {
        "title": "ĐA DẠNG BỘ COMBO — ĐÁP ỨNG MỌI NHU CẦU DỌN NHÀ",
        "left_title": "BỘ CỌ KHE TIÊU CHUẨN",
        "left_price": "35.753₫",
        "left_sub": "Gọn nhẹ cho khe cửa & bồn rửa",
        "right_title": "COMBO ĐẦY ĐỦ BẾP & TẮM",
        "right_price": "59.000₫+",
        "right_sub": "Cọ khe + Cọ bếp + Xẻng cạo đa năng",
    },
    "d1": {
        "title": "DỌN SẠCH MỌI NGÓC NGÁCH KHÓ NHẤT TRONG NHÀ",
        "sub": "Bộ Bàn Chải Cọ Khe Hở Lông Cứng — Gọn Nhẹ Nhưng Cực Kỳ Hiệu Quả",
        "card_title": "ĐIỂM KHÁC BIỆT CỦA BÀN CHẢI CỌ KHE CHUYÊN DỤNG",
        "bullets": [
            "Đầu cọ dẹt mảnh kết hợp lông chải cứng dày giúp len lỏi vào mọi rãnh hẹp chỉ vài milimet",
            "Nhiều phân loại combo phối hợp cọ khe, cọ bếp ga và xẻng cạo cho cả nhà bếp lẫn nhà tắm",
        ],
    },
    "d2": {
        "title": "CHI TIẾT ĐẦU LÔNG CỨNG & TAY CẦM CÓ LỖ TREO",
        "blk1": {"title": "1. Đầu Lông Cước Cứng Sắp Xếp Dày Khít", "l1": "Tập trung lực ma sát vào đúng đường rãnh hẹp, cọ sạch nhanh gấp nhiều lần.", "l2": "Không dễ bẹp đầu hay rụng sợi khi chà các vết bẩn bám chặt lâu ngày."},
        "blk2": {"title": "2. Tay Cầm Cong Vừa Vặn & Có Lỗ Treo", "l1": "Cầm chắc chắn ngay cả khi ướt, bảo vệ ngón tay không va vào cạnh sắc.", "l2": "Rửa sạch dễ dàng sau khi dùng và treo gọn lên móc cho mau khô."},
    },
    "d3": {
        "title": "3 BƯỚC LÀM SẠCH KHE RÃNH SÁNG NHƯ MỚI",
        "sub_pill": "KẾT HỢP NƯỚC RỬA CHÉN HOẶC DUNG DỊCH TẨY NHẸ ĐỂ ĐẠT HIỆU QUẢ TỐI ĐA",
        "steps": [
            ("BƯỚC 1", "Làm ướt khe rãnh cửa sổ, chân vòi hoặc bếp ga bằng nước/xà phòng nhẹ"),
            ("BƯỚC 2", "Dùng đầu cọ dẹt lông cứng chà dọc theo khe để đánh bật bụi bẩn & rêu mốc"),
            ("BƯỚC 3", "Lau sạch lại bằng khăn ẩm, xả sạch bàn chải và treo gọn lên giá"),
        ],
    },
    "d4": {
        "specs": [
            ("Tên sản phẩm", "Bộ bàn chải cọ khe hở lông cứng chuyên dụng nhà bếp & nhà tắm"),
            ("Chiều dài", "Cọ khe ~22cm • Cọ bếp 3 màu ~16.5cm • Xẻng cạo ~16cm"),
            ("Chất liệu", "Lông chải sợi cứng bền bỉ + tay cầm nhựa chống trượt có lỗ treo"),
            ("Ứng dụng", "Rãnh cửa sổ, chân vòi sen, kẽ bồn rửa, bếp ga, đường ron gạch"),
            ("Phân loại", "Nhiều lựa chọn lẻ & combo tiết kiệm tùy chọn trong giỏ hàng"),
        ],
        "trust": [
            "Kiểm tra đủ số lượng món & đúng loại cọ theo phân loại khách hàng chọn",
            "Đóng gói gọn gàng chống gãy cán trong suốt quá trình vận chuyển",
            "Hỗ trợ đổi trả / hoàn tiền nhanh chóng theo chính sách TikTok Shop",
        ],
    },
    "detail_copy_vi": """✨ BỘ BÀN CHẢI CỌ KHE HỞ LÔNG CỨNG CHUYÊN DỤNG NHÀ BẾP & NHÀ TẮM
• Đầu cọ dẹt siêu mảnh dễ dàng len sâu vào rãnh cửa sổ, khe ron gạch lát nền, chân vòi nước, viền bồn rửa và kẽ bếp ga.
• Lông chải cứng bền bỉ giúp đánh bay cặn bẩn, dầu mỡ và nấm mốc bám lâu ngày mà không lo xù lông.
• Tay cầm công thái học cầm chắc tay, cuối cán có lỗ treo phơi khô gọn gàng sau khi sử dụng.
• Đa dạng phân loại combo (cọ khe lông đen/trắng, cọ bếp 3 màu, xẻng cạo vết bẩn) đáp ứng trọn vẹn nhu cầu vệ sinh gia đình.""",
}

FOOD_COVER_CFG = {
    "out_slug": "elastic_food_cover_v3",
    "product_id": "1739004863270061363",
    "brand_sub": "FRESH KITCHEN",
    "ref_plates": [REF_DIR / "elastic_food_cover_ref_1.jpg", REF_DIR / "elastic_food_cover_ref_2.jpg"],
    "palette": {
        "dark": (24, 94, 52, 255),
        "med": (48, 152, 82, 255),
        "pill": (40, 140, 74, 238),
        "ring": (96, 188, 118, 255),
        "tint": (240, 252, 243),
        "ink": (34, 52, 40, 255),
        "accent_badge": (228, 72, 62, 255),
        "price": (24, 108, 56, 255),
        "bg_page": (246, 253, 248, 255),
        "row_alt": (232, 248, 237, 255),
    },
    "plates": [
        ("raw_01_cover.png", (1000, 1000), "1:1",
         "High-end fresh modern kitchen editorial photograph. Match the exact crystal-clear thick food-grade PE elastic shower-cap-style bowl covers stretched cleanly over ceramic bowls and plates of vibrant fresh watermelon slices, red cherry tomatoes, and sliced mango inside an organized bright refrigerator from the reference image. Right side: smiling young Vietnamese woman in crisp pastel kitchen outfit effortlessly stretching a clear elastic cover over a bowl of fresh fruit in 2 seconds. Clean upper 20% and lower-right for typography. " + ZERO_TEXT_RULE),
        ("raw_02_macro.png", (1000, 1000), "1:1",
         "Ultra-sharp studio macro product photograph on a pale mint-cream marble counter: clear thick food-grade PE elastic food cover stretched taut over a white porcelain bowl of fresh colorful berries and fruit, showing the crystal clarity of the thick film and tightly gathered elastic rim gripping the bowl edge, beside a neat generous bundle of folded transparent elastic covers. Generous top/bottom negative space. " + ZERO_TEXT_RULE),
        ("raw_03_before_after.png", (1000, 1000), "1:1",
         "Clean 50/50 split kitchen food-wrapping comparison photograph. Left half: messy tangled roll of traditional cling wrap sticking to itself awkwardly over a bowl. Right half: neat crystal-clear elastic-rim PE food cover from the reference snapped cleanly over a bowl of fresh fruit in 2 seconds with zero tangling, tidy refrigerator shelf. " + ZERO_TEXT_RULE),
        ("raw_04_4scenes.png", (1000, 1000), "1:1",
         "Clean 2x2 photographic grid collage with crisp white borders showing 4 uses of the exact clear elastic PE food cover from the reference: Top-left: covering half a fresh red watermelon cleanly; Top-right: covering oval dinner plates & soup bowls in fridge; Bottom-left: protecting outdoor picnic fruit platter from dust & insects; Bottom-right: organized clean refrigerator shelves with multiple covered bowls. " + ZERO_TEXT_RULE),
        ("raw_05_combo.png", (1000, 1000), "1:1",
         "High-key studio commercial photograph on a light clean kitchen counter: generous plump clear storage packs filled with 300 and 600 transparent thick elastic PE food covers arranged neatly next to two covered white bowls of fresh fruit from the reference. Clean upper 22% and lower 35% for typography. " + ZERO_TEXT_RULE),
        ("raw_zoom_1.png", (420, 420), "1:1",
         "Extreme macro close-up of the strong gathered elastic band rim of the clear food cover gripping tightly around the smooth rim of a ceramic bowl. " + ZERO_TEXT_RULE),
        ("raw_zoom_2.png", (420, 420), "1:1",
         "Close-up of clean hands pulling the transparent thick PE elastic food cover gently outward showing high tensile strength and crystal clarity without tearing. " + ZERO_TEXT_RULE),
        ("raw_detail_01_story.png", (1000, 1200), "3:4",
         "Sunlit modern Vietnamese kitchen editorial shot: open clean white refrigerator filled with neatly covered bowls of fresh colorful watermelon, mango, vegetables, and cooked dishes wearing the exact clear elastic food covers from the reference, smiling young Vietnamese woman placing a covered bowl inside. Airy negative space top 22% and bottom 20%. " + ZERO_TEXT_RULE),
        ("raw_detail_02_steps.png", (1000, 1200), "3:4",
         "Clean 3-row horizontal editorial photo storyboard separated by white bands showing 3 effortless 2-second steps with the exact clear elastic PE food cover from the reference: Row 1: Taking one folded clear elastic cover from the bulk pack; Row 2: Stretching the elastic mouth wide over any bowl, plate, or cut watermelon; Row 3: Releasing so it hugs the rim tightly and placing neatly into the refrigerator. " + ZERO_TEXT_RULE),
    ],
    "sku_cards": [
        {
            "file_slug": "goi_300_cai",
            "raw_plate": "raw_02_macro.png",
            "badge_top": "GÓI 300 CÁI — DÀY DẶN CO GIÃN",
            "sub_bottom": "Bọc Bát Đĩa 10–26cm Trong 2 Giây • 75.879₫",
        },
        {
            "file_slug": "goi_600_cai",
            "raw_plate": "raw_05_combo.png",
            "badge_top": "GÓI ĐẠI 600 CÁI — SIÊU TIẾT KIỆM",
            "sub_bottom": "Gấp Đôi Số Lượng Chỉ Thêm 3K • 78.801₫",
        },
    ],
    "m1": {
        "title_l1": "TẤM PHỦ BỌC BÁT ĐĨA",
        "title_l2": "CO GIÃN CHỐNG BỤI",
        "t1_sz": 44, "t2_sz": 46,
        "sub_pill": "BỌC KÍN TRONG 2 GIÂY  •  NHỰA PE DÀY DAI  •  GIỮ TỦ LẠNH KHÔNG ÁM MÙI",
        "zoom1": {"title": "VIỀN CHUN CO GIÃN", "lines": ["Ôm khít bát, đĩa, nồi,", "trái cây từ 10 đến 26cm"]},
        "zoom2": {"title": "PE DÀY DAI KHÔNG MÙI", "lines": ["Trong suốt sạch sẽ,", "chống bụi & côn trùng tốt"]},
        "benefits": [
            ("sparkle", "NHANH GẤP 5 LẦN MÀNG CUỘN", "Không cần cắt, không bị rối dính"),
            ("shield", "GIỮ TƯƠI & CHỐNG ÁM MÙI", "Tủ lạnh gọn gàng, sạch sẽ"),
            ("check", "COMBO 300 / 600 CÁI", "Dùng thoải mái cả nửa năm"),
        ],
        "price_card": {
            "ribbon": "GÓI ĐẠI 600 CÁI SIÊU HỜI",
            "orig_price": "115.000₫",
            "hero_price": "75.879₫",
            "hero_unit": "/ 300 CÁI",
            "foot_line": "Gói 600 cái chỉ 78.801₫ • Đổi trả miễn phí",
        },
    },
    "m2": {
        "title": "CHẤT LIỆU PE DÀY DẶN & MIỆNG CHUN CO GIÃN RỘNG",
        "sub_pill": "THAY THẾ HOÀN HẢO MÀNG BỌC CUỘN TRUYỀN THỐNG HAY BỊ DÍNH RỐI",
        "callouts": [
            ("Độ Trong Suốt Cao", "Dễ dàng nhìn thấy món ăn bên trong", "tủ lạnh mà không cần mở ra xem"),
            ("Viền Chun Co Giãn Mạnh", "Kéo giãn linh hoạt vừa bát tròn,", "đĩa bầu dục, tô canh & nửa dưa hấu"),
            ("Dày Dai Khó Rách Bục", "Chịu lực kéo tốt, kín khít giúp", "hạn chế khô mặt đồ ăn & bay mùi"),
            ("Đóng Gói 300–600 Chiếc", "Siêu tiết kiệm cho gia đình,", "tiệc ngoài trời & mang đi dã ngoại"),
        ],
    },
    "m3": {
        "title": "NHANH GỌN GẤP 5 LẦN MÀNG BỌC CUỘN THÔNG THƯỜNG",
        "sub_pill": "CHỈ MẤT 2 GIÂY KÉO BỌC — KHÔNG CẦN DAO CẮT, KHÔNG DÍNH NHĂN NHÚM",
        "before_badge": "MÀNG CUỘN CŨ",
        "after_badge": "TẤM PHỦ CO GIÃN",
        "before_lines": ["Hay xoắn dính vào nhau cực kỳ khó xé", "Bọc mất thời gian, dễ bung mép đĩa"],
        "after_lines": ["Lấy 1 cái trùm lên trong 2 giây là kín mít", "Tủ lạnh gọn gàng, thực phẩm tươi ngon lâu hơn"],
    },
    "m4": {
        "title": "BỌC GỌN MỌI KÍCH CỠ BÁT ĐĨA & TRÁI CÂY",
        "sub_pill": "DÙNG TRONG TỦ LẠNH, BÀN ĂN GIA ĐÌNH & CÁC BUỔI TIỆC DÃ NGOẠI",
        "tags": ["1. Bọc Trái Cây Cắt Sẵn", "2. Bọc Bát Đĩa Tủ Lạnh", "3. Che Bụi Tiệc Ngoài Trời", "4. Tủ Lạnh Gọn Không Mùi"],
    },
    "m5": {
        "title": "GÓI 600 CÁI CHỈ THÊM 3K — GẤP ĐÔI SỐ LƯỢNG",
        "left_title": "GÓI 300 CÁI",
        "left_price": "75.879₫",
        "left_sub": "~252₫ / cái tiện lợi",
        "right_title": "GÓI ĐẠI 600 CÁI",
        "right_price": "78.801₫",
        "right_sub": "Chỉ ~131₫/cái — Rẻ hơn 48%!",
    },
    "d1": {
        "title": "TỦ LẠNH GỌN SẠCH, THỨC ĂN TƯƠI LÂU KHÔNG ÁM MÙI",
        "sub": "Tấm Phủ Bọc Co Giãn Chống Bụi — Chạm Là Bọc Kín Trong 2 Giây",
        "card_title": "VÌ SAO MỌI GIAN BẾP ĐỀU ĐANG CHUYỂN SANG BỌC CHUN CO GIÃN?",
        "bullets": [
            "Tạm biệt cảnh màng bọc cuộn rối dính khó xé — trùm 1 thao tác kín mọi kích cỡ bát đĩa",
            "Chống bụi bẩn, côn trùng bàn ăn và ngăn mùi thức ăn lẫn vào nhau trong tủ lạnh",
        ],
    },
    "d2": {
        "title": "CHI TIẾT MÀNG PE DÀY TRONG & ĐỘ ĐÀN HỒI MIỆNG CHUN",
        "blk1": {"title": "1. Viền Chun Ôm Khít Mọi Hình Dáng", "l1": "Bọc chắc từ chén nhỏ, đĩa vuông, tô canh lớn đến nửa quả dưa hấu.", "l2": "Không dễ tuột mép khi xếp chồng hoặc di chuyển trong tủ lạnh."},
        "blk2": {"title": "2. Màng PE Dày Dặn Không Mùi Hắc", "l1": "Màng trong suốt dẻo dai giúp giữ ẩm tự nhiên cho rau củ, hoa quả.", "l2": "An toàn, gọn nhẹ, dùng xong thu gọn vệ sinh cực nhanh."},
    },
    "d3": {
        "title": "BỌC KÍN THỰC PHẨM CHỈ TRONG 2 GIÂY VỚI 3 BƯỚC",
        "sub_pill": "AI CŨNG DÙNG ĐƯỢC NGAY — TIỆN LỢI CHO BỮA CƠM GIA ĐÌNH MỖI NGÀY",
        "steps": [
            ("BƯỚC 1", "Rút 1 tấm phủ bọc có chun co giãn ra khỏi túi đựng tiết kiệm"),
            ("BƯỚC 2", "Dùng hai tay kéo nhẹ miệng chun trùm đều quanh mép bát, đĩa hoặc trái cây"),
            ("BƯỚC 3", "Thả tay để chun ôm khít mép đĩa và đặt gọn vào tủ lạnh hoặc bàn ăn"),
        ],
    },
    "d4": {
        "specs": [
            ("Tên sản phẩm", "Tấm phủ bọc chống bụi bát đĩa thực phẩm co giãn dày dặn"),
            ("Chất liệu", "Nhựa PE cấp thực phẩm dày dai, trong suốt, không mùi"),
            ("Độ co giãn", "Kéo giãn linh hoạt bọc vừa bát đĩa đường kính ~10–26cm"),
            ("Phân loại", "Gói 300 Cái (75.879₫) • Gói Đại 600 Cái (78.801₫)"),
            ("Ứng dụng", "Bảo quản đồ ăn tủ lạnh, che bụi bàn ăn, dã ngoại, bọc hoa quả"),
        ],
        "trust": [
            "Kiểm tra kỹ độ dày màng & đóng gói sạch sẽ nguyên túi trước khi gửi",
            "Giao đúng số lượng gói 300 cái hoặc 600 cái theo phân loại khách đặt",
            "Hỗ trợ đổi trả / hoàn tiền nhanh chóng theo chính sách TikTok Shop",
        ],
    },
    "detail_copy_vi": """✨ TẤM PHỦ BỌC CHỐNG BỤI BÁT ĐĨA THỰC PHẨM CO GIÃN DÀY DẶN (GÓI 300/600 CÁI)
• Thay thế màng bọc cuộn truyền thống hay rối dính: chỉ mất 2 giây kéo trùm là bọc kín mọi loại bát, đĩa, tô canh, khay đựng và trái cây cắt sẵn (10–26cm).
• Chất liệu PE dày dặn, trong suốt, không mùi — giúp chống bụi bẩn, côn trùng trên bàn ăn và ngăn thức ăn ám mùi chéo trong tủ lạnh.
• Siêu tiết kiệm với 2 lựa chọn: Gói 300 cái hoặc Gói đại 600 cái dùng thoải mái nhiều tháng cho cả gia đình.""",
}


ALL_JACKCAO_CFGS = {
    "bathroom_magic_eraser_v3": MAGIC_ERASER_CFG,
    "silicone_drain_core_v3": DRAIN_CORE_CFG,
    "solid_air_freshener_70g_v3": AIR_FRESHENER_CFG,
    "sink_strainer_mesh_v3": SINK_STRAINER_CFG,
    "crevice_brush_set_v3": CREVICE_BRUSH_CFG,
    "elastic_food_cover_v3": FOOD_COVER_CFG,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skus", default=",".join(ALL_JACKCAO_CFGS.keys()))
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    results = []
    for s in [x.strip() for x in args.skus.split(",") if x.strip()]:
        if s not in ALL_JACKCAO_CFGS:
            raise ValueError(f"Unknown jackcao V3 SKU: {s}")
        results.append(compose_jackcao_v3_kit(ALL_JACKCAO_CFGS[s], force_regen=args.force))
    print(f"\n=== ALL {len(results)} JACKCAO V3 KITS GENERATED ===", flush=True)


if __name__ == "__main__":
    main()
