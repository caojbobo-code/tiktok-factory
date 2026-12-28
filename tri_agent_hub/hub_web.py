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
import socket
import subprocess
import sys
import threading
import time
import traceback
from urllib.parse import parse_qs, urlparse

_SERVER_STARTED_AT = time.time()
_CLIENT_DISCONNECT_WINERRORS = {10053, 10054, 10038, 10058, 10057}


def _is_client_disconnect(exc: BaseException) -> bool:
    if isinstance(exc, (ConnectionAbortedError, ConnectionResetError, BrokenPipeError, TimeoutError, socket.timeout)):
        return True
    if isinstance(exc, OSError) and getattr(exc, "winerror", None) in _CLIENT_DISCONNECT_WINERRORS:
        return True
    return False


def _fast_tcp_open(port: int, timeout: float = 0.25) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", int(port)), timeout=timeout):
            return True
    except Exception:
        return False


class HardenedThreadingHTTPServer(ThreadingHTTPServer):
    """Windows-hardened HTTP/1.1 ThreadingHTTPServer:
    - SO_EXCLUSIVEADDRUSE on Windows prevents duplicate processes hijacking port 8799.
    - Quietly swallows normal browser abort/disconnect noise (WinError 10053/10054).
    """
    allow_reuse_address = False
    daemon_threads = True
    request_queue_size = 64

    def server_bind(self):
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            try:
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            except Exception:
                pass
        super().server_bind()

    def handle_error(self, request, client_address):
        _, exc, _ = sys.exc_info()
        if exc is not None and _is_client_disconnect(exc):
            return
        super().handle_error(request, client_address)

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
import wf21_cross_platform_voc_radar as wf21_mod
import wf22_standalone_cod_scout as wf22_mod
import wf23_autonomous_evolution_loop as wf23_mod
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


# ======================= 🎬 视频工厂直播间 / 🛡️ 审批中心 / 📈 P&L =======================
PRODUCTS_DIR = (ROOT_DIR / "products").resolve()
SHARED_FILES_DIR = (HUB_DIR / "shared_files").resolve()
ASSET_PACKS_DIR = (SHARED_FILES_DIR / "asset_packs").resolve()
APPROVALS_FILE = ROOT_DIR / "config" / "approvals_pending.json"
PNL_FILE = ROOT_DIR / "config" / "pnl_latest.json"
VIDEO_STRATEGY_FILE = ROOT_DIR / "config" / "video_strategy_state.json"
FRAMEWORK_WEIGHTS_FILE = ROOT_DIR / "config" / "framework_weights.json"
SHOP_HEALTH_FILE = ROOT_DIR / "config" / "shop_health_alerts.json"
AFFILIATE_FUNNEL_FILE = ROOT_DIR / "config" / "affiliate_funnel_state.json"
JACKCAO_FUNNEL_FILE = ROOT_DIR / "config" / "jackcao_test_funnel.json"
OPS_CHANGELOG_FILE = ROOT_DIR / "config" / "ops_change_log.json"
PROFIT_TARGETS_FILE = ROOT_DIR / "config" / "profit_targets.json"
GUARDRAILS_FILE = ROOT_DIR / "config" / "guardrails.json"
PRODUCT_POOL_FILE = ROOT_DIR / "config" / "product_pool_scored.json"
SUPPLIERS_DB_FILE = ROOT_DIR / "config" / "suppliers_db.json"
RISING_BLACKHORSE_FILE = ROOT_DIR / "config" / "rising_blackhorse_state.json"
DAILY_OPS_PLAN_FILE = ROOT_DIR / "config" / "daily_ops_plan_latest.json"
DAILY_OPS_PLANS_DIR = ROOT_DIR / "config" / "daily_ops_plans"
CHARACTER_CARDS_FILE = ROOT_DIR / "config" / "character_cards.json"
ASSET_PACKS_INDEX_FILE = ROOT_DIR / "config" / "asset_packs_index.json"
SCOUT_12H_ROUNDS_DIR = ROOT_DIR / "config" / "scout_12h_rounds"
TOP6_XLSX_FILE = SHARED_FILES_DIR / "TOP6_黄金暴利组合_平阳仓首批采购执行表_20261208.xlsx"
SHARED_ALLOWED_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".txt", ".json", ".html", ".csv", ".md"}
CONSISTENT_DEMO_META = {
    "mp4_rel": "dishcloth_zero_vn/ai_hooks/samples/ai_hook_dishcloth_zero_vn_demo_chi_lan_consistent.mp4",
    "qc_rel": "dishcloth_zero_vn/ai_hooks/samples/qc_dishcloth_zero_vn_demo_chi_lan_consistent.jpg",
    "title": "Chị Lan × 银丝洗碗巾 · 本机 4080 ¥0 首帧锁死真品一致视频 Demo (90分 A级)",
}
ASSET_PACK_LOCK = threading.Lock()
ASSET_PACK_JOBS: dict[str, dict] = {}
LIVE_SKUS = ("dishcloth_zero_vn", "oval_face_sponge_vn", "laptop_stand_mini_vn", "eyebrow_razor_fulltest")
FRAME_DIR = Path(os.environ.get("TEMP", str(HUB_DIR))) / "tk_hub_live_frames"
_LIVE_CACHE: dict = {}
_LIVE_LOCK = threading.Lock()
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0

COCKPIT_SYNC_STATE_FILE = ROOT_DIR / "config" / "cockpit_sync_state.json"
GAME_MODE_PAUSE_FLAG = ROOT_DIR / "config" / "wf0_game_mode_paused.flag"
COCKPIT_SYNC_LOCK = threading.Lock()
COCKPIT_SYNC_STATE: dict = {
    "running": False,
    "interval_min": 180,
    "last_sync_at": "",
    "last_sync_ts": 0.0,
    "next_sync_ts": 0.0,
    "last_duration_sec": 0.0,
    "last_status": "idle",
    "last_detail": "等待首次自动同步",
    "last_reason": "",
    "run_count": 0,
}


def _is_game_mode_paused() -> bool:
    return GAME_MODE_PAUSE_FLAG.exists()


def _load_cockpit_sync_state():
    saved = _read_json_file(COCKPIT_SYNC_STATE_FILE, {})
    if isinstance(saved, dict):
        with COCKPIT_SYNC_LOCK:
            for k in ("interval_min", "last_sync_at", "last_sync_ts", "last_duration_sec", "last_status", "last_detail", "run_count"):
                if k in saved and saved[k] is not None:
                    COCKPIT_SYNC_STATE[k] = saved[k]
            COCKPIT_SYNC_STATE["interval_min"] = max(60, min(360, int(COCKPIT_SYNC_STATE.get("interval_min") or 180)))
            base_ts = float(COCKPIT_SYNC_STATE.get("last_sync_ts") or 0.0)
            if base_ts <= 0 and PNL_FILE.exists():
                base_ts = PNL_FILE.stat().st_mtime
                COCKPIT_SYNC_STATE["last_sync_ts"] = base_ts
                COCKPIT_SYNC_STATE["last_sync_at"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(base_ts))
            COCKPIT_SYNC_STATE["next_sync_ts"] = max(time.time() + 25.0, base_ts + COCKPIT_SYNC_STATE["interval_min"] * 60.0)


def _save_cockpit_sync_state():
    try:
        with COCKPIT_SYNC_LOCK:
            snap = dict(COCKPIT_SYNC_STATE)
        COCKPIT_SYNC_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        COCKPIT_SYNC_STATE_FILE.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _get_cockpit_sync_state() -> dict:
    now = time.time()
    paused = _is_game_mode_paused()
    with COCKPIT_SYNC_LOCK:
        st = dict(COCKPIT_SYNC_STATE)
    st["paused"] = paused
    if paused and not st.get("running"):
        st["next_sync_in_sec"] = 0
        st["next_sync_at"] = ""
        st["last_status"] = "paused"
        st["last_detail"] = "已随暂停模式静默待命（零浏览器操作）"
        return st
    nxt = float(st.get("next_sync_ts") or 0.0)
    st["next_sync_in_sec"] = max(0, int(nxt - now)) if nxt > 0 else 0
    st["next_sync_at"] = time.strftime("%H:%M:%S", time.localtime(nxt)) if nxt > 0 else ""
    return st


