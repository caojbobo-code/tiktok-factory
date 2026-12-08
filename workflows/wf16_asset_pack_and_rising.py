#!/usr/bin/env python3
"""
WF16: One-Click 4-Piece Asset Pack Studio & Surging Blackhorse Velocity Tracker.

Two isolated Strategy Engines for Vietnam TikTok Shop operations:
  1. One-Click 4-Piece Asset Pack Generator (`generate_asset_pack`):
       - Anchors on real product reference photos + permanent Vietnamese host character cards
         (`config/character_cards.json`: Chị Lan & Minh Anh).
       - Reuses Gemini image generation (`config/ai_vision.json` + exact fallback model cascade
         from `engine/06c_v3_magazine_composer.py`) with graceful Pillow fallback if Gemini API
         is rate-limited/unavailable or `--no-ai` is specified.
       - Produces standardized 4-Piece Asset Pack under
         `tri_agent_hub/shared_files/asset_packs/<pid>/`:
           1. `01_white_bg_views.png`       (Clean white-bg front + 3/4 + side/back sheet, 0 text)
           2. `02_detail_4grid.png`         (2x2 macro 4-grid selling points, 0 text for I2V)
           3. `03_storyboard_9x16.png`      (4-panel vertical storyboard contact sheet)
              + `03_frame_01_hook.png`      (0-3s pain hook, 720x1280 9:16, 0 text)
              + `03_frame_02_demo.png`      (3-8s hands-on demo closeup, 720x1280 9:16, 0 text)
              + `03_frame_03_contrast.png`  (8-13s before/after contrast, 720x1280 9:16, 0 text)
              + `03_frame_04_cta.png`       (13-16s host smile + combo value, 720x1280 9:16, 0 text)
           4. `04_video_prompts.json` + `04_video_prompts.txt`
              - `muse_i2v_anti_morph_prompts` (Muse Infinite Canvas I2V with strict anti-morph lock)
              - `local_4080_wan21_vace_jobs`  (¥0 local RTX 4080 WF7 Wan2.1-VACE job specs)
              - `seedance_jimeng_backup_prompts` (CN/EN storyboard + 15s Vietnamese voiceover)
       - Writes `manifest.json` inside pack dir & updates `config/asset_packs_index.json`.

  2. Surging Blackhorse Velocity Tracker (`track_rising_velocity`):
       - Maintains rolling snapshots in `config/scout_velocity_history.json`.
       - Computes `delta_sales`, `daily_velocity`, `accel_ratio`, `is_blackhorse`, and
         `blackhorse_rank_score` across the scored product pool.
       - Writes `config/rising_blackhorse_state.json` ready for `:8799` Cockpit alerts &
         Product Pool filter (`🔥 仅看黑马增速`).

Usage:
    python workflows/wf16_asset_pack_and_rising.py --track-rising
    python workflows/wf16_asset_pack_and_rising.py --generate-pack 1737446289758061936 --char vn_homemaker_lan
    python workflows/wf16_asset_pack_and_rising.py --generate-pack 1737446289758061936 --char auto --no-ai
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import math
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
try:
    import silent_win  # noqa: F401
except Exception:
    pass

# Paths
AI_VISION_CFG_PATH = ROOT / "config" / "ai_vision.json"
CHARACTER_CARDS_PATH = ROOT / "config" / "character_cards.json"
PRODUCT_POOL_SCORED_PATH = ROOT / "config" / "product_pool_scored.json"
SUPPLIERS_DB_PATH = ROOT / "config" / "suppliers_db.json"
SCOUT_ROUNDS_DIR = ROOT / "config" / "scout_12h_rounds"
SCOUT_IMGS_DIR = ROOT / "config" / "scout_12h_imgs"
FASTMOSS_SCOUT_PATH = (
    ROOT / "tri_agent_hub" / "shared_files" / "product_scout" / "fastmoss_vn_scout_latest.json"
)
READY_TO_UPLOAD_DIR = ROOT / "tri_agent_hub" / "shared_files" / "ready_to_upload"
ASSET_PACKS_DIR = ROOT / "tri_agent_hub" / "shared_files" / "asset_packs"
ASSET_PACKS_INDEX_PATH = ROOT / "config" / "asset_packs_index.json"
VELOCITY_HISTORY_PATH = ROOT / "config" / "scout_velocity_history.json"
RISING_STATE_PATH = ROOT / "config" / "rising_blackhorse_state.json"
FONT_DIR = Path(r"C:\Windows\Fonts")

VN_TZ = timezone(timedelta(hours=7))
COMFY_URL = "http://127.0.0.1:8188"
MAX_ROLLING_SNAPSHOTS = 90

# Exact working Gemini image model fallback cascade from engine/06c_v3_magazine_composer.py
GEMINI_IMAGE_MODELS = [
    "gemini-3.1-flash-image",
    "gemini-2.5-flash-image",
    "gemini-3.1-flash-lite-image",
    "gemini-3-pro-image",
]

# Blackhorse filter thresholds
BLACKHORSE_ACCEL_MIN = 1.25
BLACKHORSE_DELTA_SALES_MIN = 50
BLACKHORSE_LOW_COMP_VIDEOS_MAX = 2500
BLACKHORSE_HIGH_SCORE_MIN = 78.0

# Anti-morph & WF7 negative prompt guardrails
ANTI_MORPH_GUARDRAIL = (
    "STRICT PRODUCT GEOMETRY LOCK: DO NOT morph, warp, stretch, melt, duplicate, "
    "rotate arbitrarily, recolor, or redesign the product geometry, layers, or surface pattern. "
    "Preserve the exact product silhouette, dimensions, and material textures shown in the "
    "first frame and reference sheets (01_white_bg_views.png & 02_detail_4grid.png). "
    "CAMERA-MOTION-ONLY & NATURAL PHYSICS: apply subtle slow push-in, micro-dolly, realistic "
    "hand wipe, water droplets, or foam movement only. STRICTLY NO text, NO subtitles, "
    "NO logos, NO watermarks, NO UI badges."
)

WAN21_NEGATIVE_PROMPT = (
    "morphing product, distorted geometry, mutated product shape, extra handles, missing layers, "
    "changing product color, deformed hands, extra fingers, plastic skin, blurry, low quality, "
    "flickering, jitter, jump cut, watermark, text, subtitles, Chinese characters, Vietnamese text, "
    "logo overlay, sticker, frame border, cartoon, anime, CGI 3D render"
)

# Category & keyword mapping for character auto-matching
MINH_ANH_SLUGS = {
    "beauty_tools",
    "hair_styling_tools",
    "personal_care",
    "3c_passive_acc",
    "desk_office_study",
}
LAN_SLUGS = {
    "home_cleaning_daily",
    "kitchen_gadgets",
    "bathroom_storage",
    "wardrobe_storage",
    "laundry_fabric_care",
    "home_sleep_pest",
    "home_supplies",
}
MINH_ANH_KEYWORDS = (
    "美妆", "化妆", "睫毛", "修眉", "护肤", "防晒", "身体乳", "粉刺", "黑头",
    "美发", "卷发", "盘发", "按摩梳", "洗头梳", "发帽", "个护",
    "3c", "数据线", "快充", "钢化膜", "手机", "平板", "支架", "电竞", "指套", "绕线器", "桌面", "办公",
)
LAN_KEYWORDS = (
    "家居", "清洁", "厨房", "浴室", "卫浴", "水槽", "地漏", "魔力擦", "水垢",
    "保鲜", "锅盖", "削皮", "缝隙刷", "收纳", "衣柜", "挂钩", "晾晒", "马桶", "香薰", "除臭",
)


# ==============================================================================
# Core Utilities
# ==============================================================================

def _now_vn() -> datetime:
    return datetime.now(VN_TZ)


def _atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _load_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _font(size: int, bold: bool = True, prefer_latin_vn: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if prefer_latin_vn:
        names = ["segoeuib.ttf", "arialbd.ttf", "msyhbd.ttc"] if bold else ["segoeui.ttf", "arial.ttf", "msyh.ttc"]
    else:
        names = ["msyhbd.ttc", "segoeuib.ttf", "arialbd.ttf"] if bold else ["msyh.ttc", "segoeui.ttf", "arial.ttf"]
    for name in names:
        p = FONT_DIR / name
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                continue
    return ImageFont.load_default()


def _is_cjk_char(ch: str) -> bool:
    code = ord(ch)
    return (
        0x4E00 <= code <= 0x9FFF
        or 0x3400 <= code <= 0x4DBF
        or 0x3000 <= code <= 0x303F
        or 0xFF00 <= code <= 0xFFEF
    )


def _draw_mixed_text(
    draw: ImageDraw.ImageDraw,
    pos: tuple[int, int],
    text: str,
    size: int,
    fill: tuple[int, int, int],
    bold: bool = False,
) -> None:
    """Render mixed Vietnamese diacritics + CJK text with zero tofu boxes."""
    f_cjk = _font(size, bold=bold, prefer_latin_vn=False)
    f_vn = _font(size, bold=bold, prefer_latin_vn=True)
    x, y = pos
    runs: list[tuple[bool, str]] = []
    for ch in text:
        cjk = _is_cjk_char(ch)
        if runs and runs[-1][0] == cjk:
            runs[-1] = (cjk, runs[-1][1] + ch)
        else:
            runs.append((cjk, ch))
    for is_cjk, seg in runs:
        fnt = f_cjk if is_cjk else f_vn
        draw.text((x, y), seg, font=fnt, fill=fill)
        bbox = draw.textbbox((0, 0), seg, font=fnt)
        x += max(0, bbox[2] - bbox[0])


# ==============================================================================
# Gemini Image Client (Exact Reuse of 06c_v3_magazine_composer.py Pattern)
# ==============================================================================

def load_gemini_cfg(cfg_path: Path = AI_VISION_CFG_PATH) -> dict[str, Any]:
    if not cfg_path.exists():
        raise RuntimeError(f"Missing Gemini config: {cfg_path}")
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    if not cfg.get("api_key"):
        raise RuntimeError(f"Missing api_key in {cfg_path}")
    return cfg


def gemini_generate_image(
    ref_images: list[Path],
    prompt: str,
    out_path: Path,
    size: tuple[int, int] = (1000, 1000),
    aspect_ratio: str = "1:1",
    model: str = "gemini-3.1-flash-image",
    force: bool = False,
    cfg_path: Path = AI_VISION_CFG_PATH,
    pace_sec: float = 3.0,
) -> Path:
    """Generate an image via Gemini conditioned on local reference images.

    Matches `engine/06c_v3_magazine_composer.py::gen_editorial_plate` config,
    endpoint, payload format, and fallback model cascade.
    """
    if out_path.exists() and not force:
        return out_path

    cfg = load_gemini_cfg(cfg_path)
    parts: list[dict[str, Any]] = []
    for rp in ref_images:
        if rp and Path(rp).exists():
            p = Path(rp)
            b64 = base64.b64encode(p.read_bytes()).decode("ascii")
            ext = p.suffix.lower()
            mime = "image/png" if ext == ".png" else ("image/webp" if ext == ".webp" else "image/jpeg")
            parts.append({"inlineData": {"mimeType": mime, "data": b64}})
    parts.append({"text": prompt})

    payload: dict[str, Any] = {
        "contents": [{"parts": parts}],
        "generationConfig": {
            "responseModalities": ["IMAGE", "TEXT"],
            "imageConfig": {"aspectRatio": aspect_ratio},
        },
    }
    base = cfg.get("base_url", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
    models_try = list(dict.fromkeys([model, *GEMINI_IMAGE_MODELS]))

    def _call(pl: dict[str, Any], mdl: str) -> dict[str, Any]:
        url = f"{base}/models/{mdl}:generateContent?key={cfg['api_key']}"
        req = urllib.request.Request(
            url,
            data=json.dumps(pl).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8"))

    data = None
    last_err: Exception | None = None
    for mdl in models_try:
        for attempt in range(2):
            try:
                cand_data = _call(payload, mdl)
                has_img = any(
                    (pt.get("inlineData") or pt.get("inline_data") or {}).get("data")
                    for c in (cand_data.get("candidates") or [])
                    for pt in ((c.get("content") or {}).get("parts") or [])
                )
                if has_img:
                    data = cand_data
                    break
                last_err = RuntimeError(
                    f"{mdl} returned text-only: {json.dumps(cand_data, ensure_ascii=False)[:200]}"
                )
                print(f"  [{mdl} returned text-only] switching fallback model...", flush=True)
                break
            except urllib.error.HTTPError as e:
                err_body = e.read().decode("utf-8", errors="ignore")
                if e.code == 400 and "imageConfig" in err_body:
                    payload["generationConfig"].pop("imageConfig", None)
                    continue
                if e.code in (404, 429, 500, 502, 503, 504):
                    if e.code != 404 and attempt < 1:
                        wait_s = 12 if e.code == 429 else 5
                        print(f"  [{mdl} HTTP {e.code}] retrying in {wait_s}s...", flush=True)
                        time.sleep(wait_s)
                        last_err = e
                        continue
                    print(f"  [{mdl} HTTP {e.code}] switching fallback image model...", flush=True)
                    last_err = e
                    break
                raise RuntimeError(f"Gemini image HTTP {e.code}: {err_body[:300]}") from e
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
                print(f"  [{mdl} network error: {str(e)[:120]}] retrying...", flush=True)
                last_err = e
                time.sleep(3)
                continue
        if data is not None:
            break

    if data is None:
        raise RuntimeError(f"Gemini image failed across {models_try}: {last_err}")

    img_bytes = None
    for cand in data.get("candidates") or []:
        for pt in (cand.get("content") or {}).get("parts") or []:
            inl = pt.get("inlineData") or pt.get("inline_data")
            if inl and inl.get("data"):
                img_bytes = base64.b64decode(inl["data"])
                break
        if img_bytes:
            break
    if not img_bytes:
        raise RuntimeError(f"No image bytes returned by Gemini: {json.dumps(data, ensure_ascii=False)[:240]}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(".tmp.png")
    tmp.write_bytes(img_bytes)
    with Image.open(tmp) as im:
        fitted = ImageOps.fit(im.convert("RGB"), size, method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        fitted.save(out_path, format="PNG")
    tmp.unlink(missing_ok=True)
    if pace_sec > 0:
        time.sleep(pace_sec)
    return out_path


# ==============================================================================
# Task 1 Helpers: Character Cards Registry & Auto-Matching
# ==============================================================================

def load_character_cards(cards_path: Path = CHARACTER_CARDS_PATH) -> dict[str, Any]:
    data = _load_json(cards_path)
    if not data or not isinstance(data.get("characters"), list):
        raise RuntimeError(f"Invalid or missing character cards registry: {cards_path}")
    return data


def select_character_card(
    product: dict[str, Any],
    char_id: str = "auto",
    cards_data: dict[str, Any] | None = None,
    cards_path: Path = CHARACTER_CARDS_PATH,
) -> dict[str, Any]:
    """Select an explicit character card by ID or auto-match by product category/text."""
    registry = cards_data if cards_data is not None else load_character_cards(cards_path)
    chars = registry.get("characters") or []
    by_id = {c["id"]: c for c in chars if c.get("id")}

    req = (char_id or "auto").strip()
    if req and req.lower() != "auto":
        if req in by_id:
            return by_id[req]
        raise ValueError(f"Unknown character id '{req}'. Available: {sorted(by_id.keys())}")

    slug = str(product.get("category_slug") or "").strip().lower()
    if slug in MINH_ANH_SLUGS and "vn_office_minh_anh" in by_id:
        return by_id["vn_office_minh_anh"]
    if slug in LAN_SLUGS and "vn_homemaker_lan" in by_id:
        return by_id["vn_homemaker_lan"]

    # Check custom category_slugs declared in registry
    for c in chars:
        if slug and slug in [s.lower() for s in (c.get("category_slugs") or [])]:
            return c

    # Bilingual keyword fallback on category_zh + name_zh + mold_rule
    blob = " ".join(
        str(product.get(k) or "")
        for k in ("category_zh", "name_zh", "product_name_zh", "mold_rule", "mold_specs", "spec_notes")
    ).lower()
    minh_hits = sum(1 for kw in MINH_ANH_KEYWORDS if kw in blob)
    lan_hits = sum(1 for kw in LAN_KEYWORDS if kw in blob)
    if minh_hits > lan_hits and "vn_office_minh_anh" in by_id:
        return by_id["vn_office_minh_anh"]
    if "vn_homemaker_lan" in by_id:
        return by_id["vn_homemaker_lan"]

    default_id = registry.get("default_character_id")
    if default_id and default_id in by_id:
        return by_id[default_id]
    return chars[0]


# ==============================================================================
# Product Lookup & Reference Image Resolution
# ==============================================================================

def load_scout_enrichment_map(
    scout_rounds_dir: Path = SCOUT_ROUNDS_DIR,
    fastmoss_path: Path = FASTMOSS_SCOUT_PATH,
) -> dict[str, dict[str, Any]]:
    """Build PID -> scout metadata map (sales_7d, img_url, tiktok_videos, benchmark_title)."""
    enriched: dict[str, dict[str, Any]] = {}

    if scout_rounds_dir and scout_rounds_dir.exists():
        for fp in sorted(scout_rounds_dir.glob("*.json")):
            try:
                data = json.loads(fp.read_text(encoding="utf-8"))
            except Exception:
                continue
            for item in data.get("products") or []:
                pid = str(item.get("pid") or "").strip()
                if not pid:
                    continue
                enriched[pid] = {
                    "sales_7d": int(item.get("sales_7d") or 0),
                    "sales_28d": int(item.get("sales_28d") or 0),
                    "video_count": int(item.get("video_count") or 0),
                    "price_vnd": int(item.get("price_vnd") or 0),
                    "img_url": item.get("img_url") or "",
                    "tiktok_videos": item.get("tiktok_videos") or [],
                    "keywords_1688": item.get("keywords_1688") or "",
                    "mold_rule": item.get("mold_rule") or "",
                    "source_scout_file": fp.name,
                }

    if fastmoss_path and fastmoss_path.exists():
        try:
            fm_items = json.loads(fastmoss_path.read_text(encoding="utf-8"))
        except Exception:
            fm_items = []
        if isinstance(fm_items, list):
            for item in fm_items:
                url = str(item.get("url") or "")
                m = re.search(r"detail/(\d+)", url)
                if not m:
                    continue
                pid = m.group(1)
                cur = enriched.setdefault(pid, {})
                if not cur.get("sales_7d") and item.get("sales_7d"):
                    cur["sales_7d"] = int(item["sales_7d"])
                if not cur.get("benchmark_title") and item.get("benchmark_title"):
                    cur["benchmark_title"] = item["benchmark_title"]
                if not cur.get("reasons") and item.get("reasons"):
                    cur["reasons"] = item["reasons"]

    return enriched


def lookup_product(
    pid: str,
    scored_path: Path = PRODUCT_POOL_SCORED_PATH,
    suppliers_path: Path = SUPPLIERS_DB_PATH,
    scout_rounds_dir: Path = SCOUT_ROUNDS_DIR,
    fastmoss_path: Path = FASTMOSS_SCOUT_PATH,
) -> dict[str, Any]:
    """Look up a product by PID (or jackcao_test_pid) in product_pool_scored -> suppliers_db."""
    target = str(pid).strip()
    scout_map = load_scout_enrichment_map(scout_rounds_dir, fastmoss_path)

    scored = _load_json(scored_path, {}) or {}
    for p in scored.get("products") or []:
        p_pid = str(p.get("pid") or "").strip()
        j_pid = str(p.get("jackcao_test_pid") or "").strip()
        if target in (p_pid, j_pid):
            merged = dict(p)
            sc = scout_map.get(p_pid) or scout_map.get(target) or {}
            if sc.get("sales_7d") and not merged.get("sales_7d"):
                merged["sales_7d"] = sc["sales_7d"]
            if sc.get("img_url") and not merged.get("img_url"):
                merged["img_url"] = sc["img_url"]
            if sc.get("tiktok_videos") and not merged.get("tiktok_videos"):
                merged["tiktok_videos"] = sc["tiktok_videos"]
            if sc.get("benchmark_title") and not merged.get("benchmark_title"):
                merged["benchmark_title"] = sc["benchmark_title"]
            merged.setdefault("spec_notes", merged.get("mold_rule") or "")
            return merged

    # Fallback to config/suppliers_db.json
    sup_db = _load_json(suppliers_path, {}) or {}
    for s in sup_db.get("suppliers") or []:
        b_pid = str(s.get("benchmark_pid") or "").strip()
        j_pid = str(s.get("jackcao_pid") or "").strip()
        sku_id = str(s.get("sku_id") or "").strip()
        if target in (b_pid, j_pid, sku_id):
            sc = scout_map.get(b_pid) or scout_map.get(target) or {}
            price_vnd = int(sc.get("price_vnd") or 0)
            if not price_vnd:
                m = re.search(r"([\d,]+)\s*₫", str(s.get("price_sku_text") or ""))
                if m:
                    price_vnd = int(m.group(1).replace(",", ""))
            return {
                "pid": b_pid or target,
                "jackcao_test_pid": j_pid or None,
                "name_zh": s.get("product_name_zh") or sku_id or target,
                "category_slug": s.get("category_slug") or "home_cleaning_daily",
                "category_zh": s.get("category_zh") or "家居用品",
                "mold_rule": s.get("mold_specs") or "",
                "spec_notes": s.get("mold_specs") or "",
                "price_sku_text": s.get("price_sku_text") or "",
                "economics": {
                    "price_vnd": price_vnd or 49000,
                    "unit_rmb": float(s.get("unit_rmb") or 0.0),
                    "weight_g": float(s.get("weight_g") or 0.0),
                },
                "total_score": 0.0,
                "sales_7d": sc.get("sales_7d", 0),
                "img_url": sc.get("img_url", ""),
                "tiktok_videos": sc.get("tiktok_videos", []),
                "benchmark_title": sc.get("benchmark_title", ""),
                "primary_1688_url": s.get("primary_1688_url") or "",
                "shop_url": f"https://shop.tiktok.com/view/product/{b_pid or target}",
            }

    raise KeyError(f"PID '{target}' not found in {scored_path.name} or {suppliers_path.name}")


def _download_image_to_png(url: str, dst_png: Path) -> Path | None:
    if not url:
        return None
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
                )
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read()
        with Image.open(io.BytesIO(raw)) as im:
            dst_png.parent.mkdir(parents=True, exist_ok=True)
            im.convert("RGB").save(dst_png, format="PNG")
        return dst_png
    except Exception:
        return None


def _synthesize_placeholder_ref(product: dict[str, Any], out_path: Path) -> Path:
    """Clean neutral geometric product placeholder used only when no local/remote ref exists."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (800, 800), (246, 248, 250))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([160, 210, 640, 590], radius=36, fill=(104, 178, 224), outline=(58, 126, 176), width=6)
    d.rounded_rectangle([185, 235, 615, 360], radius=24, fill=(214, 184, 138))
    d.rounded_rectangle([185, 495, 615, 565], radius=16, fill=(238, 244, 248))
    img.save(out_path, format="PNG")
    return out_path


