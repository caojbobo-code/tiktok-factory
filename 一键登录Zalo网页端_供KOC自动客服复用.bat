@echo off
setlocal
set "ROOT=%~dp0"
set "PROFILE=%ROOT%config\zalo_web_profile"
if not exist "%PROFILE%" mkdir "%PROFILE%"
set "CHROME=C:\Program Files\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" set "CHROME=C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" set "CHROME=C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
echo ====================================================================
echo   Kim Cat Tam Dien - Zalo Web KOC Auto-CS (CDP Port 9225)
echo ====================================================================
echo Opening https://chat.zalo.me/ in dedicated Chrome window...
start "" "%CHROME%" --remote-debugging-port=9225 --user-data-dir="%PROFILE%" --no-first-run --no-default-browser-check --new-window --window-size=1280,860 https://chat.zalo.me/
echo [OK] Zalo Web window launched! Please scan QR code with your phone.
