#!/usr/bin/env python3
"""
WF11: 12-Hour Multi-Category Vietnam TikTok Opportunity Scout -> Executive Excel Builder & Master Consolidator.

Produces standardized 3-sheet executive Excel files (matching TOP6 procurement workbook quality):
  - Sheet 1: 机会爆品总表（含TikTok在售主图+1688+TikTok视频+真实扣点保本ROI公式）
  - Sheet 2: 全部1688源头链接明细（实测或精准直搜链接）
  - Sheet 3: TikTok爆款参考视频库（可直接灌入 urls.txt）

Also supports `--build-master` after Hour 12 to merge all hourly JSON rounds into ONE consolidated
`MASTER_12H_全品类机会爆品汇总总表.xlsx` ranked across all 12 categories!
"""
from __future__ import annotations

import argparse
import io
import json
import os
from pathlib import Path
import time
import urllib.parse
import urllib.request
from PIL import Image, ImageOps
import openpyxl
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "tri_agent_hub/shared_files/scout_12h"
ROUNDS_DIR = ROOT / "config/scout_12h_rounds"
IMG_CACHE_DIR = ROOT / "config/scout_12h_imgs"
LEDGER_PATH = ROOT / "config/scout_12h_ledger.json"

FX_RMB_TO_VND = 3930.0
FREIGHT_RMB_PER_KG = 12.0
PACK_VND = 1200.0
FIXED_PLATFORM_VND = 3000.0

# Already live, delisted, or previously scouted in Batch #1 / Batch #2 — NEVER duplicate!
SEED_EXCLUDED_PIDS = {
    "1738679748299097486",  # live silver dishcloth main
    "1738988477305685390",  # live silver dishcloth #2
    "1738703397814371726",  # live eyebrow razor
    "1738967422904927630",  # live oval face sponge
    "1738967337902704014",  # live 7mm laptop stand
    "1738967389046670734",  # delisted eagle nail clipper
    "1738967460431103374",  # delisted usb nightlight
    "1738967500706514318",  # delisted 5m tape measure
    "1737446289758061936",  # batch1 glass limescale eraser
    "1736735229475325194",  # batch1 pu sunscreen/lotion applicator
    "1734692768729564890",  # batch1 70g solid air freshener
    "1735442085824595344",  # batch1 boxed thumb puff
    "1737469034732750057",  # batch2 100w liquid silicone cable
    "1738228699750434122",  # batch2 silicone drain core
    "1738409630050256499",  # batch2 moto mount (rejected)
    "1737690952415020106",  # batch2 vented rib comb
    "1734442160863807306",  # batch2 silicone bath 3pc set
}

CATEGORIES_12H = [
    {"hour": 1, "slug": "kitchen_gadgets", "name_zh": "厨房清洁与烹饪轻小神器", "fee_pct": 0.190, "fee_label": "家居厨房 19.0%+3K₫"},
    {"hour": 2, "slug": "bathroom_storage", "name_zh": "卫浴免打孔收纳与防霉小物", "fee_pct": 0.190, "fee_label": "家居卫浴 19.0%+3K₫"},
    {"hour": 3, "slug": "beauty_tools", "name_zh": "美妆工具与护肤辅具(非液体)", "fee_pct": 0.215, "fee_label": "美妆工具 21.5%+3K₫"},
    {"hour": 4, "slug": "hair_styling_tools", "name_zh": "美发造型工具与头皮按摩梳饰", "fee_pct": 0.215, "fee_label": "美发个护 21.5%+3K₫"},
    {"hour": 5, "slug": "3c_passive_acc", "name_zh": "3C手机电脑无电池轻小配件", "fee_pct": 0.190, "fee_label": "3C配件 19.0%+3K₫"},
    {"hour": 6, "slug": "wardrobe_storage", "name_zh": "衣柜收纳整理与承重挂钩神器", "fee_pct": 0.190, "fee_label": "家居收纳 19.0%+3K₫"},
    {"hour": 7, "slug": "laundry_fabric_care", "name_zh": "衣物护理与洗衣除毛防缠神器", "fee_pct": 0.190, "fee_label": "家清护理 19.0%+3K₫"},
    {"hour": 8, "slug": "car_moto_light", "name_zh": "汽摩轻小实用配件(严控≤120g)", "fee_pct": 0.190, "fee_label": "汽摩轻配 19.0%+3K₫"},
    {"hour": 9, "slug": "pet_grooming_tools", "name_zh": "宠物清洁除毛与轻巧喂养工具", "fee_pct": 0.190, "fee_label": "宠物工具 19.0%+3K₫"},
    {"hour": 10, "slug": "home_fitness_massage", "name_zh": "居家健身拉伸与手动按摩小器具", "fee_pct": 0.190, "fee_label": "运动按摩 19.0%+3K₫"},
    {"hour": 11, "slug": "desk_office_study", "name_zh": "办公桌搭与学生收纳效率小物", "fee_pct": 0.190, "fee_label": "办公桌搭 19.0%+3K₫"},
    {"hour": 12, "slug": "home_sleep_pest", "name_zh": "居家助眠眼罩/防虫密封/干式香氛", "fee_pct": 0.190, "fee_label": "居家日用 19.0%+3K₫"},
]


