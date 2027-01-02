#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V3.5 — Wave 3 Upgraded Kitchen & Home Trio (`#07`, `#01B`, `#14` × 3 = 9 Videos).

Built DIRECTLY from our live 2027-01-02 B-Shop Official Marketing API v1.3 Post-Mortem (`v35_iteration_rules.json`):
  1. Fixes the `2s -> 6s` cliff drop (`3.9% -> target >=12%`) via **3-Beat Progressive Reveal (`avg_shot = 4.6–5.6s`)**:
     - Beat 1 (`0.0–2.6s` / `0.0–3.8s`): High-shock visual contrast / parcel tear / comment hook
     - Beat 2 (`~2.6–9.5s`): SHARP second visual payoff / mirror shine / cascading ribbons (holds viewers past 6s!)
     - Beat 3 (`~9.5–16.5s`): 1:1 macro quality proof + crystal-clear `-50%` combo anchor!
  2. Launches our brand-new **Flagship Fusion Framework `W3_F8_ASMR_VOICE`**:
     - `0.0–2.6s` PURE 48kHz real physical ASMR (ZERO TTS — captures F6's #1 `22.7%–36.1%` 2s retention!)
     - `2.6s+` sharp visual progression + authentic conversational Vietnamese dry buyer voice (`0 BGM`)!
  3. Upgrades our #1 6s-retention framework `W3_F4_UNBOX_3BEAT` (`6s = 14.3%`) and native comment reply
     `W3_F1_CMT_3BEAT` to 3-shot progressive pacing (`0` duplicate shots per video, `100%` verified Pure-Muse bank!).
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
from vn_native_renderer_v3 import render_asmr_hook_plus_voice_video, render_native_ugc_video  # noqa: E402

AUDIT_ROOT = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\9924a821-a521-42d5-9969-3f90b0e9d2c9\final_audit_wave3_v35_kitchen3")


def _clean(sku: str, stem: str) -> Path:
    return VAULT_ROOT / "03_clean_shots" / sku / f"{stem}.mp4"


def _raw(sku: str, stem: str) -> Path:
    return VAULT_ROOT / "02_verified_raw" / sku / f"{stem}_xpMuse.mp4"


def build_wave3_specs() -> dict[str, list[dict]]:
    return {
        # ======================================================================
        # 1. #07 STAINLESS Y-PEELER (`peeler_stainless_y_vn`) — #1 Pure-Muse CTR (1.12%) & 2s (36.1%)!
        # ======================================================================
        "peeler_stainless_y_vn": [
            {
                "kind": "f8_asmr_voice",
                "vid_id": "P07_W3_F8_ASMR_VOICE",
                "persona_id": "vn_saigon_bestie",
                "title_vi": "Nghe tiếng gọt xoài xanh & khoai lang vỏ dày siêu giòn tai bằng dao bào inox nguyên khối 5.3cm — 2 cây 70K #nhabep",
                "hook_raw_clip": (_raw("peeler_stainless_y_vn", "MUSE_W2_PAIN"), 0.4, 2.6),
                "hook_price_tag": "Nghe tiếng gọt cực đã · Deal -50%",
                "hook_subtitle": None,
                "voice_beats": [
                    {
                        "beat": 2, "max_dur": 6.4,
                        "spoken_vi": "Trời ơi nghe đã tai chưa mấy chị! Đổi qua củ khoai lang vỏ dày cứng kéo một đường dải vỏ mỏng tang rớt xuống trơn tuột không hề khựng tay chút nào!",
                        "clips": [(_clean("peeler_stainless_y_vn", "MUSE_AI_02"), 0.5)],
                        "overlays": [(0.0, 3.2, "Lưỡi inox 5.3cm xoay ngọt · 0 kẹt lưỡi", None)],
                    },
                    {
                        "beat": 3, "max_dur": 6.4,
                        "spoken_vi": "Đúc inox nguyên khối xả nước hai giây sạch tinh, xài chục năm không gỉ. Một cây 42K, combo hai cây chỉ 70K ngay góc trái nha!",
                        "clips": [(_clean("peeler_stainless_y_vn", "MUSE_AI_04"), 0.5)],
                        "overlays": [(0.0, 2.9, "Xả nước 2 giây sạch bóng · Không gỉ sét", None), (3.1, 6.4, "1 cây 42K · Combo 2 cây 70K góc trái", None)],
                    },
                ],
            },
            {
                "kind": "ugc",
                "style_mode": "unboxing_proof",
                "vid_id": "P07_W3_F4_UNBOX_3BEAT",
                "persona_id": "vn_saigon_mom",
                "bgm_mood": "none",
                "title_vi": "3 giây bóc gói dao bào inox nguyên khối gọt thẳng cà rốt, dưa leo tới táo đỏ — vỏ mỏng như tờ giấy không hao thịt!",
                "beats": [
                    {
                        "beat": 1, "max_dur": 4.2,
                        "spoken_vi": "Bóc gói hai cây dao bào inox nguyên khối mới về là mình thử liền lên củ cà rốt nè!",
                        "clips": [(_clean("peeler_stainless_y_vn", "MUSE_W2_UNBOX"), 0.0)],
                        "overlays": [(0.0, 3.6, "Bóc gói test ngay inox đúc nguyên khối", False)],
                    },
                    {
                        "beat": 2, "max_dur": 6.0,
                        "spoken_vi": "Nhìn qua dưa leo với táo đỏ nè mấy bà, kéo nhẹ phát nào dải vỏ mỏng đều đẹp phát đó, không dập không hao tí thịt nào luôn!",
                        "clips": [(_clean("peeler_stainless_y_vn", "MUSE_AI_03"), 0.4)],
                        "overlays": [(0.0, 3.2, "Vỏ mỏng như giấy · Không hao thịt quả", False)],
                    },
                    {
                        "beat": 3, "max_dur": 5.6,
                        "spoken_vi": "Trái đu đủ xanh vỏ cứng cũng đi ngọt xớt! Mua combo hai cây chỉ 70K chia riêng rau củ với trái cây ngay góc trái nha!",
                        "clips": [(_clean("peeler_stainless_y_vn", "MUSE_AI_01"), 0.4)],
                        "overlays": [(0.0, 2.5, "Gọt đu đủ xanh vỏ cứng siêu mượt", False), (2.7, 5.6, "1 cây 42K · Combo 2 cây 70K góc trái", False)],
                    },
                ],
            },
            {
                "kind": "ugc",
                "style_mode": "comment_bubble",
                "vid_id": "P07_W3_F1_CMT_3BEAT",
                "persona_id": "vn_hanoi_reviewer",
                "bgm_mood": "none",
                "comment_user": "linhchi_kitchen",
                "avatar_rgb": (16, 185, 129),
                "comment_text": "Lưỡi dao bào này gọt xoài xanh với khoai có bị cùn hay gãy cán nhựa như ngoài chợ không?",
                "title_vi": "Trả lời chị em: Dao bào đúc thép nguyên khối 0 cán nhựa gọt liên hoàn xoài xanh, khoai củ tới rửa nước 2 giây #giadung",
                "beats": [
                    {
                        "beat": 1, "max_dur": 4.4,
                        "spoken_vi": "Làm gì có cán nhựa mà gãy đâu chị ơi! Đúc thép nguyên khối kéo xoài xanh vỏ dày ngọt lịm nè!",
                        "clips": [(_clean("peeler_stainless_y_vn", "MUSE_W2_PAIN"), 0.0)],
                        "overlays": [(0.0, 3.6, None, True)],
                    },
                    {
                        "beat": 2, "max_dur": 5.8,
                        "spoken_vi": "Đổi sang trái đu đủ xanh cứng ngắc lưỡi rộng năm phẩy ba xen vẫn lướt mượt ru không hề khựng lại một nhịp nào luôn!",
                        "clips": [(_clean("peeler_stainless_y_vn", "MUSE_AI_01"), 0.6)],
                        "overlays": [(0.0, 3.0, "Lưỡi bản rộng 5.3cm · Gọt siêu nhanh", False)],
                    },
                    {
                        "beat": 3, "max_dur": 5.6,
                        "spoken_vi": "Xả nước hai giây sạch trơn, cầm hai cây dày dặn cực đã. Combo hai cây đang sale -50% còn 70K ngay góc trái nhé!",
                        "clips": [(_clean("peeler_stainless_y_vn", "MUSE_AI_04"), 0.4)],
                        "overlays": [(0.0, 2.5, "Thép nguyên khối bền cả chục năm", False), (2.7, 5.6, "Combo 2 cây chỉ 70K · Giỏ hàng góc trái", False)],
                    },
                ],
            },
        ],

        # ======================================================================
        # 2. #01B BATHROOM MAGIC ERASER (`bathroom_magic_eraser_vn`) — 5 Orders Live & 2.47% Muse CTR!
        # ======================================================================
        "bathroom_magic_eraser_vn": [
            {
                "kind": "f8_asmr_voice",
                "vid_id": "P01B_W3_F8_ASMR_VOICE",
                "persona_id": "vn_husband_tester",
                "title_vi": "Nghe tiếng chà bay mảng cặn vôi trắng xóa trên sen tắm & vách kính nhà tắm chỉ bằng nước lã — 17.9K #donnhatam",
                "hook_raw_clip": (_raw("bathroom_magic_eraser_vn", "MUSE_W2_PAIN"), 2.0, 2.6),
                "hook_price_tag": "Chỉ dùng nước lã · 17.9K/miếng",
                "hook_subtitle": None,
                "voice_beats": [
                    {
                        "beat": 2, "max_dur": 6.4,
                        "spoken_vi": "Nhìn nửa ống sen vừa chà nước lã sáng soi gương luôn nè anh chị! Qua vách kính nhà tắm mờ cặn canxi cũng chà mấy đường trong veo tức thì không cần hóa chất!",
                        "clips": [(_clean("bathroom_magic_eraser_vn", "MUSE_AI_01"), 0.5)],
                        "overlays": [(0.0, 3.2, "0 hóa chất cay mắt · Kính trong veo liền", None)],
                    },
                    {
                        "beat": 3, "max_dur": 6.0,
                        "spoken_vi": "Cấu tạo năm lớp lõi xốp xanh dày dặn không bở nát, xài lại nhiều lần. Một miếng 17.9K, combo ba miếng chỉ 49K ngay góc trái nha!",
                        "clips": [(_clean("bathroom_magic_eraser_vn", "MUSE_AI_04"), 0.5)],
                        "overlays": [(0.0, 2.8, "Cấu tạo 5 lớp lõi xanh bền chắc", None), (3.0, 6.0, "1 miếng 17.9K · 3 miếng 49K góc trái", None)],
                    },
                ],
            },
            {
                "kind": "ugc",
                "style_mode": "unboxing_proof",
                "vid_id": "P01B_W3_F4_UNBOX_3BEAT",
                "persona_id": "vn_saigon_bestie",
                "bgm_mood": "none",
                "title_vi": "Khui gói 3 miếng mút nhám lõi xanh 49K test liền 3 vị trí: chân vòi, sen tắm trắng xóa & gương nhà tắm #unboxing",
                "beats": [
                    {
                        "beat": 1, "max_dur": 4.2,
                        "spoken_vi": "Bóc gói ba miếng mút nhám năm lớp lõi xanh là đem nhúng nước chà chân vòi thử liền nè!",
                        "clips": [(_clean("bathroom_magic_eraser_vn", "MUSE_W2_UNBOX"), 0.0)],
                        "overlays": [(0.0, 3.6, "Bóc gói 3 miếng lõi xanh · Nhúng nước test ngay", False)],
                    },
                    {
                        "beat": 2, "max_dur": 6.0,
                        "spoken_vi": "Đỉnh nhất là cây sen tắm đóng vôi trắng xóa lâu năm này mấy bà, chà nhẹ nửa bên dội nước cái sáng bóng như mới lắp luôn!",
                        "clips": [(_clean("bathroom_magic_eraser_vn", "MUSE_W2_PAIN"), 2.2)],
                        "overlays": [(0.0, 3.2, "Nửa chà nửa chưa · Sáng soi gương tức thì", False)],
                    },
                    {
                        "beat": 3, "max_dur": 5.6,
                        "spoken_vi": "Lau luôn gương đốm nước với thanh inox rỉ ố sáng tinh tươm! Một miếng 17.9K, combo ba miếng 49K ngay góc trái nha!",
                        "clips": [(_clean("bathroom_magic_eraser_vn", "MUSE_AI_03"), 0.5)],
                        "overlays": [(0.0, 2.5, "Sạch cả kính, gương & inox 0 trầy", False), (2.7, 5.6, "1 miếng 17.9K · Combo 3 miếng 49K góc trái", False)],
                    },
                ],
            },
            {
                "kind": "ugc",
                "style_mode": "comment_bubble",
                "vid_id": "P01B_W3_F1_CMT_3BEAT",
                "persona_id": "vn_saigon_mom",
                "bgm_mood": "none",
                "comment_user": "thanhtruc_house",
                "avatar_rgb": (14, 165, 233),
                "comment_text": "Miếng mút nhám này chỉ nhúng nước lã chà có sợ xước vòi inox với nhanh nát như mút trắng không chị?",
                "title_vi": "Test thật trên vòi rửa mặt & sen tắm cặn vôi: Mút nhám 5 lớp lõi xanh 0 xước inox, bóp nước không nát chỉ 17.9K",
                "beats": [
                    {
                        "beat": 1, "max_dur": 4.4,
                        "spoken_vi": "Không xước inox mà càng chà càng sáng bóng soi gương luôn em ơi, coi cái vòi này nè!",
                        "clips": [(_clean("bathroom_magic_eraser_vn", "MUSE_AI_02"), 0.8)],
                        "overlays": [(0.0, 3.6, None, True)],
                    },
                    {
                        "beat": 2, "max_dur": 5.8,
                        "spoken_vi": "Qua tới vách kính nhà tắm mờ cặn canxi lâu năm, chỉ cần nước sạch chà tròn mấy vòng là kính trong veo liền thấy rõ rệt!",
                        "clips": [(_clean("bathroom_magic_eraser_vn", "MUSE_AI_01"), 0.6)],
                        "overlays": [(0.0, 3.0, "Nhám mịn không xước kính · 0 mùi hóa chất", False)],
                    },
                    {
                        "beat": 3, "max_dur": 5.6,
                        "spoken_vi": "Lõi xốp xanh năm lớp đàn hồi cực dai không bở vụn như mút trắng rẻ. Chốt combo ba miếng 49K ngay góc trái nha!",
                        "clips": [(_clean("bathroom_magic_eraser_vn", "MUSE_AI_04"), 0.4)],
                        "overlays": [(0.0, 2.5, "Lõi xanh 5 lớp siêu dai · Tái sử dụng nhiều lần", False), (2.7, 5.6, "1 miếng 17.9K · Combo 3 miếng 49K góc trái", False)],
                    },
                ],
            },
        ],

        # ======================================================================
        # 3. #14 CREVICE BRUSH (`crevice_brush_vn`) — Only Self-Produced Order Winner (avg_shot 4s)!
        # ======================================================================
        "crevice_brush_vn": [
            {
                "kind": "f8_asmr_voice",
                "vid_id": "P14_W3_F8_ASMR_VOICE",
                "persona_id": "vn_husband_tester",
                "title_vi": "Nghe tiếng cọ sạch bong rãnh bồn rửa đen kịt & ray cửa kính mốc bẩn trong 5 giây — combo 5 cây 24.9K #donnha",
                "hook_raw_clip": (_raw("crevice_brush_vn", "MUSE_W2_PAIN"), 3.2, 2.6),
                "hook_price_tag": "Combo 5 cây chỉ 24.9K · ~5K/cây",
                "hook_subtitle": None,
                "voice_beats": [
                    {
                        "beat": 2, "max_dur": 6.4,
                        "spoken_vi": "Đã mắt chưa anh chị! Qua tới cái ray cửa trượt nhà tắm đóng mốc đen kịt, chà mấy đường dội ca nước sạch bóng như mới lắp luôn!",
                        "clips": [(_clean("crevice_brush_vn", "MUSE_AI_02"), 2.0)],
                        "overlays": [(0.0, 3.2, "Lông cứng nẹp hợp kim · Đánh bay mốc rãnh", None)],
                    },
                    {
                        "beat": 3, "max_dur": 6.0,
                        "spoken_vi": "Bản có thanh nẹp hợp kim bạc cực cứng, xả nước hai giây sạch tinh. Combo năm cây 24.9K, mười cây 49.9K ngay góc trái nha!",
                        "clips": [(_clean("crevice_brush_vn", "MUSE03_S01"), 0.4)],
                        "overlays": [(0.0, 2.8, "Nẹp hợp kim không cong gãy · Rửa 2 giây sạch", None), (3.0, 6.0, "Combo 5-10 cây 24.9K-49.9K góc trái", None)],
                    },
                ],
            },
            {
                "kind": "ugc",
                "style_mode": "unboxing_proof",
                "vid_id": "P14_W3_F4_UNBOX_3BEAT",
                "persona_id": "vn_saigon_bestie",
                "bgm_mood": "none",
                "title_vi": "Bóc gói combo 5 cây bàn chải khe 24.9K dọn 1 lèo 3 ổ bẩn: khe bếp ga, lưới hút mùi & chân vòi sen #unboxing",
                "beats": [
                    {
                        "beat": 1, "max_dur": 4.2,
                        "spoken_vi": "Bóc gói năm cây bàn chải khe có 24.9K mà nẹp hợp kim cứng ngắc luôn mấy bà ơi!",
                        "clips": [(_clean("crevice_brush_vn", "MUSE_W2_UNBOX"), 0.0)],
                        "overlays": [(0.0, 3.6, "Bóc gói 5 cây nẹp hợp kim · Chưa tới 5K/cây", False)],
                    },
                    {
                        "beat": 2, "max_dur": 6.0,
                        "spoken_vi": "Chà thẳng vô khe bếp ga đóng mỡ cháy đen kịt, hàng lông mảnh luồn sát đáy đánh bật hết mảng bám chỉ vài giây!",
                        "clips": [(_clean("crevice_brush_vn", "MUSE_AI_01"), 0.5)],
                        "overlays": [(0.0, 3.2, "Khe bếp ga mỡ cháy · Chà 5 giây sạch bong", False)],
                    },
                    {
                        "beat": 3, "max_dur": 5.6,
                        "spoken_vi": "Qua tới lưới lọc máy hút mùi bám dầu vàng cũng bay sạch trơn! Chốt combo năm đến mười cây chia khu bếp với nhà tắm ngay góc trái nha!",
                        "clips": [(_clean("crevice_brush_vn", "MUSE06_S01"), 0.4)],
                        "overlays": [(0.0, 2.5, "Sạch luôn lưới hút mùi & chân vòi sen", False), (2.7, 5.6, "Combo 5-10 cây 24.9K-49.9K góc trái", False)],
                    },
                ],
            },
            {
                "kind": "ugc",
                "style_mode": "comment_bubble",
                "vid_id": "P14_W3_F1_CMT_3BEAT",
                "persona_id": "vn_saigon_mom",
                "bgm_mood": "none",
                "comment_user": "quynhnhu_home",
                "avatar_rgb": (236, 72, 153),
                "comment_text": "Khe bồn rửa với ray cửa sổ đen kịt lau khăn không ra, cây bàn chải khe này cọ sạch thiệt không chị?",
                "title_vi": "Lau khăn không sạch đâu em ơi! Xem 3 góc thật cọ khe bồn rửa, ray cửa sổ & chân vòi bằng bàn chải khe 5K/cây",
                "beats": [
                    {
                        "beat": 1, "max_dur": 4.4,
                        "spoken_vi": "Lau khăn càng đẩy bẩn sâu vô kẽ thôi em, đưa bàn chải khe vô chà mấy phát bọt kéo sạch liền nè!",
                        "clips": [(_clean("crevice_brush_vn", "MUSE_W2_PAIN"), 1.0)],
                        "overlays": [(0.0, 3.6, None, True)],
                    },
                    {
                        "beat": 2, "max_dur": 5.8,
                        "spoken_vi": "Qua tới ray cửa sổ đóng bụi đen lâu năm, chà đi chà lại vài giây rồi dội nước là sáng tinh như mới lắp luôn!",
                        "clips": [(_clean("crevice_brush_vn", "MUSE02_S01"), 0.6)],
                        "overlays": [(0.0, 3.0, "Ray cửa sổ bụi đen · Chà xong sáng bóng", False)],
                    },
                    {
                        "beat": 3, "max_dur": 5.6,
                        "spoken_vi": "Khe chân vòi sen mốc rêu cũng sạch bong! Mua combo năm cây 24.9K hoặc mười cây 49.9K giảm -50% ngay góc trái nhé!",
                        "clips": [(_clean("crevice_brush_vn", "MUSE01_S01"), 0.4)],
                        "overlays": [(0.0, 2.5, "Phân khu bếp & nhà tắm siêu vệ sinh", False), (2.7, 5.6, "Combo 5-10 cây 24.9K-49.9K góc trái", False)],
                    },
                ],
            },
        ],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skus", default="peeler_stainless_y_vn,bathroom_magic_eraser_vn,crevice_brush_vn")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    want_skus = [s.strip() for s in args.skus.split(",") if s.strip()]
    all_specs = build_wave3_specs()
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
                print(f"[W3 {sku} {idx}/{len(specs)}] SKIP existing {vid_id}", flush=True)
                audit_sheets.append(a6)
                continue

            if sp["kind"] == "f8_asmr_voice":
                print(f"\n>>> [W3 V3.5 {sku} {idx}/{len(specs)}] Rendering F8 ASMR+Voice {vid_id} ({sp['persona_id']})...", flush=True)
                res = render_asmr_hook_plus_voice_video(
                    sku=sku,
                    vid_id=vid_id,
                    persona_id=sp["persona_id"],
                    title_vi=sp["title_vi"],
                    hook_raw_clip=sp["hook_raw_clip"],
                    hook_price_tag=sp.get("hook_price_tag"),
                    hook_subtitle=sp.get("hook_subtitle"),
                    voice_beats=sp["voice_beats"],
                    audit_dir=sku_audit_dir,
                    bgm_used_counts=bgm_counts,
                )
            else:
                print(f"\n>>> [W3 V3.5 {sku} {idx}/{len(specs)}] Rendering 3-Beat {vid_id} ({sp['style_mode']} · {sp['persona_id']})...", flush=True)
                res = render_native_ugc_video(
                    sku=sku,
                    vid_id=vid_id,
                    style_mode=sp["style_mode"],
                    persona_id=sp["persona_id"],
                    title_vi=sp["title_vi"],
                    beats_spec=sp["beats"],
                    audit_dir=sku_audit_dir,
                    bgm_mood=sp.get("bgm_mood", "none"),
                    bgm_used_counts=bgm_counts,
                    comment_user=sp.get("comment_user"),
                    comment_text=sp.get("comment_text"),
                    avatar_rgb=sp.get("avatar_rgb", (59, 130, 246)),
                    copy_desktop=False,
                )
            results.append(res)
            audit_sheets.append(Path(res["audit_6f"]))
            print(
                f"  [DONE ✅] {vid_id}: {res['total_dur_sec']}s | shots={res['shot_count']} | avg_shot={res['avg_shot_sec']}s | audio={res['bgm'].get('mode')}",
                flush=True,
            )

        if audit_sheets:
            build_batch_contact_overview(audit_sheets, sku_audit_dir / f"{sku}_wave3_v35_overview.jpg")
        (sku_audit_dir / f"{sku}_wave3_v35_manifest.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"=== [W3 V3.5 {sku}] ALL {len(specs)} VIDEOS READY FOR RULE #9 AUDIT ===", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
