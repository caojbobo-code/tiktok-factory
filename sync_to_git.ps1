# One-click GitHub / Gitee private repo push & sync helper
# Usage:
#   powershell -ExecutionPolicy Bypass -File .\sync_to_git.ps1 -RepoUrl "https://github.com/<你的用户名>/tiktok-factory.git"
param(
    [Parameter(Mandatory=$true)]
    [string]$RepoUrl,
    [string]$Message = "Update tiktok-factory pipeline & SKU profiles"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$PortableGit = "C:\Users\Administrator\.gemini\antigravity\scratch\eyebrow-razor-tik-pipeline\.tools\git\cmd"
if ((Test-Path "$PortableGit\git.exe") -and (-not (Get-Command git -ErrorAction SilentlyContinue))) {
    $env:PATH = "$PortableGit;$env:PATH"
}
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Host "[ERROR] 当前电脑未检测到 Git，请先安装 Git for Windows (https://git-scm.com)。" -ForegroundColor Red
    exit 1
}

if (-not (Test-Path ".git")) {
    git init
    git branch -M main
}

git add .
git commit -m $Message 2>$null
if (-not (git remote | Select-String "^origin$")) {
    git remote add origin $RepoUrl
} else {
    git remote set-url origin $RepoUrl
}

git push -u origin main
Write-Host "已成功推送到私有仓库: $RepoUrl" -ForegroundColor Green
Write-Host "在另一台电脑只需执行: git clone $RepoUrl && pip install -r requirements.txt && .\start_webui.bat" -ForegroundColor Cyan
