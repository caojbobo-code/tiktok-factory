#!/usr/bin/env python3
"""
Step 4 — Unified Precision Video Renderer V2 (Audio-Driven Exact Millisecond Cutting).
Strictly supports ONLY 2 battle-tested high-conversion templates:
  1. `native_fullscreen` : Full-screen 9:16 real demo (H -> D -> R -> C)
  2. `half_card_coral` / `half_card_teal` : Boss-approved top promo card + S-grade live demo bottom

Hard Engineering Craftsmanship Guarantees:
  - ONLY uses Agent-verified & role-tagged shots from `03_clean_shots/{sku}/shot_tags.json`
  - Prefers same-source / same-lighting continuity to eliminate "Frankenstein splice" feel
  - Generates per-beat native Vietnamese speech via Gemini 3.8 Flash-Lite TTS (`vi-VN` extended voices)
  - Trims EVERY visual clip to the EXACT millisecond of its spoken beat (0 audio-visual desync!)
  - Renders crisp Vietnamese diacritics via PIL RGBA overlays strictly inside TikTok UI Safe-Zone:
      Y = 725..845px (56.6%..66.0% height), X = 56..580px
      -> 0% collision with bottom Product Card/Caption (Y >= 910) or right-side buttons (X >= 595)!
  - Enforces clip_usage_ledger anti-dedup cap (`MAX_USES_PER_SHOT = 3`).
"""
from __future__ import annotations

import argparse
import asyncio
import base64
from datetime import datetime
import json
import re
import subprocess
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path
import edge_tts
from PIL import Image, ImageDraw, ImageFont

from config import (
    DEFAULT_PROXY,
    FFMPEG,
    GEMINI_TTS_MODEL,
    MAX_USES_PER_SHOT,
    OUT_FPS,
    OUT_H,
    OUT_W,
    UI_SAFE_SUB_X_LEFT,
    UI_SAFE_SUB_X_RIGHT,
    UI_SAFE_SUB_Y_BOT,
    UI_SAFE_SUB_Y_TOP,
    WORKSPACE_ROOT,
    ensure_vault_dirs,
    get_gemini_api_key,
    load_pipeline_rules,
    load_truth,
    pick_font,
)


_VOICE_BANK_PATH = WORKSPACE_ROOT / "config" / "vn_voice_bank.json"

# 3-Mode Rhythm Profile Engine (Universal across all SKUs — ZERO slow-mo drag, ZERO loop jumps!)
RHYTHM_PROFILES = {
    "FAST": {
        "wps_target": (4.4, 5.0),
        "atempo_min": 1.04,
        "atempo_max": 1.14,
        "tail_pad_s": 0.04,
        "vspeed_min": 0.92,   # HARD physical floor: never stretch action slower than 0.92x!
        "vspeed_max": 1.15,
    },
    "MEDIUM": {
        "wps_target": (3.8, 4.4),
        "atempo_min": 1.00,
        "atempo_max": 1.12,
        "tail_pad_s": 0.08,
        "vspeed_min": 0.85,   # HARD physical floor: never stretch action slower than 0.85x!
        "vspeed_max": 1.10,
    },
    "SLOW": {
        "wps_target": (3.1, 3.7),
        "atempo_min": 0.96,
        "atempo_max": 1.04,
        "tail_pad_s": 0.22,
        "vspeed_min": 0.85,   # HARD physical floor aligned with standards_v1.json (>=0.85x)
        "vspeed_max": 1.02,
    },
}

_TTS_BACKUP_STUDIO = {
    "vn_saigon_mom": "Aoede",
    "vn_saigon_bestie": "Kore",
    "vn_genz_beauty": "Zephyr",
    "vn_hanoi_reviewer": "Leda",
    "vn_husband_tester": "Puck",
    "vn_warehouse_boss": "Charon",
    "vi-vn-training-5": "Aoede",
    "vi-vn-tutor-1": "Kore",
    "vi-vn-csagent-4": "Zephyr",
    "vi-vn-assistant-4": "Leda",
}


def resolve_voice_persona(spec: dict) -> dict:
    """Hard-bind Boss's locked `config/vn_voice_bank.json` personas (Saigon Mom / Fast Bestie / GenZ Beauty / etc.)."""
    pid = str(spec.get("persona_id") or "").strip()
    if _VOICE_BANK_PATH.exists():
        bank = json.loads(_VOICE_BANK_PATH.read_text(encoding="utf-8"))
        personas = bank.get("personas") or []
        if pid:
            for p in personas:
                if p.get("id") == pid:
                    return p
        # Fallback match by explicit voice_id if present in bank
        vid = str(spec.get("voice_id") or "").strip()
        for p in personas:
            if p.get("gemini_voice") == vid:
                return p
        if personas:
            return personas[0]
    return {
        "id": pid or "vn_saigon_mom",
        "name_zh": "西贡宝妈 · Chị Lan",
        "gemini_voice": spec.get("voice_id") or "vi-vn-training-5",
        "style_en": spec.get("voice_style") or "natural friendly Southern Vietnamese TikTok review, warm and lively crisp pace",
        "speed_factor": 1.08,
    }


async def _edge_tts_to_mp3(text: str, voice: str, rate: str, pitch: str, out_mp3: Path) -> None:
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
    await comm.save(str(out_mp3))


def _call_gemini_interactions_tts(api_key: str, model: str, voice: str, text: str, style: str) -> bytes:
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": DEFAULT_PROXY, "https": DEFAULT_PROXY})
    )
    content_item: dict = {"type": "text", "text": text}
    if style:
        content_item["annotations"] = [{"type": "speech_metadata", "style": style}]
    payload = {
        "model": model,
        "input": [{"type": "user_input", "content": [content_item]}],
        "response_format": {"type": "audio"},
        "generation_config": {"speech_config": [{"voice": voice}]},
    }
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/interactions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key, "Connection": "close"},
        method="POST",
    )
    with opener.open(req, timeout=50) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    for step in data.get("steps") or []:
        for c in step.get("content") or []:
            if c.get("type") == "audio" and c.get("data"):
                return base64.b64decode(c["data"])
    for out in data.get("outputs") or []:
        if out.get("type") == "audio" and out.get("data"):
            return base64.b64decode(out["data"])
    raise RuntimeError(f"Gemini TTS ({model}) returned no audio: {str(data)[:220]}")


def _call_gemini25_generate_tts(api_key: str, model: str, voice: str, text: str) -> bytes:
    """Official classic generateContent endpoint for gemini-2.5-flash-preview-tts (separate quota bucket!)."""
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": DEFAULT_PROXY, "https": DEFAULT_PROXY})
    )
    payload = {
        "contents": [{"parts": [{"text": f"Đọc tự nhiên giọng miền Nam Việt Nam, nhịp nhanh gọn lôi cuốn như review TikTok: {text}"}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
        },
    }
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key, "Connection": "close"},
        method="POST",
    )
    with opener.open(req, timeout=50) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    for cand in data.get("candidates") or []:
        for part in (cand.get("content") or {}).get("parts") or []:
            inline = part.get("inlineData") or {}
            if inline.get("data"):
                return base64.b64decode(inline["data"])
    raise RuntimeError(f"Gemini 2.5 generateContent TTS returned no audio: {str(data)[:220]}")


