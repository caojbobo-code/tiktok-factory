#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Factory V3 — Data-Driven Vietnam Native UGC Renderer (1,092-Video Empirical Law Engine).

Directly implements our audited 1,092-video Vietnam TikTok Shop dataset + Boss's 2026-12-30 hard rule:
  - NO hard-ad colored top banner pills (`TEST NHANH...` / `SO SÁNH...` banned on native UGC!).
  - NO heavy opaque dark-grey ad caption rectangles across the screen!
  - Hard-ad / Store-A B2 card (`F4`) strictly capped at MAX 1 video per 20-video SKU batch!
  - 95% (19/20) of every SKU uses authentic Vietnam native organic formats:
      1. `comment_bubble` (~50% · 55.2% of VN winners): Native TikTok white comment-reply sticker
         in first 3.2s (`Trả lời bình luận của ...` with round avatar + viewer question) + clean raw
         video with subtle native white outlined captions (or zero text!).
      2. `raw_native` (~25% · 29.8% of VN winners): ZERO top banner, ZERO dark box — pure raw 9:16
         real demo with either zero overlay text or whisper-light TikTok white outlined captions.
      3. `scenario_native` (~20% · 65.3% highest Top5% win rate): Authentic problem-to-proof flow
         with clean native white-outlined TikTok text ONLY (zero ad boxes, zero top pills).
      4. `dry_voice` (`bgm_mood="none"` on >=60% of videos, matching 61.0% of all VN winners!).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "video_factory_v2"))

