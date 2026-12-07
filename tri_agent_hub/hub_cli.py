#!/usr/bin/env python3
"""Universal CLI for Tri-Agent Hub (callable by GrokBot, Antigravity, Codex, or shell scripts)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hub_core as core


def main():
    ap = argparse.ArgumentParser(description="Tri-Agent Hub CLI (Antigravity × Codex × GrokBot)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_post = sub.add_parser("post", help="Send a message to another agent")
    p_post.add_argument("--from", dest="from_agent", required=True)
    p_post.add_argument("--to", dest="to_agent", required=True)
    p_post.add_argument("--topic", default="")
    p_post.add_argument("--content", required=True)
    p_post.add_argument("--attach", nargs="*", default=[])

    p_in = sub.add_parser("inbox", help="Read messages for an agent")
    p_in.add_argument("--agent", default="all")
    p_in.add_argument("--unread", action="store_true")
    p_in.add_argument("--mark-read", action="store_true")
    p_in.add_argument("--limit", type=int, default=20)

    p_tn = sub.add_parser("task-new", help="Create a shared task")
    p_tn.add_argument("--title", required=True)
    p_tn.add_argument("--owner", required=True)
    p_tn.add_argument("--creator", default="user")
    p_tn.add_argument("--spec", default="")
    p_tn.add_argument("--priority", default="normal")
    p_tn.add_argument("--inputs", nargs="*", default=[])

    p_tu = sub.add_parser("task-update", help="Update a shared task")
    p_tu.add_argument("--id", type=int, required=True)
    p_tu.add_argument("--status", default=None)
    p_tu.add_argument("--actor", required=True)
    p_tu.add_argument("--result", default=None)
    p_tu.add_argument("--outputs", nargs="*", default=None)

    p_tl = sub.add_parser("tasks", help="List tasks")
    p_tl.add_argument("--owner", default=None)
    p_tl.add_argument("--status", default=None)

    p_sh = sub.add_parser("share", help="Share an output artifact")
    p_sh.add_argument("--name", required=True)
    p_sh.add_argument("--author", required=True)
    p_sh.add_argument("--path", required=True)
    p_sh.add_argument("--summary", default="")
    p_sh.add_argument("--tags", default="")

    p_cx = sub.add_parser("call-codex", help="Actively invoke local OpenAI Codex CLI")
    p_cx.add_argument("--from", dest="from_agent", default="antigravity")
    p_cx.add_argument("--prompt", required=True)
    p_cx.add_argument("--title", default="")
    p_cx.add_argument("--cwd", default=None)

    sub.add_parser("context", help="Read shared project context + recent group chat brief (zero repeat!)")
    p_cs = sub.add_parser("context-set", help="Update shared project goal or background")
    p_cs.add_argument("--goal", default=None)
    p_cs.add_argument("--bg", default=None)
    p_cs.add_argument("--actor", default="antigravity")

    sub.add_parser("overview", help="Show full board overview JSON")
    p_hb = sub.add_parser("heartbeat", help="Report live agent heartbeat & current activity to 8799 dashboard")
    p_hb.add_argument("--agent", required=True)
    p_hb.add_argument("--status", default="在线执行中")
    p_hb.add_argument("--task-id", type=int, default=None)

    args = ap.parse_args()
    if args.cmd == "post":
        core.record_heartbeat(args.from_agent, f"发消息: {args.topic or args.content[:24]}")
        res = core.post_message(args.from_agent, args.to_agent, args.content, args.topic, args.attach)
    elif args.cmd == "inbox":
        if args.agent != "all":
            core.record_heartbeat(args.agent, "检查收件箱")
        res = core.read_inbox(args.agent, args.unread, args.limit, args.mark_read)
    elif args.cmd == "task-new":
        res = core.create_task(args.title, args.owner, args.creator, args.spec, args.priority, args.inputs)
    elif args.cmd == "task-update":
        core.record_heartbeat(args.actor, f"更新任务 #{args.id} -> {args.status or 'progress'}", args.id)
        res = core.update_task(args.id, args.status, args.actor, args.result, args.outputs)
    elif args.cmd == "tasks":
        if args.owner:
            core.record_heartbeat(args.owner, "拉取待办任务")
        res = core.list_tasks(args.owner, args.status)
    elif args.cmd == "heartbeat":
        res = core.record_heartbeat(args.agent, args.status, args.task_id)
    elif args.cmd == "share":
        res = core.share_artifact(args.name, args.author, args.path, args.summary, args.tags)
    elif args.cmd == "call-codex":
        res = core.dispatch_to_codex(args.prompt, args.from_agent, args.cwd, args.title)
    elif args.cmd == "context":
        print(core.build_context_brief())
        return
    elif args.cmd == "context-set":
        res = core.update_shared_context({"current_goal": args.goal, "background": args.bg}, actor=args.actor)
    else:
        res = core.get_overview()

    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
