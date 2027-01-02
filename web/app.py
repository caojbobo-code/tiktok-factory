#!/usr/bin/env python3
"""TikTok Factory — AI Command Center Web UI Server (Zero-Token Local + Dual-Mode Pre-Index Engine).

Features:
- 1:1 Obsidian AI Command Center telemetry (6 AI Employees, Live Flow, Ops Terminal, Structured Event Log with Reasons)
- Decoupled Material Pre-Indexing Engine (0-GPU Fast Rule Mode vs Local Ollama Qwen-VL / Cloud VLM Mode + Concurrency)
- Multi-SKU switcher & creator, FastMoss importer, 6D Anti-Dup Batch Render, QC Viewer, ComfyUI 4080 Studio status & launcher
"""
from __future__ import annotations

import argparse
import base64
import ctypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import io
import json
import mimetypes
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
from urllib.parse import parse_qs, unquote, urlparse
import zipfile

_SERVER_STARTED_AT = time.time()
_CLIENT_DISCONNECT_WINERRORS = {10053, 10054, 10038, 10058, 10057}


def _is_client_disconnect(exc: BaseException) -> bool:
    if isinstance(exc, (ConnectionAbortedError, ConnectionResetError, BrokenPipeError, TimeoutError, socket.timeout)):
        return True
    if isinstance(exc, OSError) and getattr(exc, "winerror", None) in _CLIENT_DISCONNECT_WINERRORS:
        return True
    return False


class HardenedThreadingHTTPServer(ThreadingHTTPServer):
    """Windows-hardened HTTP/1.1 ThreadingHTTPServer with exclusive port binding."""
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

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "workflows") not in sys.path:
    sys.path.insert(0, str(ROOT / "workflows"))
try:
    import silent_win  # noqa: F401
except Exception:
    pass
PRODUCTS_DIR = ROOT / "products"
ENGINE_DIR = ROOT / "engine"
WEB_DIR = ROOT / "web"
CONFIG_DIR = ROOT / "config"
TASKS_DIR = CONFIG_DIR / "tasks"
EVENTS_PATH = CONFIG_DIR / "ops_events.json"
COMFYUI_DIR = Path(r"D:\ComfyUI_4080")


def _new_channel_state() -> dict:
    return {
        "run_id": 0,
        "pid": None,
        "running": False,
        "label": "",
        "agent": "",
        "logs": [],
        "log_total": 0,
        "exit_code": None,
        "started_at": None,
        "progress": {"current": 0, "total": 0, "pct": 0, "detail": ""},
        "lanes": {},
    }


TASK_LOCK = threading.Lock()
TASK_RUN_SEQ = 0
CHANNELS: dict[str, dict] = {
    "ingest": _new_channel_state(),
    "render": _new_channel_state(),
}
LANE_NAMES = {"fetcher": "采集", "slicer": "拆镜", "qa": "质检", "studio": "换装", "editor": "混剪"}
LANE_RE = re.compile(r"^\[LANE:(\w+)\]\s?(.*)$")
EVENTS_LOCK = threading.Lock()
_EVENTS_MEM: list[dict] | None = None
_EVENTS_DIRTY = False
_EVENTS_LAST_FLUSH = 0.0
_MOD_CACHE: dict[str, tuple[float, object]] = {}
_DIAG_CACHE: dict[str, tuple[float, tuple, dict, dict]] = {}
_FFMPEG_EXE: str | None = None


def _get_ffmpeg() -> str:
    global _FFMPEG_EXE
    if _FFMPEG_EXE:
        return _FFMPEG_EXE
    found = shutil.which("ffmpeg")
    if found:
        _FFMPEG_EXE = found
    else:
        import imageio_ffmpeg
        _FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()
    return _FFMPEG_EXE


def _load_cached_mod(name: str, path: Path):
    mtime = path.stat().st_mtime
    hit = _MOD_CACHE.get(name)
    if hit and hit[0] == mtime:
        return hit[1]
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    _MOD_CACHE[name] = (mtime, mod)
    return mod


def _pid_alive(pid: int | None) -> bool:
    if not pid or pid <= 0:
        return False
    if sys.platform == "win32":
        try:
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            STILL_ACTIVE = 259
            k32 = ctypes.windll.kernel32
            h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
            if not h:
                return False
            try:
                code = ctypes.c_ulong(0)
                if k32.GetExitCodeProcess(h, ctypes.byref(code)):
                    return code.value == STILL_ACTIVE
                return False
            finally:
                k32.CloseHandle(h)
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _check_port(host: str, port: int, timeout: float = 0.12) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False


def _flush_events_locked(force: bool = False):
    global _EVENTS_DIRTY, _EVENTS_LAST_FLUSH
    if _EVENTS_MEM is None or (not _EVENTS_DIRTY and not force):
        return
    now = time.time()
    if not force and (now - _EVENTS_LAST_FLUSH) < 2.0:
        return
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    EVENTS_PATH.write_text(json.dumps(_EVENTS_MEM[-100:], ensure_ascii=False, indent=2), encoding="utf-8")
    _EVENTS_DIRTY = False
    _EVENTS_LAST_FLUSH = now


def load_events() -> list[dict]:
    global _EVENTS_MEM, _EVENTS_LAST_FLUSH
    with EVENTS_LOCK:
        if _EVENTS_MEM is not None:
            _flush_events_locked(force=False)
            return list(_EVENTS_MEM[-100:])
        if EVENTS_PATH.exists():
            try:
                data = json.loads(EVENTS_PATH.read_text(encoding="utf-8"))
                if isinstance(data, list) and data:
                    _EVENTS_MEM = data[-100:]
                    _EVENTS_LAST_FLUSH = time.time()
                    return list(_EVENTS_MEM)
            except Exception:
                pass
    seeded = _seed_initial_events()
    save_events(seeded)
    return seeded


def save_events(events: list[dict]):
    global _EVENTS_MEM, _EVENTS_DIRTY
    with EVENTS_LOCK:
        _EVENTS_MEM = list(events[-100:])
        _EVENTS_DIRTY = True
        _flush_events_locked(force=True)


def append_event(tag: str, color: str, title: str, reason: str, delta: str = "", agent: str = "system"):
    global _EVENTS_MEM, _EVENTS_DIRTY
    ev = {
        "time": time.strftime("%H:%M:%S"),
        "tag": tag,
        "color": color,
        "title": title,
        "reason": reason,
        "delta": delta,
        "agent": agent,
    }
    if _EVENTS_MEM is None:
        load_events()
    with EVENTS_LOCK:
        assert _EVENTS_MEM is not None
        _EVENTS_MEM.append(ev)
        if len(_EVENTS_MEM) > 120:
            _EVENTS_MEM = _EVENTS_MEM[-100:]
        _EVENTS_DIRTY = True
        _flush_events_locked(force=False)


def _seed_initial_events() -> list[dict]:
    """Seed authentic audit records from existing local SKU artifacts if ops_events.json does not exist yet."""
    seeded = []
    if not PRODUCTS_DIR.exists():
        return seeded
    for sku_dir in sorted(PRODUCTS_DIR.iterdir()):
        if not sku_dir.is_dir() or not (sku_dir / "product_profile.json").exists():
            continue
        prof = json.loads((sku_dir / "product_profile.json").read_text(encoding="utf-8"))
        name_zh = prof.get("product_name_zh", sku_dir.name)
        raw_mp4s = sorted((sku_dir / "raw_videos").glob("*.mp4")) if (sku_dir / "raw_videos").exists() else []
        if raw_mp4s:
            seeded.append({
                "time": time.strftime("%H:%M:%S", time.localtime(raw_mp4s[-1].stat().st_mtime)),
                "tag": "采集",
                "color": "amber",
                "title": f"{name_zh} · 拉取无水印原片",
                "reason": f"达人排重入库 · 已缓存 {len(raw_mp4s)} 条高清母片",
                "delta": f"{len(raw_mp4s)} 条原片",
                "agent": "fetcher",
            })
        sb = sku_dir / "shot_bank"
        rej = len(list((sb / "_rejected").glob("*.mp4"))) if (sb / "_rejected").exists() else 0
        if rej > 0:
            seeded.append({
                "time": time.strftime("%H:%M:%S"),
                "tag": "淘汰",
                "color": "red",
                "title": f"{name_zh} · 质检门禁拦截",
                "reason": "检测到上下黑边 / 剪映花边底框 / 时长不足 1.2s",
                "delta": f"拦截 {rej} 镜",
                "agent": "qa",
            })
        valid_clips = sum(
            len(list((sb / s).glob("*.mp4")))
            for s in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup")
            if (sb / s).exists()
        )
        if valid_clips > 0:
            seeded.append({
                "time": time.strftime("%H:%M:%S"),
                "tag": "索引",
                "color": "purple",
                "title": f"{name_zh} · 原子镜头预索引建库",
                "reason": "按痛点/实操/实证/特写四槽归档 · 后续混剪 0 Token 直接复用",
                "delta": f"+{valid_clips} 镜",
                "agent": "slicer",
            })
        out_dir = sku_dir / "output"
        if out_dir.exists():
            for mp4 in sorted(out_dir.glob("*.mp4"), key=lambda x: x.stat().st_mtime):
                mb = round(mp4.stat().st_size / (1024 * 1024), 2)
                seeded.append({
                    "time": time.strftime("%H:%M:%S", time.localtime(mp4.stat().st_mtime)),
                    "tag": "出片",
                    "color": "pink",
                    "title": mp4.name,
                    "reason": "6维防重混剪 · 前6秒首双镜硬锁 + 越南语配音字幕高光",
                    "delta": f"{mb} MB",
                    "agent": "editor",
                })
    return seeded[-60:]


