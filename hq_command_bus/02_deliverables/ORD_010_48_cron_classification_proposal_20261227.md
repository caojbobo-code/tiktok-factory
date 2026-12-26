# ORD_20261226_010 第 ⑦ 项：48 个定时任务「保留 / 降频 / 停用」分类建议清单

> **工单编号**：`ORD_20261226_010` 第 ⑦ 项（原截止 `12-29 20:00 UTC+7`，提前梳理供老板与 `node_hq` 拍板）  
> **数据来源**：`config/wf0_cron_ledger.json` 全部 **48 项**登记任务 + `workflows/wf0_7x24_keepawake_watchdog.py` 现行排期表  
> **声明**：**本表仅列建议，尚未改动任何现行定时任务开关或频率，待老板最终拍板后执行！**

---

## 一、总览汇总

| 建议分类 | 任务数 | 核心原则 |
|---|---:|---|
| **🟢 保留（Keep）** | **13 项** | 直接守住现金流、客服评分、C 店安全巡检、Zalo 私域转化与每日真盘账本（且给客服/止损最高 9222 浏览器锁优先级） |
| **🟡 降频（Downgrade Frequency）** | **16 项** | 仍有业务价值但当前跑得太密、反复抢占浏览器锁或触发达人过度邀约/风控，建议降低波次频率 |
| **🔴 停用（Pause / Retire）** | **19 项** | 已被 V2 视频产线取代的旧 4080/旧切片任务、赛马旧榜、已弃用别名或高噪声重复任务 |
| **合计** | **48 项** | 完整覆盖 `config/wf0_cron_ledger.json` 全部 48 项 |

---

## 二、逐项 48 任务明细分类建议表

### 🟢 A. 建议保留（13 项 · 核心底盘）

| # | 任务 ID | 现行频率 (VN) | 对应脚本 | 保留理由 |
|---:|---|---|---|---|
| 1 | `wf28_cs_guard` | 5 次/天 (`09:25–21:25`) | `wf28_compliant_cs_and_review_guard.py` | 守住买家 12h 响应率与店铺客服评分（当前 3.1/83.3%，建议升 9222 最高锁优先级） |
| 2 | `wf12_roi_read` | 3 次/天 (`10:05/15:05/20:05`) | `wf12_gmvmax_tuner.py --read` | 纯只读抓取 GMV Max 实盘花销/ROI/余额，供止损报警依据 |
| 3 | `wf13_daily_pnl` | 1 次/天 (`08:30`) | `wf13_daily_pnl.py` | 闭日真盘 P&L（已加 `validate_pnl_sanity` 防错硬闸） |
| 4 | `wf_c_ops_patrol_2x` | 2 次/天 (`09:40/19:40`) | `wf_c_shop_ops_guard.py --mode patrol` | C 店客服/待审免样提醒（老板手审）/50% 促销巡检，严格 0 碰广告户 |
| 5 | `wf_c_a_outreach_4x` | 4 次/天 (`09:50/12:50/15:50/18:50`) | `wf_c_shop_ops_guard.py --mode outreach-wave` | C 店稳步清 A 店达人表格额度（已加 30 天单人去重硬闸，0 碰 A 店后台与 C 店广告户） |
| 6 | `wf31_zalo_add_batch` | 6 波/天 (`09:00–19:30`, 5人/波) | `wf31_zalo_web_koc_cs.py --add-batch` | 走独立端口 9225，不抢 9222/9223，稳步沉淀自有 KOC 私域（日 20–25 人） |
| 7 | `wf6_aff_inbox` | 2 次/天 (`11:00/16:00`) | `wf6_affiliate_inbox_and_followup.py` | 及时回复联盟站内达人私信并承接 Zalo/合作意向 |
| 8 | `wf6d_video_harvest` | 2 次/天 (`11:30/19:30`) | `wf6d_creator_video_tracker.py` | 追踪已合作达人交片与出单转化 |
| 9 | `wf3h_b_monday_lv58_sniper` | 每周一 `09:15`（1次/周） | `wf3h_b_nosample_daily_wave.py --monday-lv58-sniper` | 精准把每周 650 个 Lv.5–8 黄金额度用在 A 店/对标达人池（已加 30 天去重） |
| 10 | `wf3h_b_zombie_cleaner` | 2 次/天 (`07:50/18:10`) | `wf3h_b_zombie_plan_cleaner.py` | 防止 B 店活跃邀约计划顶满 1,000 上限卡死新计划 |
| 11 | `wf9i_rolling_flash_72h` | 1 次/天 (`14:50`) | `wf9i_rolling_flash_deal.py` | 维系 50% 划线价与滚动秒杀转换栈不掉线 |
| 12 | `wf27_video_asset_backfill` | 1 次/天 (`20:00`) | `wf27_video_asset_iteration_engine.py --pull-live` | 每日回填在投视频真实花销/订单/ROI 漏斗（V2 赛马复盘必备数据源） |
| 13 | `wf19f_b_weak_video_cull` | 1 次/天 (`20:30`) | `wf19f_b_shop_weak_video_culler.py` | 剔除连续 0 单低效自产视频（保护 Codex 与 C 店；建议后续改先报警/按批审） |

