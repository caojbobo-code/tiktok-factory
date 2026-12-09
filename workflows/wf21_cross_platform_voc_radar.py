#!/usr/bin/env python3
"""WF21: Vietnam Cross-Platform Blue-Ocean Product & Viral Video Radar (VOC).

Discovers trending Vietnam products & viral video hooks across:
  1) Meta Ad Library Vietnam (Facebook Ads + Instagram Ads/Reels active video ads, direct HD MP4)
  2) YouTube Shorts Vietnam (organic pain-point & review videos, zero TikTok Shop cart)
  3) Multi-platform manual/batch URL ingest (TikTok / FB / IG / Shorts / Douyin via yt-dlp / tikwm)

Features:
  - SQLite WAL database (`tri_agent_hub/voc_radar.db`) safe for concurrent web + CLI access
  - Grouped Vietnamese keyword monitoring tree (`产品核心痛点` / `需求与场景情绪` / `种草与求购热词`)
  - Auto VN -> ZH translation cached in DB
  - TikTok Shop Blue-Ocean Gap detector & historical snapshot surge tracker
  - 1-click download into local video factory (`products/_voc_inbox/` or `products/<sku>/shot_bank/`)
  - 1-click dispatch to Tri-Agent Hub 1688 4-Fold Iron CFO Profit Audit task
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import math
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request

ROOT_DIR = Path(__file__).resolve().parent.parent
HUB_DIR = ROOT_DIR / "tri_agent_hub"
PRODUCTS_DIR = ROOT_DIR / "products"
VOC_INBOX_DIR = PRODUCTS_DIR / "_voc_inbox"
DB_PATH = HUB_DIR / "voc_radar.db"
PRODUCT_POOL_FILE = ROOT_DIR / "config" / "product_pool_scored.json"

if str(HUB_DIR) not in sys.path:
    sys.path.insert(0, str(HUB_DIR))

_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0
_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# Scan status shared in-process when invoked via hub_web.py
SCAN_LOCK = threading.Lock()
SCAN_STATE: dict = {
    "running": False,
    "started_at": "",
    "finished_at": "",
    "progress": 0,
    "total": 0,
    "current_keyword": "",
    "current_platform": "",
    "items_found": 0,
    "new_items": 0,
    "surge_items": 0,
    "last_error": "",
    "last_summary": "",
}

# 20 curated Vietnam blue-ocean keywords grouped like voc.kuanshi.media
SEED_KEYWORDS: list[tuple[str, str, str, str]] = [
    # (keyword_vi, keyword_zh, group_name, category)
    ("tẩy cặn canxi kính", "玻璃水垢/浴室除垢神器", "产品核心痛点", "家居清洁"),
    ("chống mùi cống", "地漏防臭防虫阀芯", "产品核心痛点", "卫浴五金"),
    ("cọ vệ sinh khe", "门窗/瓷砖缝隙清洁刷", "产品核心痛点", "家居清洁"),
    ("móc dán tường chịu lực", "免打孔强力承重挂钩", "产品核心痛点", "收纳五金"),
    ("sáp thơm phòng", "居家香薰膏/除味去臭", "产品核心痛点", "香氛日用"),
    ("lược gỡ rối tóc", "气囊顺发防打结梳", "产品核心痛点", "美妆个护"),
    ("kẹp bấm mi", "便携睫毛夹/美妆小物", "产品核心痛点", "美妆工具"),
    ("đèn cảm biến", "人体感应橱柜/起夜灯", "产品核心痛点", "居家照明"),
    ("dụng cụ cắt rau củ", "厨房多功能切菜备菜器", "产品核心痛点", "厨房百货"),
    ("đuổi muỗi", "越南居家驱蚊/灭蚊神器", "产品核心痛点", "驱虫日用"),
    ("dọn nhà đón tết", "越南春节大扫除清洁痛点", "需求与场景情绪", "春节热点"),
    ("mẹo vặt nhà bếp", "厨房省力痛点小妙招", "需求与场景情绪", "厨房场景"),
    ("gọn gàng phòng trọ", "越南租房/宿舍收纳整理", "需求与场景情绪", "租房收纳"),
    ("khử mùi nhà vệ sinh", "卫生间去味除臭痛点", "需求与场景情绪", "卫浴场景"),
    ("chăm sóc da body tại nhà", "居家身体嫩肤/搓澡护理", "需求与场景情绪", "身体个护"),
    ("đồ gia dụng thông minh", "智能家居百货种草爆品", "种草与求购热词", "综合家居"),
    ("đồ nội địa trung hay ho", "中国新奇特内陆好物种草", "种草与求购热词", "跨境新奇特"),
    ("review đồ gia dụng", "越南家居好物实测种草", "种草与求购热词", "实测测评"),
    ("mẹo hay cuộc sống", "生活痛点神器合集", "种草与求购热词", "生活妙招"),
    ("phụ kiện làm đẹp tiện lợi", "便携美妆护肤小工具", "种草与求购热词", "美妆配件"),
]

# Non-e-commerce spam & medical/travel noise filter (keep radar laser-focused on physical TK Shop products)
SPAM_KEYWORDS_RE = re.compile(
    r"(vay\s*tiền|tín\s*dụng|cá\s*cược|nhà\s*cái|casino|xổ\s*số|lô\s*đề|"
    r"bất\s*động\s*sản|chung\s*cư\s*cao\s*cấp|tuyển\s*dụng\s*nhân\s*sự|"
    r"chứng\s*khoán|forex|tiền\s*ảo|crypto|khóa\s*học|tiếng\s*anh|"
    r"thẩm\s*mỹ\s*viện|nâng\s*mũi|cắt\s*mí|nha\s*khoa|trồng\s*răng|"
    r"tiểu\s*đêm|mỡ\s*máu|u\s*xơ|u\s*nang|xương\s*khớp|viêm\s*xoang|tiểu\s*đường|"
    r"dạ\s*dày|trào\s*ngược|đau\s*lưng\s*mỏi\s*gối|nước\s*tiểu\s*bọt|đại\s*tràng|"
    r"du\s*lịch|tour\s*2n1đ|2d1d|homestay|resort|đồi\s*cá|cắm\s*trại|"
    r"bút\s*cánh\s*diều|luyện\s*chữ|về\s*quê\s*với\s*ba\s*mẹ)",
    re.IGNORECASE,
)

# Common Vietnamese e-commerce glossary fallback if translate API times out
VN_GLOSSARY_FALLBACK = [
    ("tẩy cặn canxi", "除水垢/玻璃清洁"),
    ("chống mùi cống", "地漏防臭防虫"),
    ("cọ vệ sinh", "清洁刷"),
    ("móc dán tường", "免打孔挂钩"),
    ("sáp thơm", "室内香薰膏"),
    ("đồ gia dụng thông minh", "智能家居好物"),
    ("dụng cụ nhà bếp", "厨房神器"),
    ("đuổi muỗi", "驱蚊神器"),
    ("lược gỡ rối", "防打结顺发梳"),
    ("đèn cảm biến", "人体感应灯"),
    ("dọn nhà đón tết", "春节大扫除"),
    ("miễn phí vận chuyển", "包邮"),
    ("giảm giá", "特价促销"),
]


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _get_ffmpeg_dir() -> str | None:
    ff = shutil.which("ffmpeg")
    if ff:
        return str(Path(ff).parent)
    try:
        import imageio_ffmpeg  # type: ignore

        return str(Path(imageio_ffmpeg.get_ffmpeg_exe()).parent)
    except Exception:
        return None


def _get_ytdlp_cmd() -> list[str]:
    exe = shutil.which("yt-dlp")
    if exe:
        return [exe]
    cand = Path(sys.executable).with_name("yt-dlp.exe")
    if cand.exists():
        return [str(cand)]
    cand2 = Path(sys.executable).parent / "Scripts" / "yt-dlp.exe"
    if cand2.exists():
        return [str(cand2)]
    return [sys.executable, "-m", "yt_dlp"]


def get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=15000;")
    return conn


_DB_INIT_LOCK = threading.Lock()
_DB_INITIALIZED = False


def init_db(force: bool = False) -> None:
    global _DB_INITIALIZED
    if _DB_INITIALIZED and not force and DB_PATH.exists():
        return
    with _DB_INIT_LOCK:
        if _DB_INITIALIZED and not force and DB_PATH.exists():
            return
        with get_conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS voc_keywords (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    keyword TEXT UNIQUE NOT NULL,
                    keyword_zh TEXT DEFAULT '',
                    group_name TEXT DEFAULT '产品核心痛点',
                    category TEXT DEFAULT '综合家居',
                    enabled INTEGER DEFAULT 1,
                    created_at TEXT NOT NULL,
                    last_scanned_at TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS voc_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    platform TEXT NOT NULL,
                    platforms_json TEXT DEFAULT '[]',
                    external_id TEXT NOT NULL,
                    keyword_id INTEGER DEFAULT 0,
                    keyword_text TEXT DEFAULT '',
                    title_vi TEXT DEFAULT '',
                    title_zh TEXT DEFAULT '',
                    author_name TEXT DEFAULT '',
                    author_url TEXT DEFAULT '',
                    source_url TEXT DEFAULT '',
                    video_stream_url TEXT DEFAULT '',
                    thumb_url TEXT DEFAULT '',
                    landing_url TEXT DEFAULT '',
                    landing_domain TEXT DEFAULT '',
                    cta_text TEXT DEFAULT '',
                    duration_sec INTEGER DEFAULT 0,
                    plays INTEGER DEFAULT 0,
                    likes INTEGER DEFAULT 0,
                    comments INTEGER DEFAULT 0,
                    shares INTEGER DEFAULT 0,
                    active_ads_count INTEGER DEFAULT 0,
                    running_days INTEGER DEFAULT 0,
                    ad_start_date TEXT DEFAULT '',
                    has_shop_anchor INTEGER DEFAULT 0,
                    tk_shop_gap_status TEXT DEFAULT 'unknown',
                    tk_shop_gap_reason TEXT DEFAULT '',
                    viral_score REAL DEFAULT 0,
                    velocity_delta_pct REAL DEFAULT 0,
                    is_surge INTEGER DEFAULT 0,
                    is_starred INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'new',
                    local_video_path TEXT DEFAULT '',
                    local_sku_target TEXT DEFAULT '',
                    hub_task_id INTEGER DEFAULT 0,
                    published_at TEXT DEFAULT '',
                    first_seen_at TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL,
                    UNIQUE(platform, external_id)
                );

                CREATE INDEX IF NOT EXISTS idx_voc_items_kw ON voc_items(keyword_id);
                CREATE INDEX IF NOT EXISTS idx_voc_items_plat ON voc_items(platform);
                CREATE INDEX IF NOT EXISTS idx_voc_items_gap ON voc_items(tk_shop_gap_status);
                CREATE INDEX IF NOT EXISTS idx_voc_items_score ON voc_items(viral_score DESC);

                CREATE TABLE IF NOT EXISTS voc_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_id INTEGER NOT NULL,
                    captured_at TEXT NOT NULL,
                    plays INTEGER DEFAULT 0,
                    likes INTEGER DEFAULT 0,
                    active_ads_count INTEGER DEFAULT 0,
                    running_days INTEGER DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_voc_snap_item ON voc_snapshots(item_id, captured_at DESC);

                CREATE TABLE IF NOT EXISTS voc_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    finished_at TEXT DEFAULT '',
                    status TEXT DEFAULT 'running',
                    keywords_scanned INTEGER DEFAULT 0,
                    items_found INTEGER DEFAULT 0,
                    new_items INTEGER DEFAULT 0,
                    surge_items INTEGER DEFAULT 0,
                    note TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS voc_trans_cache (
                    src_hash TEXT PRIMARY KEY,
                    src_text TEXT NOT NULL,
                    zh_text TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            now = _now()
            for kw, kw_zh, grp, cat in SEED_KEYWORDS:
                conn.execute(
                    """INSERT OR IGNORE INTO voc_keywords
                       (keyword, keyword_zh, group_name, category, enabled, created_at)
                       VALUES (?, ?, ?, ?, 1, ?)""",
                    (kw, kw_zh, grp, cat, now),
                )
            conn.commit()
        _DB_INITIALIZED = True


def _clean_text(s: str, max_len: int = 240) -> str:
    txt = re.sub(r"\s+", " ", (s or "").strip())
    return txt[:max_len]


def _parse_domain(url: str) -> str:
    if not url:
        return ""
    try:
        u = url.strip()
        if not u.startswith(("http://", "https://")):
            u = "https://" + u
        host = (urllib.parse.urlparse(u).hostname or "").lower()
        if host.startswith("www."):
            host = host[4:]
        return host
    except Exception:
        return ""


def translate_vi_to_zh(text: str, conn: sqlite3.Connection | None = None) -> str:
    cleaned = _clean_text(text, max_len=260)
    if not cleaned:
        return ""
    # Already mostly Chinese?
    zh_chars = len(re.findall(r"[\u4e00-\u9fff]", cleaned))
    if zh_chars >= max(4, int(len(cleaned) * 0.35)):
        return cleaned

    import hashlib

    h = hashlib.md5(cleaned.encode("utf-8", "ignore")).hexdigest()
    if conn is not None:
        row = conn.execute("SELECT zh_text FROM voc_trans_cache WHERE src_hash=?", (h,)).fetchone()
        if row and row["zh_text"]:
            return row["zh_text"]

    zh = ""
    try:
        url = (
            "https://translate.googleapis.com/translate_a/single"
            "?client=gtx&sl=auto&tl=zh-CN&dt=t&q="
            + urllib.parse.quote(cleaned[:220])
        )
        req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
            if isinstance(data, list) and data and isinstance(data[0], list):
                zh = "".join(str(seg[0]) for seg in data[0] if isinstance(seg, list) and seg and seg[0]).strip()
    except Exception:
        zh = ""

    if not zh:
        low = cleaned.lower()
        hits = [zh_k for vi_k, zh_k in VN_GLOSSARY_FALLBACK if vi_k in low]
        zh = (" / ".join(hits) + " · " + cleaned[:70]) if hits else cleaned[:90]

    if conn is not None and zh:
        try:
            conn.execute(
                "INSERT OR REPLACE INTO voc_trans_cache (src_hash, src_text, zh_text, created_at) VALUES (?, ?, ?, ?)",
                (h, cleaned[:260], zh[:260], _now()),
            )
        except Exception:
            pass
    return zh[:260]


def _load_pool_terms() -> list[str]:
    """Load already-tracked product keywords from config/product_pool_scored.json."""
    if not PRODUCT_POOL_FILE.exists():
        return []
    try:
        data = json.loads(PRODUCT_POOL_FILE.read_text(encoding="utf-8"))
        items = data if isinstance(data, list) else (data.get("products") or data.get("items") or [])
        terms = []
        for it in items:
            if not isinstance(it, dict):
                continue
            for k in ("name_vi", "title_vi", "keyword", "name_zh"):
                v = str(it.get(k) or "").strip().lower()
                if len(v) >= 4:
                    terms.append(v)
        return terms
    except Exception:
        return []


def classify_gap_and_score(item: dict, pool_terms: list[str] | None = None) -> tuple[str, str, float]:
    """Classify TikTok Shop blue-ocean gap & compute 0-100 viral opportunity score."""
    platform = str(item.get("platform") or "")
    domain = str(item.get("landing_domain") or "").lower()
    cta = str(item.get("cta_text") or "").lower()
    ads = int(item.get("active_ads_count") or 0)
    days = int(item.get("running_days") or 0)
    plays = int(item.get("plays") or 0)
    likes = int(item.get("likes") or 0)
    has_cart = int(item.get("has_shop_anchor") or 0)
    is_surge = int(item.get("is_surge") or 0)
    title_low = (str(item.get("title_vi") or "") + " " + str(item.get("author_name") or "")).lower()
    kw_low = str(item.get("keyword_text") or "").lower()

    # Keyword relevance ratio (Meta unordered search can pull unrelated loose matches)
    kw_tokens = [w for w in re.split(r"\s+", kw_low) if len(w) >= 2]
    matched_tokens = sum(1 for w in kw_tokens if w in title_low) if kw_tokens else 0
    rel_ratio = (matched_tokens / len(kw_tokens)) if kw_tokens else 1.0

    in_pool = False
    if pool_terms:
        # Only flag if a distinctive phrase matches
        for t in pool_terms:
            if len(t) >= 8 and t in title_low:
                in_pool = True
                break

    gap_status = "unknown"
    reasons: list[str] = []

    if platform in ("facebook_ads", "instagram"):
        is_tk_link = "tiktok.com" in domain
        is_marketplace = any(d in domain for d in ("shopee.vn", "shope.ee", "lazada.vn", "tiki.vn", "sendo.vn"))
        is_fb_inbox = (
            not domain
            or any(d in domain for d in ("facebook.com", "fb.me", "m.me", "messenger.com", "instagram.com", "zalo.me"))
            or any(k in cta for k in ("message", "tin nhắn", "inbox", "nhắn tin"))
        )
        is_standalone_cod = bool(domain) and not is_tk_link and not is_marketplace and not is_fb_inbox

        if is_tk_link:
            gap_status = "tk_crowded"
            reasons.append(f"落地页直跳TikTok({domain})")
        elif is_standalone_cod:
            if ads >= 2 or days >= 5:
                gap_status = "gap_high"
                reasons.append(f"独立站COD烧量({domain})")
            else:
                gap_status = "early_blue_ocean"
                reasons.append(f"独立站测款中({domain})")
        elif is_fb_inbox:
            if ads >= 2 or days >= 7:
                gap_status = "gap_high"
                reasons.append("FB/IG私域接单放量")
            else:
                gap_status = "early_blue_ocean"
                reasons.append("FB/IG私域测品")
        elif is_marketplace:
            gap_status = "early_blue_ocean"
            reasons.append(f"电商外链引流({domain})·可核验TK缺口")

        if ads >= 2:
            reasons.append(f"{ads}组广告在投扩量")
        if days >= 3:
            reasons.append(f"已稳定跑{days}天")

        # Score 0-100 for paid ads
        score = 32.0
        score += min(30.0, math.log1p(max(ads, 1)) * 13.0)
        score += min(22.0, math.log1p(max(days, 0)) * 7.2)
        if gap_status == "gap_high":
            score += 14.0
        elif gap_status == "early_blue_ocean":
            score += 8.0
        elif gap_status == "tk_crowded":
            score -= 15.0
        if is_surge:
            score += 10.0
    else:
        # Organic short video (YouTube Shorts / TikTok organic)
        if has_cart:
            gap_status = "tk_crowded"
            reasons.append("已挂小黄车带货")
        elif plays >= 30000 or likes >= 1500:
            gap_status = "demand_no_cart"
            reasons.append(f"自然流爆播({plays:,}播)且无小黄车")
        elif plays >= 3000:
            gap_status = "early_blue_ocean"
            reasons.append(f"自然流起量({plays:,}播)·无挂车")
        else:
            gap_status = "unknown"
            reasons.append("早期收录观察中")

        score = 24.0
        score += min(45.0, math.log10(max(plays, 10)) * 8.2)
        score += min(15.0, math.log10(max(likes, 10)) * 3.2)
        if gap_status == "demand_no_cart":
            score += 14.0
        elif gap_status == "early_blue_ocean":
            score += 7.0
        if is_surge:
            score += 10.0

    if in_pool and gap_status not in ("tk_crowded",):
        reasons.append("与选品池有关联词")

    # Apply keyword precision weighting so exact product matches always surface first
    if kw_tokens:
        if rel_ratio >= 0.65:
            score += 9.0
        elif rel_ratio >= 0.40:
            score += 3.0
        elif rel_ratio == 0.0:
            score -= 32.0
            reasons.append("弱关联词(可忽略)")
        else:
            score -= 14.0

    score = round(max(1.0, min(99.9, score)), 1)
    return gap_status, " · ".join(reasons), score


def _extract_meta_ads_from_obj(obj, out: dict[str, dict]) -> None:
    """Recursively collect Meta Ad Library ad nodes containing ad_archive_id + snapshot."""
    if isinstance(obj, dict):
        aid = obj.get("ad_archive_id") or obj.get("adArchiveID")
        snap = obj.get("snapshot")
        if aid and isinstance(snap, dict):
            aid_s = str(aid)
            if aid_s not in out:
                out[aid_s] = obj
            return
        for v in obj.values():
            if isinstance(v, (dict, list)):
                _extract_meta_ads_from_obj(v, out)
    elif isinstance(obj, list):
        for v in obj:
            if isinstance(v, (dict, list)):
                _extract_meta_ads_from_obj(v, out)


def _parse_meta_ad_node(ad: dict, kw_id: int, kw_text: str) -> dict | None:
    aid = str(ad.get("ad_archive_id") or ad.get("adArchiveID") or "").strip()
    snap = ad.get("snapshot") if isinstance(ad.get("snapshot"), dict) else {}
    if not aid or not snap:
        return None

    # Find video URL & thumbnail (top-level videos or carousel cards)
    videos = snap.get("videos") if isinstance(snap.get("videos"), list) else []
    cards = snap.get("cards") if isinstance(snap.get("cards"), list) else []
    video_url = ""
    thumb_url = ""
    for v in videos:
        if isinstance(v, dict):
            video_url = v.get("video_hd_url") or v.get("video_sd_url") or ""
            thumb_url = v.get("video_preview_image_url") or ""
            if video_url:
                break
    if not video_url:
        for c in cards:
            if isinstance(c, dict):
                video_url = c.get("video_hd_url") or c.get("video_sd_url") or ""
                thumb_url = thumb_url or c.get("video_preview_image_url") or c.get("resized_image_url") or ""
                if video_url:
                    break
    if not video_url:
        return None

    body_obj = snap.get("body")
    body_text = body_obj.get("text") if isinstance(body_obj, dict) else (str(body_obj or ""))
    title_raw = snap.get("title") or ""
    caption = _clean_text(body_text or title_raw, max_len=280)
    page_name = _clean_text(str(snap.get("page_name") or ad.get("page_name") or ""), max_len=90)
    if not caption and not page_name:
        return None

    # Spam filter (loans/gambling/real estate/courses)
    if SPAM_KEYWORDS_RE.search(caption + " " + page_name):
        return None

    # Platforms list (FACEBOOK / INSTAGRAM / MESSENGER / AUDIENCE_NETWORK)
    raw_plats = ad.get("publisher_platform") or ad.get("publisherPlatform") or []
    plats_norm: list[str] = []
    if isinstance(raw_plats, list):
        for p in raw_plats:
            ps = str(p or "").lower()
            if "facebook" in ps and "facebook" not in plats_norm:
                plats_norm.append("facebook")
            elif "instagram" in ps and "instagram" not in plats_norm:
                plats_norm.append("instagram")
            elif "messenger" in ps and "messenger" not in plats_norm:
                plats_norm.append("messenger")
    if not plats_norm:
        plats_norm = ["facebook"]

    primary_platform = "instagram" if plats_norm == ["instagram"] else "facebook_ads"

    collation = int(ad.get("collation_count") or 1)
    start_ts = ad.get("start_date") or ad.get("startDate") or 0
    running_days = 0
    ad_start_date = ""
    try:
        ts = int(start_ts)
        if ts > 1_000_000_000:
            ad_start_date = datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
            running_days = max(1, int((time.time() - ts) / 86400))
    except Exception:
        pass

    link_url = str(snap.get("link_url") or "").strip()
    if not link_url and cards:
        for c in cards:
            if isinstance(c, dict) and c.get("link_url"):
                link_url = str(c.get("link_url")).strip()
                break

    cta_text = str(snap.get("cta_text") or "").strip()
    page_uri = str(snap.get("page_profile_uri") or "").strip()
    source_url = f"https://www.facebook.com/ads/library/?id={aid}"

    return {
        "platform": primary_platform,
        "platforms_json": json.dumps(plats_norm, ensure_ascii=False),
        "external_id": aid,
        "keyword_id": kw_id,
        "keyword_text": kw_text,
        "title_vi": caption or f"[{page_name}] {kw_text}",
        "author_name": page_name or "VN Advertiser",
        "author_url": page_uri,
        "source_url": source_url,
        "video_stream_url": video_url,
        "thumb_url": thumb_url,
        "landing_url": link_url,
        "landing_domain": _parse_domain(link_url),
        "cta_text": cta_text,
        "duration_sec": 0,
        "plays": 0,
        "likes": 0,
        "comments": 0,
        "shares": 0,
        "active_ads_count": max(1, collation),
        "running_days": running_days,
        "ad_start_date": ad_start_date,
        "has_shop_anchor": 1 if "tiktok.com" in _parse_domain(link_url) else 0,
        "published_at": ad_start_date,
    }


def scan_meta_ad_library_vn_batch(keywords: list[dict], max_ads_per_kw: int = 18) -> dict[int, list[dict]]:
    """Scan Meta Ad Library Vietnam for a batch of keywords reusing one headless system Chrome."""
    results: dict[int, list[dict]] = {int(k["id"]): [] for k in keywords}
    if not keywords:
        return results

    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(
            locale="vi-VN",
            viewport={"width": 1366, "height": 900},
            user_agent=_USER_AGENT,
        )
        page = context.new_page()

        for kw_row in keywords:
            kw_id = int(kw_row["id"])
            kw_text = str(kw_row["keyword"])
            with SCAN_LOCK:
                SCAN_STATE["current_keyword"] = kw_text
                SCAN_STATE["current_platform"] = "Meta Ad Library VN (FB+IG)"

            raw_ads: dict[str, dict] = {}

            def on_resp(resp):
                if "graphql" not in resp.url:
                    return
                try:
                    txt = resp.text()
                    if "ad_archive_id" not in txt:
                        return
                    for line in txt.splitlines():
                        line = line.strip()
                        if not line.startswith("{"):
                            continue
                        try:
                            j = json.loads(line)
                            _extract_meta_ads_from_obj(j, raw_ads)
                        except Exception:
                            pass
                except Exception:
                    pass

            page.on("response", on_resp)
            try:
                url = (
                    "https://www.facebook.com/ads/library/?active_status=active"
                    "&ad_type=all&country=VN&media_type=video&search_type=keyword_unordered"
                    "&q=" + urllib.parse.quote(kw_text)
                )
                page.goto(url, wait_until="domcontentloaded", timeout=28000)
                time.sleep(5.0)

                # Extract SSR JSON scripts
                scripts = page.eval_on_selector_all(
                    'script[type="application/json"]',
                    "els => els.map(e => e.textContent).filter(t => t && t.includes('ad_archive_id'))",
                )
                for s in scripts:
                    try:
                        _extract_meta_ads_from_obj(json.loads(s), raw_ads)
                    except Exception:
                        pass

                # One scroll to trigger page 2 GraphQL batch if needed
                if len(raw_ads) < max_ads_per_kw:
                    page.mouse.wheel(0, 1800)
                    time.sleep(2.2)

                parsed: list[dict] = []
                for ad_node in raw_ads.values():
                    item = _parse_meta_ad_node(ad_node, kw_id, kw_text)
                    if item:
                        parsed.append(item)
                # Prefer highest scaling/longest running first
                parsed.sort(key=lambda x: (x["active_ads_count"], x["running_days"]), reverse=True)
                results[kw_id] = parsed[:max_ads_per_kw]
                print(
                    f"[WF21][Meta VN] '{kw_text}': raw={len(raw_ads)}, kept={len(results[kw_id])}",
                    flush=True,
                )
            except Exception as exc:
                print(f"[WF21][Meta VN] '{kw_text}' error: {exc}", flush=True)
            finally:
                try:
                    page.remove_listener("response", on_resp)
                except Exception:
                    pass

        browser.close()
    return results


def scan_youtube_shorts_vn(kw_id: int, kw_text: str, max_vids: int = 8) -> list[dict]:
    """Scan YouTube Shorts Vietnam organic demand videos via yt-dlp ytsearch (zero CAPTCHA)."""
    with SCAN_LOCK:
        SCAN_STATE["current_keyword"] = kw_text
        SCAN_STATE["current_platform"] = "YouTube Shorts VN"

    query = f"ytsearch{max_vids + 4}:{kw_text} #shorts"
    cmd = _get_ytdlp_cmd() + [
        "--flat-playlist",
        "--dump-json",
        "--no-warnings",
        "--ignore-errors",
        query,
    ]
    out_items: list[dict] = []
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=35,
            creationflags=_NOWIN,
        )
        for line in (res.stdout or "").splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                j = json.loads(line)
            except Exception:
                continue
            vid = str(j.get("id") or "").strip()
            title = _clean_text(str(j.get("title") or ""), max_len=240)
            if not vid or not title:
                continue
            if SPAM_KEYWORDS_RE.search(title):
                continue
            dur = int(j.get("duration") or 0)
            # Keep short-form videos (<= 95s, or unknown duration with #shorts)
            if dur > 95:
                continue
            views = int(j.get("view_count") or 0)
            thumbs = j.get("thumbnails") if isinstance(j.get("thumbnails"), list) else []
            thumb_url = ""
            if thumbs:
                thumb_url = str(thumbs[-1].get("url") or "")
            if not thumb_url:
                thumb_url = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"

            author = _clean_text(str(j.get("uploader") or j.get("channel") or "YouTube VN"), max_len=80)
            author_url = str(j.get("channel_url") or j.get("uploader_url") or "")
            source_url = f"https://www.youtube.com/shorts/{vid}" if dur <= 65 else f"https://www.youtube.com/watch?v={vid}"

            out_items.append(
                {
                    "platform": "youtube_shorts",
                    "platforms_json": json.dumps(["youtube_shorts"], ensure_ascii=False),
                    "external_id": vid,
                    "keyword_id": kw_id,
                    "keyword_text": kw_text,
                    "title_vi": title,
                    "author_name": author,
                    "author_url": author_url,
                    "source_url": source_url,
                    "video_stream_url": "",
                    "thumb_url": thumb_url,
                    "landing_url": "",
                    "landing_domain": "",
                    "cta_text": "",
                    "duration_sec": dur,
                    "plays": views,
                    "likes": int(j.get("like_count") or 0),
                    "comments": int(j.get("comment_count") or 0),
                    "shares": 0,
                    "active_ads_count": 0,
                    "running_days": 0,
                    "ad_start_date": "",
                    "has_shop_anchor": 0,
                    "published_at": str(j.get("upload_date") or ""),
                }
            )
        out_items.sort(key=lambda x: x["plays"], reverse=True)
        out_items = out_items[:max_vids]
        print(f"[WF21][YT Shorts VN] '{kw_text}': kept={len(out_items)}", flush=True)
    except Exception as exc:
        print(f"[WF21][YT Shorts VN] '{kw_text}' error: {exc}", flush=True)
    return out_items


def upsert_items(items: list[dict], translate: bool = True) -> dict:
    """Upsert discovered items, append velocity snapshots, detect surges, translate VN->ZH."""
    init_db()
    pool_terms = _load_pool_terms()
    now = _now()
    new_cnt = 0
    upd_cnt = 0
    surge_cnt = 0

    # Pre-translate all titles OUTSIDE any SQLite write lock so Hub API reads never block!
    pre_zh: dict[tuple[str, str], str] = {}
    new_cache_rows: list[tuple[str, str, str, str]] = []
    if translate and items:
        import hashlib

        with get_conn() as rconn:
            existing_zh = {}
            for it in items:
                r = rconn.execute(
                    "SELECT title_zh FROM voc_items WHERE platform=? AND external_id=?",
                    (it["platform"], it["external_id"]),
                ).fetchone()
                if r and r["title_zh"]:
                    existing_zh[(it["platform"], it["external_id"])] = r["title_zh"]
            cache_map = {
                row["src_hash"]: row["zh_text"]
                for row in rconn.execute("SELECT src_hash, zh_text FROM voc_trans_cache").fetchall()
            }
        to_translate: list[tuple[tuple[str, str], str, str]] = []
        for it in items:
            key = (it["platform"], it["external_id"])
            if key in existing_zh:
                pre_zh[key] = existing_zh[key]
                continue
            cleaned = _clean_text(it.get("title_vi") or "", max_len=260)
            if not cleaned:
                pre_zh[key] = ""
                continue
            h = hashlib.md5(cleaned.encode("utf-8", "ignore")).hexdigest()
            if h in cache_map:
                pre_zh[key] = cache_map[h]
            else:
                to_translate.append((key, h, cleaned))
        if to_translate:
            from concurrent.futures import ThreadPoolExecutor

            uniq_texts = {h: c for _, h, c in to_translate}
            with ThreadPoolExecutor(max_workers=6) as ex:
                fut_map = {h: ex.submit(translate_vi_to_zh, c, None) for h, c in uniq_texts.items()}
                for h, fut in fut_map.items():
                    try:
                        zh = fut.result(timeout=12)
                    except Exception:
                        zh = ""
                    cache_map[h] = zh
                    if zh:
                        new_cache_rows.append((h, uniq_texts[h], zh, now))
            for key, h, _ in to_translate:
                pre_zh[key] = cache_map.get(h, "")

    with get_conn() as conn:
        if new_cache_rows:
            conn.executemany(
                "INSERT OR REPLACE INTO voc_trans_cache (src_hash, src_text, zh_text, created_at) VALUES (?, ?, ?, ?)",
                new_cache_rows,
            )
        for it in items:
            platform = it["platform"]
            ext_id = it["external_id"]
            existing = conn.execute(
                "SELECT * FROM voc_items WHERE platform=? AND external_id=?",
                (platform, ext_id),
            ).fetchone()

            is_surge = 0
            vel_pct = 0.0

            if existing:
                old_ads = int(existing["active_ads_count"] or 0)
                old_plays = int(existing["plays"] or 0)
                new_ads = int(it.get("active_ads_count") or 0)
                new_plays = int(it.get("plays") or 0)

                if platform in ("facebook_ads", "instagram") and old_ads > 0 and new_ads > old_ads:
                    vel_pct = round(((new_ads - old_ads) / old_ads) * 100.0, 1)
                    if (new_ads - old_ads) >= 2 or vel_pct >= 50.0:
                        is_surge = 1
                elif old_plays > 500 and new_plays > old_plays:
                    vel_pct = round(((new_plays - old_plays) / old_plays) * 100.0, 1)
                    if vel_pct >= 30.0 or (new_plays - old_plays) >= 5000:
                        is_surge = 1

                if is_surge:
                    surge_cnt += 1

                title_zh = existing["title_zh"] or pre_zh.get((platform, ext_id), "")

                it_merged = dict(it)
                it_merged["is_surge"] = is_surge or int(existing["is_surge"] or 0)
                gap_st, gap_rsn, vscore = classify_gap_and_score(it_merged, pool_terms)
                # Preserve boss manual gap confirmation
                if existing["tk_shop_gap_status"] in ("confirmed_blue_ocean",):
                    gap_st = existing["tk_shop_gap_status"]

                conn.execute(
                    """UPDATE voc_items SET
                        platforms_json=?, title_vi=?, title_zh=?,
                        video_stream_url=CASE WHEN ?!='' THEN ? ELSE video_stream_url END,
                        thumb_url=CASE WHEN ?!='' THEN ? ELSE thumb_url END,
                        landing_url=CASE WHEN ?!='' THEN ? ELSE landing_url END,
                        landing_domain=CASE WHEN ?!='' THEN ? ELSE landing_domain END,
                        plays=MAX(plays, ?), likes=MAX(likes, ?),
                        comments=MAX(comments, ?), shares=MAX(shares, ?),
                        active_ads_count=?, running_days=MAX(running_days, ?),
                        tk_shop_gap_status=?, tk_shop_gap_reason=?,
                        viral_score=?, velocity_delta_pct=?, is_surge=?,
                        last_seen_at=?
                       WHERE id=?""",
                    (
                        it.get("platforms_json") or existing["platforms_json"],
                        it.get("title_vi") or existing["title_vi"],
                        title_zh,
                        it.get("video_stream_url") or "",
                        it.get("video_stream_url") or "",
                        it.get("thumb_url") or "",
                        it.get("thumb_url") or "",
                        it.get("landing_url") or "",
                        it.get("landing_url") or "",
                        it.get("landing_domain") or "",
                        it.get("landing_domain") or "",
                        int(it.get("plays") or 0),
                        int(it.get("likes") or 0),
                        int(it.get("comments") or 0),
                        int(it.get("shares") or 0),
                        int(it.get("active_ads_count") or 0),
                        int(it.get("running_days") or 0),
                        gap_st,
                        gap_rsn,
                        vscore,
                        vel_pct if vel_pct > 0 else float(existing["velocity_delta_pct"] or 0),
                        it_merged["is_surge"],
                        now,
                        existing["id"],
                    ),
                )
                item_id = int(existing["id"])
                upd_cnt += 1
            else:
                title_zh = pre_zh.get((platform, ext_id), "") if translate else ""
                gap_st, gap_rsn, vscore = classify_gap_and_score(it, pool_terms)
                cur = conn.execute(
                    """INSERT INTO voc_items (
                        platform, platforms_json, external_id, keyword_id, keyword_text,
                        title_vi, title_zh, author_name, author_url, source_url,
                        video_stream_url, thumb_url, landing_url, landing_domain, cta_text,
                        duration_sec, plays, likes, comments, shares,
                        active_ads_count, running_days, ad_start_date,
                        has_shop_anchor, tk_shop_gap_status, tk_shop_gap_reason,
                        viral_score, velocity_delta_pct, is_surge,
                        published_at, first_seen_at, last_seen_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?, ?)""",
                    (
                        platform,
                        it.get("platforms_json") or json.dumps([platform]),
                        ext_id,
                        int(it.get("keyword_id") or 0),
                        it.get("keyword_text") or "",
                        it.get("title_vi") or "",
                        title_zh,
                        it.get("author_name") or "",
                        it.get("author_url") or "",
                        it.get("source_url") or "",
                        it.get("video_stream_url") or "",
                        it.get("thumb_url") or "",
                        it.get("landing_url") or "",
                        it.get("landing_domain") or "",
                        it.get("cta_text") or "",
                        int(it.get("duration_sec") or 0),
                        int(it.get("plays") or 0),
                        int(it.get("likes") or 0),
                        int(it.get("comments") or 0),
                        int(it.get("shares") or 0),
                        int(it.get("active_ads_count") or 0),
                        int(it.get("running_days") or 0),
                        it.get("ad_start_date") or "",
                        int(it.get("has_shop_anchor") or 0),
                        gap_st,
                        gap_rsn,
                        vscore,
                        it.get("published_at") or "",
                        now,
                        now,
                    ),
                )
                item_id = int(cur.lastrowid)
                new_cnt += 1

            conn.execute(
                """INSERT INTO voc_snapshots (item_id, captured_at, plays, likes, active_ads_count, running_days)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    item_id,
                    now,
                    int(it.get("plays") or 0),
                    int(it.get("likes") or 0),
                    int(it.get("active_ads_count") or 0),
                    int(it.get("running_days") or 0),
                ),
            )
        conn.commit()
    return {"total": len(items), "new": new_cnt, "updated": upd_cnt, "surge": surge_cnt}


