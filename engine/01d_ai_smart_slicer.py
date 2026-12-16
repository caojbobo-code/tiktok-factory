#!/usr/bin/env python3
"""Step 1D: Multimodal AI Storyboard Smart Slicer, Same-Product Inspector & Auto-Recolor Router.

Ultra-low-token architecture (~1,600 tokens per whole video -> ~0.15 RMB/day for 30 raw videos -> 500 remixed ads!):
  1. Samples 1 frame per second (or adaptive step for >24s videos), stamps exact [03.0s] timecode badges on each frame,
     and packs the whole video into ONE 4-column Storyboard Contact Sheet JPEG.
  2. Sends Image 1 (official white-bg product_identity.png) + Image 2 (Timestamped Storyboard) in a SINGLE VLM call.
     Supports:
       - Google Gemini 2.5 Flash (OpenAI-compatible endpoint or native)
       - Aliyun Bailian / DashScope (qwen-vl-max / qwen2.5-vl-72b-instruct)
       - SiliconFlow (Qwen/Qwen2.5-VL-72B-Instruct)
       - OpenAI (gpt-4o-mini / gpt-4o)
       - Local Ollama (qwen2.5vl:3b / qwen2.5vl:7b on 127.0.0.1:11434, 0 tokens)
  3. Even on continuous 1-take selfie videos without camera cuts, slices exact [start, end] semantic action beats:
       - 01_hook_pain (old razor / pain contrast)
       - 02_action_demo (shaving brow/peach-fuzz/stubble with matching dual-ended mold)
       - 03_proof_result (shaved hair/stubble on palm/tissue/blade or smooth skin result)
       - 04_product_closeup (holding up matching dual-ended razor / safety guard / caps closeup)
  4. If VLM detects a matching dual-ended razor in pink/blue/green/cyan, automatically triggers HSV handle recolor
     (01c_recolor_product.py) to convert it into our target color (#A993E6) before entering hero slots!
"""
from __future__ import annotations

import argparse
import base64
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "workflows"))
try:
    import silent_win  # noqa: F401 - prevent flashing CMD windows during ffmpeg slicing
except Exception:
    pass
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config/ai_vision.json"
FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()

PROVIDER_PRESETS = {
    "gemini": {
        "name": "★推荐1：Google Gemini 3.5 Flash Lite (视觉极速1.7s·原生JSON·免费额度)",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "model": "gemini-3.5-flash-lite",
    },
    "dashscope": {
        "name": "★推荐2：阿里百炼 Qwen-VL-Max 旗舰版 (国内直连顶配·约2毛/天)",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
        "model": "qwen-vl-max-latest",
    },
    "siliconflow": {
        "name": "硅基流动 Qwen2.5-VL-72B-Instruct (720亿参数满血版)",
        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
        "model": "Qwen/Qwen2.5-VL-72B-Instruct",
    },
    "openai": {
        "name": "OpenAI GPT-4o (旗舰视觉高精度)",
        "base_url": "https://api.openai.com/v1/chat/completions",
        "model": "gpt-4o-mini",
    },
    "ollama": {
        "name": "本机离线 Ollama (4080跑 qwen2.5vl:7b · 0 Token)",
        "base_url": "http://127.0.0.1:11434/v1/chat/completions",
        "model": "qwen2.5vl:7b",
    },
}

GEMINI_RECOMMENDED_MODELS = [
    {"id": "gemini-3.5-flash-lite", "label": "gemini-3.5-flash-lite · 极速推荐(1.7s)"},
    {"id": "gemini-3.5-flash", "label": "gemini-3.5-flash · 高精旗舰"},
    {"id": "gemini-3.1-flash-lite", "label": "gemini-3.1-flash-lite · 轻量稳定"},
    {"id": "gemini-flash-latest", "label": "gemini-flash-latest · 官方最新"},
]

OLLAMA_RECOMMENDED_MODELS = [
    {"id": "qwen2.5vl:7b", "label": "qwen2.5vl:7b · 4080推荐(6GB)"},
    {"id": "qwen2.5vl:3b", "label": "qwen2.5vl:3b · 极速轻量(3GB)"},
    {"id": "qwen3-vl:8b", "label": "qwen3-vl:8b · 新一代视觉(6.5GB)"},
    {"id": "qwen2.5vl:32b", "label": "qwen2.5vl:32b · 高精大模型"},
]


def load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def load_vision_config() -> dict:
    default_cfg = {
        "mode": "rule",
        "provider": "ollama",
        "base_url": PROVIDER_PRESETS["ollama"]["base_url"],
        "model": PROVIDER_PRESETS["ollama"]["model"],
        "api_key": os.environ.get("VLM_API_KEY", ""),
        "concurrency": 2,
    }
    if CONFIG_PATH.exists():
        try:
            saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            default_cfg.update({k: v for k, v in saved.items() if v is not None})
        except Exception:
            pass
    default_cfg["concurrency"] = max(1, min(8, int(default_cfg.get("concurrency", 2) or 2)))
    # Auto-migrate retired Gemini models (Google returns 404 for these on new accounts)
    if default_cfg.get("provider") == "gemini" and str(default_cfg.get("model", "")).strip() in ("", "gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash", "gemini-2.0-flash-lite"):
        default_cfg["model"] = "gemini-3.5-flash-lite"
    if default_cfg.get("mode") not in ("rule", "vlm"):
        default_cfg["mode"] = "vlm" if default_cfg.get("api_key") else "rule"
    return default_cfg


