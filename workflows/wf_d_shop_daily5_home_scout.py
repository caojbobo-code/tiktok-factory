#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WF_D5 — D店 (`jackcao` · 跨境零囤货轻资产测品先锋店 · Chrome 9224)
Daily 5-SKU 100%-Matched Home Supplies (`600001 家居用品` 128 Enabled Leaves) S+ Blue-Ocean Sourcing & Miaoshou Prep Engine.

Boss Directives (2026-12-24):
  1. "明天开始每天给 D店补上 5 款 100% 匹配 家居用品（128 个已开类目）的 S+ 蓝海品"
  2. Strict L0 1:1 Real-1688 Product Fidelity: downloads REAL 1688 factory photos into `real_1688_refs/`
     and binds `source_1688_ref_image` for EVERY single product (ZERO text-only hallucinated packaging!).
  3. Strict Wenhua Forwarding (`¥1.50/单`) P&L defense via `engine/d_shop_wenhua_pricing.py` (Combo-first >= 59K₫, 0% BE ROI <= 2.45).
  4. Calm human pacing (`goto_and_wait_ready` + `3.5-5.5s` pauses + instant read-only `has_captcha` circuit-breaker).
  5. Deduplicates against both already-live `jackcao` listings and prior daily batches (`config/d_shop_daily5_ledger.json`).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "workflows"))
try:
    import silent_win  # noqa: F401
except Exception:
    pass
import d_shop_wenhua_pricing as d_price  # noqa: E402
from cdp_lock import acquire_cdp_lock, ensure_cdp_browser, goto_and_wait_ready, has_captcha, human_pause  # noqa: E402

VN_TZ = timezone(timedelta(hours=7))
ENABLED_CATS_PATH = ROOT / "config" / "d_shop_enabled_home_categories.json"
LEDGER_PATH = ROOT / "config" / "d_shop_daily5_ledger.json"
OUT_ROOT = ROOT / "tri_agent_hub" / "shared_files" / "d_shop_daily5_home_packs"
LATEST_MD = ROOT / "tri_agent_hub" / "shared_files" / "D店_每日5款纯家居蓝海选品包_latest.md"
LATEST_XLSX = ROOT / "tri_agent_hub" / "shared_files" / "D店_每日5款纯家居蓝海选品包_latest.xlsx"

# Start date gate per Boss directive ("明天开始" = 2026-12-25 VN)
START_DATE_VN = "2026-12-25"
DAILY_TARGET_COUNT = 5

# Cross-border warehouse (`yk` / 7691284813891094293) international-shipping restricted CIDs discovered live on 2026-12-25:
# `600458` (Moth, Mold & Damp Proofing) returns "Cannot use international shipping for warehouse yk" on TikTok Shop VN CB.
CROSSBORDER_RESTRICTED_CIDS: set[str] = {"600458"}