def run_scan(
    keyword_id: int | None = None,
    limit_keywords: int = 6,
    platforms: list[str] | None = None,
    max_ads_per_kw: int = 16,
    max_shorts_per_kw: int = 6,
) -> dict:
    """Execute a full or single-keyword live scan across Meta Ad Library VN & YouTube Shorts VN."""
    init_db()
    plats = set(platforms or ["meta", "shorts"])

    with SCAN_LOCK:
        if SCAN_STATE["running"]:
            return {"ok": False, "error": "雷达正在扫描中，请稍候片刻"}
        SCAN_STATE.update(
            {
                "running": True,
                "started_at": _now(),
                "finished_at": "",
                "progress": 0,
                "total": 0,
                "current_keyword": "准备启动...",
                "current_platform": "",
                "items_found": 0,
                "new_items": 0,
                "surge_items": 0,
                "last_error": "",
            }
        )

    with get_conn() as conn:
        if keyword_id:
            rows = conn.execute("SELECT * FROM voc_keywords WHERE id=?", (int(keyword_id),)).fetchall()
        else:
            # Prioritize never-scanned or oldest-scanned enabled keywords
            rows = conn.execute(
                """SELECT * FROM voc_keywords WHERE enabled=1
                   ORDER BY CASE WHEN last_scanned_at='' THEN 0 ELSE 1 END, last_scanned_at ASC, id ASC
                   LIMIT ?""",
                (max(1, int(limit_keywords)),),
            ).fetchall()
        kw_list = [dict(r) for r in rows]
        cur = conn.execute(
            "INSERT INTO voc_runs (started_at, status, note) VALUES (?, 'running', ?)",
            (_now(), f"kw_count={len(kw_list)}, plats={','.join(sorted(plats))}"),
        )
        run_id = int(cur.lastrowid)
        conn.commit()

    with SCAN_LOCK:
        SCAN_STATE["total"] = len(kw_list)

    all_found: list[dict] = []
    try:
        # 1. Meta Ad Library VN batch (covers BOTH Facebook Ads & Instagram Ads/Reels!)
        meta_by_kw: dict[int, list[dict]] = {}
        if "meta" in plats and kw_list:
            meta_by_kw = scan_meta_ad_library_vn_batch(kw_list, max_ads_per_kw=max_ads_per_kw)

        # 2. YouTube Shorts VN per keyword + incremental upsert so UI updates live!
        total_new = 0
        total_surge = 0
        total_found = 0

        for idx, kw in enumerate(kw_list, 1):
            kid = int(kw["id"])
            ktxt = str(kw["keyword"])
            batch_items = list(meta_by_kw.get(kid) or [])
            if "shorts" in plats:
                batch_items.extend(scan_youtube_shorts_vn(kid, ktxt, max_vids=max_shorts_per_kw))

            stats = upsert_items(batch_items, translate=True)
            total_found += stats["total"]
            total_new += stats["new"]
            total_surge += stats["surge"]
            all_found.extend(batch_items)

            with get_conn() as conn:
                conn.execute("UPDATE voc_keywords SET last_scanned_at=? WHERE id=?", (_now(), kid))
                conn.commit()

            with SCAN_LOCK:
                SCAN_STATE["progress"] = idx
                SCAN_STATE["items_found"] = total_found
                SCAN_STATE["new_items"] = total_new
                SCAN_STATE["surge_items"] = total_surge

        summary = f"扫描 {len(kw_list)} 词完毕：抓取 {total_found} 条视频（新增 {total_new} 条 / 起爆预警 {total_surge} 条）"
        with get_conn() as conn:
            conn.execute(
                """UPDATE voc_runs SET finished_at=?, status='done', keywords_scanned=?,
                   items_found=?, new_items=?, surge_items=?, note=? WHERE id=?""",
                (_now(), len(kw_list), total_found, total_new, total_surge, summary, run_id),
            )
            conn.commit()
        with SCAN_LOCK:
            SCAN_STATE["running"] = False
            SCAN_STATE["finished_at"] = _now()
            SCAN_STATE["current_keyword"] = ""
            SCAN_STATE["current_platform"] = ""
            SCAN_STATE["last_summary"] = summary
        return {
            "ok": True,
            "run_id": run_id,
            "keywords_scanned": len(kw_list),
            "items_found": total_found,
            "new_items": total_new,
            "surge_items": total_surge,
            "summary": summary,
        }
    except Exception as exc:
        err = str(exc)
        with get_conn() as conn:
            conn.execute(
                "UPDATE voc_runs SET finished_at=?, status='error', note=? WHERE id=?",
                (_now(), err[:300], run_id),
            )
            conn.commit()
        with SCAN_LOCK:
            SCAN_STATE["running"] = False
            SCAN_STATE["finished_at"] = _now()
            SCAN_STATE["last_error"] = err[:240]
        return {"ok": False, "error": err}


