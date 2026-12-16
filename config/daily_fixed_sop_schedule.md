# 每日固定自动化 SOP 总控时间表（Kim Cát Tâm Điện · 越南时间 UTC+7）

> 所有确定性流水线均由 `workflows/wf0_7x24_keepawake_watchdog.py` 在本地 **0-Token** 自动准点执行，并由 3 个轻量 LLM 巡检定时任务负责异常兜底与老板早/晚报。

## 一、7×24 常驻 4 大守护线程（掉线 60 秒自愈 · 0 重启）
| 守护模块 | 脚本 | 端口 | 核心职责 |
|---|---|---|---|
| **总控自愈看门狗** | `wf0_7x24_keepawake_watchdog.py` | — | 防休眠、监控 6 端口/4 Chrome 窗口、按表触发全部每日定时任务 |
| **零寄样高佣建联** | `wf3_auto_affiliate_outreach.py` | CDP 9223 | 老 4 品关闭免费样 + `7%` 广告佣金（魔力擦开免费样），日发 2,000+ 邀约 |
| **Zalo 5秒秒回客服** | `wf31_zalo_web_koc_cs.py` | CDP 9225 | 每 5 秒监听、自动清卡死筛选、20 轮上下文精准回复 + 自动发 5 品实拍海报 |
| **三方 Hub 巡检** | `wf10_auto_dispatch_patrol.py` | `:8799` | 协作任务自动分拣与看板同步 |