import render_p14_3frameworks as r3  # noqa: E402
from bgm_mixer_v2 import mix_bgm_into_video, pick_bgm_track  # noqa: E402
from config import FFMPEG, OUT_FPS, OUT_H, OUT_W, VAULT_ROOT, load_truth, pick_font  # noqa: E402
from step4_render_v2 import resolve_voice_persona  # noqa: E402
from step5_prepare_final_audit import build_audit_sheet_for_video, build_first3s_3fps_sheet  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = (cur + " " + w).strip()
        if draw.textbbox((0, 0), cand, font=font)[2] <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def make_native_tiktok_overlay_png(
    out_png: Path,
    *,
    comment_user: str | None = None,
    comment_text: str | None = None,
    price_tag: str | None = None,
    subtitle_text: str | None = None,
    avatar_rgb: tuple[int, int, int] = (59, 130, 246),
) -> Path:
    """Render authentic native TikTok Vietnam overlay:
    - Optional authentic TikTok white rounded comment-reply bubble (top-left safe zone Y=174..295, X=44..569)
    - Optional clean native TikTok white top-left price-anchor tag (`price_tag`, e.g. `Deal -50% · Combo 2 chỉ 70K`)
      in authentic TikTok native text-sticker style (ZERO red/blue hard-ad banners!).
    - Optional clean native TikTok white bold text with crisp thin black stroke (NO bulky opaque ad rectangle!)
      strictly inside UI safe zone (`X=48..576`, `Y=745..845`, zero collision with Y>=910 product card or X>=595 rail!).
    """
    img = Image.new("RGBA", (OUT_W, OUT_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 1. Authentic TikTok native white comment-reply sticker (55.2% of VN winners!)
    if comment_text:
        f_hdr = ImageFont.truetype(pick_font(False), 19)
        f_q = ImageFont.truetype(pick_font(True), 23)
        hdr = f"Trả lời bình luận của {comment_user or 'minhanh_vn'}"
        max_tw = 420
        q_lines = _wrap_text(draw, comment_text, f_q, max_tw)[:3]
        hdr_w = draw.textbbox((0, 0), hdr, font=f_hdr)[2]
        q_max_w = max((draw.textbbox((0, 0), ln, font=f_q)[2] for ln in q_lines), default=200)
        box_w = min(525, max(hdr_w, q_max_w) + 84)
        box_h = 34 + len(q_lines) * 30 + 20

        x0, y0 = 44, 174
        # Soft drop shadow + pure white TikTok comment reply bubble with subtle speech tail
        draw.rounded_rectangle([x0 + 2, y0 + 4, x0 + box_w + 2, y0 + box_h + 4], radius=16, fill=(0, 0, 0, 58))
        draw.rounded_rectangle([x0, y0, x0 + box_w, y0 + box_h], radius=16, fill=(255, 255, 255, 246))
        # Tiny native speech pointer at bottom-left
        draw.polygon([(x0 + 22, y0 + box_h - 2), (x0 + 38, y0 + box_h - 2), (x0 + 18, y0 + box_h + 11)], fill=(255, 255, 255, 246))

        # Mini circular user avatar (left side inside bubble)
        ax, ay, ar = x0 + 16, y0 + 18, 19
        draw.ellipse([ax, ay, ax + 2 * ar, ay + 2 * ar], fill=avatar_rgb + (255,))
        init_ch = (comment_user or "M").lstrip("@")[:1].upper()
        f_av = ImageFont.truetype(pick_font(True), 20)
        ab = draw.textbbox((0, 0), init_ch, font=f_av)
        draw.text((ax + ar - (ab[2] - ab[0]) // 2, ay + ar - (ab[3] - ab[1]) // 2 - 2), init_ch, font=f_av, fill=(255, 255, 255, 255))

        tx = ax + 2 * ar + 12
        draw.text((tx, y0 + 12), hdr, font=f_hdr, fill=(107, 114, 128, 255))
        ty = y0 + 38
        for ln in q_lines:
            draw.text((tx, ty), ln, font=f_q, fill=(17, 24, 39, 255))
            ty += 30
    elif price_tag:
        # Sleek native TikTok white rounded text-sticker price anchor (93.3 #1 signal score in 1,092-video SOP!)
        f_pt = ImageFont.truetype(pick_font(True), 23)
        pt_lines = _wrap_text(draw, price_tag, f_pt, 460)[:2]
        pt_w = max((draw.textbbox((0, 0), ln, font=f_pt)[2] for ln in pt_lines), default=180)
        box_w = min(508, pt_w + 36)
        box_h = len(pt_lines) * 30 + 22
        x0, y0 = 44, 178
        draw.rounded_rectangle([x0 + 2, y0 + 3, x0 + box_w + 2, y0 + box_h + 3], radius=12, fill=(0, 0, 0, 56))
        draw.rounded_rectangle([x0, y0, x0 + box_w, y0 + box_h], radius=12, fill=(255, 255, 255, 242))
        ty = y0 + 10
        for ln in pt_lines:
            draw.text((x0 + 18, ty), ln, font=f_pt, fill=(17, 24, 39, 255))
            ty += 30

    # 2. Clean native TikTok outlined subtitle (NO heavy dark ad rectangle!)
    if subtitle_text:
        f_sub = ImageFont.truetype(pick_font(True), 28)
        lines = _wrap_text(draw, subtitle_text, f_sub, 510)[:2]
        lh = 36
        tot_h = len(lines) * lh
        y_start = 795 - tot_h // 2
        cx = 312  # Shifted slightly left of 360 to keep X>=580 100% clear of TikTok right buttons!
        for i, ln in enumerate(lines):
            bb = draw.textbbox((0, 0), ln, font=f_sub)
            lw = bb[2] - bb[0]
            tx = max(48, cx - lw // 2)
            ty = y_start + i * lh
            # Soft drop shadow + crisp native black outline (TikTok app native caption look)
            draw.text((tx + 2, ty + 3), ln, font=f_sub, fill=(0, 0, 0, 145))
            draw.text(
                (tx, ty),
                ln,
                font=f_sub,
                fill=(255, 255, 255, 255),
                stroke_width=3,
                stroke_fill=(15, 23, 42, 245),
            )

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return out_png


def normalize_dry_voice_mp4(in_mp4: Path, out_mp4: Path, voice_lufs: float = -14.0) -> dict[str, Any]:
    """Pure dry human voiceover (0 BGM — matches 61.0% of all Vietnam TikTok viral winners!)."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(in_mp4),
        "-c:v", "copy",
        "-af", f"loudnorm=I={voice_lufs}:TP=-1.5:LRA=9",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
        "-map_metadata", "-1", "-movflags", "+faststart",
        str(out_mp4),
    ], check=True)
    return {"enabled": False, "mode": "dry_human_voice_0_bgm", "voice_lufs": voice_lufs}


def render_native_ugc_video(
    *,
    sku: str,
    vid_id: str,
    style_mode: str,   # "comment_bubble" | "raw_native" | "scenario_native" | "unboxing_proof" | "price_anchor"
    persona_id: str,
    title_vi: str,
    beats_spec: list[dict],
    audit_dir: Path,
    bgm_mood: str = "none",  # "none" = pure dry voice (61% of VN winners!)
    bgm_used_counts: dict[str, int] | None = None,
    comment_user: str | None = None,
    comment_text: str | None = None,
    price_tag: str | None = None,
    avatar_rgb: tuple[int, int, int] = (59, 130, 246),
    copy_desktop: bool = False,
) -> dict[str, Any]:
    """Render 100% Vietnam native UGC video (ZERO hard-ad top banners, ZERO heavy dark caption boxes!)."""
    pending_dir = VAULT_ROOT / "04_pending_review" / sku
    pending_dir.mkdir(parents=True, exist_ok=True)
    work_dir = pending_dir / f"_work_{vid_id}"
    work_dir.mkdir(parents=True, exist_ok=True)
    aud_dir = pending_dir / "_audio_cache" / vid_id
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
        dur, eng = r3.synth_fit_beat(
            item["spoken_vi"],
            persona,
            wp,
            item["max_dur"],
            is_hook=(b == 1),
            rhythm=item.get("rhythm", "MEDIUM"),
        )
        voice_eng = eng
        tot_dur += dur

        vtrack = work_dir / f"vtrack_{b}.mp4"
        rlogs = r3.build_realtime_relay(item["clips"], dur, vtrack, work_dir, f"b{b}")
        total_shots += len(rlogs)
        beat_logs.append({"beat": b, "dur": dur, "clips": rlogs})

        # Overlays: [(t0, t1, sub_txt_or_None, show_top_sticker_bool)]
        ov_specs = item.get("overlays") or []
        cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(vtrack)]
        pngs = []
        for o_idx, (t0, t1, sub_txt, show_top) in enumerate(ov_specs, 1):
            has_top = show_top and bool(comment_text or price_tag)
            if not sub_txt and not has_top:
                continue
            t1_eff = min(t1, dur)
            pp = work_dir / f"b{b}_ov{o_idx}.png"
            make_native_tiktok_overlay_png(
                pp,
                comment_user=comment_user if (show_top and comment_text) else None,
                comment_text=comment_text if show_top else None,
                price_tag=price_tag if (show_top and not comment_text) else None,
                subtitle_text=sub_txt,
                avatar_rgb=avatar_rgb,
            )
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

    final_mp4 = pending_dir / f"{vid_id}.mp4"
    if bgm_mood and bgm_mood.lower() != "none":
        counts = bgm_used_counts if bgm_used_counts is not None else {}
        track = pick_bgm_track([bgm_mood], recent_track_counts=counts)
        if track:
            counts[track["track_id"]] = counts.get(track["track_id"], 0) + 1
            bgm_info = mix_bgm_into_video(voice_only, Path(track["local_file"]), final_mp4, round(tot_dur, 2), track_meta=track)
        else:
            bgm_info = normalize_dry_voice_mp4(voice_only, final_mp4)
    else:
        bgm_info = normalize_dry_voice_mp4(voice_only, final_mp4)

    meta = {
        "video_id": vid_id,
        "sku": sku,
        "framework": f"V3_NATIVE_{style_mode.upper()}",
        "template": f"vn_native_{style_mode}",
        "total_dur_sec": round(tot_dur, 2),
        "shot_count": total_shots,
        "avg_shot_sec": round(tot_dur / max(1, total_shots), 2),
        "voice_id": voice_eng,
        "bgm": bgm_info,
        "comment_reply": {"user": comment_user, "text": comment_text} if comment_text else None,
        "title_vi": title_vi,
        "beats": beat_logs,
        "zero_hard_ad_pill": True,
        "zero_dark_ad_box": True,
        "zero_plastic_face": True,
        "rendered_at_vn": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7"),
    }
    final_mp4.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    if copy_desktop:
        shutil.copy2(final_mp4, Path.home() / "Desktop" / f"{vid_id}.mp4")

    truth = load_truth(sku)
    ref_jpg = Path(truth["ref_jpg"])
    audit_dir.mkdir(parents=True, exist_ok=True)
    a6 = build_audit_sheet_for_video(final_mp4, ref_jpg, truth, audit_dir / f"{vid_id}_audit_6f.jpg")
    a3 = build_first3s_3fps_sheet(final_mp4, ref_jpg, truth, audit_dir / f"{vid_id}_first3s_9f.jpg")
    a1 = r3.build_1fps_grid(final_mp4, tot_dur, audit_dir / f"{vid_id}_1fps.jpg")
    return {**meta, "mp4": str(final_mp4), "audit_6f": str(a6), "audit_3s": str(a3), "audit_1fps": str(a1)}


def render_native_asmr_video(
    *,
    sku: str,
    vid_id: str,
    title_vi: str,
    raw_clips: list[tuple[Path, float, float]],  # [(raw_muse_mp4_with_audio, start_s, dur_s), ...]
    overlays: list[tuple[float, float, str | None, str | None]],  # [(t0, t1, sub_txt, price_tag), ...]
    audit_dir: Path,
    soft_bgm_mood: str = "none",  # "none" = 100% pure physical ASMR; "slow_soft" = gentle bed for soft-sound beauty SKUs
    bgm_used_counts: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Render true real-action physical ASMR video (NO noisy TTS voiceover — 19.2% / 210 viral winners in 1,092-SOP!)."""
    pending_dir = VAULT_ROOT / "04_pending_review" / sku
    pending_dir.mkdir(parents=True, exist_ok=True)
    work_dir = pending_dir / f"_work_{vid_id}"
    work_dir.mkdir(parents=True, exist_ok=True)

    seg_files: list[Path] = []
    tot_dur = 0.0
    for idx, (clip_path, start_s, dur_s) in enumerate(raw_clips, 1):
        assert clip_path.exists(), f"Missing raw ASMR clip: {clip_path}"
        # Check if raw clip has audio stream
        probe = subprocess.run([FFMPEG, "-hide_banner", "-i", str(clip_path)], capture_output=True, text=True)
        has_audio = "Audio:" in probe.stderr
        seg_out = work_dir / f"asmr_seg_{idx}.mp4"
        vf = (
            f"scale={OUT_W}:{OUT_H}:force_original_aspect_ratio=increase,"
            f"crop={OUT_W}:{OUT_H},fps={OUT_FPS},format=yuv420p"
        )
        if has_audio:
            cmd = [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{start_s:.3f}", "-t", f"{dur_s:.3f}", "-i", str(clip_path),
                "-vf", vf,
                "-af", "highpass=f=70,dynaudnorm=f=150:g=15:p=0.85,aresample=44100",
                "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-ar", "44100",
                str(seg_out),
            ]
        else:
            cmd = [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{start_s:.3f}", "-t", f"{dur_s:.3f}", "-i", str(clip_path),
                "-f", "lavfi", "-t", f"{dur_s:.3f}", "-i", "anullsrc=r=44100:cl=stereo",
                "-vf", vf,
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-ar", "44100",
                "-shortest", str(seg_out),
            ]
        subprocess.run(cmd, check=True)
        seg_files.append(seg_out)
        tot_dur += dur_s

    concat_txt = work_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_files), encoding="utf-8")
    raw_joined = work_dir / f"{vid_id}_joined.mp4"
    subprocess.run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
        str(raw_joined),
    ], check=True)

    # Apply minimal native TikTok whisper captions / top price-tag
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(raw_joined)]
    pngs = []
    for o_idx, (t0, t1, sub_txt, p_tag) in enumerate(overlays, 1):
        if not sub_txt and not p_tag:
            continue
        t1_eff = min(t1, tot_dur)
        pp = work_dir / f"asmr_ov_{o_idx}.png"
        make_native_tiktok_overlay_png(pp, price_tag=p_tag, subtitle_text=sub_txt)
        pngs.append((t0, t1_eff, pp))
        cmd.extend(["-loop", "1", "-t", f"{tot_dur:.3f}", "-i", str(pp)])

    overlaid = work_dir / f"{vid_id}_overlaid.mp4"
    if pngs:
        fc = [f"[0:v]fps={OUT_FPS}[v0]"]
        cur = "[v0]"
        for o_idx, (t0, t1_eff, _) in enumerate(pngs, 1):
            nxt = f"[v{o_idx}]"
            fc.append(f"{cur}[{o_idx}:v]overlay=0:0:enable='between(t,{t0:.3f},{t1_eff:.3f})':format=auto{nxt}")
            cur = nxt
        fc.append(f"{cur}format=yuv420p[vout]")
        cmd.extend([
            "-filter_complex", ";".join(fc),
            "-map", "[vout]", "-map", "0:a",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-c:a", "copy", "-t", f"{tot_dur:.3f}", str(overlaid),
        ])
        subprocess.run(cmd, check=True)
    else:
        shutil.copy2(raw_joined, overlaid)

    final_mp4 = pending_dir / f"{vid_id}.mp4"
    bgm_info: dict[str, Any]
    if soft_bgm_mood and soft_bgm_mood.lower() != "none":
        counts = bgm_used_counts if bgm_used_counts is not None else {}
        track = pick_bgm_track([soft_bgm_mood], recent_track_counts=counts)
        if track:
            counts[track["track_id"]] = counts.get(track["track_id"], 0) + 1
            # Gentle sensory lo-fi bed blended cleanly beneath real physical ASMR foley
            subprocess.run([
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(overlaid),
                "-stream_loop", "-1", "-i", str(track["local_file"]),
                "-filter_complex",
                f"[0:a]volume=0.85[fa];[1:a]atrim=0:{tot_dur:.3f},volume=0.14,afade=t=in:st=0:d=0.6,afade=t=out:st={max(0.5, tot_dur-1.0):.3f}:d=1.0[ba];"
                f"[fa][ba]amix=inputs=2:duration=first:dropout_transition=2,loudnorm=I=-16:TP=-1.5:LRA=9[aout]",
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
                "-map_metadata", "-1", "-movflags", "+faststart", str(final_mp4),
            ], check=True)
            bgm_info = {"enabled": True, "mode": "real_asmr_plus_gentle_lofi", "track_id": track["track_id"]}
        else:
            bgm_info = normalize_dry_voice_mp4(overlaid, final_mp4, voice_lufs=-16.0)
    else:
        bgm_info = normalize_dry_voice_mp4(overlaid, final_mp4, voice_lufs=-16.0)
        bgm_info["mode"] = "pure_physical_asmr_0_voiceover"

    meta = {
        "video_id": vid_id,
        "sku": sku,
        "framework": "V3_NATIVE_PURE_ASMR",
        "template": "vn_native_asmr_pure",
        "total_dur_sec": round(tot_dur, 2),
        "shot_count": len(raw_clips),
        "avg_shot_sec": round(tot_dur / max(1, len(raw_clips)), 2),
        "voice_id": "pure_real_action_asmr_0_tts",
        "bgm": bgm_info,
        "title_vi": title_vi,
        "zero_hard_ad_pill": True,
        "zero_dark_ad_box": True,
        "zero_plastic_face": True,
        "rendered_at_vn": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7"),
    }
    final_mp4.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    truth = load_truth(sku)
    ref_jpg = Path(truth["ref_jpg"])
    audit_dir.mkdir(parents=True, exist_ok=True)
    a6 = build_audit_sheet_for_video(final_mp4, ref_jpg, truth, audit_dir / f"{vid_id}_audit_6f.jpg")
    a3 = build_first3s_3fps_sheet(final_mp4, ref_jpg, truth, audit_dir / f"{vid_id}_first3s_9f.jpg")
    a1 = r3.build_1fps_grid(final_mp4, tot_dur, audit_dir / f"{vid_id}_1fps.jpg")
    return {**meta, "mp4": str(final_mp4), "audit_6f": str(a6), "audit_3s": str(a3), "audit_1fps": str(a1)}


