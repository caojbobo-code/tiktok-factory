#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V2 — #01B Bathroom Glass Limescale Magic Eraser (`bathroom_magic_eraser_vn`) Prototype V1 (For Boss Approval).

100% real verified hands-only Vietnamese home shots (ZERO AI plastic faces, ZERO forbidden plain white melamine sponges!):
  - Exact 5-layer block lock: dark/silver-grey emery faces + thin white bevel + bright teal EVA core
  - Flow: Crusty limescale hook (`P020_S01` + `V223_S01`) -> Glass shower door & stainless frame scrubbing (`V279_S03` + `V279_S04` + `V279_S05`)
    -> Kitchen faucet & rusted rail mirror-shine transformation (`V299_S01` + `V293_S03` + `V293_S04`) -> 5-layer unboxing & Combo 2-3pc CTA (`V293_S01` + `V299_S03`)!
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "video_factory_v2"))

import render_p14_3frameworks as r3  # noqa: E402
from bgm_mixer_v2 import mix_bgm_into_video, pick_bgm_track  # noqa: E402
from config import FFMPEG, OUT_FPS, VAULT_ROOT, load_truth  # noqa: E402
from step4_render_v2 import resolve_voice_persona  # noqa: E402
from step5_prepare_final_audit import build_audit_sheet_for_video, build_first3s_3fps_sheet  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
SKU = "bathroom_magic_eraser_vn"
SHOTS_DIR = VAULT_ROOT / "03_clean_shots" / SKU
PENDING_DIR = VAULT_ROOT / "04_pending_review" / SKU
AUD_ROOT = PENDING_DIR / "_audio_cache"
DESKTOP_DIR = Path.home() / "Desktop"
AUDIT_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\9924a821-a521-42d5-9969-3f90b0e9d2c9\final_audit_p01b_v1")


