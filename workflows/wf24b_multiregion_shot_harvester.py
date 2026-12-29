#!/usr/bin/env python3
"""
WF24B v2.0 — E-Drive Multi-Region Cross-Platform Mass Shot-Bank Builder
Target: `300-500+` clean classified clips per SKU stored natively on E-drive:
  `E:\\TK_Video_Asset_Center\\02_Product_Shot_Libraries\\<sku_folder>\\`
    ├── 00_raw_videos\\          (Archived clean global & SEA raw source MP4s)
    ├── shot_bank\\              (Transparently NTFS-junctioned to `products/<sku>/shot_bank`)
    │     ├── 01_hook_pain\\     (0-3s 痛点抓停划)
    │     ├── 02_action_demo\\   (实操演示)
    │     ├── 03_proof_result\\  (前后对比/洁净实证)
    │     ├── 04_product_closeup\\ (材质/结构微距特写)
    │     └── 05_ending_packshot\\ (多件组合/整叠收尾)
    └── shot_index.json

3 Parallel Zero-CAPTCHA Multi-Region Video Sources (all Clash proxy 127.0.0.1:7897 aware):
  1. Global YouTube Shorts Multi-Language (`EN / VI / TH / ID / MY` — 100+ candidates/SKU)
  2. Our Own Shop Authorized Affiliate Pool (`config/wf27_live_gmvmax_funnel_latest.json` TikTok IDs)
  3. FastMoss Pro Multi-Country UI Search (CDP 9222, optional `--use-fastmoss`)
Every downloaded raw video is screened & per-frame classified by local RTX 4080 SUPER
`Qwen2.5-VL-7B` (`http://127.0.0.1:11435`, `$0` cost, 2 parallel GPU slots!) and NVENC-sliced
into up to 6 clean `3.6-5.0s` `720x1280 30fps` clips in the exact matching functional folder.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import imageio_ffmpeg
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from PIL import Image, ImageStat

ROOT = Path(__file__).resolve().parent.parent
PRODUCTS_DIR = ROOT / "products"
E_LIB_ROOT = Path(r"E:\TK_Video_Asset_Center\02_Product_Shot_Libraries")
V2_INBOX_ROOT = Path(r"E:\TK_Video_Factory_V2\01_raw_inbox")
PIPELINE_RULES_PATH = ROOT / "video_factory_v2" / "pipeline_rules_v1.json"
VN_TZ = timezone(timedelta(hours=7))
HUB_SHARED = ROOT / "tri_agent_hub" / "shared_files"

DEFAULT_HARVEST_RULES: dict = {
    "max_fail_per_candidate": 2,
    "fail_cooldown_days": 7,
    "switch_source_after_consecutive_fail": 10,
    "stop_on": ["captcha", "login", "rate_limit"],
    "no_watermark_removal": True,
    "enable_youtube": True,
    "enable_bilibili": True,
    "covers_per_sku_per_day": 200,
    "downloads_per_sku_per_day": 50,
    "target_usable_ratio": 0.15,
    "stop_blind_download": {"after_downloads": 150, "usable_ratio_below": 0.05},
}

SKU_COVER_NEG_KEYWORDS: dict[str, tuple[str, ...]] = {
    "volume_magic_comb_vn": (
        "kẹp phồng", "hair clip", "roller brush", "hot brush", "straightener",
        "curling iron", "lược điện", "máy uốn", "máy duỗi", "claw clip",
    ),
    "bathroom_magic_eraser_vn": (
        "dishcloth", "khăn rửa bát", "lưới bạc", "makeup", "foundation", "eyebrow",
        "hair remover", "lược chải",
    ),
    "nano_hair_remover_vn": (
        "waxing", "epilator", "laser machine", "ipl machine", "shaving cream",
    ),
    "pu_lotion_applicator_vn": (
        "beauty blender", "foundation sponge", "makeup puff", "phấn nền", "che khuyết điểm",
    ),
    "crevice_brush_vn": (
        "electric brush", "toilet brush", "makeup brush", "hair brush", "toothbrush", "bàn chải đánh răng",
    ),
    "peeler_stainless_y_vn": (
        "electric peeler", "apple corer machine", "food processor", "blender", "meat grinder",
    ),
}
GENERIC_COVER_NEG_KEYWORDS: tuple[str, ...] = (
    "podcast", "asmr sleep", "compilation 1 hour", "live stream replay", "music video",
)


def load_harvest_rules() -> dict:
    """Load harvest parameters from video_factory_v2/pipeline_rules_v1.json (v1.1)."""
    rules = dict(DEFAULT_HARVEST_RULES)
    try:
        if PIPELINE_RULES_PATH.exists():
            raw = json.loads(PIPELINE_RULES_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and isinstance(raw.get("harvest"), dict):
                rules.update(raw["harvest"])
    except Exception:
        pass
    return rules


def _classify_failure_reason(err_text: str, http_code: int | None = None) -> str:
    low = (err_text or "").lower()
    if http_code in (412, 429) or any(
        k in low for k in (
            "http error 412", "http error 429", "precondition failed",
            "too many requests", "rate limit", "rate-limit", "429", "v_voucher",
        )
    ):
        return "rate_limit"
    if any(k in low for k in ("captcha", "verify you are human", "slider", "security check", "robot", "geetest", "turnstile")):
        return "captcha"
    if any(k in low for k in (
        "login required", "sign in to confirm", "sign in", "cookies", "private video",
        "members-only", "age-restricted", "authentication required", "account required",
    )):
        return "login"
    if http_code == 403 or "http error 403" in low or "403 forbidden" in low:
        return "http_403"
    if http_code == 404 or "http error 404" in low or "404 not found" in low or "video unavailable" in low or "status code 10204" in low:
        return "http_404"
    if http_code == 410 or "http error 410" in low or "410 gone" in low or "url signature expired" in low:
        return "http_410"
    if (http_code is not None and 500 <= http_code < 600) or "http error 5" in low:
        return "http_5xx"
    if "timed out" in low or "timeout" in low:
        return "timeout"
    if "urlopen error" in low or "connection reset" in low or "proxyerror" in low or "ssl" in low:
        return "network_err"
    return "ytdlp_err"


def _check_meta_oe_expired(url: str, now_ts: float | None = None) -> bool:
    """Return True if a Meta fbcdn URL's hex `oe=` expiry timestamp is already in the past."""
    if not url or "fbcdn.net" not in url:
        return False
    m = re.search(r"[?&]oe=([0-9a-fA-F]+)", url)
    if not m:
        return False
    try:
        exp_ts = int(m.group(1), 16)
        cur = time.time() if now_ts is None else float(now_ts)
        return exp_ts < cur
    except Exception:
        return False


def _meta_efg_duration(url: str) -> float | None:
    """Parse duration_s from Meta CDN `efg=` base64 JSON query param without downloading video."""
    m = re.search(r"[?&]efg=([^&]+)", url or "")
    if not m:
        return None
    try:
        raw_b64 = urllib.parse.unquote(m.group(1))
        pad = "=" * ((4 - len(raw_b64) % 4) % 4)
        obj = json.loads(base64.b64decode(raw_b64 + pad).decode("utf-8", "ignore"))
        if isinstance(obj, dict) and obj.get("duration_s") is not None:
            return float(obj["duration_s"])
    except Exception:
        return None
    return None


def _is_candidate_in_cooldown(ledger: dict, eid: str, rules: dict, now_ts: float | None = None) -> bool:
    fc_map = ledger.get("failed_candidates")
    if not isinstance(fc_map, dict):
        return False
    rec = fc_map.get(eid)
    if not isinstance(rec, dict):
        return False
    max_fail = int(rules.get("max_fail_per_candidate", 2) or 2)
    cur = time.time() if now_ts is None else float(now_ts)
    if int(rec.get("fail_count") or 0) >= max_fail:
        until_ts = float(rec.get("cooldown_until_ts") or 0)
        if cur < until_ts:
            return True
    return False


def _record_candidate_failure(
    ledger: dict,
    eid: str,
    platform: str,
    reason: str,
    rules: dict,
    now_ts: float | None = None,
) -> dict:
    cur = time.time() if now_ts is None else float(now_ts)
    max_fail = int(rules.get("max_fail_per_candidate", 2) or 2)
    cd_days = float(rules.get("fail_cooldown_days", 7) or 7)
    fc_map = ledger.setdefault("failed_candidates", {})
    rec = fc_map.get(eid) if isinstance(fc_map.get(eid), dict) else {}
    cnt = int(rec.get("fail_count") or 0) + 1
    cooldown_until = cur + cd_days * 86400.0 if cnt >= max_fail else float(rec.get("cooldown_until_ts") or 0.0)
    updated = {
        "fail_count": cnt,
        "last_reason": reason,
        "last_fail_at": datetime.fromtimestamp(cur, VN_TZ).strftime("%Y-%m-%d %H:%M:%S UTC+7"),
        "cooldown_until_ts": round(cooldown_until, 1),
        "platform": platform,
    }
    fc_map[eid] = updated
    return updated
sys.path.insert(0, str(ROOT / "workflows"))
sys.path.insert(0, str(ROOT / "engine"))
import silent_win  # noqa: F401
import clip_usage_ledger as clip_ledger
import wf21_cross_platform_voc_radar as wf21
import wf24_shot_bank_replenisher as wf24

FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0
SLOTS = ["01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot"]
SLOT_ZH = {
    "01_hook_pain": "01_痛点抓停划",
    "02_action_demo": "02_上手实操演示",
    "03_proof_result": "03_前后对比实证",
    "04_product_closeup": "04_材质细节特写",
    "05_ending_packshot": "05_整叠组合收尾",
}

E_FOLDER_MAP: dict[str, str] = {
    "dishcloth_zero_vn": "01_dishcloth_zero_vn_洗碗布",
    "bathroom_magic_eraser_vn": "02_bathroom_magic_eraser_vn_浴室魔力擦",
    "eyebrow_razor_fulltest": "03_eyebrow_razor_fulltest_修眉刀",
    "oval_face_sponge_vn": "04_oval_face_sponge_vn_洗脸扑",
    "laptop_stand_mini_vn": "05_laptop_stand_mini_vn_笔记本支架",
    "nano_hair_remover_vn": "06_nano_hair_remover_vn_纳米玻璃脱毛器",
    "volume_magic_comb_vn": "07_volume_magic_comb_vn_高颅顶魔力梳",
    "pu_lotion_applicator_vn": "08_pu_lotion_applicator_vn_PU身体乳涂抹扑",
}