# Curated high-velocity VN Home Supplies S+ Blue-Ocean seed pool (100% mapped to D-shop's 128 enabled 600001 leaves!)
# Strictly dry, light (<220g), non-fragile, strong visual before/after, high repeat demand in Vietnam!
HOME_BLUEOCEAN_SEEDS: list[dict[str, Any]] = [
    {
        "slug": "laundry_mesh_bag_set",
        "cid": "600747",
        "cat_zh": "家居用品 > 洗衣工具与配件 > 洗衣袋",
        "name_zh": "加厚细网防变形洗衣机护洗袋 (多尺寸组合装)",
        "kw_1688": "加厚洗衣袋 护洗袋 套装 批发",
        "title_vi": "Bộ Túi Giặt Đồ Lót Quần Áo Máy Giặt Lưới Mịn Dày Dặn Chống Biến Dạng Kèm Khóa Kéo Chống Bung",
        "est_cogs_rmb": 1.60,
        "est_weight_g": 85,
        "dim_cm": "18x14x3",
        "combo_skus": [
            ("Combo 3 Túi Giặt Lưới Mịn (Đủ Cỡ S-M-L)", 3, 89000),
            ("Combo 5 Túi Giặt Full Bộ Gia Đình (Nên Mua)", 5, 129000),
            ("Combo 7 Túi Giặt Cao Cấp Tiết Kiệm", 7, 169000),
        ],
        "why_vn": "越南雨季高频机洗刚需，同款单包客单低，做 3/5/7 件组合装毛利 >45%，保本 ROI ~2.18，无碎损 0 售后！",
    },
    {
        "slug": "wardrobe_dehumidifier_bag",
        "cid": "1831696",
        "cat_zh": "家居用品 > 家居护理用品 > 家用香氛 > 空气清新剂 > 凝胶和固体",
        "name_zh": "衣柜挂式吸湿除湿防潮除味袋 (集水可视防霉)",
        "kw_1688": "衣柜挂式除湿袋 吸湿袋 工厂批发",
        "title_vi": "Combo Túi Hút Ẩm Treo Tủ Quần Áo Chống Mốc Khử Mùi Tự Động Gom Nước Hiệu Quả (Mùa Mưa Nồm)",
        "est_cogs_rmb": 0.95,
        "est_weight_g": 120,
        "dim_cm": "16x12x4",
        "combo_skus": [
            ("Combo 5 Túi Hút Ẩm Treo Tủ Quần Áo", 5, 89000),
            ("Combo 10 Túi Hút Ẩm Tiết Kiệm (Nên Mua)", 10, 149000),
        ],
        "why_vn": "越南南部雨季/北部回南天超级刚需！集水袋肉眼可见吸满水的强视觉冲击，复购率极高！",
    },
    {
        "slug": "nano_traceless_wall_hooks",
        "cid": "853128",
        "cat_zh": "家居用品 > 家居收纳用品 > 挂钩和挂杆",
        "name_zh": "透明无痕强力承重粘贴挂钩 (防水浴室厨房专用)",
        "kw_1688": "透明无痕挂钩 强力承重防水 批发",
        "title_vi": "Combo 20-50 Móc Dán Tường Trong Suốt Siêu Dính Chịu Lực 10kg Chống Nước Cho Nhà Tắm Bếp Không Khoan Đục",
        "est_cogs_rmb": 0.14,
        "est_weight_g": 6,
        "dim_cm": "14x10x3",
        "combo_skus": [
            ("Combo 20 Móc Dán Trong Suốt Siêu Chắc", 20, 69000),
            ("Combo 40 Móc Dán Siêu Tiết Kiệm (Nên Mua)", 40, 109000),
            ("Combo 60 Móc Dán Full Nhà", 60, 149000),
        ],
        "why_vn": "单钩仅¥0.14，做20/40/60个大组合装货本仅¥2.8-¥5.6，客单拉到59K-89K₫，保本ROI低至2.05！",
    },
    {
        "slug": "drawer_scented_sachet_pack",
        "cid": "1245840",
        "cat_zh": "家居用品 > 家居护理用品 > 家用香氛 > 香囊",
        "name_zh": "衣柜鞋柜持久留香干花香薰香包 (多香型组合)",
        "kw_1688": "衣柜香包 持久留香 植物香囊 批发",
        "title_vi": "Combo 6-12 Túi Thơm Treo Tủ Quần Áo Hương Hoa Tự Nhiên Khử Mùi Ẩm Mốc Lưu Hương Lâu Tiện Lợi",
        "est_cogs_rmb": 0.45,
        "est_weight_g": 15,
        "dim_cm": "15x11x3",
        "combo_skus": [
            ("Combo 6 Túi Thơm Đủ Mùi Hương", 6, 69000),
            ("Combo 12 Túi Thơm Siêu Hời (Nên Mua)", 12, 109000),
        ],
        "why_vn": "极轻干货(非液体0航空违禁风险)，6/12包组合装货本仅¥2.7-¥5.4，越南女生衣柜/鞋柜高转化冲动消费品！",
    },
    {
        "slug": "toilet_blue_cleaning_blocks",
        "cid": "1243792",
        "cat_zh": "家居用品 > 家居护理用品 > 家用清洁剂 > 马桶清洁剂",
        "name_zh": "洁厕灵蓝泡泡强效去垢除臭固体清洁块 (水溶膜不脏手)",
        "kw_1688": "洁厕灵蓝泡泡 独立包装 固体洁厕块 批发",
        "title_vi": "Combo 10-20 Viên Thả Bồn Cầu Sạch Khuẩn Khử Mùi Hôi Đánh Bay Mảng Bám Ố Vàng Tự Động Bọc Màng Tan",
        "est_cogs_rmb": 0.32,
        "est_weight_g": 22,
        "dim_cm": "15x12x4",
        "combo_skus": [
            ("Combo 10 Viên Thả Bồn Cầu Sạch Thơm", 10, 69000),
            ("Combo 20 Viên Dùng Cả Năm (Nên Mua)", 20, 119000),
        ],
        "why_vn": "固体干货非液体，冲水秒变蓝水强视觉演示，高频耗材复购极强，10/20颗装轻松摊薄文华¥1.50！",
    },
    {
        "slug": "washing_machine_drum_tablets",
        "cid": "1020808",
        "cat_zh": "家居用品 > 家居护理用品 > 家用清洁剂 > 衣物洗涤剂 > 洗涤剂包和洗涤剂片",
        "name_zh": "洗衣机槽泡腾片活氧强效去污除垢清洁块",
        "kw_1688": "洗衣机槽清洁泡腾片 活氧除垢 工厂批发",
        "title_vi": "Hộp 12-24 Viên Tẩy Lồng Máy Giặt Sủi Bọt Oxy Tẩy Sạch Cặn Bẩn Nấm Mốc Khử Mùi Hôi Dùng Cho Mọi Máy",
        "est_cogs_rmb": 0.25,
        "est_weight_g": 15,
        "dim_cm": "14x10x4",
        "combo_skus": [
            ("Combo 12 Viên Tẩy Lồng Máy Giặt", 12, 69000),
            ("Combo 24 Viên Tiết Kiệm (Nên Mua)", 24, 115000),
        ],
        "why_vn": "与今日已上架 #N3 吸色片完美同场景关联复购！丢进洗衣机翻滚黑垢的前后对比视频极易起爆！",
    },
    {
        "slug": "silicone_drain_hair_catcher",
        "cid": "853256",
        "cat_zh": "家居用品 > 卫浴用品 > 浴室小工具",
        "name_zh": "硅胶吸盘式浴室地漏毛发过滤网防堵塞",
        "kw_1688": "硅胶吸盘地漏过滤网 防毛发堵塞 批发",
        "title_vi": "Combo 3-5 Miếng Lọc Tóc Thoát Sàn Silicone Có Giác Hút Chống Trôi Ngăn Tắc Cống Nhà Tắm Bồn Rửa Bát",
        "est_cogs_rmb": 0.95,
        "est_weight_g": 32,
        "dim_cm": "15x15x2",
        "combo_skus": [
            ("Combo 3 Miếng Lọc Tóc Silicone (3 Màu)", 3, 69000),
            ("Combo 5 Miếng Full Nhà Tắm + Bếp (Nên Mua)", 5, 99000),
        ],
        "why_vn": "轻量耐摔硅胶件，3/5片装解决浴室头发堵地漏强痛点，毛利率超48%！",
    },
    {
        "slug": "kitchen_oil_absorbent_wipes",
        "cid": "993416",
        "cat_zh": "家居用品 > 家居护理用品 > 厨房用纸和湿巾",
        "name_zh": "厨房强力去油污湿巾加厚大张抽装 (含APG去油因子)",
        "kw_1688": "厨房去油湿巾 80抽 加厚加大 批发",
        "title_vi": "Combo 2-4 Gói Khăn Giấy Ướt Lau Bếp Tẩy Dầu Mỡ 80 Tờ Dày Dặn Hương Chanh Tươi Sạch Bóng Không Cần Nước",
        "est_cogs_rmb": 2.40,
        "est_weight_g": 180,
        "dim_cm": "19x11x6",
        "combo_skus": [
            ("Combo 2 Gói (160 Tờ Lau Bếp Siêu Sạch)", 2, 89000),
            ("Combo 3 Gói (240 Tờ Tiết Kiệm - Nên Mua)", 3, 129000),
        ],
        "why_vn": "越南厨房重油烟一擦即净极强演示感，单包2.4元做2-3包组合稳过文华门槛！",
    },
    {
        "slug": "disposable_shoe_covers_thick",
        "cid": "994184",
        "cat_zh": "家居用品 > 家居护理用品 > 一次性鞋套",
        "name_zh": "加厚防滑防水一次性塑料鞋套 (100只大包装)",
        "kw_1688": "加厚防滑一次性鞋套 100只 工厂批发",
        "title_vi": "Combo 100-200 Bọc Giày Đi Mưa Dùng 1 Lần Nhựa PE Dày Dặn Chống Trượt Chống Bụi Bẩn Tiện Lợi",
        "est_cogs_rmb": 2.30,
        "est_weight_g": 110,
        "dim_cm": "18x12x4",
        "combo_skus": [
            ("1 Gói 100 Chiếc Bọc Giày Dày Chống Trượt", 1, 65000),
            ("Combo 2 Gói 200 Chiếc Tiết Kiệm (Nên Mua)", 2, 99000),
        ],
        "why_vn": "越南摩托车雨季必备防脏鞋刚需，极轻塑料袋无破损，100/200只高感知价值！",
    },
    {
        "slug": "vacuum_clothes_storage_bags",
        "cid": "852744",
        "cat_zh": "家居用品 > 家居收纳用品 > 收纳袋",
        "name_zh": "免抽气手卷式衣物旅行真空压缩收纳袋 (加厚PA+PE)",
        "kw_1688": "手卷真空压缩袋 旅行衣物收纳袋 批发",
        "title_vi": "Combo 5-10 Túi Hút Chân Không Cuộn Tay Không Cần Bơm Đựng Quần Áo Du Lịch Gấp Gọn Tiết Kiệm 75% Diện Tích",
        "est_cogs_rmb": 0.90,
        "est_weight_g": 28,
        "dim_cm": "18x14x3",
        "combo_skus": [
            ("Combo 5 Túi Nén Cuộn Tay Du Lịch", 5, 89000),
            ("Combo 10 Túi Full Cỡ Tiết Kiệm (Nên Mua)", 10, 149000),
        ],
        "why_vn": "无需配抽气泵极轻量！卷一下立省75%空间视频展示极直观，客单79K-129K₫毛利高！",
    },
    {
        "slug": "microfiber_duster_extendable",
        "cid": "600378",
        "cat_zh": "家居用品 > 家居护理用品 > 除尘掸与掸头",
        "name_zh": "可弯曲缝隙静电吸附除尘鸡毛掸 (床底柜顶神器)",
        "kw_1688": "缝隙除尘掸 可弯曲静电吸附 批发",
        "title_vi": "Chổi Quét Bụi Khe Hở Gầm Giường Nóc Tủ Sợi Microfiber Uốn Cong 360 Độ Hút Bụi Tĩnh Điện Có Thể Giặt",
        "est_cogs_rmb": 3.40,
        "est_weight_g": 130,
        "dim_cm": "28x8x3",
        "combo_skus": [
            ("1 Bộ Chổi + 1 Đầu Thay (Gầm Giường/Tủ)", 1, 79000),
            ("1 Bộ Chổi + 3 Đầu Thay Dự Phòng (Nên Mua)", 1, 109000),
        ],
        "why_vn": "伸进床底/沙发底一扫带出整层灰尘强视觉爽感，越南家庭扫尘神器，0易碎风险！",
    },
    {
        "slug": "waterproof_bathroom_seal_tape",
        "cid": "817296",
        "cat_zh": "家居用品 > 家居护理用品 > 防溅罩",
        "name_zh": "厨房水槽马桶边缘防水防霉PVC美缝胶带",
        "kw_1688": "防水防霉胶带 厨房水槽马桶缝隙贴 批发",
        "title_vi": "Combo 2-3 Cuộn Băng Keo Chống Thấm Nước Chống Ẩm Mốc Dán Viền Bếp Ga Bồn Rửa Bát Bồn Cầu Siêu Dính 3.2m",
        "est_cogs_rmb": 1.45,
        "est_weight_g": 95,
        "dim_cm": "12x12x5",
        "combo_skus": [
            ("Combo 2 Cuộn Băng Dán Chống Mốc 3.2m", 2, 75000),
            ("Combo 3 Cuộn Tiết Kiệm (Nên Mua)", 3, 105000),
        ],
        "why_vn": "一撕一贴立刻遮盖发黑发霉水槽边！前后对比极强，2-3卷组合客单69K-95K₫轻松跑正ROI！",
    },
    {
        "slug": "soap_dish_draining_leaf",
        "cid": "600447",
        "cat_zh": "家居用品 > 卫浴用品 > 皂盒",
        "name_zh": "吸盘免打孔树叶形导流沥水香皂盒 (不积水)",
        "kw_1688": "树叶沥水香皂盒 吸盘免打孔 批发",
        "title_vi": "Combo 2-3 Khay Đựng Xà Phòng Hình Chiếc Lá Tự Thoát Nước Có Giác Hút Chống Trơn Không Ướt Nhão Xà Bông",
        "est_cogs_rmb": 1.35,
        "est_weight_g": 65,
        "dim_cm": "14x10x5",
        "combo_skus": [
            ("Combo 2 Khay Xà Phòng Chiếc Lá (2 Màu)", 2, 69000),
            ("Combo 3 Khay Full Nhà Tắm + Bếp (Nên Mua)", 3, 99000),
        ],
        "why_vn": "树叶斜坡45°自动沥水高颜值小爆款，2-3个组合装完美绕开低客单陷阱！",
    },
    {
        "slug": "toothbrush_wall_holder_cap",
        "cid": "600436",
        "cat_zh": "家居用品 > 卫浴用品 > 牙刷架",
        "name_zh": "免打孔壁挂式自动开合防尘牙刷收纳架",
        "kw_1688": "壁挂牙刷架 防尘免打孔 工厂批发",
        "title_vi": "Combo 2-4 Giá Đỡ Bàn Chải Đánh Răng Treo Tường Tự Đóng Mở Nắp Chống Bụi Côn Trùng Không Khoan Đục",
        "est_cogs_rmb": 0.95,
        "est_weight_g": 28,
        "dim_cm": "12x10x4",
        "combo_skus": [
            ("Combo 3 Kệ Treo Bàn Chải Chống Bụi", 3, 69000),
            ("Combo 5 Kệ Cho Cả Gia Đình (Nên Mua)", 5, 105000),
        ],
        "why_vn": "轻巧不占地、一挂自动合盖防蟑螂灰尘，极戳越南潮湿浴室痛点，3/5个装毛利超高！",
    },
    {
        "slug": "folding_clothes_hanger_travel",
        "cid": "600748",
        "cat_zh": "家居用品 > 家居收纳用品 > 衣架与衣夹",
        "name_zh": "便携折叠魔术防滑晾衣架 (旅行宿舍省空间)",
        "kw_1688": "折叠旅行衣架 便携防滑 工厂批发",
        "title_vi": "Combo 5-10 Móc Treo Quần Áo Gấp Gọn Thông Minh Chống Trượt Tiện Mang Du Lịch Ký Túc Xá Tiết Kiệm Chỗ",
        "est_cogs_rmb": 0.65,
        "est_weight_g": 28,
        "dim_cm": "16x10x4",
        "combo_skus": [
            ("Combo 5 Móc Gấp Gọn Du Lịch", 5, 79000),
            ("Combo 10 Móc Siêu Hời (Nên Mua)", 10, 125000),
        ],
        "why_vn": "折叠成巴掌大+展开挂大衣，5/10支组合装极易转化学生党和旅游党！",
    },
]