def ingest_manual_url(url: str, keyword_id: int = 0) -> dict:
    """Ingest any single TikTok / Facebook / Instagram / YouTube Shorts / Douyin URL into radar."""
    init_db()
    u = (url or "").strip()
    if not u.startswith(("http://", "https://")):
        return {"ok": False, "error": "请输入以 http:// 或 https:// 开头的完整视频链接"}

    low = u.lower()
    if "tiktok.com" in low:
        platform = "tiktok"
    elif "instagram.com" in low:
        platform = "instagram"
    elif "facebook.com" in low or "fb.watch" in low:
        platform = "facebook_ads"
    elif "youtube.com" in low or "youtu.be" in low:
        platform = "youtube_shorts"
    else:
        platform = "tiktok"

    meta: dict = {}
    # Try yt-dlp metadata extraction
    try:
        cmd = _get_ytdlp_cmd() + ["--dump-single-json", "--no-download", "--no-warnings", u]
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            creationflags=_NOWIN,
        )
        if res.returncode == 0 and res.stdout.strip().startswith("{"):
            meta = json.loads(res.stdout.strip())
    except Exception:
        meta = {}

    # Single-URL tikwm fallback for TikTok links if yt-dlp returned nothing
    if not meta and platform == "tiktok":
        try:
            api_u = "https://www.tikwm.com/api/?url=" + urllib.parse.quote(u)
            req = urllib.request.Request(api_u, headers={"User-Agent": _USER_AGENT})
            with urllib.request.urlopen(req, timeout=12) as resp:
                j = json.loads(resp.read().decode("utf-8", "replace"))
                if j.get("code") == 0 and isinstance(j.get("data"), dict):
                    d = j["data"]
                    meta = {
                        "id": str(d.get("id") or ""),
                        "title": d.get("title") or "",
                        "uploader": (d.get("author") or {}).get("nickname") or "",
                        "thumbnail": d.get("cover") or "",
                        "url": d.get("play") or "",
                        "duration": int(d.get("duration") or 0),
                        "view_count": int(d.get("play_count") or 0),
                        "like_count": int(d.get("digg_count") or 0),
                        "comment_count": int(d.get("comment_count") or 0),
                        "repost_count": int(d.get("share_count") or 0),
                    }
        except Exception:
            pass

    import hashlib

    ext_id = str(meta.get("id") or hashlib.md5(u.encode("utf-8")).hexdigest()[:14])
    title_vi = _clean_text(str(meta.get("title") or meta.get("description") or f"手动收录视频 ({ext_id})"), max_len=260)

    kw_text = ""
    if keyword_id:
        with get_conn() as conn:
            kr = conn.execute("SELECT keyword FROM voc_keywords WHERE id=?", (int(keyword_id),)).fetchone()
            if kr:
                kw_text = kr["keyword"]

    item = {
        "platform": platform,
        "platforms_json": json.dumps([platform], ensure_ascii=False),
        "external_id": ext_id,
        "keyword_id": int(keyword_id or 0),
        "keyword_text": kw_text or "手动收录",
        "title_vi": title_vi,
        "author_name": _clean_text(str(meta.get("uploader") or meta.get("channel") or "手动收录"), max_len=80),
        "author_url": str(meta.get("uploader_url") or meta.get("channel_url") or ""),
        "source_url": u,
        "video_stream_url": str(meta.get("url") or "") if str(meta.get("url") or "").endswith(".mp4") else "",
        "thumb_url": str(meta.get("thumbnail") or ""),
        "landing_url": "",
        "landing_domain": "",
        "cta_text": "",
        "duration_sec": int(meta.get("duration") or 0),
        "plays": int(meta.get("view_count") or 0),
        "likes": int(meta.get("like_count") or 0),
        "comments": int(meta.get("comment_count") or 0),
        "shares": int(meta.get("repost_count") or 0),
        "active_ads_count": 0,
        "running_days": 0,
        "ad_start_date": "",
        "has_shop_anchor": 0,
        "published_at": str(meta.get("upload_date") or ""),
    }
    stats = upsert_items([item], translate=True)
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM voc_items WHERE platform=? AND external_id=?",
            (platform, ext_id),
        ).fetchone()
    return {"ok": True, "stats": stats, "item": dict(row) if row else item}


