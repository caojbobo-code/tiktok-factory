#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V2 — #07 Stainless Unibody Y-Peeler Scale-to-20 Batch Renderer (Videos #05..#20 = 16 New Videos).

100% REAL VERIFIED SHOTS · ZERO AI PLASTIC FACES · ZERO KICHIN LOGOS · 100% AUDIO-VISUAL TRUTHFULNESS (禁图文矛盾)!
Strictly uses the 14 visually verified real #07 shots (every script names ONLY the actual produce shown on screen:
bí xanh [green squash], mướp khía [ridged luffa], cà rốt [carrot], khoai tây [potato], bí đỏ [orange squash]):
  - V001_S01, V001_S02 (green squash peeling)
  - V001_S03, V001_S07, V001_S08, V056_S02 (carrot peeling & translucent thin ribbon proof)
  - V001_S06 (ridged green luffa single-swipe peel)
  - V001_S09, V001_S11 (fast potato peeling)
  - V056_S05, V056_S06, V056_S07 (hard orange squash continuous curling ribbons)
  - V001_S05, V056_S01 (real Vietnamese homemaker kitchen peeling — zero AI!)

Rotates all 6 Gemini VN voices, all 12 CC BY 4.0 commercial BGMs, and 5 distinct high-converting frameworks.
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
from config import VAULT_ROOT  # noqa: E402

SKU = "peeler_stainless_y_vn"
SHOTS_DIR = VAULT_ROOT / "03_clean_shots" / SKU
PENDING_DIR = VAULT_ROOT / "04_pending_review" / SKU
AUD_ROOT = PENDING_DIR / "_audio_cache"
AUDIT_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\9924a821-a521-42d5-9969-3f90b0e9d2c9\final_audit_p07_s20")


def _s(name: str) -> Path:
    return SHOTS_DIR / f"{name}.mp4"


