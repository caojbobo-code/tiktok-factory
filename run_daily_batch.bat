@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PORTABLE_PY=%~dp0..\eyebrow-razor-tik-pipeline\.tools\python\python.exe"
if exist "%PORTABLE_PY%" (
    set "PY=%PORTABLE_PY%"
) else (
    set "PY=python"
)
set "SKU=%~1"
if "%SKU%"=="" set "SKU=eyebrow_razor_fulltest"
set "COUNT=%~2"
if "%COUNT%"=="" set "COUNT=50"
echo [零Token本地批处理] 正在为商品线 %SKU% 自动执行增量更新并生成 %COUNT% 条防重成片...
"%PY%" engine\03_local_autopilot.py --sku %SKU% --max-downloads 25 --render-count %COUNT%
echo.
echo 全部完成！成片位于 products\%SKU%\output\
pause