def _parse_line_into_event(line: str, sku_label: str, agent: str):
    s = line.strip()
    if not s:
        return
    if "[Downloaded" in s or "[TikWM OK]" in s or "[URL OK]" in s:
        fn = s.split("]", 1)[-1].strip()
        append_event("采集", "amber", f"无水印原片入库 · {fn}", "TikTok 高清直链拉取 · 跳过图文帖与重复达人", "+1 原片", "fetcher")
    elif "Auto-sliced" in s:
        m = re.search(r"Auto-sliced\s+(\d+)\s+atomic clips from\s+(\S+)", s)
        if m:
            append_event("拆镜", "purple", f"转场自动切镜 · {m.group(2)}", "画面转场阈值 0.22 切分原子片段，送入像素质检", f"+{m.group(1)} 切片", "slicer")
    elif "[AI入库+自动改淡紫" in s:
        detail = s.split("]", 1)[-1].strip()
        append_event("换装", "cyan", f"AI 识款 + HSV 改紫入库", detail[:90], "改紫入库", "studio")
    elif "[AI入库" in s:
        detail = s.split("]", 1)[-1].strip()
        append_event("索引", "purple", f"AI 语义拆镜归槽", detail[:90], "+1 精审镜", "slicer")
    elif "[拦截]" in s:
        detail = s.split("]", 1)[-1].strip()
        append_event("淘汰", "red", "质检门禁拦截废片", detail[:90], "不入库", "qa")
    elif "[+新增爆款框架]" in s:
        detail = s.split("]", 1)[-1].strip()
        append_event("扒款", "pink", "克隆爆款叙事结构", detail[:90], "+1 框架", "slicer")
    elif "Built Vietnamese ending packshot" in s:
        append_event("尾帧", "purple", f"更新越南语官方定价尾帧 ({sku_label})", "融合官方白底图 + 最新 VND 单支/双支组合价", "尾帧就绪", "slicer")
    elif "[Rendered" in s:
        detail = s.split("]", 1)[-1].strip()
        append_event("出片", "pink", f"成片渲染完成 · {detail}", "6维防重参数微扰 + 账本锁定首双镜组合", "+1 成片", "editor")


def _set_progress(st: dict, lane: str | None, cur: int, tot: int, detail: str):
    pct = min(100, int(round(cur * 100 / max(1, tot))))
    with TASK_LOCK:
        prog = {"current": cur, "total": tot, "pct": pct, "detail": detail}
        if lane:
            ln = st["lanes"].setdefault(lane, {})
            ln.update(prog)
            ln["ts"] = time.time()
            parts = [f"{LANE_NAMES.get(k, k)} {v.get('current', 0)}/{v.get('total', 0)}" for k, v in st["lanes"].items() if v.get("total")]
            main_lane = st["lanes"].get("fetcher") if st["lanes"].get("fetcher", {}).get("total") else ln
            st["progress"] = {"current": main_lane.get("current", cur), "total": main_lane.get("total", tot), "pct": main_lane.get("pct", pct), "detail": " ｜ ".join(parts) or detail}
        else:
            st["progress"] = prog


def _touch_lane(st: dict, lane: str):
    with TASK_LOCK:
        st["lanes"].setdefault(lane, {})["ts"] = time.time()


def _update_progress_from_line(st: dict, line: str, lane: str | None = None):
    """Extract live progress bar percentage and details from engine stdout lines."""
    m = re.search(r"\[PROGRESS\s+(\d+)/(\d+)\s*\|\s*([^\]]+)\]\s*(.*)", line)
    if m:
        cur, tot = int(m.group(1)), max(1, int(m.group(2)))
        pct = min(100, int(round(cur * 100 / tot)))
        _set_progress(st, lane, cur, tot, f"{cur}/{tot} ({pct}%) · {m.group(3).strip()}")
        return
    m2 = re.search(r"\[(?:Rendered|Downloaded|AI验货入库|Shorts验货入库)?\s*(\d+)/(\d+)\]\s*(.*)", line)
    if m2:
        cur, tot = int(m2.group(1)), max(1, int(m2.group(2)))
        pct = min(100, int(round(cur * 100 / tot)))
        _set_progress(st, lane, cur, tot, f"{cur}/{tot} ({pct}%) · {m2.group(3).strip()[:50]}")
    elif lane:
        _touch_lane(st, lane)


def _kill_pid_tree(pid: int | None):
    if not pid:
        return
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                check=False,
            )
        else:
            os.kill(pid, 15)
    except Exception:
        pass


def _save_task_meta(channel: str, meta: dict):
    TASKS_DIR.mkdir(parents=True, exist_ok=True)
    (TASKS_DIR / f"{channel}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


def _clear_task_meta(channel: str):
    try:
        (TASKS_DIR / f"{channel}.json").unlink(missing_ok=True)
    except OSError:
        pass


def _start_log_tailer(channel: str, my_run_id: int, pid: int, log_path: Path, label: str, agent: str, sku_label: str, proc: subprocess.Popen | None = None, replay_events: bool = True):
    st = CHANNELS[channel]

    def worker():
        t0 = st.get("started_at") or time.time()
        pos = 0
        try:
            while True:
                if log_path.exists():
                    with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                        f.seek(pos)
                        chunk = f.read()
                        pos = f.tell()
                    if chunk:
                        for raw_ln in chunk.splitlines():
                            clean = raw_ln.rstrip("\r\n")
                            with TASK_LOCK:
                                if st["run_id"] != my_run_id:
                                    return
                                st["logs"].append(clean)
                                st["log_total"] += 1
                                if len(st["logs"]) > 500:
                                    st["logs"] = st["logs"][-500:]
                            try:
                                lm = LANE_RE.match(clean)
                                lane = lm.group(1) if lm else ("editor" if channel == "render" else None)
                                body = lm.group(2) if lm else clean
                                _update_progress_from_line(st, body, lane)
                                if replay_events:
                                    _parse_line_into_event(body, sku_label or label, agent)
                            except Exception:
                                pass
                with TASK_LOCK:
                    if st["run_id"] != my_run_id:
                        return
                alive = (proc.poll() is None) if proc is not None else _pid_alive(pid)
                if not alive:
                    # Drain any final flushed bytes
                    time.sleep(0.15)
                    if log_path.exists():
                        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                            f.seek(pos)
                            tail = f.read()
                        for raw_ln in tail.splitlines():
                            clean = raw_ln.rstrip("\r\n")
                            with TASK_LOCK:
                                if st["run_id"] != my_run_id:
                                    return
                                st["logs"].append(clean)
                                st["log_total"] += 1
                                if len(st["logs"]) > 500:
                                    st["logs"] = st["logs"][-500:]
                            try:
                                lm = LANE_RE.match(clean)
                                lane = lm.group(1) if lm else ("editor" if channel == "render" else None)
                                body = lm.group(2) if lm else clean
                                _update_progress_from_line(st, body, lane)
                                if replay_events:
                                    _parse_line_into_event(body, sku_label or label, agent)
                            except Exception:
                                pass
                    break
                time.sleep(0.35)

            rc = proc.poll() if proc is not None else 0
            elapsed = round(time.time() - t0, 1)
            with TASK_LOCK:
                if st["run_id"] != my_run_id:
                    return
                st["pid"] = None
                st["exit_code"] = rc
                st["logs"].append(f"[{time.strftime('%H:%M:%S')}] 任务结束 (exit={rc}, 耗时 {elapsed}s)")
                st["log_total"] += 1
                st["running"] = False
                if rc == 0:
                    st["progress"]["pct"] = 100
                    st["progress"]["detail"] = f"全部完成 · 耗时 {elapsed}s"
                else:
                    st["progress"]["detail"] = f"任务异常终止 (exit={rc}) · 耗时 {elapsed}s，请查看下方日志"
            _clear_task_meta(channel)
            if rc == 0:
                append_event("完成", "emerald", f"{label}", f"任务顺利收工 · 耗时 {elapsed}s", "成功", agent)
            else:
                append_event("异常", "red", f"{label}", f"进程终止或返回码 exit={rc}", f"exit {rc}", agent)
        except Exception as exc:
            with TASK_LOCK:
                if st["run_id"] != my_run_id:
                    return
                st["pid"] = None
                st["exit_code"] = -1
                st["logs"].append(f"[ERROR] {exc}")
                st["log_total"] += 1
                st["running"] = False
            _clear_task_meta(channel)
            append_event("异常", "red", f"{label}", str(exc)[:90], "失败", agent)

    threading.Thread(target=worker, daemon=True).start()


def _reattach_existing_tasks():
    """On server startup, reattach to any detached background task still alive so restarts never kill jobs!"""
    global TASK_RUN_SEQ
    if not TASKS_DIR.exists():
        return
    for ch in ("ingest", "render"):
        mp = TASKS_DIR / f"{ch}.json"
        if not mp.exists():
            continue
        try:
            meta = json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            continue
        pid = meta.get("pid")
        log_path = Path(meta.get("log_path", ""))
        if not _pid_alive(pid) or not log_path.exists():
            _clear_task_meta(ch)
            continue
        st = CHANNELS[ch]
        with TASK_LOCK:
            TASK_RUN_SEQ += 1
            my_run_id = TASK_RUN_SEQ
            st["run_id"] = my_run_id
            st["pid"] = pid
            st["running"] = True
            st["label"] = meta.get("label", f"已重连后台任务 ({ch})")
            st["agent"] = meta.get("agent", "autopilot")
            st["started_at"] = meta.get("started_at", time.time())
            st["exit_code"] = None
            st["logs"] = [f"[{time.strftime('%H:%M:%S')}] 已自动接回重启前正在运行的任务 (PID={pid}): {st['label']}"]
            st["log_total"] = 1
            st["progress"] = {"current": 0, "total": 0, "pct": 0, "detail": "已重连后台任务，正在同步进度..."}
            st["lanes"] = {}
        print(f"[Reattach] Reattached running {ch} task PID={pid}: {st['label']}", flush=True)
        _start_log_tailer(ch, my_run_id, int(pid), log_path, st["label"], st["agent"], meta.get("sku_label", ""), proc=None, replay_events=False)


def run_background_cmd(label: str, cmd: list[str], agent: str = "autopilot", sku_label: str = "", channel: str = "ingest"):
    global TASK_RUN_SEQ
    st = CHANNELS[channel]
    with TASK_LOCK:
        if st["running"]:
            ch_name = "混剪出片通道" if channel == "render" else "采集/审片通道"
            return False, f"{ch_name}已有任务正在运行，请先点【⏹ 停止任务】或等待完成。"
        TASK_RUN_SEQ += 1
        my_run_id = TASK_RUN_SEQ
        st["run_id"] = my_run_id
        st["running"] = True
        st["label"] = label
        st["agent"] = agent
        st["logs"] = [f"[{time.strftime('%H:%M:%S')}] 启动任务 [{agent.upper()}]: {label}", f"$ {' '.join(cmd)}"]
        st["log_total"] += 2
        st["exit_code"] = None
        st["started_at"] = time.time()
        st["progress"] = {"current": 0, "total": 0, "pct": 0, "detail": "正在初始化任务..."}
        st["lanes"] = {}

    TASKS_DIR.mkdir(parents=True, exist_ok=True)
    log_path = TASKS_DIR / f"{channel}.log"
    log_f = open(log_path, "w", encoding="utf-8", errors="replace")
    env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
    cflags = 0
    if sys.platform == "win32":
        cflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=log_f,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            env=env,
            creationflags=cflags,
            start_new_session=(sys.platform != "win32"),
        )
    except Exception as exc:
        log_f.close()
        with TASK_LOCK:
            st["running"] = False
            st["exit_code"] = -1
            st["logs"].append(f"[ERROR] 启动失败: {exc}")
        return False, str(exc)
    finally:
        log_f.close()

    with TASK_LOCK:
        st["pid"] = proc.pid
    _save_task_meta(channel, {
        "pid": proc.pid,
        "channel": channel,
        "label": label,
        "agent": agent,
        "sku_label": sku_label,
        "started_at": st["started_at"],
        "log_path": str(log_path),
    })
    append_event("启动", "blue", label, f"调度 AI 员工 [{agent.upper()}] 执行本地独立管线 ({channel})", "运行中", agent)
    _start_log_tailer(channel, my_run_id, proc.pid, log_path, label, agent, sku_label, proc=proc, replay_events=True)
    return True, "started"


