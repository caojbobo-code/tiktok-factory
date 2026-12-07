#!/usr/bin/env python3
"""V3 Brand-Magazine Editorial Studio for the remaining 3 Core Hero SKUs:
  1. oval_face_sponge_vn  (1738967422904927630) — Mint-White Skincare Water-Glow Magazine
  2. dishcloth_zero_vn    (1738679748299097486) — Steel-Sky Modern Kitchen Clean Magazine
  3. laptop_stand_mini_vn (1738967337902704014) — Apple Silver-Graphite Minimalist Tech Magazine

Reuses the battle-tested, zero-tofu-box vector & Vietnamese Unicode typography helpers
from `engine/06c_v3_magazine_composer.py` (with strict bottom 18% safe-zone protection
for TikTok 12.12 / Freeship XTRA banners!).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parent.parent


def _load_v3_helpers():
    sp = importlib.util.spec_from_file_location("v3c", ROOT / "engine/06c_v3_magazine_composer.py")
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return mod


H = _load_v3_helpers()
WHITE = (255, 255, 255, 255)
GOLD_ACCENT = (255, 232, 145, 255)


def _compose_standard_v3_kit(cfg: dict, force_regen: bool = False) -> dict:
    """Generate 9 ZERO-TEXT editorial plates via Gemini and compose 5 V3 Main + 4 V3 Detail images."""
    sku_id = cfg["sku_id"]
    ref_plate = Path(cfg["ref_plate"])
    if not ref_plate.exists():
        raise FileNotFoundError(ref_plate)

    out_root = ROOT / "tri_agent_hub/shared_files/ready_to_upload" / cfg["out_slug"]
    raw_dir = out_root / "_raw_plates"
    main_dir = out_root / "images"
    detail_dir = out_root / "detail_images"
    for d in (raw_dir, main_dir, detail_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Step 1: Generate all 9 ZERO-TEXT editorial photography plates conditioned on ref_plate
    for fname, sz, ar, pr in cfg["plates"]:
        print(f"[V3 {sku_id}] Plate {fname} ({sz[0]}x{sz[1]})...", flush=True)
        H.gen_editorial_plate([ref_plate], pr, raw_dir / fname, size=sz, aspect_ratio=ar, force=force_regen)

    # Palette shortcuts
    C_DARK = cfg["palette"]["dark"]
    C_MED = cfg["palette"]["med"]
    C_PILL = cfg["palette"]["pill"]
    C_RING = cfg["palette"]["ring"]
    C_TINT = cfg["palette"]["tint"]
    C_INK = cfg["palette"]["ink"]
    C_ACCENT_BADGE = cfg["palette"]["accent_badge"]
    C_PRICE = cfg["palette"]["price"]
    C_BG_PAGE = cfg["palette"]["bg_page"]
    C_ROW_ALT = cfg["palette"]["row_alt"]

    # ── MAIN 01: Brand-Magazine Flagship Cover (Bottom 18% STRICT Safe Zone!) ──
    m1 = Image.open(raw_dir / "raw_01_cover.png").convert("RGBA")
    H._draw_top_soft_vignette(m1, h_px=248, tint=C_TINT)
    H._draw_left_soft_veil(m1, w_px=380, y_start=210, y_end=808, tint=C_TINT)

    # Top-left store brand box
    H._draw_shadow_rounded_rect(m1, (26, 24, 198, 76), radius=10, fill=(255, 255, 255, 238), outline=C_MED, outline_w=2, shadow_alpha=25, shadow_blur=6)
    d1 = ImageDraw.Draw(m1)
    d1.text((112, 41), "KIM CÁT", font=H._font("timesbd.ttf", 23), fill=C_DARK, anchor="mm")
    d1.text((112, 63), cfg["brand_sub"], font=H._font("segoeuib.ttf", 11), fill=C_MED, anchor="mm")

    # 2-Line Serif Magazine Display Headline + Vector 4-pt Stars
    t_l1, t_l2 = cfg["m1"]["title_l1"], cfg["m1"]["title_l2"]
    H._draw_text_with_halo(m1, (520, 58), t_l1, font=H._font("timesbd.ttf", cfg["m1"].get("t1_sz", 50)), fill=C_DARK, halo_w=5, anchor="mm")
    # Measure t_l1 width to place flanking 4-pt stars cleanly
    tmp_d = ImageDraw.Draw(m1)
    b_t1 = tmp_d.textbbox((520, 58), t_l1, font=H._font("timesbd.ttf", cfg["m1"].get("t1_sz", 50)), anchor="mm")
    H._draw_4pt_star(m1, max(218, b_t1[0] - 28), 56, r=15, fill=C_RING)
    H._draw_4pt_star(m1, min(970, b_t1[2] + 28), 56, r=15, fill=C_RING)
    H._draw_text_with_halo(m1, (520, 118), t_l2, font=H._font("timesbd.ttf", cfg["m1"].get("t2_sz", 50)), fill=C_DARK, halo_w=5, anchor="mm")

    # Pill Subheadline
    H._draw_shadow_rounded_rect(m1, (175, 154, 865, 194), radius=20, fill=C_PILL, outline=(255, 255, 255, 185), outline_w=2, shadow_alpha=40, shadow_blur=8)
    d1 = ImageDraw.Draw(m1)
    d1.text((520, 174), cfg["m1"]["sub_pill"], font=H._font("segoeuib.ttf", 17), fill=WHITE, anchor="mm")

    # Left Column: 2 Circular Functional Zoom Medallions
    z1, z2 = cfg["m1"]["zoom1"], cfg["m1"]["zoom2"]
    H._paste_circular_zoom(m1, raw_dir / "raw_zoom_1.png", center=(104, 304), diameter=136, ring_color=C_RING)
    H._draw_shadow_rounded_rect(m1, (162, 248, 392, 358), radius=16, fill=(255, 255, 255, 236), outline=C_RING, outline_w=2, shadow_alpha=28, shadow_blur=8)
    d1 = ImageDraw.Draw(m1)
    d1.text((178, 260), z1["title"], font=H._font("segoeuib.ttf", 18), fill=C_DARK)
    for idx_l, ln in enumerate(z1["lines"]):
        d1.text((178, 288 + idx_l * 22), ln, font=H._font("segoeui.ttf", 16), fill=C_INK)

    H._paste_circular_zoom(m1, raw_dir / "raw_zoom_2.png", center=(104, 466), diameter=136, ring_color=C_RING)
    H._draw_shadow_rounded_rect(m1, (162, 410, 392, 520), radius=16, fill=(255, 255, 255, 236), outline=C_RING, outline_w=2, shadow_alpha=28, shadow_blur=8)
    d1 = ImageDraw.Draw(m1)
    d1.text((178, 422), z2["title"], font=H._font("segoeuib.ttf", 18), fill=C_DARK)
    for idx_l, ln in enumerate(z2["lines"]):
        d1.text((178, 450 + idx_l * 22), ln, font=H._font("segoeui.ttf", 16), fill=C_INK)

    # Left Lower-Mid: 3 Minimalist Line Icons (strictly above y=800 safe zone!)
    by = 576
    for kind, btitle, bsub in cfg["m1"]["benefits"]:
        H._draw_minimal_badge_icon(m1, 64, by + 16, kind, color=C_DARK)
        H._draw_text_with_halo(m1, (98, by - 2), btitle, font=H._font("segoeuib.ttf", 18), fill=C_DARK, halo_w=3)
        H._draw_text_with_halo(m1, (98, by + 20), bsub, font=H._font("segoeui.ttf", 15), fill=C_INK, halo_w=2)
        by += 68

    # Right Lower-Mid Price Anchor Card — STRICTLY ABOVE y=806 (NEVER overlapped by TikTok bottom 18% bar!)
    px1, py1, px2, py2 = 576, 622, 974, 804
    H._draw_shadow_rounded_rect(m1, (px1, py1, px2, py2), radius=22, fill=(255, 255, 255, 245), outline=C_MED, outline_w=3, shadow_alpha=65, shadow_blur=14)
    H._draw_shadow_rounded_rect(m1, (px1 + 10, py1 + 10, px2 - 10, py1 + 48), radius=14, fill=C_DARK, shadow_alpha=0, shadow_blur=1)
    d1 = ImageDraw.Draw(m1)
    pc = cfg["m1"]["price_card"]
    d1.text(((px1 + px2) // 2, py1 + 29), pc["ribbon"], font=H._font("segoeuib.ttf", 18), fill=WHITE, anchor="mm")

    f_strike = H._font("segoeui.ttf", 18)
    lbl_pref = "Giá gốc "
    lbl_orig = pc["orig_price"]
    d1.text((px1 + 22, py1 + 60), lbl_pref + lbl_orig, font=f_strike, fill=(130, 130, 145, 255))
    b_pref = d1.textbbox((px1 + 22, py1 + 60), lbl_pref, font=f_strike)
    b_full = d1.textbbox((px1 + 22, py1 + 60), lbl_pref + lbl_orig, font=f_strike)
    mid_y = (b_full[1] + b_full[3]) // 2 + 1
    d1.line([(b_pref[2] - 2, mid_y), (b_full[2] + 2, mid_y)], fill=(215, 58, 92, 235), width=2)
    H._draw_shadow_rounded_rect(m1, (px1 + 204, py1 + 56, px2 - 16, py1 + 84), radius=12, fill=C_ACCENT_BADGE, shadow_alpha=0, shadow_blur=1)
    d1 = ImageDraw.Draw(m1)
    d1.text(((px1 + 204 + px2 - 16) // 2, py1 + 70), "TIẾT KIỆM HƠN", font=H._font("segoeuib.ttf", 14), fill=WHITE, anchor="mm")

    d1.text((px1 + 22, py1 + 92), pc["hero_price"], font=H._font("timesbd.ttf", 48), fill=C_PRICE)
    d1.text((px1 + 222, py1 + 112), pc["hero_unit"], font=H._font("segoeuib.ttf", 20), fill=C_MED)
    d1.text(((px1 + px2) // 2, py1 + 162), pc["foot_line"], font=H._font("segoeuib.ttf", 13), fill=C_INK, anchor="mm")
    m1.convert("RGB").save(main_dir / "main_01_v3_magazine_cover.png")

    # ── MAIN 02: Structure / Material Macro Anatomy ──
    m2 = Image.open(raw_dir / "raw_02_macro.png").convert("RGBA")
    H._draw_top_soft_vignette(m2, h_px=220, tint=C_TINT)
    H._draw_text_with_halo(m2, (500, 62), cfg["m2"]["title"], font=H._font("timesbd.ttf", 43), fill=C_DARK, halo_w=5, anchor="mm")
    H._draw_shadow_rounded_rect(m2, (75, 100, 925, 140), radius=20, fill=C_PILL, shadow_alpha=35, shadow_blur=8)
    d2 = ImageDraw.Draw(m2)
    d2.text((500, 120), cfg["m2"]["sub_pill"], font=H._font("segoeuib.ttf", 16), fill=WHITE, anchor="mm")
    boxes_m2 = [
        (32, 180, 460, 292),
        (540, 180, 968, 292),
        (32, 704, 474, 816),
        (516, 704, 968, 816),
    ]
    for box, (ct, l1, l2) in zip(boxes_m2, cfg["m2"]["callouts"]):
        H._draw_shadow_rounded_rect(m2, box, radius=18, fill=(255, 255, 255, 240), outline=C_RING, outline_w=2, shadow_alpha=40, shadow_blur=10)
        dd = ImageDraw.Draw(m2)
        dd.text((box[0] + 18, box[1] + 15), ct, font=H._font("segoeuib.ttf", 20), fill=C_DARK)
        dd.text((box[0] + 18, box[1] + 47), l1, font=H._font("segoeui.ttf", 17), fill=C_INK)
        dd.text((box[0] + 18, box[1] + 72), l2, font=H._font("segoeui.ttf", 17), fill=C_INK)
    m2.convert("RGB").save(main_dir / "main_02_v3_macro_anatomy.png")

    # ── MAIN 03: Pain-Point Before / After Comparison ──
    m3 = Image.open(raw_dir / "raw_03_before_after.png").convert("RGBA")
    H._draw_top_soft_vignette(m3, h_px=215, tint=C_TINT)
    m3_tsz = 33 if len(cfg["m3"]["title"]) > 36 else 40
    H._draw_text_with_halo(m3, (500, 60), cfg["m3"]["title"], font=H._font("timesbd.ttf", m3_tsz), fill=C_DARK, halo_w=5, anchor="mm")
    H._draw_shadow_rounded_rect(m3, (75, 98, 925, 136), radius=19, fill=C_PILL, shadow_alpha=35, shadow_blur=8)
    d3 = ImageDraw.Draw(m3)
    d3.text((500, 117), cfg["m3"]["sub_pill"], font=H._font("segoeuib.ttf", 15), fill=WHITE, anchor="mm")
    H._draw_shadow_rounded_rect(m3, (34, 166, 336, 224), radius=16, fill=(82, 84, 96, 230), outline=WHITE, outline_w=2)
    H._draw_shadow_rounded_rect(m3, (644, 166, 970, 224), radius=16, fill=C_DARK, outline=WHITE, outline_w=2)
    d3 = ImageDraw.Draw(m3)
    d3.text((185, 195), cfg["m3"]["before_badge"], font=H._font("segoeuib.ttf", 20), fill=WHITE, anchor="mm")
    d3.text((796, 195), cfg["m3"]["after_badge"], font=H._font("segoeuib.ttf", 19), fill=WHITE, anchor="mm")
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
    m4_tsz = 32 if len(cfg["m4"]["title"]) > 40 else 40
    H._draw_text_with_halo(m4, (500, 58), cfg["m4"]["title"], font=H._font("timesbd.ttf", m4_tsz), fill=C_DARK, halo_w=5, anchor="mm")
    H._draw_shadow_rounded_rect(m4, (65, 96, 935, 134), radius=19, fill=C_PILL, shadow_alpha=35, shadow_blur=8)
    d4 = ImageDraw.Draw(m4)
    d4.text((500, 115), cfg["m4"]["sub_pill"], font=H._font("segoeuib.ttf", 16), fill=WHITE, anchor="mm")
    tag_boxes = [
        (36, 456, 440, 504),
        (536, 456, 964, 504),
        (36, 774, 440, 822),
        (536, 774, 964, 822),
    ]
    for box, txt in zip(tag_boxes, cfg["m4"]["tags"]):
        H._draw_shadow_rounded_rect(m4, box, radius=14, fill=(255, 255, 255, 240), outline=C_RING, outline_w=2, shadow_alpha=35, shadow_blur=6)
        dd = ImageDraw.Draw(m4)
        dd.text(((box[0] + box[2]) // 2, (box[1] + box[3]) // 2), txt, font=H._font("segoeuib.ttf", 18), fill=C_DARK, anchor="mm")
    m4.convert("RGB").save(main_dir / "main_04_v3_4scenes.png")

    # ── MAIN 05: Combo Value + Bình Dương Warehouse Trust ──
    m5 = Image.open(raw_dir / "raw_05_combo.png").convert("RGBA")
    H._draw_top_soft_vignette(m5, h_px=220, tint=C_TINT)
    m5_tsz = 36 if len(cfg["m5"]["title"]) > 35 else 43
    H._draw_text_with_halo(m5, (500, 58), cfg["m5"]["title"], font=H._font("timesbd.ttf", m5_tsz), fill=C_DARK, halo_w=5, anchor="mm")
    H._draw_shadow_rounded_rect(m5, (175, 98, 825, 138), radius=20, fill=C_PILL, shadow_alpha=35, shadow_blur=8)
    d5 = ImageDraw.Draw(m5)
    d5.text((500, 118), "SẴN HÀNG KHO BÌNH DƯƠNG  •  GIAO NHANH 24H  •  ĐỔI TRẢ MIỄN PHÍ", font=H._font("segoeuib.ttf", 17), fill=WHITE, anchor="mm")

    H._draw_shadow_rounded_rect(m5, (38, 636, 466, 804), radius=20, fill=(255, 255, 255, 242), outline=C_RING, outline_w=2)
    H._draw_shadow_rounded_rect(m5, (514, 616, 962, 804), radius=22, fill=(255, 255, 255, 248), outline=C_DARK, outline_w=4, shadow_alpha=70, shadow_blur=14)
    H._draw_shadow_rounded_rect(m5, (618, 594, 858, 634), radius=16, fill=C_ACCENT_BADGE, shadow_alpha=30, shadow_blur=6)
    H._draw_4pt_star(m5, 646, 614, r=9, fill=GOLD_ACCENT)
    H._draw_4pt_star(m5, 830, 614, r=9, fill=GOLD_ACCENT)
    d5 = ImageDraw.Draw(m5)
    d5.text((252, 666), cfg["m5"]["left_title"], font=H._font("segoeuib.ttf", 22), fill=C_MED, anchor="mm")
    d5.text((252, 720), cfg["m5"]["left_price"], font=H._font("timesbd.ttf", 46), fill=C_INK, anchor="mm")
    d5.text((252, 770), cfg["m5"]["left_sub"], font=H._font("segoeui.ttf", 18), fill=(105, 105, 120, 255), anchor="mm")

    d5.text((738, 614), "BÁN CHẠY NHẤT", font=H._font("segoeuib.ttf", 18), fill=WHITE, anchor="mm")
    d5.text((738, 666), cfg["m5"]["right_title"], font=H._font("segoeuib.ttf", 22), fill=C_DARK, anchor="mm")
    d5.text((738, 722), cfg["m5"]["right_price"], font=H._font("timesbd.ttf", 52), fill=C_PRICE, anchor="mm")
    d5.text((738, 774), cfg["m5"]["right_sub"], font=H._font("segoeuib.ttf", 17), fill=C_ACCENT_BADGE, anchor="mm")
    m5.convert("RGB").save(main_dir / "main_05_v3_combo_trust.png")

    # ── DETAIL 01: Editorial Opening Story (1000x1200) ──
    dt1 = Image.open(raw_dir / "raw_detail_01_story.png").convert("RGBA")
    H._draw_top_soft_vignette(dt1, h_px=300, tint=C_TINT)
    H._draw_text_with_halo(dt1, (500, 82), cfg["d1"]["title"], font=H._font("timesbd.ttf", 48), fill=C_DARK, halo_w=5, anchor="mm")
    H._draw_text_with_halo(dt1, (500, 146), cfg["d1"]["sub"], font=H._font("segoeuib.ttf", 26), fill=C_MED, halo_w=4, anchor="mm")
    H._draw_shadow_rounded_rect(dt1, (56, 956, 944, 1146), radius=24, fill=(255, 255, 255, 244), outline=C_RING, outline_w=3)
    H._draw_tiny_check(dt1, 100, 1056, color=C_DARK, bg=C_ROW_ALT)
    H._draw_tiny_check(dt1, 100, 1098, color=C_DARK, bg=C_ROW_ALT)
    dd1 = ImageDraw.Draw(dt1)
    dd1.text((500, 1000), cfg["d1"]["card_title"], font=H._font("segoeuib.ttf", 23), fill=C_DARK, anchor="mm")
    dd1.text((122, 1042), cfg["d1"]["bullets"][0], font=H._font("segoeui.ttf", 20), fill=C_INK)
    dd1.text((122, 1084), cfg["d1"]["bullets"][1], font=H._font("segoeui.ttf", 20), fill=C_INK)
    dt1.convert("RGB").save(detail_dir / "detail_01_v3_hero_story.png")

    # ── DETAIL 02: Macro Craft + Dual Feature Medallions (1000x1200) ──
    dt2 = Image.new("RGBA", (1000, 1200), C_BG_PAGE)
    macro_crop = ImageOps.fit(Image.open(raw_dir / "raw_02_macro.png").convert("RGBA"), (900, 560), method=Image.Resampling.LANCZOS)
    d2_tsz = 34 if len(cfg["d2"]["title"]) > 38 else 40
    H._draw_text_with_halo(dt2, (500, 68), cfg["d2"]["title"], font=H._font("timesbd.ttf", d2_tsz), fill=C_DARK, halo_w=4, anchor="mm")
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
        dd2.text((302, y_base), blk["title"], font=H._font("segoeuib.ttf", 24), fill=C_DARK)
        dd2.text((302, y_base + 42), blk["l1"], font=H._font("segoeui.ttf", 20), fill=C_INK)
        dd2.text((302, y_base + 76), blk["l2"], font=H._font("segoeui.ttf", 20), fill=C_INK)
    dt2.convert("RGB").save(detail_dir / "detail_02_v3_macro_craft.png")

    # ── DETAIL 03: 3-Step Visual Usage Guide (1000x1200) ──
    dt3 = Image.open(raw_dir / "raw_detail_02_steps.png").convert("RGBA")
    H._draw_top_soft_vignette(dt3, h_px=240, tint=C_TINT)
    H._draw_text_with_halo(dt3, (500, 74), cfg["d3"]["title"], font=H._font("timesbd.ttf", 41), fill=C_DARK, halo_w=5, anchor="mm")
    H._draw_shadow_rounded_rect(dt3, (75, 116, 925, 156), radius=20, fill=C_PILL)
    dd3 = ImageDraw.Draw(dt3)
    dd3.text((500, 136), cfg["d3"]["sub_pill"], font=H._font("segoeuib.ttf", 16), fill=WHITE, anchor="mm")
    for sy, (st, sd) in zip((308, 722, 1096), cfg["d3"]["steps"]):
        H._draw_shadow_rounded_rect(dt3, (56, sy, 944, sy + 64), radius=18, fill=(255, 255, 255, 244), outline=C_RING, outline_w=2)
        H._draw_shadow_rounded_rect(dt3, (68, sy + 10, 198, sy + 54), radius=14, fill=C_DARK, shadow_alpha=0, shadow_blur=1)
        dd3 = ImageDraw.Draw(dt3)
        dd3.text((133, sy + 32), st, font=H._font("segoeuib.ttf", 20), fill=WHITE, anchor="mm")
        dd3.text((220, sy + 32), sd, font=H._font("segoeuib.ttf", 19), fill=C_INK, anchor="lm")
    dt3.convert("RGB").save(detail_dir / "detail_03_v3_3steps_guide.png")

    # ── DETAIL 04: Specs + Product Flatlay + Kim Cát Tâm Điện Warehouse Trust (1000x1200) ──
    dt4 = Image.new("RGBA", (1000, 1200), C_BG_PAGE)
    H._draw_text_with_halo(dt4, (500, 74), "THÔNG SỐ & CAM KẾT TỪ SHOP", font=H._font("timesbd.ttf", 46), fill=C_DARK, halo_w=4, anchor="mm")
    H._draw_shadow_rounded_rect(dt4, (54, 136, 946, 560), radius=24, fill=WHITE, outline=C_RING, outline_w=2)
    dd4 = ImageDraw.Draw(dt4)
    ry = 166
    for idx, (k, v) in enumerate(cfg["d4"]["specs"]):
        if idx % 2 == 1:
            dd4.rounded_rectangle([74, ry - 8, 926, ry + 56], radius=12, fill=C_ROW_ALT)
        dd4.text((98, ry + 10), k, font=H._font("segoeuib.ttf", 22), fill=C_DARK)
        dd4.text((310, ry + 10), v, font=H._font("segoeui.ttf", 20), fill=C_INK)
        ry += 74

    raw_p5 = Image.open(raw_dir / "raw_05_combo.png").convert("RGBA")
    p5_crop = ImageOps.fit(raw_p5, (892, 300), method=Image.Resampling.LANCZOS, centering=(0.5, 0.36))
    mask_p = Image.new("L", (892, 300), 0)
    ImageDraw.Draw(mask_p).rounded_rectangle([0, 0, 892, 300], radius=22, fill=255)
    dt4.paste(p5_crop, (54, 594), mask_p)

    H._draw_shadow_rounded_rect(dt4, (54, 926, 946, 1144), radius=24, fill=C_DARK, outline=WHITE, outline_w=3)
    H._draw_4pt_star(dt4, 242, 968, r=12, fill=GOLD_ACCENT)
    H._draw_4pt_star(dt4, 758, 968, r=12, fill=GOLD_ACCENT)
    for cy_chk in (1025, 1065, 1105):
        H._draw_tiny_check(dt4, 106, cy_chk, color=C_DARK, bg=GOLD_ACCENT)
    dd4 = ImageDraw.Draw(dt4)
    dd4.text((500, 968), "CAM KẾT CỦA KIM CÁT TÂM ĐIỆN", font=H._font("segoeuib.ttf", 27), fill=GOLD_ACCENT, anchor="mm")
    for idx_t, tline in enumerate(cfg["d4"]["trust"]):
        dd4.text((128, 1012 + idx_t * 40), tline, font=H._font("segoeui.ttf", 21), fill=WHITE)
    dt4.convert("RGB").save(detail_dir / "detail_04_v3_specs_warehouse.png")

    # Save V3 detail copy & manifest
    (out_root / "detail_copy_vi.txt").write_text(cfg["detail_copy_vi"].strip() + "\n", encoding="utf-8")
    manifest = {
        "sku_id": sku_id,
        "product_id": cfg["product_id"],
        "version": "v3_brand_magazine",
        "main_images": [str(p) for p in sorted(main_dir.glob("*.png"))],
        "detail_images": [str(p) for p in sorted(detail_dir.glob("*.png"))],
    }
    (out_root / "v3_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"=== [V3 {sku_id}] COMPLETE: 5 main + 4 detail images -> {out_root} ===", flush=True)
    return manifest


# ─── SKU 1: OVAL FACE SPONGE (1738967422904927630) ───────────────────────────
SPONGE_DNA = (
    "EXACT PRODUCT APPEARANCE LOCK (match reference image 100%, IGNORE any text stickers in reference): "
    "Flat oval-teardrop fine-pore facial cleansing sponge (~10x8cm, slim flat ergonomic pad with rounded edges) "
    "with a matching-color glossy satin elastic ribbon finger strap sewn cleanly across the back in 3 exact colors: "
    "bright matcha-leaf green with green satin strap, soft pastel yellow with yellow satin strap, and pastel taro lilac with lilac satin strap. "
    "NO thick round ball, NO white strap — strap MUST match each sponge body color! ZERO text or badges anywhere in photo."
)

SPONGE_CFG = {
    "sku_id": "oval_face_sponge_vn",
    "product_id": "1738967422904927630",
    "out_slug": "oval_face_sponge_v3",
    "ref_plate": str(ROOT / "tri_agent_hub/shared_files/ready_to_upload/oval_face_sponge_v3/_raw_plates/raw_05_combo.png"),
    "brand_sub": "SKINCARE TOOLS",
    "palette": {
        "dark": (30, 96, 56, 255),
        "med": (56, 142, 82, 255),
        "pill": (68, 156, 94, 240),
        "ring": (106, 184, 120, 255),
        "tint": (238, 250, 240),
        "ink": (38, 56, 44, 255),
        "accent_badge": (236, 72, 114, 255),
        "price": (28, 118, 62, 255),
        "bg_page": (242, 251, 244, 255),
        "row_alt": (234, 248, 237, 255),
    },
    "plates": [
        ("raw_01_cover.png", (1000, 1000), "1:1",
         "Pure clean studio portrait photograph (NOT a graphic poster, NOT a magazine layout — pure camera photo only!), 1:1 square, smooth pastel mint-cream to pearl-white seamless studio backdrop. "
         f"{SPONGE_DNA} "
         "EXACT SPATIAL LAYOUT: "
         "- TOP 22% & LEFT 35% & BOTTOM 18%: completely empty smooth pastel mint-white seamless studio wall background. "
         "- CENTER (x=34% to 58%, y=26% to 78%): All 3 exact flat oval facial sponges (bright green, pastel yellow, pastel lilac — each clearly showing its matching satin ribbon strap and fine porous texture) neatly stacked on a low minimalist glossy white round pedestal with fresh water droplets. "
         "- RIGHT 42% (x=56% to 98%, y=18% to 90%): A gorgeous young Vietnamese woman with dewy glowing natural bare skin, hair neatly tied back in a clean white spa headband, warm smile looking toward camera, fingers slipped neatly through the green satin ribbon strap of ONE damp green oval sponge lightly topped with soft white cleanser foam held gently near her cheek. "
         "CRITICAL: PURE CAMERA PHOTOGRAPH ONLY. Strictly NO words, NO letters, NO English text, NO Vietnamese text, NO icons, NO badges, NO borders!"),
        ("raw_zoom_1.png", (512, 512), "1:1",
         "Ultra-crisp skincare macro close-up photo of a young Vietnamese woman's clean hand with fingers slipped snugly through the glossy green satin ribbon strap across the back of the exact flat oval green fine-pore facial sponge. "
         f"{SPONGE_DNA} Bright natural bathroom daylight, water sheen, photorealistic. ZERO text."),
        ("raw_zoom_2.png", (512, 512), "1:1",
         "Ultra-crisp beauty macro close-up photo showing rich cloud-like creamy white facial cleanser foam bubbling on the ultra-fine porous surface of the exact flat oval green facial sponge gently gliding on smooth cheek skin. "
         f"{SPONGE_DNA} Bright luminous skincare lighting. ZERO text."),
        ("raw_02_macro.png", (1000, 1000), "1:1",
         "High-end editorial skincare macro tabletop product photo on luminous pearl white marble with soft fresh water droplets and pale green botanical light reflection, 1:1 square. "
         f"{SPONGE_DNA} "
         "Place all 3 exact flat oval sponges (green, pastel yellow, pastel lilac) cleanly across the center-middle band (y=30% to 68%), one tilted slightly to highlight the sleek flat thickness, ultra-fine micro-pores, and matching stitched satin elastic strap. "
         "Leave generous clean airy pastel-white space at top 25% and bottom 25%. ZERO text, ZERO arrows."),
        ("raw_03_before_after.png", (1000, 1000), "1:1",
         "Clean Korean skincare Before-and-After split editorial photograph, 1:1 square, bright fresh mint-cream aesthetic. "
         f"{SPONGE_DNA} "
         "Left half: close-up of washing face by bare hands with dull oily shine and unfoamed cleanser residue around nose wing; "
         "right half: close-up of the same young Vietnamese woman's glowing fresh matte-clean smooth skin after gently cleansing with creamy whipped foam on the green oval satin-strap facial sponge resting neatly at lower foreground. "
         "Clean soft space at top 20% and bottom 18%. ZERO text."),
        ("raw_04_4scenes.png", (1000, 1000), "1:1",
         "Clean luxury skincare lifestyle 2x2 grid photo collage with crisp thin white dividers, 1:1 square, bright morning bathroom daylight (leaving top 18% and bottom 16% uncluttered pastel mint-white). "
         f"{SPONGE_DNA} "
         "Top-Left: fingers slipped through green satin strap gently massaging nose wings & cheeks with rich white cleanser foam; "
         "Top-Right: removing clay mask smoothly using the soft yellow oval sponge under warm water; "
         "Bottom-Left: rinsing the lilac oval sponge effortlessly under clear running faucet water; "
         "Bottom-Right: hanging/resting the 3 colorful sponges neatly on a bright clean minimalist ceramic tray to air-dry fast. ZERO text."),
        ("raw_05_combo.png", (1000, 1000), "1:1",
         "Luxury pastel mint-white beauty studio tabletop display on a clean stepped glossy white acrylic podium, 1:1 square. "
         f"{SPONGE_DNA} "
         "Left half of middle podium shows 1 green oval satin-strap facial sponge neatly displayed; "
         "right half displays the full value 3-color bundle (green + yellow + lilac flat oval satin-strap sponges) stacked artfully with soft dewy sparkle glow. "
         "Generous clean top 24% and bottom 28% negative space for pricing cards. ZERO text."),
        ("raw_detail_01_story.png", (1000, 1200), "3:4",
         "Luxury Vietnamese/Korean skincare magazine full-page vertical portrait photograph, 3:4 aspect, airy sunlit minimalist white bathroom with soft pastel green botanical light. "
         f"{SPONGE_DNA} "
         "A radiant young Vietnamese woman with glowing dewy clean skin smiles gently at a bathroom mirror while holding the exact green oval facial sponge (fingers tucked cleanly through its glossy green satin ribbon strap, soft white cleanser foam on the fine porous pad) near her cheek; yellow and lilac sister sponges sit neatly on the marble vanity below. "
         "Clean airy pastel mint-white space in upper 26% and lower 22%. ZERO text."),
        ("raw_detail_02_steps.png", (1000, 1200), "3:4",
         "Clean pastel skincare 3-panel vertical step-by-step editorial photograph on pearl marble, 3:4 portrait, leaving top 18% and bottom 16% clean. "
         f"{SPONGE_DNA} "
         "3 clean horizontal photographic panels stacked vertically: "
         "Panel 1: wetting the green oval sponge under clear running tap water and adding a pea of white facial cleanser; "
         "Panel 2: fingers slipped securely into the matching satin strap gently massaging rich foam in circular motion on cheek; "
         "Panel 3: rinsing clean, squeezing gently, and resting the fresh oval sponge on a clean airy ceramic tray to dry. ZERO text."),
    ],
    "m1": {
        "title_l1": "BỌT BIỂN RỬA MẶT",
        "title_l2": "OVAL CÓ QUAI CẦM",
        "t1_sz": 46, "t2_sz": 48,
        "sub_pill": "LỖ XỐP SIÊU MỊN  •  TẠO BỌT BÔNG XỐP  •  QUAI LỤA KHÔNG TUỘT TAY",
        "zoom1": {"title": "QUAI LỤA ĐỒNG MÀU", "lines": ["Luồn ngón tay chắc chắn,", "rửa mặt cực gọn không", "bị trơn tuột khi có bọt"]},
        "zoom2": {"title": "TẠO BỌT SIÊU MỊN", "lines": ["Lỗ xốp mịn lướt êm da,", "làm sạch dầu thừa vùng", "cánh mũi & cằm cực thích"]},
        "benefits": [
            ("sparkle", "MỀM MẠI ÊM ÁI", "Phù hợp mọi loại da nhạy cảm"),
            ("shield", "DÁNG OVAL GỌN TAY", "Thân dẹt bo tròn dễ cầm nắm"),
            ("check", "3 MÀU PHÂN BIỆT", "Xanh - Vàng - Tím dùng luân phiên"),
        ],
        "price_card": {
            "ribbon": "DEAL COMBO 3 MIẾNG (3 MÀU)",
            "orig_price": "55.000₫",
            "hero_price": "36.900₫",
            "hero_unit": "/ 3 MIẾNG",
            "foot_line": "Lẻ 1 miếng 14.900₫  •  2 miếng 26.900₫  •  Kho VN 24h",
        },
    },
    "m2": {
        "title": "THIẾT KẾ QUAI LỤA & LỖ XỐP SIÊU MỊN",
        "sub_pill": "ÊM ÁI CHO DA MẶT  •  CHẮC TAY KHÔNG TRƠN  •  NHANH RÁO NƯỚC",
        "callouts": [
            ("1. QUAI VẢI LỤA CO GIÃN ĐỒNG MÀU", "May chắc 2 đầu, luồn 2-3 ngón tay vào", "giữ cực êm không lo rơi khi tạo bọt."),
            ("2. BỀ MẶT LỖ XỐP MỊN ĐỀU", "Lướt nhẹ qua cánh mũi, cằm & vùng chữ T,", "êm ái không gây khô rát làn da."),
            ("3. THÂN DẸT DÁNG OVAL BO TRÒN", "Ôm vừa vặn lòng bàn tay, dễ len lỏi", "làm sạch gọn mọi đường nét khuôn mặt."),
            ("4. 3 TÔNG MÀU PASTEL XINH XẮN", "Xanh lá, vàng nhạt, tím khoai môn dễ", "chia rửa mặt, lau mặt nạ hay cả nhà dùng."),
        ],
    },
    "m3": {
        "title": "RỬA MẶT SẠCH THOÁNG HƠN BẰNG BỌT MỊN",
        "sub_pill": "LÀM SẠCH SÂU VÙNG CÁNH MŨI & CẰM  •  RỬA MẶT NẠ NHANH GỌN",
        "before_badge": "RỬA TAY KHÔNG",
        "after_badge": "DÙNG BỌT BIỂN OVAL",
        "before_lines": ["Khó tạo bọt bông xốp với sữa rửa mặt", "Vùng cánh mũi, cằm dễ còn dầu & cặn bẩn"],
        "after_lines": ["Tạo bọt dày mịn, lướt êm sạch da", "Có quai luồn tay cực chắc, dễ rửa"],
    },
    "m4": {
        "title": "1 MIẾNG ĐA CÔNG DỤNG • CHĂM DA MỖI NGÀY",
        "sub_pill": "RỬA MẶT TẠO BỌT  •  LAU MẶT NẠ ĐẤT SÉT  •  XẢ SẠCH NHANH RÁO",
        "tags": [
            "1. Rửa mặt tạo bọt sạch vùng mũi cằm",
            "2. Lau sạch mặt nạ đất sét cực êm nhanh",
            "3. Xả nước trôi sạch bọt chỉ vài giây",
            "4. Nhanh ráo nước, 3 màu thay luân phiên",
        ],
    },
    "m5": {
        "title": "CHỌN COMBO 3 MÀU SIÊU TIẾT KIỆM",
        "left_title": "PHÂN LOẠI 1 MIẾNG",
        "left_price": "14.900₫",
        "left_sub": "Chọn màu Xanh Lá hoặc Vàng Nhạt",
        "right_title": "COMBO 3 MIẾNG (3 MÀU)",
        "right_price": "36.900₫",
        "right_sub": "Chỉ 12.300₫/miếng • Đủ Xanh + Vàng + Tím",
    },
    "d1": {
        "title": "BỌT BIỂN RỬA MẶT OVAL CÓ QUAI",
        "sub": "Êm Ái Từng Lần Rửa Mặt — Tạo Bọt Mịn & Sạch Thoáng Làn Da",
        "card_title": "VÌ SAO CHỊ EM MÊ MẨN MIẾNG BỌT BIỂN QUAI LỤA NÀY?",
        "bullets": [
            "Quai vải lụa đồng màu may chắc chắn — luồn tay vào không bao giờ trơn tuột",
            "Lỗ xốp siêu mịn kết hợp sữa rửa mặt tạo bọt bông xốp, lau mặt nạ cực nhanh êm",
        ],
    },
    "d2": {
        "title": "CẬN CẢNH CHẤT LIỆU LỖ XỐP & QUAI LỤA",
        "blk1": {
            "title": "QUAI LỤA ĐỒNG MÀU CHẮC CHẮN",
            "l1": "Thiết kế quai vải lụa co giãn vừa vặn 2-3 ngón tay, thao tác",
            "l2": "massage rửa mặt linh hoạt không bị tuột tay khi gặp bọt xà phòng.",
        },
        "blk2": {
            "title": "LỖ XỐP SIÊU MỊN — TẠO BỌT BÔNG XỐP",
            "l1": "Mặt xốp đàn hồi mềm mại giúp đánh bọt sữa rửa mặt cực nhanh,",
            "l2": "làm sạch nhẹ nhàng vùng cánh mũi, cằm và lau mặt nạ đất sét.",
        },
    },
    "d3": {
        "title": "3 BƯỚC RỬA MẶT CHUẨN SPA TẠI NHÀ",
        "sub_pill": "NHANH GỌN MỖI SÁNG TỐI  •  GIỮ MIẾNG XỐP LUÔN SẠCH THOÁNG",
        "steps": [
            ("BƯỚC 1", "Làm ướt miếng bọt biển với nước sạch và cho ít sữa rửa mặt"),
            ("BƯỚC 2", "Luồn ngón tay vào quai lụa, massage tròn nhẹ vùng má, mũi, cằm"),
            ("BƯỚC 3", "Xả sạch bọt dưới vòi nước, bóp nhẹ cho ráo và để nơi thoáng mát"),
        ],
    },
    "d4": {
        "specs": [
            ("Tên sản phẩm", "Bọt biển rửa mặt dáng oval thân dẹt có quai cầm đồng màu"),
            ("Thiết kế", "Dáng bầu dục bo tròn gọn tay, lỗ xốp mịn, quai vải lụa co giãn"),
            ("Màu sắc", "3 màu pastel: Xanh lá sáng, Vàng nhạt, Tím khoai môn"),
            ("Phân loại", "1 miếng (14.900₫) • 2 miếng (26.900₫) • Combo 3 màu (36.900₫)"),
            ("Công dụng", "Rửa mặt tạo bọt hàng ngày, làm sạch cánh mũi, lau mặt nạ"),
        ],
        "trust": [
            "Hàng luôn có sẵn tại kho Bình Dương — đóng gói & bàn giao vận chuyển trong 24h",
            "Đóng gói sạch sẽ từng miếng, đúng số lượng và đúng màu khách chọn trong đơn",
            "Hỗ trợ đổi trả / hoàn tiền nhanh chóng nếu giao thiếu hoặc sản phẩm có lỗi",
        ],
    },
    "detail_copy_vi": """✨ ĐIỂM NỔI BẬT — BỌT BIỂN RỬA MẶT OVAL CÓ QUAI CẦM ĐỒNG MÀU