---

### 🟡 B. 建议降频（16 项 · 减锁冲突 & 减无效广撒网）

| # | 任务 ID | 现行频率 | 建议降频方案 | 降频理由 |
|---:|---|---|---|---|
| 14 | `wf19d_boost_guard` | 每 2 小时 (`09:50–21:50`, 7次/天) | **降为 2 次/天 (`11:50/19:50`)** | 原 7 次/天抢占 9222 锁，影响 `wf28` 客服响应 |
| 15 | `wf3h_b_nosample_15_7` | 每小时 (`08:30–19:30`, 12波/天) | **降为 4 波/天 (`09:30/12:30/15:30/18:30`)** | 减少无差别广撒网与 9223 滑块风控，已叠加 30 天去重闸门 |
| 16 | `wf3f_affiliate_zalo` | 4 次/天 (`09:35/12:35/15:35/18:35`) | **降为 2 次/天 (`10:35/16:35`)** | 足够喂饱 Zalo 日加 25 人候选池，降低 9223 达人详情页访问频率防风控 |
| 17 | `wf_rsi_triage_3h` | 每 3 小时 (8次/天) | **降为 2 次/天 (`09:15/21:15`)** | 故障已改遇错当场自愈，无需每 3 小时高频汇总 |
| 18 | `wf22b_fastmoss_w1` | 每天 `09:15` | **保留波次 1**（与 w2–w5 合并减为 2 波/天） | FastMoss 5 波/天频繁切 9222 抢客服锁，降为早晚 2 波足矣 |
| 19 | `wf22b_fastmoss_w2` | 每天 `11:15` | **降频合并（停波次 2）** | 同上，释放白天 9222 锁给客服与广告监控 |
| 20 | `wf22b_fastmoss_w3` | 每天 `13:15` | **降频合并（停波次 3）** | 同上 |
| 21 | `wf22b_fastmoss_w4` | 每天 `15:15` | **保留波次 4（改作下午波）** | 与早波配合构成 2 波/天蓝海巡检 |
| 22 | `wf22b_fastmoss_w5` | 每天 `17:15` | **降频合并（停波次 5）** | 同上 |
| 23 | `wf22b_fastmoss_summary` | 每天 `18:45` | **降为每周 3 次（一/三/五）** | 汇总频次匹配实际测品上新节奏 |
| 24 | `wf22_scout` | 5 次/天 (`09:45–17:45`) | **降为 1 次/天 (`10:45`)** | 独立站选品池无需每天扫 5 次 |
| 25 | `wf22_daily_excel` | 1 次/天 (`18:30`) | **降为每周 2 次（二/五）** | 减少重复生成大 Excel 文件 |
| 26 | `wf_d_shop_daily5_home` | 1 次/天 (`09:20`) | **降为每周 2–3 次（按 D 店实测消化节奏）** | 避免测品堆积未消化 |
| 27 | `wf3b_jackcao` | 2 次/天 (`10:00/16:00`) | **降为 1 次/天 (`10:00`)** | D 店当前测品池较小，1 次/天足够 |
| 28 | `wf9g_pc_matrix_audit` | 1 次/天 (`10:00`) | **降为每周 2 次（一/四）** | 商品卡结构不天天变，每周审 2 次即可 |
| 29 | `wf3d_creator_assets` | 1 次/天 (`15:00`) | **降为每周 2 次（二/五）** | 达人资产归档表无需每日全量导出 |

