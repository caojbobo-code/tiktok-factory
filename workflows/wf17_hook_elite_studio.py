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
      H06_VALUE_BOMB       : High-AOV combo price anchor (10 pcs 19K / 20 pcs 34K / 50 pcs 65K)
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
from PIL import Image, ImageDraw, ImageFont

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
        "tag_text": "CẢNH BÁO BẾP",
        "tag_color": (220, 38, 38),
        "hook_line1": "BỎ NGAY BÚI SẮT RỈ SÉT!",
        "hook_line2": "Ổ VI KHUẨN LÀM XƯỚC HẾT NỒI",
        "hook_style": "alert_red",
        "prefer_hook_keywords": ["chi_lan", "embethangtu", "meeriviu", "burnt_pan"],
        "voice": "vi-VN-HoaiMyNeural",
        "rate": "+16%",
        "pitch": "+2Hz",
        "beats": [
            ("01_hook_pain", "Chị em ơi, bỏ ngay búi sắt rỉ sét với miếng mút hôi nhớt trong bếp đi nha!"),
            ("02_action_demo", "Đổi sang khăn rửa bát lưới bạc này, cọ xoong nồi cháy khét đi sạch bóng chỉ vài đường."),
            ("03_proof_result", "Chà mạnh trên chảo chống dính mà không hề xước một vết nào luôn nhé."),
            ("04_product_closeup", "Sợi lưới kim loại siêu thoáng, rửa xong xả nước sạch là trôi hết dầu, không ẩm mốc."),
            ("05_cta_final", "Mười miếng chỉ mười chín nghìn, hai mươi miếng ba mươi tư nghìn freeship. Bấm giỏ hàng góc trái chốt ngay!"),
        ],
    },
    {
        "id": "H01_BACTERIA_SHOCK_B",
        "archetype": "H01_BACTERIA_SHOCK",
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
            ("01_hook_pain", "Miếng mút rửa bát dùng vài ngày vừa nhớt vừa hôi, toàn vi khuẩn bám ngược vào chén bát."),
            ("02_action_demo", "Nhà mình chuyển hẳn sang khăn lưới bạc ánh kim này, đánh bay dầu mỡ bám lâu ngày cực nhàn."),
            ("03_proof_result", "Vừa sạch bóng đáy nồi cháy vừa êm tay, không bị đâm rách tay như búi cọ sắt cũ."),
            ("04_product_closeup", "Dệt hai lớp viền chắc chắn, phơi năm phút là khô ráo hoàn toàn, dùng siêu bền."),
            ("05_cta_final", "Combo mười miếng mười chín nghìn, năm mươi miếng chỉ sáu mươi lăm nghìn. Nhấn giỏ hàng đặt ngay nha!"),
        ],
    },
    {
        "id": "H02_INSTANT_WIPE_A",
        "archetype": "H02_INSTANT_WIPE",
        "tag_text": "TEST THỰC TẾ",
        "tag_color": (217, 119, 6),
        "hook_line1": "CHÀ 1 ĐƯỜNG SẠCH BONG!",
        "hook_line2": "ĐÁY NỒI CHÁY ĐEN CŨNG ĐI HẾT",
        "hook_style": "gold_fire",
        "prefer_hook_keywords": ["burnt_pan", "demo", "action"],
        "hook_slot_fallback": "02_action_demo",
        "voice": "vi-VN-HoaiMyNeural",
        "rate": "+17%",
        "pitch": "+4Hz",
        "beats": [
            ("01_hook_pain", "Nhìn kỹ nha, chà đúng một đường mà đáy nồi cháy đen sạch bong sáng loáng luôn!"),
            ("02_action_demo", "Khăn rửa bát lưới bạc đa năng đánh bay vết dầu mỡ bếp ga cực kỳ nhanh gọn."),
            ("03_proof_result", "Mặt lưới kim loại mềm mịn giúp cọ sạch vết bẩn cứng đầu mà không trầy xước chảo."),
            ("04_product_closeup", "Rửa xong chỉ cần xả dưới vòi nước, dầu mỡ tự trôi sạch không bám dính khăn."),
            ("05_cta_final", "Lấy ngay combo hai mươi miếng chỉ ba mươi tư nghìn dùng cả năm. Bấm giỏ hàng màu cam bên trái nhé!"),
        ],
    },
    {
        "id": "H02_INSTANT_WIPE_B",
        "archetype": "H02_INSTANT_WIPE",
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
            ("03_proof_result", "Lau bếp từ, bồn rửa hay đánh đáy nồi inox đều sáng bóng như mới mua luôn."),
            ("04_product_closeup", "Mỗi miếng kích thước hai mươi nhân hai mươi phân, bo viền kín không bung sợi."),
            ("05_cta_final", "Chỉ mười chín nghìn được hẳn mười miếng, hai mươi miếng ba mươi tư nghìn. Bấm giỏ hàng mua liền tay!"),
        ],
    },
    {
        "id": "H03_NONSTICK_TEST_A",
        "archetype": "H03_NONSTICK_TEST",
        "tag_text": "TEST CHỐNG XƯỚC",
        "tag_color": (16, 185, 129),
        "hook_line1": "CHẢO CHỐNG DÍNH 0 VẾT XƯỚC!",
        "hook_line2": "CỌ MẠNH VẪN AN TOÀN LỚP PHỦ",
        "hook_style": "emerald_proof",
        "prefer_hook_keywords": ["nonstick", "cobavuonnha", "daoxuanny"],
        "hook_slot_fallback": "02_action_demo",
        "voice": "vi-VN-HoaiMyNeural",
        "rate": "+15%",
        "pitch": "+1Hz",
        "beats": [
            ("01_hook_pain", "Chị em hay sợ cọ mạnh làm tróc chảo chống dính thì xem ngay bài test thực tế này!"),
            ("02_action_demo", "Chà trực tiếp khăn lưới bạc lên lòng chảo chống dính, dầu mỡ sạch trơn không một vết xước."),
            ("03_proof_result", "Khác hẳn búi sắt cứng, sợi lưới bạc dệt mịn vừa đủ ma sát sạch bẩn vừa bảo vệ nồi."),
            ("04_product_closeup", "Dùng rửa rau củ, chà vỏ khoai, lau bếp ga đều cực kỳ tiện lợi mỗi ngày."),
            ("05_cta_final", "Mười miếng chỉ mười chín nghìn, lấy hai mươi miếng ba mươi tư nghìn quá hời. Chốt ngay trong giỏ hàng nha!"),
        ],
    },
    {
        "id": "H03_NONSTICK_TEST_B",
        "archetype": "H03_NONSTICK_TEST",
        "tag_text": "BẢO VỆ NỒI",
        "tag_color": (5, 150, 105),
        "hook_line1": "CỌ MẠNH KHÔNG TRÓC CHẢO!",
        "hook_line2": "SỢI LƯỚI BẠC MỀM MỊN 2 LỚP",
        "hook_style": "emerald_proof",
        "prefer_hook_keywords": ["emtrang", "julieanne", "nonstick", "0maimai"],
        "hook_slot_fallback": "02_action_demo",
        "voice": "vi-VN-HoaiMyNeural",
        "rate": "+17%",
        "pitch": "-2Hz",
        "beats": [
            ("02_action_demo", "Chiếc chảo chống dính mấy trăm nghìn đừng dùng búi sắt chà cho hỏng lớp chống dính nhé."),
            ("02_action_demo", "Khăn rửa bát lưới bạc hai lớp này cọ sạch mảng bám cứng đầu mà mặt chảo vẫn láng mịn."),
            ("03_proof_result", "Không rỉ sét, không đứt vụn sợi thép rơi vào đồ ăn, an toàn cho cả gia đình."),
            ("04_product_closeup", "Nhìn kỹ từng mắt lưới đều tăm tắp, vắt nhẹ là ráo nước ngay tức thì."),
            ("05_cta_final", "Đang có deal hời mười miếng mười chín nghìn, hai mươi miếng ba mươi tư nghìn. Nhấn giỏ hàng đặt luôn nhé!"),
        ],
    },
    {
        "id": "H04_VS_CONTRAST_A",
        "archetype": "H04_VS_CONTRAST",
        "tag_text": "SO SÁNH THỰC TẾ",
        "tag_color": (37, 99, 235),
        "hook_line1": "BÚI SẮT CŨ vs LƯỚI BẠC MỚI",
        "hook_line2": "XƯỚC NỒI RỈ SÉT  ->  SẠCH BONG",
        "hook_style": "vs_split",
        "prefer_hook_keywords": ["thanhtuyen", "burnt_pan", "embethangtu"],
        "voice": "vi-VN-NamMinhNeural",
        "rate": "+16%",
        "pitch": "+2Hz",
        "beats": [
            ("01_hook_pain", "So sánh trực tiếp búi sắt cũ rỉ sét với khăn lưới bạc mới đang gây sốt gian bếp Việt."),
            ("02_action_demo", "Búi sắt làm xước chảo và bám cặn, còn khăn lưới bạc chà tới đâu sạch bóng tới đó."),
            ("03_proof_result", "Thử rửa chảo dầu mỡ nặng, chỉ cần chút nước rửa chén là sạch kin kít luôn."),
            ("04_product_closeup", "Rửa xong giũ nhẹ dưới vòi nước là sạch tinh tươm, không hề ám mùi hôi."),
            ("05_cta_final", "Giá tận kho mười miếng mười chín nghìn, hai mươi miếng ba mươi tư nghìn. Bấm giỏ hàng góc trái mua ngay!"),
        ],
    },
    {
        "id": "H04_VS_CONTRAST_B",
        "archetype": "H04_VS_CONTRAST",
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
            ("01_hook_pain", "Ai còn dùng miếng mút bọt biển nhớt dầu hôi rình thì đổi sang khăn lưới bạc ngay đi!"),
            ("02_action_demo", "Cầm gọn tay, cọ sạch nồi niêu xoong chảo lẫn mặt bếp kính cực kỳ nhẹ nhàng."),
            ("03_proof_result", "Không giữ nước bẩn, không mốc đen, giữ gian bếp lúc nào cũng sạch thơm."),
            ("04_product_closeup", "Mỗi lần mua hai mươi miếng thay dần cả năm tính ra chưa tới hai nghìn một chiếc."),
            ("05_cta_final", "Combo hai mươi miếng chỉ ba mươi tư nghìn, năm mươi miếng sáu mươi lăm nghìn. Nhấn giỏ hàng đặt ngay!"),
        ],
    },
    {
        "id": "H05_WATER_FLUSH_A",
        "archetype": "H05_WATER_FLUSH",
        "tag_text": "KHÔNG DÍNH DẦU",
        "tag_color": (2, 132, 199),
        "hook_line1": "XẢ NƯỚC TRÔI SẠCH DẦU 3 GIÂY!",
        "hook_line2": "KHÔNG BÁM NHỚT · KHÔNG HÔI MỐC",
        "hook_style": "aqua_clean",
        "prefer_hook_keywords": ["tap_rinse", "bbmmong", "geeann", "lobachi"],
        "hook_slot_fallback": "03_proof_result",
        "voice": "vi-VN-HoaiMyNeural",
        "rate": "+16%",
        "pitch": "+0Hz",
        "beats": [
            ("01_hook_pain", "Nhìn nước xả qua khăn lưới bạc nè, dầu mỡ trôi tuột sạch trơn chỉ trong ba giây!"),
            ("02_action_demo", "Rửa chảo chiên rán nhiều dầu mỡ xong khăn vẫn sạch bong, không dính nhớt tay."),
            ("03_proof_result", "Kết cấu lưới dệt hở giúp nước thoát cực nhanh, treo lên vài phút là khô ráo."),
            ("04_product_closeup", "Một chiếc khăn dùng thay cả búi sắt lẫn giẻ lau bếp, bền gấp nhiều lần mút thường."),
            ("05_cta_final", "Mười miếng chỉ mười chín nghìn, hai mươi miếng ba mươi tư nghìn đang freeship. Bấm giỏ hàng chốt liền nha!"),
        ],
    },
    {
        "id": "H05_WATER_FLUSH_B",
        "archetype": "H05_WATER_FLUSH",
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
            ("03_proof_result", "Rửa chảo chiên rán đầy dầu mỡ mà xả nhẹ nước lạnh khăn đã sạch tinh tươm như mới."),
            ("02_action_demo", "Khăn lưới bạc ánh kim chà sạch mảng bám cứng đầu mà không làm trầy mặt chảo."),
            ("03_proof_result", "Không tích nước, không có mùi hôi ẩm mốc khó chịu như khăn vải thông thường."),
            ("04_product_closeup", "Bo viền may kỹ, giặt vắt thoải mái không rách không xổ sợi."),
            ("05_cta_final", "Đặt ngay combo hai mươi miếng ba mươi tư nghìn hoặc năm mươi miếng sáu mươi lăm nghìn ở giỏ hàng góc trái!"),
        ],
    },
    {
        "id": "H06_VALUE_BOMB_A",
        "archetype": "H06_VALUE_BOMB",
        "tag_text": "DEAL SỐC 12.12",
        "tag_color": (225, 29, 72),
        "hook_line1": "19K = 10 MIẾNG DÙNG CẢ NĂM!",
        "hook_line2": "KHĂN LƯỚI BẠC 2 LỚP KHÔNG DÍNH DẦU",
        "hook_style": "price_bomb",
        "prefer_hook_keywords": ["chi_lan", "closeup", "stack", "demo"],
        "hook_slot_fallback": "04_product_closeup",
        "voice": "vi-VN-HoaiMyNeural",
        "rate": "+17%",
        "pitch": "+5Hz",
        "beats": [
            ("04_product_closeup", "Chỉ mười chín nghìn mà cầm nguyên xấp mười khăn rửa bát lưới bạc dùng cả năm chưa hết!"),
            ("02_action_demo", "Cọ xoong nồi cháy khét, chảo chống dính hay bếp ga bám dầu đều sạch bóng tức thì."),
            ("03_proof_result", "Không trầy xước chảo, không đâm tay, xả nước nhẹ là trôi sạch hết dầu mỡ."),
            ("04_product_closeup", "Ai mua thông minh chọn hẳn combo hai mươi miếng chỉ ba mươi tư nghìn, rẻ hơn ngoài chợ một nửa."),
            ("05_cta_final", "Hàng sẵn kho giao nhanh toàn quốc, bấm ngay giỏ hàng màu cam bên dưới để chốt đơn nhé!"),
        ],
    },
    {
        "id": "H06_VALUE_BOMB_B",
        "archetype": "H06_VALUE_BOMB",
        "tag_text": "GIÁ TẬN KHO",
        "tag_color": (190, 18, 60),
        "hook_line1": "CHỈ 1.7K/MIẾNG · 20 MIẾNG 34K!",
        "hook_line2": "MUA 1 LẦN THAY KHĂN SẠCH CẢ NĂM",
        "hook_style": "price_bomb",
        "prefer_hook_keywords": ["closeup", "demo", "nonstick", "burnt_pan"],
        "hook_slot_fallback": "04_product_closeup",
        "voice": "vi-VN-NamMinhNeural",
        "rate": "+16%",
        "pitch": "+0Hz",
        "beats": [
            ("04_product_closeup", "Tính ra chưa tới hai nghìn một miếng khăn rửa bát lưới bạc hai lớp cao cấp này luôn."),
            ("02_action_demo", "Đánh sạch vết cháy đáy nồi, dầu mỡ bếp ga chỉ trong vài giây mà không hại da tay."),
            ("03_proof_result", "Không bám dầu, không hôi ẩm mốc, cọ chảo chống dính hoàn toàn không trầy xước."),
            ("04_product_closeup", "Combo hai mươi miếng ba mươi tư nghìn, lấy năm mươi miếng chỉ sáu mươi lăm nghìn cực hời."),
            ("05_cta_final", "Ưu đãi có hạn, bấm giỏ hàng góc trái chọn combo hai mươi miếng cho tiết kiệm nha!"),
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


def scan_clean_shot_bank(shot_bank: Path) -> dict[str, list[dict]]:
    """Pre-screen ALL clips in shot_bank for brightness, contrast, motion energy, and opening dHash."""
    slots = ["01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot"]
    bank: dict[str, list[dict]] = {}
    for slot in slots:
        d = shot_bank / slot
        cands: list[dict] = []
        if not d.exists():
            bank[slot] = cands
            continue
        for mp4 in sorted(d.glob("*.mp4")):
            dur = probe_duration(mp4)
            if dur < 2.0:
                continue
            f1 = extract_frame_rgb(mp4, 0.15)
            f2 = extract_frame_rgb(mp4, min(0.75, dur * 0.4))
            f3 = extract_frame_rgb(mp4, min(1.5, dur * 0.65))
            if f1 is None or f2 is None:
                continue
            mean1 = float(f1.mean())
            std1 = float(f1.std())
            motion12 = float(np.abs(f2.astype(np.float32) - f1.astype(np.float32)).mean())
            motion23 = float(np.abs(f3.astype(np.float32) - f2.astype(np.float32)).mean()) if f3 is not None else motion12
            motion = max(motion12, motion23)
            # Hard reject blank white/black/washed-out clips!
            if std1 < 38.0 or mean1 < 44.0 or mean1 > 212.0:
                continue
            # Hard reject white rounded phone-frame / heavy black letterbox clips!
            left_edge, right_edge = f1[:, :6, :], f1[:, -6:, :]
            if (left_edge.mean() > 228 and left_edge.std() < 18 and right_edge.mean() > 228 and right_edge.std() < 18):
                continue
            if (left_edge.mean() < 18 and left_edge.std() < 10 and right_edge.mean() < 18 and right_edge.std() < 10):
                continue
            # Known watermark/PiP source clips spotted in visual audit
            if "tt_embethangtu15_7674232598733917460_ai_01_pain" in mp4.name:
                continue
            cands.append({
                "path": mp4,
                "name": mp4.name,
                "slot": slot,
                "dur": dur,
                "mean": round(mean1, 1),
                "std": round(std1, 1),
                "motion": round(motion, 1),
                "dhash": compute_dhash64(f1),
                "is_ai_hook": mp4.name.startswith("ai_hook_"),
            })
        # Rank highest visual motion + contrast first
        cands.sort(key=lambda c: (c["motion"] >= 7.0, c["motion"] * 1.4 + c["std"] * 0.4), reverse=True)
        bank[slot] = cands
        active_cnt = sum(1 for c in cands if c["motion"] >= 6.5)
        print(f"[SHOT_BANK] {slot:20s}: {len(cands):2d} clean ({active_cnt:2d} high-motion)", flush=True)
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


def render_hook_banner_png(spec: dict, out_png: Path, y_top: int = 104, slim: bool = False) -> None:
    """Render sleek 0-2.4s Vietnamese top-safe-zone hook banner (zero face/hand occlusion, zero emoji boxes!)."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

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


def render_final_promo_card_png(identity_png: Path, out_png: Path) -> None:
    """Render native TikTok Shop VN bottom-left promo card for FINAL 3.2 SECONDS ONLY (zero mid-video occlusion!)."""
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

    # Small red badge "DEAL 12.12 - FREESHIP"
    f_b = load_vn_font(16, bold=True)
    badge = "DEAL HOT · FREESHIP"
    bb = draw.textbbox((0, 0), badge, font=f_b)
    draw_rounded_box(draw, [rx, y0 + 18, rx + (bb[2] - bb[0]) + 18, y0 + 44], radius=10, fill=(254, 44, 85, 255))
    draw.text((rx + 9, y0 + 22), badge, font=f_b, fill=(255, 255, 255, 255))

    # Product title
    title = "Khăn Lưới Bạc Không Dính Dầu"
    f_t = fit_font_to_width(draw, title, rw, 22, 16, bold=True)
    draw.text((rx, y0 + 54), title, font=f_t, fill=(15, 23, 42, 255))

    # Exact live combo prices (H5=0 omitted!)
    p1 = "10 MIẾNG: 19.000đ"
    p2 = "20 MIẾNG: 34K  |  50 MIẾNG: 65K"
    f_p1 = fit_font_to_width(draw, p1, rw, 27, 20, bold=True)
    f_p2 = fit_font_to_width(draw, p2, rw, 19, 15, bold=True)
    draw.text((rx, y0 + 88), p1, font=f_p1, fill=(225, 29, 72, 255))
    draw.text((rx, y0 + 124), p2, font=f_p2, fill=(51, 65, 85, 255))

    # Vivid TikTok Shop orange CTA button
    btn_y0, btn_y1 = y0 + 158, y0 + 202
    draw_rounded_box(draw, [rx, btn_y0, x1 - 16, btn_y1], radius=14, fill=(249, 115, 22, 255))
    cta = "BẤM GIỎ HÀNG MUA NGAY >>"
    f_c = fit_font_to_width(draw, cta, (x1 - 16 - rx) - 18, 20, 15, bold=True)
    cb = draw.textbbox((0, 0), cta, font=f_c)
    draw.text((rx + ((x1 - 16 - rx) - (cb[2] - cb[0])) // 2, btn_y0 + (44 - (cb[3] - cb[1])) // 2 - 2), cta, font=f_c, fill=(255, 255, 255, 255))

    img.save(out_png)


def render_caption_pill_png(text: str, out_png: Path, y_center: int = 975) -> None:
    """Render clean 1-2 line lower-third Vietnamese caption pill (zero face/hand obstruction)."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Word wrap into max 2 crisp lines (~30 chars/line)
    words = text.strip().split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if len(cand) <= 32 or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > 2:
        # Merge into 2 balanced lines
        mid = len(words) // 2
        lines = [" ".join(words[:mid]), " ".join(words[mid:])]

    max_w = W - 120
    f = load_vn_font(27, bold=True)
    for ln in lines:
        f_try = fit_font_to_width(draw, ln, max_w, 27, 20, bold=True)
        if f_try.size < f.size:
            f = f_try

    lh = f.size + 10
    total_h = lh * len(lines) + 22
    max_lw = max((draw.textbbox((0, 0), ln, font=f)[2] - draw.textbbox((0, 0), ln, font=f)[0]) for ln in lines)
    box_w = min(W - 64, max_lw + 44)
    bx0 = (W - box_w) // 2
    by0 = y_center - total_h // 2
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
def select_clips_for_variant(
    spec: dict,
    bank: dict[str, list[dict]],
    blacklisted_names: set[str],
    used_hook_dhashes: list[int],
    round_idx: int,
    rng: random.Random,
) -> list[dict]:
    """Select 5 crisp, non-blacklisted, high-motion clips ensuring unique 0.15s opening thumbnail."""
    chosen: list[dict] = []
    used_in_this_video: set[str] = set()

    for b_idx, (slot, _text) in enumerate(spec["beats"]):
        # Final beat (CTA) uses best clean action/closeup/proof shot (never blank ending card)
        pool_slots = [slot]
        if b_idx == 0:
            fb = spec.get("hook_slot_fallback")
            if fb and fb not in pool_slots:
                pool_slots.append(fb)
            pool_slots += ["01_hook_pain", "02_action_demo", "03_proof_result"]
        elif slot == "05_cta_final":
            pool_slots = ["04_product_closeup", "03_proof_result", "02_action_demo"]
        else:
            pool_slots += ["02_action_demo", "03_proof_result", "04_product_closeup"]

        cands: list[dict] = []
        for ps in pool_slots:
            for c in bank.get(ps, []):
                if c["name"] in blacklisted_names or c["name"] in used_in_this_video:
                    continue
                if b_idx == 0 and c["motion"] < 6.5:
                    continue
                cands.append(c)
            if cands and b_idx > 0:
                break

        if not cands:
            # Relax motion threshold only if completely exhausted
            for ps in ["02_action_demo", "03_proof_result", "04_product_closeup", "01_hook_pain"]:
                for c in bank.get(ps, []):
                    if c["name"] not in blacklisted_names and c["name"] not in used_in_this_video:
                        cands.append(c)

        if b_idx == 0:
            # Enforce opening-frame dHash uniqueness (< 0.78) against already-approved hooks!
            unique_cands = [
                c for c in cands
                if all(dhash_similarity(c["dhash"], h) < 0.78 for h in used_hook_dhashes)
            ]
            if unique_cands:
                cands = unique_cands
            # Score by keyword affinity + motion + contrast (in Round 2+, boost highest motion!)
            kws = spec.get("prefer_hook_keywords") or []
            def _hook_score(c):
                kw_bonus = 25.0 if any(k.lower() in c["name"].lower() for k in kws) else 0.0
                ai_bonus = 10.0 if (c["is_ai_hook"] and round_idx == 1) else 0.0
                return kw_bonus + ai_bonus + c["motion"] * (1.8 + 0.5 * round_idx) + c["std"] * 0.35 + rng.uniform(0, 6)
            cands.sort(key=_hook_score, reverse=True)
            pick = cands[0]
        else:
            top_k = cands[: min(10, len(cands))]
            pick = rng.choice(top_k)

        chosen.append(pick)
        used_in_this_video.add(pick["name"])
    return chosen


def encode_video_clip_segment(
    src_mp4: Path,
    target_dur: float,
    out_mp4: Path,
    is_hook: bool = False,
    zoom_strength: float = 1.09,
    seed: int = 0,
) -> None:
    """Trim/loop & grade a single 720x1280@30fps segment; hook beat gets smooth punch-in zoom."""
    src_dur = max(1.0, probe_duration(src_mp4))
    # Start slightly into clip (0.12s) to skip any fade-in dark frame on source clips
    ss = 0.12 if src_dur > target_dur + 0.3 else 0.0

    # Mild anti-dup color/contrast pop (vibrant, sharp TikTok look)
    hue_shift = ((seed % 5) - 2) * 0.9
    eq_sat = 1.08 + (seed % 3) * 0.02
    eq_con = 1.04

    if is_hook:
        # Frame-exact, blazing-fast 0->target_dur punch-in zoom (zero duration drift, 10x faster than zoompan!)
        z_delta = max(0.05, zoom_strength - 1.0)
        vf = (
            f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
            f"scale='trunc(iw*(1+{z_delta:.3f}*min(t/{target_dur:.2f},1))/2)*2':"
            f"'trunc(ih*(1+{z_delta:.3f}*min(t/{target_dur:.2f},1))/2)*2':eval=frame,"
            f"crop={W}:{H}:'(iw-{W})/2':'(ih-{H})/2',"
            f"eq=contrast={eq_con:.2f}:saturation={eq_sat:.2f}:brightness=0.01,hue=h={hue_shift:.1f},"
            f"unsharp=3:3:0.5:3:3:0.0,format=yuv420p"
        )
    else:
        vf = (
            f"scale={W+16}:{H+28}:force_original_aspect_ratio=increase,crop={W}:{H},"
            f"fps={FPS},eq=contrast={eq_con:.2f}:saturation={eq_sat:.2f},hue=h={hue_shift:.1f},"
            f"unsharp=3:3:0.4:3:3:0.0,format=yuv420p"
        )

    in_args = ["-stream_loop", "-1"] if (src_dur - ss) < target_dur else []
    cmd_nv = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        *in_args, "-ss", f"{ss:.2f}", "-i", str(src_mp4),
        "-t", f"{target_dur:.3f}", "-vf", vf,
        "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20", "-r", str(FPS), "-an", str(out_mp4),
    ]
    r = subprocess.run(cmd_nv, capture_output=True)
    if r.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size < 10000:
        cmd_cpu = [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            *in_args, "-ss", f"{ss:.2f}", "-i", str(src_mp4),
            "-t", f"{target_dur:.3f}", "-vf", vf,
            "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-r", str(FPS), "-an", str(out_mp4),
        ]
        subprocess.run(cmd_cpu, check=True)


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
) -> dict:
    """Render one complete 13.5-16.5s elite TikTok ad with 0-2.4s hook + mid captions + final-3.2s promo card."""
    work = out_mp4.parent / f"_work_{spec['id']}_r{round_idx}_{uuid.uuid4().hex[:6]}"
    work.mkdir(parents=True, exist_ok=True)
    try:
        # 1) Synthesize tight, silence-trimmed Vietnamese voice beats
        beat_wavs: list[Path] = []
        beat_durs: list[float] = []
        beat_starts: list[float] = []
        cur_t = 0.0
        for idx, (_slot, text) in enumerate(spec["beats"]):
            wpath = work / f"vo_{idx}.wav"
            dur = synth_beat_voice(text, spec["voice"], spec["rate"], spec["pitch"], wpath)
            # Keep hook tight (2.2s..3.2s) and overall video crisp (13.5..17.5s)
            pad = 0.08 if idx == 0 else 0.12
            seg_dur = round(dur + pad, 3)
            if idx == 4:
                seg_dur = max(3.2, seg_dur)  # Ensure final promo card stays readable >= 3.2s
            beat_wavs.append(wpath)
            beat_starts.append(cur_t)
            beat_durs.append(seg_dur)
            cur_t += seg_dur

        total_dur = round(cur_t, 3)

        # 2) Render each video beat segment
        seg_mp4s: list[Path] = []
        for idx, (clip, seg_dur) in enumerate(zip(clips, beat_durs)):
            sp = work / f"seg_{idx}.mp4"
            encode_video_clip_segment(
                clip["path"],
                seg_dur,
                sp,
                is_hook=(idx == 0),
                zoom_strength=zoom_strength,
                seed=seed + idx,
            )
            seg_mp4s.append(sp)

        # Concat video segments cleanly
        concat_txt = work / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_mp4s), encoding="utf-8")
        base_vid = work / "base_video.mp4"
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
             "-i", str(concat_txt), "-c", "copy", str(base_vid)],
            check=True,
        )

        # Measure ACTUAL concatenated video duration so overlays & promo card align to the millisecond!
        actual_dur = probe_duration(base_vid)
        if actual_dur > 4.0:
            total_dur = round(actual_dur, 3)

        # 3) Assemble full voice track (aligned to exact beat_starts) + procedural BGM/SFX
        bgm_wav = work / "bgm_sfx.wav"
        generate_sfx_bgm_wav(total_dur, beat_starts, bgm_wav, seed=seed)

        af_inputs = []
        af_chains = []
        mix_labels = []
        for idx, (wpath, st) in enumerate(zip(beat_wavs, beat_starts)):
            af_inputs += ["-i", str(wpath)]
            ms = int(round(st * 1000))
            af_chains.append(f"[{idx}:a]adelay={ms}|{ms},volume=1.35[v{idx}]")
            mix_labels.append(f"[v{idx}]")
        bgm_idx = len(beat_wavs)
        af_inputs += ["-i", str(bgm_wav)]
        af_chains.append(f"[{bgm_idx}:a]volume=0.55[bgm]")
        mix_labels.append("[bgm]")
        af_chains.append(
            f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=longest:normalize=0,"
            f"atrim=0:{total_dur:.3f},alimiter=limit=0.92[aout]"
        )
        full_audio = work / "full_audio.m4a"
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *af_inputs,
             "-filter_complex", ";".join(af_chains), "-map", "[aout]",
             "-c:a", "aac", "-b:a", "160k", "-ar", "44100", str(full_audio)],
            check=True,
        )

        # 4) Render zero-occlusion RGBA PNG overlays:
        #    - Hook Banner (0.0 .. min(2.65s, beat_durs[0])) strictly in top safe zone
        #    - Mid-video caption pills (beats 1, 2, 3) strictly in lower-third safe zone
        #    - Final Promo & Price Card (last 3.2s ONLY) strictly in bottom-left safe zone
        hook_png = work / "ov_hook.png"
        render_hook_banner_png(spec, hook_png, y_top=y_hook_top, slim=slim_hook)

        promo_png = work / "ov_promo.png"
        render_final_promo_card_png(identity_png, promo_png)

        hook_end = round(min(2.65, beat_durs[0]), 2)
        # Anchor promo card strictly to Beat #5 start (final 3.5-4.5s CTA beat, guaranteed <= total_dur - 3.2s!)
        promo_start = round(max(hook_end + 1.0, min(beat_starts[4], total_dur - 3.35)), 2)

        cap_pngs: list[tuple[Path, float, float]] = []
        for idx in (1, 2, 3):
            cp = work / f"ov_cap_{idx}.png"
            render_caption_pill_png(spec["beats"][idx][1], cp, y_center=980)
            st = max(hook_end + 0.05, beat_starts[idx])
            en = min(promo_start - 0.08, beat_starts[idx] + beat_durs[idx] - 0.05)
            if en > st + 0.3:
                cap_pngs.append((cp, st, en))

        # Build FFmpeg overlay filter graph
        ov_inputs = ["-i", str(base_vid), "-i", str(full_audio), "-i", str(hook_png), "-i", str(promo_png)]
        for cp, _, _ in cap_pngs:
            ov_inputs += ["-i", str(cp)]

        fgraph = []
        last_v = "[0:v]"
        fgraph.append(f"{last_v}[2:v]overlay=0:0:enable='between(t,0,{hook_end:.2f})'[vh]")
        last_v = "[vh]"
        for k, (_cp, st, en) in enumerate(cap_pngs):
            in_i = 4 + k
            nxt = f"[vc{k}]"
            fgraph.append(f"{last_v}[{in_i}:v]overlay=0:0:enable='between(t,{st:.2f},{en:.2f})'{nxt}")
            last_v = nxt
        fgraph.append(f"{last_v}[3:v]overlay=0:0:enable='gte(t,{promo_start:.2f})'[vout]")

        cmd_final_nv = [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            *ov_inputs,
            "-filter_complex", ";".join(fgraph),
            "-map", "[vout]", "-map", "1:a",
            "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20", "-pix_fmt", "yuv420p",
            "-c:a", "copy", "-movflags", "+faststart", "-map_metadata", "-1",
            str(out_mp4),
        ]
        r = subprocess.run(cmd_final_nv, capture_output=True)
        if r.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size < 100000:
            cmd_final_cpu = [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                *ov_inputs,
                "-filter_complex", ";".join(fgraph),
                "-map", "[vout]", "-map", "1:a",
                "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
                "-c:a", "copy", "-movflags", "+faststart", "-map_metadata", "-1",
                str(out_mp4),
            ]
            subprocess.run(cmd_final_cpu, check=True)

        return {
            "total_dur": total_dur,
            "beat_starts": beat_starts,
            "beat_durs": beat_durs,
            "clips": [c["name"] for c in clips],
            "clip_slots": [c["slot"] for c in clips],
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
            "source": "wf17_hook_elite_studio",
            "archetype": rec["archetype"],
            "audit_score": rec["vlm"]["overall"],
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
    args = ap.parse_args()

    sku_dir = Path(args.sku_dir)
    shot_bank = sku_dir / "shot_bank"
    identity_png = sku_dir / "product_identity.png"
    out_dir = sku_dir / "elite_race2"
    sb_dir = out_dir / "storyboards"
    out_dir.mkdir(parents=True, exist_ok=True)
    sb_dir.mkdir(parents=True, exist_ok=True)

    print(f"[ELITE_STUDIO] Scanning shot bank: {shot_bank}", flush=True)
    bank = scan_clean_shot_bank(shot_bank)
    identity_img = Image.open(identity_png).convert("RGB")
    slicer = load_vlm_slicer()
    vlm_cfg = json.loads(AI_VISION_CFG.read_text(encoding="utf-8"))

    if args.only_slots.strip():
        want = {s.strip() for s in args.only_slots.split(",") if s.strip()}
        slots = [s for s in HOOK_ARCHETYPES if s["id"] in want]
    else:
        slots = HOOK_ARCHETYPES[: max(1, min(args.count, len(HOOK_ARCHETYPES)))]
    approved: list[dict] = []
    rejected_final: list[dict] = []
    global_blacklist: set[str] = set()
    approved_dhashes: list[int] = []
    t_start = time.time()

    for idx, spec in enumerate(slots, 1):
        print(f"\n=== [{idx}/{len(slots)}] {spec['id']} ({spec['archetype']}) ===", flush=True)
        rng = random.Random(20261209 + idx * 97)
        slot_blacklist: set[str] = set()
        history: list[dict] = []
        passed_rec = None

        # Adaptive visual params tuned across self-iteration rounds
        y_hook_top = 104
        slim_hook = False
        zoom_strength = 1.09

        for r_idx in range(1, args.max_rounds + 1):
            ts_tag = time.strftime("%Y%m%d_%H%M%S")
            out_mp4 = out_dir / f"elite_{spec['id'].lower()}_r{r_idx}_{ts_tag}.mp4"
            sb_jpg = sb_dir / f"sb_{spec['id'].lower()}_r{r_idx}.jpg"

            clips = select_clips_for_variant(
                spec,
                bank,
                global_blacklist | slot_blacklist,
                approved_dhashes,
                round_idx=r_idx,
                rng=rng,
            )
            t0 = time.time()
            meta = render_elite_video(
                spec,
                clips,
                identity_png,
                out_mp4,
                round_idx=r_idx,
                y_hook_top=y_hook_top,
                slim_hook=slim_hook,
                zoom_strength=zoom_strength,
                seed=idx * 31 + r_idx * 7,
            )
            render_sec = round(time.time() - t0, 1)

            # Gate A: Deterministic checks
            ga = evaluate_gate_a(out_mp4, approved_dhashes)
            sb_img, sb_ts = build_5frame_storyboard(out_mp4, sb_jpg)

            if not ga["pass"]:
                print(f"  [R{r_idx}] Render {render_sec}s -> GATE-A REJECT: {ga['fails']} (hook={clips[0]['name']})", flush=True)
                history.append({"round": r_idx, "file": out_mp4.name, "gate_a": ga, "vlm": None})
                # Blacklist weak/static opening clip & retry!
                slot_blacklist.add(clips[0]["name"])
                out_mp4.unlink(missing_ok=True)
                continue

            # Gate B: Strict Gemini Vision 5-Axis Critic
            gb = evaluate_gate_b_vlm(sb_img, identity_img, spec, slicer, vlm_cfg)
            print(
                f"  [R{r_idx}] Render {render_sec}s | GateA OK (m={ga['motion']}, db={ga['mean_db']}) | "
                f"VLM={gb['verdict']} overall={gb['overall']} "
                f"(hook={gb['hook_0_2s']} ctr={gb['ctr_cvr']} noOcc={gb['zero_occlusion']} "
                f"vn={gb['vn_text_clean']} prod={gb['product_match']}) bad={gb['bad_frames']} | {gb['reason_zh']}",
                flush=True,
            )
            history.append({
                "round": r_idx,
                "file": out_mp4.name,
                "storyboard": str(sb_jpg),
                "clips": meta["clips"],
                "gate_a": ga,
                "vlm": gb,
            })

            if gb["pass"]:
                passed_rec = {
                    "id": spec["id"],
                    "archetype": spec["archetype"],
                    "hook_line1": spec["hook_line1"],
                    "file": out_mp4.name,
                    "path": str(out_mp4),
                    "storyboard": str(sb_jpg),
                    "duration": meta["total_dur"],
                    "clips": meta["clips"],
                    "rounds_used": r_idx,
                    "gate_a": ga,
                    "vlm": gb,
                    "history": history,
                }
                approved_dhashes.append(ga["dhash"])
                break

            # --- SELF-ITERATION CORRECTION LOGIC ---
            out_mp4.unlink(missing_ok=True)
            bad_f = set(gb.get("bad_frames") or [])
            # Frame #1 or #2 bad -> blacklist hook clip (and globally if foreign text or product mismatch!)
            if (1 in bad_f or 2 in bad_f) or gb["hook_0_2s"] < 88:
                slot_blacklist.add(clips[0]["name"])
                if gb["vn_text_clean"] < 90 or gb["product_match"] < 90:
                    global_blacklist.add(clips[0]["name"])
                zoom_strength = min(1.13, zoom_strength + 0.02)
            # Frame #3 bad -> blacklist demo clip
            if 3 in bad_f:
                slot_blacklist.add(clips[1]["name"])
                if gb["vn_text_clean"] < 90 or gb["product_match"] < 90:
                    global_blacklist.add(clips[1]["name"])
            # Frame #4 bad -> blacklist proof/closeup clip
            if 4 in bad_f:
                slot_blacklist.add(clips[2]["name"])
                slot_blacklist.add(clips[3]["name"])
                if gb["vn_text_clean"] < 90 or gb["product_match"] < 90:
                    global_blacklist.add(clips[2]["name"])
            # Occlusion warning -> slim hook banner & raise it higher in top safe zone!
            if gb["zero_occlusion"] < 90:
                y_hook_top = 86
                slim_hook = True
            print(f"  [ITERATE -> R{r_idx+1}] Blacklisted {len(slot_blacklist)} slot / {len(global_blacklist)} global clips; slim={slim_hook}, zoom={zoom_strength:.2f} | hint={gb['fix_hint_zh']}", flush=True)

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
        v = rec["vlm"]
        print(f"  PASS [R{rec['rounds_used']}] {rec['id']:22s} | overall={v['overall']} hook={v['hook_0_2s']} ctr={v['ctr_cvr']} noOcc={v['zero_occlusion']} vn={v['vn_text_clean']} prod={v['product_match']} | {rec['file']}", flush=True)

    if args.enqueue_sku and approved:
        n_enq = enqueue_approved_videos(approved, args.enqueue_sku)
        print(f"[ENQUEUED] Added {n_enq} passing >=90pt elite videos to publish queue for SKU={args.enqueue_sku}!", flush=True)


if __name__ == "__main__":
    main()
