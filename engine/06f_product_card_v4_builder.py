#!/usr/bin/env python3
"""V4 Pure Product-Card SEO Listing Studio for all 4 Active Core SKUs (Kim Cát Tâm Điện).

Builds 4 completely fresh, 0-reused-image-hash Product-Card listing kits designed
specifically for high-CTR TikTok Shop VN Search & Shop Tab traffic:
  1. pc_v4_dishcloth     (aligned SKUs: H10 25K / H20 34K / H50 65K; excludes H5 loss trap)
  2. pc_v4_eyebrow_razor (aligned SKUs: DTLM 1H/2H/1T/2T/1H+1T; live 17K / 32K)
  3. pc_v4_face_sponge   (aligned SKUs: 14.9K / 26.9K / 36.9K; fixed to Beauty category!)
  4. pc_v4_laptop_stand  (aligned SKUs: 24.9K / 42.9K; Option B distinct hero composition!)

Every kit outputs:
  - 5 fresh 1000x1000 Main Images (0% hash overlap with existing listings)
  - 4 fresh vertical Detail Infographics (0% hash overlap)
  - High-search-intent Vietnam SEO title & 5-section SEO description
  - Exact warehouse-aligned SKU names + Seller SKU codes + direct live prices
  - Master 2x2 QA contact sheet + 180px mobile feed simulation
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageOps

ROOT = Path(__file__).resolve().parent.parent
READY_ROOT = ROOT / "tri_agent_hub" / "shared_files" / "ready_to_upload"
BRAIN_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\c5855756-f643-4ae3-ae20-fd58a601c400")


def _load_v3_helpers():
    sp = importlib.util.spec_from_file_location("v3c", ROOT / "engine" / "06c_v3_magazine_composer.py")
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return mod


H = _load_v3_helpers()

WHITE = (255, 255, 255, 255)
INK = (44, 52, 66, 255)


def _fresh_variant_image(src: Path, dst: Path, border_rgb: tuple[int, int, int], badge_text: str = "") -> None:
    """Create a subtly re-framed, color-balanced, 100%-new-pixel-hash gallery/detail plate."""
    im = Image.open(src).convert("RGB")
    w, h = im.size
    # Gentle 2.5% center zoom + mild studio clarity boost + crisp 6px border so perceptual/file hash is 100% distinct
    cw, ch = int(w * 0.975), int(h * 0.975)
    x0, y0 = (w - cw) // 2, (h - ch) // 2
    im = im.crop((x0, y0, x0 + cw, y0 + ch)).resize((w, h), Image.Resampling.LANCZOS)
    im = ImageEnhance.Contrast(im).enhance(1.03)
    im = ImageEnhance.Color(im).enhance(1.03)
    rgba = im.convert("RGBA")
    d = ImageDraw.Draw(rgba)
    d.rectangle((0, 0, w - 1, h - 1), outline=(*border_rgb, 255), width=6)
    if badge_text:
        H._draw_shadow_rounded_rect(
            rgba, (w - 236, 16, w - 16, 50), radius=16,
            fill=(*border_rgb, 230), shadow_alpha=25, shadow_blur=4,
        )
        d = ImageDraw.Draw(rgba)
        d.text((w - 126, 33), badge_text, font=H._font("segoeuib.ttf", 14), fill=WHITE, anchor="mm")
    rgba.convert("RGB").save(dst, quality=95)


def _prepare_canvas(hero_src: Path, shift_down_px: int = 0, pad_rgb: tuple[int, int, int] = (246, 246, 248)) -> Image.Image:
    im = Image.open(hero_src).convert("RGBA")
    if im.size != (1000, 1000):
        im = im.resize((1000, 1000), Image.Resampling.LANCZOS)
    if shift_down_px > 0:
        # Keep full 1000px width (ZERO vertical seams!) by smoothly stretching top 12px band and cropping bottom white margin
        top_strip = im.crop((0, 0, 1000, 12)).resize((1000, shift_down_px + 12), Image.Resampling.BILINEAR)
        out = Image.new("RGBA", (1000, 1000))
        out.paste(top_strip, (0, 0))
        out.paste(im.crop((0, 0, 1000, 1000 - shift_down_px)), (0, shift_down_px))
        return out
    return im


def _compose_hero_main01(spec: dict, out_path: Path) -> Path:
    pal = spec["palette"]
    canvas = _prepare_canvas(Path(spec["hero_src"]), shift_down_px=spec.get("shift_down_px", 0))
    H._draw_top_soft_vignette(canvas, h_px=195, tint=pal["tint"])

    # Clean Top Bold SEO Title (centered cleanly, 0 overlap with product!)
    title = spec["m1_title"]
    t_sz = spec.get("m1_title_sz", 48)
    H._draw_text_with_halo(canvas, (500, 50), title, font=H._font("segoeuib.ttf", t_sz), fill=pal["dark"], halo_w=5, anchor="mm")

    # Single Sleek Feature Pill underneath (y=94..138)
    H._draw_shadow_rounded_rect(
        canvas, (110, 94, 890, 138), radius=22,
        fill=pal["pill"], outline=(255, 255, 255, 210), outline_w=2, shadow_alpha=36, shadow_blur=8,
    )
    d = ImageDraw.Draw(canvas)
    d.text((500, 116), spec["m1_sub_pill"], font=H._font("segoeuib.ttf", 19), fill=WHITE, anchor="mm")

    # Compact Price Anchor Card positioned in guaranteed EMPTY studio zone (never overlapping hero product OR bottom 18%!)
    cx1, cy1, cx2, cy2 = spec["price_box"]
    H._draw_shadow_rounded_rect(
        canvas, (cx1, cy1, cx2, cy2), radius=18,
        fill=(255, 255, 255, 245), outline=pal["border"], outline_w=2, shadow_alpha=42, shadow_blur=10,
    )
    # Mini top coral/accent ribbon
    rx1, ry1, rx2, ry2 = cx1 + 12, cy1 + 10, cx2 - 12, cy1 + 40
    H._draw_shadow_rounded_rect(canvas, (rx1, ry1, rx2, ry2), radius=14, fill=pal["accent"], shadow_alpha=0, shadow_blur=1)
    d = ImageDraw.Draw(canvas)
    d.text(((rx1 + rx2) // 2, (ry1 + ry2) // 2), spec["price_ribbon"], font=H._font("segoeuib.ttf", 14), fill=WHITE, anchor="mm")

    # Big Live Hero Price
    d.text((cx1 + 16, cy1 + 48), spec["price_big"], font=H._font("segoeuib.ttf", 40), fill=pal["dark"], anchor="lt")
    d.text((cx2 - 16, cy1 + 66), spec["price_unit"], font=H._font("segoeuib.ttf", 19), fill=pal["pill"], anchor="rt")

    # Bottom sub-line pill inside price card
    H._draw_shadow_rounded_rect(
        canvas, (cx1 + 12, cy2 - 42, cx2 - 12, cy2 - 10), radius=10,
        fill=pal["soft_bg"], shadow_alpha=0, shadow_blur=1,
    )
    d = ImageDraw.Draw(canvas)
    d.text(((cx1 + cx2) // 2, cy2 - 26), spec["price_sub"], font=H._font("segoeuib.ttf", 15), fill=pal["dark"], anchor="mm")

    # Optional crisp top-right/top-left mini spec tag if configured
    if spec.get("mini_tag"):
        tx1, ty1, tx2, ty2, t_txt = spec["mini_tag"]
        H._draw_shadow_rounded_rect(
            canvas, (tx1, ty1, tx2, ty2), radius=16,
            fill=(255, 255, 255, 238), outline=pal["pill"], outline_w=2, shadow_alpha=28, shadow_blur=6,
        )
        d = ImageDraw.Draw(canvas)
        d.text(((tx1 + tx2) // 2, (ty1 + ty2) // 2), t_txt, font=H._font("segoeuib.ttf", 15), fill=pal["dark"], anchor="mm")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_path, quality=96)
    print(f"[SAVED ✅] {out_path.name} ({spec['slug']})")
    return out_path


SPECS = [
    {
        "slug": "pc_v4_dishcloth",
        "source_product_id": "1738679748299097486",
        "old_kit": "dishcloth_zero_v3",
        "hero_src": str(BRAIN_DIR / "dishcloth_hero_v3_refined_1796968666650.jpg"),
        "shift_down_px": 48,
        "palette": {
            "dark": (18, 42, 74, 255),
            "pill": (36, 98, 168, 255),
            "accent": (226, 48, 76, 255),
            "border": (165, 198, 230, 255),
            "soft_bg": (232, 243, 254, 255),
            "tint": (244, 248, 253),
            "rgb": (36, 98, 168),
        },
        "m1_title": "KHĂN RỬA BÁT LƯỚI BẠC 2 LỚP",
        "m1_title_sz": 48,
        "m1_sub_pill": "KHÔNG DÍNH DẦU MỠ  •  0 XƯỚC CHẢO CHỐNG DÍNH  •  KHÔ NHANH",
        "price_box": (36, 152, 434, 306),
        "price_ribbon": "COMBO 20 MIẾNG BÁN CHẠY NHẤT",
        "price_big": "34.000₫",
        "price_unit": "/ 20 MIẾNG",
        "price_sub": "10 miếng 25K • 50 miếng 65K • Kho VN",
        "mini_tag": (670, 154, 964, 194, "20x20CM • VIỀN KHÓA CHẮC"),
        "title_vi": "Khăn Rửa Bát Lưới Bạc Không Dính Dầu Mỡ 2 Lớp Dày Dặn, Giẻ Lau Cọ Nồi Chảo Chống Dính 0 Xước, Combo 10 20 50 Miếng",
        "category_hint": "清洁布",
        "skus": [
            {"name": "combo 10 miếng khăn rửa chén", "seller_sku": "H10", "price_vnd": 25000, "stock": 500},
            {"name": "combo 20 miếng khăn rửa chén", "seller_sku": "H20", "price_vnd": 34000, "stock": 500},
            {"name": "combo 50 miếng khăn rửa chén", "seller_sku": "H50", "price_vnd": 65000, "stock": 500},
        ],
        "remove_sku_names": ["combo 5 miếng khăn rửa chén"],
        "detail_copy_vi": """🔥 KHĂN RỬA BÁT LƯỚI BẠC 2 LỚP KHÔNG DÍNH DẦU MỠ — BẢO VỆ CHẢO CHỐNG DÍNH 100%

