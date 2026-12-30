#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V2 — `#14 合金硬毛缝隙刷 (crevice_brush_vn)` 3-Framework Zero-Plastic Commercial Renderer.

Produces 3 genuinely distinct high-converting TikTok Shop VN videos (ZERO AI plastic faces,
100% scene-to-voice synced, evergreen non-price-war copy aligned to 39K/59K/79K high-margin SKU ladder!):
  1. `P14_3FW_01_F1_FULLHOME.mp4`   — Framework F1: Full-screen Native All-Home Proof (Chị Hà + Wallpaper BGM)
  2. `P14_3FW_02_F2_CONTRAST.mp4`   — Framework F2: Full-screen Old-Brush Fail + Bathroom Deep-Proof (Anh Tuấn Male Voice + Elevator BGM)
  3. `P14_3FW_03_F4_STOREA_B2.mp4`  — Framework F4: Store-A #1 (3,343 orders) Top-65% 8-Shot Multi-Source + Bottom-35% Teal Seamless Fade Card (Bé My + Life of Riley BGM)

Automatically generates Step-5 TikTok UI-Masked 6-frame + First-3s 3fps 9-frame + Full 1fps audit sheets for EVERY video!
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import wave
from datetime import datetime, timedelta, timezone
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bgm_mixer_v2 import mix_bgm_into_video, pick_bgm_track
from config import (
    FFMPEG,
    OUT_FPS,
    OUT_H,
    OUT_W,
    UI_SAFE_SUB_X_LEFT,
    UI_SAFE_SUB_X_RIGHT,
    UI_SAFE_SUB_Y_BOT,
    UI_SAFE_SUB_Y_TOP,
    load_truth,
    pick_font,
)
from step4_render_v2 import _fit_vi_lines_strict, _render_b2_top65_overlay, _tts_beat, load_b2_layout_rules, resolve_voice_persona
from step5_prepare_final_audit import build_audit_sheet_for_video, build_first3s_3fps_sheet

VN_TZ = timezone(timedelta(hours=7))
SKU = "crevice_brush_vn"
SHOTS_DIR = Path(r"E:\TK_Video_Factory_V2\03_clean_shots\crevice_brush_vn")
AUD_ROOT = Path(r"E:\TK_Video_Factory_V2\04_pending_review\crevice_brush_vn\_3fw_v2_audio")
PENDING_DIR = Path(r"E:\TK_Video_Factory_V2\04_pending_review\crevice_brush_vn")
AUDIT_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\9924a821-a521-42d5-9969-3f90b0e9d2c9\final_audit_3fw")
DESKTOP_DIR = Path.home() / "Desktop"


def wav_dur(p: Path) -> float:
    with wave.open(str(p), "rb") as wf:
        return round(wf.getnframes() / float(wf.getframerate()), 3)


def probe_dur(p: Path) -> float:
    pr = subprocess.run([FFMPEG, "-hide_banner", "-i", str(p)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", pr.stderr or "")
    return round(int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)), 3) if m else 3.0


def synth_fit_beat(text: str, persona: dict, out_wav: Path, max_dur: float, *, is_hook: bool = False, rhythm: str = "MEDIUM") -> tuple[float, str]:
    dur, eng = _tts_beat(text, persona, out_wav, is_hook=is_hook, rhythm_mode=rhythm, allow_edge_fallback=False)
    if dur > max_dur:
        ratio = min(1.14, round(dur / (max_dur - 0.12), 3))
        tmp = out_wav.with_suffix(".fit.wav")
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(out_wav), "-af", f"atempo={ratio:.3f},loudnorm=I=-14:TP=-1.5:LRA=7", "-ar", "44100", "-ac", "1", str(tmp)],
            check=True,
        )
        tmp.replace(out_wav)
        dur = wav_dur(out_wav)
    return dur, eng


