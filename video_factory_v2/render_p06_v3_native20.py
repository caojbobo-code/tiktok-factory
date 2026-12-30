#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V3 — #06 Double-Layer Volume Magic Comb (`volume_magic_comb_vn`)
Data-Driven Vietnam Native UGC Scale-to-20 Batch (Videos #04..#20 = 17 New Videos -> 20/20!).

100% V3 Vietnam Native UGC Mix (Boss 2026-12-30 hard rule + 1,092-video empirical law):
  - 9/17 `comment_bubble` (Authentic white TikTok comment-reply sticker, ZERO colored ad banners, ZERO dark boxes!)
  - 4/17 `raw_native` (2 completely zero-text pure raw UGC + 2 ultra-light outlined caption)
  - 3/17 `scenario_native` (Helmet-hair fix, handbag portable touch-up, oily flat roots rescue)
  - 1/17 `f4_b2` (STRICT MAX 1 Store-A B2 card per 20-video SKU!)
  - 11/17 pure dry human voiceover (`bgm_mood="none"`, matching 61% of VN winners!)
  - Uses ALL 24 verified real shots across 4 real Asian women (`V053`, `V069`, `V112`, `V125`), exact smoky-grey
    translucent paddle with staggered black ball-tip teeth!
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

SKU = "volume_magic_comb_vn"
SHOTS_DIR = VAULT_ROOT / "03_clean_shots" / SKU
PENDING_DIR = VAULT_ROOT / "04_pending_review" / SKU
AUD_ROOT = PENDING_DIR / "_audio_cache"
AUDIT_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\9924a821-a521-42d5-9969-3f90b0e9d2c9\final_audit_p06_v3")


def _s(name: str) -> Path:
    return SHOTS_DIR / f"{name}.mp4"


def build_specs() -> list[dict]:
    return [
        # GROUP A (9): COMMENT-BUBBLE REPLY
        # 04 — Helmet hair flat roots (Dry voice · Minh Anh)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P06_V3_04_CMT_HELMET_HAIR",
            "persona_id": "vn_genz_beauty", "bgm_mood": "none",
            "comment_user": "thuytien_sg", "avatar_rgb": (236, 72, 153),
            "comment_text": "Đi xe máy đội mũ bảo hiểm tóc bết xẹp đỉnh đầu, chải lược này có phồng lên liền không bà?",
            "title_vi": "Cứu tinh tóc xẹp bết sau khi đội mũ bảo hiểm! Chải 3 giây bằng lược 2 tầng phồng chân tóc tức thì #tocdep",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Chuẩn bài cho dân đi xe máy đội nón bảo hiểm luôn bà ơi! Tháo nón ra tóc xẹp lép đỉnh đầu cứ đưa cây lược hai tầng này lùa sát chân tóc đẩy ngược lên coi nè.",
                    "clips": [(_s("V125_C1"), 0.0), (_s("V125_C4"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Đúng ba giây đỉnh đầu phồng bồng bềnh tự nhiên, che khuyết điểm mặt tròn nhìn thon gọn hẳn mà không cần máy sấy hay gôm xịt cứng tóc.",
                    "clips": [(_s("V125_C2"), 0.0), (_s("V125_C5"), 0.0)],
                    "overlays": [(0.0, 3.6, "Chải 3 giây phồng đỉnh đầu · Không cần máy sấy", False)],
                },
                {
                    "beat": 3, "max_dur": 5.0,
                    "spoken_vi": "Nhỏ gọn bỏ túi xách mang đi làm tiện lắm, link ưu đãi -50% ngay góc trái nha bà!",
                    "clips": [(_s("V112_C5"), 0.0)],
                    "overlays": [(0.0, 5.4, "Bỏ túi cực gọn · Giỏ hàng góc trái -50%", False)],
                },
            ],
        },
        # 05 — Does it pull / break thin hair? (Dry voice · Chị Hà)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P06_V3_05_CMT_NO_TUGGING",
            "persona_id": "vn_hanoi_reviewer", "bgm_mood": "none",
            "comment_user": "lananh_hn", "avatar_rgb": (139, 92, 246),
            "comment_text": "Tóc mình mảnh hay rụng, chải lược đánh phồng này có bị rối giật tóc không chị?",
            "title_vi": "Tóc mỏng dễ rụng chải lược phồng 2 tầng có bị rối giật tóc không? Soi đầu răng bi tròn siêu êm #chamsoctoc",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Không hề giật rối tóc đâu chị ơi! Coi cận cảnh hai tầng răng so le dài ngắn đầu bọc hạt bi tròn siêu mịn nè, lướt qua da đầu êm như massage luôn.",
                    "clips": [(_s("V053_C2"), 0.0), (_s("V112_C3"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Tầng răng dài gỡ rối mượt tóc, tầng răng ngắn nâng nhẹ chân tóc tạo độ phồng tự nhiên mà không làm gãy rụng sợi tóc mảnh.",
                    "clips": [(_s("V053_C3"), 0.0), (_s("V053_C5"), 0.0)],
                    "overlays": [(0.0, 3.6, "Răng 2 tầng đầu bi tròn · Êm da đầu không giật tóc", False)],
                },
                {
                    "beat": 3, "max_dur": 5.0,
                    "spoken_vi": "Chị lấy combo hai cây để một cây ở nhà một cây mang đi làm, link giảm -50% ngay góc trái nhé!",
                    "clips": [(_s("V053_C1"), 0.0)],
                    "overlays": [(0.0, 5.4, "Combo 2 cây giảm -50% góc trái", False)],
                },
            ],
        },
        # 06 — Works on flat side bangs & bob hair? (Dry voice · Bé My)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P06_V3_06_CMT_BANGS_BOB",
            "persona_id": "vn_saigon_bestie", "bgm_mood": "none",
            "comment_user": "nhuquynh.2k1", "avatar_rgb": (14, 165, 233),
            "comment_text": "Tóc ngắn ngang vai với mái bay bị xẹp dính trán chải lên phồng được không ạ?",
            "title_vi": "Tóc ngắn & mái bay dính trán chải phát phồng bay tự nhiên chuẩn gái Hàn nhờ lược 2 tầng #maibay",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Tóc ngắn với mái bay là hợp nhất luôn nha em ơi! Coi trước khi chải tóc mái xẹp dính vô trán nè, giờ đưa lược hai tầng gẩy nhẹ chân mái lên coi!",
                    "clips": [(_s("V112_C2"), 0.0), (_s("V112_C4"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Mái bay phồng tơi tự nhiên ôm gọn khuôn mặt liền, nhìn trẻ ra mấy tuổi mà không cần lô cuốn cồng kềnh!",
                    "clips": [(_s("V112_C6"), 0.0), (_s("V112_C1"), 0.0)],
                    "overlays": [(0.0, 3.6, "Phồng mái bay & đỉnh đầu tự nhiên trong 5 giây", False)],
                },
                {
                    "beat": 3, "max_dur": 4.8,
                    "spoken_vi": "Nhỏ gọn bỏ túi xách mang theo mọi lúc, bấm giỏ hàng góc trái chốt deal -50% nha!",
                    "clips": [(_s("V112_C5"), 0.0)],
                    "overlays": [(0.0, 5.2, "Giỏ hàng góc trái ưu đãi -50%", False)],
                },
            ],
        },
        # 07 — How is it different from normal combs? (Dry voice · Chị Lan)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P06_V3_07_CMT_VS_NORMAL_COMB",
            "persona_id": "vn_saigon_mom", "bgm_mood": "none",
            "comment_user": "diemmy_q3", "avatar_rgb": (245, 158, 11),
            "comment_text": "Lược này có gì khác lược thường mà ai cũng khen làm phồng chân tóc vậy chị?",
            "title_vi": "Khác hoàn toàn lược thường! Soi bí mật răng lược 2 tầng so le giúp nâng phồng chân tóc ngay lập tức #tocphong",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Bí mật nằm ở thiết kế răng lược hai tầng cao thấp so le này nè em! Lược thường một tầng chải càng mượt tóc càng xẹp sát da đầu, còn lược này chải tới đâu nâng phồng chân tóc tới đó.",
                    "clips": [(_s("V069_C6"), 0.0), (_s("V069_C1"), 0.0)],
                    "overlays": [(0.0, 3.5, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Đẩy nhẹ hai bên ngôi với đỉnh đầu vài giây là mái tóc tơi bồng bềnh thấy rõ, nhìn tóc dày gấp rưỡi luôn á!",
                    "clips": [(_s("V069_C2"), 0.0), (_s("V069_C3"), 0.0)],
                    "overlays": [(0.0, 3.6, "Răng 2 tầng nâng chân tóc · Nhìn tóc dày gấp rưỡi", False)],
                },
                {
                    "beat": 3, "max_dur": 5.0,
                    "spoken_vi": "Bản thân nhựa trong màu khói cực sang cầm đầm tay, bấm giỏ hàng góc trái chốt deal -50% nha em!",
                    "clips": [(_s("V069_C5"), 0.0)],
                    "overlays": [(0.0, 5.4, "Thân nhựa trong màu khói sang xịn · Deal -50%", False)],
                },
            ],
        },
        # 08 — Oily roots afternoon rescue (Soft BGM · Minh Anh)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P06_V3_08_CMT_OILY_ROOTS",
            "persona_id": "vn_genz_beauty", "bgm_mood": "home_soft",
            "comment_user": "kieu_oanh_vp", "avatar_rgb": (16, 185, 129),
            "comment_text": "Da đầu dầu tới chiều tóc cứ tách ngôi xẹp lép, lược này cứu được không mấy bà?",
            "title_vi": "Da đầu dầu tới chiều tóc bết tách ngôi? Lùa lược 2 tầng 5 giây tóc tơi phồng liền không cần gội lại #vanphong",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Cứu gấp dân văn phòng da đầu dầu luôn nha bà! Tới trưa chiều tóc bắt đầu tách ngôi xẹp đỉnh cứ cầm lược hai tầng lùa ngược chân tóc vài cái nè.",
                    "clips": [(_s("V053_C6"), 0.0), (_s("V053_C4"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.6,
                    "spoken_vi": "Lập tức sợi tóc tơi rời ra, đỉnh đầu phồng tự nhiên che sạch đường ngôi thưa, đi hẹn hò tan làm vẫn tự tin xinh xỉu!",
                    "clips": [(_s("V053_C5"), 0.0), (_s("V125_C2"), 0.0)],
                    "overlays": [(0.0, 3.6, "Tơi chân tóc · Che sạch đường ngôi thưa xẹp", False)],
                },
                {
                    "beat": 3, "max_dur": 4.8,
                    "spoken_vi": "Nhỏ gọn nhét túi đi làm mỗi ngày, chốt combo hai cây giá hời ngay góc trái nha!",
                    "clips": [(_s("V112_C5"), 0.0)],
                    "overlays": [(0.0, 5.2, "Combo 2 cây siêu tiết kiệm · Giỏ hàng góc trái", False)],
                },
            ],
        },
        # 09 — Does it fit in small handbag? (Dry voice · Bé My)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P06_V3_09_CMT_PORTABLE_BAG",
            "persona_id": "vn_saigon_bestie", "bgm_mood": "none",
            "comment_user": "linhdan_mini", "avatar_rgb": (239, 68, 68),
            "comment_text": "Cây lược có to lắm không ạ, nhét vừa túi xách mini không shop?",
            "title_vi": "Lược phồng 2 tầng có bỏ vừa túi xách mini không? Nhỏ gọn màu trà khói siêu sang mang đi đâu cũng tiện #phukien",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Vừa in túi xách mini luôn nha bạn ơi! Coi mình bỏ gọn vô chiếc túi nhỏ xíu này nè, thiết kế thuôn dài vừa tay cầm màu trà khói trong suốt nhìn sang cực kỳ.",
                    "clips": [(_s("V112_C5"), 0.0), (_s("V069_C4"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Đi đâu tháo nón bảo hiểm hay gió thổi rối tóc rút ra chải ba giây là đỉnh đầu phồng đẹp chuẩn salon ngay!",
                    "clips": [(_s("V125_C3"), 0.0), (_s("V125_C5"), 0.0)],
                    "overlays": [(0.0, 3.6, "Rút ra chải 3 giây phồng đẹp mọi lúc mọi nơi", False)],
                },
                {
                    "beat": 3, "max_dur": 4.8,
                    "spoken_vi": "Đang sale -50% trong giỏ hàng góc trái, lấy combo hai ba cây tặng bạn thân luôn nha!",
                    "clips": [(_s("V125_C6"), 0.0)],
                    "overlays": [(0.0, 5.2, "Sale -50% · Combo 2-3 cây ngay góc trái", False)],
                },
            ],
        },
        # 10 — Flat crown makes face look big (Dry voice · Chị Lan)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P06_V3_10_CMT_HIGH_CROWN_FACE",
            "persona_id": "vn_saigon_mom", "bgm_mood": "none",
            "comment_user": "ngoc_trinh_dn", "avatar_rgb": (10, 128, 122),
            "comment_text": "Mặt tròn đỉnh đầu thấp muốn tóc cao phồng lên cho gọn mặt dùng cây này ổn không chị?",
            "title_vi": "Bí quyết hack đỉnh đầu cao giúp mặt tròn trông thon gọn hơn tức thì chỉ với 1 cây lược 2 tầng #hackmatnho",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Đỉnh cao hack mặt nhỏ luôn nha em ơi! Mấy chị mặt tròn chỉ cần nâng đỉnh đầu cao thêm hai phân là tổng thể gương mặt thon gọn thanh thoát hơn hẳn.",
                    "clips": [(_s("V125_C1"), 0.0), (_s("V125_C2"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Cầm lược hai tầng đẩy nhẹ chân tóc đỉnh đầu với hai bên thái dương năm giây thôi, không cần kẹp nhiệt làm hư tóc mà độ phồng giữ rất tự nhiên.",
                    "clips": [(_s("V069_C1"), 0.0), (_s("V069_C2"), 0.0), (_s("V053_C5"), 0.0)],
                    "overlays": [(0.0, 3.6, "Nâng đỉnh đầu cao · Không cần máy kẹp nhiệt", False)],
                },
                {
                    "beat": 3, "max_dur": 5.0,
                    "spoken_vi": "Giá chỉ vài chục ngàn ngay giỏ hàng góc trái đang giảm -50%, thử ngay đi em!",
                    "clips": [(_s("V069_C5"), 0.0)],
                    "overlays": [(0.0, 5.4, "Giá ưu đãi -50% ngay giỏ hàng góc trái", False)],
                },
            ],
        },
        # 11 — Can it be washed with water? (Soft BGM · Chị Hà)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P06_V3_11_CMT_WASHABLE_CLEAN",
            "persona_id": "vn_hanoi_reviewer", "bgm_mood": "slow_soft",
            "comment_text": "Lược nhựa trong này dùng lâu bám dầu có rửa nước sạch được không ạ?",
            "title_vi": "Lược phồng 2 tầng nhựa trong cao cấp rửa nước sạch tinh trong 5 giây, bền đẹp không bong tróc #lamdep",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Rửa nước thoải mái luôn bạn nha! Thân lược đúc nhựa trong suốt dày dặn, không có đệm khí giữ nước nên xả nước xà phòng vẩy khô là sạch bóng không sợ mốc.",
                    "clips": [(_s("V112_C3"), 0.0), (_s("V069_C6"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Đầu răng bi tròn mềm dẻo chải rất êm da đầu, vừa gỡ rối tóc vừa tạo độ phồng chân tóc bồng bềnh cả ngày.",
                    "clips": [(_s("V053_C2"), 0.0), (_s("V053_C3"), 0.0), (_s("V112_C6"), 0.0)],
                    "overlays": [(0.0, 3.6, "Dễ rửa sạch · Không đệm khí giữ nước mốc", False)],
                },
                {
                    "beat": 3, "max_dur": 4.8,
                    "spoken_vi": "Mình để sẵn link combo hai cây siêu hời ở giỏ hàng góc trái nhé!",
                    "clips": [(_s("V053_C1"), 0.0)],
                    "overlays": [(0.0, 5.2, "Combo 2 cây siêu hời · Giỏ hàng góc trái", False)],
                },
            ],
        },
        # 12 — Safe for kids / postpartum thinning hair (Dry voice · Chị Lan)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P06_V3_12_CMT_POSTPARTUM_THIN",
            "persona_id": "vn_saigon_mom", "bgm_mood": "none",
            "comment_user": "mebim_su", "avatar_rgb": (59, 130, 246),
            "comment_text": "Sau sinh tóc rụng mỏng dính lộ da đầu chải cây này có đỡ mỏng hơn không chị?",
            "title_vi": "Mẹ bỉm sau sinh tóc mỏng lộ ngôi nhất định phải thử cây lược 2 tầng nâng phồng chân tóc này #mebim",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Rất đồng cảm với các mẹ sau sinh luôn nè! Tóc mỏng dính lộ đường ngôi nhìn mất tự tin lắm, mẹ dùng cây lược hai tầng này đẩy nhẹ chân tóc lên coi khác hẳn liền.",
                    "clips": [(_s("V112_C2"), 0.0), (_s("V069_C1"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Răng đầu bi tròn mềm êm không làm rụng thêm tóc mà nâng chân tóc tơi phồng tự nhiên, che khéo đường ngôi thưa trông dày dặn hơn hẳn.",
                    "clips": [(_s("V053_C2"), 0.0), (_s("V125_C2"), 0.0)],
                    "overlays": [(0.0, 3.6, "Che khéo đường ngôi thưa · Êm da đầu không rụng", False)],
                },
                {
                    "beat": 3, "max_dur": 5.0,
                    "spoken_vi": "Mẹ bấm giỏ hàng góc trái chốt ngay đang có ưu đãi -50% nha!",
                    "clips": [(_s("V125_C6"), 0.0)],
                    "overlays": [(0.0, 5.4, "Ưu đãi -50% ngay giỏ hàng góc trái", False)],
                },
            ],
        },

        # GROUP B (4): RAW NATIVE UGC (2 ZERO-TEXT + 2 MINIMAL OUTLINED)
        # 13 — PURE ZERO-TEXT RAW UGC: 3-Second Crown Lift Shock (Dry voice · Minh Anh)
        {
            "kind": "v3_native", "style_mode": "raw_native",
            "vid_id": "P06_V3_13_RAW_ZERO_TEXT_LIFT",
            "persona_id": "vn_genz_beauty", "bgm_mood": "none",
            "title_vi": "Không máy sấy không gôm xịt: Chỉ chải 3 giây bằng lược 2 tầng đỉnh đầu phồng bồng bềnh thấy rõ #tocdep",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.6,
                    "spoken_vi": "Mấy bà coi phép màu chỉ trong ba giây nè! Đỉnh đầu đang xẹp lép chỉ cần đưa cây lược hai tầng này luồn sát chân tóc kéo ngược lên một cái.",
                    "clips": [(_s("V125_C1"), 0.0), (_s("V125_C4"), 0.0)],
                    "overlays": [],  # PURE ZERO-TEXT RAW UGC!
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Trời ơi nhìn đỉnh đầu nó cao phồng tơi tự nhiên chưa nè, không cứng đơ như xịt gôm mà mặt nhìn nhỏ gọn hẳn luôn á!",
                    "clips": [(_s("V125_C2"), 0.0), (_s("V125_C5"), 0.0)],
                    "overlays": [],
                },
                {
                    "beat": 3, "max_dur": 4.8,
                    "spoken_vi": "Link chuẩn đang giảm -50% mình để ngay giỏ hàng góc trái nha mấy bà!",
                    "clips": [(_s("V125_C6"), 0.0)],
                    "overlays": [],
                },
            ],
        },
        # 14 — PURE ZERO-TEXT RAW UGC: Side Bangs & Real Comb Close-Up (Dry voice · Chị Hà)
        {
            "kind": "v3_native", "style_mode": "raw_native",
            "vid_id": "P06_V3_14_RAW_ZERO_TEXT_BANGS",
            "persona_id": "vn_hanoi_reviewer", "bgm_mood": "none",
            "title_vi": "Quay mộc test lược phồng 2 tầng màu trà khói: Gẩy mái bay 5 giây bồng bềnh, bỏ vừa túi mini #review",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.6,
                    "spoken_vi": "Mới tậu được cây lược màu trà khói trong suốt nhìn mê quá phải quay test liền cho mấy chị coi! Răng hai tầng đầu bi tròn chải êm lắm.",
                    "clips": [(_s("V112_C3"), 0.0), (_s("V112_C4"), 0.0)],
                    "overlays": [],  # PURE ZERO-TEXT RAW UGC!
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Chải nhẹ phần mái với hai bên đỉnh đầu là tóc tơi phồng tự nhiên, xài xong bỏ gọn vô túi xách nhỏ đi đâu cũng đem theo được.",
                    "clips": [(_s("V112_C6"), 0.0), (_s("V112_C5"), 0.0)],
                    "overlays": [],
                },
                {
                    "beat": 3, "max_dur": 4.8,
                    "spoken_vi": "Đang ưu đãi -50% ở góc trái, mấy chị mua combo hai cây lợi hơn nhiều nha!",
                    "clips": [(_s("V112_C1"), 0.0)],
                    "overlays": [],
                },
            ],
        },
        # 15 — Minimal Outlined Native: 18s Fast Before-After Proof (Dry voice · Bé My)
        {
            "kind": "v3_native", "style_mode": "raw_native",
            "vid_id": "P06_V3_15_RAW_SHORT_18S",
            "persona_id": "vn_saigon_bestie", "bgm_mood": "none",
            "title_vi": "18 giây biến tóc xẹp thành tóc phồng bồng bềnh chuẩn gái Hàn — không cần kẹp nhiệt #lamdep",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.0,
                    "spoken_vi": "Tóc xẹp bết cứ lùa cây lược hai tầng này vô chân tóc đẩy nhẹ ba giây coi khác liền nè mấy bà!",
                    "clips": [(_s("V053_C3"), 0.0), (_s("V053_C4"), 0.0)],
                    "overlays": [(0.0, 3.2, "Lùa chân tóc 3 giây · Phồng bồng bềnh liền!", False)],
                },
                {
                    "beat": 2, "max_dur": 6.0,
                    "spoken_vi": "Tơi chân tóc tự nhiên, đầu răng bi tròn siêu êm không giật tóc, nhìn tóc dày gấp đôi!",
                    "clips": [(_s("V053_C5"), 0.0), (_s("V069_C3"), 0.0)],
                    "overlays": [(0.0, 3.2, "Không cần máy sấy · Nhìn tóc dày tự nhiên", False)],
                },
                {
                    "beat": 3, "max_dur": 4.6,
                    "spoken_vi": "Chốt ngay combo hai cây giảm -50% ở giỏ hàng góc trái nha mấy bà!",
                    "clips": [(_s("V053_C1"), 0.0)],
                    "overlays": [(0.0, 5.0, "Combo 2 cây giảm -50% góc trái", False)],
                },
            ],
        },
        # 16 — Minimal Outlined Native: Daily Desk & Vanity Essential (Dry voice · Chị Lan)
        {
            "kind": "v3_native", "style_mode": "raw_native",
            "vid_id": "P06_V3_16_RAW_DAILY_VANITY",
            "persona_id": "vn_saigon_mom", "bgm_mood": "none",
            "title_vi": "Cây lược nhỏ trên bàn trang điểm mà sáng nào mình cũng dùng — chải phồng đỉnh đầu cực nhanh #beauty",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Sáng ngủ dậy vội đi làm không kịp sấy tạo kiểu cứ lấy cây lược hai tầng này chải ngược chân tóc hai bên ngôi là xong đẹp liền mấy chị!",
                    "clips": [(_s("V069_C1"), 0.0), (_s("V069_C2"), 0.0)],
                    "overlays": [(0.0, 3.4, "Sáng vội đi làm chỉ cần 5 giây chải phồng tóc", False)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Tóc tơi mượt tự nhiên không bị bết dính, thân lược nhựa trong màu khói cầm nhẹ tay mà bền lắm luôn.",
                    "clips": [(_s("V069_C3"), 0.0), (_s("V069_C4"), 0.0)],
                    "overlays": [(0.0, 3.6, "Tơi mượt cả ngày · Nhựa trong màu khói siêu sang", False)],
                },
                {
                    "beat": 3, "max_dur": 4.8,
                    "spoken_vi": "Bấm giỏ hàng góc trái chốt ngay một đôi để nhà và công ty nha mấy chị!",
                    "clips": [(_s("V069_C5"), 0.0)],
                    "overlays": [(0.0, 5.2, "Combo 2 cây giảm -50% ngay góc trái", False)],
                },
            ],
        },

        # GROUP C (3): SCENARIO NATIVE PLANTING
        # 17 — Morning Commute Touch-Up Story (Soft BGM · Minh Anh)
        {
            "kind": "v3_native", "style_mode": "scenario_native",
            "vid_id": "P06_V3_17_SCENARIO_COMMUTE",
            "persona_id": "vn_genz_beauty", "bgm_mood": "upbeat_light",
            "title_vi": "Bí kíp tháo nón bảo hiểm tóc vẫn bồng bềnh chuẩn gái Hàn: Luôn thủ sẵn cây lược 2 tầng trong túi #xemay",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Nỗi khổ chung của chị em Việt Nam đi xe máy: ở nhà sấy tóc đẹp bao nhiêu tháo mũ bảo hiểm ra xẹp lép bấy nhiêu! Từ lúc bỏ túi cây lược này đỡ hẳn luôn.",
                    "clips": [(_s("V112_C5"), 0.0), (_s("V112_C2"), 0.0)],
                    "overlays": [(0.0, 3.4, "Tháo mũ bảo hiểm tóc xẹp? Cứu trong 5 giây!", False)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Vào tới công ty rút ra gẩy nhẹ chân mái với đỉnh đầu năm giây là tóc bồng bềnh như vừa bước từ tiệm ra!",
                    "clips": [(_s("V112_C4"), 0.0), (_s("V125_C2"), 0.0)],
                    "overlays": [(0.0, 3.6, "Gẩy nhẹ chân tóc phồng đẹp như vừa sấy", False)],
                },
                {
                    "beat": 3, "max_dur": 4.8,
                    "spoken_vi": "Chốt combo hai cây siêu hời ngay giỏ hàng góc trái đang giảm -50% nha mấy bà!",
                    "clips": [(_s("V125_C6"), 0.0)],
                    "overlays": [(0.0, 5.2, "Combo 2 cây giảm -50% góc trái", False)],
                },
            ],
        },
        # 18 — Photo / Selfie Ready Hack (Soft BGM · Bé My)
        {
            "kind": "v3_native", "style_mode": "scenario_native",
            "vid_id": "P06_V3_18_SCENARIO_PHOTO_READY",
            "persona_id": "vn_saigon_bestie", "bgm_mood": "home_soft",
            "title_vi": "Trước khi chụp hình chỉ cần chải ngược chân tóc 3 giây bằng lược 2 tầng là lên ảnh xinh gấp đôi #chuphinh",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Mấy bà đi cà phê chụp ảnh nhớ thủ sẵn cây lược phồng hai tầng này nha! Đỉnh đầu cao phồng lên một xíu là chụp góc nào mặt cũng thon gọn ăn ảnh hơn hẳn.",
                    "clips": [(_s("V125_C3"), 0.0), (_s("V125_C4"), 0.0)],
                    "overlays": [(0.0, 3.4, "Tip chụp hình xinh hơn: Nâng phồng đỉnh đầu 3 giây", False)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Răng hai tầng đầu bi tròn vừa gỡ rối tóc bay gió vừa tạo độ phồng tự nhiên cực mềm mượt.",
                    "clips": [(_s("V053_C2"), 0.0), (_s("V125_C5"), 0.0)],
                    "overlays": [(0.0, 3.6, "Gỡ rối mượt tóc + tạo phồng siêu tự nhiên", False)],
                },
                {
                    "beat": 3, "max_dur": 4.8,
                    "spoken_vi": "Rẻ xỉu mà dùng mỗi ngày, bấm giỏ hàng góc trái chốt deal -50% liền tay nha!",
                    "clips": [(_s("V112_C1"), 0.0)],
                    "overlays": [(0.0, 5.2, "Deal -50% ngay giỏ hàng góc trái", False)],
                },
            ],
        },
        # 19 — No Heat Damage vs Crimping Iron (Dry voice · Chị Hà)
        {
            "kind": "v3_native", "style_mode": "scenario_native",
            "vid_id": "P06_V3_19_SCENARIO_NO_HEAT",
            "persona_id": "vn_hanoi_reviewer", "bgm_mood": "none",
            "title_vi": "Bỏ máy bấm phồng nhiệt làm cháy khô tóc đi! Chải lược 2 tầng tự nhiên an toàn mỗi ngày #duongtoc",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Bấm phồng chân tóc bằng máy nhiệt nhiều tóc dễ khô xơ chẻ ngọn lắm mấy chị ơi! Giờ mình chuyển hẳn sang chải phồng bằng lược hai tầng an toàn không hại tóc.",
                    "clips": [(_s("V053_C6"), 0.0), (_s("V053_C3"), 0.0)],
                    "overlays": [(0.0, 3.5, "Phồng chân tóc tự nhiên · Không cần bấm nhiệt hại tóc", False)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Hai tầng răng so le nâng nhẹ từng lớp tóc sát gốc giúp đỉnh đầu bồng bềnh tự nhiên mà sợi tóc vẫn mềm mượt bóng khỏe.",
                    "clips": [(_s("V069_C6"), 0.0), (_s("V053_C5"), 0.0)],
                    "overlays": [(0.0, 3.6, "Tóc mềm mượt bồng bềnh · Dùng an toàn mỗi ngày", False)],
                },
                {
                    "beat": 3, "max_dur": 4.8,
                    "spoken_vi": "Link chính hãng màu trà khói siêu đẹp ở giỏ hàng góc trái đang giảm -50% nha!",
                    "clips": [(_s("V069_C5"), 0.0)],
                    "overlays": [(0.0, 5.2, "Giỏ hàng góc trái ưu đãi -50%", False)],
                },
            ],
        },

        # GROUP D (STRICT MAX 1 VIDEO PER SKU!): Single Store-A B2 Teal Card
        # 20 — SINGLE Store-A B2 Card (Bé My)
        {
            "kind": "f4_b2",
            "vid_id": "P06_V3_20_F4_TEAL_SINGLE",
            "persona_id": "vn_saigon_bestie",
            "bgm_mood": "upbeat_light",
            "headline": "CHẢI 3 GIÂY PHỒNG ĐỈNH ĐẦU!",
            "selling_point": "Răng 2 tầng đầu bi tròn · Hack mặt thon không cần máy sấy",
            "price_line": "NHỎ GỌN BỎ TÚI · COMBO 2 CÂY SALE -50%",
            "bg_rgb": (10, 128, 122),
            "title_vi": "Lược tạo phồng chân tóc 2 tầng màu trà khói — chải 3 giây phồng đỉnh đầu gọn mặt, bỏ vừa túi mini #tocdep",
            "narration_blocks": [
                (1, 5.5, "Tóc xẹp bết sau khi đội nón bảo hiểm cứ rút cây lược hai tầng này chải ba giây là phồng đẹp liền mấy bà!"),
                (2, 6.2, "Thiết kế răng hai tầng dài ngắn so le đầu bọc bi tròn siêu êm, vừa gỡ rối vừa nâng phồng đỉnh đầu không cần máy sấy."),
                (3, 5.4, "Nhìn mái tóc bồng bềnh tơi tự nhiên giúp gương mặt trông thon gọn hẳn, lại bỏ vừa túi xách mini cực tiện."),
                (4, 5.0, "Chốt liền combo hai cây một ở nhà một mang đi làm ngay giỏ hàng góc trái đang giảm -50%!"),
            ],
            "shot_clips": [
                (_s("V125_C1"), 0.0, 2.8, 0.44),
                (_s("V125_C4"), 0.0, 2.6, 0.44),
                (_s("V125_C2"), 0.0, 2.8, 0.44),
                (_s("V112_C3"), 0.0, 2.4, 0.44),
                (_s("V112_C4"), 0.0, 2.6, 0.44),
                (_s("V053_C3"), 0.0, 2.6, 0.44),
                (_s("V053_C5"), 0.0, 2.6, 0.44),
                (_s("V112_C5"), 0.0, 2.6, 0.44),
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
        build_batch_contact_overview(audit_sheets, AUDIT_DIR / "p06_v3_audit_overview.jpg")
    (AUDIT_DIR / "p06_v3_manifest.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== ALL {len(specs)} V3 NATIVE #06 VIDEOS READY FOR RULE #9 AUDIT ===", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
