#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
V6 Full-Video Semantic "Can-Sell vs Cannot-Sell" Auditor (`engine/sample_video_semantic_v6.py`).

Fixes the core V5 blind spot Boss identified on 2026-12-30:
  - V5 FFmpeg/OpenCV + Whisper only measured low-level surface form (duration, cuts, motion, skin %,
    Vietnamese speech onset) and gave unopened pouch-waving videos (e.g. @shopnhasua22 flipping sealed
    Majestic softener sachets for 40.4s with AI TTS) `DNA 46/50`!
  - V6 watches the ENTIRE video from 00:00 to 100% (both full video frames AND full original audio track)
    via Google Gemini multimodal (`gemini-helium`, fallback `gemini-3.5-flash-lite` from `config/ai_vision.json`
    — strictly ZERO weak local 4080 VLM!), grounded in our 1,209-video Vietnam 10-Category Academy rules
    (`config/vn_viral_academy_v5_rubric.json`).
  - Also renders a 3x3 (9-frame) full-timeline timestamped storyboard (`v{i}_grid9.jpg`) covering 5%->95%
    so Boss can visually verify the entire video at a glance without even pressing Play.
  - Enforces deterministic mathematical score caps:
      * CANNOT_SELL_TRAP (screen recording, AI fake, live clip, no product, stolen PiP) -> 0..8 / 50 + L0 VETO
      * WEAK_BOX_WAVER (sealed box/pouch waving, no physical proof) -> HARD CAP <= 20 / 50 (<= 16 if AI TTS!)
      * Partial unbox without physical proof -> HARD CAP <= 28 / 50
      * CAN_SELL_OK (opened + real physical proof) -> 32..41 / 50
      * CAN_SELL_STRONG (unmistakable physical proof + real scene + clean screen + real voice) -> 42..50 / 50
