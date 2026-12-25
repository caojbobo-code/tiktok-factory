#!/usr/bin/env python3
"""
WF17 Hook Elite Studio — 0-2s High-CTR/CVR AI Video Studio with Multi-Round Self-Evaluation & Iteration.

Designed for TikTok Shop VN GMV Max Racing Campaigns (zero-commission elite AI videos):
  - Pre-screens EVERY candidate clip in `shot_bank/` at 0.15s, 0.65s, mid:
      * Rejects blank white/dark openings (mean < 44 or > 212, std < 38)
      * Rejects static dead openings like empty faucets (motion delta < 6.5)
  - Generates 6 distinct 0-2s opening hook archetypes (CTR & CVR engineered from live winning VN affiliates):
      H01_BACTERIA_SHOCK   : Health/bacteria shock warning (Kim Toan 40% CVR / ROI 3.72 angle)
      H02_INSTANT_WIPE     : 0.0s burnt-pan wipe instant payoff (Quyen Gia Dung 75.5% 2s-play angle)
      H03_NONSTICK_TEST    : Non-stick pan zero-scratch proof
      H04_VS_CONTRAST      : Fast old-vs-new red/green contrast flip
      H05_WATER_FLUSH      : Instant tap-water grease flush ASMR
      H06_VALUE_BOMB       : High-AOV combo price anchor (10 pcs 25K / 20 pcs 34K / 50 pcs 65K)
  - Visual & Audio Craftsmanship:
      * 0.0-2.4s punch-in motion zoom (1.00 -> 1.10) + crisp opening pop/whoosh SFX + 0.04s instant voice onset
      * Zero-occlusion layout: 0-2.4s hook pill strictly in top safe zone (y=105..205px); clean lower-third VN captions;
        native TikTok Shop VN promo/price card ONLY in the final 3.2 seconds (bottom-left, clear of right UI buttons)
      * Pure vector PIL icons + Windows Arial/Tahoma Bold (100% crisp Vietnamese diacritics, zero emoji boxes)
  - Built-In Multi-Round Self-Evaluation & Auto-Iteration (up to 3 rounds):
      * Gate A (Deterministic): 0.15s contrast/brightness + 0.15s->1.2s motion delta + audio RMS + 64-bit dHash dedup (<0.80)
      * Gate B (Gemini Vision 5-Axis Critic): hook_0_2s >= 88, ctr_cvr >= 88, zero_occlusion >= 90,
        vn_text_clean >= 90, product_match >= 90, overall >= 90
      * Any failing video automatically logs exact flaw, blacklists offending source clip(s), refines hook zoom/placement,
        and re-renders in the next round until passing >= 90 pts!
"""
from __future__ import annotations

import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
import csv
import importlib.util
import json
import math
import random
import re
import shutil
import subprocess
import sys
import time
import uuid
import wave
from pathlib import Path

import edge_tts
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
ENGINE_DIR = ROOT / "engine"
WF_DIR = ROOT / "workflows"
QUEUE_FILE = ROOT / "config" / "gmvmax_publish_queue.json"
AI_VISION_CFG = ROOT / "config" / "ai_vision.json"

sys.path.insert(0, str(ENGINE_DIR))
sys.path.insert(0, str(WF_DIR))
try:
    import silent_win  # noqa: F401
except Exception:
    pass
import clip_usage_ledger as clip_ledger

W, H = 720, 1280
FPS = 30
FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()

