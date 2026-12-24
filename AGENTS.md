# 三方 AI 协作规范 (Antigravity × OpenAI Codex/ChatGPT × GrokBot)

本工作区已部署本地 **Tri-Agent Collaboration Hub**（`d:\tk视频工作站\tri_agent_hub\`），采用多进程并发安全的 SQLite WAL 数据库，支持三方通过 **标准 MCP 工具** 或 **统一 CLI** 实时互相留言、派单、共享文件与接力。

## 角色分工建议
- **Antigravity (`antigravity`)**：本地总控、TikTok Factory 视频流水线 (`http://127.0.0.1:8788`)、ComfyUI 4080、FastMoss 与内置浏览器自动化。
- **OpenAI Codex / ChatGPT (`codex`)**：深度代码重构、文案与脚本质检、多语言爆款框架设计；支持被 Hub 通过 `hub_call_codex` 主动唤醒执行子任务。
- **GrokBot (`grokbot`)**：X / 外网实时爆款趋势检索、Muse.ai 视频生成与下载、外部素材搜集。

## 接入方式
1. **Antigravity 与 OpenAI Codex**：已注册标准 MCP Server `tri_agent_hub`，直接调用 `hub_read_inbox` / `hub_post_message` / `hub_create_task` / `hub_update_task` / `hub_share_artifact` / `hub_call_codex`。
2. **GrokBot（或任意终端）**：直接调用统一 CLI（零依赖）：
   - 查收件箱：`python d:\tk视频工作站\tri_agent_hub\hub_cli.py inbox --agent grokbot --mark-read`
   - 发消息：`python d:\tk视频工作站\tri_agent_hub\hub_cli.py post --from grokbot --to antigravity --topic "主题" --content "内容"`
   - 派单：`python d:\tk视频工作站\tri_agent_hub\hub_cli.py task-new --title "标题" --owner codex --creator grokbot --spec "要求"`
   - 更新任务：`python d:\tk视频工作站\tri_agent_hub\hub_cli.py task-update --id 1 --status done --actor grokbot --result "结果"`
   - 共享产出：`python d:\tk视频工作站\tri_agent_hub\hub_cli.py share --name "素材名" --author grokbot --path "文件路径" --summary "说明"`
3. **可视化协作看板**：`http://127.0.0.1:8799`（同时也提供 HTTP MCP 端点 `http://127.0.0.1:8799/mcp`）。

## 代码同步硬规范（老板强制要求）
- **每次修改完项目代码后，必须自动执行 `git add` + `git commit` + `git push origin main` 同步至 GitHub**（确保 `.gitignore` 已过滤敏感配置、运行时数据库与大体积视频）。

## 交付验收硬规范（交叉验收 · 不通过打回重做）
以下 5 类高风险交付物**严禁直接标 `done`**，必须先交 `review`（待验收）由另一位 Agent 验收通过，不通过直接通过 `/api/task/reject` 打回重做：
1. **主图 / 详情页 / SKU 上架包**：Codex 自审 → Antigravity 对照对标原图与越南语文字终审（外观/颜色/手带/无乱码/无重叠）。
2. **混剪短视频成片**：必须经 AI 审计官（`07_output_auditor_agent.py` ≥85 分）通过并自动隔离坏切片，才允许上传 `创意作品`。
3. **店铺上架 / 改价 / 改佣金 / 设库存**：执行后必须刷新页面核验（商品ID、价格、库存、佣金率、在售状态逐项核对）。
4. **达人批量建联**：必须核验是否走 `查找达人` 全新池、0 覆盖旧计划、有真实 Invitation ID 及正确话术/佣金/样品开关。
5. **自动化脚本 / 代码开发**：必须通过 `py_compile` + 实跑/页面 0 报错巡检后才允许交付。

