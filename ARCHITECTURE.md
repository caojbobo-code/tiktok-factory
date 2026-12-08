# TK 视频工作站 · 项目架构与模块总览 (`ARCHITECTURE.md`)

本仓库支撑两家 TikTok Shop 越南店铺的全自动运营：
- **本地平阳仓主力店**：`Kim Cát Tâm Điện`（`shop_id=7494953502464379278`，Chrome CDP `9223` / `9222`）
- **跨境零备货测品店**：`jackcao`（`shop_id=7494941859874899251`，Chrome CDP `9224`，仅限 `家居用品` 类目）

## 一、核心服务与端口

| 服务 | 入口 | 端口 | 职责 |
| :--- | :--- | :--- | :--- |
| **总控与协作看板 (Unified UI)** | `tri_agent_hub/hub_web.py` + `index.html` | `127.0.0.1:8799` | 六大面板统一入口（驾驶舱 / 视频工厂直播间 / 店铺运营 / 达人中心 / 选品池 / 审批中心）+ 三方 AI 协作 MCP |
| **视频引擎后端** | `web/app.py` | `127.0.0.1:8788` | SKU 配置、素材管理、本地剪辑与 ComfyUI 触发（仅绑定本机） |
| **本地 ComfyUI RTX 4080** | `D:\ComfyUI_4080` | `127.0.0.1:8188` | Wan2.1-VACE AI 原创首镜生成（¥0 算力） |
| **7×24 看门狗** | `workflows/wf0_7x24_keepawake_watchdog.py` | Task Scheduler | 防休眠、服务保活、孤儿 Chrome 抢锁自愈、磁盘自动清理 |

## 二、工作流索引 (`workflows/`)

| 模块 | 职责 | 核心状态/产出文件 |
| :--- | :--- | :--- |
| `wf0_7x24_keepawake_watchdog.py` | 7×24 保活 + 孤儿 Chrome 自愈 + 磁盘定时清道夫 | `config/wf0_watchdog_state.json` |
| `wf1_benchmark_listing_studio.py` | 对标主图/详情页 V3 视觉工坊 | `tri_agent_hub/shared_files/ready_to_upload/` |
| `wf2_auto_listing_uploader.py` | 本土店自动上架 | `config/auto_listing_ledger.json` |
| `wf3_auto_affiliate_outreach.py` | 7×24 单品独立达人建联（CDP 9223） | `config/outreach_ledger.json` |
| `wf4_24h_video_factory_loop.py` | 4080 零空转混剪流水线（目标 500 条/SKU） | `config/wf4_factory_loop_state.json` |
| `wf5_auto_creative_uploader.py` | 零弹窗直传 `创意作品`（CDP 9222） | `config/wf5_uploader_state.json` |
| `wf6_affiliate_inbox_and_followup.py` | 达人私信分级回复 + 历史催拍 + 官方 5 天提醒 | `config/wf6_inbox_state.json` |
| `wf7_ai_hook_generator.py` | Wan2.1-VACE AI 原创首镜 + 视觉质检门禁 | `config/wf7_ai_hooks_last_run.json` |
| `wf8_marketing_campaigns_executor.py` | 平台大促（12.12/闪购）自动报名 | `config/wf8_campaigns_last_run.json` |
| `wf9_v3_listing_updater.py` | V3 品牌杂志图批量更新（本土/跨境通用） | `wf9_evidence/` |
| `wf10_auto_dispatch_patrol.py` | 三方 AI 空闲派单巡逻官 | `config/wf10_patrol_state.json` |
| `wf11_scout_excel_builder.py` | 多类目选品 Excel 构建与汇总总表 | `config/scout_12h_ledger.json` |
| `wf12_gmvmax_tuner.py` | 经护栏保护的 GMV Max 读/调 ROI 与日预算 | `config/ops_change_log.json` |
| `wf13_daily_pnl.py` + `profit_engine.py` | 保本 ROI 利润引擎 + 每日 P&L 损益早报 | `config/profit_targets.json`, `config/pnl_latest.json` |
| `wf14_affiliate_funnel_and_health.py` | 达人六层转化漏斗 + 履约/取消率/评分告警 | `config/affiliate_funnel_state.json`, `config/shop_health_alerts.json` |
| `wf14b_vn_customer_faq_helper.py` | 越南语买家 FAQ 智能分拣与草拟回复 | `config/vn_cs_faq.json` |
| `wf15_product_scoring_and_funnel.py` | 六维选品评分卡 + jackcao 5 天测品晋级 + 供应商库 | `config/product_pool_scored.json`, `config/jackcao_test_funnel.json`, `config/suppliers_db.json` |
| `guardrails.py` | 资金/改价/下架安全护栏 + 审批中心队列 | `config/guardrails.json`, `config/approvals_pending.json` |
| `tt_seller_sdk.py` | 统一 TikTok 后台浏览器 SDK（弹窗/Shadow DOM/行点击） | 公共库 |
| `disk_janitor.py` | 四层自动磁盘清道夫 | `config/disk_janitor_state.json` |

## 三、视频与视觉引擎 (`engine/`)

- **采源与切片**：`00_fetch_sources.py`、`00_import_fastmoss.py`、`01_ingest_and_cut.py`、`01d_ai_smart_slicer.py`
- **多框架混剪与审计**：`02_mix_and_render.py`、`frameworks_library.py`、`07_output_auditor_agent.py`
- **数据回流、查重与爆款裂变**：`08_creative_feedback_optimizer.py`、`08b_video_dedup_and_fission.py`
- **V3 品牌杂志主图/详情页/SKU 工坊**：`06c_v3_magazine_composer.py`、`06d_v3_core3_generator.py`、`06e_v3_jackcao_wave1_generator.py`

## 四、自动化测试 (`tests/`)

- `tests/test_profit_engine.py`：保本 ROI 与毛利公式校验
- `tests/test_video_dedup_and_feedback.py`：感知哈希查重、爆款裂变、节日模板、框架权重淘汰
- `tests/test_funnel_and_health.py`：达人漏斗、申样推荐、履约告警、越语 FAQ
- `tests/test_product_scoring.py`：六维选品评分卡与 5 天测品晋级状态机
