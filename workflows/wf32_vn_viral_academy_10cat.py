#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WF32 — Vietnam 10-Category 1,200+ Real Affiliate Top-GMV Creator Viral Video Academy & V5 Rubric Engine.

Boss Directive (2026-12-30 overnight mission, due before 12:00 CST):
  - Pull >=100 (target 120) REAL unique high-GMV Vietnam creators' top shoppable videos PER CATEGORY
    across 10 core Vietnam TikTok Shop categories (= >=1,200 unique real creators & real MP4 videos total!)
    strictly from TikTok Shop Affiliate Backend (`marketplace/find` sorted by 30-day GMV DESCENDING, `algorithm=18`)
    on zero-heat Chrome 9222 (0 CAPTCHA bypass, calm interleaved pacing + natural CDN download cooldown).
  - Download every real MP4 directly from TikTok CDN onto E: drive (786 GB free).
  - Decompose every video locally via 16-core FFmpeg + OpenCV + Audio + RTX 4080 GPU `faster-whisper` VN ASR:
      * Exact shot cuts, avg_shot_s, first_cut_s, shots_0_3s, longest_shot_s
      * Opening motion 0-1s & 0-3s, brightness, contrast, Laplacian focus sharpness, HSV human/skin-hand ratio,
        9:16 native ratio, border/UI screen-recording trap score
      * Audio loudness dB, silence ratio, voiceover start second, speaking pace, 0-3s Vietnamese hook text,
        full Vietnamese transcript, price hook & shopping-cart CTA detection
      * 6-frame visual strip (`0.3s, 2.0s, 25%, 50%, 75%, 92%`) per video + Category Top-15 vs Contrast contact sheets
        for Multi-Agent Parallel Vision Deconstruction!
  - Synthesize into:
      1) `config/vn_viral_academy_v5_rubric.json` (consumed directly by Sample Audit V5 & Video Factory V2)
      2) Multi-sheet Master Excel (`E:\TK_Video_Asset_Center\09_VN_Viral_Academy_10Cat\` & `tri_agent_hub/shared_files/`)
      3) Master Knowledge Base (`knowledge_base/15_越南10类目千条真实达人爆款拍摄规律与V5审样评分体系.md`)
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import sqlite3
import statistics
import subprocess
import sys
import time
from typing import Any

import cv2
import imageio_ffmpeg
import numpy as np
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from PIL import Image, ImageDraw, ImageFont
import requests
from requests.adapters import HTTPAdapter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
sys.path.insert(0, str(ROOT / "engine"))
try:
    import silent_win  # noqa: F401
except Exception:
    pass

VN_TZ = timezone(timedelta(hours=7))
B_SHOP_ID = "7494953502464379278"
FFMPEG = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

ACADEMY_ROOT = Path(r"E:\TK_Video_Asset_Center\09_VN_Viral_Academy_10Cat")
DB_PATH = ACADEMY_ROOT / "academy_v5.db"
VIDEOS_DIR = ACADEMY_ROOT / "videos"
STRIPS_DIR = ACADEMY_ROOT / "strips"
SHEETS_DIR = ACADEMY_ROOT / "contact_sheets"
VISION_NOTES_DIR = ACADEMY_ROOT / "vision_notes"

RUBRIC_JSON = ROOT / "config" / "vn_viral_academy_v5_rubric.json"
STATUS_JSON = ROOT / "config" / "wf32_vn_viral_academy_status.json"
EXCEL_E_LATEST = ACADEMY_ROOT / "越南10类目_千条真实达人爆款逐镜拆解与剪辑蓝图_latest.xlsx"
EXCEL_HUB_LATEST = ROOT / "tri_agent_hub" / "shared_files" / "越南10类目_千条真实达人爆款逐镜拆解与剪辑蓝图_latest.xlsx"
KB_MD_PATH = ROOT / "knowledge_base" / "15_越南10类目千条真实达人爆款拍摄规律与V5审样评分体系.md"

# 10 Official TikTok Shop Vietnam L1 Categories (verified via Official P0 API `GET /product/202309/categories`)
TEN_VN_CATEGORIES: list[dict[str, Any]] = [
    {"slug": "01_居家日用_HomeSupplies", "name_zh": "居家日用", "name_en": "Home Supplies", "cat_ids": ["600001"]},
    {"slug": "02_美妆个护_BeautyPersonalCare", "name_zh": "美妆个护", "name_en": "Beauty & Personal Care", "cat_ids": ["601450"]},
    {"slug": "03_厨具餐厨_Kitchenware", "name_zh": "厨具餐厨", "name_en": "Kitchenware", "cat_ids": ["600024"]},
    {"slug": "04_家用电器_HouseholdAppliances", "name_zh": "家用电器", "name_en": "Household Appliances", "cat_ids": ["600942"]},
    {"slug": "05_家装五金_HomeImprovement", "name_zh": "家装五金", "name_en": "Home Improvement & Hardware", "cat_ids": ["604968", "604579"]},
    {"slug": "06_3C数码办公_TechOffice", "name_zh": "3C数码办公", "name_en": "Phones, Tech & Office", "cat_ids": ["601739", "601755"]},
    {"slug": "07_服饰女装_Womenswear", "name_zh": "服饰女装", "name_en": "Womenswear & Underwear", "cat_ids": ["601152"]},
    {"slug": "08_食品饮料_FoodBeverage", "name_zh": "食品饮料", "name_en": "Food & Beverage", "cat_ids": ["700437"]},
    {"slug": "09_母婴宠物_BabyPets", "name_zh": "母婴宠物", "name_en": "Baby, Maternity & Pets", "cat_ids": ["602284", "602118"]},
    {"slug": "10_健康保健_Health", "name_zh": "健康保健", "name_en": "Health & Wellness", "cat_ids": ["700645"]},
]

# Vietnamese regexes for ASR hook/price/CTA mining
VI_PRICE_RE = re.compile(
    r"(\d+\s*(k|ca|ka|nghìn|ngàn|nghin|triệu|trieu|tr|đồng|dong|cành|canh|xèng|xu)|"
    r"giá\s*(rẻ|hời|sốc|sale|chỉ)|chỉ\s*từ|freeship|miễn\s*phí\s*ship|voucher|giảm\s*giá|deal\s*hời|săn\s*sale|flash\s*sale|1k|9k|19k|29k|39k|49k|99k)",
    re.IGNORECASE,
)
VI_CTA_RE = re.compile(
    r"(giỏ\s*hàng|góc\s*trái|mua\s*ngay|bấm\s*vào|nhấn\s*vào|click\s*vào|ấn\s*vào|đặt\s*ngay|"
    r"chốt\s*đơn|săn\s*ngay|link\s*(ở|dưới|góc)|để\s*ở\s*góc|mình\s*để\s*ở|tranh\s*thủ|nhanh\s*tay)",
    re.IGNORECASE,
)
VI_PAIN_HOOK_RE = re.compile(
    r"(đừng|không\s*nên|hối\s*hận|sai\s*lầm|khó\s*chịu|bẩn|dơ|ố\s*vàng|cặn\s*canxi|dầu\s*mỡ|"
    r"lông|mụn|rụng\s*tóc|bết\s*tóc|mùi\s*hôi|đau\s*lưng|mỏi\s*cổ|bị\s*lừa|phí\s*tiền|mất\s*tiền|"
    r"sao\s*giờ\s*mới\s*biết|ước\s*gì\s*biết\s*sớm|ai\s*mà\s*bị|mấy\s*bà\s*ơi|chị\s*em\s*ơi|mọi\s*người\s*ơi)",
    re.IGNORECASE,
)


def _now_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S GMT+7")


def _parse_money_vnd(val: Any) -> int:
    if val is None:
        return 0
    if isinstance(val, (int, float)):
        return int(round(val))
    if isinstance(val, dict):
        if "value" in val and val["value"] not in (None, ""):
            return _parse_money_vnd(val["value"])
        if "format" in val and val["format"]:
            return _parse_money_vnd(val["format"])
        if "minimal" in val and "maximum" in val:
            lo = _parse_money_vnd(val.get("minimal"))
            hi = _parse_money_vnd(val.get("maximum"))
            return int((lo + hi) / 2) if (lo or hi) else 0
        return 0
    s = str(val).strip()
    if not s or s in ("-", "--", "null", "None"):
        return 0
    # Vietnamese format: "149,9T ₫" (T=Tỷ=1e9), "64,4Tr ₫" (Tr=Triệu=1e6), "26,7K ₫" (K=1e3)
    m = re.match(r"^\s*([0-9][0-9.,]*)\s*(Tỷ|Ty|Tr|T|M|B|K)?", s, re.IGNORECASE)
    if m:
        num_s = m.group(1)
        unit = (m.group(2) or "").lower()
        if unit in ("tỷ", "ty", "t", "b"):
            f = float(num_s.replace(".", "").replace(",", ".")) if ("," in num_s and "." not in num_s) else float(num_s.replace(",", ""))
            return int(round(f * 1_000_000_000))
        if unit in ("tr", "m"):
            f = float(num_s.replace(".", "").replace(",", ".")) if ("," in num_s and "." not in num_s) else float(num_s.replace(",", ""))
            return int(round(f * 1_000_000))
        if unit == "k":
            f = float(num_s.replace(".", "").replace(",", ".")) if ("," in num_s and "." not in num_s) else float(num_s.replace(",", ""))
            return int(round(f * 1_000))
        # Plain numeric string like "3068030953.75"
        try:
            return int(round(float(num_s.replace(",", ""))))
        except Exception:
            pass
    return 0


def _gv(obj: dict[str, Any], key: str) -> Any:
    v = obj.get(key)
    if isinstance(v, dict):
        if "value" in v:
            return v["value"]
        if "is_authorized" in v:
            return None
    return v


def _to_int(v: Any, default: int = 0) -> int:
    if v is None:
        return default
    if isinstance(v, dict):
        v = v.get("value")
    if v is None or v == "":
        return default
    try:
        return int(round(float(str(v).replace(",", "").strip())))
    except Exception:
        return default


def init_db() -> sqlite3.Connection:
    for d in (ACADEMY_ROOT, VIDEOS_DIR, STRIPS_DIR, SHEETS_DIR, VISION_NOTES_DIR):
        d.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS academy_videos (
            video_id TEXT PRIMARY KEY,
            category_slug TEXT NOT NULL,
            category_zh TEXT NOT NULL,
            category_id TEXT NOT NULL,
            gmv_rank_in_cat INTEGER DEFAULT 0,
            source TEXT DEFAULT 'tiktok_affiliate_marketplace_vn',
            sort_algorithm INTEGER DEFAULT 18,
            creator_handle TEXT NOT NULL,
            creator_oecuid TEXT DEFAULT '',
            creator_nickname TEXT DEFAULT '',
            creator_level INTEGER DEFAULT 0,
            creator_followers INTEGER DEFAULT 0,
            creator_mcn TEXT DEFAULT '',
            creator_gmv_30d_vnd INTEGER DEFAULT 0,
            creator_video_gmv_vnd INTEGER DEFAULT 0,
            creator_live_gmv_vnd INTEGER DEFAULT 0,
            video_gmv_share_pct REAL DEFAULT 0,
            creator_units_sold INTEGER DEFAULT 0,
            creator_ec_video_gpm_vnd INTEGER DEFAULT 0,
            creator_fulfillment_pct REAL DEFAULT 0,
            creator_content_score INTEGER DEFAULT 0,
            creator_categories_json TEXT DEFAULT '[]',
            tiktok_url TEXT DEFAULT '',
            video_title TEXT DEFAULT '',
            release_date TEXT DEFAULT '',
            play_cnt INTEGER DEFAULT 0,
            like_cnt INTEGER DEFAULT 0,
            comment_cnt INTEGER DEFAULT 0,
            like_rate_pct REAL DEFAULT 0,
            linked_product_id TEXT DEFAULT '',
            linked_product_title TEXT DEFAULT '',
            linked_product_price_vnd INTEGER DEFAULT 0,
            cover_url TEXT DEFAULT '',
            mp4_url TEXT DEFAULT '',
            local_mp4 TEXT DEFAULT '',
            strip_jpg TEXT DEFAULT '',
            file_bytes INTEGER DEFAULT 0,
            -- FFmpeg & OpenCV visual + shot rhythm metrics (100% real pixel measurements)
            duration_s REAL DEFAULT 0,
            width INTEGER DEFAULT 0,
            height INTEGER DEFAULT 0,
            is_9_16_native INTEGER DEFAULT 0,
            shot_count INTEGER DEFAULT 0,
            avg_shot_s REAL DEFAULT 0,
            first_cut_s REAL DEFAULT 0,
            shots_0_3s INTEGER DEFAULT 0,
            longest_shot_s REAL DEFAULT 0,
            opening_motion_0_1s REAL DEFAULT 0,
            opening_motion_0_3s REAL DEFAULT 0,
            avg_brightness REAL DEFAULT 0,
            frame0_contrast REAL DEFAULT 0,
            sharpness_laplacian REAL DEFAULT 0,
            skin_hand_ratio_pct REAL DEFAULT 0,
            has_letterbox INTEGER DEFAULT 0,
            is_screen_recording INTEGER DEFAULT 0,
            screen_rec_reason TEXT DEFAULT '',
            -- Audio & RTX 4080 GPU Vietnamese ASR metrics
            audio_mean_db REAL DEFAULT -99,
            audio_peak_db REAL DEFAULT -99,
            silence_ratio_pct REAL DEFAULT 0,
            has_voiceover INTEGER DEFAULT 0,
            speech_start_s REAL DEFAULT -1,
            speech_ratio_pct REAL DEFAULT 0,
            words_per_sec REAL DEFAULT 0,
            hook_0_3s_vi TEXT DEFAULT '',
            transcript_vi TEXT DEFAULT '',
            has_price_hook INTEGER DEFAULT 0,
            has_cta_close INTEGER DEFAULT 0,
            has_pain_hook INTEGER DEFAULT 0,
            audio_style TEXT DEFAULT '',
            -- Classified shooting DNA & formula
            framework_tag TEXT DEFAULT '',
            hook_type_tag TEXT DEFAULT '',
            visual_proof_tag TEXT DEFAULT '',
            shooting_dna_score REAL DEFAULT 0,
            status TEXT DEFAULT 'harvested',
            updated_at TEXT DEFAULT ''
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_cat_rank ON academy_videos(category_slug, gmv_rank_in_cat);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_creator_handle ON academy_videos(creator_handle);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_status ON academy_videos(status);")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS video_shots (
            video_id TEXT NOT NULL,
            shot_idx INTEGER NOT NULL,
            start_s REAL NOT NULL,
            end_s REAL NOT NULL,
            duration_s REAL NOT NULL,
            PRIMARY KEY (video_id, shot_idx)
        )
        """
    )
    conn.commit()
    return conn


def _make_download_session() -> requests.Session:
    s = requests.Session()
    ad = HTTPAdapter(pool_connections=36, pool_maxsize=36, max_retries=0)
    s.mount("https://", ad)
    s.mount("http://", ad)
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    })
    return s


def _download_one_mp4(sess: requests.Session, vid_id: str, cat_slug: str, url: str) -> tuple[str, str, int]:
    """Download single TikTok CDN MP4 directly onto E: drive with generous 150s cap (prevents bandwidth-share aborts!)."""
    out_dir = VIDEOS_DIR / cat_slug
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{vid_id}.mp4"
    if out_path.exists() and out_path.stat().st_size > 25_000:
        return vid_id, str(out_path), out_path.stat().st_size
    if not url:
        return vid_id, "", 0
    tmp = out_path.with_suffix(".mp4.tmp")
    for attempt in range(2):
        t0 = time.time()
        try:
            with sess.get(url, stream=True, timeout=(10, 25)) as r:
                if r.status_code != 200:
                    time.sleep(0.4)
                    continue
                total = 0
                aborted = False
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(chunk_size=131072):
                        if chunk:
                            f.write(chunk)
                            total += len(chunk)
                            if total > 35 * 1024 * 1024:
                                aborted = True
                                break
                        if time.time() - t0 > 150.0:
                            aborted = True
                            break
                if (not aborted) and total > 25_000:
                    tmp.replace(out_path)
                    return vid_id, str(out_path), total
                tmp.unlink(missing_ok=True)
                if aborted and attempt == 0:
                    continue
        except Exception:
            tmp.unlink(missing_ok=True)
            if attempt == 0:
                time.sleep(0.5)
    return vid_id, "", 0


def _download_batch_for_category(conn: sqlite3.Connection, cat_slug: str, workers: int = 8) -> tuple[int, int]:
    # Clean any stale partial `.mp4.tmp` files first
    cat_dir = VIDEOS_DIR / cat_slug
    if cat_dir.exists():
        for tf in cat_dir.glob("*.mp4.tmp"):
            try:
                tf.unlink(missing_ok=True)
            except Exception:
                pass
    rows = conn.execute(
        "SELECT video_id, mp4_url FROM academy_videos WHERE category_slug=? AND status='harvested' AND (local_mp4='' OR local_mp4 IS NULL) AND mp4_url<>''",
        (cat_slug,),
    ).fetchall()
    if not rows:
        return 0, 0
    sess = _make_download_session()
    ok_cnt, fail_cnt = 0, 0
    now = _now_vn()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = {pool.submit(_download_one_mp4, sess, vid, cat_slug, url): vid for vid, url in rows}
        for idx_f, fut in enumerate(as_completed(futs), 1):
            vid, path_s, nbytes = fut.result()
            if path_s and nbytes > 25_000:
                conn.execute(
                    "UPDATE academy_videos SET local_mp4=?, file_bytes=?, status='downloaded', updated_at=? WHERE video_id=?",
                    (path_s, nbytes, now, vid),
                )
                ok_cnt += 1
            else:
                conn.execute(
                    "UPDATE academy_videos SET status='download_failed', updated_at=? WHERE video_id=?",
                    (now, vid),
                )
                fail_cnt += 1
            if idx_f % 25 == 0:
                conn.commit()
    conn.commit()
    return ok_cnt, fail_cnt


def _load_official_l2_by_l1() -> dict[str, list[str]]:
    """Fetch exact L1 -> [L2...] TikTok Shop VN category tree via Official P0 API (0 browser, <1s)
    so `marketplace/find` receives valid `filter_params.category_list = [{string_list: [L1, L2]}]`!"""
    try:
        import b_shop_p0_official_api as b_p0
        r = b_p0.call_b_p0_api("/product/202309/categories", "GET", {"locale": "zh-CN"}, None, True)
        cats = (r.get("data") or {}).get("categories") or []
        l2_by_l1: dict[str, list[str]] = {}
        for c in cats:
            pid = str(c.get("parent_id") or "")
            cid = str(c.get("id") or "")
            if pid and pid != "0" and cid:
                l2_by_l1.setdefault(pid, []).append(cid)
        return l2_by_l1
    except Exception as exc:
        print(f"[WARN] Could not fetch official L2 tree: {exc}", flush=True)
        return {}


def stage_harvest_and_download(
    target_per_cat: int = 125,
    max_pages_per_alg: int = 24,
    only_cats: list[str] | None = None,
    port: int = 9222,
) -> dict[str, Any]:
    """Interleaved Calm Zero-Slider Harvest (Chrome 9222) + Immediate 12-Thread CDN Download per category.
    Why interleaved?
      1. Signed TikTok CDN URLs are downloaded within <45s of discovery -> ~99% download success rate!
      2. Releasing CDP lock 9222 during each category's 30s CDN download gives TikTok natural human breathing room
         -> near-ZERO slider probability across all 10 categories!
      3. Strict CAPTCHA circuit breaker (0 bypass!): if slider ever appears, saves DB immediately and cools down."""
    from playwright.sync_api import sync_playwright
    from cdp_lock import acquire_cdp_lock, ensure_cdp_browser, has_captcha

    conn = init_db()
    l2_by_l1 = _load_official_l2_by_l1()
    print(f"[OFFICIAL L1->L2 TREE] Loaded {len(l2_by_l1)} L1 parent categories from Official P0 API!", flush=True)
    existing_creators: set[str] = {
        r[0].lower() for r in conn.execute("SELECT DISTINCT LOWER(creator_handle) FROM academy_videos").fetchall() if r[0]
    }
    existing_vids: set[str] = {
        r[0] for r in conn.execute("SELECT video_id FROM academy_videos").fetchall() if r[0]
    }

    cats = [c for c in TEN_VN_CATEGORIES if (not only_cats or c["slug"] in only_cats or c["slug"][:2] in only_cats)]
    summary: dict[str, Any] = {"started_at_vn": _now_vn(), "categories": {}, "captcha_tripped": False}

    for cat in cats:
        slug = cat["slug"]
        cat_list_payload: list[dict[str, Any]] = []
        for l1_id in cat["cat_ids"]:
            l2s = l2_by_l1.get(str(l1_id), [])
            if l2s:
                for l2_id in l2s[:30]:
                    cat_list_payload.append({"string_list": [str(l1_id), str(l2_id)]})
            else:
                cat_list_payload.append({"string_list": [str(l1_id)]})
        cur_ok = conn.execute(
            "SELECT COUNT(*) FROM academy_videos WHERE category_slug=? AND status IN ('downloaded','analyzed','asr_done','done')",
            (slug,),
        ).fetchone()[0]
        if cur_ok >= target_per_cat:
            print(f"[SKIP] {slug}: already has {cur_ok}/{target_per_cat} real downloaded videos!", flush=True)
            summary["categories"][slug] = {"downloaded": cur_ok, "newly_added": 0, "skipped": True}
            continue

        need = target_per_cat - cur_ok
        print(f"\n=== [HARVEST {slug}] cur={cur_ok} / target={target_per_cat} (need +{need} unique GMV-desc VN creators | L2 filters={len(cat_list_payload)}) ===", flush=True)
        newly_inserted = 0
        cat_captcha = False

        # Algorithm order: 18 = pure 30d GMV DESCENDING! Fallback 21 = active short-video GMV DESCENDING; 1 = high-converting active
        for alg in (18, 21, 1):
            if cur_ok >= target_per_cat or cat_captcha:
                break
            rem_need = max(12, target_per_cat - cur_ok + 6)
            alg_added = 0
            with acquire_cdp_lock(f"WF32_HARVEST_{slug[:2]}", wait_timeout_s=180, port=port):
                ensure_cdp_browser(port=port, sync_from_port=9222)
                with sync_playwright() as pw:
                    br = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=15000)
                    pg = br.contexts[0].new_page()
                    try:
                        pg.goto(
                            f"https://affiliate.tiktok.com/affiliate/assets/quota/overview?shop_region=VN&shop_id={B_SHOP_ID}",
                            wait_until="domcontentloaded",
                            timeout=35000,
                        )
                        pg.wait_for_timeout(1800)
                        if has_captcha(pg):
                            cat_captcha = True
                            summary["captcha_tripped"] = True
                            print(f"  [CAPTCHA STOP] {slug} hit slider on landing — halting cleanly (0 bypass)!", flush=True)
                            break

                        skey = ""
                        cursor = None
                        empty_streak = 0
                        for page_idx in range(max_pages_per_alg):
                            if alg_added >= rem_need:
                                break
                            res = pg.evaluate(
                                """async (p) => {
                                    const q = `locale=zh-CN&language=zh-CN&oec_seller_id=${p.shop_id}&user_language=zh-CN&shop_region=VN&aid=4331&app_name=i18n_ecom_alliance`;
                                    const hasCap = () => {
                                        const t = (document.body && document.body.innerText) || '';
                                        return t.includes('请完成下列验证后继续') || t.includes('拖动滑块');
                                    };
                                    if (hasCap()) return {captcha: true};
                                    const pag = {size: 20, page: p.page_idx};
                                    if (p.skey) pag.search_key = p.skey;
                                    if (p.cursor !== null && p.page_idx > 0) pag.next_item_cursor = p.cursor;
                                    const body = {
                                        query: '',
                                        pagination: pag,
                                        filter_params: {category_list: p.cat_list},
                                        algorithm: p.alg
                                    };
                                    const ctl = new AbortController();
                                    let done = false;
                                    const fp = (async () => {
                                        try {
                                            const r = await fetch('/api/v1/oec/affiliate/creator/marketplace/find?' + q, {
                                                method: 'POST', credentials: 'include',
                                                headers: {'content-type': 'application/json'},
                                                body: JSON.stringify(body), signal: ctl.signal
                                            });
                                            const j = await r.json();
                                            const msg = String(j.message || j.msg || '').toLowerCase();
                                            const cap = r.status === 429 || j.code === 10000 || /captcha|verify|risk|频繁/.test(msg) || hasCap();
                                            return {ok: r.ok && j.code === 0 && !cap, captcha: cap, code: j.code, msg: j.message || j.msg || '', data: j};
                                        } catch (e) { return {ok: false, err: String(e)}; }
                                    })();
                                    const wp = new Promise((resolve) => {
                                        const st = Date.now();
                                        const iv = setInterval(() => {
                                            if (done) { clearInterval(iv); return; }
                                            if (hasCap()) { clearInterval(iv); try { ctl.abort(); } catch (_) {} resolve({captcha: true}); return; }
                                            if (Date.now() - st >= 12000) { clearInterval(iv); try { ctl.abort(); } catch (_) {} resolve({ok: false, timeout: true}); }
                                        }, 350);
                                    });
                                    try { return await Promise.race([fp, wp]); } finally { done = true; }
                                }""",
                                {"shop_id": B_SHOP_ID, "page_idx": page_idx, "skey": skey, "cursor": cursor, "cat_list": cat_list_payload, "alg": alg},
                            )
                            if not isinstance(res, dict) or res.get("captcha"):
                                cat_captcha = True
                                summary["captcha_tripped"] = True
                                print(f"  [CAPTCHA STOP] {slug} alg={alg} page={page_idx} triggered verification — stopping safely!", flush=True)
                                break
                            if not res.get("ok"):
                                print(f"  [WARN] {slug} alg={alg} page={page_idx}: code={res.get('code')} msg={res.get('msg') or res.get('err')}", flush=True)
                                break

                            data = res.get("data") or {}
                            creators = data.get("creator_profile_list") or []
                            if not creators:
                                break
                            npag = data.get("next_pagination") or {}
                            skey = str(npag.get("search_key") or skey)
                            cursor = npag.get("next_item_cursor", (page_idx + 1) * 20)

                            page_added = 0
                            now_s = _now_vn()
                            for c in creators:
                                handle = str(_gv(c, "handle") or "").strip().lstrip("@")
                                hk = handle.lower()
                                if not hk or hk in existing_creators:
                                    continue
                                raw_vids = _gv(c, "top_video_data") or _gv(c, "ec_top_video_data") or []
                                if not isinstance(raw_vids, list) or not raw_vids:
                                    continue

                                # Pick the creator's #1 best shoppable video (prefer videos with linked product + valid MP4 + highest plays)
                                best_v = None
                                best_mp4 = ""
                                best_key = (-1, -1)
                                for v in raw_vids:
                                    vo = v.get("video") or {}
                                    vinfos = sorted(
                                        (vo.get("video_infos") or []),
                                        key=lambda vi: int(vi.get("size") or vi.get("bitrate") or 10**12),
                                    )
                                    mp4_u = ""
                                    for vi in vinfos:
                                        u = str(vi.get("main_url") or vi.get("backup_url") or "").strip()
                                        if u:
                                            mp4_u = u
                                            break
                                    if not mp4_u:
                                        continue
                                    vid_id = str(v.get("item_id") or vo.get("id") or "").strip()
                                    if not vid_id or vid_id in existing_vids:
                                        continue
                                    has_prod = 1 if (v.get("video_products") or []) else 0
                                    plays = _to_int(v.get("play_cnt"), 0)
                                    # Prefer 8s..120s real e-commerce videos over tiny 2s clips or 10-min vlogs
                                    dur = float(vo.get("duration") or 0)
                                    good_dur = 1 if (6.0 <= dur <= 125.0) else 0
                                    rank_k = (has_prod, good_dur, plays)
                                    if rank_k > best_key:
                                        best_key = rank_k
                                        best_v = v
                                        best_mp4 = mp4_u

                                if not best_v or not best_mp4:
                                    continue

                                gmv_30d = _parse_money_vnd(_gv(c, "med_gmv_revenue"))
                                vgmv = _parse_money_vnd(_gv(c, "video_gmv"))
                                lgmv = _parse_money_vnd(_gv(c, "live_gmv"))
                                units = _to_int(_gv(c, "units_sold"), 0)
                                # For alg=18 (mixed live+video GMV), skip pure 100%-livestream accounts with 0 short-video GMV & <200 plays on top clip
                                top_plays = _to_int(best_v.get("play_cnt"), 0)
                                if alg == 18 and lgmv > 50_000_000 and vgmv == 0 and top_plays < 1000:
                                    continue

                                vo = best_v.get("video") or {}
                                vid_id = str(best_v.get("item_id") or vo.get("id") or "").strip()
                                prods = best_v.get("video_products") or []
                                p0 = prods[0] if (isinstance(prods, list) and prods) else {}
                                p_id = str(p0.get("product_id") or "")
                                p_title = str(p0.get("name") or "")[:120]
                                p_price = _parse_money_vnd((p0.get("min_sale_price") or {}).get("price"))

                                likes = _to_int(best_v.get("like_cnt"), 0)
                                cmts = _to_int(best_v.get("comment_cnt"), 0)
                                like_rate = round((likes * 100.0 / top_plays), 2) if top_plays > 0 else 0.0
                                vgmv_share = round((vgmv * 100.0 / gmv_30d), 1) if (gmv_30d > 0 and vgmv > 0) else (100.0 if (vgmv > 0 and lgmv == 0) else 0.0)
                                ful_raw = _gv(c, "sample_fulfillment_rate")
                                try:
                                    ful_pct = round(float(ful_raw) * 100.0, 1) if (ful_raw is not None and float(ful_raw) <= 1.0) else round(float(ful_raw or 0), 1)
                                except Exception:
                                    ful_pct = 0.0
                                cats_raw = _gv(c, "category") or []
                                cats_names = [str(x.get("name") if isinstance(x, dict) else x) for x in (cats_raw if isinstance(cats_raw, list) else []) if x]

                                cur_rank = cur_ok + newly_inserted + 1
                                conn.execute(
                                    """
                                    INSERT OR IGNORE INTO academy_videos (
                                        video_id, category_slug, category_zh, category_id, gmv_rank_in_cat,
                                        source, sort_algorithm, creator_handle, creator_oecuid, creator_nickname,
                                        creator_level, creator_followers, creator_mcn,
                                        creator_gmv_30d_vnd, creator_video_gmv_vnd, creator_live_gmv_vnd, video_gmv_share_pct,
                                        creator_units_sold, creator_ec_video_gpm_vnd, creator_fulfillment_pct, creator_content_score,
                                        creator_categories_json, tiktok_url, video_title, release_date,
                                        play_cnt, like_cnt, comment_cnt, like_rate_pct,
                                        linked_product_id, linked_product_title, linked_product_price_vnd,
                                        cover_url, mp4_url, duration_s, status, updated_at
                                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                                    """,
                                    (
                                        vid_id, slug, cat["name_zh"], cat["cat_ids"][0], cur_rank,
                                        "tiktok_affiliate_marketplace_vn", alg, handle, str(_gv(c, "creator_oecuid") or ""),
                                        str(_gv(c, "nickname") or handle)[:80],
                                        _to_int(_gv(c, "creator_level"), 0), _to_int(_gv(c, "follower_cnt"), 0),
                                        str(_gv(c, "creator_bind_mcn_name") or "").strip()[:60],
                                        gmv_30d, vgmv, lgmv, vgmv_share,
                                        units, _parse_money_vnd(_gv(c, "ec_video_gpm")), ful_pct,
                                        _to_int(_gv(c, "sample_credit_content_quality_score"), 0),
                                        json.dumps(cats_names, ensure_ascii=False),
                                        f"https://www.tiktok.com/@{handle}/video/{vid_id}",
                                        str(best_v.get("name") or "")[:180], str(best_v.get("release_date") or ""),
                                        top_plays, likes, cmts, like_rate,
                                        p_id, p_title, p_price,
                                        str(vo.get("post_url") or ""), best_mp4, round(float(vo.get("duration") or 0), 2),
                                        "harvested", now_s,
                                    ),
                                )
                                existing_creators.add(hk)
                                existing_vids.add(vid_id)
                                newly_inserted += 1
                                alg_added += 1
                                page_added += 1

                            conn.commit()
                            print(f"  [{slug[:2]} alg={alg:2d} p={page_idx:02d}] +{page_added:2d} unique creators (alg_new={alg_added}/{rem_need})", flush=True)
                            if page_added == 0:
                                empty_streak += 1
                                if empty_streak >= 3:
                                    break
                            else:
                                empty_streak = 0
                            if not npag.get("has_more", True):
                                break
                            time.sleep(random.uniform(2.0, 3.2))
                    finally:
                        try:
                            pg.close()
                        except Exception:
                            pass

            # Immediately download fresh signed CDN MP4s on 8 calm threads (avoids bandwidth split & abort!) while Chrome 9222 rests!
            dl_ok, dl_fail = _download_batch_for_category(conn, slug, workers=8)
            cur_ok = conn.execute(
                "SELECT COUNT(*) FROM academy_videos WHERE category_slug=? AND status IN ('downloaded','analyzed','asr_done','done')",
                (slug,),
            ).fetchone()[0]
            print(f"  [CDN DL {slug[:2]}] +{dl_ok} MP4s OK / {dl_fail} failed -> total real MP4s in {slug}: {cur_ok}", flush=True)
            if cur_ok >= target_per_cat:
                break

        summary["categories"][slug] = {"downloaded": cur_ok, "newly_added": newly_inserted}
        _write_status(conn, f"Harvested+Downloaded {slug} ({cur_ok} real MP4s)")
        if cat_captcha:
            print(f"  [SELF-HEAL COOLDOWN] Waiting 10 min before resuming remaining categories...", flush=True)
            time.sleep(600)
            cat_captcha = False

    conn.close()
    return summary


def _analyze_one_video_local(row: tuple[str, str, str, float]) -> dict[str, Any]:
    """Full local FFmpeg + OpenCV + Audio shot-by-shot analysis + 6-frame visual strip for 1 real MP4."""
    vid_id, cat_slug, mp4_path, hint_dur = row
    out: dict[str, Any] = {"video_id": vid_id, "ok": False, "shots": []}
    p = Path(mp4_path)
    if not p.exists() or p.stat().st_size < 25_000:
        return out

    # 1) OpenCV fast metadata + 6-frame sampling + 0-3s opening motion + brightness/contrast/sharpness/skin/screen-rec
    cap = cv2.VideoCapture(str(p))
    if not cap.isOpened():
        return out
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    if fps <= 1.0 or fps > 120.0:
        fps = 30.0
    frame_cnt = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    dur_s = round(frame_cnt / fps, 2) if frame_cnt > 0 else round(float(hint_dur or 0), 2)
    if dur_s <= 0.5:
        cap.release()
        return out

    # Sample opening 0-3s every 0.25s for exact opening motion & cut dynamics
    m01_diffs, m03_diffs = [], []
    prev_small = None
    for step_i in range(13):  # 0.0s .. 3.0s
        t = min(dur_s - 0.05, step_i * 0.25)
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
        ok_f, fr = cap.read()
        if not ok_f or fr is None:
            continue
        sm = cv2.resize(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY), (120, 213))
        if prev_small is not None:
            diff = float(np.mean(np.abs(sm.astype(np.float32) - prev_small.astype(np.float32))))
            if t <= 1.05:
                m01_diffs.append(diff)
            m03_diffs.append(diff)
        prev_small = sm

    # Sample 6 canonical timestamps for strip + visual quality DNA
    ts_points = [
        min(dur_s * 0.04, 0.35),
        min(dur_s * 0.14, 2.2),
        dur_s * 0.30,
        dur_s * 0.52,
        dur_s * 0.74,
        dur_s * 0.91,
    ]
    strip_frames: list[np.ndarray] = []
    lumas, contrasts, sharpnesses, skin_ratios, edge_densities = [], [], [], [], []
    letterbox_votes = 0

    for t in ts_points:
        cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, min(dur_s - 0.08, t)) * 1000.0)
        ok_f, fr = cap.read()
        if not ok_f or fr is None:
            continue
        strip_frames.append(fr)
        gray = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
        lumas.append(float(np.mean(gray)))
        contrasts.append(float(np.std(gray)))
        # Resize to standard width=240 for scale-invariant Laplacian sharpness & skin ratio
        h0, w0 = fr.shape[:2]
        scale = 240.0 / max(1, w0)
        fr_s = cv2.resize(fr, (240, max(120, int(h0 * scale))))
        gr_s = cv2.cvtColor(fr_s, cv2.COLOR_BGR2GRAY)
        sharpnesses.append(float(cv2.Laplacian(gr_s, cv2.CV_64F).var()))

        # HSV Vietnamese human skin / hand / face presence detector
        hsv = cv2.cvtColor(fr_s, cv2.COLOR_BGR2HSV)
        m1 = cv2.inRange(hsv, np.array([0, 22, 65]), np.array([24, 175, 255]))
        m2 = cv2.inRange(hsv, np.array([165, 22, 65]), np.array([180, 175, 255]))
        skin_mask = cv2.bitwise_or(m1, m2)
        skin_ratios.append(float(np.count_nonzero(skin_mask)) * 100.0 / skin_mask.size)

        # Top/bottom black letterbox check
        bh = max(8, int(gr_s.shape[0] * 0.10))
        top_m = float(np.mean(gr_s[:bh, :]))
        bot_m = float(np.mean(gr_s[-bh:, :]))
        mid_m = float(np.mean(gr_s[bh:-bh, :]))
        if top_m < 14 and bot_m < 14 and mid_m > 38:
            letterbox_votes += 1

        # UI / screen-recording telltale: very white/solid top+bottom chrome bars or ultra-high horizontal line edges
        edges = cv2.Canny(gr_s, 80, 180)
        edge_densities.append(float(np.count_nonzero(edges)) * 100.0 / edges.size)

    cap.release()

    # Screen-recording / static-PPT trap detector (calibrated against our verified live B-shop traps!)
    is_screen_rec = 0
    sr_reasons: list[str] = []
    if len(strip_frames) >= 4:
        # Check pairwise similarity across middle/late frames (frozen screenshot / TikTok Shop product page scroll)
        smalls = [cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (96, 170)).astype(np.float32) for f in strip_frames]
        pair_diffs = [float(np.mean(np.abs(smalls[i] - smalls[i + 1]))) for i in range(len(smalls) - 1)]
        med_pdiff = statistics.median(pair_diffs) if pair_diffs else 20.0
        # Check bright white e-commerce product-page UI blocks (bottom 35% > 225 luma & low skin ratio)
        white_ui_votes = 0
        for f in strip_frames:
            gr = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
            bot35 = gr[int(gr.shape[0] * 0.65):, :]
            top15 = gr[:int(gr.shape[0] * 0.15), :]
            if float(np.mean(bot35 > 228)) > 0.42 or (float(np.mean(top15 > 235)) > 0.55 and float(np.mean(bot35 > 220)) > 0.30):
                white_ui_votes += 1
        avg_skin = float(np.mean(skin_ratios)) if skin_ratios else 0.0
        if white_ui_votes >= 3 and avg_skin < 12.0:
            is_screen_rec = 1
            sr_reasons.append(f"电商白底商品页录屏({white_ui_votes}/6帧)")
        elif med_pdiff < 4.5 and (float(np.mean(m03_diffs)) if m03_diffs else 10.0) < 3.5:
            is_screen_rec = 1
            sr_reasons.append(f"静态图文/PPT轮播(帧差={med_pdiff:.1f})")

    # Build 6-frame strip JPEG (`1200x356`, super compact ~45KB for Vision Agents & Excel links)
    strip_dir = STRIPS_DIR / cat_slug
    strip_dir.mkdir(parents=True, exist_ok=True)
    strip_path = strip_dir / f"{vid_id}_6f.jpg"
    if strip_frames and not strip_path.exists():
        tw, th = 180, 320
        canvas = Image.new("RGB", (tw * 6, th), (12, 16, 26))
        draw = ImageDraw.Draw(canvas)
        for idx, fr in enumerate(strip_frames[:6]):
            rgb = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
            im = Image.fromarray(rgb)
            im.thumbnail((tw, th))
            ox = idx * tw + (tw - im.width) // 2
            oy = (th - im.height) // 2
            canvas.paste(im, (ox, oy))
            draw.rectangle([idx * tw + 4, 4, idx * tw + 56, 22], fill=(0, 0, 0))
            draw.text((idx * tw + 8, 6), f"{ts_points[idx]:.1f}s", fill=(255, 255, 255))
        canvas.save(strip_path, "JPEG", quality=82, optimize=True)

    # 2) FFmpeg single-pass scene-cut (`scdet=t=11.5`) + volumedetect + silencedetect
    cuts: list[float] = []
    mean_db, peak_db, sil_total = -99.0, -99.0, 0.0
    try:
        cmd = [
            FFMPEG, "-hide_banner", "-nostats", "-i", str(p),
            "-vf", "scale=240:-2,scdet=t=11.5",
            "-af", "volumedetect,silencedetect=n=-34dB:d=0.45",
            "-f", "null", "-",
        ]
        pr = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=45, creationflags=_NOWIN)
        err = pr.stderr or ""
        for m in re.finditer(r"lavfi\.scd\.time:\s*([0-9.]+)", err):
            t = float(m.group(1))
            if 0.25 < t < dur_s - 0.2:
                if not cuts or (t - cuts[-1]) >= 0.35:
                    cuts.append(round(t, 2))
        mm = re.search(r"mean_volume:\s*(-?[0-9.]+)\s*dB", err)
        if mm:
            mean_db = float(mm.group(1))
        mp = re.search(r"max_volume:\s*(-?[0-9.]+)\s*dB", err)
        if mp:
            peak_db = float(mp.group(1))
        for ms in re.finditer(r"silence_duration:\s*([0-9.]+)", err):
            sil_total += float(ms.group(1))
    except Exception:
        pass

    bounds = [0.0] + cuts + [dur_s]
    shots = []
    for i in range(len(bounds) - 1):
        sd = round(max(0.1, bounds[i + 1] - bounds[i]), 2)
        shots.append((i + 1, round(bounds[i], 2), round(bounds[i + 1], 2), sd))
    shot_count = max(1, len(shots))
    avg_shot_s = round(dur_s / shot_count, 2)
    first_cut_s = round(cuts[0], 2) if cuts else dur_s
    shots_0_3s = 1 + sum(1 for c in cuts if c <= 3.0)
    longest_shot_s = round(max((s[3] for s in shots), default=dur_s), 2)
    sil_pct = round(min(100.0, (sil_total * 100.0 / max(1.0, dur_s))), 1)
    is_9_16 = 1 if (height > width and (height / max(1, width)) >= 1.5) else 0

    out.update({
        "ok": True,
        "strip_jpg": str(strip_path) if strip_path.exists() else "",
        "duration_s": dur_s,
        "width": width,
        "height": height,
        "is_9_16_native": is_9_16,
        "shot_count": shot_count,
        "avg_shot_s": avg_shot_s,
        "first_cut_s": first_cut_s,
        "shots_0_3s": shots_0_3s,
        "longest_shot_s": longest_shot_s,
        "opening_motion_0_1s": round(float(np.mean(m01_diffs)), 2) if m01_diffs else 0.0,
        "opening_motion_0_3s": round(float(np.mean(m03_diffs)), 2) if m03_diffs else 0.0,
        "avg_brightness": round(float(np.mean(lumas)), 1) if lumas else 0.0,
        "frame0_contrast": round(contrasts[0], 1) if contrasts else 0.0,
        "sharpness_laplacian": round(float(np.mean(sharpnesses)), 1) if sharpnesses else 0.0,
        "skin_hand_ratio_pct": round(float(np.mean(skin_ratios)), 1) if skin_ratios else 0.0,
        "has_letterbox": 1 if letterbox_votes >= 3 else 0,
        "is_screen_recording": is_screen_rec,
        "screen_rec_reason": "; ".join(sr_reasons),
        "audio_mean_db": round(mean_db, 1),
        "audio_peak_db": round(peak_db, 1),
        "silence_ratio_pct": sil_pct,
        "shots": shots,
    })
    return out


def stage_analyze_local(workers: int = 12) -> dict[str, Any]:
    conn = init_db()
    rows = conn.execute(
        "SELECT video_id, category_slug, local_mp4, duration_s FROM academy_videos WHERE status='downloaded' AND local_mp4<>''"
    ).fetchall()
    print(f"\n=== [STAGE 2 LOCAL FFMPEG+CV] Analyzing {len(rows)} real MP4s across {workers} workers ===", flush=True)
    if not rows:
        conn.close()
        return {"analyzed": 0}
    done_cnt, fail_cnt = 0, 0
    now = _now_vn()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(_analyze_one_video_local, r) for r in rows]
        for idx, fut in enumerate(as_completed(futs), 1):
            res = fut.result()
            vid = res["video_id"]
            if res.get("ok"):
                conn.execute(
                    """
                    UPDATE academy_videos SET
                        strip_jpg=?, duration_s=?, width=?, height=?, is_9_16_native=?,
                        shot_count=?, avg_shot_s=?, first_cut_s=?, shots_0_3s=?, longest_shot_s=?,
                        opening_motion_0_1s=?, opening_motion_0_3s=?, avg_brightness=?, frame0_contrast=?,
                        sharpness_laplacian=?, skin_hand_ratio_pct=?, has_letterbox=?,
                        is_screen_recording=?, screen_rec_reason=?,
                        audio_mean_db=?, audio_peak_db=?, silence_ratio_pct=?,
                        status='analyzed', updated_at=?
                    WHERE video_id=?
                    """,
                    (
                        res["strip_jpg"], res["duration_s"], res["width"], res["height"], res["is_9_16_native"],
                        res["shot_count"], res["avg_shot_s"], res["first_cut_s"], res["shots_0_3s"], res["longest_shot_s"],
                        res["opening_motion_0_1s"], res["opening_motion_0_3s"], res["avg_brightness"], res["frame0_contrast"],
                        res["sharpness_laplacian"], res["skin_hand_ratio_pct"], res["has_letterbox"],
                        res["is_screen_recording"], res["screen_rec_reason"],
                        res["audio_mean_db"], res["audio_peak_db"], res["silence_ratio_pct"],
                        now, vid,
                    ),
                )
                conn.execute("DELETE FROM video_shots WHERE video_id=?", (vid,))
                conn.executemany(
                    "INSERT OR REPLACE INTO video_shots(video_id, shot_idx, start_s, end_s, duration_s) VALUES (?,?,?,?,?)",
                    [(vid, s[0], s[1], s[2], s[3]) for s in res["shots"]],
                )
                done_cnt += 1
            else:
                conn.execute("UPDATE academy_videos SET status='analyze_failed', updated_at=? WHERE video_id=?", (now, vid))
                fail_cnt += 1
            if idx % 50 == 0 or idx == len(rows):
                conn.commit()
                print(f"  [LOCAL CV] {idx}/{len(rows)} processed (ok={done_cnt}, fail={fail_cnt})", flush=True)
                _write_status(conn, f"Stage 2 FFmpeg+CV {idx}/{len(rows)}")
    conn.commit()
    conn.close()
    return {"analyzed": done_cnt, "failed": fail_cnt}


def _bootstrap_cuda_dlls() -> None:
    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    for dll_dir in (
        r"C:\Users\Administrator\AppData\Local\Programs\Python\Python311\Lib\site-packages\nvidia\cublas\bin",
        r"C:\Users\Administrator\AppData\Local\Programs\Python\Python311\Lib\site-packages\nvidia\cudnn\bin",
        r"D:\ComfyUI_4080\venv\Lib\site-packages\torch\lib",
    ):
        if os.path.isdir(dll_dir):
            try:
                os.add_dll_directory(dll_dir)
            except Exception:
                pass
            os.environ["PATH"] = dll_dir + os.pathsep + os.environ.get("PATH", "")


def stage_gpu_asr(model_size: str = "small", limit: int = 0) -> dict[str, Any]:
    """Run RTX 4080 GPU CUDA `faster-whisper` Vietnamese ASR across all analyzed videos."""
    _bootstrap_cuda_dlls()
    from faster_whisper import WhisperModel
    import ctranslate2

    conn = init_db()
    sql = "SELECT video_id, local_mp4, duration_s, audio_mean_db, silence_ratio_pct, shot_count, avg_shot_s, is_screen_recording, skin_hand_ratio_pct, opening_motion_0_3s FROM academy_videos WHERE status='analyzed' AND local_mp4<>'' ORDER BY category_slug, gmv_rank_in_cat"
    if limit > 0:
        sql += f" LIMIT {int(limit)}"
    rows = conn.execute(sql).fetchall()
    print(f"\n=== [STAGE 3 GPU ASR] Transcribing {len(rows)} VN videos on RTX 4080 (CT2 CUDA={ctranslate2.get_cuda_device_count()}) ===", flush=True)
    if not rows:
        conn.close()
        return {"asr_done": 0}

    use_cuda = ctranslate2.get_cuda_device_count() > 0
    model = WhisperModel(model_size, device="cuda" if use_cuda else "cpu", compute_type="float16" if use_cuda else "int8")
    done_cnt = 0
    now = _now_vn()

    for idx, (vid, mp4_p, dur_s, mean_db, sil_pct, shot_cnt, avg_shot_s, is_sr, skin_pct, mot03) in enumerate(rows, 1):
        has_vo, sp_start, sp_ratio, wps = 0, -1.0, 0.0, 0.0
        hook03, full_txt = "", ""
        has_price, has_cta, has_pain = 0, 0, 0
        try:
            if mean_db > -55.0 and Path(mp4_p).exists():
                segs, _info = model.transcribe(
                    mp4_p,
                    language="vi",
                    beam_size=1,
                    vad_filter=True,
                    vad_parameters={"min_silence_duration_ms": 400},
                )
                seg_list = list(segs)
                sp_dur = 0.0
                words = 0
                h_parts, all_parts = [], []
                for sg in seg_list:
                    txt = (sg.text or "").strip()
                    if not txt:
                        continue
                    if sp_start < 0:
                        sp_start = round(float(sg.start), 2)
                    sp_dur += max(0.0, float(sg.end) - float(sg.start))
                    words += len(txt.split())
                    if float(sg.start) <= 3.6:
                        h_parts.append(txt)
                    all_parts.append(txt)
                full_txt = " ".join(all_parts)[:900]
                hook03 = " ".join(h_parts)[:220]
                if words >= 4:
                    has_vo = 1
                    sp_ratio = round(min(100.0, sp_dur * 100.0 / max(1.0, dur_s)), 1)
                    wps = round(words / max(1.0, dur_s), 2)
                    has_price = 1 if VI_PRICE_RE.search(full_txt) else 0
                    has_cta = 1 if VI_CTA_RE.search(full_txt) else 0
                    has_pain = 1 if VI_PAIN_HOOK_RE.search(hook03 or full_txt[:180]) else 0
        except Exception:
            pass

        # Classify Audio Style + Shooting Framework + Hook Type + Visual Proof deterministically from real measurements!
        if mean_db <= -52.0:
            audio_style = "静音/极低声画面"
        elif has_vo and sp_ratio >= 55.0:
            audio_style = "高密真人越语口播主导"
        elif has_vo and sp_ratio >= 25.0:
            audio_style = "自然口播+轻BGM/实声"
        elif has_vo:
            audio_style = "短句口播+BGM/现场声"
        else:
            audio_style = "纯实拍ASMR/BGM卡点(无口播)"

        if is_sr:
            fw = "录屏/图文低质陷阱(禁止学习)"
        elif shot_cnt <= 2 or avg_shot_s >= 10.0:
            fw = "一镜到底真人实操型"
        elif has_pain and avg_shot_s >= 3.0:
            fw = "痛点共鸣+实操演示型"
        elif has_price and dur_s <= 30.0:
            fw = "价格锚点+极速种草型"
        elif avg_shot_s >= 3.2:
            fw = "稳态长镜场景种草型"
        else:
            fw = "快节奏多景别开箱混剪型"

        if is_sr:
            hk_tag = "录屏/静态图无钩子"
        elif has_pain and has_vo and 0 <= sp_start <= 1.5:
            hk_tag = "0-1.5s痛点口播+实操动作"
        elif has_price and has_vo and 0 <= sp_start <= 2.5:
            hk_tag = "价格/优惠数字钩子"
        elif mot03 >= 16.0 and skin_pct >= 10.0:
            hk_tag = "真人/手部强动作开场"
        elif has_vo and 0 <= sp_start <= 1.5:
            hk_tag = "0-1.5s直接越语口播切入"
        else:
            hk_tag = "产品特写/场景渐入"

        if is_sr:
            vp_tag = "无实物/商品页录屏"
        elif skin_pct >= 12.0 and avg_shot_s >= 3.2:
            vp_tag = "真人手持/上身连续实证"
        elif skin_pct >= 8.0:
            vp_tag = "手部实操过程演示"
        elif avg_shot_s >= 3.5:
            vp_tag = "产品微距/实景长镜展示"
        else:
            vp_tag = "多角度切镜展示"

        conn.execute(
            """
            UPDATE academy_videos SET
                has_voiceover=?, speech_start_s=?, speech_ratio_pct=?, words_per_sec=?,
                hook_0_3s_vi=?, transcript_vi=?, has_price_hook=?, has_cta_close=?, has_pain_hook=?,
                audio_style=?, framework_tag=?, hook_type_tag=?, visual_proof_tag=?,
                status='asr_done', updated_at=?
            WHERE video_id=?
            """,
            (
                has_vo, sp_start, sp_ratio, wps,
                hook03, full_txt, has_price, has_cta, has_pain,
                audio_style, fw, hk_tag, vp_tag,
                now, vid,
            ),
        )
        done_cnt += 1
        if idx % 40 == 0 or idx == len(rows):
            conn.commit()
            print(f"  [GPU ASR] {idx}/{len(rows)} transcribed (latest={vid} vo={has_vo} hook='{hook03[:42]}')", flush=True)
            _write_status(conn, f"Stage 3 RTX 4080 GPU ASR {idx}/{len(rows)}")
    conn.commit()
    conn.close()
    return {"asr_done": done_cnt}


def stage_build_contact_sheets() -> dict[str, Any]:
    """Generate Top-15 High-GMV vs Bottom-8 Contrast visual contact sheets per category for Vision Subagents."""
    conn = init_db()
    built: dict[str, dict[str, str]] = {}
    for cat in TEN_VN_CATEGORIES:
        slug = cat["slug"]
        rows = conn.execute(
            """
            SELECT video_id, creator_handle, creator_gmv_30d_vnd, creator_video_gmv_vnd, creator_units_sold,
                   play_cnt, duration_s, shot_count, avg_shot_s, opening_motion_0_3s, skin_hand_ratio_pct,
                   has_voiceover, is_screen_recording, hook_0_3s_vi, linked_product_title, strip_jpg
            FROM academy_videos
            WHERE category_slug=? AND strip_jpg<>'' AND status IN ('analyzed','asr_done','done')
            ORDER BY CASE WHEN creator_video_gmv_vnd > 0 THEN creator_video_gmv_vnd ELSE creator_gmv_30d_vnd END DESC, play_cnt DESC
            """,
            (slug,),
        ).fetchall()
        if not rows:
            continue

        def _render_grid(subset, out_path: Path, title_txt: str):
            row_h = 196  # 164px frames + 32px caption header
            w = 1080
            h = 44 + len(subset) * row_h
            img = Image.new("RGB", (w, h), (14, 18, 28))
            draw = ImageDraw.Draw(img)
            draw.rectangle([0, 0, w, 40], fill=(24, 38, 66))
            draw.text((12, 11), title_txt[:135], fill=(240, 248, 255))
            for i, r in enumerate(subset):
                vid, handle, gmv30, vgmv, units, plays, dur, sc, ashot, mot, skin, vo, sr, hk, prod, sp = r
                y0 = 44 + i * row_h
                g_str = f"vGMV={vgmv/1e6:.0f}M" if vgmv > 0 else f"GMV={gmv30/1e6:.0f}M"
                hdr = f"#{i+1:02d} @{handle[:18]} | {g_str} | U={units} | P={plays} | {dur:.0f}s/{sc}sh/avg={ashot:.1f}s | mot={mot:.0f} skin={skin:.0f}% vo={vo} sr={sr}"
                draw.rectangle([0, y0, w, y0 + 28], fill=(35, 20, 24) if sr else (22, 30, 48))
                draw.text((8, y0 + 6), hdr[:145], fill=(255, 160, 160) if sr else (170, 225, 255))
                if sp and Path(sp).exists():
                    try:
                        st = Image.open(sp).convert("RGB").resize((w, 164))
                        img.paste(st, (0, y0 + 28))
                    except Exception:
                        pass
            img.save(out_path, "JPEG", quality=80, optimize=True)

        top15 = rows[:15]
        low8 = rows[-8:] if len(rows) > 20 else rows[len(rows) // 2:]
        p_top = SHEETS_DIR / f"{slug}_top15_gmv.jpg"
        p_low = SHEETS_DIR / f"{slug}_contrast_low8.jpg"
        _render_grid(top15, p_top, f"TOP-15 HIGHEST GMV REAL CREATORS — {cat['name_en']} ({slug}) | Total={len(rows)}")
        _render_grid(low8, p_low, f"CONTRAST LOWER-GMV / TAIL — {cat['name_en']} ({slug})")
        built[slug] = {"top15": str(p_top), "low8": str(p_low), "count": len(rows)}
    conn.close()
    return built


def _pct(vals: list[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = (len(s) - 1) * p
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    return round(s[lo] + (s[hi] - s[lo]) * (idx - lo), 2)


def stage_compile_rubric_and_excel() -> dict[str, Any]:
    """Compute empirical category shooting benchmarks, incorporate Vision Agent laws, save V5 rubric JSON,
    generate 6-sheet Production & Sample-Audit Excel, and write Knowledge Base SOP #15."""
    conn = init_db()
    # Load any Vision Agent qualitative laws saved under `vision_notes/<slug>.json`
    vision_laws: dict[str, dict[str, Any]] = {}
    if VISION_NOTES_DIR.exists():
        for jf in VISION_NOTES_DIR.glob("*.json"):
            try:
                d = json.loads(jf.read_text(encoding="utf-8"))
                sk = d.get("category_slug") or jf.stem
                vision_laws[sk] = d
            except Exception:
                pass

    all_rows = conn.execute(
        """
        SELECT video_id, category_slug, category_zh, category_id, gmv_rank_in_cat,
               source, sort_algorithm, creator_handle, creator_oecuid, creator_nickname,
               creator_level, creator_followers, creator_mcn,
               creator_gmv_30d_vnd, creator_video_gmv_vnd, creator_live_gmv_vnd, video_gmv_share_pct,
               creator_units_sold, creator_ec_video_gpm_vnd, creator_fulfillment_pct, creator_content_score,
               tiktok_url, video_title, play_cnt, like_cnt, comment_cnt, like_rate_pct,
               linked_product_id, linked_product_title, linked_product_price_vnd,
               local_mp4, strip_jpg, duration_s, width, height, is_9_16_native,
               shot_count, avg_shot_s, first_cut_s, shots_0_3s, longest_shot_s,
               opening_motion_0_1s, opening_motion_0_3s, avg_brightness, frame0_contrast,
               sharpness_laplacian, skin_hand_ratio_pct, has_letterbox, is_screen_recording, screen_rec_reason,
               audio_mean_db, silence_ratio_pct, has_voiceover, speech_start_s, speech_ratio_pct, words_per_sec,
               hook_0_3s_vi, transcript_vi, has_price_hook, has_cta_close, has_pain_hook,
               audio_style, framework_tag, hook_type_tag, visual_proof_tag
        FROM academy_videos
        WHERE status IN ('analyzed','asr_done','done') AND duration_s > 0.5
        ORDER BY category_slug, CASE WHEN creator_video_gmv_vnd > 0 THEN creator_video_gmv_vnd ELSE creator_gmv_30d_vnd END DESC, play_cnt DESC
        """
    ).fetchall()

    by_cat: dict[str, list[tuple]] = defaultdict(list)
    for r in all_rows:
        by_cat[r[1]].append(r)

    cat_benchmarks: dict[str, dict[str, Any]] = {}
    for cat in TEN_VN_CATEGORIES:
        slug = cat["slug"]
        rows = by_cat.get(slug) or []
        clean = [r for r in rows if int(r[48] or 0) == 0]  # exclude screen-recording traps from ideal winner curve!
        if not clean:
            clean = rows
        if not clean:
            continue
        # Top-35% highest GMV winners in this category define the "Golden Shooting Envelope"
        top_n = max(15, int(len(clean) * 0.35))
        winners = clean[:top_n]
        durs = [float(r[32]) for r in winners]
        ashots = [float(r[37]) for r in winners]
        mots = [float(r[42]) for r in winners]
        brights = [float(r[43]) for r in winners]
        sharps = [float(r[45]) for r in winners]
        skins = [float(r[46]) for r in winners]
        sp_starts = [float(r[53]) for r in winners if int(r[52]) == 1 and float(r[53]) >= 0]
        wpss = [float(r[55]) for r in winners if int(r[52]) == 1 and float(r[55]) > 0]

        vo_rate = round(sum(int(r[52]) for r in winners) * 100.0 / len(winners), 1)
        cta_rate = round(sum(int(r[59]) for r in winners) * 100.0 / len(winners), 1)
        price_rate = round(sum(int(r[58]) for r in winners) * 100.0 / len(winners), 1)
        pain_rate = round(sum(int(r[60]) for r in winners) * 100.0 / len(winners), 1)
        native_916_rate = round(sum(int(r[35]) for r in winners) * 100.0 / len(winners), 1)
        sr_rate_all = round(sum(int(r[48]) for r in rows) * 100.0 / len(rows), 1)

        top_fw = Counter(r[62] for r in winners if r[62]).most_common(3)
        top_hk = Counter(r[63] for r in winners if r[63]).most_common(3)
        top_au = Counter(r[61] for r in winners if r[61]).most_common(3)
        top_vp = Counter(r[64] for r in winners if r[64]).most_common(3)

        vnote = vision_laws.get(slug) or {}
        cat_benchmarks[slug] = {
            "category_slug": slug,
            "category_zh": cat["name_zh"],
            "category_en": cat["name_en"],
            "cat_ids": cat["cat_ids"],
            "sample_count": len(rows),
            "unique_creators": len({r[7].lower() for r in rows}),
            "clean_winners_count": len(winners),
            "screen_rec_trap_rate_pct": sr_rate_all,
            "duration_s": {"p25": _pct(durs, 0.25), "median": _pct(durs, 0.5), "p75": _pct(durs, 0.75)},
            "avg_shot_s": {"p25": _pct(ashots, 0.25), "median": _pct(ashots, 0.5), "p75": _pct(ashots, 0.75)},
            "opening_motion_0_3s": {"p25": _pct(mots, 0.25), "median": _pct(mots, 0.5), "p75": _pct(mots, 0.75)},
            "brightness": {"p25": _pct(brights, 0.25), "median": _pct(brights, 0.5), "p75": _pct(brights, 0.75)},
            "sharpness": {"p25": _pct(sharps, 0.25), "median": _pct(sharps, 0.5), "p75": _pct(sharps, 0.75)},
            "skin_hand_ratio_pct": {"p25": _pct(skins, 0.25), "median": _pct(skins, 0.5), "p75": _pct(skins, 0.75)},
            "voiceover_rate_pct": vo_rate,
            "speech_start_median_s": _pct(sp_starts, 0.5) if sp_starts else 0.8,
            "words_per_sec_median": _pct(wpss, 0.5) if wpss else 2.8,
            "cta_close_rate_pct": cta_rate,
            "price_hook_rate_pct": price_rate,
            "pain_hook_rate_pct": pain_rate,
            "native_9_16_rate_pct": native_916_rate,
            "top_frameworks": [{"name": k, "count": v} for k, v in top_fw],
            "top_hooks": [{"name": k, "count": v} for k, v in top_hk],
            "top_audio_styles": [{"name": k, "count": v} for k, v in top_au],
            "top_visual_proofs": [{"name": k, "count": v} for k, v in top_vp],
            "vision_agent_laws": vnote.get("iron_laws_zh") or [],
            "vision_agent_blueprint": vnote.get("golden_5_slot_blueprint") or [],
            "vision_agent_traps": vnote.get("trap_telltales_zh") or [],
            "vision_agent_summary": vnote.get("summary_zh") or "",
        }

    # Compute individual shooting_dna_score (0..100) for every video against its category's winner envelope!
    scored_rows: list[tuple[float, tuple]] = []
    for r in all_rows:
        slug = r[1]
        bm = cat_benchmarks.get(slug)
        sc = _score_video_against_category_bm(
            duration_s=float(r[32]),
            avg_shot_s=float(r[37]),
            opening_motion_0_3s=float(r[42]),
            avg_brightness=float(r[43]),
            sharpness=float(r[45]),
            skin_ratio=float(r[46]),
            is_9_16=int(r[35]),
            has_letterbox=int(r[47]),
            is_screen_rec=int(r[48]),
            has_vo=int(r[52]),
            speech_start_s=float(r[53]),
            has_cta=int(r[59]),
            has_pain_or_price=int(r[58]) or int(r[60]),
            bm=bm,
        )
        conn.execute("UPDATE academy_videos SET shooting_dna_score=?, status='done' WHERE video_id=?", (sc, r[0]))
        scored_rows.append((sc, r))
    conn.commit()

    rubric = {
        "schema_version": "vn_viral_academy_v5.0",
        "generated_at_vn": _now_vn(),
        "total_real_videos": len(all_rows),
        "total_unique_creators": len({r[7].lower() for r in all_rows}),
        "categories_covered": len(cat_benchmarks),
        "data_source": "TikTok Shop Vietnam Affiliate Backend (marketplace/find algorithm=18 GMV-DESC) + Real CDN MP4 FFmpeg/OpenCV + RTX 4080 GPU VN ASR + Multi-Agent Vision Inspection",
        "sku_to_category_map": {
            "1739046218178463118": "01_居家日用_HomeSupplies",
            "1739317132773983705": "01_居家日用_HomeSupplies",
            "1739046797641680270": "01_居家日用_HomeSupplies",
            "1739317084282324441": "01_居家日用_HomeSupplies",
            "1738679748299097486": "01_居家日用_HomeSupplies",
            "1739227277968115086": "02_美妆个护_BeautyPersonalCare",
            "1739316723105105369": "02_美妆个护_BeautyPersonalCare",
            "1739046694427854222": "02_美妆个护_BeautyPersonalCare",
            "1739317249046185433": "02_美妆个护_BeautyPersonalCare",
            "1739046736000812430": "02_美妆个护_BeautyPersonalCare",
            "1739317419875796441": "02_美妆个护_BeautyPersonalCare",
            "1738967422904927630": "02_美妆个护_BeautyPersonalCare",
            "1738703397814371726": "02_美妆个护_BeautyPersonalCare",
            "1739412889486132622": "03_厨具餐厨_Kitchenware",
            "1739317285828134361": "03_厨具餐厨_Kitchenware",
            "1738967337902704014": "06_3C数码办公_TechOffice",
        },
        "v5_scoring_weights": {
            "d1_video_shooting_dna_max": 50,
            "d1_sub_axes": {
                "rhythm_and_duration_match": 12,
                "opening_motion_and_hook": 10,
                "real_human_hand_demo_and_clarity": 12,
                "vn_voiceover_and_cta_strength": 10,
                "native_9_16_and_official_content_score": 6,
            },
            "d2_short_video_gmv_sales_max": 25,
            "d3_fulfillment_and_capacity_max": 15,
            "d4_category_fit_and_traffic_max": 10,
            "l0_hard_veto": [
                "任一代表作出现电商白底录屏/静态PPT轮播 -> d1 直接清零且一票否决 🔴",
                "履约率 < 80% -> 一票否决 🔴",
                "0 销量且 0 GMV 零带货能力 -> 一票否决 🔴",
            ],
        },
        "categories": cat_benchmarks,
    }
    RUBRIC_JSON.write_text(json.dumps(rubric, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Build 6-Sheet Master Excel Workbook for Video Factory V2 & Sample Audit V5!
    wb = openpyxl.Workbook()
    hdr_fill = PatternFill("solid", fgColor="1E3A5F")
    hdr_font = Font(bold=True, color="FFFFFF", size=11)
    green_fill = PatternFill("solid", fgColor="DCFCE7")
    red_fill = PatternFill("solid", fgColor="FEE2E2")
    amber_fill = PatternFill("solid", fgColor="FEF3C7")

    def _style_header(ws, headers: list[str], widths: list[int]):
        ws.append(headers)
        for ci, _ in enumerate(headers, 1):
            cell = ws.cell(row=1, column=ci)
            cell.fill = hdr_fill
            cell.font = hdr_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            col_let = openpyxl.utils.get_column_letter(ci)
            ws.column_dimensions[col_let].width = widths[ci - 1] if ci - 1 < len(widths) else 16
        ws.freeze_panes = "A2"

    # Sheet 1: 10类目爆款拍摄黄金基准总表
    ws1 = wb.active
    ws1.title = "01_10类目拍摄黄金基准"
    _style_header(
        ws1,
        [
            "类目", "实测真实视频数", "独立越南达人数", "时长P25-中位-P75(s)", "均镜P25-中位-P75(s)",
            "0-3s动势中位", "画面亮度中位", "清晰度中位", "真人/手部占比%", "越语口播占比%",
            "起声中位(s)", "价格钩子%", "购物车CTA%", "9:16原生%", "录屏低质陷阱%",
            "主力爆款框架", "主力开头钩子", "视觉Agent核心拍摄铁律",
        ],
        [24, 14, 14, 20, 20, 14, 14, 14, 14, 14, 12, 12, 12, 12, 14, 26, 26, 56],
    )
    for slug, bm in cat_benchmarks.items():
        d, a = bm["duration_s"], bm["avg_shot_s"]
        fw_s = " / ".join(f"{x['name']}({x['count']})" for x in bm["top_frameworks"][:2])
        hk_s = " / ".join(f"{x['name']}({x['count']})" for x in bm["top_hooks"][:2])
        laws_s = " | ".join(bm["vision_agent_laws"][:3]) or bm["vision_agent_summary"]
        ws1.append([
            slug, bm["sample_count"], bm["unique_creators"],
            f"{d['p25']} - {d['median']} - {d['p75']}",
            f"{a['p25']} - {a['median']} - {a['p75']}",
            bm["opening_motion_0_3s"]["median"], bm["brightness"]["median"], bm["sharpness"]["median"],
            bm["skin_hand_ratio_pct"]["median"], bm["voiceover_rate_pct"], bm["speech_start_median_s"],
            bm["price_hook_rate_pct"], bm["cta_close_rate_pct"], bm["native_9_16_rate_pct"],
            bm["screen_rec_trap_rate_pct"], fw_s, hk_s, laws_s,
        ])

    # Sheet 2: 全量1200+真实达人爆款明细底表
    ws2 = wb.create_sheet("02_全量真实达人爆款明细")
    _style_header(
        ws2,
        [
            "类目", "GMV排名", "达人@Handle", "等级", "MCN机构", "粉丝数",
            "30天总GMV(₫)", "短视频GMV(₫)", "直播GMV(₫)", "成交件数",
            "挂车商品标题", "商品价(₫)", "视频播放量", "点赞率%",
            "时长(s)", "镜头数", "均镜(s)", "首切(s)", "0-3s动势", "亮度", "清晰度", "人手占比%",
            "是否录屏陷阱", "音频响度dB", "有越语口播", "起声(s)", "语速(词/s)", "价格钩子", "购物车CTA",
            "0-3s越语原声钩子", "音频风格", "爆款框架", "开头类型", "实证手法", "拍摄DNA评分",
            "TikTok原片链接", "本地6帧拆解图路径",
        ],
        [22, 9, 20, 7, 16, 11, 16, 16, 15, 10, 34, 11, 12, 9, 9, 8, 9, 9, 10, 8, 9, 10, 12, 10, 10, 9, 10, 9, 10, 38, 22, 22, 22, 20, 12, 42, 44],
    )
    for sc, r in scored_rows:
        row_idx = ws2.max_row + 1
        ws2.append([
            r[1], r[4], "@" + str(r[7]), f"Lv.{r[10]}", r[12] or "-", r[11],
            r[13], r[14], r[15], r[17],
            r[28], r[29], r[23], r[26],
            r[32], r[36], r[37], r[38], r[42], r[43], r[45], r[46],
            "🚨录屏陷阱" if r[48] else "正常实拍", r[50], "是" if r[52] else "否", r[53], r[55],
            "是" if r[58] else "否", "是" if r[59] else "否",
            r[56], r[61], r[62], r[63], r[64], sc,
            r[21], r[31],
        ])
        if r[48]:
            ws2.cell(row=row_idx, column=23).fill = red_fill
        elif sc >= 80:
            ws2.cell(row=row_idx, column=35).fill = green_fill

    # Sheet 3: 剪辑产线专用 · 每类目TOP15对标母片与5槽蓝图
    ws3 = wb.create_sheet("03_剪辑产线TOP15母片蓝图")
    _style_header(
        ws3,
        ["类目", "Top排名", "达人@Handle", "短视频/总GMV(M₫)", "挂车商品", "时长(s)", "均镜(s)", "镜头数", "0-3s越语钩子", "爆款框架", "拍摄DNA分", "TikTok链接", "6帧图路径"],
        [22, 9, 20, 18, 36, 10, 10, 9, 44, 24, 12, 42, 44],
    )
    for slug in cat_benchmarks:
        cat_top = [x for x in scored_rows if x[1][1] == slug and int(x[1][48] or 0) == 0][:15]
        for rank_i, (sc, r) in enumerate(cat_top, 1):
            g_m = round((r[14] or r[13]) / 1e6, 1)
            ws3.append([slug, rank_i, "@" + str(r[7]), g_m, r[28], r[32], r[37], r[36], r[56], r[62], sc, r[21], r[31]])

    # Sheet 4: 视觉Agent 10类目深度拆解规律与5槽脚本模板
    ws4 = wb.create_sheet("04_视觉Agent拆解与5槽脚本")
    _style_header(
        ws4,
        ["类目", "视觉Agent总评", "核心拍摄铁律(5条)", "剪辑产线5槽黄金分镜蓝图", "防坑/伪达人识别红线"],
        [24, 42, 58, 62, 48],
    )
    for slug, bm in cat_benchmarks.items():
        ws4.append([
            slug,
            bm.get("vision_agent_summary") or f"中位时长 {bm['duration_s']['median']}s · 中位均镜 {bm['avg_shot_s']['median']}s · 口播率 {bm['voiceover_rate_pct']}%",
            "\n".join(bm.get("vision_agent_laws") or []),
            "\n".join(bm.get("vision_agent_blueprint") or []),
            "\n".join(bm.get("vision_agent_traps") or []),
        ])
        for ci in range(1, 6):
            ws4.cell(row=ws4.max_row, column=ci).alignment = Alignment(wrap_text=True, vertical="top")

    # Sheet 5: V5 达人样品审核100分评分体系权重表
    ws5 = wb.create_sheet("05_V5审样评分体系标准")
    _style_header(ws5, ["维度", "满分", "子项/判据", "满分/规则", "对应千条实证依据"], [24, 10, 32, 16, 60])
    rubric_rows = [
        ("一、短视频拍摄与爆款DNA(50分)", 50, "1.1 类目镜头节奏与时长匹配", "12分", "对照该SKU所属类目Top35%真高GMV中位时长与均镜区间打分，过碎切(<1.5s)扣分"),
        ("一、短视频拍摄与爆款DNA(50分)", 50, "1.2 开头0-3s动势与视觉抓手", "10分", "实测0-3s帧差动势对标类目P25-P75区间，静态黑屏/空镜扣分"),
        ("一、短视频拍摄与爆款DNA(50分)", 50, "1.3 真人/手部实拍度与画面清晰亮度", "12分", "HSV人手肤色占比+拉普拉斯清晰度+亮度三维实测，暗桌糊片重罚"),
        ("一、短视频拍摄与爆款DNA(50分)", 50, "1.4 越语口播钩子与购物车CTA", "10分", "GPU ASR实测0-2s起声+痛点/价格钩子+giỏ hàng/góc trái收口指令"),
        ("一、短视频拍摄与爆款DNA(50分)", 50, "1.5 9:16全屏原生+官方内容质量分", "6分", "9:16无黑边原生画面 + TikTok官方sample_credit_content_quality_score"),
        ("二、短视频带货实战力(25分)", 25, "2.1 纯短视频GMV/成交件数/GPM", "25分", "严格剔除纯直播型达人（直播占比>=75%封顶黄灯），未披露GMV按成交件数公平折算"),
        ("三、履约信用与产能(15分)", 15, "3.1 履约率 + 样品信用分 + 30天产能", "15分", "履约率>=95%满分，<80%触发L0一票否决"),
        ("四、类目咬合与流量(10分)", 10, "4.1 历史挂车商品匹配 + 均播", "10分", "历史带货商品与申请SKU高度同类+自然播放池健康"),
        ("L0 一票否决红线(硬拦截)", 0, "录屏/PPT/低履约/0销量", "直接红灯🔴", "任一条作品检出电商白底商品页录屏或静态PPT轮播 -> 拍摄分直接清0并红灯拦截！"),
    ]
    for rr in rubric_rows:
        ws5.append(list(rr))

    # Sheet 6: 当前B店&C店待审样品V5最新复审建议清单 (if snapshot exists)
    ws6 = wb.create_sheet("06_BC店待审达人V5复审清单")
    _style_header(
        ws6,
        ["店铺", "达人@Handle", "等级", "申请商品", "对应类目", "V5总分", "短视频拍摄DNA(50)", "短视频带货(25)", "履约(15)", "类目(10)", "系统建议", "视觉/算法评语", "代表作数"],
        [10, 22, 8, 28, 22, 10, 16, 14, 10, 10, 14, 58, 10],
    )
    snap_path = ROOT / "config" / "sample_audit_v4_snapshot.json"
    if snap_path.exists():
        try:
            snap = json.loads(snap_path.read_text(encoding="utf-8"))
            for sk, slbl in (("b_shop", "B店"), ("c_shop", "C店")):
                for a in (((snap.get("shops") or {}).get(sk) or {}).get("applicants") or []):
                    bd = a.get("breakdown") or {}
                    r_i = ws6.max_row + 1
                    ws6.append([
                        slbl, "@" + str(a.get("handle") or ""), f"Lv.{a.get('level', 0)}",
                        a.get("requested_product_title", ""), a.get("v5_category_slug", ""),
                        a.get("total_score", 0), bd.get("d1_video_quality", 0), bd.get("d2_video_sales", 0),
                        bd.get("d3_fulfillment", 0), bd.get("d4_fit_traffic", 0),
                        a.get("tier_label", ""), a.get("v5_visual_critique") or a.get("recommendation", ""),
                        len(a.get("videos") or []),
                    ])
                    tier = a.get("tier")
                    ws6.cell(row=r_i, column=11).fill = green_fill if tier == "GREEN_PASS" else (red_fill if tier == "RED_BLOCK" else amber_fill)
        except Exception:
            pass

    EXCEL_E_LATEST.parent.mkdir(parents=True, exist_ok=True)
    EXCEL_HUB_LATEST.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(EXCEL_E_LATEST))
    shutil.copy2(EXCEL_E_LATEST, EXCEL_HUB_LATEST)
    ts_xlsx = ACADEMY_ROOT / f"越南10类目_千条真实达人爆款逐镜拆解与剪辑蓝图_{datetime.now(VN_TZ).strftime('%Y%m%d')}.xlsx"
    shutil.copy2(EXCEL_E_LATEST, ts_xlsx)

    # Write Knowledge Base SOP #15
    md_lines = [
        "# 15 · 越南 10 大类目千条真实达人爆款拍摄规律与 V5 智能审样评分体系",
        "",
        f"> **实证生成时间**：`{_now_vn()}` ｜ **总样本**：**`{len(all_rows)}` 条** 100% 真实 TikTok Shop 越南联盟高 GMV 达人带货视频（涵盖 **`{len({r[7].lower() for r in all_rows})}` 位完全不同真实越南达人**，严格按 30 天 GMV 从高到低拉取，每条均有真实 `@handle`、`TikTok URL`、本地下载 MP4、6 帧实拍拆解长图、FFmpeg 逐镜指标与 RTX 4080 GPU 越南语口播字幕）  ",
        f"> **主分析总表（6 Sheet · 剪辑产线 + 审样共用）**：`{EXCEL_E_LATEST}`（镜像：`{EXCEL_HUB_LATEST}`）  ",
        f"> **机器可读 V5 评分基准 JSON**：`config/vn_viral_academy_v5_rubric.json`",
        "",
        "## 一、10 大类目实证拍摄黄金基准表（全部来自真实高 GMV 达人前 35% 头部样本）",
        "| 类目 | 真实样本 | 独立达人 | 黄金时长(s) | 黄金均镜(s) | 0-3s动势 | 真人/手部% | 越语口播% | 起声(s) | 挂车CTA% | 录屏陷阱% | 主力爆款框架 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for slug, bm in cat_benchmarks.items():
        fw0 = bm["top_frameworks"][0]["name"] if bm["top_frameworks"] else "-"
        md_lines.append(
            f"| **{slug}** | {bm['sample_count']} | {bm['unique_creators']} | "
            f"{bm['duration_s']['p25']}–{bm['duration_s']['p75']} (中位 **{bm['duration_s']['median']}**) | "
            f"{bm['avg_shot_s']['p25']}–{bm['avg_shot_s']['p75']} (中位 **{bm['avg_shot_s']['median']}**) | "
            f"{bm['opening_motion_0_3s']['median']} | {bm['skin_hand_ratio_pct']['median']}% | "
            f"{bm['voiceover_rate_pct']}% | {bm['speech_start_median_s']}s | {bm['cta_close_rate_pct']}% | "
            f"{bm['screen_rec_trap_rate_pct']}% | {fw0} |"
        )
    md_lines.append("")
    md_lines.append("## 二、多模态视觉 Agent 逐类目深度拆解规律（可直接指导 Video Factory V2 拍摄剪辑）")
    for slug, bm in cat_benchmarks.items():
        md_lines.append(f"### {slug}（实测 {bm['sample_count']} 位独立达人）")
        if bm.get("vision_agent_summary"):
            md_lines.append(f"- **视觉总评**：{bm['vision_agent_summary']}")
        if bm.get("vision_agent_laws"):
            md_lines.append("- **拍摄铁律**：")
            for lw in bm["vision_agent_laws"]:
                md_lines.append(f"  - {lw}")
        if bm.get("vision_agent_blueprint"):
            md_lines.append("- **5 槽黄金剪辑蓝图（Video Factory V2 复用）**：")
            for bp in bm["vision_agent_blueprint"]:
                md_lines.append(f"  - {bp}")
        if bm.get("vision_agent_traps"):
            md_lines.append("- **高危低质/伪达人识别红线（V5 审样拦截）**：")
            for tp in bm["vision_agent_traps"]:
                md_lines.append(f"  - {tp}")
        md_lines.append("")

    KB_MD_PATH.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    _write_status(conn, f"COMPLETE! {len(all_rows)} real VN creator videos across {len(cat_benchmarks)} categories")
    conn.close()
    return {
        "ok": True,
        "total_real_videos": len(all_rows),
        "total_unique_creators": len({r[7].lower() for r in all_rows}),
        "categories": {k: v["sample_count"] for k, v in cat_benchmarks.items()},
        "rubric_json": str(RUBRIC_JSON),
        "excel_e": str(EXCEL_E_LATEST),
        "excel_hub": str(EXCEL_HUB_LATEST),
        "kb_md": str(KB_MD_PATH),
    }


def _score_video_against_category_bm(
    *,
    duration_s: float,
    avg_shot_s: float,
    opening_motion_0_3s: float,
    avg_brightness: float,
    sharpness: float,
    skin_ratio: float,
    is_9_16: int,
    has_letterbox: int,
    is_screen_rec: int,
    has_vo: int,
    speech_start_s: float,
    has_cta: int,
    has_pain_or_price: int,
    bm: dict[str, Any] | None,
) -> float:
    """Category-calibrated 0..100 shooting DNA score (also scaled to 0..50 for Sample Audit V5 d1 axis)."""
    if is_screen_rec:
        return 0.0
    if not bm:
        bm = {
            "duration_s": {"p25": 18.0, "median": 32.0, "p75": 52.0},
            "avg_shot_s": {"p25": 2.5, "median": 4.5, "p75": 9.0},
            "opening_motion_0_3s": {"p25": 8.0, "median": 15.0, "p75": 24.0},
            "brightness": {"p25": 85.0, "median": 115.0, "p75": 155.0},
            "sharpness": {"p25": 80.0, "median": 180.0, "p75": 400.0},
            "skin_hand_ratio_pct": {"p25": 6.0, "median": 14.0, "p75": 28.0},
            "voiceover_rate_pct": 75.0,
        }

    pts = 0.0
    # 1) Rhythm & Duration match (24 pts)
    d_lo, d_hi = bm["duration_s"]["p25"] * 0.75, bm["duration_s"]["p75"] * 1.35
    if d_lo <= duration_s <= d_hi:
        pts += 12.0
    elif 10.0 <= duration_s <= 95.0:
        pts += 8.0
    else:
        pts += 3.0

    a_lo = max(1.8, bm["avg_shot_s"]["p25"] * 0.75)
    if avg_shot_s >= a_lo:
        pts += 12.0
    elif avg_shot_s >= 1.5:
        pts += 7.0
    else:
        pts += 2.0

    # 2) Opening 0-3s motion & hook (20 pts)
    m_p25 = max(5.0, bm["opening_motion_0_3s"]["p25"])
    if opening_motion_0_3s >= m_p25:
        pts += 14.0
    elif opening_motion_0_3s >= 4.0:
        pts += 8.0
    else:
        pts += 2.0
    if has_pain_or_price:
        pts += 6.0
    elif has_vo and 0 <= speech_start_s <= 2.0:
        pts += 4.0

    # 3) Real human/hand presence + brightness + sharpness (24 pts)
    sk_p25 = max(4.0, bm["skin_hand_ratio_pct"]["p25"] * 0.7)
    if skin_ratio >= sk_p25:
        pts += 10.0
    elif skin_ratio >= 2.5:
        pts += 6.0
    else:
        pts += 2.0

    if 72.0 <= avg_brightness <= 205.0:
        pts += 7.0
    elif 52.0 <= avg_brightness <= 225.0:
        pts += 4.0
    else:
        pts += 1.0

    sh_p25 = max(45.0, bm["sharpness"]["p25"] * 0.6)
    if sharpness >= sh_p25:
        pts += 7.0
    elif sharpness >= 25.0:
        pts += 4.0
    else:
        pts += 1.0

    # 4) Vietnamese voiceover & CTA strength (20 pts)
    if has_vo:
        pts += 10.0
        if 0.0 <= speech_start_s <= 2.0:
            pts += 5.0
        elif speech_start_s <= 4.0:
            pts += 2.5
        if has_cta:
            pts += 5.0
    else:
        # Categories with lower VO need (e.g. ASMR/visual demos) still get partial credit for strong motion
        pts += 8.0 if opening_motion_0_3s >= m_p25 else 3.0

    # 5) 9:16 native full-screen framing (12 pts)
    if is_9_16 and not has_letterbox:
        pts += 12.0
    elif is_9_16:
        pts += 7.0
    else:
        pts += 3.0

    return round(min(100.0, max(0.0, pts)), 1)


def _write_status(conn: sqlite3.Connection, message: str) -> None:
    by_cat = dict(conn.execute("SELECT category_slug, COUNT(*) FROM academy_videos GROUP BY category_slug").fetchall())
    by_status = dict(conn.execute("SELECT status, COUNT(*) FROM academy_videos GROUP BY status").fetchall())
    total = sum(by_cat.values())
    st = {
        "updated_at_vn": _now_vn(),
        "message": message,
        "total_videos": total,
        "by_status": by_status,
        "by_category": by_cat,
        "db_path": str(DB_PATH),
    }
    STATUS_JSON.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="WF32 VN 10-Category 1,200+ Real Creator Viral Academy Engine")
    ap.add_argument("--stage", choices=["harvest", "analyze_local", "asr", "sheets", "report", "all"], default="all")
    ap.add_argument("--target-per-cat", type=int, default=120)
    ap.add_argument("--max-pages", type=int, default=22)
    ap.add_argument("--cats", type=str, default="", help="Optional comma-separated category prefixes, e.g. 01,02")
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--asr-model", type=str, default="small")
    args = ap.parse_args()
    only = [x.strip() for x in args.cats.split(",") if x.strip()] or None

    if args.stage in ("harvest", "all"):
        print(json.dumps(stage_harvest_and_download(target_per_cat=args.target_per_cat, max_pages_per_alg=args.max_pages, only_cats=only), ensure_ascii=False, indent=2), flush=True)
    if args.stage in ("analyze_local", "all"):
        print(json.dumps(stage_analyze_local(workers=args.workers), ensure_ascii=False, indent=2), flush=True)
    if args.stage in ("asr", "all"):
        print(json.dumps(stage_gpu_asr(model_size=args.asr_model), ensure_ascii=False, indent=2), flush=True)
    if args.stage in ("sheets", "all"):
        print(json.dumps(stage_build_contact_sheets(), ensure_ascii=False, indent=2), flush=True)
    if args.stage in ("report", "all"):
        print(json.dumps(stage_compile_rubric_and_excel(), ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
