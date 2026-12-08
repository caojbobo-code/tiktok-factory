@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "PY=python"
if exist "..\eyebrow-razor-tik-pipeline\.tools\python\python.exe" (
    set "PY=..\eyebrow-razor-tik-pipeline\.tools\python\python.exe"
)
if exist ".venv\Scripts\python.exe" (
    set "PY=.venv\Scripts\python.exe"
)

echo ========================================================
echo   TikTok Factory Web UI 启动中...
echo   本机访问: http://127.0.0.1:8788
echo   局域网/另一台电脑访问: http://<本机局域网IP>:8788
echo ========================================================
start "" http://127.0.0.1:8788
"%PY%" web\app.py --host 127.0.0.1 --port 8788
pause