MULTIREGION_PROFILES: dict[str, dict] = {
    "bathroom_magic_eraser_vn": {
        "name_zh": "浴室玻璃水垢魔力擦 (双面灰砂青绿芯)",
        "product_match_en": (
            "cleaning sponge, magic eraser, emery block, or scrubber removing white hard water stains, "
            "limescale, soap scum on bathroom shower glass, stainless steel faucet, mirror, or sink"
        ),
        "yt_queries": [
            "shower glass hard water stain magic eraser sponge #shorts",
            "remove hard water stains shower door sponge #shorts",
            "bathroom glass limescale cleaner sponge #shorts",
            "clean chrome faucet water spots magic sponge #shorts",
            "emery magic sponge bathroom cleaning hack #shorts",
            "glass water spot remover sponge bathroom #shorts",
            "melamine sponge faucet limescale before after #shorts",
            "clean shower glass soap scum hack #shorts",
            "cách tẩy cặn canxi vách kính nhà tắm #shorts",
            "tẩy ố vòi sen inox phòng tắm #shorts",
            "mút tẩy cặn canxi kính nhà tắm #shorts",
            "cara hilangkan kerak kaca kamar mandi spons #shorts",
            "ขัดคราบหินปูนกระจกห้องน้ำ ฟองน้ำ #shorts",
            "浴室 水垢 魔力擦 清洁 玻璃 #shorts",
            "お風呂 鏡 ウロコ取り スポンジ #shorts",
            "욕실 물때 제거 스펀지 #shorts",
        ],
        "bili_queries": [
            "浴室 玻璃 水垢 魔力擦 清洁",
            "鱼缸 玻璃 除水垢 抛光擦 实测",
            "水龙头 花洒 水垢 清洁擦 对比",
            "金刚砂 海绵擦 浴室 水垢",
        ],
    },
    "dishcloth_zero_vn": {
        "name_zh": "20x20cm单层银丝网格洗碗布",
        "product_match_en": (
            "silver metallic wire mesh dishcloth / steel wire rag scrubbing greasy frying pan, "
            "burnt pot bottom, dishwashing foam, or rinsing clean under kitchen faucet"
        ),
        "yt_queries": [
            "wire dishcloth non scratch pan test #shorts",
            "multipurpose wire dishwashing rag #shorts",
            "silver wire mesh kitchen cleaning cloth #shorts",
            "steel wire dishcloth burnt pot cleaning #shorts",
            "khăn lưới bạc rửa bát không dính dầu #shorts",
            "kain lap kawat cuci piring anti gores #shorts",
            "ผ้าลวดล้างจาน ขัดหม้อไหม้ #shorts",
        ],
    },
    "eyebrow_razor_fulltest": {
        "name_zh": "淡紫色双头带防护网修眉刀",
        "product_match_en": (
            "eyebrow razor trimmer / dermaplaning face razor cleanly shaping eyebrows or removing peach fuzz "
            "on face/arm/hand with safety blade"
        ),
        "yt_queries": [
            "eyebrow razor trimming tutorial beginners #shorts",
            "how to shape eyebrows with eyebrow razor #shorts",
            "dermaplaning face razor peach fuzz demo #shorts",
            "eyebrow trimmer shaver review #shorts",
            "dao tỉa lông mày cho người mới #shorts",
            "cạo lông mặt bằng dao tỉa chân mày #shorts",
            "pisau cukur alis pemula #shorts",
        ],
    },
    "oval_face_sponge_vn": {
        "name_zh": "椭圆带手带洗脸扑",
        "product_match_en": (
            "oval facial cleansing sponge / compressed cellulose face wash puff foaming cleanser "
            "on hands or gently washing face skin"
        ),
        "yt_queries": [
            "compressed facial cleansing sponge expanding in water #shorts",
            "facial cleansing sponge face wash routine #shorts",
            "cellulose face sponge makeup removal #shorts",
            "bọt biển rửa mặt tạo bọt sạch sâu #shorts",
            "mút rửa mặt bọt biển review #shorts",
            "spons cuci muka komedo #shorts",
        ],
    },
    "laptop_stand_mini_vn": {
        "name_zh": "7mm隐形折叠合金迷你笔记本支架",
        "product_match_en": (
            "invisible mini foldable adhesive laptop riser stand legs attached under laptop or MacBook "
            "on desk for cooling and ergonomic typing"
        ),
        "yt_queries": [
            "invisible mini laptop stand foldable #shorts",
            "adhesive mini laptop feet stand macbook #shorts",
            "portable foldable mini laptop riser desk setup #shorts",
            "mini aluminum laptop cooling stand unboxing #shorts",
            "laptop stand legs portable ergonomic #shorts",
            "giá đỡ laptop mini dán gấp gọn #shorts",
            "đế tản nhiệt laptop mini hợp kim #shorts",
            "stand laptop mini lipat #shorts",
            "ขาตั้งโน๊ตบุ๊ค มินิ พับได้ #shorts",
            "隐形 笔记本支架 迷你 折叠 #shorts",
            "ノートパソコン スタンド ミニ 折りたたみ #shorts",
        ],
    },
    "nano_hair_remover_vn": {
        "name_zh": "纳米玻璃无痛物理脱毛器 (#N8)",
        "product_match_en": (
            "nano crystal glass hair remover / painless crystal hair eraser stone rubbing gently in circular "
            "motions on legs or arms to remove body hair and exfoliate smooth skin"
        ),
        "yt_queries": [
            "crystal hair eraser painless leg hair removal #shorts",
            "nano glass hair remover before after demo #shorts",
            "crystal hair eraser test arms legs #shorts",
            "dụng cụ tẩy lông thủy tinh nano không đau #shorts",
            "cục tẩy lông nano thủy tinh review #shorts",
            "penghilang bulu kristal nano tanpa sakit #shorts",
            "หินขัดขน นาโน ไม่เจ็บ #shorts",
            "纳米玻璃 脱毛器 无痛 物理脱毛 #shorts",
        ],
        "bili_queries": [
            "纳米玻璃 脱毛器 测评 腿毛",
            "物理脱毛 魔力磨毛器 玻璃脱毛",
            "无痛 玻璃 脱毛石 实测 手臂",
            "磨毛器 物理脱毛 对比",
        ],
    },
    "volume_magic_comb_vn": {
        "name_zh": "透灰双层高颅顶魔力梳 (#06)",
        "product_match_en": (
            "EXACT translucent smoky-grey flat-oval handheld comb with BLACK dual-height ball-tip bristles "
            "(透灰透明外壳+黑色高低双层圆头齿魔力梳) lifting flat hair roots; "
            "HARD REJECT: hair volume clips/clamps (kẹp phồng), round cylindrical blowout roller brushes, "
            "opaque yellow/white/pink cushion paddle brushes, black hollow spiral rib combs, hot/electric brushes"
        ),
        "yt_queries": [
            "hair volume root lifting comb tutorial #shorts",
            "fluffy hair root comb hack flat hair #shorts",
            "curved detangling volume comb hair styling #shorts",
            "lược tạo phồng chân tóc bồng bềnh #shorts",
            "lược chải tóc làm phồng chân tóc mái #shorts",
            "sisir penambah volume rambut akar #shorts",
            "หวีเพิ่มวอลลุ่มผม ยกโคนผม #shorts",
            "高颅顶 魔力梳 蓬松梳 发根蓬松 #shorts",
        ],
        "bili_queries": [
            "高颅顶 蓬松梳 魔力梳 实测",
            "发根 蓬松 弯月梳 教程",
            "颅顶 增高 梳子 贴头皮 测评",
            "排骨梳 弧形 蓬松梳 刘海",
        ],
    },
    "pu_lotion_applicator_vn": {
        "name_zh": "纯色防水PU身体乳涂抹扑 (#04)",
        "product_match_en": (
            "waterproof PU leather body lotion applicator pad / non-absorbing body cream sponge puff "
            "applying white body lotion or body tone-up cream smoothly on arms or legs without messy hands"
        ),
        "yt_queries": [
            "body lotion applicator puff sponge no messy hands #shorts",
            "waterproof body cream applicator pad review #shorts",
            "sunscreen lotion applicator puff legs arms #shorts",
            "mút thoa kem dưỡng thể không thấm kem #shorts",
            "miếng mút bôi kem body chống thấm #shorts",
            "spons aplikator body lotion anti menyerap #shorts",
            "พัฟทาโลชั่น ไม่กินเนื้อครีม #shorts",
            "身体乳 涂抹扑 不吃粉 不沾手 素颜霜 #shorts",
        ],
        "bili_queries": [
            "身体乳 涂抹扑 身体素颜霜 粉扑",
            "身体乳 粉扑 不吃粉 实测",
            "大号 身体素颜霜 涂抹 粉扑 手臂",
            "防水 PU 身体乳 粉扑 测评",
        ],
    },
    "crevice_brush_vn": {
        "name_zh": "铁片硬毛缝隙清洁刷 (#14)",
        "product_match_en": (
            "slim long-handle hard bristle crevice cleaning brush scrubbing narrow tile grout lines, "
            "window tracks, kitchen stove gaps, or bathroom faucet edges clean"
        ),
        "yt_queries": [
            "hard bristle crevice cleaning brush window track grout #shorts",
            "gap cleaning brush bathroom tile grout scrub #shorts",
            "bàn chải cọ khe hở lông cứng vệ sinh ron gạch #shorts",
            "cọ khe cửa sổ bếp gas siêu sạch #shorts",
            "sikat celah jendela nat keramik bulu keras #shorts",
            "แปรงขัดร่อง แปรงทำความสะอาดซอกมุม #shorts",
            "缝隙刷 硬毛 清洁刷 窗户轨 瓷砖缝 #shorts",
        ],
        "bili_queries": [
            "缝隙刷 硬毛 窗户凹槽 瓷砖缝 清洁",
            "卫生间 死角 缝隙 清洁刷 实测",
            "厨房 灶台 缝隙刷 刷子 测评",
        ],
    },
    "peeler_stainless_y_vn": {
        "name_zh": "加厚不锈钢Y型削皮刀 (#07)",
        "product_match_en": (
            "heavy-duty stainless steel Y-shaped vegetable and fruit peeler smoothly peeling potatoes, "
            "carrots, mangoes, apples, or shredding cabbage in a kitchen"
        ),
        "yt_queries": [
            "stainless steel Y peeler peeling potatoes carrots fast #shorts",
            "heavy duty vegetable fruit peeler kitchen demo #shorts",
            "dao bào gọt vỏ rau củ inox chữ Y sắc bén #shorts",
            "gọt xoài khoai tây bằng dao bào inox #shorts",
            "pengupas buah sayur stainless steel tajam #shorts",
            "มีดปอกเปลือกผลไม้ สแตนเลส คมมาก #shorts",
            "不锈钢 削皮刀 刨皮刀 土豆削皮 实测 #shorts",
        ],
        "bili_queries": [
            "加厚 不锈钢 削皮刀 削土豆 实测",
            "不锈钢 瓜刨 水果 削皮刀 测评",
            "Y型 削皮刀 刨丝 厨房神器",
        ],
    },
}

