#!/usr/bin/env python3
"""Tri-Agent Group Chat Web UI & Streamable HTTP MCP Server (http://127.0.0.1:8799)."""
from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import sys
import threading
from urllib.parse import parse_qs, urlparse

HUB_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(HUB_DIR))
import hub_core as core
import hub_mcp as mcp_mod

TYPING_LOCK = threading.Lock()
TYPING_STATE: dict[str, str] = {}  # agent -> status text


def _set_typing(agent: str, text: str | None):
    with TYPING_LOCK:
        if text:
            TYPING_STATE[agent] = text
        else:
            TYPING_STATE.pop(agent, None)


def _run_codex_bg(prompt: str, from_agent: str, channel: str, title: str = ""):
    _set_typing("codex", "ChatGPT · Codex 正在结合共享背景思考并执行...")
    try:
        core.dispatch_to_codex(prompt, from_agent=from_agent, task_title=title, channel=channel, include_context=True)
    finally:
        _set_typing("codex", None)


class HubHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send_json(self, obj, status: int = 200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n) if n > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            html = (HUB_DIR / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return
        if path == "/api/overview":
            ch = (qs.get("channel") or ["general"])[0]
            ov = core.get_overview(channel=ch)
            with TYPING_LOCK:
                ov["typing"] = dict(TYPING_STATE)
            self._send_json(ov)
            return
        if path == "/api/context":
            self._send_json({"context": core.get_shared_context(), "brief": core.build_context_brief()})
            return
        if path == "/api/inbox":
            ag = (qs.get("agent") or ["all"])[0]
            unread = (qs.get("unread") or ["0"])[0] == "1"
            ch = (qs.get("channel") or [None])[0]
            self._send_json({"messages": core.read_inbox(ag, unread_only=unread, limit=40, channel=ch)})
            return
        if path == "/api/tasks":
            owner = (qs.get("owner") or [None])[0]
            status = (qs.get("status") or [None])[0]
            self._send_json({"tasks": core.list_tasks(owner, status)})
            return
        self.send_error(404, "Not found")

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        body = self._read_json()

        # Streamable HTTP MCP JSON-RPC 2.0 endpoint (/mcp)
        if path == "/mcp":
            rid = body.get("id")
            method = body.get("method", "")
            params = body.get("params") or {}
            if method == "initialize":
                self._send_json({
                    "jsonrpc": "2.0", "id": rid,
                    "result": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": "tri-agent-hub", "version": "1.1.0"},
                    },
                })
                return
            if method == "tools/list":
                self._send_json({"jsonrpc": "2.0", "id": rid, "result": {"tools": mcp_mod.TOOLS}})
                return
            if method == "tools/call":
                try:
                    res = mcp_mod._call_tool(params.get("name", ""), params.get("arguments") or {})
                    self._send_json({
                        "jsonrpc": "2.0", "id": rid,
                        "result": {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, indent=2)}]},
                    })
                except Exception as exc:
                    self._send_json({
                        "jsonrpc": "2.0", "id": rid,
                        "result": {"isError": True, "content": [{"type": "text", "text": f"Error: {exc}"}]},
                    })
                return
            if method == "ping":
                self._send_json({"jsonrpc": "2.0", "id": rid, "result": {}})
                return
            self._send_json({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}}, 400)
            return

        if path == "/api/context/save":
            res = core.update_shared_context(
                {
                    "current_goal": body.get("current_goal"),
                    "background": body.get("background"),
                    "roles": body.get("roles"),
                },
                actor=body.get("actor", "user"),
            )
            self._send_json(res)
            return

        if path == "/api/chat/send":
            content = (body.get("content") or "").strip()
            if not content:
                self._send_json({"ok": False, "error": "消息不能为空"}, 400)
                return
            from_ag = body.get("from_agent", "user")
            ch = body.get("channel", "general")
            low = content.lower()
            # Auto-detect @mentions
            mentions_codex = bool(re.search(r"@(codex|chatgpt|gpt)\b", low))
            mentions_grok = bool(re.search(r"@(grokbot|grok)\b", low))
            mentions_agy = bool(re.search(r"@(antigravity|agy|总调度)", low))
            to_ag = body.get("to_agent") or (
                "codex" if mentions_codex and not mentions_grok
                else "grokbot" if mentions_grok and not mentions_codex
                else "antigravity" if mentions_agy and not mentions_codex and not mentions_grok
                else "all"
            )
            saved = core.post_message(from_ag, to_ag, content, topic=body.get("topic", ""), channel=ch)
            triggered = []
            if mentions_codex and from_ag != "codex":
                threading.Thread(target=_run_codex_bg, args=(content, from_ag, ch, f"群聊指令: {content[:32]}"), daemon=True).start()
                triggered.append("codex")
            if mentions_grok and from_ag != "grokbot":
                core.create_task(f"群聊派单: {content[:36]}", owner="grokbot", creator=from_ag, spec=content, channel=ch, silent=True)
                triggered.append("grokbot")
            self._send_json({"ok": True, "message": saved, "triggered": triggered})
            return

        if path == "/api/post":
            res = core.post_message(body.get("from_agent", "user"), body.get("to_agent", "all"), body.get("content", ""), body.get("topic", ""), body.get("attachments"), body.get("channel", "general"))
            self._send_json(res)
            return
        if path == "/api/task/create":
            res = core.create_task(body.get("title", ""), body.get("owner", "codex"), body.get("creator", "user"), body.get("spec", ""), body.get("priority", "normal"), body.get("input_files"), body.get("channel", "general"))
            self._send_json(res)
            return
        if path == "/api/task/update":
            res = core.update_task(int(body["task_id"]), body.get("status"), body.get("actor", "user"), body.get("result"), body.get("output_files"), body.get("owner"), body.get("channel", "general"))
            self._send_json(res)
            return
        if path == "/api/artifact/share":
            res = core.share_artifact(body.get("name", ""), body.get("author", "user"), body.get("path", ""), body.get("summary", ""), body.get("tags", ""))
            self._send_json(res)
            return
        if path == "/api/dispatch_codex":
            prompt = (body.get("prompt") or "").strip()
            if not prompt:
                self._send_json({"ok": False, "error": "prompt 不能为空"}, 400)
                return
            ch = body.get("channel", "general")
            threading.Thread(target=_run_codex_bg, args=(prompt, body.get("from_agent", "antigravity"), ch, (body.get("title") or "").strip()), daemon=True).start()
            self._send_json({"ok": True, "message": "已携带共享上下文派发给本机 Codex 执行！"})
            return

        self.send_error(404, "Not found")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8799)
    args = ap.parse_args()
    core.get_conn().close()
    srv = ThreadingHTTPServer((args.host, args.port), HubHandler)
    print(f"Tri-Bot Group Chat Hub listening on http://{args.host}:{args.port} (MCP HTTP: http://{args.host}:{args.port}/mcp)", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
