#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V3 — #N8 Nano Crystal Glass Painless Hair Remover (`nano_hair_remover_vn`)
Data-Driven Vietnam Native UGC Scale-to-20 Batch (Videos #04..#20 = 17 New Videos -> 20/20!).

100% V3 Vietnam Native UGC Mix (Boss 2026-12-30 hard rule + 1,092-video empirical law):
  - 9/17 `comment_bubble` (Authentic white TikTok comment-reply sticker, ZERO colored ad banners, ZERO dark boxes!)
  - 4/17 `raw_native` (2 completely zero-text pure raw UGC + 2 ultra-light white-outlined captions)
  - 3/17 `scenario_native` (Short dress/skirt prep, tank-top underarm prep, beach/couple travel prep)
  - 1/17 `f4_b2` (STRICT MAX 1 Store-A B2 card per 20-video SKU!)
  - 11/17 pure dry human voiceover (`bgm_mood="none"`, 64.7% matching 61% of VN winners!)
  - Strict 1:1 visual lock: ONLY the 17 visually audited pure matte-WHITE teardrop nano-crystal stone clips!
  - Exact live B-shop pricing truth: 1 pc 64K · Combo 2 pcs 107K (-50% active).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "video_factory_v2"))

import render_p14_3frameworks as r3  # noqa: E402
from render_p14_scale20 import build_batch_contact_overview  # noqa: E402
from vn_native_renderer_v3 import render_native_ugc_video  # noqa: E402
from config import VAULT_ROOT  # noqa: E402

SKU = "nano_hair_remover_vn"
SHOTS_DIR = VAULT_ROOT / "03_clean_shots" / SKU
PENDING_DIR = VAULT_ROOT / "04_pending_review" / SKU
AUD_ROOT = PENDING_DIR / "_audio_cache"
AUDIT_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\9924a821-a521-42d5-9969-3f90b0e9d2c9\final_audit_pn8_v3")


def _s(name: str) -> Path:
    return SHOTS_DIR / f"{name}.mp4"