def main() -> int:
    vid_id = "P01B_PROTOTYPE_V1_NATIVE_GLASS_PROOF"
    PENDING_DIR.mkdir(parents=True, exist_ok=True)
    work_dir = PENDING_DIR / f"_work_{vid_id}"
    work_dir.mkdir(parents=True, exist_ok=True)
    aud_dir = AUD_ROOT / vid_id
    aud_dir.mkdir(parents=True, exist_ok=True)

    persona = resolve_voice_persona({"persona_id": "vn_saigon_mom"})
    beats_spec = [
        {
            "beat": 1, "max_dur": 6.6,
            "spoken_vi": "Kính phòng tắm mờ đục cặn canxi, vòi inox đóng mảng trắng lau nước thường không bao giờ ra đúng không mấy chị? Đừng mua hóa chất nồng nặc nữa, thử miếng mút nhám hai mặt này coi nè!",
            "clips": [
                (SHOTS_DIR / "P020_S01.mp4", 0.0),
                (SHOTS_DIR / "V223_S01.mp4", 0.0),
            ],
            "pill_bg": (14, 116, 144, 235),
            "overlays": [
                (0.0, 3.3, "Vòi inox & kính nhà tắm đóng cặn canxi mờ đục?", "TẨY CẶN CANXI KHÔNG HÓA CHẤT"),
                (3.3, 7.0, "Chỉ cần nhúng nước sạch chà nhẹ là bay!", None),
            ],
        },
        {
            "beat": 2, "max_dur": 7.6,
            "spoken_vi": "Chỉ cần nhúng nước sạch rồi chà nhẹ lên vách kính phòng tắm với khung inox, lớp cặn canxi bám lâu năm bật sạch trơn mà không hề làm trầy xước mặt kính.",
            "clips": [
                (SHOTS_DIR / "V279_S03.mp4", 0.0),
                (SHOTS_DIR / "V279_S04.mp4", 0.0),
                (SHOTS_DIR / "V279_S05.mp4", 0.0),
            ],
            "overlays": [
                (0.0, 3.8, "Nhúng nước sạch chà nhẹ · Bay sạch cặn vách kính", None),
                (3.8, 8.0, "Đánh bật cặn khung inox · Không trầy xước kính!", None),
            ],
        },
        {
            "beat": 3, "max_dur": 7.4,
            "spoken_vi": "Tới cả vòi nước nhà bếp hay thanh inox rỉ ố lâu ngày chà vài đường xong lau lại sáng bóng soi gương luôn! Khác hẳn mút trắng thường nha, miếng này hai mặt nhám mịn kẹp lõi xốp xanh êm tay lắm.",
            "clips": [
                (SHOTS_DIR / "V299_S01.mp4", 0.0),
                (SHOTS_DIR / "V293_S03.mp4", 0.0),
                (SHOTS_DIR / "V293_S04.mp4", 0.0),
            ],
            "overlays": [
                (0.0, 3.7, "Vòi bếp, thanh inox rỉ ố chà vài đường sáng bóng", None),
                (3.7, 7.8, "2 mặt nhám mịn · Lõi xốp xanh EVA cực êm tay!", None),
            ],
        },
        {
            "beat": 4, "max_dur": 5.8,
            "spoken_vi": "Một miếng nhỏ mà dọn sáng nguyên phòng tắm với gian bếp! Mấy chị lấy luôn combo hai hoặc ba miếng cho tiết kiệm, bấm giỏ hàng góc trái đang giảm -50% nha!",
            "clips": [
                (SHOTS_DIR / "V293_S01.mp4", 0.0),
                (SHOTS_DIR / "V299_S03.mp4", 0.0),
            ],
            "overlays": [
                (0.0, 2.9, "Combo 2-3 miếng dùng riêng bếp & nhà tắm", None),
                (2.9, 6.2, "Bấm giỏ hàng góc trái · Nhận ưu đãi -50%!", None),
            ],
        },
    ]

    seg_files: list[Path] = []
    tot_dur = 0.0
    total_shots = 0
    voice_eng = ""
    beat_logs = []

    for item in beats_spec:
        b = item["beat"]
        wp = aud_dir / f"beat_{b}.wav"
        dur, eng = r3.synth_fit_beat(item["spoken_vi"], persona, wp, item["max_dur"], is_hook=(b == 1), rhythm="MEDIUM")
        voice_eng = eng
        tot_dur += dur

        vtrack = work_dir / f"vtrack_{b}.mp4"
        rlogs = r3.build_realtime_relay(item["clips"], dur, vtrack, work_dir, f"b{b}")
        total_shots += len(rlogs)
        beat_logs.append({"beat": b, "dur": dur, "clips": rlogs})

        cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(vtrack)]
        pngs = []
        for o_idx, (t0, t1, sub_txt, pill_txt) in enumerate(item["overlays"], 1):
            t1_eff = min(t1, dur)
            pp = work_dir / f"b{b}_ov{o_idx}.png"
            r3.make_fullscreen_caption_png(sub_txt, pp, top_pill=pill_txt, pill_bg=item.get("pill_bg", (14, 116, 144, 235)))
            pngs.append((t0, t1_eff, pp))
            cmd.extend(["-loop", "1", "-t", f"{dur:.3f}", "-i", str(pp)])

        wav_idx = 1 + len(pngs)
        cmd.extend(["-i", str(wp)])
        fc = [f"[0:v]fps={OUT_FPS}[v0]"]
        cur = "[v0]"
        for o_idx, (t0, t1_eff, _) in enumerate(pngs, 1):
            nxt = f"[v{o_idx}]"
            fc.append(f"{cur}[{o_idx}:v]overlay=0:0:enable='between(t,{t0:.3f},{t1_eff:.3f})':format=auto{nxt}")
            cur = nxt
        fc.append(f"{cur}format=yuv420p[vout]")
        fc.append(f"[{wav_idx}:a]apad=whole_dur={dur:.3f},atrim=0:{dur:.3f}[aout]")

        seg_out = work_dir / f"seg_{b}.mp4"
        cmd.extend([
            "-filter_complex", ";".join(fc),
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
            "-t", f"{dur:.3f}", str(seg_out),
        ])
        subprocess.run(cmd, check=True)
        seg_files.append(seg_out)

    concat_txt = work_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_files), encoding="utf-8")
    voice_only = work_dir / f"{vid_id}_voice.mp4"
    subprocess.run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
        "-map_metadata", "-1", "-movflags", "+faststart", str(voice_only),
    ], check=True)

    track = pick_bgm_track(["home_soft"], recent_track_counts={})
    final_mp4 = PENDING_DIR / f"{vid_id}.mp4"
    bgm_info = mix_bgm_into_video(voice_only, Path(track["local_file"]), final_mp4, round(tot_dur, 2), track_meta=track)

    meta = {
        "video_id": vid_id,
        "sku": SKU,
        "framework": "F1_REAL_GLASS_LIMESCALE_PROOF",
        "template": "native_fullscreen",
        "total_dur_sec": round(tot_dur, 2),
        "shot_count": total_shots,
        "avg_shot_sec": round(tot_dur / max(1, total_shots), 2),
        "voice_id": voice_eng,
        "bgm": bgm_info,
        "title_vi": "Miếng mút nhám 2 mặt lõi xốp xanh tẩy cặn canxi kính & vòi inox nhà tắm chỉ bằng nước sạch #vesinh",
        "beats": beat_logs,
        "zero_plastic_face": True,
        "rendered_at_vn": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7"),
    }
    final_mp4.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.copy2(final_mp4, DESKTOP_DIR / f"{vid_id}.mp4")

    truth = load_truth(SKU)
    ref_jpg = Path(truth["ref_jpg"])
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    a6 = build_audit_sheet_for_video(final_mp4, ref_jpg, truth, AUDIT_DIR / f"{vid_id}_audit_6f.jpg")
    a3 = build_first3s_3fps_sheet(final_mp4, ref_jpg, truth, AUDIT_DIR / f"{vid_id}_first3s_9f.jpg")
    a1 = r3.build_1fps_grid(final_mp4, tot_dur, AUDIT_DIR / f"{vid_id}_1fps.jpg")
    print(json.dumps({**meta, "desktop": str(DESKTOP_DIR / f"{vid_id}.mp4"), "audit_6f": str(a6), "audit_3s": str(a3), "audit_1fps": str(a1)}, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