def _tts_beat(
    text: str,
    persona: dict,
    out_wav: Path,
    is_hook: bool = False,
    rhythm_mode: str = "MEDIUM",
    allow_edge_fallback: bool = False,
) -> tuple[float, str]:
    """Strict Google Gemini Native `vi-VN` TTS bound to Boss's locked `vn_voice_bank.json`:
      1) gemini-3.8-flash-tts      (native vi-VN, Boss locked persona, with polite RPM backoff)
      2) gemini-3.8-flash-lite-tts (separate quota bucket, native vi-VN)
      3) gemini-2.5-flash-preview-tts (classic :generateContent endpoint, separate quota bucket)
    NEVER silently falls back to robotic edge-tts unless `allow_edge_fallback=True`.
    Applies authentic UGC phone-mic EQ + compressor + dynamic snappy `atempo` (no slow dragging!).
    """
    if out_wav.exists() and out_wav.stat().st_size > 12_000:
        return _wav_duration(out_wav), f"cached:{persona.get('id')}"

    api_key = get_gemini_api_key()
    raw_wav = out_wav.with_suffix(".raw.wav")
    engine_used = ""

    voice_id = str(persona.get("gemini_voice") or "vi-vn-training-5")
    style = str(persona.get("style_en") or "natural warm Southern Vietnamese TikTok review, snappy upbeat pace")
    if is_hook:
        style = f"{style}, energetic scroll-stopping hook delivery"
    studio_v = _TTS_BACKUP_STUDIO.get(persona.get("id", ""), _TTS_BACKUP_STUDIO.get(voice_id, "Aoede"))

    tiers = [
        ("interactions", "gemini-3.8-flash-tts", voice_id, style),
        ("interactions", GEMINI_TTS_MODEL, voice_id, style),
        ("generate_content", "gemini-2.5-flash-preview-tts", studio_v, style),
    ]
    raw_bytes = None
    last_err = ""
    for retry_round in range(3):
        for api_kind, mod, vname, st in tiers:
            try:
                if api_kind == "interactions":
                    raw_bytes = _call_gemini_interactions_tts(api_key, mod, vname, text, st)
                else:
                    raw_bytes = _call_gemini25_generate_tts(api_key, mod, vname, text)
                engine_used = f"{mod}:{vname}({persona.get('id')})"
                time.sleep(2.2)  # Polite pacing to respect RPM smoothly
                break
            except urllib.error.HTTPError as e:
                last_err = f"HTTP {e.code} on {mod}"
                if e.code == 429:
                    print(f"    [TTS 429] {mod} RPM pause -> trying next Google Gemini tier...")
                    time.sleep(2.0)
                    continue
                print(f"    [TTS HTTP {e.code}] {mod} -> trying next Google Gemini tier...")
            except Exception as e:
                last_err = f"{mod}: {e}"
                print(f"    [TTS err] {mod}: {e} -> trying next Google Gemini tier...")
        if raw_bytes:
            break
        print("    [TTS RPM cooldown] Sleeping 14s before round-2 Google Gemini retry...")
        time.sleep(14.0)

    if raw_bytes:
        if raw_bytes[:4] == b"RIFF":
            raw_wav.write_bytes(raw_bytes)
        else:
            with wave.open(str(raw_wav), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(24000)
                wf.writeframes(raw_bytes)
    elif allow_edge_fallback:
        tmp_mp3 = out_wav.with_suffix(".edge.mp3")
        asyncio.run(_edge_tts_to_mp3(text, "vi-VN-HoaiMyNeural", "+15%", "+2Hz", tmp_mp3))
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(tmp_mp3), "-ar", "44100", "-ac", "1", str(raw_wav)],
            check=True,
        )
        tmp_mp3.unlink(missing_ok=True)
        engine_used = "edge-tts:vi-VN-HoaiMyNeural"
    else:
        raise RuntimeError(f"All Google Gemini TTS tiers failed ({last_err}); refusing silent downgrade to robotic edge-tts!")

    # Compute Rhythm-Profile-Locked TikTok UGC pace (prevents both sluggish dragging AND rushed >5.2 w/s speech!)
    prof = RHYTHM_PROFILES.get(rhythm_mode.upper(), RHYTHM_PROFILES["MEDIUM"])
    raw_dur = _wav_duration(raw_wav)
    n_words = max(4, len(text.split()))
    raw_wps = n_words / max(0.5, raw_dur)
    target_wps_lo, target_wps_hi = prof["wps_target"]
    target_wps = (target_wps_lo + target_wps_hi) / 2.0 + (0.15 if is_hook else 0.0)
    ideal_speed = target_wps / max(1.5, raw_wps)
    speed = max(prof["atempo_min"], min(prof["atempo_max"], round(ideal_speed, 3)))
    tail_pad = prof["tail_pad_s"]

    # Strip dead lead/tail + compress long internal pauses (>0.22s) + UGC phone-mic presence EQ + -14 LUFS loudnorm
    af_chain = (
        f"silenceremove=start_periods=1:start_silence=0.02:start_threshold=-38dB:"
        f"stop_periods=-1:stop_duration=0.22:stop_threshold=-36dB,"
        f"areverse,silenceremove=start_periods=1:start_silence=0.03:start_threshold=-38dB,areverse,"
        f"atempo={speed:.3f},"
        f"highpass=f=85,equalizer=f=2800:t=q:w=1.3:g=1.8,"
        f"acompressor=threshold=-16dB:ratio=2.4:attack=8:release=75,"
        f"apad=pad_dur={tail_pad:.2f},loudnorm=I=-14:TP=-1.5:LRA=7"
    )
    subprocess.run(
        [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(raw_wav), "-af", af_chain, "-ar", "44100", "-ac", "1", str(out_wav)],
        check=True,
    )
    raw_wav.unlink(missing_ok=True)
    return _wav_duration(out_wav), engine_used


def _wav_duration(wav_path: Path) -> float:
    with wave.open(str(wav_path), "rb") as wf:
        return round(wf.getnframes() / float(wf.getframerate()), 3)


