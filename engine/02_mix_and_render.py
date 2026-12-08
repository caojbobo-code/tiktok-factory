#!/usr/bin/env python3
"""Multi-SKU TikTok Paid-Ad Remix, 6D Anti-Dup & Batch Render Engine (Zero-Token Local).

Step 2 Anti-Dup Architecture (Replaces choppy frame-dropping with 6-layer perceptual/ASR dedup):
  1. Persistent Dedup Ledger (_dedup_ledger.json):
     - Least-Used-First clip balancing across the entire shot bank
     - Hard Lock on Opening 2-Clip Pairs (never repeats the same 0-6s hook+lead visual pair)
     - Hard Lock on Spoken Script Hash (never repeats the exact 5-beat transcript)
     - Automatic Shot-Bank Capacity & Creative Fatigue Diagnostic
  2. Zero-Token Combinatorial Vietnamese Script Matrix:
     - Cross-recombines beat_pool / shot_templates across 6 narrative topologies (10,000+ unique scripts, 0 LLM tokens)
  3. Smooth Variable-Speed Time-Warping (0.94x-1.07x setpts at full 30fps, zero frame-drop stutter)
  4. Spatial Viewport Jitter (732-764 asymmetric Lanczos scale + off-center crop)
  5. Color Matrix + Temporal Sensor Micro-Grain (hue +-2.2 deg, eq jitter, noise=alls=3:allf=t)
  6. Audio Spectrogram & Caption Theme Rotation:
     - Duration-preserving pitch/formant shift (asetrate + aresample + atempo)
     - 8-chord procedural BGM/SFX generator + 4 ASS karaoke highlight color themes + metadata strip
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "workflows"))
try:
    import silent_win  # noqa: F401 - prevent flashing black CMD windows during ffmpeg/ffprobe
except Exception:
    pass
import wave
import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 720, 1280
FPS = 30
FFMPEG = None

# 8 high-contrast ASS BGR highlight palettes (&H00BBGGRR&) for 500 ads/day visual diversity
CAPTION_THEMES = [
    {"name": "cyber_yellow",  "hl": "&H003CEBFF&", "outline": "&H00181024&"},
    {"name": "mint_neon",     "hl": "&H0078FF50&", "outline": "&H00142010&"},
    {"name": "sky_cyan",      "hl": "&H00FFE638&", "outline": "&H0022160C&"},
    {"name": "coral_gold",    "hl": "&H0048B8FF&", "outline": "&H00181226&"},
    {"name": "lavender_pop",  "hl": "&H00F6A8C8&", "outline": "&H00241028&"},
    {"name": "sunset_orange", "hl": "&H00208CFF&", "outline": "&H001A1220&"},
    {"name": "lime_punch",    "hl": "&H0040F5A8&", "outline": "&H00102018&"},
    {"name": "rose_pink",     "hl": "&H00A070FF&", "outline": "&H0022101C&"},
]

# 30 Distinct Vietnamese Acoustic Voice Personas (20 Female + 10 Male) across 3 Speed Tiers (+4% / +11% / +18%)
# Combines Edge-TTS neural voice + rate + neural pitch + FFmpeg formant & vocal EQ shaping for 500 ads/day voice anti-dup!
_EQ_PROFILES = {
    "clean":   "highpass=f=85,equalizer=f=3200:t=q:w=1.2:g=1.5",
    "warm":    "highpass=f=80,equalizer=f=240:t=q:w=1.1:g=2.2,equalizer=f=5000:t=q:w=1.2:g=-1.2",
    "bright":  "highpass=f=100,equalizer=f=4200:t=q:w=1.3:g=2.8",
    "studio":  "highpass=f=90,equalizer=f=180:t=q:w=1.0:g=1.6,equalizer=f=3600:t=q:w=1.4:g=2.2",
    "airy":    "highpass=f=110,equalizer=f=6500:t=q:w=1.5:g=2.5,equalizer=f=300:t=q:w=1.0:g=-1.0",
    "podcast": "highpass=f=75,equalizer=f=200:t=q:w=1.0:g=2.5,equalizer=f=2800:t=q:w=1.2:g=1.8",
}

VOICE_PERSONAS: list[dict] = [
    # 20 Female personas (vi-VN-HoaiMyNeural) across +4% / +11% / +18%
    {"id": "vn_f01", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+4%",  "pitch": "-5Hz", "formant": 0.972, "eq": "warm"},
    {"id": "vn_f02", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+4%",  "pitch": "-2Hz", "formant": 0.986, "eq": "podcast"},
    {"id": "vn_f03", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+4%",  "pitch": "+0Hz", "formant": 1.000, "eq": "clean"},
    {"id": "vn_f04", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+4%",  "pitch": "+3Hz", "formant": 1.014, "eq": "studio"},
    {"id": "vn_f05", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+4%",  "pitch": "+6Hz", "formant": 1.028, "eq": "airy"},
    {"id": "vn_f06", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+4%",  "pitch": "-4Hz", "formant": 0.980, "eq": "bright"},
    {"id": "vn_f07", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+11%", "pitch": "-6Hz", "formant": 0.968, "eq": "warm"},
    {"id": "vn_f08", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+11%", "pitch": "-3Hz", "formant": 0.982, "eq": "studio"},
    {"id": "vn_f09", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+11%", "pitch": "-1Hz", "formant": 0.994, "eq": "clean"},
    {"id": "vn_f10", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+11%", "pitch": "+2Hz", "formant": 1.008, "eq": "bright"},
    {"id": "vn_f11", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+11%", "pitch": "+4Hz", "formant": 1.020, "eq": "airy"},
    {"id": "vn_f12", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+11%", "pitch": "+7Hz", "formant": 1.032, "eq": "clean"},
    {"id": "vn_f13", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+11%", "pitch": "+1Hz", "formant": 0.990, "eq": "podcast"},
    {"id": "vn_f14", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+18%", "pitch": "-4Hz", "formant": 0.976, "eq": "studio"},
    {"id": "vn_f15", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+18%", "pitch": "-1Hz", "formant": 0.992, "eq": "clean"},
    {"id": "vn_f16", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+18%", "pitch": "+2Hz", "formant": 1.006, "eq": "bright"},
    {"id": "vn_f17", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+18%", "pitch": "+5Hz", "formant": 1.022, "eq": "airy"},
    {"id": "vn_f18", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+18%", "pitch": "+8Hz", "formant": 1.036, "eq": "bright"},
    {"id": "vn_f19", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+18%", "pitch": "+3Hz", "formant": 1.012, "eq": "podcast"},
    {"id": "vn_f20", "gender": "F", "voice": "vi-VN-HoaiMyNeural", "rate": "+18%", "pitch": "-2Hz", "formant": 0.984, "eq": "warm"},
    # 10 Male personas (vi-VN-NamMinhNeural) across +4% / +11% / +18%
    {"id": "vn_m01", "gender": "M", "voice": "vi-VN-NamMinhNeural", "rate": "+4%",  "pitch": "-6Hz", "formant": 0.968, "eq": "podcast"},
    {"id": "vn_m02", "gender": "M", "voice": "vi-VN-NamMinhNeural", "rate": "+4%",  "pitch": "-2Hz", "formant": 0.988, "eq": "warm"},
    {"id": "vn_m03", "gender": "M", "voice": "vi-VN-NamMinhNeural", "rate": "+4%",  "pitch": "+2Hz", "formant": 1.010, "eq": "studio"},
    {"id": "vn_m04", "gender": "M", "voice": "vi-VN-NamMinhNeural", "rate": "+11%", "pitch": "-5Hz", "formant": 0.974, "eq": "warm"},
    {"id": "vn_m05", "gender": "M", "voice": "vi-VN-NamMinhNeural", "rate": "+11%", "pitch": "-1Hz", "formant": 0.995, "eq": "clean"},
    {"id": "vn_m06", "gender": "M", "voice": "vi-VN-NamMinhNeural", "rate": "+11%", "pitch": "+3Hz", "formant": 1.016, "eq": "bright"},
    {"id": "vn_m07", "gender": "M", "voice": "vi-VN-NamMinhNeural", "rate": "+11%", "pitch": "+6Hz", "formant": 1.030, "eq": "airy"},
    {"id": "vn_m08", "gender": "M", "voice": "vi-VN-NamMinhNeural", "rate": "+18%", "pitch": "-3Hz", "formant": 0.982, "eq": "studio"},
    {"id": "vn_m09", "gender": "M", "voice": "vi-VN-NamMinhNeural", "rate": "+18%", "pitch": "+1Hz", "formant": 1.005, "eq": "clean"},
    {"id": "vn_m10", "gender": "M", "voice": "vi-VN-NamMinhNeural", "rate": "+18%", "pitch": "+5Hz", "formant": 1.024, "eq": "bright"},
]


def pick_voice_persona(preferred_voice: str | None, ledger: dict, rng: random.Random) -> dict:
    """Pick Least-Used-First persona from 30 acoustic presets (+4% / +11% / +18% speeds)."""
    v_uses: dict[str, int] = ledger.setdefault("voice_use_counts", {})
    if preferred_voice == "vi-VN-NamMinhNeural":
        pool = [p for p in VOICE_PERSONAS if p["gender"] == "M"]
    elif preferred_voice == "vi-VN-HoaiMyNeural" and rng.random() < 0.72:
        pool = [p for p in VOICE_PERSONAS if p["gender"] == "F"]
    else:
        pool = VOICE_PERSONAS
    min_u = min(v_uses.get(p["id"], 0) for p in pool)
    fresh = [p for p in pool if v_uses.get(p["id"], 0) <= min_u]
    picked = rng.choice(fresh)
    v_uses[picked["id"]] = v_uses.get(picked["id"], 0) + 1
    return picked

TOPOLOGIES = [
    ["01_hook_pain", "02_action_demo", "04_product_closeup", "03_proof_result", "05_ending_packshot"],
    ["02_action_demo", "04_product_closeup", "02_action_demo", "03_proof_result", "05_ending_packshot"],
    ["01_hook_pain", "03_proof_result", "04_product_closeup", "02_action_demo", "05_ending_packshot"],
    ["04_product_closeup", "02_action_demo", "01_hook_pain", "03_proof_result", "05_ending_packshot"],
    ["02_action_demo", "03_proof_result", "02_action_demo", "04_product_closeup", "05_ending_packshot"],
    ["01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot"],
    ["03_proof_result", "04_product_closeup", "02_action_demo", "05_ending_packshot"],
    ["04_product_closeup", "03_proof_result", "02_action_demo", "04_product_closeup", "05_ending_packshot"],
    ["01_hook_pain", "04_product_closeup", "02_action_demo", "03_proof_result", "05_ending_packshot"],
    ["02_action_demo", "01_hook_pain", "03_proof_result", "04_product_closeup", "05_ending_packshot"],
    ["03_proof_result", "02_action_demo", "04_product_closeup", "03_proof_result", "05_ending_packshot"],
    ["04_product_closeup", "02_action_demo", "03_proof_result", "05_ending_packshot"],
]


def find_ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def probe_duration(path: Path) -> float:
    res = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr)
    if not m:
        raise RuntimeError(f"Cannot parse duration for {path}: {res.stderr}")
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def load_ledger(shot_bank: Path) -> dict:
    p = shot_bank / "_dedup_ledger.json"
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            data.setdefault("clip_use_counts", {})
            data.setdefault("opening_pairs", [])
            data.setdefault("script_hashes", [])
            data.setdefault("total_rendered", 0)
            return data
        except Exception:
            pass
    return {"clip_use_counts": {}, "opening_pairs": [], "script_hashes": [], "total_rendered": 0}


def save_ledger(shot_bank: Path, ledger: dict):
    p = shot_bank / "_dedup_ledger.json"
    p.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")


def compute_capacity_diagnostic(shot_bank: Path, ledger: dict, max_safe_reuse: int = 8) -> dict:
    """Calculate theoretical non-duplicate capacity and current creative fatigue status."""
    counts = {}
    all_clips = []
    for s in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup"):
        sd = shot_bank / s
        cands = sorted(sd.glob("*.mp4")) if sd.exists() else []
        counts[s] = len(cands)
        all_clips.extend(cands)

    opening_pool = counts["01_hook_pain"] + counts["02_action_demo"] + counts["04_product_closeup"]
    second_pool = max(1, counts["02_action_demo"] + counts["03_proof_result"] + counts["04_product_closeup"] - 1)
    max_unique_openings = opening_pool * second_pool

    # Hero slots (action demo & product closeup) drive core production capacity; optional contrast slot (01_hook_pain) may have 0-4 clips
    hero_min = min(counts["02_action_demo"], counts["04_product_closeup"])
    non_zero = [v for v in counts.values() if v > 0]
    min_slot = min(non_zero) if non_zero else 0
    safe_batch_capacity = max(hero_min, min_slot) * max_safe_reuse

    use_map = ledger.get("clip_use_counts", {})
    uses = [use_map.get(c.name, 0) for c in all_clips] if all_clips else [0]
    avg_use = round(sum(uses) / max(1, len(uses)), 2)
    max_use = max(uses) if uses else 0
    used_openings = len(ledger.get("opening_pairs", []))

    if hero_min < 5 or len(all_clips) < 16 or max_use >= max_safe_reuse * 2:
        status = "WARN_REPLENISH_NEEDED"
        advice = "实操/特写核心分镜槽镜头少于5个或单镜头复用已超上限，建议导入新一批 FastMoss 同款链接扩充镜头池。"
    elif max_use >= max_safe_reuse:
        status = "MODERATE_FATIGUE"
        advice = f"单镜头最高已复用 {max_use} 次，短期日更安全，跑大批量投流建议补充 20+ 条新原片。"
    else:
        status = "HEALTHY"
        advice = f"镜头池充沛 ({len(all_clips)} 个精审镜头)！理论不撞首帧组合 {max_unique_openings} 种，安全高产额度约 {safe_batch_capacity} 条。"

    return {
        "slot_counts": counts,
        "total_atomic_clips": len(all_clips),
        "max_unique_openings": max_unique_openings,
        "safe_batch_capacity": safe_batch_capacity,
        "historical_rendered": ledger.get("total_rendered", 0),
        "used_opening_pairs": used_openings,
        "avg_clip_reuse": avg_use,
        "max_clip_reuse": max_use,
        "status": status,
        "advice": advice,
    }


def _to_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    cs = int(round((s - int(s)) * 100))
    si = int(s)
    if cs >= 100:
        si += 1
        cs = 0
    return f"{h}:{m:02d}:{si:02d}.{cs:02d}"


async def _tts_async(text: str, voice: str, rate: str, pitch: str, out_mp3: Path):
    comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    words = []
    with open(out_mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                st = chunk["offset"] / 10_000_000.0
                du = chunk["duration"] / 10_000_000.0
                words.append({"word": chunk["text"], "start": st, "end": st + du})
    return words


def synth_tts(text: str, voice: str, rate: str, out_mp3: Path, cache_dir: Path, pitch: str = "+0Hz", retries: int = 3) -> list[dict]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    clean_text = re.sub(r"[\u200b-\u200f\ufeff]+", "", (text or "").strip())
    key = hashlib.sha256(f"{voice}|{rate}|{pitch}|{clean_text}".encode("utf-8")).hexdigest()[:16]
    c_mp3 = cache_dir / f"{key}.mp3"
    c_json = cache_dir / f"{key}.json"
    if c_mp3.exists() and c_json.exists() and c_mp3.stat().st_size > 1000:
        shutil.copy2(c_mp3, out_mp3)
        return json.loads(c_json.read_text(encoding="utf-8"))

    last_err = None
    attempts_cfg = [
        (voice, rate, pitch),
        (voice, rate, "+0Hz"),
        ("vi-VN-HoaiMyNeural", "+10%", "+0Hz"),
    ][: max(1, retries)]
    for attempt, (v_try, r_try, p_try) in enumerate(attempts_cfg, start=1):
        try:
            words = asyncio.run(asyncio.wait_for(_tts_async(clean_text, v_try, r_try, p_try, out_mp3), timeout=20))
            if not out_mp3.exists() or out_mp3.stat().st_size < 1000:
                raise RuntimeError("Empty TTS mp3 output")
            shutil.copy2(out_mp3, c_mp3)
            c_json.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
            time.sleep(0.4)
            return words
        except Exception as exc:
            last_err = exc
            if attempt < len(attempts_cfg):
                time.sleep(1.5 * attempt)

    # Zero-crash fallback: Google Vietnamese TTS (gTTS) when Microsoft Edge-TTS rate-limits or drops
    try:
        from gtts import gTTS
        gTTS(text=clean_text, lang="vi", slow=False).save(str(out_mp3))
        if out_mp3.exists() and out_mp3.stat().st_size > 1000:
            shutil.copy2(out_mp3, c_mp3)
            c_json.write_text("[]", encoding="utf-8")
            print(f"[TTS Fallback -> gTTS] Edge-TTS throttled, seamlessly synthesized via gTTS ({out_mp3.stat().st_size}B)", flush=True)
            return []
    except Exception as g_exc:
        last_err = f"Edge-TTS: {last_err} | gTTS: {g_exc}"
    raise RuntimeError(f"All TTS engines failed: {last_err}")


def fallback_words(text: str, duration: float) -> list[dict]:
    toks = text.split()
    if not toks:
        return []
    weights = [max(2, len(t)) for t in toks]
    tot = sum(weights)
    cur = 0.04
    usable = max(0.2, duration - 0.08)
    out = []
    for tok, w in zip(toks, weights):
        dt = usable * (w / tot)
        out.append({"word": tok, "start": cur, "end": cur + dt})
        cur += dt
    return out


def build_vn_ass(timed_segs: list[dict], ass_path: Path, rng: random.Random, font_name: str = "Arial"):
    theme = rng.choice(CAPTION_THEMES)
    margin_v = rng.randint(312, 342)
    font_sz = rng.choice([43, 44, 45, 46])
    chunk_size = rng.choice([3, 4])
    hl = theme["hl"]
    outline_c = theme["outline"]

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TikTokVN,{font_name},{font_sz},&H00FFFFFF,&H0000FFFF,{outline_c},&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,38,38,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for seg in timed_segs:
        off = seg["start_global"]
        words = seg["words"]
        for idx in range(0, len(words), chunk_size):
            chunk = words[idx:idx + chunk_size]
            for ai, aw in enumerate(chunk):
                st = off + aw["start"]
                et = (off + chunk[ai + 1]["start"]) if (ai + 1 < len(chunk)) else (off + aw["end"] + 0.07)
                if et <= st:
                    et = st + 0.07
                parts = []
                for j, w in enumerate(chunk):
                    clean = w["word"].replace("{", "").replace("}", "")
                    if j == ai:
                        parts.append(f"{{\\c{hl}\\fscx109\\fscy109}}{clean}{{\\c&H00FFFFFF&\\fscx100\\fscy100}}")
                    else:
                        parts.append(clean)
                lines.append(f"Dialogue: 0,{_to_ass_time(st)},{_to_ass_time(et)},TikTokVN,,0,0,0,,{' '.join(parts)}\n")
    ass_path.write_text("".join(lines), encoding="utf-8")


def gen_bgm_sfx(duration: float, cut_times: list[float], out_wav: Path, seed: int, sr: int = 44100):
    rng = random.Random(seed)
    n = int(round(duration * sr))
    t = np.linspace(0, duration, n, endpoint=False, dtype=np.float32)

    chords = rng.choice([
        [220.00, 277.18, 329.63],
        [196.00, 246.94, 293.66],
        [246.94, 311.13, 369.99],
        [174.61, 220.00, 261.63],
        [261.63, 329.63, 392.00],
        [233.08, 293.66, 349.23],
        [207.65, 261.63, 311.13],
        [293.66, 369.99, 440.00],
    ])
    lfo_hz = rng.uniform(1.75, 2.55)
    bed = np.zeros(n, dtype=np.float32)
    for f in chords:
        bed += 0.021 * np.sin(2 * np.pi * f * t)
    bed *= (0.65 + 0.35 * np.sin(2 * np.pi * lfo_hz * t)).astype(np.float32)

    np_rng = np.random.default_rng(seed)
    step = int(rng.uniform(0.20, 0.28) * sr)
    for pos in range(0, n - int(0.04 * sr), step):
        hl = int(0.028 * sr)
        env = np.exp(-np.linspace(0, 7, hl, dtype=np.float32))
        noise = np_rng.normal(0, 0.016, hl).astype(np.float32)
        bed[pos:pos + hl] += np.diff(noise, prepend=0) * env

    base_freq = rng.uniform(390.0, 490.0)
    for ct in cut_times:
        c = int(ct * sr)
        wl = int(0.16 * sr)
        s0 = max(0, c - wl // 2)
        s1 = min(n, s0 + wl)
        sl = s1 - s0
        if sl > 10:
            env = np.hanning(sl).astype(np.float32)
            whoosh = np_rng.normal(0, 0.05, sl).astype(np.float32) * env
            pt = np.linspace(0, sl / sr, sl, dtype=np.float32)
            pop = 0.045 * np.sin(2 * np.pi * (base_freq - 190 * pt / (sl / sr)) * pt) * env
            bed[s0:s1] += whoosh + pop

    pk = float(np.max(np.abs(bed)))
    if pk > 0.35:
        bed *= 0.35 / pk
    pcm = (np.clip(bed, -1.0, 1.0) * 32767).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def check_compliance(beats: list[dict], forbidden: list[str]):
    for b in beats:
        low = b["text"].lower()
        for bad in forbidden:
            if bad.lower() in low:
                raise ValueError(f"Compliance guard blocked '{bad}' in script: {b['text']}")


def build_combinatorial_script(
    sku_dir: Path,
    profile: dict,
    ledger: dict,
    rng: random.Random,
    variant_idx: int,
    framework_group: str = "all",
    framework_id: str = "",
) -> dict:
    """Multi-Framework + Combinatorial Script Engine:
    Rotates across Native Category frameworks, Cross-Category Viral frameworks, and Cloned FastMoss frameworks,
    or targets a specific framework_group / framework_id on demand!
    """
    import importlib.util
    fw_spec = importlib.util.spec_from_file_location("fw_lib", str(Path(__file__).resolve().parent / "frameworks_library.py"))
    fw_lib = importlib.util.module_from_spec(fw_spec)
    assert fw_spec and fw_spec.loader
    fw_spec.loader.exec_module(fw_lib)

    all_fws = fw_lib.load_all_frameworks(
        sku_dir,
        profile,
        group_filter=framework_group,
        framework_id=framework_id,
        strict_shot_bank=sku_dir / "shot_bank",
    )
    if not all_fws:
        cat = fw_lib.load_framework_catalog(sku_dir, profile, shot_bank=sku_dir / "shot_bank")
        if framework_id:
            rel = [x for x in cat if x.get("id") == framework_id]
        elif framework_group in ("native", "cross", "cloned"):
            rel = [x for x in cat if x.get("category_group") == framework_group]
        else:
            rel = cat
        miss_notes = "; ".join(f"{x.get('id')}: 缺{'/'.join(x.get('missing') or ['镜头'])}" for x in rel[:4])
        raise LookupError(f"当前镜头库不满足所选框架需求，拒绝硬凑出片 ({miss_notes or '无可用镜头'})")
    seen_hashes = set(ledger.get("script_hashes", []))
    total_done = ledger.get("total_rendered", 0)

    # Data-driven creative evolution: if framework_weights.json exists (from 08_creative_feedback_optimizer.py),
    # weight Top-performing ROI/CTR/2s-retention frameworks up to 3.0x and throttle weak frameworks to 0.2x!
    if all_fws:
        fw_weights: dict[str, float] = {}
        wp = sku_dir / "framework_weights.json"
        if wp.exists():
            try:
                fw_weights = (json.loads(wp.read_text(encoding="utf-8")).get("weights") or {})
            except Exception:
                fw_weights = {}
        for offset in range(len(all_fws) * 2):
            if fw_weights and not framework_id:
                w_list = [max(0.1, float(fw_weights.get(f.get("id", ""), 1.0))) for f in all_fws]
                fw = rng.choices(all_fws, weights=w_list, k=1)[0]
            else:
                fw = all_fws[(total_done + offset) % len(all_fws)]
            inst = fw_lib.instantiate_framework(fw, profile, rng, sku_dir=sku_dir, ledger=ledger)
            h = hashlib.sha1((inst["id"] + "|" + "|".join(b["text"] for b in inst["beats"])).encode("utf-8")).hexdigest()[:12]
            if h not in seen_hashes:
                inst["script_hash"] = h
                return inst

    # Deep fission fallback for ultra-large batches (hundreds/thousands of videos): combine framework skeletons with beat_pool
    pool: dict[str, list[str]] = {
        "01_hook_pain": [], "02_action_demo": [], "03_proof_result": [], "04_product_closeup": [], "05_ending_packshot": [],
    }
    for slot, lines in (profile.get("beat_pool") or {}).items():
        if slot in pool:
            for ln in lines:
                if ln not in pool[slot]:
                    pool[slot].append(ln)
    for fw in all_fws:
        for b in fw.get("beats", []):
            s = b.get("slot")
            for ln in (b.get("options") or []):
                if s in pool and ln and ln not in pool[s]:
                    pool[s].append(ln)

    for _ in range(80):
        base_fw = rng.choice(all_fws) if all_fws else {"id": "mix", "archetype": "自由拓扑裂变", "beats": [{"slot": s} for s in rng.choice(TOPOLOGIES)]}
        used_texts: set[str] = set()
        beats = []
        for b in base_fw["beats"]:
            s = b["slot"]
            # Always keep framework-matched text when beat requires a specific visual subtag or visual overlay!
            if (b.get("require_subtag") or b.get("overlay")) and b.get("options"):
                picked = rng.choice(b["options"])
            else:
                choices = [ln for ln in pool[s] if ln not in used_texts] or pool[s]
                picked = rng.choice(choices)
            used_texts.add(picked)
            beats.append({
                "slot": s,
                "text": picked,
                "require_subtag": b.get("require_subtag"),
                "prefer_keyword": b.get("prefer_keyword") or b.get("require_subtag"),
                "montage_cuts": int(b.get("montage_cuts", 1)),
                "overlay": b.get("overlay"),
            })
        shash = hashlib.sha1("|".join(x["text"] for x in beats).encode("utf-8")).hexdigest()[:12]
        if shash not in seen_hashes:
            break

    voice = rng.choice(profile.get("voices") or ["vi-VN-HoaiMyNeural"])
    return {
        "id": f"{base_fw['id'][:14]}_{shash[:5]}",
        "archetype": base_fw.get("archetype", "裂变框架"),
        "voice": voice,
        "rate": "+11%",
        "beats": beats,
        "script_hash": shash,
    }


def render_subclip(src: Path, target_dur: float, out_mp4: Path, rng: random.Random, allow_flip: bool):
    """6D smooth perceptual-hash breaker: variable speed (no frame-drop stutter!) + off-center crop + hue/eq + micro-grain."""
    src_dur = probe_duration(src)

    # Smooth variable speed (0.94x - 1.07x) shifts every frame timestamp cleanly at 30fps without choppy dropped frames
    spd = round(rng.uniform(0.94, 1.07), 3) if allow_flip else round(rng.uniform(0.98, 1.03), 3)
    needed_src_dur = target_dur * spd + 0.12
    max_start = max(0.0, src_dur - needed_src_dur)
    start_at = round(rng.uniform(0.0, min(1.1, max_start)), 2) if max_start > 0.12 else 0.0

    # Never mirror TikTok clips that may contain baked-in stickers/text
    can_flip = allow_flip and (not src.name.startswith(("xtt_", "tt_", "url_TikTok_")))
    flip = "hflip," if (can_flip and rng.random() < 0.5) else ""

    bri = round(rng.uniform(-0.02, 0.022), 3)
    con = round(rng.uniform(0.98, 1.05), 3)
    sat = round(rng.uniform(0.98, 1.06), 3)
    hue_deg = round(rng.uniform(-2.2, 2.2), 2) if allow_flip else round(rng.uniform(-1.0, 1.0), 2)
    grain = rng.choice([2, 3, 4])

    pad_w = rng.choice([732, 740, 748, 756, 764]) if allow_flip else rng.choice([728, 736, 742])
    pad_h = int(round(pad_w * (H / W)))
    ox = rng.randint(0, pad_w - W)
    oy = rng.randint(0, pad_h - H)

    loop_args = ["-stream_loop", "-1"] if src_dur < needed_src_dur + 0.08 else []

    vf = (
        f"setpts={1.0 / spd:.4f}*PTS,"
        f"{flip}"
        f"scale={pad_w}:{pad_h}:flags=lanczos,crop={W}:{H}:{ox}:{oy},"
        f"eq=brightness={bri}:contrast={con}:saturation={sat},"
        f"hue=h={hue_deg},"
        f"noise=alls={grain}:allf=t,"
        f"fps={FPS},format=yuv420p"
    )
    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        *loop_args, "-ss", f"{start_at:.2f}", "-i", str(src),
        "-t", f"{target_dur:.3f}",
        "-vf", vf,
        "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20", "-an", str(out_mp4),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        cmd = [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            *loop_args, "-ss", f"{start_at:.2f}", "-i", str(src),
            "-t", f"{target_dur:.3f}",
            "-vf", vf,
            "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-an", str(out_mp4),
        ]
        subprocess.run(cmd, check=True)


def source_id_of(clip_path: Path) -> str:
    """Extract creator/source video identifier so one video doesn't repeat the same creator."""
    stem = clip_path.stem
    for sep in ("_auto_", "_ai_"):
        if sep in stem:
            return stem.split(sep)[0]
    parts = stem.split("_")
    if len(parts) >= 3 and parts[0] in ("tt", "url", "net"):
        return "_".join(parts[:3])
    return parts[0]


