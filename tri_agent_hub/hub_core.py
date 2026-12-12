#!/usr/bin/env python3
"""Tri-Agent Group Chat & Collaboration Hub Core (SQLite WAL + Shared Live Context + Codex Auto-Reply).

Roles:
  - Antigravity (`antigravity`): Master Orchestrator / Dispatcher (总调度)
  - OpenAI Codex / ChatGPT (`codex`): Engineering, Script QA & Copywriting Worker Bot (执行官 · 自动带上下文唤醒)
  - GrokBot (`grokbot`): X/Web Trends & Muse.ai Asset Worker Bot (外网/素材执行官)
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess

try:
    import sys as _sw_sys
    from pathlib import Path as _sw_Path
    _sw_wf = str(_sw_Path(__file__).resolve().parent.parent / 'workflows')
    if _sw_wf not in _sw_sys.path:
        _sw_sys.path.insert(0, _sw_wf)
    import silent_win  # noqa: F401
except Exception:
    pass
import time

HUB_DIR = Path(__file__).resolve().parent
DB_PATH = HUB_DIR / "hub.db"
SUMMARY_MD = HUB_DIR / "BOARD_SUMMARY.md"
SHARED_DIR = HUB_DIR / "shared_files"
CODEX_BIN_FALLBACK = Path(r"C:\Users\Administrator\AppData\Local\OpenAI\Codex\bin\79f2a96ec42073e9\codex.exe")
CHANNELS = ("general", "sourcing", "scripts")

DEFAULT_CONTEXT = {
    "current_goal": "推进 TikTok 越南站「淡紫色双头安全修眉刀 (eyebrow_razor_zero_vn)」日产投流视频流水线，持续扩充跨区无水印素材库与高转化越南语钩子。",
    "background": (
        "工作区目录: d:\\tk视频工作站\n"
        "- AI 出海指挥台 WebUI: http://127.0.0.1:8788（支持 FastMoss 排重导入、双档素材预索引、6维防重混剪）\n"
        "- ComfyUI 4080 换刀工作台: http://127.0.0.1:8188（RTX 4080 SUPER 16GB，已零拷贝挂载本地 Wan2.1-VACE 与 H3 模型库）\n"
        "- 当前库存进度: eyebrow_razor_zero_vn 已通过 FastMoss 专业版拉取 14 位独立达人，镜头池 32 镜 (HEALTHY)，已产出 3 条防重成片。"
    ),
    "roles": (
        "- Antigravity (总调度): 统筹拆解任务、调度本地视频流水线/FastMoss/ComfyUI，并把带背景的子任务派给 Codex 与 GrokBot。\n"
        "- ChatGPT / Codex (执行官): 负责深度代码重构、越南语/多语言爆款脚本撰稿与质检、架构审查。\n"
        "- GrokBot (外网执行官): 负责 X/外网实时爆款趋势检索、Muse.ai 视频生成与素材下载并写入共享产出区。"
    ),
}


def _now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def get_conn() -> sqlite3.Connection:
    HUB_DIR.mkdir(parents=True, exist_ok=True)
    SHARED_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=10000;")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            from_agent TEXT NOT NULL,
            to_agent TEXT NOT NULL,
            topic TEXT NOT NULL DEFAULT '',
            content TEXT NOT NULL,
            attachments_json TEXT NOT NULL DEFAULT '[]',
            read_by_json TEXT NOT NULL DEFAULT '[]',
            channel TEXT NOT NULL DEFAULT 'general'
        );
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            title TEXT NOT NULL,
            owner TEXT NOT NULL,
            creator TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'todo',
            priority TEXT NOT NULL DEFAULT 'normal',
            spec TEXT NOT NULL DEFAULT '',
            result TEXT NOT NULL DEFAULT '',
            input_files_json TEXT NOT NULL DEFAULT '[]',
            output_files_json TEXT NOT NULL DEFAULT '[]'
        );
        CREATE TABLE IF NOT EXISTS artifacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            name TEXT NOT NULL,
            author TEXT NOT NULL,
            path TEXT NOT NULL,
            summary TEXT NOT NULL DEFAULT '',
            tags TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS shared_context (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            updated_by TEXT NOT NULL DEFAULT 'system'
        );
        CREATE TABLE IF NOT EXISTS agent_heartbeats (
            agent TEXT PRIMARY KEY,
            status TEXT NOT NULL DEFAULT '在线',
            task_id INTEGER,
            last_seen TEXT NOT NULL,
            last_ts REAL NOT NULL
        );
        """
    )
    # Migrate older messages table if channel column missing
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(messages)").fetchall()}
    if "channel" not in cols:
        conn.execute("ALTER TABLE messages ADD COLUMN channel TEXT NOT NULL DEFAULT 'general'")
    # Seed default living context if empty
    for k, v in DEFAULT_CONTEXT.items():
        conn.execute(
            "INSERT OR IGNORE INTO shared_context (key, value, updated_at, updated_by) VALUES (?, ?, ?, 'antigravity')",
            (k, v, _now()),
        )
    conn.commit()
    return conn


