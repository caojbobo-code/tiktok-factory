#!/usr/bin/env python3
"""Generate clean Vietnamese 5-SKU KOC Catalog Poster for Zalo Private-Domain Outreach (WF31)."""
from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
OUT_JPG = ROOT / "tri_agent_hub" / "shared_files" / "koc_5sku_catalog_card_vi.jpg"

FONT_REG = r"C:\Windows\Fonts\segoeui.ttf"
FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"

ITEMS = [
    {
        "num": "01",
        "name": "Mút Nhám Tẩy Cặn Kính Nhà Tắm",
        "sub": "Hai mặt nhám mịn · Lõi EVA xanh ngọc · 9.1×4.1cm",
        "price": "22.000₫ / miếng",
        "comm": "HH 15% + Ads 7%",
        "badge": "MÃ MỚI · CÓ MẪU FREE",
        "badge_bg": (220, 38, 38),
        "pid": "1739046218178463118",
        "img": ROOT / "tri_agent_hub/shared_files/ready_to_upload/bathroom_magic_eraser_kimcat_v4/_raw_plates/v4_raw_01_hero_left.jpg",
        "fallback": ROOT / "products/bathroom_magic_eraser_vn/product_identity.png",
    },
    {
        "num": "02",
        "name": "Khăn Lưới Bạc 1 Lớp Không Dính Dầu",
        "sub": "Sợi bạc 1 lớp dệt mịn · 0 xước chảo chống dính",
        "price": "19.000₫ / 10 miếng",
        "comm": "HH 15% + Ads 7%",
        "badge": "TOP BÁN CHẠY BẾP",
        "badge_bg": (15, 118, 110),
        "pid": "1738679748299097486",
        "img": ROOT / "products/dishcloth_zero_vn/product_identity.png",
        "fallback": ROOT / "tri_agent_hub/shared_files/ready_to_upload/pc_v4_dishcloth/images/main_01_pc_hero.png",
    },
    {
        "num": "03",
        "name": "Dao Tỉa Lông Mày 2 Đầu Có Lược Chải",
        "sub": "Lưỡi lưới an toàn không rát da · Tặng kèm nắp đậy",
        "price": "17.000₫ / cây",
        "comm": "HH 16% + Ads 7%",
        "badge": "HOT LÀM ĐẸP · DỄ CHỐT",
        "badge_bg": (124, 58, 237),
        "pid": "1738703397814371726",
        "img": ROOT / "products/eyebrow_razor_fulltest/product_identity.png",
        "fallback": ROOT / "tri_agent_hub/shared_files/ready_to_upload/pc_v4_eyebrow_razor/images/main_01_pc_hero.png",
    },
    {
        "num": "04",
        "name": "Giá Đỡ Laptop Mini Hợp Kim Gấp Gọn 7mm",
        "sub": "Dán vô hình đáy máy · Nâng 2 góc thoáng tản nhiệt",
        "price": "37.000₫ / đôi",
        "comm": "HH 16% + Ads 7%",
        "badge": "AOV CAO · TIỀN TỐT",
        "badge_bg": (37, 99, 235),
        "pid": "1738967337902704014",
        "img": ROOT / "tri_agent_hub/shared_files/ready_to_upload/laptop_stand_mini_v3/_raw_plates/hero_v4_optionA_macro_pair.png",
        "fallback": ROOT / "products/laptop_stand_mini_vn/product_identity.png",
    },
    {
        "num": "05",
        "name": "Bông Rửa Mặt Oval Có Quai Cầm Tay",
        "sub": "Xốp mềm tạo bọt mịn · Chắc tay không tuột khi rửa",
        "price": "17.000₫ / miếng",
        "comm": "HH 15% + Ads 7%",
        "badge": "SKINCARE DỄ QUAY",
        "badge_bg": (217, 119, 6),
        "pid": "1738967422904927630",
        "img": ROOT / "tri_agent_hub/shared_files/ready_to_upload/oval_face_sponge_v3/_raw_plates/raw_01_cover.png",
        "fallback": ROOT / "products/oval_face_sponge_vn/product_identity.png",
    },
]


def _f(bold: bool, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)


