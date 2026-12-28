# 🔁 TikTok Factory 工程 RSI 自进化诊单 (2026-12-29 01:16:57 GMT+7)

## 一、元健康自检 & 自动化回归测试门禁（防退化底线）
- **报错收集库自身健康 (`rsi_telemetry.db`)**：`HEALTHY ✅` | `journal_mode=wal` | `integrity=ok` | 库大小 `144.0 KB` | 累计运行记录 `202` 条
- **自动化回归测试 (`tests/test_rsi_regression_suite.py`)**：`ALL PASS ✅`（通过 **`80`** / 失败 **`0`**）
- **跨产线坏片自动隔离库 (`rsi_clip_blacklist.json`)**：已永久隔离 **`34`** 个污染源视频前缀 + **`7`** 个坏切片（追踪预警 `41` 条）
- **本轮自动收割信号**：`{"zalo": 0, "wf0": 0, "c_outreach": 0, "video_qa": 0}`

## 二、绿区待自愈项（`AUTO_FIX_GREEN` · 1 项 · AI 可直接改代码 + 补回归测试 + 交叉验收上线）
- **[P1 · OPEN · ×2]** `browser_cdp.goto` (`fp=9c3bf7fcf5199894`) — Page not ready after 22611ms (loaders=0, text_len=17, url=https://seller-vn.tiktok.com/apps/my-apps?shop_region=VN)

## 三、红区人工把关项（`HUMAN_GATE_RED` · 3 项 · 严禁 AI 自动改规则，须老板拍板或按策略规避）
- **[P1 · ×3]** `wf_d_shop_daily5_home_scout.search_1688` (`fp=fe4ed3be8f5f1e2a`) — CAPTCHA/Slider detected while waiting for page ready (https://s.1688.com/selloffer/offer_search.htm?keywords=%E6%A0%91%E5%8F%B6%E6%B2%A5%E6%B0%B4%E9%A6%99%E7%9A%82%E7%9B%92%20%E5%90%B8%E7%9B%98%) -> immediate circuit-breaker halt
- **[P1 · ×1]** `wf3h_b_nosample_daily_wave.target_invite_form_load` (`fp=ca7c2bd1041de4cc`) — CAPTCHA/Slider detected while waiting for page ready (https://seller-vn.tiktok.com/affiliate/collaboration/target-invitation/create?enter_from=affiliate_find_creators&enter_method=batch_invite&c) -> immediate circuit-breaker halt
- **[P2 · ×1]** `gncn_affiliate_and_zalo_outreach.search_creator_captcha_rate_limit` (`fp=ef2384ac864ba98d`) — TikTok search/creator slider rate-limit triggered across 3 historical attempts (last=GNCN_StoreA_BH_B5_1223, added=7); mitigation=pace<=25/wave or Find-Creators bulk mode.