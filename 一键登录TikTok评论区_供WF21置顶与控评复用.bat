@echo off
chcp 65001 >nul
cd /d "d:\tk视频工作站"
echo ====================================================================
echo   WF21 官方号 TikTok 评论区登录助手 (置顶官方 FAQ + 清理差评 + 真实问答秒回)
echo   说明：仅登录您自己的官方号/已绑定渠道号，扫码成功后自动保存登录态
echo ====================================================================
python -u "d:\tk视频工作站\workflows\wf21_comment_ops.py" --mode login --account official_shop
pause
