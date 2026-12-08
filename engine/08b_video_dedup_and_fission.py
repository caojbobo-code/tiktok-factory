#!/usr/bin/env python3
"""
Phase 3 Video Optimization & Strategy Engine:
  1. Perceptual Video Fingerprint Dedup Gate (3-frame 64-bit dHash @ 10% / 50% / 85% duration)
     - Stores per-SKU fingerprints in `products/<sku>/dedup_hashes.json`
     - Exposes `check_duplicate(mp4_path, sku_dir, threshold=0.85) -> (is_dup, max_sim, matched_file)`
  2. Viral Fission Planner (`plan_viral_fission`):
     - Turns winning videos (orders >= 3) into a 10-variant fission manifest (`products/<sku>/fission_queue.json`)
     - Exact 50% AI hook / 50% real hook A/B split, distinct BGM tracks & Vietnamese subtitle hooks
     - Locks the winning core body structure (framework + body clips)
  3. Source Deficit Auto-Refill (`check_source_deficits`):
     - Scans active SKUs for raw source count (`raw_sources` / `raw_videos` / `urls.txt` / `shot_bank`)
     - Emits deficit alerts (<30 raw sources) to `config/video_strategy_state.json`
     - Optional `--dispatch-hub` creates deduplicated GrokBot refill tasks via `tri_agent_hub/hub_cli.py`
  4. New SKU Cold-Start Pack Planner (`plan_cold_start`):
     - Generates a 30-video Day-1 test plan across 6 distinct frameworks (5 per framework) + Day-2 Top-3 pruning rules
  5. Holiday Template Auto-Activation (`get_active_holiday_template`):
     - Reads `config/holiday_templates.json` (`12.12_mega_sale`, `vn_tet_2027`, etc.)
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import datetime as dt
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PRODUCTS_ROOT = ROOT / "products"
CONFIG_DIR = ROOT / "config"
HOLIDAY_TEMPLATES_PATH = CONFIG_DIR / "holiday_templates.json"
VIDEO_STRATEGY_STATE_PATH = CONFIG_DIR / "video_strategy_state.json"
FRAMEWORK_WEIGHTS_PATH = CONFIG_DIR / "framework_weights.json"
HUB_CLI_PATH = ROOT / "tri_agent_hub" / "hub_cli.py"

sys.path.insert(0, str(ROOT / "workflows"))
try:
    import silent_win  # noqa: F401 - suppress flashing CMD windows on Windows
except Exception:
    pass

ACTIVE_SKUS: list[str] = [
    "dishcloth_zero_vn",
    "oval_face_sponge_vn",
    "laptop_stand_mini_vn",
    "eyebrow_razor_fulltest",
]

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm"}
FRAME_FRACTIONS: tuple[float, float, float] = (0.10, 0.50, 0.85)
DEFAULT_DEDUP_THRESHOLD = 0.85
DEFAULT_MIN_RAW_SOURCES = 30

BGM_TRACK_CATALOG: list[dict[str, Any]] = [
    {"id": "bgm_01_upbeat_pop_126", "bpm": 126, "mood": "upbeat_pop", "seed": 101, "volume": 0.25},
    {"id": "bgm_02_fresh_daily_118", "bpm": 118, "mood": "fresh_daily", "seed": 202, "volume": 0.24},
    {"id": "bgm_03_viral_bounce_130", "bpm": 130, "mood": "viral_bounce", "seed": 303, "volume": 0.26},
    {"id": "bgm_04_crisp_tech_122", "bpm": 122, "mood": "crisp_tech", "seed": 404, "volume": 0.23},
    {"id": "bgm_05_flash_promo_132", "bpm": 132, "mood": "flash_promo", "seed": 505, "volume": 0.27},
    {"id": "bgm_06_clean_lofi_112", "bpm": 112, "mood": "clean_lofi", "seed": 606, "volume": 0.22},
    {"id": "bgm_07_snappy_ugc_124", "bpm": 124, "mood": "snappy_ugc", "seed": 707, "volume": 0.25},
    {"id": "bgm_08_groove_home_120", "bpm": 120, "mood": "groove_home", "seed": 808, "volume": 0.24},
    {"id": "bgm_09_punchy_beat_128", "bpm": 128, "mood": "punchy_beat", "seed": 909, "volume": 0.26},
    {"id": "bgm_10_festive_spark_125", "bpm": 125, "mood": "festive_spark", "seed": 1010, "volume": 0.25},
]

CAPTION_THEMES: list[str] = [
    "cyber_yellow",
    "mint_neon",
    "sky_cyan",
    "coral_gold",
    "lavender_pop",
    "sunset_orange",
    "lime_punch",
    "rose_pink",
]

VOICE_PRESETS: list[str] = [
    "vi-VN-HoaiMyNeural|+11%",
    "vi-VN-NamMinhNeural|+11%",
    "vi-VN-HoaiMyNeural|+18%",
    "vi-VN-HoaiMyNeural|+4%",
    "vi-VN-NamMinhNeural|+18%",
]

FALLBACK_VI_SUBTITLE_HOOKS: list[str] = [
    "Xem xong 3 giây đầu là hiểu sao nhà nào cũng săn em này!",
    "Đừng mua vội khi chưa xem test thực tế ngay tại đây nha!",
    "Nhỏ gọn mà giải quyết gọn gàng nỗi phiền mỗi ngày luôn nè!",
    "Ai dùng rồi cũng quay lại mua thêm combo cho cả nhà luôn đó!",
    "Test trực tiếp cho cả nhà thấy rõ độ tiện lợi chỉ sau 5 giây!",
    "Bỏ ngay cách cũ tốn công đi, đổi sang em này nhàn hơn hẳn!",
    "Giá siêu mềm mà dùng cực kỳ đã tay, xem cận cảnh là mê liền!",
    "Bí quyết gọn gàng tiết kiệm thời gian mà chị em đang rỉ tai nhau!",
    "Đúng kiểu món đồ nhỏ nhưng dùng ngày nào cũng thấy đáng tiền!",
    "Chốt thử một lần là ghiền luôn, combo hôm nay còn hời hơn nữa!",
    "Nhìn kết quả thực tế là biết vì sao đơn về liên tục mỗi ngày!",
    "Dành cho ai thích đồ tiện gọn, bền đẹp mà giá cực kỳ dễ chịu!",
]

COLD_START_DEFAULT_FRAMEWORKS: list[dict[str, Any]] = [
    {
        "id": "cs01_pain_contrast_15s",
        "category_group": "native",
        "archetype": "冷启动1 · 痛点反差开场 + 核心演示 + 价格锚点 (15s)",
        "beat_slots": ["01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot"],
        "target_duration_s": 15,
    },
    {
        "id": "cs02_reverse_result_first_14s",
        "category_group": "cross",
        "archetype": "冷启动2 · 0-2秒结果前置暴击 + 原理拆解 (14s)",
        "beat_slots": ["03_proof_result", "04_product_closeup", "02_action_demo", "05_ending_packshot"],
        "target_duration_s": 14,
    },
    {
        "id": "cs03_asmr_macro_demo_13s",
        "category_group": "cross",
        "archetype": "冷启动3 · 超近景微距解压实测流 (13s)",
        "beat_slots": ["02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot"],
        "target_duration_s": 13,
    },
    {
        "id": "cs04_value_combo_math_16s",
        "category_group": "native",
        "archetype": "冷启动4 · 高性价比组合算账 + 囤货流 (16s)",
        "beat_slots": ["04_product_closeup", "02_action_demo", "03_proof_result", "05_ending_packshot"],
        "target_duration_s": 16,
    },
    {
        "id": "cs05_3reasons_ugc_18s",
        "category_group": "cloned",
        "archetype": "冷启动5 · 3个必买理由素人真人口播流 (18s)",
        "beat_slots": ["01_hook_pain", "02_action_demo", "04_product_closeup", "03_proof_result", "05_ending_packshot"],
        "target_duration_s": 18,
    },
    {
        "id": "cs06_flash_10s_impulse_10s",
        "category_group": "cloned",
        "archetype": "冷启动6 · 10秒极速冲动下单短爆流 (10s)",
        "beat_slots": ["02_action_demo", "04_product_closeup", "05_ending_packshot"],
        "target_duration_s": 10,
    },
]


def _get_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:
        raise RuntimeError("ffmpeg executable not found (neither on PATH nor via imageio_ffmpeg)") from exc


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


# =============================================================================
# 1. HOLIDAY TEMPLATES
# =============================================================================
def _coerce_date(value: dt.date | dt.datetime | str | None) -> dt.date:
    if value is None:
        return dt.date.today()
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    s = str(value).strip()[:10]
    return dt.date.fromisoformat(s)


def get_active_holiday_template(
    today: dt.date | dt.datetime | str | None = None,
    config_path: str | Path | None = None,
) -> dict[str, Any] | None:
    """Return the highest-priority holiday template active on `today`, or None."""
    target_date = _coerce_date(today)
    cfg_path = Path(config_path) if config_path is not None else HOLIDAY_TEMPLATES_PATH
    data = _load_json(cfg_path, {})
    templates = data.get("templates") if isinstance(data, dict) else []
    if not isinstance(templates, list):
        return None

    matched: list[dict[str, Any]] = []
    for tpl in templates:
        if not isinstance(tpl, dict):
            continue
        win = tpl.get("active_window") or {}
        start_s = win.get("start_date") or tpl.get("start_date")
        end_s = win.get("end_date") or tpl.get("end_date")
        if not start_s or not end_s:
            continue
        try:
            start_d = dt.date.fromisoformat(str(start_s)[:10])
            end_d = dt.date.fromisoformat(str(end_s)[:10])
        except ValueError:
            continue
        if start_d <= target_date <= end_d:
            matched.append(tpl)

    if not matched:
        return None
    matched.sort(key=lambda x: int(x.get("priority", 0)), reverse=True)
    return matched[0]


# =============================================================================
# 2. PERCEPTUAL VIDEO FINGERPRINT DEDUP GATE (3-FRAME 64-BIT dHash)
# =============================================================================
def compute_image_dhash(img: Image.Image, hash_size: int = 8) -> int:
    """Compute a 64-bit horizontal difference hash (dHash) for a PIL Image."""
    gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    if hasattr(gray, "get_flattened_data"):
        pixels = list(gray.get_flattened_data())
    else:
        pixels = list(gray.getdata())
    bits = 0
    row_w = hash_size + 1
    for y in range(hash_size):
        row_offset = y * row_w
        for x in range(hash_size):
            bits = (bits << 1) | (1 if pixels[row_offset + x] > pixels[row_offset + x + 1] else 0)
    return bits


def dhash_to_hex(h: int, hash_size: int = 8) -> str:
    hex_len = (hash_size * hash_size) // 4
    return f"{int(h) & ((1 << (hash_size * hash_size)) - 1):0{hex_len}x}"


def hex_to_dhash(h: str | int) -> int:
    if isinstance(h, int):
        return h
    return int(str(h).strip(), 16)


def hamming_distance(h1: str | int, h2: str | int) -> int:
    return (hex_to_dhash(h1) ^ hex_to_dhash(h2)).bit_count()


def hamming_similarity(h1: str | int, h2: str | int, hash_bits: int = 64) -> float:
    dist = hamming_distance(h1, h2)
    return max(0.0, 1.0 - (dist / float(hash_bits)))


def compute_pairwise_similarity(hashes_a: list[str | int], hashes_b: list[str | int]) -> dict[str, Any]:
    """Compute aligned per-frame, average, and max Hamming similarity between two 3-frame fingerprints."""
    if not hashes_a or not hashes_b:
        return {"avg_sim": 0.0, "max_sim": 0.0, "frame_sims": []}
    n = min(len(hashes_a), len(hashes_b))
    frame_sims = [round(hamming_similarity(hashes_a[i], hashes_b[i]), 4) for i in range(n)]
    avg_sim = round(sum(frame_sims) / len(frame_sims), 4)
    max_sim = round(max(frame_sims), 4)
    return {"avg_sim": avg_sim, "max_sim": max_sim, "frame_sims": frame_sims}


def probe_video_duration(mp4_path: str | Path, ffmpeg: str | None = None) -> float:
    ff = ffmpeg or _get_ffmpeg()
    res = subprocess.run(
        [ff, "-i", str(mp4_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr or "")
    if not m:
        return 15.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def extract_video_frame_dhashes(
    mp4_path: str | Path,
    fractions: tuple[float, ...] = FRAME_FRACTIONS,
    ffmpeg: str | None = None,
) -> dict[str, Any]:
    """Extract evenly-spaced frames (10%, 50%, 85% duration) via ffmpeg/Pillow and compute 64-bit dHash per frame."""
    mp4 = Path(mp4_path)
    if not mp4.exists():
        raise FileNotFoundError(f"Video file not found: {mp4}")

    ff = ffmpeg or _get_ffmpeg()
    dur = max(0.3, probe_video_duration(mp4, ffmpeg=ff))
    hashes: list[str] = []
    timestamps: list[float] = []

    with tempfile.TemporaryDirectory(prefix="dhash_") as td:
        td_path = Path(td)
        for idx, frac in enumerate(fractions):
            ts = round(max(0.0, min(max(0.0, dur - 0.05), dur * float(frac))), 3)
            out_jpg = td_path / f"frame_{idx}.jpg"
            subprocess.run(
                [
                    ff,
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-ss",
                    f"{ts:.3f}",
                    "-i",
                    str(mp4),
                    "-frames:v",
                    "1",
                    "-q:v",
                    "4",
                    str(out_jpg),
                ],
                capture_output=True,
                check=False,
            )
            if not out_jpg.exists() or out_jpg.stat().st_size == 0:
                # Fallback for very short clips where seeking near end hits EOF
                subprocess.run(
                    [
                        ff,
                        "-y",
                        "-hide_banner",
                        "-loglevel",
                        "error",
                        "-i",
                        str(mp4),
                        "-frames:v",
                        "1",
                        "-q:v",
                        "4",
                        str(out_jpg),
                    ],
                    capture_output=True,
                    check=False,
                )
            if not out_jpg.exists() or out_jpg.stat().st_size == 0:
                raise RuntimeError(f"Failed to extract frame {idx} ({ts}s) from {mp4}")
            with Image.open(out_jpg) as img:
                h_int = compute_image_dhash(img)
            hashes.append(dhash_to_hex(h_int))
            timestamps.append(ts)

    st = mp4.stat()
    return {
        "file": mp4.name,
        "hashes": hashes,
        "timestamps": timestamps,
        "duration": round(dur, 2),
        "size": st.st_size,
        "mtime": round(st.st_mtime, 2),
        "hashed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def load_dedup_hashes(sku_dir: str | Path) -> dict[str, Any]:
    p = Path(sku_dir) / "dedup_hashes.json"
    data = _load_json(p, {})
    if not isinstance(data, dict) or not isinstance(data.get("videos"), dict):
        return {
            "updated_at": "",
            "frame_fractions": list(FRAME_FRACTIONS),
            "hash_bits": 64,
            "videos": {},
        }
    return data


def save_dedup_hashes(sku_dir: str | Path, store: dict[str, Any]) -> Path:
    store["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    store.setdefault("frame_fractions", list(FRAME_FRACTIONS))
    store.setdefault("hash_bits", 64)
    p = Path(sku_dir) / "dedup_hashes.json"
    _save_json(p, store)
    return p


def check_duplicate(
    mp4_path: str | Path,
    sku_dir: str | Path,
    threshold: float = DEFAULT_DEDUP_THRESHOLD,
    register: bool = True,
    hashes_override: list[str] | None = None,
) -> tuple[bool, float, str]:
    """
    Perceptual dedup gate for a rendered MP4 against `products/<sku>/dedup_hashes.json`.
    Returns `(is_dup: bool, max_sim: float, matched_file: str)`.
    """
    mp4 = Path(mp4_path)
    sdir = Path(sku_dir)
    store = load_dedup_hashes(sdir)
    videos: dict[str, dict[str, Any]] = store["videos"]

    if hashes_override is not None:
        cur_hashes = [dhash_to_hex(hex_to_dhash(h)) for h in hashes_override]
        record = {
            "file": mp4.name,
            "hashes": cur_hashes,
            "timestamps": [],
            "duration": 0.0,
            "size": mp4.stat().st_size if mp4.exists() else 0,
            "mtime": round(mp4.stat().st_mtime, 2) if mp4.exists() else 0.0,
            "hashed_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
    else:
        cached = videos.get(mp4.name)
        st = mp4.stat()
        if (
            cached
            and cached.get("size") == st.st_size
            and abs(float(cached.get("mtime", -1)) - round(st.st_mtime, 2)) < 0.05
            and len(cached.get("hashes") or []) == len(FRAME_FRACTIONS)
        ):
            record = cached
        else:
            record = extract_video_frame_dhashes(mp4)
        cur_hashes = record["hashes"]

    best_sim = 0.0
    matched_file = ""
    for other_name, other_rec in videos.items():
        if other_name == mp4.name:
            continue
        other_hashes = other_rec.get("hashes") or []
        if not other_hashes:
            continue
        sim_info = compute_pairwise_similarity(cur_hashes, other_hashes)
        pair_sim = float(sim_info["avg_sim"])
        if pair_sim > best_sim:
            best_sim = pair_sim
            matched_file = other_name

    is_dup = best_sim >= float(threshold)
    if register and not is_dup:
        videos[mp4.name] = record
        save_dedup_hashes(sdir, store)

    return is_dup, round(best_sim, 4), matched_file


def scan_sku_dedup_hashes(
    sku_dir: str | Path,
    threshold: float = DEFAULT_DEDUP_THRESHOLD,
    max_workers: int = 6,
) -> dict[str, Any]:
    """Index all rendered MP4s in `sku_dir/output/`, persist `dedup_hashes.json`, and summarize near-duplicate pairs."""
    sdir = Path(sku_dir)
    out_dir = sdir / "output"
    mp4s = sorted(out_dir.glob("*.mp4")) if out_dir.exists() else []
    store = load_dedup_hashes(sdir)
    videos: dict[str, dict[str, Any]] = store["videos"]

    # Prune deleted files from cache so pairwise stats reflect live output files
    live_names = {p.name for p in mp4s}
    for stale in [k for k in list(videos.keys()) if k not in live_names]:
        videos.pop(stale, None)

    to_hash: list[Path] = []
    for p in mp4s:
        st = p.stat()
        rec = videos.get(p.name)
        if (
            not rec
            or rec.get("size") != st.st_size
            or abs(float(rec.get("mtime", -1)) - round(st.st_mtime, 2)) >= 0.05
            or len(rec.get("hashes") or []) != len(FRAME_FRACTIONS)
        ):
            to_hash.append(p)

    failed = 0
    if to_hash:
        ff = _get_ffmpeg()
        with ThreadPoolExecutor(max_workers=max(1, min(max_workers, len(to_hash)))) as pool:
            futs = {pool.submit(extract_video_frame_dhashes, p, FRAME_FRACTIONS, ff): p for p in to_hash}
            for fut in as_completed(futs):
                p = futs[fut]
                try:
                    videos[p.name] = fut.result()
                except Exception:
                    failed += 1

    save_dedup_hashes(sdir, store)

    # Pairwise duplicate check across indexed videos
    items = [(name, [hex_to_dhash(h) for h in rec.get("hashes", [])]) for name, rec in sorted(videos.items()) if rec.get("hashes")]
    dup_pairs: list[dict[str, Any]] = []
    max_pair_sim = 0.0
    sim_sum = 0.0
    pair_cnt = 0

    for i in range(len(items)):
        name_a, h_a = items[i]
        for j in range(i + 1, len(items)):
            name_b, h_b = items[j]
            sim_info = compute_pairwise_similarity(h_a, h_b)
            avg_s = sim_info["avg_sim"]
            pair_cnt += 1
            sim_sum += avg_s
            if avg_s > max_pair_sim:
                max_pair_sim = avg_s
            if avg_s >= float(threshold):
                dup_pairs.append(
                    {
                        "file_a": name_a,
                        "file_b": name_b,
                        "avg_sim": avg_s,
                        "max_frame_sim": sim_info["max_sim"],
                        "frame_sims": sim_info["frame_sims"],
                    }
                )

    dup_pairs.sort(key=lambda x: x["avg_sim"], reverse=True)
    return {
        "sku": sdir.name,
        "output_mp4_count": len(mp4s),
        "indexed_count": len(items),
        "newly_hashed": len(to_hash) - failed,
        "hash_failures": failed,
        "threshold": float(threshold),
        "duplicate_pair_count": len(dup_pairs),
        "max_pairwise_sim": round(max_pair_sim, 4),
        "avg_pairwise_sim": round(sim_sum / pair_cnt, 4) if pair_cnt else 0.0,
        "top_duplicate_pairs": dup_pairs[:10],
        "dedup_hashes_path": str(sdir / "dedup_hashes.json"),
    }


# =============================================================================
# 3. VIRAL FISSION PLANNER (10-VARIANT MANIFEST, 50% AI / 50% REAL HOOK SPLIT)
# =============================================================================
def _collect_ai_hooks(sku_dir: Path) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for base in (sku_dir / "shot_bank", sku_dir / "ai_hooks"):
        if not base.exists():
            continue
        for p in sorted(base.rglob("*.mp4")):
            if "_rejected" in p.parts:
                continue
            if base.name == "shot_bank" and not p.name.startswith("ai_hook"):
                continue
            if p.name not in seen:
                seen.add(p.name)
                found.append(p.name)
    return found


def _collect_real_hooks(sku_dir: Path) -> list[str]:
    blacklist_data = _load_json(sku_dir / "hook_blacklist.json", {})
    blacklist = set(blacklist_data.get("blacklisted_hooks") or [])
    found: list[str] = []
    seen: set[str] = set()
    for slot in ("01_hook_pain", "02_action_demo", "04_product_closeup"):
        sd = sku_dir / "shot_bank" / slot
        if not sd.exists():
            continue
        for p in sorted(sd.glob("*.mp4")):
            if p.name.startswith("ai_hook") or p.name in blacklist or p.name in seen:
                continue
            seen.add(p.name)
            found.append(p.name)
    return found


def _collect_vi_subtitle_hooks(
    sku_dir: Path,
    holiday_tpl: dict[str, Any] | None = None,
) -> list[str]:
    profile = _load_json(sku_dir / "product_profile.json", {})
    forbidden = [str(w).lower() for w in (profile.get("forbidden_words") or []) if w]
    script_bank = _load_json(sku_dir / "script_bank_vi.json", {})

    raw_hooks: list[str] = []
    if holiday_tpl:
        raw_hooks.extend(holiday_tpl.get("promo_hooks_vi") or [])
    if isinstance(script_bank, dict):
        for key in ("hook", "hook_pain", "01_hook_pain", "oldpain", "brow", "fuzz"):
            vals = script_bank.get(key)
            if isinstance(vals, list):
                raw_hooks.extend(vals)
    beat_pool = profile.get("beat_pool") or {}
    if isinstance(beat_pool, dict):
        raw_hooks.extend(beat_pool.get("01_hook_pain") or [])
    for tpl in profile.get("shot_templates") or []:
        beats = tpl.get("beats") or []
        if beats and beats[0].get("text"):
            raw_hooks.append(beats[0]["text"])
    raw_hooks.extend(FALLBACK_VI_SUBTITLE_HOOKS)

    clean: list[str] = []
    seen: set[str] = set()
    for line in raw_hooks:
        s = str(line).strip()
        if not s or s in seen:
            continue
        low = s.lower()
        if any(bad in low for bad in forbidden):
            continue
        seen.add(s)
        clean.append(s)
    return clean


def plan_viral_fission(
    winner_meta: dict[str, Any],
    sku_dir: str | Path,
    num_variants: int = 10,
    min_orders: int = 3,
    today: dt.date | dt.datetime | str | None = None,
    force: bool = False,
    save: bool = True,
) -> dict[str, Any]:
    """
    Given winning video metadata (orders >= 3), generate a 10-variant fission manifest
    (`products/<sku>/fission_queue.json`) varying opener hook (50% AI / 50% Real),
    BGM track, and Vietnamese subtitle hook while locking the winning core body structure.
    """
    sdir = Path(sku_dir)
    sku = str(winner_meta.get("sku") or sdir.name)
    source_video = str(
        winner_meta.get("video")
        or winner_meta.get("file")
        or winner_meta.get("video_name")
        or ""
    ).strip()
    orders = int(winner_meta.get("orders") or 0)
    roas = float(winner_meta.get("roas") or winner_meta.get("roi") or 0.0)

    # Enrich missing framework/clips from local output metadata if available
    ometa = _load_json(sdir / "output" / "_output_meta.json", {})
    meta_entry = ometa.get(source_video) if isinstance(ometa, dict) and source_video else {}
    meta_entry = meta_entry if isinstance(meta_entry, dict) else {}

    framework_id = str(winner_meta.get("framework_id") or meta_entry.get("framework_id") or "unknown")
    clips = list(winner_meta.get("clips") or meta_entry.get("clips") or [])
    orig_opener = str(winner_meta.get("hook_clip") or (clips[0] if clips else ""))
    locked_body_clips = list(winner_meta.get("locked_body_clips") or (clips[1:] if len(clips) > 1 else clips))

    holiday_tpl = get_active_holiday_template(today=today)

    if not force and orders < int(min_orders):
        return {
            "sku": sku,
            "source_video": source_video,
            "eligible": False,
            "reason": f"orders={orders} < min_orders={min_orders}",
            "orders": orders,
            "roas": roas,
            "variants": [],
        }

    ai_pool = _collect_ai_hooks(sdir) or [f"ai_hook_slot_{i:02d}.mp4" for i in range(1, 6)]
    real_pool = [c for c in _collect_real_hooks(sdir) if c != orig_opener] or [
        f"real_hook_slot_{i:02d}.mp4" for i in range(1, 6)
    ]
    subtitle_hooks = _collect_vi_subtitle_hooks(sdir, holiday_tpl=holiday_tpl)

    ai_target = num_variants // 2
    real_target = num_variants - ai_target
    # Interleave exact 50/50 split: ai_hook, real_hook, ai_hook, real_hook, ...
    opener_schedule: list[str] = []
    ai_rem, real_rem = ai_target, real_target
    while ai_rem > 0 or real_rem > 0:
        if ai_rem > 0:
            opener_schedule.append("ai_hook")
            ai_rem -= 1
        if real_rem > 0:
            opener_schedule.append("real_hook")
            real_rem -= 1

    locked_structure = {
        "framework_id": framework_id,
        "source_video": source_video,
        "core_body_clips": locked_body_clips,
        "keep_body_order": True,
        "vary_dimensions": ["opener_hook", "bgm_track", "subtitle_hook_vi"],
    }

    variants: list[dict[str, Any]] = []
    ai_idx = 0
    real_idx = 0
    for idx, opener_type in enumerate(opener_schedule, start=1):
        if opener_type == "ai_hook":
            opener_clip = ai_pool[ai_idx % len(ai_pool)]
            ai_idx += 1
        else:
            opener_clip = real_pool[real_idx % len(real_pool)]
            real_idx += 1

        bgm = BGM_TRACK_CATALOG[(idx - 1) % len(BGM_TRACK_CATALOG)]
        sub_hook = subtitle_hooks[(idx - 1) % len(subtitle_hooks)]
        caption_theme = CAPTION_THEMES[(idx - 1) % len(CAPTION_THEMES)]
        voice_spec = VOICE_PRESETS[(idx - 1) % len(VOICE_PRESETS)]
        voice_name, voice_rate = voice_spec.split("|", 1)

        var_entry: dict[str, Any] = {
            "variant_id": f"fission_{idx:02d}_{opener_type}",
            "variant_index": idx,
            "status": "queued",
            "opener_type": opener_type,
            "opener_clip": opener_clip,
            "bgm_track": bgm["id"],
            "bgm_config": bgm,
            "subtitle_hook_vi": sub_hook,
            "caption_theme": caption_theme,
            "voice": voice_name,
            "voice_rate": voice_rate,
            "locked_framework_id": framework_id,
            "locked_body_clips": list(locked_body_clips),
        }
        if holiday_tpl:
            var_entry["holiday_template_id"] = holiday_tpl["id"]
            var_entry["holiday_badge_text"] = holiday_tpl.get("badge_text", "")
            var_entry["holiday_color_accents"] = holiday_tpl.get("color_accents", {})
        variants.append(var_entry)

    plan = {
        "sku": sku,
        "source_video": source_video,
        "eligible": True,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "orders": orders,
        "roas": roas,
        "ab_split": {
            "ai_hook": ai_target,
            "real_hook": real_target,
            "ai_pct": round(ai_target * 100.0 / max(1, num_variants), 1),
            "real_pct": round(real_target * 100.0 / max(1, num_variants), 1),
        },
        "active_holiday_template": holiday_tpl["id"] if holiday_tpl else None,
        "locked_structure": locked_structure,
        "variant_count": len(variants),
        "variants": variants,
    }

    if save:
        q_path = sdir / "fission_queue.json"
        existing = _load_json(q_path, {})
        plans_list = existing.get("plans") if isinstance(existing, dict) and isinstance(existing.get("plans"), list) else []
        # Upsert by source_video so repeated calls don't create duplicate queues
        plans_list = [p for p in plans_list if p.get("source_video") != source_video]
        plans_list.append(plan)
        queue_doc = {
            "sku": sku,
            "updated_at": plan["created_at"],
            "total_plans": len(plans_list),
            "total_variants": sum(len(p.get("variants") or []) for p in plans_list),
            "plans": plans_list,
        }
        _save_json(q_path, queue_doc)
        plan["queue_path"] = str(q_path)

    return plan


# =============================================================================
# 4. SOURCE DEFICIT AUTO-REFILL + DEDUPLICATED GROKBOT HUB DISPATCH
# =============================================================================
def _count_video_files(directory: Path) -> int:
    if not directory.exists():
        return 0
    cnt = 0
    for p in directory.rglob("*"):
        if not p.is_file():
            continue
        if any(part.startswith("_") or part in ("untagged",) for part in p.relative_to(directory).parts[:-1]):
            continue
        if p.suffix.lower() in VIDEO_EXTENSIONS:
            cnt += 1
    return cnt


def _read_unique_urls(*paths: Path) -> tuple[set[str], dict[str, int]]:
    all_urls: set[str] = set()
    per_file: dict[str, int] = {}
    for p in paths:
        urls: set[str] = set()
        if p.exists():
            try:
                for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                    s = ln.strip()
                    if s and not s.startswith("#"):
                        urls.add(s)
            except Exception:
                pass
        per_file[p.name if p.parent.name != "raw_videos" else f"raw_videos/{p.name}"] = len(urls)
        all_urls.update(urls)
    return all_urls, per_file


def _inspect_sku_sources(sku_dir: Path, min_raw_sources: int = DEFAULT_MIN_RAW_SOURCES) -> dict[str, Any]:
    raw_sources_cnt = _count_video_files(sku_dir / "raw_sources")
    raw_videos_cnt = _count_video_files(sku_dir / "raw_videos")
    local_raw_files = raw_sources_cnt + raw_videos_cnt

    all_urls, _ = _read_unique_urls(
        sku_dir / "urls.txt",
        sku_dir / "raw_videos" / "urls.txt",
        sku_dir / "raw_sources" / "urls.txt",
    )
    root_urls_set, _ = _read_unique_urls(sku_dir / "urls.txt")

    sb_dir = sku_dir / "shot_bank"
    slot_counts: dict[str, int] = {}
    shot_bank_clips = 0
    if sb_dir.exists():
        for sub in sorted(sb_dir.iterdir()):
            if not sub.is_dir():
                continue
            if sub.name.startswith("_") or sub.name == "untagged":
                continue
            c = len(list(sub.glob("*.mp4")))
            slot_counts[sub.name] = c
            shot_bank_clips += c

    ai_hooks_cnt = len(_collect_ai_hooks(sku_dir))
    effective_raw_sources = max(local_raw_files, len(all_urls))
    is_deficit = effective_raw_sources < int(min_raw_sources)

    advisories: list[str] = []
    if is_deficit:
        advisories.append(f"raw_sources_deficit({effective_raw_sources}<{min_raw_sources})")
    if local_raw_files < int(min_raw_sources) and len(all_urls) >= int(min_raw_sources):
        advisories.append(
            f"local_raw_files_low({local_raw_files}<{min_raw_sources}, urls_available={len(all_urls)})"
        )
    hook_pain_cnt = slot_counts.get("01_hook_pain", 0)
    if hook_pain_cnt < 6:
        advisories.append(f"hook_pain_slot_low({hook_pain_cnt}<6)")
    if shot_bank_clips < int(min_raw_sources):
        advisories.append(f"shot_bank_clips_low({shot_bank_clips}<{min_raw_sources})")

    return {
        "sku": sku_dir.name,
        "raw_sources_files": raw_sources_cnt,
        "raw_videos_files": raw_videos_cnt,
        "local_raw_files": local_raw_files,
        "urls_root_count": len(root_urls_set),
        "urls_total_unique": len(all_urls),
        "raw_source_count": effective_raw_sources,
        "shot_bank_clips": shot_bank_clips,
        "shot_bank_by_slot": slot_counts,
        "ai_hooks_count": ai_hooks_cnt,
        "min_threshold": int(min_raw_sources),
        "deficit": is_deficit,
        "status": "deficit" if is_deficit else ("advisory" if advisories else "healthy"),
        "advisories": advisories,
    }


def _hub_has_open_refill_task(sku: str, hub_cli: Path = HUB_CLI_PATH) -> tuple[bool, int | None]:
    if not hub_cli.exists():
        return False, None
    try:
        res = subprocess.run(
            [sys.executable, str(hub_cli), "tasks", "--owner", "grokbot"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            check=False,
        )
        if res.returncode != 0 or not res.stdout.strip():
            return False, None
        tasks = json.loads(res.stdout)
        if not isinstance(tasks, list):
            return False, None
        marker = f"[SourceRefill:{sku}]"
        for t in tasks:
            if not isinstance(t, dict):
                continue
            st = str(t.get("status") or "").lower()
            title = str(t.get("title") or "")
            if st not in ("done", "completed", "cancelled", "closed") and marker in title:
                return True, t.get("id")
    except Exception:
        return False, None
    return False, None


def _dispatch_grokbot_refill_task(
    sku_report: dict[str, Any],
    dispatched_cache: dict[str, Any],
    hub_cli: Path = HUB_CLI_PATH,
    cooldown_hours: float = 24.0,
) -> dict[str, Any]:
    sku = sku_report["sku"]
    now_ts = time.time()
    prev = dispatched_cache.get(sku)
    if isinstance(prev, dict):
        last_ts = float(prev.get("dispatched_ts") or 0.0)
        if (now_ts - last_ts) < cooldown_hours * 3600.0:
            return {
                "sku": sku,
                "action": "skipped_dedup_state",
                "existing_task_id": prev.get("task_id"),
            }

    exists, existing_id = _hub_has_open_refill_task(sku, hub_cli=hub_cli)
    if exists:
        dispatched_cache[sku] = {
            "task_id": existing_id,
            "dispatched_ts": now_ts,
            "dispatched_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "source": "existing_hub_task",
        }
        return {
            "sku": sku,
            "action": "skipped_dedup_hub",
            "existing_task_id": existing_id,
        }

    if not hub_cli.exists():
        return {"sku": sku, "action": "skipped_no_hub_cli"}

    need = max(1, int(sku_report["min_threshold"]) - int(sku_report["raw_source_count"]))
    title = f"[SourceRefill:{sku}] 补充原始视频素材 (当前{sku_report['raw_source_count']}/{sku_report['min_threshold']})"
    spec = (
        f"SKU `{sku}` 原始素材库存不足：当前 raw_source_count={sku_report['raw_source_count']} "
        f"(local_raw_files={sku_report['local_raw_files']}, urls={sku_report['urls_total_unique']}, "
        f"shot_bank_clips={sku_report['shot_bank_clips']})，低于阈值 {sku_report['min_threshold']}。\n"
        f"请搜集至少 {need + 10} 条无外文硬字/无水印的高清竖屏带货原素材链接写入 `products/{sku}/urls.txt`。"
    )
    res = subprocess.run(
        [
            sys.executable,
            str(hub_cli),
            "task-new",
            "--title",
            title,
            "--owner",
            "grokbot",
            "--creator",
            "antigravity",
            "--priority",
            "high",
            "--spec",
            spec,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
        check=False,
    )
    task_id = None
    if res.returncode == 0 and res.stdout.strip():
        try:
            payload = json.loads(res.stdout)
            task_id = payload.get("id") if isinstance(payload, dict) else None
        except Exception:
            pass

    dispatched_cache[sku] = {
        "task_id": task_id,
        "title": title,
        "dispatched_ts": now_ts,
        "dispatched_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "returncode": res.returncode,
    }
    return {
        "sku": sku,
        "action": "dispatched" if res.returncode == 0 else "dispatch_failed",
        "task_id": task_id,
        "returncode": res.returncode,
    }


def check_source_deficits(
    skus: list[str] | None = None,
    products_root: str | Path | None = None,
    state_path: str | Path | None = None,
    min_raw_sources: int = DEFAULT_MIN_RAW_SOURCES,
    dispatch_hub: bool = False,
    hub_cli: str | Path | None = None,
    today: dt.date | dt.datetime | str | None = None,
) -> dict[str, Any]:
    """
    Scan active SKUs for raw source count (`raw_sources` / `raw_videos` / `urls.txt` / `shot_bank`).
    Emits deficit alert records (<30 raw sources) to `config/video_strategy_state.json`
    and optionally dispatches deduplicated GrokBot refill tasks via `hub_cli.py`.
    """
    p_root = Path(products_root) if products_root is not None else PRODUCTS_ROOT
    s_path = Path(state_path) if state_path is not None else VIDEO_STRATEGY_STATE_PATH
    h_cli = Path(hub_cli) if hub_cli is not None else HUB_CLI_PATH
    target_skus = list(skus) if skus is not None else list(ACTIVE_SKUS)

    prev_state = _load_json(s_path, {})
    if not isinstance(prev_state, dict):
        prev_state = {}
    dispatched_cache: dict[str, Any] = dict(prev_state.get("dispatched_refill_tasks") or {})

    sku_reports: dict[str, dict[str, Any]] = {}
    deficit_alerts: list[dict[str, Any]] = []
    dispatch_results: list[dict[str, Any]] = []

    for sku in target_skus:
        rep = _inspect_sku_sources(p_root / sku, min_raw_sources=min_raw_sources)
        sku_reports[sku] = rep
        if rep["deficit"]:
            alert = {
                "sku": sku,
                "severity": "high",
                "raw_source_count": rep["raw_source_count"],
                "local_raw_files": rep["local_raw_files"],
                "urls_total_unique": rep["urls_total_unique"],
                "shot_bank_clips": rep["shot_bank_clips"],
                "threshold": int(min_raw_sources),
                "deficit_amount": int(min_raw_sources) - rep["raw_source_count"],
                "recommended_owner": "grokbot",
                "detected_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "message": (
                    f"SKU {sku} has only {rep['raw_source_count']} raw sources "
                    f"(< {min_raw_sources}); refill required."
                ),
            }
            if dispatch_hub:
                d_res = _dispatch_grokbot_refill_task(rep, dispatched_cache, hub_cli=h_cli)
                alert["hub_dispatch"] = d_res
                dispatch_results.append(d_res)
            deficit_alerts.append(alert)

    active_holiday = get_active_holiday_template(today=today)
    new_state = {
        **prev_state,
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "min_raw_sources_threshold": int(min_raw_sources),
        "active_holiday_template": {
            "id": active_holiday["id"],
            "name": active_holiday.get("name"),
            "badge_text": active_holiday.get("badge_text"),
            "active_window": active_holiday.get("active_window"),
        }
        if active_holiday
        else None,
        "sources_by_sku": sku_reports,
        "deficit_alerts": deficit_alerts,
        "deficit_count": len(deficit_alerts),
        "dispatched_refill_tasks": dispatched_cache,
    }
    if dispatch_hub:
        new_state["last_dispatch_results"] = dispatch_results

    _save_json(s_path, new_state)
    return new_state


# =============================================================================
# 5. NEW SKU COLD-START PACK PLANNER (30 VIDEOS = 6 FRAMEWORKS × 5 VARIANTS)
# =============================================================================
def _load_sku_frameworks(sku_dir: Path) -> list[dict[str, Any]]:
    prof_path = sku_dir / "product_profile.json"
    if not prof_path.exists():
        return []
    profile = _load_json(prof_path, {})
    fw_lib_path = Path(__file__).resolve().parent / "frameworks_library.py"
    if fw_lib_path.exists():
        try:
            spec = importlib.util.spec_from_file_location("fw_lib_coldstart", str(fw_lib_path))
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                return mod.load_framework_catalog(sku_dir, profile, shot_bank=None)
        except Exception:
            pass
    out: list[dict[str, Any]] = []
    for tpl in profile.get("shot_templates") or []:
        out.append(
            {
                "id": tpl.get("id", f"tpl_{len(out)+1}"),
                "category_group": "native",
                "archetype": tpl.get("name", tpl.get("id", "")),
                "beats": tpl.get("beats") or [],
            }
        )
    return out


def plan_cold_start(
    sku_slug: str,
    sku_dir: str | Path | None = None,
    frameworks_count: int = 6,
    videos_per_framework: int = 5,
    today: dt.date | dt.datetime | str | None = None,
    save: bool = True,
) -> dict[str, Any]:
    """
    Generate a 30-video cold-start render plan across 6 distinct frameworks (5 per framework)
    for Day-1 testing and Day-2 top-3 pruning.
    """
    sdir = Path(sku_dir) if sku_dir is not None else (PRODUCTS_ROOT / sku_slug)
    existing_fws = _load_sku_frameworks(sdir)
    selected: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for fw in existing_fws:
        fid = str(fw.get("id") or "").strip()
        if fid and fid not in seen_ids:
            beats = fw.get("beats") or []
            selected.append(
                {
                    "id": fid,
                    "category_group": fw.get("category_group", "native"),
                    "archetype": fw.get("archetype", fid),
                    "beat_slots": [b.get("slot") for b in beats if isinstance(b, dict) and b.get("slot")]
                    or ["01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot"],
                }
            )
            seen_ids.add(fid)
        if len(selected) >= frameworks_count:
            break

    for default_fw in COLD_START_DEFAULT_FRAMEWORKS:
        if len(selected) >= frameworks_count:
            break
        fid = default_fw["id"]
        if fid not in seen_ids:
            selected.append(dict(default_fw))
            seen_ids.add(fid)

    holiday_tpl = get_active_holiday_template(today=today)
    subtitle_hooks = _collect_vi_subtitle_hooks(sdir, holiday_tpl=holiday_tpl)

    videos: list[dict[str, Any]] = []
    global_idx = 0
    for fw_idx, fw in enumerate(selected, start=1):
        for var_idx in range(1, videos_per_framework + 1):
            global_idx += 1
            # Balanced 50/50 AI vs Real hook allocation across the 30-video cold-start pack
            opener_type = "ai_hook" if (global_idx % 2 == 1) else "real_hook"
            bgm = BGM_TRACK_CATALOG[(global_idx - 1) % len(BGM_TRACK_CATALOG)]
            caption_theme = CAPTION_THEMES[(global_idx - 1) % len(CAPTION_THEMES)]
            voice_name, voice_rate = VOICE_PRESETS[(global_idx - 1) % len(VOICE_PRESETS)].split("|", 1)
            video_job: dict[str, Any] = {
                "video_index": global_idx,
                "job_id": f"{sku_slug}_cs_fw{fw_idx:02d}_v{var_idx:02d}",
                "framework_id": fw["id"],
                "framework_archetype": fw["archetype"],
                "variant_within_framework": var_idx,
                "opener_type": opener_type,
                "bgm_track": bgm["id"],
                "caption_theme": caption_theme,
                "voice": voice_name,
                "voice_rate": voice_rate,
                "subtitle_hook_vi": subtitle_hooks[(global_idx - 1) % len(subtitle_hooks)],
                "beat_slots": fw["beat_slots"],
                "status": "planned_day1",
            }
            if holiday_tpl:
                video_job["holiday_template_id"] = holiday_tpl["id"]
                video_job["holiday_badge_text"] = holiday_tpl.get("badge_text", "")
            videos.append(video_job)

    ai_cnt = sum(1 for v in videos if v["opener_type"] == "ai_hook")
    real_cnt = len(videos) - ai_cnt

    plan = {
        "sku": sku_slug,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_videos": len(videos),
        "frameworks_count": len(selected),
        "videos_per_framework": int(videos_per_framework),
        "ab_hook_split": {
            "ai_hook": ai_cnt,
            "real_hook": real_cnt,
            "ai_pct": round(ai_cnt * 100.0 / max(1, len(videos)), 1),
            "real_pct": round(real_cnt * 100.0 / max(1, len(videos)), 1),
        },
        "active_holiday_template": holiday_tpl["id"] if holiday_tpl else None,
        "frameworks": selected,
        "schedule": {
            "day1_testing": {
                "action": "render_and_upload_all_30",
                "min_impressions_per_video": 500,
                "dedup_gate_threshold": DEFAULT_DEDUP_THRESHOLD,
                "audit_min_score": 85,
            },
            "day2_pruning": {
                "action": "keep_top_3_prune_bottom_3",
                "keep_top_k_frameworks": 3,
                "boost_top_weight": 3.0,
                "prune_bottom_weight": 0.2,
                "trigger_viral_fission_min_orders": 3,
                "fission_variants_per_winner": 10,
            },
        },
        "videos": videos,
    }

    if save:
        out_path = sdir / "cold_start_plan.json"
        _save_json(out_path, plan)
        plan["plan_path"] = str(out_path)

    return plan


# =============================================================================
# 6. FULL SCAN ORCHESTRATOR (`--scan-all`)
# =============================================================================
def run_scan_all(
    skus: list[str] | None = None,
    products_root: str | Path | None = None,
    state_path: str | Path | None = None,
    threshold: float = DEFAULT_DEDUP_THRESHOLD,
    min_raw_sources: int = DEFAULT_MIN_RAW_SOURCES,
    dispatch_hub: bool = False,
    skip_dedup_hash: bool = False,
    today: dt.date | dt.datetime | str | None = None,
) -> dict[str, Any]:
    p_root = Path(products_root) if products_root is not None else PRODUCTS_ROOT
    s_path = Path(state_path) if state_path is not None else VIDEO_STRATEGY_STATE_PATH
    target_skus = list(skus) if skus is not None else list(ACTIVE_SKUS)

    state = check_source_deficits(
        skus=target_skus,
        products_root=p_root,
        state_path=s_path,
        min_raw_sources=min_raw_sources,
        dispatch_hub=dispatch_hub,
        today=today,
    )

    dedup_by_sku: dict[str, Any] = {}
    if not skip_dedup_hash:
        for sku in target_skus:
            sdir = p_root / sku
            if sdir.exists():
                dedup_by_sku[sku] = scan_sku_dedup_hashes(sdir, threshold=threshold)

    # Check if any winners in framework_weights.json qualify for viral fission (orders >= 3)
    fw_global = _load_json(FRAMEWORK_WEIGHTS_PATH, {})
    fission_candidates: list[dict[str, Any]] = []
    for sku in target_skus:
        sku_fw = ((fw_global.get("skus") or {}).get(sku) or {}) if isinstance(fw_global, dict) else {}
        for w in sku_fw.get("top_winners") or []:
            if int(w.get("orders") or 0) >= 3:
                fission_candidates.append({"sku": sku, **w})

    state["dedup_by_sku"] = dedup_by_sku
    state["fission_candidates"] = fission_candidates
    state["scan_completed_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    _save_json(s_path, state)
    return state


def main() -> None:
    ap = argparse.ArgumentParser(description="Phase 3 Video Dedup Gate, Viral Fission, Source Deficit & Cold-Start Engine")
    ap.add_argument("--scan-all", action="store_true", help="Scan active SKUs for source deficits, dHash dedup index & holiday template")
    ap.add_argument("--check-deficits", action="store_true", help="Only run source deficit check across active SKUs")
    ap.add_argument("--dispatch-hub", action="store_true", help="Dispatch deduplicated GrokBot refill task via tri_agent_hub/hub_cli.py on deficit")
    ap.add_argument("--skip-dedup-hash", action="store_true", help="Skip ffmpeg dHash indexing during --scan-all")
    ap.add_argument("--check-dup", default="", help="Check a single MP4 path against sku dedup_hashes.json")
    ap.add_argument("--sku-dir", default="", help="Target SKU directory (for --check-dup / --fission / --cold-start)")
    ap.add_argument("--threshold", type=float, default=DEFAULT_DEDUP_THRESHOLD, help="Dedup similarity threshold (default 0.85)")
    ap.add_argument("--min-raw-sources", type=int, default=DEFAULT_MIN_RAW_SOURCES, help="Raw source deficit threshold (default 30)")
    ap.add_argument("--fission", action="store_true", help="Generate 10-variant viral fission manifest")
    ap.add_argument("--winner-json", default="", help="JSON file with winner metadata for --fission")
    ap.add_argument("--winner-video", default="", help="Winner video filename for --fission")
    ap.add_argument("--framework-id", default="", help="Winner framework_id for --fission")
    ap.add_argument("--orders", type=int, default=3, help="Winner order count for --fission")
    ap.add_argument("--roas", type=float, default=0.0, help="Winner ROAS for --fission")
    ap.add_argument("--cold-start", default="", help="Generate 30-video (6x5) cold-start plan for a new SKU slug")
    ap.add_argument("--holiday", action="store_true", help="Show active holiday template for --date (default today)")
    ap.add_argument("--date", default="", help="Override date YYYY-MM-DD for holiday template lookup")
    args = ap.parse_args()

    today_arg = args.date or None

    if args.holiday:
        tpl = get_active_holiday_template(today=today_arg)
        print(json.dumps({"date": str(_coerce_date(today_arg)), "active_template": tpl}, ensure_ascii=False, indent=2))
        return

    if args.check_dup:
        if not args.sku_dir:
            ap.error("--check-dup requires --sku-dir")
        is_dup, max_sim, matched = check_duplicate(args.check_dup, args.sku_dir, threshold=args.threshold)
        print(
            json.dumps(
                {"file": str(args.check_dup), "is_dup": is_dup, "max_sim": max_sim, "matched_file": matched, "threshold": args.threshold},
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    if args.fission:
        if not args.sku_dir:
            ap.error("--fission requires --sku-dir")
        if args.winner_json:
            winner_meta = _load_json(Path(args.winner_json), {})
        else:
            winner_meta = {
                "video": args.winner_video,
                "framework_id": args.framework_id,
                "orders": args.orders,
                "roas": args.roas,
            }
        res = plan_viral_fission(winner_meta, args.sku_dir, today=today_arg)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return

    if args.cold_start:
        sdir = Path(args.sku_dir) if args.sku_dir else (PRODUCTS_ROOT / args.cold_start)
        res = plan_cold_start(args.cold_start, sku_dir=sdir, today=today_arg)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return

    if args.check_deficits:
        res = check_source_deficits(
            min_raw_sources=args.min_raw_sources,
            dispatch_hub=args.dispatch_hub,
            today=today_arg,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return

    # Default or --scan-all
    res = run_scan_all(
        threshold=args.threshold,
        min_raw_sources=args.min_raw_sources,
        dispatch_hub=args.dispatch_hub,
        skip_dedup_hash=args.skip_dedup_hash,
        today=today_arg,
    )
    summary = {
        "updated_at": res.get("updated_at"),
        "active_holiday_template": (res.get("active_holiday_template") or {}).get("id"),
        "deficit_count": res.get("deficit_count"),
        "sources_by_sku": {
            sku: {
                "raw_source_count": d["raw_source_count"],
                "local_raw_files": d["local_raw_files"],
                "urls_total_unique": d["urls_total_unique"],
                "shot_bank_clips": d["shot_bank_clips"],
                "status": d["status"],
            }
            for sku, d in (res.get("sources_by_sku") or {}).items()
        },
        "dedup_by_sku": {
            sku: {
                "indexed_count": d["indexed_count"],
                "duplicate_pair_count": d["duplicate_pair_count"],
                "max_pairwise_sim": d["max_pairwise_sim"],
            }
            for sku, d in (res.get("dedup_by_sku") or {}).items()
        },
        "state_path": str(VIDEO_STRATEGY_STATE_PATH),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