# ---------------------------------------------------------------------------
# 6 Distinct High-CTR / High-CVR 0-2s Hook Archetypes (2 Variants Each = 12)
# Prices strictly aligned to live Kim Cat Tam Dien Link 1 & Link 2 (H5=0 omitted!)
# ---------------------------------------------------------------------------
HOOK_ARCHETYPES: list[dict] = [
    {
        "id": "H01_BACTERIA_SHOCK_A",
        "archetype": "H01_BACTERIA_SHOCK",
        "psychology_engine": "P2_FEAR",
        "hook_zh": "警告：快扔掉生锈铁丝球！细菌窝还会刮烂锅",
        "tag_text": "CẢNH BÁO BẾP",
        "tag_color": (220, 38, 38),
        "hook_line1": "BỎ NGAY BÚI SẮT RỈ SÉT!",
        "hook_line2": "Ổ VI KHUẨN LÀM XƯỚC HẾT NỒI",
        "hook_style": "alert_red",
        "prefer_hook_keywords": ["chi_lan", "embethangtu", "meeriviu", "burnt_pan"],
        "voice": "vi-VN-HoaiMyNeural",
        "persona_id": "vn_saigon_mom",
        "rate": "+16%",
        "pitch": "+2Hz",
        "beats": [
            ("01_hook_pain", "Mấy bà ơi, bỏ ngay búi sắt rỉ sét bám cơm canh cá hôi rình trong bếp đi nha!"),
            ("02_action_demo", "Đổi sang khăn rửa bát lưới bạc này, cọ xoong nồi cháy khét đi sạch bóng chỉ vài đường."),
            ("03_proof_result", "Chà mạnh trên chảo chống dính mà không hề xước một vết nào luôn nhé."),
            ("04_product_closeup", "Sợi lưới kim loại siêu thoáng, rửa xong xả nước sạch là trôi tuột dầu mỡ, không ẩm mốc."),
            ("05_cta_final", "Mười miếng chỉ hai mươi lăm cành, hai mươi miếng ba mươi tư cành freeship. Tranh thủ bấm giỏ hàng kẻo vài bữa tăng giá tiếc lắm nha mấy bà!"),
        ],
        "beats_zh": [
            "姐妹们，快扔掉厨房里粘满米粒鱼汤又臭又锈的旧铁丝球！",
            "换成这款银丝洗碗布，刷烧焦锅底几下就光亮如新。",
            "在不粘锅上用力猛擦，真的一条划痕都没有哦。",
            "金属网格超透气，洗完一冲油污立刻溜走，绝不发霉发臭。",
            "10片只要25K，20片34K还包邮。赶紧点购物车，不然过几天涨价太可惜了姐妹们！",
        ],
    },
    {
        "id": "H01_BACTERIA_SHOCK_B",
        "archetype": "H01_BACTERIA_SHOCK",
        "psychology_engine": "P2_FEAR",
        "hook_zh": "一人洗碗全家生病？旧洗碗海绵=细菌窝，立刻扔掉！",
        "tag_text": "SỰ THẬT BẾP",
        "tag_color": (234, 88, 12),
        "hook_line1": "MIẾNG RỬA BÁT CŨ = Ổ VI KHUẨN!",
        "hook_line2": "VỨT NGAY TRƯỚC KHI RỬA CHÉN",
        "hook_style": "alert_red",
        "prefer_hook_keywords": ["thanhtuyen", "leydigalvezz", "chi_lan", "saiisantos"],
        "voice": "vi-VN-NamMinhNeural",
        "rate": "+15%",
        "pitch": "+1Hz",
        "beats": [
            ("01_hook_pain", "Một người rửa bát cả nhà chịu trận là có thật đó mấy bà, miếng mút cũ nhớt hôi toàn vi khuẩn!"),
            ("02_action_demo", "Nhà mình chuyển hẳn sang khăn lưới bạc ánh kim này, đánh bay dầu mỡ bám lâu ngày cực nhàn."),
            ("03_proof_result", "Vừa sạch kin kít đáy nồi cháy vừa êm tay, không bị đâm rách tay như búi cọ sắt cũ."),
            ("04_product_closeup", "Dệt hai lớp viền chắc chắn, phơi năm phút là khô ráo hoàn toàn, dùng siêu bền."),
            ("05_cta_final", "Combo mười miếng hai mươi lăm cành, năm mươi miếng chỉ sáu mươi lăm cành. Tranh thủ đặt ngay kẻo về giá gốc tiếc lắm nha!"),
        ],
        "beats_zh": [
            "一人洗碗全家遭罪是真的啊姐妹们，旧海绵又油又臭全是细菌！",
            "我家全换成这种银丝网布，清理积年油垢超级省力。",
            "既把烧焦锅底洗得嘎吱响又护手，绝不像旧铁丝球那样扎破手。",
            "双层锁边超结实，晾5分钟全干透，特别耐用。",
            "10片只要25K，50片才65K。赶紧下单不然恢复原价太可惜啦！",
        ],
    },
    {
        "id": "H02_INSTANT_WIPE_A",
        "archetype": "H02_INSTANT_WIPE",
        "psychology_engine": "P4_PAYOFF",
        "hook_zh": "实测：擦一趟直接光亮如新！烧焦黑锅底全去掉",
        "tag_text": "TEST THỰC TẾ",
        "tag_color": (217, 119, 6),
        "hook_line1": "CHÀ 1 ĐƯỜNG SẠCH BONG!",
        "hook_line2": "ĐÁY NỒI CHÁY ĐEN CŨNG ĐI HẾT",
        "hook_style": "gold_fire",
        "prefer_hook_keywords": ["burnt_pan", "demo", "action"],
        "hook_slot_fallback": "02_action_demo",
        "voice": "vi-VN-HoaiMyNeural",
        "persona_id": "vn_saigon_bestie",
        "rate": "+17%",
        "pitch": "+4Hz",
        "beats": [
            ("01_hook_pain", "Nhìn kỹ nha mấy chị, chà đúng một đường mà đáy nồi cháy đen sạch bong sáng loáng luôn!"),
            ("02_action_demo", "Khăn rửa bát lưới bạc đa năng đánh bay vết dầu mỡ bếp ga cực kỳ nhanh gọn."),
            ("03_proof_result", "Mặt lưới kim loại mềm mịn giúp cọ sạch vết bẩn cứng đầu mà không trầy xước chảo."),
            ("04_product_closeup", "Rửa xong chỉ cần xả dưới vòi nước, dầu mỡ tự trôi sạch không dính cơm canh cá."),
            ("05_cta_final", "Em chốt luôn combo hai mươi miếng chỉ ba mươi tư cành dùng cả năm. Bấm giỏ hàng góc trái kẻo vài bữa tăng giá nha!"),
        ],
        "beats_zh": [
            "姐妹们看仔细了，擦一趟焦黑锅底直接光亮反光！",
            "多功能银丝洗碗布，清理燃气灶重油污超级利落。",
            "柔软细腻的金属网面，顽固污渍一刷就掉还不刮花锅。",
            "洗完水龙头一冲，油污自然滑走，完全不粘米粒鱼汤。",
            "我自己直接拍20片装只要34K用一整年。点左下角购物车别等过几天涨价哦！",
        ],
    },
    {
        "id": "H02_INSTANT_WIPE_B",
        "archetype": "H02_INSTANT_WIPE",
        "psychology_engine": "P4_PAYOFF",
        "hook_zh": "焦黑锅底？3秒刷净！不用泡刺鼻化学清洁剂",
        "tag_text": "3 GIÂY SẠCH",
        "tag_color": (220, 38, 38),
        "hook_line1": "NỒI CHÁY ĐEN? 3 GIÂY SẠCH!",
        "hook_line2": "KHÔNG CẦN NGÂM HÓA CHẤT TẨY",
        "hook_style": "gold_fire",
        "prefer_hook_keywords": ["buithinhuhue", "ducduy", "duyenmexoai", "burnt_pan"],
        "hook_slot_fallback": "02_action_demo",
        "voice": "vi-VN-NamMinhNeural",
        "rate": "+16%",
        "pitch": "-1Hz",
        "beats": [
            ("02_action_demo", "Nồi chảo cháy khét không cần ngâm hóa chất độc hại, dùng khăn lưới bạc chà ba giây sạch ngay."),
            ("02_action_demo", "Mặt lưới dệt sợi ánh bạc tạo bọt siêu nhiều, tiết kiệm hẳn một nửa nước rửa chén."),
            ("03_proof_result", "Lau bếp từ, bồn rửa hay đánh đáy nồi inox đều sạch kin kít như mới mua luôn."),
            ("04_product_closeup", "Mỗi miếng kích thước hai mươi nhân hai mươi phân, bo viền kín không bung sợi."),
            ("05_cta_final", "Chỉ hai mươi lăm cành được hẳn mười miếng, hai mươi miếng ba mươi tư cành. Bấm giỏ hàng mua liền kẻo tăng giá nha!"),
        ],
        "beats_zh": [
            "烧焦锅底不用泡有毒化学剂，银丝布刷3秒直接干净。",
            "银丝网面起泡超多，直接省一半洗洁精。",
            "擦电磁炉、水槽还是刷不锈钢锅底都嘎吱响像新买的一样。",
            "每片20×20cm大尺寸，密实锁边不散丝。",
            "只要25K拿10片，20片34K。快点购物车下手别等涨价哦！",
        ],
    },
    {
        "id": "H03_NONSTICK_TEST_A",
        "archetype": "H03_NONSTICK_TEST",
        "psychology_engine": "P7_PROOF_FOMO",
        "hook_zh": "不粘锅防刮实测：0划痕！用力刷依然保护涂层",
        "tag_text": "TEST CHỐNG XƯỚC",
        "tag_color": (16, 185, 129),
        "hook_line1": "CHẢO CHỐNG DÍNH 0 VẾT XƯỚC!",
        "hook_line2": "CỌ MẠNH VẪN AN TOÀN LỚP PHỦ",
        "hook_style": "emerald_proof",
        "prefer_hook_keywords": ["nonstick", "cobavuonnha", "daoxuanny"],
        "hook_slot_fallback": "02_action_demo",
        "voice": "vi-VN-HoaiMyNeural",
        "persona_id": "vn_hanoi_reviewer",
        "rate": "+15%",
        "pitch": "+1Hz",
        "beats": [
            ("01_hook_pain", "Mấy chị hay sợ cọ mạnh làm tróc chảo chống dính thì xem ngay bài test thực tế này nha!"),
            ("02_action_demo", "Chà trực tiếp khăn lưới bạc lên lòng chảo chống dính, dầu mỡ sạch trơn không một vết xước."),
            ("03_proof_result", "Khác hẳn búi sắt cứng, sợi lưới bạc dệt mịn vừa đủ ma sát sạch bẩn vừa bảo vệ nồi."),
            ("04_product_closeup", "Dùng rửa rau củ, chà vỏ khoai, lau bếp ga đều cực kỳ tiện lợi mỗi ngày."),
            ("05_cta_final", "Mười miếng chỉ hai mươi lăm cành, lấy hai mươi miếng ba mươi tư cành quá hời. Tranh thủ chốt kẻo mai tăng giá nha!"),
        ],
        "beats_zh": [
            "怕用力刷刮坏不粘锅的姐妹，马上看这个真实测试！",
            "直接拿银丝布擦不粘锅底，油污全光零划痕。",
            "和硬铁丝球完全不同，细密银丝既有摩擦力又保护锅涂层。",
            "洗果蔬、擦土豆皮、擦灶台每天都超顺手。",
            "10片只要25K，拿20片34K巨划算。赶紧下单别等明天涨价哦！",
        ],
    },
    {
        "id": "H03_NONSTICK_TEST_B",
        "archetype": "H03_NONSTICK_TEST",
        "psychology_engine": "P7_PROOF_FOMO",
        "hook_zh": "护锅神器：用力刷绝不掉涂层！双层柔软银丝网",
        "tag_text": "BẢO VỆ NỒI",
        "tag_color": (5, 150, 105),
        "hook_line1": "CỌ MẠNH KHÔNG TRÓC CHẢO!",
        "hook_line2": "SỢI LƯỚI BẠC 1 LỚP MỀM MỊN",
        "hook_style": "emerald_proof",
        "prefer_hook_keywords": ["emtrang", "julieanne", "nonstick", "0maimai"],
        "hook_slot_fallback": "02_action_demo",
        "voice": "vi-VN-HoaiMyNeural",
        "rate": "+17%",
        "pitch": "-2Hz",
        "beats": [
            ("02_action_demo", "Chiếc chảo chống dính mấy trăm cành đừng dùng búi sắt chà cho hỏng lớp chống dính nhé mấy bà."),
            ("02_action_demo", "Khăn rửa bát lưới bạc một lớp này cọ sạch mảng bám cứng đầu mà mặt chảo vẫn láng mịn."),
            ("03_proof_result", "Không rỉ sét, không đứt vụn sợi thép rơi vào đồ ăn, an toàn cho sức khỏe cả gia đình."),
            ("04_product_closeup", "Nhìn kỹ từng mắt lưới đều tăm tắp, vắt nhẹ là ráo nước ngay tức thì."),
            ("05_cta_final", "Đang có deal hời mười miếng mười chín cành, hai mươi miếng ba mươi tư cành. Nhấn giỏ hàng đặt ngay kẻo hết deal nhé!"),
        ],
        "beats_zh": [
            "几百K的不粘锅别拿铁丝球把涂层刷报废了姐妹们。",
            "这款双层银丝布刷掉顽固焦垢，锅面依然顺滑如新。",
            "不生锈、不掉碎铁丝进食物，全家入口都安心。",
            "细看每个网眼都均匀整齐，轻轻一拧瞬间干爽。",
            "正搞特价10片25K、20片34K。点购物车马上下单别等活动结束！",
        ],
    },
    {
        "id": "H04_VS_CONTRAST_A",
        "archetype": "H04_VS_CONTRAST",
        "psychology_engine": "P5_CONTRAST",
        "hook_zh": "硬核对比：生锈旧铁丝球 vs 新款双层银丝布",
        "tag_text": "SO SÁNH THỰC TẾ",
        "tag_color": (37, 99, 235),
        "hook_line1": "BÚI SẮT CŨ vs LƯỚI BẠC MỚI",
        "hook_line2": "XƯỚC NỒI RỈ SÉT  ->  SẠCH BONG",
        "hook_style": "vs_split",
        "prefer_hook_keywords": ["thanhtuyen", "burnt_pan", "embethangtu"],
        "voice": "vi-VN-NamMinhNeural",
        "persona_id": "vn_husband_tester",
        "rate": "+16%",
        "pitch": "+2Hz",
        "beats": [
            ("01_hook_pain", "So sánh trực tiếp búi sắt cũ rỉ sét với khăn lưới bạc mới đang gây sốt gian bếp Việt nè mấy bà."),
            ("02_action_demo", "Búi sắt làm xước chảo và bám cặn thức ăn, còn khăn lưới bạc chà tới đâu sạch bóng tới đó."),
            ("03_proof_result", "Thử rửa chảo dầu mỡ nặng, chỉ cần chút nước rửa chén là sạch kin kít luôn."),
            ("04_product_closeup", "Rửa xong giũ nhẹ dưới vòi nước là sạch tinh tươm, không hề ám mùi tanh hôi."),
            ("05_cta_final", "Giá tận kho mười miếng hai mươi lăm cành, hai mươi miếng ba mươi tư cành. Bấm giỏ hàng mua liền kẻo tăng giá nha!"),
        ],
        "beats_zh": [
            "姐妹们直接对比生锈旧铁丝球和最近爆火的银丝洗碗布。",
            "铁丝球既刮锅又卡食物残渣，银丝布刷到哪亮到哪。",
            "实测洗重油炒锅，一点洗洁精就洗得嘎吱响。",
            "洗完水龙头轻轻一抖就干干净净，一点腥臭味都没有。",
            "仓库底价10片25K、20片34K。点购物车快抢不然涨价咯！",
        ],
    },
    {
        "id": "H04_VS_CONTRAST_B",
        "archetype": "H04_VS_CONTRAST",
        "psychology_engine": "P5_CONTRAST",
        "hook_zh": "厨房升级对比：发臭油腻海绵 vs 不沾油速干银丝布",
        "tag_text": "NÂNG CẤP BẾP",
        "tag_color": (79, 70, 229),
        "hook_line1": "MÚT HÔI NHỚT vs KHĂN LƯỚI BẠC",
        "hook_line2": "KHÔNG DÍNH DẦU · SIÊU NHANH KHÔ",
        "hook_style": "vs_split",
        "prefer_hook_keywords": ["leydigalvezz", "meeriviu", "saiisantos"],
        "voice": "vi-VN-HoaiMyNeural",
        "rate": "+15%",
        "pitch": "+3Hz",
        "beats": [
            ("01_hook_pain", "Ai còn dùng miếng mút bọt biển nhớt dầu hôi rình thì đổi sang khăn lưới bạc ngay đi mấy vợ!"),
            ("02_action_demo", "Cầm gọn tay, cọ sạch nồi niêu xoong chảo lẫn mặt bếp kính cực kỳ nhẹ nhàng."),
            ("03_proof_result", "Không giữ nước bẩn, không mốc đen, giữ gian bếp lúc nào cũng sạch thơm."),
            ("04_product_closeup", "Mỗi lần em mua hẳn hai mươi miếng thay dần cả năm tính ra chưa tới hai cành một chiếc."),
            ("05_cta_final", "Combo hai mươi miếng chỉ ba mươi tư cành, năm mươi miếng sáu mươi lăm cành. Nhấn giỏ hàng đặt ngay kẻo tiếc nha!"),
        ],
        "beats_zh": [
            "还在用油腻发臭海绵的姐妹快换成银丝洗碗布吧！",
            "抓握顺手，刷锅碗瓢盆和玻璃灶台都超轻松。",
            "不积脏水、不发黑发霉，厨房时刻清爽卫生。",
            "我每次直接囤20片轮着用一整年，算下来一片不到2K。",
            "20片装只要34K，50片只要65K。点购物车赶紧下单别后悔！",
        ],
    },
    {
        "id": "H05_WATER_FLUSH_A",
        "archetype": "H05_WATER_FLUSH",
        "psychology_engine": "P4_PAYOFF",
        "hook_zh": "水冲3秒油污全溜走！不沾油腻不发霉",
        "tag_text": "KHÔNG DÍNH DẦU",
        "tag_color": (2, 132, 199),
        "hook_line1": "XẢ NƯỚC TRÔI SẠCH DẦU 3 GIÂY!",
        "hook_line2": "KHÔNG BÁM NHỚT · KHÔNG HÔI MỐC",
        "hook_style": "aqua_clean",
        "prefer_hook_keywords": ["tap_rinse", "bbmmong", "geeann", "lobachi"],
        "hook_slot_fallback": "03_proof_result",
        "voice": "vi-VN-HoaiMyNeural",
        "persona_id": "vn_saigon_mom",
        "rate": "+16%",
        "pitch": "+0Hz",
        "beats": [
            ("01_hook_pain", "Nhìn nước xả qua khăn lưới bạc nè mấy chị, dầu mỡ trôi tuột sạch trơn chỉ trong ba giây!"),
            ("02_action_demo", "Rửa chảo chiên rán nhiều dầu mỡ xong khăn vẫn sạch bong, không dính nhớt tay."),
            ("03_proof_result", "Kết cấu lưới dệt hở giúp nước thoát cực nhanh, treo lên vài phút là khô ráo."),
            ("04_product_closeup", "Một chiếc khăn dùng thay cả búi sắt lẫn giẻ lau bếp, bền gấp nhiều lần mút thường."),
            ("05_cta_final", "Mười miếng chỉ hai mươi lăm cành, hai mươi miếng ba mươi tư cành đang freeship. Bấm giỏ hàng chốt liền kẻo tăng giá nha!"),
        ],
        "beats_zh": [
            "姐妹们看水冲过银丝布，油污3秒直接溜得干干净净！",
            "洗完满是油的煎锅，抹布依然光洁不黏手。",
            "镂空网格排干飞快，挂起来几分钟就干爽。",
            "一片顶铁丝球+普通抹布，耐用度是海绵的好几倍。",
            "10片才25K，20片34K还包邮。快点购物车下单别等涨价！",
        ],
    },
    {
        "id": "H05_WATER_FLUSH_B",
        "archetype": "H05_WATER_FLUSH",
        "psychology_engine": "P4_PAYOFF",
        "hook_zh": "不沾油·超速干！洗完油炸锅冷水一冲如新",
        "tag_text": "SIÊU THOÁT NƯỚC",
        "tag_color": (14, 116, 144),
        "hook_line1": "KHÔNG DÍNH DẦU · SIÊU NHANH KHÔ!",
        "hook_line2": "RỬA CHẢO CHIÊN XONG VẪN SẠCH TINH",
        "hook_style": "aqua_clean",
        "prefer_hook_keywords": ["tap_rinse", "proof", "rinse"],
        "hook_slot_fallback": "03_proof_result",
        "voice": "vi-VN-NamMinhNeural",
        "rate": "+15%",
        "pitch": "+3Hz",
        "beats": [
            ("03_proof_result", "Rửa chảo chiên rán đầy dầu mỡ mà xả nhẹ nước lạnh khăn đã sạch tinh tươm như mới luôn mấy bà."),
            ("02_action_demo", "Khăn lưới bạc ánh kim chà sạch mảng bám cứng đầu mà không làm trầy mặt chảo."),
            ("03_proof_result", "Không tích nước, không có mùi hôi ẩm mốc khó chịu như khăn vải thông thường."),
            ("04_product_closeup", "Bo viền may kỹ, giặt vắt thoải mái không rách không xổ sợi."),
            ("05_cta_final", "Đặt ngay combo hai mươi miếng ba mươi tư cành hoặc năm mươi miếng sáu mươi lăm cành kẻo vài bữa tăng giá nha!"),
        ],
        "beats_zh": [
            "洗完满是油的煎炸锅，冷水轻轻一冲抹布就干净如新啦姐妹们。",
            "银丝网布轻松刷掉顽固污渍还不伤锅面。",
            "不积水，绝没有普通抹布那种潮湿馊臭味。",
            "锁边车线扎实，用力搓拧也不破不脱丝。",
            "马上下单20片装34K或50片装65K，别等过几天涨价哦！",
        ],
    },
    {
        "id": "H06_VALUE_BOMB_A",
        "archetype": "H06_VALUE_BOMB",
        "psychology_engine": "P6_VALUE_BOMB",
        "hook_zh": "价格核弹：25K=10片用一整年！双层不沾油银丝布",
        "tag_text": "DEAL SỐC 12.12",
        "tag_color": (225, 29, 72),
        "hook_line1": "19K = 10 MIẾNG · 34K = 20 MIẾNG!",
        "hook_line2": "KHĂN LƯỚI BẠC 1 LỚP KHÔNG DÍNH DẦU",
        "hook_style": "price_bomb",
        "prefer_hook_keywords": ["chi_lan", "closeup", "stack", "demo"],
        "hook_slot_fallback": "04_product_closeup",
        "voice": "vi-VN-HoaiMyNeural",
        "persona_id": "vn_genz_beauty",
        "rate": "+17%",
        "pitch": "+5Hz",
        "beats": [
            ("04_product_closeup", "Chỉ mười chín cành mà cầm nguyên xấp mười khăn rửa bát lưới bạc dùng cả năm chưa hết mấy bà ơi!"),
            ("02_action_demo", "Cọ xoong nồi cháy khét, chảo chống dính hay bếp ga bám dầu đều sạch bóng tức thì."),
            ("03_proof_result", "Không trầy xước chảo, không đâm tay, xả nước nhẹ là trôi sạch hết dầu mỡ."),
            ("04_product_closeup", "Em chọn hẳn combo hai mươi miếng chỉ ba mươi tư cành, giá hạt dẻ rẻ hơn ngoài chợ một nửa."),
            ("05_cta_final", "Hàng sẵn kho giao nhanh, tranh thủ bấm giỏ hàng màu cam bên dưới kẻo vài bữa tăng giá tiếc lắm nha!"),
        ],
        "beats_zh": [
            "只要25K就能拿走整整10片银丝洗碗布，用一整年都用不完姐妹们！",
            "刷烧焦锅、不粘锅还是油腻燃气灶，瞬间光亮。",
            "不刮锅、不扎手，清水一冲油污全掉。",
            "我自己直接选20片装才34K，白菜价比菜市场便宜一半。",
            "现货速发，赶紧点下面橙色购物车，不然过几天涨价太可惜！",
        ],
    },
    {
        "id": "H06_VALUE_BOMB_B",
        "archetype": "H06_VALUE_BOMB",
        "psychology_engine": "P6_VALUE_BOMB",
        "hook_zh": "仓库白菜价：单片仅1.7K·20片34K！买一次全年换新布",
        "tag_text": "GIÁ TẬN KHO",
        "tag_color": (190, 18, 60),
        "hook_line1": "CHỈ 1.7K/MIẾNG · 20 MIẾNG 34K!",
        "hook_line2": "MUA 1 LẦN THAY KHĂN SẠCH CẢ NĂM",
        "hook_style": "price_bomb",
        "prefer_hook_keywords": ["closeup", "demo", "nonstick", "burnt_pan"],
        "hook_slot_fallback": "04_product_closeup",
        "voice": "vi-VN-NamMinhNeural",
        "persona_id": "vn_warehouse_boss",
        "rate": "+16%",
        "pitch": "+0Hz",
        "beats": [
            ("04_product_closeup", "Tính ra chưa tới hai cành một miếng khăn rửa bát lưới bạc hai lớp cao cấp này luôn mấy chị."),
            ("02_action_demo", "Đánh sạch vết cháy đáy nồi, dầu mỡ bếp ga chỉ trong vài giây mà không hại da tay."),
            ("03_proof_result", "Không bám dầu, không hôi ẩm mốc, cọ chảo chống dính hoàn toàn không trầy xước."),
            ("04_product_closeup", "Combo hai mươi miếng ba mươi tư cành, lấy năm mươi miếng chỉ sáu mươi lăm cành cực hời."),
            ("05_cta_final", "Ưu đãi có hạn, tranh thủ bấm giỏ hàng góc trái chọn combo hai mươi miếng kẻo hết sale nha mấy bà!"),
        ],
        "beats_zh": [
            "算下来这种高端双层银丝布一片还不到2K啊姐妹们。",
            "几秒刷净焦黑锅底和灶台油污，完全不伤手。",
            "不沾油、不发霉发臭，刷不粘锅零刮痕。",
            "20片装34K，拿50片只要65K巨划算。",
            "特惠有限，赶紧点左下角购物车拍20片装别等活动没了！",
        ],
    },
    # =========================================================================
    # V2.3 STRONG-CONTRAST EYE-CATCHER SPLIT-SCREEN PACK (C01..C04)
    # Engineered from Link-1 live converting data: H01 (16.7% CVR / 2 orders) x H03 (50% 2s / 40% 6s)!
    # 4 distinct Gemini 3.8 expressive VN personas (zero voice overlap!) + true top/bottom VS split-screen 0-3s hook!
    # =========================================================================
    {
        "id": "C01_VS_SPLIT_GREASE_A",
        "archetype": "H04_VS_CONTRAST",
        "psychology_engine": "P5_CONTRAST",
        "split_vs": True,
        "split_top_clip": "tt_thanhtuyen32_7686362338248838418_ai_01_pain.mp4",
        "split_bottom_clip": "ai_hook_sc04_nonstick_pan_wipe.mp4",
        "split_top_label": "KHĂN CŨ: BÁM DẦU · HÔI MỐC",
        "split_bottom_label": "LƯỚI BẠC: 1 ĐƯỜNG SẠCH BONG",
        "hook_zh": "上下真分屏强对比：发臭脏抹布越擦越油 vs 银丝布一擦光亮",
        "tag_text": "SO SÁNH TRỰC TIẾP",
        "tag_color": (220, 38, 38),
        "hook_line1": "KHĂN CŨ vs LƯỚI BẠC MỚI!",
        "hook_line2": "1 BÊN HÔI NHỚT · 1 BÊN SẠCH BONG",
        "hook_style": "alert_red",
        "prefer_hook_keywords": ["nonstick", "sc04", "burnt_pan"],
        "voice": "vi-VN-HoaiMyNeural",
        "persona_id": "vn_saigon_mom",
        "rate": "+16%",
        "pitch": "+2Hz",
        "beats": [
            ("01_hook_pain", "Nhìn hai nửa màn hình nè mấy bà! Khăn cũ bết dầu hôi rình, còn khăn lưới bạc quẹt phát sạch bong!"),
            ("02_action_demo", "Bỏ ngay miếng mút vi khuẩn với búi sắt rỉ sét bám cơm canh cá trong bếp đi nha."),
            ("03_proof_result", "Chà mạnh chảo chống dính sạch trơn dầu mỡ mà không xước một vết nào luôn."),
            ("04_product_closeup", "Dệt hai lớp viền chắc, xả vòi nước trôi sạch dầu, treo năm phút khô ráo."),
            ("05_cta_final", "Kho Bình Dương sẵn hàng, mười miếng hai mươi lăm cành, hai mươi miếng ba mươi tư cành freeship. Bấm giỏ hàng ngay kẻo tăng giá nha!"),
        ],
        "beats_zh": [
            "姐妹们看上下半屏对比！旧抹布越擦越油发臭，银丝布一抹直接光亮！",
            "快扔掉厨房里满是细菌的旧海绵和粘饭粒发腥的生锈铁丝球！",
            "直接刷不粘锅，油污全光而且真的一条划痕都没有。",
            "双层锁边结实耐用，洗完水龙头一冲油污滑走，挂5分钟全干。",
            "平阳仓现货，10片仅19K、20片34K包邮。赶紧点购物车不然涨价太可惜！",
        ],
    },
    {
        "id": "C02_VS_SPLIT_RINSE_A",
        "archetype": "H05_WATER_FLUSH",
        "psychology_engine": "P4_PAYOFF",
        "split_vs": True,
        "split_top_clip": "tt_meeriviu2026_7697248451775515924_ai_01_pain.mp4",
        "split_bottom_clip": "ai_hook_sc05_tap_rinse_fastdry.mp4",
        "split_top_label": "CHẢO DẦU MỠ · KHÓ RỬA",
        "split_bottom_label": "XẢ NƯỚC 3 GIÂY TRÔI SẠCH",
        "hook_zh": "上下真分屏强对比：重油腻锅底 vs 水冲3秒银丝布油污全溜走",
        "tag_text": "TEST DẦU MỠ THỰC TẾ",
        "tag_color": (217, 119, 6),
        "hook_line1": "NỒI DẦU MỠ vs XẢ NƯỚC 3 GIÂY!",
        "hook_line2": "KHÔNG DÍNH NHỚT · KHÔNG HÔI MỐC",
        "hook_style": "gold_fire",
        "prefer_hook_keywords": ["tap_rinse", "sc05", "meeriviu"],
        "voice": "vi-VN-HoaiMyNeural",
        "persona_id": "vn_saigon_bestie",
        "rate": "+17%",
        "pitch": "+4Hz",
        "beats": [
            ("01_hook_pain", "Nhìn so sánh nè mấy chị! Chảo dầu mỡ nặng cỡ này mà khăn lưới bạc xả nước ba giây sạch tinh!"),
            ("02_action_demo", "Khác hẳn búi sắt đâm tay rỉ sét, sợi lưới bạc mềm đánh bay cháy khét đáy nồi cực nhanh."),
            ("03_proof_result", "Cọ xoong inox, bếp ga hay chảo chống dính đều sáng loáng, không bám cặn tanh hôi."),
            ("04_product_closeup", "Tạo bọt nhiều tiết kiệm nước rửa chén, vắt nhẹ khô thoáng không mốc đen."),
            ("05_cta_final", "Em chốt combo hai mươi miếng ba mươi tư cành dùng cả năm. Bấm giỏ hàng kẻo hết deal nha mấy chị!"),
        ],
        "beats_zh": [
            "天哪姐妹们看对比！这么重的油锅，银丝布水冲3秒直接干干净净！",
            "和扎手生锈的铁丝球完全不同，柔软金属网几秒刷净焦黑锅底。",
            "刷不锈钢锅、灶台和不粘锅全光亮，不卡食物残渣不发臭。",
            "起泡超多省洗洁精，轻轻一拧瞬间干爽绝不发黑发霉。",
            "我自己直接拍20片装34K用一整年。点左下角购物车别等特价结束！",
        ],
    },
    {
        "id": "C03_VS_SPLIT_BURNT_A",
        "archetype": "H03_NONSTICK_TEST",
        "psychology_engine": "P7_PROOF_FOMO",
        "split_vs": True,
        "split_top_clip": "clean_tt_geeannfinds_7713868706874445077_ai_04_demo.mp4",
        "split_bottom_clip": "ai_hook_sc01_burnt_pan_contrast.mp4",
        "split_top_label": "BÚI SẮT: XƯỚC HỎNG CHẢO",
        "split_bottom_label": "LƯỚI BẠC: SẠCH BONG 0 XƯỚC",
        "hook_zh": "上下真分屏强对比：几百K不粘锅别用铁丝球刮烂 vs 银丝布0划痕净油",
        "tag_text": "TEST CHỐNG XƯỚC",
        "tag_color": (16, 185, 129),
        "hook_line1": "BÚI SẮT XƯỚC NỒI vs LƯỚI BẠC!",
        "hook_line2": "CHẢO CHỐNG DÍNH SẠCH 0 VẾT XƯỚC",
        "hook_style": "emerald_proof",
        "prefer_hook_keywords": ["nonstick", "burnt_pan", "sc01"],
        "voice": "vi-VN-HoaiMyNeural",
        "persona_id": "vn_hanoi_reviewer",
        "rate": "+15%",
        "pitch": "+1Hz",
        "beats": [
            ("01_hook_pain", "Chảo chống dính mấy trăm nghìn đừng dùng búi sắt chà tróc hết lớp phủ nha mấy chị!"),
            ("02_action_demo", "Xem bài test đối chứng: khăn lưới bạc dệt hai lớp đánh bay cháy khét cực nhanh."),
            ("03_proof_result", "Mặt chảo vẫn láng mịn không một vết xước, an toàn không rơi mảnh thép vào đồ ăn."),
            ("04_product_closeup", "Dùng cả khô lẫn ướt, từ cọ nồi chảo tới chà vỏ khoai rửa rau đều siêu tiện."),
            ("05_cta_final", "Giá tận kho mười miếng hai mươi lăm cành, hai mươi miếng ba mươi tư cành freeship. Đặt ngay kẻo về giá gốc nha!"),
        ],
        "beats_zh": [
            "几百K的不粘锅千万别拿铁丝球把涂层全刮报废了姐妹们！",
            "看这个对照实测：双层银丝布既有足够摩擦力轻松刷掉焦垢。",
            "锅面依然顺滑零划痕，也不掉碎铁丝进食物，全家吃着更安心。",
            "干湿两用，从刷焦锅到擦土豆皮洗果蔬每天都超顺手。",
            "仓库直发价10片25K、20片34K包邮。马上下单别等过几天恢复原价！",
        ],
    },
    {
        "id": "C04_CONTRAST_VALUE_BOMB_A",
        "archetype": "H06_VALUE_BOMB",
        "psychology_engine": "P6_VALUE_BOMB",
        "split_vs": True,
        "split_top_clip": "tt_buithinhuhue1_7692326469707533576_ai_02_demo.mp4",
        "split_bottom_clip": "tt_khtocqx_7611092469006093576_ai_05_closeup.mp4",
        "split_top_label": "NỒI BẨN · BÚI SẮT RỈ SÉT",
        "split_bottom_label": "20 MIẾNG 34K (CHỈ 1.7K/CÁI)",
        "hook_zh": "上下真分屏强对比：冠军黑锅暴力擦亮镜头 vs 20片厚叠仅1.7K/片炸价",
        "tag_text": "GIÁ TẬN KHO 1.7K",
        "tag_color": (225, 29, 72),
        "hook_line1": "BỎ BÚI SẮT — CHỈ 1.7K/MIẾNG!",
        "hook_line2": "20 MIẾNG 34K · DÙNG SẠCH CẢ NĂM",
        "hook_style": "price_bomb",
        "prefer_hook_keywords": ["pjgege", "closeup", "stack"],
        "voice": "vi-VN-NamMinhNeural",
        "persona_id": "vn_husband_tester",
        "rate": "+16%",
        "pitch": "+0Hz",
        "beats": [
            ("01_hook_pain", "Một người rửa bát cả nhà chịu mùi mút cũ! Đổi sang khăn lưới bạc chỉ hơn một cành một miếng đi anh chị!"),
            ("02_action_demo", "Cọ đáy nồi cháy đen với bếp ga dính dầu, quẹt mấy đường sáng bóng như mới."),
            ("03_proof_result", "Không xước chảo chống dính, không đâm tay, xả nước nhẹ trôi tuột dầu mỡ."),
            ("04_product_closeup", "Lấy hẳn xấp hai mươi miếng dày dặn viền kín, thay cả năm rẻ hơn ngoài chợ một nửa."),
            ("05_cta_final", "Kho Bình Dương sẵn hàng: mười miếng hai mươi lăm cành, hai mươi miếng ba mươi tư cành, năm mươi miếng sáu mươi lăm cành. Bấm giỏ hàng chốt ngay!"),
        ],
        "beats_zh": [
            "一人洗碗全家闻旧海绵馊味！快换成一片才1块多的银丝洗碗布吧！",
            "看刷烧焦黑锅底和油腻燃气灶，抹几下就亮得像新买的一样。",
            "不刮不粘锅、不扎破手，水龙头一冲油污立刻全溜走。",
            "每次直接囤一厚叠20片密实锁边款，轮着用一整年比菜场便宜一半。",
            "平阳仓现货速发，10片25K、20片34K、50片65K。点购物车马上抢不然涨价！",
        ],
    },
    {
        "id": "H07_HYBRID_WIPE_VALUE",
        "archetype": "H07_HYBRID_V24",
        "psychology_engine": "P4_PAYOFF_X_P6_VALUE",
        "hook_zh": "【V2.4实盘杂交】H02 61%停划擦焦锅开头 × H06 2.68%CTR 20片34K炸价收口",
        "tag_text": "SẠCH 3 GIÂY · 1.7K",
        "tag_color": (225, 29, 72),
        "hook_line1": "CỌ 3 GIÂY SẠCH NỒI CHÁY!",
        "hook_line2": "20 MIẾNG CHỈ 34K · FREESHIP",
        "hook_style": "price_bomb",
        "prefer_hook_keywords": ["wf24", "burnt_pan", "demo", "action"],
        "voice": "vi-VN-HoaiMyNeural",
        "persona_id": "vn_saigon_mom",
        "rate": "+16%",
        "pitch": "+2Hz",
        "beats": [
            ("01_hook_pain", "Nhìn nha mấy chị! Đáy nồi cháy đen cọ ba giây sáng bóng liền!"),
            ("02_action_demo", "Khăn lưới bạc đánh bay dầu mỡ bếp ga siêu nhẹ tay."),
            ("03_proof_result", "Không trầy chảo chống dính, xả nước là trôi sạch dầu không hôi."),
            ("04_product_closeup", "Giá tận kho Bình Dương, xấp hai mươi miếng chỉ hơn một cành một miếng!"),
            ("05_cta_final", "Mười miếng hai lăm cành, thêm chín cành lấy luôn hai mươi miếng ba tư cành freeship! Bấm giỏ hàng ngay!"),
        ],
        "beats_zh": [
            "姐妹看仔细！烧焦黑锅底刷3秒立刻闪亮如新！",
            "银丝网布轻松擦掉锅底和灶台油污，超省力。",
            "不刮花不粘锅，清水一冲油污全掉绝不发臭。",
            "平阳仓直发价，20片一叠平均一片才1.7K！",
            "10片25K、加9K直接拿20片34K包邮！快点购物车！",
        ],
    },
    {
        "id": "H08_HYBRID_NONSTICK_FEAR",
        "archetype": "H08_HYBRID_V24",
        "psychology_engine": "P7_PROOF_X_P2_FEAR",
        "hook_zh": "【V2.4实盘杂交】H03 57.5%高留存不粘锅实测开头 × H01 29.2%CVR细菌恐慌收口",
        "tag_text": "CẢNH BÁO CHẢO",
        "tag_color": (220, 38, 38),
        "hook_line1": "ĐỪNG DÙNG BÚI SẮT HỎNG CHẢO!",
        "hook_line2": "VỨT MÚT Ổ VI KHUẨN — ĐỔI NGAY",
        "hook_style": "alert_red",
        "prefer_hook_keywords": ["wf24", "nonstick", "proof", "rinse"],
        "voice": "vi-VN-HoaiMyNeural",
        "persona_id": "vn_saigon_bestie",
        "rate": "+16%",
        "pitch": "+1Hz",
        "beats": [
            ("01_hook_pain", "Chảo chống dính đừng dùng búi sắt kẻo tróc, miếng mút cũ toàn vi khuẩn đó mấy bà!"),
            ("02_action_demo", "Test trực tiếp khăn lưới bạc chà mạnh không hề xước một vết nào."),
            ("03_proof_result", "Đánh sạch dầu mỡ nhanh gọn, xả nước trôi tuột không ẩm mốc."),
            ("04_product_closeup", "Mỗi tuần thay một miếng bảo vệ cả nhà, tính ra chưa tới hai nghìn!"),
            ("05_cta_final", "Trợ giá hai mươi miếng chỉ ba tư cành freeship, năm mươi miếng sáu lăm cành. Chốt góc trái ngay!"),
        ],
        "beats_zh": [
            "不粘锅别再用铁丝球刮涂层，旧海绵全是细菌窝啊姐妹！",
            "实测银丝洗碗布用力刷不粘锅，真的一条划痕都没有。",
            "去油污超快，水龙头一冲就干净绝不发霉。",
            "每周换一片保护全家，一片不到两千盾！",
            "特价20片只要34K包邮、50片65K，快点左下角下单！",
        ],
    },
    # =========================================================================
    # V2.4 WINNER-FUSION SPLIT-SCREEN 1:5 FISSION PACK (V24_F01..V24_F05)
    # Fuses ALL live-verified winning genes:
    #   - C04/C01 True Top/Bottom VS Split-Screen Opener (72.8% 2s / 61.1% 6s!)
    #   - H01 Bacteria-Shock / Rust Fear Middle (26.9%-29.2% CVR, beating top affiliate!)
    #   - H06 20-Piece Decoy Value Bomb Close (ROI 2.49 SCALE winner, updated 10pc=25K / 20pc=34K / 50pc=65K!)
    #   - 5 Distinct Expressive Gemini 3.8 VN Human Voices (ZERO voice repetition!)
    # =========================================================================
    {
        "id": "V24_F01_SPLIT_FEAR_VALUE",
        "archetype": "H01_BACTERIA_SHOCK",
        "psychology_engine": "P5_SPLIT_X_P2_FEAR_X_P6_VALUE",
        "split_vs": True,
        "split_top_clip": "tt_thanhtuyen32_7686362338248838418_ai_01_pain.mp4",
        "split_bottom_clip": "ai_hook_sc03_stack20_value_tap.mp4",
        "split_top_label": "MÚT CŨ = Ổ VI KHUẨN HÔI",
        "split_bottom_label": "20 MIẾNG 34K · SẠCH CẢ NĂM",
        "hook_zh": "【V2.4王炸合体 #1】真分屏旧海绵细菌恐吓 × 20片34K诱饵炸价（西贡宝妈）",
        "tag_text": "CẢNH BÁO VI KHUẨN",
        "tag_color": (220, 38, 38),
        "hook_line1": "VỨT NGAY MÚT CŨ Ổ VI KHUẨN!",
        "hook_line2": "20 MIẾNG LƯỚI BẠC CHỈ 34K",
        "hook_style": "alert_red",
        "prefer_hook_keywords": ["wf24", "nonstick", "sc03", "demo"],
        "voice": "vi-VN-HoaiMyNeural",
        "persona_id": "vn_saigon_mom",
        "rate": "+16%",
        "pitch": "+2Hz",
        "beats": [
            ("01_hook_pain", "Mấy bà ơi, vứt ngay miếng mút cũ đen nhớt ổ vi khuẩn đi, đổi sang khăn lưới bạc sạch bong liền!"),
            ("02_action_demo", "Không dính cơm, không bám canh cá tanh hôi, cọ nồi cháy khét mấy giây sáng loáng."),
            ("03_proof_result", "Chà mạnh chảo chống dính êm ru không một vết xước, xả vòi nước ba giây ráo khô không mốc."),
            ("04_product_closeup", "Mỗi tuần thay một miếng bảo vệ sức khỏe cả nhà, tính ra chưa tới hai nghìn một chiếc!"),
            ("05_cta_final", "Mười miếng hai lăm cành, thêm chín cành chốt luôn hai mươi miếng ba tư cành freeship. Bấm giỏ hàng ngay!"),
        ],
        "beats_zh": [
            "姐妹们快扔掉发黑油腻满是细菌的旧海绵，换银丝布一下就干净！",
            "不粘米粒、不挂鱼汤腥臭，烧焦黑锅几秒就刷亮。",
            "用力刷不粘锅零划痕，水龙头冲3秒速干绝不发霉。",
            "每周换一片保护全家健康，算下来一片不到2K！",
            "10片25K，加9K直接拿20片34K包邮！快点购物车下单！",
        ],
    },
    {
        "id": "V24_F02_SPLIT_RUST_VALUE",
        "archetype": "H04_VS_CONTRAST",
        "psychology_engine": "P5_SPLIT_X_P2_FEAR_X_P6_VALUE",
        "split_vs": True,
        "split_top_clip": "tt_buithinhuhue1_7692326469707533576_ai_02_demo.mp4",
        "split_bottom_clip": "ai_hook_sc04_nonstick_pan_wipe.mp4",
        "split_top_label": "BÚI SẮT RỈ · XƯỚC CHẢO",
        "split_bottom_label": "LƯỚI BẠC: SẠCH BONG 0 XƯỚC",
        "hook_zh": "【V2.4王炸合体 #2】C04冠军72.8%分屏镜头 × 铁丝球生锈恐吓 × 20片34K（胡志明闺蜜）",
        "tag_text": "SO SÁNH THỰC TẾ",
        "tag_color": (225, 29, 72),
        "hook_line1": "BỎ BÚI SẮT RỈ SÉT ĐÂM TAY!",
        "hook_line2": "THÊM 9K ĐƯỢC HẲN 20 MIẾNG 34K",
        "hook_style": "price_bomb",
        "prefer_hook_keywords": ["wf24", "sc04", "proof", "demo"],
        "voice": "vi-VN-HoaiMyNeural",
        "persona_id": "vn_saigon_bestie",
        "rate": "+17%",
        "pitch": "+3Hz",
        "beats": [
            ("01_hook_pain", "Trời ơi bỏ ngay búi sắt rỉ sét đâm tay đi mấy chị, nhìn khăn lưới bạc chà phát sạch kin kít nè!"),
            ("02_action_demo", "Búi sắt rơi vụn thép vô đồ ăn cực độc, còn sợi lưới bạc dệt hai lớp vừa mềm vừa đánh bay dầu mỡ."),
            ("03_proof_result", "Cọ chảo chống dính, bếp ga hay đáy nồi inox sáng như mới, giũ nhẹ dưới nước trôi sạch dầu."),
            ("04_product_closeup", "Kho Bình Dương sẵn hàng dày dặn bo viền chắc, dùng thay cả năm siêu tiết kiệm."),
            ("05_cta_final", "Lấy mười miếng hai lăm cành, thêm đúng chín cành chốt combo hai mươi miếng ba tư cành freeship nha mấy chị!"),
        ],
        "beats_zh": [
            "天哪快扔掉生锈扎手的铁丝球吧姐妹，看银丝布一擦嘎吱响干净！",
            "铁丝球掉碎铁屑进饭菜超危险，双层银丝布又软又强力去油。",
            "刷不粘锅、燃气灶和不锈钢锅底全光亮，水一抖油污全滑走。",
            "平阳仓现货厚实密实锁边，囤一叠轮换用一年超省钱。",
            "10片25K，只加9K直接拿20片34K包邮，快点左下角抢！",
        ],
    },
    {
        "id": "V24_F03_SPLIT_BURNT_VALUE",
        "archetype": "H06_VALUE_BOMB",
        "psychology_engine": "P5_SPLIT_X_P4_PAYOFF_X_P6_VALUE",
        "split_vs": True,
        "split_top_clip": "tt_0maimai123_7688751043726855425_ai_01_demo.mp4",
        "split_bottom_clip": "ai_hook_sc01_burnt_pan_contrast.mp4",
        "split_top_label": "NỒI CHÁY ĐEN · MÚT HÔI",
        "split_bottom_label": "CỌ 3 GIÂY SÁNG BÓNG · 1.7K",
        "hook_zh": "【V2.4王炸合体 #3】WF24爆款FB开头分屏 × 3秒擦焦锅不伤锅 × 20片34K（河内测评姐）",
        "tag_text": "TEST SẠCH 3 GIÂY",
        "tag_color": (16, 185, 129),
        "hook_line1": "NỒI CHÁY ĐEN CỌ 3 GIÂY SẠCH!",
        "hook_line2": "KHÔNG XƯỚC CHẢO · 20 MIẾNG 34K",
        "hook_style": "emerald_proof",
        "prefer_hook_keywords": ["wf24", "burnt_pan", "sc01", "closeup"],
        "voice": "vi-VN-HoaiMyNeural",
        "persona_id": "vn_hanoi_reviewer",
        "rate": "+16%",
        "pitch": "+1Hz",
        "beats": [
            ("01_hook_pain", "Đáy nồi cháy đen không cần ngâm hóa chất độc hại, xem khăn lưới bạc cọ ba giây sạch bong nè chị em!"),
            ("02_action_demo", "Khác hẳn miếng mút tích tụ vi khuẩn gây hôi bếp, lưới bạc tạo bọt nhiều tiết kiệm nước rửa chén."),
            ("03_proof_result", "Cọ trực tiếp chảo chống dính êm ái không trầy lớp phủ, rửa xong treo năm phút khô ráo."),
            ("04_product_closeup", "Chốt thẳng xấp hai mươi miếng dùng cả năm tính ra chỉ một nghìn bảy trăm đồng một miếng."),
            ("05_cta_final", "Đang trợ giá hai mươi miếng ba tư cành, năm mươi miếng sáu lăm cành freeship. Chốt giỏ hàng kẻo hết deal!"),
        ],
        "beats_zh": [
            "烧焦黑锅底不用泡有毒化学剂，看银丝布3秒刷得锃亮姐妹们！",
            "告别积满细菌发臭的旧海绵，银丝网起泡多还能省洗洁精。",
            "直接刷不粘锅温和零刮痕，洗完挂5分钟就全干不发霉。",
            "直接拍一叠20片用一整年，算下来一片只要1.7K盾。",
            "现在特惠20片34K、50片65K包邮，赶紧点购物车别等涨价！",
        ],
    },
    {
        "id": "V24_F04_SPLIT_FAMILY_FEAR",
        "archetype": "H01_BACTERIA_SHOCK",
        "psychology_engine": "P5_SPLIT_X_P2_FEAR_X_P6_VALUE",
        "split_vs": True,
        "split_top_clip": "tt_meeriviu2026_7697248451775515924_ai_01_pain.mp4",
        "split_bottom_clip": "tt_khtocqx_7611092469006093576_ai_05_closeup.mp4",
        "split_top_label": "MÚT BẨN · Ổ VI KHUẨN BẾP",
        "split_bottom_label": "20 MIẾNG 34K (CHỈ 1.7K/CÁI)",
        "hook_zh": "【V2.4王炸合体 #4】C04同款冠军男声Anh Tuấn × 一人洗碗全家生病细菌恐吓 × 20片34K",
        "tag_text": "AN TOÀN CẢ NHÀ",
        "tag_color": (220, 38, 38),
        "hook_line1": "1 NGƯỜI RỬA · CẢ NHÀ ĂN VI KHUẨN?",
        "hook_line2": "ĐỔI KHĂN LƯỚI BẠC — 20 MIẾNG 34K",
        "hook_style": "alert_red",
        "prefer_hook_keywords": ["wf24", "closeup", "demo", "proof"],
        "voice": "vi-VN-NamMinhNeural",
        "persona_id": "vn_husband_tester",
        "rate": "+16%",
        "pitch": "+0Hz",
        "beats": [
            ("01_hook_pain", "Một miếng mút rửa bát dùng cả tháng chứa hàng triệu vi khuẩn đó anh chị! Đổi ngay sang khăn lưới bạc đi!"),
            ("02_action_demo", "Đánh sạch dầu mỡ nồi niêu xoong chảo cực nhanh, không bám cặn cơm canh cá gây mùi tanh."),
            ("03_proof_result", "Không rỉ sét, không đâm tay, cọ chảo chống dính vẫn láng mịn không trầy xước."),
            ("04_product_closeup", "Xả nhẹ dưới vòi nước trôi tuột dầu mỡ, một xấp hai mươi miếng thay mới liên tục cả năm."),
            ("05_cta_final", "Mười miếng hai lăm cành, thêm chín cành lấy hẳn hai mươi miếng ba tư cành freeship. Bấm giỏ hàng đặt ngay!"),
        ],
        "beats_zh": [
            "一块海绵用一个月藏着几百万细菌啊家人们！快换成银丝洗碗布！",
            "刷重油锅碗瓢盆巨快，绝不粘饭粒鱼汤残渣不发腥臭。",
            "不生锈、不扎手，刷不粘锅依然顺滑零划痕。",
            "水龙头一冲油污全溜走，一叠20片常换常用一整年。",
            "10片25K，加9K直接拿20片34K包邮，快点购物车下单！",
        ],
    },
    {
        "id": "V24_F05_SPLIT_RINSE_20PC",
        "archetype": "H06_VALUE_BOMB",
        "psychology_engine": "P5_SPLIT_X_P4_PAYOFF_X_P6_VALUE",
        "split_vs": True,
        "split_top_clip": "wf24_facebook_ads_1083040398100760_01.mp4",
        "split_bottom_clip": "ai_hook_sc05_tap_rinse_fastdry.mp4",
        "split_top_label": "KHĂN DÍNH DẦU · HÔI MỐC",
        "split_bottom_label": "XẢ NƯỚC 3 GIÂY · 20 MIẾNG 34K",
        "hook_zh": "【V2.4王炸合体 #5】平阳仓老哥男声Anh Hùng × 3秒冲净不发霉 × 20/50片仓库底价",
        "tag_text": "XẢ KHO BÌNH DƯƠNG",
        "tag_color": (217, 119, 6),
        "hook_line1": "XẢ NƯỚC 3 GIÂY TRÔI SẠCH DẦU!",
        "hook_line2": "KHO BÌNH DƯƠNG: 20 MIẾNG 34K",
        "hook_style": "gold_fire",
        "prefer_hook_keywords": ["wf24", "sc05", "demo", "closeup"],
        "voice": "vi-VN-NamMinhNeural",
        "persona_id": "vn_warehouse_boss",
        "rate": "+16%",
        "pitch": "-1Hz",
        "beats": [
            ("01_hook_pain", "Khăn rửa bát nhà chị em cứ nhớt dầu hôi mốc là phải bỏ ngay, nhìn lưới bạc xả nước ba giây sạch tinh nè!"),
            ("02_action_demo", "Dệt hai lớp ánh bạc bền gấp năm lần, đánh cháy khét bếp ga và đáy nồi cực kỳ nhẹ tay."),
            ("03_proof_result", "Không dính dầu mỡ, không rỉ sét, an toàn êm ái cho chảo chống dính mấy trăm nghìn."),
            ("04_product_closeup", "Hàng sẵn kho Bình Dương giao hỏa tốc, lấy xấp hai mươi miếng chỉ hơn một cành một cái."),
            ("05_cta_final", "Combo hai mươi miếng ba tư cành, năm mươi miếng sáu lăm cành freeship. Bấm giỏ hàng chốt ngay kẻo tăng giá!"),
        ],
        "beats_zh": [
            "家里洗碗布又油又臭发霉赶紧扔，看银丝布水冲3秒直接干干净净！",
            "双层银丝编织耐用5倍，刷焦黑锅底和油腻灶台超省力。",
            "不沾油、不生锈，几百K的不粘锅放心刷零刮痕。",
            "平阳仓现货极速发，囤20片一叠一片才1.7K。",
            "20片装34K、50片65K包邮，赶紧点购物车锁价别等涨价！",
        ],
    },
    # -----------------------------------------------------------------------
    # V2.5 DUAL-ENGINE MASTER FUSION SLOTS (Muse 3-Lock 5s UGC × Local 4080 Wan2.1-VACE)
    # -----------------------------------------------------------------------
    {
        "id": "V25_DUAL_MUSE_PAN",
        "archetype": "H01_BACTERIA_SHOCK",
        "psychology_engine": "P5_DUAL_MUSE_X_4080_FEAR_VALUE",
        "split_vs": True,
        "split_top_clip": "tt_meeriviu2026_7697248451775515924_ai_01_pain.mp4",
        "split_bottom_clip": "muse_3lock_20261209_221916.mp4",
        "split_top_label": "MÚT CŨ BẨN · Ổ VI KHUẨN",
        "split_bottom_label": "LƯỚI BẠC CHÀ NỒI CHÁY · SẠCH 3S",
        "hook_zh": "【V2.5双引擎合体 #1】Muse3Lock焦锅实擦 × 本地4080水冲秒净 × 西贡宝妈Chị Lan",
        "tag_text": "TEST THẬT 100%",
        "tag_color": (220, 38, 38),
        "hook_line1": "ĐÁY NỒI CHÁY ĐEN? CHÀ 3 GIÂY SÁNG BÓNG!",
        "hook_line2": "KHĂN LƯỚI BẠC 1 LỚP · 20 MIẾNG 34K",
        "hook_style": "alert_red",
        "prefer_hook_keywords": ["muse_3lock_20261209_221916", "ai_hook_sc05", "demo", "proof"],
        "voice": "vi-VN-HoaiMyNeural",
        "persona_id": "vn_saigon_mom",
        "rate": "+16%",
        "pitch": "+1Hz",
        "beats": [
            ("01_hook_pain", "Nhìn đáy nồi cháy đen này mấy bà, khăn lưới bạc chà một đường sáng bóng liền!"),
            ("02_action_demo", "Bỏ búi sắt rỉ sét và mút cũ nhớt vi khuẩn đi, lưới bạc tạo bọt cực mịn."),
            ("03_proof_result", "Cọ chảo chống dính 0 vết xước, xả vòi nước ba giây trôi sạch dầu mỡ."),
            ("04_product_closeup", "Dệt hai lớp ánh bạc khóa viền bền bỉ, treo năm phút khô ráo không hôi bếp."),
            ("05_cta_final", "Mười miếng hai lăm cành, thêm chín cành lấy hai mươi miếng ba tư cành freeship! Chốt giỏ cam ngay!"),
        ],
        "beats_zh": [
            "姐妹们近看这焦黑锅底，拿银丝布一刷直接锃亮！",
            "再也不用扎手生锈铁丝球和发臭细菌海绵了，银丝网起泡超绵密。",
            "刷不粘锅温和零划痕，水龙头冲3秒油污瞬间流光。",
            "双层银丝锁边超耐用，挂5分钟就干爽绝不发臭。",
            "平阳仓特惠10片25K，加9K翻倍拿20片34K包邮，快点小黄车！",
        ],
    },
    {
        "id": "V25_DUAL_MUSE_NONSTICK",
        "archetype": "H06_VALUE_BOMB",
        "psychology_engine": "P5_DUAL_MUSE_X_4080_NONSTICK_VALUE",
        "split_vs": True,
        "split_top_clip": "muse_3lock_20261209_222522.mp4",
        "split_bottom_clip": "ai_hook_sc03_stack20_value_tap.mp4",
        "split_top_label": "CHẢO DẦU ỚT · 0 TRẦY CHỐNG DÍNH",
        "split_bottom_label": "XẤP 20 MIẾNG 34K (1.7K/MIẾNG)",
        "hook_zh": "【V2.5双引擎合体 #2】Muse3Lock辣椒油不粘锅0划痕 × 本地4080 20片厚叠 × 实测男声Anh Tuấn",
        "tag_text": "0 XƯỚC CHẢO",
        "tag_color": (5, 150, 105),
        "hook_line1": "CHẢO CHỐNG DÍNH ĐẦY DẦU ỚT? 1 LƯỢT SẠCH BONG!",
        "hook_line2": "KHÔNG TRẦY LỚP PHỦ · 20 MIẾNG 34K",
        "hook_style": "emerald_clean",
        "prefer_hook_keywords": ["muse_3lock_20261209_222522", "ai_hook_sc03", "demo", "closeup"],
        "voice": "vi-VN-NamMinhNeural",
        "persona_id": "vn_husband_tester",
        "rate": "+16%",
        "pitch": "+0Hz",
        "beats": [
            ("01_hook_pain", "Chảo chống dính mấy trăm nghìn dính đầy dầu ớt đừng lấy búi sắt cọ tróc hết lớp phủ nha mấy chị!"),
            ("02_action_demo", "Dùng khăn lưới bạc hai lớp này lau nhẹ một đường là dầu mỡ sạch bong mà mặt chảo vẫn láng mịn."),
            ("03_proof_result", "Xả lại dưới vòi nước sạch tinh không bám dầu, không hôi tanh như miếng mút rửa bát cũ."),
            ("04_product_closeup", "Lấy nguyên xấp hai mươi miếng dày dặn dùng thay mới quanh năm, tính ra chỉ một nghìn bảy một miếng."),
            ("05_cta_final", "Đang trợ giá hai mươi miếng ba tư cành, năm mươi miếng sáu lăm cành freeship kho Bình Dương. Nhấn giỏ hàng đặt liền nha!"),
        ],
        "beats_zh": [
            "几百K的不粘锅沾满辣椒油千万别拿铁丝球把涂层刮花啦姐妹们！",
            "用这款双层银丝布轻轻一擦油污全净，锅面依然顺滑如新。",
            "水冲一下干干净净不挂油，绝不像旧海绵发臭发腥。",
            "直接拿厚厚一叠20片全年常换新，算下来一片仅1.7K。",
            "平阳仓特惠20片34K、50片65K包邮，赶紧点购物车下单！",
        ],
    },
    # =========================================================================
    # V3.0 FULL-SCREEN NATIVE 5-SLOT LONG-SHOT PACK (Zero Hard-Ad Split / Zero Bottom White Card!)
    # Engineered from Good-vs-Bad Autopsy (6/6 Native = 122 orders ROI 2.04-3.72 vs 6/6 Split = 0 orders)
    # + FastMoss 36.79万单 TOP15 Formula + 光羽 5-Axis Audience Matrix × Pre-Render Audit CSV!
    # =========================================================================
    {
        "id": "V30_FOAM_REDNET_MOM",
        "archetype": "H01_BACTERIA_SHOCK",
        "psychology_engine": "P5_V3_NATIVE_FOAM_REDNET_MOM",
        "comment_bubble_vi": "Khăn lưới bạc này có tạo bọt không hay chà bị trầy chảo chống dính vậy shop?",
        "audience_segment": "传统越南家庭主妇/宝妈 (24/25)",
        "v3_native_long": True,
        "split_vs": False,
        "hook_zh": "【V3.0全屏原生长镜 #1 · 传统主妇】0-3s起泡破疑+越南红网兜菜渣痛点 × 西贡宝妈Chị Lan",
        "tag_text": "SẠCH BONG 3S",
        "tag_color": (220, 38, 38),
        "hook_line1": "BỎ NGAY GIẺ RỬA CHÉN CŨ BÁM DẦU MỠ HÔI RÌNH!",
        "hook_line2": "KHĂN LƯỚI BẠC 1 LỚP TẠO BỌT · 10 MIẾNG 19K",
        "hook_style": "ugc_native",
        "prefer_hook_keywords": ["dp13_vn_red_net", "dp03_moldy_sponge", "pain"],
        "prefer_slot2_keywords": ["muse_3lock_20261210_080509", "muse_3lock", "demo"],
        "voice": "vi-VN-HoaiMyNeural",
        "persona_id": "vn_saigon_mom",
        "rate": "+8%",
        "pitch": "+1Hz",
        "beats": [
            ("01_hook_pain", "Mấy bà ơi, bỏ ngay miếng giẻ rửa chén cũ bám dầu mỡ hôi rình đi! Sợ khăn lưới bạc không bọt thì nhìn nè, xịt rửa chén bọt bông mịn luôn!"),
            ("02_action_demo", "Đáy nồi cháy đen với chảo dầu mỡ lâu ngày, em chà khăn lưới bạc một lớp dệt mịn một đường là sáng bóng, không rỉ sét không đau tay."),
            ("03_proof_result", "Rửa xong xả vòi nước đúng ba giây dầu mỡ trôi tuột hết, treo năm phút khô ráo không bao giờ có mùi hôi bếp."),
            ("04_product_closeup", "Em tự chốt nguyên xấp hai mươi miếng dệt mịn khóa viền chắc chắn, thay mới dần cả năm tính ra chỉ một nghìn bảy một miếng."),
            ("05_cta_final", "Kho Bình Dương trợ giá mười miếng mười chín cành, lấy hai mươi miếng ba tư cành freeship siêu hời! Bấm giỏ trái liền nha!"),
        ],
        "beats_zh": [
            "姐妹们赶紧扔掉粘满米粒鱼汤发臭的红塑料网兜洗碗球吧！怕银丝布不起泡的看好了，挤点洗洁精立马搓出绵密白泡！",
            "烧焦黑锅底和陈年油锅，拿双层银丝布轻轻一擦直接锃亮，完全不扎手也不会像老铁丝球那样生锈。",
            "最爽的是洗完放水龙头下冲3秒油污瞬间流光，绝不卡菜渣，挂起来5分钟就干爽绝不发臭。",
            "我自己直接囤了厚厚一叠20片锁边加厚款，全年常换新算下来一片只要1.7K超划算。",
            "平阳仓特惠10片25K，加9K翻倍拿20片34K包邮！姐妹们赶紧点左下角小黄车别等优惠结束啦！",
        ],
    },
    {
        "id": "V30_NONSTICK_HUSBAND",
        "archetype": "H03_NONSTICK_TEST",
        "psychology_engine": "P7_V3_NATIVE_NONSTICK_HUSBAND",
        "audience_segment": "不粘锅/高价厨具家庭 (24/25)",
        "v3_native_long": True,
        "split_vs": False,
        "hook_zh": "【V3.0全屏原生长镜 #2 · 不粘锅家庭】生锈铁丝球刮花涂层的痛点 × 实测男声Anh Tuấn",
        "tag_text": "0 XƯỚC CHẢO",
        "tag_color": (5, 150, 105),
        "hook_line1": "ĐỪNG LẤY BÚI SẮT CỌ HỎNG CHẢO CHỐNG DÍNH!",
        "hook_line2": "LƯỚI BẠC 1 LỚP 0 XƯỚC · 10 MIẾNG 19K",
        "hook_style": "ugc_native",
        "prefer_hook_keywords": ["dp02_rusty_steel_wool", "dp05_chili_oil", "muse_3lock_20261209_222522"],
        "prefer_slot2_keywords": ["muse_3lock_20261209_222522", "nonstick", "demo"],
        "voice": "vi-VN-NamMinhNeural",
        "persona_id": "vn_husband_tester",
        "rate": "+8%",
        "pitch": "+0Hz",
        "beats": [
            ("01_hook_pain", "Chảo chống dính mấy trăm nghìn mà còn lấy búi sắt gỉ cọ tróc lớp phủ là phí cả cái chảo luôn đó anh chị ơi!"),
            ("02_action_demo", "Đổi qua khăn lưới bạc một lớp dệt mịn này, chảo đầy dầu ớt chỉ cần lau nhẹ một lượt là sạch bong mà mặt chảo vẫn láng mịn 0 vết xước."),
            ("03_proof_result", "Sợi lưới bạc mềm êm vò không châm chích tay, xả vòi nước ba giây trôi sạch dầu mỡ không nhớt rít khó chịu."),
            ("04_product_closeup", "Xấp hai mươi miếng chuẩn hai mươi nhân hai mươi xăng ti mét, may viền chắc chắn chà nồi quanh năm không bung sợi."),
            ("05_cta_final", "Kho Bình Dương xả giá hai mươi miếng ba tư nghìn, năm mươi miếng sáu lăm nghìn freeship. Anh chị bấm giỏ trái đặt liền nha!"),
        ],
        "beats_zh": [
            "花几百K买的不粘锅还在用生锈铁丝球刮花涂层太心疼啦，看这一道道划痕整个锅都报废了！",
            "自从家里换了这款双层银丝布，满锅红辣椒油和焦糊酱汁轻轻一擦就干干净净，锅面顺滑零划痕。",
            "银丝网面柔软不扎手，揉搓起泡超轻松，洗完水龙头一冲油污秒净不挂油不发黏。",
            "厚厚一叠20片标准20×20cm大尺寸，四周精密锁边全年猛刷不散边、不掉铁屑。",
            "今天平阳仓直发20片仅34K、50片65K包邮，赶紧点左下角购物车给家里囤上！",
        ],
    },
    {
        "id": "V30_GREASE_RENTER",
        "archetype": "H02_INSTANT_WIPE",
        "psychology_engine": "P4_V3_NATIVE_GREASE_RENTER",
        "audience_segment": "上班族/年轻租房快手做饭党 (22/25)",
        "v3_native_long": True,
        "split_vs": False,
        "hook_zh": "【V3.0全屏原生长镜 #3 · 租房上班族】焦底黑锅/厚油燃气灶痛点 × 胡志明闺蜜Bé My",
        "tag_text": "SẠCH NHANH 3S",
        "tag_color": (217, 119, 6),
        "hook_line1": "ĐÁY NỒI CHÁY ĐEN & BẾP GA ĐÓNG DẦU MỠ?",
        "hook_line2": "LAU NHẸ SẠCH BONG · KHÔ NHANH 5 PHÚT",
        "hook_style": "ugc_native",
        "prefer_hook_keywords": ["dp01_burnt_wok", "dp04_greasy_gas_stove", "dp06_range_hood"],
        "prefer_slot2_keywords": ["muse_3lock_20261209_221916", "demo", "pan"],
        "voice": "vi-VN-HoaiMyNeural",
        "persona_id": "vn_saigon_bestie",
        "rate": "+8%",
        "pitch": "+2Hz",
        "beats": [
            ("01_hook_pain", "Đi làm về mệt chỉ muốn ăn gọn mà nhìn đáy nồi cháy đen với bếp ga đóng dầu mỡ là muốn bỏ bữa luôn mấy bà ơi!"),
            ("02_action_demo", "Thử khăn lưới bạc cứu tinh hội ở trọ nè! Cọ trực tiếp vết cháy nồi với dầu bếp vài đường sạch kin kít khỏi ngâm nước."),
            ("03_proof_result", "Lưới thưa thoáng khí rửa xong vắt nhẹ treo lên là khô cong, phòng trọ nhỏ không lo mùi hôi ẩm mốc như mút cũ."),
            ("04_product_closeup", "Nguyên xấp hai mươi miếng dày dặn nặng tay, chia riêng miếng rửa chén, lau bếp, lau bàn ăn cực kỳ gọn gàng sạch sẽ."),
            ("05_cta_final", "Mười miếng mười chín cành, khuyên thật lấy thẳng hai mươi miếng ba tư cành freeship siêu hời! Bấm giỏ cam góc trái chốt liền nha!"),
        ],
        "beats_zh": [
            "姐妹们下班累得只想快手吃顿饭，看到烧焦大黑锅和厚油燃气灶是不是瞬间崩溃？",
            "快试试这款银丝洗碗布简直是租房党救星！直接刷焦底锅和灶台厚油几下就亮，根本不用泡水一小时。",
            "网格透气洗完一拧挂上立马速干，小出租屋也完全不担心像旧海绵那样发臭发霉。",
            "拿上一整叠20片厚实沉手，专门分片洗碗、擦灶台、擦餐桌干净又卫生。",
            "10片25K，但真心建议加9K直接拍20片34K包邮最划算！赶紧点左下角小黄车锁定优惠！",
        ],
    },
    {
        "id": "V30_VALUE_STOCKUP_NORTH",
        "archetype": "H06_VALUE_BOMB",
        "psychology_engine": "P2_P6_V3_NATIVE_STOCKUP_NORTH",
        "audience_segment": "精打细算囤货大家庭 (22/25)",
        "v3_native_long": True,
        "split_vs": False,
        "hook_zh": "【V3.0全屏原生长镜 #4 · 大家庭囤货】发霉海绵渗黑水健康恐惧 × 河内测评姐Chị Hà",
        "tag_text": "20 MIẾNG 34K",
        "tag_color": (124, 58, 237),
        "hook_line1": "MỘT NGƯỜI RỬA BÁT · CẢ NHÀ ĂN VI KHUẨN?",
        "hook_line2": "THAY KHĂN LƯỚI BẠC · 50 MIẾNG CHỈ 65K",
        "hook_style": "ugc_native",
        "prefer_hook_keywords": ["dp03_moldy_sponge", "dp08_sink_strainer", "dp07_greasy_glass_lid"],
        "prefer_slot2_keywords": ["muse_3lock", "demo", "proof"],
        "voice": "vi-VN-HoaiMyNeural",
        "persona_id": "vn_hanoi_reviewer",
        "rate": "+8%",
        "pitch": "-1Hz",
        "beats": [
            ("01_hook_pain", "Một người rửa bát cả nhà ăn vi khuẩn là có thật đó các chị ơi! Nhìn miếng mút cũ thấm nước dầu đen ngòm ẩm mốc kìa!"),
            ("02_action_demo", "Đổi sang khăn lưới bạc một lớp dệt mịn ngay các chị, vừa mềm mịn tạo bọt nhanh vừa đánh bay dầu mỡ nồi niêu nắp vung sạch bóng."),
            ("03_proof_result", "Không giữ nước bẩn, không rụng vụn sắt như búi cọ cũ, xả qua vòi nước là sạch tinh tươm yên tâm sức khỏe cả nhà."),
            ("04_product_closeup", "Nhà đông người cứ lấy combo hai mươi hoặc năm mươi miếng thay mới mỗi tuần, tính ra rẻ hơn mua chợ một nửa."),
            ("05_cta_final", "Giá kho Bình Dương hôm nay hai mươi miếng ba tư nghìn, năm mươi miếng sáu lăm nghìn freeship! Nhấn giỏ trái kẻo về giá gốc nhé!"),
        ],
        "beats_zh": [
            "姐妹们一人洗碗全家吃细菌是真的！看这发霉旧海绵挤出满池黑油水，怎么可能洗得干净碗？",
            "赶紧换成双层银丝洗碗布吧，柔软起泡快，锅底油垢、锅盖油边和水槽黏泥轻松刷净。",
            "最重要的是不积脏水、不掉铁屑，洗完水龙头一冲干干净净，全家入口健康更安心。",
            "家里人多直接囤20片或50片组合装，每周换一片新布，算下来比菜市场便宜一半！",
            "平阳仓今天特惠20片仅34K、50片仅65K包邮到家，姐妹们抓紧点左下角购物车别等明天涨价！",
        ],
    },
]