def _compute_preindex_info(sku_dir: Path, vcfg: dict | None = None) -> dict:
    raw_dir = sku_dir / "raw_videos"
    raw_files = {p.name for p in raw_dir.glob("*.mp4")} if raw_dir.exists() else set()
    rule_set: set[str] = set()
    ai_set: set[str] = set()
    r_path = raw_dir / "_sliced_manifest.json"
    a_path = raw_dir / "_ai_sliced_manifest.json"
    if r_path.exists():
        try:
            rule_set = set(json.loads(r_path.read_text(encoding="utf-8"))) & raw_files
        except Exception:
            pass
    if a_path.exists():
        try:
            ai_set = set(json.loads(a_path.read_text(encoding="utf-8"))) & raw_files
        except Exception:
            pass
    indexed_union = rule_set | ai_set
    raw_total = len(raw_files)
    cfg = vcfg or {}
    mode = cfg.get("mode", "rule")
    active_indexed = len(ai_set) if mode == "vlm" else len(indexed_union)
    pct = 100 if (raw_total > 0 and active_indexed >= raw_total) else (round(active_indexed * 100 / raw_total) if raw_total > 0 else 0)
    return {
        "raw_total": raw_total,
        "indexed_rule": len(rule_set),
        "indexed_ai": len(ai_set),
        "indexed_total": active_indexed,
        "unindexed": max(0, raw_total - active_indexed),
        "unindexed_ai": max(0, raw_total - len(ai_set)),
        "index_pct": pct,
        "mode": mode,
        "concurrency": cfg.get("concurrency", 2),
    }


def list_skus() -> list[dict]:
    out = []
    if not PRODUCTS_DIR.exists():
        return out
    try:
        vcfg = _load_ai_slicer_mod().load_vision_config()
    except Exception:
        vcfg = {}
    for p in sorted(PRODUCTS_DIR.iterdir()):
        prof_path = p / "product_profile.json"
        if p.is_dir() and prof_path.exists():
            try:
                prof = json.loads(prof_path.read_text(encoding="utf-8"))
            except Exception:
                prof = {"sku_id": p.name}
            sb = p / "shot_bank"
            clip_cnt = sum(
                len(list((sb / s).glob("*.mp4")))
                for s in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup")
                if (sb / s).exists()
            )
            rej_cnt = len(list((sb / "_rejected").glob("*.mp4"))) if (sb / "_rejected").exists() else 0
            out_cnt = len(list((p / "output").glob("*.mp4"))) if (p / "output").exists() else 0
            pidx = _compute_preindex_info(p, vcfg)
            out.append({
                "sku_id": p.name,
                "name_zh": prof.get("product_name_zh", p.name),
                "name_vi": prof.get("product_name_vi", ""),
                "market": prof.get("market", "VN"),
                "prices_vnd": prof.get("prices_vnd", {}),
                "target_color_hex": prof.get("target_color_hex", "#A993E6"),
                "raw_count": pidx["raw_total"],
                "clip_count": clip_cnt,
                "rejected_count": rej_cnt,
                "output_count": out_cnt,
                "index_pct": pidx["index_pct"],
            })
    return out


def _load_ai_slicer_mod():
    return _load_cached_mod("ai_s", ENGINE_DIR / "01d_ai_smart_slicer.py")


def _load_output_meta(out_dir: Path) -> dict:
    mp = out_dir / "_output_meta.json"
    if mp.exists():
        try:
            return json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _save_output_meta(out_dir: Path, meta: dict):
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "_output_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


