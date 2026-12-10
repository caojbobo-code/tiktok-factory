#!/usr/bin/env python3
"""
WF28: AI Viral Video Deconstructor & Good-vs-Bad Contrastive Autopsy Engine
(Inspired by Guangyu x Zheng Zhentao 3-Stage E-Commerce Video Analysis Methodology,
 tailored natively for TikTok Shop VN + Kim Cat Tam Dien workstation).

3-Stage Closed-Loop Architecture:
  Stage 1 [Data + Video Binding]:
    - Binds real ad/sales performance (ROI, Orders, GMV, 2s%, 6s%, CTR, CVR) to actual MP4 files.
    - Supports:
        (a) `good_vs_bad` mode: Auto-loads real affiliate winners (`aff_winners/winners_manifest.json`)
            + real GMV Max boost feedback (`config/*boost_feedback_latest.json`) OR custom manifest JSON/CSV.
        (b) `pair_diff` mode: Side-by-side frame-level diagnosis of [Original Viral Video vs Cloned AI Video].
  Stage 2 [Single-Video Deep Deconstruction + Closed 4-Axis Tagging]:
    - FFmpeg scene-cut detection -> exact `shot_count` & `avg_shot_s` (average shot duration).
    - FFmpeg high-density timestamped storyboard (16 frames) + First-3s micro-strip (0.2/1.0/2.0/3.0s)
      + Last-3s close-strip (end-2.8/end-1.5/end-0.4s).
    - Optional local `faster-whisper` ASR transcript (`--asr`).
    - Gemini VLM structured breakdown: PIPEDA script logic + 4 Closed Taxonomy Tags
      (`hook_tag`, `visual_proof_tag`, `ending_cta_tag`, `duration_bucket`) + Visual Evidence-Chain Audit.
  Stage 3 [Batch Cross-Comparison + HTML Report + Auto-Feedback into 07b & WF26]:
    - Builds side-by-side Green(Good) vs Red(Bad) visual comparison boards (First-3s & Last-3s).
    - Computes quantitative Tag x ROI / Orders cross-tabulations.
    - Synthesizes: One-Line Verdict, 5 Executable Iron Laws (Good vs Bad citations),
      Replicable 5-Slot Golden Storyboard Blueprint (15-22s VN TikTok),
      and auto-injects learned penalty/winner rules into `config/auditor_rules/learned_rules_<category>.json`.
"""
from __future__ import annotations

import argparse
import base64
import csv
import html
import importlib.util
import io
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ENGINE_DIR = ROOT / "engine"
CONFIG_DIR = ROOT / "config"
RULES_DIR = CONFIG_DIR / "auditor_rules"
PRODUCTS_DIR = ROOT / "products"

sys.path.insert(0, str(ENGINE_DIR))
sys.path.insert(0, str(ROOT / "workflows"))
try:
    import silent_win  # noqa: F401
except Exception:
    pass

FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0

CLOSED_TAXONOMY = {
    "hook_tag": [
        "强痛点共鸣",
        "强视觉冲击",
        "强结果展示",
        "强好奇悬念",
        "前后对比",
        "价格/数字钩子",
        "使用者代入",
        "制造焦虑",
        "平淡无钩子",
    ],
    "visual_proof_tag": [
        "痛点解决前后",
        "实验对比",
        "场景化体验",
        "过程演示",
        "数据化呈现",
        "微距材质特写",
        "素材拼盘/无实证",
    ],
    "ending_cta_tag": [
        "指令明确+价格锚点",
        "限时/限量涨价FOMO",
        "自己带头升单推荐",
        "纯口播无落版卡",
        "无行动指令",
    ],
    "duration_bucket": ["<15s", "15-25s", "25-45s", "45-90s", "90s+"],
}


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _get_slicer():
    return _load_mod("ai_slicer_wf28", ENGINE_DIR / "01d_ai_smart_slicer.py")


def _load_font(size: int = 20):
    for fp in [
        "C:/Windows/Fonts/msyhbd.ttc",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/msyh.ttc",
    ]:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def probe_video_duration(mp4: Path) -> float:
    res = subprocess.run(
        [FFMPEG, "-hide_banner", "-i", str(mp4)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=_NOWIN,
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr or "")
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def detect_scene_cuts(mp4: Path, threshold: float = 0.28) -> tuple[list[float], float]:
    """Detect real camera/scene cuts via FFmpeg showinfo filter -> returns (cut_timestamps, avg_shot_s)."""
    dur = max(1.0, probe_video_duration(mp4))
    cmd = [
        FFMPEG,
        "-hide_banner",
        "-i",
        str(mp4),
        "-vf",
        f"select='gt(scene,{threshold})',showinfo",
        "-f",
        "null",
        "-",
    ]
    res = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=_NOWIN,
        timeout=45,
    )
    cuts: list[float] = []
    for m in re.finditer(r"pts_time:(\d+(?:\.\d+)?)", res.stderr or ""):
        t = round(float(m.group(1)), 2)
        if not cuts or (t - cuts[-1]) >= 0.35:
            cuts.append(t)
    shot_count = len(cuts) + 1
    avg_shot_s = round(dur / max(1, shot_count), 2)
    return cuts, avg_shot_s


def extract_frame_pil(mp4: Path, ts: float, w: int = 216, h: int = 384) -> Image.Image:
    cmd = [
        FFMPEG,
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{max(0.0, ts):.2f}",
        "-i",
        str(mp4),
        "-frames:v",
        "1",
        "-vf",
        f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=12141c",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "pipe:1",
    ]
    p = subprocess.run(cmd, capture_output=True, creationflags=_NOWIN, timeout=15)
    if len(p.stdout) == w * h * 3:
        arr = np.frombuffer(p.stdout, dtype=np.uint8).reshape(h, w, 3)
        return Image.fromarray(arr)
    return Image.new("RGB", (w, h), (18, 20, 28))


def measure_opening_motion(mp4: Path) -> dict[str, float]:
    """Measure 0.15s->1.00s pixel motion delta & 0.15s brightness."""
    f0 = np.asarray(extract_frame_pil(mp4, 0.15, 144, 256), dtype=np.float32)
    f1 = np.asarray(extract_frame_pil(mp4, 1.00, 144, 256), dtype=np.float32)
    f2 = np.asarray(extract_frame_pil(mp4, 2.00, 144, 256), dtype=np.float32)
    m01 = float(np.mean(np.abs(f1 - f0)))
    m12 = float(np.mean(np.abs(f2 - f1)))
    luma0 = float(np.mean(f0))
    return {
        "open_motion_0_1s": round(m01, 2),
        "open_motion_1_2s": round(m12, 2),
        "open_luma": round(luma0, 1),
    }


def transcribe_asr_local(mp4: Path, model_size: str = "tiny") -> str:
    """Optional zero-cost local ASR via faster-whisper."""
    try:
        from faster_whisper import WhisperModel  # type: ignore

        model = WhisperModel(model_size, device="cpu", compute_type="int8")
        segments, _ = model.transcribe(str(mp4), beam_size=1)
        return " ".join(s.text.strip() for s in segments if s.text.strip())[:800]
    except Exception:
        return ""