• Thiết kế quai vải lụa co giãn đồng màu may chắc hai đầu: chỉ cần luồn ngón tay vào là giữ cực chắc chắn, không bị trơn tuột khi gặp bọt sữa rửa mặt.
• Bề mặt lỗ xốp siêu mịn, mềm mại êm ái khi tiếp xúc với da — giúp đánh bọt sữa rửa mặt bông xốp và làm sạch thoáng vùng cánh mũi, cằm, chữ T.
• Cực kỳ tiện khi lau sạch mặt nạ đất sét hoặc kem chống nắng cuối ngày mà không gây thô rát da.
• Dáng bầu dục thân dẹt bo tròn vừa vặn lòng bàn tay; bộ 3 màu Xanh Lá - Vàng Nhạt - Tím Khoai Môn dễ phân biệt dùng luân phiên vệ sinh.

📦 PHÂN LOẠI SẢN PHẨM (SẴN HÀNG KHO BÌNH DƯƠNG)
• 1 Miếng (Xanh Lá hoặc Vàng Nhạt): 14.900₫
• Combo 2 Miếng (Xanh Lá + Vàng Nhạt): 26.900₫
• Combo 3 Miếng 3 Màu (Xanh + Vàng + Tím): 36.900₫ (chỉ 12.300₫/miếng — Tiết kiệm nhất!)

