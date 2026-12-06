# TikTok Shop 越南本土店 · 标准爆品上架与主图/详情页模板 (V1.0)

> 本模板由 **Antigravity 总调度** 制定。**ChatGPT / Codex** 负责按本模板生成每个爆品的完整标准化交付包（文案 + SKU + 详情页 + 5张主图方案/出图）；**GrokBot #1（已登录 `Kim Cát Tâm Điện` 网页后台）** 拿到目录后，零脑补直接照单对齐价格、传图建草稿/上架。

---

## 一、标准交付目录结构（每品独立目录）
路径：`d:\tk视频工作站\tri_agent_hub\shared_files\ready_to_upload\<sku_slug>\`
- `listing.json` — 给 GrokBot 直接读取填表的机器可读 JSON（字段见第五节）
- `images/main_01_hook.png` ~ `main_05_trust.png` — 5 张差异化 1000×1000 主图（1:1 比例，≤2MB）
- `detail_copy_vi.txt` — 完整越南语详情页纯文本（直接整段复制到后台商品描述框）

---

## 二、5 张主图标准结构（防同图判重 + 高点击率）
| 图序 | 角色定位 | 构图与越南语卖点大字规范（严格避开标杆原图构图/底色） |
|---|---|---|
| **主图 1（首图钩子）** | 3 秒抢点击 | 清爽莫兰迪/淡紫或浅灰渐变底 + 产品核心形态斜角特写 + 左上角越南语核心利益点徽章（≤6词，如 `SIÊU GỌN · TẢN NHIỆT`）+ 右下角主推套装角标（如 `COMBO 2 CÁI`） |
| **主图 2（痛点对比）** | 前后反差 | 左/右或上/下分屏对比（`TRƯỚC / SAU`）：旧痛点灰暗场景 vs 用本品后干净利落效果，一眼看懂为什么买 |
| **主图 3（规格组合）** | 拉高客单 | 把 1 件装 / 2 件装 / 多件组合并排展示，突出多件装省钱徽章（`COMBO TIẾT KIỆM`），引导买家不买最便宜单件 |
| **主图 4（核心细节）** | 材质与尺寸 | 放大展示核心做工（防滑硅胶/不锈钢刃口/USB接口/自锁卡扣）+ 清晰厘米尺寸标注，降低“与描述不符”退货风险 |
| **主图 5（场景+信任）** | 促单临门一脚 | 真实居家/办公/美妆使用场景 + 底部 3 个信任图标：`GIAO NHANH 24H`（24h闪电发）/ `ĐÓNG GÓI KỸ`（防损包装）/ `ĐỔI TRẢ DỄ DÀNG`（无忧售后） |

---

## 三、越南语 SEO 标题与详情页 5 段式规范
1. **标题长度**：`70 ~ 105` 字符，结构 = `[核心类目大词] + [核心差异卖点] + [使用场景] + [规格/组合词]`，**绝不照抄标杆店原句**，**严禁出现 `100% / vĩnh viễn / tốt nhất / số 1 / trị bệnh / TikTok`** 等平台违禁词。
2. **详情页 5 段结构（`detail_copy_vi.txt`）**：
   - 第 1 段：`✨ ĐIỂM NỔI BẬT`（5 条核心痛点解决卖点，每条 ≤ 25 词）
   - 第 2 段：`📦 PHÂN LOẠI SẢN PHẨM`（逐个写清每个 SKU 含几件/什么颜色，彻底杜绝发错/误解差评）
   - 第 3 段：`📏 THÔNG SỐ KỸ THUẬT`（材质、尺寸、重量、适用场景）
   - 第 4 段：`💡 HƯỚNG DẪN SỬ DỤNG`（2~3 步简单用法）
   - 第 5 段：`🛡️ CAM KẾT CỦA SHOP KIM CÁT TÂM ĐIỆN`（24h 越南本土仓发出、开箱视频包赔）

---

## 四、SKU 规格与价格对齐原则
- **必须有 3 层价格梯度**：
  1. `引流单件款`：严格对齐标杆 `Gió Mát` 促销价（抢点击与自然流）；
  2. `利润主推组合款`（2件/双色/中包）：略低于单件×2，引导提高客单价（AOV 冲 30k–55k₫）；
  3. `高客单囤货装`（如适用）：供老客与组合凑单。
- **联盟佣金标准**：公开佣金 `13.5% ~ 15%`（对齐标杆），店铺广告佣金 `5%`，先建 **草稿 (`Draft`)**，确认越南仓现货到齐后一键上架。

---

## 五、`listing.json` 标准字段（供 GrokBot 直接读取执行）
```json
{
  "sku_slug": "laptop_stand_mini",
  "name_zh": "迷你折叠笔记本支架(1对)",
  "benchmark_product_id": "1736384311671555227",
  "category_hint_vi": "Phụ kiện máy tính / Giá đỡ laptop",
  "title_vi": "...",
  "description_vi": "...",
  "weight_g": 65,
  "dimensions_cm": {"l": 10, "w": 6, "h": 2},
  "commission_open_pct": 15.0,
  "commission_shop_ads_pct": 5.0,
  "publish_mode": "draft_until_stock_confirmed",
  "skus": [
    {"sku_code": "KC-LS-AG1", "variant_vi": "1 Đôi Màu Bạc", "promo_price_vnd": 24900, "retail_price_vnd": 34900, "init_stock": 0}
  ],
  "image_briefs": [
    {"file": "images/main_01_hook.png", "overlay_vi": "...", "prompt_en": "..."}
  ]
}
```
