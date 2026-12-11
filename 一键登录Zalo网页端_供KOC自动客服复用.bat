@echo off
chcp 65001 >nul
echo ====================================================================
echo   Kim Cat Tam Dien - Zalo Web KOC Auto-CS Dedicated Window (CDP 9225)
echo ====================================================================
echo 1. Opening isolated Chrome window on port 9225 -> https://chat.zalo.me/
echo 2. Please scan the Zalo QR code ONCE with your phone.
echo 3. Keep this window open (minimized is fine) for 7x24 KOC auto-reply!
echo.
python -u d:\tk视频工作站\workflows\wf31_zalo_web_koc_cs.py --open-login --cdp-port 9225
pause