💡 HƯỚNG DẪN SỬ DỤNG 3 BƯỚC
1. Làm ướt miếng bọt biển bằng nước sạch, thêm lượng nhỏ sữa rửa mặt.
2. Luồn ngón tay qua quai vải lụa, tạo bọt và massage nhẹ nhàng vùng má, mũi, cằm.
3. Xả sạch bọt dưới vòi nước, bóp nhẹ cho ráo rồi đặt nơi thoáng mát.

🛡️ CAM KẾT CỦA KIM CÁT TÂM ĐIỆN
• Hàng sẵn tại kho Bình Dương — chuẩn bị và giao vận chuyển nhanh trong 24 giờ.
• Kiểm tra đủ màu, đủ số lượng nguyên vẹn trước khi gửi.
• Hỗ trợ đổi trả / hoàn tiền nhanh chóng nếu lỗi sản xuất hoặc giao thiếu.""",
}


# ─── SKU 2: SILVER WIRE DISHCLOTH (1738679748299097486) ──────────────────────
DISHCLOTH_DNA = (
    "EXACT PRODUCT APPEARANCE LOCK (match reference image 100%): "
    "20x20cm square shimmering metallic silver double-layer diamond wire-mesh kitchen dishcloth with neat dark-gray overlocked stitched border edges around all 4 sides. "
    "Flexible airy silver metallic knit mesh (NOT a hard steel wool ball, NOT a yellow sponge, NOT a colored microfiber towel). ZERO text or logos."
)

DISHCLOTH_CFG = {
    "sku_id": "dishcloth_zero_vn",
    "product_id": "1738679748299097486",
    "out_slug": "dishcloth_zero_v3",
    "ref_plate": str(ROOT / "products/dishcloth_zero_vn/product_identity.png"),
    "brand_sub": "HOME & KITCHEN",
    "palette": {
        "dark": (24, 58, 108, 255),
        "med": (44, 98, 168, 255),
        "pill": (52, 114, 186, 240),
        "ring": (96, 152, 214, 255),
        "tint": (238, 245, 254),
        "ink": (34, 48, 72, 255),
        "accent_badge": (232, 66, 86, 255),
        "price": (22, 74, 152, 255),
        "bg_page": (242, 247, 253, 255),
        "row_alt": (234, 242, 252, 255),
    },
    "plates": [
        ("raw_01_cover.png", (1000, 1000), "1:1",
         "Pure clean studio lifestyle photograph (NOT a graphic poster, NOT a magazine layout — pure camera photo only!), 1:1 square, bright airy ice-blue-silver to pure-white seamless studio backdrop. "
         f"{DISHCLOTH_DNA} "
         "EXACT SPATIAL LAYOUT: "
         "- TOP 22% & LEFT 35% & BOTTOM 18%: completely empty smooth pastel sky-silver-white seamless studio wall background. "
         "- CENTER (x=34% to 58%, y=26% to 78%): A generous tall neat stack of 10-20 shimmering square metallic silver wire-mesh dishcloths with dark-gray stitched edges sitting cleanly on a minimalist glossy white pedestal, with 1 dishcloth gracefully draped slightly forward to show the fine silver diamond lattice mesh. "
         "- RIGHT 42% (x=56% to 98%, y=18% to 90%): A warm, bright, smiling young Vietnamese homemaker in a crisp clean light-blue home apron holding up ONE sparkling metallic silver wire-mesh dishcloth in one hand and a gleaming spotless non-stick frying pan edge in the other, radiant sunlit modern kitchen feel. "
         "CRITICAL: PURE CAMERA PHOTOGRAPH ONLY. Strictly NO words, NO letters, NO English text, NO Vietnamese text, NO icons, NO badges, NO borders!"),
        ("raw_zoom_1.png", (512, 512), "1:1",
         "Ultra-crisp kitchen macro close-up photo of the exact metallic silver double-layer diamond wire-mesh dishcloth with neat dark-gray stitched edge wiping clean rich soapy foam across a gleaming black non-stick frying pan with zero scratches. "
         f"{DISHCLOTH_DNA} Bright natural kitchen daylight. ZERO text."),
        ("raw_zoom_2.png", (512, 512), "1:1",
         "Bright editorial kitchen macro product photo of clear tap water pouring gently over the shimmering metallic silver square diamond wire-mesh dishcloth with dark-gray stitched edges above a stainless kitchen sink, sparkling clean droplets and airy quick-dry mesh texture. Clean natural daylight. No text, no watermark."),
        ("raw_02_macro.png", (1000, 1000), "1:1",
         "Clean modern kitchen editorial macro studio photograph on bright white quartz stone counter with subtle sparkling water sheen, 1:1 square. "
         f"{DISHCLOTH_DNA} "
         "Display two exact 20x20cm shimmering silver wire-mesh dishcloths neatly across the middle band (y=28% to 68%) — one flat showing the crisp dark-gray overlocked stitched border and shimmering silver lattice weave, one folded softly to demonstrate flexible double-layer thickness. "
         "Generous clean top 24% and bottom 25% airy space. ZERO text."),
        ("raw_03_before_after.png", (1000, 1000), "1:1",
         "Clean realistic kitchen Before-and-After split editorial photograph, 1:1 square, bright airy silver-white aesthetic. "
         f"{DISHCLOTH_DNA} "
         "Left half: rusty old tangled metal steel-wool ball and smelly dark greasy kitchen sponge next to a dirty grease-stained gas stove/pan bottom; "
         "right half: gleaming mirror-bright spotless stainless pot & clean kitchen stove wiped effortlessly with the fresh shimmering silver wire-mesh dishcloth resting cleanly in lower foreground. "
         "Clean top 20% and bottom 18% space. ZERO text."),
        ("raw_04_4scenes.png", (1000, 1000), "1:1",
         "Clean bright modern kitchen 2x2 grid photo collage with crisp thin white dividers, 1:1 square (leaving top 18% and bottom 16% uncluttered sky-white). "
         f"{DISHCLOTH_DNA} "
         "Top-Left: hand using the silver wire dishcloth with white soap foam cleaning a black non-stick frying pan gently; "
         "Top-Right: wiping greasy stainless gas stovetop & range hood spotless; "
         "Bottom-Left: gently scrubbing mud off fresh potatoes/carrots under running sink water with the silver mesh cloth; "
         "Bottom-Right: hanging the clean silver dishcloth neatly on a bright kitchen wall hook air-drying fresh. ZERO text."),
        ("raw_05_combo.png", (1000, 1000), "1:1",
         "Bright airy studio kitchen tabletop product display on a clean stepped white acrylic podium, 1:1 square. "
         f"{DISHCLOTH_DNA} "
         "Left side shows a neat stack of 10 shimmering silver wire-mesh dishcloths; right side shows an abundant tall family-stock stack of 20 shimmering silver wire-mesh dishcloths with crisp stitched edges. "
         "Generous clean top 24% and bottom 28% space for price comparison cards. ZERO text."),
        ("raw_detail_01_story.png", (1000, 1200), "3:4",
         "Bright sunlit modern Vietnamese home kitchen vertical editorial lifestyle photograph, 3:4 portrait. "
         f"{DISHCLOTH_DNA} "
         "A smiling young Vietnamese woman in a fresh white linen shirt stands beside a gleaming modern kitchen sink holding up a sparkling metallic silver wire-mesh dishcloth rich with fluffy white dish-soap bubbles, spotless pots gleaming beside her. "
         "Clean airy sky-white negative space in upper 26% and lower 22%. ZERO text."),
        ("raw_detail_02_steps.png", (1000, 1200), "3:4",
         "Clean bright kitchen 3-panel vertical step-by-step editorial photograph on white quartz counter, 3:4 portrait (top 18% and bottom 16% uncluttered). "
         f"{DISHCLOTH_DNA} "
         "Panel 1: wetting the silver wire dishcloth with a few drops of dish soap creating rich fluffy foam; "
         "Panel 2: hand gently wiping stubborn grease off a frying pan & kitchen sink effortlessly without scratching; "
         "Panel 3: rinsing straight under tap water — grease slides right off — and hanging neatly on a kitchen hook to fast-dry. ZERO text."),
    ],
    "m1": {
        "title_l1": "KHĂN RỬA BÁT",
        "title_l2": "LƯỚI BẠC 2 LỚP",
        "t1_sz": 48, "t2_sz": 50,
        "sub_pill": "KHÔNG DÍNH DẦU MỠ  •  KHÔNG XƯỚC CHẢO  •  NHANH KHÔ KHÔNG HÔI",
        "zoom1": {"title": "CỌ SẠCH KHÔNG XƯỚC", "lines": ["Sợi lưới kim loại mềm", "đánh bay vết cháy khét,", "an toàn chảo chống dính"]},
        "zoom2": {"title": "XẢ NƯỚC TRÔI DẦU", "lines": ["Mắt lưới rỗng thoáng khí,", "xả nhẹ là sạch dầu mỡ,", "phơi siêu nhanh khô ráo"]},
        "benefits": [
            ("sparkle", "2 LỚP DỆT DÀY DẶN", "Kích thước chuẩn 20x20cm"),
            ("shield", "VIỀN KHÓA CẠNH CHẮC", "Không bung sợi, êm da tay"),
            ("check", "DÙNG KHÔ & ƯỚT ĐA NĂNG", "Rửa nồi, lau bếp, chà rau củ"),
        ],
        "price_card": {
            "ribbon": "COMBO 20 MIẾNG SIÊU HỜI",
            "orig_price": "68.000₫",
            "hero_price": "34.000₫",
            "hero_unit": "/ 20 MIẾNG",
            "foot_line": "Combo 5-10-20-50 miếng  •  Kho Bình Dương giao 24h",
        },
    },
    "m2": {
        "title": "CẤU TẠO SỢI LƯỚI BẠC 2 LỚP CAO CẤP",
        "sub_pill": "KHÓA VIỀN CHẮC CHẮN  •  TẠO BỌT DÀY MỊN  •  BỀN GẤP NHIỀU LẦN MÚT THƯỜNG",
        "callouts": [
            ("1. SỢI LƯỚI BẠC DỆT MẮT KIM CƯƠNG", "Tăng ma sát đánh sạch vết cháy nồi &", "dầu mỡ cứng đầu mà vẫn mềm mại êm tay."),
            ("2. BẢO VỆ LỚP CHỐNG DÍNH & BẾP TỪ", "Không làm trầy xước chảo chống dính,", "bếp kính hay bồn rửa inox như búi sắt cũ."),
            ("3. ĐƯỜNG MAY KHÓA CẠNH SIÊU CHẮC", "Bo viền kỹ lưỡng 4 cạnh không tưa rách,", "vò giặt thoải mái dùng bền suốt nhiều tuần."),
            ("4. THOÁT NƯỚC NHANH — HẾT MÙI ẨM", "Mắt lưới thông thoáng treo lên ráo ngay,", "hạn chế nhớt bẩn và mùi hôi khó chịu."),
        ],
    },
    "m3": {
        "title": "BỎ NGAY BÚI SẮT RỈ & MIẾNG MÚT HÔI NHỚT",
        "sub_pill": "ĐỔI SANG KHĂN LƯỚI BẠC 2 LỚP — SẠCH BÓNG GỌN BẾP CHỈ TRONG VÀI GIÂY",
        "before_badge": "BÚI SẮT / MÚT CŨ",
        "after_badge": "KHĂN LƯỚI BẠC 2 LỚP",
        "before_lines": ["Búi sắt rỉ sét đâm tay, làm xước chảo chống dính", "Mút rửa bát tích dầu nhớt, ẩm mốc có mùi hôi"],
        "after_lines": ["Cọ sạch dầu mỡ cháy khét mà êm tay, không xước nồi", "Xả qua nước sạch là trôi dầu ngay, treo lên khô liền"],
    },
    "m4": {
        "title": "1 CHIẾC KHĂN ĐA NĂNG • CÂN MỌI GÓC BẾP",
        "sub_pill": "RỬA CHẢO CHỐNG DÍNH  •  LAU BẾP GA  •  CHÀ RAU CỦ  •  LAU BỒN RỬA",
        "tags": [
            "1. Cọ nồi chảo chống dính không trầy xước",
            "2. Lau sạch dầu mỡ bếp ga, máy hút mùi",
            "3. Rửa sạch đất cát vỏ khoai tây, cà rốt",
            "4. Treo góc bếp thoáng mát siêu nhanh khô",
        ],
    },
    "m5": {
        "title": "SẮM COMBO 20 MIẾNG DÙNG DẦN CẢ NĂM",
        "left_title": "COMBO 10 MIẾNG",
        "left_price": "19.000₫",
        "left_sub": "Kích thước 20x20cm • 2 lớp viền khóa",
        "right_title": "COMBO 20 MIẾNG TIẾT KIỆM",
        "right_price": "34.000₫",
        "right_sub": "Chỉ 1.700₫/miếng • Có sẵn combo 5/10/20/50",
    },
    "d1": {
        "title": "KHĂN RỬA BÁT LƯỚI BẠC 2 LỚP",
        "sub": "Trợ Thủ Đắc Lực Cho Căn Bếp Sạch Bóng — Không Dính Dầu Mỡ",
        "card_title": "TẠI SAO HÀNG VẠN BẾP VIỆT ĐÃ ĐỔI SANG KHĂN LƯỚI BẠC?",
        "bullets": [
            "Đánh bay vết dầu mỡ & đáy nồi cháy khét nhanh gọn mà không làm xước chảo chống dính",
            "Rửa xong xả nhẹ dưới vòi nước là trôi sạch dầu, mắt lưới rỗng phơi siêu nhanh khô",
        ],
    },
    "d2": {
        "title": "CẬN CẢNH SỢI LƯỚI KIM LOẠI 2 LỚP KHÓA VIỀN",
        "blk1": {
            "title": "SẠCH DẦU MỠ — AN TOÀN CHẢO CHỐNG DÍNH",
            "l1": "Sợi lưới ánh bạc mềm dẻo tạo bọt cực nhanh chỉ với vài giọt",
            "l2": "nước rửa chén, cọ êm trên chảo chống dính, bát đĩa sứ và bếp từ.",
        },
        "blk2": {
            "title": "XẢ NƯỚC LÀ SẠCH — KHÔNG NHỚT KHÔNG HÔI",
            "l1": "Cấu trúc mắt lưới thoáng giúp nước và dầu mỡ thoát trôi lập tức,",
            "l2": "treo gọn sau khi dùng luôn khô ráo sạch sẽ cho lần nấu tiếp theo.",
        },
    },
    "d3": {
        "title": "HƯỚNG DẪN SỬ DỤNG & BẢO QUẢN BỀN LÂU",
        "sub_pill": "DÙNG KHÔ LAU BỤI  •  DÙNG ƯỚT TẠO BỌT CỌ NỒI CHẢO CỰC ĐÃ",
        "steps": [
            ("BƯỚC 1", "Làm ướt khăn lưới bạc và nhỏ vài giọt nước rửa chén tạo bọt mịn"),
            ("BƯỚC 2", "Chà nhẹ bề mặt nồi chảo, bếp ga, bồn rửa hoặc vỏ rau củ sạch bóng"),
            ("BƯỚC 3", "Xả sạch dưới vòi nước, vắt nhẹ và treo lên móc cho nhanh khô ráo"),
        ],
    },
    "d4": {
        "specs": [
            ("Tên sản phẩm", "Khăn rửa bát lưới kim loại ánh bạc 2 lớp viền khóa cạnh"),
            ("Kích thước", "20 x 20 cm chuẩn rộng vừa tay, dệt 2 lớp dày dặn"),
            ("Thiết kế", "Sợi lưới mắt kim cương mềm mại + viền may khóa cạnh chắc chắn"),
            ("Phân loại", "Combo 5 miếng • 10 miếng • 20 miếng • 50 miếng (mua nhiều cực rẻ)"),
            ("Ứng dụng", "Rửa bát đĩa, chảo chống dính, bếp ga, bồn rửa, chà vỏ rau củ"),
        ],
        "trust": [
            "Hàng sẵn số lượng lớn tại kho Bình Dương — đóng gói & gửi vận chuyển trong 24h",
            "Đủ số lượng đúng phân loại combo khách đặt, kiểm tra kỹ viền may trước khi gửi",
            "Hỗ trợ đổi trả / hoàn tiền nhanh chóng nếu lỗi sản xuất hoặc giao thiếu số lượng",
        ],
    },
    "detail_copy_vi": """✨ ĐIỂM NỔI BẬT — KHĂN RỬA BÁT LƯỚI KIM LOẠI ÁNH BẠC 2 LỚP (20x20CM)
