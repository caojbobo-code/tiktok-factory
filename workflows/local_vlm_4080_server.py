#!/usr/bin/env python3
"""
RTX 4080 SUPER (16 GB VRAM) Local Vision Audit Server Manager.

Launches `llama-server.exe` (CUDA 12.4) serving `Qwen2.5-VL-7B-Instruct-Q4_K_M.gguf`
+ `mmproj-F16.gguf` from E-drive (`E:\\TK_Video_Asset_Center\\09_Local_Models\\`)
on `http://127.0.0.1:11435/v1/chat/completions` (OpenAI-compatible Vision API).

Zero C-drive bloat, $0 inference cost, ~6.5 GB VRAM (leaves 9+ GB free on RTX 4080 SUPER).
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
MODELS_ROOT = Path(r"E:\TK_Video_Asset_Center\09_Local_Models")
LLAMA_DIR = MODELS_ROOT / "llama_cuda"
LLAMA_SERVER = LLAMA_DIR / "llama-server.exe"
MODEL_GGUF = MODELS_ROOT / "qwen2.5-vl-7b" / "Qwen2.5-VL-7B-Instruct-Q4_K_M.gguf"
MMPROJ_GGUF = MODELS_ROOT / "qwen2.5-vl-7b" / "mmproj-F16.gguf"
LOG_PATH = ROOT / "config" / "local_vlm_4080.log"
PID_PATH = ROOT / "config" / "local_vlm_4080.pid"

HOST = "127.0.0.1"
PORT = 11435
BASE_URL = f"http://{HOST}:{PORT}"

CUDA_DLL_DIRS = [
    r"D:\ComfyUI_4080\venv\Lib\site-packages\torch\lib",
    r"C:\Users\Administrator\AppData\Local\Programs\Python\Python311\Lib\site-packages\nvidia\cublas\bin",
    r"C:\Users\Administrator\AppData\Local\Programs\Python\Python311\Lib\site-packages\nvidia\cudnn\bin",
    str(LLAMA_DIR),
]


def is_healthy(timeout: float = 2.0) -> bool:
    try:
        req = urllib.request.Request(f"{BASE_URL}/health", method="GET")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=timeout) as r:
            body = json.loads(r.read().decode("utf-8", errors="ignore"))
            return r.status == 200 and body.get("status") in ("ok", "no slot available")
    except Exception:
        return False


def ensure_started(wait_s: float = 90.0) -> dict:
    if is_healthy():
        return {"ok": True, "already_running": True, "url": f"{BASE_URL}/v1/chat/completions"}
    for p, label in [(LLAMA_SERVER, "llama-server.exe"), (MODEL_GGUF, "Qwen2.5-VL-7B GGUF"), (MMPROJ_GGUF, "mmproj-F16.gguf")]:
        if not p.exists():
            return {"ok": False, "error": f"Missing {label}: {p}"}

    env = dict(os.environ)
    extra_paths = [d for d in CUDA_DLL_DIRS if os.path.isdir(d)]
    env["PATH"] = os.pathsep.join(extra_paths + [env.get("PATH", "")])
    env.pop("HTTP_PROXY", None)
    env.pop("HTTPS_PROXY", None)

    cmd = [
        str(LLAMA_SERVER),
        "--model", str(MODEL_GGUF),
        "--mmproj", str(MMPROJ_GGUF),
        "--host", HOST,
        "--port", str(PORT),
        "--n-gpu-layers", "99",
        "--ctx-size", "12288",
        "--parallel", "2",
        "--flash-attn", "on",
        "--alias", "qwen2.5-vl-7b-4080",
    ]
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    log_f = open(LOG_PATH, "wb")
    creationflags = (
        getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        | getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
    )
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=log_f,
            stderr=subprocess.STDOUT,
            env=env,
            creationflags=creationflags,
            close_fds=True,
        )
    except PermissionError:
        proc = subprocess.Popen(
            cmd,
            stdout=log_f,
            stderr=subprocess.STDOUT,
            env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
            close_fds=True,
        )
    PID_PATH.write_text(str(proc.pid), encoding="utf-8")

    t0 = time.time()
    while time.time() - t0 < wait_s:
        if is_healthy(timeout=1.5):
            return {
                "ok": True,
                "pid": proc.pid,
                "startup_s": round(time.time() - t0, 1),
                "url": f"{BASE_URL}/v1/chat/completions",
                "model": "qwen2.5-vl-7b-4080",
            }
        if proc.poll() is not None:
            tail = LOG_PATH.read_text(encoding="utf-8", errors="replace")[-800:] if LOG_PATH.exists() else ""
            return {"ok": False, "error": f"llama-server exited code={proc.returncode}", "log_tail": tail}
        time.sleep(1.0)
    return {"ok": False, "error": "timeout_waiting_for_health", "pid": proc.pid}


def gpu_telemetry(timeout: float = 4.0) -> dict:
    """Query RTX 4080 SUPER live temperature, VRAM, power, and utilization via nvidia-smi."""
    try:
        kw: dict = {"capture_output": True, "text": True, "timeout": timeout}
        if os.name == "nt":
            kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        res = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=temperature.gpu,memory.used,memory.total,power.draw,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            **kw,
        )
        line = (res.stdout or "").strip().splitlines()[0]
        parts = [p.strip() for p in line.split(",")]
        return {
            "ok": True,
            "temp_c": int(float(parts[0])),
            "vram_used_mb": int(float(parts[1])),
            "vram_total_mb": int(float(parts[2])),
            "power_w": round(float(parts[3]), 1),
            "util_pct": int(float(parts[4])),
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def comfyui_busy(timeout: float = 2.0) -> bool:
    """Return True if local ComfyUI (:8188) has active/pending GPU jobs so VLM yields VRAM cleanly."""
    try:
        req = urllib.request.Request("http://127.0.0.1:8188/queue", method="GET")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=timeout) as r:
            q = json.loads(r.read().decode("utf-8", errors="ignore"))
            return bool((q.get("queue_running") or []) or (q.get("queue_pending") or []))
    except Exception:
        return False


def stop_server() -> dict:
    kw: dict = {"capture_output": True, "text": True, "timeout": 8}
    if os.name == "nt":
        kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    killed: list[int] = []
    if PID_PATH.exists():
        pid_txt = PID_PATH.read_text(encoding="utf-8").strip()
        if pid_txt.isdigit():
            subprocess.run(["taskkill", "/F", "/PID", pid_txt], **kw)
            killed.append(int(pid_txt))
        PID_PATH.unlink(missing_ok=True)
    # Also stop any externally-launched llama-server bound specifically to --port 11435
    if os.name == "nt" and is_healthy(1.0):
        try:
            ps = (
                f"$pids = Get-NetTCPConnection -LocalPort {PORT} -State Listen -ErrorAction SilentlyContinue "
                "| Select-Object -ExpandProperty OwningProcess -Unique; "
                "foreach ($p in $pids) { "
                "  $pr = Get-CimInstance Win32_Process -Filter \"ProcessId=$p\" -ErrorAction SilentlyContinue; "
                "  if ($pr -and $pr.Name -match 'llama-server') { Stop-Process -Id $p -Force -ErrorAction SilentlyContinue; Write-Output $p } "
                "}"
            )
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], **kw)
            for ln in (r.stdout or "").splitlines():
                if ln.strip().isdigit():
                    killed.append(int(ln.strip()))
        except Exception:
            pass
    time.sleep(0.5)
    return {"ok": True, "killed_pids": killed, "healthy_after": is_healthy(1.0)}


def main() -> int:
    ap = argparse.ArgumentParser(description="Manage local RTX 4080 Qwen2.5-VL-7B vision server")
    ap.add_argument("action", choices=["start", "stop", "status"], default="start", nargs="?")
    args = ap.parse_args()
    if args.action == "status":
        print(
            json.dumps(
                {
                    "healthy": is_healthy(),
                    "comfyui_busy": comfyui_busy(),
                    "gpu": gpu_telemetry(),
                    "url": f"{BASE_URL}/v1/chat/completions",
                },
                ensure_ascii=False,
            )
        )
        return 0
    if args.action == "stop":
        print(json.dumps(stop_server(), ensure_ascii=False))
        return 0
    res = ensure_started()
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
