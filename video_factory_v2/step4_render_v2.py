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
    load_truth,
    pick_font,
)


_VOICE_BANK_PATH = WORKSPACE_ROOT / "config" / "vn_voice_bank.json"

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

    # Compute snappy TikTok UGC pace (`atempo` 1.08..1.24 so beats NEVER drag like audiobooks!)
    raw_dur = _wav_duration(raw_wav)
    base_spd = max(1.06, float(persona.get("speed_factor") or 1.06) + (0.04 if is_hook else 0.02))
    max_target_s = 3.85 if is_hook else 4.45
    speed = base_spd
    if raw_dur > 0 and (raw_dur / speed) > max_target_s:
        speed = min(1.26, round(raw_dur / max_target_s, 3))

    # Strip dead lead/tail + compress long internal pauses (>0.22s) + UGC phone-mic presence EQ + -14 LUFS loudnorm
    af_chain = (
        f"silenceremove=start_periods=1:start_silence=0.02:start_threshold=-38dB:"
        f"stop_periods=-1:stop_duration=0.22:stop_threshold=-36dB,"
        f"areverse,silenceremove=start_periods=1:start_silence=0.03:start_threshold=-38dB,areverse,"
        f"atempo={speed:.3f},"
        f"highpass=f=85,equalizer=f=2800:t=q:w=1.3:g=1.8,"
        f"acompressor=threshold=-16dB:ratio=2.4:attack=8:release=75,"
        f"apad=pad_dur=0.06,loudnorm=I=-14:TP=-1.5:LRA=7"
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
    return lines[:2]


def _render_subtitle_overlay(
    subtitle_text: str,
    top_hook_badge: str | None,
    out_png: Path,
    highlight_color: tuple[int, int, int, int] = (255, 232, 92, 255),
    y_top: int = UI_SAFE_SUB_Y_TOP,
    y_bot: int = UI_SAFE_SUB_Y_BOT,
) -> Path:
    """
    Create 720x1280 RGBA overlay strictly inside TikTok UI Safe-Zone.
    Default subtitle pill stays strictly within Y = 725..845, X = 56..580.
    """
    img = Image.new("RGBA", (OUT_W, OUT_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Optional crisp top hook pill (ONLY on Beat 1, Y=170..226, safely below TikTok top bar Y=150)
    if top_hook_badge:
        f_badge = ImageFont.truetype(pick_font(True), 26)
        bb = draw.textbbox((0, 0), top_hook_badge, font=f_badge)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        pw = min(560, tw + 40)
        ph = th + 22
        x0 = (OUT_W - pw) // 2 - 20
        y0 = 172
        draw.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=16, fill=(230, 57, 70, 230))
        draw.text((x0 + (pw - tw) // 2, y0 + 9), top_hook_badge, fill=(255, 255, 255, 255), font=f_badge)

    # Safe-zone subtitle pill (strictly y_top..y_bot, X = 56..580)
    max_text_w = (UI_SAFE_SUB_X_RIGHT - UI_SAFE_SUB_X_LEFT) - 34
    font_size = 28 if (y_bot - y_top) <= 85 else 30
    f_sub = ImageFont.truetype(pick_font(True), font_size)
    lines = _wrap_vi_lines(subtitle_text, f_sub, max_text_w, draw)
    if len(lines) == 2:
        font_size = 25 if (y_bot - y_top) <= 85 else 27
        f_sub = ImageFont.truetype(pick_font(True), font_size)
        lines = _wrap_vi_lines(subtitle_text, f_sub, max_text_w, draw)

    line_heights = []
    line_widths = []
    for ln in lines:
        bb = draw.textbbox((0, 0), ln, font=f_sub)
        line_widths.append(bb[2] - bb[0])
        line_heights.append(bb[3] - bb[1])

    line_gap = 6
    total_text_h = sum(line_heights) + line_gap * max(0, len(lines) - 1)
    box_w = min(UI_SAFE_SUB_X_RIGHT - UI_SAFE_SUB_X_LEFT, max(line_widths) + 36)
    box_h = min(y_bot - y_top, total_text_h + 22)

    cx = (UI_SAFE_SUB_X_LEFT + UI_SAFE_SUB_X_RIGHT) // 2
    cy = (y_top + y_bot) // 2
    bx0 = max(UI_SAFE_SUB_X_LEFT, cx - box_w // 2)
    by0 = max(y_top, cy - box_h // 2)
    bx1 = min(UI_SAFE_SUB_X_RIGHT, bx0 + box_w)
    by1 = min(y_bot, by0 + box_h)

    draw.rounded_rectangle(
        [bx0, by0, bx1, by1],
        radius=18,
        fill=(14, 18, 26, 205),
        outline=(255, 255, 255, 45),
        width=1,
    )

    cur_y = by0 + (box_h - total_text_h) // 2 - 2
    for idx, ln in enumerate(lines):
        tw = line_widths[idx]
        tx = bx0 + (box_w - tw) // 2
        color = highlight_color if idx == 0 and len(lines) == 1 else (255, 255, 255, 255)
        if any(k in ln.upper() for k in ["64K", "107K", "50%", "KHÔNG ĐAU", "SẠCH MỊN", "GIỎ HÀNG"]):
            color = highlight_color
        # Crisp subtle drop shadow
        draw.text((tx + 2, cur_y + 2), ln, fill=(0, 0, 0, 210), font=f_sub)
        draw.text((tx, cur_y), ln, fill=color, font=f_sub)
        cur_y += line_heights[idx] + line_gap

    img.save(out_png, "PNG")
    return out_png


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

    # Headline (max 2 lines)
    hl_lines = _wrap_vi_lines(headline, f_head, OUT_W - 64, draw)
    y = 178
    for ln in hl_lines:
        draw.text((32, y), ln, fill=(255, 255, 255), font=f_head)
        y += 40

    # 2 clean concise bullets (use crisp "•" bullet supported 100% by Arial/Segoe Vietnamese fonts!)
    y += 4
    f_bul = ImageFont.truetype(pick_font(True), 21)
    for b in bullets[:2]:
        b_lines = _wrap_vi_lines(f"• {b}", f_bul, OUT_W - 64, draw)
        for bl in b_lines[:1]:
            draw.text((34, y), bl, fill=(252, 254, 255), font=f_bul)
            y += 30

    # Price anchor pill
    py0 = card_h - 56
    pb = draw.textbbox((0, 0), price_line, font=f_price)
    pw = min(OUT_W - 64, (pb[2] - pb[0]) + 42)
    draw.rounded_rectangle([32, py0, 32 + pw, py0 + 42], radius=14, fill=price_bg)
    draw.text((53, py0 + 8), price_line, fill=price_fg, font=f_price)

    img.save(out_png, "PNG")
    return out_png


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

    template = spec["template"]  # "native_fullscreen" | "half_card_coral" | "half_card_teal"
    beats = spec["beats"]  # list of {role, spoken_vi, subtitle_vi, top_badge?}
    roles_order = [b["role"] for b in beats]

    if spec.get("shot_ids"):
        by_sid = {s["shot_id"]: s for s in tagged_shots}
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

    # Prepare optional half-card header once
    half_card_png: Path | None = None
    if template.startswith("half_card_"):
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

    for idx, (beat, shot) in enumerate(zip(beats, chosen), 1):
        wav_p = work_dir / f"beat_{idx}.wav"
        dur, tts_engine = _tts_beat(
            text=beat["spoken_vi"],
            persona=persona,
            out_wav=wav_p,
            is_hook=(idx == 1),
        )
        # Keep every shot >= 2.5s (no choppy micro-cuts!)
        seg_dur = max(2.55, dur)
        sub_y0, sub_y1 = (786, 844) if template.startswith("half_card_") else (UI_SAFE_SUB_Y_TOP, UI_SAFE_SUB_Y_BOT)
        sub_png = _render_subtitle_overlay(
            subtitle_text=beat["subtitle_vi"],
            top_hook_badge=beat.get("top_badge") if template == "native_fullscreen" else None,
            out_png=work_dir / f"sub_{idx}.png",
            y_top=sub_y0,
            y_bot=sub_y1,
        )

        shot_path = Path(shot["path"])
        shot_dur = _probe_dur(shot_path)
        seg_mp4 = work_dir / f"seg_{idx}.mp4"

        # Smoothly stretch up to 2.0x; if longer, use infinite `-stream_loop -1` so video NEVER ends early!
        if seg_dur <= shot_dur - 0.05:
            speed_vf = f"trim=0:{seg_dur:.3f},setpts=PTS-STARTPTS"
            loop_args = []
        elif seg_dur <= shot_dur * 2.05:
            factor = seg_dur / max(0.5, shot_dur)
            speed_vf = f"setpts={factor:.4f}*PTS,trim=0:{seg_dur:.3f},setpts=PTS-STARTPTS"
            loop_args = []
        else:
            factor = 1.60
            speed_vf = f"setpts={factor:.4f}*PTS,trim=0:{seg_dur:.3f},setpts=PTS-STARTPTS"
            loop_args = ["-stream_loop", "-1"]

        if template == "native_fullscreen":
            fc = (
                f"[0:v]{speed_vf},scale={OUT_W}:{OUT_H}:force_original_aspect_ratio=increase,"
                f"crop={OUT_W}:{OUT_H},fps={OUT_FPS}[bg];"
                f"[bg][1:v]overlay=0:0:format=auto,format=yuv420p[vout];"
                f"[2:a]apad=whole_dur={seg_dur:.3f},atrim=0:{seg_dur:.3f}[aout]"
            )
            cmd = [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                *loop_args, "-i", str(shot_path),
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
            # Half-card AGENCY-GRADE INSET VIEWPORT (preserves 58% of 9:16 vertical frame + 0 UI collision!):
            #   - Top promo card: Y = 0..428 (720x428)
            #   - Bottom blurred ambient bed: Y = 428..1280 (720x852, soft dark blur behind TikTok UI)
            #   - Crisp framed live demo window: 480x456 placed at X=52..532 (63px clear left of TikTok X>=595!),
            #     Y=440..896 (14px clear above TikTok Product Card Y>=910!) -> keeps full hand + white stone + skin!
            bot_total_h = OUT_H - 428  # 852px
            win_w, win_h = 480, 456
            win_x, win_y = 52, 12      # relative to bottom 852px bed -> absolute Y = 440..896!
            fc = (
                f"[0:v]{speed_vf},fps={OUT_FPS},split=2[vsrc1][vsrc2];"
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
                *loop_args, "-i", str(shot_path),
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
        beat_logs.append({
            "beat_idx": idx,
            "role": beat["role"],
            "shot_id": shot["shot_id"],
            "source_vid": shot["source_vid"],
            "lighting_group": shot.get("lighting_group"),
            "audio_dur": dur,
            "tts_engine": tts_engine,
            "seg_dur": round(seg_dur, 2),
            "spoken_vi": beat["spoken_vi"],
            "subtitle_vi": beat["subtitle_vi"],
        })

    # Concatenate all 4 synchronized segments seamlessly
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

    # Update usage ledger
    for shot in chosen:
        sid = shot["shot_id"]
        usage_map[sid] = usage_map.get(sid, 0) + 1

    total_dur = _probe_dur(out_mp4)
    meta = {
        "video_id": spec["video_id"],
        "sku": sku,
        "template": template,
        "title_vi": spec["title_vi"],
        "persona_id": persona.get("id"),
        "persona_name_zh": persona.get("name_zh"),
        "voice_id": persona.get("gemini_voice"),
        "duration_sec": total_dur,
        "avg_shot_sec": round(total_dur / len(beats), 2),
        "mp4_path": str(out_mp4),
        "truth_price": truth["pricing"]["price_label_short"],
        "in_stock_at_render": truth["in_stock"],
        "rendered_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "beats": beat_logs,
    }
    out_mp4.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[Step 4 OK] Rendered {out_mp4.name} | {template} | {total_dur:.2f}s (avg {meta['avg_shot_sec']}s/shot)")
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
    ledger = json.loads(ledger_p.read_text(encoding="utf-8")) if ledger_p.exists() else {"sku": sku, "uses": {}}
    usage_map: dict[str, int] = ledger.setdefault("uses", {})

    plan = json.loads(plan_json.read_text(encoding="utf-8"))
    specs = plan.get("videos", plan)

    results = []
    used_across_pilots: set[str] = set()
    for spec in specs:
        res = render_single_video(sku, spec, tagged_shots, usage_map, avoid_shot_ids=used_across_pilots)
        for b in res["beats"]:
            used_across_pilots.add(b["shot_id"])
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
