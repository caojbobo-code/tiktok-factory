#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WF29E — Store-A #1 Proven Half-Card Editorial Remix Studio (`half_card_remix`).

Empirically modeled pixel-for-pixel on Store A's live GMV Max TOP winners (`2026-12-24` Boss upload):
  - #1 Eyebrow Razor (`@sweetyandyou18`): $755.65 spend -> 3,343 orders / $2,613.10 GMV / ROI 3.46 / $0.23 CPA / 62.05% 2s-play
  - #4/7,320 Dishcloth (`@bimbeauty.vn`): Peak clicks at 5th second, persistent stable GMV Max runner

Core Visual & Anti-Dedup Architecture (`720x1280`, 30fps):
  1. Top 65% (`720x840`) Dynamic Pure-Real Multi-Clip Window:
     - Pulls 7-9 distinct pure-real high-motion clips (`2.5-3.6s` each -> `24-28s` total) directly from
       `products/<sku>/shot_bank/` (E-drive 12,513-clip pure-real library).
     - Strictly excludes AI prefixes (`muse_3lock_`, `dirty_4080_`, `ai_hook_`, `wf26c_`) & banned static packshots.
     - Enforces Global Cross-Lane SHA-256 `engine/clip_usage_ledger.py` reuse ceilings, cooldowns, and
       physical micro-variations on reuse (`zoom/crop/speed/RGB/-map_metadata -1`).
  2. Seamless `135px` Cosine-Alpha Feather Gradient (`y=705..840`):
     - ZERO ugly hard black dividing line; melts top footage softly into bottom editorial card palette.
  3. Bottom 35% Aesthetic Editorial Tip Card (`y=835..1280`, text locked inside `y=855..1125`, `x=42..615`):
     - 4 Commercial Themes (`sweety_teal`, `bim_coral`, `salon_cream`, `mint_clean`).
     - ZERO jumping subtitle clutter (bottom card IS the scroll-stopping 3-6s read hook!).
     - Clean TikTok UI safe margins: bottom `155px` & right `105px` stay clear of yellow cart & Like/Comment buttons.
  4. Native Vietnamese Real-Human Voiceover (`engine/vn_voice_bank.py` Gemini 3.8 + Edge fallback, `-15 LUFS`,
     ZERO synthetic white noise; optional `-24 dB` royalty-free BGM if present in `assets/bgm_clean/`).
  5. Full 07b Director Audit (`render_mode='half_card_remix'`) + 12-frame Contact Sheet + Auto-Enqueue to
     `config/gmvmax_publish_queue.json`.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ENGINE_DIR = ROOT / "engine"
WF_DIR = ROOT / "workflows"
QUEUE_FILE = ROOT / "config" / "gmvmax_publish_queue.json"
BGM_DIR = ROOT / "assets" / "bgm_clean"

sys.path.insert(0, str(ENGINE_DIR))
sys.path.insert(0, str(WF_DIR))
try:
    import silent_win  # noqa: F401
except Exception:
    pass
import clip_usage_ledger as clip_ledger  # noqa: E402
import caption_dedup_ledger as cdl  # noqa: E402
import vn_voice_bank as vvb  # noqa: E402
try:
    import rsi_telemetry as rsi  # noqa: E402
except Exception:
    rsi = None  # type: ignore

FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
VN_TZ = timezone(timedelta(hours=7))
W, H, FPS = 720, 1280, 30
TOP_H = 845
FEATHER_H = 140
AI_PREFIXES = ("muse_3lock_", "dirty_4080_", "ai_hook_", "wf26c_")

