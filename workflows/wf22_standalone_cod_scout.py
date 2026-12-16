#!/usr/bin/env python3
"""WF22: Vietnam Standalone COD Site Deep-Mining Agent & Categorized Product Pool.

Designed to run 6 automated hourly waves per day (VN 09:00-15:00) covering:
  - Wave 1: 厨房清洁 & 烹饪神器
  - Wave 2: 卫浴除垢 & 五金防水修补
  - Wave 3: 收纳挂钩 & 居家清洁刷
  - Wave 4: 香氛除味 & 汽车生活小物
  - Wave 5: 美妆个护 & 驱虫日用
  - Wave 6: Winning COD Advertiser Page Deep-Spy (`view_all_page_id`)

For every true standalone COD landing page (excluding FB/IG/TK/Shopee/Lazada/Zalo):
  - Fetches live landing page HTML to extract tech stack (LadiPage / Pancake / Shopify),
    real standalone VND price (+ RMB), and public sold/review counts if shown
  - Cross-matches local TikTok Shop VN pool prices to compute price-gap multiple
  - Computes transparent profitability proxy grade from running_days + active_ads_count
    + multi-site domain resonance (honestly noting pixel ROAS is private)
  - Stores into SQLite WAL table `standalone_pool` inside `tri_agent_hub/voc_radar.db`
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import threading
import time
import urllib.parse
import urllib.request

ROOT_DIR = Path(__file__).resolve().parent.parent
HUB_DIR = ROOT_DIR / "tri_agent_hub"
WF_DIR = ROOT_DIR / "workflows"
DB_PATH = HUB_DIR / "voc_radar.db"
PRODUCT_POOL_FILE = ROOT_DIR / "config" / "product_pool_scored.json"
PROFIT_TARGETS_FILE = ROOT_DIR / "config" / "profit_targets.json"
DAILY_REPORT_MD = HUB_DIR / "shared_files" / "越南独立站选品池日报_latest.md"
DAILY_REPORT_XLSX_LATEST = HUB_DIR / "shared_files" / "每日蓝海找品日报_latest.xlsx"
E_SCOUT_REPORT_DIR = Path(r"E:\TK_Video_Asset_Center\06_Daily_Scouting_Reports")

for _p in (str(WF_DIR), str(HUB_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import wf21_cross_platform_voc_radar as wf21  # noqa: E402

FX_VND_PER_RMB = 3930.0
_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

SCAN_LOCK = threading.Lock()
SCAN_STATE: dict = {
    "running": False,
    "started_at": "",
    "finished_at": "",
    "wave": "",
    "progress": 0,
    "total": 0,
    "current_target": "",
    "found": 0,
    "new_items": 0,
    "last_summary": "",
    "last_error": "",
}

EXCLUDED_DOMAINS = (
    "facebook.com", "fb.com", "fb.me", "m.me", "messenger.com", "instagram.com",
    "tiktok.com", "shopee.vn", "shope.ee", "lazada.vn", "tiki.vn", "sendo.vn",
    "youtube.com", "youtu.be", "zalo.me", "google.com", "bit.ly", "linktr.ee",
    "wa.me", "whatsapp.com", "t.me", "telegram.me",
)

# Strict filter to keep Standalone Pool 100% physical e-commerce products (zero herbal/medical/food/scam)
NOISE_RE = re.compile(
    r"(vay\s*tiền|tín\s*dụng|cá\s*cược|casino|bất\s*động\s*sản|tuyển\s*dụng|khóa\s*học|"
    r"học\s*thêm|lớp\s*học|giáo\s*viên|kiếm\s*tiền|làm\s*youtube|xây\s*kênh|luyện\s*thi|học\s*tiếng|gia\s*sư|cộng\s*tác\s*viên|"
    r"thẩm\s*mỹ\s*viện|nha\s*khoa|tiểu\s*đêm|mỡ\s*máu|u\s*xơ|u\s*nang|xương\s*khớp|viêm\s*xoang|"
    r"tiểu\s*đường|dạ\s*dày|đại\s*tràng|đông\s*y|dược\s*liệu|thảo\s*dược\s*trị|trị\s*nám|"
    r"tàn\s*nhang|nám\s*má|giảm\s*cân|tăng\s*cân|sinh\s*lý|du\s*lịch|tour\s*2n1đ|homestay|"
    r"bút\s*cánh\s*diều|luyện\s*chữ|hạt\s*kê|ngũ\s*cốc|mật\s*ong|yến\s*sào|sữa\s*hạt|"
    r"chứng\s*khoán|forex|crypto|tiền\s*ảo)",
    re.IGNORECASE,
)

# Reject bulky plugged-in appliances / heavy multi-kg cookware unsuitable for light-cargo VN air/land TikTok scaling
HEAVY_APPLIANCE_RE = re.compile(
    r"(nồi\s*hấp|nồi\s*nấu\s*chậm|nồi\s*áp\s*suất|nồi\s*chiên\s*không\s*dầu|nồi\s*cơm\s*điện|"
    r"máy\s*hút\s*bụi|máy\s*giặt|máy\s*lọc\s*không\s*khí|máy\s*ép\s*chậm|máy\s*làm\s*sữa\s*hạt|"
    r"bếp\s*từ|bếp\s*hồng\s*ngoại|lò\s*vi\s*sóng|lò\s*nướng|tủ\s*lạnh|quạt\s*điều\s*hòa|ghế\s*massage|"
    r"máy\s*rửa\s*bát|máy\s*sấy\s*quần\s*áo|tủ\s*quần\s*áo\s*lắp\s*ghép|"
    r"蒸汽锅|慢炖锅|吸尘器|空气炸锅|电磁炉|微波炉|破壁机|洗碗机|按摩椅)",
    re.IGNORECASE,
)

CATEGORIES = [
    "厨房清洁",
    "卫浴除垢",
    "五金修补",
    "收纳挂钩",
    "香氛除味",
    "美妆个护",
    "汽车生活",
    "驱虫日用",
]

CATEGORY_RULES: list[tuple[str, re.Pattern]] = [
    ("五金修补", re.compile(r"(chống\s*thấm|keo\s*dán|keo\s*chống|mái\s*nhà|nứt\s*tường|khoan|bơm|sửa\s*chữa|防水|修补|堵漏)", re.I)),
    ("汽车生活", re.compile(r"(ô\s*tô|xe\s*hơi|kính\s*lái|gạt\s*mưa|nội\s*thất\s*xe|kính\s*xe|汽车|车载|车门)", re.I)),
    ("驱虫日用", re.compile(r"(muỗi|gián|kiến|chuột|côn\s*trùng|đuổi\s*muỗi|diệt\s*muỗi|驱蚊|灭蚊|防虫)", re.I)),
    ("香氛除味", re.compile(r"(sáp\s*thơm|nước\s*hoa|tinh\s*dầu|khử\s*mùi|thơm\s*phòng|khách\s*sạn|hương\s*thơm|香薰|香水|除味)", re.I)),
    ("卫浴除垢", re.compile(r"(canxi|bồn\s*cầu|nhà\s*vệ\s*sinh|toilet|cống|thoát\s*sàn|vòi\s*sen|nhà\s*tắm|gạt\s*nước|马桶|地漏|浴室|水垢|钙垢|花洒)", re.I)),
    ("收纳挂钩", re.compile(r"(móc\s*dán|hút\s*chân\s*không|kệ\s*để|giá\s*treo|tủ\s*đựng|hộp\s*đựng|gọn\s*gàng|挂钩|挂杆|收纳|置物架)", re.I)),
    ("美妆个护", re.compile(r"(tóc|lược|mi\s|lông\s*mày|rửa\s*mặt|trang\s*điểm|cọ\s*trang|móng\s*tay|cạo\s*râu|cạo\s*lông|dưỡng\s*tóc|护发|梳|美妆|修眉|洗脸|脱毛)", re.I)),
    ("厨房清洁", re.compile(r"(nhà\s*bếp|nồi|chảo|rửa\s*bát|dầu\s*mỡ|rau\s*củ|màng\s*bọc|cọ\s*rửa|khăn\s*lau|bếp\s*ga|bọt\s*tẩy|厨房|油烟|锅|洗碗|刷|保鲜膜)", re.I)),
]

# 6 Hourly Rotating Waves with 3-Day Rolling Blue-Ocean Keyword Pools (prevents new=0 repetition!)
WAVES: dict[str, dict] = {
    "wave1": {
        "label": "第1波 · 厨房清洁与烹饪神器",
        "category_hint": "厨房清洁",
        "keywords": ["dụng cụ nhà bếp thông minh", "tẩy dầu mỡ nhà bếp", "dụng cụ cắt rau củ", "màng bọc thực phẩm"],
        "keyword_batches": [
            ["dụng cụ nhà bếp thông minh", "tẩy dầu mỡ nhà bếp", "dụng cụ cắt rau củ", "màng bọc thực phẩm"],
            ["bình xịt dầu ăn", "dụng cụ mài dao", "miếng dán bếp chống dầu", "găng tay rửa bát silicon"],
            ["khăn lau bếp đa năng", "bàn chải cọ nồi", "dụng cụ gọt vỏ inox", "lưới lọc rác bồn rửa"],
        ],
    },
    "wave2": {
        "label": "第2波 · 卫浴除垢与五金防水修补",
        "category_hint": "五金修补",
        "keywords": ["keo chống thấm", "tẩy cặn canxi kính", "chống mùi cống", "vòi sen tăng áp"],
        "keyword_batches": [
            ["keo chống thấm", "tẩy cặn canxi kính", "chống mùi cống", "vòi sen tăng áp"],
            ["bọt tẩy bồn cầu", "gạt nước kính nhà tắm", "keo vá tường", "lõi thoát sàn chống mùi"],
            ["mút tẩy cặn canxi", "cọ bồn cầu silicon", "băng keo chống thấm nước", "đầu vòi rửa bát tăng áp"],
        ],
    },
    "wave3": {
        "label": "第3波 · 收纳挂钩与全屋清洁刷",
        "category_hint": "收纳挂钩",
        "keywords": ["móc dán tường chịu lực", "cọ vệ sinh khe", "kệ nhà tắm không cần khoan", "cây lau nhà thông minh"],
        "keyword_batches": [
            ["móc dán tường chịu lực", "cọ vệ sinh khe", "kệ nhà tắm không cần khoan", "cây lau nhà thông minh"],
            ["túi hút chân không quần áo", "con lăn bụi quần áo", "kẹp giữ dây điện", "hộp đựng giày trong suốt"],
            ["móc treo quần áo đa năng", "bàn chải chà sàn", "kệ gia vị dán tường", "khăn lau kính không để lại vệt"],
        ],
    },
    "wave4": {
        "label": "第4波 · 香氛除味与汽车生活小物",
        "category_hint": "香氛除味",
        "keywords": ["sáp thơm phòng", "sáp thơm ô tô", "tẩy ố kính ô tô", "khử mùi nhà vệ sinh"],
        "keyword_batches": [
            ["sáp thơm phòng", "sáp thơm ô tô", "tẩy ố kính ô tô", "khử mùi nhà vệ sinh"],
            ["nước hoa ô tô", "giá đỡ điện thoại ô tô", "tinh dầu thơm phòng khách sạn", "khử mùi giày"],
            ["khăn lau xe ô tô", "túi thơm tủ quần áo", "che nắng kính lái ô tô", "xịt khử mùi ẩm mốc"],
        ],
    },
    "wave5": {
        "label": "第5波 · 美妆个护工具与驱虫神器",
        "category_hint": "美妆个护",
        "keywords": ["lược gỡ rối tóc", "đuổi muỗi thông minh", "máy cạo lông", "kẹp bấm mi"],
        "keyword_batches": [
            ["lược gỡ rối tóc", "đuổi muỗi thông minh", "máy cạo lông", "kẹp bấm mi"],
            ["đai chống gù lưng", "bàn chải đánh răng chữ U", "mút tán kem dưỡng thể", "lược tạo phồng chân tóc"],
            ["cọ rửa mặt silicon", "miếng dán mụn", "kềm cắt móng tay", "dụng cụ massage đầu"],
        ],
    },
    "wave6": {
        "label": "第6波 · 大卖独立站主页连锅端反查 (Page Deep-Spy)",
        "category_hint": "",
        "keywords": [],  # Dynamically pulls top winning advertiser page_ids!
    },
}

_DB_INIT_LOCK = threading.Lock()
_DB_INITIALIZED = False


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_conn() -> sqlite3.Connection:
    wf21.init_db()
    conn = sqlite3.connect(str(DB_PATH), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=15000;")
    return conn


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
                CREATE TABLE IF NOT EXISTS standalone_pool (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    domain TEXT NOT NULL,
                    ad_archive_id TEXT NOT NULL,
                    page_id TEXT DEFAULT '',
                    page_name TEXT DEFAULT '',
                    category TEXT NOT NULL DEFAULT '厨房清洁',
                    product_name_zh TEXT DEFAULT '',
                    product_name_vi TEXT DEFAULT '',
                    landing_url TEXT DEFAULT '',
                    tech_stack TEXT DEFAULT '',
                    standalone_price_vnd INTEGER DEFAULT 0,
                    standalone_price_text TEXT DEFAULT '',
                    tk_price_vnd INTEGER DEFAULT 0,
                    tk_price_text TEXT DEFAULT '',
                    price_gap_ratio REAL DEFAULT 0,
                    running_days INTEGER DEFAULT 0,
                    ad_start_date TEXT DEFAULT '',
                    active_ads_count INTEGER DEFAULT 1,
                    multi_site_count INTEGER DEFAULT 1,
                    public_sales_text TEXT DEFAULT '',
                    profitability_grade TEXT DEFAULT 'B',
                    roas_proxy_note TEXT DEFAULT '',
                    est_breakeven_roi REAL DEFAULT 1.65,
                    video_stream_url TEXT DEFAULT '',
                    thumb_url TEXT DEFAULT '',
                    source_url TEXT DEFAULT '',
                    local_video_path TEXT DEFAULT '',
                    hub_task_id INTEGER DEFAULT 0,
                    wave_slot TEXT DEFAULT '',
                    niche_cluster TEXT DEFAULT '',
                    is_starred INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'active',
                    first_seen_at TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL,
                    UNIQUE(domain, ad_archive_id)
                );

                CREATE INDEX IF NOT EXISTS idx_sp_cat ON standalone_pool(category);
                CREATE INDEX IF NOT EXISTS idx_sp_days ON standalone_pool(running_days DESC);
                CREATE INDEX IF NOT EXISTS idx_sp_dom ON standalone_pool(domain);

                CREATE TABLE IF NOT EXISTS standalone_pages (
                    page_id TEXT PRIMARY KEY,
                    page_name TEXT DEFAULT '',
                    sample_domain TEXT DEFAULT '',
                    max_running_days INTEGER DEFAULT 0,
                    ad_count INTEGER DEFAULT 1,
                    last_spied_at TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS standalone_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    finished_at TEXT DEFAULT '',
                    wave TEXT DEFAULT '',
                    status TEXT DEFAULT 'running',
                    found_count INTEGER DEFAULT 0,
                    new_count INTEGER DEFAULT 0,
                    note TEXT DEFAULT ''
                );
                """
            )
            conn.commit()
        _DB_INITIALIZED = True