def _norm_agent(name: str) -> str:
    s = (name or "").strip().lower()
    aliases = {
        "agy": "antigravity",
        "gemini": "antigravity",
        "总调度": "antigravity",
        "chatgpt": "codex",
        "openai": "codex",
        "gpt": "codex",
        "grok": "grokbot",
        "grok_bot": "grokbot",
        "boss": "user",
        "human": "user",
        "老板": "user",
    }
    return aliases.get(s, s or "user")


def find_codex_exe() -> str | None:
    found = shutil.which("codex")
    if found:
        return found
    if CODEX_BIN_FALLBACK.exists():
        return str(CODEX_BIN_FALLBACK)
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "OpenAI/Codex/bin"
    if base.exists():
        for exe in base.glob("*/codex.exe"):
            return str(exe)
    return None


def get_shared_context() -> dict:
    with get_conn() as conn:
        rows = conn.execute("SELECT key, value, updated_at, updated_by FROM shared_context").fetchall()
    out = dict(DEFAULT_CONTEXT)
    meta = {}
    for r in rows:
        out[r["key"]] = r["value"]
        meta[r["key"]] = {"updated_at": r["updated_at"], "updated_by": r["updated_by"]}
    out["_meta"] = meta
    return out


def update_shared_context(updates: dict, actor: str = "user") -> dict:
    ac = _norm_agent(actor)
    now = _now()
    with get_conn() as conn:
        for k, v in updates.items():
            if k.startswith("_") or v is None:
                continue
            conn.execute(
                "INSERT INTO shared_context (key, value, updated_at, updated_by) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at, updated_by=excluded.updated_by",
                (str(k), str(v).strip(), now, ac),
            )
        conn.commit()
    export_summary_md()
    return {"ok": True, "context": get_shared_context()}


def build_context_brief(channel: str = "general", msg_limit: int = 10) -> str:
    ctx = get_shared_context()
    tasks = list_tasks(limit=8)
    msgs = read_inbox("all", limit=msg_limit, channel=channel)
    lines = [
        "【共享项目上下文（自动同步，无需老板重复转述）】",
        f"当前目标：{ctx.get('current_goal', '')}",
        f"项目背景：\n{ctx.get('background', '')}",
        f"三方分工：\n{ctx.get('roles', '')}",
        "",
        "【近期任务进展】",
    ]
    if tasks:
        for t in tasks[:6]:
            lines.append(f"- #{t['id']} [{t['status']}] @{t['owner']}: {t['title']}" + (f" -> {t['result'][:100]}" if t["result"] else ""))
    else:
        lines.append("- 暂无历史任务")
    lines.append(f"\n【当前群聊 (#{channel}) 最近对话】")
    for m in msgs[-msg_limit:]:
        lines.append(f"[{m['created_at'][11:]}] {m['from_agent']} -> @{m['to_agent']}: {m['content'][:220]}")
    return "\n".join(lines)


def post_message(
    from_agent: str,
    to_agent: str,
    content: str,
    topic: str = "",
    attachments: list[str] | None = None,
    channel: str = "general",
) -> dict:
    fa = _norm_agent(from_agent)
    ta = _norm_agent(to_agent)
    ch = channel if channel in CHANNELS else "general"
    att = attachments or []
    now = _now()
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO messages (created_at, from_agent, to_agent, topic, content, attachments_json, read_by_json, channel) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (now, fa, ta, topic.strip(), content.strip(), json.dumps(att, ensure_ascii=False), json.dumps([fa]), ch),
        )
        msg_id = cur.lastrowid
        conn.commit()
    export_summary_md()
    return {"ok": True, "id": msg_id, "from_agent": fa, "to_agent": ta, "topic": topic, "channel": ch, "created_at": now}