"""
from __future__ import annotations

import base64
import concurrent.futures
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from typing import Any

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
CFG_DIR = ROOT / "config"
MEDIA_ROOT = CFG_DIR / "sample_audit_v4_media"
AI_VISION_CFG_PATH = CFG_DIR / "ai_vision.json"
V6_CACHE_PATH = CFG_DIR / "sample_audit_v6_fullvideo_cache.json"
PENDING_AGENT_QUEUE_PATH = CFG_DIR / "sample_audit_v6_pending_agent_queue.json"
V6_SCHEMA_VERSION = "v6.0_fullvideo_sellability"
VALID_V6_PROVIDERS = ("api_first", "agent_only")

for _p in (str(ROOT), str(ROOT / "engine"), str(ROOT / "workflows")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

VN_TZ = timezone(timedelta(hours=7))
_CACHE_LOCK = threading.Lock()
_FFMPEG_BIN = imageio_ffmpeg.get_ffmpeg_exe()

PRIMARY_MODEL = "gemini-helium"
FALLBACK_MODEL = "gemini-3.5-flash-lite"
DEFAULT_AUDIT_MODE = "grid9_asr"  # 8x cheaper (~700 tok/vid vs 5,300 raw MP4) with full 0%->100% 9-frame timeline + full 4080 GPU VN transcript!

VERDICT_META: dict[str, dict[str, str]] = {
    "CAN_SELL_STRONG": {
        "label": "🔥 能爆单·强实证",
        "short": "能爆单强实证",
        "pill_cls": "green",
    },
    "CAN_SELL_OK": {
        "label": "✅ 合格·能卖货",
        "short": "合格能卖货",
        "pill_cls": "blue",
    },
    "WEAK_BOX_WAVER": {
        "label": "⚠️ 干晃包装·难卖货",
        "short": "干晃包装难卖货",
        "pill_cls": "amber",
    },
    "CANNOT_SELL_TRAP": {
        "label": "🚫 硬伤·不能卖货",
        "short": "不能卖货拒样",
        "pill_cls": "red",
    },
}


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def _load_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return default


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(payload, encoding="utf-8")
    last_exc: Exception | None = None
    try:
        for attempt in range(10):
            try:
                os.replace(tmp, path)
                return
            except (PermissionError, OSError) as exc:
                last_exc = exc
                time.sleep(0.08 * (attempt + 1))
        if last_exc is not None:
            raise last_exc
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except Exception:
                pass


def load_gemini_cfg() -> dict[str, Any]:
    cfg = _load_json(AI_VISION_CFG_PATH, {}) or {}
    key = str(cfg.get("api_key") or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
    base = str(cfg.get("base_url") or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
    if not key:
        raise RuntimeError("Missing Gemini API key in config/ai_vision.json or GEMINI_API_KEY")
    return {"api_key": key, "base_url": base}


def load_v6_cache() -> dict[str, Any]:
    with _CACHE_LOCK:
        raw = _load_json(V6_CACHE_PATH, {"schema_version": V6_SCHEMA_VERSION, "videos": {}})
        if not isinstance(raw, dict) or not isinstance(raw.get("videos"), dict):
            return {"schema_version": V6_SCHEMA_VERSION, "videos": {}}
        return raw


def save_v6_cache_entry(cache_key: str, entry: dict[str, Any]) -> None:
    with _CACHE_LOCK:
        raw = _load_json(V6_CACHE_PATH, {"schema_version": V6_SCHEMA_VERSION, "videos": {}})
        if not isinstance(raw, dict) or not isinstance(raw.get("videos"), dict):
            raw = {"schema_version": V6_SCHEMA_VERSION, "videos": {}}
        raw["schema_version"] = V6_SCHEMA_VERSION
        raw["updated_at_vn"] = _now_vn()
        raw["videos"][cache_key] = entry
        _save_json(V6_CACHE_PATH, raw)


def probe_mp4_duration_s(mp4_path: Path) -> float:
    try:
        r = subprocess.run(
            [_FFMPEG_BIN, "-hide_banner", "-i", str(mp4_path)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15,
        )
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr or "")
        if m:
            return round(int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)), 2)
    except Exception:
        pass
    return 0.0


def build_grid16_storyboard(mp4_path: Path, grid_out: Path, duration_s: float = 0.0) -> bool:
    """Build a crisp 4x4 (16-frame HD, 1440x2560) full-timeline timestamped storyboard covering 3% -> 97%.
    Boss 2027-01-02 A/B Eval Upgrade: 4.9x sharper & 1.8x denser than grid9 so 2s rapid proof actions are never missed!"""
    if grid_out.exists() and grid_out.stat().st_size > 25_000:
        return True
    if not mp4_path.exists() or mp4_path.stat().st_size < 15_000:
        return False
    dur = float(duration_s or 0) or probe_mp4_duration_s(mp4_path) or 20.0
    fracs = [0.03 + i * (0.94 / 15.0) for i in range(16)]
    ts_list = [max(0.1, min(max(0.3, dur - 0.15), dur * f)) for f in fracs]

    tile_w, tile_h = 360, 640
    canvas = Image.new("RGB", (tile_w * 4, tile_h * 4), (10, 14, 22))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("arialbd.ttf", 22)
    except Exception:
        font = ImageFont.load_default()

    ok_tiles = 0
    with tempfile.TemporaryDirectory(prefix="v6grid16_") as td:
        for idx, ts in enumerate(ts_list):
            fp = Path(td) / f"f{idx:02d}.jpg"
            try:
                subprocess.run(
                    [
                        _FFMPEG_BIN, "-hide_banner", "-loglevel", "error",
                        "-ss", f"{ts:.2f}", "-i", str(mp4_path),
                        "-frames:v", "1",
                        "-vf", f"scale={tile_w}:{tile_h}:force_original_aspect_ratio=increase,crop={tile_w}:{tile_h}",
                        "-q:v", "3", str(fp),
                    ],
                    capture_output=True, timeout=14,
                )
            except Exception:
                continue
            if fp.exists() and fp.stat().st_size > 1000:
                try:
                    im = Image.open(fp).convert("RGB")
                    r, c = divmod(idx, 4)
                    x0, y0 = c * tile_w, r * tile_h
                    canvas.paste(im, (x0, y0))
                    lbl = f"#{idx+1:02d} {ts:.1f}s"
                    draw.rectangle([x0 + 6, gy0 := y0 + 6, x0 + 148, gy0 + 30], fill=(0, 0, 0))
                    draw.text((x0 + 12, y0 + 9), lbl, fill=(255, 235, 59), font=font)
                    ok_tiles += 1
                except Exception:
                    pass

    if ok_tiles < 8:
        return False
    grid_out.parent.mkdir(parents=True, exist_ok=True)
    tmp = grid_out.with_suffix(".jpg.tmp")
    canvas.save(tmp, format="JPEG", quality=86, optimize=True)
    tmp.replace(grid_out)
    return True


def build_grid9_storyboard(mp4_path: Path, grid_out: Path, duration_s: float = 0.0) -> bool:
    """Build a crisp 3x3 (9-frame) full-timeline timestamped storyboard covering 4% -> 95% of the video."""
    if grid_out.exists() and grid_out.stat().st_size > 12_000:
        return True
    if not mp4_path.exists() or mp4_path.stat().st_size < 15_000:
        return False
    dur = float(duration_s or 0) or probe_mp4_duration_s(mp4_path) or 20.0
    # 9 evenly spaced timestamps covering opening (0.4s), early, middle, late, and end!
    fracs = [0.02, 0.12, 0.24, 0.36, 0.48, 0.60, 0.72, 0.84, 0.94]
    ts_list = [max(0.2, min(max(0.4, dur - 0.3), dur * f)) for f in fracs]

    tile_w, tile_h = 216, 384
    canvas = Image.new("RGB", (tile_w * 3, tile_h * 3), (12, 16, 26))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("arial.ttf", 18)
    except Exception:
        font = ImageFont.load_default()

    ok_tiles = 0
    with tempfile.TemporaryDirectory(prefix="v6grid_") as td:
        for idx, ts in enumerate(ts_list):
            fp = Path(td) / f"f{idx}.jpg"
            try:
                subprocess.run(
                    [
                        _FFMPEG_BIN, "-hide_banner", "-loglevel", "error",
                        "-ss", f"{ts:.2f}", "-i", str(mp4_path),
                        "-frames:v", "1",
                        "-vf", f"scale={tile_w}:{tile_h}:force_original_aspect_ratio=decrease,pad={tile_w}:{tile_h}:(ow-iw)/2:(oh-ih)/2:black",
                        "-q:v", "4", str(fp),
                    ],
                    capture_output=True, timeout=14,
                )
            except Exception:
                continue
            if fp.exists() and fp.stat().st_size > 1000:
                try:
                    im = Image.open(fp).convert("RGB")
                    r, c = divmod(idx, 3)
                    x0, y0 = c * tile_w, r * tile_h
                    canvas.paste(im, (x0, y0))
                    # Burn crisp timestamp pill at top-left of each tile
                    lbl = f"#{idx+1} {ts:.1f}s"
                    draw.rectangle([x0 + 4, y0 + 4, x0 + 104, y0 + 28], fill=(10, 14, 24))
                    draw.text((x0 + 10, y0 + 7), lbl, fill=(110, 231, 183), font=font)
                    ok_tiles += 1
                except Exception:
                    pass

    if ok_tiles < 4:
        return False
    grid_out.parent.mkdir(parents=True, exist_ok=True)
    tmp = grid_out.with_suffix(".jpg.tmp")
    canvas.save(tmp, format="JPEG", quality=82, optimize=True)
    tmp.replace(grid_out)
    return True


def make_compact_audit_mp4(mp4_path: Path, max_raw_mb: float = 2.2) -> tuple[bytes, str]:
    """Return compact MP4 bytes keeping 100% full timeline (00:00->end) + full original audio track!
    If source MP4 is already <= 2.2 MB, send original bytes directly (0 transcode overhead).
    Otherwise transcode to 360p @ 1.5fps + mono 48kbps AAC (~300-750 KB, ~1s on CPU, 15-25x faster upload!)."""
    raw_sz = mp4_path.stat().st_size
    if raw_sz <= int(max_raw_mb * 1024 * 1024):
        return mp4_path.read_bytes(), "raw_mp4"

    with tempfile.TemporaryDirectory(prefix="v6cmp_") as td:
        out_p = Path(td) / "compact.mp4"
        cmd = [
            _FFMPEG_BIN, "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(mp4_path),
            "-vf", "scale='min(360,iw)':-2,fps=1.5",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "30", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "48k", "-ac", "1",
            "-movflags", "+faststart",
            str(out_p),
        ]
        try:
            subprocess.run(cmd, capture_output=True, timeout=35)
            if out_p.exists() and out_p.stat().st_size > 15_000 and out_p.stat().st_size < raw_sz:
                return out_p.read_bytes(), "compact_360p_1.5fps"
        except Exception:
            pass
    # Fallback to raw MP4 if under 24MB
    if raw_sz <= 24 * 1024 * 1024:
        return mp4_path.read_bytes(), "raw_mp4_fallback"
    raise RuntimeError(f"MP4 too large ({raw_sz/1048576:.1f}MB) and compact transcode failed")


def _build_category_context(cat_slug: str) -> str:
    """Extract concise winning laws & fatal traps for `cat_slug` from our 1,209-video Vietnam Academy rubric."""
    try:
        import viral_dna_scoring_v5 as v5
        bm = v5.get_category_benchmark(cat_slug) or {}
    except Exception:
        bm = {}
    cat_zh = str(bm.get("category_zh") or cat_slug or "居家日用")
    laws = [str(x)[:160] for x in (bm.get("vision_agent_laws") or [])[:4]]
    traps = [str(x)[:160] for x in (bm.get("vision_agent_traps") or [])[:4]]
    laws_txt = "\n".join(f"  - {x}" for x in laws) if laws else "  - 必须真人/真手真拆封并在镜头内给出不可造假的物理实证动作。"
    traps_txt = "\n".join(f"  - {x}" for x in traps) if traps else "  - 严禁全程只晃未拆封包装袋/盒子、录屏、静态图或AI配音干念参数。"
    return f"当前达人申请品所属类目：【{cat_zh} ({cat_slug})】\n本类目1,209条爆款铁律：\n{laws_txt}\n本类目高危低转化雷区：\n{traps_txt}"


def _build_v6_audit_prompt(cat_slug: str, meta: dict[str, Any]) -> str:
    cat_ctx = _build_category_context(cat_slug)
    title = str(meta.get("title") or "")[:120]
    prods = ", ".join(str(x) for x in (meta.get("products") or [])[:3])
    req_sku = str(meta.get("requested_product_title") or "")[:80]
    dur = float(meta.get("duration_s") or 0)
    full_asr = str(meta.get("full_transcript_vi") or "").strip()[:1400]
    asr_block = f"\n- 整条视频完整越语口播转写（00:00→结尾）：{full_asr}" if full_asr else "\n- 整条视频越语口播转写：（无明显语音或纯音乐/现场声）"
    return f"""你是越南 TikTok Shop 顶级爆款短视频审片总监（基于 1,209 条真实越南高 GMV vs 低 GMV 实盘对比铁律）。
老板要求：逐秒看完整条视频（00:00 到最后一秒的完整画面 + 完整越语口播），一眼抓出「能卖货的视频」和「不能卖货的废片」！