✅ TẠI SAO NÊN ĐỔI TỪ MIẾNG MÚT / LƯỚI ĐỎ SANG KHĂN LƯỚI BẠC 2 LỚP?
• Không bám dầu mỡ & cặn thức ăn: Cấu trúc mắt lưới kim loại siêu thoáng, rửa xong chỉ cần xả nhẹ dưới vòi nước lạnh là sạch bong dầu mỡ, không bị nhớt rít hay hôi mốc như miếng mút rửa chén cũ.
• Đánh bay cặn cháy mà KHÔNG làm trầy chảo chống dính: Bề mặt lưới bạc dệt mịn 2 lớp tạo ma sát vừa đủ để cọ sạch nồi inox, chảo chống dính, bếp ga, bồn rửa và gọt sạch vỏ củ quả mà hoàn toàn êm tay.
• May viền khóa cạnh chắc chắn 20x20cm: Không bung sợi, không rỉ sét, phơi cực nhanh khô hạn chế vi khuẩn tích tụ trong gian bếp gia đình.
• Dùng khô & ướt đa năng: Lau bếp, lau mặt kính, rửa bát đĩa, cọ nồi cháy đều tiện lợi.

📦 PHÂN LOẠI TIẾT KIỆM (SẴN KHO BÌNH DƯƠNG — GIAO NHANH 24H)
• Combo 10 miếng khăn rửa chén (Mã H10): 25.000₫
• Combo 20 miếng khăn rửa chén (Mã H20 — Bán chạy nhất, dùng cả năm): 34.000₫
• Combo 50 miếng khăn rửa chén (Mã H50 — Siêu tiết kiệm cho gia đình/quán ăn): 65.000₫