def load_ledger() -> dict:
    if LEDGER_PATH.exists():
        try:
            d = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
            d.setdefault("seen_pids", [])
            d["seen_pids"] = sorted(set(d["seen_pids"]) | SEED_EXCLUDED_PIDS)
            return d
        except Exception:
            pass
    return {"seen_pids": sorted(SEED_EXCLUDED_PIDS), "completed_hours": [], "pending_1688_pids": [], "updated_at": ""}


def save_ledger(d: dict):
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    d["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    tmp = LEDGER_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, LEDGER_PATH)


def calc_unit_economics(price_vnd: float, fee_pct: float, unit_rmb: float, weight_g: float, bench_roas: float = 2.5) -> dict:
    freight_vnd = (weight_g / 1000.0) * FREIGHT_RMB_PER_KG * FX_RMB_TO_VND
    land_pack_vnd = freight_vnd + PACK_VND
    plat_vnd = price_vnd * fee_pct + FIXED_PLATFORM_VND
    cogs_vnd = unit_rmb * FX_RMB_TO_VND
    pre_ad_vnd = price_vnd - plat_vnd - cogs_vnd - land_pack_vnd
    margin = (pre_ad_vnd / price_vnd) if price_vnd > 0 else 0.0
    be_roi = (1.0 / margin) if margin > 0.01 else 99.0
    aff15_rmb = (pre_ad_vnd - price_vnd * 0.15) / FX_RMB_TO_VND
    roas_used = bench_roas if bench_roas and bench_roas > 0.2 else 2.5
    ad_profit_rmb = (pre_ad_vnd - price_vnd / roas_used) / FX_RMB_TO_VND
    return {
        "margin_pct": round(margin * 100.0, 1),
        "be_roi": round(be_roi, 2),
        "aff15_rmb": round(aff15_rmb, 2),
        "ad_profit_rmb": round(ad_profit_rmb, 2),
        "land_pack_vnd": round(land_pack_vnd),
    }


def compute_opp_score(item: dict, econ: dict) -> float:
    score = 50.0
    # Breakeven ROI bonus
    be = econ["be_roi"]
    if be <= 1.85:
        score += 22
    elif be <= 2.15:
        score += 15
    elif be <= 2.45:
        score += 8
    elif be > 3.0:
        score -= 25
    # Affiliate profit bonus
    if econ["aff15_rmb"] >= 6.0:
        score += 12
    elif econ["aff15_rmb"] >= 3.5:
        score += 7
    elif econ["aff15_rmb"] < 1.5:
        score -= 15
    # ROAS bonus
    roas = float(item.get("roas") or 0)
    if roas >= 3.5:
        score += 12
    elif roas >= 2.5:
        score += 7
    elif roas >= 1.8:
        score += 3
    # 28d sales & video pool
    s28 = int(item.get("sales_28d") or 0)
    if s28 >= 10000:
        score += 8
    elif s28 >= 3000:
        score += 5
    elif s28 >= 1000:
        score += 2
    vids = int(item.get("video_count") or 0)
    if vids >= 300:
        score += 5
    elif vids >= 80:
        score += 3
    # Cross-border & low-commission arbitrage bonus
    if item.get("is_crossborder", True):
        score += 5
    if float(item.get("bench_comm_pct") or 10) <= 5:
        score += 4
    # Heavy weight penalty
    if float(item.get("weight_g") or 80) > 180:
        score -= 12
    return round(max(10.0, min(99.0, score)), 1)


def download_thumb(pid: str, img_url: str) -> Path | None:
    IMG_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    out_png = IMG_CACHE_DIR / f"pid_{pid}.png"
    if out_png.exists() and out_png.stat().st_size > 2000:
        return out_png
    if not img_url or not img_url.startswith("http"):
        return None
    candidates = [img_url]
    if "~tplv-" in img_url:
        base_u = img_url.split("~tplv-")[0]
        candidates.append(base_u + "~tplv-aphluv4xwc-resize-webp:800:800.webp")
        candidates.append(base_u)
    last_exc = None
    for cand in dict.fromkeys(candidates):
        try:
            req = urllib.request.Request(
                cand,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0.0.0 Safari/537.36",
                    "Referer": "https://www.fastmoss.com/",
                },
            )
            raw = urllib.request.urlopen(req, timeout=20).read()
            with Image.open(io.BytesIO(raw)) as im:
                sq = ImageOps.fit(im.convert("RGB"), (156, 156), method=Image.Resampling.LANCZOS)
                sq.save(out_png, format="PNG")
            return out_png
        except Exception as exc:
            last_exc = exc
    print(f"  [WARN] thumb download failed for {pid}: {last_exc}")
    return None


