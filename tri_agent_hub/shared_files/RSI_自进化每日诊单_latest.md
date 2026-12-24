# 🔁 TikTok Factory 工程 RSI 自进化诊单 (2026-12-24 12:28:33 GMT+7)

## 一、元健康自检 & 自动化回归测试门禁（防退化底线）
- **报错收集库自身健康 (`rsi_telemetry.db`)**：`HEALTHY ✅` | `journal_mode=wal` | `integrity=ok` | 库大小 `28.0 KB` | 累计运行记录 `0` 条
- **自动化回归测试 (`tests/test_rsi_regression_suite.py`)**：`ALL PASS ✅`（通过 **`13`** / 失败 **`0`**）
- **本轮自动收割信号**：`{"zalo": 0, "wf0": 0, "c_outreach": 0, "video_qa": 0}`

## 二、绿区待自愈项（`AUTO_FIX_GREEN` · 4 项 · AI 可直接改代码 + 补回归测试 + 交叉验收上线）
- **[P1 · OPEN · ×1]** `video_factory_07b.recurring_l0_audio_visual_mismatch` (`fp=7d08b1898e0bf590`) — 07b Auditor triggered AUDIO_VISUAL_MISMATCH 7 times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.
- **[P1 · OPEN · ×1]** `video_factory_07b.recurring_l0_persistent_corner_card_occlusion` (`fp=b6e763b35330c63b`) — 07b Auditor triggered PERSISTENT_CORNER_CARD_OCCLUSION 2 times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.
- **[P1 · OPEN · ×1]** `video_factory_07b.recurring_l0_wrong_product` (`fp=05cad50bd6bd579e`) — 07b Auditor triggered WRONG_PRODUCT 3 times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.
- **[P2 · OPEN · ×1]** `wf29e_half_card_remix_studio.chief_agent_2nd_pass_clip_hold` (`fp=ab3043d32a8afcc8`) — 2 WF29E render(s) held in Chief-Agent 2nd-pass QA for stray source clip cleanup: ['hc_hc_d01_red_net_bacteria_20261224_121959.mp4', 'hc_hc_c01_flat_hair_salon_20261224_122045.mp4']

## 三、红区人工把关项（`HUMAN_GATE_RED` · 1 项 · 严禁 AI 自动改规则，须老板拍板或按策略规避）
- **[P2 · ×1]** `gncn_affiliate_and_zalo_outreach.search_creator_captcha_rate_limit` (`fp=ef2384ac864ba98d`) — TikTok search/creator slider rate-limit triggered across 3 historical attempts (last=GNCN_StoreA_BH_B5_1223, added=7); mitigation=pace<=25/wave or Find-Creators bulk mode.