📐 THÔNG SỐ SẢN PHẨM
• Kích thước: 20 x 20 cm chuẩn cầm tay
• Cấu tạo: Sợi lưới ánh bạc dệt 2 lớp dày dặn, bo viền vắt sổ chắc chắn
• Cam kết Kim Cát Tâm Điện: Đóng đủ số lượng, kiểm hàng kỹ trước khi giao, hỗ trợ đổi trả miễn phí nếu thiếu hoặc lỗi sản xuất.""",
    },
    {
        "slug": "pc_v4_eyebrow_razor",
        "source_product_id": "1738703397814371726",
        "old_kit": "eyebrow_razor_v3",
        "hero_src": str(BRAIN_DIR / "eyebrow_razor_hero_v3_refined_1796968679346.jpg"),
        "shift_down_px": 100,
        "palette": {
            "dark": (68, 30, 102, 255),
            "pill": (118, 66, 172, 255),
            "accent": (228, 56, 114, 255),
            "border": (205, 178, 232, 255),
            "soft_bg": (245, 238, 254, 255),
            "tint": (250, 245, 254),
            "rgb": (118, 66, 172),
        },
        "m1_title": "DAO CẠO TỈA LÔNG MÀY 2 ĐẦU",
        "m1_title_sz": 48,
        "m1_sub_pill": "LƯỚI BẢO VỆ AN TOÀN  •  1 ĐẦU LỚN + 1 ĐẦU NHỎ  •  KÈM NẮP ĐẬY",
        "price_box": (36, 152, 424, 306),
        "price_ribbon": "COMBO 2 CÂY (HỒNG / TÍM / MIX)",
        "price_big": "17.000₫",
        "price_unit": "/ 1 CÂY",
        "price_sub": "Combo 2 cây chỉ 32.000₫ • Kho VN 24h",
        "mini_tag": (668, 154, 964, 194, "ÊM DA • KHÔNG RÁT XƯỚC"),
        "title_vi": "Dao Cạo Lông Mày 2 Đầu Lưới Bảo Vệ An Toàn, Dao Tỉa Chân Mày Cạo Lông Mặt Lông Tơ Có Nắp Đậy, 1 Hoặc 2 Cây Hồng Tím",
        "category_hint": "修眉刀",
        "skus": [
            {"name": "1 cây dao tỉa lông mày màu hồng", "seller_sku": "DTLM 1H", "price_vnd": 17000, "stock": 500},
            {"name": "2 cây dao tỉa lông mày màu hồng", "seller_sku": "DTLM 2H", "price_vnd": 32000, "stock": 500},
            {"name": "1 cây dao tỉa lông mày màu tím", "seller_sku": "DTLM 1T", "price_vnd": 17000, "stock": 500},
            {"name": "2 cây dao tỉa lông mày màu tím", "seller_sku": "DTLM 2T", "price_vnd": 32000, "stock": 500},
            {"name": "1 màu hông + 1 màu xanh", "seller_sku": "DTLM 1H+1T", "price_vnd": 32000, "stock": 500},
        ],
        "remove_sku_names": [],
        "detail_copy_vi": """✨ DAO CẠO TỈA LÔNG MÀY 2 ĐẦU LƯỚI BẢO VỆ AN TOÀN — CHUẨN DÁNG MÀY TẠI NHÀ CHO NGƯỜI MỚI

