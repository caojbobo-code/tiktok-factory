#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V2 — #14 Crevice Brush Scale-to-20 Batch Renderer (Videos #07..#20 = 14 New Videos).

100% ZERO-AI-PLASTIC-FACE · 100% AUDIO-VISUAL TRUTHFULNESS (禁图文矛盾) · 0 REPEATED CLIPS PER VIDEO!
Uses ALL 19 visually verified zero-face #14 shots currently in `03_clean_shots/crevice_brush_vn/`:
  - Real verified (15): V023_S02 (shower rail), V023_S03 (faucet contrast), V023_S04 (toilet hinge),
    V023_S05 (gas stove), V023_S06 (kitchen sink), V023_S07 (tap rinse + wall hook),
    V052_S01 (toilet hinge), V052_S02 (toilet hinge clean), V052_S03 (old blue brush fail vs #14),
    V052_S04 (faucet yellow scale rinse), V052_S05 (sink rim sludge), V052_S06 (range hood slots),
    V056_S01 (shower glass rail), V056_S02 (toilet hinge water splash), V056_S03 (toilet base silicone)
  - Zero-face Muse HD verified (4): MUSE01_S01 (bathroom faucet mold scrub), MUSE02_S01 (10s window track scrub+rinse),
    MUSE03_S01 (alloy clamp bar + stiff bristle macro + tap rinse), MUSE06_S01 (range hood stainless grease scrub)
  - Strictly excludes quarantined `V023_S01` and face-shot `MUSE04_S01`!

Rotates all 6 Gemini VN voices, all 12 CC BY 4.0 BGMs (<=2 uses/track), and 5 diverse high-converting frameworks.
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


def _s(name: str) -> Path:
    return SHOTS_DIR / f"{name}.mp4"


def build_specs(_excluded: set[str] | None = None) -> list[dict]:
    return [
        # 07 — F3 Kitchen Grease Deep-Dive: Gas Stove + Range Hood + Sink Rim (Chị Lan)
        {
            "kind": "fullscreen",
            "vid_id": "P14_S20_07_F3_KITCHEN_DEEP",
            "framework": "F3_KITCHEN_GREASE_DEEP",
            "persona_id": "vn_saigon_mom",
            "bgm_mood": "home_soft",
            "title_vi": "Viền bếp gas và lưới hút mùi đóng dầu đen? 1 cây cọ khe hợp kim cọ sạch tinh trong 10 giây #giadung",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.6,
                    "spoken_vi": "Lưới lọc máy hút mùi nhà chị nào bám mỡ vàng khè kiểu này, lau khăn hoài không sạch thì coi nè! Chà nhẹ bằng cọ khe lông cứng bọt kéo bay dầu sáng bóng ngay.",
                    "clips": [(_s("MUSE06_S01"), 0.1)],
                    "pill_bg": (220, 38, 38, 235),
                    "overlays": [
                        (0.0, 3.8, "Lưới hút mùi đóng mỡ vàng lau không ra?", "MẸO CỌ BẾP SẠCH TINH"),
                        (3.8, 8.0, "Cọ khe lông cứng quẹt vài đường sáng bóng!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Tới viền bếp gas dầu cháy đen thui hay mép chậu rửa inox cũng vậy luôn, đầu lông mảnh luồn thẳng vô từng khe hẹp đánh bật sạch trơn.",
                    "clips": [(_s("V023_S05"), 0.0), (_s("V052_S05"), 0.0), (_s("V023_S06"), 0.0)],
                    "overlays": [
                        (0.0, 3.5, "Luồn thẳng viền bếp gas & mép chậu rửa", None),
                        (3.5, 7.4, "Mỡ vàng cặn đen bật sạch không cần cạy!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 7.0,
                    "spoken_vi": "Thân cọ có nẹp hợp kim kẹp chặt nên tì mạnh tay không cong gãy, chà xong xả nước hai giây là sạch tinh, lấy hẳn combo năm mười cây chia riêng từng khu nha mấy chị!",
                    "clips": [(_s("MUSE03_S01"), 0.2), (_s("V023_S07"), 0.0)],
                    "overlays": [
                        (0.0, 3.5, "Nẹp hợp kim kẹp chặt · Xả nước 2 giây sạch", None),
                        (3.5, 7.4, "Combo 5-10 cây phân khu · Deal -50% góc trái!", None),
                    ],
                },
            ],
        },
        # 08 — F3 Shower Glass Rail & Bathroom Faucet Deep-Proof (Anh Tuấn Male)
        {
            "kind": "fullscreen",
            "vid_id": "P14_S20_08_F3_SHOWER_RAIL",
            "framework": "F3_SHOWER_RAIL_MALE",
            "persona_id": "vn_husband_tester",
            "bgm_mood": "rhythm",
            "title_vi": "Ray cửa kính nhà tắm và chân vòi đóng phèn mốc đen? Cọ 1 đường dội nước trắng sáng như mới #vesinh",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Ray trượt cửa kính nhà tắm nhà nào cũng đóng đầy cặn xà phòng mốc đen kiểu này! Đưa cây cọ khe bản dẹt vào chà vài đường rồi xả nước sáng bóng luôn.",
                    "clips": [(_s("V056_S01"), 0.0), (_s("V023_S02"), 0.0)],
                    "pill_bg": (14, 116, 144, 235),
                    "overlays": [
                        (0.0, 3.4, "Ray cửa kính nhà tắm đóng cặn mốc đen?", "TEST THẬT RAY KÍNH & CHÂN VÒI"),
                        (3.4, 7.2, "Chà vài đường dội nước sáng bóng như mới!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.6,
                    "spoken_vi": "Coi tiếp chân vòi rửa mặt mốc đen quanh viền đá nè, đầu lông cứng nẹp hợp kim tì lực cực đầm tay, cọ tới đâu bọt đẩy bay cặn đen tới đó.",
                    "clips": [(_s("MUSE01_S01"), 0.1)],
                    "overlays": [
                        (0.0, 3.8, "Chân vòi rửa mặt mốc đen quanh viền đá", None),
                        (3.8, 8.0, "Nẹp hợp kim tì lực đầm tay · Bật sạch cặn!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 6.0,
                    "spoken_vi": "Nhỏ gọn mà dọn sạch toàn bộ góc khuất phòng tắm. Anh chị chốt combo năm cây mười cây ngay giỏ hàng góc trái đang giảm -50% nha!",
                    "clips": [(_s("V052_S04"), 0.0), (_s("V023_S07"), 0.0)],
                    "overlays": [
                        (0.0, 3.0, "Giải quyết gọn mọi góc khuất phòng tắm", None),
                        (3.0, 6.4, "Combo 5-10 cây ưu đãi -50% · Giỏ hàng góc trái", None),
                    ],
                },
            ],
        },
        # 09 — F4 Store-A B2 Teal Top-65% Bathroom 8-Spot Special (Bé My)
        {
            "kind": "f4_b2",
            "vid_id": "P14_S20_09_F4_TEAL_BATHROOM",
            "persona_id": "vn_saigon_bestie",
            "bgm_mood": "upbeat_light",
            "headline": "NHÀ TẮM SẠCH KHÔNG TÌ VẾT!",
            "selling_point": "Chuyên trị chân vòi, ray kính, bản lề bồn cầu mốc đen",
            "price_line": "COMBO 5 / 10 CÂY PHÂN KHU SIÊU BỀN · SALE -50%",
            "bg_rgb": (10, 128, 122),
            "title_vi": "Nhà tắm sạch không tì vết nhờ cây cọ khe hợp kim 23cm chuyên trị chân vòi & ray kính #donnha",
            "narration_blocks": [
                (1, 5.8, "Mấy góc bẩn nhất phòng tắm bàn chải thường chịu thua hết nha mấy bà! Từ chân vòi ố vàng tới ray cửa kính đóng cặn."),
                (2, 6.2, "Đổi qua cây cọ khe nẹp hợp kim bản mảnh luồn phát tới đáy khe, cọ tới đâu bọt kéo sạch đen tới đó."),
                (3, 5.6, "Tới khe bản lề bồn cầu hay viền chân sàn mốc đen lâu năm chà vài giây xả nước là trắng phau."),
                (4, 5.2, "Sắm liền combo năm hoặc mười cây treo móc từng phòng cho sạch sẽ, bấm giỏ hàng góc trái săn deal -50%!"),
            ],
            "shot_clips": [
                (_s("V052_S04"),   0.0, 2.8, 0.44),
                (_s("V052_S03"),   0.0, 2.6, 0.44),
                (_s("V056_S01"),   0.0, 2.8, 0.44),
                (_s("V052_S01"),   0.0, 2.6, 0.44),
                (_s("V023_S02"),   0.0, 2.8, 0.44),
                (_s("MUSE01_S01"), 1.0, 4.0, 0.45),
                (_s("V056_S02"),   0.0, 2.4, 0.44),
                (_s("V023_S07"),   0.0, 2.8, 0.42),
            ],
        },
        # 10 — F2 Hidden Filth Shock: Toilet Hinge & Silicone Base (Minh Anh)
        {
            "kind": "fullscreen",
            "vid_id": "P14_S20_10_F2_TOILET_SHOCK",
            "framework": "F2_TOILET_HIDDEN_FILTH",
            "persona_id": "vn_genz_beauty",
            "bgm_mood": "slow_soft",
            "title_vi": "Khe bản lề bồn cầu và viền chân sàn bẩn hơn bạn nghĩ! Xem cây cọ khe này xử lý trong 5 giây #vesinh",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Có ai để ý khe bản lề nắp bồn cầu nhà mình đóng mốc đen hôi rình không? Bàn chải to chịu chết, chỉ cây cọ khe bản dẹt này luồn vô sạch bong!",
                    "clips": [(_s("V052_S01"), 0.0), (_s("V023_S04"), 0.0)],
                    "pill_bg": (190, 24, 93, 235),
                    "overlays": [
                        (0.0, 3.4, "Khe bản lề bồn cầu đóng mốc đen đầy vi khuẩn?", "GÓC BẨN HAY BỊ QUÊN NHẤT!"),
                        (3.4, 7.2, "Đầu cọ siêu mảnh luồn vào cọ trắng phau!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Tới viền chân sàn bồn cầu ố vàng lâu năm, đưa lông cứng vào chà vài đường rồi dội nhẹ nước là trắng tinh như mới lắp.",
                    "clips": [(_s("V056_S03"), 0.0), (_s("V052_S02"), 0.0), (_s("V056_S02"), 0.0)],
                    "overlays": [
                        (0.0, 3.4, "Viền chân sàn bồn cầu ố vàng lâu năm", None),
                        (3.4, 7.2, "Dội nước nhẹ là trắng tinh như mới!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 6.8,
                    "spoken_vi": "Lông cọ cứng đều kẹp nẹp hợp kim siêu bền, xả nước hai giây là sạch tinh. Khuyên thật nên lấy combo năm mười cây dùng riêng từng khu trong giỏ hàng góc trái nha!",
                    "clips": [(_s("MUSE03_S01"), 0.4), (_s("V023_S07"), 0.0)],
                    "overlays": [
                        (0.0, 3.4, "Nẹp hợp kim siêu bền · Xả nước sạch tinh", None),
                        (3.4, 7.2, "Combo 5-10 cây dùng riêng từng khu · Deal -50%", None),
                    ],
                },
            ],
        },
        # 11 — F3 Window Track + Range Hood Unbroken Proof (Chị Hà)
        {
            "kind": "fullscreen",
            "vid_id": "P14_S20_11_F3_WINDOW_HOOD",
            "framework": "F3_WINDOW_TRACK_UNBROKEN",
            "persona_id": "vn_hanoi_reviewer",
            "bgm_mood": "home_soft",
            "title_vi": "Rãnh cửa sổ đóng đất cát lâu năm & lưới hút mùi bám dầu? 1 đường cọ dội nước sáng bóng #giadung",
            "beats": [
                {
                    "beat": 1, "max_dur": 8.6,
                    "spoken_vi": "Rãnh cửa sổ trượt nhà nào ở lâu cũng đóng bụi đất đen kịt kiểu này đúng không mấy chị? Coi cây cọ khe lông cứng luồn sâu đáy ray cọ sủi bọt rồi dội nhẹ ly nước sáng bóng nè!",
                    "clips": [(_s("MUSE02_S01"), 0.5)],
                    "pill_bg": (5, 150, 105, 235),
                    "overlays": [
                        (0.0, 4.3, "Rãnh cửa sổ đóng bụi đất đen kịt lâu năm?", "MẸO DỌN CỬA SỔ CỰC NHÀN"),
                        (4.3, 9.0, "Cọ sủi bọt · Dội nhẹ nước sáng bóng như mới!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.6,
                    "spoken_vi": "Dọn xong cửa sổ sang luôn bếp cọ lưới lọc máy hút mùi bám mỡ vàng khè, đầu lông phẳng trượt dọc từng khe inox đánh bay dầu mỡ sạch trơn.",
                    "clips": [(_s("MUSE06_S01"), 0.2)],
                    "overlays": [
                        (0.0, 3.8, "Lưới máy hút mùi bám mỡ vàng khè khó lau", None),
                        (3.8, 8.0, "Quẹt dọc khe inox bay sạch dầu mỡ!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.6,
                    "spoken_vi": "Một cây cho cửa sổ, một cây cho bếp, thêm vài cây cho nhà tắm — bấm giỏ hàng góc trái chốt combo năm mười cây ưu đãi -50% nha mấy chị!",
                    "clips": [(_s("V052_S06"), 0.0), (_s("V023_S07"), 0.0)],
                    "overlays": [
                        (0.0, 2.8, "Phân riêng cửa sổ, nhà bếp & phòng tắm", None),
                        (2.8, 6.0, "Combo 5-10 cây giảm -50% · Giỏ hàng góc trái", None),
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
            "selling_point": "Lưới hút mùi · Viền bếp gas · Mép chậu · Rãnh cửa",
            "price_line": "COMBO 5 / 10 CÂY PHÂN KHU SIÊU TIỆN · SALE -50%",
            "bg_rgb": (158, 66, 44),
            "title_vi": "Dọn bếp sạch bóng dầu mỡ từ lưới hút mùi, viền bếp gas tới mép chậu rửa bằng cọ khe hợp kim #donbep",
            "narration_blocks": [
                (1, 5.6, "Gian bếp bám dầu mỡ ở lưới hút mùi với viền bếp gas lau khăn cả tiếng không ra đâu mấy chị ơi!"),
                (2, 6.4, "Cứ đưa cây cọ khe hợp kim lông cứng vào quẹt vài đường, từ khe inox hút mùi, bếp gas tới mép chậu rửa đều bật sạch dầu đen."),
                (3, 5.6, "Tới cả rãnh cửa sổ bám bụi dày cộm cọ sủi bọt dội nước cũng sáng bóng, nẹp hợp kim ấn mạnh không cong gãy."),
                (4, 5.0, "Chốt luôn combo năm hoặc mười cây phân riêng từng khu trong nhà, ưu đãi -50% ngay giỏ hàng góc trái!"),
            ],
            "shot_clips": [
                (_s("MUSE06_S01"), 0.2, 3.8, 0.44),
                (_s("V023_S05"),   0.0, 2.5, 0.44),
                (_s("V052_S06"),   0.0, 2.6, 0.44),
                (_s("V052_S05"),   0.0, 2.5, 0.44),
                (_s("V023_S06"),   0.0, 2.4, 0.44),
                (_s("MUSE02_S01"), 4.2, 3.8, 0.45),
                (_s("MUSE03_S01"), 1.0, 2.8, 0.44),
                (_s("V023_S07"),   0.0, 2.4, 0.42),
            ],
        },
        # 13 — F2 Quality Proof: Alloy Clamp vs Flimsy Plastic (Anh Hùng Male Boss)
        {
            "kind": "fullscreen",
            "vid_id": "P14_S20_13_F2_ALLOY_QUALITY",
            "framework": "F2_ALLOY_QUALITY_PROOF_MALE",
            "persona_id": "vn_warehouse_boss",
            "bgm_mood": "rhythm",
            "title_vi": "Đừng mua cọ nhựa mỏng dễ gãy! Cọ khe nẹp hợp kim dày dặn cọ chân vòi & hút mùi cực đầm #giadung",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.2,
                    "spoken_vi": "Mua cọ khe đừng ham mấy cây nhựa mỏng kẹp lỏng lẻo chà hai bữa bung hết lông anh chị ơi! Coi kỹ cây này có thanh nẹp hợp kim dày kẹp chết hàng lông cứng nè.",
                    "clips": [(_s("MUSE03_S01"), 0.1)],
                    "pill_bg": (30, 64, 175, 235),
                    "overlays": [
                        (0.0, 3.6, "Đừng ham cọ nhựa mỏng chà 2 bữa gãy bung!", "SOI KỸ NẸP HỢP KIM DÀY"),
                        (3.6, 7.6, "Nẹp hợp kim kẹp chết hàng lông cứng đều!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.4,
                    "spoken_vi": "Bàn chải thường to quá kẹt cứng ngoài khe vòi chứ cây này bản dẹt cứng cáp, tì lực mạnh tay đánh bay mốc đen chân vòi thoải mái mà lông không tòe cong.",
                    "clips": [(_s("V052_S03"), 0.0), (_s("MUSE01_S01"), 1.0)],
                    "overlays": [
                        (0.0, 3.7, "Bàn chải thường kẹt cứng · Cọ khe luồn tới đáy", None),
                        (3.7, 7.8, "Tì lực mạnh đánh bay mốc đen không tòe lông!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 6.0,
                    "spoken_vi": "Kho sẵn hàng giao nhanh, anh chị cứ lấy combo năm cây mười cây dùng thả ga khắp nhà, giá đang ưu đãi -50% trong giỏ hàng góc trái!",
                    "clips": [(_s("MUSE06_S01"), 3.0), (_s("V023_S07"), 0.0)],
                    "overlays": [
                        (0.0, 3.0, "Cân gọn từ phòng tắm ra tới lưới hút mùi bếp", None),
                        (3.0, 6.4, "Combo 5-10 cây sẵn kho · Chốt deal -50%!", None),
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
            "title_vi": "Lý do mỗi nhà nên có sẵn combo 5-10 cây cọ khe phân khu riêng: bếp, cửa sổ, nhà tắm & bồn cầu #donnha",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.6,
                    "spoken_vi": "Mấy chị đừng bao giờ dùng chung một cây cọ cho cả bồn cầu lẫn nhà bếp nha! Nhà em luôn sắm combo năm mười cây chia khu treo móc đàng hoàng.",
                    "clips": [(_s("V023_S07"), 0.0), (_s("MUSE03_S01"), 0.3)],
                    "pill_bg": (10, 128, 122, 235),
                    "overlays": [
                        (0.0, 3.3, "Đừng dùng chung 1 cây cọ cho cả bếp & WC!", "MẸO PHÂN KHU SIÊU SẠCH"),
                        (3.3, 7.0, "Treo sẵn combo 5-10 cây chia riêng từng khu", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.6,
                    "spoken_vi": "Hai cây để khu bếp chuyên chà viền bếp gas với lưới máy hút mùi, thêm hai cây cho rãnh cửa sổ đóng bụi lâu ngày quẹt phát sáng bóng.",
                    "clips": [(_s("V023_S05"), 0.0), (_s("MUSE06_S01"), 0.4), (_s("MUSE02_S01"), 4.2)],
                    "overlays": [
                        (0.0, 3.8, "Khu bếp: Chuyên trị bếp gas & lưới hút mùi", None),
                        (3.8, 8.0, "Cửa sổ: Cọ sủi bọt dội nước sáng bóng!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 7.0,
                    "spoken_vi": "Còn lại để riêng nhà tắm cọ ray kính với khe bản lề bồn cầu — chỗ nào ra chỗ nấy vừa sạch vừa an toàn vệ sinh! Bấm giỏ hàng góc trái chốt combo -50% nha mấy chị!",
                    "clips": [(_s("V056_S01"), 0.0), (_s("V052_S01"), 0.0), (_s("V056_S02"), 0.0)],
                    "overlays": [
                        (0.0, 3.5, "Phòng tắm & WC tách riêng siêu vệ sinh", None),
                        (3.5, 7.4, "Combo 5-10 cây siêu hời · Giỏ hàng góc trái -50%", None),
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
            "title_vi": "Cọ 1 đường sạch tận đáy mọi khe hẹp từ hút mùi bếp tới ray kính & cửa sổ — test thật 8 góc #giadung",
            "narration_blocks": [
                (1, 5.6, "Mấy góc khe hẹp trong nhà bình thường lau mãi không tới, coi cây cọ khe nẹp hợp kim xử lý gọn nè anh chị!"),
                (2, 6.4, "Lưới hút mùi bám mỡ vàng, ray kính nhà tắm mốc rêu, tới rãnh cửa sổ bám bụi dày chà vài giây dội nước là sáng bóng."),
                (3, 5.5, "Thêm mép chậu rửa, chân vòi đóng phèn với khe bản lề bồn cầu cũng chui tọt vô đánh bật cặn bẩn dễ ợt."),
                (4, 5.2, "Hàng sẵn kho giao nhanh, chốt combo năm mười cây ngay giỏ hàng góc trái đang giảm -50% nha!"),
            ],
            "shot_clips": [
                (_s("MUSE06_S01"), 0.2, 3.2, 0.44),
                (_s("V056_S01"),   0.0, 2.6, 0.44),
                (_s("MUSE02_S01"), 4.0, 4.2, 0.45),
                (_s("V052_S05"),   0.0, 2.4, 0.44),
                (_s("MUSE01_S01"), 1.0, 3.0, 0.44),
                (_s("V052_S01"),   0.0, 2.4, 0.44),
                (_s("MUSE03_S01"), 0.5, 2.6, 0.44),
                (_s("V023_S07"),   0.0, 2.4, 0.42),
            ],
        },
        # 16 — F3 Faucet Scale & Mold Revival (Chị Hà)
        {
            "kind": "fullscreen",
            "vid_id": "P14_S20_16_F3_FAUCET_REVIVAL",
            "framework": "F3_FAUCET_SCALE_REVIVAL",
            "persona_id": "vn_hanoi_reviewer",
            "bgm_mood": "slow_soft",
            "title_vi": "Chân vòi rửa mặt đóng phèn vàng mốc đen lâu năm? Quẹt vài đường bằng cọ khe hợp kim trắng tinh #vesinh",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.6,
                    "spoken_vi": "Chân vòi rửa mặt ở lâu ngày cứ đóng phèn vàng với viền mốc đen nhìn cũ kỹ khó chịu cực kỳ! Đưa đầu lông cứng mảnh này luồn sát chân vòi chà nhẹ là bọt đẩy sạch bong.",
                    "clips": [(_s("MUSE01_S01"), 0.1)],
                    "pill_bg": (22, 101, 52, 235),
                    "overlays": [
                        (0.0, 3.8, "Chân vòi rửa mặt đóng phèn vàng mốc đen?", "SÁNG BÓNG KHÔNG TRẦY INOX!"),
                        (3.8, 8.0, "Luồn sát chân vòi chà nhẹ bọt kéo sạch đen!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Không cần cạy dao làm trầy inox hay xước đá đâu mấy chị, cặn vàng lâu năm cọ vài giây xả nước cái trôi sạch tinh, cả ray kính phòng tắm cũng sáng bừng luôn!",
                    "clips": [(_s("V052_S04"), 0.0), (_s("V023_S03"), 0.0), (_s("V023_S02"), 0.0)],
                    "overlays": [
                        (0.0, 3.5, "Xả nước trôi sạch phèn vàng · Không xước đá", None),
                        (3.5, 7.4, "Cả chân vòi & ray kính sáng bừng như mới!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.8,
                    "spoken_vi": "Đầu tư nhỏ mà phòng tắm sạch như mới lắp! Bấm giỏ hàng góc trái chốt combo năm hoặc mười cây ưu đãi -50% nha mấy chị!",
                    "clips": [(_s("MUSE03_S01"), 3.2), (_s("V023_S07"), 0.0)],
                    "overlays": [
                        (0.0, 2.9, "Xả nước sạch tinh · Treo móc gọn gàng", None),
                        (2.9, 6.2, "Combo 5-10 cây giảm -50% · Giỏ hàng góc trái", None),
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
                    "spoken_vi": "Cuối tuần dọn nhà nhớ cọ năm góc siêu bẩn này nha mấy bà! Số một là viền bếp gas dầu mỡ, số hai là khe lưới máy hút mùi bám đầy mỡ vàng.",
                    "clips": [(_s("V023_S05"), 0.0), (_s("MUSE06_S01"), 0.2)],
                    "pill_bg": (124, 58, 237, 235),
                    "overlays": [
                        (0.0, 3.5, "Góc 1: Viền bếp gas bám dầu mỡ lâu ngày", "CHECKLIST 5 GÓC BẨN CUỐI TUẦN"),
                        (3.5, 7.4, "Góc 2: Khe lưới máy hút mùi đầy mỡ vàng", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.4,
                    "spoken_vi": "Số ba là mép chậu rửa đóng cặn đen, số bốn là ray cửa kính nhà tắm mốc rêu, cọ tới đâu bọt kéo sạch tới đó cực đã mắt!",
                    "clips": [(_s("V052_S05"), 0.0), (_s("V056_S01"), 0.0)],
                    "overlays": [
                        (0.0, 3.7, "Góc 3: Mép chậu rửa đóng cặn đen khó lau", None),
                        (3.7, 7.8, "Góc 4: Ray cửa kính nhà tắm dội nước sáng bóng", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 7.0,
                    "spoken_vi": "Và số năm là khe bản lề bồn cầu chà nhẹ vài giây trắng phau luôn. Mình dùng riêng từng cây trong combo năm mười cây, deal -50% ngay góc trái nha!",
                    "clips": [(_s("V052_S01"), 0.0), (_s("V023_S07"), 0.0)],
                    "overlays": [
                        (0.0, 3.5, "Góc 5: Khe bản lề bồn cầu chà vài giây trắng phau", None),
                        (3.5, 7.4, "Combo 5-10 cây phân khu · Deal -50% góc trái!", None),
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
            "selling_point": "Phân khu bếp · Hút mùi · Cửa sổ · Phòng tắm cực sạch",
            "price_line": "NẸP HỢP KIM SIÊU BỀN · SĂN DEAL -50% NGAY",
            "bg_rgb": (16, 104, 72),
            "title_vi": "Combo 5-10 cây cọ khe hợp kim dọn sạch cả nhà, phân khu riêng treo móc cực gọn #giadung",
            "narration_blocks": [
                (1, 5.5, "Sắm một lần combo năm hoặc mười cây cọ khe hợp kim là dọn sạch từ bếp ra tới cửa sổ luôn mấy chị ơi!"),
                (2, 6.4, "Lưới hút mùi dầu mỡ, rãnh cửa sổ bám bụi dày cộm hay mép chậu rửa đóng cặn đen cứ quẹt vài đường là sáng bóng."),
                (3, 5.6, "Thêm khe bản lề bồn cầu với viền chân vòi nữa, nẹp hợp kim dày dặn ấn mạnh không cong gãy."),
                (4, 5.0, "Chia riêng từng cây treo móc cực gọn, bấm giỏ hàng góc trái nhận ưu đãi -50% liền tay nha!"),
            ],
            "shot_clips": [
                (_s("MUSE03_S01"), 0.2, 2.8, 0.44),
                (_s("MUSE06_S01"), 0.2, 3.2, 0.44),
                (_s("MUSE02_S01"), 4.2, 4.2, 0.45),
                (_s("V052_S05"),   0.0, 2.4, 0.44),
                (_s("V052_S01"),   0.0, 2.4, 0.44),
                (_s("V052_S04"),   0.0, 2.4, 0.44),
                (_s("V023_S02"),   0.0, 2.4, 0.44),
                (_s("V023_S07"),   0.0, 2.6, 0.42),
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
                    "spoken_vi": "Coi đã mắt chưa mấy bà! Rãnh cửa sổ mốc đen dày cộm chà vài đường dội ly nước sáng bóng như mới luôn nè!",
                    "clips": [(_s("MUSE02_S01"), 3.2)],
                    "pill_bg": (224, 49, 64, 235),
                    "overlays": [
                        (0.0, 3.2, "Rãnh cửa sổ đen kịt? Chà nhẹ là sạch!", "TEST NHANH 19 GIÂY SIÊU ĐÃ"),
                        (3.2, 6.8, "Dội nước sáng bóng như vừa lắp mới!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 6.2,
                    "spoken_vi": "Tới lưới hút mùi bám mỡ vàng hay chân vòi rửa mặt mốc đen, đầu lông cứng nẹp hợp kim đánh bay sạch trơn!",
                    "clips": [(_s("MUSE06_S01"), 0.5), (_s("MUSE01_S01"), 1.5)],
                    "overlays": [
                        (0.0, 3.1, "Lưới hút mùi mỡ vàng bay sạch sau 1 quẹt", None),
                        (3.1, 6.6, "Chân vòi mốc đen trắng sáng rõ rệt!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.4,
                    "spoken_vi": "Chốt combo năm hoặc mười cây phân khu dùng cả năm siêu lời, bấm giỏ hàng góc trái nhận deal -50% ngay!",
                    "clips": [(_s("V023_S07"), 0.0)],
                    "overlays": [
                        (0.0, 5.8, "Combo 5-10 cây phân khu · Deal -50% góc trái!", None),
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
                    "clips": [(_s("V023_S03"), 0.0), (_s("V023_S04"), 0.0)],
                    "pill_bg": (15, 118, 110, 235),
                    "overlays": [
                        (0.0, 3.4, "Món đồ dọn nhà nhỏ mà đáng tiền nhất!", "REVIEW THẬT · KHÔNG PHÔ TRƯƠNG"),
                        (3.4, 7.2, "Luồn lọt từ khe vòi tới bản lề bồn cầu!", None),
                    ],
                },
                {
                    "beat": 2, "max_dur": 7.4,
                    "spoken_vi": "Từ lưới hút mùi bếp bám dầu tới rãnh cửa sổ đóng đất cát lâu ngày, lông cứng nẹp hợp kim cọ mạnh tay không bị cong, dội nước cái sáng tinh.",
                    "clips": [(_s("MUSE06_S01"), 0.2), (_s("MUSE02_S01"), 4.2)],
                    "overlays": [
                        (0.0, 3.7, "Lưới hút mùi bám dầu chà nhẹ bật sạch", None),
                        (3.7, 7.8, "Rãnh cửa sổ dội nước sáng tinh như mới!", None),
                    ],
                },
                {
                    "beat": 3, "max_dur": 5.8,
                    "spoken_vi": "Nhà nào cũng nên trữ sẵn combo năm hoặc mười cây phân khu bếp, cửa sổ với phòng tắm cho tiện. Giỏ hàng góc trái đang giảm -50%, anh chị chốt sớm nha!",
                    "clips": [(_s("MUSE03_S01"), 0.4), (_s("V023_S07"), 0.0)],
                    "overlays": [
                        (0.0, 2.9, "Trữ sẵn combo 5-10 cây phân khu cực tiện", None),
                        (2.9, 6.2, "Bấm giỏ hàng góc trái · Ưu đãi -50%", None),
                    ],
                },
            ],
        },
    ]


def build_batch_contact_overview(audit_6f_paths: list[Path], out_jpg: Path) -> None:
    """Stitch compact overview grids (4 videos per sheet) so Chief Agent can visually audit every video."""
    from PIL import Image

    out_jpg.parent.mkdir(parents=True, exist_ok=True)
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
    ap.add_argument("--force", action="store_true", help="Re-render even if MP4 already exists")
    args = ap.parse_args()

    want_ids = {s.strip() for s in args.ids.split(",") if s.strip()}
    r3.SKU = "crevice_brush_vn"
    r3.SHOTS_DIR = SHOTS_DIR
    r3.PENDING_DIR = PENDING_DIR
    r3.AUD_ROOT = PENDING_DIR / "_audio_cache"
    r3.AUDIT_DIR = AUDIT_DIR
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)

    specs = build_specs()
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

    (AUDIT_DIR / "p14_s20_manifest.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== ALL {len(specs)} SCALE-TO-20 #14 VIDEOS READY FOR RULE #9 AUDIT ===", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