def build_video_visual_sheets(
    mp4: Path, dur: float, out_dir: Path, tag: str
) -> dict[str, Path]:
    """
    Build 3 visual artifacts per video:
      1. full_sheet: 4x4 (16 frames) timestamped storyboard across full duration
      2. first3_strip: 4x1 micro-strip (0.2s, 1.0s, 2.0s, 3.0s) for Hook execution autopsy
      3. last3_strip:  3x1 close-strip (dur-2.8s, dur-1.5s, dur-0.4s) for CTA close autopsy
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    font = _load_font(18)

    # 1) Full 16-frame 4x4 storyboard
    n_frames = 16
    ts_full = [
        round(min(max(0.15, dur - 0.2), 0.2 + i * max(0.2, (dur - 0.4) / max(1, n_frames - 1))), 1)
        for i in range(n_frames)
    ]
    tw, th = 192, 340
    cols, rows = 4, 4
    full_img = Image.new("RGB", (cols * tw, rows * th), (14, 16, 22))
    draw = ImageDraw.Draw(full_img)
    for idx, t in enumerate(ts_full):
        fr = extract_frame_pil(mp4, t, tw, th)
        r, c = divmod(idx, cols)
        full_img.paste(fr, (c * tw, r * th))
        draw.rectangle([c * tw, r * th, c * tw + 86, r * th + 26], fill=(0, 0, 0))
        draw.text((c * tw + 6, r * th + 3), f"{t:04.1f}s", fill=(255, 226, 60), font=font)
    full_p = out_dir / f"{tag}_storyboard_16f.jpg"
    full_img.save(full_p, quality=82)

    # 2) First-3s 4x1 strip
    ts_f3 = [0.2, min(1.0, dur * 0.2), min(2.0, dur * 0.4), min(3.0, dur * 0.6)]
    sw, sh = 180, 320
    f3_img = Image.new("RGB", (4 * sw, sh), (14, 16, 22))
    d3 = ImageDraw.Draw(f3_img)
    for i, t in enumerate(ts_f3):
        fr = extract_frame_pil(mp4, t, sw, sh)
        f3_img.paste(fr, (i * sw, 0))
        d3.rectangle([i * sw, 0, i * sw + 74, 24], fill=(0, 0, 0))
        d3.text((i * sw + 6, 2), f"{t:.1f}s", fill=(100, 255, 160), font=font)
    f3_p = out_dir / f"{tag}_first3s.jpg"
    f3_img.save(f3_p, quality=84)

    # 3) Last-3s 3x1 strip
    ts_l3 = [max(0.2, dur - 2.8), max(0.3, dur - 1.5), max(0.4, dur - 0.35)]
    l3_img = Image.new("RGB", (3 * sw, sh), (14, 16, 22))
    dl3 = ImageDraw.Draw(l3_img)
    for i, t in enumerate(ts_l3):
        fr = extract_frame_pil(mp4, t, sw, sh)
        l3_img.paste(fr, (i * sw, 0))
        dl3.rectangle([i * sw, 0, i * sw + 76, 24], fill=(0, 0, 0))
        dl3.text((i * sw + 6, 2), f"{t:.1f}s", fill=(255, 165, 90), font=font)
    l3_p = out_dir / f"{tag}_last3s.jpg"
    l3_img.save(l3_p, quality=84)

    return {"full_sheet": full_p, "first3_strip": f3_p, "last3_strip": l3_p}


def duration_to_bucket(dur: float) -> str:
    if dur < 15.0:
        return "<15s"
    if dur <= 25.0:
        return "15-25s"
    if dur <= 45.0:
        return "25-45s"
    if dur <= 90.0:
        return "45-90s"
    return "90s+"


def _img_to_data_uri(path: Path, max_w: int = 720, quality: int = 76) -> str:
    im = Image.open(path).convert("RGB")
    if im.width > max_w:
        im = im.resize((max_w, int(im.height * max_w / im.width)), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=quality)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def analyze_single_video_vlm(
    item: dict[str, Any],
    sheets: dict[str, Path],
    eng_metrics: dict[str, Any],
    slicer_mod: Any,
    vcfg: dict[str, Any],
    product_name: str,
) -> dict[str, Any]:
    """Stage 2: Single-video PIPEDA breakdown + Closed 4-Axis Tagging + Visual Evidence Audit."""
    dur = eng_metrics["duration_s"]
    avg_shot_s = eng_metrics["avg_shot_s"]
    shot_count = eng_metrics["shot_count"]
    dur_bucket = duration_to_bucket(dur)

    prompt = f"""你是顶级电商短视频拆解专家（精通抖音/TikTok Shop 越南爆款带货逻辑与好差素材逐帧对比）。
商品名称：{product_name}
视频标识：{item['label']}（分组：{item['group']} | 实盘ROI={item.get('roi', 0):.2f} | 订单={item.get('orders', 0)} | 消耗={item.get('cost_vnd', 0):.0f}₫ | 2s播放率={item.get('play_2s_pct', 0):.1f}% | CVR={item.get('cvr_pct', 0):.1f}%）
硬工程参数：总时长={dur:.1f}s | 镜头切点={shot_count}个 | 均镜时长={avg_shot_s:.2f}s | 0-1s动势={eng_metrics['open_motion_0_1s']}
标题/口播线索：{item.get('caption', '')[:260]}
ASR转写（如有）：{eng_metrics.get('asr_text', '')[:300]}

图1是该视频的【16帧全片时间戳分镜图】，图2是【前3秒4帧显微条(0.2s/1s/2s/3s)】，图3是【尾3秒收口条】。
请严格观察画面细节（真拍还是拼接/有无廉价模板横幅或强行分屏边框/大花字数字位置/真实脏污与擦拭证据链是否连续/结尾是否清晰给价格+行动指令），只输出合法 JSON：
{{
  "hook_tag": "必须从以下封闭选项单选：{json.dumps(CLOSED_TAXONOMY['hook_tag'], ensure_ascii=False)}",
  "visual_proof_tag": "必须从以下封闭选项单选：{json.dumps(CLOSED_TAXONOMY['visual_proof_tag'], ensure_ascii=False)}",
  "ending_cta_tag": "必须从以下封闭选项单选：{json.dumps(CLOSED_TAXONOMY['ending_cta_tag'], ensure_ascii=False)}",
  "duration_bucket": "{dur_bucket}",
  "first_3s_execution": "真实人物或手部实拍强证据 | AI/分屏拼接感明显 | 廉价模板横幅/空镜/弱反差",
  "numeric_hook_style": "大花字价格或卖点强锚点 | 仅口播无画面数字 | 小字/杂乱贴片/无数字",
  "has_cheap_overlay_or_split_border": true或false,
  "evidence_chain_score_1_10": 1到10整数(统一真实连续证据链给8-10，碎片拼盘/重复循环画面给1-5),
  "pipeda": {{
    "P_problem": "问题痛点及出现秒数（无则写无）",
    "I_impact": "前3秒视觉冲击动作与画面细节",
    "P_plan": "产品解决方案切入方式",
    "E_evidence": "核心实证画面（是否一镜连续展示脏->净）",
    "A_action": "结尾收口动作（价格锚点/购物车引导/紧迫感）"
  }},
  "rhythm_diagnosis_zh": "一句话评价均镜时长({avg_shot_s:.2f}s)是完整稳健还是切太碎/太拖沓",
  "visual_strengths_zh": ["最多2条最关键画面优点"],
  "visual_fatal_flaws_zh": ["最多2条最关键画面硬伤（无则空数组）"]
}}"""

    b64_list = [
        slicer_mod.img_to_b64(Image.open(sheets["full_sheet"]).convert("RGB"), 800, 80),
        slicer_mod.img_to_b64(Image.open(sheets["first3_strip"]).convert("RGB"), 720, 82),
        slicer_mod.img_to_b64(Image.open(sheets["last3_strip"]).convert("RGB"), 540, 82),
    ]
    parsed, usage = slicer_mod._call_vlm_json(prompt, b64_list, vcfg, timeout=75)
    # Enforce closed taxonomy validity
    for key in ("hook_tag", "visual_proof_tag", "ending_cta_tag"):
        if parsed.get(key) not in CLOSED_TAXONOMY[key]:
            parsed[key] = CLOSED_TAXONOMY[key][0]
    parsed["duration_bucket"] = dur_bucket
    parsed["_usage"] = usage
    return parsed


def build_contrast_collage(
    good_items: list[dict[str, Any]],
    bad_items: list[dict[str, Any]],
    strip_key: str,
    out_path: Path,
    title: str,
) -> Path:
    """Build side-by-side Green(GOOD) vs Red(BAD) visual collage mirroring Guangyu 09:14 comparison."""
    font = _load_font(20)
    small_font = _load_font(16)
    g_list = good_items[:4]
    b_list = bad_items[:4]
    rows = max(len(g_list), len(b_list), 1)
    cell_w = 560
    cell_h = 240
    header_h = 48
    pad = 16
    w = pad * 3 + cell_w * 2
    h = header_h + pad + rows * (cell_h + 38 + pad)
    canvas = Image.new("RGB", (w, h), (15, 18, 25))
    draw = ImageDraw.Draw(canvas)

    draw.rectangle([0, 0, w, header_h], fill=(22, 27, 38))
    draw.text((pad, 12), f"GREEN = 好组 TOP WINNERS ({title[:18]})", fill=(82, 235, 150), font=font)
    draw.text((pad * 2 + cell_w, 12), "RED = 差组 LOW-ROI / 0单对照", fill=(255, 102, 102), font=font)

    def _clean_lbl(s: str) -> str:
        return re.sub(r"[\U00010000-\U0010ffff]", "", s)

    for idx in range(rows):
        y0 = header_h + pad + idx * (cell_h + 38 + pad)
        if idx < len(g_list):
            g = g_list[idx]
            x0 = pad
            draw.rectangle([x0 - 3, y0 - 3, x0 + cell_w + 3, y0 + cell_h + 32], outline=(40, 210, 120), width=3)
            im = Image.open(g["sheets"][strip_key]).convert("RGB").resize((cell_w, cell_h), Image.Resampling.LANCZOS)
            canvas.paste(im, (x0, y0))
            lbl = _clean_lbl(f"G{idx+1} {g['label'][:24]} | ROI {g.get('roi',0):.2f} | {g.get('orders',0)}单 | 均镜{g['eng']['avg_shot_s']}s")
            draw.rectangle([x0, y0 + cell_h, x0 + cell_w, y0 + cell_h + 30], fill=(16, 60, 38))
            draw.text((x0 + 8, y0 + cell_h + 5), lbl, fill=(220, 255, 230), font=small_font)

        if idx < len(b_list):
            b = b_list[idx]
            x0 = pad * 2 + cell_w
            draw.rectangle([x0 - 3, y0 - 3, x0 + cell_w + 3, y0 + cell_h + 32], outline=(235, 72, 72), width=3)
            im = Image.open(b["sheets"][strip_key]).convert("RGB").resize((cell_w, cell_h), Image.Resampling.LANCZOS)
            canvas.paste(im, (x0, y0))
            lbl = _clean_lbl(f"B{idx+1} {b['label'][:24]} | ROI {b.get('roi',0):.2f} | {b.get('orders',0)}单 | 均镜{b['eng']['avg_shot_s']}s")
            draw.rectangle([x0, y0 + cell_h, x0 + cell_w, y0 + cell_h + 30], fill=(75, 22, 26))
            draw.text((x0 + 8, y0 + cell_h + 5), lbl, fill=(255, 220, 220), font=small_font)

    canvas.save(out_path, quality=84)
    return out_path


def compute_tag_matrix(records: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Aggregate closed taxonomy tags against real ROI / Orders / 2s% / CVR."""
    out: dict[str, list[dict[str, Any]]] = {}
    for dim in ("hook_tag", "visual_proof_tag", "ending_cta_tag", "duration_bucket"):
        buckets: dict[str, list[dict[str, Any]]] = {}
        for r in records:
            tag = str(r["vlm"].get(dim) or "未知")
            buckets.setdefault(tag, []).append(r)
        rows = []
        for tag, items in buckets.items():
            cnt = len(items)
            good_cnt = sum(1 for x in items if x["group"] == "GOOD")
            rois = [float(x.get("roi") or 0) for x in items]
            orders = sum(int(x.get("orders") or 0) for x in items)
            p2s = [float(x.get("play_2s_pct") or 0) for x in items if float(x.get("play_2s_pct") or 0) > 0]
            rows.append({
                "tag": tag,
                "count": cnt,
                "good_count": good_cnt,
                "bad_count": cnt - good_cnt,
                "avg_roi": round(sum(rois) / max(1, cnt), 2),
                "total_orders": orders,
                "avg_2s_pct": round(sum(p2s) / len(p2s), 1) if p2s else 0.0,
            })
        rows.sort(key=lambda x: (x["avg_roi"], x["total_orders"]), reverse=True)
        out[dim] = rows
    return out


