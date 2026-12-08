#!/usr/bin/env python3
"""Tri-Agent Group Chat Web UI & Streamable HTTP MCP Server (http://127.0.0.1:8799)."""
from __future__ import annotations

import argparse
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
from urllib.parse import parse_qs, urlparse

HUB_DIR = Path(__file__).resolve().parent
ROOT_DIR = HUB_DIR.parent
WF_DIR = ROOT_DIR / "workflows"
READY_DIR = HUB_DIR / "shared_files" / "ready_to_upload"
OUTREACH_LEDGER = ROOT_DIR / "config" / "outreach_ledger.json"
AUTO_LISTING_LEDGER = ROOT_DIR / "config" / "auto_listing_ledger.json"
WF4_STATE_FILE = ROOT_DIR / "config" / "wf4_factory_loop_state.json"
WF5_STATE_FILE = ROOT_DIR / "config" / "wf5_uploader_state.json"
WF6_STATE_FILE = ROOT_DIR / "config" / "wf6_inbox_state.json"
QUEUE_FILE = ROOT_DIR / "config" / "gmvmax_publish_queue.json"
sys.path.insert(0, str(HUB_DIR))
sys.path.insert(0, str(WF_DIR))
import silent_win  # noqa: F401 - hide child console windows on Windows
import cdp_lock
import disk_janitor
import wf7_ai_hook_generator as wf7_mod
import wf10_auto_dispatch_patrol as wf10_mod
import hub_core as core
import hub_mcp as mcp_mod

TYPING_LOCK = threading.Lock()
TYPING_STATE: dict[str, str] = {}  # agent -> status text

WF_LOCK = threading.Lock()
WF_STATE: dict[str, dict] = {
    "wf1": {"running": False, "pid": None, "cmd": "", "started_at": "", "exit_code": None, "logs": deque(maxlen=160), "proc": None},
    "wf2": {"running": False, "pid": None, "cmd": "", "started_at": "", "exit_code": None, "logs": deque(maxlen=160), "proc": None},
    "wf3": {"running": False, "pid": None, "cmd": "", "started_at": "", "exit_code": None, "logs": deque(maxlen=160), "proc": None},
    "wf4": {"running": False, "pid": None, "cmd": "", "started_at": "", "exit_code": None, "logs": deque(maxlen=160), "proc": None},
    "wf5": {"running": False, "pid": None, "cmd": "", "started_at": "", "exit_code": None, "logs": deque(maxlen=160), "proc": None},
    "wf6": {"running": False, "pid": None, "cmd": "", "started_at": "", "exit_code": None, "logs": deque(maxlen=160), "proc": None},
    "wf7": {"running": False, "pid": None, "cmd": "", "started_at": "", "exit_code": None, "logs": deque(maxlen=160), "proc": None},
    "wf8": {"running": False, "pid": None, "cmd": "", "started_at": "", "exit_code": None, "logs": deque(maxlen=160), "proc": None},
    "wf9": {"running": False, "pid": None, "cmd": "", "started_at": "", "exit_code": None, "logs": deque(maxlen=160), "proc": None},
    "wf10": {"running": False, "pid": None, "cmd": "", "started_at": "", "exit_code": None, "logs": deque(maxlen=160), "proc": None},
}


def _wf_reader(wf_id: str, proc: subprocess.Popen):
    try:
        assert proc.stdout is not None
        for line in iter(proc.stdout.readline, ""):
            txt = line.rstrip("\r\n")
            if txt:
                with WF_LOCK:
                    WF_STATE[wf_id]["logs"].append(txt)
    finally:
        rc = proc.wait()
        with WF_LOCK:
            st = WF_STATE[wf_id]
            st["running"] = False
            st["exit_code"] = rc
            st["proc"] = None
            st["logs"].append(f"[EXIT] process finished with code {rc}")