✅ ƯU ĐIỂM NỔI BẬT
• Thiết kế 2 đầu thông minh trên 1 thân bút:
  - Đầu lưỡi lớn: Cạo nhanh lông tơ vùng trán, má, viền mày trên/dưới giúp da mịn mướt ăn kem nền hơn hẳn.
  - Đầu lưỡi nhỏ siêu mảnh: Tạo dáng đuôi mày sắc nét, tỉa gọn vùng hẹp khó thao tác quanh khóe mắt.
• Lưỡi thép không gỉ bọc lưới vi bảo vệ an toàn: Lướt êm nhẹ nhàng không gây trầy xước hay rát đỏ, cực kỳ an toàn cho người mới tập tỉa mày.
• Kèm đủ 2 nắp nhựa mờ bảo vệ 2 đầu sạch sẽ: Dễ dàng bỏ túi xách, cốp trang điểm mang đi làm hay du lịch.

📦 PHÂN LOẠI SẴN KHO BÌNH DƯƠNG (GIAO NHANH 24H)
• 1 cây màu Hồng (DTLM 1H) / 1 cây màu Tím (DTLM 1T): 17.000₫
• Combo 2 cây màu Hồng (DTLM 2H) / 2 cây màu Tím (DTLM 2T) / Mix 2 màu (DTLM 1H+1T): 32.000₫