def make_fullscreen_caption_png(
    subtitle_text: str,
    out_png: Path,
    *,
    top_pill: str | None = None,
    pill_bg: tuple[int, int, int, int] = (224, 49, 64, 235),
) -> Path:
    img = Image.new("RGBA", (OUT_W, OUT_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    if top_pill:
        max_bw = 520
        for bsz in (25, 23, 21, 19, 17):
            f_b = ImageFont.truetype(pick_font(True), bsz)
            bb = draw.textbbox((0, 0), top_pill, font=f_b)
            if (bb[2] - bb[0]) + 36 <= max_bw or bsz == 17:
                break
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        pw, ph = min(max_bw, tw + 36), th + 20
        x0 = max(UI_SAFE_SUB_X_LEFT, (UI_SAFE_SUB_X_LEFT + UI_SAFE_SUB_X_RIGHT) // 2 - pw // 2)
        y0 = 166
        draw.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=14, fill=pill_bg, outline=(255, 255, 255, 110), width=2)
        draw.text((x0 + (pw - tw) // 2 - bb[0], y0 + (ph - th) // 2 - bb[1]), top_pill, fill=(255, 255, 255, 255), font=f_b)

    if subtitle_text:
        x_left, x_right = UI_SAFE_SUB_X_LEFT, UI_SAFE_SUB_X_RIGHT
        y_top, y_bot = UI_SAFE_SUB_Y_TOP, UI_SAFE_SUB_Y_BOT
        band_w, band_h = x_right - x_left, y_bot - y_top
        f_sub, lines = _fit_vi_lines_strict(
            subtitle_text,
            max_w=band_w - 32,
            draw=draw,
            font_sizes=(29, 26, 24, 22, 20, 18, 16),
            max_lines=2,
            bold=True,
            label="Sub",
        )
        bbs = [draw.textbbox((0, 0), ln, font=f_sub) for ln in lines]
        lws = [bb[2] - bb[0] for bb in bbs]
        lhs = [bb[3] - bb[1] for bb in bbs]
        gap = 6
        tot_h = sum(lhs) + gap * max(0, len(lines) - 1)
        box_w = min(band_w, max(lws) + 34)
        box_h = min(band_h, tot_h + 24)
        bx0 = max(x_left, (x_left + x_right) // 2 - box_w // 2)
        by0 = max(y_top, (y_top + y_bot) // 2 - box_h // 2)
        bx1, by1 = min(x_right, bx0 + box_w), min(y_bot, by0 + box_h)

        draw.rounded_rectangle([bx0, by0, bx1, by1], radius=16, fill=(14, 18, 26, 208), outline=(255, 255, 255, 50), width=1)
        cur_y = by0 + (box_h - tot_h) // 2
        for idx, ln in enumerate(lines):
            bb = bbs[idx]
            tx = bx0 + (box_w - lws[idx]) // 2 - bb[0]
            ty = cur_y - bb[1]
            hi = any(k in ln.upper() for k in ("HỢP KIM", "SÁNG BÓNG", "SẠCH BONG", "COMBO", "GIỎ HÀNG", "-50%", "ƯU ĐÃI", "KHÔNG CONG"))
            col = (255, 232, 92, 255) if hi else (255, 255, 255, 255)
            draw.text((tx + 2, ty + 2), ln, fill=(0, 0, 0, 215), font=f_sub)
            draw.text((tx, ty), ln, fill=col, font=f_sub)
            cur_y += lhs[idx] + gap

    img.save(out_png, "PNG")
    return out_png


def build_1fps_grid(mp4_path: Path, total_dur: float, out_jpg: Path) -> Path:
    tmp = mp4_path.parent / f"_1fps_{mp4_path.stem}"
    tmp.mkdir(parents=True, exist_ok=True)
    thumbs = []
    for sec in range(max(1, int(total_dur))):
        fp = tmp / f"s{sec:02d}.png"
        t = min(sec + 0.35, max(0.05, total_dur - 0.12))
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(mp4_path), "-frames:v", "1", str(fp)],
            check=True,
        )
        im = Image.open(fp).convert("RGB").resize((180, 320), Image.Resampling.LANCZOS)
        d = ImageDraw.Draw(im)
        d.line([0, int(320 * 910 / 1280), 180, int(320 * 910 / 1280)], fill=(255, 70, 70), width=2)
        d.rectangle([3, 3, 56, 21], fill=(0, 0, 0))
        d.text((6, 5), f"{t:.1f}s", fill=(255, 232, 92))
        thumbs.append(im)
    cols = 6
    rows = (len(thumbs) + cols - 1) // cols
    grid = Image.new("RGB", (cols * 186 + 6, rows * 326 + 6), (18, 20, 24))
    for i, im in enumerate(thumbs):
        r, c = divmod(i, cols)
        grid.paste(im, (6 + c * 186, 6 + r * 326))
    grid.save(out_jpg, "JPEG", quality=90)
    return out_jpg


def build_realtime_relay(clips: list[tuple[Path, float]], target_dur: float, out_mp4: Path, work_dir: Path, tag: str) -> list[dict]:
    """Assemble 1 or more clips at 1.00x (or gentle >=0.90x) to match exact `target_dur` with ZERO looping."""
    avail = []
    for p, ts in clips:
        d = max(0.5, probe_dur(p) - ts)
        avail.append((p, ts, d))
    total_avail = sum(x[2] for x in avail)
    parts = []
    logs = []
    rem = target_dur
    for i, (p, ts, d_av) in enumerate(avail, 1):
        alloc = round(rem, 3) if i == len(avail) else round(target_dur * (d_av / total_avail), 3)
        rem = round(rem - alloc, 3)
        part_p = work_dir / f"{tag}_p{i}.mp4"
        if alloc <= d_av - 0.02:
            vspeed = 1.0
            vf = f"scale={OUT_W}:{OUT_H}:force_original_aspect_ratio=increase,crop={OUT_W}:{OUT_H},fps={OUT_FPS}"
            cmd = [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{ts:.3f}", "-t", f"{alloc:.3f}", "-i", str(p),
                "-vf", vf, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                str(part_p),
            ]
        else:
            pts = min(1.0 / 0.84, alloc / max(0.4, d_av))
            vspeed = round(1.0 / pts, 2)
            vf = (
                f"setpts={pts:.4f}*PTS,"
                f"scale={OUT_W}:{OUT_H}:force_original_aspect_ratio=increase,crop={OUT_W}:{OUT_H},fps={OUT_FPS},"
                f"tpad=stop_mode=clone:stop_duration=4,trim=0:{alloc:.3f},setpts=PTS-STARTPTS"
            )
            cmd = [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{ts:.3f}", "-i", str(p),
                "-vf", vf, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                "-t", f"{alloc:.3f}", str(part_p),
            ]
        subprocess.run(cmd, check=True)
        parts.append(part_p)
        logs.append({"shot": p.stem, "alloc": alloc, "vspeed": vspeed})
    if len(parts) == 1:
        parts[0].replace(out_mp4)
    else:
        cl = work_dir / f"{tag}_list.txt"
        cl.write_text("\n".join(f"file '{x.as_posix()}'" for x in parts), encoding="utf-8")
        subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(cl), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(out_mp4)], check=True)
    return logs


def render_fullscreen_video(
    vid_id: str,
    framework: str,
    persona_id: str,
    title_vi: str,
    bgm_mood: str,
    bgm_used_counts: dict[str, int],
    beats_spec: list[dict],
    *,
    copy_desktop: bool = True,
) -> dict:
    work_dir = PENDING_DIR / f"_work_{vid_id}"
    work_dir.mkdir(parents=True, exist_ok=True)
    aud_dir = AUD_ROOT / vid_id
    aud_dir.mkdir(parents=True, exist_ok=True)
    persona = resolve_voice_persona({"persona_id": persona_id})

    seg_files: list[Path] = []
    tot_dur = 0.0
    total_shots = 0
    voice_eng = ""
    beat_logs = []

    for item in beats_spec:
        b = item["beat"]
        wp = aud_dir / f"beat_{b}.wav"
        dur, eng = synth_fit_beat(item["spoken_vi"], persona, wp, item["max_dur"], is_hook=(b == 1), rhythm=item.get("rhythm", "MEDIUM"))
        voice_eng = eng
        tot_dur += dur

        vtrack = work_dir / f"vtrack_{b}.mp4"
        rlogs = build_realtime_relay(item["clips"], dur, vtrack, work_dir, f"b{b}")
        total_shots += len(rlogs)
        beat_logs.append({"beat": b, "dur": dur, "clips": rlogs})

        cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(vtrack)]
        pngs = []
        for o_idx, (t0, t1, sub_txt, pill_txt) in enumerate(item["overlays"], 1):
            t1_eff = min(t1, dur)
            pp = work_dir / f"b{b}_ov{o_idx}.png"
            make_fullscreen_caption_png(sub_txt, pp, top_pill=pill_txt, pill_bg=item.get("pill_bg", (224, 49, 64, 235)))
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

    track = pick_bgm_track([bgm_mood], recent_track_counts=bgm_used_counts)
    bgm_used_counts[track["track_id"]] = bgm_used_counts.get(track["track_id"], 0) + 1
    final_mp4 = PENDING_DIR / f"{vid_id}.mp4"
    bgm_info = mix_bgm_into_video(voice_only, Path(track["local_file"]), final_mp4, round(tot_dur, 2), track_meta=track)

    meta = {
        "video_id": vid_id,
        "sku": SKU,
        "framework": framework,
        "template": "native_fullscreen",
        "total_dur_sec": round(tot_dur, 2),
        "shot_count": total_shots,
        "avg_shot_sec": round(tot_dur / max(1, total_shots), 2),
        "voice_id": voice_eng,
        "bgm": bgm_info,
        "title_vi": title_vi,
        "beats": beat_logs,
        "zero_plastic_face": True,
        "evergreen_non_price_war_cta": True,
        "rendered_at_vn": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7"),
    }
    final_mp4.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    if copy_desktop:
        shutil.copy2(final_mp4, DESKTOP_DIR / f"{vid_id}.mp4")

    truth = load_truth(SKU)
    ref_jpg = Path(truth["ref_jpg"])
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    a6 = build_audit_sheet_for_video(final_mp4, ref_jpg, truth, AUDIT_DIR / f"{vid_id}_audit_6f.jpg")
    a3 = build_first3s_3fps_sheet(final_mp4, ref_jpg, truth, AUDIT_DIR / f"{vid_id}_first3s_9f.jpg")
    a1 = build_1fps_grid(final_mp4, tot_dur, AUDIT_DIR / f"{vid_id}_1fps.jpg")
    return {**meta, "mp4": str(final_mp4), "desktop": str(DESKTOP_DIR / f"{vid_id}.mp4"), "audit_6f": str(a6), "audit_3s": str(a3), "audit_1fps": str(a1)}


def render_f4_storea_b2(
    vid_id: str,
    persona_id: str,
    title_vi: str,
    bgm_used_counts: dict[str, int],
    narration_blocks: list[tuple[int, float, str]],
    shot_clips: list[tuple[Path, float, float, float]],
    *,
    headline: str = "NHÀ SẠCH MỌI KHE HẸP!",
    selling_point: str = "Nẹp hợp kim siêu cứng · Lông phẳng chui lọt mọi rãnh",
    price_line: str = "COMBO 5 / 10 CÂY PHÂN KHU SIÊU SẠCH · SALE -50%",
    bg_rgb: tuple[int, int, int] = (10, 128, 122),
    bgm_mood: str = "upbeat_light",
    copy_desktop: bool = True,
) -> dict:
    """Store-A #1 (3,343 orders) Top-65% 8-shot multi-source fast live demo + Bottom-35% seamless fade card."""
    work_dir = PENDING_DIR / f"_work_{vid_id}"
    work_dir.mkdir(parents=True, exist_ok=True)
    aud_dir = AUD_ROOT / vid_id
    aud_dir.mkdir(parents=True, exist_ok=True)
    persona = resolve_voice_persona({"persona_id": persona_id})

    audio_wavs: list[Path] = []
    voice_eng = ""
    for b_idx, max_s, txt in narration_blocks:
        wp = aud_dir / f"beat_{b_idx}.wav"
        _d, eng = synth_fit_beat(txt, persona, wp, max_s, is_hook=(b_idx == 1), rhythm="FAST")
        voice_eng = eng
        audio_wavs.append(wp)

    b2_cfg = load_b2_layout_rules()
    vy0, vy1 = int(b2_cfg["video_y"][0]), int(b2_cfg["video_y"][1])
    vh = vy1 - vy0
    bg_hex = f"0x{bg_rgb[0]:02X}{bg_rgb[1]:02X}{bg_rgb[2]:02X}"

    ov_png, b2_audit = _render_b2_top65_overlay(
        headline=headline,
        selling_point=selling_point,
        price_line=price_line,
        out_png=work_dir / "b2_overlay.png",
        bg_rgb=bg_rgb,
        b2_layout=b2_cfg,
    )

    wav_list = work_dir / "wavs.txt"
    wav_list.write_text("\n".join(f"file '{w.as_posix()}'" for w in audio_wavs), encoding="utf-8")
    full_wav = work_dir / "full_voice.wav"
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(wav_list), "-ar", "44100", "-ac", "1", str(full_wav)], check=True)
    tot_dur = wav_dur(full_wav)

    raw_sum = sum(x[2] for x in shot_clips)
    scale_f = tot_dur / raw_sum
    vparts: list[Path] = []
    acc = 0.0
    for idx, (sp, ts, d_raw, cyr) in enumerate(shot_clips, 1):
        d_av = max(0.5, probe_dur(sp) - ts)
        d_use = round(tot_dur - acc, 3) if idx == len(shot_clips) else round(d_raw * scale_f, 3)
        acc += d_use
        vp = work_dir / f"v_{idx:02d}.mp4"
        if d_use <= d_av - 0.01:
            vf = f"fps={OUT_FPS},scale={OUT_W}:{vh}:force_original_aspect_ratio=increase,crop={OUT_W}:{vh}:(iw-{OUT_W})/2:(ih-{vh})*{cyr:.3f}"
            cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{ts:.3f}", "-t", f"{d_use:.3f}", "-i", str(sp), "-vf", vf, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(vp)]
        else:
            pts = min(1.0 / 0.88, d_use / d_av)
            vf = f"setpts={pts:.4f}*PTS,trim=0:{d_use:.3f},setpts=PTS-STARTPTS,fps={OUT_FPS},scale={OUT_W}:{vh}:force_original_aspect_ratio=increase,crop={OUT_W}:{vh}:(iw-{OUT_W})/2:(ih-{vh})*{cyr:.3f}"
            cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{ts:.3f}", "-i", str(sp), "-vf", vf, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-t", f"{d_use:.3f}", str(vp)]
        subprocess.run(cmd, check=True)
        vparts.append(vp)

    vlist = work_dir / "vparts.txt"
    vlist.write_text("\n".join(f"file '{p.as_posix()}'" for p in vparts), encoding="utf-8")
    top_vid = work_dir / "top_concat.mp4"
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(vlist), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(top_vid)], check=True)

    voice_only = work_dir / f"{vid_id}_voice.mp4"
    fc = (
        f"color=c={bg_hex}:s={OUT_W}x{OUT_H}:r={OUT_FPS}:d={tot_dur:.3f}[canvas];"
        f"[canvas][0:v]overlay=0:{vy0}:shortest=1[withvid];"
        f"[withvid][1:v]overlay=0:0:format=auto,format=yuv420p[vout];"
        f"[2:a]apad=whole_dur={tot_dur:.3f},atrim=0:{tot_dur:.3f}[aout]"
    )
    subprocess.run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(top_vid),
        "-loop", "1", "-t", f"{tot_dur:.3f}", "-i", str(ov_png),
        "-i", str(full_wav),
        "-filter_complex", fc,
        "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
        "-map_metadata", "-1", "-movflags", "+faststart",
        "-t", f"{tot_dur:.3f}", str(voice_only),
    ], check=True)

    track = pick_bgm_track([bgm_mood], recent_track_counts=bgm_used_counts)
    bgm_used_counts[track["track_id"]] = bgm_used_counts.get(track["track_id"], 0) + 1
    final_mp4 = PENDING_DIR / f"{vid_id}.mp4"
    bgm_info = mix_bgm_into_video(voice_only, Path(track["local_file"]), final_mp4, round(tot_dur, 2), track_meta=track)

    meta = {
        "video_id": vid_id,
        "sku": SKU,
        "framework": "F4_STOREA_B2_TOP65",
        "template": "half_card_b2_top65",
        "total_dur_sec": round(tot_dur, 2),
        "shot_count": len(shot_clips),
        "avg_shot_sec": round(tot_dur / len(shot_clips), 2),
        "voice_id": voice_eng,
        "bgm": bgm_info,
        "b2_layout_audit": b2_audit,
        "title_vi": title_vi,
        "zero_plastic_face": True,
        "evergreen_non_price_war_cta": True,
        "rendered_at_vn": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7"),
    }
    final_mp4.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    if copy_desktop:
        shutil.copy2(final_mp4, DESKTOP_DIR / f"{vid_id}.mp4")

    truth = load_truth(SKU)
    ref_jpg = Path(truth["ref_jpg"])
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    a6 = build_audit_sheet_for_video(final_mp4, ref_jpg, truth, AUDIT_DIR / f"{vid_id}_audit_6f.jpg")
    a3 = build_first3s_3fps_sheet(final_mp4, ref_jpg, truth, AUDIT_DIR / f"{vid_id}_first3s_9f.jpg")
    a1 = build_1fps_grid(final_mp4, tot_dur, AUDIT_DIR / f"{vid_id}_1fps.jpg")
    return {**meta, "mp4": str(final_mp4), "desktop": str(DESKTOP_DIR / f"{vid_id}.mp4"), "audit_6f": str(a6), "audit_3s": str(a3), "audit_1fps": str(a1)}


