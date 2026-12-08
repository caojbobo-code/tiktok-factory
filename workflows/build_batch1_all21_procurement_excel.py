# -*- coding: utf-8 -*-
"""
生成《平阳仓首批全21品采购执行总表_义乌至胡志明实价版_20261208.xlsx》
- 完全沿用 TOP6_黄金暴利组合_平阳仓首批采购执行表 的视觉规范与表结构
- 新增 Sheet 2《CFO全模式利润表(ROI3~4压力测试)》：逐分拆解 货本+头程+越仓包材+平台扣点+3K订单处理费+佣金+投流费，
  用 100% Excel 活公式对比 4 大实盘模式：
    ① 达人自然出单 (15%商品佣金 · 0广告费)
    ② 达人视频投流·设7%广告佣金 (TikTok官方单独扣7%，绝不与15%叠加！) @ ROI 3.0 / 4.0
    ③ 达人视频投流·未设7%被扣全额15%佣金 @ ROI 3.0 / 4.0
    ④ 自产4080视频投流 (0%达人佣金!) @ ROI 3.0 / 4.0
    + 极端假设(若叠加22%佣金)防坑对照列
- 保留《全部1688源头链接明细》《TikTok爆款参考视频库》《发给货代老王核价清单（图+体积+重量）》
"""
import io
import os
from urllib.parse import quote

import openpyxl
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from PIL import Image as PILImage

BASE_DIR = r"d:\tk视频工作站"
TOP6_XLSX = os.path.join(BASE_DIR, r"tri_agent_hub\shared_files\TOP6_黄金暴利组合_平阳仓首批采购执行表_20261208.xlsx")
MASTER_XLSX = os.path.join(BASE_DIR, r"tri_agent_hub\shared_files\scout_12h\MASTER_12H_全品类机会爆品汇总总表_20261208_0620.xlsx")
DISHCLOTH_IMG = os.path.join(BASE_DIR, r"products\dishcloth_zero_vn\product_identity.png")
OUT_XLSX = os.path.join(BASE_DIR, r"tri_agent_hub\shared_files\平阳仓首批全21品采购执行总表_义乌至胡志明实价版_20261208.xlsx")

FX = 3930.0
RATE_KG = 4.2
RATE_CBM = 780.0
DELIVERY_FEE = 100.0
PACK_VND = 1200.0
FIXED_VND = 3000.0
COMM_STD = 0.15
COMM_ADS = 0.07
ROI_LOW = 3.0
ROI_HIGH = 4.0


def extract_sheet_images(ws):
    res = {}
    for im in getattr(ws, "_images", []):
        try:
            r = im.anchor._from.row + 1
            data = im._data()
            if data:
                res[r] = data
        except Exception:
            pass
    return res


def normalize_square_png(raw_bytes_or_path, size=154):
    if isinstance(raw_bytes_or_path, (bytes, bytearray)):
        img = PILImage.open(io.BytesIO(raw_bytes_or_path))
    else:
        img = PILImage.open(raw_bytes_or_path)
    img = img.convert("RGB")
    img.thumbnail((size, size), PILImage.Resampling.LANCZOS)
    canvas = PILImage.new("RGB", (size, size), (255, 255, 255))
    x = (size - img.width) // 2
    y = (size - img.height) // 2
    canvas.paste(img, (x, y))
    buf = io.BytesIO()
    canvas.save(buf, format="PNG")
    buf.seek(0)
    return buf


def calc_all_modes(price_vnd, cost_rmb, weight_g, vol_cm3, cat_fee, units_per_order=1):
    """返回完整 4 模式财务指标字典"""
    kg_u = (weight_g / 1000.0) * units_per_order
    cbm_u = (vol_cm3 / 1e6) * units_per_order
    fr_rmb = max(kg_u * RATE_KG, cbm_u * RATE_CBM)
    landed_vnd = (cost_rmb * units_per_order + fr_rmb) * FX + PACK_VND
    fee_vnd = price_vnd * cat_fee + FIXED_VND
    pre_ad = price_vnd - fee_vnd - landed_vnd

    be0 = price_vnd / pre_ad if pre_ad > 0 else 99.9
    be7 = price_vnd / (pre_ad - price_vnd * COMM_ADS) if (pre_ad - price_vnd * COMM_ADS) > 0 else 99.9
    be15 = price_vnd / (pre_ad - price_vnd * COMM_STD) if (pre_ad - price_vnd * COMM_STD) > 0 else 99.9

    nat15 = (pre_ad - price_vnd * COMM_STD) / FX
    ads7_r3 = (pre_ad - price_vnd * COMM_ADS - price_vnd / ROI_LOW) / FX
    ads7_r4 = (pre_ad - price_vnd * COMM_ADS - price_vnd / ROI_HIGH) / FX
    ads15_r3 = (pre_ad - price_vnd * COMM_STD - price_vnd / ROI_LOW) / FX
    ads15_r4 = (pre_ad - price_vnd * COMM_STD - price_vnd / ROI_HIGH) / FX
    self0_r3 = (pre_ad - price_vnd / ROI_LOW) / FX
    self0_r4 = (pre_ad - price_vnd / ROI_HIGH) / FX
    return {
        "be0": be0, "be7": be7, "be15": be15,
        "nat15": nat15,
        "ads7_r3": ads7_r3, "ads7_r4": ads7_r4,
        "ads15_r3": ads15_r3, "ads15_r4": ads15_r4,
        "self0_r3": self0_r3, "self0_r4": self0_r4,
        "fr_rmb": fr_rmb,
    }


def get_cell_link(ws, row, col):
    c = ws.cell(row, col)
    val = str(c.value or "").strip()
    url = c.hyperlink.target if c.hyperlink else ""
    return val, url


