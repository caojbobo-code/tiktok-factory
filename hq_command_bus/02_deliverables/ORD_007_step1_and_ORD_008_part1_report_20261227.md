# ORD_20261226_007 第一步 + ORD_20261226_008（①②⑥）12-27 交付报告

> **工单编号**：`ORD_20261226_007`（第一步：修采集死循环 + 进 V2 队列 + 实测分布）& `ORD_20261226_008`（①②⑥ 项）  
> **执行节点**：`node_exec`  
> **交付时间**：`2026-12-27 00:50 UTC+7`  
> **严格红线遵守**：`0` 上传、`0` 碰 C 店广告户、`0` 本地 4080 终判、`0` 绕过登录/验证码/限流、`0` 去水印、`0` 代发供应商消息。

---

## 一、`wf24b` + `wf24d` 改造与 WF0 零旧库写入核验（`007` 第一步 + `008` ①）

### 1.1 代码改造清单（全部对接 `video_factory_v2/pipeline_rules_v1.json` v1.1）

| 文件 | 改造项 | 验证结果 |
|---|---|---|
| `workflows/wf24b_multiregion_shot_harvester.py` | 1. 新增 `load_harvest_rules()` 读取 `pipeline_rules_v1.json` v1.1（`max_fail_per_candidate=2`、`fail_cooldown_days=7`、`switch_source_after_consecutive_fail=10`、`stop_on=["captcha","login","rate_limit"]`、`enable_youtube=true`、`enable_bilibili=true`、`no_watermark_removal=true`）。<br>2. **彻底终结下载死循环**：在 `wf24b_harvest_ledger.json` 持久化 `failed_candidates`（记录 `fail_count`、`last_reason`、`last_fail_at`、`cooldown_until_ts`、`platform`）；单条失败满 2 次自动进入 7 天冷静期跳过。<br>3. **下载前封面与元数据预筛（`_prefilter_cover`）**：下载大 MP4 前先校验 Meta CDN `oe=` 十六进制过期时间戳（过期即标 `meta_cdn_expired_oe` 跳过）与 `efg` 时长、SKU 负面标题词拦截（如 `#06` 拦截 `hair clip`/`kẹp phồng`），并拉取轻量化封面缩略图（YouTube 直链 / TikTok `tikwm` 轻量化元数据接口取真实封面 JPG+标题+时长）验清晰度与非黑屏。<br>4. **同源连败切换 + 遇阻即停零绕过**：跨平台轮询交错排程（`_interleave_by_platform`），单平台连败满 10 次触发 `switched_platforms` 自动切源；搜索或下载阶段一旦遇到 `captcha` / `login` / `rate_limit`（含 HTTP 412/429）立刻触发 `halted_platforms` 停该源且绝不绕过。<br>5. **默认 `v2_inbox=True`**：新下载原片全部写入 `E:\TK_Video_Factory_V2\01_raw_inbox\{sku}\`，逐条附带 `<id>.provenance.json`（含 `source_url`、`author`、`platform`、`title`、`cover_url`、`downloaded_at`、`duration_sec`、`visual_agent_status="PENDING_VISUAL_AGENT_REVIEW"`、`used_4080_vlm=false`），**彻底停止调用本地 4080 终判，绝不写入旧 `shot_bank/`**。 | `py_compile` 通过；`test_62` 实测覆盖失败冷却、Meta `oe` 过期、412 熔断、10 连败切源与 V2 队列落盘 |
| `workflows/wf24d_500_raw_video_factory.py` | 取消写死的 `skip_yt=True`、`skip_bili=True`，改为从 `wf24b.load_harvest_rules()` 动态读取 `enable_youtube`/`enable_bilibili`，并默认传入 `v2_inbox=True`。 | `test_62` 静态断言通过 |
| `workflows/wf0_7x24_keepawake_watchdog.py` | 核验全部定时任务：`config/legacy_video_pipeline_paused.flag` 生效中，已硬锁暂停全部 7 个旧视频/切片任务（`wf17b`、`wf_c_shop_video_vault`、`wf17c`、`wf24b`、`wf24c`、`wf24d`、`wf27c`）；同步清理了第 389 行旧 `--skip-yt` 参数；确认 `wf27` / `wf27b` 仅做只读回填或写入 `01_Benchmark_Originals`，**当前 WF0 中 0 个在跑任务向旧 `shot_bank/` 写入**。 | 源码逐项核验通过 |

### 1.2 实测受控采集轮结果与真实失败原因分布

执行命令：`python workflows/wf24b_multiregion_shot_harvester.py --skus bathroom_magic_eraser_vn,volume_magic_comb_vn --max-videos 4 --max-attempts 24 --workers 3`（全量 log 已留存，全程 `used_4080_vlm: false`、`clips_added_this_run: 0`）：

| 品类 | 检查封面 | 封面拦截 | 下载成功 (V2 Inbox) | 下载失败 | 真实失败原因分布与平台熔断实况 |
|---|---:|---:|---:|---:|---|
| `#01B` (`bathroom_magic_eraser_vn`) | `9` | `0` | **`6` 条**（`meta_adlib` 3 + `bing_tt` 2 + `tt_aff` 1） | `3` | `search_bili_rate_limit: 1`（**B站搜索 HTTP 412 立刻熔断零绕过**）；`login: 1`（**YouTube 下载触发 `Sign in to confirm` 立刻熔断零绕过**）；`rate_limit: 1`（`tt_aff` 第 2 条限流立刻熔断）；`ytdlp_err: 1`（`fm_seed` 1 条） |
| `#06` (`volume_magic_comb_vn`) | `8` | **`1`**（`cover_neg_kw:hair clip`） | **`6` 条**（`bing_tt` 6/6 全成） | `1` | `search_bili_rate_limit: 1`（**B站 HTTP 412 立刻熔断**）；`cover_neg_kw:hair clip: 1`（下载前直接拦截假发夹！）；`login: 1`（**YouTube 下载触发 login 立刻熔断**） |