FONT_BOLD_CANDS = [
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\tahomabd.ttf",
]
FONT_REG_CANDS = [
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\tahoma.ttf",
]


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    for p in (FONT_BOLD_CANDS if bold else FONT_REG_CANDS):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Boss-Approved Production Themes (2026-12-24 Boss Lock: ONLY #1 sweety_teal & #2 bim_coral!)
# Retired #3 mint_clean & #4 salon_cream are kept in THEMES dict only for backward compatibility
# and are strictly blocked from active HALF_CARD_PACKS.
# ---------------------------------------------------------------------------
BOSS_APPROVED_THEMES = ("sweety_teal", "bim_coral")

THEMES: dict[str, dict[str, Any]] = {
    # Exact #1 3,343-order Sweety & You Cyan-Teal Quote Card
    "sweety_teal": {
        "style": "quote_bar",
        "grad_top": (32, 184, 208),
        "grad_bot": (10, 118, 146),
        "badge_bg": (255, 255, 255, 235),
        "badge_fg": (12, 118, 146),
        "bar_color": (255, 255, 255, 240),
        "hl_bg": (224, 58, 134, 240),     # Vibrant rose-magenta highlight pill (Sweety & You!)
        "hl_fg": (255, 255, 255),
        "text_fg": (255, 255, 255),
        "sub_fg": (232, 249, 255),
        "accent_ring": (255, 255, 255, 55),
    },
    # Exact #4/7,320 Bim Beauty Coral-Rose Rounded Sticky Note Card
    "bim_coral": {
        "style": "sticky_card",
        "grad_top": (246, 208, 218),
        "grad_bot": (232, 168, 186),
        "card_bg": (226, 86, 112, 246),
        "card_shadow": (148, 45, 68, 85),
        "icon_bg": (255, 245, 248, 250),
        "icon_fg": (226, 86, 112),
        "title_fg": (255, 234, 112),       # Warm golden yellow bold pain title
        "body_fg": (255, 255, 255),
        "pill_bg": (255, 255, 255, 42),
    },
    # Warm Salon Champagne-Terracotta Editorial Card (Beauty / Hair #N8 #06 #04)
    "salon_cream": {
        "style": "sticky_card",
        "grad_top": (248, 226, 206),
        "grad_bot": (214, 152, 116),
        "card_bg": (255, 250, 244, 248),
        "card_shadow": (118, 66, 40, 80),
        "icon_bg": (196, 94, 62, 255),
        "icon_fg": (255, 250, 244),
        "title_fg": (184, 66, 40),
        "body_fg": (62, 42, 32),
        "pill_bg": (196, 94, 62, 26),
    },
    # Fresh Clean Aqua-Mint Tip Card (Bathroom / Kitchen #01B #14 #07)
    "mint_clean": {
        "style": "sticky_card",
        "grad_top": (208, 242, 234),
        "grad_bot": (44, 154, 140),
        "card_bg": (18, 110, 102, 246),
        "card_shadow": (8, 58, 54, 90),
        "icon_bg": (255, 255, 255, 248),
        "icon_fg": (18, 110, 102),
        "title_fg": (255, 238, 118),
        "body_fg": (244, 255, 253),
        "pill_bg": (255, 255, 255, 36),
    },
}


# ---------------------------------------------------------------------------
# Multi-SKU Store-A Editorial Cards + 4-Beat Conversational Scripts
# Strictly aligned to live Kim Cát Tâm Điện prices (ZERO 2-Lớp on dishcloth!)
# ---------------------------------------------------------------------------
HALF_CARD_PACKS: dict[str, list[dict[str, Any]]] = {
    "eyebrow_razor_fulltest": [
        {
            "id": "HC_R01_TOP2_PUBERTY",
            "theme": "sweety_teal",
            "badge": "TIP LÀM ĐẸP",
            "headline": "TOP 2 VIỆC NÊN LÀM ĐỂ MẶT SÁNG BẬT TÔNG:",
            "highlight_words": ["TOP 2", "MẶT SÁNG BẬT TÔNG"],
            "sublines": [
                "TOP 1 CẠO GỌN LÔNG MÀY · TOP 2 CẠO SẠCH LÔNG TƠ",
                "Dao 2 đầu có lưới bảo vệ — 1 cây 17K · 2 cây chỉ 32K!",
            ],
            "persona_id": "vn_genz_beauty",
            "beats": [
                "Top hai việc nên làm để gương mặt sáng bật tông mỗi ngày: top một tỉa gọn lông mày, top hai cạo sạch lông tơ ria mép nha mấy bà!",
                "Vợ nào mới tập tành cạo tỉa mà sợ hậu đậu rạch vào da hay xịt siro thì yên tâm đổi sang em dao tỉa lông mày hai đầu này liền.",
                "Em này có một đầu dài định hình dáng mày và một đầu nhỏ tỉa chi tiết, lưỡi có lưới bảo vệ siêu mịn nên đi lông ngọt sớt êm ru không hề rát da.",
                "Chỉ mười bảy cành một cây, chốt luôn combo hai cây ba mươi hai cành để sẵn bàn trang điểm và túi xách, bấm giỏ hàng săn liền kẻo về giá gốc nha mấy bà!",
            ],
            "caption_vi": "Tip làm đẹp nhanh: tỉa gọn lông mày & lông tơ êm ru 0 rát da chỉ 17K/cây #daotialongmay #tiplamdep #lamdep",
            "caption_zh": "快速变美清单：双头安全护网修眉刀轻松修眉剃绒毛零划伤只要17K",
        },
        {
            "id": "HC_R02_NO_SCRATCH_CARD",
            "theme": "bim_coral",
            "badge": "MẸO MAKEUP",
            "headline": "ĐỪNG DÙNG DAO THƯỜNG DỄ XƯỚC DA MẶT!",
            "highlight_words": [],
            "sublines": [
                "• Dao 2 đầu có lưới bảo vệ siêu mịn, tay rung cỡ nào cũng êm ru",
                "• Tỉa gọn chân mày + cạo sạch lông tơ giúp đánh nền mịn mướt",
                "• Chỉ 17K/cây — Combo 2 cây 32K kèm đủ 2 nắp đậy siêu vệ sinh!",
            ],
            "persona_id": "vn_saigon_bestie",
            "beats": [
                "Mấy bà đừng dùng dao cạo cũ cùn không lưới bảo vệ nữa nha, vừa dễ rạch xước da vừa làm rát đỏ vùng mày khó chịu lắm!",
                "Chuyển sang em dao tỉa hai đầu có màn lưới bảo vệ này nè, cạo chân mày, ria mép hay lông tơ má đều trơn mượt êm ái.",
                "Đầu lớn gom sạch lông tơ giúp đánh cushion tiệp da không mốc, đầu nhỏ tỉa từng sợi thừa sắc nét trong đúng một phút.",
                "Giá học sinh sinh viên chỉ mười bảy cành một cây, combo hai cây chỉ ba mươi hai cành freeship. Bấm giỏ hàng chốt ngay kẻo hết deal uổng lắm nha!",
            ],
            "caption_vi": "Đổi ngay dao tỉa mày 2 đầu lưới an toàn — 1 phút gọn mày sáng mặt chỉ 17K #daotialongmay #makeup #sandeal",
            "caption_zh": "快换双头微距护网修眉刀：1分钟利落眉形不伤皮肤仅17K",
        },
    ],
    "dishcloth_zero_vn": [
        {
            "id": "HC_D01_RED_NET_BACTERIA",
            "theme": "bim_coral",
            "badge": "MẸO BẾP SẠCH",
            "headline": "ĐỪNG ĐỂ BÚI RỬA BÁT THÀNH Ổ VI KHUẨN",
            "highlight_words": [],
            "sublines": [
                "• Bỏ ngay miếng lưới đỏ & mút cũ bám cơm canh ẩm mốc hôi nhớt",
                "• Khăn lưới bạc 1 lớp dệt mịn xả nước trôi sạch dầu, nhanh khô 0 mùi",
                "• Set 10 miếng 19K · 20 miếng 34K · 50 miếng chỉ 65K siêu hời!",
            ],
            "persona_id": "vn_saigon_mom",
            "beats": [
                "Các vợ ơi, cứ bỏ ngay cái lưới đỏ với miếng mút cũ bám đầy cặn thức ăn nhớt hôi trong bếp đi nha, để lâu vi khuẩn nấm mốc sinh sôi nguy hiểm lắm!",
                "Các vợ chuyển sang dùng khăn lưới bạc một lớp dệt mịn viền khóa cạnh này nè, một set mười miếng mà có mỗi mười chín ca thôi.",
                "Bề mặt lưới ánh bạc cọ tới đâu sạch bóng xoong nồi cháy khét tới đó mà không xước chảo chống dính, rửa xong xả nước một phát trôi tuột dầu mỡ phơi siêu nhanh khô.",
                "Mười miếng mười chín ca, hai mươi miếng ba mươi tư ca, năm mươi miếng chỉ sáu mươi lăm ca thôi. Vợ nào cần săn luôn ở giỏ hàng nha, kẻo lát về giá lại uổng đó!",
            ],
            "caption_vi": "Đã rửa sạch nhanh khô mà còn rẻ nữa, bỏ lưới đỏ đổi khăn lưới bạc liền đi mấy bà ơi #khanruachen #miengruabat #meobep",
            "caption_zh": "扔掉发臭红网兜！1层密织银丝洗碗布不挂油不伤锅10片19K/20片34K",
        },
        {
            "id": "HC_D02_TEAL_TOP_KITCHEN",
            "theme": "sweety_teal",
            "badge": "GÓC BẾP XỊN",
            "headline": "TOP 1 MÓN ĐỒ BẾP NHÀ NÀO CŨNG NÊN ĐỔI NGAY:",
            "highlight_words": ["TOP 1", "ĐỔI NGAY"],
            "sublines": [
                "KHĂN LƯỚI BẠC 1 LỚP KHÔNG DÍNH DẦU · KHÔNG XƯỚC CHẢO",
                "10 miếng 19K · 20 miếng 34K · 50 miếng 65K (Nên mua!)",
            ],
            "persona_id": "vn_hanoi_reviewer",
            "beats": [
                "Top một món đồ bếp nhà nào cũng nên đổi ngay hôm nay: khăn lưới bạc một lớp dệt mịn thay thế hoàn toàn búi sắt rỉ sét và mút rửa bát hôi nhớt!",
                "Chỉ cần nhỏ chút nước rửa chén là bọt lên dày mịn, chà sạch dầu mỡ bám dính trên bát đĩa và đáy nồi mà vẫn êm ru không làm trầy chảo chống dính.",
                "Cấu trúc sợi lưới một lớp thoáng khí nên không giữ cặn thức ăn, vắt nhẹ treo lên khô cực nhanh, tạm biệt mùi ẩm mốc khó chịu.",
                "Chốt combo hai mươi miếng ba mươi tư ca hoặc năm mươi miếng sáu mươi lăm ca dùng cả năm cho tiết kiệm, bấm giỏ hàng đặt liền nha các chị!",
            ],
            "caption_vi": "Top 1 đồ bếp đáng mua nhất: khăn lưới bạc 1 lớp xả nước sạch bong chỉ 19K/10 miếng #khanluoibac #donbep #giadung",
            "caption_zh": "厨房最值得换的Top1好物：1层密织银丝洗碗布速干无异味10片仅19K",
        },
    ],
    "bathroom_magic_eraser_vn": [
        {
            "id": "HC_M01_GLASS_SCALE_CORAL",
            "theme": "bim_coral",
            "badge": "MẸO NHÀ TẮM",
            "headline": "VÁCH KÍNH & VÒI SEN MỜ ĐỤC CẶN CANXI?",
            "highlight_words": [],
            "sublines": [
                "• Không cần hóa chất mùi hắc — chỉ nhúng nước lạnh chà 3 giây!",
                "• 2 mặt nhám mịn + lõi xốp xanh chà sạch ố vôi không xước kính",
                "• Chỉ 17.9K/miếng · Combo 2 miếng 37K · Bộ 3 miếng chỉ 49K!",
            ],
            "persona_id": "vn_saigon_mom",
            "beats": [
                "Mấy bà ơi, vách kính nhà tắm với vòi sen inox bám cặn canxi trắng đục lau mãi không ra thì đừng tốn tiền mua hóa chất mùi hắc nữa nha!",
                "Cầm ngay miếng mút đánh bóng hai mặt nhám lõi xốp xanh này nhúng nước lạnh rồi chà trực tiếp lên vết ố vôi cứng đầu.",
                "Đi tới đâu lớp cặn trắng bong sạch tới đó, gương kính và vòi inox sáng bóng soi gương luôn mà hoàn toàn không cần đeo găng tay hay sợ ăn mòn da.",
                "Đang sale năm mươi phần trăm chỉ mười bảy nghìn chín một miếng, chốt luôn bộ ba miếng bốn mươi chín ca dùng cả năm. Bấm giỏ hàng săn liền kẻo hết deal nha mấy bà!",
            ],
            "caption_vi": "Tẩy sạch cặn canxi kính nhà tắm & vòi sen chỉ bằng nước lạnh — 17.9K/miếng #taycancanxi #donnhatam #mutnham",
            "caption_zh": "浴室玻璃花洒白水垢救星：双面魔力擦沾冷水3秒擦亮1块仅17.9K/3块49K",
        },
        {
            "id": "HC_M02_HOTEL_SHINE_TEAL",
            "theme": "sweety_teal",
            "badge": "DỌN NHÀ NHÀN",
            "headline": "BÍ KÍP KÍNH NHÀ TẮM SÁNG NHƯ KHÁCH SẠN 5 SAO:",
            "highlight_words": ["SÁNG NHƯ KHÁCH SẠN"],
            "sublines": [
                "CHÀ NHẸ VỚI NƯỚC LẠNH BAY SẠCH Ố CANXI TRONG 5 GIÂY",
                "1 miếng 17.9K · 2 miếng 37K · Bộ 3 miếng 49K (Freeship!)",
            ],
            "persona_id": "vn_saigon_bestie",
            "beats": [
                "Bí kíp giúp vách kính nhà tắm và vòi sen inox sáng trong như khách sạn năm sao chỉ với đúng mười bảy nghìn chín nha các vợ ơi!",
                "Không phải loại mút trắng dễ bở rã đâu, em này có hai mặt nhám mịn ép lõi xốp xanh đàn hồi cầm siêu chắc tay.",
                "Nhúng nước chà nhẹ vài đường trên kính mờ, gương lavabo và vòi nước là sạch tinh tươm không trầy xước không hóa chất độc hại.",
                "Mua luôn bộ ba miếng chỉ bốn mươi chín cành tính ra hơn mười sáu cành một miếng, tranh thủ bấm giỏ hàng trước Tết kẻo về giá gốc uổng lắm nha!",
            ],
            "caption_vi": "Dọn nhà tắm trước Tết siêu nhàn với mút nhám 2 mặt tẩy cặn canxi chỉ 17.9K #donnhacua #tayokinhtam #giadungthongminh",
            "caption_zh": "年前大扫除神器：双面青绿芯水垢擦冷水速净玻璃水龙头3块49K",
        },
    ],
    "volume_magic_comb_vn": [
        {
            "id": "HC_C01_FLAT_HAIR_CORAL",
            "theme": "bim_coral",
            "badge": "CỨU TÓC XẸP",
            "headline": "TÓC MỎNG HAY BẾT XẸP SÁT ĐỈNH ĐẦU?",
            "highlight_words": [],
            "sublines": [
                "• Đổi sang lược tạo phồng 2 tầng răng xám khói — sấy 30s phồng như salon",
                "• Đầu răng tròn gỡ rối êm ru, massage da đầu không giật rụng tóc",
                "• Chỉ 44K/cây có hộp riêng · Combo 2 cây chỉ 70K (35K/cây)!",
            ],
            "persona_id": "vn_genz_beauty",
            "beats": [
                "Mấy bà tóc mỏng dễ bết xẹp sát da đầu nhìn mặt bị to và thiếu sức sống thì đổi ngay sang cây lược tạo phồng hai tầng răng này đi nha!",
                "Thiết kế răng cao thấp xen kẽ luồn sâu nâng chân tóc mái và đỉnh đầu, kết hợp sấy ấm ba mươi giây là phồng bồng bềnh tự nhiên như vừa làm ở salon.",
                "Thân lược xám khói lưng cong ôm đầu, đầu răng bo tròn gỡ rối mượt cả tóc khô lẫn tóc ướt không hề giật đau hay gãy rụng.",
                "Mỗi cây có hộp riêng sang xỉu chỉ bốn mươi tư ca, chốt combo hai cây bảy mươi ca một cây để nhà một cây bỏ túi xách. Bấm giỏ hàng săn liền nha mấy bà!",
            ],
            "caption_vi": "Cứu tinh cho mấy bà tóc mỏng xẹp đỉnh đầu: lược 2 tầng tạo phồng có hộp riêng chỉ 44K #luoctaophong #tocdep #lamdep",
            "caption_zh": "细软塌油头救星：透灰双层齿高颅顶魔力梳30秒吹出沙龙蓬松感1把44K/2把70K",
        },
        {
            "id": "HC_C02_TOP2_HAIR_TEAL",
            "theme": "sweety_teal",
            "badge": "TIP TÓC ĐẸP",
            "headline": "TOP 1 MẸO NÂNG CHÂN TÓC PHỒNG TỰ NHIÊN TẠI NHÀ:",
            "highlight_words": ["TOP 1", "PHỒNG TỰ NHIÊN"],
            "sublines": [
                "LƯỢC 2 TẦNG RĂNG XÁM KHÓI · GỠ RỐI ÊM · KHÔNG GÃY RỤNG",
                "1 cây 44K · Combo 2 cây 70K · Bộ 3 cây 105K (Mỗi cây 1 hộp)",
            ],
            "persona_id": "vn_saigon_bestie",
            "beats": [
                "Top một mẹo nâng chân tóc phồng tự nhiên giúp khuôn mặt thon gọn hẳn mà không cần kẹp nhiệt làm khô xơ tóc nha mấy chị!",
                "Bí kíp nằm ở cây lược xám khói hai tầng răng này nè, chải từ gốc đến ngọn mượt ru không kéo rụng một sợi nào.",
                "Muốn phồng mái hay đỉnh đầu chỉ cần luồn nhẹ chân tóc rồi sấy vài giây là giữ nếp bồng bềnh cả ngày đi làm đi chơi.",
                "Giá đang sale năm mươi phần trăm chỉ bốn mươi tư ca một cây có hộp riêng, combo hai cây bảy mươi ca quá hời. Nhấn giỏ hàng chốt ngay nha!",
            ],
            "caption_vi": "Sấy 30 giây phồng đỉnh đầu gọn mặt liền nhờ lược tạo phồng 2 tầng răng chỉ 44K #luocgoroi #tocphong #sandeal",
            "caption_zh": "30秒显脸小蓬松秘诀：透灰双层魔力梳防断发带独立盒仅44K",
        },
    ],
    "nano_hair_remover_vn": [
        {
            "id": "HC_N01_PAINLESS_CORAL",
            "theme": "bim_coral",
            "badge": "TẨY LÔNG 0 ĐAU",
            "headline": "BỎ DAO CẠO GÂY RÁT NGỨA & LÔNG CỨNG ĐEN!",
            "highlight_words": [],
            "sublines": [
                "• Đá tẩy lông thủy tinh Nano xoay tròn nhẹ 15 giây sạch mịn không đau",
                "• Vừa lấy sạch lông tay chân vừa tẩy tế bào chết giúp da sáng mịn",
                "• Sale 50% chỉ 64K/cái · Combo 2 cái 107K — Rửa nước dùng cả năm!",
            ],
            "persona_id": "vn_genz_beauty",
            "beats": [
                "Mấy bà sợ đau khi wax lông hay cạo dao thường mọc lại cứng đen ngứa rát thì đổi sang em đá tẩy lông thủy tinh nano trắng sứ này liền đi!",
                "Chỉ cần xoay tròn nhẹ nhàng trên da tay chân vài giây là lớp lông mịn lẫn tế bào chết cuộn sạch ra mà không hề đau rát hay kích ứng.",
                "Dùng xong rửa sạch dưới vòi nước năm giây là tái sử dụng bền bỉ nhiều tháng, không cần sạc điện hay tốn tiền mua kem tẩy mỗi tháng.",
                "Đang sale năm mươi phần trăm chỉ sáu mươi tư ca một cái, chốt combo hai cái một trăm lẻ bảy ca quá hời. Bấm giỏ hàng săn liền kẻo hết ưu đãi nha mấy bà!",
            ],
            "caption_vi": "Bỏ dao cạo & sáp wax đau rát: đá tẩy lông nano thủy tinh xoay nhẹ mịn da chỉ 64K #dataylongnano #taylongkhongdau #lamdep",
            "caption_zh": "告别刮毛刀和蜜蜡痛：纳米玻璃脱毛器打圈15秒无痛净毛1个64K/2个107K",
        },
        {
            "id": "HC_N02_TOP_BODY_TEAL",
            "theme": "sweety_teal",
            "badge": "TIP DA MỊN",
            "headline": "TOP 1 BÍ KÍP DA TAY CHÂN LÁNG MỊN TỰ TIN MẶC VÁY:",
            "highlight_words": ["TOP 1", "LÁNG MỊN"],
            "sublines": [
                "ĐÁ THỦY TINH NANO KHÔNG ĐAU · KHÔNG ĐIỆN · TÁI SỬ DỤNG",
                "Sale 50%: 1 cái 64K · Combo 2 cái chỉ 107K (Freeship!)",
            ],
            "persona_id": "vn_saigon_bestie",
            "beats": [
                "Top một bí kíp giúp da tay chân láng mịn sáng bật tông để tự tin mặc váy ngắn mỗi ngày mà không tốn tiền đi spa nè mấy bà!",
                "Cầm gọn em đá thủy tinh nano này xoay nhẹ một chiều trên da, lông tay chân đi sạch nhẹ tênh mà không hề đỏ rát.",
                "Thoa thêm chút kem dưỡng ẩm sau khi dùng là da mềm mướt cực thích, rửa nước sạch phơi khô dùng lại quanh năm siêu tiết kiệm.",
                "Một cái chỉ sáu mươi tư ca, rủ bạn thân chốt combo hai cái một trăm lẻ bảy ca siêu hời. Bấm giỏ hàng góc trái mua ngay nha!",
            ],
            "caption_vi": "Da tay chân mịn mướt tự tin mặc váy chỉ với 64K — đá tẩy lông nano tái sử dụng #taylongtaychan #chamsocda #tiktokshop",
            "caption_zh": "自信穿短裙的丝滑秘诀：纳米玻璃物理脱毛器可水洗复用仅64K",
        },
    ],
    "oval_face_sponge_vn": [
        {
            "id": "HC_S01_TOWEL_BACTERIA",
            "theme": "bim_coral",
            "badge": "SKINCARE SẠCH",
            "headline": "ĐỪNG DÙNG KHĂN MẶT ẨM MỐC GÂY MỤN ẨN!",
            "highlight_words": [],
            "sublines": [
                "• Bọt biển rửa mặt oval có quai xỏ ngón tạo bọt dày mịn như mây",
                "• Sạch sâu kem chống nắng cánh mũi, vắt nhanh khô 0 mùi hôi",
                "• 1 miếng 17K · 2 miếng 29K · Combo 3 màu chỉ 39K (13K/miếng)!",
            ],
            "persona_id": "vn_genz_beauty",
            "beats": [
                "Mấy bà cứ nổi mụn ẩn quanh mũi với cằm thì bỏ ngay khăn mặt ẩm mốc trong nhà tắm đi nha, toàn vi khuẩn bám trên đó không đó!",
                "Đổi sang miếng bọt biển rửa mặt oval có quai xỏ ngón này nè, nhúng nước mềm êm như bông, bóp ba giây là ra lớp bọt dày mịn tiết kiệm hẳn sữa rửa mặt.",
                "Quai cầm chắc tay không trơn tuột, làm sạch sâu kem chống nắng lẫn mặt nạ đất sét cực êm mà vắt nhẹ treo lên khô siêu nhanh.",
                "Một miếng chỉ mười bảy ca, chốt luôn combo ba màu chỉ ba mươi chín ca thay mới quanh quý. Bấm giỏ hàng săn liền nha mấy bà!",
            ],
            "caption_vi": "Bỏ khăn mặt ẩm mốc đổi ngay bọt biển rửa mặt có quai siêu mềm chỉ 17K · 3 miếng 39K #botbienruamat #skincare #trimunan",
            "caption_zh": "扔掉发霉旧毛巾！带手带蜂窝洗脸扑深层起泡速干1片17K/3片39K",
        },
        {
            "id": "HC_S02_TOP_FOAM_TEAL",
            "theme": "sweety_teal",
            "badge": "TIP RỬA MẶT",
            "headline": "TOP 1 MẸO RỬA MẶT SẠCH SÂU GIẢM MỤN ẨN TẠI NHÀ:",
            "highlight_words": ["TOP 1", "GIẢM MỤN ẨN"],
            "sublines": [
                "BỌT BIỂN OVAL CÓ QUAI XỎ NGÓN · BỌT DÀY MỊN · SIÊU NHANH KHÔ",
                "1 miếng 17K · 2 miếng 29K · Combo 3 màu chỉ 39K (Nên mua!)",
            ],
            "persona_id": "vn_saigon_bestie",
            "beats": [
                "Top một mẹo rửa mặt sạch sâu giúp da thoáng mịn giảm hẳn mụn ẩn vùng mũi và cằm mà không cần mua máy rửa mặt tiền triệu nha mấy bà!",
                "Chỉ cần một miếng bọt biển oval có quai xỏ ngón này nè, chấm xíu sữa rửa mặt bóp nhẹ ba giây là tạo lớp bọt bông dày mịn cực êm da.",
                "Đi sạch kem chống nắng lẫn bã nhờn ở cánh mũi mà không gây rát đỏ, dùng xong vắt ráo treo lên là khô cong không tích tụ vi khuẩn như khăn mặt.",
                "Chỉ mười bảy ca một miếng, chốt luôn combo ba màu ba mươi chín ca thay mới định kỳ cho sạch da. Bấm giỏ hàng săn liền nha mấy bà!",
            ],
            "caption_vi": "Top 1 mẹo rửa mặt sạch sâu 0 rát da chỉ 17K — bọt biển oval có quai #botbienruamat #tiplamdep #skincare",
            "caption_zh": "在家深层洁面减闭口Top1秘诀：带手带蜂窝洗脸扑仅17K/3片39K",
        },
    ],
}


def _probe_dur(path: Path) -> float:
    r = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr or "")
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        bb = draw.textbbox((0, 0), cand, font=font)
        if (bb[2] - bb[0]) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def render_bottom_editorial_overlay(pack: dict[str, Any], out_png: Path) -> None:
    """Render full 720x1280 RGBA overlay:
    - y = 0..705: 100% transparent (shows top 65% pure-real multi-clip demo window!)
    - y = 705..845: 140px ultra-smooth cosine alpha feather blend (ZERO hard black line!)
    - y = 845..1280: Rich editorial gradient card; text locked in y=855..1125, x=42..615
      so bottom 155px & right 105px NEVER collide with TikTok yellow cart / Like / Comment buttons!
    """
    theme_key = pack.get("theme", "sweety_teal")
    if theme_key not in BOSS_APPROVED_THEMES:
        theme_key = "sweety_teal"
    th = THEMES[theme_key]
    arr = np.zeros((H, W, 4), dtype=np.uint8)

    y_start = TOP_H - FEATHER_H  # 705
    r0, g0, b0 = th["grad_top"]
    r1, g1, b1 = th["grad_bot"]

    for y in range(y_start, H):
        t_color = max(0.0, min(1.0, (y - y_start) / float(H - y_start)))
        r = int(round(r0 + (r1 - r0) * t_color))
        g = int(round(g0 + (g1 - g0) * t_color))
        b = int(round(b0 + (b1 - b0) * t_color))
        if y < TOP_H:
            # Smooth cosine ease-in feather ramp (0 -> 255 over 140px)
            u = (y - y_start) / float(FEATHER_H)
            a = int(round(255.0 * (0.5 - 0.5 * math.cos(math.pi * u))))
        else:
            a = 255
        arr[y, :, 0] = r
        arr[y, :, 1] = g
        arr[y, :, 2] = b
        arr[y, :, 3] = a

    canvas = Image.fromarray(arr, mode="RGBA")
    draw = ImageDraw.Draw(canvas, "RGBA")

    # Proper RGBA alpha-composited subtle bokeh glow (NEVER draw low-alpha directly onto RGBA or it erases alpha to black!)
    bokeh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bokeh, "RGBA")
    for cx, cy, rad in ((640, 960, 115), (90, 1190, 130), (540, 1215, 90)):
        bd.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(255, 255, 255, 24))
    canvas = Image.alpha_composite(canvas, bokeh)
    draw = ImageDraw.Draw(canvas, "RGBA")

    if th["style"] == "quote_bar":
        # STYLE A: Exact Sweety & You 3,343-order Cyan-Teal Quote Card!
        # Top-left clean brand/topic badge floating right on the feather zone
        bx0, by0 = 42, 768
        f_badge = _font(22, bold=True)
        bb = draw.textbbox((0, 0), pack["badge"], font=f_badge)
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        draw.rounded_rectangle([bx0, by0, bx0 + bw + 34, by0 + bh + 18], radius=22, fill=th["badge_bg"])
        draw.text((bx0 + 17, by0 + 9 - bb[1]), pack["badge"], font=f_badge, fill=th["badge_fg"])

        # Vertical crisp white quote bar (left anchor)
        text_x = 64
        max_w = 535  # leaves 121px right safe margin for TikTok Like/Comment buttons!
        y_cur = 834

        # Draw bold ALL-CAPS headline with glowing rose-pink highlight pills for key phrases!
        f_head = _font(31, bold=True)
        hl_words = [w.upper() for w in (pack.get("highlight_words") or [])]
        head_lines = _wrap_text(draw, pack["headline"].upper(), f_head, max_w)
        txt_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        tdraw = ImageDraw.Draw(txt_layer, "RGBA")
        y_bar_top = y_cur
        for ln in head_lines[:3]:
            x_cur = text_x
            rem = ln
            segments: list[tuple[str, bool]] = []
            while rem:
                best_pos = len(rem)
                best_tok = ""
                for tok in hl_words:
                    idx = rem.find(tok)
                    if idx != -1 and idx < best_pos:
                        best_pos = idx
                        best_tok = tok
                if best_tok:
                    if best_pos > 0:
                        segments.append((rem[:best_pos], False))
                    segments.append((best_tok, True))
                    rem = rem[best_pos + len(best_tok):]
                else:
                    segments.append((rem, False))
                    break
            lbb = tdraw.textbbox((0, 0), ln, font=f_head)
            lh = lbb[3] - lbb[1]
            for seg_txt, is_hl in segments:
                sbb = tdraw.textbbox((0, 0), seg_txt, font=f_head)
                sw = sbb[2] - sbb[0]
                if is_hl:
                    tdraw.rounded_rectangle([x_cur - 5, y_cur - 3, x_cur + sw + 7, y_cur + lh + 7], radius=8, fill=th["hl_bg"])
                    tdraw.text((x_cur, y_cur - sbb[1]), seg_txt, font=f_head, fill=th["hl_fg"])
                else:
                    tdraw.text((x_cur + 2, y_cur + 2 - sbb[1]), seg_txt, font=f_head, fill=(0, 45, 60, 140))
                    tdraw.text((x_cur, y_cur - sbb[1]), seg_txt, font=f_head, fill=th["text_fg"])
                x_cur += sw + 2
            y_cur += lh + 14

        # Draw 2 crisp sublines underneath (guaranteed zero right overflow)
        y_cur += 6
        f_sub1 = _font(23, bold=True)
        f_sub2 = _font(20, bold=False)
        for si, sln in enumerate(pack.get("sublines", [])[:2]):
            ft = f_sub1 if si == 0 else f_sub2
            for wln in _wrap_text(tdraw, sln, ft, max_w)[:2]:
                sbb = tdraw.textbbox((0, 0), wln, font=ft)
                tdraw.text((text_x + 1, y_cur + 1 - sbb[1]), wln, font=ft, fill=(0, 38, 52, 130))
                tdraw.text((text_x, y_cur - sbb[1]), wln, font=ft, fill=th["sub_fg"])
                y_cur += (sbb[3] - sbb[1]) + 10

        y_bar_bot = min(1135, y_cur - 4)
        tdraw.rounded_rectangle([42, y_bar_top, 50, y_bar_bot], radius=4, fill=th["bar_color"])
        canvas = Image.alpha_composite(canvas, txt_layer)

    else:
        # STYLE B / C / D: Exact Bim Beauty Soft-Shadow Rounded Editorial Tip Card!
        cx0, cy0, cx1, cy1 = 38, 822, 616, 1142  # Strictly clears right 104px & bottom 138px!
        # Soft drop shadow layer
        sh_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sh_d = ImageDraw.Draw(sh_layer, "RGBA")
        sh_d.rounded_rectangle([cx0 + 4, cy0 + 10, cx1 + 4, cy1 + 10], radius=28, fill=th["card_shadow"])
        sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(radius=12))
        canvas = Image.alpha_composite(canvas, sh_layer)

        # Outer light border halo (composited properly!)
        halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(halo, "RGBA").rounded_rectangle([cx0 - 6, cy0 - 6, cx1 + 6, cy1 + 6], radius=32, fill=(255, 255, 255, 90))
        canvas = Image.alpha_composite(canvas, halo)

        # Main rounded note card + badges + text on dedicated RGBA layer -> alpha_composite (ZERO alpha erasure!)
        card_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cdraw = ImageDraw.Draw(card_layer, "RGBA")
        cdraw.rounded_rectangle([cx0, cy0, cx1, cy1], radius=28, fill=th["card_bg"])

        # Top-left floating circular heart emblem + top-right floating category badge (CLEAR of headline!)
        cdraw.ellipse([cx0 - 10, cy0 - 26, cx0 + 48, cy0 + 32], fill=th["icon_bg"])
        hx, hy = cx0 + 19, cy0 + 5
        cdraw.polygon([(hx, hy + 13), (hx - 13, hy - 1), (hx - 7, hy - 10), (hx, hy - 4), (hx + 7, hy - 10), (hx + 13, hy - 1)], fill=th["icon_fg"])

        f_tag = _font(19, bold=True)
        tbb = cdraw.textbbox((0, 0), pack["badge"], font=f_tag)
        tw, th_b = tbb[2] - tbb[0], tbb[3] - tbb[1]
        cdraw.rounded_rectangle([cx1 - tw - 40, cy0 - 16, cx1 - 14, cy0 + th_b + 10], radius=16, fill=th["icon_bg"])
        cdraw.text((cx1 - tw - 27, cy0 - 3 - tbb[1]), pack["badge"], font=f_tag, fill=th["icon_fg"])

        # Bold high-contrast pain/tip headline (plenty of breathing room below floating badges!)
        pad_x = cx0 + 28
        max_w = (cx1 - cx0) - 56
        y_cur = cy0 + 44
        f_title = _font(28, bold=True)
        for hln in _wrap_text(cdraw, pack["headline"].upper(), f_title, max_w)[:2]:
            hbb = cdraw.textbbox((0, 0), hln, font=f_title)
            cdraw.text((pad_x, y_cur - hbb[1]), hln, font=f_title, fill=th["title_fg"])
            y_cur += (hbb[3] - hbb[1]) + 10

        canvas = Image.alpha_composite(canvas, card_layer)

        # Subtle divider line (properly alpha-composited)
        y_cur += 4
        div_l = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(div_l, "RGBA").rectangle([pad_x, y_cur, cx1 - 28, y_cur + 2], fill=(255, 255, 255, 95))
        canvas = Image.alpha_composite(canvas, div_l)
        y_cur += 14

        # 3 crisp selling/proof bullet lines (alpha-composited!)
        body_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        bdraw = ImageDraw.Draw(body_layer, "RGBA")
        f_body = _font(21, bold=False)
        for bln in pack.get("sublines", [])[:3]:
            for wln in _wrap_text(bdraw, bln, f_body, max_w)[:2]:
                if y_cur > cy1 - 26:
                    break
                bbb = bdraw.textbbox((0, 0), wln, font=f_body)
                bdraw.text((pad_x, y_cur - bbb[1]), wln, font=f_body, fill=th["body_fg"])
                y_cur += (bbb[3] - bbb[1]) + 9
        canvas = Image.alpha_composite(canvas, body_layer)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG")