def resolve_product_ref_images(
    pid: str,
    product: dict[str, Any],
    pack_ref_dir: Path,
    scout_imgs_dir: Path = SCOUT_IMGS_DIR,
    ready_dir: Path = READY_TO_UPLOAD_DIR,
    allow_download: bool = True,
) -> list[Path]:
    """Find best clean local reference image(s) or download/cache from TikTok/FastMoss img_url."""
    target_ids = {str(pid).strip()}
    if product.get("jackcao_test_pid"):
        target_ids.add(str(product["jackcao_test_pid"]).strip())
    if product.get("pid"):
        target_ids.add(str(product["pid"]).strip())

    candidates: list[Path] = []

    # 1. Check ready_to_upload/*/v3_manifest.json (prefer zero-text _raw_plates/raw_sku_*.png!)
    if ready_dir and ready_dir.exists():
        for mf in sorted(ready_dir.glob("*/v3_manifest.json")):
            try:
                mdata = json.loads(mf.read_text(encoding="utf-8"))
            except Exception:
                continue
            mpid = str(mdata.get("product_id") or "").strip()
            if mpid and mpid in target_ids:
                folder = mf.parent
                raw_dir = folder / "_raw_plates"
                if raw_dir.exists():
                    for p in sorted(raw_dir.glob("raw_sku_*.*")):
                        if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                            candidates.append(p)
                    if not candidates:
                        for p in sorted(raw_dir.glob("raw_01_*.*")):
                            candidates.append(p)
                if not candidates:
                    for rel in mdata.get("sku_images") or []:
                        rp = Path(rel)
                        if rp.exists():
                            candidates.append(rp)
                if not candidates:
                    for rel in mdata.get("main_images") or []:
                        rp = Path(rel)
                        if rp.exists():
                            candidates.append(rp)
                            break

        # 2. Check _jackcao_wave1_refs
        wave1_dir = ready_dir / "_jackcao_wave1_refs"
        if not candidates and wave1_dir.exists():
            meta_p = wave1_dir / "wave1_6_products_meta.json"
            if meta_p.exists():
                try:
                    wmeta = json.loads(meta_p.read_text(encoding="utf-8"))
                except Exception:
                    wmeta = {}
                for slug, entry in wmeta.items():
                    if str(entry.get("pid") or "").strip() in target_ids:
                        for p in sorted(wave1_dir.glob(f"{slug}_ref_*.*")):
                            candidates.append(p)
            for tid in target_ids:
                for ext in (".jpg", ".png", ".jpeg", ".webp"):
                    rp = wave1_dir / f"ref_{tid}{ext}"
                    if rp.exists():
                        candidates.append(rp)

    # 3. Check config/scout_12h_imgs/
    if not candidates and scout_imgs_dir and scout_imgs_dir.exists():
        for tid in target_ids:
            for pattern in (f"pid_{tid}.*", f"{tid}.*"):
                for p in sorted(scout_imgs_dir.glob(pattern)):
                    if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                        candidates.append(p)

    # 4. Download & cache product img_url if still empty
    if not candidates and allow_download and product.get("img_url"):
        cache_dst = scout_imgs_dir / f"pid_{pid}.png"
        dl = _download_image_to_png(str(product["img_url"]), cache_dst)
        if dl and dl.exists():
            candidates.append(dl)

    # Deduplicate and copy up to 2 refs into pack_ref_dir
    pack_ref_dir.mkdir(parents=True, exist_ok=True)
    resolved: list[Path] = []
    seen: set[str] = set()
    for c in candidates:
        key = str(c.resolve()).lower()
        if key in seen or not c.exists():
            continue
        seen.add(key)
        dst = pack_ref_dir / f"product_ref_{len(resolved) + 1}.png"
        try:
            with Image.open(c) as im:
                im.convert("RGB").save(dst, format="PNG")
            resolved.append(dst)
        except Exception:
            continue
        if len(resolved) >= 2:
            break

    if not resolved:
        resolved.append(_synthesize_placeholder_ref(product, pack_ref_dir / "product_ref_1.png"))

    return resolved


