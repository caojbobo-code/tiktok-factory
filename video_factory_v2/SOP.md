# Video Factory V2 — 从 0 到 1 视频生产线标准 SOP（独立精工版）

> **立项日期**：2026-12-26（老板拍板独立划出 `d:\tk视频工作站\video_factory_v2\` + `E:\TK_Video_Factory_V2\`）  
> **核心铁律**：彻底弃用本地 4080 弱视觉审核；全流程仅 6 步单线流转；**原料入库**与**成片出厂**双关由高智商多模态视觉 Agent 亲自看图把关；宁缺毋滥，绝不允许非同款/错价/撞 UI 烂片进入投放池。

---

## 流水线目录架构（物理分层 · 严禁跨步跳关）

```text
E:\TK_Video_Factory_V2\
├── 00_sku_truth\{sku}\        # Step 0: ref.jpg (1688真实物图) + truth.json (价格/卖点/in_stock)
├── 01_raw_inbox\{sku}\        # Step 1: 未验真原片 + 12合1编号4帧质检拼图
├── 02_verified_raw\{sku}\     # Step 2: 视觉Agent 1:1核验通过的100%同款原片
├── 03_clean_shots\{sku}\      # Step 3: 净料动作切片 + H/D/R/C槽位标注 + 去重台账
├── 04_pending_review\{sku}\   # Step 4: V2单引擎精剪成片 + 叠TikTok真实UI遮罩6帧审片图
├── 05_approved_ready\{sku}\   # Step 5: 终审Agent通过 + 老板首3条样片放行的可上线成品
└── 99_rejected\{sku}\         # 全部不合格原片与打回废片隔离区
```

## 6 步硬门禁标准

| 步骤 | 责任方 | 唯一输入 | 硬门禁 / 核心动作 | 唯一输出 |
|---|---|---|---|---|
| **Step 0** 实物建档 | 脚本 + 核对 | 1688 真实实物图 + 在售实时价格 | 没 `ref.jpg` 和 `truth.json` 禁止开工；未到仓必须锁 `in_stock: false` | `00_sku_truth/{sku}/` |
| **Step 1** 原片入箱 | `step1_ingest_raw.py` | 采集/导入的完整原片 | 只落收件箱禁止切片；每条抽 4 帧（20/40/60/80%），12 条拼 1 张编号大图 | `01_raw_inbox/{sku}/` |
| **Step 2** Agent 入库验真 | **多模态视觉 Agent** + `step2_apply_intake_audit.py` | `ref.jpg` + `01_raw_inbox` 编号拼图 | **严禁使用本地 4080**；逐条核对外观/颜色/结构 100% 同款 + 无不可裁水印/旧价 | `02_verified_raw/` 或 `99_rejected/` |
| **Step 3** 净料切片打标 | `step3_slice_clean_shots.py` + 视觉 Agent | `02_verified_raw/` | 只切 `≥2.5s` 清晰动态段，去黑屏/静态帧，标注 `H/D/R/C` 槽位与光线组，入去重账本 | `03_clean_shots/{sku}/` |
| **Step 4** 单引擎精剪 | `step4_render_v2.py` | `03_clean_shots/` + `truth.json` | 仅跑 **模板 A（全屏原生实测）** & **模板 B（青绿/珊瑚粉半图文卡）**：前 2.5s 强制 `H` 动作镜 + 同源优先 + 音频毫秒反裁镜头 + 字幕硬锁 `Y=56%–65%` 安全带 | `04_pending_review/{sku}/` |
| **Step 5** 终审 + 老板 3 条过目 | **终审视觉 Agent** + `step5_prepare_final_audit.py` + 老板 | `04_pending_review/` + TikTok UI 遮罩图 | 一票否决：非同款 / 字幕压商品卡 / 错价 / 中文字残留 / 碎切卡顿；每个新品首出 3 条样片交老板 10 秒过目放行 | `05_approved_ready/{sku}/` |
| **Step 6** 受控上线 + 48h 赛马 | 上线门禁 + `WF19F` | `05_approved_ready/` + `in_stock=true` | 必须已终审且仓库有现货才放行 B 店（C 店只存 E 盘、0 碰广告户）；每品 5–8 条赛马 48h，汰弱留强、爆款微改裂变 | B 店 GMV Max / C 店金库 |