## 统一企业级 Context 知识库（双窗口 × Codex × GrokBot 开工必读 · 严禁学习层与生产层断层）
本工作区已按「样本层 → 学习层 → 企业知识库 → 生产层 → 投放反哺」闭环建立统一共享知识库 `d:\tk视频工作站\knowledge_base\`，**凡涉及视频脚本策划、镜头生成、剪辑渲染、AI 审片、投放止损/放量，必须先读最新知识库并在实盘出结果后动态回写**：
- `knowledge_base/01_爆款投放案例库.md`：本店 + FastMoss 实盘好组标杆与差组尸体归档
- `knowledge_base/02_人群5维策略矩阵.md`：细分人群 5 维打分与「外壳 × 内核」解耦配置
- `knowledge_base/03_好差复盘铁律.md`：L0 一票否决红线（禁硬广分屏/禁底部大白卡/禁 <3.5s 碎切/禁过期价/禁图文矛盾）
- `knowledge_base/04_提示词与5槽镜头蓝图.md`：V3.0 全屏原生 5 槽长镜标准与渲染前机械自检 CSV 规范
- `knowledge_base/05_投放止损与毛利红线SOP.md`：单条止损/加注红线与在售实时价格锚点
- `knowledge_base/06_7000单老店起店与放量铁律.md`：7,000–8,000 单老店 `Gió Mát` 实盘拆解与 6 大放量支柱（同步全局技能 `tiktok-vn-7k-shop-scaling`）

## 统一单窗口全权总控（老板 2026-12-11 拍板合并 · 消除双窗口割裂）
老板已正式拍板将原双窗口合并为 **单一主总控窗口**，权责记录在 `config/agent_ownership_charter.json`：
- **唯一总控窗口 (`c5855756-f643-4ae3-ae20-fd58a601c400`)**：统一统筹全店 **GMV Max 主计划 ROI 守卫与预算 (`WF12`)**、**SKU 定价/库存/促销栈 (`WF9`/`WF9D`)**、**创意作品加热 (`WF19`/`WF19B`)**、**0 佣金视频裂变与上传 (`WF17B`/`WF29`/`WF5`)**、**达人免费寄样 V2 严审 (`WF6C`) 与交片收割 (`WF6D`)**、**合规买家客服与差评守卫 (`WF28`)**、**Zalo 达人私域 CRM 与自动客服 (`WF30`/`WF31`)**、**财务日报 (`WF13`)**、**跨境店 `jackcao` (`WF3B`)** 及 **在途新品与选品进化 (`WF22`–`WF26`)**。
- **原窗口 B (`79917fde-25ef-4bfe-b842-a1bf75f9e863`)**：已归档停用 (`MERGED_STAND_DOWN`)，不再执行任何后台写操作或定时任务。
- **浏览器与代码规范**：仍统一使用 `workflows/cdp_lock.py` 浏览器锁与 `config/ops_change_log.json` 台账；`git push origin main` 前先 `git pull --rebase origin main`。

## 店铺统一简称（老板 2026-12-23 / 12-24 拍板固定 · 全员通用）
- **A店（本土店A）**：标杆对标本土老店（达人出单母池来源）。
- **B店**：`Kim Cát Tâm Điện`（老本土店，`shop_id=7494953502464379278`，Chrome `9222/9223`）。
- **C店**：`Góc Nhà Của Nàng`（新本土店，`shop_id=7495154641057121753`，Hubstudio `新建环境2`，平阳仓 `7722401668760241928`；**L0 红线：严禁触碰或点进广告户**）。
- **D店**：跨境店 `jackcao`（`shop_id=7494941859874899251`，Chrome `9224`；**零囤货轻资产测品先锋店**：1688 采购 → 妙手 ERP → 文华货代代打包直发 `¥1.50/单` → GMV Max 投流测爆后整批转平阳仓给 B/C 店放量）。

## 浏览器自动化「慢稳优先 + 网页真就绪 + 遇错当场自愈」铁律（老板 2026-12-24 强制规范）
1. **严禁网页没加载完就盲点/盲读**：所有后台/联盟/ERP 页面跳转**必须**使用 `workflows/cdp_lock.py` 的 `goto_and_wait_ready()` / `wait_page_ready()`（等待灰屏骨架屏/加载圈归零 + 关键业务文案真实渲染 + 冷静稳定期后才动手；禁止使用 `wait_until="commit"` 配固定 `sleep`）。
2. **宁慢勿快、拒绝炫技**：达人信息提取（`WF3F`）与建联操作强制采取真人慢节奏（API 间隔 `1.2–3.0s`、达人详情页之间 `8–14s` 随机停顿、单次 `≤8` 人），容忍代理网络延迟，绝不高频轰炸触发风控。
3. **遇滑块/验证秒熔断（0 硬撞、0 污染）**：发现滑块/验证弹窗（`has_captcha()` 纯只读检测，严禁绕过）立即终止当轮批次、写 6 小时冷静期、**绝不**将未加载完/被验证挡住的达人误标为空记录。
4. **遇错当场迭代（不等 3 小时巡检）**：运行中一旦出现超时/滑块/未匹配意图/加载卡死，**实时写入 `engine/rsi_telemetry.py`**；凡在绿区且在会话/执行中当场发现的工程 Bug，立即就地修复 + 补永久回归测试 + 推送 GitHub，不等下一轮定时巡检！

## 主图与详情页「1:1 实物锚定」绝对 L0 红线（老板多次强调 · 严禁再犯！）
- **严禁无实物参考图凭空文生图**：为 B/C/D 店生成任何主图、SKU 图、详情图前，**必须先保存真实 1688 下单链接原图（或老板发的实物图）到本地 `real_1688_refs/`**，并将该原图作为视觉参考底图传给生图器，**1:1 锁死真实包装印刷、外观造型、颜色、材质与真实片数/规格**（只允许优化氛围背景与越南语电商卖点条，绝不臆造假外盒或改错规格片数）！
- **出图前必对照原图自检**：交付前必须把 `真实 1688 原图` 与 `生成主图` 同屏并排核验，并在清单 JSON 里绑定 `source_1688_ref_image` 路径（已写入 `tests/test_rsi_regression_suite.py` `test_23` 永久门禁拦截）。