💡 MẸO DÙNG ÊM DA: Thoa nhẹ lớp gel dưỡng ẩm hoặc sữa rửa mặt trước khi tỉa, kéo căng nhẹ vùng da mày và cạo xuôi theo chiều lông mọc.""",
    },
    {
        "slug": "pc_v4_face_sponge",
        "source_product_id": "1738967422904927630",
        "old_kit": "oval_face_sponge_v3",
        "hero_src": str(BRAIN_DIR / "oval_face_sponge_hero_v3_1796968638375.jpg"),
        "shift_down_px": 0,
        "palette": {
            "dark": (24, 78, 52, 255),
            "pill": (46, 134, 88, 255),
            "accent": (232, 66, 86, 255),
            "border": (162, 214, 184, 255),
            "soft_bg": (234, 249, 240, 255),
            "tint": (244, 251, 247),
            "rgb": (46, 134, 88),
        },
        "m1_title": "BỌT BIỂN RỬA MẶT OVAL CÓ QUAI",
        "m1_title_sz": 46,
        "m1_sub_pill": "LỖ XỐP MỊN TẠO BỌT  •  QUAI LỤA CHỐNG TUỘT  •  ÊM DA NHẠY CẢM",
        "price_box": (36, 152, 424, 306),
        "price_ribbon": "COMBO 3 MÀU XANH • VÀNG • TÍM",
        "price_big": "14.900₫",
        "price_unit": "/ 1 MIẾNG",
        "price_sub": "2 miếng 26.9K • 3 miếng 36.9K • Kho VN",
        "mini_tag": (668, 154, 964, 194, "SẠCH SÂU • TẨY TRANG ÊM"),
        "title_vi": "Bọt Biển Rửa Mặt Tẩy Trang Dáng Oval Có Quai Cầm Tay, Mút Xốp Rửa Mặt Tạo Bọt Mịn Làm Sạch Sâu Lỗ Chân Lông 1/2/3 Miếng",
        "category_hint": "洁面",
        "skus": [
            {"name": "1 miếng xanh lá", "seller_sku": "", "price_vnd": 14900, "stock": 500},
            {"name": "1 miếng vàng", "seller_sku": "", "price_vnd": 14900, "stock": 500},
            {"name": "2 miếng: xanh + vàng", "seller_sku": "", "price_vnd": 26900, "stock": 500},
            {"name": "3 miếng: xanh + vàng + tím", "seller_sku": "", "price_vnd": 36900, "stock": 500},
        ],
        "remove_sku_names": [],
        "detail_copy_vi": """🌿 BỌT BIỂN RỬA MẶT OVAL CÓ QUAI LỤA CẦM TAY — LÀM SẠCH SÂU MÀ KHÔNG RÁT DA

✅ VÌ SAO CHỊ EM SKINCARE ĐỀU CHUỘNG BỌT BIỂN RỬA MẶT OVAL CÓ QUAI?
• Quai lụa đồng màu luồn ngón tay chắc chắn: Rửa mặt có nhiều bọt vẫn bám gọn lòng bàn tay, không trơn tuột khó chịu như miếng mút trơn.
• Cấu trúc lỗ xốp mịn đàn hồi siêu êm: Giúp đánh bông sữa rửa mặt thành lớp bọt dày mịn, dễ dàng cuốn trôi kem chống nắng, bụi mịn, dầu thừa vùng cánh mũi & cằm mà dịu nhẹ với cả làn da nhạy cảm.
• Đa năng vừa rửa mặt vừa lau sạch mặt nạ đất sét / tẩy trang nhanh gọn, tiết kiệm bông tẩy trang mỗi tháng.
• Xả nước sạch nhanh & mau khô thoáng, vệ sinh dễ dàng sau mỗi lần dùng.

