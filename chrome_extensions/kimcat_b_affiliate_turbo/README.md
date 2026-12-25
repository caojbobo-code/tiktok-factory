# ⚡ KimCat B店达人极速建联助手 (Turbo · MV3 Chrome Extension)

专供 **B店 `Kim Cát Tâm Điện` (`7494953502464379278`)** 的零成本原生接口达人极速建联插件（硬锁校验店铺 ID，严禁在 C店 `Góc Nhà Của Nàng` 运行）。

## 10 秒一次性安装（Chrome 9223）
1. 在 **B 店联盟 Chrome（端口 `9223`）** 地址栏输入 `chrome://extensions` 回车；
2. 打开右上角 **「开发者模式」** 开关；
3. 点击左上角 **「加载已解压的扩展程序」** → 选择文件夹：
   `d:\tk视频工作站\chrome_extensions\kimcat_b_affiliate_turbo`
4. 刷新 B 店联盟页面（`seller-vn.tiktok.com/affiliate/creator`），右下角立刻出现绿色浮标 **`⚡ KimCat B店极速建联`**，点开即可一键极速发包！

## 核心能力（对标并超越妙手 ¥159/月插件）
- **0 元原生接口极速发包**：运行在 TikTok 页面 `MAIN` 世界，直接复用当前登录态签名，**单批 50 人仅 ~10–25 秒发出**（返回真实 `Invitation ID`）；
- **跨渠道 2.9 万+ 本地历史去重**：通过 MV3 后台进程静默联动 `http://127.0.0.1:8788/api/b_affiliate_turbo/*`（不受页面 CSP 限制），秒过滤全部 `outreach_ledger.json` 历史达人；
- **A 店 / 竞品精准名单一键导入**：支持直接粘贴 `@handle` 或下拉一键加载本地高产池，自动解析 `oec_id` 打包直发；
- **L0 安全护栏**：严格锁定 `free_sample=false`（0 寄样）、默认 `15% 标准 + 7% 店铺广告佣金`、发前自动调用 `conflict_check` 剔除重叠（0 覆盖旧计划）、遇滑块/风控秒熔断并通知 `WF0` 同步冷静 3 小时；
- **自动回写三店日报**：每发成功一批自动回写 `outreach_ledger.json`、`wf3h_b_nosample_state.json` 与 `ops_change_log.json`，12:00 / 17:00 B/C/D 运营日报自动计入。