def compute_group_stats(good: list[dict[str, Any]], bad: list[dict[str, Any]]) -> dict[str, Any]:
    def _med(items, fn):
        vals = [fn(x) for x in items]
        return round(statistics.median(vals), 2) if vals else 0.0

    def _avg(items, fn):
        vals = [fn(x) for x in items]
        return round(sum(vals) / len(vals), 2) if vals else 0.0

    g_roi = _med(good, lambda x: float(x.get("roi") or 0))
    b_roi = _med(bad, lambda x: float(x.get("roi") or 0))
    g_ord = _med(good, lambda x: float(x.get("orders") or 0))
    b_ord = _med(bad, lambda x: float(x.get("orders") or 0))
    g_shot = _avg(good, lambda x: float(x["eng"]["avg_shot_s"]))
    b_shot = _avg(bad, lambda x: float(x["eng"]["avg_shot_s"]))
    g_dur = _avg(good, lambda x: float(x["eng"]["duration_s"]))
    b_dur = _avg(bad, lambda x: float(x["eng"]["duration_s"]))
    g_ev = _avg(good, lambda x: float(x["vlm"].get("evidence_chain_score_1_10") or 5))
    b_ev = _avg(bad, lambda x: float(x["vlm"].get("evidence_chain_score_1_10") or 5))
    g_cheap = round(100.0 * sum(1 for x in good if x["vlm"].get("has_cheap_overlay_or_split_border")) / max(1, len(good)), 1)
    b_cheap = round(100.0 * sum(1 for x in bad if x["vlm"].get("has_cheap_overlay_or_split_border")) / max(1, len(bad)), 1)

    return {
        "good_count": len(good),
        "bad_count": len(bad),
        "good_median_roi": g_roi,
        "bad_median_roi": b_roi,
        "roi_gap_x": round(g_roi / max(0.05, b_roi), 1),
        "good_median_orders": g_ord,
        "bad_median_orders": b_ord,
        "orders_gap_x": round(g_ord / max(0.1, b_ord), 1),
        "good_avg_shot_s": g_shot,
        "bad_avg_shot_s": b_shot,
        "good_avg_dur_s": g_dur,
        "bad_avg_dur_s": b_dur,
        "good_evidence_score": g_ev,
        "bad_evidence_score": b_ev,
        "good_cheap_overlay_pct": g_cheap,
        "bad_cheap_overlay_pct": b_cheap,
    }


def synthesize_contrastive_report_vlm(
    sku: str,
    product_name: str,
    good_items: list[dict[str, Any]],
    bad_items: list[dict[str, Any]],
    stats: dict[str, Any],
    tag_matrix: dict[str, Any],
    first3_collage: Path,
    last3_collage: Path,
    slicer_mod: Any,
    vcfg: dict[str, Any],
) -> dict[str, Any]:
    """Stage 3: Cross-video Good-vs-Bad Master Synthesis (Guangyu x Zheng Zhentao Iron Laws + 5-Slot Template)."""
    compact_rows = []
    for grp_prefix, arr in (("G", good_items), ("B", bad_items)):
        for idx, it in enumerate(arr, 1):
            v = it["vlm"]
            compact_rows.append({
                "code": f"{grp_prefix}{idx}",
                "group": it["group"],
                "label": it["label"],
                "roi": it.get("roi", 0),
                "orders": it.get("orders", 0),
                "cost_vnd": it.get("cost_vnd", 0),
                "play_2s_pct": it.get("play_2s_pct", 0),
                "cvr_pct": it.get("cvr_pct", 0),
                "duration_s": it["eng"]["duration_s"],
                "shot_count": it["eng"]["shot_count"],
                "avg_shot_s": it["eng"]["avg_shot_s"],
                "hook_tag": v.get("hook_tag"),
                "visual_proof_tag": v.get("visual_proof_tag"),
                "ending_cta_tag": v.get("ending_cta_tag"),
                "first_3s_execution": v.get("first_3s_execution"),
                "numeric_hook_style": v.get("numeric_hook_style"),
                "has_cheap_overlay_or_split_border": v.get("has_cheap_overlay_or_split_border"),
                "evidence_chain_score": v.get("evidence_chain_score_1_10"),
                "strengths": v.get("visual_strengths_zh"),
                "flaws": v.get("visual_fatal_flaws_zh"),
            })

    prompt = f"""你是光羽×郑镇涛方法论的 AI 首席短视频商业复盘导演，现在为 TikTok Shop 越南本土店【Kim Cát Tâm Điện】的【{product_name} ({sku})】做【好组 TOP vs 差组 BOTTOM 跨视频逐帧对比复盘】！

图1是【好组(绿框G1-G4) vs 差组(红框B1-B4) 前3秒画面直出对比图】，图2是【好组 vs 差组 尾3秒收口对比图】。
硬数据统计总览：
{json.dumps(stats, ensure_ascii=False, indent=2)}

逐条样本全量打标与指标：
{json.dumps(compact_rows, ensure_ascii=False, indent=2)}

封闭标签交叉聚合矩阵：
{json.dumps(tag_matrix, ensure_ascii=False, indent=2)}

请用最毒辣、反常识、可落地执行的商业洞察（像郑镇涛那份 417 倍复盘报告一样，直戳“为什么差组 AI 自评 94 分却 0 单 / 低 ROI，而好组自然大爆”的真正视觉与证据链本质！），只返回合法 JSON：
{{
  "one_line_verdict_zh": "一句话生死线结论（指出真正拉开好差组差距的2个最致命执行维度，明确否定表面伪归因）",
  "core_gap_explanation_zh": "80-150字深度归因，结合均镜时长、前3秒真实感、分屏/边框廉价感、证据链连续性、结尾价格收口",
  "five_iron_laws": [
    {{
      "law_no": 1,
      "title_zh": "铁律标题（如：前3秒必须用真实人手实拍脏污痛点，彻底清掉强行分屏与廉价边框）",
      "metric_proof_zh": "来自本批样本的量化证据（好组占比/均值 vs 差组占比/均值）",
      "good_example_zh": "好例 Gx：具体画面细节与为什么赢",
      "bad_example_zh": "差例 Bx：具体画面细节与为什么扑街"
    }}
  ],
  "golden_5_slot_template": [
    {{
      "slot": "0-3s 钩子抓人",
      "task_zh": "固定核心任务",
      "visual_spec_zh": "画面与镜头拍摄/AI生成硬标准（含均镜节奏建议）",
      "vn_script_pattern": "地道越南语口播模板（带中文译文）",
      "forbidden_zh": "本段绝对禁区"
    }}
  ],
  "new_penalty_rules_for_07b": [
    "3-4条直接写给 07b AI 审计官的刚性扣分/一票否决规则（前缀带 [WF28好差复盘]，专门拦截会骗过AI打94分却实盘0单的假高分视频！）"
  ],
  "new_winner_patterns_for_07b": [
    "2-3条好组验证过的赢家结构规律（前缀带 [WF28好差复盘]）"
  ],
  "wf26_shot_directives_zh": [
    "2-3条给 WF26 MuseCanvas 3-Lock 免费镜头厂 / WF27 产线的下一步新镜头生产指令（具体到构图、真实感、不要分屏白线等）"
  ]
}}
要求：five_iron_laws 恰好 5 条；golden_5_slot_template 恰好 5 格（0-3s / 3-6s / 6-11s / 11-16s / 16-20s）。"""

    b64_list = [
        slicer_mod.img_to_b64(Image.open(first3_collage).convert("RGB"), 1024, 82),
        slicer_mod.img_to_b64(Image.open(last3_collage).convert("RGB"), 1024, 82),
    ]
    parsed, usage = slicer_mod._call_vlm_json(prompt, b64_list, vcfg, timeout=90)
    parsed["_usage"] = usage
    return parsed