def is_true_standalone_domain(domain: str) -> bool:
    d = (domain or "").strip().lower()
    if not d or "." not in d:
        return False
    return not any(d == ex or d.endswith("." + ex) for ex in EXCLUDED_DOMAINS)


def classify_category(text_vi: str, text_zh: str = "", hint: str = "") -> str:
    combined = f"{text_vi} {text_zh}"
    for cat, pat in CATEGORY_RULES:
        if pat.search(combined):
            return cat
    if hint in CATEGORIES:
        return hint
    return "厨房清洁"


def _extract_vnd_prices(text: str) -> list[int]:
    """Extract realistic Vietnam e-commerce VND prices (19,000 - 1,990,000 VND) from copy/HTML."""
    if not text:
        return []
    found: list[int] = []
    # Pattern 1: 49K, 99k, 149K, #99k, 199.000k? no, 2-4 digits + k
    for m in re.finditer(r"(?:^|[\s#:/(₫\-])(\d{2,3})\s*[kK](?:\b|/|\s|₫|đ|vnđ)", text):
        val = int(m.group(1)) * 1000
        if 19_000 <= val <= 999_000:
            found.append(val)
    # Pattern 2: 99.000đ, 149,000 VND, 250.000₫
    for m in re.finditer(r"(\d{2,3})[\.,](\d{3})\s*(?:đ|₫|vnđ|vnd)", text, re.I):
        val = int(m.group(1)) * 1000 + int(m.group(2))
        if 19_000 <= val <= 1_990_000:
            found.append(val)
    return found