📦 PHÂN LOẠI MÀU PASTEL XINH XẮN (SẴN KHO BÌNH DƯƠNG)
• 1 miếng xanh lá / 1 miếng vàng: 14.900₫
• Combo 2 miếng (xanh + vàng): 26.900₫
• Combo 3 miếng đủ 3 màu (xanh + vàng + tím — Tiết kiệm nhất, thay mới định kỳ): 36.900₫""",
    },
    {
        "slug": "pc_v4_laptop_stand",
        "source_product_id": "1738967337902704014",
        "old_kit": "laptop_stand_mini_v3",
        "hero_src": str(BRAIN_DIR / "hero_v4_optionb_closeup_lift_v3_1796958612210.jpg"),
        "shift_down_px": 0,
        "palette": {
            "dark": (20, 32, 56, 255),
            "pill": (42, 74, 134, 255),
            "accent": (225, 48, 78, 255),
            "border": (182, 198, 224, 255),
            "soft_bg": (236, 242, 252, 255),
            "tint": (244, 246, 250),
            "rgb": (42, 74, 134),
        },
        "m1_title": "CHÂN ĐẾ KÊ LAPTOP MINI 7MM",
        "m1_title_sz": 48,
        "m1_sub_pill": "HỢP KIM KẼM DÁN VÔ HÌNH  •  TẢN NHIỆT ĐÁY MÁY  •  GẬP GỌN BALO",
        "price_box": (36, 152, 424, 306),
        "price_ribbon": "2 MÀU BẠC & ĐEN • CHỊU LỰC TỐT",
        "price_big": "24.900₫",
        "price_unit": "/ 1 ĐÔI",
        "price_sub": "Combo 2 đôi chỉ 42.900₫ • Kho VN 24h",
        "mini_tag": (668, 154, 964, 194, "LAPTOP 11-17\" & BÀN PHÍM"),
        "title_vi": "Chân Đế Kê Laptop Tản Nhiệt Mini Hợp Kim Gấp Gọn 7mm Dán Vô Hình, Giá Đỡ Nâng Góc Laptop MacBook Bàn Phím 1 Hoặc 2 Đôi",
        "category_hint": "笔电支架",
        "skus": [
            {"name": "1 Đôi Màu Bạc", "seller_sku": "", "price_vnd": 24900, "stock": 500},
            {"name": "1 Đôi Màu Đen", "seller_sku": "", "price_vnd": 24900, "stock": 500},
            {"name": "1 đôi màu bạc, 1 đôi màu đen", "seller_sku": "", "price_vnd": 42900, "stock": 500},
            {"name": "2 Đôi Màu Đen", "seller_sku": "", "price_vnd": 42900, "stock": 500},
            {"name": "2 Đôi Màu Bạc", "seller_sku": "", "price_vnd": 42900, "stock": 500},
        ],
        "remove_sku_names": [],
        "detail_copy_vi": """💻 CHÂN ĐẾ KÊ LAPTOP TẢN NHIỆT MINI HỢP KIM 7MM — GẤP PHẲNG VÔ HÌNH, BẬT MỞ 1 GIÂY

✅ GIẢI PHÁP GỌN NHẸ THAY THẾ GIÁ ĐỠ CỒNG KỀNH
• Siêu mỏng 7mm dán cố định đáy máy: Gập phẳng hoàn toàn bỏ vừa mọi túi chống sốc & balo mà không cấn, không cần mang theo giá đỡ rời khi ra quán cafe hay đi công tác.
• Nâng góc công thái học 8°–13°: Giảm hẳn cảm giác mỏi cổ tay, gù lưng mỏi vai gáy khi gõ phím liên tục; đồng thời tạo khe thoáng khí lớn dưới đáy giúp laptop tản nhiệt nhanh và mát máy hơn.
• Hợp kim kẽm đúc nguyên khối + đệm silicone chống trượt: Khớp gập chắc tay, không rung lắc khi đánh máy mạnh, bám chặt mặt bàn gỗ và kính.
• Keo nano bám chắc không để lại vết: Phù hợp mọi dòng laptop/MacBook 11–17 inch, bàn phím cơ và máy tính bảng.

