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
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import mimetypes
from pathlib import Path
import re
import socket
import subprocess
import sys
import threading
import time
from urllib.parse import parse_qs, unquote, urlparse
import zipfile

ROOT = Path(__file__).resolve().parent.parent
PRODUCTS_DIR = ROOT / "products"
ENGINE_DIR = ROOT / "engine"
WEB_DIR = ROOT / "web"
CONFIG_DIR = ROOT / "config"
EVENTS_PATH = CONFIG_DIR / "ops_events.json"
COMFYUI_DIR = Path(r"D:\ComfyUI_4080")

TASK_LOCK = threading.Lock()
TASK_PROC: subprocess.Popen | None = None
TASK_RUN_ID = 0
TASK_STATE = {
    "run_id": 0,
    "running": False,
    "label": "",
    "agent": "",
    "logs": [],
    "log_total": 0,
    "exit_code": None,
    "started_at": None,
    "progress": {"current": 0, "total": 0, "pct": 0, "detail": ""},
}
EVENTS_LOCK = threading.Lock()


def _check_port(host: str, port: int, timeout: float = 0.12) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False


def load_events() -> list[dict]:
    with EVENTS_LOCK:
        if EVENTS_PATH.exists():
            try:
                data = json.loads(EVENTS_PATH.read_text(encoding="utf-8"))
                if isinstance(data, list) and data:
                    return data[-100:]
            except Exception:
                pass
    seeded = _seed_initial_events()
    save_events(seeded)
    return seeded


def save_events(events: list[dict]):
    with EVENTS_LOCK:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        EVENTS_PATH.write_text(json.dumps(events[-100:], ensure_ascii=False, indent=2), encoding="utf-8")


def append_event(tag: str, color: str, title: str, reason: str, delta: str = "", agent: str = "system"):
    ev = {
        "time": time.strftime("%H:%M:%S"),
        "tag": tag,
        "color": color,
        "title": title,
        "reason": reason,
        "delta": delta,
        "agent": agent,
    }
    events = load_events()
    events.append(ev)
    save_events(events)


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


def _update_progress_from_line(line: str):
    """Extract live progress bar percentage and details from engine stdout lines."""
    m = re.search(r"\[PROGRESS\s+(\d+)/(\d+)\s*\|\s*([^\]]+)\]\s*(.*)", line)
    if m:
        cur, tot = int(m.group(1)), max(1, int(m.group(2)))
        pct = min(100, int(round(cur * 100 / tot)))
        detail = f"{cur}/{tot} ({pct}%) · {m.group(3).strip()}"
        with TASK_LOCK:
            TASK_STATE["progress"] = {"current": cur, "total": tot, "pct": pct, "detail": detail}
        return
    m2 = re.search(r"\[(?:Rendered|Downloaded|AI验货入库|Shorts验货入库)?\s*(\d+)/(\d+)\]\s*(.*)", line)
    if m2:
        cur, tot = int(m2.group(1)), max(1, int(m2.group(2)))
        pct = min(100, int(round(cur * 100 / tot)))
        with TASK_LOCK:
            TASK_STATE["progress"] = {"current": cur, "total": tot, "pct": pct, "detail": f"{cur}/{tot} ({pct}%) · {m2.group(3).strip()[:50]}"}


def _kill_proc_tree(proc: subprocess.Popen | None):
    if proc is None:
        return
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                check=False,
            )
        else:
            proc.terminate()
    except Exception:
        try:
            proc.terminate()
        except Exception:
            pass