# ==============================================================================
# Selling Points, Visual Blueprint & Prompt Pack Builders
# ==============================================================================

def extract_selling_points(product: dict[str, Any]) -> list[str]:
    """Extract 4 crisp core selling points from mold_rule / spec_notes / name_zh."""
    name = str(product.get("name_zh") or "")
    mold = str(product.get("mold_rule") or product.get("spec_notes") or "")
    price_sku = str(product.get("price_sku_text") or "")
    blob = f"{name} {mold} {price_sku}"

    # Specialized precision points for known hero archetypes
    if any(k in blob for k in ("水垢", "魔力擦", "金刚砂")):
        return [
            "鱼鳞微颗粒金刚砂磨砂表层：遇水即擦，轻松瓦解顽固浴室玻璃/水龙头钙质水垢",
            "无手柄长方形三层加厚EVA海绵块（约10×5cm）：干湿两用握持贴合，不易变形掉渣",
            "纯物理沾水清洁（0液体/0化学喷雾）：不伤手不刺鼻，玻璃镜面一擦即亮零划痕",
            "高性价比多块装组合（蓝/薄荷绿双色区分厨卫）：单块仅30g，浴室镜/玻璃门/不锈钢全场景通用",
        ]

    # Dynamic extraction from mold_rule clauses
    raw_clauses = [
        c.strip(" 。；;，,（）()【】[]")
        for c in re.split(r"[+＋；;。!\n]|(?:\s*[-—]\s*)", mold)
        if len(c.strip(" 。；;，,（）()【】[]")) >= 4
    ]
    pts: list[str] = []
    for cl in raw_clauses:
        if cl not in pts:
            pts.append(cl)
        if len(pts) >= 4:
            break

    defaults = [
        f"精准还原实拍外观与核心结构（{name[:24]}）",
        "免工具秒上手操作体验，前3秒强视觉对比",
        "轻小耐用防潮防损设计，日常高频刚需实用",
        f"组合装高性价比方案（{price_sku.splitlines()[0][:28] if price_sku else '多件装更划算'}）",
    ]
    for d in defaults:
        if len(pts) >= 4:
            break
        pts.append(d)
    return pts[:4]