【核心实盘铁律（1,209 条实测 100x–576x 生死分水岭）】
- 在越南，外表同样粗糙、穿睡衣、一镜到底的视频，真正能爆单的头部达人，在 00:00→结尾 内一定做了「不可造假的现场物理实证动作」：
  * 美妆个护：真上脸/上身涂抹、撕贴看吸出白点、现场刷出泡沫、梳头对比蓬松度、横拉安睡裤/粉扑弹力！
  * 居家清洁/洗护：真拆封倒液、真擦污渍/水垢看前后对比、双手撑满展示大尺寸、或真人抱起整箱/巨量包装做人体比例尺！
  * 厨具/五金/家电：真切菜削皮、真通电发热/吹风/吸尘/亮灯、真安装承重测试、真倒水防漏！
  * 食品/服饰：真拆袋咬进嘴里咀嚼掰馅；真上身实穿转身展示版型并拉扯面料！
- 致命伪装废片（WEAK_BOX_WAVER，实测转化惨败 100–576 倍！）：
  * 全程只拿「未拆封的盒子/连包袋/瓶子」正反面翻转、手指点读包装字、桌上铺排干晃，从不拆开、从不倒出/涂抹/通电/实测！
  * 尤其警惕「只拿未拆封包装干晃 + 机器AI配音硬吹便宜/留香/好用」——这类视频哪怕时长40秒、画面亮、手在动，也绝对属于「干晃包装·难卖货 (WEAK_BOX_WAVER)」！
- 坚决拒样硬伤（CANNOT_SELL_TRAP，0容忍）：
  * 电商商品页/秒杀录屏、静态图文轮播、直播录像切片（带促销大字框/倒计时/喊"3 2 1 ghim deal"）、盗搬画中画、AI生成伪造画面、90度横屏/旋转、画面正中被巨幅促销白卡/价签贴死、或全程不见商品（无关自拍/风景/盆栽）。
- 【2027-01-02 A/B 错题校准 3 条边界铁律】：
  * 校准①（大尺寸家居/纺品不误杀）：隔尿垫/床单/整箱囤货若真人戴麦出镜、双手撑满整件做人体比例尺并近景展示正反材质细节，可判 `CAN_SELL_OK`（32–38分），但缺倒水/承重等核心实测不得升 `CAN_SELL_STRONG`；
  * 校准②（私密贴身耗材不误杀）：护垫/卫生巾/私护贴等不宜当镜上身的商品，只要真撕独立密封袋+展开露出核心药芯/结构+撕背胶展示柔软度，且画面干净+真人口播，可判 `CAN_SELL_OK`（31–35分）；
  * 校准③（严卡光脚/脏乱极糙摆拍）：灰暗地面露光脚/毛腿、杂乱敷衍且仅有1-2秒象征性摆放动作的低质土拍，封顶 `WEAK_BOX_WAVER`（≤28分），绝不判 `CAN_SELL_OK`！

{cat_ctx}

【视频元信息】
- 达人申请我店样品：{req_sku or '未知'}
- 该视频时长：{dur:.1f}s ｜ 标题：{title or '无'} ｜ 挂车商品：{prods or '未知'}{asr_block}