# ---------------------------------------------------------------------------
# Helpers: FFmpeg, Clip Pre-Screening, dHash, Fonts, PIL Overlays, Audio
# ---------------------------------------------------------------------------
def probe_duration(mp4: Path) -> float:
    r = subprocess.run([FFMPEG, "-hide_banner", "-i", str(mp4)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr or "")
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def extract_frame_rgb(mp4: Path, ts: float, w: int = 120, h: int = 214) -> np.ndarray | None:
    p = subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-ss", f"{max(0.0, ts):.2f}", "-i", str(mp4),
         "-frames:v", "1", "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"],
        capture_output=True,
    )
    if len(p.stdout) != w * h * 3:
        return None
    return np.frombuffer(p.stdout, dtype=np.uint8).reshape(h, w, 3)


def compute_dhash64(arr_rgb: np.ndarray) -> int:
    im = Image.fromarray(arr_rgb).convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    px = np.asarray(im, dtype=np.int16)
    bits = (px[:, 1:] > px[:, :-1]).flatten()
    val = 0
    for b in bits:
        val = (val << 1) | int(b)
    return val


def dhash_similarity(h1: int, h2: int) -> float:
    diff = bin(h1 ^ h2).count("1")
    return 1.0 - diff / 64.0


def _count_internal_scene_cuts(mp4: Path, threshold: float = 0.34) -> int:
    """Count internal FFmpeg visual scene cuts inside a single shot_bank clip so V3 long-take
    assembly avoids choppy multi-cut affiliate fragments that trip L0 `choppy_avg_shot`."""
    try:
        r = subprocess.run(
            [FFMPEG, "-hide_banner", "-i", str(mp4), "-vf", f"select='gt(scene,{threshold:.2f})',showinfo", "-f", "null", "-"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=12,
        )
        return len(re.findall(r"pts_time:\s*([0-9.]+)", r.stderr or ""))
    except Exception:
        return 0


def scan_clean_shot_bank(shot_bank: Path) -> dict[str, list[dict]]:
    """Pre-screen ALL clips in shot_bank for brightness, contrast, motion energy, opening dHash,
    and internal scene cuts (persisted in `shot_bank/_clip_meta_cache.json` so repeat runs take <0.1s!)."""
    slots = ["01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot"]
    cache_p = shot_bank / "_clip_meta_cache.json"
    cache: dict[str, dict] = {}
    if cache_p.exists():
        try:
            cache = json.loads(cache_p.read_text(encoding="utf-8"))
        except Exception:
            cache = {}
    cache_dirty = False
    bank: dict[str, list[dict]] = {}
    for slot in slots:
        d = shot_bank / slot
        cands: list[dict] = []
        if not d.exists():
            bank[slot] = cands
            continue
        for mp4 in sorted(d.glob("*.mp4")):
            # L0 Pure-Real Gate (Boss directive): NEVER mix legacy AI-generated clips into E-drive real-footage renders
            if mp4.name.lower().startswith(("muse_3lock_", "dirty_4080_", "ai_hook_", "wf26c_")):
                continue
            # Known watermark/PiP or non-SE-Asian Western-kitchen clips spotted in visual audit
            if any(bad in mp4.name for bad in (
                "tt_embethangtu15_7674232598733917460_ai_01_pain",
                "tt_leydigalvezz_",
                "tt_khtocqx_7611092469006093576_ai_03_proof",
            )):
                continue
            st = mp4.stat()
            ckey = f"{slot}/{mp4.name}"
            cached = cache.get(ckey)
            if (
                isinstance(cached, dict)
                and cached.get("size") == st.st_size
                and int(cached.get("mtime") or 0) == int(st.st_mtime)
                and "internal_cuts" in cached
            ):
                if not cached.get("clean"):
                    continue
                cands.append({
                    "path": mp4,
                    "name": mp4.name,
                    "slot": slot,
                    "dur": float(cached["dur"]),
                    "mean": float(cached["mean"]),
                    "std": float(cached["std"]),
                    "motion": float(cached["motion"]),
                    "dhash": int(cached["dhash"]),
                    "internal_cuts": int(cached["internal_cuts"]),
                    "is_ai_hook": mp4.name.startswith("ai_hook_"),
                })
                continue
            cache_dirty = True
            dur = probe_duration(mp4)
            if dur < 2.0:
                cache[ckey] = {"size": st.st_size, "mtime": int(st.st_mtime), "clean": False, "internal_cuts": 0}
                continue
            f1 = extract_frame_rgb(mp4, 0.15)
            f2 = extract_frame_rgb(mp4, min(0.75, dur * 0.4))
            f3 = extract_frame_rgb(mp4, min(1.5, dur * 0.65))
            if f1 is None or f2 is None:
                cache[ckey] = {"size": st.st_size, "mtime": int(st.st_mtime), "clean": False, "internal_cuts": 0}
                continue
            mean1 = float(f1.mean())
            std1 = float(f1.std())
            motion12 = float(np.abs(f2.astype(np.float32) - f1.astype(np.float32)).mean())
            motion23 = float(np.abs(f3.astype(np.float32) - f2.astype(np.float32)).mean()) if f3 is not None else motion12
            motion = max(motion12, motion23)
            # Hard reject blank white/black/washed-out clips!
            if std1 < 38.0 or mean1 < 44.0 or mean1 > 212.0:
                cache[ckey] = {"size": st.st_size, "mtime": int(st.st_mtime), "clean": False, "internal_cuts": 0}
                continue
            # Hard reject white rounded phone-frame / heavy black letterbox clips!
            left_edge, right_edge = f1[:, :6, :], f1[:, -6:, :]
            if (left_edge.mean() > 228 and left_edge.std() < 18 and right_edge.mean() > 228 and right_edge.std() < 18):
                cache[ckey] = {"size": st.st_size, "mtime": int(st.st_mtime), "clean": False, "internal_cuts": 0}
                continue
            if (left_edge.mean() < 18 and left_edge.std() < 10 and right_edge.mean() < 18 and right_edge.std() < 10):
                cache[ckey] = {"size": st.st_size, "mtime": int(st.st_mtime), "clean": False, "internal_cuts": 0}
                continue
            dhash_val = compute_dhash64(f1)
            icuts = _count_internal_scene_cuts(mp4)
            cache[ckey] = {
                "size": st.st_size,
                "mtime": int(st.st_mtime),
                "clean": True,
                "dur": round(dur, 3),
                "mean": round(mean1, 1),
                "std": round(std1, 1),
                "motion": round(motion, 1),
                "dhash": dhash_val,
                "internal_cuts": icuts,
            }
            cands.append({
                "path": mp4,
                "name": mp4.name,
                "slot": slot,
                "dur": dur,
                "mean": round(mean1, 1),
                "std": round(std1, 1),
                "motion": round(motion, 1),
                "dhash": dhash_val,
                "internal_cuts": icuts,
                "is_ai_hook": mp4.name.startswith("ai_hook_"),
            })
        # Rank continuous single-take (internal_cuts==0) + high motion + contrast first
        cands.sort(key=lambda c: (int(c.get("internal_cuts", 0)) == 0, c["motion"] >= 7.0, c["motion"] * 1.4 + c["std"] * 0.4), reverse=True)
        bank[slot] = cands
        active_cnt = sum(1 for c in cands if c["motion"] >= 6.5)
        smooth_cnt = sum(1 for c in cands if int(c.get("internal_cuts", 0)) == 0)
        print(f"[SHOT_BANK] {slot:20s}: {len(cands):2d} clean ({active_cnt:2d} high-motion, {smooth_cnt:2d} 0-cut single-take)", flush=True)
    if cache_dirty:
        try:
            cache_p.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
    return bank


def load_vn_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    paths = (
        ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/tahomabd.ttf", "C:/Windows/Fonts/segoeuib.ttf"]
        if bold
        else ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/tahoma.ttf", "C:/Windows/Fonts/segoeui.ttf"]
    )
    for p in paths:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def draw_rounded_box(draw: ImageDraw.ImageDraw, xy, radius: int, fill, outline=None, width: int = 0):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def fit_font_to_width(draw: ImageDraw.ImageDraw, text: str, max_w: int, start_size: int, min_size: int = 20, bold: bool = True):
    sz = start_size
    while sz >= min_size:
        f = load_vn_font(sz, bold=bold)
        bb = draw.textbbox((0, 0), text, font=f)
        if (bb[2] - bb[0]) <= max_w:
            return f
        sz -= 2
    return load_vn_font(min_size, bold=bold)


def render_split_vs_overlay_png(spec: dict, out_png: Path) -> None:
    """Render pure-vector TikTok native Top-vs-Bottom Split-Screen VS divider & red/green contrast badges (ZERO emoji tofu boxes!)."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    mid_y = H // 2  # 640

    # Crisp glowing horizontal split line
    draw.rectangle([0, mid_y - 4, W, mid_y + 4], fill=(255, 255, 255, 245))
    draw.rectangle([0, mid_y - 6, W, mid_y - 4], fill=(0, 0, 0, 120))
    draw.rectangle([0, mid_y + 4, W, mid_y + 6], fill=(0, 0, 0, 120))

    # Center VS badge (bold red-gold circle)
    r = 38
    cx, cy = W // 2, mid_y
    draw.ellipse([cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3], fill=(0, 0, 0, 160))
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(220, 38, 38, 255), outline=(254, 240, 138, 255), width=4)
    f_vs = load_vn_font(30, bold=True)
    vb = draw.textbbox((0, 0), "VS", font=f_vs)
    draw.text((cx - (vb[2] - vb[0]) // 2, cy - (vb[3] - vb[1]) // 2 - 4), "VS", font=f_vs, fill=(255, 255, 255, 255))

    # Top-half red pill (bottom-left of top frame, y=578..620 — zero overlap with top hook banner!)
    top_lbl = str(spec.get("split_top_label") or "KHĂN CŨ: BÁM DẦU · XƯỚC NỒI")
    f_lbl = load_vn_font(20, bold=True)
    tb = draw.textbbox((0, 0), top_lbl, font=f_lbl)
    tw = (tb[2] - tb[0]) + 48
    tx0, ty0 = 22, mid_y - 56
    draw_rounded_box(draw, [tx0, ty0, tx0 + tw, ty0 + 38], radius=12, fill=(185, 28, 28, 232), outline=(255, 255, 255, 190), width=2)
    # Pure vector white X icon inside left badge
    ix, iy = tx0 + 18, ty0 + 19
    draw.line([ix - 6, iy - 6, ix + 6, iy + 6], fill=(255, 255, 255, 255), width=3)
    draw.line([ix + 6, iy - 6, ix - 6, iy + 6], fill=(255, 255, 255, 255), width=3)
    draw.text((tx0 + 34, ty0 + 7), top_lbl, font=f_lbl, fill=(255, 255, 255, 255))

    # Bottom-half emerald pill (top-left of bottom frame, y=658..696)
    bot_lbl = str(spec.get("split_bottom_label") or "LƯỚI BẠC: SẠCH BONG 0 XƯỚC")
    bb = draw.textbbox((0, 0), bot_lbl, font=f_lbl)
    bw = (bb[2] - bb[0]) + 48
    bx0, by0 = 22, mid_y + 18
    draw_rounded_box(draw, [bx0, by0, bx0 + bw, by0 + 38], radius=12, fill=(5, 150, 105, 235), outline=(255, 255, 255, 190), width=2)
    # Pure vector white checkmark icon
    kx, ky = bx0 + 18, by0 + 19
    draw.line([kx - 6, ky, kx - 1, ky + 5, kx + 7, ky - 5], fill=(255, 255, 255, 255), width=3)
    draw.text((bx0 + 34, by0 + 7), bot_lbl, font=f_lbl, fill=(255, 255, 255, 255))

    img.save(out_png)


def encode_split_vs_hook_segment(
    top_mp4: Path,
    bot_mp4: Path,
    target_dur: float,
    out_mp4: Path,
    seed: int = 0,
    fallback_clips: list[dict] | None = None,
    used_names: set[str] | None = None,
) -> None:
    """Compose a dynamic 720x1280@30fps top-vs-bottom split-screen contrast hook (ZERO repeat loops!)."""
    work = out_mp4.parent
    top_full = work / f"{out_mp4.stem}_top_full.mp4"
    bot_full = work / f"{out_mp4.stem}_bot_full.mp4"
    encode_video_clip_segment(
        top_mp4, target_dur, top_full, is_hook=False, zoom_strength=1.0, seed=seed + 3,
        fallback_clips=fallback_clips, used_names=used_names,
    )
    encode_video_clip_segment(
        bot_mp4, target_dur, bot_full, is_hook=True, zoom_strength=1.08, seed=seed + 17,
        fallback_clips=fallback_clips, used_names=used_names,
    )
    half_h = H // 2  # 640
    fc = (
        f"[0:v]scale={W}:{half_h}:force_original_aspect_ratio=increase,crop={W}:{half_h},"
        f"eq=contrast=1.06:saturation=1.10,setsar=1,fps={FPS},setpts=PTS-STARTPTS[vtop];"
        f"[1:v]scale={W}:{half_h}:force_original_aspect_ratio=increase,crop={W}:{half_h},"
        f"eq=contrast=1.08:saturation=1.14:brightness=0.02,setsar=1,fps={FPS},setpts=PTS-STARTPTS[vbot];"
        f"[vtop][vbot]vstack=inputs=2,fps={FPS},format=yuv420p[vout]"
    )
    cmd_nv = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(top_full), "-i", str(bot_full),
        "-filter_complex", fc, "-map", "[vout]",
        "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20", "-r", str(FPS),
        "-video_track_timescale", "30000", "-t", f"{target_dur:.3f}", "-an", str(out_mp4),
    ]
    r = subprocess.run(cmd_nv, capture_output=True)
    if r.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size < 10000:
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
             "-i", str(top_full), "-i", str(bot_full),
             "-filter_complex", fc, "-map", "[vout]",
             "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-r", str(FPS),
             "-video_track_timescale", "30000", "-t", f"{target_dur:.3f}", "-an", str(out_mp4)],
            check=True,
        )


def render_hook_banner_png(spec: dict, out_png: Path, y_top: int = 104, slim: bool = False, ugc_native: bool = True) -> None:
    """Render 0-2.4s Vietnamese top-safe-zone hook overlay.
    V2.2 Native-UGC Mode (`ugc_native=True`): replaces heavy corporate opaque boxes with authentic
    TikTok App creator-style snug top tag pill + crisp outlined native yellow/white headline text,
    preserving maximum kitchen/product visibility while keeping high 0-2s scroll-stop punch!
    """
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    if ugc_native:
        # 1) Snug native TikTok creator badge pill (compact, never full-width corporate header!)
        tag_txt = spec.get("tag_text", "TEST THỰC TẾ")
        f_tag = load_vn_font(19 if slim else 21, bold=True)
        tb = draw.textbbox((0, 0), tag_txt, font=f_tag)
        tw = (tb[2] - tb[0]) + 32
        th = 30 if slim else 34
        tx0 = (W - tw) // 2
        ty0 = y_top
        tag_rgb = spec.get("tag_color", (220, 38, 38))
        draw_rounded_box(draw, [tx0 + 2, ty0 + 3, tx0 + tw + 2, ty0 + th + 3], radius=16, fill=(0, 0, 0, 120))
        draw_rounded_box(draw, [tx0, ty0, tx0 + tw, ty0 + th], radius=16, fill=tag_rgb + (242,))
        draw.text((tx0 + 16, ty0 + (th - (tb[3] - tb[1])) // 2 - 2), tag_txt, font=f_tag, fill=(255, 255, 255, 255))

        # 2) Line 1: TikTok native snug highlight pill OR bold outlined yellow headline
        l1 = spec["hook_line1"]
        f1 = fit_font_to_width(draw, l1, W - 76, 36 if slim else 40, 24, bold=True)
        b1 = draw.textbbox((0, 0), l1, font=f1)
        w1, h1 = b1[2] - b1[0], b1[3] - b1[1]
        x1 = (W - w1) // 2
        y1 = ty0 + th + 12
        # Soft TikTok-style snug rounded label behind Line 1 (hugging text tightly, semi-translucent!)
        pad_x, pad_y = 18, 7
        draw_rounded_box(
            draw,
            [max(22, x1 - pad_x), y1 - pad_y, min(W - 22, x1 + w1 + pad_x), y1 + h1 + pad_y + 4],
            radius=14,
            fill=(15, 18, 28, 178),
        )
        draw.text((x1, y1), l1, font=f1, fill=(254, 240, 138, 255), stroke_width=3, stroke_fill=(10, 12, 20, 245))

        # 3) Line 2: Pure native TikTok outlined white text (ZERO opaque rectangle box!)
        l2 = spec["hook_line2"]
        f2 = fit_font_to_width(draw, l2, W - 84, 23 if slim else 26, 18, bold=True)
        b2 = draw.textbbox((0, 0), l2, font=f2)
        w2 = b2[2] - b2[0]
        x2 = (W - w2) // 2
        y2 = y1 + h1 + 18
        draw.text((x2 + 2, y2 + 3), l2, font=f2, fill=(0, 0, 0, 175))
        draw.text((x2, y2), l2, font=f2, fill=(255, 255, 255, 255), stroke_width=4, stroke_fill=(12, 16, 26, 245))
        img.save(out_png)
        return

    style = spec.get("hook_style", "alert_red")
    palettes = {
        "alert_red":     {"bg": (20, 12, 18, 226), "border": (248, 113, 113, 255), "l1": (254, 240, 138, 255), "l2": (255, 255, 255, 255)},
        "gold_fire":     {"bg": (24, 16, 8, 224),  "border": (251, 191, 36, 255),  "l1": (253, 224, 71, 255),  "l2": (255, 255, 255, 255)},
        "emerald_proof": {"bg": (8, 28, 24, 224),  "border": (52, 211, 153, 255),  "l1": (110, 231, 183, 255), "l2": (255, 255, 255, 255)},
        "vs_split":      {"bg": (15, 23, 42, 230), "border": (96, 165, 250, 255),  "l1": (250, 204, 21, 255),  "l2": (226, 232, 240, 255)},
        "aqua_clean":    {"bg": (8, 26, 38, 224),  "border": (56, 189, 248, 255),  "l1": (125, 211, 252, 255), "l2": (255, 255, 255, 255)},
        "price_bomb":    {"bg": (34, 10, 20, 232), "border": (251, 113, 133, 255), "l1": (253, 224, 71, 255),  "l2": (255, 255, 255, 255)},
    }
    pal = palettes.get(style, palettes["alert_red"])

    card_x0, card_x1 = 36, W - 36
    card_h = 114 if slim else 130
    card_y0 = y_top
    card_y1 = card_y0 + card_h

    # Subtle drop shadow
    draw_rounded_box(draw, [card_x0 + 4, card_y0 + 6, card_x1 + 4, card_y1 + 6], radius=22, fill=(0, 0, 0, 110))
    # Main card
    draw_rounded_box(draw, [card_x0, card_y0, card_x1, card_y1], radius=22, fill=pal["bg"], outline=pal["border"], width=3)

    # Top centered pill badge (pure vector, zero emoji!)
    tag_txt = spec.get("tag_text", "TEST THỰC TẾ")
    f_tag = load_vn_font(19 if slim else 21, bold=True)
    tb = draw.textbbox((0, 0), tag_txt, font=f_tag)
    tw = (tb[2] - tb[0]) + 34
    th = 30 if slim else 34
    tx0 = (W - tw) // 2
    ty0 = card_y0 - th // 2
    draw_rounded_box(draw, [tx0, ty0, tx0 + tw, ty0 + th], radius=16, fill=spec.get("tag_color", (220, 38, 38)) + (255,))
    draw.text((tx0 + 17, ty0 + (th - (tb[3] - tb[1])) // 2 - 2), tag_txt, font=f_tag, fill=(255, 255, 255, 255))

    # Hook Line 1 (big bold)
    l1 = spec["hook_line1"]
    f1 = fit_font_to_width(draw, l1, (card_x1 - card_x0) - 36, 34 if slim else 38, 22, bold=True)
    b1 = draw.textbbox((0, 0), l1, font=f1)
    w1 = b1[2] - b1[0]
    y1 = card_y0 + (22 if slim else 26)
    draw.text(((W - w1) // 2 + 2, y1 + 2), l1, font=f1, fill=(0, 0, 0, 200))
    draw.text(((W - w1) // 2, y1), l1, font=f1, fill=pal["l1"])

    # Hook Line 2 (crisp sub-punch)
    l2 = spec["hook_line2"]
    f2 = fit_font_to_width(draw, l2, (card_x1 - card_x0) - 40, 22 if slim else 25, 17, bold=True)
    b2 = draw.textbbox((0, 0), l2, font=f2)
    w2 = b2[2] - b2[0]
    y2 = y1 + (b1[3] - b1[1]) + (10 if slim else 13)
    draw.text(((W - w2) // 2, y2), l2, font=f2, fill=pal["l2"])

    img.save(out_png)


def render_final_promo_card_png(identity_png: Path, out_png: Path, promo_spec: dict | None = None) -> None:
    """Render native TikTok Shop VN bottom-left promo card for FINAL 3.2 SECONDS ONLY (legacy V2 fallback)."""
    ps = promo_spec or {
        "badge": "DEAL HOT · FREESHIP",
        "title": "Khăn Lưới Bạc Không Dính Dầu",
        "price_line1": "20 MIẾNG: 34.000đ (BÁN CHẠY)",
        "price_line2": "10 MIẾNG: 25K  |  50 MIẾNG: 65K",
        "cta": "BẤM GIỎ HÀNG CHỐT 20 MIẾNG >>",
    }
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Bottom-left card strictly avoiding right TikTok buttons (x: 24..535, y: 845..1068)
    x0, y0, x1, y1 = 24, 848, 540, 1068
    draw_rounded_box(draw, [x0 + 4, y0 + 6, x1 + 4, y1 + 6], radius=24, fill=(0, 0, 0, 125))
    draw_rounded_box(draw, [x0, y0, x1, y1], radius=24, fill=(255, 255, 255, 245), outline=(254, 44, 85, 255), width=3)

    # Left product thumbnail (148x148)
    thumb_sz = 150
    tx, ty = x0 + 16, y0 + (y1 - y0 - thumb_sz) // 2
    if identity_png.exists():
        prod = Image.open(identity_png).convert("RGBA")
        # Center square crop
        pw, ph = prod.size
        s = min(pw, ph)
        prod = prod.crop(((pw - s) // 2, (ph - s) // 2, (pw + s) // 2, (ph + s) // 2))
        prod = prod.resize((thumb_sz, thumb_sz), Image.Resampling.LANCZOS)
        # Rounded mask
        mask = Image.new("L", (thumb_sz, thumb_sz), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, thumb_sz, thumb_sz], radius=16, fill=255)
        img.paste(prod, (tx, ty), mask)

    # Right text stack
    rx = tx + thumb_sz + 16
    rw = x1 - rx - 14

    f_b = load_vn_font(16, bold=True)
    badge = ps.get("badge", "DEAL HOT · FREESHIP")
    bb = draw.textbbox((0, 0), badge, font=f_b)
    draw_rounded_box(draw, [rx, y0 + 18, rx + (bb[2] - bb[0]) + 18, y0 + 44], radius=10, fill=(254, 44, 85, 255))
    draw.text((rx + 9, y0 + 22), badge, font=f_b, fill=(255, 255, 255, 255))

    title = ps.get("title", "Khăn Lưới Bạc Không Dính Dầu")
    f_t = fit_font_to_width(draw, title, rw, 22, 16, bold=True)
    draw.text((rx, y0 + 54), title, font=f_t, fill=(15, 23, 42, 255))

    p1 = ps.get("price_line1", "10 MIẾNG: 19.000đ")
    p2 = ps.get("price_line2", "20 MIẾNG: 34K  |  50 MIẾNG: 65K")
    f_p1 = fit_font_to_width(draw, p1, rw, 27, 20, bold=True)
    f_p2 = fit_font_to_width(draw, p2, rw, 19, 14, bold=True)
    draw.text((rx, y0 + 88), p1, font=f_p1, fill=(225, 29, 72, 255))
    draw.text((rx, y0 + 124), p2, font=f_p2, fill=(51, 65, 85, 255))

    btn_y0, btn_y1 = y0 + 158, y0 + 202
    draw_rounded_box(draw, [rx, btn_y0, x1 - 16, btn_y1], radius=14, fill=(249, 115, 22, 255))
    cta = ps.get("cta", "BẤM GIỎ HÀNG MUA NGAY >>")
    f_c = fit_font_to_width(draw, cta, (x1 - 16 - rx) - 18, 20, 15, bold=True)
    cb = draw.textbbox((0, 0), cta, font=f_c)
    draw.text((rx + ((x1 - 16 - rx) - (cb[2] - cb[0])) // 2, btn_y0 + (44 - (cb[3] - cb[1])) // 2 - 2), cta, font=f_c, fill=(255, 255, 255, 255))

    img.save(out_png)


def render_top_right_native_shop_card_png(identity_png: Path, out_png: Path, promo_spec: dict | None = None) -> None:
    """V3.0 Proven 75-Order Winner (G5) Top-Right Native TikTok Shop Product Card Sticker.
    Compact translucent rounded card strictly in upper-right safe zone (x: 504..704, y: 112..346, ~27% width)
    — NEVER blocks center subject, faces, hands, or bottom 1/3!
    """
    ps = promo_spec or {
        "badge": "FREESHIP",
        "title": "Khăn Lưới Bạc 1 Lớp",
        "price_line1": "20 MIẾNG · 34K",
        "price_line2": "10M: 19K | 50M: 65K",
    }
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    x0, y0, x1, y1 = 504, 112, 704, 348
    card_w = x1 - x0
    draw_rounded_box(draw, [x0 + 3, y0 + 5, x1 + 3, y1 + 5], radius=18, fill=(0, 0, 0, 95))
    draw_rounded_box(draw, [x0, y0, x1, y1], radius=18, fill=(255, 255, 255, 236), outline=(254, 44, 85, 210), width=2)

    # Compact crisp product thumbnail on top (176x118)
    tx0, ty0, tw, th = x0 + 12, y0 + 10, card_w - 24, 116
    if identity_png.exists():
        prod = Image.open(identity_png).convert("RGBA")
        prod = ImageOps.fit(prod, (tw, th), method=Image.Resampling.LANCZOS)
        mask = Image.new("L", (tw, th), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, tw, th], radius=12, fill=255)
        img.paste(prod, (tx0, ty0), mask)

    # Tiny native TikTok Shop red pill overlaid on top-left of thumbnail
    f_b = load_vn_font(13, bold=True)
    btxt = "TikTok Shop · FREESHIP"
    bb = draw.textbbox((0, 0), btxt, font=f_b)
    draw_rounded_box(draw, [tx0 + 4, ty0 + 4, tx0 + 4 + (bb[2] - bb[0]) + 12, ty0 + 24], radius=7, fill=(254, 44, 85, 240))
    draw.text((tx0 + 10, ty0 + 6), btxt, font=f_b, fill=(255, 255, 255, 255))

    # Crisp live price stack (strictly matching real shop prices!)
    p1_raw = str(ps.get("price_line1") or "20 MIẾNG: 34K")
    p1 = p1_raw.replace("(BÁN CHẠY)", "").replace(".000đ", "K").strip()
    p2_raw = str(ps.get("price_line2") or "10M: 19K | 50M: 65K")
    p2 = p2_raw.replace("MIẾNG:", "M:").replace("  |  ", " | ").strip()
    title = str(ps.get("title") or "Khăn Lưới Bạc 1 Lớp")[:24]

    f_t = fit_font_to_width(draw, title, card_w - 20, 16, 12, bold=True)
    f_p1 = fit_font_to_width(draw, p1, card_w - 20, 21, 15, bold=True)
    f_p2 = fit_font_to_width(draw, p2, card_w - 20, 14, 11, bold=True)
    draw.text((x0 + 12, ty0 + th + 8), title, font=f_t, fill=(15, 23, 42, 255))
    draw.text((x0 + 12, ty0 + th + 30), p1, font=f_p1, fill=(225, 29, 72, 255))
    draw.text((x0 + 12, ty0 + th + 57), p2, font=f_p2, fill=(51, 65, 85, 255))

    # Compact orange mini CTA pill
    draw_rounded_box(draw, [x0 + 12, y1 - 32, x1 - 12, y1 - 8], radius=9, fill=(249, 115, 22, 255))
    cta_txt = "<< GIỎ HÀNG GÓC TRÁI"
    f_c = fit_font_to_width(draw, cta_txt, card_w - 32, 13, 10, bold=True)
    cb = draw.textbbox((0, 0), cta_txt, font=f_c)
    draw.text((x0 + (card_w - (cb[2] - cb[0])) // 2, y1 - 28), cta_txt, font=f_c, fill=(255, 255, 255, 255))
    img.save(out_png)


def render_comment_bubble_png(comment_vi: str, out_png: Path, user_handle: str = "@thao_linh96") -> None:
    """E1 Cross-Category Winning Engine (55.2% of 1,092 viral winners):
    Authentic Native TikTok Comment Reply Bubble in top-left safe zone (`0.10s-3.40s`, zero action occlusion!).
    """
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    bx0, by0 = 26, 178
    bw = 420
    f_hdr = load_vn_font(17, bold=False)
    f_txt = load_vn_font(23, bold=True)
    # Wrap Vietnamese comment cleanly into 2-3 lines inside bubble
    words = (comment_vi or "").strip().split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if draw.textlength(cand, font=f_txt) <= (bw - 38) or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    lines = lines[:3]
    bh = 48 + len(lines) * 30 + 18
    # Soft subtle shadow + crisp TikTok white pill bubble
    draw_rounded_box(draw, [bx0 + 3, by0 + 4, bx0 + bw + 3, by0 + bh + 4], radius=16, fill=(15, 23, 42, 70))
    draw_rounded_box(draw, [bx0, by0, bx0 + bw, by0 + bh], radius=16, fill=(255, 255, 255, 242), outline=(226, 232, 240, 255), width=2)
    # Small pink/coral avatar dot + native header line
    draw.ellipse([bx0 + 14, by0 + 13, bx0 + 38, by0 + 37], fill=(244, 63, 94, 255))
    draw.text((bx0 + 21, by0 + 15), "T", font=load_vn_font(16, bold=True), fill=(255, 255, 255, 255))
    draw.text((bx0 + 46, by0 + 16), f"Trả lời bình luận của {user_handle}", font=f_hdr, fill=(100, 116, 139, 255))
    y_t = by0 + 46
    for ln in lines:
        draw.text((bx0 + 18, y_t), ln, font=f_txt, fill=(15, 23, 42, 255))
        y_t += 30
    img.save(out_png)


def run_pre_render_audit_csv(
    spec: dict,
    clips: list[dict],
    beat_durs: list[float],
    promo_spec: dict | None,
    csv_path: Path,
    v3_native_long: bool,
) -> tuple[bool, list[str]]:
    """光羽 #18 Mechanical Pre-Render Audit Gate (writes pre_render_audit.csv BEFORE FFmpeg!)."""
    total_dur = round(sum(beat_durs), 2)
    avg_shot = round(total_dur / max(1, len(clips)), 2)
    min_clip_dur = round(min((float(c.get("dur") or 0.0) for c in clips), default=0.0), 2)
    all_text = " ".join([
        str(spec.get("hook_line1") or ""),
        str(spec.get("hook_line2") or ""),
        " ".join(t for _, t in spec.get("beats", [])),
        json.dumps(promo_spec or {}, ensure_ascii=False),
    ]).lower()

    fails: list[str] = []
    is_beauty_spec = str(spec.get("id", "")).startswith(("R0", "S0")) or any(
        k in all_text for k in ("lông mày", "dao tỉa", "bọt biển", "rửa mặt")
    )
    if v3_native_long:
        min_dur = 16.0 if is_beauty_spec else 18.5
        min_avg = 3.0 if is_beauty_spec else 3.5
        if not (min_dur <= total_dur <= 43.0):
            fails.append(f"total_dur={total_dur}s not in [{min_dur},43]")
        if avg_shot < min_avg:
            fails.append(f"avg_shot={avg_shot}s < {min_avg}s")
        if min_clip_dur < 2.5:
            fails.append(f"short_clip={min_clip_dur}s < 2.5s")
        if spec.get("split_vs"):
            fails.append("split_vs_forbidden_in_v3")
    # Stale price check (L0 veto scoped strictly to dishcloth H5 13K/5-pack; 19K is LIVE 10-pack price!)
    is_dishcloth_spec = "khăn lưới" in all_text or "búi sắt" in all_text or str(spec.get("id", "")).startswith("H0")
    if is_dishcloth_spec and any(bad in all_text for bad in ("13.000", "13k", "5 miếng", "năm miếng", "2 lớp")):
        fails.append("stale_price_13k_or_2lop_detected")
    # Text-vs-visual contradiction check on Slot 1
    hook_nm = str(clips[0].get("name", "") if clips else "").lower()
    hook_txt = str(spec["beats"][0][1] if spec.get("beats") else "").lower()
    mentions_dirty = any(k in hook_txt for k in ("lưới đỏ", "búi sắt", "mút cũ", "cháy đen", "bếp ga"))
    if v3_native_long and mentions_dirty and ("stack20" in hook_nm or "tap_rinse" in hook_nm):
        fails.append(f"text_visual_contradiction({hook_nm})")

    row = {
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "slot_id": spec["id"],
        "audience": spec.get("audience_segment", ""),
        "mode": "v3_native_long" if v3_native_long else "legacy_v2",
        "total_dur_s": total_dur,
        "avg_shot_s": avg_shot,
        "min_clip_dur_s": min_clip_dur,
        "split_vs": bool(spec.get("split_vs")),
        "clip_names": " | ".join(c["name"] for c in clips),
        "gate_verdict": "PASS" if not fails else "FAIL",
        "fail_reasons": "; ".join(fails),
    }
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    write_hdr = not csv_path.exists()
    with open(csv_path, "a", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(row.keys()))
        if write_hdr:
            w.writeheader()
        w.writerow(row)
    return (len(fails) == 0), fails


def render_caption_pill_png(text: str, out_png: Path, y_center: int = 975, ugc_native: bool = True) -> None:
    """Render clean 1-2 line lower-third Vietnamese subtitles.
    V2.2 Native-UGC Mode (`ugc_native=True`): pure TikTok App native crisp outlined white text
    (zero heavy black hard-ad rectangle bar covering the footage!).
    """
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Word wrap into max 3 crisp centered lines (~32 chars/line, ZERO edge clipping!)
    words = text.strip().split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if len(cand) <= 34 or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > 3:
        n = len(words)
        c1, c2 = n // 3, (2 * n) // 3
        lines = [" ".join(words[:c1]), " ".join(words[c1:c2]), " ".join(words[c2:])]

    max_w = W - 96
    base_sz = 29 if ugc_native else 26
    f = load_vn_font(base_sz, bold=True)
    for ln in lines:
        f_try = fit_font_to_width(draw, ln, max_w, base_sz, 17, bold=True)
        if f_try.size < f.size:
            f = f_try

    lh = f.size + 12
    total_h = lh * len(lines) + (8 if ugc_native else 22)
    by0 = y_center - total_h // 2

    if ugc_native:
        for idx, ln in enumerate(lines):
            bb = draw.textbbox((0, 0), ln, font=f)
            lw = bb[2] - bb[0]
            lx = (W - lw) // 2
            ly = by0 + 4 + idx * lh
            # Subtle soft drop shadow + crisp TikTok-style dark outline (100% readable on any background, zero hard-ad box!)
            draw.text((lx + 2, ly + 3), ln, font=f, fill=(0, 0, 0, 170))
            draw.text((lx, ly), ln, font=f, fill=(255, 255, 255, 255), stroke_width=4, stroke_fill=(12, 16, 26, 245))
        img.save(out_png)
        return

    max_lw = max((draw.textbbox((0, 0), ln, font=f)[2] - draw.textbbox((0, 0), ln, font=f)[0]) for ln in lines)
    box_w = min(W - 64, max_lw + 44)
    bx0 = (W - box_w) // 2
    draw_rounded_box(draw, [bx0, by0, bx0 + box_w, by0 + total_h], radius=16, fill=(10, 15, 28, 195), outline=(255, 255, 255, 70), width=1)

    for idx, ln in enumerate(lines):
        bb = draw.textbbox((0, 0), ln, font=f)
        lw = bb[2] - bb[0]
        ly = by0 + 11 + idx * lh
        draw.text(((W - lw) // 2 + 1, ly + 1), ln, font=f, fill=(0, 0, 0, 210))
        draw.text(((W - lw) // 2, ly), ln, font=f, fill=(255, 255, 255, 255))

    img.save(out_png)


async def _synth_tts(text: str, voice: str, rate: str, pitch: str, out_mp3: Path):
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
    await comm.save(str(out_mp3))


def synth_beat_voice(text: str, voice: str, rate: str, pitch: str, out_wav: Path) -> float:
    tmp_mp3 = out_wav.with_suffix(".mp3")
    last_err = None
    for attempt in range(6):
        try:
            tmp_mp3.unlink(missing_ok=True)
            asyncio.run(_synth_tts(text, voice, rate, pitch, tmp_mp3))
            if tmp_mp3.exists() and tmp_mp3.stat().st_size > 1500:
                break
        except Exception as exc:
            last_err = exc
        time.sleep(1.2 * (attempt + 1))
    if not tmp_mp3.exists() or tmp_mp3.stat().st_size <= 1500:
        raise RuntimeError(f"Edge-TTS failed after 6 retries for voice={voice}: {last_err}")
    # Trim leading & trailing silence aggressively so voice hits at 0.04s!
    subprocess.run(
        [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(tmp_mp3),
         "-af", "silenceremove=start_periods=1:start_silence=0.02:start_threshold=-40dB,areverse,silenceremove=start_periods=1:start_silence=0.04:start_threshold=-42dB,areverse,highpass=f=85,equalizer=f=3200:t=q:w=1.2:g=2.0",
         "-ar", "44100", "-ac", "1", str(out_wav)],
        check=True,
    )
    tmp_mp3.unlink(missing_ok=True)
    return max(1.8, probe_duration(out_wav))


def generate_sfx_bgm_wav(total_dur: float, beat_starts: list[float], out_wav: Path, seed: int = 0) -> None:
    """Generate clean procedural upbeat Vietnamese TikTok BGM + crisp 0.02s hook pop SFX + cut whooshes."""
    sr = 44100
    n = int((total_dur + 0.3) * sr)
    t = np.arange(n, dtype=np.float32) / sr

    # Upbeat 122 BPM warm marimba/pluck chord progression (different chord rotation per seed)
    chords_pool = [
        [(261.63, 329.63, 392.00), (220.00, 261.63, 329.63), (174.61, 220.00, 261.63), (196.00, 246.94, 293.66)],
        [(293.66, 369.99, 440.00), (246.94, 293.66, 369.99), (196.00, 246.94, 293.66), (220.00, 277.18, 329.63)],
        [(246.94, 311.13, 369.99), (220.00, 277.18, 329.63), (196.00, 246.94, 293.66), (164.81, 207.65, 246.94)],
    ]
    prog = chords_pool[seed % len(chords_pool)]
    bpm = 120 + (seed % 5) * 2
    step_dur = 60.0 / bpm / 2.0  # 8th note
    sig = np.zeros(n, dtype=np.float32)
    num_steps = int(total_dur / step_dur) + 1
    for i in range(num_steps):
        s0 = int(i * step_dur * sr)
        s1 = min(n, int((i + 1) * step_dur * sr))
        if s1 <= s0:
            break
        lt = np.arange(s1 - s0, dtype=np.float32) / sr
        chord = prog[(i // 4) % len(prog)]
        env = np.exp(-lt * 9.0) * (1.0 - np.exp(-lt * 180.0))
        note = chord[i % len(chord)]
        sig[s0:s1] += 0.055 * env * (np.sin(2 * math.pi * note * lt) + 0.35 * np.sin(2 * math.pi * note * 2 * lt))
        if i % 2 == 0:
            # Soft kick pulse
            k_env = np.exp(-lt * 22.0)
            k_freq = 110.0 * np.exp(-lt * 18.0) + 48.0
            sig[s0:s1] += 0.07 * k_env * np.sin(2 * math.pi * k_freq * lt)

    # 0.02s Opening Hook Pop + Rising Sparkle SFX (scroll-stopper audio trigger!)
    p0 = int(0.02 * sr)
    p_len = min(n - p0, int(0.24 * sr))
    if p_len > 0:
        pt = np.arange(p_len, dtype=np.float32) / sr
        pop_f = 320.0 + 780.0 * (pt / 0.24)
        pop_env = np.exp(-pt * 14.0) * (1.0 - np.exp(-pt * 240.0))
        sig[p0:p0 + p_len] += 0.34 * pop_env * np.sin(2 * math.pi * pop_f * pt)

    # Subtle cut micro-whoosh on beat transitions
    rng_np = np.random.default_rng(seed + 1337)
    for bt in beat_starts[1:]:
        w0 = max(0, int((bt - 0.08) * sr))
        w_len = min(n - w0, int(0.16 * sr))
        if w_len > 0:
            wt = np.arange(w_len, dtype=np.float32) / sr
            w_env = np.sin(math.pi * wt / 0.16) ** 2
            noise = rng_np.uniform(-1.0, 1.0, w_len).astype(np.float32)
            # Simple low-pass smoothing
            noise = np.convolve(noise, np.ones(12, dtype=np.float32) / 12.0, mode="same")
            sig[w0:w0 + w_len] += 0.14 * w_env * noise

    sig = np.clip(sig, -0.95, 0.95)
    pcm = (sig * 32767.0).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


# ---------------------------------------------------------------------------
# Video Assembly (RTX 4080 NVENC + Zero-Occlusion Overlays)
# ---------------------------------------------------------------------------
def _clip_source_group(name: str) -> str:
    """Extract creator/source prefix from a shot_bank clip name for UGC scene-coherence grouping."""
    parts = Path(name).stem.split("_")
    if len(parts) >= 2 and parts[0] == "tt":
        return f"tt_{parts[1].lower()}"
    return parts[0].lower() if parts else ""


def load_clip_usage(sku_dir: Path) -> dict[str, int]:
    p = sku_dir / "clip_usage_ledger.json"
    if not p.exists():
        return {}
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return {str(k): int(v) for k, v in (d.get("counts") or d).items()} if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_clip_usage(sku_dir: Path, counts: dict[str, int]) -> None:
    p = sku_dir / "clip_usage_ledger.json"
    try:
        p.write_text(
            json.dumps({"updated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "counts": counts}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:
        pass


def select_clips_for_variant(
    spec: dict,
    bank: dict[str, list[dict]],
    blacklisted_names: set[str],
    used_hook_dhashes: list[int],
    round_idx: int,
    rng: random.Random,
    locked_body_clips: list[dict] | None = None,
    clip_usage: dict[str, int] | None = None,
    v3_native_long: bool = False,
    sku_name: str = "",
    global_ledger: dict | None = None,
) -> list[dict]:
    """Select 5 crisp, non-blacklisted, high-motion, scene-coherent clips enforcing:
    1. Global Cross-Lane SHA-256 Clip Usage Ledger (S1<=2/7d, S2&S3<=3/3d, S4<=4/2d, S5<=3/3d, total<=4)
    2. Hard ban on static 1-file packshots (`packshot_vn.mp4`) + Result-First S1 borrowing from S2/S3
    3. Whole-video combo uniqueness (<=1 shared clip with ANY historical Lane A/B video, 0 repeated pairs)
    4. Physical anti-dedup micro-variation spec attached to every clip!
    """
    ledger_data = global_ledger if global_ledger is not None else clip_ledger.load_ledger()
    usage = clip_usage if clip_usage is not None else {}
    target_sku = sku_name or "unknown_sku"

    def _is_ai_generated(clip_obj: dict) -> bool:
        nm = str(clip_obj.get("name") or "").lower()
        return bool(clip_obj.get("is_ai_hook")) or nm.startswith("ai_hook_") or "muse_" in nm

    combo_blacklisted_hashes: set[str] = set()
    last_combo_err = ""

    for attempt in range(8):
        chosen: list[dict] = []
        used_in_this_video: set[str] = set()
        used_hashes_in_this_video: set[str] = set()
        hook_group = ""
        hook_mean = 128.0
        failed_slot = ""

        for b_idx, (slot, _text) in enumerate(spec["beats"]):
            norm_slot = clip_ledger.normalize_slot("01_hook_pain" if b_idx == 0 else slot)
            if b_idx > 0 and locked_body_clips and (b_idx - 1) < len(locked_body_clips):
                lk = locked_body_clips[b_idx - 1]
                if lk and lk.get("name") not in blacklisted_names and lk.get("name") not in used_in_this_video and Path(lk["path"]).exists():
                    ok_lk, _, info_lk = clip_ledger.check_clip_eligibility(target_sku, lk["path"], norm_slot, ledger_data)
                    if ok_lk and info_lk["sha256"] not in used_hashes_in_this_video:
                        lk_copy = dict(lk)
                        lk_copy["sha256"] = info_lk["sha256"]
                        lk_copy["dedup_spec"] = clip_ledger.compute_physical_dedup_spec(
                            info_lk["sha256"], info_lk["total_uses"], norm_slot,
                            float(lk.get("dur") or 5.0), 5.5, borrowed_from_slot=str(lk.get("slot") or "")
                        )
                        chosen.append(lk_copy)
                        used_in_this_video.add(lk["name"])
                        used_hashes_in_this_video.add(info_lk["sha256"])
                        continue

            # Slot pool order (unlocks S2/S3 Result-First hooks for S1 & dynamic handheld endings for S5!)
            pool_slots = list(clip_ledger.ALLOWED_SOURCE_SLOTS.get(norm_slot, (norm_slot,)))
            if b_idx == 0:
                fb = spec.get("hook_slot_fallback")
                if fb and fb in pool_slots:
                    pool_slots.remove(fb)
                    pool_slots.insert(1, fb)
            elif slot == "05_cta_final":
                pool_slots = ["04_product_closeup", "03_proof_result", "02_action_demo", "05_ending_packshot"]

            def _gather_eligible(relax_motion: bool = False, relax_dur: bool = False) -> list[tuple[dict, dict]]:
                out_cands: list[tuple[dict, dict]] = []
                seen_h: set[str] = set()
                for ps in pool_slots:
                    for c in bank.get(ps, []):
                        if c["name"] in blacklisted_names or c["name"] in used_in_this_video:
                            continue
                        if clip_ledger.is_banned_static_clip(c["path"]):
                            continue
                        if v3_native_long and _is_ai_generated(c):
                            continue
                        if b_idx == 0 and not relax_motion and c["motion"] < 6.5:
                            continue
                        if v3_native_long and not relax_dur and float(c.get("dur") or 0.0) < 3.35:
                            continue
                        ok_el, _, info_el = clip_ledger.check_clip_eligibility(target_sku, c["path"], norm_slot, ledger_data)
                        if not ok_el:
                            continue
                        ch = info_el["sha256"]
                        if ch in used_hashes_in_this_video or ch in seen_h or ch in combo_blacklisted_hashes:
                            continue
                        seen_h.add(ch)
                        out_cands.append((c, info_el))
                return out_cands

            cands = _gather_eligible(relax_motion=False, relax_dur=False)
            if not cands:
                cands = _gather_eligible(relax_motion=True, relax_dur=False)
            if not cands:
                cands = _gather_eligible(relax_motion=True, relax_dur=True)
            if not cands:
                failed_slot = norm_slot
                break

            if b_idx == 0:
                all_script_lo0 = " ".join(t for _, t in (spec.get("beats") or [])).lower()
                req_hook_ev: list[str] = []
                if any(k in all_script_lo0 for k in ("chảo cháy", "dầu ớt", "chảo chống dính")):
                    req_hook_ev.extend(["burnt", "nonstick", "chili", "221916", "222522", "dp01", "dp05"])
                if any(k in all_script_lo0 for k in ("miếng lưới đỏ", "lưới đỏ")):
                    req_hook_ev.extend(["red_net", "dp13", "redmesh", "080509"])
                unique_cands = [
                    pair for pair in cands
                    if all(dhash_similarity(pair[0]["dhash"], h) < 0.78 for h in used_hook_dhashes)
                ]
                if unique_cands:
                    cands = unique_cands
                # Strictly prioritize virgin clips (total_uses == 0) first!
                virgin_cands = [pair for pair in cands if int(pair[1]["total_uses"]) == 0]
                if virgin_cands:
                    cands = virgin_cands
                kws = spec.get("prefer_hook_keywords") or []

                def _hook_score(pair):
                    c, info_el = pair
                    u_cnt = int(info_el["total_uses"])
                    s_cnt = int(info_el["slot_uses"])
                    icuts = int(c.get("internal_cuts") or 0)
                    smooth_adj = (24.0 if icuts == 0 else -55.0 * icuts) if v3_native_long else 0.0
                    native_s1_bonus = 8.0 if c.get("slot") == "01_hook_pain" else 0.0
                    kw_bonus = (14.0 if u_cnt == 0 else 4.0) if any(k.lower() in c["name"].lower() for k in kws) else 0.0
                    ev_bonus = 60.0 if (req_hook_ev and any(k in c["name"].lower() for k in req_hook_ev)) else 0.0
                    reuse_penalty = u_cnt * 45.0 + s_cnt * 35.0
                    return native_s1_bonus + kw_bonus + ev_bonus + smooth_adj - reuse_penalty + c["motion"] * (1.8 + 0.5 * round_idx) + c["std"] * 0.35 + rng.uniform(0, 8)

                cands.sort(key=_hook_score, reverse=True)
                pick, pick_info = cands[0]
                hook_group = _clip_source_group(pick["name"])
                hook_mean = float(pick.get("mean") or 128.0)
            else:
                all_script_lo = " ".join(t for _, t in (spec.get("beats") or [])).lower()
                req_evidence_kws: list[str] = []
                if b_idx in (0, 1):
                    if any(k in all_script_lo for k in ("chảo cháy", "dầu ớt", "chảo chống dính")):
                        req_evidence_kws.extend(["burnt", "nonstick", "chili", "221916", "222522", "dp01", "dp05"])
                    if any(k in all_script_lo for k in ("miếng lưới đỏ", "lưới đỏ")):
                        req_evidence_kws.extend(["red_net", "dp13", "redmesh", "080509"])
                virgin_cands = [pair for pair in cands if int(pair[1]["total_uses"]) == 0]
                if virgin_cands and len(virgin_cands) >= 2:
                    cands = virgin_cands

                def _body_score(pair):
                    c, info_el = pair
                    u_cnt = int(info_el["total_uses"])
                    s_cnt = int(info_el["slot_uses"])
                    icuts = int(c.get("internal_cuts") or 0)
                    smooth_adj = (24.0 if icuts == 0 else -55.0 * icuts) if v3_native_long else 0.0
                    same_src = (22.0 if v3_native_long else 10.0) if (hook_group and _clip_source_group(c["name"]) == hook_group) else 0.0
                    light_diff = abs(float(c.get("mean") or 128.0) - hook_mean)
                    light_bonus = max(0.0, 10.0 - light_diff * 0.16)
                    reuse_penalty = u_cnt * 45.0 + s_cnt * 30.0
                    dur_bonus = min(14.0, float(c.get("dur") or 0.0) * 2.2) if v3_native_long else 0.0
                    s2_kws = spec.get("prefer_slot2_keywords") or []
                    s2_bonus = 18.0 if (v3_native_long and b_idx == 1 and any(k.lower() in c["name"].lower() for k in s2_kws)) else 0.0
                    ev_bonus = 48.0 if (req_evidence_kws and any(k in c["name"].lower() for k in req_evidence_kws)) else 0.0
                    return same_src + light_bonus + dur_bonus + s2_bonus + ev_bonus + smooth_adj - reuse_penalty + float(c.get("motion") or 0.0) * 0.8 + rng.uniform(0, 6.0)

                cands.sort(key=_body_score, reverse=True)
                top_k = cands[: min(3 if req_evidence_kws else 6, len(cands))]
                pick, pick_info = rng.choice(top_k)

            pick_copy = dict(pick)
            pick_copy["sha256"] = pick_info["sha256"]
            pick_copy["ledger_total_uses"] = int(pick_info["total_uses"])
            pick_copy["dedup_spec"] = clip_ledger.compute_physical_dedup_spec(
                pick_info["sha256"],
                int(pick_info["total_uses"]),
                norm_slot,
                float(pick.get("dur") or 5.0),
                5.5 if v3_native_long else 4.2,
                borrowed_from_slot=str(pick.get("slot") or ""),
            )
            chosen.append(pick_copy)
            used_in_this_video.add(pick["name"])
            used_hashes_in_this_video.add(pick_info["sha256"])

        if failed_slot:
            raise RuntimeError(f"CLIP_AMMO_EXHAUSTED: no eligible non-retired/off-cooldown clip for {target_sku}:{failed_slot}")

        ok_combo, combo_reason = clip_ledger.check_video_combo_dedup(target_sku, [c["sha256"] for c in chosen], ledger_data)
        if ok_combo:
            return chosen
        last_combo_err = combo_reason
        # Rotate away from the highest-used clip in this colliding combo and retry!
        worst = max(chosen, key=lambda c: (int(c.get("ledger_total_uses") or 0), rng.random()))
        combo_blacklisted_hashes.add(worst["sha256"])

    raise RuntimeError(f"CLIP_AMMO_EXHAUSTED: combo dedup could not find <=1-overlap set ({last_combo_err})")


def _encode_single_piece(
    src_mp4: Path,
    ss: float,
    dur: float,
    out_mp4: Path,
    is_hook: bool = False,
    zoom_strength: float = 1.09,
    seed: int = 0,
    slow_ratio: float = 1.0,
    dedup_spec: dict | None = None,
) -> None:
    """Encode ONE strictly forward-moving video piece with physical anti-dedup variation (ZERO loop-backs!)."""
    ds = dedup_spec or {}
    hue_shift = float(ds.get("hue_deg", ((seed % 5) - 2) * 0.9))
    eq_sat = float(ds.get("saturation", 1.08 + (seed % 3) * 0.02))
    eq_con = float(ds.get("contrast", 1.04))
    eq_bri = float(ds.get("brightness", 0.01 if is_hook else 0.0))
    speed_f = float(ds.get("speed_factor", 1.0))
    eff_pts = round(slow_ratio / max(0.85, min(1.15, speed_f)), 4)
    pts_prefix = f"setpts={eff_pts:.4f}*(PTS-STARTPTS)," if abs(eff_pts - 1.0) > 0.008 else "setpts=PTS-STARTPTS,"
    cx = float(ds.get("crop_x_frac", 0.50))
    cy = float(ds.get("crop_y_frac", 0.50))

    if is_hook:
        base_z = max(float(ds.get("zoom_scale", 1.03)), zoom_strength)
        z_delta = max(0.05, base_z - 1.0)
        vf = (
            f"{pts_prefix}fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
            f"scale='trunc(iw*(1+{z_delta:.3f}*min(t/{max(0.5, dur):.2f},1))/2)*2':"
            f"'trunc(ih*(1+{z_delta:.3f}*min(t/{max(0.5, dur):.2f},1))/2)*2':eval=frame,"
            f"crop={W}:{H}:'(iw-{W})*{cx:.2f}':'(ih-{H})*{cy:.2f}',"
            f"eq=contrast={eq_con:.2f}:saturation={eq_sat:.3f}:brightness={eq_bri:.3f},hue=h={hue_shift:.2f},"
            f"unsharp=3:3:0.5:3:3:0.0,setsar=1,format=yuv420p"
        )
    else:
        z_sc = max(1.03, float(ds.get("zoom_scale", 1.03)))
        sw = int(round(W * z_sc / 2.0)) * 2
        sh = int(round(H * z_sc / 2.0)) * 2
        vf = (
            f"{pts_prefix}scale={sw}:{sh}:force_original_aspect_ratio=increase,"
            f"crop={W}:{H}:'(iw-{W})*{cx:.2f}':'(ih-{H})*{cy:.2f}',"
            f"fps={FPS},eq=contrast={eq_con:.2f}:saturation={eq_sat:.3f}:brightness={eq_bri:.3f},hue=h={hue_shift:.2f},"
            f"unsharp=3:3:0.4:3:3:0.0,setsar=1,format=yuv420p"
        )

    cmd_nv = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{ss:.2f}", "-i", str(src_mp4),
        "-t", f"{dur:.3f}", "-vf", vf,
        "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20", "-r", str(FPS), "-video_track_timescale", "30000", "-map_metadata", "-1", "-an", str(out_mp4),
    ]
    r = subprocess.run(cmd_nv, capture_output=True)
    if r.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size < 10000:
        cmd_cpu = [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{ss:.2f}", "-i", str(src_mp4),
            "-t", f"{dur:.3f}", "-vf", vf,
            "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-r", str(FPS), "-video_track_timescale", "30000", "-map_metadata", "-1", "-an", str(out_mp4),
        ]
        subprocess.run(cmd_cpu, check=True)


def encode_video_clip_segment(
    src_mp4: Path,
    target_dur: float,
    out_mp4: Path,
    is_hook: bool = False,
    zoom_strength: float = 1.09,
    seed: int = 0,
    fallback_clips: list[dict] | None = None,
    used_names: set[str] | None = None,
    prefer_single_shot: bool = False,
    dedup_spec: dict | None = None,
) -> None:
    """Trim/splice & grade a single 720x1280@30fps beat segment with ZERO 0-2s repeat looping
    and deterministic physical anti-dedup start-offset/zoom/speed variation on reuse!
    """
    src_dur = max(0.8, probe_duration(src_mp4))
    ds = dedup_spec or {}
    req_ss = float(ds.get("start_offset_s", 0.12 if src_dur > target_dur + 0.35 else (0.06 if src_dur > 1.5 else 0.0)))
    # Keep start offset strictly inside safe headroom so we never truncate below required duration
    max_safe_ss = max(0.0, src_dur - min(target_dur, max(3.3, src_dur * 0.72)) - 0.08)
    ss = round(min(req_ss, max_safe_ss), 2)
    avail = max(0.5, src_dur - ss - 0.05)

    if avail >= target_dur - 0.05:
        _encode_single_piece(src_mp4, ss, target_dur, out_mp4, is_hook=is_hook, zoom_strength=zoom_strength, seed=seed, dedup_spec=ds)
        return

    max_slow = 1.48 if prefer_single_shot else 1.18
    if prefer_single_shot and avail >= 3.2 and (target_dur / max(0.5, avail)) <= max_slow:
        _encode_single_piece(
            src_mp4, ss, target_dur, out_mp4,
            is_hook=is_hook, zoom_strength=zoom_strength, seed=seed,
            slow_ratio=round(target_dur / max(0.5, avail), 3),
            dedup_spec=ds,
        )
        return

    # Need continuation shot(s) -> NEVER loop clip #1 back to 0s!
    pieces: list[Path] = []
    work_dir = out_mp4.parent
    d1 = round(min(avail, target_dur - 0.35), 3) if target_dur > avail + 0.35 else round(avail, 3)
    rem = round(target_dur - d1, 3)

    if rem < 0.35 and (target_dur / max(0.5, avail)) <= 1.18:
        _encode_single_piece(
            src_mp4, ss, target_dur, out_mp4,
            is_hook=is_hook, zoom_strength=zoom_strength, seed=seed,
            slow_ratio=round(target_dur / max(0.5, avail), 3),
            dedup_spec=ds,
        )
        return

    p1 = work_dir / f"{out_mp4.stem}_a.mp4"
    _encode_single_piece(src_mp4, ss, d1, p1, is_hook=is_hook, zoom_strength=zoom_strength, seed=seed, dedup_spec=ds)
    pieces.append(p1)

    pool = list(fallback_clips or [])
    used = used_names if used_names is not None else set()
    piece_idx = 1
    while rem > 0.08:
        # Pick an unused continuation clip long enough to finish this beat cleanly
        cands = [c for c in pool if c.get("name") not in used and c.get("path") != src_mp4]
        long_cands = [c for c in cands if float(c.get("dur") or 0) >= rem + 0.25]
        pick = (long_cands[0] if long_cands else (max(cands, key=lambda c: float(c.get("dur") or 0)) if cands else None))
        if not pick:
            # Ultimate safety fallback: gentle slow on src_mp4 tail (still never jumps back to 0!)
            break
        used.add(pick["name"])
        cdur = max(0.8, float(pick.get("dur") or probe_duration(pick["path"])))
        css = 0.12 if cdur > rem + 0.35 else 0.04
        cavail = max(0.5, cdur - css - 0.05)
        take = round(min(rem, cavail), 3)
        if rem - take < 0.30 and (rem / max(0.5, cavail)) <= 1.20:
            pk = work_dir / f"{out_mp4.stem}_b{piece_idx}.mp4"
            _encode_single_piece(
                pick["path"], css, rem, pk,
                is_hook=False, zoom_strength=1.0, seed=seed + piece_idx * 11,
                slow_ratio=round(rem / max(0.5, cavail), 3),
            )
            pieces.append(pk)
            rem = 0.0
            break
        pk = work_dir / f"{out_mp4.stem}_b{piece_idx}.mp4"
        _encode_single_piece(pick["path"], css, take, pk, is_hook=False, zoom_strength=1.0, seed=seed + piece_idx * 11)
        pieces.append(pk)
        rem = round(rem - take, 3)
        piece_idx += 1

    if len(pieces) == 1:
        shutil.move(str(pieces[0]), str(out_mp4))
    else:
        # Filter-concat pieces (0.2s on RTX 4080) for 100% seamless zero-PTS-gap frame continuity!
        c_inputs = []
        c_labels = []
        for pi, pp in enumerate(pieces):
            c_inputs += ["-i", str(pp)]
            c_labels.append(f"[{pi}:v]scale={W}:{H},setsar=1,setpts=PTS-STARTPTS[p{pi}]")
        fc = ";".join(c_labels) + f";{''.join(f'[p{pi}]' for pi in range(len(pieces)))}concat=n={len(pieces)}:v=1:a=0,fps={FPS},format=yuv420p[vc]"
        rc = subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *c_inputs,
             "-filter_complex", fc, "-map", "[vc]",
             "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20", "-r", str(FPS),
             "-video_track_timescale", "30000", "-t", f"{target_dur:.3f}", "-an", str(out_mp4)],
            capture_output=True,
        )
        if rc.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size < 10000:
            subprocess.run(
                [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *c_inputs,
                 "-filter_complex", fc, "-map", "[vc]",
                 "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-r", str(FPS),
                 "-video_track_timescale", "30000", "-t", f"{target_dur:.3f}", "-an", str(out_mp4)],
                check=True,
            )


def render_elite_video(
    spec: dict,
    clips: list[dict],
    identity_png: Path,
    out_mp4: Path,
    round_idx: int = 1,
    y_hook_top: int = 104,
    slim_hook: bool = False,
    zoom_strength: float = 1.09,
    seed: int = 0,
    promo_spec: dict | None = None,
    bank: dict[str, list[dict]] | None = None,
    ugc_native: bool = True,
    voice_engine: str = "ugc",
    persona_id: str = "",
    sku_name: str = "dishcloth_zero_vn",
    auto_dirty_top: bool = False,
    used_dirty_tops: set[str] | None = None,
    v3_native_long: bool = False,
    audit_csv_path: Path | None = None,
) -> dict:
    """Render one complete Native-UGC V2.2 TikTok video with expressive VN persona voice, physical ASMR bed,
    clean TikTok-native outlined captions, 0-2.4s punch hook & final-3.2s live SKU promo card.
    """
    work = out_mp4.parent / f"_work_{spec['id']}_r{round_idx}_{uuid.uuid4().hex[:6]}"
    work.mkdir(parents=True, exist_ok=True)
    try:
        # 1) Synthesize tight, silence-trimmed Vietnamese voice beats (V2.2: Expressive Gemini 3.8 VN UGC Voice Bank!)
        beat_wavs: list[Path] = [work / f"vo_{i}.wav" for i in range(len(spec["beats"]))]
        beat_durs: list[float] = [0.0] * len(spec["beats"])
        beat_starts: list[float] = []
        voice_meta: dict = {"persona_id": "edge_legacy", "engine": "edge_tts"}

        if voice_engine == "ugc":
            import vn_voice_bank as vvb
            persona = vvb.pick_persona(
                persona_id=persona_id or str(spec.get("persona_id") or ""),
                sku=sku_name,
                archetype=str(spec.get("archetype") or ""),
                seed=seed,
            )
            voice_meta = {"persona_id": persona.get("id", ""), "persona_name_zh": persona.get("name_zh", ""), "region": persona.get("region", "")}

            def _gen_one(b_i: int):
                _sl, b_txt = spec["beats"][b_i]
                d_s, info = vvb.synth_vn_ugc_beat(
                    b_txt, beat_wavs[b_i], persona=persona, is_hook=(b_i == 0), use_gemini=True
                )
                return b_i, d_s, info

            with ThreadPoolExecutor(max_workers=3) as pool:
                for b_i, d_s, info in pool.map(_gen_one, range(len(spec["beats"]))):
                    pad = 0.08 if b_i == 0 else 0.12
                    seg_d = round(d_s + pad, 3)
                    if b_i == 4:
                        seg_d = max(3.2, seg_d)
                    beat_durs[b_i] = seg_d
                    if b_i == 0:
                        voice_meta["engine"] = info.get("engine", "gemini")
            cur_t = 0.0
            for sd in beat_durs:
                beat_starts.append(cur_t)
                cur_t += sd
        else:
            cur_t = 0.0
            for idx, (_slot, text) in enumerate(spec["beats"]):
                wpath = beat_wavs[idx]
                dur = synth_beat_voice(text, spec["voice"], spec["rate"], spec["pitch"], wpath)
                pad = 0.08 if idx == 0 else 0.12
                seg_dur = round(dur + pad, 3)
                if idx == 4:
                    seg_dur = max(3.2, seg_dur)  # Ensure final promo card stays readable >= 3.2s
                beat_starts.append(cur_t)
                beat_durs[idx] = seg_dur
                cur_t += seg_dur

        total_dur = round(cur_t, 3)

        # V3.0 Mechanical Pre-Render Audit CSV Gate (光羽 #18 同款，不达标直接拦截不浪费算力!)
        is_v3 = bool(v3_native_long or spec.get("v3_native_long"))
        if is_v3 and audit_csv_path is not None:
            ok_pre, pre_fails = run_pre_render_audit_csv(spec, clips, beat_durs, promo_spec, audit_csv_path, v3_native_long=True)
            print(f"    [V3-PRE-AUDIT] {'PASS ✅' if ok_pre else 'FAIL ❌'} dur={total_dur:.1f}s avg_shot={total_dur/max(1,len(clips)):.1f}s {pre_fails or ''}", flush=True)
            if not ok_pre:
                raise RuntimeError(f"V3 Pre-Render Audit FAIL: {'; '.join(pre_fails)}")

        # 2) Render each video beat segment (ZERO 0-2s repeat looping: seamless multi-shot B-roll cut!)
        seg_mp4s: list[Path] = []
        used_seg_names: set[str] = {c["name"] for c in clips}
        broll_pool: list[dict] = []
        if bank:
            for slot_key in ("02_action_demo", "03_proof_result", "04_product_closeup", "01_hook_pain"):
                broll_pool.extend(bank.get(slot_key, []))
            broll_rng = random.Random(seed * 131 + round_idx * 17)
            broll_rng.shuffle(broll_pool)
        for idx, (clip, seg_dur) in enumerate(zip(clips, beat_durs)):
            sp = work / f"seg_{idx}.mp4"
            if idx == 0 and spec.get("split_vs") and not is_v3 and bank:
                all_by_nm = {c["name"]: c["path"] for cl in bank.values() for c in cl}
                req_top = str(spec.get("split_top_clip") or "").strip()
                top_p = all_by_nm.get(req_top)
                dirty_pool = [c for c in bank.get("01_hook_pain", []) if str(c.get("name", "")).startswith("dirty_")]
                if dirty_pool and (auto_dirty_top or req_top.upper() in ("", "AUTO_DIRTY") or top_p is None):
                    used_set = used_dirty_tops if used_dirty_tops is not None else set()
                    avail = [c for c in dirty_pool if c["name"] not in used_set] or dirty_pool
                    hint_txt = " ".join([
                        str(spec.get("id") or ""),
                        str(spec.get("split_top_label") or ""),
                        str(spec.get("hook_line1") or ""),
                        " ".join(spec.get("split_top_keywords") or []),
                    ]).lower()
                    def _dirty_match_score(item: dict) -> tuple[int, str]:
                        nm = item["name"].lower()
                        sc_v = 0
                        for kw in ("burnt", "pan", "wok", "rust", "steel", "nonstick", "sponge", "mold", "stove", "chili", "hood", "grease", "lid", "sink", "limescale", "glass", "faucet", "window", "track", "grout"):
                            if kw in nm and (kw in hint_txt or (kw == "sponge" and "mút" in hint_txt) or (kw == "pan" and ("nồi" in hint_txt or "chảo" in hint_txt)) or (kw == "chili" and "ớt" in hint_txt) or (kw == "grease" and "dầu" in hint_txt) or (kw == "rust" and ("rỉ" in hint_txt or "sắt" in hint_txt))):
                                sc_v += 1
                        return (sc_v, nm)
                    rng_d = random.Random(seed * 41 + round_idx * 13)
                    rng_d.shuffle(avail)
                    avail.sort(key=_dirty_match_score, reverse=True)
                    chosen_dirty = avail[0]
                    top_p = chosen_dirty["path"]
                    used_set.add(chosen_dirty["name"])
                    print(f"    [WF17-DIRTY-TOP] {spec['id']} -> {chosen_dirty['name']}", flush=True)
                if top_p is None:
                    top_p = clip["path"]
                bot_p = all_by_nm.get(str(spec.get("split_bottom_clip") or "")) or clip["path"]
                if top_p == bot_p:
                    # Never allow identical clip on both halves of a VS split-screen!
                    alt = next((c["path"] for c in broll_pool if c["path"] != bot_p), clip["path"])
                    top_p = alt
                encode_split_vs_hook_segment(
                    top_p, bot_p, seg_dur, sp, seed=seed + idx,
                    fallback_clips=broll_pool, used_names=used_seg_names,
                )
            else:
                encode_video_clip_segment(
                    clip["path"],
                    seg_dur,
                    sp,
                    is_hook=(idx == 0),
                    zoom_strength=zoom_strength,
                    seed=seed + idx,
                    fallback_clips=broll_pool,
                    used_names=used_seg_names,
                    prefer_single_shot=is_v3,
                    dedup_spec=clip.get("dedup_spec"),
                )
            seg_mp4s.append(sp)

        # Measure exact duration of each encoded segment (100% immune to concat -c copy PTS bugs!)
        seg_actual_durs = [max(0.5, probe_duration(sp)) for sp in seg_mp4s]
        # Align exact total_dur to the real concatenated video frame length
        total_dur = round(sum(seg_actual_durs), 3)
        exact_starts = []
        acc_t = 0.0
        for sd in seg_actual_durs:
            exact_starts.append(round(acc_t, 3))
            acc_t += sd

        # 3) Assemble full voice track (aligned to exact beat_starts) + authentic physical ASMR / clip audio!
        bgm_wav = work / "bgm_sfx.wav"
        if ugc_native:
            import vn_voice_bank as vvb
            cat_hint = (
                "kitchen_cleaning" if "dishcloth" in sku_name else
                ("beauty_personal_care" if ("sponge" in sku_name or "razor" in sku_name) else "electronics_desk")
            )
            vvb.generate_ugc_asmr_bed_wav(total_dur, exact_starts, bgm_wav, category=cat_hint, seed=seed)
        else:
            generate_sfx_bgm_wav(total_dur, beat_starts, bgm_wav, seed=seed)

        af_inputs = []
        af_chains = []
        mix_labels = []
        for idx, (wpath, st) in enumerate(zip(beat_wavs, exact_starts)):
            af_inputs += ["-i", str(wpath)]
            ms = int(round(st * 1000))
            af_chains.append(f"[{idx}:a]adelay={ms}|{ms},volume=1.32[v{idx}]")
            mix_labels.append(f"[v{idx}]")
        next_in = len(beat_wavs)

        # 100% original audio replacement (anti-dedup rule: ZERO source-clip competitor audio bleed;
        # we rely exclusively on clean Gemini 3.8 VN narration + synthesized physical ASMR foley bed!)

        bgm_idx = next_in
        af_inputs += ["-i", str(bgm_wav)]
        bgm_vol = "0.68" if ugc_native else "0.55"
        af_chains.append(f"[{bgm_idx}:a]volume={bgm_vol}[bgm]")
        mix_labels.append("[bgm]")
        af_chains.append(
            f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=longest:normalize=0,"
            f"atrim=0:{total_dur:.3f},loudnorm=I=-14:TP=-1.5:LRA=7,alimiter=limit=0.92[aout]"
        )
        full_audio = work / "full_audio.m4a"
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *af_inputs,
             "-filter_complex", ";".join(af_chains), "-map", "[aout]",
             "-c:a", "aac", "-b:a", "160k", "-ar", "44100", str(full_audio)],
            check=True,
        )

        # 4) Render zero-occlusion RGBA PNG overlays:
        #    - V3.0 Native Long-Shot Mode (`is_v3=True`):
        #        * ZERO heavy top hook box, ZERO VS split borders, ZERO giant 1/3 bottom white card!
        #        * Clean TikTok native outlined subtitles across ALL 5 beats (lower-third safe zone)
        #        * Compact Top-Right Native TikTok Shop Product Card Sticker at 1.2-3.8s & final 4.2s (G5 75-order style!)
        hook_png = work / "ov_hook.png"
        if not is_v3:
            render_hook_banner_png(spec, hook_png, y_top=y_hook_top, slim=slim_hook, ugc_native=ugc_native)

        split_ov_png = None
        if spec.get("split_vs") and not is_v3:
            split_ov_png = work / "ov_split_vs.png"
            render_split_vs_overlay_png(spec, split_ov_png)

        bubble_png = None
        if is_v3 and str(spec.get("comment_bubble_vi") or "").strip():
            bubble_png = work / "ov_comment_bubble.png"
            render_comment_bubble_png(str(spec["comment_bubble_vi"]), bubble_png)

        promo_png = work / "ov_promo.png"
        if is_v3:
            render_top_right_native_shop_card_png(identity_png, promo_png, promo_spec=promo_spec)
        else:
            render_final_promo_card_png(identity_png, promo_png, promo_spec=promo_spec)

        hook_end = round(min(2.85 if spec.get("split_vs") else 2.65, seg_actual_durs[0]), 2)
        split_end = round(seg_actual_durs[0], 2)
        # Anchor promo card strictly to Beat #5 start / last 4.0s so Frame #8 ALWAYS shows live price card!
        promo_start = round(max(hook_end + 1.0, min(exact_starts[4], total_dur - (4.20 if is_v3 else 3.60))), 2)

        cap_pngs: list[tuple[Path, float, float]] = []
        cap_indices = (0, 1, 2, 3, 4) if is_v3 else (1, 2, 3)
        for idx in cap_indices:
            cp = work / f"ov_cap_{idx}.png"
            render_caption_pill_png(spec["beats"][idx][1], cp, y_center=1005 if is_v3 else 980, ugc_native=True if is_v3 else ugc_native)
            st = exact_starts[idx] + (0.05 if idx > 0 else 0.0)
            en = exact_starts[idx] + seg_actual_durs[idx] - 0.05
            if not is_v3:
                st = max(hook_end + 0.05, st)
                en = min(promo_start - 0.08, en)
            if en > st + 0.3:
                cap_pngs.append((cp, st, en))

        # Build ONE-PASS direct filter-concat + overlay graph (100% monotonic PTS, ZERO dropped overlays!)
        n_segs = len(seg_mp4s)
        ov_inputs = []
        for sp in seg_mp4s:
            ov_inputs += ["-i", str(sp)]
        audio_idx = n_segs
        ov_inputs += ["-i", str(full_audio)]
        next_ov = n_segs + 1
        hook_idx = None
        if not is_v3:
            ov_inputs += ["-i", str(hook_png)]
            hook_idx = next_ov
            next_ov += 1
        promo_idx = next_ov
        ov_inputs += ["-i", str(promo_png)]
        next_ov += 1
        split_idx = None
        if split_ov_png is not None:
            ov_inputs += ["-i", str(split_ov_png)]
            split_idx = next_ov
            next_ov += 1
        bubble_idx = None
        if bubble_png is not None:
            ov_inputs += ["-i", str(bubble_png)]
            bubble_idx = next_ov
            next_ov += 1
        cap_start_idx = next_ov
        for cp, _, _ in cap_pngs:
            ov_inputs += ["-i", str(cp)]

        fgraph = []
        for si in range(n_segs):
            fgraph.append(f"[{si}:v]scale={W}:{H},setsar=1,fps={FPS},setpts=PTS-STARTPTS[s{si}]")
        seg_cat = "".join(f"[s{si}]" for si in range(n_segs))
        fgraph.append(f"{seg_cat}concat=n={n_segs}:v=1:a=0,fps={FPS},setpts=N/{FPS}/TB[vbase]")
        last_v = "[vbase]"
        if split_idx is not None:
            fgraph.append(f"{last_v}[{split_idx}:v]overlay=0:0:enable='between(t,0,{split_end:.2f})'[vsp]")
            last_v = "[vsp]"
        if hook_idx is not None:
            fgraph.append(f"{last_v}[{hook_idx}:v]overlay=0:0:enable='between(t,0,{hook_end:.2f})'[vh]")
            last_v = "[vh]"
        if bubble_idx is not None:
            b_en = round(min(3.40, max(2.20, seg_actual_durs[0] - 0.15)), 2)
            fgraph.append(f"{last_v}[{bubble_idx}:v]overlay=0:0:enable='between(t,0.10,{b_en:.2f})'[vbub]")
            last_v = "[vbub]"
        for k, (_cp, st, en) in enumerate(cap_pngs):
            in_i = cap_start_idx + k
            nxt = f"[vc{k}]"
            fgraph.append(f"{last_v}[{in_i}:v]overlay=0:0:enable='between(t,{st:.2f},{en:.2f})'{nxt}")
            last_v = nxt
        if is_v3:
            # G5 75-order winning cadence: compact top-right native TikTok Shop card at 1.2-3.8s AND final 4.2s!
            fgraph.append(f"{last_v}[{promo_idx}:v]overlay=0:0:enable='between(t,1.20,3.80)+gte(t,{promo_start:.2f})'[vout]")
        else:
            fgraph.append(f"{last_v}[{promo_idx}:v]overlay=0:0:enable='gte(t,{promo_start:.2f})'[vout]")

        cmd_final_nv = [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            *ov_inputs,
            "-filter_complex", ";".join(fgraph),
            "-map", "[vout]", "-map", f"{audio_idx}:a",
            "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20", "-pix_fmt", "yuv420p",
            "-c:a", "copy", "-shortest", "-movflags", "+faststart", "-map_metadata", "-1",
            str(out_mp4),
        ]
        r = subprocess.run(cmd_final_nv, capture_output=True)
        if r.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size < 100000:
            cmd_final_cpu = [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                *ov_inputs,
                "-filter_complex", ";".join(fgraph),
                "-map", "[vout]", "-map", f"{audio_idx}:a",
                "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
                "-c:a", "copy", "-shortest", "-movflags", "+faststart", "-map_metadata", "-1",
                str(out_mp4),
            ]
            subprocess.run(cmd_final_cpu, check=True)

        return {
            "total_dur": total_dur,
            "beat_starts": exact_starts,
            "beat_durs": seg_actual_durs,
            "clips": [c["name"] for c in clips],
            "clip_slots": [c["slot"] for c in clips],
            "voice_meta": voice_meta,
            "render_mode": "ugc_native_v2_2" if ugc_native else "legacy_hardad_v2_0",
        }
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ---------------------------------------------------------------------------
# Strict 2-Gate Self-Evaluation (Gate A: Hard Metrics + Gate B: Gemini Vision)
# ---------------------------------------------------------------------------
def build_5frame_storyboard(mp4: Path, out_jpg: Path) -> tuple[Image.Image, list[float]]:
    """Build crisp 5-frame horizontal labeled storyboard: 0.15s, 1.2s, 3.8s, 7.8s, end-1.2s."""
    dur = max(4.0, probe_duration(mp4))
    ts_list = [
        0.15,
        min(1.25, dur * 0.10),
        min(3.8, dur * 0.28),
        min(7.8, dur * 0.56),
        max(dur - 0.9, dur * 0.88),
    ]
    cw, ch = 300, 534
    grid = Image.new("RGB", (cw * 5, ch), (12, 16, 28))
    draw = ImageDraw.Draw(grid)
    font = load_vn_font(20, bold=True)
    tmp = out_jpg.parent / f"_sb_{uuid.uuid4().hex[:8]}"
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        for i, ts in enumerate(ts_list):
            fj = tmp / f"f{i}.jpg"
            subprocess.run(
                [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{ts:.2f}",
                 "-i", str(mp4), "-frames:v", "1", "-q:v", "2", str(fj)],
                check=False,
            )
            x0 = i * cw
            if fj.exists() and fj.stat().st_size > 1000:
                im = Image.open(fj).convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS)
                grid.paste(im, (x0, 0))
            draw.rectangle([x0 + 6, 6, x0 + 148, 36], fill=(15, 23, 42))
            draw.text((x0 + 12, 9), f"#{i+1} ({ts:.2f}s)", font=font, fill=(250, 204, 21))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    grid.save(out_jpg, quality=90)
    return grid, ts_list


def evaluate_gate_a(mp4: Path, approved_dhashes: list[int]) -> dict:
    """Deterministic pixel, motion, audio loudness & thumbnail-uniqueness gate."""
    f0 = extract_frame_rgb(mp4, 0.15, w=144, h=256)
    f1 = extract_frame_rgb(mp4, 1.20, w=144, h=256)
    if f0 is None or f1 is None:
        return {"pass": False, "reason": "frame_extract_failed"}
    mean0 = float(f0.mean())
    std0 = float(f0.std())
    motion = float(np.abs(f1.astype(np.float32) - f0.astype(np.float32)).mean())
    dh = compute_dhash64(f0)
    max_sim = max((dhash_similarity(dh, h) for h in approved_dhashes), default=0.0)

    # Check audio volume via volumedetect
    ar = subprocess.run(
        [FFMPEG, "-hide_banner", "-i", str(mp4), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    vm = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", ar.stderr or "")
    mean_db = float(vm.group(1)) if vm else -99.0

    fails = []
    if mean0 < 42.0 or mean0 > 218.0:
        fails.append(f"frame0_brightness={mean0:.1f}")
    if std0 < 38.0:
        fails.append(f"frame0_low_contrast={std0:.1f}")
    if motion < 6.0:
        fails.append(f"opening_static_motion={motion:.1f}")
    if max_sim >= 0.80:
        fails.append(f"dup_thumb_sim={max_sim:.2f}")
    if mean_db < -26.0:
        fails.append(f"audio_too_quiet={mean_db:.1f}dB")

    return {
        "pass": len(fails) == 0,
        "mean0": round(mean0, 1),
        "std0": round(std0, 1),
        "motion": round(motion, 1),
        "mean_db": round(mean_db, 1),
        "max_thumb_sim": round(max_sim, 3),
        "dhash": dh,
        "fails": fails,
    }


def load_vlm_slicer():
    spec = importlib.util.spec_from_file_location("ai_slicer", ENGINE_DIR / "01d_ai_smart_slicer.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def evaluate_gate_b_vlm(
    storyboard_img: Image.Image,
    identity_img: Image.Image,
    spec: dict,
    slicer,
    cfg: dict,
) -> dict:
    """Strict 5-axis Gemini Vision CTR/CVR/Zero-Occlusion Critic (PASS requires ALL gates + overall >= 90)."""
    prompt = (
        "You are a RUTHLESS TikTok Shop Vietnam GMV Max Creative Director & Paid-Ad QA Critic.\n"
        "Image 1 is our OFFICIAL HERO PRODUCT: Silver Metallic Wire Mesh Non-Stick Dishcloth (Khăn Rửa Bát Lưới Bạc Không Dính Dầu).\n"
        "Image 2 is a 5-frame storyboard (#1 at 0.15s, #2 at 1.2s, #3 at 3.8s, #4 at 7.8s, #5 final 1.2s) of our AI-assembled ad.\n"
        f"Intended 0-2s hook archetype: {spec['archetype']} ('{spec['hook_line1']}').\n\n"
        "SCORE THESE 5 AXES STRICTLY (0-100 each):\n"
        "1. hook_0_2s (Frames #1 & #2): Strong scroll-stopping visual tension/human action/product contrast? "
        "DEDUCT HEAVILY (<75) if #1 is blank white, blurry, a dull empty faucet, has a corner PiP thumbnail box, or is visually dead!\n"
        "2. ctr_cvr (Overall #1-#5): Clear grease-wiping/kitchen proof + MANDATORY bottom-left white/orange Vietnamese price promo card in Frame #5 ('10 MIẾNG: 19.000đ', '20 MIẾNG: 34K', 'BẤM GIỎ HÀNG MUA NGAY')! "
        "IMMEDIATELY SCORE ctr_cvr <= 70 AND add 5 to bad_frames if Frame #5 is MISSING that promo card!\n"
        "3. zero_occlusion (#1-#5): Top hook banner MUST appear ONLY in #1/#2 (upper margin, NOT covering human face or scrubbing action) and MUST BE GONE in #3/#4/#5! "
        "Promo card MUST ONLY appear in #5 (bottom-left), NEVER mid-video!\n"
        "4. vn_text_clean (#1-#5): ZERO square tofu boxes (□), ZERO garbled Vietnamese diacritics, ZERO foreign Chinese/English/Thai baked-in subtitles, ZERO source watermarks (e.g. 'duoe', TikTok handles), AND ZERO white rounded phone-frame borders or corner PiP boxes (if ANY frame has white phone border / corner PiP / watermark, score vn_text_clean <= 75 and list that frame in bad_frames!).\n"
        "5. product_match (#1-#5): Clearly shows silver metallic mesh dishcloth (or valid kitchen pain point in #1) matching Image 1 — NO unrelated items!\n\n"
        "STRICT VERDICT RULE:\n"
        "- Set verdict='PASS' ONLY if hook_0_2s>=88 AND ctr_cvr>=88 AND zero_occlusion>=90 AND vn_text_clean>=90 AND product_match>=90 AND overall>=90.\n"
        "- Otherwise set verdict='ITERATE', list the exact offending frame numbers (1-5) in bad_frames, and give concrete fix_hint_zh.\n\n"
        "Reply ONLY with valid JSON:\n"
        '{"verdict":"PASS","overall":92,"hook_0_2s":91,"ctr_cvr":92,"zero_occlusion":94,"vn_text_clean":95,"product_match":93,"bad_frames":[],"reason_zh":"简明中文点评","fix_hint_zh":""}'
    )
    parsed, usage = slicer._call_vlm_json(
        prompt,
        [slicer.img_to_b64(identity_img, 384, 85), slicer.img_to_b64(storyboard_img, 1440, 86)],
        cfg,
        timeout=75,
    )
    scores = {
        "overall": int(parsed.get("overall") or 0),
        "hook_0_2s": int(parsed.get("hook_0_2s") or 0),
        "ctr_cvr": int(parsed.get("ctr_cvr") or 0),
        "zero_occlusion": int(parsed.get("zero_occlusion") or 0),
        "vn_text_clean": int(parsed.get("vn_text_clean") or 0),
        "product_match": int(parsed.get("product_match") or 0),
    }
    strict_pass = (
        scores["overall"] >= 90
        and scores["hook_0_2s"] >= 88
        and scores["ctr_cvr"] >= 88
        and scores["zero_occlusion"] >= 90
        and scores["vn_text_clean"] >= 90
        and scores["product_match"] >= 90
        and str(parsed.get("verdict") or "").upper() == "PASS"
    )
    bad_frames = [int(x) for x in (parsed.get("bad_frames") or []) if str(x).isdigit()]
    return {
        "pass": strict_pass,
        "verdict": "PASS" if strict_pass else "ITERATE",
        **scores,
        "bad_frames": bad_frames,
        "reason_zh": str(parsed.get("reason_zh") or ""),
        "fix_hint_zh": str(parsed.get("fix_hint_zh") or ""),
        "usage": usage,
    }


def enqueue_approved_videos(approved: list[dict], target_sku: str) -> int:
    raw = {"items": []}
    if QUEUE_FILE.exists():
        try:
            d = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
            raw = {"items": d} if isinstance(d, list) else d
        except Exception:
            raw = {"items": []}
    items = raw.setdefault("items", [])
    existing = {str(it.get("file") or "") for it in items if isinstance(it, dict)}
    now_s = time.strftime("%Y-%m-%d %H:%M:%S")
    added = 0
    for rec in approved:
        fn = rec["file"]
        if fn in existing:
            continue
        items.append({
            "sku": target_sku,
            "file": fn,
            "path": rec["path"],
            "status": "ready_to_upload",
            "source": "wf17_hook_elite_studio_v2",
            "render_mode": rec.get("render_mode", "ugc_native_v2_2"),
            "voice_persona": (rec.get("voice_meta") or {}).get("persona_id", ""),
            "target_account": rec.get("target_account", ""),
            "archetype": rec["archetype"],
            "psychology_engine": rec.get("psychology_engine", ""),
            "caption_vi": rec.get("caption_vi", ""),
            "caption_zh": rec.get("caption_zh", ""),
            "grade": rec.get("grade", "S"),
            "audit_score": rec.get("total_score") or (rec.get("vlm") or {}).get("overall", 92),
            "rounds_used": rec["rounds_used"],
            "added_at": now_s,
        })
        existing.add(fn)
        added += 1
    QUEUE_FILE.parent.mkdir(parents=True, exist_ok=True)
    QUEUE_FILE.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
    return added


def main():
    ap = argparse.ArgumentParser(description="WF17 Hook Elite Studio (0-2s High-CTR/CVR + Multi-Round Self-Iteration)")
    ap.add_argument("--sku-dir", default=str(ROOT / "products" / "dishcloth_zero_vn"))
    ap.add_argument("--count", type=int, default=12, help="Number of hook archetype slots to produce (up to 12)")
    ap.add_argument("--only-slots", default="", help="Comma-separated slot IDs to run (e.g. H05_WATER_FLUSH_B,H06_VALUE_BOMB_A)")
    ap.add_argument("--target-pass", type=int, default=10, help="Minimum passing >=90pt elite videos desired")
    ap.add_argument("--max-rounds", type=int, default=3, help="Max self-evaluation & auto-iteration rounds per slot")
    ap.add_argument("--enqueue-sku", default="", help="If set (e.g. dishcloth_race2_vn), enqueue passing >=90pt videos")
    ap.add_argument("--voice-engine", choices=["ugc", "edge"], default="ugc", help="ugc=Gemini 3.8 Expressive VN Voice Bank (default), edge=legacy Edge-TTS")
    ap.add_argument("--persona", default="", help="Optional Vietnamese voice persona ID from config/vn_voice_bank.json")
    ap.add_argument("--legacy-hardad", action="store_true", help="Disable V2.2 Native-UGC visuals/ASMR and use legacy dark-box banner style")
    ap.add_argument("--target-account", default="", help="Optional TikTok channel account alias (from config/channel_accounts.json) for WF5")
    ap.add_argument("--auto-dirty-top", action="store_true", help="Prefer fresh zero-repeat WF27B dirty_*.mp4 clips for split-screen TOP pain panel")
    ap.add_argument("--mode", choices=["auto", "v3_native_long"], default="auto", help="v3_native_long = Full-Screen Native 28-36s 5-Slot Long-Shot + Top-Right Shop Card + Pre-Render Audit CSV")
    ap.add_argument("--seed-offset", type=int, default=0, help="Wave seed offset so multi-wave 20/day runs pick distinct clips & captions")
    ap.add_argument("--min-grade", choices=["S", "A"], default="S", help="Minimum Cloud-Gemini-verified audit grade to accept (S>=92 strict, A>=85 test pool)")
    args = ap.parse_args()

    sku_dir = Path(args.sku_dir)
    shot_bank = sku_dir / "shot_bank"
    identity_png = sku_dir / "product_identity.png"

    from wf17_sku_packs import resolve_sku_pack
    canon_sku, extra_hooks, promo_spec = resolve_sku_pack(sku_dir.name)
    active_hooks = extra_hooks if extra_hooks else HOOK_ARCHETYPES
    v3_mode = (args.mode == "v3_native_long")
    if v3_mode and canon_sku == "dishcloth_zero_vn" and not args.only_slots.strip():
        active_hooks = [s for s in HOOK_ARCHETYPES if s.get("v3_native_long")]
    out_dir = sku_dir / ("elite_v3" if v3_mode else ("elite_race2" if canon_sku == "dishcloth_zero_vn" else "elite_v2"))
    audit_csv_path = out_dir / "pre_render_audit.csv"
    sb_dir = out_dir / "storyboards"
    out_dir.mkdir(parents=True, exist_ok=True)
    sb_dir.mkdir(parents=True, exist_ok=True)

    print(f"[ELITE_STUDIO] SKU={canon_sku} | hooks={len(active_hooks)} | Scanning shot bank: {shot_bank}", flush=True)
    target_sku_name_init = args.enqueue_sku or sku_dir.name
    ammo_health = clip_ledger.get_sku_ammo_health(target_sku_name_init, shot_bank)
    print(
        f"[CLIP-LEDGER] SKU={target_sku_name_init} | unique={ammo_health['total_unique_clips']} "
        f"virgin={ammo_health['virgin_clips']} eligS1={ammo_health['eligible_s1_now']} "
        f"eligS5={ammo_health['eligible_s5_now']} cd={ammo_health['cooldown_clips']} ret={ammo_health['retired_clips']} "
        f"| safeNow={ammo_health['safe_videos_now']} safeLife={ammo_health['safe_videos_lifetime']} "
        f"[{'AUTO_BRAKE' if ammo_health['auto_brake'] else ('LOW_HARVEST' if ammo_health['needs_harvest'] else 'HEALTHY')}]",
        flush=True,
    )
    if ammo_health["auto_brake"]:
        print(f"[CLIP-LEDGER AUTO-BRAKE] {target_sku_name_init} has 0 safe non-duplicate video capacity! Halting to protect GMV Max pool (run WF24B to harvest fresh clips).", flush=True)
        return
    bank = scan_clean_shot_bank(shot_bank)
    identity_img = Image.open(identity_png).convert("RGB")
    slicer = load_vlm_slicer()
    vlm_cfg = json.loads(AI_VISION_CFG.read_text(encoding="utf-8"))

    if args.only_slots.strip():
        want = {s.strip() for s in args.only_slots.split(",") if s.strip()}
        slots = [s for s in active_hooks if s["id"] in want]
    else:
        slots = active_hooks[: max(1, min(args.count, len(active_hooks)))]
    approved: list[dict] = []
    rejected_final: list[dict] = []
    global_blacklist: set[str] = set()
    used_dirty_tops: set[str] = set()
    approved_dhashes: list[int] = []
    t_start = time.time()

    for idx, spec in enumerate(slots, 1):
        print(f"\n=== [{idx}/{len(slots)}] {spec['id']} ({spec['archetype']}) ===", flush=True)
        rng = random.Random(20261209 + idx * 97 + args.seed_offset * 1009)
        slot_blacklist: set[str] = set()
        history: list[dict] = []
        passed_rec = None

        # Adaptive visual params tuned across self-iteration rounds
        y_hook_top = 104
        slim_hook = False
        zoom_strength = 1.09
        force_single_shot_retry = False

        for r_idx in range(1, args.max_rounds + 1):
            ts_tag = time.strftime("%Y%m%d_%H%M%S")
            out_mp4 = out_dir / f"elite_{spec['id'].lower()}_r{r_idx}_{ts_tag}.mp4"
            sb_jpg = sb_dir / f"sb_{spec['id'].lower()}_r{r_idx}.jpg"
            eff_v3_long = v3_mode or bool(spec.get("v3_native_long")) or force_single_shot_retry

            clip_usage_map = load_clip_usage(sku_dir)
            global_ledger = clip_ledger.load_ledger()
            try:
                clips = select_clips_for_variant(
                    spec,
                    bank,
                    global_blacklist | slot_blacklist,
                    approved_dhashes,
                    round_idx=r_idx,
                    rng=rng,
                    clip_usage=clip_usage_map,
                    v3_native_long=eff_v3_long,
                    sku_name=target_sku_name_init,
                    global_ledger=global_ledger,
                )
            except RuntimeError as _ammo_err:
                print(f"  [R{r_idx} CLIP-LEDGER BRAKE] {_ammo_err}", flush=True)
                break
            t0 = time.time()
            try:
                meta = render_elite_video(
                    spec,
                    clips,
                    identity_png,
                    out_mp4,
                    round_idx=r_idx,
                    y_hook_top=y_hook_top,
                    slim_hook=slim_hook,
                    zoom_strength=zoom_strength,
                    seed=idx * 31 + r_idx * 7 + args.seed_offset * 131,
                    promo_spec=promo_spec,
                    bank=bank,
                    ugc_native=not args.legacy_hardad,
                    voice_engine=args.voice_engine,
                    persona_id=args.persona,
                    sku_name=canon_sku,
                    auto_dirty_top=args.auto_dirty_top,
                    used_dirty_tops=used_dirty_tops,
                    v3_native_long=eff_v3_long,
                    audit_csv_path=audit_csv_path,
                )
            except RuntimeError as _pre_err:
                print(f"  [R{r_idx} PRE-AUDIT SKIP/RETRY] {_pre_err}", flush=True)
                _iter_clips = clips.values() if isinstance(clips, dict) else (clips if isinstance(clips, list) else [])
                for _cpath in _iter_clips:
                    if isinstance(_cpath, dict):
                        _nm = _cpath.get("name") or (_cpath.get("path") and Path(_cpath["path"]).name)
                        if _nm:
                            slot_blacklist.add(str(_nm))
                    elif _cpath:
                        slot_blacklist.add(Path(str(_cpath)).name)
                continue
            render_sec = round(time.time() - t0, 1)

            # V2 6-Axis Funnel Director Audit (8 keyframes + bilingual script + 30-day caption dedup!)
            import caption_dedup_ledger as cdl
            import importlib.util as _ilu
            _dspec = _ilu.spec_from_file_location("dir_auditor", ENGINE_DIR / "07b_funnel_director_auditor.py")
            _dmod = _ilu.module_from_spec(_dspec)
            _dspec.loader.exec_module(_dmod)

            target_sku_name = args.enqueue_sku or sku_dir.name
            cap_obj = cdl.generate_unique_bilingual_caption(
                target_sku_name, spec["archetype"], out_mp4.name, seed=idx * 97 + r_idx * 13 + args.seed_offset * 211, reserve=False
            )
            beats_bi = [
                {"beat": bi + 1, "vi": txt_vi, "zh": (spec.get("beats_zh") or [""] * 5)[bi]}
                for bi, (_sl, txt_vi) in enumerate(spec["beats"])
            ]
            v2_meta = {
                "archetype": spec["archetype"],
                "psychology_engine": spec.get("psychology_engine", ""),
                "hook_vi": f"{spec['hook_line1']} | {spec['hook_line2']}",
                "hook_zh": spec.get("hook_zh", ""),
                "caption_vi": cap_obj["caption_vi"],
                "caption_zh": cap_obj["caption_zh"],
                "script_vi": " ".join(x["vi"] for x in beats_bi),
                "beats_bilingual": beats_bi,
                "clips": meta["clips"],
                "rounds_used": r_idx,
            }
            v2_res = _dmod.audit_video_v2(
                out_mp4,
                sku=target_sku_name,
                identity_png=identity_png,
                storyboard_jpg=sb_jpg,
                meta=v2_meta,
                approved_dhashes=approved_dhashes,
                check_caption_dedup=True,
                save_to_lab=True,
            )
            ga = v2_res["l1_objective"]
            l2 = v2_res["l2_funnel"] or {}
            sc = l2.get("scores") or {}
            print(
                f"  [R{r_idx}] Render {render_sec}s | Grade={v2_res['grade']} ({v2_res['total_score']}分 | tier={v2_res.get('audit_tier')} | avg_shot={v2_res.get('avg_shot_s')}s) | "
                f"2s={sc.get('d1_hook_2s',0)}/25 4s={sc.get('d2_bridge_4s',0)}/15 留存={sc.get('d3_retention_psych',0)}/15 "
                f"CTR={sc.get('d4_ctr_desire',0)}/15 CVR={sc.get('d5_cvr_close',0)}/20 地道={sc.get('d6_vn_native',0)}/10 | {v2_res['summary_zh']}",
                flush=True,
            )
            history.append({
                "round": r_idx,
                "file": out_mp4.name,
                "storyboard": str(sb_jpg),
                "clips": meta["clips"],
                "grade": v2_res["grade"],
                "total_score": v2_res["total_score"],
                "audit_tier": v2_res.get("audit_tier"),
                "avg_shot_s": v2_res.get("avg_shot_s"),
                "diagnoses": v2_res["diagnoses"],
                "summary_zh": v2_res["summary_zh"],
            })

            accept_pass = (
                (not v2_res.get("needs_cloud_verify"))
                and (v2_res["s_pass"] or (args.min_grade == "A" and v2_res["grade"] in ("S", "A") and not v2_res.get("l0_vetoes")))
            )
            if accept_pass:
                cdl.reserve_caption(target_sku_name, out_mp4.name, cap_obj["caption_vi"], cap_obj["caption_zh"], archetype=spec["archetype"])
                # Record APPROVED clips into Global Cross-Lane SHA-256 Usage Ledger (enforces S1<=2/7d, S2&S3<=3/3d, S4<=4/2d, S5<=3/3d!)
                try:
                    slot_clip_pairs = [
                        (clip_ledger.normalize_slot("01_hook_pain" if bi == 0 else b_slot), c["path"])
                        for bi, ((b_slot, _), c) in enumerate(zip(spec["beats"], clips))
                    ]
                    clip_ledger.record_video_usage(target_sku_name, "lane_a_ag", out_mp4.name, slot_clip_pairs)
                    for c in clips:
                        clip_usage_map[c["name"]] = int(clip_usage_map.get(c["name"], 0)) + 1
                    save_clip_usage(sku_dir, clip_usage_map)
                except Exception as _led_err:
                    print(f"  [WARN] Clip ledger record failed: {_led_err}", flush=True)
                v2_res["history"] = history
                _dmod.upsert_lab_record(v2_res)
                passed_rec = {
                    "id": spec["id"],
                    "archetype": spec["archetype"],
                    "psychology_engine": spec.get("psychology_engine", ""),
                    "hook_line1": spec["hook_line1"],
                    "caption_vi": cap_obj["caption_vi"],
                    "caption_zh": cap_obj["caption_zh"],
                    "file": out_mp4.name,
                    "path": str(out_mp4),
                    "storyboard": str(sb_jpg),
                    "duration": meta["total_dur"],
                    "clips": meta["clips"],
                    "voice_meta": meta.get("voice_meta") or {},
                    "render_mode": meta.get("render_mode", "ugc_native_v2_2"),
                    "target_account": args.target_account,
                    "rounds_used": r_idx,
                    "grade": v2_res["grade"],
                    "total_score": v2_res["total_score"],
                    "vlm": {"overall": v2_res["total_score"], **(l2.get("scores_pct") or {})},
                    "history": history,
                }
                if ga.get("dhash") is not None:
                    approved_dhashes.append(ga["dhash"])
                break

            # --- V2 SURGICAL AUTO-ITERATION LOGIC ---
            out_mp4.unlink(missing_ok=True)
            bad_f = set((l2.get("bad_frames") or []))
            if v2_res.get("l0_vetoes"):
                try:
                    newly_bl = clip_ledger.record_audit_veto_strike(
                        target_sku_name,
                        clips,
                        v2_res.get("l0_vetoes") or [],
                        bad_frames=bad_f,
                        summary_text=str(v2_res.get("summary_zh") or ""),
                        video_file=out_mp4.name,
                        strike_threshold=2,
                    )
                    if newly_bl:
                        print(f"  [RSI AUTO-QUARANTINE] Permanently blacklisted repeat L0 clips: {newly_bl}", flush=True)
                except Exception:
                    pass
            l1_fails = ga.get("fails") or []
            if any("choppy_avg_shot" in str(f) for f in l1_fails):
                # Force single-shot long-take mode on retry & swap out all multi-cut / short clips!
                force_single_shot_retry = True
                choppy_culprits = [
                    c for c in clips
                    if int(c.get("internal_cuts") or 0) >= 1 or float(c.get("dur") or 0.0) < 4.5
                ]
                if not choppy_culprits:
                    choppy_culprits = sorted(clips, key=lambda c: (-int(c.get("internal_cuts") or 0), float(c.get("dur") or 99.0)))[:2]
                for cc in choppy_culprits:
                    slot_blacklist.add(cc["name"])
            actions = {str((d.get("action") if isinstance(d, dict) else d) or "") for d in (v2_res.get("diagnoses") or [])}
            if not ga.get("pass") or (bad_f & {1, 2, 3}) or "SWAP_HOOK_CLIP_HIGH_MOTION" in actions or sc.get("d1_hook_2s", 0) < 22:
                slot_blacklist.add(clips[0]["name"])
                if v2_res.get("l0_vetoes"):
                    global_blacklist.add(clips[0]["name"])
                zoom_strength = min(1.13, zoom_strength + 0.02)
            if (bad_f & {4, 5}) or "BLACKLIST_DIRTY_CLIP" in actions:
                slot_blacklist.add(clips[1]["name"])
                if v2_res.get("l0_vetoes"):
                    global_blacklist.add(clips[1]["name"])
            if bad_f & {6, 7}:
                slot_blacklist.add(clips[2]["name"])
                slot_blacklist.add(clips[3]["name"])
            if "SLIM_RAISE_HOOK_BANNER" in actions or sc.get("d2_bridge_4s", 0) < 13:
                y_hook_top = 86
                slim_hook = True
            if "BOOST_HOOK_ZOOM" in actions:
                zoom_strength = min(1.14, zoom_strength + 0.03)
            print(f"  [SURGICAL ITERATE -> R{r_idx+1}] actions={sorted(actions)} | blacklisted={len(slot_blacklist)} slot/{len(global_blacklist)} global | slim={slim_hook}, zoom={zoom_strength:.2f}", flush=True)

        if passed_rec:
            approved.append(passed_rec)
        else:
            rejected_final.append({"id": spec["id"], "archetype": spec["archetype"], "history": history})

    total_sec = round(time.time() - t_start, 1)
    manifest = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_seconds": total_sec,
        "requested_slots": len(slots),
        "approved_count": len(approved),
        "rejected_count": len(rejected_final),
        "global_blacklisted_clips": sorted(global_blacklist),
        "approved": approved,
        "rejected": rejected_final,
    }
    manifest_p = out_dir / "elite_manifest.json"
    manifest_p.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n============================================================", flush=True)
    print(f"[ELITE_STUDIO COMPLETE] Approved {len(approved)}/{len(slots)} (>=90pt) in {total_sec}s!", flush=True)
    for rec in approved:
        print(f"  PASS [R{rec['rounds_used']}] {rec['id']:22s} | grade={rec.get('grade','S')} score={rec.get('total_score', rec['vlm'].get('overall', 0))} | {rec['file']}", flush=True)

    if args.enqueue_sku and approved:
        n_enq = enqueue_approved_videos(approved, args.enqueue_sku)
        print(f"[ENQUEUED] Added {n_enq} passing >=90pt elite videos to publish queue for SKU={args.enqueue_sku}!", flush=True)


if __name__ == "__main__":
    main()