def _product_visual_spec_en(product: dict[str, Any]) -> dict[str, Any]:
    """Generate English visual descriptors & Vietnamese 15s script tailored to the SKU."""
    name = str(product.get("name_zh") or "")
    mold = str(product.get("mold_rule") or product.get("spec_notes") or "")
    cat = str(product.get("category_slug") or "")
    price_vnd = int((product.get("economics") or {}).get("price_vnd") or 49000)
    price_label = f"{price_vnd // 1000}K" if price_vnd >= 1000 else f"{price_vnd}₫"
    blob = f"{name} {mold}".lower()

    if any(k in blob for k in ("水垢", "魔力擦", "金刚砂")):
        return {
            "product_desc_en": (
                "exact handleless rectangular 3-layer glass limescale eraser sponge blocks (~10x5cm) "
                "matching the reference images 100%: thick high-density sky-blue EVA foam block with "
                "tan-gold fish-scale patterned carborundum emery abrasive top surface, AND thick mint-teal "
                "EVA foam block with crisp white fish-scale patterned abrasive top surface (NO handles, "
                "NO spray bottles, NO brand logos)"
            ),
            "setting_en": "bright sunlit modern Vietnamese home bathroom with glass shower partition, ceramic tiles, and chrome faucet",
            "macro_panels_en": [
                "Top-left: ultra-sharp macro closeup of the fine fish-scale carborundum emery abrasive surface pattern on the sky-blue rectangular sponge block catching soft daylight",
                "Top-right: macro side-angle cross-section closeup showing the thick 3-layer bonded EVA foam and abrasive top edge held lightly between clean fingertips",
                "Bottom-left: macro closeup of clear water droplets beading directly on the wet mint-teal fish-scale sponge surface (water-only cleaning, no chemical bottles)",
                "Bottom-right: macro action closeup of the wet sky-blue sponge edge wiping foggy white hard-water calcium buildup off bathroom shower glass, leaving crystal-clear mirror reflection",
            ],
            "scenes": [
                {
                    "id": "03_frame_01_hook",
                    "filename": "03_frame_01_hook.png",
                    "time_range": "0-3s",
                    "label": "0-3s PAIN HOOK",
                    "title_zh": "痛点钩子：浴室玻璃厚水垢发白发雾",
                    "image_scene_en": (
                        "Medium-close 9:16 vertical UGC shot inside a bright sunlit modern Vietnamese bathroom. "
                        "The host looks concerned while gesturing toward cloudy, foggy white hard-water calcium "
                        "limescale stains covering a glass shower door behind her, while holding up the exact "
                        "handleless rectangular sky-blue & mint-teal 3-layer fish-scale emery sponge block clearly "
                        "in foreground focus near the camera."
                    ),
                    "camera_motion": "Gentle handheld push-in toward the host's hand holding the sponge block beside the cloudy limescale glass",
                    "action_en": (
                        "The host gently lifts the rectangular sky-blue 3-layer fish-scale emery sponge block closer "
                        "toward the camera while glancing from the cloudy limescale-stained shower glass to the lens "
                        "with an expressive relatable look."
                    ),
                    "vi_vo": "Kính nhà tắm nhà chị em nào bị ố mốc cặn canxi mờ đục lau hoài không sạch thì dừng lại xem ngay nha!",
                    "vi_caption": "Kính ố cặn canxi lau mãi không ra? 😱",
                },
                {
                    "id": "03_frame_02_demo",
                    "filename": "03_frame_02_demo.png",
                    "time_range": "3-8s",
                    "label": "3-8s DEMO CLOSEUP",
                    "title_zh": "沾水实测特写：一擦瓦解顽固水垢",
                    "image_scene_en": (
                        "Tight 9:16 vertical POV hands-on macro closeup inside the bright sunlit bathroom "
                        "(hands and sage-green linen sleeve edge only — NO face in frame, ultra-crisp focus on the hand and sponge). "
                        "Chị Lan's clean wet hand grips the exact handleless rectangular sky-blue 3-layer "
                        "fish-scale emery sponge block (NO handle, exact sky-blue EVA foam + tan-gold scale abrasive face) "
                        "and presses it wet with clear tap water directly against cloudy white hard-water limescale spots "
                        "on the glass shower door, with sparkling clear water droplets rolling cleanly down the glass."
                    ),
                    "camera_motion": "Steady close-up macro tracking shot following the smooth back-and-forth wiping motion on the glass",
                    "action_en": (
                        "The clean wet hand glides the rectangular sky-blue fish-scale emery sponge smoothly across "
                        "the damp limescale-stained shower glass in steady short strokes; clear water droplets run "
                        "down as the cloudy calcium residue visibly clears beneath the sponge edge."
                    ),
                    "vi_vo": "Không cần hóa chất mùi hắc đâu, chỉ cần nhúng nước lã rồi chà nhẹ miếng mút nhám kim cương 3 lớp này.",
                    "vi_caption": "Chỉ cần nước lã • Không hóa chất 💧",
                },
                {
                    "id": "03_frame_03_contrast",
                    "filename": "03_frame_03_contrast.png",
                    "time_range": "8-13s",
                    "label": "8-13s BEFORE/AFTER",
                    "title_zh": "前后对比炸裂：左边雾蒙蒙右边镜面透亮",
                    "image_scene_en": (
                        "Dramatic 9:16 vertical before-and-after visual contrast shot on a sunlit Vietnamese "
                        "bathroom glass shower partition: the left half of the glass is noticeably cloudy and dull "
                        "with realistic white dried hard-water limescale streaks, while the right half is sparkling "
                        "crystal-clear mirror-transparent with sunlight glinting cleanly off the spotless glass; "
                        "the host's clean hand holds the exact rectangular sky-blue 3-layer fish-scale emery sponge "
                        "at the crisp dividing line."
                    ),
                    "camera_motion": "Slow horizontal micro-pan across the sharp dirty-to-clean dividing line with a gentle push-in",
                    "action_en": (
                        "The host's hand completes one final clean downward wipe along the sharp dividing line on "
                        "the shower glass, revealing sparkling transparent glass beside the cloudy uncleaned half "
                        "as sunlight gleams smoothly across the freshly cleaned surface."
                    ),
                    "vi_vo": "Nhìn sự khác biệt nè mọi người: một bên mờ đục, một bên trong veo soi gương được luôn mà không hề trầy kính!",
                    "vi_caption": "Trong veo như mới • Không trầy kính ✨",
                },
                {
                    "id": "03_frame_04_cta",
                    "filename": "03_frame_04_cta.png",
                    "time_range": "13-16s",
                    "label": "13-16s HOST CTA",
                    "title_zh": "女主微笑展示多块高性价比组合装",
                    "image_scene_en": (
                        "Warm bright 9:16 vertical UGC closing shot in the spotless sparkling sunlit Vietnamese "
                        "bathroom. The host smiles warmly and confidently toward the camera, holding up a neat "
                        "combo bundle of 4 exact handleless rectangular 3-layer fish-scale emery sponge blocks "
                        "(2 sky-blue with tan-gold scale top + 2 mint-teal with white scale top) stacked clearly "
                        "in her hands at chest level; spotless gleaming glass door and chrome faucet softly blurred behind."
                    ),
                    "camera_motion": "Slow warm push-in toward the smiling host holding the 4-block combo bundle",
                    "action_en": (
                        "The host smiles warmly, gently tilts the neat 4-piece combo bundle of sky-blue and "
                        "mint-teal 3-layer emery sponge blocks toward the camera with a slight nod of satisfaction "
                        "in bright sunlit bathroom light."
                    ),
                    "vi_vo": f"Giá chỉ từ {price_label} mà dùng siêu bền cho cả kính, gương lẫn vòi inox — bấm giỏ hàng góc trái mua ngay combo 2-4 miếng cho hời nhé!",
                    "vi_caption": f"Chỉ từ {price_label} • Bấm giỏ hàng ngay 🛒",
                },
            ],
        }

    # Generic adaptive blueprint for any SKU in Home / Beauty / Hair / 3C
    is_beauty_3c = cat in MINH_ANH_SLUGS
    setting_en = (
        "bright clean modern Vietnamese vanity table and minimalist desk bathed in soft morning daylight"
        if is_beauty_3c
        else "bright sunlit modern Vietnamese home kitchen and living space with clean stone countertop"
    )
    return {
        "product_desc_en": (
            f"exact product matching the reference image(s) 100% in geometry, silhouette, material finish, "
            f"and color ({name}; specifications: {mold[:180]}). NO brand logos, NO text overlays"
        ),
        "setting_en": setting_en,
        "macro_panels_en": [
            "Top-left: ultra-crisp macro closeup of the primary functional surface and key material texture from the reference product",
            "Top-right: macro closeup of precision craftsmanship, edges, thickness, and ergonomic grip detail held lightly in hand",
            "Bottom-left: macro closeup of core mechanism or active contact detail in clean natural light",
            "Bottom-right: neat multi-piece or finished-result closeup showing practical daily utility in spotless bright setting",
        ],
        "scenes": [
            {
                "id": "03_frame_01_hook",
                "filename": "03_frame_01_hook.png",
                "time_range": "0-3s",
                "label": "0-3s PAIN HOOK",
                "title_zh": "痛点钩子：3秒直击日常使用烦恼",
                "image_scene_en": (
                    f"Medium-close 9:16 vertical smartphone UGC shot in a {setting_en}. "
                    "The host holds up the exact product from the reference image clearly in foreground focus "
                    "with an expressive relatable look highlighting an everyday problem it solves."
                ),
                "camera_motion": "Gentle handheld push-in toward the host presenting the exact product in sharp foreground focus",
                "action_en": "The host smoothly brings the exact product slightly forward toward the camera with natural micro-hand movement in bright daylight.",
                "vi_vo": "Ai hay gặp cảnh bất tiện mỗi ngày thì nhất định phải biết món đồ nhỏ mà có võ này nha!",
                "vi_caption": "Món nhỏ mà cứu cánh cực đỉnh! 🔥",
            },
            {
                "id": "03_frame_02_demo",
                "filename": "03_frame_02_demo.png",
                "time_range": "3-8s",
                "label": "3-8s DEMO CLOSEUP",
                "title_zh": "近景实操演示：手感与核心功能特写",
                "image_scene_en": (
                    f"Authentic 9:16 vertical close-up hands-on UGC demonstration in a {setting_en}. "
                    "Clean hands actively operate the exact product from the reference image in sharp macro focus, "
                    "demonstrating smooth effortless everyday usability in natural window light."
                ),
                "camera_motion": "Steady macro close-up slow push-in tracking the smooth natural hand demonstration",
                "action_en": "Clean hands demonstrate the exact product steadily and smoothly in natural daylight with realistic subtle motion.",
                "vi_vo": "Thiết kế chắc chắn, cầm cực kỳ vừa tay — thao tác đúng vài giây là xong gọn gàng luôn.",
                "vi_caption": "Thao tác 3 giây gọn gàng ✨",
            },
            {
                "id": "03_frame_03_contrast",
                "filename": "03_frame_03_contrast.png",
                "time_range": "8-13s",
                "label": "8-13s BEFORE/AFTER",
                "title_zh": "前后对比呈现：立竿见影的效果反差",
                "image_scene_en": (
                    f"Clear 9:16 vertical before-and-after visual contrast shot in a {setting_en}. "
                    "Side-by-side visible improvement highlighting the tidy/clean/upgraded result on the right "
                    "vs messy/ordinary baseline on the left, with the exact product held cleanly in foreground."
                ),
                "camera_motion": "Smooth slow micro-pan highlighting the crisp before-and-after contrast",
                "action_en": "The host's hand presents the finished crisp result beside the exact product as daylight catches the clean surface.",
                "vi_vo": "So sánh trước và sau thấy khác hẳn luôn đó mọi người, vừa đẹp gọn lại tiết kiệm thời gian cực kỳ!",
                "vi_caption": "Trước & Sau khác biệt rõ rệt 😍",
            },
            {
                "id": "03_frame_04_cta",
                "filename": "03_frame_04_cta.png",
                "time_range": "13-16s",
                "label": "13-16s HOST CTA",
                "title_zh": "主播微笑口播+多件组合装价值收口",
                "image_scene_en": (
                    f"Warm bright 9:16 vertical closing UGC portrait in a {setting_en}. "
                    "The host smiles warmly and confidently at the camera holding up the exact product combo "
                    "neatly at chest height in inviting bright natural light."
                ),
                "camera_motion": "Slow warm push-in on the smiling host presenting the value combo pack",
                "action_en": "The host smiles brightly and gently tilts the exact product combo toward the lens with a warm confident nod.",
                "vi_vo": f"Giá hôm nay chỉ từ {price_label} thôi — bấm ngay giỏ hàng góc trái chốt combo siêu hời nha!",
                "vi_caption": f"Chỉ từ {price_label} • Bấm giỏ hàng ngay 🛒",
            },
        ],
    }


