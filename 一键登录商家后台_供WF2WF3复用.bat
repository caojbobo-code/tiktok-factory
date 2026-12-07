@echo off
chcp 65001 >nul
echo 正在打开 WF2/WF3 专用 Chrome（登录一次 seller-vn.tiktok.com 后关闭此窗口即可永久免登录）...
start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" --user-data-dir="d:\tk视频工作站\config\seller_browser_profile" "https://seller-vn.tiktok.com/affiliate/creator?shop_region=VN"