def _probe_dur(path: Path) -> float:
    pr = subprocess.run(
        [FFMPEG, "-hide_banner", "-i", str(path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", pr.stderr or "")
    return round(int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)), 3) if m else 3.5


def _wrap_vi_lines(text: str, font: ImageFont.FreeTypeFont, max_w: int, draw: ImageDraw.ImageDraw) -> list[str]:
    """Wrap Vietnamese text into lines without silently truncating overflow lines."""
    words = text.strip().split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        bbox = draw.textbbox((0, 0), cand, font=font)
        if (bbox[2] - bbox[0]) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _fit_vi_lines_strict(
    text: str,
    max_w: int,
    draw: ImageDraw.ImageDraw,
    font_sizes: tuple[int, ...],
    max_lines: int = 2,
    bold: bool = True,
    label: str = "Subtitle",
) -> tuple[ImageFont.FreeTypeFont, list[str]]:
    """Auto-shrink font across `font_sizes` to fit `<= max_lines` within `max_w`, raising ValueError on overflow."""
    last_lines: list[str] = []
    for fsz in font_sizes:
        font = ImageFont.truetype(pick_font(bold), fsz)
        lines = _wrap_vi_lines(text, font, max_w, draw)
        last_lines = lines
        widths = [draw.textbbox((0, 0), ln, font=font)[2] - draw.textbbox((0, 0), ln, font=font)[0] for ln in lines]
        if len(lines) <= max_lines and all(w <= max_w for w in widths):
            return font, lines
    raise ValueError(
        f"{label} exceeds {max_lines} lines ({len(last_lines)} lines) or max_w={max_w}px "
        f"even at min font {font_sizes[-1]}px: {text!r}"
    )


def _render_subtitle_overlay(
    subtitle_text: str,
    top_hook_badge: str | None,
    out_png: Path,
    highlight_color: tuple[int, int, int, int] = (255, 232, 92, 255),
    y_top: int = UI_SAFE_SUB_Y_TOP,
    y_bot: int = UI_SAFE_SUB_Y_BOT,
    x_left: int = UI_SAFE_SUB_X_LEFT,
    x_right: int = UI_SAFE_SUB_X_RIGHT,
) -> Path:
    """
    Create 720x1280 RGBA overlay strictly inside TikTok UI Safe-Zone (and strictly inside
    the 480x456 white-bordered viewport when rendering half_card_* templates!).
    """
    img = Image.new("RGBA", (OUT_W, OUT_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Optional crisp top hook pill (ONLY on Beat 1, Y=172..224, strictly inside x_left..x_right <= 580!)
    if top_hook_badge:
        max_badge_w = min(524, x_right - x_left)
        for bsz in (26, 24, 22, 20, 18):
            f_badge = ImageFont.truetype(pick_font(True), bsz)
            bb = draw.textbbox((0, 0), top_hook_badge, font=f_badge)
            if (bb[2] - bb[0]) + 36 <= max_badge_w or bsz == 18:
                break
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        pw = min(max_badge_w, tw + 36)
        ph = th + 22
        cx_b = (x_left + x_right) // 2
        x0 = max(x_left, cx_b - pw // 2)
        if x0 + pw > x_right:
            x0 = x_right - pw
        y0 = 172
        draw.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=16, fill=(230, 57, 70, 230))
        btx = x0 + (pw - tw) // 2 - bb[0]
        bty = y0 + (ph - th) // 2 - bb[1]
        draw.text((btx, bty), top_hook_badge, fill=(255, 255, 255, 255), font=f_badge)

    # Safe-zone subtitle pill strictly within x_left..x_right and y_top..y_bot (NO silent truncation!)
    band_w = x_right - x_left
    band_h = y_bot - y_top
    max_text_w = band_w - 32
    if band_w <= 470:
        sz_ladder = (24, 22, 20, 18, 16)
    elif band_h <= 88:
        sz_ladder = (28, 25, 23, 21, 19, 17, 16)
    else:
        sz_ladder = (30, 27, 25, 23, 21, 19, 17, 16)
    f_sub, lines = _fit_vi_lines_strict(
        subtitle_text,
        max_w=max_text_w,
        draw=draw,
        font_sizes=sz_ladder,
        max_lines=2,
        bold=True,
        label="Subtitle",
    )
    if len(lines) == 2 and f_sub.size == sz_ladder[0] and len(sz_ladder) > 1:
        f_sub, lines = _fit_vi_lines_strict(
            subtitle_text,
            max_w=max_text_w,
            draw=draw,
            font_sizes=sz_ladder[1:],
            max_lines=2,
            bold=True,
            label="Subtitle",
        )

    line_bboxes = [draw.textbbox((0, 0), ln, font=f_sub) for ln in lines]
    line_widths = [bb[2] - bb[0] for bb in line_bboxes]
    line_heights = [bb[3] - bb[1] for bb in line_bboxes]

    line_gap = 6
    total_text_h = sum(line_heights) + line_gap * max(0, len(lines) - 1)
    box_w = min(band_w, max(line_widths) + 34)
    box_h = min(band_h, total_text_h + 24)

    cx = (x_left + x_right) // 2
    cy = (y_top + y_bot) // 2
    bx0 = max(x_left, cx - box_w // 2)
    by0 = max(y_top, cy - box_h // 2)
    bx1 = min(x_right, bx0 + box_w)
    by1 = min(y_bot, by0 + box_h)

    draw.rounded_rectangle(
        [bx0, by0, bx1, by1],
        radius=16,
        fill=(14, 18, 26, 208),
        outline=(255, 255, 255, 45),
        width=1,
    )

    cur_y = by0 + (box_h - total_text_h) // 2
    for idx, ln in enumerate(lines):
        tw = line_widths[idx]
        bb = line_bboxes[idx]
        tx = bx0 + (box_w - tw) // 2 - bb[0]
        ty = cur_y - bb[1]
        color = highlight_color if idx == 0 and len(lines) == 1 else (255, 255, 255, 255)
        if any(k in ln.upper() for k in ["64K", "107K", "44K", "70K", "50%", "KHÔNG ĐAU", "SẠCH MỊN", "GIỎ HÀNG"]):
            color = highlight_color
        draw.text((tx + 2, ty + 2), ln, fill=(0, 0, 0, 210), font=f_sub)
        draw.text((tx, ty), ln, fill=color, font=f_sub)
        cur_y += line_heights[idx] + line_gap

    img.save(out_png, "PNG")
    return out_png


def load_b2_layout_rules() -> dict:
    """Read `b2_layout` directly from `video_factory_v2/pipeline_rules_v1.json`."""
    defaults = {
        "video_y": [0, 832],
        "fade_y": [690, 832],
        "copy_y": [735, 900],
        "copy_x": [40, 580],
        "blank_below_y": 910,
        "per_beat_subtitles": False,
    }
    try:
        rules = load_pipeline_rules()
        b2 = dict(defaults)
        b2.update(rules.get("b2_layout") or {})
        return b2
    except Exception:
        return defaults


def _render_b2_top65_overlay(
    headline: str,
    selling_point: str,
    price_line: str,
    out_png: Path,
    bg_rgb: tuple[int, int, int] = (10, 128, 122),
    b2_layout: dict | None = None,
) -> tuple[Path, dict]:
    """
    Build Store-A B2 Top-65% seamless fade overlay (`half_card_b2_top65`) strictly reading `b2_layout`:
      - Canvas 720x1280 RGBA
      - Y = 0 .. fade_y[0]-1 (0..689): 100% transparent unobstructed live video (ZERO white box/border!)
      - Y = fade_y[0] .. fade_y[1] (690..832): smooth monotonic alpha fade 0 -> 255 into `bg_rgb`
      - Y = fade_y[1]+1 .. 1279 (833..1279): solid `bg_rgb`
      - Static copy strictly inside X in copy_x ([40, 580]) and Y in copy_y ([735, 900]):
          * 2-line bold white headline
          * 1-line selling point
          * 1-line yellow price pill (no white box/border)
      - HARD INVARIANT: Y >= blank_below_y (910..1279) is 100% uniform solid `bg_rgb` (zero copy/pills/lines)!
    """
    cfg = b2_layout or load_b2_layout_rules()
    fade_y0, fade_y1 = int(cfg["fade_y"][0]), int(cfg["fade_y"][1])
    copy_x0, copy_x1 = int(cfg["copy_x"][0]), int(cfg["copy_x"][1])
    copy_y0, copy_y1 = int(cfg["copy_y"][0]), int(cfg["copy_y"][1])
    blank_below_y = int(cfg["blank_below_y"])
    assert copy_y1 < blank_below_y, f"b2_layout copy_y1={copy_y1} must be < blank_below_y={blank_below_y}"

    # 1) Build smooth vertical gradient + solid lower canvas (0 hard borders, 0 white boxes)
    grad_layer = Image.new("RGBA", (OUT_W, OUT_H), (bg_rgb[0], bg_rgb[1], bg_rgb[2], 0))
    gdraw = ImageDraw.Draw(grad_layer)
    fade_span = max(1, fade_y1 - fade_y0)
    for y in range(fade_y0, fade_y1 + 1):
        t = (y - fade_y0) / float(fade_span)
        alpha = int(round(255.0 * (t ** 1.15)))
        alpha = max(0, min(255, alpha))
        gdraw.line([(0, y), (OUT_W - 1, y)], fill=(bg_rgb[0], bg_rgb[1], bg_rgb[2], alpha))
    gdraw.rectangle([0, fade_y1 + 1, OUT_W - 1, OUT_H - 1], fill=(bg_rgb[0], bg_rgb[1], bg_rgb[2], 255))

    # 2) Render static copy onto an isolated transparent layer so exact pixel bbox is provably bounded
    copy_layer = Image.new("RGBA", (OUT_W, OUT_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(copy_layer)
    # Reserve 2px right margin for drop-shadow so even shadow pixels stay strictly <= copy_x1
    copy_max_w = (copy_x1 - copy_x0) - 2
    shadow_col = (4, 42, 40, 225)

    # Headline (max 2 lines)
    f_head, hl_lines = _fit_vi_lines_strict(
        headline,
        max_w=copy_max_w,
        draw=draw,
        font_sizes=(30, 28, 26, 24, 22, 20),
        max_lines=2,
        bold=True,
        label="B2 Headline",
    )
    hl_bboxes = [draw.textbbox((0, 0), ln, font=f_head) for ln in hl_lines]
    hl_heights = [bb[3] - bb[1] for bb in hl_bboxes]

    # Selling point (1 line)
    f_sell, sell_lines = _fit_vi_lines_strict(
        selling_point,
        max_w=copy_max_w,
        draw=draw,
        font_sizes=(21, 20, 19, 18, 17, 16, 15),
        max_lines=1,
        bold=True,
        label="B2 SellingPoint",
    )
    sell_bb = draw.textbbox((0, 0), sell_lines[0], font=f_sell)
    sell_h = sell_bb[3] - sell_bb[1]

    # Price pill (1 line)
    pill_pad_x = 18
    f_price, price_lines = _fit_vi_lines_strict(
        price_line,
        max_w=copy_max_w - pill_pad_x * 2,
        draw=draw,
        font_sizes=(23, 21, 19, 17, 16),
        max_lines=1,
        bold=True,
        label="B2 PriceLine",
    )
    price_bb = draw.textbbox((0, 0), price_lines[0], font=f_price)
    ptw, pth = price_bb[2] - price_bb[0], price_bb[3] - price_bb[1]
    pill_h = max(36, pth + 16)
    pill_w = min(copy_x1 - copy_x0, ptw + pill_pad_x * 2)

    # Vertical stack strictly inside [copy_y0, copy_y1] (165px budget)
    hl_gap = 6
    gap_after_hl = 10
    gap_after_sell = 10
    total_h = sum(hl_heights) + hl_gap * max(0, len(hl_lines) - 1) + gap_after_hl + sell_h + gap_after_sell + pill_h
    avail_h = copy_y1 - copy_y0
    if total_h > avail_h:
        gap_after_hl = 6
        gap_after_sell = 6
        hl_gap = 4
        pill_h = max(32, pth + 12)
        total_h = sum(hl_heights) + hl_gap * max(0, len(hl_lines) - 1) + gap_after_hl + sell_h + gap_after_sell + pill_h
    if total_h > avail_h:
        raise ValueError(f"B2 copy block height {total_h}px exceeds copy_y band {avail_h}px ({copy_y0}..{copy_y1})")

    cur_y = copy_y0 + max(2, (avail_h - total_h) // 2)
    for idx, (ln, bb, lh) in enumerate(zip(hl_lines, hl_bboxes, hl_heights)):
        tx = copy_x0 - bb[0]
        ty = cur_y - bb[1]
        draw.text((tx + 2, ty + 2), ln, fill=shadow_col, font=f_head)
        draw.text((tx, ty), ln, fill=(255, 255, 255, 255), font=f_head)
        cur_y += lh + (hl_gap if idx < len(hl_lines) - 1 else 0)

    cur_y += gap_after_hl
    stx = copy_x0 - sell_bb[0]
    sty = cur_y - sell_bb[1]
    draw.text((stx + 1, sty + 1), sell_lines[0], fill=shadow_col, font=f_sell)
    draw.text((stx, sty), sell_lines[0], fill=(228, 255, 248, 255), font=f_sell)
    cur_y += sell_h + gap_after_sell

    # Rounded yellow price accent pill (NO white border, strictly inside copy_x & copy_y)
    px0 = copy_x0
    py0 = cur_y
    px1 = min(copy_x1, px0 + pill_w)
    py1 = min(copy_y1, py0 + pill_h)
    draw.rounded_rectangle([px0, py0, px1, py1], radius=12, fill=(255, 232, 92, 255))
    ptx = px0 + ((px1 - px0) - ptw) // 2 - price_bb[0]
    pty = py0 + ((py1 - py0) - pth) // 2 - price_bb[1]
    draw.text((ptx, pty), price_lines[0], fill=(10, 56, 54, 255), font=f_price)

    copy_bbox = copy_layer.getbbox()
    assert copy_bbox is not None, "B2 copy layer rendered empty!"
    if not (copy_bbox[0] >= copy_x0 and copy_bbox[1] >= copy_y0 and copy_bbox[2] <= copy_x1 + 1 and copy_bbox[3] <= copy_y1 + 1):
        raise AssertionError(
            f"B2 copy_bbox {copy_bbox} escaped copy bounds X=[{copy_x0},{copy_x1}] Y=[{copy_y0},{copy_y1}]!"
        )
    assert copy_bbox[3] <= blank_below_y, f"B2 copy reached Y={copy_bbox[3]} >= blank_below_y={blank_below_y}!"

    out_img = Image.alpha_composite(grad_layer, copy_layer)

    # Hard pixel proof: Y >= blank_below_y MUST be 100% pure uniform bg_rgb!
    below = out_img.crop((0, blank_below_y, OUT_W, OUT_H))
    colors = below.getcolors(maxcolors=4)
    expected_px = (bg_rgb[0], bg_rgb[1], bg_rgb[2], 255)
    expected_cnt = OUT_W * (OUT_H - blank_below_y)
    if colors != [(expected_cnt, expected_px)]:
        raise AssertionError(f"B2 blank_below_y={blank_below_y} invariant violated! colors={colors}")

    out_img.save(out_png, "PNG")
    audit = {
        "video_y": list(cfg["video_y"]),
        "fade_y": [fade_y0, fade_y1],
        "copy_x": [copy_x0, copy_x1],
        "copy_y": [copy_y0, copy_y1],
        "blank_below_y": blank_below_y,
        "per_beat_subtitles": bool(cfg.get("per_beat_subtitles", False)),
        "bg_rgb": list(bg_rgb),
        "copy_pixel_bbox": list(copy_bbox),
        "blank_below_y_verified_solid": True,
        "headline_lines": hl_lines,
        "selling_point_line": sell_lines[0],
        "price_line": price_lines[0],
    }
    return out_png, audit


def _render_half_card_header(
    theme: str,
    badge: str,
    headline: str,
    bullets: list[str],
    price_line: str,
    out_png: Path,
) -> Path:
    """
    Boss-approved Teal / Coral top half-card (720x460).
    Clean typography, zero visual clutter, exact live pricing from truth.json.
    """
    card_h = 428
    if theme == "teal":
        bg_top = (10, 128, 122)
        accent = (255, 232, 92)
        badge_bg = (6, 86, 82)
        price_bg = (255, 232, 92)
        price_fg = (12, 56, 54)
    else:  # coral
        bg_top = (224, 92, 96)
        accent = (255, 240, 120)
        badge_bg = (165, 42, 48)
        price_bg = (255, 242, 130)
        price_fg = (120, 22, 26)

    img = Image.new("RGB", (OUT_W, card_h), bg_top)
    draw = ImageDraw.Draw(img)

    # Soft bottom divider bar
    draw.rectangle([0, card_h - 6, OUT_W, card_h], fill=(255, 255, 255))

    f_badge = ImageFont.truetype(pick_font(True), 22)
    f_head = ImageFont.truetype(pick_font(True), 34)
    f_bul = ImageFont.truetype(pick_font(False), 22)
    f_price = ImageFont.truetype(pick_font(True), 25)

    # Top badge safely below TikTok status/header (Y=132)
    bb = draw.textbbox((0, 0), badge, font=f_badge)
    bw = (bb[2] - bb[0]) + 34
    draw.rounded_rectangle([32, 130, 32 + bw, 168], radius=14, fill=badge_bg)
    draw.text((49, 137), badge, fill=accent, font=f_badge)

    # Headline (max 2 lines, auto-shrink & error on overflow — zero silent truncation!)
    f_head, hl_lines = _fit_vi_lines_strict(
        headline,
        max_w=OUT_W - 64,
        draw=draw,
        font_sizes=(34, 32, 30, 28, 26, 24, 22),
        max_lines=2,
        bold=True,
        label="HalfCard Headline",
    )
    y = 178
    for ln in hl_lines:
        draw.text((32, y), ln, fill=(255, 255, 255), font=f_head)
        y += 40

    # 2 clean concise bullets (use crisp "•" bullet supported 100% by Arial/Segoe Vietnamese fonts!)
    y += 4
    for b in bullets[:2]:
        f_bul, b_lines = _fit_vi_lines_strict(
            f"• {b}",
            max_w=OUT_W - 64,
            draw=draw,
            font_sizes=(21, 20, 19, 18, 17, 16, 15),
            max_lines=1,
            bold=True,
            label="HalfCard Bullet",
        )
        draw.text((34, y), b_lines[0], fill=(252, 254, 255), font=f_bul)
        y += 30

    # Price anchor pill (auto-shrink font so wide multi-SKU price lines NEVER clip the right edge!)
    py0 = card_h - 56
    pill_max_w = OUT_W - 64
    pill_h = 42
    for psz in (25, 23, 21, 19, 17, 15):
        f_price = ImageFont.truetype(pick_font(True), psz)
        pb = draw.textbbox((0, 0), price_line, font=f_price)
        if (pb[2] - pb[0]) + 32 <= pill_max_w or psz == 15:
            break
    ptw, pth = pb[2] - pb[0], pb[3] - pb[1]
    pw = min(pill_max_w, ptw + 36)
    draw.rounded_rectangle([32, py0, 32 + pw, py0 + pill_h], radius=14, fill=price_bg)
    ptx = 32 + (pw - ptw) // 2 - pb[0]
    pty = py0 + (pill_h - pth) // 2 - pb[1]
    draw.text((ptx, pty), price_line, fill=price_fg, font=f_price)

    img.save(out_png, "PNG")
    return out_png


def load_b2_layout_rules() -> dict:
    """Read `b2_layout` directly from `video_factory_v2/pipeline_rules_v1.json`."""
    defaults = {
        "video_y": [0, 832],
        "fade_y": [690, 832],
        "copy_y": [735, 900],
        "copy_x": [40, 580],
        "blank_below_y": 910,
        "per_beat_subtitles": False,
    }
    try:
        rules = load_pipeline_rules()
        b2 = dict(defaults)
        b2.update(rules.get("b2_layout") or {})
        return b2
    except Exception:
        return defaults


def _render_b2_top65_overlay(
    headline: str,
    selling_point: str,
    price_line: str,
    out_png: Path,
    bg_rgb: tuple[int, int, int] = (10, 128, 122),
    b2_layout: dict | None = None,
) -> tuple[Path, dict]:
    """
    Build Store-A B2 Top-65% seamless fade overlay (`half_card_b2_top65`) strictly reading `b2_layout`:
      - Canvas 720x1280 RGBA
      - Y = 0 .. fade_y[0]-1 (0..689): 100% transparent unobstructed live video (ZERO white box/border!)
      - Y = fade_y[0] .. fade_y[1] (690..832): smooth monotonic alpha fade 0 -> 255 into `bg_rgb`
      - Y = fade_y[1]+1 .. 1279 (833..1279): solid `bg_rgb`
      - Static copy strictly inside X in copy_x ([40, 580]) and Y in copy_y ([735, 900]):
          * 2-line bold white headline
          * 1-line selling point
          * 1-line yellow price pill (no white box/border)
      - HARD INVARIANT: Y >= blank_below_y (910..1279) is 100% uniform solid `bg_rgb` (zero copy/pills/lines)!
    """
    cfg = b2_layout or load_b2_layout_rules()
    fade_y0, fade_y1 = int(cfg["fade_y"][0]), int(cfg["fade_y"][1])
    copy_x0, copy_x1 = int(cfg["copy_x"][0]), int(cfg["copy_x"][1])
    copy_y0, copy_y1 = int(cfg["copy_y"][0]), int(cfg["copy_y"][1])
    blank_below_y = int(cfg["blank_below_y"])
    assert copy_y1 < blank_below_y, f"b2_layout copy_y1={copy_y1} must be < blank_below_y={blank_below_y}"

    # 1) Build smooth vertical gradient + solid lower canvas (0 hard borders, 0 white boxes)
    grad_layer = Image.new("RGBA", (OUT_W, OUT_H), (bg_rgb[0], bg_rgb[1], bg_rgb[2], 0))
    gdraw = ImageDraw.Draw(grad_layer)
    fade_span = max(1, fade_y1 - fade_y0)
    for y in range(fade_y0, fade_y1 + 1):
        t = (y - fade_y0) / float(fade_span)
        alpha = int(round(255.0 * (t ** 1.15)))
        alpha = max(0, min(255, alpha))
        gdraw.line([(0, y), (OUT_W - 1, y)], fill=(bg_rgb[0], bg_rgb[1], bg_rgb[2], alpha))
    gdraw.rectangle([0, fade_y1 + 1, OUT_W - 1, OUT_H - 1], fill=(bg_rgb[0], bg_rgb[1], bg_rgb[2], 255))

    # 2) Render static copy onto an isolated transparent layer so exact pixel bbox is provably bounded
    copy_layer = Image.new("RGBA", (OUT_W, OUT_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(copy_layer)
    # Reserve 2px right margin for drop-shadow so even shadow pixels stay strictly <= copy_x1
    copy_max_w = (copy_x1 - copy_x0) - 2
    shadow_col = (4, 42, 40, 225)

    # Headline (max 2 lines)
    f_head, hl_lines = _fit_vi_lines_strict(
        headline,
        max_w=copy_max_w,
        draw=draw,
        font_sizes=(30, 28, 26, 24, 22, 20),
        max_lines=2,
        bold=True,
        label="B2 Headline",
    )
    hl_bboxes = [draw.textbbox((0, 0), ln, font=f_head) for ln in hl_lines]
    hl_heights = [bb[3] - bb[1] for bb in hl_bboxes]

    # Selling point (1 line)
    f_sell, sell_lines = _fit_vi_lines_strict(
        selling_point,
        max_w=copy_max_w,
        draw=draw,
        font_sizes=(21, 20, 19, 18, 17, 16, 15),
        max_lines=1,
        bold=True,
        label="B2 SellingPoint",
    )
    sell_bb = draw.textbbox((0, 0), sell_lines[0], font=f_sell)
    sell_h = sell_bb[3] - sell_bb[1]

    # Price pill (1 line)
    pill_pad_x = 18
    f_price, price_lines = _fit_vi_lines_strict(
        price_line,
        max_w=copy_max_w - pill_pad_x * 2,
        draw=draw,
        font_sizes=(23, 21, 19, 17, 16),
        max_lines=1,
        bold=True,
        label="B2 PriceLine",
    )
    price_bb = draw.textbbox((0, 0), price_lines[0], font=f_price)
    ptw, pth = price_bb[2] - price_bb[0], price_bb[3] - price_bb[1]
    pill_h = max(36, pth + 16)
    pill_w = min(copy_x1 - copy_x0, ptw + pill_pad_x * 2)

    # Vertical stack strictly inside [copy_y0, copy_y1] (165px budget)
    hl_gap = 6
    gap_after_hl = 10
    gap_after_sell = 10
    total_h = sum(hl_heights) + hl_gap * max(0, len(hl_lines) - 1) + gap_after_hl + sell_h + gap_after_sell + pill_h
    avail_h = copy_y1 - copy_y0
    if total_h > avail_h:
        gap_after_hl = 6
        gap_after_sell = 6
        hl_gap = 4
        pill_h = max(32, pth + 12)
        total_h = sum(hl_heights) + hl_gap * max(0, len(hl_lines) - 1) + gap_after_hl + sell_h + gap_after_sell + pill_h
    if total_h > avail_h:
        raise ValueError(f"B2 copy block height {total_h}px exceeds copy_y band {avail_h}px ({copy_y0}..{copy_y1})")

    cur_y = copy_y0 + max(2, (avail_h - total_h) // 2)
    for idx, (ln, bb, lh) in enumerate(zip(hl_lines, hl_bboxes, hl_heights)):
        tx = copy_x0 - bb[0]
        ty = cur_y - bb[1]
        draw.text((tx + 2, ty + 2), ln, fill=shadow_col, font=f_head)
        draw.text((tx, ty), ln, fill=(255, 255, 255, 255), font=f_head)
        cur_y += lh + (hl_gap if idx < len(hl_lines) - 1 else 0)

    cur_y += gap_after_hl
    stx = copy_x0 - sell_bb[0]
    sty = cur_y - sell_bb[1]
    draw.text((stx + 1, sty + 1), sell_lines[0], fill=shadow_col, font=f_sell)
    draw.text((stx, sty), sell_lines[0], fill=(228, 255, 248, 255), font=f_sell)
    cur_y += sell_h + gap_after_sell

    # Rounded yellow price accent pill (NO white border, strictly inside copy_x & copy_y)
    px0 = copy_x0
    py0 = cur_y
    px1 = min(copy_x1, px0 + pill_w)
    py1 = min(copy_y1, py0 + pill_h)
    draw.rounded_rectangle([px0, py0, px1, py1], radius=12, fill=(255, 232, 92, 255))
    ptx = px0 + ((px1 - px0) - ptw) // 2 - price_bb[0]
    pty = py0 + ((py1 - py0) - pth) // 2 - price_bb[1]
    draw.text((ptx, pty), price_lines[0], fill=(10, 56, 54, 255), font=f_price)

    copy_bbox = copy_layer.getbbox()
    assert copy_bbox is not None, "B2 copy layer rendered empty!"
    if not (copy_bbox[0] >= copy_x0 and copy_bbox[1] >= copy_y0 and copy_bbox[2] <= copy_x1 + 1 and copy_bbox[3] <= copy_y1 + 1):
        raise AssertionError(
            f"B2 copy_bbox {copy_bbox} escaped copy bounds X=[{copy_x0},{copy_x1}] Y=[{copy_y0},{copy_y1}]!"
        )
    assert copy_bbox[3] <= blank_below_y, f"B2 copy reached Y={copy_bbox[3]} >= blank_below_y={blank_below_y}!"

    out_img = Image.alpha_composite(grad_layer, copy_layer)

    # Hard pixel proof: Y >= blank_below_y MUST be 100% pure uniform bg_rgb!
    below = out_img.crop((0, blank_below_y, OUT_W, OUT_H))
    colors = below.getcolors(maxcolors=4)
    expected_px = (bg_rgb[0], bg_rgb[1], bg_rgb[2], 255)
    expected_cnt = OUT_W * (OUT_H - blank_below_y)
    if colors != [(expected_cnt, expected_px)]:
        raise AssertionError(f"B2 blank_below_y={blank_below_y} invariant violated! colors={colors}")

    out_img.save(out_png, "PNG")
    audit = {
        "video_y": list(cfg["video_y"]),
        "fade_y": [fade_y0, fade_y1],
        "copy_x": [copy_x0, copy_x1],
        "copy_y": [copy_y0, copy_y1],
        "blank_below_y": blank_below_y,
        "per_beat_subtitles": bool(cfg.get("per_beat_subtitles", False)),
        "bg_rgb": list(bg_rgb),
        "copy_pixel_bbox": list(copy_bbox),
        "blank_below_y_verified_solid": True,
        "headline_lines": hl_lines,
        "selling_point_line": sell_lines[0],
        "price_line": price_lines[0],
    }
    return out_png, audit


def _select_shots_for_video(
    tagged_shots: list[dict],
    usage_map: dict[str, int],
    roles_order: list[str],
    preferred_lighting: str | None = None,
    avoid_shot_ids: set[str] | None = None,
) -> list[dict]:
    avoid = set(avoid_shot_ids or set())
    avail = [
        s for s in tagged_shots
        if s.get("role") in ("H", "D", "R", "C")
        and usage_map.get(s["shot_id"], 0) < MAX_USES_PER_SHOT
        and s["shot_id"] not in avoid
        and Path(s["path"]).exists()
    ]
    chosen: list[dict] = []
    used_this_vid: set[str] = set()
    anchor_src: str | None = None
    anchor_light: str | None = preferred_lighting

    for role in roles_order:
        cands = [s for s in avail if s["role"] == role and s["shot_id"] not in used_this_vid]
        if not cands:
            # Fallback to any usable role except duplicate
            cands = [s for s in avail if s["shot_id"] not in used_this_vid]
        if not cands:
            raise RuntimeError(f"Not enough unused clean shots for role {role}!")

        def _rank(s: dict) -> tuple:
            same_src = 1 if (anchor_src and s["source_vid"] == anchor_src) else 0
            same_light = 1 if (anchor_light and s.get("lighting_group") == anchor_light) else 0
            score = float(s.get("score", 7))
            uses = usage_map.get(s["shot_id"], 0)
            # Prefer high visual score + lighting/source consistency + fewer prior uses
            return (same_light, same_src, score, -uses)

        cands.sort(key=_rank, reverse=True)
        pick = cands[0]
        chosen.append(pick)
        used_this_vid.add(pick["shot_id"])
        if anchor_src is None:
            anchor_src = pick["source_vid"]
        if anchor_light is None:
            anchor_light = pick.get("lighting_group")

    return chosen


def _select_auto_relay_extras(
    beat_shots: list[dict],
    tagged_shots: list[dict],
    usage_map: dict[str, int] | None = None,
    allow_cross_source: bool = False,
) -> list[dict]:
    """Select eligible auto-relay backup shots strictly enforcing MAX_USES_PER_SHOT and same-source lock."""
    used_ids = {s["shot_id"] for s in beat_shots}
    anchor_src = beat_shots[0].get("source_vid") if beat_shots else None
    anchor_light = beat_shots[0].get("lighting_group") if beat_shots else None
    extras = [
        s for s in tagged_shots
        if s.get("role") in ("H", "D", "R", "C")
        and s["shot_id"] not in used_ids
        and (usage_map is None or usage_map.get(s["shot_id"], 0) < MAX_USES_PER_SHOT)
        and (allow_cross_source or (anchor_src is not None and s.get("source_vid") == anchor_src))
        and Path(s["path"]).exists()
    ]
    extras.sort(
        key=lambda s: (
            1 if s.get("source_vid") == anchor_src else 0,
            1 if s.get("lighting_group") == anchor_light else 0,
            float(s.get("score", 7)),
            -(usage_map.get(s["shot_id"], 0) if usage_map else 0),
        ),
        reverse=True,
    )
    return extras


def _build_realtime_visual_relay(
    beat_shots: list[dict],
    seg_dur: float,
    vspeed_min: float,
    vspeed_max: float,
    rhythm_mode: str,
    tagged_shots: list[dict],
    out_raw_video: Path,
    work_dir: Path,
    beat_idx: int,
    usage_map: dict[str, int] | None = None,
    allow_cross_source: bool = False,
) -> tuple[Path, list[dict]]:
    """
    Build ONE seamless real-time visual track matching `seg_dur` strictly within
    `vspeed_min..vspeed_max` (0.85x..1.15x) — ZERO slow-motion drag and ZERO loop jumps!
    If a single shot is physically shorter than `seg_dur * vspeed_min`, automatically relays
    ONLY through non-duplicate, under-MAX_USES_PER_SHOT, SAME-SOURCE clean shots (refusing
    silent cross-creator face-swaps!).
    """
    relay = list(beat_shots)
    if usage_map is not None:
        for s in relay:
            if usage_map.get(s["shot_id"], 0) >= MAX_USES_PER_SHOT:
                raise RuntimeError(
                    f"Beat {beat_idx}: shot {s['shot_id']} already reached MAX_USES_PER_SHOT={MAX_USES_PER_SHOT}!"
                )
    relay_durs = [_probe_dur(Path(s["path"])) for s in relay]

    # Auto-append extra real-time relay shots strictly same-source + under MAX_USES_PER_SHOT
    while sum(relay_durs) < seg_dur * vspeed_min:
        extras = _select_auto_relay_extras(
            relay,
            tagged_shots,
            usage_map=usage_map,
            allow_cross_source=allow_cross_source,
        )
        if not extras:
            break
        pick = extras[0]
        relay.append(pick)
        relay_durs.append(_probe_dur(Path(pick["path"])))

    if sum(relay_durs) < seg_dur * vspeed_min - 0.02:
        raise RuntimeError(
            f"Beat {beat_idx}: same-source shots {[s['shot_id'] for s in relay]} "
            f"(total {sum(relay_durs):.2f}s) too short for seg_dur={seg_dur:.2f}s at vspeed_min={vspeed_min:.2f} "
            f"(refusing silent cross-creator face-swap or violating MAX_USES_PER_SHOT={MAX_USES_PER_SHOT}!). "
            f"Tighten spoken_vi or specify explicit same-source relay_shot_ids."
        )

    total_phys = max(0.5, sum(relay_durs))
    sub_parts: list[Path] = []
    relay_logs: list[dict] = []

    if len(relay) == 1 and total_phys >= seg_dur:
        # Single shot longer than beat -> trim cleanly at 1.0x real-time (FAST trims into peak center!)
        s0 = relay[0]
        trim_start = round(min(0.35, (total_phys - seg_dur) * 0.35), 3) if rhythm_mode == "FAST" else 0.0
        subprocess.run(
            [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{trim_start:.3f}", "-t", f"{seg_dur:.3f}",
                "-i", str(s0["path"]),
                "-vf", f"scale={OUT_W}:{OUT_H}:force_original_aspect_ratio=increase,crop={OUT_W}:{OUT_H},fps={OUT_FPS}",
                "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                str(out_raw_video),
            ],
            check=True,
        )
        relay_logs.append({"shot_id": s0["shot_id"], "raw_dur": round(total_phys, 2), "play_dur": round(seg_dur, 2), "vspeed": 1.0})
        return out_raw_video, relay_logs

    # Multi-shot real-time relay (or mild <=15% rate fit within vspeed_min..vspeed_max)
    # Allocate exact time proportionally to each shot's real duration so EVERY sub-shot stays in real-time!
    remaining = seg_dur
    for r_idx, (s, rdur) in enumerate(zip(relay, relay_durs), 1):
        if r_idx == len(relay):
            alloc = max(0.6, remaining)
        else:
            alloc = round(seg_dur * (rdur / total_phys), 3)
            remaining = round(remaining - alloc, 3)

        # Compute playback speed for this sub-shot, clamped cleanly
        if alloc <= rdur - 0.03:
            # Trim cleanly at 1.0x real-time
            vspeed = 1.0
            vf = f"trim=0:{alloc:.3f},setpts=PTS-STARTPTS,scale={OUT_W}:{OUT_H}:force_original_aspect_ratio=increase,crop={OUT_W}:{OUT_H},fps={OUT_FPS}"
        else:
            # Gentle tempo stretch strictly within physical guard (e.g. 0.85x..1.00x)
            pts_factor = min(1.0 / vspeed_min, alloc / max(0.4, rdur))
            vspeed = round(1.0 / pts_factor, 2)
            vf = f"setpts={pts_factor:.4f}*PTS,trim=0:{alloc:.3f},setpts=PTS-STARTPTS,scale={OUT_W}:{OUT_H}:force_original_aspect_ratio=increase,crop={OUT_W}:{OUT_H},fps={OUT_FPS}"

        part_p = work_dir / f"relay_b{beat_idx}_{r_idx}.mp4"
        subprocess.run(
            [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(s["path"]),
                "-vf", vf,
                "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                "-t", f"{alloc:.3f}",
                str(part_p),
            ],
            check=True,
        )
        sub_parts.append(part_p)
        relay_logs.append({"shot_id": s["shot_id"], "raw_dur": round(rdur, 2), "play_dur": round(alloc, 2), "vspeed": vspeed})

    if len(sub_parts) == 1:
        sub_parts[0].replace(out_raw_video)
    else:
        clist = work_dir / f"relay_b{beat_idx}.txt"
        clist.write_text("\n".join(f"file '{p.as_posix()}'" for p in sub_parts), encoding="utf-8")
        subprocess.run(
            [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-f", "concat", "-safe", "0", "-i", str(clist),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                str(out_raw_video),
            ],
            check=True,
        )
    return out_raw_video, relay_logs


def render_single_video(
    sku: str,
    spec: dict,
    tagged_shots: list[dict],
    usage_map: dict[str, int],
    avoid_shot_ids: set[str] | None = None,
) -> dict:
    truth = load_truth(sku)
    dirs = ensure_vault_dirs(sku)
    pending_dir = dirs["pending"]
    work_dir = pending_dir / f"_work_{spec['video_id']}"
    work_dir.mkdir(parents=True, exist_ok=True)

    template = spec["template"]  # "native_fullscreen" | "half_card_coral" | "half_card_teal" | "half_card_b2_top65"
    is_b2_top65 = template == "half_card_b2_top65"
    rhythm_mode = str(spec.get("rhythm_mode") or ("FAST" if template.startswith("half_card_") else "MEDIUM")).upper()
    prof = RHYTHM_PROFILES.get(rhythm_mode, RHYTHM_PROFILES["MEDIUM"])
    beats = spec["beats"]  # list of {role, spoken_vi, subtitle_vi?, top_badge?, relay_shot_ids?, min_seg_dur?}
    roles_order = [b["role"] for b in beats]
    by_sid = {s["shot_id"]: s for s in tagged_shots}

    if spec.get("shot_ids"):
        chosen = []
        for sid in spec["shot_ids"]:
            if sid not in by_sid:
                raise RuntimeError(f"Explicit shot_id not found in shot_tags: {sid}")
            chosen.append(by_sid[sid])
    else:
        chosen = _select_shots_for_video(
            tagged_shots,
            usage_map,
            roles_order,
            preferred_lighting=spec.get("preferred_lighting"),
            avoid_shot_ids=avoid_shot_ids,
        )

    # Prepare optional half-card header OR B2 Top-65% seamless fade overlay once
    half_card_png: Path | None = None
    b2_overlay_png: Path | None = None
    b2_layout_audit: dict | None = None
    b2_bg_rgb = (10, 128, 122)
    b2_cfg: dict | None = None
    if is_b2_top65:
        b2_cfg = load_b2_layout_rules()
        b2_spec = spec.get("b2_card") or spec.get("half_card") or {}
        raw_rgb = b2_spec.get("bg_rgb")
        if isinstance(raw_rgb, (list, tuple)) and len(raw_rgb) == 3:
            b2_bg_rgb = (int(raw_rgb[0]), int(raw_rgb[1]), int(raw_rgb[2]))
        b2_overlay_png, b2_layout_audit = _render_b2_top65_overlay(
            headline=b2_spec["headline"],
            selling_point=b2_spec["selling_point"],
            price_line=b2_spec["price_line"],
            out_png=work_dir / "b2_top65_overlay.png",
            bg_rgb=b2_bg_rgb,
            b2_layout=b2_cfg,
        )
    elif template.startswith("half_card_"):
        theme = "teal" if "teal" in template else "coral"
        hc = spec["half_card"]
        half_card_png = _render_half_card_header(
            theme=theme,
            badge=hc["badge"],
            headline=hc["headline"],
            bullets=hc["bullets"],
            price_line=hc["price_line"],
            out_png=work_dir / "half_card_header.png",
        )

    persona = resolve_voice_persona(spec)
    seg_paths: list[Path] = []
    beat_logs: list[dict] = []
    all_used_shots: list[dict] = []

    for idx, (beat, primary_shot) in enumerate(zip(beats, chosen), 1):
        wav_p = work_dir / f"beat_{idx}.wav"
        dur, tts_engine = _tts_beat(
            text=beat["spoken_vi"],
            persona=persona,
            out_wav=wav_p,
            is_hook=(idx == 1),
            rhythm_mode=rhythm_mode,
        )
        min_seg_dur = float(beat.get("min_seg_dur", 2.20))
        seg_dur = max(min_seg_dur, dur)

        sub_png: Path | None = None
        if not is_b2_top65 or bool((b2_cfg or {}).get("per_beat_subtitles", False)):
            if template.startswith("half_card_") and not is_b2_top65:
                # Lock subtitle strictly inside the 480x456 white-bordered live viewport (X=64..520, Y=760..844)!
                sub_y0, sub_y1 = 760, 844
                sub_x0, sub_x1 = 64, 520
            else:
                sub_y0, sub_y1 = UI_SAFE_SUB_Y_TOP, UI_SAFE_SUB_Y_BOT
                sub_x0, sub_x1 = UI_SAFE_SUB_X_LEFT, UI_SAFE_SUB_X_RIGHT
            sub_png = _render_subtitle_overlay(
                subtitle_text=beat["subtitle_vi"],
                top_hook_badge=beat.get("top_badge") if template == "native_fullscreen" else None,
                out_png=work_dir / f"sub_{idx}.png",
                y_top=sub_y0,
                y_bot=sub_y1,
                x_left=sub_x0,
                x_right=sub_x1,
            )

        # Resolve explicit multi-shot relay list if provided on beat, else start with primary_shot
        if beat.get("relay_shot_ids"):
            beat_shots = [by_sid[sid] for sid in beat["relay_shot_ids"] if sid in by_sid]
        else:
            beat_shots = [primary_shot]

        relay_mp4, relay_logs = _build_realtime_visual_relay(
            beat_shots=beat_shots,
            seg_dur=seg_dur,
            vspeed_min=prof["vspeed_min"],
            vspeed_max=prof["vspeed_max"],
            rhythm_mode=rhythm_mode,
            tagged_shots=tagged_shots,
            out_raw_video=work_dir / f"vtrack_{idx}.mp4",
            work_dir=work_dir,
            beat_idx=idx,
            usage_map=usage_map,
            allow_cross_source=False,
        )
        for rl in relay_logs:
            if rl["shot_id"] in by_sid:
                all_used_shots.append(by_sid[rl["shot_id"]])

        seg_mp4 = work_dir / f"seg_{idx}.mp4"
        if is_b2_top65:
            vy0, vy1 = int(b2_cfg["video_y"][0]), int(b2_cfg["video_y"][1])
            vh = vy1 - vy0
            bg_hex = f"0x{b2_bg_rgb[0]:02X}{b2_bg_rgb[1]:02X}{b2_bg_rgb[2]:02X}"
            crop_y_ratio = max(0.0, min(1.0, float(beat.get("crop_y_ratio", 0.35))))
            fc = (
                f"[0:v]fps={OUT_FPS},scale={OUT_W}:{vh}:force_original_aspect_ratio=increase,"
                f"crop={OUT_W}:{vh}:(iw-{OUT_W})/2:(ih-{vh})*{crop_y_ratio:.3f}[topvid];"
                f"color=c={bg_hex}:s={OUT_W}x{OUT_H}:r={OUT_FPS}[canvas];"
                f"[canvas][topvid]overlay=0:{vy0}:shortest=1[withvid];"
                f"[withvid][1:v]overlay=0:0:format=auto,format=yuv420p[vout];"
                f"[2:a]apad=whole_dur={seg_dur:.3f},atrim=0:{seg_dur:.3f}[aout]"
            )
            cmd = [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(relay_mp4),
                "-i", str(b2_overlay_png),
                "-i", str(wav_p),
                "-filter_complex", fc,
                "-map", "[vout]", "-map", "[aout]",
                "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
                "-t", f"{seg_dur:.3f}",
                str(seg_mp4),
            ]
        elif template == "native_fullscreen":
            fc = (
                f"[0:v]fps={OUT_FPS}[bg];"
                f"[bg][1:v]overlay=0:0:format=auto,format=yuv420p[vout];"
                f"[2:a]apad=whole_dur={seg_dur:.3f},atrim=0:{seg_dur:.3f}[aout]"
            )
            cmd = [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(relay_mp4),
                "-i", str(sub_png),
                "-i", str(wav_p),
                "-filter_complex", fc,
                "-map", "[vout]", "-map", "[aout]",
                "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
                "-t", f"{seg_dur:.3f}",
                str(seg_mp4),
            ]
        else:
            bot_total_h = OUT_H - 428
            win_w, win_h = 480, 456
            win_x, win_y = 52, 12
            fc = (
                f"[0:v]fps={OUT_FPS},split=2[vsrc1][vsrc2];"
                f"[vsrc2]scale={OUT_W}:{bot_total_h}:force_original_aspect_ratio=increase,"
                f"crop={OUT_W}:{bot_total_h},boxblur=20:2,eq=brightness=-0.26:saturation=0.72[bed];"
                f"[vsrc1]scale={win_w}:{win_h}:force_original_aspect_ratio=increase,"
                f"crop={win_w}:{win_h}:(iw-{win_w})/2:(ih-{win_h})*0.46,"
                f"pad={win_w+6}:{win_h+6}:3:3:color=white[win];"
                f"[bed][win]overlay={win_x-3}:{win_y-3}[botcomp];"
                f"[1:v]scale={OUT_W}:428[top];"
                f"[top][botcomp]vstack=inputs=2[base];"
                f"[base][2:v]overlay=0:0:format=auto,format=yuv420p[vout];"
                f"[3:a]apad=whole_dur={seg_dur:.3f},atrim=0:{seg_dur:.3f}[aout]"
            )
            cmd = [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(relay_mp4),
                "-i", str(half_card_png),
                "-i", str(sub_png),
                "-i", str(wav_p),
                "-filter_complex", fc,
                "-map", "[vout]", "-map", "[aout]",
                "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
                "-t", f"{seg_dur:.3f}",
                str(seg_mp4),
            ]

        subprocess.run(cmd, check=True)
        seg_paths.append(seg_mp4)
        n_words = len(beat["spoken_vi"].split())
        beat_logs.append({
            "beat_idx": idx,
            "role": beat["role"],
            "shot_id": primary_shot["shot_id"],
            "relay_shots": relay_logs,
            "source_vid": primary_shot["source_vid"],
            "lighting_group": primary_shot.get("lighting_group"),
            "audio_dur": dur,
            "wps": round(n_words / max(0.5, dur), 2),
            "tts_engine": tts_engine,
            "seg_dur": round(seg_dur, 2),
            "crop_y_ratio": round(max(0.0, min(1.0, float(beat.get("crop_y_ratio", 0.35)))), 3) if is_b2_top65 else None,
            "spoken_vi": beat["spoken_vi"],
            "subtitle_vi": beat.get("subtitle_vi") if sub_png is not None else "",
        })

    # Concatenate all synchronized segments seamlessly
    concat_txt = work_dir / "concat.txt"
    concat_txt.write_text(
        "\n".join(f"file '{p.as_posix()}'" for p in seg_paths),
        encoding="utf-8",
    )
    out_mp4 = pending_dir / f"{spec['video_id']}.mp4"
    subprocess.run(
        [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
            "-movflags", "+faststart",
            str(out_mp4),
        ],
        check=True,
    )

    # Update usage ledger (deduped per video)
    for sid in {s["shot_id"] for s in all_used_shots}:
        usage_map[sid] = usage_map.get(sid, 0) + 1

    total_dur = _probe_dur(out_mp4)
    total_sub_shots = sum(len(b["relay_shots"]) for b in beat_logs)
    src_dur_map: dict[str, float] = {}
    src_cnt_map: dict[str, int] = {}
    for b in beat_logs:
        for rl in b.get("relay_shots") or []:
            s_obj = by_sid.get(rl["shot_id"]) or {}
            sv = str(s_obj.get("source_vid") or b.get("source_vid") or "unknown")
            src_dur_map[sv] = round(src_dur_map.get(sv, 0.0) + float(rl.get("play_dur", 0.0)), 2)
            src_cnt_map[sv] = src_cnt_map.get(sv, 0) + 1
    tot_play = sum(src_dur_map.values()) or total_dur or 1.0
    src_ratio_map = {k: round(v / tot_play, 3) for k, v in sorted(src_dur_map.items())}
    total_spoken_words = sum(len(str(b.get("spoken_vi") or "").split()) for b in beat_logs)

    meta = {
        "video_id": spec["video_id"],
        "sku": sku,
        "template": template,
        "rhythm_mode": rhythm_mode,
        "title_vi": spec["title_vi"],
        "persona_id": persona.get("id"),
        "persona_name_zh": persona.get("name_zh"),
        "voice_id": persona.get("gemini_voice"),
        "duration_sec": total_dur,
        "total_spoken_words": total_spoken_words,
        "avg_shot_sec": round(total_dur / max(1, total_sub_shots), 2),
        "mp4_path": str(out_mp4),
        "truth_price": truth["pricing"]["price_label_short"],
        "in_stock_at_render": truth["in_stock"],
        "bgm": {
            "enabled": False,
            "reason": "no_commercial_licensed_track_in_vault_yet_shipped_clean_voice_per_ORD_006",
        },
        "source_audit": {
            "unique_sources": len(src_dur_map),
            "shots_per_source": src_cnt_map,
            "duration_sec_per_source": src_dur_map,
            "duration_ratio_per_source": src_ratio_map,
            "max_source_duration_ratio": max(src_ratio_map.values()) if src_ratio_map else 0.0,
        },
        "b2_layout_audit": b2_layout_audit,
        "rendered_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "beats": beat_logs,
    }
    out_mp4.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[Step 4 OK] Rendered {out_mp4.name} | {template} | {rhythm_mode} | {total_dur:.2f}s ({total_sub_shots} real-time shots, avg {meta['avg_shot_sec']}s/shot)")
    return meta


def run_batch(sku: str, plan_json: Path) -> list[dict]:
    dirs = ensure_vault_dirs(sku)
    tags_p = dirs["shots"] / "shot_tags.json"
    if not tags_p.exists():
        raise FileNotFoundError(f"Step 3 gate failed: missing {tags_p} (Visual Agent shot role tags required!)")

    tagged_raw = json.loads(tags_p.read_text(encoding="utf-8"))
    shots_manifest = json.loads((dirs["shots"] / "shots_manifest.json").read_text(encoding="utf-8"))
    by_sid = {s["shot_id"]: s for s in shots_manifest["shots"]}

    tagged_shots: list[dict] = []
    tags_dict = tagged_raw.get("tags", tagged_raw)
    for sid, t in tags_dict.items():
        if sid not in by_sid:
            continue
        merged = dict(by_sid[sid])
        merged.update(t)
        tagged_shots.append(merged)

    ledger_p = dirs["shots"] / "clip_usage_ledger.json"
    ledger = json.loads(ledger_p.read_text(encoding="utf-8-sig")) if ledger_p.exists() else {"sku": sku, "uses": {}}
    usage_map: dict[str, int] = ledger.setdefault("uses", {})

    plan = json.loads(plan_json.read_text(encoding="utf-8-sig"))
    specs = plan.get("videos", plan)

    results = []
    used_across_pilots: set[str] = set()
    for spec in specs:
        res = render_single_video(sku, spec, tagged_shots, usage_map, avoid_shot_ids=used_across_pilots)
        for b in res["beats"]:
            used_across_pilots.add(b["shot_id"])
            for rl in b.get("relay_shots") or []:
                if rl.get("shot_id"):
                    used_across_pilots.add(rl["shot_id"])
        results.append(res)

    ledger["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ledger_p.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    return results


def main() -> None:
    ap = argparse.ArgumentParser(description="Step 4: Render V2 precision videos from plan JSON")
    ap.add_argument("--sku", required=True)
    ap.add_argument("--plan", required=True)
    args = ap.parse_args()
    run_batch(args.sku, Path(args.plan))


if __name__ == "__main__":
    main()