def collect_pure_real_clips(sku_dir: Path, sku_name: str, count: int = 8, seed: int = 0) -> list[dict[str, Any]]:
    """Select 7-9 diverse pure-real clips from E-drive shot_bank respecting Global SHA-256 clip_usage_ledger.
    Shuffles paths first and stops hashing once enough diverse eligible clips are gathered (<0.5s even on 2,700+ clips!)."""
    shot_bank = sku_dir / "shot_bank"
    ledger = clip_ledger.load_ledger()
    rng = random.Random(20261224 + seed * 131 + len(sku_name) * 17)
    slot_order = ["01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot"]
    raw_paths: list[tuple[str, Path]] = []
    for slot in slot_order:
        sdir = shot_bank / slot
        if not sdir.exists():
            continue
        for mp4 in sdir.glob("*.mp4"):
            nm = mp4.name.lower()
            if nm.startswith(AI_PREFIXES) or clip_ledger.is_banned_static_clip(mp4):
                continue
            if any(bad in nm for bad in ("tt_leydigalvezz_", "tt_embethangtu15_7674232598733917460_ai_01_pain")):
                continue
            raw_paths.append((slot, mp4))
    rng.shuffle(raw_paths)

    picked: list[dict[str, Any]] = []
    fallback: list[dict[str, Any]] = []
    used_groups: set[str] = set()
    used_shas: set[str] = set()

    for slot, mp4 in raw_paths:
        if len(picked) >= count:
            break
        elig, _why, info = clip_ledger.check_clip_eligibility(sku_name, mp4, slot, ledger_data=ledger)
        if not elig:
            continue
        sha = str(info.get("sha256") or "")
        if not sha or sha in used_shas:
            continue
        dur = _probe_dur(mp4)
        if dur < 2.2:
            continue
        rec = {
            "path": mp4,
            "slot": slot,
            "name": mp4.name,
            "sha": sha,
            "total_uses": int(info.get("total_uses") or 0),
            "src_group": "_".join(mp4.stem.split("_")[:3]),
            "dur": dur,
        }
        used_shas.add(sha)
        if rec["src_group"] not in used_groups:
            picked.append(rec)
            used_groups.add(rec["src_group"])
        elif len(fallback) < count:
            fallback.append(rec)

    for rec in fallback:
        if len(picked) >= count:
            break
        picked.append(rec)

    if len(picked) < 4:
        raise RuntimeError(f"Insufficient eligible pure-real clips for {sku_name}: found {len(picked)}")
    return picked


