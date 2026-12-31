#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V3 — Wave 2 Multi-Framework 100%-Pure-Muse Commercial Videos (6 SKUs × 3 = 18 Videos).

Expands our B-shop Pure-Muse matrix from 3 frameworks (Wave 1: Comment Bubble / Raw Long-Take / Scenario)
to **6 ORTHOGONAL EMPIRICAL FRAMEWORKS** directly from our 1,092-video study (`knowledge_base/09`):
  - Video #4 / SKU (`*_W2_F4_UNBOX`): 开箱测评+当场物理实证型 (60.9% #2 win rate + 576x live-proof rule)
  - Video #5 / SKU (`*_W2_F5_PRICE_CONTRAST`): 价格锚点脉冲 + 痛点旧法对比反差型 (93.3 #1 signal score)
  - Video #6 / SKU (`*_W2_F6_ASMR`): 现场 ASMR 真实物理原声型 (19.2% #2 audio archetype · ZERO TTS voiceover!)

Every video uses ONLY Pure-Muse HD shots (newly generated `MUSE_W2_UNBOX` + `MUSE_W2_PAIN` combined with
Wave-1 Pure-Muse bank), zero intra-video duplicate clips, exact live B-shop 50%-off pricing truth, and
Rule #9 UI-masked 6-frame audit sheets!
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "video_factory_v2"))

import render_p14_3frameworks as r3  # noqa: E402
from config import VAULT_ROOT  # noqa: E402
from render_p14_scale20 import build_batch_contact_overview  # noqa: E402
from vn_native_renderer_v3 import render_native_asmr_video, render_native_ugc_video  # noqa: E402

AUDIT_ROOT = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\9924a821-a521-42d5-9969-3f90b0e9d2c9\final_audit_all6_muse_wave2")


def _clean(sku: str, stem: str) -> Path:
    return VAULT_ROOT / "03_clean_shots" / sku / f"{stem}.mp4"


def _raw(sku: str, stem: str) -> Path:
    return VAULT_ROOT / "02_verified_raw" / sku / f"{stem}_xpMuse.mp4"


