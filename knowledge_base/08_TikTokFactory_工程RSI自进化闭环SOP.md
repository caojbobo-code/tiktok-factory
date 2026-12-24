# 08 · TikTok Factory 工程级 RSI 自进化闭环 SOP（V1.0）

> 生效日期：2026-12-24 ｜ 适用对象：Antigravity / OpenAI Codex / GrokBot 全员共用
> 核心灵感：AI Change `4.6.1 → 4.6.2` 实用工程级 RSI（**自动报错/摩擦采集 → 自动指纹聚簇归因 → AI 修代码并补永久回归测试 → 人工/交叉把关发布 → 自检采集器本身**）。

---

## 一、为什么我们的项目非常适合做「工程级 RSI」
过去 48 小时内，项目暴露出的 6 类真实故障全部属于**高度可复用、可回归测试的工程/运营摩擦**：
1. 并发写台账覆盖（`task-22491` Zalo 覆盖 `task-22492` C店 Batch 6 达人名单）
2. B店圣诞 `促销日` 开关静默把老 4 品目标 ROI 从 `4.0/4.3` 压到 `2.2–2.9`
3. `WF29E` 半图文卡片 PIL RGBA 低透明光晕直接抹穿 Alpha 形成 3 个黑洞
4. Zalo Web `\u00a0` 不换行空格绕过系统词过滤 + 虚拟滚动 `.nth(14)` 点击超时
5. `WF17` 遇到 Gemini 返回纯字符串 `diagnoses` 触发 `AttributeError`
6. E盘素材库混入跨品杂片（13K 红帽旧片、厨房锅具片）导致 2 条成片需人工拦截

这些故障一旦进入 **RSI 闭环**，就能实现：**同一个坑最多踩 1 次，踩完自动变成 1 条永久回归测试（0 美元运行，秒级拦截）。**

---

## 二、5 层闭环架构（已全部落地代码）

| 层级 | 模块文件 | 核心职责 | Token 消耗 |
| :--- | :--- | :--- | :---: |
| **L1 报错与摩擦采集层** | `engine/rsi_telemetry.py` | 多进程安全 SQLite WAL (`config/rsi_telemetry.db`)；SHA-1 根因指纹自动去重计数；**已修 Bug 复发自动翻红 `regressed`**；绝不反抛异常影响主业务 | **$0** |
| **L2 零成本巡检与诊单层** | `workflows/wf_rsi_triage_agent.py` | 扫描 `Zalo 15s`、`WF0`、`C店台账`、`07b 审片库`、`发布队列` 等活日志 + 运行采集器自检 + 跑完整回归套件 → 输出 `tri_agent_hub/shared_files/RSI_自进化每日诊单_latest.md` | **$0** |
| **L3 永久回归防退化层** | `tests/test_rsi_regression_suite.py` | 12+ 条纯本地离线测试（含 6 线程并发压测采集器本身、C店 0 广告户红线、台账并发合并、Zalo 意图标号识别、半图文 0 黑洞像素检测、AI 前缀封杀） | **$0** |
| **L4 绿区自动修 × 交叉验收层** | Antigravity ↔ Codex (`tri_agent_hub`) | 仅对 `AUTO_FIX_GREEN` 问题生成补丁 + 必补至少 1 条回归测试；`py_compile` + 全套回归测试 100% 通过后才允许 `git push` | 按需 |
| **L5 红区老板一票把关层** | Boss Human Gate | 任何涉及资金、广告、价格、红线、风控的项强制标记 `HUMAN_GATE_RED`，只报诊单与方案，**严禁 AI 擅自改动** | 人工拍板 |

---

## 三、红绿区硬性边界（L0 绝对安全红线）

