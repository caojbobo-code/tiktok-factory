#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Re-audit ALL 14 kept products from Boss's prior `平阳仓.xlsx` under:
  1. Real 2026-12-11 TikTok Shop VN backend settlement fee model
     (Home 19.0% / Beauty 21.8% / 3C 15.5% + 3,000 VND order fee + 1,200 VND packing + 7% ad comm + 5% stress buffer)
  2. Whole-Vietnam FastMoss Pro competitor audit (total listings, local price floor, Top 10 daily volume, leader moat)
  3. Dual-price live formulas: Target/Benchmark Price vs. Vietnam Local Price Floor!
  4. Boss visual standard: 14/14 embedded product photos + TikTok + FastMoss + 1688 detail links.

Outputs:
  d:\tk视频工作站\tri_agent_hub\shared_files\平阳仓14个保留品_全网防卷与后台实扣铁血重审表_20261211.xlsx
"""
from __future__ import annotations

import io
import ssl
import urllib.request
from pathlib import Path
from PIL import Image as PILImage
import openpyxl
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(r"d:\tk视频工作站")
IMG_DIR = ROOT / "config" / "batch1_reaudit_imgs"
IMG_DIR.mkdir(parents=True, exist_ok=True)
OUT_XLSX = ROOT / "tri_agent_hub" / "shared_files" / "平阳仓14个保留品_全网防卷与后台实扣铁血重审表_20261211.xlsx"

IMG_15_URL = "https://s.500fd.com/tt_product/430f879bc80d48a9af24468b79eb4df7~tplv-aphluv4xwc-resize-jpeg:800:800.jpeg"

# Unshipped 9 items (Boss can immediately decide GO / CAUTION / KILL!)
UNSHIPPED_9 = [
    {
        "code": "#08", "status": "未发 · 🟢可发(白牌空白)", "tier": "green",
        "name": "双头海绵遮瑕刷+4替换头 (去标白牌)",
        "pid": "1731684510501931444", "img": IMG_DIR / "item_08.png",
        "supplier": "广州妆彩 (礼盒+4头 ¥4.90)", "url_1688": "https://detail.1688.com/offer/1026037079482.html",
        "cat_pct": 0.218, "cog": 4.90, "wt_g": 45, "vol_cm3": 220,
        "target_price": 89000, "floor_price": 79000,
        "listings": "仅~19条同模(本土9条)", "daily_vol": "~217单/日(广义~849)",
        "leader": "Amortals官方 99K (总2.32万/1,101达人占99.5%，零低价白牌!)",
        "qty": 250,
        "verdict": "🟢 唯一零低价白牌的真机会！官方控价99K-151K，切89K白牌平替：7%保本2.27赚+¥2.42(压测+¥1.29)，自产0%赚+¥4.00；就算压到79K地板价，7%仍赚+¥1.45、自产0%保本2.10赚+¥2.86！缺点是盘子偏小(~217单/天)，轻仓250套稳赚",
    },
    {
        "code": "#10", "status": "未发 · 🟡轻仓(地板价仍赚!)", "tier": "yellow",
        "name": "广角无边框太阳花睫毛夹 (盒装+胶垫)",
        "pid": "1731792844140086274", "img": IMG_DIR / "item_10.png",
        "supplier": "阳江柏拉图 (黑/粉盒 ¥2.00)", "url_1688": "https://detail.1688.com/offer/686371146196.html",
        "cat_pct": 0.218, "cog": 2.00, "wt_g": 28, "vol_cm3": 328,
        "target_price": 59000, "floor_price": 41813,
        "listings": "无边框~20条(广义2,630条)", "daily_vol": "~1,590单/日(无边框)",
        "leader": "FANEYES跨境25.6K(4.5万) / MILAI本土69K(9.16万·仅12达人!) / 本土无边框地板41.8K",
        "qty": 250,
        "verdict": "🟡 大盘好且抗压！本土MILAI 69K仅12达人日出287单；我们本土次日达卖59K 7%保本2.04赚+¥2.36(压测+¥1.61，0%自产赚+¥3.41)；哪怕被压到本土无边框地板41.8K，7%仍保本2.50赚+¥0.70、0%自产保本2.13赚+¥1.45！轻仓250个可测",
    },
    {
        "code": "#02", "status": "未发 · 🟡轻仓(3C低费率)", "tier": "yellow",
        "name": "100W金属头智能断电快充线 (A-C 1米)",
        "pid": "1737469034732750057", "img": IMG_DIR / "item_02.png",
        "supplier": "惠州超充匠 (A-C 1m ¥3.46)", "url_1688": "https://detail.1688.com/offer/1047333986063.html",
        "cat_pct": 0.155, "cog": 3.46, "wt_g": 70, "vol_cm3": 115,
        "target_price": 58900, "floor_price": 28000,
        "listings": "~475条(本土90%)", "daily_vol": "~1,756单/日",
        "leader": "Carlsberg 52-68K(3.39万) / CASEVORA & BoomGear均守52-68K；低价烂线11.8K-28K",
        "qty": 250,
        "verdict": "🟡 可轻仓试水(沾3C实测15.5%低扣率红利！)：中高端52K-68K带极稳，卖58.9K 7%保本2.21赚+¥1.80(压测+¥1.05，自产0%赚+¥2.85)；⚠️但若被卷到28K地板价必亏(-¥1.68)，必须死守质感视频高价带！",
    },
    {
        "code": "#03", "status": "未发 · 🔴淘汰(盘小且压测亏)", "tier": "red",
        "name": "透明壳红圈防臭地漏芯 (主推2套装)",
        "pid": "1738228699750434122", "img": IMG_DIR / "item_03.png",
        "supplier": "南安雅怡尔 (H款ABS ¥2.50×2)", "url_1688": "https://detail.1688.com/offer/809173372962.html",
        "cat_pct": 0.190, "cog": 5.00, "wt_g": 130, "vol_cm3": 400,
        "target_price": 69000, "floor_price": 30000,
        "listings": "~205条(广义680条)", "daily_vol": "~355-500单/日",
        "leader": "HOMIO跨境39K/69K(1.04万, 86.7%靠付费广告!) / 本土ABS低至11.1K-15.1K/个",
        "qty": 0,
        "verdict": "🔴 建议砍掉：盘子偏小且86.7%靠付费砸出；实算2套落地¥5.85后卖69K 7%保本高达2.75(压测亏-¥0.35)，本土2个ABS低至30K必亏(-¥3.51)，不值得压货！",
    },
    {
        "code": "#11", "status": "未发 · 🔴淘汰(多SKU红海)", "tier": "red",
        "name": "烟熏灰秒贴无尘仓28°防窥膜 (iPhone)",
        "pid": "1733508538753320709", "img": IMG_DIR / "item_11.png",
        "supplier": "深圳华庭 (二代无尘盒 ¥5.75)", "url_1688": "https://detail.1688.com/offer/678784782732.html",
        "cat_pct": 0.155, "cog": 5.75, "wt_g": 90, "vol_cm3": 260,
        "target_price": 84549, "floor_price": 28500,
        "listings": "~815条(本土93%)", "daily_vol": "~2,501单/日",
        "leader": "SKY 28.5K(39.67万) / PEDIA 16.3K(17.99万) / SD Design 84.5K(10.24万) / WEKOME 119K",
        "qty": 0,
        "verdict": "🔴 坚决砍掉！低价16K-28.5K巨头几十万销量包抄，高端无尘仓被SD/WEKOME把死，且iPhone机型SKU多极易压死呆滞库存+贴坏高退货！",
    },
    {
        "code": "#05", "status": "未发 · 🔴淘汰(巨头血海+敏货)", "tier": "red",
        "name": "80g花瓣盖固体香薰膏 (4盒装)",
        "pid": "1734692768729564890", "img": IMG_DIR / "item_05.png",
        "supplier": "福建华赢 (80g×4盒 ¥4.20)", "url_1688": "https://detail.1688.com/offer/1101754757742.html",
        "cat_pct": 0.190, "cog": 4.20, "wt_g": 600, "vol_cm3": 944,
        "target_price": 99000, "floor_price": 43800,
        "listings": "~2,335条(本土92%)", "daily_vol": "~3,340单/日",
        "leader": "Nhật Minh 99K(20.17万/3,870达人) / JELLO(34.49万) / Fily(17.36万) / 2罐190g低至21.9K!",
        "qty": 0,
        "verdict": "🔴 坚决砍掉！2,335条链接+前4名本土巨头各20-34万总销/3,000+达人血海，且600g重货头程贵+膏体化工清关风险极高！",
    },
    {
        "code": "#09", "status": "未发 · 🔴淘汰(95%双寡头压价)", "tier": "red",
        "name": "黑柄粉胶垫自锁假睫毛镊子 (含粉筒)",
        "pid": "1735128060358395305", "img": IMG_DIR / "item_09.png",
        "supplier": "阳江百剪坊 (含粉筒 ¥3.00)", "url_1688": "https://detail.1688.com/offer/777507924171.html",
        "cat_pct": 0.218, "cog": 3.00, "wt_g": 35, "vol_cm3": 110,
        "target_price": 59000, "floor_price": 29625,
        "listings": "~210条(本土90%)", "daily_vol": "~1,113单/日(MILAI占95%)",
        "leader": "MILAI 4条链垄断95%：59K(15.63万) & 29.6K(10.17万)！对标Winkiss 76.6K日均仅13单",
        "qty": 0,
        "verdict": "🔴 坚决砍掉！MILAI本土品牌把单镊打到29.6K且吃掉95%盘子，对标高价链接已死(13单/天)；跟到29.6K实扣保本飙至6.55必亏(-¥1.36)！",
    },
    {
        "code": "#15", "status": "未发 · 🔴淘汰(滞销+35K压死)", "tier": "red",
        "name": "蝴蝶结无热睡眠卷发棒套装 (OPP装)",
        "pid": "1731890289183982825", "img": IMG_DIR / "item_15.png",
        "supplier": "1688蝴蝶结OPP装 (¥5.50)", "url_1688": "https://detail.1688.com/offer/1053881836631.html",
        "cat_pct": 0.218, "cog": 5.50, "wt_g": 100, "vol_cm3": 1100,
        "target_price": 62000, "floor_price": 34999,
        "listings": "~230条精准(广义890条)", "daily_vol": "精准仅~122单/日(广义568)",
        "leader": "Agate88本土基础棒35K(8.42万/444达人)；对标BAYLASKIN(62-139K)已跌至日均4单!",
        "qty": 0,
        "verdict": "🔴 坚决砍掉！蝴蝶结套装属伪需求滞销品(对标日均仅4单)，本土单棒压到35K，我们进价¥5.50+抛货体积卖35K连自然单都血亏！",
    },
    {
        "code": "#18", "status": "未发 · 🔴淘汰(血海地板价)", "tier": "red",
        "name": "30个装磨砂方贴304挂钩 (50丝加厚)",
        "pid": "1736485088569034111", "img": IMG_DIR / "item_18.png",
        "supplier": "义乌栋芃 (¥0.05×30=¥1.50)", "url_1688": "https://detail.1688.com/offer/893947514937.html",
        "cat_pct": 0.190, "cog": 1.50, "wt_g": 120, "vol_cm3": 378,
        "target_price": 39998, "floor_price": 26000,
        "listings": "~2,735条(本土95%)", "daily_vol": "~3,956单/日",
        "leader": "NTT Store 20个19,998₫(50.29万/2,634达人) & 50个39,999₫；绿家居50个39,998₫(24.17万/7,144达人)",
        "qty": 0,
        "verdict": "🔴 坚决砍掉！原表误以为30个能卖59K，实查本土50个才卖37K-40K(单钩<0.8K₫)！30个真市价仅26K，实扣7%保本飙至3.63，ROI 3必亏-¥0.38！",
    },
]

# Already Live or In-Transit 5 items (Give Boss exact survival & pricing playbook!)
LIVE_INTRANSIT_5 = [
    {
        "code": "#04", "status": "已在途(400个) · 🟢最稳现金牛", "tier": "green",
        "name": "卡通笑脸PU防水涂抹扑 (挂孔彩袋)",
        "pid": "1736735229475325194", "img": IMG_DIR / "item_04.png",
        "supplier": "东莞舒可海绵 (¥2.50/个)", "url_1688": "https://detail.1688.com/offer/1051300187394.html",
        "cat_pct": 0.218, "cog": 2.50, "wt_g": 25, "vol_cm3": 220,
        "target_price": 69000, "floor_price": 48000,
        "listings": "仅~20条(本土~10条)", "daily_vol": "~274单/日",
        "leader": "ELLE HA 69K-155K(4.7万/253达人占92%)；19K新链接仅出5单未成气候",
        "qty": 400,
        "verdict": "🟢 在途最安全暴利品！本土几乎无低价放量竞品，到仓直卖59K-69K(主推2-3个Combo)：69K 7%保本2.00赚+¥2.91(压测+¥2.03，自产0%赚+¥4.14)，压到48K地板7%仍赚+¥0.88、自产0%赚+¥1.74！",
    },
    {
        "code": "#01", "status": "已在售 · 🟡死守2-3块Combo", "tier": "yellow",
        "name": "浴室玻璃水垢魔力擦 (Combo 2块主推)",
        "pid": "1737446289758061936", "img": IMG_DIR / "item_01.png",
        "supplier": "义乌梦响 (¥0.96×2=¥1.92)", "url_1688": "https://detail.1688.com/offer/1052296511753.html",
        "cat_pct": 0.190, "cog": 1.92, "wt_g": 40, "vol_cm3": 280,
        "target_price": 34900, "floor_price": 15000,
        "listings": "~160条(本土97%)", "daily_vol": "~7,345单/日(超级巨盘)",
        "leader": "Minh Tổng Kho本土28.8-54K(2.16万/7天) & YU JIAO 39-69K(22.77万/73.5%投流)；Gia Dụng Xanh 2块15K",
        "qty": 800,
        "verdict": "🟡 巨盘但本土2块已卷至15K！生存铁律：绝不打15K价格战，靠自产0%强去水垢视频吃YU JIAO同款35K-47K溢价带(2块34.9K 7%保本2.64偏紧，靠自产0%保本2.22赚+¥1.03；后续换¥0.32/块大货保本直降1.59)！",
    },
    {
        "code": "#06", "status": "已在途(400把) · 🟡必推2把装救命", "tier": "yellow",
        "name": "网红茶色分层高颅顶魔力梳 (2把Combo)",
        "pid": "1737690952415020106", "img": IMG_DIR / "item_06.png",
        "supplier": "义乌粤维美妆 (¥1.35×2=¥2.70)", "url_1688": "https://detail.1688.com/offer/1010955966632.html",
        "cat_pct": 0.218, "cog": 2.70, "wt_g": 90, "vol_cm3": 1040,
        "target_price": 69000, "floor_price": 28268,
        "listings": "~1,720条(本土84%)", "daily_vol": "~1,952单/日(同模Top5)",
        "leader": "Decor Mọi Nhà 1把18.7K/2把28.3K反超登顶！但CCCDRLEE 44K / Trendify 33K / Aura 37K仍日出300-500单",
        "qty": 400,
        "verdict": "🟠 到仓预警：5家本土店同模混战，单把地板已破18.7K(必亏)！到仓必须主推「2把家庭/闺蜜装 59K-69K + 自产0%高颅顶前后对比视频」：69K 7%保本2.22赚+¥2.07(压测+¥1.19，自产0%赚+¥3.30)，切勿单把拼18K！",
    },
    {
        "code": "#07", "status": "已在途(400支) · 🟡必推2把装/视频溢价", "tier": "yellow",
        "name": "加厚一体不锈钢Y字宽口削皮刀 (2把装)",
        "pid": "1733103890028266551", "img": IMG_DIR / "item_07.png",
        "supplier": "潮州家加旺 (¥2.30×2=¥4.60)", "url_1688": "https://detail.1688.com/offer/617780374043.html",
        "cat_pct": 0.190, "cog": 4.60, "wt_g": 170, "vol_cm3": 560,
        "target_price": 69000, "floor_price": 44304,
        "listings": "~95条精准双刃(广义695条)", "daily_vol": "~414单/日(同模)",
        "leader": "Minh Tổng Kho白牌1把28.2K(7.19万)/2把44.3K(6.68万)碾压！KICHIN Mall靠品牌卖90K-175K",
        "qty": 400,
        "verdict": "🟠 到仓预警：本土白牌同模仅卖28.2K(单把必亏!)，2把地板44.3K(亏-¥1.80)！到仓禁止单把卖28K，必须走「2把加厚厨房装 69K / 1把精致装 59K + 0%自产削甘蔗/土豆丝爽感视频」：2把69K靠0%自产保本2.25赚+¥1.99！",
    },
    {
        "code": "#14", "status": "已在途(2,500支) · 🔴禁单投/改捆绑清货", "tier": "red",
        "name": "金属夹条斜角硬毛缝隙刷 (10支→改15/20支或捆绑)",
        "pid": "1732257809340335474", "img": IMG_DIR / "item_14.png",
        "supplier": "义乌定旺 (¥0.16×10=¥1.60)", "url_1688": "https://detail.1688.com/offer/948284639889.html",
        "cat_pct": 0.190, "cog": 1.60, "wt_g": 200, "vol_cm3": 780,
        "target_price": 49000, "floor_price": 34790,
        "listings": "~1,520条(本土68%)", "daily_vol": "~790单/日",
        "leader": "本土10支装地板已砸穿至27.2K-35.8K(标杆49.5K仅占2%销量!)，90%买3-5支(12K-17K)",
        "qty": 2500,
        "verdict": "🔴 重度止损方案：10支卖地板价34.8K 7%保本2.91(仅赚+¥0.09/压测亏钱)！货已在途2,500支，最佳解法：① 主推15-20支大扫除套装卖49K-59K；② 直接当【洗碗布/魔力擦加价购(+19K送5支)】零额外3K处理费纯赚高毛利，绝不单烧广告！",
    },
]


def ensure_img_15():
    p = IMG_DIR / "item_15.png"
    if p.exists() and p.stat().st_size > 1000:
        return p
    ctx = ssl._create_unverified_context()
    req = urllib.request.Request(IMG_15_URL, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.fastmoss.com/"})
    data = urllib.request.urlopen(req, timeout=15, context=ctx).read()
    pil = PILImage.open(io.BytesIO(data)).convert("RGB")
    pil.thumbnail((114, 114), PILImage.Resampling.LANCZOS)
    cv = PILImage.new("RGB", (114, 114), (255, 255, 255))
    cv.paste(pil, ((114 - pil.width) // 2, (114 - pil.height) // 2))
    cv.save(p, "PNG")
    return p


def build_sheet(wb, ws, title_text, subtitle_text, items, is_first_sheet=False):
    ws.views.sheetView[0].showGridLines = True
    font_title = Font(name="Microsoft YaHei", size=13.5, bold=True, color="FFFFFF")
    font_sub = Font(name="Microsoft YaHei", size=9.5, italic=True, color="1F2328")
    font_hdr = Font(name="Microsoft YaHei", size=9, bold=True, color="FFFFFF")
    font_cell = Font(name="Microsoft YaHei", size=9, color="1F2328")
    font_bold = Font(name="Microsoft YaHei", size=9, bold=True, color="1F2328")
    font_link = Font(name="Microsoft YaHei", size=9, bold=True, color="0969DA", underline="single")
    font_plbl = Font(name="Microsoft YaHei", size=9, bold=True, color="0550AE")
    font_pval = Font(name="Microsoft YaHei", size=9.5, bold=True, color="CF222E")

    fill_navy = PatternFill("solid", fgColor="1B365D")
    fill_hdr = PatternFill("solid", fgColor="244062")
    fill_hdr_flr = PatternFill("solid", fgColor="7F1D1D")
    fill_param = PatternFill("solid", fgColor="EDF4FF")
    fill_green = PatternFill("solid", fgColor="E6F4EA")
    fill_yellow = PatternFill("solid", fgColor="FEF7E0")
    fill_red = PatternFill("solid", fgColor="FCE8E6")
    fill_sum = PatternFill("solid", fgColor="E8F0FE")

    ws.merge_cells("A1:Z1")
    ws["A1"] = title_text
    ws["A1"].font = font_title
    ws["A1"].fill = fill_navy
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 30

    ws.merge_cells("A2:Z2")
    ws["A2"] = subtitle_text
    ws["A2"].font = font_sub
    ws["A2"].fill = PatternFill("solid", fgColor="F6F8FA")
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[2].height = 20

    # Row 3 editable parameters
    params = [
        ("A3", "汇率(₫/¥)"), ("B3", 3930),
        ("C3", "固定处理费(₫)"), ("D3", 3000),
        ("E3", "平阳打包(₫)"), ("F3", 1200),
        ("G3", "重货(¥/kg)"), ("H3", 4.2),
        ("I3", "抛货(¥/方)"), ("J3", 780),
        ("K3", "广佣(%)"), ("L3", 0.07),
        ("M3", "测试ROI"), ("N3", 3.0),
        ("O3", "退损压测(%)"), ("P3", 0.05),
    ]
    for ci in range(1, 27):
        ws.cell(3, ci).fill = fill_param
    for ref, val in params:
        ws[ref] = val
        is_lbl = isinstance(val, str)
        ws[ref].font = font_plbl if is_lbl else font_pval
        ws[ref].alignment = Alignment(horizontal="right" if is_lbl else "center", vertical="center")
    ws["L3"].number_format = "0.0%"
    ws["N3"].number_format = "0.0"
    ws["P3"].number_format = "0.0%"
    ws.row_dimensions[3].height = 22

    headers = [
        "编号 & 终审定级", "产品实拍图", "商品名称 & 规格",
        "TikTok 链接", "FastMoss 链接", "1688 源头厂实链",
        "全网活跃链接数\n(卷度)", "全类目日盘子\n(单/天)", "全越南本土龙头与低价实况",
        "实测类目\n平台+税%", "1688真价\n(¥)", "实重(g)\n/体积cm³", "全包落地(¥)\n含重抛+打包",
        "目标/对标价\n(₫)", "对标7%\n保本ROI", "对标ROI3\n实赚(¥)", "对标压测\n(-5%退损)",
        "对标0%自产\n保本ROI", "对标0%自产\nROI3赚(¥)",
        "⚠️全越南本土\n地板价(₫)", "⚠️地板价7%\n保本ROI", "⚠️地板价ROI3\n实赚(¥)", "⚠️地板价0%自产\n保本ROI", "⚠️地板价0%自产\nROI3赚(¥)",
        "建议\n采量", "铁血终审结论 & 实操打法"
    ]
    for c, h in enumerate(headers, 1):
        cell = ws.cell(4, c, h)
        cell.font = font_hdr
        cell.fill = fill_hdr_flr if 20 <= c <= 24 else fill_hdr
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[4].height = 36

    thumbs_embedded = 0
    for idx, it in enumerate(items):
        r = 5 + idx
        ws.row_dimensions[r].height = 96
        bg = fill_green if it["tier"] == "green" else (fill_yellow if it["tier"] == "yellow" else fill_red)

        ws.cell(r, 1, f"{it['code']}\n{it['status']}")
        ws.cell(r, 2, "")
        ws.cell(r, 3, it["name"])

        c_tk = ws.cell(r, 4, f"TikTok 链接\n...{it['pid'][-8:]}")
        c_tk.hyperlink = f"https://shop.tiktok.com/view/product/{it['pid']}?region=VN"
        c_fm = ws.cell(r, 5, f"FastMoss\n...{it['pid'][-6:]}")
        c_fm.hyperlink = f"https://www.fastmoss.com/zh/e-commerce/detail/{it['pid']}"
        c_16 = ws.cell(r, 6, it["supplier"])
        c_16.hyperlink = it["url_1688"]

        ws.cell(r, 7, it["listings"])
        ws.cell(r, 8, it["daily_vol"])
        ws.cell(r, 9, it["leader"])
        ws.cell(r, 10, it["cat_pct"])
        ws.cell(r, 11, it["cog"])
        ws.cell(r, 12, f"{it['wt_g']}g / {it['vol_cm3']}cm³")
        # Exact landed cost using MAX(weight*4.2, vol*780) + 1200 VND packing!
        wt_kg = it["wt_g"] / 1000.0
        vol_m3 = it["vol_cm3"] / 1e6
        ws.cell(r, 13, f"=K{r}+MAX({wt_kg:.4f}*$H$3,{vol_m3:.6f}*$J$3)+$F$3/$B$3")

        # Target/Benchmark price formulas (Cols 14..19)
        ws.cell(r, 14, it["target_price"])
        # Pre-ad 7% = (N/B3)*(1-J-L3) - D3/B3 - M
        pre7_t = f"((N{r}/$B$3)*(1-J{r}-$L$3)-$D$3/$B$3-M{r})"
        pre0_t = f"((N{r}/$B$3)*(1-J{r})-$D$3/$B$3-M{r})"
        ws.cell(r, 15, f"=IF({pre7_t}>0,(N{r}/$B$3)/{pre7_t},99.9)")
        ws.cell(r, 16, f"={pre7_t}-(N{r}/$B$3)/$N$3")
        ws.cell(r, 17, f"=P{r}-(N{r}/$B$3)*$P$3")
        ws.cell(r, 18, f"=IF({pre0_t}>0,(N{r}/$B$3)/{pre0_t},99.9)")
        ws.cell(r, 19, f"={pre0_t}-(N{r}/$B$3)/$N$3")

        # Vietnam Local Floor Price formulas (Cols 20..24)
        ws.cell(r, 20, it["floor_price"])
        pre7_f = f"((T{r}/$B$3)*(1-J{r}-$L$3)-$D$3/$B$3-M{r})"
        pre0_f = f"((T{r}/$B$3)*(1-J{r})-$D$3/$B$3-M{r})"
        ws.cell(r, 21, f"=IF({pre7_f}>0,(T{r}/$B$3)/{pre7_f},99.9)")
        ws.cell(r, 22, f"={pre7_f}-(T{r}/$B$3)/$N$3")
        ws.cell(r, 23, f"=IF({pre0_f}>0,(T{r}/$B$3)/{pre0_f},99.9)")
        ws.cell(r, 24, f"={pre0_f}-(T{r}/$B$3)/$N$3")

        ws.cell(r, 25, it["qty"])
        ws.cell(r, 26, it["verdict"])

        for c in range(1, 27):
            cell = ws.cell(r, c)
            cell.fill = bg
            cell.font = font_link if c in (4, 5, 6) else (font_bold if c in (1, 15, 16, 20, 21, 22) else font_cell)
            cell.alignment = Alignment(
                horizontal="left" if c in (3, 9, 26) else "center",
                vertical="center",
                wrap_text=True,
            )

        ws.cell(r, 10).number_format = "0.0%"
        ws.cell(r, 11).number_format = "¥0.00"
        ws.cell(r, 13).number_format = "¥0.00"
        ws.cell(r, 14).number_format = "#,##0"
        ws.cell(r, 15).number_format = "0.00"
        ws.cell(r, 16).number_format = "+¥0.00;-¥0.00;¥0.00"
        ws.cell(r, 17).number_format = "+¥0.00;-¥0.00;¥0.00"
        ws.cell(r, 18).number_format = "0.00"
        ws.cell(r, 19).number_format = "+¥0.00;-¥0.00;¥0.00"
        ws.cell(r, 20).number_format = "#,##0"
        ws.cell(r, 21).number_format = "0.00"
        ws.cell(r, 22).number_format = "+¥0.00;-¥0.00;¥0.00"
        ws.cell(r, 23).number_format = "0.00"
        ws.cell(r, 24).number_format = "+¥0.00;-¥0.00;¥0.00"
        ws.cell(r, 25).number_format = "#,##0"

        if it["img"].exists():
            xl_img = XLImage(str(it["img"]))
            xl_img.width = 112
            xl_img.height = 112
            ws.add_image(xl_img, f"B{r}")
            thumbs_embedded += 1

    # Summary row
    sr = 5 + len(items)
    ws.row_dimensions[sr].height = 28
    ws.cell(sr, 1, "小计汇总")
    ws.cell(sr, 3, "仅统计建议采量 > 0 的保留品总货款与总落地成本" if is_first_sheet else "已在售/已在途 5 品汇总")
    ws.cell(sr, 11, f"=SUMPRODUCT(K5:K{sr-1},Y5:Y{sr-1})")
    ws.cell(sr, 13, f"=SUMPRODUCT(M5:M{sr-1},Y5:Y{sr-1})")
    ws.cell(sr, 25, f"=SUM(Y5:Y{sr-1})")
    ws.cell(sr, 26, "所有绿色/黄色/红色保本与利润列均为实时活公式，改第3行或售价立即重算")
    for c in range(1, 27):
        cell = ws.cell(sr, c)
        cell.fill = fill_sum
        cell.font = font_bold
        cell.alignment = Alignment(horizontal="left" if c in (3, 26) else "center", vertical="center", wrap_text=True)
    ws.cell(sr, 11).number_format = "¥#,##0"
    ws.cell(sr, 13).number_format = "¥#,##0"
    ws.cell(sr, 25).number_format = "#,##0"

    widths = {
        1: 18, 2: 17, 3: 24, 4: 13.5, 5: 13, 6: 20, 7: 15, 8: 15, 9: 30,
        10: 9, 11: 9, 12: 12.5, 13: 11, 14: 11, 15: 9, 16: 9.5, 17: 9.5, 18: 9, 19: 9.5,
        20: 11.5, 21: 9.5, 22: 9.5, 23: 9.5, 24: 9.5, 25: 8, 26: 42,
    }
    for c, w in widths.items():
        ws.column_dimensions[get_column_letter(c)].width = w

    thin = Side(style="thin", color="D0D7DE")
    bd = Border(left=thin, right=thin, top=thin, bottom=thin)
    for r in range(3, sr + 1):
        for c in range(1, 27):
            ws.cell(r, c).border = bd
    ws.freeze_panes = "D5"
    return thumbs_embedded


def main():
    ensure_img_15()
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "1_未发9品去留终审(带图全链)"
    n1 = build_sheet(
        wb, ws1,
        "平阳仓原保留 9 个未发品 — 全越南本土地板价防卷 × 12/11后台真实扣费 铁血去留终审表",
        "口径：跳过已淘汰5品，仅重审尚未发往越南的9个保留品！左侧按【目标/对标价】算，右侧红头按【全越南本土最低地板价】压测，一眼看清谁真能赚、谁会被本土卷死！",
        UNSHIPPED_9,
        is_first_sheet=True,
    )
    ws2 = wb.create_sheet("2_已发在售5品生存打法(带图全链)")
    n2 = build_sheet(
        wb, ws2,
        "已在售 / 已在途 5 品 — 全越南本土地板价预警 × 组合定价生存打法表",
        "针对已经上架(#01魔力擦)或已发胡志明在途的4品(#04涂抹扑/#06魔力梳/#07削皮刀/#14缝隙刷)，查出本土真实地板价并给出必赚组合定价与止血方案！",
        LIVE_INTRANSIT_5,
        is_first_sheet=False,
    )
    wb.save(OUT_XLSX)
    print(f"OK! Saved {OUT_XLSX} | Sheet1 photos={n1}/9 | Sheet2 photos={n2}/5")

    # Print exact evaluated numbers for verification
    fx = 3930.0
    for grp_name, grp in [("UNSHIPPED_9", UNSHIPPED_9), ("LIVE_5", LIVE_INTRANSIT_5)]:
        print(f"\n=== {grp_name} ===")
        for it in grp:
            landed = it["cog"] + max(it["wt_g"]/1000.0*4.2, it["vol_cm3"]/1e6*780.0) + 1200.0/fx
            def calc(p):
                r = p / fx
                p7 = r*(1 - it["cat_pct"] - 0.07) - 3000.0/fx - landed
                p0 = r*(1 - it["cat_pct"]) - 3000.0/fx - landed
                be7 = r/p7 if p7 > 0 else 99.9
                n7 = p7 - r/3.0
                ns = n7 - r*0.05
                be0 = r/p0 if p0 > 0 else 99.9
                n0 = p0 - r/3.0
                return be7, n7, ns, be0, n0
            t = calc(it["target_price"])
            f = calc(it["floor_price"])
            print(f"{it['code']} {it['name'][:14]:14s} | L=¥{landed:.2f} | Target {it['target_price']:6d}: be7={t[0]:4.2f} n7={t[1]:+5.2f} st={t[2]:+5.2f} n0={t[4]:+5.2f} | Floor {it['floor_price']:6d}: be7={f[0]:5.2f} n7={f[1]:+5.2f} be0={f[3]:4.2f} n0={f[4]:+5.2f}")


if __name__ == "__main__":
    main()