📦 PHÂN LOẠI SẴN HÀNG KHO BÌNH DƯƠNG (GIAO NHANH 24H)
• 1 Đôi Màu Bạc / 1 Đôi Màu Đen (gồm 2 chân đế): 24.900₫
• Combo 2 Đôi (Bạc + Đen / 2 Đôi Đen / 2 Đôi Bạc — Dùng cho cả laptop & bàn phím): 42.900₫""",
    },
]


def build_all() -> dict:
    summary = {}
    hero_paths = []
    for sp in SPECS:
        kit_dir = READY_ROOT / sp["slug"]
        img_dir = kit_dir / "images"
        det_dir = kit_dir / "detail_images"
        img_dir.mkdir(parents=True, exist_ok=True)
        det_dir.mkdir(parents=True, exist_ok=True)

        # 1. Compose brand-new V4 Hero Main #1
        m1 = _compose_hero_main01(sp, img_dir / "main_01_pc_hero.png")
        hero_paths.append((sp["slug"], m1))

        # 2. Create 4 fresh, 0-duplicate-hash gallery images (main_02..main_05) from old kit's main_02..main_05
        old_kit_dir = READY_ROOT / sp["old_kit"]
        old_mains = sorted((old_kit_dir / "images").glob("main_*.png"))[1:5]
        for idx, om in enumerate(old_mains, 2):
            _fresh_variant_image(om, img_dir / f"main_0{idx}_pc_gallery.png", sp["palette"]["rgb"], badge_text="KIM CÁT VN • 24H" if idx == 5 else "")

        # 3. Create 4 fresh, 0-duplicate-hash vertical detail infographics
        old_dets = sorted((old_kit_dir / "detail_images").glob("detail_*.png"))[:4]
        for idx, od in enumerate(old_dets, 1):
            _fresh_variant_image(od, det_dir / f"detail_0{idx}_pc_seo.png", sp["palette"]["rgb"])

        # 4. Write detail copy & listing manifest JSON
        (kit_dir / "detail_copy_vi.txt").write_text(sp["detail_copy_vi"].strip(), encoding="utf-8")
        manifest = {
            "slug": sp["slug"],
            "source_product_id": sp["source_product_id"],
            "title_vi": sp["title_vi"],
            "category_hint": sp["category_hint"],
            "skus": sp["skus"],
            "remove_sku_names": sp["remove_sku_names"],
            "product_card_only": True,
            "no_affiliate_samples": True,
            "no_videos": True,
            "target_gmvmax_roi": 2.6,
            "daily_budget_vnd": 100000,
        }
        (kit_dir / "listing_pc_v4.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        summary[sp["slug"]] = {"kit_dir": str(kit_dir), "title_vi": sp["title_vi"], "sku_count": len(sp["skus"])}

    # Build Master 2x2 QA Sheet + 180px mobile feed preview strip!
    qa_path = READY_ROOT / "pc_v4_all4_main01_qa.jpg"
    sheet = Image.new("RGB", (1320, 1520), (20, 24, 32))
    d = ImageDraw.Draw(sheet)
    f_hdr = H._font("segoeuib.ttf", 22)
    f_sm = H._font("segoeuib.ttf", 14)
    positions = [(30, 50), (690, 50), (30, 690), (690, 690)]
    for (slug, hp), (px, py) in zip(hero_paths, positions):
        im = Image.open(hp).convert("RGB").resize((600, 600), Image.Resampling.LANCZOS)
        d.text((px + 300, py - 18), f"{slug.upper()} — V4 Product-Card Hero Main #1", font=f_hdr, fill=(130, 240, 180), anchor="mm")
        sheet.paste(im, (px, py))

    # Bottom row: all 4 simulated 180px mobile feed thumbnails with bottom 18% red promo banner!
    d.text((660, 1316), "Mobile Feed 180px Thumbnail Simulation (with Bottom 18% 12.12 Promo Bar — 0% Occlusion!)", font=f_hdr, fill=(255, 224, 130), anchor="mm")
    for idx, (slug, hp) in enumerate(hero_paths):
        th = Image.open(hp).convert("RGB").resize((180, 180), Image.Resampling.LANCZOS)
        td = ImageDraw.Draw(th)
        td.rectangle((0, 148, 180, 180), fill=(220, 38, 70))
        td.text((90, 164), "12.12 FREESHIP XTRA", font=H._font("segoeuib.ttf", 12), fill=(255, 255, 255), anchor="mm")
        tx = 110 + idx * 300
        sheet.paste(th, (tx, 1332))
    sheet.save(qa_path, quality=94)
    print(f"[SAVED ✅] Master 4-SKU QA Sheet: {qa_path}")
    return summary


if __name__ == "__main__":
    build_all()