• Thiết kế 2 lớp sợi lưới kim loại ánh bạc dệt mắt kim cương mềm mại, tạo bọt dày nhanh chỉ với vài giọt nước rửa chén.
• Đánh bay vết dầu mỡ và vết cháy bám đáy nồi chảo dễ dàng mà KHÔNG làm trầy xước lớp chống dính, mặt kính bếp từ hay làm đau tay như búi sắt cũ.
• Mắt lưới thông thoáng thoát nước cực nhanh: rửa xong xả nhẹ dưới vòi nước là trôi sạch dầu mỡ, treo lên khô ráo ngay, hạn chế ẩm nhớt và mùi hôi.
• Đường may viền khóa cạnh 4 mặt chắc chắn, không bung sợi; dùng đa năng vừa rửa bát đĩa, lau bếp ga, bồn rửa vừa chà vỏ khoai củ cực tiện.

📦 PHÂN LOẠI COMBO TIẾT KIỆM (SẴN KHO BÌNH DƯƠNG)
• Combo 5 Miếng / 10 Miếng / 20 Miếng / 50 Miếng (Mua combo 20–50 miếng tiết kiệm nhất, thay dần cả năm!).

💡 HƯỚNG DẪN SỬ DỤNG
1. Dùng khô để lau bụi bề mặt bếp, bàn ăn hoặc làm ướt kết hợp nước rửa chén để cọ nồi chảo.
2. Xả sạch lại bằng nước thường và treo nơi thoáng mát để khăn khô nhanh.

