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
from datetime import datetime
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
import urllib.parse
import urllib.request

import imageio_ffmpeg
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PRODUCTS_DIR = ROOT / "products"
E_LIB_ROOT = Path(r"E:\TK_Video_Asset_Center\02_Product_Shot_Libraries")
HUB_SHARED = ROOT / "tri_agent_hub" / "shared_files"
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


def _search_bilibili_clean(query: str, max_vids: int) -> list[dict]:
    """Search Bilibili directly (zero proxy, zero 403, fast local HD) — later strictly 4080-screened for zero Chinese text!"""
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
            if not vid or (dur > 0 and (dur < 8 or dur > 240)):
                continue
            url = str(d.get("url") or f"https://www.bilibili.com/video/av{vid}")
            out.append({
                "platform": "bili_cn",
                "external_id": vid,
                "source_url": url,
                "title": str(d.get("title") or "")[:90],
            })
            if len(out) >= max_vids:
                break
    except Exception:
        pass
    return out


def _search_yt_shorts_global(query: str, max_vids: int, proxy: str) -> list[dict]:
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
            if not vid or (dur > 0 and (dur < 8 or dur > 120)):
                continue
            url = d.get("url") or f"https://www.youtube.com/watch?v={vid}"
            if not str(url).startswith("http"):
                url = f"https://www.youtube.com/watch?v={vid}"
            out.append({
                "platform": "yt_global",
                "external_id": vid,
                "source_url": url,
                "title": str(d.get("title") or "")[:90],
            })
            if len(out) >= max_vids:
                break
    except Exception:
        pass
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
                    rec = {
                        "platform": "fm_seed",
                        "external_id": vid,
                        "source_url": url,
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
                        "title": str(it.get("title") or vid)[:80],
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


def _download_with_proxy(cand: dict, dest: Path, proxy: str) -> bool:
    if dest.exists() and dest.stat().st_size >= 100_000:
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp.mp4")
    src_url = str(cand.get("source_url") or "")
    stream_url = str(cand.get("video_stream_url") or "")

    # 1) Direct stream URL
    if stream_url:
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy} if proxy else {}))
            req = urllib.request.Request(stream_url, headers={"User-Agent": "Mozilla/5.0"})
            with opener.open(req, timeout=35) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f)
            if tmp.exists() and tmp.stat().st_size >= 100_000:
                tmp.replace(dest)
                return True
        except Exception:
            pass
        tmp.unlink(missing_ok=True)

    # 2) Direct yt-dlp FIRST for TikTok URLs (clean watermark-free HD MP4, zero Cloudflare 403!)
    if "tiktok.com/" in src_url:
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
            subprocess.run(cmd, capture_output=True, timeout=55, creationflags=_NOWIN)
            if dest.exists() and dest.stat().st_size >= 100_000:
                return True
        except Exception:
            pass
        # Fallback: tikwm public API
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy} if proxy else {}))
            api = "https://www.tikwm.com/api/?url=" + urllib.parse.quote(src_url, safe="")
            req = urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0"})
            with opener.open(req, timeout=20) as r:
                j = json.loads(r.read().decode("utf-8", "ignore"))
            play = ((j.get("data") or {}).get("play")) or ((j.get("data") or {}).get("hdplay")) or ""
            if play:
                if play.startswith("/"):
                    play = "https://www.tikwm.com" + play
                with opener.open(urllib.request.Request(play, headers={"User-Agent": "Mozilla/5.0"}), timeout=35) as r2, open(tmp, "wb") as f:
                    shutil.copyfileobj(r2, f)
                if tmp.exists() and tmp.stat().st_size >= 100_000:
                    tmp.replace(dest)
                    return True
        except Exception:
            pass
        tmp.unlink(missing_ok=True)
        return False

    # 3) Direct yt-dlp for Bilibili (NO proxy needed, fast CN CDN!) or YouTube/generic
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
            subprocess.run(cmd, capture_output=True, timeout=70, creationflags=_NOWIN)
            if not dest.exists():
                # Recover any `<stem>.f*.mp4` stream if yt-dlp appended format id
                for alt in dest.parent.glob(f"{dest.stem}.f*.mp4"):
                    if alt.stat().st_size >= 100_000:
                        alt.replace(dest)
                        break
                    else:
                        alt.unlink(missing_ok=True)
            return dest.exists() and dest.stat().st_size >= 100_000
        except Exception:
            return False
    return False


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


