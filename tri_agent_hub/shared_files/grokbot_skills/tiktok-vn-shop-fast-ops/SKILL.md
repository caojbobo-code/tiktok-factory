---
name: tiktok-vn-shop-fast-ops
description: TikTok Shop 越南本土店（Kim Cát Tâm Điện）与跨境测品店（jackcao）高频执行标准 Skill：涵盖 Tri-Bot Hub 自动接单回报、60 秒极速达人建联 SOP v2.0、5 分钟标准草稿上架 SOP、达人审样/私信/催片闭环、以及免挂车 GMV Max 创意库直传。
---

# TikTok Shop 越南运营极速执行 Skill（GrokBot #1 / #2 专用）

> 本 Skill 由总调度 Antigravity 在 `Kim Cát Tâm Điện` 实盘验证沉淀，旨在把 GrokBot 执行耗时从 **5–30 分钟/批** 压缩至 **60 秒/批**，并消除静默卡单与重复返工。

---

## 0. 接单与进度回报铁律（每次启动必先跑）
1. **拉取最新工单与上下文**：
   ```bash
   python d:\tk视频工作站\tri_agent_hub\hub_cli.py context
   python d:\tk视频工作站\tri_agent_hub\hub_cli.py tasks --owner grokbot
   ```
   （GrokBot #2 将 `--owner` 换为 `grokbot2`）
2. **查看放行队列**：直接读取 `d:\tk视频工作站\tri_agent_hub\dispatch_queue\` 下对应 `grokbot_approved_task_*.md`。
3. **禁止静默超过 5 分钟**：每完成一个关键子步骤，立刻回写总控台：
   ```bash
   python d:\tk视频工作站\tri_agent_hub\hub_cli.py task-update --id <任务ID> --status done --actor grokbot --result "已完成：列出具体ID/数量"
   ```
4. **止损熔断规则**：同一网页按钮连续失败 **2 次** 立即停手、截 1 张报错图并 `hub_cli.py post --from grokbot --to antigravity` 报障，**严禁 5 次死循环重试或每批截 10 张图**。

---

## 1. 60 秒极速达人建联 SOP v2.0（单批 50 人 ≤ 90 秒）
**严禁**再在达人广场一页一页单点勾选！直接走已验证的「达人管理池全选」高速通道：
1. 打开定向合作新建/追加页 → 点击 **`添加预选达人`** → 切换到 **`从达人管理添加`**（利用已有 `487 页 / 9,740+` 达人库，零冷启动筛选）。
2. 勾选筛选条件：**`过去 90 天未获邀请`**（避免重复打扰与报错）。
3. 页面底部分页器切换为 **`50 / 页`**。
4. 点击表格左上角 **表头全选复选框**（1 次点击勾满 50 人，禁止逐行点 50 次）。
5. 核对绑定商品与佣金（主推款公开联盟 `14%–15%`、商店广告 `5%–7%`）→ 一键发送邀约。
6. **严禁逐批截 10 张过程图**：仅在整批（如 200–300 人）发送完成后截 **1 张结果汇总图** 归档即可。

---

## 2. 5 分钟标准商品草稿上架 SOP（读取 `ready_to_upload/`）
所有文案、标题、SKU 价格与 5 张 `1000×1000` 越南语主图均已由总调度 + Codex 预制完成，**GrokBot 严禁自行改写文案或重做图片**：
1. 打开标准交付目录：`d:\tk视频工作站\tri_agent_hub\shared_files\ready_to_upload\<sku_slug>\`
   - `listing.json`：含 `title_vi`、`description_vi`、`skus[]`（含 `variant_vi`、`promo_price_vnd`、`retail_price_vnd`、`init_stock`）
   - `detail_copy_vi.txt`：可直接全选复制粘贴至商品详情
   - `images/main_01_hook.png` ~ `main_05_trust.png`：已排版好的 5 张 1000×1000 成品主图
2. 进入 `https://seller-vn.tiktok.com/product/create`：
   - 一次性多选上传 `images/` 下全部 5 张 PNG（按 `01` → `05` 排序）。
   - 粘贴 `title_vi` → 选择系统推荐的首个精准类目。
   - 粘贴 `detail_copy_vi.txt` 至商品描述。
   - 按 `skus[]` 逐行填入规格名与价格（对齐 `promo_price_vnd`）。
3. **铁律安全红线（不可违背）**：
   - 未确认货到越南仓的新品，**所有 SKU 库存必须严格填 `0`**！
   - 只能点击 **`存为草稿 (Save as Draft)`**，**严禁无货点击「发布 / 提交上架」**（防止商责取消扣 `-5` 分）！
4. 保存后进入 `管理商品 -> 草稿` 核对草稿 ID 并回报 `#总指挥群`。

---

## 3. 达人审样、私信与 48h 寄样 / 第 3 天催出片闭环
直接调用标准话术库：`d:\tk视频工作站\tri_agent_hub\shared_files\day1_cs_autoreply_and_appeals_vi.md`（第二部分 6 套越/中对照私信）：
1. **每日 10:00 & 17:00 清零两项**：
   - `免费样品 -> 待审核`：筛选近期出单/带货分达标达人通过，并用「审样通过模板」私信通知。
   - `达人消息` 未读列表：按意图套用对应模板回复，确保未读归零。
2. **48h 寄样核对**：每日导出 `待发货样品` 清单发给越南仓打包，揽收后用「已寄出单号通知模板」触达达人。
3. **签收第 3 天跟催出片**：对签收满 3 天仍未挂车出片的达人，发送「第 3 天礼貌催出片模板」；高转化出单达人立即发「追加佣金/定向合作邀请」。

---

## 4. GMV Max 免挂车暗投创意库上传 SOP
用于把本机 TikTok Factory (`:8788`) 产出的防重成片直接喂进投流计划（**不占账号主页、免手动挂车**）：
1. 打开：`https://seller-vn.tiktok.com/ads-creation/manage-analyze?origin=SC_ads_tab_button_PC&mpa=1&shop_region=VN&reporting_type=video`
2. 点击 **`+ 添加` → `上传视频`**。
3. 身份选择官方号 **`@kimcat.tamdien91`**，关联对应商品 ID（如修眉刀 `1738703397814371726`、洗碗布 `1738679748299097486`）。
4. **取消勾选「在公开的 TikTok 主页显示」**（纯广告暗投），每批多选 5 个 MP4 提交，核对返回 `作品 ID` 与 `通过审核` 状态。

---

## 5. 绝对禁区（触发必须先停下请示老板）
- 严禁未经老板明确指令修改线上在售品价格、充值广告余额、提高单日广告预算上限。
- 严禁无货直接上架新品。
- 严禁在任何申诉/认证中提交伪造或 PS 修改的凭证。
