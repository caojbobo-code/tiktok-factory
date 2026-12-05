# 4080 (16GB VRAM) ComfyUI + Wan 2.2 VACE / SAM2 局部换刀部署包

> ⚠️ **为什么不在当前的 RTX 3050 (8GB) 电脑上直接跑 Wan 2.2 VACE 14B？**
> 1. **显存硬门槛**：`Wan 2.2 VACE 14B (Q5_K_M)` + `umt5_xxl_fp8` 至少需要 **16GB 显存 + 32GB 内存**；在 8GB 的 RTX 3050 上会直接爆显存（OOM）或被迫全量卸载到内存，算一条 3 秒局部换刀需要 40~90 分钟以上，无法投入批量生产。
> 2. **模型体积**：PyTorch + CUDA (~2.8GB) + Wan 2.2 VACE GGUF (~10GB) + umt5_xxl_fp8 (~5.2GB) + VAE/SAM2 (~1.5GB) 合计约 **20GB**，按当前测试机 200~300KB/s 的网速单下载就需要 20 小时以上。
> 3. **正确做法**：把整个 `tiktok-factory` 目录拷到你的 **4080 主力机（16GB 显存）**，在 4080 上执行本目录的 `install_comfyui_4080.ps1` 一键部署，再用浏览器打开 `http://127.0.0.1:8188` 或通过 `/prompt` API 批量跑局部换刀！

## 在 4080 主力机上的 3 步部署流程

1. **一键安装 ComfyUI + 必备插件（WanVideoWrapper + SAM2 + GGUF + VideoHelperSuite）**：
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\install_comfyui_4080.ps1
   ```
2. **放入 16GB 显存黄金模型文件**（推荐走国内 HuggingFace 镜像 `https://hf-mirror.com` 下载，速度拉满）：
   * `ComfyUI/models/unet/`: `Wan2.2-VACE-14B-Q5_K_M.gguf`（或 `Wan2.1-VACE-14B-Q5_K_M.gguf`）
   * `ComfyUI/models/text_encoders/`: `umt5_xxl_fp8_e4m3fn_scaled.safetensors`
   * `ComfyUI/models/vae/`: `wan_2.1_vae.safetensors`
   * `ComfyUI/models/loras/`: `Wan2.2-Lightning-4steps-LoRA`（开启 `Steps=4, CFG=1.0`，4080 上 3~4 秒片段仅需 1.5~2.5 分钟）
3. **启动并执行“办法 B（局部换刀）”**：
   * 启动：`python main.py --listen 127.0.0.1 --port 8188`
   * 浏览器打开 `http://127.0.0.1:8188`：
     1. `VHS_LoadVideo` 导入欧美高赞原片（如 103.7K 赞红发女生刮脸毛）；
     2. `SAM2` 节点在第 0 帧点选她手里的旧白刀，自动追踪生成全片 Mask；
     3. `WanVaceToVideo` 输入：`ref_image = product_identity.png`（淡紫色双头刀白底图）+ `control_video = 原片` + `control_mask = SAM2 Mask`；
     4. 导出换好淡紫色双头刀的 3~4 秒无损实操片段，直接丢进 `products/eyebrow_razor_vn/shot_bank/02_action_demo/`，即可被 `02_mix_and_render.py` 批量复用！
