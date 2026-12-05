#!/usr/bin/env python3
"""Multi-SKU TikTok Paid-Ad Remix & Batch Render Engine (Vietnam / SEA).

Takes any SKU folder under products/<sku>/ with:
  - product_profile.json
  - product_identity.png
  - shot_bank/{01_hook_pain,02_action_demo,03_proof_result,04_product_closeup,05_ending_packshot}

Produces N distinct, high-ROI paid-ad variants with:
  - Real dynamic video shots rearranged per framework angle
  - Zero frozen frames (auto-pairs short proof shots with real shave lead-in)
  - Brisk Vietnamese Edge-TTS (HoaiMy / NamMinh) with retry + local cache
  - Vietnamese diacritic-safe word-highlighted ASS captions (Arial Bold)
  - Non-copyright percussive BGM + cut SFX + anti-dup randomization + metadata strip
  - 6-frame QC contact sheet per video
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import time
import wave
import edge_tts
import numpy as np
from PIL import Image

W, H = 720, 1280
FPS = 30
FFMPEG = None


def find_ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def probe_duration(path: Path) -> float:
    res = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr)
    if not m:
        raise RuntimeError(f"Cannot parse duration for {path}: {res.stderr}")
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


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


async def _tts_async(text: str, voice: str, rate: str, out_mp3: Path):
    comm = edge_tts.Communicate(text, voice, rate=rate)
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


def synth_tts(text: str, voice: str, rate: str, out_mp3: Path, cache_dir: Path, retries: int = 4) -> list[dict]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(f"{voice}|{rate}|{text}".encode("utf-8")).hexdigest()[:16]
    c_mp3 = cache_dir / f"{key}.mp3"
    c_json = cache_dir / f"{key}.json"
    if c_mp3.exists() and c_json.exists():
        shutil.copy2(c_mp3, out_mp3)
        return json.loads(c_json.read_text(encoding="utf-8"))

    last_err = None
    for attempt in range(1, retries + 1):
        try:
            words = asyncio.run(_tts_async(text, voice, rate, out_mp3))
            shutil.copy2(out_mp3, c_mp3)
            c_json.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
            return words
        except Exception as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(1.2 * attempt)
    raise RuntimeError(f"Edge-TTS failed after {retries} attempts: {last_err}") from last_err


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


def build_vn_ass(timed_segs: list[dict], ass_path: Path, font_name: str = "Arial"):
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TikTokVN,{font_name},44,&H00FFFFFF,&H0000FFFF,&H00181024,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,38,38,325,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for seg in timed_segs:
        off = seg["start_global"]
        words = seg["words"]
        chunk_size = 4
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
                        parts.append(r"{\c&H003CEBFF&\fscx108\fscy108}" + clean + r"{\c&H00FFFFFF&\fscx100\fscy100}")
                    else:
                        parts.append(clean)
                lines.append(f"Dialogue: 0,{_to_ass_time(st)},{_to_ass_time(et)},TikTokVN,,0,0,0,,{' '.join(parts)}\n")
    ass_path.write_text("".join(lines), encoding="utf-8")


def gen_bgm_sfx(duration: float, cut_times: list[float], out_wav: Path, seed: int, sr: int = 44100):
    rng = random.Random(seed)
    n = int(round(duration * sr))
    t = np.linspace(0, duration, n, endpoint=False, dtype=np.float32)

    chords = rng.choice([
        [220.0, 277.18, 329.63],
        [196.0, 246.94, 293.66],
        [246.94, 311.13, 369.99],
    ])
    bed = np.zeros(n, dtype=np.float32)
    for f in chords:
        bed += 0.022 * np.sin(2 * np.pi * f * t)
    bed *= (0.65 + 0.35 * np.sin(2 * np.pi * 2.1 * t)).astype(np.float32)

    np_rng = np.random.default_rng(seed)
    step = int(0.24 * sr)
    for pos in range(0, n - int(0.04 * sr), step):
        hl = int(0.028 * sr)
        env = np.exp(-np.linspace(0, 7, hl, dtype=np.float32))
        noise = np_rng.normal(0, 0.016, hl).astype(np.float32)
        bed[pos:pos + hl] += np.diff(noise, prepend=0) * env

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
            pop = 0.045 * np.sin(2 * np.pi * (440 - 190 * pt / (sl / sr)) * pt) * env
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


def check_compliance(template: dict, forbidden: list[str]):
    for b in template["beats"]:
        low = b["text"].lower()
        for bad in forbidden:
            if bad.lower() in low:
                raise ValueError(f"Compliance guard blocked '{bad}' in {template['id']}: {b['text']}")


def render_subclip(src: Path, target_dur: float, out_mp4: Path, rng: random.Random, allow_flip: bool):
    """Trim/speed-fit a real atomic video clip to exact target_dur with anti-dup micro transforms."""
    src_dur = probe_duration(src)
    # Slight random offset if source is longer than target
    max_start = max(0.0, src_dur - target_dur - 0.05)
    start_at = round(rng.uniform(0.0, min(0.8, max_start)), 2) if max_start > 0.1 else 0.0

    # Mild anti-dup filter chain (never mirror TikTok clips that may contain baked-in text)
    can_flip = allow_flip and (not src.name.startswith(("xtt_", "tt_", "url_TikTok_")))
    flip = "hflip," if (can_flip and rng.random() < 0.5) else ""
    bri = round(rng.uniform(-0.015, 0.018), 3)
    con = round(rng.uniform(0.99, 1.04), 3)
    sat = round(rng.uniform(0.99, 1.05), 3)
    # Slight scale+crop jitter
    pad_w = rng.choice([728, 736, 744])
    pad_h = int(round(pad_w * (H / W)))
    ox = rng.randint(0, pad_w - W)
    oy = rng.randint(0, pad_h - H)

    # If src_dur < target_dur, loop seamlessly via -stream_loop -1 so video never ends early
    loop_args = ["-stream_loop", "-1"] if src_dur < target_dur + 0.1 else []

    vf = (
        f"{flip}"
        f"scale={pad_w}:{pad_h}:flags=lanczos,crop={W}:{H}:{ox}:{oy},"
        f"eq=brightness={bri}:contrast={con}:saturation={sat},fps={FPS},format=yuv420p"
    )
    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        *loop_args, "-ss", f"{start_at:.2f}", "-i", str(src),
        "-t", f"{target_dur:.3f}",
        "-vf", vf,
        "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20", "-an", str(out_mp4),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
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
    if "_auto_" in stem:
        return stem.split("_auto_")[0]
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
    prefer_keyword: str | None = None,
) -> list[Path]:
    """Pick 1 or 2 real video clips to fill target_dur cleanly while avoiding repeating the same creator."""
    slot_dir = shot_bank / slot
    cands = sorted(slot_dir.glob("*.mp4"))
    if not cands:
        raise FileNotFoundError(f"No clips in {slot_dir}")

    allow_flip = (slot != "05_ending_packshot")

    def pick_diverse(pool: list[Path], kw: str | None = None) -> Path:
        fresh = [c for c in pool if source_id_of(c) not in used_sources]
        base = fresh if fresh else pool
        if kw:
            matched = [c for c in base if kw.lower() in c.stem.lower()]
            if not matched:
                matched = [c for c in pool if kw.lower() in c.stem.lower()]
            if matched:
                return rng.choice(matched)
        return rng.choice(base)

    primary = pick_diverse(cands, prefer_keyword)
    if allow_flip:
        used_sources.add(source_id_of(primary))
    p_dur = probe_duration(primary)
    out_clips = []

    # Special editorial rule: if proof clip is short (like 1.4s palm hair proof),
    # lead in ONLY with an exact-mold demo clip from 02_action_demo (NEVER 01_hook_pain old tools!)
    if slot == "03_proof_result" and p_dur < target_dur - 0.35:
        lead_cands = sorted((shot_bank / "02_action_demo").glob("*.mp4"))
        if lead_cands:
            lead = pick_diverse(lead_cands)
            used_sources.add(source_id_of(lead))
            proof_dur = min(p_dur * 1.15, max(1.3, target_dur * 0.42))
            lead_dur = max(0.8, target_dur - proof_dur)
            c1 = work / f"b{beat_idx:02d}_lead.mp4"
            c2 = work / f"b{beat_idx:02d}_proof.mp4"
            render_subclip(lead, lead_dur, c1, rng, allow_flip=True)
            render_subclip(primary, proof_dur, c2, rng, allow_flip=True)
            return [c1, c2]

    # If beat is long (e.g., > 5.0s) and slot has multiple clips, split across 2 different creators!
    if target_dur > 5.0 and len(cands) >= 2 and allow_flip:
        others = [c for c in cands if source_id_of(c) != source_id_of(primary)] or [c for c in cands if c != primary]
        secondary = pick_diverse(others)
        used_sources.add(source_id_of(secondary))
        d1 = round(target_dur * 0.52, 3)
        d2 = round(target_dur - d1, 3)
        c1 = work / f"b{beat_idx:02d}_part1.mp4"
        c2 = work / f"b{beat_idx:02d}_part2.mp4"
        render_subclip(primary, d1, c1, rng, allow_flip=True)
        render_subclip(secondary, d2, c2, rng, allow_flip=True)
        return [c1, c2]

    c1 = work / f"b{beat_idx:02d}_main.mp4"
    render_subclip(primary, target_dur, c1, rng, allow_flip=allow_flip)
    out_clips.append(c1)
    return out_clips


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


def build_one_ad(idx: int, sku_dir: Path, profile: dict, out_dir: Path):
    rng = random.Random(3000 + idx * 97)
    templates = profile["shot_templates"]
    tpl = templates[(idx - 1) % len(templates)]
    check_compliance(tpl, profile.get("forbidden_words", []))

    voice = tpl.get("voice") or rng.choice(profile["voices"])
    rate = tpl.get("rate", "+11%")
    shot_bank = sku_dir / "shot_bank"
    tts_cache = sku_dir / "shot_bank/_tts_cache"
    work = out_dir / f"_work_{idx:03d}"
    work.mkdir(parents=True, exist_ok=True)

    timed_segs = []
    vo_wavs = []
    v_clips = []
    cut_times = []
    used_sources: set[str] = set()
    t_cursor = 0.0

    for b_idx, beat in enumerate(tpl["beats"]):
        raw_mp3 = work / f"vo_{b_idx:02d}.mp3"
        words = synth_tts(beat["text"], voice, rate, raw_mp3, tts_cache)

        trim_wav = work / f"vo_trim_{b_idx:02d}.wav"
        subprocess.run([
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(raw_mp3),
            "-af", "silenceremove=start_periods=1:start_silence=0.02:start_threshold=-45dB:stop_periods=-1:stop_duration=0.05:stop_threshold=-42dB",
            "-ar", "44100", "-ac", "1", str(trim_wav),
        ], check=True)
        vo_dur = probe_duration(trim_wav)
        extra = 0.45 if beat["slot"] == "05_ending_packshot" else 0.08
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
        })

        slot_mp4s = assemble_slot_video(
            beat["slot"], seg_dur, shot_bank, work, b_idx, rng, used_sources, prefer_keyword=beat.get("prefer_keyword")
        )
        v_clips.extend(slot_mp4s)

        t_cursor += seg_dur
        if b_idx < len(tpl["beats"]) - 1:
            cut_times.append(t_cursor)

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
    gen_bgm_sfx(t_cursor, cut_times, bgm_wav, seed=5000 + idx * 13)

    ass_path = work / "captions_vn.ass"
    build_vn_ass(timed_segs, ass_path, font_name=profile.get("caption_font", "Arial"))
    ass_escaped = ass_path.resolve().as_posix().replace(":", r"\:")

    final_mp4 = out_dir / f"{profile['sku_id']}_v{idx:03d}_{tpl['id']}.mp4"
    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(v_cat), "-i", str(vo_full), "-i", str(bgm_wav),
        "-filter_complex",
        f"[0:v]ass='{ass_escaped}'[v];[1:a]volume=1.22[vo];[2:a]volume=0.26[bgm];[vo][bgm]amix=inputs=2:duration=first:normalize=0[a]",
        "-map", "[v]", "-map", "[a]",
        "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20",
        "-c:a", "aac", "-b:a", "128k",
        "-map_metadata", "-1", "-movflags", "+faststart",
        str(final_mp4),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        cmd = [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(v_cat), "-i", str(vo_full), "-i", str(bgm_wav),
            "-filter_complex",
            f"[0:v]ass='{ass_escaped}'[v];[1:a]volume=1.22[vo];[2:a]volume=0.26[bgm];[vo][bgm]amix=inputs=2:duration=first:normalize=0[a]",
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "19",
            "-c:a", "aac", "-b:a", "128k",
            "-map_metadata", "-1", "-movflags", "+faststart",
            str(final_mp4),
        ]
        subprocess.run(cmd, check=True)

    # Sample 5 key moments across the video for visual QC
    sample_ts = [
        0.8,
        timed_segs[1]["start_global"] + max(0.5, timed_segs[1]["duration"] - 0.6),
        timed_segs[2]["start_global"] + 1.0,
        timed_segs[3]["start_global"] + 1.5,
        max(1.0, t_cursor - 0.7),
    ]
    qc_jpg = out_dir / f"qc_{profile['sku_id']}_v{idx:03d}.jpg"
    build_qc_strip(sku_dir / "product_identity.png", final_mp4, sample_ts, qc_jpg)
    shutil.rmtree(work, ignore_errors=True)
    return final_mp4, qc_jpg, round(t_cursor, 2)


def main():
    global FFMPEG
    FFMPEG = find_ffmpeg()

    ap = argparse.ArgumentParser()
    ap.add_argument("--sku-dir", required=True)
    ap.add_argument("--count", type=int, default=3)
    args = ap.parse_args()

    sku_dir = Path(args.sku_dir)
    profile = json.loads((sku_dir / "product_profile.json").read_text(encoding="utf-8"))
    out_dir = sku_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    for i in range(1, args.count + 1):
        mp4, qc, dur = build_one_ad(i, sku_dir, profile, out_dir)
        print(f"[{i}/{args.count}] Built {mp4.name} ({dur}s) + {qc.name}")
    print(f"Batch complete: {args.count} VN TikTok ads in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