def _styles():
    thin = Side(border_style="thin", color="CBD5E1")
    return {
        "title": Font(name="Microsoft YaHei", size=14, bold=True, color="FFFFFF"),
        "sub": Font(name="Microsoft YaHei", size=9.5, color="E2E8F0"),
        "hdr": Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF"),
        "cell": Font(name="Microsoft YaHei", size=9.5, color="111827"),
        "bold": Font(name="Microsoft YaHei", size=9.5, bold=True, color="111827"),
        "link": Font(name="Microsoft YaHei", size=9.5, underline="single", color="1D4ED8"),
        "profit": Font(name="Microsoft YaHei", size=9.5, bold=True, color="047857"),
        "warn": Font(name="Microsoft YaHei", size=9.5, bold=True, color="B91C1C"),
        "total": Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF"),
        "f_title": PatternFill("solid", fgColor="1E293B"),
        "f_sub": PatternFill("solid", fgColor="334155"),
        "f_hdr": PatternFill("solid", fgColor="0F172A"),
        "f_a": PatternFill("solid", fgColor="FFFFFF"),
        "f_b": PatternFill("solid", fgColor="F8FAFC"),
        "f_profit": PatternFill("solid", fgColor="ECFDF5"),
        "f_warn": PatternFill("solid", fgColor="FEF2F2"),
        "f_total": PatternFill("solid", fgColor="0F766E"),
        "border": Border(left=thin, right=thin, top=thin, bottom=thin),
        "c": Alignment(horizontal="center", vertical="center", wrap_text=True),
        "l": Alignment(horizontal="left", vertical="center", wrap_text=True),
        "r": Alignment(horizontal="right", vertical="center", wrap_text=True),
    }