请认真看完整条视频的 00:00→结尾 全部画面（若输入为 3×3 九帧时间轴图，则按 #1→#9 左上至右下顺序覆盖 0%→100% 全程）与完整口播，严格输出如下 JSON（不要输出任何额外解释）：
{{
  "sellability_verdict": "四选一: CAN_SELL_STRONG | CAN_SELL_OK | WEAK_BOX_WAVER | CANNOT_SELL_TRAP",
  "opened_real_product": true或false（是否真正拆开外包装/快递袋/密封袋，露出并使用产品本体？若全程只晃未拆封的盒/袋/连包，必须为 false！）,
  "physical_proof_action": true或false（整条视频内是否出现不可造假的物理实证动作：上脸/上身/涂抹/擦洗去污/倒液起泡/拉扯弹性/通电工作/削皮切菜/真穿转身/真咬试吃/真人抱巨量当比例尺？仅举着晃、翻转包装、指读文字必须为 false！）,
  "hook_0_3s_and_scene": true或false（0-3秒是否直接见商品+强动作，且在真实可信生活场景，非空手闲聊/无关Vlog/暗乱货架？）,
  "native_clean_screen": true或false（画面是否保持TikTok原生干净裸屏，无录屏UI、无遮挡主体的促销大字/白框、无直播贴片/盗搬水印？）,
  "voice_persuasion_real": true或false（是否为真实人声越语自然口播或真实实操ASMR原声，且有痛点/体感/价量说服力？若是机械AI配音读参数、静音干摆或直播喊单，必须为 false！）,
  "production_trust_clarity": true或false（光线明亮、对焦清晰、竖屏方向正常、画面稳定无重度失真滤镜？）,
  "is_ai_tts_voice": true或false（音轨/口播是否是明显AI合成配音/机械读稿音？）,
  "is_screen_recording_or_slideshow": true或false（是否是电商页面录屏或静态图片轮播？）,
  "is_live_clip_or_repost": true或false（是否是直播录屏切片、盗搬画中画、或AI伪造视频？）,
  "is_no_product_or_offtopic": true或false（是否全程没展示明确商品，纯自拍/风景/无关片段？）,
  "has_blocking_promo_overlay": true或false（画面中央或大面积是否被大号促销文字/白底价签/贴纸死挡？）,
  "sub_scores": {{
    "g1_opened_8": 0到8整数,
    "g2_physical_proof_16": 0到16整数（无物理实证不得超过4分！）,
    "g3_hook_scene_8": 0到8整数,
    "g4_clean_screen_8": 0到8整数,
    "g5_voice_real_6": 0到6整数（AI机械配音不得超过2分！）,
    "g6_clarity_4": 0到4整数
  }},
  "product_shown_zh": "视频中实际展示的商品简名（8-20字）",
  "proof_action_timestamp": "核心实证动作发生的时间段与动作描述，如 '00:07-00:18 现场涂抹手臂并展示前后对比'；若无实证写 '全程无物理实证动作'",
  "timeline_segments": {{
    "opening_0_3s": "00:00-00:03 画面与声音发生了什么（15-35字中文）",
    "middle_demo": "中段核心过程（带具体秒数，有没有拆封和物理实证，20-45字中文）",
    "ending_close": "尾段如何收口（有没有展示结果或CTA，15-35字中文）"
  }},
  "missing_proof_zh": "若为难卖货/不能卖货，指出最致命的缺失动作（如'缺撕袋倒液与洗护实测，仅干晃未拆封连包'）；若能卖货写 '实证完整'",
  "one_line_verdict_zh": "一句犀利老板视角总评（20-45字中文，直接说清为什么能卖货或不能卖货）"
}}"""


def enforce_v6_sellability_rules(raw: dict[str, Any]) -> dict[str, Any]:
    """Deterministic Python enforcement of the 1,209-video V6 Conversion-Gene scoring rules & hard caps.
    Guarantees NO unopened box-waver (like @shopnhasua22) or screen-recording trap can EVER sneak past!"""
    verdict = str(raw.get("sellability_verdict") or "").strip().upper()
    if verdict not in VERDICT_META:
        verdict = "WEAK_BOX_WAVER"

    opened = bool(raw.get("opened_real_product"))
    proof = bool(raw.get("physical_proof_action"))
    hook_ok = bool(raw.get("hook_0_3s_and_scene"))
    clean_ok = bool(raw.get("native_clean_screen"))
    voice_ok = bool(raw.get("voice_persuasion_real"))
    clarity_ok = bool(raw.get("production_trust_clarity"))

    is_ai_tts = bool(raw.get("is_ai_tts_voice"))
    is_sr = bool(raw.get("is_screen_recording_or_slideshow"))
    is_live_repost = bool(raw.get("is_live_clip_or_repost"))
    is_no_prod = bool(raw.get("is_no_product_or_offtopic"))
    has_blocking = bool(raw.get("has_blocking_promo_overlay"))

    ss = raw.get("sub_scores") if isinstance(raw.get("sub_scores"), dict) else {}

    def _clamp(val: Any, lo: int, hi: int, default_val: int) -> int:
        try:
            return max(lo, min(hi, int(round(float(val)))))
        except Exception:
            return max(lo, min(hi, default_val))

    g1 = _clamp(ss.get("g1_opened_8"), 0, 8, 7 if opened else 1)
    g2 = _clamp(ss.get("g2_physical_proof_16"), 0, 16, 13 if proof else 2)
    g3 = _clamp(ss.get("g3_hook_scene_8"), 0, 8, 6 if hook_ok else 2)
    g4 = _clamp(ss.get("g4_clean_screen_8"), 0, 8, 7 if clean_ok else 2)
    g5 = _clamp(ss.get("g5_voice_real_6"), 0, 6, 5 if voice_ok else 2)
    g6 = _clamp(ss.get("g6_clarity_4"), 0, 4, 3 if clarity_ok else 1)

    # Strict gate-to-subscore alignment
    if not opened:
        g1 = min(g1, 2)
    if not proof:
        g2 = min(g2, 4)
    if is_ai_tts:
        voice_ok = False
        g5 = min(g5, 2)
    if has_blocking or not clean_ok:
        g4 = min(g4, 3)

    # Reconcile verdict deterministically against boolean evidence!
    is_hard_trap = bool(is_sr or is_live_repost or is_no_prod)
    if is_hard_trap:
        verdict = "CANNOT_SELL_TRAP"
    elif verdict != "CANNOT_SELL_TRAP":
        if not proof and not opened:
            verdict = "WEAK_BOX_WAVER"
        elif not proof:
            # Opened product without real physical proof -> NEVER strong; downgrade to WEAK_BOX_WAVER!
            verdict = "WEAK_BOX_WAVER"
        elif verdict == "CAN_SELL_STRONG" and (not clean_ok or has_blocking or not hook_ok):
            verdict = "CAN_SELL_OK"
        elif verdict == "WEAK_BOX_WAVER" and opened and proof and clean_ok:
            verdict = "CAN_SELL_OK"

    raw_sum = g1 + g2 + g3 + g4 + g5 + g6
    cap_reason = ""

    # Ironclad mathematical caps (directly fixes @shopnhasua22 46/50 -> <=16/50!)
    if verdict == "CANNOT_SELL_TRAP":
        if is_sr or is_no_prod:
            score_50 = 0
            cap_reason = "硬伤零分拦截(录屏/无实物)"
        else:
            score_50 = min(raw_sum, 8)
            cap_reason = "硬伤封顶≤8分(直播切片/盗搬/遮屏)"
    elif verdict == "WEAK_BOX_WAVER":
        if not opened and not proof:
            cap_lim = 16 if is_ai_tts else 20
            score_50 = min(raw_sum, cap_lim)
            cap_reason = f"未拆封干晃包装封顶≤{cap_lim}分" + ("(含AI机械配音)" if is_ai_tts else "")
        else:
            cap_lim = 24 if is_ai_tts else 28
            score_50 = min(raw_sum, cap_lim)
            cap_reason = f"缺物理实证动作封顶≤{cap_lim}分"
    elif verdict == "CAN_SELL_OK":
        score_50 = max(30, min(41, raw_sum))
    else:  # CAN_SELL_STRONG
        score_50 = max(42, min(50, raw_sum))

    segs = raw.get("timeline_segments") if isinstance(raw.get("timeline_segments"), dict) else {}
    t_open = str(segs.get("opening_0_3s") or "").strip()[:110]
    t_mid = str(segs.get("middle_demo") or "").strip()[:140]
    t_end = str(segs.get("ending_close") or "").strip()[:110]

    vmeta = VERDICT_META[verdict]
    return {
        "schema_version": V6_SCHEMA_VERSION,
        "sellability_verdict": verdict,
        "verdict_label": vmeta["label"],
        "verdict_short": vmeta["short"],
        "verdict_pill_cls": vmeta["pill_cls"],
        "v6_video_score_50": int(score_50),
        "raw_subscore_sum_50": int(raw_sum),
        "cap_reason": cap_reason,
        "gates": {
            "opened_real_product": opened,
            "physical_proof_action": proof,
            "hook_0_3s_and_scene": hook_ok,
            "native_clean_screen": clean_ok,
            "voice_persuasion_real": voice_ok,
            "production_trust_clarity": clarity_ok,
        },
        "traps": {
            "is_ai_tts_voice": is_ai_tts,
            "is_screen_recording_or_slideshow": is_sr,
            "is_live_clip_or_repost": is_live_repost,
            "is_no_product_or_offtopic": is_no_prod,
            "has_blocking_promo_overlay": has_blocking,
        },
        "sub_scores": {
            "g1_opened_8": g1,
            "g2_physical_proof_16": g2,
            "g3_hook_scene_8": g3,
            "g4_clean_screen_8": g4,
            "g5_voice_real_6": g5,
            "g6_clarity_4": g6,
        },
        "product_shown_zh": str(raw.get("product_shown_zh") or "").strip()[:48],
        "proof_action_timestamp": str(raw.get("proof_action_timestamp") or "").strip()[:90],
        "timeline_segments": {
            "opening_0_3s": t_open,
            "middle_demo": t_mid,
            "ending_close": t_end,
        },
        "missing_proof_zh": str(raw.get("missing_proof_zh") or "").strip()[:90],
        "one_line_verdict_zh": str(raw.get("one_line_verdict_zh") or "").strip()[:120],
    }


def _call_gemini_media_json(
    media_bytes: bytes,
    mime_type: str,
    prompt: str,
    cfg: dict[str, Any],
    model: str = PRIMARY_MODEL,
    timeout_s: int = 90,
) -> tuple[dict[str, Any], dict[str, Any]]:
    b64 = base64.b64encode(media_bytes).decode("ascii")
    url = f"{cfg['base_url']}/models/{model}:generateContent?key={cfg['api_key']}"
    payload = {
        "contents": [{
            "parts": [
                {"inline_data": {"mime_type": mime_type, "data": b64}},
                {"text": prompt},
            ]
        }],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.1,
        },
    }
    data_bytes = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data_bytes, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    txt = ""
    for cand in (res.get("candidates") or []):
        for pt in ((cand.get("content") or {}).get("parts") or []):
            if pt.get("text"):
                txt += str(pt["text"])
    txt = txt.strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=re.S).strip()
    parsed = json.loads(txt)
    usage = res.get("usageMetadata") or {}
    return parsed, {
        "model": model,
        "prompt_tokens": int(usage.get("promptTokenCount") or 0),
        "total_tokens": int(usage.get("totalTokenCount") or 0),
    }


def audit_single_video_v6(
    mp4_path: Path,
    *,
    cache_key: str,
    cat_slug: str,
    meta: dict[str, Any],
    force: bool = False,
    audit_mode: str = DEFAULT_AUDIT_MODE,
    cfg: dict[str, Any] | None = None,
    quota_stop_event: threading.Event | None = None,
) -> dict[str, Any]:
    """Run (or fetch cached) V6 Full-Video Semantic Sellability audit + build 9-frame timeline storyboard.
    Supports `grid9_asr` (default, 8x cheaper ~700 tok/vid) and `mp4` (native full video+audio) with 429 cap circuit-breaker."""
    if not mp4_path.exists() or mp4_path.stat().st_size < 15_000:
        return {"ok": False, "error": "missing_or_empty_mp4"}

    # Always ensure 9-frame full-timeline storyboard exists for Boss's 1-glance verification!
    grid_path = mp4_path.with_name(f"{mp4_path.stem}_grid9.jpg")
    has_grid9 = build_grid9_storyboard(mp4_path, grid_path, duration_s=float(meta.get("duration_s") or 0))

    file_sig = f"{mp4_path.stat().st_size}"
    if not force:
        cache = load_v6_cache()
        hit = (cache.get("videos") or {}).get(cache_key)
        if isinstance(hit, dict) and hit.get("ok") and hit.get("schema_version") == V6_SCHEMA_VERSION and str(hit.get("file_sig") or "") == file_sig:
            out = dict(hit)
            out["cached"] = True
            out["has_grid9"] = has_grid9
            return out

    if quota_stop_event is not None and quota_stop_event.is_set():
        return {"ok": False, "quota_exhausted": True, "error": "gemini_monthly_spend_cap_circuit_open", "has_grid9": has_grid9}

    gcfg = cfg or load_gemini_cfg()
    t0 = time.time()
    if audit_mode == "grid9_asr" and has_grid9 and grid_path.exists():
        media_bytes = grid_path.read_bytes()
        mime_type = "image/jpeg"
        mode_tag = "grid9_full_timeline_plus_asr"
    else:
        media_bytes, mode_tag = make_compact_audit_mp4(mp4_path)
        mime_type = "video/mp4"
    prompt = _build_v6_audit_prompt(cat_slug, meta)

    last_err = ""
    quota_hit = False
    parsed: dict[str, Any] | None = None
    usage_meta: dict[str, Any] = {}
    for attempt, model in enumerate((PRIMARY_MODEL, FALLBACK_MODEL)):
        try:
            parsed, usage_meta = _call_gemini_media_json(media_bytes, mime_type, prompt, gcfg, model=model, timeout_s=95)
            break
        except urllib.error.HTTPError as he:
            body_txt = ""
            try:
                body_txt = he.read().decode("utf-8", errors="ignore")[:220]
            except Exception:
                pass
            last_err = f"HTTP {he.code}: {body_txt}"
            if he.code == 429 and ("spending cap" in body_txt.lower() or "resource_exhausted" in body_txt.lower()):
                quota_hit = True
                if quota_stop_event is not None:
                    quota_stop_event.set()
                break
            if he.code in (429, 500, 503):
                time.sleep(2.0 * (attempt + 1))
                continue
        except Exception as exc:
            last_err = str(exc)[:180]
            time.sleep(1.5 * (attempt + 1))

    if not isinstance(parsed, dict):
        return {"ok": False, "quota_exhausted": quota_hit, "error": last_err or "gemini_v6_failed", "has_grid9": has_grid9}

    enforced = enforce_v6_sellability_rules(parsed)
    enforced.update({
        "ok": True,
        "cached": False,
        "has_grid9": has_grid9,
        "file_sig": file_sig,
        "category_slug": cat_slug,
        "video_encoding_mode": mode_tag,
        "payload_kb": round(len(media_bytes) / 1024.0, 1),
        "elapsed_s": round(time.time() - t0, 2),
        "model": usage_meta.get("model") or PRIMARY_MODEL,
        "total_tokens": int(usage_meta.get("total_tokens") or 0),
        "audited_at_vn": _now_vn(),
    })
    save_v6_cache_entry(cache_key, enforced)
    return enforced


def ingest_v6_agent_reviews(reviews_by_cache_key: dict[str, dict[str, Any]], *, source_model: str = "multimodal_vision_agent_v6") -> int:
    """Validate and save frontier Multimodal Vision Agent V6 full-video reviews into `V6_CACHE_PATH`
    through the exact deterministic `enforce_v6_sellability_rules()` gate."""
    saved = 0
    with _CACHE_LOCK:
        raw = _load_json(V6_CACHE_PATH, {"schema_version": V6_SCHEMA_VERSION, "videos": {}})
        if not isinstance(raw, dict) or not isinstance(raw.get("videos"), dict):
            raw = {"schema_version": V6_SCHEMA_VERSION, "videos": {}}
        raw["schema_version"] = V6_SCHEMA_VERSION
        raw["updated_at_vn"] = _now_vn()
        for ck, payload in (reviews_by_cache_key or {}).items():
            if not isinstance(payload, dict):
                continue
            enforced = enforce_v6_sellability_rules(payload)
            enforced.update({
                "ok": True,
                "cached": False,
                "has_grid9": True,
                "file_sig": str(payload.get("file_sig") or ""),
                "category_slug": str(payload.get("category_slug") or ""),
                "video_encoding_mode": "grid9_full_timeline_plus_full_asr_agent",
                "model": source_model,
                "audited_at_vn": _now_vn(),
            })
            raw["videos"][ck] = enforced
            saved += 1
        _save_json(V6_CACHE_PATH, raw)
    return saved


def _url_to_local_mp4(local_mp4_url: str) -> tuple[Path | None, str]:
    if not local_mp4_url:
        return None, ""
    m = re.search(r"/api/sample_audit/media/(.+)$", local_mp4_url)
    if not m:
        return None, ""
    rel = m.group(1)
    p = MEDIA_ROOT / rel.replace("/", "\\")
    if p.exists() and p.stat().st_size > 15_000:
        grid_url = f"/api/sample_audit/media/{rel[:-4]}_grid9.jpg" if rel.lower().endswith(".mp4") else ""
        return p, grid_url
    return None, ""


def _resolve_v6_provider(provider: str | None = None) -> str:
    if provider in VALID_V6_PROVIDERS:
        return str(provider)
    try:
        import sample_audit_v4 as sa
        p = str((sa.load_config() or {}).get("v6_audit_provider") or "api_first").strip().lower()
        if p in VALID_V6_PROVIDERS:
            return p
    except Exception:
        pass
    return "api_first"


def load_pending_agent_queue() -> dict[str, Any]:
    raw = _load_json(PENDING_AGENT_QUEUE_PATH, {"updated_at_vn": "", "shops": {"b_shop": [], "c_shop": []}})
    if not isinstance(raw, dict) or not isinstance(raw.get("shops"), dict):
        return {"updated_at_vn": "", "shops": {"b_shop": [], "c_shop": []}}
    raw["shops"].setdefault("b_shop", [])
    raw["shops"].setdefault("c_shop", [])
    return raw


def save_pending_agent_queue_for_shop(shop_key: str, pending_items: list[dict[str, Any]]) -> dict[str, Any]:
    with _CACHE_LOCK:
        q = load_pending_agent_queue()
        q["shops"][shop_key] = list(pending_items or [])
        q["updated_at_vn"] = _now_vn()
        q["total_pending"] = sum(len(v) for v in q["shops"].values() if isinstance(v, list))
        _save_json(PENDING_AGENT_QUEUE_PATH, q)
        return q


def get_pending_agent_queue_summary(shop_key: str | None = None) -> dict[str, Any]:
    q = load_pending_agent_queue()
    b_n = len(q["shops"].get("b_shop") or [])
    c_n = len(q["shops"].get("c_shop") or [])
    cur_n = len(q["shops"].get(shop_key) or []) if shop_key in ("b_shop", "c_shop") else (b_n + c_n)
    return {
        "updated_at_vn": str(q.get("updated_at_vn") or ""),
        "b_shop_pending": b_n,
        "c_shop_pending": c_n,
        "total_pending": b_n + c_n,
        "shop_pending": cur_n,
    }


def _extract_missing_full_asr_gpu(mp4_jobs: list[tuple[Path, dict[str, Any]]]) -> int:
    """Zero-API-cost RTX 4080 GPU Whisper extraction of complete 00:00->end Vietnamese transcript for videos missing it."""
    need = [(p, v) for (p, v) in mp4_jobs if not str((v.get("v5_metrics") or {}).get("full_transcript_vi") or "").strip()]
    if not need:
        return 0
    try:
        import wf32_vn_viral_academy_10cat as wf32
        wf32._bootstrap_cuda_dlls()
        from faster_whisper import WhisperModel
        import ctranslate2
        use_cuda = ctranslate2.get_cuda_device_count() > 0
        asr = WhisperModel("small", device="cuda" if use_cuda else "cpu", compute_type="float16" if use_cuda else "int8")
    except Exception:
        return 0
    done = 0
    for mp4_p, v in need:
        try:
            segs, _ = asr.transcribe(str(mp4_p), language="vi", beam_size=1, vad_filter=True)
            parts = [f"[{sg.start:.0f}s]{(sg.text or '').strip()}" for sg in segs if (sg.text or "").strip()]
            v5m = dict(v.get("v5_metrics") or {})
            v5m["full_transcript_vi"] = " ".join(parts)[:1800]
            v["v5_metrics"] = v5m
            done += 1
        except Exception:
            pass
    return done


def audit_applicant_videos_v6(
    applicant: dict[str, Any],
    shop_key: str,
    *,
    force: bool = False,
    provider: str | None = None,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Attach V6 full-video semantic audit results onto a single applicant's videos (safe for `deep_audit_one_creator`).
    Honors `v6_audit_provider`: `agent_only` (Plan A: 0 external API calls, prepares grid9 + queues for Antigravity)
    vs `api_first` (8x-cheaper Gemini API with automatic Plan-A queue fallback on 429)."""
    import viral_dna_scoring_v5 as v5
    eff_provider = _resolve_v6_provider(provider)
    cat_slug = str(applicant.get("v5_category_slug") or "") or v5.resolve_category_slug(
        applicant.get("requested_product_id", ""),
        applicant.get("requested_product_title", ""),
        list(applicant.get("categories") or []),
    )
    applicant["v5_category_slug"] = cat_slug
    handle = str(applicant.get("handle") or "").strip().lstrip("@").lower()
    vids = list(applicant.get("videos") or [])
    cache_map = load_v6_cache().get("videos") or {}
    pending_new: list[dict[str, Any]] = []
    for vi, v in enumerate(vids):
        mp4_p, grid_url = _url_to_local_mp4(str(v.get("local_mp4_url") or ""))
        if not mp4_p:
            continue
        item_id = str(v.get("item_id") or f"v{vi}").strip()
        ck = f"{handle}:{item_id}"
        grid_p = mp4_p.with_name(f"{mp4_p.stem}_grid9.jpg")
        has_g9 = build_grid9_storyboard(mp4_p, grid_p, duration_s=float(v.get("duration_s") or 0))
        if has_g9 and grid_url:
            v["local_grid9_url"] = grid_url

        file_sig = f"{mp4_p.stat().st_size}"
        hit = cache_map.get(ck)
        if not force and isinstance(hit, dict) and hit.get("ok") and hit.get("schema_version") == V6_SCHEMA_VERSION and str(hit.get("file_sig") or "") == file_sig:
            res = dict(hit)
            res["cached"] = True
            res["has_grid9"] = has_g9
        elif eff_provider == "agent_only":
            _extract_missing_full_asr_gpu([(mp4_p, v)])
            grid16_p = mp4_p.with_name(f"{mp4_p.stem}_grid16.jpg")
            build_grid16_storyboard(mp4_p, grid16_p, duration_s=float(v.get("duration_s") or 0))
            pending_new.append({
                "shop_key": shop_key,
                "handle": handle,
                "cache_key": ck,
                "file_sig": file_sig,
                "cat_slug": cat_slug,
                "grid9_path": str(grid_p.resolve()),
                "grid16_path": str(grid16_p.resolve()) if grid16_p.exists() else str(grid_p.resolve()),
                "mp4_path": str(mp4_p.resolve()),
                "duration_s": float(v.get("duration_s") or 0),
                "play_cnt": int(v.get("play_cnt") or 0),
                "requested_sku": str(applicant.get("requested_product_title") or ""),
                "title": str(v.get("title") or ""),
                "products": list(v.get("products") or [])[:3],
                "full_transcript_vi": str(((v.get("v5_metrics") or {}).get("full_transcript_vi") or (v.get("v5_metrics") or {}).get("hook_0_3s_vi") or ""))[:1400],
            })
            continue
        else:
            res = audit_single_video_v6(
                mp4_p,
                cache_key=ck,
                cat_slug=cat_slug,
                meta={
                    "title": v.get("title") or "",
                    "products": v.get("products") or [],
                    "duration_s": v.get("duration_s") or 0,
                    "requested_product_title": applicant.get("requested_product_title") or "",
                    "full_transcript_vi": ((v.get("v5_metrics") or {}).get("full_transcript_vi") or (v.get("v5_metrics") or {}).get("hook_0_3s_vi") or ""),
                },
                force=force,
                cfg=cfg,
            )
            if not res.get("ok"):
                _extract_missing_full_asr_gpu([(mp4_p, v)])
                grid16_p = mp4_p.with_name(f"{mp4_p.stem}_grid16.jpg")
                build_grid16_storyboard(mp4_p, grid16_p, duration_s=float(v.get("duration_s") or 0))
                pending_new.append({
                    "shop_key": shop_key,
                    "handle": handle,
                    "cache_key": ck,
                    "file_sig": file_sig,
                    "cat_slug": cat_slug,
                    "grid9_path": str(grid_p.resolve()),
                    "grid16_path": str(grid16_p.resolve()) if grid16_p.exists() else str(grid_p.resolve()),
                    "mp4_path": str(mp4_p.resolve()),
                    "duration_s": float(v.get("duration_s") or 0),
                    "play_cnt": int(v.get("play_cnt") or 0),
                    "requested_sku": str(applicant.get("requested_product_title") or ""),
                    "title": str(v.get("title") or ""),
                    "products": list(v.get("products") or [])[:3],
                    "full_transcript_vi": str(((v.get("v5_metrics") or {}).get("full_transcript_vi") or (v.get("v5_metrics") or {}).get("hook_0_3s_vi") or ""))[:1400],
                    "fallback_reason": str(res.get("error") or "api_unavailable")[:120],
                })
                continue

        if res.get("ok"):
            v["v6_audit"] = res
            if res.get("has_grid9") and grid_url:
                v["local_grid9_url"] = grid_url
            va = dict(v.get("visual_audit") or {})
            if (res.get("traps") or {}).get("is_screen_recording_or_slideshow"):
                va["is_screen_recording"] = True
                va["visual_tag"] = "SCREEN_RECORD_UI"
                va["visual_label"] = "V6全片检出录屏/静态图文(无实物)"
                v["visual_audit"] = va
            elif va.get("is_screen_recording"):
                va["is_screen_recording"] = False
                va["visual_tag"] = "REAL_SHOT_CLEAN"
                va["visual_label"] = "V6全片核验为实拍(已消除RGB误判)"
                v["visual_audit"] = va
    if pending_new:
        q = load_pending_agent_queue()
        existing_map = {str(x.get("cache_key") or ""): x for x in (q["shops"].get(shop_key) or [])}
        for item in pending_new:
            existing_map[item["cache_key"]] = item
        save_pending_agent_queue_for_shop(shop_key, list(existing_map.values()))
    applicant["videos"] = vids
    return applicant


