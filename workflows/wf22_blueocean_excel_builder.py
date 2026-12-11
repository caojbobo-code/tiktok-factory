#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WF22 / Daily Blue-Ocean Visual Excel Report Builder (Standard Boss Edition).

Mandatory visual & hyperlink standard for every daily blue-ocean Excel report:
  1. Embedded crisp square product photo (`产品实拍图`, 116x116 PNG inside 96pt row)
  2. Clickable live TikTok Shop VN product link (`https://shop.tiktok.com/view/product/<pid>?region=VN`)
  3. Clickable FastMoss Pro detail link (`https://www.fastmoss.com/zh/e-commerce/detail/<pid>`)
  4. Clickable verified 1688 factory offer link (`https://detail.1688.com/offer/<id>.html`, ZERO search links)
  5. Rating & review-count anti-brushing column + real backend settlement fee live formulas
  6. Preserves Sheet 2 (687-order real settlement P&L audit) & upgrades Sheet 3 (5 live SKUs w/ photos & links)
"""
from __future__ import annotations

import io
import json
import shutil
import ssl
import urllib.request
from pathlib import Path
from PIL import Image as PILImage
import openpyxl
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(r"d:\tk视频工作站")
IMG_DIR = ROOT / "config" / "blueocean_imgs"
IMG_DIR.mkdir(parents=True, exist_ok=True)
OUT_DATED = ROOT / "tri_agent_hub" / "shared_files" / "每日蓝海找品日报_20261211.xlsx"
OUT_LATEST = ROOT / "tri_agent_hub" / "shared_files" / "每日蓝海找品日报_latest.xlsx"
FINANCE_JSON = ROOT / "config" / "_finance_all687_20261211.json"

CANDIDATES = [
    {
        "round": "Round 1",
        "code": "#N3",
        "grade": "🟢 真暴利必发",
        "name": "洗衣机防串色吸色片 (50片盒)",
        "spec": "10×14cm 50片白盒英文装(干货无纺布非液粉)",
        "pid": "1731441686567028031",
        "img_url": "https://s.500fd.com/tt_product/97ad63701c2c43d1be74bb41d7fde1c6~tplv-aphluv4xwc-resize-jpeg:800:800.jpeg",
        "rating_reviews": "4.7/5 · 1,733评 ✅真需求",
        "supplier_name": "金华茗恬超厂 (回头48.3%)",
        "supplier_url": "https://detail.1688.com/offer/979014340634.html",
        "plat_pct": 0.190,
        "price_vnd": 79000,
        "cog_rmb": 1.78,
        "weight_g": 60,
        "fm_perf": "总销5.61万 | 7天2,177单 | 50.8%达人/45.3%视频投流 | 1盒30片79K(57%)",
        "qty": 600,
        "verdict_type": "green",
        "note": "🟢 真暴利必发(1,733实评验证)：强前后吸色对比！实扣19%+4.2K后7%保本1.74，ROI 3.0赚+¥4.85(压测+¥3.84)，自产0%赚+¥6.25；注：白牌120片竞品卖35K-72K，主推2盒装139K利润更厚",
    },
    {
        "round": "Round 2(今)",
        "code": "#N8",
        "grade": "🟢 真暴利必发",
        "name": "纳米微晶无痛物理脱毛器",
        "spec": "掌心鹅蛋ABS+纳米玻璃(黑/粉/白 · OPP袋¥1.70/盒¥2.00)",
        "pid": "1737477312996214557",
        "img_url": "https://s.500fd.com/tt_product/57973fa2748d409e817d7b020a24cc76~tplv-aphluv4xwc-crop-webp:2560:2560.webp",
        "rating_reviews": "4.4/5 · 456评 ✅真需求",
        "supplier_name": "义乌质选日用品厂 (回头51%)",
        "supplier_url": "https://detail.1688.com/offer/1045146557501.html",
        "plat_pct": 0.218,
        "price_vnd": 66700,
        "cog_rmb": 1.70,
        "weight_g": 66,
        "fm_perf": "7天1,388单(单日400+) | 商品卡91.4% | 仅22达人 | ROAS 4.77 | 跨境运费24.2K",
        "qty": 600,
        "verdict_type": "green",
        "note": "🟢 真暴利必发(456实评+ROAS 4.77)：本土仓次日达碾压对手24.2K跨境运费！实扣21.8%+4.2K后7%保本1.90，ROI 3.0赚+¥3.28(压测+¥2.43)，自产0%赚+¥4.47",
    },
    {
        "round": "Round 2(今)",
        "code": "#N11",
        "grade": "🟡 可做(自产0%)",
        "name": "可折叠空顶大檐防晒遮阳帽",
        "spec": "草编针织顶+黑胶大檐+马尾口+防风绳(120g)",
        "pid": "1738587177672869378",
        "img_url": "https://s.500fd.com/tt_product/ea082ee2262549aeafccdf37390b46aa~tplv-aphluv4xwc-resize-webp:800:800.webp",
        "rating_reviews": "4.3/5 · 20评 ✅上架18天起量",
        "supplier_name": "义乌八宝贸易 (回头71%)",
        "supplier_url": "https://detail.1688.com/offer/709420426649.html",
        "plat_pct": 0.215,
        "price_vnd": 68000,
        "cog_rmb": 3.10,
        "weight_g": 120,
        "fm_perf": "上架18天 7天827单 | 商品卡96.9% | 仅5达人 | ROAS 3.36 | 2顶装98K",
        "qty": 400,
        "verdict_type": "yellow",
        "note": "🟡 可做(推自产0%/2顶装)：极早期空白蓝海(仅5达人)！无绳500顶可降至¥2.67；含绳7%保本2.28(压测+¥0.97)，走自产0%保本1.96赚+¥3.04",
    },
    {
        "round": "Round 1",
        "code": "#N2",
        "grade": "🟡 可做(推2盒)",
        "name": "自粘免胶水狐系假睫毛 (6排48簇)",
        "spec": "6排48簇透明盒无标(青岛平度源头 · 30g)",
        "pid": "1737500575487002524",
        "img_url": "https://s.500fd.com/tt_product/08e581b35a9b4cc7af60cdd4770848f1~tplv-aphluv4xwc-resize-webp:800:800.webp",
        "rating_reviews": "4.6/5 · 2,924评 ✅真爆品",
        "supplier_name": "青岛书里知舟 (回头79%)",
        "supplier_url": "https://detail.1688.com/offer/971088604434.html",
        "plat_pct": 0.218,
        "price_vnd": 64000,
        "cog_rmb": 3.20,
        "weight_g": 30,
        "fm_perf": "总销13.42万 | 7天1.3万单 | 63.8%达人/52.5%广告 | 1盒无镊57.9K/含镊77K",
        "qty": 400,
        "verdict_type": "yellow",
        "note": "🟡 可做(必须推2盒组合/自产0%)：2,924实评真刚需，但越南竞品单盒卷至24-39K！单盒64K保本2.29(压测+¥0.86)偏紧，须主推2盒115K或自产0%赚+¥2.81+",
    },
    {
        "round": "Round 2(今)",
        "code": "#N7",
        "grade": "🟡 可做(靠高ROAS)",
        "name": "8件套竹柄鹅毛不锈钢采耳套装",
        "spec": "竹柄白绒毛棒+不锈钢勺(OPP/布袋 · 55g)",
        "pid": "1738249444436116906",
        "img_url": "https://s.500fd.com/tt_product/2bbfad97d4a2497da0e501b83e5b0089~tplv-aphluv4xwc-origin-jpeg.jpeg",
        "rating_reviews": "4.8/5 · 25评 ✅高分起量",
        "supplier_name": "阳江智洐五金 (回头54.8%)",
        "supplier_url": "https://detail.1688.com/offer/724039777565.html",
        "plat_pct": 0.218,
        "price_vnd": 59000,
        "cog_rmb": 3.50,
        "weight_g": 55,
        "fm_perf": "7天1,568单 | 商品卡94.4% | 仅8达人 | 广告ROAS 5.14!! | 跨境运费26.2K",
        "qty": 300,
        "verdict_type": "yellow",
        "note": "🟡 轻仓测(靠自产0%/5.14高ROAS)：实扣21.8%+4.2K后7%保本2.59(压测+¥0.03踩线!)；若拿阳江圣金源¥3.00(695745901935)降保本至2.37，走自产0%赚+¥1.84+",
    },
    {
        "round": "Round 1",
        "code": "#N6",
        "grade": "🟡 材质排雷慎发",
        "name": "200只透明一次性食品/家务手套",
        "spec": "⚠️对标图实为Vinyl(PVC)且71%买100只! PE120g袋装¥2.20",
        "pid": "1734482935852467388",
        "img_url": "https://s.500fd.com/tt_product/a87026df59bf4834b7c268b1433db880~tplv-aphluv4xwc-resize-webp:800:800.webp",
        "rating_reviews": "4.4/5 · 1.43万评 ⚠️材质差异",
        "supplier_name": "义乌沂信超厂 (回头64.2%)",
        "supplier_url": "https://detail.1688.com/offer/845981826094.html",
        "plat_pct": 0.190,
        "price_vnd": 60500,
        "cog_rmb": 2.20,
        "weight_g": 120,
        "fm_perf": "总销29.04万 | 7天1.37万单 | 71%为100只装(59K-70K) | 200只卖131K",
        "qty": 0,
        "verdict_type": "yellow",
        "note": "🟡 排雷提示(暂缓)：账面按PE袋60.5K算7%保本2.05赚+¥2.39，但法医深查发现对标是厚Vinyl(PVC)且越南PE200只大盘仅卖13K-32K！若做必须改拿真TPE/PVC核算(注意500g超重)",
    },
    {
        "round": "Round 1",
        "code": "#N1",
        "grade": "⚠️ 刷单警报(按真价重算)",
        "name": "月牙形硅胶眼线/睫毛挡板",
        "spec": "紫色月牙+白锯齿柄 (OPP单支 · 9g)",
        "pid": "1738807128478811486",
        "img_url": "https://s.500fd.com/tt_product/fd786e555a2b4f0ca39a1164ab703255~tplv-aphluv4xwc-crop-webp:1024:1024.webp",
        "rating_reviews": "0/5 · 0评论 🔴疑似刷单!",
        "supplier_name": "金华熙凯美妆 (回头59.6%)",
        "supplier_url": "https://detail.1688.com/offer/731189096106.html",
        "plat_pct": 0.218,
        "price_vnd": 29000,
        "cog_rmb": 0.28,
        "weight_g": 9,
        "fm_perf": "⚠️标价78K 0评论/0达人/0视频100%商品卡! 大盘真实价17.1K-38K(本表按真价29K算)",
        "qty": 0,
        "verdict_type": "red",
        "note": "🔴 法医打假警报：该链接78K为典型0评论刷单虚高价(100%商品卡无达人无视频)！按越南大盘真实价29K重算，7%保本飙升至2.55，ROI 3.0仅赚+¥0.43(压测仅+¥0.06)，切勿被78K假价诱骗！",
    },
    {
        "round": "Round 1",
        "code": "#N5",
        "grade": "⚠️ 疑似刷单/偏薄",
        "name": "衣柜悬挂透明网纱挂袋 (3层)",
        "spec": "燕麦色无纺布双边3层折叠 (150g)",
        "pid": "1738794005912257648",
        "img_url": "https://s.500fd.com/tt_product/1162dc835b24417095d8c8c6b1edf9ff~tplv-aphluv4xwc-crop-webp:1024:1024.webp",
        "rating_reviews": "4.6/5 · 93评 ⚠️0达人脉冲",
        "supplier_name": "义乌超群箱包 (回头65.2%)",
        "supplier_url": "https://detail.1688.com/offer/1073010236086.html",
        "plat_pct": 0.190,
        "price_vnd": 51000,
        "cog_rmb": 3.45,
        "weight_g": 150,
        "fm_perf": "⚠️0达人/0视频脉冲刷量，单件49-53K(大盘竞品仅16.9K-28K!)",
        "qty": 0,
        "verdict_type": "red",
        "note": "🔴 淘汰/观望：0达人0视频异常脉冲，且越南本地竞品卖16.9K-28K！按51K实扣后7%保本高达3.06，ROI 3.0实亏-¥0.09(压测-¥0.74)，不建议发",
    },
    {
        "round": "Round 2(今)",
        "code": "#N10",
        "grade": "🔴 淘汰(实扣必亏)",
        "name": "360°摩托车后视镜防抖手机支架",
        "spec": "N18完整四爪+后视镜夹(280g! 避¥1.2底座坑)",
        "pid": "1738409630050256499",
        "img_url": "https://s.500fd.com/tt_product/5af1d585194e4b668e2b962f5b488a29~tplv-aphluv4xwc-origin-jpeg.jpeg",
        "rating_reviews": "4.7/5 · 501评 🔴ROAS仅1.81",
        "supplier_name": "汕头骏源隆 (回头62.2%)",
        "supplier_url": "https://detail.1688.com/offer/1066497655309.html",
        "plat_pct": 0.190,
        "price_vnd": 49000,
        "cog_rmb": 3.50,
        "weight_g": 280,
        "fm_perf": "7天5,623单 | 均价跌至49K | 150条广告ROAS仅1.81内卷红海",
        "qty": 0,
        "verdict_type": "red",
        "note": "🔴 淘汰(实扣必亏)：280g重货 + 卖价卷到49K + 广告ROAS仅1.81；实扣后7%保本3.69，ROI 3.0必亏-¥0.77(压测-¥1.40)",
    },
    {
        "round": "Round 2(今)",
        "code": "#N9",
        "grade": "🔴 淘汰(实扣必亏)",
        "name": "可折叠网纱脏衣篮 7KG (36×58)",
        "spec": "黑灰网布+钢丝折叠 (150g现货 · 避¥3.8新人价)",
        "pid": "1736906519783769325",
        "img_url": "https://s.500fd.com/tt_product/d06acb2fb64b4558ac2b9368fc6382ca~tplv-aphluv4xwc-crop-webp:1254:1254.webp",
        "rating_reviews": "4.7/5 · 98评 🔴货本过高",
        "supplier_name": "义乌启荣针织 (回头46.2%)",
        "supplier_url": "https://detail.1688.com/offer/757922720240.html",
        "plat_pct": 0.190,
        "price_vnd": 51200,
        "cog_rmb": 5.80,
        "weight_g": 150,
        "fm_perf": "7天1,049单 | 均价51.2K | ROAS 3.15",
        "qty": 0,
        "verdict_type": "red",
        "note": "🔴 淘汰(实扣必亏)：剔除¥3.80新人限购坑后现货真价¥5.80+150g，实扣后7%保本6.38，ROI 3.0必亏-¥2.30(压测-¥2.95)",
    },
]

LIVE_5_SKUS = [
    ("洗碗布 (10片引流装)", "1738679748299097486", ROOT / "products/dishcloth_zero_vn/product_identity.png", 0.190, 19900, 0.40, 80, "10片装广前仅剩¥1.94，必须控量引导20/50片"),
    ("洗碗布 (20片主推装)", "1738679748299097486", ROOT / "products/dishcloth_zero_vn/product_identity.png", 0.190, 35000, 0.80, 160, "✅ 主力利润装：7%保本2.20，ROI 3.0实赚+¥1.08"),
    ("洗碗布 (50片高利装)", "1738679748299097486", ROOT / "products/dishcloth_zero_vn/product_identity.png", 0.190, 69000, 2.00, 400, "✅ 最厚利规格：7%保本2.13，ROI 3.0实赚+¥2.39"),
    ("淡紫修眉刀 (1支单品)", "1738703397814371726", ROOT / "products/eyebrow_razor_fulltest/product_identity.png", 0.218, 17000, 1.00, 12, "🔴 美妆21.8%+4.2K绞杀！保本4.50投流必亏，须改推2-3支装"),
    ("椭圆洗脸扑 (1片单品)", "1738967422904927630", ROOT / "products/oval_face_sponge_vn/product_identity.png", 0.165, 14900, 0.85, 15, "🔴 14.9K保本4.14亏钱，须主推3片装36.9K(保本2.79)"),
    ("7mm笔记本支架 (1对)", "1738967337902704014", ROOT / "products/laptop_stand_mini_vn/product_identity.png", 0.155, 24900, 3.60, 35, "🔴 致命倒挂！落地¥4.05后广前毛利仅¥0.09！保本67，须涨价至39.9K+或停投"),
    ("浴室魔力擦 V4 (Combo 2块)", "1739046218178463118", ROOT / "products/bathroom_magic_eraser_vn/product_identity.png", 0.190, 34900, 1.92, 10, "🟡 当前¥0.96/块成本下2块34.9K保本2.51；换¥0.32/块大货后保本骤降至1.59!"),
]


def download_and_thumb(code: str, url: str, size: int = 114) -> Path | None:
    out_png = IMG_DIR / f"{code}_thumb.png"
    raw_path = IMG_DIR / f"{code}_raw"
    ctx = ssl._create_unverified_context()
    hdr = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Referer": "https://www.fastmoss.com/",
    }
    try:
        req = urllib.request.Request(url, headers=hdr)
        data = urllib.request.urlopen(req, timeout=15, context=ctx).read()
        raw_path.write_bytes(data)
        img = PILImage.open(io.BytesIO(data)).convert("RGB")
        img.thumbnail((size, size), PILImage.Resampling.LANCZOS)
        canvas = PILImage.new("RGB", (size, size), (255, 255, 255))
        canvas.paste(img, ((size - img.width) // 2, (size - img.height) // 2))
        canvas.save(out_png, format="PNG")
        return out_png
    except Exception as e:
        print(f"[WARN] Failed image {code}: {e}")
        return None


def local_thumb(key: str, src: Path, size: int = 84) -> Path | None:
    if not src.exists():
        return None
    out_png = IMG_DIR / f"live_{key}_thumb.png"
    img = PILImage.open(src).convert("RGB")
    img.thumbnail((size, size), PILImage.Resampling.LANCZOS)
    canvas = PILImage.new("RGB", (size, size), (255, 255, 255))
    canvas.paste(img, ((size - img.width) // 2, (size - img.height) // 2))
    canvas.save(out_png, format="PNG")
    return out_png


def style_range_border(ws, min_r, max_r, min_c, max_c):
    thin = Side(style="thin", color="D0D7DE")
    bd = Border(left=thin, right=thin, top=thin, bottom=thin)
    for r in range(min_r, max_r + 1):
        for c in range(min_c, max_c + 1):
            ws.cell(r, c).border = bd


def build_workbook():
    # Load existing Sheet 2 (real 687-order settlement P&L audit) so we preserve every verified number!
    old_wb = openpyxl.load_workbook(OUT_DATED)
    old_ws2 = old_wb["2_后台真实结算盈亏审计"]

    wb = openpyxl.Workbook()

    # Fonts & Fills
    font_title = Font(name="Microsoft YaHei", size=14, bold=True, color="FFFFFF")
    font_sub = Font(name="Microsoft YaHei", size=9.5, italic=True, color="1F2328")
    font_hdr = Font(name="Microsoft YaHei", size=9.5, bold=True, color="FFFFFF")
    font_cell = Font(name="Microsoft YaHei", size=9.5, color="1F2328")
    font_bold = Font(name="Microsoft YaHei", size=9.5, bold=True, color="1F2328")
    font_link = Font(name="Microsoft YaHei", size=9.5, bold=True, color="0969DA", underline="single")
    font_param_lbl = Font(name="Microsoft YaHei", size=9, bold=True, color="0550AE")
    font_param_val = Font(name="Microsoft YaHei", size=9.5, bold=True, color="CF222E")

    fill_navy = PatternFill("solid", fgColor="1B365D")
    fill_hdr = PatternFill("solid", fgColor="244062")
    fill_param = PatternFill("solid", fgColor="EDF4FF")
    fill_green = PatternFill("solid", fgColor="E6F4EA")
    fill_yellow = PatternFill("solid", fgColor="FEF7E0")
    fill_red = PatternFill("solid", fgColor="FCE8E6")
    fill_sum = PatternFill("solid", fgColor="E8F0FE")

    # =========================================================================
    # SHEET 1: 1_蓝海选品真实利润表 (带高清主图 + TikTok + FastMoss + 1688 实链)
    # =========================================================================
    ws1 = wb.active
    ws1.title = "1_蓝海选品真实利润表"
    ws1.views.sheetView[0].showGridLines = True

    ws1.merge_cells("A1:Y1")
    ws1["A1"] = "越南 TikTok Shop 每日蓝海选品日报（2026-12-11 完整图文+全链接+后台实扣+防刷单法医校准版）"
    ws1["A1"].font = font_title
    ws1["A1"].fill = fill_navy
    ws1["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws1.row_dimensions[1].height = 30

    ws1.merge_cells("A2:Y2")
    ws1["A2"] = "口径：100% 内嵌 TikTok 在售实拍主图 + TikTok/FastMoss/1688 三链齐备 + 代入后台687笔实测结算扣费(家居19%/美妆21.8% + 3,000₫处理费 + 1,200₫打包 + 7%广佣) + 法医防刷单校准"
    ws1["A2"].font = font_sub
    ws1["A2"].fill = PatternFill("solid", fgColor="F6F8FA")
    ws1["A2"].alignment = Alignment(horizontal="left", vertical="center")
    ws1.row_dimensions[2].height = 20

    # Editable assumption bar (Row 3)
    params = [
        ("A3", "汇率(₫/¥)"), ("B3", 3930),
        ("C3", "固定处理费(₫)"), ("D3", 3000),
        ("E3", "平阳打包(₫)"), ("F3", 1200),
        ("G3", "头程(¥/kg)"), ("H3", 4.2),
        ("I3", "国内运费(¥)"), ("J3", 0.10),
        ("K3", "广佣(%)"), ("L3", 0.07),
        ("M3", "自然达佣(%)"), ("N3", 0.15),
        ("O3", "测试ROI"), ("P3", 3.0),
        ("Q3", "退货压测(%)"), ("R3", 0.05),
    ]
    for col_i in range(1, 26):
        ws1.cell(3, col_i).fill = fill_param
    for ref, val in params:
        ws1[ref] = val
        is_lbl = isinstance(val, str)
        ws1[ref].font = font_param_lbl if is_lbl else font_param_val
        ws1[ref].alignment = Alignment(horizontal="right" if is_lbl else "center", vertical="center")
    ws1["L3"].number_format = "0.0%"
    ws1["N3"].number_format = "0.0%"
    ws1["R3"].number_format = "0.0%"
    ws1["P3"].number_format = "0.0"
    ws1.row_dimensions[3].height = 22

    headers1 = [
        "轮次", "编号 & 结论", "产品实拍图\n(TikTok在售)", "商品名称 & 锁定规格",
        "TikTok 在售链接", "FastMoss 详情链接", "1688 源头厂直链",
        "评分 / 评论数\n(防刷单体检)", "类目实测\n平台+税%",
        "越南售价\n(₫)", "折合RMB\n(¥)", "1688真大货\n进价(¥)", "实重\n(g)",
        "全包落地成本(¥)\n含运费+打包", "平台+税+3K\n扣费(¥)", "自然15%\n净赚(¥)",
        "7%广佣\n广前毛利(¥)", "7%广佣\n保本ROI", "ROI 3.0\n实赚(¥)",
        "再扣5%退损\n压测实赚(¥)", "0%自产\n保本ROI", "0%自产\nROI3赚(¥)",
        "FastMoss 实盘 / ROAS", "建议\n发货量", "真实结论与法医防雷备注"
    ]
    for c, h in enumerate(headers1, 1):
        cell = ws1.cell(4, c, h)
        cell.font = font_hdr
        cell.fill = fill_hdr
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws1.row_dimensions[4].height = 34

    thumbs_ok = 0
    for idx, item in enumerate(CANDIDATES):
        r = 5 + idx
        ws1.row_dimensions[r].height = 96
        row_fill = fill_green if item["verdict_type"] == "green" else (fill_yellow if item["verdict_type"] == "yellow" else fill_red)

        ws1.cell(r, 1, item["round"])
        ws1.cell(r, 2, f"{item['code']}\n{item['grade']}")
        ws1.cell(r, 3, "")  # Photo cell
        ws1.cell(r, 4, f"{item['name']}\n【规格】{item['spec']}")

        # 3 Clickable Links!
        tk_url = f"https://shop.tiktok.com/view/product/{item['pid']}?region=VN"
        fm_url = f"https://www.fastmoss.com/zh/e-commerce/detail/{item['pid']}"
        c_tk = ws1.cell(r, 5, f"TikTok 在售链接\nID: ...{item['pid'][-8:]}")
        c_tk.hyperlink = tk_url
        c_fm = ws1.cell(r, 6, f"FastMoss 详情\n(...{item['pid'][-6:]})")
        c_fm.hyperlink = fm_url
        c_16 = ws1.cell(r, 7, item["supplier_name"])
        c_16.hyperlink = item["supplier_url"]

        ws1.cell(r, 8, item["rating_reviews"])
        ws1.cell(r, 9, item["plat_pct"])
        ws1.cell(r, 10, item["price_vnd"])
        ws1.cell(r, 11, f"=J{r}/$B$3")
        ws1.cell(r, 12, item["cog_rmb"])
        ws1.cell(r, 13, item["weight_g"])
        ws1.cell(r, 14, f"=L{r}+(M{r}/1000)*$H$3+$J$3+$F$3/$B$3")
        ws1.cell(r, 15, f"=K{r}*I{r}+$D$3/$B$3")
        ws1.cell(r, 16, f"=K{r}-O{r}-K{r}*$N$3-N{r}")
        ws1.cell(r, 17, f"=K{r}-O{r}-K{r}*$L$3-N{r}")
        ws1.cell(r, 18, f"=IF(Q{r}>0,K{r}/Q{r},99.9)")
        ws1.cell(r, 19, f"=Q{r}-K{r}/$P$3")
        ws1.cell(r, 20, f"=S{r}-K{r}*$R$3")
        ws1.cell(r, 21, f"=IF((K{r}-O{r}-N{r})>0,K{r}/(K{r}-O{r}-N{r}),99.9)")
        ws1.cell(r, 22, f"=(K{r}-O{r}-N{r})-K{r}/$P$3")
        ws1.cell(r, 23, item["fm_perf"])
        ws1.cell(r, 24, item["qty"])
        ws1.cell(r, 25, item["note"])

        for c in range(1, 26):
            cell = ws1.cell(r, c)
            cell.fill = row_fill
            cell.font = font_link if c in (5, 6, 7) else (font_bold if c in (2, 18, 19, 20) else font_cell)
            cell.alignment = Alignment(
                horizontal="left" if c in (4, 23, 25) else "center",
                vertical="center",
                wrap_text=True,
            )

        ws1.cell(r, 9).number_format = "0.0%"
        ws1.cell(r, 10).number_format = "#,##0"
        for c in (11, 12, 14, 15):
            ws1.cell(r, c).number_format = "¥0.00"
        for c in (16, 17, 19, 20, 22):
            ws1.cell(r, c).number_format = "+¥0.00;-¥0.00;¥0.00"
        ws1.cell(r, 18).number_format = "0.00"
        ws1.cell(r, 21).number_format = "0.00"
        ws1.cell(r, 24).number_format = "#,##0"

        # Download & embed square thumbnail into C{r}
        tpath = download_and_thumb(item["code"].replace("#", ""), item["img_url"], size=114)
        if tpath and tpath.exists():
            xl_img = XLImage(str(tpath))
            xl_img.width = 114
            xl_img.height = 114
            ws1.add_image(xl_img, f"C{r}")
            thumbs_ok += 1

    # Summary Row 15
    sr = 5 + len(CANDIDATES)
    ws1.row_dimensions[sr].height = 28
    ws1.cell(sr, 1, "推荐首批汇总")
    ws1.cell(sr, 4, "仅统计建议发货量>0的真需求蓝海品（已自动排除刷单#N1/#N5、材质差异#N6与必亏#N9/#N10）")
    ws1.cell(sr, 12, f'=SUMPRODUCT(L5:L{sr-1},X5:X{sr-1})')
    ws1.cell(sr, 14, f'=SUMPRODUCT(N5:N{sr-1},X5:X{sr-1})')
    ws1.cell(sr, 24, f'=SUM(X5:X{sr-1})')
    ws1.cell(sr, 25, "总货款(L15) + 含头程打包落地总成本(N15) + 建议总件数(X15) 均为实时活公式")
    for c in range(1, 26):
        cell = ws1.cell(sr, c)
        cell.fill = fill_sum
        cell.font = font_bold
        cell.alignment = Alignment(horizontal="left" if c in (4, 25) else "center", vertical="center", wrap_text=True)
    ws1.cell(sr, 12).number_format = "¥#,##0"
    ws1.cell(sr, 14).number_format = "¥#,##0"
    ws1.cell(sr, 24).number_format = "#,##0"

    widths1 = {
        1: 11, 2: 16, 3: 17.5, 4: 28, 5: 16, 6: 15, 7: 20, 8: 16, 9: 9.5,
        10: 11, 11: 9.5, 12: 10.5, 13: 7.5, 14: 11.5, 15: 11, 16: 10,
        17: 10.5, 18: 9.5, 19: 10, 20: 11.5, 21: 9.5, 22: 10.5, 23: 28, 24: 9, 25: 38,
    }
    for c, w in widths1.items():
        ws1.column_dimensions[get_column_letter(c)].width = w
    style_range_border(ws1, 3, sr, 1, 25)
    ws1.freeze_panes = "E5"

    # =========================================================================
    # SHEET 2: Copy preserved 2_后台真实结算盈亏审计 verbatim (values + styles)
    # =========================================================================
    ws2 = wb.create_sheet("2_后台真实结算盈亏审计")
    ws2.views.sheetView[0].showGridLines = True
    for r in range(1, old_ws2.max_row + 1):
        if old_ws2.row_dimensions[r].height:
            ws2.row_dimensions[r].height = old_ws2.row_dimensions[r].height
        for c in range(1, old_ws2.max_column + 1):
            src = old_ws2.cell(r, c)
            dst = ws2.cell(r, c, src.value)
            if src.has_style:
                dst.font = src.font.copy()
                dst.fill = src.fill.copy()
                dst.border = src.border.copy()
                dst.alignment = src.alignment.copy()
                dst.number_format = src.number_format
    for merged in old_ws2.merged_cells.ranges:
        ws2.merge_cells(str(merged))
    for col_letter, dim in old_ws2.column_dimensions.items():
        if dim.width:
            ws2.column_dimensions[col_letter].width = dim.width

    # =========================================================================
    # SHEET 3: 3_在售5品真实利润体检 (带在售主图 + TikTok/FastMoss 链接 + 实测费率公式)
    # =========================================================================
    ws3 = wb.create_sheet("3_在售5品真实利润体检")
    ws3.views.sheetView[0].showGridLines = True
    ws3.merge_cells("A1:O1")
    ws3["A1"] = "Kim Cát Tâm Điện 在售 5 大主力品 — 后台真实类目费率利润体检表（带图 + TikTok/FastMoss 直链）"
    ws3["A1"].font = font_title
    ws3["A1"].fill = fill_navy
    ws3["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws3.row_dimensions[1].height = 28

    headers3 = [
        "在售商品 & SKU", "产品主图", "TikTok 在售链接", "FastMoss 详情链接",
        "实测平台+税%", "售价(₫)", "折合RMB(¥)", "采购进价(¥)", "实重(g)",
        "全包落地成本(¥)", "7%广前毛利(¥)", "7%保本ROI", "ROI 3.0实赚(¥)", "0%自产保本ROI", "运营止血建议"
    ]
    for c, h in enumerate(headers3, 1):
        cell = ws3.cell(3, c, h)
        cell.font = font_hdr
        cell.fill = fill_hdr
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws3.row_dimensions[3].height = 30

    live_thumbs = 0
    for i, (name, pid, img_p, pct, price, cog, wt, advice) in enumerate(LIVE_5_SKUS):
        r = 4 + i
        ws3.row_dimensions[r].height = 70
        f_bg = fill_green if "✅" in advice else (fill_red if "🔴" in advice else fill_yellow)

        ws3.cell(r, 1, name)
        ws3.cell(r, 2, "")
        c_tk = ws3.cell(r, 3, f"TikTok 链接\n...{pid[-8:]}")
        c_tk.hyperlink = f"https://shop.tiktok.com/view/product/{pid}?region=VN"
        c_fm = ws3.cell(r, 4, f"FastMoss\n...{pid[-6:]}")
        c_fm.hyperlink = f"https://www.fastmoss.com/zh/e-commerce/detail/{pid}"

        ws3.cell(r, 5, pct)
        ws3.cell(r, 6, price)
        ws3.cell(r, 7, f"=F{r}/'1_蓝海选品真实利润表'!$B$3")
        ws3.cell(r, 8, cog)
        ws3.cell(r, 9, wt)
        ws3.cell(r, 10, f"=H{r}+(I{r}/1000)*'1_蓝海选品真实利润表'!$H$3+'1_蓝海选品真实利润表'!$F$3/'1_蓝海选品真实利润表'!$B$3")
        ws3.cell(r, 11, f"=G{r}*(1-E{r}-'1_蓝海选品真实利润表'!$L$3)-'1_蓝海选品真实利润表'!$D$3/'1_蓝海选品真实利润表'!$B$3-J{r}")
        ws3.cell(r, 12, f"=IF(K{r}>0,G{r}/K{r},99.9)")
        ws3.cell(r, 13, f"=K{r}-G{r}/'1_蓝海选品真实利润表'!$P$3")
        ws3.cell(r, 14, f"=IF((G{r}*(1-E{r})-'1_蓝海选品真实利润表'!$D$3/'1_蓝海选品真实利润表'!$B$3-J{r})>0,G{r}/(G{r}*(1-E{r})-'1_蓝海选品真实利润表'!$D$3/'1_蓝海选品真实利润表'!$B$3-J{r}),99.9)")
        ws3.cell(r, 15, advice)

        for c in range(1, 16):
            cell = ws3.cell(r, c)
            cell.fill = f_bg
            cell.font = font_link if c in (3, 4) else (font_bold if c in (1, 12, 13) else font_cell)
            cell.alignment = Alignment(horizontal="left" if c in (1, 15) else "center", vertical="center", wrap_text=True)
        ws3.cell(r, 5).number_format = "0.0%"
        ws3.cell(r, 6).number_format = "#,##0"
        for c in (7, 8, 10):
            ws3.cell(r, c).number_format = "¥0.00"
        for c in (11, 13):
            ws3.cell(r, c).number_format = "+¥0.00;-¥0.00;¥0.00"
        ws3.cell(r, 12).number_format = "0.00"
        ws3.cell(r, 14).number_format = "0.00"

        tp = local_thumb(f"s{i}", img_p, size=82)
        if tp and tp.exists():
            xl_i = XLImage(str(tp))
            xl_i.width = 82
            xl_i.height = 82
            ws3.add_image(xl_i, f"B{r}")
            live_thumbs += 1

    w3 = {1: 24, 2: 13.5, 3: 15, 4: 13, 5: 11, 6: 11, 7: 10, 8: 10, 9: 8, 10: 12, 11: 11, 12: 10, 13: 11, 14: 11, 15: 42}
    for c, w in w3.items():
        ws3.column_dimensions[get_column_letter(c)].width = w
    style_range_border(ws3, 3, 3 + len(LIVE_5_SKUS), 1, 15)
    ws3.freeze_panes = "C4"

    wb.save(OUT_DATED)
    shutil.copy2(OUT_DATED, OUT_LATEST)
    print(f"OK! Saved {OUT_DATED} & {OUT_LATEST}")
    print(f"Sheet 1 embedded photos: {thumbs_ok}/{len(CANDIDATES)} | Sheet 3 embedded photos: {live_thumbs}/{len(LIVE_5_SKUS)}")


if __name__ == "__main__":
    build_workbook()