def build_specs(_excluded: set[str] | None = None) -> list[dict]:
    return [
        # 05 — F2 Dull Peeler Pain vs 5.3cm Swivel Blade (Anh Tuấn Male)
        {
            "kind": "fullscreen",
            "vid_id": "P07_S20_05_F2_DULL_CONTRAST",
            "framework": "F2_DULL_VS_SHARP_MALE",
            "persona_id": "vn_husband_tester",
            "bgm_mood": "rhythm",
            "title_vi": "Dao bào cũ vừa cùn vừa lỏng cán nhựa? Đổi qua dao bào inox đúc nguyên khối kéo 1 đường mượt ru #giadung",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Dao bào cán nhựa ngoài chợ xài vài tuần là lỏng lưỡi, gọt bí đỏ hay khoai tây cứ khựng liên tục! Đổi qua cây inox đúc nguyên khối này kéo phát mượt tới đáy luôn.",
                    "clips": [(_s("V056_S05"), 0.0), (_s("V001_S09"), 0.0)],
                    "pill_bg": (14, 116, 144, 235),
                    "overlays": [
                        (0.0, 3.4, "Dao cán nhựa lỏng lưỡi, gọt cứ bị khựng tay?", "SO SÁNH DAO BÀO INOX ĐÚC"),
                        (3.4, 7.2, "Lưỡi xoay 5.3cm kéo phát mượt tới đáy!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Nhìn dải vỏ cà rốt mỏng tang nhìn xuyên sáng nè, không hề phạm vô thịt rau củ, từ mướp khía tới bí xanh đều nhanh gấp đôi.",
                    "clips": [(_s("V001_S07"), 0.0), (_s("V001_S08"), 0.0), (_s("V001_S06"), 0.0)],
                    "overlays": [
                        (0.0, 3.5, "Dải vỏ mỏng tang · Không phạm thịt rau củ", None),
                        (3.5, 7.4, "Gọt mướp khía, cà rốt, bí xanh nhanh gấp đôi!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 6.0,
                    "spoken_vi": "Đúc nguyên khối inox dày dặn, rửa nước hai giây sạch tinh không lo gỉ sét. Anh chị chốt combo hai cây trong giỏ hàng góc trái đang giảm -50% nha!",
                    "clips": [(_s("V001_S02"), 0.0), (_s("V001_S05"), 0.0)],
                    "overlays": [
                        (0.0, 3.0, "Inox nguyên khối dày dặn · Chống gỉ siêu bền", None),
                        (3.0, 6.4, "Combo 2 cây giảm -50% · Bấm giỏ hàng góc trái", None),
                    ],
                },
            ],
        },
        # 06 — F4 Store-A B2 Teal Top-65% All-Produce Proof (Bé My)
        {
            "kind": "f4_b2",
            "vid_id": "P07_S20_06_F4_TEAL_ALLPRODUCE",
            "persona_id": "vn_saigon_bestie",
            "bgm_mood": "upbeat_light",
            "headline": "GỌT RAU CỦ MƯỢT NHƯ LỤA!",
            "selling_point": "Inox đúc nguyên khối · Lưỡi xoay bản rộng 5.3cm",
            "price_line": "COMBO 2 CÂY RAU CỦ & TRÁI CÂY · SALE -50%",
            "bg_rgb": (10, 128, 122),
            "title_vi": "Dao bào inox nguyên khối 5.3cm test thật 5 loại rau củ: bí xanh, mướp khía, cà rốt, khoai tây & bí đỏ #bepviet",
            "narration_blocks": [
                (1, 5.6, "Ai hay nấu ăn mà chưa có cây bào inox nguyên khối bản rộng này là tiếc lắm luôn nha mấy bà!"),
                (2, 6.2, "Bí xanh vỏ dày, mướp khía nhiều gân hay cà rốt cứng cỡ nào kéo một đường cũng mượt ru, ra dải vỏ mỏng tang đều tăm tắp."),
                (3, 5.6, "Gọt khoai tây tới bí đỏ vỏ dày đều không hề phạm thịt, rửa dưới vòi nước hai giây là sạch tinh không gỉ sét."),
                (4, 5.0, "Lấy luôn combo hai cây chia riêng rau củ với trái cây treo móc cực gọn, bấm giỏ hàng góc trái săn deal -50%!"),
            ],
            "shot_clips": [
                (_s("V001_S01"), 0.0, 2.8, 0.44),
                (_s("V001_S06"), 0.0, 2.6, 0.44),
                (_s("V001_S07"), 0.0, 2.8, 0.44),
                (_s("V001_S08"), 0.0, 2.4, 0.44),
                (_s("V056_S02"), 0.0, 2.8, 0.44),
                (_s("V001_S09"), 0.0, 2.6, 0.44),
                (_s("V056_S06"), 0.0, 2.8, 0.44),
                (_s("V001_S05"), 0.0, 3.0, 0.42),
            ],
        },
        # 07 — F3 Ridged Luffa & Hard Green Squash Single-Swipe Proof (Chị Lan)
        {
            "kind": "fullscreen",
            "vid_id": "P07_S20_07_F3_LUFFA_SQUASH",
            "framework": "F3_LUFFA_SQUASH_SWIPE",
            "persona_id": "vn_saigon_mom",
            "bgm_mood": "home_soft",
            "title_vi": "Gọt mướp khía nhiều gân & bí xanh vỏ dày trong 1 lượt kéo nhờ dao bào inox bản rộng 5.3cm #monngon",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Gọt mướp khía nhiều gân với bí xanh vỏ cứng bằng dao nhỏ vừa lâu vừa dễ đứt tay đúng không mấy chị? Coi cây bào chữ Y bản rộng này kéo một đường từ đầu tới cuối nè!",
                    "clips": [(_s("V001_S06"), 0.0), (_s("V001_S01"), 0.0)],
                    "pill_bg": (22, 101, 52, 235),
                    "overlays": [
                        (0.0, 3.5, "Gọt mướp khía, bí xanh lâu và dễ trượt tay?", "LƯỠI BẢN RỘNG 5.3CM"),
                        (3.5, 7.4, "Kéo 1 đường mượt từ đầu tới cuối không khựng!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Gọt cà rốt nấu canh cũng nhanh gấp đôi luôn, lưỡi xoay sắc bén cho ra dải vỏ mỏng đều không hề phạm thịt, đỡ hao cực kỳ!",
                    "clips": [(_s("V056_S02"), 0.0), (_s("V001_S08"), 0.0), (_s("V056_S07"), 0.0)],
                    "overlays": [
                        (0.0, 3.5, "Gọt cà rốt nhanh gấp đôi · Dải vỏ mỏng đều", None),
                        (3.5, 7.4, "Cân gọn cả bí đỏ vỏ cứng không phạm thịt!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.8,
                    "spoken_vi": "Inox nguyên khối không gỉ sét, dùng bền nhiều năm. Mấy chị bấm giỏ hàng góc trái chốt combo hai cây đang giảm -50% nha!",
                    "clips": [(_s("V001_S05"), 0.0), (_s("V001_S02"), 0.0)],
                    "overlays": [
                        (0.0, 2.9, "Inox đúc nguyên khối chống gỉ · Bền nhiều năm", None),
                        (2.9, 6.2, "Combo 2 cây giảm -50% · Giỏ hàng góc trái", None),
                    ],
                },
            ],
        },
        # 08 — F3 Paper-Thin Carrot & Squash Peel Zero-Waste Proof (Minh Anh)
        {
            "kind": "fullscreen",
            "vid_id": "P07_S20_08_F3_THIN_PEEL_PROOF",
            "framework": "F3_ZERO_WASTE_THIN_PEEL",
            "persona_id": "vn_genz_beauty",
            "bgm_mood": "slow_soft",
            "title_vi": "Nhìn dải vỏ cà rốt & bí đỏ mỏng tang nhìn xuyên sáng — gọt siêu tiết kiệm không phí thịt rau củ #giadung",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Mấy bà coi độ mỏng của lớp vỏ khi gọt bằng cây bào inox này nè! Kéo nhẹ một đường ra dải vỏ cà rốt mỏng tang nhìn xuyên sáng luôn, không phí chút thịt nào.",
                    "clips": [(_s("V001_S07"), 0.0), (_s("V001_S08"), 0.0)],
                    "pill_bg": (190, 24, 93, 235),
                    "overlays": [
                        (0.0, 3.5, "Coi độ mỏng dải vỏ cà rốt nhìn xuyên sáng!", "VỎ MỎNG TANG · 0 HAO THỊT"),
                        (3.5, 7.4, "Gọt cực nhẹ tay · Giữ trọn phần thịt giòn ngọt", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Tới bí đỏ vỏ cứng hay khoai tây lưỡi xoay tự ôm sát đường cong củ quả nên không bị vấp, dải vỏ cuốn dài nhìn cực đã mắt!",
                    "clips": [(_s("V056_S05"), 0.0), (_s("V056_S07"), 0.0), (_s("V001_S11"), 0.0)],
                    "overlays": [
                        (0.0, 3.5, "Lưỡi xoay ôm sát vỏ bí đỏ, khoai tây", None),
                        (3.5, 7.4, "Kéo liên tục không vấp · Cuốn dải vỏ siêu đều!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.6,
                    "spoken_vi": "Một cây chuyên rau củ, một cây chuyên trái cây ăn sống cho vệ sinh — combo hai cây ưu đãi -50% ngay góc trái nha mấy bà!",
                    "clips": [(_s("V001_S05"), 0.0)],
                    "overlays": [
                        (0.0, 2.8, "Chia riêng 1 cây rau củ · 1 cây trái cây", None),
                        (2.8, 6.0, "Bấm giỏ hàng góc trái · Deal -50%!", None),
                    ],
                },
            ],
        },
        # 09 — F3 Hard Orange Squash & Potato Tough-Skin Proof (Chị Hà)
        {
            "kind": "fullscreen",
            "vid_id": "P07_S20_09_F3_TOUGH_SKINS",
            "framework": "F3_TOUGH_SQUASH_POTATO",
            "persona_id": "vn_hanoi_reviewer",
            "bgm_mood": "home_soft",
            "title_vi": "Bí đỏ, bí xanh, mướp khía hay khoai tây vỏ dày cỡ nào cây bào inox nguyên khối cũng cân tất #bepnha",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.2,
                    "spoken_vi": "Nhiều chị ngại nấu canh bí đỏ chỉ vì vỏ nó quá cứng và dễ trượt dao vào tay! Coi cây bào chữ Y đúc nguyên khối này gọt bí đỏ gọn ơ nè.",
                    "clips": [(_s("V056_S01"), 0.0), (_s("V056_S05"), 0.0)],
                    "pill_bg": (180, 83, 9, 235),
                    "overlays": [
                        (0.0, 3.6, "Ngại gọt bí đỏ vì vỏ cứng dễ trượt dao?", "CÂN TẤT VỎ CỨNG AN TOÀN"),
                        (3.6, 7.6, "Lưỡi inox sắc ngọt · Kéo êm không trượt tay!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Từ mướp khía nhiều gân tới khoai tây hay bí xanh vỏ dày, lưỡi inox sắc bén cắt ngọt xớt chỉ cần đi một lượt là sạch bóng.",
                    "clips": [(_s("V001_S06"), 0.0), (_s("V001_S09"), 0.0), (_s("V001_S01"), 0.0)],
                    "overlays": [
                        (0.0, 3.5, "Mướp khía gân dày kéo 1 lượt sạch trơn", None),
                        (3.5, 7.4, "Khoai tây, bí xanh vỏ dày xử lý chớp mắt!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.8,
                    "spoken_vi": "Tay cầm khung inox rỗng cầm chắc nịch không trơn khi tay ướt, bấm giỏ hàng góc trái chốt ngay combo hai cây giảm -50% nha mấy chị!",
                    "clips": [(_s("V001_S05"), 0.0)],
                    "overlays": [
                        (0.0, 2.9, "Tay cầm khung inox rỗng cầm chắc không trơn", None),
                        (2.9, 6.2, "Combo 2 cây siêu bền · Giỏ hàng góc trái -50%", None),
                    ],
                },
            ],
        },
        # 10 — F4 Store-A B2 Warm Terracotta Top-65% Kitchen Essential (Chị Lan)
        {
            "kind": "f4_b2",
            "vid_id": "P07_S20_10_F4_WARM_KITCHEN",
            "persona_id": "vn_saigon_mom",
            "bgm_mood": "upbeat_light",
            "headline": "BẾP NÀO CŨNG CẦN 1 ĐÔI!",
            "selling_point": "Inox nguyên khối không gỉ · Cân mọi loại rau củ cứng",
            "price_line": "GỌT MỎNG NHANH GẤP ĐÔI · DEAL -50% HÔM NAY",
            "bg_rgb": (158, 66, 44),
            "title_vi": "Gian bếp nào cũng nên có 1 đôi dao bào inox nguyên khối 5.3cm — gọt siêu nhanh không gỉ sét #giadung",
            "narration_blocks": [
                (1, 5.5, "Bỏ ngay mấy cây dao bào cán nhựa hay gãy đi mấy chị ơi! Đổi sang cây bào inox đúc nguyên khối dùng bền cả chục năm."),
                (2, 6.2, "Lưỡi bản rộng năm chấm ba xen gọt bí đỏ, khoai tây, cà rốt hay mướp khía nhanh gấp đôi, dải vỏ mỏng tang cực tiết kiệm."),
                (3, 5.4, "Không mối hàn nhựa nên rửa dưới vòi nước hai giây là sạch, không đọng bẩn không gỉ sét."),
                (4, 5.0, "Chốt luôn combo hai cây chia riêng rau củ với trái cây ngay giỏ hàng góc trái đang giảm -50%!"),
            ],
            "shot_clips": [
                (_s("V056_S06"), 0.0, 2.8, 0.44),
                (_s("V001_S09"), 0.0, 2.6, 0.44),
                (_s("V056_S02"), 0.0, 2.8, 0.44),
                (_s("V001_S06"), 0.0, 2.8, 0.44),
                (_s("V001_S08"), 0.0, 2.4, 0.44),
                (_s("V001_S02"), 0.0, 2.6, 0.44),
                (_s("V001_S05"), 0.0, 3.0, 0.42),
                (_s("V001_S03"), 0.0, 2.6, 0.44),
            ],
        },
        # 11 — F2 Unibody Stainless Steel Engineering Proof (Anh Hùng Male Boss)
        {
            "kind": "fullscreen",
            "vid_id": "P07_S20_11_F2_UNIBODY_QUALITY",
            "framework": "F2_UNIBODY_STEEL_BOSS",
            "persona_id": "vn_warehouse_boss",
            "bgm_mood": "rhythm",
            "title_vi": "Soi kỹ dao bào inox đúc nguyên khối không mối nhựa — bền bỉ chống gỉ, gọt bí đỏ cực đầm tay #review",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Nhiều anh chị hỏi sao dao bào nhà mình dùng hoài không gãy cán không gỉ lưỡi? Vì toàn bộ thân khung đúc nguyên khối inox dày dặn, không có cán nhựa rời!",
                    "clips": [(_s("V001_S01"), 0.0), (_s("V056_S05"), 0.0)],
                    "pill_bg": (30, 64, 175, 235),
                    "overlays": [
                        (0.0, 3.4, "100% inox đúc nguyên khối · Không cán nhựa rời", "SOI KỸ CHẤT LIỆU INOX DÀY"),
                        (3.4, 7.2, "Lưỡi xoay rộng 5.3cm gọt bí đỏ siêu đầm tay!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Lưỡi sắc bén giúp gọt khoai tây, cà rốt hay mướp khía nhanh gấp đôi mà dải vỏ cực mỏng đều không hao thịt rau củ.",
                    "clips": [(_s("V001_S09"), 0.0), (_s("V001_S07"), 0.0), (_s("V001_S08"), 0.0)],
                    "overlays": [
                        (0.0, 3.4, "Gọt khoai tây, cà rốt nhanh gấp đôi", None),
                        (3.4, 7.2, "Dải vỏ mỏng đều · Không hao thịt rau củ!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.6,
                    "spoken_vi": "Kho sẵn số lượng lớn giao nhanh, anh chị chốt combo hai cây trong giỏ hàng góc trái đang giảm sâu -50% nha!",
                    "clips": [(_s("V001_S05"), 0.0)],
                    "overlays": [
                        (0.0, 2.8, "Hàng sẵn kho giao nhanh · Dùng bền nhiều năm", None),
                        (2.8, 6.0, "Combo 2 cây giảm -50% · Giỏ hàng góc trái", None),
                    ],
                },
            ],
        },
        # 12 — F1 Combo-2 Hygiene Separation (Veg vs Fruit) (Chị Hà)
        {
            "kind": "fullscreen",
            "vid_id": "P07_S20_12_F1_COMBO2_HYGIENE",
            "framework": "F1_COMBO2_VEG_FRUIT",
            "persona_id": "vn_hanoi_reviewer",
            "bgm_mood": "home_soft",
            "title_vi": "Đừng dùng chung 1 dao bào cho khoai củ dính đất và trái cây ăn sống! Combo 2 cây inox cực tiện #suckhoe",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Mấy chị nhớ tách riêng một cây gọt khoai củ dính đất với một cây chuyên gọt hoa quả ăn sống nha! Như bếp nhà em luôn dùng hai cây bào inox này cực sạch sẽ.",
                    "clips": [(_s("V001_S05"), 0.0), (_s("V001_S11"), 0.0)],
                    "pill_bg": (10, 128, 122, 235),
                    "overlays": [
                        (0.0, 3.4, "Đừng gọt chung khoai củ dính đất & trái cây!", "PHÂN KHU BẾP CHUẨN SẠCH"),
                        (3.4, 7.2, "Cây 1 chuyên khoai tây, cà rốt, bí nấu canh", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Một cây gọt khoai tây, cà rốt, bí đỏ nấu canh; cây kia gọt trái cây ăn liền không bị ám mùi nhựa mủ rau củ mà rửa nước hai giây sạch tinh.",
                    "clips": [(_s("V056_S02"), 0.0), (_s("V056_S07"), 0.0)],
                    "overlays": [
                        (0.0, 3.4, "Gọt cà rốt, bí đỏ mượt ru · Không ám mùi", None),
                        (3.4, 7.2, "Rửa nước 2 giây sạch tinh · Không gỉ sét!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.6,
                    "spoken_vi": "Mua combo hai cây tiết kiệm hơn hẳn mà dùng bền nhiều năm, bấm giỏ hàng góc trái chốt deal -50% liền nha mấy chị!",
                    "clips": [(_s("V001_S02"), 0.0), (_s("V001_S06"), 0.0)],
                    "overlays": [
                        (0.0, 2.8, "Combo 2 cây siêu hời · Bền đẹp nhiều năm", None),
                        (2.8, 6.0, "Bấm giỏ hàng góc trái · Ưu đãi -50%", None),
                    ],
                },
            ],
        },
        # 13 — F4 Store-A B2 Ocean Navy Top-65% Fast Proof (Anh Tuấn Male)
        {
            "kind": "f4_b2",
            "vid_id": "P07_S20_13_F4_NAVY_RAZOR",
            "persona_id": "vn_husband_tester",
            "bgm_mood": "rhythm",
            "headline": "LƯỠI XOAY 5.3CM SIÊU BÉN!",
            "selling_point": "Inox đúc nguyên khối · Gọt 1 đường sạch vỏ không vấp",
            "price_line": "COMBO 2 CHIẾC TIỆN DỤNG · ƯU ĐÃI -50%",
            "bg_rgb": (18, 72, 108),
            "title_vi": "Dao bào inox lưỡi xoay 5.3cm siêu bén — kéo 1 đường sạch vỏ bí xanh, mướp, khoai tây & bí đỏ #giadung",
            "narration_blocks": [
                (1, 5.5, "Anh chị coi tốc độ gọt rau củ của cây bào inox lưỡi xoay năm chấm ba xen này nè, mượt tới mức nghiện luôn!"),
                (2, 6.2, "Từ bí xanh vỏ dày, mướp khía nhiều gân, khoai tây tới cà rốt đều kéo phát một ra dải vỏ mỏng tang đều tăm tắp."),
                (3, 5.4, "Thiết kế inox đúc nguyên khối cực chắc tay, tay ướt cầm không trơn, rửa nước hai giây sạch bong."),
                (4, 5.0, "Chốt ngay combo hai chiếc trong giỏ hàng góc trái đang có ưu đãi -50% nha anh chị!"),
            ],
            "shot_clips": [
                (_s("V001_S01"), 0.0, 2.8, 0.44),
                (_s("V001_S06"), 0.0, 2.6, 0.44),
                (_s("V001_S09"), 0.0, 2.6, 0.44),
                (_s("V001_S07"), 0.0, 2.6, 0.44),
                (_s("V001_S08"), 0.0, 2.4, 0.44),
                (_s("V056_S05"), 0.0, 2.8, 0.44),
                (_s("V056_S06"), 0.0, 2.6, 0.44),
                (_s("V001_S05"), 0.0, 2.8, 0.42),
            ],
        },
        # 14 — F1 19s High-Completion Rhythm Punch (Bé My)
        {
            "kind": "fullscreen",
            "vid_id": "P07_S20_14_F1_SHORT_19S_PUNCH",
            "framework": "F1_SHORT_19S_COMPLETION",
            "persona_id": "vn_saigon_bestie",
            "bgm_mood": "upbeat_light",
            "title_vi": "19 giây gọt rau củ siêu đã mắt với dao bào inox nguyên khối 5.3cm — mượt như lụa #bepnha",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.0,
                    "spoken_vi": "Gọt vỏ gì mà mượt dữ vậy trời! Mướp khía tới bí đỏ vỏ cứng kéo một phát sạch bong vỏ không khựng tay luôn nè!",
                    "clips": [(_s("V001_S06"), 0.0), (_s("V056_S05"), 0.0)],
                    "pill_bg": (224, 49, 64, 235),
                    "overlays": [
                        (0.0, 3.0, "Mướp khía, bí đỏ kéo 1 phát mượt ru!", "GỌT SIÊU ĐÃ MẮT 19 GIÂY"),
                        (3.0, 6.4, "Vỏ cứng cỡ nào cũng lướt êm không khựng!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 6.0,
                    "spoken_vi": "Cà rốt ra dải vỏ mỏng tang nhìn xuyên sáng, giữ trọn thịt giòn ngọt không hao phí chút nào!",
                    "clips": [(_s("V001_S08"), 0.0), (_s("V056_S07"), 0.0)],
                    "overlays": [
                        (0.0, 3.0, "Vỏ cà rốt mỏng tang nhìn xuyên sáng!", None),
                        (3.0, 6.4, "Gọt cực đều tay · Không hao thịt rau củ", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.4,
                    "spoken_vi": "Inox nguyên khối bền cả chục năm, chốt ngay combo hai cây ưu đãi -50% trong giỏ hàng góc trái nha mấy bà!",
                    "clips": [(_s("V001_S05"), 0.0), (_s("V001_S02"), 0.0)],
                    "overlays": [
                        (0.0, 5.8, "Inox nguyên khối · Combo 2 cây giảm -50% góc trái!", None),
                    ],
                },
            ],
        },
        # 15 — F3 Fast Meal-Prep Mom Time-Saver (Chị Lan)
        {
            "kind": "fullscreen",
            "vid_id": "P07_S20_15_F3_MOM_MEALPREP",
            "framework": "F3_MOM_FAST_MEALPREP",
            "persona_id": "vn_saigon_mom",
            "bgm_mood": "home_soft",
            "title_vi": "Mẹ bỉm nấu cơm chiều tiết kiệm nửa thời gian sơ chế nhờ dao bào inox bản rộng 5.3cm #mevabe",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Chiều đi làm về vội nấu cơm mà ngồi gọt khoai tây, cà rốt, bí đỏ bằng dao nhỏ lâu phát mệt! Có cây bào bản rộng này sơ chế nguyên mâm rau củ trong hai phút.",
                    "clips": [(_s("V001_S05"), 0.0), (_s("V001_S03"), 0.0)],
                    "pill_bg": (5, 150, 105, 235),
                    "overlays": [
                        (0.0, 3.4, "Đi làm về vội nấu cơm sơ chế rau củ quá lâu?", "MẸO NẤU ĂN NHANH GẤP ĐÔI"),
                        (3.4, 7.2, "Bản rộng 5.3cm gọt nguyên mâm trong 2 phút!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Khoai tây gọt xoẹt xoẹt xong liền, cà rốt dải mỏng đều nấu súp cho bé ăn dặm cũng nhanh gọn, bí xanh đi vài đường sạch tinh.",
                    "clips": [(_s("V001_S09"), 0.0), (_s("V056_S02"), 0.0), (_s("V001_S02"), 0.0)],
                    "overlays": [
                        (0.0, 3.5, "Gọt khoai tây, cà rốt cho bé cực nhanh gọn", None),
                        (3.5, 7.4, "Sơ chế bí xanh sạch tinh · Không mỏi tay", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.6,
                    "spoken_vi": "Chị em lấy hẳn combo hai cây dùng riêng rau củ với trái cây cho an tâm, bấm giỏ hàng góc trái nhận ưu đãi -50% nha!",
                    "clips": [(_s("V056_S01"), 0.0)],
                    "overlays": [
                        (0.0, 2.8, "Combo 2 cây chia riêng rau củ & trái cây", None),
                        (2.8, 6.0, "Bấm giỏ hàng góc trái · Ưu đãi -50%!", None),
                    ],
                },
            ],
        },
        # 16 — F4 Store-A B2 Emerald Forest Top-65% Zero-Waste Proof (Minh Anh)
        {
            "kind": "f4_b2",
            "vid_id": "P07_S20_16_F4_FOREST_ZEROWASTE",
            "persona_id": "vn_genz_beauty",
            "bgm_mood": "slow_soft",
            "headline": "GỌT MỎNG TANG · 0 HAO THỊT!",
            "selling_point": "Bí xanh · Mướp khía · Cà rốt · Khoai tây · Bí đỏ cân tất",
            "price_line": "INOX ĐÚC NGUYÊN KHỐI 5.3CM · SALE -50%",
            "bg_rgb": (16, 104, 72),
            "title_vi": "Gọt mỏng tang không hao thịt từ cà rốt, bí xanh tới khoai tây & bí đỏ — dao bào inox 5.3cm #review",
            "narration_blocks": [
                (1, 5.5, "Thử cây bào inox bản rộng năm chấm ba xen này một lần là bỏ hết dao cũ trong bếp luôn mấy bà ơi!"),
                (2, 6.2, "Cà rốt kéo nhẹ ra dải vỏ mỏng tang nhìn xuyên sáng, bí xanh với mướp khía vỏ dày lướt một lượt sạch bong."),
                (3, 5.4, "Tới khoai tây hay bí đỏ vỏ cứng cũng êm ru không phạm thịt, rửa dưới vòi hai giây là sáng bóng."),
                (4, 5.0, "Sắm ngay combo hai cây siêu tiết kiệm ở giỏ hàng góc trái đang giảm sâu -50% nha!"),
            ],
            "shot_clips": [
                (_s("V056_S02"), 0.0, 2.8, 0.44),
                (_s("V001_S08"), 0.0, 2.4, 0.44),
                (_s("V001_S01"), 0.0, 2.8, 0.44),
                (_s("V001_S06"), 0.0, 2.6, 0.44),
                (_s("V001_S09"), 0.0, 2.6, 0.44),
                (_s("V056_S07"), 0.0, 2.6, 0.44),
                (_s("V001_S02"), 0.0, 2.6, 0.44),
                (_s("V001_S05"), 0.0, 2.8, 0.42),
            ],
        },
        # 17 — F2 5-Vegetable Live Speed Test (Minh Anh)
        {
            "kind": "fullscreen",
            "vid_id": "P07_S20_17_F2_5VEG_SPEEDTEST",
            "framework": "F2_5VEG_SPEED_CHALLENGE",
            "persona_id": "vn_genz_beauty",
            "bgm_mood": "upbeat_light",
            "title_vi": "Thử thách gọt liên tiếp 5 loại rau củ cứng bằng 1 cây dao bào inox 5.3cm — mượt không tưởng #bepviet",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Test tốc độ cây bào inox nguyên khối trên năm loại rau củ khó nhằn nè mấy bà! Số một là bí xanh vỏ dày, số hai là mướp khía đầy gân — kéo phát mượt luôn!",
                    "clips": [(_s("V001_S01"), 0.0), (_s("V001_S06"), 0.0)],
                    "pill_bg": (124, 58, 237, 235),
                    "overlays": [
                        (0.0, 3.4, "Test 1: Bí xanh vỏ dày kéo mượt tới cuối", "TEST 5 LOẠI RAU CỦ CỨNG"),
                        (3.4, 7.2, "Test 2: Mướp khía nhiều gân đi 1 lượt sạch!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Số ba là cà rốt giòn ra dải vỏ siêu mỏng, số bốn là khoai tây gọt xoẹt xoẹt không hề kẹt lưỡi hay phải dùng sức mạnh tí nào!",
                    "clips": [(_s("V001_S07"), 0.0), (_s("V001_S09"), 0.0)],
                    "overlays": [
                        (0.0, 3.4, "Test 3: Cà rốt gọt dải dài cực nhanh", None),
                        (3.4, 7.2, "Test 4: Khoai tây lướt êm không kẹt lưỡi!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 6.4,
                    "spoken_vi": "Và số năm là bí đỏ siêu cứng cũng cuốn vỏ mỏng đều luôn! Đáng tiền lắm nha, bấm giỏ hàng góc trái chốt combo hai cây giảm -50% liền!",
                    "clips": [(_s("V056_S05"), 0.0), (_s("V001_S05"), 0.0)],
                    "overlays": [
                        (0.0, 3.2, "Test 5: Bí đỏ siêu cứng cuốn vỏ mỏng đều!", None),
                        (3.2, 6.8, "Combo 2 cây giảm -50% · Giỏ hàng góc trái", None),
                    ],
                },
            ],
        },
        # 18 — F3 Authentic Vietnamese Home Kitchen Review (Chị Hà)
        {
            "kind": "fullscreen",
            "vid_id": "P07_S20_18_F3_AUTHENTIC_HOME",
            "framework": "F3_AUTHENTIC_VN_KITCHEN",
            "persona_id": "vn_hanoi_reviewer",
            "bgm_mood": "slow_soft",
            "title_vi": "Dùng hơn nửa năm vẫn sắc như mới — review thật cây dao bào inox nguyên khối 5.3cm #reviewgiadung",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Cây bào inox này nhà mình dùng mỗi ngày luôn mà lưỡi vẫn bén ngót như lúc mới khui! Coi gọt bí đỏ với cà rốt nhẹ tênh không cần tì sức.",
                    "clips": [(_s("V056_S01"), 0.0), (_s("V056_S02"), 0.0)],
                    "pill_bg": (15, 118, 110, 235),
                    "overlays": [
                        (0.0, 3.5, "Dùng mỗi ngày lưỡi vẫn bén ngót như mới!", "REVIEW THẬT TỪ BẾP NHÀ"),
                        (3.5, 7.4, "Gọt cà rốt, bí đỏ nhẹ tênh không mỏi tay", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Thích nhất là nó đúc liền khối inox dày dặn, không có khe nhựa đọng nước đen mốc nên rửa phát sạch ngay, gọt bí xanh hay bí đỏ rất yên tâm.",
                    "clips": [(_s("V001_S02"), 0.0), (_s("V056_S06"), 0.0)],
                    "overlays": [
                        (0.0, 3.5, "Không khe nhựa đọng mốc · Rửa phát sạch tinh", None),
                        (3.5, 7.4, "Gọt bí xanh, bí đỏ an toàn sạch sẽ!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.6,
                    "spoken_vi": "Chị nào đang cần thay dao bào cũ thì lấy luôn combo hai cây trong giỏ hàng góc trái đang ưu đãi -50% nha!",
                    "clips": [(_s("V001_S05"), 0.0)],
                    "overlays": [
                        (0.0, 2.8, "Đáng thay ngay mấy cây dao cũ cùn rỉ!", None),
                        (2.8, 6.0, "Combo 2 cây giảm -50% · Giỏ hàng góc trái", None),
                    ],
                },
            ],
        },
        # 19 — F4 Store-A B2 Teal Smooth Ribbon Peeling (Bé My)
        {
            "kind": "f4_b2",
            "vid_id": "P07_S20_19_F4_TEAL_RIBBONS",
            "persona_id": "vn_saigon_bestie",
            "bgm_mood": "upbeat_light",
            "headline": "BÀO CỦ QUẢ SIÊU NHANH GỌN!",
            "selling_point": "Vỏ mỏng đều không hao thịt · Rửa 2 giây sạch tinh",
            "price_line": "COMBO 2 CÂY INOX NGUYÊN KHỐI · DEAL -50%",
            "bg_rgb": (10, 128, 122),
            "title_vi": "Dao bào inox nguyên khối 5.3cm kéo dải vỏ mỏng đều từ cà rốt, mướp, khoai tây tới bí đỏ #nhabep",
            "narration_blocks": [
                (1, 5.5, "Nhìn đường gọt mượt tới mức mê luôn nha mấy bà! Cà rốt, mướp khía tới bí đỏ xử lý trong nháy mắt."),
                (2, 6.0, "Lưỡi xoay bản rộng năm chấm ba xen ôm sát vỏ kéo ra lớp vỏ mỏng dính không hề phạm vào thịt rau củ."),
                (3, 5.4, "Thiết kế inox đúc nguyên khối không gỉ sét, cầm cực chắc tay kể cả khi tay ướt nước!"),
                (4, 5.0, "Chốt liền combo hai cây tách riêng rau củ với trái cây ngay giỏ hàng góc trái đang giảm -50%!"),
            ],
            "shot_clips": [
                (_s("V056_S02"), 0.0, 2.8, 0.44),
                (_s("V001_S08"), 0.0, 2.4, 0.44),
                (_s("V001_S06"), 0.0, 2.8, 0.44),
                (_s("V001_S07"), 0.0, 2.6, 0.44),
                (_s("V001_S11"), 0.0, 2.6, 0.44),
                (_s("V056_S05"), 0.0, 2.8, 0.44),
                (_s("V001_S02"), 0.0, 2.6, 0.44),
                (_s("V001_S05"), 0.0, 2.8, 0.42),
            ],
        },
        # 20 — F1 Honest Male Warehouse Boss Final Value Pitch (Anh Hùng)
        {
            "kind": "fullscreen",
            "vid_id": "P07_S20_20_F1_MALE_FINAL_VALUE",
            "framework": "F1_HONEST_MALE_VALUE",
            "persona_id": "vn_warehouse_boss",
            "bgm_mood": "rhythm",
            "title_vi": "Mua 1 lần dùng bền cả chục năm — dao bào inox nguyên khối 5.3cm sẵn kho giao nhanh #giadungnhabep",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Đồ bếp nhỏ nhưng xài mỗi ngày thì anh chị cứ đầu tư hẳn cây inox đúc nguyên khối này, mua một lần dùng bền cả chục năm không phải thay lặt vặt!",
                    "clips": [(_s("V001_S02"), 0.0), (_s("V056_S05"), 0.0)],
                    "pill_bg": (15, 118, 110, 235),
                    "overlays": [
                        (0.0, 3.4, "Mua 1 lần dùng bền nhiều năm không gãy gỉ!", "ĐỒ BẾP NHỎ · ĐÁNG TIỀN NHẤT"),
                        (3.4, 7.2, "Inox đúc nguyên khối · Lưỡi xoay 5.3cm siêu sắc", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Gọt bí đỏ, khoai tây, cà rốt hay mướp khía đều ngọt xớt, dải vỏ mỏng đều không hao thịt mà cầm rất chắc tay không trượt.",
                    "clips": [(_s("V056_S06"), 0.0), (_s("V001_S09"), 0.0), (_s("V001_S08"), 0.0)],
                    "overlays": [
                        (0.0, 3.5, "Cân gọn bí đỏ, khoai tây, cà rốt vỏ dày", None),
                        (3.5, 7.4, "Dải vỏ mỏng tang đều tăm tắp không hao thịt!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.8,
                    "spoken_vi": "Hàng sẵn kho đóng gói kỹ giao nhanh, anh chị chốt combo hai cây chia riêng rau củ với trái cây ngay giỏ hàng góc trái đang giảm -50% nha!",
                    "clips": [(_s("V001_S05"), 0.0)],
                    "overlays": [
                        (0.0, 2.9, "Combo 2 cây chia riêng rau củ & trái cây", None),
                        (2.9, 6.2, "Bấm giỏ hàng góc trái · Ưu đãi -50%!", None),
                    ],
                },
            ],
        },
    ]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", default="", help="Optional comma-separated video IDs")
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
    if want_ids:
        specs = [sp for sp in specs if sp["vid_id"] in want_ids]

    bgm_counts: dict[str, int] = {"bgm_home_01": 1}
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

        print(f"\n>>> [{idx:02d}/{len(specs)}] Rendering {vid_id} ({sp['kind']} · {sp['persona_id']})...", flush=True)
        if sp["kind"] == "fullscreen":
            res = r3.render_fullscreen_video(
                vid_id=vid_id,
                framework=sp["framework"],
                persona_id=sp["persona_id"],
                title_vi=sp["title_vi"],
                bgm_mood=sp["bgm_mood"],
                bgm_used_counts=bgm_counts,
                beats_spec=sp["beats"],
                copy_desktop=False,
            )
        else:
            res = r3.render_f4_storea_b2(
                vid_id=vid_id,
                persona_id=sp["persona_id"],
                title_vi=sp["title_vi"],
                bgm_used_counts=bgm_counts,
                narration_blocks=sp["narration_blocks"],
                shot_clips=sp["shot_clips"],
                headline=sp["headline"],
                selling_point=sp["selling_point"],
                price_line=sp["price_line"],
                bg_rgb=sp["bg_rgb"],
                bgm_mood=sp["bgm_mood"],
                copy_desktop=False,
            )
        results.append(res)
        audit_sheets.append(Path(res["audit_6f"]))
        print(f"  [DONE ✅] {vid_id}: {res['total_dur_sec']}s | bgm={res['bgm']['track_id']} | voice={res['voice_id']}", flush=True)

    if audit_sheets:
        build_batch_contact_overview(audit_sheets, AUDIT_DIR / "p07_s20_audit_overview.jpg")

    (AUDIT_DIR / "p07_s20_manifest.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== ALL {len(specs)} SCALE-TO-20 #07 VIDEOS READY FOR RULE #9 AUDIT ===", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