def auto_discover_sku_groups(sku: str, max_good: int = 6, max_bad: int = 6) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    """Stage 1: Auto-bind real shop affiliate winners (GOOD) vs real low-ROI AI boost videos (BAD)."""
    sku_dir = PRODUCTS_DIR / sku
    prof_p = sku_dir / "profile.json"
    prof = json.loads(prof_p.read_text(encoding="utf-8")) if prof_p.exists() else {}
    product_name = prof.get("product_name_zh") or sku

    good: list[dict[str, Any]] = []
    bad: list[dict[str, Any]] = []
    seen_paths: set[str] = set()

    # 1) Load affiliate winners manifest
    aff_manifest = sku_dir / "aff_winners" / "winners_manifest.json"
    if aff_manifest.exists():
        rows = json.loads(aff_manifest.read_text(encoding="utf-8"))
        rows.sort(key=lambda x: (float(x.get("roi") or 0), int(x.get("orders") or 0)), reverse=True)
        for r in rows:
            fp = Path(str(r.get("file") or ""))
            if not fp.exists():
                fp = sku_dir / "aff_winners" / f"aff_winner_{r.get('item_id')}.mp4"
            if fp.exists() and str(fp) not in seen_paths:
                seen_paths.add(str(fp))
                good.append({
                    "group": "GOOD",
                    "label": f"达人@{r.get('author','aff')}_{str(r.get('item_id',''))[-5:]}",
                    "file": str(fp),
                    "roi": float(r.get("roi") or 0),
                    "orders": int(r.get("orders") or 0),
                    "cost_vnd": float(r.get("cost_vnd") or 0),
                    "gmv_vnd": float(r.get("rev_vnd") or 0),
                    "play_2s_pct": float(r.get("play_2s_rate") or 0),
                    "cvr_pct": float(r.get("cvr_pct") or 0),
                    "caption": str(r.get("title") or ""),
                    "source": "affiliate_winner",
                })

    # 2) Load real GMV Max boost feedback JSONs matching this SKU
    sku_key = sku.split("_")[0].lower()  # e.g. dishcloth
    boost_candidates: list[dict[str, Any]] = []
    for jp in sorted(CONFIG_DIR.glob("*boost_feedback_latest.json")):
        if sku_key not in jp.name.lower():
            continue
        try:
            d = json.loads(jp.read_text(encoding="utf-8"))
        except Exception:
            continue
        for v in (d.get("videos") or []):
            fname = str(v.get("file") or "")
            if not fname:
                continue
            # Search inside sku_dir
            matches = list(sku_dir.rglob(fname))
            if not matches:
                continue
            fp = matches[0]
            if str(fp) in seen_paths:
                continue
            cost = float(v.get("cost_vnd") or 0)
            if cost < 5000:
                continue
            seen_paths.add(str(fp))
            boost_candidates.append({
                "group": "BAD",
                "label": f"AI_{v.get('slot_id') or fp.stem[:20]}",
                "file": str(fp),
                "roi": float(v.get("roi") or 0),
                "orders": int(v.get("orders") or 0),
                "cost_vnd": cost,
                "gmv_vnd": float(v.get("gmv_vnd") or 0),
                "play_2s_pct": float(v.get("play_2s_pct") or 0),
                "cvr_pct": float(v.get("cvr_pct") or 0),
                "caption": f"{v.get('caption_vi','')} | {v.get('caption_zh','')}",
                "source": jp.name,
                "ai_score": v.get("ai_score"),
            })

    # Sort bad candidates by lowest ROI / highest wasted spend first!
    boost_candidates.sort(key=lambda x: (x["roi"], -x["cost_vnd"]))
    bad.extend(boost_candidates[:max_bad])
    good = good[:max_good]

    return product_name, good, bad