def _cockpit_sync_worker(reason: str):
    t0 = time.time()
    py_exe = Path(sys.executable or "python")
    if py_exe.name.lower() == "pythonw.exe" and py_exe.with_name("python.exe").exists():
        py = str(py_exe.with_name("python.exe"))
    else:
        py = str(py_exe)
    sub_env = dict(os.environ)
    sub_env["PYTHONUTF8"] = "1"
    sub_env["PYTHONIOENCODING"] = "utf-8"
    # Calm stability rule (Boss 2026-12-24): background auto-sync NEVER spams 9222 tabs!
    # WF14 runs strictly --offline on auto ticks (0 tabs); WF18 runs only on explicit manual click.
    wf14_cmd = [py, "-u", str(WF_DIR / "wf14_affiliate_funnel_and_health.py")]
    if reason != "manual":
        wf14_cmd.append("--offline")
    steps = [
        ("p1_official_api", [py, "-u", str(ROOT_DIR / "engine" / "tiktok_marketing_api_client.py")], 60),
        ("wf13_pnl", [py, "-u", str(WF_DIR / "wf13_daily_pnl.py"), "--no-share"], 180),
        ("wf14_health", wf14_cmd, 120),
        ("profit_engine", [py, "-u", str(WF_DIR / "profit_engine.py")], 45),
        ("wf15_jackcao", [py, "-u", str(WF_DIR / "wf15_product_scoring_and_funnel.py"), "--top", "15"], 90),
    ]
    if reason == "manual":
        steps.append(("wf18_plan", [py, "-u", str(WF_DIR / "wf18_daily_ops_planner.py")], 180))
    results = []
    ok_cnt = 0
    aborted_paused = False
    for name, cmd, timeout_s in steps:
        if reason != "manual" and _is_game_mode_paused():
            aborted_paused = True
            results.append(f"{name}:PAUSED")
            break
        try:
            r = subprocess.run(cmd, cwd=str(ROOT_DIR), env=sub_env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout_s, creationflags=_NOWIN)
            if r.returncode == 0:
                ok_cnt += 1
                results.append(f"{name}:OK")
            else:
                results.append(f"{name}:ERR({r.returncode})")
        except subprocess.TimeoutExpired:
            results.append(f"{name}:TIMEOUT")
        except Exception as exc:
            results.append(f"{name}:EXC({str(exc)[:40]})")
    dur = round(time.time() - t0, 1)
    now_ts = time.time()
    with COCKPIT_SYNC_LOCK:
        COCKPIT_SYNC_STATE["running"] = False
        COCKPIT_SYNC_STATE["last_sync_ts"] = now_ts
        COCKPIT_SYNC_STATE["last_sync_at"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now_ts))
        COCKPIT_SYNC_STATE["last_duration_sec"] = dur
        COCKPIT_SYNC_STATE["last_reason"] = reason
        COCKPIT_SYNC_STATE["run_count"] = int(COCKPIT_SYNC_STATE.get("run_count") or 0) + 1
        if aborted_paused:
            COCKPIT_SYNC_STATE["last_status"] = "paused"
            COCKPIT_SYNC_STATE["last_detail"] = "已随暂停模式中止自动同步（零浏览器操作）"
        else:
            COCKPIT_SYNC_STATE["last_status"] = "ok" if ok_cnt == len(steps) else ("partial" if ok_cnt > 0 else "error")
            COCKPIT_SYNC_STATE["last_detail"] = " · ".join(results)
        COCKPIT_SYNC_STATE["next_sync_ts"] = now_ts + max(60, int(COCKPIT_SYNC_STATE.get("interval_min") or 180)) * 60
    _save_cockpit_sync_state()


def _trigger_cockpit_live_sync(reason: str = "manual") -> bool:
    if reason != "manual" and _is_game_mode_paused():
        return False
    with COCKPIT_SYNC_LOCK:
        if COCKPIT_SYNC_STATE.get("running"):
            return False
        COCKPIT_SYNC_STATE["running"] = True
        COCKPIT_SYNC_STATE["last_reason"] = reason
        COCKPIT_SYNC_STATE["last_detail"] = "正在连接店铺后台拉取实时 GMV / 广告 / 健康数据..."
    t = threading.Thread(target=_cockpit_sync_worker, args=(reason,), daemon=True)
    t.start()
    return True


def _cockpit_auto_sync_daemon():
    _load_cockpit_sync_state()
    while True:
        time.sleep(15)
        try:
            if _is_game_mode_paused():
                with COCKPIT_SYNC_LOCK:
                    if not COCKPIT_SYNC_STATE.get("running"):
                        COCKPIT_SYNC_STATE["last_status"] = "paused"
                        COCKPIT_SYNC_STATE["last_detail"] = "已随暂停模式静默待命（零浏览器操作）"
                continue
            with COCKPIT_SYNC_LOCK:
                running = bool(COCKPIT_SYNC_STATE.get("running"))
                nxt = float(COCKPIT_SYNC_STATE.get("next_sync_ts") or 0.0)
            if not running and nxt > 0 and time.time() >= nxt:
                _trigger_cockpit_live_sync(reason="auto_schedule")
        except Exception:
            pass


def _cached(key: str, ttl: float, fn):
    now = time.time()
    with _LIVE_LOCK:
        ent = _LIVE_CACHE.get(key)
        if ent and now - ent[0] < ttl:
            return ent[1]
    val = fn()
    with _LIVE_LOCK:
        _LIVE_CACHE[key] = (time.time(), val)
    return val


def _read_json_file(p: Path, default=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def _list_procs() -> list[dict]:
    """Return [{pid, name, cmd, created}] of python/ffmpeg processes (cached 3s)."""
    def _q():
        try:
            ps = ("Get-CimInstance Win32_Process -Filter \"Name like 'python%' or Name like 'ffmpeg%'\" | "
                  "Select-Object ProcessId,Name,CommandLine,@{n='C';e={$_.CreationDate.ToString('yyyy-MM-dd HH:mm:ss')}} | ConvertTo-Json -Compress")
            out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=8,
                                 creationflags=_NOWIN).stdout.decode("utf-8", "replace").strip()
            data = json.loads(out) if out else []
            if isinstance(data, dict):
                data = [data]
            return [{"pid": d.get("ProcessId"), "name": d.get("Name") or "", "cmd": d.get("CommandLine") or "", "created": d.get("C") or ""} for d in data]
        except Exception:
            return []
    return _cached("procs", 3.0, _q)


def _gpu_stats() -> dict:
    def _q():
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=name,utilization.gpu,utilization.encoder,memory.used,memory.total,temperature.gpu",
                                  "--format=csv,noheader,nounits"], capture_output=True, timeout=5, creationflags=_NOWIN).stdout.decode("utf-8", "replace")
            p = [x.strip() for x in out.strip().splitlines()[0].split(",")]
            return {"ok": True, "name": p[0], "util": int(float(p[1])), "enc": int(float(p[2])),
                    "mem_used": int(float(p[3])), "mem_total": int(float(p[4])), "temp": int(float(p[5]))}
        except Exception as exc:
            return {"ok": False, "error": str(exc)[:120], "util": 0, "enc": 0, "mem_used": 0, "mem_total": 0}
    return _cached("gpu", 1.5, _q)


def _sku_videos(sku: str) -> list[Path]:
    od = PRODUCTS_DIR / sku / "output"
    return [p for p in od.glob("*.mp4")] if od.exists() else []


def _video_url(p: Path) -> str:
    from urllib.parse import quote
    return "/api/media/video?path=" + quote(str(p))