def _populate_products_sheet(ws, title: str, subtitle: str, products: list[dict], include_cat_col: bool = False):
    st = _styles()
    ws.views.sheetView[0].showGridLines = True
    headers = [
        ("综合评级\n& 机会分", 12),
        ("TikTok 在售主图", 24),
    ]
    if include_cat_col:
        headers.append(("所属类目 & 小时", 18))
    headers.extend([
        ("商品名称 & 对标店铺", 23),
        ("采购模具与避坑铁律", 30),
        ("1688 首选链接\n(实链或精准直搜)", 28),
        ("1688 备选链接", 24),
        ("TikTok 越南在售链接", 19),
        ("FastMoss 数据详情", 18),
        ("TikTok 爆款视频 #1", 25),
        ("TikTok 爆款视频 #2", 25),
        ("越南主力售价 & SKU", 23),
        ("1688货价\n(¥)", 11),
        ("单重\n(g)", 9),
        ("建议测品/\n首批备货", 11),
        ("货款估算\n(¥)", 12),
        ("总重\n(kg)", 10),
        ("陆运费\n(¥)", 12),
        ("扣点 & 保本ROI\n(广告前毛利率)", 19),
        ("达人15%净赚 &\n对标ROAS自投", 20),
        ("28天销量 / ROAS /\n视频池 / 佣金", 23),
    ])

    ncols = len(headers)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
    ws.cell(1, 1, title).font = st["title"]
    ws.cell(1, 1).fill = st["f_title"]
    ws.cell(1, 1).alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 30

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncols)
    ws.cell(2, 1, subtitle).font = st["sub"]
    ws.cell(2, 1).fill = st["f_sub"]
    ws.cell(2, 1).alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 22

    ws.row_dimensions[3].height = 34
    for ci, (ht, w) in enumerate(headers, 1):
        c = ws.cell(3, ci, ht)
        c.font = st["hdr"]; c.fill = st["f_hdr"]; c.alignment = st["c"]; c.border = st["border"]
        ws.column_dimensions[get_column_letter(ci)].width = w
    ws.freeze_panes = "D4" if not include_cat_col else "E4"

    col_off = 1 if include_cat_col else 0
    c_l1 = 5 + col_off
    c_l2 = 6 + col_off
    c_shop = 7 + col_off
    c_fm = 8 + col_off
    c_v1 = 9 + col_off
    c_v2 = 10 + col_off
    c_price = 12 + col_off
    c_wt = 13 + col_off
    c_qty = 14 + col_off
    c_cogs = 15 + col_off
    c_kg = 16 + col_off
    c_frt = 17 + col_off
    c_roi = 18 + col_off
    c_prof = 19 + col_off

    start_row = 4
    for idx, it in enumerate(products):
        r = start_row + idx
        ws.row_dimensions[r].height = 130
        rfill = st["f_a"] if idx % 2 == 0 else st["f_b"]
        econ = it["_econ"]
        sc = it["_score"]
        verdict = "🏆 必测S级" if sc >= 82 and econ["be_roi"] <= 2.3 else ("🥇 推荐A级" if sc >= 70 and econ["be_roi"] <= 2.6 else ("⚠️ 控本测品" if econ["be_roi"] <= 3.0 else "❌ 排雷慎发"))

        pid = str(it["pid"])
        shop_url = it.get("shop_url") or f"https://shop.tiktok.com/view/product/{pid}"
        fm_url = it.get("fastmoss_url") or f"https://www.fastmoss.com/zh/e-commerce/detail/{pid}"
        kw_enc = urllib.parse.quote(it.get("keywords_1688") or it["name_zh"])
        s1688_fallback = f"https://s.1688.com/selloffer/offer_search.htm?keywords={kw_enc}&charset=utf8"

        links_1688 = it.get("links_1688") or []
        l1_url = links_1688[0]["url"] if len(links_1688) >= 1 else s1688_fallback
        l1_lbl = f"{links_1688[0]['factory']} ({links_1688[0]['price_text']})" if len(links_1688) >= 1 else f"🔍 1688直搜同款({it.get('price_note','估价')})"
        l2_url = links_1688[1]["url"] if len(links_1688) >= 2 else s1688_fallback
        l2_lbl = f"{links_1688[1]['factory']} ({links_1688[1]['price_text']})" if len(links_1688) >= 2 else "🔍 1688同款比价搜索"

        vids = it.get("tiktok_videos") or []
        v1_url = vids[0]["url"] if len(vids) >= 1 else fm_url
        v1_lbl = vids[0].get("label", "爆款视频#1") if len(vids) >= 1 else "点FastMoss看视频"
        v2_url = vids[1]["url"] if len(vids) >= 2 else fm_url
        v2_lbl = vids[1].get("label", "爆款视频#2") if len(vids) >= 2 else "点FastMoss看更多"

        qty = int(it.get("suggested_qty") or (500 if econ["be_roi"] <= 2.3 else 200))
        fee_lbl = it.get("fee_label") or ("美妆 21.5%+3K₫" if float(it.get("fee_pct", 0.19)) > 0.2 else "家居/3C 19.0%+3K₫")
        roas = float(it.get("roas") or 0)
        roas_txt = f"ROAS {roas:.2f}" if roas > 0 else "自然流/商品卡"
        cb_tag = "跨境慢物流" if it.get("is_crossborder", True) else "本土"

        p_col = get_column_letter(c_price)
        w_col = get_column_letter(c_wt)
        q_col = get_column_letter(c_qty)
        kg_col = get_column_letter(c_kg)

        row_vals = [
            f"{verdict}\n({sc:.0f}分)",
            "",
        ]
        if include_cat_col:
            row_vals.append(f"H{it.get('_hour', '?'):02d}\n{it.get('_cat_zh', '')}")
        row_vals.extend([
            f"{it['name_zh']}\n[{it.get('shop_name','对标店')} · {cb_tag}]",
            it.get("mold_rule", ""),
            l1_lbl,
            l2_lbl,
            f"TikTok在售原链\nID:{pid[-8:]}",
            f"FastMoss详情\n({pid[-6:]})",
            v1_lbl,
            v2_lbl,
            it.get("price_sku_text") or f"主力 {int(it['price_vnd']):,}₫",
            float(it["unit_rmb"]),
            float(it["weight_g"]),
            qty,
            f"={p_col}{r}*{q_col}{r}",
            f"={w_col}{r}*{q_col}{r}/1000",
            f"={kg_col}{r}*{FREIGHT_RMB_PER_KG}",
            f"{fee_lbl}\n保本ROI: {econ['be_roi']:.2f}\n毛利率: {econ['margin_pct']:.1f}%",
            f"达人15%: {econ['aff15_rmb']:+.2f}元\n@{roas if roas>0 else 2.5:.2f}: {econ['ad_profit_rmb']:+.2f}元",
            f"{roas_txt} | 佣金 {it.get('bench_comm_pct', '?')}%\n28天 {int(it.get('sales_28d',0)):,}单 · 7天 {int(it.get('sales_7d',0)):,}单\n素材池 {int(it.get('video_count',0)):,} 条",
        ])

        bad_econ = econ["be_roi"] > 2.8 or econ["aff15_rmb"] < 1.5
        for ci, v in enumerate(row_vals, 1):
            c = ws.cell(r, ci, v)
            c.border = st["border"]
            if ci in (c_roi, c_prof):
                c.fill = st["f_warn"] if bad_econ else st["f_profit"]
                c.font = st["warn"] if bad_econ else st["profit"]
            else:
                c.fill = rfill
                c.font = st["bold"] if ci in (1, 3 + col_off) else st["cell"]
            if ci in (1, 2, c_shop, c_fm, c_wt, c_qty) or (include_cat_col and ci == 3):
                c.alignment = st["c"]
            elif ci in (c_price, c_cogs, c_kg, c_frt):
                c.alignment = st["r"]
            else:
                c.alignment = st["l"]

        for col_i, url in [(c_l1, l1_url), (c_l2, l2_url), (c_shop, shop_url), (c_fm, fm_url), (c_v1, v1_url), (c_v2, v2_url)]:
            cell = ws.cell(r, col_i)
            cell.hyperlink = url
            cell.font = st["link"]

        ws.cell(r, c_price).number_format = "¥#,##0.00"
        ws.cell(r, c_wt).number_format = '#,##0"g"'
        ws.cell(r, c_qty).number_format = "#,##0"
        ws.cell(r, c_cogs).number_format = "¥#,##0.00"
        ws.cell(r, c_kg).number_format = '#,##0.0"kg"'
        ws.cell(r, c_frt).number_format = "¥#,##0.00"

        thumb_p = download_thumb(pid, it.get("img_url", ""))
        if thumb_p and thumb_p.exists():
            xl_img = XLImage(str(thumb_p))
            xl_img.width = 148
            xl_img.height = 148
            ws.add_image(xl_img, f"B{r}")
        else:
            ws.cell(r, 2, "(图片暂缺·点右侧原链查看)")

    if products:
        tot_r = start_row + len(products)
        ws.row_dimensions[tot_r].height = 28
        ws.merge_cells(start_row=tot_r, start_column=1, end_row=tot_r, end_column=c_qty - 1)
        ws.cell(tot_r, 1, f"📦 本表共 {len(products)} 个机会品 · 首批测品/备货估算合计").alignment = st["r"]
        q_col = get_column_letter(c_qty)
        co_col = get_column_letter(c_cogs)
        kg_col = get_column_letter(c_kg)
        fr_col = get_column_letter(c_frt)
        ws.cell(tot_r, c_qty, f"=SUM({q_col}{start_row}:{q_col}{tot_r-1})").number_format = "#,##0"
        ws.cell(tot_r, c_cogs, f"=SUM({co_col}{start_row}:{co_col}{tot_r-1})").number_format = "¥#,##0.00"
        ws.cell(tot_r, c_kg, f"=SUM({kg_col}{start_row}:{kg_col}{tot_r-1})").number_format = '#,##0.0"kg"'
        ws.cell(tot_r, c_frt, f"=SUM({fr_col}{start_row}:{fr_col}{tot_r-1})").number_format = "¥#,##0.00"
        ws.merge_cells(start_row=tot_r, start_column=c_roi, end_row=tot_r, end_column=ncols)
        ws.cell(tot_r, c_roi, f'="💰 货款+陆运总预算 ≈ ¥"&TEXT({co_col}{tot_r}+{fr_col}{tot_r},"#,##0")&" 元（跨境店零备货测品前期 ¥0 货款！）"')
        for ci in range(1, ncols + 1):
            c = ws.cell(tot_r, ci)
            c.fill = st["f_total"]; c.font = st["total"]; c.border = st["border"]
            if c_qty <= ci <= c_frt:
                c.alignment = st["r"]
            elif ci == c_roi:
                c.alignment = st["c"]


