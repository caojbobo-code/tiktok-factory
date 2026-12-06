@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Starting Tri-Agent Hub (Antigravity x Codex x GrokBot) on http://127.0.0.1:8799 ...
start "" http://127.0.0.1:8799
python -u tri_agent_hub\hub_web.py --host 127.0.0.1 --port 8799
pause