def load_custom_manifest(path: Path, max_good: int = 8, max_bad: int = 8) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    """Load custom JSON or CSV manifest with columns: file, group(GOOD/BAD), roi, orders, cost_vnd, play_2s_pct, cvr_pct, caption, label."""
    rows: list[dict[str, Any]] = []
    if path.suffix.lower() == ".json":
        raw = json.loads(path.read_text(encoding="utf-8"))
        rows = raw.get("videos") if isinstance(raw, dict) else raw
    else:
        with path.open("r", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
    good, bad = [], []
    for r in rows:
        fp = Path(str(r.get("file") or ""))
        if not fp.exists():
            continue
        grp = str(r.get("group") or "GOOD").upper()
        rec = {
            "group": "GOOD" if grp.startswith("G") else "BAD",
            "label": str(r.get("label") or fp.stem[:28]),
            "file": str(fp),
            "roi": float(r.get("roi") or 0),
            "orders": int(float(r.get("orders") or 0)),
            "cost_vnd": float(r.get("cost_vnd") or 0),
            "gmv_vnd": float(r.get("gmv_vnd") or 0),
            "play_2s_pct": float(r.get("play_2s_pct") or 0),
            "cvr_pct": float(r.get("cvr_pct") or 0),
            "caption": str(r.get("caption") or ""),
            "source": path.name,
        }
        (good if rec["group"] == "GOOD" else bad).append(rec)
    return path.stem, good[:max_good], bad[:max_bad]


def render_html_report(
    sku: str,
    product_name: str,
    stats: dict[str, Any],
    tag_matrix: dict[str, Any],
    synthesis: dict[str, Any],
    records: list[dict[str, Any]],
    first3_collage: Path,
    last3_collage: Path,
    out_html: Path,
) -> Path:
    """Render Guangyu-style self-contained dark/light executive HTML Contrastive Autopsy Report."""
    f3_uri = _img_to_data_uri(first3_collage, max_w=1180, quality=80)
    l3_uri = _img_to_data_uri(last3_collage, max_w=1180, quality=80)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    def esc(s: Any) -> str:
        return html.escape(str(s or ""))

    # Build Tag Matrix HTML cards
    dim_titles = {
        "hook_tag": "黄金3秒开头标签 × 实盘 ROI / 订单",
        "visual_proof_tag": "卖点可视化标签 × 实盘 ROI / 订单",
        "ending_cta_tag": "结尾收口标签 × 实盘 ROI / 订单",
        "duration_bucket": "视频时长分段 × 实盘 ROI / 订单",
    }
    tag_cards_html = []
    for dim, title in dim_titles.items():
        rows_html = []
        items = tag_matrix.get(dim) or []
        max_roi = max([x["avg_roi"] for x in items] + [1.0])
        for it in items:
            pct = min(100, int(100 * it["avg_roi"] / max_roi))
            bar_color = "#10b981" if it["avg_roi"] >= 1.8 else ("#f59e0b" if it["avg_roi"] >= 0.9 else "#ef4444")
            rows_html.append(
                f"""<div class="bar-row">
                  <div class="bar-lbl">{esc(it['tag'])} <span class="muted">({it['good_count']}好/{it['bad_count']}差)</span></div>
                  <div class="bar-track"><div class="bar-fill" style="width:{pct}%;background:{bar_color}"></div></div>
                  <div class="bar-val">ROI <b>{it['avg_roi']:.2f}</b> · {it['total_orders']}单</div>
                </div>"""
            )
        tag_cards_html.append(
            f"""<div class="card"><h3>{esc(title)}</h3>{''.join(rows_html)}</div>"""
        )

    # Build 5 Iron Laws HTML
    laws_html = []
    for law in (synthesis.get("five_iron_laws") or []):
        laws_html.append(
            f"""<div class="law-card">
              <div class="law-head">
                <span class="badge-law">铁律 {esc(law.get('law_no'))}</span>
                <b>{esc(law.get('title_zh'))}</b>
              </div>
              <div class="law-metric">量化实证：{esc(law.get('metric_proof_zh'))}</div>
              <div class="law-pair">
                <div class="box-good"><b>✅ 好组实证</b><p>{esc(law.get('good_example_zh'))}</p></div>
                <div class="box-bad"><b>❌ 差组反例</b><p>{esc(law.get('bad_example_zh'))}</p></div>
              </div>
            </div>"""
        )

    # Build 5-Slot Golden Storyboard Blueprint
    slots_html = []
    for sl in (synthesis.get("golden_5_slot_template") or []):
        slots_html.append(
            f"""<div class="slot-card">
              <div class="slot-time">{esc(sl.get('slot'))}</div>
              <div class="slot-task"><b>核心任务：</b>{esc(sl.get('task_zh'))}</div>
              <div class="slot-vis"><b>画面标准：</b>{esc(sl.get('visual_spec_zh'))}</div>
              <div class="slot-vn"><b>越语模板：</b>{esc(sl.get('vn_script_pattern'))}</div>
              <div class="slot-ban">🚫 {esc(sl.get('forbidden_zh'))}</div>
            </div>"""
        )

    # Build Per-Video Autopsy Table
    table_rows = []
    for idx, r in enumerate(records, 1):
        v = r["vlm"]
        e = r["eng"]
        cls = "pill-good" if r["group"] == "GOOD" else "pill-bad"
        table_rows.append(
            f"""<tr>
              <td><span class="{cls}">{esc(r['group'])}</span><br><b>{esc(r['label'])}</b></td>
              <td><b>{r.get('roi',0):.2f}</b><br><span class="muted">{r.get('orders',0)}单 · {int(r.get('cost_vnd',0)):,}₫</span></td>
              <td>2s: {r.get('play_2s_pct',0):.1f}%<br>CVR: {r.get('cvr_pct',0):.1f}%</td>
              <td>{e['duration_s']:.1f}s / {e['shot_count']}镜<br><b>均镜 {e['avg_shot_s']}s</b></td>
              <td><span class="tag-chip">{esc(v.get('hook_tag'))}</span><br><span class="tag-chip2">{esc(v.get('visual_proof_tag'))}</span><br><span class="tag-chip3">{esc(v.get('ending_cta_tag'))}</span></td>
              <td>证据链 <b>{v.get('evidence_chain_score_1_10',0)}/10</b><br>{esc(v.get('first_3s_execution'))}<br><span class="muted">{esc(v.get('rhythm_diagnosis_zh'))}</span></td>
              <td><span class="good-txt">✓ {esc('；'.join(v.get('visual_strengths_zh') or []))}</span><br><span class="bad-txt">✗ {esc('；'.join(v.get('visual_fatal_flaws_zh') or []))}</span></td>
            </tr>"""
        )

    rules_pen = "".join(f"<li>{esc(x)}</li>" for x in (synthesis.get("new_penalty_rules_for_07b") or []))
    rules_win = "".join(f"<li>{esc(x)}</li>" for x in (synthesis.get("new_winner_patterns_for_07b") or []))
    wf26_dirs = "".join(f"<li>{esc(x)}</li>" for x in (synthesis.get("wf26_shot_directives_zh") or []))

    doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>{esc(product_name)} | WF28 短视频好差对比复盘报告</title>
<style>
  body {{ font-family: "Microsoft YaHei", -apple-system, sans-serif; background:#f3f6f9; color:#111827; margin:0; padding:24px; }}
  .wrap {{ max-width:1320px; margin:0 auto; }}
  .hero {{ background:linear-gradient(135deg,#0f4c45,#0b2f3a); color:#fff; border-radius:16px; padding:28px 32px; margin-bottom:20px; }}
  .hero h1 {{ margin:0 0 8px; font-size:26px; }}
  .hero .sub {{ opacity:.88; font-size:14px; }}
  .pill-row {{ margin-top:14px; display:flex; flex-wrap:wrap; gap:10px; }}
  .hero-pill {{ background:rgba(255,255,255,.14); padding:6px 14px; border-radius:999px; font-size:13px; }}
  .verdict {{ background:#fffbeb; border-left:5px solid #f59e0b; border-radius:12px; padding:18px 22px; margin-bottom:20px; }}
  .verdict h2 {{ margin:0 0 8px; color:#92400e; font-size:18px; }}
  .kpi-grid {{ display:grid; grid-template-columns:repeat(4,1fr); gap:14px; margin-bottom:20px; }}
  .kpi {{ background:#fff; border-radius:12px; padding:16px 18px; box-shadow:0 2px 10px rgba(0,0,0,.05); }}
  .kpi .num {{ font-size:28px; font-weight:800; color:#0f766e; }}
  .kpi .num.red {{ color:#dc2626; }}
  .kpi .lbl {{ font-size:13px; color:#4b5563; margin-top:4px; }}
  .section-title {{ font-size:20px; font-weight:800; border-left:5px solid #0f766e; padding-left:12px; margin:26px 0 14px; }}
  .grid-2 {{ display:grid; grid-template-columns:1fr 1fr; gap:16px; }}
  .card {{ background:#fff; border-radius:12px; padding:18px; box-shadow:0 2px 10px rgba(0,0,0,.05); margin-bottom:16px; }}
  .card h3 {{ margin:0 0 12px; font-size:15px; color:#1f2937; }}
  .bar-row {{ display:grid; grid-template-columns:180px 1fr 150px; align-items:center; gap:10px; margin-bottom:8px; font-size:13px; }}
  .bar-track {{ background:#e5e7eb; height:12px; border-radius:6px; overflow:hidden; }}
  .bar-fill {{ height:100%; border-radius:6px; }}
  .bar-val {{ text-align:right; font-size:12px; }}
  .collage {{ width:100%; border-radius:10px; border:1px solid #d1d5db; }}
  .law-card {{ background:#fff; border-radius:12px; padding:18px; margin-bottom:14px; box-shadow:0 2px 10px rgba(0,0,0,.05); }}
  .law-head {{ font-size:16px; margin-bottom:8px; }}
  .badge-law {{ background:#0f766e; color:#fff; padding:3px 10px; border-radius:6px; font-size:12px; margin-right:8px; }}
  .law-metric {{ font-size:13px; color:#374151; margin-bottom:10px; }}
  .law-pair {{ display:grid; grid-template-columns:1fr 1fr; gap:12px; }}
  .box-good {{ background:#ecfdf5; border:1px solid #a7f3d0; border-radius:8px; padding:10px 12px; font-size:13px; }}
  .box-bad {{ background:#fef2f2; border:1px solid #fecaca; border-radius:8px; padding:10px 12px; font-size:13px; }}
  .box-good p, .box-bad p {{ margin:4px 0 0; }}
  .slot-grid {{ display:grid; grid-template-columns:repeat(5,1fr); gap:12px; }}
  .slot-card {{ background:#fff; border-top:4px solid #0f766e; border-radius:10px; padding:12px; font-size:12.5px; box-shadow:0 2px 8px rgba(0,0,0,.05); }}
  .slot-time {{ font-weight:800; color:#0f766e; font-size:14px; margin-bottom:6px; }}
  .slot-task, .slot-vis, .slot-vn {{ margin-bottom:6px; line-height:1.45; }}
  .slot-ban {{ color:#b91c1c; background:#fef2f2; padding:5px 7px; border-radius:6px; font-size:12px; }}
  table {{ width:100%; border-collapse:collapse; background:#fff; border-radius:12px; overflow:hidden; font-size:12.5px; box-shadow:0 2px 10px rgba(0,0,0,.05); }}
  th {{ background:#1f2937; color:#fff; text-align:left; padding:10px; }}
  td {{ border-bottom:1px solid #e5e7eb; padding:10px; vertical-align:top; }}
  .pill-good {{ background:#10b981; color:#fff; padding:2px 7px; border-radius:4px; font-size:11px; }}
  .pill-bad {{ background:#ef4444; color:#fff; padding:2px 7px; border-radius:4px; font-size:11px; }}
  .tag-chip {{ display:inline-block; background:#dbeafe; color:#1e40af; padding:2px 6px; border-radius:4px; margin-bottom:3px; }}
  .tag-chip2 {{ display:inline-block; background:#dcfce7; color:#166534; padding:2px 6px; border-radius:4px; margin-bottom:3px; }}
  .tag-chip3 {{ display:inline-block; background:#fef3c7; color:#92400e; padding:2px 6px; border-radius:4px; }}
  .muted {{ color:#6b7280; font-size:11.5px; }}
  .good-txt {{ color:#047857; }}
  .bad-txt {{ color:#b91c1c; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hero">
    <h1>{esc(product_name)} | 短视频好差组逐帧对比复盘报告 (WF28)</h1>
    <div class="sub">Kim Cát Tâm Điện 真实实盘数据 · 逐秒抽帧 + FFmpeg 镜头均镜检测 + 封闭4维打标 + 像素级好差对照 · 生成时间：{now_str}</div>
    <div class="pill-row">
      <span class="hero-pill">SKU: {esc(sku)}</span>
      <span class="hero-pill">好组 TOP {stats['good_count']}（中位 ROI {stats['good_median_roi']:.2f}）</span>
      <span class="hero-pill">差组 BOTTOM {stats['bad_count']}（中位 ROI {stats['bad_median_roi']:.2f}）</span>
      <span class="hero-pill">好组均镜 {stats['good_avg_shot_s']}s vs 差组均镜 {stats['bad_avg_shot_s']}s</span>
    </div>
  </div>

  <div class="verdict">
    <h2>一、一句话生死线结论</h2>
    <p style="font-size:16px;font-weight:700;margin:0 0 8px;">{esc(synthesis.get('one_line_verdict_zh'))}</p>
    <p style="margin:0;color:#374151;line-height:1.6;">{esc(synthesis.get('core_gap_explanation_zh'))}</p>
  </div>

  <div class="kpi-grid">
    <div class="kpi"><div class="num">{stats['roi_gap_x']}x</div><div class="lbl">中位 ROI 差距（好组 {stats['good_median_roi']:.2f} vs 差组 {stats['bad_median_roi']:.2f}）</div></div>
    <div class="kpi"><div class="num">{stats['orders_gap_x']}x</div><div class="lbl">中位订单差距（好组 {stats['good_median_orders']}单 vs 差组 {stats['bad_median_orders']}单）</div></div>
    <div class="kpi"><div class="num">{stats['good_avg_shot_s']}s vs {stats['bad_avg_shot_s']}s</div><div class="lbl">平均单镜时长（好组 vs 差组）</div></div>
    <div class="kpi"><div class="num red">{stats['bad_cheap_overlay_pct']}% vs {stats['good_cheap_overlay_pct']}%</div><div class="lbl">廉价贴片/生硬分屏占比（差组 vs 好组）</div></div>
  </div>

  <div class="section-title">二、前3秒 &amp; 尾3秒 真实画面红绿对照</div>
  <div class="card">
    <h3>开头前 3 秒（0.2s / 1.0s / 2.0s / 3.0s）绿=好组 vs 红=差组</h3>
    <img class="collage" src="{f3_uri}" alt="First 3s contrast">
  </div>
  <div class="card">
    <h3>结尾后 3 秒收口对照（绿=好组 vs 红=差组）</h3>
    <img class="collage" src="{l3_uri}" alt="Last 3s contrast">
  </div>

  <div class="section-title">三、封闭4维标签 × 实盘 ROI 交叉聚合看板</div>
  <div class="grid-2">{''.join(tag_cards_html)}</div>

  <div class="section-title">四、五条可直接照做的爆款铁律</div>
  {''.join(laws_html)}

  <div class="section-title">五、可复制模板：越南 TikTok 5 格黄金分镜结构（15–22s）</div>
  <div class="slot-grid">{''.join(slots_html)}</div>

  <div class="section-title">六、自动反哺：07b 审计官新规则 &amp; WF26 镜头厂指令</div>
  <div class="grid-2">
    <div class="card">
      <h3>🛡️ 注入 07b 审计官（拦截假高分）</h3>
      <p><b>新增刚性扣分项：</b></p><ul>{rules_pen}</ul>
      <p><b>新增赢家结构：</b></p><ul>{rules_win}</ul>
    </div>
    <div class="card">
      <h3>🎬 下一步 WF26 / WF27 镜头生产指令</h3>
      <ul>{wf26_dirs}</ul>
    </div>
  </div>

  <div class="section-title">七、全量单条视频深拆明细表</div>
  <table>
    <thead><tr><th>分组 / 视频</th><th>ROI / 订单</th><th>2s / CVR</th><th>时长 / 均镜</th><th>封闭标签</th><th>证据链诊断</th><th>画面优缺点</th></tr></thead>
    <tbody>{''.join(table_rows)}</tbody>
  </table>
</div>
</body>
</html>"""
    out_html.write_text(doc, encoding="utf-8")
    return out_html


def sync_learned_rules(sku: str, synthesis: dict[str, Any]) -> Path | None:
    """Write WF28 learned penalty & winner rules directly into `config/auditor_rules/learned_rules_<category>.json`."""
    try:
        aud = _load_mod("auditor_v2_wf28", ENGINE_DIR / "07b_funnel_director_auditor.py")
        category, _ = aud.resolve_category_rulepack(sku)
    except Exception:
        category = "kitchen_cleaning"
    lr_path = RULES_DIR / f"learned_rules_{category}.json"
    data = {"category": category, "updated_at": "", "penalty_rules": [], "winner_patterns": []}
    if lr_path.exists():
        try:
            data = json.loads(lr_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    pen = list(data.get("penalty_rules") or [])
    win = list(data.get("winner_patterns") or [])
    for r in (synthesis.get("new_penalty_rules_for_07b") or []):
        r = str(r).strip()
        if r and r not in pen:
            pen.append(r)
    for w in (synthesis.get("new_winner_patterns_for_07b") or []):
        w = str(w).strip()
        if w and w not in win:
            win.append(w)
    data["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data["penalty_rules"] = pen[-16:]
    data["winner_patterns"] = win[-12:]
    lr_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return lr_path


def extract_sku_bundle(
    sku: str,
    manifest: Path | None = None,
    max_good: int = 6,
    max_bad: int = 6,
    use_asr: bool = False,
) -> dict[str, Any]:
    """
    Stage 1 + Stage 2A (100% Local Zero-API-Cost):
    Binds real business metrics to MP4s, measures FFmpeg scene cuts & avg_shot_s,
    opening motion, and builds per-video storyboards + Green(GOOD) vs Red(BAD) First-3s / Last-3s collages.
    """
    t0 = time.time()
    if manifest:
        product_name, good_list, bad_list = load_custom_manifest(manifest, max_good=max_good, max_bad=max_bad)
    else:
        product_name, good_list, bad_list = auto_discover_sku_groups(sku, max_good=max_good, max_bad=max_bad)

    if not good_list or not bad_list:
        raise RuntimeError(f"Need both GOOD ({len(good_list)}) and BAD ({len(bad_list)}) videos for contrastive autopsy!")

    out_root = PRODUCTS_DIR / sku / "viral_autopsy"
    frames_dir = out_root / "frames"
    out_root.mkdir(parents=True, exist_ok=True)

    print(f"[WF28-EXTRACT] {product_name} ({sku}): GOOD={len(good_list)} vs BAD={len(bad_list)} (100% local FFmpeg)", flush=True)
    extracted: list[dict[str, Any]] = []
    for idx, item in enumerate(good_list + bad_list, 1):
        mp4 = Path(item["file"])
        dur = max(1.0, probe_video_duration(mp4))
        cuts, avg_shot_s = detect_scene_cuts(mp4)
        motion = measure_opening_motion(mp4)
        asr_txt = transcribe_asr_local(mp4) if use_asr else ""
        eng = {
            "duration_s": round(dur, 1),
            "shot_count": len(cuts) + 1,
            "cut_timestamps": cuts[:30],
            "avg_shot_s": avg_shot_s,
            "duration_bucket": duration_to_bucket(dur),
            **motion,
            "asr_text": asr_txt,
        }
        tag = f"{item['group'].lower()}_{idx:02d}_{re.sub(r'[^a-zA-Z0-9]+', '_', mp4.stem)[:24]}"
        sheets = build_video_visual_sheets(mp4, dur, frames_dir, tag)
        code = f"{'G' if item['group'] == 'GOOD' else 'B'}{sum(1 for x in extracted if x['group'] == item['group']) + 1}"
        print(
            f"  [{idx}/{len(good_list)+len(bad_list)}] {code} {item['label']} | {dur:.1f}s | {eng['shot_count']}镜(均镜{avg_shot_s}s) | 动势={motion['open_motion_0_1s']} | ROI={item.get('roi',0):.2f} | {item.get('orders',0)}单",
            flush=True,
        )
        extracted.append({**item, "code": code, "eng": eng, "sheets": {k: str(v) for k, v in sheets.items()}})

    good_done = [x for x in extracted if x["group"] == "GOOD"]
    bad_done = [x for x in extracted if x["group"] == "BAD"]
    f3_collage = build_contrast_collage(good_done, bad_done, "first3_strip", out_root / "contrast_first3s.jpg", "FIRST 3 SECONDS (0.2s / 1s / 2s / 3s)")
    l3_collage = build_contrast_collage(good_done, bad_done, "last3_strip", out_root / "contrast_last3s.jpg", "LAST 3 SECONDS (CTA CLOSE)")
    full_good_collage = build_contrast_collage(good_done[:4], bad_done[:4], "full_sheet", out_root / "contrast_full_top4.jpg", "FULL 16-FRAME STORYBOARD (TOP 4 vs BOTTOM 4)")

    bundle = {
        "sku": sku,
        "product_name": product_name,
        "extracted_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_s": round(time.time() - t0, 1),
        "good_count": len(good_done),
        "bad_count": len(bad_done),
        "collages": {
            "first3s": str(f3_collage),
            "last3s": str(l3_collage),
            "full_top4": str(full_good_collage),
        },
        "videos": extracted,
    }
    bundle_p = out_root / "autopsy_extracted.json"
    bundle_p.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[WF28-EXTRACT] DONE in {bundle['elapsed_s']}s -> {bundle_p}", flush=True)
    return bundle


def render_from_analysis(sku: str, analysis_path: Path, sync_rules: bool = True) -> dict[str, Any]:
    """
    Stage 3 (Zero-API-Cost Renderer):
    Combines local `autopsy_extracted.json` + Agent/VLM `analysis.json` -> HTML report + JSON + 07b learned_rules sync.
    """
    out_root = PRODUCTS_DIR / sku / "viral_autopsy"
    bundle = json.loads((out_root / "autopsy_extracted.json").read_text(encoding="utf-8"))
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))

    vlm_by_code = {str(x.get("code")): x for x in (analysis.get("per_video") or [])}
    analyzed: list[dict[str, Any]] = []
    for item in bundle["videos"]:
        v = dict(vlm_by_code.get(item["code"]) or {})
        for key in ("hook_tag", "visual_proof_tag", "ending_cta_tag"):
            if v.get(key) not in CLOSED_TAXONOMY[key]:
                v[key] = CLOSED_TAXONOMY[key][0]
        v["duration_bucket"] = item["eng"].get("duration_bucket") or duration_to_bucket(item["eng"]["duration_s"])
        analyzed.append({**item, "vlm": v})

    good_done = [x for x in analyzed if x["group"] == "GOOD"]
    bad_done = [x for x in analyzed if x["group"] == "BAD"]
    stats = compute_group_stats(good_done, bad_done)
    tag_matrix = compute_tag_matrix(analyzed)
    synthesis = analysis.get("synthesis") or {}

    f3_collage = Path(bundle["collages"]["first3s"])
    l3_collage = Path(bundle["collages"]["last3s"])
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    html_latest = out_root / "autopsy_report_latest.html"
    html_dated = out_root / f"autopsy_report_{stamp}.html"
    render_html_report(sku, bundle["product_name"], stats, tag_matrix, synthesis, analyzed, f3_collage, l3_collage, html_latest)
    shutil.copy2(html_latest, html_dated)

    synced_rules_path = sync_learned_rules(sku, synthesis) if sync_rules else None
    payload = {
        "sku": sku,
        "product_name": bundle["product_name"],
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "stats": stats,
        "tag_matrix": tag_matrix,
        "synthesis": synthesis,
        "videos": analyzed,
        "html_report": str(html_latest),
        "synced_rules_path": str(synced_rules_path) if synced_rules_path else None,
    }
    json_latest = out_root / "autopsy_data_latest.json"
    json_latest.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[WF28-RENDER] DONE!", flush=True)
    print(f"  HTML Report: {html_latest}", flush=True)
    print(f"  JSON Data:   {json_latest}", flush=True)
    if synced_rules_path:
        print(f"  07b Synced:  {synced_rules_path}", flush=True)
    return payload


def run_good_vs_bad(
    sku: str,
    manifest: Path | None = None,
    max_good: int = 4,
    max_bad: int = 4,
    use_asr: bool = False,
    sync_rules: bool = True,
) -> dict[str, Any]:
    t0 = time.time()
    bundle = extract_sku_bundle(sku, manifest=manifest, max_good=max_good, max_bad=max_bad, use_asr=use_asr)
    slicer = _get_slicer()
    vcfg = slicer.load_vision_config()
    product_name = bundle["product_name"]
    out_root = PRODUCTS_DIR / sku / "viral_autopsy"

    analyzed: list[dict[str, Any]] = []
    for idx, item in enumerate(bundle["videos"], 1):
        sheets = {k: Path(v) for k, v in item["sheets"].items()}
        print(f"  [VLM {idx}/{len(bundle['videos'])}] {item['code']} {item['label']}...", flush=True)
        try:
            vlm = analyze_single_video_vlm(item, sheets, item["eng"], slicer, vcfg, product_name)
        except Exception as exc:
            print(f"[WF28] External VLM unavailable ({exc}); local frames & collages are ALREADY saved at {out_root / 'autopsy_extracted.json'}! Run Agent visual review + `--stage render` at $0 API cost.", flush=True)
            return bundle
        analyzed.append({**item, "vlm": vlm})

    good_done = [x for x in analyzed if x["group"] == "GOOD"]
    bad_done = [x for x in analyzed if x["group"] == "BAD"]
    stats = compute_group_stats(good_done, bad_done)
    tag_matrix = compute_tag_matrix(analyzed)

    f3_collage = Path(bundle["collages"]["first3s"])
    l3_collage = Path(bundle["collages"]["last3s"])
    synthesis = synthesize_contrastive_report_vlm(
        sku, product_name, good_done, bad_done, stats, tag_matrix, f3_collage, l3_collage, slicer, vcfg
    )

    analysis_p = out_root / "autopsy_analysis_vlm.json"
    analysis_p.write_text(
        json.dumps(
            {"per_video": [{"code": x["code"], **x["vlm"]} for x in analyzed], "synthesis": synthesis},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    res = render_from_analysis(sku, analysis_p, sync_rules=sync_rules)
    res["elapsed_s"] = round(time.time() - t0, 1)
    return res


def run_pair_diff(sku: str, orig_mp4: Path, clone_mp4: Path) -> dict[str, Any]:
    """Side-by-side Original Viral Video vs Cloned AI Video pixel-level diagnostic (Guangyu 03:32 table)."""
    slicer = _get_slicer()
    vcfg = slicer.load_vision_config()
    out_root = PRODUCTS_DIR / sku / "viral_autopsy" / "pair_diff"
    out_root.mkdir(parents=True, exist_ok=True)

    items = []
    for grp, mp4 in (("ORIG_VIRAL", orig_mp4), ("AI_CLONE", clone_mp4)):
        dur = max(1.0, probe_video_duration(mp4))
        cuts, avg_shot = detect_scene_cuts(mp4)
        sheets = build_video_visual_sheets(mp4, dur, out_root, grp.lower())
        items.append({"group": grp, "file": str(mp4), "dur": round(dur, 1), "shots": len(cuts) + 1, "avg_shot_s": avg_shot, "sheets": sheets})

    prompt = f"""你是电商爆款视频复刻质检官（光羽×郑镇涛“原视频 vs 复刻片”差异诊断）。
图1=原爆款16帧分镜，图2=原爆款前3秒条；图3=AI复刻片16帧分镜，图4=AI复刻片前3秒条。
硬数据：原爆款 {items[0]['dur']}s / {items[0]['shots']}镜 / 均镜{items[0]['avg_shot_s']}s；复刻片 {items[1]['dur']}s / {items[1]['shots']}镜 / 均镜{items[1]['avg_shot_s']}s。
请逐秒挑出复刻片相比原爆款掉粉/掉转化的真实画面差距，只返回 JSON：
{{
  "similarity_score_0_100": 整数,
  "biggest_gap_zh": "一句话点出复刻片没原片爆的最大死穴",
  "diffs": [
    {{"segment": "0-3s开头|中段实证|尾段收口|节奏均镜", "orig_zh": "原片做法", "clone_zh": "复刻片问题", "fix_action_zh": "可执行修改指令"}}
  ]
}}"""
    b64s = [
        slicer.img_to_b64(Image.open(items[0]["sheets"]["full_sheet"]).convert("RGB"), 760, 80),
        slicer.img_to_b64(Image.open(items[0]["sheets"]["first3_strip"]).convert("RGB"), 640, 82),
        slicer.img_to_b64(Image.open(items[1]["sheets"]["full_sheet"]).convert("RGB"), 760, 80),
        slicer.img_to_b64(Image.open(items[1]["sheets"]["first3_strip"]).convert("RGB"), 640, 82),
    ]
    res, _ = slicer._call_vlm_json(prompt, b64s, vcfg, timeout=75)
    out_p = out_root / f"pair_diff_{datetime.now().strftime('%Y%m%d_%H%M')}.json"
    out_p.write_text(json.dumps({"orig": str(orig_mp4), "clone": str(clone_mp4), "metrics": [{k: v for k, v in x.items() if k != "sheets"} for x in items], "diagnosis": res}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
    return res


def _parse_human_num(v: Any) -> float:
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v or "").strip().replace(",", "").replace("₫", "").replace("đ", "").replace("$", "").replace("¥", "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*(万|亿|w|k|m|b)?", s, re.I)
    if not m:
        return 0.0
    val = float(m.group(1))
    unit = (m.group(2) or "").lower()
    mult = {"k": 1e3, "w": 1e4, "万": 1e4, "m": 1e6, "亿": 1e8, "b": 1e9}.get(unit, 1.0)
    return round(val * mult, 2)


def download_tiktok_no_watermark(video_url_or_id: str, dst_mp4: Path) -> bool:
    """Download watermark-free TikTok video via tikwm API (fallback: yt-dlp)."""
    if dst_mp4.exists() and dst_mp4.stat().st_size > 80_000:
        return True
    dst_mp4.parent.mkdir(parents=True, exist_ok=True)
    url = video_url_or_id.strip()
    if re.fullmatch(r"\d{15,22}", url):
        url = f"https://www.tiktok.com/@tiktok/video/{url}"

    # Method 1: tikwm public API
    try:
        import urllib.parse
        import urllib.request

        api = f"https://www.tikwm.com/api/?url={urllib.parse.quote(url, safe='')}"
        req = urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            j = json.loads(r.read().decode("utf-8", errors="replace"))
        play = ((j.get("data") or {}).get("play")) or ((j.get("data") or {}).get("hdplay")) or ""
        if play:
            if play.startswith("/"):
                play = "https://www.tikwm.com" + play
            req2 = urllib.request.Request(play, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req2, timeout=35) as r2:
                data = r2.read()
            if len(data) > 80_000:
                dst_mp4.write_bytes(data)
                return True
    except Exception:
        pass

    # Method 2: yt-dlp fallback
    ytdlp = shutil.which("yt-dlp")
    if ytdlp:
        try:
            subprocess.run(
                [ytdlp, "--no-warnings", "-f", "mp4/best", "-o", str(dst_mp4), url],
                capture_output=True,
                timeout=45,
                creationflags=_NOWIN,
            )
            if dst_mp4.exists() and dst_mp4.stat().st_size > 80_000:
                return True
        except Exception:
            pass
    return False


def import_fastmoss_competitor_videos(sku: str, fastmoss_json: Path, max_good: int = 12, max_bad: int = 10) -> Path:
    """
    Download real competitor TOP vs BOTTOM TikTok videos collected from FastMoss Pro,
    and build a WF28-ready `fastmoss_manifest.json` for large-sample category autopsy!
    """
    raw = json.loads(fastmoss_json.read_text(encoding="utf-8"))
    top_rows = (raw.get("top_videos") or [])[:max_good]
    bot_rows = (raw.get("bottom_videos") or [])[:max_bad]

    dl_dir = PRODUCTS_DIR / sku / "viral_autopsy" / "competitor_videos"
    dl_dir.mkdir(parents=True, exist_ok=True)
    manifest_rows: list[dict[str, Any]] = []

    print(f"[WF28-FASTMOSS] Importing {len(top_rows)} TOP + {len(bot_rows)} BOTTOM competitor videos for {sku}...", flush=True)
    for grp, rows in (("GOOD", top_rows), ("BAD", bot_rows)):
        for idx, r in enumerate(rows, 1):
            vid = str(r.get("video_id") or "").strip()
            turl = str(r.get("tiktok_url") or "").strip()
            if not vid and turl:
                m = re.search(r"/video/(\d{15,22})", turl)
                if m:
                    vid = m.group(1)
            target = turl if "tiktok.com" in turl else vid
            if not target:
                continue
            safe_id = vid or f"{grp.lower()}_{idx:02d}"
            mp4 = dl_dir / f"fm_{grp.lower()}_{safe_id}.mp4"
            ok = download_tiktok_no_watermark(target, mp4)
            sales = _parse_human_num(r.get("sales"))
            views = _parse_human_num(r.get("views"))
            gmv = _parse_human_num(r.get("gmv"))
            gpm = round(gmv / max(1.0, views / 1000.0), 1) if views > 0 and gmv > 0 else 0.0
            print(f"  [{grp} {idx:02d}] id={safe_id} | sales={sales} | views={views} -> {'OK' if ok else 'SKIP'}", flush=True)
            if ok:
                manifest_rows.append({
                    "group": grp,
                    "label": f"竞品@{str(r.get('author') or 'creator')[:14]}_{safe_id[-5:]}",
                    "file": str(mp4),
                    "roi": round(min(9.9, max(0.0, (sales / max(1.0, views / 1000.0)) * 2.0)), 2) if views > 0 else (3.0 if grp == "GOOD" else 0.1),
                    "orders": int(sales),
                    "cost_vnd": 0,
                    "gmv_vnd": gmv,
                    "views": int(views),
                    "gpm": gpm,
                    "play_2s_pct": 0.0,
                    "cvr_pct": round(100.0 * sales / max(1.0, views), 3) if views > 0 else 0.0,
                    "caption": str(r.get("title") or ""),
                })
            time.sleep(0.4)

    out_m = PRODUCTS_DIR / sku / "viral_autopsy" / "fastmoss_manifest.json"
    out_m.write_text(json.dumps({"sku": sku, "source": str(fastmoss_json), "videos": manifest_rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    g_cnt = sum(1 for x in manifest_rows if x["group"] == "GOOD")
    b_cnt = sum(1 for x in manifest_rows if x["group"] == "BAD")
    print(f"[WF28-FASTMOSS] Ready: GOOD={g_cnt}, BAD={b_cnt} -> {out_m}", flush=True)
    return out_m


def audit_shot_bank_gaps(sku: str, min_long_s: float = 3.5) -> dict[str, Any]:
    """
    Audit local `products/<sku>/shot_bank/` strictly for CONTINUOUS LONG SHOTS (>=3.5s)
    against the 5-Slot Golden Storyboard Blueprint, and route every missing footage gap
    to the lowest-cost production track (Track 1/2/3A/3B/3C).
    """
    sb = PRODUCTS_DIR / sku / "shot_bank"
    slot_specs = [
        {
            "slot_dir": "01_hook_pain",
            "golden_slot": "Slot 1 (0-3s 钩子抓人)",
            "target_long_shots": 12,
            "low_cost_route": "Track 2 (WF26 MuseCanvas 3-Lock 全屏单镜同框脏vs净, $0) + Track 3B (发货前10分钟手机实拍真实旧海绵/焦锅)",
        },
        {
            "slot_dir": "02_action_demo",
            "golden_slot": "Slot 2 (3-10s 一镜连续脏->擦->净)",
            "target_long_shots": 15,
            "low_cost_route": "Track 1 (WF24 跨区ID/MY/TH无字长镜收割, >=4s完整保留, $0) + Track 2 (WF26 5s单镜连续擦拭)",
        },
        {
            "slot_dir": "03_proof_result",
            "golden_slot": "Slot 3 (10-18s 冲水不沾油/揉捏破疑)",
            "target_long_shots": 12,
            "low_cost_route": "Track 1 (跨区实拍冲水长镜, $0) + Track 3B (自拍无脸水槽冲水/不粘锅零划痕实测, ¥0)",
        },
        {
            "slot_dir": "04_product_closeup",
            "golden_slot": "Slot 4 (18-26s 真人/双手捧20片厚实翻叠暴击)",
            "target_long_shots": 12,
            "low_cost_route": "Track 3A (给已合作达人发¥30-50红包买断无字裸片) + Track 3B (发货前留样手捧20片翻书实拍15段) + Track 3C (越南居家数字人前5s+尾4s口播)",
        },
        {
            "slot_dir": "05_ending_packshot",
            "golden_slot": "Slot 5 (26-32s 右上角原生商品截图+温和指左下角收口)",
            "target_long_shots": 8,
            "low_cost_route": "Track 3B/3C (复用Slot 4整叠长镜 + FFmpeg轻盈贴右上角TikTok原生商品卡截图，彻底取消底部大白卡)",
        },
    ]
    report_slots = []
    for sp in slot_specs:
        d = sb / sp["slot_dir"]
        mp4s = sorted(d.glob("*.mp4")) if d.exists() else []
        long_files, short_cnt = [], 0
        for m in mp4s:
            dur = probe_video_duration(m)
            if dur >= min_long_s:
                long_files.append({"file": m.name, "dur_s": round(dur, 1)})
            else:
                short_cnt += 1
        long_cnt = len(long_files)
        gap = max(0, sp["target_long_shots"] - long_cnt)
        # Also detect whether human/stack/same-frame real shots exist via filename cues
        ai_3lock = sum(1 for x in long_files if "muse_3lock" in x["file"].lower() or "ai_hook" in x["file"].lower())
        studio_master = sum(1 for x in long_files if "master" in x["file"].lower() or "human" in x["file"].lower() or "stack" in x["file"].lower())
        report_slots.append({
            "slot_dir": sp["slot_dir"],
            "golden_slot": sp["golden_slot"],
            "total_clips": len(mp4s),
            "long_shots_ge_3_5s": long_cnt,
            "short_fragments_lt_3_5s": short_cnt,
            "wf26_3lock_count": ai_3lock,
            "human_or_stack_master_count": studio_master,
            "target_long_shots": sp["target_long_shots"],
            "quantity_gap": gap,
            "quality_gap_note": "⚠️ 缺少『真人手捧20片厚叠/一镜同框脏净对比』核心高CVR主镜" if (sp["slot_dir"] in ("01_hook_pain", "04_product_closeup") and studio_master == 0) else ("✅ 数量充足，可直接切V2.6长镜版" if gap == 0 else f"需补 {gap} 条 >=3.5s 连续长镜"),
            "recommended_low_cost_route": sp["low_cost_route"],
        })

    out_root = PRODUCTS_DIR / sku / "viral_autopsy"
    out_root.mkdir(parents=True, exist_ok=True)
    plan = {
        "sku": sku,
        "audited_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "min_long_shot_s": min_long_s,
        "slots": report_slots,
    }
    out_p = out_root / "shot_gap_plan.json"
    out_p.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[WF28-GAP] Shot-bank long-shot (>= {min_long_s}s) audit saved -> {out_p}", flush=True)
    for r in report_slots:
        print(f"  {r['golden_slot']}: 总{r['total_clips']}条 | 长镜(>=3.5s)={r['long_shots_ge_3_5s']} | 真人/整叠主镜={r['human_or_stack_master_count']} | {r['quality_gap_note']}", flush=True)
    return plan


def main():
    ap = argparse.ArgumentParser(description="WF28: AI Viral Video Deconstructor & Good-vs-Bad Autopsy")
    ap.add_argument("--sku", default="dishcloth_zero_vn")
    ap.add_argument("--mode", choices=["good_vs_bad", "pair_diff"], default="good_vs_bad")
    ap.add_argument("--stage", choices=["auto", "extract", "render"], default="auto", help="extract=local FFmpeg only ($0); render=build HTML+sync rules from analysis JSON; auto=full VLM with graceful fallback")
    ap.add_argument("--manifest", default="", help="Optional JSON/CSV manifest with GOOD/BAD video rows")
    ap.add_argument("--import-fastmoss", default="", help="FastMoss competitor JSON -> download watermark-free MP4s & generate fastmoss_manifest.json")
    ap.add_argument("--audit-gaps", action="store_true", help="Audit shot_bank for >=3.5s continuous long shots and output 5-slot low-cost footage routing plan")
    ap.add_argument("--analysis", default="", help="Path to Agent/VLM analysis JSON for --stage render")
    ap.add_argument("--max-good", type=int, default=6)
    ap.add_argument("--max-bad", type=int, default=6)
    ap.add_argument("--asr", action="store_true", help="Enable local faster-whisper ASR transcription")
    ap.add_argument("--no-sync-rules", action="store_true", help="Do not write back to 07b learned_rules")
    ap.add_argument("--orig", default="", help="Original viral video MP4 for pair_diff mode")
    ap.add_argument("--clone", default="", help="Cloned AI video MP4 for pair_diff mode")
    args = ap.parse_args()

    if args.audit_gaps:
        audit_shot_bank_gaps(args.sku)
        if not args.import_fastmoss and not args.manifest and not args.analysis:
            return

    manifest_path = Path(args.manifest) if args.manifest else None
    if args.import_fastmoss:
        manifest_path = import_fastmoss_competitor_videos(args.sku, Path(args.import_fastmoss), max_good=args.max_good, max_bad=args.max_bad)

    if args.mode == "pair_diff":
        if not args.orig or not args.clone:
            ap.error("--orig and --clone are required in pair_diff mode")
        run_pair_diff(args.sku, Path(args.orig), Path(args.clone))
    elif args.stage == "extract":
        extract_sku_bundle(
            sku=args.sku,
            manifest=manifest_path,
            max_good=args.max_good,
            max_bad=args.max_bad,
            use_asr=args.asr,
        )
    elif args.stage == "render":
        if not args.analysis:
            ap.error("--analysis is required for --stage render")
        render_from_analysis(args.sku, Path(args.analysis), sync_rules=not args.no_sync_rules)
    else:
        run_good_vs_bad(
            sku=args.sku,
            manifest=manifest_path,
            max_good=args.max_good,
            max_bad=args.max_bad,
            use_asr=args.asr,
            sync_rules=not args.no_sync_rules,
        )


if __name__ == "__main__":
    main()