🛡️ CAM KẾT CỦA KIM CÁT TÂM ĐIỆN
• Sẵn hàng tại kho Bình Dương — chuẩn bị và bàn giao vận chuyển trong 24 giờ.
• Đúng kích thước 20x20cm, đủ số lượng từng combo.
• Hỗ trợ đổi trả / hoàn tiền nhanh chóng nếu giao thiếu hoặc sản phẩm lỗi.""",
}


# ─── SKU 3: 7MM MINI FOLDABLE LAPTOP STAND (1738967337902704014) ──────────────
LAPTOP_DNA = (
    "EXACT PRODUCT APPEARANCE LOCK (match reference image 100%, IGNORE any text badges in reference): "
    "Ultra-slim 7mm compact rectangular-rounded zinc-alloy mini foldable laptop kickstand feet (~48x35x7mm per foot, sold as a pair of 2 small feet) "
    "with a small gray silicone anti-slip pad and a sleek fold-out angled support frame loop in two exact finishes: brushed metallic silver and matte space black. "
    "Compact mini feet that stick flat to the underside rear of a laptop (NOT a big full-width desk riser!). ZERO text or logos."
)

LAPTOP_CFG = {
    "sku_id": "laptop_stand_mini_vn",
    "product_id": "1738967337902704014",
    "out_slug": "laptop_stand_mini_v3",
    "ref_plate": str(ROOT / "tri_agent_hub/shared_files/ready_to_upload/laptop_stand_mini/_raw_plates/main_01_hook_a1_raw.png"),
    "brand_sub": "TECH ACCESSORIES",
    "palette": {
        "dark": (28, 38, 58, 255),
        "med": (52, 88, 152, 255),
        "pill": (46, 78, 136, 240),
        "ring": (92, 134, 202, 255),
        "tint": (240, 244, 250),
        "ink": (38, 46, 62, 255),
        "accent_badge": (232, 68, 92, 255),
        "price": (28, 72, 168, 255),
        "bg_page": (244, 246, 250, 255),
        "row_alt": (236, 240, 248, 255),
    },
    "plates": [
        ("raw_01_cover.png", (1000, 1000), "1:1",
         "One seamless natural studio portrait photograph (NOT a split-screen, NOT a diagram, NOT a graphic layout — pure unified camera photo!), square composition, soft bright luminous pearl-silver to cool light-gray seamless studio backdrop with clean empty light-gray wall space across the upper area and left side. "
         f"{LAPTOP_DNA} "
         "In the center foreground on a minimalist matte white cylindrical display pedestal rest two pairs of the exact 7mm mini foldable alloy laptop kickstands (one brushed silver pair and one matte black pair, one unfolded at a crisp ergonomic angle and one folded completely flat). "
         "On the right half in seamless soft studio lighting stands/sits a stylish confident young Vietnamese office creative in a crisp light-gray smart-casual shirt at a sleek light-wood desk typing comfortably on a thin silver ultrabook visibly lifted at a clean ergonomic angle by the silver mini foldable kickstand feet underneath. "
         "CRITICAL: PURE CONTINUOUS CAMERA PHOTOGRAPH ONLY. Strictly ZERO words, ZERO numbers, ZERO percentage labels, ZERO English text, ZERO borders, ZERO collage seams!"),
        ("raw_zoom_1.png", (512, 512), "1:1",
         "Ultra-crisp tech macro close-up photo showing the exact 7mm ultra-slim brushed silver mini foldable laptop kickstand folded completely flat against the sleek underside of a thin silver laptop — virtually invisible and pocket-thin. "
         f"{LAPTOP_DNA} Crisp clean studio lighting. ZERO text."),
        ("raw_zoom_2.png", (512, 512), "1:1",
         "Ultra-crisp low-angle macro side-view photo showing the exact brushed silver mini foldable alloy kickstand flipped open underneath the rear of a sleek silver laptop, creating a crisp airy 13-degree cooling elevation gap above the desk. "
         f"{LAPTOP_DNA} Clean studio lighting. ZERO text."),
        ("raw_02_macro.png", (1000, 1000), "1:1",
         "Minimalist industrial-design macro studio product photograph on a matte light pearl-gray tech surface, 1:1 square. "
         f"{LAPTOP_DNA} "
         "Arrange one brushed silver pair (1 unfolded, 1 folded flat) and one matte black pair cleanly across the middle band (y=28% to 68%), highlighting the precision hinge, 7mm ultra-slim profile, and gray silicone anti-slip grip pad. "
         "Generous clean top 24% and bottom 25% airy negative space. ZERO text, ZERO arrows."),
        ("raw_03_before_after.png", (1000, 1000), "1:1",
         "Clean side-by-side split comparison photograph separated by a thin vertical white line, square full-bleed camera photo (NO white text borders at top or bottom!). "
         f"{LAPTOP_DNA} "
         "Left half: silver laptop lying completely flat on a desk with tired awkward wrist bend and blocked bottom cooling vents; "
         "right half: silver laptop cleanly elevated at a comfortable ergonomic 13-degree typing tilt by the exact silver mini foldable kickstand feet underneath, relaxed comfortable wrist posture and clear airy cooling gap under the laptop. "
         "CRITICAL: PURE PHOTOGRAPH ONLY. Strictly DO NOT write the words BEFORE or AFTER or any English/Vietnamese letters anywhere!"),
        ("raw_04_4scenes.png", (1000, 1000), "1:1",
         "Clean minimalist lifestyle tech 2x2 grid photo collage with crisp thin white borders, 1:1 square (leaving top 18% and bottom 16% uncluttered silver-white). "
         f"{LAPTOP_DNA} "
         "Top-Left: working comfortably at a sunlit Saigon coffee shop table with silver laptop raised on mini kickstands; "
         "Top-Right: sleek laptop with kickstands folded completely flat sliding effortlessly into a slim backpack sleeve; "
         "Bottom-Left: using the exact matte black mini kickstand pair behind a slim tablet/keyboard on a tidy home office desk; "
         "Bottom-Right: peeling the clean reusable nano-adhesive backing and pressing the compact mini silver foot neatly onto a laptop underside. ZERO text."),
        ("raw_05_combo.png", (1000, 1000), "1:1",
         "Minimalist Apple-style studio tabletop display on a clean stepped white-gray acrylic podium, 1:1 square. "
         f"{LAPTOP_DNA} "
         "Left half displays 1 brushed silver pair (2 mini feet); right half displays the best-value 2-pair bundle (1 silver pair + 1 matte black pair = 4 mini feet total) neatly aligned. "
         "Generous clean top 24% and bottom 28% negative space for pricing cards. ZERO text."),
        ("raw_detail_01_story.png", (1000, 1200), "3:4",
         "Minimalist sunlit modern office & cafe vertical editorial tech lifestyle photograph, 3:4 portrait. "
         f"{LAPTOP_DNA} "
         "A sleek silver ultrabook sits elevated on a warm modern desk by the exact 7mm silver mini foldable kickstand feet with an airy cooling gap underneath, stylish young Vietnamese creator's hands typing effortlessly beside a minimal notebook and iced coffee. "
         "Clean airy cool-white space in upper 26% and lower 22%. ZERO text."),
        ("raw_detail_02_steps.png", (1000, 1200), "3:4",
         "Clean minimalist tech 3-panel vertical step-by-step installation & usage editorial photo on matte pale gray surface, 3:4 portrait (top 18% and bottom 16% clean). "
         f"{LAPTOP_DNA} "
         "Panel 1: wiping the rear underside of the laptop clean and peeling the protective film off the nano-adhesive pad on the mini alloy stand; "
         "Panel 2: pressing both mini feet evenly along the rear edge of the laptop underside; "
         "Panel 3: flipping the slim alloy feet open in 1 second to lift the laptop to an ideal ergonomic angle, or folding flat to slip into a laptop bag. ZERO text."),
    ],
    "m1": {
        "title_l1": "GIÁ ĐỠ LAPTOP MINI",
        "title_l2": "SIÊU MỎNG 7MM",
        "t1_sz": 46, "t2_sz": 50,
        "sub_pill": "GẤP PHẲNG VÔ HÌNH  •  THOÁNG KHÍ TẢN NHIỆT  •  ÊM CỔ TAY KHI GÕ",
        "zoom1": {"title": "SIÊU MỎNG CHỈ 7MM", "lines": ["Gập phẳng ôm sát đáy", "máy, bỏ balo túi chống", "sốc cực gọn không vướng"]},
        "zoom2": {"title": "NÂNG GÓC 8° - 13°", "lines": ["Tạo khe thoáng khí tản", "nhiệt đáy máy, gõ phím", "thoải mái đỡ mỏi cổ tay"]},
        "benefits": [
            ("sparkle", "HỢP KIM BỀN CHẮC", "Chịu lực vững vàng, không rung lắc"),
            ("shield", "KEO NANO KHÔNG VẾT", "Dán chắc chắn, bóc ra sạch sẽ"),
            ("check", "ĐỆM SILICONE CHỐNG TRƯỢT", "Bám bàn êm ái, bảo vệ mặt bàn"),
        ],
        "price_card": {
            "ribbon": "COMBO 2 ĐÔI (BẠC + ĐEN)",
            "orig_price": "65.000₫",
            "hero_price": "43.900₫",
            "hero_unit": "/ 2 ĐÔI",
            "foot_line": "1 đôi 24.900₫  •  3 đôi 59.900₫  •  Kho VN giao 24h",
        },
    },
    "m2": {
        "title": "NHỎ GỌN 7MM — BỀN BỈ & VỮNG CHẮC",
        "sub_pill": "CHẤT LIỆU HỢP KIM SANG TRỌNG  •  BẬT MỞ 1 GIÂY  •  PHÙ HỢP MỌI LAPTOP",
        "callouts": [
            ("1. THIẾT KẾ VÔ HÌNH DÀY 7MM", "Gập gọn phẳng lì dưới đáy laptop,", "mang đi học, đi làm, ra quán cafe siêu nhẹ."),
            ("2. NÂNG GÓC CHUẨN CÔNG THÁI HỌC", "Giữ tầm mắt & cổ tay tự nhiên hơn,", "giảm cảm giác mỏi vai gáy khi làm việc lâu."),
            ("3. KHE THOÁNG TẢN NHIỆT ĐÁY MÁY", "Hạn chế bí hơi mặt dưới, hỗ trợ quạt", "laptop lưu thông gió mát ổn định hơn."),
            ("4. KEO NANO + ĐỆM SILICONE ÊM ÁI", "Bám chắc đáy máy không để lại keo bẩn,", "chân đế có miếng silicone chống trượt bàn."),
        ],
    },
    "m3": {
        "title": "HẾT NÓNG MÁY & ĐAU MỎI CỔ TAY KHI GÕ PHÍM",
        "sub_pill": "NÂNG CẤP GÓC LÀM VIỆC CHUYÊN NGHIỆP CHỈ TRONG 1 GIÂY BẬT MỞ",
        "before_badge": "ĐẶT LAPTOP PHẲNG",
        "after_badge": "GẮN CHÂN ĐẾ MINI 7MM",
        "before_lines": ["Đáy máy áp sát bàn gây bí nhiệt, nóng máy nhanh", "Cúi đầu & gập cổ tay lâu dễ đau mỏi vai gáy"],
        "after_lines": ["Tạo khe thoáng tản nhiệt rõ rệt, máy mát êm hơn", "Góc nghiêng gõ phím cực êm tay, gập gọn bỏ túi ngay"],
    },
    "m4": {
        "title": "PHỤ KIỆN PHẢI CÓ CHO DÂN VĂN PHÒNG & SINH VIÊN",
        "sub_pill": "LÀM VIỆC QUÁN CAFE  •  GỌN GÀNG TRONG BALO  •  DÙNG CHO BÀN PHÍM & TABLET",
        "tags": [
            "1. Ra quán cafe bật 1 giây có góc gõ chuẩn",
            "2. Gập phẳng bỏ túi chống sốc không cộm",
            "3. Dùng cực tiện cho cả bàn phím & tablet",
            "4. Dán keo nano chắc chắn trong 5 giây",
        ],
    },
    "m5": {
        "title": "COMBO 2 ĐÔI DÙNG CHO LAPTOP & BÀN PHÍM",
        "left_title": "PHÂN LOẠI 1 ĐÔI",
        "left_price": "24.900₫",
        "left_sub": "Gồm 2 chân đế mini (Chọn Bạc hoặc Đen)",
        "right_title": "COMBO 2 ĐÔI (BẠC + ĐEN)",
        "right_price": "43.900₫",
        "right_sub": "Chỉ 21.950₫/đôi • Có thêm combo 3 đôi 59.9k",
    },
    "d1": {
        "title": "GIÁ ĐỠ LAPTOP MINI GẤP GỌN 7MM",
        "sub": "Gập Phẳng Vô Hình — Nâng Góc Gõ Êm Tay & Tản Nhiệt Mát Máy",
        "card_title": "TẠI SAO NÊN CHỌN CHÂN ĐẾ MINI THAY VÌ GIÁ ĐỠ CỒNG KỀNH?",
        "bullets": [
            "Siêu mỏng 7mm gắn cố định mặt đáy, bỏ balo túi xách nhẹ tênh không cần mang rời",
            "Bật mở 1 giây nâng góc thoáng khí tản nhiệt đáy máy, gõ phím cực vững không rung",
        ],
    },
    "d2": {
        "title": "CẬN CẢNH HỢP KIM SIÊU MỎNG & CHÂN SILICONE",
        "blk1": {
            "title": "MỎNG NHẸ 7MM — GẬP PHẲNG KHÔNG VƯỚNG",
            "l1": "Ôm gọn vào mặt sau laptop mà không hề tăng kích thước túi đựng,",
            "l2": "tiện mang đi học, họp văn phòng hay làm việc ngoài quán cà phê.",
        },
        "blk2": {
            "title": "BẬT MỞ 1 GIÂY — THOÁNG GIÓ TẢN NHIỆT",
            "l1": "Tạo khoảng không thoáng khí dưới đáy laptop giúp tản nhiệt tốt,",
            "l2": "kết hợp miếng đệm silicone bám mặt bàn vững vàng khi đánh máy.",
        },
    },
    "d3": {
        "title": "LẮP ĐẶT SIÊU NHANH CHỈ TRONG 3 BƯỚC",
        "sub_pill": "KEO NANO BÁM CHẮC  •  PHÙ HỢP LAPTOP 11 ĐẾN 17 INCH & BÀN PHÍM RỜI",
        "steps": [
            ("BƯỚC 1", "Lau sạch bụi phần mặt đáy sau của laptop và bóc màng bảo vệ keo"),
            ("BƯỚC 2", "Dán cân đối 2 chân đế sát mép sau laptop, ấn giữ chắc khoảng 10 giây"),
            ("BƯỚC 3", "Khi dùng bật nhẹ chân đế ra để nâng máy; xong việc gập phẳng gọn ngay"),
        ],
    },
    "d4": {
        "specs": [
            ("Tên sản phẩm", "Giá đỡ chân đế laptop mini gấp gọn siêu mỏng 7mm (1 đôi = 2 chiếc)"),
            ("Chất liệu", "Hợp kim cứng cáp + đệm silicone chống trượt + keo nano không vết"),
            ("Màu sắc", "2 màu tối giản sang trọng: Bạc Kim Loại & Đen Nhám"),
            ("Phân loại", "1 Đôi (24.900₫) • Combo 2 Đôi (43.900₫) • Combo 3 Đôi (59.900₫)"),
            ("Tương thích", "Mọi dòng laptop, MacBook 11-17 inch, bàn phím & tablet"),
        ],
        "trust": [
            "Hàng có sẵn tại kho Bình Dương — đóng gói chống sốc & gửi vận chuyển trong 24h",
            "Kiểm tra khớp gập trơn tru, đủ 2 chân đế/đôi nguyên vẹn trước khi đóng hàng",
            "Hỗ trợ đổi trả / hoàn tiền nhanh chóng nếu sản phẩm có lỗi hoặc giao sai màu",
        ],
    },
    "detail_copy_vi": """✨ ĐIỂM NỔI BẬT — GIÁ ĐỠ CHÂN ĐẾ LAPTOP MINI GẤP GỌN SIÊU MỎNG 7MM