def _populate_1688_and_video_sheets(wb, products: list[dict]):
    st = _styles()
    # Sheet 2: 1688 links
    ws2 = wb.create_sheet("全部1688源头链接明细")
    hdr2 = [
        ("所属爆品", 24),
        ("链接状态", 14),
        ("供应商/工厂", 28),
        ("价格与阶梯", 26),
        ("克重 / 起批", 16),
        ("回头率 / 销量", 22),
        ("1688 直达链接（可点击）", 52),
        ("采购核对备注", 28),
    ]
    ws2.row_dimensions[1].height = 28
    for i, (h, w) in enumerate(hdr2, 1):
        c = ws2.cell(1, i, h)
        c.font = st["hdr"]; c.fill = st["f_hdr"]; c.alignment = st["c"]; c.border = st["border"]
        ws2.column_dimensions[get_column_letter(i)].width = w
    ws2.freeze_panes = "A2"

    r2 = 2
    for it in products:
        links = it.get("links_1688") or []
        if not links:
            kw = it.get("keywords_1688") or it["name_zh"]
            s_url = f"https://s.1688.com/selloffer/offer_search.htm?keywords={urllib.parse.quote(kw)}&charset=utf8"
            links = [{"status": "待滑块核实·直搜", "factory": "1688关键词直搜", "price_text": f"估¥{it['unit_rmb']:.2f}", "moq_weight": f"估{it['weight_g']}g", "rep_sales": "点击直达比价", "url": s_url, "note": kw}]
        for lk in links:
            ws2.row_dimensions[r2].height = 25
            rf = st["f_a"] if r2 % 2 == 0 else st["f_b"]
            vals = [
                it["name_zh"],
                lk.get("status", "✅ 实盘核链"),
                lk.get("factory", ""),
                lk.get("price_text", ""),
                lk.get("moq_weight", ""),
                lk.get("rep_sales", ""),
                lk.get("url", ""),
                lk.get("note", ""),
            ]
            for ci, v in enumerate(vals, 1):
                c = ws2.cell(r2, ci, v)
                c.border = st["border"]; c.fill = rf
                c.alignment = st["c"] if ci in (2, 5) else st["l"]
                c.font = st["bold"] if ci in (1, 2) else st["cell"]
                if ci == 7 and str(v).startswith("http"):
                    c.hyperlink = v
                    c.font = st["link"]
            r2 += 1

    # Sheet 3: TikTok viral videos
    ws3 = wb.create_sheet("TikTok爆款参考视频库")
    hdr3 = [
        ("所属爆品", 24),
        ("FastMoss 对标商品链接", 42),
        ("TikTok 爆款参考视频链接（可直接灌入 urls.txt）", 62),
        ("实盘表现 (播放 / 销量 / ROAS)", 28),
        ("3 秒核心爆款视觉钩子", 44),
    ]
    ws3.row_dimensions[1].height = 28
    for i, (h, w) in enumerate(hdr3, 1):
        c = ws3.cell(1, i, h)
        c.font = st["hdr"]; c.fill = st["f_hdr"]; c.alignment = st["c"]; c.border = st["border"]
        ws3.column_dimensions[get_column_letter(i)].width = w
    ws3.freeze_panes = "A2"

    r3 = 2
    for it in products:
        pid = str(it["pid"])
        fm_url = it.get("fastmoss_url") or f"https://www.fastmoss.com/zh/e-commerce/detail/{pid}"
        vids = it.get("tiktok_videos") or []
        for vd in vids:
            ws3.row_dimensions[r3].height = 25
            rf = st["f_a"] if r3 % 2 == 0 else st["f_b"]
            vals = [it["name_zh"], fm_url, vd.get("url", ""), vd.get("label", ""), vd.get("hook", it.get("hook_3s", ""))]
            for ci, v in enumerate(vals, 1):
                c = ws3.cell(r3, ci, v)
                c.border = st["border"]; c.fill = rf; c.alignment = st["l"]
                c.font = st["bold"] if ci == 1 else st["cell"]
                if ci in (2, 3) and str(v).startswith("http"):
                    c.hyperlink = v
                    c.font = st["link"]
            r3 += 1