---

### 🔴 C. 建议停用 / 归档（19 项 · 已被 V2 取代或暂停/冗余）

| # | 任务 ID | 当前状态 | 停用理由 |
|---:|---|---|---|
| 30 | `wf17b_daily_video_rd` | 已由 `legacy_video_pipeline_paused.flag` 暂停 | **旧视频盲产线**，已由 `video_factory_v2` 全面替代，建议永久停用 |
| 31 | `wf_c_shop_video_vault` | 已由 `legacy_video_pipeline_paused.flag` 暂停 | **旧 C 店盲产线**，已由 `video_factory_v2` 替代，建议永久停用 |
| 32 | `wf17c_codex_lane_daily` | 已由 `legacy_video_pipeline_paused.flag` 暂停 | 旧 A/B 赛马通道，建议永久停用 |
| 33 | `wf27c_nightly_4080_vlm` | 已由 `legacy_video_pipeline_paused.flag` 暂停 | **旧本地 4080 VLM 终判任务**（已证实错品放行率 85.6%），永久停用 |
| 34 | `wf27c_nightly_4080_report` | 每日 `03:15`（依赖已停的 4080 VLM） | 对应上游已停，空转报告，建议停用 |
| 35 | `wf24b_multiregion_shots` | 已由 `legacy_video_pipeline_paused.flag` 暂停 | 已重构为 V2 Inbox 模式，改为由 V2 每日封面预筛流程显式按需调度，停旧盲跑 cron |
| 36 | `wf24c_deep_discover` | 已由 `legacy_video_pipeline_paused.flag` 暂停 | 改按 V2 缺口按需补池，不停留在 WF0 盲跑 |
| 37 | `wf24d_500_raw_factory` | 已由 `legacy_video_pipeline_paused.flag` 暂停 | 旧 500 条盲抓工厂，已被 V2「200封面→50下载→视觉Agent」飞轮替代，停用 |
| 38 | `wf27b_multicat_virals` | 每日 `19:30` | 跨类目泛抓素材，分散精力且不服务当前 4 主力品，建议暂停 |
| 39 | `wf27d_7d_horse_race` | 每日 `20:15` | 旧 A/B 赛马看板（对应通道已停），建议停用 |
| 40 | `wf3h_b_boost_n8_am` | 每日 `09:05`（+200人） | `#N8` 未到仓且 0 寄样广撒网效率低，合并回 `wf3h_b_nosample_15_7` 降频轮转 |
| 41 | `wf3h_b_boost_06_pm` | 每日 `14:05`（+200人） | 同上，停用独立加餐波次，减轻 9223 滑块风险 |
| 42 | `wf3h_b_boost_eve` | 每日 `19:50`（+200人） | 同上，停用独立晚间加餐波次 |
| 43 | `wf6c_sample_review` | 已由 `B_SAMPLES_ENABLED_FLAG` 暂停 | B 店欠款/免样暂停中；未来重启也必须走新人工审批名单（`ORD_20261227_001`） |
| 44 | `wf31b_vip9_fulfill` | 已由 `B_SAMPLES_ENABLED_FLAG` 暂停 | 旧 9 人 VIP 履约任务，已过期停用 |
| 45 | `wf31d_tiktok_im_bridge` | 每 30 分钟（48次/天！） | **最高频抢 9222 锁大户**，IM 已有 `wf6_aff_inbox` 兜底，建议立即停用 |
| 46 | `wf3g_vip_repeat_binder` | 每日 `15:05` | 自动群发旧 IM，易与 30 天去重及人工复盘冲突，建议暂停改为名单审批制 |
| 47 | `wf3e_fastmoss_creators` | 每日 `15:15` | FastMoss 泛拉达人，当前优先消化 A 店表格 + 60 人精准寄样名单，先暂停 |
| 48 | `wf_c_a_outreach_3x` | 历史遗留键（已被 `wf_c_a_outreach_4x` 取代） | `wf0_cron_ledger.json` 中的旧别名残键，清理归档即可 |

---

> **落地节奏建议**：若老板批准本表，系统 9222/9223 浏览器锁日调用次数可一次性**下降约 68%**，把 `wf28` 客服与 `wf12` 广告监控的锁等待超时基本归零。**未获批准前不改任何定时配置。**
