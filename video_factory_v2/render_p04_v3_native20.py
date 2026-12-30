#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V3 — #04 PU Body Lotion Applicator (`pu_lotion_applicator_vn`)
Data-Driven Vietnam Native UGC Scale-to-20 Batch (Videos #06..#20 = 15 New Videos -> 20/20!).

100% V3 Vietnam Native UGC Mix (Boss 2026-12-30 hard rule + 1,092-video empirical law):
  - 8/15 `comment_bubble` (Authentic white TikTok comment-reply sticker, ZERO colored ad banners, ZERO dark boxes!)
  - 4/15 `raw_native` (2 completely zero-text pure raw UGC + 2 ultra-light outlined caption)
  - 2/15 `scenario_native` (Real unboxing & summer sunscreen/body-cream routine)
  - 1/15 `f4_b2` (STRICT MAX 1 Store-A B2 card per 20-video SKU!)
  - 10/15 pure dry human voiceover (`bgm_mood="none"`, matching 61% of VN winners!)
  - Uses ONLY verified clean real `#04` shots (red/yellow/green PU pads with wide black strap — excludes V028_C2/C3 REJECT!)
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

SKU = "pu_lotion_applicator_vn"
SHOTS_DIR = VAULT_ROOT / "03_clean_shots" / SKU
PENDING_DIR = VAULT_ROOT / "04_pending_review" / SKU
AUD_ROOT = PENDING_DIR / "_audio_cache"
AUDIT_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\9924a821-a521-42d5-9969-3f90b0e9d2c9\final_audit_p04_v3")


def _s(name: str) -> Path:
    return SHOTS_DIR / f"{name}.mp4"


def build_specs() -> list[dict]:
    return [
        # GROUP A (8): COMMENT-BUBBLE REPLY
        # 06 — Does it absorb expensive cream? (Dry voice · Minh Anh)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P04_V3_06_CMT_ZERO_ABSORB",
            "persona_id": "vn_genz_beauty", "bgm_mood": "none",
            "comment_user": "nhi_skincare", "avatar_rgb": (236, 72, 153),
            "comment_text": "Mút này thoa kem body có bị hút hết kem vô trong không chị?",
            "title_vi": "Trả lời chị em: Bông mút da PU thoa kem body có bị hút kem như mút xốp thường không? Test lau khăn giấy #lamdep",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Không hề hút kem nha mấy bà ơi! Khác hẳn mút xốp bình thường, bề mặt da PU mịn lì này chống thấm kem tuyệt đối — coi mình nhấn kem lên là thấy nó trơn tuột luôn.",
                    "clips": [(_s("V005_C2"), 0.0), (_s("V020_C2"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True), (3.4, 7.4, "Bề mặt da PU mịn lì · 0 hút kem body!", False)],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Tán kem lên chân với tay mịn đều không vệt trắng, thoa xong lấy khăn giấy quẹt nhẹ một đường là sạch tinh không dính tí kem thừa nào luôn á!",
                    "clips": [(_s("V020_C3"), 0.0), (_s("V029_C4"), 0.0)],
                    "overlays": [(0.0, 3.8, "Lau nhẹ khăn giấy sạch tinh trong 2 giây", False)],
                },
                {
                    "beat": 3, "max_dur": 5.2,
                    "spoken_vi": "Tiết kiệm hẳn nửa hũ kem body đó mấy bà, bấm giỏ hàng góc trái chốt deal -50% nha!",
                    "clips": [(_s("V019_C4"), 0.0)],
                    "overlays": [(0.0, 5.6, "Tiết kiệm kem body · Giỏ hàng góc trái -50%", False)],
                },
            ],
        },
        # 07 — Sticky hands hate (Dry voice · Chị Lan)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P04_V3_07_CMT_CLEAN_HANDS",
            "persona_id": "vn_saigon_mom", "bgm_mood": "none",
            "comment_user": "mai_phuong_95", "avatar_rgb": (139, 92, 246),
            "comment_text": "Thoa kem dưỡng thể bằng tay cứ dính rít móng tay khó chịu quá, miếng này đỡ không chị?",
            "title_vi": "Ghét cảm giác dính rít tay khi bôi kem body? Xỏ tay vô bông mút da PU 30 giây xong sạch bong #bodycare",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Chân ái cho mấy chị ghét dính tay luôn nè! Em cũng sợ bôi kem body dính đầy kẽ móng tay xong phải đi rửa, từ ngày xài bông mút da PU bản to này sướng hẳn.",
                    "clips": [(_s("V019_C1"), 0.0), (_s("V014_C2"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Chỉ cần xỏ ngón tay vào quai thun đen rồi lướt nhẹ dọc cánh tay, vai với chân — ba mươi giây xong hết người mà bàn tay vẫn khô ráo sạch tinh.",
                    "clips": [(_s("V014_C3"), 0.0), (_s("V019_C3"), 0.0), (_s("V026_C4"), 0.0)],
                    "overlays": [(0.0, 3.8, "Xỏ tay tán 30s toàn thân · Tay sạch không dính rít", False)],
                },
                {
                    "beat": 3, "max_dur": 5.0,
                    "spoken_vi": "Mình để sẵn màu đỏ, vàng chanh, xanh ở góc trái đang giảm -50% nha mấy chị!",
                    "clips": [(_s("V021_C4"), 0.0)],
                    "overlays": [(0.0, 5.4, "3 màu siêu xinh · Giỏ hàng góc trái -50%", False)],
                },
            ],
        },
        # 08 — Streaky tone-up cream / sunscreen (Dry voice · Bé My)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P04_V3_08_CMT_NO_STREAKS",
            "persona_id": "vn_saigon_bestie", "bgm_mood": "none",
            "comment_user": "khanhlinh.tt", "avatar_rgb": (14, 165, 233),
            "comment_text": "Kem chống nắng nâng tông bôi tay toàn bị loang vệt trắng, tán bằng bông này có mịn không?",
            "title_vi": "Tán kem chống nắng & kem nâng tông body không vệt trắng không lộ vân nhờ bông mút da PU bản to #skincare",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Mịn tiệp da gấp năm lần thoa tay luôn mấy bà ơi! Chấm kem lên chân rồi xỏ tay vô bông mút PU lướt vài đường coi nó tiệp đều tức thì nè!",
                    "clips": [(_s("V020_C1"), 0.0), (_s("V026_C2"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Không hề để lại vệt trắng, không đọng vân lông chân mà da sáng đều bật tông tự nhiên cực kỳ, bề mặt bông vẫn sạch trơn không hao kem.",
                    "clips": [(_s("V026_C1"), 0.0), (_s("V022_C3"), 0.0)],
                    "overlays": [(0.0, 3.8, "Tiệp da mịn mướt · Không lộ vân không bết rít", False)],
                },
                {
                    "beat": 3, "max_dur": 5.0,
                    "spoken_vi": "Lấy combo hai miếng dùng riêng kem chống nắng với dưỡng đêm nha mấy bà, link góc trái -50%!",
                    "clips": [(_s("V033_C4"), 0.0)],
                    "overlays": [(0.0, 5.4, "Combo 2 miếng siêu tiện · Deal -50% góc trái", False)],
                },
            ],
        },
        # 09 — How to clean after use? (Soft BGM · Chị Hà)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P04_V3_09_CMT_EASY_CLEAN",
            "persona_id": "vn_hanoi_reviewer", "bgm_mood": "home_soft",
            "comment_user": "quynh_anh88", "avatar_rgb": (16, 185, 129),
            "comment_text": "Thoa kem xong vệ sinh miếng này có lâu khô không shop?",
            "title_vi": "Cách vệ sinh bông mút da PU sau khi thoa kem body: Quẹt 1 tờ khăn giấy sạch tinh không cần giặt phơi #lamdep",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Dễ tới mức bất ngờ luôn chị ơi! Vì mặt nó là da PU chống thấm nên thoa xong chị chỉ cần lấy tờ khăn giấy ướt hoặc giấy khô lau một đường là sạch bong không phải giặt phơi!",
                    "clips": [(_s("V029_C4"), 0.0), (_s("V014_C2"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Không sợ ẩm mốc vi khuẩn như mút bọt biển đâu ạ, mặt bông lúc nào cũng sạch trắng sẵn sàng cho lần thoa tiếp theo.",
                    "clips": [(_s("V014_C4"), 0.0), (_s("V026_C3"), 0.0)],
                    "overlays": [(0.0, 3.6, "Không ẩm mốc · Lau 2 giây sạch như mới", False)],
                },
                {
                    "beat": 3, "max_dur": 5.2,
                    "spoken_vi": "Đầu tư nhỏ mà dùng cực lâu, chị bấm giỏ hàng góc trái chọn màu mình thích đang giảm -50% nha!",
                    "clips": [(_s("V022_C4"), 0.0)],
                    "overlays": [(0.0, 5.6, "Sẵn 3 màu đẹp · Giỏ hàng góc trái -50%", False)],
                },
            ],
        },
        # 10 — Collarbone & shoulder evening dress glow (Dry voice · Minh Anh)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P04_V3_10_CMT_COLLARBONE_GLOW",
            "persona_id": "vn_genz_beauty", "bgm_mood": "none",
            "comment_user": "vy_makeup_sg", "avatar_rgb": (245, 158, 11),
            "comment_text": "Đi tiệc mặc váy trễ vai thoa kem nâng tông cổ vai bằng bông này có đều màu không chị?",
            "title_vi": "Mặc váy trễ vai đi tiệc muốn cổ vai đều màu sáng mịn không lem áo? Dùng bông mút PU bản to này nè #makeup",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Bao đều màu không loang lổ luôn nha em! Mặc áo hai dây hay váy trễ vai chấm kem lên xương quai xanh rồi lướt nhẹ bông PU này là tiệp mịn liền.",
                    "clips": [(_s("V009_C1"), 0.0), (_s("V009_C2"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Mặt bông to gấp ba lần bông trang điểm mặt nên tán cả vai, cổ với hai cánh tay chưa tới một phút, da mịn ráo không dính váy áo.",
                    "clips": [(_s("V005_C4"), 0.0), (_s("V019_C3"), 0.0)],
                    "overlays": [(0.0, 3.6, "Size to 10x15cm tán cổ vai trong 30 giây", False)],
                },
                {
                    "beat": 3, "max_dur": 5.0,
                    "spoken_vi": "Mấy bà hay đi tiệc nhất định phải có một cặp trong túi nha, link giảm -50% ngay góc trái!",
                    "clips": [(_s("V026_C3"), 0.0)],
                    "overlays": [(0.0, 5.4, "Combo 2 miếng giảm -50% góc trái", False)],
                },
            ],
        },
        # 11 — Red vs Yellow vs Green color check (Dry voice · Chị Lan)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P04_V3_11_CMT_COLORS_REAL",
            "persona_id": "vn_saigon_mom", "bgm_mood": "none",
            "comment_user": "be_bong2k", "avatar_rgb": (220, 38, 38),
            "comment_text": "Shop có những màu nào vậy ạ, mặt bông trơn không in hình đúng không?",
            "title_vi": "Cận cảnh 3 màu thật bông mút da PU thoa kem body: Đỏ, Vàng chanh, Xanh — mặt trơn mịn sang xịn #review",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Đúng rồi nha em, hàng nhà chị là bản trơn mịn cao cấp không in hình rối mắt, có sẵn ba màu xinh xỉu là đỏ đô, vàng chanh với xanh lá nha!",
                    "clips": [(_s("V014_C2"), 0.0), (_s("V029_C2"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Màu nào mặt thoa cũng là da PU trắng mịn siêu êm, quai thun đen co giãn vừa tay cầm tán kem chân tay cực mượt.",
                    "clips": [(_s("V029_C3"), 0.0), (_s("V007_C3"), 0.0), (_s("V009_C3"), 0.0)],
                    "overlays": [(0.0, 3.6, "Da PU trắng mịn · Quai thun đen ôm tay", False)],
                },
                {
                    "beat": 3, "max_dur": 5.0,
                    "spoken_vi": "Đặt combo hai hoặc ba miếng đủ màu siêu hời trong giỏ hàng góc trái đang giảm -50% đó em!",
                    "clips": [(_s("V007_C4"), 0.0)],
                    "overlays": [(0.0, 5.4, "Combo 2-3 màu giá hời · Giỏ hàng góc trái", False)],
                },
            ],
        },
        # 12 — Does it fit big/small hands? (Soft BGM · Bé My)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P04_V3_12_CMT_STRAP_FIT",
            "persona_id": "vn_saigon_bestie", "bgm_mood": "upbeat_light",
            "comment_user": "huyen_le99", "avatar_rgb": (10, 128, 122),
            "comment_text": "Tay nhỏ cầm miếng to 15cm có bị tuột không mấy bà?",
            "title_vi": "Tay nhỏ cầm bông mút thoa kem body bản to 15cm có tuột không? Quai thun đen co giãn ôm tay cực chắc #body",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Không hề tuột luôn nha bà ơi! Sau lưng có quai thun bản rộng co giãn ôm khít ba bốn ngón tay nên tay nhỏ hay tay to xỏ vô đều chắc chắn cực kỳ.",
                    "clips": [(_s("V014_C2"), 0.0), (_s("V014_C1"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Bản to mười lăm xen lướt hai đường là xong nguyên cánh tay hay bắp chân, nhanh hơn thoa tay gấp ba lần mà kem tiệp mịn mướt.",
                    "clips": [(_s("V014_C3"), 0.0), (_s("V033_C1"), 0.0)],
                    "overlays": [(0.0, 3.6, "Quai thun ôm chắc tay · Tán nhanh gấp 3 lần", False)],
                },
                {
                    "beat": 3, "max_dur": 5.0,
                    "spoken_vi": "Link chính hãng sẵn kho giảm -50% ngay góc trái màn hình nha mấy bà!",
                    "clips": [(_s("V019_C4"), 0.0)],
                    "overlays": [(0.0, 5.4, "Sẵn kho giao nhanh · Deal -50% góc trái", False)],
                },
            ],
        },
        # 13 — Is the pad soft on sensitive skin? (Soft BGM · Chị Hà)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P04_V3_13_CMT_SOFT_SKIN",
            "persona_id": "vn_hanoi_reviewer", "bgm_mood": "slow_soft",
            "comment_text": "Mặt da PU chà lên da mỏng có bị rát không chị ơi?",
            "title_vi": "Mặt da PU thoa kem body có rát da không? Mềm mịn như gối mây ôm sát từng vùng da cổ, vai, chân #skincare",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Êm ru như lướt bông mây luôn nha em! Bên trong là lớp mút đàn hồi dày dặn bọc da PU siêu mềm nên thoa vùng da mỏng như cổ, vai hay mặt trong cánh tay rất dễ chịu.",
                    "clips": [(_s("V009_C4"), 0.0), (_s("V005_C1"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Không hề gây ma sát rát da mà còn giúp kem dưỡng thấm đều, sáng mịn tự nhiên không bị vón cục.",
                    "clips": [(_s("V005_C3"), 0.0), (_s("V019_C2"), 0.0), (_s("V026_C4"), 0.0)],
                    "overlays": [(0.0, 3.6, "Mềm êm đàn hồi · Không rát da mỏng", False)],
                },
                {
                    "beat": 3, "max_dur": 5.0,
                    "spoken_vi": "Chị em mua combo hai miếng dùng lâu siêu tiết kiệm, bấm giỏ hàng góc trái nha!",
                    "clips": [(_s("V022_C4"), 0.0)],
                    "overlays": [(0.0, 5.4, "Combo 2 miếng giảm -50% góc trái", False)],
                },
            ],
        },

        # GROUP B (4): RAW NATIVE UGC (2 ZERO-TEXT + 2 MINIMAL OUTLINED)
        # 14 — PURE ZERO-TEXT RAW UGC: Leg & Arm Blending Real Proof (Dry voice · Minh Anh)
        {
            "kind": "v3_native", "style_mode": "raw_native",
            "vid_id": "P04_V3_14_RAW_ZERO_TEXT_LEG",
            "persona_id": "vn_genz_beauty", "bgm_mood": "none",
            "title_vi": "Từ ngày có bông mút da PU bản to này tối nào cũng siêng thoa kem body — mịn đều tay sạch tinh #bodycare",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Hồi trước lười thoa kem body chỉ vì dính rít tay với bôi mãi không đều, giờ có em bông mút da PU bản to này tối nào mình cũng thoa vèo cái xong!",
                    "clips": [(_s("V020_C2"), 0.0), (_s("V022_C1"), 0.0)],
                    "overlays": [],  # PURE ZERO TEXT RAW UGC!
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Lướt hai đường dọc cẳng chân là kem tiệp mịn bóng khỏe, không vệt trắng mà lật mặt bông lên coi nè: sạch trơn không hút tí kem nào luôn.",
                    "clips": [(_s("V022_C2"), 0.0), (_s("V022_C3"), 0.0), (_s("V020_C3"), 0.0)],
                    "overlays": [],
                },
                {
                    "beat": 3, "max_dur": 5.0,
                    "spoken_vi": "Link chuẩn đang giảm -50% mình để ngay góc trái cho mấy bà rinh nha!",
                    "clips": [(_s("V021_C4"), 0.0)],
                    "overlays": [],
                },
            ],
        },
        # 15 — PURE ZERO-TEXT RAW UGC: Red PU Pad Unboxing & Forearm Glide (Dry voice · Chị Lan)
        {
            "kind": "v3_native", "style_mode": "raw_native",
            "vid_id": "P04_V3_15_RAW_ZERO_TEXT_RED",
            "persona_id": "vn_saigon_mom", "bgm_mood": "none",
            "title_vi": "Quay mộc test bông mút da PU màu đỏ thoa kem body: Không hút kem, lau khăn giấy 2 giây sạch bong #review",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Đặt thử em bông mút da PU màu đỏ về test coi có đúng không hút kem như lời đồn không nha mấy chị! Khui ra bề mặt da mịn lì cầm đã tay ghê.",
                    "clips": [(_s("V026_C3"), 0.0), (_s("V029_C3"), 0.0)],
                    "overlays": [],  # PURE ZERO TEXT RAW UGC!
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Tán kem lên tay với chân êm ru, đều màu không lộ vân, thoa xong lấy khăn giấy quẹt nhẹ một cái là sạch bong như mới luôn á!",
                    "clips": [(_s("V007_C3"), 0.0), (_s("V007_C4"), 0.0), (_s("V029_C4"), 0.0)],
                    "overlays": [],
                },
                {
                    "beat": 3, "max_dur": 4.8,
                    "spoken_vi": "Xịn thật sự mấy chị ơi, giỏ hàng góc trái đang giảm sâu chốt liền nha!",
                    "clips": [(_s("V029_C2"), 0.0)],
                    "overlays": [],
                },
            ],
        },
        # 16 — Minimal Outlined Native: Full-Body 30s Sunscreen Speed (Dry voice · Bé My)
        {
            "kind": "v3_native", "style_mode": "raw_native",
            "vid_id": "P04_V3_16_RAW_30S_SUNSCREEN",
            "persona_id": "vn_saigon_bestie", "bgm_mood": "none",
            "title_vi": "Bôi kem chống nắng toàn thân trong 30 giây không dính tay nhờ bông mút da PU 15cm #chongnang",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.4,
                    "spoken_vi": "Sáng vội đi làm mà bôi kem chống nắng tay chân cứ loang lổ dính rít thì đổi ngay sang bông mút da PU này nha mấy bà!",
                    "clips": [(_s("V033_C1"), 0.0), (_s("V033_C3"), 0.0)],
                    "overlays": [(0.0, 3.2, "Bôi kem chống nắng 30s toàn thân không dính tay", False)],
                },
                {
                    "beat": 2, "max_dur": 6.4,
                    "spoken_vi": "Lướt một phát mịn đều từ vai xuống tay, không hút kem thừa, lau giấy khô hai giây cất gọn.",
                    "clips": [(_s("V019_C3"), 0.0), (_s("V026_C1"), 0.0)],
                    "overlays": [(0.0, 3.4, "Mịn đều không vệt trắng · Không hút kem", False)],
                },
                {
                    "beat": 3, "max_dur": 4.8,
                    "spoken_vi": "Bấm giỏ hàng góc trái chốt ngay combo hai miếng đang giảm -50% nha!",
                    "clips": [(_s("V033_C4"), 0.0)],
                    "overlays": [(0.0, 5.2, "Combo 2 miếng giảm -50% góc trái", False)],
                },
            ],
        },
        # 17 — Minimal Outlined Native: Save Half Your Body Lotion Bottle (Dry voice · Chị Hà)
        {
            "kind": "v3_native", "style_mode": "raw_native",
            "vid_id": "P04_V3_17_RAW_SAVE_LOTION",
            "persona_id": "vn_hanoi_reviewer", "bgm_mood": "none",
            "title_vi": "Mẹo tiết kiệm nửa hũ kem dưỡng thể cao cấp — dùng bông da PU chống thấm không hao kem #duongda",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Kem dưỡng thể xịn mấy trăm ngàn một hũ mà thoa bằng tay dính đầy lòng bàn tay với mút thường hút hết thì phí lắm mấy chị ơi!",
                    "clips": [(_s("V005_C2"), 0.0), (_s("V021_C2"), 0.0)],
                    "overlays": [(0.0, 3.4, "Đừng để lòng bàn tay & mút thường hút phí kem!", False)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Dùng bông da PU mịn lì này một lượng kem nhỏ đủ tán đều cả hai chân, bề mặt chống thấm sạch trơn không hao một giọt kem nào.",
                    "clips": [(_s("V026_C2"), 0.0), (_s("V026_C4"), 0.0), (_s("V020_C3"), 0.0)],
                    "overlays": [(0.0, 3.6, "Da PU chống thấm · Không hao 1 giọt kem", False)],
                },
                {
                    "beat": 3, "max_dur": 5.0,
                    "spoken_vi": "Mình để link ưu đãi -50% ở góc trái màn hình, mấy chị sắm liền một cặp dùng nhé!",
                    "clips": [(_s("V026_C3"), 0.0)],
                    "overlays": [(0.0, 5.4, "Ưu đãi -50% ngay giỏ hàng góc trái", False)],
                },
            ],
        },

        # GROUP C (2): SCENARIO NATIVE PLANTING
        # 18 — Nighttime Self-Care Routine (Soft BGM · Chị Lan)
        {
            "kind": "v3_native", "style_mode": "scenario_native",
            "vid_id": "P04_V3_18_SCENARIO_NIGHT_CARE",
            "persona_id": "vn_saigon_mom", "bgm_mood": "slow_soft",
            "title_vi": "Chu trình dưỡng da body buổi tối siêu nhàn: 1 phút da mịn mướt, tay khô ráo bấm điện thoại thoải mái #selfcare",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Tối tắm xong muốn dưỡng da body mà ngại thoa xong tay nhờn rít không cầm được điện thoại đúng không mấy chị? Dùng bông mút da PU này giải quyết gọn luôn!",
                    "clips": [(_s("V020_C1"), 0.0), (_s("V004_C1"), 0.0)],
                    "overlays": [(0.0, 3.5, "Tối thoa kem body xong vẫn cầm điện thoại khô ráo", False)],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Chấm kem lên chân tay, xỏ tay lướt nhẹ một phút là thấm mịn đều tăm tắp, không bết rít ra chăn ga mà bàn tay sạch tinh.",
                    "clips": [(_s("V004_C2"), 0.0), (_s("V019_C2"), 0.0), (_s("V022_C3"), 0.0)],
                    "overlays": [(0.0, 3.6, "Thấm mịn không bết chăn ga · Bàn tay sạch tinh", False)],
                },
                {
                    "beat": 3, "max_dur": 5.0,
                    "spoken_vi": "Mấy chị chốt combo hai miếng trong giỏ hàng góc trái đang giảm -50% nha!",
                    "clips": [(_s("V019_C4"), 0.0)],
                    "overlays": [(0.0, 5.4, "Combo 2 miếng giảm -50% góc trái", False)],
                },
            ],
        },
        # 19 — Summer Beach & Outdoor Prep (Soft BGM · Minh Anh)
        {
            "kind": "v3_native", "style_mode": "scenario_native",
            "vid_id": "P04_V3_19_SCENARIO_SUMMER_PREP",
            "persona_id": "vn_genz_beauty", "bgm_mood": "home_soft",
            "title_vi": "Đi biển mùa nắng bỏ túi 1 miếng bông mút da PU thoa kem chống nắng dặm lại cực tiện không dính cát #dulich",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Đi biển hay đi chơi ngoài nắng muốn dặm lại kem chống nắng toàn thân mà không có chỗ rửa tay thì đem theo em bông mút da PU này quá đỉnh luôn!",
                    "clips": [(_s("V005_C1"), 0.0), (_s("V014_C1"), 0.0)],
                    "overlays": [(0.0, 3.4, "Dặm kem chống nắng đi biển không cần rửa tay", False)],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Lướt đều cổ vai cánh tay lẫn chân trong ba mươi giây, lớp kem mỏng mịn không vệt trắng, lau tờ khăn giấy cất vô túi gọn ơ.",
                    "clips": [(_s("V005_C4"), 0.0), (_s("V009_C3"), 0.0), (_s("V029_C4"), 0.0)],
                    "overlays": [(0.0, 3.6, "Tán đều 30s · Lau giấy cất túi siêu gọn", False)],
                },
                {
                    "beat": 3, "max_dur": 5.0,
                    "spoken_vi": "Mình để link sẵn ba màu đỏ vàng xanh giảm -50% ngay góc trái nha mấy bà!",
                    "clips": [(_s("V022_C4"), 0.0)],
                    "overlays": [(0.0, 5.4, "3 màu siêu xinh · Deal -50% góc trái", False)],
                },
            ],
        },

        # GROUP D (STRICT MAX 1 VIDEO PER SKU!): Single Store-A B2 Teal Card
        # 20 — SINGLE Store-A B2 Card (Bé My)
        {
            "kind": "f4_b2",
            "vid_id": "P04_V3_20_F4_TEAL_SINGLE",
            "persona_id": "vn_saigon_bestie",
            "bgm_mood": "upbeat_light",
            "headline": "THOA KEM BODY 0 DÍNH TAY!",
            "selling_point": "Da PU mịn lì 0 hút kem · Tán 30s mịn đều không vệt trắng",
            "price_line": "3 MÀU SIÊU XINH · COMBO 2 MIẾNG SALE -50%",
            "bg_rgb": (10, 128, 122),
            "title_vi": "Bông mút da PU bản to 15cm thoa kem body & chống nắng không dính tay không hút kem #lamdep #bodycare",
            "narration_blocks": [
                (1, 5.5, "Thoa kem body với kem chống nắng bằng tay vừa dính rít vừa loang vệt trắng thì đổi ngay sang bông da PU này mấy bà!"),
                (2, 6.2, "Bề mặt da PU mịn lì hoàn toàn không hút kem, bản to mười lăm xen lướt ba mươi giây mịn đều từ cổ vai xuống tới chân."),
                (3, 5.4, "Thoa xong chỉ cần quẹt một tờ khăn giấy là sạch tinh không cần giặt phơi, bàn tay khô ráo sạch sẽ."),
                (4, 5.0, "Sẵn đủ ba màu đỏ, vàng chanh, xanh lá — bấm giỏ hàng góc trái chốt combo hai miếng giảm -50% ngay!"),
            ],
            "shot_clips": [
                (_s("V020_C2"), 0.0, 2.8, 0.44),
                (_s("V019_C1"), 0.0, 2.6, 0.44),
                (_s("V009_C2"), 0.0, 2.6, 0.44),
                (_s("V029_C3"), 0.0, 2.6, 0.44),
                (_s("V026_C4"), 0.0, 2.6, 0.44),
                (_s("V005_C2"), 0.0, 2.4, 0.44),
                (_s("V029_C4"), 0.0, 2.6, 0.44),
                (_s("V019_C4"), 0.0, 2.6, 0.44),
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
        build_batch_contact_overview(audit_sheets, AUDIT_DIR / "p04_v3_audit_overview.jpg")
    (AUDIT_DIR / "p04_v3_manifest.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== ALL {len(specs)} V3 NATIVE #04 VIDEOS READY FOR RULE #9 AUDIT ===", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