def run_background_cmd(label: str, cmd: list[str], agent: str = "autopilot", sku_label: str = ""):
    global TASK_PROC, TASK_RUN_ID
    with TASK_LOCK:
        if TASK_STATE["running"]:
            return False, "已有任务正在运行，请先点【⏹ 停止任务】或等待完成。"
        TASK_RUN_ID += 1
        my_run_id = TASK_RUN_ID
        TASK_STATE["run_id"] = my_run_id
        TASK_STATE["running"] = True
        TASK_STATE["label"] = label
        TASK_STATE["agent"] = agent
        TASK_STATE["logs"] = [f"[{time.strftime('%H:%M:%S')}] 启动任务 [{agent.upper()}]: {label}", f"$ {' '.join(cmd)}"]
        TASK_STATE["log_total"] += 2
        TASK_STATE["exit_code"] = None
        TASK_STATE["started_at"] = time.time()
        TASK_STATE["progress"] = {"current": 0, "total": 0, "pct": 0, "detail": "正在初始化任务..."}

    append_event("启动", "blue", label, f"调度 AI 员工 [{agent.upper()}] 执行本地确定性管线", "运行中", agent)

    def worker():
        global TASK_PROC
        t0 = time.time()
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            with TASK_LOCK:
                if TASK_STATE["run_id"] != my_run_id:
                    _kill_proc_tree(proc)
                    return
                TASK_PROC = proc
            assert proc.stdout is not None
            for line in proc.stdout:
                clean = line.rstrip("\r\n")
                with TASK_LOCK:
                    if TASK_STATE["run_id"] != my_run_id:
                        break
                    TASK_STATE["logs"].append(clean)
                    TASK_STATE["log_total"] += 1
                    if len(TASK_STATE["logs"]) > 500:
                        TASK_STATE["logs"] = TASK_STATE["logs"][-500:]
                try:
                    _update_progress_from_line(clean)
                    _parse_line_into_event(clean, sku_label or label, agent)
                except Exception:
                    pass
            rc = proc.wait()
            elapsed = round(time.time() - t0, 1)
            with TASK_LOCK:
                if TASK_STATE["run_id"] != my_run_id:
                    return
                TASK_PROC = None
                TASK_STATE["exit_code"] = rc
                TASK_STATE["logs"].append(f"[{time.strftime('%H:%M:%S')}] 任务结束 (exit={rc}, 耗时 {elapsed}s)")
                TASK_STATE["log_total"] += 1
                TASK_STATE["running"] = False
                if rc == 0:
                    TASK_STATE["progress"]["pct"] = 100
                    TASK_STATE["progress"]["detail"] = f"全部完成 · 耗时 {elapsed}s"
                else:
                    TASK_STATE["progress"]["detail"] = f"任务异常终止 (exit={rc}) · 耗时 {elapsed}s，请查看下方日志"
            if rc == 0:
                append_event("完成", "emerald", f"{label}", f"任务顺利收工 · 耗时 {elapsed}s", "成功", agent)
            else:
                append_event("异常", "red", f"{label}", f"进程终止或返回码 exit={rc}", f"exit {rc}", agent)
        except Exception as exc:
            with TASK_LOCK:
                if TASK_STATE["run_id"] != my_run_id:
                    return
                TASK_PROC = None
                TASK_STATE["exit_code"] = -1
                TASK_STATE["logs"].append(f"[ERROR] {exc}")
                TASK_STATE["log_total"] += 1
                TASK_STATE["running"] = False
            append_event("异常", "red", f"{label}", str(exc)[:90], "失败", agent)

    threading.Thread(target=worker, daemon=True).start()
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
    import importlib.util
    spec = importlib.util.spec_from_file_location("ai_s", str(ENGINE_DIR / "01d_ai_smart_slicer.py"))
    ai_s = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(ai_s)
    return ai_s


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
        for mp4 in reversed(chron):
            qc_name = None
            for cand in out_dir.glob("qc_*.jpg"):
                if mp4.stem.startswith(cand.stem.replace("qc_", "")):
                    qc_name = cand.name
                    break
            outputs.append({
                "name": mp4.name,
                "size_mb": round(mp4.stat().st_size / (1024 * 1024), 2),
                "mtime": time.strftime("%m-%d %H:%M", time.localtime(mp4.stat().st_mtime)),
                "qc": qc_name,
            })

    urls_file = sku_dir / "raw_videos/urls.txt"
    urls_text = urls_file.read_text(encoding="utf-8") if urls_file.exists() else ""
    url_lines = [ln.strip() for ln in urls_text.splitlines() if ln.strip().startswith("http")]

    ai_s = _load_ai_slicer_mod()
    vcfg = ai_s.load_vision_config()
    preindex = _compute_preindex_info(sku_dir, vcfg)

    anti_dup = {}
    fw_info = {"total": 0, "cloned": 0, "names": []}
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("mix_diag", str(ENGINE_DIR / "02_mix_and_render.py"))
        mix_mod = importlib.util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(mix_mod)
        ledger = mix_mod.load_ledger(sb)
        anti_dup = mix_mod.compute_capacity_diagnostic(sb, ledger)

        fspec = importlib.util.spec_from_file_location("fw_l", str(ENGINE_DIR / "frameworks_library.py"))
        fw_l = importlib.util.module_from_spec(fspec)
        assert fspec and fspec.loader
        fspec.loader.exec_module(fw_l)
        all_fws = fw_l.load_all_frameworks(sku_dir, prof, strict_shot_bank=sb)
        cloned_cnt = sum(1 for x in all_fws if x.get("category_group") == "cloned" or str(x.get("id", "")).startswith(("ai_cloned_", "cloned_")))
        cross_cnt = sum(1 for x in all_fws if x.get("category_group") == "cross")
        native_cnt = sum(1 for x in all_fws if x.get("category_group") == "native")
        fw_info = {
            "total": len(all_fws),
            "native": native_cnt,
            "cross": cross_cnt,
            "cloned": cloned_cnt,
            "names": [x.get("archetype", x.get("id")) for x in all_fws],
            "items": [{"id": x.get("id"), "group": x.get("category_group", "native"), "archetype": x.get("archetype", x.get("id"))} for x in all_fws],
        }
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
    def log_message(self, fmt, *args):
        pass

    def _send_json(self, obj, status: int = 200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n) if n > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def _serve_file(self, fpath: Path, download: bool = False):
        if not fpath.exists() or not fpath.is_file():
            self.send_error(404, "File not found")
            return
        mime, _ = mimetypes.guess_type(str(fpath))
        data = fpath.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        if fpath.suffix.lower() in (".html", ".htm", ".js", ".css"):
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{fpath.name}"')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            self._serve_file(WEB_DIR / "index.html")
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
        if path == "/api/sku":
            sku_id = (qs.get("id") or [""])[0]
            try:
                self._send_json(get_sku_status(sku_id))
            except Exception as exc:
                self._send_json({"error": str(exc)}, 404)
            return
        if path == "/api/task":
            with TASK_LOCK:
                payload = dict(TASK_STATE)
            payload["events"] = load_events()[-35:]
            self._send_json(payload)
            return
        if path == "/api/media":
            sku_id = (qs.get("sku") or [""])[0]
            kind = (qs.get("kind") or ["output"])[0]
            name = unquote((qs.get("name") or [""])[0])
            dl = (qs.get("dl") or ["0"])[0] == "1"
            base = PRODUCTS_DIR / sku_id
            if kind == "identity":
                target = base / "product_identity.png"
            elif kind == "output":
                target = base / "output" / Path(name).name
            else:
                self.send_error(400, "Bad kind")
                return
            self._serve_file(target, download=dl)
            return
        if path == "/api/download_zip":
            sku_id = (qs.get("sku") or [""])[0]
            out_dir = PRODUCTS_DIR / sku_id / "output"
            if not out_dir.exists():
                self.send_error(404, "No outputs")
                return
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for mp4 in sorted(out_dir.glob("*.mp4")):
                    zf.write(mp4, mp4.name)
            data = buf.getvalue()
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", f'attachment; filename="{sku_id}_outputs.zip"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self.send_error(404, "Not found")

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        body = self._read_json()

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

        if path == "/api/task/cancel":
            global TASK_PROC, TASK_RUN_ID
            with TASK_LOCK:
                TASK_RUN_ID += 1
                TASK_STATE["run_id"] = TASK_RUN_ID
                proc_to_kill = TASK_PROC
                TASK_PROC = None
                TASK_STATE["logs"].append(f"[{time.strftime('%H:%M:%S')}] 用户手动中止当前任务（已强制清理进程树）。")
                TASK_STATE["log_total"] += 1
                TASK_STATE["running"] = False
                TASK_STATE["exit_code"] = -15
                TASK_STATE["progress"]["detail"] = "已手动停止任务"
            _kill_proc_tree(proc_to_kill)
            self._send_json({"ok": True})
            return

        if path == "/api/run":
            sku_id = body.get("sku_id", "")
            action = body.get("action", "")
            sku_dir = str(PRODUCTS_DIR / sku_id)
            py = sys.executable

            ai_s = _load_ai_slicer_mod()
            vcfg = ai_s.load_vision_config()

            if action == "ai_scout":
                sc_cnt = max(1, min(50, int(body.get("scout_count", 8))))
                cmd = [py, str(ENGINE_DIR / "00d_ai_visual_scout_agent.py"), "--sku-dir", sku_dir, "--count", str(sc_cnt), "--auto-preindex"]
                ok, msg = run_background_cmd(f"AI 视觉采集官看白底图全网自动搜同款 {sc_cnt} 条 ({sku_id})", cmd, agent="fetcher", sku_label=sku_id)
            elif action == "fetch_urls":
                cmd = [py, str(ENGINE_DIR / "00_fetch_sources.py"), "--sku-dir", sku_dir, "--max-total", "0"]
                ok, msg = run_background_cmd(f"拉取无水印原片 ({sku_id})", cmd, agent="fetcher", sku_label=sku_id)
            elif action == "ingest":
                cmd = [py, str(ENGINE_DIR / "01_ingest_and_cut.py"), "--sku-dir", sku_dir]
                ok, msg = run_background_cmd(f"转场切镜 + 刷新越南语定价尾帧 ({sku_id})", cmd, agent="slicer", sku_label=sku_id)
            elif action == "preindex":
                req_mode = body.get("mode") or vcfg.get("mode", "rule")
                if req_mode == "vlm":
                    cmd = [py, str(ENGINE_DIR / "01d_ai_smart_slicer.py"), "--sku-dir", sku_dir]
                    ok, msg = run_background_cmd(f"素材预索引 [AI视觉档 · {vcfg.get('model')}] ({sku_id})", cmd, agent="slicer", sku_label=sku_id)
                else:
                    cmd = [py, str(ENGINE_DIR / "03_local_autopilot.py"), "--sku", sku_id, "--max-downloads", "0", "--render-count", "0"]
                    ok, msg = run_background_cmd(f"素材预索引 [极速规则档 · 0显存切镜+质检归槽] ({sku_id})", cmd, agent="slicer", sku_label=sku_id)
            elif action == "filter":
                cmd = [py, str(ENGINE_DIR / "01b_filter_and_tag.py"), "--sku-dir", sku_dir, "--local-only"]
                ok, msg = run_background_cmd(f"像素级黑边/静帧/花边底框质检 ({sku_id})", cmd, agent="qa", sku_label=sku_id)
            elif action == "clone_frameworks":
                cmd = [py, str(ENGINE_DIR / "01e_clone_viral_frameworks.py"), "--sku-dir", sku_dir]
                ok, msg = run_background_cmd(f"从爆款原片批量逆向复刻新框架 ({sku_id})", cmd, agent="slicer", sku_label=sku_id)
            elif action == "ai_slice":
                cmd = [py, str(ENGINE_DIR / "01d_ai_smart_slicer.py"), "--sku-dir", sku_dir]
                ok, msg = run_background_cmd(f"AI 视觉精审拆镜 + 异色自动改淡紫 ({sku_id})", cmd, agent="studio", sku_label=sku_id)
            elif action == "ai_slice_and_render":
                count = max(1, min(500, int(body.get("count", 10))))
                cmd = [py, str(ENGINE_DIR / "01d_ai_smart_slicer.py"), "--sku-dir", sku_dir, "--auto-render", str(count)]
                ok, msg = run_background_cmd(f"AI 视觉预索引 -> 6维防重出片 {count} 条 ({sku_id})", cmd, agent="editor", sku_label=sku_id)
            elif action == "render":
                count = max(1, min(500, int(body.get("count", 5))))
                fw_group = body.get("framework_group", "all")
                fw_id = body.get("framework_id", "")
                cmd = [py, str(ENGINE_DIR / "02_mix_and_render.py"), "--sku-dir", sku_dir, "--count", str(count), "--framework-group", fw_group]
                if fw_id:
                    cmd += ["--framework-id", fw_id]
                tag_lbl = fw_id or fw_group
                ok, msg = run_background_cmd(f"按框架 [{tag_lbl}] 6维防重出片 {count} 条 ({sku_id})", cmd, agent="editor", sku_label=sku_id)
            elif action == "autopilot":
                count = max(1, min(500, int(body.get("count", 20))))
                max_dl = max(0, min(200, int(body.get("max_downloads", 20))))
                cmd = [py, str(ENGINE_DIR / "03_local_autopilot.py"), "--sku", sku_id, "--max-downloads", str(max_dl), "--render-count", str(count)]
                ok, msg = run_background_cmd(f"全自动流水线 (拉片{max_dl} + 预索引质检 + 出片{count}条: {sku_id})", cmd, agent="autopilot", sku_label=sku_id)
            elif action == "git_sync":
                cmd = ["powershell", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "sync_to_git.ps1")]
                ok, msg = run_background_cmd("一键同步最新配置与代码到 GitHub", cmd, agent="autopilot", sku_label=sku_id)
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
    srv = ThreadingHTTPServer((args.host, args.port), FactoryHandler)
    print(f"TikTok Factory AI Command Center listening on http://127.0.0.1:{args.port} (LAN: http://<本机IP>:{args.port})", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
