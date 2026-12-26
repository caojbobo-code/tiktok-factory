# 🔁 TikTok Factory 工程 RSI 自进化诊单 (2026-12-26 17:17:40 GMT+7)

## 一、元健康自检 & 自动化回归测试门禁（防退化底线）
- **报错收集库自身健康 (`rsi_telemetry.db`)**：`HEALTHY ✅` | `journal_mode=wal` | `integrity=ok` | 库大小 `128.0 KB` | 累计运行记录 `163` 条
- **自动化回归测试 (`tests/test_rsi_regression_suite.py`)**：`ALL PASS ✅`（通过 **`52`** / 失败 **`0`**）
- **跨产线坏片自动隔离库 (`rsi_clip_blacklist.json`)**：已永久隔离 **`34`** 个污染源视频前缀 + **`7`** 个坏切片（追踪预警 `41` 条）
- **本轮自动收割信号**：`{"zalo": 0, "wf0": 0, "c_outreach": 0, "video_qa": 0}`

## 二、绿区待自愈项（`AUTO_FIX_GREEN` · 10 项 · AI 可直接改代码 + 补回归测试 + 交叉验收上线）
- **[P1 · OPEN · ×16]** `video_factory_07b.recurring_l0_audio_visual_mismatch` (`fp=782211c8c35c9419`) — 07b Auditor triggered AUDIO_VISUAL_MISMATCH 4 times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.
- **[P1 · OPEN · ×7]** `video_factory_07b.recurring_l0_wrong_product` (`fp=d6c7e80fc8c26810`) — 07b Auditor triggered WRONG_PRODUCT 3 times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.
- **[P1 · OPEN · ×1]** `video_factory_07b.recurring_l0_hard_ad_split_or_white_card` (`fp=8637264a8623197e`) — 07b Auditor triggered HARD_AD_SPLIT_OR_WHITE_CARD 2 times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.
- **[P1 · OPEN · ×1]** `browser_cdp.goto` (`fp=06451d0dbc55acd3`) — Navigation timeout/error on https://seller.tiktokshopglobalselling.com/product/manage?shop_region=VN: Page.goto: Timeout 30000ms exceeded. Call log: - navigating to "https://seller.tiktokshopglobalselling.com/product/manage?shop_region=VN",
- **[P1 · OPEN · ×1]** `wf29e_half_card_remix.audit_reject` (`fp=72174eb44823b9f1`) — eyebrow_razor_fulltest/HC_R02_NO_SCRATCH_CARD grade=C score=0 vetoes=[]
- **[P1 · OPEN · ×1]** `video_factory_07b.recurring_l0_audio_visual_mismatch` (`fp=cc21f05683533065`) — 07b Auditor triggered AUDIO_VISUAL_MISMATCH 3 times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.
- **[P1 · OPEN · ×1]** `browser_cdp.goto` (`fp=ce75764b8baad989`) — Page not ready after 12646ms (loaders=0, text_len=34, url=https://www.fastmoss.com/zh/user/profile)
- **[P1 · OPEN · ×1]** `video_factory_07b.recurring_l0_price_mismatch` (`fp=7027e75378e14292`) — 07b Auditor triggered PRICE_MISMATCH 2 times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.
- **[P1 · OPEN · ×1]** `video_factory_07b.recurring_l0_wrong_product` (`fp=8dce772ec8fba699`) — 07b Auditor triggered WRONG_PRODUCT 2 times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.
- **[P1 · OPEN · ×1]** `video_factory_07b.recurring_l0_persistent_corner_card_occlusion` (`fp=b6e763b35330c63b`) — 07b Auditor triggered PERSISTENT_CORNER_CARD_OCCLUSION 2 times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.

## 三、红区人工把关项（`HUMAN_GATE_RED` · 3 项 · 严禁 AI 自动改规则，须老板拍板或按策略规避）
- **[P1 · ×2]** `wf_d_shop_daily5_home_scout.search_1688` (`fp=fe4ed3be8f5f1e2a`) — CAPTCHA/Slider detected while waiting for page ready (https://s.1688.com/selloffer/offer_search.htm?keywords=%E5%8A%A0%E5%8E%9A%E9%98%B2%E6%BB%91%E4%B8%80%E6%AC%A1%E6%80%A7%E9%9E%8B%E5%A5%97%201) -> immediate circuit-breaker halt
- **[P1 · ×1]** `wf3h_b_nosample_daily_wave.target_invite_form_load` (`fp=ca7c2bd1041de4cc`) — CAPTCHA/Slider detected while waiting for page ready (https://seller-vn.tiktok.com/affiliate/collaboration/target-invitation/create?enter_from=affiliate_find_creators&enter_method=batch_invite&c) -> immediate circuit-breaker halt
- **[P2 · ×1]** `gncn_affiliate_and_zalo_outreach.search_creator_captcha_rate_limit` (`fp=ef2384ac864ba98d`) — TikTok search/creator slider rate-limit triggered across 3 historical attempts (last=GNCN_StoreA_BH_B5_1223, added=7); mitigation=pace<=25/wave or Find-Creators bulk mode.