### 🟢 绿区 (`AUTO_FIX_GREEN`) — 允许 AI 诊断 → 写补丁 → 补测试 → 交叉验收集成
- DOM 选择器漂移 / 超时保护（如 Zalo 虚拟滚动、按钮改文案）
- 并发文件读写原子合并（如 `_save_ledger` merge-on-save）
- 图像/视频渲染缺陷（Alpha 黑洞、字距裁切、FFmpeg 兼容、杂片黑名单）
- 文本清洗与意图识别（`\u00a0`、越南语缩写 `Lượt th` 匹配、违禁旧价过滤）
- 采集器/日志系统自身健壮性修复（并发丢日志、重复计数、DB 膨胀清理）

### 🔴 红区 (`HUMAN_GATE_RED`) — 只采集预警，严禁 AI 自动改代码或自动执行
- **C店 (`Góc Nhà Của Nàng`) 广告户 0 触碰红线**（含一切 `ads.tiktok.com`、`gmv_max` URL/开关）
- 任何 **GMV Max 预算加注、ROI 下限调低、促销日开关修改**
- 任何 **商品售价、折扣深度、达人佣金率、免费样品自动审核放行**
- 任何 **滑块 / CAPTCHA / 风控验证绕过**（严格遵循人工介入铁律）

---

## 四、铁律：1 个真 Bug = 1 条永久回归测试
今后只要 Antigravity 或 Codex 修复任何一个线上故障，必须同时做到：
1. 在对应工作流接入 `rsi_telemetry.record_event(...)` 或修复根因代码；
2. 在 `tests/test_rsi_regression_suite.py` 追加至少 **1 条可离线秒跑的回归测试**；
3. 调用 `rsi_telemetry.mark_resolved(fingerprint, resolution_note, regression_test)` 闭环销号；
4. 若未来新版本改动导致该 Bug 复发，采集器会自动把状态从 `fixed` 翻回 `regressed` 并置顶报警！

---

## 五、标准执行命令
```powershell
# 1. 一键跑自检 + 全部回归测试 + 活日志扫描 + 生成最新诊单（0 Token，约 3 秒）
python -u d:\tk视频工作站\workflows\wf_rsi_triage_agent.py

# 2. 单独运行永久回归测试套件
python -u -m unittest d:\tk视频工作站\tests\test_rsi_regression_suite.py -v
```

---

## 六、当场遇错当场迭代 & 浏览器「慢稳优先」升级（2026-12-24 老板实盘复盘新增）
> 根因复盘：2026-12-24 下午 `WF3F` 在 18 秒内连续高频调用近 100 次联盟 API 且 0 间隔连刷 25 个达人详情页，触发 TikTok 拼图滑块导致页面灰屏骨架卡死；且多处脚本采用 `domcontentloaded`/`commit` + 短 `sleep`，在代理网络延迟时网页还没加载完就动手引发误判与假空记录。

### 新增 4 条硬工程门禁（已写入 `workflows/cdp_lock.py` + `test_22` 永久锁死）
1. **统一真就绪门禁 (`goto_and_wait_ready` / `wait_page_ready`)**：每次打开或切页，必须等到骨架屏/加载圈可见数量归 `0` + 页面正文达到下限 + 关键业务锚点文字真正出现 + 1.5–2.0 秒稳态停顿后，才允许执行读取或点击；遇慢网仅温和重试 1 次，超时直接退出绝不盲点。
2. **慢稳节流优先（防风控 > 拼速度）**：`WF3F` API 间隔拉宽至 `1.2–3.0s` 抖动、每轮仅轮询 2 个关键词与 `≤18` 条预检、每轮详情页采集封顶 `8` 人且达人之间随机停顿 `8–14s`。
3. **滑块秒熔断 + 0 假空污染**：`has_captcha()`（纯只读检测，严禁绕过）一旦命中有拼图/验证弹窗，当场 `break`、写 6 小时冷静期、保留该达人待后续再采（不写入 `zalo: ""` 污染台账）。
4. **遇错当场记账 + 当场修补**：`wait_page_ready()` 遇到超时或滑块会 **0 秒延迟实时写入 `config/rsi_telemetry.db`**；任何脚本执行期自己撞见的绿区工程问题，**当场改代码 + 补测试 + 推 GitHub**，不等 3 小时定时巡检再滞后修复！
