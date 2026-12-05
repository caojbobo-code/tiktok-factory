# One-click ComfyUI + Wan VACE + SAM2 + GGUF setup for RTX 4080 (16GB VRAM)
# Usage: powershell -ExecutionPolicy Bypass -File .\install_comfyui_4080.ps1
$ErrorActionPreference = "Stop"
$TargetDir = "D:\ComfyUI_4080"

Write-Host "=== 1. Cloning ComfyUI into $TargetDir ===" -ForegroundColor Cyan
if (-not (Test-Path $TargetDir)) {
    git clone https://github.com/comfyanonymous/ComfyUI.git $TargetDir
}
Set-Location $TargetDir

Write-Host "=== 2. Creating Python venv & installing PyTorch CUDA + requirements ===" -ForegroundColor Cyan
if (-not (Test-Path "$TargetDir\venv")) {
    python -m venv venv
}
& "$TargetDir\venv\Scripts\python.exe" -m pip install -U pip -i https://pypi.tuna.tsinghua.edu.cn/simple
& "$TargetDir\venv\Scripts\python.exe" -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu124
& "$TargetDir\venv\Scripts\python.exe" -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

Write-Host "=== 3. Installing Custom Nodes (Manager, WanVideoWrapper, GGUF, VHS, SAM2) ===" -ForegroundColor Cyan
$nodes = "$TargetDir\custom_nodes"
Set-Location $nodes
$repos = @(
    "https://github.com/ltdrdata/ComfyUI-Manager.git",
    "https://github.com/kijai/ComfyUI-WanVideoWrapper.git",
    "https://github.com/city96/ComfyUI-GGUF.git",
    "https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite.git",
    "https://github.com/kijai/ComfyUI-segment-anything-2.git"
)
foreach ($r in $repos) {
    $name = ($r.Split("/")[-1]) -replace "\.git$",""
    if (-not (Test-Path "$nodes\$name")) {
        git clone $r
    }
    if (Test-Path "$nodes\$name\requirements.txt") {
        & "$TargetDir\venv\Scripts\python.exe" -m pip install -r "$nodes\$name\requirements.txt" -i https://pypi.tuna.tsinghua.edu.cn/simple
    }
}

Write-Host "=== Done! Download Wan VACE GGUF + umt5_xxl_fp8 from https://hf-mirror.com, then run: ===" -ForegroundColor Green
Write-Host "  $TargetDir\venv\Scripts\python.exe $TargetDir\main.py --listen 127.0.0.1 --port 8188"
