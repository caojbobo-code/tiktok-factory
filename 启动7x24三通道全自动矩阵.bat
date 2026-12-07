@echo off
chcp 65001 >nul
cd /d d:\tk视频工作站
start "TKFactory_7x24_Watchdog" /MIN pythonw.exe workflows\wf0_7x24_keepawake_watchdog.py