def build_poster() -> Path:
    W, H = 1200, 1715
    canvas = Image.new("RGB", (W, H), (244, 247, 251))
    d = ImageDraw.Draw(canvas)

    # Top Hero Header Banner (Deep Navy-Teal Premium Look)
    d.rectangle([0, 0, W, 205], fill=(15, 23, 42))
    d.rectangle([0, 197, W, 205], fill=(16, 185, 129))

    top_tag = "KHO TỔNG BÌNH DƯƠNG · TIKTOK SHOP VN"
    tb = d.textbbox((0, 0), top_tag, font=_f(True, 18))
    d.rounded_rectangle([44, 26, 44 + (tb[2] - tb[0]) + 40, 66], radius=20, fill=(16, 185, 129))
    d.text((64, 34), top_tag, fill=(255, 255, 255), font=_f(True, 18))

    d.text((44, 78), "BỘ 5 MÃ HOT KOC · KIM CÁT TÂM ĐIỆN", fill=(255, 255, 255), font=_f(True, 44))
    d.text(
        (44, 140),
        "Hợp tác mở sẵn 100%  |  HH chuẩn 15-16% + HH Ads GMV Max 7%  |  Bơm 50K Ads khi lên clip",
        fill=(203, 213, 225),
        font=_f(False, 23),
    )

    # Render 5 clean horizontal product cards
    card_x0, card_x1 = 40, W - 40
    card_h = 236
    gap = 20
    y = 228

    for it in ITEMS:
        # Card shadow + white rounded box
        d.rounded_rectangle([card_x0 + 3, y + 4, card_x1 + 3, y + card_h + 4], radius=22, fill=(226, 232, 240))
        d.rounded_rectangle([card_x0, y, card_x1, y + card_h], radius=22, fill=(255, 255, 255), outline=(226, 232, 240), width=2)

        # Product photo square on the left (204x204)
        img_p = it["img"] if it["img"].exists() else it["fallback"]
        im = Image.open(img_p).convert("RGB")
        im = ImageOps.fit(im, (204, 204), method=Image.Resampling.LANCZOS)
        # Rounded mask for photo
        mask = Image.new("L", (204, 204), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, 204, 204], radius=16, fill=255)
        canvas.paste(im, (card_x0 + 16, y + 16), mask)

        # Number pill top-left of photo
        d.rounded_rectangle([card_x0 + 24, y + 24, card_x0 + 68, y + 54], radius=10, fill=(15, 23, 42))
        d.text((card_x0 + 34, y + 28), it["num"], fill=(255, 255, 255), font=_f(True, 18))

        # Right side info block
        tx = card_x0 + 244
        # Badge pill
        btxt = it["badge"]
        bb = d.textbbox((0, 0), btxt, font=_f(True, 17))
        bw = (bb[2] - bb[0]) + 26
        d.rounded_rectangle([tx, y + 18, tx + bw, y + 48], radius=14, fill=it["badge_bg"])
        d.text((tx + 13, y + 22), btxt, fill=(255, 255, 255), font=_f(True, 17))

        # Product ID chip on top-right
        pid_txt = f"ID: {it['pid']}"
        pb = d.textbbox((0, 0), pid_txt, font=_f(False, 17))
        pw = pb[2] - pb[0]
        d.rounded_rectangle([card_x1 - pw - 36, y + 18, card_x1 - 18, y + 48], radius=12, fill=(241, 245, 249))
        d.text((card_x1 - pw - 27, y + 22), pid_txt, fill=(71, 85, 105), font=_f(False, 17))

        # Product Name & subtitle
        d.text((tx, y + 58), it["name"], fill=(15, 23, 42), font=_f(True, 30))
        d.text((tx, y + 102), it["sub"], fill=(100, 116, 139), font=_f(False, 21))

        # Bottom row: Price pill + Commission pill
        d.rounded_rectangle([tx, y + 148, tx + 275, y + 210], radius=14, fill=(254, 242, 242), outline=(254, 202, 202), width=2)
        d.text((tx + 16, y + 154), "Giá bán dễ chốt", fill=(185, 28, 28), font=_f(False, 15))
        d.text((tx + 16, y + 174), it["price"], fill=(220, 38, 38), font=_f(True, 24))

        cx = tx + 294
        d.rounded_rectangle([cx, y + 148, cx + 270, y + 210], radius=14, fill=(236, 253, 245), outline=(167, 243, 208), width=2)
        d.text((cx + 16, y + 154), "Hoa hồng mở sẵn", fill=(4, 120, 87), font=_f(False, 15))
        d.text((cx + 16, y + 174), it["comm"], fill=(5, 150, 105), font=_f(True, 24))

        # Extra bonus chip on far right
        bx = cx + 288
        d.rounded_rectangle([bx, y + 148, card_x1 - 18, y + 210], radius=14, fill=(239, 246, 255), outline=(191, 219, 254), width=2)
        d.text((bx + 14, y + 154), "Đẩy đơn KOC", fill=(29, 78, 216), font=_f(False, 15))
        d.text((bx + 14, y + 174), "Bơm 50K Ads", fill=(37, 99, 235), font=_f(True, 23))

        y += card_h + gap

    # Bottom Call-to-Action Footer (In-App Search Instructions — Solves Trang Thu's Zalo Webview Bug!)
    fy = y + 8
    d.rounded_rectangle([40, fy, W - 40, H - 30], radius=22, fill=(15, 23, 42))
    d.text((68, fy + 24), "CÁCH GẮN GIỎ NHANH TRONG 5 GIÂY (KHÔNG CẦN CHỜ LỜI MỜI):", fill=(52, 211, 153), font=_f(True, 23))
    d.text(
        (68, fy + 66),
        "Mở App TikTok -> TikTok Shop cho nhà sáng tạo -> Sàn sản phẩm -> Tìm shop: Kim Cát Tâm Điện",
        fill=(255, 255, 255),
        font=_f(True, 20),
    )
    d.text(
        (68, fy + 106),
        "Lên clip bật Ủy quyền hàng loạt Ads & nhắn Zalo link clip -> Shop kích hoạt ngay 50K₫ Ads GMV Max kéo view!",
        fill=(203, 213, 225),
        font=_f(False, 19),
    )

    OUT_JPG.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(OUT_JPG, "JPEG", quality=93, optimize=True)
    print(f"SAVED POSTER OK -> {OUT_JPG} ({OUT_JPG.stat().st_size // 1024} KB)")
    return OUT_JPG


if __name__ == "__main__":
    build_poster()