def build_video_prompts_pack(
    pid: str,
    product: dict[str, Any],
    char_card: dict[str, Any],
    pack_dir: Path,
    selling_points: list[str],
    spec: dict[str, Any],
) -> dict[str, Any]:
    """Build 04_video_prompts.json structure for Muse I2V, Local 4080 WF7 Wan2.1-VACE, and Seedance/Jimeng."""
    scenes = spec["scenes"]
    char_anchor = char_card["prompt_anchor"]
    prod_en = spec["product_desc_en"]
    white_bg_path = str(pack_dir / "01_white_bg_views.png")
    detail_4grid_path = str(pack_dir / "02_detail_4grid.png")
    char_card_path = str(char_card.get("image_path") or "")

    # 1. Muse Infinite Canvas (I2V) Anti-Morph Prompts
    muse_scenes = []
    for idx, sc in enumerate(scenes, start=1):
        frame_file = sc["filename"]
        frame_abs = str(pack_dir / frame_file)
        muse_prompt = (
            f"[MUSE I2V SCENE {idx} · {sc['time_range']} · {sc['label']}] "
            f"FIRST FRAME: {frame_file}. "
            f"ANCHOR REFS: 01_white_bg_views.png (exact product geometry) + 02_detail_4grid.png (macro surface texture) + "
            f"{Path(char_card_path).name if char_card_path else char_card['id']}. "
            f"HOST: {char_anchor}. "
            f"PRODUCT: {prod_en}. "
            f"ACTION: {sc['action_en']} "
            f"CAMERA: {sc['camera_motion']}. Natural handheld 9:16 TikTok UGC smartphone look, realistic lighting & water/surface physics. "
            f"{ANTI_MORPH_GUARDRAIL}"
        )
        muse_scenes.append(
            {
                "scene_index": idx,
                "scene_id": sc["id"],
                "time_range": sc["time_range"],
                "title_zh": sc["title_zh"],
                "first_frame_file": frame_file,
                "first_frame_path": frame_abs,
                "reference_files": [
                    "01_white_bg_views.png",
                    "02_detail_4grid.png",
                    frame_file,
                ],
                "camera_motion": sc["camera_motion"],
                "prompt": muse_prompt,
                "negative_prompt": WAN21_NEGATIVE_PROMPT,
            }
        )

    muse_pack = {
        "platform": "Muse Infinite Canvas (Image-to-Video · Anti-Morph Locked)",
        "workflow_guide": [
            "1. 在 Muse Infinite Canvas 上传 `01_white_bg_views.png` + `02_detail_4grid.png` 作为产品外观锁死参考图，并附加固定人物卡。",
            "2. 依次将 `03_frame_01_hook.png` ~ `03_frame_04_cta.png` 设为各分镜的首帧图 (First Frame)。",
            "3. 粘贴下方对应分镜的 Anti-Morph I2V Prompt；运动强度设为 Low-Medium (0.35~0.50)，仅驱动微推镜与手部/水流物理动作，严禁产品形变。",
        ],
        "reference_assets": {
            "white_bg_views": white_bg_path,
            "detail_4grid": detail_4grid_path,
            "character_card": char_card_path,
        },
        "recommended_settings": {
            "aspect_ratio": "9:16",
            "duration_per_clip_sec": 4,
            "motion_strength": "0.40 (low-medium, camera-motion-first)",
            "reference_lock_weight": "high",
        },
        "global_anti_morph_guardrail": ANTI_MORPH_GUARDRAIL,
        "scenes": muse_scenes,
    }

    # 2. Local RTX 4080 WF7 Wan2.1-VACE Jobs (¥0 cost)
    wan_jobs = []
    for idx, sc in enumerate(scenes, start=1):
        frame_abs = str(pack_dir / sc["filename"])
        motion_prompt = (
            f"Realistic handheld 9:16 vertical TikTok UGC video. {sc['action_en']} "
            f"{sc['camera_motion']}. Preserve the exact product geometry, color, and texture from the "
            f"start image; DO NOT morph, rotate arbitrarily, or redesign the product. "
            f"Natural authentic daylight, crisp texture, no text, no watermark."
        )
        wan_jobs.append(
            {
                "job_id": f"wf16_{pid}_s{idx:02d}",
                "scene_id": sc["id"],
                "time_range": sc["time_range"],
                "title_zh": sc["title_zh"],
                "comfy_url": COMFY_URL,
                "pipeline": "WF7_Wan2.1-VACE-1.3B_FirstFrameLocked",
                "start_image_path": frame_abs,
                "ref_product_sheet": white_bg_path,
                "ref_detail_grid": detail_4grid_path,
                "positive_prompt": motion_prompt,
                "negative_prompt": WAN21_NEGATIVE_PROMPT,
                "workflow_params": {
                    "model": "diffusion_pytorch_model.safetensors",
                    "vae": "Wan2.1_VAE.pth",
                    "t5_encoder": "models_t5_umt5-xxl-enc-bf16.pth",
                    "width": 480,
                    "height": 832,
                    "num_frames": 57,
                    "frame_rate": 16,
                    "steps": 24,
                    "cfg": 5.5,
                    "shift": 5.0,
                    "scheduler": "unipc",
                    "strength": 1.0,
                    "vace_start_percent": 0.0,
                    "vace_end_percent": 1.0,
                },
                "filename_prefix": f"wf16_{pid}/s{idx:02d}_{sc['id']}",
            }
        )

    local_4080_pack = {
        "engine": "Local RTX 4080 ComfyUI · WF7 Wan2.1-VACE-1.3B (¥0 GPU Cost)",
        "comfy_url": COMFY_URL,
        "compatible_script": "workflows/wf7_ai_hook_generator.py",
        "jobs": wan_jobs,
    }

    # 3. Seedance 2.0 / Jimeng Optional Mega-Winner Backup + Vietnamese 15s VO
    zh_storyboard = [
        f"分镜{i} ({sc['time_range']} · {sc['label']}): {sc['title_zh']} — 画面锚定 {sc['filename']}，保持产品几何与人物 {char_card['display_name_vi']} 一致，无画面文字。"
        for i, sc in enumerate(scenes, start=1)
    ]
    en_storyboard = [
        f"Shot {i} ({sc['time_range']} · {sc['label']}): {sc['action_en']} Camera: {sc['camera_motion']}. Lock product geometry & host identity ({char_card['display_name_vi']}). Zero text."
        for i, sc in enumerate(scenes, start=1)
    ]
    vi_segments = [
        {
            "time_range": sc["time_range"],
            "scene_id": sc["id"],
            "voiceover_vi": sc["vi_vo"],
            "on_screen_caption_vi": sc["vi_caption"],
        }
        for sc in scenes
    ]
    full_vi_vo = " ".join(seg["voiceover_vi"] for seg in vi_segments)

    seedance_pack = {
        "use_case": "Mega-Winner Optional Backup (Seedance 2.0 / 即梦 Jimeng 15s Storyboard + Vietnamese VO)",
        "host_character": char_card["name"],
        "voice_style_vi": char_card.get("voice_style_vi", ""),
        "cta_price_anchor": (product.get("price_sku_text") or "").replace("\n", " | "),
        "zh_storyboard_15s": zh_storyboard,
        "en_storyboard_15s": en_storyboard,
        "vi_voiceover_15s": {
            "full_script_vi": full_vi_vo,
            "segments": vi_segments,
        },
        "anti_morph_reminder": "上传 01_white_bg_views.png + 人物卡作为多图参考，开启主体一致性，严禁自由旋转变形产品结构。",
    }

    return {
        "schema_version": "1.0",
        "generated_at": _now_vn().isoformat(timespec="seconds"),
        "pid": str(pid),
        "jackcao_test_pid": product.get("jackcao_test_pid"),
        "name_zh": product.get("name_zh") or "",
        "character_id": char_card["id"],
        "character_name": char_card["name"],
        "selling_points": selling_points,
        "muse_i2v_anti_morph_prompts": muse_pack,
        "local_4080_wan21_vace_jobs": local_4080_pack,
        "seedance_jimeng_backup_prompts": seedance_pack,
    }


def format_video_prompts_txt(prompts_data: dict[str, Any]) -> str:
    """Render copy-ready plain-text prompt workbook (`04_video_prompts.txt`)."""
    lines: list[str] = []
    lines.append("=" * 84)
    lines.append(f"WF16 4-PIECE ASSET PACK · VIDEO PROMPTS WORKBOOK")
    lines.append(f"PID: {prompts_data['pid']} | SKU: {prompts_data['name_zh']}")
    lines.append(f"HOST: {prompts_data['character_name']} ({prompts_data['character_id']})")
    lines.append(f"GENERATED: {prompts_data['generated_at']}")
    lines.append("=" * 84)
    lines.append("")
    lines.append("[CORE 4 SELLING POINTS]")
    for i, sp in enumerate(prompts_data.get("selling_points") or [], start=1):
        lines.append(f"  {i}. {sp}")
    lines.append("")

    # Section 1: Muse Infinite Canvas
    muse = prompts_data["muse_i2v_anti_morph_prompts"]
    lines.append("-" * 84)
    lines.append("SECTION 1 · MUSE INFINITE CANVAS (I2V ANTI-MORPH LOCKED PROMPTS)")
    lines.append("-" * 84)
    for step in muse.get("workflow_guide") or []:
        lines.append(step)
    lines.append(f"Ref Sheets: 01_white_bg_views.png | 02_detail_4grid.png | {muse['reference_assets'].get('character_card', '')}")
    lines.append("")
    for sc in muse.get("scenes") or []:
        lines.append(f">>> Scene {sc['scene_index']} ({sc['time_range']}) · {sc['title_zh']}")
        lines.append(f"First Frame : {sc['first_frame_file']}")
        lines.append(f"Camera      : {sc['camera_motion']}")
        lines.append(f"PROMPT      :\n{sc['prompt']}")
        lines.append(f"NEGATIVE    : {sc['negative_prompt']}")
        lines.append("")

    # Section 2: Local 4080 WF7 Wan2.1-VACE
    wan = prompts_data["local_4080_wan21_vace_jobs"]
    lines.append("-" * 84)
    lines.append(f"SECTION 2 · {wan['engine']} ({wan['comfy_url']})")
    lines.append("-" * 84)
    for job in wan.get("jobs") or []:
        wp = job["workflow_params"]
        lines.append(f"[{job['job_id']}] {job['time_range']} · {job['title_zh']}")
        lines.append(f"  Start Image : {job['start_image_path']}")
        lines.append(f"  Params      : {wp['width']}x{wp['height']}, {wp['num_frames']} frames @ {wp['frame_rate']}fps, steps={wp['steps']}, cfg={wp['cfg']}, strength={wp['strength']}")
        lines.append(f"  Positive    : {job['positive_prompt']}")
        lines.append(f"  Negative    : {job['negative_prompt']}")
        lines.append("")

    # Section 3: Seedance / Jimeng + Vietnamese 15s VO
    sd = prompts_data["seedance_jimeng_backup_prompts"]
    lines.append("-" * 84)
    lines.append("SECTION 3 · SEEDANCE 2.0 / JIMENG BACKUP + VIETNAMESE 15s VOICEOVER")
    lines.append("-" * 84)
    lines.append("[CN Storyboard 15s]")
    for s in sd.get("zh_storyboard_15s") or []:
        lines.append(f"  - {s}")
    lines.append("")
    lines.append("[EN Storyboard 15s]")
    for s in sd.get("en_storyboard_15s") or []:
        lines.append(f"  - {s}")
    lines.append("")
    lines.append(f"[Vietnamese 15s Voiceover · {sd.get('voice_style_vi', '')}]")
    vo = sd["vi_voiceover_15s"]
    for seg in vo.get("segments") or []:
        lines.append(f"  ({seg['time_range']}) VO     : {seg['voiceover_vi']}")
        lines.append(f"           Caption: {seg['on_screen_caption_vi']}")
    lines.append("")
    lines.append("[Full Vietnamese TTS Copy]")
    lines.append(vo.get("full_script_vi", ""))
    lines.append("")
    return "\n".join(lines)


# ==============================================================================
# Pillow Composition Fallbacks & 4-Panel Storyboard Sheet
# ==============================================================================

