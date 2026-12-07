@echo off
chcp 65001 >nul
echo 正在打开 WF2/WF3/WF5 专用 Chrome（登录 seller-vn.tiktok.com 后【请不要关闭此 Chrome 窗口，最小化即可】，机器人会直接接管这个已登录窗口，零弹窗）...
start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="d:\tk视频工作站\config\seller_browser_profile" "https://seller-vn.tiktok.com/ads-creation/manage-analyze?origin=SC_ads_tab_button_PC&mpa=1&shop_region=VN&reporting_type=video"
