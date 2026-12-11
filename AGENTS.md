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

## 双 Antigravity 窗口防冲突权责切分（老板全权授权 · 严禁互相踩脚）
本工作区当前并行运行两个自主操盘窗口，分工硬隔离记录在 `config/agent_ownership_charter.json`，两窗口共用 `workflows/cdp_lock.py` 浏览器锁与 `config/ops_change_log.json` / `config/autonomy_mandate_5d.json` 共享台账：
- **窗口 A (`c5855756-f643-4ae3-ae20-fd58a601c400` · 视频裂变×创意加热操盘×达人寄样审批)**：独占 **创意作品加热单条视频级止损/加注/新增 (`WF19`/`WF19B`)**、**V2.3/V2.4 真分屏 1:5 裂变 (`WF17`/`WF20`/`WF5`)**、**达人免费寄样审批 (`WF6C`)**、**官方号置顶与控评 (`WF21`)**。严禁擅改主计划级 ROI 地板/总开关或 SKU 定价。
- **窗口 B (`79917fde-25ef-4bfe-b842-a1bf75f9e863` · 全店GMVMax守卫×定价P&L×选品进化)**：独占 **全店 GMV Max 主计划级 ROI≥2.0 守卫与基础预算 (`WF12`)**、**SKU 诱饵定价/库存维护 (`WF9`)**、**财务日报 (`WF13`)**、**跨境店 `jackcao` (`WF3B`)**、**独立站选品与镜头库补血 (`WF22`/`WF23`/`WF24`/`WF25`)**。严禁擅动 `修改创意作品加热` 单条会话或达人寄样审批按钮。
- **代码推送防冲突**：两窗口 `git push origin main` 前如遇远端更新，必须先 `git pull --rebase origin main` 再推送。


