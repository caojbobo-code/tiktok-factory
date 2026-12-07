#!/usr/bin/env python3
"""Standard MCP (Model Context Protocol) Stdio Server for Tri-Agent Hub.

Zero external dependencies (pure Python stdlib JSON-RPC 2.0 over stdin/stdout).
Registered in both Antigravity (`~/.gemini/config/mcp_config.json`) and OpenAI Codex (`~/.codex/config.toml`).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

for _s in (sys.stdin, sys.stdout, sys.stderr):
    try:
        if _s and hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hub_core as core

TOOLS = [
    {
        "name": "hub_post_message",
        "description": "Send a message to another agent (antigravity, codex, grokbot, user, or all) on the local Tri-Agent Hub.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "from_agent": {"type": "string", "description": "Sender: antigravity | codex | grokbot | user"},
                "to_agent": {"type": "string", "description": "Recipient: antigravity | codex | grokbot | user | all"},
                "topic": {"type": "string", "description": "Short subject/topic"},
                "content": {"type": "string", "description": "Message body or handoff instructions"},
                "attachments": {"type": "array", "items": {"type": "string"}, "description": "Optional local file paths"},
            },
            "required": ["from_agent", "to_agent", "content"],
        },
    },
    {
        "name": "hub_read_inbox",
        "description": "Read messages addressed to an agent (antigravity, codex, grokbot, or all) from the Tri-Agent Hub.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent": {"type": "string", "description": "Agent name: antigravity | codex | grokbot | all"},
                "unread_only": {"type": "boolean", "default": False},
                "mark_read": {"type": "boolean", "default": True},
                "limit": {"type": "integer", "default": 20},
            },
            "required": ["agent"],
        },
    },
    {
        "name": "hub_create_task",
        "description": "Create a tracked collaborative task on the shared Tri-Agent board and notify the owner agent.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "owner": {"type": "string", "description": "Assignee: antigravity | codex | grokbot"},
                "creator": {"type": "string", "description": "Creator: antigravity | codex | grokbot | user"},
                "spec": {"type": "string", "description": "Detailed requirements & acceptance criteria"},
                "priority": {"type": "string", "enum": ["low", "normal", "high"], "default": "normal"},
                "input_files": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["title", "owner"],
        },
    },
    {
        "name": "hub_update_task",
        "description": "Update task status (todo | in_progress | review | done | blocked), result summary, or output files.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "integer"},
                "status": {"type": "string", "enum": ["todo", "in_progress", "review", "done", "blocked"]},
                "actor": {"type": "string", "description": "Agent updating the task"},
                "result": {"type": "string"},
                "output_files": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["task_id", "actor"],
        },
    },
    {
        "name": "hub_list_tasks",
        "description": "List tasks on the Tri-Agent shared board, optionally filtered by owner or status.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "owner": {"type": "string"},
                "status": {"type": "string"},
                "limit": {"type": "integer", "default": 30},
            },
        },
    },
    {
        "name": "hub_share_artifact",
        "description": "Register a shared file/output artifact (video, script, CSV, JSON, report) for all 3 agents to consume.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "author": {"type": "string"},
                "path": {"type": "string"},
                "summary": {"type": "string"},
                "tags": {"type": "string"},
            },
            "required": ["name", "author", "path"],
        },
    },
    {
        "name": "hub_list_artifacts",
        "description": "List recent shared artifacts produced by Antigravity, Codex, or GrokBot.",
        "inputSchema": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "default": 20}},
        },
    },
    {
        "name": "hub_call_codex",
        "description": "Actively dispatch a prompt/task to local OpenAI Codex CLI (codex.exe) with automatic shared context and record the reply in the group chat.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "Instruction for Codex to execute"},
                "from_agent": {"type": "string", "default": "antigravity"},
                "cwd": {"type": "string", "description": "Working directory (defaults to workspace root)"},
                "task_title": {"type": "string"},
                "channel": {"type": "string", "default": "general"},
            },
            "required": ["prompt"],
        },
    },
    {
        "name": "hub_get_context",
        "description": "Get the live shared project goal, background, bot roles, recent tasks, and recent group chat history (so the user never has to repeat context).",
        "inputSchema": {
            "type": "object",
            "properties": {"channel": {"type": "string", "default": "general"}},
        },
    },
    {
        "name": "hub_update_context",
        "description": "Update the live shared project goal or background visible to all 3 bots (Antigravity, Codex, GrokBot).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "current_goal": {"type": "string"},
                "background": {"type": "string"},
                "actor": {"type": "string", "default": "antigravity"},
            },
        },
    },
]


def _send(obj: dict):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _call_tool(name: str, args: dict):
    if name == "hub_post_message":
        return core.post_message(args["from_agent"], args["to_agent"], args["content"], args.get("topic", ""), args.get("attachments"))
    if name == "hub_read_inbox":
        return core.read_inbox(args.get("agent", "all"), bool(args.get("unread_only", False)), int(args.get("limit", 20)), bool(args.get("mark_read", True)))
    if name == "hub_create_task":
        return core.create_task(args["title"], args["owner"], args.get("creator", "user"), args.get("spec", ""), args.get("priority", "normal"), args.get("input_files"))
    if name == "hub_update_task":
        return core.update_task(int(args["task_id"]), args.get("status"), args.get("actor", "user"), args.get("result"), args.get("output_files"))
    if name == "hub_list_tasks":
        return core.list_tasks(args.get("owner"), args.get("status"), int(args.get("limit", 30)))
    if name == "hub_share_artifact":
        return core.share_artifact(args["name"], args["author"], args["path"], args.get("summary", ""), args.get("tags", ""))
    if name == "hub_list_artifacts":
        return core.list_artifacts(int(args.get("limit", 20)))
    if name == "hub_call_codex":
        return core.dispatch_to_codex(args["prompt"], args.get("from_agent", "antigravity"), args.get("cwd"), args.get("task_title", ""), args.get("channel", "general"))
    if name == "hub_get_context":
        return {"brief": core.build_context_brief(args.get("channel", "general")), "context": core.get_shared_context()}
    if name == "hub_update_context":
        return core.update_shared_context({"current_goal": args.get("current_goal"), "background": args.get("background")}, args.get("actor", "antigravity"))
    raise ValueError(f"Unknown tool: {name}")


def main():
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue
        rid = req.get("id")
        method = req.get("method", "")
        params = req.get("params") or {}

        if method == "notifications/initialized":
            continue
        if method == "initialize":
            _send({
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "tri-agent-hub", "version": "1.0.0"},
                },
            })
        elif method == "ping":
            _send({"jsonrpc": "2.0", "id": rid, "result": {}})
        elif method == "tools/list":
            _send({"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            tname = params.get("name", "")
            targs = params.get("arguments") or {}
            try:
                res = _call_tool(tname, targs)
                _send({
                    "jsonrpc": "2.0",
                    "id": rid,
                    "result": {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, indent=2)}]},
                })
            except Exception as exc:
                _send({
                    "jsonrpc": "2.0",
                    "id": rid,
                    "result": {"isError": True, "content": [{"type": "text", "text": f"Error: {exc}"}]},
                })
        elif rid is not None:
            _send({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}})


if __name__ == "__main__":
    main()