def harvest_sku(
    sku: str,
    max_new_videos: int = 20,
    target_clips: int = 300,
    workers: int = 4,
    skip_yt: bool = False,
    target_raw_videos: int = 0,
    skip_bili: bool = False,
    max_attempts: int = 0,
) -> dict:
    prof = MULTIREGION_PROFILES.get(sku)
    if not prof:
        return {"ok": False, "error": f"Unknown SKU {sku}"}
    e_root, raw_dir, bank_dir = _e_sku_paths(sku)
    id_png = PRODUCTS_DIR / sku / "product_identity.png"
    ledger_p = e_root / "wf24b_harvest_ledger.json"
    ledger = json.loads(ledger_p.read_text(encoding="utf-8")) if ledger_p.exists() else {"harvested_ids": []}
    seen = set(ledger.get("harvested_ids") or [])
    proxy = _detect_proxy()

    cur_total = sum(len(list((bank_dir / sl).glob("*.mp4"))) for sl in SLOTS)
    cur_raw = len(list(raw_dir.glob("*.mp4")))
    if target_raw_videos > 0 and cur_raw >= target_raw_videos:
        print(f"=== [SKIP DONE] {sku}: raw_videos={cur_raw} >= target_raw={target_raw_videos} ===", flush=True)
        return {"ok": True, "sku": sku, "raw_videos_archived": cur_raw, "videos_kept_this_run": 0, "clips_added_this_run": 0, "total_clips": cur_total}
    print(f"\n=== [WF24B E盘补镜] {sku} ({prof['name_zh']}) | 原片={cur_raw}/{target_raw_videos or '-'} | 切片={cur_total}/{target_clips} | proxy={proxy or 'direct'} ===", flush=True)

    # 0) First recover any orphaned `.f*.mp4` & queue unsliced local raw videos already in `00_raw_videos/`
    for alt in list(raw_dir.glob("*.f*.mp4")):
        clean_name = re.sub(r"\.f\d+\.mp4$", ".mp4", alt.name)
        target_p = raw_dir / clean_name
        if not target_p.exists() and alt.stat().st_size >= 100_000:
            alt.rename(target_p)
        else:
            alt.unlink(missing_ok=True)

    cands: list[dict] = []
    # Local already-downloaded raw videos not yet sliced into shot_bank
    existing_clip_stems = " ".join(p.name for sl in SLOTS for p in (bank_dir / sl).glob("*.mp4"))
    for local_mp4 in sorted(raw_dir.glob("*.mp4")):
        if local_mp4.stat().st_size < 100_000:
            continue
        stem = local_mp4.stem
        if f"wf24b_{stem}_" not in existing_clip_stems and stem not in seen:
            cands.append({
                "platform": "local_raw",
                "external_id": stem,
                "local_path": str(local_mp4),
                "source_url": "",
                "title": stem,
            })

    # 0.5) Exact-product FastMoss & Store A multi-region video seeds (highest visual accuracy!)
    fm_hits = _collect_fastmoss_seed_candidates(sku)
    cands.extend(fm_hits)
    # 1) Own shop authorized TikTok affiliate videos (100% exact product!)
    aff_hits = _collect_shop_affiliate_candidates(sku, limit=max(120, max_new_videos * 2))
    cands.extend(aff_hits)
    # 1A) Bilibili exact-product clean hands-on demos (optional, skip when skip_bili=True)
    bili_qs = [] if skip_bili else (prof.get("bili_queries") or [])
    if bili_qs:
        per_b = max(6, int((max_new_videos * 2) / max(1, len(bili_qs))))
        for bq in bili_qs:
            cands.extend(_search_bilibili_clean(bq, max_vids=per_b))
    # 1B) Verified local archives (01_Benchmark_Originals + Codex MAGI-2/Muse + corpus_1000.db category MP4s)
    arc_hits = _collect_local_archive_candidates(sku)
    cands.extend(arc_hits)
    # 2) Global YouTube Shorts across EN/VI/ID/TH/MY/ZH/JP/KR (optional, auto-skipped if skip_yt)
    if not skip_yt:
        per_q = max(6, int((max_new_videos * 2) / max(1, len(prof["yt_queries"]))))
        for q in prof["yt_queries"]:
            cands.extend(_search_yt_shorts_global(q, max_vids=per_q, proxy=proxy))

    # Build SHA-256 hash set of ALL existing + quarantined clips so we NEVER save duplicate clips!
    existing_hashes: set[str] = set()
    for scan_dir in [bank_dir / sl for sl in SLOTS] + [bank_dir / "_quarantined_bad_clips"]:
        if scan_dir.exists():
            for existing_f in scan_dir.glob("*.mp4"):
                try:
                    existing_hashes.add(clip_ledger.clip_sha256(existing_f))
                except Exception:
                    pass

    fresh: list[tuple[str, dict]] = []
    local_seen: set[str] = set()
    for c in cands:
        eid = c["external_id"] if c["platform"] in ("local_raw", "local_exact") else f"{c['platform']}_{c['external_id']}"
        if eid in seen or eid in local_seen:
            continue
        local_seen.add(eid)
        fresh.append((eid, c))

    attempt_cap = max_attempts if max_attempts > 0 else max(120, max_new_videos * 6)
    batch_items = fresh[:attempt_cap]
    print(f"  [CANDIDATES] aff={len(aff_hits)} | local_arc={len(arc_hits)} | total_fresh={len(fresh)} | wave_batch={len(batch_items)} (cap={max_new_videos} kept)", flush=True)

    kept_vids = 0
    clips_added = 0
    dl_fail = 0
    processed_cnt = 0
    yt_consec_fail = 0
    lock = threading.Lock()
    stop_flag = threading.Event()

    def _flush_ledger_locked() -> None:
        ledger["harvested_ids"] = sorted(seen)
        ledger["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        tmp_l = ledger_p.with_suffix(".json.tmp")
        tmp_l.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp_l.replace(ledger_p)

    def _process_one(item: tuple[str, dict]) -> int:
        nonlocal kept_vids, clips_added, dl_fail, yt_consec_fail, processed_cnt
        if stop_flag.is_set():
            return 0
        eid, c = item
        if c.get("platform") == "yt_global" and yt_consec_fail >= 5:
            return 0
        safe_id = re.sub(r"[^A-Za-z0-9_-]", "", eid)[:38]
        if c.get("local_path"):
            raw_mp4 = Path(c["local_path"])
            ok_dl = raw_mp4.exists() and raw_mp4.stat().st_size >= 80_000
        else:
            raw_mp4 = raw_dir / f"{safe_id}.mp4"
            ok_dl = _download_with_proxy(c, raw_mp4, proxy)
        if not ok_dl:
            with lock:
                dl_fail += 1
                if c.get("platform") == "yt_global":
                    yt_consec_fail += 1
            return 0
        if c.get("platform") == "yt_global":
            with lock:
                yt_consec_fail = 0
        # For short 3.4-6.9s clean single-shot clips (e.g. Codex 4s MAGI-2/Muse shots), classify single keyframe directly!
        is_aff = c.get("platform") in ("tt_aff", "local_exact")
        dur_probe = wf24._probe_duration(raw_mp4)
        if is_aff and 3.2 <= dur_probe < 7.0:
            keep, plan, reason = True, [{"ss": 0.0, "dur": round(min(4.8, dur_probe - 0.05), 2), "slot": "02_action_demo"}], "clean_short_exact_4s"
            # Let 4080 slot-classify a quick mid-frame if local VLM is up
            try:
                tmp_jpg = raw_dir / f"_tmp_{safe_id}.jpg"
                subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{dur_probe*0.45:.2f}", "-i", str(raw_mp4), "-frames:v", "1", "-vf", "scale=360:640:force_original_aspect_ratio=increase,crop=360:640", "-q:v", "4", str(tmp_jpg)], capture_output=True, timeout=10, creationflags=_NOWIN)
                if tmp_jpg.exists():
                    slicer = _get_slicer()
                    im_b64 = slicer.img_to_b64(Image.open(tmp_jpg).convert("RGB"), 480, 80)
                    tmp_jpg.unlink(missing_ok=True)
                    p_short = (
                        f"Classify this single product shot of {prof['product_match_en']} into ONE slot: "
                        "01_hook_pain (dirty/stained/old), 02_action_demo (wiping/scrubbing/foaming), "
                        "03_proof_result (sparkling clean/rinse/after), 04_product_closeup (macro texture/product closeup), "
                        "05_ending_packshot (bundle/stack/multi-pack). Return strict JSON: {\"usable\": true/false, \"slot\": \"...\", \"reason_zh\": \"...\"}"
                    )
                    with _VLM_LOCK:
                        if hasattr(slicer, "is_local_4080_vlm_up") and slicer.is_local_4080_vlm_up():
                            pr, _ = slicer.call_local_4080_vlm_json(p_short, [im_b64], timeout=30)
                            if pr.get("usable") is False:
                                keep, plan, reason = False, [], str(pr.get("reason_zh") or "unusable_4s")
                            elif str(pr.get("slot") or "") in SLOTS:
                                plan[0]["slot"] = str(pr["slot"])
                                reason = str(pr.get("reason_zh") or "4080_4s_ok")
            except Exception:
                pass
        else:
            keep, plan, reason = _screen_and_classify_per_frame_4080(raw_mp4, sku, prof, id_png, is_exact_affiliate=is_aff)
        if not keep or not plan:
            if not c.get("local_path"):
                raw_mp4.unlink(missing_ok=True)
            with lock:
                seen.add(eid)
                processed_cnt += 1
                if processed_cnt % 30 == 0:
                    _flush_ledger_locked()
            print(f"  [REJECT 4080] {safe_id}: {reason}", flush=True)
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
                "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20", "-pix_fmt", "yuv420p",
                "-an", "-movflags", "+faststart", "-map_metadata", "-1", str(out_mp4),
            ], capture_output=True, timeout=45, creationflags=_NOWIN)
            if r.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size < 60_000:
                subprocess.run([
                    FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", f"{seg['ss']:.2f}", "-t", f"{seg['dur']:.2f}", "-i", str(raw_mp4),
                    "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=30,setsar=1",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                    "-an", "-movflags", "+faststart", "-map_metadata", "-1", str(out_mp4),
                ], capture_output=True, timeout=45, creationflags=_NOWIN)
            ok_qc, _ = wf24._passes_visual_qc(out_mp4)
            if ok_qc:
                try:
                    chash = clip_ledger.clip_sha256(out_mp4)
                    with lock:
                        if chash in existing_hashes:
                            out_mp4.unlink(missing_ok=True)
                            continue
                        existing_hashes.add(chash)
                except Exception:
                    pass
                added_here += 1
            else:
                out_mp4.unlink(missing_ok=True)

        with lock:
            seen.add(eid)
            if added_here > 0:
                kept_vids += 1
                clips_added += added_here
                print(f"  [KEEP 4080 -> E盘] {safe_id} -> +{added_here} clips ({[p['slot'][:2] for p in plan]}) | raw={cur_raw + kept_vids} | {reason}", flush=True)
                hit_raw_goal = (target_raw_videos > 0 and (cur_raw + kept_vids) >= target_raw_videos)
                hit_clip_goal = (target_raw_videos <= 0 and (cur_total + clips_added) >= target_clips)
                if kept_vids >= max_new_videos or hit_raw_goal or hit_clip_goal:
                    stop_flag.set()
            else:
                if not c.get("local_path"):
                    raw_mp4.unlink(missing_ok=True)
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

    counts = {sl: len(list((bank_dir / sl).glob("*.mp4"))) for sl in SLOTS}
    raw_cnt = len(list(raw_dir.glob("*.mp4")))
    res_obj = {
        "ok": True,
        "sku": sku,
        "e_root": str(e_root),
        "raw_videos_archived": raw_cnt,
        "videos_kept_this_run": kept_vids,
        "clips_added_this_run": clips_added,
        "dl_fail_this_run": dl_fail,
        "fresh_pool_size": len(fresh),
        "wave_batch_size": len(batch_items),
        "total_clips": sum(counts.values()),
        "bank_after": counts,
    }
    print(f"=== [DONE] {sku}: +{clips_added} clips (kept={kept_vids}, dl_fail={dl_fail}, 总={sum(counts.values())}, 原片={raw_cnt}) | {counts} ===", flush=True)
    return res_obj