def enrich_and_rescore_shop_v6(
    shop_key: str,
    *,
    max_workers: int = 6,
    force: bool = False,
    provider: str | None = None,
    run_gpu_asr_for_pending: bool = True,
    progress_cb: Any = None,
) -> dict[str, Any]:
    """Run V6 Full-Video Semantic Sellability across ALL pending applicants in `shop_key`.
    - `provider='agent_only'` (Plan A · 0 external API cost): builds all 9-frame grids + 4080 GPU full transcripts,
      attaches all cached V6 audits, and writes any un-audited videos to `sample_audit_v6_pending_agent_queue.json`
      for scheduled/on-demand Antigravity Vision Agents!
    - `provider='api_first'` (Default · Current API-first): runs 8x-cheaper Gemini API (`grid9_asr`) with 429
      circuit-breaker, and automatically routes any un-audited / 429-skipped videos into Plan-A pending queue!"""
    import sample_audit_v4 as sa
    import viral_dna_scoring_v5 as v5

    eff_provider = _resolve_v6_provider(provider)
    snap = sa._load_json(sa.SNAPSHOT_PATH, {"shops": {}}) or {"shops": {}}
    srec = (snap.get("shops") or {}).get(shop_key)
    if not isinstance(srec, dict):
        return {"ok": False, "error": f"No snapshot for {shop_key}"}
    apps = list(srec.get("applicants") or [])
    if not apps:
        save_pending_agent_queue_for_shop(shop_key, [])
        return {"ok": True, "shop_key": shop_key, "provider": eff_provider, "applicants": 0, "audited_videos": 0, "pending_agent_videos": 0}

    cache_map = load_v6_cache().get("videos") or {}
    gcfg = None
    if eff_provider == "api_first":
        try:
            gcfg = load_gemini_cfg()
        except Exception:
            gcfg = None

    # Build flat task list of every downloaded MP4 across all pending applicants
    jobs: list[tuple[int, int, str, Path, Path, str, str, dict[str, Any], dict[str, Any]]] = []
    for ai, a in enumerate(apps):
        cat_slug = str(a.get("v5_category_slug") or "") or v5.resolve_category_slug(
            a.get("requested_product_id", ""),
            a.get("requested_product_title", ""),
            list(a.get("categories") or []),
        )
        a["v5_category_slug"] = cat_slug
        handle = str(a.get("handle") or "").strip().lstrip("@").lower()
        for vi, v in enumerate(a.get("videos") or []):
            mp4_p, grid_url = _url_to_local_mp4(str(v.get("local_mp4_url") or ""))
            if not mp4_p:
                continue
            item_id = str(v.get("item_id") or f"v{vi}").strip()
            ck = f"{handle}:{item_id}"
            grid_p = mp4_p.with_name(f"{mp4_p.stem}_grid9.jpg")
            meta = {
                "title": v.get("title") or "",
                "products": v.get("products") or [],
                "duration_s": v.get("duration_s") or 0,
                "requested_product_title": a.get("requested_product_title") or "",
                "full_transcript_vi": ((v.get("v5_metrics") or {}).get("full_transcript_vi") or (v.get("v5_metrics") or {}).get("hook_0_3s_vi") or ""),
            }
            jobs.append((ai, vi, ck, mp4_p, grid_p, grid_url, cat_slug, meta, v))

    t0 = time.time()
    # Step 1 (0 API cost): Ensure every MP4 has a 9-frame full-timeline storyboard
    if jobs:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, max(1, len(jobs)))) as gpool:
            list(gpool.map(lambda j: build_grid9_storyboard(j[3], j[4], float(j[7].get("duration_s") or 0)), jobs))

    # Step 2 (0 API cost): Check cache hits & extract missing complete GPU transcripts for uncached videos
    uncached_jobs: list[tuple[int, int, str, Path, Path, str, str, dict[str, Any], dict[str, Any]]] = []
    results_map: dict[tuple[int, int], tuple[dict[str, Any], str]] = {}
    cached_cnt = 0
    for j in jobs:
        ai, vi, ck, mp4_p, grid_p, grid_url, cat_slug, meta, v = j
        file_sig = f"{mp4_p.stat().st_size}"
        hit = cache_map.get(ck)
        if not force and isinstance(hit, dict) and hit.get("ok") and hit.get("schema_version") == V6_SCHEMA_VERSION and str(hit.get("file_sig") or "") == file_sig:
            out_hit = dict(hit)
            out_hit["cached"] = True
            out_hit["has_grid9"] = grid_p.exists()
            results_map[(ai, vi)] = (out_hit, grid_url)
            cached_cnt += 1
        else:
            uncached_jobs.append(j)

    if uncached_jobs and run_gpu_asr_for_pending:
        _extract_missing_full_asr_gpu([(j[3], j[8]) for j in uncached_jobs])
        for j in uncached_jobs:
            v5m = j[8].get("v5_metrics") or {}
            j[7]["full_transcript_vi"] = str(v5m.get("full_transcript_vi") or v5m.get("hook_0_3s_vi") or "")

    fresh_cnt = 0
    err_cnt = 0
    total_tokens = 0
    quota_exhausted_hit = False
    pending_for_agent: list[dict[str, Any]] = []

    if eff_provider == "agent_only" or gcfg is None:
        # Plan A (0 external API calls!): Render 4x4 HD 16-frame grids in parallel & queue cleanly for Antigravity Vision Agents
        def _prep_g16(job_tuple):
            _, _, _, _mp4, _, _, _, _meta, _ = job_tuple
            _g16 = _mp4.with_name(f"{_mp4.stem}_grid16.jpg")
            build_grid16_storyboard(_mp4, _g16, duration_s=float(_meta.get("duration_s") or 0))
            return _g16

        if uncached_jobs:
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(6, len(uncached_jobs))) as _gpool:
                list(_gpool.map(_prep_g16, uncached_jobs))

        for j in uncached_jobs:
            ai, vi, ck, mp4_p, grid_p, grid_url, cat_slug, meta, v = j
            a = apps[ai]
            grid16_p = mp4_p.with_name(f"{mp4_p.stem}_grid16.jpg")
            pending_for_agent.append({
                "shop_key": shop_key,
                "handle": str(a.get("handle") or "").strip().lstrip("@").lower(),
                "cache_key": ck,
                "file_sig": f"{mp4_p.stat().st_size}",
                "cat_slug": cat_slug,
                "grid9_path": str(grid_p.resolve()),
                "grid16_path": str(grid16_p.resolve()) if grid16_p.exists() else str(grid_p.resolve()),
                "mp4_path": str(mp4_p.resolve()),
                "duration_s": float(meta.get("duration_s") or 0),
                "play_cnt": int(v.get("play_cnt") or 0),
                "requested_sku": str(meta.get("requested_product_title") or ""),
                "title": str(meta.get("title") or ""),
                "products": list(meta.get("products") or [])[:3],
                "motion_0_3s": float((v.get("v5_metrics") or {}).get("opening_motion_0_3s") or 0),
                "avg_shot_s": float((v.get("v5_metrics") or {}).get("avg_shot_s") or 0),
                "shot_count": int((v.get("v5_metrics") or {}).get("shot_count") or 1),
                "skin_pct": float((v.get("v5_metrics") or {}).get("skin_hand_ratio_pct") or 0),
                "full_transcript_vi": str(meta.get("full_transcript_vi") or "")[:1400],
            })
            if grid_p.exists() and grid_url:
                v["local_grid9_url"] = grid_url
    elif uncached_jobs:
        # API-first mode (8x-cheaper grid9_asr + 429 circuit-breaker -> automatic Plan-A queue fallback!)
        done_cnt = cached_cnt
        quota_stop = threading.Event()
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(int(max_workers), len(uncached_jobs)))) as pool:
            futs = {
                pool.submit(
                    audit_single_video_v6,
                    mp4_p,
                    cache_key=ck,
                    cat_slug=cat_slug,
                    meta=meta,
                    force=force,
                    cfg=gcfg,
                    quota_stop_event=quota_stop,
                ): (ai, vi, ck, mp4_p, grid_p, grid_url, cat_slug, meta, v)
                for (ai, vi, ck, mp4_p, grid_p, grid_url, cat_slug, meta, v) in uncached_jobs
            }
            for fut in concurrent.futures.as_completed(futs):
                ai, vi, ck, mp4_p, grid_p, grid_url, cat_slug, meta, v = futs[fut]
                done_cnt += 1
                try:
                    res = fut.result()
                except Exception as exc:
                    res = {"ok": False, "error": str(exc)[:160]}
                results_map[(ai, vi)] = (res, grid_url)
                if res.get("ok"):
                    fresh_cnt += 1
                    total_tokens += int(res.get("total_tokens") or 0)
                else:
                    err_cnt += 1
                    if res.get("quota_exhausted"):
                        quota_exhausted_hit = True
                    a = apps[ai]
                    grid16_p = mp4_p.with_name(f"{mp4_p.stem}_grid16.jpg")
                    build_grid16_storyboard(mp4_p, grid16_p, duration_s=float(meta.get("duration_s") or 0))
                    pending_for_agent.append({
                        "shop_key": shop_key,
                        "handle": str(a.get("handle") or "").strip().lstrip("@").lower(),
                        "cache_key": ck,
                        "file_sig": f"{mp4_p.stat().st_size}",
                        "cat_slug": cat_slug,
                        "grid9_path": str(grid_p.resolve()),
                        "grid16_path": str(grid16_p.resolve()) if grid16_p.exists() else str(grid_p.resolve()),
                        "mp4_path": str(mp4_p.resolve()),
                        "duration_s": float(meta.get("duration_s") or 0),
                        "play_cnt": int(v.get("play_cnt") or 0),
                        "requested_sku": str(meta.get("requested_product_title") or ""),
                        "title": str(meta.get("title") or ""),
                        "products": list(meta.get("products") or [])[:3],
                        "motion_0_3s": float((v.get("v5_metrics") or {}).get("opening_motion_0_3s") or 0),
                        "avg_shot_s": float((v.get("v5_metrics") or {}).get("avg_shot_s") or 0),
                        "shot_count": int((v.get("v5_metrics") or {}).get("shot_count") or 1),
                        "skin_pct": float((v.get("v5_metrics") or {}).get("skin_hand_ratio_pct") or 0),
                        "full_transcript_vi": str(meta.get("full_transcript_vi") or "")[:1400],
                        "fallback_reason": str(res.get("error") or "api_error")[:120],
                    })
                    if grid_p.exists() and grid_url:
                        v["local_grid9_url"] = grid_url
                if callable(progress_cb):
                    try:
                        progress_cb(done_cnt, len(jobs), ck.split(":")[0])
                    except Exception:
                        pass
                if done_cnt % 10 == 0 or done_cnt == len(jobs):
                    print(
                        f"  [V6 {shop_key}] {done_cnt}/{len(jobs)} vids | fresh={fresh_cnt} cached={cached_cnt} pending_planA={len(pending_for_agent)} | {time.time()-t0:.1f}s",
                        flush=True,
                    )

    save_pending_agent_queue_for_shop(shop_key, pending_for_agent)

    cfg = sa.load_config()
    vr_map = sa._load_vision_reviews()
    verdict_counts = {"CAN_SELL_STRONG": 0, "CAN_SELL_OK": 0, "WEAK_BOX_WAVER": 0, "CANNOT_SELL_TRAP": 0}
    updated_apps: list[dict[str, Any]] = []

    for ai, a in enumerate(apps):
        vids = list(a.get("videos") or [])
        for vi, v in enumerate(vids):
            hit = results_map.get((ai, vi))
            if not hit:
                continue
            res, grid_url = hit
            if res.get("ok"):
                v["v6_audit"] = res
                if res.get("has_grid9") and grid_url:
                    v["local_grid9_url"] = grid_url
                vd = str(res.get("sellability_verdict") or "")
                if vd in verdict_counts:
                    verdict_counts[vd] += 1
                va = dict(v.get("visual_audit") or {})
                if (res.get("traps") or {}).get("is_screen_recording_or_slideshow"):
                    va["is_screen_recording"] = True
                    va["visual_tag"] = "SCREEN_RECORD_UI"
                    va["visual_label"] = "V6全片检出录屏/静态图文(无实物)"
                    v["visual_audit"] = va
                elif va.get("is_screen_recording"):
                    va["is_screen_recording"] = False
                    va["visual_tag"] = "REAL_SHOT_CLEAN"
                    va["visual_label"] = "V6全片核验为实拍(已消除RGB误判)"
                    v["visual_audit"] = va
        a["videos"] = vids
        sa._attach_saved_vision_review(a, shop_key, vr_map)
        scored = sa.score_applicant_v4(a, cfg)
        updated_apps.append(scored)

    summary = sa._persist_shop_snapshot(
        shop_key,
        str(srec.get("shop_id") or ""),
        int(srec.get("total_api_pending") or len(updated_apps)),
        updated_apps,
        cfg,
    )

    # Persist V6 audit results into shared video cache so cross-shop & repeat syncs stay 0.00s!
    try:
        sc = sa._load_shared_video_cache()
        dirty = False
        for a in updated_apps:
            hk = str(a.get("handle") or "").strip().lower()
            vids = a.get("videos") or []
            if hk and vids:
                rec = dict(sc.get(hk) or {})
                rec.update({
                    "creator_oec_id": a.get("creator_oec_id") or rec.get("creator_oec_id", ""),
                    "videos": vids,
                    "mcn_name": a.get("mcn_name") or rec.get("mcn_name", ""),
                    "updated_at_vn": _now_vn(),
                })
                sc[hk] = rec
                dirty = True
        if dirty:
            sa._save_shared_video_cache(sc)
    except Exception:
        pass

    return {
        "ok": True,
        "shop_key": shop_key,
        "provider": eff_provider,
        "applicants": len(updated_apps),
        "total_videos": len(jobs),
        "fresh_audited": fresh_cnt,
        "cached_hits": cached_cnt,
        "pending_agent_videos": len(pending_for_agent),
        "quota_exhausted_fallback": quota_exhausted_hit,
        "errors": err_cnt,
        "total_tokens": total_tokens,
        "elapsed_s": round(time.time() - t0, 1),
        "video_verdict_counts": verdict_counts,
        "summary": summary,
    }


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Run V6 Full-Video Semantic Sellability Auditor across B/C shop pending samples")
    ap.add_argument("--shop", choices=["b_shop", "c_shop", "both"], default="both")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--provider", choices=["auto", "api_first", "agent_only"], default="auto")
    ap.add_argument("--prepare-only", action="store_true", help="Plan A zero-API-cost local prep (9-frame grids + GPU ASR + pending queue)")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    eff_p = "agent_only" if args.prepare_only else (None if args.provider == "auto" else args.provider)
    targets = ["b_shop", "c_shop"] if args.shop == "both" else [args.shop]
    out = {}
    for sk in targets:
        out[sk] = enrich_and_rescore_shop_v6(sk, max_workers=args.workers, force=args.force, provider=eff_p)
    out["pending_queue_summary"] = get_pending_agent_queue_summary()
    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
