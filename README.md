# TikTok Factory — 本地零 Token · 6 维防查重多品短视频投流工厂

一套**完全脱机本地运行（0 大模型 API 费用、0 对话 Token 消耗）**的跨境电商短视频批量生产线，专为 TikTok Shop / GMV Max 高频测款与日产百条不撞审设计。

## 核心架构亮点

### 1. 严格同款一致性把控
- **FastMoss 跨区表格智能导入 (`engine/00_import_fastmoss.py`)**：直读 `.xlsx / .csv / .txt`，自动剔除图文帖、按达人 ID 排重（每名博主仅取最高播放 1 条），避免同张脸刷屏。
- **无水印高清原片拉取 (`engine/00_fetch_sources.py`)**：内置 TikTok Shop 带货视频无水印直链解析 + 跨平台下载。
- **像素级底框拦截 + 主推色门禁 (`engine/01b_filter_and_tag.py`)**：自动剔除上下黑边、静态帧与剪映底部花边模板；非目标色旧款镜头严格锁死在 `01_hook_pain` 做反面痛点对比，**绝不混入 `02_action_demo` 与 `04_product_closeup` 主推槽**。
- **异色同款手柄秒级改色 (`engine/01c_recolor_product.py`)**：支持本地 HSV 肤色保护色相迁移（粉/蓝/青/绿 → 目标色如 `#A993E6`），4080 机器可开启 `SAM2` 掩码级改色。

### 2. 六维深度过审防重引擎（替代伤画质卡审的“暴力抽帧”）
平台对广告与自然流查重基于 **黄金前 3 秒 ViT 视觉特征 + ASR 语音转写文本 + 声纹色谱 + 时空光流**。单纯“抽帧”不仅无法绕过 1fps 视觉特征池化，还会因画面顿挫触发 TikTok Ads **低画质拒审**。`engine/02_mix_and_render.py` 采用 6 层无损防重：
1. **全局去重账本 (`_dedup_ledger.json`)**：
   - **最低使用频次优先调度 (Least-Used-First)**：所有原子镜头均匀轮转，杜绝局部素材过劳。
   - **前两镜组合硬锁 (Opening-Pair Hard Lock)**：历史已出片的前 6 秒 `(首镜 + 次镜)` 视觉组合永久锁定不重复。
   - **容量与疲劳度自动预警**：实时计算理论不撞首帧池与安全高产额度。
2. **零 Token 积木式文案裂变 (`beat_pool` × 6 套叙事拓扑)**：每个槽位配置 6~8 句合规越南语卖点，本地交叉裂变出 **10 万+ 种不同口播文本组合**，彻底规避 ASR 语音文本雷同判重。
3. **丝滑非均匀变速 (`setpts` `0.94x ~ 1.07x`)**：保持满帧 30fps 丝滑度的同时彻底错开每一帧的时间戳与光流特征（完美替代抽帧）。
4. **非对称视口裁切 + 动态顶部进度条**：`732~764` 随机超采样偏心裁切 + 随机色系顶部进度条。
5. **色彩矩阵微移 + 时域传感器微颗粒 (`noise=alls=3:allf=t`)**：肉眼无感，但彻底改变 H.264 宏块与感知哈希 pHash。
6. **保时长共振峰/音高微扰 (`asetrate + aresample + atempo`) + 8 和弦程序化 BGM + 4 套字幕高光主题 + 清空元数据**。

### 3. 本地零 Token 全自动化运行（三种脱机方式）
部署完成后无需任何 AI 聊天窗口或 API Key，完全使用本机 Python + FFmpeg + GPU 独立运行：
- **方式 A：可视化 Web 控制台** — 双击 `start_webui.bat`，浏览器打开 `http://127.0.0.1:8788`，点击 **⚡ 一键零Token全自动跑通**。
- **方式 B：每日定时批处理** — 双击 `run_daily_batch.bat`（或挂入 Windows 任务计划程序每天凌晨自动执行）。
- **方式 C：24 小时文件夹监听无人值守** — 双击 `start_autopilot.bat`，往 `products/<商品名>/inbox/` 拖入任意 FastMoss 导出的 `.xlsx/.csv/.txt`，系统自动完成：**达人排重 → 增量无水印下载 → 新片拆镜质检 → 批量出片 → 归档报表**。

## 快速开始（另一台电脑 3 行命令部署）
```powershell
git clone https://github.com/caojbobo-code/tiktok-factory.git
cd tiktok-factory
pip install -r requirements.txt ; .\start_webui.bat
```
- **4080 主力机 AI 实拍扩充套件**：见 `comfyui_4080_kit/README_COMFYUI_4080.md`。
- **双机一键同步**：修改配置后运行 `powershell -ExecutionPolicy Bypass -File .\sync_to_git.ps1`。
