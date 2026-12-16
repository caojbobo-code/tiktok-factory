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
        "--ctx-size", "8192",
        "--parallel", "2",
        "--flash-attn", "on",
        "--alias", "qwen2.5-vl-7b-4080",
    ]
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    log_f = open(LOG_PATH, "wb")
    creationflags = (
        getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        | getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
        | getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0x01000000)
    )
    proc = subprocess.Popen(cmd, stdout=log_f, stderr=subprocess.STDOUT, env=env, creationflags=creationflags)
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


def stop_server() -> dict:
    if PID_PATH.exists():
        pid_txt = PID_PATH.read_text(encoding="utf-8").strip()
        if pid_txt.isdigit():
            subprocess.run(["taskkill", "/F", "/PID", pid_txt], capture_output=True)
        PID_PATH.unlink(missing_ok=True)
    return {"ok": True, "healthy_after": is_healthy(1.0)}


def main() -> int:
    ap = argparse.ArgumentParser(description="Manage local RTX 4080 Qwen2.5-VL-7B vision server")
    ap.add_argument("action", choices=["start", "stop", "status"], default="start", nargs="?")
    args = ap.parse_args()
    if args.action == "status":
        print(json.dumps({"healthy": is_healthy(), "url": f"{BASE_URL}/v1/chat/completions"}, ensure_ascii=False))
        return 0
    if args.action == "stop":
        print(json.dumps(stop_server(), ensure_ascii=False))
        return 0
    res = ensure_started()
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