def probe_duration(path: Path) -> float:
    res = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr)
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def build_timestamped_storyboard(mp4: Path, dur: float, tmp_dir: Path) -> tuple[Image.Image, float]:
    """Sample up to 24 frames across the video, stamp exact [04.5s] timecodes, and tile into a 4-col storyboard."""
    step = max(1.0, round(dur / 24.0, 2))
    timestamps = []
    t = 0.3
    while t < max(0.5, dur - 0.2) and len(timestamps) < 24:
        timestamps.append(round(t, 1))
        t += step

    tw, th = 216, 384
    cols = 4
    rows = max(1, math.ceil(len(timestamps) / cols))
    sheet = Image.new("RGB", (cols * tw, rows * th), (16, 18, 24))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 22)
    except Exception:
        font = ImageFont.load_default()

    for idx, ts in enumerate(timestamps):
        fp = tmp_dir / f"sb_{idx:02d}.jpg"
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(mp4), "-frames:v", "1", str(fp)],
            check=False,
        )
        if fp.exists():
            im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            fp.unlink(missing_ok=True)
            x0 = (idx % cols) * tw
            y0 = (idx // cols) * th
            sheet.paste(im, (x0, y0))
            label = f"{ts:04.1f}s"
            draw.rectangle([x0 + 6, y0 + 6, x0 + 84, y0 + 36], fill=(0, 0, 0))
            draw.text((x0 + 12, y0 + 9), label, fill=(255, 230, 50), font=font)

    return sheet, step


def img_to_b64(img: Image.Image, max_w: int = 864, quality: int = 82) -> str:
    im = img.copy()
    if im.width > max_w:
        im = im.resize((max_w, int(im.height * (max_w / im.width))), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _build_failover_chain(cfg: dict) -> list[dict]:
    """Build ordered 3-tier VLM failover chain: Primary -> Aliyun Bailian DashScope (Qwen-VL) -> Local Ollama (4080)."""
    chain: list[dict] = [dict(cfg)]
    seen = {(str(cfg.get("provider") or ""), str(cfg.get("model") or ""))}

    # Explicit fallback_providers list in config/ai_vision.json
    for fb in (cfg.get("fallback_providers") or []):
        if not isinstance(fb, dict):
            continue
        prov = str(fb.get("provider") or "").strip()
        model = str(fb.get("model") or PROVIDER_PRESETS.get(prov, {}).get("model") or "").strip()
        base_url = str(fb.get("base_url") or PROVIDER_PRESETS.get(prov, {}).get("base_url") or "").strip()
        key = str(fb.get("api_key") or "").strip()
        if prov == "dashscope" and not key:
            key = os.environ.get("DASHSCOPE_API_KEY", "").strip()
        if prov != "ollama" and not key:
            continue
        if (prov, model) not in seen and base_url:
            seen.add((prov, model))
            chain.append({"provider": prov, "base_url": base_url, "model": model, "api_key": key})

    # Implicit Tier 2: Aliyun Bailian / DashScope Qwen-VL (from config dashscope_api_key or env DASHSCOPE_API_KEY)
    ds_key = str(cfg.get("dashscope_api_key") or os.environ.get("DASHSCOPE_API_KEY") or "").strip()
    ds_model = str(cfg.get("dashscope_model") or PROVIDER_PRESETS["dashscope"]["model"]).strip()
    if ds_key and ("dashscope", ds_model) not in seen:
        seen.add(("dashscope", ds_model))
        chain.append({
            "provider": "dashscope",
            "base_url": PROVIDER_PRESETS["dashscope"]["base_url"],
            "model": ds_model,
            "api_key": ds_key,
        })

    # Implicit Tier 3A: Local RTX 4080 SUPER llama-server Qwen2.5-VL-7B ($0 GPU vision server!)
    if ("local_vlm_4080", "qwen2.5-vl-7b-4080") not in seen:
        seen.add(("local_vlm_4080", "qwen2.5-vl-7b-4080"))
        chain.append({
            "provider": "local_vlm_4080",
            "base_url": "http://127.0.0.1:11435/v1/chat/completions",
            "model": "qwen2.5-vl-7b-4080",
            "api_key": "local-4080",
            "_probe_local_4080": True,
        })

    # Implicit Tier 3B: Local 4080 Ollama ($0 fallback when enabled & reachable)
    if cfg.get("ollama_fallback_enabled", True) and ("ollama", str(cfg.get("ollama_model") or "qwen2.5vl:7b")) not in seen:
        ol_model = str(cfg.get("ollama_model") or "qwen2.5vl:7b").strip()
        chain.append({
            "provider": "ollama",
            "base_url": PROVIDER_PRESETS["ollama"]["base_url"],
            "model": ol_model,
            "api_key": "ollama",
            "_probe_local": True,
        })
    return chain


def _is_ollama_up() -> bool:
    try:
        req = urllib.request.Request("http://127.0.0.1:11434/api/tags", method="GET")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=1.5) as r:
            return r.status == 200
    except Exception:
        return False


def is_local_4080_vlm_up() -> bool:
    """Check if local RTX 4080 Qwen2.5-VL-7B llama-server is healthy on 127.0.0.1:11435."""
    try:
        req = urllib.request.Request("http://127.0.0.1:11435/health", method="GET")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=1.2) as r:
            body = json.loads(r.read().decode("utf-8", errors="ignore"))
            return r.status == 200 and body.get("status") in ("ok", "no slot available")
    except Exception:
        return False


def call_local_4080_vlm_json(prompt: str, images_b64: list[str], timeout: int = 90) -> tuple[dict, dict]:
    """Direct $0 high-speed call to local RTX 4080 SUPER Qwen2.5-VL-7B server (bypasses system proxy!)."""
    local_cfg = {
        "provider": "local_vlm_4080",
        "base_url": "http://127.0.0.1:11435/v1/chat/completions",
        "model": "qwen2.5-vl-7b-4080",
        "api_key": "local-4080",
    }
    return _call_vlm_json_single(prompt, images_b64, local_cfg, timeout=timeout, retries=1)


