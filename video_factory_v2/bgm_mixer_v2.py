#!/usr/bin/env python3
"""
Video Factory V2 — Commercial-License BGM Registry & FFmpeg Voice-Ducking Mixer (`ORD_20261226_007` Step 3 ⑦).

Strictly enforces `pipeline_rules_v1.json` (`audio` & `usage_caps`):
  - `voice_lufs`: -14 LUFS
  - `bgm_below_voice_db`: 14 dB (BGM bed normalized to <= -28 LUFS, further ducked under voice via sidechaincompress)
  - `ducking`: True (FFmpeg `sidechaincompress` driven by voice track so BGM ducks smoothly whenever speech is active)
  - `commercial_licence_required`: True (every track MUST carry non-empty title, artist, source, license_type, license_url)
  - `same_track_per_sku_per_week`: <= 3
  - ZERO ripped tracks from TikTok/competitor videos; original raw clip audio is ALWAYS stripped (`-an`).
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from config import FFMPEG, PROJECT_DIR, VAULT_ROOT, load_pipeline_rules

BGM_REGISTRY_PATH = PROJECT_DIR / "bgm_registry_v1.json"
BGM_VAULT_DIR = VAULT_ROOT / "00_bgm_vault"

REQUIRED_MOODS = ("home_soft", "slow_soft", "upbeat_light", "rhythm")
REQUIRED_TRACK_FIELDS = ("track_id", "title", "artist", "mood", "bpm", "source", "license_type", "license_url", "commercial_ok")


def load_bgm_registry(registry_path: Path | None = None) -> dict[str, Any]:
    p = registry_path or BGM_REGISTRY_PATH
    if not p.exists():
        raise FileNotFoundError(f"Missing commercial BGM registry: {p}")
    data = json.loads(p.read_text(encoding="utf-8-sig"))
    return data


def validate_bgm_registry(registry: dict[str, Any] | None = None) -> tuple[bool, list[str]]:
    """Machine-verify the 12-track commercial BGM registry against SOP V1.1 Section 8."""
    reg = registry if registry is not None else load_bgm_registry()
    errors: list[str] = []
    tracks = reg.get("tracks") or []
    if len(tracks) < 12:
        errors.append(f"expected>=12_tracks_got_{len(tracks)}")

    by_mood: dict[str, int] = {m: 0 for m in REQUIRED_MOODS}
    seen_ids: set[str] = set()
    for t in tracks:
        tid = str(t.get("track_id") or "")
        if not tid or tid in seen_ids:
            errors.append(f"invalid_or_duplicate_track_id:{tid}")
        seen_ids.add(tid)
        for f in REQUIRED_TRACK_FIELDS:
            val = t.get(f)
            if val is None or (isinstance(val, str) and not val.strip()):
                errors.append(f"track[{tid}]_missing_field:{f}")
        if not bool(t.get("commercial_ok")):
            errors.append(f"track[{tid}]_not_commercial_ok")
        lic_url = str(t.get("license_url") or "")
        if not lic_url.startswith("http"):
            errors.append(f"track[{tid}]_invalid_license_url:{lic_url}")
        src = str(t.get("source") or "").lower()
        if any(bad in src for bad in ("tiktok_rip", "douyin_rip", "extracted_from_video", "unknown")):
            errors.append(f"track[{tid}]_forbidden_source:{src}")
        mood = str(t.get("mood") or "")
        if mood in by_mood:
            by_mood[mood] += 1
        else:
            errors.append(f"track[{tid}]_unknown_mood:{mood}")

    for m, cnt in by_mood.items():
        if cnt < 3:
            errors.append(f"mood[{m}]_has_{cnt}_tracks_need>=3")

    return (len(errors) == 0), errors


def pick_bgm_track(
    moods: list[str],
    *,
    recent_track_counts: dict[str, int] | None = None,
    max_uses_per_week: int = 3,
    registry: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """
    Choose an eligible commercial-license track matching `moods` while honoring
    `same_track_per_sku_per_week <= 3`. Returns None if `moods` is `["none"]` or no track eligible.
    """
    clean_moods = [m for m in moods if m and m.lower() != "none"]
    if not clean_moods:
        return None
    reg = registry if registry is not None else load_bgm_registry()
    counts = recent_track_counts or {}
    cands = []
    for t in reg.get("tracks") or []:
        if not bool(t.get("commercial_ok")):
            continue
        if t.get("mood") not in clean_moods:
            continue
        used = int(counts.get(t["track_id"], 0))
        if used >= max_uses_per_week:
            continue
        local_exists = 1 if (t.get("local_file") and Path(t["local_file"]).exists()) else 0
        cands.append((used, -local_exists, t["track_id"], t))
    if not cands:
        return None
    cands.sort(key=lambda x: (x[0], x[1], x[2]))
    return cands[0][3]


def build_ducking_filter_complex(
    duration_sec: float,
    *,
    voice_lufs: float = -14.0,
    bgm_below_voice_db: float = 14.0,
    ducking: bool = True,
) -> str:
    """
    Build deterministic FFmpeg filter_complex that:
      1) Normalizes voice [0:a] to `voice_lufs` (-14 LUFS) and splits into main + sidechain trigger
      2) Normalizes BGM [1:a] to `voice_lufs - bgm_below_voice_db` (-28 LUFS, i.e., >=14 dB below voice)
      3) Applies smooth fade-in (0.35s) & fade-out (0.8s)
      4) Applies `sidechaincompress` driven by voice when `ducking=True` (further ducks BGM when voice speaks)
      5) Mixes voice + ducked BGM with `amix=inputs=2:duration=first:normalize=0` + peak limiter (-1.5 dBFS)
    """
    bgm_target_lufs = round(voice_lufs - bgm_below_voice_db, 1)
    fade_out_start = max(0.5, round(duration_sec - 0.8, 2))
    if ducking:
        return (
            f"[0:a]aformat=sample_rates=44100:channel_layouts=stereo,"
            f"loudnorm=I={voice_lufs:.1f}:TP=-1.5:LRA=7,asplit=2[vox][vox_sc];"
            f"[1:a]aformat=sample_rates=44100:channel_layouts=stereo,"
            f"atrim=0:{duration_sec:.3f},asetpts=PTS-STARTPTS,"
            f"loudnorm=I={bgm_target_lufs:.1f}:TP=-6.0:LRA=9,"
            f"afade=t=in:st=0:d=0.35,afade=t=out:st={fade_out_start:.2f}:d=0.80[bgm_lvl];"
            f"[bgm_lvl][vox_sc]sidechaincompress=threshold=0.025:ratio=6:attack=25:release=260:makeup=1[bgm_duck];"
            f"[vox][bgm_duck]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
            f"alimiter=limit=0.89:attack=5:release=50[aout]"
        )
    return (
        f"[0:a]aformat=sample_rates=44100:channel_layouts=stereo,"
        f"loudnorm=I={voice_lufs:.1f}:TP=-1.5:LRA=7[vox];"
        f"[1:a]aformat=sample_rates=44100:channel_layouts=stereo,"
        f"atrim=0:{duration_sec:.3f},asetpts=PTS-STARTPTS,"
        f"loudnorm=I={bgm_target_lufs:.1f}:TP=-6.0:LRA=9,"
        f"afade=t=in:st=0:d=0.35,afade=t=out:st={fade_out_start:.2f}:d=0.80[bgm_lvl];"
        f"[vox][bgm_lvl]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
        f"alimiter=limit=0.89:attack=5:release=50[aout]"
    )


def mix_bgm_into_video(
    video_in: Path,
    bgm_audio_path: Path,
    video_out: Path,
    duration_sec: float,
    *,
    track_meta: dict[str, Any],
    rules: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Mix a verified commercial-license BGM track into an already-rendered voice video (`video_in`),
    preserving video stream untouched (`-c:v copy`) while enforcing -14 LUFS voice & >=14 dB ducked BGM.
    """
    r = rules if rules is not None else load_pipeline_rules()
    acfg = r.get("audio") or {}
    if bool(acfg.get("commercial_licence_required", True)):
        if not bool(track_meta.get("commercial_ok")) or not str(track_meta.get("license_url") or "").startswith("http"):
            raise ValueError(f"Refusing non-commercial or unlicensed BGM track: {track_meta.get('track_id')}")
    if not bgm_audio_path.exists():
        raise FileNotFoundError(f"BGM audio file missing on disk: {bgm_audio_path}")

    voice_lufs = float(acfg.get("voice_lufs", -14.0))
    bgm_below_db = float(acfg.get("bgm_below_voice_db", 14.0))
    ducking = bool(acfg.get("ducking", True))

    fc = build_ducking_filter_complex(
        duration_sec=duration_sec,
        voice_lufs=voice_lufs,
        bgm_below_voice_db=bgm_below_db,
        ducking=ducking,
    )
    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video_in),
        "-stream_loop", "-1", "-i", str(bgm_audio_path),
        "-filter_complex", fc,
        "-map", "0:v:0", "-map", "[aout]",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
        "-shortest", "-movflags", "+faststart",
        str(video_out),
    ]
    subprocess.run(cmd, check=True)
    return {
        "enabled": True,
        "track_id": track_meta["track_id"],
        "title": track_meta["title"],
        "artist": track_meta["artist"],
        "mood": track_meta["mood"],
        "bpm": track_meta["bpm"],
        "source": track_meta["source"],
        "license_type": track_meta["license_type"],
        "license_url": track_meta["license_url"],
        "voice_lufs": voice_lufs,
        "bgm_target_lufs": round(voice_lufs - bgm_below_db, 1),
        "bgm_below_voice_db": bgm_below_db,
        "ducking": ducking,
    }
