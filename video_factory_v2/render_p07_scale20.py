#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V2 — #07 Stainless Unibody Y-Peeler Scale-to-20 Batch Renderer (Videos #05..#20 = 16 New Videos).

With 4 already approved & live on B-shop #07 (3 V2 Pilots + Boss-approved P07_PROTOTYPE_V1_NATIVE_PROOF),
this script builds 16 completely distinct, ZERO AI plastic face, ZERO KICHIN brand logo Vietnamese converting videos:
  - Uses our expanded 20-shot clean bank (14 verified real V001/V056 shots + up to 6 new zero-face Muse shots
    MUSE01..06, with clean fallback to verified real shots if any Muse clip is excluded)
  - Rotates all 6 locked Gemini VN personas (female & male) & all 12 CC BY 4.0 commercial BGMs
  - Covers 5 distinct conversion frameworks (F1 All-Kitchen, F2 Dull-Peeler Pain Contrast, F3 Single-Produce
    Deep Dive, F4 Store-A B2 Top-65% in 4 approved color palettes, F1 19s High-Completion Punch)
  - Builds consolidated overview sheets for mandatory Chief-Agent Rule #9 visual inspection!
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


def _clip(name: str, fallback: str, excluded: set[str]) -> Path:
    if name not in excluded and (SHOTS_DIR / f"{name}.mp4").exists():
        return SHOTS_DIR / f"{name}.mp4"
    return SHOTS_DIR / f"{fallback}.mp4"


