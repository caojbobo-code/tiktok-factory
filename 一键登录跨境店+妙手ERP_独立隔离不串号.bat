@echo off
chcp 65001 >nul
title 独立物理隔离 Chrome · 跨境店 jackcao + 妙手 ERP（绝不挤掉本土店）
echo ========================================================================
echo   物理隔离浏览器目录：d:\tk视频工作站\config\crossborder_browser_profile
echo   与本土店 (seller_browser_profile) 及内置浏览器 100%% 隔离，绝不串号/挤掉！
echo ========================================================================
echo.
set "PROF=d:\tk视频工作站\config\crossborder_browser_profile"
if not exist "%PROF%" mkdir "%PROF%"

set "CHROME="
if exist "C:\Program Files\Google\Chrome\Application\chrome.exe" set "CHROME=C:\Program Files\Google\Chrome\Application\chrome.exe"
if "%CHROME%"=="" if exist "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" set "CHROME=C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
if "%CHROME%"=="" if exist "%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe" set "CHROME=%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"

if "%CHROME%"=="" (
  echo [提示] 未在默认路径找到 Chrome，尝试使用 Edge 独立隔离目录打开...
  start "" msedge --user-data-dir="%PROF%" "https://seller.tiktokglobalshop.com/" "https://erp.91miaoshou.com/"
) else (
  start "" "%CHROME%" --user-data-dir="%PROF%" --no-first-run --no-default-browser-check "https://seller.tiktokglobalshop.com/" "https://erp.91miaoshou.com/"
)
echo 已启动独立隔离浏览器，请在此窗口分别登录跨境店 jackcao 与妙手 ERP（登录完保持登录态即可，本土店不受任何影响）。
pause