def _live_status() -> dict:
    today = time.strftime("%Y-%m-%d")
    wf4 = _read_json_file(WF4_STATE_FILE, {}) or {}
    procs = _list_procs()
    pids = {p["pid"] for p in procs}
    renders = [p for p in procs if "02_mix_and_render" in p["cmd"]]
    ffmpegs = [p for p in procs if p["name"].lower().startswith("ffmpeg")]
    auditors = [p for p in procs if "07_output_auditor" in p["cmd"]]
    wf4_pid = wf4.get("pid")
    wf4_alive = bool(wf4_pid in pids) or any("wf4_24h_video_factory_loop" in p["cmd"] for p in procs)
    upd = wf4.get("updated_at") or ""
    try:
        stale_s = time.time() - time.mktime(time.strptime(upd, "%Y-%m-%d %H:%M:%S"))
    except Exception:
        stale_s = None

    # per-SKU stats + output videos
    skus, all_vids = [], []
    for sku in LIVE_SKUS:
        st = (wf4.get("skus") or {}).get(sku, {})
        meta = _read_json_file(PRODUCTS_DIR / sku / "output" / "_output_meta.json", {}) or {}
        vids = _sku_videos(sku)
        today_cnt = 0
        for v in vids:
            try:
                mt = v.stat().st_mtime
            except OSError:
                continue
            if time.strftime("%Y-%m-%d", time.localtime(mt)) == today:
                today_cnt += 1
            rec = meta.get(v.name) if isinstance(meta.get(v.name), dict) else {}
            all_vids.append((mt, sku, v, rec))
        skus.append({"sku": sku, "approved": int(st.get("approved") or 0), "target": int(st.get("target") or 500),
                     "core_clips": st.get("core_clips"), "phase": st.get("phase") or "—", "today": today_cnt,
                     "total_videos": len(vids),
                     "audited": sum(1 for r in meta.values() if isinstance(r, dict) and r.get("audit_verdict")),
                     "rejected": sum(1 for r in meta.values() if isinstance(r, dict) and r.get("status") == "rejected")})
    all_vids.sort(key=lambda x: x[0], reverse=True)
    latest = []
    for mt, sku, v, rec in all_vids[:24]:
        mv = re.match(r"(.+?_v\d+)", v.stem)
        qc = v.parent / ("qc_" + (mv.group(1) if mv else v.stem) + ".jpg")
        latest.append({"sku": sku, "file": v.name, "mtime": time.strftime("%m-%d %H:%M:%S", time.localtime(mt)),
                       "url": _video_url(v), "thumb": _video_url(qc) if qc.exists() else "",
                       "score": rec.get("audit_score"), "verdict": rec.get("audit_verdict") or "", "status": rec.get("status") or "pending",
                       "reason": (rec.get("audit_reason") or "")[:80], "duration": rec.get("duration")})

    # pipeline swimlane + strategy state
    vstrat = _read_json_file(VIDEO_STRATEGY_FILE, {}) or {}
    fw_data = _read_json_file(FRAMEWORK_WEIGHTS_FILE, {}) or {}
    sources_by_sku = vstrat.get("sources_by_sku") if isinstance(vstrat.get("sources_by_sku"), dict) else {}
    dedup_by_sku = vstrat.get("dedup_by_sku") if isinstance(vstrat.get("dedup_by_sku"), dict) else {}
    fw_skus = fw_data.get("skus") if isinstance(fw_data.get("skus"), dict) else {}

    qstat = _queue_status_counts()

    def _cnt_sources():
        n_src = 0
        n_clip = 0
        vs = _read_json_file(VIDEO_STRATEGY_FILE, {}) or {}
        s_map = vs.get("sources_by_sku") if isinstance(vs.get("sources_by_sku"), dict) else {}
        if s_map:
            for sku in LIVE_SKUS:
                n_src += int((s_map.get(sku) or {}).get("raw_source_count") or 0)
            if n_src == 0:
                for v in s_map.values():
                    if isinstance(v, dict):
                        n_src += int(v.get("raw_source_count") or 0)
        for sku in LIVE_SKUS:
            sd = PRODUCTS_DIR / sku
            if n_src == 0:
                local_cnt = 0
                for sub in ("raw_videos", "raw", "sources", "downloads"):
                    if (sd / sub).exists():
                        local_cnt += sum(1 for _ in (sd / sub).glob("*.mp4"))
                url_cnt = 0
                uf = sd / "urls.txt"
                if uf.exists():
                    try:
                        url_cnt = sum(1 for ln in uf.read_text(encoding="utf-8", errors="ignore").splitlines()
                                      if ln.strip() and not ln.strip().startswith("#"))
                    except Exception:
                        pass
                n_src += local_cnt + url_cnt
            if (sd / "shot_bank").exists():
                n_clip += sum(1 for _ in (sd / "shot_bank").glob("*/*.mp4"))
        if n_clip == 0 and s_map:
            n_clip = sum(int((v or {}).get("shot_bank_clips") or 0) for v in s_map.values() if isinstance(v, dict))
        return n_src, n_clip

    n_src, n_clip = _cached("srccnt", 30.0, _cnt_sources)
    pipeline = [
        {"key": "sources", "label": "📥 素材源", "count": n_src},
        {"key": "clips", "label": "✂️ 切片库", "count": n_clip},
        {"key": "rendered", "label": "🎞️ 已渲染", "count": sum(s["total_videos"] for s in skus)},
        {"key": "audited", "label": "🧠 已审计", "count": sum(s["audited"] for s in skus)},
        {"key": "queued", "label": "📦 待上传", "count": qstat.get("ready_to_upload", 0)},
        {"key": "uploaded", "label": "🚀 已上传", "count": qstat.get("uploaded", 0)},
    ]

    dedup_dups_total = sum(
        int((d or {}).get("duplicate_pair_count") or 0)
        for d in dedup_by_sku.values()
        if isinstance(d, dict)
    )
    dedup_summary = {
        sku: {
            "duplicate_pair_count": int((dedup_by_sku.get(sku) or {}).get("duplicate_pair_count") or 0),
            "indexed_count": int((dedup_by_sku.get(sku) or {}).get("indexed_count") or 0),
            "max_pairwise_sim": (dedup_by_sku.get(sku) or {}).get("max_pairwise_sim"),
        }
        for sku in LIVE_SKUS
    }
    ab_ratios = {}
    for sku in LIVE_SKUS:
        finfo = fw_skus.get(sku) if isinstance(fw_skus.get(sku), dict) else {}
        abr = finfo.get("ab_hook_ratio") if isinstance(finfo.get("ab_hook_ratio"), dict) else {}
        weights = finfo.get("weights") if isinstance(finfo.get("weights"), dict) else {}
        boosted = [
            k for k, w in sorted(weights.items(), key=lambda kv: -float(kv[1] or 0))
            if float(w or 0) >= 1.5
        ][:3]
        ab_ratios[sku] = {
            "ai_pct": abr.get("ai_pct"),
            "real_pct": abr.get("real_pct"),
            "ai_win_rate": abr.get("ai_win_rate"),
            "real_win_rate": abr.get("real_win_rate"),
            "ai_samples": abr.get("ai_samples"),
            "real_samples": abr.get("real_samples"),
            "ai_avg_score": abr.get("ai_avg_score"),
            "real_avg_score": abr.get("real_avg_score"),
            "winner": abr.get("winner") or "tie",
            "top_boosted": boosted,
            "pruned": list(finfo.get("pruned") or []),
            "uploaded_count": finfo.get("uploaded_count"),
        }
    advisories = []
    for sku in LIVE_SKUS:
        sinfo = sources_by_sku.get(sku) if isinstance(sources_by_sku.get(sku), dict) else {}
        for adv in (sinfo.get("advisories") or []):
            advisories.append({"sku": sku, "advisory": adv})
    strategy = {
        "updated_at": vstrat.get("updated_at") or fw_data.get("updated_at") or "",
        "active_holiday": vstrat.get("active_holiday_template") or {},
        "deficits": vstrat.get("deficit_alerts") if isinstance(vstrat.get("deficit_alerts"), list) else [],
        "deficit_count": int(vstrat.get("deficit_count") or 0),
        "advisories": advisories,
        "dedup_dups": dedup_dups_total,
        "dedup_by_sku": dedup_summary,
        "ab_ratios": ab_ratios,
        "sources_by_sku": {
            sku: int((sources_by_sku.get(sku) or {}).get("raw_source_count") or 0)
            for sku in LIVE_SKUS
        },
    }

    # current job
    job = None
    if renders:
        r = renders[0]
        m_sku = re.search(r"products[\\/]+([A-Za-z0-9_-]+)", r["cmd"])
        m_cnt = re.search(r"--count\s+(\d+)", r["cmd"])
        sku = m_sku.group(1) if m_sku else (wf4.get("active_sku") or "?")
        total = int(m_cnt.group(1)) if m_cnt else None
        try:
            t0 = time.mktime(time.strptime(r["created"], "%Y-%m-%d %H:%M:%S"))
        except Exception:
            t0 = time.time()
        done = sum(1 for (mt, s, v, rec) in all_vids if s == sku and mt >= t0)
        job = {"sku": sku, "count": total, "done": done, "progress": round(100.0 * done / total, 1) if total else None,
               "elapsed_s": int(time.time() - t0), "pid": r["pid"], "started": r["created"], "ffmpeg_procs": len(ffmpegs)}

    # status light
    if renders or ffmpegs:
        light, label = "rendering", "🟢 渲染中"
    elif auditors:
        light, label = "rendering", "🧠 AI 审计中"
    elif not wf4_alive:
        light, label = "error", "🔴 WF4 未运行"
    elif stale_s is not None and stale_s > 1800 and not str((wf4.get("skus") or {}).get(wf4.get("active_sku") or "", {}).get("phase", "")).startswith("render"):
        light, label = "idle", "🟡 空闲 (状态>30分钟未变)"
    else:
        light, label = "sleeping", "🔵 休眠/监听中"
    countdown = None
    if light == "sleeping" and stale_s is not None:
        countdown = max(0, 900 - int(stale_s) % 900)  # WF4 heartbeat every 15min
    return {"ok": True, "now": time.strftime("%Y-%m-%d %H:%M:%S"), "light": light, "label": label,
            "countdown_s": countdown, "wf4": {"pid": wf4_pid, "alive": wf4_alive, "cycle": wf4.get("cycle"),
            "active_sku": wf4.get("active_sku"), "updated_at": upd, "stale_s": int(stale_s) if stale_s is not None else None,
            "queue_pending": wf4.get("queue_pending")},
            "gpu": _gpu_stats(), "job": job, "skus": skus, "pipeline": pipeline, "queue_status": qstat,
            "strategy": strategy, "latest": latest}


def _newest_mp4s(n: int = 4) -> list[Path]:
    best = []
    for sku in LIVE_SKUS:
        od = PRODUCTS_DIR / sku / "output"
        if not od.exists():
            continue
        for p in list(od.glob("*.mp4")) + list(od.glob("_work_*/*.mp4")):
            try:
                mt = p.stat().st_mtime
            except OSError:
                continue
            best.append((mt, p))
    best.sort(key=lambda x: x[0], reverse=True)
    return [p for _, p in best[:n]]


def _ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def _live_frame() -> bytes | None:
    def _make():
        FRAME_DIR.mkdir(parents=True, exist_ok=True)
        out = FRAME_DIR / "live_frame.jpg"
        for src, args in ((s, a) for s in _newest_mp4s(4) for a in (["-sseof", "-0.6"], ["-ss", "0"])):
            try:
                if out.exists():
                    out.unlink()
                subprocess.run([_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", *args, "-i", str(src),
                                "-frames:v", "1", "-vf", "scale=360:-2", "-q:v", "4", str(out)],
                               capture_output=True, timeout=8, creationflags=_NOWIN)
                if out.exists() and out.stat().st_size > 0:
                    data = out.read_bytes()
                    _LIVE_CACHE["frame_last_good"] = (time.time(), data)
                    return data
            except Exception:
                pass
        return (_LIVE_CACHE.get("frame_last_good") or (0, None))[1]
    return _cached("frame", 5.0, _make)


def _safe_product_path(raw: str) -> Path | None:
    if not raw or "\x00" in raw:
        return None
    try:
        rp = Path(raw)
        p = rp.resolve() if rp.is_absolute() else (PRODUCTS_DIR / raw).resolve()
        p.relative_to(PRODUCTS_DIR)
    except Exception:
        return None
    if p.suffix.lower() not in (".mp4", ".jpg", ".jpeg", ".png", ".webp"):
        return None
    return p


def _safe_shared_path(raw: str) -> Path | None:
    if not raw or "\x00" in raw:
        return None
    cleaned = raw.strip().replace("\\", "/").lstrip("/")
    if not cleaned:
        return None
    first_seg = cleaned.split("/", 1)[0]
    if ":" in first_seg or Path(cleaned).is_absolute():
        return None
    try:
        p = (SHARED_FILES_DIR / cleaned).resolve()
        p.relative_to(SHARED_FILES_DIR)
    except Exception:
        return None
    if p.suffix.lower() not in SHARED_ALLOWED_EXTS:
        return None
    return p