def _load_auditor():
    spec = importlib.util.spec_from_file_location("auditor_07b", ENGINE_DIR / "07b_funnel_director_auditor.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _build_12f_storyboard(mp4: Path, out_jpg: Path) -> None:
    dur = max(4.0, _probe_dur(mp4))
    times = [round(max(0.12, min(dur - 0.18, dur * i / 11.0)), 2) for i in range(12)]
    tw, th = 270, 480
    sheet = Image.new("RGB", (tw * 4, th * 3), (16, 18, 22))
    draw = ImageDraw.Draw(sheet)
    ft = _font(22, bold=True)
    tmp_dir = out_jpg.parent / f"_sb_{out_jpg.stem}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        for i, ts in enumerate(times):
            fp = tmp_dir / f"f{i+1:02d}.jpg"
            subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{ts:.2f}", "-i", str(mp4), "-frames:v", "1", "-q:v", "3", str(fp)], check=False)
            if fp.exists():
                im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
                r_i, c_i = divmod(i, 4)
                sheet.paste(im, (c_i * tw, r_i * th))
                draw.rectangle([c_i * tw, r_i * th, c_i * tw + 115, r_i * th + 32], fill=(0, 0, 0))
                draw.text((c_i * tw + 8, r_i * th + 4), f"#{i+1} {ts:.1f}s", fill=(255, 232, 90), font=ft)
        out_jpg.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(out_jpg, quality=88)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def render_one_half_card_video(
    sku_name: str,
    pack: dict[str, Any],
    seed: int = 0,
    enqueue: bool = False,
) -> dict[str, Any]:
    sku_dir = ROOT / "products" / sku_name
    out_dir = sku_dir / "half_card_v1"
    sb_dir = out_dir / "storyboards"
    tmp_dir = out_dir / f"_work_{pack['id'].lower()}_{int(time.time())}"
    out_dir.mkdir(parents=True, exist_ok=True)
    sb_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    t_start = time.time()

    try:
        # 1) Synthesize clean native Vietnamese 4-beat voiceover (Gemini 3.8 -> Edge fallback, 0 white noise!)
        beat_wavs: list[Path] = []
        beat_durs: list[float] = []
        voice_meta: dict[str, Any] = {}
        for bi, b_txt in enumerate(pack["beats"]):
            bw = tmp_dir / f"beat_{bi+1}.wav"
            d_s, vm = vvb.synth_vn_ugc_beat(
                b_txt,
                bw,
                persona_id=pack.get("persona_id", "vn_genz_beauty"),
                sku=sku_name,
                archetype=pack["id"],
                seed=seed + bi,
                is_hook=(bi == 0),
                use_gemini=True,
            )
            beat_wavs.append(bw)
            beat_durs.append(d_s)
            if bi == 0:
                voice_meta = vm

        # Concatenate speech cleanly with tight 0.14s breath gaps & -15 LUFS loudness mastering
        voice_concat = tmp_dir / "voice_full.wav"
        f_parts = []
        in_args = []
        for idx, bw in enumerate(beat_wavs):
            in_args += ["-i", str(bw)]
            f_parts.append(f"[{idx}:a]apad=pad_dur=0.14[a{idx}]")
        concat_in = "".join(f"[a{i}]" for i in range(len(beat_wavs)))
        fc_audio = ";".join(f_parts) + f";{concat_in}concat=n={len(beat_wavs)}:v=0:a=1,loudnorm=I=-15:TP=-1.5:LRA=9[aout]"
        subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *in_args, "-filter_complex", fc_audio, "-map", "[aout]", "-ar", "44100", "-ac", "1", str(voice_concat)], check=True)
        total_dur = max(18.0, min(34.0, _probe_dur(voice_concat) + 0.35))

        # Optional subtle royalty-free BGM bed (-24 dB) ONLY if verified clean BGM exists (ZERO synthetic noise!)
        final_audio = tmp_dir / "audio_master.m4a"
        bgm_files = sorted(list(BGM_DIR.glob("*.mp3")) + list(BGM_DIR.glob("*.wav"))) if BGM_DIR.exists() else []
        if bgm_files:
            bgm = bgm_files[seed % len(bgm_files)]
            subprocess.run(
                [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                 "-i", str(voice_concat), "-stream_loop", "-1", "-i", str(bgm),
                 "-t", f"{total_dur:.3f}",
                 "-filter_complex", "[1:a]volume=-24dB,afade=t=in:st=0:d=0.4[bg];[0:a][bg]amix=inputs=2:duration=first:dropout_transition=1[m]",
                 "-map", "[m]", "-c:a", "aac", "-b:a", "128k", str(final_audio)],
                check=True,
            )
        else:
            subprocess.run(
                [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                 "-i", str(voice_concat), "-t", f"{total_dur:.3f}", "-c:a", "aac", "-b:a", "128k", str(final_audio)],
                check=True,
            )

        # 2) Select 8 diverse pure-real clips (`~2.8-3.4s` each) covering the top 65% window (`720x845`)
        n_clips = max(6, min(9, int(round(total_dur / 3.1))))
        clips = collect_pure_real_clips(sku_dir, sku_name, count=n_clips, seed=seed)
        per_clip_dur = total_dur / float(len(clips))

        # Render each top-window segment with anti-dedup micro-variation (crop-zoom/offset/speed/color)
        seg_paths: list[Path] = []
        rng = random.Random(20261224 + seed * 37)
        for ci, c in enumerate(clips):
            seg_p = tmp_dir / f"seg_{ci:02d}.mp4"
            raw_d = float(c["dur"])
            use_idx = int(c["total_uses"])
            # Safe start offset (shifts on reuse for anti-dedup!)
            max_ss = max(0.0, raw_d - per_clip_dur - 0.15)
            ss = min(max_ss, (0.35 + use_idx * 1.15) if max_ss > 0.5 else 0.0)
            zoom = round(1.04 + (0.04 if use_idx > 0 else 0.0) + rng.uniform(0.0, 0.03), 3)
            sw, sh = int(round(W * zoom)), int(round(TOP_H * zoom))
            # Off-center crop shift for reuse uniqueness
            ox = int(round((sw - W) * (0.5 + (0.14 if (ci + use_idx) % 2 == 0 else -0.14))))
            oy = int(round((sh - TOP_H) * 0.45))
            eq_b = round(rng.uniform(-0.015, 0.02), 3)
            eq_s = round(rng.uniform(1.01, 1.07), 3)
            vf = (
                f"scale={sw}:{sh}:force_original_aspect_ratio=increase,"
                f"crop={W}:{TOP_H}:{max(0, ox)}:{max(0, oy)},"
                f"eq=brightness={eq_b}:saturation={eq_s},"
                f"fps={FPS},format=yuv420p"
            )
            # Loop short clips seamlessly if raw_d < per_clip_dur
            loop_args = ["-stream_loop", "-1"] if raw_d < (per_clip_dur + 0.2) else []
            subprocess.run(
                [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                 *loop_args, "-ss", f"{ss:.2f}", "-i", str(c["path"]),
                 "-t", f"{per_clip_dur:.3f}", "-an",
                 "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(seg_p)],
                check=True,
            )
            seg_paths.append(seg_p)

        # Concatenate top-window video segments cleanly
        concat_txt = tmp_dir / "segs.txt"
        concat_txt.write_text("\n".join(f"file '{sp.as_posix()}'" for sp in seg_paths), encoding="utf-8")
        top_mp4 = tmp_dir / "top_window.mp4"
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
             "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(top_mp4)],
            check=True,
        )

        # 3) Render 720x1280 RGBA smooth-feathered bottom 35% editorial poster card overlay
        overlay_png = tmp_dir / "half_card_overlay.png"
        render_bottom_editorial_overlay(pack, overlay_png)

        # 4) Composite: Top 65% pure-real montage + Smooth 140px feathered bottom 35% card + Mastered VN Audio!
        ts_tag = datetime.now(VN_TZ).strftime("%Y%m%d_%H%M%S")
        out_mp4 = out_dir / f"hc_{pack['id'].lower()}_{ts_tag}.mp4"
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
             "-i", str(top_mp4), "-loop", "1", "-i", str(overlay_png), "-i", str(final_audio),
             "-t", f"{total_dur:.3f}",
             "-filter_complex",
             f"color=c=black:s={W}x{H}:r={FPS}[base];"
             f"[base][0:v]overlay=0:0:shortest=1[with_top];"
             f"[with_top][1:v]overlay=0:0:shortest=1,format=yuv420p[vout]",
             "-map", "[vout]", "-map", "2:a",
             "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
             "-c:a", "copy", "-movflags", "+faststart", "-map_metadata", "-1",
             str(out_mp4)],
            check=True,
        )

        # 5) Build 12-frame storyboard & run 07b Director Audit (`render_mode='half_card_remix'`)
        sb_jpg = sb_dir / f"sb_{out_mp4.stem}.jpg"
        _build_12f_storyboard(out_mp4, sb_jpg)

        auditor = _load_auditor()
        identity_png = sku_dir / "product_identity.png"
        v2_res = auditor.audit_video_v2(
            mp4=out_mp4,
            sku=sku_name,
            identity_png=identity_png,
            storyboard_jpg=sb_jpg,
            meta={
                "archetype": pack["id"],
                "hook_vi": pack["headline"],
                "caption_vi": pack["caption_vi"],
                "script_vi": " ".join(pack["beats"]),
                "render_mode": "half_card_remix",
                "clips": [Path(c["path"]).name for c in clips],
            },
            check_caption_dedup=False,
            save_to_lab=True,
        )
        grade = v2_res.get("grade", "C")
        score = int(v2_res.get("total_score") or 0)
        passed = (grade in ("S", "A")) and (score >= 85) and (not v2_res.get("l0_vetoes"))

        # Record clip usage into Global SHA-256 ledger on pass!
        if passed:
            slot_pairs = [(clip_ledger.normalize_slot(c["slot"]), c["path"]) for c in clips]
            clip_ledger.record_video_usage(sku_name, "lane_half_card", out_mp4.name, slot_pairs)
            if enqueue:
                raw = json.loads(QUEUE_FILE.read_text(encoding="utf-8")) if QUEUE_FILE.exists() else {"items": []}
                items = raw.setdefault("items", []) if isinstance(raw, dict) else raw
                items.append({
                    "sku": sku_name,
                    "file": out_mp4.name,
                    "path": str(out_mp4),
                    "status": "ready_to_upload",
                    "source": "wf29e_half_card_remix_v1",
                    "render_mode": "half_card_remix",
                    "voice_persona": voice_meta.get("persona_id", ""),
                    "archetype": pack["id"],
                    "caption_vi": pack["caption_vi"],
                    "caption_zh": pack["caption_zh"],
                    "grade": grade,
                    "audit_score": score,
                    "added_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                })
                QUEUE_FILE.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")

        if rsi is not None:
            rsi.record_run(
                "wf29e_half_card_remix",
                bool(passed),
                time.time() - t_start,
                summary=f"{sku_name}/{pack['id']} {grade}({score})",
            )
            if not passed:
                vetoes = v2_res.get("l0_vetoes") or []
                try:
                    bad_f = (v2_res.get("l2_vlm") or {}).get("bad_frames") or []
                    clip_ledger.record_audit_veto_strike(
                        sku_name,
                        clips,
                        vetoes,
                        bad_frames=bad_f,
                        summary_text=str(v2_res.get("summary_zh") or ""),
                        video_file=out_mp4.name,
                        strike_threshold=2,
                    )
                except Exception:
                    pass
                l1_fails = (v2_res.get("l1_objective") or {}).get("fails") or []
                rsi.record_event(
                    "wf29e_half_card_remix",
                    "audit_reject",
                    f"{sku_name}/{pack['id']} grade={grade} score={score} l1={l1_fails} vetoes={vetoes}",
                    category="CLIP_QA_REJECT",
                    severity="P1",
                    context={"sku": sku_name, "pack_id": pack["id"], "file": out_mp4.name, "l1_fails": l1_fails, "vetoes": vetoes},
                )

        return {
            "sku": sku_name,
            "pack_id": pack["id"],
            "theme": pack["theme"],
            "file": out_mp4.name,
            "path": str(out_mp4),
            "storyboard": str(sb_jpg),
            "dur_s": round(total_dur, 2),
            "clips_used": len(clips),
            "voice": voice_meta,
            "grade": grade,
            "score": score,
            "passed": passed,
            "l0_vetoes": v2_res.get("l0_vetoes", []),
            "summary_zh": (v2_res.get("l2_vlm") or {}).get("summary_zh", ""),
            "enqueued": bool(passed and enqueue),
        }
    except Exception as exc:
        if rsi is not None:
            rsi.record_event(
                "wf29e_half_card_remix",
                "render_one_half_card_video",
                str(exc),
                category="CODE_EXCEPTION",
                severity="P1",
                exc=exc,
                context={"sku": sku_name, "pack_id": pack.get("id", "")},
            )
            rsi.record_run("wf29e_half_card_remix", False, time.time() - t_start, summary=f"{sku_name}:{type(exc).__name__}")
        raise
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="WF29E Store-A Half-Card Editorial Remix Studio")
    ap.add_argument("--sku", required=True, choices=sorted(HALF_CARD_PACKS.keys()))
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--enqueue", action="store_true")
    args = ap.parse_args()

    packs = HALF_CARD_PACKS[args.sku][: max(1, min(args.count, len(HALF_CARD_PACKS[args.sku])))]
    results = []
    for i, pk in enumerate(packs):
        print(f"\n=== [WF29E HALF-CARD] {args.sku} | {pk['id']} ({pk['theme']}) ===", flush=True)
        r = None
        for attempt in range(2):
            r = render_one_half_card_video(args.sku, pk, seed=args.seed + i * 11 + attempt * 73, enqueue=args.enqueue)
            print(
                f"  -> [R{attempt+1}] {r['file']} | dur={r['dur_s']}s | clips={r['clips_used']} | grade={r['grade']} ({r['score']}分) | passed={r['passed']} | {r['summary_zh']}",
                flush=True,
            )
            if r["passed"]:
                break
        results.append(r)
    print(json.dumps(results, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