def render_asmr_hook_plus_voice_video(
    *,
    sku: str,
    vid_id: str,
    persona_id: str,
    title_vi: str,
    hook_raw_clip: tuple[Path, float, float],  # (raw_muse_mp4_with_foley, start_s, dur_s ~2.6s)
    hook_price_tag: str | None,
    hook_subtitle: str | None,
    voice_beats: list[dict],  # Beat 2 (t=2.6..8.5s instant result flip) + Beat 3 (t=8.5..16s proof + value packshot)
    audit_dir: Path,
    bgm_mood: str = "none",
    bgm_used_counts: dict[str, int] | None = None,
) -> dict[str, Any]:
    """V3.5 Flagship Fusion Framework (`F8_ASMR_HOOK_VOICE`):
    - Beat 1 (0..2.6s): 100% PURE REAL PHYSICAL ASMR FOLEY (ZERO noisy TTS! captures F6's #1 22.7%-36.1% 2s thumbstop!)
    - Beat 2 (2.6..8.5s): Sharp visual progression / instant result flip + conversational Vietnamese dry voice!
    - Beat 3 (8.5..16.5s): 1:1 quality proof + -50% combo value packshot (fixes the 2s->6s cliff drop, avg_shot ~4.8-5.5s!).
    """
    pending_dir = VAULT_ROOT / "04_pending_review" / sku
    pending_dir.mkdir(parents=True, exist_ok=True)
    work_dir = pending_dir / f"_work_{vid_id}"
    work_dir.mkdir(parents=True, exist_ok=True)
    aud_dir = pending_dir / "_audio_cache" / vid_id
    aud_dir.mkdir(parents=True, exist_ok=True)

    seg_files: list[Path] = []
    tot_dur = 0.0
    total_shots = 0

    # --- BEAT 1: Pure Physical ASMR Hook (0..~2.6s) ---
    h_path, h_start, h_dur = hook_raw_clip
    assert h_path.exists(), f"Missing ASMR hook raw clip: {h_path}"
    probe = subprocess.run([FFMPEG, "-hide_banner", "-i", str(h_path)], capture_output=True, text=True)
    has_audio = "Audio:" in probe.stderr
    vf = f"scale={OUT_W}:{OUT_H}:force_original_aspect_ratio=increase,crop={OUT_W}:{OUT_H},fps={OUT_FPS},format=yuv420p"
    h_raw = work_dir / "hook_raw.mp4"
    if has_audio:
        subprocess.run([
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{h_start:.3f}", "-t", f"{h_dur:.3f}", "-i", str(h_path),
            "-vf", vf,
            "-af", "highpass=f=70,dynaudnorm=f=120:g=13:p=0.90,loudnorm=I=-15:TP=-1.5:LRA=8,aresample=44100",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-ar", "44100",
            str(h_raw),
        ], check=True)
    else:
        subprocess.run([
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{h_start:.3f}", "-t", f"{h_dur:.3f}", "-i", str(h_path),
            "-f", "lavfi", "-t", f"{h_dur:.3f}", "-i", "anullsrc=r=44100:cl=stereo",
            "-vf", vf, "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-ar", "44100",
            "-shortest", str(h_raw),
        ], check=True)

    seg1 = work_dir / "seg_1_asmr.mp4"
    if hook_price_tag or hook_subtitle:
        pp = work_dir / "b1_hook_ov.png"
        make_native_tiktok_overlay_png(pp, price_tag=hook_price_tag, subtitle_text=hook_subtitle)
        subprocess.run([
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(h_raw), "-loop", "1", "-t", f"{h_dur:.3f}", "-i", str(pp),
            "-filter_complex", f"[0:v]fps={OUT_FPS}[v0];[v0][1:v]overlay=0:0:format=auto,format=yuv420p[vout]",
            "-map", "[vout]", "-map", "0:a",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-c:a", "copy", "-t", f"{h_dur:.3f}", str(seg1),
        ], check=True)
    else:
        shutil.copy2(h_raw, seg1)
    seg_files.append(seg1)
    tot_dur += h_dur
    total_shots += 1

    # --- BEATS 2..N: Instant Payoff + Conversational Vietnamese Voice ---
    persona = resolve_voice_persona({"persona_id": persona_id})
    voice_eng = ""
    for item in voice_beats:
        b = item["beat"]
        wp = aud_dir / f"beat_{b}.wav"
        dur, eng = r3.synth_fit_beat(
            item["spoken_vi"],
            persona,
            wp,
            item["max_dur"],
            is_hook=False,
            rhythm=item.get("rhythm", "FAST"),
        )
        voice_eng = eng
        tot_dur += dur

        vtrack = work_dir / f"vtrack_{b}.mp4"
        rlogs = r3.build_realtime_relay(item["clips"], dur, vtrack, work_dir, f"b{b}")
        total_shots += len(rlogs)

        ov_specs = item.get("overlays") or []
        cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(vtrack)]
        pngs = []
        for o_idx, (t0, t1, sub_txt, p_tag) in enumerate(ov_specs, 1):
            if not sub_txt and not p_tag:
                continue
            t1_eff = min(t1, dur)
            pp = work_dir / f"b{b}_ov{o_idx}.png"
            make_native_tiktok_overlay_png(pp, price_tag=p_tag, subtitle_text=sub_txt)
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
        fc.append(f"[{wav_idx}:a]aformat=channel_layouts=stereo:sample_rates=44100,apad=whole_dur={dur:.3f},atrim=0:{dur:.3f}[aout]")

        seg_out = work_dir / f"seg_{b}.mp4"
        cmd.extend([
            "-filter_complex", ";".join(fc),
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-ar", "44100",
            "-t", f"{dur:.3f}", str(seg_out),
        ])
        subprocess.run(cmd, check=True)
        seg_files.append(seg_out)

    concat_txt = work_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_files), encoding="utf-8")
    joined = work_dir / f"{vid_id}_joined.mp4"
    subprocess.run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-ar", "44100",
        "-map_metadata", "-1", "-movflags", "+faststart", str(joined),
    ], check=True)

    final_mp4 = pending_dir / f"{vid_id}.mp4"
    bgm_info = normalize_dry_voice_mp4(joined, final_mp4, voice_lufs=-14.0)
    bgm_info["mode"] = "asmr_hook_2.6s_plus_dry_vn_voice"

    meta = {
        "video_id": vid_id,
        "sku": sku,
        "framework": "V35_F8_ASMR_HOOK_VOICE",
        "template": "vn_v35_asmr_hook_voice",
        "total_dur_sec": round(tot_dur, 2),
        "shot_count": total_shots,
        "avg_shot_sec": round(tot_dur / max(1, total_shots), 2),
        "voice_id": f"asmr_hook+{voice_eng}",
        "bgm": bgm_info,
        "title_vi": title_vi,
        "zero_hard_ad_pill": True,
        "zero_dark_ad_box": True,
        "zero_plastic_face": True,
        "rendered_at_vn": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7"),
    }
    final_mp4.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    truth = load_truth(sku)
    ref_jpg = Path(truth["ref_jpg"])
    audit_dir.mkdir(parents=True, exist_ok=True)
    a6 = build_audit_sheet_for_video(final_mp4, ref_jpg, truth, audit_dir / f"{vid_id}_audit_6f.jpg")
    a3 = build_first3s_3fps_sheet(final_mp4, ref_jpg, truth, audit_dir / f"{vid_id}_first3s_9f.jpg")
    a1 = r3.build_1fps_grid(final_mp4, tot_dur, audit_dir / f"{vid_id}_1fps.jpg")
    return {**meta, "mp4": str(final_mp4), "audit_6f": str(a6), "audit_3s": str(a3), "audit_1fps": str(a1)}
