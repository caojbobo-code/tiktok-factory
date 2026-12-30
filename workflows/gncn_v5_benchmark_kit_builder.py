#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Góc Nhà Của Nàng — Benchmark V5 Kit Assembler (Category-Matched Top-Seller Palettes + 1688 Physical Lock QA).

Takes the 4 brand-new Nano Banana Benchmark V5 1:1 plates per product (`v5_raw/v5_01..04.png`),
normalizes `main_01..04.jpg` (1000x1000), composes category-palette-matched `main_05.jpg` (Combo Tier Selector),
`detail_01..02.jpg` (800x1000 vertical PDP infographics), and `sku_01..0N.jpg` (800x800 SKU variant cards),
writes `all_6_kits_manifest.json`, and builds side-by-side 1688-Ref vs V5-Gallery QA Contact Sheets.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
KIT_ROOT = ROOT / "tri_agent_hub" / "shared_files" / "gocnhacuanang_v1"
REF_ROOT = ROOT / "tri_agent_hub" / "shared_files" / "ready_to_upload" / "_batch1_ordered_refs"
ART_QA_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\c5855756-f643-4ae3-ae20-fd58a601c400\gncn_v5_benchmark_qa")
ART_QA_DIR.mkdir(parents=True, exist_ok=True)

FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_REG = r"C:\Windows\Fonts\segoeui.ttf"
if not Path(FONT_BOLD).exists():
    FONT_BOLD = r"C:\Windows\Fonts\arialbd.ttf"
    FONT_REG = r"C:\Windows\Fonts\arial.ttf"

WHITE = (255, 255, 255)
INK = (30, 36, 44)
MUTED = (98, 108, 120)


def fnt(sz: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, sz)