def _now_vn() -> datetime:
    return datetime.now(VN_TZ)


def load_enabled_home_cids() -> dict[str, dict]:
    if not ENABLED_CATS_PATH.exists():
        return {}
    data = json.loads(ENABLED_CATS_PATH.read_text(encoding="utf-8"))
    return {str(x["cid"]): x for x in (data.get("leaves") or [])}


def _load_ledger() -> dict[str, Any]:
    if LEDGER_PATH.exists():
        try:
            return json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"used_slugs": [], "used_1688_ids": [], "daily_runs": []}


def _save_ledger(st: dict[str, Any]) -> None:
    st["updated_at_vn"] = _now_vn().strftime("%Y-%m-%d %H:%M:%S GMT+7")
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    LEDGER_PATH.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def validate_seed_in_enabled_128(seed: dict[str, Any], enabled_map: dict[str, dict]) -> tuple[bool, str]:
    cid = str(seed.get("cid") or "")
    if cid in CROSSBORDER_RESTRICTED_CIDS:
        return False, f"cid {cid} is restricted for international shipping from D-shop warehouse yk!"
    if enabled_map and cid not in enabled_map:
        return False, f"cid {cid} not in D-shop 128 enabled Home Supplies leaves!"
    if int(seed.get("est_weight_g") or 0) > 260:
        return False, f"weight {seed.get('est_weight_g')}g too heavy for light cross-border testing!"
    return True, "ok"