_SLICER = None
_VLM_LOCK = threading.Semaphore(2)  # Match RTX 4080 llama-server --parallel 2


def _detect_proxy() -> str:
    env_p = (os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or "").strip()
    if env_p:
        return env_p
    try:
        with socket.create_connection(("127.0.0.1", 7897), timeout=0.35):
            return "http://127.0.0.1:7897"
    except Exception:
        return ""


def _get_slicer():
    global _SLICER
    if _SLICER is None:
        sp = importlib.util.spec_from_file_location("wf24b_slicer", ROOT / "engine" / "01d_ai_smart_slicer.py")
        m = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(m)
        _SLICER = m
    return _SLICER


def _e_sku_paths(sku: str) -> tuple[Path, Path, Path]:
    folder = E_FOLDER_MAP.get(sku, sku)
    root = E_LIB_ROOT / folder
    raw_dir = root / "00_raw_videos"
    bank_dir = root / "shot_bank"
    raw_dir.mkdir(parents=True, exist_ok=True)
    bank_dir.mkdir(parents=True, exist_ok=True)
    for sl in SLOTS:
        (bank_dir / sl).mkdir(parents=True, exist_ok=True)
    # Ensure D:\...\products\<sku>\shot_bank points transparently to E-drive!
    d_bank = PRODUCTS_DIR / sku / "shot_bank"
    if not d_bank.exists() and (PRODUCTS_DIR / sku).exists():
        try:
            subprocess.run(["cmd", "/c", "mklink", "/J", str(d_bank), str(bank_dir)], capture_output=True, creationflags=_NOWIN)
        except Exception:
            pass
    return root, raw_dir, bank_dir


def _search_bilibili_clean(query: str, max_vids: int, status_out: dict | None = None) -> list[dict]:
    """Search Bilibili directly (zero proxy). Immediately reports HTTP 412/rate_limit/captcha into status_out (ZERO bypass)."""
    cmd = wf21._get_ytdlp_cmd() + [
        f"bilisearch{max_vids * 2}:{query}",
        "--dump-json",
        "--flat-playlist",
        "--no-warnings",
        "--skip-download",
    ]
    out: list[dict] = []
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=35, creationflags=_NOWIN)
        err_txt = (res.stderr or "") + "\n" + (res.stdout or "")
        if res.returncode != 0 and not (res.stdout or "").strip():
            reason = _classify_failure_reason(err_txt)
            if status_out is not None:
                status_out["error"] = reason
                status_out["detail"] = (res.stderr or "")[:200]
            return out
        for ln in (res.stdout or "").splitlines():
            ln = ln.strip()
            if not ln.startswith("{"):
                continue
            try:
                d = json.loads(ln)
            except Exception:
                continue
            vid = str(d.get("id") or "")
            dur = float(d.get("duration") or 0)
            if not vid or (dur > 0 and (dur < 6 or dur > 240)):
                continue
            url = str(d.get("url") or f"https://www.bilibili.com/video/av{vid}")
            thumb = str(d.get("thumbnail") or "")
            if not thumb and isinstance(d.get("thumbnails"), list) and d["thumbnails"]:
                thumb = str((d["thumbnails"][-1] or {}).get("url") or "")
            out.append({
                "platform": "bili_cn",
                "external_id": vid,
                "source_url": url,
                "author": str(d.get("uploader") or d.get("channel") or ""),
                "cover_url": thumb,
                "title": str(d.get("title") or "")[:90],
            })
            if len(out) >= max_vids:
                break
    except subprocess.TimeoutExpired:
        if status_out is not None:
            status_out["error"] = "timeout"
    except Exception as exc:
        if status_out is not None:
            status_out["error"] = _classify_failure_reason(str(exc))
    return out


def _search_yt_shorts_global(query: str, max_vids: int, proxy: str, status_out: dict | None = None) -> list[dict]:
    cmd = wf21._get_ytdlp_cmd()
    if proxy:
        cmd += ["--proxy", proxy]
    cmd += [
        f"ytsearch{max_vids * 2}:{query}",
        "--dump-json",
        "--flat-playlist",
        "--no-warnings",
        "--skip-download",
    ]
    out: list[dict] = []
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=40, creationflags=_NOWIN)
        err_txt = (res.stderr or "") + "\n" + (res.stdout or "")
        if res.returncode != 0 and not (res.stdout or "").strip():
            reason = _classify_failure_reason(err_txt)
            if status_out is not None:
                status_out["error"] = reason
                status_out["detail"] = (res.stderr or "")[:200]
            return out
        for ln in (res.stdout or "").splitlines():
            ln = ln.strip()
            if not ln.startswith("{"):
                continue
            try:
                d = json.loads(ln)
            except Exception:
                continue
            vid = str(d.get("id") or "")
            dur = float(d.get("duration") or 0)
            if not vid or (dur > 0 and (dur < 6 or dur > 120)):
                continue
            url = d.get("url") or f"https://www.youtube.com/watch?v={vid}"
            if not str(url).startswith("http"):
                url = f"https://www.youtube.com/watch?v={vid}"
            thumb = str(d.get("thumbnail") or "")
            if not thumb and isinstance(d.get("thumbnails"), list) and d["thumbnails"]:
                thumb = str((d["thumbnails"][-1] or {}).get("url") or "")
            if not thumb:
                thumb = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
            out.append({
                "platform": "yt_global",
                "external_id": vid,
                "source_url": url,
                "author": str(d.get("uploader") or d.get("channel") or ""),
                "cover_url": thumb,
                "title": str(d.get("title") or "")[:90],
            })
            if len(out) >= max_vids:
                break
    except subprocess.TimeoutExpired:
        if status_out is not None:
            status_out["error"] = "timeout"
    except Exception as exc:
        if status_out is not None:
            status_out["error"] = _classify_failure_reason(str(exc))
    return out


BENCH_DIR_MAP: dict[str, str] = {
    "dishcloth_zero_vn": "01_Kitchen_Dishcloth",
    "bathroom_magic_eraser_vn": "02_Bathroom_MagicEraser",
    "eyebrow_razor_fulltest": "03_Beauty_EyebrowRazor",
    "oval_face_sponge_vn": "04_Beauty_FaceSponge",
    "laptop_stand_mini_vn": "05_3C_LaptopStand",
    "pu_lotion_applicator_vn": "06_New_Categories/pu_lotion_applicator_vn",
    "volume_magic_comb_vn": "06_New_Categories/volume_magic_comb_vn",
    "nano_hair_remover_vn": "06_New_Categories/nano_hair_remover_vn",
}

CORPUS_CAT_MAP: dict[str, list[str]] = {
    "bathroom_magic_eraser_vn": ["01_居家日用清洁"],
    "dishcloth_zero_vn": ["01_居家日用清洁", "03_厨房家电厨具"],
    "oval_face_sponge_vn": ["02_美妆个护工具"],
    "laptop_stand_mini_vn": ["05_3C数码办公"],
}

FASTMOSS_SEEDS_PATH = ROOT / "config" / "wf24b_fastmoss_video_seeds.json"
CC_SEEDS_PATH = ROOT / "config" / "wf24b_cc_direct_seeds.json"
META_SEEDS_PATH = ROOT / "config" / "wf24b_meta_adlib_seeds.json"


