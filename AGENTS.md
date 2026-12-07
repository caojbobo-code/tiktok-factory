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

