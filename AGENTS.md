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

## 防上下文压缩失忆锚点（老板 2026-12-24 强制规范 · 每轮必读永不丢失）
> 长对话自动压缩历史时，本节随 `AGENTS.md` 永久全量注入每轮上下文；完整台账同步持久化在 `knowledge_base/00_老板指令与全局上下文记忆库.md`，每次老板拍板新规则/新目标/新端口必须立刻双写并 `git push`（**严禁写明文密码**）。
- **浏览器固定分工**：
  - **内置浏览器 (`browser` subagent)**：临时交互式查站、FastMoss 人工看图深度勘察或人工验证接管；
  - **Chrome `9222`**：B店 Seller/GMV Max + **FastMoss 自动化 5 波定时抓取 (`WF22B`)**（当前标准版账号 `168****5088`；官网 `https://www.fastmoss.com/zh` → 点粉色 **`注册/登录`** → **`手机号登录/注册`** → **`密码登录` (`+86`)**；必须切 **`越南`**）；
  - **Chrome `9223`**：B店达人联盟（`WF3H` 零寄样 `15%+7%` 锁 `Lv.0–4` 中英双语、`WF3F` 提号、`WF6` IM）；
  - **Chrome `9224`**：D店 `jackcao` + 妙手 ERP（单主类目 `600001 家居用品` 128 叶类目、文华 `¥1.50/单`、Voucher Xtra 标准版 `5.0%`）；
  - **Chrome `9225`**：Zalo Web (`Huy / 0789.350.721`，15s 秒回守护 + 每日 `20–25` 真实加好友)；
  - **Hubstudio `新建环境2`**：C店 `Góc Nhà Của Nàng`（**L0 严禁碰广告户**，免样老板手审）。
- **最新拉满配额与红线（2026-12-27 实时真相锚点 · 绝不靠记忆猜测）**：
  - **指挥体系定型（老板 2026-12-27 12:30 拍板）**：**彻底撤销 Claude (`node_hq`) 总指挥角色并关闭全部群聊总线监听 (`instant_bus_waiter` / `node_exec_poller`)，删除根目录 `CLAUDE.md`**；回归 **「老板直接拍板 + Antigravity 唯一主总控 + Codex 交叉验收 + 独立多模态视觉 Agent 审片」**；永久保留全部工程硬门禁（`guardrails.json` 资金改动审批锁、`write_verifier.py` 强刷重读核实、`wf13` 利润防错闸、`creator_outreach_dedup.py` 30 天防重复建联、`Video Factory V2` 六角色镜头库/限用规则/自动排镜/12 首商用 CC BY 4.0 配乐压低混音/每日 08:00 库存看板，以及 `69/69` 回归测试门禁）。
  - **B店在跑 GMV Max 实时目标 ROI（严禁忘记！）**：老 4 品锁死高保本线并关闭促销日降 ROI（**洗碗布 `4.0` / 洗脸扑 `4.3` / 笔记本支架 `4.0` / `#01B` `3.6`（日预算已按老板批复降为 `100,000₫`）**）；在途新品 **`#N8` (`3.4`) / `#04` (`3.5`) / `#06` (`3.6`)** 全部处于 **已暂停（等平阳仓到货确认）** 状态。
  - **独立视频精工生产线 V2（2026-12-26 老板拍板独立划出）**：代码独立于 `d:\tk视频工作站\video_factory_v2\`，大文件独立于 `E:\TK_Video_Factory_V2\`；老产线 `WF0` 盲产/盲传已通过 `config/legacy_video_pipeline_paused.flag` 暂停；**画面审核全面弃用本地 4080，改为多模态视觉 Agent 在「Step 2 原片入库」与「Step 5 带 TikTok UI 遮罩成片终审」双关把守**；每品首出 3 条样片交老板 10 秒过目放行后才量产，未到仓 (`in_stock: false`) 硬锁禁传。
  - **B店达人建联（2026-12-27 13:03 老板拍板更新）**：老 4 品继续零寄样 `15%+7%`；**周一到仓新品（`#N8/#06/#01B/#04` 4 款在售有库存已切 `free_sample=True` 免费寄样·严锁手动审核 `is_free_sample_auto_review=False` 交老板用新规则批样；`#14 缝隙刷` 当前 B店 0 库存、`#07 削皮刀` B店未上架待老板确认补库/上架）**，按原 `WF3H` 4 轨 12 波 + 3 增压继续批量建联（`1,200–1,800 人/天`）；
  - **B店弱视频优胜劣汰闭环**：每日 `20:30 VN` 运行 `WF19F`（连续 2 天 0 转化 / 已探索低 CTR 死链 / `ROI < 2.2` 自动淘汰止损，严禁触碰 C店/Codex 保护组）；
  - **C店 A店达人清额 & 视频金库**：6 品合包免样手动审（`15%+7%` · Turbo API 优先吃满剩余 `200/500` 名额，**L0 严禁进广告户**）；
  - **D店每日 5 品纯家居蓝海流水线**：每日跑 `wf_d_shop_daily5_home_scout.py`（100% 命中 128 个已开家居叶类目 + 1688 真实实物底图锚定 + 文华 `¥1.50/单` & VXP 标准 `5.0%`）；
  - **Zalo 加人**：3 倍候选池缓冲按真实成功发送计满 **`20–25 人/天`**（6 波错峰防封，月目标 1,000 KOC）；
  - **三店定时汇报**：每日 **`12:00` & `17:00`（北京时间）** 准时输出 B/C/D 运营日报。





