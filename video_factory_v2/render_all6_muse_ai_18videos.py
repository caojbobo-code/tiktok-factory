#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V3 — All-6-SKU × 3 = 18 100%-Pure-Muse-AI Commercial Videos.

Strictly follows our 1,092-video empirical SOP (`knowledge_base/09_1000条跨类目爆款实证总纲与批量生产审片SOP.md`):
  - Video #1 / SKU: `comment_bubble` (评论气泡回复型 · 55.2% #1 volume · 0 BGM dry voice · long 8–10s takes!)
  - Video #2 / SKU: `raw_native`     (一镜到底/超长镜实操型 · 29.8% #2 volume · 0 text · 0 BGM dry voice · 8–10s takes!)
  - Video #3 / SKU: `scenario_native`(场景化种草演示型 · 65.3% highest Top5% win rate · clean outlined caption · soft BGM!)
  - 100% Pure Muse AI shots ONLY (`MUSE_AI_01..04` + `#14`'s verified zero-face `MUSE01/02/03/06_S01`) — ZERO scraped clips!
  - ZERO colored hard-ad top pills, ZERO bulky dark boxes, ZERO plastic AI talking heads!
  - Exact live B-shop 50%-off pricing truth per SKU, 0 intra-video duplicate clips, PNG audit sheets!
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

AUDIT_ROOT = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\9924a821-a521-42d5-9969-3f90b0e9d2c9\final_audit_all6_muse18")


def _s(sku: str, stem: str) -> Path:
    return VAULT_ROOT / "03_clean_shots" / sku / f"{stem}.mp4"


def build_all_video_specs() -> dict[str, list[dict]]:
    return {
        # ======================================================================
        # 1. #14 CREVICE BRUSH (`crevice_brush_vn`) — 6 disjoint zero-face Muse shots!
        # ======================================================================
        "crevice_brush_vn": [
            {
                "style_mode": "comment_bubble",
                "vid_id": "P14_MUSE_V1_COMMENT",
                "persona_id": "vn_saigon_mom", "bgm_mood": "none",
                "comment_user": "lanphuong_bep", "avatar_rgb": (236, 72, 153),
                "comment_text": "Khe bếp ga đóng dầu mỡ cháy đen kịt lau khăn không nổi, bàn chải khe này cọ sạch không chị?",
                "title_vi": "Cọ sạch khe bếp ga đóng mỡ cháy đen kịt chỉ sau 10 giây nhờ bàn chải khe lông cứng nẹp hợp kim #donbep",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Sạch bong kin kít luôn nha em ơi! Coi khe bếp ga nhà chị đóng dầu mỡ cháy đen kịt thế này, chỉ cần đưa cây bàn chải khe bản mỏng lông cứng vào chà mạnh mấy đường là bọt kéo sạch hết dầu cũ lên liền.",
                        "clips": [(_s("crevice_brush_vn", "MUSE_AI_01"), 0.0)],
                        "overlays": [(0.0, 3.6, None, True)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Bản nhà mình có thanh nẹp hợp kim bạc cực cứng cáp không cong gãy như loại nhựa rẻ, chà xong xả dưới vòi nước hai giây là sạch tinh. Combo năm đến mười cây sale -50% ngay góc trái nha!",
                        "clips": [(_s("crevice_brush_vn", "MUSE03_S01"), 0.0)],
                        "overlays": [(0.0, 3.65, "Nẹp hợp kim cứng cáp · Lông cứng không bẻ cong", False), (3.85, 8.0, "Combo 5-10 cây chỉ 24.9K-49.9K góc trái", False)],
                    },
                ],
            },
            {
                "style_mode": "raw_native",
                "vid_id": "P14_MUSE_V2_RAW_LONGTAKE",
                "persona_id": "vn_husband_tester", "bgm_mood": "none",
                "title_vi": "Một cú quay thật dọn rãnh cửa trượt nhà tắm & ray cửa sổ đen kịt mốc bẩn — xả nước phát sáng bóng #review",
                "beats": [
                    {
                        "beat": 1, "max_dur": 9.4,
                        "spoken_vi": "Mấy cái rãnh cửa kính nhà tắm với ray nhôm cửa sổ lâu ngày đóng mốc đen kịt, khăn không thể nào luồn vô được. Cầm đúng cây bàn chải khe nẹp hợp kim này chà thẳng dọc rãnh cho bọt nổi lên rồi dội ca nước coi nó sáng lại liền.",
                        "clips": [(_s("crevice_brush_vn", "MUSE_AI_02"), 0.0)],
                        "overlays": [],  # 100% ZERO TEXT PURE LONG-TAKE!
                    },
                    {
                        "beat": 2, "max_dur": 9.4,
                        "spoken_vi": "Qua tới rãnh cửa sổ bám bụi đen lâu năm cũng y chang luôn nha anh chị, chà đi chà lại vài giây xả nước sạch bóng như mới lắp. Lấy combo năm hoặc mười cây phân khu nhà tắm với bếp trong giỏ hàng góc trái đang giảm nửa giá nha!",
                        "clips": [(_s("crevice_brush_vn", "MUSE02_S01"), 0.0)],
                        "overlays": [],
                    },
                ],
            },
            {
                "style_mode": "scenario_native",
                "vid_id": "P14_MUSE_V3_SCENARIO",
                "persona_id": "vn_hanoi_reviewer", "bgm_mood": "home_soft",
                "title_vi": "Mẹo dọn lưới máy hút mùi bám mỡ vàng & chân vòi sen mốc đen siêu nhàn cuối tuần không cần thuê giúp việc #donnha",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Cuối tuần dọn nhà sợ nhất lưới lọc máy hút mùi bám mỡ vàng dính rít với mấy khe vòi nước đóng rêu đen. Từ ngày thủ sẵn combo bàn chải khe lông cứng này dọn đúng nhàn luôn mấy chị!",
                        "clips": [(_s("crevice_brush_vn", "MUSE06_S01"), 0.0)],
                        "overlays": [(0.0, 3.8, "Khe hút mùi bám mỡ vàng · Chà nhẹ bay sạch", False)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Đầu lông mảnh luồn sâu từng khe chân vòi sen đánh tan mảng bám mốc đen trong vài giây. Combo năm mười cây đang giảm -50% từ 24.9K ngay giỏ hàng góc trái nhé!",
                        "clips": [(_s("crevice_brush_vn", "MUSE01_S01"), 0.0)],
                        "overlays": [(0.0, 3.65, "Đánh sạch chân vòi mốc đen · Không trầy inox", False), (3.85, 8.0, "Combo 5-10 cây từ 24.9K góc trái (-50%)", False)],
                    },
                ],
            },
        ],

        # ======================================================================
        # 2. #07 STAINLESS Y-PEELER (`peeler_stainless_y_vn`)
        # ======================================================================
        "peeler_stainless_y_vn": [
            {
                "style_mode": "comment_bubble",
                "vid_id": "P07_MUSE_V1_COMMENT",
                "persona_id": "vn_saigon_mom", "bgm_mood": "none",
                "comment_user": "thuha_nauan", "avatar_rgb": (16, 185, 129),
                "comment_text": "Dao bào này gọt đu đủ xanh vỏ cứng với khoai củ có bị kẹt lưỡi hay gãy cán không chị?",
                "title_vi": "Test gọt đu đủ xanh vỏ cứng bằng dao bào chữ Y inox nguyên khối bản rộng 5.3cm — kéo 1 đường trơn tuột #nhabep",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Trơn tuột không hề kẹt lưỡi chút nào luôn em ơi! Coi trái đu đủ xanh vỏ dày cứng thế này mà kéo dao bào inox bản rộng năm phẩy ba xen qua là từng dải vỏ mỏng tang rớt xuống đều tăm tắp.",
                        "clips": [(_s("peeler_stainless_y_vn", "MUSE_AI_01"), 0.0)],
                        "overlays": [(0.0, 3.6, None, True)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Đúc inox nguyên khối không cán nhựa không mối nối nên bền cả chục năm, rửa nước hai giây sạch tinh. Một cây bốn mươi hai nghìn, combo hai cây bảy mươi nghìn ngay góc trái nha!",
                        "clips": [(_s("peeler_stainless_y_vn", "MUSE_AI_04"), 0.0)],
                        "overlays": [(0.0, 3.65, "Inox nguyên khối bền chắc · Lưỡi xoay 5.3cm", False), (3.85, 8.0, "1 cây 42K · Combo 2 cây 70K góc trái", False)],
                    },
                ],
            },
            {
                "style_mode": "raw_native",
                "vid_id": "P07_MUSE_V2_RAW_LONGTAKE",
                "persona_id": "vn_saigon_bestie", "bgm_mood": "none",
                "title_vi": "Gọt thực tế khoai lang vỏ dày, cà rốt, dưa leo tới táo đỏ bằng dao bào inox nguyên khối — vỏ mỏng tang không hao thịt",
                "beats": [
                    {
                        "beat": 1, "max_dur": 9.4,
                        "spoken_vi": "Ai hay nấu bếp nhìn cú gọt khoai lang vỏ dày này là mê liền nè mấy bà! Lưỡi inox xoay ôm sát bề mặt củ nên kéo phát nào đi ngọt phát đó, vỏ cuộn thành dải mỏng đều mà không hề khựng tay hay tốn sức.",
                        "clips": [(_s("peeler_stainless_y_vn", "MUSE_AI_02"), 0.0)],
                        "overlays": [],  # 100% ZERO TEXT PURE LONG-TAKE!
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Đổi sang dưa leo với táo đỏ gọt dải vỏ mỏng như tờ giấy không hao tí thịt nào luôn! Mấy bà lấy combo hai cây bảy mươi nghìn chia riêng rau củ với trái cây ngay góc trái đang giảm -50% nha!",
                        "clips": [(_s("peeler_stainless_y_vn", "MUSE_AI_03"), 0.0)],
                        "overlays": [],
                    },
                ],
            },
            {
                "style_mode": "scenario_native",
                "vid_id": "P07_MUSE_V3_SCENARIO",
                "persona_id": "vn_hanoi_reviewer", "bgm_mood": "home_soft",
                "title_vi": "Gian bếp gọn sạch cần đúng 2 cây dao bào inox nguyên khối: 1 gọt rau củ, 1 gọt trái cây siêu vệ sinh #giadung",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Chuẩn bị cơm tối với gọt trái cây cho cả nhà nhanh gấp đôi khi đổi sang dao bào inox bản rộng năm phẩy ba xen này mấy chị ơi! Vỏ dưa leo, vỏ táo đi một đường mỏng đều đẹp mắt cực kỳ.",
                        "clips": [(_s("peeler_stainless_y_vn", "MUSE_AI_03"), 0.0)],
                        "overlays": [(0.0, 3.8, "Gọt mỏng không hao thịt · Sắc bén cực đã tay", False)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Dùng xong xả nước sạch bong không gỉ sét, không mốc cán. Sắm ngay combo hai cây chỉ bảy mươi nghìn trong giỏ hàng góc trái dùng riêng đồ sống và trái cây siêu sạch nha!",
                        "clips": [(_s("peeler_stainless_y_vn", "MUSE_AI_04"), 0.0)],
                        "overlays": [(0.0, 3.65, "Rửa nước 2 giây sạch tinh · Không gỉ sét", False), (3.85, 8.0, "Combo 2 cây chỉ 70K · Giỏ hàng góc trái", False)],
                    },
                ],
            },
        ],

        # ======================================================================
        # 3. #01B BATHROOM MAGIC ERASER (`bathroom_magic_eraser_vn`)
        # ======================================================================
        "bathroom_magic_eraser_vn": [
            {
                "style_mode": "comment_bubble",
                "vid_id": "P01B_MUSE_V1_COMMENT",
                "persona_id": "vn_saigon_mom", "bgm_mood": "none",
                "comment_user": "ngocmai_q7", "avatar_rgb": (14, 165, 233),
                "comment_text": "Vách kính nhà tắm mờ cặn canxi trắng xóa chỉ nhúng nước sạch chà miếng này có trong lại không chị?",
                "title_vi": "Vách kính nhà tắm mờ đục cặn canxi lâu năm chà nước sạch với miếng mút nhám 5 lớp lõi xanh trong veo tức thì #donnha",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Trong veo như kính mới lắp luôn nha em ơi! Không cần xịt hóa chất cay mắt đâu, chỉ nhúng nước sạch rồi chà tròn nhẹ bằng miếng mút nhám lõi xanh này là lớp cặn canxi mờ đục tan sạch liền.",
                        "clips": [(_s("bathroom_magic_eraser_vn", "MUSE_AI_01"), 0.0)],
                        "overlays": [(0.0, 3.6, None, True)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Cấu tạo năm lớp hai mặt nhám mịn cộng lõi xốp xanh dày dặn bóp nước không bở nát như mút trắng thường. Một miếng 17.9K, combo ba miếng 49K ngay góc trái nha!",
                        "clips": [(_s("bathroom_magic_eraser_vn", "MUSE_AI_04"), 0.0)],
                        "overlays": [(0.0, 3.65, "Cấu tạo 5 lớp lõi xanh · Không bở nát", False), (3.85, 8.0, "1 miếng 17.9K · Combo 3 miếng 49K góc trái", False)],
                    },
                ],
            },
            {
                "style_mode": "raw_native",
                "vid_id": "P01B_MUSE_V2_RAW_LONGTAKE",
                "persona_id": "vn_husband_tester", "bgm_mood": "none",
                "title_vi": "Một cú quay thật xử lý vòi inox đóng cặn vôi trắng & gương nhà tắm ố nước chỉ bằng nước lã — sáng soi gương #review",
                "beats": [
                    {
                        "beat": 1, "max_dur": 9.4,
                        "spoken_vi": "Coi thực tế cái vòi rửa mặt đóng cặn vôi trắng đục lâu năm nè anh chị! Chỉ nhúng miếng mút nhám lõi xanh vô nước lã chà đều vài giây rồi xả nước qua một cái, vòi inox sáng bóng soi gương được luôn mà không mùi tẩy rửa.",
                        "clips": [(_s("bathroom_magic_eraser_vn", "MUSE_AI_02"), 0.0)],
                        "overlays": [],  # 100% ZERO TEXT PURE LONG-TAKE!
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Chà luôn mặt gương đốm nước cứng với thanh treo inox rỉ ố trong phòng tắm sáng tinh tươm y như mới! Combo hai ba miếng đang giảm -50% từ 17.9K ngay giỏ hàng góc trái nha!",
                        "clips": [(_s("bathroom_magic_eraser_vn", "MUSE_AI_03"), 0.0)],
                        "overlays": [],
                    },
                ],
            },
            {
                "style_mode": "scenario_native",
                "vid_id": "P01B_MUSE_V3_SCENARIO",
                "persona_id": "vn_genz_beauty", "bgm_mood": "home_soft",
                "title_vi": "Bí kíp giữ nhà tắm lúc nào cũng sáng bóng như khách sạn không cần hóa chất hại da tay #vesinhnhatam",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Nhà tắm ở lâu gương cứ lấm tấm vết nước cứng còn thanh inox thì mờ xỉn khó chịu ghê! Từ ngày có miếng mút nhám lõi xanh này, chỉ cần nước lã lau nhẹ vài đường là sạch bóng liền.",
                        "clips": [(_s("bathroom_magic_eraser_vn", "MUSE_AI_03"), 0.0)],
                        "overlays": [(0.0, 3.8, "Chỉ dùng nước sạch · Gương & inox sáng bóng", False)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Bề mặt nhám mịn không làm xước kính, rửa nước phơi khô tái sử dụng nhiều lần cực tiết kiệm. Chốt combo ba miếng 49K ngay giỏ hàng góc trái nha mấy bà!",
                        "clips": [(_s("bathroom_magic_eraser_vn", "MUSE_AI_04"), 0.0)],
                        "overlays": [(0.0, 3.65, "Tái sử dụng bền lâu · An toàn da tay", False), (3.85, 8.0, "Combo 3 miếng chỉ 49K · Giỏ hàng góc trái", False)],
                    },
                ],
            },
        ],

        # ======================================================================
        # 4. #04 PU BODY LOTION APPLICATOR (`pu_lotion_applicator_vn`)
        # ======================================================================
        "pu_lotion_applicator_vn": [
            {
                "style_mode": "comment_bubble",
                "vid_id": "P04_MUSE_V1_COMMENT",
                "persona_id": "vn_genz_beauty", "bgm_mood": "none",
                "comment_user": "nhi_bodycare", "avatar_rgb": (245, 158, 11),
                "comment_text": "Bông mút thoa kem body da PU này có bị hút kem vô ruột với bết dính tay không chị?",
                "title_vi": "Review bông mút da PU bản trơn 3 màu: Mặt PU trắng mịn 0 hút kem, tán kem body lên chân mượt đều khô ráo tay #bodycare",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Không hề hút một giọt kem nào luôn nha mấy bà ơi! Coi bản trơn nhà mình đủ ba màu vàng, đỏ, xanh kèm quai thun đen ôm chắc tay, lật mặt da PU trắng mịn chống thấm hoàn toàn siêu dễ lau sạch.",
                        "clips": [(_s("pu_lotion_applicator_vn", "MUSE_AI_04"), 0.0)],
                        "overlays": [(0.0, 3.6, None, True)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Xỏ tay lướt hai đường dọc cẳng chân là kem dưỡng thể tiệp mịn bóng khỏe, ngón tay vẫn khô ráo sạch tinh. Một miếng 64K, combo hai miếng 107K ngay góc trái nha!",
                        "clips": [(_s("pu_lotion_applicator_vn", "MUSE_AI_02"), 0.0)],
                        "overlays": [(0.0, 3.65, "Mặt PU trắng 0 hút kem · Tán mượt không dính tay", False), (3.85, 8.0, "1 miếng 64K · Combo 2 miếng 107K góc trái", False)],
                    },
                ],
            },
            {
                "style_mode": "raw_native",
                "vid_id": "P04_MUSE_V2_RAW_LONGTAKE",
                "persona_id": "vn_saigon_bestie", "bgm_mood": "none",
                "title_vi": "Quay thật tán kem dưỡng thể & kem chống nắng body bằng bông mút da PU bản to 15cm — mịn đều không vệt, tay khô ráo",
                "beats": [
                    {
                        "beat": 1, "max_dur": 9.4,
                        "spoken_vi": "Từ ngày có em bông mút da PU bản to mười lăm xen này tối nào cũng siêng thoa kem body luôn mấy bà! Xỏ tay vô quai thun lướt hai đường dọc cẳng chân là kem tiệp mịn bóng khỏe, bàn tay vẫn khô ráo sạch tinh cầm điện thoại thoải mái.",
                        "clips": [(_s("pu_lotion_applicator_vn", "MUSE_AI_02"), 0.0)],
                        "overlays": [],  # 100% ZERO TEXT PURE LONG-TAKE!
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Sáng đi làm tán kem chống nắng nâng tông cánh tay cũng mịn mướt không loang vệt trắng chút nào! Bấm giỏ hàng góc trái chốt combo hai miếng 107K siêu hời nha mấy bà!",
                        "clips": [(_s("pu_lotion_applicator_vn", "MUSE_AI_03"), 0.0)],
                        "overlays": [],
                    },
                ],
            },
            {
                "style_mode": "scenario_native",
                "vid_id": "P04_MUSE_V3_SCENARIO",
                "persona_id": "vn_hanoi_reviewer", "bgm_mood": "slow_soft",
                "title_vi": "Bôi kem chống nắng body buổi sáng chỉ mất 30 giây không dính tay không bết rít nhờ bông mút da PU #chongnang",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Sáng vội đi làm ghét nhất bôi kem chống nắng bằng tay vừa lâu vừa dính rít kẽ móng tay. Đổi sang lướt nhẹ bằng bông da PU bản to này ba mươi giây mịn đều không lộ vân luôn mấy chị!",
                        "clips": [(_s("pu_lotion_applicator_vn", "MUSE_AI_03"), 0.0)],
                        "overlays": [(0.0, 3.8, "30s tán kem chống nắng mịn đều · 0 dính tay", False)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Sẵn ba màu trơn vàng, đỏ, xanh cực xinh, lấy combo hai miếng 107K hoặc set ba miếng 150K dùng riêng dưỡng ngày với dưỡng đêm ngay giỏ hàng góc trái nhé!",
                        "clips": [(_s("pu_lotion_applicator_vn", "MUSE_AI_04"), 0.0)],
                        "overlays": [(0.0, 3.65, "3 màu trơn cao cấp · Không hút hao kem", False), (3.85, 8.0, "1 miếng 64K · 2 miếng 107K góc trái", False)],
                    },
                ],
            },
        ],

        # ======================================================================
        # 5. #06 DOUBLE-LAYER VOLUME MAGIC COMB (`volume_magic_comb_vn`)
        # ======================================================================
        "volume_magic_comb_vn": [
            {
                "style_mode": "comment_bubble",
                "vid_id": "P06_MUSE_V1_COMMENT",
                "persona_id": "vn_genz_beauty", "bgm_mood": "none",
                "comment_user": "thuytien_2k", "avatar_rgb": (139, 92, 246),
                "comment_text": "Tóc mỏng xẹp đỉnh đầu chải cây lược 2 tầng này có phồng tự nhiên liền mà không cần máy sấy không bà?",
                "title_vi": "Tóc mỏng xẹp đỉnh đầu chải 3 giây bằng lược 2 tầng màu trà khói phồng bồng bềnh tự nhiên không cần máy sấy #tocdep",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Phồng bồng bềnh tự nhiên liền sau ba giây luôn bà ơi! Coi đỉnh đầu đang xẹp lép chỉ cần đưa cây lược hai tầng nhựa trong màu khói này lùa nhẹ sát chân tóc nâng lên là tóc tơi phồng nhìn dày hẳn ra.",
                        "clips": [(_s("volume_magic_comb_vn", "MUSE_AI_01"), 0.0)],
                        "overlays": [(0.0, 3.6, None, True)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Nhỏ gọn nhét vừa túi xách mini mang đi làm cực tiện. Một cây 44K, combo hai cây chỉ 70K đang giảm -50% ngay góc trái nha mấy bà!",
                        "clips": [(_s("volume_magic_comb_vn", "MUSE_AI_04"), 0.0)],
                        "overlays": [(0.0, 3.65, "Bỏ túi mini siêu gọn · Phồng mọi lúc mọi nơi", False), (3.85, 8.0, "1 cây 44K · Combo 2 cây 70K góc trái", False)],
                    },
                ],
            },
            {
                "style_mode": "raw_native",
                "vid_id": "P06_MUSE_V2_RAW_LONGTAKE",
                "persona_id": "vn_saigon_bestie", "bgm_mood": "none",
                "title_vi": "Soi cận cảnh 2 tầng răng bi tròn lược phồng màu khói & màn cứu tóc xẹp sau khi tháo nón bảo hiểm #maibay",
                "beats": [
                    {
                        "beat": 1, "max_dur": 9.4,
                        "spoken_vi": "Nhìn kỹ hai tầng răng dài ngắn so le đầu bọc hạt bi tròn này nè mấy bà, lướt qua tóc mảnh êm ru không giật rối mà nâng chân tóc tơi phồng tự nhiên đẹp hơn bấm nhiệt nhiều.",
                        "clips": [(_s("volume_magic_comb_vn", "MUSE_AI_02"), 0.0)],
                        "overlays": [],  # 100% ZERO TEXT PURE LONG-TAKE!
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Đi xe máy đội nón bảo hiểm xong tóc xẹp bết cứ rút lược trong túi ra chải ngược ba giây là bồng bềnh liền! Combo hai cây 70K ngay giỏ hàng góc trái đang giảm -50% nha!",
                        "clips": [(_s("volume_magic_comb_vn", "MUSE_AI_03"), 0.0)],
                        "overlays": [],
                    },
                ],
            },
            {
                "style_mode": "scenario_native",
                "vid_id": "P06_MUSE_V3_SCENARIO",
                "persona_id": "vn_hanoi_reviewer", "bgm_mood": "slow_soft",
                "title_vi": "Bí kíp của dân đi xe máy: Tháo mũ bảo hiểm rút lược 2 tầng trong túi ra chải 3 giây tóc phồng đẹp như mới gội #tocphong",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Đi xe máy tới công ty tháo mũ bảo hiểm ra tóc cứ xẹp dính sát da đầu đúng không mấy chị? Thủ ngay cây lược hai tầng này trong túi, chải ngược chân tóc vài giây là phồng đẹp tự tin liền!",
                        "clips": [(_s("volume_magic_comb_vn", "MUSE_AI_03"), 0.0)],
                        "overlays": [(0.0, 3.8, "Tháo mũ bảo hiểm tóc xẹp? Chải 3 giây phồng liền!", False)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Nhựa trong màu trà khói siêu sang, gọn nhẹ bỏ vừa túi mini. Mua combo hai cây 70K để một cây ở nhà một cây mang đi làm ngay góc trái nhé!",
                        "clips": [(_s("volume_magic_comb_vn", "MUSE_AI_04"), 0.0)],
                        "overlays": [(0.0, 3.65, "Răng 2 tầng êm da đầu · Không cần máy sấy", False), (3.85, 8.0, "1 cây 44K · Combo 2 cây 70K góc trái", False)],
                    },
                ],
            },
        ],

        # ======================================================================
        # 6. #N8 NANO CRYSTAL HAIR REMOVER (`nano_hair_remover_vn`)
        # ======================================================================
        "nano_hair_remover_vn": [
            {
                "style_mode": "comment_bubble",
                "vid_id": "PN8_MUSE_V1_COMMENT",
                "persona_id": "vn_saigon_bestie", "bgm_mood": "none",
                "comment_user": "khanhvy_sg", "avatar_rgb": (244, 63, 94),
                "comment_text": "Đá tẩy lông thủy tinh nano màu trắng này xoay trên chân có đau rát hay làm đỏ da không bà?",
                "title_vi": "Test đá tẩy lông thủy tinh nano màu trắng trên chân: Xoay nhẹ 15 giây mở đường sạch mịn không đau rát #taylong",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Không hề đau rát hay đỏ da chút nào đâu bà ơi! Coi mình đặt cục đá thủy tinh nano màu trắng xoay tròn nhẹ trên chân nè, đá lướt tới đâu lông đi sạch trơn tới đó mà da vẫn êm dịu mịn màng.",
                        "clips": [(_s("nano_hair_remover_vn", "MUSE_AI_01"), 0.0)],
                        "overlays": [(0.0, 3.6, None, True)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Mặt kính nano siêu mịn bền bỉ không cần pin không lưỡi dao. Đang giảm -50% một cái 64K, combo hai cái chỉ 107K ngay góc trái nha!",
                        "clips": [(_s("nano_hair_remover_vn", "MUSE_AI_04"), 0.0)],
                        "overlays": [(0.0, 3.65, "Mặt kính nano siêu mịn · 0 lưỡi dao 0 hóa chất", False), (3.85, 8.0, "1 cái 64K · Combo 2 cái 107K góc trái", False)],
                    },
                ],
            },
            {
                "style_mode": "raw_native",
                "vid_id": "PN8_MUSE_V2_RAW_LONGTAKE",
                "persona_id": "vn_genz_beauty", "bgm_mood": "none",
                "title_vi": "Quay thật 15 giây xoay nhẹ đá thủy tinh nano màu trắng trên cánh tay & cẳng chân — sạch lông sáng da, 0 đau rát",
                "beats": [
                    {
                        "beat": 1, "max_dur": 9.4,
                        "spoken_vi": "Ai ngán mùi kem tẩy lông nồng với sợ dao cạo trầy da thì nhìn đoạn test thật này nha mấy bà! Xoay tròn nhẹ nhàng cục đá nano màu trắng lên cánh tay mấy vòng là da sạch bóng mịn màng, lật mặt kính lên coi lông gom gọn luôn.",
                        "clips": [(_s("nano_hair_remover_vn", "MUSE_AI_02"), 0.0)],
                        "overlays": [],  # 100% ZERO TEXT PURE LONG-TAKE!
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Lướt xuống cẳng chân cũng mở đường sạch trơn êm ru không hề đỏ rát chút nào! Mấy bà chốt một cái 64K hoặc combo hai cái 107K ngay giỏ hàng góc trái đang giảm nửa giá nha!",
                        "clips": [(_s("nano_hair_remover_vn", "MUSE_AI_01"), 0.0)],
                        "overlays": [],
                    },
                ],
            },
            {
                "style_mode": "scenario_native",
                "vid_id": "PN8_MUSE_V3_SCENARIO",
                "persona_id": "vn_hanoi_reviewer", "bgm_mood": "slow_soft",
                "title_vi": "Bí kíp chăm da tay chân sáng mịn tự tin mặc váy ngắn tại nhà chỉ với cục đá thủy tinh nano không cần pin #lamdep",
                "beats": [
                    {
                        "beat": 1, "max_dur": 7.6,
                        "spoken_vi": "Muốn diện váy ngắn tự tin mà không tốn tiền mua kem tẩy lông mãi thì sắm ngay cục đá thủy tinh nano màu trắng này mấy chị ơi! Xoay nhẹ vài giây sạch lông kiêm tẩy tế bào chết sáng mịn da cực êm.",
                        "clips": [(_s("nano_hair_remover_vn", "MUSE_AI_02"), 0.0)],
                        "overlays": [(0.0, 3.8, "Sạch lông + tẩy da chết · Mặt kính nano êm da", False)],
                    },
                    {
                        "beat": 2, "max_dur": 7.6,
                        "spoken_vi": "Thiết kế giọt nước trắng lì hai mặt nhỏ gọn mang đi du lịch siêu tiện, xả nước tái sử dụng quanh năm. Deal -50% chỉ 64K một cái, combo hai cái 107K ngay giỏ hàng góc trái nha!",
                        "clips": [(_s("nano_hair_remover_vn", "MUSE_AI_04"), 0.0)],
                        "overlays": [(0.0, 3.65, "Nhỏ gọn không cần pin · Xả nước xài quanh năm", False), (3.85, 8.0, "1 cái 64K · Combo 2 cái 107K góc trái", False)],
                    },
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
    all_specs = build_all_video_specs()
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

        for sp in specs:
            clips = [Path(c[0]) for b in sp["beats"] for c in b["clips"]]
            missing = [str(x) for x in clips if not x.exists()]
            if missing:
                raise FileNotFoundError(f"[{sku}/{sp['vid_id']}] Missing Muse AI shot(s): {missing}")
            stems = [x.stem for x in clips]
            assert len(stems) == len(set(stems)), f"[{sku}/{sp['vid_id']}] Duplicate clip: {stems}"

        bgm_counts: dict[str, int] = {}
        results = []
        audit_sheets: list[Path] = []
        for idx, sp in enumerate(specs, 1):
            vid_id = sp["vid_id"]
            out_mp4 = pending_dir / f"{vid_id}.mp4"
            a6 = sku_audit_dir / f"{vid_id}_audit_6f.jpg"
            if out_mp4.exists() and a6.exists() and not args.force:
                print(f"[{sku} {idx}/{len(specs)}] SKIP existing {vid_id}", flush=True)
                audit_sheets.append(a6)
                continue

            print(f"\n>>> [{sku} {idx}/{len(specs)}] Rendering {vid_id} ({sp['style_mode']} · bgm={sp['bgm_mood']} · {sp['persona_id']})...", flush=True)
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
                comment_user=sp.get("comment_user"),
                comment_text=sp.get("comment_text"),
                avatar_rgb=sp.get("avatar_rgb", (59, 130, 246)),
                copy_desktop=False,
            )
            results.append(res)
            audit_sheets.append(Path(res["audit_6f"]))
            bgm_lbl = res["bgm"].get("track_id") or res["bgm"].get("mode")
            print(f"  [DONE ✅] {vid_id}: {res['total_dur_sec']}s | avg_shot={res['avg_shot_sec']}s | audio={bgm_lbl} | voice={res['voice_id']}", flush=True)

        if audit_sheets:
            build_batch_contact_overview(audit_sheets, sku_audit_dir / f"{sku}_muse18_audit_overview.jpg")
        (sku_audit_dir / f"{sku}_muse18_manifest.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"=== [{sku}] ALL {len(specs)} PURE-MUSE VIDEOS READY FOR RULE #9 AUDIT ===", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