def _ensure_clip_thumb(sku_dir: Path, slot: str, name: str) -> Path | None:
    clip_path = sku_dir / "shot_bank" / slot / Path(name).name
    if not clip_path.exists():
        return None
    thumbs_dir = sku_dir / "shot_bank" / "_thumbs"
    thumbs_dir.mkdir(parents=True, exist_ok=True)
    thumb_path = thumbs_dir / f"{slot}__{clip_path.stem}.jpg"
    if thumb_path.exists() and thumb_path.stat().st_size > 500:
        return thumb_path
    try:
        ff = _get_ffmpeg()
        subprocess.run(
            [ff, "-y", "-hide_banner", "-loglevel", "error", "-ss", "0.4", "-i", str(clip_path), "-frames:v", "1", "-vf", "scale=240:-1", "-q:v", "6", str(thumb_path)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0,
            timeout=10,
            check=False,
        )
        if not thumb_path.exists():
            subprocess.run(
                [ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(clip_path), "-frames:v", "1", "-vf", "scale=240:-1", "-q:v", "6", str(thumb_path)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0,
                timeout=10,
                check=False,
            )
    except Exception:
        return None
    return thumb_path if thumb_path.exists() else None


def list_sku_clips(sku_id: str, slot_filter: str = "all") -> dict:
    sku_dir = PRODUCTS_DIR / sku_id
    sb = sku_dir / "shot_bank"
    valid_slots = ["01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "_rejected"]
    slots_to_scan = valid_slots if slot_filter in ("", "all") else [s for s in valid_slots if s == slot_filter]
    items = []
    for sl in slots_to_scan:
        sd = sb / sl
        if not sd.exists():
            continue
        for mp4 in sorted(sd.glob("*.mp4"), key=lambda x: x.stat().st_mtime, reverse=True):
            stem = mp4.stem
            subtag = ""
            if "_ai_" in stem:
                parts = stem.split("_ai_", 1)[1].split("_")
                if len(parts) >= 2:
                    subtag = parts[-1]
            items.append({
                "slot": sl,
                "name": mp4.name,
                "subtag": subtag,
                "size_kb": round(mp4.stat().st_size / 1024.0, 1),
                "mtime": time.strftime("%m-%d %H:%M", time.localtime(mp4.stat().st_mtime)),
            })
    return {"sku_id": sku_id, "slot": slot_filter, "total": len(items), "clips": items[:240]}


def get_sku_status(sku_id: str) -> dict:
    sku_dir = PRODUCTS_DIR / sku_id
    if not sku_dir.exists():
        raise FileNotFoundError(sku_id)
    prof = json.loads((sku_dir / "product_profile.json").read_text(encoding="utf-8"))
    sb = sku_dir / "shot_bank"
    slots = {}
    for s in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "05_ending_packshot", "untagged", "_rejected"):
        sd = sb / s
        slots[s] = len(list(sd.glob("*.mp4"))) if sd.exists() else 0

    out_dir = sku_dir / "output"
    ometa = _load_output_meta(out_dir) if out_dir.exists() else {}
    outputs = []
    trend_points = []
    if out_dir.exists():
        chron = sorted(out_dir.glob("*.mp4"), key=lambda x: x.stat().st_mtime)
        for idx, mp4 in enumerate(chron, 1):
            trend_points.append({
                "idx": idx,
                "time": time.strftime("%H:%M", time.localtime(mp4.stat().st_mtime)),
                "count": idx,
            })
        qc_list = list(out_dir.glob("qc_*.jpg"))
        for mp4 in reversed(chron):
            qc_name = None
            for cand in qc_list:
                if mp4.stem.startswith(cand.stem.replace("qc_", "")):
                    qc_name = cand.name
                    break
            m_rec = ometa.get(mp4.name) or {}
            outputs.append({
                "name": mp4.name,
                "size_mb": round(mp4.stat().st_size / (1024 * 1024), 2),
                "mtime": time.strftime("%m-%d %H:%M", time.localtime(mp4.stat().st_mtime)),
                "qc": qc_name,
                "status": m_rec.get("status", "pending"),
                "framework_id": m_rec.get("framework_id", ""),
                "archetype": m_rec.get("archetype", ""),
                "voice_persona": m_rec.get("voice_persona", ""),
                "duration": m_rec.get("duration"),
                "clips_count": len(m_rec.get("clips") or []),
                "audit_verdict": m_rec.get("audit_verdict", ""),
                "audit_score": m_rec.get("audit_score"),
                "audit_reason": m_rec.get("audit_reason", ""),
                "audit_quarantined": m_rec.get("audit_quarantined") or [],
            })

    urls_file = sku_dir / "raw_videos/urls.txt"
    urls_text = urls_file.read_text(encoding="utf-8") if urls_file.exists() else ""
    url_lines = [ln.strip() for ln in urls_text.splitlines() if ln.strip().startswith("http")]
    failed_file = sku_dir / "raw_videos/_failed_urls.txt"
    failed_urls_count = sum(1 for ln in failed_file.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip().startswith("http")) if failed_file.exists() else 0

    ai_s = _load_ai_slicer_mod()
    vcfg = ai_s.load_vision_config()
    preindex = _compute_preindex_info(sku_dir, vcfg)

    anti_dup = {}
    fw_info = {"total": 0, "cloned": 0, "names": []}
    diag_sig = (slots.get("01_hook_pain", 0), slots.get("02_action_demo", 0), slots.get("03_proof_result", 0), slots.get("04_product_closeup", 0), len(outputs))
    cached_d = _DIAG_CACHE.get(sku_id)
    now_ts = time.time()
    if cached_d and (now_ts - cached_d[0]) < 4.0 and cached_d[1] == diag_sig:
        anti_dup, fw_info = cached_d[2], cached_d[3]
    else:
        try:
            mix_mod = _load_cached_mod("mix_diag", ENGINE_DIR / "02_mix_and_render.py")
            ledger = mix_mod.load_ledger(sb)
            anti_dup = mix_mod.compute_capacity_diagnostic(sb, ledger)

            fw_l = _load_cached_mod("fw_l", ENGINE_DIR / "frameworks_library.py")
            catalog = fw_l.load_framework_catalog(sku_dir, prof, shot_bank=sb)
            all_fws = [x for x in catalog if x.get("eligible")]
            cloned_cnt = sum(1 for x in all_fws if x.get("category_group") == "cloned" or str(x.get("id", "")).startswith(("ai_cloned_", "cloned_")))
            cross_cnt = sum(1 for x in all_fws if x.get("category_group") == "cross")
            native_cnt = sum(1 for x in all_fws if x.get("category_group") == "native")
            fw_info = {
                "total": len(all_fws),
                "catalog_total": len(catalog),
                "native": native_cnt,
                "native_total": sum(1 for x in catalog if x.get("category_group") == "native"),
                "cross": cross_cnt,
                "cross_total": sum(1 for x in catalog if x.get("category_group") == "cross"),
                "cloned": cloned_cnt,
                "cloned_total": sum(1 for x in catalog if x.get("category_group") == "cloned"),
                "names": [x.get("archetype", x.get("id")) for x in all_fws],
                "items": [
                    {
                        "id": x.get("id"),
                        "group": x.get("category_group", "native"),
                        "archetype": x.get("archetype", x.get("id")),
                        "eligible": bool(x.get("eligible", True)),
                        "missing": x.get("missing") or [],
                    }
                    for x in catalog
                ],
            }
            _DIAG_CACHE[sku_id] = (now_ts, diag_sig, anti_dup, fw_info)
        except Exception as exc:
            anti_dup = {"status": "UNKNOWN", "advice": str(exc)}

    services = {
        "gpu_name": "RTX 4080 SUPER · 16GB",
        "comfyui_installed": (COMFYUI_DIR / "main.py").exists(),
        "comfyui_online": _check_port("127.0.0.1", 8188),
        "ollama_online": _check_port("127.0.0.1", 11434),
    }

    return {
        "sku_id": sku_id,
        "profile": prof,
        "slots": slots,
        "raw_count": preindex["raw_total"],
        "url_pool_count": len(url_lines),
        "failed_urls_count": failed_urls_count,
        "preindex": preindex,
        "outputs": outputs,
        "trend": trend_points,
        "urls_text": urls_text,
        "has_identity": (sku_dir / "product_identity.png").exists(),
        "anti_dup": anti_dup,
        "frameworks": fw_info,
        "services": services,
        "events": load_events()[-40:],
    }


class FactoryHandler(BaseHTTPRequestHandler):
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
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self._safe_write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _read_json(self) -> dict:
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n) if n > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def _serve_file(self, fpath: Path, download: bool = False):
        if not fpath.exists() or not fpath.is_file():
            self.send_error(404, "File not found")
            return
        mime, _ = mimetypes.guess_type(str(fpath))
        fsize = fpath.stat().st_size
        rng = self.headers.get("Range")
        if rng and rng.startswith("bytes=") and not download:
            try:
                spec = rng.split("=", 1)[1].split(",", 1)[0].strip()
                s_str, e_str = spec.split("-", 1)
                start = int(s_str) if s_str else 0
                end = int(e_str) if e_str else fsize - 1
                start = max(0, min(start, fsize - 1))
                end = max(start, min(end, fsize - 1))
                length = end - start + 1
                with fpath.open("rb") as fh:
                    fh.seek(start)
                    chunk = fh.read(length)
                self.send_response(206)
                self.send_header("Content-Type", mime or "application/octet-stream")
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{fsize}")
                self.send_header("Content-Length", str(len(chunk)))
                self.end_headers()
                self._safe_write(chunk)
                return
            except Exception:
                pass
        data = fpath.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(len(data)))
        if fpath.suffix.lower() in (".html", ".htm", ".js", ".css"):
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{fpath.name}"')
        self.end_headers()
        self._safe_write(data)

    def do_GET(self):
        try:
            self._do_GET_impl()
        except Exception as exc:
            if _is_client_disconnect(exc):
                self.close_connection = True
                return
            print(f"[WEB8788 GET ERR] {self.path}: {exc}", flush=True)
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
                "service": "tiktok_factory_webui",
                "pid": os.getpid(),
                "uptime_s": round(time.time() - _SERVER_STARTED_AT, 1),
            })
            return

        if path == "/api/b_affiliate_turbo/bootstrap":
            shop_id = (qs.get("shop_id") or [""])[0]
            allow_c = (qs.get("allow_c_shop") or ["0"])[0] in ("1", "true", "yes")
            br_mod = _load_cached_mod("b_aff_turbo_bridge", ENGINE_DIR / "b_affiliate_turbo_bridge.py")
            res = br_mod.get_bootstrap(shop_id, allow_c_shop=allow_c)
            self._send_json(res, 200 if res.get("ok") else 403)
            return

        if path.startswith("/api/ops_suite/"):
            suite = _load_cached_mod("ops_suite_engine", ENGINE_DIR / "ops_suite_engine.py")
            force_ref = (qs.get("refresh") or ["0"])[0] in ("1", "true", "yes")
            if path == "/api/ops_suite/overview":
                self._send_json(suite.get_suite_overview(force_refresh_ads=force_ref))
                return
            if path == "/api/ops_suite/daily_contract":
                dqc = _load_cached_mod("daily_quota_contract", ENGINE_DIR / "daily_quota_contract.py")
                self._send_json(dqc.get_daily_contract_progress())
                return
            if path == "/api/ops_suite/m1_ads":
                self._send_json(suite.get_m1_ads_state(force_refresh=force_ref))
                return
            if path == "/api/ops_suite/m2_affiliate":
                self._send_json(suite.get_m2_affiliate_state())
                return
            if path == "/api/ops_suite/m3_catalog":
                self._send_json(suite.get_m3_catalog_promo_state())
                return
            if path == "/api/ops_suite/m4_samples":
                self._send_json(suite.get_m4_samples_cs_state())
                return
            if path == "/api/ops_suite/m5_video_v2":
                self._send_json(suite.get_m5_video_v2_state())
                return
            if path == "/api/ops_suite/m6_dshop_zalo":
                self._send_json(suite.get_m6_dshop_zalo_state())
                return
            if path == "/api/ops_suite/c_shop_api":
                c_api = _load_cached_mod("c_shop_official_api", ENGINE_DIR / "c_shop_official_api.py")
                self._send_json(c_api.get_c_shop_api_status())
                return
            if path == "/api/ops_suite/c_shop_api/dashboard":
                c_api = _load_cached_mod("c_shop_official_api", ENGINE_DIR / "c_shop_official_api.py")
                self._send_json(c_api.load_cached_c_shop_dashboard(max_age_s=180, force_refresh=force_ref))
                return
            if path == "/api/ops_suite/c_shop_api/orders":
                c_api = _load_cached_mod("c_shop_official_api", ENGINE_DIR / "c_shop_official_api.py")
                psz = int((qs.get("page_size") or ["20"])[0])
                ost = (qs.get("order_status") or [""])[0] or None
                res = c_api.search_c_shop_orders(page_size=psz, order_status=ost)
                self._send_json(res, 200 if res.get("ok") else 400)
                return
            if path == "/api/ops_suite/b_shop_p0/dashboard":
                b_p0 = _load_cached_mod("b_shop_p0_official_api", ENGINE_DIR / "b_shop_p0_official_api.py")
                self._send_json(b_p0.load_cached_b_shop_p0_dashboard(max_age_s=180, force_refresh=force_ref))
                return
            if path == "/api/ops_suite/d_shop_api":
                d_api = _load_cached_mod("d_shop_official_api", ENGINE_DIR / "d_shop_official_api.py")
                self._send_json(d_api.get_d_shop_api_status())
                return
            if path == "/api/ops_suite/d_shop_api/dashboard":
                d_api = _load_cached_mod("d_shop_official_api", ENGINE_DIR / "d_shop_official_api.py")
                self._send_json(d_api.load_cached_d_shop_dashboard(max_age_s=180, force_refresh=force_ref))
                return
            if path == "/api/ops_suite/scout_radar":
                radar_p = ROOT / "config" / "wf22e_official_x_fastmoss_latest.json"
                if force_ref or not radar_p.exists():
                    wf22e = _load_cached_mod("wf22e_official_bestselling_x_fastmoss", ROOT / "workflows" / "wf22e_official_bestselling_x_fastmoss.py")
                    self._send_json(wf22e.run_dual_scout(enrich_fastmoss=0))
                    return
                try:
                    self._send_json(json.loads(radar_p.read_text(encoding="utf-8-sig")))
                except Exception as exc:
                    self._send_json({"ok": False, "error": str(exc)}, 500)
                return
            self._send_json({"ok": False, "error": f"Unknown ops_suite GET path: {path}"}, 404)
            return

        if path in ("/", "/index.html"):
            self._serve_file(WEB_DIR / "index.html")
            return
        if path in ("/sample-audit", "/sample_audit.html"):
            self._serve_file(WEB_DIR / "sample_audit.html")
            return
        if path == "/api/sample_audit/state":
            sa = _load_cached_mod("sample_audit_v4", ENGINE_DIR / "sample_audit_v4.py")
            shop_k = (qs.get("shop") or ["b_shop"])[0]
            if shop_k not in ("b_shop", "c_shop"):
                shop_k = "b_shop"
            self._send_json(sa.get_dashboard_state(shop_k))
            return
        if path == "/api/sample_audit/v5_rubric":
            v5 = _load_cached_mod("viral_dna_scoring_v5", ENGINE_DIR / "viral_dna_scoring_v5.py")
            rub = v5.load_v5_rubric()
            self._send_json({"ok": bool(rub), "rubric": rub})
            return
        if path == "/api/sample_audit/outcomes":
            sot = _load_cached_mod("sample_outcome_tracker", ENGINE_DIR / "sample_outcome_tracker.py")
            shop_k = (qs.get("shop") or ["all"])[0]
            if shop_k not in ("b_shop", "c_shop", "all", "both"):
                shop_k = "all"
            self._send_json(sot.get_outcome_report(shop_k))
            return
        if path == "/api/sample_audit/followup":
            sfe = _load_cached_mod("sample_followup_engine", ENGINE_DIR / "sample_followup_engine.py")
            try:
                self._send_json({"ok": True, **sfe.get_followup_panel()})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)[:200]}, 500)
            return
        if path.startswith("/api/sample_audit/media/"):
            sa = _load_cached_mod("sample_audit_v4", ENGINE_DIR / "sample_audit_v4.py")
            rel = unquote(path[len("/api/sample_audit/media/"):]).strip("/")
            parts = [x for x in rel.split("/") if x and x not in (".", "..")]
            if len(parts) != 3 or parts[0] not in ("b_shop", "c_shop"):
                self.send_error(400, "Bad media path")
                return
            target = (sa.MEDIA_ROOT / parts[0] / parts[1] / parts[2]).resolve()
            if not str(target).startswith(str(sa.MEDIA_ROOT.resolve())):
                self.send_error(403, "Forbidden")
                return
            self._serve_file(target)
            return
        if path == "/api/skus":
            self._send_json({"skus": list_skus()})
            return
        if path == "/api/vision_config":
            ai_s = _load_ai_slicer_mod()
            cfg = ai_s.load_vision_config()
            key = cfg.get("api_key", "")
            masked = (key[:6] + "..." + key[-4:]) if len(key) > 12 else ("已配置" if key else "")
            self._send_json({
                "config": {**cfg, "api_key": "", "has_key": bool(key), "masked_key": masked},
                "presets": ai_s.PROVIDER_PRESETS,
                "gemini_models": getattr(ai_s, "GEMINI_RECOMMENDED_MODELS", []),
                "ollama_models": getattr(ai_s, "OLLAMA_RECOMMENDED_MODELS", []),
                "ollama_online": _check_port("127.0.0.1", 11434),
            })
            return
        if path == "/api/bshop_official_api":
            force_ref = (qs.get("refresh") or ["0"])[0] in ("1", "true", "yes")
            try:
                tt_api = _load_cached_mod("tt_api", ENGINE_DIR / "tiktok_marketing_api_client.py")
                snap = tt_api.load_cached_b_shop_snapshot(max_age_s=180, force_refresh=force_ref, days=7)
                self._send_json(snap)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, 500)
            return
        if path == "/api/ads_config":
            sku_id = (qs.get("sku") or [""])[0]
            ads_m = _load_cached_mod("ads_m", ENGINE_DIR / "05_push_to_tiktok_ads.py")
            cfg = ads_m.load_ads_config()
            tok = cfg.get("access_token", "")
            masked = (tok[:6] + "..." + tok[-4:]) if len(tok) > 12 else ("已配置" if tok else "")
            q_info = {"pending_count": 0, "pushed_count": 0, "skipped_rejected": 0, "skipped_gate": 0, "v2_gate": None, "pending_names": []}
            if sku_id and (PRODUCTS_DIR / sku_id).exists():
                q = ads_m.get_push_queue(PRODUCTS_DIR / sku_id, only_approved=cfg["only_approved"])
                q_info = {
                    "pending_count": len(q["pending_names"]),
                    "pushed_count": q["pushed_count"],
                    "skipped_rejected": q["skipped_rejected"],
                    "skipped_gate": q.get("skipped_gate", 0),
                    "v2_gate": q.get("v2_gate"),
                    "pending_names": q["pending_names"][:20],
                }
            self._send_json({
                "config": {**cfg, "access_token": "", "has_token": bool(tok), "masked_token": masked},
                "queue": q_info,
            })
            return
        if path == "/api/sku":
            sku_id = (qs.get("id") or [""])[0]
            try:
                self._send_json(get_sku_status(sku_id))
            except Exception as exc:
                self._send_json({"error": str(exc)}, 404)
            return
        if path == "/api/sku/clips":
            sku_id = (qs.get("id") or [""])[0]
            slot = (qs.get("slot") or ["all"])[0]
            try:
                self._send_json(list_sku_clips(sku_id, slot))
            except Exception as exc:
                self._send_json({"error": str(exc)}, 404)
            return
        if path == "/api/task":
            now_t = time.time()
            with TASK_LOCK:
                ing = dict(CHANNELS["ingest"])
                ren = dict(CHANNELS["render"])
                ing_lanes = {k: {**v, "active": bool(ing["running"] and now_t - v.get("ts", 0) < 25)} for k, v in ing["lanes"].items()}
            if ren["running"]:
                ing_lanes["editor"] = {**ren["progress"], "active": True, "ts": now_t}
            payload = dict(ing)
            payload["lanes"] = ing_lanes
            payload["render_task"] = {
                "running": ren["running"],
                "label": ren["label"],
                "exit_code": ren["exit_code"],
                "started_at": ren["started_at"],
                "progress": ren["progress"],
                "logs": ren["logs"][-80:],
                "log_total": ren["log_total"],
            }
            payload["events"] = load_events()[-35:]
            self._send_json(payload)
            return
        if path == "/api/media":
            sku_id = (qs.get("sku") or [""])[0]
            kind = (qs.get("kind") or ["output"])[0]
            slot = (qs.get("slot") or [""])[0]
            name = unquote((qs.get("name") or [""])[0])
            dl = (qs.get("dl") or ["0"])[0] == "1"
            base = PRODUCTS_DIR / sku_id
            if kind == "identity":
                target = base / "product_identity.png"
            elif kind == "output":
                target = base / "output" / Path(name).name
            elif kind == "clip":
                if slot not in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "_rejected"):
                    self.send_error(400, "Bad slot")
                    return
                target = base / "shot_bank" / slot / Path(name).name
            elif kind == "clip_thumb":
                if slot not in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "_rejected"):
                    self.send_error(400, "Bad slot")
                    return
                thumb = _ensure_clip_thumb(base, slot, name)
                if not thumb:
                    self.send_error(404, "Thumb failed")
                    return
                target = thumb
            else:
                self.send_error(400, "Bad kind")
                return
            self._serve_file(target, download=dl)
            return
        if path == "/api/download_zip":
            sku_id = (qs.get("sku") or [""])[0]
            only_approved = (qs.get("only_approved") or ["0"])[0] == "1"
            out_dir = PRODUCTS_DIR / sku_id / "output"
            if not out_dir.exists():
                self.send_error(404, "No outputs")
                return
            ometa = _load_output_meta(out_dir)
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for mp4 in sorted(out_dir.glob("*.mp4")):
                    st = (ometa.get(mp4.name) or {}).get("status", "pending")
                    if st == "rejected":
                        continue
                    if only_approved and st != "approved":
                        continue
                    zf.write(mp4, mp4.name)
            data = buf.getvalue()
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", f'attachment; filename="{sku_id}_outputs.zip"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self._safe_write(data)
            return
        self.send_error(404, "Not found")

    def do_POST(self):
        try:
            self._do_POST_impl()
        except Exception as exc:
            if _is_client_disconnect(exc):
                self.close_connection = True
                return
            print(f"[WEB8788 POST ERR] {self.path}: {exc}", flush=True)
            self.close_connection = True
            try:
                self._send_json({"ok": False, "error": str(exc)}, 500)
            except Exception:
                pass

    def _do_POST_impl(self):
        parsed = urlparse(self.path)
        path = parsed.path
        body = self._read_json()

        if path == "/api/b_affiliate_turbo/log_batch":
            br_mod = _load_cached_mod("b_aff_turbo_bridge", ENGINE_DIR / "b_affiliate_turbo_bridge.py")
            res = br_mod.log_batch(body)
            self._send_json(res, 200 if res.get("ok") else 400)
            return

        if path == "/api/b_affiliate_turbo/report_captcha":
            br_mod = _load_cached_mod("b_aff_turbo_bridge", ENGINE_DIR / "b_affiliate_turbo_bridge.py")
            res = br_mod.report_captcha(body)
            self._send_json(res, 200 if res.get("ok") else 400)
            return

        if path == "/api/sample_audit/sync":
            sa = _load_cached_mod("sample_audit_v4", ENGINE_DIR / "sample_audit_v4.py")
            shop_k = str(body.get("shop") or "b_shop")
            if shop_k not in ("b_shop", "c_shop"):
                shop_k = "b_shop"
            max_c = max(10, min(200, int(body.get("max_creators") or 150)))
            max_v = max(1, min(3, int(body.get("max_videos") or 2)))
            max_deep = max(10, min(200, int(body.get("max_deep_audit") or 200)))
            res = sa.start_async_sync(
                shop_k,
                max_creators=max_c,
                max_videos_per_creator=max_v,
                max_deep_audit=max_deep,
                auto_v5_gpu_audit=True,
            )
            self._send_json(res, 200 if res.get("ok") else 409)
            return

        if path == "/api/sample_audit/outcomes/refresh":
            sot = _load_cached_mod("sample_outcome_tracker", ENGINE_DIR / "sample_outcome_tracker.py")
            shop_k = str(body.get("shop") or "both")
            if shop_k not in ("b_shop", "c_shop", "both", "all"):
                shop_k = "both"
            days = max(7, min(90, int(body.get("days") or 30)))
            res = sot.refresh_outcomes(shop_scope=shop_k, days=days, include_backfill=True)
            self._send_json(res, 200 if res.get("ok") else 500)
            return

        if path == "/api/sample_audit/followup/run":
            sfe = _load_cached_mod("sample_followup_engine", ENGINE_DIR / "sample_followup_engine.py")
            import threading as _th
            _th.Thread(target=lambda: sfe.run_daily_followup("both", dry_run=False, refresh=True), daemon=True).start()
            self._send_json({"ok": True, "started": True, "message": "已后台启动：刷新交片状态 → 催片 → 14天未交片拉黑（约1-3分钟）"})
            return

        if path == "/api/sample_audit/deep_one":
            sa = _load_cached_mod("sample_audit_v4", ENGINE_DIR / "sample_audit_v4.py")
            shop_k = str(body.get("shop") or "b_shop")
            if shop_k not in ("b_shop", "c_shop"):
                shop_k = "b_shop"
            handle = str(body.get("handle") or "").strip().lstrip("@")
            max_v = max(1, min(3, int(body.get("max_videos") or 2)))
            res = sa.deep_audit_one_creator(shop_k, handle, max_videos=max_v)
            self._send_json(res, 200 if res.get("ok") else 400)
            return

        if path == "/api/sample_audit/config":
            sa = _load_cached_mod("sample_audit_v4", ENGINE_DIR / "sample_audit_v4.py")
            cfg = sa.save_config(body or {})
            self._send_json({"ok": True, "config": cfg})
            return

        if path == "/api/sample_audit/execute":
            sa = _load_cached_mod("sample_audit_v4", ENGINE_DIR / "sample_audit_v4.py")
            shop_k = str(body.get("shop") or "b_shop")
            if shop_k not in ("b_shop", "c_shop"):
                self._send_json({"ok": False, "error": "不支持的店铺"}, 400)
                return
            try:
                res = sa.execute_boss_batch_decisions(
                    shop_k,
                    list(body.get("approve_handles") or []),
                    list(body.get("reject_handles") or []),
                    confirmed_by_boss=bool(body.get("confirmed_by_boss", False)),
                )
                self._send_json(res, 200 if res.get("ok") else 400)
            except PermissionError as pe:
                self._send_json({"ok": False, "error": str(pe)}, 403)
            return

        if path.startswith("/api/ops_suite/"):
            suite = _load_cached_mod("ops_suite_engine", ENGINE_DIR / "ops_suite_engine.py")
            try:
                if path == "/api/ops_suite/m1_ads/toggle":
                    res = suite.m1_toggle_campaign(body)
                    self._send_json(res, 200 if res.get("ok") else 400)
                    return
                if path == "/api/ops_suite/m1_ads/tune":
                    res = suite.m1_tune_campaign(body)
                    self._send_json(res, 200 if res.get("ok") else 400)
                    return
                if path == "/api/ops_suite/m2_affiliate/save_contacts":
                    res = suite.save_extension_contacts(body)
                    self._send_json(res, 200 if res.get("ok") else 400)
                    return
                if path == "/api/ops_suite/m3_catalog/sync":
                    res = suite.save_catalog_snapshot(body)
                    self._send_json(res, 200 if res.get("ok") else 400)
                    return
                if path == "/api/ops_suite/m4_samples/score":
                    scored = suite.score_sample_applicants(body.get("applicants") or [])
                    self._send_json({"ok": True, "manual_approval_only": True, "count": len(scored), "applicants": scored})
                    return
                if path == "/api/ops_suite/m4_samples/sync":
                    res = suite.save_sample_snapshot(body)
                    self._send_json(res, 200 if res.get("ok") else 400)
                    return
                if path == "/api/ops_suite/m5_video_v2/action":
                    res = suite.trigger_v2_action(body)
                    self._send_json(res, 200 if res.get("ok") else 400)
                    return
                if path == "/api/ops_suite/c_shop_api/exchange_code":
                    c_api = _load_cached_mod("c_shop_official_api", ENGINE_DIR / "c_shop_official_api.py")
                    slot = str(body.get("app_slot") or "oms_erp").strip()
                    code = str(body.get("auth_code") or body.get("code") or "").strip()
                    if not code:
                        self._send_json({"ok": False, "error": "Missing auth_code"}, 400)
                        return
                    res = c_api.exchange_p0_auth_code(slot, code)
                    self._send_json(res, 200 if res.get("ok") else 400)
                    return
                if path == "/api/ops_suite/c_shop_api/import_token":
                    c_api = _load_cached_mod("c_shop_official_api", ENGINE_DIR / "c_shop_official_api.py")
                    payload = body.get("bundle") if isinstance(body.get("bundle"), dict) else body
                    res = c_api.import_p0_token_bundle(payload)
                    self._send_json(res, 200 if res.get("ok") else 400)
                    return
                if path == "/api/ops_suite/c_shop_api/refresh_token":
                    c_api = _load_cached_mod("c_shop_official_api", ENGINE_DIR / "c_shop_official_api.py")
                    slot = str(body.get("app_slot") or "oms_erp").strip()
                    res = c_api.refresh_p0_token(slot)
                    self._send_json(res, 200 if res.get("ok") else 400)
                    return
                if path == "/api/ops_suite/c_shop_api/shipping_label":
                    c_api = _load_cached_mod("c_shop_official_api", ENGINE_DIR / "c_shop_official_api.py")
                    pkg_id = str(body.get("package_id") or "").strip()
                    if not pkg_id:
                        self._send_json({"ok": False, "error": "Missing package_id"}, 400)
                        return
                    res = c_api.get_c_shop_shipping_document(pkg_id)
                    self._send_json(res, 200 if res.get("ok") else 400)
                    return
                if path == "/api/ops_suite/d_shop_api/refresh_token":
                    d_api = _load_cached_mod("d_shop_official_api", ENGINE_DIR / "d_shop_official_api.py")
                    res = d_api.refresh_d_p0_token("oms_erp")
                    self._send_json(res, 200 if res.get("ok") else 400)
                    return
                if path == "/api/ops_suite/d_shop_api/shipping_label":
                    d_api = _load_cached_mod("d_shop_official_api", ENGINE_DIR / "d_shop_official_api.py")
                    pkg_id = str(body.get("package_id") or "").strip()
                    if not pkg_id:
                        self._send_json({"ok": False, "error": "Missing package_id"}, 400)
                        return
                    res = d_api.get_d_shop_shipping_document(pkg_id)
                    self._send_json(res, 200 if res.get("ok") else 400)
                    return
                if path == "/api/ops_suite/scout_radar/run":
                    enrich_n = max(0, min(20, int(body.get("enrich_fastmoss") or 0)))
                    wf22e = _load_cached_mod("wf22e_official_bestselling_x_fastmoss", ROOT / "workflows" / "wf22e_official_bestselling_x_fastmoss.py")
                    res = wf22e.run_dual_scout(enrich_fastmoss=enrich_n)
                    self._send_json(res, 200 if res.get("ok") else 500)
                    return
                self._send_json({"ok": False, "error": f"Unknown ops_suite POST path: {path}"}, 404)
                return
            except PermissionError as exc:
                self._send_json({"ok": False, "l0_blocked": True, "error": str(exc)}, 403)
                return
            except ValueError as exc:
                self._send_json({"ok": False, "error": str(exc)}, 400)
                return

        if path == "/api/sku/create":
            sku_id = "".join(c for c in body.get("sku_id", "").strip() if c.isalnum() or c in ("_", "-"))
            if not sku_id:
                self._send_json({"error": "SKU ID 只能包含字母、数字、下划线"}, 400)
                return
            dst = PRODUCTS_DIR / sku_id
            if dst.exists():
                self._send_json({"error": f"SKU {sku_id} 已存在"}, 400)
                return
            tpl_prof = PRODUCTS_DIR / "eyebrow_razor_vn/product_profile.json"
            prof = json.loads(tpl_prof.read_text(encoding="utf-8")) if tpl_prof.exists() else {}
            prof["sku_id"] = sku_id
            prof["product_name_zh"] = body.get("name_zh", sku_id)
            prof["product_name_vi"] = body.get("name_vi", sku_id)
            prof["target_color_hex"] = body.get("target_color_hex", "#A993E6")
            p1 = body.get("price_1", "17.000₫")
            p2 = body.get("price_2", "32.000₫")
            prof["prices_vnd"] = {"1": p1, "2": p2}
            prof["packshot_headline"] = body.get("packshot_headline", prof["product_name_vi"].upper()[:28])
            prof["packshot_price_badge"] = f"1 CÂY {p1}  •  COMBO 2 CÂY {p2}"

            for sub in ("raw_videos", "inbox/processed", "shot_bank/01_hook_pain", "shot_bank/02_action_demo", "shot_bank/03_proof_result", "shot_bank/04_product_closeup", "shot_bank/05_ending_packshot", "shot_bank/untagged", "shot_bank/_rejected", "output"):
                (dst / sub).mkdir(parents=True, exist_ok=True)
            (dst / "product_profile.json").write_text(json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")
            (dst / "raw_videos/urls.txt").write_text("# 每行贴一条 TikTok / 抖音 / YouTube 链接\n", encoding="utf-8")
            img_b64 = body.get("identity_b64", "")
            if img_b64:
                if "," in img_b64:
                    img_b64 = img_b64.split(",", 1)[1]
                (dst / "product_identity.png").write_bytes(base64.b64decode(img_b64))
            append_event("建品", "purple", f"新建商品线 · {prof['product_name_zh']} ({sku_id})", f"定价 1支 {p1} / 2支 {p2} · 初始化 6 槽镜头库", "新 SKU", "slicer")
            self._send_json({"ok": True, "sku_id": sku_id})
            return

        if path == "/api/sku/save_urls":
            sku_id = body.get("sku_id", "")
            urls_text = body.get("urls_text", "")
            u_path = PRODUCTS_DIR / sku_id / "raw_videos/urls.txt"
            u_path.parent.mkdir(parents=True, exist_ok=True)
            u_path.write_text(urls_text, encoding="utf-8")
            cnt = sum(1 for ln in urls_text.splitlines() if ln.strip().startswith("http"))
            append_event("采集", "amber", f"更新待拉取链接池 ({sku_id})", "手动保存 urls.txt 跨平台视频源", f"{cnt} 条链接", "fetcher")
            self._send_json({"ok": True})
            return

        if path == "/api/sku/import_fastmoss":
            sku_id = body.get("sku_id", "")
            filename = Path(body.get("filename", "fastmoss.csv")).name
            file_b64 = body.get("file_b64", "")
            exclude_vn = bool(body.get("exclude_vn", True))
            max_per_creator = max(1, min(20, int(body.get("max_per_creator", 1))))
            limit = max(1, min(1000, int(body.get("limit", 500))))
            if not file_b64:
                self._send_json({"error": "请先选择 FastMoss 导出的 .csv / .xlsx / .txt 文件"}, 400)
                return
            if "," in file_b64:
                file_b64 = file_b64.split(",", 1)[1]
            sku_dir = PRODUCTS_DIR / sku_id
            tmp_file = sku_dir / "raw_videos" / f"_import_{filename}"
            tmp_file.parent.mkdir(parents=True, exist_ok=True)
            tmp_file.write_bytes(base64.b64decode(file_b64))
            try:
                sys.path.insert(0, str(ENGINE_DIR))
                import importlib.util
                spec = importlib.util.spec_from_file_location("fm", str(ENGINE_DIR / "00_import_fastmoss.py"))
                fm = importlib.util.module_from_spec(spec)
                assert spec and spec.loader
                spec.loader.exec_module(fm)
                summary = fm.import_into_sku(tmp_file, sku_dir, exclude_vn=exclude_vn, max_per_creator=max_per_creator, limit=limit)
                st = summary.get("stats", {})
                append_event(
                    "采集",
                    "amber",
                    f"FastMoss 表格排重导入 · {filename}",
                    f"原始 {st.get('total_rows',0)} 行 · 剔除同达人重复 {st.get('skipped_dup_creator',0)} / 图文 {st.get('skipped_photo',0)} / 越南区 {st.get('skipped_vn',0)}",
                    f"保留 {st.get('kept',0)} 条",
                    "fetcher",
                )
            finally:
                tmp_file.unlink(missing_ok=True)
            self._send_json({"ok": True, "summary": summary})
            return

        if path == "/api/vision_config/save":
            cfg_path = CONFIG_DIR / "ai_vision.json"
            cfg_path.parent.mkdir(parents=True, exist_ok=True)
            old = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
            new_key = body.get("api_key", "").strip()
            mode = body.get("mode", old.get("mode", "rule"))
            if mode not in ("rule", "vlm"):
                mode = "rule"
            concurrency = max(1, min(8, int(body.get("concurrency", old.get("concurrency", 2)) or 2)))
            saved = {
                "mode": mode,
                "provider": body.get("provider", old.get("provider", "ollama")),
                "base_url": body.get("base_url", old.get("base_url", "")).strip(),
                "model": ("gemini-3.5-flash-lite" if (body.get("provider", old.get("provider")) == "gemini" and body.get("model", "").strip() in ("", "gemini-2.5-flash", "gemini-2.0-flash")) else body.get("model", old.get("model", "")).strip()),
                "concurrency": concurrency,
                "api_key": new_key if new_key else old.get("api_key", ""),
            }
            cfg_path.write_text(json.dumps(saved, ensure_ascii=False, indent=2), encoding="utf-8")
            mode_lbl = "极速规则档 (0显存)" if mode == "rule" else f"AI视觉档 ({saved['model']} · 并发{concurrency})"
            append_event("配置", "purple", "切换素材预索引识别引擎", f"当前档位：{mode_lbl}", mode.upper(), "slicer")
            self._send_json({"ok": True, "saved": {**saved, "api_key": ""}})
            return

        if path == "/api/vision_config/test":
            ai_t = _load_ai_slicer_mod()
            try:
                res = ai_t.test_vision_connection()
                if res.get("ok"):
                    append_event("连通", "emerald", f"视觉大脑自检通过 · {res.get('model')}", f"延迟 {res.get('latency_s')}s · 紫块识色准确", f"{res.get('latency_s')}s", "slicer")
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, 400)
            return

        if path == "/api/sku/save_prices":
            sku_id = body.get("sku_id", "")
            prof_path = PRODUCTS_DIR / sku_id / "product_profile.json"
            prof = json.loads(prof_path.read_text(encoding="utf-8"))
            p1, p2 = body.get("price_1", "17.000₫"), body.get("price_2", "32.000₫")
            prof["prices_vnd"] = {"1": p1, "2": p2}
            prof["packshot_price_badge"] = f"1 CÂY {p1}  •  COMBO 2 CÂY {p2}"
            prof_path.write_text(json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")
            append_event("定价", "purple", f"更新 VND 售价配置 ({sku_id})", f"1支 {p1} · 2支套装 {p2}", p1, "slicer")
            self._send_json({"ok": True})
            return

        if path == "/api/sku/generate_scripts":
            sku_id = body.get("sku_id", "")
            sku_dir = PRODUCTS_DIR / sku_id
            ai_s = _load_ai_slicer_mod()
            try:
                res = ai_s.generate_sku_vietnamese_scripts(sku_dir)
                append_event(
                    "文案",
                    "pink",
                    f"AI 生成新品多框架越南语台词池 ({sku_id})",
                    f"模式={res.get('mode')} · 新增 {res.get('lines_generated')} 句合规积木台词 + {res.get('ai_frameworks_added')} 套专属框架",
                    f"+{res.get('lines_generated')} 句",
                    "editor",
                )
                self._send_json(res)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, 400)
            return

        if path == "/api/comfyui/start":
            if _check_port("127.0.0.1", 8188):
                self._send_json({"ok": True, "already_running": True, "url": "http://127.0.0.1:8188"})
                return
            comfy_py = COMFYUI_DIR / "venv/Scripts/python.exe"
            comfy_main = COMFYUI_DIR / "main.py"
            if not comfy_py.exists() or not comfy_main.exists():
                self._send_json({"ok": False, "error": "未检测到 D:\\ComfyUI_4080 环境"}, 404)
                return
            subprocess.Popen(
                [str(comfy_py), str(comfy_main), "--listen", "127.0.0.1", "--port", "8188"],
                cwd=str(COMFYUI_DIR),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            append_event("换装", "cyan", "启动 ComfyUI 4080 AI 换刀工作台", "已挂载本地 Wan2.1-VACE 与 H3 模型库 · 监听 :8188", ":8188", "studio")
            self._send_json({"ok": True, "url": "http://127.0.0.1:8188"})
            return

        if path == "/api/ads_config/save":
            ads_m = _load_cached_mod("ads_m", ENGINE_DIR / "05_push_to_tiktok_ads.py")
            saved = ads_m.save_ads_config(body)
            mode_lbl = "官方 Marketing API (全自动)" if saved["mode"] == "api" else "本机浏览器辅助上传 (Seller Center)"
            append_event("投流", "cyan", "保存 TikTok Shop GMV Max 投流配置", f"模式：{mode_lbl} · 单批 {saved['batch_size']} 条", saved["mode"].upper(), "autopilot")
            self._send_json({"ok": True, "saved": {**saved, "access_token": ""}})
            return

        if path == "/api/ads_config/test":
            ads_m = _load_cached_mod("ads_m", ENGINE_DIR / "05_push_to_tiktok_ads.py")
            try:
                res = ads_m.test_api_connection()
                if res.get("ok"):
                    append_event("连通", "emerald", f"TikTok Marketing API 连通通过 · {res.get('advertiser_name')}", f"延迟 {res.get('latency_s')}s · 状态 {res.get('status')}", f"{res.get('latency_s')}s", "autopilot")
                self._send_json(res, 200 if res.get("ok") else 400)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, 400)
            return

        if path == "/api/ads/reset_ledger":
            sku_id = body.get("sku_id", "")
            lp = PRODUCTS_DIR / sku_id / "output/_pushed_ads_ledger.json"
            lp.unlink(missing_ok=True)
            append_event("投流", "amber", f"清空已推送账本 ({sku_id})", "所有未作废成片重新进入待推队列", "重置", "autopilot")
            self._send_json({"ok": True})
            return

        if path == "/api/sku/clip/delete":
            sku_id = body.get("sku_id", "")
            slot = body.get("slot", "")
            name = Path(body.get("name", "")).name
            mode = body.get("mode", "reject")
            if slot not in ("01_hook_pain", "02_action_demo", "03_proof_result", "04_product_closeup", "_rejected") or not name:
                self._send_json({"error": "Invalid slot or clip name"}, 400)
                return
            sb = PRODUCTS_DIR / sku_id / "shot_bank"
            src = sb / slot / name
            if not src.exists():
                self._send_json({"error": "Clip not found"}, 404)
                return
            if mode == "delete" or slot == "_rejected":
                src.unlink(missing_ok=True)
                act_txt = "永久删除镜头"
            else:
                rej_dir = sb / "_rejected"
                rej_dir.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(rej_dir / name))
                act_txt = "人工移出镜头库"
            thumb = sb / "_thumbs" / f"{slot}__{Path(name).stem}.jpg"
            thumb.unlink(missing_ok=True)
            _DIAG_CACHE.pop(sku_id, None)
            append_event("质检", "red", f"{act_txt} · {name}", f"从 {slot} 人工剔除审错镜头，不再参与混剪", "-1 镜头", "qa")
            self._send_json({"ok": True})
            return

        if path == "/api/output/review":
            sku_id = body.get("sku_id", "")
            name = Path(body.get("name", "")).name
            status = body.get("status", "pending")
            if status not in ("approved", "rejected", "pending") or not name:
                self._send_json({"error": "Invalid review status"}, 400)
                return
            out_dir = PRODUCTS_DIR / sku_id / "output"
            ometa = _load_output_meta(out_dir)
            rec = ometa.get(name) or {}
            rec["status"] = status
            ometa[name] = rec
            _save_output_meta(out_dir, ometa)
            tag_lbl = {"approved": "通过", "rejected": "作废", "pending": "待审"}[status]
            append_event("审核", "emerald" if status == "approved" else ("red" if status == "rejected" else "blue"), f"成片人工审核 [{tag_lbl}] · {name}", "ZIP 打包将自动跳过作废成片", tag_lbl, "editor")
            self._send_json({"ok": True, "status": status})
            return

        if path == "/api/output/audit":
            sku_id = body.get("sku_id", "")
            auto_reedit = bool(body.get("auto_reedit", False))
            only_pending = bool(body.get("only_pending", False))
            sku_dir = PRODUCTS_DIR / sku_id
            if not sku_dir.exists():
                self._send_json({"error": "SKU not found"}, 404)
                return
            cmd = [sys.executable, "-u", str(ENGINE_DIR / "07_output_auditor_agent.py"), "--sku-dir", str(sku_dir), "--workers", "3"]
            if only_pending:
                cmd.append("--only-pending")
            if auto_reedit:
                cmd.append("--auto-reedit")
            lbl = f"🛡️ AI 成片审计官{'+打回重剪' if auto_reedit else ''} ({sku_id})"
            ok, msg = run_background_cmd(lbl, cmd, agent="qa", sku_label=sku_id, channel="render")
            self._send_json({"ok": ok, "message": msg, "error": "" if ok else msg}, 200 if ok else 409)
            return

        if path == "/api/task/cancel":
            global TASK_RUN_SEQ
            req_ch = body.get("channel", "all")
            targets = ["ingest", "render"] if req_ch == "all" else [req_ch]
            pids_to_kill = []
            with TASK_LOCK:
                for ch in targets:
                    if ch not in CHANNELS:
                        continue
                    st = CHANNELS[ch]
                    if not st["running"] and req_ch == "all":
                        continue
                    TASK_RUN_SEQ += 1
                    st["run_id"] = TASK_RUN_SEQ
                    if st["pid"]:
                        pids_to_kill.append(st["pid"])
                    st["pid"] = None
                    st["logs"].append(f"[{time.strftime('%H:%M:%S')}] 用户手动中止当前任务（已强制清理进程树）。")
                    st["log_total"] += 1
                    st["running"] = False
                    st["exit_code"] = -15
                    st["progress"]["detail"] = "已手动停止任务"
                    _clear_task_meta(ch)
            for pid in pids_to_kill:
                _kill_pid_tree(pid)
            self._send_json({"ok": True})
            return

        if path == "/api/run":
            sku_id = body.get("sku_id", "")
            action = body.get("action", "")
            sku_dir = str(PRODUCTS_DIR / sku_id)
            py = sys.executable
            max_per_cr = max(0, min(20, int(body.get("max_per_creator", 0) or 0)))

            ai_s = _load_ai_slicer_mod()
            vcfg = ai_s.load_vision_config()

            if action == "ai_scout":
                sc_cnt = max(1, min(50, int(body.get("scout_count", 8))))
                cmd = [py, str(ENGINE_DIR / "00d_ai_visual_scout_agent.py"), "--sku-dir", sku_dir, "--count", str(sc_cnt), "--auto-preindex"]
                ok, msg = run_background_cmd(f"AI 视觉采集官看白底图全网自动搜同款 {sc_cnt} 条 ({sku_id})", cmd, agent="fetcher", sku_label=sku_id, channel="ingest")
            elif action == "fetch_urls":
                cmd = [py, str(ENGINE_DIR / "00_fetch_sources.py"), "--sku-dir", sku_dir, "--max-total", "0"]
                if max_per_cr > 0:
                    cmd += ["--max-per-creator", str(max_per_cr)]
                ok, msg = run_background_cmd(f"拉取无水印原片 ({sku_id})", cmd, agent="fetcher", sku_label=sku_id, channel="ingest")
            elif action == "retry_failed":
                cmd = [py, str(ENGINE_DIR / "00_fetch_sources.py"), "--sku-dir", sku_dir, "--max-total", "0", "--retry-failed"]
                ok, msg = run_background_cmd(f"重试限流/失败链接 ({sku_id})", cmd, agent="fetcher", sku_label=sku_id, channel="ingest")
            elif action == "pipeline":
                rc = max(0, min(500, int(body.get("count", 0)))) if body.get("with_render") else 0
                cmd = [py, str(ENGINE_DIR / "04_parallel_pipeline.py"), "--sku-dir", sku_dir, "--render-count", str(rc)]
                if max_per_cr > 0:
                    cmd += ["--max-per-creator", str(max_per_cr)]
                ok, msg = run_background_cmd(f"并行流水线：边下载·边审片·边入库 ({sku_id})", cmd, agent="autopilot", sku_label=sku_id, channel="ingest")
            elif action == "push_ads":
                ads_m = _load_cached_mod("ads_m", ENGINE_DIR / "05_push_to_tiktok_ads.py")
                acfg = ads_m.load_ads_config()
                rmode = body.get("ads_mode") or acfg["mode"]
                bsz = max(1, min(100, int(body.get("batch_size") or acfg["batch_size"] or 10)))
                cmd = [py, str(ENGINE_DIR / "05_push_to_tiktok_ads.py"), "--sku-dir", sku_dir, "--mode", rmode, "--batch-size", str(bsz)]
                mlbl = "官方 API" if rmode == "api" else "可见浏览器辅助"
                ok, msg = run_background_cmd(f"推送成片到 TikTok GMV Max [{mlbl} · {bsz}条] ({sku_id})", cmd, agent="autopilot", sku_label=sku_id, channel="ingest")
            elif action == "expand_scripts":
                cmd = [py, str(ENGINE_DIR / "01f_expand_vietnamese_scripts.py"), "--sku-dir", sku_dir, "--per-bucket", "40"]
                ok, msg = run_background_cmd(f"AI 扩容 400 句合规越南语台词库 (40句/拍 · {sku_id})", cmd, agent="editor", sku_label=sku_id, channel="ingest")
            elif action == "ingest":
                cmd = [py, str(ENGINE_DIR / "01_ingest_and_cut.py"), "--sku-dir", sku_dir]
                ok, msg = run_background_cmd(f"转场切镜 + 刷新越南语定价尾帧 ({sku_id})", cmd, agent="slicer", sku_label=sku_id, channel="ingest")
            elif action == "preindex":
                req_mode = body.get("mode") or vcfg.get("mode", "rule")
                if req_mode == "vlm":
                    cmd = [py, str(ENGINE_DIR / "01d_ai_smart_slicer.py"), "--sku-dir", sku_dir]
                    ok, msg = run_background_cmd(f"素材预索引 [AI视觉档 · {vcfg.get('model')}] ({sku_id})", cmd, agent="slicer", sku_label=sku_id, channel="ingest")
                else:
                    cmd = [py, str(ENGINE_DIR / "03_local_autopilot.py"), "--sku", sku_id, "--max-downloads", "0", "--render-count", "0"]
                    ok, msg = run_background_cmd(f"素材预索引 [极速规则档 · 0显存切镜+质检归槽] ({sku_id})", cmd, agent="slicer", sku_label=sku_id, channel="ingest")
            elif action == "filter":
                cmd = [py, str(ENGINE_DIR / "01b_filter_and_tag.py"), "--sku-dir", sku_dir, "--local-only"]
                ok, msg = run_background_cmd(f"像素级黑边/静帧/花边底框质检 ({sku_id})", cmd, agent="qa", sku_label=sku_id, channel="ingest")
            elif action == "clone_frameworks":
                cmd = [py, str(ENGINE_DIR / "01e_clone_viral_frameworks.py"), "--sku-dir", sku_dir]
                ok, msg = run_background_cmd(f"从爆款原片批量逆向复刻新框架 ({sku_id})", cmd, agent="slicer", sku_label=sku_id, channel="ingest")
            elif action == "ai_slice":
                cmd = [py, str(ENGINE_DIR / "01d_ai_smart_slicer.py"), "--sku-dir", sku_dir]
                ok, msg = run_background_cmd(f"AI 视觉精审拆镜 + 异色自动改淡紫 ({sku_id})", cmd, agent="studio", sku_label=sku_id, channel="ingest")
            elif action == "ai_slice_and_render":
                count = max(1, min(500, int(body.get("count", 10))))
                cmd = [py, str(ENGINE_DIR / "01d_ai_smart_slicer.py"), "--sku-dir", sku_dir, "--auto-render", str(count)]
                ok, msg = run_background_cmd(f"AI 视觉预索引 -> 6维防重出片 {count} 条 ({sku_id})", cmd, agent="editor", sku_label=sku_id, channel="ingest")
            elif action == "render":
                count = max(1, min(500, int(body.get("count", 5))))
                fw_group = body.get("framework_group", "all")
                fw_id = body.get("framework_id", "")
                cmd = [py, str(ENGINE_DIR / "02_mix_and_render.py"), "--sku-dir", sku_dir, "--count", str(count), "--framework-group", fw_group]
                if fw_id:
                    cmd += ["--framework-id", fw_id]
                tag_lbl = fw_id or fw_group
                # Runs on independent 'render' channel so downloading/slicing NEVER blocks rendering!
                ok, msg = run_background_cmd(f"按框架 [{tag_lbl}] 6维防重出片 {count} 条 ({sku_id})", cmd, agent="editor", sku_label=sku_id, channel="render")
            elif action == "autopilot":
                count = max(1, min(500, int(body.get("count", 20))))
                max_dl = max(0, min(200, int(body.get("max_downloads", 20))))
                cmd = [py, str(ENGINE_DIR / "03_local_autopilot.py"), "--sku", sku_id, "--max-downloads", str(max_dl), "--render-count", str(count)]
                ok, msg = run_background_cmd(f"全自动流水线 (拉片{max_dl} + 预索引质检 + 出片{count}条: {sku_id})", cmd, agent="autopilot", sku_label=sku_id, channel="ingest")
            elif action == "git_sync":
                cmd = ["powershell", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "sync_to_git.ps1")]
                ok, msg = run_background_cmd("一键同步最新配置与代码到 GitHub", cmd, agent="autopilot", sku_label=sku_id, channel="ingest")
            elif action == "scout":
                cmd = [py, str(ENGINE_DIR / "04_product_scout.py")]
                ok, msg = run_background_cmd("选品官 SCOUT · 按 Gió Mát DNA 跑分筛品", cmd, agent="fetcher", sku_label=sku_id, channel="ingest")
            elif action == "enqueue_gmvmax":
                cmd = [py, str(ENGINE_DIR / "05_auto_publish_queue.py"), "--sku", sku_id]
                ok, msg = run_background_cmd(f"成片自动入队 → GMV Max 发布队列 ({sku_id})", cmd, agent="autopilot", sku_label=sku_id, channel="ingest")
            elif action == "sync_wf27_api":
                cmd = [py, "-u", str(ROOT / "workflows" / "wf27_video_asset_iteration_engine.py"), "--pull-live"]
                ok, msg = run_background_cmd("官方 Marketing API v1.3 同步 B 店单视频漏斗 (WF27)", cmd, agent="autopilot", sku_label=sku_id, channel="ingest")
            else:
                self._send_json({"error": f"Unknown action: {action}"}, 400)
                return

            self._send_json({"ok": ok, "message": msg}, 200 if ok else 409)
            return

        self.send_error(404, "Not found")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8788)
    args = ap.parse_args()
    _reattach_existing_tasks()
    try:
        srv = HardenedThreadingHTTPServer((args.host, args.port), FactoryHandler)
    except OSError as exc:
        print(f"TikTok Factory WebUI port {args.host}:{args.port} already in use ({exc}); exiting duplicate cleanly.", flush=True)
        return
    print(f"TikTok Factory AI Command Center listening on http://127.0.0.1:{args.port} (bind={args.host}, PID={os.getpid()})", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
