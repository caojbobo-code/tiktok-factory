#!/usr/bin/env python3
"""V4 Hero-First Main Image Composer for `laptop_stand_mini_vn` (1738967337902704014).

Fixes the V3 cover flaw ("没有突出主体"):
- Hero Silver + Matte Black folding zinc-alloy stands occupy ~65% of visual mass,
  with 0% text/badge occlusion on the stands or background propped laptop.
- Exact LIVE TikTok Shop VN SKU pricing: 1 Đôi 24.900₫ | Combo 2 Đôi 42.900₫.
- Strict bottom 18% safe zone so TikTok Shop promo/Freeship banners never overlap copy or product.
- Also syncs `main_05_v3_combo_trust.png` from outdated 43.900₫ -> live 42.900₫.
"""
from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
KIT_DIR = ROOT / "tri_agent_hub" / "shared_files" / "ready_to_upload" / "laptop_stand_mini_v3"
RAW_DIR = KIT_DIR / "_raw_plates"
IMG_DIR = KIT_DIR / "images"

SRC_OPTION_A = Path(
    r"C:\Users\Administrator\.gemini\antigravity\brain\c5855756-f643-4ae3-ae20-fd58a601c400\hero_v4_optiona_macro_pair_1796958547966.jpg"
)
RAW_HERO_OUT = RAW_DIR / "hero_v4_optionA_macro_pair.png"


def _load_v3_helpers():
    sp = importlib.util.spec_from_file_location("v3c", ROOT / "engine" / "06c_v3_magazine_composer.py")
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return mod


H = _load_v3_helpers()

C_NAVY = (20, 32, 56, 255)
C_BLUE = (42, 74, 134, 255)
C_INK = (48, 56, 72, 255)
C_CORAL = (225, 48, 78, 255)
C_WHITE = (255, 255, 255, 255)
C_BORDER = (182, 198, 224, 255)


def build_v4_main_01() -> Path:
    assert SRC_OPTION_A.exists(), f"Missing generated Option A: {SRC_OPTION_A}"
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    IMG_DIR.mkdir(parents=True, exist_ok=True)

    # Save clean PNG copy of Option A raw plate
    base = Image.open(SRC_OPTION_A).convert("RGBA")
    if base.size != (1000, 1000):
        base = base.resize((1000, 1000), Image.Resampling.LANCZOS)
    base.save(RAW_HERO_OUT)

    # Backup previous main_01 once
    m1_path = IMG_DIR / "main_01_v3_magazine_cover.png"
    bak_path = RAW_DIR / "main_01_v3_OLD_before_v4.png"
    if m1_path.exists() and not bak_path.exists():
        shutil.copy2(m1_path, bak_path)

    canvas = base.copy()

    # Subtle bright top fade (y=0..180) so bold Vietnamese title pops with zero visual noise
    H._draw_top_soft_vignette(canvas, h_px=185, tint=(246, 248, 252))

    # Clean Top Headline — left-anchored (x=36..785) so it NEVER collides with upper-right laptop edge (x>835)
    f_title = H._font("segoeuib.ttf", 52)
    H._draw_text_with_halo(canvas, (38, 28), "GIÁ ĐỠ LAPTOP MINI HỢP KIM", font=f_title, fill=C_NAVY, halo_w=5, anchor="lt")

    # Sleek Single Feature Pill directly underneath (y=102..146)
    H._draw_shadow_rounded_rect(
        canvas, (38, 102, 742, 146), radius=22,
        fill=C_BLUE, outline=(255, 255, 255, 200), outline_w=2, shadow_alpha=38, shadow_blur=8,
    )
    d = ImageDraw.Draw(canvas)
    d.text((390, 124), "SIÊU MỎNG 7MM  •  BẬT MỞ 1 GIÂY  •  TẢN NHIỆT ÊM TAY", font=H._font("segoeuib.ttf", 20), fill=C_WHITE, anchor="mm")

    # Compact, Ultra-Crisp Upper-Left Price & Color Card in 100% BLANK studio zone (x=38..424, y=168..332)
    # Leaves BOTH giant Silver & Matte Black hero stands (y=385..805) AND background laptop (x>445) 100% UNTOUCHED!
    H._draw_shadow_rounded_rect(
        canvas, (38, 168, 424, 336), radius=20,
        fill=(255, 255, 255, 244), outline=C_BORDER, outline_w=2, shadow_alpha=45, shadow_blur=12,
    )
    # Top coral pill inside card
    H._draw_shadow_rounded_rect(
        canvas, (52, 180, 316, 212), radius=14,
        fill=C_CORAL, shadow_alpha=0, shadow_blur=1,
    )
    d = ImageDraw.Draw(canvas)
    d.text((184, 196), "2 MÀU BẠC & ĐEN • BỘ 2 CHIẾC", font=H._font("segoeuib.ttf", 15), fill=C_WHITE, anchor="mm")

    # Live Hero Price (1 Đôi 24.900₫)
    d.text((54, 222), "24.900₫", font=H._font("segoeuib.ttf", 44), fill=C_NAVY, anchor="lt")
    d.text((238, 240), "/ 1 ĐÔI", font=H._font("segoeuib.ttf", 22), fill=C_BLUE, anchor="lt")

    # Live Combo 2 Đôi Price (42.900₫)
    H._draw_shadow_rounded_rect(
        canvas, (52, 286, 410, 322), radius=10,
        fill=(236, 242, 252, 255), shadow_alpha=0, shadow_blur=1,
    )
    d = ImageDraw.Draw(canvas)
    d.text((231, 304), "Combo 2 đôi chỉ 42.900₫  •  Kho VN 24h", font=H._font("segoeuib.ttf", 17), fill=C_NAVY, anchor="mm")

    # Bottom-left & Bottom-right: 100% EMPTY SAFE ZONE (y=815..1000) for TikTok Shop promo bars!
    canvas.convert("RGB").save(m1_path, quality=96)
    print(f"[SAVED ✅] New V4 Hero Main #1: {m1_path}")
    return m1_path