def _auditor_lab_overview() -> dict:
    rules_dir = ROOT_DIR / "config" / "auditor_rules"
    fastmoss = _read_json_file(rules_dir / "fastmoss_category_templates.json", {})
    rubric = _read_json_file(rules_dir / "universal_funnel_rubric.json", {})
    lab_raw = _read_json_file(ROOT_DIR / "config" / "auditor_lab_records.json", {"records": []})
    records = lab_raw.get("records") if isinstance(lab_raw, dict) and isinstance(lab_raw.get("records"), list) else []
    calib = _read_json_file(rules_dir / "calibration_state.json", {})
    boss_rules = _read_json_file(rules_dir / "boss_feedback_rules.json", {"rules": [], "benchmarks": []})
    cap_ledger = _read_json_file(ROOT_DIR / "config" / "caption_dedup_ledger.json", {"entries": []})

    rulepacks = {}
    if rules_dir.exists():
        for rp in sorted(rules_dir.glob("rulepack_*.json")):
            d = _read_json_file(rp, {})
            if isinstance(d, dict) and d.get("category"):
                rulepacks[d["category"]] = d

    # Convert absolute storyboard & video paths to safe /api/media/video?path=... URLs
    from urllib.parse import quote as _uquote
    enriched = []
    grade_counts = {"S": 0, "A": 0, "B": 0, "C": 0}
    for r in records[:40]:
        g = str(r.get("grade") or "C")
        grade_counts[g] = grade_counts.get(g, 0) + 1
        sb_p = str(r.get("storyboard_path") or "")
        mp4_p = str(r.get("path") or "")
        item = dict(r)
        item["storyboard_url"] = f"/api/media/video?path={_uquote(sb_p)}" if sb_p else ""
        item["video_url"] = f"/api/media/video?path={_uquote(mp4_p)}" if mp4_p else ""
        enriched.append(item)

    return {
        "ok": True,
        "updated_at": lab_raw.get("updated_at") if isinstance(lab_raw, dict) else "",
        "total_records": len(records),
        "grade_counts": grade_counts,
        "caption_ledger_count": len(cap_ledger.get("entries") or []) if isinstance(cap_ledger, dict) else 0,
        "boss_rules_count": len(boss_rules.get("rules") or []) if isinstance(boss_rules, dict) else 0,
        "boss_benchmarks_count": len(boss_rules.get("benchmarks") or []) if isinstance(boss_rules, dict) else 0,
        "boss_feedback_rules": boss_rules,
        "fastmoss_templates": fastmoss,
        "rubric": rubric,
        "rulepacks": rulepacks,
        "calibration": calib,
        "records": enriched,
    }


def _save_auditor_boss_feedback(body: dict) -> dict:
    file_name = str(body.get("file") or "").strip()
    sku = str(body.get("sku") or "").strip()
    category = str(body.get("category") or "kitchen_cleaning").strip()
    verdict = str(body.get("verdict") or "").strip()  # approve_benchmark | reject
    rule_zh = str(body.get("rule_zh") or "").strip()
    if not file_name or verdict not in ("approve_benchmark", "reject"):
        return {"ok": False, "error": "需要 file 与 verdict (approve_benchmark / reject)"}

    rules_dir = ROOT_DIR / "config" / "auditor_rules"
    rules_dir.mkdir(parents=True, exist_ok=True)
    bp = rules_dir / "boss_feedback_rules.json"
    bdata = _read_json_file(bp, {"rules": [], "benchmarks": []})
    if not isinstance(bdata, dict):
        bdata = {"rules": [], "benchmarks": []}
    now_s = time.strftime("%Y-%m-%d %H:%M:%S")
    entry = {
        "ts": now_s,
        "file": file_name,
        "sku": sku,
        "category": category,
        "verdict": verdict,
        "rule_zh": rule_zh or ("老板标杆点赞，后续出片与审片优先对齐此风格" if verdict == "approve_benchmark" else "老板人工打回，严禁复现此类问题"),
    }
    if verdict == "approve_benchmark":
        bdata.setdefault("benchmarks", []).append(entry)
    else:
        bdata.setdefault("rules", []).append(entry)
    bp.write_text(json.dumps(bdata, ensure_ascii=False, indent=2), encoding="utf-8")

    # Reflect boss feedback onto the lab record immediately
    lp = ROOT_DIR / "config" / "auditor_lab_records.json"
    lraw = _read_json_file(lp, {"records": []})
    if isinstance(lraw, dict) and isinstance(lraw.get("records"), list):
        for r in lraw["records"]:
            if r.get("file") == file_name:
                r["boss_feedback"] = entry
                break
        lp.write_text(json.dumps(lraw, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "saved": entry}


def _trigger_auditor_calibration() -> dict:
    try:
        import importlib.util as _ilu
        spec = _ilu.spec_from_file_location("aud_cal_hub", ROOT_DIR / "engine" / "07c_auditor_calibrator.py")
        mod = _ilu.module_from_spec(spec)
        spec.loader.exec_module(mod)
        st = mod.run_calibration(extract_vlm_rules=True)
        return {"ok": True, "calibration": st}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _approvals_list() -> dict:
    data = _read_json_file(APPROVALS_FILE, [])
    items = data if isinstance(data, list) else (data.get("items") or data.get("approvals") or []) if isinstance(data, dict) else []
    guardrails_cfg = _read_json_file(GUARDRAILS_FILE, {})
    if not isinstance(guardrails_cfg, dict):
        guardrails_cfg = {}
    changelog = _read_json_file(OPS_CHANGELOG_FILE, [])
    if not isinstance(changelog, list):
        changelog = []
    return {
        "ok": True,
        "exists": APPROVALS_FILE.exists(),
        "items": items,
        "guardrails": guardrails_cfg,
        "change_log": list(reversed(changelog[-30:])),
    }


def _queue_status_counts() -> dict[str, int]:
    def _q():
        q = _read_json_file(QUEUE_FILE, {}) or {}
        qitems = q if isinstance(q, list) else (q.get("items") or [])
        qstat: dict[str, int] = {}
        for it in qitems:
            if isinstance(it, dict):
                k = it.get("status") or "?"
                qstat[k] = qstat.get(k, 0) + 1
        return qstat
    return _cached("qstat", 10.0, _q)


def _outreach_ledger_summary() -> dict:
    def _q():
        ld = _read_json_file(OUTREACH_LEDGER, {})
        if not isinstance(ld, dict):
            return {"total_invited": 0, "batches": 0}
        total = int(ld.get("total_invited") or len(ld.get("invited_handles") or []))
        batches = len(ld.get("batches") or ld.get("waves") or [])
        return {"total_invited": total, "batches": batches}
    return _cached("outreach_sum", 15.0, _q)


def _bshop_official_api_snapshot(force_refresh: bool = False) -> dict:
    """Pure read-only B-shop Marketing API v1.3 snapshot for 8799 Mission Control (ZERO secrets, ZERO C-shop touch)."""
    try:
        eng_dir = str(ROOT_DIR / "engine")
        if eng_dir not in sys.path:
            sys.path.insert(0, eng_dir)
        import tiktok_marketing_api_client as tt_api
        # Instant read from disk cache unless force_refresh=True so /api/cockpit NEVER blocks!
        if not force_refresh:
            cp = tt_api.SNAPSHOT_CACHE_PATH
            if cp.exists():
                cached = _read_json_file(cp, None)
                if isinstance(cached, dict) and cached.get("ok"):
                    cached["cache_age_s"] = round(max(0.0, time.time() - cp.stat().st_mtime), 1)
                    cached["v2_gates"] = tt_api.get_v2_sku_gate_summary()
                    return cached
            # If cache missing, return fast metadata without blocking cockpit load
            creds = tt_api.load_p1_credentials()
            return {
                "ok": False,
                "needs_refresh": True,
                "p1_api": {
                    "app_name": tt_api.B_SHOP_APP_NAME,
                    "app_id": tt_api.B_SHOP_APP_ID,
                    "status": "Approved · Online" if creds["has_token"] else "Missing Token",
                    "has_token": creds["has_token"],
                    "masked_token": creds["masked_token"],
                    "advertiser_id": tt_api.B_SHOP_ADVERTISER_ID,
                    "store_id": tt_api.B_SHOP_STORE_ID,
                },
                "p2_api": {"app_name": "KimCat B-Shop Video Publisher", "app_id": tt_api.P2_APP_ID, "status": tt_api.P2_APP_STATUS},
                "v2_gates": tt_api.get_v2_sku_gate_summary(),
                "campaigns": [],
                "summary_today": {},
                "summary_7d": {},
            }
        return tt_api.load_cached_b_shop_snapshot(max_age_s=0, force_refresh=True, days=7)
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:240], "campaigns": []}


