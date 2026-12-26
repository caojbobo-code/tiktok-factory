#!/usr/bin/env python3
"""
V2 Funnel Director AI Auditor (`engine/07b_funnel_director_auditor.py`).

Upgrades the legacy "defect-only inspector" (`07_output_auditor_agent.py`) into a
full-funnel TikTok Shop VN Content Director QA Engine backed by:
  - FastMoss 4-category winning templates + live Kim Cat Tam Dien affiliate winners
  - Pluggable category Rule-Packs (`config/auditor_rules/rulepack_*.json`)
  - Phase 3 self-learned penalty rules (`config/auditor_rules/learned_rules_*.json`)
  - Boss 1-click Hub feedback rules (`config/auditor_rules/boss_feedback_rules.json`)

4-Layer Audit Architecture:
  L0: Zero-tolerance hard vetoes (wrong product, foreign text, forbidden claims, SKU price mismatch,
      duplicate caption, phone borders/PiP, face/action occlusion).
  L1: Zero-cost local engineering gate (0.10s brightness/contrast, 0.10->1.00s motion delta,
      audio RMS, duration bounds, 64-bit opening dHash uniqueness < 0.78).
  L2: 8-Keyframe Funnel Contact Sheet (0.10 / 0.80 / 1.80 / 3.20 / 4.20 / 7.50 / 11.50 / end-1.10s)
      + Bilingual VN/ZH Script & Caption Joint VLM Audit across 6 Funnel Axes (100 pts):
        D1_hook_2s (25)         -> 2s play rate / thumb-stop
        D2_bridge_4s (15)       -> 4s hold & audio-visual sync
        D3_retention_psych (15) -> 6s retention & psychology progression
        D4_ctr_desire (15)      -> CTR itch & price-value anchor
        D5_cvr_close (20)       -> objection killer + final-3s exact price card + FOMO
        D6_vn_native (10)       -> native VN colloquialism & bilingual transparency
  L3: S / A / B / C Tiering + Machine-Executable JSON Surgical Fix Directives (`diagnoses`)
      and persistence into `config/auditor_lab_records.json` for the Hub Bilingual Audit Lab.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ENGINE_DIR = ROOT / "engine"
RULES_DIR = ROOT / "config" / "auditor_rules"
AI_VISION_CFG = ROOT / "config" / "ai_vision.json"
LAB_RECORDS_PATH = ROOT / "config" / "auditor_lab_records.json"
BOSS_RULES_PATH = RULES_DIR / "boss_feedback_rules.json"

sys.path.insert(0, str(ENGINE_DIR))
sys.path.insert(0, str(ROOT / "workflows"))
try:
    import silent_win  # noqa: F401
except Exception:
    pass

FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()

_SLICER_CACHE = None


def _get_slicer():
    global _SLICER_CACHE
    if _SLICER_CACHE is None:
        spec = importlib.util.spec_from_file_location("ai_slicer_v2", ENGINE_DIR / "01d_ai_smart_slicer.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _SLICER_CACHE = mod
    return _SLICER_CACHE


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def resolve_category_rulepack(sku: str) -> tuple[str, dict]:
    """Resolve category name & Rule-Pack JSON for any SKU."""
    for rp_path in sorted(RULES_DIR.glob("rulepack_*.json")):
        rp = _load_json(rp_path, {})
        if sku in (rp.get("mapped_skus") or []):
            return str(rp.get("category") or rp_path.stem.replace("rulepack_", "")), rp
    s = sku.lower()
    if any(k in s for k in ("eraser", "bathroom", "crevice", "toilet")):
        p = RULES_DIR / "rulepack_bathroom_cleaning.json"
        return "bathroom_cleaning", _load_json(p, {})
    if any(k in s for k in ("dishcloth", "brush", "drain", "strainer", "clean", "peeler")):
        p = RULES_DIR / "rulepack_kitchen_cleaning.json"
        return "kitchen_cleaning", _load_json(p, {})
    if any(k in s for k in ("razor", "sponge", "puff", "beauty", "lotion", "comb", "curler", "hair", "nano")):
        p = RULES_DIR / "rulepack_beauty_personal_care.json"
        return "beauty_personal_care", _load_json(p, {})
    if any(k in s for k in ("laptop", "cable", "stand", "3c", "desk")):
        p = RULES_DIR / "rulepack_electronics_desk.json"
        return "electronics_desk", _load_json(p, {})
    p = RULES_DIR / "rulepack_home_freshener_storage.json"
    return "home_freshener_storage", _load_json(p, {})


def load_learned_and_boss_rules(category: str, sku: str) -> dict:
    learned = _load_json(RULES_DIR / f"learned_rules_{category}.json", {"penalty_rules": [], "winner_patterns": []})
    cross = _load_json(RULES_DIR / "learned_rules_cross_category.json", {"penalty_rules": [], "winner_patterns": []})
    boss = _load_json(BOSS_RULES_PATH, {"rules": [], "benchmarks": []})
    active_boss_rules = [
        r for r in (boss.get("rules") or [])
        if r.get("category") in (category, "all", "") or r.get("sku") in (sku, "all", "")
    ]
    return {
        "learned_penalties": ((learned.get("penalty_rules") or [])[-8:] + (cross.get("penalty_rules") or [])[-5:]),
        "learned_winners": ((learned.get("winner_patterns") or [])[-5:] + (cross.get("winner_patterns") or [])[-4:]),
        "boss_rules": active_boss_rules[-10:],
    }


def probe_scene_rhythm(mp4: Path, dur: float) -> dict:
    """Measure real FFmpeg visual scene cuts and average shot duration (anti-choppy-montage gate)."""
    try:
        r = subprocess.run(
            [
                FFMPEG, "-hide_banner", "-i", str(mp4),
                "-vf", "select='gt(scene,0.32)',showinfo",
                "-f", "null", "-",
            ],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=35,
        )
        pts = [float(m) for m in re.findall(r"pts_time:([\d.]+)", r.stderr or "")]
        # Deduplicate cuts closer than 0.6s (motion bursts)
        clean_cuts: list[float] = []
        for t in pts:
            if not clean_cuts or (t - clean_cuts[-1]) >= 0.6:
                clean_cuts.append(t)
        shot_count = len(clean_cuts) + 1
        avg_shot_s = round(dur / max(1, shot_count), 2) if dur > 0 else 0.0
        return {"shot_count": shot_count, "avg_shot_s": avg_shot_s, "cut_times": [round(x, 2) for x in clean_cuts[:20]]}
    except Exception:
        return {"shot_count": 0, "avg_shot_s": 0.0, "cut_times": []}


def probe_duration(mp4: Path) -> float:
    r = subprocess.run([FFMPEG, "-hide_banner", "-i", str(mp4)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr or "")
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def extract_frame_rgb(mp4: Path, ts: float, w: int = 144, h: int = 256) -> np.ndarray | None:
    p = subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-ss", f"{max(0.0, ts):.2f}", "-i", str(mp4),
         "-frames:v", "1", "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"],
        capture_output=True,
    )
    if len(p.stdout) != w * h * 3:
        return None
    return np.frombuffer(p.stdout, dtype=np.uint8).reshape(h, w, 3)


def compute_dhash64(arr_rgb: np.ndarray) -> int:
    im = Image.fromarray(arr_rgb).convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    px = np.asarray(im, dtype=np.int16)
    bits = (px[:, 1:] > px[:, :-1]).flatten()
    v = 0
    for b in bits:
        v = (v << 1) | int(b)
    return v


def dhash_similarity(h1: int, h2: int) -> float:
    return 1.0 - bin(h1 ^ h2).count("1") / 64.0


def _decode_video_frames_single_pass(mp4: Path, dur: float, w: int, h: int, sample_fps: float = 2.0) -> list[np.ndarray]:
    """Decode sampled RGB frames in ONE single FFmpeg pass (replaces 12-15 separate FFmpeg spawns!)."""
    try:
        # Cap decode at 50s so aberrant files never blow RAM
        eff_fps = sample_fps if dur <= 48.0 else max(0.5, 96.0 / max(1.0, dur))
        p = subprocess.run(
            [
                FFMPEG, "-hide_banner", "-loglevel", "error", "-t", f"{min(dur + 0.5, 65.0):.2f}",
                "-i", str(mp4), "-vf", f"fps={eff_fps:.3f},scale={w}:{h}",
                "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1",
            ],
            capture_output=True, timeout=30,
        )
        frame_bytes = w * h * 3
        if not p.stdout or len(p.stdout) < frame_bytes:
            return []
        n = len(p.stdout) // frame_bytes
        arr = np.frombuffer(p.stdout[: n * frame_bytes], dtype=np.uint8).reshape(n, h, w, 3)
        return [arr[i] for i in range(n)]
    except Exception:
        return []


def build_8frame_funnel_sheet(mp4: Path, out_jpg: Path) -> tuple[Image.Image, list[float], float]:
    """Build 4x3 labeled 12-keyframe FULL-TIMELINE funnel storyboard in ONE fast single-pass FFmpeg decode."""
    dur = max(4.0, probe_duration(mp4))
    ts_list = [
        0.10,
        min(1.20, dur * 0.05),
        min(2.60, dur * 0.10),
        min(4.20, dur * 0.16),
        dur * 0.24,
        dur * 0.34,
        dur * 0.45,
        dur * 0.56,
        dur * 0.67,
        dur * 0.78,
        dur * 0.88,
        max(dur - 1.00, dur * 0.94),
    ]
    cw, ch = 260, 400
    grid = Image.new("RGB", (cw * 4, ch * 3), (12, 16, 28))
    draw = ImageDraw.Draw(grid)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 16)
    except Exception:
        font = ImageFont.load_default()
    tags = ["0s", "1s", "2.6s", "4s", "B2", "B2+", "B3", "B4", "B4+", "B5", "B5+", "CTA"]

    eff_fps = 2.0 if dur <= 48.0 else max(0.5, 96.0 / max(1.0, dur))
    frames = _decode_video_frames_single_pass(mp4, dur, cw, ch, sample_fps=eff_fps)
    if len(frames) >= 4:
        for i, ts in enumerate(ts_list):
            fidx = min(len(frames) - 1, max(0, int(round(ts * eff_fps))))
            r, c = divmod(i, 4)
            x0, y0 = c * cw, r * ch
            grid.paste(Image.fromarray(frames[fidx]), (x0, y0))
            draw.rectangle([x0 + 4, y0 + 4, x0 + 170, y0 + 30], fill=(15, 23, 42))
            draw.text((x0 + 8, y0 + 7), f"#{i+1} {ts:.1f}s [{tags[i]}]", font=font, fill=(250, 204, 21))
    else:
        # Fallback to per-frame seek only if single-pass failed
        tmp = out_jpg.parent / f"_sb12_{uuid.uuid4().hex[:8]}"
        tmp.mkdir(parents=True, exist_ok=True)
        try:
            for i, ts in enumerate(ts_list):
                fj = tmp / f"f{i}.jpg"
                subprocess.run(
                    [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{ts:.2f}",
                     "-i", str(mp4), "-frames:v", "1", "-q:v", "2", str(fj)],
                    check=False,
                )
                r, c = divmod(i, 4)
                x0, y0 = c * cw, r * ch
                if fj.exists() and fj.stat().st_size > 1000:
                    im = Image.open(fj).convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS)
                    grid.paste(im, (x0, y0))
                draw.rectangle([x0 + 4, y0 + 4, x0 + 170, y0 + 30], fill=(15, 23, 42))
                draw.text((x0 + 8, y0 + 7), f"#{i+1} {ts:.1f}s [{tags[i]}]", font=font, fill=(250, 204, 21))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    grid.save(out_jpg, quality=88)
    return grid, [round(t, 2) for t in ts_list], round(dur, 2)


def run_l0_text_checks(
    sku: str,
    rulepack: dict,
    caption_vi: str,
    script_vi: str,
    check_dedup: bool = False,
) -> list[dict]:
    """L0 deterministic text & policy veto checks (forbidden words, disabled SKU prices, caption dup)."""
    vetoes: list[dict] = []
    combined = f"{caption_vi}\n{script_vi}".lower()
    for bad in ("100%", "vĩnh viễn", "tuyệt đối", "chống gỉ tuyệt đối"):
        if bad in combined:
            vetoes.append({"code": "FORBIDDEN_CLAIM", "detail": f"检测到违禁绝对词: {bad}"})
    price_info = (rulepack.get("live_sku_prices") or {}).get(sku) or {}
    for dis in (price_info.get("disabled_combos") or []):
        if dis.lower() in combined:
            vetoes.append({"code": "PRICE_MISMATCH", "detail": f"提及已下架/清零低价规格: {dis}"})
    if check_dedup and caption_vi.strip():
        try:
            import caption_dedup_ledger as cdl
            ok, sim, matched = cdl.check_caption_unique(sku, caption_vi, max_jaccard=0.65)
            if not ok:
                vetoes.append({"code": "DUPLICATE_CAPTION", "detail": f"与30天内历史标题重合度 {sim:.2f}: {matched[:40]}"})
        except Exception:
            pass
    return vetoes


def run_l0_clip_sync_checks(script_vi: str, clips: list[str] | None) -> list[dict]:
    """Deterministic L0 audio-visual evidence gate when source clip list is provided."""
    vetoes: list[dict] = []
    if not clips:
        return vetoes
    txt = (script_vi or "").lower()
    joined = " ".join(str(c).lower() for c in clips)
    if any(k in txt for k in ("miếng lưới đỏ", "lưới đỏ")):
        if not any(k in joined for k in ("red_net", "dp13", "redmesh", "080509")):
            vetoes.append({"code": "AUDIO_VISUAL_MISMATCH", "detail": "口播提及红网兜(miếng lưới đỏ)，但镜头清单无红网兜脏痛点镜"})
    has_generic_aff = any(k in joined for k in ("wf24b_", "arc_", "tt_aff_"))
    if any(k in txt for k in ("chảo cháy", "dầu ớt", "chảo chống dính")) and not has_generic_aff:
        if not any(k in joined for k in ("burnt", "nonstick", "chili", "221916", "222522", "dp01", "dp05")):
            vetoes.append({"code": "AUDIO_VISUAL_MISMATCH", "detail": "口播提及焦黑锅/辣油不粘锅，但镜头清单无重油/焦黑实证镜"})
    if len(set(Path(str(c)).name for c in clips)) < len(clips):
        vetoes.append({"code": "DUPLICATE_CLIP_REPEAT", "detail": "单条视频内重复使用同一段源素材"})
    return vetoes


def run_l1_objective_gate(mp4: Path, approved_dhashes: list[int] | None = None, category: str = "", render_mode: str = "") -> dict:
    """L1 deterministic CV + audio + timing engineering gate."""
    rubric = _load_json(RULES_DIR / "universal_funnel_rubric.json", {})
    g = rubric.get("l1_objective_gates") or {}
    dur = probe_duration(mp4)
    f0 = extract_frame_rgb(mp4, 0.10)
    f1 = extract_frame_rgb(mp4, 1.00)
    if f0 is None or f1 is None:
        return {"pass": False, "fails": ["frame_extract_failed"], "dur": dur}

    if render_mode == "half_card_remix":
        # Bottom 35% is an intentional static editorial poster card -> evaluate motion/exposure strictly on top 65% video ROI!
        h_top = max(1, int(f0.shape[0] * 0.65))
        f0_eval = f0[:h_top]
        f1_eval = f1[:h_top]
    else:
        f0_eval = f0
        f1_eval = f1
    mean0 = float(f0_eval.mean())
    std0 = float(f0_eval.std())
    motion01 = float(np.abs(f1_eval.astype(np.float32) - f0_eval.astype(np.float32)).mean())
    dh = compute_dhash64(f0)
    max_sim = max((dhash_similarity(dh, h) for h in (approved_dhashes or [])), default=0.0)

    ar = subprocess.run(
        [FFMPEG, "-hide_banner", "-i", str(mp4), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    vm = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", ar.stderr or "")
    mean_db = float(vm.group(1)) if vm else -99.0

    fails: list[str] = []
    if not (float(g.get("frame0_brightness_min", 42.0)) <= mean0 <= float(g.get("frame0_brightness_max", 216.0))):
        fails.append(f"frame0_brightness={mean0:.1f}")
    if std0 < float(g.get("frame0_contrast_std_min", 38.0)):
        fails.append(f"frame0_low_contrast={std0:.1f}")
    if motion01 < float(g.get("motion_0_1s_min", 6.5)):
        fails.append(f"static_0_1s_motion={motion01:.1f}")
    if mean_db < float(g.get("audio_mean_db_min", -25.0)):
        fails.append(f"audio_quiet={mean_db:.1f}dB")
    if max_sim >= float(g.get("dhash_max_sim", 0.78)):
        fails.append(f"dup_opener_dhash={max_sim:.2f}")
    if dur < float(g.get("duration_min_s", 11.5)) or dur > float(g.get("duration_max_s", 45.0)):
        fails.append(f"duration_out_of_range={dur:.1f}s")
    f_tail = extract_frame_rgb(mp4, max(1.0, dur - 0.9))
    if f_tail is None or float(f_tail.std()) < 15.0:
        fails.append("blank_or_frozen_tail_frame")

    rhythm = probe_scene_rhythm(mp4, dur)
    avg_shot_s = float(rhythm.get("avg_shot_s") or 0.0)
    shot_cnt = int(rhythm.get("shot_count") or 0)
    # 1,092-video cross-category iron law: kitchen/bathroom cleaning demands >=3.5s continuous proof; beauty/3C >=2.6s
    # Store-A #1 half_card_remix intentionally rotates 7-9 crisp top-window clips every ~2.6-3.4s -> allow >=1.8s!
    if render_mode == "half_card_remix":
        min_avg_shot = 1.8
    else:
        default_min_shot = 3.5 if category in ("kitchen_cleaning", "bathroom_cleaning") else float(g.get("min_avg_shot_s", 2.6))
        min_avg_shot = max(default_min_shot, float(g.get("min_avg_shot_s", 2.6)))
    if avg_shot_s > 0.0 and dur >= 16.0 and avg_shot_s < min_avg_shot:
        fails.append(f"choppy_avg_shot={avg_shot_s:.2f}s<{min_avg_shot:.1f}s(cuts={shot_cnt})")

    return {
        "pass": len(fails) == 0,
        "dur": round(dur, 2),
        "mean0": round(mean0, 1),
        "std0": round(std0, 1),
        "motion_0_1s": round(motion01, 1),
        "mean_db": round(mean_db, 1),
        "max_dhash_sim": round(max_sim, 3),
        "dhash": dh,
        "shot_count": shot_cnt,
        "avg_shot_s": avg_shot_s,
        "fails": fails,
    }


SKU_STRICT_VISUAL_IDENTITY_LOCKS: dict[str, str] = {
    "volume_magic_comb_vn": (
        "- STRICT 1:1 APPEARANCE LOCK (#06 透灰双层高颅顶魔力梳): Compare EVERY frame directly against Image 1! "
        "Our ONLY real product is a TRANSLUCENT SMOKY-GREY flat-oval handheld comb with BLACK dual-height ball-tip bristles. "
        "INSTANT L0 `WRONG_PRODUCT` VETO (cap total<=65) if ANY frame shows: "
        "(a) a white/pink/purple plastic hair-volume CLIP/CLAMP clipped onto hair (kẹp phồng chân tóc / 蓬松发夹), "
        "(b) a cream/yellow/white/pink opaque cushion paddle brush (气囊梳), "
        "(c) a round wooden/cylindrical blowout roller brush (圆筒滚梳), "
        "(d) a black hollow spiral/skeleton rib detangling brush (黑色镂空排骨梳), "
        "(e) any electric/hot styling brush, OR any visible competitor handle watermark like `tiktok:meihouse88`!\n"
    ),
    "nano_hair_remover_vn": (
        "- STRICT 1:1 APPEARANCE LOCK (#N8 纳米玻璃脱毛器): Hero product MUST be ONLY a smooth palm-sized oval nano-crystal physical hair remover stone (black/pink/white) matching Image 1. "
        "INSTANT L0 `WRONG_PRODUCT` VETO on depilatory wax/cream, razors/shavers, eyebrow razors, combs, pets, or non-VN currency watermarks (Rs/SHEIN).\n"
    ),
    "pu_lotion_applicator_vn": (
        "- STRICT 1:1 APPEARANCE LOCK (#04 PU身体乳涂抹扑): Hero product MUST be ONLY an oversized flat oval waterproof PU leather body-lotion applicator pad (10x15cm with back strap) matching Image 1. "
        "INSTANT L0 `WRONG_PRODUCT` VETO on tiny makeup sponge eggs, beauty blenders, or makeup brushes.\n"
    ),
    "bathroom_magic_eraser_vn": (
        "- STRICT 1:1 APPEARANCE LOCK (#01B 浴室玻璃水垢魔力擦): Hero product MUST be a rectangular two-sided abrasive foam polishing block cleaning shower glass/faucets matching Image 1. "
        "INSTANT L0 `WRONG_PRODUCT` VETO on spray bottles alone, dishcloths, or unrelated items.\n"
    ),
}


def get_strict_visual_lock(sku: str) -> str:
    return SKU_STRICT_VISUAL_IDENTITY_LOCKS.get(
        sku,
        "- STRICT 1:1 APPEARANCE LOCK: Compare EVERY product shot directly against Image 1 (`product_identity.png`). "
        "Same-category lookalikes with DIFFERENT shape, housing color, or structure MUST trigger L0 `WRONG_PRODUCT`!\n",
    )


def run_l2_director_vlm(
    storyboard_img: Image.Image,
    identity_img: Image.Image,
    sku: str,
    category: str,
    rulepack: dict,
    extra_rules: dict,
    meta: dict,
) -> dict:
    """L2 8-Keyframe + Bilingual Script Joint VLM Funnel Audit (100 pts across D1..D6)."""
    slicer = _get_slicer()
    cfg = _load_json(AI_VISION_CFG, {})

    price_info = (rulepack.get("live_sku_prices") or {}).get(sku) or {}
    active_price_str = price_info.get("active_combos") or "按产品在售实价"
    disabled_str = ", ".join(price_info.get("disabled_combos") or []) or "无"
    patterns_str = "\n".join(f"  - {x}" for x in (rulepack.get("fastmoss_and_shop_winning_patterns_zh") or [])[:5])
    penalties_str = "\n".join(f"  - {x}" for x in (rulepack.get("category_specific_penalties_zh") or []))
    learned_str = "\n".join(f"  - [实盘避坑] {x}" for x in (extra_rules.get("learned_penalties") or []))
    boss_str = "\n".join(
        f"  - [老板红线] {r.get('rule_zh') or r.get('reason_zh')}"
        for r in (extra_rules.get("boss_rules") or [])
        if r.get("verdict") == "reject"
    )

    hook_vi = meta.get("hook_vi") or ""
    caption_vi = meta.get("caption_vi") or ""
    script_vi = meta.get("script_vi") or ""
    archetype = meta.get("archetype") or "GENERAL"
    is_half_card = str(meta.get("render_mode") or "") == "half_card_remix"

    is_dishcloth = "dishcloth" in sku.lower()
    if is_half_card:
        av_veto = (
            "- WRONG_PRODUCT: Top 65% footage shows an unrelated product category instead of Image 1.\n"
            "- THIRD_PARTY_WATERMARK_OR_PHONE: Visible competitor TikTok '@handle' watermark, phone number, Zalo hotline, or baked-in Chinese/Thai text.\n"
            "- UGLY_HARD_LINE_OR_BROKEN_CARD: Ugly sharp black border line separating top/bottom (instead of soft feathered gradient), garbled Vietnamese text/tofu boxes, or text colliding with bottom edge (y>88%).\n"
        )
        d2_desc = "2. D2_bridge_4s (0-15, pass>=12): Frames #3-#6. Top 65% window clearly demonstrates Image 1's real physical usage/action matching the editorial card headline? (Multi-creator real demo clips ARE ALLOWED in this Store-A listicle format!)\n"
        d3_desc = "3. D3_retention_psych (0-15, pass>=12): Frames #5-#10. High information density across varied real demo angles in the top 65% window while the bottom 35% feathered editorial card holds viewer attention.\n"
        d4_desc = "4. D4_ctr_desire (0-15, pass>=12): Strong editorial aesthetic on the bottom 35% feathered gradient card (clean colors, bold readable Vietnamese hook, safe bottom/right TikTok UI margins) + vivid hands-on demo in top 65%.\n"
        d5_desc = (
            f"5. D5_cvr_close (0-20, pass>=16): Clear value/objection-killer copy in card + spoken script matching EXACT live price ({active_price_str}), zero outdated prices, zero forbidden '2 lớp' claim on 1-layer dishcloth.\n"
        )
    elif is_dishcloth:
        av_veto = (
            "- AUDIO_VISUAL_MISMATCH: Script/subtitle mentions dirty red mesh scrubber ('miếng lưới đỏ'), rusty steel wool ('búi sắt gỉ'), moldy sponge, or burnt pot ('chảo cháy khét'), yet frames #1-#6 NEVER show any dirty/rusty/burnt object (only clean bowl foaming)!\n"
            "- CLEAN_BOWL_REPEAT_NO_GREASE: More than half of frames #1-#12 repeat the same clean-bowl soap-rubbing action without real grease/burnt cleaning contrast or closing action variety (e.g., ending repeats opening soap-pour).\n"
        )
        d2_desc = "2. D2_bridge_4s (0-15, pass>=13): Frames #3-#6. Real dirty/burnt->clean physical proof visible? DEDUCT (<=10) if scrubbing already-clean bowls/pots!\n"
        d3_desc = "3. D3_retention_psych (0-15, pass>=13): Frames #5-#10. Distinct visual progression (pain -> real grease wipe -> real faucet water stream rinse -> thick stack)? DEDUCT (<=9) if repetitive foaming or blurry low-res middle clips!\n"
        d4_desc = "4. D4_ctr_desire (0-15, pass>=13): Genuine visual desire (real thick 20-piece bundle stack held in hands for multipacks, sparkling clean reveal, clean timed price anchor).\n"
        d5_desc = (
            f"5. D5_cvr_close (0-20, pass>=17): Objection-killer proof + thick bundle/stack visual in #9-#12 + timed top-right native card (1.2-3.8s & final 4s only, zero 1/3 bottom white card) + exact live price ({active_price_str}). "
            f"SCORE <=12 if #9-#12 repeats opening soap-pour or lacks visible thick bundle stack when claiming '20 miếng'!\n"
        )
    else:
        av_veto = (
            "- AUDIO_VISUAL_MISMATCH: Spoken hook/demo claims a specific pain point or product action that is completely unrelated to what frames #1-#6 show (e.g., wrong product category or static blank shot).\n"
            "- THIRD_PARTY_WATERMARK_OR_PHONE: Visible competitor phone number, Zalo hotline, or baked-in foreign/competitor shop logo watermark.\n"
        )
        d2_desc = "2. D2_bridge_4s (0-15, pass>=13): Frames #3-#6. Clear real-world product demonstration matching Image 1's exact appearance & spoken benefit? DEDUCT (<=10) if blurry, off-topic, or wrong product!\n"
        d3_desc = "3. D3_retention_psych (0-15, pass>=13): Frames #5-#10. Smooth progression from pain/hook -> hands-on demo -> before/after result -> product closeup without jarring filler.\n"
        d4_desc = "4. D4_ctr_desire (0-15, pass>=13): Genuine visual desire matching Image 1 (clear result contrast, tactile closeup of product material/structure, clean timed price anchor).\n"
        d5_desc = (
            f"5. D5_cvr_close (0-20, pass>=17): Objection-killer proof + product/combo clarity in #9-#12 + timed top-right native card (1.2-3.8s & final 4s only, zero 1/3 bottom white card) + EXACT live price ({active_price_str}). "
            f"Note: ONLY check prices against ({active_price_str}); do NOT confuse this SKU with other products!\n"
        )

    l0_extra_block = (
        "- NOTE (WHITELISTED STORE-A TOP FORMAT `half_card_remix`): This video intentionally uses the proven Store-A #1 format (3,343 orders / ROI 3.46): Top 65% multi-creator pure-real demo montage smoothly feathered into a Bottom 35% aesthetic gradient editorial tip card! Do NOT veto or penalize for multi-creator clips in the top 65% window or for the feathered bottom 35% editorial tip card — ONLY veto if WRONG_PRODUCT, FOREIGN_BAKED_TEXT, TIKTOK_WATERMARK, PRICE_MISMATCH, GARBLED_VN_TEXT, or UGLY_HARD_LINE_OR_BROKEN_CARD!\n\n"
        if is_half_card
        else (
            "- PERSISTENT_CORNER_CARD_OCCLUSION: Top-right product card stays permanently frozen across middle frames #5-#10 (instead of brief pop-in 1.2-3.8s + final 4s) OR blocks hands/product.\n"
            "- WRONG_PRODUCT, FOREIGN_BAKED_TEXT, FACE_OR_ACTION_OCCLUSION, PHONE_BORDER_OR_PIP, PRICE_MISMATCH, HARD_AD_SPLIT_OR_WHITE_CARD.\n\n"
        )
    )
    anti_frank_block = (
        ""
        if is_half_card
        else "- HARD PENALTY: If frames #1-#12 clearly jump across 3+ unrelated backgrounds/lighting/skin-tones ('缝合怪'), OR look overly plastic/AI-smooth, OR lack real physical before->after proof, you MUST CAP total <= 82 and emit specific `diagnoses`!\n"
    )

    strict_visual_lock = get_strict_visual_lock(sku)
    prompt = (
        f"You are a RUTHLESS TikTok Shop Vietnam Paid-Ad Content Director & GMV Max Funnel Auditor (V2.5 Strict).\n"
        f"Image 1 is our OFFICIAL HERO PRODUCT ({sku} | Category: {rulepack.get('name_zh', category)}).\n"
        f"Image 2 is a 12-keyframe FULL-TIMELINE funnel storyboard (#1 @0.1s through #12 final CTA @dur-1.0s, covering EVERY beat with zero blind spots!).\n\n"
        f"DECLARED VIDEO METADATA:\n"
        f"- Archetype/Hook: {archetype} | Hook Text: {hook_vi}\n"
        f"- Publish Caption (VN): {caption_vi}\n"
        f"- Spoken Script (VN): {script_vi[:900]}\n"
        f"- Active Live Shop Prices: {active_price_str} | DISABLED/FORBIDDEN combos: {disabled_str}\n\n"
        f"PROVEN VIETNAM WINNING PATTERNS (FastMoss + Live Shop Winners):\n{patterns_str}\n\n"
        f"CATEGORY & LEARNED PENALTIES:\n{penalties_str}\n{learned_str}\n{boss_str}\n\n"
        f"STRICT L0 HARD VETO RULES (ANY violation = add code to l0_vetoes, cap total<=70!):\n"
        f"{strict_visual_lock}"
        f"{av_veto}"
        f"{l0_extra_block}"
        f"AUDIT STRICTLY ON 6 FUNNEL AXES (TOTAL 100 PTS — ANTI-INFLATION CALIBRATION V2.6!):\n"
        f"ANTI-INFLATION GRADING ANCHOR:\n"
        f"- 72-81 (B/B+): Watchable generic video, stock/AI montage, or weak visual clarity.\n"
        f"- 82-89 (A): Good commercial structure with minor flaws.\n"
        f"- 90-95 (S — TOP 10% ONLY!): Crisp real-world footage, unmistakable 0-2s scroll-stop contrast, clean aesthetics, exact live price alignment, zero watermarks.\n"
        f"{anti_frank_block}"
        f"1. D1_hook_2s (0-25, pass>=22): Frames #1-#4 (0-4.2s). High scroll-stop tension AND visual match to spoken hook? "
        f"DEDUCT HEAVILY (<=16) if #1 is dull, generic stock, or off-topic!\n"
        f"{d2_desc}"
        f"{d3_desc}"
        f"{d4_desc}"
        f"{d5_desc}"
        f"6. D6_vn_native (0-10, pass>=8): Natural Vietnamese colloquialism, zero garbled diacritics/tofu boxes □, zero foreign baked-in text.\n\n"
        f"SURGICAL FIXES: If NOT S-grade (total<90 or any core axis below pass or l0_vetoes non-empty), output concrete machine actions in `diagnoses` using ONLY action codes from: "
        f"[SWAP_HOOK_CLIP_HIGH_MOTION, BLACKLIST_DIRTY_CLIP, CAP_HOOK_DURATION_2_4S, SLIM_RAISE_HOOK_BANNER, BOOST_HOOK_ZOOM, FIX_FINAL_PROMO_CARD, INJECT_FOMO_PRICE_CTA, REWRITE_VN_NATIVE_SLANG].\n\n"
        f"Reply ONLY with valid JSON (with Chinese explanations so the Chinese Boss understands immediately — compute real integer scores based on what you ACTUALLY see, never copy placeholder values!):\n"
        '{"d1_hook_2s":<int 0-25>,"d2_bridge_4s":<int 0-15>,"d3_retention_psych":<int 0-15>,"d4_ctr_desire":<int 0-15>,"d5_cvr_close":<int 0-20>,"d6_vn_native":<int 0-10>,'
        '"l0_vetoes":[],"bad_frames":[],"on_screen_vn_detected":"<detected VN text>","on_screen_zh_translation":"<Chinese translation>",'
        '"summary_zh":"<one concise Chinese verdict>",'
        '"diagnoses":[]}'
    )

    imgs_b64 = [slicer.img_to_b64(identity_img, 360, 85), slicer.img_to_b64(storyboard_img, 1080, 84)]
    imgs_b64_4080 = [slicer.img_to_b64(identity_img, 288, 82), slicer.img_to_b64(storyboard_img, 832, 80)]
    force_cloud = os.environ.get("AUDIT_FORCE_CLOUD", "0") == "1"
    local_only = os.environ.get("AUDIT_LOCAL_ONLY", "0") == "1"

    # Dedicated zero-anchoring L1.5 fast screen for local 7B Qwen2.5-VL-7B on RTX 4080 SUPER (~1s, $0):
    # Only fast-rejects unambiguous corrupt/blank frames or baked Chinese/Thai watermarks (zero false rejects on E1 comment bubbles or shop cards!).
    screen_4080_prompt = (
        f"You are a fast RTX 4080 technical QC screener for a Vietnam TikTok Shop video ({sku} / {rulepack.get('name_zh', category)}).\n"
        "Image 1 is the product photo. Image 2 is a 12-frame storyboard (#1 to #12).\n"
        "Note: Vietnamese subtitles, a small white TikTok comment bubble at top-left, and a small product price card at top-right are NORMAL and ALLOWED.\n"
        "Report ONLY what you truly observe in Image 2:\n"
        "- blank_or_corrupt (bool): Are 2+ frames solid black/white, broken, or unreadable?\n"
        "- chinese_or_thai_watermark (bool): Is there obvious Chinese (中文汉字) or Thai text baked into the footage?\n"
        "- visual_quality_score (integer 0-100): Overall sharpness & visual clarity.\n"
        "- continuity_score (integer 0-100): Scene/lighting consistency across #1-#12.\n"
        "- one_line_zh (string): One concise Chinese sentence describing what is shown in #1-#12.\n"
        "Return strict JSON with keys: blank_or_corrupt, chinese_or_thai_watermark, visual_quality_score, continuity_score, one_line_zh."
    )

    parsed = None
    usage: dict = {}
    if not force_cloud and hasattr(slicer, "is_local_4080_vlm_up") and slicer.is_local_4080_vlm_up():
        try:
            t_loc = time.time()
            loc_scr, loc_usage = slicer.call_local_4080_vlm_json(screen_4080_prompt, imgs_b64_4080, timeout=60)
            loc_dt = round(time.time() - t_loc, 2)
            v_score = max(0, min(100, int(loc_scr.get("visual_quality_score") or 0)))
            c_score = max(0, min(100, int(loc_scr.get("continuity_score") or 0)))
            v_defects: list[str] = []
            if loc_scr.get("blank_or_corrupt") is True:
                v_defects.append("BLANK_OR_CORRUPT_FRAME")
            if loc_scr.get("chinese_or_thai_watermark") is True:
                v_defects.append("FOREIGN_BAKED_TEXT")
            loc_obs = str(loc_scr.get("one_line_zh") or "")
            loc_usage.update({
                "local_4080_s": loc_dt,
                "local_4080_visual_score": v_score,
                "local_4080_continuity_score": c_score,
                "local_4080_defects": v_defects,
                "local_4080_obs_zh": loc_obs,
            })
            # Fast $0 reject on RTX 4080 SUPER ONLY for clear corrupt/blank frames, Chinese/Thai watermarks, or catastrophic <20
            if local_only or v_defects or v_score < 20:
                scaled_d1 = round(v_score * 0.22)
                scaled_d2 = round(v_score * 0.13)
                scaled_d3 = round(c_score * 0.13)
                scaled_d4 = round(v_score * 0.13)
                scaled_d5 = round(v_score * 0.17)
                scaled_d6 = round(v_score * 0.08)
                loc_usage["audit_tier"] = "local_4080_only" if local_only else "local_4080_screen_reject"
                if local_only:
                    loc_usage["needs_cloud_verify"] = True
                parsed = {
                    "d1_hook_2s": scaled_d1,
                    "d2_bridge_4s": scaled_d2,
                    "d3_retention_psych": scaled_d3,
                    "d4_ctr_desire": scaled_d4,
                    "d5_cvr_close": scaled_d5,
                    "d6_vn_native": scaled_d6,
                    "l0_vetoes": v_defects,
                    "bad_frames": [],
                    "on_screen_vn_detected": "",
                    "on_screen_zh_translation": "",
                    "summary_zh": f"[4080初筛 {v_score}分/连贯{c_score}分] {loc_obs}",
                    "diagnoses": [{"issue_code": d, "bad_frames": [], "action": "BLACKLIST_DIRTY_CLIP", "note_zh": loc_obs} for d in v_defects],
                }
                usage = loc_usage
            else:
                # Visually clean on RTX 4080 (0 hard visual defects) -> try Cloud Gemini 6-Axis Final Sign-Off first!
                try:
                    c_parsed, c_usage = slicer._call_vlm_json_single(prompt, imgs_b64, cfg, timeout=65, retries=1)
                    c_usage["audit_tier"] = "dual_4080_screen_to_cloud_final"
                    c_usage["local_4080_visual_score"] = v_score
                    c_usage["local_4080_continuity_score"] = c_score
                    c_usage["local_4080_s"] = loc_dt
                    c_usage["local_4080_obs_zh"] = loc_obs
                    parsed, usage = c_parsed, c_usage
                except Exception as cloud_exc:
                    # Cloud Gemini unavailable/429 spend-cap -> run dedicated zero-anchor RTX 4080 GPU 6-axis visual QA!
                    # Strictly respects real visual_quality & continuity scores (never rubber-stamps weak videos; caps at Grade A <=89).
                    loc_full_prompt = (
                        f"You are a strict TikTok Shop Vietnam visual QA auditor on RTX 4080 for product: {sku} ({rulepack.get('name_zh', category)}).\n"
                        "Image 1 is the official product photo. Image 2 is a 12-frame storyboard (#1 to #12).\n"
                        "Note: Vietnamese subtitles, small white top-left comment bubble, and small top-right price card are NORMAL.\n"
                        "Check carefully:\n"
                        "1. product_match (bool): Does Image 2 show the SAME product category/usage as Image 1 (not a totally unrelated item)?\n"
                        "2. hook_visual_score (int 0-100): Are frames #1-#3 sharp, clear, hands-on, and engaging?\n"
                        "3. demo_proof_score (int 0-100): Do frames #4-#10 show clear product demonstration / cleaning / usage proof?\n"
                        "4. clean_ending_score (int 0-100): Do frames #11-#12 clearly show the product/result without black frames or broken overlays?\n"
                        "5. severe_defect (string): Empty '' if none, else one of WRONG_PRODUCT, FOREIGN_BAKED_TEXT, TIKTOK_WATERMARK, BLANK_FRAME, SEVERE_BLUR. (MUST return TIKTOK_WATERMARK if ANY frame shows a TikTok logo, '@username' watermark, or 'Unauthorised commercial use' text!)\n"
                        "6. summary_zh (string): One real Chinese sentence summarizing the actual visuals seen.\n"
                        "Return strict JSON with keys: product_match, hook_visual_score, demo_proof_score, clean_ending_score, severe_defect, summary_zh."
                    )
                    try:
                        q6, q6_usage = slicer.call_local_4080_vlm_json(loc_full_prompt, imgs_b64_4080, timeout=60)
                        prod_ok = bool(q6.get("product_match", True))
                        h_sc = max(0, min(100, int(q6.get("hook_visual_score") or v_score)))
                        d_sc = max(0, min(100, int(q6.get("demo_proof_score") or c_score)))
                        e_sc = max(0, min(100, int(q6.get("clean_ending_score") or v_score)))
                        sev = str(q6.get("severe_defect") or "").strip().upper()
                        q6_obs = str(q6.get("summary_zh") or loc_obs).strip()
                        l0_4080 = []
                        if not prod_ok or sev == "WRONG_PRODUCT":
                            l0_4080.append("WRONG_PRODUCT")
                        elif sev in ("FOREIGN_BAKED_TEXT", "TIKTOK_WATERMARK", "BLANK_FRAME"):
                            l0_4080.append(sev)
                        # Calibrate honestly from real 4080 visual measurements (capped at A-grade 89 when cloud is offline!)
                        d1 = min(23, round((0.6 * h_sc + 0.4 * v_score) * 0.25))
                        d2 = min(14, round((0.6 * d_sc + 0.4 * c_score) * 0.15))
                        d3 = min(14, round(c_score * 0.15))
                        d4 = min(13, round((0.5 * d_sc + 0.5 * v_score) * 0.15))
                        d5 = min(17, round((0.6 * e_sc + 0.4 * d_sc) * 0.20))
                        d6 = 8 if not l0_4080 else 4
                        if l0_4080 or sev == "SEVERE_BLUR":
                            d1 = min(d1, 16)
                            d5 = min(d5, 12)
                        loc_usage["audit_tier"] = "local_4080_gpu_full_audit"
                        loc_usage["needs_cloud_verify"] = False
                        loc_usage["cloud_err"] = str(cloud_exc)[:120]
                        loc_usage["local_4080_q6"] = {"hook": h_sc, "demo": d_sc, "end": e_sc, "prod_ok": prod_ok, "sev": sev}
                        parsed = {
                            "d1_hook_2s": d1, "d2_bridge_4s": d2, "d3_retention_psych": d3,
                            "d4_ctr_desire": d4, "d5_cvr_close": d5, "d6_vn_native": d6,
                            "l0_vetoes": l0_4080,
                            "bad_frames": [1, 2] if h_sc < 70 else [],
                            "on_screen_vn_detected": "",
                            "on_screen_zh_translation": "",
                            "summary_zh": f"[4080 GPU全审 V{v_score}/C{c_score}/H{h_sc}/D{d_sc}] {q6_obs}",
                            "diagnoses": (
                                [{"issue_code": l0_4080[0], "bad_frames": [1, 2], "action": "BLACKLIST_DIRTY_CLIP", "note_zh": q6_obs}]
                                if l0_4080
                                else ([{"issue_code": "WEAK_HOOK", "bad_frames": [1, 2], "action": "SWAP_HOOK_CLIP_HIGH_MOTION", "note_zh": q6_obs}] if d1 < 20 else [])
                            ),
                        }
                        usage = loc_usage
                    except Exception as loc2_exc:
                        loc_usage["audit_tier"] = "local_4080_cloud_fallback_capped"
                        loc_usage["needs_cloud_verify"] = True
                        loc_usage["cloud_err"] = f"{str(cloud_exc)[:80]} | loc2={str(loc2_exc)[:60]}"
                        parsed = {
                            "d1_hook_2s": 20, "d2_bridge_4s": 12, "d3_retention_psych": 12,
                            "d4_ctr_desire": 12, "d5_cvr_close": 16, "d6_vn_native": 8,
                            "l0_vetoes": [], "bad_frames": [], "on_screen_vn_detected": "", "on_screen_zh_translation": "",
                            "summary_zh": f"[云端暂不可达·4080视觉通过待复核 {v_score}分] {loc_obs}",
                            "diagnoses": [],
                        }
                        usage = loc_usage
        except Exception as e:
            print(f"[07b 4080 Local VLM fallback -> Cloud] {str(e)[:100]}", flush=True)

    if parsed is None:
        parsed, usage = slicer._call_vlm_json(prompt, imgs_b64, cfg, timeout=85)
        usage["audit_tier"] = "cloud_direct"
    d1 = max(0, min(25, int(parsed.get("d1_hook_2s") or 0)))
    d2 = max(0, min(15, int(parsed.get("d2_bridge_4s") or 0)))
    d3 = max(0, min(15, int(parsed.get("d3_retention_psych") or 0)))
    d4 = max(0, min(15, int(parsed.get("d4_ctr_desire") or 0)))
    d5 = max(0, min(20, int(parsed.get("d5_cvr_close") or 0)))
    d6 = max(0, min(10, int(parsed.get("d6_vn_native") or 0)))
    total = d1 + d2 + d3 + d4 + d5 + d6
    l0 = [str(x) for x in (parsed.get("l0_vetoes") or []) if str(x).strip()]
    bad_frames = [int(x) for x in (parsed.get("bad_frames") or []) if str(x).isdigit()]

    return {
        "scores": {
            "d1_hook_2s": d1,
            "d2_bridge_4s": d2,
            "d3_retention_psych": d3,
            "d4_ctr_desire": d4,
            "d5_cvr_close": d5,
            "d6_vn_native": d6,
            "total": total,
        },
        "scores_pct": {
            "hook_2s_pct": round(d1 / 25 * 100),
            "bridge_4s_pct": round(d2 / 15 * 100),
            "retention_psych_pct": round(d3 / 15 * 100),
            "ctr_pct": round(d4 / 15 * 100),
            "cvr_pct": round(d5 / 20 * 100),
            "vn_native_pct": round(d6 / 10 * 100),
        },
        "l0_vetoes": l0,
        "bad_frames": bad_frames,
        "on_screen_vn_detected": str(parsed.get("on_screen_vn_detected") or ""),
        "on_screen_zh_translation": str(parsed.get("on_screen_zh_translation") or ""),
        "summary_zh": str(parsed.get("summary_zh") or ""),
        "diagnoses": parsed.get("diagnoses") if isinstance(parsed.get("diagnoses"), list) else [],
        "usage": usage,
    }


def compute_grade(l0_all: list[dict], l1: dict, l2: dict | None) -> tuple[str, bool]:
    """Compute S / A / B / C grade and S-pass boolean."""
    if l0_all or not l1.get("pass") or not l2:
        return "C", False
    sc = l2["scores"]
    pct = l2["scores_pct"]
    tot = sc["total"]
    if (
        tot >= 92
        and pct["hook_2s_pct"] >= 88
        and pct["bridge_4s_pct"] >= 86
        and pct["ctr_pct"] >= 86
        and pct["cvr_pct"] >= 88
        and not l2.get("l0_vetoes")
    ):
        return "S", True
    if tot >= 85 and pct["hook_2s_pct"] >= 80 and pct["cvr_pct"] >= 80 and not l2.get("l0_vetoes"):
        return "A", False
    if tot >= 75:
        return "B", False
    return "C", False


def upsert_lab_record(record: dict) -> None:
    """Persist audited bilingual record into `config/auditor_lab_records.json` for Hub Audit Lab."""
    data = _load_json(LAB_RECORDS_PATH, {"updated_at": "", "records": []})
    recs = data.get("records") if isinstance(data.get("records"), list) else []
    key = record.get("file")
    recs = [r for r in recs if r.get("file") != key]
    recs.insert(0, record)
    data["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    data["records"] = recs[:200]
    LAB_RECORDS_PATH.parent.mkdir(parents=True, exist_ok=True)
    LAB_RECORDS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def audit_video_v2(
    mp4: Path,
    sku: str,
    identity_png: Path,
    storyboard_jpg: Path,
    meta: dict | None = None,
    approved_dhashes: list[int] | None = None,
    check_caption_dedup: bool = False,
    save_to_lab: bool = True,
) -> dict:
    """Full 4-layer V2 Funnel Director Audit on one video."""
    meta = meta or {}
    category, rulepack = resolve_category_rulepack(sku)
    extra_rules = load_learned_and_boss_rules(category, sku)

    # L0 deterministic text/price/dedup + audio-visual clip sync vetoes
    l0_text = run_l0_text_checks(
        sku,
        rulepack,
        str(meta.get("caption_vi") or ""),
        str(meta.get("script_vi") or ""),
        check_dedup=check_caption_dedup,
    ) + run_l0_clip_sync_checks(
        str(meta.get("script_vi") or ""),
        meta.get("clips") if isinstance(meta.get("clips"), list) else None,
    )

    # L1 objective CV/audio/dHash gate (category-aware & mode-aware min_avg_shot_s)
    l1 = run_l1_objective_gate(mp4, approved_dhashes=approved_dhashes, category=category, render_mode=str(meta.get("render_mode") or ""))

    # Build 8-frame funnel contact sheet always (even on L1 fail so Boss can inspect why!)
    sb_img, sb_ts, dur = build_8frame_funnel_sheet(mp4, storyboard_jpg)

    l2 = None
    if l1["pass"] and not l0_text:
        id_img = Image.open(identity_png).convert("RGB")
        l2 = run_l2_director_vlm(sb_img, id_img, sku, category, rulepack, extra_rules, meta)

    l0_all = list(l0_text) + [{"code": c, "detail": f"VLM L0 触发: {c}"} for c in ((l2 or {}).get("l0_vetoes") or [])]
    grade, is_s_pass = compute_grade(l0_all, l1, l2)

    rec = {
        "file": mp4.name,
        "path": str(mp4),
        "sku": sku,
        "category": category,
        "category_zh": rulepack.get("name_zh", category),
        "archetype": meta.get("archetype") or "",
        "psychology_engine": meta.get("psychology_engine") or "",
        "duration_s": dur,
        "avg_shot_s": l1.get("avg_shot_s"),
        "audit_tier": ((l2 or {}).get("usage") or {}).get("audit_tier", "l0_l1_gate_only"),
        "needs_cloud_verify": bool(((l2 or {}).get("usage") or {}).get("needs_cloud_verify")),
        "storyboard_path": str(storyboard_jpg),
        "storyboard_ts": sb_ts,
        "audited_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "rounds_used": int(meta.get("rounds_used") or 1),
        "bilingual": {
            "caption_vi": meta.get("caption_vi") or "",
            "caption_zh": meta.get("caption_zh") or "",
            "hook_vi": meta.get("hook_vi") or (l2 or {}).get("on_screen_vn_detected", ""),
            "hook_zh": meta.get("hook_zh") or (l2 or {}).get("on_screen_zh_translation", ""),
            "beats": meta.get("beats_bilingual") or [],
        },
        "l0_vetoes": l0_all,
        "l1_objective": l1,
        "l2_funnel": l2,
        "total_score": (l2["scores"]["total"] if l2 else 0),
        "grade": grade,
        "s_pass": is_s_pass,
        "verdict": "PASS_S" if is_s_pass else ("PASS_A" if grade == "A" else "ITERATE"),
        "summary_zh": (l2 or {}).get("summary_zh") or (f"L0/L1 拦截: {l0_all or l1.get('fails')}"),
        "diagnoses": (l2 or {}).get("diagnoses") or [],
        "clips": meta.get("clips") or [],
        "boss_feedback": None,
    }
    if save_to_lab:
        upsert_lab_record(rec)
    return rec


def main():
    ap = argparse.ArgumentParser(description="V2 6-Axis Funnel Director AI Auditor")
    ap.add_argument("--sku", default="dishcloth_race2_vn")
    ap.add_argument("--video-dir", required=True, help="Directory of MP4s to audit")
    ap.add_argument("--identity", default="", help="Path to product_identity.png")
    ap.add_argument("--limit", type=int, default=12)
    args = ap.parse_args()

    vdir = Path(args.video_dir)
    sku_folder = "dishcloth_zero_vn" if "dishcloth" in args.sku else args.sku
    id_png = Path(args.identity) if args.identity else (ROOT / "products" / sku_folder / "product_identity.png")
    sb_dir = vdir / "storyboards_v2_8f"
    sb_dir.mkdir(parents=True, exist_ok=True)

    # Load caption/script metadata if available from wf17 elite studio or publish queue
    q_data = _load_json(ROOT / "config" / "gmvmax_publish_queue.json", {"items": []})
    q_items = q_data if isinstance(q_data, list) else (q_data.get("items") or [])
    q_by_file = {str(it.get("file") or ""): it for it in q_items if isinstance(it, dict)}

    # Load wf17 bilingual archetype templates for rich bilingual enrichment on existing elite MP4s
    arch_lookup: dict[str, dict] = {}
    try:
        spec = importlib.util.spec_from_file_location("wf17_mod", ROOT / "workflows" / "wf17_hook_elite_studio.py")
        wf17m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wf17m)
        for a in getattr(wf17m, "HOOK_ARCHETYPES", []):
            arch_lookup[a["id"].lower()] = a
    except Exception:
        pass

    import caption_dedup_ledger as cdl

    mp4s = sorted(vdir.glob("*.mp4"))[: args.limit]
    print(f"=== 🎬 V2 漏斗内容导演审计官启动 | SKU={args.sku} | 待审={len(mp4s)} 条 ===", flush=True)
    approved_dhashes: list[int] = []
    counts = {"S": 0, "A": 0, "B": 0, "C": 0}

    for idx, mp4 in enumerate(mp4s, 1):
        # Match archetype from filename (e.g. elite_h01_bacteria_shock_a_r1_...)
        matched_arch = None
        for aid, adict in arch_lookup.items():
            if aid in mp4.name.lower():
                matched_arch = adict
                break
        qrec = q_by_file.get(mp4.name) or {}
        arch_code = (matched_arch or {}).get("archetype") or qrec.get("archetype") or "H02_INSTANT_WIPE"
        cap_vi = qrec.get("caption_vi") or ""
        cap_zh = qrec.get("caption_zh") or ""
        if not cap_vi:
            cap_obj = cdl.generate_unique_bilingual_caption(args.sku, arch_code, mp4.name, seed=idx * 101, reserve=True)
            cap_vi, cap_zh = cap_obj["caption_vi"], cap_obj["caption_zh"]

        beats_bi = []
        script_vi = ""
        if matched_arch:
            beats_zh = matched_arch.get("beats_zh") or []
            for bi, (_sl, txt_vi) in enumerate(matched_arch.get("beats") or []):
                beats_bi.append({"beat": bi + 1, "vi": txt_vi, "zh": beats_zh[bi] if bi < len(beats_zh) else ""})
            script_vi = " ".join(x["vi"] for x in beats_bi)

        meta = {
            "archetype": arch_code,
            "psychology_engine": (matched_arch or {}).get("psychology_engine") or "",
            "hook_vi": f"{(matched_arch or {}).get('hook_line1', '')} | {(matched_arch or {}).get('hook_line2', '')}".strip(" |"),
            "hook_zh": (matched_arch or {}).get("hook_zh") or "",
            "caption_vi": cap_vi,
            "caption_zh": cap_zh,
            "script_vi": script_vi,
            "beats_bilingual": beats_bi,
            "rounds_used": int(qrec.get("rounds_used") or 1),
        }
        sb_jpg = sb_dir / f"v2_8f_{mp4.stem}.jpg"
        res = audit_video_v2(
            mp4,
            sku=args.sku,
            identity_png=id_png,
            storyboard_jpg=sb_jpg,
            meta=meta,
            approved_dhashes=approved_dhashes,
            check_caption_dedup=False,
            save_to_lab=True,
        )
        counts[res["grade"]] = counts.get(res["grade"], 0) + 1
        if res["s_pass"] and res["l1_objective"].get("dhash") is not None:
            approved_dhashes.append(res["l1_objective"]["dhash"])
        sc = (res.get("l2_funnel") or {}).get("scores") or {}
        print(
            f"  [{idx}/{len(mp4s)}] [{res['grade']}级 {res['total_score']:2d}分] {mp4.name} | "
            f"2s={sc.get('d1_hook_2s',0)}/25 4s={sc.get('d2_bridge_4s',0)}/15 留存={sc.get('d3_retention_psych',0)}/15 "
            f"CTR={sc.get('d4_ctr_desire',0)}/15 CVR={sc.get('d5_cvr_close',0)}/20 地道={sc.get('d6_vn_native',0)}/10 | {res['summary_zh'][:60]}",
            flush=True,
        )

    print(f"=== ✅ V2 审计完成 | S级={counts['S']} A级={counts['A']} B级={counts['B']} C级={counts['C']} | 已写入 {LAB_RECORDS_PATH.name} ===", flush=True)


if __name__ == "__main__":
    main()