## 二、每日固定时间表（越南时间 UTC+7 / 北京时间 = VN + 1h）
| 越南时间 | 北京时间 | 任务 ID | 脚本 | 固定产出 / 考核标准 |
|---|---|---|---|---|
| **每 30 分钟 (`:00/:30`)** | 每 30 分钟 | `wf19d_boost_guard` | `wf19d_creator_boost_guard.py` | 本土店A铁律：真达人探索完成即关 + `40K 0单` 秒杀 + `≥2单ROI≥2.0` 毕业 |
| **每 30 分钟 (`:10/:40`)** | 每 30 分钟 | `wf31b_vip9_fulfill` | `wf31b_vip9_fulfillment.py` | Zalo 报出 `@ID` 达人自动核验履约 VIP 9% |
| **每 30 分钟 (`:20/:50`)** | 每 30 分钟 | `wf31d_tiktok_im_bridge` | `wf31d_tiktok_im_bridge.py` | Zalo 已联达人自动补发 TikTok 站内私信闭环 |
| **每 2 小时 (`:20`)** | 每 2 小时 | `wf28_cs_guard` | `wf28_compliant_cs_and_review_guard.py` | 买家站内客服 + 1-3星差评合规公开回复 |
| **每 3 小时 (`:30`)** | 每 3 小时 | `wf12_roi_read` | `wf12_gmvmax_tuner.py --read` | 全量 13+ 计划余额与 ROI 巡检（余额 <500K₫ 强告警） |
| **08:30** | 09:30 | `wf13_daily_pnl` | `wf13_daily_pnl.py` | 前日全成本真净利（含平台费/货本/佣金/精确广告费）→ **09:40 CST 老板早报** |
| **09:00 / 12:00 / 15:25** | 10:00 / 13:00 / 16:25 | `wf6c_sample_review` | `wf6c_auto_sample_approver.py` | 免费寄样 V3 严审（硬帽 `≤5单/天`、锁死 5 在途品） |
| **09:30 / 11:30 / 14:00 / 16:30 / 19:30** | 10:30–20:30 | `wf31_zalo_add_batch` | `wf31_zalo_web_koc_cs.py --add-batch` | 分散 5 波加高 GMV 达人 Zalo（`25人/天` 防封节奏） |
| **09:45 / 11:45 / 13:45 / 15:45 / 17:45** | 10:45–18:45 | `wf22_scout` | `wf22_standalone_cod_scout.py` | 5 波轮换蓝海词深挖独立站爆品 + 每日自动生成带算账拍板 `.xlsx` |
| **10:00** | 11:00 | `wf9g_pc_matrix_audit` | `wf9g_pc_matrix_gmvmax_auditor.py` | 纯商品卡 7 链 72h 赛马巡检与冷启卡量诊断 |
| **10:00 / 16:00** | 11:00 / 17:00 | `wf3b_jackcao` | `wf3b_jackcao_outreach.py` | 跨境店 `jackcao` 自动建联（CDP 9224） |
| **10:30 / 14:30** | 11:30 / 15:30 | `wf17b_daily_video_rd` | `wf17b_balanced_5sku_factory.py` | 5 品 0% 佣金自产视频研发产线（质量优先 `≤4条/品/天`、`07b≥85分`、`WF5` 静默上传） |
| **11:00 / 16:00** | 12:00 / 17:00 | `wf6_aff_inbox` | `wf6_affiliate_inbox_and_followup.py` | TikTok 联盟收件箱分级回复 + 寄样 4 天催拍 |
| **11:30 / 19:30** | 12:30 / 20:30 | `wf6d_video_harvest` | `wf6d_creator_video_tracker.py` | 寄样达人交片收割 + 爆片发现 |
| **15:00** | 16:00 | `wf3d_creator_assets` | `wf3d_proven_creator_cross_invite.py` | 刷新老出单达人跨品复邀队列 + E 盘《全类目高销达人资产总表.xlsx》 |
| **15:15** | 16:15 | `wf3e_fastmoss_creators` | `wf3e_fastmoss_creator_asset_builder.py` | 采集 FastMoss 越南多类目高销/黑马达人入库 CRM 并刷新总表 Sheet 3 |
| **10:15 / 15:35 / 19:00** | 11:15–20:00 | `wf3f_affiliate_zalo` | `wf3f_affiliate_zalo_harvester.py` | 每日 3 波扫描后台 `达人详情` 蓝色 Zalo 图标，将高 GMV/明星达人 Zalo 号自动存库供 `WF31` 添加 |
| **18:30** | 19:30 | `wf22_daily_excel` | `wf22_standalone_cod_scout.py --export-excel` | 导出当日《每日蓝海找品日报_YYYYMMDD.xlsx》至共享目录与 E 盘 |
| **19:30** | 20:30 | `wf27b_multicat_virals` | `wf27b_multicat_viral_harvester.py` | 增补多品类与跨类目高 ROI 爆款原片至 E 盘 + FFmpeg 均镜与 6 帧拆解条 |
| **20:00** | 21:00 | `wf27_video_asset_backfill` | `wf27_video_asset_iteration_engine.py --pull-live` | 归档当日 S 级成片至 E 盘 + 回填 GMV Max 真实漏斗至《视频爆款复盘迭代总表.xlsx》（5-Sheet） |

## 三、永久资产沉淀目录（E 盘 882 GB）
- `E:\TK_Video_Asset_Center\01_Benchmark_Originals\` — 国内外分品类高 ROI 爆款原片库
- `E:\TK_Video_Asset_Center\02_Shot_Library\` — 分品类 × 5 槽位切片库
- `E:\TK_Video_Asset_Center\03_Rendered_Tests\` — 每日自产 S 级测试成片归档
- `E:\TK_Video_Asset_Center\04_Ledgers\视频爆款复盘迭代总表_latest.xlsx` — 视频测试 & 48h 实盘漏斗复盘总表
- `E:\TK_Video_Asset_Center\05_Creator_Assets\全类目高销达人资产总表_latest.xlsx` — 老达人跨品复邀 + 竞品高销 + FastMoss 达人资产总表
- `E:\TK_Video_Asset_Center\06_Daily_Scouting_Reports\每日蓝海找品日报_latest.xlsx` — 每日蓝海找品算账拍板 Excel