def _crop_character_portrait(char_card_path: Path | None) -> Image.Image | None:
    """Extract clean front portrait panel from a 3-panel turnaround character card."""
    if not char_card_path or not char_card_path.exists():
        return None
    try:
        with Image.open(char_card_path) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            if w > int(h * 1.35):
                # 3-panel turnaround card -> crop clean left panel
                return rgb.crop((0, 0, w // 3, h))
            return rgb
    except Exception:
        return None


def _compose_white_bg_fallback(ref_images: list[Path], out_path: Path, size: tuple[int, int] = (1440, 810)) -> Path:
    """Zero-text clean pure white studio multi-angle sheet (Front | 3/4 | Side/Back)."""
    W, H = size
    canvas = Image.new("RGB", (W, H), (255, 255, 255))
    img1 = Image.open(ref_images[0]).convert("RGB")
    img2 = Image.open(ref_images[1]).convert("RGB") if len(ref_images) > 1 else ImageOps.mirror(img1)

    panel_w = 400
    panel_h = 540
    xs = [70, (W - panel_w) // 2, W - 70 - panel_w]
    y0 = (H - panel_h) // 2

    views = [
        ImageOps.contain(img1, (panel_w, panel_h), method=Image.Resampling.LANCZOS),
        ImageOps.contain(
            img1.rotate(-6, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=(255, 255, 255)),
            (panel_w, panel_h),
            method=Image.Resampling.LANCZOS,
        ),
        ImageOps.contain(img2, (panel_w, panel_h), method=Image.Resampling.LANCZOS),
    ]
    draw = ImageDraw.Draw(canvas)
    for x, vw in zip(xs, views):
        # Soft neutral studio floor oval shadow
        draw.ellipse([x + 40, y0 + panel_h - 32, x + panel_w - 40, y0 + panel_h + 6], fill=(238, 241, 244))
        px = x + (panel_w - vw.width) // 2
        py = y0 + (panel_h - vw.height) // 2
        canvas.paste(vw, (px, py))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG")
    return out_path


def _compose_detail_4grid_fallback(ref_images: list[Path], out_path: Path, size: tuple[int, int] = (1200, 1200)) -> Path:
    """Zero-text clean 2x2 macro detail 4-grid for direct I2V ingestion."""
    W, H = size
    gutter = 14
    cell_w = (W - gutter * 3) // 2
    cell_h = (H - gutter * 3) // 2
    canvas = Image.new("RGB", (W, H), (255, 255, 255))

    im1 = Image.open(ref_images[0]).convert("RGB")
    im2 = Image.open(ref_images[1]).convert("RGB") if len(ref_images) > 1 else im1

    def _macro_crop(im: Image.Image, box_frac: tuple[float, float, float, float], sharp: float = 1.25) -> Image.Image:
        iw, ih = im.size
        crop = im.crop(
            (
                int(iw * box_frac[0]),
                int(ih * box_frac[1]),
                int(iw * box_frac[2]),
                int(ih * box_frac[3]),
            )
        )
        fitted = ImageOps.fit(crop, (cell_w, cell_h), method=Image.Resampling.LANCZOS)
        return ImageEnhance.Sharpness(fitted).enhance(sharp)

    tiles = [
        _macro_crop(im1, (0.18, 0.16, 0.78, 0.76), 1.35),
        _macro_crop(im1, (0.28, 0.28, 0.92, 0.92), 1.30),
        _macro_crop(im2, (0.16, 0.16, 0.78, 0.78), 1.35),
        _macro_crop(im2, (0.10, 0.20, 0.90, 0.92), 1.20),
    ]
    positions = [
        (gutter, gutter),
        (gutter * 2 + cell_w, gutter),
        (gutter, gutter * 2 + cell_h),
        (gutter * 2 + cell_w, gutter * 2 + cell_h),
    ]
    for tile, pos in zip(tiles, positions):
        canvas.paste(tile, pos)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG")
    return out_path


def _compose_frame_9x16_fallback(
    ref_images: list[Path],
    char_card_path: Path | None,
    scene_idx: int,
    out_path: Path,
    size: tuple[int, int] = (720, 1280),
) -> Path:
    """Zero-text 9:16 vertical first-frame fallback blending host portrait + real product ref."""
    W, H = size
    tones = [
        (241, 245, 248),  # Hook cool daylight
        (235, 246, 244),  # Demo fresh water tone
        (246, 244, 238),  # Before/After warm neutral
        (244, 248, 242),  # CTA bright lifestyle
    ]
    bg = tones[(scene_idx - 1) % len(tones)]
    canvas = Image.new("RGB", (W, H), bg)

    prod_im = Image.open(ref_images[0]).convert("RGB")
    prod_im2 = Image.open(ref_images[1]).convert("RGB") if len(ref_images) > 1 else prod_im
    char_im = _crop_character_portrait(char_card_path)

    if scene_idx in (1, 4) and char_im is not None:
        # Host upper-middle + product prominently framed in lower-center foreground
        host_fit = ImageOps.fit(char_im, (W, int(H * 0.72)), method=Image.Resampling.LANCZOS, centering=(0.5, 0.25))
        canvas.paste(host_fit, (0, 0))
        prod_card = ImageOps.fit(prod_im, (340, 340), method=Image.Resampling.LANCZOS)
        border = ImageOps.expand(prod_card, border=10, fill=(255, 255, 255))
        canvas.paste(border, ((W - border.width) // 2, H - border.height - 80))
    elif scene_idx == 2:
        # Macro product hero closeup
        macro = ImageOps.fit(prod_im, (W, H), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        canvas.paste(ImageEnhance.Contrast(macro).enhance(1.06), (0, 0))
    else:
        # Scene 3: Split Before/After visual contrast
        left_im = ImageEnhance.Brightness(
            ImageOps.fit(prod_im, (W // 2, H), method=Image.Resampling.LANCZOS)
        ).enhance(0.76).filter(ImageFilter.GaussianBlur(radius=2.5))
        right_im = ImageEnhance.Contrast(
            ImageOps.fit(prod_im2, (W - W // 2, H), method=Image.Resampling.LANCZOS)
        ).enhance(1.12)
        canvas.paste(left_im, (0, 0))
        canvas.paste(right_im, (W // 2, 0))
        draw = ImageDraw.Draw(canvas)
        draw.line([(W // 2, 0), (W // 2, H)], fill=(255, 255, 255), width=6)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG")
    return out_path


def compose_storyboard_sheet(
    frame_paths: list[Path],
    scenes: list[dict[str, Any]],
    product: dict[str, Any],
    char_card: dict[str, Any],
    out_path: Path,
) -> Path:
    """Compose a crisp 4-panel horizontal 9:16 storyboard contact sheet (`03_storyboard_9x16.png`)."""
    fw, fh = 360, 640
    gap = 26
    pad_x = 34
    header_h = 104
    footer_h = 96
    W = pad_x * 2 + fw * 4 + gap * 3
    H = header_h + fh + footer_h

    canvas = Image.new("RGB", (W, H), (248, 249, 252))
    draw = ImageDraw.Draw(canvas)

    # Top sleek header bar
    draw.rectangle([0, 0, W, header_h - 10], fill=(20, 26, 38))
    f_title = _font(26, bold=True)
    f_sub = _font(17, bold=False)
    f_badge = _font(18, bold=True)
    f_cap = _font(16, bold=False)

    pid = str(product.get("pid") or "")
    name = str(product.get("name_zh") or pid)[:48]
    _draw_mixed_text(draw, (pad_x, 18), f"9:16 STORYBOARD · {name}", size=26, fill=(255, 255, 255), bold=True)
    _draw_mixed_text(
        draw,
        (pad_x, 54),
        f"PID: {pid}   |   HOST: {char_card['name']}   |   4-SHOT TIKTOK UGC FLOW (16s)",
        size=17,
        fill=(182, 198, 224),
        bold=False,
    )

    pill_colors = [
        (220, 68, 55),   # 0-3s Hook
        (36, 128, 214),  # 3-8s Demo
        (22, 160, 122),  # 8-13s Contrast
        (142, 74, 210),  # 13-16s CTA
    ]

    for idx, (fp, sc) in enumerate(zip(frame_paths, scenes)):
        x = pad_x + idx * (fw + gap)
        y = header_h
        # Drop frame card border
        draw.rounded_rectangle([x - 4, y - 4, x + fw + 4, y + fh + 4], radius=14, fill=(224, 230, 240))
        with Image.open(fp) as fim:
            thumb = ImageOps.fit(fim.convert("RGB"), (fw, fh), method=Image.Resampling.LANCZOS)
        canvas.paste(thumb, (x, y))

        # Scene badge pill below frame
        py = y + fh + 14
        col = pill_colors[idx % len(pill_colors)]
        draw.rounded_rectangle([x, py, x + fw, py + 32], radius=8, fill=col)
        draw.text((x + 12, py + 5), f"S{idx + 1} · {sc['label']}", font=f_badge, fill=(255, 255, 255))
        draw.text((x + 4, py + 40), sc["title_zh"][:22], font=f_cap, fill=(38, 46, 62))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG")
    return out_path


# ==============================================================================
# Task 2 Main Engine: generate_asset_pack
# ==============================================================================

def _update_asset_packs_index(
    manifest: dict[str, Any],
    index_path: Path = ASSET_PACKS_INDEX_PATH,
) -> dict[str, Any]:
    index = _load_json(index_path, {}) or {}
    packs = index.get("packs") if isinstance(index.get("packs"), dict) else {}
    jmap = index.get("jackcao_pid_map") if isinstance(index.get("jackcao_pid_map"), dict) else {}

    pid = str(manifest["pid"])
    packs[pid] = {
        "pid": pid,
        "jackcao_test_pid": manifest.get("jackcao_test_pid"),
        "name_zh": manifest.get("name_zh"),
        "category_slug": manifest.get("category_slug"),
        "character_id": manifest.get("character_id"),
        "character_name": manifest.get("character_name"),
        "status": "ready",
        "badge": "已出4件套",
        "generation_mode": manifest.get("generation_mode"),
        "pack_dir": manifest.get("pack_dir"),
        "web_prefix": f"/shared_files/asset_packs/{pid}",
        "files": manifest.get("files"),
        "generated_at": manifest.get("generated_at"),
    }
    if manifest.get("jackcao_test_pid"):
        jmap[str(manifest["jackcao_test_pid"])] = pid

    new_index = {
        "updated_at": _now_vn().isoformat(timespec="seconds"),
        "pack_count": len(packs),
        "packs": packs,
        "jackcao_pid_map": jmap,
    }
    _atomic_write_json(index_path, new_index)
    return new_index


def generate_asset_pack(
    pid: str,
    char_id: str = "auto",
    use_ai: bool = True,
    force: bool = False,
    *,
    scored_path: Path = PRODUCT_POOL_SCORED_PATH,
    suppliers_path: Path = SUPPLIERS_DB_PATH,
    scout_rounds_dir: Path = SCOUT_ROUNDS_DIR,
    fastmoss_path: Path = FASTMOSS_SCOUT_PATH,
    cards_path: Path = CHARACTER_CARDS_PATH,
    asset_packs_dir: Path = ASSET_PACKS_DIR,
    index_path: Path = ASSET_PACKS_INDEX_PATH,
    scout_imgs_dir: Path = SCOUT_IMGS_DIR,
    ready_dir: Path = READY_TO_UPLOAD_DIR,
    cfg_path: Path = AI_VISION_CFG_PATH,
    product_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate a complete standardized 4-Piece Asset Pack for a TikTok Shop SKU."""
    product = (
        dict(product_override)
        if product_override is not None
        else lookup_product(
            pid,
            scored_path=scored_path,
            suppliers_path=suppliers_path,
            scout_rounds_dir=scout_rounds_dir,
            fastmoss_path=fastmoss_path,
        )
    )
    canonical_pid = str(product.get("pid") or pid).strip()
    char_card = select_character_card(product, char_id=char_id, cards_path=cards_path)
    char_img_path = Path(char_card["image_path"]) if char_card.get("image_path") else None
    char_img_exists = bool(char_img_path and char_img_path.exists())

    pack_dir = asset_packs_dir / canonical_pid
    pack_ref_dir = pack_dir / "_refs"
    pack_dir.mkdir(parents=True, exist_ok=True)

    ref_images = resolve_product_ref_images(
        canonical_pid,
        product,
        pack_ref_dir=pack_ref_dir,
        scout_imgs_dir=scout_imgs_dir,
        ready_dir=ready_dir,
        allow_download=use_ai,
    )
    selling_points = extract_selling_points(product)
    spec = _product_visual_spec_en(product)

    ai_ok_count = 0
    fallback_count = 0
    errors: list[str] = []

    def _run_plate(
        refs: list[Path],
        prompt: str,
        out_path: Path,
        size: tuple[int, int],
        aspect_ratio: str,
        fallback_fn,
    ) -> str:
        nonlocal ai_ok_count, fallback_count
        if use_ai:
            try:
                gemini_generate_image(
                    ref_images=refs,
                    prompt=prompt,
                    out_path=out_path,
                    size=size,
                    aspect_ratio=aspect_ratio,
                    force=force,
                    cfg_path=cfg_path,
                )
                ai_ok_count += 1
                return "gemini_ai"
            except Exception as exc:
                errors.append(f"{out_path.name}: {str(exc)[:180]}")
                print(f"  [fallback -> Pillow] {out_path.name}: {str(exc)[:140]}", flush=True)
        fallback_fn()
        fallback_count += 1
        return "pillow_fallback"

    # ── Piece 1: 01_white_bg_views.png ────────────────────────────────────────
    p1_path = pack_dir / "01_white_bg_views.png"
    p1_prompt = (
        "Clean commercial e-commerce studio product turnaround sheet on a pure solid white background (#FFFFFF), "
        "horizontal 16:9 layout showing 3 evenly spaced studio views side-by-side: "
        "(1) Left: crisp front-facing view; (2) Center: 3/4 isometric hero angle showing depth & thickness; "
        "(3) Right: side/back & alternate color angle. "
        f"PRODUCT: {spec['product_desc_en']}. "
        "Strictly preserve exact product geometry, dimensions, material texture, and colors from the reference images. "
        "Soft natural studio floor shadow only, crisp sharp focus. "
        "STRICTLY NO text, NO labels, NO numbers, NO arrows, NO watermarks, NO logos, NO decorative graphics."
    )
    print(f"[WF16] Generating Piece 1/4: {p1_path.name} ...", flush=True)
    p1_mode = _run_plate(
        refs=ref_images,
        prompt=p1_prompt,
        out_path=p1_path,
        size=(1440, 810),
        aspect_ratio="16:9",
        fallback_fn=lambda: _compose_white_bg_fallback(ref_images, p1_path),
    )

    # ── Piece 2: 02_detail_4grid.png ──────────────────────────────────────────
    p2_path = pack_dir / "02_detail_4grid.png"
    p2_prompt = (
        "Clean 2x2 square 4-panel macro detail photography grid separated by thin crisp white divider lines. "
        f"PRODUCT: {spec['product_desc_en']}. "
        "Strictly preserve exact product geometry, colors, and surface patterns from the reference images. "
        "Four macro selling-point panels: "
        + " | ".join(spec["macro_panels_en"])
        + ". Photorealistic commercial macro lighting, sharp textures. "
        "STRICTLY ZERO TEXT on image: NO words, NO numbers, NO letters, NO Chinese/Vietnamese characters, "
        "NO callout icons, NO arrows, NO watermarks (must be clean raw photo grid for AI I2V video generation)."
    )
    print(f"[WF16] Generating Piece 2/4: {p2_path.name} ...", flush=True)
    p2_mode = _run_plate(
        refs=ref_images,
        prompt=p2_prompt,
        out_path=p2_path,
        size=(1200, 1200),
        aspect_ratio="1:1",
        fallback_fn=lambda: _compose_detail_4grid_fallback(ref_images, p2_path),
    )

    # ── Piece 3: 03_frame_01..04 + 03_storyboard_9x16.png ─────────────────────
    frame_paths: list[Path] = []
    frame_modes: dict[str, str] = {}
    scene_refs = list(ref_images)
    if char_img_exists and char_img_path is not None:
        scene_refs.append(char_img_path)

    for idx, sc in enumerate(spec["scenes"], start=1):
        fp = pack_dir / sc["filename"]
        # Always pass both product refs + character card so host identity/outfit never drifts on any scene
        refs_for_scene = scene_refs
        frame_prompt = (
            "Authentic vertical 9:16 TikTok shopping UGC first-frame photograph, natural smartphone lighting, "
            "photorealistic skin and home textures, crisp focus. "
            f"HOST IDENTITY ANCHOR (keep exact face, hairstyle, and outfit matching the attached character sheet): {char_card['prompt_anchor']}. "
            f"PRODUCT IDENTITY ANCHOR (keep exact geometry, colors, layers, and texture matching the attached product reference images — DO NOT redesign or add handles): {spec['product_desc_en']}. "
            f"SCENE ({sc['time_range']} · {sc['label']}): {sc['image_scene_en']} "
            "STRICTLY ZERO TEXT: NO words, NO subtitles, NO captions, NO TikTok UI icons, NO logos, NO stickers, NO watermarks."
        )
        print(f"[WF16] Generating Piece 3/4 Frame {idx}/4: {fp.name} ...", flush=True)
        fmode = _run_plate(
            refs=refs_for_scene,
            prompt=frame_prompt,
            out_path=fp,
            size=(720, 1280),
            aspect_ratio="9:16",
            fallback_fn=lambda _fp=fp, _idx=idx: _compose_frame_9x16_fallback(
                ref_images, char_img_path if char_img_exists else None, _idx, _fp
            ),
        )
        frame_paths.append(fp)
        frame_modes[sc["filename"]] = fmode

    p3_sheet_path = pack_dir / "03_storyboard_9x16.png"
    compose_storyboard_sheet(frame_paths, spec["scenes"], product, char_card, p3_sheet_path)

    # ── Piece 4: 04_video_prompts.json + 04_video_prompts.txt ─────────────────
    prompts_data = build_video_prompts_pack(
        pid=canonical_pid,
        product=product,
        char_card=char_card,
        pack_dir=pack_dir,
        selling_points=selling_points,
        spec=spec,
    )
    p4_json_path = pack_dir / "04_video_prompts.json"
    p4_txt_path = pack_dir / "04_video_prompts.txt"
    _atomic_write_json(p4_json_path, prompts_data)
    p4_txt_path.write_text(format_video_prompts_txt(prompts_data), encoding="utf-8")

    # ── Manifest & Index Update ───────────────────────────────────────────────
    if ai_ok_count > 0 and fallback_count == 0:
        gen_mode = "gemini_ai"
    elif ai_ok_count > 0 and fallback_count > 0:
        gen_mode = "hybrid_ai_fallback"
    else:
        gen_mode = "pillow_fallback"

    manifest = {
        "schema_version": "1.0",
        "generated_at": _now_vn().isoformat(timespec="seconds"),
        "pid": canonical_pid,
        "jackcao_test_pid": product.get("jackcao_test_pid"),
        "name_zh": product.get("name_zh") or "",
        "category_slug": product.get("category_slug") or "",
        "category_zh": product.get("category_zh") or "",
        "character_id": char_card["id"],
        "character_name": char_card["name"],
        "character_card_path": str(char_img_path) if char_img_path else "",
        "character_card_exists": char_img_exists,
        "status": "ready",
        "badge": "已出4件套",
        "generation_mode": gen_mode,
        "ai_generated_count": ai_ok_count,
        "fallback_count": fallback_count,
        "fallback_notes": errors,
        "pack_dir": str(pack_dir),
        "reference_images": [str(p) for p in ref_images],
        "selling_points": selling_points,
        "plate_modes": {
            "01_white_bg_views.png": p1_mode,
            "02_detail_4grid.png": p2_mode,
            **frame_modes,
        },
        "files": {
            "white_bg_views": str(p1_path),
            "detail_4grid": str(p2_path),
            "storyboard_9x16": str(p3_sheet_path),
            "frames_9x16": [str(fp) for fp in frame_paths],
            "video_prompts_json": str(p4_json_path),
            "video_prompts_txt": str(p4_txt_path),
            "manifest": str(pack_dir / "manifest.json"),
        },
    }
    _atomic_write_json(pack_dir / "manifest.json", manifest)
    _update_asset_packs_index(manifest, index_path=index_path)

    print(
        f"[WF16] Asset Pack READY for {canonical_pid} ({gen_mode}, ai={ai_ok_count}, fb={fallback_count}) -> {pack_dir}",
        flush=True,
    )
    return manifest


# ==============================================================================
# Task 3 Engine: Surging Blackhorse Velocity Tracker (`track_rising_velocity`)
# ==============================================================================

def compute_velocity_metrics(
    cur_item: dict[str, Any],
    prev_item: dict[str, Any] | None,
    total_score: float,
) -> dict[str, Any]:
    """Compute velocity, acceleration ratio, blackhorse flag, and weighted rank score for one SKU."""
    sales_28d = max(0, int(cur_item.get("sales_28d") or 0))
    sales_7d = max(0, int(cur_item.get("sales_7d") or 0))
    video_count = max(0, int(cur_item.get("video_count") or 0))
    price_vnd = max(0, int(cur_item.get("price_vnd") or 0))
    score = float(total_score or 0.0)

    daily_velocity = round(sales_7d / 7.0, 2)
    avg_28d_daily = round(sales_28d / 28.0, 2)
    denom = max(1.0, sales_28d / 28.0)
    accel_ratio = round((sales_7d / 7.0) / denom, 3)

    has_prior = prev_item is not None
    if has_prior:
        prev_s28 = max(0, int(prev_item.get("sales_28d") or 0))
        prev_s7 = max(0, int(prev_item.get("sales_7d") or 0))
        prev_vc = max(0, int(prev_item.get("video_count") or 0))
        delta_sales_28d = sales_28d - prev_s28
        delta_sales_7d = sales_7d - prev_s7
        delta_sales = delta_sales_28d if delta_sales_28d != 0 else delta_sales_7d
        delta_video_count = video_count - prev_vc
    else:
        delta_sales_28d = 0
        delta_sales_7d = 0
        delta_sales = 0
        delta_video_count = 0

    # Core blackhorse filter rule:
    # (accel_ratio >= 1.25 OR delta_sales >= 50) AND (video_count <= 2500 OR score >= 78)
    surge_trigger = (accel_ratio >= BLACKHORSE_ACCEL_MIN) or (delta_sales >= BLACKHORSE_DELTA_SALES_MIN)
    opportunity_gate = (video_count <= BLACKHORSE_LOW_COMP_VIDEOS_MAX) or (score >= BLACKHORSE_HIGH_SCORE_MIN)
    is_blackhorse = bool(surge_trigger and opportunity_gate)

    # Weighted blend (0-100):
    #   35 pts acceleration + delta momentum
    #   25 pts daily sales velocity (log-scaled up to 500/day)
    #   20 pts low video competition (early pre-saturation advantage)
    #   20 pts 6-dim total quality score
    base_accel_pts = min(35.0, max(0.0, (accel_ratio - 0.5) / 2.5) * 35.0)
    delta_bonus_pts = min(12.0, (max(0, delta_sales) / 100.0) * 12.0) if has_prior else 0.0
    pts_accel = round(min(35.0, base_accel_pts + delta_bonus_pts), 2)

    pts_velocity = round(
        min(25.0, (math.log1p(max(0.0, daily_velocity)) / math.log1p(500.0)) * 25.0),
        2,
    )

    if video_count <= 300:
        pts_low_comp = 20.0
    elif video_count <= 800:
        pts_low_comp = 17.0
    elif video_count <= 1500:
        pts_low_comp = 14.0
    elif video_count <= 2500:
        pts_low_comp = 10.0
    elif video_count <= 5000:
        pts_low_comp = 5.0
    else:
        pts_low_comp = 2.0

    pts_quality = round(max(0.0, min(20.0, (score / 100.0) * 20.0)), 2)
    blackhorse_rank_score = round(pts_accel + pts_velocity + pts_low_comp + pts_quality, 2)

    reasons: list[str] = []
    if accel_ratio >= BLACKHORSE_ACCEL_MIN:
        reasons.append(f"7日加速 {accel_ratio:.2f}x (≥1.25x)")
    if delta_sales >= BLACKHORSE_DELTA_SALES_MIN:
        reasons.append(f"快照净增 +{delta_sales}单 (≥50)")
    if video_count <= BLACKHORSE_LOW_COMP_VIDEOS_MAX:
        reasons.append(f"蓝海低竞争 {video_count:,}条视频 (≤2500)")
    elif score >= BLACKHORSE_HIGH_SCORE_MIN:
        reasons.append(f"6维高分优品 {score:.1f}分 (≥78)")

    if is_blackhorse and blackhorse_rank_score >= 65.0:
        tier = "🔥 爆发黑马"
    elif is_blackhorse:
        tier = "⚡ 潜质黑马"
    elif accel_ratio >= 0.90:
        tier = "📈 稳健关注"
    else:
        tier = "📊 常规观测"

    return {
        "sales_28d": sales_28d,
        "sales_7d": sales_7d,
        "video_count": video_count,
        "price_vnd": price_vnd,
        "daily_velocity": daily_velocity,
        "avg_28d_daily": avg_28d_daily,
        "accel_ratio": accel_ratio,
        "has_prior_snapshot": has_prior,
        "delta_sales": delta_sales,
        "delta_sales_28d": delta_sales_28d,
        "delta_sales_7d": delta_sales_7d,
        "delta_video_count": delta_video_count,
        "is_blackhorse": is_blackhorse,
        "blackhorse_rank_score": blackhorse_rank_score,
        "velocity_tier": tier,
        "blackhorse_reasons": reasons,
        "score_breakdown": {
            "pts_accel": pts_accel,
            "pts_velocity": pts_velocity,
            "pts_low_comp": pts_low_comp,
            "pts_quality": pts_quality,
        },
    }


def track_rising_velocity(
    *,
    scored_path: Path = PRODUCT_POOL_SCORED_PATH,
    scout_rounds_dir: Path = SCOUT_ROUNDS_DIR,
    fastmoss_path: Path = FASTMOSS_SCOUT_PATH,
    history_path: Path = VELOCITY_HISTORY_PATH,
    state_path: Path = RISING_STATE_PATH,
    asset_index_path: Path = ASSET_PACKS_INDEX_PATH,
    force_new_snapshot: bool = False,
    now_dt: datetime | None = None,
) -> dict[str, Any]:
    """Append/update rolling velocity snapshot and write `config/rising_blackhorse_state.json`."""
    now = now_dt if now_dt is not None else _now_vn()
    today_str = now.strftime("%Y-%m-%d")
    now_iso = now.isoformat(timespec="seconds")

    scored = _load_json(scored_path, {}) or {}
    products = scored.get("products") or []
    scout_map = load_scout_enrichment_map(scout_rounds_dir, fastmoss_path)
    asset_index = _load_json(asset_index_path, {}) or {}
    packed_pids = set((asset_index.get("packs") or {}).keys())

    # Build current snapshot items dict: {pid: {sales_28d, sales_7d, video_count, price_vnd}}
    current_items: dict[str, dict[str, int]] = {}
    prod_meta: dict[str, dict[str, Any]] = {}
    for p in products:
        pid = str(p.get("pid") or "").strip()
        if not pid:
            continue
        dims = p.get("dimensions") or {}
        demand = dims.get("demand") or {}
        comp = dims.get("competition_opportunity") or {}
        econ = p.get("economics") or {}
        sc = scout_map.get(pid) or {}

        s28 = int(demand.get("sales_28d") or p.get("sales_28d") or sc.get("sales_28d") or 0)
        s7 = int(p.get("sales_7d") or sc.get("sales_7d") or 0)
        vc = int(comp.get("video_count") or p.get("video_count") or sc.get("video_count") or 0)
        pvnd = int(econ.get("price_vnd") or p.get("price_vnd") or sc.get("price_vnd") or 0)

        current_items[pid] = {
            "sales_28d": s28,
            "sales_7d": s7,
            "video_count": vc,
            "price_vnd": pvnd,
        }
        prod_meta[pid] = p

    # Load & update rolling snapshot history
    history = _load_json(history_path, {}) or {}
    snapshots = history.get("snapshots") if isinstance(history.get("snapshots"), list) else []

    new_snap = {"date": today_str, "ts": now_iso, "items": current_items}
    if not snapshots:
        snapshots.append(new_snap)
    else:
        last_snap = snapshots[-1]
        same_day = str(last_snap.get("date") or "") == today_str
        same_items = last_snap.get("items") == current_items
        if same_day and same_items and not force_new_snapshot:
            # Refresh timestamp in-place so repeated runs on Day 1 keep baseline accurate
            snapshots[-1]["ts"] = now_iso
        elif same_day and not force_new_snapshot and len(snapshots) == 1:
            # Data updated intraday on Day 1: preserve initial snapshot if numbers changed
            snapshots.append(new_snap)
        else:
            snapshots.append(new_snap)

    if len(snapshots) > MAX_ROLLING_SNAPSHOTS:
        snapshots = snapshots[-MAX_ROLLING_SNAPSHOTS:]

    _atomic_write_json(history_path, {"snapshots": snapshots})

    prior_items = snapshots[-2].get("items") or {} if len(snapshots) >= 2 else None

    ranked_items: list[dict[str, Any]] = []
    for pid, cur_metrics_in in current_items.items():
        p = prod_meta[pid]
        prev_in = prior_items.get(pid) if prior_items is not None else None
        total_score = float(p.get("total_score") or 0.0)
        m = compute_velocity_metrics(cur_metrics_in, prev_in, total_score=total_score)

        ranked_items.append(
            {
                "pid": pid,
                "jackcao_test_pid": p.get("jackcao_test_pid"),
                "name_zh": p.get("name_zh") or "",
                "category_slug": p.get("category_slug") or "",
                "category_zh": p.get("category_zh") or "",
                "lifecycle_status": p.get("lifecycle_status") or "candidate",
                "recommended_track": p.get("recommended_track") or "",
                "pool_rank": p.get("rank"),
                "total_score": total_score,
                "has_asset_pack": pid in packed_pids,
                "shop_url": p.get("shop_url") or f"https://shop.tiktok.com/view/product/{pid}",
                "fastmoss_url": p.get("fastmoss_url") or f"https://www.fastmoss.com/zh/e-commerce/detail/{pid}",
                **m,
            }
        )

    ranked_items.sort(
        key=lambda x: (
            1 if x["is_blackhorse"] else 0,
            x["blackhorse_rank_score"],
            x["accel_ratio"],
            x["daily_velocity"],
            x["total_score"],
        ),
        reverse=True,
    )
    for idx, item in enumerate(ranked_items, start=1):
        item["blackhorse_rank"] = idx

    blackhorses = [it for it in ranked_items if it["is_blackhorse"]]
    state = {
        "updated_at": now_iso,
        "snapshot_count": len(snapshots),
        "baseline_mode": len(snapshots) < 2,
        "total_tracked": len(ranked_items),
        "blackhorse_count": len(blackhorses),
        "blackhorse_pids": [it["pid"] for it in blackhorses],
        "filter_label": "🔥 仅看黑马增速",
        "rules": {
            "accel_ratio_min": BLACKHORSE_ACCEL_MIN,
            "delta_sales_min": BLACKHORSE_DELTA_SALES_MIN,
            "low_comp_video_max": BLACKHORSE_LOW_COMP_VIDEOS_MAX,
            "high_score_min": BLACKHORSE_HIGH_SCORE_MIN,
        },
        "top_blackhorses": blackhorses[:10],
        "items": ranked_items,
    }
    _atomic_write_json(state_path, state)
    return state


# ==============================================================================
# CLI Entrypoint
# ==============================================================================

def main() -> int:
    parser = argparse.ArgumentParser(
        description="WF16: One-Click 4-Piece Asset Pack Studio & Surging Blackhorse Velocity Tracker"
    )
    parser.add_argument(
        "--track-rising",
        action="store_true",
        help="Update rolling scout_velocity_history.json and rebuild rising_blackhorse_state.json",
    )
    parser.add_argument(
        "--force-snapshot",
        action="store_true",
        help="Force appending a new snapshot even on same day with unchanged items",
    )
    parser.add_argument(
        "--generate-pack",
        metavar="PID",
        help="Generate complete 4-Piece Asset Pack for the specified benchmark or jackcao PID",
    )
    parser.add_argument(
        "--char",
        default="auto",
        help="Character card ID (auto | vn_homemaker_lan | vn_office_minh_anh)",
    )
    parser.add_argument(
        "--no-ai",
        action="store_true",
        help="Skip Gemini image API and render pure Pillow fallback compositions",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing generated asset pack images",
    )
    parser.add_argument(
        "--list-chars",
        action="store_true",
        help="List registered permanent Vietnamese host character cards",
    )
    args = parser.parse_args()

    if not any([args.track_rising, args.generate_pack, args.list_chars]):
        parser.print_help()
        return 0

    if args.list_chars:
        reg = load_character_cards()
        for c in reg.get("characters") or []:
            exists = Path(c["image_path"]).exists()
            print(f"- {c['id']}: {c['name']} | card_exists={exists} | best_for={c['best_for']}")

    if args.track_rising:
        state = track_rising_velocity(force_new_snapshot=args.force_snapshot)
        print(
            f"[WF16] Rising Velocity Tracker updated: snapshots={state['snapshot_count']} "
            f"| tracked={state['total_tracked']} | blackhorses={state['blackhorse_count']}"
        )
        print("Top 5 Rising / Blackhorse SKUs:")
        for it in state["items"][:5]:
            print(
                f"  #{it['blackhorse_rank']} [{it['velocity_tier']}] {it['pid']} | "
                f"rank_score={it['blackhorse_rank_score']:.2f} | accel={it['accel_ratio']:.2f}x | "
                f"daily={it['daily_velocity']:.1f}/d | delta={it['delta_sales']:+d} | "
                f"vc={it['video_count']} | 6dim={it['total_score']} | {it['name_zh'][:34]}"
            )

    if args.generate_pack:
        manifest = generate_asset_pack(
            pid=args.generate_pack,
            char_id=args.char,
            use_ai=not args.no_ai,
            force=args.force,
        )
        print(json.dumps(manifest["files"], ensure_ascii=False, indent=2))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