> **关键发现与次日对策（12-28 落地用）**：
> 1. **为什么过去旧采集会 10,046 次空转？** ① 失败候选不记账反复死循环重跑（现已 2 次失败冷 7 天）；② B 站接口当前返回 `HTTP 412 Precondition Failed`、YouTube 代理出口 IP 触发 `Sign in to confirm` 登录墙，旧代码未区分原因直接硬撞（现已第一时间熔断切源）；③ TikTok 轻量化元数据实测发现 `tiktok.com/oembed` 已不返回缩略图，本次实测后已顺手升级 `_prefilter_cover` 改用 `tikwm` 轻量化接口并在 `volume_magic_comb_vn` 上实测验证：**下载 MP4 前即可 1 秒拿到 12KB 真实封面图 + 真实越南语标题 + 精确时长**，12-28 起即可按 SOP 每天每品拉 200 个封面交视觉 Agent 预筛后再下载！
> 2. **目前真正稳定出片的主力来源**：`meta_adlib`（0.5s 直链，0 水印，但需盯 `oe=` 过期前抓）与 `bing_tt`（TikTok 池，实测 8/8 命中下载，搭配 `tikwm` 封面预筛可大幅过滤错品与字幕片）。

---

## 二、`#01B` 旧库 411 条原片全量视觉复核结果（`ORD_20261226_008` ②）

- **审片方式**：将 `E:\TK_Video_Asset_Center\02_Product_Shot_Libraries\02_bathroom_magic_eraser_vn_浴室魔力擦\00_raw_videos\` 全部 **`411` 条原片** 抽 3 帧缩略条拼成 18 张高清总览图，派 **6 路独立多模态视觉 Agent** 对照 `#01B` 实物真值图（双面浅灰细金刚砂 + 青绿/蓝绿泡棉夹芯长方体块，`ref.jpg`）逐条盲审（**0 使用本地 4080**）。
- **明细证据**：全量 411 条分级表 `hq_command_bus/02_deliverables/01B_411_visual_rescreen_full.csv` & 汇总 JSON `hq_command_bus/02_deliverables/01B_411_visual_rescreen_summary.json`。