def build_specs(excluded: set[str]) -> list[dict]:
    def c(name: str, fb: str) -> Path:
        return _clip(name, fb, excluded)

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
                    "spoken_vi": "Dao bào cán nhựa ngoài chợ xài vài tuần là lỏng lưỡi, gọt bí đỏ hay khoai lang cứ khựng liên tục! Đổi qua cây inox đúc nguyên khối này kéo phát mượt tới đáy luôn.",
                    "clips": [(c("V056_S05", "V001_S01"), 0.0), (c("MUSE03_S01", "V001_S09"), 0.2)],
                    "pill_bg": (14, 116, 144, 235),
                    "overlays": [
                        (0.0, 3.4, "Dao cán nhựa lỏng lưỡi, gọt cứ bị khựng tay?", "SO SÁNH DAO BÀO INOX ĐÚC"),
                        (3.4, 7.2, "Lưỡi xoay 5.3cm kéo phát mượt tới đáy!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.2,
                    "spoken_vi": "Nhìn dải vỏ cà rốt mỏng tang nhìn xuyên sáng nè, không hề phạm vô thịt rau củ, đỡ hao cực kỳ mà tốc độ nhanh gấp đôi.",
                    "clips": [(c("V001_S07", "V056_S02"), 0.0), (c("V001_S08", "V056_S07"), 0.0), (c("MUSE01_S01", "V001_S06"), 0.2)],
                    "overlays": [
                        (0.0, 3.6, "Dải vỏ mỏng tang · Không phạm thịt rau củ", None),
                        (3.6, 7.6, "Gọt đu đủ, bí xanh, cà rốt nhanh gấp đôi!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 6.0,
                    "spoken_vi": "Đúc nguyên khối inox dày dặn, rửa nước hai giây sạch tinh không lo gỉ sét. Anh chị chốt combo hai cây trong giỏ hàng góc trái đang giảm -50% nha!",
                    "clips": [(c("MUSE05_S01", "V001_S02"), 0.2), (c("MUSE06_S01", "V001_S05"), 3.2)],
                    "overlays": [
                        (0.0, 3.0, "Inox nguyên khối dày dặn · Rửa 2 giây sạch tinh", None),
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
            "title_vi": "Dao bào inox nguyên khối 5.3cm test thật 8 loại rau củ: bí, mướp, đu đủ, xoài xanh, khoai lang #bepviet",
            "narration_blocks": [
                (1, 5.6, "Ai hay nấu ăn mà chưa có cây bào inox nguyên khối bản rộng này là tiếc lắm luôn nha mấy bà!"),
                (2, 6.2, "Bí xanh vỏ dày, mướp khía hay đu đủ xanh cứng cỡ nào kéo một đường cũng mượt ru, ra dải vỏ mỏng tang đều tăm tắp."),
                (3, 5.6, "Gọt xoài xanh, khoai lang, dưa leo tới táo đỏ đều không hề phạm thịt, rửa dưới vòi nước hai giây là sạch tinh."),
                (4, 5.2, "Lấy luôn combo hai cây chia riêng rau củ với trái cây treo móc cực gọn, bấm giỏ hàng góc trái săn deal -50%!"),
            ],
            "shot_clips": [
                (c("V001_S01", "V056_S05"),   0.0, 2.8, 0.44),
                (c("V001_S06", "V001_S02"),   0.0, 2.6, 0.44),
                (c("MUSE01_S01", "V001_S07"), 0.2, 3.4, 0.44),
                (c("V001_S08", "V056_S07"),   0.0, 2.4, 0.44),
                (c("MUSE02_S01", "V056_S02"), 0.2, 3.2, 0.44),
                (c("MUSE03_S01", "V001_S09"), 0.2, 2.8, 0.44),
                (c("MUSE05_S01", "V056_S06"), 0.2, 2.8, 0.44),
                (c("MUSE06_S01", "V001_S05"), 0.2, 2.6, 0.44),
            ],
        },
        # 07 — F3 Green Papaya & Green Mango Salad Prep (Chị Lan)
        {
            "kind": "fullscreen",
            "vid_id": "P07_S20_07_F3_PAPAYA_MANGO",
            "framework": "F3_PAPAYA_MANGO_GOI",
            "persona_id": "vn_saigon_mom",
            "bgm_mood": "home_soft",
            "title_vi": "Gọt đu đủ xanh, xoài xanh làm gỏi chưa tới 30 giây nhờ dao bào lưỡi rộng 5.3cm siêu bén #monngon",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.4,
                    "spoken_vi": "Làm gỏi đu đủ xanh hay gọt xoài xanh sống mà gặp dao cùn mỏi tay muốn xỉu luôn mấy chị! Dùng cây bào chữ Y bản rộng năm chấm ba xen này kéo nhẹ là xong nguyên trái.",
                    "clips": [(c("MUSE01_S01", "V001_S01"), 0.1)],
                    "pill_bg": (22, 101, 52, 235),
                    "overlays": [
                        (0.0, 3.7, "Gọt đu đủ xanh, xoài sống mỏi rã tay?", "BÍ KÍP LÀM GỎI SIÊU NHANH"),
                        (3.7, 7.8, "Bản rộng 5.3cm kéo vài đường sạch nguyên trái!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.2,
                    "spoken_vi": "Sang trái xoài xanh vỏ cứng cũng lướt êm ru, dải vỏ mỏng đều không hề lẹm thịt, còn bào được sợi dưa leo với cà rốt giòn ngon hết sảy!",
                    "clips": [(c("MUSE02_S01", "V056_S02"), 0.1), (c("MUSE04_S01", "V001_S07"), 0.1)],
                    "overlays": [
                        (0.0, 3.6, "Gọt xoài xanh êm ru · Không lẹm thịt", None),
                        (3.6, 7.6, "Bào dưa leo, cà rốt dải mỏng đều tăm tắp!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 6.0,
                    "spoken_vi": "Inox nguyên khối không gỉ sét, rửa xong treo lên cực gọn. Mấy chị bấm giỏ hàng góc trái chốt combo hai cây đang giảm -50% nha!",
                    "clips": [(c("MUSE06_S01", "V001_S05"), 0.2)],
                    "overlays": [
                        (0.0, 3.0, "Inox nguyên khối chống gỉ · Treo bếp cực gọn", None),
                        (3.0, 6.4, "Combo 2 cây giảm -50% · Giỏ hàng góc trái", None),
                    ],
                },
            ],
        },
        # 08 — F3 Paper-Thin Peel Zero-Waste Proof (Minh Anh)
        {
            "kind": "fullscreen",
            "vid_id": "P07_S20_08_F3_THIN_PEEL_PROOF",
            "framework": "F3_ZERO_WASTE_THIN_PEEL",
            "persona_id": "vn_genz_beauty",
            "bgm_mood": "slow_soft",
            "title_vi": "Nhìn dải vỏ cà rốt & táo mỏng tang nhìn xuyên sáng — gọt siêu tiết kiệm không phí thịt rau củ #giadung",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Mấy bà coi độ mỏng của lớp vỏ khi gọt bằng cây bào inox này nè! Kéo nhẹ một đường ra dải vỏ mỏng tang nhìn xuyên sáng luôn, không phí chút thịt cà rốt nào.",
                    "clips": [(c("V001_S07", "V056_S02"), 0.0), (c("V001_S08", "V056_S07"), 0.0)],
                    "pill_bg": (190, 24, 93, 235),
                    "overlays": [
                        (0.0, 3.5, "Coi độ mỏng dải vỏ cà rốt nhìn xuyên sáng!", "VỎ MỎNG TANG · 0 HAO THỊT"),
                        (3.5, 7.4, "Gọt cực nhẹ tay · Giữ trọn phần thịt giòn ngọt", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.4,
                    "spoken_vi": "Tới dưa leo, táo đỏ hay bí đỏ vỏ cứng lưỡi xoay tự ôm sát đường cong trái cây nên không bị vấp, gọt xong nhìn đĩa trái cây đẹp như ngoài tiệm!",
                    "clips": [(c("MUSE04_S01", "V056_S05"), 0.1), (c("V056_S07", "V001_S03"), 0.0)],
                    "overlays": [
                        (0.0, 3.7, "Lưỡi xoay ôm sát vỏ dưa leo, táo, bí đỏ", None),
                        (3.7, 7.8, "Kéo liên tục không vấp, không dập thịt quả!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.8,
                    "spoken_vi": "Một cây chuyên rau củ, một cây chuyên trái cây ăn sống cho vệ sinh — combo hai cây ưu đãi -50% ngay góc trái nha mấy bà!",
                    "clips": [(c("MUSE06_S01", "V001_S05"), 0.2)],
                    "overlays": [
                        (0.0, 2.9, "Chia riêng 1 cây rau củ · 1 cây trái cây", None),
                        (2.9, 6.2, "Bấm giỏ hàng góc trái · Deal -50%!", None),
                    ],
                },
            ],
        },
        # 09 — F3 Tough Skins: Pumpkin, Luffa & Sweet Potato (Chị Hà)
        {
            "kind": "fullscreen",
            "vid_id": "P07_S20_09_F3_TOUGH_SKINS",
            "framework": "F3_TOUGH_SQUASH_SWEETPOTATO",
            "persona_id": "vn_hanoi_reviewer",
            "bgm_mood": "home_soft",
            "title_vi": "Bí đỏ, bí xanh, mướp khía hay khoai lang vỏ dày cỡ nào cây bào inox nguyên khối cũng cân tất #bepnha",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.2,
                    "spoken_vi": "Nhiều chị ngại nấu canh bí đỏ với khoai lang chỉ vì gọt vỏ quá cứng và dễ trượt dao vào tay! Coi cây bào chữ Y đúc nguyên khối này xử lý vỏ cứng gọn ơ nè.",
                    "clips": [(c("V056_S01", "V001_S01"), 0.0), (c("V056_S05", "V001_S02"), 0.0)],
                    "pill_bg": (180, 83, 9, 235),
                    "overlays": [
                        (0.0, 3.6, "Ngại gọt bí đỏ, khoai lang vì vỏ cứng trơn tay?", "CÂN TẤT VỎ CỨNG AN TOÀN"),
                        (3.6, 7.6, "Lưỡi inox sắc ngọt · Kéo êm không trượt tay!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.4,
                    "spoken_vi": "Từ mướp khía nhiều gân tới củ khoai lang vỏ dày hay khoai tây, lưỡi inox sắc bén cắt ngọt xớt chỉ cần đi một lượt là sạch bóng.",
                    "clips": [(c("V001_S06", "V001_S01"), 0.0), (c("MUSE03_S01", "V001_S09"), 0.1)],
                    "overlays": [
                        (0.0, 3.7, "Mướp khía gân dày kéo 1 lượt sạch trơn", None),
                        (3.7, 7.8, "Khoai lang, khoai tây vỏ dày xử lý chớp mắt!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 6.0,
                    "spoken_vi": "Tay cầm khung inox rỗng cầm chắc nịch không trơn khi tay ướt, bấm giỏ hàng góc trái chốt ngay combo hai cây giảm -50% nha mấy chị!",
                    "clips": [(c("MUSE05_S01", "V001_S05"), 0.2)],
                    "overlays": [
                        (0.0, 3.0, "Tay cầm khung rỗng cầm chắc kể cả khi ướt", None),
                        (3.0, 6.4, "Combo 2 cây siêu bền · Giỏ hàng góc trái -50%", None),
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
                (2, 6.2, "Lưỡi bản rộng năm chấm ba xen gọt bí đỏ, khoai tây, cà rốt hay đu đủ xanh nhanh gấp đôi, dải vỏ mỏng tang cực tiết kiệm."),
                (3, 5.4, "Không mối hàn nhựa nên rửa dưới vòi nước hai giây là sạch, không đọng bẩn không gỉ sét."),
                (4, 5.2, "Chốt luôn combo hai cây chia riêng rau củ với trái cây ngay giỏ hàng góc trái đang giảm -50%!"),
            ],
            "shot_clips": [
                (c("V056_S06", "V001_S01"),   0.0, 2.8, 0.44),
                (c("V001_S09", "V001_S11"),   0.0, 2.6, 0.44),
                (c("V056_S02", "V001_S07"),   0.0, 3.0, 0.44),
                (c("MUSE01_S01", "V001_S06"), 0.2, 3.2, 0.44),
                (c("MUSE04_S01", "V001_S08"), 0.2, 3.0, 0.44),
                (c("MUSE05_S01", "V001_S02"), 0.2, 3.0, 0.44),
                (c("V001_S05", "V056_S01"),   0.0, 2.8, 0.44),
                (c("MUSE06_S01", "V001_S03"), 0.2, 2.6, 0.44),
            ],
        },
        # 11 — F2 Unibody Stainless Steel Engineering Proof (Anh Hùng Male Boss)
        {
            "kind": "fullscreen",
            "vid_id": "P07_S20_11_F2_UNIBODY_QUALITY",
            "framework": "F2_UNIBODY_STEEL_BOSS",
            "persona_id": "vn_warehouse_boss",
            "bgm_mood": "rhythm",
            "title_vi": "Soi kỹ dao bào inox đúc nguyên khối không mối nhựa — bền bỉ chống gỉ, rửa 2 giây sạch tinh #review",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Nhiều anh chị hỏi sao dao bào nhà mình dùng hoài không gãy cán không gỉ lưỡi? Coi cận cảnh thiết kế khung inox đúc nguyên khối liền mạch, hoàn toàn không có cán nhựa rời!",
                    "clips": [(c("MUSE05_S01", "V001_S01"), 0.1)],
                    "pill_bg": (30, 64, 175, 235),
                    "overlays": [
                        (0.0, 3.5, "100% inox đúc nguyên khối · Không cán nhựa rời", "SOI KỸ CHẤT LIỆU INOX DÀY"),
                        (3.5, 7.4, "Rửa dưới vòi 2 giây trôi sạch không đọng bẩn!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.4,
                    "spoken_vi": "Lưỡi xoay bản rộng năm chấm ba xen nên gọt bí đỏ, khoai lang hay đu đủ xanh cực đầm tay, đi tới đâu ngọt tới đó không cần tì mạnh.",
                    "clips": [(c("V056_S05", "V001_S01"), 0.0), (c("MUSE03_S01", "V001_S09"), 0.2)],
                    "overlays": [
                        (0.0, 3.7, "Lưỡi xoay rộng 5.3cm gọt bí đỏ siêu đầm tay", None),
                        (3.7, 7.8, "Cân gọn khoai lang, khoai tây vỏ dày!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.8,
                    "spoken_vi": "Kho sẵn số lượng lớn giao nhanh, anh chị chốt combo hai cây trong giỏ hàng góc trái đang giảm sâu -50% nha!",
                    "clips": [(c("MUSE06_S01", "V001_S05"), 0.2)],
                    "overlays": [
                        (0.0, 2.9, "Hàng sẵn kho giao nhanh · Dùng bền nhiều năm", None),
                        (2.9, 6.2, "Combo 2 cây giảm -50% · Giỏ hàng góc trái", None),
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
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Mấy chị nhớ tách riêng một cây gọt rau củ dính đất với một cây chuyên gọt trái cây ăn sống nha! Như nhà em treo sẵn cặp đôi bào inox này cạnh nhau cực sạch sẽ.",
                    "clips": [(c("MUSE06_S01", "V001_S05"), 0.1)],
                    "pill_bg": (10, 128, 122, 235),
                    "overlays": [
                        (0.0, 3.5, "Đừng gọt chung khoai củ dính đất & trái cây!", "PHÂN KHU BẾP CHUẨN SẠCH"),
                        (3.5, 7.4, "Treo sẵn 1 đôi bào inox chia riêng cực tiện", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.2,
                    "spoken_vi": "Cây một chuyên gọt khoai tây, cà rốt, bí xanh nấu canh; cây hai chuyên gọt táo đỏ, dưa leo, xoài xanh ăn liền không bị ám mùi mủ rau củ.",
                    "clips": [(c("V001_S11", "V001_S09"), 0.0), (c("MUSE04_S01", "V056_S02"), 0.1)],
                    "overlays": [
                        (0.0, 3.6, "Cây 1: Chuyên khoai tây, cà rốt, bí xanh", None),
                        (3.6, 7.6, "Cây 2: Chuyên táo, dưa leo, xoài ăn sống!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.8,
                    "spoken_vi": "Mua combo hai cây tiết kiệm hơn hẳn mà dùng bền nhiều năm, bấm giỏ hàng góc trái chốt deal -50% liền nha mấy chị!",
                    "clips": [(c("V001_S05", "V056_S01"), 0.0), (c("MUSE05_S01", "V001_S02"), 3.2)],
                    "overlays": [
                        (0.0, 2.9, "Combo 2 cây siêu hời · Bền đẹp nhiều năm", None),
                        (2.9, 6.2, "Bấm giỏ hàng góc trái · Ưu đãi -50%", None),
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
            "title_vi": "Dao bào inox lưỡi xoay 5.3cm siêu bén — kéo 1 đường sạch vỏ bí, khoai, đu đủ & xoài xanh #giadung",
            "narration_blocks": [
                (1, 5.5, "Anh chị coi tốc độ gọt rau củ của cây bào inox lưỡi xoay năm chấm ba xen này nè, mượt tới mức nghiện luôn!"),
                (2, 6.2, "Từ đu đủ xanh, mướp khía, khoai lang vỏ dày tới cà rốt đều kéo phát một ra dải vỏ mỏng tang đều tăm tắp."),
                (3, 5.4, "Thiết kế inox đúc nguyên khối cực chắc tay, tay ướt cầm không trơn, rửa nước hai giây sạch bong."),
                (4, 5.0, "Chốt ngay combo hai chiếc trong giỏ hàng góc trái đang có ưu đãi -50% nha anh chị!"),
            ],
            "shot_clips": [
                (c("MUSE01_S01", "V001_S01"), 0.2, 3.2, 0.44),
                (c("V001_S06", "V001_S02"),   0.0, 2.6, 0.44),
                (c("MUSE03_S01", "V001_S09"), 0.2, 3.0, 0.44),
                (c("V001_S07", "V056_S02"),   0.0, 2.6, 0.44),
                (c("V001_S08", "V056_S07"),   0.0, 2.4, 0.44),
                (c("MUSE02_S01", "V056_S05"), 0.2, 3.0, 0.44),
                (c("MUSE05_S01", "V056_S06"), 0.2, 2.8, 0.44),
                (c("MUSE06_S01", "V001_S05"), 0.2, 2.6, 0.44),
            ],
        },
        # 14 — F1 19s High-Completion ASMR Rhythm Punch (Bé My)
        {
            "kind": "fullscreen",
            "vid_id": "P07_S20_14_F1_SHORT_19S_PUNCH",
            "framework": "F1_SHORT_19S_COMPLETION",
            "persona_id": "vn_saigon_bestie",
            "bgm_mood": "upbeat_light",
            "title_vi": "19 giây gọt rau củ siêu đã mắt với dao bào inox nguyên khối 5.3cm — mượt như lụa #bepnha",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.2,
                    "spoken_vi": "Gọt vỏ gì mà mượt dữ vậy trời! Mướp khía, bí xanh tới đu đủ kéo một phát sạch bong vỏ không khựng tay luôn nè!",
                    "clips": [(c("V001_S06", "V001_S01"), 0.0), (c("MUSE01_S01", "V056_S05"), 0.3)],
                    "pill_bg": (224, 49, 64, 235),
                    "overlays": [
                        (0.0, 3.1, "Mướp khía, bí xanh kéo 1 phát mượt ru!", "GỌT SIÊU ĐÃ MẮT 19 GIÂY"),
                        (3.1, 6.6, "Đu đủ xanh vỏ dày lướt êm không khựng!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 6.2,
                    "spoken_vi": "Cà rốt, táo đỏ, xoài xanh ra dải vỏ mỏng tang đều tăm tắp, giữ trọn thịt ngọt không hao phí!",
                    "clips": [(c("V001_S08", "V056_S02"), 0.0), (c("MUSE04_S01", "V056_S07"), 0.3)],
                    "overlays": [
                        (0.0, 3.1, "Vỏ cà rốt mỏng tang nhìn xuyên sáng!", None),
                        (3.1, 6.6, "Gọt dưa leo, táo đỏ êm ru không phạm thịt", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.6,
                    "spoken_vi": "Inox nguyên khối bền cả chục năm, chốt ngay combo hai cây ưu đãi -50% trong giỏ hàng góc trái nha mấy bà!",
                    "clips": [(c("MUSE05_S01", "V001_S05"), 2.0), (c("MUSE06_S01", "V001_S02"), 3.2)],
                    "overlays": [
                        (0.0, 6.0, "Inox nguyên khối · Combo 2 cây giảm -50% góc trái!", None),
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
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Chiều đi làm về vội nấu cơm mà ngồi gọt khoai tây, cà rốt, bí đỏ bằng dao nhỏ lâu phát mệt! Có cây bào bản rộng này sơ chế nguyên mâm rau củ trong hai phút.",
                    "clips": [(c("V001_S05", "V056_S01"), 0.0), (c("V001_S03", "V001_S07"), 0.0)],
                    "pill_bg": (5, 150, 105, 235),
                    "overlays": [
                        (0.0, 3.5, "Đi làm về vội nấu cơm sơ chế rau củ quá lâu?", "MẸO NẤU ĂN NHANH GẤP ĐÔI"),
                        (3.5, 7.4, "Bản rộng 5.3cm gọt nguyên mâm trong 2 phút!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.2,
                    "spoken_vi": "Khoai tây gọt xoẹt xoẹt xong liền, cà rốt dải mỏng đều nấu súp cho bé ăn dặm cũng nhanh gọn, rửa nước xong treo lên khô ráo sạch sẽ.",
                    "clips": [(c("V001_S09", "V001_S11"), 0.0), (c("V056_S02", "V001_S07"), 0.0), (c("MUSE05_S01", "V001_S02"), 3.5)],
                    "overlays": [
                        (0.0, 3.6, "Gọt khoai tây, cà rốt cho bé cực nhanh gọn", None),
                        (3.6, 7.6, "Xả nước 2 giây sạch tinh · Không gỉ sét", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.8,
                    "spoken_vi": "Chị em lấy hẳn combo hai cây dùng riêng đồ sống với trái cây cho an tâm, bấm giỏ hàng góc trái nhận ưu đãi -50% nha!",
                    "clips": [(c("MUSE06_S01", "V001_S05"), 0.2)],
                    "overlays": [
                        (0.0, 2.9, "Combo 2 cây chia riêng rau củ & trái cây", None),
                        (2.9, 6.2, "Bấm giỏ hàng góc trái · Ưu đãi -50%!", None),
                    ],
                },
            ],
        },
        # 16 — F4 Store-A B2 Emerald Forest Top-65% Zero-Waste Fruit/Veg (Minh Anh)
        {
            "kind": "f4_b2",
            "vid_id": "P07_S20_16_F4_FOREST_ZEROWASTE",
            "persona_id": "vn_genz_beauty",
            "bgm_mood": "slow_soft",
            "headline": "GỌT MỎNG TANG · 0 HAO THỊT!",
            "selling_point": "Xoài xanh · Đu đủ · Dưa leo · Táo · Khoai lang cân tất",
            "price_line": "INOX ĐÚC NGUYÊN KHỐI 5.3CM · SALE -50%",
            "bg_rgb": (16, 104, 72),
            "title_vi": "Gọt mỏng tang không hao thịt từ xoài xanh, dưa leo tới bí đỏ — dao bào inox nguyên khối 5.3cm #review",
            "narration_blocks": [
                (1, 5.5, "Thử cây bào inox bản rộng năm chấm ba xen này một lần là bỏ hết dao cũ trong bếp luôn mấy bà ơi!"),
                (2, 6.2, "Xoài xanh, dưa leo, táo đỏ hay cà rốt kéo nhẹ ra dải vỏ mỏng tang nhìn xuyên sáng, không hề phạm thịt trái cây."),
                (3, 5.4, "Kể cả bí xanh hay khoai lang vỏ dày cũng lướt êm ru, rửa dưới vòi hai giây là sáng bóng."),
                (4, 5.0, "Sắm ngay combo hai cây siêu tiết kiệm ở giỏ hàng góc trái đang giảm sâu -50% nha!"),
            ],
            "shot_clips": [
                (c("MUSE02_S01", "V056_S02"), 0.2, 3.0, 0.44),
                (c("MUSE04_S01", "V001_S08"), 0.2, 3.2, 0.44),
                (c("V001_S08", "V001_S07"),   0.0, 2.6, 0.44),
                (c("V001_S01", "V056_S05"),   0.0, 2.8, 0.44),
                (c("MUSE03_S01", "V001_S09"), 0.2, 3.0, 0.44),
                (c("V056_S07", "V056_S06"),   0.0, 2.6, 0.44),
                (c("MUSE05_S01", "V001_S02"), 0.2, 2.8, 0.44),
                (c("MUSE06_S01", "V001_S05"), 0.2, 2.6, 0.44),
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
                    "clips": [(c("V001_S01", "V056_S05"), 0.0), (c("V001_S06", "V001_S02"), 0.0)],
                    "pill_bg": (124, 58, 237, 235),
                    "overlays": [
                        (0.0, 3.4, "Test 1: Bí xanh vỏ dày kéo mượt tới cuối", "TEST 5 LOẠI RAU CỦ CỨNG"),
                        (3.4, 7.2, "Test 2: Mướp khía nhiều gân đi 1 lượt sạch!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Số ba là đu đủ xanh cứng giòn, số bốn là khoai lang vỏ dày, không hề kẹt lưỡi hay phải dùng sức mạnh tí nào!",
                    "clips": [(c("MUSE01_S01", "V001_S07"), 0.2), (c("MUSE03_S01", "V001_S09"), 0.2)],
                    "overlays": [
                        (0.0, 3.5, "Test 3: Đu đủ xanh gọt dải dài cực nhanh", None),
                        (3.5, 7.4, "Test 4: Khoai lang vỏ dày lướt êm ru!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 6.4,
                    "spoken_vi": "Và số năm là bí đỏ siêu cứng cũng cuốn vỏ mỏng đều luôn! Đáng tiền lắm nha, bấm giỏ hàng góc trái chốt combo hai cây giảm -50% liền!",
                    "clips": [(c("V056_S05", "V056_S07"), 0.0), (c("MUSE06_S01", "V001_S05"), 0.3)],
                    "overlays": [
                        (0.0, 3.2, "Test 5: Bí đỏ siêu cứng cuốn vỏ mỏng đều!", None),
                        (3.2, 6.8, "Combo 2 cây giảm -50% · Giỏ hàng góc trái", None),
                    ],
                },
            ],
        },
        # 18 — F3 Vietnamese Grandma / Authentic Kitchen Review (Chị Hà)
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
                    "clips": [(c("V056_S01", "V001_S05"), 0.0), (c("V056_S02", "V001_S07"), 0.0)],
                    "pill_bg": (15, 118, 110, 235),
                    "overlays": [
                        (0.0, 3.5, "Dùng mỗi ngày lưỡi vẫn bén ngót như mới!", "REVIEW THẬT TỪ BẾP NHÀ"),
                        (3.5, 7.4, "Gọt cà rốt, bí đỏ nhẹ tênh không mỏi tay", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.2,
                    "spoken_vi": "Thích nhất là nó đúc liền khối inox dày dặn, không có khe nhựa đọng nước đen mốc nên rửa phát sạch ngay, gọt xoài xanh hay dưa leo rất yên tâm.",
                    "clips": [(c("MUSE05_S01", "V001_S02"), 0.2), (c("MUSE02_S01", "V056_S06"), 0.2)],
                    "overlays": [
                        (0.0, 3.6, "Không khe nhựa đọng mốc · Rửa phát sạch tinh", None),
                        (3.6, 7.6, "Gọt xoài xanh, dưa leo an toàn vệ sinh!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.8,
                    "spoken_vi": "Chị nào đang cần thay dao bào cũ thì lấy luôn combo hai cây trong giỏ hàng góc trái đang ưu đãi -50% nha!",
                    "clips": [(c("V001_S05", "MUSE06_S01"), 0.0)],
                    "overlays": [
                        (0.0, 2.9, "Đáng thay ngay mấy cây dao cũ cùn rỉ!", None),
                        (2.9, 6.2, "Combo 2 cây giảm -50% · Giỏ hàng góc trái", None),
                    ],
                },
            ],
        },
        # 19 — F4 Store-A B2 Teal Fruit & Snack Peeling (Bé My)
        {
            "kind": "f4_b2",
            "vid_id": "P07_S20_19_F4_TEAL_FRUIT_SNACK",
            "persona_id": "vn_saigon_bestie",
            "bgm_mood": "upbeat_light",
            "headline": "GỌT XOÀI · TÁO · DƯA LEO CỰC ÊM!",
            "selling_point": "Vỏ mỏng đều không dập quả · Rửa 2 giây sạch tinh",
            "price_line": "COMBO 2 CÂY INOX NGUYÊN KHỐI · DEAL -50%",
            "bg_rgb": (10, 128, 122),
            "title_vi": "Mê ăn xoài xanh, táo, dưa leo nhất định phải có cây bào inox 5.3cm gọt vỏ mỏng tang #traicay",
            "narration_blocks": [
                (1, 5.5, "Team mê xoài xanh chấm muối với táo giòn coi nè mấy bà! Gọt trái cây bằng cây bào inox này nhanh và sạch cực kỳ."),
                (2, 6.0, "Lưỡi xoay bản rộng ôm sát vỏ xoài, dưa leo, táo đỏ kéo ra lớp vỏ mỏng dính không hề phạm vào thịt quả."),
                (3, 5.4, "Còn làm gỏi đu đủ xanh hay gọt cà rốt, khoai tây nấu ăn hàng ngày cũng cân gọn luôn!"),
                (4, 5.0, "Chốt liền combo hai cây tách riêng rau củ với trái cây ngay giỏ hàng góc trái đang giảm -50%!"),
            ],
            "shot_clips": [
                (c("MUSE02_S01", "V056_S02"), 0.2, 3.2, 0.44),
                (c("MUSE04_S01", "V001_S08"), 0.2, 3.4, 0.44),
                (c("MUSE01_S01", "V001_S06"), 0.2, 3.0, 0.44),
                (c("V001_S07", "V056_S02"),   0.0, 2.5, 0.44),
                (c("V001_S09", "V001_S11"),   0.0, 2.5, 0.44),
                (c("V056_S05", "V001_S01"),   0.0, 2.6, 0.44),
                (c("MUSE05_S01", "V001_S02"), 0.2, 2.6, 0.44),
                (c("MUSE06_S01", "V001_S05"), 0.2, 2.4, 0.44),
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
                    "clips": [(c("V001_S02", "V001_S01"), 0.0), (c("MUSE05_S01", "V056_S05"), 0.2)],
                    "pill_bg": (15, 118, 110, 235),
                    "overlays": [
                        (0.0, 3.4, "Mua 1 lần dùng bền nhiều năm không gãy gỉ!", "ĐỒ BẾP NHỎ · ĐÁNG TIỀN NHẤT"),
                        (3.4, 7.2, "Inox đúc nguyên khối · Xả nước 2 giây sạch tinh", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.4,
                    "spoken_vi": "Gọt bí đỏ, khoai lang, cà rốt hay đu đủ xanh đều ngọt xớt, dải vỏ mỏng đều không hao thịt mà cầm rất chắc tay không trượt.",
                    "clips": [(c("V056_S06", "V056_S05"), 0.0), (c("MUSE03_S01", "V001_S09"), 0.2), (c("V001_S08", "V056_S07"), 0.0)],
                    "overlays": [
                        (0.0, 3.7, "Cân gọn bí đỏ, khoai lang, đu đủ vỏ dày", None),
                        (3.7, 7.8, "Dải vỏ mỏng tang đều tăm tắp không hao thịt!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 6.0,
                    "spoken_vi": "Hàng sẵn kho đóng gói kỹ giao nhanh, anh chị chốt combo hai cây chia riêng rau củ với trái cây ngay giỏ hàng góc trái đang giảm -50% nha!",
                    "clips": [(c("MUSE06_S01", "V001_S05"), 0.2)],
                    "overlays": [
                        (0.0, 3.0, "Combo 2 cây chia riêng rau củ & trái cây", None),
                        (3.0, 6.4, "Bấm giỏ hàng góc trái · Ưu đãi -50%!", None),
                    ],
                },
            ],
        },
    ]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", default="", help="Optional comma-separated video IDs")
    ap.add_argument("--exclude-shots", default="", help="Comma-separated Muse shot stems to exclude")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    excluded = {s.strip() for s in args.exclude_shots.split(",") if s.strip()}
    want_ids = {s.strip() for s in args.ids.split(",") if s.strip()}

    # Point r3 module globals to #07 peeler vault & dedicated audit dir
    r3.SKU = SKU
    r3.SHOTS_DIR = SHOTS_DIR
    r3.PENDING_DIR = PENDING_DIR
    r3.AUD_ROOT = AUD_ROOT
    r3.AUDIT_DIR = AUDIT_DIR
    PENDING_DIR.mkdir(parents=True, exist_ok=True)
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)

    specs = build_specs(excluded)
    if want_ids:
        specs = [sp for sp in specs if sp["vid_id"] in want_ids]

    bgm_counts: dict[str, int] = {"bgm_home_01": 1}  # Used in P07 Prototype V1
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