def _call_vlm_json_single(prompt: str, images_b64: list[str], cfg: dict, timeout: int = 75, retries: int = 2) -> tuple[dict, dict]:
    """Single-provider VLM JSON caller (Gemini native or OpenAI-compatible DashScope/Qwen-VL/Ollama)."""
    api_key = cfg.get("api_key") or "ollama"
    base_url = cfg.get("base_url", "").rstrip("/")
    model = cfg.get("model", "gemini-3.5-flash-lite")

    is_gemini = cfg.get("provider") == "gemini" or ("generativelanguage.googleapis.com" in base_url and "/openai" not in base_url)
    if is_gemini:
        root_url = "https://generativelanguage.googleapis.com/v1beta"
        url = f"{root_url}/models/{model}:generateContent?key={api_key}"
        parts: list[dict] = [{"text": prompt}]
        for b64 in images_b64:
            parts.append({"inline_data": {"mime_type": "image/jpeg", "data": b64}})
        g_payload = {
            "contents": [{"parts": parts}],
            "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
        }
        req_data = json.dumps(g_payload).encode("utf-8")
        req_headers = {"Content-Type": "application/json", "User-Agent": "TikTokFactory/2.0"}
    else:
        url = base_url
        content_items: list[dict] = [{"type": "text", "text": prompt}]
        for b64 in images_b64:
            content_items.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})
        payload = {
            "model": model,
            "temperature": 0.1,
            "messages": [{"role": "user", "content": content_items}],
        }
        if cfg.get("provider") == "local_vlm_4080":
            payload["response_format"] = {"type": "json_object"}
            payload["max_tokens"] = 512
        req_data = json.dumps(payload).encode("utf-8")
        req_headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "TikTokFactory/2.0",
        }

    raw_resp = None
    is_local_url = ("127.0.0.1" in url) or ("localhost" in url)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({})) if is_local_url else None
    for attempt in range(1, max(1, retries) + 1):
        req = urllib.request.Request(url, data=req_data, headers=req_headers, method="POST")
        try:
            ctx_resp = opener.open(req, timeout=timeout) if opener else urllib.request.urlopen(req, timeout=timeout)
            with ctx_resp as resp:
                raw_resp = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            err_raw = e.read().decode("utf-8", errors="replace")
            detail = err_raw[:240]
            try:
                j = json.loads(err_raw)
                detail = ((j.get("error") or {}).get("message") or detail)[:260]
            except Exception:
                pass
            # Don't waste time retrying hard monthly spending cap errors
            if "spending cap" in detail.lower() or "quota" in detail.lower():
                raise RuntimeError(f"HTTP {e.code} ({model}): {detail}") from e
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(1.5 * attempt)
                continue
            raise RuntimeError(f"HTTP {e.code} ({model}): {detail}") from e
        except Exception as e:
            if attempt < retries:
                time.sleep(1.5 * attempt)
                continue
            raise RuntimeError(f"请求失败 ({model}): {e}") from e

    assert raw_resp is not None
    if is_gemini:
        um = raw_resp.get("usageMetadata") or {}
        usage = {
            "provider": "gemini",
            "model": model,
            "prompt_tokens": um.get("promptTokenCount", 0),
            "completion_tokens": um.get("candidatesTokenCount", 0),
        }
        content = raw_resp["candidates"][0]["content"]["parts"][0]["text"]
    else:
        usage = dict(raw_resp.get("usage") or {})
        usage["provider"] = cfg.get("provider") or "openai_compat"
        usage["model"] = model
        content = raw_resp["choices"][0]["message"]["content"]

    cleaned = re.sub(r"^```(?:json)?|```$", "", content.strip(), flags=re.MULTILINE).strip()
    m = re.search(r"\{.*\}", cleaned, re.S)
    if not m:
        raise ValueError(f"Unparseable VLM JSON: {content[:200]}")
    raw_json = m.group(0)
    try:
        return json.loads(raw_json), usage
    except json.JSONDecodeError:
        try:
            obj, _end = json.JSONDecoder().raw_decode(raw_json)
            if isinstance(obj, dict):
                return obj, usage
        except Exception:
            pass
        repaired = re.sub(r",\s*([}\]])", r"\1", raw_json)
        repaired = re.sub(r'("\s*)\n(\s*")', r'\1,\n\2', repaired)
        return json.loads(repaired), usage


def _call_vlm_json(prompt: str, images_b64: list[str], cfg: dict, timeout: int = 75, retries: int = 2) -> tuple[dict, dict]:
    """Unified VLM caller with automatic 3-tier failover: Primary (Gemini) -> Aliyun Bailian Qwen-VL -> Local 4080 Ollama."""
    chain = _build_failover_chain(cfg)
    errors: list[str] = []
    for idx, node in enumerate(chain):
        if node.get("_probe_local_4080") and not is_local_4080_vlm_up():
            continue
        if node.get("_probe_local") and not _is_ollama_up():
            continue
        try:
            if idx > 0:
                print(f"[VLM 自动切换] 主模型异常 -> 自动切换至 {node.get('provider')}:{node.get('model')}", flush=True)
            return _call_vlm_json_single(prompt, images_b64, node, timeout=timeout, retries=retries)
        except Exception as exc:
            errors.append(f"{node.get('provider')}/{node.get('model')}: {exc}")
            continue
    raise RuntimeError(" | ".join(errors) if errors else "No VLM provider configured")


def test_vision_connection(cfg: dict | None = None) -> dict:
    import time
    t0 = time.time()
    c = cfg or load_vision_config()
    if c.get("provider") != "ollama" and not c.get("api_key"):
        return {"ok": False, "error": "请先粘贴 API Key 并保存"}
    tiny = Image.new("RGB", (64, 64), (169, 147, 230))
    b64 = img_to_b64(tiny, 64, 80)
    parsed, usage = _call_vlm_json(
        'Inspect this solid color square and reply ONLY with JSON: {"ok": true, "color": "purple"}',
        [b64],
        c,
        timeout=25,
    )
    return {
        "ok": True,
        "latency_s": round(time.time() - t0, 2),
        "model": c.get("model"),
        "reply": parsed,
        "usage": usage,
    }