def draw_centered_fit(d: ImageDraw.ImageDraw, cx: int, y: int, text: str, max_w: int, max_sz: int, min_sz: int = 16, bold: bool = True, fill=INK) -> int:
    sz = max_sz
    while sz > min_sz:
        ft = fnt(sz, bold)
        bb = d.textbbox((0, 0), text, font=ft)
        if (bb[2] - bb[0]) <= max_w:
            break
        sz -= 2
    ft = fnt(sz, bold)
    bb = d.textbbox((0, 0), text, font=ft)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    d.text((cx - tw // 2, y - bb[1]), text, font=ft, fill=fill)
    return y + th


def draw_left_fit(d: ImageDraw.ImageDraw, x: int, y: int, text: str, max_w: int, max_sz: int, min_sz: int = 14, bold: bool = False, fill=INK) -> int:
    sz = max_sz
    while sz > min_sz:
        ft = fnt(sz, bold)
        bb = d.textbbox((0, 0), text, font=ft)
        if (bb[2] - bb[0]) <= max_w:
            break
        sz -= 1
    ft = fnt(sz, bold)
    bb = d.textbbox((0, 0), text, font=ft)
    d.text((x, y - bb[1]), text, font=ft, fill=fill)
    return y + (bb[3] - bb[1])


def draw_pill(d: ImageDraw.ImageDraw, cx: int, y: int, text: str, bg, fg=WHITE, sz: int = 20, px: int = 20, py: int = 8) -> int:
    ft = fnt(sz, True)
    bb = d.textbbox((0, 0), text, font=ft)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x0, y0 = cx - tw // 2 - px, y
    x1, y1 = cx + tw // 2 + px, y + th + py * 2
    d.rounded_rectangle([x0, y0, x1, y1], radius=(y1 - y0) // 2, fill=bg)
    d.text((cx - tw // 2, y0 + py - bb[1]), text, font=ft, fill=fg)
    return y1


def load_contain_card(path: Path, size: tuple[int, int], bg=WHITE) -> Image.Image:
    """Fit full image inside `size` with ZERO cropping so infographics & text are never sliced!"""
    im = Image.open(path).convert("RGB")
    im = ImageOps.contain(im, size, method=Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", size, bg)
    canvas.paste(im, ((size[0] - im.width) // 2, (size[1] - im.height) // 2))
    return canvas


def load_clean_or_contain(path: Path, size: tuple[int, int], is_textfree_photo: bool, bg=WHITE) -> Image.Image:
    return load_fit(path, size) if is_textfree_photo else load_contain_card(path, size, bg=bg)


def paste_rounded(canvas: Image.Image, im: Image.Image, xy: tuple[int, int], radius: int = 22) -> None:
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, im.size[0], im.size[1]], radius=radius, fill=255)
    canvas.paste(im, xy, mask)


# Category-matched Benchmark V5 palettes (each mirrors its #1 VN bestseller visual DNA!)
PRODUCTS = [
    {
        "code": "#N8",
        "slug": "gncn_01_nano_hair_remover",
        "ref_1688": REF_ROOT / "nano_hair_remover_white_real.png",
        "theme": {
            "bg": (253, 246, 239),       # Warm pearl champagne (KUYOCO V5 style)
            "primary": (166, 86, 58),    # Warm rose-terracotta
            "accent": (219, 98, 66),     # Coral highlight
            "soft": (246, 232, 220),
            "ink": (74, 44, 34),
        },
        "short_name": "ĐÁ TẨY LÔNG THỦY TINH NANO",
        "title_vi": "Đá Tẩy Lông Thủy Tinh Nano Trắng Mịn Da Không Đau Dụng Cụ Triệt Lông Tay Chân Tái Sử Dụng Góc Nhà Của Nàng",
        "weight_g": 70,
        "dims_cm": [11, 7, 4],
        "combo_head": "CHỌN PHÂN LOẠI PHÙ HỢP · GIAO ĐÚNG MẪU TRẮNG",
        "combo_sub": "Đóng gói túi OPP sạch sẽ kín đáo · Tái sử dụng nhiều lần không cần lưỡi dao",
        "tiers": [("1 Cái (Màu Trắng)", "Gọn nhẹ dùng cá nhân", False), ("Combo 2 Cái", "Tiết kiệm tối đa · Nên mua", True)],
        "bullets": [
            "Mặt kính tinh thể Nano khắc vi điểm: Mài nhẵn sợi lông dịu nhẹ, không gây xước da.",
            "Thân nhựa ABS trắng sứ ôm tay: 100% thủ công không dùng điện, an toàn mọi lúc.",
            "Rửa sạch dưới vòi nước 5 giây: Tái sử dụng bền bỉ nhiều lần, tiết kiệm chi phí.",
            "Đóng túi OPP gọn sạch: Dễ mang du lịch, khuyên thoa kem dưỡng ẩm sau khi dùng.",
        ],
        "specs": [
            ("Chất liệu", "Nhựa ABS trắng sứ + Mặt kính Nano khắc vi điểm"),
            ("Kích thước", "10.5 × 6.5 cm | Trọng lượng ~66g"),
            ("Đóng gói", "Túi OPP trong suốt bảo vệ sạch sẽ (Không hộp giấy)"),
            ("Phân loại", "1 Cái Trắng Sứ / Combo 2 Cái - Nên mua"),
            ("Xuất kho", "Kho Bình Dương (Unitown) · Giao nhanh toàn quốc"),
        ],
        "skus": [
            {"label": "1 Cái Trắng Sứ", "original_price_vnd": 128000, "sale_price_vnd": 64000, "stock": 500, "is_hero": False, "sub": "Màu Trắng · Túi OPP gọn nhẹ"},
            {"label": "1 Cái Trắng Sứ (K2)", "original_price_vnd": 140000, "sale_price_vnd": 70000, "stock": 0, "is_hero": False, "sub": "Màu Trắng · Túi OPP"},
            {"label": "Combo 2 Cái - Nên mua", "original_price_vnd": 214000, "sale_price_vnd": 107000, "stock": 500, "is_hero": True, "sub": "Tiết kiệm nhất · 1 ở nhà 1 du lịch"},
            {"label": "Combo 2 Cái (K2)", "original_price_vnd": 234000, "sale_price_vnd": 117000, "stock": 0, "is_hero": False, "sub": "Bộ 2 Cái Trắng Sứ"},
        ],
    },
    {
        "code": "#06",
        "slug": "gncn_02_volume_magic_comb",
        "ref_1688": REF_ROOT / "volume_comb_grey_ref.png",
        "theme": {
            "bg": (252, 248, 240),       # Sunlit cream salon (Aura/Trendify V5 style)
            "primary": (92, 58, 38),     # Rich espresso brown
            "accent": (196, 110, 56),    # Warm caramel terracotta
            "soft": (242, 232, 216),
            "ink": (62, 42, 28),
        },
        "short_name": "LƯỢC TẠO PHỒNG CHÂN TÓC XÁM KHÓI",
        "title_vi": "Lược Sấy Tạo Phồng Chân Tóc Xám Khói 2 Tầng Răng Gỡ Rối Massage Da Đầu Chống Xẹp Mái Góc Nhà Của Nàng",
        "weight_g": 85,
        "dims_cm": [24, 8, 5],
        "combo_head": "CHỌN PHÂN LOẠI TIẾT KIỆM — MỖI CÂY CÓ HỘP RIÊNG",
        "combo_sub": "Bản xám khói trong mờ 2 tầng răng chuẩn khuôn · Tiện để nhà & mang đi làm",
        "tiers": [("1 Cây Có Hộp", "Dùng cá nhân gọn nhẹ", False), ("Combo 2 Cây", "1 ở nhà + 1 túi xách", False), ("Bộ 3 Cây", "Gia đình siêu hời", True)],
        "bullets": [
            "Răng phân tầng cao thấp xen kẽ: Luồn sâu nâng chân tóc mái & đỉnh đầu phồng tự nhiên.",
            "Đầu răng bo tròn massage: Êm dịu da đầu, gỡ rối mượt cả tóc khô lẫn tóc ướt.",
            "Thân lược xám khói cong ôm đầu: Nhẹ tay dễ tạo kiểu phồng bồng bềnh chỉ trong 30 giây.",
            "Đóng hộp riêng từng cây: Sạch sẽ, bảo vệ răng lược khi vận chuyển và mang đi du lịch.",
        ],
        "specs": [
            ("Màu sắc", "Xám khói trong mờ phối răng đen đầu tròn"),
            ("Thiết kế", "Lưng cong công thái học · Răng 2 tầng cao thấp"),
            ("Đóng gói", "Hộp riêng từng cây sạch sẽ bảo vệ răng lược"),
            ("Phân loại", "1 Cây / Combo 2 Cây / Bộ 3 Cây - Nên mua"),
            ("Xuất kho", "Kho Bình Dương (Unitown) · Giao nhanh toàn quốc"),
        ],
        "skus": [
            {"label": "1 Cây Xám Khói (Hộp riêng)", "original_price_vnd": 84000, "sale_price_vnd": 42000, "stock": 500, "is_hero": False, "sub": "Xám trong mờ · Có hộp riêng"},
            {"label": "1 Cây Xám Khói (K2)", "original_price_vnd": 92000, "sale_price_vnd": 46000, "stock": 0, "is_hero": False, "sub": "Xám trong mờ · Có hộp"},
            {"label": "Combo 2 Cây (Chủ lực)", "original_price_vnd": 140000, "sale_price_vnd": 70000, "stock": 500, "is_hero": False, "sub": "1 ở nhà + 1 mang đi làm"},
            {"label": "Combo 2 Cây (K2)", "original_price_vnd": 154000, "sale_price_vnd": 77000, "stock": 0, "is_hero": False, "sub": "Combo 2 Cây Có Hộp"},
            {"label": "Bộ 3 Cây - Nên mua", "original_price_vnd": 192000, "sale_price_vnd": 96000, "stock": 500, "is_hero": True, "sub": "Gia đình siêu hời · Mỗi cây 1 hộp"},
            {"label": "Bộ 3 Cây (K2)", "original_price_vnd": 210000, "sale_price_vnd": 105000, "stock": 0, "is_hero": False, "sub": "Bộ 3 Cây Có Hộp"},
        ],
    },
    {
        "code": "#04",
        "slug": "gncn_03_pu_lotion_applicator",
        "ref_1688": REF_ROOT / "pu_lotion_solid_3colors_real.png",
        "theme": {
            "bg": (255, 255, 255),       # Pure white studio (ELLE HA V5 style)
            "primary": (214, 72, 62),    # Vibrant coral-red
            "accent": (46, 138, 78),     # Fresh bright grass-green
            "soft": (245, 249, 246),
            "ink": (34, 42, 48),
        },
        "short_name": "BÔNG MÚT DA PU CỠ ĐẠI 10x15CM",
        "title_vi": "Bông Mút Da PU Cỡ Đại 10x15cm Thoa Kem Dưỡng Thể Chống Thấm Không Hút Kem Có Quai Đeo Tay Góc Nhà Của Nàng",
        "weight_g": 30,
        "dims_cm": [15, 11, 3],
        "combo_head": "CHỌN MÀU TRƠN YÊU THÍCH HOẶC SET 3 MÀU SIÊU HỜI",
        "combo_sub": "Mặt trước Da PU Trắng chống thấm · Mặt sau màu trơn + quai thun đen chắc chắn",
        "tiers": [("1 Miếng Trơn", "Vàng / Đỏ / Xanh", False), ("Combo 2 Miếng", "Tiện chia kem ngày & đêm", False), ("Set 3 Màu", "Đủ 3 màu giá tốt nhất", True)],
        "bullets": [
            "Mặt trước Da PU trắng chống thấm mịn: Không hút ngược kem vào lõi, tiết kiệm 50% dưỡng chất.",
            "Cỡ đại giọt nước 10×15cm: Phủ rộng tay, chân, vai — tán kem body & chống nắng nhanh gấp 3 lần.",
            "Mặt sau màu trơn + quai thun đen co giãn: Cầm ôm chắc bàn tay, giữ tay luôn sạch sẽ.",
            "Vệ sinh siêu nhanh 5 giây: Chỉ cần lau bằng khăn ướt hoặc tráng nước ấm rồi dùng lại lâu dài.",
        ],
        "specs": [
            ("Kích thước", "Cỡ đại 10 × 15 cm (Dáng giọt nước)"),
            ("Cấu tạo 2 mặt", "Mặt thoa Da PU Trắng láng + Mặt sau màu trơn quai thun đen"),
            ("3 màu trơn", "Vàng Chanh · Đỏ Tươi · Xanh Lá (Không hình in)"),
            ("Đóng gói", "Túi OPP sạch sẽ (Chọn 1 Miếng / Combo 2 / Set 3 Màu)"),
            ("Xuất kho", "Kho Bình Dương (Unitown) · Giao nhanh toàn quốc"),
        ],
        "skus": [
            {"label": "1 Miếng - Vàng Chanh", "original_price_vnd": 128000, "sale_price_vnd": 64000, "stock": 500, "is_hero": False, "sub": "Bán chạy #1 · Mặt PU Trắng", "swatch": (245, 206, 46)},
            {"label": "1 Miếng - Đỏ Tươi", "original_price_vnd": 128000, "sale_price_vnd": 64000, "stock": 500, "is_hero": False, "sub": "Màu Đỏ trơn · Mặt PU Trắng", "swatch": (222, 54, 48)},
            {"label": "1 Miếng - Xanh Lá", "original_price_vnd": 128000, "sale_price_vnd": 64000, "stock": 500, "is_hero": False, "sub": "Xanh lá tươi · Mặt PU Trắng", "swatch": (64, 158, 66)},
            {"label": "1 Miếng (K2)", "original_price_vnd": 140000, "sale_price_vnd": 70000, "stock": 0, "is_hero": False, "sub": "1 Miếng cỡ đại 10x15cm"},
            {"label": "Combo 2 Miếng (2 Màu)", "original_price_vnd": 214000, "sale_price_vnd": 107000, "stock": 500, "is_hero": False, "sub": "1 thoa chống nắng + 1 dưỡng thể"},
            {"label": "Set 3 Màu - Nên mua", "original_price_vnd": 300000, "sale_price_vnd": 150000, "stock": 500, "is_hero": True, "sub": "Đủ Vàng + Đỏ + Xanh giá ưu đãi"},
            {"label": "Set 3 Màu (K2)", "original_price_vnd": 330000, "sale_price_vnd": 165000, "stock": 0, "is_hero": False, "sub": "Set 3 Màu cỡ đại"},
        ],
    },
    {
        "code": "#01B",
        "slug": "gncn_04_glass_polishing_pad",
        "ref_1688": REF_ROOT / "glass_polishing_pad_01b_real.png",
        "theme": {
            "bg": (246, 252, 255),       # Bright crisp aqua-white (YUJIAO V5 style)
            "primary": (16, 74, 134),    # Deep clean navy blue
            "accent": (14, 148, 206),    # Fresh ocean aqua
            "soft": (228, 245, 252),
            "ink": (20, 44, 72),
        },
        "short_name": "MIẾNG ĐÁNH BÓNG TẨY CẶN CANXI 3 LỚP",
        "title_vi": "Miếng Đánh Bóng Tẩy Cặn Canxi Vách Kính Nhà Tắm 2 Mặt Trắng Lõi Xanh Đánh Sạch Ố Vòi Sen Gương Góc Nhà Của Nàng",
        "weight_g": 20,
        "dims_cm": [10, 5, 3],
        "combo_head": "CHỌN COMBO 2 – 3 – 5 MIẾNG DÙNG CẢ NĂM SIÊU HỜI",
        "combo_sub": "Bản 3 lớp Trắng-Xanh-Trắng chuẩn 9.1×4.1cm · Chỉ cần nhúng nước sạch",
        "tiers": [("Combo 2 Miếng", "Trải nghiệm sạch bóng", False), ("Bộ 3 Miếng", "Đủ dùng 2 phòng tắm", False), ("Bộ 5 Miếng", "Tiết kiệm tối đa cả năm", True)],
        "bullets": [
            "2 mặt trắng đánh bóng vi điểm: Chà sạch ố cặn canxi, vết xà phòng trên vách kính & vòi inox.",
            "Lõi bọt biển xanh ngọc đàn hồi: Giữ nước tốt, cầm chắc tay không bị gãy gập khi chà.",
            "Chỉ cần nhúng nước sạch: Không cần hóa chất tẩy rửa hắc mùi, an toàn cho da tay.",
            "Đa năng cho mọi bề mặt: Vách kính nhà tắm, gương soi, vòi sen inox, bồn sứ, kính bể cá.",
        ],
        "specs": [
            ("Kích thước", "9.1 × 4.1 cm (Thanh chữ nhật mỏng bo góc)"),
            ("Cấu tạo 3 lớp", "2 mặt trắng đánh bóng + Lõi bọt biển xanh bạc hà"),
            ("Ứng dụng", "Vách kính phòng tắm, gương, vòi sen inox, lavabo, bể cá"),
            ("Phân loại", "Combo 2 Miếng / Bộ 3 Miếng / Bộ 5 Miếng - Nên mua"),
            ("Xuất kho", "Kho Bình Dương (Unitown) · Sẵn hàng giao ngay"),
        ],
        "skus": [
            {"label": "Combo 2 Miếng", "original_price_vnd": 62000, "sale_price_vnd": 31000, "stock": 500, "is_hero": False, "sub": "Bản 3 lớp Trắng-Xanh 9.1×4.1cm"},
            {"label": "Combo 2 Miếng (K2)", "original_price_vnd": 68000, "sale_price_vnd": 34000, "stock": 0, "is_hero": False, "sub": "Combo 2 Miếng 3 lớp"},
            {"label": "Bộ 3 Miếng (Chủ lực)", "original_price_vnd": 84000, "sale_price_vnd": 42000, "stock": 500, "is_hero": False, "sub": "Phổ biến nhất · Đủ 2 phòng tắm"},
            {"label": "Bộ 3 Miếng (K2)", "original_price_vnd": 92000, "sale_price_vnd": 46000, "stock": 0, "is_hero": False, "sub": "Bộ 3 Miếng 3 lớp"},
            {"label": "Bộ 5 Miếng - Nên mua", "original_price_vnd": 128000, "sale_price_vnd": 64000, "stock": 500, "is_hero": True, "sub": "Siêu hời dùng cả năm · Tiết kiệm nhất"},
            {"label": "Bộ 5 Miếng (K2)", "original_price_vnd": 140000, "sale_price_vnd": 70000, "stock": 0, "is_hero": False, "sub": "Bộ 5 Miếng 3 lớp"},
        ],
    },
    {
        "code": "#14",
        "slug": "gncn_05_crevice_brush_black",
        "ref_1688": REF_ROOT / "crevice_brush_black_ref.png",
        "theme": {
            "bg": (247, 251, 255),       # Crisp sky-navy home-care style
            "primary": (22, 54, 96),     # Deep clean navy
            "accent": (32, 134, 204),    # Bright sky blue
            "soft": (232, 242, 252),
            "ink": (24, 38, 56),
        },
        "short_name": "BÀN CHẢI CỌ KHE HỞ NẸP KIM LOẠI 23CM",
        "title_vi": "Combo 10-20 Cây Bàn Chải Cọ Khe Hở Lông Cứng Nẹp Hợp Kim 23cm Vệ Sinh Ron Gạch Ray Cửa Sổ Bếp Góc Nhà Của Nàng",
        "weight_g": 220,
        "dims_cm": [24, 10, 6],
        "combo_head": "COMBO 10 – 15 – 20 CÂY TỔNG VỆ SINH CẢ NHÀ",
        "combo_sub": "Phân riêng cây cọ bếp, cọ toilet, cọ ray cửa sổ sạch sẽ & siêu tiết kiệm!",
        "tiers": [("Combo 10 Cây", "Đủ dùng cơ bản", False), ("Bộ 15 Cây", "Cả nhà sạch bóng", False), ("Bộ 20 Cây", "Tổng vệ sinh siêu rẻ", True)],
        "bullets": [
            "Lông cứng mật độ dày 9cm đầu vát 3cm: Luồn sâu đánh bật bụi bẩn, rêu mốc mọi khe hẹp.",
            "Nẹp hợp kim kẹp lông chắc chắn: Giữ chặt bó lông không bung tòe khi chà mạnh.",
            "Cán cong công thái học dài 23cm: Cầm chắc không mỏi tay, có lỗ treo vuông phơi gọn.",
            "Combo 10–20 cây tiện chia khu vực: Bếp, nhà tắm, cửa sổ riêng biệt đảm bảo vệ sinh.",
        ],
        "specs": [
            ("Kích thước", "Tổng dài 23 cm · Mặt lông 9 cm · Đầu vát 3 cm"),
            ("Cấu tạo", "Cán nhựa đen cong có lỗ treo + Nẹp hợp kim + Lông cứng"),
            ("Ứng dụng", "Ron gạch nhà tắm, ray trượt cửa sổ, chân vòi, khe bếp ga"),
            ("Phân loại", "Combo 10 Cây / Bộ 15 Cây / Bộ 20 Cây - Nên mua"),
            ("Xuất kho", "Kho Bình Dương (Unitown) · Giao nhanh toàn quốc"),
        ],
        "skus": [
            {"label": "Combo 10 Cây", "original_price_vnd": 84000, "sale_price_vnd": 42000, "stock": 500, "is_hero": False, "sub": "10 cây đen nẹp kim loại 23cm"},
            {"label": "Combo 10 Cây (K2)", "original_price_vnd": 92000, "sale_price_vnd": 46000, "stock": 0, "is_hero": False, "sub": "Combo 10 Cây 23cm"},
            {"label": "Bộ 15 Cây (Chủ lực)", "original_price_vnd": 118000, "sale_price_vnd": 59000, "stock": 500, "is_hero": False, "sub": "Phổ biến nhất · Chia đều các phòng"},
            {"label": "Bộ 15 Cây (K2)", "original_price_vnd": 130000, "sale_price_vnd": 65000, "stock": 0, "is_hero": False, "sub": "Bộ 15 Cây 23cm"},
            {"label": "Bộ 20 Cây - Nên mua", "original_price_vnd": 150000, "sale_price_vnd": 75000, "stock": 500, "is_hero": True, "sub": "Tổng vệ sinh siêu tiết kiệm"},
            {"label": "Bộ 20 Cây (K2)", "original_price_vnd": 162000, "sale_price_vnd": 81000, "stock": 0, "is_hero": False, "sub": "Bộ 20 Cây 23cm"},
        ],
    },
    {
        "code": "#07",
        "slug": "gncn_06_stainless_peeler_y",
        "ref_1688": REF_ROOT / "peeler_y_ref.png",
        "theme": {
            "bg": (252, 253, 255),       # Crisp pure white marble & deep navy (KICHIN V5 style)
            "primary": (20, 44, 88),     # Rich kitchen navy
            "accent": (36, 134, 84),     # Fresh vegetable green
            "soft": (236, 242, 250),
            "ink": (22, 34, 54),
        },
        "short_name": "DAO BÀO INOX NGUYÊN KHỐI CHỮ Y",
        "title_vi": "Dao Bào Gọt Vỏ Rau Củ Quả Inox Nguyên Khối Chữ Y Bản Rộng 5.3cm Sắc Bén Chống Gỉ Dày Dặn Góc Nhà Của Nàng",
        "weight_g": 70,
        "dims_cm": [14, 7, 3],
        "combo_head": "CHỌN 1 CHIẾC HOẶC COMBO 2 CHIẾC TIỆN NGHI",
        "combo_sub": "1 chiếc gọt rau củ nấu ăn · 1 chiếc gọt trái cây ăn sống cực kỳ vệ sinh!",
        "tiers": [("1 Chiếc Inox Dày", "Đúc nguyên khối 12.7×5.3cm", False), ("Combo 2 Chiếc", "Rau củ & trái cây riêng · Nên mua", True)],
        "bullets": [
            "Inox đúc liền khối dày dặn: Không cán nhựa, không lỏng chốt hay gãy cán, chống gỉ bền bỉ.",
            "Đầu chữ Y bản rộng 5.3cm sắc bén: Lưỡi kép xoay linh hoạt ôm sát bề mặt, bào vỏ mỏng đều.",
            "Tay cầm khung rỗng công thái học: Cầm nhẹ chắc tay, dễ treo móc gọn gàng trong bếp.",
            "Vệ sinh dễ dàng sau 5 giây: Xả nước là sạch bóng, không bám mùi hay tích nước ẩm mốc.",
        ],
        "specs": [
            ("Chất liệu", "Thép không gỉ (Inox nguyên khối không logo)"),
            ("Kích thước", "Dài 12.7 cm × Bản rộng 5.3 cm | Trọng lượng ~65g"),
            ("Thiết kế", "Đầu chữ Y lưỡi xoay sắc bén + Tay cầm khung rỗng"),
            ("Phân loại", "1 Chiếc Inox Nguyên Khối / Combo 2 Chiếc - Nên mua"),
            ("Xuất kho", "Kho Bình Dương (Unitown) · Giao nhanh toàn quốc"),
        ],
        "skus": [
            {"label": "1 Chiếc Inox Nguyên Khối", "original_price_vnd": 84000, "sale_price_vnd": 42000, "stock": 500, "is_hero": False, "sub": "Bản rộng 5.3cm · Inox dày chống gỉ"},
            {"label": "1 Chiếc Inox (K2)", "original_price_vnd": 92000, "sale_price_vnd": 46000, "stock": 0, "is_hero": False, "sub": "1 Chiếc Inox 12.7×5.3cm"},
            {"label": "Combo 2 Chiếc - Nên mua", "original_price_vnd": 140000, "sale_price_vnd": 70000, "stock": 500, "is_hero": True, "sub": "1 gọt rau củ + 1 gọt trái cây"},
            {"label": "Combo 2 Chiếc (K2)", "original_price_vnd": 154000, "sale_price_vnd": 77000, "stock": 0, "is_hero": False, "sub": "Combo 2 Chiếc Inox dày"},
        ],
    },
]


def load_fit(path: Path, size: tuple[int, int]) -> Image.Image:
    im = Image.open(path).convert("RGB")
    return ImageOps.fit(im, size, method=Image.Resampling.LANCZOS)


def render_main05_combo(cfg: dict, visual_plate: Path, out_path: Path, is_textfree: bool = False) -> None:
    th = cfg["theme"]
    im = Image.new("RGB", (1000, 1000), th["bg"])
    d = ImageDraw.Draw(im)

    # Top header banner in category primary color
    d.rectangle([0, 0, 1000, 150], fill=th["primary"])
    draw_centered_fit(d, 500, 32, cfg["combo_head"], max_w=930, max_sz=38, min_sz=22, bold=True, fill=WHITE)
    draw_centered_fit(d, 500, 96, cfg["combo_sub"], max_w=930, max_sz=22, min_sz=15, bold=False, fill=(242, 246, 250))

    # Hero visual plate: full-bleed if clean text-free photo, otherwise uncropped contain on clean white card!
    d.rounded_rectangle([40, 174, 960, 738], radius=26, fill=WHITE, outline=th["soft"], width=3)
    if is_textfree:
        plate = load_fit(visual_plate, (914, 558))
        paste_rounded(im, plate, (43, 177), radius=24)
    else:
        plate = load_contain_card(visual_plate, (900, 540), bg=WHITE)
        paste_rounded(im, plate, (50, 186), radius=20)

    # Bottom tier cards
    tiers = cfg["tiers"]
    n = len(tiers)
    gap = 22
    cw = (920 - gap * (n - 1)) // n
    y0, y1 = 762, 956
    for idx, (t_title, t_sub, is_best) in enumerate(tiers):
        x0 = 40 + idx * (cw + gap)
        x1 = x0 + cw
        cx = (x0 + x1) // 2
        if is_best:
            d.rounded_rectangle([x0, y0, x1, y1], radius=22, fill=th["primary"], outline=th["accent"], width=4)
            draw_pill(d, cx, y0 - 16, "NÊN MUA NHẤT", bg=th["accent"], fg=WHITE, sz=17, px=16, py=5)
            draw_centered_fit(d, cx, y0 + 50, t_title, max_w=cw - 28, max_sz=30, min_sz=20, bold=True, fill=WHITE)
            draw_centered_fit(d, cx, y0 + 114, t_sub, max_w=cw - 28, max_sz=20, min_sz=14, bold=False, fill=(235, 242, 245))
        else:
            d.rounded_rectangle([x0, y0, x1, y1], radius=22, fill=WHITE, outline=th["primary"], width=2)
            draw_centered_fit(d, cx, y0 + 48, t_title, max_w=cw - 28, max_sz=28, min_sz=19, bold=True, fill=th["ink"])
            draw_centered_fit(d, cx, y0 + 112, t_sub, max_w=cw - 28, max_sz=19, min_sz=14, bold=False, fill=MUTED)

    im.save(out_path, "JPEG", quality=94)


def render_detail_pages(cfg: dict, plates: list[Path], out_d1: Path, out_d2: Path) -> None:
    th = cfg["theme"]
    # Detail 01: Side-by-side FULL UNCROPPED 1:1 V5 infographics (zero text slicing!) + 4 benefit rows (800x1000)
    d1 = Image.new("RGB", (800, 1000), th["bg"])
    dr = ImageDraw.Draw(d1)
    dr.rectangle([0, 0, 800, 116], fill=th["primary"])
    draw_centered_fit(dr, 400, 24, f"ƯU ĐIỂM NỔI BẬT — {cfg['short_name']}", max_w=750, max_sz=28, min_sz=18, bold=True, fill=WHITE)
    draw_centered_fit(dr, 400, 72, "GÓC NHÀ CỦA NÀNG · KHO BÌNH DƯƠNG · ĐỔI TRẢ TRONG 7 NGÀY", max_w=750, max_sz=16, min_sz=12, bold=False, fill=(232, 240, 245))

    p1 = load_contain_card(plates[0], (350, 350), bg=WHITE)
    p2 = load_contain_card(plates[1], (350, 350), bg=WHITE)
    paste_rounded(d1, p1, (36, 140), radius=18)
    paste_rounded(d1, p2, (414, 140), radius=18)
    dr.rounded_rectangle([36, 140, 386, 490], radius=18, outline=th["soft"], width=2)
    dr.rounded_rectangle([414, 140, 764, 490], radius=18, outline=th["soft"], width=2)

    # 4 crisp benefit cards below
    by = 516
    for i, b in enumerate(cfg["bullets"], 1):
        dr.rounded_rectangle([36, by, 764, by + 102], radius=16, fill=WHITE, outline=th["soft"], width=2)
        parts = b.split(":", 1)
        head = f"0{i}. {parts[0].strip()}"
        body = parts[1].strip() if len(parts) > 1 else ""
        dr.ellipse([54, by + 20, 66, by + 32], fill=th["accent"])
        draw_left_fit(dr, 78, by + 14, head, max_w=668, max_sz=21, min_sz=15, bold=True, fill=th["primary"])
        draw_left_fit(dr, 78, by + 56, body, max_w=668, max_sz=18, min_sz=13, bold=False, fill=th["ink"])
        by += 114
    d1.save(out_d1, "JPEG", quality=93)

    # Detail 02: Technical Specs Table + 2 FULL UNCROPPED 1:1 V5 infographics + Shop Guarantee (800x1000)
    d2 = Image.new("RGB", (800, 1000), th["bg"])
    dr2 = ImageDraw.Draw(d2)
    dr2.rectangle([0, 0, 800, 108], fill=th["primary"])
    draw_centered_fit(dr2, 400, 22, "THÔNG SỐ SẢN PHẨM & CAM KẾT TỪ SHOP", max_w=740, max_sz=30, min_sz=20, bold=True, fill=WHITE)
    draw_centered_fit(dr2, 400, 68, "ẢNH CHỤP CHUẨN THỰC TẾ · KIỂM TRA KỸ TRƯỚC KHI XUẤT KHO", max_w=740, max_sz=16, min_sz=12, bold=False, fill=(232, 240, 245))

    ty = 128
    for i, (k, v) in enumerate(cfg["specs"]):
        bg_row = WHITE if i % 2 == 0 else th["soft"]
        dr2.rounded_rectangle([36, ty, 764, ty + 50], radius=10, fill=bg_row)
        draw_left_fit(dr2, 54, ty + 14, k, max_w=175, max_sz=18, min_sz=14, bold=True, fill=th["primary"])
        draw_left_fit(dr2, 238, ty + 14, v, max_w=510, max_sz=18, min_sz=14, bold=False, fill=th["ink"])
        ty += 56

    # Middle 2 uncropped 1:1 cards (340x340 each)
    p3 = load_contain_card(plates[2], (340, 340), bg=WHITE)
    p4 = load_contain_card(plates[3], (340, 340), bg=WHITE)
    paste_rounded(d2, p3, (44, 424), radius=18)
    paste_rounded(d2, p4, (416, 424), radius=18)
    dr2.rounded_rectangle([44, 424, 384, 764], radius=18, outline=th["soft"], width=2)
    dr2.rounded_rectangle([416, 424, 756, 764], radius=18, outline=th["soft"], width=2)

    dr2.rounded_rectangle([36, 788, 764, 968], radius=20, fill=th["primary"])
    draw_centered_fit(dr2, 400, 808, "CAM KẾT TỪ GÓC NHÀ CỦA NÀNG (KHO BÌNH DƯƠNG)", max_w=690, max_sz=22, min_sz=16, bold=True, fill=WHITE)
    guar = [
        "• Giao đúng mẫu, đúng kích thước và đúng phân loại khách chọn.",
        "• Đóng gói cẩn thận, gửi nhanh trong 24 giờ từ Kho Bình Dương.",
        "• Hỗ trợ đổi trả trong 7 ngày nếu sản phẩm lỗi vận chuyển (có video mở hộp).",
    ]
    gy = 854
    for g in guar:
        draw_left_fit(dr2, 64, gy, g, max_w=672, max_sz=17, min_sz=13, bold=False, fill=(238, 244, 248))
        gy += 34
    d2.save(out_d2, "JPEG", quality=93)


def render_sku_card(cfg: dict, sku: dict, hero_plate: Path, out_path: Path, is_textfree: bool = False) -> None:
    th = cfg["theme"]
    im = Image.new("RGB", (800, 800), th["bg"])
    d = ImageDraw.Draw(im)

    # Top sleek category pill header (ZERO floating overlap on the image!)
    badge_bg = th["accent"] if sku["is_hero"] else th["primary"]
    lbl_top = sku["label"].replace(" (K2)", "").upper()
    if sku["is_hero"] and "NÊN MUA" not in lbl_top:
        lbl_top = f"{lbl_top} · NÊN MUA"
    draw_pill(d, 400, 26, lbl_top[:32], bg=badge_bg, fg=WHITE, sz=25 if len(lbl_top) < 24 else 20, px=32, py=10)

    # Center square frame (530x530) -> uncropped 1:1 contain or crisp full-bleed text-free studio shot!
    d.rounded_rectangle([125, 106, 675, 656], radius=24, fill=WHITE, outline=th["soft"], width=3)
    if is_textfree:
        pl = load_fit(hero_plate, (544, 544))
        paste_rounded(im, pl, (128, 109), radius=22)
    else:
        pl = load_contain_card(hero_plate, (536, 536), bg=WHITE)
        paste_rounded(im, pl, (132, 113), radius=20)

    # Clean color indicator pill on left outside/bottom corner for #04 single colors!
    if "swatch" in sku:
        sw = sku["swatch"]
        d.rounded_rectangle([24, 290, 114, 470], radius=18, fill=WHITE, outline=sw, width=4)
        d.ellipse([43, 310, 95, 362], fill=sw, outline=(40, 40, 40), width=2)
        draw_centered_fit(d, 69, 378, "Màu Trơn", max_w=82, max_sz=14, min_sz=11, bold=True, fill=INK)
        d.ellipse([43, 404, 95, 444], fill=WHITE, outline=(180, 186, 192), width=2)
        draw_centered_fit(d, 69, 448, "PU Trắng", max_w=82, max_sz=13, min_sz=10, bold=True, fill=MUTED)

    # Bottom clean white spec pill
    d.rounded_rectangle([60, 676, 740, 770], radius=20, fill=WHITE, outline=th["accent"] if sku["is_hero"] else th["primary"], width=3 if sku["is_hero"] else 2)
    draw_centered_fit(d, 400, 690, sku["label"].replace(" (K2)", ""), max_w=640, max_sz=26, min_sz=18, bold=True, fill=th["primary"])
    draw_centered_fit(d, 400, 732, sku["sub"], max_w=640, max_sz=19, min_sz=14, bold=False, fill=MUTED)
    im.save(out_path, "JPEG", quality=93)


def build_qa_sheet(cfg: dict, main_paths: list[Path], detail_paths: list[Path], sku_paths: list[Path], out_qa: Path) -> None:
    """2x4 QA contact sheet: [1688 REAL REF] + [MAIN 01..05] + [DETAIL 01] + [HERO SKU] for 1-glance physical audit!"""
    th = cfg["theme"]
    W, H = 1800, 1020
    sheet = Image.new("RGB", (W, H), (24, 30, 36))
    d = ImageDraw.Draw(sheet)
    d.rectangle([0, 0, W, 64], fill=th["primary"])
    draw_left_fit(d, 24, 18, f"{cfg['code']} · {cfg['slug']} | 1688 Ref vs Benchmark V5 Gallery / PDP / SKU | {cfg['title_vi'][:74]}", max_w=1750, max_sz=23, min_sz=15, bold=True, fill=WHITE)

    cells = [
        ("1688 REAL REF", cfg["ref_1688"]),
        ("MAIN 01 COVER", main_paths[0]),
        ("MAIN 02 PROOF", main_paths[1]),
        ("MAIN 03 CRAFT/SPEC", main_paths[2]),
        ("MAIN 04 STEPS/SCENES", main_paths[3]),
        ("MAIN 05 COMBO TIER", main_paths[4]),
        ("DETAIL 01 PDP", detail_paths[0]),
        ("HERO SKU CARD", sku_paths[-2] if len(sku_paths) >= 2 else sku_paths[0]),
    ]
    cw, ch = 415, 415
    gx, gy = 26, 46
    for idx, (lbl, pth) in enumerate(cells):
        col = idx % 4
        row = idx // 4
        x0 = 28 + col * (cw + gx)
        y0 = 86 + row * (ch + gy)
        draw_left_fit(d, x0, y0 - 24, lbl, max_w=cw, max_sz=16, bold=True, fill=(230, 238, 245))
        if pth.exists():
            im_c = Image.open(pth).convert("RGB")
            if idx == 0:
                # Pad 1688 ref on white square so nothing is cropped!
                im_c = ImageOps.pad(im_c, (cw, ch), color=WHITE, method=Image.Resampling.LANCZOS)
            else:
                im_c = ImageOps.contain(im_c, (cw, ch), method=Image.Resampling.LANCZOS)
                bg_c = Image.new("RGB", (cw, ch), WHITE)
                bg_c.paste(im_c, ((cw - im_c.width) // 2, (ch - im_c.height) // 2))
                im_c = bg_c
            sheet.paste(im_c, (x0, y0))
    sheet.save(out_qa, "JPEG", quality=92)


def render_main04_spec_card(cfg: dict, hero_plate: Path, out_path: Path) -> None:
    """Clean 1000x1000 Category-Matched Spec & Trust Sheet when a product has 3 Nano Banana plates."""
    th = cfg["theme"]
    im = Image.new("RGB", (1000, 1000), th["bg"])
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1000, 138], fill=th["primary"])
    draw_centered_fit(d, 500, 26, f"THÔNG SỐ & ƯU ĐIỂM — {cfg['short_name']}", max_w=930, max_sz=34, min_sz=20, bold=True, fill=WHITE)
    draw_centered_fit(d, 500, 84, "GÓC NHÀ CỦA NÀNG · KHO BÌNH DƯƠNG · GIAO NHANH TOÀN QUỐC", max_w=930, max_sz=20, min_sz=14, bold=False, fill=(235, 242, 248))

    # Left visual panel: full uncropped 1:1 contain on clean white card so headline is NEVER sliced!
    d.rounded_rectangle([40, 166, 470, 686], radius=24, fill=WHITE, outline=th["soft"], width=3)
    left_im = load_contain_card(hero_plate, (416, 496), bg=WHITE)
    paste_rounded(im, left_im, (47, 178), radius=18)

    # Right 4 benefit cards
    by = 166
    for i, b in enumerate(cfg["bullets"], 1):
        d.rounded_rectangle([494, by, 960, by + 118], radius=18, fill=WHITE, outline=th["soft"], width=2)
        parts = b.split(":", 1)
        head = f"0{i}. {parts[0].strip()}"
        body = parts[1].strip() if len(parts) > 1 else ""
        draw_left_fit(d, 514, by + 16, head, max_w=428, max_sz=22, min_sz=15, bold=True, fill=th["primary"])
        # Wrap body into 2 lines cleanly
        words = body.split()
        l1, l2 = "", ""
        for w in words:
            if len(l1 + " " + w) <= 44:
                l1 = (l1 + " " + w).strip()
            else:
                l2 = (l2 + " " + w).strip()
        if l1:
            draw_left_fit(d, 514, by + 54, l1, max_w=428, max_sz=18, min_sz=13, bold=False, fill=th["ink"])
        if l2:
            draw_left_fit(d, 514, by + 82, l2, max_w=428, max_sz=18, min_sz=13, bold=False, fill=th["ink"])
        by += 134

    # Bottom specs bar
    d.rounded_rectangle([40, 712, 960, 960], radius=22, fill=WHITE, outline=th["primary"], width=2)
    sy = 728
    for idx_s, (k, v) in enumerate(cfg["specs"][:4]):
        bg_r = th["soft"] if idx_s % 2 == 0 else WHITE
        d.rounded_rectangle([58, sy, 942, sy + 48], radius=10, fill=bg_r)
        draw_left_fit(d, 76, sy + 13, k, max_w=200, max_sz=20, min_sz=15, bold=True, fill=th["primary"])
        draw_left_fit(d, 286, sy + 13, v, max_w=640, max_sz=20, min_sz=14, bold=False, fill=th["ink"])
        sy += 54
    im.save(out_path, "JPEG", quality=94)


def main() -> int:
    manifest_out = []
    for cfg in PRODUCTS:
        slug = cfg["slug"]
        pdir = KIT_ROOT / slug
        v5_raw = pdir / "v5_raw"
        plates = sorted(list(v5_raw.glob("v5_*.jpg")) + list(v5_raw.glob("v5_*.png")))
        if len(plates) < 3:
            raise RuntimeError(f"Need at least 3 Benchmark V5 plates in {v5_raw} (found {len(plates)})!")

        img_dir = pdir / "images"
        det_dir = pdir / "detail_images"
        sku_dir = pdir / "sku_images"
        for dd in (img_dir, det_dir, sku_dir):
            dd.mkdir(parents=True, exist_ok=True)
            for old in dd.glob("*"):
                old.unlink()

        # 1. Build 5 distinct 1000x1000 main gallery images!
        main_paths = []
        if len(plates) >= 4:
            for idx, pl in enumerate(plates[:4], 1):
                out_m = img_dir / f"main_0{idx}.jpg"
                load_fit(pl, (1000, 1000)).save(out_m, "JPEG", quality=95)
                main_paths.append(out_m)
            out_m5 = img_dir / "main_05.jpg"
            if cfg["code"] == "#01B":
                # #01B plate 4 is already a 5-pack combo card -> make main_05 clean Spec & Trust card!
                render_main04_spec_card(cfg, plates[1], out_m5)
            else:
                render_main05_combo(cfg, plates[0], out_m5)
            main_paths.append(out_m5)
            detail_plates = plates[:4]
        else:
            # 3 Nano Banana plates + clean Spec & Trust card (main_04) + Combo Tier card (main_05)
            for idx, pl in enumerate(plates[:3], 1):
                out_m = img_dir / f"main_0{idx}.jpg"
                load_fit(pl, (1000, 1000)).save(out_m, "JPEG", quality=95)
                main_paths.append(out_m)
            out_m4 = img_dir / "main_04.jpg"
            render_main04_spec_card(cfg, plates[1], out_m4)
            main_paths.append(out_m4)
            out_m5 = img_dir / "main_05.jpg"
            # Use clean text-free studio photo where physically 100% locked (#N8, #14, #07), otherwise uncropped contain!
            # For #07 peeler, use 1:1 anchored 1-piece (base_01_hero.jpg) & 2-piece combo (base_03_combo2.jpg) — NEVER old solid-handle image!
            if cfg["code"] == "#07" and (pdir / "raw_base" / "base_03_combo2.jpg").exists():
                combo_src = pdir / "raw_base" / "base_03_combo2.jpg"
                combo_tf = False
            else:
                clean_tf = {
                    "#N8": pdir / "raw_base" / "base_01_hero.jpg",
                    "#14": pdir / "raw_base" / "base_04_bundle10.jpg",
                    "#07": pdir / "raw_base" / "base_01_hero.jpg",
                }.get(cfg["code"])
                if clean_tf and clean_tf.exists():
                    combo_src = clean_tf
                    combo_tf = True
                else:
                    combo_src = plates[0]
                    combo_tf = False
            render_main05_combo(cfg, combo_src, out_m5, is_textfree=combo_tf)
            main_paths.append(out_m5)
            detail_plates = [plates[0], plates[1], plates[2], combo_src]

        # 2. Compose 2 vertical PDP Detail Infographics
        out_d1 = det_dir / "detail_01.jpg"
        out_d2 = det_dir / "detail_02.jpg"
        render_detail_pages(cfg, detail_plates, out_d1, out_d2)
        det_paths = [out_d1, out_d2]

        # 3. Compose per-SKU 800x800 variant cards
        sku_entries = []
        sku_paths = []
        clean_sku_photo = {
            "#N8": pdir / "raw_base" / "base_01_hero.jpg",
            "#14": pdir / "raw_base" / "base_04_bundle10.jpg",
            "#07": pdir / "raw_base" / "base_01_hero.jpg",
        }.get(cfg["code"])
        for idx, s in enumerate(cfg["skus"], 1):
            out_s = sku_dir / f"sku_0{idx}.jpg"
            if cfg["code"] == "#07" and ("Combo 2" in s["label"] or "2 Chiếc" in s["label"]) and (pdir / "raw_base" / "base_03_combo2.jpg").exists():
                src_plate, is_tf = pdir / "raw_base" / "base_03_combo2.jpg", True
            elif clean_sku_photo and clean_sku_photo.exists():
                src_plate, is_tf = clean_sku_photo, True
            elif len(plates) >= 4 and s["is_hero"] and cfg["code"] == "#01B":
                src_plate, is_tf = plates[3], False
            elif cfg["code"] == "#04" and len(plates) >= 2 and "Vàng" in s["label"]:
                src_plate, is_tf = plates[1], False
            else:
                src_plate, is_tf = plates[0], False
            render_sku_card(cfg, s, src_plate, out_s, is_textfree=is_tf)
            sku_paths.append(out_s)
            sku_entries.append({
                "label": s["label"],
                "original_price_vnd": s["original_price_vnd"],
                "sale_price_vnd": s["sale_price_vnd"],
                "stock": s["stock"],
                "is_hero": s["is_hero"],
                "image_path": str(out_s),
            })

        # 4. Build QA Board (with 1688 Real Ref side-by-side!)
        qa_path = ART_QA_DIR / f"QA_V5_{slug}.jpg"
        build_qa_sheet(cfg, main_paths, det_paths, sku_paths, qa_path)
        shutil.copy2(main_paths[0], ART_QA_DIR / f"COVER_V5_{slug}.jpg")

        manifest_out.append({
            "shop": "Góc Nhà Của Nàng",
            "code": cfg["code"],
            "slug": slug,
            "title_vi": cfg["title_vi"],
            "weight_g": cfg["weight_g"],
            "dims_cm": cfg["dims_cm"],
            "main_images": [str(p) for p in main_paths],
            "detail_images": [str(p) for p in det_paths],
            "skus": sku_entries,
        })
        print(f"BUILT V5 BENCHMARK KIT: {cfg['code']} {slug} (plates={len(plates)}) -> QA={qa_path.name}", flush=True)

    (KIT_ROOT / "all_6_kits_manifest.json").write_text(json.dumps(manifest_out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("ALL 6 BENCHMARK V5 KITS ASSEMBLED SUCCESSFULLY!", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