### 2.1 全量 411 条分级统计

| 分级 | 原始条数 | 占比 | 去重后独立文件/来源数 | 说明与落盘位置 |
|---|---:|---:|---:|---|
| **`PASS_EXACT_CLEAN`（1:1 同款 + 无字幕 + 无水印）** | **25** | **6.08%** | **24 个独立文件**（扣 1 条二进制重复 `#379=#368`；按平台：`fm_seed` 13、`meta_adlib` 7、`tt_aff` 4；再扣近重复场景后约 **18–20 个独立拍摄来源**） | 已全部拷入 `E:\TK_Video_Factory_V2\02_verified_raw\bathroom_magic_eraser_vn\` |
| **`PASS_PAIN_HOOK_ONLY`（纯水垢脏污痛点镜，无错品/无字幕）** | **4** | **0.97%** | **4 个独立来源**（`#016/#017/#020/#317`） | 单独隔离存至 `...\bathroom_magic_eraser_vn\_pain_hooks_only\`，仅许作 `H` 痛点镜 |
| `REJECT_TEXT_OR_WATERMARK`（含字幕/贴字/水印） | 27 | 6.57% | —（其中 **17 条是同款 `#01B`** 但因带字幕/贴字/水印按铁律淘汰） | 留旧库，不入 V2 |
| `REJECT_WRONG_PRODUCT`（错品） | **352** | **85.64%** | —（大量单面淡薄荷绿 `YUJIAO`/`HOMIO` 橡皮擦、纯白纳米海绵、喷雾、Scrub Daddy、ASMR 挤海绵） | **铁证暴露旧 4080 VLM 错品放行率高达 85.6%！** |
| `REJECT_UNUSABLE`（糊/黑边/不可用） | 3 | 0.73% | — | 淘汰 |
| **合计** | **411** | **100%** | **独立可用总计 28 条（同款 24 + 纯痛点 4，总可用率 6.81%）** | 0 4080 终判 |

### 2.2 `#01B` 预估可切干净镜头数与角色缺口（vs SOP 60 镜基线）

> 注：下表为基于 3 帧初筛的保守预估（每条去重原片按时长与可见角色保守计 1–4 镜）；明日 `12-28` 执行 Step 3 切 4.4s 镜并经全帧视觉 Agent 复审后将给出精确实切数并扣减单帧隐患。

| 角色 | 预估可切干净镜数 | SOP 单品最低要求 | 差额（正=达标 / 负=缺口） |
|---|---:|---:|---:|
| `H`（痛点钩子，含 4 条纯痛点） | ~9 | 12 | **-3**（明日痛点线补齐） |
| `C`（材质/近景特写） | ~21 | 8 | **+13** |
| `D`（擦拭实操演示） | ~19 | 16 | **+3** |
| `R`（前后透亮实证） | ~16 | 10 | **+6** |
| `K`（拆疑/对比） | ~1 | 8 | **-7**（明日全帧切片时重点标出并定向补采） |
| `S`（多件/收尾展示） | ~9 | 6 | **+3** |
| **总镜头数 / 独立来源数** | **~70–74 镜 / 24 独立文件（~18–20 独立场景）** | **60 镜 / 12 独立来源** | **已接近满编，12-29 有望稳交 #01B 至多 6 条计划！** |

---

## 三、向供应商要无字幕原片话术草稿（`ORD_20261226_008` ⑥）

已起草完成并落盘：`hq_command_bus/02_deliverables/supplier_raw_video_request_script_20261227.md`（含 1688 旺旺/工厂微信首条开场话术、对方仅发带字幕成片时的二次追问话术、4 大主力品专属画面清单与收片交接目录），**仅供老板亲自发送，系统 0 代发**。

---

## 四、回归测试验证

全套回归测试 **`62 / 62 PASS`**（`tests/test_rsi_regression_suite.py`，新增 `test_60`、`test_61`、`test_62` 全部绿色通过）。