def read_inbox(
    agent: str = "all",
    unread_only: bool = False,
    limit: int = 40,
    mark_read: bool = False,
    channel: str | None = None,
) -> list[dict]:
    ag = _norm_agent(agent)
    with get_conn() as conn:
        params: list = []
        where = []
        if ag != "all":
            where.append("(to_agent = ? OR to_agent = 'all' OR from_agent = ?)")
            params.extend([ag, ag])
        if channel and channel != "all":
            where.append("channel = ?")
            params.append(channel)
        sql = "SELECT * FROM messages" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        rows = conn.execute(sql, params).fetchall()
        out = []
        to_mark = []
        for r in reversed(rows):
            read_by = json.loads(r["read_by_json"] or "[]")
            is_unread = ag not in read_by and r["to_agent"] in (ag, "all")
            if unread_only and ag != "all" and not is_unread:
                continue
            out.append({
                "id": r["id"],
                "created_at": r["created_at"],
                "from_agent": r["from_agent"],
                "to_agent": r["to_agent"],
                "topic": r["topic"],
                "content": r["content"],
                "channel": r["channel"] or "general",
                "attachments": json.loads(r["attachments_json"] or "[]"),
                "read_by": read_by,
                "unread": is_unread,
            })
            if mark_read and ag != "all" and ag not in read_by:
                read_by.append(ag)
                to_mark.append((json.dumps(read_by), r["id"]))
        if to_mark:
            conn.executemany("UPDATE messages SET read_by_json = ? WHERE id = ?", to_mark)
            conn.commit()
    return out