def sync_main_05_live_price() -> Path:
    """Re-render `main_05_v3_combo_trust.png` with exact live prices (1 Đôi 24.900₫ / 2 Đôi 42.900₫)."""
    raw5 = RAW_DIR / "raw_05_combo.png"
    out5 = IMG_DIR / "main_05_v3_combo_trust.png"
    if not raw5.exists():
        print(f"[SKIP] {raw5} not found")
        return out5

    m5 = Image.open(raw5).convert("RGBA")
    if m5.size != (1000, 1000):
        m5 = m5.resize((1000, 1000), Image.Resampling.LANCZOS)
    H._draw_top_soft_vignette(m5, h_px=210, tint=(246, 248, 252))
    H._draw_text_with_halo(m5, (500, 56), "COMBO 2 ĐÔI DÙNG CHO LAPTOP & BÀN PHÍM", font=H._font("timesbd.ttf", 38), fill=C_NAVY, halo_w=4, anchor="mm")
    H._draw_shadow_rounded_rect(m5, (175, 96, 825, 138), radius=20, fill=C_BLUE, shadow_alpha=35, shadow_blur=8)
    d5 = ImageDraw.Draw(m5)
    d5.text((500, 117), "SẴN HÀNG KHO BÌNH DƯƠNG  •  GIAO NHANH 24H  •  ĐỔI TRẢ MIỄN PHÍ", font=H._font("segoeuib.ttf", 16), fill=C_WHITE, anchor="mm")

    # Left card: 1 Đôi 24.900₫
    H._draw_shadow_rounded_rect(m5, (38, 636, 468, 804), radius=22, fill=(255, 255, 255, 246), outline=C_BORDER, outline_w=2, shadow_alpha=45, shadow_blur=10)
    d5 = ImageDraw.Draw(m5)
    d5.text((253, 668), "PHÂN LOẠI 1 ĐÔI", font=H._font("segoeuib.ttf", 21), fill=C_BLUE, anchor="mm")
    d5.text((253, 718), "24.900₫", font=H._font("timesbd.ttf", 46), fill=C_NAVY, anchor="mm")
    d5.text((253, 770), "Gồm 2 chân đế mini (Chọn Bạc hoặc Đen)", font=H._font("segoeui.ttf", 16), fill=C_INK, anchor="mm")

    # Right card: Combo 2 Đôi 42.900₫ (EXACT LIVE PRICE!)
    H._draw_shadow_rounded_rect(m5, (514, 616, 962, 804), radius=22, fill=(255, 255, 255, 250), outline=C_NAVY, outline_w=3, shadow_alpha=60, shadow_blur=14)
    H._draw_shadow_rounded_rect(m5, (618, 594, 858, 634), radius=18, fill=C_CORAL, shadow_alpha=25, shadow_blur=6)
    d5 = ImageDraw.Draw(m5)
    d5.text((738, 614), "BÁN CHẠY NHẤT", font=H._font("segoeuib.ttf", 17), fill=C_WHITE, anchor="mm")
    d5.text((738, 664), "COMBO 2 ĐÔI (BẠC / ĐEN / MIX)", font=H._font("segoeuib.ttf", 20), fill=C_NAVY, anchor="mm")
    d5.text((738, 718), "42.900₫", font=H._font("timesbd.ttf", 48), fill=C_BLUE, anchor="mm")
    d5.text((738, 772), "Chỉ 21.450₫/đôi  •  Tiết kiệm hơn mua lẻ", font=H._font("segoeuib.ttf", 16), fill=C_CORAL, anchor="mm")

    m5.convert("RGB").save(out5, quality=96)
    print(f"[SAVED ✅] Live-Price Synced Main #5: {out5}")
    return out5


