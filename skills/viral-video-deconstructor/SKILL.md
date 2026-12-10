---
name: viral-video-deconstructor
description: Deconstruct TikTok/Douyin e-commerce viral videos using the 3-Stage Good-vs-Bad Contrastive Autopsy methodology (FFmpeg scene-cut avg-shot measurement, 1fps storyboard + first-3s/last-3s visual strips, PIPEDA script logic, closed 4-axis taxonomy tagging, HTML contrastive report, 5 Iron Laws, 5-Slot Golden Storyboard Blueprint, and automatic rule feedback into 07b Auditor & WF26 Shot Factory). Use whenever analyzing why certain videos convert at high ROI while AI-remixed or low-ROI videos stall, or before scaling a new SKU's video matrix.
---

# Viral Video Deconstructor & Good-vs-Bad Contrastive Autopsy Skill

## Core Philosophy (Anti-Pseudo-Attribution)
Never analyze winning videos in isolation. Always bind **actual video pixels** to **actual business metrics** (`ROI`, `Orders`, `GMV`, `2s Play Rate`, `CVR`, `Spend`) and contrast **GOOD GROUP (TOP Winners)** against **BAD GROUP (Low-ROI / 0-Order / AI Clones that scored high in QA yet failed in ad spend)**.

Key diagnostic questions every run must answer:
1. **First-3s Visual Execution**: Real handheld human/dirt evidence chain vs forced split-screen borders, cheap templates, static shots, or abstract visual clutter?
2. **Shot Rhythm (`avg_shot_s`)**: Are bad videos over-chopped into disjointed fragments (`e.g. 1.5s-2.1s`) that break the visual proof chain, compared to steady continuous proof shots (`e.g. 2.5s-3.5s`)?
3. **Numeric Anchor Placement**: Are price/benefit numbers rendered as bold visual hooks, or buried in voiceover/tiny clutter?
4. **Evidence-Chain Continuity (1–10)**: Does the viewer see one coherent dirty→action→clean proof story, or a stitched montage of unrelated clips?
5. **Ending CTA Close**: Explicit price anchor + active hero SKU + urgency/self-buy endorsement vs generic fade-out?

## Closed 4-Axis Taxonomy (Never Free-Form Essays)
Every video MUST be tagged strictly inside these closed enums so batch cross-tabulations (Tag × ROI / Orders) work cleanly:
- **`hook_tag`**: `强痛点共鸣` | `强视觉冲击` | `强结果展示` | `强好奇悬念` | `前后对比` | `价格/数字钩子` | `使用者代入` | `制造焦虑` | `平淡无钩子`
- **`visual_proof_tag`**: `痛点解决前后` | `实验对比` | `场景化体验` | `过程演示` | `数据化呈现` | `微距材质特写` | `素材拼盘/无实证`
- **`ending_cta_tag`**: `指令明确+价格锚点` | `限时/限量涨价FOMO` | `自己带头升单推荐` | `纯口播无落版卡` | `无行动指令`
- **`duration_bucket`**: `<15s` | `15-25s` | `25-45s` | `45-90s` | `90s+`

## 3-Stage Execution Procedure

### Mode A: SKU Good-vs-Bad Batch Autopsy (Default — `$0` External API Mode Supported!)
**Path 1 (Zero External API Cost — Recommended when using Antigravity/Codex natively, never hits API 429!):**
1. Extract 100% locally with FFmpeg (measures exact `shot_count`, `avg_shot_s`, opening motion, and builds `contrast_first3s.jpg`, `contrast_last3s.jpg`, `contrast_full_top4.jpg` + `autopsy_extracted.json`):
```powershell
python -u d:\tk视频工作站\workflows\wf28_viral_video_deconstructor.py --sku dishcloth_zero_vn --stage extract --max-good 6 --max-bad 6
```
2. Visually inspect the generated `contrast_first3s.jpg`, `contrast_last3s.jpg`, and `contrast_full_top4.jpg` via `read_file`, write structured `autopsy_analysis.json` (with `per_video` closed 4-axis tags + `synthesis` 5 Iron Laws, 5-Slot Golden Template, `07b` rules & `WF26` directives).
3. Render the interactive HTML report & auto-sync learned rules into `07b`:
```powershell
python -u d:\tk视频工作站\workflows\wf28_viral_video_deconstructor.py --sku dishcloth_zero_vn --stage render --analysis d:\tk视频工作站\products\dishcloth_zero_vn\viral_autopsy\autopsy_analysis.json
```

**Path 2 (Unattended Cron / External VLM API Mode):**
```powershell
python -u d:\tk视频工作站\workflows\wf28_viral_video_deconstructor.py --sku dishcloth_zero_vn --stage auto --max-good 6 --max-bad 6
```
Optional flags:
- `--asr`: Enable zero-cost local `faster-whisper` audio transcription.
- `--manifest <path.csv|json>`: Use an external FastMoss TOP vs BOTTOM export (`file,group,roi,orders,cost_vnd,play_2s_pct,cvr_pct,caption,label`).
- `--import-fastmoss <fastmoss_json>`: Automatically downloads watermark-free TikTok MP4s from a FastMoss Pro competitor dataset (`top_videos` + `bottom_videos`) via `tikwm`/`yt-dlp` and builds `fastmoss_manifest.json` for large-sample category autopsy!
- `--audit-gaps`: Audits `products/<sku>/shot_bank/` strictly for `>=3.5s` continuous long shots across the 5 Golden Slots and outputs `shot_gap_plan.json` routing every missing shot to the cheapest production track.
- `--no-sync-rules`: Inspect report without writing back to `config/auditor_rules/learned_rules_<category>.json`.

### Mode B: Original Viral vs Cloned AI Pair Diagnosis
When an AI-cloned video fails to match its source affiliate winner, run pixel-level side-by-side diagnosis:
```powershell
python -u d:\tk视频工作站\workflows\wf28_viral_video_deconstructor.py --sku dishcloth_zero_vn --mode pair_diff --orig <orig.mp4> --clone <clone.mp4>
```

## Outputs & Closed-Loop Feedback
Every run generates:
1. **Interactive HTML Report**: `d:\tk视频工作站\products\<sku>\viral_autopsy\autopsy_report_latest.html` (KPI gaps, Green-vs-Red First-3s & Last-3s frame collages, Closed-Tag × ROI bar charts, 5 Iron Laws, 5-Slot Golden Storyboard Blueprint, and full per-video PIPEDA table).
2. **Machine-Readable Blueprint JSON**: `d:\tk视频工作站\products\<sku>\viral_autopsy\autopsy_data_latest.json`.
3. **Auto-Upgrade of `07b` Auditor**: Appends deduplicated `[WF28好差复盘]` penalty rules and winner patterns into `d:\tk视频工作站\config\auditor_rules\learned_rules_<category>.json` so `07b_funnel_director_auditor.py` immediately stops awarding fake `94` scores to failing visual patterns.
4. **Cross-Window Handoff**: Post key `wf26_shot_directives_zh` and `golden_5_slot_template` findings to Tri-Agent Hub (`hub_cli.py`) so Window A (`WF17`/`WF27`/`WF19`) and `WF26` (MuseCanvas 3-Lock) immediately shoot and edit against the verified 5-Slot Golden Blueprint.
