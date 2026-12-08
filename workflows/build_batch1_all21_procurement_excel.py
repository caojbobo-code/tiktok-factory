# -*- coding: utf-8 -*-
"""
生成《平阳仓首批全21品采购执行总表_1688按图搜款对齐实价版_20261208.xlsx》
- 全部 20 款新品均已通过 1688 官方「以图搜款(air.1688.com)」逐款对照越南在售实拍图核对模具与规格
- 100% 替换为真实可点击的 `https://detail.1688.com/offer/数字.html` 源头工厂链接（0 条关键词搜索占位链！）
- 保留 5 张完整工作表：
  1. 首批21品采购总表（含图+真链+重抛运费+7%投流净利）
  2. CFO全模式利润表(ROI3~4压力测试) — 100% 活公式
  3. 全部1688源头链接明细 — 全实链对齐
  4. TikTok爆款参考视频库
  5. 发给货代老王核价清单（图+体积+重量）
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
OUT_XLSX = os.path.join(BASE_DIR, r"tri_agent_hub\shared_files\平阳仓首批全21品采购执行总表_1688按图搜款对齐实价版_20261208.xlsx")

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
    ws_t6_vid = wb_t6["TikTok爆款参考视频库"]
    t6_imgs = extract_sheet_images(ws_t6)

    wb_m = openpyxl.load_workbook(MASTER_XLSX)
    ws_m = wb_m["全12小时全品类完整总表"]
    ws_m_vid = wb_m["TikTok爆款参考视频库"]
    m_imgs = extract_sheet_images(ws_m)

    # 全部 21 品 1688「按图搜款」核验实盘库（每款均含真实 detail.1688.com/offer/ 链接！）
    # 字段：
    # (src, srow, prio, tier, name, mold_rule,
    #  p1688_txt, p1688_url, b1688_txt, b1688_url,
    #  sku_txt_override, cat_lbl, cat_fee, p1, p2, u1, u2,
    #  cost_rmb, wg, vcm3, qty,
    #  customs_name, mat_note, fwd_flag,
    #  s2_suppliers_list)
    items_spec = [
        # --- T1 核心 TOP6 ---
        ("t6", 4, "🏆 #1\n[T1核心]", "T1",
         "浴室玻璃水垢魔力擦\n(无手柄三层金刚砂海绵块)",
         "【图搜核实一致】薄荷绿/蓝+白海绵+黑金刚砂三层长方形无手柄块(约10×5cm，原图YUJIAO公模)。进价暴降至 ¥0.32！严禁买喷雾！✅ 纯义乌百货普货",
         "义乌承安塑料 ¥0.32/块 (10万+件·回头49%)", "https://detail.1688.com/offer/1041524893498.html",
         "义乌翎藤供应链 ¥0.45/块 (1.3万+·回头52%)", "https://detail.1688.com/offer/1084862020466.html",
         None, "家居", 0.19, 39000, 69000, 1, 2, 0.32, 30, 140, 800,
         "清洁海绵块(金刚砂)", "EVA海绵+金刚砂磨面，纯干货", "✅ 普货直发",
         [
             ("🏆 按图首选", "义乌市承安塑料制品有限公司", "¥0.32/块", "30g · 1件起批", "销量10万+ · 回头率49%", "https://detail.1688.com/offer/1041524893498.html", "100%同款薄荷绿+白+黑金刚砂三层无手柄模具"),
             ("备选高回头", "义乌市翎藤供应链管理有限公司", "¥0.45/块", "30g · 1件起批", "销量1.3万+ · 回头率52%", "https://detail.1688.com/offer/1084862020466.html", "100%同款三层无手柄金刚砂魔力擦"),
         ]),

        ("t6", 5, "🥇 #2\n[T1核心]", "T1",
         "100W 金属头智能断电快充线\n(枪灰锌合金头+环形断电灯)",
         "【已按图纠偏模具！】越南实卖图是【枪灰金属锌合金头+环形黄蓝自动断电指示灯+加粗灰软胶线(C-C/USB-C 100W)】！严禁拿普通白/橙无断电线！✅ 纯线材无电池普货",
         "惠州超充匠科技 ¥3.20/条 (10万+·回头54%)", "https://detail.1688.com/offer/1047333986063.html",
         "深圳速电恒通 ¥1.20起 (2.7万+·回头46%)", "https://detail.1688.com/offer/1044414636505.html",
         "USB-C 1m 58,900₫\n1.5m 62,300₫\n主推 C-C 100W 69,000₫", "3C", 0.19, 58900, 69000, 1, 1, 3.20, 45, 115, 500,
         "USB手机充电数据线", "锌合金接头+硅胶铜芯线材，不含电池", "✅ 普货直发",
         [
             ("🏆 按图首选", "惠州市超充匠科技有限公司", "¥3.20/条 (100W智能断电)", "45g · 1件起批", "销量10万+ · 回头率54%", "https://detail.1688.com/offer/1047333986063.html", "100%同款枪灰金属头+环形断电指示灯+加粗软胶线"),
             ("备选低价", "深圳市速电恒通科技有限公司", "¥1.20起 (核实100W档位)", "45g · 1件起批", "销量2.7万+ · 回头率46%", "https://detail.1688.com/offer/1044414636505.html", "同款枪灰金属头环形灯快充线模具"),
         ]),

        ("t6", 6, "🥇 #3\n[T1核心]", "T1",
         "透明壳红硅胶圈防臭地漏芯\n(HOMIO同款 · 含银顶滤网)",
         "【已按图纠偏模具！】越南实卖图(HOMIO)是【透明塑料壳+红色三层硅胶变径密封圈+银色顶部滤网一体芯】，绝不是普通全蓝软胶管！对标0%佣金，我们开15%抢达人！✅ 纯塑料硅胶普货",
         "南安雅怡尔厨卫 ¥1.75/套 (3.5万+·回头40%)", "https://detail.1688.com/offer/809173372962.html",
         "义乌云信日用 ¥0.10新人价 (4400+·回头53%)", "https://detail.1688.com/offer/1007779828369.html",
         None, "家居", 0.19, 43500, 77000, 1, 2, 1.75, 65, 200, 600,
         "硅胶地漏防臭芯套件", "透明ABS壳+红色硅胶圈+不锈钢滤网", "✅ 普货直发",
         [
             ("🏆 按图首选", "南安市雅怡尔厨卫科技有限公司", "¥1.75/套", "65g · 1件起批", "销量3.5万+ · 回头率40%", "https://detail.1688.com/offer/809173372962.html", "100%对齐HOMIO透明壳+三层红硅胶圈+银色顶网模具"),
             ("备选义乌", "义乌市云信日用百货有限公司", "¥0.10(新人价·核实常规价)", "65g · 2件起批", "销量4,400+ · 回头率53%", "https://detail.1688.com/offer/1007779828369.html", "100%同款透明壳红圈地漏芯模具"),
         ]),

        ("t6", 7, "🥈 #4\n[T1核心]", "T1",
         "卡通笑脸水滴形防水PU涂抹扑\n(SPEBE同款 · 绿红黄挂孔袋)",
         "【图搜核实一致】水滴/蛋形光滑防水PU皮面身体乳/防晒涂抹扑（绿/红/黄三色+卡通眼镜笑脸+白色挂孔独立袋，60%黄+20%红+20%绿）。实价降至 ¥2.40！✅ 纯PU海绵普货",
         "东莞舒可海绵 ¥2.40/个 (3.1万+·回头71%!)", "https://detail.1688.com/offer/1051300187394.html",
         "义乌宅岩 ¥1.80 / 汕头新酱 ¥1.70 (回头66%)", "https://detail.1688.com/offer/1051140862867.html",
         None, "美妆", 0.215, 69000, 155000, 1, 3, 2.40, 40, 220, 400,
         "PU皮涂抹海绵扑", "PU防水皮+海绵+手带，无液无标", "✅ 普货直发",
         [
             ("🏆 按图首选", "东莞市舒可海绵制品有限公司", "¥2.40/个", "40g · 2件起批", "销量3.1万+ · 回头率71%!", "https://detail.1688.com/offer/1051300187394.html", "100%同款水滴形绿/红/黄卡通眼镜笑脸+挂孔袋PU涂抹扑"),
             ("备选低价", "汕头市潮阳区铜盂新酱美妆商行", "¥1.70(新人价·核实常规价)", "40g · 1件起批", "销量1.8万+ · 回头率66%", "https://detail.1688.com/offer/1051140862867.html", "同款卡通笑脸挂孔袋身体乳扑"),
             ("义乌备选", "义乌市宅岩塑料制品有限公司", "¥1.80(新人价)", "40g · 1件起批", "销量1.5万+ · 回头率45%", "https://detail.1688.com/offer/1056623941823.html", "江浙义乌合箱直发备选"),
         ]),

        ("t6", 8, "🥉 #5\n[T1核心]", "T1",
         "80g 扁圆花瓣白盖固体香薰膏\n(Aumira公模 · 50%香茅驱蚊)",
         "【图搜对齐扁圆花瓣白盖公模】配50%香茅/柠檬草(天然驱蚊)+50%玫瑰/百合花香，买2送2(4盒卖99K-108K)！上架必选「家居香薰」严禁「防虫害」；⚠️下单前先发图问老王是否算化工品！",
         "义乌岚述日用品 ¥0.85/盒 (常规实价·回头53%)", "https://detail.1688.com/offer/1074638019694.html",
         "福建华赢23年厂 ¥0.05新人价 (花瓣盖公模)", "https://detail.1688.com/offer/1101754757742.html",
         None, "家居", 0.19, 99000, 108500, 4, 4, 0.85, 100, 280, 720,
         "固体香薰盒(80g/盒)", "植物凝胶固体香膏+塑料盒，非液体", "⚠️ 重点问老王：固体香膏能否按百货发/是否需MSDS",
         [
             ("🏆 常规实价", "义乌市岚述日用品有限公司", "¥0.85/盒 (常规批价)", "100g · 1件起批", "回头率53%", "https://detail.1688.com/offer/1074638019694.html", "白盖圆柱固体香膏公模，常规价透明"),
             ("花瓣盖大厂", "福建华赢科技有限公司 (入驻23年)", "¥0.05(新人价·进店核大货价)", "100g · 3件起批", "23年源头厂 · 回头率53%", "https://detail.1688.com/offer/1101754757742.html", "100%同款扁圆花瓣透气白盖+花卉标签公模"),
             ("备选花瓣盖", "福建省晋江湿度科技有限公司", "¥0.05(新人价)", "100g · 3件起批", "回头率55%", "https://detail.1688.com/offer/1100642422586.html", "同款扁圆花瓣盖比价备选"),
         ]),

        ("t6", 9, "🥉 #6\n[T1核心]", "T1",
         "网红茶色分层高颅顶魔力梳\n(半透明茶色弧背+黑高低齿)",
         "【重大模具纠偏！】越南原图不是木纹排骨梳，而是【半透明茶色/琥珀咖色弧形实体背板 + 黑色高低错落圆头齿“分层魔力梳”】！进价从 ¥2.47 暴降至 ¥0.98！✅ 纯塑料普货",
         "义乌粤维美妆 ¥0.98/把 (4.1万+·回头69%!)", "https://detail.1688.com/offer/1010955966632.html",
         "金华兰妍 ¥3.50 / 义乌西豫 ¥0.80新人价", "https://detail.1688.com/offer/834152266223.html",
         None, "美妆", 0.215, 49000, 89000, 1, 2, 0.98, 75, 520, 400,
         "塑料弧形分层顺发梳", "ABS茶色树脂+尼龙梳齿，无电无标", "✅ 普货(偏抛·混装抵消)",
         [
             ("🏆 按图首选", "义乌市粤维美妆用具有限公司", "¥0.98/把 (限时实价)", "75g · 2把起批", "销量4.1万+ · 回头率69%!", "https://detail.1688.com/offer/1010955966632.html", "100%同款半透明茶色实体弧背+黑色高低齿分层魔力梳"),
             ("备选大厂", "义乌市西豫日用品有限公司", "¥0.80(新人价)", "75g · 1把起批", "销量6.8万+ · 回头率48%", "https://detail.1688.com/offer/834152266223.html", "同款茶色分层魔力梳"),
             ("高配备选", "兰妍化妆品（金华市）有限公司", "¥3.50/把", "80g · 1把起批", "销量5.2万+ · 回头率48%", "https://detail.1688.com/offer/826290503890.html", "同款茶色精装高配版"),
         ]),

        # --- T2 第一梯队 S级暴利 5款 ---
        ("m", 4, "🔥 #7\n[T2 S级]", "T2",
         "加厚一体不锈钢Y字宽口削皮刀\n(KICHIN NK-02 同款 · ¥0.38!)",
         "【重大降本+细节对齐！】越南实卖图是【宽口Y字叉头+扁平颈+一体中空外扩框柄(圆弧封闭尾端，12.7×5.3cm)】！潮州源头五金大厂按图搜出仅 ¥0.38/支（原估¥3.80！）✅ 纯五金重货压抛神器",
         "潮州家加旺14年厂 ¥0.38/支 (10万+·回头47%)", "https://detail.1688.com/offer/617780374043.html",
         "潮州港凯超级工厂 ¥0.38/支 (10万+·回头49%)", "https://detail.1688.com/offer/618030391278.html",
         "1支 90,000₫\nCombo 2支 154,000₫\n(全场最高毛利率!)", "厨房", 0.19, 90000, 154000, 1, 2, 0.38, 85, 280, 400,
         "不锈钢瓜果削皮刨丝器", "一体不锈钢宽口Y字削皮刀，日用五金", "✅ 普货直发(优质重货)",
         [
             ("🏆 按图首选", "潮州市家加旺五金有限公司 (14年厂)", "¥0.38/支", "85g · 1件起批", "销量10万+ · 回头率47%", "https://detail.1688.com/offer/617780374043.html", "100%对齐NK-02宽口Y字叉头+中空外扩圆弧底框柄(12.7×5.3cm)"),
             ("备选超厂", "潮州市港凯家居用品有限公司", "¥0.38/支", "85g · 1件起批", "超级工厂 · 10万+ · 回头率49%", "https://detail.1688.com/offer/618030391278.html", "100%同款加厚宽口框柄不锈钢削皮刀"),
         ]),

        ("m", 5, "🔥 #8\n[T2 S级]", "T2",
         "双头海绵遮瑕刷+4替换头\n(金属灰管纯白牌无LOGO)",
         "【按图对齐无标白牌！】金属灰管身一头大斜角海绵+一头小子弹头海绵+配4替换头（Amortals同模）。⚠️严禁印Amortals等商标防货代侵权扣货！✅ 纯白牌普货",
         "广州妆彩贸易 ¥3.70/套 (纯白牌金属管·回头59%)", "https://detail.1688.com/offer/1026037079482.html",
         "河南易麦 ¥2.99 / 沧州刷美高配 ¥6.15", "https://detail.1688.com/offer/892547135609.html",
         None, "美妆", 0.215, 89000, 159000, 1, 2, 3.70, 45, 220, 300,
         "海绵头化妆遮瑕刷套装", "金属/塑料柄+聚氨酯海绵头，纯白牌无标", "✅ 白牌普货(核对无LOGO)",
         [
             ("🏆 按图首选", "广州妆彩贸易有限公司", "¥3.70/套", "45g · 2件起批", "已售600+ · 回头率59%", "https://detail.1688.com/offer/1026037079482.html", "金属灰管+大斜角+小子弹头海绵纯白牌无标同模"),
             ("备选走量", "河南易麦电子科技有限公司", "¥2.99/套", "40g · 1件起批", "销量1.0万+ · 回头率55%", "https://detail.1688.com/offer/892547135609.html", "纯白牌低价走量塑料管款"),
             ("沧州高配", "沧州刷美化妆用具有限公司", "¥6.15/套", "50g · 1件起批", "回头率64%", "https://detail.1688.com/offer/1086174274217.html", "沧州化妆刷源头厂精工金属柄版"),
         ]),

        ("m", 8, "🔥 #9\n[T2 S级]", "T2",
         "黑柄粉胶垫自锁假睫毛镊子\n(X型反夹+粉色收纳筒)",
         "【按图实价降56%！】黑柄+粉色硅胶防滑指垫X型自锁反夹镊子+配粉色收纳筒！下单选「带粉色收纳筒全套」(约¥1.31)，勿拍裸镊子。✅ 纯不锈钢极轻30g普货",
         "阳江超悦美容用具 ¥1.31/套 (8.5万+·回头62%)", "https://detail.1688.com/offer/670993625377.html",
         "阳江百剪坊 ¥1.25/套 (6.5万+·回头56%)", "https://detail.1688.com/offer/777507924171.html",
         None, "美妆", 0.215, 69000, 125000, 1, 2, 1.31, 30, 110, 300,
         "不锈钢假睫毛镊子", "不锈钢+粉色硅胶垫+塑料筒，无胶水", "✅ 普货直发",
         [
             ("🏆 按图首选", "阳江市江城区超悦美容用具制品厂", "¥1.31/套 (含粉收纳筒)", "30g · 1件起批", "销量8.5万+ · 回头率62%", "https://detail.1688.com/offer/670993625377.html", "主图即为黑柄粉胶防滑垫+粉色收纳筒100%同模"),
             ("备选源厂", "阳江市百剪坊美容工具有限公司", "¥1.25/套", "30g · 2件起批", "销量6.5万+ · 回头率56%", "https://detail.1688.com/offer/777507924171.html", "阳江源头厂同模"),
             ("走量备选", "阳江市美尚美五金制品有限公司", "¥1.25 (新人¥0.31)", "30g · 1件起批", "销量10万+ · 回头率52%", "https://detail.1688.com/offer/635773172018.html", "大货压价备选"),
         ]),

        ("m", 6, "🔥 #10\n[T2 S级]", "T2",
         "广角无边框太阳花睫毛夹\n(黑/粉剪刀柄+透明盒+替换垫)",
         "【按图实价降59%！】黑/粉塑料剪刀环柄+底部防滑条无边框广角睫毛夹（配透明盒+替换胶垫）。⚠️严禁印Ukiss品牌标，拿纯白牌防侵权！✅ 纯白牌普货",
         "阳江建洋五金厂 ¥1.45/个 (10万+·回头71%!)", "https://detail.1688.com/offer/750675608689.html",
         "阳江柏拉图(含盒+垫) ¥2.00 (1.1万+·回头55%)", "https://detail.1688.com/offer/686371146196.html",
         None, "美妆", 0.215, 69000, 125000, 1, 2, 1.45, 45, 260, 300,
         "不锈钢广角睫毛夹", "碳钢+ABS剪刀柄+硅胶垫，中性白牌", "✅ 白牌普货(核对无LOGO)",
         [
             ("🏆 按图首选", "阳江市建洋五金制品厂", "¥1.45/个", "45g · 3件起批", "销量10万+ · 回头率71%!", "https://detail.1688.com/offer/750675608689.html", "阳江71%高回头大厂，纯白牌黑/粉无边框广角同模"),
             ("盒装全套", "阳江市江城区柏拉图美容工具制品厂", "¥2.00/套 (含盒+替换垫)", "50g · 1件起批", "销量1.1万+ · 回头率55%", "https://detail.1688.com/offer/686371146196.html", "主图即黑/粉剪刀柄+透明盒+替换垫全套"),
         ]),

        ("m", 7, "🔥 #11\n[T2 S级]", "T2",
         "烟熏灰秒贴无尘仓28°防窥膜\n(1框+1~2片 · 必须去酒精包!)",
         "【按图实价降至¥2.80！】烟熏灰椭圆拉条无尘仓+28°防窥钢化膜(1框1片¥2.80 / 1框2片约¥4.30)。⚠️【铁律】必须备注厂家拿掉酒精湿巾包，只留纯干除尘贴，100% 0液体！型号60% 13-16PM + 40% 11-14",
         "深圳华庭11年厂 ¥2.80/套 (10万+·回头47%)", "https://detail.1688.com/offer/678784782732.html",
         "深圳恒聚华 ¥2.30-2.89 / 宝美2片装 ¥4.30", "https://detail.1688.com/offer/1001891003210.html",
         None, "3C", 0.19, 89000, 159000, 1, 2, 2.80, 85, 340, 250,
         "手机钢化玻璃保护膜(无液)", "钢化玻璃+ABS无尘框，已去除酒精湿巾", "⚠️ 确认0酒精包即普货",
         [
             ("🏆 按图首选", "深圳市华庭科技有限公司 (11年老厂)", "¥2.80/套 (1框1片防窥)", "85g · 2件起批", "销量10万+ · 回头率47%", "https://detail.1688.com/offer/678784782732.html", "烟熏灰拉条秒贴无尘仓+28°防窥膜100%同模，备注去酒精湿巾"),
             ("备选爆款", "深圳市恒聚华科技有限公司", "¥2.30 – ¥2.89/套", "85g · 1件起批", "销量6.7万+ · 回头率52%", "https://detail.1688.com/offer/925813386015.html", "同款烟熏灰无尘定位框防窥膜"),
             ("1框2片高配", "深圳市福田区宝美数码经营部", "¥4.30/套", "95g · 1件起批", "回头率65%", "https://detail.1688.com/offer/1001891003210.html", "高配防窥无尘仓套装"),
         ]),

        # --- T3 第二梯队 jackcao V3现货 3款 ---
        ("m", 23, "🚀 #12\n[T3 V3现货]", "T3",
         "300只大袋抽取弹力PE保鲜套\n(Net-Hi-Do 300C 同款 · 实价纠偏!)",
         "【重大实价纠偏！】1688上¥0.77-1.50是100只引流价，真实300只大袋抽取装约 ¥5.40/袋(合¥1.80/100只)！⚠️因此越南售价务必定 69K-79K₫(与jackcao 75.9K一致)，不要卖39K-49K！压实装箱省方数！✅ 纯PE普货",
         "义乌羡勇贸易 ¥5.40/300只大袋 (300C实价)", "https://detail.1688.com/offer/1051964036162.html",
         "义乌淑梦 ¥1.50(100只) / 虹舟 ¥0.77 (10万+)", "https://detail.1688.com/offer/949787250951.html",
         "主推 300只大袋 75,000₫\n2袋600只 139,000₫\n(严禁低于65K卖!)", "厨房", 0.19, 75000, 139000, 1, 2, 5.40, 150, 950, 200,
         "食品级PE松紧保鲜套", "PE塑料薄膜+松紧口，普通塑料袋", "✅ 普货(压实装箱省方数)",
         [
             ("🏆 300只实价", "义乌市羡勇贸易商行", "¥5.40/袋 (真实300只大袋抽取装)", "150g · 1件起批", "绿/黄立式底部抽取300C同款", "https://detail.1688.com/offer/1051964036162.html", "真实300只装实价，下单勿错拍100只引流SKU"),
             ("100只大货厂", "义乌市淑梦日用品厂", "¥1.50/包起 (核实300只档)", "100只/包 · 1件起批", "销量10万+ · 回头率37%", "https://detail.1688.com/offer/949787250951.html", "同款黄绿挂袋抽取式源头厂"),
             ("低价备选", "义乌市虹舟日用百货商行", "¥0.77起 (基础包)", "1件起批", "销量10万+ · 回头率42%", "https://detail.1688.com/offer/934122289718.html", "大货询300只阶梯价备选"),
         ]),

        ("m", 14, "🚀 #13\n[T3 V3现货]", "T3",
         "5包500只厨房水槽过滤网袋\n(绿白100只/包 · 规格实价纠偏!)",
         "【重大规格+实价纠偏！】越南图明确为【500只 = 5包×100只】绿白包装，源头厂100只/包实价 ¥0.95 → 5包500只=¥4.75！⚠️售价建议卖 5包500只 69K₫(或3包300只 45K₫)，卖43K发500只利润太薄！✅ 纯涤纶普货",
         "诸城梵浚日用 ¥0.95/100只 (5包=¥4.75·回头65%)", "https://detail.1688.com/offer/863146816972.html",
         "潍坊朵优多 ¥1.00/包 (回头90%!) / 尚小佳 ¥0.82", "https://detail.1688.com/offer/677467715912.html",
         "主推 5包500只 69,000₫\n3包300只 45,000₫\n(原43K发500只太薄!)", "厨房", 0.19, 69000, 125000, 1, 2, 4.75, 160, 560, 200,
         "厨房水槽涤纶过滤网袋", "涤纶/氨纶编织网袋，纯日用百货", "✅ 普货直发",
         [
             ("🏆 按图首选", "诸城梵浚日用品有限公司", "¥0.95/包 (100只/包 → 5包¥4.75)", "32g/包 · 2件起批", "销量10万+ · 回头率65%", "https://detail.1688.com/offer/863146816972.html", "绿白100只装外袋与越南原图100%一致"),
             ("90%超高回头", "潍坊朵优多日用品有限公司", "¥1.00/包 (200包起)", "32g/包 · 200件起批", "销量10万+ · 回头率90%!", "https://detail.1688.com/offer/677467715912.html", "90%回头率超级大货源头厂"),
             ("低价大货", "文安县尚小佳塑料制品有限公司", "¥0.82/包 (5包仅¥4.10)", "200件起批", "销量5.8万+ · 回头率44%", "https://detail.1688.com/offer/797664170584.html", "大货压价优选"),
         ]),

        ("m", 22, "🚀 #14\n[T3 V3现货]", "T3",
         "金属夹条斜角硬毛缝隙清洁刷\n(10支一组 · 仅¥1.20/组!)",
         "【按图实价降52%！】黑色弧形长柄(方挂孔)+银色金属夹条+斜角硬毛刷，单支仅 ¥0.12 → 10支一组才 ¥1.20（原估¥2.50！）累计36.6万单大扫除绝对刚需！✅ 纯PP尼龙普货",
         "义乌定旺百货 ¥0.12/支 (10支=¥1.20·回头60%)", "https://detail.1688.com/offer/948284639889.html",
         "义乌华速 ¥0.06/支 (10万+·回头56%)", "https://detail.1688.com/offer/738363784529.html",
         None, "厨房", 0.19, 51000, 89000, 1, 2, 1.20, 150, 780, 250,
         "塑料缝隙清洁硬毛刷", "PP塑料柄+铁片+尼龙刷毛", "✅ 普货直发",
         [
             ("🏆 按图首选", "义乌市定旺日用百货有限公司", "¥0.12/支 (10支组=¥1.20)", "15g/支 · 1件起批", "销量10万+ · 回头率60%", "https://detail.1688.com/offer/948284639889.html", "黑柄方挂孔+金属夹条+斜角硬毛100%同模"),
             ("极低价大厂", "义乌市华速日用品有限公司", "¥0.06/支 (10支=¥0.60)", "15g/支 · 1件起批", "销量10万+ · 回头率56%", "https://detail.1688.com/offer/738363784529.html", "极致低价同模大厂"),
         ]),

        # --- T4 第三梯队 蓝海补充 5款 ---
        ("m", 12, "💎 #15\n[T4蓝海]", "T4",
         "丝绒记忆棉无热睡眠卷发棒4件套\n(发棒+2大肠圈+抓夹)",
         "【已补齐真实厂链】丝绒面料按扣款 ¥5.80（海绵经济款 ¥2.80）。要求工厂抽扁OPP紧缩打包防大抛！✅ 纯布艺海绵无电普货",
         "义乌清洛饰品 ¥5.80/套 (韩国绒·回头61%)", "https://detail.1688.com/offer/1053881836631.html",
         "汕头礼仪之邦 ¥2.80 (4件套·回头63%)", "https://detail.1688.com/offer/693495298602.html",
         None, "美发", 0.215, 89000, 159000, 1, 2, 5.80, 100, 1100, 150,
         "布艺海绵无热卷发棒套装", "丝绒布+海绵芯+塑料抓夹，无电", "✅ 普货(偏抛·压缩打包)",
         [
             ("🏆 丝绒首选", "义乌市清洛饰品有限公司", "¥5.80/套", "100g · 1件起批", "回头率61%", "https://detail.1688.com/offer/1053881836631.html", "韩国绒丝绒按扣无热卷发棒套装"),
             ("性价比4件套", "汕头市礼仪之邦电子商务有限公司", "¥2.80/套", "85g · 1件起批", "销量6,400+ · 回头率63%", "https://detail.1688.com/offer/693495298602.html", "含发棒+大肠圈+抓夹完整4件套"),
             ("缎面高配", "佛山市卓韵饰品有限公司", "¥6.20/套", "100g · 1件起批", "回头率62%", "https://detail.1688.com/offer/1088294602937.html", "高端缎面4件套备选"),
         ]),

        ("m", 9, "💎 #16\n[T4蓝海]", "T4",
         "8件套不锈钢粉刺针黑头夹盒装\n(铁盒/PU盒 · 严禁带酒精棉!)",
         "【实价降50%+！】阳江源头大厂实价 ¥1.65～¥3.42(精装盒)，利润暴涨！⚠️【铁律】下单必须备注去掉酒精棉片，只发纯金属8件套+盒子，100% 0液体！✅ 纯五金重货",
         "阳江卓杰五金 ¥1.65/套 (10万+·回头70%!)", "https://detail.1688.com/offer/669784178125.html",
         "阳江鑫辉盒装 ¥3.42 / 连盈8件套 ¥2.27", "https://detail.1688.com/offer/615839886509.html",
         None, "美妆", 0.215, 89000, 159000, 1, 2, 2.27, 110, 280, 150,
         "不锈钢美容去黑头工具盒", "304不锈钢+收纳盒，已去除酒精棉", "⚠️ 确认0酒精棉即普货",
         [
             ("🏆 70%回头大厂", "阳江市卓杰五金制品有限公司", "¥1.65/套起", "100g · 1件起批", "销量10万+ · 回头率70%!", "https://detail.1688.com/offer/669784178125.html", "阳江超级大厂，选8件套去酒精棉"),
             ("标准8件套", "阳江市江城区连盈工贸有限公司", "¥2.27/套 (8件套)", "110g · 2件起批", "销量10万+ · 回头率54%", "https://detail.1688.com/offer/992592656286.html", "标准8件套弯尖斜头细胞夹+粉刺针，无酒精棉"),
             ("精装盒高配", "阳江市江城区鑫辉美容工艺制品厂", "¥3.42/盒", "115g · 1件起批", "销量4,000+ · 回头率60%", "https://detail.1688.com/offer/615839886509.html", "高端盒装8件套"),
         ]),

        ("m", 13, "💎 #17\n[T4蓝海]", "T4",
         "24针银纤维皇冠电竞游戏指套\n(2铁盒4对装 · 黑底金纹)",
         "【按图100%同模！】袖口三角皇冠标黑底金/银纹指套+滑盖小铁盒！注意：盒装实价约¥2.50/盒(2铁盒=¥5.00)；若配简装/OPP袋1对仅¥0.30！✅ 40g极轻纯织物普货",
         "深圳壹客9年厂 ¥2.50/盒 (2盒=¥5.00·6.9万+)", "https://detail.1688.com/offer/737624526242.html",
         "深圳圣丽达 ¥2.50 (10万+) / 陆佳壹 ¥3.00", "https://detail.1688.com/offer/700227677917.html",
         "主推 2铁盒4对 69,000₫\n1铁盒2对 45,000₫\n(盒装建议定69K保利!)", "3C", 0.19, 69000, 119000, 1, 2, 5.00, 45, 160, 150,
         "针织防汗游戏手指套", "银纤维尼龙针织布+马口铁盒", "✅ 普货直发",
         [
             ("🏆 按图首选", "深圳市壹客电子科技有限公司 (9年厂)", "¥2.50/盒 (2盒=¥5.00; 简装¥0.30)", "45g · 2件起批", "销量6.9万+ · 回头率54%", "https://detail.1688.com/offer/737624526242.html", "三角皇冠袖口标黑底金/银纹指套+铁盒100%同模"),
             ("备选10万+", "深圳市圣丽达科技有限公司", "¥2.50/盒", "45g · 1件起批", "销量10万+ · 回头率53%", "https://detail.1688.com/offer/700227677917.html", "同模盒装24针银纤维指套"),
             ("简装极低价", "深圳市陆佳壹科技有限公司 (8年厂)", "¥0.28/只 (简装) / ¥3.00 (盒装)", "2件起批", "销量10万+ · 回头率62%", "https://detail.1688.com/offer/614120665452.html", "简装引流或盒装双选择"),
         ]),

        ("m", 19, "💎 #18\n[T4蓝海]", "T4",
         "30个装磨砂方贴304不锈钢挂钩\n(可旋转圆珠钩 · 仅¥1.20/30个!)",
         "【重大降本·红区变暴利！】磨砂半透明圆角方贴+304圆珠尾端可旋转挂钩，义乌源头厂实价仅 ¥0.04/个 → 30个装才 ¥1.20（原估¥3.60！）保本ROI暴降至 1.77！✅ 优质重货压抛神器",
         "义乌栋芃进出口 ¥0.03/个 (30个≈¥1.20·10万+)", "https://detail.1688.com/offer/893947514937.html",
         "义乌鹿鑫 ¥0.05/个 (10万+) / 徐凌 ¥0.04", "https://detail.1688.com/offer/964498108991.html",
         None, "家居", 0.19, 59000, 99000, 1, 2, 1.20, 135, 380, 200,
         "PVC不锈钢粘胶墙壁挂钩", "PVC透明贴+304不锈钢钩，无液", "✅ 普货直发(优质重货)",
         [
             ("🏆 按图首选", "义乌市栋芃进出口有限公司", "¥0.03–0.04/个 (30个≈¥1.20)", "135g/30个 · 1件起批", "销量10万+ · 回头率55%", "https://detail.1688.com/offer/893947514937.html", "磨砂方贴+圆珠尾端304可旋转挂钩100%同模"),
             ("备选源厂", "义乌市鹿鑫日用品厂", "¥0.05/个 (30个=¥1.50)", "135g/30个 · 1件起批", "销量10万+ · 回头率52%", "https://detail.1688.com/offer/964498108991.html", "主图同模源头工厂"),
         ]),

        ("m", 10, "💎 #19\n[T4蓝海]", "T4",
         "3个装卡通防水EVA带提手马桶垫\n(小狗/布朗熊印花 · 仅¥2.25/3个!)",
         "【按图实价降46%！】樱桃小狗/布朗熊印花+右下侧小提手防水EVA马桶垫，义乌坐便套榜第2名实价仅 ¥0.75/个 → 3个装仅 ¥2.25（原估¥4.20！）平铺叠压装箱控方数！✅ 纯EVA普货",
         "义乌荙铠家居 ¥0.68-0.75/个 (3个≈¥2.25·榜2!)", "https://detail.1688.com/offer/971304468598.html",
         "丽水禾物加厚高配 ¥2.20/个 (超厂·回头73%!)", "https://detail.1688.com/offer/718668299486.html",
         None, "卫浴", 0.19, 65903, 119000, 1, 2, 2.25, 120, 1250, 150,
         "EVA防水马桶坐便垫", "EVA发泡材质+静电底膜，纯日用", "✅ 普货(偏抛·叠压打包)",
         [
             ("🏆 榜单第2", "义乌市荙铠家居用品有限公司", "¥0.68–0.75/个 (3个≈¥2.25)", "120g/3个 · 1件起批", "坐便套榜第2 · 10万+ · 回头率63%", "https://detail.1688.com/offer/971304468598.html", "卡通印花+右下造型小提手防水EVA 100%同模"),
             ("加厚超厂", "丽水禾物文化创意有限公司", "¥2.20/个", "150g/3个 · 2件起批", "超级工厂 · 4.0万+ · 回头率73%!", "https://detail.1688.com/offer/718668299486.html", "高品质加厚原图版备选"),
         ]),

        # --- T5 顺车赠品/补仓 ---
        ("custom_puff", 0, "🎁 #20\n[T5赠品钩子]", "T5",
         "亲水性迷你拇指遮瑕粉扑\n(散装大货仅¥0.16/只!)",
         "【实价仅¥0.16/只！】1,000只货款才 ¥160（总重仅4kg）！不单独烧广告，专门做全店美妆「买2送2赠品」或绑进#4 PU涂抹器加价+16K₫！✅ 极轻纯百货普货",
         "义乌诺妆美妆 ¥0.16/只 (10万+·回头76%!)", "https://detail.1688.com/offer/827412394847.html",
         "胶州曼姿 ¥0.18/只 (回头71%) / 欧丽睿 ¥0.08", "https://detail.1688.com/offer/830535149912.html",
         "不单卖引流！\n绑#4加价 +16,000₫\n或美妆区买2送2赠品", "美妆", 0.215, 85000, 85000, 3, 3, 0.16, 4, 22, 1000,
         "迷你海绵粉扑(美妆配件)", "聚氨酯软海绵+丝带，无液无标", "✅ 普货直发(极轻)",
         [
             ("🏆 76%回头大厂", "义乌市诺妆化妆用具有限公司", "¥0.16/只 (1,000只=¥160)", "4g/只 · 3件起批", "销量10万+ · 回头率76%!", "https://detail.1688.com/offer/827412394847.html", "极高回头率亲水性水滴迷你拇指粉扑"),
             ("备选源厂", "胶州市曼姿美妆用具厂", "¥0.18/只", "4g/只 · 2件起批", "销量10万+ · 回头率71%", "https://detail.1688.com/offer/830535149912.html", "青岛美妆粉扑源头厂"),
             ("极限低价", "东阳市欧丽睿化妆用具有限公司", "¥0.08/只 (限时价)", "4g/只 · 1件起批", "销量10万+ · 回头率55%", "https://detail.1688.com/offer/864158263238.html", "散装赠品极限压价备选"),
         ]),

        ("custom_cloth", 0, "♻️ #21\n[T5老品补仓]", "T5",
         "【老品顺车补仓】银丝洗碗巾\n(20×20cm双层包边 · 主卖20/50片)",
         "老店已跑通单日92单+刚上线10条1:10零佣金裂变爆片！按您原厂实价 ¥0.04/片顺车补 10,000片（货款仅¥400），主推20片(35K)/50片(69K)！✅ 高密度重货压抛神器",
         "老板现有原厂直翻 ¥0.04/片 (实盘确认)", f"https://s.1688.com/selloffer/offer_search.htm?keywords={quote('银丝洗碗抹布 20x20双层包边 源头厂')}",
         "（直接向老供应商加单 10,000 片）", "",
         "主推 20片 35,000₫\n50片家庭装 69,000₫\n(10片19.9K仅作引流)", "家居", 0.19, 35000, 69000, 20, 50, 0.04, 8, 28, 10000,
         "金属丝网格厨房洗碗布", "涤纶+镀铝丝编织抹布，压缩打捆", "✅ 普货直发(优质重货)",
         [
             ("🏆 老板原厂", "现有合作工厂直接翻单", "¥0.04/片 (实盘确认)", "8g/片 · 10,000片", "高密度重货压抛神器", f"https://s.1688.com/selloffer/offer_search.htm?keywords={quote('银丝洗碗抹布 20x20双层包边 源头厂')}", "主卖20片(35K)/50片(69K)高客单装"),
         ]),
    ]

    wb = openpyxl.Workbook()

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
    # Sheet 1: 首批21品采购总表（含图+真链+达人投流实盘净利）
    # =====================================================================
    ws1 = wb.active
    ws1.title = "首批21品采购总表（含图+链接）"
    ws1.views.sheetView[0].showGridLines = True

    ws1.merge_cells("A1:X1")
    ws1["A1"] = "🏆 越南平阳仓首批全 21 品采购执行总表【1688按图搜款100%对齐实价版】（义乌→胡志明实盘物流 × 7%广告佣投流ROI 3~4）"
    ws1["A1"].font = font_title
    ws1["A1"].fill = fill_title
    ws1["A1"].alignment = align_l
    ws1.row_dimensions[1].height = 34

    ws1.merge_cells("A2:X2")
    ws1["A2"] = (
        "核验说明：全部20款新品均经 1688 以图搜款(air.1688.com)肉眼对齐越南在售实拍模具，100% 为真实 detail.1688.com 厂链！已纠偏 #02/#03/#06/#07/#12/#13 模具与实价 · "
        "义乌→胡志明实盘（重货 ¥4.2/kg | 抛货 ¥780/方 | 4方内派送 +¥100）· 汇率 3,930₫ · 改 N 列数量全表实时重算！"
    )
    ws1["A2"].font = font_sub
    ws1["A2"].fill = fill_sub
    ws1["A2"].alignment = align_l
    ws1.row_dimensions[2].height = 24

    headers_s1 = [
        ("A", 11, "优先级\n& 梯队"),
        ("B", 23, "TikTok 在售主图"),
        ("C", 24, "商品名称 & 批次"),
        ("D", 35, "采购模具、规格纠偏与避坑铁律\n(含货代老王物流合规提醒)"),
        ("E", 28, "1688 按图搜款首选真链\n(直接点击下单)"),
        ("F", 26, "1688 按图搜款备选真链\n(比价/备货)"),
        ("G", 19, "TikTok 越南在售对标\n(点击看原链接)"),
        ("H", 18, "FastMoss 数据详情\n(销量/ROAS复盘)"),
        ("I", 25, "TikTok 爆款视频 #1\n(高播放/高ROAS)"),
        ("J", 25, "TikTok 爆款视频 #2\n(拆镜灌入urls.txt)"),
        ("K", 23, "越南主力售价 & SKU"),
        ("L", 10, "1688图搜\n实价(¥)"),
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
    s2_all_rows = []
    selected_master_names = set()

    for idx, spec in enumerate(items_spec):
        row = 4 + idx
        (src, srow, prio, tier, name, rule,
         p1688_t, p1688_u, b1688_t, b1688_u,
         sku_ov, cat_lbl, cat_fee, p1, p2, u1, u2,
         cost_rmb, wg, vcm3, qty,
         customs_name, mat_note, fwd_flag,
         s2_list) = spec

        ws1.row_dimensions[row].height = 134
        img_data = None

        if src == "t6":
            ltk = get_cell_link(ws_t6, srow, 7)
            lfm = get_cell_link(ws_t6, srow, 8)
            lv1 = get_cell_link(ws_t6, srow, 9)
            lv2 = get_cell_link(ws_t6, srow, 10)
            sku_txt = sku_ov or str(ws_t6.cell(srow, 11).value or "")
            perf_txt = str(ws_t6.cell(srow, 20).value or "")
            img_data = t6_imgs.get(srow)
        elif src == "m":
            raw_name = str(ws_m.cell(srow, 4).value or "")
            selected_master_names.add(raw_name.split("\n")[0].strip())
            ltk = get_cell_link(ws_m, srow, 8)
            lfm = get_cell_link(ws_m, srow, 9)
            lv1 = get_cell_link(ws_m, srow, 10)
            lv2 = get_cell_link(ws_m, srow, 11)
            sku_txt = sku_ov or str(ws_m.cell(srow, 12).value or "")
            perf_txt = str(ws_m.cell(srow, 21).value or "")
            img_data = m_imgs.get(srow)
        elif src == "custom_puff":
            ltk = ("（配合#4 PU扑/修眉刀做满赠或加价购）", "")
            lfm = ("FastMoss 越南美妆搜 bông mút mini", "https://www.fastmoss.com/zh/media-source/video?region=VN")
            lv1 = ("【用法A】绑#4 PU扑+3只拇指扑卖85K₫", "")
            lv2 = ("【用法B】全店满59K送2只拉转化20%+", "")
            sku_txt = sku_ov
            perf_txt = "单只仅¥0.16/4g极轻！\n1,000只货+运仅 ¥177\n拉高全店转化与客单"
        else:
            ltk = ("Kim Cát 在售老爆品\nID: 8299097486", "https://shop.tiktok.com/view/product/1738679748299097486?region=VN")
            lfm = ("FastMoss 详情\n(097486)", "https://www.fastmoss.com/zh/e-commerce/detail/1738679748299097486")
            lv1 = ("【刚上线】10条1:10零佣金爆片已传创意作品!", "")
            lv2 = ("已配Chị Lan锁脸AI首镜+小黄车贴片!", "")
            sku_txt = sku_ov
            perf_txt = "Kim Cát 实盘单日92单！\n压抛重+全店满减引流钩子"
            img_data = DISHCLOTH_IMG if os.path.exists(DISHCLOTH_IMG) else None

        short_nm = f"#{idx+1} {name.splitlines()[0]}"
        for s2_entry in s2_list:
            s2_all_rows.append((short_nm,) + s2_entry)

        if src == "custom_puff":
            roi_txt = f"{cat_lbl} {cat_fee*100:.1f}%+3K₫\n【赠品/加价配件】\n单只到仓仅 ¥0.18!"
            nat_txt = "满赠2只成本仅 ¥0.36\n绑#4加价+16K多赚¥3.5+"
            ads7_txt = "【不做单品投流】\n作为满赠钩子拉高\n主品 ROI +0.4~0.8!"
            self0_txt = "同左\n（极低成本拉高\n整单转化率）"
            ads7_font, ads7_fill = font_good, fill_green_soft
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

        ws1.cell(row, 2, "" if img_data else "（点击右侧1688真链看实拍图）").alignment = align_c
        ws1.cell(row, 2).font = Font(name="Microsoft YaHei", size=8.5, color="64748B")
        ws1.cell(row, 2).fill = PatternFill("solid", fgColor="FFFFFF")

        ws1.cell(row, 3, name).font = font_bold
        ws1.cell(row, 3).fill = base_fill
        ws1.cell(row, 3).alignment = align_l

        ws1.cell(row, 4, rule).font = font_warn if "⚠️" in rule else font_body
        ws1.cell(row, 4).fill = PatternFill("solid", fgColor="FEF2F2") if idx in (4, 11, 12) else base_fill
        ws1.cell(row, 4).alignment = align_l

        for col_i, (txt, url) in [(5, (p1688_t, p1688_u)), (6, (b1688_t, b1688_u)), (7, ltk), (8, lfm), (9, lv1), (10, lv2)]:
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

        ws1.cell(row, 15, f"=L{row}*N{row}").number_format = "¥#,##0"
        ws1.cell(row, 15).font = font_num
        ws1.cell(row, 15).fill = base_fill
        ws1.cell(row, 15).alignment = align_r

        ws1.cell(row, 16, f"=M{row}*N{row}/1000").number_format = "0.0"
        ws1.cell(row, 16).font = font_body
        ws1.cell(row, 16).fill = base_fill
        ws1.cell(row, 16).alignment = align_r

        ws1.cell(row, 17, f"={vcm3}*N{row}/1000000").number_format = "0.000"
        ws1.cell(row, 17).font = font_body
        ws1.cell(row, 17).fill = base_fill
        ws1.cell(row, 17).alignment = align_r

        ws1.cell(row, 18, f"=MAX(P{row}*{RATE_KG},Q{row}*{RATE_CBM})").number_format = "¥#,##0"
        ws1.cell(row, 18).font = font_num
        ws1.cell(row, 18).fill = base_fill
        ws1.cell(row, 18).alignment = align_r

        ws1.cell(row, 19, f"=O{row}+R{row}").number_format = "¥#,##0"
        ws1.cell(row, 19).font = Font(name="Microsoft YaHei", size=10, bold=True, color="0F766E")
        ws1.cell(row, 19).fill = base_fill
        ws1.cell(row, 19).alignment = align_r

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
         "🎯【精兵聚焦版】仅发 T1(6品) + T2(S级5品) + T3(jackcao 3品) + T5(粉扑+洗碗巾) = 16 品（先省下 T4 蓝海5品）",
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
    # Sheet 2: CFO 全模式利润表 (按图搜款新实价重算!)
    # =====================================================================
    ws_pnl = wb.create_sheet("CFO全模式利润表(ROI3~4压力测试)")
    ws_pnl.views.sheetView[0].showGridLines = True

    ws_pnl.merge_cells("A1:Z1")
    ws_pnl["A1"] = "💰 CFO 全模式实盘净利压力测试表【1688图搜新实价版】（逐分扣除：货本 + 头程 + 包材 + 平台扣点 + 3K处理费 + 佣金 + 投流费）"
    ws_pnl["A1"].font = font_title
    ws_pnl["A1"].fill = fill_title
    ws_pnl["A1"].alignment = align_l
    ws_pnl.row_dimensions[1].height = 32

    ws_pnl.merge_cells("A2:Z2")
    ws_pnl["A2"] = (
        "【官方扣佣铁律】① 达人自然出单：扣标准佣金 15%（0 广告费）；② 达人视频投 GMV Max：设「7% 店铺广告佣金」则单独扣 7%（绝不与 15% 叠加成 22%！）+ 广告费；"
        "③ 若未设广告佣金则被扣全额 15% + 广告费；④ 自产 4080 视频投流：0% 达人佣金！蓝底参数可随时改，全表实时重算！"
    )
    ws_pnl["A2"].font = font_sub
    ws_pnl["A2"].fill = fill_sub
    ws_pnl["A2"].alignment = align_l
    ws_pnl.row_dimensions[2].height = 24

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

    ws_pnl.row_dimensions[4].height = 24
    groups = [
        ("A4:L4", "📦 单笔订单硬成本全拆解（1688图搜新实价货本 + 头程 + 包材 + 平台扣点 + 3,000₫ 订单处理费）", fill_hdr),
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
        c_start = openpyxl.utils.column_index_from_string(rng.split(":")[0].rstrip("0123456789"))
        c_end = openpyxl.utils.column_index_from_string(rng.split(":")[1].rstrip("0123456789"))
        for ci in range(c_start, c_end + 1):
            ws_pnl.cell(4, ci).fill = fl_g
            ws_pnl.cell(4, ci).border = border_cell

    pnl_headers = [
        ("A", 23, "商品名称"),
        ("B", 14, "主销 SKU"),
        ("C", 11, "售价\n(₫)"),
        ("D", 7, "含件数"),
        ("E", 8.5, "1688图搜\n单价(¥)"),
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

    pnl_rows = [
        ("#1 浴室玻璃水垢魔力擦", "1块装 (引流)", 39000, 1, 0.32, 0.19, 30, 140),
        ("#1 浴室玻璃水垢魔力擦", "2块装 (主推Combo)", 69000, 2, 0.32, 0.19, 30, 140),
        ("#2 金属头100W智能断电线", "USB-C 1m", 58900, 1, 3.20, 0.19, 45, 115),
        ("#2 金属头100W智能断电线", "C-C 100W 1.5m", 69000, 1, 3.20, 0.19, 45, 115),
        ("#3 透明壳红圈防臭地漏芯", "1套装", 43500, 1, 1.75, 0.19, 65, 200),
        ("#3 透明壳红圈防臭地漏芯", "2套装 (主推Combo)", 77000, 2, 1.75, 0.19, 65, 200),
        ("#4 卡通笑脸PU防水涂抹扑", "1个装 (主卖)", 69000, 1, 2.40, 0.215, 40, 220),
        ("#4 卡通笑脸PU防水涂抹扑", "3色套装 (暴利)", 155000, 3, 2.40, 0.215, 40, 220),
        ("#5 80g花瓣盖固体香薰膏", "买2送2 (4盒装)", 99000, 4, 0.85, 0.19, 100, 280),
        ("#6 茶色分层高颅顶魔力梳", "单把装 (图搜暴降!)", 49000, 1, 0.98, 0.215, 75, 520),
        ("#6 茶色分层高颅顶魔力梳", "2把装 (暴利Combo)", 89000, 2, 0.98, 0.215, 75, 520),
        ("#7 宽口一体不锈钢削皮刀", "1支装 (¥0.38印钞机!)", 90000, 1, 0.38, 0.19, 85, 280),
        ("#8 双头海绵遮瑕刷+4替换头", "1套 (去标白牌)", 89000, 1, 3.70, 0.215, 45, 220),
        ("#9 黑柄粉垫自锁假睫毛镊子", "1套 (含粉筒)", 69000, 1, 1.31, 0.215, 30, 110),
        ("#10 广角无边框太阳花睫毛夹", "1个 (去标白牌)", 69000, 1, 1.45, 0.215, 45, 260),
        ("#11 烟熏灰无尘仓28°防窥膜", "1框1片 (0液体)", 89000, 1, 2.80, 0.19, 85, 340),
        ("#12 300只抽取弹力保鲜套", "1袋300只 (调价75K!)", 75000, 1, 5.40, 0.19, 150, 950),
        ("#13 5包500只水槽过滤网袋", "5包500只 (调价69K!)", 69000, 1, 4.75, 0.19, 160, 560),
        ("#14 金属夹条斜角缝隙清洁刷", "10支装 (仅¥1.20!)", 51000, 1, 1.20, 0.19, 150, 780),
        ("#15 丝绒无热睡眠卷发棒4件套", "1套 (偏抛·走自然)", 89000, 1, 5.80, 0.215, 100, 1100),
        ("#16 8件套不锈钢粉刺针盒装", "1盒 (去酒精棉)", 89000, 1, 2.27, 0.215, 110, 280),
        ("#17 24针银纤维电竞游戏指套", "2铁盒4对 (调价69K)", 69000, 1, 5.00, 0.19, 45, 160),
        ("#18 30个装磨砂方贴304挂钩", "30个装 (仅¥1.20!)", 59000, 1, 1.20, 0.19, 135, 380),
        ("#19 3个装卡通EVA马桶坐便垫", "3个装 (仅¥2.25!)", 65903, 1, 2.25, 0.19, 120, 1250),
        ("#21 【老品补仓】银丝洗碗巾", "20片装 (主推)", 35000, 20, 0.04, 0.19, 8, 28),
        ("#21 【老品补仓】银丝洗碗巾", "50片家庭装 (高利)", 69000, 50, 0.04, 0.19, 8, 28),
    ]

    for idx_p, (p_nm, sku_lbl, price_v, units_n, u_cost, c_fee, wg_u, vcm3_u) in enumerate(pnl_rows):
        rp = 6 + idx_p
        ws_pnl.row_dimensions[rp].height = 24
        bf = row_even_fill if idx_p % 2 == 0 else row_odd_fill
        m_chk = calc_all_modes(price_v, u_cost, wg_u, vcm3_u, c_fee, units_n)

        ws_pnl.cell(rp, 1, p_nm).font = font_bold
        ws_pnl.cell(rp, 1).alignment = align_l
        ws_pnl.cell(rp, 2, sku_lbl).font = font_body
        ws_pnl.cell(rp, 2).alignment = align_l
        ws_pnl.cell(rp, 3, price_v).number_format = "#,##0"
        ws_pnl.cell(rp, 3).font = font_num
        ws_pnl.cell(rp, 3).alignment = align_r
        ws_pnl.cell(rp, 4, units_n).number_format = "#,##0"
        ws_pnl.cell(rp, 4).alignment = align_c
        ws_pnl.cell(rp, 5, u_cost).number_format = "0.00"
        ws_pnl.cell(rp, 5).alignment = align_r
        ws_pnl.cell(rp, 6, c_fee).number_format = "0.0%"
        ws_pnl.cell(rp, 6).alignment = align_c

        ws_pnl.cell(rp, 7, f"=D{rp}*E{rp}*$B$3").number_format = "#,##0"
        ws_pnl.cell(rp, 8, f"=MAX({wg_u}/1000*D{rp}*$D$3,{vcm3_u}/1000000*D{rp}*$F$3)*$B$3").number_format = "#,##0"
        ws_pnl.cell(rp, 9, "=$H$3").number_format = "#,##0"
        ws_pnl.cell(rp, 10, f"=C{rp}*F{rp}+$J$3").number_format = "#,##0"
        ws_pnl.cell(rp, 11, f"=C{rp}-G{rp}-H{rp}-I{rp}-J{rp}").number_format = "#,##0"
        ws_pnl.cell(rp, 12, f"=K{rp}/C{rp}").number_format = "0.0%"

        ws_pnl.cell(rp, 13, f"=(K{rp}-C{rp}*$L$3)/$B$3").number_format = "¥#,##0.00"
        ws_pnl.cell(rp, 14, f"=(K{rp}-C{rp}*$L$3)/C{rp}").number_format = "0.0%"

        ws_pnl.cell(rp, 15, f"=IF(K{rp}-C{rp}*$N$3>0, C{rp}/(K{rp}-C{rp}*$N$3), 99)").number_format = "0.00"
        ws_pnl.cell(rp, 16, f"=(K{rp}-C{rp}*$N$3-C{rp}/$P$3)/$B$3").number_format = "¥#,##0.00"
        ws_pnl.cell(rp, 17, f"=(K{rp}-C{rp}*$N$3-C{rp}/$P$3)/C{rp}").number_format = "0.0%"
        ws_pnl.cell(rp, 18, f"=(K{rp}-C{rp}*$N$3-C{rp}/$R$3)/$B$3").number_format = "¥#,##0.00"
        ws_pnl.cell(rp, 19, f"=(K{rp}-C{rp}*$N$3-C{rp}/$R$3)/C{rp}").number_format = "0.0%"

        ws_pnl.cell(rp, 20, f"=IF(K{rp}-C{rp}*$L$3>0, C{rp}/(K{rp}-C{rp}*$L$3), 99)").number_format = "0.00"
        ws_pnl.cell(rp, 21, f"=(K{rp}-C{rp}*$L$3-C{rp}/$P$3)/$B$3").number_format = "¥#,##0.00"
        ws_pnl.cell(rp, 22, f"=(K{rp}-C{rp}*$L$3-C{rp}/$R$3)/$B$3").number_format = "¥#,##0.00"

        ws_pnl.cell(rp, 23, f"=IF(K{rp}>0, C{rp}/K{rp}, 99)").number_format = "0.00"
        ws_pnl.cell(rp, 24, f"=(K{rp}-C{rp}/$P$3)/$B$3").number_format = "¥#,##0.00"
        ws_pnl.cell(rp, 25, f"=(K{rp}-C{rp}/$R$3)/$B$3").number_format = "¥#,##0.00"

        ws_pnl.cell(rp, 26, f"=(K{rp}-C{rp}*($L$3+$N$3)-C{rp}/$P$3)/$B$3").number_format = "¥#,##0.00"

        for ci in range(1, 27):
            cell = ws_pnl.cell(rp, ci)
            cell.border = border_cell
            if ci >= 7:
                cell.alignment = align_r
                cell.font = font_body
            cell.fill = bf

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

    r_avg = 6 + len(pnl_rows)
    ws_pnl.row_dimensions[r_avg].height = 28
    ws_pnl.merge_cells(f"A{r_avg}:K{r_avg}")
    ws_pnl[f"A{r_avg}"] = "📊 全场 26 个主销 SKU 平均值对比（1688按图搜款真实进价版 · 全部为 Excel 动态活公式）"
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
    # Sheet 3: 全部1688按图搜款源头链接明细（100% 真实 detail.1688.com 链接！）
    # =====================================================================
    ws2 = wb.create_sheet("全部1688源头链接明细")
    s2_headers = [
        ("A", 30, "所属爆品"),
        ("B", 15, "推荐级别"),
        ("C", 28, "1688 源头工厂/供应商"),
        ("D", 28, "1688 按图搜款实价"),
        ("E", 18, "实重 / 起批量"),
        ("F", 28, "销量 / 回头率 / 资质"),
        ("G", 50, "1688 直达链接（全部为真商品页！）"),
        ("H", 44, "按图搜款外观模具核对说明"),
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

    for r2_i, row_vals in enumerate(s2_all_rows, start=2):
        for ci, v in enumerate(row_vals, 1):
            c = ws2.cell(r2_i, ci, v)
            c.border = border_cell
            c.fill = row_even_fill if r2_i % 2 == 0 else row_odd_fill
            c.alignment = align_l
            if ci == 7 and str(v).startswith("http"):
                c.hyperlink = str(v)
                c.font = font_link
            else:
                c.font = font_bold if ci in (1, 2) else font_body
        ws2.row_dimensions[r2_i].height = 25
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
        ("#5 80g 固体香薰膏 (香茅驱蚊新爆款)",
         "https://www.fastmoss.com/zh/e-commerce/detail/1734692768729564890",
         "https://www.tiktok.com/@taphoabanhi/video/7715690689723485458",
         "140万播放 · 广告投流主爆",
         "【选品官#58实测】买2送2超高性价比开箱 + 卧室/衣柜/卫生间一罐通杀除臭"),
        ("#5 80g 固体香薰膏 (香茅驱蚊新爆款)",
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

        ws4.cell(r4, 6, f"={s1_ref}!N{sr1}").number_format = "#,##0"
        ws4.cell(r4, 6).alignment = align_r
        ws4.cell(r4, 6).font = font_num
        ws4.cell(r4, 7, f"={s1_ref}!P{sr1}").number_format = "0.0"
        ws4.cell(r4, 7).alignment = align_r
        ws4.cell(r4, 7).font = font_num
        ws4.cell(r4, 8, f"={s1_ref}!Q{sr1}").number_format = "0.000"
        ws4.cell(r4, 8).alignment = align_r
        ws4.cell(r4, 8).font = font_num
        ws4.cell(r4, 9, f"=MAX(1,ROUNDUP(H{r4}/0.12,0))").number_format = "0"
        ws4.cell(r4, 9).alignment = align_c
        ws4.cell(r4, 9).font = font_body
        ws4.cell(r4, 10, f'=IF(G{r4}*{RATE_KG}>=H{r4}*{RATE_CBM},"重货(¥4.2/kg)","抛货(¥780/方)")').alignment = align_c
        ws4.cell(r4, 10).font = font_body
        ws4.cell(r4, 11, rec["fwd_flag"]).alignment = align_l
        ws4.cell(r4, 11).font = font_warn if "⚠️" in rec["fwd_flag"] else font_good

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
    print(f"Sheet1: rows={ws1.max_row}, imgs={len(ws1._images)} | Sheet2(CFO): rows={ws_pnl.max_row} | Sheet3(1688): rows={ws2.max_row} | Sheet4(TikTok): rows={ws3.max_row}")


if __name__ == "__main__":
    build_excel()
