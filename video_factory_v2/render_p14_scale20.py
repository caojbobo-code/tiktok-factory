#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V2 — #14 Crevice Brush Scale-to-20 Batch Renderer (Videos #07..#20 = 14 New Videos).

With 6 already approved & live on B-shop #14 (3 V2 Pilots + 3 Zero-Plastic 3FW), this script builds
14 completely distinct, 100% zero-AI-plastic-face, evergreen non-price-war Vietnamese converting videos:
  - Uses our expanded 26-shot zero-face bank (15 verified real V023/V052/V056 [V023_S01 quarantined excluded!]
    + 3 Pilot Muse MUSE01..03 + up to 8 new Muse MUSE05..12, gracefully falling back if any clip is excluded)
  - Rotates all 6 locked Gemini VN personas (female & male)
  - Rotates all 12 commercial CC BY 4.0 BGMs (every track <= 2 uses in this 14-video batch!)
  - Covers 5 diverse conversion frameworks (F1 All-Home, F2 Shock/Contrast, F3 Single-Zone Deep Dive,
    F4 Store-A B2 Top-65% in 4 distinct approved color themes, F1 Short 19s High-Completion Punch)
  - Resumable (`--ids` filter or skips already-rendered MP4s unless `--force`)
  - Generates per-video UI-masked `audit_6f.jpg` + `1fps.jpg` + consolidated overview sheets for Chief-Agent Rule #9 audit!
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "video_factory_v2"))

import render_p14_3frameworks as r3  # noqa: E402

SHOTS_DIR = r3.SHOTS_DIR
PENDING_DIR = r3.PENDING_DIR
AUDIT_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\9924a821-a521-42d5-9969-3f90b0e9d2c9\final_audit_p14_s20")


def _clip(name: str, fallback: str, excluded: set[str]) -> Path:
    if name not in excluded and (SHOTS_DIR / f"{name}.mp4").exists():
        return SHOTS_DIR / f"{name}.mp4"
    return SHOTS_DIR / f"{fallback}.mp4"