def _wf_start(wf_id: str, cmd: list[str]) -> dict:
    with WF_LOCK:
        st = WF_STATE.get(wf_id)
        if not st:
            return {"ok": False, "error": f"Unknown workflow: {wf_id}"}
        if st["running"] and st["proc"] is not None:
            return {"ok": False, "error": f"{wf_id} 正在运行中 (PID {st['pid']})，请先停止再重启"}
        st["logs"].clear()
        st["logs"].append(f"[START] {' '.join(cmd)}")
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONUNBUFFERED="1")
        popen_kwargs: dict = {}
        if os.name == "nt":
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 0  # SW_HIDE console window (GUI Chrome still displays normally)
            popen_kwargs["startupinfo"] = si
            popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        proc = subprocess.Popen(
            cmd,
            cwd=str(ROOT_DIR),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            **popen_kwargs,
        )
        st["running"] = True
        st["pid"] = proc.pid
        st["cmd"] = " ".join(cmd)
        st["started_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        st["exit_code"] = None
        st["proc"] = proc
    threading.Thread(target=_wf_reader, args=(wf_id, proc), daemon=True).start()
    return {"ok": True, "wf_id": wf_id, "pid": proc.pid, "cmd": " ".join(cmd)}


def _wf_stop(wf_id: str) -> dict:
    with WF_LOCK:
        st = WF_STATE.get(wf_id)
        if not st:
            return {"ok": False, "error": f"Unknown workflow: {wf_id}"}
        proc = st.get("proc")
        if not proc or not st["running"]:
            return {"ok": True, "message": f"{wf_id} 当前未运行"}
        st["logs"].append("[STOP] 老板请求终止工作流进程...")
    try:
        proc.terminate()
        try:
            proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            proc.kill()
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    return {"ok": True, "wf_id": wf_id, "message": f"{wf_id} 已停止"}


def _list_ready_skus() -> list[dict]:
    items = []
    if READY_DIR.exists():
        for d in sorted(READY_DIR.iterdir()):
            if not d.is_dir():
                continue
            lj = d / "listing.json"
            img_dir = d / "images"
            pngs = sorted(img_dir.glob("main_0*.png")) if img_dir.exists() else []
            if not pngs:
                pngs = sorted(d.glob("*.png"))
            title = d.name
            if lj.exists():
                try:
                    data = json.loads(lj.read_text(encoding="utf-8"))
                    title = data.get("title_vi") or data.get("product_name_zh") or d.name
                except Exception:
                    pass
            items.append({
                "slug": d.name,
                "path": str(d),
                "has_json": lj.exists(),
                "png_count": len(pngs),
                "title": title[:68],
            })
    return items


def _wf_status() -> dict:
    outreach = {"total_invited": 0, "target": 2000, "waves": 0}
    if OUTREACH_LEDGER.exists():
        try:
            ld = json.loads(OUTREACH_LEDGER.read_text(encoding="utf-8"))
            outreach["total_invited"] = int(ld.get("total_invited") or len(ld.get("invited_handles") or []))
            outreach["waves"] = len(ld.get("batches") or ld.get("waves") or [])
        except Exception:
            pass
    wf4_state = {}
    if WF4_STATE_FILE.exists():
        try:
            wf4_state = json.loads(WF4_STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    wf5_state = {}
    if WF5_STATE_FILE.exists():
        try:
            wf5_state = json.loads(WF5_STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    wf6_state = {}
    if WF6_STATE_FILE.exists():
        try:
            wf6_state = json.loads(WF6_STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    queue_by_sku: dict[str, int] = {}
    if QUEUE_FILE.exists():
        try:
            qd = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
            qitems = qd if isinstance(qd, list) else (qd.get("items") or [])
            for it in qitems:
                if isinstance(it, dict) and it.get("status") == "ready_to_upload":
                    s = it.get("sku") or "unknown"
                    queue_by_sku[s] = queue_by_sku.get(s, 0) + 1
        except Exception:
            pass
    wfs = {}
    with WF_LOCK:
        for k, st in WF_STATE.items():
            wfs[k] = {
                "running": st["running"],
                "pid": st["pid"],
                "cmd": st["cmd"],
                "started_at": st["started_at"],
                "exit_code": st["exit_code"],
                "logs": list(st["logs"])[-80:],
            }
    ai_hooks_by_sku: dict[str, int] = {}
    ai_hooks_quarantined: dict[str, int] = {}
    for sku_slug in ("dishcloth_zero_vn", "eyebrow_razor_fulltest", "oval_face_sponge_vn", "laptop_stand_mini_vn"):
        hdir = ROOT_DIR / "products" / sku_slug / "shot_bank" / "01_hook_pain"
        ai_hooks_by_sku[sku_slug] = len(list(hdir.glob("ai_hook_*.mp4"))) if hdir.exists() else 0
        mf = wf7_mod.load_qc_manifest(sku_slug)
        ai_hooks_quarantined[sku_slug] = sum(1 for v in mf.values() if isinstance(v, dict) and v.get("status") in ("quarantined", "rejected_first_frame"))
    return {
        "ok": True,
        "workflows": wfs,
        "ready_skus": _list_ready_skus(),
        "outreach": outreach,
        "wf4_state": wf4_state,
        "wf5_state": wf5_state,
        "wf6_state": wf6_state,
        "queue_by_sku": queue_by_sku,
        "ai_hooks_by_sku": ai_hooks_by_sku,
        "ai_hooks_quarantined": ai_hooks_quarantined,
        "wf10_state": wf10_mod._load_state(),
    }


def _list_ai_hooks_gallery() -> dict:
    sku_labels = {
        "dishcloth_zero_vn": "银丝洗碗布",
        "laptop_stand_mini_vn": "7mm 笔记本支架",
        "oval_face_sponge_vn": "椭圆带手带洗脸扑",
        "eyebrow_razor_fulltest": "淡紫双头修眉刀",
    }
    items = []
    for sku_slug, scenes in wf7_mod.SKU_HOOK_SCENES.items():
        sku_dir = ROOT_DIR / "products" / sku_slug
        bank_dir = sku_dir / "shot_bank" / "01_hook_pain"
        samp_dir = sku_dir / "ai_hooks" / "samples"
        mf = wf7_mod.load_qc_manifest(sku_slug)
        for sc in scenes:
            sid = sc["id"]
            samp_name = f"ai_hook_{sku_slug}_{sid}.mp4"
            qc_name = f"qc_{sku_slug}_{sid}.jpg"
            samp_p = samp_dir / samp_name
            qc_p = samp_dir / qc_name
            in_bank = (bank_dir / f"ai_hook_{sid}.mp4").exists()
            rec = mf.get(sid) if isinstance(mf.get(sid), dict) else {}
            st = rec.get("status") or ("approved" if in_bank else ("quarantined" if samp_p.exists() else "missing"))
            items.append({
                "sku": sku_slug,
                "sku_zh": sku_labels.get(sku_slug, sku_slug),
                "scene_id": sid,
                "title_zh": sc.get("title_zh", sid),
                "in_bank": in_bank,
                "status": st,
                "grade": rec.get("grade") or ("A" if in_bank else "—"),
                "score": rec.get("score") if rec.get("score") is not None else (85 if in_bank else 0),
                "reason": rec.get("reason") or ("在库可用" if in_bank else "尚未生成"),
                "has_video": samp_p.exists(),
                "size_kb": round(samp_p.stat().st_size / 1024.0, 1) if samp_p.exists() else 0,
                "video_url": f"/api/media/ai_hook/{sku_slug}/{samp_name}" if samp_p.exists() else "",
                "qc_url": f"/api/media/ai_hook/{sku_slug}/{qc_name}" if qc_p.exists() else "",
            })
    active_cnt = sum(1 for x in items if x["in_bank"])
    quarantined_cnt = sum(1 for x in items if not x["in_bank"] and x["has_video"])
    return {"ok": True, "active_count": active_cnt, "quarantined_count": quarantined_cnt, "total": len(items), "items": items}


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

    def _send_media_file(self, file_path: Path):
        if not file_path.exists() or not file_path.is_file():
            self.send_error(404, "Media not found")
            return
        ext = file_path.suffix.lower()
        ctype = "video/mp4" if ext == ".mp4" else ("image/jpeg" if ext in (".jpg", ".jpeg") else "image/png")
        size = file_path.stat().st_size
        rng = self.headers.get("Range")
        if rng and rng.startswith("bytes="):
            try:
                spec = rng.replace("bytes=", "").split(",")[0].strip()
                s_str, e_str = spec.split("-", 1)
                start = int(s_str) if s_str else 0
                end = int(e_str) if e_str else size - 1
                end = min(end, size - 1)
                if start > end or start >= size:
                    self.send_error(416, "Range Not Satisfiable")
                    return
                length = end - start + 1
                self.send_response(206)
                self.send_header("Content-Type", ctype)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Content-Length", str(length))
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                with open(file_path, "rb") as f:
                    f.seek(start)
                    rem = length
                    while rem > 0:
                        chunk = f.read(min(65536, rem))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        rem -= len(chunk)
                return
            except Exception:
                pass
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        with open(file_path, "rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)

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
        if path == "/api/workflows/status":
            self._send_json(_wf_status())
            return
        if path == "/api/disk/status":
            self._send_json(disk_janitor.get_disk_report(keep_samples=5))
            return
        if path == "/api/ai_hooks":
            self._send_json(_list_ai_hooks_gallery())
            return
        if path == "/api/patrol/status":
            self._send_json(wf10_mod.get_patrol_status())
            return
        if path == "/api/browsers/status":
            self._send_json({
                "ok": True,
                "ports": {
                    "9222": {"label": "本土店传片/活动 (Kim Cát)", "up": cdp_lock.cdp_is_up(9222, timeout=1.2)},
                    "9223": {"label": "本土店7×24达人建联 (WF3)", "up": cdp_lock.cdp_is_up(9223, timeout=1.2)},
                    "9224": {"label": "跨境店零库存测品专窗 (jackcao+妙手ERP)", "up": cdp_lock.cdp_is_up(9224, timeout=1.2)},
                },
            })
            return
        if path.startswith("/api/media/ai_hook/"):
            parts = path[len("/api/media/ai_hook/"):].split("/")
            if len(parts) == 2 and re.fullmatch(r"[A-Za-z0-9_-]+", parts[0]) and re.fullmatch(r"[A-Za-z0-9_.-]+\.(mp4|jpg|png)", parts[1]):
                fp = ROOT_DIR / "products" / parts[0] / "ai_hooks" / "samples" / parts[1]
                self._send_media_file(fp)
                return
            self.send_error(400, "Invalid media path")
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
            mentions_grok2 = bool(re.search(r"@(grokbot2|grok2)\b", low))
            mentions_grok = bool(re.search(r"@(grokbot|grok)\b", low))
            mentions_agy = bool(re.search(r"@(antigravity|agy|总调度)", low))
            to_ag = body.get("to_agent") or (
                "codex" if mentions_codex and not mentions_grok and not mentions_grok2
                else "grokbot2" if mentions_grok2 and not mentions_codex and not mentions_grok
                else "grokbot" if mentions_grok and not mentions_codex and not mentions_grok2
                else "antigravity" if mentions_agy and not mentions_codex and not mentions_grok and not mentions_grok2
                else "all"
            )
            saved = core.post_message(from_ag, to_ag, content, topic=body.get("topic", ""), channel=ch)
            triggered = []
            if mentions_codex and from_ag != "codex":
                threading.Thread(target=_run_codex_bg, args=(content, from_ag, ch, f"群聊指令: {content[:32]}"), daemon=True).start()
                triggered.append("codex")
            if mentions_grok2 and from_ag != "grokbot2":
                core.create_task(f"群聊派单: {content[:36]}", owner="grokbot2", creator=from_ag, spec=content, channel=ch, silent=True)
                triggered.append("grokbot2")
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
        if path == "/api/task/reject":
            tid = int(body["task_id"])
            reason = (body.get("reason") or "验收不通过，请按标准返工").strip()
            actor = body.get("actor", "user")
            tasks = [t for t in core.list_tasks() if t["id"] == tid]
            if not tasks:
                self._send_json({"ok": False, "error": f"任务 #{tid} 不存在"}, 404)
                return
            t = tasks[0]
            owner = t["owner"]
            res = core.update_task(
                tid,
                status="in_progress",
                actor=actor,
                result=f"❌ [验收打回重做] {reason}",
                channel=body.get("channel", "general"),
            )
            core.post_message(
                actor,
                owner,
                f"❌ 任务 #{tid}《{t['title']}》验收不通过，已打回重做！\n打回原因：{reason}",
                topic=f"验收打回 #{tid}",
                channel=body.get("channel", "general"),
            )
            auto_restarted = False
            if owner == "codex":
                rework_prompt = (
                    f"【验收不通过·打回重做】任务 #{tid}《{t['title']}》被验收官打回！\n"
                    f"原始要求：{t.get('spec') or ''}\n"
                    f"本次打回原因：{reason}\n"
                    f"请严格针对上述问题修复并自审通过后再交付！"
                )
                threading.Thread(
                    target=_run_codex_bg,
                    args=(rework_prompt, actor, body.get("channel", "general"), f"打回重做 #{tid}: {t['title'][:28]}"),
                    daemon=True,
                ).start()
                auto_restarted = True
            res["auto_restarted"] = auto_restarted
            self._send_json(res)
            return
        if path == "/api/task/approve":
            tid = int(body["task_id"])
            res = core.approve_and_dispatch_task(tid, actor=body.get("actor", "user"), note=body.get("note", ""))
            auto_started = False
            if res.get("ok") and res.get("owner") == "codex":
                threading.Thread(
                    target=_run_codex_bg,
                    args=(res.get("spec") or res.get("title"), "user", body.get("channel", "general"), res.get("title")),
                    daemon=True,
                ).start()
                auto_started = True
            res["auto_started"] = auto_started
            self._send_json(res)
            return
        if path == "/api/scout/approve_product":
            pname = body.get("cluster") or body.get("name") or "新选爆品"
            mode = body.get("mode", "vn")
            price = body.get("aov_vnd", 0)
            url = body.get("url", "")
            if mode == "crossborder":
                res = core.create_task(
                    f"【选品官批准·跨境测品】先上跨境店 jackcao 测5天：{pname}",
                    owner="grokbot2",
                    creator="user",
                    priority="high",
                    spec=f"老板已在总控台选品官页一键批准该品走跨境零备货测品！参考价约 {price:,}₫，来源 {url}。请 GrokBot #2 先上架跨境店并挂联盟测5天点击与自然出单。",
                )
            else:
                res = core.create_task(
                    f"【选品官批准·备货发越南】Codex 按 V1 模板出包：{pname}",
                    owner="codex",
                    creator="user",
                    priority="high",
                    spec=f"老板已在总控台一键批准该爆品发往越南仓！请 Codex 严格按 LISTING_TEMPLATE_V1.md 为「{pname}」（参考价 {price:,}₫，来源 {url}）生成标准 ready_to_upload 目录（listing.json + detail_copy_vi.txt + 5主图提示词），完成后交已登本土店的 GrokBot #1 对齐价格建草稿。",
                )
                threading.Thread(
                    target=_run_codex_bg,
                    args=(f"老板已批准新品「{pname}」(参考价 {price:,}₫) 发往越南仓，请严格按 d:\\tk视频工作站\\tri_agent_hub\\shared_files\\LISTING_TEMPLATE_V1.md 在 ready_to_upload 下生成标准 listing.json + detail_copy_vi.txt + 5主图提示词，完成后交 GrokBot #1 对齐价格上架。", "user", "sourcing", f"新品模板上架包: {pname}"),
                    daemon=True,
                ).start()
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

        if path == "/api/workflows/run":
            wf_id = (body.get("wf_id") or "").strip()
            py = silent_win.console_python()
            if wf_id == "wf1":
                slug = (body.get("sku_slug") or "").strip()
                if not slug:
                    self._send_json({"ok": False, "error": "请填写 SKU 目录名 (sku_slug)"}, 400)
                    return
                cmd = [py, "-u", str(WF_DIR / "wf1_benchmark_listing_studio.py"), "--sku-slug", slug]
                if body.get("name_zh"):
                    cmd += ["--name-zh", str(body["name_zh"]).strip()]
                if body.get("benchmark_id"):
                    cmd += ["--benchmark-id", str(body["benchmark_id"]).strip()]
                if body.get("benchmark_ref"):
                    cmd += ["--benchmark-ref", str(body["benchmark_ref"]).strip()]
                if body.get("prices"):
                    cmd += ["--prices", str(body["prices"]).strip()]
                if body.get("skip_codex"):
                    cmd.append("--skip-codex")
                if body.get("skip_images"):
                    cmd.append("--skip-images")
                self._send_json(_wf_start("wf1", cmd))
                return
            if wf_id == "wf2":
                sku_dir = (body.get("sku_dir") or "").strip()
                if not sku_dir:
                    self._send_json({"ok": False, "error": "请选择或填写 SKU 目录"}, 400)
                    return
                p = Path(sku_dir)
                if not p.is_absolute():
                    p = READY_DIR / sku_dir
                cmd = [
                    py, "-u", str(WF_DIR / "wf2_auto_listing_uploader.py"),
                    "--sku-dir", str(p),
                    "--mode", "publish" if body.get("mode") == "publish" else "draft",
                    "--stock", str(int(body.get("stock") or 0)),
                    "--weight-g", str(int(body.get("weight_g") or 10)),
                ]
                if body.get("product_id"):
                    cmd += ["--product-id", str(body["product_id"]).strip()]
                self._send_json(_wf_start("wf2", cmd))
                return
            if wf_id == "wf3":
                cmd = [
                    py, "-u", str(WF_DIR / "wf3_auto_affiliate_outreach.py"),
                    "--products", str(body.get("products") or "1738679748299097486,1738703397814371726,1738967422904927630,1738967337902704014").strip(),
                    "--commission", str(int(body.get("commission") or 15)),
                    "--target", str(int(body.get("target") or 2000)),
                    "--run-count", str(int(body.get("run_count") or 0)),
                    "--batch-size", str(int(body.get("batch_size") or 50)),
                ]
                if body.get("categories"):
                    cmd += ["--categories", str(body["categories"]).strip()]
                if body.get("wave_prefix"):
                    cmd += ["--wave-prefix", str(body["wave_prefix"]).strip()]
                if body.get("message"):
                    cmd += ["--message", str(body["message"]).strip()]
                if body.get("cdp_port"):
                    cmd += ["--cdp-port", str(int(body["cdp_port"]))]
                if body.get("loop_forever"):
                    cmd.append("--loop-forever")
                if body.get("sleep_between_waves"):
                    cmd += ["--sleep-between-waves", str(int(body["sleep_between_waves"]))]
                self._send_json(_wf_start("wf3", cmd))
                return
            if wf_id == "wf4":
                cmd = [
                    py, "-u", str(WF_DIR / "wf4_24h_video_factory_loop.py"),
                    "--target-per-sku", str(int(body.get("target_per_sku") or 50)),
                    "--batch-render", str(int(body.get("batch_render") or 10)),
                    "--min-clips", str(int(body.get("min_clips") or 12)),
                    "--ai-hook-target", str(int(body.get("ai_hook_target") if body.get("ai_hook_target") is not None else 5)),
                    "--sleep", str(int(body.get("sleep") or 60)),
                ]
                if body.get("skus"):
                    cmd += ["--skus", str(body["skus"]).strip()]
                if body.get("once"):
                    cmd.append("--once")
                self._send_json(_wf_start("wf4", cmd))
                return
            if wf_id == "wf5":
                cmd = [
                    py, "-u", str(WF_DIR / "wf5_auto_creative_uploader.py"),
                    "--batch-size", str(int(body.get("batch_size") or 10)),
                    "--max-per-sku", str(int(body.get("max_per_sku") or 20)),
                    "--login-wait", str(int(body.get("login_wait") or 120)),
                ]
                if body.get("skus"):
                    cmd += ["--skus", str(body["skus"]).strip()]
                if body.get("include_razor"):
                    cmd.append("--include-razor")
                if body.get("headless"):
                    cmd.append("--headless")
                self._send_json(_wf_start("wf5", cmd))
                return
            if wf_id == "wf6":
                cmd = [
                    py, "-u", str(WF_DIR / "wf6_affiliate_inbox_and_followup.py"),
                    "--max-replies", str(int(body.get("max_replies") or 20)),
                    "--max-nudges", str(int(body.get("max_nudges") or 10)),
                ]
                if body.get("dry_run"):
                    cmd.append("--dry-run")
                if body.get("cdp_port"):
                    cmd += ["--cdp-port", str(int(body["cdp_port"]))]
                self._send_json(_wf_start("wf6", cmd))
                return
            if wf_id == "wf7":
                cmd = [
                    py, "-u", str(WF_DIR / "wf7_ai_hook_generator.py"),
                    "--skus", str(body.get("skus") or "dishcloth_zero_vn,eyebrow_razor_fulltest,oval_face_sponge_vn,laptop_stand_mini_vn").strip(),
                    "--next-missing", str(int(body.get("next_missing") or 1)),
                    "--publish-to-bank",
                    "--auto-start-comfy",
                ]
                self._send_json(_wf_start("wf7", cmd))
                return
            if wf_id == "wf8":
                cmd = [py, "-u", str(WF_DIR / "wf8_marketing_campaigns_executor.py")]
                if body.get("dry_run"):
                    cmd.append("--dry-run")
                if body.get("only"):
                    cmd += ["--only", str(body["only"]).strip()]
                self._send_json(_wf_start("wf8", cmd))
                return
            if wf_id == "wf9":
                pid_s = str(body.get("product_id") or "").strip()
                kdir = str(body.get("kit_dir") or "").strip()
                if not pid_s or not kdir:
                    self._send_json({"ok": False, "error": "请填写 product_id 与 kit_dir"}, 400)
                    return
                cmd = [py, "-u", str(WF_DIR / "wf9_v3_listing_updater.py"), "--product-id", pid_s, "--kit-dir", kdir]
                self._send_json(_wf_start("wf9", cmd))
                return
            if wf_id == "wf10":
                cmd = [
                    py, "-u", str(WF_DIR / "wf10_auto_dispatch_patrol.py"),
                    "--interval", str(max(30, int(body.get("interval") or 180))),
                    "--max-codex-per-day", str(max(1, int(body.get("max_codex_per_day") or 6))),
                    "--stale-hours", str(float(body.get("stale_hours") or 8.0)),
                ]
                if body.get("no_codex_auto"):
                    cmd.append("--no-codex-auto")
                if body.get("no_pool_refill"):
                    cmd.append("--no-pool-refill")
                if body.get("once"):
                    cmd.append("--once")
                self._send_json(_wf_start("wf10", cmd))
                return
            self._send_json({"ok": False, "error": f"不支持的工作流: {wf_id}"}, 400)
            return

        if path == "/api/workflows/stop":
            wf_id = (body.get("wf_id") or "").strip()
            self._send_json(_wf_stop(wf_id))
            return

        if path == "/api/disk/clean":
            mode = (body.get("mode") or "safe").strip()
            keep = max(0, min(30, int(body.get("keep_samples") if body.get("keep_samples") is not None else 5)))
            res = disk_janitor.run_cleanup(
                dry_run=False,
                keep_samples=keep,
                upload_grace_hours=0,
                reject_days=0,
                include_delisted=True,
                include_sliced_raw=(mode == "deep"),
                raw_days=0,
            )
            res["report"] = disk_janitor.get_disk_report(keep_samples=keep)
            self._send_json(res)
            return

        if path == "/api/ai_hooks/toggle":
            sku = (body.get("sku") or "").strip()
            sid = (body.get("scene_id") or "").strip()
            action = (body.get("action") or "").strip()
            reason = (body.get("reason") or "").strip()
            if not sku or not sid:
                self._send_json({"ok": False, "error": "缺少 sku 或 scene_id"}, 400)
                return
            if action == "quarantine":
                res = wf7_mod.quarantine_hook(sku, sid, reason=reason or "老板在看板手动隔离", score=50, grade="C")
            elif action == "restore":
                res = wf7_mod.restore_hook(sku, sid, reason=reason or "老板在看板人工复核放行")
            else:
                self._send_json({"ok": False, "error": f"不支持的 action: {action}"}, 400)
                return
            self._send_json(res)
            return

        if path == "/api/patrol/tick":
            res = wf10_mod.run_patrol_tick(
                auto_dispatch_codex=bool(body.get("auto_dispatch_codex", True)),
                auto_refill_pool=bool(body.get("auto_refill_pool", True)),
                max_codex_per_day=max(1, int(body.get("max_codex_per_day") or 6)),
                dry_run=bool(body.get("dry_run", False)),
            )
            self._send_json(res)
            return

        if path == "/api/patrol/pool/add":
            title = (body.get("title") or "").strip()
            if not title:
                self._send_json({"ok": False, "error": "请填写后备任务标题"}, 400)
                return
            res = wf10_mod.add_standby_item(
                owner=body.get("owner") or "codex",
                title=title,
                spec=(body.get("spec") or title).strip(),
                priority=body.get("priority") or "high",
                channel=body.get("channel") or "general",
            )
            self._send_json(res)
            return

        if path == "/api/browsers/open":
            port = int(body.get("port") or 9224)
            if port not in (9222, 9223, 9224):
                self._send_json({"ok": False, "error": f"不支持的 CDP 端口: {port}"}, 400)
                return
            ok = cdp_lock.ensure_cdp_browser(port=port, sync_from_port=(9223 if port == 9222 else (9222 if port == 9223 else None)))
            self._send_json({"ok": ok, "port": port, "message": f"Chrome 专窗 CDP {port} 已拉起" if ok else f"拉起 CDP {port} 失败"})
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
