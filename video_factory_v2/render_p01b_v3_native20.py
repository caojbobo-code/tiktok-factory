#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V3 — #01B Bathroom Glass Limescale Magic Eraser (`bathroom_magic_eraser_vn`)
Data-Driven Vietnam Native UGC Scale-to-20 Batch (Videos #02..#20 = 19 New Videos).

Strictly obeys our 1,092-video Vietnam TikTok Shop empirical dataset + Boss's 2026-12-30 hard rules:
  - 10/19 `comment_bubble` (Native white TikTok comment-reply sticker, ZERO ad banners, ZERO dark boxes!)
  -  5/19 `raw_native` (ZERO top banner, ZERO comment sticker, ZERO dark boxes — 3 completely text-free raw UGC!)
  -  3/19 `scenario_native` (Real parcel unboxing / scenario planting, clean white-outlined text ONLY!)
  -  1/19 `f4_b2` (STRICT MAX 1 Store-A B2 Teal card per 20-video SKU!)
  - >=65% pure dry human voiceover (`bgm_mood="none"`, matching 61.0% of all VN viral winners!)
  - Harnesses ALL 70 verified real hands-only `#01B` shots (ZERO AI plastic faces, ZERO repeated clips per video!)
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

SKU = "bathroom_magic_eraser_vn"
SHOTS_DIR = VAULT_ROOT / "03_clean_shots" / SKU
PENDING_DIR = VAULT_ROOT / "04_pending_review" / SKU
AUD_ROOT = PENDING_DIR / "_audio_cache"
AUDIT_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\9924a821-a521-42d5-9969-3f90b0e9d2c9\final_audit_p01b_v3")


def _s(name: str) -> Path:
    return SHOTS_DIR / f"{name}.mp4"


def build_specs() -> list[dict]:
    return [
        # =====================================================================
        # GROUP A (10 videos): COMMENT-BUBBLE REPLY (评论气泡回复型 · 55.2% 榜首!)
        # =====================================================================
        # 02 — Glass scratch anxiety (Dry voice · Chị Lan)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P01B_V3_02_CMT_GLASS_SCRATCH",
            "persona_id": "vn_saigon_mom", "bgm_mood": "none",
            "comment_user": "thuha_q7", "avatar_rgb": (236, 72, 153),
            "comment_text": "Chị ơi miếng này chà vách kính nhà tắm có bị xước kính không ạ?",
            "title_vi": "Trả lời chị em thắc mắc: Miếng mút nhám lõi xốp xanh chà vách kính cặn canxi có xước kính không? #vesinh",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Nhiều chị sợ chà kính bị xước giống bùi nhùi sắt lắm nè! Em test trực tiếp lên vách kính nhà tắm đóng cặn canxi trắng đục cho mấy chị coi luôn nha.",
                    "clips": [(_s("V279_S01"), 0.0), (_s("V279_S03"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True), (3.4, 7.4, "Chỉ cần nhúng nước sạch chà nhẹ lên kính", False)],
                },
                {
                    "beat": 2, "max_dur": 7.2,
                    "spoken_vi": "Mặt nhám của nó siêu mịn kết hợp lõi xốp xanh EVA mềm tay nên chỉ đánh bật lớp cặn vôi bám ngoài mặt kính với khung inox, không hề làm trầy xước kính đâu nha.",
                    "clips": [(_s("V279_S04"), 0.0), (_s("V279_S05"), 0.0), (_s("V369_S02"), 0.0)],
                    "overlays": [(0.0, 3.8, "Mặt nhám mịn + lõi xốp xanh êm tay", False), (3.8, 7.6, "Sạch cặn canxi kính & khung inox không trầy", False)],
                },
                {
                    "beat": 3, "max_dur": 5.8,
                    "spoken_vi": "Nhà em lấy combo ba miếng dùng dần cho cả kính, gương với vòi sen, giỏ hàng góc trái đang ưu đãi -50% đó mấy chị!",
                    "clips": [(_s("V408_S01"), 0.0), (_s("V408_S02"), 0.0)],
                    "overlays": [(0.0, 6.2, "Combo 2-3 miếng sẵn giỏ hàng góc trái", False)],
                },
            ],
        },
        # 03 — Faucet hard limescale (Dry voice · Anh Tuấn Male)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P01B_V3_03_CMT_FAUCET_SCALE",
            "persona_id": "vn_husband_tester", "bgm_mood": "none",
            "comment_user": "nam_binhthanh", "avatar_rgb": (37, 99, 235),
            "comment_text": "Vòi sen với vòi rửa mặt đóng cặn trắng lâu năm chà có sáng lại không shop?",
            "title_vi": "Trả lời anh Nam: Vòi inox nhà tắm đóng cặn canxi lâu năm chỉ nhúng nước chà nhẹ sáng như gương #giadung",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Chào anh nha, đây là cái vòi rửa mặt đóng cặn canxi trắng xóa lau nước thường bó tay nè! Em nhúng ướt miếng mút rồi chà trực tiếp cho anh coi kết quả luôn.",
                    "clips": [(_s("V352_S01"), 0.0), (_s("V352_S02"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True), (3.4, 7.4, "Nhúng nước sạch chà nhẹ lớp cặn vôi", False)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Coi sau khi chà vài giây lau lại nè anh: sáng bóng soi gương được luôn, cả củ sen tắm đóng ố vàng cũng sạch bong y chang.",
                    "clips": [(_s("V352_S03"), 0.0), (_s("V352_S04"), 0.0), (_s("V229_S02"), 0.0)],
                    "overlays": [(0.0, 3.6, "Sáng bóng soi gương chỉ sau vài giây!", False)],
                },
                {
                    "beat": 3, "max_dur": 5.4,
                    "spoken_vi": "Không cần mua nước tẩy mùi hắc đâu anh, bấm giỏ hàng góc trái làm combo hai ba miếng dùng cả năm nha!",
                    "clips": [(_s("V354_S02"), 0.0), (_s("V402_S04"), 0.0)],
                    "overlays": [(0.0, 5.8, "Không hóa chất · Giỏ hàng góc trái -50%", False)],
                },
            ],
        },
        # 04 — No chemical needed? (Dry voice · Chị Hà)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P01B_V3_04_CMT_NO_CHEMICAL",
            "persona_id": "vn_hanoi_reviewer", "bgm_mood": "none",
            "comment_user": "me_bon_hn", "avatar_rgb": (16, 185, 129),
            "comment_text": "Tay mình dị ứng nước tẩy rửa, miếng này chỉ nhúng nước sạch có ra thật không?",
            "title_vi": "Tay nhạy cảm dị ứng nước tẩy? Test miếng mút nhám 2 mặt chỉ nhúng nước sạch tẩy cặn vòi inox #mevabe",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Đúng chuẩn cho chị luôn ạ! Miếng này hoàn toàn không cần đổ hóa chất tẩy rửa mùi nồng đâu, chị cứ nhúng thẳng nước lã rồi chà nhẹ tay là ra sạch.",
                    "clips": [(_s("V354_S01"), 0.0), (_s("V318_S01"), 0.0)],
                    "overlays": [(0.0, 3.5, None, True)],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Nhìn vòi nước bếp với củ sen nhà tắm bám ố lâu ngày chà vài đường là sạch trơn, nhà có trẻ nhỏ hay bầu bí dọn dẹp cực kỳ an tâm không hít hóa chất.",
                    "clips": [(_s("V299_S01"), 0.0), (_s("V299_S02"), 0.0), (_s("V229_S03"), 0.0)],
                    "overlays": [(0.0, 3.8, "Chỉ dùng nước sạch · Không hại da tay", False)],
                },
                {
                    "beat": 3, "max_dur": 5.4,
                    "spoken_vi": "Mình để sẵn link combo hai ba miếng ở góc trái, chị bấm lấy về dùng thử thấy mê liền ạ!",
                    "clips": [(_s("V299_S03"), 0.0), (_s("V408_S03"), 0.0)],
                    "overlays": [(0.0, 5.8, "Link combo ưu đãi -50% ngay góc trái", False)],
                },
            ],
        },
        # 05 — Bathroom mirror cloudy spots (Dry voice · Minh Anh)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P01B_V3_05_CMT_MIRROR_SPOTS",
            "persona_id": "vn_genz_beauty", "bgm_mood": "none",
            "comment_user": "linhchi.decor", "avatar_rgb": (139, 92, 246),
            "comment_text": "Gương phòng tắm bị đốm trắng nước cứng lau kính không sạch, chà được không bà?",
            "title_vi": "Gương phòng tắm đốm trắng cặn canxi lau mãi không sạch? Test chà bằng mút nhám lõi xốp xanh #donnha",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.2,
                    "spoken_vi": "Cứu tinh cho gương nhà tắm mờ đục luôn nha bà ơi! Mấy đốm trắng cặn nước cứng xịt nước lau kính lau hoài không đi đâu, nhúng ướt miếng này chà nhẹ coi sự khác biệt nè!",
                    "clips": [(_s("V369_S01"), 0.0), (_s("V369_S04"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True), (3.4, 7.6, "Chà nhẹ vài giây gương trong veo như mới!", False)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Tiện tay chà luôn củ vòi sen với vách kính phòng tắm xung quanh, một miếng xử lý sạch cả nhà tắm chỉ tốn năm phút.",
                    "clips": [(_s("V369_S03"), 0.0), (_s("P016_S01"), 0.0), (_s("V279_S03"), 0.0)],
                    "overlays": [(0.0, 3.6, "Xử lý gọn gương, vòi sen & vách kính", False)],
                },
                {
                    "beat": 3, "max_dur": 5.2,
                    "spoken_vi": "Giá rẻ bèo mà hiệu quả đỉnh thật sự, bà chốt combo hai ba miếng ngay góc trái nha!",
                    "clips": [(_s("V408_S04"), 0.0)],
                    "overlays": [(0.0, 5.6, "Combo 2-3 miếng giảm -50% góc trái", False)],
                },
            ],
        },
        # 06 — Rusty outdoor/balcony stainless rail (Dry voice · Anh Hùng Male)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P01B_V3_06_CMT_RUSTY_RAIL",
            "persona_id": "vn_warehouse_boss", "bgm_mood": "none",
            "comment_user": "tuananh_dn", "avatar_rgb": (234, 88, 12),
            "comment_text": "Thanh inox cầu thang với giá phơi ngoài trời bị rỉ ố vàng có chà sáng lại được không?",
            "title_vi": "Test thật thanh inox bị rỉ ố vàng ngoài trời — chà 10 giây bằng mút nhám 2 mặt sáng bóng như mới #review",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Được luôn anh ơi, em test ngay trên thanh inox rỉ ố đen kịt ngoài trời cho anh xem thực tế không cắt ghép nè!",
                    "clips": [(_s("V295_S01"), 0.0), (_s("V295_S03"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 7.2,
                    "spoken_vi": "Chỉ cần chà qua lại vài đường rồi lau sạch là lớp rỉ sét bay hết, lộ lại mặt inox sáng bóng soi gương luôn! Coi miếng đã chà với miếng mới biết liền nó hút rỉ cỡ nào.",
                    "clips": [(_s("V295_S04"), 0.0), (_s("V295_S05"), 0.0)],
                    "overlays": [(0.0, 3.8, "Bay sạch rỉ sét · Sáng bóng như inox mới", False)],
                },
                {
                    "beat": 3, "max_dur": 5.4,
                    "spoken_vi": "Hàng sẵn kho Bình Dương giao nhanh, anh bấm giỏ hàng góc trái làm combo ba miếng dùng khắp nhà nha!",
                    "clips": [(_s("V295_S02"), 0.0), (_s("V402_S05"), 0.0)],
                    "overlays": [(0.0, 5.8, "Combo 2-3 miếng sẵn kho · Giỏ hàng góc trái", False)],
                },
            ],
        },
        # 07 — Difference vs cheap white melamine sponge (Soft BGM · Chị Lan)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P01B_V3_07_CMT_VS_WHITE_SPONGE",
            "persona_id": "vn_saigon_mom", "bgm_mood": "home_soft",
            "comment_user": "ngocmai.sg", "avatar_rgb": (20, 184, 166),
            "comment_text": "Miếng này khác gì miếng mút xốp trắng 5k ngoài chợ vậy chị?",
            "title_vi": "Khác hoàn toàn mút trắng 5k ngoài chợ! Soi cấu tạo 5 lớp hai mặt nhám mịn + lõi xốp xanh EVA #giadung",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.2,
                    "spoken_vi": "Khác một trời một vực luôn nha em! Mút trắng thường chà hai cái là nát vụn mà không đi nổi cặn canxi, còn miếng này cấu tạo năm lớp với hai mặt nhám mịn và lõi xốp xanh EVA dày dặn.",
                    "clips": [(_s("V290_S01"), 0.0), (_s("V223_S03"), 0.0)],
                    "overlays": [(0.0, 3.5, None, True), (3.5, 7.6, "2 mặt nhám mịn + lõi xốp xanh không bở nát", False)],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Nhờ hai mặt nhám siêu bền nên chà cặn canxi vòi inox hay rỉ sét thanh thép cực ăn, xài đi xài lại nhiều lần chứ không rã như mút trắng.",
                    "clips": [(_s("V290_S03"), 0.0), (_s("V290_S04"), 0.0), (_s("V290_S05"), 0.0)],
                    "overlays": [(0.0, 3.8, "Chà sạch rỉ sét & cặn vôi · Tái sử dụng nhiều lần", False)],
                },
                {
                    "beat": 3, "max_dur": 5.2,
                    "spoken_vi": "Tính ra chưa tới hai chục ngàn một miếng, em chốt combo hai ba miếng ngay giỏ hàng góc trái đang giảm -50% nha!",
                    "clips": [(_s("V289_S01"), 0.0)],
                    "overlays": [(0.0, 5.6, "Combo 2-3 miếng giảm -50% ngay góc trái", False)],
                },
            ],
        },
        # 08 — Kitchen stainless tray & rack limescale (Dry voice · Bé My)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P01B_V3_08_CMT_KITCHEN_TRAY",
            "persona_id": "vn_saigon_bestie", "bgm_mood": "none",
            "comment_user": "hanh_bepnha", "avatar_rgb": (245, 158, 11),
            "comment_text": "Khay inox với kệ chén trong bếp đóng cặn trắng mốc ố có đánh sạch không shop?",
            "title_vi": "Khay inox & kệ chén bếp đóng cặn trắng rỉ ố lâu năm? Chà 5 giây sáng bóng bất ngờ #donbep",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Sạch bong luôn nha chị ơi! Nhìn cái khay inox bếp đóng cặn canxi trắng dày cộm này nè, nhúng nước chà vài đường là bay sạch không sót một vệt!",
                    "clips": [(_s("V401_S01"), 0.0), (_s("V401_S04"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Tới thanh kệ chén inox bị rỉ ố vàng quanh khớp nối cũng chà sáng lại như mới mua luôn, không cần thay kệ mới tốn tiền.",
                    "clips": [(_s("V401_S02"), 0.0), (_s("V401_S05"), 0.0), (_s("V376_S02"), 0.0)],
                    "overlays": [(0.0, 3.8, "Đánh sáng cả khay inox & kệ chén bị rỉ ố", False)],
                },
                {
                    "beat": 3, "max_dur": 5.2,
                    "spoken_vi": "Chị lấy combo ba miếng để riêng bếp một miếng, nhà tắm hai miếng nha — link ưu đãi -50% ngay góc trái!",
                    "clips": [(_s("V408_S02"), 0.0)],
                    "overlays": [(0.0, 5.6, "Combo 2-3 miếng dùng riêng bếp & nhà tắm", False)],
                },
            ],
        },
        # 09 — Combo 3-pack real unboxing check (Dry voice · Minh Anh)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P01B_V3_09_CMT_UNBOX_COMBO3",
            "persona_id": "vn_genz_beauty", "bgm_mood": "none",
            "comment_user": "trang_98", "avatar_rgb": (239, 68, 68),
            "comment_text": "Đặt combo 3 miếng về khui ra có đúng hàng 5 lớp lõi xanh dày không shop?",
            "title_vi": "Khui gói combo 3 miếng mút tẩy cặn canxi thực tế: Chuẩn 5 lớp 2 mặt nhám mịn + lõi xốp xanh dày #unbox",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Mình cắt gói khui trực tiếp combo ba miếng cho bạn coi tận mắt luôn nè! Mở ra là ba miếng dày dặn chuẩn năm lớp hai mặt nhám mịn, viền trắng và lõi xốp xanh.",
                    "clips": [(_s("V402_S02"), 0.0), (_s("V402_S03"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Cầm chắc tay lắm không mềm oặt như hàng rẻ đâu, đem test ngay lên vòi rửa mặt với vách kính phòng tắm cặn vôi là thấy sạch bóng tức thì.",
                    "clips": [(_s("V402_S04"), 0.0), (_s("V318_S04"), 0.0), (_s("V279_S04"), 0.0)],
                    "overlays": [(0.0, 3.6, "Cầm chắc tay · Test thật sạch bóng tức thì", False)],
                },
                {
                    "beat": 3, "max_dur": 5.0,
                    "spoken_vi": "Mua combo ba miếng tiết kiệm nhất luôn nha, link chuẩn kho Bình Dương ngay góc trái đó bạn!",
                    "clips": [(_s("V408_S01"), 0.0)],
                    "overlays": [(0.0, 5.4, "Combo 3 miếng tiết kiệm nhất · Giỏ hàng góc trái", False)],
                },
            ],
        },
        # 10 — Kitchen sink faucet dull limescale (Soft BGM · Chị Hà)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P01B_V3_10_CMT_KITCHEN_FAUCET",
            "persona_id": "vn_hanoi_reviewer", "bgm_mood": "slow_soft",
            "comment_user": "co_lan_nau_an", "avatar_rgb": (14, 165, 233),
            "comment_text": "Vòi rửa chén inox nhà mình bị mờ đục cặn nước lâu năm chà có bóng lại không?",
            "title_vi": "Vòi rửa chén nhà bếp mờ đục cặn nước? Chà nhẹ 10 giây bằng mút nhám 2 mặt sáng bóng như mới #bepnha",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Bóng loáng lại luôn cô ơi! Vòi rửa chén inox dùng lâu ngày đóng lớp cặn trắng mờ xỉn thế này, chỉ cần nhúng nước sạch rồi chà dọc thân vòi vài đường nè.",
                    "clips": [(_s("V223_S01"), 0.0), (_s("V299_S01"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Xả lại nước xong coi nè: thân vòi sáng bóng như mới lắp, cả phần chân vòi với cạnh bồn rửa đóng rỉ ố cũng sạch tinh luôn.",
                    "clips": [(_s("V299_S02"), 0.0), (_s("V299_S04"), 0.0), (_s("V077_S01"), 0.0)],
                    "overlays": [(0.0, 3.6, "Sáng bóng như mới · Không cần hóa chất", False)],
                },
                {
                    "beat": 3, "max_dur": 5.2,
                    "spoken_vi": "Gian bếp nào cũng nên trữ sẵn hai ba miếng trong ngăn tủ, bấm giỏ hàng góc trái đang giảm -50% nha!",
                    "clips": [(_s("V299_S03"), 0.0)],
                    "overlays": [(0.0, 5.6, "Combo 2-3 miếng giảm -50% góc trái", False)],
                },
            ],
        },
        # 11 — Bathroom wall tile rust & yellow stain (Soft BGM · Anh Tuấn Male)
        {
            "kind": "v3_native", "style_mode": "comment_bubble",
            "vid_id": "P01B_V3_11_CMT_TILE_RUST",
            "persona_id": "vn_husband_tester", "bgm_mood": "rhythm",
            "comment_user": "hung_ct", "avatar_rgb": (16, 104, 72),
            "comment_text": "Gạch tường nhà tắm bị ố phèn vàng với vết rỉ sét chà miếng này ra không anh?",
            "title_vi": "Gạch tường nhà tắm ố phèn vàng & vòi sen cặn trắng — test thật miếng mút nhám 2 mặt lõi xanh #vesinh",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Ra sạch luôn nha bạn! Mấy vết ố vàng phèn nước hay cặn bám trên gạch tường nhà tắm, nhúng nước chà nhẹ bằng mặt nhám mịn này là mờ bay liền.",
                    "clips": [(_s("P317_S01"), 0.0), (_s("V318_S03"), 0.0)],
                    "overlays": [(0.0, 3.4, None, True)],
                },
                {
                    "beat": 2, "max_dur": 6.8,
                    "spoken_vi": "Tiện tay chà luôn củ vòi sen với vòi nước bồn rửa kế bên, một miếng nhỏ mà đánh sáng cả phòng tắm không cần đổ tẩy rửa hôi nhà.",
                    "clips": [(_s("V318_S02"), 0.0), (_s("V387_S03"), 0.0), (_s("V352_S03"), 0.0)],
                    "overlays": [(0.0, 3.6, "Sạch gạch ố, củ sen & vòi nước phòng tắm", False)],
                },
                {
                    "beat": 3, "max_dur": 5.2,
                    "spoken_vi": "Mình gắn sẵn giỏ hàng góc trái, lấy combo hai ba miếng dùng dần cực tiết kiệm nha!",
                    "clips": [(_s("V289_S05"), 0.0)],
                    "overlays": [(0.0, 5.6, "Combo 2-3 miếng sẵn giỏ hàng góc trái", False)],
                },
            ],
        },

        # =====================================================================
        # GROUP B (5 videos): RAW NATIVE UGC (极简无贴片实操型 · 29.8% · 0 广告头!)
        # 3 completely ZERO-TEXT pure raw UGC + 2 minimal clean white-outlined text!
        # =====================================================================
        # 12 — PURE ZERO-TEXT RAW UGC: Bathroom Faucet Real-Time Proof (Dry voice · Chị Lan)
        {
            "kind": "v3_native", "style_mode": "raw_native",
            "vid_id": "P01B_V3_12_RAW_ZERO_TEXT_FAUCET",
            "persona_id": "vn_saigon_mom", "bgm_mood": "none",
            "title_vi": "Quay mộc không chỉnh sửa: Vòi rửa mặt đóng cặn canxi trắng xóa chà nước sạch sáng bóng trong 10 giây #review",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Trời ơi mấy chị nhìn cái vòi nước nhà tắm nhà em đóng cặn trắng dày cộm nè, lau khăn cả chục lần không ra. Hôm nay lôi miếng mút nhám lõi xanh ra chà thử coi sao.",
                    "clips": [(_s("P020_S01"), 0.0), (_s("V352_S01"), 0.0)],
                    "overlays": [],  # 100% PURE RAW VIDEO — ZERO TEXT OVERLAY!
                },
                {
                    "beat": 2, "max_dur": 7.2,
                    "spoken_vi": "Không đổ miếng hóa chất nào luôn nha, chỉ nhúng nước lã chà qua lại mấy đường thôi mà lớp cặn canxi tan sạch, vòi sáng bóng soi gương được luôn á!",
                    "clips": [(_s("V352_S02"), 0.0), (_s("V352_S03"), 0.0), (_s("V352_S04"), 0.0)],
                    "overlays": [],
                },
                {
                    "beat": 3, "max_dur": 5.4,
                    "spoken_vi": "Đỉnh thiệt sự mấy chị ơi, nhà ai vòi bị mờ cặn cứ lấy combo hai ba miếng ngay giỏ hàng góc trái nha!",
                    "clips": [(_s("V408_S03"), 0.0)],
                    "overlays": [],
                },
            ],
        },
        # 13 — PURE ZERO-TEXT RAW UGC: Shower Glass & Mirror Real Proof (Dry voice · Minh Anh)
        {
            "kind": "v3_native", "style_mode": "raw_native",
            "vid_id": "P01B_V3_13_RAW_ZERO_TEXT_GLASS",
            "persona_id": "vn_genz_beauty", "bgm_mood": "none",
            "title_vi": "Quay thật tại nhà tắm: Xử lý vách kính & gương mờ cặn canxi chỉ bằng nước sạch và miếng mút 5 lớp #donnha",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Nhà tắm dùng vài tháng là vách kính với gương cứ mờ đục từng đốm nước cứng nhìn bực mình ghê luôn! Bữa nay mình test miếng mút nhám hai mặt lõi xốp xanh nè.",
                    "clips": [(_s("P016_S01"), 0.0), (_s("V279_S03"), 0.0)],
                    "overlays": [],  # 100% PURE RAW VIDEO — ZERO TEXT OVERLAY!
                },
                {
                    "beat": 2, "max_dur": 7.2,
                    "spoken_vi": "Cứ nhúng nước sạch chà đều tay lên kính, khung inox rồi tới mặt gương, sạch trong veo mà không bị xước kính, không mùi hóa chất khó chịu.",
                    "clips": [(_s("V279_S04"), 0.0), (_s("V279_S05"), 0.0), (_s("V369_S04"), 0.0)],
                    "overlays": [],
                },
                {
                    "beat": 3, "max_dur": 5.2,
                    "spoken_vi": "Rẻ mà siêu hữu ích, mình gắn link combo hai ba miếng ở góc trái cho mấy bà đặt chung nha!",
                    "clips": [(_s("V293_S05"), 0.0), (_s("V408_S03"), 0.0)],
                    "overlays": [],
                },
            ],
        },
        # 14 — PURE ZERO-TEXT RAW UGC: Rusted Stainless Steel Mirror Revival (Dry voice · Anh Tuấn Male)
        {
            "kind": "v3_native", "style_mode": "raw_native",
            "vid_id": "P01B_V3_14_RAW_ZERO_TEXT_RUST",
            "persona_id": "vn_husband_tester", "bgm_mood": "none",
            "title_vi": "Test mộc không cắt ghép: Thanh inox rỉ sét đen kịt chà vài đường bằng mút nhám 2 mặt sáng bóng như mới #review",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Nói không tin chứ coi thanh inox rỉ ố lâu năm này đi anh chị! Cầm miếng mút hai mặt nhám mịn chà vài đường coi nó lột xác nè.",
                    "clips": [(_s("V289_S02"), 0.0), (_s("V289_S03"), 0.0)],
                    "overlays": [],  # 100% PURE RAW VIDEO — ZERO TEXT OVERLAY!
                },
                {
                    "beat": 2, "max_dur": 7.2,
                    "spoken_vi": "Chà tới đâu lớp rỉ vàng rỉ đen đi hết tới đó, lau sơ lại một cái là sáng bóng soi gương luôn, nhìn hai miếng so sánh bên cạnh là thấy nó ăn rỉ cỡ nào!",
                    "clips": [(_s("V289_S04"), 0.0), (_s("V294_S03"), 0.0), (_s("V294_S05"), 0.0)],
                    "overlays": [],
                },
                {
                    "beat": 3, "max_dur": 5.2,
                    "spoken_vi": "Nhỏ gọn mà cực kỳ đáng tiền, anh chị lấy combo ba miếng ở giỏ hàng góc trái đang giảm -50% nha!",
                    "clips": [(_s("V294_S01"), 0.0)],
                    "overlays": [],
                },
            ],
        },
        # 15 — Minimal Outlined Native: Kitchen Stainless Rack & Faucet (Dry voice · Chị Hà)
        {
            "kind": "v3_native", "style_mode": "raw_native",
            "vid_id": "P01B_V3_15_RAW_CLEAN_KITCHEN",
            "persona_id": "vn_hanoi_reviewer", "bgm_mood": "none",
            "title_vi": "Mẹo làm sáng vòi rửa chén & kệ inox bếp bị ố vàng chỉ với 1 miếng mút nhúng nước sạch #bepviet",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Bếp nhà ai có khay inox hay kệ chén đóng cặn trắng ố rỉ kiểu này đừng vội bỏ nha, nhúng nước miếng mút nhám hai mặt chà nhẹ mấy cái là sáng như mới liền.",
                    "clips": [(_s("V401_S01"), 0.0), (_s("V401_S02"), 0.0)],
                    "overlays": [(0.0, 3.6, "Khay & kệ inox bếp ố rỉ đừng vội bỏ!", False)],
                },
                {
                    "beat": 2, "max_dur": 7.0,
                    "spoken_vi": "Cả vòi nước bồn rửa chén mờ đục cặn vôi cũng chà vài giây bóng loáng, hoàn toàn không dùng hóa chất nên rửa chén bát ăn uống rất yên tâm.",
                    "clips": [(_s("V299_S01"), 0.0), (_s("V299_S02"), 0.0), (_s("V401_S04"), 0.0)],
                    "overlays": [(0.0, 3.8, "Chỉ nhúng nước sạch · Sáng bóng an toàn", False)],
                },
                {
                    "beat": 3, "max_dur": 5.2,
                    "spoken_vi": "Mình hay lấy combo hai ba miếng để sẵn trong bếp với nhà tắm, bấm giỏ hàng góc trái nha mấy chị!",
                    "clips": [(_s("V402_S05"), 0.0)],
                    "overlays": [(0.0, 5.6, "Combo 2-3 miếng giảm -50% góc trái", False)],
                },
            ],
        },
        # 16 — Minimal Outlined Native: Quick 18s High-Completion Proof (Dry voice · Bé My)
        {
            "kind": "v3_native", "style_mode": "raw_native",
            "vid_id": "P01B_V3_16_RAW_SHORT_18S",
            "persona_id": "vn_saigon_bestie", "bgm_mood": "none",
            "title_vi": "18 giây test miếng mút tẩy cặn canxi đang hot: Chà vách kính, vòi sen tới thanh inox sáng bóng #giadung",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.2,
                    "spoken_vi": "Nhúng nước sạch chà nhẹ thôi mà vách kính cặn canxi với gương nhà tắm trong veo luôn mấy bà ơi!",
                    "clips": [(_s("V279_S03"), 0.0), (_s("V369_S04"), 0.0)],
                    "overlays": [(0.0, 3.2, "Chỉ nhúng nước chà nhẹ · Kính gương trong veo!", False)],
                },
                {
                    "beat": 2, "max_dur": 6.2,
                    "spoken_vi": "Quay sang vòi inox mờ đục hay thanh thép rỉ vàng chà năm giây sáng bóng soi gương luôn mới đỉnh chứ!",
                    "clips": [(_s("V352_S02"), 0.0), (_s("V293_S03"), 0.0), (_s("V293_S04"), 0.0)],
                    "overlays": [(0.0, 3.4, "Vòi inox & thanh rỉ sáng bóng sau 5 giây", False)],
                },
                {
                    "beat": 3, "max_dur": 5.0,
                    "spoken_vi": "Chốt liền combo hai ba miếng ngay giỏ hàng góc trái đang giảm -50% nha mấy bà!",
                    "clips": [(_s("V408_S02"), 0.0)],
                    "overlays": [(0.0, 5.4, "Combo 2-3 miếng · Giỏ hàng góc trái -50%", False)],
                },
            ],
        },

        # =====================================================================
        # GROUP C (3 videos): SCENARIO NATIVE PLANTING (场景化种草 · 胜率 65.3%!)
        # Zero colored top banners, zero heavy dark boxes!
        # =====================================================================
        # 17 — Real Parcel Unboxing -> Immediate Bathroom Test (Soft BGM · Chị Lan)
        {
            "kind": "v3_native", "style_mode": "scenario_native",
            "vid_id": "P01B_V3_17_SCENARIO_UNBOX_TEST",
            "persona_id": "vn_saigon_mom", "bgm_mood": "home_soft",
            "title_vi": "Khui đơn combo 3 miếng mút tẩy cặn canxi vừa nhận về test thẳng lên vòi sen & vách kính nhà tắm #unboxing",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Vừa nhận gói hàng combo ba miếng mút tẩy cặn canxi xong, em cắt bao khui ra test ngay trong phòng tắm coi có thần thánh như lời đồn không nha!",
                    "clips": [(_s("V402_S02"), 0.0), (_s("V402_S03"), 0.0)],
                    "overlays": [(0.0, 3.4, "Khui đơn combo 3 miếng test ngay phòng tắm", False)],
                },
                {
                    "beat": 2, "max_dur": 7.4,
                    "spoken_vi": "Nhúng nước sạch chà lên củ vòi sen bám cặn trắng với vách kính phòng tắm nè: trời ơi đi sạch bon không cần xịt nước tẩy hắc mũi luôn mấy chị!",
                    "clips": [(_s("V369_S03"), 0.0), (_s("V279_S04"), 0.0), (_s("V352_S03"), 0.0)],
                    "overlays": [(0.0, 3.8, "Không cần nước tẩy · Sạch bong vòi sen & kính", False)],
                },
                {
                    "beat": 3, "max_dur": 5.4,
                    "spoken_vi": "Cấu tạo hai mặt nhám mịn kẹp lõi xốp xanh rất bền, mấy chị bấm giỏ hàng góc trái chốt combo ba miếng đang giảm -50% nha!",
                    "clips": [(_s("V408_S01"), 0.0)],
                    "overlays": [(0.0, 5.8, "Combo 3 miếng siêu hời · Giỏ hàng góc trái", False)],
                },
            ],
        },
        # 18 — Weekend Full Bathroom & Kitchen Shine Routine (Dry voice · Anh Hùng Male)
        {
            "kind": "v3_native", "style_mode": "scenario_native",
            "vid_id": "P01B_V3_18_SCENARIO_WEEKEND_SHINE",
            "persona_id": "vn_warehouse_boss", "bgm_mood": "none",
            "title_vi": "Cuối tuần làm sáng nguyên nhà tắm & gian bếp trong 10 phút chỉ với 1 miếng mút 5 lớp nhúng nước #donnha",
            "beats": [
                {
                    "beat": 1, "max_dur": 6.8,
                    "spoken_vi": "Cuối tuần nhà nào cũng có mấy chỗ inox bị ố nước cứng với rỉ vàng nhìn rất cũ nhà! Chỉ cần cầm miếng mút nhám hai mặt nhúng nước là xử lý gọn hết.",
                    "clips": [(_s("P020_S02"), 0.0), (_s("V229_S02"), 0.0)],
                    "overlays": [(0.0, 3.5, "Làm sáng cả nhà tắm & bếp trong 10 phút", False)],
                },
                {
                    "beat": 2, "max_dur": 7.2,
                    "spoken_vi": "Từ củ sen nhà tắm, vách kính mờ cặn, vòi rửa chén tới thanh inox bị rỉ ố chà vài đường xong lau lại là sáng bóng như nhà mới nhận bàn giao!",
                    "clips": [(_s("V279_S05"), 0.0), (_s("V299_S01"), 0.0), (_s("V293_S02"), 0.0), (_s("V290_S05"), 0.0)],
                    "overlays": [(0.0, 3.8, "Sáng bóng vòi sen, vách kính & thanh inox", False)],
                },
                {
                    "beat": 3, "max_dur": 5.4,
                    "spoken_vi": "Đặt sẵn combo hai ba miếng dùng cả năm cực tiện, link ưu đãi -50% ngay giỏ hàng góc trái anh chị nhé!",
                    "clips": [(_s("V293_S01"), 0.0)],
                    "overlays": [(0.0, 5.8, "Combo 2-3 miếng giảm -50% ngay góc trái", False)],
                },
            ],
        },
        # 19 — Rental Room Move-In / Landlord Hack (Soft BGM · Minh Anh)
        {
            "kind": "v3_native", "style_mode": "scenario_native",
            "vid_id": "P01B_V3_19_SCENARIO_RENTAL_HACK",
            "persona_id": "vn_genz_beauty", "bgm_mood": "upbeat_light",
            "title_vi": "Mới dọn vô phòng trọ vòi nước & gương nhà tắm đóng cặn lâu năm? Mẹo chà sạch bóng chưa tới 20k #phongtro",
            "beats": [
                {
                    "beat": 1, "max_dur": 7.0,
                    "spoken_vi": "Mấy bà mới chuyển phòng trọ gặp cảnh vòi rửa mặt với gương đóng cặn vôi trắng xóa cũ xì thì đừng tốn tiền mua hóa chất nha! Dùng đúng miếng mút nhám lõi xanh này thôi.",
                    "clips": [(_s("V354_S01"), 0.0), (_s("V369_S01"), 0.0)],
                    "overlays": [(0.0, 3.6, "Phòng trọ vòi & gương cũ đóng cặn trắng?", False)],
                },
                {
                    "beat": 2, "max_dur": 7.2,
                    "spoken_vi": "Nhúng nước lã chà nhẹ vài đường trên gương, vòi nước rồi qua kệ bếp bị rỉ ố là sáng bóng tinh tươm như mới thay đồ mới luôn á!",
                    "clips": [(_s("V369_S04"), 0.0), (_s("V318_S01"), 0.0), (_s("V376_S02"), 0.0)],
                    "overlays": [(0.0, 3.8, "Nhúng nước chà nhẹ sáng tinh tươm như mới!", False)],
                },
                {
                    "beat": 3, "max_dur": 5.2,
                    "spoken_vi": "Chưa tới hai chục ngàn mà cứu nguyên cái phòng tắm, bấm giỏ hàng góc trái chốt combo hai ba miếng nha mấy bà!",
                    "clips": [(_s("V408_S04"), 0.0)],
                    "overlays": [(0.0, 5.6, "Combo 2-3 miếng giảm -50% · Giỏ hàng góc trái", False)],
                },
            ],
        },

        # =====================================================================
        # GROUP D (STRICT MAX 1 VIDEO PER SKU!): Store-A B2 Teal Card Test
        # =====================================================================
        # 20 — SINGLE Store-A B2 Teal Card (Bé My)
        {
            "kind": "f4_b2",
            "vid_id": "P01B_V3_20_F4_TEAL_SINGLE",
            "persona_id": "vn_saigon_bestie",
            "bgm_mood": "upbeat_light",
            "headline": "TẨY CẶN CANXI KHÔNG HÓA CHẤT!",
            "selling_point": "Chỉ nhúng nước sạch · 2 mặt nhám mịn + lõi xốp xanh",
            "price_line": "COMBO 2-3 MIẾNG DỌN SÁNG CẢ NHÀ · SALE -50%",
            "bg_rgb": (10, 128, 122),
            "title_vi": "Miếng mút nhám 2 mặt tẩy cặn canxi vách kính, gương & vòi inox chỉ cần nước sạch #giadung #vesinh",
            "narration_blocks": [
                (1, 5.5, "Vách kính nhà tắm mờ cặn canxi, vòi inox ố trắng đừng đổ hóa chất nồng nặc nữa mấy bà ơi!"),
                (2, 6.2, "Chỉ cần nhúng nước sạch miếng mút hai mặt nhám mịn lõi xốp xanh chà nhẹ lên kính, gương và vòi sen là sáng trong tức thì."),
                (3, 5.5, "Tới cả thanh inox rỉ sét hay khay bếp ố vàng chà vài giây cũng sáng bóng soi gương mà không trầy bề mặt."),
                (4, 5.0, "Chốt liền combo hai hoặc ba miếng siêu tiết kiệm ngay giỏ hàng góc trái đang giảm -50%!"),
            ],
            "shot_clips": [
                (_s("P020_S01"), 0.0, 2.6, 0.44),
                (_s("V279_S03"), 0.0, 2.8, 0.44),
                (_s("V369_S04"), 0.0, 2.8, 0.44),
                (_s("V352_S02"), 0.0, 2.6, 0.44),
                (_s("V352_S03"), 0.0, 2.4, 0.44),
                (_s("V293_S03"), 0.0, 2.6, 0.44),
                (_s("V293_S04"), 0.0, 2.4, 0.44),
                (_s("V408_S01"), 0.0, 2.8, 0.44),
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
    # Hard guardrail: assert MAX 1 f4_b2 hard-ad card in the entire 20-video SKU matrix!
    f4_cnt = sum(1 for sp in specs if sp["kind"] == "f4_b2")
    assert f4_cnt <= 1, f"L0 VIOLATION: max 1 f4_b2 per SKU, got {f4_cnt}!"
    for sp in specs:
        clips = [Path(c[0]) for b in sp["beats"] for c in b["clips"]] if sp["kind"] == "v3_native" else [Path(c[0]) for c in sp["shot_clips"]]
        stems = [x.stem for x in clips]
        assert all(x.exists() for x in clips), f"{sp['vid_id']} missing clip!"
        assert len(stems) == len(set(stems)), f"{sp['vid_id']} duplicate clip: {stems}"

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

        print(f"\n>>> [{idx:02d}/{len(specs)}] Rendering {vid_id} ({sp.get('style_mode', sp['kind'])} · bgm={sp['bgm_mood']} · {sp['persona_id']})...", flush=True)
        if sp["kind"] == "v3_native":
            res = render_native_ugc_video(
                sku=SKU,
                vid_id=vid_id,
                style_mode=sp["style_mode"],
                persona_id=sp["persona_id"],
                title_vi=sp["title_vi"],
                beats_spec=sp["beats"],
                audit_dir=AUDIT_DIR,
                bgm_mood=sp["bgm_mood"],
                bgm_used_counts=bgm_counts,
                comment_user=sp.get("comment_user"),
                comment_text=sp.get("comment_text"),
                avatar_rgb=sp.get("avatar_rgb", (59, 130, 246)),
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
        bgm_lbl = res["bgm"].get("track_id") or res["bgm"].get("mode")
        print(f"  [DONE ✅] {vid_id}: {res['total_dur_sec']}s | audio={bgm_lbl} | voice={res['voice_id']}", flush=True)

    if audit_sheets:
        build_batch_contact_overview(audit_sheets, AUDIT_DIR / "p01b_v3_audit_overview.jpg")

    (AUDIT_DIR / "p01b_v3_manifest.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== ALL {len(specs)} V3 NATIVE #01B VIDEOS READY FOR RULE #9 AUDIT ===", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