def _collect_fastmoss_seed_candidates(sku: str) -> list[dict]:
    """Load exact-product multi-region video seeds in priority order:
    1) Exact vertical 9:16 TikTok Video URLs (`wf24b_fastmoss_video_seeds.json` — Bing-TikTok + Store A)
    2) Meta Ad Library exact-phrase HD MP4s (`wf24b_meta_adlib_seeds.json`)
    3) TikTok Creative Center direct 720p MP4s (`wf24b_cc_direct_seeds.json`)."""
    out: list[dict] = []
    # 1) Exact vertical 9:16 TikTok Video URLs (Bing-TikTok + Store A)
    high_prec_tt: list[dict] = []
    bing_tt: list[dict] = []
    meta_list: list[dict] = []
    if FASTMOSS_SEEDS_PATH.exists():
        try:
            raw = json.loads(FASTMOSS_SEEDS_PATH.read_text(encoding="utf-8"))
            entries = raw.get(sku) if isinstance(raw, dict) else []
            for it in (entries or []):
                src_tag = ""
                if isinstance(it, str):
                    s = it.strip()
                    m = re.search(r"(\d{15,22})", s)
                    vid = m.group(1) if m else ""
                    url = s if s.startswith("http") else (f"https://www.tiktok.com/@tiktok/video/{vid}" if vid else "")
                    title = vid
                elif isinstance(it, dict):
                    vid = str(it.get("video_id") or it.get("id") or "").strip()
                    url = str(it.get("url") or it.get("source_url") or "").strip()
                    src_tag = str(it.get("source") or "")
                    if not vid and url:
                        m = re.search(r"(\d{15,22})", url)
                        vid = m.group(1) if m else ""
                    if not url and vid:
                        handle = str(it.get("author") or it.get("handle") or "tiktok").lstrip("@").strip() or "tiktok"
                        url = f"https://www.tiktok.com/@{handle}/video/{vid}"
                    title = str(it.get("title") or vid)[:80]
                else:
                    continue
                if vid and url:
                    author = ""
                    cover_url = ""
                    if isinstance(it, dict):
                        author = str(it.get("author") or it.get("handle") or "").lstrip("@").strip()
                        cover_url = str(it.get("cover_url") or it.get("thumbnail") or "").strip()
                    rec = {
                        "platform": "fm_seed" if src_tag in ("store_a_top_winner", "store_a_csv_exact", "fastmoss_exact", "") else "bing_tt",
                        "external_id": vid,
                        "source_url": url,
                        "author": author,
                        "cover_url": cover_url,
                        "title": title,
                    }
                    if src_tag in ("store_a_top_winner", "store_a_csv_exact", "fastmoss_exact", ""):
                        high_prec_tt.append(rec)
                    else:
                        bing_tt.append(rec)
        except Exception:
            pass
    # 2) Meta Ad Library exact-phrase HD watermark-free product ad MP4s (high precision + 0.5s direct CDN -> run BEFORE Bing!)
    if META_SEEDS_PATH.exists():
        try:
            raw_meta = json.loads(META_SEEDS_PATH.read_text(encoding="utf-8"))
            for it in (raw_meta.get(sku) or []):
                vid = str(it.get("video_id") or "").strip()
                surl = str(it.get("video_stream_url") or it.get("url") or "").strip()
                if vid and surl.startswith("http"):
                    meta_list.append({
                        "platform": "meta_adlib",
                        "external_id": vid,
                        "video_stream_url": surl,
                        "source_url": surl,
                        "author": str(it.get("author") or it.get("page_name") or it.get("source") or "meta_adlib"),
                        "cover_url": str(it.get("cover_url") or it.get("thumbnail") or ""),
                        "title": str(it.get("title") or it.get("keyword") or vid)[:80],
                    })
        except Exception:
            pass
    out.extend(high_prec_tt)
    out.extend(meta_list)
    out.extend(bing_tt)
    # 3) Direct TikTok Creative Center 720p watermark-free MP4 seeds (if present)
    if CC_SEEDS_PATH.exists():
        try:
            raw_cc = json.loads(CC_SEEDS_PATH.read_text(encoding="utf-8"))
            for it in (raw_cc.get(sku) or []):
                vid = str(it.get("video_id") or "").strip()
                surl = str(it.get("video_stream_url") or it.get("url") or "").strip()
                if vid and surl.startswith("http"):
                    out.append({
                        "platform": "tt_cc",
                        "external_id": vid,
                        "video_stream_url": surl,
                        "source_url": surl,
                        "title": str(it.get("title") or vid)[:80],
                    })
        except Exception:
            pass
    return out

CODEX_DISHCLOTH_CLEAN_DIRS = [
    Path(r"D:\CodexProjects\ChatGPT\精选\TK72_20261212\Muse_银丝洗碗布_V08\Muse直出"),
    Path(r"D:\CodexProjects\ChatGPT\精选\TK72_20261212\Muse_银丝洗碗布_V08\4秒选镜"),
    Path(r"D:\CodexProjects\ChatGPT\精选\TK72_20261212\抹布素材库\K1_水槽花碗\V08_分镜素材库_1672\02_原始生成"),
    Path(r"D:\CodexProjects\ChatGPT\精选\TK72_20261212\抹布素材库\K1_水槽花碗\V04_连续换碗\01_换碗素材"),
    Path(r"D:\CodexProjects\ChatGPT\精选\TK72_20261212\抹布素材库\K1_水槽花碗\V03_多碗快洗三版\02_无声素材"),
    Path(r"D:\CodexProjects\ChatGPT\精选\TK72_20261212\抹布素材库\K1_水槽花碗\V05_快洗裂变\01_可复用单镜"),
    Path(r"D:\CodexProjects\ChatGPT\精选\TK72_20261212\抹布素材库\四类镜头裂变_V1\01_已切候选"),
    Path(r"D:\CodexProjects\ChatGPT\精选\TK72_20261212\红网_B_4s"),
    Path(r"D:\CodexProjects\ChatGPT\精选\TK72_20261212\交接_新Codex_M2\素材"),
]


def _collect_local_archive_candidates(sku: str) -> list[dict]:
    """Harvest verified local archives (01_Benchmark_Originals, products/*/raw+aff, Codex MAGI-2, corpus_1000.db)."""
    out: list[dict] = []
    # 1) E-drive 01_Benchmark_Originals & products/<sku>/aff_winners + raw_videos (exact product!)
    exact_dirs: list[Path] = []
    b_sub = BENCH_DIR_MAP.get(sku)
    if b_sub:
        exact_dirs.append(Path(r"E:\TK_Video_Asset_Center\01_Benchmark_Originals") / b_sub)
    exact_dirs.append(PRODUCTS_DIR / sku / "aff_winners")
    exact_dirs.append(PRODUCTS_DIR / sku / "raw_videos")
    if sku == "dishcloth_zero_vn":
        exact_dirs.extend(CODEX_DISHCLOTH_CLEAN_DIRS)

    for d in exact_dirs:
        if not d.exists():
            continue
        for mp4 in sorted(d.rglob("*.mp4")):
            if mp4.stat().st_size < 80_000:
                continue
            eid = f"arc_{hashlib.md5(str(mp4).encode('utf-8')).hexdigest()[:8]}_{mp4.stem[:20]}"
            out.append({
                "platform": "local_exact",
                "external_id": eid,
                "local_path": str(mp4),
                "source_url": "",
                "title": mp4.stem[:80],
            })

    # 2) E-drive corpus_1000.db category-matched downloaded MP4s (strict 4080 product-match filter!)
    db_p = Path(r"E:\TK_Video_Asset_Center\08_1000_CrossCat_Corpus\corpus_1000.db")
    cats = CORPUS_CAT_MAP.get(sku) or []
    if db_p.exists() and cats:
        try:
            conn = sqlite3.connect(str(db_p))
            ph = ",".join("?" for _ in cats)
            rows = conn.execute(
                f"SELECT video_id, local_mp4, title_caption FROM videos WHERE category IN ({ph}) AND local_mp4 IS NOT NULL AND local_mp4!=''",
                cats,
            ).fetchall()
            conn.close()
            for vid, lpath, cap in rows:
                mp = Path(str(lpath))
                if mp.exists() and mp.stat().st_size >= 100_000:
                    out.append({
                        "platform": "corpus_cat",
                        "external_id": str(vid),
                        "local_path": str(mp),
                        "source_url": "",
                        "title": str(cap or vid)[:80],
                    })
        except Exception:
            pass
    return out


def _collect_shop_affiliate_candidates(sku: str, limit: int = 120) -> list[dict]:
    """Pull real TikTok video IDs from our own GMV Max authorized affiliate funnel cache (sorted by orders/ROI)."""
    cache = ROOT / "config" / "wf27_live_video_funnel_latest.json"
    if not cache.exists():
        return []
    out: list[dict] = []
    try:
        rows = json.loads(cache.read_text(encoding="utf-8")).get("rows") or []
        sku_rows = [r for r in rows if r.get("sku") == sku and r.get("source_type") != "官号自产(0%佣)"]
        sku_rows.sort(
            key=lambda r: (int(r.get("orders") or 0), float(r.get("gmv_vnd") or 0), float(r.get("roi") or 0)),
            reverse=True,
        )
        for r in sku_rows:
            iid = str(r.get("item_id") or "").strip()
            if iid.isdigit() and len(iid) >= 15:
                out.append({
                    "platform": "tt_aff",
                    "external_id": iid,
                    "source_url": f"https://www.tiktok.com/@tiktok/video/{iid}",
                    "title": str(r.get("caption") or "")[:80],
                })
            if len(out) >= limit:
                break
    except Exception:
        pass
    return out