def save_item_to_shot_bank(item_id: int, target_sku: str = "_voc_inbox") -> dict:
    """Download video cleanly (watermark-free MP4) into local video factory inbox or target SKU shot_bank."""
    init_db()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM voc_items WHERE id=?", (int(item_id),)).fetchone()
        if not row:
            return {"ok": False, "error": f"Item #{item_id} not found"}
        item = dict(row)

    sku_clean = re.sub(r"[^A-Za-z0-9_-]", "", (target_sku or "_voc_inbox").strip()) or "_voc_inbox"
    if sku_clean == "_voc_inbox":
        dest_dir = VOC_INBOX_DIR
    else:
        dest_dir = PRODUCTS_DIR / sku_clean / "shot_bank" / "01_hook_pain"
    dest_dir.mkdir(parents=True, exist_ok=True)

    safe_ext = re.sub(r"[^A-Za-z0-9_-]", "", str(item["external_id"]))[:32]
    fname = f"voc_{item['platform']}_{safe_ext}.mp4"
    dest_path = dest_dir / fname
    tmp_path = dest_dir / (fname + ".tmp")

    downloaded = False
    err_msgs: list[str] = []

    # Method 1: Direct MP4 stream URL (Meta Ad Library CDN HD MP4 — instant & clean!)
    stream_url = str(item.get("video_stream_url") or "").strip()
    if stream_url:
        try:
            req = urllib.request.Request(
                stream_url,
                headers={"User-Agent": _USER_AGENT, "Referer": "https://www.facebook.com/"},
            )
            with urllib.request.urlopen(req, timeout=45) as resp, open(tmp_path, "wb") as f:
                shutil.copyfileobj(resp, f)
            if tmp_path.exists() and tmp_path.stat().st_size >= 25_000:
                tmp_path.replace(dest_path)
                downloaded = True
            else:
                err_msgs.append("direct stream too small")
        except Exception as exc:
            err_msgs.append(f"direct:{exc}")
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)

    # Method 2: yt-dlp (YouTube Shorts, TikTok, Instagram, Facebook fallback)
    if not downloaded and item.get("source_url"):
        try:
            ff_dir = _get_ffmpeg_dir()
            cmd = _get_ytdlp_cmd() + [
                "-f",
                "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b",
                "--merge-output-format",
                "mp4",
                "--no-playlist",
                "--no-warnings",
                "-o",
                str(dest_path),
            ]
            if ff_dir:
                cmd += ["--ffmpeg-location", ff_dir]
            cmd.append(str(item["source_url"]))
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=90,
                creationflags=_NOWIN,
            )
            if dest_path.exists() and dest_path.stat().st_size >= 25_000:
                downloaded = True
            else:
                err_msgs.append(f"yt-dlp rc={res.returncode}: {(res.stderr or '')[:160]}")
        except Exception as exc:
            err_msgs.append(f"yt-dlp:{exc}")

    if not downloaded:
        return {"ok": False, "error": "下载失败: " + " | ".join(err_msgs)}

    size_kb = round(dest_path.stat().st_size / 1024.0, 1)
    # Write lightweight sidecar note for video factory traceability
    try:
        meta_p = dest_path.with_suffix(".json")
        meta_p.write_text(
            json.dumps(
                {
                    "voc_item_id": item["id"],
                    "platform": item["platform"],
                    "keyword": item["keyword_text"],
                    "title_zh": item["title_zh"],
                    "title_vi": item["title_vi"],
                    "source_url": item["source_url"],
                    "landing_domain": item["landing_domain"],
                    "saved_at": _now(),
                    "target_sku": sku_clean,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
    except Exception:
        pass

    with get_conn() as conn:
        conn.execute(
            "UPDATE voc_items SET local_video_path=?, local_sku_target=?, status='saved_to_bank' WHERE id=?",
            (str(dest_path), sku_clean, int(item_id)),
        )
        conn.commit()

    return {
        "ok": True,
        "item_id": int(item_id),
        "path": str(dest_path),
        "size_kb": size_kb,
        "target_sku": sku_clean,
        "video_url": "/api/media/video?path=" + urllib.parse.quote(str(dest_path)),
    }


def dispatch_item_to_1688_audit(item_id: int) -> dict:
    """Create a real 4-Fold Iron CFO 1688 profit audit task in Tri-Agent Hub."""
    init_db()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM voc_items WHERE id=?", (int(item_id),)).fetchone()
        if not row:
            return {"ok": False, "error": f"Item #{item_id} not found"}
        item = dict(row)

    import hub_core as core  # type: ignore

    short_title = (item.get("title_zh") or item.get("title_vi") or item.get("keyword_text") or f"VOC #{item_id}")[:36]
    spec_lines = [
        f"来源：跨平台蓝海雷达 VOC #{item['id']} ({item['platform']} · 监控词: {item['keyword_text']})",
        f"中文译文：{item.get('title_zh') or '—'}",
        f"越文原文：{item.get('title_vi') or '—'}",
        f"原视频/广告链接：{item.get('source_url') or '—'}",
        f"落地页域名：{item.get('landing_domain') or 'FB私域/无外链'} | 在投广告组：{item.get('active_ads_count', 0)} | 已跑：{item.get('running_days', 0)}天 | 播放：{item.get('plays', 0)}",
        f"系统蓝海判定：{item.get('tk_shop_gap_reason') or '—'}",
        "",
        "【四重铁血核价执行要求】",
        "1. 1688 以图搜款查真实 500 件大货批发价（剔除新人价/限购1件/配件引流坑）；",
        "2. 查 FastMoss 越南站核验 TikTok Shop 是否真正空白或低竞争，记录日大盘单量与真实成交均价；",
        "3. 按铁血毛利模型（15%佣金 + 7%广告佣金 + 平台扣点 + 跨境头程/平阳仓尾程 + 20%退货损耗）算清保本 ROI 与净利率（目标 ≥18%）；",
        "4. 输出结论（🟢可入首批采购 / 🟡jackcao跨境先测 / 🔴淘汰）并同步选品池。",
    ]
    res = core.create_task(
        title=f"[蓝海核价] {short_title}",
        owner="antigravity",
        creator="user",
        spec="\n".join(spec_lines),
        priority="high",
        channel="general",
    )
    tid = int(res.get("task_id") or 0)
    with get_conn() as conn:
        conn.execute(
            "UPDATE voc_items SET hub_task_id=?, status='dispatched_audit' WHERE id=?",
            (tid, int(item_id)),
        )
        conn.commit()
    return {"ok": True, "item_id": int(item_id), "task_id": tid, "title": res.get("title")}


def add_keyword(keyword: str, keyword_zh: str = "", group_name: str = "产品核心痛点", category: str = "综合家居") -> dict:
    init_db()
    kw = _clean_text(keyword, max_len=90)
    if not kw:
        return {"ok": False, "error": "关键词不能为空"}
    with get_conn() as conn:
        zh = _clean_text(keyword_zh, max_len=90) or translate_vi_to_zh(kw, conn)
        grp = group_name if group_name in ("产品核心痛点", "需求与场景情绪", "种草与求购热词") else "产品核心痛点"
        try:
            cur = conn.execute(
                """INSERT INTO voc_keywords (keyword, keyword_zh, group_name, category, enabled, created_at)
                   VALUES (?, ?, ?, ?, 1, ?)""",
                (kw, zh, grp, _clean_text(category, 40) or "综合家居", _now()),
            )
            kid = int(cur.lastrowid)
            conn.commit()
            return {"ok": True, "id": kid, "keyword": kw, "keyword_zh": zh, "group_name": grp}
        except sqlite3.IntegrityError:
            row = conn.execute("SELECT * FROM voc_keywords WHERE keyword=?", (kw,)).fetchone()
            return {"ok": True, "existed": True, "id": int(row["id"]), "keyword": kw, "keyword_zh": row["keyword_zh"]}


def delete_keyword(keyword_id: int) -> dict:
    init_db()
    with get_conn() as conn:
        conn.execute("DELETE FROM voc_keywords WHERE id=?", (int(keyword_id),))
        conn.commit()
    return {"ok": True, "deleted_id": int(keyword_id)}


def item_action(item_id: int, action: str, value: str = "") -> dict:
    init_db()
    act = (action or "").strip().lower()
    if act == "save_bank":
        return save_item_to_shot_bank(int(item_id), target_sku=value or "_voc_inbox")
    if act == "dispatch_audit":
        return dispatch_item_to_1688_audit(int(item_id))

    with get_conn() as conn:
        row = conn.execute("SELECT * FROM voc_items WHERE id=?", (int(item_id),)).fetchone()
        if not row:
            return {"ok": False, "error": f"Item #{item_id} not found"}
        if act == "toggle_star":
            nv = 0 if int(row["is_starred"] or 0) else 1
            conn.execute("UPDATE voc_items SET is_starred=? WHERE id=?", (nv, int(item_id)))
            conn.commit()
            return {"ok": True, "item_id": int(item_id), "is_starred": nv}
        if act == "set_gap":
            allowed = ("confirmed_blue_ocean", "gap_high", "early_blue_ocean", "demand_no_cart", "tk_crowded", "unknown")
            if value not in allowed:
                return {"ok": False, "error": f"Invalid gap status: {value}"}
            conn.execute("UPDATE voc_items SET tk_shop_gap_status=? WHERE id=?", (value, int(item_id)))
            conn.commit()
            return {"ok": True, "item_id": int(item_id), "tk_shop_gap_status": value}
        if act == "ignore":
            conn.execute("UPDATE voc_items SET status='ignored' WHERE id=?", (int(item_id),))
            conn.commit()
            return {"ok": True, "item_id": int(item_id), "status": "ignored"}
        if act == "restore":
            conn.execute("UPDATE voc_items SET status='new' WHERE id=?", (int(item_id),))
            conn.commit()
            return {"ok": True, "item_id": int(item_id), "status": "new"}
    return {"ok": False, "error": f"Unknown action: {act}"}


def get_overview() -> dict:
    init_db()
    with get_conn() as conn:
        tot = conn.execute("SELECT COUNT(*) FROM voc_items WHERE status!='ignored'").fetchone()[0]
        blue = conn.execute(
            """SELECT COUNT(*) FROM voc_items WHERE status!='ignored'
               AND tk_shop_gap_status IN ('gap_high','early_blue_ocean','demand_no_cart','confirmed_blue_ocean')"""
        ).fetchone()[0]
        scaling = conn.execute(
            "SELECT COUNT(*) FROM voc_items WHERE status!='ignored' AND active_ads_count >= 2"
        ).fetchone()[0]
        saved = conn.execute(
            "SELECT COUNT(*) FROM voc_items WHERE local_video_path != ''"
        ).fetchone()[0]
        starred = conn.execute(
            "SELECT COUNT(*) FROM voc_items WHERE is_starred = 1 AND status!='ignored'"
        ).fetchone()[0]
        surge = conn.execute(
            "SELECT COUNT(*) FROM voc_items WHERE is_surge = 1 AND status!='ignored'"
        ).fetchone()[0]

        # Platform counts
        fb_cnt = conn.execute(
            "SELECT COUNT(*) FROM voc_items WHERE status!='ignored' AND (platform='facebook_ads' OR platforms_json LIKE '%\"facebook\"%')"
        ).fetchone()[0]
        ig_cnt = conn.execute(
            "SELECT COUNT(*) FROM voc_items WHERE status!='ignored' AND (platform='instagram' OR platforms_json LIKE '%\"instagram\"%')"
        ).fetchone()[0]
        yt_cnt = conn.execute(
            "SELECT COUNT(*) FROM voc_items WHERE status!='ignored' AND platform='youtube_shorts'"
        ).fetchone()[0]
        tt_cnt = conn.execute(
            "SELECT COUNT(*) FROM voc_items WHERE status!='ignored' AND platform='tiktok'"
        ).fetchone()[0]

        # Keywords with per-keyword item counts & blue-ocean counts
        kw_rows = conn.execute(
            """SELECT k.*,
                (SELECT COUNT(*) FROM voc_items v WHERE v.keyword_id=k.id AND v.status!='ignored') AS item_count,
                (SELECT COUNT(*) FROM voc_items v WHERE v.keyword_id=k.id AND v.status!='ignored'
                    AND v.tk_shop_gap_status IN ('gap_high','confirmed_blue_ocean','demand_no_cart')) AS blue_count,
                (SELECT MAX(v.active_ads_count) FROM voc_items v WHERE v.keyword_id=k.id AND v.status!='ignored') AS max_ads
               FROM voc_keywords k
               ORDER BY k.group_name, item_count DESC, k.id ASC"""
        ).fetchall()

        last_run = conn.execute("SELECT * FROM voc_runs ORDER BY id DESC LIMIT 1").fetchone()

    with SCAN_LOCK:
        scan_st = dict(SCAN_STATE)

    return {
        "ok": True,
        "stats": {
            "total": tot,
            "blue_ocean": blue,
            "scaling_ads": scaling,
            "saved_to_bank": saved,
            "starred": starred,
            "surge": surge,
            "by_platform": {
                "facebook": fb_cnt,
                "instagram": ig_cnt,
                "youtube_shorts": yt_cnt,
                "tiktok": tt_cnt,
            },
        },
        "keywords": [dict(r) for r in kw_rows],
        "last_run": dict(last_run) if last_run else None,
        "scan_state": scan_st,
    }


def list_items(
    keyword_id: int | None = None,
    platform: str = "all",
    gap_only: bool = False,
    starred_only: bool = False,
    scaling_only: bool = False,
    search: str = "",
    sort: str = "score",
    limit: int = 80,
) -> dict:
    init_db()
    where = ["status != 'ignored'"]
    params: list = []

    if keyword_id:
        where.append("keyword_id = ?")
        params.append(int(keyword_id))

    pl = (platform or "all").lower()
    if pl == "facebook":
        where.append("(platform='facebook_ads' OR platforms_json LIKE '%\"facebook\"%')")
    elif pl == "instagram":
        where.append("(platform='instagram' OR platforms_json LIKE '%\"instagram\"%')")
    elif pl == "youtube_shorts":
        where.append("platform='youtube_shorts'")
    elif pl == "tiktok":
        where.append("platform='tiktok'")
    elif pl == "organic":
        where.append("platform IN ('youtube_shorts','tiktok')")

    if gap_only:
        where.append("tk_shop_gap_status IN ('gap_high','early_blue_ocean','demand_no_cart','confirmed_blue_ocean')")
    if starred_only:
        where.append("is_starred = 1")
    if scaling_only:
        where.append("active_ads_count >= 2")
    if search:
        q = f"%{search.strip()}%"
        where.append("(title_vi LIKE ? OR title_zh LIKE ? OR author_name LIKE ? OR landing_domain LIKE ? OR keyword_text LIKE ?)")
        params.extend([q, q, q, q, q])

    order_map = {
        "score": "is_starred DESC, viral_score DESC, active_ads_count DESC, plays DESC",
        "ads": "active_ads_count DESC, running_days DESC, viral_score DESC",
        "plays": "plays DESC, likes DESC, viral_score DESC",
        "newest": "first_seen_at DESC, id DESC",
        "surge": "is_surge DESC, velocity_delta_pct DESC, viral_score DESC",
    }
    order_sql = order_map.get(sort, order_map["score"])

    sql = f"SELECT * FROM voc_items WHERE {' AND '.join(where)} ORDER BY {order_sql} LIMIT ?"
    params.append(max(1, min(200, int(limit))))

    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()

    out = []
    for r in rows:
        d = dict(r)
        try:
            d["platforms"] = json.loads(d.get("platforms_json") or "[]")
        except Exception:
            d["platforms"] = [d["platform"]]
        lp = d.get("local_video_path") or ""
        if lp and Path(lp).exists():
            d["local_video_url"] = "/api/media/video?path=" + urllib.parse.quote(lp)
        else:
            d["local_video_url"] = ""
        out.append(d)
    return {"ok": True, "count": len(out), "items": out}


def clean_and_rescore_db() -> dict:
    """Apply updated spam filter + relevance scoring across all existing items in voc_radar.db."""
    init_db()
    pool_terms = _load_pool_terms()
    hidden = 0
    rescored = 0
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM voc_items WHERE status != 'ignored'").fetchall()
        for r in rows:
            it = dict(r)
            if SPAM_KEYWORDS_RE.search((it.get("title_vi") or "") + " " + (it.get("author_name") or "")):
                conn.execute("UPDATE voc_items SET status='ignored' WHERE id=?", (it["id"],))
                hidden += 1
                continue
            gap_st, gap_rsn, vscore = classify_gap_and_score(it, pool_terms)
            if it["tk_shop_gap_status"] == "confirmed_blue_ocean":
                gap_st = "confirmed_blue_ocean"
            conn.execute(
                "UPDATE voc_items SET tk_shop_gap_status=?, tk_shop_gap_reason=?, viral_score=? WHERE id=?",
                (gap_st, gap_rsn, vscore, it["id"]),
            )
            rescored += 1
        conn.commit()
    return {"ok": True, "hidden_noise": hidden, "rescored": rescored}


def main():
    ap = argparse.ArgumentParser(description="WF21 Vietnam Cross-Platform Blue-Ocean Radar (VOC)")
    ap.add_argument("--init", action="store_true", help="Initialize DB and seed Vietnam keywords")
    ap.add_argument("--scan", action="store_true", help="Run live scan")
    ap.add_argument("--keyword-id", type=int, default=None, help="Scan only one keyword ID")
    ap.add_argument("--limit-keywords", type=int, default=6, help="Max keywords to scan in batch")
    ap.add_argument("--platforms", default="meta,shorts", help="Comma list: meta,shorts")
    ap.add_argument("--max-ads", type=int, default=16, help="Max Meta ads per keyword")
    ap.add_argument("--max-shorts", type=int, default=6, help="Max YT Shorts per keyword")
    ap.add_argument("--ingest-url", default="", help="Manually ingest a single video URL")
    ap.add_argument("--save-bank", type=int, default=0, help="Download item ID into _voc_inbox")
    ap.add_argument("--target-sku", default="_voc_inbox", help="Target SKU for --save-bank")
    ap.add_argument("--overview", action="store_true", help="Print JSON overview")
    args = ap.parse_args()

    init_db()
    if args.scan:
        plats = [x.strip() for x in args.platforms.split(",") if x.strip()]
        res = run_scan(
            keyword_id=args.keyword_id,
            limit_keywords=args.limit_keywords,
            platforms=plats,
            max_ads_per_kw=args.max_ads,
            max_shorts_per_kw=args.max_shorts,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return
    if args.ingest_url:
        res = ingest_manual_url(args.ingest_url, keyword_id=args.keyword_id or 0)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return
    if args.save_bank:
        res = save_item_to_shot_bank(args.save_bank, target_sku=args.target_sku)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return
    if args.overview or args.init:
        print(json.dumps(get_overview(), ensure_ascii=False, indent=2))
        return
    ap.print_help()


if __name__ == "__main__":
    main()
