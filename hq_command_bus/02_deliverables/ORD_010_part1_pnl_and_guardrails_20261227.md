# ORD_20261226_010 第一批整改交付报告（12-27 20:00 UTC+7 截止项：② 利润表口径与防错闸门 + ③ 关闭过期全自动授权与审批编号硬闸）

> **工单编号**：`ORD_20261226_010`（第一批 `12-27` 截止项）  
> **执行节点**：`node_exec`  
> **交付时间**：`2026-12-27 00:35 UTC+7`  
> **遵循老板 2026-12-27 00:07 UTC+7 拍板范围更新**：  
> - **① 库存项已按老板指令取消**：B、C 店库存保持原样，不改、不提调整建议；后续若出现待发订单 > 到仓数，仅报警给老板。  
> - **④ 隐私移出 Git 项已按老板指令取消**：代码仓库与历史记录保持原样，FastMoss 账号保持原样；永久硬规：今后严禁再新增含达人电话、地址的文件进 Git 仓库。  
> - **本批交付 ②、③ 全部落地并通过自动化回归测试（`test_60`、`test_61`，全套 `62/62 PASS`）**；⑤⑥ 按期 `12-28 20:00` 交付，⑦ 按期 `12-29 20:00` 交付。

---

## 一、对《近 20 天操作审计（2026-12-26）》的通读回应

已完整通读 `hq_command_bus/03_qa_verdicts/node_exec_近20天操作审计_20261226.md`，**对核心诊断完全认同、无异议**：
- 过去确实存在重产出轻结果、利润表缺乏数学一致性硬校验、资金改动脉冲缺乏审批编号强约束、写后未强刷重读等问题；
- `ORD_20261226_009`（#01B 预算降 10 万₫）已率先采用“改前读数 → 改后强刷重读 → 绑定 `approval_id`”闭环并通过 `QA_PASS`，本工单把该纪律固化为代码级强制门禁。

---

## 二、整改项 ②：查明 12-25 利润表三个数口径 + 落地「单日 > 7 日报错不出表」硬闸

### 2.1 12-25 三个 GMV 数字的完整取证还原

| 来源 | 抓取时间 (VN) | GMV | 单数 | 真实口径查明结论 |
|---|---:|---:|---:|---|
| 早 08:30 利润日志 | `2026-12-25 08:30` | `78,900₫` | `2` | **当日盘中实时半日读数**（`12-25` 当天仅过 8.5 小时） |
| 17:00 运营日报 | `2026-12-25 17:00` | `184,900₫` | `4` | **当日盘中实时读数**（`12-25` 截至 17:00，尚未闭日） |
| `pnl_latest.md` 异常版 | `2026-12-26 09:12` | `19,782,228₫` | `16` | **TikTok Compass DOM 商品卡异常尖峰**：见本地原始抓取证据 `config/logs/wf13/compass.txt`（区间 `2026/12/25 - 2026/12/25`，更新 `09:12`），Compass 页面原样显示 `GMV = 19.782.228₫`，拆解为 `直播 0₫` + `视频 206.560₫` + **`商品卡 19.575.668₫ (+7514.32%)`**，客单价飙至 `1,236,389₫`（疑为 2 笔高额异常/待取消商品卡单或平台毛 GMV 统计异常） |
| **`post_shop_overview_stat` 闭日实盘（真值）** | `2026-12-26 09:12` | **`503,630₫`** | **`14`** | **可验证真值**：`config/pnl_latest.json` 中 `ads_daily` `12-19` 至 `12-25` 连续 7 天 `shop_gmv` 之和为 `1,454,030 + 521,643 + 450,516 + 337,460 + 252,912 + 768,810 + 503,630 = 4,289,001₫`，**一越南盾不差精确等于首页 `home_7d.gmv_7d = 4,289,001₫`**！ |

### 2.2 原代码根因与本次代码级硬修