def main() -> int:
    ap = argparse.ArgumentParser(description="WF24B v2.0 E-Drive Multi-Region Mass Shot-Bank Builder (4080 $0 QC)")
    ap.add_argument("--skus", default="bathroom_magic_eraser_vn,oval_face_sponge_vn,laptop_stand_mini_vn,dishcloth_zero_vn,eyebrow_razor_fulltest")
    ap.add_argument("--max-videos", type=int, default=20, help="Max kept source videos per SKU per run")
    ap.add_argument("--target-clips", type=int, default=350, help="Target total clean clips per SKU on E-drive (used when --target-raw-videos=0)")
    ap.add_argument("--target-raw-videos", type=int, default=0, help="Target archived clean raw videos per SKU (e.g. 500; overrides clip cap)")
    ap.add_argument("--workers", type=int, default=4, help="Parallel download+slice workers")
    ap.add_argument("--skip-yt", action="store_true", help="Skip YouTube Shorts search (zero bot-check fast mode)")
    ap.add_argument("--skip-bili", action="store_true", help="Skip Bilibili search (focus purely on TikTok + Meta exact feeds)")
    args = ap.parse_args()

    results = []
    for sku in [s.strip() for s in args.skus.split(",") if s.strip()]:
        results.append(
            harvest_sku(
                sku,
                max_new_videos=args.max_videos,
                target_clips=args.target_clips,
                workers=args.workers,
                skip_yt=args.skip_yt,
                target_raw_videos=args.target_raw_videos,
                skip_bili=args.skip_bili,
            )
        )
    cat_xlsx = _export_master_catalog()
    print(json.dumps({"ok": True, "catalog_excel": str(cat_xlsx), "results": results}, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
