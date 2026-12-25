# 🔁 TikTok Factory 工程 RSI 自进化诊单 (2026-12-25 14:18:20 GMT+7)

## 一、元健康自检 & 自动化回归测试门禁（防退化底线）
- **报错收集库自身健康 (`rsi_telemetry.db`)**：`HEALTHY ✅` | `journal_mode=wal` | `integrity=ok` | 库大小 `104.0 KB` | 累计运行记录 `100` 条
- **自动化回归测试 (`tests/test_rsi_regression_suite.py`)**：`ALL PASS ✅`（通过 **`37`** / 失败 **`0`**）
- **跨产线坏片自动隔离库 (`rsi_clip_blacklist.json`)**：已永久隔离 **`9`** 个污染源视频前缀 + **`0`** 个坏切片（追踪预警 `12` 条）
- **本轮自动收割信号**：`{"zalo": 0, "wf0": 0, "c_outreach": 0, "video_qa": 0}`

## 二、绿区待自愈项（`AUTO_FIX_GREEN` · 13 项 · AI 可直接改代码 + 补回归测试 + 交叉验收上线）
- **[P0 · OPEN · ×1]** `wf22b_fastmoss_5wave.vip_expired` (`fp=d89db67f372e10a1`) — 检测到 FastMoss 会员到期或登录失效，请老板更换新账号！
- **[P1 · OPEN · ×6]** `video_factory_07b.recurring_l0_audio_visual_mismatch` (`fp=782211c8c35c9419`) — 07b Auditor triggered AUDIO_VISUAL_MISMATCH 3 times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.
- **[P1 · OPEN · ×2]** `wf13_daily_pnl.read_aff` (`fp=3b95571c698d6e1c`) — Navigation timeout/error on https://seller-vn.tiktok.com/affiliate/platform/homepage?shop_region=VN&shop_id=7494953502464379278: Page.goto: Timeout 40000ms exceeded. Call log: - navigating to "https://seller-vn.tiktok.com/affiliate/platform/homepage?shop_region=VN&sh
- **[P1 · OPEN · ×1]** `browser_cdp.goto` (`fp=06451d0dbc55acd3`) — Navigation timeout/error on https://seller.tiktokshopglobalselling.com/product/manage?shop_region=VN: Page.goto: Timeout 30000ms exceeded. Call log: - navigating to "https://seller.tiktokshopglobalselling.com/product/manage?shop_region=VN",
- **[P1 · OPEN · ×1]** `wf29e_half_card_remix.audit_reject` (`fp=72174eb44823b9f1`) — eyebrow_razor_fulltest/HC_R02_NO_SCRATCH_CARD grade=C score=0 vetoes=[]
- **[P1 · OPEN · ×1]** `wf29e_half_card_remix.audit_reject` (`fp=31e263b1b9c85236`) — dishcloth_zero_vn/HC_D01_RED_NET_BACTERIA grade=C score=79 vetoes=[{'code': 'PRICE_MISMATCH', 'detail': 'VLM L0 触发: PRICE_MISMATCH'}]
- **[P1 · OPEN · ×1]** `video_factory_07b.recurring_l0_wrong_product` (`fp=d6c7e80fc8c26810`) — 07b Auditor triggered WRONG_PRODUCT 3 times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.
- **[P1 · OPEN · ×1]** `video_factory_07b.recurring_l0_audio_visual_mismatch` (`fp=cc21f05683533065`) — 07b Auditor triggered AUDIO_VISUAL_MISMATCH 3 times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.
- **[P1 · OPEN · ×1]** `browser_cdp.goto` (`fp=ce75764b8baad989`) — Page not ready after 12646ms (loaders=0, text_len=34, url=https://www.fastmoss.com/zh/user/profile)
- **[P1 · OPEN · ×1]** `video_factory_07b.recurring_l0_price_mismatch` (`fp=7027e75378e14292`) — 07b Auditor triggered PRICE_MISMATCH 2 times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.
- **[P1 · OPEN · ×1]** `wf29e_half_card_remix.audit_reject` (`fp=308eabf1f035f144`) — dishcloth_zero_vn/HC_D01_RED_NET_BACTERIA grade=C score=85 vetoes=[{'code': 'PRICE_MISMATCH', 'detail': 'VLM L0 触发: PRICE_MISMATCH'}]
- **[P1 · OPEN · ×1]** `video_factory_07b.recurring_l0_wrong_product` (`fp=8dce772ec8fba699`) — 07b Auditor triggered WRONG_PRODUCT 2 times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.
- **[P1 · OPEN · ×1]** `video_factory_07b.recurring_l0_persistent_corner_card_occlusion` (`fp=b6e763b35330c63b`) — 07b Auditor triggered PERSISTENT_CORNER_CARD_OCCLUSION 2 times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.

## 三、红区人工把关项（`HUMAN_GATE_RED` · 3 项 · 严禁 AI 自动改规则，须老板拍板或按策略规避）
- **[P1 · ×1]** `wf_d_shop_daily5_home_scout.search_1688` (`fp=fe4ed3be8f5f1e2a`) — CAPTCHA/Slider detected while waiting for page ready (https://s.1688.com/selloffer/offer_search.htm?keywords=%E6%B4%81%E5%8E%95%E7%81%B5%E8%93%9D%E6%B3%A1%E6%B3%A1%20%E7%8B%AC%E7%AB%8B%E5%8C%85%) -> immediate circuit-breaker halt
- **[P1 · ×1]** `wf3h_b_nosample_daily_wave.target_invite_form_load` (`fp=ca7c2bd1041de4cc`) — CAPTCHA/Slider detected while waiting for page ready (https://seller-vn.tiktok.com/affiliate/collaboration/target-invitation/create?enter_from=affiliate_find_creators&enter_method=batch_invite&c) -> immediate circuit-breaker halt
- **[P2 · ×1]** `gncn_affiliate_and_zalo_outreach.search_creator_captcha_rate_limit` (`fp=ef2384ac864ba98d`) — TikTok search/creator slider rate-limit triggered across 3 historical attempts (last=GNCN_StoreA_BH_B5_1223, added=7); mitigation=pace<=25/wave or Find-Creators bulk mode.