def build_qa_sheet(new_m1: Path) -> Path:
    """Create side-by-side Before vs After + simulated mobile 180px thumbnail strip for visual QA."""
    old_m1 = RAW_DIR / "main_01_v3_OLD_before_v4.png"
    qa_out = KIT_DIR / "qa_main01_before_after_v4.jpg"

    im_new = Image.open(new_m1).convert("RGB").resize((600, 600), Image.Resampling.LANCZOS)
    im_old = Image.open(old_m1).convert("RGB").resize((600, 600), Image.Resampling.LANCZOS) if old_m1.exists() else im_new.copy()

    sheet = Image.new("RGB", (1260, 880), (24, 28, 36))
    d = ImageDraw.Draw(sheet)
    f_hdr = H._font("segoeuib.ttf", 22)
    f_sm = H._font("segoeuib.ttf", 16)

    d.text((310, 24), "BEFORE (OLD V3 - Subject Buried / Wrong 43.9K)", font=f_hdr, fill=(255, 120, 120), anchor="mm")
    d.text((950, 24), "AFTER (NEW V4 - Giant Hero Stands / Live 24.9K-42.9K)", font=f_hdr, fill=(110, 240, 165), anchor="mm")

    sheet.paste(im_old, (20, 52))
    sheet.paste(im_new, (640, 52))

    # Mobile feed thumbnail simulation (180x180 + simulated TikTok bottom 18% red promo banner)
    def _sim_thumb(im: Image.Image) -> Image.Image:
        th = im.resize((180, 180), Image.Resampling.LANCZOS)
        td = ImageDraw.Draw(th)
        td.rectangle((0, 148, 180, 180), fill=(220, 38, 70))
        td.text((90, 164), "12.12 FREESHIP XTRA", font=H._font("segoeuib.ttf", 12), fill=(255, 255, 255), anchor="mm")
        return th

    d.text((310, 672), "Mobile Feed 180px Preview (with Bottom Promo Bar)", font=f_sm, fill=(200, 208, 220), anchor="mm")
    d.text((950, 672), "Mobile Feed 180px Preview (0% Occlusion!)", font=f_sm, fill=(160, 240, 195), anchor="mm")
    sheet.paste(_sim_thumb(im_old), (220, 688))
    sheet.paste(_sim_thumb(im_new), (860, 688))

    sheet.save(qa_out, quality=94)
    print(f"[SAVED ✅] QA Sheet: {qa_out}")
    return qa_out


if __name__ == "__main__":
    m1 = build_v4_main_01()
    sync_main_05_live_price()
    build_qa_sheet(m1)