def build_hour_excel(round_json_path: Path) -> Path:
    data = json.loads(round_json_path.read_text(encoding="utf-8"))
    hour = int(data["hour"])
    cat_zh = data["category_zh"]
    cat_slug = data.get("category_slug", f"cat_{hour:02d}")
    fee_pct = float(data.get("fee_pct", 0.190))
    fee_label = data.get("fee_label", "家居/3C 19.0%+3K₫")
    products = data.get("products") or []

    ledger = load_ledger()
    seen = set(ledger.get("seen_pids") or [])

    enriched = []
    for it in products:
        it["fee_pct"] = float(it.get("fee_pct", fee_pct))
        it["fee_label"] = it.get("fee_label") or fee_label
        it["_econ"] = calc_unit_economics(float(it["price_vnd"]), it["fee_pct"], float(it["unit_rmb"]), float(it["weight_g"]), float(it.get("roas") or 2.5))
        it["_score"] = compute_opp_score(it, it["_econ"])
        it["_hour"] = hour
        it["_cat_zh"] = cat_zh
        enriched.append(it)
        seen.add(str(it["pid"]))
        if not it.get("links_1688"):
            if str(it["pid"]) not in ledger.setdefault("pending_1688_pids", []):
                ledger["pending_1688_pids"].append(str(it["pid"]))

    enriched.sort(key=lambda x: x["_score"], reverse=True)
    # Persist enriched round JSON into ROUNDS_DIR for master consolidation
    ROUNDS_DIR.mkdir(parents=True, exist_ok=True)
    saved_round = ROUNDS_DIR / f"hour_{hour:02d}_{cat_slug}.json"
    data["products"] = enriched
    data["generated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    saved_round.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = f"H{hour:02d}机会爆品总表"
    _populate_products_sheet(
        ws1,
        title=f"🔍 12小时深度选品 · 第 {hour:02d}/12 小时【{cat_zh}】机会爆品表 ({time.strftime('%Y-%m-%d %H:%M')})",
        subtitle=f"本店真实扣点口径：{fee_label} · 陆运 ¥12/kg + 包材 1,200₫ · 汇率 3,930 · 全部已做全局去重（排除在售/下架/前两批） · 适合先上跨境店 jackcao 零库存测品！",
        products=enriched,
        include_cat_col=False,
    )
    _populate_1688_and_video_sheets(wb, enriched)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    safe_cat = "".join(ch for ch in cat_zh if ch not in r'\/:*?"<>|')
    out_xlsx = OUT_DIR / f"Hour_{hour:02d}_{safe_cat}_{time.strftime('%Y%m%d')}.xlsx"
    wb.save(out_xlsx)

    ledger["seen_pids"] = sorted(seen)
    if hour not in ledger.setdefault("completed_hours", []):
        ledger["completed_hours"].append(hour)
        ledger["completed_hours"].sort()
    save_ledger(ledger)
    print(f"[WF11] Saved Hour {hour:02d} Excel ({len(enriched)} SKUs) -> {out_xlsx}")
    return out_xlsx


def build_master_excel() -> Path:
    round_files = sorted(ROUNDS_DIR.glob("hour_*.json"))
    all_prods: list[dict] = []
    cat_stats: list[dict] = []
    seen_pids: set[str] = set()

    for rf in round_files:
        data = json.loads(rf.read_text(encoding="utf-8"))
        hour = int(data["hour"])
        cat_zh = data["category_zh"]
        prods = data.get("products") or []
        valid_prods = []
        for it in prods:
            pid = str(it["pid"])
            if pid in seen_pids:
                continue
            seen_pids.add(pid)
            it["_econ"] = calc_unit_economics(float(it["price_vnd"]), float(it.get("fee_pct", 0.19)), float(it["unit_rmb"]), float(it["weight_g"]), float(it.get("roas") or 2.5))
            it["_score"] = compute_opp_score(it, it["_econ"])
            it["_hour"] = hour
            it["_cat_zh"] = cat_zh
            all_prods.append(it)
            valid_prods.append(it)
        if valid_prods:
            s_cnt = sum(1 for x in valid_prods if x["_score"] >= 82 and x["_econ"]["be_roi"] <= 2.3)
            avg_be = sum(x["_econ"]["be_roi"] for x in valid_prods) / len(valid_prods)
            top_item = max(valid_prods, key=lambda x: x["_score"])
            cat_stats.append({
                "hour": hour,
                "cat_zh": cat_zh,
                "count": len(valid_prods),
                "s_count": s_cnt,
                "avg_be_roi": round(avg_be, 2),
                "best_name": top_item["name_zh"],
                "best_score": top_item["_score"],
                "best_aff": top_item["_econ"]["aff15_rmb"],
            })

    all_prods.sort(key=lambda x: x["_score"], reverse=True)
    top20 = [x for x in all_prods if x["_econ"]["be_roi"] <= 2.6][:20]

    wb = openpyxl.Workbook()
    ws_top = wb.active
    ws_top.title = "🏆全场TOP20必测黄金榜"
    _populate_products_sheet(
        ws_top,
        title=f"🏆 12小时全品类深度选品 · 全场 TOP {len(top20)} 黄金必测机会榜（按机会分×毛利×ROAS排序）",
        subtitle=f"汇总覆盖 {len(round_files)} 个小时/类目共 {len(all_prods)} 款去重潜力品 · 强烈建议先全部通过「妙手ERP + 跨境店 jackcao」零备货测 5 天，跑过晋级线再发平阳仓大货！",
        products=top20,
        include_cat_col=True,
    )

    ws_all = wb.create_sheet("全12小时全品类完整总表")
    _populate_products_sheet(
        ws_all,
        title=f"📊 12小时全品类完整候选库（共 {len(all_prods)} 款 · 含 TikTok 在售主图 + 1688 + 爆款视频）",
        subtitle="所有数据严格按 Kim Cát Tâm Điện 真实已结算扣点核算（家居/3C 19%+3K₫ · 美妆 21.5%+3K₫ · 陆运 ¥12/kg）",
        products=all_prods,
        include_cat_col=True,
    )

    # Category Dashboard Sheet
    ws_cat = wb.create_sheet("12类目机会对比仪表盘")
    st = _styles()
    chdrs = [("小时", 10), ("类目名称", 28), ("挖掘品数", 12), ("S级必测数", 12), ("类目均保本ROI", 16), ("本类目头号爆品", 32), ("头号机会分", 13), ("头号达人单赚(¥)", 16)]
    ws_cat.row_dimensions[1].height = 28
    for i, (h, w) in enumerate(chdrs, 1):
        c = ws_cat.cell(1, i, h)
        c.font = st["hdr"]; c.fill = st["f_hdr"]; c.alignment = st["c"]; c.border = st["border"]
        ws_cat.column_dimensions[get_column_letter(i)].width = w
    for idx, cs in enumerate(cat_stats, 2):
        ws_cat.row_dimensions[idx].height = 24
        vals = [f"H{cs['hour']:02d}", cs["cat_zh"], cs["count"], cs["s_count"], cs["avg_be_roi"], cs["best_name"], cs["best_score"], cs["best_aff"]]
        for ci, v in enumerate(vals, 1):
            c = ws_cat.cell(idx, ci, v)
            c.border = st["border"]; c.fill = st["f_a"] if idx % 2 == 0 else st["f_b"]
            c.alignment = st["c"] if ci in (1, 3, 4, 5, 7, 8) else st["l"]
            c.font = st["bold"] if ci in (1, 2) else st["cell"]

    _populate_1688_and_video_sheets(wb, all_prods)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    master_xlsx = OUT_DIR / f"MASTER_12H_全品类机会爆品汇总总表_{time.strftime('%Y%m%d_%H%M')}.xlsx"
    wb.save(master_xlsx)
    print(f"[WF11] Saved MASTER consolidated Excel ({len(all_prods)} total SKUs, {len(round_files)} hours) -> {master_xlsx}")
    return master_xlsx


def main():
    ap = argparse.ArgumentParser(description="WF11: 12-Hour Multi-Category Scout Excel & Master Builder")
    ap.add_argument("--input-json", help="Path to hourly round JSON to build hourly Excel")
    ap.add_argument("--build-master", action="store_true", help="Merge all completed hourly JSONs into Master Summary Excel")
    ap.add_argument("--show-ledger", action="store_true", help="Print current dedup ledger & remaining hours")
    args = ap.parse_args()

    if args.show_ledger:
        ld = load_ledger()
        done = set(ld.get("completed_hours") or [])
        rem = [c for c in CATEGORIES_12H if c["hour"] not in done]
        print(json.dumps({"completed_hours": sorted(done), "remaining_count": len(rem), "next_category": rem[0] if rem else None, "seen_pids_count": len(ld.get("seen_pids") or [])}, ensure_ascii=False, indent=2))
        return
    if args.input_json:
        build_hour_excel(Path(args.input_json))
    if args.build_master:
        build_master_excel()


if __name__ == "__main__":
    main()
