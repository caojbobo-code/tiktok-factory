# TikTok Factory — 越南站多品投流自动化混剪生产线

一套“代码固定、按 SKU 目录换品”的自动化流水线，适合**跨区同款实拍素材入库 → 自动拆镜分槽 → 跨源重组 → 越南语原生配音与字幕 → GPU 批量去重出片**。

## 目录结构
- `engine/00_fetch_sources.py`: 跨区自动找片与批量下载（支持欧美/马来/新加坡/印尼/中文多语言关键词自动检索 YouTube Shorts + 批量读取 `raw_videos/urls.txt` 无水印下载 TikTok/抖音/Reels/供应商链接，自动去重）
- `engine/01_ingest_and_cut.py`: 批量拆镜（支持 `shot_manifest.json` 精准切分 + 新视频自动场景切分），剥离原声并自动生成带 VND 售价的本品白底尾帧 `packshot_vn.mp4`
- `engine/01b_filter_and_tag.py`: 自动质检过滤 + 视觉打标分槽（本机零算力自动踢掉上下黑边搬运片与静帧；在 4080 上接 Ollama `qwen2.5vl:7b` 或云端视觉 API 自动按相似度打分并分流进 4 大投流槽位）
- `engine/01c_recolor_product.py`: 异色同款自动改色（`--mode hsv` 本机秒级把粉/蓝/青/绿手柄转成目标淡紫色 `#A993E6`，保皮肤与反光；4080 上支持 `--mode sam2` 视频追踪精准只改手柄）
- `engine/02_mix_and_render.py`: 跨源镜头重组 + 越南语 `Edge-TTS`（带断点重试与缓存）+ 越南语音调完整 `.ass` 跳动字幕 + 节奏底噪/转场音效 + 防查重变换（随机镜像/微调色/微裁切/清元数据）+ 6 格质检图
- `products/<sku_id>/`: 每个产品独立目录，换品只需复制一份改 `product_profile.json` 和 `product_identity.png`，往 `raw_videos/` 扔 10~20 条跨区同款视频即可

## 日常批量生产命令（完整 5 步闭环，一行出 300 条）
```powershell
$py = "C:\Users\Administrator\.gemini\antigravity\scratch\eyebrow-razor-tik-pipeline\.tools\python\python.exe"
$root = "C:\Users\Administrator\.gemini\antigravity\scratch\tiktok-factory"
$sku = "$root\products\eyebrow_razor_vn"

# 0. 自动跨区找片 & 批量下载 urls.txt 中的 TikTok/抖音/海外链接（加 --auto-ingest 自动拆镜）
& $py "$root\engine\00_fetch_sources.py" --sku-dir $sku --max-total 10 --auto-ingest

# 1b. 自动过筛（踢掉黑边/静帧；在 4080 上去掉 --local-only 自动调 Ollama qwen2.5vl:7b 判同款并自动分槽）
& $py "$root\engine\01b_filter_and_tag.py" --sku-dir $sku --local-only

# 1c. （按需）把抓到的粉色/蓝色同款刀片秒级改成淡紫色（4080 可加 --mode sam2）
& $py "$root\engine\01c_recolor_product.py" --input "$sku\shot_bank\untagged\xxx.mp4" --output "$sku\shot_bank\02_action_demo\xxx_purple.mp4" --mode hsv --source-colors pink,cyan,blue --target-hex "#A993E6"

# 2. 批量输出越南语投流片（改 --count 300 即可一次吐 300 条）
& $py "$root\engine\02_mix_and_render.py" --sku-dir $sku --count 300
```

## 迁移到 4080 主力机的两步放量升级
1. **异色同款自动改色（粉/蓝/绿 → 淡紫色）**：在 `shot_bank/` 入库前加一段 `SAM2` 视频目标追踪 + OpenCV HSV 色相迁移脚本，只改手柄颜色，100% 保留刮毛和手部物理真实感。
2. **露脸素材本土化换脸**：对全脸出镜的跨区素材跑 `FaceFusion` 批量替换为越南本土长相，进一步拉高过审率与本土信任感。