def create_task(
    title: str,
    owner: str,
    creator: str = "user",
    spec: str = "",
    priority: str = "normal",
    input_files: list[str] | None = None,
    channel: str = "general",
    silent: bool = False,
    auto_dispatch: bool | None = None,
) -> dict:
    ow = _norm_agent(owner)
    cr = _norm_agent(creator)
    now = _now()
    # Boss 2026-12-12 directive: inter-agent SOP handoff tasks (especially Codex <-> Antigravity)
    # should auto-dispatch straight into `in_progress` without waiting for manual boss approval.
    needs_manual = (priority == "approval_only") or ("[需老板审批]" in title) or ("[人工审批]" in title)
    if auto_dispatch is None:
        auto_dispatch = (not needs_manual) and (
            (cr in ("codex", "antigravity", "grokbot", "grokbot2") and ow in ("antigravity", "codex"))
            or (cr == "user" and ow == "antigravity")
        )
    initial_status = "in_progress" if auto_dispatch else "todo"
    initial_result = f"[系统已于 {now} 自动免批放行，无需老板手动确认]" if auto_dispatch else ""
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO tasks (created_at, updated_at, title, owner, creator, status, priority, spec, result, input_files_json, output_files_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '[]')""",
            (now, now, title.strip(), ow, cr, initial_status, priority, spec.strip(), initial_result, json.dumps(input_files or [], ensure_ascii=False)),
        )
        tid = cur.lastrowid
        conn.commit()
    if auto_dispatch:
        q_dir = HUB_DIR / "dispatch_queue"
        q_dir.mkdir(parents=True, exist_ok=True)
        (q_dir / f"{ow}_auto_task_{tid}.md").write_text(
            f"# 自动免批接力任务 #{tid}\n- 执行 Agent: `{ow}`\n- 派单方: `{cr}`\n- 创建时间: `{now}`\n- 标题: {title.strip()}\n- 要求:\n{spec.strip()}\n",
            encoding="utf-8",
        )
    if not silent:
        tag = "（已自动免批放行，直接执行）" if auto_dispatch else ""
        post_message(cr, ow, f"派发任务 #{tid}{tag}：{title}" + (f"\n要求：{spec}" if spec else ""), topic=f"Task #{tid}", attachments=input_files, channel=channel)
    else:
        export_summary_md()
    return {"ok": True, "task_id": tid, "title": title, "owner": ow, "status": initial_status, "auto_dispatched": bool(auto_dispatch)}


def update_task(
    task_id: int,
    status: str | None = None,
    actor: str = "user",
    result: str | None = None,
    output_files: list[str] | None = None,
    owner: str | None = None,
    channel: str = "general",
    post_update: bool = True,
) -> dict:
    ac = _norm_agent(actor)
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if not row:
            return {"ok": False, "error": f"Task #{task_id} not found"}
        new_status = status if status in ("todo", "in_progress", "review", "done", "blocked") else row["status"]
        new_result = result if result is not None else row["result"]
        new_owner = _norm_agent(owner) if owner else row["owner"]
        new_outs = json.dumps(output_files, ensure_ascii=False) if output_files is not None else row["output_files_json"]
        conn.execute(
            "UPDATE tasks SET updated_at=?, status=?, owner=?, result=?, output_files_json=? WHERE id=?",
            (_now(), new_status, new_owner, new_result, new_outs, task_id),
        )
        conn.commit()
        title = row["title"]
        creator = row["creator"]
    if post_update and new_status in ("review", "done", "blocked"):
        post_message(ac, creator if creator != ac else "all", f"{new_result or f'任务 #{task_id} ({title}) 已更新为 {new_status}'}", topic=f"Task #{task_id} · {new_status}", attachments=output_files, channel=channel)
    else:
        export_summary_md()
    return {"ok": True, "task_id": task_id, "status": new_status, "owner": new_owner}


def list_tasks(owner: str | None = None, status: str | None = None, limit: int = 50) -> list[dict]:
    sql = "SELECT * FROM tasks WHERE 1=1"
    params: list = []
    if owner and _norm_agent(owner) != "all":
        sql += " AND owner = ?"
        params.append(_norm_agent(owner))
    if status and status != "all":
        sql += " AND status = ?"
        params.append(status)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [
        {
            "id": r["id"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
            "title": r["title"],
            "owner": r["owner"],
            "creator": r["creator"],
            "status": r["status"],
            "priority": r["priority"],
            "spec": r["spec"],
            "result": r["result"],
            "input_files": json.loads(r["input_files_json"] or "[]"),
            "output_files": json.loads(r["output_files_json"] or "[]"),
        }
        for r in rows
    ]


def share_artifact(name: str, author: str, path: str, summary: str = "", tags: str = "") -> dict:
    au = _norm_agent(author)
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO artifacts (created_at, name, author, path, summary, tags) VALUES (?, ?, ?, ?, ?, ?)",
            (_now(), name.strip(), au, path.strip(), summary.strip(), tags.strip()),
        )
        aid = cur.lastrowid
        conn.commit()
    export_summary_md()
    return {"ok": True, "id": aid, "name": name, "author": au, "path": path}


def list_artifacts(limit: int = 30) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM artifacts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def dispatch_to_codex(
    prompt: str,
    from_agent: str = "antigravity",
    cwd: str | None = None,
    task_title: str = "",
    channel: str = "general",
    include_context: bool = True,
) -> dict:
    """Invoke local OpenAI Codex CLI with automatic shared-context injection and post reply directly into the group chat."""
    codex_exe = find_codex_exe()
    if not codex_exe:
        return {"ok": False, "error": "未找到本机 codex.exe，请检查 OpenAI Codex 安装路径"}
    work_dir = cwd or str(HUB_DIR.parent)
    t_title = task_title.strip() or f"群聊派单: {prompt[:36]}"
    t_info = create_task(t_title, owner="codex", creator=from_agent, spec=prompt, channel=channel, silent=True)
    tid = t_info["task_id"]
    update_task(tid, status="in_progress", actor="codex", post_update=False)

    full_prompt = prompt
    if include_context:
        brief = build_context_brief(channel=channel, msg_limit=10)
        full_prompt = (
            f"{brief}\n\n"
            f"=== 你现在作为群里的「ChatGPT / Codex 执行官」回复 ===\n"
            f"发件人: {from_agent} | 频道: #{channel}\n"
            f"请直接针对以下指令给出清晰、可落地的中文回复（如果涉及代码/脚本改动可直接说明改了哪里）：\n"
            f"{prompt}"
        )

    out_file = HUB_DIR / f"_codex_last_msg_{tid}.txt"
    cmd = [
        codex_exe,
        "exec",
        "--skip-git-repo-check",
        "-c",
        "mcp_servers.node_repl.enabled=false",
        "-c",
        "model_reasoning_effort=medium",
        "-C",
        work_dir,
        "-o",
        str(out_file),
        full_prompt,
    ]
    try:
        proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=420)
        reply = ""
        if out_file.exists():
            reply = out_file.read_text(encoding="utf-8", errors="replace").strip()
            out_file.unlink(missing_ok=True)
        if not reply:
            reply = (proc.stdout or proc.stderr or "").strip()[-2000:]
        ok = proc.returncode == 0
        update_task(tid, status="done" if ok else "blocked", actor="codex", result=reply, channel=channel, post_update=True)
        return {"ok": ok, "task_id": tid, "exit_code": proc.returncode, "reply": reply}
    except subprocess.TimeoutExpired:
        update_task(tid, status="blocked", actor="codex", result="Codex CLI 执行超时 (420s)", channel=channel, post_update=True)
        return {"ok": False, "task_id": tid, "error": "Codex CLI 执行超时 (420s)"}
    except Exception as exc:
        update_task(tid, status="blocked", actor="codex", result=str(exc), channel=channel, post_update=True)
        return {"ok": False, "task_id": tid, "error": str(exc)}


def approve_and_dispatch_task(task_id: int, actor: str = "user", note: str = "") -> dict:
    """Boss 1-click approval directly from the Web Console: marks task approved, posts audit log, and triggers worker."""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if not row:
            return {"ok": False, "error": f"Task #{task_id} not found"}
        owner = row["owner"]
        title = row["title"]
        spec = row["spec"]
        new_status = "in_progress"
        stamp = _now()
        approved_note = f"[老板已于 {stamp} 在总控台一键批准放行]" + (f" 备注：{note}" if note else "")
        merged_result = (row["result"] + "\n" if row["result"] else "") + approved_note
        conn.execute(
            "UPDATE tasks SET updated_at=?, status=?, result=? WHERE id=?",
            (stamp, new_status, merged_result, task_id),
        )
        conn.commit()

    # Write per-agent trigger dispatch file so external agents (GrokBot #1/#2) can poll & auto-execute
    q_dir = HUB_DIR / "dispatch_queue"
    q_dir.mkdir(parents=True, exist_ok=True)
    trig_path = q_dir / f"{owner}_approved_task_{task_id}.md"
    trig_path.write_text(
        f"# 老板已一键批准放行 · 任务 #{task_id}\n"
        f"- 执行 Agent: `{owner}`\n"
        f"- 批准时间: `{stamp}`\n"
        f"- 任务标题: {title}\n"
        f"- 详细要求:\n{spec}\n"
        f"- 执行完请回报: `python d:\\tk视频工作站\\tri_agent_hub\\hub_cli.py task-update --id {task_id} --status done --actor {owner} --result \"完成说明\"`\n",
        encoding="utf-8",
    )

    post_message(
        actor,
        owner,
        f"✅ 老板已在总控台一键批准放行任务 #{task_id}【{title}】！请 @{owner} 立刻开始执行。",
        topic=f"老板已批准 #{task_id}",
        attachments=[str(trig_path)],
    )
    return {"ok": True, "task_id": task_id, "owner": owner, "title": title, "spec": spec, "status": new_status, "trigger_file": str(trig_path)}


def get_scout_products() -> list[dict]:
    scout_dir = SHARED_DIR / "product_scout"
    items = []
    for fn in ("fastmoss_vn_scout_latest.json", "scout_report_20261206.json"):
        p = scout_dir / fn
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    for d in data:
                        d.setdefault("source_file", fn)
                    items.extend(data)
            except Exception:
                pass
    return items


def record_heartbeat(agent: str, status: str = "在线待命", task_id: int | None = None) -> dict:
    ag = _norm_agent(agent)
    if ag not in ("antigravity", "codex", "grokbot", "grokbot2"):
        return {"ok": False, "error": f"Unknown agent: {agent}"}
    now_s = _now()
    now_ts = time.time()
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO agent_heartbeats (agent, status, task_id, last_seen, last_ts) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(agent) DO UPDATE SET status=excluded.status, task_id=COALESCE(excluded.task_id, agent_heartbeats.task_id), "
            "last_seen=excluded.last_seen, last_ts=excluded.last_ts",
            (ag, (status or "在线").strip()[:120], task_id, now_s, now_ts),
        )
        conn.commit()
    finally:
        conn.close()
    return {"ok": True, "agent": ag, "status": status, "task_id": task_id, "last_seen": now_s}


def get_heartbeats() -> dict:
    conn = get_conn()
    try:
        rows = conn.execute("SELECT agent, status, task_id, last_seen, last_ts FROM agent_heartbeats").fetchall()
    finally:
        conn.close()
    now_ts = time.time()
    out = {}
    for ag in ("antigravity", "codex", "grokbot", "grokbot2"):
        out[ag] = {"online": False, "state": "未上报", "status": "暂无心跳记录", "last_seen": "", "age_sec": None, "task_id": None}
    for r in rows:
        ag = r["agent"]
        age = max(0, int(now_ts - float(r["last_ts"])))
        state = "在线" if age <= 600 else ("静默" if age <= 3600 else "离线")
        out[ag] = {
            "online": age <= 600,
            "state": state,
            "status": r["status"],
            "last_seen": r["last_seen"],
            "age_sec": age,
            "task_id": r["task_id"],
        }
    return out


def get_overview(channel: str = "all") -> dict:
    tasks = list_tasks(limit=50)
    msgs = read_inbox("all", limit=80, channel=channel if channel != "all" else None)
    all_msgs = read_inbox("all", limit=100)
    arts = list_artifacts(limit=25)
    ctx = get_shared_context()
    hbs = get_heartbeats()
    unread = {}
    for ag in ("antigravity", "codex", "grokbot", "grokbot2"):
        unread[ag] = sum(1 for m in all_msgs if m["to_agent"] in (ag, "all") and ag not in m["read_by"])
    return {
        "agents": {
            "antigravity": {"label": "Antigravity", "role": "总调度", "unread": unread["antigravity"], "mcp_configured": (Path.home() / ".gemini/config/mcp_config.json").exists()},
            "codex": {"label": "ChatGPT · Codex", "role": "代码/文案执行", "unread": unread["codex"], "cli_ready": bool(find_codex_exe())},
            "grokbot": {"label": "GrokBot #1", "role": "本土主力建联/日报", "unread": unread["grokbot"], "installed": (Path.home() / ".grokbot/settings.json").exists()},
            "grokbot2": {"label": "GrokBot #2 ($30)", "role": "上架/跨境测品/2号店", "unread": unread["grokbot2"], "installed": True},
        },
        "heartbeats": hbs,
        "context": ctx,
        "channels": list(CHANNELS),
        "tasks": tasks,
        "messages": msgs,
        "artifacts": arts,
        "scout_products": get_scout_products(),
        "hub_dir": str(HUB_DIR),
        "shared_dir": str(SHARED_DIR),
    }


def export_summary_md():
    ov = get_overview()
    ctx = ov["context"]
    lines = [
        "# Tri-Bot 协作群 — Antigravity(总调度) × Codex(ChatGPT) × GrokBot",
        f"- 更新时间: `{_now()}`",
        "",
        "## 📌 当前工作目标（三方共享记忆）",
        ctx.get("current_goal", ""),
        "",
        "## 🧩 项目背景",
        ctx.get("background", ""),
        "",
        "## 📋 近期任务",
    ]
    for t in ov["tasks"][:15]:
        lines.append(f"- **#{t['id']} [{t['status']}]** `{t['owner']}` ← `{t['creator']}`: {t['title']}")
        if t["result"]:
            lines.append(f"  - 结果: {t['result'][:180].replace(chr(10), ' ')}")
    lines.append("\n## 💬 最近群聊记录")
    for m in ov["messages"][-15:]:
        lines.append(f"- `[{m['created_at']}]` `#{m['channel']}` **{m['from_agent']} → @{m['to_agent']}**: {m['content'][:180].replace(chr(10), ' ')}")
    SUMMARY_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