def _prefilter_cover(
    cand: dict,
    sku: str,
    proxy: str,
    cover_dir: Path | None = None,
) -> tuple[bool, str, str]:
    """Pre-download cover/metadata gate (ORD_007 Step 1 + ORD_008 ③):
    1) Rejects expired Meta CDN URLs (`oe` hex < now) & impossible `efg` durations BEFORE hitting network.
    2) Rejects obvious wrong-product / spam titles via SKU negative keywords.
    3) Resolves & downloads lightweight cover thumbnail (YouTube/Bilibili/TikTok oEmbed) and verifies non-corrupt,
       non-blank >=160px image BEFORE downloading any multi-MB MP4.
    Returns (passed, reason, local_cover_path).
    """
    src_url = str(cand.get("source_url") or "")
    stream_url = str(cand.get("video_stream_url") or src_url)
    title_low = str(cand.get("title") or "").lower()
    plat = str(cand.get("platform") or "")

    # 1) Pre-network Meta CDN expiry & efg duration check
    if plat == "meta_adlib" or "fbcdn.net" in stream_url:
        if _check_meta_oe_expired(stream_url):
            return False, "meta_cdn_expired_oe", ""
        dur_efg = _meta_efg_duration(stream_url)
        if dur_efg is not None and (dur_efg < 4.0 or dur_efg > 180.0):
            return False, f"cover_bad_duration_{int(dur_efg)}s", ""

    # 2) Title negative-keyword filter
    for kw in list(GENERIC_COVER_NEG_KEYWORDS) + list(SKU_COVER_NEG_KEYWORDS.get(sku) or ()):
        if kw in title_low:
            return False, f"cover_neg_kw:{kw}", ""

    # 3) Resolve cover URL (YouTube direct thumbnail OR TikTok oEmbed + tikwm lightweight metadata API)
    cover_url = str(cand.get("cover_url") or "").strip()
    if not cover_url and plat == "yt_global" and cand.get("external_id"):
        cover_url = f"https://i.ytimg.com/vi/{cand['external_id']}/hqdefault.jpg"
        cand["cover_url"] = cover_url
    if not cover_url and "tiktok.com/" in src_url:
        try:
            opener = urllib.request.build_opener(
                urllib.request.ProxyHandler({"http": proxy, "https": proxy} if proxy else {})
            )
            # Lightweight tikwm metadata call returns real cover JPEG URL, title, author, and duration without fetching MP4
            api = "https://www.tikwm.com/api/?url=" + urllib.parse.quote(src_url, safe="")
            req = urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0"})
            with opener.open(req, timeout=12) as r:
                j = json.loads(r.read().decode("utf-8", "ignore"))
            if isinstance(j, dict):
                code = j.get("code")
                if code not in (None, 0):
                    msg_err = _classify_failure_reason(str(j.get("msg") or ""))
                    if msg_err in ("captcha", "login", "rate_limit"):
                        return False, msg_err, ""
                    return False, f"cover_tikwm_code_{code}", ""
                data = j.get("data") or {}
                cover_url = str(data.get("origin_cover") or data.get("cover") or "").strip()
                if cover_url:
                    cand["cover_url"] = cover_url
                if isinstance(data.get("author"), dict) and data["author"].get("unique_id") and not cand.get("author"):
                    cand["author"] = str(data["author"]["unique_id"])
                dur_t = float(data.get("duration") or 0)
                if dur_t > 0 and (dur_t < 4.0 or dur_t > 180.0):
                    return False, f"cover_bad_duration_{int(dur_t)}s", ""
                if data.get("title"):
                    cand["title"] = str(data["title"])[:110]
                    t2 = cand["title"].lower()
                    for kw in list(GENERIC_COVER_NEG_KEYWORDS) + list(SKU_COVER_NEG_KEYWORDS.get(sku) or ()):
                        if kw in t2:
                            return False, f"cover_neg_kw:{kw}", ""
        except urllib.error.HTTPError as he:
            if he.code in (400, 404, 410):
                return False, f"cover_tikwm_http_{he.code}", ""
            if he.code in (412, 429):
                return False, "rate_limit", ""
        except Exception:
            pass

    if not cover_url:
        # Meta AdLib direct streams lack separate cover URLs; metadata + expiry already passed above
        return True, "cover_meta_ok_no_thumb", ""

    # 4) Download & mechanically validate lightweight thumbnail
    if cover_dir is not None:
        cover_dir.mkdir(parents=True, exist_ok=True)
        safe_id = re.sub(r"[^A-Za-z0-9_-]", "", str(cand.get("external_id") or "cov"))[:36]
        cov_path = cover_dir / f"{plat}_{safe_id}.jpg"
    else:
        cov_path = None
    try:
        use_proxy = proxy if ("bilibili.com" not in cover_url and "hdslb.com" not in cover_url) else ""
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": use_proxy, "https": use_proxy} if use_proxy else {})
        )
        req = urllib.request.Request(cover_url, headers={"User-Agent": "Mozilla/5.0"})
        with opener.open(req, timeout=12) as r:
            raw_bytes = r.read(1_500_000)
        if len(raw_bytes) < 2_500:
            return False, "cover_too_small", ""
        if cov_path is not None:
            cov_path.write_bytes(raw_bytes)
            im = Image.open(cov_path).convert("RGB")
        else:
            import io
            im = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
        w, h = im.size
        if w < 160 or h < 160:
            if cov_path is not None:
                cov_path.unlink(missing_ok=True)
            return False, f"cover_low_res_{w}x{h}", ""
        st = ImageStat.Stat(im)
        if max(st.stddev) < 4.0:
            if cov_path is not None:
                cov_path.unlink(missing_ok=True)
            return False, "cover_blank_solid", ""
        return True, "cover_ok", str(cov_path) if cov_path else ""
    except urllib.error.HTTPError as he:
        if he.code in (412, 429):
            return False, "rate_limit", ""
        return False, f"cover_http_{he.code}", ""
    except Exception:
        return False, "cover_fetch_err", ""


def _download_with_proxy_detailed(cand: dict, dest: Path, proxy: str) -> tuple[bool, str]:
    """Download candidate MP4 and return structured `(ok, reason)` (ZERO watermark removal, ZERO captcha bypass)."""
    if dest.exists() and dest.stat().st_size >= 100_000:
        return True, "already_exists"
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp.mp4")
    src_url = str(cand.get("source_url") or "")
    stream_url = str(cand.get("video_stream_url") or "")

    # 1) Direct stream URL (e.g. Meta Ad Library CDN)
    if stream_url:
        if _check_meta_oe_expired(stream_url):
            return False, "meta_cdn_expired_oe"
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy} if proxy else {}))
            req = urllib.request.Request(stream_url, headers={"User-Agent": "Mozilla/5.0"})
            with opener.open(req, timeout=35) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f)
            if tmp.exists() and tmp.stat().st_size >= 100_000:
                tmp.replace(dest)
                return True, "ok_direct_stream"
            tmp.unlink(missing_ok=True)
            return False, "too_small"
        except urllib.error.HTTPError as he:
            tmp.unlink(missing_ok=True)
            return False, _classify_failure_reason(str(he), http_code=he.code)
        except Exception as exc:
            tmp.unlink(missing_ok=True)
            return False, _classify_failure_reason(str(exc))

    # 2) TikTok URLs via yt-dlp (original video without watermark-removal edits)
    if "tiktok.com/" in src_url:
        last_reason = "ytdlp_err"
        try:
            cmd = wf21._get_ytdlp_cmd()
            if proxy:
                cmd += ["--proxy", proxy]
            cmd += [
                "-f", "b[ext=mp4][vcodec!=none][height<=720]/bv*[ext=mp4][vcodec!=none][height<=720]/b[ext=mp4][vcodec!=none]",
                "--no-playlist",
                "--no-warnings",
                "-o", str(dest),
                src_url,
            ]
            pr = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=55, creationflags=_NOWIN)
            if dest.exists() and dest.stat().st_size >= 100_000:
                return True, "ok_ytdlp_tiktok"
            last_reason = _classify_failure_reason((pr.stderr or "") + "\n" + (pr.stdout or ""))
            if last_reason in ("captcha", "login", "rate_limit"):
                return False, last_reason
        except subprocess.TimeoutExpired:
            last_reason = "timeout"
        except Exception as exc:
            last_reason = _classify_failure_reason(str(exc))
        # Fallback: tikwm public API (only if yt-dlp did not hit stop_on!)
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy} if proxy else {}))
            api = "https://www.tikwm.com/api/?url=" + urllib.parse.quote(src_url, safe="")
            req = urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0"})
            with opener.open(req, timeout=20) as r:
                j = json.loads(r.read().decode("utf-8", "ignore"))
            if isinstance(j, dict) and j.get("code") not in (None, 0):
                msg = str(j.get("msg") or "")
                r2_err = _classify_failure_reason(msg)
                if r2_err in ("captcha", "login", "rate_limit"):
                    return False, r2_err
            play = ((j.get("data") or {}).get("play")) or ((j.get("data") or {}).get("hdplay")) or ""
            if play:
                if play.startswith("/"):
                    play = "https://www.tikwm.com" + play
                with opener.open(urllib.request.Request(play, headers={"User-Agent": "Mozilla/5.0"}), timeout=35) as r2, open(tmp, "wb") as f:
                    shutil.copyfileobj(r2, f)
                if tmp.exists() and tmp.stat().st_size >= 100_000:
                    tmp.replace(dest)
                    return True, "ok_tikwm"
        except urllib.error.HTTPError as he:
            last_reason = _classify_failure_reason(str(he), http_code=he.code)
        except Exception as exc:
            last_reason = _classify_failure_reason(str(exc)) or last_reason
        tmp.unlink(missing_ok=True)
        return False, last_reason

    # 3) Direct yt-dlp for Bilibili (NO proxy) or YouTube/generic
    if src_url:
        try:
            cmd = wf21._get_ytdlp_cmd()
            if proxy and "bilibili.com" not in src_url:
                cmd += ["--proxy", proxy]
            cmd += [
                "-f", "bv*[ext=mp4][vcodec^=avc1][height<=720]/bv*[ext=mp4][height<=720]/b[ext=mp4][height<=720]/b[ext=mp4]/b",
                "--no-playlist",
                "--no-warnings",
                "-o", str(dest),
                src_url,
            ]
            pr = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=70, creationflags=_NOWIN)
            if not dest.exists():
                for alt in dest.parent.glob(f"{dest.stem}.f*.mp4"):
                    if alt.stat().st_size >= 100_000:
                        alt.replace(dest)
                        break
                    else:
                        alt.unlink(missing_ok=True)
            if dest.exists() and dest.stat().st_size >= 100_000:
                return True, "ok_ytdlp"
            return False, _classify_failure_reason((pr.stderr or "") + "\n" + (pr.stdout or ""))
        except subprocess.TimeoutExpired:
            return False, "timeout"
        except Exception as exc:
            return False, _classify_failure_reason(str(exc))
    return False, "no_url"


def _download_with_proxy(cand: dict, dest: Path, proxy: str) -> bool:
    ok, _reason = _download_with_proxy_detailed(cand, dest, proxy)
    return ok