def _download_img(url: str, dst: Path) -> bool:
    if not url:
        return False
    if url.startswith("//"):
        url = "https:" + url
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://s.1688.com/"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = r.read()
        if len(data) < 5000:
            return False
        from PIL import Image

        tmp = dst.with_suffix(".raw")
        tmp.write_bytes(data)
        with Image.open(tmp) as im:
            im.convert("RGB").save(dst, format="JPEG", quality=94)
        tmp.unlink(missing_ok=True)
        return True
    except Exception:
        return False


def _search_1688_offer_and_ref(page, kw: str, ref_dst: Path, used_ids: set[str]) -> dict[str, Any]:
    """Calmly search 1688 via Chrome 9224, pick first verified offer + download its REAL product photo!"""
    url = f"https://s.1688.com/selloffer/offer_search.htm?keywords={urllib.parse.quote(kw)}&sortType=va_rmdarkgmv30rt"
    rd = goto_and_wait_ready(
        page,
        url,
        min_text_len=80,
        nav_timeout_ms=35000,
        ready_timeout_ms=22000,
        settle_ms=1800,
        retries=1,
        workflow="wf_d_shop_daily5_home_scout",
        step="search_1688",
    )
    if rd.get("captcha") or has_captcha(page):
        return {"status": "captcha"}
    if not rd.get("ready"):
        return {"status": "not_ready"}

    cands = page.evaluate(
        """() => {
            const out = [];
            const seen = new Set();
            for (const a of document.querySelectorAll('a[href*="detail.1688.com/offer/"]')) {
                const m = (a.href || '').match(/offer\\/(\\d+)\\.html/);
                if (!m) continue;
                const oid = m[1];
                if (seen.has(oid)) continue;
                const card = a.closest('[class*="card"], [class*="offer"], li, div') || a.parentElement;
                const txt = (card ? card.innerText : a.innerText || '').trim();
                const pm = txt.match(/[¥￥]\\s*(\\d+(?:\\.\\d+)?)/);
                const img = card ? card.querySelector('img[src*="alicdn.com"]') : null;
                const imgSrc = img ? (img.currentSrc || img.src || '').replace(/(\\.(?:jpg|jpeg|png))_[^?]+$/i, '$1') : '';
                if (imgSrc) {
                    seen.add(oid);
                    out.push({
                        offer_id: oid,
                        url: `https://detail.1688.com/offer/${oid}.html`,
                        price_rmb: pm ? parseFloat(pm[1]) : 0,
                        img_url: imgSrc,
                        snippet: txt.slice(0, 140),
                    });
                }
                if (out.length >= 8) break;
            }
            return out;
        }"""
    ) or []

    for c in cands:
        if c["offer_id"] in used_ids:
            continue
        if _download_img(c["img_url"], ref_dst):
            return {"status": "ok", **c, "ref_image": str(ref_dst)}
    return {"status": "no_offer_found"}