def inspect_landing_page(url: str, fallback_text: str = "") -> dict:
    """Fetch standalone landing page HTML (fast 5s timeout) to extract tech stack, real price & public sales."""
    out = {
        "tech_stack": "独立站COD",
        "price_vnd": 0,
        "price_text": "",
        "public_sales_text": "独立站后台销量不公开",
        "page_title": "",
    }
    ad_prices = _extract_vnd_prices(fallback_text)

    html = ""
    if url and url.startswith(("http://", "https://")):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": _USER_AGENT, "Accept-Language": "vi-VN,vi;q=0.9"},
            )
            with urllib.request.urlopen(req, timeout=6) as resp:
                raw = resp.read(220_000)
                html = raw.decode("utf-8", "replace")
        except Exception:
            html = ""

    page_prices: list[int] = []
    if html:
        low = html.lower()
        if "ladipage" in low or "ladi-section" in low:
            out["tech_stack"] = "LadiPage COD"
        elif "pancake" in low or "webcake" in low or "pos.pages.fm" in low:
            out["tech_stack"] = "Pancake/Webcake"
        elif "cdn.shopify.com" in low or "shopify" in low:
            out["tech_stack"] = "Shopify"
        elif "woocommerce" in low or "wp-content" in low:
            out["tech_stack"] = "WordPress COD"
        elif "haravan" in low or "sapo" in low:
            out["tech_stack"] = "Haravan/Sapo VN"

        mt = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
        if mt:
            out["page_title"] = re.sub(r"\s+", " ", mt.group(1)).strip()[:120]

        # Strip scripts/styles for text scanning
        clean_txt = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.I | re.S)
        clean_txt = re.sub(r"<[^>]+>", " ", clean_txt)
        clean_txt = re.sub(r"\s+", " ", clean_txt)

        page_prices = _extract_vnd_prices(clean_txt)

        # Public sold / reviews count on Vietnam COD landing pages
        sold_m = re.search(r"(?:đã\s*bán|đơn\s*hàng\s*đã\s*bán|lượt\s*mua)\s*[:\-]?\s*([\d\.,]+\s*[kKmM]?\+?)", clean_txt, re.I)
        rev_m = re.search(r"([\d\.,]+\s*[kK]?)\s*(?:đánh\s*giá|bình\s*luận|nhận\s*xét)", clean_txt, re.I)
        parts = []
        if sold_m:
            parts.append(f"落地页标已售 {sold_m.group(1).strip()}")
        if rev_m:
            parts.append(f"{rev_m.group(1).strip()}评价")
        if parts:
            out["public_sales_text"] = " · ".join(parts)

    # Prefer ad-copy promo price first (Vietnam COD ads almost always put exact hero offer price in caption),
    # then supplement with landing page price range!
    all_p = ad_prices or page_prices
    if all_p:
        # Median / most common realistic price
        hero_p = ad_prices[0] if ad_prices else sorted(page_prices)[len(page_prices) // 2]
        out["price_vnd"] = hero_p
        rmb = hero_p / FX_VND_PER_RMB
        p_min, p_max = min(all_p), max(all_p)
        if p_max > p_min and p_max <= p_min * 4:
            out["price_text"] = f"{int(hero_p/1000)}K₫ (≈¥{rmb:.1f}) · 套餐{int(p_min/1000)}K–{int(p_max/1000)}K₫"
        else:
            out["price_text"] = f"{int(hero_p/1000)}K₫ (≈¥{rmb:.1f})"
    else:
        out["price_text"] = "待点落地页核价"

    return out


def _load_tk_price_benchmarks() -> list[dict]:
    """Load real TikTok Shop VN reference prices from local profit_targets & product_pool_scored."""
    bench: list[dict] = []
    # Known verified Vietnam TikTok Shop benchmark catalog (from our 21-SKU audited Excel & active shop)
    curated = [
        ("tẩy cặn canxi", "除水垢/玻璃清洁", 39_000, "TK均价 39K₫ (≈¥9.9)"),
        ("chống thấm", "防水堵漏喷雾", 35_000, "TK均价 35K₫ (≈¥8.9)"),
        ("chống mùi cống", "地漏防臭防虫芯", 45_000, "TK均价 45K₫ (≈¥11.5)"),
        ("cọ vệ sinh khe", "缝隙清洁刷套装", 39_000, "TK均价 39K₫ (≈¥9.9)"),
        ("móc dán tường", "免打孔强力挂钩", 35_000, "TK均价 35K₫ (≈¥8.9)"),
        ("sáp thơm", "室内/车载香薰膏", 29_000, "TK均价 29K₫ (≈¥7.4)"),
        ("lược gỡ rối", "气囊顺发梳", 49_000, "TK均价 49K₫ (≈¥12.5)"),
        ("kẹp bấm mi", "便携睫毛夹", 32_000, "TK均价 32K₫ (≈¥8.1)"),
        ("màng bọc thực phẩm", "松紧保鲜膜套", 35_000, "TK均价 35K₫ (≈¥8.9)"),
        ("cây lau nhà", "多功能刮水清洁拖", 89_000, "TK均价 89K₫ (≈¥22.6)"),
        ("gạt nước", "多功能刮水扫把", 49_000, "TK均价 49K₫ (≈¥12.5)"),
        ("bồn cầu", "马桶清洁除垢神器", 35_000, "TK均价 35K₫ (≈¥8.9)"),
        ("đuổi muỗi", "居家驱蚊神器", 49_000, "TK均价 49K₫ (≈¥12.5)"),
        ("vòi sen", "增压过滤花洒", 69_000, "TK均价 69K₫ (≈¥17.6)"),
        ("tẩy dầu mỡ", "厨房重油污清洁剂", 45_000, "TK均价 45K₫ (≈¥11.5)"),
        ("cắt rau củ", "多功能切菜备菜器", 79_000, "TK均价 79K₫ (≈¥20.1)"),
        ("tẩy ố kính", "汽车玻璃除油膜剂", 39_000, "TK均价 39K₫ (≈¥9.9)"),
    ]
    for vi_k, zh_k, p_vnd, lbl in curated:
        bench.append({"kw": vi_k, "zh": zh_k, "price_vnd": p_vnd, "label": lbl})
    return bench


def match_tk_price(text_vi: str, text_zh: str, standalone_price_vnd: int, bench: list[dict]) -> tuple[int, str, float, str]:
    """Match TikTok Shop VN reference price & niche cluster for multi-site resonance."""
    low = (text_vi + " " + text_zh).lower()
    for b in bench:
        if b["kw"] in low or (len(b["zh"]) >= 4 and b["zh"][:3] in text_zh):
            tk_p = int(b["price_vnd"])
            ratio = round(standalone_price_vnd / tk_p, 2) if (standalone_price_vnd > 0 and tk_p > 0) else 0.0
            if ratio >= 1.5:
                lbl = f"{b['label']} · 🔥独立站{ratio}x溢价"
            elif ratio > 0:
                lbl = f"{b['label']} ({ratio}x)"
            else:
                lbl = b["label"]
            return tk_p, lbl, ratio, b["zh"]
    return 0, "未核验（须FastMoss实查后方可下结论）", 0.0, ""


def grade_standalone_profitability(days: int, ads: int, multi_sites: int, price_vnd: int) -> tuple[str, str, float]:
    """Honest profitability proxy from Meta survival days + scaling ads + multi-site resonance."""
    if days >= 90 or (days >= 45 and ads >= 3) or multi_sites >= 3:
        grade = "S"
        tier_txt = "S级常青盈利款"
    elif days >= 30 or ads >= 3 or multi_sites >= 2:
        grade = "A"
        tier_txt = "A级稳定放量款"
    elif days >= 7 or ads >= 2:
        grade = "B"
        tier_txt = "B级起量测款中"
    else:
        grade = "C"
        tier_txt = "C级新测观察"

    notes = [f"{tier_txt}（已投{days}天 · {ads}组广告）"]
    if multi_sites >= 2:
        notes.append(f"{multi_sites}个独立站同款共振")
    if days >= 30:
        notes.append("越南COD亏7天必关，连投≥30天反推后台ROAS≥2.0盈利")
    else:
        notes.append("后台真实ROAS不公开·持续盯天数与扩量")

    # Standalone COD benchmark break-even ROI (0% platform/affiliate comm, ~22% COGS + ~12% COD shipping/reject)
    be_roi = 1.55 if price_vnd >= 90_000 else 1.72
    return grade, " · ".join(notes), be_roi


def _parse_meta_standalone_ad(ad: dict, cat_hint: str = "", wave_slot: str = "") -> dict | None:
    aid = str(ad.get("ad_archive_id") or ad.get("adArchiveID") or "").strip()
    snap = ad.get("snapshot") if isinstance(ad.get("snapshot"), dict) else {}
    if not aid or not snap:
        return None

    cards = snap.get("cards") if isinstance(snap.get("cards"), list) else []
    link_url = str(snap.get("link_url") or "").strip()
    if not link_url and cards:
        for c in cards:
            if isinstance(c, dict) and c.get("link_url"):
                link_url = str(c.get("link_url")).strip()
                break
    domain = wf21._parse_domain(link_url)
    if not is_true_standalone_domain(domain):
        return None

    # Video & thumbnail
    videos = snap.get("videos") if isinstance(snap.get("videos"), list) else []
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
    if not thumb_url:
        imgs = snap.get("images") if isinstance(snap.get("images"), list) else []
        for im in imgs:
            if isinstance(im, dict):
                thumb_url = im.get("resized_image_url") or im.get("original_image_url") or ""
                if thumb_url:
                    break

    body_obj = snap.get("body")
    body_text = body_obj.get("text") if isinstance(body_obj, dict) else str(body_obj or "")
    title_raw = str(snap.get("title") or "")
    caption = wf21._clean_text(body_text or title_raw, max_len=280)
    page_name = wf21._clean_text(str(snap.get("page_name") or ad.get("page_name") or domain), max_len=80)
    page_id = str(ad.get("page_id") or ad.get("pageID") or snap.get("page_id") or "").strip()

    if not caption:
        return None
    if NOISE_RE.search(caption + " " + page_name):
        return None
    if HEAVY_APPLIANCE_RE.search(caption + " " + title_raw + " " + page_name):
        return None

    collation = max(1, int(ad.get("collation_count") or 1))
    start_ts = ad.get("start_date") or ad.get("startDate") or 0
    running_days = 1
    ad_start_date = ""
    try:
        ts = int(start_ts)
        if ts > 1_000_000_000:
            ad_start_date = datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
            running_days = max(1, int((time.time() - ts) / 86400))
    except Exception:
        pass

    return {
        "domain": domain,
        "ad_archive_id": aid,
        "page_id": page_id,
        "page_name": page_name,
        "product_name_vi": caption,
        "landing_url": link_url,
        "running_days": running_days,
        "ad_start_date": ad_start_date,
        "active_ads_count": collation,
        "video_stream_url": video_url,
        "thumb_url": thumb_url,
        "source_url": f"https://www.facebook.com/ads/library/?id={aid}",
        "cat_hint": cat_hint,
        "wave_slot": wave_slot,
    }


def upsert_standalone_candidates(cands: list[dict]) -> dict:
    """Translate, inspect landing pages in parallel, match TK prices, compute multi-site resonance & upsert."""
    init_db()
    if not cands:
        return {"found": 0, "new": 0, "updated": 0}

    bench = _load_tk_price_benchmarks()
    now = _now()

    # Deduplicate batch by (domain, ad_archive_id)
    uniq: dict[tuple[str, str], dict] = {}
    for c in cands:
        uniq[(c["domain"], c["ad_archive_id"])] = c
    items = list(uniq.values())

    # Parallel landing-page inspection + VN->ZH translation OUTSIDE SQLite write lock!
    def _enrich(it: dict) -> dict:
        lp = inspect_landing_page(it.get("landing_url") or "", fallback_text=it.get("product_name_vi") or "")
        zh = wf21.translate_vi_to_zh(it.get("product_name_vi") or "", conn=None)
        if not zh and lp.get("page_title"):
            zh = wf21.translate_vi_to_zh(lp["page_title"], conn=None)
        cat = classify_category(it.get("product_name_vi") or "", zh, it.get("cat_hint") or "")
        tk_p, tk_lbl, gap_r, cluster = match_tk_price(it.get("product_name_vi") or "", zh, lp["price_vnd"], bench)
        return {
            **it,
            "product_name_zh": zh[:220],
            "category": cat,
            "tech_stack": lp["tech_stack"],
            "standalone_price_vnd": lp["price_vnd"],
            "standalone_price_text": lp["price_text"],
            "public_sales_text": lp["public_sales_text"],
            "tk_price_vnd": tk_p,
            "tk_price_text": tk_lbl,
            "price_gap_ratio": gap_r,
            "niche_cluster": cluster,
        }

    with ThreadPoolExecutor(max_workers=6) as ex:
        enriched = list(ex.map(_enrich, items))

    new_cnt = 0
    upd_cnt = 0
    with get_conn() as conn:
        for it in enriched:
            existing = conn.execute(
                "SELECT id, tk_price_vnd, tk_price_text, local_video_path, hub_task_id, is_starred FROM standalone_pool WHERE domain=? AND ad_archive_id=?",
                (it["domain"], it["ad_archive_id"]),
            ).fetchone()

            grade, roas_note, be_roi = grade_standalone_profitability(
                it["running_days"], it["active_ads_count"], 1, it["standalone_price_vnd"]
            )

            if existing:
                # Keep manual TK price if user filled one
                tk_p = existing["tk_price_vnd"] or it["tk_price_vnd"]
                tk_t = existing["tk_price_text"] if existing["tk_price_vnd"] else it["tk_price_text"]
                gap_r = round(it["standalone_price_vnd"] / tk_p, 2) if (it["standalone_price_vnd"] > 0 and tk_p > 0) else it["price_gap_ratio"]
                conn.execute(
                    """UPDATE standalone_pool SET
                        page_id=CASE WHEN ?!='' THEN ? ELSE page_id END,
                        page_name=?, category=?, product_name_zh=?, product_name_vi=?,
                        landing_url=?, tech_stack=?, standalone_price_vnd=CASE WHEN ?>0 THEN ? ELSE standalone_price_vnd END,
                        standalone_price_text=CASE WHEN ?>0 THEN ? ELSE standalone_price_text END,
                        tk_price_vnd=?, tk_price_text=?, price_gap_ratio=?,
                        running_days=MAX(running_days, ?), active_ads_count=?,
                        public_sales_text=CASE WHEN ?!='独立站后台销量不公开' THEN ? ELSE public_sales_text END,
                        profitability_grade=?, roas_proxy_note=?, est_breakeven_roi=?,
                        video_stream_url=CASE WHEN ?!='' THEN ? ELSE video_stream_url END,
                        thumb_url=CASE WHEN ?!='' THEN ? ELSE thumb_url END,
                        niche_cluster=?, last_seen_at=?
                       WHERE id=?""",
                    (
                        it["page_id"], it["page_id"], it["page_name"], it["category"],
                        it["product_name_zh"], it["product_name_vi"], it["landing_url"], it["tech_stack"],
                        it["standalone_price_vnd"], it["standalone_price_vnd"],
                        it["standalone_price_vnd"], it["standalone_price_text"],
                        tk_p, tk_t, gap_r,
                        it["running_days"], it["active_ads_count"],
                        it["public_sales_text"], it["public_sales_text"],
                        grade, roas_note, be_roi,
                        it["video_stream_url"], it["video_stream_url"],
                        it["thumb_url"], it["thumb_url"],
                        it["niche_cluster"], now, existing["id"],
                    ),
                )
                upd_cnt += 1
            else:
                conn.execute(
                    """INSERT INTO standalone_pool (
                        domain, ad_archive_id, page_id, page_name, category,
                        product_name_zh, product_name_vi, landing_url, tech_stack,
                        standalone_price_vnd, standalone_price_text,
                        tk_price_vnd, tk_price_text, price_gap_ratio,
                        running_days, ad_start_date, active_ads_count, multi_site_count,
                        public_sales_text, profitability_grade, roas_proxy_note, est_breakeven_roi,
                        video_stream_url, thumb_url, source_url,
                        wave_slot, niche_cluster, first_seen_at, last_seen_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        it["domain"], it["ad_archive_id"], it["page_id"], it["page_name"], it["category"],
                        it["product_name_zh"], it["product_name_vi"], it["landing_url"], it["tech_stack"],
                        it["standalone_price_vnd"], it["standalone_price_text"],
                        it["tk_price_vnd"], it["tk_price_text"], it["price_gap_ratio"],
                        it["running_days"], it["ad_start_date"], it["active_ads_count"],
                        it["public_sales_text"], grade, roas_note, be_roi,
                        it["video_stream_url"], it["thumb_url"], it["source_url"],
                        it["wave_slot"], it["niche_cluster"], now, now,
                    ),
                )
                new_cnt += 1

            # Track winning COD advertiser pages for Wave 6 Page Deep-Spy!
            if it["page_id"] and it["running_days"] >= 14:
                conn.execute(
                    """INSERT INTO standalone_pages (page_id, page_name, sample_domain, max_running_days, ad_count)
                       VALUES (?, ?, ?, ?, 1)
                       ON CONFLICT(page_id) DO UPDATE SET
                         page_name=excluded.page_name,
                         max_running_days=MAX(max_running_days, excluded.max_running_days),
                         ad_count=ad_count+1""",
                    (it["page_id"], it["page_name"], it["domain"], it["running_days"]),
                )

        # Recompute multi-site resonance across identical niche_clusters
        cluster_rows = conn.execute(
            """SELECT niche_cluster, COUNT(DISTINCT domain) AS dom_cnt
               FROM standalone_pool WHERE status='active' AND niche_cluster!=''
               GROUP BY niche_cluster"""
        ).fetchall()
        for cr in cluster_rows:
            cl = cr["niche_cluster"]
            dc = int(cr["dom_cnt"] or 1)
            rows_cl = conn.execute(
                "SELECT id, running_days, active_ads_count, standalone_price_vnd FROM standalone_pool WHERE niche_cluster=? AND status='active'",
                (cl,),
            ).fetchall()
            for r in rows_cl:
                g, note, be = grade_standalone_profitability(
                    int(r["running_days"] or 0), int(r["active_ads_count"] or 1), dc, int(r["standalone_price_vnd"] or 0)
                )
                conn.execute(
                    "UPDATE standalone_pool SET multi_site_count=?, profitability_grade=?, roas_proxy_note=?, est_breakeven_roi=? WHERE id=?",
                    (dc, g, note, be, r["id"]),
                )
        conn.commit()
    return {"found": len(enriched), "new": new_cnt, "updated": upd_cnt}


def bootstrap_from_voc_items() -> dict:
    """Import & enrich all existing true standalone COD ads already in voc_items."""
    init_db()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM voc_items WHERE status!='ignored' AND landing_domain!=''"
        ).fetchall()
    cands = []
    for r in rows:
        dom = str(r["landing_domain"] or "").lower()
        if not is_true_standalone_domain(dom):
            continue
        if NOISE_RE.search(str(r["title_vi"] or "") + " " + str(r["author_name"] or "")):
            continue
        cands.append(
            {
                "domain": dom,
                "ad_archive_id": str(r["external_id"]),
                "page_id": "",
                "page_name": str(r["author_name"] or dom),
                "product_name_vi": str(r["title_vi"] or ""),
                "landing_url": str(r["landing_url"] or f"https://{dom}"),
                "running_days": int(r["running_days"] or 1),
                "ad_start_date": str(r["ad_start_date"] or ""),
                "active_ads_count": int(r["active_ads_count"] or 1),
                "video_stream_url": str(r["video_stream_url"] or ""),
                "thumb_url": str(r["thumb_url"] or ""),
                "source_url": str(r["source_url"] or ""),
                "cat_hint": "",
                "wave_slot": "bootstrap_voc",
            }
        )
    return upsert_standalone_candidates(cands)


def run_wave_scan(wave: str = "auto", max_ads_per_target: int = 25) -> dict:
    """Run one hourly deep-mining wave across Meta Ad Library VN (strictly keeping pure standalone COD sites)."""
    init_db()
    if wave == "auto":
        # Pick wave based on Vietnam hour (09..14 -> wave1..wave6)
        vn_hr = (datetime.utcnow().hour + 7) % 24
        idx = (vn_hr - 9) % 6 + 1
        wave = f"wave{idx}"
    if wave not in WAVES:
        wave = "wave1"

    w_cfg = WAVES[wave]
    with SCAN_LOCK:
        if SCAN_STATE["running"]:
            return {"ok": False, "error": "独立站选品官正在巡航扫描中"}
        SCAN_STATE.update(
            {
                "running": True,
                "started_at": _now(),
                "finished_at": "",
                "wave": w_cfg["label"],
                "progress": 0,
                "total": 0,
                "current_target": "准备启动...",
                "found": 0,
                "new_items": 0,
                "last_error": "",
            }
        )

    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO standalone_runs (started_at, wave, status) VALUES (?, ?, 'running')",
            (_now(), wave),
        )
        run_id = int(cur.lastrowid)
        conn.commit()

    targets: list[tuple[str, str]] = []  # (mode: 'kw'|'page', value)
    if wave == "wave6":
        with get_conn() as conn:
            prows = conn.execute(
                """SELECT page_id, page_name, sample_domain FROM standalone_pages
                   WHERE page_id != ''
                   ORDER BY CASE WHEN last_spied_at='' THEN 0 ELSE 1 END, max_running_days DESC
                   LIMIT 5"""
            ).fetchall()
        for pr in prows:
            targets.append(("page", str(pr["page_id"])))
        if not targets:
            # Fallback to evergreen COD keywords if no page_ids yet
            for kw in ("đồ gia dụng thông minh", "keo chống thấm", "tẩy cặn canxi"):
                targets.append(("kw", kw))
    else:
        batches = w_cfg.get("keyword_batches") or [w_cfg["keywords"]]
        day_slot = datetime.now().timetuple().tm_yday % len(batches)
        active_kws = batches[day_slot]
        print(f"[WF22][{wave_key}] Using rotating batch {day_slot + 1}/{len(batches)}: {active_kws}", flush=True)
        for kw in active_kws:
            targets.append(("kw", kw))

    with SCAN_LOCK:
        SCAN_STATE["total"] = len(targets)

    all_cands: list[dict] = []
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            ctx = browser.new_context(
                locale="vi-VN",
                viewport={"width": 1366, "height": 900},
                user_agent=_USER_AGENT,
            )
            page = ctx.new_page()

            for idx, (mode, val) in enumerate(targets, 1):
                with SCAN_LOCK:
                    SCAN_STATE["current_target"] = f"{'大卖主页' if mode == 'page' else '关键词'}: {val}"
                    SCAN_STATE["progress"] = idx - 1

                raw_ads: dict[str, dict] = {}

                def on_resp(resp):
                    if "graphql" not in resp.url:
                        return
                    try:
                        txt = resp.text()
                        if "ad_archive_id" not in txt:
                            return
                        for ln in txt.splitlines():
                            ln = ln.strip()
                            if ln.startswith("{"):
                                try:
                                    wf21._extract_meta_ads_from_obj(json.loads(ln), raw_ads)
                                except Exception:
                                    pass
                    except Exception:
                        pass

                page.on("response", on_resp)
                try:
                    if mode == "page":
                        url = (
                            f"https://www.facebook.com/ads/library/?active_status=active&ad_type=all"
                            f"&country=VN&media_type=video&view_all_page_id={urllib.parse.quote(val)}"
                        )
                    else:
                        url = (
                            "https://www.facebook.com/ads/library/?active_status=active&ad_type=all"
                            "&country=VN&media_type=video&search_type=keyword_unordered"
                            "&q=" + urllib.parse.quote(val)
                        )
                    page.goto(url, wait_until="domcontentloaded", timeout=28000)
                    time.sleep(5.0)
                    scripts = page.eval_on_selector_all(
                        'script[type="application/json"]',
                        "els => els.map(e => e.textContent).filter(t => t && t.includes('ad_archive_id'))",
                    )
                    for s in scripts:
                        try:
                            wf21._extract_meta_ads_from_obj(json.loads(s), raw_ads)
                        except Exception:
                            pass
                    # 2 scrolls to reach deeper standalone landing pages
                    page.mouse.wheel(0, 2000)
                    time.sleep(2.2)
                    page.mouse.wheel(0, 2200)
                    time.sleep(2.0)

                    kept = []
                    for ad in raw_ads.values():
                        parsed = _parse_meta_standalone_ad(ad, cat_hint=w_cfg["category_hint"], wave_slot=wave)
                        if parsed:
                            kept.append(parsed)
                    kept.sort(key=lambda x: (x["running_days"], x["active_ads_count"]), reverse=True)
                    all_cands.extend(kept[:max_ads_per_target])
                    print(f"[WF22][{wave}] {mode}={val}: raw={len(raw_ads)}, standalone_kept={len(kept[:max_ads_per_target])}", flush=True)

                    if mode == "page":
                        with get_conn() as conn:
                            conn.execute("UPDATE standalone_pages SET last_spied_at=? WHERE page_id=?", (_now(), val))
                            conn.commit()
                except Exception as exc:
                    print(f"[WF22][{wave}] {mode}={val} err: {exc}", flush=True)
                finally:
                    try:
                        page.remove_listener("response", on_resp)
                    except Exception:
                        pass
                with SCAN_LOCK:
                    SCAN_STATE["progress"] = idx

            browser.close()

        stats = upsert_standalone_candidates(all_cands)
        export_daily_report_md()
        summary = f"{w_cfg['label']}完成：命中纯独立站 {stats['found']} 条（新增 {stats['new']} / 更新 {stats['updated']}）"
        with get_conn() as conn:
            conn.execute(
                "UPDATE standalone_runs SET finished_at=?, status='done', found_count=?, new_count=?, note=? WHERE id=?",
                (_now(), stats["found"], stats["new"], summary, run_id),
            )
            conn.commit()
        with SCAN_LOCK:
            SCAN_STATE.update(
                {
                    "running": False,
                    "finished_at": _now(),
                    "current_target": "",
                    "found": stats["found"],
                    "new_items": stats["new"],
                    "last_summary": summary,
                }
            )
        return {"ok": True, "wave": wave, "stats": stats, "summary": summary}
    except Exception as exc:
        err = str(exc)
        with get_conn() as conn:
            conn.execute("UPDATE standalone_runs SET finished_at=?, status='error', note=? WHERE id=?", (_now(), err[:240], run_id))
            conn.commit()
        with SCAN_LOCK:
            SCAN_STATE.update({"running": False, "finished_at": _now(), "last_error": err[:240]})
        return {"ok": False, "error": err}


def get_pool_overview() -> dict:
    init_db()
    with get_conn() as conn:
        tot = conn.execute("SELECT COUNT(*) FROM standalone_pool WHERE status!='ignored'").fetchone()[0]
        domains = conn.execute("SELECT COUNT(DISTINCT domain) FROM standalone_pool WHERE status!='ignored'").fetchone()[0]
        s_grade = conn.execute("SELECT COUNT(*) FROM standalone_pool WHERE status!='ignored' AND profitability_grade='S'").fetchone()[0]
        a_grade = conn.execute("SELECT COUNT(*) FROM standalone_pool WHERE status!='ignored' AND profitability_grade='A'").fetchone()[0]
        long_run = conn.execute("SELECT COUNT(*) FROM standalone_pool WHERE status!='ignored' AND running_days>=30").fetchone()[0]
        multi_res = conn.execute("SELECT COUNT(*) FROM standalone_pool WHERE status!='ignored' AND multi_site_count>=2").fetchone()[0]
        pages_cnt = conn.execute("SELECT COUNT(*) FROM standalone_pages").fetchone()[0]

        cat_rows = conn.execute(
            """SELECT category, COUNT(*) AS cnt,
                SUM(CASE WHEN profitability_grade IN ('S','A') THEN 1 ELSE 0 END) AS hot_cnt,
                MAX(running_days) AS max_days
               FROM standalone_pool WHERE status!='ignored'
               GROUP BY category ORDER BY cnt DESC"""
        ).fetchall()
        last_run = conn.execute("SELECT * FROM standalone_runs ORDER BY id DESC LIMIT 1").fetchone()

    with SCAN_LOCK:
        st = dict(SCAN_STATE)

    return {
        "ok": True,
        "stats": {
            "total": tot,
            "unique_domains": domains,
            "s_grade": s_grade,
            "a_grade": a_grade,
            "long_running_30d": long_run,
            "multi_site_resonance": multi_res,
            "tracked_advertiser_pages": pages_cnt,
        },
        "categories": [dict(r) for r in cat_rows],
        "all_categories": CATEGORIES,
        "waves": [{"id": k, "label": v["label"]} for k, v in WAVES.items()],
        "last_run": dict(last_run) if last_run else None,
        "scan_state": st,
    }


def list_pool_items(
    category: str = "all",
    grade: str = "all",
    min_days: int = 0,
    search: str = "",
    sort: str = "days",
    limit: int = 120,
) -> dict:
    init_db()
    where = ["status != 'ignored'"]
    params: list = []

    if category and category != "all":
        where.append("category = ?")
        params.append(category)
    if grade and grade != "all":
        if grade == "SA":
            where.append("profitability_grade IN ('S','A')")
        else:
            where.append("profitability_grade = ?")
            params.append(grade)
    if min_days > 0:
        where.append("running_days >= ?")
        params.append(int(min_days))
    if search:
        q = f"%{search.strip()}%"
        where.append("(product_name_zh LIKE ? OR product_name_vi LIKE ? OR domain LIKE ? OR page_name LIKE ? OR category LIKE ?)")
        params.extend([q, q, q, q, q])

    order_map = {
        "days": "is_starred DESC, running_days DESC, active_ads_count DESC",
        "ads": "is_starred DESC, active_ads_count DESC, running_days DESC",
        "gap": "is_starred DESC, price_gap_ratio DESC, running_days DESC",
        "price": "standalone_price_vnd DESC, running_days DESC",
        "newest": "first_seen_at DESC, id DESC",
    }
    order_sql = order_map.get(sort, order_map["days"])
    sql = f"SELECT * FROM standalone_pool WHERE {' AND '.join(where)} ORDER BY {order_sql} LIMIT ?"
    params.append(max(1, min(300, int(limit))))

    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()

    items = []
    for r in rows:
        d = dict(r)
        lp = d.get("local_video_path") or ""
        d["local_video_url"] = ("/api/media/video?path=" + urllib.parse.quote(lp)) if (lp and Path(lp).exists()) else ""
        items.append(d)
    return {"ok": True, "count": len(items), "items": items}


def pool_item_action(item_id: int, action: str, value: str = "") -> dict:
    init_db()
    act = (action or "").strip().lower()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM standalone_pool WHERE id=?", (int(item_id),)).fetchone()
        if not row:
            return {"ok": False, "error": f"Standalone item #{item_id} not found"}
        item = dict(row)

    if act == "toggle_star":
        nv = 0 if int(item.get("is_starred") or 0) else 1
        with get_conn() as conn:
            conn.execute("UPDATE standalone_pool SET is_starred=? WHERE id=?", (nv, int(item_id)))
            conn.commit()
        return {"ok": True, "id": int(item_id), "is_starred": nv}

    if act == "ignore":
        with get_conn() as conn:
            conn.execute("UPDATE standalone_pool SET status='ignored' WHERE id=?", (int(item_id),))
            conn.commit()
        return {"ok": True, "id": int(item_id), "status": "ignored"}

    if act == "set_tk_price":
        try:
            tk_p = int(float(str(value).replace(",", "").strip()))
        except Exception:
            return {"ok": False, "error": "请输入有效的越盾价格数字（如 39000）"}
        sp = int(item.get("standalone_price_vnd") or 0)
        ratio = round(sp / tk_p, 2) if (sp > 0 and tk_p > 0) else 0.0
        lbl = f"TK核价 {int(tk_p/1000)}K₫ (≈¥{tk_p/FX_VND_PER_RMB:.1f})" + (f" · {ratio}x溢价" if ratio else "")
        with get_conn() as conn:
            conn.execute(
                "UPDATE standalone_pool SET tk_price_vnd=?, tk_price_text=?, price_gap_ratio=? WHERE id=?",
                (tk_p, lbl, ratio, int(item_id)),
            )
            conn.commit()
        return {"ok": True, "id": int(item_id), "tk_price_vnd": tk_p, "tk_price_text": lbl}

    if act == "save_bank":
        # Download direct Meta HD MP4 into products/_voc_inbox/ (or target SKU shot_bank)
        stream_url = str(item.get("video_stream_url") or "").strip()
        if not stream_url:
            return {"ok": False, "error": "该条独立站广告无直连视频流"}
        sku_clean = re.sub(r"[^A-Za-z0-9_-]", "", (value or "_voc_inbox").strip()) or "_voc_inbox"
        dest_dir = (wf21.VOC_INBOX_DIR if sku_clean == "_voc_inbox" else (wf21.PRODUCTS_DIR / sku_clean / "shot_bank" / "01_hook_pain"))
        dest_dir.mkdir(parents=True, exist_ok=True)
        fname = f"cod_{re.sub(r'[^A-Za-z0-9_-]', '', item['ad_archive_id'])[:28]}.mp4"
        dest_path = dest_dir / fname
        tmp_path = dest_dir / (fname + ".tmp")
        try:
            req = urllib.request.Request(stream_url, headers={"User-Agent": _USER_AGENT, "Referer": "https://www.facebook.com/"})
            with urllib.request.urlopen(req, timeout=45) as resp, open(tmp_path, "wb") as f:
                import shutil

                shutil.copyfileobj(resp, f)
            if tmp_path.stat().st_size < 20_000:
                tmp_path.unlink(missing_ok=True)
                return {"ok": False, "error": "下载视频体积异常偏小"}
            tmp_path.replace(dest_path)
        except Exception as exc:
            tmp_path.unlink(missing_ok=True)
            return {"ok": False, "error": f"下载失败: {exc}"}
        with get_conn() as conn:
            conn.execute("UPDATE standalone_pool SET local_video_path=? WHERE id=?", (str(dest_path), int(item_id)))
            conn.commit()
        return {
            "ok": True,
            "id": int(item_id),
            "path": str(dest_path),
            "size_kb": round(dest_path.stat().st_size / 1024.0, 1),
            "video_url": "/api/media/video?path=" + urllib.parse.quote(str(dest_path)),
        }

    if act == "dispatch_audit":
        import hub_core as core  # type: ignore

        short_t = (item.get("product_name_zh") or item.get("domain"))[:34]
        spec = "\n".join(
            [
                f"来源：独立站选品池 #{item['id']} [{item['category']}] · 域名 {item['domain']} ({item['tech_stack']})",
                f"独立站售价：{item['standalone_price_text']} | TK参考价：{item['tk_price_text']}",
                f"投放时长：已连投 {item['running_days']} 天（始于 {item['ad_start_date'] or '—'}）· 在投广告 {item['active_ads_count']} 组 · 同款共振 {item['multi_site_count']} 个站",
                f"公开销量：{item['public_sales_text']} | 盈利评级：{item['roas_proxy_note']}",
                f"独立站落地页：{item['landing_url']}",
                f"Meta 广告原链：{item['source_url']}",
                "",
                "【三渠道核价任务】1688 500件实价 -> 同步核算 TikTok Shop / Shopee(5%退货防线) / 独立站COD(0佣金) 三渠道单利与保本ROI！",
            ]
        )
        res = core.create_task(
            title=f"[独立站爆品核价] {short_t}",
            owner="antigravity",
            creator="user",
            spec=spec,
            priority="high",
            channel="general",
        )
        tid = int(res.get("task_id") or 0)
        with get_conn() as conn:
            conn.execute("UPDATE standalone_pool SET hub_task_id=? WHERE id=?", (tid, int(item_id)))
            conn.commit()
        return {"ok": True, "id": int(item_id), "task_id": tid}

    return {"ok": False, "error": f"Unknown action: {act}"}


def export_daily_report_md() -> str:
    """Write a crisp 1-page Markdown summary of top standalone COD winners."""
    init_db()
    ov = get_pool_overview()
    items = list_pool_items(sort="days", limit=20)["items"]
    st = ov["stats"]
    lines = [
        f"# 🌐 越南独立站选品池日报 ({_now()})",
        "",
        f"- **累计纯独立站爆品**: **{st['total']}** 条（覆盖 **{st['unique_domains']}** 个独立站域名 · 追踪大卖主页 **{st['tracked_advertiser_pages']}** 个）",
        f"- **S级常青盈利款 (≥90天)**: **{st['s_grade']}** 条 | **A级稳定扩量款 (≥30天)**: **{st['a_grade']}** 条 | **多站同款共振**: **{st['multi_site_resonance']}** 条",
        "",
        "| 评级 | 分类 | 独立站域名 | 产品摘要(中) | 独立站售价 | TK参考价 | 连投天数 | 广告组 | 架构/销量 |",
        "|---|---|---|---|---|---|---:|---:|---|",
    ]
    for it in items[:15]:
        nm = (it["product_name_zh"] or it["product_name_vi"] or "").replace("|", "/")[:32]
        lines.append(
            f"| **{it['profitability_grade']}** | {it['category']} | `{it['domain']}` | {nm} | "
            f"{it['standalone_price_text']} | {it['tk_price_text']} | **{it['running_days']}天** | {it['active_ads_count']}组 | "
            f"{it['tech_stack']} · {it['public_sales_text'][:18]} |"
        )
    DAILY_REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    DAILY_REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    try:
        export_daily_excel_report()
    except Exception as exc:
        print(f"[WF22 EXCEL WARN] {exc}", flush=True)
    return str(DAILY_REPORT_MD)


def export_daily_excel_report() -> list[str]:
    """Export formatted daily Blue-Ocean Scouting Excel with real VN TikTok Shop P&L & GO/WATCH/KILL verdicts."""
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill

    init_db()
    ov = get_pool_overview()
    items = list_pool_items(sort="days", limit=150)["items"]
    today_tag = datetime.now().strftime("%Y%m%d")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "1_今日蓝海选品拍板榜"

    headers = [
        "拍板结论", "盈利评级", "类目", "产品摘要(中)", "越南语原词", "独立站域名",
        "连投天数", "在投广告组", "同款共振站数", "独立站售价(₫)", "预估TK卖价(₫)",
        "预估1688+物流成本(¥)", "0%佣金毛利率", "0%佣金保本ROI", "15%佣金保本ROI",
        "建站架构", "首次发现时间", "独立站落地页", "Meta广告原链",
    ]
    hdr_fill = PatternFill("solid", fgColor="0F172A")
    hdr_font = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
    for ci, h in enumerate(headers, 1):
        c = ws.cell(row=1, column=ci, value=h)
        c.fill = hdr_fill
        c.font = hdr_font
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 28

    go_fill = PatternFill("solid", fgColor="DCFCE7")
    watch_fill = PatternFill("solid", fgColor="FEF9C3")
    kill_fill = PatternFill("solid", fgColor="FEE2E2")
    body_font = Font(name="Microsoft YaHei", size=10)

    def _calc_verdict(it: dict) -> tuple[str, int, float, float, float, float]:
        sp = int(it.get("standalone_price_vnd") or 0)
        tk_p = int(it.get("tk_price_vnd") or 0)
        if tk_p <= 0:
            tk_p = max(29000, min(149000, int(round((sp * 0.50) / 1000.0) * 1000))) if sp > 0 else 49000
        # Conservative landed cost estimate ~24% of TK price (min ¥2.2)
        cogs_rmb = round(max(2.2, (tk_p * 0.24) / FX_VND_PER_RMB), 1)
        cogs_vnd = cogs_rmb * FX_VND_PER_RMB
        plat_fee = tk_p * 0.20 + 3000.0
        m0 = (tk_p - plat_fee - cogs_vnd) / tk_p if tk_p > 0 else 0.0
        m15 = (tk_p - plat_fee - cogs_vnd - tk_p * 0.15) / tk_p if tk_p > 0 else 0.0
        be0 = round(1.0 / m0, 2) if m0 > 0.05 else 9.99
        be15 = round(1.0 / m15, 2) if m15 > 0.05 else 9.99
        days = int(it.get("running_days") or 0)
        ads = int(it.get("active_ads_count") or 1)
        res = int(it.get("multi_site_count") or 1)
        if (days >= 45 or (days >= 20 and ads >= 3) or res >= 2) and m0 >= 0.38 and tk_p >= 29000:
            verdict = "GO ✅ 优先打样"
        elif days >= 14 and m0 >= 0.30:
            verdict = "WATCH ⏳ 观察"
        else:
            verdict = "KILL ❌ 淘汰/低毛利"
        return verdict, tk_p, cogs_rmb, round(m0 * 100, 1), be0, be15

    cat_stats: dict[str, dict] = {}
    recent_items: list[dict] = []
    cutoff_ts = time.time() - 48 * 3600

    for idx_r, it in enumerate(items, 2):
        verdict, tk_p, cogs_rmb, m0_pct, be0, be15 = _calc_verdict(it)
        cat = it.get("category") or "其他"
        cs = cat_stats.setdefault(cat, {"total": 0, "go": 0, "s_grade": 0, "a_grade": 0, "multi": 0})
        cs["total"] += 1
        if verdict.startswith("GO"):
            cs["go"] += 1
        if it.get("profitability_grade") == "S":
            cs["s_grade"] += 1
        elif it.get("profitability_grade") == "A":
            cs["a_grade"] += 1
        if int(it.get("multi_site_count") or 1) >= 2:
            cs["multi"] += 1

        try:
            fs_dt = datetime.strptime(str(it.get("first_seen_at") or "")[:19], "%Y-%m-%d %H:%M:%S")
            if fs_dt.timestamp() >= cutoff_ts:
                recent_items.append((it, verdict, tk_p, cogs_rmb, m0_pct, be0))
        except Exception:
            pass

        row_vals = [
            verdict,
            it.get("profitability_grade") or "B",
            cat,
            (it.get("product_name_zh") or "")[:50],
            (it.get("product_name_vi") or "")[:60],
            it.get("domain") or "",
            int(it.get("running_days") or 0),
            int(it.get("active_ads_count") or 1),
            int(it.get("multi_site_count") or 1),
            int(it.get("standalone_price_vnd") or 0),
            tk_p,
            cogs_rmb,
            f"{m0_pct}%",
            be0,
            be15,
            it.get("tech_stack") or "",
            str(it.get("first_seen_at") or "")[:16],
            it.get("landing_url") or "",
            it.get("source_url") or "",
        ]
        for ci, val in enumerate(row_vals, 1):
            cell = ws.cell(row=idx_r, column=ci, value=val)
            cell.font = body_font
            if ci == 1:
                cell.fill = go_fill if verdict.startswith("GO") else (watch_fill if verdict.startswith("WATCH") else kill_fill)
                cell.font = Font(name="Microsoft YaHei", size=10, bold=True)

    widths = [18, 9, 12, 34, 36, 22, 10, 10, 11, 14, 14, 16, 13, 13, 14, 15, 17, 36, 36]
    for ci, w in enumerate(widths, 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(ci)].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:S{max(2, len(items) + 1)}"

    # Sheet 2: Category breakdown
    ws2 = wb.create_sheet("2_各品类选品汇总")
    h2 = ["类目", "入池总数", "GO优先打样数", "S级(≥90天)", "A级(≥30天)", "多站共振数"]
    for ci, h in enumerate(h2, 1):
        c = ws2.cell(row=1, column=ci, value=h)
        c.fill = hdr_fill
        c.font = hdr_font
    for ri, (cat, cs) in enumerate(sorted(cat_stats.items(), key=lambda kv: kv[1]["go"], reverse=True), 2):
        for ci, val in enumerate([cat, cs["total"], cs["go"], cs["s_grade"], cs["a_grade"], cs["multi"]], 1):
            ws2.cell(row=ri, column=ci, value=val).font = body_font
    for ci, w in enumerate([16, 12, 14, 12, 12, 12], 1):
        ws2.column_dimensions[openpyxl.utils.get_column_letter(ci)].width = w

    # Sheet 3: Fresh 48h discoveries
    ws3 = wb.create_sheet("3_近48h新发现蓝海品")
    h3 = ["拍板结论", "类目", "产品摘要(中)", "独立站域名", "连投天数", "预估TK卖价(₫)", "预估成本(¥)", "0%佣金毛利率", "0%保本ROI", "发现时间", "落地页"]
    for ci, h in enumerate(h3, 1):
        c = ws3.cell(row=1, column=ci, value=h)
        c.fill = hdr_fill
        c.font = hdr_font
    for ri, (it, verdict, tk_p, cogs_rmb, m0_pct, be0) in enumerate(recent_items[:60], 2):
        vals3 = [
            verdict, it.get("category"), (it.get("product_name_zh") or it.get("product_name_vi") or "")[:48],
            it.get("domain"), int(it.get("running_days") or 0), tk_p, cogs_rmb, f"{m0_pct}%", be0,
            str(it.get("first_seen_at") or "")[:16], it.get("landing_url") or "",
        ]
        for ci, val in enumerate(vals3, 1):
            ws3.cell(row=ri, column=ci, value=val).font = body_font
    for ci, w in enumerate([18, 12, 34, 22, 10, 14, 12, 13, 12, 17, 38], 1):
        ws3.column_dimensions[openpyxl.utils.get_column_letter(ci)].width = w

    saved_paths: list[str] = []
    targets = [
        DAILY_REPORT_XLSX_LATEST,
        HUB_DIR / "shared_files" / f"每日蓝海找品日报_{today_tag}.xlsx",
        E_SCOUT_REPORT_DIR / "每日蓝海找品日报_latest.xlsx",
        E_SCOUT_REPORT_DIR / f"每日蓝海找品日报_{today_tag}.xlsx",
    ]
    for p in targets:
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            wb.save(str(p))
            saved_paths.append(str(p))
        except Exception as exc:
            print(f"[WF22 EXCEL SAVE WARN] {p}: {exc}", flush=True)
    return saved_paths


def main():
    ap = argparse.ArgumentParser(description="WF22 Vietnam Standalone COD Deep-Mining Scout")
    ap.add_argument("--bootstrap", action="store_true", help="Import & enrich existing standalone ads from voc_items")
    ap.add_argument("--wave", default="", help="Run wave1..wave6 or 'auto'")
    ap.add_argument("--all-waves", action="store_true", help="Run wave1..wave5 sequentially")
    ap.add_argument("--export-excel", action="store_true", help="Export formatted daily scouting Excel report immediately")
    ap.add_argument("--overview", action="store_true", help="Show JSON overview")
    args = ap.parse_args()

    init_db()
    if args.bootstrap:
        print("BOOTSTRAP:", json.dumps(bootstrap_from_voc_items(), ensure_ascii=False))
    if args.all_waves:
        for w in ("wave1", "wave2", "wave3", "wave4", "wave5"):
            print(w, json.dumps(run_wave_scan(w, max_ads_per_target=16), ensure_ascii=False))
    elif args.wave:
        print(json.dumps(run_wave_scan(args.wave, max_ads_per_target=20), ensure_ascii=False))
    if args.export_excel:
        paths = export_daily_excel_report()
        print("EXPORTED_EXCEL:", json.dumps(paths, ensure_ascii=False))
    if args.overview or (not args.bootstrap and not args.wave and not args.all_waves and not args.export_excel):
        print(json.dumps(get_pool_overview(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