def build_excel():
    wb_t6 = openpyxl.load_workbook(TOP6_XLSX)
    ws_t6 = wb_t6["TOP6采购总表（含图+链接）"]
    ws_t6_1688 = wb_t6["全部1688源头链接明细"]
    ws_t6_vid = wb_t6["TikTok爆款参考视频库"]
    t6_imgs = extract_sheet_images(ws_t6)

    wb_m = openpyxl.load_workbook(MASTER_XLSX)
    ws_m = wb_m["全12小时全品类完整总表"]
    ws_m_1688 = wb_m["全部1688源头链接明细"]
    ws_m_vid = wb_m["TikTok爆款参考视频库"]
    m_imgs = extract_sheet_images(ws_m)

    items_spec = [
        # --- T1 核心 TOP6 ---
        ("t6", 4, "🏆 #1\n[T1核心]", "T1",
         None, "✅ 纯义乌百货普货(无液无电)",
         "家居", 0.19, 39000, 69000, 1, 2, 0.96, 30, 140, 800,
         "清洁海绵块(金刚砂)", "EVA海绵+金刚砂磨面，纯干货", "✅ 普货直发"),
        ("t6", 5, "🥇 #2\n[T1核心]", "T1",
         None, "✅ 纯数据线无电池普货",
         "3C", 0.19, 58900, 62300, 1, 1, 2.07, 40, 110, 500,
         "USB手机充电数据线", "硅胶外皮+铜芯线材，不含电池", "✅ 普货直发"),
        ("t6", 6, "🥇 #3\n[T1核心]", "T1",
         None, "✅ 纯硅胶/PP百货普货",
         "家居", 0.19, 43500, 77000, 1, 2, 0.85, 60, 190, 600,
         "硅胶地漏防臭芯套件", "硅胶+PP塑料，纯物理件", "✅ 普货直发"),
        ("t6", 7, "🥈 #4\n[T1核心]", "T1",
         None, "✅ 纯PU皮/海绵百货普货",
         "美妆", 0.215, 69000, 155000, 1, 3, 3.20, 40, 220, 400,
         "PU皮涂抹海绵扑", "PU皮+海绵+弹力带，无液无标", "✅ 普货直发"),
        ("t6", 8, "🥉 #5\n[T1核心]", "T1",
         "70g 固体香薰膏\n(50%香茅驱蚊+50%花香 · 买2送2)",
         "【选品官#58实测】50%香茅/柠檬草(天然驱蚊)+50%玫瑰/百合！上架必选「家居香薰」严禁「防虫害」；⚠️【重要】下单前先发图问货代老王固体香膏是否算化工品！",
         "家居", 0.19, 99000, 108500, 4, 4, 0.32, 100, 280, 720,
         "固体香薰盒(70g/盒)", "植物凝胶固体香膏+塑料盒，非液体", "⚠️ 重点问老王：固体香膏能否按百货发/是否需MSDS"),
        ("t6", 9, "🥉 #6\n[T1核心]", "T1",
         None, "✅ 纯ABS塑料发梳普货（略抛，混装压重划算）；建议主推2把装89K拉高投流净利！",
         "美妆", 0.215, 49000, 89000, 1, 2, 2.47, 82, 650, 400,
         "塑料镂空按摩梳", "ABS+尼龙梳齿，无电无标", "✅ 普货(偏抛·混装抵消)"),

        # --- T2 S级暴利 5款 ---
        ("m", 4, "🔥 #7\n[T2 S级]", "T2",
         "加厚304不锈钢双刃削皮刨丝刀\n(NK02同款 · 厨房暴利)",
         "✅ 纯不锈钢五金普货(重货，帮整票压抛重!)",
         "厨房", 0.19, 90000, 154000, 1, 2, 3.80, 95, 320, 300,
         "不锈钢瓜果削皮刨丝器", "304/420不锈钢，厨房日用五金", "✅ 普货直发(优质重货)"),
        ("m", 5, "🔥 #8\n[T2 S级]", "T2",
         "双头海绵遮瑕刷+4替换头\n(纯白牌无LOGO · 87分!)",
         "⚠️ 严禁带Amortals等商标！必须拿纯白牌无LOGO，防货代侵权扣货！",
         "美妆", 0.215, 89000, 159000, 1, 2, 4.80, 45, 220, 300,
         "海绵头化妆遮瑕刷套装", "塑料柄+纤维毛+聚氨酯海绵，无标白牌", "✅ 白牌普货(核对无LOGO)"),
        ("m", 8, "🔥 #9\n[T2 S级]", "T2",
         "反夹不锈钢假睫毛辅助镊子\n(松手自锁 · 30g极轻)",
         "✅ 纯不锈钢金属件，0胶水，极轻压重极省运费！",
         "美妆", 0.215, 69000, 125000, 1, 2, 3.00, 30, 110, 300,
         "不锈钢假睫毛镊子", "纯不锈钢金属工具，无胶水无标", "✅ 普货直发"),
        ("m", 6, "🔥 #10\n[T2 S级]", "T2",
         "广角无边框太阳花睫毛夹\n(配硅胶替换垫 · 纯白牌)",
         "⚠️ 严禁带Ukiss等品牌标！必须拿中性纯白牌包装防侵权！",
         "美妆", 0.215, 69000, 125000, 1, 2, 3.50, 45, 260, 300,
         "不锈钢广角睫毛夹", "碳钢/不锈钢+硅胶垫，中性白牌", "✅ 白牌普货(核对无LOGO)"),
        ("m", 7, "🔥 #11\n[T2 S级]", "T2",
         "无尘定位框28°防窥钢化膜\n(1框+2片 · 必须0酒精湿巾!)",
         "⚠️【铁律】必须嘱咐厂家拿掉酒精湿巾包！只留纯干除尘贴+无尘框，做到100% 0液体！型号：60% iPhone 13-16 Pro Max + 40% 11-14标准版",
         "3C", 0.19, 89000, 159000, 1, 2, 5.20, 85, 340, 250,
         "手机钢化玻璃保护膜(无液)", "钢化玻璃+ABS塑料框，已去除酒精湿巾", "⚠️ 确认0酒精包即普货"),

        # --- T3 jackcao V3现货 3款 ---
        ("m", 23, "🚀 #12\n[T3 V3现货]", "T3",
         "300只装加厚弹力保鲜膜套\n(黑马增速3.67x · V3已建)",
         "✅ 纯PE塑料日用普货（抽真空/压紧装箱减少体积方数！）",
         "厨房", 0.19, 49000, 79000, 1, 2, 1.72, 125, 950, 250,
         "食品级PE松紧保鲜套", "PE塑料薄膜+松紧口，普通塑料袋", "✅ 普货(压实装箱省方数)"),
        ("m", 14, "🚀 #13\n[T3 V3现货]", "T3",
         "5包250只厨房水槽过滤网袋\n(防堵细密网 · V3已建)",
         "✅ 纯涤纶网布普货，压紧打包极省空间！建议主推10包装75K提利！",
         "厨房", 0.19, 43000, 75000, 1, 2, 2.00, 90, 420, 250,
         "厨房水槽涤纶过滤网袋", "涤纶/氨纶编织网袋，纯日用百货", "✅ 普货直发"),
        ("m", 22, "🚀 #14\n[T3 V3现货]", "T3",
         "金属硬毛厨房缝隙清洁刷\n(10支装 · 累计36.6万单)",
         "✅ 纯PP+尼龙清洁刷普货，年前大扫除绝对刚需！",
         "厨房", 0.19, 51000, 89000, 1, 2, 2.50, 150, 780, 200,
         "塑料缝隙清洁硬毛刷", "PP塑料柄+铁片+尼龙刷毛", "✅ 普货直发"),

        # --- T4 蓝海补充 5款 ---
        ("m", 12, "💎 #15\n[T4蓝海]", "T4",
         "丝绒无热睡眠卷发棒4件套\n(纯蓝海仅23达人出3812单)",
         "✅ 纯布艺/海绵普货（抽扁OPP装防大抛！投流需ROI≥3.5或走自然/自产0%佣）",
         "美发", 0.215, 89000, 159000, 1, 2, 6.00, 100, 1100, 150,
         "布艺海绵无热卷发棒套装", "丝绒布+海绵芯+塑料抓夹，无电", "✅ 普货(偏抛·压缩打包)"),
        ("m", 9, "💎 #16\n[T4蓝海]", "T4",
         "8件套不锈钢粉刺针黑头夹\n(铁盒/PU盒装 · 严禁带酒精棉!)",
         "⚠️【铁律】必须让厂家去掉酒精棉片！只发纯不锈钢8件套+收纳盒，0液体秒过关！",
         "美妆", 0.215, 89000, 159000, 1, 2, 5.50, 110, 280, 150,
         "不锈钢美容去黑头工具盒", "304不锈钢+收纳盒，已去除酒精棉", "⚠️ 确认0酒精棉即普货"),
        ("m", 13, "💎 #17\n[T4蓝海]", "T4",
         "24针银纤维电竞游戏指套\n(2铁盒4对装 · 仅40g极轻)",
         "✅ 纯织物+马口铁盒普货，0电0液！注意：单组投流ROI需≥3.5，建议主打自然流或4盒高客单！",
         "3C", 0.19, 59000, 105000, 1, 2, 4.40, 40, 160, 150,
         "针织防汗游戏手指套", "银纤维尼龙针织布+小铁盒", "✅ 普货直发"),
        ("m", 19, "💎 #18\n[T4蓝海]", "T4",
         "30个装免打孔透明承重粘墙挂钩\n(总销40万+ · 重货压抛)",
         "✅ 纯PVC背胶+不锈钢挂钩普货（高密度重货压抛！建议主推50个装79K或60个装99K！）",
         "家居", 0.19, 59000, 99000, 1, 2, 3.60, 135, 380, 150,
         "PVC不锈钢粘胶墙壁挂钩", "PVC透明贴+304不锈钢钩，无液", "✅ 普货直发(优质重货)"),
        ("m", 10, "💎 #19\n[T4蓝海]", "T4",
         "3个装防水EVA防霉带提手马桶垫\n(累计1.86万单)",
         "✅ 纯EVA发泡普货（平铺叠压装大箱控方数！偏抛，投流需ROI≥3.5或走自然单）",
         "卫浴", 0.19, 65903, 119000, 1, 2, 4.20, 120, 1250, 150,
         "EVA防水马桶坐便垫", "EVA发泡材质+静电底膜，纯日用", "✅ 普货(偏抛·叠压打包)"),

        # --- T5 顺车赠品/补仓 ---
        ("custom_puff", 0, "🎁 #20\n[T5赠品钩子]", "T5",
         "迷你拇指遮瑕粉扑\n(全店美妆满赠/组合加价神器)",
         "选亲水性非乳胶/Rubycell超软气垫款（约3.8×3cm），散装OPP发最省钱！不单独烧广告，专做「买2送2赠品」或绑进#4 PU涂抹器加价+16K₫！✅ 极轻纯百货普货",
         "美妆", 0.215, 85000, 85000, 3, 3, 0.30, 4, 22, 1000,
         "迷你海绵粉扑(美妆配件)", "聚氨酯软海绵+丝带，无液无标", "✅ 普货直发(极轻)"),
        ("custom_cloth", 0, "♻️ #21\n[T5老品补仓]", "T5",
         "【老品顺车补仓】银丝洗碗巾\n(20×20cm双层包边 · 主卖20/50片)",
         "老店已跑通单日87单！按实盘价 ¥0.04/片顺车补 10,000片（仅¥400货款），主推20片(35K)/50片(69K)高客单装+满减凑单！✅ 高密度重货压抛神器",
         "家居", 0.19, 35000, 69000, 20, 50, 0.04, 8, 28, 10000,
         "金属丝网格厨房洗碗布", "涤纶+镀铝丝编织抹布，压缩打捆", "✅ 普货直发(优质重货)"),
    ]

    wb = openpyxl.Workbook()

    # 样式
    font_title = Font(name="Microsoft YaHei", size=14, bold=True, color="FFFFFF")
    font_sub = Font(name="Microsoft YaHei", size=9.5, color="E2E8F0")
    font_hdr = Font(name="Microsoft YaHei", size=9.5, bold=True, color="FFFFFF")
    font_body = Font(name="Microsoft YaHei", size=9.5, color="0F172A")
    font_bold = Font(name="Microsoft YaHei", size=9.5, bold=True, color="0F172A")
    font_link = Font(name="Microsoft YaHei", size=9.5, color="1D4ED8", underline="single")
    font_num = Font(name="Microsoft YaHei", size=9.5, bold=True, color="0F172A")
    font_warn = Font(name="Microsoft YaHei", size=9.5, bold=True, color="B91C1C")
    font_good = Font(name="Microsoft YaHei", size=9.5, bold=True, color="047857")
    font_mid = Font(name="Microsoft YaHei", size=9.5, bold=True, color="B45309")
    font_sum = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
    font_sum_dark = Font(name="Microsoft YaHei", size=9.5, bold=True, color="0F172A")

    fill_title = PatternFill("solid", fgColor="1E293B")
    fill_sub = PatternFill("solid", fgColor="334155")
    fill_hdr = PatternFill("solid", fgColor="0F172A")
    fill_hdr_blue = PatternFill("solid", fgColor="1E3A8A")
    fill_hdr_green = PatternFill("solid", fgColor="065F46")
    fill_hdr_amber = PatternFill("solid", fgColor="92400E")
    fill_hdr_purple = PatternFill("solid", fgColor="5B21B6")
    fill_hdr_red = PatternFill("solid", fgColor="991B1B")

    fill_sum_teal = PatternFill("solid", fgColor="0F766E")
    fill_sum_blue = PatternFill("solid", fgColor="1D4ED8")
    fill_sum_amber = PatternFill("solid", fgColor="FEF3C7")
    fill_sum_green = PatternFill("solid", fgColor="DCFCE7")
    fill_red_soft = PatternFill("solid", fgColor="FEE2E2")
    fill_amber_soft = PatternFill("solid", fgColor="FEF3C7")
    fill_green_soft = PatternFill("solid", fgColor="DCFCE7")
    fill_param = PatternFill("solid", fgColor="DBEAFE")

    tier_fills = {
        "T1": PatternFill("solid", fgColor="FFFBEB"),
        "T2": PatternFill("solid", fgColor="FEF2F2"),
        "T3": PatternFill("solid", fgColor="ECFDF5"),
        "T4": PatternFill("solid", fgColor="EFF6FF"),
        "T5": PatternFill("solid", fgColor="F5F3FF"),
    }
    row_even_fill = PatternFill("solid", fgColor="FFFFFF")
    row_odd_fill = PatternFill("solid", fgColor="F8FAFC")

    thin = Side(style="thin", color="CBD5E1")
    med = Side(style="medium", color="0F172A")
    border_cell = Border(left=thin, right=thin, top=thin, bottom=thin)
    border_sum = Border(left=thin, right=thin, top=med, bottom=med)

    align_c = Alignment(horizontal="center", vertical="center", wrap_text=True)
    align_l = Alignment(horizontal="left", vertical="center", wrap_text=True)
    align_r = Alignment(horizontal="right", vertical="center", wrap_text=True)

    # =====================================================================
    # Sheet 1: 首批21品采购总表（含图+链接+达人投流实盘净利）
    # =====================================================================
    ws1 = wb.active
    ws1.title = "首批21品采购总表（含图+链接）"
    ws1.views.sheetView[0].showGridLines = True

    ws1.merge_cells("A1:X1")
    ws1["A1"] = "🏆 越南平阳仓首批全 21 品采购执行总表（义乌→胡志明实盘物流 × 达人7%广告佣投流ROI 3~4 真实净利 × 1688厂链）"
    ws1["A1"].font = font_title
    ws1["A1"].fill = fill_title
    ws1["A1"].alignment = align_l
    ws1.row_dimensions[1].height = 34

    ws1.merge_cells("A2:X2")
    ws1["A2"] = (
        "核算口径：Kim Cát 真实扣点（家居/3C 19%+3K₫处理费 | 美妆 21.5%+3K₫）· 越仓包材 1,200₫ · "
        "义乌→胡志明实盘（重货 ¥4.2/kg | 抛货 ¥780/方 | 4方内派送 +¥100）· 汇率 3,930₫ · "
        "【佣金铁律】自然单扣15%，投流达人视频若设7%广告佣则单独扣7%(绝不叠加成22%!)；完整逐分成本拆解见 Sheet 2《CFO全模式利润表》！"
    )
    ws1["A2"].font = font_sub
    ws1["A2"].fill = fill_sub
    ws1["A2"].alignment = align_l
    ws1.row_dimensions[2].height = 24

    headers_s1 = [
        ("A", 11, "优先级\n& 梯队"),
        ("B", 23, "TikTok 在售主图"),
        ("C", 23, "商品名称 & 批次"),
        ("D", 34, "采购模具、配比与避坑铁律\n(含货代老王物流合规提醒)"),
        ("E", 27, "1688 首选源头链接\n(直接点击下单)"),
        ("F", 24, "1688 备选源头链接\n(比价/备货)"),
        ("G", 19, "TikTok 越南在售对标\n(点击看原链接)"),
        ("H", 18, "FastMoss 数据详情\n(销量/ROAS复盘)"),
        ("I", 25, "TikTok 爆款视频 #1\n(高播放/高ROAS)"),
        ("J", 25, "TikTok 爆款视频 #2\n(拆镜灌入urls.txt)"),
        ("K", 23, "越南主力售价 & SKU"),
        ("L", 10, "1688实测\n单价(¥)"),
        ("M", 9.5, "实测单重\n(g)"),
        ("N", 11, "建议首批\n备货量"),
        ("O", 12, "首批货款\n估算(¥)"),
        ("P", 10, "首批总重\n(kg)"),
        ("Q", 10.5, "预估体积\n(m³)"),
        ("R", 13, "义乌→胡志明\n实付运费(¥)"),
        ("S", 12.5, "到仓小计\n(货+运 ¥)"),
        ("T", 21, "平台硬扣 &\n保本ROI(0%/7%/15%)"),
        ("U", 17, "① 达人自然出单\n(15%佣·0广告)\n净赚(¥/单)"),
        ("V", 22, "② 达人视频投流\n(单独扣7%广告佣)\nROI 3.0 / 4.0 净赚"),
        ("W", 20, "③ 自产4080投流\n(0%达人佣金!)\nROI 3.0 / 4.0 净赚"),
        ("X", 23, "对标实盘ROAS &\n销量/素材库"),
    ]
    ws1.row_dimensions[3].height = 44
    for col_ltr, width, text in headers_s1:
        ws1.column_dimensions[col_ltr].width = width
        c = ws1[f"{col_ltr}3"]
        c.value = text
        c.font = font_hdr
        if col_ltr == "V":
            c.fill = fill_hdr_blue
        elif col_ltr == "W":
            c.fill = fill_hdr_green
        else:
            c.fill = fill_hdr
        c.alignment = align_c
        c.border = border_cell

    s4_records = []
    selected_master_names = set()

    for idx, spec in enumerate(items_spec):
        row = 4 + idx
        (src, srow, prio, tier, custom_name, rule_add, cat_lbl, cat_fee,
         p1, p2, u1, u2, cost_rmb, wg, vcm3, qty,
         customs_name, mat_note, fwd_flag) = spec

        ws1.row_dimensions[row].height = 132
        img_data = None

        if src == "t6":
            name = custom_name or str(ws_t6.cell(srow, 3).value or "")
            base_rule = str(ws_t6.cell(srow, 4).value or "")
            rule = f"{base_rule}\n{rule_add}"
            l1688_1 = get_cell_link(ws_t6, srow, 5)
            l1688_2 = get_cell_link(ws_t6, srow, 6)
            ltk = get_cell_link(ws_t6, srow, 7)
            lfm = get_cell_link(ws_t6, srow, 8)
            lv1 = get_cell_link(ws_t6, srow, 9)
            lv2 = get_cell_link(ws_t6, srow, 10)
            sku_txt = str(ws_t6.cell(srow, 11).value or "")
            perf_txt = str(ws_t6.cell(srow, 20).value or "")
            img_data = t6_imgs.get(srow)
        elif src == "m":
            raw_name = str(ws_m.cell(srow, 4).value or "")
            selected_master_names.add(raw_name.split("\n")[0].strip())
            name = custom_name or raw_name
            base_rule = str(ws_m.cell(srow, 5).value or "")
            rule = f"{base_rule}\n{rule_add}"
            l1688_1 = get_cell_link(ws_m, srow, 6)
            l1688_2 = get_cell_link(ws_m, srow, 7)
            ltk = get_cell_link(ws_m, srow, 8)
            lfm = get_cell_link(ws_m, srow, 9)
            lv1 = get_cell_link(ws_m, srow, 10)
            lv2 = get_cell_link(ws_m, srow, 11)
            sku_txt = str(ws_m.cell(srow, 12).value or "")
            perf_txt = str(ws_m.cell(srow, 21).value or "")
            img_data = m_imgs.get(srow)
        elif src == "custom_puff":
            name = custom_name
            rule = rule_add
            kw1 = quote("迷你拇指粉扑 亲水性非乳胶气垫遮瑕指腹粉扑 源头工厂批发")
            kw2 = quote("拇指粉扑 100只散装 美妆工具 义乌批发")
            l1688_1 = ("🔍 1688搜：亲水性迷你拇指粉扑 (约¥0.25-0.35/只)", f"https://s.1688.com/selloffer/offer_search.htm?keywords={kw1}")
            l1688_2 = ("🔍 1688搜：散装拇指粉扑义乌大货", f"https://s.1688.com/selloffer/offer_search.htm?keywords={kw2}")
            ltk = ("（配合#4 PU扑/修眉刀做满赠或加价购）", "")
            lfm = ("FastMoss 越南美妆搜 bông mút mini", "https://www.fastmoss.com/zh/media-source/video?region=VN")
            lv1 = ("【用法A】绑#4 PU扑+3只拇指扑卖85K₫", "")
            lv2 = ("【用法B】全店满59K送2只拉转化20%+", "")
            sku_txt = "不单卖引流！\n绑#4加价 +16,000₫\n或美妆区买2送2赠品"
            perf_txt = "单只仅4g极轻！\n1,000只货+运仅 ¥317\n拉高全店转化与客单"
        else:
            name = custom_name
            rule = rule_add
            kw1 = quote("银丝洗碗抹布 20x20双层包边钢丝抹布 0.04元源头厂")
            l1688_1 = ("老板已有原厂通道 ¥0.04/片 (实盘价)", f"https://s.1688.com/selloffer/offer_search.htm?keywords={kw1}")
            l1688_2 = ("（直接向老供应商加单 10,000 片）", "")
            ltk = ("Kim Cát 在售老爆品\nID: 8299097486", "https://shop.tiktok.com/view/product/1738679748299097486?region=VN")
            lfm = ("FastMoss 详情\n(097486)", "https://www.fastmoss.com/zh/e-commerce/detail/1738679748299097486")
            lv1 = ("本地4080已产180+条过审成片!", "")
            lv2 = ("已配Chị Lan锁脸真品AI首镜!", "")
            sku_txt = "主推 20片 35,000₫\n50片家庭装 69,000₫\n(10片19.9K仅作引流)"
            perf_txt = "Kim Cát 实盘单日冲87+单！\n压抛重+全店满减引流钩子"
            img_data = DISHCLOTH_IMG if os.path.exists(DISHCLOTH_IMG) else None

        if src == "custom_puff":
            roi_txt = f"{cat_lbl} {cat_fee*100:.1f}%+3K₫\n【赠品/加价配件】\n单只到仓仅 ¥0.32"
            nat_txt = "满赠2只成本 ¥0.64\n绑#4加价+16K赚¥3+"
            ads7_txt = "【不做单品投流】\n作为满赠钩子拉高\n主品 ROI +0.4~0.8!"
            self0_txt = "同左\n（极低成本提升\n整单转化率）"
            ads7_font = font_good
            ads7_fill = fill_green_soft
        else:
            m1 = calc_all_modes(p1, cost_rmb, wg, vcm3, cat_fee, u1)
            m2 = calc_all_modes(p2, cost_rmb, wg, vcm3, cat_fee, u2)
            fee_pct_s = f"{cat_fee*100:.1f}%"
            roi_txt = (
                f"{cat_lbl} {fee_pct_s}+3K₫\n"
                f"0%自产保本: {m1['be0']:.2f}\n"
                f"7%投达人保本: {m1['be7']:.2f}\n"
                f"15%无广告佣: {m1['be15']:.2f}"
            )
            lbl1 = "4盒99K" if idx == 4 else ("20片35K" if idx == 20 else ("1m" if idx == 1 else f"{u1}件"))
            lbl2 = "4盒108K" if idx == 4 else ("50片69K" if idx == 20 else ("1.5m" if idx == 1 else f"{u2}件Combo"))
            nat_txt = f"{lbl1}: +¥{m1['nat15']:.2f}\n{lbl2}: +¥{m2['nat15']:.2f}"
            ads7_txt = (
                f"[{lbl1}]\n"
                f"ROI 3: ¥{m1['ads7_r3']:.2f} | ROI 4: ¥{m1['ads7_r4']:.2f}\n"
                f"[{lbl2}]\n"
                f"ROI 3: ¥{m2['ads7_r3']:.2f} | ROI 4: ¥{m2['ads7_r4']:.2f}"
            )
            self0_txt = (
                f"[{lbl1}]\n"
                f"ROI 3: ¥{m1['self0_r3']:.2f} | ROI 4: ¥{m1['self0_r4']:.2f}\n"
                f"[{lbl2}]\n"
                f"ROI 3: ¥{m2['self0_r3']:.2f} | ROI 4: ¥{m2['self0_r4']:.2f}"
            )
            if m1["ads7_r3"] >= 2.0:
                ads7_font, ads7_fill = font_good, fill_green_soft
            elif m1["ads7_r3"] >= 1.0:
                ads7_font, ads7_fill = font_mid, fill_amber_soft
            else:
                ads7_font, ads7_fill = font_warn, fill_red_soft

        base_fill = row_even_fill if idx % 2 == 0 else row_odd_fill

        ws1.cell(row, 1, prio).font = font_bold
        ws1.cell(row, 1).fill = tier_fills[tier]
        ws1.cell(row, 1).alignment = align_c

        ws1.cell(row, 2, "" if img_data else "（点击右侧原链/1688看实拍图）").alignment = align_c
        ws1.cell(row, 2).font = Font(name="Microsoft YaHei", size=8.5, color="64748B")
        ws1.cell(row, 2).fill = PatternFill("solid", fgColor="FFFFFF")

        ws1.cell(row, 3, name).font = font_bold
        ws1.cell(row, 3).fill = base_fill
        ws1.cell(row, 3).alignment = align_l

        ws1.cell(row, 4, rule).font = font_warn if "⚠️" in rule else font_body
        ws1.cell(row, 4).fill = PatternFill("solid", fgColor="FEF2F2") if idx == 4 else base_fill
        ws1.cell(row, 4).alignment = align_l

        for col_i, (txt, url) in [(5, l1688_1), (6, l1688_2), (7, ltk), (8, lfm), (9, lv1), (10, lv2)]:
            cell = ws1.cell(row, col_i, txt)
            cell.fill = base_fill
            cell.alignment = align_l if col_i in (5, 6, 9, 10) else align_c
            if url:
                cell.hyperlink = url
                cell.font = font_link
            else:
                cell.font = font_body

        ws1.cell(row, 11, sku_txt).font = font_body
        ws1.cell(row, 11).fill = base_fill
        ws1.cell(row, 11).alignment = align_l

        c_price = ws1.cell(row, 12, cost_rmb)
        c_price.number_format = "0.00"
        c_price.font = font_num
        c_price.fill = base_fill
        c_price.alignment = align_r

        c_wt = ws1.cell(row, 13, wg)
        c_wt.number_format = "#,##0"
        c_wt.font = font_body
        c_wt.fill = base_fill
        c_wt.alignment = align_r

        c_qty = ws1.cell(row, 14, qty)
        c_qty.number_format = "#,##0"
        c_qty.font = Font(name="Microsoft YaHei", size=10.5, bold=True, color="1D4ED8")
        c_qty.fill = fill_param
        c_qty.alignment = align_r

        c_goods = ws1.cell(row, 15, f"=L{row}*N{row}")
        c_goods.number_format = "¥#,##0"
        c_goods.font = font_num
        c_goods.fill = base_fill
        c_goods.alignment = align_r

        c_tkg = ws1.cell(row, 16, f"=M{row}*N{row}/1000")
        c_tkg.number_format = "0.0"
        c_tkg.font = font_body
        c_tkg.fill = base_fill
        c_tkg.alignment = align_r

        c_cbm = ws1.cell(row, 17, f"={vcm3}*N{row}/1000000")
        c_cbm.number_format = "0.000"
        c_cbm.font = font_body
        c_cbm.fill = base_fill
        c_cbm.alignment = align_r

        c_fr = ws1.cell(row, 18, f"=MAX(P{row}*{RATE_KG},Q{row}*{RATE_CBM})")
        c_fr.number_format = "¥#,##0"
        c_fr.font = font_num
        c_fr.fill = base_fill
        c_fr.alignment = align_r

        c_sub = ws1.cell(row, 19, f"=O{row}+R{row}")
        c_sub.number_format = "¥#,##0"
        c_sub.font = Font(name="Microsoft YaHei", size=10, bold=True, color="0F766E")
        c_sub.fill = base_fill
        c_sub.alignment = align_r

        ws1.cell(row, 20, roi_txt).font = font_bold
        ws1.cell(row, 20).fill = base_fill
        ws1.cell(row, 20).alignment = align_c

        ws1.cell(row, 21, nat_txt).font = font_good
        ws1.cell(row, 21).fill = base_fill
        ws1.cell(row, 21).alignment = align_c

        ws1.cell(row, 22, ads7_txt).font = ads7_font
        ws1.cell(row, 22).fill = ads7_fill
        ws1.cell(row, 22).alignment = align_c

        ws1.cell(row, 23, self0_txt).font = font_good
        ws1.cell(row, 23).fill = base_fill
        ws1.cell(row, 23).alignment = align_c

        ws1.cell(row, 24, perf_txt).font = font_body
        ws1.cell(row, 24).fill = base_fill
        ws1.cell(row, 24).alignment = align_l

        for ci in range(1, 25):
            ws1.cell(row, ci).border = border_cell

        if img_data:
            buf1 = normalize_square_png(img_data, size=154)
            xl_im = XLImage(buf1)
            xl_im.width = 154
            xl_im.height = 154
            ws1.add_image(xl_im, f"B{row}")

        s4_records.append({
            "idx": idx + 1,
            "s1_row": row,
            "name": name.split("\n")[0],
            "customs_name": customs_name,
            "mat_note": mat_note,
            "fwd_flag": fwd_flag,
            "vcm3": vcm3,
            "img_data": img_data,
        })

    # === 底部动态汇总区（Rows 25..28） ===
    summary_rows = [
        (25, fill_sum_teal, font_sum, border_sum,
         "📦 全 21 品合计（保守口径：每个品单独按 MAX(重货4.2/kg, 抛货780/方) 计费，不含派送费）",
         "=SUM(N4:N24)", "=SUM(O4:O24)", "=SUM(P4:P24)", "=SUM(Q4:Q24)", "=SUM(R4:R24)", "=SUM(S4:S24)",
         '="💰 保守逐品计抛总投入(含派送¥100) ≈ ¥"&TEXT(S25+100,"#,##0")'),
        (26, fill_sum_blue, font_sum, border_sum,
         "🚚【老王实盘结算】全 21 品整票轻重混装实付价（整票取 MAX(总重×4.2, 总方×780) + 4方内胡志明派送 ¥100）",
         "=N25", "=O25", "=P25", "=Q25", f"=MAX(P25*{RATE_KG},Q25*{RATE_CBM})+IF(Q25<=4,{DELIVERY_FEE},0)", "=O26+R26",
         '="✅ 整票实付总投入 ¥"&TEXT(S26,"#,##0")&" | 密度 "&TEXT(P26/Q26,"0")&"kg/方("&IF(P26/Q26>=185.7,"按重货4.2元/kg!","按抛货780元/方")&")"'),
        (27, fill_sum_amber, font_sum_dark, border_cell,
         "⚠️【备用方案】若货代老王判定 #5 固体香薰膏属化工需资质 → 扣掉#5后的 20 品 100%纯百货普货整票预算",
         "=N25-N8", "=O25-O8", "=P25-P8", "=Q25-Q8", f"=MAX(P27*{RATE_KG},Q27*{RATE_CBM})+IF(Q27<=4,{DELIVERY_FEE},0)", "=O27+R27",
         '="纯20品普货到仓总计 ¥"&TEXT(S27,"#,##0")&"（0化工0液0电秒通关）"'),
        (28, fill_sum_green, font_sum_dark, border_cell,
         "🎯【精兵聚焦版】仅发 T1(6品) + T2(S级5品) + T3(jackcao 3品) + T5(粉扑+洗碗巾) = 16 品（先省下 T4 蓝海5品 ¥4,000）",
         "=SUM(N4:N17)+SUM(N23:N24)", "=SUM(O4:O17)+SUM(O23:O24)", "=SUM(P4:P17)+SUM(P23:P24)", "=SUM(Q4:Q17)+SUM(Q23:Q24)",
         f"=MAX(P28*{RATE_KG},Q28*{RATE_CBM})+IF(Q28<=4,{DELIVERY_FEE},0)", "=O28+R28",
         '="精兵16品到仓总计 ¥"&TEXT(S28,"#,##0")&"（轻重混装实付）"'),
    ]
    for r_i, fl, fn, bd, lbl, fn_n, fn_o, fn_p, fn_q, fn_r, fn_s, fn_t in summary_rows:
        ws1.row_dimensions[r_i].height = 30
        ws1.merge_cells(f"A{r_i}:M{r_i}")
        ws1[f"A{r_i}"] = lbl
        ws1[f"N{r_i}"] = fn_n
        ws1[f"O{r_i}"] = fn_o
        ws1[f"P{r_i}"] = fn_p
        ws1[f"Q{r_i}"] = fn_q
        ws1[f"R{r_i}"] = fn_r
        ws1[f"S{r_i}"] = fn_s
        ws1.merge_cells(f"T{r_i}:X{r_i}")
        ws1[f"T{r_i}"] = fn_t
        for ci in range(1, 25):
            c = ws1.cell(r_i, ci)
            c.fill = fl
            c.font = fn
            c.border = bd
            if ci in (14, 15, 16, 17, 18, 19):
                c.alignment = align_r
        ws1[f"A{r_i}"].alignment = align_l
        ws1[f"T{r_i}"].alignment = align_c
        ws1[f"N{r_i}"].number_format = "#,##0"
        ws1[f"O{r_i}"].number_format = "¥#,##0"
        ws1[f"P{r_i}"].number_format = "0.0"
        ws1[f"Q{r_i}"].number_format = "0.000"
        ws1[f"R{r_i}"].number_format = "¥#,##0"
        ws1[f"S{r_i}"].number_format = "¥#,##0"

    ws1.freeze_panes = "D4"

    # =====================================================================
    # Sheet 2: 【NEW】CFO 全模式利润与 ROI 3~4 压力测试表（100% Excel 活公式！）
    # =====================================================================
    ws_pnl = wb.create_sheet("CFO全模式利润表(ROI3~4压力测试)")
    ws_pnl.views.sheetView[0].showGridLines = True

    ws_pnl.merge_cells("A1:Z1")
    ws_pnl["A1"] = "💰 CFO 全模式实盘净利压力测试表（逐分扣除：货本 + 义乌→胡志明头程 + 越仓包材 + 平台扣点 + 3K订单处理费 + 达人佣金 + GMV Max 投流费）"
    ws_pnl["A1"].font = font_title
    ws_pnl["A1"].fill = fill_title
    ws_pnl["A1"].alignment = align_l
    ws_pnl.row_dimensions[1].height = 32

    ws_pnl.merge_cells("A2:Z2")
    ws_pnl["A2"] = (
        "【官方扣佣铁律】① 达人自然出单：扣标准佣金 15%（0 广告费）；② 达人视频投 GMV Max：若后台已设「7% 店铺广告佣金」，系统单独扣 7%（绝不与 15% 叠加成 22%！）+ 广告费；"
        "③ 若未设广告佣金则被扣全额 15% + 广告费；④ 自产 4080 视频投流：0% 达人佣金！蓝底参数可随时改，整表 25 个 SKU 实时重算！"
    )
    ws_pnl["A2"].font = font_sub
    ws_pnl["A2"].fill = fill_sub
    ws_pnl["A2"].alignment = align_l
    ws_pnl.row_dimensions[2].height = 24

    # Row 3: 顶部可编辑参数控制台（所有下面公式都动态引用第 3 行！）
    ws_pnl.row_dimensions[3].height = 26
    params = [
        ("A3", "汇率(₫/¥)", "B3", FX, "#,##0"),
        ("C3", "重货(¥/kg)", "D3", RATE_KG, "0.0"),
        ("E3", "抛货(¥/方)", "F3", RATE_CBM, "#,##0"),
        ("G3", "越仓包材(₫)", "H3", PACK_VND, "#,##0"),
        ("I3", "订单处理费(₫)", "J3", FIXED_VND, "#,##0"),
        ("K3", "标准佣金", "L3", COMM_STD, "0.0%"),
        ("M3", "广告佣金", "N3", COMM_ADS, "0.0%"),
        ("O3", "测试ROI低档", "P3", ROI_LOW, "0.0"),
        ("Q3", "测试ROI高档", "R3", ROI_HIGH, "0.0"),
    ]
    for lbl_c, lbl_t, val_c, val_v, num_fmt in params:
        ws_pnl[lbl_c] = lbl_t
        ws_pnl[lbl_c].font = font_bold
        ws_pnl[lbl_c].fill = PatternFill("solid", fgColor="E2E8F0")
        ws_pnl[lbl_c].alignment = align_c
        ws_pnl[lbl_c].border = border_cell

        ws_pnl[val_c] = val_v
        ws_pnl[val_c].font = Font(name="Microsoft YaHei", size=10.5, bold=True, color="1D4ED8")
        ws_pnl[val_c].fill = fill_param
        ws_pnl[val_c].alignment = align_c
        ws_pnl[val_c].number_format = num_fmt
        ws_pnl[val_c].border = border_cell

    ws_pnl.merge_cells("S3:Z3")
    ws_pnl["S3"] = "🟢 绿=ROI3稳赚≥¥2 | 🟡 黄=ROI3赚¥1~2 | 🔴 红=ROI3偏薄/亏(<¥1，必推多件Combo或拉ROI≥3.5/走4080自产)"
    ws_pnl["S3"].font = font_bold
    ws_pnl["S3"].fill = PatternFill("solid", fgColor="F1F5F9")
    ws_pnl["S3"].alignment = align_c
    for ci in range(19, 27):
        ws_pnl.cell(3, ci).border = border_cell

    # Row 4: 分组超级表头
    ws_pnl.row_dimensions[4].height = 24
    groups = [
        ("A4:L4", "📦 单笔订单硬成本全拆解（货本 + 头程 + 越仓包材 + 平台佣金/交易费 + 3,000₫ 订单处理费）", fill_hdr),
        ("M4:N4", "① 达人自然流\n(15%佣·0广告)", fill_hdr_green),
        ("O4:S4", "②【实盘核心】达人视频投流 · 单独扣7%广告佣(不叠加!)", fill_hdr_blue),
        ("T4:V4", "③【没设7%踩坑】达人投流扣15%", fill_hdr_amber),
        ("W4:Y4", "④ 自产4080视频投流(0%佣!)", fill_hdr_purple),
        ("Z4:Z4", "⚠️防坑对照", fill_hdr_red),
    ]
    for rng, title_g, fl_g in groups:
        if ":" in rng and rng.split(":")[0] != rng.split(":")[1]:
            ws_pnl.merge_cells(rng)
        c0 = rng.split(":")[0]
        ws_pnl[c0] = title_g
        ws_pnl[c0].font = font_hdr
        ws_pnl[c0].alignment = align_c
        # fill every cell in merged range
        c_start = openpyxl.utils.column_index_from_string(rng.split(":")[0].rstrip("0123456789"))
        c_end = openpyxl.utils.column_index_from_string(rng.split(":")[1].rstrip("0123456789"))
        for ci in range(c_start, c_end + 1):
            ws_pnl.cell(4, ci).fill = fl_g
            ws_pnl.cell(4, ci).border = border_cell

    # Row 5: 具体列头 (A..Z, 26列)
    pnl_headers = [
        ("A", 22, "商品名称"),
        ("B", 13, "主销 SKU"),
        ("C", 11, "售价\n(₫)"),
        ("D", 7, "含件数"),
        ("E", 8.5, "单件进价\n(¥)"),
        ("F", 8, "类目扣点"),
        ("G", 11, "货本\n(₫)"),
        ("H", 10.5, "义乌→胡志明\n头程(₫)"),
        ("I", 9.5, "越仓包材\n(₫)"),
        ("J", 12, "平台扣点+\n3K处理费(₫)"),
        ("K", 12, "广告&佣金前\n毛利(₫)"),
        ("L", 9, "广告前\n毛利率"),
        ("M", 10.5, "自然15%佣\n净赚(¥/单)"),
        ("N", 8.5, "自然\n净利率"),
        ("O", 9, "7%投流\n保本ROI"),
        ("P", 11, "@ROI 3.0\n净赚(¥/单)"),
        ("Q", 8.5, "@ROI 3.0\n净利率"),
        ("R", 11, "@ROI 4.0\n净赚(¥/单)"),
        ("S", 8.5, "@ROI 4.0\n净利率"),
        ("T", 9, "15%投流\n保本ROI"),
        ("U", 10.5, "15%@ROI3\n净赚(¥)"),
        ("V", 10.5, "15%@ROI4\n净赚(¥)"),
        ("W", 9, "0%自产\n保本ROI"),
        ("X", 10.5, "0%@ROI3\n净赚(¥)"),
        ("Y", 10.5, "0%@ROI4\n净赚(¥)"),
        ("Z", 12, "若叠加22%\n@ROI3(¥)"),
    ]
    ws_pnl.row_dimensions[5].height = 34
    for ltr, w, txt in pnl_headers:
        ws_pnl.column_dimensions[ltr].width = w
        c = ws_pnl[f"{ltr}5"]
        c.value = txt
        c.font = font_hdr
        c.fill = fill_sub
        c.alignment = align_c
        c.border = border_cell

    # 全部 25 个核心在售 SKU（覆盖单件 & 高客单多件 Combo！）
    pnl_rows = [
        ("#1 浴室玻璃水垢魔力擦", "1块装 (引流)", 39000, 1, 0.96, 0.19, 30, 140),
        ("#1 浴室玻璃水垢魔力擦", "2块装 (主推Combo)", 69000, 2, 0.96, 0.19, 30, 140),
        ("#2 100W液态硅胶快充线", "USB-C 1m", 58900, 1, 2.07, 0.19, 40, 110),
        ("#2 100W液态硅胶快充线", "C-C 1.5m (高客单)", 69000, 1, 2.25, 0.19, 45, 120),
        ("#3 硅胶防臭地漏芯三件套", "1套装", 43500, 1, 0.85, 0.19, 60, 190),
        ("#3 硅胶防臭地漏芯三件套", "2套装 (主推Combo)", 77000, 2, 0.85, 0.19, 60, 190),
        ("#4 PU皮防晒/身体乳涂抹器", "1个装 (主卖)", 69000, 1, 3.20, 0.215, 40, 220),
        ("#4 PU皮防晒/身体乳涂抹器", "3色套装 (暴利)", 155000, 3, 3.20, 0.215, 40, 220),
        ("#5 70g固体香薰膏(⚠️问货代)", "买2送2 (4盒装)", 99000, 4, 0.32, 0.19, 100, 280),
        ("#6 镂空排骨高颅顶按摩梳", "单把装 (慎投)", 49000, 1, 2.47, 0.215, 82, 650),
        ("#6 镂空排骨高颅顶按摩梳", "2把装 (主推Combo)", 89000, 2, 2.47, 0.215, 82, 650),
        ("#7 加厚304双刃削皮刨丝刀", "1支装 (暴利)", 90000, 1, 3.80, 0.19, 95, 320),
        ("#8 双头海绵遮瑕刷+4替换头", "1套 (去标白牌)", 89000, 1, 4.80, 0.215, 45, 220),
        ("#9 反夹不锈钢假睫毛镊子", "1支 (30g极轻)", 69000, 1, 3.00, 0.215, 30, 110),
        ("#10 广角太阳花睫毛夹", "1个 (去标白牌)", 69000, 1, 3.50, 0.215, 45, 260),
        ("#11 无尘定位框28°防窥膜", "1框+2片 (0液体)", 89000, 1, 5.20, 0.19, 85, 340),
        ("#12 300只装加厚弹力保鲜套", "1袋300只 (黑马#1)", 49000, 1, 1.72, 0.19, 125, 950),
        ("#13 250只厨房水槽过滤网袋", "5包250只", 43000, 1, 2.00, 0.19, 90, 420),
        ("#14 金属硬毛缝隙清洁刷", "10支装", 51000, 1, 2.50, 0.19, 150, 780),
        ("#15 丝绒无热睡眠卷发棒4件套", "1套 (偏抛·走自然)", 89000, 1, 6.00, 0.215, 100, 1100),
        ("#16 8件套不锈钢粉刺针盒装", "1盒 (去酒精棉)", 89000, 1, 5.50, 0.215, 110, 280),
        ("#17 24针银纤维电竞游戏指套", "2铁盒4对", 59000, 1, 4.40, 0.19, 40, 160),
        ("#18 30个装透明承重粘墙挂钩", "30个装", 59000, 1, 3.60, 0.19, 135, 380),
        ("#19 3个装防水EVA马桶垫", "3个装 (偏抛·走自然)", 65903, 1, 4.20, 0.19, 120, 1250),
        ("#21 【老品补仓】银丝洗碗巾", "20片装 (主推)", 35000, 20, 0.04, 0.19, 8, 28),
        ("#21 【老品补仓】银丝洗碗巾", "50片家庭装 (高利)", 69000, 50, 0.04, 0.19, 8, 28),
    ]

    for idx_p, (p_nm, sku_lbl, price_v, units_n, u_cost, c_fee, wg_u, vcm3_u) in enumerate(pnl_rows):
        rp = 6 + idx_p
        ws_pnl.row_dimensions[rp].height = 24
        bf = row_even_fill if idx_p % 2 == 0 else row_odd_fill

        # 先算数值用于底色分级
        m_chk = calc_all_modes(price_v, u_cost, wg_u, vcm3_u, c_fee, units_n)

        ws_pnl.cell(rp, 1, p_nm).font = font_bold
        ws_pnl.cell(rp, 1).alignment = align_l
        ws_pnl.cell(rp, 2, sku_lbl).font = font_body
        ws_pnl.cell(rp, 2).alignment = align_l

        c_p = ws_pnl.cell(rp, 3, price_v)
        c_p.number_format = "#,##0"
        c_p.font = font_num
        c_p.alignment = align_r

        c_u = ws_pnl.cell(rp, 4, units_n)
        c_u.number_format = "#,##0"
        c_u.alignment = align_c

        c_c = ws_pnl.cell(rp, 5, u_cost)
        c_c.number_format = "0.00"
        c_c.alignment = align_r

        c_f = ws_pnl.cell(rp, 6, c_fee)
        c_f.number_format = "0.0%"
        c_f.alignment = align_c

        # G: 货本(₫) = D*E*$B$3
        ws_pnl.cell(rp, 7, f"=D{rp}*E{rp}*$B$3").number_format = "#,##0"
        # H: 头程运费(₫) = MAX(单件重kg*件数*$D$3, 单件方*件数*$F$3)*$B$3
        ws_pnl.cell(rp, 8, f"=MAX({wg_u}/1000*D{rp}*$D$3,{vcm3_u}/1000000*D{rp}*$F$3)*$B$3").number_format = "#,##0"
        # I: 越仓包材(₫) =$H$3
        ws_pnl.cell(rp, 9, "=$H$3").number_format = "#,##0"
        # J: 平台扣点 + 3K处理费 = C*F + $J$3
        ws_pnl.cell(rp, 10, f"=C{rp}*F{rp}+$J$3").number_format = "#,##0"
        # K: 广告&佣金前毛利(₫) = C - G - H - I - J
        ws_pnl.cell(rp, 11, f"=C{rp}-G{rp}-H{rp}-I{rp}-J{rp}").number_format = "#,##0"
        # L: 广告前毛利率 = K/C
        ws_pnl.cell(rp, 12, f"=K{rp}/C{rp}").number_format = "0.0%"

        # ① 达人自然流 (15%佣 · 0广告)
        ws_pnl.cell(rp, 13, f"=(K{rp}-C{rp}*$L$3)/$B$3").number_format = "¥#,##0.00"
        ws_pnl.cell(rp, 14, f"=(K{rp}-C{rp}*$L$3)/C{rp}").number_format = "0.0%"

        # ② 达人视频投流 · 单独扣7%广告佣
        ws_pnl.cell(rp, 15, f"=IF(K{rp}-C{rp}*$N$3>0, C{rp}/(K{rp}-C{rp}*$N$3), 99)").number_format = "0.00"
        ws_pnl.cell(rp, 16, f"=(K{rp}-C{rp}*$N$3-C{rp}/$P$3)/$B$3").number_format = "¥#,##0.00"
        ws_pnl.cell(rp, 17, f"=(K{rp}-C{rp}*$N$3-C{rp}/$P$3)/C{rp}").number_format = "0.0%"
        ws_pnl.cell(rp, 18, f"=(K{rp}-C{rp}*$N$3-C{rp}/$R$3)/$B$3").number_format = "¥#,##0.00"
        ws_pnl.cell(rp, 19, f"=(K{rp}-C{rp}*$N$3-C{rp}/$R$3)/C{rp}").number_format = "0.0%"

        # ③ 若没设7%广告佣，被扣全额15%佣金投流
        ws_pnl.cell(rp, 20, f"=IF(K{rp}-C{rp}*$L$3>0, C{rp}/(K{rp}-C{rp}*$L$3), 99)").number_format = "0.00"
        ws_pnl.cell(rp, 21, f"=(K{rp}-C{rp}*$L$3-C{rp}/$P$3)/$B$3").number_format = "¥#,##0.00"
        ws_pnl.cell(rp, 22, f"=(K{rp}-C{rp}*$L$3-C{rp}/$R$3)/$B$3").number_format = "¥#,##0.00"

        # ④ 自产4080视频投流 (0%达人佣金!)
        ws_pnl.cell(rp, 23, f"=IF(K{rp}>0, C{rp}/K{rp}, 99)").number_format = "0.00"
        ws_pnl.cell(rp, 24, f"=(K{rp}-C{rp}/$P$3)/$B$3").number_format = "¥#,##0.00"
        ws_pnl.cell(rp, 25, f"=(K{rp}-C{rp}/$R$3)/$B$3").number_format = "¥#,##0.00"

        # Z: 极端反面教材：假如真叠加22% (15%+7%) @ROI 3.0
        ws_pnl.cell(rp, 26, f"=(K{rp}-C{rp}*($L$3+$N$3)-C{rp}/$P$3)/$B$3").number_format = "¥#,##0.00"

        for ci in range(1, 27):
            cell = ws_pnl.cell(rp, ci)
            cell.border = border_cell
            if ci >= 7:
                cell.alignment = align_r
                cell.font = font_body
            cell.fill = bf

        # 给关键净利列上红黄绿条件色（一目了然！）
        ws_pnl.cell(rp, 13).font = font_good
        if m_chk["ads7_r3"] >= 2.0:
            ws_pnl.cell(rp, 16).fill = fill_green_soft
            ws_pnl.cell(rp, 16).font = font_good
        elif m_chk["ads7_r3"] >= 1.0:
            ws_pnl.cell(rp, 16).fill = fill_amber_soft
            ws_pnl.cell(rp, 16).font = font_mid
        else:
            ws_pnl.cell(rp, 16).fill = fill_red_soft
            ws_pnl.cell(rp, 16).font = font_warn

        ws_pnl.cell(rp, 18).fill = fill_green_soft if m_chk["ads7_r4"] >= 2.5 else fill_amber_soft
        ws_pnl.cell(rp, 18).font = font_good if m_chk["ads7_r4"] >= 2.5 else font_mid

        ws_pnl.cell(rp, 21).font = font_warn if m_chk["ads15_r3"] < 0 else (font_mid if m_chk["ads15_r3"] < 1.0 else font_good)
        if m_chk["ads15_r3"] < 0:
            ws_pnl.cell(rp, 21).fill = fill_red_soft

        ws_pnl.cell(rp, 24).font = font_good
        ws_pnl.cell(rp, 25).font = font_good
        ws_pnl.cell(rp, 26).font = font_warn
        ws_pnl.cell(rp, 26).fill = fill_red_soft

    # 底部均值汇总行
    r_avg = 6 + len(pnl_rows)
    ws_pnl.row_dimensions[r_avg].height = 28
    ws_pnl.merge_cells(f"A{r_avg}:K{r_avg}")
    ws_pnl[f"A{r_avg}"] = "📊 全场 26 个主销 SKU 平均值对比（直观看出：开 7% 广告佣 & 用 4080 自产 0% 佣，比被扣 15% 投流每单多赚多少！）"
    ws_pnl[f"A{r_avg}"].alignment = align_l
    avg_cols = [
        (12, "0.0%"), (13, "¥#,##0.00"), (14, "0.0%"), (15, "0.00"),
        (16, "¥#,##0.00"), (17, "0.0%"), (18, "¥#,##0.00"), (19, "0.0%"),
        (20, "0.00"), (21, "¥#,##0.00"), (22, "¥#,##0.00"), (23, "0.00"),
        (24, "¥#,##0.00"), (25, "¥#,##0.00"), (26, "¥#,##0.00"),
    ]
    for ci, nf in avg_cols:
        ltr = openpyxl.utils.get_column_letter(ci)
        ws_pnl.cell(r_avg, ci, f"=AVERAGE({ltr}6:{ltr}{r_avg-1})").number_format = nf
    for ci in range(1, 27):
        c = ws_pnl.cell(r_avg, ci)
        c.fill = fill_sum_blue
        c.font = font_sum
        c.border = border_sum
        if ci >= 12:
            c.alignment = align_r
    ws_pnl.freeze_panes = "C6"

    # =====================================================================
    # Sheet 3: 全部1688源头链接明细
    # =====================================================================
    ws2 = wb.create_sheet("全部1688源头链接明细")
    s2_headers = [
        ("A", 30, "所属爆品"),
        ("B", 16, "推荐级别/状态"),
        ("C", 26, "1688 供应商/工厂名称"),
        ("D", 28, "1688 实测价格 & 阶梯"),
        ("E", 18, "实重 / 起批量"),
        ("F", 28, "店铺资质 / 回头率 / 销量"),
        ("G", 52, "1688 直达链接（可点击）"),
        ("H", 38, "采购避坑与物流合规备注"),
    ]
    ws2.row_dimensions[1].height = 28
    for ltr, w, txt in s2_headers:
        ws2.column_dimensions[ltr].width = w
        c = ws2[f"{ltr}1"]
        c.value = txt
        c.font = font_hdr
        c.fill = fill_hdr
        c.alignment = align_c
        c.border = border_cell

    r2 = 2
    for sr in range(2, ws_t6_1688.max_row + 1):
        vals = [ws_t6_1688.cell(sr, ci).value for ci in range(1, 9)]
        if not any(vals):
            continue
        url = ws_t6_1688.cell(sr, 7).hyperlink.target if ws_t6_1688.cell(sr, 7).hyperlink else str(vals[6] or "")
        for ci, v in enumerate(vals, 1):
            c = ws2.cell(r2, ci, v)
            c.border = border_cell
            c.fill = row_even_fill if r2 % 2 == 0 else row_odd_fill
            c.alignment = align_l
            if ci == 7 and url.startswith("http"):
                c.hyperlink = url
                c.font = font_link
            else:
                c.font = font_bold if ci in (1, 2) else font_body
        ws2.row_dimensions[r2].height = 24
        r2 += 1

    for sr in range(2, ws_m_1688.max_row + 1):
        prod_nm = str(ws_m_1688.cell(sr, 1).value or "").strip()
        if not prod_nm:
            continue
        if not any(prod_nm[:10] in sn or sn[:10] in prod_nm for sn in selected_master_names):
            continue
        vals = [ws_m_1688.cell(sr, ci).value for ci in range(1, 9)]
        url = ws_m_1688.cell(sr, 7).hyperlink.target if ws_m_1688.cell(sr, 7).hyperlink else str(vals[6] or "")
        for ci, v in enumerate(vals, 1):
            c = ws2.cell(r2, ci, v)
            c.border = border_cell
            c.fill = row_even_fill if r2 % 2 == 0 else row_odd_fill
            c.alignment = align_l
            if ci == 7 and url.startswith("http"):
                c.hyperlink = url
                c.font = font_link
            else:
                c.font = font_bold if ci in (1, 2) else font_body
        ws2.row_dimensions[r2].height = 24
        r2 += 1

    extra_1688 = [
        ("#20 迷你拇指遮瑕粉扑 (满赠钩子)", "🔍 1688直搜", "义乌/惠州粉扑源头厂", "¥0.25 – ¥0.35/只", "4g/只 · 100只起", "顺车捎1,000只仅¥300",
         f"https://s.1688.com/selloffer/offer_search.htm?keywords={quote('迷你拇指粉扑 亲水性非乳胶气垫遮瑕 义乌工厂批发')}",
         "选亲水性不吃粉软款，OPP散装最省运费，用于美妆满赠或绑#4加价"),
        ("#21 银丝洗碗巾 20×20cm (老品补仓)", "🏆 老板原厂", "现有合作工厂直接翻单", "¥0.04/片 (实盘确认)", "8g/片 · 10,000片", "高密度重货压抛神器",
         f"https://s.1688.com/selloffer/offer_search.htm?keywords={quote('银丝洗碗抹布 20x20双层包边 源头厂')}",
         "主卖20片(35K)/50片(69K)高客单装，1万片仅¥400货款"),
    ]
    for row_vals in extra_1688:
        for ci, v in enumerate(row_vals, 1):
            c = ws2.cell(r2, ci, v)
            c.border = border_cell
            c.fill = row_even_fill if r2 % 2 == 0 else row_odd_fill
            c.alignment = align_l
            if ci == 7 and str(v).startswith("http"):
                c.hyperlink = v
                c.font = font_link
            else:
                c.font = font_bold if ci in (1, 2) else font_body
        ws2.row_dimensions[r2].height = 24
        r2 += 1
    ws2.freeze_panes = "A2"

    # =====================================================================
    # Sheet 4: TikTok爆款参考视频库
    # =====================================================================
    ws3 = wb.create_sheet("TikTok爆款参考视频库")
    s3_headers = [
        ("A", 32, "所属爆品"),
        ("B", 44, "FastMoss 对标商品链接"),
        ("C", 54, "TikTok 爆款参考视频链接（可直接灌入 urls.txt）"),
        ("D", 26, "实盘战绩 (播放 / 单量 / ROAS)"),
        ("E", 52, "3 秒核心爆款视觉钩子拆解"),
    ]
    ws3.row_dimensions[1].height = 28
    for ltr, w, txt in s3_headers:
        ws3.column_dimensions[ltr].width = w
        c = ws3[f"{ltr}1"]
        c.value = txt
        c.font = font_hdr
        c.fill = fill_hdr
        c.alignment = align_c
        c.border = border_cell

    r3 = 2
    seen_vids = set()

    def append_vid_row(vals, urls):
        nonlocal r3
        vurl = urls[2] or str(vals[2] or "")
        if vurl and vurl in seen_vids:
            return
        if vurl:
            seen_vids.add(vurl)
        for ci in range(1, 6):
            c = ws3.cell(r3, ci, vals[ci - 1])
            c.border = border_cell
            c.fill = row_even_fill if r3 % 2 == 0 else row_odd_fill
            c.alignment = align_l
            u = urls[ci - 1]
            if u and str(u).startswith("http"):
                c.hyperlink = u
                c.font = font_link
            else:
                c.font = font_bold if ci == 1 else font_body
        ws3.row_dimensions[r3].height = 26
        r3 += 1

    for sr in range(2, ws_t6_vid.max_row + 1):
        vals = [ws_t6_vid.cell(sr, ci).value for ci in range(1, 6)]
        if not any(vals):
            continue
        urls = [
            ws_t6_vid.cell(sr, ci).hyperlink.target if ws_t6_vid.cell(sr, ci).hyperlink else (str(vals[ci - 1]) if ci in (2, 3) and str(vals[ci - 1] or "").startswith("http") else "")
            for ci in range(1, 6)
        ]
        append_vid_row(vals, urls)

    fresh_aumira = [
        ("#5 70g 固体香薰膏 (香茅驱蚊新爆款)",
         "https://www.fastmoss.com/zh/e-commerce/detail/1734692768729564890",
         "https://www.tiktok.com/@taphoabanhi/video/7715690689723485458",
         "140万播放 · 广告投流主爆",
         "【选品官#58实测】买2送2超高性价比开箱 + 卧室/衣柜/卫生间一罐通杀除臭"),
        ("#5 70g 固体香薰膏 (香茅驱蚊新爆款)",
         "https://www.fastmoss.com/zh/e-commerce/detail/1734692768729564890",
         "https://www.tiktok.com/@grayunbox/video/7714868162289782037",
         "2.15万播 · 精准截流驱蚊",
         "口播『Vừa thơm vừa đuổi côn trùng(既香又驱虫)』+ 标签 #sapthomphongduoimuoi（标题合规不触封！）"),
    ]
    for rv in fresh_aumira:
        append_vid_row(list(rv), ["", rv[1], rv[2], "", ""])

    for sr in range(2, ws_m_vid.max_row + 1):
        prod_nm = str(ws_m_vid.cell(sr, 1).value or "").strip()
        if not prod_nm:
            continue
        if not any(prod_nm[:10] in sn or sn[:10] in prod_nm for sn in selected_master_names):
            continue
        vals = [ws_m_vid.cell(sr, ci).value for ci in range(1, 6)]
        urls = [
            ws_m_vid.cell(sr, ci).hyperlink.target if ws_m_vid.cell(sr, ci).hyperlink else (str(vals[ci - 1]) if ci in (2, 3) and str(vals[ci - 1] or "").startswith("http") else "")
            for ci in range(1, 6)
        ]
        append_vid_row(vals, urls)
    ws3.freeze_panes = "A2"

    # =====================================================================
    # Sheet 5: 发给货代老王核价清单（图+体积+重量）
    # =====================================================================
    ws4 = wb.create_sheet("发给货代老王核价清单（图+体积+重量）")
    ws4.merge_cells("A1:K1")
    ws4["A1"] = "📦 义乌 → 胡志明/平阳仓 货代核价清单（直接截图或转发给「老王」核对图片、体积、重量及合规）"
    ws4["A1"].font = font_title
    ws4["A1"].fill = fill_title
    ws4["A1"].alignment = align_l
    ws4.row_dimensions[1].height = 32

    ws4.merge_cells("A2:K2")
    ws4["A2"] = "货代报价基准：重货 ¥4.2/kg | 抛货 ¥780/方（分界密度 185.7 kg/m³）| 胡志明市区 4方以内派送 +¥100（平阳仓请老王核实是否加收偏远费）"
    ws4["A2"].font = font_sub
    ws4["A2"].fill = fill_sub
    ws4["A2"].alignment = align_l
    ws4.row_dimensions[2].height = 22

    s4_headers = [
        ("A", 7, "序号"),
        ("B", 15, "产品实拍图"),
        ("C", 26, "商品简称"),
        ("D", 22, "建议报关普货名"),
        ("E", 28, "材质与成分说明\n(供货代核对非危非液)"),
        ("F", 11, "数量\n(引用总表)"),
        ("G", 12, "预估毛重\n(kg)"),
        ("H", 12, "预估体积\n(m³)"),
        ("I", 11, "预估箱数\n(约0.12方/箱)"),
        ("J", 13, "单品重抛判定"),
        ("K", 30, "需老王确认事项"),
    ]
    ws4.row_dimensions[3].height = 32
    for ltr, w, txt in s4_headers:
        ws4.column_dimensions[ltr].width = w
        c = ws4[f"{ltr}3"]
        c.value = txt
        c.font = font_hdr
        c.fill = fill_hdr
        c.alignment = align_c
        c.border = border_cell

    s1_ref = "'首批21品采购总表（含图+链接）'"
    for rec in s4_records:
        r4 = 3 + rec["idx"]
        sr1 = rec["s1_row"]
        ws4.row_dimensions[r4].height = 82
        fill_r = PatternFill("solid", fgColor="FEF2F2") if "问老王" in rec["fwd_flag"] else (row_even_fill if r4 % 2 == 0 else row_odd_fill)

        ws4.cell(r4, 1, rec["idx"]).alignment = align_c
        ws4.cell(r4, 1).font = font_bold
        ws4.cell(r4, 2, "" if rec["img_data"] else "见1688").alignment = align_c
        ws4.cell(r4, 3, rec["name"]).alignment = align_l
        ws4.cell(r4, 3).font = font_bold
        ws4.cell(r4, 4, rec["customs_name"]).alignment = align_l
        ws4.cell(r4, 4).font = font_body
        ws4.cell(r4, 5, rec["mat_note"]).alignment = align_l
        ws4.cell(r4, 5).font = font_body

        c_f = ws4.cell(r4, 6, f"={s1_ref}!N{sr1}")
        c_f.number_format = "#,##0"
        c_f.alignment = align_r
        c_f.font = font_num

        c_g = ws4.cell(r4, 7, f"={s1_ref}!P{sr1}")
        c_g.number_format = "0.0"
        c_g.alignment = align_r
        c_g.font = font_num

        c_h = ws4.cell(r4, 8, f"={s1_ref}!Q{sr1}")
        c_h.number_format = "0.000"
        c_h.alignment = align_r
        c_h.font = font_num

        c_i = ws4.cell(r4, 9, f"=MAX(1,ROUNDUP(H{r4}/0.12,0))")
        c_i.number_format = "0"
        c_i.alignment = align_c
        c_i.font = font_body

        c_j = ws4.cell(r4, 10, f'=IF(G{r4}*{RATE_KG}>=H{r4}*{RATE_CBM},"重货(¥4.2/kg)","抛货(¥780/方)")')
        c_j.alignment = align_c
        c_j.font = font_body

        c_k = ws4.cell(r4, 11, rec["fwd_flag"])
        c_k.alignment = align_l
        c_k.font = font_warn if "⚠️" in rec["fwd_flag"] else font_good

        for ci in range(1, 12):
            ws4.cell(r4, ci).fill = PatternFill("solid", fgColor="FFFFFF") if ci == 2 else fill_r
            ws4.cell(r4, ci).border = border_cell

        if rec["img_data"]:
            buf4 = normalize_square_png(rec["img_data"], size=96)
            xl4 = XLImage(buf4)
            xl4.width = 96
            xl4.height = 96
            ws4.add_image(xl4, f"B{r4}")

    r4_tot = 4 + len(s4_records)
    ws4.row_dimensions[r4_tot].height = 32
    ws4.merge_cells(f"A{r4_tot}:E{r4_tot}")
    ws4[f"A{r4_tot}"] = "🚚 整票合计（轻重混装 · 自动与总表联动！）"
    ws4[f"F{r4_tot}"] = f"=SUM(F4:F{r4_tot-1})"
    ws4[f"G{r4_tot}"] = f"=SUM(G4:G{r4_tot-1})"
    ws4[f"H{r4_tot}"] = f"=SUM(H4:H{r4_tot-1})"
    ws4[f"I{r4_tot}"] = f"=SUM(I4:I{r4_tot-1})"
    ws4[f"J{r4_tot}"] = f'=IF(G{r4_tot}/H{r4_tot}>=185.7,"整票重货!","整票抛货")'
    ws4[f"K{r4_tot}"] = f'="预估运费 ¥"&TEXT(MAX(G{r4_tot}*{RATE_KG},H{r4_tot}*{RATE_CBM})+IF(H{r4_tot}<=4,{DELIVERY_FEE},0),"#,##0")&" (含¥100派送)"'
    for ci in range(1, 12):
        c = ws4.cell(r4_tot, ci)
        c.fill = fill_sum_blue
        c.font = font_sum
        c.border = border_sum
        if ci in (6, 7, 8):
            c.alignment = align_r
        elif ci in (9, 10, 11):
            c.alignment = align_c
    ws4[f"A{r4_tot}"].alignment = align_l
    ws4[f"F{r4_tot}"].number_format = "#,##0"
    ws4[f"G{r4_tot}"].number_format = "0.0"
    ws4[f"H{r4_tot}"].number_format = "0.000"
    ws4[f"I{r4_tot}"].number_format = "0"
    ws4.freeze_panes = "D4"

    os.makedirs(os.path.dirname(OUT_XLSX), exist_ok=True)
    wb.save(OUT_XLSX)
    print(f"SAVED: {OUT_XLSX}")
    print(f"Sheets: {wb.sheetnames}")
    print(f"Sheet1 rows={ws1.max_row} cols={ws1.max_column} imgs={len(ws1._images)}")
    print(f"Sheet2(CFO PnL) rows={ws_pnl.max_row} cols={ws_pnl.max_column}")
    print(f"Sheet3(1688) rows={ws2.max_row} | Sheet4(TikTok) rows={ws3.max_row} | Sheet5(Forwarder) rows={ws4.max_row}")


if __name__ == "__main__":
    build_excel()