def build_specs() -> list[dict]:
    return [
        # ======================================================================
        # GROUP A (9): COMMENT-BUBBLE REPLY (52.9% — matches 55.2% of VN winners)
        # ======================================================================
        # 04 — Does rubbing hurt or scratch skin? (Dry voice · Bé My)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "PN8_V3_04_CMT_PAIN_CHECK",
            "persona_id": "vn_saigon_bestie", "bgm_mood": "none",
            "comment_user": "linhchi_2k", "avatar_rgb": (236, 72, 153),
            "comment_text": "Chà cục đá thủy tinh nano này lên chân có bị đau rát hay trầy da không bà?",
            "title_vi": "Chà đá tẩy lông thủy tinh nano màu trắng có đau rát hay trầy da không? Test trực tiếp trên chân #taylong",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.4,
                    "spoken_vi": "Không hề đau rát hay trầy da chút nào đâu bà ơi! Coi tui chà xoay tròn nhẹ nhàng trên chân đầy lông nè, mặt kính nano siêu mịn lướt êm ru.",
                    "clips": [(_s("M_V077_03"), 0.0), (_s("M_V077_04"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.4,
                    "spoken_vi": "Xoay qua vài vòng là nguyên dải lông rụng sạch gom gọn lên mặt đá, kéo luôn lớp tế bào chết giúp da chân sáng mịn hẳn.",
                    "clips": [(_s("M_V077_05"), 0.0), (_s("M_V078_04"), 0.0)],
                    "overlays": [(0.0, 3.6, "Xoay tròn nhẹ sạch mịn · Không đau rát", False)],
                },
                {
                    "beat": 3, "max_dur": 4.4,
                    "spoken_vi": "Bản màu trắng cầm chắc tay lắm, đang sale -50% chỉ sáu mươi tư nghìn ngay góc trái nha!",
                    "clips": [(_s("M_V054_03"), 0.0), (_s("M_V054_04"), 0.0)],
                    "overlays": [(0.0, 4.8, "Chỉ 64K · Combo 2 cái 107K góc trái", False)],
                },
            ],
        },
        # 05 — Safe for underarms without razor bumps? (Dry voice · Minh Anh)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "PN8_V3_05_CMT_ARMPIT_USE",
            "persona_id": "vn_genz_beauty", "bgm_mood": "none",
            "comment_user": "myduyen.sg", "avatar_rgb": (139, 92, 246),
            "comment_text": "Vùng cánh mình hay bị thâm do cạo dao lam, xài đá nano này có dùng cho vùng nách được không ạ?",
            "title_vi": "Bỏ dao cạo làm thâm rát vùng cánh đi! Xoay nhẹ đá thủy tinh nano sạch mịn dịu nhẹ tại nhà #lamdep",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.4,
                    "spoken_vi": "Dùng êm cực kỳ luôn bạn ơi! Trước cạo dao lam vừa rát vừa dễ sần thâm, giờ đổi sang xoay tròn nhẹ bằng đá thủy tinh nano coi nè.",
                    "clips": [(_s("M_V078_01"), 0.0), (_s("M_V078_02"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 5.4,
                    "spoken_vi": "Sạch trơn mịn màng không châm chích, xong thoa thêm chút kem dưỡng ẩm là tự tin mặc áo hai dây liền.",
                    "clips": [(_s("M_V078_05"), 0.0), (_s("M_V054_03"), 0.0)],
                    "overlays": [(0.0, 3.4, "Êm dịu cho vùng cánh · Không sần rát", False)],
                },
                {
                    "beat": 3, "max_dur": 4.2,
                    "spoken_vi": "Link đá nano màu trắng chính hãng giảm -50% mình để ngay giỏ hàng góc trái nha!",
                    "clips": [(_s("V054_S01"), 0.0), (_s("M_V054_04"), 0.0)],
                    "overlays": [(0.0, 4.6, "Giỏ hàng góc trái chỉ 64K (-50%)", False)],
                },
            ],
        },
        # 06 — Works on thick stubborn leg hair? (Dry voice · Chị Hà)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "PN8_V3_06_CMT_THICK_HAIR",
            "persona_id": "vn_hanoi_reviewer", "bgm_mood": "none",
            "comment_user": "ngocanh_hn", "avatar_rgb": (14, 165, 233),
            "comment_text": "Lông chân mình vừa dày vừa đen cứng thì chà đá thủy tinh nano này có sạch nổi không chị?",
            "title_vi": "Lông chân dày đen cứng chà đá thủy tinh nano có sạch nổi không? Test thực tế rõ mồn một 1 đường đi sạch #taylong",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Lông chân dày đen nhìn kỹ đoạn test thật này nha em! Đặt mặt kính nano áp sát da rồi xoay đều tay, đi tới đâu mở đường trắng mịn tới đó luôn.",
                    "clips": [(_s("M_V078_03"), 0.0), (_s("M_V077_04"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.0,
                    "spoken_vi": "Nhìn rõ ranh giới một bên còn lông một bên mịn láng như vừa đi spa, lông gom hết lên bề mặt kính chứ không bay lung tung.",
                    "clips": [(_s("M_V077_05"), 0.0), (_s("V054_S03"), 0.0)],
                    "overlays": [(0.0, 3.5, "Lông dày vẫn sạch trơn · Sáng mịn rõ rệt", False)],
                },
                {
                    "beat": 3, "max_dur": 4.4,
                    "spoken_vi": "Chỉ sáu mươi tư nghìn một cái dùng cả năm cực tiết kiệm, bấm giỏ hàng góc trái chốt liền nha!",
                    "clips": [(_s("V054_C2"), 0.0)],
                    "overlays": [(0.0, 4.8, "64K/cái · Combo 2 cái 107K góc trái", False)],
                },
            ],
        },
        # 07 — Washable & reusable or 1-time use? (Light soft BGM · Chị Lan)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "PN8_V3_07_CMT_REUSE_WASH",
            "persona_id": "vn_saigon_mom", "bgm_mood": "slow_soft",
            "comment_user": "thuha_bepnha", "avatar_rgb": (16, 185, 129),
            "comment_text": "Cục đá tẩy lông này xài một lần bỏ hay rửa nước tái sử dụng được nhiều lần vậy shop?",
            "title_vi": "Đá tẩy lông thủy tinh nano rửa nước tái sử dụng cực bền! Tiết kiệm gấp chục lần kem tẩy hay wax #giadung",
            "beats": [
                {
                    "beat": 1, "max_dur": 5.6,
                    "spoken_vi": "Rửa nước tái sử dụng hoài luôn chị ơi, không phải đồ xài một lần đâu! Mặt kính khắc nano vật lý siêu bền không cần pin không cần lưỡi dao.",
                    "clips": [(_s("M_V054_01"), 0.0), (_s("M_V078_03"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 5.0,
                    "spoken_vi": "Mỗi lần chà xong chỉ cần xả sạch dưới vòi nước để ráo là sạch bóng như mới, dùng bền cả năm tiết kiệm bao nhiêu tiền mua kem tẩy.",
                    "clips": [(_s("M_V078_04"), 0.0), (_s("M_V054_03"), 0.0)],
                    "overlays": [(0.0, 3.4, "Rửa nước tái sử dụng bền lâu · Không tốn pin", False)],
                },
                {
                    "beat": 3, "max_dur": 4.4,
                    "spoken_vi": "Đang giảm -50% mua combo hai cái chỉ một trăm lẻ bảy nghìn ngay góc trái nha chị!",
                    "clips": [(_s("V054_C2"), 0.0)],
                    "overlays": [(0.0, 4.8, "Combo 2 cái chỉ 107K · Sale -50%", False)],
                },
            ],
        },
        # 08 — Does hair grow back stiff/prickly? (Dry voice · Bé My)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "PN8_V3_08_CMT_REGROWTH_STIFF",
            "persona_id": "vn_saigon_bestie", "bgm_mood": "none",
            "comment_user": "khanhvy.99", "avatar_rgb": (245, 158, 11),
            "comment_text": "Tẩy bằng đá nano lúc lông mọc lại có bị cứng đâm châm chích như cạo dao lam không chị?",
            "title_vi": "Tẩy lông bằng đá thủy tinh nano mọc lại có bị cứng châm chích không? Hơn hẳn dao cạo thường #taylongkhongdau",
            "beats": [
                {
                    "beat": 1, "max_dur": 5.6,
                    "spoken_vi": "Khác hẳn dao cạo luôn nha bà ơi! Dao lam cắt ngang đầu sợi lông nên mọc lại cứng ngắc đâm ngứa, còn đá nano mài mòn vật lý dịu nhẹ.",
                    "clips": [(_s("M_V077_03"), 0.0), (_s("M_V078_03"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.0,
                    "spoken_vi": "Lông rụng êm mà da chân còn được tẩy tế bào chết sáng bóng mềm tay hơn hẳn, sờ lên mát rượi luôn.",
                    "clips": [(_s("M_V077_05"), 0.0), (_s("M_V054_03"), 0.0)],
                    "overlays": [(0.0, 3.4, "Tẩy lông kèm tẩy tế bào chết · Da mềm mịn", False)],
                },
                {
                    "beat": 3, "max_dur": 4.2,
                    "spoken_vi": "Bấm giỏ hàng góc trái thử một cái sáu mươi tư nghìn đang giảm -50% là ghiền liền!",
                    "clips": [(_s("M_V054_02"), 0.0), (_s("M_V054_04"), 0.0)],
                    "overlays": [(0.0, 4.6, "Thử ngay chỉ 64K góc trái (-50%)", False)],
                },
            ],
        },
        # 09 — Can guys with thick hair use it too? (Dry voice · Minh Anh)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "PN8_V3_09_CMT_MEN_WORK",
            "persona_id": "vn_genz_beauty", "bgm_mood": "none",
            "comment_user": "minhtuan_gym", "avatar_rgb": (59, 130, 246),
            "comment_text": "Con trai lông ngực với lông tay chân dày rậm dùng đá nano này có ăn thua không shop?",
            "title_vi": "Test đá tẩy lông nano trên lông rậm của nam giới! Xoay vài giây mở đường sạch trơn cực đã #taylongnano",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.2,
                    "spoken_vi": "Ăn thua cực mạnh luôn anh ơi! Coi trực tiếp anh khách lông dày rậm chà cục đá nano trắng này vài giây là sạch trơn nguyên mảng nè.",
                    "clips": [(_s("M_V077_01"), 0.0), (_s("M_V077_02"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Cả lông chân lông tay hay vùng cánh rậm cỡ nào xoay tròn đều tay vẫn gom gọn sạch bóng mà không cần bôi kem mùi hắc.",
                    "clips": [(_s("M_V077_04"), 0.0), (_s("M_V077_05"), 0.0)],
                    "overlays": [(0.0, 3.6, "Nam nữ dùng đều sạch · Không mùi hóa chất", False)],
                },
                {
                    "beat": 3, "max_dur": 4.4,
                    "spoken_vi": "Chốt combo hai cái chỉ một trăm lẻ bảy nghìn cho hai người dùng riêng ngay góc trái nha!",
                    "clips": [(_s("V054_C2"), 0.0)],
                    "overlays": [(0.0, 4.8, "Combo 2 cái 107K dùng riêng · Sale -50%", False)],
                },
            ],
        },
        # 10 — Hate smelly hair removal cream / sticky wax? (Upbeat light BGM · Chị Hà)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "PN8_V3_10_CMT_VS_CREAM",
            "persona_id": "vn_hanoi_reviewer", "bgm_mood": "upbeat_light",
            "comment_user": "phuongthao_dn", "avatar_rgb": (244, 63, 94),
            "comment_text": "Mình sợ mùi kem tẩy lông nồng với wax nóng rát quá, đổi sang đá thủy tinh nano ổn không chị?",
            "title_vi": "Ai sợ mùi hắc kem tẩy lông với wax đau rát thì chuyển ngay sang đá thủy tinh nano không mùi không đau #chamda",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.0,
                    "spoken_vi": "Rất nên đổi luôn nha em! Dùng kem tẩy thì mùi hắc khó chịu, giật sáp wax thì đau đỏ rát da, còn đá thủy tinh nano vật lý hoàn toàn không mùi hóa chất.",
                    "clips": [(_s("M_V078_01"), 0.0), (_s("M_V078_05"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 5.8,
                    "spoken_vi": "Chỉ cần xoay tròn nhẹ vài vòng là sạch mịn gọn gàng cả vùng cánh lẫn tay chân, không dính bết không cần chờ đợi.",
                    "clips": [(_s("M_V078_02"), 0.0), (_s("M_V078_04"), 0.0)],
                    "overlays": [(0.0, 3.4, "0 mùi hóa chất · 0 đau rát như giật wax", False)],
                },
                {
                    "beat": 3, "max_dur": 4.2,
                    "spoken_vi": "Đang ưu đãi -50% chỉ sáu mươi tư nghìn ngay giỏ hàng góc trái, bấm xem liền nha!",
                    "clips": [(_s("V054_S01"), 0.0), (_s("M_V054_04"), 0.0)],
                    "overlays": [(0.0, 4.6, "Giỏ hàng góc trái chỉ 64K (-50%)", False)],
                },
            ],
        },
        # 11 — Dry or wet? How to rub correctly? (Dry voice · Chị Lan)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "PN8_V3_11_CMT_HOW_TO_RUB",
            "persona_id": "vn_saigon_mom", "bgm_mood": "none",
            "comment_user": "quynhnhu_cantho", "avatar_rgb": (168, 85, 247),
            "comment_text": "Chị ơi đá tẩy lông nano này chà trên da khô hay da ướt mới sạch mà không rát vậy ạ?",
            "title_vi": "Hướng dẫn chà đá thủy tinh nano đúng cách sạch bong không rát da! Chỉ xoay tròn nhẹ sau khi tắm #meolamdep",
            "beats": [
                {
                    "beat": 1, "max_dur": 5.2,
                    "spoken_vi": "Mẹo xài cực êm nè em ơi! Tốt nhất là chà trên da ẩm nhẹ sau khi tắm hoặc da sạch khô, nhớ xoay tròn nhẹ tay chứ đừng tì quá mạnh nha.",
                    "clips": [(_s("M_V054_02"), 0.0), (_s("M_V078_03"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.2,
                    "spoken_vi": "Xoay đều khoảng mười lăm giây là lông tự cuộn sạch trơn bóng mịn, xong rửa lại nước mát rồi thoa dưỡng ẩm là da mướt rượt luôn.",
                    "clips": [(_s("M_V077_04"), 0.0), (_s("M_V054_03"), 0.0)],
                    "overlays": [(0.0, 3.5, "Xoay tròn nhẹ tay 15s · Thoa dưỡng là mướt", False)],
                },
                {
                    "beat": 3, "max_dur": 4.2,
                    "spoken_vi": "Link đá nano màu trắng bản xịn đang giảm -50% ngay góc trái màn hình nha!",
                    "clips": [(_s("M_V078_04"), 0.0), (_s("M_V054_04"), 0.0)],
                    "overlays": [(0.0, 4.6, "Bản màu trắng 64K · Giỏ hàng góc trái", False)],
                },
            ],
        },
        # 12 — Buy 1 or Combo 2 pcs (64K vs 107K)? (Dry voice · Bé My)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "PN8_V3_12_CMT_COMBO2_SAVE",
            "persona_id": "vn_saigon_bestie", "bgm_mood": "none",
            "comment_user": "diemmy_98", "avatar_rgb": (20, 184, 166),
            "comment_text": "Shop đang có deal combo 2 cái 107K nên lấy 1 cái hay 2 cái luôn bà?",
            "title_vi": "Nên lấy 1 cái 64K hay combo 2 cái đá tẩy lông nano 107K? Chia riêng vùng tay chân với vùng cánh siêu vệ sinh!",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.4,
                    "spoken_vi": "Chốt combo hai cái một trăm lẻ bảy nghìn lợi hơn nhiều bà ơi! Tính ra chỉ hơn năm chục nghìn một cái, dùng tách riêng một cái cho tay chân một cái cho vùng cánh cực sạch.",
                    "clips": [(_s("V054_S01"), 0.0), (_s("V054_C2"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Mặt kính nano mịn bền dùng được lâu lắm, mua dư một cái rủ bạn thân hay người nhà chia chung cũng quá hời luôn.",
                    "clips": [(_s("M_V077_04"), 0.0), (_s("M_V077_05"), 0.0)],
                    "overlays": [(0.0, 3.5, "Combo 2 cái chỉ 107K · Tính ra ~53K/cái", False)],
                },
                {
                    "beat": 3, "max_dur": 4.2,
                    "spoken_vi": "Deal -50% sẵn trong giỏ hàng góc trái rồi, mấy bà bấm lấy combo hai cái cho hời nha!",
                    "clips": [(_s("M_V054_03"), 0.0), (_s("M_V054_04"), 0.0)],
                    "overlays": [(0.0, 4.6, "Giỏ hàng góc trái · Deal -50%", False)],
                },
            ],
        },

        # ======================================================================
        # GROUP B (4): RAW NATIVE UGC (23.5% — 2 ZERO-TEXT pure raw + 2 ultra-light)
        # ======================================================================
        # 13 — PURE ZERO-TEXT Raw Leg Test (Dry voice · Minh Anh)
        {
            "kind": "v3_native", "style_mode": "raw_native",
            "vid_id": "PN8_V3_13_RAW_ZERO_TEXT_LEG",
            "persona_id": "vn_genz_beauty", "bgm_mood": "none",
            "title_vi": "Thử trực tiếp cục đá tẩy lông thủy tinh nano màu trắng tại nhà — xoay nhẹ mấy vòng chân mịn bóng bất ngờ #taylong",
            "beats": [
                {
                    "beat": 1, "max_dur": 5.4,
                    "spoken_vi": "Trời ơi nay mới chịu thử cục đá tẩy lông thủy tinh nano đang hot rần rần nè mấy bà, coi lúc chưa chà lông chân mọc lởm chởm quá trời.",
                    "clips": [(_s("M_V077_03"), 0.0), (_s("M_V078_03"), 0.0)],
                    "overlays": [],  # 100% ZERO TEXT!
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Ai dè xoay tròn nhẹ vài đường nó đi sạch bong nguyên một dải luôn, không đau không rát mà sờ vô da láng mịn y như vừa tẩy da chết vậy đó.",
                    "clips": [(_s("M_V077_04"), 0.0), (_s("M_V077_05"), 0.0)],
                    "overlays": [],
                },
                {
                    "beat": 3, "max_dur": 4.2,
                    "spoken_vi": "Giá có sáu mươi tư nghìn đang giảm nửa giá ngay góc trái, ai lười cạo dao lam chốt liền đi nha!",
                    "clips": [(_s("V054_S03"), 0.0), (_s("M_V054_04"), 0.0)],
                    "overlays": [],
                },
            ],
        },
        # 14 — PURE ZERO-TEXT Raw Underarm Demo (Dry voice · Bé My)
        {
            "kind": "v3_native", "style_mode": "raw_native",
            "vid_id": "PN8_V3_14_RAW_ZERO_TEXT_ARMPIT",
            "persona_id": "vn_saigon_bestie", "bgm_mood": "none",
            "title_vi": "Từ ngày có đá tẩy lông nano không đụng tới dao cạo nữa! Xoay nhẹ vài giây sạch mịn không đau #reviewthat",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.4,
                    "spoken_vi": "Mấy bà coi thật sự bất ngờ luôn á, trước cứ sợ cạo vùng cánh bị sần thâm, nay lấy cục đá nano màu trắng xoay nhẹ mấy vòng coi nè.",
                    "clips": [(_s("M_V078_01"), 0.0), (_s("M_V078_02"), 0.0)],
                    "overlays": [],  # 100% ZERO TEXT!
                },
                {
                    "beat": 2, "max_dur": 5.2,
                    "spoken_vi": "Sạch trơn gọn gàng mà êm ru không hề châm chích, xong rửa nước phơi khô lần sau xài tiếp quá tiện.",
                    "clips": [(_s("M_V078_05"), 0.0), (_s("M_V078_04"), 0.0)],
                    "overlays": [],
                },
                {
                    "beat": 3, "max_dur": 4.4,
                    "spoken_vi": "Mình để link chính hãng màu trắng giảm -50% chỉ sáu mươi tư nghìn ở giỏ hàng góc trái cho mấy bà nha.",
                    "clips": [(_s("V054_C2"), 0.0)],
                    "overlays": [],
                },
            ],
        },
        # 15 — Raw Asian Bedroom Smooth Reveal (Light soft BGM · Chị Hà)
        {
            "kind": "v3_native", "style_mode": "raw_native",
            "vid_id": "PN8_V3_15_RAW_BEDROOM_SMOOTH",
            "persona_id": "vn_hanoi_reviewer", "bgm_mood": "slow_soft",
            "title_vi": "Ngồi phòng ngủ xoay nhẹ 15 giây với đá thủy tinh nano, đôi chân sáng bóng mịn màng không tì vết #chamsocda",
            "beats": [
                {
                    "beat": 1, "max_dur": 4.8,
                    "spoken_vi": "Đừng tốn tiền mua kem tẩy lông mãi nữa mấy chị ơi! Ngồi ngay trong phòng cầm cục đá thủy tinh nano màu trắng xoay nhẹ nhàng thế này thôi.",
                    "clips": [(_s("M_V054_01"), 0.0), (_s("M_V054_02"), 0.0)],
                    "overlays": [(0.0, 3.4, "Xoay nhẹ tại nhà · Sạch lông không cần kem", False)],
                },
                {
                    "beat": 2, "max_dur": 5.2,
                    "spoken_vi": "Vừa lấy sạch lông chân vừa nhẹ nhàng loại bỏ lớp da khô sần, nhìn đôi chân bóng mịn thích mê luôn.",
                    "clips": [(_s("M_V078_03"), 0.0), (_s("M_V054_03"), 0.0)],
                    "overlays": [(0.0, 3.4, "Chân láng mịn sáng da rõ rệt", False)],
                },
                {
                    "beat": 3, "max_dur": 4.2,
                    "spoken_vi": "Link sale -50% còn sáu mươi tư nghìn ngay góc trái nha mấy chị!",
                    "clips": [(_s("M_V078_04"), 0.0), (_s("M_V054_04"), 0.0)],
                    "overlays": [(0.0, 4.6, "Giỏ hàng góc trái 64K (-50%)", False)],
                },
            ],
        },
        # 16 — Raw Close-up Bare Strip Proof (Dry voice · Chị Lan)
        {
            "kind": "v3_native", "style_mode": "raw_native",
            "vid_id": "PN8_V3_16_RAW_STRIPS_CLOSEUP",
            "persona_id": "vn_saigon_mom", "bgm_mood": "none",
            "title_vi": "Cận cảnh đường đá thủy tinh nano đi tới đâu sạch bóng tới đó! Nhỏ gọn không pin không lưỡi dao #taylong",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.4,
                    "spoken_vi": "Coi cận cảnh luôn cho mấy chị tin nè! Chỉ cần đặt mặt kính nano lên da xoay đều vài giây, đường đá đi tới đâu lông sạch bong tới đó.",
                    "clips": [(_s("M_V077_03"), 0.0), (_s("M_V077_04"), 0.0)],
                    "overlays": [(0.0, 3.5, "Cận cảnh test thật · Xoay tới đâu sạch tới đó", False)],
                },
                {
                    "beat": 2, "max_dur": 6.0,
                    "spoken_vi": "Sạch trơn gọn gàng không một vết trầy xước, rửa sạch dưới vòi nước dùng đi dùng lại siêu tiết kiệm.",
                    "clips": [(_s("M_V077_05"), 0.0), (_s("V054_S03"), 0.0)],
                    "overlays": [(0.0, 3.5, "Không lưỡi dao · An toàn rửa nước dùng lâu", False)],
                },
                {
                    "beat": 3, "max_dur": 4.2,
                    "spoken_vi": "Combo hai cái chỉ một trăm lẻ bảy nghìn ngay góc trái màn hình nha!",
                    "clips": [(_s("M_V078_04"), 0.0), (_s("M_V054_04"), 0.0)],
                    "overlays": [(0.0, 4.6, "Combo 2 cái 107K góc trái (-50%)", False)],
                },
            ],
        },

        # ======================================================================
        # GROUP C (3): SCENARIO NATIVE (17.6% — highest Top5% win rate!)
        # ======================================================================
        # 17 — Short Dress / Skirt Confidence Prep (Upbeat light BGM · Minh Anh)
        {
            "kind": "v3_native", "style_mode": "scenario_native",
            "vid_id": "PN8_V3_17_SCENARIO_SHORT_DRESS",
            "persona_id": "vn_genz_beauty", "bgm_mood": "upbeat_light",
            "title_vi": "Bí kíp mặc váy ngắn chân sáng mịn tự tin không lo lông chân lởm chởm! Đá thủy tinh nano 15 giây xong #vayngan",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.4,
                    "spoken_vi": "Sắp đi chơi mặc váy ngắn mà chân còn lởm chởm lông làm sao tự tin mấy bà ơi! Thủ sẵn cục đá thủy tinh nano màu trắng trong phòng ngủ đi.",
                    "clips": [(_s("M_V054_01"), 0.0), (_s("V054_C2"), 0.0)],
                    "overlays": [(0.0, 3.5, "Bí kíp mặc váy ngắn chân sáng mịn tự tin", False)],
                },
                {
                    "beat": 2, "max_dur": 6.2,
                    "spoken_vi": "Trước khi ra ngoài xoay tròn nhẹ mười lăm giây, sạch trơn cả lông lẫn tế bào chết nhìn đôi chân mướt sáng hẳn lên luôn.",
                    "clips": [(_s("M_V077_04"), 0.0), (_s("M_V054_03"), 0.0)],
                    "overlays": [(0.0, 3.5, "15 giây xoay nhẹ · Sạch mịn không đau rát", False)],
                },
                {
                    "beat": 3, "max_dur": 4.2,
                    "spoken_vi": "Chỉ sáu mươi tư nghìn đang giảm -50% ngay góc trái, mấy bà chốt ngay nha!",
                    "clips": [(_s("M_V078_04"), 0.0), (_s("M_V054_04"), 0.0)],
                    "overlays": [(0.0, 4.6, "64K/cái · Giỏ hàng góc trái -50%", False)],
                },
            ],
        },
        # 18 — Hot Weather Sleeveless / Tank Top Prep (Dry voice · Bé My)
        {
            "kind": "v3_native", "style_mode": "scenario_native",
            "vid_id": "PN8_V3_18_SCENARIO_SLEEVELESS",
            "persona_id": "vn_saigon_bestie", "bgm_mood": "none",
            "title_vi": "Trời nóng mặc áo hai dây tự tin giơ tay không lo sần rát nhờ đá tẩy lông thủy tinh nano siêu êm #aohaiday",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.4,
                    "spoken_vi": "Trời nóng muốn mặc áo hai dây mát mẻ mà ngại cạo dao lam đau rát thì thử ngay cục đá nano màu trắng này nha mấy bà.",
                    "clips": [(_s("M_V078_01"), 0.0), (_s("M_V078_02"), 0.0)],
                    "overlays": [(0.0, 3.5, "Mặc áo hai dây tự tin · Không lo dao cạo rát da", False)],
                },
                {
                    "beat": 2, "max_dur": 6.4,
                    "spoken_vi": "Xoay nhẹ vài vòng vùng cánh sạch mịn gọn gàng, dùng luôn cho tay chân đều êm ru không mùi hóa chất.",
                    "clips": [(_s("M_V078_05"), 0.0), (_s("M_V077_05"), 0.0)],
                    "overlays": [(0.0, 3.5, "Sạch mịn gọn gàng · Rửa nước xài quanh năm", False)],
                },
                {
                    "beat": 3, "max_dur": 4.2,
                    "spoken_vi": "Link sale -50% sẵn ở giỏ hàng góc trái, bấm vô lấy combo hai cái siêu lời nha!",
                    "clips": [(_s("V054_S01"), 0.0), (_s("M_V054_04"), 0.0)],
                    "overlays": [(0.0, 4.6, "Combo 2 cái 107K góc trái (-50%)", False)],
                },
            ],
        },
        # 19 — Beach & Travel Couple Prep (Light soft BGM · Chị Hà)
        {
            "kind": "v3_native", "style_mode": "scenario_native",
            "vid_id": "PN8_V3_19_SCENARIO_TRAVEL_BEACH",
            "persona_id": "vn_hanoi_reviewer", "bgm_mood": "slow_soft",
            "title_vi": "Đi biển du lịch bỏ gọn 1 cục đá tẩy lông nano vào vali — không cần pin sạc, cả nam nữ dùng đều cực sạch #dibien",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.2,
                    "spoken_vi": "Đi biển hay đi du lịch đừng mang máy cạo cồng kềnh hay tuýp kem dễ chảy nước nữa! Bỏ gọn cục đá thủy tinh nano này vô túi xách thôi.",
                    "clips": [(_s("M_V077_01"), 0.0), (_s("M_V077_02"), 0.0)],
                    "overlays": [(0.0, 3.5, "Đi biển du lịch cực gọn · Không cần pin sạc", False)],
                },
                {
                    "beat": 2, "max_dur": 5.2,
                    "spoken_vi": "Không cần sạc pin, không sợ qua cổng kiểm tra, cần là lấy ra xoay nhẹ mười lăm giây cả nam lẫn nữ đều sạch mịn tự tin lên hình.",
                    "clips": [(_s("M_V078_03"), 0.0), (_s("M_V054_03"), 0.0)],
                    "overlays": [(0.0, 3.5, "15s sạch mịn · Nam nữ dùng đều siêu tiện", False)],
                },
                {
                    "beat": 3, "max_dur": 4.2,
                    "spoken_vi": "Combo hai cái một trăm lẻ bảy nghìn đang giảm -50% ngay góc trái nha!",
                    "clips": [(_s("M_V078_04"), 0.0), (_s("M_V054_04"), 0.0)],
                    "overlays": [(0.0, 4.6, "1 cái 64K · 2 cái 107K góc trái", False)],
                },
            ],
        },

        # ======================================================================
        # GROUP D (STRICT MAX 1 VIDEO PER SKU!): Single Store-A B2 Coral Card
        # ======================================================================
        # 20 — SINGLE Store-A B2 Card (Bé My)
        {
            "kind": "f4_b2",
            "vid_id": "PN8_V3_20_F4_CORAL_SINGLE",
            "persona_id": "vn_saigon_bestie",
            "bgm_mood": "upbeat_light",
            "headline": "ĐÁ TẨY LÔNG NANO KHÔNG ĐAU!",
            "selling_point": "Xoay nhẹ 15s sạch mịn + tẩy da chết · Rửa nước xài lâu",
            "price_line": "1 CÁI 64K · COMBO 2 CÁI 107K (-50%)",
            "bg_rgb": (198, 68, 76),
            "title_vi": "Đá tẩy lông thủy tinh nano màu trắng không đau — xoay nhẹ 15 giây sạch mịn sáng da, rửa nước tái sử dụng #taylong",
            "narration_blocks": [
                (1, 5.2, "Bỏ ngay dao cạo dễ trầy rát với kem tẩy mùi hắc đi mấy bà ơi, thử cục đá thủy tinh nano màu trắng này nè!"),
                (2, 6.0, "Chỉ cần xoay tròn nhẹ nhàng mười lăm giây, đi tới đâu lông rụng gọn sạch bóng tới đó mà hoàn toàn không đau rát."),
                (3, 5.4, "Dùng êm cho cả tay chân lẫn vùng cánh, vừa sạch lông vừa tẩy tế bào chết giúp da sáng mịn, rửa nước xài bền cả năm."),
                (4, 4.8, "Đang giảm -50% chỉ sáu mươi tư nghìn một cái, combo hai cái một trăm lẻ bảy nghìn ngay góc trái!"),
            ],
            "shot_clips": [
                (_s("M_V077_03"), 0.0, 2.2, 0.44),
                (_s("M_V078_03"), 0.0, 2.8, 0.44),
                (_s("M_V077_04"), 0.0, 3.2, 0.44),
                (_s("M_V077_05"), 0.0, 3.0, 0.44),
                (_s("M_V078_01"), 0.0, 2.8, 0.44),
                (_s("M_V078_02"), 0.0, 2.8, 0.44),
                (_s("M_V054_03"), 0.0, 2.0, 0.44),
                (_s("M_V054_04"), 0.0, 1.5, 0.44),
            ],
        },
    ]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", default="")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    want_ids = {s.strip() for s in args.ids.split(",") if s.strip()}
    r3.SKU = SKU
    r3.SHOTS_DIR = SHOTS_DIR
    r3.PENDING_DIR = PENDING_DIR
    r3.AUD_ROOT = AUD_ROOT
    r3.AUDIT_DIR = AUDIT_DIR
    PENDING_DIR.mkdir(parents=True, exist_ok=True)
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)

    specs = build_specs()
    assert sum(1 for sp in specs if sp["kind"] == "f4_b2") <= 1
    for sp in specs:
        clips = [Path(c[0]) for b in sp["beats"] for c in b["clips"]] if sp["kind"] == "v3_native" else [Path(c[0]) for c in sp["shot_clips"]]
        stems = [x.stem for x in clips]
        assert all(x.exists() for x in clips), f"{sp['vid_id']} missing clip!"
        assert len(stems) == len(set(stems)), f"{sp['vid_id']} duplicate clip: {stems}"

    if want_ids:
        specs = [sp for sp in specs if sp["vid_id"] in want_ids]

    bgm_counts: dict[str, int] = {}
    results = []
    audit_sheets: list[Path] = []

    for idx, sp in enumerate(specs, 1):
        vid_id = sp["vid_id"]
        out_mp4 = PENDING_DIR / f"{vid_id}.mp4"
        a6 = AUDIT_DIR / f"{vid_id}_audit_6f.jpg"
        if out_mp4.exists() and a6.exists() and not args.force:
            print(f"[{idx:02d}/{len(specs)}] SKIP existing {vid_id}", flush=True)
            audit_sheets.append(a6)
            continue

        print(f"\n>>> [{idx:02d}/{len(specs)}] Rendering {vid_id} ({sp.get('style_mode', sp['kind'])} · bgm={sp['bgm_mood']} · {sp['persona_id']})...", flush=True)
        if sp["kind"] == "v3_native":
            res = render_native_ugc_video(
                sku=SKU, vid_id=vid_id, style_mode=sp["style_mode"], persona_id=sp["persona_id"],
                title_vi=sp["title_vi"], beats_spec=sp["beats"], audit_dir=AUDIT_DIR,
                bgm_mood=sp["bgm_mood"], bgm_used_counts=bgm_counts,
                comment_user=sp.get("comment_user"), comment_text=sp.get("comment_text"),
                avatar_rgb=sp.get("avatar_rgb", (59, 130, 246)), copy_desktop=False,
            )
        else:
            res = r3.render_f4_storea_b2(
                vid_id=vid_id, persona_id=sp["persona_id"], title_vi=sp["title_vi"],
                bgm_used_counts=bgm_counts, narration_blocks=sp["narration_blocks"], shot_clips=sp["shot_clips"],
                headline=sp["headline"], selling_point=sp["selling_point"], price_line=sp["price_line"],
                bg_rgb=sp["bg_rgb"], bgm_mood=sp["bgm_mood"], copy_desktop=False,
            )
        results.append(res)
        audit_sheets.append(Path(res["audit_6f"]))
        bgm_lbl = res["bgm"].get("track_id") or res["bgm"].get("mode")
        print(f"  [DONE ✅] {vid_id}: {res['total_dur_sec']}s | audio={bgm_lbl} | voice={res['voice_id']}", flush=True)

    if audit_sheets:
        build_batch_contact_overview(audit_sheets, AUDIT_DIR / "pn8_v3_audit_overview.jpg")
    (AUDIT_DIR / "pn8_v3_manifest.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== ALL {len(specs)} V3 NATIVE #N8 VIDEOS READY FOR RULE #9 AUDIT ===", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