def build_specs(excluded: set[str]) -> list[dict]:
    def c(name: str, fb: str) -> Path:
        return _clip(name, fb, excluded)

    return [
        # 07 — F3 Kitchen Grease Deep-Dive (Chị Lan)
        {
            "kind": "fullscreen",
            "vid_id": "P14_S20_07_F3_KITCHEN_DEEP",
            "framework": "F3_KITCHEN_GREASE_DEEP",
            "persona_id": "vn_saigon_mom",
            "bgm_mood": "home_soft",
            "title_vi": "Viền bếp gas và lưới hút mùi đóng dầu đen? 1 cây cọ khe hợp kim cọ sạch tinh trong 10 giây #giadung",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.5,
                    "spoken_vi": "Bếp gas nhà chị nào viền kính đóng dầu cháy đen thui, lau khăn hoài không sạch thì coi nè! Chà nhẹ bằng cọ khe lông cứng bọt kéo bay dầu ngay.",
                    "clips": [(c("MUSE05_S01", "V023_S05"), 0.2)],
                    "pill_bg": (220, 38, 38, 235),
                    "overlays": [
                        (0.0, 3.8, "Viền bếp gas bám dầu đen lau không ra?", "MẸO CỌ BẾP SẠCH TINH"),
                        (3.8, 8.0, "Cọ khe lông cứng quẹt vài đường sáng bóng!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.6,
                    "spoken_vi": "Lưới lọc máy hút mùi bám mỡ vàng khè với mép chậu rửa cũng vậy luôn, đầu lông mảnh luồn thẳng vô từng khe hẹp đánh bật sạch trơn.",
                    "clips": [(c("MUSE06_S01", "V052_S06"), 0.2), (c("V052_S05", "V023_S06"), 0.0)],
                    "overlays": [
                        (0.0, 4.0, "Luồn thẳng khe lưới hút mùi & mép chậu rửa", None),
                        (4.0, 8.0, "Mỡ vàng cặn đen bật sạch không cần cạy!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 7.2,
                    "spoken_vi": "Thân cọ có nẹp hợp kim kẹp chặt nên tì mạnh tay không cong gãy, chà xong xả nước hai giây là sạch, dùng cả năm vẫn cứng cáp.",
                    "clips": [(c("MUSE03_S01", "V023_S07"), 0.2)],
                    "overlays": [
                        (0.0, 3.6, "Nẹp hợp kim kẹp chặt · Ấn mạnh không cong", None),
                        (3.6, 7.6, "Xả nước 2 giây sạch tinh · Bền cả năm", None),
                    ],
                },
                {
                    "beat": 4, "max_dur": 6.4,
                    "spoken_vi": "Đừng tiếc nha mấy chị, lấy hẳn combo năm hoặc mười cây chia riêng bếp và nhà tắm cho vệ sinh, bấm giỏ hàng góc trái chốt deal -50% liền!",
                    "clips": [(c("MUSE12_S01", "V023_S07"), 0.2)],
                    "overlays": [
                        (0.0, 3.2, "Combo 5-10 cây phân khu bếp & nhà tắm", None),
                        (3.2, 6.8, "Bấm giỏ hàng góc trái nhận ưu đãi -50%!", None),
                    ],
                },
            ],
        },
        # 08 — F3 Shower Glass Rail & Tile Grout Mold (Anh Tuấn Male)
        {
            "kind": "fullscreen",
            "vid_id": "P14_S20_08_F3_SHOWER_GROUT",
            "framework": "F3_SHOWER_RAIL_GROUT_MALE",
            "persona_id": "vn_husband_tester",
            "bgm_mood": "rhythm",
            "title_vi": "Ray cửa kính nhà tắm và ron gạch mốc đen lâu năm? Cọ 1 đường dội nước trắng sáng như mới #vesinh",
            "beats": [
                {
                    "beat": 1, "max_dur": 8.6,
                    "spoken_vi": "Ray trượt cửa kính nhà tắm nhà nào cũng đóng đầy cặn xà phòng mốc đen kiểu này! Đưa cây cọ khe bản dẹt này vào cọ mạnh rồi dội nước coi kết quả nè.",
                    "clips": [(c("MUSE07_S01", "V056_S01"), 0.2)],
                    "pill_bg": (14, 116, 144, 235),
                    "overlays": [
                        (0.0, 4.3, "Ray cửa kính nhà tắm đóng cặn mốc đen?", "TEST THẬT RAY KÍNH & RON GẠCH"),
                        (4.3, 9.0, "Cọ tới đâu bọt đẩy sạch đen · Dội nước sáng bóng!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 8.8,
                    "spoken_vi": "Tiếp tới đường ron gạch tường nhà tắm mốc đen lâu năm, đầu lông cứng chui vừa khít rãnh hai mili, chà vài giây xả nước khác biệt một trời một vực luôn!",
                    "clips": [(c("MUSE10_S01", "V023_S02"), 0.2)],
                    "overlays": [
                        (0.0, 4.4, "Đầu lông cứng khít rãnh ron gạch 2mm", None),
                        (4.4, 9.2, "Xả nước xong trắng sáng khác biệt rõ rệt!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 6.4,
                    "spoken_vi": "Nhỏ gọn mà giải quyết gọn toàn bộ góc khuất phòng tắm. Anh chị chốt combo năm cây mười cây ngay giỏ hàng góc trái đang giảm sâu nha!",
                    "clips": [(c("V056_S01", "V023_S02"), 0.0), (c("MUSE12_S01", "V023_S07"), 3.5)],
                    "overlays": [
                        (0.0, 3.2, "Giải quyết gọn mọi góc khuất phòng tắm", None),
                        (3.2, 6.8, "Combo 5-10 cây ưu đãi -50% · Giỏ hàng góc trái", None),
                    ],
                },
            ],
        },
        # 09 — F4 Store-A B2 Teal Top-65% Bathroom Special (Bé My)
        {
            "kind": "f4_b2",
            "vid_id": "P14_S20_09_F4_TEAL_BATHROOM",
            "persona_id": "vn_saigon_bestie",
            "bgm_mood": "upbeat_light",
            "headline": "NHÀ TẮM SẠCH KHÔNG TÌ VẾT!",
            "selling_point": "Chuyên trị lỗ tràn, ray kính, bản lề bồn cầu mốc đen",
            "price_line": "COMBO 5 / 10 CÂY PHÂN KHU SIÊU BỀN · SALE -50%",
            "bg_rgb": (10, 128, 122),
            "title_vi": "Nhà tắm sạch không tì vết nhờ cây cọ khe hợp kim 23cm chuyên trị lỗ tràn & ray kính #donnha",
            "narration_blocks": [
                (1, 5.8, "Bốn chỗ bẩn nhất phòng tắm mà bàn chải thường chịu thua nè mấy bà ơi! Từ lỗ tràn chậu rửa đóng nhớt đen tới chân vòi ố vàng."),
                (2, 6.5, "Đổi qua cây cọ khe nẹp hợp kim bản mảnh chui lọt ray cửa kính, cọ tới đâu bọt đẩy sạch đen tới đó, dội nhẹ nước là sáng bóng."),
                (3, 5.8, "Khe bản lề bồn cầu hay ron gạch tường mốc đen lâu năm chà vài giây cũng trắng phau không tốn sức."),
                (4, 5.5, "Sắm liền combo năm hoặc mười cây treo móc từng phòng cho sạch sẽ, bấm giỏ hàng góc trái nhận deal -50% ngay!"),
            ],
            "shot_clips": [
                (c("MUSE09_S01", "V052_S04"), 0.2, 3.0, 0.44),
                (c("V052_S03", "V023_S03"),   0.0, 2.7, 0.44),
                (c("MUSE07_S01", "V056_S01"), 3.2, 4.4, 0.45),
                (c("MUSE08_S01", "V052_S01"), 0.2, 2.8, 0.44),
                (c("MUSE10_S01", "V023_S02"), 3.0, 3.8, 0.44),
                (c("MUSE01_S01", "V052_S04"), 1.5, 2.8, 0.44),
                (c("V056_S02", "V052_S02"),   0.0, 2.4, 0.44),
                (c("MUSE12_S01", "V023_S07"), 3.2, 2.8, 0.44),
            ],
        },
        # 10 — F2 Hidden Filth Shock: Sink Overflow & Toilet Hinge (Minh Anh)
        {
            "kind": "fullscreen",
            "vid_id": "P14_S20_10_F2_HIDDEN_FILTH",
            "framework": "F2_HIDDEN_FILTH_SHOCK",
            "persona_id": "vn_genz_beauty",
            "bgm_mood": "slow_soft",
            "title_vi": "Lỗ tràn bồn rửa và khe bản lề bồn cầu bẩn hơn bạn nghĩ! Xem cây cọ khe này xử lý trong 5 giây #vesinh",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.5,
                    "spoken_vi": "Có ai để ý cái lỗ tràn bồn rửa mặt với viền nắp thoát nước nhà mình đóng đầy cặn đen hôi rình không? Bàn chải to chịu chết, chỉ cây cọ khe mảnh này luồn vô được thôi!",
                    "clips": [(c("MUSE09_S01", "V052_S05"), 0.2)],
                    "pill_bg": (190, 24, 93, 235),
                    "overlays": [
                        (0.0, 3.8, "Lỗ tràn bồn rửa đóng cặn đen đầy vi khuẩn?", "GÓC BẨN HAY BỊ QUÊN NHẤT!"),
                        (3.8, 7.8, "Đầu cọ siêu mảnh chui tọt vào rửa sạch bong!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.6,
                    "spoken_vi": "Tới cả khe bản lề nắp bồn cầu với viền chân sàn ố vàng lâu năm, đưa đầu lông cứng vô chà vài đường rồi xịt nước là trắng tinh như mới lắp.",
                    "clips": [(c("MUSE08_S01", "V023_S04"), 0.2)],
                    "overlays": [
                        (0.0, 3.8, "Khe bản lề bồn cầu & viền chân sàn ố vàng", None),
                        (3.8, 8.0, "Xịt nước nhẹ là trắng tinh như mới!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 6.6,
                    "spoken_vi": "Lông cọ cứng đều kẹp nẹp hợp kim siêu bền, chà chỗ bẩn xong xả nước là trôi sạch không bám mùi.",
                    "clips": [(c("V056_S03", "V052_S02"), 0.0), (c("V023_S04", "V056_S02"), 0.0), (c("V023_S07", "MUSE03_S01"), 0.0)],
                    "overlays": [
                        (0.0, 3.3, "Chà sạch khe bồn cầu không bám bẩn", None),
                        (3.3, 7.0, "Xả nước sạch tinh · Treo khô cực tiện", None),
                    ],
                },
                {
                    "beat": 4, "max_dur": 5.8,
                    "spoken_vi": "Mình khuyên thật nên lấy combo năm hoặc mười cây dùng riêng từng chỗ cho sạch, bấm giỏ hàng góc trái đang có deal -50% nha!",
                    "clips": [(c("MUSE12_S01", "V023_S07"), 0.4)],
                    "overlays": [
                        (0.0, 2.9, "Nên lấy combo 5-10 cây dùng riêng từng khu", None),
                        (2.9, 6.2, "Bấm giỏ hàng góc trái · Ưu đãi -50%", None),
                    ],
                },
            ],
        },
        # 11 — F3 Window Track + Fridge Seal + Balcony Rail (Chị Hà)
        {
            "kind": "fullscreen",
            "vid_id": "P14_S20_11_F3_WINDOW_FRIDGE",
            "framework": "F3_WINDOW_FRIDGE_BALCONY",
            "persona_id": "vn_hanoi_reviewer",
            "bgm_mood": "home_soft",
            "title_vi": "Gioăng cao su tủ lạnh và rãnh cửa sổ bám bụi mốc? Quẹt 1 đường bằng cọ khe hợp kim sạch tinh #giadung",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.6,
                    "spoken_vi": "Mấy chị mở gioăng cao su cánh tủ lạnh ra coi thử đi, bụi đen với vụn đồ ăn kẹt kín bên trong luôn! Dùng cây cọ khe bản dẹt này quẹt một đường sạch trơn không rách gioăng.",
                    "clips": [(c("MUSE11_S01", "V052_S06"), 0.2)],
                    "pill_bg": (5, 150, 105, 235),
                    "overlays": [
                        (0.0, 3.8, "Gioăng tủ lạnh kẹt bụi mốc đen khó lau?", "MẸO DỌN NHÀ CỰC NHÀN"),
                        (3.8, 8.0, "Quẹt 1 đường sạch trơn không rách cao su!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 8.6,
                    "spoken_vi": "Chưa hết đâu, sang rãnh cửa sổ nhôm đóng đất cát dày cộm, lông cứng luồn sâu đáy ray cọ sủi bọt rồi dội nhẹ ly nước là sáng bóng luôn nè!",
                    "clips": [(c("MUSE02_S01", "V056_S01"), 0.6)],
                    "overlays": [
                        (0.0, 4.3, "Rãnh cửa sổ đóng bụi đất lâu ngày", None),
                        (4.3, 9.0, "Cọ sủi bọt · Dội nhẹ nước sáng bóng như mới!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 6.4,
                    "spoken_vi": "Một cây dùng cho tủ lạnh, một cây dùng cửa sổ, thêm vài cây cho bếp và nhà tắm — lấy combo năm mười cây trong giỏ hàng góc trái siêu hời nha mấy chị!",
                    "clips": [(c("MUSE12_S01", "V023_S07"), 0.2)],
                    "overlays": [
                        (0.0, 3.2, "Phân riêng tủ lạnh, cửa sổ, bếp & nhà tắm", None),
                        (3.2, 6.8, "Combo 5-10 cây giảm -50% · Giỏ hàng góc trái", None),
                    ],
                },
            ],
        },
        # 12 — F4 Store-A B2 Warm Terracotta Top-65% Kitchen Special (Chị Lan)
        {
            "kind": "f4_b2",
            "vid_id": "P14_S20_12_F4_WARM_KITCHEN",
            "persona_id": "vn_saigon_mom",
            "bgm_mood": "upbeat_light",
            "headline": "DỌN BẾP SẠCH DẦU MỠ!",
            "selling_point": "Bếp gas · Lưới hút mùi · Mép chậu · Gioăng tủ lạnh",
            "price_line": "COMBO 5 / 10 CÂY PHÂN KHU SIÊU TIỆN · SALE -50%",
            "bg_rgb": (158, 66, 44),
            "title_vi": "Dọn bếp sạch bóng dầu mỡ từ viền bếp gas tới hút mùi & tủ lạnh bằng cọ khe hợp kim #donbep",
            "narration_blocks": [
                (1, 5.8, "Gian bếp bám dầu mỡ ở viền bếp gas với lưới hút mùi lau khăn cả tiếng không ra đâu mấy chị ơi!"),
                (2, 6.4, "Cứ đưa cây cọ khe hợp kim lông cứng này vào quẹt vài đường, từ bếp gas, hút mùi, gioăng tủ lạnh tới mép chậu rửa đều bật sạch dầu đen."),
                (3, 5.5, "Nẹp kim loại kẹp chắc tay ấn mạnh không gãy, rửa lại dưới vòi nước hai giây là sạch tinh."),
                (4, 5.4, "Chốt luôn combo năm hoặc mười cây phân riêng từng khu trong nhà, ưu đãi -50% ngay giỏ hàng góc trái!"),
            ],
            "shot_clips": [
                (c("MUSE05_S01", "V023_S05"), 0.2, 3.6, 0.44),
                (c("MUSE06_S01", "V052_S06"), 0.2, 3.4, 0.44),
                (c("MUSE11_S01", "V052_S05"), 0.2, 3.2, 0.44),
                (c("V023_S05", "MUSE05_S01"), 0.0, 2.5, 0.44),
                (c("V052_S06", "MUSE06_S01"), 0.0, 2.5, 0.44),
                (c("V023_S06", "V052_S05"),   0.0, 2.4, 0.44),
                (c("MUSE03_S01", "V023_S07"), 1.0, 3.0, 0.44),
                (c("MUSE12_S01", "V023_S07"), 0.2, 2.8, 0.44),
            ],
        },
        # 13 — F2 Quality Proof: Alloy Clamp vs Flimsy Plastic (Anh Hùng Male Boss)
        {
            "kind": "fullscreen",
            "vid_id": "P14_S20_13_F2_ALLOY_QUALITY",
            "framework": "F2_ALLOY_QUALITY_PROOF_MALE",
            "persona_id": "vn_warehouse_boss",
            "bgm_mood": "rhythm",
            "title_vi": "Đừng mua cọ nhựa mỏng dễ gãy! Cọ khe nẹp hợp kim dày dặn cọ ron gạch mạnh tay cực đầm #giadung",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.2,
                    "spoken_vi": "Mua cọ khe đừng ham mấy cây nhựa mỏng kẹp lỏng lẻo chà hai bữa bung hết lông anh chị ơi! Coi kỹ cây này có thanh nẹp hợp kim dày kẹp chết hàng lông cứng nè.",
                    "clips": [(c("MUSE03_S01", "V023_S07"), 0.1)],
                    "pill_bg": (30, 64, 175, 235),
                    "overlays": [
                        (0.0, 3.6, "Đừng ham cọ nhựa mỏng chà 2 bữa gãy bung!", "SOI KỸ NẸP HỢP KIM DÀY"),
                        (3.6, 7.6, "Nẹp hợp kim kẹp chết hàng lông cứng đều!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 8.2,
                    "spoken_vi": "Nhờ có nẹp hợp kim nên khi cọ đường ron gạch mốc đen hay khe cửa bám cặn cứng đầu, mình tì lực mạnh tay thoải mái mà lông không bị tòe cong.",
                    "clips": [(c("MUSE10_S01", "V056_S01"), 0.2)],
                    "overlays": [
                        (0.0, 4.1, "Tì lực mạnh tay cọ ron gạch không tòe lông", None),
                        (4.1, 8.6, "Xả nước xong đường ron trắng bật rõ rệt!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 6.4,
                    "spoken_vi": "Kho sẵn hàng giao nhanh, anh chị cứ lấy combo năm cây mười cây dùng thả ga khắp nhà, giá đang ưu đãi -50% trong giỏ hàng góc trái!",
                    "clips": [(c("V052_S03", "V023_S03"), 0.0), (c("MUSE12_S01", "V023_S07"), 0.3)],
                    "overlays": [
                        (0.0, 3.2, "Hơn hẳn bàn chải thường ở mọi góc hẹp", None),
                        (3.2, 6.8, "Combo 5-10 cây sẵn kho · Chốt deal -50%!", None),
                    ],
                },
            ],
        },
        # 14 — F1 Zone Separation: Why Every Home Needs Combo 5-10 (Chị Lan)
        {
            "kind": "fullscreen",
            "vid_id": "P14_S20_14_F1_ZONE_COMBO",
            "framework": "F1_ZONE_SEPARATION_COMBO",
            "persona_id": "vn_saigon_mom",
            "bgm_mood": "home_soft",
            "title_vi": "Lý do mỗi nhà nên có sẵn combo 5-10 cây cọ khe phân khu riêng: bếp, tủ lạnh, nhà tắm & bồn cầu #donnha",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Mấy chị đừng bao giờ dùng chung một cây cọ cho cả bồn cầu lẫn nhà bếp nha! Nhà em lúc nào cũng sắm sẵn combo năm mười cây treo móc chia khu đàng hoàng.",
                    "clips": [(c("MUSE12_S01", "V023_S07"), 0.1)],
                    "pill_bg": (10, 128, 122, 235),
                    "overlays": [
                        (0.0, 3.5, "Đừng dùng chung 1 cây cọ cho cả bếp & WC!", "MẸO PHÂN KHU SIÊU SẠCH"),
                        (3.5, 7.4, "Treo sẵn combo 5-10 cây chia riêng từng phòng", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.4,
                    "spoken_vi": "Hai cây để khu bếp chuyên chà viền bếp gas với gioăng tủ lạnh, dầu mỡ bụi kẹt quẹt phát sạch bong.",
                    "clips": [(c("MUSE05_S01", "V023_S05"), 0.3), (c("MUSE11_S01", "V052_S06"), 0.3)],
                    "overlays": [
                        (0.0, 3.7, "Khu bếp: Chuyên trị viền bếp gas bám dầu", None),
                        (3.7, 7.8, "Khu tủ lạnh: Quẹt sạch bụi trong gioăng cao su", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 7.8,
                    "spoken_vi": "Hai cây để nhà tắm chuyên trị ray kính với chân vòi, thêm hai cây riêng cho khe bản lề bồn cầu — chỗ nào ra chỗ nấy vừa sạch vừa đỡ mất vệ sinh!",
                    "clips": [(c("MUSE07_S01", "V056_S01"), 2.0), (c("MUSE08_S01", "V052_S01"), 0.3)],
                    "overlays": [
                        (0.0, 3.9, "Nhà tắm: Chà ray kính & chân vòi sáng bóng", None),
                        (3.9, 8.2, "Bồn cầu riêng biệt: Sạch sẽ, an toàn vệ sinh", None),
                    ],
                },
                {
                    "beat": 4, "max_dur": 5.2,
                    "spoken_vi": "Mua combo năm hoặc mười cây tính ra quá rẻ luôn, bấm giỏ hàng góc trái đang giảm -50% nha mấy chị!",
                    "clips": [(c("V023_S07", "MUSE12_S01"), 0.0)],
                    "overlays": [
                        (0.0, 5.6, "Combo 5-10 cây siêu tiết kiệm · Bấm giỏ hàng -50%", None),
                    ],
                },
            ],
        },
        # 15 — F4 Store-A B2 Ocean Navy Top-65% All-Home (Anh Tuấn Male)
        {
            "kind": "f4_b2",
            "vid_id": "P14_S20_15_F4_NAVY_ALLHOME",
            "persona_id": "vn_husband_tester",
            "bgm_mood": "rhythm",
            "headline": "CỌ 1 ĐƯỜNG SẠCH TẬN ĐÁY!",
            "selling_point": "Nẹp hợp kim dày · Lông cứng trị sạch mọi khe hẹp",
            "price_line": "COMBO 5 / 10 CÂY DÙNG CẢ NHÀ · DEAL -50%",
            "bg_rgb": (18, 72, 108),
            "title_vi": "Cọ 1 đường sạch tận đáy mọi khe hẹp từ bếp gas tới ray kính nhà tắm — test thật 8 góc #giadung",
            "narration_blocks": [
                (1, 5.6, "Mấy góc khe hẹp trong nhà bình thường lau mãi không tới, coi cây cọ khe nẹp hợp kim xử lý gọn nè anh chị!"),
                (2, 6.4, "Viền bếp gas bám dầu đen, ray kính nhà tắm mốc rêu, tới cả đường ron gạch tường đen sì chà vài giây dội nước là sáng bóng."),
                (3, 5.5, "Thêm khe lỗ tràn bồn rửa với bản lề bồn cầu cũng chui tọt vô đánh bật cặn bẩn dễ ợt."),
                (4, 5.4, "Hàng sẵn kho giao nhanh, chốt combo năm mười cây ngay giỏ hàng góc trái đang giảm -50% nha!"),
            ],
            "shot_clips": [
                (c("MUSE05_S01", "V023_S05"), 0.2, 3.0, 0.44),
                (c("MUSE07_S01", "V056_S01"), 3.5, 4.2, 0.45),
                (c("MUSE10_S01", "V023_S02"), 3.2, 3.6, 0.44),
                (c("MUSE09_S01", "V052_S05"), 0.2, 2.8, 0.44),
                (c("MUSE08_S01", "V052_S01"), 0.2, 2.8, 0.44),
                (c("MUSE06_S01", "V052_S06"), 0.2, 2.5, 0.44),
                (c("MUSE03_S01", "V023_S07"), 1.0, 2.6, 0.44),
                (c("MUSE12_S01", "V023_S07"), 0.3, 2.6, 0.44),
            ],
        },
        # 16 — F3 Old Moldy Tile Grout & Faucet Scale Revival (Chị Hà)
        {
            "kind": "fullscreen",
            "vid_id": "P14_S20_16_F3_GROUT_REVIVAL",
            "framework": "F3_TILE_GROUT_REVIVAL",
            "persona_id": "vn_hanoi_reviewer",
            "bgm_mood": "slow_soft",
            "title_vi": "Ron gạch phòng tắm mốc đen và chân vòi đóng phèn vàng? Đừng tốn tiền thuê thợ, cọ 1 phát trắng tinh #vesinh",
            "beats": [
                {
                    "beat": 1, "max_dur": 8.8,
                    "spoken_vi": "Nhà tắm ở lâu ngày đường ron gạch mốc đen sì nhìn cũ kỹ khó chịu cực kỳ! Không cần tốn tiền cạo ron lại đâu, dùng cây cọ khe lông cứng này chà dọc theo rãnh rồi xả nước coi trắng bật hẳn ra nè!",
                    "clips": [(c("MUSE10_S01", "V023_S02"), 0.1)],
                    "pill_bg": (22, 101, 52, 235),
                    "overlays": [
                        (0.0, 4.4, "Ron gạch phòng tắm mốc đen cũ kỹ?", "KHÔNG CẦN THUÊ THỢ CẠO RON!"),
                        (4.4, 9.2, "Chà 1 đường xả nước trắng bật rõ rệt!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.6,
                    "spoken_vi": "Chân vòi rửa mặt đóng cặn vàng phèn đen quanh mép đá cũng xử lý y chang luôn, đầu lông phẳng luồn sát chân vòi đẩy sạch cặn mà không làm trầy inox.",
                    "clips": [(c("MUSE01_S01", "V052_S04"), 0.2), (c("V052_S04", "V023_S03"), 0.0)],
                    "overlays": [
                        (0.0, 3.8, "Đầu lông phẳng luồn sát chân vòi rửa mặt", None),
                        (3.8, 8.0, "Đánh bay phèn vàng · Không trầy xước inox", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 6.2,
                    "spoken_vi": "Đầu tư nhỏ mà phòng tắm sáng bừng như nhà mới! Bấm giỏ hàng góc trái chốt combo năm hoặc mười cây ưu đãi -50% nha mấy chị!",
                    "clips": [(c("MUSE03_S01", "V023_S07"), 3.2), (c("V023_S07", "MUSE12_S01"), 0.0)],
                    "overlays": [
                        (0.0, 3.1, "Phòng tắm sáng bừng không tốn sức", None),
                        (3.1, 6.6, "Combo 5-10 cây giảm -50% · Giỏ hàng góc trái", None),
                    ],
                },
            ],
        },
        # 17 — F2 Weekend Deep-Clean 5 Forgotten Spots Checklist (Minh Anh)
        {
            "kind": "fullscreen",
            "vid_id": "P14_S20_17_F2_5SPOTS_CHECKLIST",
            "framework": "F2_5SPOTS_WEEKEND_CLEAN",
            "persona_id": "vn_genz_beauty",
            "bgm_mood": "upbeat_light",
            "title_vi": "Cuối tuần tổng vệ sinh 5 góc bẩn nhất hay bị bỏ quên chỉ với 1 combo cọ khe hợp kim #tongvesinh",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Cuối tuần dọn nhà nhớ cọ năm góc siêu bẩn này nha mấy bà! Số một là viền bếp gas dầu mỡ, số hai là rãnh gioăng tủ lạnh đầy bụi đen.",
                    "clips": [(c("MUSE05_S01", "V023_S05"), 0.3), (c("MUSE11_S01", "V052_S06"), 0.3)],
                    "pill_bg": (124, 58, 237, 235),
                    "overlays": [
                        (0.0, 3.5, "Góc 1: Viền bếp gas bám dầu mỡ lâu ngày", "CHECKLIST 5 GÓC BẨN CUỐI TUẦN"),
                        (3.5, 7.4, "Góc 2: Gioăng cao su tủ lạnh kẹt bụi đen", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.2,
                    "spoken_vi": "Số ba là lỗ tràn bồn rửa mặt đóng cặn nhớt, số bốn là ray cửa kính nhà tắm mốc rêu, cọ tới đâu bọt kéo sạch đen tới đó cực đã mắt!",
                    "clips": [(c("MUSE09_S01", "V052_S05"), 0.3), (c("MUSE07_S01", "V056_S01"), 3.2)],
                    "overlays": [
                        (0.0, 3.6, "Góc 3: Lỗ tràn bồn rửa đóng cặn nhớt", None),
                        (3.6, 7.6, "Góc 4: Ray cửa kính nhà tắm dội nước sáng bóng", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 7.4,
                    "spoken_vi": "Và số năm là khe bản lề bồn cầu với viền chân sàn, chà nhẹ vài giây trắng phau luôn. Mình dùng riêng từng cây trong combo năm mười cây, link ưu đãi ngay góc trái nha!",
                    "clips": [(c("MUSE08_S01", "V052_S01"), 0.3), (c("MUSE12_S01", "V023_S07"), 3.0)],
                    "overlays": [
                        (0.0, 3.7, "Góc 5: Khe bản lề bồn cầu chà vài giây trắng phau", None),
                        (3.7, 7.8, "Combo 5-10 cây phân khu · Deal -50% góc trái!", None),
                    ],
                },
            ],
        },
        # 18 — F4 Store-A B2 Emerald Forest Top-65% Combo-10 Value (Chị Lan)
        {
            "kind": "f4_b2",
            "vid_id": "P14_S20_18_F4_FOREST_COMBO10",
            "persona_id": "vn_saigon_mom",
            "bgm_mood": "home_soft",
            "headline": "COMBO 5-10 CÂY DỌN CẢ NHÀ!",
            "selling_point": "Phân khu bếp · Tủ lạnh · Cửa sổ · Phòng tắm cực sạch",
            "price_line": "NẸP HỢP KIM SIÊU BỀN · SĂN DEAL -50% NGAY",
            "bg_rgb": (16, 104, 72),
            "title_vi": "Combo 5-10 cây cọ khe hợp kim dọn sạch cả nhà, phân khu riêng treo móc cực gọn #giadung",
            "narration_blocks": [
                (1, 5.5, "Sắm một lần combo năm hoặc mười cây cọ khe hợp kim là dọn sạch từ bếp ra tới ban công luôn mấy chị ơi!"),
                (2, 6.2, "Lưới hút mùi dầu mỡ, rãnh cửa sổ bám bụi dày cộm hay lỗ tràn bồn rửa đóng nhớt đen cứ quẹt vài đường là sáng bóng."),
                (3, 5.6, "Thêm khe bản lề bồn cầu với viền chân vòi nữa, nẹp hợp kim dày dặn ấn mạnh không cong gãy."),
                (4, 5.2, "Chia riêng từng cây treo móc cực gọn, bấm giỏ hàng góc trái nhận ưu đãi -50% liền tay nha!"),
            ],
            "shot_clips": [
                (c("MUSE12_S01", "V023_S07"), 0.2, 3.4, 0.44),
                (c("MUSE06_S01", "V052_S06"), 0.2, 2.8, 0.44),
                (c("MUSE02_S01", "V056_S01"), 4.2, 4.2, 0.45),
                (c("MUSE09_S01", "V052_S05"), 0.2, 2.6, 0.44),
                (c("MUSE08_S01", "V052_S01"), 0.2, 2.6, 0.44),
                (c("V052_S04", "MUSE01_S01"), 0.0, 2.4, 0.44),
                (c("MUSE03_S01", "V023_S07"), 0.3, 2.6, 0.44),
                (c("V023_S07", "MUSE12_S01"), 0.0, 2.4, 0.42),
            ],
        },
        # 19 — F1 Short 19s High-Completion Punch (Bé My)
        {
            "kind": "fullscreen",
            "vid_id": "P14_S20_19_F1_SHORT_19S_PUNCH",
            "framework": "F1_SHORT_19S_COMPLETION",
            "persona_id": "vn_saigon_bestie",
            "bgm_mood": "upbeat_light",
            "title_vi": "19 giây test thật cây cọ khe hợp kim hot nhất bếp & nhà tắm — sạch tới từng rãnh nhỏ #donnha",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.4,
                    "spoken_vi": "Coi đã mắt chưa mấy bà! Ray cửa kính nhà tắm mốc đen sì chà nhẹ vài đường dội nước sáng bóng luôn nè!",
                    "clips": [(c("MUSE07_S01", "V056_S01"), 2.6)],
                    "pill_bg": (224, 49, 64, 235),
                    "overlays": [
                        (0.0, 3.2, "Ray cửa kính mốc đen? Chà nhẹ là sạch!", "TEST NHANH 19 GIÂY SIÊU ĐÃ"),
                        (3.2, 6.8, "Dội nước sáng bóng như vừa lắp mới!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 6.4,
                    "spoken_vi": "Tới viền bếp gas dầu mỡ hay đường ron gạch tường đen lâu năm, đầu lông cứng nẹp hợp kim đánh bay sạch trơn!",
                    "clips": [(c("MUSE05_S01", "V023_S05"), 0.3), (c("MUSE10_S01", "V023_S02"), 3.8)],
                    "overlays": [
                        (0.0, 3.2, "Viền bếp gas dầu mỡ bay sạch sau 1 quẹt", None),
                        (3.2, 6.8, "Ron gạch tường trắng bật rõ rệt!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.8,
                    "spoken_vi": "Chốt combo năm hoặc mười cây phân khu dùng cả năm siêu lời, bấm giỏ hàng góc trái nhận deal -50% ngay!",
                    "clips": [(c("MUSE12_S01", "V023_S07"), 0.2)],
                    "overlays": [
                        (0.0, 6.2, "Combo 5-10 cây phân khu · Deal -50% góc trái!", None),
                    ],
                },
            ],
        },
        # 20 — F1 Honest Direct Male Utility Review (Anh Hùng)
        {
            "kind": "fullscreen",
            "vid_id": "P14_S20_20_F1_MALE_HONEST",
            "framework": "F1_HONEST_MALE_UTILITY",
            "persona_id": "vn_warehouse_boss",
            "bgm_mood": "slow_soft",
            "title_vi": "Món đồ gia dụng nhỏ mà đáng tiền nhất phòng tắm & nhà bếp — combo cọ khe hợp kim 23cm #reviewgiadung",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Nói thật đây là món đồ dọn nhà nhỏ mà đáng tiền nhất mình từng mua! Bàn chải to kẹt cứng ngoài khe vòi chứ cây bản dẹt này luồn phát ăn ngay.",
                    "clips": [(c("V023_S03", "V052_S03"), 0.0), (c("MUSE08_S01", "V052_S01"), 0.3)],
                    "pill_bg": (15, 118, 110, 235),
                    "overlays": [
                        (0.0, 3.4, "Món đồ dọn nhà nhỏ mà đáng tiền nhất!", "REVIEW THẬT · KHÔNG PHÔ TRƯƠNG"),
                        (3.4, 7.2, "Luồn lọt từ khe vòi tới bản lề bồn cầu!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.6,
                    "spoken_vi": "Từ lưới hút mùi bếp bám dầu tới rãnh cửa sổ đóng đất cát lâu ngày, lông cứng nẹp hợp kim cọ mạnh tay không bị cong, dội nước cái sáng tinh.",
                    "clips": [(c("MUSE06_S01", "V052_S06"), 0.3), (c("MUSE02_S01", "V056_S01"), 4.2)],
                    "overlays": [
                        (0.0, 3.8, "Lưới hút mùi bám dầu chà nhẹ bật sạch", None),
                        (3.8, 8.0, "Rãnh cửa sổ dội nước sáng tinh như mới!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 6.2,
                    "spoken_vi": "Nhà nào cũng nên trữ sẵn combo năm hoặc mười cây phân khu bếp, cửa sổ với phòng tắm cho tiện. Giỏ hàng góc trái đang giảm -50%, anh chị chốt sớm nha!",
                    "clips": [(c("MUSE12_S01", "V023_S07"), 0.2)],
                    "overlays": [
                        (0.0, 3.1, "Trữ sẵn combo 5-10 cây phân khu cực tiện", None),
                        (3.1, 6.6, "Bấm giỏ hàng góc trái · Ưu đãi -50%", None),
                    ],
                },
            ],
        },
    ]


def build_batch_contact_overview(audit_6f_paths: list[Path], out_jpg: Path) -> None:
    """Stitch compact 3xN overview grids (max 5 videos per sheet) so Chief Agent can inspect all 14 cleanly."""
    from PIL import Image

    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    # Chunk into sheets of 4 videos (each video audit_6f resized to 900px wide for crisp visual check)
    chunk_sz = 4
    for ci in range(0, len(audit_6f_paths), chunk_sz):
        chunk = audit_6f_paths[ci : ci + chunk_sz]
        imgs = [Image.open(p).convert("RGB") for p in chunk]
        tw = 900
        resized = [im.resize((tw, int(im.height * tw / im.width))) for im in imgs]
        tot_h = sum(im.height + 16 for im in resized) + 16
        sheet = Image.new("RGB", (tw + 32, tot_h), (16, 20, 28))
        y = 16
        for im in resized:
            sheet.paste(im, (16, y))
            y += im.height + 16
        dst = out_jpg.parent / f"{out_jpg.stem}_part{ci // chunk_sz + 1}.jpg"
        sheet.save(dst, quality=86)
        print(f"[OVERVIEW_SHEET] {dst}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", default="", help="Optional comma-separated video IDs to render")
    ap.add_argument("--exclude-shots", default="", help="Comma-separated Muse shot stems to exclude if QC rejected")
    ap.add_argument("--force", action="store_true", help="Re-render even if MP4 already exists")
    args = ap.parse_args()

    excluded = {s.strip() for s in args.exclude_shots.split(",") if s.strip()}
    want_ids = {s.strip() for s in args.ids.split(",") if s.strip()}

    # Redirect audit output into dedicated s20 folder so 3FW audits stay untouched
    r3.AUDIT_DIR = AUDIT_DIR
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)

    specs = build_specs(excluded)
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
        build_batch_contact_overview(audit_sheets, AUDIT_DIR / "p14_s20_audit_overview.jpg")

    manifest_p = AUDIT_DIR / "p14_s20_manifest.json"
    manifest_p.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== ALL {len(specs)} SCALE-TO-20 #14 VIDEOS READY FOR RULE #9 AUDIT ===", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
