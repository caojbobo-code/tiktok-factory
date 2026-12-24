#!/usr/bin/env python3
"""
Workflow 3: Automated Single-Product Creator Outreach Bot (SOP v4.0 · 单品独立建计划全自动引擎).

Boss-mandated SOP v4.0 rules (ALL strictly enforced):
1. ONE PRODUCT PER INVITATION PLAN (一个品建一个独立邀请计划，严禁一个计划挂多个品!).
2. EXPIRY >= 30 DAYS (邀请有效期至少 +30 天以上，默认自动选 +35 天，跨月翻页校验).
3. CONTENT FORMAT = SHORT VIDEO (偏好内容形式强制选「短视频」).
4. PRODUCT-SPECIFIC VIETNAMESE SCRIPT (每个商品自动匹配专属高转化越南语邀约话术).
5. TWO-STAGE CATEGORY EXPANSION (先扫商品精确主类目，不够再自动拓展至强相关补充类目):
   - Dishcloth (`1738679748299097486`): Primary [厨具, 家居用品] -> Related [家用电器, 家纺布艺, 家居装修]
   - Eyebrow Razor (`1738703397814371726`): Primary [美妆个护] -> Related [女装和内衣, 时尚配饰, 健康保健]
   - Oval Face Sponge (`1738967422904927630`): Primary [美妆个护] -> Related [家居用品, 母婴用品, 健康保健]
   - Laptop Stand (`1738967337902704014`): Primary [电脑和办公设备, 手机和电子产品] -> Related [家居用品, 家具, 家用电器]
6. HIGH-TIER FIRST WITH INSTANT QUOTA PROBE (每周有高等级额度优先吃满 Lv7-8 -> Lv5-6 -> Lv3-4；周额度=0 时 2 秒直切 Lv0-2 无限额全新池).
7. ZERO OVERWRITE OF OLD PLANS (只走「查找达人」全新池；遇重叠严格选 Option B「从此邀请中移除达人」).
8. ZERO POPUPS VIA CDP 9222 + SHARED `cdp_lock` (与 WF4/WF5 共享老板专用 Chrome 自动错峰，绝不冲突、绝不绕过验证码).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta
import json
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "workflows"))
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser, install_bytedance_blocker
from captcha_desktop_alert import desktop_alert_captcha_wait
import codex_isolation_guard as codex_guard

PROFILE_DIR = ROOT / "config/seller_browser_profile"
LEDGER_PATH = ROOT / "config/outreach_ledger.json"
DAILY_QUOTA_PATH = ROOT / "config/outreach_daily_quota.json"
SHOP_ID = "7494953502464379278"
DEFAULT_CORE4_PRODUCTS = "1738703397814371726,1738967337902704014,1738967422904927630,1738679748299097486"
FIND_CREATORS_URL = f"https://seller-vn.tiktok.com/affiliate/creator?shop_region=VN&shop_id={SHOP_ID}"

# Per-SKU exact Seller Center VN categories (verified live 27 VN categories, SOP v5.0 4-stage progressive expansion:
# P1 Core -> P2 Strong Cross-Audience -> P3 Broad Lifestyle -> P4 All-Site Pool, paired with 6-sort rotation!)
# + high-CTR hook titles + emotional-value / long-term KOC / explicit GMV Max daily Ads budget Vietnamese outreach scripts
SORT_OPTIONS_VI = [
    "相关性",
    "平均视频播放量",
    "成交件数",
    "GMV",
    "互动率",
    "粉丝数",
]

SINGLE_SKU_PROFILES: dict[str, dict] = {
    "1738679748299097486": {
        "slug": "Dishcloth",
        "title_hook": "🔥[Ads7%+15%] Khăn Lưới Bạc",
        "name_zh": "不沾油加厚钢丝洗碗巾",
        "free_sample": False,
        "shop_ads_comm_pct": 7,
        "primary_categories": ["厨具", "家居用品"],
        "related_categories": ["母婴用品", "家用电器", "家纺布艺", "家居装修", "食品饮料"],
        "broad_categories": ["家具", "工具及五金", "宠物用品", "健康保健", "女装和内衣", "美妆个护"],
        "koc_keywords": ["khăn lưới rửa chén", "miếng rửa chén", "giẻ rửa bát", "giadung", "bep", "taphoa", "review", "donnha", "noitro", "meovat", "sandeal", "unbox", "nhacua", "chotdon"],
        "message_vi": (
            "Chào bạn! Mời hợp tác mã Khăn Lưới Bạc Rửa Chén Kim Cát (kho Bình Dương)!\n"
            "⚡ KHÔNG CẦN CHỜ MẪU — có sẵn hàng/clip cũ chỉ cần gắn link & bật Ủy quyền hàng loạt Ads:\n"
            "• Hoa hồng Ads GMV Max 7% (+2% cao hơn mặt bằng 5%!) + hoa hồng chuẩn 15%.\n"
            "• Giá dễ chốt 19K/10 miếng, 34K/20 miếng + Freeship Voucher Xtra!\n"
            "• Shop bơm Ads GMV Max 500K₫/ngày thẳng vào clip giúp bạn nổ đơn ngay!\n"
            "Bấm chấp nhận gắn link & bật ủy quyền Ads nha ❤️"
        ),
    },
    "1738703397814371726": {
        "slug": "EyebrowRazor",
        "title_hook": "🔥[Ads7%+16%] Dao Tỉa Lông Mày",
        "name_zh": "淡紫色双头带梳修眉刀",
        "free_sample": False,
        "shop_ads_comm_pct": 7,
        "primary_categories": ["美妆个护"],
        "related_categories": ["女装和内衣", "时尚配饰", "箱包", "珠宝配饰和衍生品", "鞋靴"],
        "broad_categories": ["健康保健", "母婴用品", "家居用品", "食品饮料", "家纺布艺", "运动与户外"],
        "koc_keywords": ["dao tỉa lông mày", "tỉa chân mày", "cạo lông mặt", "tỉa lông mày", "makeup", "lamdep", "skincare", "beauty", "review", "mypham", "sandeal", "taphoa", "xinh", "chotdon"],
        "message_vi": (
            "Chào bạn! Mời hợp tác mã Dao Tỉa Lông Mày 2 Đầu Kim Cát (kho Bình Dương)!\n"
            "⚡ KHÔNG CẦN CHỜ MẪU — có sẵn mẫu/clip tương tự chỉ cần gắn link & bật Ủy quyền hàng loạt Ads:\n"
            "• Hoa hồng Ads GMV Max 7% (+2% cao hơn shop lớn 5%!) + hoa hồng chuẩn 16%.\n"
            "• Giá dễ chốt 17K/1 cây, 32K/2 cây + Freeship Voucher Xtra!\n"
            "• Shop bơm Ads GMV Max 400K₫/ngày trực tiếp vào clip kéo view & nổ đơn ngay!\n"
            "Bấm chấp nhận gắn link & bật ủy quyền Ads nha ❤️"
        ),
    },
    "1738967422904927630": {
        "slug": "FaceSponge",
        "title_hook": "🔥[Ads7%+15%] Bọt Biển Oval",
        "name_zh": "椭圆带手带洗脸扑",
        "free_sample": False,
        "shop_ads_comm_pct": 7,
        "primary_categories": ["美妆个护"],
        "related_categories": ["女装和内衣", "时尚配饰", "箱包", "家居用品", "母婴用品", "健康保健"],
        "broad_categories": ["鞋靴", "珠宝配饰和衍生品", "家纺布艺", "厨具", "食品饮料", "家用电器"],
        "koc_keywords": ["bọt biển rửa mặt", "mút rửa mặt", "skincare", "ruamat", "lamdep", "beauty", "review", "mevabe", "mypham", "taphoa", "sandeal", "chotdon"],
        "message_vi": (
            "Chào bạn! Mời hợp tác mã Bọt Biển Rửa Mặt Oval Có Quai Cầm Kim Cát (kho Bình Dương)!\n"
            "⚡ KHÔNG CẦN CHỜ MẪU — có sẵn mẫu/clip skincare chỉ cần gắn link & bật Ủy quyền hàng loạt Ads:\n"
            "• Hoa hồng Ads GMV Max 7% (+2% cao hơn mặt bằng 5%!) + hoa hồng chuẩn 15%.\n"
            "• Giá 17K/1 miếng, 29K/2 miếng, 39K/3 miếng + Freeship Voucher Xtra cực dễ chốt!\n"
            "• Shop bơm Ads GMV Max 250K₫/ngày vào clip giúp bùng view & đơn ngay!\n"
            "Bấm chấp nhận gắn link & bật ủy quyền Ads nha ❤️"
        ),
    },
    "1738967337902704014": {
        "slug": "LaptopStand",
        "title_hook": "🔥[Ads7%+16%] Giá Đỡ Laptop",
        "name_zh": "7mm迷你折叠笔记本支架",
        "free_sample": False,
        "shop_ads_comm_pct": 7,
        "primary_categories": ["电脑和办公设备", "手机和电子产品"],
        "related_categories": ["家居用品", "家具", "箱包", "家用电器", "工具及五金"],
        "broad_categories": ["家居装修", "运动与户外", "男装与男士内衣", "玩具和爱好", "汽车和摩托车相关", "厨具"],
        "koc_keywords": ["giá đỡ laptop", "setup", "laptop", "decor", "congnghe", "phukien", "sinhvien", "vanphong", "review", "tech", "banhoc", "unbox"],
        "message_vi": (
            "Chào bạn! Mời hợp tác mã Giá Đỡ Laptop Mini Gấp Gọn 7mm Kim Cát (kho Bình Dương)!\n"
            "⚡ KHÔNG CẦN CHỜ MẪU — có sẵn mẫu/clip setup chỉ cần gắn link & bật Ủy quyền hàng loạt Ads:\n"
            "• Hoa hồng Ads GMV Max 7% (+2% cao hơn mặt bằng 5%!) + hoa hồng chuẩn 16%.\n"
            "• Giá dễ chốt 37K/1 đôi, 59K/2 đôi + Freeship Voucher Xtra!\n"
            "• Shop bơm thẳng Ads GMV Max 300K₫/ngày vào clip của bạn để kéo view & đơn mạnh!\n"
            "Bấm chấp nhận gắn link & bật ủy quyền Ads nha ❤️"
        ),
    },
    "1739046218178463118": {
        "slug": "MagicEraser",
        "title_hook": "🔥[Ads7%+15%] Mút Tẩy Cặn Kính",
        "name_zh": "浴室玻璃水垢魔力擦 (Gió Mát同款双面灰砂+绿芯)",
        "free_sample": True,
        "shop_ads_comm_pct": 7,
        "primary_categories": ["家居用品", "厨具"],
        "related_categories": ["家居装修", "工具及五金", "母婴用品", "家用电器", "家纺布艺"],
        "broad_categories": ["家具", "美妆个护", "健康保健", "宠物用品", "女装和内衣", "食品饮料"],
        "koc_keywords": ["chà cặn canxi", "tẩy cặn canxi", "miếng chà nhám", "mút tẩy cặn", "chà kính nhà tắm", "lau kính", "vệ sinh nhà tắm", "giadung", "donnha", "nhatam", "meovat", "vesinh", "review", "noitro", "sandeal", "taphoa", "nhacua", "chotdon"],
        "message_vi": (
            "Chào bạn! Mời hợp tác mã chủ lực siêu hot Mút Nhám Hai Mặt Chà Cặn Canxi Kính Nhà Tắm Kim Cát (sẵn kho Bình Dương)!\n"
            "🌟 Chỉ cần nhúng nước chà 10 giây là kính nhà tắm, vòi inox, gương soi sáng choang như mới — không cần hóa chất! Freeship Voucher Xtra cực dễ chốt.\n"
            "• Hoa hồng Ads GMV Max 7% (+2% cao hơn mặt bằng 5%!) + hoa hồng chuẩn 15% + Mua hoàn tiền mẫu / Tặng mẫu chọn lọc cho kênh có đơn.\n"
            "• Shop dồn quỹ Ads GMV Max 500K₫/ngày thẳng vào clip trước/sau chà cặn canxi giúp bùng view & nổ đơn ngay!\n"
            "Bấm chấp nhận & bật Ủy quyền hàng loạt Ads cùng Shop nha ❤️"
        ),
    },
    "1739046797641680270": {
        "slug": "CreviceBrush",
        "title_hook": "🔥[16%+Ads300K] Cọ Khe Nhà Tắm",
        "name_zh": "黑色合金浴室长条缝隙刷 (23cm硬毛)",
        "primary_categories": ["家居用品", "厨具"],
        "related_categories": ["家居装修", "工具及五金", "母婴用品", "家用电器", "家纺布艺"],
        "broad_categories": ["家具", "宠物用品", "健康保健", "女装和内衣", "美妆个护", "食品饮料"],
        "koc_keywords": ["giadung", "donnha", "nhatam", "meovat", "vesinh", "bep", "review", "noitro", "sandeal", "taphoa", "nhacua", "chotdon"],
        "message_vi": (
            "Chào bạn! Mình rất ấn tượng với các clip dọn nhà & review gia dụng thực tế trên kênh của bạn, trân trọng mời bạn hợp tác KOC dài hạn cùng Kim Cát Tâm Điện – kho tổng 5.000m² tại Bình Dương!\n"
            "🌟 Mã mới siêu hot vừa về sẵn kho Bình Dương: Bàn Chải Cọ Khe Hở Lông Cứng 23cm Kẹp Kim Loại Màu Đen chà sạch rãnh cửa sổ, chân vòi nước & ron gạch cực mãn nhãn (Combo 3 cây 24.9k / Combo 5 cây 35.9k / Combo 10 cây 49.9k cực dễ chốt).\n"
            "💎 Quyền lợi dành riêng cho bạn:\n"
            "• Hoa hồng cao 16% + Gửi MẪU MIỄN PHÍ giao hỏa tốc 24h từ kho Bình Dương.\n"
            "• Shop cam kết bơm quỹ Ads GMV Max 300.000₫/ngày trực tiếp vào video ngắn 15-20s quay cảnh cọ sạch khe đen bẩn giúp clip bạn bùng view & hoa hồng!\n"
            "Bấm nhận mẫu quay 1 clip chà khe siêu đã mắt cùng Shop nhé!"
        ),
    },
    "1739227277968115086": {
        "slug": "NanoHairRemover",
        "title_hook": "🔥[Ads7%+15%] Tẩy Lông Nano",
        "name_zh": "#N8 纳米玻璃物理脱毛器 (纯白温和磨毛)",
        "free_sample": True,
        "shop_ads_comm_pct": 7,
        "primary_categories": ["美妆个护"],
        "related_categories": ["女装和内衣", "时尚配饰", "健康保健", "母婴用品", "家居用品"],
        "broad_categories": ["箱包", "珠宝配饰和衍生品", "鞋靴", "家纺布艺", "厨具", "食品饮料"],
        "koc_keywords": ["tẩy lông", "triệt lông", "tẩy tế bào chết", "chăm sóc body", "wax lông", "skincare", "lamdep", "beauty", "review", "mypham", "sandeal", "chotdon"],
        "message_vi": (
            "Chào bạn! Mời hợp tác mã cực HOT mới về kho Bình Dương: Dụng Cụ Tẩy Lông Thủy Tinh Nano Kim Cát (trắng tinh tế, tẩy lông + tẩy tế bào chết không đau rát)!\n"
            "💎 Giá trị đơn cao 64K/1 cái · 107K/2 cái (+ Freeship Voucher Xtra) — HOA HỒNG CAO GẤP 3 LẦN MÃ NHỎ:\n"
            "• Hoa hồng chuẩn 15% (9.6K–16K₫/đơn!) + Hoa hồng Ads GMV Max 7% (+2% cao hơn mặt bằng 5%!).\n"
            "• Có Mua hoàn tiền mẫu & Tặng mẫu chọn lọc cho kênh có đơn — Shop sẵn quỹ Ads GMV Max 500K₫/ngày bơm thẳng vào clip test tẩy lông chân/tay!\n"
            "Bấm chấp nhận & bật Ủy quyền hàng loạt Ads cùng Shop nha ❤️"
        ),
    },
    "1739046694427854222": {
        "slug": "VolumeMagicComb",
        "title_hook": "🔥[Ads7%+15%] Lược Gỡ Rối 2 Tầng",
        "name_zh": "#06 透灰双层干湿两用魔力梳 (盒装)",
        "free_sample": True,
        "shop_ads_comm_pct": 7,
        "primary_categories": ["美妆个护"],
        "related_categories": ["女装和内衣", "时尚配饰", "母婴用品", "家居用品", "健康保健"],
        "broad_categories": ["箱包", "珠宝配饰和衍生品", "鞋靴", "家纺布艺", "食品饮料"],
        "koc_keywords": ["lược gỡ rối", "tóc rụng", "chăm sóc tóc", "tạo phồng tóc", "đồ làm tóc", "tóc đẹp", "lamdep", "beauty", "review", "skincare", "sandeal", "chotdon"],
        "message_vi": (
            "Chào bạn! Mời hợp tác mã làm tóc cực dễ quay: Lược Gỡ Rối 2 Tầng Tạo Phồng Tóc Xám Trong Mờ (Hộp Riêng) Kim Cát (kho Bình Dương)!\n"
            "✨ Chải 1 đường mượt tóc rối ướt/khô, giảm gãy rụng cực mãn nhãn (44K/1 cây · 75K/2 cây · 105K/3 cây + Freeship Voucher Xtra).\n"
            "• Hoa hồng chuẩn 15% + Hoa hồng Ads GMV Max 7% (+2% cao hơn shop lớn 5%!) + Mua hoàn tiền mẫu / Tặng mẫu chọn lọc.\n"
            "• Shop sẵn quỹ Ads GMV Max 500K₫/ngày bơm thẳng vào clip chải tóc trước/sau giúp nổ đơn nhanh!\n"
            "Bấm chấp nhận & bật Ủy quyền hàng loạt Ads cùng Shop nha ❤️"
        ),
    },
    "1739046736000812430": {
        "slug": "PULotionApplicator",
        "title_hook": "🔥[Ads7%+15%] Mút Thoa Kem Body",
        "name_zh": "#04 超大号纯色PU身体乳涂抹扑",
        "free_sample": True,
        "shop_ads_comm_pct": 7,
        "primary_categories": ["美妆个护"],
        "related_categories": ["女装和内衣", "时尚配饰", "健康保健", "母婴用品", "家居用品"],
        "broad_categories": ["箱包", "珠宝配饰和衍生品", "鞋靴", "家纺布艺", "食品饮料"],
        "koc_keywords": ["kem body", "dưỡng thể", "kem chống nắng", "nâng tone", "mút đánh nền", "trắng da", "skincare", "lamdep", "beauty", "review", "mypham", "sandeal"],
        "message_vi": (
            "Chào bạn! Mời hợp tác phụ kiện skincare bán cực chạy cùng clip kem body & chống nắng: Mút PU Chống Thấm Thoa Kem Dưỡng Thể Cỡ Đại Kim Cát (trơn mịn 3 màu Đỏ/Vàng/Xanh, KHÔNG hút kem, KHÔNG dính tay)!\n"
            "💎 Giá trị đơn siêu đẹp 64K/1 cái · 107K/2 cái · 150K/3 màu (+ Freeship Voucher Xtra) — ăn hoa hồng 10K–22K₫/đơn!\n"
            "• Hoa hồng chuẩn 15% + Hoa hồng Ads GMV Max 7% (+2% cao hơn mặt bằng 5%!) + Mua hoàn tiền mẫu / Tặng mẫu chọn lọc.\n"
            "• Shop bơm quỹ Ads GMV Max 500K₫/ngày thẳng vào clip tán kem nâng tone không bết của bạn!\n"
            "Bấm chấp nhận & bật Ủy quyền hàng loạt Ads cùng Shop nha ❤️"
        ),
    },
}


def _detect_browser_channel() -> str | None:
    if Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe").exists():
        return "chrome"
    if Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe").exists():
        return "msedge"
    return None


def _load_ledger() -> dict:
    if LEDGER_PATH.exists():
        try:
            d = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
            d.setdefault("total_invited", 0)
            d.setdefault("batches", [])
            d.setdefault("invited_handles", [])
            d.setdefault("by_product", {})
            return d
        except Exception:
            pass
    return {"total_invited": 0, "batches": [], "invited_handles": [], "by_product": {}}


def _load_daily_quota_cfg() -> dict:
    if DAILY_QUOTA_PATH.exists():
        try:
            return json.loads(DAILY_QUOTA_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _count_sent_last_24h(prod_rec: dict) -> int:
    """Count invitations sent for this SKU on current Vietnam calendar day (UTC+7) so reset happens cleanly at 00:00 VN."""
    from datetime import timezone
    vn_tz = timezone(timedelta(hours=7))
    vn_day = datetime.now(vn_tz).strftime("%Y-%m-%d")
    total = 0
    for b in (prod_rec.get("batches") or []):
        ts_str = str(b.get("sent_at") or "").strip()
        if not ts_str:
            continue
        try:
            dt_local = datetime.strptime(ts_str[:19], "%Y-%m-%d %H:%M:%S").astimezone()
            if dt_local.astimezone(vn_tz).strftime("%Y-%m-%d") == vn_day:
                total += int(b.get("count") or 0)
        except Exception:
            if ts_str.startswith(vn_day):
                total += int(b.get("count") or 0)
    return total


def _save_ledger(d: dict):
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    LEDGER_PATH.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def _check_captcha(page) -> bool:
    try:
        return page.locator(
            "iframe[src*='captcha'], [class*='captcha-verify'], [id*='captcha'], text=请完成安全验证"
        ).count() > 0
    except Exception:
        return False


def _wait_login_if_needed(page, max_wait_s: int = 300) -> bool:
    t0 = time.time()
    warned = False
    while time.time() - t0 < max_wait_s:
        url = (page.url or "").lower()
        if "login" not in url and "account" not in url and "verify" not in url and not _check_captcha(page):
            return True
        if not warned:
            print("[等待登录/验证] 请先通过 一键登录商家后台_供WF2WF3复用.bat 登录并保持窗口最小化...", flush=True)
            warned = True
        time.sleep(3)
    return False


def _dismiss_right_rail(page):
    """Collapse Seller Assistant floating sidebar cleanly so full 1440px width (批量邀请 & 排序依据) is never obstructed."""
    try:
        page.evaluate(
            """() => {
                const rail = document.getElementById('workbench-right-rail');
                if (rail && rail.offsetWidth > 50) {
                    for (const b of document.querySelectorAll('button, [role="button"]')) {
                        if ((b.innerText || '').trim() === '助手') { b.click(); break; }
                    }
                }
            }"""
        )
        time.sleep(0.4)
        page.evaluate("() => { const rail = document.getElementById('workbench-right-rail'); if (rail) rail.style.display = 'none'; }")
    except Exception:
        pass


def _apply_filters(page, categories: list[str], levels: list[str], video_only: bool = False, sort_by: str = "相关性", search_keyword: str = ""):
    _dismiss_right_rail(page)
    page.locator("label:has-text('过去 90 天内未获邀请'), label:has-text('Not invited in past 90 days')").first.wait_for(state="visible", timeout=25000)
    time.sleep(0.9)

    # 1. Check "过去 90 天内未获邀请的达人"
    try:
        chk = page.locator("label:has-text('过去 90 天内未获邀请'), label:has-text('Not invited in past 90 days')").first
        if chk.count() > 0:
            inp = chk.locator("input[type='checkbox']").first
            if inp.count() == 0 or not inp.is_checked():
                chk.click(force=True, timeout=4000)
                time.sleep(0.7)
        print("  ✓ 已勾选：过去 90 天内未获邀请的达人", flush=True)
    except Exception as exc:
        print(f"  [WARN] 勾选90天未获邀请失败: {exc}", flush=True)

    # 1b. Optional VN KOC niche keyword search (SOP v5.1 — unlocks 10,000+ fresh targeted KOCs!)
    if search_keyword:
        try:
            sbox = page.locator("input[placeholder*='搜索姓名'], input[placeholder*='Search creators']").first
            if sbox.count() > 0:
                sbox.click(force=True, timeout=3000)
                sbox.fill("")
                sbox.fill(search_keyword)
                sbox.press("Enter")
                time.sleep(2.5)
                print(f"  ✓ 已按垂直 KOC 关键词精准检索：{search_keyword}", flush=True)
        except Exception as exc:
            print(f"  [WARN] KOC关键词检索跳过 ({search_keyword}): {exc}", flush=True)

    # 2. Category filter (`商品类目`) — TRUE cascader checkbox click (`<label data-tid="m4b_checkbox">` inside matching <li>!)
    if categories:
        try:
            cat_btn = page.locator("button:has-text('商品类目'), [role='button']:has-text('商品类目')").first
            if cat_btn.count() > 0:
                cat_btn.click(force=True, timeout=4000)
                time.sleep(0.9)
                picked = page.evaluate(
                    """(cats) => {
                        const checked = [];
                        for (const cat of cats) {
                            for (const li of document.querySelectorAll('li.core-cascader-list-item, li[role="menuitem"]')) {
                                const t = (li.innerText || '').trim();
                                if (t === cat || t.startsWith(cat + ' (') || t.startsWith(cat + '(')) {
                                    li.scrollIntoView({block: 'nearest'});
                                    const cb = li.querySelector('input[type="checkbox"]');
                                    if (cb) {
                                        if (!cb.checked) {
                                            const lbl = cb.closest('label') || cb;
                                            lbl.click();
                                        }
                                        checked.push(cat);
                                    }
                                    break;
                                }
                            }
                        }
                        return checked;
                    }""",
                    categories,
                )
                time.sleep(0.5)
                page.mouse.click(12, 12)
                time.sleep(1.0)
                print(f"  ✓ 已精准勾选商品类目（checkbox实选）：{', '.join(picked) or '未匹配'}", flush=True)
        except Exception as exc:
            print(f"  [WARN] 类目筛选跳过: {exc}", flush=True)
    else:
        print("  ✓ 商品类目：全站全类目不限（P4大盘扩池）", flush=True)

    # 3. Creator Level (`达人等级` / `Creator level`) — BILINGUAL ZH+EN selector (preventsLv.5-8 quota blowout when Chrome 9223 switches to EN!)
    if levels:
        try:
            en_map = {
                "0 级": "Lv. 0", "1 级": "Lv. 1", "2 级": "Lv. 2", "3 级": "Lv. 3", "4 级": "Lv. 4",
                "5 级": "Lv. 5", "6 级": "Lv. 6", "7 级": "Lv. 7", "8 级": "Lv. 8",
            }
            accepted_tokens = []
            for lv in levels:
                accepted_tokens.append(lv)
                if lv in en_map:
                    accepted_tokens.append(en_map[lv])
                    accepted_tokens.append(en_map[lv].replace(" ", ""))
            lv_btn = page.locator(
                "button:has-text('达人等级'), [role='button']:has-text('达人等级'), "
                "button:has-text('Creator level'), [role='button']:has-text('Creator level'), "
                "div:text-is('达人等级'), div:text-is('Creator level'), span:text-is('Creator level')"
            ).first
            if lv_btn.count() > 0:
                lv_btn.scroll_into_view_if_needed(timeout=2000)
                lv_btn.click(force=True, timeout=4000)
                time.sleep(0.9)
                picked_lv = page.evaluate(
                    """(lvs) => {
                        const want = new Set(lvs.map(s => String(s).trim().toLowerCase()));
                        const out = [];
                        for (const li of document.querySelectorAll('li[role="option"], li.core-select-option, [role="option"], label')) {
                            const t = (li.innerText || '').trim();
                            if (!t || t.length > 20) continue;
                            if (want.has(t.toLowerCase())) {
                                li.scrollIntoView({block: 'nearest'});
                                const cb = li.querySelector('input[type="checkbox"]');
                                if (cb && !cb.checked) {
                                    (cb.closest('label') || li).click();
                                } else if (!cb) {
                                    li.click();
                                }
                                if (!out.includes(t)) out.push(t);
                            }
                        }
                        return out;
                    }""",
                    accepted_tokens,
                )
                time.sleep(0.5)
                page.mouse.click(12, 12)
                time.sleep(1.2)
                print(f"  ✓ 已筛选达人等级（双语实选）：{', '.join(picked_lv or levels)}", flush=True)
        except Exception as exc:
            print(f"  [WARN] 达人等级筛选跳过: {exc}", flush=True)

    # 4. Sort order rotation (`排序依据`) to unlock 6x distinct creator slices per category!
    if sort_by and sort_by != "相关性":
        try:
            sort_box = page.locator("span:has-text('排序依据') [role='combobox']").first
            if sort_box.count() > 0:
                sort_box.scroll_into_view_if_needed(timeout=2000)
                sort_box.click(force=True, timeout=3000)
                time.sleep(0.7)
                sw = page.evaluate(
                    """(target) => {
                        for (const el of document.querySelectorAll('li[role="option"], [role="option"]')) {
                            if ((el.innerText || '').trim() === target && el.offsetParent) {
                                el.click();
                                return true;
                            }
                        }
                        return false;
                    }""",
                    sort_by,
                )
                if sw:
                    time.sleep(1.5)
                    print(f"  ✓ 已切换排序维度：{sort_by}", flush=True)
                else:
                    page.keyboard.press("Escape")
        except Exception as exc:
            print(f"  [WARN] 排序切换跳过 ({sort_by}): {exc}", flush=True)

    # 5. Content type -> 视频达人 (optional)
    if video_only:
        try:
            ct_btn = page.locator("button:has-text('内容类型'), [role='button']:has-text('内容类型')").first
            if ct_btn.count() > 0:
                ct_btn.click(force=True, timeout=3000)
                time.sleep(0.7)
                v_opt = page.locator("label:has-text('视频'), li:has-text('视频')").first
                if v_opt.count() > 0:
                    v_opt.click(force=True, timeout=2500)
                    time.sleep(0.4)
                page.mouse.click(12, 12)
                time.sleep(0.8)
                print("  ✓ 已筛选内容类型：视频达人", flush=True)
        except Exception:
            pass

    try:
        page.locator("tbody").last.locator("tr").first.wait_for(state="visible", timeout=18000)
    except Exception:
        pass
    time.sleep(1.2)


def _read_exhausted_tier_bands(page) -> set[str]:
    """Read TikTok Seller Center's live top-right quota banner (`达人触达额度\\n5 级 - 6 级、7 级 - 8 级 已达到额度上限`).
    Uses multiline regex `[\\s\\S]` so newline-split banners match in 0.01s!
    """
    exhausted: set[str] = set()
    try:
        txt = page.evaluate("() => (document.body.innerText || '').slice(0, 1500)")
        m = re.search(r"达人触达额度[\s\S]{0,120}已达到额度上限", txt)
        if m:
            seg = m.group(0)
            if re.search(r"7\s*级\s*-\s*8\s*级", seg):
                exhausted.add("7-8")
            if re.search(r"5\s*级\s*-\s*6\s*级", seg):
                exhausted.add("5-6")
            if re.search(r"3\s*级\s*-\s*4\s*级", seg):
                exhausted.add("3-4")
    except Exception:
        pass
    return exhausted


def _tier_band_key(levels: list[str]) -> str:
    s = ",".join(levels)
    if "7 级" in s or "8 级" in s:
        return "7-8"
    if "5 级" in s or "6 级" in s:
        return "5-6"
    if "3 级" in s or "4 级" in s:
        return "3-4"
    if "1 级" in s or "2 级" in s:
        return "1-2"
    return "0"


def _select_fresh_creators(page, need: int, known_handles: set[str], check_quota: bool = False) -> tuple[list[str], bool]:
    """Atomic-JS high-speed selector for up to `need` fresh creators (up to 50/plan).
    Immune to Playwright 30s detached-row stalls; selects 50 creators in ~5-15s instead of 2+ minutes!
    Returns `(selected_handles, quota_exhausted_confirmed)`.
    """
    selected_handles: list[str] = []
    seen_handles: set[str] = set()
    consec_disabled = 0
    empty_scrolls = 0
    quota_hit = False

    def _is_batch_btn_disabled() -> bool:
        try:
            return bool(
                page.evaluate(
                    """() => {
                        for (const b of document.querySelectorAll('button')) {
                            const t = (b.innerText || '').trim();
                            if (t.includes('批量邀请') || t.toLowerCase().includes('batch invite')) {
                                return !!b.disabled || b.getAttribute('aria-disabled') === 'true' || b.className.includes('disabled');
                            }
                        }
                        return false;
                    }"""
                )
            )
        except Exception:
            return False

    def _uncheck_handles(handles_to_uncheck: list[str]):
        if not handles_to_uncheck:
            return
        try:
            page.evaluate(
                """(targets) => {
                    const tset = new Set(targets);
                    for (const tr of document.querySelectorAll('table tbody tr, table tr')) {
                        const cb = tr.querySelector('input[type="checkbox"]');
                        if (!cb || !cb.checked) continue;
                        const txt = (tr.innerText || '').trim();
                        const firstLine = (txt.split('\\n')[0] || txt).trim();
                        const m = firstLine.match(/@?([A-Za-z0-9._]{3,40})/);
                        const h = m ? m[1].toLowerCase() : '';
                        if (h && tset.has(h)) {
                            (cb.closest('label') || cb).click();
                        }
                    }
                }""",
                handles_to_uncheck,
            )
        except Exception:
            pass

    for scroll_round in range(45):
        rem_need = need - len(selected_handles)
        if rem_need <= 0:
            break
        # Check in mini-chunks of 5 when check_quota=True so we detect exact remaining 3-4级 quota in <2s!
        step_cap = min(rem_need, 5 if check_quota else 15)
        try:
            res = page.evaluate(
                """(cfg) => {
                    const known = new Set(cfg.known);
                    const seen = new Set(cfg.seen);
                    const picked = [];
                    const newSeen = [];
                    let disabledCount = 0;
                    const trs = Array.from(document.querySelectorAll('table tbody tr')).filter(r => r.querySelector('input[type="checkbox"]'));
                    for (const tr of trs) {
                        if (picked.length >= cfg.cap) break;
                        const txt = (tr.innerText || '').trim();
                        if (!txt || txt.includes('以前邀请过') || txt.includes('Previously invited') || txt.includes('达人姓名')) continue;
                        if (!cfg.checkQuota && txt.includes('占用次数限值')) continue;
                        const firstLine = (txt.split('\\n')[0] || txt).trim();
                        const m = firstLine.match(/@?([A-Za-z0-9._]{3,40})/);
                        if (!m) continue;
                        const handle = m[1].toLowerCase();
                        if (known.has(handle) || seen.has(handle)) continue;
                        seen.add(handle);
                        newSeen.push(handle);
                        let rowInvDisabled = false;
                        for (const b of tr.querySelectorAll('button')) {
                            const bt = (b.innerText || '').trim();
                            if (bt === '邀请' || bt === 'Invite') {
                                rowInvDisabled = !!b.disabled || b.getAttribute('aria-disabled') === 'true' || b.className.includes('disabled');
                                break;
                            }
                        }
                        if (rowInvDisabled) {
                            disabledCount += 1;
                            continue;
                        }
                        const cb = tr.querySelector('input[type="checkbox"]');
                        if (!cb || cb.disabled) continue;
                        if (!cb.checked) {
                            (cb.closest('label') || cb).click();
                        }
                        if (cb.checked) {
                            picked.push(handle);
                        }
                    }
                    return {picked, newSeen, disabledCount, domRows: trs.length};
                }""",
                {
                    "known": list(known_handles),
                    "seen": list(seen_handles),
                    "cap": step_cap,
                    "checkQuota": check_quota,
                },
            )
        except Exception:
            res = {"picked": [], "newSeen": [], "disabledCount": 0, "domRows": 0}

        picked_now = res.get("picked") or []
        seen_handles.update(res.get("newSeen") or [])
        dis_now = int(res.get("disabledCount") or 0)

        if check_quota and dis_now > 0 and not picked_now and len(selected_handles) == 0:
            consec_disabled += dis_now
            if consec_disabled >= 6:
                print("  [高档位额度探针] 连续 6 位达人「邀请」按钮全灰，确认本档位周额度已用尽！", flush=True)
                return [], True

        if picked_now:
            if check_quota:
                time.sleep(0.45)
                if _is_batch_btn_disabled():
                    time.sleep(0.5)
                if _is_batch_btn_disabled():
                    # Uncheck back one-by-one from the end until 批量邀请 re-enables (hits exact remaining quota!)
                    kept = list(picked_now)
                    while kept and _is_batch_btn_disabled():
                        drop_h = kept.pop()
                        _uncheck_handles([drop_h])
                        time.sleep(0.25)
                    selected_handles.extend(kept)
                    quota_hit = True
                    if not selected_handles:
                        print("  [高档位额度探针] 触发「批量邀请」置灰，确认本档位周额度=0！", flush=True)
                        return [], True
                    print(f"  [高档位额度探针] 本档位剩余精确额度={len(selected_handles)} 人（精确回退对齐上限），立刻发车！", flush=True)
                    return selected_handles, True
            consec_disabled = 0
            selected_handles.extend(picked_now)
            # If we filled step_cap from current viewport, loop again immediately without unnecessary scrolling!
            if len(picked_now) >= step_cap and len(selected_handles) < need:
                continue

        if len(selected_handles) >= need:
            break
        if len(res.get("newSeen") or []) == 0:
            empty_scrolls += 1
            if empty_scrolls >= 5:
                break
        else:
            empty_scrolls = 0

        try:
            page.evaluate(
                """() => {
                    const trs = document.querySelectorAll('table tbody tr');
                    if (trs.length) trs[trs.length - 1].scrollIntoView({block: 'end'});
                    window.scrollBy(0, 2200);
                    for (const el of document.querySelectorAll('div, tbody')) {
                        if (el.scrollHeight > el.clientHeight + 80 && el.clientHeight > 200) {
                            el.scrollTop += 1800;
                        }
                    }
                }"""
            )
            page.mouse.wheel(0, 2400)
            time.sleep(0.95)
        except Exception:
            break

    return selected_handles, quota_hit


def _pick_expiry_min_30d(page) -> str:
    """Strictly select an expiry date at least 35 days from today (crosses into next month reliably)."""
    try:
        exp_inp = page.locator("input[placeholder*='结束日期'], input[placeholder*='End date']").first
        if exp_inp.count() == 0:
            return ""
        exp_inp.click(timeout=4000)
        time.sleep(0.8)

        target = datetime.now() + timedelta(days=35)
        months_ahead = (target.year - datetime.now().year) * 12 + (target.month - datetime.now().month)

        # In TikTok Core calendar header: .core-picker-header-icon[0]=<<, [1]=<, [2]=> (next month), [3]=>>
        for _ in range(max(1, months_ahead)):
            nxt = page.locator(".core-picker-header .core-picker-header-icon").nth(2)
            if nxt.count() > 0:
                nxt.click(force=True, timeout=3000)
            else:
                page.locator("[class*='picker-header-icon']").nth(2).click(force=True, timeout=3000)
            time.sleep(0.6)

        day_pad = f"{target.day:02d}"
        day_raw = str(target.day)
        cell = page.locator(
            f".core-picker-cell-in-view:not(.core-picker-cell-disabled) .core-picker-date-value:text-is('{day_pad}'), "
            f".core-picker-cell-in-view:not(.core-picker-cell-disabled) .core-picker-date-value:text-is('{day_raw}')"
        ).first
        if cell.count() > 0:
            cell.click(force=True, timeout=3000)
        else:
            page.locator(f".core-picker-cell-in-view:not(.core-picker-cell-disabled):has-text('{day_pad}')").first.click(force=True, timeout=3000)
        time.sleep(0.6)
        val = exp_inp.input_value()
        return val
    except Exception as exc:
        print(f"  [WARN] 日期选择异常: {exc}", flush=True)
        try:
            page.keyboard.press("Escape")
        except Exception:
            pass
        return ""


def _select_short_video_format(page) -> str:
    """Strictly set `* 内容形式` (Preferred Content Format) to `带货视频` (Short Video)."""
    try:
        box = page.locator("text=暂无偏好").first
        if box.count() > 0:
            box.scroll_into_view_if_needed(timeout=2000)
            box.click(force=True, timeout=3000)
            time.sleep(0.8)
            opt = page.locator("[role='option']:has-text('带货视频'), li:has-text('带货视频'), [class*='option']:has-text('带货视频')").first
            if opt.count() == 0:
                opt = page.get_by_text("带货视频", exact=True).last
            opt.wait_for(state="visible", timeout=5000)
            opt.click(force=True, timeout=3000)
            time.sleep(0.5)
            return "带货视频"
    except Exception as exc:
        print(f"  [WARN] 设置内容形式「带货视频」异常: {exc}", flush=True)
    return "默认"


def _set_free_sample_toggle(page, enable_free_sample: bool) -> bool:
    """Set Section 3 (`设置免费样品` -> `提供免费样品`) strictly ON or OFF and verify aria-checked."""
    def _has_sample_switch() -> bool:
        return bool(
            page.evaluate(
                """() => {
                    for (const sw of document.querySelectorAll('button[role="switch"], [role="switch"]')) {
                        const r = sw.getBoundingClientRect();
                        const box = (sw.closest('div')?.parentElement?.innerText || '');
                        if (r.width > 10 && r.height > 10 && box.includes('提供免费样品')) return true;
                    }
                    return false;
                }"""
            )
        )

    if not _has_sample_switch():
        try:
            sec3 = page.get_by_text("设置免费样品", exact=True).first
            if sec3.count() > 0:
                sec3.scroll_into_view_if_needed(timeout=3000)
                sec3.click(force=True, timeout=3000)
                time.sleep(0.9)
        except Exception:
            pass
    want = "true" if enable_free_sample else "false"
    action = page.evaluate(
        """(wantStr) => {
            for (const sw of document.querySelectorAll('button[role="switch"], [role="switch"]')) {
                const box = (sw.closest('div')?.parentElement?.innerText || '');
                if (box.includes('提供免费样品')) {
                    if (sw.getAttribute('aria-checked') !== wantStr) {
                        sw.click();
                        return 'toggled_to_' + wantStr;
                    }
                    return 'already_' + wantStr;
                }
            }
            return 'not_found';
        }""",
        want,
    )
    time.sleep(0.6)
    verified = bool(
        page.evaluate(
            """(wantStr) => {
                for (const sw of document.querySelectorAll('button[role="switch"], [role="switch"]')) {
                    const box = (sw.closest('div')?.parentElement?.innerText || '');
                    if (box.includes('提供免费样品')) {
                        return sw.getAttribute('aria-checked') === wantStr;
                    }
                }
                return false;
            }""",
            want,
        )
    )
    print(f"  ✓ 免费样品开关 ({'ON' if enable_free_sample else 'OFF 零寄样'}): action={action} | verified={verified}", flush=True)
    return verified


def _add_single_product_and_commission(page, product_id: str, commission_pct: int, shop_ads_comm_pct: int = 7):
    """Attach EXACTLY ONE product to this invitation plan, set Standard Commission AND toggle ON Shop Ads Commission (`shop_ads_comm_pct`%)."""
    add_prod_btn = page.locator("button:has-text('添加商品')").first
    if not add_prod_btn.is_visible():
        sec_hdr = page.get_by_text("选择商品", exact=True).first
        if sec_hdr.count() > 0:
            sec_hdr.scroll_into_view_if_needed()
            sec_hdr.click(force=True, timeout=4000)
            time.sleep(1.0)

    add_prod_btn.wait_for(state="visible", timeout=12000)
    add_prod_btn.scroll_into_view_if_needed()
    add_prod_btn.click(force=True, timeout=5000)
    time.sleep(2.0)

    drawer = page.locator("[role='dialog'], .arco-drawer, body > div").last
    row = page.locator(f"tr:has-text('{product_id}')").first
    if row.count() == 0:
        page.evaluate(
            """() => {
                for (const d of document.querySelectorAll('div')) {
                    if (d.scrollHeight > d.clientHeight + 80 && d.getBoundingClientRect().x > 400) d.scrollTop = 700;
                }
            }"""
        )
        time.sleep(0.8)
        row = page.locator(f"tr:has-text('{product_id}')").first
    if row.count() == 0:
        sbox = drawer.locator("input[placeholder*='商品'], input[placeholder*='ID'], input[placeholder*='搜索']").first
        if sbox.count() > 0:
            sbox.fill("")
            sbox.fill(product_id)
            sbox.press("Enter")
            time.sleep(1.5)
        page.locator(f"tr:has-text('{product_id}')").first.wait_for(state="visible", timeout=12000)
        row = page.locator(f"tr:has-text('{product_id}')").first
    cb = row.locator("input[type='checkbox']").first
    if not cb.is_checked():
        lbl = row.locator("label").first
        if lbl.count() > 0:
            lbl.scroll_into_view_if_needed(timeout=3000)
            lbl.click(force=True, timeout=3000)
        else:
            cb.check(force=True, timeout=4000)
    print(f"  ✓ 已勾选单品 ID：{product_id}", flush=True)

    page.evaluate(
        """() => {
            const btns = Array.from(document.querySelectorAll('button')).filter(b => (b.innerText||'').trim() === '添加' && !b.disabled);
            if (btns.length) btns[btns.length - 1].click();
        }"""
    )
    time.sleep(2.2)

    prod_row = page.locator(f"tr:has(input[value='{product_id}'])").last
    if prod_row.count() == 0:
        prod_row = page.locator("tbody tr").filter(has=page.locator("input[placeholder*='1.00']")).last
    prod_row.scroll_into_view_if_needed(timeout=4000)

    # 1) Standard commission
    std_inp = prod_row.locator("input[placeholder*='1.00'], input[placeholder*='80']").first
    std_inp.wait_for(state="visible", timeout=8000)
    std_inp.click(force=True, timeout=2000)
    std_inp.fill(str(commission_pct))
    std_inp.press("Tab")
    time.sleep(0.4)

    # 2) Toggle ON 店铺广告佣金 & set to shop_ads_comm_pct (7% = +2% over 本土店A 5%!)
    ads_sw_ok = False
    ads_val = ""
    if shop_ads_comm_pct > 0:
        ads_sw = prod_row.locator("button[role='switch'], [role='switch']").first
        if ads_sw.count() > 0:
            if ads_sw.get_attribute("aria-checked") != "true":
                ads_sw.click(force=True, timeout=3000)
                time.sleep(0.9)
            ads_sw_ok = ads_sw.get_attribute("aria-checked") == "true"
            page.evaluate(
                """() => {
                    for (const d of document.querySelectorAll('div')) {
                        if (d.scrollWidth > d.clientWidth + 20 && d.querySelector('table')) d.scrollLeft = d.scrollWidth;
                    }
                }"""
            )
            time.sleep(0.5)
            all_inps = prod_row.locator("input[placeholder*='1.00'], input[placeholder*='80'], input[type='text']")
            if all_inps.count() >= 2:
                ads_inp = all_inps.nth(1)
                ads_inp.scroll_into_view_if_needed(timeout=2000)
                ads_inp.click(force=True, timeout=2000)
                ads_inp.fill(str(shop_ads_comm_pct))
                ads_inp.press("Tab")
                time.sleep(0.4)
                ads_val = ads_inp.input_value()
    print(f"  ✓ 单品佣金：标准={commission_pct}% | 店铺广告佣金开关={ads_sw_ok} | 店铺广告佣金={ads_val or shop_ads_comm_pct}%", flush=True)


def _prune_stale_tabs(ctx, keep_page) -> int:
    """Close ONLY leftover duplicate affiliate/creator or blank tabs on CDP 9223 so tabs never pile up,
    without ever interrupting concurrent read-only ads-creation/compass/homepage tabs."""
    closed = 0
    try:
        seen_other_paths: set[str] = set()
        # Walk oldest-to-newest; keep newest of any non-affiliate tab, prune all extra affiliate/creator & blank tabs
        pages = list(ctx.pages)
        for pg in reversed(pages):
            if pg == keep_page:
                continue
            u = (pg.url or "").lower()
            base_path = u.split("?")[0]
            should_close = False
            if (not u) or u == "about:blank":
                should_close = True
            elif "affiliate/creator" in u or "target-collaboration" in u:
                should_close = True
            elif ("tiktok.com" in u or "tiktokshop" in u):
                # Keep at most 1 newest tab per non-affiliate TikTok path so active wf12/wf13/wf14 tabs aren't killed
                if base_path in seen_other_paths:
                    should_close = True
                else:
                    seen_other_paths.add(base_path)
            if should_close:
                try:
                    pg.close()
                    closed += 1
                except Exception:
                    pass
    except Exception:
        pass
    return closed


def run_outreach(
    product_ids: list[str],
    commission_pct: int = 15,
    target_count: int = 2000,
    run_count: int = 0,
    per_product_count: int = 0,
    batch_size: int = 50,
    wave_prefix: str = "",
    categories_override: list[str] | None = None,
    message_override: str = "",
    tier_strategy: str = "high_first",
    cdp_port: int = 9223,
):
    from playwright.sync_api import sync_playwright

    ledger = _load_ledger()
    n_prods = max(1, len(product_ids))
    # Compute per-product quota cleanly (each product gets its OWN independent single-product plans!)
    if per_product_count > 0:
        quota_each = per_product_count
    elif run_count > 0:
        quota_each = max(10, (run_count + n_prods - 1) // n_prods)
    else:
        quota_each = batch_size

    print(
        f"=== 🤝 WF3 单品独立建联引擎启动 (SOP v4.0 | 独立窗口 CDP {cdp_port}) | 单品数={len(product_ids)} | 每品目标={quota_each}人 | 佣金={commission_pct}% | 内容=短视频 | 有效期>=35天 ===",
        flush=True,
    )

    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    channel = _detect_browser_channel()
    total_sent_all = 0

    ensure_cdp_browser(port=cdp_port, start_url=FIND_CREATORS_URL, sync_from_port=9222)
    with acquire_cdp_lock("WF3", wait_timeout_s=600, port=cdp_port), sync_playwright() as p:
        attached = False
        ctx = None
        try:
            browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=8000)
            ctx = browser.contexts[0]
            attached = True
            print(f"[WF3] 已接管独立建联专用 Chrome (CDP {cdp_port})，与传视频/报活动彻底隔离、互不暂停！", flush=True)
        except Exception:
            pass
        if not attached:
            launch_kwargs = dict(
                user_data_dir=str(PROFILE_DIR),
                headless=False,
                viewport={"width": 1440, "height": 920},
                args=["--disable-blink-features=AutomationControlled"],
            )
            if channel:
                launch_kwargs["channel"] = channel
            ctx = p.chromium.launch_persistent_context(**launch_kwargs)
        if attached:
            # Reuse an existing affiliate/creator tab instead of spawning endless new tabs on every wave!
            existing_creator = [
                pg for pg in list(ctx.pages)
                if "affiliate/creator" in (pg.url or "").lower() or "target-collaboration" in (pg.url or "").lower()
            ]
            if existing_creator:
                page = existing_creator[-1]
            elif ctx.pages and any(k in (ctx.pages[-1].url or "").lower() for k in ("tiktok.com", "about:blank")):
                page = ctx.pages[-1]
            else:
                page = ctx.new_page()
            pruned = _prune_stale_tabs(ctx, page)
            if pruned:
                print(f"  [TAB-GC] 清理了 {pruned} 个历史残留 TikTok 标签页（当前仅保留 1 个建联工作页）", flush=True)
        else:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
        install_bytedance_blocker(page)

        try:
            try:
                page.goto(FIND_CREATORS_URL, wait_until="commit", timeout=45000)
            except Exception:
                pass
            time.sleep(5)

            if not _wait_login_if_needed(page):
                print("❌ 等待登录/验证超时，安全退出。", flush=True)
                return

            # Track ONLY truly confirmed-exhausted tier bands across products (never poison 3-4级 because 1 product ran out of P1!)
            exhausted_bands: set[str] = set() if tier_strategy == "high_first" else {"7-8", "5-6", "3-4"}
            need_reload_before_batch = False

            # Load 24h per-SKU daily quota config & sort products by lowest daily completion % first (starved/new SKUs first!)
            dq_cfg = _load_daily_quota_cfg()
            dq_map = dq_cfg.get("per_product_daily_quota") or {}
            if dq_map:
                def _fill_ratio(p_id: str) -> tuple[float, int]:
                    cap = int((dq_map.get(p_id) or {}).get("daily_quota") or 400)
                    prio = int((dq_map.get(p_id) or {}).get("priority") or 99)
                    sent24 = _count_sent_last_24h(ledger["by_product"].get(p_id) or {})
                    return (sent24 / max(1, cap), prio)
                product_ids = sorted(product_ids, key=_fill_ratio)

            for pid in product_ids:
                prof = SINGLE_SKU_PROFILES.get(pid, {
                    "slug": f"SKU{pid[-6:]}",
                    "name_zh": f"商品{pid[-6:]}",
                    "primary_categories": ["家居用品"],
                    "related_categories": ["美妆个护", "厨具"],
                    "message_vi": "",
                })
                sku_slug = wave_prefix + "_" + prof["slug"] if wave_prefix else prof["slug"]
                msg_to_use = message_override.strip() or prof.get("message_vi", "")

                # 4-stage progressive category expansion: P1 Core -> P2 Strong Cross -> P3 Broad Lifestyle -> P4 All-Site Pool
                if categories_override:
                    cat_stages = [("指定类目", categories_override)]
                else:
                    cat_stages = [
                        ("P1主类目", prof["primary_categories"]),
                        ("P2强相关类目", prof["related_categories"]),
                        ("P3泛生活大盘", prof.get("broad_categories") or ["家居用品", "美妆个护", "母婴用品", "食品饮料"]),
                        ("P4全类目扩池", []),
                    ]

                prod_rec = ledger["by_product"].setdefault(pid, {"total_invited": 0, "invited_handles": [], "batches": []})
                known_handles = set(h.lower() for h in (prod_rec.get("invited_handles") or []))
                for k_prev, rec_prev in (ledger.get("by_product") or {}).items():
                    if pid in [x.strip() for x in str(k_prev).split(",")]:
                        known_handles.update(h.lower() for h in (rec_prev.get("invited_handles") or []))
                already = int(prod_rec.get("total_invited", 0))
                rem_prod = quota_each if (per_product_count > 0 or run_count > 0) else max(0, target_count - already)
                dq_info = dq_map.get(pid) if isinstance(dq_map, dict) else None
                eff_commission_pct = int((dq_info or {}).get("commission_pct") or commission_pct)
                if dq_info and "daily_quota" in dq_info and int(dq_info.get("daily_quota") or 0) <= 0:
                    print(f"\n  ⏸️ [0配额暂停] {prof['name_zh']} ({pid}) 当前日配额=0（{dq_info.get('reason','暂停')}），自动把高阶达人额度留给盈利主品！", flush=True)
                    continue
                if dq_info and int(dq_info.get("daily_quota") or 0) > 0:
                    daily_cap = int(dq_info["daily_quota"])
                    wave_cap = int(dq_cfg.get("wave_per_sku") or 100)
                    today_sent = _count_sent_last_24h(prod_rec)
                    daily_rem = max(0, daily_cap - today_sent)
                    rem_prod = min(rem_prod, daily_rem, wave_cap)
                    if daily_rem <= 0:
                        print(f"\n  ✅ [24h分品配额] {prof['name_zh']} ({pid}) 今日已完成 {today_sent}/{daily_cap} 人，自动让出额度给未满品！", flush=True)
                        continue
                    print(f"\n================ 🎯 单品独立建联：{prof['name_zh']} ({pid}) | 佣金={eff_commission_pct}% | 本波={rem_prod}人 (今日已发 {today_sent}/{daily_cap} | 累计={already}) ================", flush=True)
                else:
                    print(f"\n================ 🎯 单品独立建联：{prof['name_zh']} ({pid}) | 佣金={eff_commission_pct}% | 目标={rem_prod}人 (每计划满编{batch_size}人 | 4级扩池+6排序轮换) ================", flush=True)
                if rem_prod <= 0:
                    print(f"  ✅ {prof['name_zh']} 已达成累计目标 ({already}/{target_count})，跳过。", flush=True)
                    continue

                sent_this_prod = 0
                batch_no = len(prod_rec.get("batches") or []) + 1
                # STRICT PRIORITY ORDER (SOP v6.0 Zero-Quota Quality Engine):
                # Exhaust ALL Lv7-8 -> Lv5-6 -> Lv3-4 FIRST; once weekly high-tier quota = 0,
                # strictly hit ACTIVE VIDEO-SELLING Lv1-2 FIRST (like Benchmark Store A's 2k-5k KOCs!),
                # ONLY falling back to Lv0 (still video_only + sorted by sales/views!) if Lv1-2 is exhausted!
                tier_bands = (
                    [["1 级", "2 级"], ["0 级"]]
                    if tier_strategy != "high_first"
                    else [["7 级", "8 级"], ["5 级", "6 级"], ["3 级", "4 级"], ["1 级", "2 级"], ["0 级"]]
                )
                rot = (batch_no - 1) % len(SORT_OPTIONS_VI)
                ordered_sorts = SORT_OPTIONS_VI[rot:] + SORT_OPTIONS_VI[:rot]
                koc_kws = prof.get("koc_keywords") or ["review", "giadung", "taphoa", "sandeal", "unbox"]
                kw_rot = (batch_no - 1) % len(koc_kws)
                ordered_kws = koc_kws[kw_rot:] + koc_kws[:kw_rot]
                work_stages: list[tuple[list[str], str, list[str], str, str]] = []
                for lv in tier_bands:
                    bk = _tier_band_key(lv)
                    if bk in ("1-2", "0") and not categories_override:
                        # SOP v6.0: NEVER waste unlimited waves on dead `相关性` zombies!
                        # Prioritize P1/P2 category sorted by 成交件数 -> 视频平均播放量, then KOC keywords sorted by 成交件数!
                        for sb in ["成交件数", "视频平均播放量"]:
                            for (sl, cs) in cat_stages[:2]:
                                work_stages.append((lv, f"高转化短视频·{sl}", cs, sb, ""))
                        for kw in ordered_kws[:6]:
                            for sb in ["成交件数", "视频平均播放量"]:
                                work_stages.append((lv, f"KOC实单搜词:{kw}", [], sb, kw))
                        for sb in ["成交件数", "粉丝数"]:
                            for (sl, cs) in cat_stages[2:]:
                                work_stages.append((lv, sl, cs, sb, ""))
                    else:
                        for sb in ordered_sorts[:3]:
                            for (sl, cs) in cat_stages:
                                work_stages.append((lv, sl, cs, sb, ""))
                ws_idx = 0

                while sent_this_prod < rem_prod and ws_idx < len(work_stages):
                    if _check_captcha(page):
                        print("⚠️ 检测到安全验证/滑块，正在置顶浏览器并弹出桌面提醒窗请老板手动处理...", flush=True)
                        if not desktop_alert_captcha_wait(
                            page,
                            port=cdp_port,
                            context_label=f"WF3 达人建联 ({prof['name_zh']})",
                            check_still_captcha=lambda: _check_captcha(page),
                        ):
                            print("⏹️ 老板未继续/滑块仍在，按合规红线安全退出。", flush=True)
                            return

                    levels, stage_label, cats, sort_by, search_kw = work_stages[ws_idx]
                    band_key = _tier_band_key(levels)
                    if band_key in exhausted_bands:
                        ws_idx += 1
                        continue

                    need = min(batch_size, rem_prod - sent_this_prod)
                    print(f"\n[{prof['name_zh']} | Batch #{batch_no} | {stage_label} {cats or (search_kw or '全类目')} | 档位 {levels} | 排序 {sort_by}] 目标勾选 {need} 人...", flush=True)

                    try:
                        if need_reload_before_batch or ("affiliate/creator" not in (page.url or "")):
                            try:
                                page.goto(FIND_CREATORS_URL, wait_until="commit", timeout=45000)
                            except Exception:
                                pass
                            time.sleep(4)
                        need_reload_before_batch = True

                        # Live top-right TikTok quota banner check (0.01s skip of truly exhausted Lv7-8 / Lv5-6 / Lv3-4!)
                        live_exhausted = _read_exhausted_tier_bands(page)
                        if live_exhausted:
                            exhausted_bands.update(live_exhausted)
                        if band_key in exhausted_bands:
                            print(f"  [实时额度横幅] TikTok 明确显示 {band_key} 级已达本周上限，0.01s 秒切下一档！", flush=True)
                            ws_idx += 1
                            continue

                        is_unlimited_band = band_key in ("1-2", "0")
                        _apply_filters(page, cats, levels, video_only=is_unlimited_band, sort_by=sort_by, search_keyword=search_kw)
                        is_high_tier = not is_unlimited_band
                        handles, quota_hit = _select_fresh_creators(page, need, known_handles, check_quota=is_high_tier)

                        if quota_hit and not handles:
                            exhausted_bands.add(band_key)
                            print(f"  [逐档降级] 确认 {band_key} 级本周额度已用尽，切入下一档位（绝不跳过未用完的 3-4级！）", flush=True)
                            ws_idx += 1
                            continue

                        if not handles:
                            print(f"  [自动扩池] {stage_label} ({band_key}级 | {sort_by}) 暂无未邀达人，立刻切至下一扩池类目/排序！", flush=True)
                            ws_idx += 1
                            continue

                        # ANTI-TINY-PLAN GUARD: never spam 1-15 person micro-plans when quota isn't capped & wider pools exist!
                        min_full_batch = min(need, 20)
                        has_more_in_band = any(
                            _tier_band_key(work_stages[k][0]) == band_key for k in range(ws_idx + 1, len(work_stages))
                        )
                        if (not quota_hit) and len(handles) < min_full_batch and has_more_in_band:
                            print(
                                f"  [满编防碎单] {stage_label} ({sort_by}) 仅筛出 {len(handles)} 人 (<{min_full_batch} 人门槛)，"
                                f"拒绝发小碎单，自动切入更宽类目/新排序凑满 50 人大计划！",
                                flush=True,
                            )
                            ws_idx += 1
                            continue

                        if quota_hit:
                            exhausted_bands.add(band_key)

                        print(f"  ✓ 已勾选 {len(handles)} 位全新达人（示例：{', '.join(handles[:5])}）", flush=True)

                        # Click 批量邀请 via DOM click (100% immune to Seller Assistant sidebar!) -> 创建新邀请 -> 邀请
                        _dismiss_right_rail(page)
                        inv_btn = page.locator("button:has-text('批量邀请')").first
                        inv_btn.wait_for(state="visible", timeout=8000)
                        inv_btn.evaluate("el => el.click()")
                        time.sleep(1.5)

                        modal = page.locator("[role='dialog'], .arco-modal, body > div").last
                        create_tab = modal.get_by_text("创建新邀请", exact=True)
                        if create_tab.count() > 0:
                            create_tab.evaluate("el => el.click()")
                            time.sleep(0.8)
                        modal_inv_btn = modal.get_by_role("button", name="邀请", exact=True)
                        if modal_inv_btn.count() > 0:
                            modal_inv_btn.evaluate("el => el.click()")
                        else:
                            page.get_by_role("button", name="邀请", exact=True).last.evaluate("el => el.click()")
                        page.wait_for_url("**/target-invitation/create**", timeout=20000)
                        time.sleep(2.2)
                        _dismiss_right_rail(page)

                        # 1) High-CTR Vietnamese Hook Plan Name (visible to creators in their invite inbox!)
                        hook_base = prof.get("title_hook") or sku_slug
                        inv_name = f"{hook_base} {stage_label[:2]}B{batch_no}_{time.strftime('%m%d')}"[:48]
                        name_inp = page.locator("input[placeholder*='邀请名称'], input[placeholder*='请输入名称']").first
                        name_inp.wait_for(state="visible", timeout=15000)
                        name_inp.fill(inv_name)

                        # 2) Expiry >= 30 days (+35 days into next month!)
                        exp_val = _pick_expiry_min_30d(page)

                        # 3) Product-specific Vietnamese outreach script + live PC 9225 Zalo (0789.350.721 -> 789350721)
                        last_zalo = ""
                        zalo_inp = page.locator("input[placeholder='输入Zalo 账号'], input[placeholder*='Zalo']").first
                        if zalo_inp.count() > 0:
                            try:
                                zalo_inp.click(force=True)
                                page.keyboard.press("Control+A")
                                page.keyboard.press("Backspace")
                                zalo_inp.fill("789350721")
                                zalo_inp.press("Tab")
                            except Exception:
                                pass
                            last_zalo = zalo_inp.input_value()
                        msg_box = page.locator("textarea").first
                        last_message_sent = ""
                        if msg_box.count() > 0:
                            if msg_to_use:
                                msg_box.fill(msg_to_use)
                            last_message_sent = msg_box.input_value()

                        # 4) Preferred Content Format = 短视频
                        fmt_val = _select_short_video_format(page)

                        print(
                            f"  ✓ 单品计划：{inv_name} | 有效期：{exp_val} | 内容形式：{fmt_val} | Zalo：{last_zalo}",
                            flush=True,
                        )
                        print(f"  ✓ 专属话术：{last_message_sent.splitlines()[0][:85]}...", flush=True)

                        # 5) Add ONLY THIS ONE PRODUCT + set per-SKU tiered standard commission & Shop Ads Commission (7% = +2% over 本土店A 5%!)
                        eff_ads_comm_pct = int(prof.get("shop_ads_comm_pct", 7))
                        allow_free_sample = bool(prof.get("free_sample", False))
                        _add_single_product_and_commission(page, pid, eff_commission_pct, shop_ads_comm_pct=eff_ads_comm_pct)

                        # 5b) Set Free Sample toggle strictly OFF for legacy 4 SKUs (0 sample shipping bleed!), ON only for warehouse-ready new product (Magic Eraser V4)
                        _set_free_sample_toggle(page, enable_free_sample=allow_free_sample)

                        # 6) Click 发送 via DOM .click() (immune to Seller Assistant floating sidebar)
                        send_btn = page.get_by_role("button", name="发送", exact=True).last
                        send_btn.wait_for(state="visible", timeout=10000)
                        time.sleep(0.8)
                        resp_data = None
                        try:
                            with page.expect_response(
                                lambda r: ("invitation_group/create" in r.url or "target_collaboration" in r.url) and r.request.method == "POST",
                                timeout=20000,
                            ) as resp_info:
                                send_btn.evaluate("el => el.click()")
                            resp_data = resp_info.value.json()
                        except Exception:
                            time.sleep(3)

                        # 7) Overlap dialog -> STRICTLY Option B (`从此邀请中移除达人`, NEVER overwrite old plans!)
                        overlap_removed = 0
                        if page.get_by_text("从此邀请中移除达人", exact=False).count() > 0 or page.get_by_text("解决这些重叠问题", exact=False).count() > 0:
                            try:
                                ov_txt = page.evaluate("() => (document.body.innerText || '')")
                                m_ov = re.search(r"已邀请\s*(\d+)\s*位达人合作", ov_txt)
                                if m_ov:
                                    overlap_removed = int(m_ov.group(1))
                            except Exception:
                                pass
                            print(f"  ⚠️ 检测到 {overlap_removed or '少量'} 位达人重叠，严格选 B（从此邀请中移除达人，0 覆盖旧计划）...", flush=True)
                            page.evaluate(
                                """() => {
                                    for (const el of document.querySelectorAll('label, div, span')) {
                                        const t = (el.innerText || '').trim();
                                        if (t.startsWith('从此邀请中移除达人') && t.length < 40) {
                                            const radio = el.querySelector('input[type="radio"]') || el.closest('label') || el;
                                            radio.click();
                                            break;
                                        }
                                    }
                                }"""
                            )
                            time.sleep(0.6)
                            go_btn = page.locator("button:has-text('去解决')").last
                            if go_btn.count() > 0:
                                try:
                                    go_btn.evaluate("el => el.click()")
                                    time.sleep(1.0)
                                    # TikTok VN pops a 2nd confirmation modal: "从此邀请中移除 N 位达人？" -> teal [移除]
                                    rm_btn = page.locator("button").filter(has_text=re.compile(r"^移除$")).last
                                    if rm_btn.count() > 0:
                                        try:
                                            with page.expect_response(
                                                lambda r: ("invitation_group/create" in r.url or "target_collaboration" in r.url) and r.request.method == "POST",
                                                timeout=15000,
                                            ) as resp_ov:
                                                rm_btn.evaluate("el => el.click()")
                                            resp_data = resp_ov.value.json()
                                        except Exception:
                                            time.sleep(2.5)
                                except Exception:
                                    time.sleep(2.5)
                            if "target-invitation/create" in (page.url or ""):
                                try:
                                    with page.expect_response(
                                        lambda r: ("invitation_group/create" in r.url or "target_collaboration" in r.url) and r.request.method == "POST",
                                        timeout=15000,
                                    ) as resp_info2:
                                        send_btn.evaluate("el => el.click()")
                                    resp_data = resp_info2.value.json()
                                except Exception:
                                    time.sleep(2.5)

                        inv_id = ""
                        if isinstance(resp_data, dict):
                            inv_id = str(
                                ((resp_data.get("data") or {}).get("invitation") or {}).get("id")
                                or (resp_data.get("data") or {}).get("invitation_group_id")
                                or ""
                            )

                        if not inv_id and "target-invitation/create" in (page.url or ""):
                            print(f"  [WARN] 未捕获真实 Invitation ID 且仍停留在创建页，记录重叠达人并切至下一扩池阶段继续！", flush=True)
                            page.screenshot(path=str(ROOT / "config/_wf3_debug.png"))
                            known_handles.update(handles)
                            prod_rec["invited_handles"] = sorted(known_handles)
                            _save_ledger(ledger)
                            ws_idx += 1
                            continue

                        sent_cnt = max(1, len(handles) - overlap_removed)
                        sent_this_prod += sent_cnt
                        total_sent_all += sent_cnt
                        known_handles.update(handles)

                        batch_entry = {
                            "batch": inv_name,
                            "invitation_id": inv_id or "confirmed_nav",
                            "product_id": pid,
                            "product_name": prof["name_zh"],
                            "category_stage": stage_label,
                            "categories": cats or ["全类目"],
                            "sort_by": sort_by,
                            "tier": ",".join(levels),
                            "expiry": exp_val,
                            "content_format": fmt_val,
                            "count": sent_cnt,
                            "overlap_removed": overlap_removed,
                            "commission_pct": eff_commission_pct,
                            "shop_ads_commission_pct": eff_ads_comm_pct,
                            "free_sample": allow_free_sample,
                            "zalo": last_zalo,
                            "message": last_message_sent,
                            "sample_handles": handles[:10],
                            "sent_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                        }
                        ledger["total_invited"] = int(ledger.get("total_invited", 0)) + sent_cnt
                        ledger["batches"].append(batch_entry)
                        prod_rec["total_invited"] = int(prod_rec.get("total_invited", 0)) + sent_cnt
                        prod_rec["invited_handles"] = sorted(known_handles)
                        prod_rec["batches"].append(batch_entry)
                        _save_ledger(ledger)

                        print(
                            f"[PROGRESS {prof['name_zh']} {sent_this_prod}/{rem_prod} | 全局累计 {ledger['total_invited']}] "
                            f"✅ 单品计划 {inv_name} (ID={inv_id or 'OK'} | 有效期={exp_val} | {fmt_val} | 佣金={eff_commission_pct}%/Ads={eff_ads_comm_pct}% | 样品={'ON' if allow_free_sample else 'OFF'}) 已发送！",
                            flush=True,
                        )
                        batch_no += 1

                        # Prune any target="_blank" tabs spawned by TikTok during this batch, then return to Find Creators
                        if attached:
                            _prune_stale_tabs(ctx, page)
                        try:
                            page.goto(FIND_CREATORS_URL, wait_until="commit", timeout=45000)
                        except Exception:
                            pass
                        time.sleep(4)
                    except Exception as exc:
                        print(f"[WARN {prof['name_zh']} Batch #{batch_no}] 单次异常已安全恢复，切下一扩池阶段继续：{exc}", flush=True)
                        try:
                            page.screenshot(path=str(ROOT / "config/_wf3_debug.png"))
                        except Exception:
                            pass
                        ws_idx += 1
                        need_reload_before_batch = True
                        continue
        finally:
            try:
                if attached:
                    # Keep 1 clean tab open in dedicated CDP 9223 (closing the last tab closes the entire Chrome window!)
                    if len(ctx.pages) > 1:
                        page.close()
                    _prune_stale_tabs(ctx, ctx.pages[0] if ctx.pages else None)
                elif ctx is not None:
                    ctx.close()
            except Exception:
                pass

    print(f"\n=== 🤝 WF3 单品建联结束 | 本轮新增={total_sent_all}人 | 全局累计={ledger['total_invited']}人 ===", flush=True)


def main():
    ap = argparse.ArgumentParser(description="Workflow 3: Automated Single-Product Creator Outreach (SOP v4.0)")
    ap.add_argument("--products", default=DEFAULT_CORE4_PRODUCTS, help="Comma-separated product IDs (each gets its OWN single-product plan!)")
    ap.add_argument("--categories", default="", help="Optional override categories (leave empty to auto-use per-SKU Primary -> Related 2-stage categories!)")
    ap.add_argument("--commission", type=int, default=15)
    ap.add_argument("--target", type=int, default=2000, help="Cumulative per-product target")
    ap.add_argument("--run-count", type=int, default=0, help="Total new creators across listed products in THIS run")
    ap.add_argument("--per-product", type=int, default=0, help="Exact new creators per product in THIS run (overrides --run-count)")
    ap.add_argument("--batch-size", type=int, default=50)
    ap.add_argument("--wave-prefix", default="")
    ap.add_argument("--message", default="", help="Optional override message (leave empty to auto-use per-SKU Vietnamese script!)")
    ap.add_argument("--tier-strategy", default="high_first", choices=["high_first", "low_only"])
    ap.add_argument("--cdp-port", type=int, default=9223, help="Dedicated Chrome CDP port (default 9223, isolated from WF5/WF9 on 9222)")
    ap.add_argument("--loop-forever", action="store_true", help="Run 7x24 continuous outreach waves without stopping")
    ap.add_argument("--sleep-between-waves", type=int, default=1200, help="Seconds to pause between waves in --loop-forever mode")
    args = ap.parse_args()
    pids = [x.strip() for x in args.products.split(",") if x.strip()]
    # Hard guardrail: NEVER send affiliate outreach or free samples to pure Product-Card-Only test links!
    pc_cfg = ROOT / "config" / "product_card_only_test.json"
    if pc_cfg.exists():
        try:
            pc_excl = set(str(x) for x in (json.loads(pc_cfg.read_text(encoding="utf-8")).get("product_card_only_ids") or []))
            blocked = [x for x in pids if x in pc_excl]
            if blocked:
                print(f"[WF3 GUARDRAIL] 自动屏蔽纯商品卡测试链接（禁发达人寄样）: {blocked}", flush=True)
                pids = [x for x in pids if x not in pc_excl]
        except Exception:
            pass
    # Hard guardrail 2: NEVER send affiliate outreach to Codex-isolated assets or in-transit SKUs!
    safe_pids = []
    for x in pids:
        blk_cx, why_cx = codex_guard.is_codex_protected(x)
        blk_tr, why_tr = codex_guard.is_in_transit_protected(x)
        if blk_cx or blk_tr:
            print(f"[WF3 ISOLATION GUARD] 自动屏蔽隔离/在途商品: {x} ({why_cx or why_tr})", flush=True)
            continue
        safe_pids.append(x)
    pids = safe_pids
    cats = [x.strip() for x in args.categories.split(",") if x.strip()] or None
    wave_idx = 1
    while True:
        wp = f"{args.wave_prefix}_W{wave_idx}" if (args.loop_forever and args.wave_prefix) else args.wave_prefix
        run_outreach(
            pids,
            commission_pct=args.commission,
            target_count=args.target,
            run_count=args.run_count,
            per_product_count=args.per_product,
            batch_size=args.batch_size,
            wave_prefix=wp,
            categories_override=cats,
            message_override=args.message,
            tier_strategy=args.tier_strategy,
            cdp_port=args.cdp_port,
        )
        if not args.loop_forever:
            break
        wave_idx += 1
        print(f"[WF3 7x24] 本波建联完毕，休眠 {args.sleep_between_waves}s 后自动开启第 {wave_idx} 波全新达人建联...", flush=True)
        time.sleep(max(60, args.sleep_between_waves))


if __name__ == "__main__":
    main()
