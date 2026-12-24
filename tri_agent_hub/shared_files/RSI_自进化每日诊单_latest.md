# 🔁 TikTok Factory 工程 RSI 自进化诊单 (2026-12-24 12:52:58 GMT+7)

## 一、元健康自检 & 自动化回归测试门禁（防退化底线）
- **报错收集库自身健康 (`rsi_telemetry.db`)**：`HEALTHY ✅` | `journal_mode=wal` | `integrity=ok` | 库大小 `28.0 KB` | 累计运行记录 `0` 条
- **自动化回归测试 (`tests/test_rsi_regression_suite.py`)**：`ALL PASS ✅`（通过 **`15`** / 失败 **`0`**）
- **跨产线坏片自动隔离库 (`rsi_clip_blacklist.json`)**：已永久隔离 **`9`** 个污染源视频前缀 + **`0`** 个坏切片（追踪预警 `0` 条）
- **本轮自动收割信号**：`{"zalo": 0, "wf0": 0, "c_outreach": 0, "video_qa": 0}`

## 二、绿区待自愈项（`AUTO_FIX_GREEN` · 2 项 · AI 可直接改代码 + 补回归测试 + 交叉验收上线）
- **[P1 · OPEN · ×1]** `video_factory_07b.recurring_l0_audio_visual_mismatch` (`fp=7d08b1898e0bf590`) — 07b Auditor triggered AUDIO_VISUAL_MISMATCH 7 times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.
- **[P1 · OPEN · ×1]** `video_factory_07b.recurring_l0_persistent_corner_card_occlusion` (`fp=b6e763b35330c63b`) — 07b Auditor triggered PERSISTENT_CORNER_CARD_OCCLUSION 2 times in last 40 renders -> auto-blacklist offending clips or tighten shot-bank filter.

## 三、红区人工把关项（`HUMAN_GATE_RED` · 1 项 · 严禁 AI 自动改规则，须老板拍板或按策略规避）
- **[P2 · ×1]** `gncn_affiliate_and_zalo_outreach.search_creator_captcha_rate_limit` (`fp=ef2384ac864ba98d`) — TikTok search/creator slider rate-limit triggered across 3 historical attempts (last=GNCN_StoreA_BH_B5_1223, added=7); mitigation=pace<=25/wave or Find-Creators bulk mode.