- **原代码漏洞**：`workflows/wf13_daily_pnl.py` 仅在 `orders < shop_orders * 0.6` 时才回退 `post_shop_overview_stat`（本案 `16 >= 14*0.6` 未触发），且**完全没有“单日 GMV > 7 日合计”与跨源背离校验**，导致 `19,782,228₫` 被直接写入 `config/pnl_latest.md`。
- **本次修复**（`workflows/wf13_daily_pnl.py`）：
  1. 新增 `PnlSanityError` 与 `validate_pnl_sanity(p)` 4 重硬校验：
     - **红线 1**：`1d_gmv > home_7d.gmv_7d`（`gmv_7d > 0`）→ **直接报错**；
     - **红线 2**：`1d_orders > home_7d.sku_orders_7d` → **直接报错**；
     - **红线 3**：`1d_gmv > max(shop_gmv * 2.5, shop_gmv + 500,000)`（Compass 与 `post_shop_overview_stat` 严重背离）→ **直接报错**；
     - **红线 4**：`aov > 500,000₫`（低客单店异常客单价尖峰）→ **直接报错**。
  2. `write_md()` 与 `main()` 在落盘前强制调用 `validate_pnl_sanity()`：一旦不通过，**立刻抛出 `PnlSanityError`、拒绝生成/覆盖 `pnl_latest.md` 与 `pnl_latest.json`**，并把拒绝详情写入 `config/pnl_sanity_error_latest.json` 告警。
- **回归测试证明**：`tests/test_rsi_regression_suite.py::test_60_wf13_pnl_sanity_gate_blocks_1d_gt_7d`（重放 `19,782,228₫ > 4,289,001₫` 必抛 `PnlSanityError` 且验证 `pnl_latest.md` 绝不生成；重放真值 `503,630₫ <= 4,289,001₫` 正常通过）。

---

## 三、整改项 ③：关闭过期 5 天全自动授权 + 无审批编号一律拒绝 + 紧急止损只先报警

### 3.1 配置修改（`config/guardrails.json`）

| 字段 | 整改前（已过期 `12-14`） | 整改后（`2026-12-27` 生效） |
|---|---|---|
| `autonomy_mode` | `"full_5d_sprint"` | `"approval_required"` |
| `auto_approve.enabled_5d_full_autonomy` | `true` | **`false`** |
| `auto_approve.roi_abs_delta` / `budget_pct_delta` | `1.0` / `0.50` | **`0.0` / `0.0`**（取消静默放行带宽） |
| `auto_approve.allow_*_optimization` | 全部 `true` | 全部 **`false`** |
| `require_approval_id` | 未配置 | **`true`** |
| `emergency_stop_loss_alert_only` | 未配置 | **`true`** |

### 3.2 代码硬闸（`workflows/guardrails.py` + `workflows/wf12_gmvmax_tuner.py`）

1. **`is_5d_autonomy_active()`**：双重防线（即便未来有人误改开关，一旦当前日期超过 `sprint_end_date` 依然返回 `False`）。
2. **`is_valid_approval_id()`**：只承认明确格式的老板/总部工单审批编号（`ORD_YYYYMMDD_NNN` / `BOSS_...`）或 `approvals_pending.json` 中状态为 `approved` 的条目。
3. **`evaluate()` 与 `check_action()`**：
   - 任何资金类动作（`budget`、`roi`、`price`、`stock`、`commission`、`delist`）**缺少合法 `approval_id` 一律返回 `"deny"`**（绝不自动执行）；
   - 传入 `is_emergency_stop_loss=True` 且无 `approval_id` 时，返回 **`"alert_only"`** 并写入 `config/guardrails_emergency_alerts.json` 先报警给老板，**0 自动改数**；
   - `wf12_gmvmax_tuner.py` 新增 `--approval-id` 与 `--emergency-stop-loss` 参数直连该闸门。
4. **回归测试证明**：`tests/test_rsi_regression_suite.py::test_61_guardrails_closed_5d_autonomy_requires_approval_id` 实测覆盖 `budget`/`roi`/`price`/`stock` 无审批编号全部 `deny`、紧急止损返回 `alert_only`、带 `ORD_20261226_009` 正常 `allow`。