def _cockpit_data() -> dict:
    pnl = _read_json_file(PNL_FILE, {})
    if not isinstance(pnl, dict):
        pnl = {}
    health = _read_json_file(SHOP_HEALTH_FILE, {})
    if not isinstance(health, dict):
        health = {}
    aff_raw = _read_json_file(AFFILIATE_FUNNEL_FILE, {})
    if not isinstance(aff_raw, dict):
        aff_raw = {}
    psr = aff_raw.get("pending_sample_requests") if isinstance(aff_raw.get("pending_sample_requests"), dict) else {}
    segs = aff_raw.get("creator_segments") if isinstance(aff_raw.get("creator_segments"), dict) else {}
    affiliate_summary = {
        "updated_at": aff_raw.get("updated_at") or "",
        "stages": aff_raw.get("stages") or {},
        "conversion_rates": aff_raw.get("conversion_rates") or {},
        "sample_tabs": aff_raw.get("sample_tabs") or {},
        "affiliate_7d": aff_raw.get("affiliate_7d") or {},
        "pending_samples": {
            "total": int(psr.get("total") or 0),
            "recommend_approve_count": int(psr.get("recommend_approve_count") or 0),
            "recommend_reject_count": int(psr.get("recommend_reject_count") or 0),
        },
        "segments": {
            "S_tier": int((segs.get("S_tier") or {}).get("count") or 0),
            "A_tier": int((segs.get("A_tier") or {}).get("count") or 0),
            "B_tier": int((segs.get("B_tier") or {}).get("count") or 0),
        },
    }

    jc_raw = _read_json_file(JACKCAO_FUNNEL_FILE, {})
    if not isinstance(jc_raw, dict):
        jc_raw = {}
    jackcao_summary = {
        "generated_at": jc_raw.get("generated_at") or "",
        "shop": jc_raw.get("shop") or "jackcao",
        "shop_id": jc_raw.get("shop_id") or "",
        "promotion_rule": jc_raw.get("promotion_rule") or "",
        "summary": jc_raw.get("summary") or {},
        "skus": [
            {
                "pid": s.get("pid"),
                "name_zh": s.get("name_zh"),
                "price_text": s.get("price_text"),
                "open_commission_pct": s.get("open_commission_pct"),
                "listing_status": s.get("listing_status"),
                "day_number": s.get("day_number"),
                "orders": s.get("orders"),
                "creator_shares": s.get("creator_shares"),
                "atc_rate_pct": s.get("atc_rate_pct"),
                "decision": s.get("decision"),
            }
            for s in (jc_raw.get("skus") or [])
            if isinstance(s, dict)
        ],
    }

    wf4 = _read_json_file(WF4_STATE_FILE, {})
    if not isinstance(wf4, dict):
        wf4 = {}

    outreach = _outreach_ledger_summary()

    appr_raw = _read_json_file(APPROVALS_FILE, [])
    appr_items = appr_raw if isinstance(appr_raw, list) else (appr_raw.get("items") or appr_raw.get("approvals") or []) if isinstance(appr_raw, dict) else []
    pending_count = sum(1 for x in appr_items if isinstance(x, dict) and (x.get("status") or "pending") == "pending")

    changelog_raw = _read_json_file(OPS_CHANGELOG_FILE, [])
    changelog = list(reversed(changelog_raw[-10:])) if isinstance(changelog_raw, list) else []

    vstrat = _read_json_file(VIDEO_STRATEGY_FILE, {})
    if not isinstance(vstrat, dict):
        vstrat = {}
    s_map = vstrat.get("sources_by_sku") if isinstance(vstrat.get("sources_by_sku"), dict) else {}
    d_map = vstrat.get("dedup_by_sku") if isinstance(vstrat.get("dedup_by_sku"), dict) else {}
    video_strategy = {
        "updated_at": vstrat.get("updated_at") or "",
        "active_holiday": vstrat.get("active_holiday_template") or {},
        "deficit_count": int(vstrat.get("deficit_count") or 0),
        "total_raw_sources": sum(int((v or {}).get("raw_source_count") or 0) for v in s_map.values() if isinstance(v, dict)),
        "total_dedup_dups": sum(int((v or {}).get("duplicate_pair_count") or 0) for v in d_map.values() if isinstance(v, dict)),
    }

    fw_raw = _read_json_file(FRAMEWORK_WEIGHTS_FILE, {})
    fw_baseline = fw_raw.get("shop_baseline_totals") if isinstance(fw_raw, dict) and isinstance(fw_raw.get("shop_baseline_totals"), dict) else {}

    qstat = _queue_status_counts()
    wf4_skus = wf4.get("skus") if isinstance(wf4.get("skus"), dict) else {}
    uploaded_cnt = int(qstat.get("uploaded", 0))
    queued_cnt = int(qstat.get("ready_to_upload", 0)) + int(qstat.get("pending", 0))
    approved_total = max(
        uploaded_cnt,
        sum(int((v or {}).get("approved") or 0) for v in wf4_skus.values() if isinstance(v, dict)),
    )
    target_total = max(
        2000,
        sum(int((v or {}).get("target") or 500) for v in wf4_skus.values() if isinstance(v, dict)),
    )

    rising = _read_json_file(RISING_BLACKHORSE_FILE, {})
    if not isinstance(rising, dict):
        rising = {}

    daily_plan = _read_json_file(DAILY_OPS_PLAN_FILE, None)
    if not isinstance(daily_plan, dict):
        daily_plan = None

    return {
        "ok": True,
        "now": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pnl": pnl,
        "daily_ops_plan": daily_plan,
        "framework_baseline": fw_baseline,
        "health_alerts": health,
        "affiliate_summary": affiliate_summary,
        "jackcao_summary": jackcao_summary,
        "wf4": wf4,
        "outreach": outreach,
        "approvals": {"pending_count": pending_count, "total_count": len(appr_items)},
        "change_log": changelog,
        "video_strategy": video_strategy,
        "rising": rising,
        "telemetry_sync": _get_cockpit_sync_state(),
        "bshop_official_api": _bshop_official_api_snapshot(force_refresh=False),
        "videos_summary": {
            "uploaded_count": uploaded_cnt,
            "queued_count": queued_cnt,
            "approved_total": approved_total,
            "target_total": target_total,
        },
    }


def _ops_data() -> dict:
    pt = _read_json_file(PROFIT_TARGETS_FILE, {})
    ha = _read_json_file(SHOP_HEALTH_FILE, {})
    gr = _read_json_file(GUARDRAILS_FILE, {})
    cl = _read_json_file(OPS_CHANGELOG_FILE, [])
    return {
        "ok": True,
        "profit_targets": pt if isinstance(pt, dict) else {},
        "health_alerts": ha if isinstance(ha, dict) else {},
        "guardrails": gr if isinstance(gr, dict) else {},
        "change_log": list(reversed(cl)) if isinstance(cl, list) else [],
    }


def _affiliate_funnel_data() -> dict:
    funnel = _read_json_file(AFFILIATE_FUNNEL_FILE, {})
    wf6 = _read_json_file(WF6_STATE_FILE, {})
    if not isinstance(funnel, dict):
        funnel = {}
    if not isinstance(wf6, dict):
        wf6 = {}
    res = dict(funnel)
    res["ok"] = True
    res["funnel"] = funnel
    res["wf6"] = wf6
    return res


def _load_videos_by_pid() -> dict[str, list[dict]]:
    def _q():
        vmap: dict[str, list[dict]] = {}
        seen_urls: dict[str, set[str]] = {}

        def _add(pid_s: str, url: str, label: str, hook: str):
            pid_k = str(pid_s or "").strip()
            u = str(url or "").strip()
            if not pid_k or not u:
                return
            su = seen_urls.setdefault(pid_k, set())
            if u in su:
                return
            su.add(u)
            vmap.setdefault(pid_k, []).append({
                "url": u,
                "label": str(label or "").strip(),
                "hook": str(hook or "").strip(),
            })

        if SCOUT_12H_ROUNDS_DIR.exists():
            for fp in sorted(SCOUT_12H_ROUNDS_DIR.glob("*.json")):
                rd = _read_json_file(fp, {})
                if not isinstance(rd, dict):
                    continue
                for prod in rd.get("products") or []:
                    if not isinstance(prod, dict):
                        continue
                    pid_s = str(prod.get("pid") or "").strip()
                    for tv in prod.get("tiktok_videos") or []:
                        if isinstance(tv, dict):
                            _add(pid_s, tv.get("url") or "", tv.get("label") or "", tv.get("hook") or "")
                        elif isinstance(tv, str):
                            _add(pid_s, tv, "", "")

        if TOP6_XLSX_FILE.exists():
            try:
                import openpyxl
                wb = openpyxl.load_workbook(str(TOP6_XLSX_FILE), data_only=False)
                if "TikTok爆款参考视频库" in wb.sheetnames:
                    ws = wb["TikTok爆款参考视频库"]
                    for r in range(2, ws.max_row + 1):
                        fm_cell = ws.cell(r, 2)
                        vid_cell = ws.cell(r, 3)
                        perf_cell = ws.cell(r, 4)
                        hook_cell = ws.cell(r, 5)
                        fm_txt = (fm_cell.hyperlink.target if fm_cell.hyperlink else None) or str(fm_cell.value or "")
                        m = re.search(r"/(\d{15,25})", fm_txt)
                        if not m:
                            continue
                        pid_s = m.group(1)
                        vurl = (vid_cell.hyperlink.target if vid_cell.hyperlink else None) or str(vid_cell.value or "")
                        _add(pid_s, vurl, str(perf_cell.value or ""), str(hook_cell.value or ""))
                wb.close()
            except Exception:
                pass
        return vmap

    return _cached("scout_videos_by_pid", 60.0, _q)


def _asset_pack_jobs_snapshot() -> dict[str, dict]:
    with ASSET_PACK_LOCK:
        out = {}
        for k, v in ASSET_PACK_JOBS.items():
            out[k] = {
                "pid": v.get("pid"),
                "char_id": v.get("char_id"),
                "status": v.get("status"),
                "started_at": v.get("started_at"),
                "finished_at": v.get("finished_at"),
                "exit_code": v.get("exit_code"),
                "error": v.get("error"),
            }
        return out


