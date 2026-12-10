#!/usr/bin/env python3
"""WF27B — Dual-Engine Dirty-Pain Contrast Shot Factory (Local RTX 4080 ¥0 + Volcengine Ark Seedance / MiniMax-H3 Paid-Guard).

Purpose:
  Split-screen TOP-panel "dirty/pain contrast" shots (burnt black pot bottom, rusty steel wool scratching
  non-stick coating, moldy slimy yellow sponge dripping murky grease, caked orange stove crust, cloudy
  white limescale shower glass, black window-track grime) depict the OLD ENEMY — requiring ZERO SKU
  reference consistency.

Supported Engines (100% commercial-safe, zero watermarks):
  1. `local_4080` (¥0 unlimited, DEFAULT):
     Gemini text-to-image pure-macro dirty keyframe (NO product ref needed, hands-free physics to avoid
     Wan2.1 hand morphing) -> Gate 1 check -> Local RTX 4080 ComfyUI `Wan2.1-VACE-1.3B` I2V (480x832, 57f)
     -> FFmpeg 720x1280@30fps -> 4-frame QC storyboard -> Gate 2 Visual Auditor (>=82 auto-publish).
  2. `ark_seedance_480p` (Commercial Cloud API, reuses `ARK_API_KEY`):
     Volcengine Ark `/api/v3/contents/generations/tasks` (480p/720p, 4-5s, watermark=False).
     HARD BUDGET LOCK: Refuses to submit unless `--approve-paid --max-cost-cny <N>` is passed AND
     estimated batch cost <= `max_cost_cny`; defaults to read-only cost estimation + key probe.
  3. `minimax_h3_480p` (Commercial Cloud API, reuses `MINIMAX_API_KEY`):
     Official MiniMax-H3 `/v2/video_generation` (768P min official res, 4s pure T2V ≈ ¥2.00/clip,
     aigc_watermark=False). Same HARD BUDGET LOCK + persistent ledger to prevent duplicate billing.

Output Contract:
  Approved clips are published directly into `products/<sku>/shot_bank/01_hook_pain/` with prefix
  `dirty_<engine>_<scene_id>.mp4` (and copied to shared cleaning SKUs if tagged), where WF17's
  split-screen TOP-panel selector automatically rotates them with zero duplication!
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import time
from typing import Any
import urllib.error
import urllib.parse
import urllib.request
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
import silent_win  # noqa: F401
import wf7_ai_hook_generator as wf7

VN_TZ = timezone(timedelta(hours=7))
ARK_TASKS_URL = "https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks"
MINIMAX_CREATE_URL = "https://api.minimaxi.com/v2/video_generation"
MINIMAX_QUERY_URL = "https://api.minimaxi.com/v2/query/video_generation/{task_id}"
LEDGER_PATH = ROOT / "config" / "wf27b_dirty_pain_ledger.json"
REPORT_MD = ROOT / "tri_agent_hub" / "shared_files" / "WF27B_脏痛点镜头工厂战报_latest.md"

DIRTY_NEGATIVE_PROMPT = (
    "text, letters, subtitles, Chinese characters, Vietnamese text, watermark, brand logo, UI overlay, "
    "human hands, fingers, extra fingers, deformed limbs, floating hands, cartoon, 3d render, CGI plastic, "
    "clean shiny new pot, spotless kitchen, split screen, collage, static frozen frame, blurry, flickering"
)

# 12 High-Shock Visceral Vietnamese Kitchen & Bathroom Dirty-Pain Macro Scenes
# Carefully engineered for ZERO human-hand distortion (pure macro physics + slow handheld camera push/pan!)
DIRTY_PAIN_SCENES: list[dict[str, Any]] = [
    # --- Dishcloth (dishcloth_zero_vn) Kitchen Grease / Burnt / Rusty / Moldy Pain (8 scenes) ---
    {
        "id": "dp01_burnt_wok_crust",
        "skus": ["dishcloth_zero_vn"],
        "tags": ["pan", "burnt", "grease"],
        "title_zh": "烧焦黑壳铁锅底厚炭垢微距",
        "keyframe_prompt": (
            "Raw authentic 9:16 vertical smartphone macro photo in a real everyday Vietnamese home kitchen sink, "
            "harsh realistic overhead kitchen fluorescent light. Extreme close-up of the upturned bottom of a heavily "
            "burnt aluminum and dark iron frying pan caked with thick jet-black carbonized char, brown baked-on sticky "
            "grease rings, and flaky burnt cooking residue resting on a wet stainless steel sink counter. "
            "Gritty documentary realism, unretouched smartphone lens grain, zero glamor, NO hands, NO people, "
            "STRICTLY NO text, NO words, NO logos, NO watermarks, NO split screen."
        ),
        "motion_prompt": (
            "Raw handheld smartphone macro video in a real Vietnamese kitchen sink, 9:16 vertical. "
            "Slow dramatic close-up camera push-in and slight tilt across the heavily burnt black carbonized bottom "
            "of a frying pan covered in thick flaky char and sticky dark brown grease buildup, realistic harsh kitchen "
            "light glinting off oily grime patches. Pure object macro shot, NO hands, documentary UGC realism, no text."
        ),
    },
    {
        "id": "dp02_rusty_steel_wool_scratch",
        "skus": ["dishcloth_zero_vn"],
        "tags": ["rust", "nonstick", "scratch", "steel"],
        "title_zh": "生锈铁丝球压在刮花不粘锅涂层上",
        "keyframe_prompt": (
            "Raw authentic 9:16 vertical smartphone macro photo in a real Vietnamese home kitchen. "
            "Extreme close-up looking down at a black non-stick frying pan ruined with ugly jagged silver scratch marks "
            "exposing bare metal, with a tangled rusty brown oxidized metal steel-wool scourer tangled with reddish rust "
            "flakes and trapped yellow food crumbs sitting directly on top of the scratched black coating. "
            "Harsh real kitchen lighting, raw unpolished UGC realism, NO hands, NO people, "
            "STRICTLY NO text, NO words, NO logos, NO watermarks."
        ),
        "motion_prompt": (
            "Raw handheld smartphone macro video in a real kitchen, 9:16 vertical. "
            "Slow dramatic close-up camera pan along a ruined black non-stick frying pan surface covered in ugly silver "
            "gouge scratches and peeling dark coating, panning onto a tangled rusty brown steel-wool scourer full of rust "
            "flakes and greasy yellow crumbs resting on the scratched pan. Harsh realistic daylight, NO hands, no text."
        ),
    },
    {
        "id": "dp03_moldy_sponge_murky_water",
        "skus": ["dishcloth_zero_vn"],
        "tags": ["sponge", "mold", "bacteria", "dirty_water"],
        "title_zh": "发霉发黑旧黄海绵渗出浑浊黑油水",
        "keyframe_prompt": (
            "Raw authentic 9:16 vertical smartphone macro photo on the wet edge of a real Vietnamese stainless steel kitchen sink. "
            "Extreme close-up of an old disgusting worn-out yellow kitchen foam sponge stained with dark black-green mold spots, "
            "slimy brown cooking grease, torn rough fibers, sitting in a puddle of cloudy brownish-gray murky oily sink water "
            "with tiny grease droplets oozing out around its base. Gritty real-life documentary smartphone photo, "
            "NO hands, NO people, STRICTLY NO text, NO logos, NO watermarks."
        ),
        "motion_prompt": (
            "Raw handheld smartphone macro video on a wet stainless steel kitchen sink, 9:16 vertical. "
            "Slow unsettling close-up push-in onto an old disgusting worn-out yellow kitchen sponge covered in dark black mold "
            "stains and slimy brown oil, as murky dirty brownish water slowly oozes and drips from its soggy pores into a greasy "
            "puddle on the sink rim. Documentary UGC realism, NO hands, no text."
        ),
    },
    {
        "id": "dp04_greasy_gas_stove_crust",
        "skus": ["dishcloth_zero_vn", "crevice_brush_vn"],
        "tags": ["stove", "grease", "oil", "kitchen"],
        "title_zh": "越南燃气灶厚重橙黑陈年油垢",
        "keyframe_prompt": (
            "Raw authentic 9:16 vertical smartphone macro photo in an everyday Southeast Asian kitchen. "
            "Extreme close-up of a dirty stainless steel gas stove burner grate encrusted with thick sticky orange-brown "
            "congealed cooking oil, black burnt soup boil-over splashes, and charred grease crumbs coating the metal ring "
            "and surrounding stove plate. Harsh realistic kitchen lighting, unedited smartphone camera grit, NO hands, NO people, "
            "STRICTLY NO text, NO logos, NO watermarks."
        ),
        "motion_prompt": (
            "Raw handheld smartphone macro video in a real Southeast Asian kitchen, 9:16 vertical. "
            "Slow smooth close-up camera glide across a heavily soiled stainless steel gas stove burner caked with thick "
            "glistening sticky orange-brown congealed cooking oil, burnt black splatters, and crusty grease buildup around the "
            "metal grate. Realistic harsh kitchen overhead lighting, NO hands, no text."
        ),
    },
    {
        "id": "dp05_chili_oil_greasy_pan",
        "skus": ["dishcloth_zero_vn"],
        "tags": ["chili_oil", "nonstick", "grease", "pan"],
        "title_zh": "厚重红辣椒油挂壁粘腻炒锅特写",
        "keyframe_prompt": (
            "Raw authentic 9:16 vertical smartphone close-up photo in a real Vietnamese home kitchen. "
            "High-angle 45-degree close-up of a dark black non-stick wok coated inside with thick glossy bright-orange red chili "
            "cooking oil, sticky dark caramelized soy sauce streaks, and clinging garlic-fry grease puddles pooling down the curved "
            "pan wall under natural kitchen light. Realistic unretouched UGC smartphone texture, NO hands, NO people, "
            "STRICTLY NO text, NO words, NO logos, NO watermarks."
        ),
        "motion_prompt": (
            "Raw handheld smartphone close-up video in a real Vietnamese kitchen, 9:16 vertical. "
            "Thick glossy red-orange chili cooking oil and sticky dark brown sauce grease slowly slides and pools downward along "
            "the curved black interior wall of a greasy frying pan as the handheld camera slowly tilts and pushes closer. "
            "Natural realistic kitchen light reflections on oil sheen, NO hands, no text."
        ),
    },
    {
        "id": "dp06_range_hood_oil_drip",
        "skus": ["dishcloth_zero_vn"],
        "tags": ["hood", "grease", "oil", "drip"],
        "title_zh": "抽油烟机滤网滴落浓稠黄黑废油",
        "keyframe_prompt": (
            "Raw authentic 9:16 vertical smartphone macro photo looking slightly upward at an old kitchen range hood stainless "
            "steel mesh filter coated heavily in sticky thick amber-brown congealed cooking grease, with heavy glossy yellow-brown "
            "oil drops forming and hanging from the dirty metal grid slots. Harsh real domestic kitchen lighting, gritty authentic "
            "smartphone look, NO hands, NO people, STRICTLY NO text, NO logos, NO watermarks."
        ),
        "motion_prompt": (
            "Raw handheld smartphone macro video looking up at a dirty kitchen range hood filter, 9:16 vertical. "
            "Thick viscous amber-brown kitchen grease slowly gathers and stretches into a heavy glossy oil droplet hanging and "
            "dripping off the clogged metal mesh grid while the camera gently pushes in. Gritty realistic lighting, NO hands, no text."
        ),
    },
    {
        "id": "dp07_greasy_glass_lid_rim",
        "skus": ["dishcloth_zero_vn", "crevice_brush_vn"],
        "tags": ["lid", "grease", "crevice", "kitchen"],
        "title_zh": "锅盖玻璃边缘积满黑腻陈年油边",
        "keyframe_prompt": (
            "Raw authentic 9:16 vertical smartphone macro photo on a real kitchen counter. "
            "Extreme close-up of a fogged greasy glass pot lid with a stainless steel rim crevice packed thick with dark brown "
            "sticky gummy old cooking oil buildup and dried yellow oil splatters smeared across the glass surface. "
            "Harsh realistic daylight, unretouched UGC look, NO hands, NO people, STRICTLY NO text, NO logos, NO watermarks."
        ),
        "motion_prompt": (
            "Raw handheld smartphone macro video on a kitchen counter, 9:16 vertical. "
            "Slow close-up camera track right along the stainless steel rim of a dirty smeared glass pot lid, revealing thick "
            "dark brown gummy cooking grease packed deep inside the metal seam and cloudy oil splatters across the glass. "
            "Realistic kitchen lighting, NO hands, no text."
        ),
    },
    {
        "id": "dp08_sink_strainer_slime",
        "skus": ["dishcloth_zero_vn"],
        "tags": ["sink", "bacteria", "grease", "dirty_water"],
        "title_zh": "水槽滤网油腻黑垢发黏特写",
        "keyframe_prompt": (
            "Raw authentic 9:16 vertical smartphone macro photo looking straight down into an everyday Vietnamese stainless steel "
            "kitchen sink drain strainer rimmed with thick slimy gray-brown grease film, darkened oil rings, and murky cloudy "
            "dishwater clinging to the wet steel basin. Documentary real-life kitchen lighting, NO hands, NO people, "
            "STRICTLY NO text, NO logos, NO watermarks."
        ),
        "motion_prompt": (
            "Raw handheld smartphone macro video looking down into a dirty stainless steel kitchen sink drain, 9:16 vertical. "
            "Murky oily gray dishwater slowly swirls and clings around a grease-rimmed sink strainer coated with dull slimy film "
            "as the camera slowly descends closer. Harsh realistic domestic kitchen lighting, NO hands, no text."
        ),
    },
    {
        "id": "dp13_vn_red_net_scrubber_gross",
        "skus": ["dishcloth_zero_vn"],
        "tags": ["red_net", "mieng_luoi_do", "bacteria", "sponge", "vietnam_killer"],
        "title_zh": "越南红塑料网兜洗碗球(miếng lưới đỏ)粘满菜渣黑油特写",
        "keyframe_prompt": (
            "Raw authentic 9:16 vertical smartphone macro photo on the wet stainless steel rim of a real Vietnamese home kitchen sink. "
            "Extreme close-up of a traditional Vietnamese bright-red/pinkish-red loose plastic mesh net dish scrubber ball (miếng rửa chén lưới đỏ) "
            "heavily tangled and clogged inside its knotted red plastic netting with disgusting soggy cooked white rice grains, orange chili grease, "
            "dark brown food scraps, and murky oily water dripping onto the wet steel sink. Gritty real-life Vietnamese kitchen fluorescent daylight, "
            "unretouched documentary smartphone grain, NO hands, NO people, STRICTLY NO text, NO words, NO logos, NO watermarks."
        ),
        "motion_prompt": (
            "Raw handheld smartphone macro video in a real Vietnamese kitchen sink, 9:16 vertical. "
            "Slow unsettling close-up push-in and slight tilt onto a wet tangled Vietnamese red plastic net dish scrubber ball clogged deeply "
            "with trapped white rice grains, greasy orange food scraps, and murky brown oil slowly oozing and dripping from the knotted red plastic "
            "mesh onto the stainless steel sink. Documentary UGC realism, NO hands, no text, no watermark."
        ),
    },
    # --- Bathroom Magic Eraser (bathroom_magic_eraser_vn) Limescale / Soap Scum / Rust (2 scenes) ---
    {
        "id": "dp09_shower_glass_limescale",
        "skus": ["bathroom_magic_eraser_vn"],
        "tags": ["limescale", "glass", "bathroom"],
        "title_zh": "浴室玻璃门厚白水垢雾蒙蒙特写",
        "keyframe_prompt": (
            "Raw authentic 9:16 vertical smartphone macro photo in a real everyday Vietnamese home bathroom. "
            "Extreme close-up angled view of a clear glass shower partition covered densely in crusty chalky white hard-water "
            "limescale spots, dull cloudy dried soap scum streaks, and foggy mineral rings catching harsh bathroom ceiling light. "
            "Unretouched realistic smartphone camera grain, NO hands, NO people, STRICTLY NO text, NO logos, NO watermarks."
        ),
        "motion_prompt": (
            "Raw handheld smartphone macro video in a real bathroom, 9:16 vertical. "
            "Slow oblique camera glide across a shower glass door heavily encrusted with chalky white hard-water limescale spots "
            "and cloudy dried soap-scum streaks as a thin trickle of water runs down over the crusty foggy mineral stains. "
            "Realistic bathroom lighting, NO hands, no text."
        ),
    },
    {
        "id": "dp10_faucet_calcium_crust",
        "skus": ["bathroom_magic_eraser_vn", "crevice_brush_vn"],
        "tags": ["faucet", "limescale", "rust", "bathroom"],
        "title_zh": "水龙头底座发黄硬钙垢水渍特写",
        "keyframe_prompt": (
            "Raw authentic 9:16 vertical smartphone macro photo in an everyday home bathroom sink. "
            "Extreme close-up of a dull chrome bathroom faucet base and white ceramic basin rim encrusted with thick chalky "
            "yellowish-white calcium limescale deposits, cloudy water stains, and greenish-brown mineral rust buildup around the "
            "faucet collar seam. Gritty documentary smartphone photo, NO hands, NO people, STRICTLY NO text, NO logos, NO watermarks."
        ),
        "motion_prompt": (
            "Raw handheld smartphone macro video in a real bathroom sink, 9:16 vertical. "
            "Slow close-up camera orbit around the corroded base of a dull water-spotted chrome faucet surrounded by thick "
            "yellowish-white chalky calcium crust and dark mineral buildup along the ceramic seam, with a single slow water drop "
            "glistening on the faucet spout. Realistic bathroom light, NO hands, no text."
        ),
    },
    # --- Crevice Brush (crevice_brush_vn) Window Track / Tile Grout Mold (2 scenes) ---
    {
        "id": "dp11_window_track_black_grime",
        "skus": ["crevice_brush_vn"],
        "tags": ["window", "track", "dust", "crevice"],
        "title_zh": "推拉窗轨道塞满黑灰泥垢特写",
        "keyframe_prompt": (
            "Raw authentic 9:16 vertical smartphone macro photo in an everyday Vietnamese apartment. "
            "Extreme close-up looking down along a narrow aluminum sliding window track groove packed densely with thick dark "
            "gray-black compacted dust sludge, gritty dried dirt clumps, dead dust fluff, and rusty corner grime deep inside the "
            "narrow metal channel. Harsh natural side window light, raw UGC documentary realism, NO hands, NO people, "
            "STRICTLY NO text, NO logos, NO watermarks."
        ),
        "motion_prompt": (
            "Raw handheld smartphone macro video in a real apartment, 9:16 vertical. "
            "Slow dramatic close-up camera tracking shot gliding right down the length of a filthy narrow aluminum sliding window "
            "track groove packed thick with black dust sludge, gritty dirt clumps, and dark grime trapped in the tight corner seam. "
            "Natural harsh side daylight revealing every dust particle, NO hands, no text."
        ),
    },
    {
        "id": "dp12_bathroom_grout_black_mold",
        "skus": ["crevice_brush_vn", "bathroom_magic_eraser_vn"],
        "tags": ["grout", "mold", "tile", "bathroom"],
        "title_zh": "浴室瓷砖缝发黑霉斑近景推镜",
        "keyframe_prompt": (
            "Raw authentic 9:16 vertical smartphone macro photo in a damp real Vietnamese home bathroom corner. "
            "Extreme close-up of off-white bathroom wall and floor ceramic tile joints and silicone corner seam heavily stained "
            "with ugly pitch-black mildew mold patches, pinkish-brown soap grime, and wet condensation droplets on dull tiles. "
            "Harsh real bathroom ceiling lighting, unpolished smartphone realism, NO hands, NO people, "
            "STRICTLY NO text, NO logos, NO watermarks."
        ),
        "motion_prompt": (
            "Raw handheld smartphone macro video in a damp bathroom corner, 9:16 vertical. "
            "Slow close-up camera pan along off-white bathroom tile grout lines and a silicone corner seam heavily blackened with "
            "dark mildew mold spots and damp yellowish soap residue, realistic moisture glistening under bathroom ceiling light. "
            "NO hands, documentary realism, no text."
        ),
    },
]

# Verified conservative cost rates (CNY/sec) for paid cloud budget guard
CLOUD_RATES_CNY_PER_SEC: dict[str, dict[str, float]] = {
    "ark_seedance_480p": {"480p": 0.44, "720p": 0.99},
    "minimax_h3_480p": {"768P": 0.50, "2K": 0.80},
}


def _env(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if val:
        return val
    if os.name == "nt":
        try:
            import winreg
            for hive, sub in (
                (winreg.HKEY_CURRENT_USER, r"Environment"),
                (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
            ):
                try:
                    with winreg.OpenKey(hive, sub) as k:
                        v, _ = winreg.QueryValueEx(k, name)
                        if str(v).strip():
                            return str(v).strip()
                except OSError:
                    continue
        except Exception:
            pass
    return ""


def _load_ledger() -> dict:
    if LEDGER_PATH.exists():
        try:
            return json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"runs": [], "published": {}}


def _save_ledger(data: dict) -> None:
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = LEDGER_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(LEDGER_PATH)


def generate_dirty_keyframe_gemini(prompt: str, out_path: Path, model: str = "gemini-3.1-flash-image") -> Path:
    """Text-to-Image 9:16 dirty-pain macro keyframe via Gemini (NO product ref image needed!)."""
    cfg = wf7.load_gemini_cfg()
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["IMAGE", "TEXT"],
            "imageConfig": {"aspectRatio": "9:16"},
        },
    }
    base = cfg.get("base_url", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
    models_try = list(dict.fromkeys([model, "gemini-2.5-flash-image", "gemini-3.1-flash-lite-image", "gemini-3-pro-image"]))
    data = None
    last_err = None
    for mdl in models_try:
        url = f"{base}/models/{mdl}:generateContent?key={cfg['api_key']}"
        for attempt in range(3):
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=120) as resp:
                    cand_data = json.loads(resp.read().decode("utf-8"))
                has_img = any(
                    (pt.get("inlineData") or pt.get("inline_data") or {}).get("data")
                    for c in (cand_data.get("candidates") or [])
                    for pt in ((c.get("content") or {}).get("parts") or [])
                )
                if has_img:
                    data = cand_data
                    break
                last_err = RuntimeError(f"{mdl} returned no image")
                break
            except urllib.error.HTTPError as e:
                err_body = e.read().decode("utf-8", errors="ignore")
                if "imageConfig" in err_body or e.code == 400:
                    payload["generationConfig"].pop("imageConfig", None)
                    continue
                if e.code in (404, 429, 500, 502, 503, 504):
                    if e.code != 404 and attempt < 1:
                        time.sleep(5)
                        last_err = e
                        continue
                    last_err = e
                    break
                raise RuntimeError(f"Gemini image HTTP {e.code}: {err_body[:300]}") from e
        if data is not None:
            break
    if data is None:
        raise RuntimeError(f"Gemini dirty keyframe failed across {models_try}: {last_err}")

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
        raise RuntimeError("Gemini response contained no image bytes")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    raw_tmp = out_path.with_suffix(".raw.png")
    raw_tmp.write_bytes(img_bytes)
    with Image.open(raw_tmp) as im:
        im_vert = ImageOps.fit(im.convert("RGB"), (720, 1280), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        im_vert.save(out_path, format="PNG")
    raw_tmp.unlink(missing_ok=True)
    return out_path


def audit_dirty_pain_video(scene: dict, qc_jpg: Path, min_score: int = 80) -> tuple[bool, int, str, str]:
    """Gate 2 Visual Auditor tailored specifically for visceral dirty-pain TOP-panel contrast shots."""
    motion = wf7._measure_storyboard_motion(qc_jpg)
    if motion < 1.5:
        return False, 45, "D", f"画面静止无明显镜头动态 (motion={motion:.2f} < 1.5)"

    prompt = (
        f"You are a ruthless TikTok e-commerce video director inspecting a 4-frame storyboard (0.1s -> 1.1s -> 2.2s -> 3.2s) "
        f"of a dirty/pain contrast shot ('{scene['id']}' / {scene['title_zh']}) meant for the TOP half of a split-screen hook. "
        "STRICTLY REJECT (pass=false, score < 75) ONLY if ANY of these real defects occur: "
        "(1) deformed/extra/floating human hands or weird body parts popping in, "
        "(2) severe physics collapse/melting/morphing into unrelated objects, "
        "(3) looks overly clean/spotless instead of visibly dirty/burnt/greasy/rusty/moldy/limescaled, "
        "(4) baked-in text, letters, logos, split-screen borders, or watermarks, "
        "(5) blurry unreadable sludge or frozen static frames. "
        "APPROVE (pass=true, score >= 82) if it looks like a gritty, visceral, realistic real-camera close-up of household grime/rust/burn/mold/limescale with smooth coherent motion. "
        'Return strict JSON: {"pass": true/false, "score": 0-100, "grade": "S/A/B+/C/D", "reason": "简短中文评价"}.'
    )
    res = wf7._call_gemini_vision_json(qc_jpg, prompt)
    if isinstance(res, dict):
        score = int(res.get("score") or 0)
        passed = bool(res.get("pass")) and score >= min_score
        grade = str(res.get("grade") or ("A" if passed else "D"))
        reason = str(res.get("reason") or ("脏污痛点终审通过" if passed else "脏污痛点终审未通过"))
        return passed, score, grade, f"{reason} (motion={motion:.1f})"
    # Fail-closed when VLM is offline (e.g. HTTP 429): NEVER auto-publish unchecked clips to shot_bank!
    return False, 0, "PENDING_QA", f"VLM 质检暂不可用 (motion={motion:.1f})，已暂停自动入库待人工复核"


def _run_local_4080_scene(
    scene: dict,
    work_dir: Path,
    steps: int = 24,
    num_frames: int = 57,
    reuse_frames: bool = True,
) -> tuple[Path, Path]:
    """Generate one dirty-pain clip at ¥0 using Gemini pure-macro keyframe -> Local RTX 4080 Wan2.1-VACE-1.3B."""
    sid = scene["id"]
    frame_png = work_dir / "frames" / f"{sid}.png"
    if not (reuse_frames and frame_png.exists()):
        print(f"    [4080-Step1] 生成纯微距脏痛点首帧: {sid} ...", flush=True)
        generate_dirty_keyframe_gemini(scene["keyframe_prompt"], frame_png)
    ok1, reason1 = wf7.audit_first_frame_plate(frame_png)
    if not ok1:
        # Regenerate once with stricter single-frame constraint
        print(f"    [Gate1拦截] {reason1} -> 自动重绘首帧一次...", flush=True)
        generate_dirty_keyframe_gemini(
            scene["keyframe_prompt"] + " Full-bleed single continuous raw photograph, NO borders, NO split frames.",
            frame_png,
        )
        ok1, reason1 = wf7.audit_first_frame_plate(frame_png)
        if not ok1:
            raise RuntimeError(f"Gate1首帧驳回: {reason1}")

    uploaded = wf7.upload_image_to_comfy(frame_png)
    wf = wf7.build_wan_vace_i2v_workflow(
        uploaded_image_name=uploaded,
        motion_prompt=scene["motion_prompt"],
        filename_prefix=f"wf27b_dirty_{sid}",
        width=480,
        height=832,
        num_frames=num_frames,
        steps=steps,
        cfg=5.5,
    )
    # Use dirty-specific negative prompt forbidding hands & spotless surfaces
    wf["6"]["inputs"]["negative_prompt"] = DIRTY_NEGATIVE_PROMPT

    print(f"    [4080-Step2] 提交本地 RTX 4080 Wan2.1-VACE 渲染 ({num_frames}f / {steps} steps, ¥0)...", flush=True)
    raw_mp4 = wf7.submit_and_wait_comfy(wf, timeout_sec=480)
    out_mp4 = work_dir / "samples" / f"dirty_4080_{sid}.mp4"
    wf7.upscale_standard_720p(raw_mp4, out_mp4)
    return out_mp4, frame_png


def _probe_ark_key() -> tuple[bool, str]:
    api_key = _env("ARK_API_KEY")
    if not api_key:
        return False, "未配置 ARK_API_KEY"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(
        f"{ARK_TASKS_URL}?page_size=1",
        headers={"Authorization": f"Bearer {api_key}"},
        method="GET",
    )
    try:
        with opener.open(req, timeout=20) as resp:
            _ = resp.read()
        return True, "ARK_API_KEY 只读鉴权有效 (0 创建/0 扣费)"
    except urllib.error.HTTPError as e:
        return False, f"ARK 鉴权异常 HTTP {e.code}: {e.read().decode('utf-8', errors='replace')[:200]}"
    except Exception as exc:
        return False, f"ARK 网络异常: {exc}"


def _run_ark_seedance_scene(
    scene: dict,
    work_dir: Path,
    model_id: str = "doubao-seedance-2-5-260628",
    resolution: str = "480p",
    duration: int = 4,
) -> Path:
    """Paid Volcengine Ark Seedance pure T2V dirty-pain generator (only called after budget guard passes!)."""
    api_key = _env("ARK_API_KEY")
    if not api_key:
        raise RuntimeError("未配置 ARK_API_KEY")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    prompt_text = f"{scene['keyframe_prompt']} Motion: {scene['motion_prompt']}"
    payload = {
        "model": model_id,
        "content": [{"type": "text", "text": prompt_text}],
        "generate_audio": False,
        "ratio": "9:16",
        "resolution": resolution,
        "duration": int(duration),
        "watermark": False,
    }
    req = urllib.request.Request(
        ARK_TASKS_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    with opener.open(req, timeout=90) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    task_id = str(res.get("id") or res.get("task_id") or "").strip()
    if not task_id:
        raise RuntimeError(f"Ark 创建未返回 task_id: {res}")
    print(f"    [ARK] task_id={task_id} 已提交，轮询结果...", flush=True)

    deadline = time.time() + 900
    video_url = ""
    while time.time() < deadline:
        time.sleep(8)
        qreq = urllib.request.Request(
            f"{ARK_TASKS_URL}/{task_id}",
            headers={"Authorization": f"Bearer {api_key}"},
            method="GET",
        )
        with opener.open(qreq, timeout=45) as qresp:
            qres = json.loads(qresp.read().decode("utf-8"))
        st = str(qres.get("status") or "").lower()
        if st in ("succeeded", "completed"):
            content = qres.get("content")
            if isinstance(content, dict):
                video_url = str(content.get("video_url") or "")
            elif isinstance(content, list):
                for item in content:
                    if isinstance(item, dict) and item.get("video_url"):
                        v = item["video_url"]
                        video_url = str(v.get("url") if isinstance(v, dict) else v)
                        break
            break
        if st in ("failed", "cancelled", "expired"):
            raise RuntimeError(f"Ark 任务失败 ({st}): {qres.get('error')}")
    if not video_url:
        raise RuntimeError(f"Ark 任务 {task_id} 超时或缺少 video_url")

    raw_mp4 = work_dir / "samples" / f"raw_ark_{scene['id']}.mp4"
    raw_mp4.parent.mkdir(parents=True, exist_ok=True)
    with opener.open(video_url, timeout=180) as r, open(raw_mp4, "wb") as fh:
        shutil.copyfileobj(r, fh)
    out_mp4 = work_dir / "samples" / f"dirty_ark_{scene['id']}.mp4"
    wf7.upscale_standard_720p(raw_mp4, out_mp4)
    raw_mp4.unlink(missing_ok=True)
    return out_mp4


def _run_minimax_h3_scene(
    scene: dict,
    work_dir: Path,
    resolution: str = "768P",
    duration: int = 4,
) -> Path:
    """Paid Official MiniMax-H3 pure T2V dirty-pain generator (only called after budget guard passes!)."""
    api_key = _env("MINIMAX_API_KEY")
    if not api_key:
        raise RuntimeError("未配置 MINIMAX_API_KEY")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    prompt_text = f"{scene['keyframe_prompt']} Motion: {scene['motion_prompt']}"
    payload = {
        "model": "MiniMax-H3",
        "content": [{"type": "text", "text": prompt_text}],
        "resolution": resolution,
        "duration": int(duration),
        "ratio": "9:16",
        "aigc_watermark": False,
    }
    req = urllib.request.Request(
        MINIMAX_CREATE_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    with opener.open(req, timeout=90) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    task_id = str(res.get("task_id") or "").strip()
    if not task_id:
        raise RuntimeError(f"MiniMax 创建未返回 task_id: {res}")
    print(f"    [MiniMax-H3] task_id={task_id} 已提交，轮询结果...", flush=True)

    deadline = time.time() + 1200
    video_url = ""
    while time.time() < deadline:
        time.sleep(10)
        qreq = urllib.request.Request(
            MINIMAX_QUERY_URL.format(task_id=task_id),
            headers={"Authorization": f"Bearer {api_key}"},
            method="GET",
        )
        with opener.open(qreq, timeout=45) as qresp:
            qres = json.loads(qresp.read().decode("utf-8"))
        task = qres.get("task") or qres
        st = str(task.get("status") or "").lower()
        if st == "succeeded":
            video_url = str(((task.get("content") or {}).get("url")) or "")
            break
        if st in ("failed", "cancelled"):
            raise RuntimeError(f"MiniMax 任务失败 ({st}): {task.get('error')}")
    if not video_url:
        raise RuntimeError(f"MiniMax 任务 {task_id} 超时或缺少 url")

    raw_mp4 = work_dir / "samples" / f"raw_h3_{scene['id']}.mp4"
    raw_mp4.parent.mkdir(parents=True, exist_ok=True)
    with opener.open(video_url, timeout=180) as r, open(raw_mp4, "wb") as fh:
        shutil.copyfileobj(r, fh)
    out_mp4 = work_dir / "samples" / f"dirty_h3_{scene['id']}.mp4"
    wf7.upscale_standard_720p(raw_mp4, out_mp4)
    raw_mp4.unlink(missing_ok=True)
    return out_mp4


def select_scenes(skus: list[str], scene_ids: list[str], limit: int, engine_tag: str, skip_existing: bool) -> list[dict]:
    selected = []
    sku_set = set(skus) if skus else set()
    id_set = set(scene_ids) if scene_ids else set()
    for sc in DIRTY_PAIN_SCENES:
        if id_set and sc["id"] not in id_set:
            continue
        if sku_set and not (sku_set & set(sc["skus"])):
            continue
        if skip_existing:
            primary_sku = sc["skus"][0]
            target = ROOT / "products" / primary_sku / "shot_bank" / "01_hook_pain" / f"dirty_{engine_tag}_{sc['id']}.mp4"
            if target.exists():
                continue
        selected.append(sc)
        if limit > 0 and len(selected) >= limit:
            break
    return selected


def estimate_batch_cost(engine: str, n_clips: int, duration: int, resolution: str) -> dict:
    if engine == "local_4080":
        return {"engine": engine, "clips": n_clips, "rate_cny_s": 0.0, "per_clip_cny": 0.0, "total_cny": 0.0}
    rate_map = CLOUD_RATES_CNY_PER_SEC.get(engine, {})
    rate = float(rate_map.get(resolution) or list(rate_map.values())[0])
    per_clip = round(rate * duration, 2)
    return {
        "engine": engine,
        "clips": n_clips,
        "duration_s": duration,
        "resolution": resolution,
        "rate_cny_s": rate,
        "per_clip_cny": per_clip,
        "total_cny": round(per_clip * n_clips, 2),
    }


def main():
    ap = argparse.ArgumentParser(description="WF27B Dual-Engine Dirty-Pain Contrast Shot Factory (Local 4080 ¥0 + Paid-Guarded Ark/MiniMax)")
    ap.add_argument("--engine", choices=["local_4080", "ark_seedance_480p", "minimax_h3_480p"], default="local_4080")
    ap.add_argument("--skus", default="dishcloth_zero_vn,bathroom_magic_eraser_vn,crevice_brush_vn",
                    help="Comma-separated SKU dirs to populate")
    ap.add_argument("--scenes", default="", help="Optional comma-separated specific scene IDs (e.g. dp01_burnt_wok_crust,dp02_rusty_steel_wool_scratch)")
    ap.add_argument("--limit", type=int, default=6, help="Max clips to generate in this batch")
    ap.add_argument("--steps", type=int, default=24, help="Local 4080 Wan2.1 diffusion steps")
    ap.add_argument("--num-frames", type=int, default=57, help="Local 4080 Wan2.1 frames (57 = 3.56s @16fps)")
    ap.add_argument("--duration", type=int, default=4, help="Cloud API clip duration in seconds (4-5s recommended)")
    ap.add_argument("--resolution", default="", help="Cloud API resolution override (480p/720p for Ark, 768P for MiniMax)")
    ap.add_argument("--ark-model", default="doubao-seedance-2-5-260628", help="Volcengine Ark model ID")
    ap.add_argument("--min-score", type=int, default=80, help="Gate 2 minimum visual QA score to publish")
    ap.add_argument("--dry-run", action="store_true", help="Estimate cost, check credentials & list planned scenes without executing")
    ap.add_argument("--approve-paid", action="store_true", help="Required explicit unlock flag for paid cloud engines")
    ap.add_argument("--max-cost-cny", type=float, default=0.0, help="Hard RMB budget ceiling for paid cloud engines")
    ap.add_argument("--force", action="store_true", help="Regenerate even if clip already exists in shot_bank")
    ap.add_argument("--no-reuse-frames", action="store_true", help="Force fresh Gemini keyframe generation")
    args = ap.parse_args()

    engine_tag = {"local_4080": "4080", "ark_seedance_480p": "ark", "minimax_h3_480p": "h3"}[args.engine]
    resolution = args.resolution or ("480p" if args.engine == "ark_seedance_480p" else "768P" if args.engine == "minimax_h3_480p" else "480x832")
    skus = [s.strip() for s in args.skus.split(",") if s.strip()]
    scene_ids = [s.strip() for s in args.scenes.split(",") if s.strip()]
    scenes = select_scenes(skus, scene_ids, args.limit, engine_tag, skip_existing=not args.force)

    est = estimate_batch_cost(args.engine, len(scenes), args.duration, resolution)
    ts_vn = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S (UTC+7)")
    print(f"=== 🧪 WF27B 脏痛点对比镜头批量工厂 ({ts_vn}) ===", flush=True)
    print(f"  引擎: {args.engine} | 分辨率: {resolution} | 计划批次: {len(scenes)} 条 | 预估费用: ¥{est['total_cny']:.2f} (单条 ¥{est['per_clip_cny']:.2f})", flush=True)
    for sc in scenes:
        print(f"    - {sc['id']} ({sc['title_zh']}) -> SKUs={sc['skus']}", flush=True)

    if args.engine == "ark_seedance_480p":
        ok_k, msg_k = _probe_ark_key()
        print(f"  [ARK 密钥体检] {'✅' if ok_k else '❌'} {msg_k}", flush=True)
    elif args.engine == "minimax_h3_480p":
        has_k = bool(_env("MINIMAX_API_KEY"))
        print(f"  [MiniMax 密钥体检] {'✅ MINIMAX_API_KEY 已就绪' if has_k else '❌ 缺少 MINIMAX_API_KEY'}", flush=True)

    if args.dry_run:
        print("  [DRY-RUN] 仅做成本预估与场景核对，未提交生成任务。", flush=True)
        return

    if not scenes:
        print("  [完成] 所有匹配场景均已存在于镜头库（如需覆盖请加 --force）。", flush=True)
        return

    # HARD PAID BUDGET GUARD
    if args.engine != "local_4080":
        if not args.approve_paid:
            raise SystemExit(
                f"❌ 付费保护拦截：{args.engine} 预估花费 ¥{est['total_cny']:.2f}。"
                "必须显式传入 `--approve-paid --max-cost-cny <预算上限>` 才允许扣费提交！"
            )
        if args.max_cost_cny <= 0 or est["total_cny"] > args.max_cost_cny:
            raise SystemExit(
                f"❌ 预算超限拦截：预估费用 ¥{est['total_cny']:.2f} > 设定上限 ¥{args.max_cost_cny:.2f}，拒绝提交！"
            )
        print(f"  [付费锁通过 ✅] 预估 ¥{est['total_cny']:.2f} <= 上限 ¥{args.max_cost_cny:.2f}", flush=True)
    else:
        if not wf7.ensure_comfy_online(auto_start=True):
            raise SystemExit("❌ 本地 ComfyUI 4080 (:8188) 离线且自启失败！")

    work_dir = ROOT / "products" / "_dirty_pain_factory"
    work_dir.mkdir(parents=True, exist_ok=True)
    ledger = _load_ledger()
    results = []

    for idx, sc in enumerate(scenes, 1):
        sid = sc["id"]
        print(f"\n  [{idx}/{len(scenes)}] 生产脏镜头: {sid} ({sc['title_zh']})", flush=True)
        t0 = time.time()
        try:
            if args.engine == "local_4080":
                out_mp4, _ = _run_local_4080_scene(
                    sc, work_dir, steps=args.steps, num_frames=args.num_frames, reuse_frames=not args.no_reuse_frames
                )
            elif args.engine == "ark_seedance_480p":
                out_mp4 = _run_ark_seedance_scene(
                    sc, work_dir, model_id=args.ark_model, resolution=resolution, duration=args.duration
                )
            else:
                out_mp4 = _run_minimax_h3_scene(sc, work_dir, resolution=resolution, duration=args.duration)

            qc_jpg = work_dir / "qc" / f"qc_{engine_tag}_{sid}.jpg"
            wf7.make_4frame_storyboard(out_mp4, qc_jpg, f"WF27B {engine_tag} | {sid}")
            passed, score, grade, reason = audit_dirty_pain_video(sc, qc_jpg, min_score=args.min_score)
            dur_s = round(time.time() - t0, 1)
            published_paths: list[str] = []

            if passed:
                for sku in sc["skus"]:
                    sku_bank = ROOT / "products" / sku / "shot_bank" / "01_hook_pain"
                    if sku_bank.parent.exists():
                        sku_bank.mkdir(parents=True, exist_ok=True)
                        dst = sku_bank / f"dirty_{engine_tag}_{sid}.mp4"
                        shutil.copy2(out_mp4, dst)
                        published_paths.append(str(dst))
                status = "published"
                print(f"    ✅ 质检通过 [{grade} {score}分 | {dur_s}s]: {reason} -> 已入库 {len(published_paths)} 个 SKU", flush=True)
            else:
                qdir = work_dir / "_quarantine"
                qdir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(out_mp4, qdir / out_mp4.name)
                status = "quarantined"
                print(f"    ⚠️ 质检拦截隔离 [{grade} {score}分 | {dur_s}s]: {reason}", flush=True)

            rec = {
                "scene_id": sid,
                "title_zh": sc["title_zh"],
                "engine": args.engine,
                "status": status,
                "grade": grade,
                "score": score,
                "reason": reason,
                "sec": dur_s,
                "sample_mp4": str(out_mp4),
                "qc_jpg": str(qc_jpg),
                "published_paths": published_paths,
                "ts_vn": ts_vn,
            }
            results.append(rec)
            if passed:
                ledger.setdefault("published", {})[f"{engine_tag}:{sid}"] = rec
        except Exception as exc:
            dur_s = round(time.time() - t0, 1)
            print(f"    ❌ 失败 ({dur_s}s): {exc}", flush=True)
            results.append({
                "scene_id": sid, "title_zh": sc["title_zh"], "engine": args.engine,
                "status": "error", "grade": "E", "score": 0, "reason": str(exc), "sec": dur_s,
            })

    ledger.setdefault("runs", []).append({
        "ts_vn": ts_vn,
        "engine": args.engine,
        "estimated_cny": est["total_cny"],
        "results": results,
    })
    ledger["runs"] = ledger["runs"][-40:]
    _save_ledger(ledger)

    passed_cnt = sum(1 for r in results if r["status"] == "published")
    lines = [
        f"# WF27B 脏痛点对比镜头工厂战报 ({ts_vn})",
        f"- **执行引擎**: `{args.engine}` | **预估成本**: `¥{est['total_cny']:.2f}` | **通过入库**: `{passed_cnt}/{len(results)}` 条",
        "",
        "| 场景 ID | 中文痛点 | 评分/等级 | 状态 | 质检意见 | 故事板 |",
        "|---|---|---|---|---|---|",
    ]
    for r in results:
        qc_link = Path(r.get("qc_jpg", "")).name if r.get("qc_jpg") else "-"
        lines.append(
            f"| `{r['scene_id']}` | {r['title_zh']} | `{r['grade']} {r['score']}分` | `{r['status']}` | {r['reason']} | `{qc_link}` |"
        )
    REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n=== ✅ WF27B 本批完成：通过入库 {passed_cnt}/{len(results)} 条 | 战报: {REPORT_MD} ===", flush=True)


if __name__ == "__main__":
    main()