def query_storyboard_vlm(identity_img: Image.Image, storyboard_img: Image.Image, dur: float, profile: dict, cfg: dict) -> tuple[list[dict], dict | None, dict]:
    target_hex = profile.get("target_color_hex", "#A993E6")
    prices = profile.get("prices_vnd") or {}
    price_str = ", ".join(f"{k}={v}" for k, v in prices.items()) if prices else "1=17.000₫, 2=32.000₫"
    is_razor = "dao cạo" in (profile.get("product_name_vi") or "").lower() or "修眉刀" in (profile.get("product_name_zh") or "")

    if is_razor:
        prompt = (
            f"You are a RUTHLESS TikTok e-commerce video QA inspector and precision editor.\n"
            f"Image 1 is our OFFICIAL HERO PRODUCT: {profile.get('product_name_zh')} ({profile.get('product_name_vi')}), target color {target_hex}, prices: {price_str}.\n"
            f"Image 2 is a timestamped storyboard (0.0s to {dur:.1f}s) of a candidate video.\n\n"
            f"TASK A — STRICT CLEAN-FRAME ATOMIC SHOT SLICING:\n"
            f"ONLY extract 1.6s-6.0s segments that are 100% VISUALLY CLEAN and EXACTLY match one of these fine action subtags:\n"
            f"- 01_hook_pain / oldpain: visibly showing an OLD/wrong razor or bare metal blade contrast.\n"
            f"- 02_action_demo / brow: actively shaving female EYEBROW with the exact slim dual-ended razor mold.\n"
            f"- 02_action_demo / fuzz: actively shaving facial PEACH FUZZ / cheek / arm / leg hair with the exact slim dual-ended razor mold.\n"
            f"- 02_action_demo / stubble: actively shaving male BEARD / mustache / jaw / nose-edge hair with the exact slim dual-ended razor mold.\n"
            f"- 02_action_demo / safetest: rubbing the safety-mesh blade directly on PALM or BACK OF HAND to prove it does not cut skin.\n"
            f"- 03_proof_result / hairproof: visibly showing shaved hair/stubble pile on palm, fingers, tissue, or blade tip.\n"
            f"- 03_proof_result / smoothskin: clean close-up of smooth shaved brow/skin right after shaving.\n"
            f"- 04_product_closeup / dualhead: clear macro closeup of our slim dual-ended razor (safety guard / large & small blades).\n"
            f"- 04_product_closeup / twopack: holding 2 purple dual-ended razors or translucent frosted caps / packaging.\n\n"
            f"ZERO-TOLERANCE REJECTION RULES (DO NOT EXTRACT THESE SEGMENTS!):\n"
            f"1. REJECT any frame with baked-in foreign subtitles/captions (English, Indonesian, Thai, Tagalog, Chinese text) ANYWHERE on screen (TOP, MIDDLE, or BOTTOM)!\n"
            f"2. REJECT any frame with picture-in-picture (PiP) overlay faces, reaction boxes, split-screen borders, or CapCut floral templates!\n"
            f"3. REJECT idle talking-head segments where the creator is just speaking without demonstrating the razor or proof!\n"
            f"4. REJECT ANY WRONG TOOL — NEVER accept makeup brushes (spoolies/angled brow brushes), cylindrical electric/LED eyebrow trimmers/pens, tweezers, scissors, single-blade razors, or unrelated cosmetics in ANY slot!\n"
            f"5. If a clean segment shows the EXACT slim manual dual-ended razor mold in pink/blue/green/cyan, set \"needs_recolor\": true.\n\n"
            f"Reply ONLY with valid JSON:\n"
            f'{{"segments": [{{"start": 0.5, "end": 3.5, "slot": "02_action_demo", "subtag": "brow", "same_mold": true, "has_dirty_text": false, "has_pip": false, "detected_color": "purple", "needs_recolor": false, "reason": "short zh"}}]}}'
        )
    else:
        prompt = (
            f"You are a precision TikTok e-commerce video editor and QA inspector.\n"
            f"Image 1 is our OFFICIAL HERO PRODUCT: {profile.get('product_name_zh')} ({profile.get('product_name_vi')}), prices: {price_str}.\n"
            f"Image 2 is a timestamped storyboard (0.0s to {dur:.1f}s) of a candidate demonstration video for this product.\n\n"
            f"TASK — CLEAN ATOMIC SHOT SLICING (extract 2 to 6 strong 1.8s-6.0s segments):\n"
            f"Classify each clean visual segment into one of these 4 exact slots:\n"
            f"- 01_hook_pain / pain: showing the everyday mess, grease, dirty old tool/sponge, or problem before using the hero product.\n"
            f"- 02_action_demo / demo: hands actively demonstrating or using the hero product ({profile.get('product_name_zh')}) on a real surface/object.\n"
            f"- 03_proof_result / proof: clear visual result, sparkling clean finish, easy rinsing, before/after payoff, or durability proof.\n"
            f"- 04_product_closeup / closeup: clear close-up of the hero product texture, structure, weave/material, or multi-piece stack/bundle.\n\n"
            f"QUALITY RULES (STRICT ZERO FOREIGN TEXT):\n"
            f"1. Skip idle talking-head frames where the product is not shown.\n"
            f"2. STRICT ZERO-TEXT GATE: If ANY English, Thai, Tagalog, Spanish, Chinese, or Indonesian baked-in caption, title banner, TikTok comment reply box, price sticker, or watermark appears ANYWHERE in the segment (top, middle, bottom, or corner), you MUST set has_dirty_text=true so it is rejected! Only set has_dirty_text=false when the frame is 100% pure clean video footage with ZERO text overlays.\n"
            f"3. Set has_pip=true for any split-screen, picture-in-picture, or reaction box.\n"
            f"4. Set same_mold=true whenever the segment clearly shows the same type of product as Image 1, and needs_recolor=false.\n\n"
            f"Reply ONLY with valid JSON:\n"
            f'{{"segments": [{{"start": 0.5, "end": 3.8, "slot": "02_action_demo", "subtag": "demo", "same_mold": true, "has_dirty_text": false, "has_pip": false, "detected_color": "silver", "needs_recolor": false, "reason": "short zh"}}]}}'
        )
    parsed, usage = _call_vlm_json(
        prompt,
        [img_to_b64(identity_img, 420, 85), img_to_b64(storyboard_img, 864, 82)],
        cfg,
        timeout=75,
    )
    return parsed.get("segments") or [], parsed.get("extracted_framework"), usage


def cut_normalized_clip(src_mp4: Path, start: float, end: float, dst_mp4: Path, crop_top_pct: float = 0.0) -> bool:
    dur = round(end - start, 2)
    if dur < 1.3:
        return False
    if crop_top_pct > 0.0:
        # Physically slice off top foreign title/comment banners & bottom watermark band, zooming onto clean product action!
        keep_h = max(0.55, round(1.0 - crop_top_pct - 0.08, 3))
        vf = f"crop=iw*0.94:ih*{keep_h}:iw*0.03:ih*{crop_top_pct:.3f},scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=30,format=yuv420p"
    else:
        vf = "crop=iw*0.96:ih*0.96,scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=30,format=yuv420p"
    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{start:.2f}", "-i", str(src_mp4), "-t", f"{dur:.2f}",
        "-vf", vf, "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20", "-an", str(dst_mp4),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        cmd = [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{start:.2f}", "-i", str(src_mp4), "-t", f"{dur:.2f}",
            "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an", str(dst_mp4),
        ]
        subprocess.run(cmd, check=False)
    return dst_mp4.exists() and dst_mp4.stat().st_size > 25_000


