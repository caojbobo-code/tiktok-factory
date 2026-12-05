@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PORTABLE_PY=%~dp0..\eyebrow-razor-tik-pipeline\.tools\python\python.exe"
if exist "%PORTABLE_PY%" (
    set "PY=%PORTABLE_PY%"
) else (
    set "PY=python"
)
echo ========================================================
echo  TikTok Factory - 本地零Token无人值守监听模式 (24/7 Inbox Watcher)
echo  只需把 FastMoss 导出的 .xlsx/.csv/.txt 拖入 products\商品名\inbox\
echo  系统将自动：达人去重 -^> 无水印下载 -^> 智能切片质检 -^> 6维防重混剪出片
echo ========================================================
"%PY%" engine\03_local_autopilot.py --watch --max-downloads 25 --render-count 30
pause