• Thiết kế siêu mỏng chỉ 7mm gấp phẳng hoàn toàn ôm sát đáy máy: bỏ balo, túi chống sốc gọn nhẹ như không hề gắn gì — tạm biệt những chiếc giá đỡ cồng kềnh.
• Bật mở trong 1 giây tạo góc nghiêng công thái học thoải mái cho cổ tay & tầm mắt, đồng thời tạo khe thoáng khí giúp tản nhiệt đáy laptop mát máy hơn khi làm việc lâu.
• Chất liệu hợp kim chắc chắn kết hợp đệm silicone chống trượt giúp máy đứng vững vàng không rung lắc khi gõ phím.
• Dán bằng lớp keo nano bám chắc không để lại vết keo khi tháo; phù hợp cho mọi dòng laptop 11–17 inch, bàn phím rời và máy tính bảng.

📦 PHÂN LOẠI SẢN PHẨM (SẴN HÀNG KHO BÌNH DƯƠNG)
• 1 Đôi (2 chân đế — Bạc hoặc Đen): 24.900₫
• Combo 2 Đôi (Bạc + Đen hoặc tùy chọn): 43.900₫ (chỉ 21.950₫/đôi)
• Combo 3 Đôi siêu tiết kiệm: 59.900₫

💡 HƯỚNG DẪN LẮP ĐẶT
1. Lau sạch bụi vùng mép sau mặt đáy laptop.
2. Bóc lớp màng keo nano, dán cân đối 2 chân đế song song hai bên và ấn giữ 10 giây.
3. Bật ra khi làm việc, gập phẳng gọn gàng khi cất vào balo.

🛡️ CAM KẾT CỦA KIM CÁT TÂM ĐIỆN
• Hàng sẵn kho Bình Dương — gửi vận chuyển nhanh trong 24 giờ.
• Kiểm tra kỹ khớp gập chắc chắn trước khi đóng gói.
• Hỗ trợ đổi trả / hoàn tiền nhanh chóng nếu lỗi sản xuất hoặc giao thiếu.""",
}

ALL_CFGS = {
    "oval_face_sponge_vn": SPONGE_CFG,
    "dishcloth_zero_vn": DISHCLOTH_CFG,
    "laptop_stand_mini_vn": LAPTOP_CFG,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skus", default="oval_face_sponge_vn,dishcloth_zero_vn,laptop_stand_mini_vn")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    for s in [x.strip() for x in args.skus.split(",") if x.strip()]:
        if s not in ALL_CFGS:
            raise ValueError(f"Unknown SKU: {s}")
        _compose_standard_v3_kit(ALL_CFGS[s], force_regen=args.force)


if __name__ == "__main__":
    main()