def _scout_pool_data() -> dict:
    pool = _read_json_file(PRODUCT_POOL_FILE, {})
    jc = _read_json_file(JACKCAO_FUNNEL_FILE, {})
    sup = _read_json_file(SUPPLIERS_DB_FILE, {})
    rising = _read_json_file(RISING_BLACKHORSE_FILE, {})
    cards = _read_json_file(CHARACTER_CARDS_FILE, {})
    packs_idx = _read_json_file(ASSET_PACKS_INDEX_FILE, {})
    demo = dict(CONSISTENT_DEMO_META)
    demo["exists"] = (PRODUCTS_DIR / demo["mp4_rel"]).exists()
    demo["qc_exists"] = (PRODUCTS_DIR / demo["qc_rel"]).exists()
    return {
        "ok": True,
        "pool": pool if isinstance(pool, dict) else {},
        "jackcao_funnel": jc if isinstance(jc, dict) else {},
        "suppliers": sup if isinstance(sup, dict) else {},
        "rising": rising if isinstance(rising, dict) else {},
        "character_cards": cards if isinstance(cards, dict) else {},
        "asset_packs_index": packs_idx if isinstance(packs_idx, dict) else {},
        "consistent_demo": demo,
        "videos_by_pid": _load_videos_by_pid(),
        "asset_pack_jobs": _asset_pack_jobs_snapshot(),
    }


def _valid_pid(pid: str) -> bool:
    return bool(pid and re.fullmatch(r"[A-Za-z0-9_-]{3,40}", pid))


def _resolve_asset_pack_pid(pid: str) -> str:
    pdir = ASSET_PACKS_DIR / pid
    if (pdir / "manifest.json").exists():
        return pid
    idx = _read_json_file(ASSET_PACKS_INDEX_FILE, {})
    if isinstance(idx, dict):
        jmap = idx.get("jackcao_pid_map")
        if isinstance(jmap, dict) and pid in jmap:
            mapped = str(jmap[pid]).strip()
            if _valid_pid(mapped):
                return mapped
    return pid


def _get_asset_pack_status(pid: str) -> dict:
    if not _valid_pid(pid):
        return {"ok": False, "error": "Invalid pid"}
    rpid = _resolve_asset_pack_pid(pid)
    pdir = ASSET_PACKS_DIR / rpid
    exists = (pdir / "manifest.json").exists()
    with ASSET_PACK_LOCK:
        job = ASSET_PACK_JOBS.get(pid) or ASSET_PACK_JOBS.get(rpid)
        job_snap = None
        if job:
            job_snap = {
                "pid": job.get("pid"),
                "char_id": job.get("char_id"),
                "status": job.get("status"),
                "started_at": job.get("started_at"),
                "finished_at": job.get("finished_at"),
                "exit_code": job.get("exit_code"),
                "error": job.get("error"),
                "logs": list(job.get("logs") or [])[-40:],
            }
    st = job_snap["status"] if job_snap else ("done" if exists else "idle")
    return {
        "ok": True,
        "pid": pid,
        "resolved_pid": rpid,
        "status": st,
        "exists": exists,
        "job": job_snap,
    }


def _get_asset_pack_data(pid: str) -> dict:
    if not _valid_pid(pid):
        return {"ok": False, "error": "Invalid pid"}
    rpid = _resolve_asset_pack_pid(pid)
    pdir = ASSET_PACKS_DIR / rpid
    mf_path = pdir / "manifest.json"
    pj_path = pdir / "04_video_prompts.json"
    pt_path = pdir / "04_video_prompts.txt"
    exists = mf_path.exists()
    manifest = _read_json_file(mf_path, None) if exists else None
    prompts_json = _read_json_file(pj_path, None) if pj_path.exists() else None
    prompts_txt = ""
    if pt_path.exists():
        try:
            prompts_txt = pt_path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            prompts_txt = ""

    from urllib.parse import quote
    def _shared_url(fname: str) -> str:
        rel = f"asset_packs/{rpid}/{fname}"
        return "/api/media/shared?path=" + quote(rel, safe="/") if (pdir / fname).exists() else ""

    frame_names = [
        "03_frame_01_hook.png",
        "03_frame_02_demo.png",
        "03_frame_03_contrast.png",
        "03_frame_04_cta.png",
    ]
    frames_urls = []
    for fn in frame_names:
        u = _shared_url(fn)
        if u:
            frames_urls.append({"file": fn, "url": u})

    web_urls = {
        "white_bg_views": _shared_url("01_white_bg_views.png"),
        "detail_4grid": _shared_url("02_detail_4grid.png"),
        "storyboard_9x16": _shared_url("03_storyboard_9x16.png"),
        "frames_9x16": frames_urls,
        "video_prompts_json": _shared_url("04_video_prompts.json"),
        "video_prompts_txt": _shared_url("04_video_prompts.txt"),
    }
    st_info = _get_asset_pack_status(pid)
    return {
        "ok": True,
        "pid": pid,
        "resolved_pid": rpid,
        "exists": exists,
        "status": st_info.get("status"),
        "job": st_info.get("job"),
        "manifest": manifest,
        "prompts_json": prompts_json,
        "prompts_txt": prompts_txt,
        "web_urls": web_urls,
    }