def build_wave2_video_specs() -> dict[str, list[dict]]:
    return {
        # ======================================================================
        # 1. #14 CREVICE BRUSH (`crevice_brush_vn`) — 24.9K-49.9K (-50%)
        # ======================================================================
        "crevice_brush_vn": [
            {
                "kind": "ugc",
                "style_mode": "unboxing_proof",
                "vid_id": "P14_W2_F4_UNBOX",
                "persona_id": "vn_saigon_bestie",
                "bgm_mood": "none",
                "title_vi": "Đập hộp combo 5 cây bàn chải khe nẹp hợp kim siêu cứng & test chà thẳng khe bếp cháy đen tại chỗ #unboxing",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Mới nhận gói combo năm cây bàn chải khe về mình bóc ra test liền cho mấy bà coi nè! Cầm chắc tay lắm, có thanh nẹp hợp kim bạc giữ hàng lông đen cứng ngắc không hề bị xòe mềm.",
                        "clips": [(_clean("crevice_brush_vn", "MUSE_W2_UNBOX"), 0.0)],
                        "overlays": [(0.0, 3.65, "Đập hộp thực tế combo 5 cây nẹp hợp kim", False)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Test luôn vô khe bếp ga đóng mỡ cháy đen kịt nhà mình, chà mạnh mấy đường bọt kéo sạch trơn hết vết bẩn cũ! Combo năm đến mười cây đang giảm -50% từ 24.9K ngay góc trái nha!",
                        "clips": [(_clean("crevice_brush_vn", "MUSE_AI_01"), 0.0)],
                        "overlays": [(0.0, 3.65, "Test thật khe bếp dầu mỡ · Sạch bong 5 giây", False), (3.85, 8.0, "Combo 5-10 cây từ 24.9K góc trái (-50%)", False)],
                    },
                ],
            },
            {
                "kind": "ugc",
                "style_mode": "price_anchor",
                "vid_id": "P14_W2_F5_PRICE_CONTRAST",
                "persona_id": "vn_husband_tester",
                "bgm_mood": "none",
                "price_tag": "Deal -50% · Combo 5 cây chỉ 24.9K",
                "title_vi": "Lau khăn hoài không sạch rãnh bồn rửa đen kịt? Đổi qua bàn chải khe nẹp hợp kim chỉ 5K/cây sạch tức thì #donnha",
                "beats": [
                    {
                        "beat": 1, "max_dur": 9.4,
                        "spoken_vi": "Đừng lấy khăn ướt lau mấy cái rãnh bồn rửa chén nữa mấy anh chị ơi, càng lau bẩn càng nhét sâu vô kẽ! Đổi qua cây bàn chải khe bản mỏng lông cứng này chà mấy giây là bọt kéo sạch tinh đường ron trắng bóc liền.",
                        "clips": [(_clean("crevice_brush_vn", "MUSE_W2_PAIN"), 0.0)],
                        "overlays": [(0.0, 4.2, None, True)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Chà xong xả dưới vòi nước hai giây sạch trơn không bám bẩn. Tính ra combo năm cây chưa tới năm nghìn một cây, bấm giỏ hàng góc trái chốt ngay deal giảm nửa giá nha!",
                        "clips": [(_clean("crevice_brush_vn", "MUSE03_S01"), 0.0)],
                        "overlays": [(0.0, 3.65, "Tính ra ~5K/cây · Dùng riêng bếp & nhà tắm", False), (3.85, 8.0, "Combo 5-10 cây 24.9K-49.9K góc trái", False)],
                    },
                ],
            },
            {
                "kind": "asmr",
                "vid_id": "P14_W2_F6_ASMR",
                "soft_bgm_mood": "none",
                "title_vi": "ASMR dọn sạch rãnh bồn rửa & ray kính nhà tắm đen kịt mốc bẩn cực đã tai — bàn chải khe lông cứng #asmrcleaning",
                "raw_clips": [
                    (_raw("crevice_brush_vn", "MUSE_W2_PAIN"), 0.0, 9.6),
                    (_raw("crevice_brush_vn", "MUSE_AI_02"), 0.0, 9.6),
                ],
                "overlays": [
                    (0.2, 3.8, "ASMR dọn rãnh bồn rửa & ray cửa kính siêu đã", "Combo 5-10 cây · 24.9K-49.9K"),
                    (11.0, 15.2, "Lông cứng nẹp hợp kim · Xả nước sạch bóng", None),
                    (15.5, 19.0, "Bấm giỏ hàng góc trái deal -50%", None),
                ],
            },
        ],

        # ======================================================================
        # 2. #07 STAINLESS Y-PEELER (`peeler_stainless_y_vn`) — 42K / 70K (-50%)
        # ======================================================================
        "peeler_stainless_y_vn": [
            {
                "kind": "ugc",
                "style_mode": "unboxing_proof",
                "vid_id": "P07_W2_F4_UNBOX",
                "persona_id": "vn_saigon_bestie",
                "bgm_mood": "none",
                "title_vi": "Bóc gói combo 2 cây dao bào chữ Y inox nguyên khối test gọt cà rốt & đu đủ xanh vỏ cứng liền tay #unboxing",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Nhận gói combo hai cây dao bào inox về khui ra test ngay cho mấy chị coi nè! Thân đúc thép nguyên khối rỗng cầm cực đầm tay, lưỡi bản rộng năm phẩy ba xen kéo lên cà rốt ngọt lịm luôn.",
                        "clips": [(_clean("peeler_stainless_y_vn", "MUSE_W2_UNBOX"), 0.0)],
                        "overlays": [(0.0, 3.65, "Đập hộp thực tế combo 2 cây inox đúc nguyên khối", False)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Thử qua trái đu đủ xanh vỏ dày cứng cũng đi một đường mỏng tang không hề khựng lưỡi! Một cây 42K, lấy combo hai cây chỉ 70K ngay giỏ hàng góc trái nha!",
                        "clips": [(_clean("peeler_stainless_y_vn", "MUSE_AI_01"), 0.0)],
                        "overlays": [(0.0, 3.65, "Gọt đu đủ xanh vỏ cứng siêu mượt", False), (3.85, 8.0, "1 cây 42K · Combo 2 cây 70K góc trái", False)],
                    },
                ],
            },
            {
                "kind": "ugc",
                "style_mode": "price_anchor",
                "vid_id": "P07_W2_F5_PRICE_CONTRAST",
                "persona_id": "vn_saigon_mom",
                "bgm_mood": "none",
                "price_tag": "Deal -50% · Combo 2 cây chỉ 70K",
                "title_vi": "Bỏ ngay dao bào nhựa dễ gãy! Lên đời dao bào inox nguyên khối 35K/cây gọt xoài xanh vỏ dày trơn tuột #nhabep",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Ai còn xài dao bào cán nhựa gọt xoài xanh với củ cứng hay kẹt lưỡi, lỏng cán thì đổi liền qua em inox đúc nguyên khối này nha! Kéo phát nào dải vỏ bay ngọt phát đó không tốn sức.",
                        "clips": [(_clean("peeler_stainless_y_vn", "MUSE_W2_PAIN"), 0.0)],
                        "overlays": [(0.0, 4.0, None, True)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Dùng xong xả nước hai giây sạch bong, không gỉ sét không mốc. Combo hai cây có bảy mươi nghìn tính ra ba lăm nghìn một cây dùng cả chục năm, chốt ngay góc trái nha!",
                        "clips": [(_clean("peeler_stainless_y_vn", "MUSE_AI_04"), 0.0)],
                        "overlays": [(0.0, 3.65, "Chỉ 35K/cây khi mua combo 2 · Bền cả chục năm", False), (3.85, 8.0, "1 cây 42K · Combo 2 cây 70K góc trái", False)],
                    },
                ],
            },
            {
                "kind": "asmr",
                "vid_id": "P07_W2_F6_ASMR",
                "soft_bgm_mood": "none",
                "title_vi": "ASMR gọt xoài xanh, khoai lang vỏ dày & xả nước dao bào inox nguyên khối bản rộng 5.3cm cực đã tai #asmrkitchen",
                "raw_clips": [
                    (_raw("peeler_stainless_y_vn", "MUSE_W2_PAIN"), 0.0, 7.8),
                    (_raw("peeler_stainless_y_vn", "MUSE_AI_02"), 0.0, 7.8),
                    (_raw("peeler_stainless_y_vn", "MUSE_AI_04"), 0.0, 7.6),
                ],
                "overlays": [
                    (0.2, 3.8, "ASMR gọt vỏ siêu mỏng · Lưỡi inox 5.3cm", "1 cây 42K · Combo 2 cây 70K"),
                    (10.0, 14.2, "Gọt khoai củ vỏ dày không kẹt lưỡi", None),
                    (18.0, 22.8, "Inox nguyên khối · Deal -50% góc trái", None),
                ],
            },
        ],

        # ======================================================================
        # 3. #01B BATHROOM MAGIC ERASER (`bathroom_magic_eraser_vn`) — 17.9K / 49K
        # ======================================================================
        "bathroom_magic_eraser_vn": [
            {
                "kind": "ugc",
                "style_mode": "unboxing_proof",
                "vid_id": "P01B_W2_F4_UNBOX",
                "persona_id": "vn_saigon_bestie",
                "bgm_mood": "none",
                "title_vi": "Khui combo 3 miếng mút nhám 5 lớp lõi xanh test thẳng lên vách kính nhà tắm mờ cặn canxi chỉ bằng nước lã #unboxing",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Đập hộp combo ba miếng mút nhám lõi xanh mới về mình đem vô nhà tắm test ngay nè mấy chị! Nhìn cấu tạo năm lớp dày dặn, nhúng mỗi nước sạch quẹt chân vòi inox phát sáng liền.",
                        "clips": [(_clean("bathroom_magic_eraser_vn", "MUSE_W2_UNBOX"), 0.0)],
                        "overlays": [(0.0, 3.65, "Đập hộp 3 miếng mút nhám 5 lớp lõi xanh", False)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Chà tiếp lên vách kính nhà tắm mờ đục cặn canxi lâu năm, không cần xịt hóa chất cay mắt mà kính trong veo tức thì! Một miếng 17.9K, combo ba miếng 49K ngay góc trái nha!",
                        "clips": [(_clean("bathroom_magic_eraser_vn", "MUSE_AI_01"), 0.0)],
                        "overlays": [(0.0, 3.65, "Chỉ cần nước sạch · Bay sạch cặn canxi", False), (3.85, 8.0, "1 miếng 17.9K · Combo 3 miếng 49K góc trái", False)],
                    },
                ],
            },
            {
                "kind": "ugc",
                "style_mode": "price_anchor",
                "vid_id": "P01B_W2_F5_PRICE_CONTRAST",
                "persona_id": "vn_husband_tester",
                "bgm_mood": "none",
                "price_tag": "Deal -50% · Chỉ 17.9K / Combo 3 chỉ 49K",
                "title_vi": "Tốn cả trăm nghìn hóa chất tẩy cặn không ăn thua? Miếng mút lõi xanh 17.9K nhúng nước lã chà hoa sen sáng soi gương!",
                "beats": [
                    {
                        "beat": 1, "max_dur": 9.4,
                        "spoken_vi": "Coi sự khác biệt một trời một vực giữa bên chưa chà với bên vừa chà nè anh chị! Cây sen tắm đóng cặn vôi trắng xóa lâu năm mà không cần chai tẩy rửa nồng mùi, chỉ nhúng miếng mút lõi xanh vô nước lã chà qua là inox sáng soi gương.",
                        "clips": [(_clean("bathroom_magic_eraser_vn", "MUSE_W2_PAIN"), 0.0)],
                        "overlays": [(0.0, 4.2, None, True)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Lõi xốp xanh năm lớp bóp không bở nát, xài lại được rất nhiều lần. Một miếng có 17.9K, lấy combo ba miếng 49K xài cả năm ngay giỏ hàng góc trái nha!",
                        "clips": [(_clean("bathroom_magic_eraser_vn", "MUSE_AI_04"), 0.0)],
                        "overlays": [(0.0, 3.65, "Không hóa chất cay mắt · Tái sử dụng bền bỉ", False), (3.85, 8.0, "1 miếng 17.9K · Combo 3 miếng 49K góc trái", False)],
                    },
                ],
            },
            {
                "kind": "asmr",
                "vid_id": "P01B_W2_F6_ASMR",
                "soft_bgm_mood": "none",
                "title_vi": "ASMR đánh bay cặn vôi trắng trên sen tắm & vòi inox chỉ bằng nước sạch — sáng bóng như mới lắp #asmrcleaning",
                "raw_clips": [
                    (_raw("bathroom_magic_eraser_vn", "MUSE_W2_PAIN"), 0.0, 9.6),
                    (_raw("bathroom_magic_eraser_vn", "MUSE_AI_02"), 0.0, 9.6),
                ],
                "overlays": [
                    (0.2, 3.8, "ASMR tẩy cặn canxi chỉ bằng nước sạch", "1 miếng 17.9K · 3 miếng 49K"),
                    (11.0, 15.2, "Vòi inox & sen tắm sáng soi gương tức thì", None),
                    (15.5, 19.0, "Deal -50% ngay giỏ hàng góc trái", None),
                ],
            },
        ],

        # ======================================================================
        # 4. #04 PU BODY LOTION APPLICATOR (`pu_lotion_applicator_vn`) — 64K / 107K / 150K
        # ======================================================================
        "pu_lotion_applicator_vn": [
            {
                "kind": "ugc",
                "style_mode": "unboxing_proof",
                "vid_id": "P04_W2_F4_UNBOX",
                "persona_id": "vn_genz_beauty",
                "bgm_mood": "none",
                "title_vi": "Unbox set 3 miếng bông mút da PU bản trơn không in hình: Mặt PU trắng mịn 0 hút kem, tán kem body cực sướng #unboxing",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Unbox nhanh set ba miếng bông mút thoa kem body da PU mới về nè mấy bà! Bản nhà mình là màu trơn sang xịn đủ vàng đỏ xanh, quai thun đen ôm chắc tay, mặt PU trắng sờ mịn tưng mà không hề thấm hút kem.",
                        "clips": [(_clean("pu_lotion_applicator_vn", "MUSE_W2_UNBOX"), 0.0)],
                        "overlays": [(0.0, 3.65, "Unbox set 3 màu trơn · Mặt PU trắng 0 hút kem", False)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Lướt thử kem dưỡng thể lên chân hai đường là kem tiệp mịn bóng khỏe, tay khô ráo sạch tinh! Một miếng 64K, combo hai miếng 107K ngay góc trái nha!",
                        "clips": [(_clean("pu_lotion_applicator_vn", "MUSE_AI_02"), 0.0)],
                        "overlays": [(0.0, 3.65, "Tán mịn không vệt trắng · Tay khô ráo sạch tinh", False), (3.85, 8.0, "1 miếng 64K · Combo 2 miếng 107K góc trái", False)],
                    },
                ],
            },
            {
                "kind": "ugc",
                "style_mode": "price_anchor",
                "vid_id": "P04_W2_F5_PRICE_CONTRAST",
                "persona_id": "vn_saigon_bestie",
                "bgm_mood": "none",
                "price_tag": "Deal -50% · 1 miếng 64K / Combo 2 chỉ 107K",
                "title_vi": "Bôi kem body bằng tay vừa bết kẽ móng vừa hao kem? Đổi qua bông mút da PU bản to 15cm lướt 2 đường mịn mướt!",
                "beats": [
                    {
                        "beat": 1, "max_dur": 9.4,
                        "spoken_vi": "Mấy bà thấy cảnh bôi kem dưỡng thể bằng tay vừa bết dính kẽ móng vừa loang lổ không đều chưa? Xỏ tay vô em bông mút da PU bản to mười lăm xen này lướt hai đường là kem thấm mịn đều tăm tắp, ngón tay khô ráo cầm điện thoại liền được luôn!",
                        "clips": [(_clean("pu_lotion_applicator_vn", "MUSE_W2_PAIN"), 0.0)],
                        "overlays": [(0.0, 4.2, None, True)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Dùng tán kem chống nắng nâng tông cánh tay buổi sáng cũng mượt không vệt trắng. Một miếng 64K, lấy combo hai miếng 107K dùng riêng ngày đêm siêu hời ngay góc trái nha!",
                        "clips": [(_clean("pu_lotion_applicator_vn", "MUSE_AI_03"), 0.0)],
                        "overlays": [(0.0, 3.65, "Dùng cho dưỡng thể + chống nắng + nâng tông", False), (3.85, 8.0, "1 miếng 64K · 2 miếng 107K · Set 3 150K", False)],
                    },
                ],
            },
            {
                "kind": "asmr",
                "vid_id": "P04_W2_F6_ASMR",
                "soft_bgm_mood": "slow_soft",
                "title_vi": "Thư giãn cuối ngày: Tán kem dưỡng thể & chống nắng body siêu mượt không dính tay với bông mút da PU 3 màu #bodycare",
                "raw_clips": [
                    (_raw("pu_lotion_applicator_vn", "MUSE_W2_UNBOX"), 0.0, 7.8),
                    (_raw("pu_lotion_applicator_vn", "MUSE_W2_PAIN"), 0.0, 9.6),
                ],
                "overlays": [
                    (0.2, 3.8, "Mặt PU trắng chống thấm · 0 hút hao kem body", "1 miếng 64K · Combo 2 chỉ 107K"),
                    (9.5, 13.8, "Lướt nhẹ mịn đều · Bàn tay khô ráo sạch tinh", None),
                    (14.1, 17.2, "Chốt deal -50% ngay giỏ hàng góc trái", None),
                ],
            },
        ],

        # ======================================================================
        # 5. #06 DOUBLE-LAYER VOLUME MAGIC COMB (`volume_magic_comb_vn`) — 44K / 70K / 105K
        # ======================================================================
        "volume_magic_comb_vn": [
            {
                "kind": "ugc",
                "style_mode": "unboxing_proof",
                "vid_id": "P06_W2_F4_UNBOX",
                "persona_id": "vn_genz_beauty",
                "bgm_mood": "none",
                "title_vi": "Khui gói combo 2 cây lược 2 tầng bản thon màu trà khói & test nâng chân tóc xẹp phồng tự nhiên sau 3 giây #unboxing",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Mới nhận combo hai cây lược phồng màu trà khói mình bóc ra soi cận cho mấy bà coi nè! Bản thon nhựa trong suốt cực xinh, hai tầng răng cao thấp đầu bi tròn mềm không đau da đầu.",
                        "clips": [(_clean("volume_magic_comb_vn", "MUSE_W2_UNBOX"), 0.0)],
                        "overlays": [(0.0, 3.65, "Unbox combo 2 cây bản thon màu trà khói", False)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Đưa thẳng sát đỉnh đầu đang xẹp lép nâng nhẹ ba đường là chân tóc phồng tự nhiên dày hẳn ra mà không cần máy sấy! Một cây 44K, combo hai cây chỉ 70K ngay góc trái nha!",
                        "clips": [(_clean("volume_magic_comb_vn", "MUSE_AI_01"), 0.0)],
                        "overlays": [(0.0, 3.65, "Chải 3 giây chân tóc phồng tự nhiên", False), (3.85, 8.0, "1 cây 44K · Combo 2 cây 70K góc trái", False)],
                    },
                ],
            },
            {
                "kind": "ugc",
                "style_mode": "price_anchor",
                "vid_id": "P06_W2_F5_PRICE_CONTRAST",
                "persona_id": "vn_saigon_bestie",
                "bgm_mood": "none",
                "price_tag": "Deal -50% · 1 cây 44K / Combo 2 chỉ 70K",
                "title_vi": "Tóc mỏng rẽ ngôi giữa xẹp dính da đầu? Chải ngược 3 giây bằng lược 2 tầng 35K/cây phồng đỉnh đầu liền không hại tóc!",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Tóc mỏng rẽ ngôi giữa mà xẹp lép dính sát da đầu nhìn mặt kém sang hẳn luôn mấy bà! Thay vì bấm nhiệt cháy tóc, cứ đưa cây lược hai tầng này đẩy nhẹ chân ngôi ba phát là đỉnh đầu phồng bồng bềnh liền.",
                        "clips": [(_clean("volume_magic_comb_vn", "MUSE_W2_PAIN"), 0.0)],
                        "overlays": [(0.0, 4.0, None, True)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Bản thon nhỏ gọn nhét gọn túi xách mini mang đi làm cực tiện. Combo hai cây chỉ 70K tính ra có 35K một cây, bấm giỏ hàng góc trái chốt ngay deal -50% nha!",
                        "clips": [(_clean("volume_magic_comb_vn", "MUSE_AI_04"), 0.0)],
                        "overlays": [(0.0, 3.65, "Chỉ 35K/cây · 1 cây ở nhà, 1 cây bỏ túi", False), (3.85, 8.0, "1 cây 44K · Combo 2 cây 70K góc trái", False)],
                    },
                ],
            },
            {
                "kind": "asmr",
                "vid_id": "P06_W2_F6_ASMR",
                "soft_bgm_mood": "slow_soft",
                "title_vi": "Chải nhẹ 3 giây cứu tóc xẹp ngôi giữa & tóc đội nón bảo hiểm — lược 2 tầng màu trà khói êm da đầu #tocphong",
                "raw_clips": [
                    (_raw("volume_magic_comb_vn", "MUSE_W2_PAIN"), 0.0, 7.8),
                    (_raw("volume_magic_comb_vn", "MUSE_AI_03"), 0.0, 7.8),
                ],
                "overlays": [
                    (0.2, 3.8, "Ngôi giữa xẹp dính? Nâng 3 đường phồng liền", "1 cây 44K · Combo 2 cây 70K"),
                    (8.8, 12.6, "Tháo mũ bảo hiểm rút túi chải lại trong 3 giây", None),
                    (12.9, 15.4, "Bản thon 2 tầng · Deal -50% góc trái", None),
                ],
            },
        ],

        # ======================================================================
        # 6. #N8 NANO CRYSTAL HAIR REMOVER (`nano_hair_remover_vn`) — 64K / 107K
        # ======================================================================
        "nano_hair_remover_vn": [
            {
                "kind": "ugc",
                "style_mode": "unboxing_proof",
                "vid_id": "PN8_W2_F4_UNBOX",
                "persona_id": "vn_genz_beauty",
                "bgm_mood": "none",
                "title_vi": "Unbox combo 2 cục đá tẩy lông thủy tinh nano màu trắng: Soi mặt kính nhám siêu mịn & test xoay sạch lông trên chân #unboxing",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Khui hộp combo hai cục đá thủy tinh nano màu trắng mới về nè mấy bà ơi! Vỏ trắng lì bo cong cầm cực ôm tay, lật mặt kính nano nhám siêu mịn dưới nắng nhìn xịn mịn không sắc bén chút nào.",
                        "clips": [(_clean("nano_hair_remover_vn", "MUSE_W2_UNBOX"), 0.0)],
                        "overlays": [(0.0, 3.65, "Unbox 2 cục đá nano trắng · Mặt kính siêu mịn", False)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Test xoay tròn nhẹ lên chân liền cho mấy bà coi nè, đi tới đâu sạch lông mịn da tới đó mà không đau rát! Một cái 64K, combo hai cái 107K ngay góc trái nha!",
                        "clips": [(_clean("nano_hair_remover_vn", "MUSE_AI_01"), 0.0)],
                        "overlays": [(0.0, 3.65, "Xoay nhẹ sạch lông · Không đau không đỏ da", False), (3.85, 8.0, "1 cái 64K · Combo 2 cái 107K góc trái", False)],
                    },
                ],
            },
            {
                "kind": "ugc",
                "style_mode": "price_anchor",
                "vid_id": "PN8_W2_F5_PRICE_CONTRAST",
                "persona_id": "vn_saigon_bestie",
                "bgm_mood": "none",
                "price_tag": "Deal -50% · 1 cái 64K / Combo 2 chỉ 107K",
                "title_vi": "Bỏ dao cạo trầy da & kem tẩy mùi nồng! Cục đá thủy tinh nano 64K vừa sạch lông vừa tẩy da chết sáng mịn chân!",
                "beats": [
                    {
                        "beat": 1, "max_dur": 9.4,
                        "spoken_vi": "Cẳng chân vừa rậm lông vừa khô mốc xỉn màu mà ngại mùi kem tẩy nồng với sợ dao cạo cứng lông thì thử ngay cục đá thủy tinh nano trắng này mấy bà! Xoay tròn nhẹ mười lăm giây sạch lông kiêm tẩy tế bào chết nhìn da bật tông mịn mướt hẳn ra.",
                        "clips": [(_clean("nano_hair_remover_vn", "MUSE_W2_PAIN"), 0.0)],
                        "overlays": [(0.0, 4.2, None, True)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Không cần pin không hóa chất, dùng xong xả nước xài bền quanh năm. Đang giảm nửa giá một cái 64K, combo hai cái chỉ 107K ngay giỏ hàng góc trái nha!",
                        "clips": [(_clean("nano_hair_remover_vn", "MUSE_AI_04"), 0.0)],
                        "overlays": [(0.0, 3.65, "Tái sử dụng quanh năm · Rửa nước 2 giây sạch", False), (3.85, 8.0, "1 cái 64K · Combo 2 cái 107K góc trái", False)],
                    },
                ],
            },
            {
                "kind": "asmr",
                "vid_id": "PN8_W2_F6_ASMR",
                "soft_bgm_mood": "slow_soft",
                "title_vi": "Cận cảnh xoay nhẹ đá thủy tinh nano màu trắng: Sạch lông + sáng mịn da chân tay 0 đau rát, 0 hóa chất #taylong",
                "raw_clips": [
                    (_raw("nano_hair_remover_vn", "MUSE_W2_PAIN"), 0.0, 9.6),
                    (_raw("nano_hair_remover_vn", "MUSE_AI_02"), 0.0, 9.6),
                ],
                "overlays": [
                    (0.2, 3.8, "Xoay tròn nhẹ 15s · Sạch lông + tẩy da chết", "1 cái 64K · Combo 2 cái 107K"),
                    (11.0, 15.2, "Mặt kính nano siêu mịn · Không đau không rát", None),
                    (15.5, 19.0, "Deal -50% ngay giỏ hàng góc trái", None),
                ],
            },
        ],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--skus",
        default="crevice_brush_vn,peeler_stainless_y_vn,bathroom_magic_eraser_vn,pu_lotion_applicator_vn,volume_magic_comb_vn,nano_hair_remover_vn",
    )
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    want_skus = [s.strip() for s in args.skus.split(",") if s.strip()]
    all_specs = build_wave2_video_specs()
    AUDIT_ROOT.mkdir(parents=True, exist_ok=True)

    for sku in want_skus:
        specs = all_specs[sku]
        shots_dir = VAULT_ROOT / "03_clean_shots" / sku
        pending_dir = VAULT_ROOT / "04_pending_review" / sku
        aud_root = pending_dir / "_audio_cache"
        sku_audit_dir = AUDIT_ROOT / sku
        pending_dir.mkdir(parents=True, exist_ok=True)
        sku_audit_dir.mkdir(parents=True, exist_ok=True)

        r3.SKU = sku
        r3.SHOTS_DIR = shots_dir
        r3.PENDING_DIR = pending_dir
        r3.AUD_ROOT = aud_root
        r3.AUDIT_DIR = sku_audit_dir

        bgm_counts: dict[str, int] = {}
        results = []
        audit_sheets: list[Path] = []
        for idx, sp in enumerate(specs, 1):
            vid_id = sp["vid_id"]
            out_mp4 = pending_dir / f"{vid_id}.mp4"
            a6 = sku_audit_dir / f"{vid_id}_audit_6f.jpg"
            if out_mp4.exists() and a6.exists() and not args.force:
                print(f"[W2 {sku} {idx}/{len(specs)}] SKIP existing {vid_id}", flush=True)
                audit_sheets.append(a6)
                continue

            if sp["kind"] == "asmr":
                print(f"\n>>> [W2 {sku} {idx}/{len(specs)}] Rendering ASMR {vid_id} (soft_bgm={sp['soft_bgm_mood']})...", flush=True)
                res = render_native_asmr_video(
                    sku=sku,
                    vid_id=vid_id,
                    title_vi=sp["title_vi"],
                    raw_clips=sp["raw_clips"],
                    overlays=sp["overlays"],
                    audit_dir=sku_audit_dir,
                    soft_bgm_mood=sp["soft_bgm_mood"],
                    bgm_used_counts=bgm_counts,
                )
            else:
                print(f"\n>>> [W2 {sku} {idx}/{len(specs)}] Rendering {vid_id} ({sp['style_mode']} · bgm={sp['bgm_mood']} · {sp['persona_id']})...", flush=True)
                res = render_native_ugc_video(
                    sku=sku,
                    vid_id=vid_id,
                    style_mode=sp["style_mode"],
                    persona_id=sp["persona_id"],
                    title_vi=sp["title_vi"],
                    beats_spec=sp["beats"],
                    audit_dir=sku_audit_dir,
                    bgm_mood=sp["bgm_mood"],
                    bgm_used_counts=bgm_counts,
                    price_tag=sp.get("price_tag"),
                    copy_desktop=False,
                )
            results.append(res)
            audit_sheets.append(Path(res["audit_6f"]))
            bgm_lbl = res["bgm"].get("track_id") or res["bgm"].get("mode")
            print(f"  [DONE ✅] {vid_id}: {res['total_dur_sec']}s | avg_shot={res['avg_shot_sec']}s | audio={bgm_lbl} | voice={res['voice_id']}", flush=True)

        if audit_sheets:
            build_batch_contact_overview(audit_sheets, sku_audit_dir / f"{sku}_wave2_audit_overview.jpg")
        (sku_audit_dir / f"{sku}_wave2_manifest.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"=== [W2 {sku}] ALL {len(specs)} WAVE-2 VIDEOS READY FOR RULE #9 AUDIT ===", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
