# 10 · Antigravity Remote Agent 云端副脑接入与分工 SOP

> 生效日期：2026-12-24 ｜ 对应仓库：`caojbobo-code/tiktok-factory`（`main` 分支）

## 一、定位分工（本地执行脑 × 云端研发/策划副脑）

| 维度 | 本地 Windows 4080 主机（执行层） | Google 云端 Remote Agent（副脑层） |
| :--- | :--- | :--- |
| **核心职责** | B/C/D 店真实浏览器操作、Zalo 15s 秒回（`0789.350.721`）、RTX 4080 视频混剪与审片、`WF0` 7×24 守护 | 手机/网页随时派单修 Bug、跑 `tests/test_rsi_regression_suite.py` 回归测试、交叉代码验收、利润核算、批量越南语脚本/话术生成、D店文华定价与妙手 ERP Excel 生成 |
| **严禁越界** | 严禁触碰 C 店广告户；严格遵守慢稳节流与网页真就绪门禁 | **严禁上传或配置店铺 Cookie / 住宅代理密码**；云端沙盒不操作本土店后台浏览器 |

## 二、老板 1 分钟绑定步骤
1. 打开 Antigravity 桌面客户端、手机 App 或网页 [antigravity.google.com](https://antigravity.google.com)。
2. 点击 **New Project → Remote → From GitHub repo**，绑定 **`caojbobo-code/tiktok-factory`**，分支选 **`main`**。
3. 在云端项目的 Setup Script（或对话中执行 `/env-setup`）填入并执行：
   ```bash
   bash scripts/remote_env_setup.sh
   ```
4. 脚本会在 ~10 秒内自动装好 `requirements-remote.txt`（`pillow / numpy / openpyxl / requests / pydantic`）并跑通全套离线回归测试。

## 三、云端与本地同步流（防冲突）
1. **手机/网页在 Remote Agent 派活** → 云端改代码/出 Excel/写文案 → 跑通 `python3 -m unittest tests/test_rsi_regression_suite.py -v` → 推送至 GitHub（建议提分支或直接 commit 到 `main`）。
2. **本地 Windows 主机同步**：本地总控在下一轮操作前执行 `git pull --rebase origin main`，最新脚本与配置自动生效。
3. **敏感信息边界**：API Key 若需给云端用，只能填在 Remote Project 的 **Secrets / Environment Variables** 中，严禁写进 Git 仓库。