def _run_asset_pack_worker(pid: str, char_id: str, force: bool = False):
    py = silent_win.console_python()
    cmd = [py, "-u", str(WF_DIR / "wf16_asset_pack_and_rising.py"), "--generate-pack", pid, "--char", char_id]
    if force:
        cmd.append("--force")
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONUNBUFFERED="1")
    popen_kwargs: dict = {}
    if os.name == "nt":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
        popen_kwargs["startupinfo"] = si
        popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | _NOWIN
    try:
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
        assert proc.stdout is not None
        for line in iter(proc.stdout.readline, ""):
            txt = line.rstrip("\r\n")
            if txt:
                with ASSET_PACK_LOCK:
                    if pid in ASSET_PACK_JOBS:
                        ASSET_PACK_JOBS[pid]["logs"].append(txt)
        rc = proc.wait()
        with ASSET_PACK_LOCK:
            job = ASSET_PACK_JOBS.get(pid)
            if job:
                job["exit_code"] = rc
                job["finished_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
                if rc == 0:
                    job["status"] = "done"
                    job["error"] = ""
                else:
                    job["status"] = "error"
                    tail = list(job["logs"])[-3:]
                    job["error"] = f"Exit code {rc}: " + " | ".join(tail)
    except Exception as exc:
        with ASSET_PACK_LOCK:
            job = ASSET_PACK_JOBS.get(pid)
            if job:
                job["status"] = "error"
                job["finished_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
                job["error"] = str(exc)


def _start_asset_pack_generate(pid: str, char_id: str = "auto", force: bool = False) -> dict:
    pid_s = str(pid or "").strip()
    if not _valid_pid(pid_s):
        return {"ok": False, "error": "Invalid pid"}
    cid = str(char_id or "auto").strip() or "auto"
    if cid not in ("auto", "vn_homemaker_lan", "vn_office_minh_anh"):
        return {"ok": False, "error": f"Invalid char_id: {cid}"}
    with ASSET_PACK_LOCK:
        cur = ASSET_PACK_JOBS.get(pid_s)
        if cur and cur.get("status") == "generating":
            return {"ok": True, "pid": pid_s, "char_id": cur.get("char_id"), "status": "generating", "already_running": True}
        ASSET_PACK_JOBS[pid_s] = {
            "pid": pid_s,
            "char_id": cid,
            "status": "generating",
            "started_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "finished_at": "",
            "exit_code": None,
            "error": "",
            "logs": deque([f"[WF16] 启动 4 件套生成: pid={pid_s} char={cid}"], maxlen=80),
        }
    threading.Thread(target=_run_asset_pack_worker, args=(pid_s, cid, bool(force)), daemon=True).start()
    return {"ok": True, "pid": pid_s, "char_id": cid, "status": "generating"}


def _run_track_rising(force_snapshot: bool = False) -> dict:
    py = silent_win.console_python()
    cmd = [py, "-u", str(WF_DIR / "wf16_asset_pack_and_rising.py"), "--track-rising"]
    if force_snapshot:
        cmd.append("--force-snapshot")
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONUNBUFFERED="1")
    run_kwargs: dict = {}
    if os.name == "nt":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
        run_kwargs["startupinfo"] = si
        run_kwargs["creationflags"] = _NOWIN
    try:
        res = subprocess.run(
            cmd,
            cwd=str(ROOT_DIR),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            env=env,
            **run_kwargs,
        )
        rising = _read_json_file(RISING_BLACKHORSE_FILE, {})
        if res.returncode != 0:
            return {
                "ok": False,
                "exit_code": res.returncode,
                "error": (res.stderr or res.stdout or "track_rising failed")[-400:],
                "rising": rising if isinstance(rising, dict) else {},
            }
        return {
            "ok": True,
            "exit_code": 0,
            "stdout": (res.stdout or "").strip(),
            "rising": rising if isinstance(rising, dict) else {},
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _faq_match(msg: str) -> dict:
    try:
        import wf14b_vn_customer_faq_helper as faq_mod
        res = faq_mod.match_faq(msg or "")
        return {"ok": True, "result": res}
    except Exception as exc:
        return {"ok": False, "error": f"faq helper error: {exc}"}


def _approvals_decide(aid, decision: str) -> dict:
    if decision not in ("approve", "reject"):
        return {"ok": False, "error": "decision must be approve|reject"}
    try:
        import guardrails  # workflows/guardrails.py (sys.path includes WF_DIR)
        res = guardrails.approve(aid) if decision == "approve" else guardrails.reject(aid)
        return {"ok": True, "via": "guardrails", "result": res}
    except ImportError:
        pass
    except Exception as exc:
        return {"ok": False, "error": f"guardrails error: {exc}"}
    data = _read_json_file(APPROVALS_FILE, [])
    items = data if isinstance(data, list) else (data.get("items") or [])
    hit = False
    for it in items:
        if isinstance(it, dict) and str(it.get("id")) == str(aid):
            it["status"] = "approved" if decision == "approve" else "rejected"
            it["decided_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            hit = True
    if not hit:
        return {"ok": False, "error": f"approval {aid} not found"}
    APPROVALS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "via": "json"}


class HubHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def setup(self):
        super().setup()
        try:
            self.request.settimeout(30.0)
        except Exception:
            pass

    def handle(self):
        try:
            super().handle()
        except Exception as exc:
            if not _is_client_disconnect(exc):
                raise

    def log_message(self, fmt, *args):
        pass

    def _safe_write(self, data: bytes):
        try:
            self.wfile.write(data)
        except Exception as exc:
            if _is_client_disconnect(exc):
                self.close_connection = True
                return
            raise

    def _send_json(self, obj, status: int = 200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self._safe_write(body)

    def _read_json(self) -> dict:
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n) if n > 0 else b"{}"
        if not raw.strip():
            return {}
        return json.loads(raw.decode("utf-8"))

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _send_media_file(self, file_path: Path):
        if not file_path.exists() or not file_path.is_file():
            self.send_error(404, "Media not found")
            return
        ext = file_path.suffix.lower()
        ctype_map = {
            ".mp4": "video/mp4",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".webp": "image/webp",
            ".txt": "text/plain; charset=utf-8",
            ".md": "text/markdown; charset=utf-8",
            ".csv": "text/csv; charset=utf-8",
            ".html": "text/html; charset=utf-8",
            ".json": "application/json; charset=utf-8",
        }
        ctype = ctype_map.get(ext, "application/octet-stream")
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
                        self._safe_write(chunk)
                        if self.close_connection:
                            return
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
                self._safe_write(chunk)
                if self.close_connection:
                    return

    def do_GET(self):
        try:
            self._do_GET_impl()
        except Exception as exc:
            if _is_client_disconnect(exc):
                self.close_connection = True
                return
            print(f"[HUB GET ERR] {self.path}: {exc}", flush=True)
            self.close_connection = True
            try:
                self._send_json({"ok": False, "error": str(exc)}, 500)
            except Exception:
                pass

    def _do_GET_impl(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/api/health":
            self._send_json({
                "ok": True,
                "service": "tri_agent_hub",
                "pid": os.getpid(),
                "uptime_s": round(time.time() - _SERVER_STARTED_AT, 1),
            })
            return

        if path in ("/", "/index.html"):
            html = (HUB_DIR / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self._safe_write(html)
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
            self._send_json(_cached("disk_report", 20.0, lambda: disk_janitor.get_disk_report(keep_samples=5)))
            return
        if path == "/api/ai_hooks":
            self._send_json(_list_ai_hooks_gallery())
            return
        if path == "/api/patrol/status":
            self._send_json(wf10_mod.get_patrol_status())
            return
        if path == "/api/browsers/status":
            self._send_json(_cached("browsers_status", 6.0, lambda: {
                "ok": True,
                "ports": {
                    "9222": {"label": "本土店传片/活动 (Kim Cát)", "up": _fast_tcp_open(9222)},
                    "9223": {"label": "本土店7×24达人建联 (WF3)", "up": _fast_tcp_open(9223)},
                    "9224": {"label": "跨境店零库存测品专窗 (jackcao+妙手ERP)", "up": _fast_tcp_open(9224)},
                    "9225": {"label": "Zalo 达人私域客服专窗 (WF31)", "up": _fast_tcp_open(9225)},
                },
            }))
            return
        if path == "/favicon.ico":
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if path == "/api/video/live":
            self._send_json(_live_status())
            return
        if path == "/api/video/frame":
            data = _live_frame()
            if not data:
                self.send_error(404, "No frame available")
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self._safe_write(data)
            return
        if path == "/api/media/video":
            fp = _safe_product_path((qs.get("path") or [""])[0])
            if not fp:
                self.send_error(403, "Path not allowed")
                return
            self._send_media_file(fp)
            return
        if path == "/api/media/shared":
            fp = _safe_shared_path((qs.get("path") or [""])[0])
            if not fp:
                self.send_error(403, "Path not allowed")
                return
            self._send_media_file(fp)
            return
        if path == "/api/approvals":
            self._send_json(_approvals_list())
            return
        if path == "/api/pnl":
            self._send_json({"ok": True, "exists": PNL_FILE.exists(), "data": _read_json_file(PNL_FILE, None)})
            return
        if path == "/api/cockpit":
            self._send_json(_cockpit_data())
            return
        if path == "/api/bshop_official_api":
            force_ref = (qs.get("refresh") or ["0"])[0] in ("1", "true", "yes")
            self._send_json(_bshop_official_api_snapshot(force_refresh=force_ref))
            return
        if path == "/api/daily-ops/latest":
            history = []
            if DAILY_OPS_PLANS_DIR.exists():
                for fp in sorted(DAILY_OPS_PLANS_DIR.glob("day_*.json"), reverse=True)[:14]:
                    d = _read_json_file(fp, {})
                    if isinstance(d, dict):
                        history.append({"day": d.get("day_number"), "date": d.get("vn_date"), "file": fp.name})
            self._send_json({"ok": True, "plan": _read_json_file(DAILY_OPS_PLAN_FILE, None), "history": history})
            return
        if path == "/api/auditor-lab/overview":
            self._send_json(_auditor_lab_overview())
            return
        if path == "/api/ops":
            self._send_json(_ops_data())
            return
        if path == "/api/affiliate/funnel":
            self._send_json(_affiliate_funnel_data())
            return
        if path == "/api/scout/pool":
            self._send_json(_scout_pool_data())
            return
        if path == "/api/voc/overview":
            self._send_json(wf21_mod.get_overview())
            return
        if path == "/api/voc/scan/status":
            with wf21_mod.SCAN_LOCK:
                st = dict(wf21_mod.SCAN_STATE)
            self._send_json({"ok": True, "scan_state": st})
            return
        if path == "/api/voc/items":
            kw_raw = (qs.get("keyword_id") or [""])[0].strip()
            kw_id = int(kw_raw) if kw_raw.isdigit() else None
            plat = (qs.get("platform") or ["all"])[0]
            gap_only = (qs.get("gap_only") or ["0"])[0] == "1"
            starred_only = (qs.get("starred_only") or ["0"])[0] == "1"
            scaling_only = (qs.get("scaling_only") or ["0"])[0] == "1"
            q_search = (qs.get("search") or [""])[0]
            sort_by = (qs.get("sort") or ["score"])[0]
            try:
                lim = int((qs.get("limit") or ["80"])[0])
            except Exception:
                lim = 80
            self._send_json(
                wf21_mod.list_items(
                    keyword_id=kw_id,
                    platform=plat,
                    gap_only=gap_only,
                    starred_only=starred_only,
                    scaling_only=scaling_only,
                    search=q_search,
                    sort=sort_by,
                    limit=lim,
                )
            )
            return
        if path == "/api/standalone/overview":
            self._send_json(wf22_mod.get_pool_overview())
            return
        if path == "/api/standalone/scan/status":
            with wf22_mod.SCAN_LOCK:
                st = dict(wf22_mod.SCAN_STATE)
            self._send_json({"ok": True, "scan_state": st})
            return
        if path == "/api/standalone/items":
            cat = (qs.get("category") or ["all"])[0]
            grade = (qs.get("grade") or ["all"])[0]
            try:
                md = int((qs.get("min_days") or ["0"])[0])
            except Exception:
                md = 0
            q_s = (qs.get("search") or [""])[0]
            sort_b = (qs.get("sort") or ["days"])[0]
            try:
                lim = int((qs.get("limit") or ["120"])[0])
            except Exception:
                lim = 120
            self._send_json(
                wf22_mod.list_pool_items(
                    category=cat, grade=grade, min_days=md, search=q_s, sort=sort_b, limit=lim
                )
            )
            return
        if path == "/api/autonomy/status":
            mandate = dict(_read_json_file(ROOT_DIR / "config" / "autonomy_mandate_5d.json", {}) or {})
            pnl_live = _read_json_file(PNL_FILE, {}) or {}
            ads_dash = ((pnl_live.get("context") or {}).get("ads_dashboard") or {}) if isinstance(pnl_live, dict) else {}
            if ads_dash.get("balance") is not None:
                mandate["ad_balance_vnd"] = round(float(ads_dash["balance"]))
            gr = _read_json_file(GUARDRAILS_FILE, {}) or {}
            cl = _read_json_file(OPS_CHANGELOG_FILE, []) or []
            recent = cl[-8:][::-1] if isinstance(cl, list) else []
            brain = wf23_mod.load_brain()
            self._send_json({"ok": True, "mandate": mandate, "guardrails": gr, "recent_changes": recent, "evolution": brain})
            return
        if path == "/api/evolution/status":
            self._send_json(wf23_mod.get_evolution_status())
            return
        if path.startswith("/api/asset_pack/status/"):
            pid_s = path[len("/api/asset_pack/status/"):].strip("/")
            res = _get_asset_pack_status(pid_s)
            self._send_json(res, 200 if res.get("ok") else 400)
            return
        if path.startswith("/api/asset_pack/"):
            pid_s = path[len("/api/asset_pack/"):].strip("/")
            res = _get_asset_pack_data(pid_s)
            self._send_json(res, 200 if res.get("ok") else 400)
            return
        if path.startswith("/api/media/ai_hook/"):
            parts = path[len("/api/media/ai_hook/"):].split("/")
            if len(parts) == 2 and re.fullmatch(r"[A-Za-z0-9_-]+", parts[0]) and re.fullmatch(r"[A-Za-z0-9_.-]+\.(mp4|jpg|png)", parts[1]):
                fp = ROOT_DIR / "products" / parts[0] / "ai_hooks" / "samples" / parts[1]
                self._send_media_file(fp)
                return
            self.send_error(400, "Invalid media path")
            return
        if path == "/api/evolution/run":
            disp = (qs.get("dispatch_agents") or ["1"])[0] != "0"
            res = wf23_mod.run_evolution_cycle(dispatch_agents=disp)
            self._send_json(res)
            return

        self.send_error(404, "Not found")

    def do_POST(self):
        try:
            self._do_POST_impl()
        except Exception as exc:
            if _is_client_disconnect(exc):
                self.close_connection = True
                return
            print(f"[HUB POST ERR] {self.path}: {exc}", flush=True)
            self.close_connection = True
            try:
                self._send_json({"ok": False, "error": str(exc)}, 500)
            except Exception:
                pass

    def _do_POST_impl(self):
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

        if path == "/api/approvals/decide":
            self._send_json(_approvals_decide(body.get("id"), str(body.get("decision") or "")))
            return
        if path == "/api/faq/match":
            self._send_json(_faq_match(str(body.get("msg") or "")))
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
        if path == "/api/asset_pack/generate":
            pid_s = str(body.get("pid") or "").strip()
            char_id = str(body.get("char_id") or body.get("char") or "auto").strip()
            force = bool(body.get("force", False))
            res = _start_asset_pack_generate(pid_s, char_id=char_id, force=force)
            self._send_json(res, 200 if res.get("ok") else 400)
            return
        if path == "/api/scout/track_rising":
            res = _run_track_rising(force_snapshot=bool(body.get("force_snapshot", False)))
            self._send_json(res, 200 if res.get("ok") else 500)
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
        if path == "/api/auditor-lab/boss-feedback":
            res = _save_auditor_boss_feedback(body)
            self._send_json(res, 200 if res.get("ok") else 400)
            return
        if path == "/api/auditor-lab/calibrate":
            res = _trigger_auditor_calibration()
            self._send_json(res, 200 if res.get("ok") else 500)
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

        if path == "/api/daily-ops/generate":
            def _run_wf18():
                py_exe = sys.executable
                if py_exe.lower().endswith("pythonw.exe"):
                    cand = Path(py_exe).with_name("python.exe")
                    if cand.exists():
                        py_exe = str(cand)
                env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
                cmd = [py_exe, "-u", str(ROOT_DIR / "workflows" / "wf18_daily_ops_planner.py")]
                if body.get("queue_approvals"):
                    cmd.append("--queue-approvals")
                if body.get("offline"):
                    cmd.append("--offline")
                subprocess.run(cmd, cwd=str(ROOT_DIR), env=env, timeout=120, check=False)
            threading.Thread(target=_run_wf18, daemon=True).start()
            self._send_json({"ok": True, "started": True, "message": "WF18 正在后台抓取最新数据并重算今日运营计划（约 25 秒后自动刷新）"})
            return

        if path == "/api/cockpit/refresh-live":
            started = _trigger_cockpit_live_sync(reason="manual")
            self._send_json({"ok": True, "started": started, "state": _get_cockpit_sync_state()})
            return

        if path == "/api/bshop_official_api/sync_wf27":
            def _run_wf27_api():
                py_exe = Path(sys.executable or "python")
                py = str(py_exe.with_name("python.exe")) if (py_exe.name.lower() == "pythonw.exe" and py_exe.with_name("python.exe").exists()) else str(py_exe)
                sub_env = dict(os.environ)
                sub_env["PYTHONUTF8"] = "1"
                subprocess.run([py, "-u", str(WF_DIR / "wf27_video_asset_iteration_engine.py"), "--pull-live"], cwd=str(ROOT_DIR), env=sub_env, timeout=240, check=False, creationflags=_NOWIN)
                _bshop_official_api_snapshot(force_refresh=True)
            threading.Thread(target=_run_wf27_api, daemon=True).start()
            self._send_json({"ok": True, "started": True, "message": "已启动官方 Marketing API v1.3 同步 B 店 5 主品单视频漏斗 (WF27)，约 30–60 秒完成后自动刷新"})
            return

        if path == "/api/cockpit/sync-interval":
            try:
                iv = max(5, min(180, int(body.get("interval_min") or 30)))
            except Exception:
                iv = 30
            with COCKPIT_SYNC_LOCK:
                COCKPIT_SYNC_STATE["interval_min"] = iv
                base_ts = float(COCKPIT_SYNC_STATE.get("last_sync_ts") or time.time())
                COCKPIT_SYNC_STATE["next_sync_ts"] = max(time.time() + 10.0, base_ts + iv * 60.0)
            _save_cockpit_sync_state()
            self._send_json({"ok": True, "state": _get_cockpit_sync_state()})
            return

        if path == "/api/browsers/open":
            port = int(body.get("port") or 9224)
            if port not in (9222, 9223, 9224):
                self._send_json({"ok": False, "error": f"不支持的 CDP 端口: {port}"}, 400)
                return
            ok = cdp_lock.ensure_cdp_browser(port=port, sync_from_port=(9223 if port == 9222 else (9222 if port == 9223 else None)))
            self._send_json({"ok": ok, "port": port, "message": f"Chrome 专窗 CDP {port} 已拉起" if ok else f"拉起 CDP {port} 失败"})
            return

        if path == "/api/voc/keyword/add":
            res = wf21_mod.add_keyword(
                keyword=str(body.get("keyword") or ""),
                keyword_zh=str(body.get("keyword_zh") or ""),
                group_name=str(body.get("group_name") or "产品核心痛点"),
                category=str(body.get("category") or "综合家居"),
            )
            self._send_json(res, 200 if res.get("ok") else 400)
            return

        if path == "/api/voc/keyword/delete":
            try:
                kid = int(body.get("id") or 0)
            except Exception:
                kid = 0
            if kid <= 0:
                self._send_json({"ok": False, "error": "Invalid keyword id"}, 400)
                return
            self._send_json(wf21_mod.delete_keyword(kid))
            return

        if path == "/api/voc/scan":
            with wf21_mod.SCAN_LOCK:
                if wf21_mod.SCAN_STATE.get("running"):
                    self._send_json({"ok": False, "error": "雷达正在扫描中，请稍候片刻"}, 200)
                    return
            kw_id = int(body["keyword_id"]) if body.get("keyword_id") else None
            limit_kw = max(1, min(20, int(body.get("limit_keywords") or (1 if kw_id else 6))))
            plats = body.get("platforms") if isinstance(body.get("platforms"), list) else ["meta", "shorts"]
            threading.Thread(
                target=wf21_mod.run_scan,
                kwargs={"keyword_id": kw_id, "limit_keywords": limit_kw, "platforms": plats},
                daemon=True,
            ).start()
            self._send_json({"ok": True, "started": True, "message": "跨平台蓝海雷达已启动后台扫描"})
            return

        if path == "/api/voc/ingest-url":
            res = wf21_mod.ingest_manual_url(
                url=str(body.get("url") or ""),
                keyword_id=int(body.get("keyword_id") or 0),
            )
            self._send_json(res, 200 if res.get("ok") else 400)
            return

        if path == "/api/voc/item/action":
            try:
                iid = int(body.get("id") or 0)
            except Exception:
                iid = 0
            if iid <= 0:
                self._send_json({"ok": False, "error": "Invalid item id"}, 400)
                return
            try:
                res = wf21_mod.item_action(
                    item_id=iid,
                    action=str(body.get("action") or ""),
                    value=str(body.get("value") or ""),
                )
                self._send_json(res, 200 if res.get("ok") else 400)
            except Exception as exc:
                self._send_json({"ok": False, "error": f"操作异常: {exc}"}, 500)
            return

        if path == "/api/standalone/scan":
            with wf22_mod.SCAN_LOCK:
                if wf22_mod.SCAN_STATE.get("running"):
                    self._send_json({"ok": False, "error": "独立站选品官正在扫描中，请稍候"}, 200)
                    return
            wave = str(body.get("wave") or "auto").strip()
            threading.Thread(
                target=wf22_mod.run_wave_scan,
                kwargs={"wave": wave, "max_ads_per_target": 20},
                daemon=True,
            ).start()
            self._send_json({"ok": True, "started": True, "wave": wave, "message": "WF22 独立站深挖波次已启动"})
            return

        if path == "/api/standalone/item/action":
            try:
                iid = int(body.get("id") or 0)
            except Exception:
                iid = 0
            if iid <= 0:
                self._send_json({"ok": False, "error": "Invalid standalone item id"}, 400)
                return
            try:
                res = wf22_mod.pool_item_action(
                    item_id=iid,
                    action=str(body.get("action") or ""),
                    value=str(body.get("value") or ""),
                )
                self._send_json(res, 200 if res.get("ok") else 400)
            except Exception as exc:
                self._send_json({"ok": False, "error": f"操作异常: {exc}"}, 500)
            return

        if path == "/api/evolution/run":
            res = wf23_mod.run_evolution_cycle(dispatch_agents=bool(body.get("dispatch_agents", True)))
            self._send_json(res)
            return

        self.send_error(404, "Not found")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8799)
    args = ap.parse_args()
    core.get_conn().close()
    try:
        srv = HardenedThreadingHTTPServer((args.host, args.port), HubHandler)
    except OSError as exc:
        print(f"Tri-Bot Hub port {args.host}:{args.port} already in use ({exc}); exiting duplicate cleanly.", flush=True)
        return
    threading.Thread(target=_cockpit_auto_sync_daemon, daemon=True).start()
    print(f"Tri-Bot Group Chat Hub listening on http://{args.host}:{args.port} (MCP HTTP: http://{args.host}:{args.port}/mcp) [PID={os.getpid()}]", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