def _screen_and_classify_per_frame_4080(
    raw_mp4: Path, sku: str, prof: dict, id_png: Path, is_exact_affiliate: bool = False
) -> tuple[bool, list[dict], str]:
    """Screen raw video on local RTX 4080 SUPER Qwen2.5-VL-7B ($0!) & classify EACH of 6 frames into exact shot_bank slot."""
    slicer = _get_slicer()
    dur = wf24._probe_duration(raw_mp4)
    if dur < 7.0:
        return False, [], "dur<7s"

    # Extract 6 evenly spaced keyframes in a single fast pass
    n_frames = 6
    usable_dur = min(dur, 62.0)
    ts_list = [round(0.4 + i * max(1.0, (usable_dur - 1.0) / (n_frames - 1)), 1) for i in range(n_frames)]
    cw, ch = 220, 360
    sheet = Image.new("RGB", (cw * 3, ch * 2), (16, 20, 28))
    ok_f = 0
    for idx, ts in enumerate(ts_list):
        tmp = raw_mp4.with_suffix(f".f{idx}.jpg")
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(raw_mp4),
             "-frames:v", "1", "-vf", f"scale={cw}:{ch}:force_original_aspect_ratio=increase,crop={cw}:{ch}", "-q:v", "4", str(tmp)],
            capture_output=True, timeout=12, creationflags=_NOWIN,
        )
        if tmp.exists():
            try:
                im = Image.open(tmp).convert("RGB").resize((cw, ch))
                r_i, c_i = divmod(idx, 3)
                sheet.paste(im, (c_i * cw, r_i * ch))
                ok_f += 1
            finally:
                tmp.unlink(missing_ok=True)
    if ok_f < 4:
        return False, [], "extract_fail"

    imgs = []
    if id_png.exists():
        imgs.append(slicer.img_to_b64(Image.open(id_png).convert("RGB"), 256, 80))
    imgs.append(slicer.img_to_b64(sheet, 720, 80))

    if is_exact_affiliate:
        prompt = (
            f"You are an RTX 4080 shot-bank SLOT CLASSIFIER for our ALREADY-VERIFIED exact product: {prof['product_match_en']}.\n"
            f"Image 1 is our product. Image 2 shows 6 frames indexed 0..5 at timestamps {ts_list}.\n"
            "Do NOT reject real product closeups, packaging/bundles, or hands-on footage. Your ONLY job is to classify each usable frame into one of the 5 folders:\n"
            "- is_cartoon_or_black (bool): true ONLY if the video is a cartoon/anime/completely black/corrupt screen OR has a giant baked-in TikTok '@username' watermark / 'Unauthorised commercial use' overlay across the video.\n"
            "- frame_slots (array of objects): For EACH clean real-footage frame (0..5) WITHOUT visible '@username' watermarks, TikTok logos, or giant baked yellow/black text banners covering the product, output "
            '{"idx": <0-5>, "slot": "<one of 01_hook_pain, 02_action_demo, 03_proof_result, 04_product_closeup, 05_ending_packshot>"}.\n'
            "  Slot guide: 01_hook_pain=dirty/stained/old/before problem; 02_action_demo=active wiping/scrubbing/foaming/washing/folding; "
            "03_proof_result=clean/shiny/rinse/before-after result; 04_product_closeup=macro texture/mesh/sponge/stand/packaging detail; "
            "05_ending_packshot=holding bundle/stack/multi-pack/product showcase.\n"
            "- reason_zh (string): 15字内中文摘要.\n"
            "Return strict JSON with keys: is_cartoon_or_black, frame_slots, reason_zh."
        )
    else:
        prompt = (
            f"You are an RTX 4080 e-commerce shot-bank classifier for: {prof['product_match_en']}.\n"
            f"Image 1 is our target product. Image 2 shows 6 frames indexed 0..5 at timestamps {ts_list}.\n"
            "Judge strictly and classify each usable hands-on frame:\n"
            "- relevant (bool): Does Image 2 show real hands-on usage demo, before/after result, OR real product closeup/packshot "
            "matching our target product (reject pure talking-head, cartoons, unrelated items)?\n"
            "- has_heavy_text_or_watermark (bool): true if ANY frame has visible Chinese characters (中文汉字), large English/Vietnamese/Indonesian baked text captions/subtitles covering the middle/bottom, comment stickers, brand stamps, or '@username'/TikTok/Bilibili watermarks; false ONLY if visuals are clean.\n"
            "- frame_slots (array of objects): For EACH visually clean frame (ZERO '@username' watermark, ZERO TikTok/Bilibili logo, ZERO Chinese/English baked subtitles or banners), output "
            '{"idx": <0-5>, "slot": "<one of 01_hook_pain, 02_action_demo, 03_proof_result, 04_product_closeup, 05_ending_packshot>"}.\n'
            "  Slot guide: 01_hook_pain=dirty/stained/before problem; 02_action_demo=active wiping/foaming/shaving/folding/combing/rubbing/applying; "
            "03_proof_result=sparkling clean/smooth skin/fluffy volume/before-after payoff; 04_product_closeup=macro texture/blade/sponge/comb/pad detail; 05_ending_packshot=holding bundle/multi-pack/product display.\n"
            "- reason_zh (string): 15字内中文理由.\n"
            "Return strict JSON with keys: relevant, has_heavy_text_or_watermark, frame_slots, reason_zh."
        )
    try:
        with _VLM_LOCK:
            if hasattr(slicer, "is_local_4080_vlm_up") and slicer.is_local_4080_vlm_up():
                parsed, _ = slicer.call_local_4080_vlm_json(prompt, imgs, timeout=50)
            else:
                cfg = json.loads((ROOT / "config" / "ai_vision.json").read_text(encoding="utf-8"))
                parsed, _ = slicer._call_vlm_json(prompt, imgs, cfg, timeout=50)
    except Exception as exc:
        return False, [], f"vlm_err:{str(exc)[:60]}"

    if is_exact_affiliate:
        if parsed.get("is_cartoon_or_black") is True:
            return False, [], str(parsed.get("reason_zh") or "cartoon_or_black")
    elif (not parsed.get("relevant")) or (parsed.get("has_heavy_text_or_watermark") is True):
        rej_tag = "heavy_text_or_watermark" if parsed.get("has_heavy_text_or_watermark") is True else "irrelevant"
        return False, [], str(parsed.get("reason_zh") or rej_tag)

    fslots = parsed.get("frame_slots") or []
    plan: list[dict] = []
    last_end = -1.0
    for item in fslots:
        if not isinstance(item, dict):
            continue
        fi = int(item.get("idx") if str(item.get("idx")).isdigit() else -1)
        sl = str(item.get("slot") or "02_action_demo").strip()
        if fi < 0 or fi >= n_frames or sl not in SLOTS:
            continue
        ss = max(0.25, ts_list[fi] - 0.7)
        seg_d = min(4.6, max(3.6, dur - ss - 0.2))
        if ss < last_end or seg_d < 3.4:
            continue
        plan.append({"ss": round(ss, 2), "dur": round(seg_d, 2), "slot": sl})
        last_end = ss + seg_d + 0.2
        if len(plan) >= 6:
            break
    if not plan:
        return False, [], "no_clean_frames"
    return True, plan, str(parsed.get("reason_zh") or "ok")


