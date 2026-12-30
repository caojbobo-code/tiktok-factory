#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V2 — #07 Stainless Unibody Y-Peeler (`peeler_stainless_y_vn`) First Prototype V1 (For Boss Approval).

Built with 100% real verified shots (ZERO AI plastic faces, ZERO quarantined 'KICHIN' logo clips),
VN 1,209-video viral DNA (real-time vegetable peeling proof across squash, ridged luffa, carrot ribbons,
potatoes + translucent thin-peel close-up proof + authentic Vietnamese kitchen context),
Gemini 3.8 VN native voice, and CC BY 4.0 ducked BGM (-14 dB).

Delivered directly to Boss's Desktop for first-edition review before scaling #07 to 20 videos!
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
from config import FFMPEG, OUT_FPS, OUT_H, OUT_W, VAULT_ROOT, load_truth  # noqa: E402
from step4_render_v2 import resolve_voice_persona  # noqa: E402
from step5_prepare_final_audit import build_audit_sheet_for_video, build_first3s_3fps_sheet  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
SKU = "peeler_stainless_y_vn"
SHOTS_DIR = VAULT_ROOT / "03_clean_shots" / SKU
PENDING_DIR = VAULT_ROOT / "04_pending_review" / SKU
AUD_ROOT = PENDING_DIR / "_audio_cache"
DESKTOP_DIR = Path.home() / "Desktop"
AUDIT_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\9924a821-a521-42d5-9969-3f90b0e9d2c9\final_audit_p07_v1")


def main() -> int:
    vid_id = "P07_PROTOTYPE_V1_NATIVE_PROOF"
    PENDING_DIR.mkdir(parents=True, exist_ok=True)
    work_dir = PENDING_DIR / f"_work_{vid_id}"
    work_dir.mkdir(parents=True, exist_ok=True)
    aud_dir = AUD_ROOT / vid_id
    aud_dir.mkdir(parents=True, exist_ok=True)

    persona = resolve_voice_persona({"persona_id": "vn_saigon_mom"})
    beats_spec = [
        {
            "beat": 1, "max_dur": 6.8,
            "spoken_vi": "Gọt vỏ bí xanh, mướp khía mà gặp dao cùn cứ bị khựng tay, dày vỏ phí cả nửa trái đúng không mấy chị? Đổi sang cây bào inox đúc nguyên khối này coi sướng tay cỡ nào nè!",
            "clips": [
                (SHOTS_DIR / "V001_S01.mp4", 0.0),
                (SHOTS_DIR / "V001_S06.mp4", 0.0),
            ],
            "pill_bg": (220, 38, 38, 235),
            "overlays": [
                (0.0, 3.4, "Dao cũ gọt bí, mướp bị khựng tay dày vỏ?", "DAO BÀO INOX ĐÚC NGUYÊN KHỐI"),
                (3.4, 7.2, "Lưỡi xoay 5.3cm kéo 1 đường mượt tới cuối!", None),
            ],
        },
        {
            "beat": 2, "max_dur": 7.6,
            "spoken_vi": "Nhìn cà rốt với bí đỏ vỏ cứng nè, đẩy nhẹ là vỏ cuốn dải đều tăm tắp, mỏng dính nhìn xuyên sáng luôn chứ không hề phạm vào thịt rau củ.",
            "clips": [
                (SHOTS_DIR / "V001_S07.mp4", 0.0),
                (SHOTS_DIR / "V001_S08.mp4", 0.0),
                (SHOTS_DIR / "V056_S05.mp4", 0.0),
            ],
            "overlays": [
                (0.0, 3.8, "Kéo nhẹ ra dải vỏ mỏng tang nhìn xuyên sáng!", None),
                (3.8, 8.0, "Gọt cực nhanh không phạm thịt rau củ", None),
            ],
        },
        {
            "beat": 3, "max_dur": 7.2,
            "spoken_vi": "Từ khoai tây, cà rốt tới bí đỏ cứng đầu cỡ nào cũng xử lý trong chớp mắt! Inox nguyên khối dày dặn không lo gỉ sét, không bị lỏng cán nhựa như hàng chợ.",
            "clips": [
                (SHOTS_DIR / "V001_S09.mp4", 0.0),
                (SHOTS_DIR / "V056_S02.mp4", 0.0),
                (SHOTS_DIR / "V056_S07.mp4", 0.0),
            ],
            "overlays": [
                (0.0, 3.6, "Bào khoai tây, cà rốt mượt ru!", None),
                (3.6, 7.6, "Inox đúc nguyên khối · Không gỉ, không gãy cán", None),
            ],
        },
        {
            "beat": 4, "max_dur": 6.0,
            "spoken_vi": "Cả gian bếp chỉ cần hai cây chia riêng gọt rau củ với trái cây là chuẩn bài luôn! Bấm giỏ hàng góc trái chốt combo hai cây đang ưu đãi -50% nha mấy chị!",
            "clips": [
                (SHOTS_DIR / "V001_S05.mp4", 0.0),
                (SHOTS_DIR / "V001_S02.mp4", 0.0),
            ],
            "overlays": [
                (0.0, 3.0, "Combo 2 cây chia riêng rau củ & trái cây", None),
                (3.0, 6.4, "Bấm giỏ hàng góc trái · Nhận ưu đãi -50%!", None),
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
            r3.make_fullscreen_caption_png(sub_txt, pp, top_pill=pill_txt, pill_bg=item.get("pill_bg", (220, 38, 38, 235)))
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
        "framework": "F1_REAL_KITCHEN_RAZOR_PROOF",
        "template": "native_fullscreen",
        "total_dur_sec": round(tot_dur, 2),
        "shot_count": total_shots,
        "avg_shot_sec": round(tot_dur / max(1, total_shots), 2),
        "voice_id": voice_eng,
        "bgm": bgm_info,
        "title_vi": "Dao bào rau củ inox đúc nguyên khối bản rộng 5.3cm — gọt bí, mướp, cà rốt mỏng tang không phạm thịt #giadung",
        "beats": beat_logs,
        "zero_plastic_face": True,
        "zero_brand_logo": True,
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