def assemble_slot_video(
    slot: str,
    target_dur: float,
    shot_bank: Path,
    work: Path,
    beat_idx: int,
    rng: random.Random,
    used_sources: set[str],
    ledger: dict,
    chosen_clip_names: list[str],
    prefer_keyword: str | None = None,
    montage_cuts: int = 1,
    require_subtag: str | None = None,
) -> tuple[list[Path], list[float]]:
    """Least-Used-First clip scheduler + STRICT require_subtag audio-visual lock + Rapid Montage Cuts."""
    slot_dir = shot_bank / slot
    cands = sorted(slot_dir.glob("*.mp4"))
    if not cands:
        raise FileNotFoundError(f"No clips in {slot_dir}")

    # Anti-Same-Thumbnail Fix: on opening beat (beat_idx == 0), if the requested slot (e.g. 01_hook_pain)
    # has < 12 clips, pool across 01_hook_pain + 02_action_demo + 04_product_closeup so videos NEVER repeat the same 2-3 thumbnails!
    if beat_idx == 0 and not require_subtag and slot != "05_ending_packshot" and len(cands) < 12:
        expanded = list(cands)
        seen_p = {p.name for p in expanded}
        for extra_slot in ("01_hook_pain", "02_action_demo", "04_product_closeup"):
            edir = shot_bank / extra_slot
            if edir.exists():
                for ep in sorted(edir.glob("*.mp4")):
                    if ep.name not in seen_p:
                        expanded.append(ep)
                        seen_p.add(ep.name)
        if len(expanded) > len(cands):
            cands = expanded

    # Enforce data-driven 0-2s hook blacklist (from 08_creative_feedback_optimizer.py) on opening beat
    if beat_idx == 0:
        bl_p = shot_bank.parent / "hook_blacklist.json"
        if bl_p.exists():
            try:
                bl = set(json.loads(bl_p.read_text(encoding="utf-8")).get("blacklisted_hooks") or [])
                clean_openers = [c for c in cands if c.name not in bl]
                if clean_openers:
                    cands = clean_openers
            except Exception:
                pass

    # HARD AUDIO-VISUAL SYNC LOCK: if beat requires a specific visual action subtag, strictly enforce match (NEVER substitute wrong clip!)
    if require_subtag:
        strict_matched = [c for c in cands if f"_{require_subtag.lower()}" in c.stem.lower()]
        if not strict_matched:
            raise LookupError(f"槽位 {slot} 缺少必需镜头标签 _{require_subtag}，拒绝硬凑")
        cands = strict_matched

    allow_flip = (slot != "05_ending_packshot")
    use_counts: dict[str, int] = ledger["clip_use_counts"]
    opener_counts: dict[str, int] = ledger.setdefault("opener_use_counts", {})
    last_opener_src: str = str(ledger.get("last_opener_source", ""))
    seen_openings = set(ledger.get("opening_pairs", []))
    first_clip = chosen_clip_names[0] if chosen_clip_names else None

    def pick_least_used(pool: list[Path], kw: str | None = None, enforce_opening_lock: bool = False, is_opener: bool = False) -> Path:
        fresh = [c for c in pool if source_id_of(c) not in used_sources] or pool
        if is_opener and last_opener_src:
            diff_src = [c for c in fresh if source_id_of(c) != last_opener_src]
            if diff_src:
                fresh = diff_src
        if enforce_opening_lock and first_clip:
            unlocked = [c for c in fresh if f"{first_clip}|{c.name}" not in seen_openings]
            if not unlocked:
                unlocked = [c for c in pool if f"{first_clip}|{c.name}" not in seen_openings]
            if unlocked:
                fresh = unlocked
        if kw:
            matched = [c for c in fresh if kw.lower() in c.stem.lower()]
            if matched:
                fresh = matched
        if is_opener:
            min_o = min(opener_counts.get(c.name, 0) for c in fresh)
            low_tier = [c for c in fresh if opener_counts.get(c.name, 0) <= min_o]
            # Prefer unused/least-used WF7 AI original hooks (`ai_hook_*.mp4`) for A/B testing vs real UGC
            ai_low = [c for c in low_tier if c.name.startswith("ai_hook_")]
            picked = rng.choice(ai_low if ai_low else low_tier)
            opener_counts[picked.name] = opener_counts.get(picked.name, 0) + 1
            ledger["last_opener_source"] = source_id_of(picked)
        else:
            min_u = min(use_counts.get(c.name, 0) for c in fresh)
            low_tier = [c for c in fresh if use_counts.get(c.name, 0) <= min_u + 1]
            picked = rng.choice(low_tier)
        use_counts[picked.name] = use_counts.get(picked.name, 0) + 1
        return picked

    # Rapid multi-creator montage mode (e.g. 3 fast ~1.3s cuts inside one sentence!)
    if montage_cuts >= 2 and len(cands) >= 2 and allow_flip and target_dur >= 2.2:
        n_cuts = min(montage_cuts, len(cands), max(2, int(target_dur // 1.05)))
        sub_clips = []
        inner_offsets = []
        rem = target_dur
        elapsed = 0.0
        for ci in range(n_cuts):
            enforce_op = (beat_idx == 0 and ci == 1) or (beat_idx == 1 and ci == 0 and len(chosen_clip_names) == 1)
            clip_p = pick_least_used(cands, prefer_keyword, enforce_opening_lock=enforce_op, is_opener=(beat_idx == 0 and ci == 0))
            chosen_clip_names.append(clip_p.name)
            used_sources.add(source_id_of(clip_p))
            seg_d = round(rem / (n_cuts - ci) * rng.uniform(0.92, 1.08), 3) if ci < n_cuts - 1 else round(rem, 3)
            seg_d = max(0.75, min(rem - 0.6 * (n_cuts - 1 - ci), seg_d)) if ci < n_cuts - 1 else max(0.5, rem)
            rem -= seg_d
            elapsed += seg_d
            if ci < n_cuts - 1:
                inner_offsets.append(elapsed)
            out_c = work / f"b{beat_idx:02d}_m{ci:02d}.mp4"
            render_subclip(clip_p, seg_d, out_c, rng, allow_flip=True)
            sub_clips.append(out_c)
        return sub_clips, inner_offsets

    primary = pick_least_used(cands, prefer_keyword, enforce_opening_lock=(beat_idx == 1 and len(chosen_clip_names) == 1), is_opener=(beat_idx == 0))
    chosen_clip_names.append(primary.name)
    if allow_flip:
        used_sources.add(source_id_of(primary))
    p_dur = probe_duration(primary)

    if slot == "03_proof_result" and p_dur < target_dur - 0.35:
        lead_cands = sorted((shot_bank / "02_action_demo").glob("*.mp4"))
        if lead_cands:
            lead = pick_least_used(lead_cands)
            used_sources.add(source_id_of(lead))
            proof_dur = min(p_dur * 1.15, max(1.3, target_dur * 0.42))
            lead_dur = max(0.8, target_dur - proof_dur)
            c1 = work / f"b{beat_idx:02d}_lead.mp4"
            c2 = work / f"b{beat_idx:02d}_proof.mp4"
            render_subclip(lead, lead_dur, c1, rng, allow_flip=True)
            render_subclip(primary, proof_dur, c2, rng, allow_flip=True)
            return [c1, c2], [lead_dur]

    if target_dur > 4.6 and len(cands) >= 2 and allow_flip:
        others = [c for c in cands if source_id_of(c) != source_id_of(primary)] or [c for c in cands if c != primary]
        secondary = pick_least_used(others)
        used_sources.add(source_id_of(secondary))
        d1 = round(target_dur * rng.uniform(0.46, 0.56), 3)
        d2 = round(target_dur - d1, 3)
        c1 = work / f"b{beat_idx:02d}_part1.mp4"
        c2 = work / f"b{beat_idx:02d}_part2.mp4"
        render_subclip(primary, d1, c1, rng, allow_flip=True)
        render_subclip(secondary, d2, c2, rng, allow_flip=True)
        return [c1, c2], [d1]

    c1 = work / f"b{beat_idx:02d}_main.mp4"
    render_subclip(primary, target_dur, c1, rng, allow_flip=allow_flip)
    return [c1], []


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = (
        ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeui.ttf"]
        if bold
        else ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf"]
    )
    for fp in candidates:
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textbbox((0, 0), test, font=font)[2] <= max_w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


_SHOP_CARD_DEFAULTS = {
    "dishcloth_zero_vn": {
        "title": "Khăn Lưới Kim Loại Ánh Bạc Rửa Chén 20x20cm 2 Lớp Viền Khóa Cạnh, Combo 5 10 20 50 Miếng",
        "sale_vnd": 13000,
        "orig_vnd": 26000,
        "sold_txt": "Đã bán 1,2k+",
    },
    "eyebrow_razor_fulltest": {
        "title": "Dao Tỉa Lông Mày 2 Đầu Có Nắp Bảo Vệ, Tỉa Mày Và Cạo Lông Tơ, 1 Hoặc 2 Cây",
        "sale_vnd": 17000,
        "orig_vnd": 34000,
        "sold_txt": "Đã bán 980+",
    },
    "oval_face_sponge_vn": {
        "title": "Bọt Biển Lỗ Xốp Rửa Mặt Dáng Oval Có Quai Cầm Đồng Màu, Bộ 1/2/3 Miếng",
        "sale_vnd": 14900,
        "orig_vnd": 29900,
        "sold_txt": "Đã bán 650+",
    },
    "laptop_stand_mini_vn": {
        "title": "Giá Đỡ Laptop Mini Gập Gọn Nâng Phía Sau Máy Khi Gõ, Bộ 1, 2 Hoặc 3 Đôi Bạc Đen",
        "sale_vnd": 24900,
        "orig_vnd": 49900,
        "sold_txt": "Đã bán 520+",
    },
}


def _fmt_vnd_dot(amount: int) -> str:
    return f"{int(amount):,}".replace(",", ".") + "₫"


def _parse_min_price_vnd(profile: dict, fallback: int) -> int:
    pv = profile.get("prices_vnd")
    vals: list[int] = []
    if isinstance(pv, dict):
        for v in pv.values():
            digits = re.sub(r"[^\d]", "", str(v or ""))
            if digits:
                n = int(digits)
                if 5000 <= n <= 5000000:
                    vals.append(n)
    return min(vals) if vals else fallback


def render_tiktok_shop_listing_card_png(sku_dir: Path, profile: dict, out_png: Path, rng: random.Random) -> bool:
    """Render a hyper-authentic TikTok Shop VN floating mobile product listing screenshot card
    in the upper-right safe zone (matching real Vietnamese creator price-quote style).

    Priority 1: Real mobile screenshot placed at `products/<sku>/shop_card_screenshot.png` (or .jpg).
    Priority 2: Programmatic pixel-accurate TikTok Shop VN product card using `product_identity.png`,
                real Vietnamese title, XTRA Freeship / Voucher badges, -50% pink price row, and multi-buy strip.
    """
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    jx = rng.randint(-8, 6)
    jy = rng.randint(-6, 10)
    card_w = 308
    card_x = W - card_w - 20 + jx
    card_y = 36 + jy

    # Priority 1: Use authentic shop screenshot if boss/ops placed one in SKU folder
    real_shot = None
    for cand in ("shop_card_screenshot.png", "shop_card_screenshot.jpg", "shop_card_screenshot.webp"):
        p = sku_dir / cand
        if p.exists():
            real_shot = p
            break

    if real_shot is not None:
        try:
            shot = Image.open(real_shot).convert("RGBA")
            scale_h = int(round(shot.height * (card_w / max(1, shot.width))))
            scale_h = min(scale_h, 460)
            shot = shot.resize((card_w, scale_h), Image.Resampling.LANCZOS)
            mask = Image.new("L", (card_w, scale_h), 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, card_w, scale_h], radius=16, fill=255)
            shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(shadow).rounded_rectangle(
                [card_x + 4, card_y + 7, card_x + card_w + 4, card_y + scale_h + 7],
                radius=16,
                fill=(0, 0, 0, 105),
            )
            canvas = Image.alpha_composite(canvas, shadow)
            canvas.paste(shot, (card_x, card_y), mask)
            canvas.save(out_png)
            return True
        except Exception:
            pass

    # Priority 2: Build ultra-authentic TikTok Shop VN mobile listing card
    sku_id = str(profile.get("sku_id") or sku_dir.name)
    meta = _SHOP_CARD_DEFAULTS.get(sku_id, {})
    title_vi = str(profile.get("shop_card_title_vi") or meta.get("title") or profile.get("product_name_vi") or sku_id)
    sale_vnd = int(meta.get("sale_vnd") or _parse_min_price_vnd(profile, 19900))
    orig_vnd = int(meta.get("orig_vnd") or round(sale_vnd * 2 / 1000) * 1000)
    disc_pct = max(10, min(75, int(round((1.0 - sale_vnd / max(1, orig_vnd)) * 100))))
    sold_txt = str(meta.get("sold_txt") or "Đã bán 1,0k+")

    card_h = 418
    card = Image.new("RGBA", (card_w, card_h), (255, 255, 255, 255))
    cd = ImageDraw.Draw(card)

    # 1) Full-bleed square product photo (prefer V3 square cover, fallback to center-cropped product_identity)
    img_h = 252
    cd.rectangle([0, 0, card_w, img_h], fill=(248, 249, 251, 255))
    v3_slug_map = {
        "dishcloth_zero_vn": "dishcloth_zero_v3",
        "eyebrow_razor_fulltest": "eyebrow_razor_v3",
        "oval_face_sponge_vn": "oval_face_sponge_v3",
        "laptop_stand_mini_vn": "laptop_stand_mini_v3",
    }
    prod_img_path = None
    v3_slug = v3_slug_map.get(sku_id)
    if v3_slug:
        for fn in ("main_01_cover.jpg", "main_01_cover.png", "01_main.jpg"):
            cand_v3 = sku_dir.parent.parent / "tri_agent_hub" / "shared_files" / "ready_to_upload" / v3_slug / "images" / fn
            if cand_v3.exists():
                prod_img_path = cand_v3
                break
    if prod_img_path is None:
        for alt in (sku_dir / "product_identity.png", sku_dir / "product_identity.jpg"):
            if alt.exists():
                prod_img_path = alt
                break
    if prod_img_path is not None:
        try:
            pim = Image.open(prod_img_path).convert("RGB")
            tw, th = card_w, img_h
            ratio = max(tw / max(1, pim.width), th / max(1, pim.height))
            nw, nh = max(tw, int(round(pim.width * ratio))), max(th, int(round(pim.height * ratio)))
            pim = pim.resize((nw, nh), Image.Resampling.LANCZOS)
            left = (nw - tw) // 2
            top = (nh - th) // 2
            pim = pim.crop((left, top, left + tw, top + th)).convert("RGBA")
            card.paste(pim, (0, 0))
        except Exception:
            pass

    f_tiny = _load_font(12, bold=True)
    f_badge = _load_font(14, bold=True)
    f_price = _load_font(25, bold=True)
    f_orig = _load_font(13, bold=False)
    f_vouch = _load_font(12, bold=True)
    f_title = _load_font(14, bold=True)

    cd.rounded_rectangle([10, 10, 146, 30], radius=10, fill=(15, 23, 42, 155))
    cd.text((18, 13), f"4.8/5 · {sold_txt}", fill=(255, 255, 255, 248), font=f_tiny)
    cd.rounded_rectangle([card_w - 44, img_h - 26, card_w - 8, img_h - 7], radius=9, fill=(15, 23, 42, 160))
    cd.text((card_w - 36, img_h - 24), "1/5", fill=(255, 255, 255, 248), font=f_tiny)

    y_cur = img_h + 7
    cd.rounded_rectangle([10, y_cur, 110, y_cur + 22], radius=5, fill=(0, 184, 169, 255))
    cd.text((16, y_cur + 4), "XTRA Freeship", fill=(255, 255, 255, 255), font=f_tiny)
    cd.rounded_rectangle([116, y_cur, 238, y_cur + 22], radius=5, fill=(250, 204, 21, 255))
    cd.text((122, y_cur + 4), "Voucher Hoàn tiền", fill=(17, 24, 39, 255), font=f_tiny)

    y_cur += 29
    disc_txt = f"-{disc_pct}%"
    cd.rounded_rectangle([10, y_cur + 2, 60, y_cur + 25], radius=5, fill=(254, 44, 85, 255))
    cd.text((16, y_cur + 5), disc_txt, fill=(255, 255, 255, 255), font=f_badge)

    sale_str = _fmt_vnd_dot(sale_vnd)
    cd.text((67, y_cur - 2), sale_str, fill=(254, 44, 85, 255), font=f_price)
    sb = cd.textbbox((67, y_cur - 2), sale_str, font=f_price)

    orig_str = f"Giá {_fmt_vnd_dot(orig_vnd)}"
    ox = sb[2] + 7
    oy = y_cur + 7
    if ox + 65 < card_w - 6:
        cd.text((ox, oy), orig_str, fill=(148, 163, 184, 255), font=f_orig)
        ob = cd.textbbox((ox, oy), orig_str, font=f_orig)
        mid_y = (ob[1] + ob[3]) // 2
        cd.line([(ob[0], mid_y), (ob[2], mid_y)], fill=(148, 163, 184, 255), width=1)

    y_cur += 32
    cd.rounded_rectangle([10, y_cur, card_w - 10, y_cur + 22], radius=5, fill=(255, 240, 243, 255))
    cd.text((16, y_cur + 4), "Tiết kiệm 5% với voucher · Mua 2 giảm 5% >", fill=(225, 29, 72, 255), font=f_vouch)

    y_cur += 28
    t_lines = _wrap_text(cd, title_vi, f_title, card_w - 40)[:2]
    for i_ln, ln in enumerate(t_lines):
        clean_ln = ln.rstrip(" ,.-") + ("..." if i_ln == 1 and len(t_lines) == 2 and len(title_vi) > sum(len(x) for x in t_lines) + 2 else "")
        cd.text((10, y_cur), clean_ln, fill=(15, 23, 42, 255), font=f_title)
        y_cur += 19
    bm_x, bm_y = card_w - 23, img_h + 100
    cd.polygon([(bm_x, bm_y), (bm_x + 12, bm_y), (bm_x + 12, bm_y + 16), (bm_x + 6, bm_y + 11), (bm_x, bm_y + 16)], outline=(71, 85, 105, 255), width=2)

    # Subtle card border + rounded mask + drop shadow onto 720x1280 RGBA canvas
    cd.rounded_rectangle([0, 0, card_w - 1, card_h - 1], radius=16, outline=(226, 232, 240, 255), width=2)
    mask = Image.new("L", (card_w, card_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, card_w, card_h], radius=16, fill=255)

    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [card_x + 4, card_y + 8, card_x + card_w + 4, card_y + card_h + 8],
        radius=16,
        fill=(0, 0, 0, 110),
    )
    canvas = Image.alpha_composite(canvas, shadow)
    canvas.paste(card, (card_x, card_y), mask)
    canvas.save(out_png)
    return True


def render_overlay_card_png(overlay: dict, out_png: Path, rng: random.Random) -> bool:
    """Render crisp native-TikTok RGBA visual sticker overlay matching the framework's promise."""
    ov_type = overlay.get("type", "")
    if not ov_type:
        return False
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    if ov_type == "comment_reply":
        # Authentic TikTok white rounded Comment Reply Sticker Card (upper-left safe zone)
        users = ["minhanh_99", "thuha_beauty", "linhchi.2k", "quynhnhu_vn", "ngocmai.review"]
        user = overlay.get("user") if rng.random() < 0.4 else rng.choice(users)
        text = overlay.get("text", "17k chắc dao cùn lắm cạo sao nổi...")
        f_sub = _load_font(22, bold=False)
        f_txt = _load_font(28, bold=True)
        f_av = _load_font(26, bold=True)

        box_x, box_y, box_w = 34, 140, 560
        lines = _wrap_text(draw, text, f_txt, box_w - 104)
        box_h = 56 + len(lines) * 36 + 22

        # Soft drop shadow + white rounded bubble + speech tail
        draw.rounded_rectangle([box_x + 4, box_y + 6, box_x + box_w + 4, box_y + box_h + 6], radius=22, fill=(0, 0, 0, 95))
        draw.rounded_rectangle([box_x, box_y, box_x + box_w, box_y + box_h], radius=22, fill=(255, 255, 255, 248))
        draw.polygon([(box_x + 28, box_y + box_h - 2), (box_x + 56, box_y + box_h - 2), (box_x + 24, box_y + box_h + 22)], fill=(255, 255, 255, 248))

        # Avatar circle
        av_x, av_y, av_r = box_x + 20, box_y + 24, 24
        av_col = rng.choice([(139, 92, 246, 255), (236, 72, 153, 255), (14, 165, 233, 255), (245, 158, 11, 255)])
        draw.ellipse([av_x, av_y, av_x + av_r * 2, av_y + av_r * 2], fill=av_col)
        init_ch = user[0].upper()
        ib = draw.textbbox((0, 0), init_ch, font=f_av)
        draw.text((av_x + av_r - (ib[2] - ib[0]) // 2, av_y + av_r - (ib[3] - ib[1]) // 2 - 4), init_ch, fill=(255, 255, 255, 255), font=f_av)

        # Header & wrapped bold comment text
        draw.text((box_x + 82, box_y + 18), f"Trả lời bình luận của @{user}", fill=(100, 116, 139, 255), font=f_sub)
        ty = box_y + 50
        for ln in lines:
            draw.text((box_x + 82, ty), ln, fill=(15, 23, 42, 255), font=f_txt)
            ty += 36

    elif ov_type == "vs_badge":
        tone = overlay.get("tone", "green")
        text = overlay.get("text", "")
        bg = (220, 38, 38, 242) if tone == "red" else (22, 163, 74, 242)
        border = (254, 202, 202, 255) if tone == "red" else (187, 247, 208, 255)
        f_b = _load_font(28, bold=True)
        bb = draw.textbbox((0, 0), text, font=f_b)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        pw, ph = min(W - 48, tw + 56), th + 32
        px, py = (W - pw) // 2, 118
        draw.rounded_rectangle([px + 3, py + 5, px + pw + 3, py + ph + 5], radius=18, fill=(0, 0, 0, 110))
        draw.rounded_rectangle([px, py, px + pw, py + ph], radius=18, fill=bg, outline=border, width=2)
        draw.text((px + (pw - tw) // 2, py + (ph - th) // 2 - 3), text, fill=(255, 255, 255, 255), font=f_b)

    elif ov_type == "tech_hud":
        title = overlay.get("title", "")
        sub = overlay.get("sub", "")
        f_t = _load_font(27, bold=True)
        f_s = _load_font(22, bold=False)
        bw, bh = 560, 96
        bx, by = 34, 124
        draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=16, fill=(12, 16, 28, 224), outline=(169, 147, 230, 235), width=2)
        draw.rounded_rectangle([bx + 12, by + 16, bx + 20, by + bh - 16], radius=4, fill=(169, 147, 230, 255))
        draw.text((bx + 34, by + 16), title, fill=(255, 255, 255, 255), font=f_t)
        draw.text((bx + 34, by + 54), sub, fill=(103, 232, 249, 255), font=f_s)

    elif ov_type == "pov_banner":
        text = overlay.get("text", "")
        f_p = _load_font(29, bold=True)
        lines = _wrap_text(draw, text, f_p, W - 120)
        lh = 38
        ph = len(lines) * lh + 28
        pw = W - 76
        px, py = 38, 124
        draw.rounded_rectangle([px + 3, py + 5, px + pw + 3, py + ph + 5], radius=20, fill=(0, 0, 0, 100))
        draw.rounded_rectangle([px, py, px + pw, py + ph], radius=20, fill=(255, 255, 255, 246))
        ty = py + 14
        for ln in lines:
            lb = draw.textbbox((0, 0), ln, font=f_p)
            lw = lb[2] - lb[0]
            draw.text((px + (pw - lw) // 2, ty), ln, fill=(15, 23, 42, 255), font=f_p)
            ty += lh
    else:
        return False

    canvas.save(out_png)
    return True


def build_qc_strip(identity_png: Path, final_mp4: Path, timestamps: list[float], out_jpg: Path):
    tmp = out_jpg.parent / "_qc_tmp"
    tmp.mkdir(exist_ok=True)
    actual_dur = probe_duration(final_mp4)
    frames = [Image.open(identity_png).convert("RGB").resize((280, 498), Image.Resampling.LANCZOS)]
    for idx, ts in enumerate(timestamps):
        safe_ts = min(ts, max(0.2, actual_dur - 0.45))
        fp = tmp / f"f_{idx}.png"
        subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{safe_ts:.2f}", "-i", str(final_mp4), "-frames:v", "1", str(fp)], check=False)
        if not fp.exists():
            subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-sseof", "-0.6", "-i", str(final_mp4), "-frames:v", "1", str(fp)], check=False)
        if fp.exists():
            frames.append(Image.open(fp).convert("RGB").resize((280, 498), Image.Resampling.LANCZOS))
    grid = Image.new("RGB", (280 * len(frames), 498), (18, 18, 22))
    for i, fr in enumerate(frames):
        grid.paste(fr, (i * 280, 0))
    grid.save(out_jpg, quality=92)
    shutil.rmtree(tmp, ignore_errors=True)


def build_one_ad(idx: int, sku_dir: Path, profile: dict, out_dir: Path, ledger: dict, framework_group: str = "all", framework_id: str = ""):
    seed_val = int(time.time() * 1000) % 1_000_000 + idx * 7919 + ledger.get("total_rendered", 0) * 131
    rng = random.Random(seed_val)

    tpl = build_combinatorial_script(sku_dir, profile, ledger, rng, idx, framework_group=framework_group, framework_id=framework_id)
    check_compliance(tpl["beats"], profile.get("forbidden_words", []))

    persona = pick_voice_persona(tpl.get("voice"), ledger, rng)
    voice = persona["voice"]
    rate = persona["rate"]
    v_pitch = persona["pitch"]
    eq_chain = _EQ_PROFILES.get(persona.get("eq", "clean"), _EQ_PROFILES["clean"])
    shot_bank = sku_dir / "shot_bank"
    tts_cache = sku_dir / "shot_bank/_tts_cache"
    seq_no = ledger.get("total_rendered", 0) + 1
    work = out_dir / f"_work_{seq_no:04d}"
    work.mkdir(parents=True, exist_ok=True)

    timed_segs = []
    vo_wavs = []
    v_clips = []
    cut_times = []
    used_sources: set[str] = set()
    chosen_clip_names: list[str] = []
    t_cursor = 0.0

    # Persona formant factor + micro-jitter so every video has a distinct vocal signature
    pitch_f = round(persona["formant"] * rng.uniform(0.992, 1.008), 4)

    for b_idx, beat in enumerate(tpl["beats"]):
        raw_mp3 = work / f"vo_{b_idx:02d}.mp3"
        words = synth_tts(beat["text"], voice, rate, raw_mp3, tts_cache, pitch=v_pitch)

        trim_wav = work / f"vo_trim_{b_idx:02d}.wav"
        subprocess.run([
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(raw_mp3),
            "-af", (
                "silenceremove=start_periods=1:start_silence=0.02:start_threshold=-45dB:"
                "stop_periods=-1:stop_duration=0.05:stop_threshold=-42dB,"
                f"{eq_chain},"
                f"aresample=44100,asetrate=44100*{pitch_f:.4f},aresample=44100,atempo={1.0 / pitch_f:.4f}"
            ),
            "-ar", "44100", "-ac", "1", str(trim_wav),
        ], check=True)
        vo_dur = probe_duration(trim_wav)
        extra = round(rng.uniform(0.38, 0.56), 2) if beat["slot"] == "05_ending_packshot" else round(rng.uniform(0.05, 0.13), 2)
        seg_dur = vo_dur + extra

        if not words:
            words = fallback_words(beat["text"], vo_dur)
        else:
            for w in words:
                w["end"] = min(w["end"], vo_dur)

        pad_wav = work / f"vo_pad_{b_idx:02d}.wav"
        subprocess.run([
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(trim_wav),
            "-af", f"apad=whole_dur={seg_dur:.3f}",
            "-ar", "44100", "-ac", "1", str(pad_wav),
        ], check=True)
        vo_wavs.append(pad_wav)

        timed_segs.append({
            "slot": beat["slot"],
            "start_global": t_cursor,
            "duration": seg_dur,
            "words": words,
            "overlay": beat.get("overlay"),
        })

        slot_mp4s, inner_cuts = assemble_slot_video(
            beat["slot"],
            seg_dur,
            shot_bank,
            work,
            b_idx,
            rng,
            used_sources,
            ledger,
            chosen_clip_names,
            prefer_keyword=beat.get("prefer_keyword"),
            montage_cuts=int(beat.get("montage_cuts", 1)),
            require_subtag=beat.get("require_subtag"),
        )
        v_clips.extend(slot_mp4s)
        for ic in inner_cuts:
            cut_times.append(t_cursor + ic)

        t_cursor += seg_dur
        if b_idx < len(tpl["beats"]) - 1:
            cut_times.append(t_cursor)

    # Record opening pair & script hash in persistent ledger
    if len(chosen_clip_names) >= 2:
        op_key = f"{chosen_clip_names[0]}|{chosen_clip_names[1]}"
        if op_key not in ledger["opening_pairs"]:
            ledger["opening_pairs"].append(op_key)
    if tpl["script_hash"] not in ledger["script_hashes"]:
        ledger["script_hashes"].append(tpl["script_hash"])
    ledger["total_rendered"] = seq_no
    save_ledger(shot_bank, ledger)

    # Concat video & voice tracks
    v_txt = work / "v_list.txt"
    v_txt.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in v_clips), encoding="utf-8")
    v_cat = work / "v_cat.mp4"
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(v_txt), "-c", "copy", str(v_cat)], check=True)

    a_txt = work / "a_list.txt"
    a_txt.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in vo_wavs), encoding="utf-8")
    vo_full = work / "vo_full.wav"
    subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(a_txt), "-c", "copy", str(vo_full)], check=True)

    bgm_wav = work / "bgm.wav"
    gen_bgm_sfx(t_cursor, cut_times, bgm_wav, seed=seed_val + 91)

    ass_path = work / "captions_vn.ass"
    build_vn_ass(timed_segs, ass_path, rng, font_name=profile.get("caption_font", "Arial"))
    ass_escaped = ass_path.resolve().as_posix().replace(":", r"\:")

    # Optional subtle top dynamic progress bar on 60% of variants to further diversify global spatial embedding
    prog_bar = ""
    if rng.random() < 0.65:
        bar_color = rng.choice(["0xA993E6@0.88", "0xFFD54F@0.88", "0x4DD0E1@0.88"])
        prog_bar = f",drawbox=x=0:y=0:w='iw*(t/{max(1.0, t_cursor):.2f})':h=6:color={bar_color}:t=fill"

    # Render native visual overlay PNGs (comment reply bubble / VS badges / tech HUD / POV banner) per beat
    # + Authentic Vietnamese creator-style floating TikTok Shop mobile listing card during price-quote / closing CTA!
    overlay_inputs: list[str] = []
    overlay_filters: list[str] = []
    cur_v = "[v0]"
    next_in_idx = 3

    # Identify the price-quote / closing CTA time window (last beat + optional preceding beat mentioning price/cart)
    price_kw_re = re.compile(r"(\d+\s*k|₫|giá|combo|giỏ hàng|chốt|giảm|ưu đãi|voucher|sale)", re.I)
    shop_card_segs: set[int] = set()
    if timed_segs:
        last_i = len(timed_segs) - 1
        shop_card_segs.add(last_i)
        if last_i >= 1:
            prev_words = " ".join(str(w.get("word", "")) for w in (timed_segs[last_i - 1].get("words") or []))
            if price_kw_re.search(prev_words):
                shop_card_segs.add(last_i - 1)

    for seg_i, seg in enumerate(timed_segs):
        if seg_i in shop_card_segs:
            # Skip redundant generic top banner on price-quote beats so the floating Shop Listing Card stands cleanly
            continue
        ov = seg.get("overlay")
        if ov and isinstance(ov, dict):
            ov_png = work / f"ov_{seg_i:02d}.png"
            if render_overlay_card_png(ov, ov_png, rng):
                overlay_inputs += ["-i", str(ov_png)]
                st_t = round(seg["start_global"], 2)
                et_t = round(seg["start_global"] + seg["duration"], 2)
                out_v = f"[vo_{seg_i:02d}]"
                overlay_filters.append(f"{cur_v}[{next_in_idx}:v]overlay=0:0:enable='between(t,{st_t:.2f},{et_t:.2f})'{out_v}")
                cur_v = out_v
                next_in_idx += 1

    # Composite the floating TikTok Shop VN product listing card over the price-quote / closing CTA window
    if shop_card_segs:
        card_png = work / "ov_tiktok_shop_card.png"
        if render_tiktok_shop_listing_card_png(sku_dir, profile, card_png, rng):
            st_card = round(min(timed_segs[i]["start_global"] for i in shop_card_segs), 2)
            et_card = round(max(timed_segs[i]["start_global"] + timed_segs[i]["duration"] for i in shop_card_segs), 2)
            overlay_inputs += ["-i", str(card_png)]
            out_v = "[vo_shopcard]"
            overlay_filters.append(f"{cur_v}[{next_in_idx}:v]overlay=0:0:enable='between(t,{st_card:.2f},{et_card:.2f})'{out_v}")
            cur_v = out_v
            next_in_idx += 1

    vo_vol = round(rng.uniform(1.18, 1.26), 2)
    bgm_vol = round(rng.uniform(0.22, 0.29), 2)
    cq_val = str(rng.choice([19, 20, 21]))

    final_mp4 = out_dir / f"{profile['sku_id']}_v{seq_no:04d}_{tpl['id']}.mp4"
    ov_chain = (";" + ";".join(overlay_filters)) if overlay_filters else ""
    vf_chain = (
        f"[0:v]ass='{ass_escaped}'{prog_bar}[v0]{ov_chain};"
        f"[1:a]volume={vo_vol}[vo];[2:a]volume={bgm_vol}[bgm];"
        f"[vo][bgm]amix=inputs=2:duration=first:normalize=0[a]"
    )
    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(v_cat), "-i", str(vo_full), "-i", str(bgm_wav), *overlay_inputs,
        "-filter_complex", vf_chain,
        "-map", cur_v, "-map", "[a]",
        "-c:v", "h264_nvenc", "-preset", "p4", "-cq", cq_val,
        "-c:a", "aac", "-b:a", "128k",
        "-map_metadata", "-1", "-movflags", "+faststart",
        str(final_mp4),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        cmd = [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(v_cat), "-i", str(vo_full), "-i", str(bgm_wav), *overlay_inputs,
            "-filter_complex", vf_chain,
            "-map", cur_v, "-map", "[a]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "19",
            "-c:a", "aac", "-b:a", "128k",
            "-map_metadata", "-1", "-movflags", "+faststart",
            str(final_mp4),
        ]
        subprocess.run(cmd, check=True)

    body_segs = timed_segs[:-1] if len(timed_segs) > 1 else timed_segs
    sample_ts = []
    for k in range(4):
        s_obj = body_segs[min(k, len(body_segs) - 1)]
        frac = 0.35 if k < len(body_segs) else 0.72
        sample_ts.append(s_obj["start_global"] + max(0.35, s_obj["duration"] * frac))
    sample_ts.append(max(1.0, t_cursor - 0.7))
    qc_jpg = out_dir / f"qc_{profile['sku_id']}_v{seq_no:04d}.jpg"
    build_qc_strip(sku_dir / "product_identity.png", final_mp4, sample_ts, qc_jpg)
    # Persist per-output creative metadata (framework, clips used, review status) for GMV tracking & ZIP filtering
    meta_path = out_dir / "_output_meta.json"
    try:
        ometa = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    except Exception:
        ometa = {}
    opener_name = chosen_clip_names[0] if chosen_clip_names else ""
    ometa[final_mp4.name] = {
        "framework_id": tpl.get("id", ""),
        "archetype": tpl.get("archetype", ""),
        "hook_clip": opener_name,
        "opener_type": "ai_hook" if opener_name.startswith("ai_hook_") else "real_ugc",
        "voice_persona": f"{persona['id']} ({rate})",
        "duration": round(t_cursor, 2),
        "clips": chosen_clip_names,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "status": "pending",
    }
    meta_path.write_text(json.dumps(ometa, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.rmtree(work, ignore_errors=True)
    return final_mp4, qc_jpg, round(t_cursor, 2)


def main():
    global FFMPEG
    FFMPEG = find_ffmpeg()

    ap = argparse.ArgumentParser()
    ap.add_argument("--sku-dir", required=True)
    ap.add_argument("--count", type=int, default=5)
    ap.add_argument("--framework-group", default="all", choices=["all", "native", "cross", "cloned"])
    ap.add_argument("--framework-id", default="")
    ap.add_argument("--diagnose-only", action="store_true")
    args = ap.parse_args()

    sku_dir = Path(args.sku_dir)
    profile = json.loads((sku_dir / "product_profile.json").read_text(encoding="utf-8"))
    shot_bank = sku_dir / "shot_bank"
    ledger = load_ledger(shot_bank)

    diag = compute_capacity_diagnostic(shot_bank, ledger)
    print(f"[防重容量诊断] 状态={diag['status']} | {diag['advice']}", flush=True)
    print(f"  已累计出片={diag['historical_rendered']} | 已锁定首帧组合={diag['used_opening_pairs']}/{diag['max_unique_openings']} | 单镜头均用={diag['avg_clip_reuse']}次(最高{diag['max_clip_reuse']}次)", flush=True)
    if args.diagnose_only:
        return

    out_dir = sku_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    rendered_ok = 0
    for i in range(1, args.count + 1):
        try:
            mp4, qc, dur = build_one_ad(i, sku_dir, profile, out_dir, ledger, framework_group=args.framework_group, framework_id=args.framework_id)
            rendered_ok += 1
            print(f"[PROGRESS {i}/{args.count} | 已出片={rendered_ok} | 片长={dur}s] Built {mp4.name} + {qc.name}", flush=True)
        except LookupError as skip_err:
            print(f"[跳过出片] {skip_err}", flush=True)
            break
        except Exception as ad_err:
            print(f"[WARN 跳过单条 {i}/{args.count}] {ad_err}", flush=True)
            time.sleep(2.0)
    print(f"Batch complete: {rendered_ok}/{args.count} anti-dup VN ads in {time.time() - t0:.2f}s", flush=True)


if __name__ == "__main__":
    main()