def _export_master_catalog() -> Path:
    E_LIB_ROOT.mkdir(parents=True, exist_ok=True)
    HUB_SHARED.mkdir(parents=True, exist_ok=True)
    xlsx_e = E_LIB_ROOT / "全品镜头库分类总台账_latest.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "5品镜头库总览"
    hdr_fill = PatternFill("solid", fgColor="0F172A")
    hdr_font = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
    ws.append([
        "SKU", "品名", "E盘目录", "原片数(00_raw)",
        "01_痛点钩子", "02_实操演示", "03_前后实证", "04_材质特写", "05_组合收尾", "总切片数", "达标(>=300)",
    ])
    for c in ws[1]:
        c.fill = hdr_fill
        c.font = hdr_font
        c.alignment = Alignment(horizontal="center")

    index_all = []
    for sku, folder in E_FOLDER_MAP.items():
        root, raw_dir, bank_dir = _e_sku_paths(sku)
        raw_n = len(list(raw_dir.glob("*.mp4")))
        sc = {sl: len(list((bank_dir / sl).glob("*.mp4"))) for sl in SLOTS}
        tot = sum(sc.values())
        nm = (MULTIREGION_PROFILES.get(sku) or {}).get("name_zh", sku)
        ws.append([
            sku, nm, str(root), raw_n,
            sc["01_hook_pain"], sc["02_action_demo"], sc["03_proof_result"],
            sc["04_product_closeup"], sc["05_ending_packshot"], tot, "✅" if tot >= 300 else f"缺{300 - tot}",
        ])
        index_all.append({"sku": sku, "name_zh": nm, "e_root": str(root), "raw_videos": raw_n, "total_clips": tot, "slots": sc})

    for col in ws.columns:
        mx = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[col[0].column_letter].width = min(52, max(12, mx + 3))
    wb.save(xlsx_e)
    shutil.copy2(xlsx_e, HUB_SHARED / xlsx_e.name)
    (E_LIB_ROOT / "e_drive_shot_libraries_index.json").write_text(
        json.dumps({"updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "skus": index_all}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return xlsx_e


def _interleave_by_platform(items: list[tuple[str, dict]], cap: int) -> list[tuple[str, dict]]:
    """Round-robin interleave candidates across platforms so healthy sources are never starved behind a dead source."""
    buckets: dict[str, list[tuple[str, dict]]] = {}
    order = ["meta_adlib", "yt_global", "bili_cn", "fm_seed", "tt_aff", "bing_tt", "tt_cc", "local_exact", "local_raw", "corpus_cat"]
    for it in items:
        p = str(it[1].get("platform") or "other")
        buckets.setdefault(p, []).append(it)
    keys = [k for k in order if k in buckets] + [k for k in buckets if k not in order]
    out: list[tuple[str, dict]] = []
    idx = 0
    while len(out) < cap and keys:
        active = []
        for k in keys:
            if idx < len(buckets[k]):
                out.append(buckets[k][idx])
                active.append(k)
                if len(out) >= cap:
                    break
        keys = active
        idx += 1
    return out


def harvest_sku(
    sku: str,
    max_new_videos: int = 20,
    target_clips: int = 300,
    workers: int = 4,
    skip_yt: bool | None = None,
    target_raw_videos: int = 0,
    skip_bili: bool | None = None,
    max_attempts: int = 0,
    v2_inbox: bool = True,
    skip_cover_prefilter: bool = False,
    v2_inbox_dir_override: Path | None = None,
    candidates_override: list[dict] | None = None,
    include_local_archives: bool = False,
) -> dict:
    """Harvest multi-region raw videos for `sku` following video_factory_v2/pipeline_rules_v1.json (v1.1).

    In V2 inbox mode (`v2_inbox=True`, default):
      - Writes ONLY to `E:\\TK_Video_Factory_V2\\01_raw_inbox\\{sku}\\` with mandatory `<id>.provenance.json` sidecars.
      - ZERO local 4080 VLM verdicts & ZERO writes to legacy `shot_bank/`.
      - Persists per-candidate failure count & 7-day cooldown in `wf24b_harvest_ledger.json` (kills dead-loops).
      - Runs pre-download cover/metadata filter (`_prefilter_cover`) before fetching MP4s.
      - Switches source after `switch_source_after_consecutive_fail` (10) consecutive fails; halts source immediately
        on `stop_on` (`captcha` / `login` / `rate_limit`) with ZERO bypass.
    """
    prof = MULTIREGION_PROFILES.get(sku)
    if not prof:
        return {"ok": False, "error": f"Unknown SKU {sku}"}

    rules = load_harvest_rules()
    eff_skip_yt = (not bool(rules.get("enable_youtube", True))) if skip_yt is None else bool(skip_yt)
    eff_skip_bili = (not bool(rules.get("enable_bilibili", True))) if skip_bili is None else bool(skip_bili)
    stop_on_set = set(str(x).lower() for x in (rules.get("stop_on") or ["captcha", "login", "rate_limit"]))
    switch_after = int(rules.get("switch_source_after_consecutive_fail", 10) or 10)

    if v2_inbox:
        inbox_dir = Path(v2_inbox_dir_override) if v2_inbox_dir_override is not None else (V2_INBOX_ROOT / sku)
        inbox_dir.mkdir(parents=True, exist_ok=True)
        cover_dir = inbox_dir / "_covers"
        cover_dir.mkdir(parents=True, exist_ok=True)
        raw_dir = inbox_dir
        bank_dir = None
        ledger_p = inbox_dir / "wf24b_harvest_ledger.json"
        legacy_seen: set[str] = set()
        if v2_inbox_dir_override is None:
            legacy_root = E_LIB_ROOT / E_FOLDER_MAP.get(sku, sku)
            legacy_lp = legacy_root / "wf24b_harvest_ledger.json"
            if legacy_lp.exists():
                try:
                    legacy_seen = set(json.loads(legacy_lp.read_text(encoding="utf-8")).get("harvested_ids") or [])
                except Exception:
                    pass
    else:
        e_root, raw_dir, bank_dir = _e_sku_paths(sku)
        cover_dir = e_root / "_covers"
        ledger_p = e_root / "wf24b_harvest_ledger.json"
        legacy_seen = set()

    id_png = PRODUCTS_DIR / sku / "product_identity.png"
    ledger = json.loads(ledger_p.read_text(encoding="utf-8")) if ledger_p.exists() else {"harvested_ids": [], "failed_candidates": {}}
    if not isinstance(ledger.get("failed_candidates"), dict):
        ledger["failed_candidates"] = {}
    seen = set(ledger.get("harvested_ids") or []) | legacy_seen
    proxy = _detect_proxy()

    cur_raw = len(list(raw_dir.glob("*.mp4")))
    cur_total = sum(len(list((bank_dir / sl).glob("*.mp4"))) for sl in SLOTS) if bank_dir is not None else 0
    if target_raw_videos > 0 and cur_raw >= target_raw_videos:
        print(f"=== [SKIP DONE] {sku}: raw_videos={cur_raw} >= target_raw={target_raw_videos} ===", flush=True)
        return {
            "ok": True,
            "sku": sku,
            "v2_inbox": v2_inbox,
            "v2_inbox_dir": str(raw_dir),
            "raw_videos_archived": cur_raw,
            "videos_kept_this_run": 0,
            "clips_added_this_run": 0,
            "total_clips": cur_total,
            "used_4080_vlm": False,
        }
    mode_lbl = "V2 RAW INBOX (ZERO 4080)" if v2_inbox else "LEGACY"
    print(
        f"\n=== [WF24B {mode_lbl}] {sku} ({prof['name_zh']}) | raw={cur_raw}/{target_raw_videos or '-'} "
        f"| yt={'ON' if not eff_skip_yt else 'OFF'} bili={'ON' if not eff_skip_bili else 'OFF'} | proxy={proxy or 'direct'} ===",
        flush=True,
    )

    halted_platforms: dict[str, str] = {}
    switched_platforms: dict[str, str] = {}
    failure_reasons: dict[str, int] = {}
    cover_reject_reasons: dict[str, int] = {}
    platform_stats: dict[str, dict] = {}

    def _pstat(plat: str) -> dict:
        return platform_stats.setdefault(
            plat,
            {"candidates": 0, "covers_checked": 0, "covers_rejected": 0, "dl_ok": 0, "dl_fail": 0, "consec_fail": 0},
        )

    cands: list[dict] = []
    aff_hits: list[dict] = []
    arc_hits: list[dict] = []
    if candidates_override is not None:
        cands = list(candidates_override)
    else:
        # 1) FastMoss / Meta AdLib / Bing-TikTok seeds
        cands.extend(_collect_fastmoss_seed_candidates(sku))
        # 2) Own shop authorized TikTok affiliate videos
        aff_hits = _collect_shop_affiliate_candidates(sku, limit=max(60, max_new_videos * 2))
        cands.extend(aff_hits)
        # 3) Bilibili search (config-driven via pipeline_rules_v1.json, halts immediately on HTTP 412/rate_limit!)
        bili_qs = [] if eff_skip_bili else (prof.get("bili_queries") or [])
        if bili_qs:
            per_b = max(6, int((max_new_videos * 2) / max(1, len(bili_qs))))
            for bq in bili_qs:
                st: dict = {}
                hits = _search_bilibili_clean(bq, max_vids=per_b, status_out=st)
                if st.get("error"):
                    err = str(st["error"])
                    failure_reasons[f"search_bili_{err}"] = failure_reasons.get(f"search_bili_{err}", 0) + 1
                    if err in stop_on_set:
                        halted_platforms["bili_cn"] = f"search_{err}: {st.get('detail', '')[:120]}"
                        print(f"  [HALT bili_cn] {halted_platforms['bili_cn']} (ZERO bypass)", flush=True)
                        break
                cands.extend(hits)
        # 4) Global YouTube Shorts search (config-driven via pipeline_rules_v1.json)
        if not eff_skip_yt:
            yt_qs = list(prof.get("yt_queries") or [])[:4] if max_attempts and max_attempts <= 40 else list(prof.get("yt_queries") or [])
            per_q = max(6, int((max_new_videos * 2) / max(1, len(yt_qs))))
            for q in yt_qs:
                st = {}
                hits = _search_yt_shorts_global(q, max_vids=per_q, proxy=proxy, status_out=st)
                if st.get("error"):
                    err = str(st["error"])
                    failure_reasons[f"search_yt_{err}"] = failure_reasons.get(f"search_yt_{err}", 0) + 1
                    if err in stop_on_set:
                        halted_platforms["yt_global"] = f"search_{err}: {st.get('detail', '')[:120]}"
                        print(f"  [HALT yt_global] {halted_platforms['yt_global']} (ZERO bypass)", flush=True)
                        break
                cands.extend(hits)
        # 5) Optional local archive ingestion (disabled by default in V2 network harvest mode)
        if include_local_archives or not v2_inbox:
            arc_hits = _collect_local_archive_candidates(sku)
            cands.extend(arc_hits)

    now_ts = time.time()
    fresh: list[tuple[str, dict]] = []
    local_seen: set[str] = set()
    skipped_cooldown = 0
    for c in cands:
        plat = str(c.get("platform") or "unknown")
        eid = c["external_id"] if plat in ("local_raw", "local_exact") else f"{plat}_{c['external_id']}"
        if eid in seen or eid in local_seen:
            continue
        if _is_candidate_in_cooldown(ledger, eid, rules, now_ts=now_ts):
            skipped_cooldown += 1
            continue
        local_seen.add(eid)
        _pstat(plat)["candidates"] += 1
        fresh.append((eid, c))

    attempt_cap = max_attempts if max_attempts > 0 else max(120, max_new_videos * 6)
    batch_items = _interleave_by_platform(fresh, attempt_cap)
    print(
        f"  [CANDIDATES] fresh={len(fresh)} | skipped_cooldown={skipped_cooldown} | "
        f"wave_batch={len(batch_items)} (cap={max_new_videos} kept) | halted={list(halted_platforms.keys())}",
        flush=True,
    )

    kept_vids = 0
    clips_added = 0
    dl_fail = 0
    covers_checked = 0
    covers_passed = 0
    covers_rejected = 0
    processed_cnt = 0
    lock = threading.Lock()
    stop_flag = threading.Event()

    def _flush_ledger_locked() -> None:
        ledger["harvested_ids"] = sorted(seen)
        ledger["updated_at"] = datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S UTC+7")
        tmp_l = ledger_p.with_suffix(".json.tmp")
        tmp_l.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp_l.replace(ledger_p)

    def _process_one(item: tuple[str, dict]) -> int:
        nonlocal kept_vids, clips_added, dl_fail, covers_checked, covers_passed, covers_rejected, processed_cnt
        if stop_flag.is_set():
            return 0
        eid, c = item
        plat = str(c.get("platform") or "unknown")
        with lock:
            if plat in halted_platforms or plat in switched_platforms:
                return 0
        safe_id = re.sub(r"[^A-Za-z0-9_-]", "", eid)[:42]

        # Step A: Cover/metadata pre-filter BEFORE downloading MP4
        local_cover_path = ""
        if not skip_cover_prefilter and not c.get("local_path"):
            ok_cov, cov_reason, local_cover_path = _prefilter_cover(c, sku, proxy, cover_dir=cover_dir)
            with lock:
                covers_checked += 1
                _pstat(plat)["covers_checked"] += 1
                if not ok_cov:
                    covers_rejected += 1
                    _pstat(plat)["covers_rejected"] += 1
                    cover_reject_reasons[cov_reason] = cover_reject_reasons.get(cov_reason, 0) + 1
                    failure_reasons[cov_reason] = failure_reasons.get(cov_reason, 0) + 1
                    _record_candidate_failure(ledger, eid, plat, cov_reason, rules)
                    if cov_reason in stop_on_set:
                        halted_platforms[plat] = f"cover_{cov_reason}"
                    else:
                        ps = _pstat(plat)
                        ps["consec_fail"] += 1
                        if ps["consec_fail"] >= switch_after:
                            switched_platforms[plat] = f"switched_after_{ps['consec_fail']}_consec_fail"
                    processed_cnt += 1
                    if processed_cnt % 15 == 0:
                        _flush_ledger_locked()
                    return 0
                covers_passed += 1

        # Step B: Download candidate raw MP4
        if c.get("local_path"):
            raw_mp4 = Path(c["local_path"])
            ok_dl = raw_mp4.exists() and raw_mp4.stat().st_size >= 80_000
            dl_reason = "ok_local" if ok_dl else "local_missing"
        else:
            raw_mp4 = raw_dir / f"{safe_id}.mp4"
            ok_dl, dl_reason = _download_with_proxy_detailed(c, raw_mp4, proxy)

        if not ok_dl:
            with lock:
                dl_fail += 1
                ps = _pstat(plat)
                ps["dl_fail"] += 1
                ps["consec_fail"] += 1
                failure_reasons[dl_reason] = failure_reasons.get(dl_reason, 0) + 1
                _record_candidate_failure(ledger, eid, plat, dl_reason, rules)
                if dl_reason in stop_on_set:
                    halted_platforms[plat] = f"download_{dl_reason}"
                    print(f"  [HALT {plat}] {dl_reason} on {safe_id} (ZERO bypass)", flush=True)
                elif ps["consec_fail"] >= switch_after:
                    switched_platforms[plat] = f"switched_after_{ps['consec_fail']}_consec_fail"
                    print(f"  [SWITCH SOURCE] {plat} hit {ps['consec_fail']} consecutive fails -> switching away", flush=True)
                processed_cnt += 1
                if processed_cnt % 15 == 0:
                    _flush_ledger_locked()
            return 0

        # Download succeeded -> reset consecutive fail counter for this platform
        with lock:
            _pstat(plat)["consec_fail"] = 0

        # Step C: V2 RAW INBOX path (ZERO 4080 VLM, ZERO legacy shot_bank write!)
        if v2_inbox:
            dur_probe = wf24._probe_duration(raw_mp4)
            if dur_probe < 4.0:
                if not c.get("local_path"):
                    raw_mp4.unlink(missing_ok=True)
                with lock:
                    dl_fail += 1
                    failure_reasons["dur_under_4s"] = failure_reasons.get("dur_under_4s", 0) + 1
                    _record_candidate_failure(ledger, eid, plat, "dur_under_4s", rules)
                return 0
            prov = {
                "sku": sku,
                "external_id": str(c.get("external_id") or safe_id),
                "eid": eid,
                "platform": plat,
                "source_url": str(c.get("source_url") or c.get("video_stream_url") or ""),
                "author": str(c.get("author") or ""),
                "title": str(c.get("title") or ""),
                "cover_url": str(c.get("cover_url") or ""),
                "local_cover_path": local_cover_path,
                "mp4_path": str(raw_mp4),
                "file_size_bytes": raw_mp4.stat().st_size if raw_mp4.exists() else 0,
                "duration_sec": round(float(dur_probe), 2),
                "downloaded_at": datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S UTC+7"),
                "download_method": dl_reason,
                "visual_agent_status": "PENDING_VISUAL_AGENT_REVIEW",
                "used_4080_vlm": False,
            }
            prov_path = raw_mp4.with_suffix(".provenance.json")
            prov_path.write_text(json.dumps(prov, ensure_ascii=False, indent=2), encoding="utf-8")
            with lock:
                seen.add(eid)
                kept_vids += 1
                _pstat(plat)["dl_ok"] += 1
                processed_cnt += 1
                print(
                    f"  [V2 INBOX] {plat} | {safe_id}.mp4 ({dur_probe:.1f}s, {prov['file_size_bytes']//1024}KB) | author={prov['author'] or '-'}",
                    flush=True,
                )
                if kept_vids >= max_new_videos or (target_raw_videos > 0 and (cur_raw + kept_vids) >= target_raw_videos):
                    stop_flag.set()
                if processed_cnt % 10 == 0:
                    _flush_ledger_locked()
            return 1

        # Legacy path (only when caller explicitly passes v2_inbox=False)
        existing_hashes: set[str] = set()
        if bank_dir is not None:
            for scan_dir in [bank_dir / sl for sl in SLOTS] + [bank_dir / "_quarantined_bad_clips"]:
                if scan_dir.exists():
                    for existing_f in scan_dir.glob("*.mp4"):
                        try:
                            existing_hashes.add(clip_ledger.clip_sha256(existing_f))
                        except Exception:
                            pass
        is_aff = plat in ("tt_aff", "local_exact")
        keep, plan, reason = _screen_and_classify_per_frame_4080(raw_mp4, sku, prof, id_png, is_exact_affiliate=is_aff)
        if not keep or not plan or bank_dir is None:
            if not c.get("local_path"):
                raw_mp4.unlink(missing_ok=True)
            with lock:
                seen.add(eid)
                processed_cnt += 1
                if processed_cnt % 20 == 0:
                    _flush_ledger_locked()
            return 0
        added_here = 0
        for idx, seg in enumerate(plan, 1):
            out_mp4 = bank_dir / seg["slot"] / f"wf24b_{safe_id}_{idx:02d}.mp4"
            if out_mp4.exists():
                continue
            r = subprocess.run([
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{seg['ss']:.2f}", "-t", f"{seg['dur']:.2f}", "-i", str(raw_mp4),
                "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=30,setsar=1",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                "-an", "-movflags", "+faststart", "-map_metadata", "-1", str(out_mp4),
            ], capture_output=True, timeout=45, creationflags=_NOWIN)
            ok_qc, _ = wf24._passes_visual_qc(out_mp4) if (r.returncode == 0 and out_mp4.exists()) else (False, "enc_err")
            if ok_qc:
                added_here += 1
            else:
                out_mp4.unlink(missing_ok=True)
        with lock:
            seen.add(eid)
            if added_here > 0:
                kept_vids += 1
                clips_added += added_here
                if kept_vids >= max_new_videos:
                    stop_flag.set()
        return added_here

    with ThreadPoolExecutor(max_workers=max(1, min(6, workers))) as ex:
        futs = [ex.submit(_process_one, it) for it in batch_items]
        for fut in as_completed(futs):
            try:
                fut.result()
            except Exception:
                pass
            if stop_flag.is_set():
                break

    with lock:
        _flush_ledger_locked()

    counts = {sl: len(list((bank_dir / sl).glob("*.mp4"))) for sl in SLOTS} if bank_dir is not None else {}
    raw_cnt = len(list(raw_dir.glob("*.mp4")))
    res_obj = {
        "ok": True,
        "sku": sku,
        "v2_inbox": v2_inbox,
        "v2_inbox_dir": str(raw_dir),
        "used_4080_vlm": (not v2_inbox),
        "rules_applied": {
            "max_fail_per_candidate": rules.get("max_fail_per_candidate"),
            "fail_cooldown_days": rules.get("fail_cooldown_days"),
            "switch_source_after_consecutive_fail": switch_after,
            "stop_on": sorted(stop_on_set),
            "enable_youtube": not eff_skip_yt,
            "enable_bilibili": not eff_skip_bili,
        },
        "raw_videos_archived": raw_cnt,
        "videos_kept_this_run": kept_vids,
        "clips_added_this_run": clips_added,
        "dl_fail_this_run": dl_fail,
        "skipped_cooldown_count": skipped_cooldown,
        "covers_checked": covers_checked,
        "covers_passed": covers_passed,
        "covers_rejected": covers_rejected,
        "cover_reject_reasons": cover_reject_reasons,
        "failure_reason_distribution": failure_reasons,
        "platform_stats": platform_stats,
        "halted_platforms": halted_platforms,
        "switched_platforms": switched_platforms,
        "fresh_pool_size": len(fresh),
        "wave_batch_size": len(batch_items),
        "total_clips": sum(counts.values()),
        "bank_after": counts,
    }
    print(
        f"=== [DONE] {sku}: kept={kept_vids}, dl_fail={dl_fail}, covers={covers_passed}/{covers_checked} ok, "
        f"cooldown_skip={skipped_cooldown}, halted={halted_platforms}, switched={switched_platforms} ===",
        flush=True,
    )
    return res_obj


def main() -> int:
    ap = argparse.ArgumentParser(description="WF24B v3.0 V2-Inbox Multi-Region Harvester (Fail-Cooldown + Cover Pre-Filter + Zero 4080)")
    ap.add_argument("--skus", default="bathroom_magic_eraser_vn,volume_magic_comb_vn,nano_hair_remover_vn,pu_lotion_applicator_vn,crevice_brush_vn,peeler_stainless_y_vn")
    ap.add_argument("--max-videos", type=int, default=20, help="Max downloaded raw videos per SKU per run")
    ap.add_argument("--max-attempts", type=int, default=0, help="Max candidates attempted per SKU per run")
    ap.add_argument("--target-clips", type=int, default=350, help="Legacy target clips (unused in V2 inbox mode)")
    ap.add_argument("--target-raw-videos", type=int, default=0, help="Optional cap on total raw videos in inbox")
    ap.add_argument("--workers", type=int, default=4, help="Parallel download workers")
    ap.add_argument("--skip-yt", action="store_true", help="Force-disable YouTube search (default reads pipeline_rules_v1.json)")
    ap.add_argument("--skip-bili", action="store_true", help="Force-disable Bilibili search (default reads pipeline_rules_v1.json)")
    ap.add_argument("--legacy-shot-bank", action="store_true", help="Legacy mode (writes old shot_bank; NOT recommended)")
    args = ap.parse_args()

    results = []
    for sku in [s.strip() for s in args.skus.split(",") if s.strip()]:
        results.append(
            harvest_sku(
                sku,
                max_new_videos=args.max_videos,
                target_clips=args.target_clips,
                workers=args.workers,
                skip_yt=True if args.skip_yt else None,
                target_raw_videos=args.target_raw_videos,
                skip_bili=True if args.skip_bili else None,
                max_attempts=args.max_attempts,
                v2_inbox=not args.legacy_shot_bank,
            )
        )
    print(json.dumps({"ok": True, "results": results}, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