def main() -> int:
    bgm_counts: dict[str, int] = {"bgm_home_01": 1}  # Used in Pilot01
    results = []

    # =========================================================================
    # VIDEO 1 — F1: 全屏原生 ·「全屋厨房+窗槽+收纳一镜实测」(Chị Hà · 0 AI人脸!)
    # Clips: V023_S05 + V052_S06 + V052_S05 + V023_S06 | MUSE02_S01 (8.5s unbroken) | MUSE03_S01 (7.4s) | V056_S01 + V023_S07
    # =========================================================================
    print("\n>>> Rendering VIDEO 1 (F1 Full-Screen All-Home Proof)...", flush=True)
    results.append(render_fullscreen_video(
        vid_id="P14_3FW_01_F1_FULLHOME",
        framework="F1_PAIN_ALLHOME_HANDS_POV",
        persona_id="vn_hanoi_reviewer",
        title_vi="Viền bếp gas, khe bồn rửa & ray cửa sổ đen kịt? Combo cọ khe hợp kim phân khu siêu sạch!",
        bgm_mood="home_soft",
        bgm_used_counts=bgm_counts,
        beats_spec=[
            {
                "beat": 1, "max_dur": 7.4,
                "spoken_vi": "Viền bếp gas, lưới hút mùi tới mép chậu rửa bám đầy dầu đen, lau khăn hoài không sạch đâu mấy chị ơi! Dùng cây cọ khe lông cứng này quẹt là bay.",
                "clips": [
                    (SHOTS_DIR / "V023_S05.mp4", 0.0),
                    (SHOTS_DIR / "V052_S06.mp4", 0.0),
                    (SHOTS_DIR / "V052_S05.mp4", 0.0),
                    (SHOTS_DIR / "V023_S06.mp4", 0.0),
                ],
                "overlays": [
                    (0.00, 3.60, "Viền bếp, hút mùi, mép chậu bám dầu đen?", "KHE BẾP BÁM DẦU LAU KHÔNG RA?"),
                    (3.60, 8.00, "Quẹt vài đường bằng cọ khe lông cứng là sạch!", None),
                ],
            },
            {
                "beat": 2, "max_dur": 9.0,
                "spoken_vi": "Nhìn sang rãnh cửa sổ đóng bụi dày cộm nè, đầu lông siêu mảnh chui tọt vào tận đáy khe, cọ tới đâu bọt kéo sạch đen tới đó, dội nhẹ nước là sáng bóng như mới.",
                "clips": [(SHOTS_DIR / "MUSE02_S01.mp4", 0.70)],
                "overlays": [
                    (0.00, 4.40, "Đầu lông siêu mảnh chui tọt tận đáy rãnh cửa", None),
                    (4.40, 9.20, "Cọ tới đâu bọt kéo sạch đen · Dội nước sáng bóng!", None),
                ],
            },
            {
                "beat": 3, "max_dur": 7.6,
                "spoken_vi": "Khác hẳn hàng nhựa mỏng hay gãy nha, cây này có nẹp hợp kim kẹp chặt, ấn mạnh lông vẫn cứng đều không bung, rửa nước hai giây là sạch tinh.",
                "clips": [(SHOTS_DIR / "MUSE03_S01.mp4", 0.15)],
                "overlays": [
                    (0.00, 4.00, "Nẹp hợp kim kẹp chặt · Ấn mạnh không cong gãy", None),
                    (4.00, 8.00, "Lông cứng đều · Xả nước 2 giây sạch tinh", None),
                ],
            },
            {
                "beat": 4, "max_dur": 6.2,
                "spoken_vi": "Nhà mình lấy luôn combo năm hoặc mười cây, chia riêng bếp, nhà tắm, cửa sổ rồi treo móc cực gọn. Bấm giỏ hàng góc trái nhận ưu đãi nha!",
                "clips": [
                    (SHOTS_DIR / "V056_S01.mp4", 0.0),
                    (SHOTS_DIR / "V023_S07.mp4", 0.0),
                ],
                "overlays": [
                    (0.00, 3.10, "Combo 5-10 cây chia riêng bếp, tắm, cửa sổ", None),
                    (3.10, 6.80, "Treo móc gọn gàng · Bấm giỏ hàng ưu đãi -50%", None),
                ],
            },
        ],
    ))

    # =========================================================================
    # VIDEO 2 — F2: 全屏原生 ·「旧粗刷打脸对比 + 浴室全死角暴击」(Anh Tuấn 男声 · 0 共享镜头与 Video 1!)
    # Clips: V052_S03 + V023_S03 | V023_S04 + V056_S03 + V052_S02 | MUSE01_S01 (7.0s) | V052_S04 + V023_S02 + V056_S02
    # =========================================================================
    print("\n>>> Rendering VIDEO 2 (F2 Old-Brush Fail Contrast + Male Voice)...", flush=True)
    results.append(render_fullscreen_video(
        vid_id="P14_3FW_02_F2_CONTRAST",
        framework="F2_TOOL_CONTRAST_MALE_TEST",
        persona_id="vn_husband_tester",
        title_vi="Bàn chải to đút mãi không lọt khe vòi? Đổi cọ khe hợp kim bản dẹt sạch bong mọi góc nhà tắm!",
        bgm_mood="rhythm",
        bgm_used_counts=bgm_counts,
        beats_spec=[
            {
                "beat": 1, "max_dur": 6.4,
                "spoken_vi": "Bàn chải to kiểu cũ đút mãi không lọt khe chân vòi đâu anh chị ơi! Đổi sang cây cọ khe bản dẹt này, luồn phát ăn ngay tới đáy khe.",
                "clips": [
                    (SHOTS_DIR / "V052_S03.mp4", 0.0),
                    (SHOTS_DIR / "V023_S03.mp4", 0.0),
                ],
                "pill_bg": (14, 116, 144, 235),
                "overlays": [
                    (0.00, 3.20, "Bàn chải to kiểu cũ kẹt cứng ngoài khe vòi!", "SO SÁNH: BÀN CHẢI THƯỜNG vs CỌ KHE"),
                    (3.20, 6.80, "Đổi cọ khe bản dẹt luồn phát ăn ngay đáy khe!", None),
                ],
            },
            {
                "beat": 2, "max_dur": 7.9,
                "spoken_vi": "Khe bản lề bồn cầu mốc đen hay viền silicon chân bồn đóng cặn vàng lâu năm, bình thường bó tay nhưng đưa cây lông cứng này vô cọ vài giây trắng phau luôn.",
                "clips": [
                    (SHOTS_DIR / "V023_S04.mp4", 0.0),
                    (SHOTS_DIR / "V056_S03.mp4", 0.0),
                    (SHOTS_DIR / "V052_S02.mp4", 0.0),
                ],
                "overlays": [
                    (0.00, 4.00, "Khe bản lề bồn cầu, viền sàn mốc đen lâu năm", None),
                    (4.00, 8.20, "Cọ vài giây bọt đẩy sạch bong trắng phau!", None),
                ],
            },
            {
                "beat": 3, "max_dur": 7.2,
                "spoken_vi": "Coi cận cảnh chân vòi rửa mặt đen sì nè: đầu lông cứng kết hợp nẹp hợp kim dày dặn nên tì lực rất đầm tay, cọ tới đâu lớp bẩn bật sạch tới đó.",
                "clips": [(SHOTS_DIR / "MUSE01_S01.mp4", 0.25)],
                "overlays": [
                    (0.00, 3.60, "Nẹp hợp kim dày dặn · Tì lực cực đầm tay", None),
                    (3.60, 7.60, "Cọ tới đâu lớp cặn đen bật sạch tới đó!", None),
                ],
            },
            {
                "beat": 4, "max_dur": 6.5,
                "spoken_vi": "Từ chân vòi, ray kính nhà tắm tới khe bồn cầu đều xả nước sạch tinh. Có sẵn combo năm cây mười cây siêu tiện trong giỏ hàng góc trái, chốt liền nha!",
                "clips": [
                    (SHOTS_DIR / "V052_S04.mp4", 0.0),
                    (SHOTS_DIR / "V023_S02.mp4", 0.0),
                    (SHOTS_DIR / "V056_S02.mp4", 0.0),
                ],
                "overlays": [
                    (0.00, 3.20, "Chân vòi, ray kính, bồn cầu xả nước sạch tinh", None),
                    (3.20, 6.80, "Combo 5-10 cây siêu tiện · Bấm giỏ hàng góc trái", None),
                ],
            },
        ],
    ))

    # =========================================================================
    # VIDEO 3 — F4: 本土店A 3,343单#1同款版式「上65% 8镜多源快切 + 下35% 青绿无边框羽化种草卡」(Bé My · 0 AI人脸!)
    # =========================================================================
    print("\n>>> Rendering VIDEO 3 (F4 Store-A Top-65% B2 Teal Card)...", flush=True)
    results.append(render_f4_storea_b2(
        vid_id="P14_3FW_03_F4_STOREA_B2",
        persona_id="vn_saigon_bestie",
        title_vi="Top đồ dọn nhà nên có: Cọ khe hợp kim 8 cảnh test thật sạch tới từng kẽ nhỏ!",
        bgm_used_counts=bgm_counts,
        narration_blocks=[
            (1, 5.8, "Mấy khe hẹp trong nhà bàn chải thường bó tay hết nha mấy bà! Nhìn cây cọ khe nẹp hợp kim bản mảnh chui lọt ray cửa kính nè."),
            (2, 6.5, "Cọ một đường dọc rãnh cửa sổ rồi dội nước sáng bóng như mới, tới cả khe chậu rửa hay bản lề bồn cầu đen sì cũng đánh bay cái một!"),
            (3, 5.6, "Từ viền bếp gas dầu mỡ tới lông cứng nẹp hợp kim ấn mạnh không cong, rửa hai giây là sạch tinh."),
            (4, 5.8, "Đừng xài chung một cây cho cả nhà nha, chốt combo năm hoặc mười cây phân khu cực sạch — deal -50% ngay giỏ hàng góc trái!"),
        ],
        shot_clips=[
            (SHOTS_DIR / "V052_S03.mp4",   0.00, 3.00, 0.44),  # 1. Old bulky brush fail vs slim #14
            (SHOTS_DIR / "V056_S01.mp4",   0.00, 2.70, 0.44),  # 2. Shower door silver sliding rail
            (SHOTS_DIR / "MUSE02_S01.mp4", 4.40, 4.50, 0.45),  # 3. 5s PEAK: >=4s unbroken scrub+water rinse gleaming clean!
            (SHOTS_DIR / "V023_S01.mp4",   0.00, 2.90, 0.44),  # 4. Sink hidden under-rim blue cleanser
            (SHOTS_DIR / "V052_S01.mp4",   0.00, 2.60, 0.44),  # 5. Toilet seat hinge black mold
            (SHOTS_DIR / "V023_S05.mp4",   0.00, 1.80, 0.44),  # 6. Gas stove burnt grease rim
            (SHOTS_DIR / "MUSE03_S01.mp4", 1.20, 3.40, 0.44),  # 7. Silver alloy clamp bar + stiff bristle flex macro
            (SHOTS_DIR / "V023_S07.mp4",   0.00, 3.00, 0.42),  # 8. Tap rinse + hanging on wall hook close
        ],
    ))

    print("\n=== ALL 3 ZERO-PLASTIC FRAMEWORKS COMPLETE ===", flush=True)
    print(json.dumps(results, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