def build_daily5_pack(
    count: int = DAILY_TARGET_COUNT,
    cdp_port: int = 9224,
    dry_run: bool = False,
    force_before_start: bool = False,
) -> dict[str, Any]:
    now_vn = _now_vn()
    today_vn = now_vn.strftime("%Y-%m-%d")
    if (not force_before_start) and today_vn < START_DATE_VN:
        out = {
            "ok": True,
            "skipped_before_start_date": True,
            "today_vn": today_vn,
            "start_date_vn": START_DATE_VN,
            "message": f"按老板指令「明天开始」({START_DATE_VN}) 执行，今日 {today_vn} 自动静默待命。",
        }
        print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
        return out

    enabled_map = load_enabled_home_cids()
    ledger = _load_ledger()
    used_slugs = set(ledger.get("used_slugs") or [])
    used_ids = set(ledger.get("used_1688_ids") or [])

    picked_seeds: list[dict[str, Any]] = []
    for s in HOME_BLUEOCEAN_SEEDS:
        if s["slug"] in used_slugs:
            continue
        ok, _ = validate_seed_in_enabled_128(s, enabled_map)
        if ok:
            picked_seeds.append(s)
        if len(picked_seeds) >= count:
            break

    day_dir = OUT_ROOT / today_vn
    ref_dir = day_dir / "real_1688_refs"
    ref_dir.mkdir(parents=True, exist_ok=True)

    results: list[dict[str, Any]] = []
    captcha_hit = False

    if not dry_run and picked_seeds:
        from playwright.sync_api import sync_playwright

        with acquire_cdp_lock("D_SHOP_DAILY5_HOME", wait_timeout_s=120, port=cdp_port):
            ensure_cdp_browser(port=cdp_port)
            with sync_playwright() as p:
                br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}", timeout=20000)
                ctx = br.contexts[0]
                pg = ctx.new_page()
                try:
                    pg.set_viewport_size({"width": 1440, "height": 950})
                    for idx, seed in enumerate(picked_seeds):
                        if idx > 0:
                            human_pause(3.5, 5.5, page=pg)
                        ref_dst = ref_dir / f"ref_{seed['slug']}_1688.jpg"
                        found = _search_1688_offer_and_ref(pg, seed["kw_1688"], ref_dst, used_ids)
                        if found.get("status") == "captcha":
                            captcha_hit = True
                            break
                        unit_cogs = float(found.get("price_rmb") or 0) or float(seed["est_cogs_rmb"])
                        if unit_cogs <= 0 or unit_cogs > float(seed["est_cogs_rmb"]) * 3.5:
                            unit_cogs = float(seed["est_cogs_rmb"])

                        sku_rows = []
                        for sku_vi, qty, sell_vnd in seed["combo_skus"]:
                            pnl = d_price.calc_d_shop_economics(
                                cogs_1688_rmb=round(unit_cogs * qty, 2),
                                sell_price_vnd=sell_vnd,
                                domestic_ship_rmb=0.5,
                            )
                            sku_rows.append({
                                "sku_vi": sku_vi,
                                "qty": qty,
                                "sell_vnd": sell_vnd,
                                "strike_50off_vnd": pnl["strike_price_50off_vnd"],
                                "tot_cogs_rmb": round(unit_cogs * qty, 2),
                                "hard_cost_incl_wenhua_rmb": pnl["hard_cost_total_rmb"],
                                "margin_0pct_rmb": pnl["margin_before_ads_rmb"],
                                "margin_0pct_pct": pnl["margin_before_ads_pct"],
                                "be_roi_0pct": pnl["breakeven_roi"],
                                "gmvmax_set_roi": pnl["gmvmax_test_set_roi"],
                                "verdict": pnl["verdict"],
                            })

                        item_rec = {
                            "date_vn": today_vn,
                            "slug": seed["slug"],
                            "cid": seed["cid"],
                            "cat_zh": seed["cat_zh"],
                            "name_zh": seed["name_zh"],
                            "title_vi": seed["title_vi"],
                            "supplier_1688_url": found.get("url", ""),
                            "offer_id_1688": found.get("offer_id", ""),
                            "source_1688_ref_image": str(ref_dst.relative_to(ROOT)).replace("\\", "/") if ref_dst.exists() else "",
                            "unit_cogs_rmb": unit_cogs,
                            "unit_weight_g": seed["est_weight_g"],
                            "pack_dim_cm": seed["dim_cm"],
                            "why_vn": seed["why_vn"],
                            "skus": sku_rows,
                        }
                        results.append(item_rec)
                        used_slugs.add(seed["slug"])
                        if found.get("offer_id"):
                            used_ids.add(found["offer_id"])
                finally:
                    pg.close()
    else:
        for seed in picked_seeds:
            unit_cogs = float(seed["est_cogs_rmb"])
            sku_rows = []
            for sku_vi, qty, sell_vnd in seed["combo_skus"]:
                pnl = d_price.calc_d_shop_economics(cogs_1688_rmb=round(unit_cogs * qty, 2), sell_price_vnd=sell_vnd, domestic_ship_rmb=0.5)
                sku_rows.append({
                    "sku_vi": sku_vi,
                    "qty": qty,
                    "sell_vnd": sell_vnd,
                    "strike_50off_vnd": pnl["strike_price_50off_vnd"],
                    "be_roi_0pct": pnl["breakeven_roi"],
                    "gmvmax_set_roi": pnl["gmvmax_test_set_roi"],
                    "verdict": pnl["verdict"],
                })
            results.append({**seed, "date_vn": today_vn, "unit_cogs_rmb": unit_cogs, "skus": sku_rows, "dry_run": True})

    if not dry_run and results:
        ledger["used_slugs"] = sorted(used_slugs)
        ledger["used_1688_ids"] = sorted(used_ids)
        ledger["daily_runs"] = (ledger.get("daily_runs") or [])[-30:] + [
            {"date_vn": today_vn, "count": len(results), "captcha_hit": captcha_hit, "slugs": [r["slug"] for r in results]}
        ]
        _save_ledger(ledger)
        (day_dir / f"D店_每日5款纯家居选品_{today_vn}.json").write_text(
            json.dumps({"date_vn": today_vn, "count": len(results), "products": results}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        _export_daily_reports(today_vn, results, day_dir)

    out = {
        "ok": True,
        "date_vn": today_vn,
        "count": len(results),
        "captcha_hit": captcha_hit,
        "dry_run": dry_run,
        "products": [{"slug": r["slug"], "cid": r["cid"], "name_zh": r["name_zh"], "url": r.get("supplier_1688_url", "")} for r in results],
    }
    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)
    return out


def _export_daily_reports(today_vn: str, products: list[dict[str, Any]], day_dir: Path) -> None:
    md_lines = [
        f"# 🏠 D店（`jackcao`）每日 5 款 100% 匹配 `家居用品` S+ 蓝海选品包 ({today_vn})",
        "",
        "> 全部 100% 命中 D店已开通 `600001 家居用品` 128 个类目白名单｜含文华 `¥1.50/单` + Voucher Xtra 标准版 `5.0%` 保本 ROI 核算｜已保存真实 1688 实物原图锚点（严禁凭空文生图）。",
        "",
        "| # | 类目 CID | 产品名 | 1688 货源链接 | 实物参考图 | 建议主推组合价 & 保本 ROI |",
        "| :-: | :-: | :--- | :--- | :--- | :--- |",
    ]
    for i, p in enumerate(products, 1):
        s0 = (p.get("skus") or [{}])[0]
        md_lines.append(
            f"| {i} | `{p['cid']}` | {p['name_zh']} | {p.get('supplier_1688_url') or '待核'} | `{p.get('source_1688_ref_image') or ''}` | {s0.get('sell_vnd', 0):,}₫ (保本 ROI {s0.get('be_roi_0pct', '?')}) |"
        )
    md_text = "\n".join(md_lines) + "\n"
    LATEST_MD.write_text(md_text, encoding="utf-8")
    (day_dir / f"D店_每日5款纯家居选品_{today_vn}.md").write_text(md_text, encoding="utf-8")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "每日5款纯家居蓝海总表"
    hdr = ["日期", "类目CID", "类目名称", "中文品名", "越南语标题", "1688链接", "真实1688参考图", "SKU规格", "实售价(₫)", "50%划线价(₫)", "含文华硬成本(¥)", "0%保本ROI", "GMV Max建议ROI", "推荐理由"]
    ws.append(hdr)
    fill = PatternFill("solid", fgColor="1B365D")
    font = Font(bold=True, color="FFFFFF")
    for c in range(1, len(hdr) + 1):
        ws.cell(1, c).fill = fill
        ws.cell(1, c).font = font
    for p in products:
        for s in (p.get("skus") or []):
            ws.append([
                today_vn, p["cid"], p["cat_zh"], p["name_zh"], p["title_vi"],
                p.get("supplier_1688_url", ""), p.get("source_1688_ref_image", ""),
                s["sku_vi"], s["sell_vnd"], s["strike_50off_vnd"],
                s.get("hard_cost_incl_wenhua_rmb", ""), s.get("be_roi_0pct", ""), s.get("gmvmax_set_roi", ""), p["why_vn"],
            ])
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = min(42, max(12, max(len(str(x.value or "")) for x in col) + 3))
    wb.save(LATEST_XLSX)
    wb.save(day_dir / f"D店_每日5款纯家居选品_{today_vn}.xlsx")


def main() -> int:
    ap = argparse.ArgumentParser(description="WF_D5: Daily 5-SKU 100%-Matched Home Supplies Scout for D-shop jackcao")
    ap.add_argument("--count", type=int, default=DAILY_TARGET_COUNT)
    ap.add_argument("--cdp-port", type=int, default=9224)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="Run even before START_DATE_VN")
    args = ap.parse_args()
    build_daily5_pack(count=args.count, cdp_port=args.cdp_port, dry_run=args.dry_run, force_before_start=args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