def run_ai_smart_slice(sku_dir: Path, max_videos: int = 200, force_reslice: bool = False, clean_blind_clips: bool = True) -> dict:
    cfg = load_vision_config()
    if cfg["provider"] != "ollama" and not cfg.get("api_key"):
        raise RuntimeError("尚未配置 AI 视觉大模型 API Key！请在 Web 控制台左上角【AI 视觉大脑】填入 Gemini / 阿里百炼 / 硅基流动 API Key。")

    prof = json.loads((sku_dir / "product_profile.json").read_text(encoding="utf-8"))
    identity_img = Image.open(sku_dir / "product_identity.png").convert("RGB")
    raw_dir = sku_dir / "raw_videos"
    sb = sku_dir / "shot_bank"
    for s in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot", "_rejected"):
        (sb / s).mkdir(parents=True, exist_ok=True)

    # Pure high-quality AI mode: remove legacy blind-cut *_auto_*.mp4 clips safely (never crash on WinError 32!)
    if clean_blind_clips:
        purged = 0
        locked = 0
        for s in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "untagged"):
            sd = sb / s
            if sd.exists():
                for old_c in sd.glob("*_auto_*.mp4"):
                    try:
                        old_c.unlink(missing_ok=True)
                        purged += 1
                    except OSError:
                        locked += 1
        if purged > 0:
            try:
                (sb / "_dedup_ledger.json").unlink(missing_ok=True)
            except OSError:
                pass
            print(f"[纯净高质模式] 已自动清理 {purged} 个旧版盲切镜头（跳过占用 {locked} 个），确保镜头库 100% 由 AI 精审入库！", flush=True)

    qa_mod = load_mod("qa", ROOT / "engine/01b_filter_and_tag.py")
    recolor_mod = load_mod("rec", ROOT / "engine/01c_recolor_product.py")
    ing_mod = load_mod("ing", ROOT / "engine/01_ingest_and_cut.py")
    qa_mod.FFMPEG = FFMPEG

    manifest_path = raw_dir / "_ai_sliced_manifest.json"
    done_set: set[str] = set()
    if manifest_path.exists() and not force_reslice:
        try:
            done_set = set(json.loads(manifest_path.read_text(encoding="utf-8")))
        except Exception:
            done_set = set()

    videos = [p for p in sorted(raw_dir.glob("*.mp4")) if p.name not in done_set][:max_videos]
    tmp_dir = sb / "_ai_sb_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    total_in_tok = 0
    total_out_tok = 0
    saved_clips = 0
    rejected_clips = 0
    recolored_clips = 0
    cloned_fws_cnt = 0
    done_videos = 0
    valid_slots = {"01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup"}
    vf_path = sku_dir / "viral_frameworks.json"
    cloned_fws: list[dict] = json.loads(vf_path.read_text(encoding="utf-8")) if vf_path.exists() else []
    existing_fw_ids = {x.get("id") for x in cloned_fws}
    forbidden_low = [w.lower() for w in (prof.get("forbidden_words") or [])]

    workers = max(1, min(8, int(cfg.get("concurrency", 2) or 2)))
    print(f"=== AI 视觉智能拆镜启动 | 模型={cfg['model']} | 并发={workers} | 待审原片={len(videos)} (已审跳过={len(done_set)}) ===", flush=True)
    if not videos:
        print("[PROGRESS 1/1 | 全部已精审入库，无需重复耗 Token] 0 条待审", flush=True)
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return {"processed_videos": 0, "saved_ai_clips": 0, "recolored_clips": 0, "input_tokens": 0, "output_tokens": 0, "estimated_cost_rmb": 0.0}

    def _analyze_one(v_idx: int, mp4: Path):
        dur = probe_duration(mp4)
        if dur < 3.0:
            return (v_idx, mp4, dur, None, None, None, "skip_short")
        v_tmp = tmp_dir / f"v_{v_idx:03d}"
        v_tmp.mkdir(parents=True, exist_ok=True)
        storyboard, _ = build_timestamped_storyboard(mp4, dur, v_tmp)
        try:
            segs, ext_fw, usage = query_storyboard_vlm(identity_img, storyboard, dur, prof, cfg)
            return (v_idx, mp4, dur, segs, ext_fw, usage, None)
        except Exception as exc:
            return (v_idx, mp4, dur, None, None, None, str(exc))

    def _iter_results():
        if workers > 1 and len(videos) > 1:
            from concurrent.futures import ThreadPoolExecutor, as_completed
            with ThreadPoolExecutor(max_workers=workers) as ex:
                futs = [ex.submit(_analyze_one, idx, mp4) for idx, mp4 in enumerate(videos, 1)]
                for fut in as_completed(futs):
                    yield fut.result()
        else:
            for idx, mp4 in enumerate(videos, 1):
                yield _analyze_one(idx, mp4)

    for v_idx, mp4, dur, segs, ext_fw, usage, err in _iter_results():
        done_videos += 1
        if err == "skip_short":
            done_set.add(mp4.name)
            manifest_path.write_text(json.dumps(sorted(done_set), ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"[PROGRESS {done_videos}/{len(videos)} | 入库={saved_clips} | 拦截={rejected_clips} | Token={total_in_tok + total_out_tok}] 跳过短片 {mp4.name}", flush=True)
            continue
        if err is not None:
            print(f"  [VLM Error] {mp4.name}: {err}", flush=True)
            print(f"[PROGRESS {done_videos}/{len(videos)} | 入库={saved_clips} | 拦截={rejected_clips} | Token={total_in_tok + total_out_tok}] 异常 {mp4.name}", flush=True)
            continue

        in_t = int(usage.get("prompt_tokens") or 1600)
        out_t = int(usage.get("completion_tokens") or 180)
        total_in_tok += in_t
        total_out_tok += out_t
        print(f"[{done_videos}/{len(videos)}] {mp4.name} ({dur:.1f}s) -> AI 识出 {len(segs)} 个候选分镜 (Tokens: in={in_t}, out={out_t})", flush=True)

        # Save reverse-engineered viral framework if valid & compliant!
        if isinstance(ext_fw, dict) and ext_fw.get("beats"):
            fw_id = f"ai_cloned_{re.sub(r'[^A-Za-z0-9_]', '', mp4.stem)[:20]}"
            raw_beats = ext_fw.get("beats") or []
            clean_beats = []
            for rb in raw_beats[:6]:
                bslot = rb.get("slot", "")
                btxt = str(rb.get("text_vi") or rb.get("text") or "").strip()
                if bslot in (valid_slots | {"05_ending_packshot"}) and btxt and not any(bad in btxt.lower() for bad in forbidden_low):
                    clean_beats.append({
                        "slot": bslot,
                        "prefer_keyword": rb.get("subtag"),
                        "montage_cuts": max(1, min(3, int(rb.get("montage_cuts", 1)))),
                        "options": [btxt],
                    })
            if len(clean_beats) >= 3 and fw_id not in existing_fw_ids:
                if clean_beats[-1]["slot"] != "05_ending_packshot":
                    clean_beats.append({"slot": "05_ending_packshot", "options": ["Một cây mười bảy nghìn, combo hai cây ba mươi hai nghìn ở giỏ hàng bên dưới nhé!"]})
                cloned_fws.append({
                    "id": fw_id,
                    "archetype": f"AI扒款·{ext_fw.get('archetype', mp4.stem[:12])}",
                    "beats": clean_beats,
                })
                existing_fw_ids.add(fw_id)
                vf_path.write_text(json.dumps(cloned_fws, ensure_ascii=False, indent=2), encoding="utf-8")
                cloned_fws_cnt += 1
                print(f"    [+新增爆款框架] {fw_id}: {ext_fw.get('archetype', '')} ({len(clean_beats)} 拍)", flush=True)

        for s_idx, seg in enumerate(segs, 1):
            slot = seg.get("slot", "")
            if slot not in valid_slots:
                continue
            # Hard-reject dirty subtitles & PiP overlays reported by VLM
            if seg.get("has_dirty_text") or seg.get("has_pip"):
                rejected_clips += 1
                print(f"    [拦截] {mp4.stem}_seg{s_idx:02d}: AI 检出硬字幕或画中画贴纸，拒绝入库", flush=True)
                continue
            st = max(0.0, float(seg.get("start", 0.0)))
            et = min(dur, float(seg.get("end", 0.0)))
            if et - st < 1.4:
                continue
            if et - st > 6.5:
                et = st + 6.0

            # Enforce strict hero consistency: non-matching mold NEVER enters 02_action_demo / 04_product_closeup
            if slot in ("02_action_demo", "04_product_closeup") and seg.get("same_mold") is False:
                slot = "01_hook_pain"

            subtag = re.sub(r"[^a-z]", "", str(seg.get("subtag") or "").lower())[:12]
            tag_suffix = f"_{subtag}" if subtag else ""
            clip_name = f"{mp4.stem}_ai_{s_idx:02d}{tag_suffix}.mp4"
            tmp_clip = tmp_dir / clip_name
            if not cut_normalized_clip(mp4, st, et, tmp_clip):
                continue

            # Pixel QA gate (reject black bars / CapCut floral bottom borders)
            c_dur = probe_duration(tmp_clip)
            frames = qa_mod.extract_sample_frames(tmp_clip, c_dur, tmp_dir)
            ok, q_reason = qa_mod.check_local_pixel_qa(frames)
            if not ok:
                shutil.move(str(tmp_clip), str(sb / "_rejected" / clip_name))
                rejected_clips += 1
                print(f"    [拦截] {clip_name}: {q_reason}", flush=True)
                continue

            dst_clip = sb / slot / clip_name
            det_c = str(seg.get("detected_color", "purple")).lower()
            # Guard HSV pink->purple recolor: only recolor pink on non-face product closeups (avoids turning pink lipstick purple!)
            can_hsv_recolor = bool(seg.get("needs_recolor")) and slot in ("02_action_demo", "04_product_closeup") and (det_c != "pink" or slot == "04_product_closeup")
            if seg.get("needs_recolor") and det_c == "pink" and slot == "02_action_demo":
                shutil.move(str(tmp_clip), str(sb / "_rejected" / clip_name))
                rejected_clips += 1
                print(f"    [拦截] {clip_name}: 人脸实操镜头含粉色异色款，防口红变紫门禁拦截（建议 4080 ComfyUI 精换）", flush=True)
                continue
            if can_hsv_recolor:
                src_colors = [det_c] if det_c in ("pink", "cyan", "blue", "green", "yellow") else ["cyan", "blue", "green"]
                try:
                    recolor_mod.run_hsv_recolor(FFMPEG, tmp_clip, dst_clip, src_colors, prof.get("target_color_hex", "#A993E6"), sat_min=0.22)
                    tmp_clip.unlink(missing_ok=True)
                    recolored_clips += 1
                    saved_clips += 1
                    print(f"    [AI入库+自动改淡紫 -> {slot}] {clip_name} ({st:.1f}s-{et:.1f}s): {seg.get('reason','')}", flush=True)
                    continue
                except Exception:
                    pass

            shutil.move(str(tmp_clip), str(dst_clip))
            saved_clips += 1
            print(f"    [AI入库 -> {slot}] {clip_name} ({st:.1f}s-{et:.1f}s): {seg.get('reason','')}", flush=True)

        done_set.add(mp4.name)
        manifest_path.write_text(json.dumps(sorted(done_set), ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[PROGRESS {done_videos}/{len(videos)} | 入库={saved_clips} | 拦截={rejected_clips} | Token={total_in_tok + total_out_tok}] {mp4.name}", flush=True)

    shutil.rmtree(tmp_dir, ignore_errors=True)
    if not list((sb / "05_ending_packshot").glob("*.mp4")):
        ing_mod.build_vn_packshot(sku_dir, prof, FFMPEG)

    # Accurate per-model RMB cost estimation (1 USD ~= 7.25 RMB)
    m_low = str(cfg.get("model", "")).lower()
    prov = str(cfg.get("provider", "")).lower()
    if prov == "ollama":
        in_rate, out_rate = 0.0, 0.0
    elif "flash-lite" in m_low:
        in_rate, out_rate = 0.00055, 0.0022   # Gemini Flash-Lite (~$0.075 / $0.30 per 1M)
    elif "gemini" in m_low or prov == "gemini":
        in_rate, out_rate = 0.0022, 0.018     # Gemini Flash (~$0.30 / $2.50 per 1M)
    elif prov == "dashscope" or "qwen-vl-max" in m_low:
        in_rate, out_rate = 0.003, 0.009      # Aliyun Qwen-VL-Max
    else:
        in_rate, out_rate = 0.002, 0.006
    est_rmb = round((total_in_tok * in_rate + total_out_tok * out_rate) / 1000.0, 4)
    summary = {
        "processed_videos": len(videos),
        "saved_ai_clips": saved_clips,
        "recolored_clips": recolored_clips,
        "input_tokens": total_in_tok,
        "output_tokens": total_out_tok,
        "estimated_cost_rmb": est_rmb,
    }
    cost_lbl = "¥0 (本机离线)" if prov == "ollama" else f"约 ¥{est_rmb}"
    print(f"=== AI 智能拆镜完成：新增 {saved_clips} 个精准语义分镜（自动改色 {recolored_clips} 个）| 总耗 Token={total_in_tok + total_out_tok} ({cost_lbl} · {cfg.get('model','')}) ===", flush=True)
    return summary


def generate_sku_vietnamese_scripts(sku_dir: Path) -> dict:
    """One-click New-SKU Multi-Framework Vietnamese Script Pool Generator.
    Uses configured VLM (Gemini / DashScope / SiliconFlow / OpenAI / Local Ollama) inspecting product_identity.png
    to write 5 custom Vietnamese frameworks + 30-line combinatorial beat_pool; falls back to clean local VND templates if offline.
    """
    prof_path = sku_dir / "product_profile.json"
    prof = json.loads(prof_path.read_text(encoding="utf-8"))
    name_zh = prof.get("product_name_zh", sku_dir.name)
    name_vi = prof.get("product_name_vi", name_zh)
    p1 = (prof.get("prices_vnd") or {}).get("1", "17.000₫")
    p2 = (prof.get("prices_vnd") or {}).get("2", "32.000₫")
    forbidden = prof.get("forbidden_words") or ["tiktok", "100%", "vĩnh viễn"]
    cfg = load_vision_config()

    mode_used = "local_template"
    usage = {}
    parsed = None

    has_vlm = (cfg.get("provider") != "ollama" and bool(cfg.get("api_key"))) or (cfg.get("provider") == "ollama")
    if has_vlm:
        id_path = sku_dir / "product_identity.png"
        imgs = [img_to_b64(Image.open(id_path).convert("RGB"), 480, 85)] if id_path.exists() else []
        prompt = (
            f"You are a top Vietnamese TikTok Shop ad copywriter.\n"
            f"Product: {name_zh} / Vietnamese name: {name_vi}.\n"
            f"Pricing: 1 unit = {p1}, Combo 2 units = {p2}.\n"
            f"STRICT COMPLIANCE: NEVER use any of these words: {', '.join(forbidden)}. No medical cure claims.\n"
            f"Generate natural, colloquial, high-converting Southern/Northern Vietnamese short-video ad lines:\n"
            f"1. 'beat_pool': 6 distinct short sentences (10-20 words each) for EACH of the 5 slots: "
            f"'01_hook_pain', '02_action_demo', '03_proof_result', '04_product_closeup', '05_ending_packshot'.\n"
            f"2. 'frameworks': 4 distinct ad frameworks (each 4-5 beats ending with '05_ending_packshot') with different angles (Flash 12s, Pain-Solve, Result-First, Combo Value).\n"
            f"Reply ONLY with valid JSON:\n"
            f'{{"beat_pool": {{"01_hook_pain": ["..."], "02_action_demo": ["..."], "03_proof_result": ["..."], "04_product_closeup": ["..."], "05_ending_packshot": ["..."]}}, '
            f'"frameworks": [{{"id": "ai_sku_fw01", "archetype": "中文框架名", "beats": [{{"slot": "01_hook_pain", "montage_cuts": 1, "options": ["Vietnamese line..."]}}]}}]}}'
        )
        try:
            parsed, usage = _call_vlm_json(prompt, imgs, cfg, timeout=60)
            mode_used = f"vlm:{cfg.get('model')}"
        except Exception:
            parsed = None

    valid_slots = ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot")
    forbidden_low = [w.lower() for w in forbidden]

    def _clean_lines(lines: list[str]) -> list[str]:
        out = []
        for ln in lines or []:
            t = str(ln).strip()
            if t and not any(bad in t.lower() for bad in forbidden_low) and t not in out:
                out.append(t)
        return out

    if isinstance(parsed, dict) and isinstance(parsed.get("beat_pool"), dict):
        bp = {s: _clean_lines(parsed["beat_pool"].get(s, [])) for s in valid_slots}
    else:
        bp = {s: [] for s in valid_slots}

    # Guarantee every slot has >= 4 clean product-specific Vietnamese lines even if offline
    defaults = {
        "01_hook_pain": [
            f"Ai còn đang dùng đồ cũ bất tiện thì đổi ngay sang {name_vi} này đi nha!",
            f"Đừng tốn tiền mua đồ kém chất lượng nữa, xem thử {name_vi} đang hot rần rần này nè!",
            f"Lý do nhiều chị em chuyển sang dùng {name_vi} ngay từ lần thử đầu tiên!",
            f"Nhỏ gọn mà giải quyết gọn lẹ vấn đề mỗi ngày, đó chính là {name_vi}!",
        ],
        "02_action_demo": [
            f"Thao tác cực kỳ dễ dàng với {name_vi}, người mới dùng lần đầu cũng làm ngon ơ luôn.",
            f"Thiết kế thông minh giúp {name_vi} hoạt động êm ái, nhanh gọn chỉ trong vài giây.",
            f"Cầm chắc tay, dùng mỗi ngày ở nhà hay mang đi du lịch đều tiện lợi hết nấc.",
            f"Dùng thực tế mới thấy {name_vi} khác biệt hẳn so với các mẫu thông thường ngoài chợ.",
        ],
        "03_proof_result": [
            f"Nhìn kết quả thực tế sau khi dùng {name_vi} nè, gọn gàng sạch đẹp thấy rõ luôn!",
            f"Chỉ vài giây thôi mà hiệu quả rõ rệt, dùng xong là ưng liền không muốn đổi loại khác.",
            f"Chất lượng hoàn thiện tỉ mỉ, dùng bền bỉ tiết kiệm khối tiền mỗi tháng.",
            f"Hàng đẹp y hình, kiểm tra kỹ từng chi tiết trước khi giao tới tay mọi người nha.",
        ],
        "04_product_closeup": [
            f"Cận cảnh chi tiết {name_vi} với thiết kế hiện đại, gọn nhẹ và cực kỳ vệ sinh.",
            f"Từng đường nét của {name_vi} đều được hoàn thiện sắc nét, cầm trên tay rất chắc chắn.",
            f"Mua combo hai món giá chỉ {p2} chia ra dùng cực kỳ tiết kiệm luôn mọi người ơi.",
            f"Nhỏ gọn bỏ vừa túi xách, cần là lấy ra dùng ngay bất cứ lúc nào.",
        ],
        "05_ending_packshot": [
            f"Giá ưu đãi chỉ {p1} một sản phẩm, lấy combo hai chỉ {p2}. Bấm giỏ hàng màu cam chốt ngay nhé!",
            f"Lẻ chỉ {p1}, mua luôn hai món chỉ {p2} quá hời! Nhấn giỏ hàng bên dưới đặt liền kẻo hết nha!",
            f"Đang có deal hời {p1} một món, combo hai chỉ {p2}, bấm vào giỏ hàng góc trái săn ngay nhé!",
            f"Trải nghiệm ngay {name_vi} chỉ từ {p1}, lấy hai món {p2} dùng cả năm, bấm giỏ hàng ngay!",
        ],
    }
    for s in valid_slots:
        if len(bp[s]) < 3:
            bp[s] = defaults[s]

    prof["beat_pool"] = bp
    # Refresh shot_templates so they match this new SKU instead of legacy cloned templates
    prof["shot_templates"] = [
        {
            "id": f"{sku_dir.name}_fw01_pain_solve",
            "name": "框架1：痛点切入+实操实证",
            "voice": "vi-VN-HoaiMyNeural",
            "rate": "+11%",
            "beats": [
                {"slot": "01_hook_pain", "text": bp["01_hook_pain"][0]},
                {"slot": "02_action_demo", "text": bp["02_action_demo"][0]},
                {"slot": "03_proof_result", "text": bp["03_proof_result"][0]},
                {"slot": "04_product_closeup", "text": bp["04_product_closeup"][0]},
                {"slot": "05_ending_packshot", "text": bp["05_ending_packshot"][0]},
            ],
        },
        {
            "id": f"{sku_dir.name}_fw02_result_first",
            "name": "框架2：结果前置倒叙种草",
            "voice": "vi-VN-HoaiMyNeural",
            "rate": "+11%",
            "beats": [
                {"slot": "03_proof_result", "text": bp["03_proof_result"][1]},
                {"slot": "04_product_closeup", "text": bp["04_product_closeup"][1]},
                {"slot": "02_action_demo", "text": bp["02_action_demo"][1]},
                {"slot": "05_ending_packshot", "text": bp["05_ending_packshot"][1]},
            ],
        },
        {
            "id": f"{sku_dir.name}_fw03_combo_male",
            "name": "框架3：男声硬核+双件套餐促单",
            "voice": "vi-VN-NamMinhNeural",
            "rate": "+11%",
            "beats": [
                {"slot": "04_product_closeup", "text": bp["04_product_closeup"][2]},
                {"slot": "02_action_demo", "text": bp["02_action_demo"][2]},
                {"slot": "03_proof_result", "text": bp["03_proof_result"][2]},
                {"slot": "05_ending_packshot", "text": bp["05_ending_packshot"][2]},
            ],
        },
    ]
    prof_path.write_text(json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")

    added_fws = 0
    if isinstance(parsed, dict) and isinstance(parsed.get("frameworks"), list):
        vf_path = sku_dir / "viral_frameworks.json"
        existing = json.loads(vf_path.read_text(encoding="utf-8")) if vf_path.exists() else []
        seen = {x.get("id") for x in existing}
        for idx, fw in enumerate(parsed["frameworks"], 1):
            fid = f"ai_sku_{sku_dir.name[:10]}_{idx:02d}"
            if fid in seen or not fw.get("beats"):
                continue
            clean_b = []
            for b in fw["beats"]:
                sl = b.get("slot", "")
                opts = _clean_lines(b.get("options") or ([b.get("text", "")] if b.get("text") else []))
                if sl in valid_slots and opts:
                    clean_b.append({"slot": sl, "montage_cuts": max(1, min(3, int(b.get("montage_cuts", 1)))), "options": opts})
            if len(clean_b) >= 3:
                existing.append({"id": fid, "archetype": fw.get("archetype", f"AI新品框架{idx}"), "beats": clean_b})
                seen.add(fid)
                added_fws += 1
        if added_fws:
            vf_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "mode": mode_used,
        "lines_generated": sum(len(v) for v in bp.values()),
        "templates_count": len(prof["shot_templates"]),
        "ai_frameworks_added": added_fws,
        "usage": usage,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sku-dir", required=True)
    ap.add_argument("--max-videos", type=int, default=200)
    ap.add_argument("--force-reslice", action="store_true")
    ap.add_argument("--auto-render", type=int, default=0, help="Immediately render N ads after AI smart slicing")
    args = ap.parse_args()

    sku_dir = Path(args.sku_dir)
    run_ai_smart_slice(sku_dir, max_videos=args.max_videos, force_reslice=args.force_reslice)
    if args.auto_render > 0:
        mix_py = ROOT / "engine/02_mix_and_render.py"
        import sys
        subprocess.run([sys.executable, str(mix_py), "--sku-dir", str(sku_dir), "--count", str(args.auto_render)], check=True)


if __name__ == "__main__":
    main()
